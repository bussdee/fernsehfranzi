/* FernsehFranzi 10.0 - Bildschirmschoner „Franzis Bautrupp“: Kleine Franzis in vielen Farben bauen jede Minute die Uhr um.
 * Sie kommen mit Leitern, holen die leuchtenden Stücke ab, reichen sie weiter und setzen sie neu ein.
 *
 * Ablauf: bautrupp-plan.js (nach SegmentCrew, MIT-Lizenz). Die Franzis, die Uhr und die Baustelle sind selbst gezeichnet.
 * Sparsam: Hintergrund und feste Stücke liegen fertig auf einer zweiten Leinwand. Gezeichnet wird nur, wo sich etwas bewegt,
 * und nur rund 20 Sekunden je Minute; dazwischen blinkt bloß der Doppelpunkt. Nach jedem Umbau rückt das Bild ein Stück,
 * damit sich am Fernseher nichts einbrennt.
 */
import { WECHSEL, ZIFFER_X, gesicht, planen, fest, haltung } from "./bautrupp-plan.js";

const SICHT = { x: -24, y: 32, b: 368, h: 207 };                                                        /* Ausschnitt der Baustelle, 16:9 */
const STUECK = [[-21, 0], [-16, -5.4], [16, -5.4], [21, 0], [16, 5.4], [-16, 5.4]];
const FARBEN = ["#ff8a5c", "#5cc8ff", "#8fd66b", "#c79bff", "#ffd24a", "#ff8fb8", "#4fd8c0", "#f4f1e6"];
const TUSCHE = "#151a2e";
const BILDER = { hoch: 60, sparsam: 20, aus: 0 };

export function bautrupp(box, { zeit = () => new Date(), saat = () => (Math.random() * 4294967296) >>> 0 } = {}) {
  const stufe = document.documentElement.dataset.animation || "sparsam", hoch = stufe === "hoch", bps = BILDER[stufe] ?? 20;
  const B = hoch ? Math.min(1920, Math.round(innerWidth * (devicePixelRatio || 1))) : 1280, H = Math.round(B * 9 / 16), mass = B / SICHT.b;
  const neu = (b, h) => { const c = document.createElement("canvas"); c.width = b; c.height = h; return [c, c.getContext("2d")]; };
  const [leinwand, g] = neu(B, H), [grund, gg] = neu(B, H), [leer, gl] = neu(B, H);
  leinwand.className = "bt-bild";
  box.append(leinwand);
  const einheit = (c) => c.setTransform(mass, 0, 0, mass, -SICHT.x * mass, -SICHT.y * mass);
  for (const c of [g, gg, gl]) einheit(c);
  let figuren = [], stueck = null, plan = null, planFuer = 0, steht = null, punkteAn = null, uhr = 0, rahmen = 0, laeuft = true, alteFlecken = [], tag = "", letztes = 0, farbstart = 0, gast = null;

  /* ---------------------------------------------------------------- Vorrat: einmal zeichnen, dann nur noch kopieren */
  function baustelle() {
    const v = gl.createLinearGradient(0, SICHT.y, 0, SICHT.y + SICHT.h);
    v.addColorStop(0, "#070a16"); v.addColorStop(.75, "#111936"); v.addColorStop(1, "#1a2446");
    gl.fillStyle = v; gl.fillRect(SICHT.x, SICHT.y, SICHT.b, SICHT.h);
    let z = 7; const r = () => (z = (z * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 46; i++) { gl.fillStyle = `rgba(205, 215, 255, ${(.1 + r() * .3).toFixed(2)})`; gl.beginPath(); gl.arc(SICHT.x + r() * SICHT.b, SICHT.y + r() * 120, .3 + r() * .5, 0, 7); gl.fill(); }
    /* Stadt im Hintergrund, zwei Kräne */
    gl.fillStyle = "#0d1430";
    for (let x = SICHT.x; x < SICHT.x + SICHT.b;) { const b = 12 + r() * 20, h = 14 + r() * 40; gl.fillRect(x, 222 - h, b + .5, h); x += b; }
    gl.strokeStyle = "#0d1430"; gl.lineWidth = 2;
    for (const [x, s, oben] of [[4, 1, 58], [330, -1, 50]]) {
      gl.beginPath(); gl.moveTo(x, 222); gl.lineTo(x, oben); gl.moveTo(x - 16 * s, oben + 6); gl.lineTo(x + 62 * s, oben + 6); gl.moveTo(x, oben); gl.lineTo(x + 56 * s, oben + 6); gl.moveTo(x, oben); gl.lineTo(x - 14 * s, oben + 6);
      gl.moveTo(x + 48 * s, oben + 6); gl.lineTo(x + 48 * s, oben + 24); gl.stroke();
    }
    /* Boden: Gerüstbrett mit Warnstreifen */
    gl.fillStyle = "#2b3152"; gl.fillRect(SICHT.x, 224, SICHT.b, 3);
    gl.fillStyle = "#141a30"; gl.fillRect(SICHT.x, 227, SICHT.b, 20);
    gl.save(); gl.beginPath(); gl.rect(SICHT.x, 229, SICHT.b, 5); gl.clip();
    gl.fillStyle = "#4b4220"; gl.fillRect(SICHT.x, 229, SICHT.b, 5); gl.fillStyle = "#10141f";
    for (let x = SICHT.x - 10; x < SICHT.x + SICHT.b; x += 12) { gl.beginPath(); gl.moveTo(x, 234); gl.lineTo(x + 5, 229); gl.lineTo(x + 11, 229); gl.lineTo(x + 6, 234); gl.fill(); }
    gl.restore();
  }
  function stueckMalen() {
    const [c, s] = neu(Math.ceil(56 * mass), Math.ceil(26 * mass));
    s.setTransform(mass, 0, 0, mass, 28 * mass, 13 * mass);
    const form = () => { s.beginPath(); STUECK.forEach(([x, y], i) => (i ? s.lineTo(x, y) : s.moveTo(x, y))); s.closePath(); };
    s.lineJoin = "round";
    s.shadowColor = "rgba(255, 196, 92, .75)"; s.shadowBlur = 5 * mass; form(); s.fillStyle = "#ffcf73"; s.fill(); s.shadowBlur = 0;
    const v = s.createLinearGradient(0, -5.4, 0, 5.4); v.addColorStop(0, "#fff3cf"); v.addColorStop(.5, "#ffd985"); v.addColorStop(1, "#f2a948");
    form(); s.fillStyle = v; s.fill(); s.strokeStyle = "#b86f24"; s.lineWidth = .9; s.stroke();
    s.strokeStyle = "rgba(255, 255, 255, .85)"; s.lineWidth = 1.1; s.lineCap = "round"; s.beginPath(); s.moveTo(-14, -2.8); s.lineTo(13, -2.8); s.stroke();
    return c;
  }
  const stueckAn = (c, x, y, winkel) => { c.save(); c.translate(x, y); if (winkel) c.rotate(winkel); c.drawImage(stueck, -28, -13, 56, 26); c.restore(); };
  /** Kopf einer Franzi: Fernseher mit Gesicht, Antennen und Bauhelm. blick: -1, 0, 1 */
  function kopfMalen(farbe, blick, zu) {
    const [c, k] = neu(Math.ceil(32 * mass), Math.ceil(34 * mass));
    k.setTransform(mass, 0, 0, mass, 16 * mass, 30 * mass);                                     /* Ursprung: unten in der Mitte des Kastens */
    k.lineJoin = k.lineCap = "round";
    const rund = (x, y, b, h, r) => { k.beginPath(); k.roundRect(x, y, b, h, r); };
    k.strokeStyle = TUSCHE; k.lineWidth = 2; k.beginPath(); k.moveTo(-5, -18); k.lineTo(-8.5, -25); k.moveTo(5, -18); k.lineTo(8.5, -25); k.stroke();
    k.strokeStyle = "#aeb6c8"; k.lineWidth = .9; k.stroke();
    for (const x of [-8.5, 8.5]) { k.beginPath(); k.arc(x, -25.6, 1.9, 0, 7); k.fillStyle = "#ff9a4d"; k.fill(); k.strokeStyle = TUSCHE; k.lineWidth = .8; k.stroke(); }
    const v = k.createLinearGradient(0, -17, 0, 0); v.addColorStop(0, "#ffffff"); v.addColorStop(.28, farbe); v.addColorStop(1, farbe);
    rund(-10.5, -17, 21, 17, 4.6); k.fillStyle = farbe; k.fill(); k.globalAlpha = .45; k.fillStyle = v; k.fill(); k.globalAlpha = 1; k.strokeStyle = TUSCHE; k.lineWidth = 1.3; k.stroke();
    rund(-8, -14, 16, 11, 2.8); k.fillStyle = "#141722"; k.fill();
    const s = blick * 1.5;
    k.fillStyle = "#fff"; k.strokeStyle = "#fff"; k.lineWidth = 1;
    for (const x of [-3.3, 3.3]) { if (zu) { k.beginPath(); k.arc(x + s, -9.9, 1.3, .2, Math.PI - .2); k.stroke(); } else { k.beginPath(); k.ellipse(x + s, -9.9, 1.35, 1.85, 0, 0, 7); k.fill(); } }
    k.beginPath(); k.arc(s, -7.4, 2.4, .35, Math.PI - .35); k.stroke();
    k.fillStyle = "rgba(255, 130, 150, .8)"; for (const x of [-6, 6]) { k.beginPath(); k.ellipse(x + s * .6, -6.9, 1.1, .7, 0, 0, 7); k.fill(); }
    /* Bauhelm */
    k.beginPath(); k.moveTo(-8.2, -16.2); k.bezierCurveTo(-8, -23.6, 8, -23.6, 8.2, -16.2); k.closePath(); k.fillStyle = "#ffd23f"; k.fill(); k.strokeStyle = TUSCHE; k.lineWidth = 1.1; k.stroke();
    k.fillStyle = "#fff0a8"; k.beginPath(); k.ellipse(-3.2, -19, 1.9, 1.1, -.5, 0, 7); k.fill();
    rund(-10.4 + blick, -17.1, 20.8, 2.2, 1.1); k.fillStyle = "#f5b81f"; k.fill(); k.strokeStyle = TUSCHE; k.lineWidth = .9; k.stroke();
    return c;
  }
  function figurenMalen() {
    figuren = FARBEN.map((f) => ({ farbe: f, bilder: new Map() }));
  }
  const kopf = (f, blick, zu) => { const s = `${blick}|${zu}`; if (!f.bilder.has(s)) f.bilder.set(s, kopfMalen(f.farbe, blick, zu)); return f.bilder.get(s); };

  /* ---------------------------------------------------------------- Bewegte Teile */
  function leiterMalen(h) {
    if (h.leiter >= h.boden - 1) return;
    g.lineCap = "round"; g.strokeStyle = "#8a93ad"; g.lineWidth = 1.7; g.beginPath();
    for (const s of [-7, 7]) { g.moveTo(h.leiterX + s, h.leiter); g.lineTo(h.leiterX + s, h.boden); }
    for (let y = h.boden - 5; y > h.leiter + 1; y -= 8) { g.moveTo(h.leiterX - 7, y); g.lineTo(h.leiterX + 7, y); }
    g.stroke();
  }
  function franziMalen(h, f, nr, t, winkt = false) {
    const wippt = h.klettert ? 0 : Math.abs(h.schritt) * .9, x = h.x, y = h.fuss - 6 - wippt, s = h.schritt, blick = h.klettert ? 0 : h.richtung;
    const strich = (punkte, breite, farbe) => { g.strokeStyle = farbe; g.lineWidth = breite; g.beginPath(); punkte.forEach(([a, b], i) => (i ? g.lineTo(a, b) : g.moveTo(a, b))); g.stroke(); };
    g.lineCap = g.lineJoin = "round";
    /* Beine und Schuhe */
    for (const n of [-1, 1]) {
      const fx = x + n * 4.6 + (h.klettert ? 0 : n * s * 2.6), fy = h.fuss - 1.4 - (h.klettert ? Math.max(0, n * s) * 5 : Math.max(0, n * s) * 1.8);
      strich([[x + n * 4.4, y - 1], [fx, fy - .6]], 3.4, TUSCHE); strich([[x + n * 4.4, y - 1], [fx, fy - .6]], 1.7, "#aeb6c8");
      g.fillStyle = "#6b7596"; g.strokeStyle = TUSCHE; g.lineWidth = .9; g.beginPath(); g.ellipse(fx + blick * .8, fy, 3.1, 1.8, 0, 0, 7); g.fill(); g.stroke();
    }
    /* Arme: nach oben, wenn sie etwas trägt oder einsetzt, sonst schwingen sie mit */
    for (const n of [-1, 1]) {
      const schulter = [x + n * 10, y - 8];
      let ell, hand;
      if (h.traegt) { ell = [x + n * 13.6, y - 15]; hand = [h.last.x * .25 + (x + h.arm) * .75 + n * 8, h.last.y + 4.2]; }
      else if (winkt && n > 0) { ell = [x + 14, y - 12]; hand = [x + 15 + Math.sin(t / 130) * 2.6, y - 21]; }
      else if (h.klettert) { ell = [x + n * 12.6, y - 11]; hand = [x + n * 8.4, y - 16 - n * s * 4]; }
      else { ell = [x + n * 12.6, y - 4.4 + n * s]; hand = [x + n * 12 + s * n * 2 + h.arm, y - .6 - Math.abs(h.arm) * 1.4]; }
      strich([schulter, ell, hand], 3.6, TUSCHE); strich([schulter, ell, hand], 1.9, f.farbe);
      g.fillStyle = "#fff"; g.strokeStyle = TUSCHE; g.lineWidth = .9; g.beginPath(); g.arc(hand[0], hand[1], 1.9, 0, 7); g.fill(); g.stroke();
    }
    g.drawImage(kopf(f, blick, (t + nr * 977) % 3700 < 130), x - 16, y - 30, 32, 34);
  }
  const kasten = (h) => {
    let x0 = h.x - 21, x1 = h.x + 21, y0 = h.fuss - 42, y1 = h.boden + 3;
    if (h.traegt) { x0 = Math.min(x0, h.last.x - 29); x1 = Math.max(x1, h.last.x + 29); y0 = Math.min(y0, h.last.y - 29); y1 = Math.max(y1, h.last.y + 29); }
    if (h.leiter < h.boden) { x0 = Math.min(x0, h.leiterX - 9); x1 = Math.max(x1, h.leiterX + 9); y0 = Math.min(y0, h.leiter - 2); }
    return [x0, y0, x1, y1];
  };
  function flicken([x0, y0, x1, y1]) {                                                                       /* ganze Pixel, damit nichts verschwimmt */
    const a = Math.max(0, Math.floor((x0 - SICHT.x) * mass)), b = Math.max(0, Math.floor((y0 - SICHT.y) * mass)), c = Math.min(B, Math.ceil((x1 - SICHT.x) * mass)), d = Math.min(H, Math.ceil((y1 - SICHT.y) * mass));
    if (c > a && d > b) g.drawImage(grund, a, b, c - a, d - b, a, b, c - a, d - b);
  }

  /* ---------------------------------------------------------------- Uhr */
  function uhrMalen(f, punkte) {
    const stand = JSON.stringify(f);
    if (stand !== steht || punkte !== punkteAn) {
      const ganz = stand !== steht;
      gg.save(); gg.setTransform(1, 0, 0, 1, 0, 0);
      if (ganz) gg.drawImage(leer, 0, 0);
      else { const a = Math.floor((150 - SICHT.x) * mass), b = Math.floor((88 - SICHT.y) * mass), c = Math.ceil(20 * mass), d = Math.ceil(54 * mass); gg.drawImage(leer, a, b, c, d, a, b, c, d); }
      gg.restore();
      if (ganz) {
        gg.font = "600 9px 'FF Text', sans-serif"; gg.textAlign = "center"; gg.fillStyle = "#8f9bc0"; gg.fillText(tag, 160, 50);
        for (let z = 0; z < 4; z++) for (let i = 0; i < 7; i++) if (f[z] & (1 << i)) {
          const m = [[26, 71], [46, 94], [46, 136], [26, 159], [6, 136], [6, 94], [26, 115]][i];
          stueckAn(gg, ZIFFER_X[z] + m[0], m[1], i % 3 ? -Math.PI / 2 : 0);
        }
      }
      for (const y of [100, 130]) { gg.beginPath(); gg.arc(160, y, 4.2, 0, 7); gg.fillStyle = punkte ? "#ffd985" : "#262e50"; gg.fill(); }
      steht = stand; punkteAn = punkte;
      return ganz ? 2 : 1;
    }
    return 0;
  }

  function bild() {
    const d = zeit(), ms = d.getTime(), phase = ms % 60000, minute = ms - phase, t = phase >= 40000 ? phase - 50000 : phase + WECHSEL;
    if (phase >= 42000 && bps && planFuer !== minute + 60000) {
      const n = new Date(minute + 60000);
      plan = planen(gesicht(d.getHours(), d.getMinutes()), gesicht(n.getHours(), n.getMinutes()), saat());
      planFuer = minute + 60000; farbstart = Math.random() * FARBEN.length | 0;
    }
    const aktiv = plan && (planFuer === minute + 60000 ? t >= plan.erster : planFuer === minute && t < plan.ende);
    const f = aktiv ? fest(plan, t) : gesicht(d.getHours(), d.getMinutes());
    tag = d.toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
    const neuGemalt = uhrMalen(f, d.getSeconds() % 2 === 0);
    const leute = aktiv ? plan.jobs.map((_, i) => ({ i, spur: plan.jobs[i].spur, h: haltung(plan, i, t) })).filter((p) => !p.h.weg) : besuch(phase, ms);
    const flecken = leute.map((p) => kasten(p.h));
    if (neuGemalt === 2 || letztes === 0) { g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(grund, 0, 0); g.restore(); }
    else {
      g.save(); g.setTransform(1, 0, 0, 1, 0, 0);
      for (const k of alteFlecken) flicken(k);
      for (const k of flecken) flicken(k);
      if (neuGemalt) flicken([150, 88, 170, 142]);
      g.restore();
    }
    letztes = ms; alteFlecken = flecken;
    for (const p of leute) leiterMalen(p.h);
    for (const p of leute.sort((a, b) => b.spur - a.spur)) {
      if (p.h.traegt) stueckAn(g, p.h.last.x, p.h.last.y, p.h.winkel);
      franziMalen(p.h, figuren[(p.i + farbstart) % figuren.length], p.i, t, p.winkt);
    }
    if (!leute.length && plan && planFuer <= minute && t >= plan.ende) { plan = null; ruecken(); }
    return leute.length > 0;
  }
  /* Zwischendurch spaziert eine Franzi vorbei, bleibt stehen und winkt */
  function besuch(phase, ms) {
    if (!bps || phase < 24000 || phase > 38000 || planFuer === ms - phase && plan) { gast = null; return []; }
    if (!gast) gast = { nr: Math.random() * FARBEN.length | 0, r: Math.random() < .5 ? 1 : -1, wo: 100 + Math.random() * 120, kommt: Math.random() < .6 };
    if (!gast.kommt) return [];
    const von = gast.r > 0 ? -45 : 365, ms1 = Math.abs(gast.wo - von) * 15, t = phase - 24000, t2 = ms1 + 2400, steht_ = t > ms1 && t < t2;
    const x = t <= ms1 ? von + gast.r * t / 15 : steht_ ? gast.wo : gast.wo + gast.r * (t - t2) / 15;
    if (x < -50 || x > 370) return [];
    return [{ i: gast.nr, spur: 0, winkt: steht_, h: { x, fuss: 224, boden: 224, richtung: steht_ ? 0 : gast.r, schritt: steht_ ? 0 : Math.sin(t / 165 * Math.PI), traegt: false, arm: 0, klettert: false, leiter: 224, leiterX: 0 } }];
  }
  function ruecken() { leinwand.style.transform = `translate(${((Math.random() - .5) * 2.4).toFixed(2)}%, ${((Math.random() - .5) * 2.4).toFixed(2)}%)`; }

  /* ---------------------------------------------------------------- Takt: nur schnell, solange sich jemand bewegt */
  function weiter() {
    if (!laeuft) return;
    const lebt = !document.hidden && bild();
    if (lebt && hoch) { rahmen = requestAnimationFrame(weiter); return; }
    const ms = zeit().getTime() % 60000;
    uhr = setTimeout(weiter, lebt ? 1000 / bps : Math.min(1000 - ms % 1000, ms < 47000 ? 47000 - ms : 1000) + 5);
  }
  baustelle(); stueck = stueckMalen(); figurenMalen();
  (document.fonts?.ready || Promise.resolve()).then(() => { if (laeuft) weiter(); });
  return () => {
    laeuft = false; clearTimeout(uhr); cancelAnimationFrame(rahmen);
    for (const c of [leinwand, grund, leer, stueck, ...figuren.flatMap((f) => [...f.bilder.values()])]) c.width = c.height = 0;        /* Grafikspeicher gleich frei */
    leinwand.remove();
  };
}

