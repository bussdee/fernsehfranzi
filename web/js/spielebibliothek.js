/* FernsehFranzi 9 - Spiele-Bibliothek: eine Übersicht über eigene Spiele, Retro-Spiele und Programme.
 *
 * Hier entstehen nur Kachel-Daten (wie in retro.js), startseite.js zeichnet sie und führt den Fokus. Gestartet wird wie immer
 * über oeffne() in start.js, also durch dieselben Rechte und Zeitregeln.
 *   oben      „Zuletzt gespielt“ aus allem gemischt
 *   darunter  Auswahl: Alle · Lieblinge · Zu zweit · Kurz · Programme
 * Daten: /api/apps, /api/startseite (lieblinge, zuletzt, gespielt = letzte Stunde je Spiel) und /api/retro/bereich. */
import { bereichVon } from "./gemeinsam.js";
import { spielKachel } from "./retro.js";

/* Was die eigenen Spiele können. Kurz = eine Runde dauert höchstens etwa fünf Minuten. */
const ZU_ZWEIT = new Set(["spiel-memory", "spiel-vier", "spiel-handys"]);
const KURZ = new Set(["spiel-memory", "spiel-vier", "spiel-puzzle", "spiel-huepfen"]);
/* Spiele mit eigenem Titelbild unter bilder/start/spiele/ */
const MIT_BILD = new Set(["spiel-memory", "spiel-vier", "spiel-puzzle", "spiel-garten", "spiel-keks", "spiel-labyrinth", "spiel-huepfen", "spiel-handys",
  "spiel-zauberstift", "spiel-insel", "spiel-tierrettung", "spiel-atelier"]);

const programm = (a) => a.typ === "desktop";
/** Kachel eines eigenen Spiels oder Programms */
function karte(a, zusatz) {
  const kann = [ZU_ZWEIT.has(a.id) && "Zu zweit", KURZ.has(a.id) && "Kurz", programm(a) && "Programm"].filter(Boolean).join(" · ");
  return { ...a, motiv: MIT_BILD.has(a.id) ? "spiele/" + a.id : programm(a) ? "werkstatt" : "ostsee", bildkachel: true, zusatz: zusatz ?? (a.zusatz || kann) };
}

/** Zuletzt gespielt, Neuestes zuerst. „gespielt“ kennt nur die Stunde; innerhalb der Stunde hilft die Reihenfolge der Starts. */
function zuletzt({ apps, retro, games, gestaltung, anzahl }) {
  const starts = gestaltung.zuletzt || [], wann = gestaltung.gespielt || {}, platz = (id) => { const i = starts.indexOf(id); return i < 0 ? 99 : i; };
  const eigene = apps.filter((a) => (wann[a.id] || platz(a.id) < 99) && (programm(a) || bereichVon(a) === "spiele"))
    .map((a) => ({ zeit: (wann[a.id] || "") + (platz(a.id) < platz("games") ? "99" : "00"), rang: platz(a.id), daten: karte(a, "") }));
  const retros = games && retro?.da ? [retro.weiter, ...(retro.zuletzt || [])].filter((s) => s?.zuletzt).map((s) => ({ zeit: s.zuletzt, rang: 50,
    daten: { ...spielKachel(s, games, { weiter: s === retro.weiter, zuletzt: true, ...(s === retro.weiter && s.stand ? { zusatz: "Weiter, wo du warst" } : {}) }), bildkachel: true } })) : [];
  return [...eigene, ...retros].sort((a, b) => b.zeit.localeCompare(a.zeit) || a.rang - b.rang).slice(0, anzahl)
    .map((x) => ({ ...x.daten, kennung: "zuletzt:" + x.daten.id }));
}

/** {zuletzt, filter, eintraege, leer} - drin = Kacheln des Bereichs in der Reihenfolge der Eltern (samt Retro-Ordner) */
export function bibliothek({ alle, drin, retro, games, gestaltung, wahl, anzahl }) {
  const apps = alle.filter((a) => !a.im_studio), lieb = new Set(gestaltung.lieblinge || []), mitRetro = games && retro?.da;
  const eigene = drin.filter((a) => !a.ordner && !a.regal), retros = (liste) => (mitRetro ? (liste || []).map((s) => ({ ...spielKachel(s, games), bildkachel: true })) : []);
  const listen = {
    alle: () => drin.map((a) => (a.ordner || a.regal ? { ...a, bildkachel: true, motiv: a.regal ? "werkstatt" : "cyber" } : karte(a))),
    lieblinge: () => [...eigene.filter((a) => lieb.has(a.id)).map((a) => karte(a)), ...(retro?.lieblinge_auto ? [] : retros(retro?.lieblinge))],
    zweit: () => [...eigene.filter((a) => ZU_ZWEIT.has(a.id)).map((a) => karte(a)), ...retros(retro?.zweit)],
    kurz: () => eigene.filter((a) => KURZ.has(a.id)).map((a) => karte(a)),
    programme: () => apps.filter(programm).map((a) => karte(a)),
  };
  const namen = [["alle", "Alle", "Eigene Spiele, Retro und Programme"], ["lieblinge", "Lieblinge", "Lieblinge suchst du unter „Gestalten“ aus"], ["zweit", "Zu zweit", "Spiele für zwei"],
    ["kurz", "Kurz", "Eine Runde dauert nur ein paar Minuten"], ["programme", "Programme", "Große Programme mit Tastatur oder Maus"]];
  const da = namen.map(([id, name, info]) => ({ id, name, info, eintraege: listen[id]() })).filter((f) => f.id === "alle" || f.eintraege.length);
  const jetzt = da.find((f) => f.id === wahl) || da[0];
  return { zuletzt: zuletzt({ apps, retro, games, gestaltung, anzahl }), eintraege: jetzt.eintraege,
           filter: da.length < 2 ? [] : da.map((f) => ({ id: "filter-" + f.id, filter: f.id, name: f.name, info: f.info, an: f === jetzt, frei: true })) };
}
