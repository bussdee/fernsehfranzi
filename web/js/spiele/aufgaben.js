/* FernsehFranzi 8.0.65 - „Franzis Aufgaben“: die Aufgaben von heute (erledigt der Server selbst, sobald es geschafft ist),
 * Serie 🔥, Schatztruhe der Woche (Punkte bis zum Ziel, sonntags geht sie auf) und die Lern-Sticker (was schon geschafft ist).
 * Nur anschauen: ↑ ↓ blättern, STOP zurück. Keine Animation. */
import { el, franzi } from "../gemeinsam.js";
import { kopf } from "./kern.js";

export default {
  symbol: "⭐",
  oeffne(box, api) {
    const { inhalt, punkte } = kopf(box, "⭐ Franzis Aufgaben", "↑ ↓ blättern · STOP zurück");
    box.classList.add("aufgaben");
    inhalt.replaceChildren(el("div", { class: "leise", text: "Einen Moment …" }));
    let wurzel = null;
    api.hole("/api/aufgaben").then((a) => {
      if (!a.aktiv) { inhalt.replaceChildren(el("p", { class: "leise", text: "Mama oder Papa haben die Tagesaufgaben noch nicht eingeschaltet." })); return; }
      const fertig = a.aufgaben.filter((x) => x.erledigt).length;
      punkte.textContent = a.serie ? `🔥 ${a.serie} ${a.serie === 1 ? "Tag" : "Tage"} am Stück` : "";
      /* 8.0.84: Serien-Belohnung - wie viele Tage noch bis zur nächsten */
      const serieRest = a.serie_ziel ? a.serie_ziel - (a.serie % a.serie_ziel) : 0;
      const t = a.truhe, anteil = Math.min(1, t.punkte / Math.max(1, t.ziel));
      wurzel = el("div", { class: "af-wurzel" },
        el("section", { class: "af-karte af-heute" },
          el("div", { class: "af-kopf" }, franzi(fertig === a.aufgaben.length && fertig ? "jubel" : "froh", "af-franzi"),
            el("div", {}, el("h3", { text: "Heute für dich" }), el("p", { class: "leise", text: fertig === a.aufgaben.length && fertig ? "Alles geschafft – super!" : `${fertig} von ${a.aufgaben.length} geschafft` + (a.dia ? ` · je Aufgabe ${a.dia} 💎` : "") }))),
          ...a.aufgaben.map((x) => el("div", { class: "af-aufgabe" + (x.erledigt ? " fertig" : "") },
            el("span", { class: "af-symbol", text: x.symbol }), el("b", { text: x.text }), el("span", { class: "af-haken", text: x.erledigt ? `✅ ${x.erledigt}` : "" })))),
        el("section", { class: "af-karte af-truhe" + (t.offen ? " offen" : t.bereit ? " bereit" : "") },
          el("h3", { text: "🧰 Schatztruhe der Woche" }),
          el("div", { class: "af-balken" }, el("i", { style: `width:${(anteil * 100).toFixed(0)}%` })),
          el("p", { text: t.offen ? "Offen! Viel Freude mit deiner Belohnung. 🎉" : t.bereit ? "Voll! Am Sonntag geht sie auf." : `${t.punkte} von ${t.ziel} Punkten` }),
          (t.inhalt || []).length ? el("p", { class: "af-inhalt", text: "Darin: " + t.inhalt.join(" · ") }) : null,       /* 8.0.84 */
          el("p", { class: "leise", text: "Lernrunde und Lesetext = 2 Punkte, jede Aufgabe = 1 Punkt." }),
          serieRest ? el("p", { class: "leise", text: `🔥 Noch ${serieRest} ${serieRest === 1 ? "Tag" : "Tage"} alles schaffen – dann gibt es eine Serien-Belohnung.` + (a.joker ? " Einmal in der Woche darfst du aussetzen, die Serie bleibt." : "") }) : null),
        el("section", { class: "af-karte af-sticker" }, el("h3", { text: "🎓 Meine Lern-Sticker" }),
          el("div", { class: "af-sticker-raster" }, ...a.sticker.map((s) => el("div", { class: "af-st" + (s.hat ? "" : " zu"), title: s.bedingung },
            el("span", { class: "af-st-symbol", text: s.hat ? s.symbol : "🔒" }), el("b", { text: s.hat ? s.name : "???" }), el("small", { text: s.bedingung }))))));
      inhalt.replaceChildren(wurzel);
    }).catch((f) => inhalt.replaceChildren(el("div", { class: "meldung-fehler", text: f.message })));
    return {
      taste(t) {
        if (wurzel && (t === "ArrowDown" || t === "ArrowUp")) { wurzel.scrollBy({ top: (t === "ArrowDown" ? 1 : -1) * wurzel.clientHeight * 0.5 }); return true; }
        return t !== "Escape" && t !== "Backspace";
      },
      schliesse() {},
    };
  },
};
