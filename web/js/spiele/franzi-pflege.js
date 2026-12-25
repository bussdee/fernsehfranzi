/* FernsehFranzi 8.0.107 - Franzis Pflege-Minispiele (aus franzi.js gelöst): Füttern (Essen fangen), Waschen (schrubben).
   8.0.242: „Sterne fangen“ ist entfernt - Sterne sind am Fernseher die Belohnung; Franzi fängt im Minispiel ihr Essen. */
import { el, stufe, sende, protokoll, persoenlich } from "../gemeinsam.js";
import { ton, takt, canvasScharf, hafter, menue } from "./kern.js";
import { korbRunde, STUFEN, REKORD } from "./fangen.js";        /* Finale Runde: Füttern = Korb-Fangen mit Franzi */
import { gemalt, zeichen, balken, szene, motiveDa } from "./spielgrafik.js";
import { eigeneBilder } from "./eigene-bilder.js";

/* ---------------------------------------------------------------- 8.0.7: Füttern als Minispiel
   Finale Runde (18.12.2026): Füttern ist jetzt das große Korb-Fangen (gleicher Spielkern, fangen.js) - Franzi hält den Korb
   im Vorratskeller und fährt auf 7 Bahnen (← → je ein Schritt). Gesundes bringt Punkte und macht satt, Süßes/Fettiges und
   Nicht-Essbares kosten ein Herz (und lassen den Satt-Balken sinken). Goldstern 5 Punkte, Herz ein Leben zurück; sind die drei
   Herzen weg, ist Schluss. Am Ende zählt wie bisher, was Franzi gegessen hat; die Punkte zählen fürs Korb-Fangen (Rekord,
   Sammelalbum). Bilder: Hintergrund, Korb und Essen (web/bilder/spiele/fuettern/, von den Eltern ersetzbar), sonst Emojis. */
export const ESSEN = [
  { art: "gesund", id: "banane", bild: "banane", zeichen: "🍌" }, { art: "gesund", id: "apfel", name: "apfel", zeichen: "🍎" },
  { art: "gesund", id: "karotte", zeichen: "🥕" }, { art: "gesund", id: "birne", zeichen: "🍐" }, { art: "gesund", id: "brokkoli", zeichen: "🥦" },
  { art: "gesund", id: "trauben", zeichen: "🍇" }, { art: "gesund", id: "erdbeere", zeichen: "🍓" },
  { art: "ungesund", bild: "donut", zeichen: "🍩" }, { art: "ungesund", bild: "pizza", zeichen: "🍕" }, { art: "ungesund", bild: "eis", zeichen: "🍦" },
  { art: "ungesund", name: "lolli", zeichen: "🍭" },
  { art: "falsch", name: "socke", zeichen: "🧦" }, { art: "falsch", name: "schuh", zeichen: "👟" }, { art: "falsch", name: "stein", zeichen: "🪨" },
].map((e) => ({ name: e.id || e.bild, ...e }));

/** Was fällt als Nächstes? Wie beim Korb-Fangen: statt der Bienen Süßes und Nicht-Essbares (mit den Punkten öfter),
    selten Goldstern oder Herz, sonst Gesundes - das Lieblingsessen doppelt so oft. */
export function naechstesEssen(z, punkte, vorliebe = {}, zufall = Math.random) {
  const schlecht = Math.min(0.38, 0.18 + punkte * 0.004);
  const aus = (liste) => ({ ...liste[Math.floor(zufall() * liste.length) % liste.length] });
  if (z < schlecht) return aus(ESSEN.filter((e) => (z < schlecht * 0.6 ? e.art === "ungesund" : e.art === "falsch")));
  if (z < schlecht + 0.05) return { art: "gold", zeichen: "🌟", name: "goldstern" };
  if (z < schlecht + 0.08) return { art: "herz", zeichen: "💖", name: "herz" };
  const gesund = ESSEN.filter((e) => e.art === "gesund");
  return aus([...gesund, ...gesund.filter((e) => e.id === vorliebe.essen)]);
}

/* 8.0.109: vorliebe = {essen, nicht} - das Lieblingsessen kommt öfter und freut sie besonders, das andere mag sie nicht */
export function essenFangen(flaeche, satt0, fertig, vorliebe = {}) {
  const haft = hafter();                                     /* 8.0.145: Zeitgeber/Takte/Tasten beim Schließen abbauen */
  gemalt(flaeche, "pflege");                                 /* v9 P19 */
  const B = Math.min(1200, Math.round(innerWidth * 0.82)), H = Math.round(B * 0.5625);
  const info = el("div", { class: "punkte", text: "" });
  const ort = el("div");
  flaeche.append(info, ort);
  const lade = (src) => { const i = new Image(); i.src = src; return i; };
  const eigen = eigeneBilder("fuettern", () => art.neuerGrund?.());
  const grundBild = lade("/bilder/spiele/fuettern/hintergrund.jpg"), korb = lade("/bilder/spiele/fuettern/korb.png");
  grundBild.onload = () => art.neuerGrund?.();
  const franziBild = lade("/bilder/franzi/versteck.png");
  const bilder = Object.fromEntries(["banane", "donut", "pizza", "eis"].map((n) => [n, lade(`/bilder/spiele/fuettern/${n}.png`)]));
  const apfel = lade("/bilder/dinge/deko-apfel.png");      /* 8.0.116: gezeichnet */
  const zaehler = { gesund: 0, ungesund: 0, falsch: 0, lieblings: 0, igitt: 0 };
  let satt = satt0, runde = null, modus = null, gemeldet = false;
  let rekord = Number(localStorage.getItem(persoenlich(REKORD)) || 0);
  const fertigBild = (b) => b && b.complete && b.naturalWidth;
  const bildIn = (g, b, x, y, gr) => { const r = b.naturalWidth / b.naturalHeight, w = r >= 1 ? gr : gr * r, h = r >= 1 ? gr / r : gr; g.drawImage(b, x - w / 2, y - h / 2, w, h); };
  const ergebnis = () => ({ ...zaehler, punkte: runde?.s.punkte || 0 });
  function melden() {                                        /* Punkte zählen fürs Korb-Fangen (Sammelalbum, Rekord) */
    if (gemeldet || !runde?.s.punkte) return;
    gemeldet = true;
    const p = runde.s.punkte;
    sende("/api/erfolg", { art: "korb", wert: p }).catch(protokoll("/api/erfolg"));
    if (p > rekord) { rekord = p; localStorage.setItem(persoenlich(REKORD), String(p)); }
  }
  const art = {
    groesse: () => [B, H],
    naechstes: (z, punkte) => naechstesEssen(z, punkte, vorliebe),
    fang(d) {
      if (d.art === "gold") return { punkte: 5, text: "Super!", farbe: "#ffd84d" };
      if (d.art === "herz") return { leben: true };
      if (d.art === "gesund" && d.id && d.id === vorliebe.nicht) { zaehler.gesund++; zaehler.igitt++; return { punkte: 1, text: "Igitt!", farbe: "#ffb36b" }; }
      if (d.art === "gesund") {
        const lieb = d.id && d.id === vorliebe.essen;
        zaehler.gesund++; if (lieb) zaehler.lieblings++; satt = Math.min(100, satt + (lieb ? 5 : 3));
        return { punkte: 1, text: lieb ? "Lecker! 💛" : "", farbe: "#5fd38a" };
      }
      zaehler[d.art]++; satt = Math.max(0, satt - (d.art === "falsch" ? 12 : 8));
      return { schaden: true, text: d.art === "falsch" ? "Bäh!" : "Zu süß!", farbe: "#ff7a7a" };
    },
    grund(w, b, h) {
      const eig = eigen.bild("hintergrund");
      if (eig) w.drawImage(eig, 0, 0, b, h); else if (fertigBild(grundBild)) w.drawImage(grundBild, 0, 0, b, h);
      else { w.fillStyle = "#3b2a1a"; w.fillRect(0, 0, b, h); }
    },
    /* Franzi hinter den fallenden Sachen (man sieht, ob sie den Korb treffen), Korb davor */
    figur(g, x, boden, bahn, s, lage) {
      const kb = bahn * 1.15;
      const kh = fertigBild(korb) ? kb * korb.naturalHeight / korb.naturalWidth : kb * 0.65;
      if (lage === "hinten") {
        const fg = bahn * 1.6;
        g.fillStyle = "rgba(0,0,0,.28)"; g.beginPath(); g.ellipse(x, boden + bahn * 0.05, bahn * 0.55, bahn * 0.09, 0, 0, Math.PI * 2); g.fill();
        if (fertigBild(franziBild)) g.drawImage(franziBild, x - fg / 2, boden - kh * 0.55 - fg * 0.72, fg, fg);
        return;
      }
      if (fertigBild(korb)) g.drawImage(korb, x - kb / 2, boden - kh, kb, kh);
      else emoji(g, "🧺", x, boden - bahn * 0.42, bahn * 0.8);
    },
    ding(g, d, x, y, gr) {
      if (eigen.male(g, d.name, x, y, gr)) return;
      const b = d.bild ? bilder[d.bild] : d.id === "apfel" ? apfel : null;
      if (fertigBild(b)) bildIn(g, b, x, y, gr); else emoji(g, d.zeichen || "🍎", x, y, gr * 0.85);
    },
    oben(g) {                                                /* Satt-Balken */
      balken(g, 26, 20, 260, "🍎", "Satt", satt / 100, satt > 60 ? "#6fd07a" : satt > 30 ? "#ffc23c" : "#ff7a68");
    },
    stand(s) {
      info.textContent = `${"❤️".repeat(s.leben)}${"🤍".repeat(3 - s.leben)}  ${s.punkte} ${s.punkte === 1 ? "Punkt" : "Punkte"}` +
        `  ·  🍎 ${zaehler.gesund}  ·  🍩 ${zaehler.ungesund}  ·  🧦 ${zaehler.falsch}` + (rekord ? `  ·  Rekord ${rekord}` : "");
    },
    ende(s) {
      melden();
      ton("sieg");
      info.textContent = `${s.punkte} ${s.punkte === 1 ? "Punkt" : "Punkte"}! Franzi hat ${zaehler.gesund} gesunde Sachen gefangen.`;
      haft.spaeter(() => { runde?.stopp(); fertig(ergebnis()); }, 1400);
    },
  };
  const emoji = zeichen;                                     /* einmal je Größe vorgezeichnet */

  /* Tempo wählen wie beim Korb-Fangen */
  const wahl = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: "Fang Franzis Essen – Gesundes ja, Süßes und Sachen nein!" }));
  ort.replaceChildren(wahl);
  info.textContent = rekord ? `Rekord: ${rekord}` : "";
  modus = menue(wahl, STUFEN.map((st) => ({ text: st.name, aktion: () => { modus = null; runde = korbRunde(ort, st, art, haft); } })));
  return {
    id: "fuettern",
    punkte: () => runde?.s.punkte || 0,
    ergebnis: () => { melden(); return ergebnis(); },
    taste(t) {
      if (t === "Escape" || t === "Backspace") return false;
      if (modus) return modus.taste(t);
      return runde ? runde.taste(t) : true;
    },
    schliesse() { haft.alles(); runde = null; },
  };
}

/* 8.0.15: Waschen-Minispiel - Franzi sitzt in der Badewanne, auf ihr kleben Schmutzflecken (je schmutziger, desto mehr).
   Pfeile bewegen den Schwamm, über einem Fleck schrubbt er von allein, OK schrubbt kräftig. Sind alle weg, kommt die Dusche.
   Gezeichnet (Fliesen, Wanne, Schaum) bis eigene Bilder da sind (BILDERLISTE: Waschen). Stufe hoch: mehr Schaum und Tropfen. */
export function schrubben(flaeche, sauber0, fertig) {
  const haft = hafter();                                     /* 8.0.145: Zeitgeber/Takte/Tasten beim Schließen abbauen */
  gemalt(flaeche, "pflege");                                 /* v9 P19 */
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
  h.fillStyle = "#b9e2ee"; h.fillRect(0, 0, B, H);
  let hinten = grund;
  szene("bad", (b) => { hinten = ebene(B, H, (w) => { w.drawImage(b, 0, 0, B, H); w.drawImage(kopf_, wx - 65, 0, 130, H * 0.14); }); });   /* v9 P19: gemaltes Badezimmer */
  const wx = B / 2, wy = H * 0.72, ww = Math.min(B * 0.62, 640);           /* Wanne: Mitte, Oberkante, Breite */
  const fg = Math.min(H * 0.7, 440), fx = wx - fg / 2, fy = wy - fg * 0.74;    /* Franzi schaut aus der Wanne */
  /* v9 P19: Wanne, Duschkopf, Fleck und Schaumblase einmal zeichnen, danach nur kopieren (Pi 3) */
  const ebene = (b_, h_, malen) => {
    const c = document.createElement("canvas"), d = canvas.width / B;
    c.width = Math.ceil(b_ * d); c.height = Math.ceil(h_ * d);
    const w = c.getContext("2d"); w.scale(d, d); w.lineJoin = "round"; w.strokeStyle = "#4a1808"; malen(w); return c;
  };
  const wanne = ebene(ww + 40, H * 0.28, (w) => {
    const x = 20, hoehe_ = H * 0.2;
    w.fillStyle = "rgba(40,14,4,.3)"; w.beginPath(); w.ellipse(x + ww / 2, H * 0.245, ww * 0.46, 12, 0, 0, Math.PI * 2); w.fill();
    for (const fx_ of [0.14, 0.86]) {
      const v = w.createRadialGradient(x + ww * fx_ - 5, H * 0.22 - 6, 0, x + ww * fx_, H * 0.22, 20); v.addColorStop(0, "#fff0a8"); v.addColorStop(0.5, "#f2b632"); v.addColorStop(1, "#b87414");
      w.fillStyle = v; w.lineWidth = 5; w.beginPath(); w.ellipse(x + ww * fx_, H * 0.225, 19, 15, 0, 0, Math.PI * 2); w.fill(); w.stroke();
    }
    const v = w.createLinearGradient(x, 0, x + ww, hoehe_); v.addColorStop(0, "#ffffff"); v.addColorStop(0.45, "#f2f6fa"); v.addColorStop(1, "#b9cddb");
    w.fillStyle = v; w.lineWidth = 6; w.beginPath(); w.roundRect(x + 12, 20, ww - 24, hoehe_ - 6, [6, 6, 78, 78]); w.fill(); w.stroke();
    w.strokeStyle = "rgba(255,255,255,.95)"; w.lineWidth = 9; w.lineCap = "round"; w.beginPath(); w.moveTo(x + 42, 62); w.quadraticCurveTo(x + 46, hoehe_ * 0.75, x + 92, hoehe_ - 14); w.stroke();
    w.fillStyle = "rgba(110,190,225,.35)"; w.fillRect(x + 16, hoehe_ * 0.52, ww - 32, 12);
    const rand = w.createLinearGradient(0, 4, 0, 32); rand.addColorStop(0, "#ffffff"); rand.addColorStop(1, "#cfdde8");
    w.fillStyle = rand; w.strokeStyle = "#4a1808"; w.lineWidth = 6; w.beginPath(); w.roundRect(x, 5, ww, 25, 13); w.fill(); w.stroke();
  });
  const kopf_ = ebene(130, H * 0.14, (w) => {
    const v = w.createLinearGradient(0, 0, 130, 0); v.addColorStop(0, "#f4f8fb"); v.addColorStop(0.5, "#b9c8d4"); v.addColorStop(1, "#7d8f9d");
    w.fillStyle = v; w.lineWidth = 5; w.beginPath(); w.rect(57, -8, 16, H * 0.06 + 8); w.fill(); w.stroke();
    w.beginPath(); w.moveTo(18, H * 0.1); w.quadraticCurveTo(26, H * 0.045, 65, H * 0.045); w.quadraticCurveTo(104, H * 0.045, 112, H * 0.1); w.closePath(); w.fill(); w.stroke();
    w.fillStyle = "#4a1808"; for (let i = 0; i < 5; i++) { w.beginPath(); w.arc(35 + i * 15, H * 0.088, 2.6, 0, Math.PI * 2); w.fill(); }
  });
  const blase = ebene(48, 48, (w) => {
    const v = w.createRadialGradient(17, 15, 1, 24, 24, 21); v.addColorStop(0, "#ffffff"); v.addColorStop(0.55, "#f2faff"); v.addColorStop(1, "#b4dcf2");
    w.fillStyle = v; w.strokeStyle = "rgba(86,140,176,.8)"; w.lineWidth = 2; w.beginPath(); w.arc(24, 24, 21, 0, Math.PI * 2); w.fill(); w.stroke();
  });
  const schaumRand = ebene(ww, 64, (w) => { for (let i = 0; i < 13; i++) { const r_ = 15 + (i * 5) % 9; w.drawImage(blase, 34 + i * (ww - 68) / 12 - r_, 32 - (i % 2) * 5 - r_, r_ * 2, r_ * 2); } });
  let franzi_ = null;
  const fleckBild = [0, 2, 4].map((form) => ebene(100, 100, (w) => {
    w.beginPath();
    for (let i = 0; i <= 40; i++) { const a_ = (i / 40) * Math.PI * 2, rr = 38 * (0.8 + 0.2 * Math.sin(a_ * 3 + form) + 0.07 * Math.sin(a_ * 7 + form)); w.lineTo(50 + Math.cos(a_) * rr, 50 + Math.sin(a_) * rr * 0.85); }
    w.closePath();
    const v = w.createRadialGradient(38, 34, 2, 50, 50, 42); v.addColorStop(0, "#b98756"); v.addColorStop(0.6, "#855a34"); v.addColorStop(1, "#5e3a1e");
    w.fillStyle = v; w.lineWidth = 5; w.fill(); w.stroke();
    w.fillStyle = "rgba(60,28,10,.6)"; for (const [x, y, r_] of [[62, 42, 7], [42, 62, 5], [60, 63, 4]]) { w.beginPath(); w.arc(x, y, r_, 0, Math.PI * 2); w.fill(); }
    w.fillStyle = "rgba(255,236,200,.6)"; w.beginPath(); w.ellipse(36, 34, 8, 4, -0.6, 0, Math.PI * 2); w.fill();
  }));
  motiveDa("🧽🛁🚿");
  const n = Math.max(4, Math.min(12, Math.round((100 - sauber0) / 8) + 3));
  /* Flecken auf Bildschirm und Rahmen (versteck.png: Körper etwa x 0.3-0.7, y 0.33-0.7 des Bildes) */
  const flecken = Array.from({ length: n }, () => ({ x: fx + fg * (0.31 + Math.random() * 0.38), y: fy + fg * (0.35 + Math.random() * 0.32),
                                                      r: 16 + Math.random() * 14, dreck: 100, form: Math.random() * 6 }));
  const s = { x: B * 0.2, y: H * 0.4, dx: 0, dy: 0, schaum: [], tropfen: [], ende: performance.now() + 35000, takt: 0, aus: false,
              geschrubbt: 0, dusche: 0, wackeln: 0 };
  const halten = new Set();
  const los = (e) => halten.delete(e.key);
  haft.an(window, "keyup", los);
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
      haft.spaeter(() => fertig({ anteil: anteil(), geschrubbt: s.geschrubbt }), 500);
    }
  }
  function zeichne() {
    g.drawImage(hinten, 0, 0, B, H);
    const wk = s.wackeln ? Math.sin(s.wackeln * 1.8) * 5 : 0;
    if (franziBild.complete && franziBild.naturalWidth) { franzi_ ||= ebene(fg, fg, (w) => { w.imageSmoothingQuality = "high"; w.drawImage(franziBild, 0, 0, fg, fg); }); g.drawImage(franzi_, Math.round(fx + wk), Math.round(fy), franzi_.width * B / canvas.width, franzi_.height * B / canvas.width); }
    /* Flecken (auf Franzi) */
    for (const x of flecken) {
      if (!x.dreck) continue;
      g.globalAlpha = 0.25 + 0.75 * x.dreck / 100;
      const k = x.r * 2.6;
      x.bild ||= ebene(k, k, (w) => w.drawImage(fleckBild[Math.floor(x.form) % 3], 0, 0, k, k));
      g.drawImage(x.bild, Math.round(x.x + wk - k / 2), Math.round(x.y - k / 2), x.bild.width * B / canvas.width, x.bild.height * B / canvas.width);
    }
    g.globalAlpha = 1;
    /* Wasser und Wanne vorn */
    g.drawImage(wanne, Math.round(wx - ww / 2 - 20), Math.round(wy - 14), wanne.width * B / canvas.width, wanne.height * B / canvas.width);
    /* Schaum am Wannenrand */
    const schaum = (x, y, r_) => g.drawImage(blase, x - r_, y - r_, r_ * 2, r_ * 2);
    g.drawImage(schaumRand, Math.round(wx - ww / 2), Math.round(wy - 46 + Math.sin(s.takt / 20) * 2), schaumRand.width * B / canvas.width, schaumRand.height * B / canvas.width);
    for (const b of s.schaum) { g.globalAlpha = Math.min(1, b.leben / 30) * 0.95; schaum(b.x, b.y, b.r * 1.15); }
    g.globalAlpha = 1;
    g.fillStyle = "rgba(80,170,230,.8)";
    for (const d of s.tropfen) { g.beginPath(); g.ellipse(d.x, d.y, 2.6, 8, 0, 0, Math.PI * 2); g.fill(); }
    /* Schwamm */
    
    g.save(); g.translate(s.x, s.y); g.rotate((s.dx || s.dy) ? Math.sin(s.takt / 2) * 0.2 : 0); zeichen(g, "🧽", 0, 0, 78); g.restore();
    /* Sauber-Balken */
    const sb = Math.min(100, sauber0 + anteil() * (100 - sauber0) / 100);
    balken(g, 26, 20, 260, "🛁", "Sauber", sb / 100, sb > 60 ? "#6fd07a" : sb > 30 ? "#ffc23c" : "#ff7a68");
  }
  const steuer = haft.takt(1000 / 30, logik, zeichne);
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
    schliesse() { haft.alles(); steuer.stopp(); },
  };
}
