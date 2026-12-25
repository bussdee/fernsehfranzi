/* FernsehFranzi 9.0 - Maus und Touchpad auf den eigenen Seiten.
 *
 * Bedient wird der Fernseher mit Pfeilen, OK und STOP; der Zeiger ist nur ein zweiter Weg zu denselben Tasten. Darum schickt
 * diese Datei nichts als Tasten (wie die Sprachsteuerung) und kennt keine einzige Seite von innen:
 *  - „STOP“ in jeder Hilfezeile ist anklickbar, dazu die rechte Maustaste, die Zurück-Taste der Maus und ein Knopf am linken Rand,
 *    der nur zu sehen ist, solange der Zeiger benutzt wird: So endet kein Weg in einer Sackgasse.
 *  - Ein Klick auf eine Zeile oder Kachel ohne eigenen Klick läuft mit Pfeilen dorthin und drückt OK.
 * Retro und fremde Programme haben eigene Fenster und merken davon nichts. Im Leerlauf läuft hier nichts. */
import { el } from "./gemeinsam.js";

/* Auswahl-Elemente aus 8.x, die nur Pfeile kennen. Alles andere (Knöpfe, Bausteine) hat einen eigenen Klick. */
const NUR_PFEILE = [".seite-eintrag", ".gestalten-zeile", ".kal-tag", ".kal-form-zeile", ".ml-kachel", ".yt-kategorie", ".yt-video", ".ga-beet",
  ".hs-eintrag", ".puzzle-bild", ".wecker-zeile", ".wecker-feld", ".mt-schritt", ".ka-eintrag", ".fa-kachel", ".br-kachel", ".sp-karte", ".fg-knopf",
  ".nm-kachel", ".kt-tausch", ".kt-bitte", ".such-reihe span", ".gutschein-tasten .knopf"];
const REITER = ".seite-reiter-knopf";
const GEWAEHLT = ":is(.gewaehlt, .fokus)";
const wurzel = document.getElementById("overlay-wurzel");
const ff = () => window.FernsehFranzi?.zustand;
const taste = (key) => document.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
const kurz = () => new Promise((ok) => setTimeout(ok, 30));
const zuSehen = (k) => k.getClientRects().length > 0;
const mitte = (k) => { const r = k.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2, b: r.width, h: r.height }; };

/* ---------------------------------------------------------------- Zurück-Knopf und Zeiger-Betrieb */
const zurueck = el("button", { id: "zeiger-zurueck", type: "button", tabindex: "-1", hidden: true, "aria-label": "Zurück", title: "Zurück", text: "‹" });
document.body.append(zurueck);
zurueck.addEventListener("click", (e) => { e.stopPropagation(); taste("Escape"); setTimeout(zeigeKnopf, 60); });
function zeigeKnopf() {
  const z = ff();
  zurueck.hidden = !document.documentElement.classList.contains("zeiger") || !z || Boolean(z.gesperrt || z.schoner || z.nachtSchwarz || z.wartung) || !(z.overlay || z.ordner);
}
let weg = null;                                                    /* erste Bewegung: ab 12 px gilt der Zeiger als benutzt (kein Zucken) */
document.addEventListener("mousemove", (e) => {
  weg ??= { x: e.clientX, y: e.clientY };
  if (Math.abs(e.clientX - weg.x) + Math.abs(e.clientY - weg.y) < 12) return;
  if (!document.documentElement.classList.contains("zeiger")) document.documentElement.classList.add("zeiger");
  zeigeKnopf();
}, { passive: true });
document.addEventListener("keydown", (e) => {                     /* echte Taste: Fernbedienung ist dran, der Knopf verschwindet */
  if (!e.isTrusted) return;
  weg = null; document.documentElement.classList.remove("zeiger"); zurueck.hidden = true;
}, true);

/* ---------------------------------------------------------------- rechte Maustaste und Zurück-Taste der Maus */
const schreibt = (k) => Boolean(k?.closest?.("input, textarea, select, [contenteditable]"));
document.addEventListener("contextmenu", (e) => {
  if (schreibt(e.target)) return;
  e.preventDefault();
  /* die Menü-Taste der Tastatur meldet sich auch hier - nur die Maus geht zurück (Knopf 2) */
  if (e.button === 2) taste("Escape");
});
document.addEventListener("mousedown", (e) => { if (e.button === 3) e.preventDefault(); });
document.addEventListener("mouseup", (e) => { if (e.button === 3) { e.preventDefault(); taste("Escape"); } });

/* ---------------------------------------------------------------- Klick auf „STOP“ in einer Hilfezeile */
function aufStop(zeile, x, y) {
  const lauf = document.createTreeWalker(zeile, NodeFilter.SHOW_TEXT);
  for (let n = lauf.nextNode(); n; n = lauf.nextNode()) {
    const i = n.data.indexOf("STOP");
    if (i < 0) continue;
    const g = document.createRange();
    g.setStart(n, i); g.setEnd(n, n.data.length);
    if (n.parentNode !== zeile) g.setEndAfter(n.parentNode.nextSibling || n.parentNode);      /* <b>STOP</b> zurück */
    const r = g.getBoundingClientRect(), rand = r.height * .8;
    if (x >= r.left - rand * 2 && x <= r.right + rand && y >= r.top - rand && y <= r.bottom + rand) return true;
  }
  return false;
}

/* ---------------------------------------------------------------- mit Pfeilen zum angeklickten Element */
let unterwegs = false;
async function geheZu(ziel, art) {
  const gleiche = () => [...wurzel.querySelectorAll(art)].filter(zuSehen);
  const text = ziel.textContent, nr = gleiche().indexOf(ziel);
  const finde = () => {                                            /* die Seite zeichnet sich nach jeder Taste neu */
    const l = gleiche(), passend = l.filter((k) => k.textContent === text);
    return passend.length === 1 ? passend[0] : l[nr];
  };
  let vorher = "", fest = 0;
  for (let i = 0; i < 60; i++) {
    const z = finde(), hier = [...wurzel.querySelectorAll(GEWAEHLT)].filter(zuSehen).pop();
    if (!z || !hier) return false;
    if (z === hier || z.contains(hier) || hier.contains(z)) return true;
    const a = mitte(hier), b = mitte(z), dx = b.x - a.x, dy = b.y - a.y, stand = Math.round(a.x) + "," + Math.round(a.y);
    fest = stand === vorher ? fest + 1 : 0;
    if (fest > 3) return false;
    vorher = stand;
    const senkrecht = Math.abs(dy) > Math.min(a.h, b.h) * .5;
    taste(senkrecht !== (fest % 2 === 1 && Math.abs(dx) > b.b * .5) ? (dy > 0 ? "ArrowDown" : "ArrowUp") : dx > 0 ? "ArrowRight" : "ArrowLeft");
    await kurz();
  }
  return false;
}
async function zumReiter(ziel) {
  const alle = [...ziel.parentNode.querySelectorAll(REITER)], soll = alle.indexOf(ziel), text = ziel.textContent;
  for (let i = 0; i < alle.length + 1; i++) {
    const jetzt = [...wurzel.querySelectorAll(REITER)].filter(zuSehen), hier = jetzt.findIndex((k) => k.classList.contains("an"));
    const hin = jetzt.findIndex((k) => k.textContent === text);
    if (hier < 0 || hier === (hin < 0 ? soll : hin)) return;
    taste((hin < 0 ? soll : hin) > hier ? "ArrowRight" : "ArrowLeft");
    await kurz();
  }
}

document.addEventListener("click", async (e) => {
  if (e.button !== 0 || !e.isTrusted || !ff() || ff().gesperrt || schreibt(e.target)) return;
  const hilfe = e.target.closest(".hilfe, .b-hilfe, footer");
  if (hilfe && aufStop(hilfe, e.clientX, e.clientY)) { taste("Escape"); return; }
  const k = e.target;
  if (unterwegs || !wurzel?.contains(k) || k.closest(".b-wurzel")) return;
  unterwegs = true;
  try {
    const reiter = k.closest(REITER);
    if (reiter) { await zumReiter(reiter); return; }
    const art = NUR_PFEILE.find((a) => k.closest(a));
    if (!art) return;
    const ziel = k.closest(art), dreht = /[◀▶]/.test(ziel.textContent) && /◀/.test(ziel.textContent);
    if (await geheZu(ziel, art)) taste(dreht ? "ArrowRight" : "Enter");      /* „◀ Hügel ▶“: Klick schaltet weiter */
  } finally { unterwegs = false; }
});
