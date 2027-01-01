/* FernsehFranzi 8.0.149 – RC-Wettrennen am Fernseher (Handyspiel mit Neige-Steuerung).
 *
 * Der Server (raum.py, Klasse Rennen) verwaltet Rennen, Punkte und welche Strecke dran ist; diese Tafel rechnet die Autos
 * und meldet Runden und „im Ziel“. Stufe 1 „Einfach“: das Auto fährt dahin, wohin man neigt (Neigung = Gas). Stufe 2
 * „Profi“: links/rechts lenkt wie ein echtes RC-Auto, Gas gibt es selbst, nach hinten kippen bremst. Auf der Wiese geht es
 * nur halb so schnell, Autos schubsen sich. Das Kind am Fernseher fährt mit, sobald es einen Pfeil drückt.
 * Bilder: web/bilder/spiele/rennen/*.png (selbst gezeichnet, werkzeuge/spielgrafik.py) - die Eltern ersetzen sie
 * unter Aussehen → Bilder → „RC-Wettrennen“. Grafik: „sparsam“ flach, „hoch“ mit Randsteinen, Bremsspuren und Staub.
 */
import { el, stufe } from "../gemeinsam.js";
import { ton, hafter, canvasScharf } from "./kern.js";
import { lenkwerte, rueckmeldung } from "./neigung.js";
import { zeichen } from "./spielgrafik.js";   /* v9 P19 */
import { baueStrecke, startplaetze, fahrSchritt, kontrollpunkt, AUTO_R as R, FELD_B, FELD_H, BREITE } from "./rennen-strecke.js";

const AUTO_L = 0.78, AUTO_B = 0.52;
const BILDER = ["gras", "strasse", "auto", "ziellinie", "reifen", "baum"];
const fertigGeladen = (b) => b && b.complete && b.naturalWidth > 0;

function bilderLaden() {
  const bilder = {};
  for (const n of BILDER) { const b = new Image(); b.src = `/bilder/spiele/rennen/${n}.png`; bilder[n] = b; }
  return bilder;
}

/** Auto in Spielerfarbe: Bild × Farbe, Durchsichtigkeit vom Bild. Ohne Bild ein farbiges Rechteck. */
function eingefaerbt(bild, farbe) {
  const c = document.createElement("canvas");
  c.width = 96; c.height = 64;
  const g = c.getContext("2d");
  if (!fertigGeladen(bild)) {
    g.fillStyle = farbe; g.beginPath(); g.roundRect(6, 10, 84, 44, 16); g.fill();
    g.fillStyle = "rgba(120,190,240,.9)"; g.fillRect(60, 18, 20, 28);
    return c;
  }
  g.drawImage(bild, 0, 0, 96, 64);
  g.globalCompositeOperation = "multiply";
  g.fillStyle = farbe; g.fillRect(0, 0, 96, 64);
  g.globalCompositeOperation = "destination-in";
  g.drawImage(bild, 0, 0, 96, 64);
  return c;
}

export function rennTafel(box, melde) {
  const haft = hafter();
  const lenk = lenkwerte();
  haft.weg(() => lenk.stopp());
  const fuehl = rueckmeldung(melde);                       /* 9.1.2: Handy vibriert bei Stoß, Runde, Ziel */
  const bilder = bilderLaden();
  const leinwand = el("canvas", { class: "mm-leinwand" });
  const kopf = el("div", { class: "mm-kopf" });
  const gross = el("div", { class: "mm-gross" });
  box.replaceChildren(el("div", { class: "mm-tafel rn-tafel" }, kopf, el("div", { class: "mm-feld" }, leinwand, gross)));
  let z = null, strecke = null, schluessel = null, g2 = null, s = 40, ox = 0, oy = 0, statisch = null, spuren = null;
  let autos = new Map(), tvMitGemeldet = false, staub = [];

  function groesse() {
    const r = box.querySelector(".mm-feld").getBoundingClientRect();
    const B = Math.max(320, r.width), H = Math.max(180, r.height);
    g2 = canvasScharf(leinwand, B, H);
    s = Math.min(B / FELD_B, H / FELD_H);
    ox = (B - s * FELD_B) / 2; oy = (H - s * FELD_H) / 2;
    statisch = null; spuren = null;
  }
  if (typeof ResizeObserver === "function") {
    const beobachter = new ResizeObserver(() => groesse());
    beobachter.observe(box.querySelector(".mm-feld"));
    haft.weg(() => beobachter.disconnect());
  } else haft.an(window, "resize", groesse);

  function neuesRennen() {
    strecke = baueStrecke(z.tv.strecke);
    schluessel = `${z.tv.rennen}|${z.tv.strecke}`;
    tvMitGemeldet = false; staub = [];
    const plaetze = startplaetze(strecke, z.tv.teilnehmer.length);
    autos = new Map();
    z.tv.teilnehmer.forEach((sid, i) => {
      const p = z.spieler.find((x) => x.id === sid) || { symbol: "🚗", farbe: "#ccc", name: "?" };
      autos.set(sid, { sid, ...plaetze[i], v: 0, farbe: p.farbe, symbol: p.symbol, bild: null, runde: 1, naechsteKontrolle: 1,
                       imZiel: false, wiese: false });
    });
    groesse();
  }

  /* ------------------------------------------------ Fahren */
  function fahre(a, dt, laeuft) {
    const darf = laeuft && !a.imZiel && (a.sid !== "tv" || z.tv.tv_mit || tvMitGemeldet);
    const { dreh, stoss } = fahrSchritt(a, darf ? lenk.wert(a.sid) : null, z.tv.stufe, strecke, dt);
    if (stoss && darf) { ton("anschlag", { laut: 0.08 }); fuehl(a.sid, "stoss"); }
    if (!laeuft || a.imZiel) return;
    const ereignis = kontrollpunkt(a, strecke, z.tv.runden);
    if (ereignis === "ziel") { a.imZiel = true; ton("sieg"); melde({ art: "ziel", sid: a.sid }); fuehl(a.sid, "sieg"); }
    else if (ereignis === "runde") { ton("punkt"); melde({ art: "runde", sid: a.sid, n: a.runde }); fuehl(a.sid, "gut"); }
    if (stufe() === "hoch" && a.v > 1.2) {
      if (a.wiese && Math.random() < 0.5) staub.push({ x: a.x - Math.cos(a.w) * 0.3, y: a.y - Math.sin(a.w) * 0.3, alt: 0 });
      if (Math.abs(dreh) > 0.07 && spuren) bremsspur(a);
    }
  }

  function stoesse(liste) {
    for (let i = 0; i < liste.length; i++) for (let j = i + 1; j < liste.length; j++) {
      const a = liste[i], b = liste[j], dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy);
      if (d >= 2 * R || d < 1e-6) continue;
      const ux = dx / d, uy = dy / d, ueber = (2 * R - d) / 2;
      a.x -= ux * ueber; a.y -= uy * ueber; b.x += ux * ueber; b.y += uy * ueber;
      a.v *= 0.85; b.v *= 0.85;
    }
  }

  function logik() {
    if (!z || !strecke) return;
    const dt = 1 / 30;
    lenk.takt(dt);
    const laeuft = z.tv.phase === "fahren";
    const liste = [...autos.values()];
    for (const a of liste) fahre(a, dt, laeuft);
    stoesse(liste);
    for (const t of staub) t.alt += dt;
    if (staub.length) staub = staub.filter((t) => t.alt < 0.5).slice(-80);
  }

  /* ------------------------------------------------ Zeichnen */
  const P = (x, y) => [ox + x * s, oy + y * s];

  function bremsspur(a) {
    const g = spuren.getContext("2d");
    const f = leinwand.width / parseFloat(leinwand.style.width);
    g.setTransform(f, 0, 0, f, 0, 0);
    g.fillStyle = "rgba(20,20,20,.18)";
    for (const seite of [-1, 1]) {
      const hx = a.x - Math.cos(a.w) * 0.28 + Math.cos(a.w + Math.PI / 2) * seite * 0.18;
      const hy = a.y - Math.sin(a.w) * 0.28 + Math.sin(a.w + Math.PI / 2) * seite * 0.18;
      const [px, py] = P(hx, hy);
      g.beginPath(); g.arc(px, py, Math.max(1, s * 0.045), 0, Math.PI * 2); g.fill();
    }
  }

  function muster(g, bild, kachel, ersatz) {
    if (!fertigGeladen(bild)) return ersatz;
    const m = g.createPattern(bild, "repeat");
    if (m && m.setTransform) m.setTransform(new DOMMatrix().translate(ox, oy).scale((kachel * s) / bild.naturalWidth));
    return m || ersatz;
  }

  function statischZeichnen() {
    const c = document.createElement("canvas");
    c.width = leinwand.width; c.height = leinwand.height;
    const g = c.getContext("2d"), f = leinwand.width / parseFloat(leinwand.style.width);
    g.setTransform(f, 0, 0, f, 0, 0);
    const hoch = stufe() === "hoch";
    g.fillStyle = muster(g, bilder.gras, 1.6, "#62ac48");
    g.fillRect(ox, oy, FELD_B * s, FELD_H * s);
    const weg = new Path2D();
    strecke.punkte.forEach(([x, y], i) => { const [px, py] = P(x, y); if (i) weg.lineTo(px, py); else weg.moveTo(px, py); });
    weg.closePath();
    g.lineJoin = "round"; g.lineCap = "round";
    if (hoch) {                                                                   /* Randsteine rot/weiß */
      g.lineWidth = (BREITE + 0.2) * s; g.strokeStyle = "#d8402f"; g.stroke(weg);
      g.lineCap = "butt";                                                         /* runde Enden würden die Lücken zudecken */
      g.setLineDash([0.35 * s, 0.35 * s]); g.strokeStyle = "#f4f4f4"; g.stroke(weg); g.setLineDash([]);
      g.lineCap = "round";
    } else {
      g.lineWidth = (BREITE + 0.1) * s; g.strokeStyle = "#f4f4f4"; g.stroke(weg);
    }
    g.lineWidth = BREITE * s; g.strokeStyle = muster(g, bilder.strasse, 1.4, "#5c6068"); g.stroke(weg);
    g.lineCap = "butt";
    g.lineWidth = Math.max(1, 0.05 * s); g.setLineDash([0.4 * s, 0.4 * s]); g.strokeStyle = "rgba(255,255,255,.45)"; g.stroke(weg); g.setLineDash([]);
    const [sx, sy] = P(...strecke.punkte[0]);                                     /* Start/Ziel quer zur Fahrtrichtung */
    g.save(); g.translate(sx, sy); g.rotate(strecke.richtung[0] + Math.PI / 2);
    if (fertigGeladen(bilder.ziellinie)) g.drawImage(bilder.ziellinie, -BREITE * s / 2, -0.15 * s, BREITE * s, 0.3 * s);
    else { g.fillStyle = "#fff"; g.fillRect(-BREITE * s / 2, -0.15 * s, BREITE * s, 0.3 * s); }
    g.restore();
    for (const d of strecke.deko) {
      const bild = bilder[d.art], gr = d.groesse * s, [px, py] = P(d.x, d.y);
      if (fertigGeladen(bild)) g.drawImage(bild, px - gr / 2, py - gr / 2, gr, gr);
      else { g.fillStyle = d.art === "baum" ? "#2e7838" : "#222"; g.beginPath(); g.arc(px, py, gr / 2, 0, Math.PI * 2); g.fill(); }
    }
    return c;
  }

  function autoZeichnen(g, a, hoch) {
    if (!a.bild) a.bild = eingefaerbt(bilder.auto, a.farbe);
    const [px, py] = P(a.x, a.y);
    g.save(); g.translate(px, py); g.rotate(a.w);
    if (hoch) { g.fillStyle = "rgba(0,0,0,.28)"; g.beginPath(); g.roundRect(-AUTO_L * s / 2 + 3, -AUTO_B * s / 2 + 4, AUTO_L * s, AUTO_B * s, 6); g.fill(); }
    g.drawImage(a.bild || eingefaerbt(null, a.farbe), -AUTO_L * s / 2, -AUTO_B * s / 2, AUTO_L * s, AUTO_B * s);
    g.restore();
    zeichen(g, a.symbol, px, py - AUTO_B * s * 0.6 - s * 0.24, s * 0.42);
  }

  function zeichne() {
    if (!z || !strecke || !g2) return;
    const hoch = stufe() === "hoch";
    if (!statisch) statisch = statischZeichnen();
    if (!spuren && hoch) { spuren = document.createElement("canvas"); spuren.width = leinwand.width; spuren.height = leinwand.height; }
    g2.save(); g2.setTransform(1, 0, 0, 1, 0, 0); g2.clearRect(0, 0, leinwand.width, leinwand.height);
    g2.drawImage(statisch, 0, 0);
    if (spuren && hoch) g2.drawImage(spuren, 0, 0);
    g2.restore();
    for (const t of staub) {
      const [px, py] = P(t.x, t.y);
      g2.globalAlpha = 0.5 * (1 - t.alt / 0.5); g2.fillStyle = "#b89a62";
      g2.beginPath(); g2.arc(px, py, s * (0.06 + t.alt * 0.25), 0, Math.PI * 2); g2.fill();
    }
    g2.globalAlpha = 1;
    for (const a of autos.values()) {
      g2.globalAlpha = a.sid === "tv" && !(z.tv.tv_mit || tvMitGemeldet) ? 0.35 : 1;
      autoZeichnen(g2, a, hoch);
    }
    g2.globalAlpha = 1;
  }

  function kopfZeigen() {
    const tv = z.tv;
    kopf.replaceChildren(el("span", { class: "mm-runde", text: `🏎️ Rennen ${tv.rennen}/${tv.anzahl} · ${strecke ? strecke.name : ""}` }),
      ...tv.teilnehmer.map((sid) => {
        const p = z.spieler.find((x) => x.id === sid);
        if (!p) return null;
        const platz = tv.im_ziel.indexOf(sid), a = autos.get(sid);
        return el("span", { class: "mm-spieler" + (platz >= 0 ? " ziel" : ""), style: `border-color:${p.farbe}` },
          `${p.symbol} ${p.name}`, platz >= 0 ? el("b", { text: ` ${["🥇", "🥈", "🥉"][platz] || "🏁"}` })
            : el("small", { text: ` ${Math.min(a ? a.runde : 1, tv.runden)}/${tv.runden}` }));
      }).filter(Boolean),
      el("span", { class: "mm-zeit", text: tv.phase === "fahren" ? `${tv.schluss_bald ? "🏁" : "⏳"} ${tv.rest} s` : "" }));
    gross.textContent = tv.phase === "zeigen" ? (tv.rest > 0 ? String(tv.rest) : "Los!")
      : tv.phase === "auswerten" ? (tv.im_ziel.length ? "🏁 Zieleinlauf!" : "⏰ Zeit um!") : "";
    gross.hidden = !gross.textContent;
    const tvWartet = tv.teilnehmer.includes("tv") && !(tv.tv_mit || tvMitGemeldet);
    box.querySelector(".mm-tafel").dataset.tvWartet = tvWartet && tv.phase !== "auswerten" ? "ja" : "nein";
  }

  const steuer = haft.takt(1000 / 30, logik, zeichne);
  steuer.pausierbar = true;                                /* 8.0.278: Start-Knopf / P hält auch die Runden-Uhr auf dem Server an */
  steuer.beiPause = (an) => melde({ art: "pause", an });
  haft.an(bilder.auto, "load", () => { for (const a of autos.values()) a.bild = null; });
  for (const n of ["gras", "strasse", "ziellinie", "reifen", "baum"]) haft.an(bilder[n], "load", () => { statisch = null; });

  return {
    aktualisiere(neu) {
      z = neu;
      if (`${z.tv.rennen}|${z.tv.strecke}` !== schluessel) neuesRennen();
      for (const sid of z.tv.im_ziel) { const a = autos.get(sid); if (a) a.imZiel = true; }
      kopfZeigen();
    },
    taste(t) {
      if (!lenk.taste(t)) return t === "Enter" || t === " ";
      if (z && z.tv.teilnehmer.includes("tv") && !z.tv.tv_mit && !tvMitGemeldet) { tvMitGemeldet = true; melde({ art: "tv_mit" }); }
      return true;
    },
    stopp() { haft.alles(); },
  };
}
