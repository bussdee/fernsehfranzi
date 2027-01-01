/* FernsehFranzi 5.0 - Kinder-News: Überschriften und kurze Texte aus den Quellen, die Mama oder Papa freigeschaltet
 * haben (reiner Text, ohne Links). v10: Reiter je Quelle, Bilder nur aus Quellen, bei denen die Eltern sie erlauben.
 * ← → Quelle · ↑ ↓ wählen · OK ganz lesen · STOP zurück */
import { el } from "../gemeinsam.js";
import { kopf, ton } from "./kern.js";
import { liste, leser, hinweisZeile, reiter } from "./seite.js";

export default {
  symbol: "📰",
  oeffne(box, api) {
    const { inhalt, punkte, hilfe } = kopf(box, "📰 Kinder-News", "↑ ↓ wählen · OK lesen · STOP zurück");
    const z = { eintraege: null, wahl: 0, lesen: null, quellen: [], quelle: 0 };
    const hier = () => (z.quelle ? z.eintraege.filter((e) => e.quelle === z.quellen[z.quelle]) : z.eintraege);
    const wann = (e) => `${e.quelle}${e.datum ? " · " + e.datum : ""}`;
    function zeige() {
      if (z.lesen || !z.eintraege) return;
      const mehrere = z.quellen.length > 2;                                  /* „Alle“ und mindestens zwei Quellen */
      hilfe.textContent = (mehrere ? "← → Quelle · " : "") + "↑ ↓ wählen · OK lesen · STOP zurück";
      const knoten = liste(hier().map((e) => ({ symbol: "📰", bild: e.bild || null, titel: e.titel, zeile: wann(e) })), z.wahl, { sichtbar: mehrere ? 5 : 6, leer: "Gerade keine Nachrichten." });
      knoten.querySelectorAll(".seite-eintrag").forEach((k) => k.addEventListener("click", () => {
        z.wahl = hier().findIndex((e) => e.titel === k.querySelector(".seite-titel").textContent); lies();
      }));
      const oben = mehrere ? reiter(z.quellen, z.quelle) : null;
      oben?.childNodes.forEach((k, i) => k.addEventListener("click", () => { z.quelle = i; z.wahl = 0; zeige(); }));
      inhalt.replaceChildren(el("div", { class: "seite" }, oben, knoten));
    }
    function lies() {
      const e = hier()[z.wahl];
      if (!e) return;
      z.lesen = leser(e.titel, [{ art: "p", text: e.text || "Mehr steht dazu nicht da." }], { unten: wann(e), bild: e.bild || null });
      hilfe.textContent = "↑ ↓ blättern · STOP zurück";
      inhalt.replaceChildren(z.lesen.knoten);
      ton("ok");
    }
    inhalt.replaceChildren(hinweisZeile("Einen Moment …"));
    api.hole("/api/news").then((d) => {
      z.eintraege = d.eintraege || [];
      z.quellen = ["Alle", ...new Set(z.eintraege.map((e) => e.quelle))];
      punkte.textContent = z.quellen.length === 2 ? z.quellen[1] : "";
      if (!z.eintraege.length && d.fehlen?.length) return void inhalt.replaceChildren(hinweisZeile("Die Nachrichten sind gerade nicht erreichbar. Versuch es später noch einmal.", "🌙"));
      zeige();
    }).catch((f) => inhalt.replaceChildren(hinweisZeile(f.message, "⚠️")));
    return {
      taste(t) {
        if (z.lesen) {
          if (t === "ArrowDown" || t === "ArrowUp") z.lesen.blaettern(t === "ArrowDown" ? 1 : -1);
          if (t === "Escape" || t === "Backspace") { z.lesen = null; zeige(); }
          return true;
        }
        const n = z.eintraege ? hier().length : 0;
        if (t === "ArrowUp") { z.wahl = Math.max(0, z.wahl - 1); zeige(); ton("bewegen"); return true; }
        if (t === "ArrowDown") { z.wahl = Math.min(Math.max(0, n - 1), z.wahl + 1); zeige(); ton("bewegen"); return true; }
        if (t === "ArrowLeft" || t === "ArrowRight") {
          const neu = Math.max(0, Math.min(z.quellen.length - 1, z.quelle + (t === "ArrowRight" ? 1 : -1)));
          if (z.quellen.length > 2 && neu !== z.quelle) { z.quelle = neu; z.wahl = 0; zeige(); ton("bewegen"); }
          return true;
        }
        if ((t === "Enter" || t === " ") && n) { lies(); return true; }
        return t !== "Escape" && t !== "Backspace";
      },
      schliesse() {},
    };
  },
};
