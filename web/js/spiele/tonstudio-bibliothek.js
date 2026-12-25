/* FernsehFranzi 9 - Meine Musik: alles Selbstgemachte, geordnet in Liedern (Projekten). Ein Lied hat Text, Takte, Spuren, Mischungen
 * und Auftritte. Gelöscht wird nie von selbst: Spuren und Mischungen liegen 30 Tage im Papierkorb, für alles andere werden wie
 * bisher die Eltern gefragt. Jugendliche und Erwachsene holen sich Aufnahmen per Code aufs Handy. */
import { el } from "../gemeinsam.js";
import { waehlbar } from "../bausteine.js";
import { ton } from "./kern.js";
import { kachel, zeichen, zeichenKnopf, leer, datum, dauer, mehrzahl } from "./tonstudio-rahmen.js";
import { abspieler } from "./musik-abspieler.js";
import { seiten, teil } from "./musikstudio.js";

const FARBE = "#3b6ea5", SATZZEICHEN = ",.!?'";
const ART = { mischung: ["mischen", "Fertiges Lied"], auftritt: ["buehne", "Auftritt"], lied: ["text", "Eigener Text"], takt: ["raster", "Takt"], song: ["reihe", "Lied aus Takten"], aufnahme: ["geraeusch", "Geräusch"] };
const TITEL = ["Mein Lied", "Gute Laune", "Nachts wach", "Sommer", "Krach"];

async function neuesLied(st) {
  const titel = await st.eingabe({ titel: "Wie heißt dein Lied?", max: 40, vorschlaege: TITEL });
  if (!titel) return null;
  try { return await st.api.sende("/api/projekte/neu", { titel }); } catch (e) { st.fehler(e); return null; }
}

/** Frage nach dem Lied, in das etwas hinein soll: Kennung oder null */
export async function projektWaehlen(st, titel) {
  let liste = [];
  try { liste = (await st.api.hole("/api/projekte")).projekte.filter((p) => !p.sammel).slice(0, 5); } catch (e) { st.fehler(e); return null; }
  if (!liste.length) return (await neuesLied(st))?.id || null;
  return new Promise((fertig) => st.dialog({ titel, klasse: "hoch", ab: () => fertig(null), knoepfe: [
    { text: "Neues Lied", symbol: "neu", ok: async () => fertig((await neuesLied(st))?.id || null) },
    ...liste.map((p) => ({ text: p.titel, symbol: p.bild, ok: () => fertig(p.id) }))] }));
}

const inhaltText = (p) => [p.spuren ? mehrzahl(p.spuren, "Spur", "Spuren") : "", p.mischungen ? mehrzahl(p.mischungen, "fertige Fassung", "fertige Fassungen") : "", p.auftritte ? mehrzahl(p.auftritte, "Auftritt", "Auftritte") : "",
  p.takte ? mehrzahl(p.takte, "Takt", "Takte") : "", p.klaenge ? mehrzahl(p.klaenge, "Klang", "Klänge") : "", p.text ? "Text" : ""].filter(Boolean).slice(0, 2).join(" · ") || "Noch leer";

/* ------------------------------------------------------------ Alle Lieder */
export async function meineMusik(st, ich) {
  const d = await st.api.hole("/api/projekte");
  const s = st.baue(ich, { ort: "Mein Musikstudio", titel: "Meine Musik", klasse: "tn-bibliothek", marken: [["musik", mehrzahl(d.projekte.length, "Lied", "Lieder")]] });
  if (!s) return;
  if (d.umzug_offen) s.inhalt.append(el("p", { class: "tn-warnung", text: "Die Speicherkarte ist voll. Deine Musik ist da, aber Neues lässt sich gerade nicht ordnen." }));
  s.inhalt.append(el("div", { class: "tn-regal", "data-rollt": "" },
    kachel({ symbol: "neu", name: "Neues Lied", zusatz: "Leg einfach los", merk: "neu", ok: async () => { const p = await neuesLied(st); if (p && st.gilt(ich)) st.oeffne(seiten.projekt, { id: p.id }); } }),
    ...d.projekte.map((p, i) => kachel({ symbol: p.bild, name: p.titel, zusatz: inhaltText(p), merk: p.id, farbe: FARBE, erst: i === 0, ok: () => st.oeffne(seiten.projekt, { id: p.id }) })),
    d.papierkorb.length ? kachel({ symbol: "korb", name: "Papierkorb", zusatz: mehrzahl(d.papierkorb.length, "Aufnahme", "Aufnahmen"), merk: "korb", ok: () => st.oeffne(papierkorb) }) : null));
  st.fokus(ich);
}

async function papierkorb(st, ich) {
  const d = await st.api.hole("/api/projekte");
  const s = st.baue(ich, { ort: "Meine Musik", titel: "Papierkorb", tasten: [["OK", "zurückholen"], ["STOP", "zurück"]] });
  if (!s) return;
  s.inhalt.append(el("p", { class: "leise", text: "Nach 30 Tagen räumt der Fernseher hier auf." }), d.papierkorb.length ? el("div", { class: "tn-liste", "data-rollt": "" }, ...d.papierkorb.map((x) => {
    const k = el("div", { class: "tn-zeile" }, zeichen(x.art === "mischung" ? "mischen" : "spuren"), el("div", { class: "tn-text" }, el("b", { text: x.name }), el("span", { text: [x.projekt_titel, dauer(x.sekunden), `weggelegt am ${datum(x.weg)}`].join(" · ") })), el("span", { class: "tn-rechts", text: "Zurückholen" }));
    return waehlbar(k, async () => { try { await st.api.sende("/api/projekte/zurueckholen", { id: x.id }); ton("ok"); st.api.hinweis(`„${x.name}“ ist wieder da.`); st.neu(ich); } catch (e) { st.fehler(e); } });
  })) : leer("Der Papierkorb ist leer.", "", st.sachlich));
  st.fokus(ich);
}

/* ------------------------------------------------------------ Aufs Handy, Löschen */
async function aufsHandy(st, was) {
  try {
    const d = await st.api.sende("/api/musik/teilen", was), h = document.createElement("template");
    h.innerHTML = d.qr;                                                /* SVG vom eigenen Server */
    st.dialog({ titel: "Aufs Handy holen", text: `„${d.titel}“ mit der Kamera scannen. Der Code gilt ${d.minuten} Minuten, im selben WLAN.`, inhalt: el("div", { class: "tn-qr" }, h.content), knoepfe: [{ text: "Fertig" }] });
  } catch (e) { st.fehler(e); }
}
function bitten(st, ich, art, x) {
  if (x.bitte) { st.api.hinweis("Die Frage ist schon gestellt. Die Antwort kommt bald."); return; }
  st.dialog({ titel: `„${x.titel}“ löschen?`, text: "Gelöscht ist endgültig. Deshalb fragt der Fernseher erst die Eltern.", wahl: 1, knoepfe: [
    { text: "Eltern fragen", ok: async () => { try { await st.api.sende("/api/meine-musik/bitte", { art, id: x.id }); st.api.hinweis("Die Eltern sind gefragt."); st.neu(ich); } catch (e) { st.fehler(e); } } },
    { text: "Behalten" }] });
}

/** Zeile zum Anhören mit „Mehr“ daneben. mehr: Knöpfe für den Dialog */
function stueck(st, x, { art, titel, unter, spieler, takte, mehr }) {
  const rechts = el("span", { class: "tn-rechts" }), lauf = el("i"), k = el("div", { class: "tn-zeile" }, zeichen(ART[art][0]),
    el("div", { class: "tn-text" }, el("b", { text: titel }), el("span", { text: unter })), rechts, el("div", { class: "tn-lauf" }, lauf));
  const zeige = () => { const an = spieler.ist(x); k.classList.toggle("laeuft", an); rechts.replaceChildren(zeichen(an ? "stopp" : "spielen")); if (!an) lauf.style.transform = "scaleX(0)"; };
  k.dataset.merk = art + x.id;
  waehlbar(k, () => { if (x.ohne_band) { st.api.hinweis("Zu diesem Text fehlt gerade der Band-Song."); ton("fehler"); return; } spieler.umschalten(x, takte); });
  k.zeige = zeige;
  k.stand = ({ sekunde, dauer: d }) => { if (spieler.ist(x) && d) lauf.style.transform = `scaleX(${Math.min(1, sekunde / d)})`; };
  zeige();
  const m = zeichenKnopf("neu", "Mehr", () => { spieler.stopp(); st.dialog({ titel, klasse: "hoch", knoepfe: [...mehr, { text: "Zurück" }] }); }, "klein", art + x.id + "-mehr");
  m.firstChild.remove();
  return { reihe: el("div", { class: "tn-stueck" }, k, m), k };
}
function mitSpieler(st, ich, stuecke, spieler) {
  spieler.beiWechsel(() => stuecke.forEach((x) => x.k.zeige()));
  spieler.beiStand((d) => stuecke.forEach((x) => x.k.stand(d)));
  ich.anhalten = () => spieler.stopp();
  ich.ende = () => spieler.stopp();
  ich.taste = (t) => { if (["MediaPlayPause", "MediaPlay", "MediaPause", "p", "P"].includes(t)) { if (spieler.laeuft()) spieler.stopp(); else st.gewaehlt()?.__ok?.(); return true; } return false; };
}

/* ------------------------------------------------------------ Ein Lied */
export async function projektSeite(st, ich, { id }) {
  await st.wartet;
  const [p, d] = await Promise.all([st.api.hole("/api/projekte/projekt?id=" + id), st.d || st.api.hole("/api/musikstudio")]);
  const s = st.baue(ich, { ort: "Meine Musik", titel: p.titel, klasse: "tn-projekt", marken: p.bitte ? [["uhr", "Löschen ist angefragt"]] : [["uhr", `vom ${datum(p.angelegt)}`]],
    tasten: [["OK", "öffnen oder anhören"], ["→", "mehr"], ["STOP", "zurück"]] });
  if (!s) return;
  const spieler = abspieler(st.api), teile = d.teil || Object.fromEntries((d.teile || []).map((t) => [t.teil, t]));
  const takte = p.teile.filter((t) => t.art === "takt"), handy = (was) => (st.teilen ? [{ text: "Aufs Handy", symbol: "handy", ok: () => aufsHandy(st, was) }] : []);
  const auftreten = (m) => teile.singen && { text: "Dazu singen", symbol: "buehne", ok: () => liedAuftreten(st, teile.singen, p, m) };
  const mischungen = [...p.mischungen].reverse().map((m) => stueck(st, { ...m, art: "mischung" }, { art: "mischung", titel: m.name, unter: `${dauer(m.sekunden)} · ${datum(m.zeit)}`, spieler, mehr: [auftreten(m), ...handy({ art: "ton", id: m.id, projekt: p.id }),
    { text: "In den Papierkorb", symbol: "korb", ok: async () => { try { await st.api.sende("/api/projekte/ton-loeschen", { projekt: p.id, id: m.id }); st.neu(ich); } catch (e) { st.fehler(e); } } }].filter(Boolean) }));
  const rest = p.teile.map((t) => stueck(st, t, { art: t.art, titel: t.titel, unter: [ART[t.art][1], t.sekunden ? dauer(t.sekunden) : "", datum(t.zeit), t.bitte ? "Löschen angefragt" : ""].filter(Boolean).join(" · "), spieler, takte, mehr: [
    ...(["auftritt", "aufnahme"].includes(t.art) ? handy({ art: t.art, id: t.id }) : []), { text: "Löschen", symbol: "korb", ok: () => bitten(st, ich, t.art, t) }] }));
  const alle = [...mischungen, ...rest], strophen = p.text ? p.text.split("\n").filter(Boolean).length : 0, eigene = p.spuren.filter((x) => x.art === "mikro").length;
  const tuer = (symbol, name, zusatz, merk, ok, erst = false) => kachel({ symbol, name, zusatz, merk, ok, erst, quer: true, farbe: FARBE });
  s.inhalt.append(el("div", { class: "tn-zwei" }, el("div", { class: "tn-tuerliste eins" },
    tuer("spuren", "Aufnehmen", eigene ? `${mehrzahl(eigene, "Spur", "Spuren")} aufgenommen` : "Singen und spielen", "mehrspur", () => st.oeffne(seiten.mehrspur, { id: p.id }), true),
    tuer("text", "Text", strophen ? mehrzahl(strophen, "Zeile", "Zeilen") : "Schreib deinen Text", "text", () => st.oeffne(textSeite, { id: p.id })),
    teile.takte?.frei ? tuer("raster", "Takt dazu", "Aus Klötzchen gebaut", "takt", () => teil(st, teile.takte, { start: "takt", projekt: p.id })) : null,
    p.sammel ? null : tuer(p.bild, "Name und Bild", "", "name", () => nameUndBild(st, ich, p)),
    p.sammel ? null : tuer("korb", "Löschen", p.bitte ? "Schon gefragt" : "", "weg", () => {
      if (alle.length || p.spuren.length || p.text) { bitten(st, ich, "projekt", { ...p }); return; }
      st.dialog({ titel: "Leeres Lied wegräumen?", wahl: 1, knoepfe: [{ text: "Wegräumen", ok: async () => { try { await st.api.sende("/api/projekte/leer-loeschen", { id: p.id }); st.zurueck(); } catch (e) { st.fehler(e); } } }, { text: "Behalten" }] });
    })),
    el("section", { class: "tn-spalte" }, el("h2", { text: "Das gehört dazu" }), alle.length ? el("div", { class: "tn-liste", "data-rollt": "" }, ...alle.map((x) => x.reihe))
      : leer("Hier ist noch nichts drin.", "Nimm etwas auf oder schreib einen Text.", st.sachlich))));
  mitSpieler(st, ich, alle, spieler);
  st.fokus(ich);
}

function nameUndBild(st, ich, p) {
  const setze = async (was) => { try { await st.api.sende("/api/projekte/aendern", { id: p.id, ...was }); st.neu(ich); } catch (e) { st.fehler(e); } };
  st.api.hole("/api/projekte").then((d) => { if (!st.gilt(ich)) return; st.dialog({ titel: p.titel, klasse: "bilder", wahl: 0, knoepfe: [
    { text: "Umbenennen", ok: async () => { const titel = await st.eingabe({ titel: "Neuer Name", start: p.titel, max: 40 }); if (titel) setze({ titel }); } },
    ...d.bilder.map((b) => ({ text: "", symbol: b, klasse: b === p.bild ? "an nur-bild" : "nur-bild", ok: () => setze({ bild: b }) }))] }); }).catch(st.fehler);
}

/* ------------------------------------------------------------ Text schreiben: Zeile für Zeile, sofort gespeichert */
async function textSeite(st, ich, { id }) {
  const p = await st.api.hole("/api/projekte/projekt?id=" + id);
  const s = st.baue(ich, { ort: p.titel, titel: "Text", klasse: "tn-textseite", tasten: [["OK", "Zeile schreiben"], ["→", "mehr"], ["STOP", "zurück"]] });
  if (!s) return;
  let zeilen = p.text ? p.text.split("\n") : [];
  const speichere = async (neu, merk) => {
    try { zeilen = (await st.api.sende("/api/projekte/aendern", { id, text: neu.join("\n") })).text.split("\n"); if (!zeilen[0] && zeilen.length === 1) zeilen = []; if (st.gilt(ich)) { zeichne(); ich.merk = merk; st.fokus(ich); } } catch (e) { st.fehler(e); }
  };
  const schreibe = async (i, start = "") => {
    const t = await st.eingabe({ titel: start ? "Zeile ändern" : "Neue Zeile", start, max: 60, mehr: SATZZEICHEN });
    if (t) speichere(i < zeilen.length && start ? zeilen.map((z, j) => (j === i ? t : z)) : [...zeilen.slice(0, i), t, ...zeilen.slice(i)], start ? "z" + i : "neu");
  };
  const liste = el("div", { class: "tn-liste tn-verse", "data-rollt": "" });
  s.inhalt.append(liste);
  const zeichne = () => {
    liste.replaceChildren(...zeilen.map((z, i) => {
      const k = waehlbar(el("div", { class: "tn-zeile" + (z ? "" : " pause") }, el("b", { text: z || "Neue Strophe" })), () => (z ? schreibe(i, z) : null));
      k.dataset.merk = "z" + i;
      const m = zeichenKnopf("neu", "Mehr", () => st.dialog({ titel: z || "Neue Strophe", klasse: "hoch", knoepfe: [
        { text: "Zeile darüber", symbol: "neu", ok: () => schreibe(i) }, ...(z ? [{ text: "Danach neue Strophe", symbol: "text", ok: () => speichere([...zeilen.slice(0, i + 1), "", ...zeilen.slice(i + 1)], "z" + i) }] : []),
        { text: "Zeile löschen", symbol: "korb", ok: () => speichere(zeilen.filter((_, j) => j !== i), "z" + Math.max(0, i - 1)) }, { text: "Zurück" }] }), "klein");
      m.firstChild.remove();
      return el("div", { class: "tn-stueck" }, k, m);
    }), zeichenKnopf("neu", zeilen.length ? "Nächste Zeile" : "Erste Zeile schreiben", () => schreibe(zeilen.length), "breit", "neu"));
  };
  zeichne();
  if (!ich.merk) ich.merk = "neu";
  st.fokus(ich);
}

/* ------------------------------------------------------------ Auftreten mit eigener Musik */
function liedAuftreten(st, t, p, m) {
  const text = p.text || p.teile.find((x) => x.art === "lied" && x.text)?.text || "";
  teil(st, t, { projekt: p.id, lied: { id: "eigen-" + p.id, titel: p.titel, liste: "Dein eigenes Lied", text: text || "Dein Auftritt!", musik: true, url: m.url, marken: null, dauer: m.sekunden } });
}
export async function eigeneLieder(st, ich) {
  const d = await st.api.hole("/api/projekte"), liste = d.projekte.filter((p) => p.mischungen);
  const s = st.baue(ich, { ort: "Singen", titel: "Eigene Lieder", klasse: "tn-bibliothek", tasten: [["OK", "singen"], ["STOP", "zurück"]] });
  if (!s) return;
  if (!liste.length) s.hilfe(["OK", "öffnen"], ["STOP", "zurück"]);
  s.inhalt.append(liste.length ? el("div", { class: "tn-regal", "data-rollt": "" }, ...liste.map((p) => kachel({ symbol: p.bild, name: p.titel, zusatz: p.text ? "Mit deinem Text" : "Ohne Text", merk: p.id, farbe: "#b3263d", ok: async () => {
    try { const g = await st.api.hole("/api/projekte/projekt?id=" + p.id); if (st.gilt(ich)) liedAuftreten(st, st.d.teil.singen, g, g.mischungen[g.mischungen.length - 1]); } catch (e) { st.fehler(e); }
  } })))
    : el("div", {}, leer("Noch kein Lied ist fertig gemischt.", "Nimm Spuren auf und drück dort auf „Mischen“. Dann kannst du hier damit auftreten.", st.sachlich), el("div", { class: "tn-mitte" }, zeichenKnopf("musik", "Zu meiner Musik", () => st.ersetze(seiten.musik)))));
  st.fokus(ich);
}

export async function auftritteSeite(st, ich) {
  await st.wartet;
  const liste = (await st.api.hole("/api/meine-musik")).eintraege.filter((x) => x.art === "auftritt");
  const s = st.baue(ich, { ort: "Singen", titel: "Meine Auftritte", klasse: "tn-auftritte", tasten: [["OK", "anhören"], ["→", "mehr"], ["STOP", "zurück"]] });
  if (!s) return;
  if (!liste.length) s.hilfe(["STOP", "zurück"]);
  const spieler = abspieler(st.api);
  const alle = liste.map((x) => stueck(st, x, { art: "auftritt", titel: x.titel, unter: [dauer(x.sekunden), datum(x.zeit), x.bitte ? "Löschen angefragt" : ""].filter(Boolean).join(" · "), spieler,
    mehr: [...(st.teilen ? [{ text: "Aufs Handy", symbol: "handy", ok: () => aufsHandy(st, { art: "auftritt", id: x.id }) }] : []), { text: "Löschen", symbol: "korb", ok: () => bitten(st, ich, "auftritt", x) }] }));
  s.inhalt.append(alle.length ? el("div", { class: "tn-liste", "data-rollt": "" }, ...alle.map((x) => x.reihe)) : leer("Noch kein Auftritt.", "Sing bei Karaoke oder einem Band-Song und drück am Ende auf „Behalten“.", st.sachlich));
  mitSpieler(st, ich, alle, spieler);
  st.fokus(ich);
}
