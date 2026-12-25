/* FernsehFranzi 8.0.191 - Noten-Bahn: die kommenden Töne früh zeigen (für Rhythmus, Basslinien, später die Bass-Bühne).
 *
 *   notenBahn({ noten, sichtbar }) → { knoten, starte(jetztSchlag), markiere(i, stufe), stopp() }
 *     noten: [{ schlag (ab 0 = erste Note), saite: "E"|"A"|"D"|"G"|null (null = egal welche), bund, text }]
 *     Vier waagerechte Saiten-Bahnen (G oben, E unten - wie man auf den Bass schaut). Die Noten wandern von rechts
 *     auf die Trefferlinie links zu; `sichtbar` Schläge im Voraus (ab Werk 6) - genug Zeit, um zu greifen.
 *     jetztSchlag(): Funktion, die den aktuellen Schlag liefert (aus AudioContext.currentTime, nie aus Date.now).
 *   Ruhig gehalten: keine Glanz-/Funken-Effekte, nur eine Verschiebung je Bild (ein transform am Streifen) - Pi 3.
 */
import { el } from "../gemeinsam.js";

export const BAHN_SAITEN = ["G", "D", "A", "E"];         /* oben → unten */
const TREFFER_ANTEIL = 0.14;                              /* Trefferlinie bei 14 % der Breite */

export function notenBahn({ noten, sichtbar = 6 }) {
  const streifen = el("div", { class: "nb-streifen" });
  const bahnen = BAHN_SAITEN.map((s, i) => el("div", { class: "nb-bahn", style: `--i:${i}` }, el("span", { class: "nb-name", text: s })));
  const linie = el("div", { class: "nb-linie" });
  const knoten = el("div", { class: "nb-feld" }, ...bahnen, linie, streifen);
  const marken = noten.map((n) => {
    const reihe = n.saite ? BAHN_SAITEN.indexOf(n.saite) : -1;
    const k = el("div", { class: "nb-note" + (reihe < 0 ? " alle" : ""), style: reihe < 0 ? "" : `--i:${reihe}`,
      text: n.text ?? (n.bund ? String(n.bund) : n.saite || "") });
    streifen.append(k);
    return k;
  });
  let laeuft = false, rahmen = 0, breite = 0, letztesX = null;

  function lege() {
    breite = knoten.clientWidth || 1000;
    const proSchlag = breite * (1 - TREFFER_ANTEIL - 0.04) / sichtbar;
    noten.forEach((n, i) => { marken[i].style.left = `${Math.round(n.schlag * proSchlag)}px`; });
    return proSchlag;
  }
  return {
    knoten,
    starte(jetztSchlag) {
      laeuft = true;
      let proSchlag = lege();
      const bild = () => {
        if (!laeuft) return;
        if (knoten.clientWidth !== breite) proSchlag = lege();
        const x = Math.round(breite * TREFFER_ANTEIL - jetztSchlag() * proSchlag);
        if (x !== letztesX) { streifen.style.transform = `translateX(${x}px)`; letztesX = x; }
        rahmen = requestAnimationFrame(bild);
      };
      bild();
    },
    /** Rückmeldung je Note: "sehr-gut" | "gut" | "fast" | "ton" | "verpasst" … (nur eine Farbe, kein Effekt) */
    markiere(i, stufe) { if (marken[i]) marken[i].dataset.stufe = stufe; },
    stopp() { laeuft = false; cancelAnimationFrame(rahmen); },
  };
}

/** Rhythmus-/Linien-Mission → Noten für die Bahn (Pausen fallen weg; Index = Schlag im Muster). */
export function notenAusMuster(muster, toene, ziel, griff) {
  const aus = [];
  [...muster].forEach((z, i) => {
    if (z !== "x") return;
    const ton = toene ? toene[i] : ziel;
    const g = ton && ton !== "*" ? griff(ton, i) : null;                 /* 8.0.203: i = Schritt (eigener Griff) */
    aus.push({ schlag: i, index: i, saite: g ? g.saite : null, bund: g ? g.bund : 0,
               text: toene ? ton : g ? g.saite : "" });
  });
  return aus;
}
