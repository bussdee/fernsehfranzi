/* FernsehFranzi 8.0.148 – Murmel-Labyrinth am Fernseher (Handyspiel mit Neige-Steuerung).
 *
 * Der Server (raum.py, Klasse Murmel) verwaltet Runden, Punkte und die Saat; diese Tafel baut daraus das Labyrinth (für
 * alle gleich), rechnet die Murmeln (Neigen = Beschleunigung, Wände und andere Murmeln stoßen ab, Löcher schicken zurück
 * zum Start) und meldet „im Ziel“ und Sterne an den Server. Das Kind am Fernseher lenkt mit den Pfeilen und spielt mit,
 * sobald es zum ersten Mal einen Pfeil drückt.
 * Bilder: web/bilder/spiele/murmel/*.png (selbst gezeichnet, werkzeuge/spielgrafik.py) - die Eltern ersetzen sie
 * unter Aussehen → Bilder → „Murmel-Labyrinth“. Grafik: „sparsam“ flach, „hoch“ mit Schatten, Glanz und Spuren.
 */
import { el, stufe } from "../gemeinsam.js";
import { ton, hafter, canvasScharf } from "./kern.js";
import { lenkwerte, rueckmeldung } from "./neigung.js";
import { zeichen } from "./spielgrafik.js";   /* v9 P19 */
import { baueBrett } from "./murmel-brett.js";

const R = 0.32, BESCHL = 10, REIBUNG = 1.5, MAX_V = 6.5, PRALL = 0.3;
const BILDER = ["brett", "wand", "loch", "ziel", "stern", "murmel"];

/** Kollision Kreis gegen Wandzellen: herausschieben und abprallen lassen. */
function wandStoss(m, g) {
  const x0 = Math.floor(m.x - R), x1 = Math.floor(m.x + R), y0 = Math.floor(m.y - R), y1 = Math.floor(m.y + R);
  let stoss = 0;
  for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
    if (!(g[y] && g[y][x])) continue;
    const nx = Math.max(x, Math.min(m.x, x + 1)), ny = Math.max(y, Math.min(m.y, y + 1));
    let dx = m.x - nx, dy = m.y - ny;
    const d = Math.hypot(dx, dy);
    if (d >= R) continue;
    if (d < 1e-6) { dx = 0; dy = -1; } else { dx /= d; dy /= d; }
    m.x += dx * (R - d); m.y += dy * (R - d);
    const vn = m.vx * dx + m.vy * dy;
    if (vn < 0) { m.vx -= (1 + PRALL) * vn * dx; m.vy -= (1 + PRALL) * vn * dy; stoss = Math.max(stoss, -vn); }
  }
  return stoss;
}

function murmelStoss(a, b) {
  const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy);
  if (d >= 2 * R || d < 1e-6) return;
  const nx = dx / d, ny = dy / d, ueber = (2 * R - d) / 2;
  a.x -= nx * ueber; a.y -= ny * ueber; b.x += nx * ueber; b.y += ny * ueber;
  const va = a.vx * nx + a.vy * ny, vb = b.vx * nx + b.vy * ny;
  if (va - vb <= 0) return;
  const t = (va - vb) * 0.9;
  a.vx -= t * nx; a.vy -= t * ny; b.vx += t * nx; b.vy += t * ny;
}

function bilderLaden() {
  const bilder = {};
  for (const n of BILDER) { const b = new Image(); b.src = `/bilder/spiele/murmel/${n}.png`; bilder[n] = b; }
  return bilder;
}
const fertigGeladen = (b) => b && b.complete && b.naturalWidth > 0;

/** Spieltafel in `box`. melde(daten) schickt eine Meldung an den Server (tv_aktion). */
export function murmelTafel(box, melde) {
  const haft = hafter();
  const lenk = lenkwerte();
  haft.weg(() => lenk.stopp());
  const fuehl = rueckmeldung(melde);                       /* 9.1.2: Handy vibriert bei Stoß, Loch, Stern, Ziel */
  const bilder = bilderLaden();
  const leinwand = el("canvas", { class: "mm-leinwand" });
  const kopf = el("div", { class: "mm-kopf" });
  const gross = el("div", { class: "mm-gross" });
  box.replaceChildren(el("div", { class: "mm-tafel" }, kopf, el("div", { class: "mm-feld" }, leinwand, gross)));
  let z = null, brett = null, saat = null, g2 = null, zelle = 40, ox = 0, oy = 0, statisch = null;
  let murmeln = new Map(), sterneWeg = new Set(), gemeldet = new Set(), tvMitGemeldet = false, spuren = [];

  function groesse() {
    const r = box.querySelector(".mm-feld").getBoundingClientRect();
    const B = Math.max(320, r.width), H = Math.max(200, r.height);
    g2 = canvasScharf(leinwand, B, H);
    if (!brett) return;
    zelle = Math.floor(Math.min(B / brett.W, H / brett.H));
    ox = Math.floor((B - zelle * brett.W) / 2); oy = Math.floor((H - zelle * brett.H) / 2);
    statisch = null;
  }
  if (typeof ResizeObserver === "function") {          /* das Feld bekommt seine Größe erst nach dem Einhängen */
    const beobachter = new ResizeObserver(() => groesse());
    beobachter.observe(box.querySelector(".mm-feld"));
    haft.weg(() => beobachter.disconnect());
  } else haft.an(window, "resize", groesse);

  function neuesBrett() {
    brett = baueBrett(z.tv.saat, z.tv.stufe, z.tv.sterne_anzahl);
    saat = z.tv.saat;
    sterneWeg = new Set(); gemeldet = new Set(); tvMitGemeldet = false; spuren = [];
    murmeln = new Map();
    z.tv.teilnehmer.forEach((sid, i) => {
      const s = z.spieler.find((p) => p.id === sid) || { symbol: "⚪", farbe: "#ccc", name: "?" };
      murmeln.set(sid, { sid, x: 1.5 + ((i % 3) - 1) * 0.12, y: 1.5 + (Math.floor(i / 3) - 0.5) * 0.12, vx: 0, vy: 0,
                         farbe: s.farbe, symbol: s.symbol, fall: 0, imZiel: false });
    });
    groesse();
  }

  /* ------------------------------------------------ Bewegung */
  function logik() {
    if (!z || !brett) return;
    const dt = 1 / 30;
    lenk.takt(dt);
    const laeuft = z.tv.phase === "rollen";
    const liste = [...murmeln.values()];
    for (const m of liste) {
      if (m.imZiel) continue;
      if (m.fall > 0) {                                  /* fällt ins Loch → zurück zum Start */
        m.fall += dt;
        if (m.fall > 0.7) Object.assign(m, { x: 1.5, y: 1.5, vx: 0, vy: 0, fall: 0 });
        continue;
      }
      const [lx, ly] = laeuft && (m.sid !== "tv" || z.tv.tv_mit || tvMitGemeldet) ? lenk.wert(m.sid) : [0, 0];
      m.vx += lx * BESCHL * dt; m.vy += ly * BESCHL * dt;
      const reib = Math.max(0, 1 - REIBUNG * dt);
      m.vx *= reib; m.vy *= reib;
      const v = Math.hypot(m.vx, m.vy);
      if (v > MAX_V) { m.vx *= MAX_V / v; m.vy *= MAX_V / v; }
      for (let s = 0; s < 2; s++) {
        m.x += m.vx * dt / 2; m.y += m.vy * dt / 2;
        const stoss = wandStoss(m, brett.g);
        if (stoss > 2.5 && stufe() !== "aus") ton("anschlag", { laut: Math.min(0.12, stoss / 40) });
        if (stoss > 3.5 && laeuft) fuehl(m.sid, "stoss");
      }
      if (stufe() === "hoch" && v > 1) spuren.push({ x: m.x, y: m.y, farbe: m.farbe, alt: 0 });
      if (!laeuft) continue;
      for (const l of brett.loecher) {
        if (Math.hypot(m.x - l[0] - 0.5, m.y - l[1] - 0.5) < 0.36) { m.fall = 0.001; m.fx = l[0] + 0.5; m.fy = l[1] + 0.5; ton("fehler"); fuehl(m.sid, "schlecht"); break; }
      }
      brett.sterne.forEach((st, nr) => {
        if (!sterneWeg.has(nr) && Math.hypot(m.x - st[0] - 0.5, m.y - st[1] - 0.5) < 0.5) {
          sterneWeg.add(nr); ton("punkt"); melde({ art: "stern", sid: m.sid, nr }); fuehl(m.sid, "gut");
        }
      });
      if (Math.hypot(m.x - brett.ziel[0] - 0.5, m.y - brett.ziel[1] - 0.5) < 0.45 && !gemeldet.has(m.sid)) {
        gemeldet.add(m.sid); m.imZiel = true; ton("sieg"); melde({ art: "ziel", sid: m.sid }); fuehl(m.sid, "sieg");
      }
    }
    for (let i = 0; i < liste.length; i++) for (let j = i + 1; j < liste.length; j++) {
      if (!liste[i].imZiel && !liste[j].imZiel && !liste[i].fall && !liste[j].fall) murmelStoss(liste[i], liste[j]);
    }
    for (const s of spuren) s.alt += dt;
    if (spuren.length) spuren = spuren.filter((s) => s.alt < 0.6).slice(-120);
  }

  /* ------------------------------------------------ Zeichnen */
  function kachel(g, bild, x, y, b, h, ersatz) {
    if (fertigGeladen(bild)) g.drawImage(bild, x, y, b, h);
    else { g.fillStyle = ersatz; g.fillRect(x, y, b, h); }
  }

  function statischZeichnen() {
    const c = document.createElement("canvas");
    c.width = leinwand.width; c.height = leinwand.height;
    const g = c.getContext("2d");
    g.setTransform(leinwand.width / parseFloat(leinwand.style.width), 0, 0, leinwand.width / parseFloat(leinwand.style.width), 0, 0);
    const hoch = stufe() === "hoch";
    for (let y = 0; y < brett.H; y++) for (let x = 0; x < brett.W; x++) {
      if (!brett.g[y][x]) kachel(g, bilder.brett, ox + x * zelle, oy + y * zelle, zelle + 0.5, zelle + 0.5, "#deb884");
    }
    if (hoch) {                                          /* Schatten der Wände nach rechts unten */
      g.fillStyle = "rgba(0,0,0,.28)";
      for (let y = 0; y < brett.H; y++) for (let x = 0; x < brett.W; x++) {
        if (brett.g[y][x]) g.fillRect(ox + x * zelle + zelle * 0.18, oy + y * zelle + zelle * 0.18, zelle, zelle);
      }
    }
    for (let y = 0; y < brett.H; y++) for (let x = 0; x < brett.W; x++) {
      if (brett.g[y][x]) kachel(g, bilder.wand, ox + x * zelle, oy + y * zelle, zelle + 0.5, zelle + 0.5, "#7a4e2c");
    }
    for (const l of brett.loecher) kachel(g, bilder.loch, ox + l[0] * zelle, oy + l[1] * zelle, zelle, zelle, "#1a0f08");
    kachel(g, bilder.ziel, ox + brett.ziel[0] * zelle - zelle * 0.1, oy + brett.ziel[1] * zelle - zelle * 0.1, zelle * 1.2, zelle * 1.2, "#ffd64d");
    return c;
  }

  function murmelZeichnen(g, m, hoch) {
    let px = ox + m.x * zelle, py = oy + m.y * zelle, r = R * zelle;
    if (m.fall > 0) { const f = Math.max(0, 1 - m.fall / 0.6); px = ox + m.fx * zelle; py = oy + m.fy * zelle; r *= f; if (r < 1) return; }
    if (hoch) { g.fillStyle = "rgba(0,0,0,.3)"; g.beginPath(); g.ellipse(px + r * 0.35, py + r * 0.45, r, r * 0.8, 0, 0, Math.PI * 2); g.fill(); }
    g.fillStyle = m.farbe;
    g.beginPath(); g.arc(px, py, r, 0, Math.PI * 2); g.fill();
    if (fertigGeladen(bilder.murmel)) g.drawImage(bilder.murmel, px - r, py - r, r * 2, r * 2);
    else { g.fillStyle = "rgba(255,255,255,.7)"; g.beginPath(); g.arc(px - r * 0.35, py - r * 0.35, r * 0.25, 0, Math.PI * 2); g.fill(); }
    zeichen(g, m.symbol, px, py - r - 1 - zelle * 0.24, zelle * 0.42);
  }

  function zeichne() {
    if (!z || !brett || !g2) return;
    const hoch = stufe() === "hoch";
    if (!statisch) statisch = statischZeichnen();
    g2.save(); g2.setTransform(1, 0, 0, 1, 0, 0); g2.clearRect(0, 0, leinwand.width, leinwand.height);
    g2.drawImage(statisch, 0, 0); g2.restore();
    const t = performance.now() / 1000;
    brett.sterne.forEach((st, nr) => {
      if (sterneWeg.has(nr)) return;
      const hub = hoch ? Math.sin(t * 3 + nr) * zelle * 0.06 : 0;
      kachel(g2, bilder.stern, ox + st[0] * zelle + zelle * 0.12, oy + st[1] * zelle + zelle * 0.12 + hub, zelle * 0.76, zelle * 0.76, "#ffc428");
    });
    for (const s of spuren) {
      g2.globalAlpha = 0.25 * (1 - s.alt / 0.6); g2.fillStyle = s.farbe;
      g2.beginPath(); g2.arc(ox + s.x * zelle, oy + s.y * zelle, R * zelle * 0.5, 0, Math.PI * 2); g2.fill();
    }
    g2.globalAlpha = 1;
    for (const m of murmeln.values()) {
      if (m.imZiel) continue;
      const wartet = m.sid === "tv" && !(z.tv.tv_mit || tvMitGemeldet);
      g2.globalAlpha = wartet ? 0.35 : 1;
      murmelZeichnen(g2, m, hoch);
    }
    g2.globalAlpha = 1;
  }

  function kopfZeigen() {
    const tv = z.tv;
    kopf.replaceChildren(el("span", { class: "mm-runde", text: `🔵 Runde ${tv.runde}/${tv.runden}` }),
      ...tv.teilnehmer.map((sid) => {
        const s = z.spieler.find((p) => p.id === sid);
        if (!s) return null;
        const platz = tv.im_ziel.indexOf(sid);
        const sterne = (tv.sterne[sid] || []).length;
        return el("span", { class: "mm-spieler" + (platz >= 0 ? " ziel" : ""), style: `border-color:${s.farbe}` },
          `${s.symbol} ${s.name}`, platz >= 0 ? el("b", { text: ` ${["🥇", "🥈", "🥉"][platz] || "✔"}` }) : null,
          sterne ? el("small", { text: ` ⭐${sterne}` }) : null);
      }).filter(Boolean),
      el("span", { class: "mm-zeit", text: tv.phase === "rollen" ? `⏳ ${tv.rest} s` : "" }));
    const tvWartet = tv.teilnehmer.includes("tv") && !(tv.tv_mit || tvMitGemeldet);
    gross.textContent = tv.phase === "zeigen" ? (tv.rest > 0 ? String(tv.rest) : "Los!")
      : tv.phase === "auswerten" ? (tv.im_ziel.length ? "🏁 Geschafft!" : "⏰ Zeit um!") : "";
    gross.hidden = !gross.textContent;
    box.querySelector(".mm-tafel").dataset.tvWartet = tvWartet && tv.phase !== "auswerten" ? "ja" : "nein";
  }

  const steuer = haft.takt(1000 / 30, logik, zeichne);
  steuer.pausierbar = true;                                /* 8.0.278: Start-Knopf / P hält auch die Runden-Uhr auf dem Server an */
  steuer.beiPause = (an) => melde({ art: "pause", an });
  for (const n of ["brett", "wand", "loch", "ziel"]) haft.an(bilder[n], "load", () => { statisch = null; });   /* Bild kam nach dem ersten Zeichnen */

  return {
    /** neuer Stand vom Server (alle 0,4 s) */
    aktualisiere(neu) {
      z = neu;
      if (z.tv.saat !== saat) neuesBrett();
      for (const sid of z.tv.im_ziel) { const m = murmeln.get(sid); if (m) { m.imZiel = true; gemeldet.add(sid); } }
      for (const liste of Object.values(z.tv.sterne || {})) for (const nr of liste) sterneWeg.add(nr);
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
