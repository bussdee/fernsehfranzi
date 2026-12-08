/* FernsehFranzi 6.8 - Stimm-Spiele: Spiele, die man mit der Stimme steuert (USB-Mikro am Fernseher).
 *
 *   🐦 Möwenflug   Je höher der Ton, desto höher fliegt die Möwe über die Ostsee. Fische sammeln, Gewitterwolken ausweichen.
 *   😴 Pst – Franzi schläft (8.0.122, statt Drache): leise Teddy, Nachtlicht und Decke bringen (franzi-mini.js).
 *   8.0.124: 🥁 Klatsch-Trommel · 🌼 Pusteblume · 🦇 Echo-Höhle (mikrospiele.js); Klatscher kommen aus dem Audio-Faden.
 *   👏 Klatsch-Läufer (6.8.1)  Franzi rennt, Klatschen = springen (ohne Mikro: OK oder ↑).
 *   🎈 Ton-Kanone (6.8.1)      Luftballons mit Tönen steigen auf - den Ton singen (Oktave egal), dann platzt er
 *                              (ohne Mikro: ← → Ton wählen, OK feuern).
 *   8.0.24: 🤫 Leise-Spiel (still sein, bis Franzi schläft) · 🎵 Ton halten (Ballon aufblasen) · 📣 Lauter-Leiser (im
 *           Zielbereich bleiben) · 🎚️ Mikro testen (Pegel und Tonhöhe live - zeigt, ob das Mikro hört).
 *
 * Ohne Mikro geht beides auch mit den Pfeilen (Grundsatz 3): Möwe mit ↑ ↓, beim Drachen öffnet er ab und zu ein Auge -
 * wer dann einen Schritt macht, weckt ihn. Das Mikro misst nur Tonhöhe und Pegel, nichts wird aufgenommen.
 * Beide Spiele sind während des Spielens still (sonst hört das Mikro den Fernseher). Zeichnen höchstens 30-mal je Sekunde.
 */
import { el, stufe } from "../gemeinsam.js";
import { kopf, ton, menue, takt, canvasScharf, konfetti } from "./kern.js";
import { stimmHz } from "./stimme.js";
import { pstSpiel } from "./franzi-mini.js";                 /* 8.0.122 */
import { naechsterTon } from "./bass.js";
import { mikroOeffnen, einmessen, einsatzHoerer } from "./mikro.js";
import { klatschTrommel, pusteblume, echoHoehle, franziRakete, tierQuiz } from "./mikrospiele.js";   /* 8.0.124, 8.0.132 */

const RUNDE_S = 60;

/* 8.0.5: Das Mikro hört viel besser hin:
   - Verstärkung (×4) vor der Auswertung - leise USB-Mikros kamen vorher kaum über die Schwellen
   - „laut“ ist relativ: der Grundpegel des Zimmers wird laufend gemessen (Rauschen zählt nicht), 1 = so laut wie zuletzt
     am lautesten (sinkt langsam wieder) - so passt es zu jedem Mikro und jeder Stimme
   - der Tonbereich wächst mit: bequem eine Oktave um die Stimme des Kindes, tiefer/höher gesungen erweitert ihn */
/* 8.0.102: gemeinsames Mikro (mikro.js) - startet mit der eingemessenen Stille/Sprechlautstärke */
const mikro = mikroOeffnen;

/* ------------------------------------------------------------ Möwenflug */
function moewenflug(box, inhalt, punkte, hilfe, mik, fertig) {
  const B = Math.min(1200, Math.round(innerWidth * 0.86)), H = Math.round(B * 0.5);
  const canvas = el("canvas", { class: "spielfeld" });
  inhalt.replaceChildren(canvas);
  const g = canvasScharf(canvas, B, H);
  const z = { y: H * 0.5, ziel: H * 0.5, fische: 0, herzen: 3, dinge: [], rest: RUNDE_S * 30, takt: 0, taste: 0, wellen: 0 };
  hilfe.textContent = mik ? "Hoch singen = hoch fliegen · leise = sinken · ↑ ↓ geht auch · STOP Ende" : "↑ ↓ fliegen · STOP Ende (ohne Mikro)";
  const MEER = H * 0.82;
  function logik() {
    z.takt++;
    if (mik && z.takt % 3 === 0) {
      const { laut, hz } = mik.lies();
      if (hz && laut > 0.08 && hz > 90 && hz < 1100) {
        /* 8.0.5: im eigenen Bereich des Kindes (startet bei einer Oktave, wächst mit) - vorher feste 150-600 Hz (2 Oktaven) */
        const t = mik.hoehe(hz);
        z.ziel = MEER - 30 - t * (MEER - 70);
      } else if (!z.taste) z.ziel = Math.min(MEER - 25, z.ziel + 2.2);            /* still: langsam zum Wasser gleiten */
    }
    if (z.taste) { z.ziel = Math.max(40, Math.min(MEER - 25, z.ziel + z.taste * 9)); }
    z.y += (z.ziel - z.y) * 0.18;
    z.wellen = (z.wellen + 2) % 80;
    if (z.takt % 38 === 0) {
      const sturm = Math.random() < 0.35;
      z.dinge.push({ x: B + 40, y: 60 + Math.random() * (MEER - 120), art: sturm ? "wolke" : "fisch" });
    }
    for (const d of z.dinge) {
      d.x -= 5;
      if (!d.weg && Math.abs(d.x - B * 0.22) < 34 && Math.abs(d.y - z.y) < (d.art === "wolke" ? 40 : 30)) {
        d.weg = true;
        if (d.art === "fisch") z.fische++; else z.herzen--;
      }
    }
    z.dinge = z.dinge.filter((d) => d.x > -60 && !d.weg);
    punkte.textContent = `🐟 ${z.fische} · ${"❤️".repeat(Math.max(0, z.herzen))} · ⏱ ${Math.ceil(z.rest / 30)}`;
    if (--z.rest <= 0 || z.herzen <= 0) fertig(`🐟 ${z.fische} Fische gefangen!`, z.fische);
  }
  /* 6.9.28: Himmel, Küste und Meer einmal vorzeichnen; Wolken ziehen langsamer (Parallax); „hoch“: Segelboot, mehr Glitzer */
  const hoch = stufe() === "hoch";
  const grund = document.createElement("canvas"); grund.width = B; grund.height = H;
  { const h = grund.getContext("2d");
    const hi = h.createLinearGradient(0, 0, 0, MEER); hi.addColorStop(0, "#6fb8f0"); hi.addColorStop(1, "#e2f4ff");
    h.fillStyle = hi; h.fillRect(0, 0, B, MEER);
    const so = h.createRadialGradient(B * 0.82, H * 0.2, 0, B * 0.82, H * 0.2, H * 0.22);
    so.addColorStop(0, "rgba(255,250,210,1)"); so.addColorStop(0.25, "rgba(255,236,150,.9)"); so.addColorStop(1, "rgba(255,236,150,0)");
    h.fillStyle = so; h.fillRect(0, 0, B, MEER);
    h.fillStyle = "#9cc6a8"; h.beginPath(); h.moveTo(0, MEER);                       /* ferne Küste */
    for (let x = 0; x <= B * 0.45; x += 10) {
      const auslauf = Math.max(0, Math.min(1, (B * 0.45 - x) / (B * 0.08)));      /* läuft am Ende sanft ins Meer aus */
      h.lineTo(x, MEER - (14 + Math.sin(x / 60) * 6 + (x < B * 0.2 ? 10 : 0)) * auslauf);
    }
    h.lineTo(B * 0.45, MEER); h.fill();
    h.fillStyle = "#f4f4f0"; h.fillRect(B * 0.33, MEER - 52, 9, 34); h.fillStyle = "#d6403c"; h.fillRect(B * 0.33, MEER - 40, 9, 7); h.fillRect(B * 0.33 - 2, MEER - 56, 13, 6);
    const me = h.createLinearGradient(0, MEER, 0, H); me.addColorStop(0, "#3a8ccc"); me.addColorStop(1, "#1d5d96");
    h.fillStyle = me; h.fillRect(0, MEER, B, H - MEER); }
  const wolkenband = document.createElement("canvas"); wolkenband.width = B; wolkenband.height = Math.round(MEER * 0.6);
  { const w = wolkenband.getContext("2d"); w.fillStyle = "rgba(255,255,255,.85)";
    for (const [x, y, r] of [[0.12, 0.35, 26], [0.45, 0.2, 34], [0.78, 0.45, 22]]) {
      const cx = x * B, cy = y * wolkenband.height;
      w.beginPath(); w.ellipse(cx, cy, r * 2.4, r * 0.8, 0, 0, Math.PI * 2); w.arc(cx - r, cy - r * 0.4, r, 0, Math.PI * 2); w.arc(cx + r * 0.6, cy - r * 0.6, r * 1.2, 0, Math.PI * 2); w.fill();
    } }
  function zeichne() {
    g.drawImage(grund, 0, 0);
    const wx = -((z.takt * 0.8) % B);
    g.drawImage(wolkenband, wx, 0); g.drawImage(wolkenband, wx + B, 0);
    if (hoch) {                                                                    /* Segelboot weit draußen */
      const bx = B - ((z.takt * 0.4) % (B + 120)), by = MEER - 4;
      g.fillStyle = "#8b5a3c"; g.beginPath(); g.moveTo(bx - 18, by - 6); g.lineTo(bx + 18, by - 6); g.lineTo(bx + 12, by); g.lineTo(bx - 12, by); g.fill();
      g.fillStyle = "#fff"; g.beginPath(); g.moveTo(bx, by - 8); g.lineTo(bx, by - 40); g.lineTo(bx + 16, by - 10); g.fill();
    }
    g.strokeStyle = "rgba(255,255,255,.5)"; g.lineWidth = 3;
    for (let x = -z.wellen; x < B; x += 80) { g.beginPath(); g.arc(x + 40, MEER + 14, 18, Math.PI * 1.1, Math.PI * 1.9); g.stroke(); }
    g.fillStyle = "rgba(255,255,255,.55)";
    for (let i = 0; i < (hoch ? 26 : 10); i++) {
      const gx = ((i * 197 - z.takt * 3) % B + B) % B, gy = MEER + 24 + ((i * 37) % Math.max(1, Math.round(H - MEER - 30)));
      if ((z.takt + i * 7) % 40 < 20) g.fillRect(gx, gy, 10, 2);
    }
    for (const d of z.dinge) {
      if (d.art === "fisch") {
        g.fillStyle = "#ff9f43";
        g.beginPath(); g.ellipse(d.x, d.y, 18, 10, 0, 0, Math.PI * 2); g.fill();
        g.beginPath(); g.moveTo(d.x + 16, d.y); g.lineTo(d.x + 30, d.y - 10); g.lineTo(d.x + 30, d.y + 10); g.fill();
        g.fillStyle = "#ffd07a"; g.fillRect(d.x - 2, d.y - 8, 4, 16); g.fillRect(d.x + 6, d.y - 7, 3, 14);
        g.fillStyle = "#fff"; g.beginPath(); g.arc(d.x - 9, d.y - 2, 3.5, 0, Math.PI * 2); g.fill();
        g.fillStyle = "#1e2a4a"; g.beginPath(); g.arc(d.x - 10, d.y - 2, 1.8, 0, Math.PI * 2); g.fill();
      } else {
        g.fillStyle = "#56607a";
        for (const [dx, dy, r] of [[-22, 4, 20], [0, -8, 26], [24, 4, 20]]) { g.beginPath(); g.arc(d.x + dx, d.y + dy, r, 0, Math.PI * 2); g.fill(); }
        g.strokeStyle = "#2c3346"; g.lineWidth = 2.5;                                  /* grimmiges Gesicht */
        g.beginPath(); g.moveTo(d.x - 12, d.y - 8); g.lineTo(d.x - 4, d.y - 4); g.moveTo(d.x + 12, d.y - 8); g.lineTo(d.x + 4, d.y - 4);
        g.moveTo(d.x - 8, d.y + 10); g.quadraticCurveTo(d.x, d.y + 4, d.x + 8, d.y + 10); g.stroke();
        g.strokeStyle = "#ffd34d"; g.lineWidth = 4;
        g.beginPath(); g.moveTo(d.x, d.y + 18); g.lineTo(d.x - 8, d.y + 34); g.lineTo(d.x + 4, d.y + 34); g.lineTo(d.x - 4, d.y + 50); g.stroke();
      }
    }
    /* Möwe: Körper, gefüllte Flügel mit grauen Spitzen, Schatten auf dem Wasser */
    const x = B * 0.22, schlag = Math.sin(z.takt * 0.35) * 14;
    g.fillStyle = "rgba(0,40,80,.18)"; g.beginPath(); g.ellipse(x, MEER + 10, 26 * (1 - (MEER - z.y) / MEER * 0.6), 5, 0, 0, Math.PI * 2); g.fill();
    for (const [von, bis] of [[-6, -46], [4, 40]]) {
      g.fillStyle = "#ffffff"; g.strokeStyle = "#5b6475"; g.lineWidth = 2.5;
      g.beginPath(); g.moveTo(x + von, z.y - 4); g.quadraticCurveTo(x + (von + bis) / 2, z.y - 26 - schlag, x + bis, z.y - 8 - schlag);
      g.quadraticCurveTo(x + (von + bis) / 2, z.y - 10 - schlag * 0.4, x + von, z.y + 2); g.fill(); g.stroke();
      g.fillStyle = "#8a93a6"; g.beginPath(); g.arc(x + bis, z.y - 8 - schlag, 4, 0, Math.PI * 2); g.fill();
    }
    g.fillStyle = "#fff"; g.strokeStyle = "#5b6475"; g.lineWidth = 3;
    g.beginPath(); g.ellipse(x, z.y, 24, 11, 0, 0, Math.PI * 2); g.fill(); g.stroke();
    g.fillStyle = "#ffb000"; g.beginPath(); g.moveTo(x + 22, z.y - 2); g.lineTo(x + 34, z.y + 1); g.lineTo(x + 22, z.y + 4); g.fill();
    g.fillStyle = "#1e2a4a"; g.beginPath(); g.arc(x + 14, z.y - 3, 2.5, 0, Math.PI * 2); g.fill();
  }
  const steuer = takt(1000 / 30, logik, zeichne);
  return {
    taste(t, losgelassen) {
      if (t === "ArrowUp" || t === "ArrowDown") {
        const richtung = t === "ArrowUp" ? -1 : 1;
        z.taste = losgelassen ? 0 : richtung;
        if (!losgelassen) z.ziel = Math.max(40, Math.min(MEER - 25, z.ziel + richtung * 40));   /* Fernbedienung: kurzer Druck */
        return true;
      }
      return false;
    },
    stopp() { steuer.stopp(); },
  };
}

/* ------------------------------------------------------------ Pst – Franzi schläft (8.0.122: statt des Drachen) */
function pst(box, inhalt, punkte, hilfe, mik, fertig) {
  hilfe.textContent = (mik ? "Leise sein! " : "") + "→ ein Schritt · wenn Franzi sich umdreht: stillhalten · STOP Ende";
  punkte.textContent = "";
  const flaeche = el("div", { class: "fz-spiel pst-stimm" });
  inhalt.replaceChildren(flaeche);
  const s = pstSpiel(flaeche, mik, (e) => fertig(e.versuche === 1 ? "💤 Franzi hat nichts gemerkt – beim ersten Versuch!" : `💤 Zugedeckt nach ${e.versuche} Versuchen!`, 1));
  return { taste: (t, losgelassen) => (losgelassen ? t === "ArrowRight" : s.taste(t)), stopp: () => s.schliesse() };
}

/* ------------------------------------------------------------ Klatsch-Läufer (6.8.1) */
function klatschLaeufer(box, inhalt, punkte, hilfe, mik, fertig) {
  const B = Math.min(1200, Math.round(innerWidth * 0.86)), H = Math.round(B * 0.42);
  const canvas = el("canvas", { class: "spielfeld" });
  inhalt.replaceChildren(canvas);
  const g = canvasScharf(canvas, B, H);
  const BODEN = H * 0.8, X = B * 0.2;
  const z = { y: 0, vy: 0, huerden: [], gesprungen: 0, herzen: 3, rest: RUNDE_S * 30, takt: 0, leiseVorher: true, pause: 0, naechste: 60 };
  hilfe.textContent = (mik ? "Klatschen = springen · " : "") + "OK oder ↑ springt auch · STOP Ende";
  const springen = () => { if (z.y === 0) z.vy = 15; };
  /* 8.0.124: Klatscher aus dem Audio-Faden (schnell und genau); der alte Pegel-Weg nur, wenn das nicht geht */
  let hoerer = null, aus = false;
  if (mik?.ac && mik.knoten) einsatzHoerer(mik.ac, mik.knoten, { aufEinsatz: () => springen(), totzeit_ms: 150 }).then((h) => { if (aus) h?.stopp(); else hoerer = h; });
  function logik() {
    z.takt++;
    if (mik && !hoerer) {
      const { laut } = mik.lies();
      if (z.pause > 0) z.pause--;
      if (laut > 0.55 && z.leiseVorher && z.pause === 0) { springen(); z.pause = 9; }   /* Klatschen: plötzlich laut (relativ) */
      z.leiseVorher = laut < 0.3;
    }
    z.vy -= 0.9; z.y = Math.max(0, z.y + z.vy);
    if (z.y === 0) z.vy = 0;
    if (--z.naechste <= 0) { z.huerden.push({ x: B + 30, h: 34 + Math.random() * 22 }); z.naechste = 55 + Math.random() * 50; }
    for (const h of z.huerden) {
      h.x -= 6.5;
      if (!h.vorbei && h.x < X - 20) { h.vorbei = true; if (!h.getroffen) z.gesprungen++; }
      if (!h.getroffen && Math.abs(h.x - X) < 24 && z.y < h.h - 6) { h.getroffen = true; z.herzen--; }
    }
    z.huerden = z.huerden.filter((h) => h.x > -40);
    punkte.textContent = `🏅 ${z.gesprungen} · ${"❤️".repeat(Math.max(0, z.herzen))} · ⏱ ${Math.ceil(z.rest / 30)}`;
    if (--z.rest <= 0 || z.herzen <= 0) fertig(`🏅 ${z.gesprungen} Hürden übersprungen!`, z.gesprungen);
  }
  /* 6.9.30: Laufstrecke - Himmel mit Hügeln und Wolken (zieht langsamer), Laufbahn mit Linien; einmal vorgezeichnet */
  const hinten = document.createElement("canvas"); hinten.width = B; hinten.height = BODEN;
  { const h = hinten.getContext("2d");
    const v = h.createLinearGradient(0, 0, 0, BODEN); v.addColorStop(0, "#8fd3ff"); v.addColorStop(1, "#e6f7ff");
    h.fillStyle = v; h.fillRect(0, 0, B, BODEN);
    h.fillStyle = "#a9dcae"; h.beginPath(); h.moveTo(0, BODEN);
    for (let x = 0; x <= B; x += 10) h.lineTo(x, BODEN - 40 - Math.sin(x / B * Math.PI * 4) * 16); h.lineTo(B, BODEN); h.fill();
    h.fillStyle = "rgba(255,255,255,.9)";
    for (const [x, y, r] of [[0.15, 0.25, 18], [0.55, 0.15, 24], [0.85, 0.32, 16]]) {
      h.beginPath(); h.ellipse(x * B, y * BODEN, r * 2.2, r * 0.8, 0, 0, Math.PI * 2); h.arc(x * B - r, y * BODEN - r * 0.4, r, 0, Math.PI * 2); h.arc(x * B + r * 0.6, y * BODEN - r * 0.6, r * 1.1, 0, Math.PI * 2); h.fill();
    } }
  function zeichne() {
    const hx = -((z.takt * 1.2) % B);
    g.drawImage(hinten, hx, 0); g.drawImage(hinten, hx + B, 0);
    g.fillStyle = "#d9734a"; g.fillRect(0, BODEN, B, H - BODEN);                         /* Laufbahn */
    g.fillStyle = "#5bbf6a"; g.fillRect(0, H - 14, B, 14);
    g.fillStyle = "rgba(255,255,255,.75)"; g.fillRect(0, BODEN + 4, B, 3);
    for (let x = -((z.takt * 6.5) % 60); x < B; x += 60) g.fillRect(x, BODEN + (H - BODEN) * 0.5, 30, 4);
    for (const h of z.huerden) {                                                     /* Hürde mit Füßen und Streifen */
      const farbe = h.getroffen ? "#9aa" : "#e8603f";
      g.fillStyle = "#6b5a4a"; g.fillRect(h.x - 16, BODEN - h.h, 4, h.h); g.fillRect(h.x + 12, BODEN - h.h, 4, h.h);
      g.fillRect(h.x - 22, BODEN - 4, 14, 4); g.fillRect(h.x + 8, BODEN - 4, 14, 4);
      g.fillStyle = farbe; g.fillRect(h.x - 18, BODEN - h.h, 36, 12);
      g.fillStyle = "#fff"; g.fillRect(h.x - 8, BODEN - h.h, 8, 12); g.fillRect(h.x + 8, BODEN - h.h, 6, 12);
    }
    const y = BODEN - z.y, bein = z.y > 0 ? 0 : Math.sin(z.takt * 0.6) * 6;
    g.fillStyle = "rgba(0,0,0,.2)"; g.beginPath(); g.ellipse(X, BODEN + 2, 26 - Math.min(14, z.y * 0.1), 5, 0, 0, Math.PI * 2); g.fill();
    g.strokeStyle = "#3b4566"; g.lineWidth = 3; g.beginPath(); g.moveTo(X - 8, y - 56); g.lineTo(X - 14, y - 70); g.moveTo(X + 8, y - 56); g.lineTo(X + 16, y - 68); g.stroke();
    g.fillStyle = "#ffd54f"; g.beginPath(); g.arc(X - 14, y - 70, 4, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#7fdcaa"; g.beginPath(); g.arc(X + 16, y - 68, 4, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#c94f35"; g.fillRect(X - 16 + bein, y - 10, 10, 10); g.fillRect(X + 6 - bein, y - 10, 10, 10);
    g.fillStyle = "#ff7a59"; g.beginPath(); g.roundRect(X - 24, y - 56, 48, 46, 10); g.fill();
    g.fillStyle = "#ff9472"; g.beginPath(); g.roundRect(X - 24, y - 56, 48, 18, [10, 10, 0, 0]); g.fill();
    g.fillStyle = "#1e2a4a"; g.beginPath(); g.roundRect(X - 17, y - 49, 34, 30, 7); g.fill();
    g.fillStyle = "#fff"; g.fillRect(X - 10, y - 41, 5, 7); g.fillRect(X + 5, y - 41, 5, 7);
    g.strokeStyle = "#fff"; g.lineWidth = 2; g.beginPath(); g.arc(X, y - 30, 6, 0.2, Math.PI - 0.2); g.stroke();
  }
  const steuer = takt(1000 / 30, logik, zeichne);
  return {
    taste(t, losgelassen) {
      if (losgelassen) return false;
      if (t === "Enter" || t === " " || t === "ArrowUp") { springen(); return true; }
      return t === "ArrowDown" || t === "ArrowLeft" || t === "ArrowRight";
    },
    stopp() { aus = true; hoerer?.stopp(); steuer.stopp(); },
  };
}

/* ------------------------------------------------------------ Ton-Kanone (6.8.1) */
const KANONE_TOENE = [["C", "#ff6b6b"], ["D", "#ffa94d"], ["E", "#ffd43b"], ["F", "#69db7c"], ["G", "#4dabf7"]];
const TON_ANZEIGE = { C: "C", D: "D", E: "E", F: "F", G: "G" };
function tonKanone(box, inhalt, punkte, hilfe, mik, fertig) {
  const B = Math.min(1200, Math.round(innerWidth * 0.86)), H = Math.round(B * 0.5);
  const canvas = el("canvas", { class: "spielfeld" });
  inhalt.replaceChildren(canvas);
  const g = canvasScharf(canvas, B, H);
  const spalte = (i) => B * (0.14 + i * 0.18);
  const z = { ballons: [], geplatzt: 0, wahl: 2, gehoert: null, gleich: 0, rest: RUNDE_S * 30, takt: 0, naechster: 20, knall: [] };
  hilfe.textContent = (mik ? "Sing den Ton des untersten Ballons · " : "") + "← → Ton · OK feuern · STOP Ende";
  function platzen(name) {
    const i = KANONE_TOENE.findIndex(([n]) => n === name);
    const kandidaten = z.ballons.filter((b) => b.ton === i && !b.weg && b.y < H - 70).sort((a, b) => b.y - a.y);   /* nur sichtbare */
    if (!kandidaten.length) return false;
    const b = kandidaten[0];
    b.weg = true; z.geplatzt++;
    z.knall.push({ x: spalte(b.ton), y: b.y, t: 12 });
    return true;
  }
  function logik() {
    z.takt++;
    if (mik && z.takt % 3 === 0) {
      const { laut, hz } = mik.lies();
      const name = hz && laut > 0.08 ? naechsterTon(hz).name : null;
      if (name && name === z.gehoert) z.gleich++; else { z.gehoert = name; z.gleich = 0; }
      if (name && TON_ANZEIGE[name] && z.gleich === 4) { platzen(name); z.gleich = 0; }    /* ~1/3 Sekunde halten */
    }
    if (--z.naechster <= 0) { z.ballons.push({ ton: Math.floor(Math.random() * 5), y: H + 40, v: 1.1 + Math.random() * 0.6 }); z.naechster = 50 + Math.random() * 40; }
    for (const b of z.ballons) b.y -= b.v;
    z.ballons = z.ballons.filter((b) => !b.weg && b.y > -60);
    for (const k of z.knall) k.t--;
    z.knall = z.knall.filter((k) => k.t > 0);
    punkte.textContent = `🎈 ${z.geplatzt} · ⏱ ${Math.ceil(z.rest / 30)}` + (z.gehoert ? ` · 🎤 ${z.gehoert}` : "");
    if (--z.rest <= 0) fertig(`🎈 ${z.geplatzt} Ballons geplatzt!`, z.geplatzt);
  }
  /* 6.9.29: Abendhimmel mit Sternen und Hügeln einmal vorzeichnen */
  const hoch = stufe() === "hoch";
  const himmel = document.createElement("canvas"); himmel.width = B; himmel.height = H;
  { const h = himmel.getContext("2d");
    const v = h.createLinearGradient(0, 0, 0, H); v.addColorStop(0, "#1a2350"); v.addColorStop(0.7, "#4a3f86"); v.addColorStop(1, "#7a5a9a");
    h.fillStyle = v; h.fillRect(0, 0, B, H);
    for (let i = 0; i < 70; i++) { h.fillStyle = `rgba(255,255,255,${(0.2 + (i % 5) * 0.12).toFixed(2)})`; h.fillRect((i * 173) % B, (i * 97) % (H * 0.7), 2, 2); }
    h.fillStyle = "#2d2a5a"; h.beginPath(); h.moveTo(0, H);
    for (let x = 0; x <= B; x += 20) h.lineTo(x, H - 60 - Math.sin(x / B * Math.PI * 3) * 18); h.lineTo(B, H); h.fill(); }
  function zeichne() {
    g.drawImage(himmel, 0, 0);
    g.textAlign = "center"; g.textBaseline = "middle";
    for (const b of z.ballons) {
      const [name, farbe] = KANONE_TOENE[b.ton], x = spalte(b.ton) + (hoch ? Math.sin(b.y * 0.03 + b.ton) * 6 : 0);
      g.strokeStyle = "rgba(255,255,255,.5)"; g.lineWidth = 2;
      g.beginPath(); g.moveTo(x, b.y + 34); g.quadraticCurveTo(x - 6, b.y + 52, x, b.y + 70); g.stroke();
      g.fillStyle = farbe; g.beginPath(); g.ellipse(x, b.y, 28, 34, 0, 0, Math.PI * 2); g.fill();
      g.beginPath(); g.moveTo(x - 5, b.y + 33); g.lineTo(x + 5, b.y + 33); g.lineTo(x, b.y + 39); g.fill();
      g.fillStyle = "rgba(255,255,255,.45)"; g.beginPath(); g.ellipse(x - 10, b.y - 14, 6, 10, -0.4, 0, Math.PI * 2); g.fill();
      g.fillStyle = "#1e2a4a"; g.font = "bold 30px sans-serif"; g.fillText(name, x, b.y);
    }
    for (const k of z.knall) {
      g.strokeStyle = `rgba(255,255,255,${k.t / 12})`; g.lineWidth = 4;
      for (let a = 0; a < 8; a++) {
        const w = a * Math.PI / 4, r1 = 20 + (12 - k.t) * 3, r2 = r1 + 14;
        g.beginPath(); g.moveTo(k.x + Math.cos(w) * r1, k.y + Math.sin(w) * r1); g.lineTo(k.x + Math.cos(w) * r2, k.y + Math.sin(w) * r2); g.stroke();
      }
    }
    /* Kanone unter der gewählten Spalte, Tonleiste unten */
    KANONE_TOENE.forEach(([name, farbe], i) => {                 /* Tasten wie beim Klavier */
      g.fillStyle = i === z.wahl ? farbe : "#f4f1ea";
      g.beginPath(); g.roundRect(spalte(i) - 40, H - 36, 80, 32, [4, 4, 10, 10]); g.fill();
      g.fillStyle = "rgba(0,0,0,.15)"; g.fillRect(spalte(i) - 40, H - 8, 80, 4);
      g.fillStyle = "#1e2a4a"; g.font = "bold 20px sans-serif"; g.fillText(name, spalte(i), H - 20);
    });
    const kx = spalte(z.wahl);                                    /* Kanone: Rohr mit Ring und Rädchen */
    g.fillStyle = "#5b6680"; g.beginPath(); g.roundRect(kx - 12, H - 74, 24, 40, 8); g.fill();
    g.fillStyle = "#8a97b4"; g.fillRect(kx - 14, H - 78, 28, 8);
    g.fillStyle = "#3b4566"; g.beginPath(); g.arc(kx - 16, H - 40, 8, 0, Math.PI * 2); g.arc(kx + 16, H - 40, 8, 0, Math.PI * 2); g.fill();
  }
  const steuer = takt(1000 / 30, logik, zeichne);
  return {
    taste(t, losgelassen) {
      if (losgelassen) return false;
      if (t === "ArrowLeft" || t === "ArrowRight") { z.wahl = (z.wahl + (t === "ArrowLeft" ? 4 : 1)) % 5; return true; }
      if (t === "Enter" || t === " ") { platzen(KANONE_TOENE[z.wahl][0]); return true; }
      return t === "ArrowUp" || t === "ArrowDown";
    },
    stopp() { steuer.stopp(); },
  };
}

/* ------------------------------------------------------------ 8.0.24: Mikro-Test und drei neue Spiele */
const TON_NAMEN = ["C", "Cis", "D", "Dis", "E", "F", "Fis", "G", "Gis", "A", "B", "H"];
const tonName = (hz) => TON_NAMEN[((Math.round(12 * Math.log2(hz / 440)) + 69) % 12 + 12) % 12];
function feld(inhalt, hoehe = 0.45) {
  const B = Math.min(1200, Math.round(innerWidth * 0.86)), H = Math.round(B * hoehe);
  const canvas = el("canvas", { class: "spielfeld" });
  inhalt.replaceChildren(canvas);
  return { B, H, g: canvasScharf(canvas, B, H) };
}

/** 🎚️ Mikro-Test: zeigt Pegel, Grundrauschen, Tonhöhe und den eigenen Tonbereich - damit man sieht, ob das Mikro hört */
function mikroTest(box, inhalt, punkte, hilfe, mik, fertig) {
  if (!mik) { inhalt.replaceChildren(el("p", { class: "punkte", text: "🎤 Kein Mikro gefunden. Steckt das USB-Mikro am Fernseher? Danach das Spiel neu öffnen." })); return { taste: () => false, stopp() {} }; }
  const { B, H, g } = feld(inhalt, 0.4);
  const verlauf = [];
  const steuer = takt(1000 / 30, () => {
    const w = mik.lies();
    verlauf.push(w); if (verlauf.length > 180) verlauf.shift();
    punkte.textContent = w.hz ? `🎵 ${Math.round(w.hz)} Hz · ${tonName(w.hz)} · Bereich ${Math.round(mik.bereich.tief)}–${Math.round(mik.bereich.hoch)} Hz` : `🔊 Pegel ${Math.round(w.laut * 100)} %`;
  }, () => {
    g.fillStyle = "#101826"; g.fillRect(0, 0, B, H);
    const last = verlauf.at(-1) || { laut: 0 };
    g.fillStyle = "#1f2a40"; g.fillRect(40, H - 60, B - 80, 30);
    g.fillStyle = last.laut > 0.7 ? "#ff7a59" : last.laut > 0.3 ? "#ffd34d" : "#5fd38a"; g.fillRect(40, H - 60, (B - 80) * last.laut, 30);
    g.fillStyle = "#e8edf5"; g.font = "bold 18px sans-serif"; g.fillText("Lautstärke", 40, H - 70);
    g.strokeStyle = "#7fb0ff"; g.lineWidth = 3; g.beginPath();
    verlauf.forEach((v, i) => { const x = 40 + i * (B - 80) / 180, y = H - 100 - v.laut * (H - 160); i ? g.lineTo(x, y) : g.moveTo(x, y); });
    g.stroke();
    g.fillStyle = "#ffd34d";
    verlauf.forEach((v, i) => { if (v.hz) { const x = 40 + i * (B - 80) / 180, y = H - 100 - mik.hoehe(v.hz) * (H - 160); g.fillRect(x - 2, y - 2, 4, 4); } });
    g.fillStyle = "#9aa6b8"; g.font = "16px sans-serif"; g.fillText("blau = Lautstärke · gelb = Tonhöhe (im eigenen Bereich)", 40, 30);
  });
  /* 8.0.102: OK = einmessen (2 s still, 3 s sprechen) - gilt dann für alle Stimm-Spiele, Vorlesen und Nachsprechen */
  let misst = false;
  const m0 = mik.messung || {};
  hilfe.textContent = "Sprich, sing oder klatsch · OK einmessen · STOP zurück" + (m0.zeit ? ` · eingemessen ${m0.zeit.slice(8, 10)}.${m0.zeit.slice(5, 7)}.` : " · noch nicht eingemessen");
  return { taste(t) {
    if ((t !== "Enter" && t !== " ") || misst) return false;
    misst = true;
    einmessen(mik, (text, anteil) => { hilfe.textContent = `${text} ${Math.round(anteil * 100)} %`; })
      .then(() => { ton("sieg"); hilfe.textContent = "✔ Eingemessen – alle Stimm-Spiele hören jetzt genauer hin · STOP zurück"; })
      .catch((f) => { ton("fehler"); hilfe.textContent = "⚠ " + f.message + " · OK nochmal"; })
      .finally(() => { misst = false; });
    return true;
  }, stopp: () => steuer.stopp() };
}

const EBENEN = {};
const FRANZI_EBENE = (n) => EBENEN[n] || (EBENEN[n] = Object.assign(new Image(), { src: `/bilder/franzi/${n}.png` }));
/** 🤫 Leise-Spiel: Franzi will einschlafen. Je stiller es ist, desto schneller füllt sich der Mond (ohne Mikro: keine Taste drücken). */
function leiseSpiel(box, inhalt, punkte, hilfe, mik, fertig) {
  const { B, H, g } = feld(inhalt, 0.45);
  const ZIEL = 100;
  const z = { mond: 0, takt: 0, aus: false, stoerung: 0 };
  hilfe.textContent = mik ? "Pssst … ganz leise sein, bis Franzi schläft · STOP Ende" : "Keine Taste drücken, bis Franzi schläft · STOP Ende";
  const steuer = takt(1000 / 30, () => {
    z.takt++;
    const laut = mik ? mik.lies().laut : 0;
    if (laut > 0.25) { z.mond = Math.max(0, z.mond - laut * 2.5); z.stoerung = 20; } else z.mond += mik ? 0.12 : 0.18;
    if (z.stoerung) z.stoerung--;
    punkte.textContent = z.stoerung ? "😳 Huch, zu laut!" : `🌙 ${Math.round(z.mond)} %`;
    if (z.mond >= ZIEL && !z.aus) { z.aus = true; setTimeout(() => fertig("😴 Franzi schläft – so leise warst du!", 1), 600); }
  }, () => {
    const t = Math.min(1, z.mond / ZIEL);
    const v = g.createLinearGradient(0, 0, 0, H); v.addColorStop(0, `rgb(${Math.round(70 - 55 * t)},${Math.round(110 - 85 * t)},${Math.round(190 - 120 * t)})`); v.addColorStop(1, "#0b1020");
    g.fillStyle = v; g.fillRect(0, 0, B, H);
    for (let i = 0; i < 40 * t; i++) { g.fillStyle = "rgba(255,255,255,.7)"; g.fillRect((i * 97) % B, (i * 53) % (H * 0.6), 2, 2); }
    g.fillStyle = "#fff6c8"; g.beginPath(); g.arc(B * 0.8, H * 0.25, 46, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * t); g.lineTo(B * 0.8, H * 0.25); g.fill();
    g.strokeStyle = "rgba(255,246,200,.5)"; g.lineWidth = 3; g.beginPath(); g.arc(B * 0.8, H * 0.25, 46, 0, Math.PI * 2); g.stroke();
    /* Franzi aus ihren Ebenen: Augen offen → müde → zu, erschrocken bei Lärm */
    const augen = t >= 1 ? "zu" : z.stoerung ? "gross" : t > 0.6 ? "muede" : "offen", mund = z.stoerung ? "staunen" : t > 0.6 ? "klein" : "laecheln";
    const fg = H * 0.8, fx = B * 0.35 - fg / 2, fy = H * 0.18 + Math.sin(z.takt / 25) * 3;
    for (const n of ["arm-rechts-unten-grau", "arm-links-unten-grau", "koerper-grau", "augen-" + augen, "mund-" + mund]) {
      const b = FRANZI_EBENE(n); if (b.complete && b.naturalWidth) g.drawImage(b, fx, fy, fg, fg);
    }
    if (t > 0.6) { g.font = "bold 34px sans-serif"; g.fillStyle = "rgba(255,255,255,.8)"; g.textAlign = "center"; g.fillText("z", B * 0.47, H * 0.3 - (z.takt % 60) / 2); g.fillText("z", B * 0.5, H * 0.22 - ((z.takt + 30) % 60) / 2); }
  });
  return { taste(t) { if (!mik && !["Escape", "Backspace"].includes(t)) { z.mond = Math.max(0, z.mond - 15); z.stoerung = 15; } return true; }, stopp: () => steuer.stopp() };
}

/** 🎵 Ton halten: einen Ton gleichmäßig singen - solange er ruhig bleibt, bläst sich der Ballon auf (5 Ballons). */
function tonHalten(box, inhalt, punkte, hilfe, mik, fertig) {
  if (!mik) { inhalt.replaceChildren(el("p", { class: "punkte", text: "🎤 Dieses Spiel braucht das Mikro am Fernseher." })); return { taste: () => false, stopp() {} }; }
  const { B, H, g } = feld(inhalt, 0.45);
  const z = { ballon: 0, fertigB: 0, letzter: null, ruhig: 0, platzt: 0, takt: 0, aus: false };
  hilfe.textContent = "Einen Ton singen und halten (aaaaa …) · STOP Ende";
  const steuer = takt(1000 / 30, () => {
    z.takt++;
    const { hz, laut } = mik.lies();
    const halbton = hz ? 12 * Math.log2(hz / 440) : null;
    if (halbton !== null && laut > 0.1 && (z.letzter === null || Math.abs(halbton - z.letzter) < 1.2)) { z.ruhig++; z.ballon += 0.9; z.letzter = z.letzter === null ? halbton : z.letzter * 0.9 + halbton * 0.1; }
    else { z.ruhig = 0; z.letzter = halbton !== null && laut > 0.1 ? halbton : null; z.ballon = Math.max(0, z.ballon - 0.6); }
    if (z.ballon >= 100) { z.fertigB++; z.ballon = 0; z.platzt = 20; ton("punkt"); }
    if (z.platzt) z.platzt--;
    punkte.textContent = `🎈 ${z.fertigB} / 5` + (hz && laut > 0.1 ? ` · ${tonName(hz)}` : "");
    if (z.fertigB >= 5 && !z.aus) { z.aus = true; setTimeout(() => fertig("🎉 Fünf Ballons – du kannst Töne halten!", 1), 500); }
  }, () => {
    g.fillStyle = "#cfefff"; g.fillRect(0, 0, B, H);
    g.fillStyle = "#8fd18f"; g.fillRect(0, H * 0.85, B, H * 0.15);
    for (let i = 0; i < z.fertigB; i++) { g.font = "40px \"FF Emoji\", sans-serif"; g.fillStyle = "#000"; g.fillText("🎈", 40 + i * 50, 50 + Math.sin(z.takt / 15 + i) * 5); }
    const r = 20 + z.ballon * 1.1, x = B / 2, y = H * 0.55 - z.ballon * 0.6;
    if (z.platzt) { g.fillStyle = "#ff7a59"; g.font = "bold 50px sans-serif"; g.textAlign = "center"; g.fillText("PLOPP!", x, H / 2); g.textAlign = "left"; return; }
    g.strokeStyle = "#555"; g.lineWidth = 2; g.beginPath(); g.moveTo(x, y + r); g.lineTo(x, H * 0.85); g.stroke();
    g.fillStyle = z.ruhig > 5 ? "#ff5c8a" : "#ff9db8"; g.beginPath(); g.ellipse(x, y, r * 0.85, r, 0, 0, Math.PI * 2); g.fill();
    g.fillStyle = "rgba(255,255,255,.5)"; g.beginPath(); g.ellipse(x - r * 0.3, y - r * 0.4, r * 0.15, r * 0.25, -0.5, 0, Math.PI * 2); g.fill();
  });
  return { taste: () => false, stopp: () => steuer.stopp() };
}

/** 📣 Lauter-Leiser: Ein Zielbereich wandert hoch und runter - die Stimme (Lautstärke) soll darin bleiben (ohne Mikro: ↑ ↓). */
function lauterLeiser(box, inhalt, punkte, hilfe, mik, fertig) {
  const { B, H, g } = feld(inhalt, 0.45);
  const z = { wert: 0, ziel: 0.5, punkte: 0, takt: 0, aus: false, ende: performance.now() + 45000 };
  hilfe.textContent = (mik ? "Lauter und leiser summen – im grünen Bereich bleiben" : "↑ ↓ den Punkt im grünen Bereich halten") + " · STOP Ende";
  const steuer = takt(1000 / 30, () => {
    z.takt++;
    if (mik) z.wert = z.wert * 0.7 + mik.lies().laut * 0.3; else z.wert = Math.max(0, z.wert - 0.004);
    z.ziel = 0.5 + Math.sin(z.takt / 70) * 0.32 + Math.sin(z.takt / 23) * 0.06;
    if (Math.abs(z.wert - z.ziel) < 0.12) z.punkte++;
    const rest = Math.max(0, Math.ceil((z.ende - performance.now()) / 1000));
    punkte.textContent = `⭐ ${Math.floor(z.punkte / 30)} · ${rest} s`;
    if (!rest && !z.aus) { z.aus = true; const p = Math.floor(z.punkte / 30); fertig(`📣 ${p} Sekunden im grünen Bereich!`, p >= 20 ? 1 : 0); }
  }, () => {
    g.fillStyle = "#16203a"; g.fillRect(0, 0, B, H);
    const yz = H - 20 - z.ziel * (H - 40), hz = 0.24 * (H - 40);
    g.fillStyle = "rgba(95,211,138,.35)"; g.fillRect(B * 0.3, yz - hz / 2, B * 0.4, hz);
    const yw = H - 20 - Math.min(1, z.wert) * (H - 40);
    g.fillStyle = Math.abs(z.wert - z.ziel) < 0.12 ? "#5fd38a" : "#ffd34d";
    g.beginPath(); g.arc(B / 2, yw, 22, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#9aa6b8"; g.font = "16px sans-serif"; g.fillText("laut", 20, 30); g.fillText("leise", 20, H - 16);
  });
  return { taste(t) { if (!mik && (t === "ArrowUp" || t === "ArrowDown")) { z.wert = Math.max(0, Math.min(1, z.wert + (t === "ArrowUp" ? 0.08 : -0.08))); return true; } return t !== "Escape" && t !== "Backspace"; },
           stopp: () => steuer.stopp() };
}

export default {
  symbol: "🎤",
  oeffne(box, api) {
    const { inhalt, punkte, hilfe } = kopf(box, "🎤 Stimm-Spiele", "← → wählen · OK starten · STOP zurück");
    let mik = null, spiel = null, auswahl = null;
    const losgelassen = (e) => spiel?.taste(e.key, true);
    window.addEventListener("keyup", losgelassen);

    /* 8.0.55: Menü als große Karten (Symbol, Name, was man tut) im Raster; ← → ↑ ↓ wählen, OK startet */
    const SPIELE = [
      ["🐦", "Möwenflug", "Hoch singen = hoch fliegen", moewenflug], ["😴", "Pst – Franzi schläft", "Ganz leise zudecken", pst],
      ["👏", "Klatsch-Läufer", "Klatschen = springen", klatschLaeufer], ["🎈", "Ton-Kanone", "Den richtigen Ton treffen", tonKanone],
      ["🤫", "Leise-Spiel", "Wer bleibt am längsten still?", leiseSpiel], ["🎵", "Ton halten", "Einen Ton lange singen", tonHalten],
      ["📣", "Lauter-Leiser", "Laut und leise wie verlangt", lauterLeiser], ["🥁", "Klatsch-Trommel", "Im Takt klatschen", klatschTrommel],
      ["🌼", "Pusteblume", "Pusten, bis alles fliegt", pusteblume], ["🦇", "Echo-Höhle", "Rufen – die Höhle antwortet", echoHoehle],
      ["🚀", "Franzi-Rakete", "Laut = hoch, Sterne sammeln", franziRakete], ["🐮", "Tier-Stimmen", "Mach die Tiere nach", tierQuiz],
      ["🎚️", "Mikro testen", "Hört mich das Mikro?", mikroTest]];   /* 8.0.124: drei neue Mikro-Spiele */
    const SPALTEN = 4;
    let wahl = 0;
    function menueZeigen(text = "Welches Spiel?") {
      spiel?.stopp(); spiel = null; pegelAus();
      hilfe.textContent = "← → ↑ ↓ wählen · OK starten · STOP zurück";
      punkte.textContent = "";
      const karten = SPIELE.map(([sym, name, was], i) => el("div", { class: "sp-karte" + (i === wahl ? " gewaehlt" : "") },
        el("span", { class: "sp-symbol", text: sym }), el("b", { text: name }), el("small", { text: was })));
      inhalt.replaceChildren(el("div", { class: "sp-menue" },
        el("p", { class: "punkte", text }),
        el("p", { class: "sp-mikro" + (mik ? " an" : ""), text: mik ? "🎤 Mikro bereit – es hört nur zu, nichts wird aufgenommen." : "Ohne Mikro – du spielst mit den Pfeiltasten." }),
        el("div", { class: "sp-raster" }, ...karten)));
      auswahl = { taste(t) {
        const n = SPIELE.length;
        if (t === "ArrowLeft" || t === "ArrowRight") wahl = (wahl + (t === "ArrowLeft" ? n - 1 : 1)) % n;
        else if (t === "ArrowUp" || t === "ArrowDown") wahl = (wahl + (t === "ArrowUp" ? n - SPALTEN : SPALTEN)) % n;
        else if (t === "Enter" || t === " ") { starte(SPIELE[wahl][3]); return true; }
        else return true;
        ton("bewegen");
        karten.forEach((k, i) => k.classList.toggle("gewaehlt", i === wahl));
        return true;
      } };
    }
    /* 8.0.55: Pegel-Anzeige am Rand, solange ein Spiel läuft - das Kind sieht, ob das Mikro es hört */
    const pegelBalken = el("div", { class: "sp-pegel", hidden: true }, el("i"), el("span", { text: "🎤" }));
    box.append(pegelBalken);
    function pegelAus() { pegelBalken.hidden = true; }
    const mitPegel = (m) => m && { ...m, lies() {
      const r = m.lies();
      pegelBalken.firstChild.style.height = `${Math.round(Math.min(1, r.laut) * 100)}%`;
      pegelBalken.classList.toggle("laut", r.laut > 0.5);
      return r;
    } };
    function starte(art) {
      auswahl = null;
      box.classList.add("stimm-laeuft");
      pegelBalken.hidden = !mik;
      spiel = art(box, inhalt, punkte, hilfe, mitPegel(mik), (text, wert) => {
        spiel?.stopp(); spiel = null; pegelAus(); box.classList.remove("stimm-laeuft");
        if (wert) { ton("sieg"); konfetti(box); }
        setTimeout(() => menueZeigen(text + " Nochmal?"), 400);
      });
    }
    inhalt.replaceChildren(el("p", { class: "punkte", text: "Einen Moment …" }));
    mikro().then((m) => { mik = m; menueZeigen(); });

    return {
      taste(t) {
        if (t === "Escape" || t === "Backspace") {
          if (spiel) { box.classList.remove("stimm-laeuft"); menueZeigen(); return true; }
          return false;
        }
        if (spiel) return spiel.taste(t, false);
        return auswahl ? auswahl.taste(t) : true;
      },
      schliesse() { spiel?.stopp(); mik?.stopp(); window.removeEventListener("keyup", losgelassen); },
    };
  },
};
