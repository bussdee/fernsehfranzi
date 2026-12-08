/* FernsehFranzi 8.0.47 - Browser für Kinder: öffnet nur Seiten, die die Eltern erlaubt haben.
 * Start: Kacheln aller erlaubten Seiten (Liste im Elternbereich) und „⌨️ Adresse eingeben“ mit Bildschirm-Tastatur
 * (Pfeile wählen eine Taste, OK tippt - eine echte Tastatur geht auch). Nicht erlaubte Adresse -> „Mama/Papa fragen“
 * (Telegram, wie bei gesperrten Seiten). Auf der Seite selbst springen die Pfeile von Link zu Link (Chromium
 * „spatial navigation“), STOP führt wie bei jeder Web-App zurück. Keine Animation. */
import { el } from "../gemeinsam.js";
import { kopf, ton } from "./kern.js";

const SPALTEN = 4;
const TASTEN = [
  ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
  ["q", "w", "e", "r", "t", "z", "u", "i", "o", "p"],
  ["a", "s", "d", "f", "g", "h", "j", "k", "l", "-"],
  ["y", "x", "c", "v", "b", "n", "m", ".", "/", "_"],
  ["www.", ".de", ".com", ".at", "⌫", "✔ Öffnen"],
];

export default {
  symbol: "🌐",
  oeffne(box, api) {
    const { inhalt, hilfe } = kopf(box, "🌐 Internet", "← ↑ → ↓ wählen · OK öffnen · STOP zurück");
    box.classList.add("browser");
    const z = { ansicht: "laden", seiten: [], wahl: 0, text: "", zeile: 0, spalte: 0, frage: null };

    function zeige() {
      if (z.ansicht === "laden") { inhalt.replaceChildren(el("div", { class: "leise", text: "Einen Moment …" })); return; }
      if (z.frage) {
        hilfe.textContent = z.frage.kannFragen && !z.frage.gefragt ? "OK fragen · STOP zurück" : "STOP zurück";
        inhalt.replaceChildren(el("div", { class: "br-frage" },
          el("div", { class: "br-frage-symbol", text: z.frage.gefragt ? "📨" : "🔒" }),
          el("p", { text: z.frage.gefragt ? z.frage.text : `${z.frage.host} ist noch nicht erlaubt.` }),
          ...(z.frage.gefragt ? [] : [el("p", { class: "leise", text: z.frage.kannFragen ? "Drück OK, dann fragen wir Mama oder Papa." : "Frag Mama oder Papa, ob sie die Seite erlauben." })])));
        return;
      }
      if (z.ansicht === "tippen") {
        hilfe.textContent = "← ↑ → ↓ Taste · OK tippen · STOP zurück";
        inhalt.replaceChildren(el("div", { class: "br-tippen" },
          el("div", { class: "br-adresse" }, el("span", { text: z.text || "Adresse, z. B. kinder.example" }), el("i")),
          el("div", { class: "br-tasten" }, ...TASTEN.map((reihe, r) => el("div", { class: "br-reihe" },
            ...reihe.map((t, s) => el("div", { class: "br-taste" + (r === z.zeile && s === z.spalte ? " gewaehlt" : "") + (t.length > 1 ? " breit" : ""), text: t })))))));
        return;
      }
      hilfe.textContent = "← ↑ → ↓ wählen · OK öffnen · STOP zurück";
      const kacheln = [...z.seiten.map((s) => ({ text: s.name, klein: s.host, symbol: "🌐" })), { text: "Adresse eingeben", klein: "mit der Tastatur", symbol: "⌨️" }];
      inhalt.replaceChildren(...[
        z.seiten.length ? null : el("p", { class: "leise", text: "Mama oder Papa haben noch keine Seiten erlaubt – du kannst eine Adresse eingeben und fragen." }),
        el("div", { class: "br-raster" }, ...kacheln.map((k, i) => el("div", { class: "br-kachel" + (i === z.wahl ? " gewaehlt" : "") },
          el("span", { class: "br-symbol", text: k.symbol }), el("b", { text: k.text }), el("small", { text: k.klein }))))].filter(Boolean));
    }

    async function oeffnen(adresse) {
      try {
        const a = await api.sende("/api/browser/oeffne", { adresse });
        if (a.erlaubt) { ton("ok"); return; }                         /* die Seite öffnet sich (Kiosk) */
        z.frage = { host: a.host, kannFragen: a.fragen, gefragt: false };
        ton("fehler");
      } catch (f) { api.hinweis?.(f.message || "Das geht gerade nicht."); ton("fehler"); }
      zeige();
    }
    async function fragen() {
      if (!z.frage.kannFragen || z.frage.gefragt) return;
      try {
        const a = await api.sende("/api/browser/fragen", { host: z.frage.host });
        z.frage = { ...z.frage, gefragt: true, text: a.schon ? "Mama und Papa sind schon gefragt – warte kurz." : "Mama und Papa sind gefragt. Du bekommst gleich eine Antwort." };
        ton("ok");
      } catch (f) { api.hinweis?.(f.message); ton("fehler"); }
      zeige();
    }
    function tippe(t) {
      if (t === "⌫") z.text = z.text.slice(0, -1);
      else if (t === "✔ Öffnen") { if (z.text.trim()) oeffnen(z.text.trim()); return; }
      else if (z.text.length < 80) z.text += t;
      ton("bewegen"); zeige();
    }

    api.hole("/api/browser").then((b) => { z.seiten = b.seiten || []; z.ansicht = "seiten"; zeige(); })
      .catch((f) => inhalt.replaceChildren(el("div", { class: "meldung-fehler", text: f.message })));
    zeige();

    return {
      taste(t) {
        if (z.frage) {
          if (t === "Enter" || t === " ") { fragen(); return true; }
          if (t === "Escape" || t === "Backspace") { z.frage = null; zeige(); return true; }
          return true;
        }
        if (z.ansicht === "tippen") {
          const reihe = TASTEN[z.zeile];
          if (t === "ArrowLeft" || t === "ArrowRight") { z.spalte = (z.spalte + (t === "ArrowLeft" ? reihe.length - 1 : 1)) % reihe.length; ton("bewegen"); zeige(); return true; }
          if (t === "ArrowUp" || t === "ArrowDown") {
            z.zeile = (z.zeile + (t === "ArrowUp" ? TASTEN.length - 1 : 1)) % TASTEN.length;
            z.spalte = Math.min(z.spalte, TASTEN[z.zeile].length - 1); ton("bewegen"); zeige(); return true;
          }
          if (t === "Enter" || t === " ") { tippe(reihe[z.spalte]); return true; }
          if (t === "Escape" || t === "Backspace") { z.ansicht = "seiten"; zeige(); return true; }
          if (/^[a-zA-Z0-9.\-/_:]$/.test(t)) { tippe(t.toLowerCase()); return true; }      /* echte Tastatur */
          return true;
        }
        const n = z.seiten.length + 1;
        if (t === "ArrowLeft" || t === "ArrowRight") { z.wahl = (z.wahl + (t === "ArrowLeft" ? n - 1 : 1)) % n; ton("bewegen"); zeige(); return true; }
        if (t === "ArrowUp" || t === "ArrowDown") { z.wahl = Math.max(0, Math.min(n - 1, z.wahl + (t === "ArrowUp" ? -SPALTEN : SPALTEN))); ton("bewegen"); zeige(); return true; }
        if (t === "Enter" || t === " ") {
          if (z.wahl === z.seiten.length) { z.ansicht = "tippen"; z.zeile = 1; z.spalte = 0; zeige(); }
          else oeffnen(z.seiten[z.wahl].host);
          return true;
        }
        return t !== "Escape" && t !== "Backspace";
      },
      schliesse() {},
    };
  },
};
