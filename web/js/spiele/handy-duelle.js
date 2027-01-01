/* FernsehFranzi 8.1 – Ball-Duell und Sternen-Abwehr am Fernseher (Handyspiele mit Neige-Steuerung, vorher „Zu zweit“).
 *
 * Wie beim Murmel-Labyrinth verwaltet der Server (raum.py, Klassen BallDuell und SternenAbwehr) Runden, Paarungen und
 * Punkte; diese Tafeln rechnen und zeichnen das Spiel und melden Tore, Treffer und Wellen an den Server.
 * Lenken: Handys neigen (oder Finger aufs Lenkfeld), das Kind am Fernseher mit den Pfeilen (Pfeile = immer Navigation).
 * Beim Ball-Duell lenkt ↑ ↓ den Schläger, bei der Sternen-Abwehr ← →. Start-Knopf / P hält auch die Uhr des Servers an.
 * Grafik: „sparsam“ flach, „hoch“ mit Ball-Spur, Funkeln und Explosionen. v9 P19: Bilder aus web/bilder/spiele/duelle/, je Größe einmal vorgezeichnet. */
import { el, stufe } from "../gemeinsam.js";
import { ton, hafter, canvasScharf } from "./kern.js";
import { lenkwerte, rueckmeldung } from "./neigung.js";
import { gefaerbt, sparGrund, zeichen } from "./spielgrafik.js";   /* v9 P19 */

export const spielerVon = (z, sid) => z.spieler.find((p) => p.id === sid) || { id: sid, symbol: "❔", farbe: "#ccc", name: "?" };

/* v9 P19: Bilder einmal laden; stempel() liefert sie fertig verkleinert (und in Spielerfarbe) - je Bild nur noch kopieren */
const BILDER = {};
const bild = (pfad) => { if (!BILDER[pfad]) { BILDER[pfad] = new Image(); BILDER[pfad].src = `/bilder/spiele/${pfad}`; } return BILDER[pfad]; };
const STEMPEL = new Map();
function stempel(pfad, b, h, farbe = "") {
  const i = bild(pfad);
  if (!i.complete || !i.naturalWidth) return null;
  const s = `${pfad}|${Math.round(b)}|${Math.round(h)}|${farbe}`;
  if (!STEMPEL.has(s)) { if (STEMPEL.size > 60) STEMPEL.clear(); STEMPEL.set(s, gefaerbt(i, farbe, b, h)); }
  return STEMPEL.get(s);
}

/** Gemeinsames Gerüst: Kopfzeile, Feld mit Leinwand, großer Text (Countdown), Größe folgt dem Feld. */
export function geruest(box, haft, beiGroesse) {
  const leinwand = el("canvas", { class: "mm-leinwand" });
  const kopf = el("div", { class: "mm-kopf" });
  const gross = el("div", { class: "mm-gross" });
  const feld = el("div", { class: "mm-feld" }, leinwand, gross);
  box.replaceChildren(el("div", { class: "mm-tafel" }, kopf, feld));
  const g = { leinwand, kopf, gross, ctx: null, B: 640, H: 360, grund: sparGrund(leinwand) };
  const groesse = () => {
    const r = feld.getBoundingClientRect();
    g.B = Math.max(320, Math.floor(r.width)); g.H = Math.max(200, Math.floor(r.height));
    g.ctx = canvasScharf(leinwand, g.B, g.H); g.grund.alles();
    beiGroesse?.();
  };
  if (typeof ResizeObserver === "function") {
    const beob = new ResizeObserver(groesse);
    beob.observe(feld);
    haft.weg(() => beob.disconnect());
  } else haft.an(window, "resize", groesse);
  groesse();
  return g;
}

/* ================================================================ Ball-Duell */
const FB = 16, FH = 9;                         /* Feld in Einheiten (16:9) */
const SCHLAEGER_H = 2.3, SCHLAEGER_X = 0.7, SCHLAEGER_TEMPO = 11, BALL_R = 0.28;
const BALL_START = 7, BALL_MAX = 17, BALL_PLUS = 1.07;

export function ballTafel(box, melde) {
  const haft = hafter();
  const lenk = lenkwerte();
  haft.weg(() => lenk.stopp());
  const fuehl = rueckmeldung(melde);
  const g = geruest(box, haft);
  let z = null, phase = "", match = 0, ball = null, wartenBis = 0, spur = [];
  const schlaeger = { links: FH / 2, rechts: FH / 2 };

  function anstoss(richtung) {
    const winkel = (Math.random() - 0.5) * 0.9;
    ball = { x: FB / 2, y: FH / 2, vx: Math.cos(winkel) * BALL_START * richtung, vy: Math.sin(winkel) * BALL_START };
    spur = [];
    wartenBis = performance.now() + 900;
  }

  function logik() {
    if (!z || !ball) return;
    const dt = 1 / 60;
    lenk.takt(dt);
    const [a, b] = z.tv.paar;
    for (const [seite, sid] of [["links", a], ["rechts", b]]) {
      const y = lenk.wert(sid)[1];
      schlaeger[seite] = Math.max(SCHLAEGER_H / 2, Math.min(FH - SCHLAEGER_H / 2, schlaeger[seite] + y * SCHLAEGER_TEMPO * dt));
    }
    if (phase !== "spielen" || performance.now() < wartenBis) return;
    ball.x += ball.vx * dt; ball.y += ball.vy * dt;
    if (ball.y < BALL_R) { ball.y = BALL_R; ball.vy = Math.abs(ball.vy); ton("bewegen", { laut: 0.05 }); }
    if (ball.y > FH - BALL_R) { ball.y = FH - BALL_R; ball.vy = -Math.abs(ball.vy); ton("bewegen", { laut: 0.05 }); }
    const prall = (seite, x, richtung) => {
      const sy = schlaeger[seite];
      if (Math.abs(ball.y - sy) > SCHLAEGER_H / 2 + BALL_R || Math.abs(ball.x - x) > BALL_R + 0.15) return;
      const tempo = Math.min(BALL_MAX, Math.hypot(ball.vx, ball.vy) * BALL_PLUS);
      const winkel = ((ball.y - sy) / (SCHLAEGER_H / 2)) * 0.9;          /* Rand des Schlägers = steiler */
      ball.vx = Math.cos(winkel) * tempo * richtung; ball.vy = Math.sin(winkel) * tempo;
      ball.x = x + richtung * (BALL_R + 0.16);
      ton("punkt", { laut: 0.08 });
      fuehl(seite === "links" ? a : b, "gut");
    };
    if (ball.vx < 0) prall("links", SCHLAEGER_X, 1); else prall("rechts", FB - SCHLAEGER_X, -1);
    if (stufe() === "hoch") { spur.push([ball.x, ball.y]); if (spur.length > 10) spur.shift(); }
    if (ball.x < -BALL_R || ball.x > FB + BALL_R) {
      const torschuetze = ball.x < 0 ? b : a;
      ton("sieg");
      melde({ art: "tor", sid: torschuetze });
      fuehl(torschuetze, "sieg"); fuehl(torschuetze === a ? b : a, "schlecht");
      anstoss(ball.x < 0 ? -1 : 1);                       /* wer das Tor bekommen hat, bekommt den Ball */
    }
  }

  function zeichne() {
    const c = g.ctx;
    if (!c || !z) return;
    const k = Math.min(g.B / FB, g.H / FH), ox = (g.B - k * FB) / 2, oy = (g.H - k * FH) / 2;
    const f = g.leinwand.width / g.B;                       /* Bildpunkte je Einheit (scharfe Leinwand) */
    const tisch = stempel("duelle/tisch.jpg", k * FB * f, k * FH * f);
    if (tisch) { g.grund.male(c, tisch, ox, oy); }
    else { c.fillStyle = "#2f9a72"; c.fillRect(ox, oy, k * FB, k * FH); }
    const [a, b] = z.tv.paar;
    for (const [seite, sid, x] of [["links", a, SCHLAEGER_X], ["rechts", b, FB - SCHLAEGER_X]]) {
      const s = spielerVon(z, sid);
      const wartet = sid === "tv" && phase === "zeigen";
      c.globalAlpha = wartet ? 0.8 : 1;
      const px = ox + (x - 0.16) * k, py = oy + (schlaeger[seite] - SCHLAEGER_H / 2) * k, st = stempel("duelle/schlaeger.png", 0.32 * k * f, SCHLAEGER_H * k * f, s.farbe);
      c.fillStyle = "rgba(10,40,30,.3)"; c.fillRect(px + 0.09 * k, py + 0.12 * k, 0.32 * k, SCHLAEGER_H * k);
      if (st) c.drawImage(st, px, py, 0.32 * k, SCHLAEGER_H * k); else { c.fillStyle = s.farbe; c.fillRect(px, py, 0.32 * k, SCHLAEGER_H * k); }
      c.globalAlpha = 1;
      const ex = ox + (seite === "links" ? x + 0.75 : x - 0.75) * k, ey = oy + schlaeger[seite] * k;
      g.grund.stelle(px, py, 0.42 * k, (SCHLAEGER_H + 0.13) * k); g.grund.stelle(ex - k * 0.5, ey - k * 0.5, k, k);
      zeichen(c, s.symbol, ex, ey, k * 0.7);
    }
    if (ball) {
      for (const [x, y] of [[ball.x, ball.y], ...spur]) g.grund.stelle(ox + (x - 0.4) * k, oy + (y - 0.4) * k, k * 0.95, k * 0.95);
      spur.forEach(([x, y], i) => {
        c.globalAlpha = (i + 1) / spur.length * 0.3; c.fillStyle = "#fff";
        c.beginPath(); c.arc(ox + x * k, oy + y * k, BALL_R * k * 0.8, 0, Math.PI * 2); c.fill();
      });
      c.globalAlpha = 1; c.fillStyle = "rgba(10,40,30,.3)";
      const r = BALL_R * k, st = stempel("duelle/ball.png", r * 2.2 * f, r * 2.2 * f);
      c.beginPath(); c.arc(ox + ball.x * k + r * 0.35, oy + ball.y * k + r * 0.5, r, 0, Math.PI * 2); c.fill();
      if (st) c.drawImage(st, ox + ball.x * k - r * 1.1, oy + ball.y * k - r * 1.1, r * 2.2, r * 2.2);
      else { c.fillStyle = "#fff"; c.beginPath(); c.arc(ox + ball.x * k, oy + ball.y * k, r, 0, Math.PI * 2); c.fill(); }
    }
  }

  function kopfZeigen() {
    const t = z.tv, [a, b] = t.paar;
    const teil = (sid) => { const s = spielerVon(z, sid); return el("span", { class: "mm-spieler", style: `border-color:${s.farbe}` }, `${s.symbol} ${s.name} `, el("b", { text: String(t.stand[sid] ?? 0) })); };
    const warten = t.schlange.map((sid) => spielerVon(z, sid).symbol).join(" ");
    g.kopf.replaceChildren(el("span", { class: "mm-runde", text: `🏓 Match ${t.match}/${t.matches}` }), teil(a), el("span", { text: ":" }), teil(b),
      warten ? el("small", { text: `Als Nächstes: ${warten}` }) : "",
      el("span", { class: "mm-zeit", text: t.phase === "spielen" ? `bis ${t.ziel} · ⏳ ${t.rest} s` : "" }));
    const sieger = t.sieger ? spielerVon(z, t.sieger) : null;
    g.gross.textContent = t.phase === "zeigen" ? (t.rest > 0 ? String(t.rest) : "Los!")
      : t.phase === "auswerten" ? (sieger ? `🏆 ${sieger.symbol} ${sieger.name}` : "Unentschieden!") : "";
    g.gross.hidden = !g.gross.textContent;
  }

  const steuer = haft.takt(1000 / 60, logik, zeichne);
  steuer.pausierbar = true;
  steuer.beiPause = (an) => melde({ art: "pause", an });

  return {
    aktualisiere(neu) {
      z = neu;
      const t = z.tv;
      if (t.match !== match || (t.phase === "zeigen" && phase !== "zeigen")) {
        match = t.match;
        schlaeger.links = schlaeger.rechts = FH / 2;
        anstoss(t.aufschlag || 1);
      }
      if (t.phase === "spielen" && phase === "zeigen") wartenBis = performance.now() + 300;
      phase = t.phase;
      kopfZeigen();
    },
    taste(t) {
      if (t === "ArrowLeft" || t === "ArrowRight") return true;      /* nur ↑ ↓ lenken - ← → nichts tun lassen */
      return lenk.taste(t) || t === "Enter" || t === " ";
    },
    stopp() { haft.alles(); },
  };
}

/* ================================================================ Sternen-Abwehr */
const SCHIFF_TEMPO = 0.75, SCHUSS_S = 0.42, HERZEN = 3;
const FEIND_FARBEN = ["#ff7eb6", "#ffd23f", "#7fd4ff", "#a5ff7f"];

/** Kleiner Zufall aus der Saat (gleich für alle Wellen einer Runde). */
function zufall(saat) {
  let s = saat >>> 0 || 1;
  return () => { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return ((s >>> 0) % 100000) / 100000; };
}

export function abwehrTafel(box, melde) {
  const haft = hafter();
  const lenk = lenkwerte();
  haft.weg(() => lenk.stopp());
  const fuehl = rueckmeldung(melde);
  const g = geruest(box, haft);
  let z = null, welle = 0, phase = "", gemeldet = false, tvMit = false, herzen = HERZEN, wackeln = 0, rnd = Math.random;
  let schiffe = new Map(), feinde = [], schuesse = [], bomben = [], funken = [], richtung = 1, tempo = 0.08;
  const himmel = Array.from({ length: 70 }, () => [Math.random(), Math.random(), Math.random() * 1.6 + 0.4]);

  function neueWelle() {
    const t = z.tv;
    rnd = zufall(t.saat + t.welle * 7919);
    const reihen = Math.min(5, 2 + t.welle), spalten = 8;
    feinde = [];
    for (let r = 0; r < reihen; r++) for (let c = 0; c < spalten; c++) {
      feinde.push({ x: 0.14 + c * 0.09, y: 0.08 + r * 0.075, art: (r + t.welle) % FEIND_FARBEN.length, leben: t.stufe === 2 && r === 0 ? 2 : 1 });
    }
    richtung = 1;
    tempo = 0.06 * (1 + (t.welle - 1) * 0.22) * (t.stufe === 2 ? 1.3 : 1);
    schuesse = []; bomben = []; gemeldet = false;
    if (t.welle === 1) herzen = HERZEN;
    t.teilnehmer.forEach((sid, i) => {
      if (!schiffe.has(sid)) schiffe.set(sid, { sid, x: (i + 1) / (t.teilnehmer.length + 1), nachladen: Math.random() * SCHUSS_S });
    });
  }

  const aktiv = (sch) => sch.sid !== "tv" || z.tv.tv_mit || tvMit;

  function logik() {
    if (!z) return;
    const dt = 1 / 30;
    lenk.takt(dt);
    for (const sch of schiffe.values()) {
      const [lx] = aktiv(sch) ? lenk.wert(sch.sid) : [0];
      sch.x = Math.max(0.04, Math.min(0.96, sch.x + lx * SCHIFF_TEMPO * dt));
    }
    for (const f of funken) f.alt += dt;
    funken = funken.filter((f) => f.alt < 0.5);
    wackeln = Math.max(0, wackeln - dt);
    if (phase !== "kampf" || gemeldet) return;
    for (const sch of schiffe.values()) {
      if (!aktiv(sch)) continue;
      sch.nachladen -= dt;
      if (sch.nachladen <= 0) { sch.nachladen = SCHUSS_S; schuesse.push({ x: sch.x, y: 0.88, sid: sch.sid }); }
    }
    let rand = false;
    for (const f of feinde) { f.x += richtung * tempo * dt; if (f.x < 0.03 || f.x > 0.97) rand = true; }
    if (rand) { richtung *= -1; for (const f of feinde) f.y += 0.035; }
    if (feinde.length && rnd() < (0.02 + z.tv.welle * 0.006) * (z.tv.stufe === 2 ? 1.4 : 1)) {
      const f = feinde[Math.floor(rnd() * feinde.length)];
      bomben.push({ x: f.x, y: f.y + 0.03 });
    }
    for (const s of schuesse) s.y -= 1.1 * dt;
    for (const b of bomben) b.y += 0.38 * dt;
    for (const s of schuesse) {
      const f = feinde.find((x) => Math.abs(x.x - s.x) < 0.028 && Math.abs(x.y - s.y) < 0.03);
      if (!f) continue;
      s.weg = true;
      if (--f.leben > 0) { ton("bewegen", { laut: 0.05 }); continue; }
      f.weg = true;
      ton("punkt", { laut: 0.07 });
      melde({ art: "treffer", sid: s.sid });
      if (stufe() === "hoch") funken.push({ x: f.x, y: f.y, farbe: FEIND_FARBEN[f.art], alt: 0 });
    }
    for (const b of bomben) {
      for (const sch of schiffe.values()) {
        if (!b.weg && aktiv(sch) && Math.abs(b.x - sch.x) < 0.03 && b.y > 0.86 && b.y < 0.96) {
          b.weg = true; herzen--; wackeln = 0.4; ton("fehler"); fuehl(sch.sid, "stoss");
        }
      }
    }
    feinde = feinde.filter((f) => !f.weg);
    schuesse = schuesse.filter((s) => !s.weg && s.y > 0);
    bomben = bomben.filter((b) => !b.weg && b.y < 1);
    if (!feinde.length) { gemeldet = true; ton("sieg"); melde({ art: "welle", welle: z.tv.welle }); fuehl("alle", "sieg"); }
    else if (herzen <= 0 || feinde.some((f) => f.y > 0.8)) { gemeldet = true; ton("verloren"); melde({ art: "gelandet" }); fuehl("alle", "schlecht"); }
  }

  function zeichne() {
    const c = g.ctx;
    if (!c || !z) return;
    const B = g.B, H = g.H, hoch = stufe() === "hoch";
    c.save();
    if (hoch && wackeln > 0) c.translate((Math.random() - 0.5) * 8, 0);
    const f_ = g.leinwand.width / B, breit = Math.max(B, H * 16 / 9), hinten = stempel("gemalt/weltall.jpg", breit * f_, breit * 9 / 16 * f_);
    if (wackeln > 0) g.grund.alles();
    if (hinten) g.grund.male(c, hinten, (B - breit) / 2, H - breit * 9 / 16); else { c.fillStyle = "#1a1c52"; c.fillRect(-10, 0, B + 20, H); }
    if (wackeln > 0) { g.grund.alles(); c.fillStyle = "rgba(200,40,40,.35)"; c.fillRect(-10, 0, B + 20, H); }
    c.fillStyle = "#fff6d8";
    const zeit = performance.now() / 1000;
    if (hoch) for (const [x, y, r] of himmel) { c.globalAlpha = 0.5 + 0.5 * Math.sin(zeit * r * 2 + x * 9); c.fillRect(x * B, y * H * 0.8, r + 1, r + 1); g.grund.stelle(x * B, y * H * 0.8, r + 1, r + 1); }
    c.globalAlpha = 1;
    const fb = Math.max(18, B * 0.024), fh = fb * 0.6;
    for (const f of feinde) {
      const x = f.x * B, y = f.y * H;
      g.grund.stelle(x - fb * 1.25, y - fb * 1.25, fb * 2.5, fb * 2.5);
      const d = fb * 1.9, wipp = hoch ? Math.sin(zeit * 4 + f.x * 20) * fb * 0.08 : 0, st = stempel(`duelle/feind-${f.art + 1}.png`, d * f_, d * f_);
      if (st) c.drawImage(st, x - d / 2, y - d / 2 + wipp, d, d);
      else { c.fillStyle = FEIND_FARBEN[f.art]; c.beginPath(); c.ellipse(x, y, fb, fh, 0, 0, Math.PI * 2); c.fill(); }
      if (f.leben > 1) { c.strokeStyle = "rgba(190,240,255,.9)"; c.lineWidth = 3; c.beginPath(); c.arc(x, y + wipp, d * 0.56, 0, Math.PI * 2); c.stroke(); }   /* Schutzblase: zwei Treffer */
    }
    for (const f of funken) {
      c.globalAlpha = 1 - f.alt / 0.5; c.fillStyle = f.farbe;
      for (let i = 0; i < 6; i++) { const w = i / 6 * Math.PI * 2, r = f.alt * B * 0.08; c.fillRect(f.x * B + Math.cos(w) * r, f.y * H + Math.sin(w) * r, 4, 4); }
      g.grund.stelle(f.x * B - f.alt * B * 0.08, f.y * H - f.alt * B * 0.08, f.alt * B * 0.16 + 6, f.alt * B * 0.16 + 6);
    }
    c.globalAlpha = 1;
    const sx = stempel("duelle/schuss.png", 10 * f_, 22 * f_), bx = stempel("duelle/bombe.png", 20 * f_, 20 * f_);
    for (const s of schuesse) g.grund.stelle(s.x * B - 6, s.y * H - 17, 12, 24);
    for (const b of bomben) g.grund.stelle(b.x * B - 11, b.y * H - 12, 22, 22);
    c.fillStyle = "#ffe27a"; for (const s of schuesse) if (sx) c.drawImage(sx, s.x * B - 5, s.y * H - 16, 10, 22); else c.fillRect(s.x * B - 2, s.y * H - 10, 4, 12);
    c.fillStyle = "#ff6b6b"; for (const b of bomben) if (bx) c.drawImage(bx, b.x * B - 10, b.y * H - 11, 20, 20); else c.fillRect(b.x * B - 3, b.y * H - 6, 6, 10);
    const sb = Math.max(20, B * 0.022);
    for (const sch of schiffe.values()) {
      const s = spielerVon(z, sch.sid), x = sch.x * B, y = H * 0.91;
      c.globalAlpha = aktiv(sch) ? 1 : 0.3;
      g.grund.stelle(x - sb * 1.3, y - sb * 1.8, sb * 2.6, sb * 3.8);
      const d = sb * 2.4, st = stempel("duelle/schiff.png", d * f_, d * f_, s.farbe);
      if (st) c.drawImage(st, x - d / 2, y - sb * 1.7, d, d);
      else { c.fillStyle = s.farbe; c.beginPath(); c.moveTo(x, y - sb * 1.2); c.lineTo(x - sb, y + sb * 0.4); c.lineTo(x + sb, y + sb * 0.4); c.closePath(); c.fill(); }
      zeichen(c, s.symbol, x, y + sb * 1.0, sb * 0.9);
    }
    c.globalAlpha = 1;
    c.restore();
  }

  function kopfZeigen() {
    const t = z.tv;
    g.kopf.replaceChildren(el("span", { class: "mm-runde", text: `👾 Welle ${t.welle}/${t.wellen}` }),
      el("span", { class: "mm-spieler", text: "❤️".repeat(Math.max(0, herzen)) + "🖤".repeat(Math.max(0, HERZEN - herzen)) }),
      ...t.teilnehmer.map((sid) => { const s = spielerVon(z, sid); return el("span", { class: "mm-spieler", style: `border-color:${s.farbe}` }, `${s.symbol} ${s.name} `, el("b", { text: `⭐${t.treffer[sid] || 0}` })); }),
      el("span", { class: "mm-zeit", text: t.phase === "kampf" ? `⏳ ${t.rest} s` : "" }));
    g.gross.textContent = t.phase === "zeigen" ? (t.rest > 0 ? `Welle ${t.welle}` : "Los!")
      : t.phase === "auswerten" ? (t.geschafft ? "🌟 Geschafft!" : "👾 Gelandet!") : "";
    g.gross.hidden = !g.gross.textContent;
    box.querySelector(".mm-tafel").dataset.tvWartet = t.teilnehmer.includes("tv") && !(t.tv_mit || tvMit) && t.phase !== "auswerten" ? "ja" : "nein";
  }

  const steuer = haft.takt(1000 / 30, logik, zeichne);
  steuer.pausierbar = true;
  steuer.beiPause = (an) => melde({ art: "pause", an });

  return {
    aktualisiere(neu) {
      z = neu;
      if (z.tv.welle !== welle) { welle = z.tv.welle; neueWelle(); }
      phase = z.tv.phase;
      kopfZeigen();
    },
    taste(t) {
      if (t === "ArrowUp" || t === "ArrowDown") return true;          /* nur ← → lenken */
      if (!lenk.taste(t)) return t === "Enter" || t === " ";
      if (z && z.tv.teilnehmer.includes("tv") && !z.tv.tv_mit && !tvMit) { tvMit = true; melde({ art: "tv_mit" }); }
      return true;
    },
    stopp() { haft.alles(); },
  };
}
