/* FernsehFranzi 8.0.107 - Franzis Pflege-Minispiele (aus franzi.js gelöst): Sterne fangen, Füttern (Essen fangen), Waschen (schrubben). */
import { el, stufe } from "../gemeinsam.js";
import { ton, takt, canvasScharf } from "./kern.js";

/* ---------------------------------------------------------------- Startspiel „Sterne fangen“ (45 Sekunden)
   ← → Franzi läuft (ein Druck = ein Stück, gedrückt halten geht auch) · STOP beendet. 30 Bilder pro Sekunde, nur solange es läuft.
   6.9.16: vorgezeichneter Hintergrund (Hügel, ferne Sterne), Funken beim Fangen, Combo mit steigendem Ton, Franzi als Fänger.
   Stufe „hoch“: zweite Sternenebene zieht langsam (Parallax), Schweife hinter den Sternen, doppelt so viele Funken. */
/* ---------------------------------------------------------------- 8.0.7: Füttern als Minispiel
   Franzi steht im Vorratskeller mit dem Obstkorb und fängt fallendes Essen. Gesundes füllt den Satt-Balken ein wenig,
   Süßes/Fettiges lässt ihn deutlich sinken, Nicht-Essbares noch mehr. 40 Sekunden, ← → bewegen. Bilder: der gezeichnete
   Hintergrund, Korb und Essen (web/bilder/spiele/fuettern/), dazu Emojis für Obst und Gemüse. */
const ESSEN = [
  { art: "gesund", id: "banane", bild: "banane" }, { art: "gesund", id: "apfel", bild: "apfel" }, { art: "gesund", id: "karotte", zeichen: "🥕" },
  { art: "gesund", id: "birne", zeichen: "🍐" }, { art: "gesund", id: "brokkoli", zeichen: "🥦" }, { art: "gesund", id: "trauben", zeichen: "🍇" },
  { art: "gesund", id: "erdbeere", zeichen: "🍓" },
  { art: "ungesund", bild: "donut" }, { art: "ungesund", bild: "pizza" }, { art: "ungesund", bild: "eis" }, { art: "ungesund", zeichen: "🍭" },
  { art: "falsch", zeichen: "🧦" }, { art: "falsch", zeichen: "👟" }, { art: "falsch", zeichen: "🪨" },
];
/* 8.0.109: vorliebe = {essen, nicht} - das Lieblingsessen kommt öfter und freut sie besonders, das andere mag sie nicht */
export function essenFangen(flaeche, satt0, fertig, vorliebe = {}) {
  const B = Math.min(1200, Math.round(innerWidth * 0.82)), H = Math.round(B * 0.5625);
  const canvas = el("canvas", { class: "spielfeld" });
  const info = el("div", { class: "punkte", text: "" });
  flaeche.append(info, canvas);
  const g = canvasScharf(canvas, B, H);
  const lade = (src) => { const i = new Image(); i.src = src; return i; };
  const grund = lade("/bilder/spiele/fuettern/hintergrund.jpg"), korb = lade("/bilder/spiele/fuettern/korb.png");
  const franziBild = lade("/bilder/franzi/versteck.png");
  const bilder = Object.fromEntries(["banane", "donut", "pizza", "eis"].map((n) => [n, lade(`/bilder/spiele/fuettern/${n}.png`)]));
  bilder.apfel = lade("/bilder/dinge/deko-apfel.png");      /* 8.0.116: gezeichnet */
  const s = { x: B / 2, richtung: 0, dinge: [], satt: satt0, gesund: 0, ungesund: 0, falsch: 0, lieblings: 0, igitt: 0, ende: performance.now() + 40000,
              takt: 0, aus: false, gesicht: 0, wackeln: 0, texte: [] };
  const los = (e) => { if ((e.key === "ArrowLeft" && s.richtung < 0) || (e.key === "ArrowRight" && s.richtung > 0)) s.richtung = 0; };
  window.addEventListener("keyup", los);
  function logik() {
    s.takt++;
    s.x = Math.max(70, Math.min(B - 70, s.x + s.richtung * 13));
    const tempo = 1 + s.takt / 1400;
    if (s.takt % Math.max(14, 26 - Math.floor(s.takt / 120)) === 0) {
      const wahl = Math.random();
      const pool = ESSEN.filter((e) => (wahl < 0.6 ? e.art === "gesund" : wahl < 0.88 ? e.art === "ungesund" : e.art === "falsch"));
      if (wahl < 0.6) pool.push(...ESSEN.filter((e) => e.id && e.id === vorliebe.essen));     /* Lieblingsessen doppelt so oft */
      s.dinge.push({ ...pool[Math.floor(Math.random() * pool.length)], x: 50 + Math.random() * (B - 100), y: -30, v: (2.4 + Math.random() * 1.8) * tempo, dreh: Math.random() * 6 });
    }
    for (const d of s.dinge) { d.y += d.v; d.dreh += 0.04; }
    s.dinge = s.dinge.filter((d) => {
      if (d.y > H - 135 && d.y < H - 70 && Math.abs(d.x - s.x) < 75) {
        if (d.art === "gesund" && d.id && d.id === vorliebe.nicht) {
          s.gesund++; s.igitt++; s.wackeln = 10; ton("fehler"); s.texte.push({ x: d.x, y: d.y, t: "Igitt!", farbe: "#ffb36b", leben: 40 });
        } else if (d.art === "gesund") {
          const lieb = d.id && d.id === vorliebe.essen;
          s.gesund++; if (lieb) s.lieblings++; s.satt = Math.min(100, s.satt + (lieb ? 5 : 3)); ton("punkt", lieb ? { faktor: 1.4 } : undefined);
          s.texte.push({ x: d.x, y: d.y, t: lieb ? "Lecker! 💛" : "+", farbe: "#5fd38a", leben: lieb ? 45 : 30 });
        }
        else { s[d.art]++; s.satt = Math.max(0, s.satt - (d.art === "falsch" ? 12 : 8)); s.wackeln = 14; ton("fehler");
               s.texte.push({ x: d.x, y: d.y, t: d.art === "falsch" ? "Bäh!" : "Zu süß!", farbe: "#ff7a7a", leben: 40 }); }
        s.gesicht = 30;
        return false;
      }
      return d.y < H + 40;
    });
    for (const t of s.texte) { t.y -= 1.2; t.leben--; }
    s.texte = s.texte.filter((t) => t.leben > 0);
    if (s.wackeln > 0) s.wackeln--;
    if (s.gesicht > 0) s.gesicht--;
    const rest = Math.max(0, Math.ceil((s.ende - performance.now()) / 1000));
    info.textContent = `🍎 ${s.gesund}  ·  🍩 ${s.ungesund}  ·  🧦 ${s.falsch}  ·  ${rest} s`;
    if (!rest && !s.aus) { s.aus = true; steuer.stopp(); ton("sieg"); setTimeout(() => fertig({ gesund: s.gesund, ungesund: s.ungesund, falsch: s.falsch, lieblings: s.lieblings, igitt: s.igitt }), 600); }
  }
  function zeichne() {
    if (grund.complete && grund.naturalWidth) g.drawImage(grund, 0, 0, B, H); else { g.fillStyle = "#3b2a1a"; g.fillRect(0, 0, B, H); }
    /* Franzi hinter den fallenden Sachen (man sieht, ob sie den Korb treffen), Korb davor */
    const wx = s.wackeln ? Math.sin(s.wackeln * 1.6) * 6 : 0;
    const fg = 230, fx = s.x - fg / 2 + wx, fy = H - fg - 70;          /* Gesicht über dem Korb, Korb vor dem Bauch */
    g.fillStyle = "rgba(0,0,0,.28)"; g.beginPath(); g.ellipse(s.x, H - 10, 80, 12, 0, 0, Math.PI * 2); g.fill();
    if (franziBild.complete && franziBild.naturalWidth) g.drawImage(franziBild, fx, fy, fg, fg);
    g.textAlign = "center"; g.textBaseline = "middle";
    for (const d of s.dinge) {
      g.save(); g.translate(d.x, d.y); g.rotate(Math.sin(d.dreh) * 0.25);
      const bild = d.bild && bilder[d.bild];
      if (bild && bild.complete && bild.naturalWidth) { const gr = 64, r = bild.naturalWidth / bild.naturalHeight; g.drawImage(bild, -gr * r / 2, -gr / 2, gr * r, gr); }
      else { g.font = `52px "FF Emoji", sans-serif`; g.fillStyle = "#000"; g.fillText(d.zeichen || "🍎", 0, 0); }
      g.restore();
    }
    if (korb.complete && korb.naturalWidth) { const kb = 170, kh = kb * korb.naturalHeight / korb.naturalWidth; g.drawImage(korb, s.x - kb / 2 + wx, H - kh - 8, kb, kh); }
    for (const t of s.texte) { g.globalAlpha = Math.min(1, t.leben / 20); g.font = "bold 28px sans-serif"; g.fillStyle = t.farbe; g.fillText(t.t, t.x, t.y); }
    g.globalAlpha = 1;
    /* Satt-Balken */
    g.fillStyle = "rgba(0,0,0,.45)"; g.fillRect(20, 20, 260, 30);
    g.fillStyle = s.satt > 60 ? "#5fd38a" : s.satt > 30 ? "#ffc95a" : "#ff7a7a"; g.fillRect(24, 24, 252 * s.satt / 100, 22);
    g.font = "bold 18px sans-serif"; g.fillStyle = "#fff"; g.textAlign = "left"; g.fillText("🍎 Satt", 30, 35);
  }
  const steuer = takt(1000 / 30, logik, zeichne);
  return {
    id: "fuettern",
    punkte: () => s.gesund,
    ergebnis: () => ({ gesund: s.gesund, ungesund: s.ungesund, falsch: s.falsch }),
    taste(t) {
      if (t === "ArrowLeft" || t === "ArrowRight") { const r = t === "ArrowLeft" ? -1 : 1; s.x += r * 50; s.richtung = r; return true; }
      return !(t === "Escape" || t === "Backspace");
    },
    schliesse() { steuer.stopp(); window.removeEventListener("keyup", los); },
  };
}

/* 8.0.15: Waschen-Minispiel - Franzi sitzt in der Badewanne, auf ihr kleben Schmutzflecken (je schmutziger, desto mehr).
   Pfeile bewegen den Schwamm, über einem Fleck schrubbt er von allein, OK schrubbt kräftig. Sind alle weg, kommt die Dusche.
   Gezeichnet (Fliesen, Wanne, Schaum) bis eigene Bilder da sind (BILDERLISTE: Waschen). Stufe hoch: mehr Schaum und Tropfen. */
export function schrubben(flaeche, sauber0, fertig) {
  const B = Math.min(1200, Math.round(innerWidth * 0.82)), H = Math.round(B * 0.5625);
  const hoch = stufe() === "hoch";
  const canvas = el("canvas", { class: "spielfeld" });
  const info = el("div", { class: "punkte", text: "" });
  flaeche.append(info, canvas);
  const g = canvasScharf(canvas, B, H);
  const franziBild = new Image(); franziBild.src = "/bilder/franzi/versteck.png";
  /* Hintergrund einmal vorzeichnen: Fliesen, Wanne hinten */
  const grund = document.createElement("canvas"); grund.width = B; grund.height = H;
  const h = grund.getContext("2d");
  h.fillStyle = "#cfe9f2"; h.fillRect(0, 0, B, H);
  const f = Math.round(H / 9);
  h.strokeStyle = "rgba(255,255,255,.9)"; h.lineWidth = 3;
  for (let x = 0; x <= B; x += f) { h.beginPath(); h.moveTo(x, 0); h.lineTo(x, H); h.stroke(); }
  for (let y = 0; y <= H; y += f) { h.beginPath(); h.moveTo(0, y); h.lineTo(B, y); h.stroke(); }
  h.fillStyle = "#9cc9d8"; h.fillRect(0, H * 0.78, B, H * 0.22);
  const wx = B / 2, wy = H * 0.72, ww = Math.min(B * 0.62, 640);           /* Wanne: Mitte, Oberkante, Breite */
  const fg = Math.min(H * 0.7, 440), fx = wx - fg / 2, fy = wy - fg * 0.74;    /* Franzi schaut aus der Wanne */
  const n = Math.max(4, Math.min(12, Math.round((100 - sauber0) / 8) + 3));
  /* Flecken auf Bildschirm und Rahmen (versteck.png: Körper etwa x 0.3-0.7, y 0.33-0.7 des Bildes) */
  const flecken = Array.from({ length: n }, () => ({ x: fx + fg * (0.31 + Math.random() * 0.38), y: fy + fg * (0.35 + Math.random() * 0.32),
                                                      r: 16 + Math.random() * 14, dreck: 100, form: Math.random() * 6 }));
  const s = { x: B * 0.2, y: H * 0.4, dx: 0, dy: 0, schaum: [], tropfen: [], ende: performance.now() + 35000, takt: 0, aus: false,
              geschrubbt: 0, dusche: 0, wackeln: 0 };
  const halten = new Set();
  const los = (e) => halten.delete(e.key);
  window.addEventListener("keyup", los);
  const anteil = () => Math.round(100 * flecken.reduce((a, x) => a + (100 - x.dreck), 0) / (flecken.length * 100));
  function schrubbe(stark) {
    let traf = false;
    for (const x of flecken) {
      if (x.dreck > 0 && Math.hypot(x.x - s.x, x.y - s.y) < x.r + 34) {
        x.dreck = Math.max(0, x.dreck - (stark ? 22 : 2.2)); traf = true;
        if (x.dreck === 0) { ton("punkt"); s.wackeln = 10; }
      }
    }
    if (traf) {
      s.geschrubbt++;
      const viel = stark ? (hoch ? 10 : 5) : (hoch ? 2 : 1);
      for (let i = 0; i < viel; i++) s.schaum.push({ x: s.x + (Math.random() - 0.5) * 60, y: s.y + (Math.random() - 0.5) * 40, r: 5 + Math.random() * 10,
                                                      vy: -0.3 - Math.random() * 0.8, leben: 50 + Math.random() * 40 });
      if (s.schaum.length > 160) s.schaum.splice(0, s.schaum.length - 160);
    }
  }
  function logik() {
    s.takt++;
    const t = 9;
    s.dx = (halten.has("ArrowRight") ? t : 0) - (halten.has("ArrowLeft") ? t : 0);
    s.dy = (halten.has("ArrowDown") ? t : 0) - (halten.has("ArrowUp") ? t : 0);
    s.x = Math.max(30, Math.min(B - 30, s.x + s.dx)); s.y = Math.max(30, Math.min(H - 30, s.y + s.dy));
    if (s.dx || s.dy) schrubbe(false);
    for (const b of s.schaum) { b.y += b.vy; b.leben--; }
    s.schaum = s.schaum.filter((b) => b.leben > 0);
    if (s.wackeln > 0) s.wackeln--;
    const fertigGeputzt = flecken.every((x) => x.dreck === 0);
    if (fertigGeputzt && !s.dusche) { s.dusche = 1; ton("sieg"); }
    if (s.dusche) {
      s.dusche++;
      for (let i = 0; i < (hoch ? 6 : 3); i++) s.tropfen.push({ x: wx + (Math.random() - 0.5) * fg * 0.9, y: H * 0.08, v: 7 + Math.random() * 4 });
      s.schaum.forEach((b) => { b.leben = Math.min(b.leben, 20); });
    }
    for (const d of s.tropfen) d.y += d.v;
    s.tropfen = s.tropfen.filter((d) => d.y < wy);
    const rest = Math.max(0, Math.ceil((s.ende - performance.now()) / 1000));
    const weg = flecken.filter((x) => !x.dreck).length;
    info.textContent = s.dusche ? "🚿 Abduschen – blitzblank!" : `🧽 ${weg} / ${flecken.length} Flecken weg  ·  ${rest} s`;
    if (!s.aus && (!rest || s.dusche > 70)) {
      s.aus = true; steuer.stopp(); if (!s.dusche) ton("sieg");
      setTimeout(() => fertig({ anteil: anteil(), geschrubbt: s.geschrubbt }), 500);
    }
  }
  function zeichne() {
    g.drawImage(grund, 0, 0, B, H);
    /* Duschkopf */
    g.fillStyle = "#b9c4cc"; g.fillRect(wx - 6, 0, 12, H * 0.05); g.beginPath(); g.ellipse(wx, H * 0.07, 46, 14, 0, 0, Math.PI * 2); g.fill();
    const wk = s.wackeln ? Math.sin(s.wackeln * 1.8) * 5 : 0;
    if (franziBild.complete && franziBild.naturalWidth) g.drawImage(franziBild, fx + wk, fy, fg, fg);
    /* Flecken (auf Franzi) */
    for (const x of flecken) {
      if (!x.dreck) continue;
      g.globalAlpha = 0.25 + 0.75 * x.dreck / 100;
      g.fillStyle = "#7a5230";
      g.beginPath();
      for (let i = 0; i <= 8; i++) {
        const w = (i / 8) * Math.PI * 2, rr = x.r * (0.8 + 0.25 * Math.sin(w * 3 + x.form));
        const px = x.x + wk + Math.cos(w) * rr, py = x.y + Math.sin(w) * rr * 0.8;
        i ? g.lineTo(px, py) : g.moveTo(px, py);
      }
      g.fill();
      g.fillStyle = "#5e3d22"; g.beginPath(); g.arc(x.x + wk + x.r * 0.3, x.y - x.r * 0.2, x.r * 0.28, 0, Math.PI * 2); g.fill();
    }
    g.globalAlpha = 1;
    /* Wasser und Wanne vorn */
    g.fillStyle = "rgba(120,200,235,.75)"; g.fillRect(wx - ww / 2 + 10, wy - 10, ww - 20, 24);
    g.fillStyle = "#ffffff"; g.beginPath(); g.roundRect(wx - ww / 2, wy, ww, H * 0.2, [12, 12, 60, 60]); g.fill();
    g.strokeStyle = "#a9c3cf"; g.lineWidth = 4; g.stroke();
    g.fillStyle = "#c9a227"; for (const fx_ of [wx - ww * 0.36, wx + ww * 0.36]) { g.beginPath(); g.arc(fx_, wy + H * 0.21, 12, 0, Math.PI * 2); g.fill(); }
    /* Schaum am Wannenrand */
    g.fillStyle = "#fff";
    for (let i = 0; i < 9; i++) { g.beginPath(); g.arc(wx - ww / 2 + 30 + i * (ww - 60) / 8, wy - 4 + Math.sin(s.takt / 20 + i) * 2, 16, 0, Math.PI * 2); g.fill(); }
    for (const b of s.schaum) { g.globalAlpha = Math.min(1, b.leben / 30) * 0.9; g.beginPath(); g.arc(b.x, b.y, b.r, 0, Math.PI * 2); g.fill();
      if (hoch) { g.strokeStyle = "rgba(150,200,255,.6)"; g.lineWidth = 1.5; g.stroke(); } }
    g.globalAlpha = 1;
    g.fillStyle = "rgba(80,170,230,.8)";
    for (const d of s.tropfen) { g.fillRect(d.x, d.y, 3, 12); }
    /* Schwamm */
    g.font = `64px "FF Emoji", sans-serif`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillStyle = "#000";
    g.save(); g.translate(s.x, s.y); g.rotate((s.dx || s.dy) ? Math.sin(s.takt / 2) * 0.2 : 0); g.fillText("🧽", 0, 0); g.restore();
    /* Sauber-Balken */
    const sb = Math.min(100, sauber0 + anteil() * (100 - sauber0) / 100);
    g.fillStyle = "rgba(0,0,0,.45)"; g.fillRect(20, 20, 260, 30);
    g.fillStyle = sb > 60 ? "#5fd38a" : sb > 30 ? "#ffc95a" : "#ff7a7a"; g.fillRect(24, 24, 252 * sb / 100, 22);
    g.font = "bold 18px sans-serif"; g.fillStyle = "#fff"; g.textAlign = "left"; g.fillText("🛁 Sauber", 30, 35);
  }
  const steuer = takt(1000 / 30, logik, zeichne);
  return {
    id: "waschen",
    punkte: () => 0,
    ergebnis: () => ({ anteil: anteil(), geschrubbt: s.geschrubbt }),
    taste(t) {
      if (t.startsWith("Arrow")) {                       /* ein Druck = ein Sprung (Fernbedienung), Halten = gleiten (Tastatur) */
        const sp = 42;
        s.x = Math.max(30, Math.min(B - 30, s.x + (t === "ArrowRight" ? sp : t === "ArrowLeft" ? -sp : 0)));
        s.y = Math.max(30, Math.min(H - 30, s.y + (t === "ArrowDown" ? sp : t === "ArrowUp" ? -sp : 0)));
        schrubbe(false); schrubbe(false); halten.add(t); return true;
      }
      if (t === "Enter" || t === " ") { schrubbe(true); return true; }
      return !(t === "Escape" || t === "Backspace");
    },
    schliesse() { steuer.stopp(); window.removeEventListener("keyup", los); },
  };
}

export function sterneFangen(flaeche, fertig) {
  const B = Math.min(1100, Math.round(innerWidth * 0.8)), H = Math.round(Math.min(innerHeight * 0.62, B * 0.56));
  const hoch = stufe() === "hoch";
  const canvas = el("canvas", { class: "spielfeld" });
  const info = el("div", { class: "punkte", text: "⭐ 0 · 45 s" });
  flaeche.append(info, canvas);
  const g = canvasScharf(canvas, B, H);
  /* Hintergrund einmal vorzeichnen - je Bild nur noch ein drawImage */
  const grund = document.createElement("canvas");
  grund.width = B; grund.height = H;
  const h = grund.getContext("2d");
  const v = h.createLinearGradient(0, 0, 0, H);
  v.addColorStop(0, "#141c46"); v.addColorStop(0.7, "#3a3f86"); v.addColorStop(1, "#5a4f96");
  h.fillStyle = v; h.fillRect(0, 0, B, H);
  for (let i = 0; i < 90; i++) {
    h.fillStyle = `rgba(255,255,255,${(0.15 + Math.random() * 0.5).toFixed(2)})`;
    h.beginPath(); h.arc(Math.random() * B, Math.random() * H * 0.75, Math.random() * 1.4 + 0.3, 0, Math.PI * 2); h.fill();
  }
  h.fillStyle = "#fff6d0"; h.beginPath(); h.arc(B * 0.84, H * 0.18, 26, 0, Math.PI * 2); h.fill();
  h.fillStyle = "#141c46"; h.beginPath(); h.arc(B * 0.84 + 10, H * 0.18 - 6, 24, 0, Math.PI * 2); h.fill();
  for (const [hoehe, farbe] of [[0.78, "#2d3570"], [0.86, "#24295a"]]) {
    h.fillStyle = farbe; h.beginPath(); h.moveTo(0, H);
    for (let x = 0; x <= B; x += 20) h.lineTo(x, H * hoehe + Math.sin(x / (B / 4) + hoehe * 9) * H * 0.04);
    h.lineTo(B, H); h.fill();
  }
  const fern = hoch ? Array.from({ length: 40 }, () => ({ x: Math.random() * B, y: Math.random() * H * 0.7, r: Math.random() * 1.6 + 0.6 })) : [];
  const s = { x: B / 2, richtung: 0, sterne: [], funken: [], punkte: 0, combo: 0, ende: performance.now() + 45000, takt: 0, aus: false, schritt: 0 };
  const los = (e) => { if ((e.key === "ArrowLeft" && s.richtung < 0) || (e.key === "ArrowRight" && s.richtung > 0)) s.richtung = 0; };
  window.addEventListener("keyup", los);
  function funken(x, y, gold) {
    const n = (hoch ? 16 : 8) * (gold ? 1.5 : 1);
    for (let i = 0; i < n; i++) {
      const w = Math.random() * Math.PI * 2, t = 2 + Math.random() * 4;
      s.funken.push({ x, y, vx: Math.cos(w) * t, vy: Math.sin(w) * t - 2, leben: 18 + Math.random() * 10, gold });
    }
    if (s.funken.length > 120) s.funken.splice(0, s.funken.length - 120);
  }
  function logik() {
    s.takt++;
    const vorher = s.x;
    s.x = Math.max(44, Math.min(B - 44, s.x + s.richtung * 12));
    if (s.x !== vorher) s.schritt++;
    if (s.takt % 18 === 0) s.sterne.push({ x: 30 + Math.random() * (B - 60), y: -20, v: 2.5 + Math.random() * 2 + s.takt / 900, gold: Math.random() < 0.15, dreh: Math.random() * 6 });
    for (const st of s.sterne) { st.y += st.v; st.dreh += 0.05; }
    s.sterne = s.sterne.filter((st) => {
      if (st.y > H - 84 && st.y < H - 24 && Math.abs(st.x - s.x) < 52) {
        s.combo++;
        s.punkte += (st.gold ? 3 : 1) + (s.combo >= 5 ? 1 : 0);
        ton("punkt", { faktor: Math.min(2, 1 + s.combo * 0.06) });
        funken(st.x, st.y, st.gold);
        return false;
      }
      if (st.y >= H + 20) { s.combo = 0; return false; }
      return true;
    });
    for (const f of s.funken) { f.x += f.vx; f.y += f.vy; f.vy += 0.25; f.leben--; }
    s.funken = s.funken.filter((f) => f.leben > 0);
    const rest = Math.max(0, Math.ceil((s.ende - performance.now()) / 1000));
    info.textContent = `⭐ ${s.punkte} · ${rest} s` + (s.combo >= 5 ? ` · 🔥 ${s.combo}er-Serie` : "");
    if (!rest && !s.aus) { s.aus = true; steuer.stopp(); ton("sieg"); setTimeout(() => fertig(s.punkte), 600); }
  }
  function zeichne() {
    g.drawImage(grund, 0, 0, B, H);
    if (hoch) {
      g.fillStyle = "rgba(255,255,255,.7)";
      for (const f of fern) { const x = (f.x - s.takt * 0.15 * f.r + B * 10) % B; g.beginPath(); g.arc(x, f.y, f.r, 0, Math.PI * 2); g.fill(); }
    }
    g.textAlign = "center"; g.textBaseline = "middle"; g.font = `34px "FF Emoji", sans-serif`;
    for (const st of s.sterne) {
      if (hoch) {
        const sch = g.createLinearGradient(st.x, st.y - 50, st.x, st.y);
        sch.addColorStop(0, "rgba(255,220,120,0)"); sch.addColorStop(1, st.gold ? "rgba(255,200,80,.55)" : "rgba(255,240,180,.4)");
        g.fillStyle = sch; g.fillRect(st.x - 4, st.y - 50, 8, 50);
      }
      g.save(); g.translate(st.x, st.y); g.rotate(Math.sin(st.dreh) * 0.3);
      g.fillStyle = "#000"; g.fillText(st.gold ? "🌟" : "⭐", 0, 0); g.restore();
    }
    for (const f of s.funken) {
      g.globalAlpha = Math.max(0, f.leben / 28);
      g.fillStyle = f.gold ? "#ffcf4d" : "#fff6b0";
      g.fillRect(f.x - 2, f.y - 2, 4, 4);
    }
    g.globalAlpha = 1;
    /* Franzi als Fänger: Fernseher-Körper mit Antennen, Beinen, Gesicht; lacht bei einer Serie */
    const fx = s.x - 36, fy = H - 82, bein = s.richtung ? Math.sin(s.schritt * 0.7) * 4 : 0;
    g.fillStyle = "rgba(0,0,0,.25)"; g.beginPath(); g.ellipse(s.x, H - 12, 40, 8, 0, 0, Math.PI * 2); g.fill();
    g.strokeStyle = "#3b4566"; g.lineWidth = 3; g.beginPath(); g.moveTo(fx + 26, fy + 4); g.lineTo(fx + 18, fy - 12);
    g.moveTo(fx + 46, fy + 4); g.lineTo(fx + 56, fy - 10); g.stroke();
    g.fillStyle = "#ffd54f"; g.beginPath(); g.arc(fx + 18, fy - 12, 5, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#7fdcaa"; g.beginPath(); g.arc(fx + 56, fy - 10, 5, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#c94f35"; g.fillRect(fx + 14 + bein, fy + 58, 12, 10); g.fillRect(fx + 46 - bein, fy + 58, 12, 10);
    g.fillStyle = "#ff7a59"; g.beginPath(); g.roundRect(fx, fy, 72, 62, 15); g.fill();
    g.fillStyle = "#ff9472"; g.beginPath(); g.roundRect(fx, fy, 72, 26, [15, 15, 0, 0]); g.fill();
    g.fillStyle = "#1e2a4a"; g.beginPath(); g.roundRect(fx + 8, fy + 8, 56, 42, 9); g.fill();
    g.fillStyle = "#fff";
    if (s.combo >= 5) { g.strokeStyle = "#fff"; g.lineWidth = 3; g.beginPath(); g.arc(fx + 24, fy + 24, 5, Math.PI, 0); g.arc(fx + 48, fy + 24, 5, Math.PI, 0); g.stroke(); }
    else { g.fillRect(fx + 21, fy + 19, 6, 8); g.fillRect(fx + 45, fy + 19, 6, 8); }
    g.strokeStyle = "#fff"; g.lineWidth = 3; g.beginPath(); g.arc(fx + 36, fy + 32, 9, 0.2, Math.PI - 0.2); g.stroke();
  }
  const steuer = takt(1000 / 30, logik, zeichne);
  return {
    id: "spiel-fangen",
    punkte: () => s.punkte,
    taste(t) {
      if (t === "ArrowLeft" || t === "ArrowRight") { const r = t === "ArrowLeft" ? -1 : 1; s.x += r * 40; s.richtung = r; return true; }
      return !(t === "Escape" || t === "Backspace");
    },
    schliesse() { steuer.stopp(); window.removeEventListener("keyup", los); },
  };
}
