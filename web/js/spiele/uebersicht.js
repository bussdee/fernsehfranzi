/* FernsehFranzi 9.1 - Übersicht mit großen Karten: „Mein Tag“ und „Mein Konto“ fangen beide so an.
 * Eine Karte = ein Thema und sein Stand. Pfeile wählen, OK öffnet, STOP geht immer genau eine Ebene zurück. */
import { el, bild } from "../gemeinsam.js";
import { zeichen } from "../bausteine.js";

export const SPALTEN = 3;

/** karten: [{symbol, name, wert, unter?, anteil? (0..1), jetzt?, fertig?}] */
export function uebersicht(karten, wahl, tippe) {
  return el("div", { class: "ue-karten" + (karten.length > 6 ? " viele" : "") }, ...karten.map((k, i) => {
    const knoten = el("div", { "data-f": true, class: "ue-karte" + (i === wahl ? " gewaehlt" : "") + (k.jetzt ? " jetzt" : "") + (k.fertig ? " fertig" : "") },
      el("div", { class: "ue-kopf" }, el("div", { class: "ue-bild" }, bild(k.symbol)), el("div", { class: "ue-name", text: k.name }),
        k.fertig ? el("div", { class: "ue-haken" }, zeichen("haken")) : k.jetzt ? el("div", { class: "ue-jetzt", text: "Jetzt" }) : null),
      el("div", { class: "ue-wert", text: k.wert }), k.unter ? el("div", { class: "ue-unter", text: k.unter }) : null,
      k.anteil === undefined ? null : el("div", { class: "ue-balken" }, el("span", { style: `transform:scaleX(${Math.max(0, Math.min(1, k.anteil))})` })));
    knoten.addEventListener("click", () => tippe(i));
    return knoten;
  }));
}

/** Pfeil in der Übersicht: neue Wahl (bleibt am Rand stehen; aus der letzten vollen Reihe nach unten auf die letzte Karte) */
export function weiter(t, wahl, n) {
  if (t === "ArrowLeft") return Math.max(0, wahl - 1);
  if (t === "ArrowRight") return Math.min(n - 1, wahl + 1);
  if (t === "ArrowUp") return wahl >= SPALTEN ? wahl - SPALTEN : wahl;
  if (t === "ArrowDown") return Math.floor(wahl / SPALTEN) < Math.floor((n - 1) / SPALTEN) ? Math.min(n - 1, wahl + SPALTEN) : wahl;
  return wahl;
}
