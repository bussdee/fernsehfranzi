/* FernsehFranzi 8.0.238 - Franzi erschrickt bei lautem Krach (nur, solange ihre App offen ist).
 *
 * Das Mikro misst nur die Lautstärke (Audio-Faden, mikro-worklet.js, etwa 20 Werte je Sekunde) - nichts wird aufgenommen.
 * Laut genug ist, was deutlich über der eingemessenen Sprechlautstärke liegt (Eltern → Mikro einmessen):
 *   - Schreien: drei Messfenster hintereinander (≈ 150 ms) mit mindestens 2,5-facher Sprechlautstärke
 *   - Knall (Tür, Topf, Klatschen dicht am Mikro): eine Spitze mit 6-facher Sprechlautstärke
 * Danach hört Franzi 40 Sekunden lang nicht hin - so erschrickt sie nicht dauernd, und der Krach eines Spiels zählt nicht.
 */
import { mikroOeffnen, einsatzHoerer } from "./mikro.js";

export const SCHRECK = { faktor: 2.5, knallFaktor: 6, fenster: 3, sperreMs: 40000, dauerMs: 12000, sprechenVorgabe: 0.15 };

export const SCHRECK_SAETZE = [
  "Huch! 😱 Das war aber laut!",
  "Aaah! Was war das denn?!",
  "Hilfe, so ein Krach! Mir klingen die Ohren!",
  "Uiii! Da bin ich aber erschrocken!",
];
export const SCHRECK_SAETZE_SCHLAF = ["Huch! 😱 Ich habe doch geschlafen!", "Aaah! Was war das? Ich war gerade so schön am Träumen …"];
export const BERUHIGT = ["Puh … jetzt ist es wieder ruhig. Bitte nicht so laut, ja?", "Mein Herz klopft noch ganz schnell … aber jetzt geht's wieder."];

/** Sprechlautstärke aus der Einmessung - ohne gültige Messung ein vorsichtiger Wert. */
export function sprechPegel(messung) {
  const m = messung || {};
  return m.sprechen > 0 && m.grund > 0.0002 && m.sprechen > m.grund * 2 ? m.sprechen : SCHRECK.sprechenVorgabe;
}

/** Reine Rechnung (auch für Tests): (pegel {rms, spitze}, jetzt in ms) → true, wenn Franzi jetzt erschrickt. */
export function schreckRechner(sprechen) {
  const schwelle = Math.max(0.05, sprechen * SCHRECK.faktor), knall = Math.max(0.2, sprechen * SCHRECK.knallFaktor);
  let reihe = 0, gesperrtBis = -Infinity;
  return (p, jetzt) => {
    if (jetzt < gesperrtBis) { reihe = 0; return false; }
    reihe = p.rms >= schwelle ? reihe + 1 : 0;
    if (reihe >= SCHRECK.fenster || p.spitze >= knall) {
      reihe = 0;
      gesperrtBis = jetzt + SCHRECK.sperreMs;
      return true;
    }
    return false;
  };
}

/** Mikro öffnen und lauschen. darf() = false (Spiel, Musik, Schule …) → nicht hinhören. Rückgabe {stopp} oder null (kein Mikro). */
export async function schreckWache(aufSchreck, darf) {
  const mik = await mikroOeffnen();
  if (!mik) return null;
  const rechner = schreckRechner(sprechPegel(mik.messung));
  const hoerer = await einsatzHoerer(mik.ac, mik.knoten, {
    aufPegel: (p) => { if (darf() && rechner(p, performance.now())) aufSchreck(); },
  });
  if (!hoerer) { mik.stopp(); return null; }
  return { stopp() { hoerer.stopp(); mik.stopp(); } };
}
