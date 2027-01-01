/* FernsehFranzi 8.0.317 - „Meine Ansicht bauen“ (unter Gestalten): das Kind stellt sich seine eigene Startseite zusammen.
 * Seitenspalte (links, rechts, aus), Größe und Form der Kacheln, Farbe, Hintergrund und welche Karten in der Spalte stehen.
 * Jede Änderung wirkt sofort und wird gespeichert (startseite.eigen, siehe design.py EIGEN); rechts steht eine kleine Vorschau.
 * ↑ ↓ wählen · ← → ändern · OK Karte an/aus · STOP zurück */
import { el } from "../gemeinsam.js";
import { ton } from "./kern.js";

export const EIGEN_FARBEN = { gold: "#ffc95a", pink: "#ff7ac0", tuerkis: "#3fd6c8", gruen: "#7ddc6f", blau: "#6fb0ff", lila: "#b993ff", rot: "#ff7a6b" };
export const EIGEN_VORGABE = { spalte: "links", groesse: "mittel", form: "rund", farbe: "gold", szene: "mittel",
                               infos: ["plan", "diamanten", "bass", "kalender", "post", "meintag", "vorfreude", "retro"] };
const WAHL = [
  ["spalte", "📋 Seitenspalte", [["links", "links"], ["rechts", "rechts"], ["aus", "aus"]]],
  ["groesse", "🧱 Kacheln", [["klein", "klein"], ["mittel", "mittel"], ["gross", "groß"]]],
  ["form", "⭕ Ecken", [["rund", "rund"], ["eckig", "eckig"]]],
  ["farbe", "🎨 Farbe", [["gold", "Gold"], ["pink", "Pink"], ["tuerkis", "Türkis"], ["gruen", "Grün"], ["blau", "Blau"], ["lila", "Lila"], ["rot", "Rot"]]],
  ["szene", "🌙 Hintergrund", [["hell", "hell"], ["mittel", "mittel"], ["dunkel", "dunkel"]]],
];
const INFOS = [["plan", "📋 Heute für dich"], ["diamanten", "💎 Meine Diamanten"], ["bass", "🎸 Mein Bass"], ["kalender", "📅 Heute & morgen"], ["post", "💬 Post für dich"], ["meintag", "📋 Mein Tag"],
               ["vorfreude", "🎁 Vorfreude"], ["retro", "🎮 Zuletzt gespielt"]];
const SICHTBAR = 8, SPEICHERN_MS = 500;

/** eigen: aktuelle Einstellung; aendern(eigen) zeigt sie sofort; speichern(eigen) merkt sie; fertig() zurück zu Gestalten */
export function ansichtBauen(inhalt, { eigen, thema, aendern, speichern, fertig }) {
  let e = { ...EIGEN_VORGABE, ...eigen, infos: [...(eigen?.infos || EIGEN_VORGABE.infos)] };
  let wahl = 0, oben = 0, uhr = 0;
  const zeilen = () => [...WAHL.map(([id]) => ({ art: "wahl", id })), ...(e.spalte === "aus" ? [] : INFOS.map(([id]) => ({ art: "info", id }))), { art: "neu", id: "vorgabe" }];

  function vorschau() {
    const spalte = e.spalte === "aus" ? null : el("div", { class: "av-spalte" }, el("b", { text: "16:00" }),
      ...INFOS.filter(([id]) => e.infos.includes(id)).map(([, name]) => el("i", { text: name })));
    const kacheln = el("div", { class: "av-kacheln" }, ...["🎸", "🎮", "🎨", "🎵", "📖", "🐾"].map((x, i) => el("span", { class: i === 0 ? "an" : "", text: x })));
    return el("div", { class: "farb-vorschau av", "data-thema": thema, "data-szene": e.szene, "data-groesse": e.groesse, "data-form": e.form,
                       style: `--eigen: ${EIGEN_FARBEN[e.farbe]}` },
      el("div", { class: "av-rahmen " + e.spalte }, spalte, kacheln));
  }
  function zeige() {
    const alle = zeilen();
    wahl = Math.min(wahl, alle.length - 1);
    if (wahl < oben) oben = wahl;
    if (wahl >= oben + SICHTBAR) oben = wahl - SICHTBAR + 1;
    const knoten = alle.map((z, i) => {
      const kl = "gestalten-zeile" + (i === wahl ? " gewaehlt" : "");
      if (z.art === "wahl") {
        const [, name, werte] = WAHL.find(([id]) => id === z.id);
        const wert = el("b", { text: `◀ ${werte.find(([w]) => w === e[z.id])?.[1]} ▶` });
        if (z.id === "farbe") wert.style.color = EIGEN_FARBEN[e.farbe];
        return el("div", { class: kl + " thema", "data-id": z.id }, el("span", { text: name }), wert);
      }
      if (z.art === "info") {
        const an = e.infos.includes(z.id);
        return el("div", { class: kl, "data-id": "info-" + z.id }, el("span", { text: INFOS.find(([id]) => id === z.id)[1] }), el("b", { text: an ? "✔ an" : "○ aus" }));
      }
      return el("div", { class: kl + " thema", "data-id": "vorgabe" }, el("span", { text: "↩️ Alles wie am Anfang" }), el("b", { text: "OK" }));
    });
    inhalt.replaceChildren(el("div", { class: "gestalten-oben" }, el("div", { class: "gestalten ab-seite" },
      el("h3", { class: "fb-titel", text: "✨ Meine Ansicht bauen" }),
      el("p", { class: "leise", text: "← → ändern · OK Karte an oder aus · STOP fertig" }),
      ...knoten.slice(oben, oben + SICHTBAR)), vorschau()));
  }
  function geaendert() {
    zeige();
    aendern(e);
    ton("ok");
    clearTimeout(uhr);                                      /* schnelles Blättern: nur den letzten Stand speichern (SD-Karte) */
    uhr = setTimeout(() => { uhr = 0; speichern(e); }, SPEICHERN_MS);
  }
  function sichern() { if (uhr) { clearTimeout(uhr); uhr = 0; speichern(e); } }

  zeige();                                                  /* nur ansehen ändert nichts - erst die erste Änderung stellt um */
  return {
    taste(t) {
      const alle = zeilen(), z = alle[wahl];
      if (t === "ArrowUp") { wahl = Math.max(0, wahl - 1); zeige(); ton("bewegen"); return true; }
      if (t === "ArrowDown") { wahl = Math.min(alle.length - 1, wahl + 1); zeige(); ton("bewegen"); return true; }
      if (t === "Escape" || t === "Backspace") { sichern(); fertig(); return true; }
      const ok = t === "Enter" || t === " ", seite = t === "ArrowLeft" || t === "ArrowRight";
      if (!ok && !seite) return true;
      if (z.art === "wahl") {
        const werte = WAHL.find(([id]) => id === z.id)[2].map(([w]) => w);
        e = { ...e, [z.id]: werte[(werte.indexOf(e[z.id]) + (t === "ArrowLeft" ? -1 : 1) + werte.length) % werte.length] };
        geaendert();
      } else if (z.art === "info") {
        const an = e.infos.includes(z.id);
        e = { ...e, infos: INFOS.map(([id]) => id).filter((id) => (id === z.id ? !an : e.infos.includes(id))) };
        geaendert();
      } else if (ok) { e = { ...e, ...EIGEN_VORGABE, infos: [...EIGEN_VORGABE.infos] }; geaendert(); }
      return true;
    },
    schliesse: sichern,
  };
}
