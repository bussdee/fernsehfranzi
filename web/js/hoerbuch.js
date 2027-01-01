/* FernsehFranzi 9.2 - Gute Nacht: Franzi liegt schon im Bett. Drei Schritte: aussuchen (Geschichte oder Musik), Zeit wählen, einschlafen.
 *
 * Angefangenes kommt zuerst: opt.weiter fragt sofort nur noch nach der Zeit, STOP führt zur ganzen Auswahl.
 * Beim Losspielen geht die Nachttischlampe aus; nach 30 Sekunden kommt der dunkle Sternenhimmel. Eine Taste weckt das Bild.
 * Läuft die Zeit ab: eine Minute lang unmerklich leiser werden, anhalten, Stelle merken, Fernseher aus.
 * PLAY/PAUSE halten an (danach wird wieder nach der Zeit gefragt), ⏪ ⏩ springen 30 Sekunden, ⏮ ⏭ wechseln den Titel.
 * Automatisch geöffnet (opt.automatisch) und niemand wählt: kleiner Alarm nach 5, 15 und 25 Minuten, nach 30 Minuten ein
 * Countdown, dann Fernseher aus. Musik läuft hier nach den Zeiten von Gute Nacht und fängt am Ende wieder von vorn an.
 */
import { el, lesbar, franzi, tastenHilfe, protokoll } from "./gemeinsam.js";
import { ton } from "./spiele/kern.js";
import { nachtBild } from "./nachtzimmer.js";
import { knopf, waehlbar, zeichen, seitenFokus } from "./bausteine.js";
import { stilLaden, regal, regalKarte, titelbild, viele } from "./regal.js";
import { musikQuelle } from "./musik.js";

const SCHLAF_WAHL = [5, 10, 15, 20, 30, 45, 60, 90, 120, 180];   /* v9: 3 Stunden (für freie Tage einstellbar) */
const TEST = globalThis.__ffHoerbuch || {};          /* nur die Browser-Tests verkürzen damit die Zeiten */
const SCHWARZ_NACH_S = TEST.schwarzS ?? 30;
const MINUTE_MS = TEST.minuteMs ?? 60000;
const SPRUNG_S = 30;
const AUSBLENDEN_S = TEST.ausblendenS ?? 60;          /* v9: so lange wird der Ton am Ende leiser, höchstens ein Fünftel der Hörzeit */
const ENDE_S = 5;                                    /* v9: so nah am Schluss gilt ein Titel als fertig gehört */
const ALARM_MIN = [5, 15, 25];                       /* automatische Gute Nacht ohne Wahl (Entscheidung 8.2) */
const AUS_NACH_MIN = 30;
const AUS_COUNTDOWN_S = 30;
const ABSPIELEN = new Set(["MediaPlay", "MediaPlayPause"]);
const ANHALTEN = new Set(["MediaPause", "p", "P"]);

function zeit(s) {
  s = Math.max(0, Math.floor(s || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${r}` : `${m}:${r}`;
}

/* 9.1.1: ohne Endung und ohne „[58293212] [2009]“ */
function ohneEndung(name) { return lesbar(String(name).replace(/\.(mp3|m4a|m4b|ogg|opus|aac|wav|flac)$/i, "")); }


const DATEI = /\.(mp3|m4a|m4b|ogg|opus|aac|wav|flac)$/i;
const minuten = (m) => (m < 60 ? `${m} min` : `${m / 60} h`.replace(".5", ",5"));

export function oeffneHoerbuch(box, api, app, opt = {}) {
  const audio = new Audio();
  audio.preload = "auto";
  const buecher = musikQuelle(api, app.id), lieder = musikQuelle(api, "archiv-musik");
  box.className = "overlay b-wurzel hoerbuch gn b-rein";
  const lampe = el("div", { class: "gn-lampe" }), titelKopf = el("h1"), inhalt = el("div", { class: "gn-inhalt" }), fuss = el("div", { class: "b-hilfe gn-hilfe" });
  const schlafAnzeige = el("div", { class: "hb-schlaf" }), tafel = el("div", { class: "gn-tafel" }, titelKopf, inhalt, schlafAnzeige, fuss);
  const wahlBox = el("div", { class: "hb-wahl gn-tafel", hidden: true });
  const schwarz = el("div", { class: "hb-schwarz", hidden: true });
  const fokus = seitenFokus(inhalt, { ton });
  const z = {
    seite: "", weg: [], stand: null, fortschritt: {}, maxMin: 60, musik: null,
    wiedergabe: [], nr: -1, ordner: "", quelle: buecher, was: "",      /* was gerade läuft */
    schlafEnde: 0, ausblendenMs: 0, laenger: false, schwarzAb: 0, wahlOffen: null, zuletztGemerkt: 0, geschlossen: false,
    offenSeit: Date.now(), alarme: 0, ausCountdown: 0, gestartet: false,
  };
  let himmelStopp = null, spielbild = null;

  const dunkel = (an) => {
    schwarz.hidden = !an;
    if (an && !himmelStopp) { himmelStopp = nachtBild(schwarz); merke(true); }
    if (!an && himmelStopp) { himmelStopp(); himmelStopp = null; }
  };
  /* 6.1: Schlaf-Zeit vorbei - geht der Fernseher in den Standby, hält auch der Sternenhimmel an (der Pi spart Strom);
     bleibt er wegen des Weckers an, läuft der Nachthimmel weiter. 8.0.3: Der Grund steht im Protokoll. */
  const schlafEnde = (grund = "zeit") => api.sende("/api/hoerbuch/schlaf-ende", { grund }).then((a) => {
    if (a?.standby && himmelStopp) { himmelStopp(); himmelStopp = null; }
  }).catch(protokoll("schlaf-ende"));
  const licht = (an) => box.classList.toggle("lampe-aus", !an);

  /* ---------------------------------------------------------------- Seiten */
  function zeige(seite, titel, knoten, zuerst, satz) {
    z.seite = seite; box.dataset.seite = seite;
    titelKopf.textContent = titel;
    inhalt.replaceChildren(...knoten.filter(Boolean));
    fokus.waehle((zuerst && inhalt.querySelector(`[data-id="${CSS.escape(zuerst)}"]`)) || inhalt.querySelector("[data-start]") || inhalt.querySelector("[data-f]"));
    begleiten();
    fuss.replaceChildren(tastenHilfe(el("span", { text: satz })));
  }
  /* gewähltes Cover: Name neben der Überschrift, waagerecht mitrollen */
  function begleiten() {
    const k = fokus.jetzt(), brett = k?.closest(".rg-brett");
    for (const r of inhalt.querySelectorAll(".rg-regal")) r.querySelector(".rg-kopf > span").textContent = r.contains(k) ? [k.dataset.name, k.dataset.info].filter(Boolean).join(" · ") : " ";
    if (!brett) return;
    const a = k.getBoundingClientRect(), b = brett.getBoundingClientRect(), rand = a.width * 0.7;
    if (a.left < b.left + rand) brett.scrollLeft -= b.left + rand - a.left; else if (a.right > b.right - rand) brett.scrollLeft += a.right - b.right + rand;
  }
  const oeffneSeite = (seite) => { const id = fokus.jetzt()?.dataset.id || "", vorher = z.jetzt; if (vorher) z.weg.push(() => { z.jetzt = vorher; vorher(id); }); z.jetzt = seite; ton("ok"); seite(""); };
  const heim = (id = "") => { z.weg = []; z.jetzt = heim; auswahl(id); };
  const fehler = (f) => { if (!z.geschlossen) api.hinweis(f.message); };

  /* ---------------------------------------------------------------- 1. Aussuchen */
  async function lade() {
    inhalt.replaceChildren(el("p", { class: "b-warten", text: "Einen Moment …" }));
    const d = await buecher.liste("");
    nimm(d); z.buecher = d;
    if (!z.musik) z.musik = await musikLaden().catch(() => ({ karten: [] }));
  }
  const nimm = (d) => { z.stand = d.stand; z.fortschritt = d.fortschritt || {}; z.maxMin = d.schlaf_max_min || 60; z.laenger = Boolean(d.schlaf_laenger); };
  /* Musik zum Einschlafen: Einschlafliste, Lieblingslieder, dann die eigenen Alben */
  async function musikLaden() {
    const still = (adresse, sonst) => api.hole(adresse).catch(() => sonst), q = "app=archiv-musik";
    const d = await lieder.liste(""), [f, pl] = await Promise.all([still(`/api/hoerbuch/favoriten?${q}`, {}), still(`/api/hoerbuch/playlisten?${q}`, {})]);
    const alsTitel = (pfad) => ({ pfad, name: pfad.split("/").pop() });
    const karten = (pl.listen || []).filter((l) => l.titel.length).sort((a, b) => /schlaf|nacht/i.test(b.name) - /schlaf|nacht/i.test(a.name))
      .map((l) => ({ id: "pl-" + l.id, name: l.name, symbol: l.symbol || "📋", farbe: "linear-gradient(140deg, #4f6fc6, #3a2f80)", titel: async () => l.titel.map(alsTitel) }));
    if ((f.favoriten || []).length) karten.push({ id: "lieblinge", name: "Lieblings\u00ADlieder", symbol: "⭐", farbe: "linear-gradient(140deg, #c98f2a, #7c4416)", titel: async () => f.favoriten.map(alsTitel) });
    for (const o of d.ordner) karten.push({ id: o.pfad, name: lesbar(o.name), bild: lieder.cover(o.pfad), titel: () => lieder.titelTief(o.pfad, 100, 2) });
    return { karten };
  }
  async function musikWaehlen(m) {
    try {
      const titel = await m.titel();
      if (z.geschlossen) return;
      if (!titel.length) { api.hinweis("Dort sind gerade keine Lieder."); return; }
      ton("ok");
      const karte = weiterKarte({ kopf: "Musik zum Einschlafen", buch: m.name, titel: viele(titel.length, "Lied", "Lieder"), bild: titelbild({ art: "album", id: m.id, name: m.name, symbol: m.symbol, bild: m.bild }, true), farbe: m.farbe });
      frageSchlaf(() => spiele(titel, 0, "", 0, { quelle: lieder, was: m.name, bild: m }), karte);
    } catch (f) { fehler(f); }
  }
  const buchKarte = (pfad, name, tun) => regalKarte({ art: "buch", id: pfad, name, bild: buecher.cover(pfad), preis: null }, tun);
  const karten = (d) => [...d.ordner.map((o) => buchKarte(o.pfad, lesbar(o.name), () => buchOeffnen(o.pfad))),
    ...d.titel.map((t, i) => buchKarte(t.pfad, ohneEndung(t.name), () => { ton("ok"); geschichte(d.titel, i, d.pfad || ""); }))];
  const brett = (symbol, name, liste, id) => regal(symbol, name, " ", liste, id);

  function auswahl(id = "") {
    licht(true);
    const st = z.stand?.titel ? stelleVon(z.stand) : null;
    const weiter = st && Object.assign(waehlbar(el("button", { class: "gn-weiter", type: "button", tabindex: "-1", "data-id": "weiter", "data-start": "" },
      el("div", { class: "gn-weiter-bild" }, buchBild(z.stand.ordner || z.stand.titel, st.buch || st.titel)),
      el("span", {}, el("small", { text: "Weiter, wo du warst" }), el("b", { text: st.buch || st.titel }), el("em", { text: [st.buch ? st.titel : "", stelleText(st)].filter(Boolean).join(" · ") }))), weiterhoeren));
    const da = karten(z.buecher), musik = z.musik.karten.map((m) => {
      const k = regalKarte({ art: "album", id: "m:" + m.id, name: m.name, symbol: m.symbol, bild: m.bild, preis: null }, () => musikWaehlen(m));
      if (m.farbe) k.querySelector(".rg-bild").style.setProperty("--grund", m.farbe);
      return k;
    });
    if (!da.length && !musik.length) {
      zeige("leer", "Gute Nacht", [el("div", { class: "b-leer" }, el("div", { text: "Hier sind noch keine Geschichten." }), el("div", { class: "leise", text: "Mama oder Papa können sie im Elternbereich freigeben." }))], "", "STOP zurück");
      return;
    }
    zeige("auswahl", "Was möchtest du hören?", [el("div", { class: "gn-regale", "data-rollt": "" }, weiter, da.length ? brett("📖", "Geschichten", da, "buecher") : null, musik.length ? brett("🎵", "Musik", musik, "musik") : null)],
      id, "Pfeile wählen · OK nehmen · STOP zurück");
  }

  /** Buch oder Reihe: genau eine Datei führt gleich zur Zeit, mehrere stehen als Liste da (die nächste ist schon gewählt) */
  async function buchOeffnen(pfad) {
    try {
      const d = await buecher.liste(pfad);
      if (z.geschlossen) return;
      if (d.ordner.length) { oeffneSeite((id) => zeige("reihe", lesbar(pfad.split("/").pop()), [el("div", { class: "gn-raster", "data-rollt": "" }, ...karten(d))], id, "Pfeile wählen · OK nehmen · STOP zurück")); return; }
      if (!d.titel.length) { api.hinweis("Hier sind keine Hörbücher."); return; }
      if (d.titel.length === 1) { ton("ok"); geschichte(d.titel, 0, pfad); return; }
      const zuletzt = d.titel.findIndex((t) => t.pfad === d.stand?.titel);
      oeffneSeite((id) => zeige("folgen", lesbar(pfad.split("/").pop()), [el("div", { class: "gn-folgen", "data-rollt": "" }, ...d.titel.map((t, i) => waehlbar(el("button", { class: "gn-folge", type: "button", tabindex: "-1", "data-id": t.pfad },
        el("b", { text: String(i + 1) }), el("span", { text: ohneEndung(t.name) }), i === zuletzt ? el("em", { text: "hier warst du" }) : fertigGehoert(t.pfad, d.fortschritt) ? el("em", { text: "gehört ✔" }) : null), () => { ton("ok"); geschichte(d.titel, i, pfad); })))],
      id || d.titel[Math.max(0, zuletzt)].pfad, "Pfeile wählen · OK nehmen · STOP zurück"));
    } catch (f) { fehler(f); }
  }
  const fertigGehoert = (pfad, fs = {}) => { const f = fs[pfad]; return Boolean(f?.dauer) && f.sekunde >= f.dauer - ENDE_S; };
  /* angefangen? dann geht es an der Stelle weiter */
  function geschichte(titel, nr, ordner) {
    const f = z.fortschritt[titel[nr].pfad], stand = z.stand?.titel === titel[nr].pfad ? z.stand : null;
    const ab = fertigGehoert(titel[nr].pfad, z.fortschritt) ? 0 : stand?.sekunde || f?.sekunde || 0;
    frageSchlaf(() => spiele(titel, nr, ordner, ab), standKarte(ordner, titel[nr], ab, { buch: ordner ? lesbar(ordner.split("/").pop()) : "", dauer: f?.dauer || 0 }, ab ? "Weiter, wo du warst" : "Deine Geschichte"));
  }

  /* v9: „Weiter, wo du warst“ - Buch, Titel und Stelle, so groß, dass man es auch müde erkennt */
  function stelleVon(stand) {
    const teile = stand.titel.split("/"), titel = ohneEndung(teile.pop()), dauer = z.fortschritt[stand.titel]?.dauer || 0;
    return { buch: lesbar(teile.pop() || ""), titel, sekunde: stand.sekunde, dauer, fertig: dauer > 0 && stand.sekunde >= dauer - ENDE_S };
  }
  const stelleText = (s) => (s.fertig ? "fertig gehört" : zeit(s.sekunde) + (s.dauer ? " von " + zeit(s.dauer) : ""));
  const buchBild = (pfad, name) => titelbild({ art: "buch", id: pfad || name, name, bild: buecher.cover(pfad) }, true);
  function weiterKarte({ kopf, buch, titel, bild, farbe, ab = 0, dauer = 0 }) {
    if (farbe) bild.style.setProperty("--grund", farbe);
    return el("div", { class: "hb-weiter-karte" }, el("div", { class: "gn-weiter-bild" }, bild), el("div", { class: "hb-weiter-text" },
      el("small", { text: kopf }), el("b", { text: buch }), titel ? el("em", { text: titel }) : null,
      ab ? el("div", { class: "gn-stelle" }, dauer ? el("div", { class: "hb-balken" }, el("span", { style: `width:${Math.min(100, ab / dauer * 100)}%` })) : null, el("span", { text: zeit(ab) + (dauer ? " von " + zeit(dauer) : "") })) : null));
  }
  const standKarte = (ordner, titel, ab, stelle, kopf) => weiterKarte({ kopf, buch: stelle.buch || ohneEndung(titel.name), titel: stelle.buch ? ohneEndung(titel.name) : "", bild: buchBild(ordner || titel.pfad, stelle.buch || ohneEndung(titel.name)), ab, dauer: stelle.dauer });
  async function weiterhoeren() {
    const s = z.stand, stelle = stelleVon(s);
    try {
      const d = await buecher.liste(s.ordner);
      let nr = d.titel.findIndex((t) => t.pfad === s.titel), ab = s.sekunde;
      if (nr < 0) { api.hinweis("Das Hörbuch gibt es nicht mehr."); return; }
      /* v9: fertig gehört (zu Ende eingeschlafen): der nächste Titel, nach dem letzten wieder von vorn.
         Im allerletzten Titel zählt auch die letzte Minute, sonst wäre gleich nach dem Start schon Schluss. */
      const fertig = stelle.fertig || (nr === d.titel.length - 1 && stelle.dauer > 120 && ab > stelle.dauer - 60);
      if (fertig) { nr = (nr + 1) % d.titel.length; ab = 0; }
      frageSchlaf(() => spiele(d.titel, nr, s.ordner, ab), standKarte(s.ordner, d.titel[nr], ab, stelle, !fertig ? "Weiter, wo du warst" : nr ? "Weiter mit dem nächsten Titel" : "Noch einmal von vorn"));
    } catch (f) { fehler(f); }
  }

  /* ---------------------------------------------------------------- 2. Zeit wählen (Pflicht vor dem Losspielen) */
  function frageSchlaf(weiter, karte = null) {
    const zeiten = SCHLAF_WAHL.filter((m) => m <= z.maxMin);
    if (!zeiten.length) zeiten.push(z.maxMin);
    const start = zeiten.includes(30) ? 30 : zeiten[zeiten.length - 1];
    const zu = () => { wahlBox.hidden = true; tafel.hidden = false; z.wahlOffen = null; };
    const los = (m) => {
      zu();
      z.gestartet = true; z.ausCountdown = 0;
      z.schlafEnde = Date.now() + m * MINUTE_MS;
      z.ausblendenMs = Math.min(AUSBLENDEN_S * 1000, m * MINUTE_MS / 5);
      weiter();
    };
    const knoepfe = zeiten.map((m) => waehlbar(el("button", { class: "gn-zeit", type: "button", tabindex: "-1", "data-min": String(m) }, el("b", { text: m < 60 ? String(m) : String(m / 60).replace(".", ",") }), el("small", { text: m < 60 ? "min" : "h" })), () => los(m), { name: minuten(m) }));
    wahlBox.replaceChildren(...[el("h1", { text: "Wie lange möchtest du hören?" }), karte, el("div", { class: "gn-zeiten" }, ...knoepfe),
      z.laenger ? el("p", { class: "hb-laenger", text: "Morgen ist frei – heute darfst du länger hören." }) : null,
      el("p", { class: "gn-dann", text: "Dann geht das Bild aus, und es hört von allein auf." }),
      el("div", { class: "b-hilfe gn-hilfe" }, tastenHilfe(el("span", { text: "Pfeile wählen · OK Gute Nacht · STOP etwas anderes" })))].filter(Boolean));
    wahlBox.hidden = false; tafel.hidden = true;
    const f = seitenFokus(wahlBox, { ton });
    f.waehle(knoepfe[zeiten.indexOf(start)]);
    z.wahlOffen = (t) => {
      if (t === "Escape" || t === "Backspace") { zu(); ton("bewegen"); if (!z.jetzt) heim(); return true; }
      if (ABSPIELEN.has(t) || t === " ") { f.jetzt()?.__ok?.(f.jetzt()); return true; }
      f.taste(t);
      return true;
    };
  }

  /* ---------------------------------------------------------------- 3. Hören */
  /* v9: Lautstärke aus der restlichen Hörzeit - am Ende unmerklich leiser (Quadrat: das Ohr hört es gleichmäßig). Gilt auch,
     wenn mitten im Leiserwerden der nächste Titel beginnt: Er startet leise, nicht laut. */
  const soll = () => {
    const rest = z.schlafEnde ? z.schlafEnde - Date.now() : Infinity;
    return rest >= z.ausblendenMs ? 1 : Math.max(0, rest / z.ausblendenMs) ** 2;
  };
  function spiele(titel, nr, ordner, ab, { quelle = buecher, was = "", bild = null } = {}) {
    Object.assign(z, { wiedergabe: titel, nr, ordner, quelle, was, bild });
    if (!z.startZeit || nr === 0) z.startZeit = Date.now();
    const t = titel[nr];
    audio.src = quelle.datei(t.pfad);
    audio.volume = soll();
    if (ab) audio.addEventListener("loadedmetadata", () => { audio.currentTime = Math.min(ab, (audio.duration || ab + 1) - 1); }, { once: true });
    audio.play().catch((f) => { if (f.name === "NotAllowedError") api.hinweis("Drück noch einmal auf PLAY, dann geht es los."); });
    licht(false);
    hoeren();
    z.schwarzAb = Date.now() + SCHWARZ_NACH_S * 1000;
  }
  const wechsle = (nr) => spiele(z.wiedergabe, nr, z.ordner, 0, { quelle: z.quelle, was: z.was, bild: z.bild });
  function hoeren() {
    const t = z.wiedergabe[z.nr], musik = z.quelle === lieder, name = ohneEndung(t.name), ordner = musik ? z.was : z.ordner ? lesbar(z.ordner.split("/").pop()) : "";
    const cover = musik ? titelbild({ art: "album", id: z.bild?.id, name: z.was, symbol: z.bild?.symbol, bild: z.bild?.bild }, true) : buchBild(z.ordner || t.pfad, ordner || name);
    if (musik && z.bild?.farbe) cover.style.setProperty("--grund", z.bild.farbe);
    const taste = (id, symbol, info, tun, klasse = "") => { const k = waehlbar(el("button", { class: "gn-rund " + klasse, type: "button", tabindex: "-1", "data-id": id }, zeichen(symbol)), tun, { name: info }); k.setAttribute("aria-label", info); return k; };
    spielbild = { balken: el("span"), zeit: el("div", { class: "hb-zeit" }), pause: taste("pause", "pause", "Anhalten", () => (audio.paused ? wiederAb() : anhalten()), "gross") };
    spielbild.pause.dataset.start = "";
    const gewaehlt = z.seite === "hoeren" ? fokus.jetzt()?.dataset.id : "";
    zeige("hoeren", "Schlaf gut!", [el("div", { class: "gn-hoeren" }, el("div", { class: "gn-cover" }, cover), el("div", { class: "hb-titel", text: name }), el("div", { class: "hb-ordner", text: ordner === name ? "" : ordner }),
      el("div", { class: "hb-balken" }, spielbild.balken), spielbild.zeit,
      el("div", { class: "gn-tasten" }, ...(z.wiedergabe.length > 1 ? [taste("davor", "davor", "Titel davor", () => titelWechsel(-1))] : []), spielbild.pause, ...(z.wiedergabe.length > 1 ? [taste("danach", "danach", "nächster Titel", () => titelWechsel(1))] : [])))],
    gewaehlt, "OK anhalten · Spultasten 30 Sekunden · STOP etwas anderes");
  }
  function titelWechsel(r) {
    const neu = r > 0 ? z.nr + 1 : audio.currentTime > 5 ? z.nr : z.nr - 1;
    if (neu < 0 || neu >= z.wiedergabe.length) return;
    const warDunkel = !schwarz.hidden;
    wechsle(neu);
    if (warDunkel) dunkel(true);
  }
  function anhalten() {
    audio.pause();
    z.schlafEnde = 0;            /* nächstes PLAY fragt wieder nach der Zeit */
    licht(true);
    merke(true);
  }
  const wiederAb = () => frageSchlaf(() => { audio.volume = soll(); audio.play().catch(() => {}); licht(false); z.schwarzAb = Date.now() + SCHWARZ_NACH_S * 1000; });

  function merke(sofort) {
    const t = z.wiedergabe[z.nr], musik = z.quelle === lieder;
    if (!sofort && Date.now() - z.zuletztGemerkt < 15000) return;
    if (!t && schwarz.hidden) return;
    z.zuletztGemerkt = Date.now();
    /* Musik hat keine Stelle zum Weiterhören; der Server erfährt nur, dass etwas läuft */
    const wo = t && !musik ? { ordner: z.ordner, titel: t.pfad, sekunde: Math.floor(audio.currentTime || 0), dauer: Number.isFinite(audio.duration) ? Math.floor(audio.duration) : 0 } : { ordner: "", titel: "", sekunde: 0, dauer: 0 };
    if (wo.titel) { z.stand = { ordner: wo.ordner, titel: wo.titel, sekunde: wo.sekunde }; z.fortschritt[wo.titel] = { sekunde: wo.sekunde, dauer: wo.dauer || z.fortschritt[wo.titel]?.dauer || 0 }; }
    api.sende("/api/hoerbuch/stand", { app: app.id, ...wo, was: musik ? z.was : "", spielt: Boolean(t) && !audio.paused, dunkel: !schwarz.hidden }).catch(protokoll("hoerbuch/stand"));
  }

  /* Automatisch geöffnet, aber niemand wählt: kleine Alarme, dann Countdown, dann Fernseher aus */
  function automatik() {
    const offenMin = (Date.now() - z.offenSeit) / MINUTE_MS;
    if (z.alarme < ALARM_MIN.length && offenMin >= ALARM_MIN[z.alarme]) {
      z.alarme++;
      ton("ok", { laut: 0.12 });
      api.hinweis("🌙 Such dir noch aus, wie lange du hören möchtest.", 8000);
    }
    if (offenMin >= AUS_NACH_MIN && !z.ausCountdown) {
      z.ausCountdown = Date.now() + AUS_COUNTDOWN_S * 1000;
      wahlBox.hidden = true; tafel.hidden = false; z.wahlOffen = null;
      if (!z.jetzt) heim();
    }
    if (z.ausCountdown) {
      const rest = Math.ceil((z.ausCountdown - Date.now()) / 1000);
      schlafAnzeige.textContent = `Der Fernseher geht in ${Math.max(0, rest)} s aus – drück OK für eine Geschichte`;
      if (rest <= 0) {
        z.gestartet = true;                                /* nichts mehr automatisch */
        dunkel(true);
        schlafEnde("niemand-gewaehlt");
      }
    }
  }

  audio.addEventListener("ended", () => {
    const warDunkel = !schwarz.hidden, gespielt = (Date.now() - (z.startZeit || 0)) / 1000;
    const musikWeiter = z.quelle === lieder && z.schlafEnde && gespielt > 60;                 /* Musik fängt wieder von vorn an, bis die Zeit um ist */
    if (z.nr + 1 < z.wiedergabe.length || musikWeiter) {
      wechsle((z.nr + 1) % z.wiedergabe.length);
      if (warDunkel) dunkel(true);                         /* im Dunkeln bleibt es dunkel */
      return;
    }
    /* 6.1: Zu Ende, während das Kind einschläft (Bild dunkel oder Schlaf-Zeit läuft): wie das Ende der Schlaf-Zeit -
       der Fernseher geht aus (der Server lässt ihn an, wenn der Wecker ihn sonst nicht wecken könnte) */
    /* 8.0.3: Nur ein echtes Ende im Einschlafen schaltet aus. Endet ein Titel gleich nach dem Start (kaputte/leere Datei,
       nichts geladen), bleibt der Fernseher an - vorher ging er dann nach Sekunden aus. */
    const imSchlaf = (warDunkel || Boolean(z.schlafEnde)) && gespielt > 60;
    z.schlafEnde = 0; merke(true);
    if (imSchlaf) { dunkel(true); schlafEnde("ende"); }
    else { dunkel(false); licht(true); api.hinweis(gespielt <= 60 ? "Das lässt sich gerade nicht abspielen – such dir etwas anderes aus." : "Das Hörbuch ist zu Ende."); }
  });
  audio.addEventListener("error", () => { if (audio.getAttribute("src")) api.hinweis("Diese Datei lässt sich nicht abspielen."); });

  function wecke() {
    const warSchwarz = !schwarz.hidden;
    dunkel(false);
    if (!audio.paused) z.schwarzAb = Date.now() + SCHWARZ_NACH_S * 1000;
    return warSchwarz;
  }

  /* ---------------------------------------------------------------- Takt (1 s) */
  const takt = setInterval(() => {
    const laeuft = !audio.paused && z.nr >= 0, dauer = audio.duration || 0;
    const rest = z.schlafEnde ? (z.schlafEnde - Date.now()) / 1000 : 0;
    if (spielbild) {
      spielbild.balken.style.width = dauer ? `${Math.min(100, audio.currentTime / dauer * 100)}%` : "0";
      spielbild.zeit.textContent = `${zeit(audio.currentTime)} von ${zeit(dauer)}` + (z.wiedergabe.length > 1 ? `  ·  ${z.nr + 1}. von ${z.wiedergabe.length}` : "") + (laeuft ? "" : "  ·  angehalten");
      const symbol = laeuft ? "pause" : "play";
      if (spielbild.pause.dataset.symbol !== symbol) { spielbild.pause.dataset.symbol = symbol; spielbild.pause.replaceChildren(zeichen(symbol)); }
    }
    schlafAnzeige.textContent = laeuft && z.schlafEnde ? `Hört auf in ${zeit(rest)}` + (z.schwarzAb && schwarz.hidden ? `  ·  Bild geht in ${Math.max(0, Math.ceil((z.schwarzAb - Date.now()) / 1000))} s aus` : "") : "";
    if (laeuft && z.schwarzAb && Date.now() >= z.schwarzAb && schwarz.hidden && !z.wahlOffen) dunkel(true);
    if (!schwarz.hidden || laeuft) merke(false);           /* Server weiß: Einschlafbild, keine Töne */
    if (opt.automatisch && !z.gestartet) automatik();
    if (laeuft && z.schlafEnde) {
      audio.volume = soll();
      if (rest <= 0) {
        audio.pause();
        z.schlafEnde = 0;
        merke(true);
        dunkel(true);
        schlafEnde();
      }
    }
  }, 1000);

  /* 9.1.1: aus der Musik-Kachel mit einem Buch in der Hand - nur noch nach der Zeit fragen */
  async function mitBuch(pfad) {
    const einzeln = DATEI.test(pfad), ordner = einzeln ? pfad.split("/").slice(0, -1).join("/") : pfad, d = await buecher.liste(ordner);
    if (z.geschlossen) return;
    if (!d.titel.length) { heim(); await buchOeffnen(pfad); return; }
    const zuletzt = d.titel.findIndex((t) => t.pfad === z.stand?.titel);
    geschichte(d.titel, einzeln ? Math.max(0, d.titel.findIndex((t) => t.pfad === pfad)) : Math.max(0, zuletzt), ordner);
  }
  stilLaden("/css/shop.css").then(() => stilLaden("/css/nacht.css")).then(async () => {
    if (z.geschlossen) return;
    box.replaceChildren(el("div", { class: "gn-zimmer" }), lampe, tafel, wahlBox, schwarz);
    try {
      await lade();
      if (z.geschlossen) return;
      if (opt.buch) await mitBuch(opt.buch);
      else { heim(); if (opt.weiter && z.stand?.titel) await weiterhoeren(); }
    } catch (f) { inhalt.replaceChildren(el("div", { class: "b-leer" }, franzi("traurig"), el("div", { text: f.message }), el("div", { class: "leise", text: "Bitte später noch einmal versuchen." }))); }
  });

  function zurueck() {
    if (z.seite === "hoeren") { if (!audio.paused) anhalten(); z.schlafEnde = 0; audio.pause(); spielbild = null; z.nr = -1; ton("bewegen"); heim(); return true; }
    const seite = z.weg.pop();
    if (!seite) return false;                                /* STOP auf der Auswahl schließt */
    ton("bewegen"); seite();
    return true;
  }
  return {
    taste(t) {
      if (z.wahlOffen) return z.wahlOffen(t);
      const warSchwarz = wecke();
      if (ABSPIELEN.has(t) || (ANHALTEN.has(t) && audio.paused)) {
        if (z.nr < 0) { fokus.jetzt()?.__ok?.(fokus.jetzt()); return true; }          /* nichts läuft: das Gewählte nehmen */
        if (!audio.paused && t === "MediaPlayPause") { anhalten(); return true; }
        if (audio.paused) wiederAb();
        return true;
      }
      if (ANHALTEN.has(t)) { anhalten(); return true; }
      if (t === "MediaFastForward") { audio.currentTime = Math.min((audio.duration || 0) - 1, audio.currentTime + SPRUNG_S); return true; }
      if (t === "MediaRewind") { audio.currentTime = Math.max(0, audio.currentTime - SPRUNG_S); return true; }
      if ((t === "MediaTrackNext" || t === "MediaTrackPrevious") && z.nr >= 0) { titelWechsel(t === "MediaTrackNext" ? 1 : -1); return true; }
      if (warSchwarz) return true;                           /* erste Taste im Dunkeln weckt nur */
      if (t === "Escape" || t === "Backspace") return zurueck();
      /* von der breiten Karte „Weiter“ geht es zum ersten Cover, nicht zu dem in der Mitte darunter */
      const erstes = t === "ArrowDown" && fokus.jetzt()?.classList.contains("gn-weiter") && inhalt.querySelector(".rg-karte");
      if (erstes) { fokus.waehle(erstes); ton("bewegen"); } else fokus.taste(t === " " ? "Enter" : t);
      if (/^Arrow/.test(t)) begleiten();
      return true;
    },
    schliesse() {
      if (z.geschlossen) return;
      z.geschlossen = true;
      clearInterval(takt);
      dunkel(false);
      if (z.nr >= 0) merke(true);
      audio.pause();
      audio.removeAttribute("src");
      audio.load();
    },
  };
}
