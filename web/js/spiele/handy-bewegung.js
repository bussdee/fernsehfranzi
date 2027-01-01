/* FernsehFranzi 9.1.2 – „Franzi guckt!“ und „Wackel-Floß“ am Fernseher (Handyspiele, die Bewegung brauchen).
 *
 * Wie bei den anderen Lenkspielen verwaltet der Server (raum.py, FranziGuckt und WackelFloss) Runden und Punkte; diese Tafeln rechnen und
 * zeichnen und melden Ereignisse. Die Werte der Handys kommen über neigung.js: beim Schütteln ist x die Kraft (0..1), beim Floß x/y
 * die Neigung. Rückmeldungen gehen mit fuehl() zurück an die Handys (Vibration, Ton, Farbblitz).
 * Bilder: Franzi aus ihren eigenen Ebenen (franziEbenen), Wiese aus web/bilder/spiele/gemalt/, Wasser und Floß selbst gezeichnet. */
import { el, franziEbenen, stufe, FRANZI_MUND_MITTE_Y } from "../gemeinsam.js";
import { ton, hafter, wiederholt } from "./kern.js";
import { lenkwerte, rueckmeldung } from "./neigung.js";
import { gefaerbt, zeichen } from "./spielgrafik.js";
import { geruest, spielerVon } from "./handy-duelle.js";

/** Kleiner Zufall aus der Saat (xorshift). */
function zufall(saat) {
  let s = saat >>> 0 || 1;
  return () => { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return ((s >>> 0) % 100000) / 100000; };
}
const klemme = (v, a, b) => Math.max(a, Math.min(b, v));

/** Mehrere 512er-Ebenen zu einem Bild; .fertig = Leinwand, sobald alle geladen sind. */
function ebenenBild(ebenen) {
  const aus = { fertig: null };
  const bilder = ebenen.map((e) => new Promise((ok) => { const b = new Image(); b.onload = () => ok([b, e]); b.onerror = () => ok(null); b.src = e.src; }));
  Promise.all(bilder).then((liste) => {
    const c = document.createElement("canvas"); c.width = c.height = 512;
    const g = c.getContext("2d");
    for (const [b, e] of liste.filter(Boolean)) {
      g.save();
      if (e.umdrehen) { g.translate(0, FRANZI_MUND_MITTE_Y * 2); g.scale(1, -1); }
      g.drawImage(b, 0, 0, 512, 512); g.restore();
    }
    aus.fertig = c;
  });
  return aus;
}

/** Gemeinsames Drumherum beider Tafeln: Pause, Aufräumen, „tv spielt mit“. */
function tafel(box, melde, logik, zeichne, extra) {
  const haft = extra.haft;
  const steuer = haft.takt(1000 / 30, logik, zeichne);
  steuer.pausierbar = true;
  steuer.beiPause = (an) => melde({ art: "pause", an });
  return steuer;
}

/* ================================================================ Franzi guckt! */
const TEMPO = 0.1, GNADE_S = 0.8, WARN_S = 0.7, ERWISCHT_AB = 0.2, ZURUECK = 0.25;

export function gucktTafel(box, melde) {
  const haft = hafter(), lenk = lenkwerte(), fuehl = rueckmeldung(melde);
  haft.weg(() => lenk.stopp());
  let wiese = {};                                         /* je Blick ein fertiges Bild mit Franzi (Pi 3: nur die Läufer neu malen); vor geruest(): das meldet die Größe sofort */
  const g = geruest(box, haft, () => { wiese = {}; });
  const schild = el("div", { class: "gk-schild" });
  box.querySelector(".mm-feld").append(schild);
  const auf = ebenenBild(franziEbenen("staunen")), zu = ebenenBild(franziEbenen("schlaf"));
  const wieseBild = new Image(); wieseBild.src = "/bilder/spiele/gemalt/natur-sommer.jpg";
  let z = null, saat = null, rnd = Math.random, laeufer = new Map(), tvMit = false, tvKraft = 0;
  let blick = "zu", rest = 0, rest0 = 0, nr = 0;                     /* zu (laufen) → warnt → auf (stillhalten) → zu … */

  function neueRunde() {
    const t = z.tv;
    saat = t.saat; rnd = zufall(saat); tvMit = false; tvKraft = 0; nr = 0;
    laeufer = new Map(t.teilnehmer.map((sid) => [sid, { sid, x: 0, kraft: 0, schritt: 0, frei: false, imZiel: false, rutscht: 0 }]));
    setze("zu");
  }
  function setze(neu) {
    blick = neu;
    const eile = Math.max(0.55, 1 - nr * 0.05);           /* jede Runde ein bisschen flotter */
    if (neu === "zu") { nr++; rest = (2.2 + rnd() * 3.2) * eile; for (const l of laeufer.values()) l.frei = false; }
    else if (neu === "warnt") rest = WARN_S;
    else rest = GNADE_S + 1.2 + rnd() * 1.6;
    schildZeigen();
  }
  function schildZeigen() {
    const laeuft = z?.tv.phase === "rollen";
    schild.hidden = !laeuft;
    schild.dataset.blick = blick;
    schild.textContent = blick === "zu" ? "🏃 Schüttelt! Franzi zählt …" : blick === "warnt" ? "⚠️ Gleich guckt sie!" : "👀 STILL HALTEN!";
  }
  const mit = (l) => l.sid !== "tv" || tvMit || z.tv.tv_mit;

  function logik() {
    if (!z) return;
    const dt = 1 / 30;
    lenk.takt(dt);
    tvKraft = Math.max(0, tvKraft - dt * 2.2);
    if (z.tv.phase !== "rollen") return;
    rest -= dt;
    if (rest <= 0) {
      if (blick === "zu") { setze("warnt"); ton("bewegen", { laut: 0.1 }); }
      else if (blick === "warnt") { setze("auf"); ton("anschlag", { laut: 0.16 }); fuehl("alle", "steh"); }
      else { setze("zu"); ton("punkt", { laut: 0.08 }); fuehl("alle", "lauf"); }
      if (blick === "auf") rest0 = rest;
    }
    const scharf = blick === "auf" && rest0 - rest > GNADE_S;       /* erst nach kurzer Gnadenzeit wird geschaut */
    for (const l of laeufer.values()) {
      l.rutscht = Math.max(0, l.rutscht - dt);
      if (l.imZiel || !mit(l)) continue;
      l.kraft = l.sid === "tv" ? tvKraft : klemme(lenk.wert(l.sid)[0], 0, 1);
      if (scharf) {
        if (l.kraft > ERWISCHT_AB && !l.frei) {
          l.frei = true; l.rutscht = 0.8;                            /* je Blick höchstens einmal erwischt */
          l.x = z.tv.stufe === 2 ? 0 : Math.max(0, l.x - ZURUECK);
          ton("fehler"); melde({ art: "erwischt", sid: l.sid });
        }
        continue;
      }
      if (blick === "auf") continue;
      l.x += l.kraft * TEMPO * dt; l.schritt += l.kraft * dt * 14;
      if (l.x >= 1) { l.x = 1; l.imZiel = true; ton("sieg"); melde({ art: "ziel", sid: l.sid }); }
    }
  }

  function zeichne() {
    const c = g.ctx;
    if (!c || !z) return;
    const B = g.B, H = g.H, f = g.leinwand.width / B, offen = blick === "auf", fr = (offen ? auf : zu).fertig;
    if (!wiese[offen] && fr && wieseBild.complete && wieseBild.naturalWidth) {
      const breit = Math.max(B, H * wieseBild.naturalWidth / wieseBild.naturalHeight), h = breit * wieseBild.naturalHeight / wieseBild.naturalWidth;
      const bild = wiese[offen] = document.createElement("canvas"); bild.width = g.leinwand.width; bild.height = g.leinwand.height;
      const w = bild.getContext("2d");
      w.setTransform(f, 0, 0, f, 0, 0); w.imageSmoothingQuality = "high";
      w.drawImage(wieseBild, (B - breit) / 2, H - h, breit, h);
      const n = laeufer.size || 1, oben = H * 0.42, sp = H * 0.54 / n;
      for (let i = 0; i < n; i++) {                                  /* Bahnen */
        w.fillStyle = i % 2 ? "rgba(255,243,214,.30)" : "rgba(255,243,214,.46)";
        w.beginPath(); w.roundRect(B * 0.02, oben + i * sp + 3, B * 0.75, sp - 6, 14); w.fill();
      }
      for (let y = oben + 3, k = 0; y < H * 0.96 - 3; y += 14, k++) for (let s = 0; s < 2; s++) {      /* Ziellinie */
        w.fillStyle = (k + s) % 2 ? "#fff" : "#4a1808"; w.fillRect(B * 0.725 + s * 14, y, 14, Math.min(14, H * 0.96 - 3 - y));
      }
      const d = Math.min(H * 0.92, B * 0.3);
      w.drawImage(fr, B * 0.885 - d / 2, H * 0.6 - d / 2, d, d);
      g.grund.alles();
    }
    if (wiese[offen]) g.grund.male(c, wiese[offen], 0, 0); else { c.fillStyle = "#8fd06a"; c.fillRect(0, 0, B, H); }
    /* Läufer */
    const n = laeufer.size || 1, oben = H * 0.42, sp = H * 0.54 / n, r = Math.min(sp * 0.34, B * 0.035);
    let i = 0;
    for (const l of laeufer.values()) {
      const s = spielerVon(z, l.sid), y = oben + (i++ + 0.5) * sp, x = B * 0.06 + l.x * B * 0.675;
      const huepf = Math.abs(Math.sin(l.schritt)) * r * 0.5, bein = Math.sin(l.schritt * 2) * r * 0.5;
      g.grund.stelle(x - r * 2.2, y - r * 2.4, r * 4.4, r * 4.2);
      c.globalAlpha = mit(l) ? 1 : 0.35;
      c.fillStyle = "rgba(40,60,20,.3)"; c.beginPath(); c.ellipse(x, y + r * 1.15, r * 0.95, r * 0.28, 0, 0, Math.PI * 2); c.fill();
      c.strokeStyle = "#4a1808"; c.lineWidth = Math.max(4, r * 0.24); c.lineCap = "round";
      for (const v of [bein, -bein]) { c.beginPath(); c.moveTo(x + v * 0.4, y + r * 0.5 - huepf); c.lineTo(x + v, y + r * 1.1); c.stroke(); }
      c.save(); c.translate(x, y - huepf); if (l.rutscht > 0) c.rotate(l.rutscht * 8);
      c.fillStyle = s.farbe; c.beginPath(); c.arc(0, 0, r, 0, Math.PI * 2); c.fill(); c.lineWidth = Math.max(3, r * 0.12); c.stroke();
      zeichen(c, s.symbol, 0, 0, r * 1.35);
      c.restore();
      if (blick === "auf" && l.rutscht > 0) zeichen(c, "💥", x + r * 1.2, y - r * 1.3, r);
    }
    c.globalAlpha = 1;
  }

  tafel(box, melde, logik, zeichne, { haft });

  function kopfZeigen() {
    const t = z.tv;
    g.kopf.replaceChildren(el("span", { class: "mm-runde", text: `👀 Runde ${t.runde}/${t.runden}` }), ...t.teilnehmer.map((sid) => {
      const s = spielerVon(z, sid), platz = t.im_ziel.indexOf(sid), n = t.erwischt[sid] || 0;
      return el("span", { class: "mm-spieler" + (platz >= 0 ? " ziel" : ""), style: `border-color:${s.farbe}` }, `${s.symbol} ${s.name}`,
        platz >= 0 ? el("b", { text: ` ${["🥇", "🥈", "🥉"][platz] || "✔"}` }) : null, n ? el("small", { text: ` ${n}× erwischt` }) : null);
    }), el("span", { class: "mm-zeit", text: t.phase === "rollen" ? `⏳ ${t.rest} s` : "" }));
    g.gross.textContent = t.phase === "zeigen" ? (t.rest > 0 ? String(t.rest) : "Los!") : t.phase === "auswerten" ? (t.im_ziel.length ? "🏁 Geschafft!" : "⏰ Zeit um!") : "";
    g.gross.hidden = !g.gross.textContent;
    box.querySelector(".mm-tafel").dataset.tvWartet = t.teilnehmer.includes("tv") && !(t.tv_mit || tvMit) && t.phase !== "auswerten" ? "ja" : "nein";
    g.kopf.dataset.tvText = "Mitspielen? Schnell OK drücken!";
    schildZeigen();
  }

  return {
    aktualisiere(neu) {
      z = neu;
      if (z.tv.saat !== saat) { neueRunde(); wiese = {}; }
      for (const sid of z.tv.im_ziel) { const l = laeufer.get(sid); if (l) { l.imZiel = true; l.x = 1; } }
      kopfZeigen();
    },
    taste(t) {
      if (t !== "Enter" && t !== " ") return t.startsWith("Arrow");
      if (wiederholt() || !z?.tv.teilnehmer.includes("tv")) return true;      /* gedrückt halten zählt nicht */
      if (!z.tv.tv_mit && !tvMit) { tvMit = true; melde({ art: "tv_mit" }); }
      tvKraft = Math.min(1, tvKraft + 0.4);
      return true;
    },
    stopp() { haft.alles(); },
  };
}

/* ================================================================ Wackel-Floß */
const FELD_B = 16, FELD_H = 9, FLOSS_R = 0.75, SCHUB = 7.5, WIDERSTAND = 1.1, STERNE_DA = 3, STERN_R = 0.45;

export function flossTafel(box, melde) {
  const haft = hafter(), lenk = lenkwerte();
  haft.weg(() => lenk.stopp());
  let meer = null;
  const g = geruest(box, haft, () => { meer = null; });
  let z = null, saat = null, rnd = Math.random, felsen = [], sterne = [], tvMit = false, heil = 0, funken = [];
  const floss = { x: 0, y: 0, vx: 0, vy: 0 };

  const weitWeg = (x, y, von, abstand) => von.every((p) => Math.hypot(p.x - x, p.y - y) > abstand + (p.r || 0));
  function platz(abstandFels, rand) {
    for (let i = 0; i < 80; i++) {
      const x = rand + rnd() * (FELD_B - 2 * rand), y = rand + rnd() * (FELD_H - 2 * rand);
      if (weitWeg(x, y, felsen, abstandFels) && weitWeg(x, y, sterne, 2.2) && Math.hypot(x - floss.x, y - floss.y) > 2.6) return { x, y };
    }
    return { x: FELD_B / 2, y: FELD_H / 2 };
  }
  function neueFahrt() {
    const t = z.tv;
    saat = t.saat; rnd = zufall(saat); tvMit = false; heil = 0; funken = []; felsen = []; sterne = [];
    Object.assign(floss, { x: FELD_B / 2, y: FELD_H / 2, vx: 0, vy: 0 });
    const anzahl = (t.stufe === 2 ? 5 : 2) + t.fahrt;
    for (let i = 0; i < anzahl; i++) felsen.push({ ...platz(2.4, 1.1), r: 0.45 + rnd() * 0.3 });      /* dazwischen passt das Floß immer durch */
    for (let i = 0; i < STERNE_DA; i++) sterne.push(platz(1.4, 0.9));
    meer = null;
  }
  const team = () => z.tv.teilnehmer.filter((sid) => (sid === "tv" ? tvMit || z.tv.tv_mit : z.spieler.find((s) => s.id === sid)?.da));
  function mittel() {
    const t = team();
    let x = 0, y = 0;
    for (const sid of t) { const w = lenk.wert(sid); x += w[0]; y += w[1]; }
    return t.length ? [x / t.length, y / t.length] : [0, 0];
  }

  function stoss(nx, ny) {
    const v = floss.vx * nx + floss.vy * ny;
    if (v < 0) { floss.vx -= 1.6 * v * nx; floss.vy -= 1.6 * v * ny; }
  }
  function logik() {
    if (!z) return;
    const dt = 1 / 30;
    lenk.takt(dt);
    heil = Math.max(0, heil - dt);
    for (const f of funken) f.alt += dt;
    funken = funken.filter((f) => f.alt < 0.6);
    if (z.tv.phase !== "fahren") return;
    const [mx, my] = mittel(), strom = z.tv.stufe === 2 ? Math.sin(performance.now() / 3000) * 0.9 : 0;
    floss.vx += (mx * SCHUB + strom) * dt; floss.vy += my * SCHUB * dt;
    floss.vx *= 1 - WIDERSTAND * dt; floss.vy *= 1 - WIDERSTAND * dt;
    floss.x += floss.vx * dt; floss.y += floss.vy * dt;
    if (floss.x < FLOSS_R) { floss.x = FLOSS_R; stoss(1, 0); } if (floss.x > FELD_B - FLOSS_R) { floss.x = FELD_B - FLOSS_R; stoss(-1, 0); }
    if (floss.y < FLOSS_R) { floss.y = FLOSS_R; stoss(0, 1); } if (floss.y > FELD_H - FLOSS_R) { floss.y = FELD_H - FLOSS_R; stoss(0, -1); }
    for (const f of felsen) {
      const dx = floss.x - f.x, dy = floss.y - f.y, d = Math.hypot(dx, dy) || 0.01, soll = f.r + FLOSS_R * 0.85;
      if (d >= soll) continue;
      floss.x = f.x + dx / d * soll; floss.y = f.y + dy / d * soll;
      const hart = Math.hypot(floss.vx, floss.vy) > 0.8;
      stoss(dx / d, dy / d);
      if (hart && heil <= 0) { heil = 1.6; ton("fehler"); melde({ art: "stoss" }); }
    }
    sterne.forEach((s, i) => {
      if (Math.hypot(floss.x - s.x, floss.y - s.y) > FLOSS_R + STERN_R) return;
      ton("punkt"); melde({ art: "stern" });
      if (stufe() === "hoch") funken.push({ x: s.x, y: s.y, alt: 0 });
      sterne.splice(i, 1, { x: -9, y: -9 }); sterne[i] = platz(1.4, 0.9);
    });
  }

  function meerZeichnen(k, ox, oy, f) {
    const c = document.createElement("canvas"); c.width = g.leinwand.width; c.height = g.leinwand.height;
    const w = c.getContext("2d"); w.setTransform(f, 0, 0, f, 0, 0);
    const v = w.createLinearGradient(0, 0, 0, g.H); v.addColorStop(0, "#5cc8ea"); v.addColorStop(1, "#1f7fc0");
    w.fillStyle = v; w.fillRect(0, 0, g.B, g.H);
    w.strokeStyle = "rgba(255,255,255,.28)"; w.lineWidth = Math.max(2, k * 0.05); w.lineCap = "round";
    const r = zufall(saat + 5);
    for (let i = 0; i < 46; i++) { const x = r() * g.B, y = r() * g.H, b = k * (0.35 + r() * 0.4); w.beginPath(); w.moveTo(x, y); w.quadraticCurveTo(x + b / 2, y - b * 0.35, x + b, y); w.quadraticCurveTo(x + b * 1.5, y + b * 0.35, x + b * 2, y); w.stroke(); }
    w.strokeStyle = "rgba(255,243,214,.55)"; w.lineWidth = k * 0.09; w.setLineDash([k * 0.3, k * 0.3]); w.strokeRect(ox + 3, oy + 3, FELD_B * k - 6, FELD_H * k - 6); w.setLineDash([]);
    for (const fe of felsen) {
      const x = ox + fe.x * k, y = oy + fe.y * k, R = fe.r * k;
      w.fillStyle = "rgba(255,255,255,.55)"; w.beginPath(); w.ellipse(x, y + R * 0.25, R * 1.25, R * 1.05, 0, 0, Math.PI * 2); w.fill();
      w.beginPath();
      for (let i = 0; i < 9; i++) { const a = i / 9 * Math.PI * 2, q = R * (0.86 + ((i * 37 + Math.round(fe.x * 10)) % 10) / 45); w[i ? "lineTo" : "moveTo"](x + Math.cos(a) * q, y + Math.sin(a) * q); }
      w.closePath(); w.fillStyle = "#8d8078"; w.fill(); w.strokeStyle = "#4a1808"; w.lineWidth = Math.max(3, k * 0.07); w.stroke();
      w.fillStyle = "rgba(255,255,255,.3)"; w.beginPath(); w.ellipse(x - R * 0.25, y - R * 0.35, R * 0.4, R * 0.22, -0.5, 0, Math.PI * 2); w.fill();
    }
    return c;
  }
  function pfeil(c, x, y, wx, wy, k, farbe, dick) {
    const l = Math.hypot(wx, wy);
    if (l < 0.08) return;
    const a = Math.atan2(wy, wx), r0 = FLOSS_R * 1.3 * k, r1 = r0 + l * k * 0.9;
    c.save(); c.translate(x, y); c.rotate(a);
    for (const [st, b] of [["#4a1808", dick + 5], [farbe, dick]]) {
      c.strokeStyle = st; c.lineWidth = b; c.lineCap = c.lineJoin = "round";
      c.beginPath(); c.moveTo(r0, 0); c.lineTo(r1, 0); c.moveTo(r1 - k * 0.2, -k * 0.2); c.lineTo(r1, 0); c.lineTo(r1 - k * 0.2, k * 0.2); c.stroke();
    }
    c.restore();
  }
  function zeichne() {
    const c = g.ctx;
    if (!c || !z) return;
    const k = Math.min(g.B / FELD_B, g.H / FELD_H), ox = (g.B - k * FELD_B) / 2, oy = (g.H - k * FELD_H) / 2, hoch = stufe() === "hoch", zeit = performance.now() / 1000;
    if (!meer) { meer = meerZeichnen(k, ox, oy, g.leinwand.width / g.B); g.grund.alles(); }
    g.grund.male(c, meer, 0, 0);
    sterne.forEach((s, i) => {
      const x = ox + s.x * k, y = oy + s.y * k + (hoch ? Math.sin(zeit * 3 + i * 2) * k * 0.08 : 0);
      g.grund.stelle(x - k * 0.7, y - k * 0.7, k * 1.4, k * 1.4); zeichen(c, "⭐", x, y, k * 0.85);
    });
    for (const f of funken) {
      const R = f.alt * k * 2.4, x = ox + f.x * k, y = oy + f.y * k;
      g.grund.stelle(x - R - 6, y - R - 6, 2 * R + 12, 2 * R + 12); c.globalAlpha = 1 - f.alt / 0.6; c.fillStyle = "#fff3a8";
      for (let i = 0; i < 8; i++) { const a = i / 8 * Math.PI * 2; c.beginPath(); c.arc(x + Math.cos(a) * R, y + Math.sin(a) * R, 4, 0, Math.PI * 2); c.fill(); }
      c.globalAlpha = 1;
    }
    const x = ox + floss.x * k, y = oy + floss.y * k, d = FLOSS_R * k, [mx, my] = mittel(), leute = team();
    g.grund.stelle(x - k * 2.6, y - k * 2.6, k * 5.2, k * 5.2);
    for (const sid of leute) { const w = lenk.wert(sid); pfeil(c, x, y, w[0], w[1], k, spielerVon(z, sid).farbe, k * 0.1); }
    if (leute.length > 1) pfeil(c, x, y, mx, my, k, "#fff", k * 0.2);          /* weiß = wohin das Floß wirklich fährt */
    c.save(); c.translate(x, y); c.rotate(klemme(floss.vx * 0.03, -0.15, 0.15) + (hoch ? Math.sin(zeit * 2) * 0.03 : 0));
    if (heil > 0 && Math.floor(heil * 10) % 2) c.globalAlpha = 0.45;
    c.fillStyle = "rgba(255,255,255,.45)"; c.beginPath(); c.ellipse(0, d * 0.12, d * 1.25, d * 1.12, 0, 0, Math.PI * 2); c.fill();
    c.strokeStyle = "#4a1808"; c.lineWidth = Math.max(3, k * 0.06);
    for (let i = 0; i < 5; i++) { c.fillStyle = i % 2 ? "#c98a4b" : "#b97a3e"; c.beginPath(); c.roundRect(-d, -d + i * d * 0.4, d * 2, d * 0.4, d * 0.16); c.fill(); c.stroke(); }
    leute.forEach((sid, i) => {
      const w = leute.length === 1 ? 0 : i / leute.length * Math.PI * 2 - Math.PI / 2, r = leute.length === 1 ? 0 : d * 0.52, px = Math.cos(w) * r, py = Math.sin(w) * r, R = d * (leute.length > 4 ? 0.3 : 0.36);
      const s = spielerVon(z, sid);
      c.fillStyle = s.farbe; c.beginPath(); c.arc(px, py, R, 0, Math.PI * 2); c.fill(); c.stroke(); zeichen(c, s.symbol, px, py, R * 1.35);
    });
    c.restore();
  }

  tafel(box, melde, logik, zeichne, { haft });

  function kopfZeigen() {
    const t = z.tv;
    g.kopf.replaceChildren(el("span", { class: "mm-runde", text: `🛟 Fahrt ${t.fahrt}/${t.fahrten}` }),
      el("span", { class: "mm-spieler", text: "❤️".repeat(Math.max(0, t.herzen)) + "🖤".repeat(Math.max(0, t.herzen_max - t.herzen)) }),
      el("span", { class: "mm-spieler", text: `⭐ ${t.sterne} von ${t.ziel}` }),
      ...t.teilnehmer.filter((sid) => sid !== "tv" || t.tv_mit).map((sid) => { const s = spielerVon(z, sid); return el("span", { class: "mm-spieler", style: `border-color:${s.farbe}`, text: `${s.symbol} ${s.name}` }); }),
      el("span", { class: "mm-zeit", text: t.phase === "fahren" ? `⏳ ${t.rest} s` : "" }));
    g.gross.textContent = t.phase === "zeigen" ? (t.rest > 0 ? String(t.rest) : "Los!") : t.phase === "auswerten" ? (t.geschafft ? "🌟 Geschafft!" : "🌊 Fast!") : "";
    g.gross.hidden = !g.gross.textContent;
    box.querySelector(".mm-tafel").dataset.tvWartet = t.teilnehmer.includes("tv") && !(t.tv_mit || tvMit) && t.phase !== "auswerten" ? "ja" : "nein";
  }

  return {
    aktualisiere(neu) { z = neu; if (z.tv.saat !== saat) neueFahrt(); kopfZeigen(); },
    taste(t) {
      if (!lenk.taste(t)) return t === "Enter" || t === " ";
      if (z?.tv.teilnehmer.includes("tv") && !z.tv.tv_mit && !tvMit) { tvMit = true; melde({ art: "tv_mit" }); }
      return true;
    },
    stopp() { haft.alles(); },
  };
}
