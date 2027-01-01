/* FernsehFranzi 9.2 - gemeinsames Werkzeug der vier großen Franzi-Spiele: Spielstand auf dem Gerät, Meilensteine, Feier-Karte, Franzi als Bild. */
import { el, franzi, franziEbenen, protokoll, stufe } from "../gemeinsam.js";
import { knopf, seitenFokus } from "../bausteine.js";
import { ton, konfetti, gehalten } from "./kern.js";
import { dingBild } from "./dinge.js";
import { motiveFrei } from "./spielgrafik.js";

if (typeof document !== "undefined" && document.head && !document.querySelector('link[href="/css/abenteuer.css"]')) {
  document.head.append(el("link", { rel: "stylesheet", href: "/css/abenteuer.css" }));
}

/** Spielstand: {d (der Stand), geschafft, sichern(), melden(ids) -> neue Meilensteine, ende()} */
export async function spielstand(api, spiel, anfang) {
  let antwort = { stand: {}, geschafft: [] };
  try { antwort = await api.hole("/api/abenteuer?spiel=" + spiel); } catch (e) { protokoll("abenteuer")(e); }
  const geschafft = new Set(antwort.geschafft);
  let uhr = 0;
  const s = {
    d: { ...anfang, ...antwort.stand },
    raus() { clearTimeout(uhr); uhr = 0; return api.sende("/api/abenteuer/stand", { spiel, stand: s.d }).catch(protokoll("abenteuer/stand")); },
    sichern() { uhr ||= setTimeout(s.raus, 900); },
    ende() { if (uhr) s.raus(); },
    async melden(...ids) {
      const offen = ids.filter((i) => i && !geschafft.has(i));
      if (!offen.length) return [];
      try { const a = await api.sende("/api/abenteuer/geschafft", { spiel, was: offen }); offen.forEach((i) => geschafft.add(i)); return a.neu || []; }
      catch (e) { protokoll("abenteuer/geschafft")(e); return []; }
    },
  };
  return s;
}

/** Karte über dem Spiel. knoepfe: [[Text, Aktion, Klasse] …]; neu: Meilensteine vom Server. Rückgabe {taste, zu} */
export function feier(wurzel, { titel, text = "", sterne = null, neu = [], knoepfe, gesicht = "jubel", bild = null, jubel = true }) {
  const reihe = el("div", { class: "ab-knoepfe" });
  const karte = el("div", { class: "ab-schleier" }, el("div", { class: "ab-karte" },
    el("div", { class: "ab-karte-bild" }, bild || franzi(gesicht)),
    el("div", { class: "ab-karte-text" },
      sterne === null ? null : el("div", { class: "ab-sterne", "aria-label": `${sterne} von 3 Sternen` }, ...[1, 2, 3].map((n) => el("span", { class: n <= sterne ? "da" : "", text: "⭐" }))),
      el("h2", { text: titel }), text ? el("p", { text }) : null,
      ...neu.map((m) => el("div", { class: "ab-gewinn" }, m.ding ? el("span", { class: "ab-ding" }, dingBild(m.ding.id)) : el("span", { class: "ab-ding", text: "🏅" }),
        el("div", {}, el("b", { text: m.text }), el("span", { text: [m.diamanten ? `${m.diamanten} 💎` : "", m.ding ? `${m.ding.name} für Franzis Zimmer` : ""].filter(Boolean).join(" · ") })))),
      reihe)));
  knoepfe.forEach(([t, tun, sym], i) => { const k = knopf(t, tun, sym || ""); if (!i) k.dataset.start = "1"; reihe.append(k); });
  wurzel.append(karte);
  const fokus = seitenFokus(karte, { ton });
  fokus.waehle(reihe.firstElementChild);
  if (jubel) { ton("sieg"); if (stufe() !== "aus") konfetti(karte); }
  return { taste: (t) => fokus.taste(t), zu() { karte.remove(); } };
}

/** 9.3: Leinwände einer Ansicht. Ohne das Freigeben bleiben sie im Grafikspeicher liegen, bis er voll ist - dann fehlen am Fernseher Bilder.
 *  neu(b, h) = frische Leinwand, merk(c) = eine vorhandene mitzählen, frei(knoten) = alle sofort weg (dazu alle Leinwände in einem Knoten) */
export function flaechen() {
  const da = new Set();
  const merk = (c) => { da.add(c); return c; };
  return {
    merk, neu(b, h = b) { const c = document.createElement("canvas"); c.width = b; c.height = h; return merk(c); },
    frei(knoten = null) { for (const c of [...da, ...(knoten?.querySelectorAll("canvas") || [])]) c.width = c.height = 0; da.clear(); },
    schluss(knoten = null) { this.frei(knoten); motiveFrei(); },
  };
}

const geladen = (src) => new Promise((ok) => { const b = new Image(); b.onload = () => ok(b); b.onerror = () => ok(null); b.src = src; });
export const bildLaden = geladen;

/** Franzi (Körper, Arme, Gesicht) als Leinwand px × px - einmal gezeichnet, danach nur noch kopiert. ganz: breiter, damit auch erhobene Hände ganz darauf sind */
export async function franziBild(stimmung, px, ganz = false) {
  const c = document.createElement("canvas"); c.height = px; c.width = ganz ? Math.round(px * 512 / 390) : px;
  const g = c.getContext("2d"), f = px / 390;
  g.imageSmoothingQuality = "high";
  for (const { src, umdrehen } of franziEbenen(stimmung)) {
    const b = await geladen(src);
    if (!b) continue;
    g.save(); g.scale(f, f); g.translate(ganz ? 0 : -61, -96);
    if (umdrehen) { g.translate(0, 662); g.scale(1, -1); }
    g.drawImage(b, 0, 0, 512, 512); g.restore();
  }
  return c;
}
/** Gleichmäßiger Zufall aus einer Zahl (gleiches Bild bei jedem Öffnen) */
export function zufall(saat) { let s = saat * 9301 + 49297; return () => { s = (s * 9301 + 49297) % 233280; return s / 233280; }; }

/** Malfläche für Stift, Maus, Joypad und Fernbedienung (Maße b × h). ruf: beginne(x, y, druck, e) -> false = nichts, weiter(x, y, druck), ende(), zeiger(x, y),
 *  raus() bei STOP. Rückgabe {taste, x, y, aktiv(an)}; Pfeile bewegen die Spitze, OK drückt den Stift auf und hebt ihn wieder ab. */
export function malflaeche(feld, b, h, haft, ruf) {
  const s = { x: b / 2, y: h / 2, an: false, unten: false };
  let id = null, tempo = 0, zuletzt = 0;
  const innen = (x, y) => [Math.max(0, Math.min(b, x)), Math.max(0, Math.min(h, y))];
  const wach = () => { const ff = window.FernsehFranzi?.zustand; if (ff) ff.letzteTaste = Date.now(); };
  const ort = (e) => { const r = feld.getBoundingClientRect(); return innen((e.clientX - r.left) * b / r.width, (e.clientY - r.top) * h / r.height); };
  const druck = (e) => (e.pointerType === "pen" ? 0.35 + 1.15 * Math.pow(Math.max(0, Math.min(1, e.pressure || 0)), 0.8) : 1);
  const heben = () => { if (s.unten) { s.unten = false; ruf.ende?.(); } };
  haft.an(feld, "contextmenu", (e) => { e.preventDefault(); e.stopPropagation(); });
  haft.an(feld, "pointerdown", (e) => {
    if (id !== null || !(e.button === 0 || (e.pointerType === "pen" && e.pressure > 0))) return;
    e.preventDefault(); wach(); heben(); [s.x, s.y] = ort(e); feld.classList.add("mit-zeiger");
    if (ruf.beginne(s.x, s.y, druck(e), e) !== false) { id = e.pointerId; try { feld.setPointerCapture(id); } catch (_) { /* nur echte Zeiger */ } }
  });
  haft.an(feld, "pointermove", (e) => {
    wach();
    if (id === e.pointerId) for (const t of (e.getCoalescedEvents?.() || []).concat(e)) ruf.weiter?.(...ort(t), druck(t));
    [s.x, s.y] = ort(e); ruf.zeiger?.(s.x, s.y);
  });
  for (const art of ["pointerup", "pointercancel"]) haft.an(feld, art, (e) => { if (id === e.pointerId) { id = null; ruf.ende?.(); } });
  const schieben = (dx, dy) => { [s.x, s.y] = innen(s.x + dx, s.y + dy); if (s.unten) ruf.weiter?.(s.x, s.y, 1); ruf.zeiger?.(s.x, s.y); };
  haft.takt(1000 / 60, () => {
    if (!s.an) return;
    const dx = (gehalten("ArrowRight") ? 1 : 0) - (gehalten("ArrowLeft") ? 1 : 0), dy = (gehalten("ArrowDown") ? 1 : 0) - (gehalten("ArrowUp") ? 1 : 0);
    if (!dx && !dy) { tempo = 0; return; }
    if (performance.now() - zuletzt < 140) return;
    tempo = Math.min(b / 110, tempo + b / 3200); schieben(dx * tempo, dy * tempo);
  }, () => {});
  return Object.assign(s, {
    aktiv(an) { s.an = an; heben(); feld.classList.toggle("malt", an); if (an) feld.classList.remove("mit-zeiger"); ruf.zeiger?.(s.x, s.y); },
    taste(t) {
      const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[t];
      if (d) { if (tempo < 1) { schieben(d[0] * b / 90, d[1] * b / 90); zuletzt = performance.now(); } feld.classList.remove("mit-zeiger"); return true; }
      if (t === "Enter" || t === " ") { if (s.unten) heben(); else if (ruf.beginne(s.x, s.y, 1, null) !== false) s.unten = true; return true; }
      if (t === "Escape" || t === "Backspace") { heben(); s.aktiv(false); ruf.raus?.(); return true; }
      return true;
    },
  });
}
