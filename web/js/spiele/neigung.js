/* FernsehFranzi 8.0.148 – Lenkwerte für Handyspiele mit Neige-Steuerung (Murmel-Labyrinth, RC-Wettrennen).
 *
 * lenkwerte() öffnet den Strom /api/raum/neigung/strom (der Server schickt alle Handy-Werte, sobald sich einer ändert) und
 * liefert wert(sid) = [x, y] je -1..1. Das Kind am Fernseher (sid „tv“) lenkt mit den Pfeiltasten: gedrückt = volle
 * Richtung, sanft angeglichen, losgelassen = zurück zur Mitte. takt(dt) einmal je Bild aufrufen, stopp() beim Schließen.
 */
import { hafter, beimLoslassen } from "./kern.js";

const PFEIL = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

/** 9.1.2: Rückmeldung an ein Handy (Vibration, Ton, Farbblitz). fuehl(sid, art) mit sid = Spieler oder „alle“, art = start, gut,
 *  schlecht, stoss, steh, lauf, sieg. Je Handy und Art höchstens alle 350 ms; das Kind am Fernseher („tv“) hat kein Handy. */
export function rueckmeldung(melde) {
  const zuletzt = new Map();
  return (sid, art) => {
    const s = `${sid}|${art}`, jetzt = performance.now();
    if (sid === "tv" || jetzt - (zuletzt.get(s) ?? -1e9) < 350) return;
    zuletzt.set(s, jetzt);
    melde({ art: "signal", sid, signal: art });
  };
}

export function lenkwerte() {
  const haft = hafter();
  const werte = new Map(), sanft = new Map();                 /* v10: Ziel vom Handy und weich nachgeführter Wert */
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
    wert(sid) { return sid === "tv" ? tv : (sanft.get(sid) || [0, 0]); },
    /** Pfeil gedrückt (vom Spiel weitergereicht) - true, wenn es eine Lenktaste war */
    taste(t) { if (!PFEIL[t]) return false; gedrueckt.add(t); return true; },
    takt(dt) {
      let zx = 0, zy = 0;
      for (const t of gedrueckt) { zx += PFEIL[t][0]; zy += PFEIL[t][1]; }
      const k = Math.min(1, dt * 7);
      tv[0] += (Math.max(-1, Math.min(1, zx)) - tv[0]) * k;
      tv[1] += (Math.max(-1, Math.min(1, zy)) - tv[1]) * k;
      const h = Math.min(1, dt * 22);                          /* überbrückt die Lücken zwischen zwei Funkpaketen, ohne spürbar nachzuhängen */
      for (const [sid, ziel] of werte) {
        const w = sanft.get(sid) || [0, 0];
        sanft.set(sid, [w[0] + (ziel[0] - w[0]) * h, w[1] + (ziel[1] - w[1]) * h]);
      }
      for (const sid of sanft.keys()) if (!werte.has(sid)) sanft.delete(sid);
    },
    stopp() { haft.alles(); werte.clear(); sanft.clear(); gedrueckt.clear(); },
  };
}
