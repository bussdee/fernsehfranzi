/* FernsehFranzi 9.3 - Tagesmaß der großen Spiele: Neues gibt es jeden Tag nur ein Stück weit, damit das Spiel über Wochen spannend bleibt. Wiederholen geht immer.
 * Gezählt wird im Spielstand (d.heute = {tag, zähler …}); am nächsten Kalendertag ist alles wieder frei. Ohne Bild und Ton, auch in Node prüfbar. */
export const tag = (t = new Date()) => `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
/** Wie viele davon gehen heute noch? */
export const rest = (d, was, max, heute = tag()) => (d.heute?.tag === heute ? Math.max(0, max - (d.heute[was] || 0)) : max);
export function zaehle(d, was, heute = tag()) {
  if (d.heute?.tag !== heute) d.heute = { tag: heute };
  d.heute[was] = (d.heute[was] || 0) + 1;
}
/** Laufende Nummer des Tages (für „jeden Tag etwas anderes“) */
export const tagNummer = (heute = tag()) => Math.round(Date.parse(heute + "T12:00:00Z") / 864e5);
