/* Englisch vorsprechen: mitgelieferte Tondateien (web/klang/englisch, werkzeuge/englisch_ton.py) und auf dem Gerät gesprochene Schulwörter.
 * Die Wörter und Sätze selbst stehen seit v9 in den Lernpaketen (server/fernsehfranzi/lernpakete). */
export const tonName = (w) => String(w).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/-+/g, "-").replace(/^-|-$/g, "");
let tonListe = null, spieler = null;
export function englischTonListe() {
  if (!tonListe) tonListe = fetch("/klang/englisch/liste.json").then((r) => (r.ok ? r.json() : {})).catch(() => ({}));
  return tonListe;
}
/** Spricht das englische Wort vor. Promise: true, wenn es gesprochen wurde (nach dem Ende), false ohne Tondatei. */
let eigeneListe = null;              /* 8.0.263: Schulwörter der Eltern, auf dem Gerät mit Piper gesprochen (WAV) */
const eigeneTonListe = () => {
  if (!eigeneListe) {
    eigeneListe = fetch("/api/englisch-ton-liste").then((r) => (r.ok ? r.json() : {})).catch(() => ({}));
    setTimeout(() => { eigeneListe = null; }, 60000);              /* neue Wörter kommen im Hintergrund dazu */
  }
  return eigeneListe;
};
export async function sprichEnglisch(wort) {
  const liste = await englischTonListe();
  let name = liste[wort], adresse = name && `/klang/englisch/${name}.ogg`;
  if (!name) { name = (await eigeneTonListe())[wort]; adresse = name && `/api/englisch-ton?name=${encodeURIComponent(name)}`; }
  if (!name) return false;
  stoppeEnglisch();
  const a = new Audio(adresse);
  spieler = a;
  return new Promise((fertig) => {
    const ende = () => { if (spieler === a) spieler = null; fertig(true); };
    a.addEventListener("ended", ende, { once: true });
    a.addEventListener("error", () => { if (spieler === a) spieler = null; fertig(false); }, { once: true });
    a.play().catch(() => { if (spieler === a) spieler = null; fertig(false); });
  });
}
export function stoppeEnglisch() { if (spieler) { spieler.pause(); spieler = null; } }
