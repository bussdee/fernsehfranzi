/* 8.0.236: Keks-Wache - Tower Defense für Kinder. Krabbler (Ameisen, Käfer, Grashüpfer, Schnecken, am Ende ein
   Waschbär) laufen den Weg entlang zu Franzis Keksdose. Am Wegrand stehen Helfer, die sie freundlich erschrecken -
   wer keinen Mut mehr hat, läuft davon (niemand wird verletzt). Kommt ein Krabbler an, nimmt er einen Keks mit.
   Drei Karten mit je 10 Wellen; geschaffte Karten bleiben gespeichert.
   Steuerung (Fernbedienung/Joypad): Pfeile bewegen den Rahmen, OK baut/verbessert, PAUSE/P hält an, STOP zurück.
   Canvas mit festem Takt (30/s), der Hintergrund wird einmal vorgezeichnet; höchstens ~30 Krabbler gleichzeitig (Pi 3).
   8.1 (A11): sechs Karten (Strand, Schneeland, Burg dazu), Maus als schneller Krabbler ab Karte 4, Glocke als Helfer mit
   Flächenwirkung (frei nach der Küche), Sterne je Karte (nach übrigen Keksen), Schnelllauf (⏩: RT/PageDown/F - in der
   Pause zwischen den Wellen startet er die nächste sofort), nach einer verlorenen Runde legt Franzi Bonbons dazu. */
import { el, protokoll, persoenlich } from "../gemeinsam.js";
import { kopf, ton, canvasScharf, menue, konfetti, hafter } from "./kern.js";
import { eigeneBilder } from "./eigene-bilder.js";      /* Finale Runde: eigene Bilder der Eltern (Ordner „keks“) */
import { gemalt, motiveDa, ZEICHEN, zeichen } from "./spielgrafik.js";
import { stand, aendern, rekord, banner, schweben, erfolg } from "./spielstand.js";

export const SPALTEN = 14, ZEILEN = 8, WELLEN = 10, KEKSE = 10, START_BONBONS = 40;
const DT = 1 / 30;
const SPEICHER = "ff-keks";
const SPIEL_STAND = "keks";
/* Weg je Karte als Eckpunkte (Spalte, Zeile); der erste liegt links außerhalb, der letzte ist die Keksdose. */
export const KARTEN = [
  { name: "Wiese", boden: "#8fd17a", weg: "#e6c98f", punkte: [[-1, 1], [4, 1], [4, 5], [9, 5], [9, 2], [13, 2]] },
  { name: "Küche", boden: "#f6e6cf", weg: "#a8703f", punkte: [[-1, 6], [2, 6], [2, 1], [6, 1], [6, 6], [10, 6], [10, 1], [13, 1]] },
  { name: "Garten bei Nacht", boden: "#4f7a5a", weg: "#b9a47a", punkte: [[-1, 3], [3, 3], [3, 0], [7, 0], [7, 7], [11, 7], [11, 4], [13, 4]] },
  /* 8.1 */
  { name: "Strand", boden: "#f1dc9c", weg: "#7ec4e6", punkte: [[-1, 4], [2, 4], [2, 1], [5, 1], [5, 6], [8, 6], [8, 2], [11, 2], [11, 6], [13, 6]] },
  { name: "Schneeland", boden: "#eef4fb", weg: "#a9bdd6", punkte: [[-1, 0], [1, 0], [1, 7], [4, 7], [4, 2], [7, 2], [7, 5], [10, 5], [10, 0], [13, 0]] },
  { name: "Franzis Burg", boden: "#9c978f", weg: "#d8c79c", punkte: [[-1, 7], [3, 7], [3, 4], [1, 4], [1, 1], [6, 1], [6, 5], [9, 5], [9, 2], [12, 2], [12, 6], [13, 6]] },
];
/* v9 P19: Farben und Streu-Deko je Karte (Rand des Wegs, Körnung hell/dunkel, Deko-Zeichen) */
const AUSSEHEN = [
  { rand: "#a87a3c", hell: "#a9e08e", dunkel: "#6fb85c", deko: "🌼🌿🍀🪨🌼🍄" },
  { rand: "#6e3f1c", hell: "#fff6e6", dunkel: "#e2c9a4", deko: "", fliesen: true },
  { rand: "#7a6a48", hell: "#5f8e6a", dunkel: "#3c6248", deko: "🍄🌿🪨🌿🍄✨" },
  { rand: "#4a94bc", hell: "#fbeab4", dunkel: "#d8bc74", deko: "🐚🌴🪨🐚🦀🐚" },
  { rand: "#7a90b0", hell: "#ffffff", dunkel: "#cfdcec", deko: "🌲⛄🌲❄🌲🪨" },
  { rand: "#8a7448", hell: "#b0aba2", dunkel: "#7e7a72", deko: "🚩🪨🔥🪨", fliesen: true },
];
/* Reihenfolge fest (keine Zufallszahlen): der Hintergrund sieht bei jedem Neuzeichnen gleich aus */
const streu = (n) => { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); };

/** Boden und Weg einer Karte zeichnen (einmal je Runde; auch für die Vorlagen der Eltern-Seite). */
export function grundMalen(w, nr, feld, breite, hoehe) {
  const k = KARTEN[nr], a = AUSSEHEN[nr], r = wegFelder(k.punkte);
  const v = w.createLinearGradient(0, 0, breite * 0.4, hoehe);
  v.addColorStop(0, a.hell); v.addColorStop(0.35, k.boden); v.addColorStop(1, a.dunkel);
  w.fillStyle = v; w.fillRect(0, 0, breite, hoehe);
  if (a.fliesen) {
    w.lineWidth = Math.max(1.5, feld * 0.035);
    for (let x = 0; x < SPALTEN; x++) for (let y = 0; y < ZEILEN; y++) {
      w.fillStyle = (x + y) % 2 ? "rgba(255,255,255,.2)" : "rgba(90,40,10,.07)"; w.fillRect(x * feld, y * feld, feld, feld);
      w.strokeStyle = "rgba(255,255,255,.4)"; w.beginPath(); w.moveTo(x * feld + 2, (y + 1) * feld - 3); w.lineTo(x * feld + 2, y * feld + 2); w.lineTo((x + 1) * feld - 3, y * feld + 2); w.stroke();
      w.strokeStyle = "rgba(74,24,8,.2)"; w.strokeRect(x * feld, y * feld, feld, feld);
    }
  } else {
    for (let i = 0; i < 420; i++) {                          /* Grasbüschel, Sandkörner, Schneehügel */
      const x = streu(i) * breite, y = streu(i + 500) * hoehe, g = feld * (0.03 + streu(i + 900) * 0.05);
      w.fillStyle = i % 3 ? a.dunkel : a.hell; w.globalAlpha = 0.55; w.beginPath(); w.ellipse(x, y, g * 1.6, g * 0.7, 0, 0, Math.PI * 2); w.fill();
    }
    w.globalAlpha = 1;
    w.fillStyle = "rgba(255,255,255,.07)";
    for (let x = 0; x < SPALTEN; x++) for (let y = 0; y < ZEILEN; y++) if ((x + y) % 2) w.fillRect(x * feld, y * feld, feld, feld);   /* Felder bleiben erkennbar */
  }
  /* Weg: Schatten, Kontur, Fläche, helle Kante - als ein runder Strich entlang der Eckpunkte */
  const linie = new Path2D();
  k.punkte.forEach(([x, y], i) => { const p = [(x + 0.5) * feld, (y + 0.5) * feld]; if (i) linie.lineTo(...p); else linie.moveTo(...p); });
  w.lineJoin = "round"; w.lineCap = "round";
  const zug = (farbe, b, dx = 0, dy = 0) => { w.save(); w.translate(dx * feld, dy * feld); w.strokeStyle = farbe; w.lineWidth = b * feld; w.stroke(linie); w.restore(); };
  zug("rgba(40,14,4,.22)", 1.0, 0.04, 0.09);
  zug("#4a1808", 0.98); zug(a.rand, 0.9); zug(k.weg, 0.8, -0.015, -0.02);
  w.save(); w.globalAlpha = 0.35; zug("#fffbe8", 0.1, -0.31, -0.31); w.restore();
  zug(k.weg, 0.62, 0.02, 0.02);
  for (const [i, [x, y]] of r.entries()) for (let n = 0; n < 5; n++) {   /* Kiesel, Krümel, Wellen */
    const s = i * 7 + n, px = (x + 0.2 + streu(s) * 0.6) * feld, py = (y + 0.2 + streu(s + 77) * 0.6) * feld, g = feld * (0.03 + streu(s + 33) * 0.04);
    w.fillStyle = n % 2 ? "rgba(255,255,255,.35)" : "rgba(74,24,8,.16)"; w.beginPath(); w.ellipse(px, py, g * 1.4, g, 0, 0, Math.PI * 2); w.fill();
  }
  const deko = [...a.deko];
  if (!deko.length) return;
  w.textAlign = "center"; w.textBaseline = "middle"; w.fillStyle = "#000";
  const belegt = new Set(r.map(([x, y]) => x + "," + y));
  let n = 0;
  for (let y = 0; y < ZEILEN; y++) for (let x = 0; x < SPALTEN; x++) {   /* Deko nur dünn gestreut und klein: Bauplätze bleiben frei lesbar */
    if (belegt.has(x + "," + y) || streu(x * 31 + y * 57 + nr) > 0.24) continue;
    w.font = `${Math.round(feld * 0.4)}px ${ZEICHEN}`;
    w.fillText(deko[n++ % deko.length], (x + 0.3 + streu(x + y * 9) * 0.4) * feld, (y + 0.32 + streu(x * 5 + y) * 0.36) * feld);
  }
}
export const KARTEN_ZEICHEN = ["🌼", "🍳", "🌙", "🏖️", "⛄", "🏰"];
/* Helfer: Preis, Reichweite (Felder), Pause zwischen zwei Würfen (s), Wirkung, Bremse (Anteil, Dauer) */
export const HELFER = {
  puster: { name: "Puster", zeichen: "💨", preis: 10, reichweite: 2.2, pause: 0.55, wirkung: 1, farbe: "#e8f4ff" },
  spritze: { name: "Wasserspritze", zeichen: "💧", preis: 15, reichweite: 2.0, pause: 1.0, wirkung: 0.6, bremse: [0.5, 2], farbe: "#5ab4ff" },
  stern: { name: "Sternwerfer", zeichen: "⭐", preis: 25, reichweite: 3.4, pause: 1.6, wirkung: 3.2, farbe: "#ffd23f" },
  /* 8.1: Glocke - erschreckt alle Krabbler in der Nähe auf einmal; frei, sobald die Küche geschafft ist */
  glocke: { name: "Glocke", zeichen: "🔔", preis: 30, reichweite: 1.9, pause: 1.8, wirkung: 1.4, flaeche: true, farbe: "#ffe08a", ab: 1 },
};
/* Krabbler: Mut (Lebenspunkte), Tempo (Felder/s), Bonbons fürs Verscheuchen, Kekse beim Ankommen */
export const KRABBLER = {
  ameise: { zeichen: "🐜", mut: 3, tempo: 1.0, bonbons: 2, kekse: 1 },
  kaefer: { zeichen: "🐞", mut: 8, tempo: 0.8, bonbons: 4, kekse: 1 },
  huepfer: { zeichen: "🦗", mut: 4, tempo: 1.8, bonbons: 3, kekse: 1 },
  schnecke: { zeichen: "🐌", mut: 18, tempo: 0.45, bonbons: 7, kekse: 1 },
  waschbaer: { zeichen: "🦝", mut: 70, tempo: 0.5, bonbons: 25, kekse: 3 },
  maus: { zeichen: "🐭", mut: 5, tempo: 2.1, bonbons: 4, kekse: 1 },          /* 8.1: ab Karte 4 */
};

/** Alle Felder des Wegs (ohne die außerhalb der Karte). */
export function wegFelder(punkte) {
  const felder = [];
  for (let i = 1; i < punkte.length; i++) {
    let [x, y] = punkte[i - 1];
    const [zx, zy] = punkte[i];
    while (x !== zx || y !== zy) {
      if (x >= 0 && y >= 0 && !felder.some(([a, b]) => a === x && b === y)) felder.push([x, y]);
      x += Math.sign(zx - x); y += Math.sign(zy - y);
    }
  }
  felder.push(punkte[punkte.length - 1]);
  return felder;
}
export const wegLaenge = (punkte) => punkte.slice(1).reduce((s, p, i) => s + Math.abs(p[0] - punkte[i][0]) + Math.abs(p[1] - punkte[i][1]), 0);
/** Ort (Spalte, Zeile als Kommazahl) nach d Feldern auf dem Weg. */
export function ortAuf(punkte, d) {
  for (let i = 1; i < punkte.length; i++) {
    const [ax, ay] = punkte[i - 1], [bx, by] = punkte[i];
    const l = Math.abs(bx - ax) + Math.abs(by - ay);
    if (d <= l) return [ax + Math.sign(bx - ax) * d, ay + Math.sign(by - ay) * d];
    d -= l;
  }
  return punkte[punkte.length - 1];
}

/** Welle n (1..10): Liste [art, Abstand in s]; mit jeder Welle mehr und mutigere Krabbler. */
export function welle(n, karte = 0) {
  const liste = [];
  const anzahl = 6 + n * 2;
  for (let i = 0; i < anzahl; i++) {
    let art = "ameise";
    if (n >= 2 && i % 4 === 3) art = "huepfer";
    if (n >= 3 && i % 5 === 4) art = "kaefer";
    if (n >= 5 && i % 7 === 6) art = "schnecke";
    if (karte >= 3 && n >= 3 && i % 6 === 2) art = "maus";
    liste.push([art, art === "huepfer" || art === "maus" ? 0.6 : 1.0]);
  }
  if (n === WELLEN) liste.push(["waschbaer", 2.0]);
  return liste;
}
/* 8.1: ab Karte 3 wächst der Mut langsamer - die Karten werden über Weg und Krabbler schwerer, nicht nur über Zahlen */
export const mutFaktor = (karte, n) => (1 + 0.22 * (n - 1)) * (1 + 0.3 * Math.min(karte, 2) + 0.2 * Math.max(0, karte - 2));

/** Werte eines Helfers auf Stufe 1..3. */
export function helferWerte(art, stufe = 1) {
  const h = HELFER[art];
  return { ...h, wirkung: h.wirkung * Math.pow(1.6, stufe - 1), reichweite: h.reichweite + 0.3 * (stufe - 1), stufe };
}
export const ausbauPreis = (art, stufe) => (stufe >= 3 ? null : HELFER[art].preis * stufe);
export const verkaufWert = (art, stufe) => Math.floor(HELFER[art].preis * (1 + (stufe - 1) * 1.5) * 0.6);

/** Neue Runde (ohne Zeichnen - auch für Tests). */
export function neueRunde(karteNr) {
  const k = KARTEN[karteNr];
  return { karte: karteNr, punkte: k.punkte, weg: wegFelder(k.punkte), laenge: wegLaenge(k.punkte), helfer: [], krabbler: [], wuerfe: [], wolken: [],
           kekse: KEKSE, bonbons: START_BONBONS, welle: 0, warteschlange: [], bis: 0, pause_bis_welle: 6, aus: null, verscheucht: 0 };
}
/* kleine Vorlage einmal zeichnen, danach nur noch kopieren (Pi 3) */
function kachelBild(kante, dichte, malen) {
  const c = document.createElement("canvas");
  c.width = c.height = Math.ceil(kante * dichte);
  const w = c.getContext("2d");
  w.scale(dichte, dichte); malen(w, kante);
  return c;
}
export const frei = (r, x, y) => x >= 0 && y >= 0 && x < SPALTEN && y < ZEILEN &&
  !r.weg.some(([a, b]) => a === x && b === y) && !r.helfer.some((h) => h.x === x && h.y === y);

export function bauen(r, art, x, y) {
  const p = HELFER[art]?.preis;
  if (!p || !frei(r, x, y) || r.bonbons < p) return false;
  r.bonbons -= p;
  r.helfer.push({ art, x, y, stufe: 1, warte: 0 });
  return true;
}
export function ausbauen(r, h) {
  const p = ausbauPreis(h.art, h.stufe);
  if (p === null || r.bonbons < p) return false;
  r.bonbons -= p; h.stufe++;
  return true;
}
export function verkaufen(r, h) {
  r.bonbons += verkaufWert(h.art, h.stufe);
  r.helfer = r.helfer.filter((x) => x !== h);
}

/** Ein Takt (dt s). Gibt Ereignisse zurück: ["weg", krabbler] / ["keks", krabbler] / ["welle", n] / ["sieg"] / ["verloren"]. */
export function schritt(r, dt = DT) {
  const ereignisse = [];
  if (r.aus) return ereignisse;
  if (!r.warteschlange.length && !r.krabbler.length) {
    if (r.welle >= WELLEN) { r.aus = "sieg"; ereignisse.push(["sieg"]); return ereignisse; }
    r.pause_bis_welle -= dt;
    if (r.pause_bis_welle <= 0) {
      r.welle++; r.warteschlange = welle(r.welle, r.karte); r.bis = 0; r.pause_bis_welle = 8;
      ereignisse.push(["welle", r.welle]);
    }
  }
  r.bis -= dt;
  if (r.warteschlange.length && r.bis <= 0) {
    const [art, abstand] = r.warteschlange.shift();
    const k = KRABBLER[art], f = mutFaktor(r.karte, r.welle);
    r.krabbler.push({ art, d: 0, mut: k.mut * f, voll: k.mut * f, langsam: 0 });
    r.bis = abstand;
  }
  for (const k of r.krabbler) {
    const tempo = KRABBLER[k.art].tempo * (k.langsam > 0 ? 0.5 : 1);
    k.langsam = Math.max(0, k.langsam - dt);
    k.d += tempo * dt;
    if (k.d >= r.laenge) { k.weg = "keks"; r.kekse = Math.max(0, r.kekse - KRABBLER[k.art].kekse); ereignisse.push(["keks", k]); }
  }
  for (const h of r.helfer) {
    const w = helferWerte(h.art, h.stufe);
    h.warte -= dt;
    if (h.warte > 0) continue;
    let ziel = null;
    for (const k of r.krabbler) {
      if (k.weg || k.mut <= 0) continue;
      const [kx, ky] = ortAuf(r.punkte, k.d);
      if (Math.hypot(kx - h.x, ky - h.y) <= w.reichweite && (!ziel || k.d > ziel.d)) ziel = k;
    }
    if (!ziel) continue;
    h.warte = w.pause;
    if (w.flaeche) {                                        /* 8.1: Glocke - alle in Reichweite auf einmal */
      for (const k of r.krabbler) {
        if (k.weg || k.mut <= 0) continue;
        const [kx, ky] = ortAuf(r.punkte, k.d);
        if (Math.hypot(kx - h.x, ky - h.y) <= w.reichweite) r.wuerfe.push({ x: kx, y: ky, ziel: k, art: h.art, wirkung: w.wirkung, t: 0.99 });
      }
      (r.ringe ||= []).push({ x: h.x, y: h.y, t: 1, weit: w.reichweite });
      continue;
    }
    r.wuerfe.push({ x: h.x, y: h.y, ziel, art: h.art, wirkung: w.wirkung, bremse: w.bremse, t: 0 });
  }
  for (const w of r.wuerfe) {
    w.t += dt * 6;                                          /* ~1/6 s Flugzeit */
    if (w.t < 1) continue;
    w.fertig = true;
    const k = w.ziel;
    if (k.weg) continue;
    k.mut -= w.wirkung;
    if (w.bremse) k.langsam = w.bremse[1];
    if (k.mut <= 0) {
      k.weg = "verscheucht"; r.bonbons += KRABBLER[k.art].bonbons; r.verscheucht++;
      const [x, y] = ortAuf(r.punkte, k.d);
      r.wolken.push({ x, y, t: 1 });
      ereignisse.push(["weg", k]);
    }
  }
  r.wuerfe = r.wuerfe.filter((w) => !w.fertig);
  r.krabbler = r.krabbler.filter((k) => !k.weg);
  r.wolken = r.wolken.filter((w) => (w.t -= dt * 1.5) > 0);
  if (r.ringe) r.ringe = r.ringe.filter((w) => (w.t -= dt * 2.5) > 0);
  if (r.kekse <= 0) { r.aus = "verloren"; ereignisse.push(["verloren"]); }
  return ereignisse;
}

/** 8.1: Sterne für eine geschaffte Karte (nach den übrigen Keksen) */
export const sterneFuer = (kekse) => (kekse >= KEKSE ? 3 : kekse >= 6 ? 2 : 1);
/** Ist ein Helfer schon frei? (ab = Nummer der Karte, die vorher geschafft sein muss) */
export const helferFrei = (art, fertig) => HELFER[art].ab === undefined || fertig.includes(HELFER[art].ab);
function geschafft() {
  try { return JSON.parse(localStorage.getItem(persoenlich(SPEICHER)) || "[]"); } catch (_) { return []; }
}

export default {
  symbol: "🍪",
  oeffne(box, api) {
    gemalt(box, "natur");
    const { inhalt, punkte, hilfe } = kopf(box, "Keks-Wache", "Pfeile: Platz · OK: Helfer bauen · ⏩ schneller · PAUSE/P · STOP zurück");
    const h = hafter();
    let modus = null, spiel = null, r = null, wahl = [5, 3], feldMenueFn = null, grundNeu = null;
    const eigen = eigeneBilder("keks", () => grundNeu?.());
    const KARTEN_NAME = ["wiese", "kueche", "nacht"], HELFER_BILD = { puster: "puster", spritze: "spritze", stern: "sternwerfer" };

    function auswahl() {
      spiel?.stopp(); spiel = null; r = null; feldMenueFn = null;
      const fertig = geschafft();
      const spalte = el("div", { style: "text-align:center" },
        el("p", { class: "punkte", text: "Die Krabbler wollen Franzis Kekse! Stell Helfer an den Weg – sie erschrecken die Krabbler, bis sie davonlaufen." }));
      inhalt.replaceChildren(spalte);
      const sterne = stand(SPIEL_STAND).rekorde;
      modus = menue(spalte, KARTEN.map((k, i) => ({
        text: `${KARTEN_ZEICHEN[i]} ${k.name}${fertig.includes(i) ? " " + "⭐".repeat(sterne["karte-" + i] || 1) : ""}${i > 0 && !fertig.includes(i - 1) ? " 🔒" : ""}`,
        aktion: () => (i > 0 && !fertig.includes(i - 1) ? (sag("Erst die Karte davor schaffen!"), banner(box, "Erst die Karte davor schaffen!", "gesperrt")) : starte(i)) })));
      modus.knoepfe[0]?.parentElement.classList.add("kp-karten");
      modus.knoepfe.forEach((kn, i) => { if (i > 0 && !fertig.includes(i - 1)) kn.classList.add("sp-zu"); });
      const alle = KARTEN.reduce((n, _, i) => n + (sterne["karte-" + i] || 0), 0);
      spalte.append(el("p", { class: "sp-leise", text: `⭐ ${alle} von ${KARTEN.length * 3} Sternen · Mehr Sterne, je mehr Kekse übrig bleiben.` }));
      punkte.textContent = "";
    }
    function sag(text) { hilfe.textContent = text; h.spaeter(() => { hilfe.textContent = "Pfeile: Platz · OK: Helfer bauen · ⏩ schneller · PAUSE/P · STOP zurück"; }, 2500); }

    function starte(nr) {
      modus = null;
      r = neueRunde(nr);
      wahl = [5, 3];
      const fertigListe = geschafft();
      const verloren_ = Math.min(2, stand(SPIEL_STAND).zaehler["verloren-" + nr] || 0);   /* 8.1: Hilfe nach Niederlagen */
      if (verloren_) { r.bonbons += 15 * verloren_; h.spaeter(() => banner(box, `🍬 Franzi legt dir ${15 * verloren_} Bonbons dazu – du schaffst das!`, "info"), 300); }
      const feld = Math.floor(Math.min(innerWidth * 0.9 / SPALTEN, innerHeight * 0.6 / ZEILEN));   /* Platz fürs Bau-Menü darunter */
      const breite = feld * SPALTEN, hoehe = feld * ZEILEN;
      const canvas = el("canvas", { class: "spielfeld" });
      const menueOrt = el("div", { class: "kw-menue" });
      inhalt.replaceChildren(el("div", { class: "kw-wurzel" }, canvas, menueOrt));
      const g = canvasScharf(canvas, breite, hoehe);
      const karte = KARTEN[nr];
      /* Hintergrund einmal vorzeichnen */
      const grund = document.createElement("canvas");
      const dichte = canvas.width / breite;                  /* so scharf wie die Leinwand */
      grund.width = canvas.width; grund.height = canvas.height;
      grundNeu = () => {
        const w = grund.getContext("2d"), kn = KARTEN_NAME[nr];
        const boden = eigen.bild("boden-" + kn), weg = eigen.bild("weg-" + kn);
        const kachel = (bild, x, y, b = feld) => w.drawImage(bild, x, y, b, feld);
        w.setTransform(dichte, 0, 0, dichte, 0, 0);
        grundMalen(w, nr, feld, breite, hoehe);
        if (boden) for (let x = 0; x < SPALTEN; x++) for (let y = 0; y < ZEILEN; y++) kachel(boden, x * feld, y * feld);
        if (boden && !weg) { w.fillStyle = karte.weg; for (const [x, y] of r.weg) w.fillRect(x * feld, y * feld, feld, feld); }   /* eigener Boden: der Weg bleibt sichtbar */
        const [sx, sy] = karte.punkte[1];
        if (weg) { for (const [x, y] of r.weg) kachel(weg, x * feld, y * feld); for (let x = 0; x < sx; x++) kachel(weg, x * feld, sy * feld); }
        w.font = `${Math.round(feld * 0.8)}px ${ZEICHEN}`; w.textAlign = "center"; w.textBaseline = "middle";
        const [ex, ey] = karte.punkte[karte.punkte.length - 1];
        if (!eigen.male(w, "keksdose", (ex + 0.5) * feld, (ey + 0.5) * feld, feld * 0.9)) {
          w.font = `${Math.round(feld * 0.86)}px ${ZEICHEN}`; w.fillStyle = "#000"; w.fillText("🍪", (ex + 0.5) * feld, (ey + 0.5) * feld);
        }
      };
      grundNeu();
      motiveDa("🍪🌼🐚🪨🐜🍬").then(() => { if (r?.karte === nr) grundNeu?.(); });

      const sockel = kachelBild(feld, dichte, (w) => {        /* Holzsockel unter jedem Helfer (einmal gezeichnet) */
        const scheibe = (y, r_, farbe) => { w.fillStyle = farbe; w.beginPath(); w.ellipse(feld / 2, y * feld, r_ * feld, r_ * 0.94 * feld, 0, 0, Math.PI * 2); w.fill(); };
        scheibe(0.57, 0.46, "rgba(40,14,4,.3)"); scheibe(0.53, 0.45, "#4a1808"); scheibe(0.53, 0.41, "#a85f28"); scheibe(0.49, 0.41, "#4a1808");
        const v = w.createRadialGradient(feld * 0.38, feld * 0.34, 0, feld / 2, feld / 2, feld * 0.44);
        v.addColorStop(0, "#fff0c8"); v.addColorStop(0.6, "#efb56c"); v.addColorStop(1, "#cf8840"); scheibe(0.48, 0.375, v);
      });
      const tupfer = Object.fromEntries(Object.entries(HELFER).map(([art, x]) => [art, kachelBild(feld * 0.34, dichte, (w, b) => {
        const v = w.createRadialGradient(b * 0.36, b * 0.32, 0, b / 2, b / 2, b * 0.44);
        v.addColorStop(0, "#fff"); v.addColorStop(0.5, x.farbe); v.addColorStop(1, x.farbe);
        w.fillStyle = v; w.strokeStyle = "#4a1808"; w.lineWidth = b * 0.09; w.beginPath(); w.arc(b / 2, b / 2, b * 0.4, 0, Math.PI * 2); w.fill(); w.stroke();
      })]));
      let punkteText = "";
      const zeigePunkte = () => {                             /* nur schreiben, wenn sich etwas geändert hat (30-mal je Sekunde gefragt) */
        const neu = `🍪 ${r.kekse}  🍬 ${r.bonbons}  🌊 ${r.welle}/${WELLEN}`;
        if (neu !== punkteText) punkte.textContent = punkteText = neu;
      };
      zeigePunkte();

      function logik() {
        for (const [art, k] of schritt(r)) {
          if (art === "weg") { ton("punkt", { faktor: 1 + Math.random() * 0.3 }); if (k.art === "waschbaer") banner(box, "🦝 Der Waschbär läuft davon!", "info"); }
          else if (art === "keks") { ton("fehler"); sag(`${KRABBLER[k.art].zeichen} hat einen Keks stibitzt!`); }
          else if (art === "welle") { ton("ok"); sag(k === WELLEN ? "Letzte Welle – der Waschbär kommt! 🦝" : `Welle ${k} kommt!`); }
          else if (art === "sieg") ende(true);
          else if (art === "verloren") ende(false);
        }
        zeigePunkte();
      }
      function zeichne() {
        g.drawImage(grund, 0, 0, breite, hoehe);
        g.textAlign = "center"; g.textBaseline = "middle";
        const [wx, wy] = wahl, gewaehlt = r.helfer.find((x) => x.x === wx && x.y === wy);
        if (gewaehlt) {                                       /* Reichweite des gewählten Helfers */
          const w = helferWerte(gewaehlt.art, gewaehlt.stufe);
          g.fillStyle = "rgba(255,255,255,.18)"; g.beginPath(); g.arc((wx + 0.5) * feld, (wy + 0.5) * feld, w.reichweite * feld, 0, Math.PI * 2); g.fill();
        }
        for (const x of r.helfer) {
          g.drawImage(sockel, x.x * feld, x.y * feld, feld, feld);
          if (!eigen.male(g, HELFER_BILD[x.art], (x.x + 0.5) * feld, (x.y + 0.5) * feld, feld * 0.78)) zeichen(g, HELFER[x.art].zeichen, (x.x + 0.5) * feld, (x.y + 0.5) * feld, feld * 0.62);
          g.fillStyle = "#ffb000";                            /* Stufe als goldene Punkte unter dem Helfer */
          for (let i = 1; i < x.stufe; i++) { g.beginPath(); g.arc((x.x + 0.5 + (i - x.stufe / 2) * 0.2) * feld, (x.y + 0.9) * feld, feld * 0.07, 0, Math.PI * 2); g.fill(); }
        }
        for (const w of r.wuerfe) {
          const [kx, ky] = ortAuf(r.punkte, w.ziel.d);
          const x = w.x + (kx - w.x) * w.t, y = w.y + (ky - w.y) * w.t;
          if (!eigen.male(g, "wurf-" + { puster: "puster", spritze: "wasser", stern: "stern" }[w.art], (x + 0.5) * feld, (y + 0.5) * feld, feld * 0.3)) {
            const b = feld * 0.34; g.drawImage(tupfer[w.art], (x + 0.5) * feld - b / 2, (y + 0.5) * feld - b / 2, b, b);
          }
        }
        for (const k of r.krabbler) {
          const [x, y] = ortAuf(r.punkte, k.d);
          g.fillStyle = "#000"; g.globalAlpha = 1;
          if (!eigen.male(g, k.art, (x + 0.5) * feld, (y + 0.5) * feld, feld * (k.art === "waschbaer" ? 0.85 : 0.72))) zeichen(g, KRABBLER[k.art].zeichen, (x + 0.5) * feld, (y + 0.5) * feld, feld * 0.6);
          const anteil = Math.max(0, k.mut / k.voll);
          g.fillStyle = "#4a1808"; g.fillRect((x + 0.13) * feld, (y + 0.02) * feld, feld * 0.74, feld * 0.13);
          g.fillStyle = "#fff3dc"; g.fillRect((x + 0.16) * feld, (y + 0.05) * feld, feld * 0.68, feld * 0.07);
          g.fillStyle = k.langsam > 0 ? "#4aa4f0" : anteil > 0.35 ? "#5cc05a" : "#f0503a"; g.fillRect((x + 0.16) * feld, (y + 0.05) * feld, feld * 0.68 * anteil, feld * 0.07);
        }
        for (const w of r.wolken) {
          g.globalAlpha = w.t;
          const wx = (w.x + 0.5) * feld, wy = (w.y + 0.5 - (1 - w.t) * 0.6) * feld;
          if (!eigen.male(g, "wolke", wx, wy, feld * 0.6)) zeichen(g, "💨", wx, wy, feld * 0.5);
        }
        for (const ring of r.ringe || []) {                 /* 8.1: Glocke - Klangring */
          g.globalAlpha = ring.t * 0.8; g.strokeStyle = "#fff3b0"; g.lineWidth = Math.max(2, feld * 0.06);
          g.beginPath(); g.arc((ring.x + 0.5) * feld, (ring.y + 0.5) * feld, ring.weit * feld * (1.15 - ring.t * 0.6), 0, Math.PI * 2); g.stroke();
        }
        g.globalAlpha = 1;
        for (const [farbe, b] of [["#4a1808", 0.13], ["#ffd65c", 0.07]]) {
          g.strokeStyle = farbe; g.lineWidth = Math.max(2, feld * b);
          g.beginPath(); g.roundRect(wx * feld + 3, wy * feld + 3, feld - 6, feld - 6, feld * 0.16); g.stroke();
        }
        if (!r.krabbler.length && !r.warteschlange.length && r.welle < WELLEN && !r.aus) {
          g.fillStyle = "#fff3d6"; g.strokeStyle = "#4a1808"; g.lineWidth = 3;
          g.beginPath(); g.roundRect(breite * 0.29, hoehe * 0.035, breite * 0.42, feld * 0.7, feld * 0.35); g.fill(); g.stroke();
          g.fillStyle = "#4a1808"; g.font = `800 ${Math.round(feld * 0.32)}px "FF Text", system-ui`;
          g.fillText(`Welle ${r.welle + 1} in ${Math.ceil(r.pause_bis_welle)} s – Helfer aufstellen!`, breite / 2, hoehe * 0.04 + feld * 0.35);
        }
        if (spiel?.pausiert && !modus) {
          g.fillStyle = "rgba(40,14,4,.55)"; g.fillRect(0, 0, breite, hoehe);
          g.fillStyle = "#fff3d6"; g.font = `800 ${Math.round(feld * 0.7)}px "FF Text", system-ui`; g.fillText("Pause", breite / 2, hoehe / 2);
        }
      }

      function menueSchliessen() { modus = null; menueOrt.replaceChildren(); if (spiel) spiel.pausiert = false; }
      function feldMenue() {
        const [x, y] = wahl;
        const hier = r.helfer.find((a) => a.x === x && a.y === y);
        if (!hier && !frei(r, x, y)) { sag("Auf dem Weg kann man nichts bauen."); ton("fehler"); return; }
        spiel.pausiert = true;
        menueOrt.replaceChildren();
        const punkte_ = hier ? [
          ...(ausbauPreis(hier.art, hier.stufe) !== null ? [{ text: `⬆️ Stärker machen · ${ausbauPreis(hier.art, hier.stufe)} 🍬`,
            aktion: () => { if (ausbauen(r, hier)) { ton("sieg"); menueSchliessen(); } else { sag("Nicht genug Bonbons."); ton("fehler"); } } }] : []),
          { text: `💰 Abbauen · +${verkaufWert(hier.art, hier.stufe)} 🍬`, aktion: () => { verkaufen(r, hier); ton("ok"); menueSchliessen(); } },
          { text: "‹ Zurück", aktion: menueSchliessen }]
          : [...Object.entries(HELFER).map(([art, w]) => (helferFrei(art, fertigListe) ? { text: `${w.zeichen} ${w.name} · ${w.preis} 🍬`,
            aktion: () => { if (bauen(r, art, x, y)) { ton("ok"); menueSchliessen(); } else { sag("Nicht genug Bonbons – erst Krabbler verscheuchen!"); ton("fehler"); } } }
            : { text: `🔒 ${w.name}`, aktion: () => { sag(`Die ${w.name} gibt es, sobald die ${KARTEN[w.ab].name} geschafft ist.`); ton("fehler"); } })),
             { text: "‹ Zurück", aktion: menueSchliessen }];
        modus = menue(menueOrt, punkte_);
      }

      function ende(sieg) {
        api.sende("/api/erfolg", { art: "keks", wert: sieg ? nr + 1 : 0 }).catch(protokoll("/api/erfolg"));
        spiel.schritt = 1000 / 30;
        if (sieg) {
          const fertig = geschafft();
          if (!fertig.includes(nr)) localStorage.setItem(persoenlich(SPEICHER), JSON.stringify([...fertig, nr]));
          ton("sieg"); konfetti(box);
          const st_ = sterneFuer(r.kekse), alt = stand(SPIEL_STAND).rekorde["karte-" + nr];
          rekord(SPIEL_STAND, "karte-" + nr, st_);
          aendern(SPIEL_STAND, (x) => { x.zaehler["verloren-" + nr] = 0; });
          banner(box, `${"⭐".repeat(st_)}${alt !== undefined && st_ > alt ? " – neuer Rekord!" : ""}`);
          if (!fertig.includes(nr) && nr + 1 < KARTEN.length) banner(box, `🔓 Neue Karte: ${KARTEN_ZEICHEN[nr + 1]} ${KARTEN[nr + 1].name}!`, "frei");
          for (const [art, w] of Object.entries(HELFER)) if (w.ab === nr && !fertig.includes(nr)) banner(box, `🔓 Neuer Helfer: ${w.zeichen} ${w.name}!`, "frei");
        } else { ton("verloren"); aendern(SPIEL_STAND, (x) => { x.zaehler["verloren-" + nr] = (x.zaehler["verloren-" + nr] || 0) + 1; }); }
        h.spaeter(() => {
          spiel?.stopp(); spiel = null;
          const ende_ = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: sieg
            ? `Geschafft! Alle ${WELLEN} Wellen – ${r.kekse} ${r.kekse === 1 ? "Keks ist" : "Kekse sind"} noch da. ${"⭐".repeat(sterneFuer(r.kekse))}`
            : `Oh nein, alle Kekse weg! Du hast ${r.welle - 1} Wellen geschafft.` }));
          inhalt.replaceChildren(ende_);
          modus = menue(ende_, [{ text: "Nochmal", aktion: () => starte(nr) }, { text: "Andere Karte", aktion: auswahl }]);
        }, 1500);
      }

      feldMenueFn = feldMenue;
      spiel = h.takt(1000 / 30, logik, zeichne);
    }

    auswahl();
    return {
      taste(t) {
        if (modus) {
          if (r && spiel && (t === "Escape" || t === "Backspace")) { modus = null; inhalt.querySelector(".kw-menue")?.replaceChildren(); spiel.pausiert = false; return true; }
          return modus.taste(t);
        }
        if (!spiel || !r) return false;
        if (t === "p" || t === "P") { if (!r.aus) spiel.pausiert = !spiel.pausiert; return true; }
        if (t === "PageDown" || t === "f" || t === "F" || t === "MediaFastForward") {     /* 8.1: Schnelllauf */
          if (r.aus) return true;
          if (!r.krabbler.length && !r.warteschlange.length && r.pause_bis_welle > 0.5) { r.pause_bis_welle = 0.1; sag("Los geht's – die nächste Welle!"); return true; }
          spiel.schritt = spiel.schritt < 30 ? 1000 / 30 : 1000 / 60;
          sag(spiel.schritt < 30 ? "⏩ Schnell!" : "▶ Normal");
          return true;
        }
        if (t === "PageUp" || t === "MediaRewind") { spiel.schritt = 1000 / 30; sag("▶ Normal"); return true; }
        if (spiel.pausiert) { if (t === "Enter" || t === " ") spiel.pausiert = false; return true; }
        const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[t];
        if (d) {
          wahl = [Math.max(0, Math.min(SPALTEN - 1, wahl[0] + d[0])), Math.max(0, Math.min(ZEILEN - 1, wahl[1] + d[1]))];
          return true;
        }
        if (t === "Enter" || t === " ") { if (!r.aus) feldMenueFn?.(); return true; }
        return false;
      },
      schliesse() { h.alles(); spiel = null; },
    };
  },
};
