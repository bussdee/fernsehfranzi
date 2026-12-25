/* Finale Runde (18.12.2026): eigene Spiel-Grafiken der Eltern (Eltern-Seite → Eigene Bilder → Bild-Plätze).
   Beim Öffnen fragt ein Spiel einmal, welche seiner Bild-Plätze ein eigenes Bild haben (/api/spielbilder?spiel=…), und lädt
   nur diese - ohne eigenes Bild zeichnet es wie bisher (Emoji, Canvas). So kostet es den Pi 3 nichts, solange keiner malt.
     const eigen = eigeneBilder("korb", () => neuZeichnen());   // bereit: einmal, wenn alle Bilder da sind (für DOM-Spiele)
     eigen.male(g, "apfel", x, y, groesse) || g.fillText("🍎", x, y);
     el("span", {}, eigen.knoten("apfel", "🍎")); */
import { el } from "../gemeinsam.js";

export function eigeneBilder(spiel, bereit = null) {
  const bilder = new Map();
  fetch(`/api/spielbilder?spiel=${encodeURIComponent(spiel)}`)
    .then((r) => (r.ok ? r.json() : {}))
    .then((d) => {
      const liste = Object.entries(d?.bilder || {});
      let offen = liste.length;
      for (const [name, url] of liste) {
        const b = new Image();
        b.decoding = "async";
        b.onload = b.onerror = () => { if (--offen === 0) bereit?.(); };
        b.src = url;
        bilder.set(name, b);
      }
    })
    .catch(() => {});                                  /* ohne Antwort bleibt alles wie bisher */
  const bild = (name) => { const b = bilder.get(name); return b && b.complete && b.naturalWidth ? b : null; };
  return {
    bild,
    hat: (name) => Boolean(bild(name)),
    /** Canvas: Bild in ein Quadrat der Kantenlänge groesse einpassen (Seitenverhältnis bleibt). Mitte x; y ist die Mitte oder
        mit unten=true die Unterkante. false, wenn es kein eigenes Bild gibt (dann zeichnet das Spiel wie bisher). */
    male(g, name, x, y, groesse, { unten = false } = {}) {
      const b = bild(name);
      if (!b) return false;
      const r = b.naturalWidth / b.naturalHeight, w = r >= 1 ? groesse : groesse * r, h = r >= 1 ? groesse / r : groesse;
      g.drawImage(b, x - w / 2, unten ? y - h : y - h / 2, w, h);
      return true;
    },
    /** DOM: eigenes Bild (so hoch wie die Schrift) oder das bisherige Zeichen. */
    knoten(name, zeichen) {
      const b = bild(name);
      return b ? el("img", { src: b.src, alt: "", style: "height:1.15em;width:auto;vertical-align:-0.2em;max-width:1.6em;object-fit:contain" })
               : document.createTextNode(zeichen);
    },
  };
}
