/* FernsehFranzi 9.2 - Modeatelier: Schnittmuster. Aus einem Stoff (512 × 512, kachelt nahtlos) wird ein Kleidungsstück auf Franzis Schablone (512 × 512),
 * mit Kontur, Licht von links oben, Falten und Naht wie bei der gezeichneten Kleidung. */
export const TINTE = "#4a1808";

const ring = (p) => {                                            /* Pulli: rund um Franzis Bildschirm, mit kurzen Ärmeln */
  p.moveTo(132, 146); p.bezierCurveTo(98, 146, 84, 170, 84, 204); p.lineTo(82, 262);
  p.bezierCurveTo(50, 262, 30, 288, 30, 322); p.quadraticCurveTo(58, 348, 86, 342); p.lineTo(86, 398);
  p.bezierCurveTo(86, 428, 100, 444, 128, 444); p.lineTo(384, 444); p.bezierCurveTo(412, 444, 426, 428, 426, 398); p.lineTo(426, 342);
  p.quadraticCurveTo(454, 348, 482, 322); p.bezierCurveTo(482, 288, 462, 262, 430, 262); p.lineTo(428, 204); p.bezierCurveTo(428, 170, 414, 146, 380, 146); p.closePath();
};
const schirm = (p) => { p.roundRect(131, 192, 250, 198, 40); };
const FORMEN = {
  shirt: { name: "Pulli", art: "shirt", flaeche: (p) => { ring(p); schirm(p); }, falten: "M92 270Q104 300 92 336M420 270Q408 300 420 336M140 410Q150 424 146 438M370 410Q360 424 366 438M250 410Q256 424 252 440",
           naht: "M98 418Q104 430 128 431H384Q408 430 414 418M44 320Q62 332 80 330M468 320Q450 332 432 330" },
  bommel: { name: "Bommelmütze", art: "hut", flaeche: (p) => { p.moveTo(112, 176); p.bezierCurveTo(118, 88, 186, 60, 256, 60); p.bezierCurveTo(326, 60, 394, 88, 400, 176); p.closePath(); },
            falten: "M176 92Q160 126 160 160M256 66V160M336 92Q352 126 352 160", naht: "",
            dazu: [["bund", (p) => p.roundRect(94, 152, 324, 48, 22)], ["kugel", (p) => p.arc(256, 44, 32, 0, 7)]] },
  zipfel: { name: "Zauberhut", art: "hut", flaeche: (p) => { p.moveTo(150, 176); p.quadraticCurveTo(206, 96, 236, 22); p.quadraticCurveTo(300, -6, 356, 40); p.quadraticCurveTo(312, 34, 306, 62); p.quadraticCurveTo(322, 120, 364, 176); p.closePath(); },
            falten: "M232 66Q264 78 302 62M214 112Q262 130 322 112", naht: "", dazu: [["krempe", (p) => p.ellipse(256, 178, 172, 30, 0, 0, 7)]] },
  kappe: { name: "Kappe", art: "hut", flaeche: (p) => { p.moveTo(126, 176); p.bezierCurveTo(126, 100, 184, 72, 256, 72); p.bezierCurveTo(328, 72, 386, 100, 386, 176); p.closePath(); },
           falten: "M196 88Q170 124 168 172M256 74V172M316 88Q342 124 344 172", naht: "M140 164H372", dazu: [["schirm", (p) => { p.moveTo(236, 168); p.bezierCurveTo(330, 150, 440, 160, 486, 196); p.bezierCurveTo(420, 206, 320, 206, 236, 194); p.closePath(); }], ["knopf", (p) => p.arc(256, 70, 12, 0, 7)]] },
  umhang: { name: "Umhang", art: "umhang", flaeche: (p) => { p.moveTo(150, 168); p.bezierCurveTo(88, 214, 34, 340, 8, 466); p.quadraticCurveTo(48, 494, 88, 468); p.quadraticCurveTo(130, 496, 172, 470); p.quadraticCurveTo(214, 498, 256, 472); p.quadraticCurveTo(298, 498, 340, 470);
              p.quadraticCurveTo(382, 496, 424, 468); p.quadraticCurveTo(452, 494, 492, 466); p.bezierCurveTo(466, 340, 424, 214, 362, 168); p.closePath(); },
            falten: "M100 262Q70 370 58 470M412 262Q442 370 454 470M170 440Q168 462 172 474M342 440Q344 462 340 462", naht: "M22 462Q50 484 86 460Q130 488 172 462Q214 490 256 464Q298 490 340 462Q382 488 426 460Q462 484 490 450" },
  /* 9.3: vier Schnitte für Fortgeschrittene */
  krone: { name: "Krone", art: "hut", flaeche: (p) => { p.moveTo(128, 178); p.lineTo(104, 76); p.lineTo(182, 122); p.lineTo(256, 34); p.lineTo(330, 122); p.lineTo(408, 76); p.lineTo(384, 178); p.closePath(); },
           falten: "M182 126V160M330 126V160", naht: "M132 142Q256 154 380 142",
           dazu: [["bund", (p) => p.roundRect(110, 158, 292, 36, 16)], ["kugeln", (p) => { for (const [x, y, r] of [[104, 72, 17], [256, 32, 21], [408, 72, 17]]) { p.moveTo(x + r, y); p.arc(x, y, r, 0, 7); } }]] },
  kleid: { name: "Kleid", art: "shirt", flaeche: (p) => { p.moveTo(132, 146); p.bezierCurveTo(98, 146, 84, 170, 84, 204); p.lineTo(82, 262); p.bezierCurveTo(50, 262, 30, 288, 30, 322); p.quadraticCurveTo(58, 348, 86, 342); p.lineTo(86, 380);
             p.quadraticCurveTo(62, 430, 24, 470); p.quadraticCurveTo(62, 502, 101, 476); p.quadraticCurveTo(140, 504, 178, 478); p.quadraticCurveTo(217, 506, 256, 480); p.quadraticCurveTo(295, 506, 334, 478); p.quadraticCurveTo(372, 504, 411, 476); p.quadraticCurveTo(450, 502, 488, 470);
             p.quadraticCurveTo(450, 430, 426, 380); p.lineTo(426, 342); p.quadraticCurveTo(454, 348, 482, 322); p.bezierCurveTo(482, 288, 462, 262, 430, 262); p.lineTo(428, 204); p.bezierCurveTo(428, 170, 414, 146, 380, 146); p.closePath(); schirm(p); },
           falten: "M92 270Q104 300 92 336M420 270Q408 300 420 336M122 416Q108 446 101 472M186 416Q182 446 178 474M256 416V476M326 416Q330 446 334 474M390 416Q404 446 411 472", naht: "M44 320Q62 332 80 330M468 320Q450 332 432 330",
           dazu: [["schleife", (p) => { p.moveTo(256, 410); p.bezierCurveTo(214, 380, 186, 392, 190, 414); p.bezierCurveTo(192, 436, 222, 436, 256, 418); p.bezierCurveTo(290, 436, 320, 436, 322, 414); p.bezierCurveTo(326, 392, 298, 380, 256, 410); p.closePath(); }], ["knoten", (p) => p.arc(256, 414, 14, 0, 7)]] },
  pirat: { name: "Piratenhut", art: "hut", flaeche: (p) => { p.moveTo(70, 186); p.quadraticCurveTo(114, 162, 124, 112); p.bezierCurveTo(150, 46, 206, 30, 256, 30); p.bezierCurveTo(306, 30, 362, 46, 388, 112); p.quadraticCurveTo(398, 162, 442, 186); p.quadraticCurveTo(350, 200, 256, 200); p.quadraticCurveTo(162, 200, 70, 186); p.closePath(); },
           falten: "M150 104Q160 140 152 168M362 104Q352 140 360 168", naht: "M96 180Q176 188 256 188Q336 188 416 180" },
  fluegel: { name: "Flügel", art: "umhang", flaeche: (p) => { for (const s of [1, -1]) { const x = (v) => 256 - s * v; p.moveTo(x(70), 262); p.bezierCurveTo(x(120), 130, x(200), 40, x(238), 74); p.bezierCurveTo(x(262), 110, x(250), 214, x(196), 262); p.bezierCurveTo(x(246), 290, x(244), 372, x(204), 400); p.bezierCurveTo(x(150), 430, x(96), 352, x(70), 292); p.closePath(); } },
           falten: "M160 250Q90 190 46 110M150 268Q90 270 66 260M160 292Q110 330 74 372M352 250Q422 190 466 110M362 268Q422 270 446 260M352 292Q402 330 438 372", naht: "" },
};
export const SCHNITTE = Object.fromEntries(Object.entries(FORMEN).map(([id, f]) => [id, { name: f.name, art: f.art }]));

const leinwand = (b, h = b) => { const c = document.createElement("canvas"); c.width = b; c.height = h; return c; };
const mal = (g, f) => { g.beginPath(); f(g); };
/** Stoff als Muster: überall gleich groß geschnitten */
export const stoffMuster = (stoff) => (t) => { const m = t.createPattern(stoff, "repeat"); m.setTransform(new DOMMatrix().translateSelf(-20, -30).scaleSelf(0.42)); return m; };

/** Eine Stofffläche mit Licht, Schatten und Kontur auf g. form: Funktion, die den Weg zeichnet, oder ein Path2D */
export function teil(g, form, fuellung, dick = 8, [b, h] = [512, 512]) {
  const c = leinwand(b, h), t = c.getContext("2d"), pfad = form instanceof Path2D ? form : new Path2D(); if (pfad !== form) form(pfad);
  t.fillStyle = fuellung(t); t.fill(pfad, "evenodd");
  t.globalCompositeOperation = "source-atop";
  const v = t.createLinearGradient(80, 40, 440, 500); v.addColorStop(0, "rgba(255,250,225,.34)"); v.addColorStop(0.4, "rgba(255,250,225,0)"); v.addColorStop(1, "rgba(60,14,30,.32)"); t.fillStyle = v; t.fillRect(0, 0, b, h);
  t.lineWidth = 26; t.strokeStyle = "rgba(60,14,30,.20)"; t.save(); t.translate(-7, -9); t.stroke(pfad); t.restore();
  t.lineWidth = 7; t.strokeStyle = "rgba(255,252,235,.55)"; t.save(); t.translate(8, 9); t.stroke(pfad); t.restore();
  t.globalCompositeOperation = "source-over";
  t.lineWidth = dick; t.lineJoin = t.lineCap = "round"; t.strokeStyle = TINTE; t.stroke(pfad);
  g.drawImage(c, 0, 0); c.width = c.height = 0;
}

/** Kräftigste Farbe eines Stoffs, etwas dunkler - für Bund, Krempe und Bommel */
export function beifarbe(stoff) {
  const c = leinwand(24), g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(stoff, 0, 0, 24, 24);
  const d = g.getImageData(0, 0, 24, 24).data, toepfe = new Map();
  for (let i = 0; i < d.length; i += 4) { const k = `${d[i] >> 5},${d[i + 1] >> 5},${d[i + 2] >> 5}`, t = toepfe.get(k) || [0, 0, 0, 0]; for (let n = 0; n < 3; n++) t[n] += d[i + n]; t[3]++; toepfe.set(k, t); }
  const wert = (t) => { const f = t.slice(0, 3).map((x) => x / t[3]), hoch = Math.max(...f); return t[3] * (0.15 + (hoch ? (hoch - Math.min(...f)) / hoch : 0)); };
  const t = [...toepfe.values()].sort((a, b) => wert(b) - wert(a))[0];
  return `rgb(${t.slice(0, 3).map((x) => Math.round(x / t[3] * 0.8)).join(",")})`;
}

/** Kleidungsstück als Leinwand 512 × 512 */
export function schneidern(id, stoff) {
  const f = FORMEN[id], c = leinwand(512), g = c.getContext("2d");
  const muster = stoffMuster(stoff);
  const neben = beifarbe(stoff);
  teil(g, f.flaeche, muster);
  g.save(); g.lineCap = "round"; g.lineWidth = 5; g.strokeStyle = "rgba(60,14,30,.34)"; g.stroke(new Path2D(f.falten));
  if (f.naht) { g.setLineDash([11, 9]); g.lineWidth = 4; g.strokeStyle = "rgba(255,250,230,.9)"; g.stroke(new Path2D(f.naht)); }
  g.restore();
  for (const [, form] of f.dazu || []) teil(g, form, () => neben, 7);
  if (id === "zipfel") { g.save(); g.fillStyle = "#ffd046"; g.strokeStyle = TINTE; g.lineWidth = 5; g.lineJoin = "round"; g.beginPath(); for (let i = 0; i < 10; i++) { const w = -Math.PI / 2 + i * Math.PI / 5, r = i % 2 ? 10 : 23; g.lineTo(256 + Math.cos(w) * r, 158 + Math.sin(w) * r); } g.closePath(); g.fill(); g.stroke(); g.restore(); }
  if (id === "pirat") {                                                    /* freundlicher Totenkopf mit gekreuzten Knochen */
    g.save(); g.lineCap = "round";
    for (const [b, x] of [[20, TINTE], [11, "#fffaf0"]]) { g.lineWidth = b; g.strokeStyle = x; g.beginPath(); g.moveTo(212, 92); g.lineTo(300, 156); g.moveTo(300, 92); g.lineTo(212, 156); g.stroke(); }
    g.fillStyle = "#fffaf0"; g.strokeStyle = TINTE; g.lineWidth = 6; g.beginPath(); g.arc(256, 112, 34, Math.PI * 0.86, Math.PI * 2.14); g.lineTo(278, 150); g.lineTo(234, 150); g.closePath(); g.fill(); g.stroke();
    g.fillStyle = TINTE; for (const x of [243, 269]) { g.beginPath(); g.ellipse(x, 114, 7, 9, 0, 0, 7); g.fill(); } g.lineWidth = 4; g.beginPath(); g.moveTo(246, 134); g.quadraticCurveTo(256, 142, 266, 134); g.stroke(); g.restore();
  }
  return c;
}

/** Der Stoff eines genähten Stücks: der gemerkte, sonst der aus dem Schrank, der genau dieses Stück ergibt, sonst ein Streifen vom Saum */
export function stoffZu(id, bild, stoffe, stoffId) {
  const da = stoffe.find((s) => s.id === stoffId); if (da) return da.bild;
  const klein = (b) => { const c = leinwand(40), g = c.getContext("2d", { willReadFrequently: true }); g.fillStyle = "#fff"; g.fillRect(0, 0, 40, 40); g.drawImage(b, 0, 0, 40, 40); return g.getImageData(0, 0, 40, 40).data; };
  const soll = klein(bild); let best = null, wert = 5;
  for (const s of stoffe) { const c = schneidern(id, s.bild), d = klein(c); c.width = c.height = 0; let sum = 0; for (let i = 0; i < d.length; i++) sum += Math.abs(d[i] - soll[i]); sum /= d.length; if (sum < wert) { wert = sum; best = s.bild; } }
  if (best) return best;
  const c = leinwand(512), g = c.getContext("2d"), y = id === "kleid" ? 440 : 396;
  for (let i = 0; i < 9; i++) { g.save(); g.translate(0, i * 60 + (i % 2 ? 60 : 0)); g.scale(1, i % 2 ? -1 : 1); g.drawImage(bild, 140, y, 230, 26, 0, 0, 512, 60); g.restore(); }
  return c;
}

/** Poster im Holzrahmen (360 × 360 wie die übrigen Dinge) */
export function rahmen(stoff) {
  const c = leinwand(360), g = c.getContext("2d");
  g.lineJoin = "round"; g.strokeStyle = TINTE; g.lineWidth = 8;
  g.beginPath(); g.moveTo(110, 62); g.lineTo(180, 12); g.lineTo(250, 62); g.stroke(); g.beginPath(); g.arc(180, 14, 8, 0, 7); g.fillStyle = "#ffd046"; g.fill(); g.lineWidth = 5; g.stroke(); g.lineWidth = 8;
  const v = g.createLinearGradient(20, 50, 340, 350); v.addColorStop(0, "#f0b05c"); v.addColorStop(0.5, "#c97a34"); v.addColorStop(1, "#8a4a20");
  g.beginPath(); g.roundRect(18, 56, 324, 296, 20); g.fillStyle = v; g.fill(); g.stroke();
  g.strokeStyle = "rgba(255,240,200,.75)"; g.lineWidth = 6; g.lineCap = "round"; g.beginPath(); g.moveTo(34, 320); g.lineTo(34, 78); g.quadraticCurveTo(34, 72, 42, 72); g.lineTo(300, 72); g.stroke();
  g.fillStyle = "#fffaf0"; g.fillRect(46, 84, 268, 240); g.strokeStyle = TINTE; g.lineWidth = 6; g.strokeRect(46, 84, 268, 240);
  g.save(); g.beginPath(); g.rect(60, 98, 240, 212); g.clip(); g.drawImage(stoff, 60, 84, 240, 240); g.restore();
  g.fillStyle = "rgba(255,255,255,.22)"; g.beginPath(); g.moveTo(60, 98); g.lineTo(150, 98); g.lineTo(60, 220); g.closePath(); g.fill();
  return c;
}
