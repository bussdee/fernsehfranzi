/* FernsehFranzi 9 - Lernort: gezeichnete Bilder (Fach-Zeichen, Uhr, Zahlenstrahl, Mengen, Zahlenmauer). Alles SVG, nichts bewegt sich. */
import { el, bild } from "../gemeinsam.js";

const NS = "http://www.w3.org/2000/svg";
export function s(tag, eig = {}, ...kinder) {
  const k = document.createElementNS(NS, tag);
  for (const [n, w] of Object.entries(eig)) if (w !== null && w !== undefined && w !== false) k.setAttribute(n, w);
  k.append(...kinder.filter((x) => x !== null && x !== undefined));
  return k;
}

/* ------------------------------------------------ Fächer: Farbe und Zeichen */
export const FACH = {
  mathe: { farbe: "#6fa8ff", d: "M8 14h12M14 8v12M29 14h11M9 29l10 10M19 29L9 39M29 31h11M29 37h11" },
  deutsch: { farbe: "#ff9678", d: "M6 34l9-24 9 24M9 26h12M29 20c2-3 11-4 11 3v11M40 26c-6 0-12 1-12 5s8 5 12-1M6 42h36" },
  sachkunde: { farbe: "#68cc86", d: "M24 42V22M24 27C24 15 15 9 6 9c0 11 7 18 18 18zM24 22c0-8 7-14 18-14 0 10-7 16-18 16M12 42h24" },
  englisch: { farbe: "#bb98f7", d: "M6 10h36v24H22l-9 8v-8H6zM14 19h20M14 26h13" },
  wissen: { farbe: "#f5c04a", d: "M24 5a14 14 0 0 0-8 25c2 2 2 4 2 6h12c0-2 0-4 2-6a14 14 0 0 0-8-25zM19 42h10M24 14v8M24 27v.5" },
  tippen: { farbe: "#5cc9d6", d: "M5 12h38v24H5zM12 19h.5M20 19h.5M28 19h.5M36 19h.5M12 25h.5M20 25h.5M28 25h.5M36 25h.5M16 31h16" },
};
/** Häkchen und Kreuz als Linie: Die Emoji-Schrift am Fernseher hätte dafür nur dunkle Bildchen. */
const STRICH = { haken: "M5 13l5 5L19 7", kreuz: "M6 6l12 12M18 6L6 18" };
export const strich = (art, eig = {}) => s("path", { d: STRICH[art], fill: "none", stroke: "currentColor", "stroke-width": 3.6, "stroke-linecap": "round", "stroke-linejoin": "round", ...eig });
export const haken = () => s("svg", { viewBox: "0 0 24 24", class: "lb-haken", "aria-hidden": "true" }, strich("haken"));
export function fachZeichen(fach, klasse = "") {
  const f = FACH[fach] || FACH.wissen;
  return el("span", { class: "lo-fach " + klasse, style: `--fach: ${f.farbe}`, "aria-hidden": "true" },
    s("svg", { viewBox: "0 0 48 48", fill: "none", stroke: "currentColor", "stroke-width": 3.6, "stroke-linecap": "round", "stroke-linejoin": "round" }, s("path", { d: f.d })));
}

/* ------------------------------------------------ Uhr: h und m, wahl = "h" | "m" hebt einen Zeiger hervor */
export function uhr(h, m, wahl = "") {
  const g = s("svg", { viewBox: "-100 -100 200 200", class: "lb-uhr", role: "img", "aria-label": "Eine Uhr mit Zeigern" },
    s("circle", { r: 96, class: "rand" }), s("circle", { r: 88, class: "blatt" }));
  for (let i = 0; i < 60; i++) g.append(s("line", { x1: 0, y1: -86, x2: 0, y2: i % 5 ? -81 : -76, transform: `rotate(${i * 6})`, class: i % 5 ? "strich fein" : "strich" }));
  for (let i = 1; i <= 12; i++) {
    const w = i * Math.PI / 6;
    g.append(s("text", { x: Math.sin(w) * 62, y: -Math.cos(w) * 62, class: "zahl" }, String(i)));
  }
  g.append(s("line", { x1: 0, y1: 9, x2: 0, y2: -42, transform: `rotate(${(h % 12) * 30 + m / 2})`, class: "stunde" + (wahl === "h" ? " wahl" : "") }),
    s("line", { x1: 0, y1: 12, x2: 0, y2: -72, transform: `rotate(${m * 6})`, class: "minute" + (wahl === "m" ? " wahl" : "") }), s("circle", { r: 6, class: "nabe" }));
  return g;
}

/* ------------------------------------------------ Zahlenstrahl */
export const zahl = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
export function strahl(a, wert, richtig = null) {
  const n = Math.round((a.bis - a.von) / a.schritt), x = (w) => 60 + (w - a.von) / (a.bis - a.von) * 1380;
  const g = s("svg", { viewBox: "0 0 1500 250", class: "lb-strahl", role: "img", "aria-label": `Zahlenstrahl von ${zahl(a.von)} bis ${zahl(a.bis)}` },
    s("line", { x1: 30, y1: 150, x2: 1470, y2: 150, class: "linie" }), s("path", { d: "M1462 136l24 14-24 14z", class: "spitze" }));
  const gross = n % 10 === 0 && n > 10 ? 5 : n % 5 === 0 && n > 10 ? 5 : n <= 10 ? 1 : 2;
  for (let i = 0; i <= n; i++) {
    const w = a.von + i * a.schritt, haupt = i % gross === 0;
    g.append(s("line", { x1: x(w), y1: haupt ? 122 : 134, x2: x(w), y2: haupt ? 178 : 166, class: haupt ? "linie" : "linie fein" }));
    if (i === 0 || i === n || (n > 10 && i === n / 2)) g.append(s("text", { x: x(w), y: 228, class: "zahl" }, zahl(w)));
  }
  const zeiger = (w, klasse, text) => s("g", { class: klasse, transform: `translate(${x(w)} 0)` }, s("path", { d: "M0 116L-26 76V20h52v56z" }), text === "?" ? s("text", { x: 0, y: 48, class: "marke" }, text) : strich(text, { stroke: "#fff", transform: "translate(-20 27) scale(1.7)" }));
  if (richtig !== null) g.append(zeiger(richtig, "zeiger gut", "haken"));
  if (richtig === null || wert !== richtig) g.append(zeiger(wert, "zeiger" + (richtig !== null ? " falsch" : ""), richtig === null ? "?" : "kreuz"));
  return g;
}

/* ------------------------------------------------ Bild einer Aufgabe: zaehlen:🍎:13 · uhr:7:30 · mauer:?/|/5|1|5 · sonst Emoji */
export function aufgabenBild(text) {
  const [art, ...rest] = String(text).split(":");
  if (art === "uhr") return uhr(Number(rest[0]), Number(rest[1]));
  if (art === "zaehlen") {
    const n = Number(rest[1]), box = el("div", { class: "lb-menge", role: "img", "aria-label": "Zähle die Dinge" });
    for (let i = 0; i < n; i += 5) box.append(el("div", {}, ...Array.from({ length: Math.min(5, n - i) }, () => el("span", { text: rest[0] }))));
    return box;
  }
  if (art === "mauer") return el("div", { class: "lb-mauer" }, ...rest.join(":").split("/").map((r) => el("div", {}, ...r.split("|").map((x) => el("span", { class: x === "?" ? "frage" : "", text: x })))));
  const einzeln = [...String(text)].filter((z) => z !== "\uFE0F").length === 1;
  return einzeln ? bild(text, "lb-bild") : el("div", { class: "lb-reihe", text });
}
