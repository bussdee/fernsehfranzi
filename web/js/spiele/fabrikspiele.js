/* FernsehFranzi 9.0.2 - Detektivfälle, Abenteuer und Quiz der Familienfabrik als eigene Seiten am Fernseher.
 * Geöffnet aus „Geschichten & Rätsel“ (kinderwelten.js) und der Kachel „Detektiv & Abenteuer“ (detektiv.js), Daten und Spielstände: server/fernsehfranzi/fabrikspiele.py */
import { el } from "../gemeinsam.js";
import { knopf } from "../bausteine.js";
import { ton, konfetti } from "./kern.js";
import { buehne, txt, motiv, marke, kopfzeile, karte, einpassen, sterne, zustandszeile } from "./fabrik-teile.js";
import { detektiv } from "./fabrik-detektiv.js";

const WEG = "/api/kinderwelten/fabrik";
let stil = null;
export function stilLaden() {
  stil ||= new Promise((ok) => { const l = el("link", { rel: "stylesheet", href: "/css/fabrik.css" }); l.onload = ok; l.onerror = () => { stil = null; l.remove(); ok(); }; document.head.append(l); });
  return stil;
}
const mischen = (liste) => { const a = [...liste]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };

/** art = detektiv | abenteuer | quiz; hinaus() führt zurück in „Geschichten & Rätsel“ */
export async function oeffneFabrik(box, api, art, hinaus) {
  await stilLaden();
  box.classList.add("b-wurzel", "fabrik");
  const b = buehne(box, api);
  let lauf = null, gemerkt = "";
  const zurueck = () => { b.schliesse(); hinaus(); };
  const uebersicht = () => { lauf?.schliesse?.(); lauf = null; return { detektiv: faelle, abenteuer: geschichten, quiz: quizListe }[art](); };
  const hole = (id) => { gemerkt = id; return b.lade(`${WEG}/spiel?art=${art}&id=${encodeURIComponent(id)}`, uebersicht); };
  const vorwahl = (k, id) => { if (id === gemerkt) k.dataset.start = ""; return k; };

  /* ---------------------------------------------------------------- Detektivfälle */
  async function faelle() {
    const d = await b.lade(`${WEG}?art=detektiv`, zurueck);
    if (!d) return;
    const mappen = d.eintraege.map((f) => vorwahl(karte("fa-fall b-papier" + (f.zu ? " zu" : ""), () => fall(f), txt("span", "fa-lasche", `Fall ${f.nr}`), motiv({ symbol: f.zu ? "🔒" : f.geloest ? "🏆" : "🔎" }),
      txt("b", "", f.titel), txt("small", "", f.untertitel), el("span", { class: "fa-stufe" }, sterne(f.stufe), txt("span", "", f.stufe_name)),
      zustandszeile(f.angefangen ? "neu" : f.geloest ? "fertig" : "", f.zu ? `Löse zuerst Fall ${f.zu}` : f.angefangen ? "Weiterermitteln" : f.geloest ? `Gelöst · Rekord ${f.rekord}` : "Bereit zur Ermittlung")), f.id));
    if (!gemerkt) (mappen.find((_, i) => d.eintraege[i].angefangen) || mappen.find((_, i) => !d.eintraege[i].zu && !d.eintraege[i].geloest) || mappen[0]).dataset.start = "";
    b.blatt([kopfzeile("Detektivfälle", "Untersucht Orte, sammelt Hinweise und findet heraus, wer es war."), el("div", { class: "fa-faelle", "data-rollt": "", style: `--n: ${Math.min(3, mappen.length)}` }, ...mappen), b.tasten(["← →", "wählen"], ["OK", "öffnen"])],
      { klasse: "fa-auswahl", zurueck });
  }
  async function fall(f) {
    if (f.zu) { ton("anschlag"); b.melde(`Löst zuerst Fall ${f.zu}, dann öffnet sich diese Akte.`); return; }
    ton("ok");
    const d = await hole(f.id);
    if (!d) return;
    const starte = (stand) => { lauf = detektiv(b, d.spiel, stand, { zurueck: uebersicht }); };
    if (d.stand.lauf) b.frage(d.spiel.titel, `Ihr habt schon ${d.stand.lauf.hinweise.length} von ${Object.keys(d.spiel.hinweise).length} Hinweisen gefunden.`, [["Weiterermitteln", () => starte(d.stand)], ["Von vorn beginnen", () => starte({})]], { zurueck: uebersicht, symbol: "🔎" });
    else if (d.spiel.kurz) b.lesen({ marke: `Fall ${d.spiel.nr}`, titel: d.spiel.titel, symbol: "🔎", text: d.spiel.kurz }, () => starte(d.stand), { knopfText: "Fall annehmen", zurueck: uebersicht });
    else starte(d.stand);
  }

  /* ---------------------------------------------------------------- Abenteuer */
  async function geschichten() {
    const d = await b.lade(`${WEG}?art=abenteuer`, zurueck);
    if (!d) return;
    const alle = d.eintraege.reduce((n, g) => n + g.enden.length, 0), da = d.eintraege.reduce((n, g) => n + g.enden.filter(Boolean).length, 0);
    b.blatt([kopfzeile("Abenteuer", "Du entscheidest, wie es weitergeht. Findest du alle Enden?", marke("🏆", `${da} von ${alle}`, "Gefundene Enden")),
      el("div", { class: "fa-abenteuer", "data-rollt": "" }, ...d.eintraege.map((g) => vorwahl(karte("fa-buch b-papier", () => abenteuer(g.id), motiv(g), el("span", { class: "fa-karte-text" }, txt("b", "", g.titel), txt("small", "", g.text),
        el("span", { class: "fa-enden" }, ...g.enden.map((e) => (e ? motiv(e) : el("span", { class: "fa-symbol fehlt", text: "?" }))), g.angefangen ? el("em", { class: "neu", text: "Weiterlesen" }) : null))), g.id))),
      b.tasten(["← → ↑ ↓", "wählen"], ["OK", "öffnen"])], { klasse: "fa-auswahl", zurueck });
  }
  async function abenteuer(id) {
    ton("ok");
    const d = await hole(id);
    if (!d) return;
    const g = d.spiel;
    let weg = [];
    const sichere = () => b.sichere({ art, id, lauf: { weg } });
    const zeige = (knoten) => {
      const k = g.knoten[knoten], text = txt("div", "fa-text", k.text);
      const wahl = k.ende ? [karte("fa-tat", () => { ton("ok"); ende(k.ende); }, motiv({ symbol: "🏆" }), el("span", { class: "fa-karte-text" }, el("b", { text: "Welches Ende ist das?" })))]
        : k.wahl.map((w) => karte("fa-tat", () => { ton("ok"); weg.push(w.weiter); sichere(); zeige(w.weiter); }, motiv({ symbol: w.symbol || "➡️" }), el("span", { class: "fa-karte-text" }, txt("b", "", w.text))));
      b.blatt([kopfzeile(g.kurztitel || g.titel, `${g.held} entscheidet mit dir`, marke("📖", `Seite ${weg.length}`, "Weg")),
        el("div", { class: "fa-geschichte" }, el("div", { class: "fa-akte b-papier mit-bild" }, el("div", { class: "fa-foto" }, motiv(g)), el("div", { class: "fa-blatt" }, text)), el("div", { class: "fa-taten" }, ...wahl)),
        b.tasten(["↑ ↓", "wählen"], ["OK", "entscheiden"])], { klasse: "fa-lesen fa-weg", zurueck: uebersicht, liest: () => [k.text, ...(k.ende ? [] : k.wahl.map((w) => w.text))].join(" ") });
      einpassen(text, [3.2, 3, 2.8, 2.6, 2.4]);
    };
    const los = () => { weg = [g.start]; zeige(g.start); };
    async function ende(eid) {
      const e = g.enden.find((x) => x.id === eid), erg = await b.sichere({ art, id, ergebnis: { ende: eid, punkte: e.punkte } });
      if (b.zu) return;
      const gefunden = erg.enden || [eid], alle = g.enden.every((x) => gefunden.includes(x.id));
      const nochmal = knopf("Anderen Weg probieren", () => { ton("ok"); los(); }), andere = knopf("Zu den Abenteuern", () => { ton("ok"); uebersicht(); }, alle ? "" : "leise-knopf");
      b.blatt([el("div", { class: "fa-akte b-papier fa-schluss" }, txt("span", "fa-lasche", g.kurztitel || g.titel),
        el("div", { class: "fa-schluss-links" }, motiv(e), txt("h1", "", e.name), el("p", { text: `${e.punkte} Punkte` }), erg.neu ? el("span", { class: "fa-stempel", text: "Neu entdeckt" }) : null),
        el("div", { class: "fa-punkte" }, el("h2", { text: alle ? "Du hast alle Enden gefunden!" : `${gefunden.length} von ${g.enden.length} Enden gefunden` }),
          el("div", { class: "fa-endliste" }, ...g.enden.map((x) => el("div", { class: gefunden.includes(x.id) ? "" : "fehlt" }, gefunden.includes(x.id) ? motiv(x) : el("span", { class: "fa-symbol", text: "?" }), gefunden.includes(x.id) ? txt("b", "", x.name) : el("b", { text: "Noch geheim" })))),
          !erg.neu && !alle ? el("p", { class: "fa-hilfe", text: "Dieses Ende kennst du schon. Entscheide dich beim nächsten Mal anders!" }) : null)),
        el("div", { class: "fa-fuss" }, nochmal, andere), b.tasten(["← →", "wählen"], ["OK", "bestätigen"])], { klasse: "fa-schlussseite", zurueck: uebersicht, start: alle ? andere : nochmal, liest: () => e.name });
      ton("sieg");
      if (erg.neu) konfetti(box);
    }
    const alt = d.stand.lauf?.weg;
    if (alt?.length > 1) b.frage(g.titel, "Du hast diese Geschichte schon angefangen.", [["Weiterlesen", () => { weg = [...alt]; zeige(weg.at(-1)); }], ["Von vorn beginnen", los]], { zurueck: uebersicht, symbol: "📖" });
    else los();
  }

  /* ---------------------------------------------------------------- Quiz */
  async function quizListe() {
    const d = await b.lade(`${WEG}?art=quiz`, zurueck);
    if (!d) return;
    const reihe = (q) => vorwahl(karte("fa-quiz", () => (q.bereiche.length ? bereichWahl(q) : quiz(q.id)), motiv(q), el("span", { class: "fa-karte-text" }, txt("b", "", q.titel), txt("small", "", q.art === "wissen" ? "Erdkunde, Natur und mehr" : q.reihe),
      el("em", { class: q.gespielt ? "fertig" : "neu", text: q.gespielt ? `Rekord ${q.rekord}` : `${q.fragen} Fragen` }))), q.id);
    b.blatt([kopfzeile("Quiz", "Fragen zu den Geschichten gehen leichter, wenn du sie vorher liest."), el("div", { class: "fa-quizliste", "data-rollt": "" }, ...d.eintraege.sort((x, y) => (y.art === "wissen") - (x.art === "wissen")).map(reihe)),
      b.tasten(["← → ↑ ↓", "wählen"], ["OK", "starten"])], { klasse: "fa-auswahl", zurueck });
  }
  function bereichWahl(q) {
    ton("ok"); gemerkt = q.id;
    b.blatt([kopfzeile(q.titel, "Worüber willst du rätseln?"), el("div", { class: "fa-optionen viele" }, ...q.bereiche.map((x) => { const [, s, n] = /^(\p{Extended_Pictographic}\u{FE0F}?)\s*(.+)$/u.exec(x.name) || [null, "💡", x.name]; return karte("fa-option", () => quiz(q.id, x.id), motiv({ symbol: s }), el("span", { class: "fa-karte-text" }, txt("b", "", n))); })),
      b.tasten(["← → ↑ ↓", "wählen"], ["OK", "starten"])], { klasse: "fa-anklage", zurueck: uebersicht });
  }
  async function quiz(id, bereich = "") {
    ton("ok");
    const d = await hole(id);
    if (!d) return;
    const q = d.spiel, passend = q.fragen.filter((f) => f.bereich === bereich), fragen = mischen(passend.length ? passend : q.fragen).slice(0, q.runde || undefined);
    let nr = 0, punkte = 0, richtig = 0, serie = 0;
    const frage = () => {
      const f = fragen[nr], ordnung = mischen(f.antworten.map((_, i) => i));
      let rest = q.sekunden || 0, fertig = false, takt = 0;
      const zeit = q.sekunden ? marke("⏳", String(rest), "Sekunden") : null;
      const antworte = (i) => {
        if (fertig) return;
        fertig = true; clearInterval(takt);
        const ok = i === f.richtig;
        if (ok) { richtig++; serie++; punkte += q.punkte.find((p) => serie >= p.serie).punkte + Math.round(rest * q.zeitpunkte); } else serie = 0;
        karten.forEach((k, n) => { k.classList.toggle("gut", ordnung[n] === f.richtig); k.classList.toggle("schlecht", ordnung[n] === i && !ok); k.removeAttribute("data-f"); k.classList.remove("gewaehlt"); });
        const weiter = knopf(nr < fragen.length - 1 ? "Weiter" : "Zum Ergebnis", () => { ton("ok"); nr++; if (nr < fragen.length) frage(); else ergebnis(); });
        fuss.replaceChildren(el("div", { class: "fa-rueck " + (ok ? "gut" : "schlecht") }, el("b", { text: ok ? (serie > 2 ? `Richtig! ${serie} am Stück!` : "Richtig!") : i === null ? "Die Zeit ist um." : "Nicht ganz." }), txt("span", "", f.erklaerung || (ok ? "" : `Richtig ist: ${f.antworten[f.richtig]}`))), weiter);
        s.fokus.waehle(weiter);
        ton(ok ? "sieg" : "fehler");
      };
      const karten = ordnung.map((i, n) => karte("fa-antwort", () => antworte(i), el("i", { text: "ABCDEF"[n] }), txt("b", "", f.antworten[i])));
      const fuss = el("div", { class: "fa-fuss" });
      const s = b.blatt([kopfzeile(q.titel, `Frage ${nr + 1} von ${fragen.length}`, zeit, marke("⭐", String(punkte), "Punkte")), el("div", { class: "fa-quizfrage b-papier" }, txt("h1", "", f.frage)), el("div", { class: "fa-antworten" }, ...karten), fuss,
        b.tasten(["← → ↑ ↓", "wählen"], ["OK", "antworten"])], { klasse: "fa-quizseite", zurueck: () => (nr ? b.frage("Quiz beenden?", "Deine Punkte aus dieser Runde zählen dann nicht.", [["Weiterspielen", () => frage()], ["Beenden", uebersicht]], { zurueck: uebersicht, symbol: "💡" }) : uebersicht()),
        schliesse: () => clearInterval(takt), liest: () => [f.frage, ...ordnung.map((i) => f.antworten[i])].join(". ") });
      if (zeit) takt = setInterval(() => { rest--; zeit.lastChild.textContent = String(rest); if (rest <= 0) antworte(null); }, 1000);
    };
    async function ergebnis() {
      const erg = await b.sichere({ art, id, ergebnis: { punkte } }), quote = richtig / fragen.length;
      if (b.zu) return;
      const knoepfe = [knopf("Noch eine Runde", () => quiz(id, bereich)), knopf("Zu den Quiz", () => { ton("ok"); uebersicht(); }, "leise-knopf")];
      b.blatt([el("div", { class: "fa-akte b-papier fa-schluss" }, txt("span", "fa-lasche", q.titel), el("div", { class: "fa-schluss-links" }, motiv({ symbol: quote >= 0.9 ? "🏆" : quote >= 0.6 ? "⭐" : "💪" }), el("h1", { text: `${punkte} Punkte` }), erg.neu ? el("span", { class: "fa-stempel", text: "Neuer Rekord" }) : null),
        el("div", { class: "fa-punkte" }, el("h2", { text: `${richtig} von ${fragen.length} richtig` }), el("p", { text: quote >= 0.9 ? "Großartig! Du kennst dich richtig gut aus." : quote >= 0.6 ? "Gut gemacht!" : "Beim nächsten Mal klappt es bestimmt besser." }), erg.rekord && !erg.neu ? el("p", { class: "fa-hilfe", text: `Dein Rekord: ${erg.rekord}` }) : null)),
        el("div", { class: "fa-fuss" }, ...knoepfe), b.tasten(["← →", "wählen"], ["OK", "bestätigen"])], { klasse: "fa-schlussseite", zurueck: uebersicht });
      ton(quote >= 0.6 ? "sieg" : "ok");
      if (erg.neu) konfetti(box);
    }
    frage();
  }

  uebersicht();
  return { taste: b.taste, schliesse() { lauf?.schliesse?.(); lauf = null; b.schliesse(); } };
}
