/* FernsehFranzi 9 – Kennung je Kauf: Kommt die Antwort nicht an und das Kind drückt noch einmal, erkennt der Server dieselbe Anfrage
 * und bucht nicht doppelt. Erst nach einer Antwort des Servers gilt der nächste Druck als neuer Kauf. */
const offen = new Map();
const neu = () => Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");

/* was: worum es geht (z. B. "kauf:hut"), senden: (kennung) => Promise */
export async function einmal(was, senden) {
  if (!offen.has(was)) offen.set(was, neu());
  try {
    const antwort = await senden(offen.get(was));
    offen.delete(was);
    return antwort;
  } catch (fehler) {
    if (fehler.status) offen.delete(was);                 /* der Server hat abgelehnt: nichts gebucht */
    throw fehler;
  }
}
