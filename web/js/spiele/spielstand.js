/* 8.1 (A11): gemeinsamer Spielstand für die sieben großen Spiele (Garten, Keks-Wache, Memory, Vier in einer Reihe,
   Schiebe-Puzzle, 3D-Labyrinth, Franzi hüpft).
   - Rekorde („dein Rekord“) und Freischaltungen liegen je Spiel im localStorage des Fernsehers (`ff-stand-<spiel>`), wie die
     übrigen Spielstände (Garten, Keks-Wache, Burg). Sticker laufen weiter über POST /api/erfolg (familie.ERFOLGE).
   - Rückmeldung: schwebender Text („+1 Paar“), Banner „Neuer Rekord!“ / „Neu freigeschaltet“ - nur transform/opacity (Pi 3),
     die Knoten verschwinden von selbst; keine Daueranimation.
   - Aussehen in /css/spiele-plus.css (einmal eingebunden, start.css bleibt unberührt). */
import { el, protokoll, persoenlich } from "../gemeinsam.js";
import { dingBild } from "./dinge.js";

if (typeof document !== "undefined" && document.head && !document.querySelector('link[href="/css/spiele-plus.css"]')) {
  document.head.append(el("link", { rel: "stylesheet", href: "/css/spiele-plus.css" }));
}

const SCHLUESSEL = (spiel) => "ff-stand-" + spiel;

/** Stand eines Spiels: { rekorde: {name: wert}, frei: [ids], zaehler: {name: zahl}, … } - nie null. */
export function stand(spiel) {
  let s = null;
  try { s = JSON.parse(localStorage.getItem(persoenlich(SCHLUESSEL(spiel))) || "null"); } catch (_) { s = null; }
  if (!s || typeof s !== "object") s = {};
  s.rekorde = s.rekorde && typeof s.rekorde === "object" ? s.rekorde : {};
  s.frei = Array.isArray(s.frei) ? s.frei : [];
  s.zaehler = s.zaehler && typeof s.zaehler === "object" ? s.zaehler : {};
  return s;
}
export function speichern(spiel, s) {
  try { localStorage.setItem(persoenlich(SCHLUESSEL(spiel)), JSON.stringify(s)); } catch (e) { protokoll("spielstand")(e); }
}
/** Stand lesen, ändern (fn), speichern - gibt fn's Rückgabe zurück. */
export function aendern(spiel, fn) {
  const s = stand(spiel);
  const aus = fn(s);
  speichern(spiel, s);
  return aus;
}

/** Rekord merken. kleiner = true: weniger ist besser (Züge, Sekunden). Rückgabe { neu, alt, wert }. */
export function rekord(spiel, name, wert, { kleiner = false } = {}) {
  return aendern(spiel, (s) => {
    const alt = s.rekorde[name];
    const neu = typeof wert === "number" && Number.isFinite(wert) && (alt === undefined || (kleiner ? wert < alt : wert > alt));
    if (neu) s.rekorde[name] = wert;
    return { neu, alt, wert };
  });
}
export const rekordVon = (spiel, name) => stand(spiel).rekorde[name];

export const istFrei = (spiel, id) => stand(spiel).frei.includes(id);
/** Etwas freischalten. true, wenn es vorher noch zu war. */
export function freischalten(spiel, id) {
  return aendern(spiel, (s) => { if (s.frei.includes(id)) return false; s.frei.push(id); return true; });
}
/** Zähler erhöhen (gespielte Runden, Siege …) und den neuen Wert zurückgeben. */
export function zaehle(spiel, name, um = 1) {
  return aendern(spiel, (s) => { s.zaehler[name] = (s.zaehler[name] || 0) + um; return s.zaehler[name]; });
}
export const zaehler = (spiel, name) => stand(spiel).zaehler[name] || 0;

/** Sekunden als 1:05 */
export const zeit = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/** Schwebender Text über einem Knoten (oder in der Mitte von box): „+1“, „Paar!“ … verschwindet nach 1 s. */
export function schweben(box, text, ueber = null, art = "") {
  if (!box?.isConnected) return;
  const k = el("div", { class: "sp-schweben " + art, text });
  if (ueber?.getBoundingClientRect) {
    const r = ueber.getBoundingClientRect();
    k.style.left = `${r.left + r.width / 2}px`; k.style.top = `${r.top + r.height * 0.3}px`;
  } else { k.style.left = "50%"; k.style.top = "42%"; }
  box.append(k);
  setTimeout(() => k.remove(), 1200);
}

/** Banner oben in der Mitte (Neuer Rekord!, Neu freigeschaltet: …) - mehrere stellen sich an. */
let schlange = Promise.resolve();
export function banner(box, text, art = "rekord") {
  schlange = schlange.then(() => new Promise((fertig) => {
    if (!box?.isConnected) { fertig(); return; }
    const k = el("div", { class: "sp-banner " + art, role: "status", text });
    box.append(k);
    setTimeout(() => { k.remove(); fertig(); }, 2600);
  }));
}

/** Sticker-Erfolg melden (Server: familie.ERFOLGE). */
export function erfolg(api, art, wert) {
  if (!api?.sende) return;
  api.sende("/api/erfolg", { art, wert }).then((a) => andenkenKarte(a?.andenken)).catch(protokoll("/api/erfolg"));
}

/** 9.3: gefundene Andenken als Karte unten links - sie fängt keine Tasten ab und geht von selbst wieder weg. */
let andenkenReihe = Promise.resolve();
export function andenkenKarte(neu) {
  for (const m of neu || []) {
    andenkenReihe = andenkenReihe.then(() => new Promise((fertig) => {
      const k = el("div", { class: "sp-andenken", role: "status" }, el("span", { class: "sp-andenken-bild" }, m.ding ? dingBild(m.ding.id) : "🏅"),
        el("div", {}, el("small", { text: m.ding ? "Andenken gefunden!" : "Geschafft!" }), el("b", { text: m.ding ? m.ding.name : m.text }),
          el("span", { text: [m.ding ? "steht jetzt für Franzis Zimmer bereit" : "", m.diamanten ? `+${m.diamanten} 💎` : ""].filter(Boolean).join(" · ") })));
      document.body.append(k);
      setTimeout(() => { k.remove(); fertig(); }, 7000);
    }));
  }
}
