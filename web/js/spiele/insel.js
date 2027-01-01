/* FernsehFranzi 9.2 - Franzis Inselreise: mit dem Boot über die Seekarte (Joypad zuerst; Pfeile gehalten, OK legt an oder öffnet die Karte;
 * Stift und Maus zeigen, wohin). Regeln und Karte: insel-welt.js. Gemalt wird auf eine Leinwand mit 1600 × 900 Einheiten, alle Bilder sind vorgezeichnet. */
import { el, protokoll, stufe } from "../gemeinsam.js";
import { waehlbar, knopf, seitenFokus, hilfe } from "../bausteine.js";
import { ton, hafter, gehalten } from "./kern.js";
import { zeichen, motiveDa, gefaerbt } from "./spielgrafik.js";
import { spielstand, feier, flaechen, bildLaden, franziBild, zufall } from "./abenteuer.js";
import * as W from "./insel-welt.js";
import { zaehle } from "./tagesmass.js";
import * as Re from "./insel-regatta.js";

const SB = 1600, SH = 900, KACHEL = 480, ORT = "/bilder/spiele/insel/";
const kartenBild = new Map();

export default {
  titel: "Franzis Inselreise", symbol: "⛵",
  oeffne(box, api) {
    const wurzel = el("div", { class: "b-wurzel ab in" }), haft = hafter();
    box.append(wurzel);
    const voll = stufe() === "hoch", F = voll ? 0.8 : 0.6;                        /* 1280 × 720 oder 960 × 540 Bildpunkte */
    const leinwand = el("canvas", { class: "in-meer", width: SB * F, height: SH * F }), g = leinwand.getContext("2d", { alpha: false });
    const herzen = el("div", { class: "in-herzen" }), geld = el("div", { class: "in-geld" }), zettel = el("div", { class: "in-zettel" }), rat = el("div", { class: "in-rat", hidden: true });
    let S = null, d = null, bild = {}, seite = null, karte = null, tot = false, dinge = null, heben = null, segelBild = null;
    const boot = { x: 0, y: 0, vx: 0, vy: 0, links: false, herzen: 3, sicher: 0, schub: 0, ziel: null, zeit: 0 }, sicht = { x: 0, y: 0 }, spur = [];
    const tafel = el("div", { class: "in-rennen", hidden: true });
    let rennen = null;                                                     /* 10.0: {k, n = nächste Boje, t, los = Sekunden bis zum Start, weg, geist, dinge = alle Hindernisse} */
    let nah = null, ort = null, hinweisBis = 0, zuletztZone = 0, gut = [];

    const vor = (b, w, h) => { const c = document.createElement("canvas"); c.width = Math.ceil(w * F); c.height = Math.ceil(h * F); const k = c.getContext("2d"); k.imageSmoothingQuality = "high"; k.drawImage(b, 0, 0, c.width, c.height); c.b = w; c.h = h; return c; };
    const male = (c, x, y) => g.drawImage(c, Math.round((x - sicht.x) * F), Math.round((y - sicht.y) * F));
    const da = (x, y, r) => x > sicht.x - r && x < sicht.x + SB + r && y > sicht.y - r && y < sicht.y + SH + r;
    const wx = (x) => (x - sicht.x) * F, wy = (y) => (y - sicht.y) * F;

    async function laden() {
      const namen = { hafen: [540, 450], wasser: [KACHEL, KACHEL], rumpf: [180, 180], segel: [206, 206], felsen: [130, 130], eisberg: [150, 150], strudel: [260, 260], flasche: [84, 84] };
      delete namen.hafen; for (const i of W.INSELN) namen[i.id] = [540, 450];
      await Promise.all(Object.entries(namen).map(async ([n, [b, h]]) => { const roh = await bildLaden(`${ORT}${W.insel(n)?.datei || n}.${n === "wasser" ? "jpg" : "png"}`); if (!roh) throw new Error("Bild fehlt: " + n); kartenBild.set(n, roh); bild[n] = vor(roh, b, h); }));
      if (d.meer === "fern") { const w = bild.wasser.getContext("2d"); w.globalCompositeOperation = "multiply"; w.fillStyle = "#a9b4ea"; w.fillRect(0, 0, bild.wasser.width, bild.wasser.height); }      /* das Ferne Meer ist tiefer blau */
      bild.franzi = vor(await franziBild("froh", 220), 104, 104);
      bild.franziJubel = vor(await franziBild("jubel", 220), 104, 104);
      const w = document.createElement("canvas"); w.width = w.height = Math.ceil(700 * F); const k = w.getContext("2d");      /* Nebelschwade, weich ohne Rand */
      for (const [x, y, p] of [[350, 350, 330], [230, 390, 210], [470, 380, 220], [330, 270, 210]]) { const v = k.createRadialGradient(x * F, y * F, 0, x * F, y * F, p * F); v.addColorStop(0, "rgba(236,240,250,.62)"); v.addColorStop(0.55, "rgba(232,238,250,.34)"); v.addColorStop(1, "rgba(232,238,250,0)"); k.fillStyle = v; k.fillRect(0, 0, w.width, w.height); }
      bild.nebel = w;
      await motiveDa("🪙🐬🦈❤🖤🎁" + W.INSELN.map((i) => (i.ware?.[0] || "") + i.tier).join("") + W.FUNDE.map((x) => x[0]).join(""));
    }
    const segelFaerben = () => { segelBild = gefaerbt(kartenBild.get("segel"), W.SEGELFARBEN[d.farbe][0], 206 * F, 206 * F); };

    /* ---------------------------------------------------------------- Anzeige */
    function anzeigen() {
      const max = W.herzenMax(d);
      herzen.replaceChildren(...Array.from({ length: max }, (_, i) => el("span", { text: i < boot.herzen ? "❤" : "🖤" })));
      geld.replaceChildren(el("i", { text: "🪙" }), el("b", { text: String(d.muenzen) }));
      zettel.replaceChildren(...d.auftraege.map((a) => { const v = W.insel(a.von), n = W.insel(a.an); return el("div", { class: "in-auftrag" + (a.hat ? " hat" : "") }, el("i", { text: v.ware[0] }), el("span", { text: a.hat ? `für ${n.wer}` : `holen: ${v.name}` }), el("i", { text: n.tier })); }));
    }
    function sagen(text, ms = 3200) { rat.textContent = text; rat.hidden = false; hinweisBis = performance.now() + ms; }

    /* ---------------------------------------------------------------- Fahren */
    function rempeln(x, y, r, stark = 1) {
      const dx = boot.x - x, dy = boot.y - y, a = Math.hypot(dx, dy) || 1;
      boot.x = x + dx / a * r; boot.y = y + dy / a * r; boot.vx = dx / a * 260; boot.vy = dy / a * 260; boot.ziel = null;
      if (rennen) { ton("fehler"); return; }                                /* in der Regatta kostet ein Rempler nur Zeit */
      if (boot.sicher > 0 || !stark) return;
      boot.herzen--; boot.sicher = 1.6; ton("fehler"); anzeigen();
      if (boot.herzen <= 0) heimschleppen();
    }
    function heimschleppen() {
      karte = feier(wurzel, { titel: "Uff, das Boot ist kaputt!", text: "Die Delfine ziehen dich in den Hafen. Dort wird alles wieder heil. Du hast nichts verloren.", jubel: false, gesicht: "traurig", knoepfe: [["Danke, Delfine!", () => { karte.zu(); karte = null; const h = W.insel(W.HEIM[d.meer]); Object.assign(boot, { x: h.x, y: h.y + 260, vx: 0, vy: 0, herzen: W.herzenMax(d), sicher: 2, ziel: null }); anzeigen(); }]] });
    }
    function schritt() {
      const dt = 1 / 60;
      if (karte || seite || !d) return;
      boot.zeit += dt; boot.sicher = Math.max(0, boot.sicher - dt); boot.schub = Math.max(0, boot.schub - dt);
      if (heben) { hebenSchritt(dt); return; }
      if (rennen && !rennenSchritt(dt)) return;
      let rx = (gehalten("ArrowRight") ? 1 : 0) - (gehalten("ArrowLeft") ? 1 : 0), ry = (gehalten("ArrowDown") ? 1 : 0) - (gehalten("ArrowUp") ? 1 : 0);
      if (rx || ry) boot.ziel = null;
      else if (boot.ziel) { const dx = boot.ziel[0] - boot.x, dy = boot.ziel[1] - boot.y, a = Math.hypot(dx, dy); if (a < 40) boot.ziel = null; else { rx = dx / a; ry = dy / a; } }
      const l = Math.hypot(rx, ry) || 1, v = W.tempo(d) * (boot.schub ? 1.75 : 1), zug = rx || ry ? 3.2 : 1.5;
      boot.vx += (rx / l * v - boot.vx) * zug * dt; boot.vy += (ry / l * v - boot.vy) * zug * dt;
      boot.x = Math.max(70, Math.min(W.B - 70, boot.x + boot.vx * dt)); boot.y = Math.max(150, Math.min(W.H - 40, boot.y + boot.vy * dt));
      if (Math.abs(boot.vx) > 25) boot.links = boot.vx < 0;
      for (const i of W.INSELN) {                                           /* Insel: sanft am Strand entlang, kostet nichts */
        const dx = (boot.x - i.x) / 262, dy = (boot.y - i.y - 8) / 158, a = Math.hypot(dx, dy);
        if (a < 1) { boot.x = i.x + dx / (a || 1) * 262; boot.y = i.y + 8 + (a ? dy / a : 1) * 158; boot.vx *= 0.9; boot.vy *= 0.9; }
      }
      const z = W.zoneBei(boot.x, boot.y);
      if (z && !W.darfZu(d, z.insel)) {
        const a = Math.hypot(boot.x - z.insel.x, boot.y - z.insel.y) || 1; boot.vx += (boot.x - z.insel.x) / a * 1500 * dt; boot.vy += (boot.y - z.insel.y) / a * 1500 * dt; boot.ziel = null;
        if (performance.now() > zuletztZone) { zuletztZone = performance.now() + 5000; ton("fehler"); sagen(W.zonenWort(z.insel), 4800); }
      } else if (z?.zone === "sturm") { boot.x += Math.sin(boot.zeit * 0.9) * 46 * dt; boot.y += Math.cos(boot.zeit * 0.7) * 34 * dt; }
      for (const f of dinge.felsen) if (Math.hypot(f.x - boot.x, (f.y - boot.y) * 1.3) < 84) rempeln(f.x, f.y, 90);
      for (const f of dinge.eisberge) if (Math.hypot(f.x - boot.x, (f.y - boot.y) * 1.3) < 92) rempeln(f.x, f.y, 98);
      for (const h of dinge.haie) { h.art += dt * 0.55; h.jx = h.x + Math.cos(h.art) * 210; h.jy = h.y + Math.sin(h.art) * 90; if (Math.hypot(h.jx - boot.x, h.jy - boot.y) < 74) rempeln(h.jx, h.jy, 82); }
      for (const s of dinge.strudel) { const dx = s.x - boot.x, dy = s.y - boot.y, a = Math.hypot(dx, dy); if (a < 190 && a > 1) { const k = (1 - a / 190) * 620; boot.vx += (dx / a * 0.45 - dy / a) * k * dt; boot.vy += (dy / a * 0.45 + dx / a) * k * dt; } }
      for (const s of dinge.delfine) if (Math.hypot(s.x - boot.x, s.y - boot.y) < 110 && !boot.schub) { boot.schub = 3.5; ton("glocke"); sagen("Die Delfine schieben mit!", 1800); }
      for (const m of dinge.muenzen) if (!m.weg && Math.hypot(m.x - boot.x, m.y - boot.y) < 80) { m.weg = true; d.muenzen++; ton("punkt"); geld.lastChild.textContent = String(d.muenzen); S.sichern(); }
      if (!rennen) for (const s of W.flaschenDa(d)) if (Math.hypot(s.flasche[0] - boot.x, s.flasche[1] - boot.y) < 90) flasche(s);
      if (!rennen) for (const s of gut) if (Math.hypot(s.x - boot.x, s.y - boot.y) < 95) { fund(s); break; }
      if (voll && Math.hypot(boot.vx, boot.vy) > 90 && (spur.length === 0 || Math.hypot(spur[0].x - boot.x, spur[0].y - boot.y) > 46)) { spur.unshift({ x: boot.x, y: boot.y + 4, t: 1 }); if (spur.length > 7) spur.pop(); }
      for (const s of spur) s.t = Math.max(0, s.t - dt * 0.9);
      const i = rennen ? null : W.inselBei(boot.x, boot.y), o = rennen ? null : W.orteDa(d).find((s) => Math.hypot(s.ort[0] - boot.x, s.ort[1] - boot.y) < 150);
      if (i !== nah || o !== ort) { nah = i; ort = o; if (o) sagen("Hier liegt der Schatz! OK: Haken auswerfen", 1e9); else if (i) sagen(`${W.insel(i.id).name}  ·  OK: anlegen`, 1e9); else hinweisBis = Math.min(hinweisBis, performance.now() + 100); }
      if (!rat.hidden && performance.now() > hinweisBis) rat.hidden = true;
      const kx = Math.max(0, Math.min(W.B - SB, boot.x + boot.vx * 0.35 - SB / 2)), ky = Math.max(0, Math.min(W.H - SH, boot.y - 40 + boot.vy * 0.3 - SH / 2));
      sicht.x += (kx - sicht.x) * Math.min(1, dt * 3); sicht.y += (ky - sicht.y) * Math.min(1, dt * 3);
    }

    /* ---------------------------------------------------------------- Zeichnen */
    function malen() {
      if (!d || seite || !bild.nebel) return;                               /* bei der Überfahrt sind die Bilder kurz weg */
      g.setTransform(1, 0, 0, 1, 0, 0);
      const wellen = voll ? Math.sin(boot.zeit * 0.8) * 14 : 0, k = bild.wasser.width, ox = -((sicht.x * F + wellen + 40) % k + k) % k, oy = -((sicht.y * F + wellen * 0.6 + 40) % k + k) % k;
      for (let x = ox; x < leinwand.width; x += k) for (let y = oy; y < leinwand.height; y += k) g.drawImage(bild.wasser, Math.round(x), Math.round(y));
      for (const s of dinge.strudel) if (da(s.x, s.y, 140)) { g.save(); g.translate(wx(s.x), wy(s.y)); g.scale(1, 0.62); g.rotate(boot.zeit * -1.1); g.drawImage(bild.strudel, -bild.strudel.width / 2, -bild.strudel.height / 2); g.restore(); }
      for (const s of spur) if (s.t > 0) { g.fillStyle = `rgba(225,248,255,${(s.t * 0.42).toFixed(2)})`; g.beginPath(); g.ellipse(wx(s.x), wy(s.y), (58 - s.t * 22) * F, (20 - s.t * 7) * F, 0, 0, 7); g.fill(); }
      const huepf = (n) => (voll ? Math.sin(boot.zeit * 2 + n) * 5 : 0);
      for (const [n, m] of dinge.muenzen.entries()) if (!m.weg && da(m.x, m.y, 40)) zeichen(g, "🪙", wx(m.x), wy(m.y + huepf(n)), 44 * F);
      for (const s of W.orteDa(d)) if (da(s.ort[0], s.ort[1], 80)) { const p = 84 + huepf(s.id) * 1.6; g.fillStyle = "rgba(255,240,170,.35)"; g.beginPath(); g.ellipse(wx(s.ort[0]), wy(s.ort[1]), 78 * F, 44 * F, 0, 0, 7); g.fill(); kreuz(g, wx(s.ort[0]), wy(s.ort[1]), p * F); }
      const liste = [{ y: boot.y, tun: bootMalen }];
      if (rennen) rennenMalen(liste);
      for (const s of gut) if (da(s.x, s.y, 110)) liste.push({ y: s.y, tun: () => treibgutMalen(s) });
      for (const i of W.INSELN) if (da(i.x, i.y, 330)) liste.push({ y: i.y, tun: () => inselMalen(i) });
      for (const f of dinge.felsen) if (da(f.x, f.y, 90)) liste.push({ y: f.y, tun: () => male(bild.felsen, f.x - 65, f.y - 100) });
      for (const f of dinge.eisberge) if (da(f.x, f.y, 100)) liste.push({ y: f.y, tun: () => male(bild.eisberg, f.x - 75, f.y - 118) });
      for (const [n, h] of dinge.haie.entries()) if (h.jx !== undefined && da(h.jx, h.jy, 80)) liste.push({ y: h.jy, tun: () => tierMalen("🦈", h.jx, h.jy + huepf(n), 116, Math.sin(h.art) < 0) });
      for (const [n, s] of dinge.delfine.entries()) if (da(s.x, s.y, 110)) liste.push({ y: s.y, tun: () => { tierMalen("🐬", s.x - 34, s.y + huepf(n * 2) * 2, 92, false); tierMalen("🐬", s.x + 44, s.y + 34 + huepf(n * 2 + 2) * 2, 80, false); } });
      for (const s of W.flaschenDa(d)) if (da(s.flasche[0], s.flasche[1], 60)) liste.push({ y: s.flasche[1], tun: () => male(bild.flasche, s.flasche[0] - 42, s.flasche[1] - 60 + huepf(s.id)) });
      liste.sort((a, b) => a.y - b.y).forEach((x) => x.tun());
      wetter(); if (rennen) bojenPfeil(); else wegweiser();
      if (heben) hebenMalen();
    }
    /** Rotes Schatzkreuz, wie mit dem Pinsel gemalt */
    function kreuz(k, x, y, p) {
      k.save(); k.translate(x, y); k.scale(p / 100, p / 100); k.lineCap = "round";
      for (const [b, f] of [[30, "#4a1808"], [18, "#e23b2e"]]) { k.lineWidth = b; k.strokeStyle = f; k.beginPath(); k.moveTo(-34, -26); k.quadraticCurveTo(4, 2, 36, 28); k.moveTo(34, -28); k.quadraticCurveTo(-2, 4, -36, 26); k.stroke(); }
      k.lineWidth = 4; k.strokeStyle = "rgba(255,255,255,.6)"; k.beginPath(); k.moveTo(-34, -30); k.lineTo(-12, -13); k.moveTo(32, -32); k.lineTo(14, -16); k.stroke(); k.restore();
    }
    function tierMalen(t, x, y, px, links) { g.save(); g.translate(wx(x), wy(y)); if (links) g.scale(-1, 1); zeichen(g, t, 0, 0, px * F); g.restore(); }
    function inselMalen(i) {
      male(bild[i.id], i.x - 270, i.y - 268);
      const a = d.auftraege.find((x) => (x.hat ? x.an : x.von) === i.id);                       /* Sprechblase: hier gibt es etwas zu tun */
      const s = a ? (a.hat ? W.insel(a.von).ware[0] : "📦") : null;
      if (!s) return;
      const x = wx(i.x + 150), y = wy(i.y - 190);
      g.fillStyle = "#fffaf0"; g.strokeStyle = "#4a1808"; g.lineWidth = 6 * F; g.beginPath(); g.arc(x, y, 46 * F, Math.PI * 0.8, Math.PI * 2.6); g.lineTo(x - 52 * F, y + 58 * F); g.closePath(); g.fill(); g.stroke();
      zeichen(g, s, x, y, 56 * F);
    }
    function bootMalen() {
      if (boot.sicher > 0 && voll && Math.floor(boot.zeit * 10) % 2) g.globalAlpha = 0.45;
      const w = voll ? Math.sin(boot.zeit * 2.4) * 0.05 + (boot.vx / 330) * 0.07 : 0;
      g.save(); g.translate(wx(boot.x), wy(boot.y)); g.scale(boot.links ? -1 : 1, 1); g.rotate(boot.links ? -w : w);
      g.drawImage(segelBild, -103 * F, -232 * F); g.drawImage(boot.schub ? bild.franziJubel : bild.franzi, 6 * F, -136 * F); g.drawImage(bild.rumpf, -90 * F, -150 * F);
      const waren = d.auftraege.filter((a) => a.hat).slice(0, 3);
      waren.forEach((a, n) => zeichen(g, W.insel(a.von).ware[0], (-58 + n * 26) * F, -58 * F, 40 * F));
      g.restore(); g.globalAlpha = 1;
    }
    function wetter() {
      const z = W.zoneBei(sicht.x + SB / 2, sicht.y + SH / 2) || W.INSELN.filter((i) => i.zone && Math.abs(i.x - boot.x) < 1500 && Math.abs(i.y - boot.y) < 1150).map((i) => ({ zone: i.zone, insel: i }))[0];
      if (!z) return;
      const i = z.insel;
      if (z.zone === "nebel") {
        const r = [[-640, -260, 380], [-420, 330, 420], [380, -420, 400], [560, 200, 420], [-120, -560, 340], [120, 560, 380], [-690, 60, 330]], sichtbar = W.darfZu(d, i) ? 0.6 : 1;
        r.forEach(([x, y, p], n) => { const q = i.x + x + (voll ? Math.sin(boot.zeit * 0.25 + n) * 60 : 0), w = i.y + y; if (!da(q, w, p)) return; g.globalAlpha = sichtbar; const m = p * 2.6 * F; g.drawImage(bild.nebel, wx(q) - m / 2, wy(w) - m / 2, m, m); });
        g.globalAlpha = 1;
      } else if (z.zone === "sturm") {
        const n = Math.max(0, Math.min(1, 1.5 - Math.hypot(i.x - boot.x, i.y - boot.y) / 900)); if (n <= 0) return;
        g.fillStyle = `rgba(20,30,70,${(n * 0.34).toFixed(2)})`; g.fillRect(0, 0, leinwand.width, leinwand.height);
        g.strokeStyle = "rgba(200,230,255,.55)"; g.lineWidth = 3 * F; g.beginPath();
        for (let q = 0; q < 46 * n; q++) { const x = (q * 353 + boot.zeit * 420) % (SB + 100) - 50, y = (q * 211 + boot.zeit * 900) % (SH + 80) - 40; g.moveTo(x * F, y * F); g.lineTo((x + 12) * F, (y + 34) * F); }
        g.stroke();
      }
    }
    /** Pfeile am Rand: dorthin geht der Auftrag */
    function wegweiser() {
      const ziele = d.auftraege.map((a) => { let i = W.insel(a.hat ? a.an : a.von); if (!W.INSELN.includes(i)) i = W.insel(W.HEIM[d.meer]); return [i.x, i.y, a.hat ? i.tier : i.ware[0]]; }).concat(W.orteDa(d).map((s) => [...s.ort, "✖"])).concat(d.ausbau.laterne > 2 ? gut.map((s) => [s.x, s.y, "🎁"]) : []);
      for (const [x, y, s] of ziele) {
        const px = x - sicht.x, py = y - sicht.y; if (px > 60 && px < SB - 60 && py > 60 && py < SH - 60) continue;
        const w = Math.atan2(y - boot.y, x - boot.x), mx = SB / 2, my = 500, r = Math.min((mx - 76) / Math.abs(Math.cos(w) || 1e-6), (Math.sin(w) < 0 ? 280 : 250) / Math.abs(Math.sin(w) || 1e-6));      /* oben und unten Platz für die Anzeigen */
        g.save(); g.translate((mx + Math.cos(w) * r) * F, (my + Math.sin(w) * r) * F); g.fillStyle = "#ffd046"; g.strokeStyle = "#4a1808"; g.lineWidth = 6 * F; g.lineJoin = "round";
        g.save(); g.rotate(w); g.beginPath(); g.arc(0, 0, 42 * F, 0.55, Math.PI * 2 - 0.55); g.lineTo(68 * F, 0); g.closePath(); g.fill(); g.stroke(); g.restore(); if (s === "✖") kreuz(g, 0, 0, 58 * F); else zeichen(g, s, 0, 0, 52 * F); g.restore();
      }
    }

    function pfeil(w, r, tun) {
      g.save(); g.translate((SB / 2 + Math.cos(w) * r) * F, (500 + Math.sin(w) * r) * F); g.fillStyle = "#ff8a3c"; g.strokeStyle = "#4a1808"; g.lineWidth = 6 * F; g.lineJoin = "round";
      g.save(); g.rotate(w); g.beginPath(); g.arc(0, 0, 42 * F, 0.55, Math.PI * 2 - 0.55); g.lineTo(72 * F, 0); g.closePath(); g.fill(); g.stroke(); g.restore(); tun(); g.restore();
    }

    /* ---------------------------------------------------------------- 10.0: Regatta */
    function zahl(text, x, y, p) { g.font = `800 ${Math.round(p * F)}px ${schriftArt}`; g.textAlign = "center"; g.textBaseline = "middle"; g.lineJoin = "round"; g.lineWidth = p * 0.22 * F; g.strokeStyle = "#4a1808"; g.strokeText(text, x, y); g.fillStyle = "#fff"; g.fillText(text, x, y); g.textBaseline = "alphabetic"; }
    const schriftArt = getComputedStyle(document.body).fontFamily;
    function boje(x, y, n, naechste) {
      const X = wx(x), Y = wy(y + (voll ? Math.sin(boot.zeit * 2 + x) * 5 : 0)), ziel = n === rennen.k.bojen.length - 1, s = (naechste ? 1.25 : 0.95) * F;
      if (naechste) { g.fillStyle = "rgba(255,236,120,.38)"; g.beginPath(); g.ellipse(X, Y, Re.NAH * F, Re.NAH * 0.55 * F, 0, 0, 7); g.fill(); g.setLineDash([22 * F, 16 * F]); g.lineWidth = 6 * F; g.strokeStyle = "#fff6c0"; g.stroke(); g.setLineDash([]); }
      g.save(); g.translate(X, Y); g.scale(s, s); g.strokeStyle = "#4a1808"; g.lineWidth = 7; g.lineJoin = "round";
      g.fillStyle = "rgba(20,60,90,.3)"; g.beginPath(); g.ellipse(0, 8, 54, 20, 0, 0, 7); g.fill();
      if (ziel) { for (const q of [-62, 62]) { g.fillStyle = "#fffaf0"; g.beginPath(); g.roundRect(q - 6, -150, 12, 156, 5); g.fill(); g.stroke(); } for (let i = 0; i < 8; i++) for (let j = 0; j < 2; j++) { g.fillStyle = (i + j) % 2 ? "#2b1a14" : "#fff"; g.fillRect(-62 + i * 15.5, -150 + j * 18, 15.5, 18); } g.strokeRect(-62, -150, 124, 36); }
      else {
        g.beginPath(); g.moveTo(-40, 6); g.quadraticCurveTo(-34, -84, 0, -92); g.quadraticCurveTo(34, -84, 40, 6); g.quadraticCurveTo(0, 26, -40, 6); g.closePath(); g.fillStyle = naechste ? "#ff6a3c" : "#e0a080"; g.fill(); g.stroke();
        g.save(); g.clip(); g.fillStyle = "#fffaf0"; g.fillRect(-44, -48, 88, 26); g.restore(); g.stroke(); g.fillStyle = "rgba(255,255,255,.55)"; g.beginPath(); g.ellipse(-14, -66, 6, 13, 0.3, 0, 7); g.fill();
      }
      g.restore(); if (!ziel) zahl(String(n + 1), X, Y - 118 * s, naechste ? 46 : 34);
    }
    function rennenMalen(liste) {
      rennen.k.bojen.forEach(([x, y], n) => { if (n >= rennen.n && (n < rennen.k.bojen.length - 1 || rennen.n === n) && da(x, y, 190)) liste.push({ y, tun: () => boje(x, y, n, n === rennen.n) }); });
      const q = rennen.geist && Re.geistBei(rennen.geist, rennen.t);
      if (q && rennen.los <= 0 && da(q[0], q[1], 150)) liste.push({ y: q[1] - 1, tun: () => { g.save(); g.globalAlpha = 0.38; g.translate(wx(q[0]), wy(q[1])); g.drawImage(segelBild, -103 * F, -232 * F); g.drawImage(bild.rumpf, -90 * F, -150 * F); g.restore(); } });
    }
    function bojenPfeil() {
      const [x, y] = rennen.k.bojen[rennen.n], px = x - sicht.x, py = y - sicht.y;
      if (!(px > 60 && px < SB - 60 && py > 60 && py < SH - 60)) { const w = Math.atan2(y - boot.y, x - boot.x), r = Math.min((SB / 2 - 76) / Math.abs(Math.cos(w) || 1e-6), (Math.sin(w) < 0 ? 280 : 250) / Math.abs(Math.sin(w) || 1e-6)); pfeil(w, r, () => zahl(rennen.n === rennen.k.bojen.length - 1 ? "Ziel" : String(rennen.n + 1), 0, 2 * F, rennen.n === rennen.k.bojen.length - 1 ? 26 : 44)); }
      if (rennen.los > 0) zahl(String(Math.ceil(rennen.los)), SB / 2 * F, 210 * F, 220); else if (rennen.t < 0.8) zahl("Los!", SB / 2 * F, 210 * F, 200);
    }
    /** false = das Boot wartet noch auf den Start */
    function rennenSchritt(dt) {
      const r = rennen;
      if (r.los > 0) { const vorher = Math.ceil(r.los); r.los -= dt; if (Math.ceil(r.los) !== vorher) ton(r.los > 0 ? "bewegen" : "glocke"); sicht.x += (Math.max(0, Math.min(W.B - SB, boot.x - SB / 2)) - sicht.x) * 0.1; sicht.y += (Math.max(0, Math.min(W.H - SH, boot.y - 40 - SH / 2)) - sicht.y) * 0.1; return false; }
      if (r.weg.length / 2 <= r.t / Re.GEIST_TAKT) r.weg.push(Math.round(boot.x), Math.round(boot.y));
      r.t += dt;
      const zeigt = Re.uhr(r.t); if (r.zeigt !== zeigt.slice(0, -2)) { r.zeigt = zeigt.slice(0, -2); tafelUhr.textContent = r.zeigt; }
      const [x, y] = r.k.bojen[r.n];
      if (Math.hypot(x - boot.x, y - boot.y) < Re.NAH) { r.n++; if (r.n < r.k.bojen.length) { ton("punkt", { faktor: 1 + r.n * 0.05 }); tafelBoje.textContent = `Boje ${r.n + 1} von ${r.k.bojen.length}`; } else { r.weg.push(Math.round(boot.x), Math.round(boot.y)); insZiel(); return false; } }
      return true;
    }
    const tafelUhr = el("b"), tafelBoje = el("span"), tafelBest = el("small");
    function rennenStart(k) {
      ablegen(); ton("ok"); const alt = d.regatta?.[k.id];
      rennen = { k, n: 0, t: 0, los: 3, weg: [], geist: alt?.w || null, zeigt: "", dinge };
      const weg = (l) => l.filter((f) => k.bojen.every(([x, y]) => Math.hypot(f.x - x, f.y - y) > 260));      /* rund um die Bojen ist das Wasser frei */
      dinge = { ...dinge, felsen: weg(dinge.felsen), eisberge: weg(dinge.eisberge), strudel: weg(dinge.strudel) };
      [boot.x, boot.y] = k.start; boot.vx = boot.vy = boot.schub = 0; boot.ziel = null; boot.links = k.bojen[0][0] < boot.x; spur.length = 0; rat.hidden = true; zettel.hidden = true;
      tafelUhr.textContent = "0:00"; tafelBoje.textContent = `Boje 1 von ${k.bojen.length}`; const [drei] = Re.grenzen(k, W.INSELN); tafelBest.textContent = alt ? `Bestzeit ${Re.uhr(alt.t)}` : `3 Sterne bis ${Re.uhr(drei).slice(0, -2)}`;
      tafel.replaceChildren(tafelUhr, tafelBoje, tafelBest); tafel.hidden = false;
    }
    function rennenEnde() { const h = W.insel(W.HEIM[d.meer]); dinge = rennen.dinge; rennen = null; tafel.hidden = true; zettel.hidden = false; boot.vx = boot.vy = 0; boot.ziel = null; boot.x = h.x; boot.y = h.y + 200; nah = null; anzeigen(); }
    function insZiel() {
      const r = rennen, e = Re.ankommen(d, r.k, r.t, r.weg, W.INSELN), [drei, zwei] = Re.grenzen(r.k, W.INSELN), noch = e.sterne === 3 ? "" : ` Für ${e.sterne + 1} Sterne brauchst du ${Re.uhr(e.sterne === 2 ? drei : zwei).slice(0, -2)}.`;
      rennenEnde(); S.sichern();
      S.melden("regatta-1", Re.sterneAlle(d) >= 12 && "regatta-12", Re.sterneAlle(d) >= 36 && "regatta-36").then((neu) => {
        if (tot) return;
        const i = Re.STRECKEN[d.meer].indexOf(r.k), weiter = Re.STRECKEN[d.meer][i + 1];
        karte = feier(wurzel, { titel: e.bestzeit ? "Neue Bestzeit!" : e.sterne === 3 ? "Gewonnen!" : "Im Ziel!", text: `${Re.dauer(r.t)}.${e.muenzen ? ` Dafür gibt es ${e.muenzen} Münzen.` : ""}${noch}`, sterne: e.sterne, neu,
          knoepfe: [["Noch einmal", () => { karte.zu(); karte = null; rennenStart(r.k); }], ...(weiter ? [["Nächste Strecke", () => { karte.zu(); karte = null; rennenStart(weiter); }]] : []), ["Alle Strecken", () => { karte.zu(); karte = null; regatta(i); }]] });
      });
    }
    function streckenBild(k) {
      const c = el("canvas", { width: 360, height: 216 }), q = c.getContext("2d"), punkte = [k.start, ...k.bojen], xs = punkte.map((p) => p[0]), ys = punkte.map((p) => p[1]), x0 = Math.min(...xs), y0 = Math.min(...ys), m = Math.min(300 / (Math.max(...xs) - x0), 156 / (Math.max(...ys) - y0));
      const X = (x) => 180 + (x - (x0 + Math.max(...xs)) / 2) * m, Y = (y) => 108 + (y - (y0 + Math.max(...ys)) / 2) * m;
      for (const i of W.INSELN) { q.fillStyle = "#f6dc9a"; q.beginPath(); q.ellipse(X(i.x), Y(i.y), 262 * m, 158 * m, 0, 0, 7); q.fill(); q.fillStyle = "#86c25a"; q.beginPath(); q.ellipse(X(i.x), Y(i.y) - 20 * m, 190 * m, 105 * m, 0, 0, 7); q.fill(); }
      q.lineJoin = q.lineCap = "round"; for (const [f, b] of [["#4a1808", 11], ["#fff6c0", 5]]) { q.strokeStyle = f; q.lineWidth = b; q.beginPath(); punkte.forEach(([x, y], n) => (n ? q.lineTo(X(x), Y(y)) : q.moveTo(X(x), Y(y)))); q.stroke(); }
      q.lineWidth = 4; q.strokeStyle = "#4a1808"; k.bojen.forEach(([x, y], n) => { q.fillStyle = n === k.bojen.length - 1 ? "#74c95a" : "#ff6a3c"; q.beginPath(); q.arc(X(x), Y(y), n === k.bojen.length - 1 ? 13 : 9, 0, 7); q.fill(); q.stroke(); });
      return c;
    }
    function regatta(wahl = null) {
      ton("ok"); const alle = Re.STRECKEN[d.meer], platz = wahl ?? Math.max(0, alle.findIndex((k, i) => Re.offen(d, d.meer, i) && (d.regatta?.[k.id]?.s || 0) < 3));
      const karten = alle.map((k, i) => { const r = d.regatta?.[k.id], auf = Re.offen(d, d.meer, i);
        const b = waehlbar(el("button", { class: "in-strecke" + (auf ? "" : " zu") }, streckenBild(k), el("b", { text: k.name }), auf ? el("span", { text: k.satz }) : el("span", { text: "🔒 Erst die Strecke davor fahren" }), el("em", { text: r ? "⭐".repeat(r.s) + "  " + Re.uhr(r.t) : auf ? "noch keine Zeit" : "" })),
          () => { if (!auf) { ton("fehler"); api.hinweis(`Fahr zuerst „${alle[i - 1].name}“ bis ins Ziel.`); return; } rennenStart(k); }, { name: k.name });
        if (i === platz) b.dataset.start = "1"; return b; });
      seiteZeigen("in-regatta", [el("header", { class: "ab-kopf" }, el("div", {}, el("h1", { text: "Regatta" }), el("p", { text: "Von Boje zu Boje, so schnell du kannst. Dein Geisterboot zeigt dir die Bestzeit." })), el("div", { class: "ab-marke", text: `⭐ ${Re.sterneAlle(d)} von 36` })), el("div", { class: "in-strecken" }, ...karten)], null, [["OK", "starten"], ["STOP", "ablegen"]]);
    }

    /* ---------------------------------------------------------------- Flaschenpost und Schatz */
    function flasche(s) {
      d.flaschen.push(s.id); zaehle(d, "flaschen"); S.sichern();
      karte = feier(wurzel, { titel: "Eine Flaschenpost!", text: s.tipp + " Auf der Karte ist jetzt ein Kreuz.", bild: seekarte(700, s), knoepfe: [["Schatz suchen!", () => { karte.zu(); karte = null; }]] });
    }
    /** Treibgut: ein Korb auf dem Wasser, in dem etwas fürs Museum liegt */
    function treibgutMalen(s) {
      const y = s.y + (voll ? Math.sin(boot.zeit * 2 + s.k) * 5 : 0);
      g.fillStyle = "rgba(255,240,170,.4)"; g.beginPath(); g.ellipse(wx(s.x), wy(s.y + 20), 78 * F, 36 * F, 0, 0, 7); g.fill();
      zeichen(g, "🧺", wx(s.x), wy(y - 14), 100 * F); zeichen(g, "✨", wx(s.x + 34), wy(y - 58), 56 * F);
    }
    async function fund(s) {
      gut = gut.filter((x) => x !== s); const i = W.finden(d); if (i === null) return;
      S.sichern(); anzeigen(); ton("sieg"); boot.vx = boot.vy = 0;
      const n = d.funde.length, warten = { taste: () => true, zu() { } }; karte = warten;
      const neu = await S.melden(n >= 8 && "museum-8", n >= 24 && "museum-24"); if (tot) return;
      const rest = gut.length;
      karte = feier(wurzel, { titel: W.FUNDE[i][1] + "!", text: `Treibgut fürs Museum: ${n} von 24. ` + (n >= 24 ? "Jetzt ist es voll!" : rest ? "Heute treibt noch etwas im Meer." : "Morgen treibt wieder etwas an."), neu, bild: el("div", { class: "in-gross", text: W.FUNDE[i][0] }), knoepfe: [["Weiter segeln", () => { karte.zu(); karte = null; }]] });
    }
    function hebenSchritt(dt) {
      const h = heben; h.t += dt;
      if (h.art === "pendeln") h.x = Math.sin(h.t * h.tempo) * 330;
      else if (h.art === "runter") { h.y += 620 * dt; if (h.y > 440) { const treffer = Math.abs(h.x - h.kiste) < 78; h.art = treffer ? "hoch" : "daneben"; h.hat = treffer; ton(treffer ? "punkt" : "fehler"); if (!treffer) { h.tempo = Math.max(0.9, h.tempo * 0.8); } } }
      else { h.y -= (h.hat ? 360 : 620) * dt; if (h.y <= 0) { h.y = 0; if (h.hat) schatzDa(); else { h.art = "pendeln"; h.t = Math.asin(Math.max(-1, Math.min(1, h.x / 330))) / h.tempo; } } }
    }
    function hebenMalen() {
      const h = heben, x0 = SB / 2, o = 120;
      g.fillStyle = "rgba(8,30,60,.72)"; g.fillRect(0, 0, leinwand.width, leinwand.height);
      g.save(); g.scale(F, F);
      const v = g.createLinearGradient(0, o, 0, o + 660); v.addColorStop(0, "#4ab4e6"); v.addColorStop(1, "#123f78");
      g.lineWidth = 9; g.strokeStyle = "#4a1808"; g.lineJoin = "round"; g.beginPath(); g.roundRect(x0 - 480, o, 960, 660, 46); g.fillStyle = v; g.fill(); g.save(); g.clip();
      g.fillStyle = "#e9c078"; g.beginPath(); g.ellipse(x0, o + 690, 560, 110, 0, 0, 7); g.fill(); g.lineWidth = 8; g.stroke();
      for (const [x, y, p, s] of [[-390, 560, 110, "🪸"], [390, 565, 120, "🪸"], [-250, 610, 60, "🐚"], [250, 300, 76, "🐠"], [-330, 250, 66, "🐟"]]) zeichen(g, s, x0 + x + (y < 400 ? Math.sin(h.t + x) * 22 : 0), o + y, p);
      if (!h.hat) zeichen(g, "🧰", x0 + h.kiste, o + 556, 150);
      g.strokeStyle = "#4a1808"; g.lineWidth = 10; g.beginPath(); g.moveTo(x0 + h.x, o); g.lineTo(x0 + h.x, o + 90 + h.y); g.stroke(); g.lineWidth = 5; g.strokeStyle = "#e6c48c"; g.stroke();
      if (h.hat) zeichen(g, "🧰", x0 + h.x, o + 178 + h.y, 150);
      for (const [b, f] of [[22, "#4a1808"], [11, "#d6dce8"]]) { g.lineWidth = b; g.strokeStyle = f; g.lineCap = "round"; g.beginPath(); g.moveTo(x0 + h.x, o + 84 + h.y); g.lineTo(x0 + h.x, o + 118 + h.y); g.arc(x0 + h.x - 26, o + 118 + h.y, 26, 0, Math.PI * 0.95); g.stroke(); }
      g.restore(); g.lineWidth = 9; g.strokeStyle = "#4a1808"; g.beginPath(); g.roundRect(x0 - 480, o, 960, 660, 46); g.stroke();
      g.restore();
    }
    async function schatzDa() {
      const s = heben.schatz; heben = null; d.schaetze.push(s.id); const gold = 30 + s.id * 5; d.muenzen += gold; S.sichern(); anzeigen(); ort = null; rat.hidden = true;
      const neu = await S.melden("schatz-1", d.schaetze.length >= 6 && "schatz-6"), noch = W.flaschenDa(d).length; if (tot) return;
      karte = feier(wurzel, { titel: "Ein Schatz!", text: `${gold} Münzen waren in der Kiste. Schatz ${W.schaetzeHier(d)} von 6.` + (W.schaetzeHier(d) < 6 && !noch ? " Morgen schwimmt wieder eine Flaschenpost im Meer." : ""), neu, bild: el("div", { class: "in-gross", text: "🧰" }), knoepfe: [["Weiter segeln", () => { karte.zu(); karte = null; }]] });
    }

    /* ---------------------------------------------------------------- Insel und Werft */
    function seiteZeigen(klasse, inhalt, start, fuss = [["OK", "auswählen"], ["STOP", "ablegen"]]) {
      if (seite) { flaechen().frei(seite.knoten); seite.knoten.remove(); }
      const knoten = el("div", { class: "in-seite " + klasse }, ...inhalt, hilfe(...fuss)); wurzel.append(knoten);
      const f = seitenFokus(knoten, { ton }); f.waehle(knoten.querySelector("[data-start]") || knoten.querySelector(start || "[data-f]"));
      seite = { knoten, taste: (t) => { if (t === "Escape" || t === "Backspace") { ablegen(); return true; } return f.taste(t); }, f };
    }
    function ablegen() { if (seite) { flaechen().frei(seite.knoten); seite.knoten.remove(); } seite = null; anzeigen(); }
    async function anlegen(i) {
      if (!W.darfEntdecken(d, i.id)) {                                      /* genug Neues für heute */
        boot.vx = boot.vy = 0; boot.ziel = null; ton("ok");
        karte = feier(wurzel, { titel: "Hier schlafen schon alle", text: "Du hast heute schon zwei neue Inseln entdeckt. Komm morgen wieder, dann ist hier jemand wach! Aufträge und Treibgut gibt es heute noch.", jubel: false, bild: el("div", { class: "in-gross", text: "🌙" }), knoepfe: [["Weiter segeln", () => { karte.zu(); karte = null; }]] });
        return;
      }
      const was = W.anlegen(d, i.id); boot.herzen = W.herzenMax(d); boot.vx = boot.vy = 0; boot.ziel = null; boot.x = i.x; boot.y = i.y + 200; Object.assign(d, { x: boot.x, y: boot.y });
      if (i.ware && !d.angebot[i.id] && !d.auftraege.some((a) => a.an === i.id)) d.angebot[i.id] = W.angebotFuer(d, i.id);
      S.sichern(); anzeigen(); ton(was.geliefert.length ? "sieg" : was.neu ? "sieg" : "ok");
      const n = W.entdecktHier(d, "nah"), m = W.entdecktHier(d, "fern"), neu = await S.melden(...[2, 5, 9, 12].map((x) => n >= x && `insel-${x}`), ...[1, 6, 12].map((x) => m >= x && `fern-${x}`), d.fertig >= 10 && "auftrag-10", d.fertig >= 40 && "auftrag-40");
      if (tot) return;
      inselSeite(i, was, neu);
    }
    function inselSeite(i, was, neu = []) {
      const a = d.angebot[i.id], zeilen = [];
      if (was.neu) zeilen.push(`Willkommen ${i.in}! Ich bin ${i.wer}.`);
      for (const x of was.geliefert) zeilen.push(`${W.insel(x.von).ware[1]}! Genau das habe ich gebraucht. Danke!`);
      if (i.id === "hafen") zeilen.push("Ahoi! In meiner Werft mache ich dein Boot stärker.");
      if (i.id === "fernhafen") zeilen.push(was.neu ? "So weit ist noch niemand gesegelt! Bei mir kannst du dein Boot ausbauen und wieder nach Hause fahren." : "Acht Arme, acht Werkzeuge. Was darf ich bauen?");
      const v = a && W.insel(a.von), heim = W.insel(W.HEIM[d.meer]);
      if (i.id === "hafen") zeilen.push(W.fernOffen(d) ? "Dein Boot ist bereit für das Ferne Meer. Willst du hinüber?" : `Hinter dem Horizont liegt das Ferne Meer. Den Weg zeige ich dir ab ${W.FERN_AB.inseln} Inseln und ${W.FERN_AB.auftraege} Aufträgen. Du hast ${W.entdecktHier(d, "nah")} und ${d.fertig}.`);
      if (v) zeilen.push(`Kannst du mir ${v.ware[1]} bringen? Die gibt es ${v.in}, vom ${heim.name} aus ${W.richtung(heim, v)}.`);
      else if (d.auftraege.some((x) => x.an === i.id)) { const x = W.insel(d.auftraege.find((q) => q.an === i.id).von); zeilen.push(`Ich warte noch auf ${x.ware[1]}. Die gibt es ${x.in}.`); }
      const meldung = (s, t) => el("li", {}, el("i", { text: s }), el("span", { text: t }));
      const punkte = [was.neu ? meldung("🚩", `Neue Insel entdeckt! (${W.entdecktHier(d)} von 12)`) : null, ...was.geliefert.map((x) => meldung("🪙", `${x.lohn} Münzen verdient`)), ...was.geladen.map((x) => meldung(i.ware[0], `${i.ware[1]} für ${W.insel(x.an).name} geladen`)),
        ...neu.map((m) => meldung(m.ding ? "🎁" : "🏅", [m.text, m.diamanten ? `${m.diamanten} 💎` : "", m.ding ? `${m.ding.name} für Franzis Zimmer` : ""].filter(Boolean).join(" · ")))];
      const knoepfe = el("div", { class: "ab-knoepfe" });
      if (a) knoepfe.append(knopf(`Ja, mache ich! (${a.lohn} Münzen)`, () => {
        if (!W.annehmen(d, i.id)) { ton("fehler"); api.hinweis("Dein Laderaum ist voll. Liefere erst etwas ab oder baue ihn in der Werft aus."); return; }
        ton("ok"); S.sichern(); ablegen(); sagen(`${v.ware[1]} holen: ${v.name}`, 4000);
      }));
      if (!i.ware) { knoepfe.append(knopf("Zur Werft", () => werft())); if (W.fernOffen(d)) knoepfe.append(knopf(d.meer === "fern" ? "Nach Hause" : "Ins Ferne Meer", () => ueberfahrt())); }
      if (!i.ware) knoepfe.append(knopf("Regatta", () => regatta()), knopf("Museum", () => museum()));
      knoepfe.append(knopf("Seekarte", () => { ablegen(); karteZeigen(); }), knopf("Ablegen", () => ablegen()));
      knoepfe.firstElementChild.dataset.start = "1";
      seiteZeigen("in-insel", [el("div", { class: "in-insel-bild" }, el("img", { src: `${ORT}${i.datei || i.id}.png`, alt: "" }), el("h1", { text: i.name }), el("p", { class: "in-freund", text: d.freund[i.id] ? "❤".repeat(Math.min(5, d.freund[i.id])) : "" })),
        el("div", { class: "in-rede" }, el("div", { class: "in-wer" }, el("i", { text: i.tier })), el("div", { class: "in-blase" }, el("b", { text: i.wer }), ...zeilen.map((t) => el("p", { text: t })), punkte.some(Boolean) ? el("ul", {}, ...punkte) : null, knoepfe))]);
      if (was.neu && voll) import("./kern.js").then((k) => seite && k.konfetti(seite.knoten));
    }
    /** Zwischen den beiden Meeren: neue Karte, neue Bilder, alte weg */
    async function ueberfahrt() {
      ablegen(); ton("sieg"); karte = { taste: () => true, zu() { } };
      const alt = d.meer, wohin = alt === "fern" ? "nah" : "fern", decke = el("p", { class: "ab-laedt in-reise", text: wohin === "fern" ? "Franzi segelt über den Horizont …" : "Franzi segelt nach Hause …" });
      wurzel.append(decke);
      const fl = flaechen(); Object.values(bild).forEach(fl.merk); W.INSELN.forEach((i) => kartenBild.delete(i.id)); fl.frei(); bild = {}; W.meerSetzen(d, wohin); spur.length = 0;
      try { await laden(); } catch (e) { protokoll("insel")(e); if (!tot) { decke.textContent = "Der Wind schläft gerade. Versuch es bitte noch einmal."; karte = null; W.meerSetzen(d, alt); S.sichern(); S.ende(); S = null; d = null; } return; }
      if (tot) return;
      const h = W.insel(W.HEIM[wohin]); dinge = W.verteilen(zufall(wohin === "fern" ? 23 : 7)); gut = W.treibgut(d); nah = ort = null;
      Object.assign(boot, { x: h.x, y: h.y + 200, vx: 0, vy: 0, ziel: null, herzen: W.herzenMax(d) }); sicht.x = Math.max(0, Math.min(W.B - SB, boot.x - SB / 2)); sicht.y = Math.max(0, Math.min(W.H - SH, boot.y - 40 - SH / 2));
      decke.remove(); karte = null; anlegen(h);
    }
    function museum() {
      const text = el("p", { class: "in-funde-text" }), zeig = (i) => { text.textContent = d.funde.includes(i) ? W.FUNDE[i][1] : "Das treibt noch irgendwo im Meer."; };
      const felder = W.FUNDE.map(([z, name], i) => { const hat = d.funde.includes(i), k = waehlbar(el("button", { class: "in-fund" + (hat ? "" : " fehlt") }, el("i", { text: z })), () => { zeig(i); ton(hat ? "punkt" : "ok"); }, { name: hat ? name : "noch nicht gefunden" }); return k; });
      seiteZeigen("in-museum", [el("header", { class: "ab-kopf" }, el("div", {}, el("h1", { text: "Franzis Meeresmuseum" }), el("p", { text: `${d.funde.length} von 24 Fundstücken · ` + (d.funde.length >= 24 ? "vollständig!" : gut.length ? "Heute treibt noch etwas im Meer. Such den Korb, der funkelt!" : "Morgen treibt wieder etwas an.") }))), el("div", { class: "in-funde" }, ...felder), text], ".in-fund:not(.fehlt)", [["OK", "ansehen"], ["STOP", "ablegen"]]);
      const hin = () => zeig(Math.max(0, felder.indexOf(seite.f.jetzt()))), vorher = seite.taste;
      seite.taste = (t) => { const r = vorher(t); if (seite) hin(); return r; }; hin();
    }
    function werft(wahl = "segel") {
      const karten = Object.entries(W.AUSBAU).map(([id, t]) => {
        const st = d.ausbau[id], preis = W.PREISE[st];
        const k = waehlbar(el("button", { class: "in-teil" + (preis > d.muenzen ? " teuer" : "") }, el("i", { text: t.symbol }), el("b", { text: t.name }), el("div", { class: "in-stufen" }, ...[0, 1, 2].map((n) => el("em", { class: n < st ? "da" : "" }))), el("p", { text: preis === undefined ? "Fertig ausgebaut!" : t.texte[st] }), el("strong", {}, preis === undefined ? "✔" : el("span", { text: `${preis}` }), preis === undefined ? null : el("u", { text: "🪙" }))),
          () => { if (W.ausbauen(d, id)) { ton("sieg"); boot.herzen = W.herzenMax(d); S.sichern(); anzeigen(); werft(id); } else { ton("fehler"); api.hinweis(preis === undefined ? "Mehr geht nicht, das ist schon das Beste!" : `Dir fehlen noch ${preis - d.muenzen} Münzen.`); } }, { name: t.name });
        if (id === wahl) k.dataset.start = "1"; return k;
      });
      const farben = W.SEGELFARBEN.map(([f, n], i) => { const hat = d.farben.includes(i), k = waehlbar(el("button", { class: "in-farbe" + (i === d.farbe ? " an" : ""), style: `--f: ${f}` }, hat ? null : el("span", { text: "10" })), () => {
        if (!hat) { if (d.muenzen < 10) { ton("fehler"); api.hinweis(`Neue Segelfarbe: 10 Münzen. Dir fehlen noch ${10 - d.muenzen}.`); return; } d.muenzen -= 10; d.farben.push(i); }
        d.farbe = i; segelFaerben(); ton("ok"); S.sichern(); anzeigen(); werft("farbe" + i); }, { name: n }); if (wahl === "farbe" + i) k.dataset.start = "1"; return k; });
      const bootBild = el("canvas", { class: "in-bootbild", width: 420, height: 460 }), k = bootBild.getContext("2d");
      k.drawImage(gefaerbt(kartenBild.get("segel"), W.SEGELFARBEN[d.farbe][0], 420, 420), 0, 0); k.drawImage(kartenBild.get("rumpf"), 24, 160, 372, 300);
      seiteZeigen("in-werft", [el("header", { class: "ab-kopf" }, el("div", {}, el("h1", { text: d.meer === "fern" ? "Kunos Werft" : "Schildas Werft" }), el("p", { text: "Hier wird dein Boot besser." })), el("div", { class: "ab-marke" }, el("span", { class: "in-mz", text: `${d.muenzen}` }), el("u", { text: "🪙" }))),
        el("div", { class: "in-werft-mitte" }, bootBild, el("div", { class: "in-teile" }, ...karten)), el("div", { class: "in-farben" }, el("b", { text: "Segelfarbe" }), ...farben)], null, [["OK", "kaufen"], ["STOP", "ablegen"]]);
    }

    /* ---------------------------------------------------------------- Seekarte */
    function seekarte(breite, nur = null) {
      const f = breite / (nur ? 3200 : W.B), c = el("canvas", { width: breite, height: Math.round((nur ? 2700 : W.H) * f) }), k = c.getContext("2d");      /* nur: Ausschnitt um einen Schatz */
      const v = k.createLinearGradient(0, 0, 0, c.height); v.addColorStop(0, "#8fd4ec"); v.addColorStop(1, "#5fb4d8"); k.fillStyle = v; k.fillRect(0, 0, c.width, c.height);
      k.strokeStyle = "rgba(255,255,255,.35)"; k.lineWidth = 2; k.beginPath(); for (let x = 1; x < 8; x++) { k.moveTo(x * c.width / 8, 0); k.lineTo(x * c.width / 8, c.height); } for (let y = 1; y < 5; y++) { k.moveTo(0, y * c.height / 5); k.lineTo(c.width, y * c.height / 5); } k.stroke();
      if (nur) k.translate(-Math.max(0, Math.min(W.B - 3200, nur.ort[0] - 1600)) * f, -Math.max(0, Math.min(W.H - 2700, nur.ort[1] - 1500)) * f);
      const schrift = getComputedStyle(wurzel).fontFamily, zf = { klippen: "rgba(120,80,70,.35)", nebel: "rgba(240,240,255,.6)", eis: "rgba(255,255,255,.65)", sturm: "rgba(50,50,120,.4)" };
      for (const i of W.INSELN) {
        const x = i.x * f, y = i.y * f, gr = 900 * f, kennt = d.entdeckt.includes(i.id);
        if (i.zone) { k.fillStyle = zf[i.zone]; k.beginPath(); k.arc(x, y, W.ZONE_R * f, 0, 7); k.fill(); }
        if (kennt) k.drawImage(kartenBild.get(i.id), x - gr / 2, y - gr * 0.52, gr, gr * 0.833);
        else if (W.darfZu(d, i)) { k.fillStyle = "rgba(255,250,240,.85)"; k.beginPath(); k.ellipse(x, y, 260 * f, 200 * f, 0, 0, 7); k.fill(); k.setLineDash([60 * f, 45 * f]); k.lineWidth = 20 * f; k.strokeStyle = "#4a1808"; k.stroke(); k.setLineDash([]); k.font = `800 ${Math.round(280 * f)}px ${schrift}`; k.textAlign = "center"; k.fillStyle = "#a83a18"; k.fillText("?", x, y + 100 * f); }
        else zeichen(k, "🔒", x, y, 260 * f);
        if (kennt && !nur) { k.font = `800 ${Math.round(125 * f)}px ${schrift}`; k.textAlign = "center"; k.lineJoin = "round"; k.lineWidth = 32 * f; k.strokeStyle = "#fffaf0"; k.strokeText(i.name, x, y + 430 * f); k.fillStyle = "#4a1808"; k.fillText(i.name, x, y + 430 * f); }
      }
      if (d.ausbau.laterne > 1 && !nur) for (const m of dinge.muenzen) if (!m.weg) { k.fillStyle = "#ffd046"; k.beginPath(); k.arc(m.x * f, m.y * f, 34 * f, 0, 7); k.fill(); }
      if (d.ausbau.laterne > 2 && !nur) for (const s of W.flaschenDa(d)) k.drawImage(kartenBild.get("flasche"), s.flasche[0] * f - 130 * f, s.flasche[1] * f - 130 * f, 260 * f, 260 * f);
      for (const s of nur ? [nur] : W.orteDa(d)) kreuz(k, s.ort[0] * f, s.ort[1] * f, (nur ? 330 : 260) * f);
      if (!nur) { for (const s of gut) if (d.ausbau.laterne > 2) zeichen(k, "🧺", s.x * f, s.y * f, 260 * f); for (const a of d.auftraege) { const i = W.insel(a.hat ? a.an : a.von); if (W.INSELN.includes(i)) zeichen(k, a.hat ? W.insel(a.von).ware[0] : i.ware[0], (i.x + 330) * f, (i.y - 330) * f, 240 * f); } }
      k.strokeStyle = "#e23b2e"; k.lineWidth = 34 * f; k.beginPath(); k.arc(boot.x * f, boot.y * f, 170 * f, 0, 7); k.stroke(); zeichen(k, "⛵", boot.x * f, boot.y * f, 230 * f);
      return c;
    }
    function karteZeigen() {
      ton("ok");
      const liste = d.auftraege.length ? d.auftraege.map((a) => { const v = W.insel(a.von), n = W.insel(a.an); return el("li", { class: a.hat ? "hat" : "" }, el("i", { text: v.ware[0] }), el("span", { text: a.hat ? `Bring ${v.ware[1]} zu ${n.wer} (${n.name}).` : `Hol ${v.ware[1]}: ${v.name}, für ${n.wer}.` })); }) : [el("li", {}, el("i", { text: "💡" }), el("span", { text: "Noch kein Auftrag. Segle zu einer Insel und frag nach!" }))];
      const zu = knopf("Weiter segeln", () => ablegen()); zu.dataset.start = "1";
      seiteZeigen("in-karte", [el("div", { class: "in-papier" }, seekarte(1240)), el("aside", {}, el("h1", { text: d.meer === "fern" ? "Fernes Meer" : "Seekarte" }), el("p", { text: `${W.entdecktHier(d)} von 12 Inseln · ${W.schaetzeHier(d)} von 6 Schätzen` }), el("ul", {}, ...liste), zu)], null, [["OK", "weiter"]]);
    }

    wurzel.append(el("p", { class: "ab-laedt", text: "Franzi hisst die Segel …" }));
    spielstand(api, "insel", W.neuerStand()).then(async (s) => {
      d = s.d; W.meerSetzen(d); await laden();
      if (tot) return;
      S = s; dinge = W.verteilen(zufall(d.meer === "fern" ? 23 : 7)); gut = W.treibgut(d); boot.x = d.x; boot.y = d.y; boot.herzen = W.herzenMax(d);
      sicht.x = Math.max(0, Math.min(W.B - SB, boot.x - SB / 2)); sicht.y = Math.max(0, Math.min(W.H - SH, boot.y - 40 - SH / 2));
      segelFaerben(); anzeigen();
      wurzel.replaceChildren(leinwand, el("div", { class: "in-oben" }, herzen, geld), zettel, rat, tafel);
      if (d.entdeckt.length === 1 && !d.auftraege.length) sagen("Pfeile halten: segeln. Leg an einer Insel an!  OK: Seekarte", 9000);
      haft.takt(1000 / 60, schritt, malen);
      const zeigen = (e) => { if (karte || seite || heben) return; const r = leinwand.getBoundingClientRect(); boot.ziel = [sicht.x + (e.clientX - r.left) * SB / r.width, sicht.y + (e.clientY - r.top) * SH / r.height]; const ff = window.FernsehFranzi?.zustand; if (ff) ff.letzteTaste = Date.now(); };
      haft.an(leinwand, "pointerdown", (e) => { e.preventDefault(); if (heben) { haken(); return; } if (rennen) { zeigen(e); return; } const i = nah; zeigen(e); if (i && Math.hypot(i.x - boot.ziel[0], i.y - boot.ziel[1]) < 260) { boot.ziel = null; anlegen(i); } else if (ort && Math.hypot(ort.ort[0] - boot.ziel[0], ort.ort[1] - boot.ziel[1]) < 120) handeln(); });
      haft.an(leinwand, "pointermove", (e) => { if (e.buttons) zeigen(e); });
      haft.intervall(() => { if (d.x !== Math.round(boot.x) || d.y !== Math.round(boot.y)) { d.x = Math.round(boot.x); d.y = Math.round(boot.y); S.sichern(); } }, 15000);
    }).catch((e) => { protokoll("insel")(e); if (!tot) wurzel.replaceChildren(el("p", { class: "ab-laedt", text: "Das Boot ist gerade in der Werft. Versuch es bitte noch einmal." })); });
    const haken = () => { if (heben.art === "pendeln") { heben.art = "runter"; ton("glocke"); } };
    function handeln() {
      if (ort) { heben = { schatz: ort, art: "pendeln", t: 0, x: 0, y: 0, tempo: 1.5 + Math.min(8, ort.id) * 0.12, kiste: (ort.id % 2 ? 1 : -1) * (85 + (ort.id - 1) % 6 * 25), hat: false }; boot.vx = boot.vy = 0; ton("ok"); sagen("OK: Haken fallen lassen", 1e9); return; }
      if (nah) { anlegen(nah); return; }
      karteZeigen();
    }
    return {
      taste(t) {
        if (karte) { karte.taste(t); return true; }
        if (seite) return seite.taste(t);
        if (!S) return false;
        const ok = t === "Enter" || t === " ";
        if (heben) { if (ok) haken(); else if (t === "Escape" || t === "Backspace") { heben = null; rat.hidden = true; ort = null; } return true; }
        if (rennen) {
          if (t === "Escape" || t === "Backspace") { const k = rennen.k; rennen.los = Math.max(rennen.los, 0); karte = feier(wurzel, { titel: "Kurze Pause", text: "Die Uhr steht still.", jubel: false, gesicht: "froh", knoepfe: [["Weiterfahren", () => { karte.zu(); karte = null; }], ["Von vorn", () => { karte.zu(); karte = null; rennenEnde(); rennenStart(k); }], ["Aufhören", () => { karte.zu(); karte = null; rennenEnde(); }]] }); return true; }
          return ok || t.startsWith("Arrow");
        }
        if (ok) { handeln(); return true; }
        return t.startsWith("Arrow");
      },
      schliesse() { tot = true; if (S && d) { d.x = Math.round(boot.x); d.y = Math.round(boot.y); S.sichern(); } S?.ende(); haft.alles(); const fl = flaechen(); Object.values(bild).forEach(fl.merk); if (segelBild) fl.merk(segelBild); fl.schluss(wurzel); kartenBild.clear(); },
      pruefen: () => ({ d, boot, dinge, sicht, W, heben: () => heben, gut: () => gut, nah: () => nah, rennen: () => rennen, regatta, rennenStart }),
    };
  },
};
