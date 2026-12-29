/* FernsehFranzi 9 – Eltern-Seite: Buchungen des Diamanten-Kontos (vorher 8.0.70 „Diamanten-Liste“ in eltern-inhalte.js).
 * Zeigt das Profil, das gerade am Fernseher aktiv ist – wie die ganze Eltern-Seite. */
import { hole, sende, el } from "./gemeinsam.js";
import { karte, hilfe, knopf, kurzliste, segment, zeile, zahl } from "./eltern-helfer.js";

const FILTER = [["alle", "Alle"], ["ein", "Bekommen"], ["aus", "Ausgegeben"]];
const ART = { ausgabe: "ausgegeben", erstattung: "erstattet", ruecknahme: "von euch zurückgenommen" };
const zeit = (z) => `${z.slice(8, 10)}.${z.slice(5, 7)}. ${z.slice(11, 16)}`;
const diamanten = (n) => `${n} ${n === 1 ? "Diamant" : "Diamanten"}`;

/** 9.0.6: für jede Tätigkeit die Zahl der Diamanten (0 = keine). d.belohnungen kommt vom Server (belohnungen.py). */
export function karteBelohnungen(d, einstellung) {
  const liste = d.belohnungen || [], werte = Object.fromEntries(liste.map((b) => [b.id, b.anzahl]));
  const gruppen = [...new Set(liste.map((b) => b.gruppe))];
  return karte("🎁 Wofür gibt es wie viele Diamanten?",
    hilfe("Alles, was euer Kind schafft, bringt Diamanten statt Spielzeit. 0 = dafür gibt es keine."),
    ...gruppen.flatMap((g) => [el("h4", { text: g }), ...liste.filter((b) => b.gruppe === g).map((b) => zeile(`${b.symbol} ${b.text}`,
      zahl(b.anzahl, 0, 20, (v, i) => { b.anzahl = werte[b.id] = v; einstellung("belohnungen", werte, { feld: i }); }), el("small", { text: "💎" })))]),
    hilfe("An anderer Stelle stellt ihr ein: Schatztruhe und Serie (Karte darunter), Lernzeit (Erinnerungen & Pausen), Ämter (je Aufgabe) und wie viele Diamanten " +
          "es im Lernort höchstens am Tag gibt (Lernort → Belohnung)."));
}

export function karteDiamanten() {
  const kopf = el("p", { class: "eh-hilfe" }), box = el("div", {}, hilfe("Lädt …"));
  let stand = null, filter = "alle";

  const zeichne = () => {
    if (!stand) return;
    if (!stand.moeglich) {
      kopf.textContent = "Dieses Profil ist erwachsen und sammelt keine Diamanten." + (stand.sterne ? ` Aufgehoben: ${stand.sterne} 💎.` : "");
      box.replaceChildren();
      return;
    }
    kopf.textContent = `Auf dem Konto: ${stand.sterne} 💎 · insgesamt verdient: ${stand.verdient} (Level ${stand.level})` +
      (stand.reserviert ? ` · gerade reserviert: ${stand.reserviert} 💎` : "");
    const tage = new Map();
    for (const e of stand.eintraege) {
      if ((filter === "ein" && e.anzahl <= 0) || (filter === "aus" && e.anzahl > 0)) continue;
      const tag = e.zeit.slice(0, 10);
      tage.set(tag, [...(tage.get(tag) || []), e]);
    }
    if (!tage.size) { box.replaceChildren(hilfe("Keine Buchungen in den letzten 60 Tagen.")); return; }
    box.replaceChildren(...kurzliste([...tage].map(([tag, liste]) => el("div", { class: "eh-sterne-tag" },
      el("h4", { text: new Date(tag + "T12:00").toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" }) }),
      ...liste.map(buchung))), 4));
  };

  function buchung(e) {
    const info = [e.zeit.slice(11, 16) + " Uhr", e.art === "verdienst" ? "" : ART[e.art],
                  e.zurueck ? `${e.art === "ausgabe" ? "erstattet" : "zurückgenommen"} am ${zeit(e.zurueck)}` : ""].filter(Boolean).join(" · ");
    return el("div", { class: "eh-eintrag eh-stern" + (e.zurueck ? " zurueck" : "") + (e.anzahl > 0 ? "" : " aus"), "data-nr": String(e.nr) },
      el("b", { class: "eh-stern-n", text: `${e.anzahl > 0 ? "+" : ""}${e.anzahl} 💎` }),
      el("div", { class: "eh-app-name" }, el("span", { text: e.grund || "Diamanten" }), el("small", { text: info })),
      e.art === "verdienst" && !e.zurueck ? knopf("Zurücknehmen", async () => {
        if (!confirm(`${diamanten(e.anzahl)} für „${e.grund}“ zurücknehmen?\n\nDer Kontostand sinkt (nie unter 0), ` +
                     "Level und Diamanten-Tage zählen sie nicht mehr. Am Fernseher erscheint ein kurzer Hinweis.")) return;
        stand = await sende("/api/eltern/sterne-zuruecknehmen", { nr: e.nr });
        zeichne();
      }, "gefahr leise", "Zurückgenommen ✔") : null);
  }

  hole("/api/eltern/sterne").then((x) => { stand = x; zeichne(); }).catch((f) => box.replaceChildren(hilfe("⚠️ " + f.message)));
  return karte("📜 Diamanten-Buchungen",
    hilfe("Wofür es in den letzten 60 Tagen Diamanten gab und wofür sie ausgegeben wurden. Wurde etwas erschummelt (z. B. Liste abgehakt, " +
          "aber nicht gemacht), nehmt die Diamanten hier zurück."),
    kopf, segment(FILTER, filter, (w) => { filter = w; zeichne(); }), box);
}
