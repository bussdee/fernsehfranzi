/* FernsehFranzi 9.3 - Takt-Abgleich im Bass-Abenteuer: Wie viel später kommt der Ton an?
 *
 * Funk-Kopfhörer spielen alles 0,1 bis 0,35 Sekunden später, als der Browser weiß. Wer nach Gehör spielt, spielt dann „zu spät“, und die Noten
 * am Fernseher laufen der Musik voraus. Einmal gemessen, rechnen Noten-Bahn und Wertung das ein. Der Wert gilt je Tonausgabe (Kopfhörer,
 * Fernseher, Klinke) und bleibt auf dem Gerät. Gemessen wird nur nach Gehör, ohne Bild: Sonst würde sich der Wert selbst verschieben.
 *   tonZiel(api)            "kopfhoerer" | "hdmi" | "klinke" | …
 *   versatz(ziel)           ms oder null (noch nicht gemessen) · versatzMerken(ziel, ms) */
const SCHLUESSEL = "ff-bass-versatz";
const lies = () => { try { return JSON.parse(localStorage.getItem(SCHLUESSEL) || "{}") || {}; } catch (_) { return {}; } };

export async function tonZiel(api) {
  try { return (await api.hole("/api/status")).ton || "hdmi"; } catch (_) { return "hdmi"; }
}
export function versatz(ziel) { const w = lies()[ziel]; return Number.isFinite(w) ? w : null; }
export function versatzMerken(ziel, ms) { try { localStorage.setItem(SCHLUESSEL, JSON.stringify({ ...lies(), [ziel]: ms })); } catch (_) { /* voll: gilt dann nur bis zum Neustart */ } }
export const AUSGABE = { kopfhoerer: "Dein Kopfhörer", klinke: "Dein Kopfhörer am Kabel", hdmi: "Der Fernseher" };
