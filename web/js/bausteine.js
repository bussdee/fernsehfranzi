/* FernsehFranzi 9 - Bausteine der Oberfläche: Zeichen, Kacheln, Karten, Knöpfe und der Weg des Fokus.
 * Aussehen in css/bausteine.css. Eine Oberfläche (Klar, Studio, Kino …) setzt dort nur Werte, sie baut nichts Eigenes.
 * Alles Anwählbare trägt data-f; __ok am Knoten sagt, was OK tut. */
import { el, bild } from "./gemeinsam.js";

/* ------------------------------------------------ Zeichen: selbst gezeichnet, eine Strichstärke */
const strich = (d) => `<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const ZEICHEN = {
  filme: strich('<rect x="5" y="9" width="38" height="30" rx="4"/><path d="M20 17.5v13l11-6.5z" fill="currentColor"/>'),
  musik: strich('<path d="M11 6v36M24 6v36M37 6v36"/><g fill="var(--flaeche)"><rect x="6" y="25" width="10" height="8" rx="2"/><rect x="19" y="12" width="10" height="8" rx="2"/><rect x="32" y="29" width="10" height="8" rx="2"/></g>'),
  kreativ: strich('<path d="M24 5C12.5 5 4 13 4 24s8.500 19 19 19c3.500 0 4.500-2.500 3.500-5-1.500-3.500.5-6.500 4.500-6.500h5.500c4.500 0 7.500-3 7.500-8C44 12.500 35 5 24 5z"/><g fill="currentColor" stroke-width="2.400"><circle cx="14" cy="21" r="2"/><circle cx="21" cy="13.500" r="2"/><circle cx="31" cy="15" r="2"/><circle cx="14.500" cy="30" r="2"/></g>'),
  spiele: strich('<path d="M15 13h18a10 10 0 0 1 10 9l1 9a5.5 5.5 0 0 1-10 3.5L31 30H17l-3 4.5A5.5 5.5 0 0 1 4 31l1-9a10 10 0 0 1 10-9z"/><path d="M16 18.5v7M12.5 22h7"/><circle cx="32" cy="22" r="1.6" fill="currentColor"/>'),
  lernen: strich('<path d="M24 13c-5-4-11-5-19-5v28c8 0 14 1 19 5 5-4 11-5 19-5V8c-8 0-14 1-19 5zM24 13v28"/>'),
  tag: strich('<path d="M4 36h40M11 36a13 13 0 0 1 26 0M24 8v7M8.5 15.5l4.5 4.5M39.5 15.5L35 20M16 42.5h16"/>'),
  familie: strich('<path d="M6 8h23a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3H16l-7 6v-6H6a3 3 0 0 1-3-3V11a3 3 0 0 1 3-3z"/><path d="M38 17h4a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3h-2v6l-7-6H22"/>'),
  ruhe: strich('<path d="M9 8a4 4 0 0 1 4-4h26v32H13a4 4 0 0 0-4 4zM9 40a4 4 0 0 0 4 4h26v-8"/><path d="M29.500 22.500A8 8 0 1 1 21 12a6.500 6.500 0 0 0 8.500 10.500z" stroke-width="2.800"/>'),        /* 9.1: Buch mit Mond */
  welt: strich('<rect x="7" y="15" width="34" height="26" rx="6"/><path d="M18 15L13 6M30 15l5-9"/><circle cx="18.5" cy="25.5" r="1.9" fill="currentColor"/><circle cx="29.5" cy="25.5" r="1.9" fill="currentColor"/><path d="M18 32.5c3.5 3 8.5 3 12 0"/>'),
  netzwerk: strich('<circle cx="24" cy="24" r="9"/><ellipse cx="24" cy="24" rx="20" ry="7.5" transform="rotate(-24 24 24)"/><circle cx="41" cy="13.5" r="3"/>'),
  internet: strich('<circle cx="24" cy="24" r="18"/><path d="M6 24h36M24 6c6 5 8 11 8 18s-2 13-8 18c-6-5-8-11-8-18s2-13 8-18z"/>'),
  post: strich('<rect x="4" y="10" width="40" height="28" rx="4"/><path d="M5 13l19 14 19-14"/>'),
  profil: strich('<circle cx="24" cy="16" r="9"/><path d="M7 42c1-9 8-14 17-14s16 5 17 14"/>'),
  /* v9 P18: Postfach und Benachrichtigungen */
  glocke: strich('<path d="M24 5v3M10 35c3-3 3.5-7 3.5-13a10.5 10.5 0 0 1 21 0c0 6 .5 10 3.5 13z"/><path d="M19.5 40.5a4.8 4.8 0 0 0 9 0"/>'),
  alle: strich('<path d="M5 27l6-17h26l6 17v10a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3z"/><path d="M5 27h11c0 4 3 7 8 7s8-3 8-7h11"/>'),
  telegram: strich('<path d="M43 7L4 22l12 5 5 14 7-9 10 7z"/><path d="M43 7L16 27"/>'),
  heute: strich('<rect x="8" y="8" width="32" height="34" rx="4"/><path d="M17 5h14v6H17zM15 22l3 3 5-6M15 33l3 3 5-6M28 23h6M28 34h6"/>'),
  umfrage: strich('<path d="M6 41h36"/><rect x="9" y="24" width="7" height="12" rx="1.5"/><rect x="20.5" y="9" width="7" height="27" rx="1.5"/><rect x="32" y="17" width="7" height="19" rx="1.5"/>'),
  gesendet: strich('<path d="M24 40V9M11 21L24 8l13 13"/>'),
  entwurf: strich('<path d="M8 40l2.5-10L32 8.5a4 4 0 0 1 6 0l1.5 1.5a4 4 0 0 1 0 6L18 37.5z"/><path d="M28 13l7 7"/>'),
  wartet: strich('<circle cx="24" cy="24" r="18"/><path d="M24 13v12l8 5"/>'),
  auge: strich('<path d="M4 24c5-9 12-14 20-14s15 5 20 14c-5 9-12 14-20 14S9 33 4 24z"/><circle cx="24" cy="24" r="5.5"/>'),
  suche: strich('<circle cx="21" cy="21" r="14"/><path d="M31.5 31.5L43 43"/>'),
  haken: strich('<path d="M7 25l11 11 23-24"/>'),
  bild: strich('<rect x="5" y="8" width="38" height="32" rx="4"/><circle cx="16" cy="19" r="3.5"/><path d="M7 36l11-10 7 6 9-10 8 8"/>'),
  mikro: strich('<rect x="17" y="5" width="14" height="24" rx="7"/><path d="M9 23a15 15 0 0 0 30 0M24 38v6"/>'),
  laut: strich('<path d="M6 18h8l11-9v30l-11-9H6zM32 17a10 10 0 0 1 0 14M37 11a18 18 0 0 1 0 26"/>'),
  wecker: strich('<circle cx="24" cy="27" r="15"/><path d="M24 18v9l6 4M5 14l8-7M43 14l-8-7"/>'),
  system: strich('<rect x="5" y="8" width="38" height="26" rx="4"/><path d="M16 42h16M24 15v7M24 27.5v.2"/>'),
  belohnung: strich('<path d="M24 5l5.8 11.8 13 1.9-9.4 9.2 2.2 13L24 34.8l-11.6 6.1 2.2-13-9.4-9.2 13-1.9z"/>'),
  /* 9.2: Tasten des Musik-Players */
  play: strich('<path d="M15 9v30l24-15z" fill="currentColor"/>'),
  pause: strich('<path d="M17 11v26M31 11v26" stroke-width="7"/>'),
  davor: strich('<path d="M38 11v26L18 24z" fill="currentColor"/><path d="M11 11v26" stroke-width="5"/>'),
  danach: strich('<path d="M10 11v26l20-13z" fill="currentColor"/><path d="M37 11v26" stroke-width="5"/>'),
  mischen: strich('<path d="M5 14h7c9 0 13 20 22 20h8M5 34h7c4 0 7-4 9.500-8.500M26.500 18.500C29 15.500 31 14 34 14h8M37 8l6 6-6 6M37 28l6 6-6 6"/>'),
  nochmal: strich('<path d="M8 23v-3a8 8 0 0 1 8-8h24M34 6l6 6-6 6M40 25v3a8 8 0 0 1-8 8H8M14 42l-6-6 6-6"/>'),
  nochmal1: strich('<path d="M8 23v-3a8 8 0 0 1 8-8h24M34 6l6 6-6 6M40 25v3a8 8 0 0 1-8 8H8M14 42l-6-6 6-6M21.500 21.500l3-2v10"/>'),
  sternvoll: strich('<path fill="currentColor" d="M24 5l5.8 11.8 13 1.9-9.4 9.2 2.2 13L24 34.8l-11.6 6.1 2.200-13-9.400-9.200 13-1.900z"/>'),
  listeplus: strich('<path d="M6 12h26M6 23h26M6 34h14M34 28v14M27 35h14"/>'),
  zurueck: strich('<path d="M17 8L6 19l11 11"/><path d="M7 19h22a12 12 0 0 1 0 24H16"/>'),
  weg: strich('<path d="M8 13h32M19 13V7h10v6M12 13l2 28h20l2-28M20.5 21v12M27.5 21v12"/>'),
};
export function zeichen(name) {
  const h = document.createElement("template");
  h.innerHTML = ZEICHEN[name] || "";                         /* nur die festen Zeichnungen von oben */
  return h.content.firstElementChild;
}

/* ------------------------------------------------ Anwählbares */
export function waehlbar(knoten, ok, { name = "", info = "" } = {}) {
  knoten.dataset.f = "";
  if (ok) { knoten.__ok = ok; knoten.addEventListener("click", () => ok(knoten)); }
  if (name) knoten.dataset.name = name;
  if (info) knoten.dataset.info = info;
  return knoten;
}
export const sichtbar = (k) => k.getClientRects().length > 0;
const mitte = (r) => [(r.left + r.right) / 2, (r.top + r.bottom) / 2];

/** Nächster Knoten in Pfeilrichtung, gemessen am Bild. frei = Szene ohne Zeilen: schräg ist erlaubt. */
export function nachbar(von, liste, taste, frei = false) {
  const a = von.getBoundingClientRect(), [ax, ay] = mitte(a);
  const waag = taste === "ArrowLeft" || taste === "ArrowRight", vor = taste === "ArrowRight" || taste === "ArrowDown" ? 1 : -1;
  let best = null, wert = Infinity;
  for (const k of liste) {
    if (k === von || !sichtbar(k)) continue;
    const b = k.getBoundingClientRect(), [bx, by] = mitte(b), weg = (waag ? bx - ax : by - ay) * vor;
    /* 9.2.1: Gewählte Karten sind angehoben oder größer. Ihre Nachbarn liegen deshalb ein paar Pixel tiefer, aber nicht in der nächsten Reihe. */
    if (weg <= (waag ? 2 : Math.max(2, Math.min(a.height, b.height) * 0.2))) continue;
    const luecke = waag ? Math.max(0, b.top - a.bottom, a.top - b.bottom) : Math.max(0, b.left - a.right, a.left - b.right);
    if (waag && !frei && luecke > 0) continue;
    const kante = Math.max(0, waag ? (vor > 0 ? b.left - a.right : a.left - b.right) : (vor > 0 ? b.top - a.bottom : a.top - b.bottom));
    const quer = waag ? Math.abs(by - ay) : Math.abs(bx - ax);
    const w = frei ? weg + quer * 1.6 : kante * 3 + luecke * 2 + quer * 0.5;
    if (w < wert) { wert = w; best = k; }
  }
  return best;
}
/** Knoten aus liste, dessen Mitte waagerecht am nächsten liegt */
export function untereinander(von, liste) {
  const [x] = mitte(von.getBoundingClientRect());
  let best = 0, wert = Infinity;
  liste.forEach((k, i) => { const w = Math.abs(mitte(k.getBoundingClientRect())[0] - x); if (w < wert - 1) { wert = w; best = i; } });
  return best;
}
/** Am Rand: ein kleiner Stoß statt Stille */
export function stoss(k, dx, dy) {
  k.animate?.([{ transform: "none" }, { transform: `translate(${dx * 0.8}rem, ${dy * 0.8}rem)` }, { transform: "none" }], { duration: 160, easing: "ease-out" });
}

/* ------------------------------------------------ Bausteine */
export const zeile = (symbol, text, rechts = "", klasse = "") => el("div", { class: "b-zeile " + klasse },
  symbol ? bild(symbol) : null, el("span", { text }), rechts ? el("b", { text: rechts }) : null);
export const knopf = (text, ok, klasse = "") => {
  const k = el("button", { class: "b-knopf " + klasse, type: "button", tabindex: "-1", text });
  return waehlbar(k, ok);
};
/** Tastenhilfe: hilfe(["OK", "öffnen"], …) */
export const hilfe = (...paare) => el("div", { class: "b-hilfe" }, ...paare.map(([taste, was]) => el("span", {}, el("b", { text: taste }), " " + was)));

/** Seite über der Startseite mit eigenem Fokus: Rückgabe {taste, waehle}. liste() liefert die anwählbaren Knoten. */
export function seitenFokus(wurzel, { frei = false, ton = () => {} } = {}) {
  let k = null;
  const alle = () => [...wurzel.querySelectorAll("[data-f]")].filter(sichtbar);
  const waehle = (neu) => {
    if (!neu) return;
    k?.classList.remove("gewaehlt");
    k = neu;
    k.classList.add("gewaehlt");
    const rollen = k.closest("[data-rollt]");
    if (rollen) {
      const a = k.getBoundingClientRect(), b = rollen.getBoundingClientRect(), rand = b.height * 0.04;
      if (a.top < b.top + rand) rollen.scrollTop -= b.top + rand - a.top; else if (a.bottom > b.bottom - rand) rollen.scrollTop += a.bottom - b.bottom + rand;
    }
  };
  /* Maus und Handy: der Klick wählt zuerst, damit der Weg zurück stimmt */
  wurzel.addEventListener("click", (e) => { const ziel = e.target.closest("[data-f]"); if (ziel && wurzel.contains(ziel)) waehle(ziel); }, true);
  return {
    waehle, jetzt: () => k,
    taste(t) {
      if (!k?.isConnected) waehle(alle()[0]);
      if (/^Arrow/.test(t)) {
        const nach = k && nachbar(k, alle(), t, frei);
        if (nach) { waehle(nach); ton("bewegen"); }
        else if (k) { stoss(k, t === "ArrowLeft" ? -1 : t === "ArrowRight" ? 1 : 0, t === "ArrowUp" ? -1 : t === "ArrowDown" ? 1 : 0); ton("anschlag"); }
        return true;
      }
      if (t === "Enter" || t === " ") { k?.__ok?.(k); return true; }
      return false;
    },
  };
}
