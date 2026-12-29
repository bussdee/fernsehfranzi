/* FernsehFranzi 6.9.48 - Musik-Seite (Kachel „Musik“ aus dem Musik-Archiv der Eltern) im Stil einer Musik-App.
 *
 * Start: Weiterhören · Lieblingslieder · Alles zufällig, darunter die Alben als Cover-Raster.
 * Album: großes Cover, Abspielen/Zufällig, Titelliste (→ auf einem Titel: ⭐ merken).
 * Unten die Player-Leiste: ⏮ ⏯ ⏭ 🔀 🔁. Kein Schlaf-Timer, kein dunkles Bild - das gehört zu den Hörbüchern.
 * Tasten: Pfeile wählen · OK · PLAY/PAUSE · ⏩/⏭ nächster Titel · ⏪/⏮ vorheriger · STOP zurück/schließen.
 * Der Server liefert nur Freigegebenes (archiv.py); gemerkt werden Stand (Weiterhören) und Lieblingslieder.
 */
import { el, lesbar, franziEcke, sichtbarMachen, tastenHilfe } from "./gemeinsam.js";
import { ton } from "./spiele/kern.js";
import { fehlerZeile } from "./spiele/seite.js";
import { musikShop } from "./musik-shop.js";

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
const SPALTEN = 5;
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
    audio.play().catch((f) => api.hinweis("Abspielen geht gerade nicht: " + f.message));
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
  audio.addEventListener("error", () => { if (audio.src) api.hinweis("Dieses Lied lässt sich nicht abspielen."); });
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
    stopp() { clearInterval(uhr); merke(true); audio.pause(); audio.removeAttribute("src"); audio.load(); },
  };
}

/** ziel (9.0.6, Sprachsteuerung): {art: "zufall" | "lieblinge" | "weiter" | "ordner" | "playlist" | "lied", pfade, name} - spielt gleich los */
export function oeffneMusik(box, api, app, ziel = null) {
  const quellen = { musik: musikQuelle(api, app.id), hoerbuch: musikQuelle(api, HOERBUCH) };
  let quelle = quellen.musik, bereich = "musik";                      /* 9.1.1: Musik oder Hörbücher */
  const titelKopf = el("h2", { text: "🎵 " + (app.name || "Musik") });
  const kopf = el("div", { class: "overlay-kopf" }, titelKopf,
    tastenHilfe(el("div", { class: "hilfe", text: "Pfeile wählen · OK · PLAY/PAUSE · ⏪ ⏩ Titel · STOP zurück" })));
  const flaeche = el("div", { class: "mu-flaeche" });
  const leiste = el("div", { class: "mu-leiste", hidden: true });
  box.classList.add("musik");
  box.append(franziEcke("jubel", { tanzt: true }));                  /* 6.9.62: Franzi hört mit (tanzt, wenn Musik läuft) */
  box.append(kopf, flaeche, leiste);

  const z = { buecher: null, ansicht: "start", alben: [], einzeln: [], stand: null, favoriten: [], listen: [], album: null, titel: [], zeile: 0, spalte: 0, reihen: [], wahl: null };
  let zu = false;
  const spieler = musikSpieler(api, quelle, () => zeigeLeiste());
  const sicht = "IntersectionObserver" in window ? new IntersectionObserver((alle) => alle.forEach((x) => {
    if (x.isIntersecting) { sicht.unobserve(x.target); x.target.laden(); }
  }), { rootMargin: "200px" }) : null;

  /* ---------------------------------------------------------------- Laden */
  async function ladeStart() {
    flaeche.replaceChildren(el("div", { class: "leise", text: "Einen Moment …" }));
    try {
      const [d, f, pl] = await Promise.all([quelle.liste(""), api.hole(`/api/hoerbuch/favoriten?app=${encodeURIComponent(app.id)}`).catch(() => ({ favoriten: [] })),
                                            api.hole(`/api/hoerbuch/playlisten?app=${encodeURIComponent(app.id)}`).catch(() => ({ listen: [] }))]);
      z.listen = pl.listen || [];
      if (app.id === "archiv-musik") api.hole("/api/metadaten?art=musik").then((m) => { z.meta = m.eintraege || {}; }).catch(() => {});   /* 8.0.25 */
      /* Kategorien: Name und Symbol, die Mama oder Papa im Elternbereich vergeben haben */
      const kat = app.id === "archiv-musik" ? (await api.hole("/api/katalog?art=musik").catch(() => ({}))).kategorien || {} : {};
      z.alben = d.ordner.map((o) => ({ pfad: o.pfad, name: kat[o.pfad] ? `${kat[o.pfad].symbol ? kat[o.pfad].symbol + " " : ""}${kat[o.pfad].name}` : o.name }));
      z.einzeln = d.titel.map((t) => ({ pfad: t.pfad, name: ohneEndung(t.name), album: "Einzelne Lieder", albumPfad: "" }));
      z.stand = d.stand; z.favoriten = f.favoriten || [];
      /* 9.1: Mit dem Musik-Shop liegt die eigene Sammlung flach da - ein Cover je Album statt Künstler-Ordner */
      z.shop = app.id === "archiv-musik" ? await api.hole("/api/musikshop").catch(() => null) : null;
      z.buchShop = api.hoerbuecher ? await api.hole("/api/musikshop?art=hoerbuch").catch(() => null) : null;
      if (z.shop?.an) {
        const lied = z.shop.lieder.map(alsTitel);
        z.alben = z.shop.meine; z.einzeln = [...z.einzeln, ...lied.filter((t) => !z.einzeln.some((x) => x.pfad === t.pfad))];
      } else z.shop = null;
      zeigeStart();
      if (ziel) { const x = ziel; ziel = null; await spieleZiel(x); }
    } catch (fehler) { flaeche.replaceChildren(fehlerZeile(fehler, "🎵")); }
  }

  /* ---------------------------------------------------------------- Ansichten */
  const knopf = (text, tun, klasse = "") => { const k = el("div", { class: "mu-knopf " + klasse, text }); k.tun = tun; k.addEventListener("click", tun); return k; };

  /* 9.1.1: oben immer dieselben Reiter - Musik, Hörbücher, Shop, Gute Nacht */
  function reiter() {
    const shopDa = z.shop?.an ? "musik" : z.buchShop?.an ? "hoerbuch" : "";
    if (!api.hoerbuecher && !shopDa) return [];
    const k = (text, tun, an = false) => knopf(text, tun, "mu-reiter" + (an ? " an" : ""));
    return [k("🎵 Musik", () => { bereich = "musik"; z.zeile = 0; z.spalte = 0; zeigeStart(); ton("ok"); }, bereich === "musik"),
      api.hoerbuecher ? k("🎧 Hörbücher", () => { ton("ok"); zeigeBuecher(); }, bereich === "hoerbuch") : null,
      shopDa ? k(`🛍️ Shop${z.shop?.offen ? ` · ${z.shop.offen} Alben` : ""} · 💎 ${(z.shop?.an ? z.shop : z.buchShop).diamanten}`, () => { ton("ok"); shop.start(0, bereich === "hoerbuch" && z.buchShop?.an ? "hoerbuch" : shopDa); }) : null,
      api.hoerbuecher ? k("🌙 Gute Nacht", () => api.guteNacht()) : null].filter(Boolean);
  }
  /* Kopfzeile und Reihen einer Startansicht: Reiter, Knöpfe, Karten */
  function zeigeAnsicht(oben, teile, raster, zeile) {
    const r = reiter();
    flaeche.replaceChildren(...(r.length ? [el("div", { class: "mu-oben mu-reiterzeile" }, ...r)] : []), ...(oben.length ? [el("div", { class: "mu-oben" }, ...oben)] : []), ...teile);
    z.reihen = [r, oben, ...raster].filter((x) => x.length);
    z.zeile = Math.min(Math.max(zeile, 0), z.reihen.length - 1);
    if (z.reihen[z.zeile] !== r) z.spalte = 0;
    flaeche.scrollTop = 0; markiere();
  }
  const inReihen = (karten) => { const aus = []; for (let i = 0; i < karten.length; i += SPALTEN) aus.push(karten.slice(i, i + SPALTEN)); return aus; };

  function zeigeStart() {
    z.ansicht = "start"; bereich = "musik"; quelle = quellen.musik;
    titelKopf.textContent = "🎵 " + (app.name || "Musik");
    const oben = [];
    if (z.stand?.titel) oben.push(knopf(`▶ Weiterhören: ${ohneEndung(z.stand.titel.split("/").pop())}`, weiterhoeren, "breit"));
    oben.push(knopf(`⭐ Lieblingslieder (${z.favoriten.length})`, zeigeFavoriten));
    oben.push(knopf("🔀 Alles zufällig", allesZufaellig));
    for (const l of z.listen) oben.push(knopf(`${l.symbol || "📋"} ${l.name} (${l.titel.length})`, () => zeigePlaylist(l)));     /* 8.0.17 */
    if (z.shop) return zeigeSammlung(oben);
    const karten = z.alben.map((a) => albumKarte(a));
    if (z.einzeln.length) karten.push(albumKarte({ pfad: "", name: "Einzelne Lieder", einzeln: true }));
    zeigeAnsicht(oben, [karten.length ? el("div", { class: "mu-raster" }, ...karten) : el("div", { class: "leise", text: "Hier ist noch keine Musik freigegeben – Mama oder Papa können das im Elternbereich." })],
      inReihen(karten), z.zeile);
  }

  /* 9.1: „Meine Musik“ mit Shop - zuerst die eigenen Schätze, darunter die Musik, die alle hören dürfen */
  function zeigeSammlung(oben) {
    const gratis = (a) => !z.shop.gekauft.includes(a.pfad);
    const meine = z.alben.filter((a) => !gratis(a)).map((a) => albumKarte(a)), rest = z.alben.filter(gratis).map((a) => albumKarte(a));
    if (z.einzeln.length) meine.push(albumKarte({ pfad: "", name: `Einzelne Lieder (${z.einzeln.length})`, einzeln: true }));
    const teile = [], reihen = [];
    for (const [titel, karten] of [["💎 Meine Sammlung", meine], ["🎁 Gratis-Musik", rest]]) {
      if (!karten.length) continue;
      teile.push(el("h3", { class: "ms-titel", text: titel }), el("div", { class: "mu-raster" }, ...karten));
      reihen.push(...inReihen(karten));
    }
    if (z.shop.offen && z.shop.schaufenster.length) {                         /* 9.1.1: Das große Angebot steht gleich hier */
      const alle = knopf(`🛍️ Alle ${z.shop.offen} Alben im Shop ansehen`, () => { ton("ok"); shop.start(); }, "ms-kaufen"), karten = shop.vorschau(z.shop);
      teile.push(el("h3", { class: "ms-titel", text: "🛍️ Das gibt es im Shop" }), el("div", { class: "mu-raster" }, ...karten), el("div", { class: "mu-oben ms-alle" }, alle));
      reihen.push(karten, [alle]);
    }
    zeigeAnsicht(oben, [...(meine.length ? [] : [el("p", { class: "leise", text: "Deine Sammlung ist noch leer. Such dir im Shop deine erste Musik aus!" })]), ...teile], reihen, z.zeile);
  }

  /* 9.1.1: Hörbücher - erst die Reihen als Karten, darin die Folgen. Mit Shop steht nur da, was dem Kind gehört. */
  async function zeigeBuecher(pfad = "", zeile = null) {
    bereich = "hoerbuch"; quelle = quellen.hoerbuch;
    titelKopf.textContent = pfad ? "🎧 " + lesbar(pfad.split("/").pop()) : "🎧 Hörbücher";
    let d;
    try { d = await quelle.liste(pfad); } catch (f) { flaeche.replaceChildren(fehlerZeile(f, "🎧")); z.ansicht = "buecher"; z.zurueck = zeigeStart; z.reihen = [[]]; return; }
    if (zu) return;
    if (pfad && d.titel.length && !d.ordner.length) { zeigeBuch(d, pfad); return; }
    z.ansicht = "buecher"; z.buecher = pfad;
    z.zurueck = pfad ? () => zeigeBuecher(d.eltern || "", 1) : () => { z.zeile = 0; z.spalte = 1; zeigeStart(); };
    const oben = [], st = d.stand;
    if (pfad) oben.push(knopf("‹ Alle Hörbücher", () => { ton("bewegen"); zeigeBuecher("", 1); }));
    else if (st?.titel) oben.push(knopf(`▶ Weiter: ${[lesbar(st.ordner.split("/").pop() || ""), buchName(st.titel)].filter(Boolean).join(" – ")}`, () => buchWeiter(st), "breit"));
    const einzeln = d.titel.length > 0;                                      /* hier liegen ganze Folgen als Dateien */
    const karten = [...d.ordner.map((o) => albumKarte({ pfad: o.pfad, name: lesbar(o.name) }, () => { ton("ok"); zeigeBuecher(o.pfad); }, "📖")),
      ...(einzeln ? d.titel.map((t) => albumKarte({ pfad: t.pfad, name: lesbar(ohneEndung(t.name)) }, () => { ton("ok"); zeigeBuch(Object.assign({}, d, { titel: [t] }), pfad, t.pfad); }, "📖")) : [])];
    zeigeAnsicht(oben, [karten.length ? el("div", { class: "mu-raster" }, ...karten)
      : el("div", { class: "leise", text: z.buchShop?.an ? "Du hast noch kein Hörbuch. Such dir im Shop dein erstes aus!" : "Hier sind noch keine Hörbücher – Mama oder Papa können das im Elternbereich." })],
      inReihen(karten), zeile ?? (pfad ? 1 : 0));
  }

  /** Ein Hörbuch oder eine Folge: anhören oder zum Einschlafen mitnehmen. ziel: der Pfad für „Gute Nacht“ */
  function zeigeBuch(d, pfad, ziel_ = pfad) {
    z.ansicht = "buch"; quelle = quellen.hoerbuch; bereich = "hoerbuch";
    const oben_ = ziel_ === pfad ? (d.eltern || "") : pfad, name = buchName(ziel_) || "Hörbuch";
    z.zurueck = () => zeigeBuecher(oben_, 1);
    titelKopf.textContent = "🎧 Hörbücher";
    z.titel = quelle.alsTitel(d, pfad).map((t) => Object.assign(t, { quelle, ab: stelle(d, t.pfad) }));
    const cover = el("div", { class: "mu-cover gross" }, el("span", { text: "📖" })), img = el("img", { alt: "", src: quelle.cover(ziel_) });
    img.addEventListener("load", () => cover.replaceChildren(img));
    const angefangen = Math.max(0, z.titel.findIndex((t) => t.pfad === d.stand?.titel));
    const knoepfe = [knopf(z.titel[angefangen]?.ab || angefangen ? "▶ Weiterhören" : "▶ Anhören", () => { spieler.starte(z.titel, angefangen, { zufall: false }); ton("ok"); }, "ms-kaufen"),
      knopf("🌙 Zum Einschlafen", () => api.guteNacht(ziel_)), knopf("‹ Zurück", () => { ton("bewegen"); z.zurueck(); })];
    const zeilen = z.titel.length > 1 ? z.titel.map((t, i) => {
      const r = el("div", { class: "mu-titel" + (spieler.aktuell()?.pfad === t.pfad ? " laeuft" : ""), "data-pfad": t.pfad }, el("span", { class: "mu-nr", text: String(i + 1) }), el("span", { class: "mu-titel-name", text: t.name }));
      r.tun = () => { spieler.starte(z.titel, i, { zufall: false }); ton("ok"); };
      r.addEventListener("click", r.tun);
      return [r];
    }) : [];
    flaeche.replaceChildren(el("div", { class: "mu-album" },
      el("div", { class: "mu-album-links" }, cover, el("h3", { text: name }), z.titel.length > 1 ? el("div", { class: "leise", text: `${z.titel.length} Kapitel` }) : ""),
      el("div", { class: "mu-album-rechts" }, el("div", { class: "mu-oben" }, ...knoepfe), el("div", { class: "mu-liste" }, ...zeilen.map((t) => el("div", { class: "mu-titel-reihe" }, ...t))))));
    z.reihen = [knoepfe, ...zeilen]; z.zeile = 0; z.spalte = 0; flaeche.scrollTop = 0; markiere();
  }
  /* Stelle in einem Kapitel - fertig gehörte beginnen von vorn */
  const stelle = (d, pfad) => { const f = d.fortschritt?.[pfad]; return f && !(f.dauer && f.sekunde >= f.dauer - 5) ? f.sekunde : 0; };
  async function buchWeiter(st) {
    try {
      const d = await quelle.liste(st.ordner), liste = quelle.alsTitel(d, st.ordner).map((t) => Object.assign(t, { quelle, ab: stelle(d, t.pfad) }));
      const nr = liste.findIndex((t) => t.pfad === st.titel);
      if (nr < 0) { api.hinweis("Das Hörbuch gibt es nicht mehr."); return; }
      spieler.starte(liste, nr, { zufall: false }); ton("ok");
    } catch (f) { api.hinweis(f.message); }
  }

  function albumKarte(a, tun = null, symbol = "💿") {
    const bild = el("div", { class: "mu-cover" }, el("span", { text: symbol })), von = a.quelle || quelle;
    if (!a.einzeln) {
      bild.laden = () => {
        const img = el("img", { alt: "", decoding: "async", src: von.cover(a.pfad) });
        img.addEventListener("load", () => bild.replaceChildren(img));
      };
      if (sicht) sicht.observe(bild); else bild.laden();          /* Pi 3: Cover erst laden, wenn es zu sehen ist */
    }
    const k = el("div", { class: "mu-karte" }, bild, el("div", { class: "mu-name", text: a.name }));
    k.tun = tun || (() => oeffneAlbum(a));
    k.addEventListener("click", () => k.tun());
    return k;
  }

  async function oeffneAlbum(a) {
    ton("ok"); quelle = quellen.musik; bereich = "musik";
    try {
      z.album = a;
      z.titel = a.einzeln ? z.einzeln : await quelle.titel(a.pfad);
      const unter = a.einzeln ? [] : (await quelle.liste(a.pfad)).ordner;       /* CD 1, CD 2 … */
      zeigeAlbum(unter);
    } catch (f) { api.hinweis(f.message); }
  }

  function titelZeile(t, i, liste) {
    const fav = z.favoriten.includes(t.pfad);
    const zeile = el("div", { class: "mu-titel" + (spieler.aktuell()?.pfad === t.pfad ? " laeuft" : ""), "data-pfad": t.pfad },
      el("span", { class: "mu-nr", text: String(i + 1) }), el("span", { class: "mu-titel-name", text: t.name }),
      el("span", { class: "mu-album-klein", text: t.album || "" }));
    zeile.tun = () => { spieler.starte(liste, i, { zufall: false }); ton("ok"); };
    zeile.addEventListener("click", zeile.tun);
    const stern = knopf(fav ? "⭐" : "➕", () => favorit(t, stern), "rund" + (fav ? " an" : ""));
    if (!z.listen.length) return [zeile, stern];
    const drin = z.listen.some((l) => l.titel.includes(t.pfad));
    const plKnopf = knopf("📋", () => listeWaehlen(t, plKnopf), "rund" + (drin ? " an" : ""));            /* 8.0.17: in eine Playlist */
    return [zeile, stern, plKnopf];
  }

  function zeigeAlbum(unter = []) {
    z.ansicht = "album";
    const a = z.album;
    const cover = el("div", { class: "mu-cover gross" }, el("span", { text: "💿" }));
    if (!a.einzeln) { const img = el("img", { alt: "", src: quelle.cover(a.pfad) }); img.addEventListener("load", () => cover.replaceChildren(img)); }
    const knoepfe = [knopf("▶ Abspielen", () => { spieler.starte(z.titel, 0, { zufall: false }); ton("ok"); }),
                     knopf("🔀 Zufällig", () => { spieler.starte(z.titel, Math.floor(Math.random() * z.titel.length), { zufall: true }); ton("ok"); }),
                     knopf("‹ Alle Alben", zurueck)];
    const unterKnoepfe = unter.map((o) => knopf("📁 " + o.name, () => oeffneAlbum({ pfad: o.pfad, name: o.name })));
    const zeilen = z.titel.map((t, i) => titelZeile(t, i, z.titel));
    flaeche.replaceChildren(el("div", { class: "mu-album" },
      el("div", { class: "mu-album-links" }, cover, el("h3", { text: a.name }), el("div", { class: "leise", text: `${z.titel.length} Lieder` + ((z.meta || {})[a.pfad]?.jahr ? ` · ${z.meta[a.pfad].jahr}` : "") +
        ((z.meta || {})[a.pfad]?.kuenstler ? ` · ${z.meta[a.pfad].kuenstler}` : "") })),
      el("div", { class: "mu-album-rechts" }, el("div", { class: "mu-oben" }, ...knoepfe, ...unterKnoepfe),
        el("div", { class: "mu-liste" }, ...zeilen.map((teile) => el("div", { class: "mu-titel-reihe" }, ...teile))))));
    z.reihen = [[...knoepfe, ...unterKnoepfe], ...zeilen];
    z.zeile = zeilen.length ? 1 : 0; z.spalte = 0;
    markiere();
  }

  function zeigeFavoriten() {
    z.album = { name: "⭐ Lieblingslieder", einzeln: true };
    z.titel = z.favoriten.map(alsTitel);
    if (!z.titel.length) { api.hinweis("Noch keine Lieblingslieder – in einem Album → drücken und ⭐ wählen."); return; }
    zeigeAlbum();
  }

  /* 8.0.17: Playlist abspielen (wie ein Album) und Lieder hinein-/herausnehmen */
  function zeigePlaylist(l) {
    z.album = { name: `${l.symbol || "📋"} ${l.name}`, einzeln: true, liste: l.id };
    z.titel = l.titel.map(alsTitel);
    if (!z.titel.length) { api.hinweis("Noch leer – in einem Album beim Lied 📋 drücken und diese Liste wählen."); return; }
    zeigeAlbum();
  }
  function listeWaehlen(t, knopfListe) {
    const zu = () => { z.wahl = null; wahlBox.remove(); z.spalte = z.spalteVorher ?? 0; markiere(); };
    const reihe = z.listen.map((l) => {
      const k = knopf(`${l.titel.includes(t.pfad) ? "✔ " : ""}${l.symbol || "📋"} ${l.name}`, async () => {
        const an = !l.titel.includes(t.pfad);
        try {
          z.listen = (await api.sende("/api/hoerbuch/playlist", { app: app.id, liste: l.id, pfad: t.pfad, an })).listen;
          knopfListe.classList.toggle("an", z.listen.some((x) => x.titel.includes(t.pfad)));
          ton(an ? "ok" : "bewegen"); api.hinweis(an ? `In „${l.name}“ ✔` : `Aus „${l.name}“ genommen`);
          if (z.album?.liste === l.id) { const neu = z.listen.find((x) => x.id === l.id); zu(); zeigePlaylist(neu); return; }
        } catch (f) { api.hinweis(f.message); }
        zu();
      });
      return k;
    });
    const wahlBox = el("div", { class: "mu-wahl" }, el("h3", { text: `„${t.name}“ in welche Liste?` }), el("div", { class: "mu-oben" }, ...reihe),
      tastenHilfe(el("div", { class: "leise", text: "OK wählen · STOP abbrechen" })));
    box.append(wahlBox);
    z.wahl = { reihe, zu }; z.spalteVorher = z.spalte; z.spalte = 0; ton("ok"); markiere();
  }

  async function weiterhoeren() {
    const st = z.stand;
    try {
      const liste = st.ordner || !z.einzeln.length ? await quelle.titel(st.ordner || "") : z.einzeln;
      const nr = liste.findIndex((t) => t.pfad === st.titel);
      if (nr < 0) { api.hinweis("Das Lied gibt es nicht mehr."); return; }
      spieler.starte(liste, nr, { zufall: false, ab: st.sekunde }); ton("ok");
    } catch (f) { api.hinweis(f.message); }
  }

  /* 9.0.6: „Spiel <Künstler>“ - alle Lieder daraus gemischt; ein Album mit mehreren CDs gehört dazu */
  async function spieleZiel(x) {
    const einzeln = (pfad) => { const teile = pfad.split("/"); return { pfad, name: ohneEndung(teile.pop()), album: teile[teile.length - 1] || "", albumPfad: teile.join("/") }; };
    let liste = [], zufall = true;
    if (x.art === "weiter" && z.stand?.titel) return weiterhoeren();
    if (x.art === "lieblinge") liste = z.favoriten.map(einzeln);
    else if (x.art === "playlist") liste = (z.listen.find((l) => l.id === x.pfade[0])?.titel || []).map(einzeln);
    else if (x.art === "lied") { liste = x.pfade.map(einzeln); zufall = false; }
    else if (x.art === "ordner") for (const p of x.pfade.slice(0, ZUFALL_ALBEN_MAX)) liste.push(...await quelle.titelTief(p, 200, 2));
    else return allesZufaellig();
    if (zu) return undefined;
    if (!liste.length) { api.hinweis(x.art === "lieblinge" ? "Du hast noch keine Lieblingslieder. Mit ➕ merkst du dir welche." : "Dort sind gerade keine Lieder."); return undefined; }
    spieler.starte(liste, zufall ? Math.floor(Math.random() * liste.length) : 0, { zufall }); ton("ok");
    return undefined;
  }

  async function allesZufaellig() {
    try {
      const alle = [...z.einzeln];
      const auswahl = z.shop ? z.alben.slice().sort(() => Math.random() - .5) : z.alben;               /* 9.1: die ganze Sammlung kommt dran */
      for (const a of auswahl.slice(0, ZUFALL_ALBEN_MAX)) alle.push(...await (z.shop ? quelle.titelTief(a.pfad, 200, 1) : quelle.titel(a.pfad)));
      if (!alle.length) return;
      spieler.starte(alle, Math.floor(Math.random() * alle.length), { zufall: true }); ton("ok");
    } catch (f) { api.hinweis(f.message); }
  }

  async function favorit(t, stern) {
    const an = !z.favoriten.includes(t.pfad);
    try {
      z.favoriten = (await api.sende("/api/hoerbuch/favorit", { app: app.id, pfad: t.pfad, an })).favoriten;
      stern.textContent = an ? "⭐" : "➕"; stern.classList.toggle("an", an); ton(an ? "ok" : "bewegen");
    } catch (f) { api.hinweis(f.message); }
  }

  function zurueck() { z.zeile = 1; zeigeStart(); ton("bewegen"); }

  const shop = musikShop({ api, z, box, flaeche, knopf, spieler, markiere, beide: () => Boolean(z.shop?.an && z.buchShop?.an),
    karte: (a, tun, art) => albumKarte(Object.assign({}, a, { quelle: quellen[art] }), tun, art === "hoerbuch" ? "📖" : "💿"),
    cover(pfad, art) {
      const c = el("div", { class: "mu-cover gross" }, el("span", { text: art === "hoerbuch" ? "📖" : "💿" })), img = el("img", { alt: "", src: quellen[art].cover(pfad) });
      img.addEventListener("load", () => c.replaceChildren(img));
      return c;
    },
    zeige(ansicht, reihen, zeile, zurueck_, spalte = 0) {
      z.ansicht = ansicht; z.zurueck = zurueck_; z.reihen = reihen; z.zeile = Math.min(zeile, reihen.length - 1); z.spalte = spalte; z.inLeiste = false;
      titelKopf.textContent = "🛍️ Shop"; flaeche.scrollTop = 0; markiere();
    },
    async heim(art) { shop.probeAus(); z.zeile = 1; z.spalte = 0; await ladeStart(); if (art === "hoerbuch") zeigeBuecher("", 1); },
    async oeffne(a, art) {
      shop.probeAus(); await ladeStart();
      if (art !== "hoerbuch") { oeffneAlbum(a); return; }
      quelle = quellen.hoerbuch;
      if (!a.datei) { zeigeBuecher(a.pfad); return; }
      const oben = a.pfad.split("/").slice(0, -1).join("/");
      try { const d = await quelle.liste(oben); zeigeBuch(Object.assign({}, d, { titel: d.titel.filter((t) => t.pfad === a.pfad) }), oben, a.pfad); } catch (f) { api.hinweis(f.message); }
    } });

  /* ---------------------------------------------------------------- Player-Leiste */
  function zeigeLeiste() {
    const t = spieler.aktuell(), s = spieler.zustand;
    if (!t) { leiste.replaceChildren(); leiste.hidden = true; z.leiste = []; return; }
    leiste.hidden = false;
    const cover = el("div", { class: "mu-cover klein" }, el("span", { text: "🎵" }));
    if (t.albumPfad) { const img = el("img", { alt: "", src: (t.quelle || quellen.musik).cover(t.quelle ? t.pfad : t.albumPfad) }); img.addEventListener("load", () => cover.replaceChildren(img)); }
    z.leiste = [knopf("⏮", () => spieler.weiter(-1), "rund"), knopf(spieler.audio.paused ? "▶" : "⏸", () => spieler.umschalten(), "rund gross"),
                knopf("⏭", () => spieler.weiter(1), "rund"), knopf("🔀", () => spieler.zufall(), "rund" + (s.zufall ? " an" : "")),
                knopf(s.wiederholen === "eins" ? "🔂" : "🔁", () => spieler.wiederholen(), "rund" + (s.wiederholen !== "aus" ? " an" : ""))];
    z.zeit = el("div", { class: "mu-zeit" });
    z.balken = el("div", { class: "mu-balken" }, el("span"));
    leiste.replaceChildren(cover, el("div", { class: "mu-jetzt" }, el("b", { text: t.name }), el("small", { text: t.album || "" }), z.balken, z.zeit),
      el("div", { class: "mu-steuer" }, ...z.leiste));
    if (z.inLeiste) markiere();
    flaeche.querySelectorAll(".mu-titel").forEach((zl) => zl.classList.toggle("laeuft", zl.dataset.pfad === t.pfad));
  }
  const takt = setInterval(() => {
    if (!z.balken) return;
    const a = spieler.audio, d = a.duration || 0;
    z.balken.firstChild.style.width = d ? `${Math.min(100, a.currentTime / d * 100)}%` : "0";
    z.zeit.textContent = `${zeit(a.currentTime)} / ${zeit(d)}`;
  }, 1000);

  /* ---------------------------------------------------------------- Auswahl */
  function markiere() {
    box.querySelectorAll(".gewaehlt").forEach((k) => k.classList.remove("gewaehlt"));
    const reihe = z.wahl ? z.wahl.reihe : z.inLeiste ? z.leiste : z.reihen[z.zeile];
    const k = reihe?.[Math.min(z.spalte, (reihe?.length || 1) - 1)];
    if (k) { k.classList.add("gewaehlt"); sichtbarMachen(k);   /* 8.0.49 */ }
  }
  function bewege(dz, ds) {
    if (z.wahl) { if (ds) z.spalte = Math.max(0, Math.min(z.wahl.reihe.length - 1, z.spalte + ds)); ton("bewegen"); markiere(); return; }
    if (z.inLeiste) {
      if (dz < 0) { z.inLeiste = false; z.zeile = z.reihen.length - 1; }
      else if (ds) z.spalte = Math.max(0, Math.min(z.leiste.length - 1, z.spalte + ds));
    } else if (dz) {
      const ziel = z.zeile + dz;
      if (ziel >= z.reihen.length && z.leiste?.length) { z.inLeiste = true; z.spalte = 1; }
      else if (ziel >= 0 && ziel < z.reihen.length) z.zeile = ziel;
    } else {
      const reihe = z.reihen[z.zeile] || [];
      z.spalte = Math.max(0, Math.min(reihe.length - 1, Math.min(z.spalte, reihe.length - 1) + ds));
    }
    ton("bewegen"); markiere();
  }

  ladeStart();

  return {
    taste(t) {
      if (ABSPIELEN.has(t)) { if (spieler.aktuell()) spieler.umschalten(); else (z.reihen[z.zeile]?.[z.spalte])?.tun?.(); return true; }
      if (ANHALTEN.has(t)) { spieler.audio.pause(); return true; }
      if (t === "MediaFastForward" || t === "MediaTrackNext") { spieler.weiter(1); return true; }
      if (t === "MediaRewind" || t === "MediaTrackPrevious") { spieler.weiter(-1); return true; }
      if (t === "ArrowUp") { bewege(-1, 0); return true; }
      if (t === "ArrowDown") { bewege(1, 0); return true; }
      if (t === "ArrowLeft") { bewege(0, -1); return true; }
      if (t === "ArrowRight") { bewege(0, 1); return true; }
      if (z.wahl && (t === "Escape" || t === "Backspace")) { z.wahl.zu(); return true; }
      if (t === "Enter" || t === " ") {
        const reihe = z.wahl ? z.wahl.reihe : z.inLeiste ? z.leiste : z.reihen[z.zeile];
        reihe?.[Math.min(z.spalte, reihe.length - 1)]?.tun?.();
        return true;
      }
      if ((t === "Escape" || t === "Backspace") && z.ansicht !== "start") { z.inLeiste = false; if (z.ansicht === "album") zurueck(); else { ton("bewegen"); z.zurueck(); } return true; }
      return t !== "Escape" && t !== "Backspace";            /* STOP auf der Startansicht schließt */
    },
    spiele: spieleZiel,
    laeuft() { const t = spieler.aktuell(); return t && !spieler.audio.paused ? t : null; },
    schliesse() { zu = true; shop.probeAus(); clearInterval(takt); spieler.stopp(); },
  };
}
