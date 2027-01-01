/* FernsehFranzi 9 (P19): gezeichnete Spielgrafik für ein Spiel einschalten.
     import { gemalt, ZEICHEN } from "./spielgrafik.js";
     gemalt(box, "brett");                          // Aussehen der Kategorie: brett | natur | action | buehne | pflege
     g.font = `40px ${ZEICHEN}`; g.fillText("🍎", x, y);   // Canvas: dieselben Motive
   Die Motive stecken in der Farbschrift „FF Spiel“ (werkzeuge/spielgrafik.py). Bilder der Eltern (eigene-bilder.js) gehen vor. */
import { el } from "../gemeinsam.js";

export const ZEICHEN = '"FF Spiel", "FF Emoji", sans-serif';

if (typeof document !== "undefined" && document.head && !document.querySelector('link[href="/css/spielgrafik.css"]')) {
  document.head.append(el("link", { rel: "stylesheet", href: "/css/spielgrafik.css" }));
}

export function gemalt(box, art = "") {
  box.classList.add("gemalt");
  if (art) box.classList.add("gemalt-" + art);
}

/** Wartet, bis die Motive für diese Zeichen da sind - für alles, was nur einmal gezeichnet wird. */
export async function motiveDa(zeichen) {
  try {
    const css = document.querySelector('link[href="/css/spielgrafik.css"]');
    if (css && !css.sheet) await new Promise((ok) => { css.addEventListener("load", ok, { once: true }); css.addEventListener("error", ok, { once: true }); });
    await document.fonts.load('40px "FF Spiel"', zeichen);
  } catch (_) { /* dann mit der bisherigen Schrift */ }
}

/** Canvas: Text auf einem Papierschild mit Kontur (Pause, Ansagen), Mitte x/y. */
export function schild(g, text, x, y, groesse) {
  g.save();
  g.font = `800 ${Math.round(groesse)}px "FF Text", system-ui`; g.textAlign = "center"; g.textBaseline = "middle";
  const b = g.measureText(text).width + groesse * 1.4, h = groesse * 1.7;
  g.beginPath(); g.roundRect(x - b / 2, y - h / 2, b, h, h / 2);
  g.fillStyle = "#fff3d6"; g.fill(); g.strokeStyle = "#4a1808"; g.lineWidth = Math.max(3, groesse * 0.1); g.stroke();
  g.fillStyle = "#4a1808"; g.fillText(text, x, y + groesse * 0.06);
  g.restore();
}

/** Canvas: Anzeige-Balken (Papier, Kontur, Glanz) mit Zeichen und Wort. anteil 0..1 */
export function balken(g, x, y, breite, zeichen, wort, anteil, farbe) {
  const h = 30, b = Math.max(0, Math.min(1, anteil)) * (breite - 8);
  g.save();
  g.beginPath(); g.roundRect(x, y, breite, h, h / 2); g.fillStyle = "#4a1808"; g.fill();
  g.beginPath(); g.roundRect(x + 3, y + 3, breite - 6, h - 6, h / 2); g.fillStyle = "#fff3dc"; g.fill();
  if (b > 8) {
    g.beginPath(); g.roundRect(x + 4, y + 4, b, h - 8, (h - 8) / 2); g.fillStyle = farbe; g.fill();
    g.beginPath(); g.roundRect(x + 11, y + 7, Math.max(0, b - 16), 4, 2); g.fillStyle = "rgba(255,255,255,.55)"; g.fill();
  }
  g.textAlign = "left"; g.textBaseline = "middle"; g.fillStyle = "#4a1808";
  g.font = `800 17px "FF Text", system-ui`; g.fillText(wort, x + 42, y + h / 2 + 1);
  g.font = `38px ${ZEICHEN}`; g.fillText(zeichen, x - 9, y + h / 2);
  g.restore();
}

/** Bild einer gemalten Szene (web/bilder/spiele/gemalt/<name>.jpg) laden; fertig(bild), sobald es da ist. */
export function szene(name, fertig) {
  const b = new Image();
  b.onload = () => fertig?.(b);
  b.src = `/bilder/spiele/gemalt/${name}.jpg`;
  return b;
}

/** Canvas: helles Bild in einer Farbe, einmal auf b × h Bildpunkte vorgezeichnet (Kontur und Licht bleiben). */
export function gefaerbt(bild, farbe, b, h) {
  const c = document.createElement("canvas"); c.width = Math.max(1, Math.round(b)); c.height = Math.max(1, Math.round(h));
  const g = c.getContext("2d");
  g.imageSmoothingQuality = "high";
  g.drawImage(bild, 0, 0, c.width, c.height);
  if (farbe) {
    g.globalCompositeOperation = "multiply"; g.fillStyle = farbe; g.fillRect(0, 0, c.width, c.height);
    g.globalCompositeOperation = "destination-in"; g.drawImage(bild, 0, 0, c.width, c.height);
  }
  return c;
}

/* Motive als fertige Bilder: die Farbschrift je Bild neu zu rastern kostet am Pi 3 deutlich mehr als Kopieren */
const ZEICHEN_BILD = new Map();
/** Vorgezeichnete Motive wegräumen (Spielende): Der Grafikspeicher am Pi ist knapp, und der Browser räumt Leinwände von selbst erst spät weg. */
export function motiveFrei() { for (const c of ZEICHEN_BILD.values()) c.width = c.height = 0; ZEICHEN_BILD.clear(); }
/** Canvas: Motiv mit der Mitte auf x/y, px groß; einmal je Größe vorgezeichnet. */
export function zeichen(g, text, x, y, px) {
  const m = g.getTransform(), f = Math.hypot(m.a, m.b) || 1, s = `${text}|${Math.round(px * f)}`;
  let c = ZEICHEN_BILD.get(s);
  if (!c) {
    const p = Math.max(1, Math.round(px * f));
    c = document.createElement("canvas"); c.width = c.height = Math.ceil(p * 1.4);
    const w = c.getContext("2d");
    w.font = `${p}px ${ZEICHEN}`; w.textAlign = "center"; w.textBaseline = "middle"; w.fillStyle = "#000"; w.fillText(text, c.width / 2, c.height / 2);
    const css = document.querySelector('link[href="/css/spielgrafik.css"]');
    if (css?.sheet && document.fonts.check(`${p}px "FF Spiel"`, text)) {      /* erst merken, wenn die Motive wirklich geladen sind */
      if (ZEICHEN_BILD.size > 150) motiveFrei();
      ZEICHEN_BILD.set(s, c);
    }
  }
  const b = c.width / f;
  g.drawImage(c, x - b / 2, y - b / 2, b, b);
}

/** Canvas: fester Hintergrund, von dem je Bild nur die Stellen erneuert werden, an denen etwas stand.
    stelle(x, y, b, h) meldet jede bewegte Figur an (Einheiten der Leinwand); alles() erzwingt ein ganzes Bild. */
export function sparGrund(leinwand) {
  let alt = null, voll = true, stellen = [];
  leinwand.addEventListener("contextrestored", () => { voll = true; });
  return {
    alles() { voll = true; },
    stelle(x, y, b, h) { stellen.push([x, y, b, h]); },
    male(g, bild, x, y) {                                    /* bild: fertig in Bildpunkten; x/y: linke obere Ecke in Einheiten */
      const f = g.getTransform().a, X = Math.round(x * f), Y = Math.round(y * f), B = leinwand.width, H = leinwand.height;
      g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.imageSmoothingEnabled = false;
      if (voll || bild !== alt) { g.clearRect(0, 0, B, H); g.drawImage(bild, X, Y); }
      else for (const [sx, sy, sb, sh] of stellen) {         /* genau dieselben ganzen Bildpunkte löschen und nachmalen */
        const l = Math.max(0, Math.floor(sx * f) - 2), o = Math.max(0, Math.floor(sy * f) - 2);
        const r = Math.min(B, Math.ceil((sx + sb) * f) + 2), u = Math.min(H, Math.ceil((sy + sh) * f) + 2);
        if (r <= l || u <= o) continue;
        g.clearRect(l, o, r - l, u - o);
        const x0 = Math.max(l, X), y0 = Math.max(o, Y), x1 = Math.min(r, X + bild.width), y1 = Math.min(u, Y + bild.height);
        if (x1 > x0 && y1 > y0) g.drawImage(bild, x0 - X, y0 - Y, x1 - x0, y1 - y0, x0, y0, x1 - x0, y1 - y0);
      }
      g.restore();
      stellen = []; voll = false; alt = bild;
    },
  };
}
