/* FernsehFranzi 9.2 - Musik (Kachel „Musik“): eine Bühne und zwei Regale.
 *
 * Oben auf der Bühne steht groß, was läuft (oder wo es weitergeht), mit Franzi und den Farben des Covers. Darunter „Meine Musik“ und „Meine Hörbücher“.
 * OK auf einem Cover öffnet Album oder Hörbuch mit allen Liedern, ⭐ merkt ein Lied. Shop und Gute Nacht stehen oben rechts.
 * Tasten: Pfeile wählen · OK · PLAY/PAUSE · ⏩/⏭ nächster Titel · ⏪/⏮ vorheriger · STOP zurück/schließen.
 * Der Server liefert nur Freigegebenes (archiv.py); gemerkt werden Stand (Weiterhören) und Lieblingslieder.
 */
import { el, lesbar, bild, franzi, tastenHilfe } from "./gemeinsam.js";
import { ton } from "./spiele/kern.js";
import { knopf, waehlbar, zeichen, seitenFokus } from "./bausteine.js";
import { stilLaden, regal, regalKarte, mehrKarte, titelbild, viele } from "./regal.js";

const ohneEndung = (n) => String(n).replace(/\.[^.]+$/, "");
const HOERBUCH = "gute-nacht";                 /* die Ordner der Hörbücher gehören zu dieser App */
const buchName = (p) => lesbar(ohneEndung(p.split("/").pop() || ""));
/* 8.0.13/8.0.17: Pfade aus der 2., 3. … Quelle beginnen mit "@2/" - für Anzeige und Album weglassen */
const ohneQuelle = (p) => String(p).replace(/^@\d\//, "");
const alsTitel = (p) => ({ pfad: p, name: ohneEndung(p.split("/").pop()), album: ohneQuelle(p).includes("/") ? ohneQuelle(p).split("/")[0] : "Einzelne Lieder",
                           albumPfad: p.includes("/") ? p.split("/").slice(0, -1).join("/") : "" });
const zeit = (s) => { s = Math.max(0, Math.floor(s || 0)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
const ABSPIELEN = new Set(["MediaPlay", "MediaPlayPause", "p", "P"]);     /* p/P: Start-Knopf am Joypad */
const ANHALTEN = new Set(["MediaPause"]);
const ZUFALL_ALBEN_MAX = 12;

/** Musik-Quelle (auch für die Musikbox bei Franzi): Alben, Titel eines Albums, Cover-Adresse. */
export function musikQuelle(api, appId = "archiv-musik") {
  const q = (pfad) => `app=${encodeURIComponent(appId)}&pfad=${encodeURIComponent(pfad)}`;
  return {
    appId,
    liste: (pfad = "") => api.hole(`/api/hoerbuch/liste?${q(pfad)}`),
    cover: (pfad) => `/api/hoerbuch/cover?${q(pfad)}`,
    datei: (pfad) => `/api/hoerbuch/datei?${q(pfad)}`,
    async titel(pfad) {
      const d = await this.liste(pfad);
      return this.alsTitel(d, pfad);
    },
    alsTitel(d, pfad) {
      return d.titel.map((t) => ({ pfad: t.pfad, name: lesbar(ohneEndung(t.name)), album: lesbar(pfad.split("/").pop() || "Einzelne Lieder"), albumPfad: pfad }));
    },
    /** 8.0.6: alle Lieder unter einem Ordner (Künstler → Alben → Lieder), höchstens `max` - für „Alle Lieder“/Zufall */
    async titelTief(pfad, max = 400, tiefe = 3) {
      const d = await api.hole(`/api/hoerbuch/liste?${q(pfad)}`);
      const aus = d.titel.map((t) => ({ pfad: t.pfad, name: ohneEndung(t.name), album: pfad.split("/").pop() || "Einzelne Lieder", albumPfad: pfad }));
      if (tiefe > 0) for (const o of d.ordner) {
        if (aus.length >= max) break;
        aus.push(...(await this.titelTief(o.pfad, max - aus.length, tiefe - 1)));
      }
      return aus.slice(0, max);
    },
  };
}

/** Wiedergabe mit Warteschlange, Zufall und Wiederholen (auch für die Musikbox). */
export function musikSpieler(api, quelle, beiWechsel = () => {}) {
  const audio = new Audio();
  audio.preload = "auto";
  const s = { liste: [], nr: -1, zufall: false, wiederholen: "aus", gemerkt: 0, original: [] };
  const aktuell = () => s.liste[s.nr] || null;
  const merke = (sofort = false) => {
    const t = aktuell();
    if (!t || t.merken === false || (!sofort && Date.now() - s.gemerkt < 15000)) return;   /* 8.0.285: Band-Songs der Liederbox */
    s.gemerkt = Date.now();
    api.sende("/api/hoerbuch/stand", { app: (t.quelle || quelle).appId, ordner: t.albumPfad || "", titel: t.pfad,
                                        sekunde: Math.floor(audio.currentTime || 0), dauer: Number.isFinite(audio.duration) ? Math.floor(audio.duration) : 0, spielt: !audio.paused }).catch(() => {});
  };
  function spiele(nr, ab = 0) {
    if (nr < 0 || nr >= s.liste.length) return;
    s.nr = nr;
    audio.src = (s.liste[nr].quelle || quelle).datei(s.liste[nr].pfad);
    if (!ab) ab = s.liste[nr].ab || 0;                                /* 9.1.1: Hörbuch-Kapitel gehen dort weiter, wo man war */
    delete s.liste[nr].ab;
    if (ab) audio.addEventListener("loadedmetadata", () => { audio.currentTime = Math.min(ab, (audio.duration || ab + 1) - 1); }, { once: true });
    audio.play().catch((f) => { if (f.name === "NotAllowedError") api.hinweis("Drück noch einmal auf PLAY, dann geht es los."); });      /* kaputte Dateien meldet „error“ unten */
    merke(true);
    beiWechsel();
  }
  const mischen = (liste, vorne) => {
    const rest = liste.filter((t) => t !== vorne);
    for (let i = rest.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [rest[i], rest[j]] = [rest[j], rest[i]]; }
    return vorne ? [vorne, ...rest] : rest;
  };
  const weiter = (richtung) => {
    if (!s.liste.length) return;
    if (richtung < 0 && audio.currentTime > 5) { audio.currentTime = 0; return; }
    let nr = s.nr + richtung;
    if (nr >= s.liste.length) nr = s.wiederholen === "alle" ? 0 : -1;
    if (nr < 0 && richtung < 0) nr = 0;
    if (nr >= 0) spiele(nr);
    else { audio.pause(); merke(true); beiWechsel(); }
  };
  audio.addEventListener("ended", () => (s.wiederholen === "eins" ? spiele(s.nr) : weiter(1)));
  audio.addEventListener("error", () => { if (audio.src && aktuell()) api.hinweis("Dieses Lied lässt sich nicht abspielen."); });
  audio.addEventListener("pause", () => beiWechsel());
  audio.addEventListener("play", () => beiWechsel());
  const uhr = setInterval(() => { if (!audio.paused) merke(); }, 5000);
  return {
    audio, zustand: s, aktuell,
    starte(liste, nr = 0, { zufall = s.zufall, ab = 0 } = {}) {
      s.original = liste.slice();
      s.liste = zufall ? mischen(liste, liste[nr]) : liste.slice();
      s.zufall = zufall;
      spiele(zufall ? 0 : nr, ab);
    },
    umschalten() { if (s.nr < 0) return; if (audio.paused) audio.play().catch(() => {}); else { audio.pause(); merke(true); } },
    weiter, spiele,
    zufall() {
      s.zufall = !s.zufall;
      const t = aktuell();
      if (s.original.length) { s.liste = s.zufall ? mischen(s.original, t) : s.original.slice(); s.nr = t ? s.liste.indexOf(t) : -1; }
      beiWechsel();
    },
    wiederholen() { s.wiederholen = { aus: "alle", alle: "eins", eins: "aus" }[s.wiederholen]; beiWechsel(); },
    /** alles anhalten und vergessen; der Spieler selbst bleibt brauchbar (v10: hintergrundmusik.js) */
    leeren() { merke(true); audio.pause(); s.liste = []; s.original = []; s.nr = -1; audio.removeAttribute("src"); audio.load(); beiWechsel(); },
    stopp() { clearInterval(uhr); merke(true); audio.pause(); audio.removeAttribute("src"); audio.load(); },
  };
}

/** Kräftige Farbe aus einem Cover (nur Farbton und Sättigung; die Helligkeit legt das Blatt fest, damit weiße Schrift immer lesbar ist) */
export function coverFarbe(img) {
  const n = 12, c = Object.assign(document.createElement("canvas"), { width: n, height: n }), g = c.getContext("2d", { willReadFrequently: true });
  try {
    g.drawImage(img, 0, 0, n, n);
    const p = g.getImageData(0, 0, n, n).data, faecher = Array.from({ length: 12 }, () => ({ w: 0, x: 0, y: 0, s: 0 }));
    for (let i = 0; i < p.length; i += 4) {
      const [r, gr, b] = [p[i] / 255, p[i + 1] / 255, p[i + 2] / 255], max = Math.max(r, gr, b), min = Math.min(r, gr, b), d = max - min;
      if (d < 0.08) continue;
      const h = 60 * (max === r ? ((gr - b) / d + 6) % 6 : max === gr ? (b - r) / d + 2 : (r - gr) / d + 4), f = faecher[Math.floor(h / 30) % 12], w = d * max;
      f.w += w; f.x += Math.cos(h * Math.PI / 180) * w; f.y += Math.sin(h * Math.PI / 180) * w; f.s += (d / max) * w;
    }
    const f = faecher.sort((a, b) => b.w - a.w)[0];
    if (f.w < 1.5) return "";                                         /* schwarz-weißes Cover: es bleibt bei der Grundfarbe */
    return `hsl(${Math.round((Math.atan2(f.y, f.x) * 180 / Math.PI + 360) % 360)} ${Math.round(Math.min(72, Math.max(42, f.s / f.w * 100)))}% 34%)`;
  } catch (_) { return ""; }
}

/** ziel: {art: "zufall" | "lieblinge" | "weiter" | "ordner" | "playlist" | "lied", pfade, name} spielt gleich los (Sprachsteuerung);
 *  {art: "oeffnen", karte, zurueck} öffnet ein Album oder Hörbuch aus dem Shop oder „Meine Sachen“ und führt mit STOP dorthin zurück */
export function oeffneMusik(box, api, app, ziel = null) {
  const quellen = { musik: musikQuelle(api, app.id), hoerbuch: musikQuelle(api, HOERBUCH) }, quelle = quellen.musik, buchQuelle = quellen.hoerbuch;
  box.className = "overlay b-wurzel b-seite musik b-rein";
  const kopfText = el("h1", { text: app.name || "Musik" }), wege = el("div", { class: "mb-wege" });
  const flaeche = el("div", { class: "mb-flaeche" }), leiste = el("div", { class: "mb-leiste", hidden: true }), fuss = el("div", { class: "b-hilfe mb-hilfe" });
  const inhalt = el("div", { class: "mb-inhalt" }, el("div", { class: "mb-kopf" }, bild("🎵"), kopfText, wege), flaeche, leiste, fuss);
  const fokus = seitenFokus(inhalt, { ton });
  const z = { seite: "start", einzeln: [], alben: [], stand: null, favoriten: [], listen: [], meta: {}, weg: [], jetzt: null, dialog: null, shop: null, buchShop: null, farbeVon: "" };
  let zu = false, buehne = null;
  const gemeinsam = api.musik, spieler = gemeinsam ? gemeinsam.spieler : musikSpieler(api, quelle, () => zeigeStand());       /* v10: der eine Spieler, der nach dem Schließen weiterläuft */
  const hilfe = (text) => fuss.replaceChildren(tastenHilfe(el("span", { text })));
  const coverPfad = (t) => (t.quelle ? t.quelle.cover(t.pfad) : t.albumPfad ? quelle.cover(t.albumPfad) : "");
  hilfe("STOP zurück");

  /* ---------------------------------------------------------------- Farbe der Seite kommt vom Cover */
  function faerbe(adresse) {
    if (z.farbeVon === adresse) return;
    z.farbeVon = adresse;
    if (!adresse) { box.style.removeProperty("--ton"); return; }
    const img = new Image();
    img.onload = () => { const f = z.farbeVon === adresse && coverFarbe(img); if (f) box.style.setProperty("--ton", f); };
    img.src = adresse;
  }

  /* ---------------------------------------------------------------- Laden */
  async function laden() {
    const still = (adresse, sonst) => api.hole(adresse).catch(() => sonst), a = encodeURIComponent(app.id);
    const [d, f, pl, kat, meta, shop, buchShop, buecher] = await Promise.all([quelle.liste(""), still(`/api/hoerbuch/favoriten?app=${a}`, {}), still(`/api/hoerbuch/playlisten?app=${a}`, {}),
      still("/api/katalog?art=musik", {}), still("/api/metadaten?art=musik", {}), still("/api/musikshop", null), api.hoerbuecher ? still("/api/musikshop?art=hoerbuch", null) : null, api.hoerbuecher ? buchQuelle.liste("").catch(() => null) : null]);
    const name = (o) => { const k = (kat.kategorien || {})[o.pfad]; return k ? `${k.symbol ? k.symbol + " " : ""}${k.name}` : lesbar(o.name); };
    z.listen = pl.listen || []; z.favoriten = f.favoriten || []; z.meta = meta.eintraege || {}; z.stand = d.stand; z.buecher = buecher;
    z.shop = shop?.an ? shop : null; z.buchShop = buchShop?.an ? buchShop : null;
    z.alben = z.shop ? z.shop.meine.map((x) => ({ pfad: x.pfad, name: x.name, unter: x.kuenstler })) : d.ordner.map((o) => ({ pfad: o.pfad, name: name(o), unter: "" }));
    z.einzeln = d.titel.map((t) => ({ pfad: t.pfad, name: ohneEndung(t.name), album: "Einzelne Lieder", albumPfad: "" }));
    if (z.shop) z.einzeln.push(...z.shop.lieder.map(alsTitel).filter((t) => !z.einzeln.some((x) => x.pfad === t.pfad)));
  }

  /* ---------------------------------------------------------------- Seiten wechseln */
  function zeige(seite, knoten, zuerst, satz) {
    z.seite = seite; box.dataset.seite = seite;
    flaeche.replaceChildren(...knoten.filter(Boolean));
    zeigeStand();
    fokus.waehle((zuerst && inhalt.querySelector(`[data-id="${CSS.escape(zuerst)}"]`)) || flaeche.querySelector("[data-start]") || flaeche.querySelector("[data-f]") || wege.querySelector("[data-f]"));
    begleiten(); hilfe(satz);
  }
  function weiter(seite) { const vorher = z.jetzt, id = fokus.jetzt()?.dataset.id || ""; z.weg.push(() => vorher(id)); z.jetzt = seite; return seite(""); }
  function zurueck() {
    const seite = z.weg.pop();
    if (seite) { ton("bewegen"); seite(); return true; }
    if (ziel?.zurueck) { ziel.zurueck(); return true; }
    return false;
  }
  const heim = (id = "") => { z.weg = []; z.jetzt = heim; start(id); };
  /** gewähltes Cover: Name neben der Überschrift des Regals, waagerecht mitrollen */
  function begleiten() {
    const k = fokus.jetzt(), brett = k?.closest(".rg-brett");
    for (const r of flaeche.querySelectorAll(".rg-regal")) { const s = r.querySelector(".rg-kopf > span"); if (s) s.textContent = r.contains(k) ? [k.dataset.name, k.dataset.info].filter(Boolean).join(" · ") : s.dataset.sonst || ""; }
    if (!brett) return;
    const a = k.getBoundingClientRect(), b = brett.getBoundingClientRect(), rand = a.width * 0.7;
    if (a.left < b.left + rand) brett.scrollLeft -= b.left + rand - a.left; else if (a.right > b.right - rand) brett.scrollLeft += a.right - b.right + rand;
  }

  /* ---------------------------------------------------------------- Start: Bühne und Regale */
  function wegeMalen() {
    const da = z.shop || z.buchShop;
    const k = (id, symbol, text, info, tun) => Object.assign(waehlbar(el("button", { class: "mb-weg", type: "button", tabindex: "-1", "data-id": id }, bild(symbol), el("span", { text })), tun, { info }));
    wege.replaceChildren(...[api.hoerbuecher ? k("gute-nacht", "🌙", "Gute Nacht", "Zum Einschlafen", () => api.guteNacht()) : null,
      da && api.shop ? k("shop", "🛍️", `Shop · 💎 ${da.diamanten}`, "Neue Musik und Hörbücher", () => api.shop(z.shop ? "musik" : "hoerbuch")) : null].filter(Boolean));
  }
  const brett = (symbol, name, karten, id, sonst = "") => { const r = regal(symbol, name, " ", karten, id), s = r.querySelector(".rg-kopf > span"); s.dataset.sonst = sonst; s.textContent = sonst; return r; };
  const extra = (id, symbol, name, farbe, info, tun) => { const k = regalKarte({ art: "album", id, name, symbol, preis: null }, tun); k.dataset.info = info; k.querySelector(".rg-bild").style.setProperty("--grund", farbe); k.classList.add("mb-extra"); return k; };

  function start(id = "") {
    wegeMalen();
    kopfText.textContent = app.name || "Musik";
    const lieder = (n) => viele(n, "Lied", "Lieder"), musik = [];
    if (z.alben.length || z.einzeln.length) musik.push(extra("zufall", "🔀", "Überrasch mich", "linear-gradient(140deg, #ff8a5c, #c2417a)", "alle Lieder gemischt", allesZufaellig));
    if (z.favoriten.length) musik.push(extra("lieblinge", "⭐", "Lieblings\u00ADlieder", "linear-gradient(140deg, #f0b429, #b0641c)", lieder(z.favoriten.length), () => { ton("ok"); weiter((m) => liste({ name: "Lieblingslieder", symbol: "⭐", farbe: "linear-gradient(140deg, #f0b429, #b0641c)" }, z.favoriten.map(alsTitel), m)); }));
    const listenKarte = (l) => musik.push(extra("pl-" + l.id, l.symbol || "📋", l.name, "linear-gradient(140deg, #4f8fd6, #4a3fa0)", lieder(l.titel.length), () => (l.titel.length ? (ton("ok"), weiter((m) => playlist(l.id, m))) : api.hinweis("Noch leer. Geh in ein Album, drück beim Lied ganz rechts und wähle diese Liste."))));
    z.listen.filter((l) => l.titel.length).forEach(listenKarte);
    musik.push(...z.alben.map((a) => regalKarte({ art: "album", id: a.pfad, name: a.name, unter: a.unter, bild: quelle.cover(a.pfad), preis: null }, () => { ton("ok"); albumOeffnen(a); })));
    if (z.einzeln.length) musik.push(extra("einzeln", "🎶", "Einzelne Lieder", "linear-gradient(140deg, #46b39a, #246b7a)", lieder(z.einzeln.length), () => { ton("ok"); weiter((m) => liste({ name: "Einzelne Lieder", symbol: "🎶", farbe: "linear-gradient(140deg, #46b39a, #246b7a)" }, z.einzeln, m)); }));
    z.listen.filter((l) => !l.titel.length).forEach(listenKarte);              /* leere Listen ganz hinten */
    if (z.shop?.offen && api.shop) musik.push(mehrKarte("Mehr im Shop", viele(z.shop.offen, "Album", "Alben"), () => api.shop("musik")));
    const buecher = z.buecher ? buchKarten(z.buecher, "") : [];
    if (z.buchShop?.offen && api.shop) buecher.push(mehrKarte("Mehr im Shop", viele(z.buchShop.offen, "Hörbuch", "Hörbücher"), () => api.shop("hoerbuch")));
    const leer = (text) => [el("p", { class: "mb-leer", text })];
    const gibtMusik = z.alben.length || z.einzeln.length;
    buehne = buehneBauen();
    zeige("start", [buehne.knoten, el("div", { class: "mb-regale", "data-rollt": "" },
      brett("🎵", "Meine Musik", musik.length ? musik : leer("Hier ist noch keine Musik. Mama oder Papa können sie im Elternbereich freigeben."), "musik", gibtMusik ? viele(z.alben.length, "Album", "Alben") : ""),
      z.buecher ? brett("🎧", "Meine Hörbücher", buecher.length ? buecher : leer("Hier sind noch keine Hörbücher. Mama oder Papa können sie im Elternbereich freigeben."), "hoerbuch") : null)],
    id || (spieler.aktuell() ? "spielen" : z.stand?.titel ? "weiter" : ""), "Pfeile wählen · OK öffnen · PLAY/PAUSE · STOP zurück");
  }

  /** Bühne: oben groß, was läuft; ohne Musik das Letzte zum Weiterhören */
  function buehneBauen() {
    const cover = el("div", { class: "mb-cover" }), was = el("small"), name = el("h2"), album = el("p"), balken = el("i"), zeiten = el("span", { class: "mb-zeit" });
    const strich = el("div", { class: "mb-fortschritt" }, el("div", { class: "mb-balken" }, balken), zeiten), tasten = el("div", { class: "mb-tasten" });
    const knoten = el("section", { class: "mb-buehne" }, el("div", { class: "mb-licht", "aria-hidden": "true" }), cover, el("div", { class: "mb-text" }, was, name, album, strich, tasten), el("div", { class: "mb-franzi" }, franzi("jubel")));
    return { knoten, cover, was, name, album, balken, zeiten, strich, tasten };
  }
  const rund = (id, symbol, info, tun, klasse = "") => { const k = waehlbar(el("button", { class: "mb-rund " + klasse, type: "button", tabindex: "-1", "data-id": id }, zeichen(symbol)), tun, { name: info, info: "" }); k.setAttribute("aria-label", info); return k; };
  const setzeBild = (platz, t, adresse) => { if (platz.dataset.von === adresse + t.name) return; platz.dataset.von = adresse + t.name; const b = titelbild({ art: t.quelle ? "buch" : "lied", symbol: t.symbol, id: t.albumPfad || t.pfad, name: t.name, bild: adresse }, true); if (t.farbe) b.style.setProperty("--grund", t.farbe); platz.replaceChildren(b); };
  function tastenSetzen(platz, liste) {                                /* nur neu zeichnen, wenn sich etwas ändert; der Fokus bleibt auf derselben Taste */
    const stand = JSON.stringify(liste.map(([id, symbol, , , klasse]) => [id, symbol, klasse]));
    if (platz.dataset.stand === stand) return;
    const id = platz.contains(fokus.jetzt()) ? fokus.jetzt().dataset.id : null;
    platz.dataset.stand = stand;
    platz.replaceChildren(...liste.map((x) => (x.knopf ? x.knopf : rund(...x))));
    if (id) fokus.waehle(platz.querySelector(`[data-id="${CSS.escape(id)}"]`) || platz.querySelector("[data-f]"));
  }
  const spielTasten = () => {
    const t = spieler.aktuell(), s = spieler.zustand, an = (x) => (x ? "an" : "");
    return [["davor", "davor", "Lied davor", () => spieler.weiter(-1)], ["spielen", spieler.audio.paused ? "play" : "pause", spieler.audio.paused ? "Abspielen" : "Anhalten", () => spieler.umschalten(), "gross"], ["danach", "danach", "nächstes Lied", () => spieler.weiter(1)],
      ...(t.quelle ? [] : [["mischen", "mischen", "Gemischt", () => spieler.zufall(), an(s.zufall)], ["wiederholen", s.wiederholen === "eins" ? "nochmal1" : "nochmal", "Wiederholen", () => spieler.wiederholen(), an(s.wiederholen !== "aus")],
        ["stern", z.favoriten.includes(t.pfad) ? "sternvoll" : "belohnung", "Lieblingslied", () => favorit(t), an(z.favoriten.includes(t.pfad))]])];
  };

  /** Bühne oder Leiste an das Lied anpassen, das gerade läuft */
  function zeigeStand() {
    if (zu) return;
    const t = spieler.aktuell(), laeuft = Boolean(t) && !spieler.audio.paused;
    box.classList.toggle("laeuft", laeuft);
    leiste.hidden = !t || z.seite === "start";
    if (t) faerbe(coverPfad(t));
    if (t && !leiste.hidden) {
      if (!leiste.firstChild) leiste.append(el("div", { class: "mb-cover klein" }), el("div", { class: "mb-leiste-text" }, el("b"), el("small")), el("div", { class: "mb-tasten" }));
      setzeBild(leiste.children[0], t, coverPfad(t));
      const [name, album] = leiste.children[1].children;
      name.textContent = t.name; album.textContent = t.album || "";
      tastenSetzen(leiste.children[2], spielTasten());
    }
    if (z.seite === "start" && buehne) {
      const st = z.stand?.titel ? z.stand : null, x = t || (st ? { ...alsTitel(st.titel), name: ohneEndung(st.titel.split("/").pop()), albumPfad: st.ordner } : null);
      buehne.was.textContent = t ? (laeuft ? "Gerade läuft" : "Pause") : x ? "Hier geht es weiter" : "Willkommen auf deiner Bühne";
      buehne.name.textContent = x ? x.name : "Was hören wir heute?";
      buehne.album.textContent = x ? x.album || "" : "Such dir unten ein Album aus.";
      buehne.strich.hidden = !t;
      if (x) { setzeBild(buehne.cover, x, coverPfad(x)); faerbe(coverPfad(x)); } else if (!buehne.cover.dataset.von) setzeBild(buehne.cover, { name: "", pfad: "", symbol: "🎸", farbe: "linear-gradient(140deg, #ff8a5c, #c2417a)" }, "");
      const los = (id, text, tun) => { const k = knopf(text, tun, "haupt"); k.dataset.id = id; return Object.assign([id, text], { knopf: k }); };
      tastenSetzen(buehne.tasten, t ? spielTasten() : st ? [los("weiter", "▶ Weiterhören", weiterhoeren)] : z.alben.length || z.einzeln.length ? [los("weiter", "🔀 Überrasch mich", allesZufaellig)] : []);
    }
    flaeche.querySelectorAll(".mb-lied").forEach((zl) => zl.classList.toggle("laeuft", zl.dataset.pfad === t?.pfad));
  }
  const takt = setInterval(() => {
    if (z.seite !== "start" || !buehne || !spieler.aktuell()) return;
    const a = spieler.audio, d = a.duration || 0;
    buehne.balken.style.width = d ? `${Math.min(100, a.currentTime / d * 100)}%` : "0";
    buehne.zeiten.textContent = `${zeit(a.currentTime)} von ${zeit(d)}`;
  }, 1000);

  /* ---------------------------------------------------------------- Album, Lieblingslieder, Playlist */
  async function albumOeffnen(a, dann = weiter) {
    try {
      const d = await quelle.liste(a.pfad);
      if (!zu) await dann((m) => liste(a, quelle.alsTitel(d, a.pfad), m, d.ordner));
    } catch (f) { api.hinweis(f.message); }
  }
  const seiteBauen = (k, name, unter, knoepfe, zeilen) => el("div", { class: "mb-album" }, el("div", { class: "mb-album-bild" }, k), el("div", { class: "mb-album-text" }, el("h2", { text: name }), unter ? el("p", { text: unter }) : null, el("div", { class: "mb-knoepfe" }, ...knoepfe)),
    el("div", { class: "mb-lieder", "data-rollt": "" }, ...zeilen));
  const mitId = (k, id) => { k.dataset.id = id; return k; };

  function liste(a, titel, merke, unter = []) {
    wege.replaceChildren(); kopfText.textContent = app.name || "Musik";
    const m = z.meta[a.pfad] || {}, k = titelbild({ art: "album", id: a.pfad || a.name, name: a.name, symbol: a.symbol, bild: a.pfad ? quelle.cover(a.pfad) : "" }, true);
    if (a.farbe) k.style.setProperty("--grund", a.farbe);
    if (!spieler.aktuell()) faerbe(a.pfad ? quelle.cover(a.pfad) : "");
    const knoepfe = [...(titel.length ? [mitId(knopf("▶ Abspielen", () => { spieler.starte(titel, 0, { zufall: false }); ton("ok"); }, "haupt"), "alles"),
      mitId(knopf("🔀 Gemischt", () => { spieler.starte(titel, Math.floor(Math.random() * titel.length), { zufall: true }); ton("ok"); }), "gemischt")] : []),
    ...unter.map((o) => mitId(knopf("💿 " + lesbar(o.name), () => { ton("ok"); albumOeffnen({ pfad: o.pfad, name: lesbar(o.name), unter: a.name }); }), "unter-" + o.pfad))];
    zeige("album", [seiteBauen(k, a.name, [viele(titel.length, "Lied", "Lieder"), m.kuenstler || a.unter, m.jahr].filter(Boolean).join(" · "), knoepfe, titel.map((t, i) => liedZeile(t, i, titel, a)))], merke || "alles",
      "Pfeile wählen · OK abspielen · → ⭐ merken · STOP zurück");
  }
  function liedZeile(t, i, alle, a) {
    const lied = waehlbar(el("button", { class: "mb-lied", type: "button", tabindex: "-1", "data-id": "lied-" + i, "data-pfad": t.pfad }, el("b", { text: String(i + 1) }), el("span", { text: t.name }), !a.pfad && t.album ? el("em", { text: t.album }) : null),
      () => { spieler.starte(alle, i, { zufall: false }); ton("ok"); });
    const fav = z.favoriten.includes(t.pfad), stern = rund("stern-" + i, fav ? "sternvoll" : "belohnung", "Lieblingslied", () => favorit(t, stern), fav ? "an" : "");
    const pl = z.listen.length ? rund("liste-" + i, "listeplus", "In eine Liste", () => listeWaehlen(t), z.listen.some((l) => l.titel.includes(t.pfad)) ? "an" : "") : null;
    return el("div", { class: "mb-lied-reihe" }, lied, stern, pl);
  }
  function playlist(id, m) { const l = z.listen.find((x) => x.id === id); return liste({ name: l.name, symbol: l.symbol || "📋", farbe: "linear-gradient(140deg, #4f8fd6, #4a3fa0)", liste: id }, l.titel.map(alsTitel), m); }

  async function favorit(t, stern = null) {
    const an = !z.favoriten.includes(t.pfad);
    try {
      z.favoriten = (await api.sende("/api/hoerbuch/favorit", { app: app.id, pfad: t.pfad, an })).favoriten;
      ton(an ? "ok" : "bewegen");
      if (stern) { stern.replaceChildren(zeichen(an ? "sternvoll" : "belohnung")); stern.classList.toggle("an", an); }
      zeigeStand();
    } catch (f) { api.hinweis(f.message); }
  }
  /* 8.0.17: Lied in eine Playlist legen oder herausnehmen */
  function listeWaehlen(t) {
    const zurueckZu = fokus.jetzt(), schliessen = () => { z.dialog = null; schleier.remove(); };
    const wahl = z.listen.map((l) => knopf(`${l.titel.includes(t.pfad) ? "✔ " : ""}${l.symbol || "📋"} ${l.name}`, async () => {
      const an = !l.titel.includes(t.pfad);
      try {
        z.listen = (await api.sende("/api/hoerbuch/playlist", { app: app.id, liste: l.id, pfad: t.pfad, an })).listen;
        zurueckZu.classList.toggle("an", z.listen.some((x) => x.titel.includes(t.pfad)));
        ton(an ? "ok" : "bewegen"); api.hinweis(an ? `In „${l.name}“ ✔` : `Aus „${l.name}“ genommen`);
      } catch (f) { api.hinweis(f.message); }
      schliessen();
    }));
    const schleier = el("div", { class: "b-schleier" }, el("div", { class: "b-dialog mb-dialog" }, el("h2", { text: `„${t.name}“ in welche Liste?` }), el("div", { class: "mb-knoepfe" }, ...wahl)));
    box.append(schleier);
    const f = seitenFokus(schleier, { ton });
    f.waehle(wahl[0]); ton("ok");
    z.dialog = (taste) => { if (taste === "Escape" || taste === "Backspace") { ton("bewegen"); schliessen(); } else f.taste(taste); };
  }

  /* ---------------------------------------------------------------- Hörbücher: Reihen, darin Folgen, darin Kapitel */
  function buchKarten(d, pfad) {
    const karte = (p, name, tun) => regalKarte({ art: "buch", id: p, name, unter: "", bild: buchQuelle.cover(p), preis: null }, () => { ton("ok"); tun(); });
    return [...d.ordner.map((o) => karte(o.pfad, lesbar(o.name), () => buchOeffnen(o.pfad))),
      ...d.titel.map((t) => karte(t.pfad, lesbar(ohneEndung(t.name)), () => weiter((m) => buch({ ...d, titel: [t] }, pfad, t.pfad, m))))];
  }
  async function buchOeffnen(pfad, dann = weiter) {
    try {
      const d = await buchQuelle.liste(pfad);
      if (!zu) await dann(d.titel.length && !d.ordner.length ? (m) => buch(d, pfad, pfad, m) : (m) => reihe(d, pfad, m));
    } catch (f) { api.hinweis(f.message); }
  }
  function reihe(d, pfad, m) {
    wege.replaceChildren(); kopfText.textContent = lesbar(pfad.split("/").pop());
    zeige("reihe", [el("div", { class: "mb-raster", "data-rollt": "" }, ...buchKarten(d, pfad))], m, "Pfeile wählen · OK öffnen · STOP zurück");
  }
  /** Ein Hörbuch oder eine Folge: anhören oder zum Einschlafen mitnehmen. nacht: der Pfad für „Gute Nacht“ */
  function buch(d, pfad, nacht, m) {
    wege.replaceChildren(); kopfText.textContent = "Hörbücher";
    const titel = buchQuelle.alsTitel(d, pfad).map((t) => ({ ...t, quelle: buchQuelle, ab: stelle(d, t.pfad) })), name = buchName(nacht) || "Hörbuch";
    const angefangen = Math.max(0, titel.findIndex((t) => t.pfad === d.stand?.titel));
    const los = (i) => () => { spieler.starte(titel, i, { zufall: false }); ton("ok"); };
    if (!spieler.aktuell()) faerbe(buchQuelle.cover(nacht));
    zeige("buch", [seiteBauen(titelbild({ art: "buch", id: nacht, name, bild: buchQuelle.cover(nacht) }, true), name, titel.length > 1 ? `${titel.length} Kapitel` : "",
      [mitId(knopf(titel[angefangen]?.ab || angefangen ? "▶ Weiterhören" : "▶ Anhören", los(angefangen), "haupt"), "alles"), mitId(knopf("🌙 Zum Einschlafen", () => api.guteNacht(nacht)), "nacht")],
      titel.length < 2 ? [] : titel.map((t, i) => el("div", { class: "mb-lied-reihe" }, waehlbar(el("button", { class: "mb-lied", type: "button", tabindex: "-1", "data-id": "lied-" + i, "data-pfad": t.pfad }, el("b", { text: String(i + 1) }), el("span", { text: t.name })), los(i)))))],
    m || "alles", "Pfeile wählen · OK anhören · STOP zurück");
  }
  /* Stelle in einem Kapitel - fertig gehörte beginnen von vorn */
  const stelle = (d, pfad) => { const f = d.fortschritt?.[pfad]; return f && !(f.dauer && f.sekunde >= f.dauer - 5) ? f.sekunde : 0; };

  /* ---------------------------------------------------------------- Losspielen */
  async function weiterhoeren() {
    const st = z.stand;
    try {
      const alle = st.ordner || !z.einzeln.length ? await quelle.titel(st.ordner || "") : z.einzeln, nr = alle.findIndex((t) => t.pfad === st.titel);
      if (nr < 0) { api.hinweis("Das Lied gibt es nicht mehr."); return; }
      spieler.starte(alle, nr, { zufall: false, ab: st.sekunde }); ton("ok");
    } catch (f) { api.hinweis(f.message); }
  }
  /* 9.0.6: „Spiel <Künstler>“ - alle Lieder daraus gemischt; ein Album mit mehreren CDs gehört dazu */
  async function spieleZiel(x) {
    const einzeln = (pfad) => { const teile = pfad.split("/"); return { pfad, name: ohneEndung(teile.pop()), album: teile[teile.length - 1] || "", albumPfad: teile.join("/") }; };
    let alle = [], zufall = true;
    if (x.art === "weiter" && z.stand?.titel) return weiterhoeren();
    if (x.art === "lieblinge") alle = z.favoriten.map(einzeln);
    else if (x.art === "playlist") alle = (z.listen.find((l) => l.id === x.pfade[0])?.titel || []).map(einzeln);
    else if (x.art === "lied") { alle = x.pfade.map(einzeln); zufall = false; }
    else if (x.art === "ordner") for (const p of x.pfade.slice(0, ZUFALL_ALBEN_MAX)) alle.push(...await quelle.titelTief(p, 200, 2));
    else return allesZufaellig();
    if (zu) return undefined;
    if (!alle.length) { api.hinweis(x.art === "lieblinge" ? "Du hast noch keine Lieblingslieder. Mit dem Stern merkst du dir welche." : "Dort sind gerade keine Lieder."); return undefined; }
    spieler.starte(alle, zufall ? Math.floor(Math.random() * alle.length) : 0, { zufall }); ton("ok");
    return undefined;
  }
  async function allesZufaellig() {
    try {
      const alle = [...z.einzeln], auswahl = z.shop ? z.alben.slice().sort(() => Math.random() - .5) : z.alben;               /* 9.1: die ganze Sammlung kommt dran */
      for (const a of auswahl.slice(0, ZUFALL_ALBEN_MAX)) alle.push(...await (z.shop ? quelle.titelTief(a.pfad, 200, 1) : quelle.titel(a.pfad)));
      if (!alle.length || zu) return;
      spieler.starte(alle, Math.floor(Math.random() * alle.length), { zufall: true }); ton("ok");
    } catch (f) { api.hinweis(f.message); }
  }

  /* ---------------------------------------------------------------- Los geht es */
  async function oeffnen(x) {
    const direkt = (seite) => { z.weg = []; z.jetzt = seite; return seite(""); };
    const k = x.karte || {};
    if (k.art === "album" && k.id) return albumOeffnen({ pfad: k.id, name: k.name, unter: k.unter }, direkt);
    if (k.art === "buch" && k.id) {
      if (!k.datei) return buchOeffnen(k.id, direkt);
      const oben = k.id.split("/").slice(0, -1).join("/"), d = await buchQuelle.liste(oben);
      return direkt((m) => buch({ ...d, titel: d.titel.filter((t) => t.pfad === k.id) }, oben, k.id, m));
    }
    return k.art === "hoerbuch" ? buchOeffnen("", direkt) : heim();
  }
  gemeinsam?.seite(() => zeigeStand());
  stilLaden("/css/shop.css").then(() => stilLaden("/css/musik.css")).then(async () => {
    if (zu) return;
    box.replaceChildren(inhalt);
    flaeche.replaceChildren(el("p", { class: "b-warten", text: "Einen Moment …" }));
    try {
      await laden();
      if (zu) return;
      if (ziel?.art === "oeffnen") { try { await oeffnen(ziel); } catch (f) { api.hinweis(f.message); heim(); } if (z.seite === "start" && !z.jetzt) heim(); return; }
      heim();
      if (ziel) await spieleZiel(ziel);
    } catch (f) { flaeche.replaceChildren(el("div", { class: "b-leer" }, franzi("traurig"), el("div", { text: f.message }), el("div", { class: "leise", text: "Bitte später noch einmal versuchen." }))); }
  });

  return {
    taste(t) {
      if (z.dialog) { z.dialog(t); return true; }
      if (ABSPIELEN.has(t)) { if (spieler.aktuell()) spieler.umschalten(); else fokus.jetzt()?.__ok?.(fokus.jetzt()); return true; }
      if (ANHALTEN.has(t)) { spieler.audio.pause(); return true; }
      if (t === "MediaFastForward" || t === "MediaTrackNext") { spieler.weiter(1); return true; }
      if (t === "MediaRewind" || t === "MediaTrackPrevious") { spieler.weiter(-1); return true; }
      if (t === "Escape" || t === "Backspace") return zurueck();            /* STOP auf der Bühne schließt */
      fokus.taste(t);
      if (/^Arrow/.test(t)) begleiten();
      return true;
    },
    spiele: spieleZiel,
    laeuft() { const t = spieler.aktuell(); return t && !spieler.audio.paused ? t : null; },
    schliesse() { zu = true; clearInterval(takt); if (gemeinsam) gemeinsam.seiteZu(); else spieler.stopp(); },
  };
}
