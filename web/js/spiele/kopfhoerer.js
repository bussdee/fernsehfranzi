/* FernsehFranzi 8.0.313 - vor Mikro-Spielen mit Musik aus dem Fernseher (Karaoke mit Band, Bass-Bühne) nach Kopfhörern
 * fragen: Hört das Mikro die Musik aus den Lautsprechern, pfeift es (Rückkopplung) und Franzi hört das Kind nicht
 * richtig. Einmal bestätigt, fragt es 30 Minuten lang nicht wieder; mit Bluetooth-Kopfhörern gar nicht.
 * 8.0.314: Karaoke fragt nicht nur, es wartet: erst wenn der Ton über Kopfhörer oder Klinke läuft, startet das Lied. */
import { el } from "../gemeinsam.js";

const GILT_MS = 30 * 60 * 1000;
let bestaetigtUm = 0;

/** Muss gefragt werden? (nicht, wenn gerade bestätigt oder der Ton schon über Kopfhörer oder Klinke läuft) */
export async function kopfhoererFragen(api) {
  if (Date.now() - bestaetigtUm < GILT_MS) return false;
  try {
    const st = await api.hole("/api/status");
    if (st.ton === "kopfhoerer" || st.ton === "klinke") return false;
  } catch (_) { /* ohne Status lieber fragen */ }
  return true;
}

export function kopfhoererBestaetigt() { bestaetigtUm = Date.now(); }

/** 8.0.314: Karaoke nur mit Kopfhörern - läuft der Ton gerade über Bluetooth-Kopfhörer oder die Klinke? (HDMI = die
    Lautsprecher des Fernsehers; ob an der Klinke Kopfhörer oder eine Anlage hängt, kann der Pi nicht sehen.) */
export async function kopfhoererDa(api) {
  try {
    const st = await api.hole("/api/status");
    return st.ton === "kopfhoerer" || st.ton === "klinke";       /* verbunden reicht nicht - der Ton muss dort laufen */
  } catch (_) { return false; }
}

/** Die Bitte selbst (große Zeile mit Kopfhörer). ``tasten``: kleine Zeile darunter, z. B. „OK = Kopfhörer sind auf“. */
export function kopfhoererBitte(tasten) {
  return el("div", { class: "kh-bitte" },
    el("div", { class: "kh-symbol", text: "🎧" }),
    el("h3", { text: "Setz bitte Kopfhörer auf!" }),
    el("p", { text: "Sonst hört das Mikro die Musik aus dem Fernseher – dann pfeift es und Franzi hört dich nicht richtig." }),
    tasten ? el("p", { class: "leise", text: tasten }) : null);
}
