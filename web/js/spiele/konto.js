/* FernsehFranzi 8.0.32 - „Mein Konto“: die wichtigsten Zahlen für das Kind auf einen Blick (nur anschauen).
 * Heute: wie viel Zeit es gibt, wie viel gespielt ist, wie viel übrig ist und woher heute Bonuszeit kam
 * (Gutschein, Sterne getauscht, Lernbonus, Mama/Papa, Shop). Dazu Sterne und Level, Lernzeit, Nachrichten und die Woche.
 * 8.0.35: „🙋 Um Zeit bitten“ (nur wenn die Eltern es eingeschaltet haben) - OK schickt die Bitte per Telegram.
 * STOP zurück. Keine Animation. */
import { el } from "../gemeinsam.js";
import { kopf } from "./kern.js";

const TAGE = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
const min = (n) => (n == null ? "–" : n >= 60 ? `${Math.floor(n / 60)} h ${String(n % 60).padStart(2, "0")} min` : `${n} min`);

/* 8.0.35: Zeile „Um Zeit bitten“ - Text je nach Stand der letzten Bitte von heute */
function bitteText(b) {
  if (b.stand === "offen") return `🙋 Gefragt um ${b.zeit} – Mama oder Papa antworten gleich.`;
  if (b.stand === "ja") return b.minuten === "frei" ? "🎉 Mama oder Papa sagen ja: heute ohne Limit!" : `🎉 Mama oder Papa schenken dir ${b.minuten} Minuten!`;
  if (b.stand === "nein") return "Mama oder Papa sagen: heute keine Extra-Zeit.";
  return "";
}

export default {
  symbol: "📊",
  oeffne(box, api) {
    const { inhalt } = kopf(box, "📊 Mein Konto", "STOP zurück");
    box.classList.add("konto");
    inhalt.replaceChildren(el("div", { class: "leise", text: "Einen Moment …" }));
    let bitte = null;          /* Knoten der Zeile „Um Zeit bitten“, solange fragen möglich ist */
    const bitten = () => {
      if (!bitte || bitte.dataset.laeuft) return;
      bitte.dataset.laeuft = "1";
      api.sende("/api/zeitbitte", {}).then((b) => {
        bitte.replaceChildren(el("span", { text: b.schon ? "Du hast schon gefragt – warte kurz auf die Antwort." : bitteText(b) }));
        bitte.classList.add("gefragt");
        bitte = null;
      }).catch((f) => { bitte.replaceChildren(el("span", { text: f.message })); bitte = null; });
    };
    const bitteZeile = (b, ohneLimit) => {
      if (!b || !b.aktiv || ohneLimit) return null;
      const text = bitteText(b);
      if (b.stand === "offen" || b.warten_min) return el("div", { class: "kt-bitte gefragt" }, el("span", { text: text || (b.warten_min === -1 ? "Heute hast du schon oft gefragt. Morgen wieder!" : `In ${b.warten_min} Minuten darfst du wieder fragen.`) }));
      bitte = el("div", { class: "kt-bitte" }, text ? el("small", { text }) : null, el("b", { text: "🙋 Um mehr Zeit bitten – drück OK" }));
      return bitte;
    };
    api.hole("/api/mein-konto").then((k) => {
      const h = k.heute;
      const anteil = h.ohne_limit || h.erlaubt_min == null ? 0 : Math.min(1, h.genutzt_min / Math.max(1, h.erlaubt_min));
      const karte = (titel, ...kinder) => el("section", { class: "kt-karte" }, el("h3", { text: titel }), ...kinder);
      const zeit = karte("⏳ Heute", el("div", { class: "kt-gross", text: h.ohne_limit ? "ohne Limit 🎉" : `${min(h.rest_min)} übrig` }),
        h.ohne_limit ? null : el("div", { class: "kt-balken" }, el("span", { style: `width:${(anteil * 100).toFixed(0)}%` })),
        el("div", { class: "kt-zeile", text: `Gespielt: ${min(h.genutzt_min)}` + (h.erlaubt_min != null && !h.ohne_limit ? ` von ${min(h.erlaubt_min)}` : "") }),
        h.gaming_rest_min != null ? el("div", { class: "kt-zeile", text: `🎮 Spiele noch: ${min(h.gaming_rest_min)}` }) : null,
        el("div", { class: "kt-klein", text: h.tagesart === "frei" ? "Heute ist ein freier Tag." : "Heute ist ein Schultag." }),
        bitteZeile(k.zeitbitte, h.ohne_limit));
      const bonus = karte(`🎁 Bonus heute: ${min(h.bonus_min)}`,
        ...(h.bonus.length ? h.bonus.slice().reverse().map((b) => el("div", { class: "kt-zeile kt-bonus" },
          el("span", { text: b.quelle }), el("b", { text: `+${b.min} min` }), el("small", { text: b.zeit })))
          : [el("div", { class: "kt-klein", text: "Noch kein Bonus. Gutscheine, Sterne tauschen und Lernen bringen Extra-Zeit!" })]));
      const sterne = k.sterne != null ? karte("⭐ Sterne", el("div", { class: "kt-gross", text: `${k.sterne} ⭐` }),
        k.level ? el("div", { class: "kt-zeile", text: `Level ${k.level}` }) : null,
        k.listen?.length ? el("div", { class: "kt-zeile", text: `✅ Geschafft: ${k.listen.join(", ")}` }) : null) : null;
      const mehr = karte("📚 Und sonst", el("div", { class: "kt-zeile", text: `Gelernt heute: ${min(k.lernen_min)}` }),
        k.nachrichten ? el("div", { class: "kt-zeile", text: `✉️ Nachrichten: ${k.nachrichten.gesendet} von ${k.nachrichten.grenze}` }) : null);
      const groesste = Math.max(30, ...k.woche.map((t) => t.min));
      const woche = karte("📅 Meine Woche", el("div", { class: "kt-woche" }, ...k.woche.map((t, i) =>
        el("div", { class: "kt-tag" + (i === k.woche.length - 1 ? " heute" : "") }, el("b", { text: String(t.min) }),
          el("i", { style: `height:${Math.round(t.min / groesste * 100)}%` }), el("small", { text: TAGE[new Date(t.tag).getDay()] })))),
        el("div", { class: "kt-klein", text: "Minuten am Fernseher (nur was zählt)" }));
      inhalt.replaceChildren(el("div", { class: "kt-raster" }, zeit, bonus, sterne, mehr, woche));
    }).catch((f) => inhalt.replaceChildren(el("div", { class: "meldung-fehler", text: f.message })));
    return {
      taste: (t) => {
        if (t === "Enter" && bitte) { bitten(); return true; }
        return t !== "Escape" && t !== "Backspace";
      },
      schliesse() {},
    };
  },
};
