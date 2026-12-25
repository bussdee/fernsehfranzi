/* FernsehFranzi 8.1 - Karten und Franzis Sprechblase für die Musik-Seiten (Bass-Abenteuer, Mein Musikstudio).
 * Vorher in bass-abenteuer.js (8.0.181); dort weiter exportiert. */
import { el, franzi } from "../gemeinsam.js";
import { menue } from "./kern.js";

export function sagtZeile(gesicht, text) {
  return el("div", { class: "ba-sagt" }, franzi(gesicht, "ba-franzi"), el("div", { class: "ba-blase", text }));
}

/** 8.0.181: Menü aus Karten - Symbol, Titel, Untertitel, Fortschrittsbalken; Tasten wie menue() (kern.js).
    eintrag: {symbol, titel, unter, anteil (0..1 oder null), zustand: "fertig" | "zu" | "jetzt" | "", gross, aktion}
    Rückgabe: der Modus von menue(), dazu setze(i, {unter, anteil}). */
/* 8.0.309: Wörter mit Bindestrich („Bass-Bühne“) nie am Bindestrich umbrechen - der Text bleibt gleich (Suche, Tests) */
const ganzeWoerter = (text) => String(text ?? "").split(/(\S*\S-\S\S*)/).filter(Boolean)
  .map((t) => (/\S-\S/.test(t) ? el("span", { class: "ba-k-ganz", text: t }) : t));

export function kartenMenue(box, eintraege, gewaehlt = 0) {
  const m = menue(box, eintraege.map((e) => ({ text: e.titel, aktion: e.aktion })), gewaehlt);
  m.knoepfe[0]?.parentElement.classList.add("ba-karten");
  const teile = m.knoepfe.map((k, i) => {
    const e = eintraege[i];
    const unter = el("span", { class: "ba-k-unter", text: e.unter || "" });
    const balken = el("span", { class: "ba-k-balken" }, el("i"));
    k.classList.add("ba-karte");
    if (e.zustand) k.classList.add("ba-" + e.zustand);
    if (e.gross) k.classList.add("ba-gross-karte");
    k.replaceChildren(el("span", { class: "ba-k-symbol", text: e.symbol || "" }),
      el("span", { class: "ba-k-text" }, el("span", { class: "ba-k-titel" }, ...ganzeWoerter(e.titel)), unter, balken));
    return { unter, balken };
  });
  m.setze = (i, { unter, anteil } = {}) => {
    const t = teile[i];
    if (!t) return;
    if (unter !== undefined) t.unter.textContent = unter;
    t.balken.hidden = anteil === null || anteil === undefined;
    if (!t.balken.hidden) t.balken.firstChild.style.width = `${Math.round(Math.max(0, Math.min(1, anteil)) * 100)}%`;
  };
  eintraege.forEach((e, i) => m.setze(i, { anteil: e.anteil ?? null }));
  return m;
}

