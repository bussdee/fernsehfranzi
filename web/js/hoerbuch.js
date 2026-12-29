/* FernsehFranzi 3.3 - Hörbücher: Ordner im Netzwerk (FileBrowser-Freigabe) mit Wiedergabeliste und Sleep-Timer.
 *
 * Bedienung (Pfeile bleiben immer Navigation):
 *   ↑ ↓ Liste · OK öffnen/abspielen · ← oder Zurück-Taste: Ordner hoch · STOP: schließen
 *   PLAY: abspielen - vorher IMMER die Sleep-Zeit wählen · PAUSE: anhalten (Sleep-Timer endet)
 *   ⏩ / ⏪: 30 Sekunden vor/zurück
 * Nach dem Start zählt 30 Sekunden herunter, dann wird das Bild schwarz (zum Einschlafen). Eine Taste weckt es.
 * Läuft der Sleep-Timer ab: eine Minute lang unmerklich leiser werden, anhalten, Stelle merken, Fernseher aus.
 * 3.4: Einschlafbild = dunkler Sternenhimmel. Gute Nacht (opt.weiter) fragt sofort nach der Zeit und hört weiter,
 * wo am Vorabend aufgehört wurde. Automatisch geöffnet (opt.automatisch) und niemand wählt: kleiner Alarm nach
 * 5, 15 und 25 Minuten, nach 30 Minuten ein Countdown, dann Fernseher aus.
 */
import { el, lesbar, tastenHilfe } from "./gemeinsam.js";
import { ton } from "./spiele/kern.js";
import { starte as sternenhimmel } from "./sternenhimmel.js";
import { fehlerZeile } from "./spiele/seite.js";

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

export function oeffneHoerbuch(box, api, app, opt = {}) {
  const audio = new Audio();
  audio.preload = "auto";
  const kopfTitel = el("h2", { text: "🎧 " + app.name });
  const ort = el("div", { class: "hb-ort" });
  const hilfe = tastenHilfe(el("div", { class: "hilfe", text: "↑ ↓ wählen · OK öffnen · PLAY/PAUSE · ⏪ ⏩ 30 s · STOP schließen" }));
  const liste = el("div", { class: "hb-liste" });
  const titelAnzeige = el("div", { class: "hb-titel", text: "Such dir ein Hörbuch aus" });
  const ordnerAnzeige = el("div", { class: "hb-ordner" });
  const balken = el("div", { class: "hb-balken" }, el("span"));
  const zeitAnzeige = el("div", { class: "hb-zeit" });
  const schlafAnzeige = el("div", { class: "hb-schlaf" });
  const coverGross = el("img", { class: "hb-cover-gross", alt: "", hidden: true });
  coverGross.addEventListener("error", () => { coverGross.hidden = true; symbolGross.hidden = false; });
  coverGross.addEventListener("load", () => { coverGross.hidden = false; symbolGross.hidden = true; });
  const symbolGross = el("div", { class: "hb-symbol", text: "🌙" });
  /* 4.0: Cover des Ordners groß rechts (Hörbuch, das läuft - sonst der geöffnete Ordner) */
  const zeigeCover = (ordner) => {
    const neu = ordner ? `/api/hoerbuch/cover?app=${encodeURIComponent(app.id)}&pfad=${encodeURIComponent(ordner)}` : "";
    if (!neu) { coverGross.hidden = true; symbolGross.hidden = false; coverGross.removeAttribute("src"); return; }
    if (coverGross.getAttribute("src") !== neu) coverGross.src = neu;
  };
  const spieler = el("div", { class: "hb-spieler" }, coverGross, symbolGross,
    titelAnzeige, ordnerAnzeige, balken, zeitAnzeige, schlafAnzeige);
  const himmel = el("canvas", { class: "hb-himmel" });
  const schwarz = el("div", { class: "hb-schwarz", hidden: true }, himmel);
  let himmelStopp = null;
  const dunkel = (an) => {
    schwarz.hidden = !an;
    if (an && !himmelStopp) { himmelStopp = sternenhimmel(himmel); merke(true); }
    if (!an && himmelStopp) { himmelStopp(); himmelStopp = null; }
  };
  /* 6.1: Schlaf-Zeit vorbei - geht der Fernseher in den Standby, hält auch der Sternenhimmel an (der Pi spart Strom);
     bleibt er wegen des Weckers an, läuft der Nachthimmel weiter */
  /* 8.0.3: Grund mitschicken - das Protokoll zeigt dann, warum der Fernseher ausging */
  const schlafEnde = (grund = "zeit") => api.sende("/api/hoerbuch/schlaf-ende", { grund }).then((a) => {
    if (a?.standby && himmelStopp) { himmelStopp(); himmelStopp = null; }
  }).catch(() => {});
  const wahlBox = el("div", { class: "hb-wahl", hidden: true });
  box.classList.add("hoerbuch");
  box.append(el("div", { class: "overlay-kopf" }, el("div", {}, kopfTitel, ort), hilfe),
    el("div", { class: "hb-flaeche" }, liste, spieler), wahlBox, schwarz);

  const z = {
    pfad: "", eintraege: [], wahl: 0, stand: null, maxMin: 60,
    wiedergabe: [], nr: -1, ordner: "",      /* was gerade läuft */
    schlafEnde: 0, ausblendenMs: 0, laenger: false, schwarzAb: 0, wahlOffen: null, zuletztGemerkt: 0, geschlossen: false,
    erstesLaden: true, offenSeit: Date.now(), alarme: 0, ausCountdown: 0, gestartet: false,
  };

  /* ---------------------------------------------------------------- Liste */
  async function lade(pfad) {
    liste.replaceChildren(el("div", { class: "leise", text: "Einen Moment …" }));
    try {
      const d = await api.hole(`/api/hoerbuch/liste?app=${encodeURIComponent(app.id)}&pfad=${encodeURIComponent(pfad)}`);
      z.pfad = d.pfad; z.stand = d.stand; z.maxMin = d.schlaf_max_min || 60; z.laenger = Boolean(d.schlaf_laenger);
      if (z.nr < 0) zeigeCover(d.cover ? d.pfad : "");
      z.eintraege = [];
      if (d.eltern !== null && d.eltern !== undefined) z.eintraege.push({ art: "hoch", text: "⬆ Zurück", pfad: d.eltern });
      if (!d.pfad && d.stand && d.stand.titel) {
        z.eintraege.push({ art: "weiter", klasse: "weiter", stelle: stelleVon(d.stand, d.fortschritt) });
      }
      for (const o of d.ordner) z.eintraege.push({ art: "ordner", text: "📁 " + lesbar(o.name), pfad: o.pfad });
      d.titel.forEach((t, i) => z.eintraege.push({ art: "titel", text: "🎵 " + ohneEndung(t.name), pfad: t.pfad, i, alle: d.titel }));
      if (!d.ordner.length && !d.titel.length) z.eintraege.push({ art: "leer", text: "Hier sind keine Hörbücher." });
      z.wahl = Math.min(z.wahl, z.eintraege.length - 1);
      ort.textContent = d.pfad ? d.pfad.split("/").map(lesbar).join(" › ") : "";
      zeigeListe();
      if (z.erstesLaden && opt.weiter) {
        const weiter = z.eintraege.findIndex((e) => e.art === "weiter");
        if (weiter >= 0) { z.wahl = weiter; zeigeListe(); aktiviere(); }    /* Gute Nacht: gleich weiterhören */
      }
      z.erstesLaden = false;
    } catch (fehler) {
      liste.replaceChildren(fehlerZeile(fehler, "🌙"));
    }
  }

  function zeigeListe() {
    liste.replaceChildren(...z.eintraege.map((e, i) => {
      const k = el("div", { class: "hb-eintrag" + (e.klasse ? " " + e.klasse : "") + (i === z.wahl ? " gewaehlt" : "") +
                                   (e.art === "titel" && z.wiedergabe[z.nr]?.pfad === e.pfad ? " laeuft" : "") }, el("span", { text: e.text || "" }));
      if (e.art === "weiter") k.replaceChildren(coverKlein(z.stand.ordner, "hb-weiter-klein"), el("div", { class: "hb-name" },
        el("b", { text: "▶ Weiter, wo du warst" }), el("div", { text: [e.stelle.buch, e.stelle.titel].filter(Boolean).join(" – ") }), el("small", { text: stelleText(e.stelle) })));
      if (e.art === "ordner") {                               /* 4.0: Cover statt Ordner-Symbol, wenn es eins gibt */
        k.replaceChildren(el("span", { class: "hb-symbol-klein", text: "📁" }), el("span", { class: "hb-name", text: e.text.replace(/^📁 /, "") }));
        const bild = el("img", { class: "hb-cover", alt: "",
          src: `/api/hoerbuch/cover?app=${encodeURIComponent(app.id)}&pfad=${encodeURIComponent(e.pfad)}` });
        bild.addEventListener("load", () => k.firstChild.replaceWith(bild));
      }
      k.addEventListener("click", () => { z.wahl = i; aktiviere(); });
      return k;
    }));
    liste.children[z.wahl]?.scrollIntoView({ block: "nearest" });
  }

  function aktiviere() {
    const e = z.eintraege[z.wahl];
    if (!e) return;
    if (e.art === "hoch" || e.art === "ordner") { z.wahl = 0; ton("bewegen"); return lade(e.pfad); }
    if (e.art === "weiter") {
      const s = z.stand, ordner = s.ordner;
      return api.hole(`/api/hoerbuch/liste?app=${encodeURIComponent(app.id)}&pfad=${encodeURIComponent(ordner)}`)
        .then((d) => {
          let nr = d.titel.findIndex((t) => t.pfad === s.titel), ab = s.sekunde;
          if (nr < 0) { api.hinweis("Das Hörbuch gibt es nicht mehr."); return; }
          /* v9: fertig gehört (zu Ende eingeschlafen): der nächste Titel, nach dem letzten wieder von vorn.
             Im allerletzten Titel zählt auch die letzte Minute, sonst wäre gleich nach dem Start schon Schluss. */
          const { dauer } = e.stelle, fertig = e.stelle.fertig || (nr === d.titel.length - 1 && dauer > 120 && ab > dauer - 60);
          if (fertig) { nr = (nr + 1) % d.titel.length; ab = 0; }
          frageSchlaf(() => spiele(d.titel, nr, ordner, ab), weiterKarte(ordner, d.titel[nr], ab, { ...e.stelle, fertig }, nr));
        }).catch((f) => api.hinweis(f.message));
    }
    if (e.art === "titel") frageSchlaf(() => spiele(e.alle, e.i, z.pfad, 0));
  }

  /* v9: „Weiter, wo du warst“ - Buch, Titel und Stelle, so groß, dass man es auch müde erkennt */
  function stelleVon(stand, fortschritt) {
    const teile = stand.titel.split("/"), titel = ohneEndung(teile.pop()), dauer = fortschritt?.[stand.titel]?.dauer || 0;
    return { buch: teile.pop() || "", titel, sekunde: stand.sekunde, dauer, fertig: dauer > 0 && stand.sekunde >= dauer - ENDE_S };
  }
  const stelleText = (s) => (s.fertig ? "fertig gehört" : zeit(s.sekunde) + (s.dauer ? " von " + zeit(s.dauer) : ""));
  const coverUrl = (ordner) => `/api/hoerbuch/cover?app=${encodeURIComponent(app.id)}&pfad=${encodeURIComponent(ordner)}`;
  function coverKlein(ordner, klasse) {
    const platz = el("div", { class: klasse, text: "🌙" });
    if (ordner) {
      const bild = el("img", { class: klasse, alt: "", src: coverUrl(ordner) });
      bild.addEventListener("load", () => platz.replaceWith(bild), { once: true });
    }
    return platz;
  }
  function weiterKarte(ordner, titel, ab, stelle, nr) {
    const dauer = stelle.fertig ? 0 : stelle.dauer;
    return el("div", { class: "hb-weiter-karte" }, coverKlein(ordner, "hb-weiter-cover"),
      el("div", { class: "hb-weiter-text" },
        el("div", { class: "hb-weiter-kopf", text: !stelle.fertig ? "Weiter, wo du warst" : nr ? "Weiter mit dem nächsten Titel" : "Noch einmal von vorn" }),
        el("div", { class: "hb-weiter-buch", text: stelle.buch || ohneEndung(titel.name) }),
        stelle.buch ? el("div", { class: "hb-weiter-titel", text: ohneEndung(titel.name) }) : null,
        ab ? el("div", { class: "hb-weiter-stelle" }, dauer ? el("div", { class: "hb-balken" }, el("span", { style: `width:${Math.min(100, ab / dauer * 100)}%` })) : null,
          el("span", { text: zeit(ab) + (dauer ? " von " + zeit(dauer) : "") })) : null));
  }

  /* ---------------------------------------------------------------- Sleep-Zeit wählen (Pflicht bei PLAY) */
  function frageSchlaf(weiter, karte = null) {
    const zeiten = SCHLAF_WAHL.filter((m) => m <= z.maxMin);
    if (!zeiten.length) zeiten.push(z.maxMin);
    let i = Math.min(zeiten.indexOf(30) >= 0 ? zeiten.indexOf(30) : zeiten.length - 1, zeiten.length - 1);
    const knoepfe = zeiten.map((m) => el("div", { class: "knopf", text: m < 60 ? `${m} min` : `${m / 60} h`.replace(".5", ",5") }));
    knoepfe.forEach((k, n) => k.addEventListener("click", () => { i = n; bestaetige(); }));
    const zeige = () => knoepfe.forEach((k, n) => k.classList.toggle("gewaehlt", n === i));
    wahlBox.replaceChildren(el("div", { class: "hb-wahl-karte" }, karte,
      el("h3", { text: "🌙 Wie lange möchtest du hören?" }),
      el("div", { class: "knopfreihe" }, ...knoepfe),
      z.laenger ? el("p", { class: "hb-laenger", text: "✨ Morgen ist frei – heute darfst du länger hören." }) : null,
      tastenHilfe(el("p", { class: "leise", text: `← → wählen · OK starten · STOP ${karte ? "anderes Hörbuch" : "abbrechen"}. Danach geht das Bild aus, das Hörbuch hört von allein auf.` }))));
    wahlBox.hidden = false;
    zeige();
    const bestaetige = () => {
      wahlBox.hidden = true; z.wahlOffen = null;
      z.gestartet = true; z.ausCountdown = 0;
      z.schlafEnde = Date.now() + zeiten[i] * MINUTE_MS;
      z.ausblendenMs = Math.min(AUSBLENDEN_S * 1000, zeiten[i] * MINUTE_MS / 5);
      weiter();
    };
    z.wahlOffen = (t) => {
      if (t === "ArrowLeft" || t === "ArrowUp") { i = (i + zeiten.length - 1) % zeiten.length; zeige(); ton("bewegen"); }
      else if (t === "ArrowRight" || t === "ArrowDown") { i = (i + 1) % zeiten.length; zeige(); ton("bewegen"); }
      else if (t === "Enter" || t === " " || ABSPIELEN.has(t)) bestaetige();
      else if (t === "Escape" || t === "Backspace") { wahlBox.hidden = true; z.wahlOffen = null; }
      return true;
    };
  }

  /* ---------------------------------------------------------------- Wiedergabe */
  /* v9: Lautstärke aus der restlichen Hörzeit - am Ende unmerklich leiser (Quadrat: das Ohr hört es gleichmäßig). Gilt auch,
     wenn mitten im Leiserwerden der nächste Titel beginnt: Er startet leise, nicht laut. */
  const soll = () => {
    const rest = z.schlafEnde ? z.schlafEnde - Date.now() : Infinity;
    return rest >= z.ausblendenMs ? 1 : Math.max(0, rest / z.ausblendenMs) ** 2;
  };
  function spiele(titel, nr, ordner, ab) {
    z.wiedergabe = titel; z.nr = nr; z.ordner = ordner;
    if (!z.startZeit || nr === 0) z.startZeit = Date.now();
    const t = titel[nr];
    audio.src = `/api/hoerbuch/datei?app=${encodeURIComponent(app.id)}&pfad=${encodeURIComponent(t.pfad)}`;
    audio.volume = soll();
    if (ab) audio.addEventListener("loadedmetadata", () => { audio.currentTime = Math.min(ab, (audio.duration || ab + 1) - 1); }, { once: true });
    audio.play().catch((f) => api.hinweis("Abspielen geht gerade nicht: " + f.message));
    titelAnzeige.textContent = ohneEndung(t.name);
    zeigeCover(ordner);
    ordnerAnzeige.textContent = ordner ? lesbar(ordner.split("/").pop()) : "";
    z.schwarzAb = Date.now() + SCHWARZ_NACH_S * 1000;
    zeigeListe();
  }

  function weiterAbspielen() {
    if (z.nr < 0) return;
    audio.volume = soll();
    audio.play().catch(() => {});
    z.schwarzAb = Date.now() + SCHWARZ_NACH_S * 1000;
  }

  function anhalten() {
    audio.pause();
    z.schlafEnde = 0;            /* nächstes PLAY fragt wieder nach der Zeit */
    merke(true);
  }

  function merke(sofort) {
    const t = z.wiedergabe[z.nr];
    if (!sofort && Date.now() - z.zuletztGemerkt < 15000) return;
    if (!t && schwarz.hidden) return;
    z.zuletztGemerkt = Date.now();
    api.sende("/api/hoerbuch/stand", { app: app.id, ordner: t ? z.ordner : "", titel: t ? t.pfad : "",
                                        sekunde: t ? Math.floor(audio.currentTime || 0) : 0,
                                        dauer: t && Number.isFinite(audio.duration) ? Math.floor(audio.duration) : 0,
                                        spielt: Boolean(t) && !audio.paused, dunkel: !schwarz.hidden }).catch(() => {});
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
      wahlBox.hidden = true; z.wahlOffen = null;
    }
    if (z.ausCountdown) {
      const rest = Math.ceil((z.ausCountdown - Date.now()) / 1000);
      schlafAnzeige.textContent = `🌙 Der Fernseher geht in ${Math.max(0, rest)} s aus – drück PLAY für ein Hörbuch`;
      if (rest <= 0) {
        z.gestartet = true;                                /* nichts mehr automatisch */
        dunkel(true);
        schlafEnde("niemand-gewaehlt");
      }
    }
  }

  audio.addEventListener("ended", () => {
    if (z.nr + 1 < z.wiedergabe.length) {
      const warDunkel = !schwarz.hidden;
      spiele(z.wiedergabe, z.nr + 1, z.ordner, 0);
      if (warDunkel) dunkel(true);                         /* im Dunkeln bleibt es dunkel */
    }
    else {
      /* 6.1: Zu Ende, während das Kind einschläft (Bild dunkel oder Schlaf-Zeit läuft): wie das Ende der Schlaf-Zeit -
         der Fernseher geht aus (der Server lässt ihn an, wenn der Wecker ihn sonst nicht wecken könnte) */
      /* 8.0.3: Nur ein echtes Ende im Einschlafen schaltet aus. Endet ein Titel gleich nach dem Start (kaputte/leere Datei,
         nichts geladen), bleibt der Fernseher an - vorher ging er dann nach Sekunden aus. */
      const gespielt = (Date.now() - (z.startZeit || 0)) / 1000;
      const imSchlaf = (!schwarz.hidden || Boolean(z.schlafEnde)) && gespielt > 60;
      z.schlafEnde = 0; merke(true);
      if (imSchlaf) { dunkel(true); schlafEnde("ende"); }
      else { dunkel(false); api.hinweis(gespielt <= 60 ? "Dieses Hörbuch lässt sich gerade nicht abspielen – such dir ein anderes aus." : "Das Hörbuch ist zu Ende."); }
    }
  });
  audio.addEventListener("error", () => { if (audio.src) api.hinweis("Diese Datei lässt sich nicht abspielen."); });

  function wecke() {
    const warSchwarz = !schwarz.hidden;
    dunkel(false);
    if (!audio.paused) z.schwarzAb = Date.now() + SCHWARZ_NACH_S * 1000;
    return warSchwarz;
  }

  /* ---------------------------------------------------------------- Takt (1 s) */
  const takt = setInterval(() => {
    const laeuft = !audio.paused && z.nr >= 0;
    const dauer = audio.duration || 0;
    balken.firstChild.style.width = dauer ? `${Math.min(100, audio.currentTime / dauer * 100)}%` : "0";
    zeitAnzeige.textContent = z.nr >= 0 ? `${zeit(audio.currentTime)} / ${zeit(dauer)}  ·  Titel ${z.nr + 1} von ${z.wiedergabe.length}` +
                                          (laeuft ? "" : "  ·  angehalten") : "";
    const rest = z.schlafEnde ? (z.schlafEnde - Date.now()) / 1000 : 0;
    schlafAnzeige.textContent = laeuft && z.schlafEnde ? `🌙 Hört auf in ${zeit(rest)}` +
      (z.schwarzAb && schwarz.hidden ? `  ·  Bild geht in ${Math.max(0, Math.ceil((z.schwarzAb - Date.now()) / 1000))} s aus` : "") : "";
    if (laeuft && z.schwarzAb && Date.now() >= z.schwarzAb && schwarz.hidden && !z.wahlOffen) dunkel(true);
    if (!schwarz.hidden) merke(false);                     /* Server weiß: Einschlafbild, keine Töne */
    if (opt.automatisch && !z.gestartet) automatik();
    if (laeuft) merke(false);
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
    const einzeln = /\.(mp3|m4a|m4b|ogg|opus|aac|wav|flac)$/i.test(pfad);
    await lade(einzeln ? pfad.split("/").slice(0, -1).join("/") : pfad);
    const i = z.eintraege.findIndex((e) => e.art === "titel" && (!einzeln || e.pfad === pfad));
    if (i < 0) return;
    z.wahl = i; zeigeListe();
    /* angefangen? dann dort weiter, wo die letzte Stelle in diesem Buch ist */
    const s = z.stand, nr = s ? z.eintraege.findIndex((e) => e.art === "titel" && e.pfad === s.titel) : -1;
    if (nr >= 0 && (!einzeln || s.titel === pfad)) { z.wahl = nr; zeigeListe(); const e = z.eintraege[nr]; frageSchlaf(() => spiele(e.alle, e.i, z.pfad, s.sekunde)); } else aktiviere();
  }
  if (opt.buch) mitBuch(opt.buch); else lade("");

  return {
    taste(t) {
      if (z.wahlOffen) return z.wahlOffen(t);
      const warSchwarz = wecke();
      if (ABSPIELEN.has(t) || (ANHALTEN.has(t) && audio.paused)) {
        if (z.nr < 0) { aktiviere(); return true; }          /* nichts gewählt: gewählten Eintrag starten */
        if (!audio.paused && t === "MediaPlayPause") { anhalten(); return true; }
        if (!audio.paused) return true;
        frageSchlaf(weiterAbspielen);
        return true;
      }
      if (ANHALTEN.has(t)) { anhalten(); return true; }
      if (t === "MediaFastForward") { audio.currentTime = Math.min((audio.duration || 0) - 1, audio.currentTime + SPRUNG_S); return true; }
      if (t === "MediaRewind") { audio.currentTime = Math.max(0, audio.currentTime - SPRUNG_S); return true; }
      if ((t === "MediaTrackNext" || t === "MediaTrackPrevious") && z.nr >= 0) {   /* 4.1: Tastatur ⏮ ⏭ = Titel */
        const neu = t === "MediaTrackNext" ? z.nr + 1 : (audio.currentTime > 5 ? z.nr : z.nr - 1);
        if (neu >= 0 && neu < z.wiedergabe.length) { const warDunkel = !schwarz.hidden; spiele(z.wiedergabe, neu, z.ordner, 0); if (warDunkel) dunkel(true); }
        return true;
      }
      if (warSchwarz) return true;                           /* erste Taste im Dunkeln weckt nur */
      if (t === "ArrowUp") { z.wahl = Math.max(0, z.wahl - 1); zeigeListe(); ton("bewegen"); return true; }
      if (t === "ArrowDown") { z.wahl = Math.min(z.eintraege.length - 1, z.wahl + 1); zeigeListe(); ton("bewegen"); return true; }
      if (t === "Enter" || t === " ") { aktiviere(); return true; }
      if ((t === "ArrowLeft" || t === "Backspace") && z.pfad) {
        const hoch = z.eintraege.find((e) => e.art === "hoch");
        if (hoch) { z.wahl = 0; lade(hoch.pfad); }
        return true;
      }
      if (t === "ArrowLeft" || t === "ArrowRight") return true;
      return t !== "Escape" && t !== "Backspace";             /* STOP schließt */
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
