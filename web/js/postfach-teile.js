/* FernsehFranzi 9 (P18) - gemeinsame Teile des Postfachs am Fernseher: Arten, Zeiten, Auswahl-Fenster, Vorlesen. */
import { el, bild } from "./gemeinsam.js";
import { zeichen, waehlbar, seitenFokus } from "./bausteine.js";
import { sage, verstumme } from "./sprache.js";
import { ton } from "./spiele/kern.js";

/** Jede Art hat Zeichen, Farbe (css .pf-art) und Namen - nie nur eines davon. */
export const ARTEN = { mail: ["post", "E-Mail"], telegram: ["telegram", "Telegram"], familie: ["familie", "Familie"], umfrage: ["umfrage", "Umfrage"] };
export const artMarke = (art, gross = "") => el("span", { class: `pf-art pf-art-${art} ${gross}`, "aria-hidden": "true" }, zeichen(ARTEN[art][0]));
export const artName = (art) => el("span", { class: `pf-artname pf-art-${art}`, text: ARTEN[art][1] });
/** Knopf mit Zeichen davor */
export function zKnopf(name, text, ok, klasse = "") {
  return waehlbar(el("button", { class: "b-knopf pf-knopf " + klasse, type: "button", tabindex: "-1" }, name ? zeichen(name) : null, el("span", { text })), ok);
}

const TAGE = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
export function wann(iso, lang = false) {
  if (!iso) return "";
  const d = new Date(iso), heute = new Date(), uhr = iso.slice(11, 16), tag = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate());
  const her = Math.round((tag(heute) - tag(d)) / 864e5);
  const wort = her === 0 ? (lang ? "Heute" : "") : her === 1 ? "Gestern" : her > 1 && her < 7 ? TAGE[d.getDay()] : `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${d.getFullYear() === heute.getFullYear() ? "" : iso.slice(2, 4)}`;
  return wort ? (lang ? `${wort}, ${uhr}` : wort) : uhr;
}
export const dauer = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
const MEDIUM = { foto: "Foto", sprache: "Sprachnachricht", musik: "Musik", video: "Video", sticker: "Sticker" };
export const mediumName = (m) => (MEDIUM[m.art] || "Anhang") + (m.dauer ? ` ${dauer(m.dauer)}` : "");

/** Lange Texte in Stücken vorlesen: Die Stimme nimmt höchstens 240 Zeichen auf einmal. */
let liest = 0;
export async function vorlesen(text) {
  const nr = ++liest, stuecke = [];
  for (const satz of String(text || "").replace(/\s+/g, " ").match(/[^.!?]+[.!?]*\s*/g) || []) {
    for (let rest = satz; rest; ) {
      const schnitt = rest.length <= 220 ? rest.length : rest.lastIndexOf(" ", 220) + 1 || 220, teil = rest.slice(0, schnitt);
      rest = rest.slice(schnitt);
      if (stuecke.length && stuecke.at(-1).length + teil.length <= 220) stuecke[stuecke.length - 1] += teil; else stuecke.push(teil);
    }
  }
  for (const s of stuecke) { if (nr !== liest || !(await sage(s, { hoechstens: 30000 }))) return; }
}
export function leseStopp() { liest++; verstumme(); }

/** Fenster über dem Postfach. inhalt(fenster) füllt es; Rückgabe {taste, schliesse}. */
export function fenster(box, zu, { titel = "", klasse = "", taste = null, ende = null } = {}, ...inhalt) {
  const karte = el("div", { class: "b-dialog b-rein pf-fenster " + klasse, role: "dialog", "aria-label": titel }, titel ? el("h1", { text: titel }) : null, ...inhalt);
  const schleier = el("div", { class: "b-schleier" }, karte);
  box.append(schleier);
  const fokus = seitenFokus(karte, { ton });
  const erster = karte.querySelector("[data-start]") || karte.querySelector("[data-f]");
  if (erster) fokus.waehle(erster);
  const schliesse = () => { if (schleier.isConnected) { schleier.remove(); ende?.(); } };
  return {
    karte, fokus, schliesse,
    taste(t) {
      if (taste?.(t)) return true;
      if (t === "Escape" || t === "Backspace") { ton("bewegen"); zu(); return true; }
      fokus.taste(t);
      return true;
    },
  };
}
/** Liste zum Aussuchen: eintraege = [{text, info, symbol, art, zeichen, ok}] */
export function auswahl(box, zu, titel, eintraege, { klasse = "", hinweis = "" } = {}) {
  return fenster(box, zu, { titel, klasse: "pf-auswahl " + klasse }, hinweis ? el("p", { text: hinweis }) : null,
    el("div", { class: "pf-auswahl-liste", "data-rollt": "" }, ...eintraege.map((e) => waehlbar(el("div", { class: "pf-wahl" },
      e.symbol ? bild(e.symbol) : e.zeichen ? zeichen(e.zeichen) : null, el("span", { class: "pf-wahl-text" }, el("b", { text: e.text }), e.info ? el("small", { text: e.info }) : null),
      e.art ? artName(e.art) : null), () => { ton("ok"); e.ok(); }))));
}
