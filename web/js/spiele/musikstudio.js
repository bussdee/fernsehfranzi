/* FernsehFranzi 9 - Mein Musikstudio: vier Räume und eine Bibliothek.
 *
 *   v9.0.2: Jeder Name sagt, was man dort tut: Raum „Musik bauen“ (id bauen), Raum „Singen“ (id auftreten).
 *   Üben       Tagesplan, Bass-Abenteuer, Bass-Bühne, Stimmgerät, Metronom, Tempo-Trainer, Songbuch, Fortschritt
 *   Aufnehmen  Stimme und Instrument auf mehreren Spuren, Geräusche, Einmessen
 *   Musik bauen  Takt bauen, Lied bauen, eigener Text, Klang-Tasten (Soundboard), LMMS
 *   Singen     Karaoke, Band-Songs, eigene Lieder, was schon aufgenommen ist
 *   Meine Musik  alles Selbstgemachte, geordnet in Liedern (tonstudio-bibliothek.js)
 *
 * Jede Funktion steht an genau einer Stelle. Bass-Abenteuer, Karaoke und Lied-Bastler bleiben eigene Apps: Das Studio meldet sie mit
 * POST /api/start {innen: true} an, so zählen Zeitkonto, Sperrzeiten und Statistik je Teil weiter. Zurück im Studio meldet es sich
 * mit /api/ort. Die Seiten für Mehrspur, Üben und Bibliothek lädt das Studio erst beim Öffnen. */
import { el, protokoll } from "../gemeinsam.js";
import { ton } from "./kern.js";
import { rahmen, kachel, mehrzahl } from "./tonstudio-rahmen.js";
import { raumbild } from "./tonstudio-bilder.js";

const STUDIO = "spiel-musikstudio";
const MODUL = { "spiel-bassabenteuer": "bass-abenteuer", "spiel-karaoke": "karaoke", "spiel-lieder": "liedbastler" };
const FARBE = { "spiel-bassabenteuer": "#b8452a", "spiel-karaoke": "#a8326b", "spiel-lieder": "#c2477a" };
const spaeter = (datei, name) => async (st, ich, args) => (await import(`./${datei}.js`))[name](st, ich, args);
export const seiten = {
  ueben: spaeter("tonstudio-ueben", "raumUeben"), metronom: spaeter("tonstudio-ueben", "metronom"), tempo: spaeter("tonstudio-ueben", "tempoTrainer"),
  fortschritt: spaeter("tonstudio-ueben", "fortschritt"), musik: spaeter("tonstudio-bibliothek", "meineMusik"), projekt: spaeter("tonstudio-bibliothek", "projektSeite"),
  auftritte: spaeter("tonstudio-bibliothek", "auftritteSeite"), eigene: spaeter("tonstudio-bibliothek", "eigeneLieder"), mehrspur: spaeter("tonstudio-mehrspur", "mehrspur"),
  einmessen: spaeter("tonstudio-mehrspur", "einmessen"), aufnehmen, bauen, auftreten,
};

/** Studio-Stand frisch vom Server: {teile: {bass, singen, takte}, profi, projekte, …} */
async function laden(st) {
  await st.wartet;                                                     /* die Meldung vom letzten Teil soll schon mitzählen */
  const d = await st.api.hole("/api/musikstudio");
  st.d = { ...d, teil: Object.fromEntries(d.teile.map((t) => [t.teil, t])) };
  st.sachlich = Boolean(d.sachlich);
  st.teilen = Boolean(d.teilen);
  return st.d;
}
const grund = (t) => (t && !t.frei ? t.grund || "Gerade nicht frei" : "");

/* ------------------------------------------------------------ Eingang: vier Räume */
async function eingang(st, ich) {
  if (!st.d) { const s = st.baue(ich, { titel: "Mein Musikstudio" }); s?.inhalt.append(el("div", { class: "b-warten", text: "Einen Moment …" })); }
  const d = await laden(st);
  const s = st.baue(ich, { titel: "Mein Musikstudio", klasse: "tn-eingang", tasten: [["Pfeile", "wählen"], ["OK", "hinein"], ["STOP", "Startseite"]],
    marken: d.bitten ? [["uhr", `${mehrzahl(d.bitten, "Frage", "Fragen")} an die Eltern offen`]] : [] });
  if (!s) return;
  const u = d.ueben || {};
  const raum = (id, name, zusatz, farbe) => kachel({ bild: raumbild(id), name, zusatz, farbe, merk: id, ok: () => st.oeffne(seiten[id]), klasse: "tn-raum" });
  const neueste = (d.projekte || []).slice(0, 3);
  s.inhalt.append(
    el("div", { class: "tn-raeume" },
      raum("ueben", "Üben", u.schritte && u.fertig >= u.schritte ? "Heute geschafft" : u.fertig ? `Heute ${u.fertig} von ${u.schritte} Schritten` : "Bass spielen lernen", "#d9743f"),
      raum("aufnehmen", "Aufnehmen", "Dich selbst mit dem Mikro", "#6a4fb0"),
      raum("bauen", "Musik bauen", "Aus bunten Klötzchen", "#2f8f86"),
      raum("auftreten", "Singen", "Karaoke und eigene Lieder", "#b3263d")),
    el("div", { class: "tn-ablage" },
      kachel({ symbol: "reihe", quer: true, name: "Meine Musik", zusatz: d.projekte_anzahl ? `${mehrzahl(d.projekte_anzahl, "Lied", "Lieder")} von dir` : "Alles, was du machst", merk: "musik", farbe: "#3b6ea5", ok: () => st.oeffne(seiten.musik) }),
      ...neueste.map((p) => kachel({ symbol: p.bild, quer: true, name: p.titel, zusatz: "Hier weitermachen", merk: p.id, farbe: "#3b6ea5", ok: () => st.oeffne(seiten.projekt, { id: p.id }) }))));
  st.fokus(ich);
}

/** Raum aus Kacheln: [{…kachel, teil}] - Teile, die es in diesem Profil nicht gibt, fehlen ganz */
function raumSeite(st, ich, bild, titel, liste) {
  const s = st.baue(ich, { ort: "Mein Musikstudio", titel, klasse: "tn-raumseite" });
  if (!s) return;
  s.inhalt.append(el("div", { class: "tn-im-raum" }, el("div", { class: "tn-raumbild" }, raumbild(bild)), el("div", { class: "tn-tueren" }, ...liste.filter(Boolean).map((k) => kachel(k)))));
  st.fokus(ich);
}

async function aufnehmen(st, ich) {
  const d = await laden(st), farbe = "#6a4fb0";
  const los = (name) => async () => {
    const { projektWaehlen } = await import("./tonstudio-bibliothek.js"), id = await projektWaehlen(st, "In welches Lied?");
    if (id && st.gilt(ich)) st.oeffne(seiten.mehrspur, { id, name });
  };
  raumSeite(st, ich, "aufnehmen", "Aufnehmen", [
    { symbol: "mikro", name: "Meine Stimme", zusatz: "Singen, rappen, erzählen", farbe, merk: "stimme", ok: los("Stimme") },
    { symbol: "gitarre", name: "Mein Instrument", zusatz: "Bass, Gitarre, was du hast", farbe, merk: "instrument", ok: los("Instrument") },
    d.teil.takte && { symbol: "geraeusch", name: "Kurze Geräusche", zusatz: "Zum Einbauen in deine Musik", farbe, merk: "geraeusche", grund: grund(d.teil.takte), ok: () => teil(st, d.teil.takte, { start: "aufnahmen" }) },
    { symbol: "uhr", name: "Mikro einstellen", zusatz: "Einmal machen, dann passt es", farbe, merk: "einmessen", ok: () => st.oeffne(seiten.einmessen) },
  ]);
}

async function bauen(st, ich) {
  const d = await laden(st), farbe = "#2f8f86", t = d.teil.takte, p = d.profi;
  raumSeite(st, ich, "bauen", "Musik bauen", [
    t && { symbol: "raster", name: "Takt bauen", zusatz: "Ein kurzes Stück aus Klötzchen", farbe, merk: "takte", grund: grund(t), ok: () => teil(st, t, { start: "takt" }) },
    t && { symbol: "reihe", name: "Lied bauen", zusatz: "Deine Takte hintereinander", farbe, merk: "lied", grund: grund(t), ok: () => teil(st, t, { start: "lied" }) },
    d.teil.singen && d.dichten && { symbol: "text", name: "Eigener Text", zusatz: "Neue Worte zu einem Band-Song", farbe, merk: "dichten", grund: grund(d.teil.singen), ok: () => teil(st, d.teil.singen, { start: "dichten" }) },
    t && { symbol: "tasten", name: "Klang-Tasten", zusatz: "Jede Taste spielt einen Klang", farbe, merk: "board", grund: grund(t), ok: () => teil(st, t, { start: "board" }) },
    p && { symbol: "profi", name: "LMMS", zusatz: "Programm für Profis, mit Maus", farbe, merk: "lmms", grund: grund(p), ok: async () => {
      if (!p.frei) { st.api.hinweis(p.grund); ton("fehler"); return; }
      try { const a = await st.api.sende("/api/start", { id: p.id }); st.api.hinweis(a.meldung || "LMMS startet."); ton("ok"); } catch (e) { st.fehler(e); }
    } },
  ]);
}

async function auftreten(st, ich) {
  const d = await laden(st), farbe = "#b3263d", t = d.teil.singen;
  raumSeite(st, ich, "auftreten", "Singen", [
    t && { symbol: "mikro", name: "Karaoke", zusatz: "Lieder zum Mitsingen", farbe, merk: "karaoke", grund: grund(t), ok: () => teil(st, t, { start: "karaoke" }) },
    t && { symbol: "band", name: "Band-Songs", zusatz: "Echte Songs mit ganzer Band", farbe, merk: "band", grund: grund(t), ok: () => teil(st, t, { start: "band" }) },
    t && { symbol: "auftritt", name: "Eigene Lieder", zusatz: "Sing zu deiner eigenen Musik", farbe, merk: "eigene", grund: grund(t), ok: () => st.oeffne(seiten.eigene) },
    { symbol: "buehne", name: "Meine Auftritte", zusatz: "Anhören, was du gesungen hast", farbe, merk: "auftritte", ok: () => st.oeffne(seiten.auftritte) },
  ]);
}

/* ------------------------------------------------------------ Ein Teil im Studio
 * extra: {start, song, projekt, lied} geht ins Spiel, was: Schritt im Übungsplan, für den die Zeit zählt */
export function teil(st, t, extra = {}) {
  if (!t.frei) { st.api.hinweis(t.grund); ton("fehler"); return; }
  st.oeffne(teilSeite, { t, extra });
}
async function teilSeite(st, ich, { t, extra: { was, ...extra } }) {
  const box = st.box, klasse = box.className, farbe = box.style.getPropertyValue("--spielfarbe");
  let s = null, uhr = null;
  ich.ganz = true;                                                     /* alle Tasten gehören dem Spiel, STOP ohne Abnehmer führt zurück */
  ich.taste = (k) => { uhr?.regung(); return s ? Boolean(s.taste(k)) : k !== "Escape" && k !== "Backspace"; };
  ich.anhalten = () => s?.anhalten?.();
  ich.fortsetzen = () => s?.fortsetzen?.();
  ich.ende = () => {
    s?.schliesse?.();
    box.className = klasse;
    box.style.setProperty("--spielfarbe", farbe);
    st.wartet = Promise.all([uhr?.ende(), st.zu ? null : st.api.sende("/api/ort", { app: STUDIO }).catch(protokoll("/api/ort"))]);
  };
  try { await st.api.sende("/api/start", { id: t.id, innen: true }); }
  catch (e) { if (st.gilt(ich)) { st.fehler(e); st.zurueck(); } return; }
  const [modul, ueben] = await Promise.all([import(`./${MODUL[t.id]}.js`), was ? import("./tonstudio-ueben.js") : null]);
  if (!st.gilt(ich)) return;
  uhr = ueben?.uebungsuhr(st, was);
  box.replaceChildren();
  box.style.setProperty("--spielfarbe", FARBE[t.id]);
  s = modul.default.oeffne(box, { ...st.api, start: "", ...extra, imStudio: true, schliessen: () => { if (st.gilt(ich)) st.zurueck(); } });
  ton("ok");
}

/* ------------------------------------------------------------ Direkt hinein: #spiel-musikstudio/<ziel> */
const TUEREN = { songbuch: ["ueben", "bass", { start: "songbuch" }], stimmen: ["ueben", "bass", { start: "stimmen", was: "stimmen" }], buehne: ["ueben", "bass", { start: "buehne" }] };
export default {
  symbol: "🎵",
  oeffne(box, api) {
    const st = rahmen(box, api);
    (async () => {
      const ziel = api.start;
      if (TUEREN[ziel]) {
        const [raum, name, extra] = TUEREN[ziel], d = await laden(st).catch(protokoll("/api/musikstudio"));
        if (st.zu) return;
        if (d?.teil[name]?.frei) { st.lege(eingang, seiten[raum]); teil(st, d.teil[name], extra); return; }
      } else if (seiten[ziel] && ziel !== "projekt" && ziel !== "mehrspur") {
        await laden(st).catch(protokoll("/api/musikstudio"));
        if (st.zu) return;
        st.lege(eingang);
        st.oeffne(seiten[ziel]);
        return;
      }
      st.oeffne(eingang);
    })();
    return { taste: st.taste, anhalten: st.anhalten, fortsetzen: st.fortsetzen, schliesse: st.schliesse };
  },
};
