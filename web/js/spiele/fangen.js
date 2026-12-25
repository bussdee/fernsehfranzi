/* 8.0.222: Korb-Fangen - Geschicklichkeit. Der Korb fährt auf 7 Bahnen (← → je ein Schritt, gut mit der
   Fernbedienung), fängt, was herunterfällt. Drei Herzen; mit den Punkten wird es schneller.
   8.1: Es gibt keine eigene Kachel mehr - der Spielkern (korbRunde) ist Franzis Füttern: Franzi hält den Korb und fängt
   ihr Essen (franzi-pflege.js, eigene Bilder im Ordner „fuettern“). gefangen() ist die Fang-Regel. */
import { el, stufe as animStufe } from "../gemeinsam.js";
import { ton, canvasScharf } from "./kern.js";
import { schild } from "./spielgrafik.js";

export const BAHNEN = 7;
export const STUFEN = [{ name: "Gemütlich", tempo: 0.55, abstand: 1300 }, { name: "Normal", tempo: 0.8, abstand: 1000 }, { name: "Flott", tempo: 1.05, abstand: 800 }];
const SCHRITT = 1000 / 30;
export const REKORD = "ff-fangen-rekord";

/** Fängt der Korb in Bahn korb das Ding in Bahn bahn auf Höhe y (0 oben .. 1 unten)? */
export const gefangen = (bahn, y, korb) => bahn === korb && y >= 0.84 && y <= 0.97;

/** Eine Runde auf der Fläche ort. art = {
      naechstes(zufall, punkte) → Ding {art, zeichen, name, …},
      fang(ding, s) → { schaden?, leben?, punkte?, text?, farbe? }   was beim Fangen passiert (Ton macht der Kern),
      grund(w, breite, hoehe), figur(g, x, boden, bahn, s), ding(g, d, x, y, groesse), oben(g, s, breite, hoehe)?,
      groesse(): [breite, hoehe], stand(s), ende(s) }
   Rückgabe: { taste(t), stopp(), s } - der Takt hängt am hafter h. */
export function korbRunde(ort, stufe, art, h) {
  const [breite, hoehe] = art.groesse();
  const canvas = el("canvas", { class: "spielfeld" });
  ort.replaceChildren(canvas);
  const g = canvasScharf(canvas, breite, hoehe);
  const bahn = breite / BAHNEN, hoch = animStufe() === "hoch";
  const s = { korb: 3, korbX: 3, dinge: [], punkte: 0, leben: 3, bis: 600, zeit: 0, aus: false, blitz: [], wackeln: 0 };
  let spiel = null;
  art.stand(s);

  function logik() {
    if (s.aus) return;
    s.zeit += SCHRITT;
    s.bis -= SCHRITT;
    const tempo = stufe.tempo * (1 + Math.min(1.2, s.punkte / 60));       /* Bildschirmhöhen pro Sekunde */
    if (s.bis <= 0) {
      s.dinge.push({ bahn: Math.floor(Math.random() * BAHNEN), y: -0.08, ...art.naechstes(Math.random(), s.punkte) });
      s.bis = stufe.abstand / (1 + Math.min(1, s.punkte / 80)) * (0.7 + Math.random() * 0.6);
    }
    s.korbX += (s.korb - s.korbX) * 0.45;
    if (s.wackeln > 0) s.wackeln--;
    for (const d of s.dinge) {
      d.y += tempo * SCHRITT / 1000;
      if (d.weg || !gefangen(d.bahn, d.y, s.korb)) continue;
      d.weg = true;
      const f = art.fang(d, s) || {};
      s.blitz.push({ x: d.bahn, t: 12, schaden: Boolean(f.schaden), text: f.text, farbe: f.farbe });
      if (f.schaden) { s.leben--; s.wackeln = 10; ton("verloren"); }
      else if (f.leben) { s.leben = Math.min(3, s.leben + 1); ton("sieg"); }
      else if (f.punkte) { s.punkte += f.punkte; ton("punkt", { faktor: f.punkte > 1 ? 1.5 : 1 }); }
      else ton("fehler");
      art.stand(s);
    }
    s.dinge = s.dinge.filter((d) => !d.weg && d.y < 1.1);
    s.blitz = s.blitz.filter((b) => --b.t > 0);
    if (s.leben <= 0) { s.aus = true; art.ende(s); }
  }

  function zeichne() {
    g.drawImage(grund, 0, 0);
    g.textAlign = "center"; g.textBaseline = "middle";
    const wx = s.wackeln ? Math.sin(s.wackeln * 1.6) * bahn * 0.05 : 0;
    art.figur(g, (s.korbX + 0.5) * bahn + wx, hoehe * 0.97, bahn, s, "hinten");
    for (const d of s.dinge) {
      const wackeln = hoch && d.art === "biene" ? Math.sin(s.zeit / 90 + d.bahn) * bahn * 0.08 : 0;
      art.ding(g, d, (d.bahn + 0.5) * bahn + wackeln, d.y * hoehe, bahn * 0.62);
    }
    g.textAlign = "center"; g.textBaseline = "middle";
    art.figur(g, (s.korbX + 0.5) * bahn + wx, hoehe * 0.97, bahn, s, "vorn");
    for (const b of s.blitz) {
      g.globalAlpha = b.t / 12;
      const x = (b.x + 0.5) * bahn, y = hoehe * 0.78 - (12 - b.t) * 3;
      if (b.text) { g.font = `800 ${Math.round(bahn * 0.26)}px "FF Text", system-ui`; g.lineJoin = "round"; g.lineWidth = bahn * 0.07; g.strokeStyle = "#4a1808"; g.strokeText(b.text, x, y - bahn * 0.35);
        g.fillStyle = b.farbe || "#fff"; g.fillText(b.text, x, y - bahn * 0.35); }
      art.ding(g, { art: b.schaden ? "treffer" : "funkeln", zeichen: b.schaden ? "💥" : "✨", name: b.schaden ? "treffer" : "funkeln" }, x, y, bahn * 0.5);
    }
    g.globalAlpha = 1;
    art.oben?.(g, s, breite, hoehe);
    if (spiel?.pausiert && !s.aus) {
      g.fillStyle = "rgba(40,14,4,.5)"; g.fillRect(0, 0, breite, hoehe);
      schild(g, "Pause", breite / 2, hoehe / 2, bahn * 0.5);
    }
  }

  const grund = document.createElement("canvas");
  grund.width = breite; grund.height = hoehe;
  { const w = grund.getContext("2d");
    art.grund(w, breite, hoehe);
    bahnen(w); }
  art.neuerGrund = () => { const w = grund.getContext("2d"); art.grund(w, breite, hoehe); bahnen(w); };
  function bahnen(w) {                                       /* v9 P19: weiche Lichtstreifen statt harter Linien */
    for (let i = 1; i < BAHNEN; i += 2) {
      const v = w.createLinearGradient(0, 0, 0, hoehe);
      v.addColorStop(0, "rgba(255,240,200,.06)"); v.addColorStop(1, "rgba(255,240,200,.015)");
      w.fillStyle = v; w.fillRect(i * bahn, 0, bahn, hoehe);
    }
  }

  spiel = h.takt(SCHRITT, logik, zeichne);
  spiel.s = s;
  return {
    s,
    stopp: () => spiel?.stopp(),
    get pausiert() { return spiel?.pausiert; },
    taste(t) {
      if (t === "p" || t === "P" || t === " " || t === "Enter") { if (!s.aus) spiel.pausiert = !spiel.pausiert; return true; }   /* wie Snake */
      if (spiel.pausiert) return true;
      if (t === "ArrowLeft" || t === "ArrowRight") {
        const neu = s.korb + (t === "ArrowLeft" ? -1 : 1);
        if (neu >= 0 && neu < BAHNEN) s.korb = neu;
        return true;
      }
      return t === "ArrowUp" || t === "ArrowDown";
    },
  };
}
