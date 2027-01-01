/* FernsehFranzi 9.2 - Der Zauberstift: die Welt ohne Bild und Ton (Regeln, Rätsel, Bewegung). Läuft auch in Node, damit die Tests
 * jedes Rätsel mit seiner Musterlösung durchspielen.
 *
 * Feld 1600 × 900. Franzi rollt von allein nach rechts, fällt, klettert Rampen bis etwa 55° hoch und dreht an Wänden um.
 * Gemalte Linien: holz = Brücke oder Rampe, gummi = federt sie hoch, seil = sie saust am Seil entlang, vom Anfang bis zum Ende.
 * Ein Rätsel: name, start [x, y], ziel [x, y], block [[x, y, b, h] …], stachel, nebel (dort hält keine Tinte), wind [x, y, b, h, kraftX, kraftY],
 * portal [[x, y, x2, y2] …] (hinein und beim anderen heraus), kanone [[x, y, vx, vy] …] (schießt sie weg),
 * schalter [x, y] und tor [[x, y, b, h] …] (der Schalter öffnet alle Tore), eis [[x, y, b] …] (Eis auf einem Block: dort rollt sie schneller und fliegt weiter),
 * sterne, schluessel (nötig fürs Ziel), tinte (Bildpunkte), stifte, loesung [[stift, [x, y], …] …], satz (Tipp von Franzi). */
import { NEUE, NEUE10 } from "./zauberstift-tage.js";
export const B = 1600, H = 900, R = 38, TEMPO = 210, DT = 1 / 60;
const RUTSCH = 3.3, FEDER = 1230, SEIL_TEMPO = 460, HALB = 7, ZEIT_MAX = 45;

export const WELTEN = [
  { id: "wiese", name: "Blumenwiese", bild: "natur-sommer", schwer: 1800, boden: ["#8a5a34", "#6fbf4a"] },
  { id: "strand", name: "Muschelstrand", bild: "meer", schwer: 1800, boden: ["#d9a860", "#f6dc9a"] },
  { id: "hoehle", name: "Kristallhöhle", bild: "hoehle", schwer: 1800, boden: ["#4a3c78", "#8f7ad0"] },
  { id: "mond", name: "Mondreise", bild: "weltall", schwer: 780, luft: 330, boden: ["#8b90ad", "#d8dcec"] },
  { id: "schloss", name: "Wolkenschloss", bild: "natur-fruehling", schwer: 1800, boden: ["#a9bdea", "#ffffff"] },
  { id: "zirkus", name: "Zirkus Franzini", bild: "buehne", schwer: 1800, boden: ["#a8323a", "#ffd046"] },
  /* 10.0 */
  { id: "dschungel", name: "Dschungel", bild: "natur-dschungel", schwer: 1800, boden: ["#7a4a2a", "#58b04c"] },
  { id: "eis", name: "Eisberge", bild: "natur-winter", schwer: 1800, boden: ["#6a90c8", "#f4faff"] },
];
export const HELL = [0, 1, 4, 6, 7];              /* Welten mit hellem Hintergrund */

export const RAETSEL = [
  /* ---- Blumenwiese: Holz */
  { welt: 0, name: "Die erste Brücke", start: [160, 602], ziel: [1420, 602], block: [[0, 640, 560, 260], [900, 640, 700, 260]], sterne: [[300, 590], [730, 560], [1100, 590]], tinte: 520, stifte: ["holz"],
    satz: "Mal eine Linie über das Loch, dann drück Los!", loesung: [["holz", [530, 641], [930, 641]]] },
  { welt: 0, name: "Rauf auf den Hügel", start: [160, 682], ziel: [1420, 482], block: [[0, 720, 1600, 180], [860, 520, 740, 380]], sterne: [[420, 670], [760, 520], [1150, 470]], tinte: 540, stifte: ["holz"],
    satz: "Eine schräge Linie ist eine Rampe.", loesung: [["holz", [520, 722], [880, 519]]] },
  { welt: 0, name: "Zwei Lücken", start: [140, 562], ziel: [1450, 462], block: [[0, 600, 420, 300], [700, 560, 220, 340], [1240, 500, 360, 400]], sterne: [[560, 520], [810, 500], [1080, 460]], tinte: 900, stifte: ["holz"],
    satz: "Die Tinte reicht für zwei kurze Brücken.", loesung: [["holz", [400, 601], [720, 559]], ["holz", [900, 561], [1260, 499]]] },
  { welt: 0, name: "Piks!", start: [140, 322], ziel: [1450, 722], block: [[0, 360, 380, 540], [380, 760, 1220, 140]], stachel: [[420, 730, 480, 30]], sterne: [[560, 440], [800, 600], [1200, 710]], tinte: 940, stifte: ["holz"],
    satz: "Unten piekst es. Bau eine Rutsche darüber.", loesung: [["holz", [360, 361], [960, 757]]] },
  { welt: 0, name: "Der Schlüssel in der Luft", start: [140, 682], ziel: [1450, 682], block: [[0, 720, 1600, 180]], schluessel: [800, 450], sterne: [[560, 630], [1000, 590], [1250, 670]], tinte: 1000, stifte: ["holz"],
    satz: "Erst den Schlüssel holen, dann ist die Tür offen.", loesung: [["holz", [470, 722], [800, 520], [1130, 722]]] },
  { welt: 0, name: "Umdrehen, bitte", start: [560, 362], ziel: [180, 722], block: [[420, 400, 560, 60], [0, 760, 1600, 140], [1180, 300, 60, 460]], stachel: [[380, 730, 420, 30]], sterne: [[900, 350], [1090, 600], [300, 700]], tinte: 740, stifte: ["holz"],
    satz: "An einer Wand dreht Franzi um.", loesung: [["holz", [860, 757], [590, 640], [340, 757]]] },
  /* ---- Muschelstrand: Gummi */
  { welt: 1, name: "Boing!", start: [140, 722], ziel: [1420, 402], block: [[0, 760, 1600, 140], [840, 440, 760, 460]], sterne: [[400, 710], [765, 330], [1100, 390]], tinte: 260, stifte: ["gummi"],
    satz: "Auf Gummi springt Franzi ganz hoch.", loesung: [["gummi", [680, 750], [780, 750]]] },
  { welt: 1, name: "Sprung übers Meer", start: [140, 562], ziel: [1420, 562], block: [[0, 600, 520, 300], [1000, 600, 600, 300]], sterne: [[560, 170], [690, 380], [1150, 550]], tinte: 540, stifte: ["holz", "gummi"],
    satz: "Holz trägt, Gummi federt. Was brauchst du zuerst?", loesung: [["gummi", [430, 592], [515, 592]], ["holz", [680, 610], [1010, 598]]] },
  { welt: 1, name: "Muscheltreppe", start: [120, 762], ziel: [1470, 242], block: [[0, 800, 1600, 100], [560, 560, 380, 340], [1040, 280, 560, 620]], sterne: [[427, 370], [700, 510], [965, 130]], tinte: 420, stifte: ["gummi"],
    satz: "Zweimal hopsen!", loesung: [["gummi", [330, 790], [470, 790]], ["gummi", [865, 552], [935, 552]]] },
  { welt: 1, name: "Schlüssel über dem Wasser", start: [140, 602], ziel: [1450, 602], block: [[0, 640, 480, 260], [1120, 640, 480, 260]], schluessel: [465, 190], sterne: [[240, 590], [800, 560], [1300, 590]], tinte: 1040, stifte: ["holz", "gummi"],
    satz: "Der Schlüssel hängt hoch. Hops ihm entgegen!", loesung: [["gummi", [340, 632], [470, 632]], ["holz", [470, 640], [1140, 638]]] },
  { welt: 1, name: "Seeigel-Alarm", start: [130, 382], ziel: [1470, 502], block: [[0, 420, 300, 480], [300, 800, 900, 100], [1100, 540, 500, 360]], stachel: [[320, 770, 240, 30], [960, 770, 130, 30]], sterne: [[420, 480], [740, 750], [915, 370]], tinte: 760, stifte: ["holz", "gummi"],
    satz: "Zwischen den Seeigeln ist gerade genug Platz.", loesung: [["holz", [280, 421], [620, 797]], ["gummi", [922, 790], [958, 790]]] },
  /* ---- Kristallhöhle: Seil */
  { welt: 2, name: "Seilbahn", start: [140, 322], ziel: [1430, 722], block: [[0, 360, 400, 540], [1000, 760, 600, 140]], sterne: [[600, 420], [860, 560], [1200, 710]], tinte: 1020, stifte: ["seil"],
    satz: "Das Seil beginnt dort, wo du anfängst zu malen.", loesung: [["seil", [380, 320], [1080, 690]]] },
  { welt: 2, name: "Aufzug aus Seil", start: [140, 762], ziel: [1430, 242], block: [[0, 800, 1600, 100], [900, 280, 700, 620]], sterne: [[500, 750], [640, 420], [1100, 230]], tinte: 940, stifte: ["seil"],
    satz: "Am Seil geht es auch bergauf.", loesung: [["seil", [560, 760], [640, 420], [960, 225]]] },
  { welt: 2, name: "Um die Ecke", start: [140, 282], ziel: [200, 742], block: [[0, 320, 1000, 80], [0, 780, 1600, 120], [1500, 0, 100, 780]], stachel: [[420, 750, 800, 30]], sterne: [[800, 270], [1200, 520], [380, 610]], tinte: 1650, stifte: ["seil"],
    satz: "Ein Seil darf auch Kurven haben.", loesung: [["seil", [1040, 270], [1200, 520], [900, 640], [340, 620], [300, 700]]] },
  { welt: 2, name: "Nebelloch", start: [140, 502], ziel: [1450, 502], block: [[0, 540, 420, 360], [1180, 540, 420, 360]], nebel: [[560, 380, 480, 520]], sterne: [[440, 300], [800, 220], [1160, 300]], tinte: 1420, stifte: ["holz", "seil"],
    satz: "Im Nebel verschwindet die Tinte. Oben ist es klar.", loesung: [["seil", [400, 500], [470, 300], [800, 230], [1140, 300], [1240, 480]]] },
  { welt: 2, name: "Drei Tricks", start: [130, 762], ziel: [1480, 762], block: [[0, 800, 460, 100], [600, 480, 220, 420], [1180, 800, 420, 100]], schluessel: [744, 60], sterne: [[520, 400], [980, 440], [1250, 750]], tinte: 1000, stifte: ["holz", "gummi", "seil"],
    satz: "Hopsen, sausen, rollen: Alles zusammen!", loesung: [["gummi", [435, 790], [458, 790]], ["gummi", [605, 474], [670, 474]], ["seil", [890, 400], [1000, 440], [1230, 720]]] },
  /* ---- Mondreise: wenig Schwerkraft, Wind */
  { welt: 3, name: "Federleicht", start: [140, 702], ziel: [1440, 422], block: [[0, 740, 520, 160], [980, 460, 620, 440]], sterne: [[600, 300], [850, 240], [1200, 410]], tinte: 220, stifte: ["gummi"],
    satz: "Auf dem Mond springt Franzi viel weiter.", loesung: [["gummi", [460, 732], [518, 732]]] },
  { welt: 3, name: "Sternenwind", start: [140, 702], ziel: [1440, 202], block: [[0, 740, 700, 160], [1240, 240, 360, 660]], wind: [[700, 120, 240, 780, 0, -1450]], stachel: [[1200, 300, 40, 600]], sterne: [[600, 690], [800, 640], [1090, 235]], tinte: 860, stifte: ["holz"],
    satz: "Der Sternenwind pustet nach oben. Fang Franzi auf!", loesung: [["holz", [820, 700], [1100, 330], [1255, 238]]] },
  { welt: 3, name: "Kraterhüpfer", start: [120, 522], ziel: [1480, 522], block: [[0, 560, 260, 340], [850, 700, 190, 200], [1360, 560, 240, 340]], stachel: [[260, 860, 1100, 40]], sterne: [[420, 60], [855, 500], [1210, 155]], tinte: 520, stifte: ["gummi"],
    satz: "Von Krater zu Krater, immer weiter!", loesung: [["gummi", [200, 552], [258, 552]], ["gummi", [860, 692], [1030, 692]]] },
  { welt: 3, name: "Das große Finale", start: [120, 302], ziel: [200, 762], block: [[0, 340, 420, 60], [0, 800, 420, 100], [760, 560, 200, 340], [1420, 0, 60, 900]], nebel: [[440, 420, 280, 480]], schluessel: [1300, 300], sterne: [[620, 300], [1180, 460], [365, 540]], tinte: 2880, stifte: ["holz", "gummi", "seil"],
    satz: "Erst der Schlüssel, dann der lange Weg zurück.", loesung: [["seil", [440, 290], [620, 300], [1300, 300], [1180, 460], [780, 330], [420, 330], [430, 400], [340, 600], [300, 700]]] },
  ...NEUE,                /* 9.3: Wolkenschloss (Portale) und Zirkus (Kanonen) */
  ...NEUE10,              /* 10.0: Dschungel (Schalter und Tor) und Eisberge (rutschiges Eis) */
];

/* ------------------------------------------------------------------ Tinte */
export const laenge = (p) => { let l = 0; for (let i = 1; i < p.length; i++) l += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); return l; };
export const inFeld = (f, x, y, rand = 0) => x > f[0] - rand && x < f[0] + f[2] + rand && y > f[1] - rand && y < f[1] + f[3] + rand;
export const inNebel = (r, x, y) => (r.nebel || []).some((f) => inFeld(f, x, y));
export const verbraucht = (striche) => striche.reduce((s, x) => s + laenge(x.p), 0);

/* ------------------------------------------------------------------ Bewegung */
const kanten = ([x, y, b, h]) => [[x, y, x + b, y], [x + b, y, x + b, y + h], [x + b, y + h, x, y + h], [x, y + h, x, y]];

/** Neue Fahrt. striche: [{stift, p: [[x, y] …]}]. Rückgabe mit schritt() (1/60 s), Feldern x, y, vx, vy, dreh, ende ("" | "ziel" | "weg"), ereignis (Liste seit dem letzten Lesen) */
export function fahrt(raetsel, striche) {
  const welt = WELTEN[raetsel.welt], f = { x: raetsel.start[0], y: raetsel.start[1], vx: 0, vy: 0, richtung: 1, dreh: 0, boden: false, zeit: 0, ende: "", grund: "", sterne: new Set(), schluessel: !raetsel.schluessel, seil: null, offen: !raetsel.schalter, schwung: 1, ereignis: [] };
  const fest = [...raetsel.block.flatMap(kanten).map((k) => ({ k, dick: 0, stift: "" })), { k: [0, -400, 0, H], dick: 0, stift: "" }, { k: [B, -400, B, H], dick: 0, stift: "" }];
  for (const t of raetsel.tor || []) for (const k of kanten(t)) fest.push({ k, dick: 0, stift: "", tor: true });
  const aufEis = (x, y) => (raetsel.eis || []).some((e) => x > e[0] - 8 && x < e[0] + e[2] + 8 && Math.abs(y - e[1]) < 30);
  for (const s of striche) if (s.stift !== "seil") for (let i = 1; i < s.p.length; i++) fest.push({ k: [...s.p[i - 1], ...s.p[i]], dick: HALB, stift: s.stift });
  const seile = striche.filter((s) => s.stift === "seil" && s.p.length > 1);
  let wandRuhe = 0, federRuhe = 0, tricks = 0, glatt = false;
  const nah = (px, py, [x1, y1, x2, y2]) => { const dx = x2 - x1, dy = y2 - y1, l = dx * dx + dy * dy, t = l ? Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / l)) : 0; return [x1 + dx * t, y1 + dy * t]; };

  function amSeil() {
    const s = f.seil;
    s.weg += SEIL_TEMPO * DT;
    let rest = s.weg;
    for (let i = 1; i < s.p.length; i++) {
      const [ax, ay] = s.p[i - 1], [bx, by] = s.p[i], l = Math.hypot(bx - ax, by - ay);
      if (rest <= l) { const t = l ? rest / l : 1, nx = ax + (bx - ax) * t, ny = ay + (by - ay) * t; f.vx = (nx - f.x) / DT; f.vy = (ny - f.y) / DT; f.x = nx; f.y = ny; if (Math.abs(bx - ax) > 5) f.richtung = Math.sign(bx - ax); return; }
      rest -= l;
    }
    f.seil = null; f.vx = f.richtung * TEMPO; f.vy = Math.min(200, Math.max(-200, f.vy)); f.ereignis.push("absprung");
  }
  function frei() {
    f.vy += welt.schwer * DT;
    for (const w of raetsel.wind || []) if (inFeld(w, f.x, f.y)) { f.vx += w[4] * DT; f.vy += w[5] * DT; }
    f.vy = Math.max(-1500, Math.min(1500, f.vy));
    if (f.flug > 0) f.flug--; else if (!f.boden) f.vx += (f.richtung * (welt.luft || TEMPO) - f.vx) * 0.04;
    if (glatt) f.schwung = Math.min(RUTSCH, f.schwung + 0.07); else if (f.boden) f.schwung = Math.max(1, f.schwung - 0.02);      /* Eis macht schnell, sonst wird sie wieder langsamer */
    glatt = false;
    if (f.boden && f.schwung <= 1.15) f.flug = 0;
    f.boden = false;
    const teile = Math.max(1, Math.ceil(Math.hypot(f.vx, f.vy) * DT / 12));
    for (let n = 0; n < teile; n++) {
      f.x += f.vx * DT / teile; f.y += f.vy * DT / teile;
      for (const s of fest) {
        if (s.tor && f.offen) continue;
        const [qx, qy] = nah(f.x, f.y, s.k), dx = f.x - qx, dy = f.y - qy, d = Math.hypot(dx, dy), r = R + s.dick;
        if (d >= r || d < 1e-6) continue;
        const nx = dx / d, ny = dy / d;
        f.x += nx * (r - d); f.y += ny * (r - d);
        const vn = f.vx * nx + f.vy * ny;
        if (s.stift === "gummi" && ny < -0.35 && federRuhe <= 0) { f.vx = f.richtung * Math.max(TEMPO, TEMPO + nx * f.richtung * FEDER * 0.55); f.vy = -FEDER * (welt.schwer < 1000 ? 0.72 : 1); federRuhe = 12; f.boden = false; f.ereignis.push("feder"); return; }
        if (ny < -0.56) {                                         /* begehbar: an der Fläche entlang */
          const tx = -ny * f.richtung, ty = nx * f.richtung;
          if (!f.boden && vn < -420) f.ereignis.push("plumps");
          if (aufEis(qx, qy)) glatt = true;
          f.vx = tx * TEMPO * f.schwung; f.vy = ty * TEMPO * f.schwung; f.boden = true; if (f.schwung > 1.15) f.flug = 60;
        } else {
          if (vn < 0) { f.vx -= vn * nx; f.vy -= vn * ny; }
          if (Math.abs(nx) > 0.8 && nx * f.richtung < 0 && wandRuhe <= 0) { f.richtung = -f.richtung; f.vx = f.richtung * TEMPO; wandRuhe = 10; f.ereignis.push("wand"); }
        }
      }
    }
  }
  f.schritt = () => {
    if (f.ende) return f;
    f.zeit += DT; wandRuhe--; federRuhe--;
    if (f.seil) amSeil(); else frei();
    f.dreh += f.vx * DT / R;
    if (!f.seil) for (const s of seile) if (!s.benutzt && Math.hypot(f.x - s.p[0][0], f.y - s.p[0][1]) < R + 26) { s.benutzt = true; f.seil = { p: s.p, weg: 0 }; f.ereignis.push("seil"); break; }
    if (tricks > 0) tricks--; else if (!f.seil) {                      /* Portale und Kanonen, danach kurz Ruhe */
      for (const [x, y, x2, y2] of raetsel.portal || []) {
        const hin = Math.hypot(f.x - x, f.y - y) < 46, her = Math.hypot(f.x - x2, f.y - y2) < 46;
        if (hin || her) { [f.x, f.y] = hin ? [x2, y2] : [x, y]; f.vx = f.richtung * TEMPO; f.vy = Math.min(0, f.vy); tricks = 50; f.ereignis.push("portal"); break; }
      }
      for (const [x, y, vx, vy] of raetsel.kanone || []) if (!tricks && Math.hypot(f.x - x, f.y - y) < 46) { f.x = x; f.y = y; f.vx = vx; f.vy = vy; f.flug = 60; f.richtung = Math.sign(vx) || f.richtung; tricks = 40; f.ereignis.push("kanone"); break; }
    }
    raetsel.sterne.forEach(([x, y], i) => { if (!f.sterne.has(i) && Math.hypot(f.x - x, f.y - y) < R + 34) { f.sterne.add(i); f.ereignis.push("stern"); } });
    if (!f.offen && Math.hypot(f.x - raetsel.schalter[0], f.y - raetsel.schalter[1]) < R + 40) { f.offen = true; f.ereignis.push("schalter"); }
    if (!f.schluessel && Math.hypot(f.x - raetsel.schluessel[0], f.y - raetsel.schluessel[1]) < R + 38) { f.schluessel = true; f.ereignis.push("schluessel"); }
    if (Math.hypot(f.x - raetsel.ziel[0], f.y - raetsel.ziel[1]) < 46 && f.schluessel) f.ende = "ziel";
    else if (f.y > H + 80) { f.ende = "weg"; f.grund = "gefallen"; } else if ((raetsel.stachel || []).some((s) => inFeld(s, f.x, f.y, R - 12))) { f.ende = "weg"; f.grund = "gepiekst"; } else if (f.zeit > ZEIT_MAX) { f.ende = "weg"; f.grund = "verlaufen"; }
    return f;
  };
  for (const s of seile) delete s.benutzt;
  return f;
}
export const alsStriche = (loesung) => loesung.map(([stift, ...p]) => ({ stift, p }));
/** Ein Rätsel ohne Bild durchspielen (Tests) */
export function probe(raetsel, striche) { const f = fahrt(raetsel, striche.map((s) => ({ ...s }))); while (!f.ende) f.schritt(); return f; }
/** 1 Stern fürs Ankommen, je einen für alle Sterne und für gesparte Tinte (ein Fünftel übrig) */
export const wertung = (raetsel, f, striche) => 1 + (f.sterne.size === raetsel.sterne.length ? 1 : 0) + (verbraucht(striche) <= raetsel.tinte * 0.8 ? 1 : 0);
