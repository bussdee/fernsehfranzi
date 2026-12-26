/* FernsehFranzi 8.0.144 (F3) – Vorrang der Ebenen auf dem Fernseher, an einer Stelle statt verstreuter id-Vergleiche in start.js.
 *
 * rang:              wer darf wen ersetzen – eine neue Ebene schließt die offene nur, wenn ihr Rang mindestens so hoch ist
 *                    (dieselbe Ebene öffnet sich nicht ein zweites Mal)
 * ueberSperre:       Ebene liegt über der Sperre (Tasten gehen trotz Sperre an sie, das Sperrbild bleibt verborgen)
 * verdecktMeldungen: solange sie offen ist, warten Nachrichten (Sonnenaufgang und Wecker gehen vor, 8.0.93)
 * Alles, was nicht in der Tabelle steht (Spiele, Hörbücher, Musik, Videos …), ist eine App-Ebene mit Rang 10.
 */
export const EBENEN = {
  "wecker-klingelt": { rang: 100, verdecktMeldungen: true },
  sonne:             { rang: 90, verdecktMeldungen: true },
  eltern:            { rang: 80, ueberSperre: true },
  pause:             { rang: 70 },
  nachtbitte:        { rang: 65, ueberSperre: true, verdecktMeldungen: true },          /* 9.0.11 */
  nacht:             { rang: 60 },
};
const APP = { rang: 10 };

export const ebene = (id) => (id ? EBENEN[id] || APP : null);

/** Darf die Ebene `neu` die offene Ebene `offen` (id oder leer) ersetzen? */
export function ersetzt(neu, offen) {
  if (!offen) return true;
  if (neu === offen) return false;
  return ebene(neu).rang >= ebene(offen).rang;
}

export const ueberSperre = (id) => Boolean(ebene(id)?.ueberSperre);
export const verdecktMeldungen = (id) => Boolean(ebene(id)?.verdecktMeldungen);
