/* FernsehFranzi 9.1 - Musik-Shop: Ansichten in der Musik-Seite (musik.js). Das Kind stellt sich mit Diamanten seine eigene Sammlung zusammen.
 *
 * Shop: Kategorien, Schaufenster der Woche, Wunschzettel, Künstler und alle Alben von A bis Z. Album: erst reinhören, dann das ganze Album oder ein Lied kaufen.
 * Preise, Besitz und Bezahlen prüft der Server (musikshop.py); hier wird nur gezeigt und gefragt. */
import { el, tastenHilfe } from "./gemeinsam.js";
import { ton } from "./spiele/kern.js";
import { fehlerZeile } from "./spiele/seite.js";

const PROBE_S = 30, SPALTEN = 5;
const inReihen = (k) => { const r = []; for (let i = 0; i < k.length; i += SPALTEN) r.push(k.slice(i, i + SPALTEN)); return r; };
const buchstabe = (n) => { const b = String(n).normalize("NFD").replace(/[^A-Za-z0-9]/g, "").charAt(0).toUpperCase(); return /[A-Z]/.test(b) ? b : "0-9"; };
const mehr = (n, eins, viele) => `${n} ${n === 1 ? eins : viele}`;

/* 9.1.1: Hörbücher stehen im selben Shop auf einer eigenen Seite. Verkauft werden nur ganze Hörbücher und Folgen. */
const WORTE = {
  musik: { zurueck: "‹ Meine Musik", abc: "🎤 Künstler A–Z", alle: "💿 Alle Alben", album: ["Album", "Alben"], das: (n) => `das Album „${n}“`, kaufen: "Album kaufen", teil: ["Lied", "Lieder"], symbol: "🛍️" },
  hoerbuch: { zurueck: "‹ Meine Hörbücher", abc: "🔤 Reihen A–Z", alle: "🎧 Alle Hörbücher", album: ["Hörbuch", "Hörbücher"], das: (n) => `„${n}“`, kaufen: "Kaufen", teil: ["Kapitel", "Kapitel"], symbol: "🎧" },
};

/** m: {api, z, box, flaeche, knopf, karte, cover, spieler, zeige(reihen, zeile, zurueck), heim(neu), oeffne(album)} */
export function musikShop(m) {
  const { api, z, flaeche, knopf } = m;
  let art = "musik", w = WORTE.musik;
  const adresse = (weg, mehr_ = "") => `/api/musikshop${weg}?art=${art}${mehr_}`;
  let shop = null, a = null, probe = null, probeUhr = 0, probeZeile = null, kauft = false;

  /* ---------------------------------------------------------------- Reinhören */
  function probeAus() {
    clearTimeout(probeUhr);
    if (probe) { probe.pause(); probe.removeAttribute("src"); probe.load(); probe = null; }
    probeZeile?.classList.remove("laeuft"); probeZeile = null;
  }
  function reinhoeren(t, zeile) {
    const dieselbe = probeZeile === zeile;
    probeAus();
    if (dieselbe) return;
    m.spieler.audio.pause();
    probe = new Audio(adresse("/probe", `&pfad=${encodeURIComponent(t.pfad)}`));
    probeZeile = zeile; zeile.classList.add("laeuft");
    const ich = probe;
    probe.addEventListener("ended", probeAus);
    probe.addEventListener("playing", () => { clearTimeout(probeUhr); probeUhr = setTimeout(probeAus, PROBE_S * 1000); });
    probe.play().catch(() => { if (probe === ich) { probeAus(); api.hinweis("Reinhören geht gerade nicht."); } });
  }

  /* ---------------------------------------------------------------- Shop-Start */
  const konto = () => el("div", { class: "ms-konto", text: `💎 ${shop.diamanten}` });
  const karte = (x) => {
    const k = m.karte({ pfad: x.pfad, name: x.name }, () => album(x.pfad), art);
    k.append(el("div", { class: "ms-wer", text: x.kuenstler }), el("div", { class: "ms-preis" + (x.meins ? " meins" : ""), text: x.meins ? "✔ Gehört dir" : `💎 ${shop.preis_album}` }));
    return k;
  };
  const abschnitt = (titel, karten) => [el("h3", { class: "ms-titel", text: titel }), el("div", { class: "mu-raster" }, ...karten)];

  async function start(zeile = 0, neu = art) {
    probeAus(); art = neu; w = WORTE[art];
    const heim = () => m.heim(art);
    try { shop = await api.hole(adresse("")); } catch (f) { flaeche.replaceChildren(fehlerZeile(f, "🛍️")); return; }
    if (!shop.an) { heim(); return; }
    const wahl = shop.offen ? [knopf(`${w.alle} (${shop.offen})`, () => stoebern("")), knopf(`${w.abc} (${shop.kuenstler.length})`, () => kuenstler())] : [];
    const oben = [knopf(w.zurueck, heim), ...(m.beide() ? ["musik", "hoerbuch"].map((x) => knopf(x === "musik" ? "🎵 Musik" : "🎧 Hörbücher", () => start(0, x), x === art ? "an" : "")) : [])];
    const kats = (shop.kategorien || []).map((k) => {
      const x = el("div", { class: "mu-knopf ms-kat" }, el("span", { class: "ms-kat-bild", text: k.symbol }), el("span", {}, el("b", { text: k.name }), el("small", { text: mehr(k.anzahl, ...w.album) })));
      x.tun = () => stoebern(k.id); x.addEventListener("click", x.tun);
      return x;
    }), katReihen = [];
    for (let i = 0; i < kats.length; i += 4) katReihen.push(kats.slice(i, i + 4));
    const wunsch = shop.wunsch.map(karte), fenster = shop.schaufenster.map(karte);
    flaeche.replaceChildren(el("div", { class: "mu-oben" }, ...oben, ...wahl, konto()),
      ...(kats.length ? [el("h3", { class: "ms-titel", text: "Was möchtest du hören?" }), el("div", { class: "ms-kats" }, ...kats)] : []),
      ...(fenster.length ? abschnitt("✨ Schaufenster dieser Woche", fenster) : [el("div", { class: "leise", text: "Der Shop ist leer. Dir gehört schon alles! 🎉" })]),
      ...(wunsch.length ? abschnitt("💝 Dein Wunschzettel", wunsch) : []));
    m.zeige("shop", [[...oben, ...wahl], ...katReihen, ...inReihen(fenster), ...inReihen(wunsch)], zeile || (fenster.length ? 1 : 0), heim);
  }

  /* 9.1.1: Stöbern in einer Kategorie oder in allen Alben, bei vielen mit Buchstabenleiste */
  async function stoebern(kat, b = "", leisteWahl = false) {
    probeAus(); ton("ok");
    try {
      const d = await api.hole(adresse("/alben", `&kat=${encodeURIComponent(kat)}&b=${encodeURIComponent(b)}`));
      const oben = [knopf("‹ Shop", () => start())];
      const leiste = d.buchstaben.map((x) => knopf(x, () => stoebern(kat, x, true), "ms-buchstabe" + (x === d.buchstabe ? " an" : "")));
      const karten = d.alben.map((x) => { const k = karte(x); k.tun = () => album(x.pfad, () => stoebern(kat, d.buchstabe)); return k; });
      flaeche.replaceChildren(el("div", { class: "mu-oben" }, ...oben, el("h3", { class: "ms-titel", text: `${art === "musik" || kat ? d.titel : w.alle} · ${d.anzahl}` }), konto()),
        ...(leiste.length ? [el("div", { class: "mu-oben ms-abc" }, ...leiste)] : []), el("div", { class: "mu-raster" }, ...karten));
      const reihen = [oben, ...(leiste.length ? [leiste] : []), ...inReihen(karten)];
      m.zeige("shop-stoebern", reihen, leiste.length && !leisteWahl && b ? 2 : 1, () => start(), leiste.length && (leisteWahl || !b) ? Math.max(0, d.buchstaben.indexOf(d.buchstabe)) : 0);
    } catch (f) { api.hinweis(f.message); }
  }

  /* ---------------------------------------------------------------- Künstler */
  function kuenstler(wahl = null) {
    probeAus();
    const nach = new Map();
    for (const k of shop.kuenstler) { const b = buchstabe(k.name); if (!nach.has(b)) nach.set(b, []); nach.get(b).push(k); }
    const buchstaben = [...nach.keys()].sort((x, y) => x.localeCompare(y));
    const jetzt = nach.has(wahl) ? wahl : buchstaben[0];
    const oben = [knopf("‹ Shop", () => start())];
    const leiste = buchstaben.map((b) => knopf(b, () => { kuenstler(b); }, "ms-buchstabe" + (b === jetzt ? " an" : "")));
    const karten = (nach.get(jetzt) || []).map((k) => {
      const x = m.karte({ pfad: k.pfad, name: k.name }, () => alben(k.name, jetzt), art);
      x.append(el("div", { class: "ms-wer", text: mehr(k.anzahl, ...w.album) }));
      return x;
    });
    flaeche.replaceChildren(el("div", { class: "mu-oben" }, ...oben, konto()), el("div", { class: "mu-oben ms-abc" }, ...leiste), el("div", { class: "mu-raster" }, ...karten));
    m.zeige("shop-abc", [oben, leiste, ...inReihen(karten)], 1, () => start(), Math.max(0, buchstaben.indexOf(jetzt)));
  }

  async function alben(name, b) {
    ton("ok");
    try {
      const d = await api.hole(adresse("/kuenstler", `&name=${encodeURIComponent(name)}`));
      const weg = () => kuenstler(b), oben = [knopf("‹ Zurück", weg)];
      const karten = d.alben.map((x) => { const k = karte(x); k.tun = () => album(x.pfad, () => alben(name, b)); return k; });
      flaeche.replaceChildren(el("div", { class: "mu-oben" }, ...oben, konto()), ...abschnitt(name, karten));
      m.zeige("shop-kuenstler", [oben, ...inReihen(karten)], karten.length ? 1 : 0, weg);
    } catch (f) { api.hinweis(f.message); }
  }

  /* ---------------------------------------------------------------- Album */
  async function album(pfad, weg = null) {
    ton("ok");
    try { zeigeAlbum(await api.hole(adresse("/album", `&pfad=${encodeURIComponent(pfad)}`)), weg || (() => start())); } catch (f) { api.hinweis(f.message); }
  }

  function zeigeAlbum(neu, weg, zeile = 0) {
    a = neu; probeAus();
    if (shop) shop.diamanten = a.diamanten;
    const zurueck = () => { probeAus(); weg(); };
    const oben = a.meins ? [knopf("▶ Jetzt anhören", () => { probeAus(); m.oeffne({ pfad: a.pfad, name: a.name, datei: a.datei }, art); }, "ms-kaufen"), knopf("‹ Zurück", zurueck)]
      : [knopf(a.preis ? `💎 ${a.preis}  ${w.kaufen}` : "🎁 Mitnehmen", () => fragen(a.pfad, w.das(a.name), a.preis, weg), "ms-kaufen"),
         knopf(a.wunsch ? "💝 Auf dem Wunschzettel" : "🤍 Wünschen", wuenschen), knopf("‹ Zurück", zurueck)];
    const zeilen = a.titel.map((t, i) => {
      const reihe = el("div", { class: "mu-titel" }, el("span", { class: "mu-nr", text: String(i + 1) }), el("span", { class: "mu-titel-name", text: t.name }),
        el("span", { class: "mu-album-klein", text: "🎧 Reinhören" }));
      reihe.tun = () => reinhoeren(t, reihe);
      reihe.addEventListener("click", reihe.tun);
      return t.meins ? [reihe, Object.assign(el("div", { class: "mu-knopf an", text: "✔" }), { tun: () => api.hinweis("Das Lied gehört dir schon.") })]
        : a.preis_lied === null ? [reihe] : [reihe, knopf(`💎 ${a.preis_lied}`, () => fragen(t.pfad, `das Lied „${t.name}“`, a.preis_lied, weg))];
    });
    const fehlt = a.meins ? 0 : a.preis - a.diamanten;
    flaeche.replaceChildren(el("div", { class: "mu-album" },
      el("div", { class: "mu-album-links" }, m.cover(a.pfad, art), el("h3", { text: a.name }), el("div", { class: "leise", text: `${a.kuenstler} · ${mehr(a.titel.length, ...w.teil)}${a.jahr ? ` · ${a.jahr}` : ""}` }),
        el("div", { class: "ms-konto", text: `💎 ${a.diamanten}` }),
        fehlt > 0 ? el("div", { class: "ms-fehlt", text: `Dir fehlen noch ${fehlt} 💎.` }) : ""),
      el("div", { class: "mu-album-rechts" }, el("div", { class: "mu-oben" }, ...oben), el("div", { class: "mu-liste" }, ...zeilen.map((r) => el("div", { class: "mu-titel-reihe" }, ...r))))));
    m.zeige("shop-album", [oben, ...zeilen], zeile, zurueck);
    async function wuenschen() {
      try { await api.sende("/api/musikshop/wunsch", { art, pfad: a.pfad, an: !a.wunsch }); ton("ok"); zeigeAlbum(Object.assign(a, { wunsch: !a.wunsch }), weg); } catch (f) { api.hinweis(f.message); }
    }
  }

  function fragen(pfad, was, preis, weg) {
    probeAus();
    const fehlt = preis - a.diamanten, zeileVorher = z.zeile, spalteVorher = z.spalte;
    if (fehlt > 0) { ton("fehler"); api.hinweis(`Dir fehlen noch ${fehlt} 💎. Mit Lernen und „Mein Tag“ verdienst du neue.`); return; }
    const anfrage = `m${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
    const zu = () => { z.wahl = null; fenster.remove(); z.zeile = zeileVorher; z.spalte = spalteVorher; m.markiere(); };
    const ja = knopf(`💎 ${preis}  Ja, kaufen`, async () => {
      if (kauft) return;
      kauft = true;
      try {
        const r = await api.sende("/api/musikshop/kaufen", { art, pfad, preis, anfrage });
        zu(); ton("sieg"); api.hinweis("Gekauft! Das gehört jetzt für immer dir. 🎉"); zeigeAlbum(r.album, weg, zeileVorher);
      } catch (f) { zu(); api.hinweis(f.message); } finally { kauft = false; }
    }, "ms-kaufen");
    const reihe = [ja, knopf("Lieber nicht", zu)];
    const fenster = el("div", { class: "mu-wahl" }, el("h3", { text: `Möchtest du ${was} kaufen?` }),
      el("p", { class: "leise", text: `Du hast 💎 ${a.diamanten}. Danach sind es 💎 ${a.diamanten - preis}.` }), el("div", { class: "mu-oben" }, ...reihe),
      tastenHilfe(el("div", { class: "leise", text: "OK wählen · STOP abbrechen" })));
    m.box.append(fenster);
    z.wahl = { reihe, zu }; z.spalte = 1; ton("ok"); m.markiere();              /* zweimal OK kauft nichts aus Versehen */
  }

  /* 9.1.1: Vorschau auf der Musik-Seite, damit der Shop nicht übersehen wird */
  function vorschau(s) {
    shop = s; art = "musik"; w = WORTE.musik;
    return s.schaufenster.slice(0, SPALTEN).map((x) => { const k = karte(x); k.tun = () => { art = "musik"; w = WORTE.musik; album(x.pfad, () => m.heim("musik")); }; return k; });
  }

  return { start, probeAus, vorschau };
}
