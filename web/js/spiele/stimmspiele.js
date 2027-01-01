/* FernsehFranzi 6.8 - Stimm-Spiele: Spiele, die man mit der Stimme steuert (USB-Mikro am Fernseher).
 *
 *   🐦 Möwenflug   Je höher der Ton, desto höher fliegt die Möwe über die Ostsee. Fische sammeln, Gewitterwolken ausweichen.
 *   😴 Pst – Franzi schläft (8.0.122, statt Drache): leise Teddy, Nachtlicht und Decke bringen (franzi-mini.js).
 *   🚀 Franzi-Rakete · 🦇 Echo-Höhle (mikrospiele.js) · 📣 Lauter-Leiser (im Zielbereich bleiben)
 *   🎚️ Mikro testen (Pegel und Tonhöhe live - zeigt, ob das Mikro hört).
 *   8.0.213 aussortiert: Klatsch-Läufer, Ton-Kanone, Leise-Spiel, Ton halten, Klatsch-Trommel, Pusteblume, Tier-Stimmen.
 *
 * Ohne Mikro geht beides auch mit den Pfeilen (Grundsatz 3): Möwe mit ↑ ↓, beim Drachen öffnet er ab und zu ein Auge -
 * wer dann einen Schritt macht, weckt ihn. Das Mikro misst nur Tonhöhe und Pegel, nichts wird aufgenommen.
 * Beide Spiele sind während des Spielens still (sonst hört das Mikro den Fernseher). Zeichnen höchstens 30-mal je Sekunde.
 */
import { el, stufe } from "../gemeinsam.js";
import { kopf, ton, menue, takt, canvasScharf, konfetti, hafter, beimLoslassen, wiederholt } from "./kern.js";
import { pstSpiel } from "./franzi-mini.js";                 /* 8.0.122 */
import { mikroOeffnen, einmessen } from "./mikro.js";
import { echoHoehle, franziRakete } from "./mikrospiele.js";   /* 8.0.124, 8.0.132; 8.0.213 aussortiert */

import { erfolg } from "./spielstand.js";
import { gemalt, ZEICHEN, szene, balken } from "./spielgrafik.js";   /* v9 P19 */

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
  const haft = hafter();                                     /* 8.0.145: Zeitgeber/Takte/Tasten beim Schließen abbauen */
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
    h.fillStyle = "#8fd0f4"; h.fillRect(0, 0, B, MEER); h.fillStyle = "#2f7fbe"; h.fillRect(0, MEER, B, H - MEER);
    szene("meer", (b) => h.drawImage(b, 0, 0, B, H)); }      /* v9 P19: gemalte Ostsee mit Leuchtturm */
  const wolkenband = document.createElement("canvas"); wolkenband.width = B; wolkenband.height = Math.round(MEER * 0.6);
  const wolkenMalen = () => { const w = wolkenband.getContext("2d"); w.textAlign = "center"; w.textBaseline = "middle"; w.globalAlpha = 0.9; w.clearRect(0, 0, B, wolkenband.height);
    for (const [x, y, r] of [[0.12, 0.35, 96], [0.45, 0.2, 128], [0.78, 0.45, 84]]) { w.font = `${Math.round(r * B / 1100)}px ${ZEICHEN}`; w.fillText("☁️", x * B, y * wolkenband.height); } };
  document.fonts.load('40px "FF Spiel"', "☁").then(wolkenMalen, wolkenMalen);
  function zeichne() {
    g.drawImage(grund, 0, 0);
    const wx = -((z.takt * 0.8) % B);
    g.drawImage(wolkenband, wx, 0); g.drawImage(wolkenband, wx + B, 0);
    if (hoch) {                                                                    /* Segelboot weit draußen */
      const bx = B - ((z.takt * 0.4) % (B + 120)), by = MEER - 4;
      g.fillStyle = "#000"; g.font = `58px ${ZEICHEN}`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText("⛵", bx, by - 18);
    }
    g.strokeStyle = "rgba(255,255,255,.5)"; g.lineWidth = 3;
    for (let x = -z.wellen; x < B; x += 80) { g.beginPath(); g.arc(x + 40, MEER + 14, 18, Math.PI * 1.1, Math.PI * 1.9); g.stroke(); }
    g.fillStyle = "rgba(255,255,255,.55)";
    for (let i = 0; i < (hoch ? 26 : 10); i++) {
      const gx = ((i * 197 - z.takt * 3) % B + B) % B, gy = MEER + 24 + ((i * 37) % Math.max(1, Math.round(H - MEER - 30)));
      if ((z.takt + i * 7) % 40 < 20) g.fillRect(gx, gy, 10, 2);
    }
    /* Fische, Gewitterwolken und die Möwe (vier Bilder je Flügelschlag) aus der Farbschrift */
    const kl = B / 1100; g.textAlign = "center"; g.textBaseline = "middle"; g.fillStyle = "#000";
    for (const d of z.dinge) { g.font = `${Math.round((d.art === "fisch" ? 58 : 96) * kl)}px ${ZEICHEN}`; g.fillText(d.art === "fisch" ? "🐠" : "\ue004", d.x, d.y + Math.sin((z.takt + d.x) / 14) * 2); }
    const x = B * 0.22;
    g.fillStyle = "rgba(0,40,80,.22)"; g.beginPath(); g.ellipse(x, MEER + 12, 32 * (1 - (MEER - z.y) / MEER * 0.6), 6, 0, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#000"; g.font = `${Math.round(98 * kl)}px ${ZEICHEN}`;
    g.save(); g.translate(x, z.y); g.rotate(Math.max(-0.3, Math.min(0.3, (z.ziel - z.y) / 260)));
    g.fillText("\ue001\ue002\ue003\ue002"[Math.floor(z.takt / 4) % 4], 0, 0); g.restore();
  }
  const steuer = haft.takt(1000 / 30, logik, zeichne);
  steuer.pausierbar = true;                                  /* Joypad: Start-Knopf / P = Pause */
  return {
    taste(t, losgelassen) {
      if (t === "ArrowUp" || t === "ArrowDown") {
        const richtung = t === "ArrowUp" ? -1 : 1;
        z.taste = losgelassen ? 0 : richtung;
        if (!losgelassen && !wiederholt()) z.ziel = Math.max(40, Math.min(MEER - 25, z.ziel + richtung * 40));   /* Fernbedienung: kurzer Druck */
        return true;
      }
      return false;
    },
    stopp() { haft.alles(); steuer.stopp(); },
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

/* ------------------------------------------------------------ 8.0.24: Mikro-Test und drei neue Spiele */
const TON_NAMEN = ["C", "Cis", "D", "Dis", "E", "F", "Fis", "G", "Gis", "A", "B", "H"];
const tonName = (hz) => TON_NAMEN[((Math.round(12 * Math.log2(hz / 440)) + 69) % 12 + 12) % 12];
function feld(inhalt, hoehe = 0.45) {
  const B = Math.min(1200, Math.round(innerWidth * 0.86)), H = Math.round(B * hoehe);
  const canvas = el("canvas", { class: "spielfeld" });
  inhalt.replaceChildren(canvas);
  return { B, H, g: canvasScharf(canvas, B, H) };
}

/* helles Notenpapier als Untergrund (v9 P19) */
function grundPapier(g, B, H) {
  g.fillStyle = "#fff6e0"; g.fillRect(0, 0, B, H);
  g.strokeStyle = "rgba(180,120,60,.22)"; g.lineWidth = 2; g.beginPath();
  for (let y = 40; y < H; y += 40) { g.moveTo(0, y); g.lineTo(B, y); }
  g.stroke();
}

/** 🎚️ Mikro-Test: zeigt Pegel, Grundrauschen, Tonhöhe und den eigenen Tonbereich - damit man sieht, ob das Mikro hört */
function mikroTest(box, inhalt, punkte, hilfe, mik, fertig) {
  const haft = hafter();                                     /* 8.0.145: Zeitgeber/Takte/Tasten beim Schließen abbauen */
  if (!mik) { inhalt.replaceChildren(el("p", { class: "punkte", text: "🎤 Kein Mikro gefunden. Steckt das USB-Mikro am Fernseher? Danach das Spiel neu öffnen." })); return { taste: () => false, stopp() { haft.alles(); } }; }
  const { B, H, g } = feld(inhalt, 0.4);
  const verlauf = [];
  const steuer = haft.takt(1000 / 30, () => {
    const w = mik.lies();
    verlauf.push(w); if (verlauf.length > 180) verlauf.shift();
    /* 8.0.153: dazu Pegel und Zimmer-Rauschen in dB - so sieht man, ob die Messung Sinn ergibt */
    const db = w.signal === false ? "⚠ kein Signal vom Mikro" : `${Math.round(w.db ?? 0)} dB · Zimmer ${Math.round(w.grundDb ?? 0)} dB`;
    punkte.textContent = (w.hz ? `🎵 ${Math.round(w.hz)} Hz · ${tonName(w.hz)} · ` : `🔊 Pegel ${Math.round(w.laut * 100)} % · `) + db;
  }, () => {
    grundPapier(g, B, H);
    const last = verlauf.at(-1) || { laut: 0 };
    balken(g, 40, H - 60, B - 80, "🔊", "Lautstärke", last.laut, last.laut > 0.7 ? "#ff8a68" : last.laut > 0.3 ? "#ffc23c" : "#6fd07a");
    g.strokeStyle = "#2f7cd6"; g.lineWidth = 4; g.lineJoin = "round"; g.beginPath();
    verlauf.forEach((v, i) => { const x = 40 + i * (B - 80) / 180, y = H - 100 - v.laut * (H - 160); i ? g.lineTo(x, y) : g.moveTo(x, y); });
    g.stroke();
    g.fillStyle = "#e8901c";
    verlauf.forEach((v, i) => { if (v.hz) { const x = 40 + i * (B - 80) / 180, y = H - 100 - mik.hoehe(v.hz) * (H - 160); g.beginPath(); g.arc(x, y, 3.5, 0, Math.PI * 2); g.fill(); } });
    g.fillStyle = "#4a1808"; g.textAlign = "left"; g.textBaseline = "alphabetic"; g.font = '700 17px "FF Text", sans-serif'; g.fillText("blau = Lautstärke · gelb = Tonhöhe (im eigenen Bereich)", 40, 30);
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
  }, stopp: () => haft.alles() };
}

/** 📣 Lauter-Leiser: Ein Zielbereich wandert hoch und runter - die Stimme (Lautstärke) soll darin bleiben (ohne Mikro: ↑ ↓). */
function lauterLeiser(box, inhalt, punkte, hilfe, mik, fertig) {
  const haft = hafter();                                     /* 8.0.145: Zeitgeber/Takte/Tasten beim Schließen abbauen */
  const { B, H, g } = feld(inhalt, 0.45);
  const z = { wert: 0, ziel: 0.5, punkte: 0, takt: 0, aus: false };             /* 45 s = 1350 Takte (läuft in der Pause nicht weiter) */
  hilfe.textContent = (mik ? "Lauter und leiser summen – im grünen Bereich bleiben" : "↑ ↓ den Punkt im grünen Bereich halten") + " · STOP Ende";
  const steuer = haft.takt(1000 / 30, () => {
    z.takt++;
    if (mik) z.wert = z.wert * 0.7 + mik.lies().laut * 0.3; else z.wert = Math.max(0, z.wert - 0.004);
    /* 8.0.154: volle Spanne (fast still bis Rufen), das grüne Band wird mit der Zeit enger */
    z.ziel = 0.5 + Math.sin(z.takt / 70) * 0.38 + Math.sin(z.takt / 23) * 0.06;
    z.band = 0.13 - Math.min(0.05, z.takt / 1350 * 0.05);
    if (Math.abs(z.wert - z.ziel) < z.band) z.punkte++;
    const rest = Math.max(0, Math.ceil((1350 - z.takt) / 30));
    punkte.textContent = `⭐ ${Math.floor(z.punkte / 30)} · ${rest} s`;
    if (!rest && !z.aus) { z.aus = true; const p = Math.floor(z.punkte / 30); fertig(`📣 ${p} Sekunden im grünen Bereich!`, p >= 20 ? 1 : 0); }
  }, () => {
    grundPapier(g, B, H);
    const yz = H - 20 - z.ziel * (H - 40), hz = 2 * (z.band || 0.12) * (H - 40), drin = Math.abs(z.wert - z.ziel) < (z.band || 0.12);
    g.fillStyle = drin ? "#a4e88e" : "#cdeebc"; g.strokeStyle = "#4a1808"; g.lineWidth = 4;
    g.beginPath(); g.roundRect(B * 0.3, yz - hz / 2, B * 0.4, hz, 18); g.fill(); g.stroke();
    const yw = H - 20 - Math.min(1, z.wert) * (H - 40);
    g.textAlign = "center"; g.textBaseline = "middle"; g.fillStyle = "#000"; g.font = `64px ${ZEICHEN}`; g.fillText(drin ? "⭐" : "📣", B / 2, yw);
    g.fillStyle = "#4a1808"; g.textAlign = "left"; g.font = '800 20px "FF Text", sans-serif'; g.fillText("laut", 22, 30); g.fillText("leise", 22, H - 24);
  });
  steuer.pausierbar = true;                                  /* 8.0.278: Start-Knopf / P = Pause */
  return { taste(t) { if (!mik && (t === "ArrowUp" || t === "ArrowDown")) { z.wert = Math.max(0, Math.min(1, z.wert + (t === "ArrowUp" ? 0.08 : -0.08))); return true; } return t !== "Escape" && t !== "Backspace"; },
           stopp: () => haft.alles() };
}

export default {
  symbol: "🎤",
  oeffne(box, api) {
    const { inhalt, punkte, hilfe } = kopf(box, "🎤 Stimm-Spiele", "← → wählen · OK starten · STOP zurück");
    gemalt(box, "buehne"); inhalt.classList.add("gemalt-pflege");
    let mik = null, spiel = null, auswahl = null;
    /* Joypad überall: nur echtes Loslassen (Tastatur, Fernbedienung, Joypad-Marke F15), nicht jeder Einzeldruck des Joypads */
    const losWeg = beimLoslassen((t) => spiel?.taste(t, true));

    /* 8.0.55: Menü als große Karten (Symbol, Name, was man tut) im Raster; ← → ↑ ↓ wählen, OK startet */
    const SPIELE = [
      ["🐦", "Möwenflug", "Hoch singen = hoch fliegen", moewenflug], ["😴", "Pst – Franzi schläft", "Ganz leise zudecken", pst],
      ["🚀", "Franzi-Rakete", "Laut = hoch, Sterne sammeln", franziRakete], ["🦇", "Echo-Höhle", "Rufen – die Höhle antwortet", echoHoehle],
      ["📣", "Lauter-Leiser", "Laut und leise wie verlangt", lauterLeiser],
      ["🎚️", "Mikro testen", "Hört mich das Mikro?", mikroTest]];   /* 8.0.213: aussortiert (Ton-Kanone, Leise-Spiel, Ton halten, Klatsch-Läufer, Klatsch-Trommel, Pusteblume, Tier-Stimmen) */
    const SPALTEN = 5;   /* 8.0.159: passt zu .sp-raster (5 Spalten) */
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
        if (wert) { ton("sieg"); konfetti(box); erfolg(api, "stimme", 1); }      /* 9.3: Andenken */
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
      schliesse() { spiel?.stopp(); mik?.stopp(); losWeg(); },
    };
  },
};
