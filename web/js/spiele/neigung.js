/* FernsehFranzi 8.0.148 – Lenkwerte für Handyspiele mit Neige-Steuerung (Murmel-Labyrinth, RC-Wettrennen).
 *
 * lenkwerte() öffnet den Strom /api/raum/neigung/strom (der Server schickt alle Handy-Werte, sobald sich einer ändert) und
 * liefert wert(sid) = [x, y] je -1..1. Das Kind am Fernseher (sid „tv“) lenkt mit den Pfeiltasten: gedrückt = volle
 * Richtung, sanft angeglichen, losgelassen = zurück zur Mitte. takt(dt) einmal je Bild aufrufen, stopp() beim Schließen.
 */
import { hafter, beimLoslassen } from "./kern.js";

const PFEIL = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

export function lenkwerte() {
  const haft = hafter();
  const werte = new Map();
  const gedrueckt = new Set();
  const tv = [0, 0];
  let quelle = null;
  try {
    quelle = new EventSource("/api/raum/neigung/strom");
    quelle.onmessage = (ev) => {
      let d;
      try { d = JSON.parse(ev.data); } catch (_) { return; }
      werte.clear();
      for (const [sid, w] of Object.entries(d)) if (Array.isArray(w)) werte.set(sid, [+w[0] || 0, +w[1] || 0]);
    };
    haft.weg(() => quelle.close());
  } catch (e) { console.warn("[neigung]", e); }
  haft.weg(beimLoslassen((t) => gedrueckt.delete(t)));      /* Joypad überall: Einzeldrücke des Joypads lassen nicht los */
  haft.an(window, "blur", () => gedrueckt.clear());

  return {
    wert(sid) { return sid === "tv" ? tv : (werte.get(sid) || [0, 0]); },
    /** Pfeil gedrückt (vom Spiel weitergereicht) - true, wenn es eine Lenktaste war */
    taste(t) { if (!PFEIL[t]) return false; gedrueckt.add(t); return true; },
    takt(dt) {
      let zx = 0, zy = 0;
      for (const t of gedrueckt) { zx += PFEIL[t][0]; zy += PFEIL[t][1]; }
      const k = Math.min(1, dt * 7);
      tv[0] += (Math.max(-1, Math.min(1, zx)) - tv[0]) * k;
      tv[1] += (Math.max(-1, Math.min(1, zy)) - tv[1]) * k;
    },
    stopp() { haft.alles(); werte.clear(); gedrueckt.clear(); },
  };
}
