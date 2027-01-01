/* FernsehFranzi 9.1.1 - Eltern-Seiten „Musik“ und „Hörbücher & Gute Nacht“: ein einziger Ort für die Auswahl (aus, im Shop, gratis), dazu Shop,
 * Preise, Wünsche und Sammlung. Rechnen und Prüfen macht der Server (musikshop.py). */
import { hole, sende, el } from "./gemeinsam.js";
import { speichere, karte, hilfe, knopf, zeile, zahl, schalter, segment, preisFeld, nachBuchstaben, zeige, fehlerText } from "./eltern-helfer.js";

const viele = (n, eins, mehr) => `${n} ${n === 1 ? eins : mehr}`;
const datum = (iso) => { const [, m, t] = String(iso).slice(0, 10).split("-"); return `${+t}.${+m}.`; };
const VIELE = 24, JE_AUFRUF = 400;
const WORTE = {
  musik: { an: "an", shop: "🛍️ Musik-Shop", schalter: "Musik-Shop einschalten", auswahl: "🎁 Welche Musik darf euer Kind hören?", eins: "Album", mehr: "Alben", suche: "Band oder Album suchen", symbol: "🎵", preis: "Preis für alle Alben 💎", preisFeld: "album",
    leer: "Am Fernseher ist die Musik gerade leer: Der Shop ist an, aber nichts ist gratis und noch nichts gekauft. Stellt mindestens einen Ordner auf „Gratis“.", bsp: "Kinderlieder",
    erklaert: "An: Euer Kind hört, was gratis ist und was es sich mit Diamanten gekauft hat. Aus: Es hört alles, was ihr freigebt." },
  hoerbuch: { an: "hoerbuch_an", shop: "🛍️ Hörbuch-Shop", schalter: "Hörbuch-Shop einschalten", auswahl: "🎁 Welche Hörbücher darf euer Kind hören?", eins: "Hörbuch", mehr: "Hörbücher", suche: "Reihe suchen", symbol: "🎧", preis: "Preis für alle Hörbücher 💎", preisFeld: "hoerbuch",
    leer: "Euer Kind hat gerade kein einziges Hörbuch, auch nicht zum Einschlafen. Stellt mindestens eine Reihe auf „Gratis“.", bsp: "zwei Lieblingsreihen",
    erklaert: "An: Euer Kind hört, was gratis ist und was es sich mit Diamanten gekauft hat, auch bei „Gute Nacht“. Aus: Es hört alles, was ihr freigebt." },
};

/** Karten einer Seite: { auswahl, shop }. d: Eltern-Daten (die Musik-Freigaben stehen auch dort), ordner: der Zugriff auf die eingetragenen Ordner */
export function shopTeil(art, { d, ordner }) {
  const W = WORTE[art], auswahl = el("div", { class: "eh-stapel" }), shop = el("div", { class: "eh-stapel eh-musikshop" });
  const offen = new Set();
  let v = null, o = null, sucht = "", nachsehen = 0;

  const fehler = (box, titel, f, nochmal) => box.replaceChildren(karte(titel, el("p", { class: "eh-hinweis-warn", text: "⚠️ " + f.message }), knopf("Noch einmal", nochmal, "leise", "")));
  const ladenShop = () => hole("/api/eltern/musikshop?art=" + art).then((r) => { v = r; malen(); }).catch((f) => fehler(shop, W.shop, f, ladenShop));
  const ladenOrdner = () => hole("/api/eltern/musikshop-ordner?art=" + art).then((r) => { o = r; malen(); }).catch((f) => fehler(auswahl, W.auswahl, f, ladenOrdner));
  const laden = () => Promise.all([ladenShop(), ladenOrdner()]);
  const uebernehmen = (r) => { v = r; d.einstellungen.musikshop = Object.assign({}, d.einstellungen.musikshop, r.einstellungen); };
  const setze = (angaben, { neu = false, feld = null } = {}) => speichere("musikshop:" + Object.keys(angaben), () =>
    sende("/api/eltern/musikshop", { art, ...angaben }).then((r) => { uebernehmen(r); if (neu) malen(); }), { feld, sofort: neu });
  const tu = (angaben) => sende("/api/eltern/musikshop-aktion", { art, ...angaben }).then((r) => { uebernehmen(r); malen(); });
  const shopAn = () => Boolean(v?.einstellungen[W.an]);

  function malen() {
    if (v) malenShop();
    if (v && o) malenAuswahl();
    clearTimeout(nachsehen);
    if (v?.scan?.laeuft) nachsehen = setTimeout(() => { if (shop.isConnected) laden(); }, 3000);
  }

  /* ------------------------------------------------ Auswahl: aus, im Shop, gratis */
  const stufen = () => (shopAn() ? [["aus", "Aus"], ["shop", "Im Shop"], ["gratis", "Gratis"]] : [["aus", "Aus"], ["frei", "Frei"]]);
  const wert = (x) => (shopAn() || x.stufe === "aus" ? x.stufe : "frei");
  async function stufe(liste, w) {
    const ziel = w === "frei" ? "shop" : w, neu = liste.filter((x) => (w === "frei" ? x.stufe === "aus" : x.stufe !== ziel));
    const vorher = neu.map((x) => x.stufe);
    for (const x of neu) x.stufe = ziel;
    malenAuswahl();
    try {
      for (let i = 0; i < neu.length; i += JE_AUFRUF) uebernehmen(await sende("/api/eltern/musikshop-aktion", { art, was: "stufe", pfade: neu.slice(i, i + JE_AUFRUF).map((x) => x.pfad), stufe: ziel }));
      if (art === "musik") {                                                 /* dieselben Freigaben liegen in den Eltern-Daten: gleich halten */
        const frei = d.archiv.musik.freigaben;
        for (const x of neu) if (ziel === "aus") delete frei[x.pfad]; else frei[x.pfad] = ziel === "gratis" ? { gratis: true } : {};
      }
      zeige("Gespeichert ✔");
    } catch (f) { neu.forEach((x, i) => { x.stufe = vorher[i]; }); zeige(fehlerText(f), true); }
    malen();
  }
  const zaehle = (liste) => {
    const n = (s) => liste.filter((x) => x.stufe === s).length, aus = n("aus");
    return (shopAn() ? [n("gratis") && `${n("gratis")} gratis`, n("shop") && `${n("shop")} im Shop`, aus && `${aus} aus`]
      : [aus < liste.length && `${liste.length - aus} frei`, aus && `${aus} aus`]).filter(Boolean).join(" · ") || "leer";
  };
  const wahl = (x) => el("div", { class: "eh-wahl", "data-pfad": x.pfad }, el("span", {}, el("b", { text: x.name }), x.alben > 1 ? el("small", { text: `${x.alben} ${W.mehr}` }) : null),
    shopAn() && x.stufe === "shop" ? preisFeld(x.preis, v.einstellungen[W.preisFeld], x.name, (w, i) => speichere("shoppreis:" + art + x.pfad, () => sende("/api/eltern/musikshop-aktion", { art, was: "preis", pfad: x.pfad, preis: w }).then((r) => { x.preis = w; uebernehmen(r); }), { feld: i })) : null,
    segment(stufen(), wert(x), (w) => stufe([x], w)));
  /* lange Listen nach Buchstaben zugeklappt */
  function reihen(liste, wo) {
    if (liste.length <= VIELE || sucht) return liste.map(wahl);
    return nachBuchstaben(liste, (x) => x.name).map((g) => klappe(`${wo}/${g.von}`, el("span", { text: g.von === g.bis ? g.von : `${g.von} – ${g.bis}` }), zaehle(g.es), () => g.es.map(wahl)));
  }
  function klappe(id, titel, unter, bauen) {
    const innen = el("div", { class: "eh-wahl-liste" }), k = el("details", { class: "eh-mt-gruppe eh-archiv-gruppe" }, el("summary", {}, titel, el("small", { text: unter })), innen);
    k.open = offen.has(id);
    if (k.open) innen.replaceChildren(...bauen());
    k.addEventListener("toggle", () => { if (!k.isConnected) return; if (k.open) { offen.add(id); if (!innen.children.length) innen.replaceChildren(...bauen()); } else offen.delete(id); });
    return k;
  }
  function quelle(q) {
    const liste = o.ordner.filter((x) => x.quelle === q.nr);
    if (!liste.length) return null;
    const werte = new Set(liste.map(wert));
    return el("div", { class: "eh-quelle", "data-quelle": q.nr },
      el("div", { class: "eh-quelle-kopf" }, el("div", {}, el("b", { text: "📁 " + q.name }), el("small", { text: zaehle(liste) })),
        el("div", { class: "eh-quelle-alle" }, el("small", { text: "Alles hier:" }), segment(stufen(), werte.size === 1 ? [...werte][0] : null, (w) => stufe(liste, w)))),
      klappe("q" + q.nr, el("span", { text: "Einzeln einstellen" }), String(liste.length), () => reihen(liste, "q" + q.nr)));
  }
  const suchfeld = el("input", { type: "search", class: "eh-breit", placeholder: W.suche, "aria-label": W.suche });
  suchfeld.addEventListener("input", () => { sucht = suchfeld.value.trim().toLowerCase(); listeMalen(); });
  const listeBox = el("div", { class: "eh-stapel" });
  function listeMalen() {
    if (!sucht) return listeBox.replaceChildren(...o.quellen.map(quelle).filter(Boolean));
    const t = o.ordner.filter((x) => x.name.toLowerCase().includes(sucht));
    listeBox.replaceChildren(el("div", { class: "eh-wahl-liste" }, ...(t.length ? t.slice(0, 60).map(wahl) : [el("p", { class: "eh-hilfe", text: "Nichts gefunden." })])));
  }
  function malenAuswahl() {
    const alt = document.activeElement === suchfeld;
    listeMalen();
    auswahl.replaceChildren(karte(W.auswahl,
      hilfe("Ganz oben stellt ihr je Ordner alles auf einmal ein. „Einzeln einstellen“ öffnet die Liste darin."),
      o.fehler ? el("p", { class: "eh-hinweis-warn", text: "⚠️ " + o.fehler }) : null,
      v.leer ? el("p", { class: "eh-hinweis-warn", text: "⚠️ " + W.leer }) : null,
      !o.ordner.length && !o.fehler ? el("p", { class: "eh-hinweis", text: "Es ist noch kein Ordner eingetragen oder er ist leer. Den Link tragt ihr oben unter „Ordner“ ein." }) : null,
      o.ordner.length ? el("div", { class: "eh-legende" }, ...(shopAn() ? [["Aus", "nicht zu sehen"], ["Im Shop", "kostet Diamanten"], ["Gratis", "gehört eurem Kind sofort"]] : [["Aus", "nicht zu sehen"], ["Frei", "darf euer Kind hören"]])
        .map(([a, b]) => el("span", {}, el("b", { text: a }), " " + b))) : null,
      o.ordner.length > VIELE ? suchfeld : null, listeBox));
    if (alt) suchfeld.focus();
  }

  /* ------------------------------------------------ Shop */
  function malenShop() {
    const e = v.einstellungen, an = shopAn(), s = v.scan;
    const gratis = o ? o.ordner.filter((x) => x.stufe === "gratis").length : v.gratis;
    shop.replaceChildren(...[
      karte(W.shop, el("p", { class: "eh-hilfe", text: W.erklaert }),
        zeile(W.schalter, schalter(an, (w) => setze({ [W.an]: w }, { neu: true }))),
        an && !v.diamanten ? el("p", { class: "eh-hinweis-warn", text: "Für diese Person gibt es keine Diamanten, darum ist weiter alles frei." }) : null,
        an && v.leer ? el("p", { class: "eh-hinweis-warn", text: "⚠️ " + W.leer }) : null,
        !an && !gratis ? el("p", { class: "eh-hinweis", text: `Tipp: Nach dem Einschalten stellt ihr unter „Auswahl“ etwas auf „Gratis“, zum Beispiel ${W.bsp}.` }) : null,
        s ? el("div", { class: "eh-reihe eng" }, el("small", { class: "eh-app-stand", text: s.laeuft ? "⏳ Der Fernseher liest gerade eure Hörbücher ein …" : `${viele(s.anzahl, "Hörbuch", "Hörbücher")} gefunden` }),
          s.laeuft ? null : knopf("Neu einlesen", () => tu({ was: "einlesen" }), "leise klein", "Läuft ✔")) : null,
        an && s && !s.anzahl ? el("p", { class: "eh-hinweis", text: "Der Shop öffnet, sobald alles eingelesen ist. Bis dahin ist alles frei." }) : null,
        an ? zeile(W.preis, zahl(e[W.preisFeld], 0, 1000, (w, i) => setze({ [W.preisFeld]: w }, { feld: i }))) : null,
        an && art === "musik" ? zeile("Preis je Lied 💎", zahl(e.lied, 0, 1000, (w, i) => setze({ lied: w }, { feld: i }))) : null,
        an ? hilfe(art === "musik" ? "Vor dem Kauf kann euer Kind 30 Sekunden reinhören. Schon gekaufte Lieder werden angerechnet, wenn es später das ganze Album kauft. Soll ein Ordner etwas anderes kosten, tragt ihr den Preis je Album unter „Auswahl“ daneben ein."
          : "Vor dem Kauf kann euer Kind 30 Sekunden reinhören. Gekauft wird immer eine ganze Folge oder ein ganzes Hörbuch. Soll eine Reihe etwas anderes kosten, tragt ihr den Preis je Folge unter „Auswahl“ daneben ein.") : null),
      an && v.lieblinge ? karte("🎁 Umstieg", el("p", { class: "eh-hinweis", text: art === "musik" ? `${viele(v.lieblinge, "Lied", "Lieder")} aus den Lieblingsliedern und Playlisten ${v.lieblinge === 1 ? "gehört" : "gehören"} noch nicht zur Sammlung.`
        : `${viele(v.lieblinge, "Hörbuch hat", "Hörbücher hat")} euer Kind schon gehört, ${v.lieblinge === 1 ? "es gehört" : "sie gehören"} ihm aber noch nicht.` }),
      knopf(art === "musik" ? "🎁 Diese Lieder schenken" : "🎁 Diese Hörbücher schenken", () => tu({ was: "lieblinge" }), "haupt", "Geschenkt ✔")) : null,
      an && v.wunsch.length ? karte("💝 Wunschzettel", ...v.wunsch.map((x) => zeile(name(x), knopf("🎁 Schenken", () => tu({ was: "schenken", pfad: x.pfad }), "klein", "Geschenkt ✔")))) : null,
      an && v.gekauft.length ? sammlung() : null].filter(Boolean));
  }
  const name = (x) => `${x.name}${x.kuenstler ? ` (${x.kuenstler})` : ""}`;
  const sammlung = () => karte(`💎 Sammlung: ${v.gekauft.length}`, hilfe("„Zurück“ gibt die Diamanten zurück und stellt es wieder in den Shop."),
    ...v.gekauft.map((x) => el("div", { class: "eh-eintrag spalte" }, zeile(`${art === "hoerbuch" ? "🎧" : x.art === "album" ? "💿" : "🎵"} ${name(x)}`, knopf("Zurück", () => tu({ was: "zurueck", pfad: x.pfad }), "leise klein", "Zurückgegeben ✔")),
      el("small", { text: `${datum(x.zeit)} · ${x.geschenk ? "🎁 Geschenk" : `💎 ${x.preis}`}` }))));

  for (const [box, titel] of [[auswahl, W.auswahl], [shop, W.shop]]) box.replaceChildren(karte(titel, el("p", { class: "eh-hilfe", text: "Wird geladen …" })));
  laden();
  return { auswahl, shop, ordner: ordner(laden) };
}
