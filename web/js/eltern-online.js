/* FernsehFranzi 9.3.2 - Eltern-Seite: Online-Angebote (andere Projekte von BussDee) und „Unterstützen & Weitersagen“.
 * Die Angebote sind eigene Webseiten mit eigenen Konten und Bedingungen. Darum stehen sie getrennt vom Rest, jede mit einem Steckbrief:
 * Was ist das, was braucht man, was kostet es, was sieht das Kind am Fernseher. */
import { el } from "./gemeinsam.js";
import { karte, zeile, knopf } from "./eltern-helfer.js";

const link = (href, name, haupt = false) => el("a", { class: "eh-knopf " + (haupt ? "haupt" : "leise"), href, target: "_blank", rel: "noopener noreferrer", text: name });
const SEITE = "https://fernsehfranzi.familienfabrik.at/", GITHUB = "https://github.com/bussdee/fernsehfranzi";

/* Diese Sätze stehen offen da und nicht hinter ⓘ: Kosten und Bedingungen soll niemand suchen müssen */
const text = (t) => el("p", { class: "eo-text", text: t });

export const ONLINE = {
  schule: { name: "Klassenkiste", ids: ["klassenkiste", "spiel-schule"], adresse: "klassenkiste.eu",
    was: "Eine Schul-Plattform für Lehrkräfte, Eltern und Kinder: Stundenplan, Hausaufgaben, Termine und Nachrichten der Klasse.",
    fakten: [["Voraussetzung", "Die Klasse eures Kindes ist in der Klassenkiste."], ["Konto", "Ja, ein Eltern-Konto. Euer Kind hat eine eigene Anmeldung."], ["Internet", "Ja, für alles auf dieser Seite."]],
    kosten: [["Stundenplan, Hausaufgaben, Termine", "kostenlos"], ["Nachrichten, Elternbriefe, Krankmeldung (Telegram)", "kostenlos"], ["Karaoke mit den Liedern der Klassenkiste", "Premium"]],
    zusatz: "Karaoke mit den Liedern der Klassenkiste geht nur, wenn euer Eltern-Konto Premium hat und ihr es dort für euer Kind freigebt. Karaoke mit euren eigenen Band-Songs ist immer kostenlos.",
    knoepfe: [["https://klassenkiste.eu/registrieren?rolle=eltern", "Kostenlos registrieren", true], ["https://klassenkiste.eu/", "Klassenkiste öffnen"], ["https://klassenkiste.eu/preise", "Was kostet Premium?"]] },
  kinderwelten: { name: "Kinderwelten", ids: ["kinderwelten", "spiel-kinderwelten", "spiel-detektiv"], adresse: "app.familienfabrik.at",
    was: "Die Kinder-App der Familienfabrik: Geschichten, Rätsel, Detektivfälle, Abenteuer und Ideen für draußen.",
    fakten: [["Voraussetzung", "Keine."], ["Konto", "Nein."], ["Internet", "Ja, die Inhalte kommen direkt von der Familienfabrik."]],
    kosten: [["Geschichten & Rätsel", "kostenlos"], ["Detektiv & Abenteuer", "kostenlos"]],
    zusatz: "Die Kachel „Kinderwelten“ öffnet die ganze App im Browser. „Geschichten & Rätsel“ und „Detektiv & Abenteuer“ zeigen ihre Inhalte groß und passend für die Fernbedienung.",
    knoepfe: [["https://app.familienfabrik.at/", "Kinderwelten öffnen"], ["https://familienfabrik.at/", "Zur Familienfabrik"]] },
  radar: { name: "Familienradar", ids: ["spiel-radar"], adresse: "radar.familienfabrik.at",
    was: "Ausflugsziele für Familien, mit Filter für Regentage und kostenlose Ziele. Zu jedem Ort gibt es einen QR-Code fürs Handy.",
    fakten: [["Voraussetzung", "Keine. Es sind nur Orte zu sehen, die im Radar eingetragen sind."], ["Konto", "Nein."], ["Internet", "Ja."]],
    kosten: [["Ausflugstipps am Fernseher", "kostenlos"]],
    knoepfe: [["https://radar.familienfabrik.at/", "Familienradar öffnen"]] },
};

/** Steckbrief oben auf der Seite eines Angebots; darunter folgen die Schalter der Kacheln */
export function steckbrief(id) {
  const p = ONLINE[id];
  return karte(`Was ist ${id === "kinderwelten" ? "„Kinderwelten“" : id === "radar" ? "das Familienradar" : "die Klassenkiste"}?`,
    el("p", { class: "eo-marke" }, el("span", { text: "Eigenes Projekt von BussDee" }), el("span", { text: p.adresse })),
    el("p", { class: "eo-was", text: p.was }),
    el("dl", { class: "eo-fakten" }, ...p.fakten.flatMap(([a, b]) => [el("dt", { text: a }), el("dd", { text: b })])),
    el("h4", { text: "Was kostet es?" }),
    ...p.kosten.map(([a, b]) => zeile(a, el("span", { class: "eo-preis" + (b === "Premium" ? " premium" : ""), text: b }))),
    p.zusatz ? text(p.zusatz) : null,
    el("div", { class: "eh-reihe eo-knoepfe" }, ...p.knoepfe.map((k) => link(...k))));
}

export const onlineVorwort = () => karte("Andere Projekte, eigene Webseiten",
  text("Klassenkiste, Kinderwelten und Familienradar sind eigene Projekte von BussDee. Sie gehören nicht fest zu FernsehFranzi, brauchen Internet und haben eigene Adressen, zum Teil auch eigene Konten und Preise."),
  text("FernsehFranzi läuft vollständig ohne sie. Was ihr einschaltet, steht am Fernseher in einem eigenen Bereich: „Online-Welt“."));

/* ---------------------------------------------------------------- Unterstützen & Weitersagen */
const TEXT = "FernsehFranzi macht aus einem Raspberry Pi und eurem Fernseher einen Kinder-Fernseher, bei dem die Eltern bestimmen: Filme, Musik, Lernen, Spiele und feste Zeiten. Kostenlos und ohne Werbung.";
export function unterstuetzenKarten({ zeige }) {
  const nachricht = encodeURIComponent(`${TEXT}\n${SEITE}`);
  const kopieren = async () => {
    try { await navigator.clipboard.writeText(SEITE); }
    catch (_) {                                              /* ohne HTTPS gibt es keine Zwischenablage: der alte Weg */
      const f = el("textarea", { class: "eo-kopie", "aria-hidden": "true" }); f.value = SEITE; document.body.append(f); f.select();
      const ok = document.execCommand("copy"); f.remove();
      if (!ok) throw new Error("Bitte die Adresse von Hand kopieren: " + SEITE);
    }
    zeige("Link kopiert ✔");
  };
  return [
    karte("💛 Unterstützen",
      text("FernsehFranzi ist kostenlos, ohne Werbung und ohne Abo. BussDee entwickelt es in der Freizeit. Wenn es euch gefällt, freut sich BussDee über eine Spende. Sie ist freiwillig, und alle Funktionen bleiben auch ohne sie offen."),
      el("div", { class: "eh-reihe eo-knoepfe" }, link("https://paypal.me/bussdee", "Mit PayPal spenden", true), link("https://link.amazon/B0b8f0np1", "Das Handbuch als Buch (Werbelink)"))),
    karte("📣 Weitersagen",
      text("Kennt ihr eine Familie, der FernsehFranzi gefallen könnte? Der Link führt zur Seite mit der Demo zum Ausprobieren. Es wird nichts von selbst verschickt, ihr seht jede Nachricht vorher."),
      el("p", { class: "eo-adresse", text: SEITE.replace(/^https:\/\/|\/$/g, "") }),
      el("div", { class: "eh-reihe eo-knoepfe" },
        navigator.share ? knopf("Teilen …", () => navigator.share({ title: "FernsehFranzi", text: TEXT, url: SEITE }).catch(() => {}), "haupt", "") : null,
        knopf("Link kopieren", kopieren, navigator.share ? "leise" : "haupt", ""),
        link(`https://wa.me/?text=${nachricht}`, "Per WhatsApp"), link(`https://t.me/share/url?url=${encodeURIComponent(SEITE)}&text=${encodeURIComponent(TEXT)}`, "Per Telegram"),
        el("a", { class: "eh-knopf leise", href: `mailto:?subject=${encodeURIComponent("FernsehFranzi")}&body=${nachricht}`, text: "Per E-Mail" }))),
    karte("🛠️ Rückmeldung und Projekt",
      text("Ein Fehler oder eine Idee? Auf GitHub könnt ihr beides aufschreiben (Konto nötig, öffentlich sichtbar). Dort liegen auch neue Versionen."),
      el("div", { class: "eh-reihe eo-knoepfe" }, link(GITHUB + "/issues", "Fehler oder Idee melden"), link(GITHUB, "FernsehFranzi auf GitHub"), link("https://familienfabrik.at/", "familienfabrik.at")),
      text("Ein Projekt von familienfabrik.at. Entwickelt von BussDee.")),
  ];
}
