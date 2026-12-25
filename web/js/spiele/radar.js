/* FernsehFranzi 8.0.209 - Ausflugs-Radar: Ausflugstipps aus dem Familienradar (radar.familienfabrik.at), nur lesen.
 * Reiter: Alle · Bei Regen · Kostenlos · Überrasch mich. Zu jedem Ort ein QR-Code - Mama oder Papa öffnen damit die
 * Ortsseite am Handy (Weg, Öffnungszeiten, Bilder). Auf dem Fernseher steht nur Text (kein fremdes HTML).
 * ← → Reiter · ↑ ↓ wählen · OK ansehen · STOP zurück */
import { el } from "../gemeinsam.js";
import { kopf, ton } from "./kern.js";
import { reiter, liste, hinweisZeile } from "./seite.js";

const REITER = [["alle", "🗺️ Alle"], ["regen", "☔ Bei Regen"], ["kostenlos", "🆓 Kostenlos"], ["zufall", "🎲 Überrasch mich"]];
const HILFE = "← → Reiter · ↑ ↓ wählen · OK ansehen · STOP zurück";

export default {
  symbol: "🗺️",
  oeffne(box, api) {
    const { inhalt, punkte, hilfe } = kopf(box, "🗺️ Ausflugs-Radar", HILFE);
    box.classList.add("radar");
    const z = { reiter: 0, wahl: 0, listen: {}, fehler: {}, ort: null, laedt: false };
    const art = () => REITER[z.reiter][0];

    function karte(o) {
      const merkmale = o.merkmale.length ? el("div", { class: "radar-merkmale" }, ...o.merkmale.map((m) => el("span", { text: m }))) : null;
      const qr = el("div", { class: "radar-qr" });
      qr.innerHTML = o.qr;                                   /* SVG vom eigenen Server (qr.py), keine fremden Daten */
      return el("div", { class: "radar-karte" },
        el("div", { class: "radar-text" },
          el("div", { class: "radar-art", text: [o.symbol, o.art].filter(Boolean).join(" ") }),
          el("h3", { class: "radar-name", text: o.name }),
          el("div", { class: "radar-zeile", text: [o.stadtteil && `📍 ${o.stadtteil}`, o.alter && `👧 ${o.alter}`].filter(Boolean).join("   ") }),
          merkmale,
          el("p", { class: "radar-tipp", text: "📱 Mama oder Papa: QR-Code scannen – da steht der Weg und alles Weitere." })),
        el("div", { class: "radar-qr-rahmen" }, qr, el("small", { text: "Ortsseite öffnen" })));
    }

    function zeige() {
      const kopfzeile = reiter(REITER.map((r) => r[1]), z.reiter);
      if (z.ort) { inhalt.replaceChildren(el("div", { class: "seite radar-seite" }, kopfzeile, karte(z.ort))); punkte.textContent = ""; return; }
      if (art() === "zufall") {
        inhalt.replaceChildren(el("div", { class: "seite radar-seite" }, kopfzeile,
          z.fehler.zufall ? hinweisZeile(z.fehler.zufall, "🔒") : hinweisZeile("OK drücken – ich suche dir einen Ausflug aus!", "🎲")));
        punkte.textContent = "";
        return;
      }
      const l = z.listen[art()];
      const teil = z.fehler[art()] ? hinweisZeile(z.fehler[art()], "🔒") : !l ? hinweisZeile("Ich frage das Radar …")
        : liste(l.map((o) => ({ titel: o.name, zeile: [o.art, o.stadtteil, o.alter].filter(Boolean).join(" · "), symbol: o.symbol || "📍" })),
          z.wahl, { leer: art() === "regen" ? "Für Regenwetter ist noch nichts eingetragen." : "Hier ist noch nichts eingetragen." });
      punkte.textContent = l ? `${l.length} Orte` : "";
      inhalt.replaceChildren(el("div", { class: "seite radar-seite" }, kopfzeile, teil));
    }

    function lade() {
      const a = art();
      if (a === "zufall" || z.listen[a] || z.fehler[a]) { zeige(); return; }
      zeige();
      api.hole("/api/radar?f=" + a).then((r) => { z.listen[a] = r.orte || []; zeige(); })
        .catch((f) => { z.fehler[a] = f.message || "Das Familienradar ist gerade nicht erreichbar."; zeige(); });
    }

    function oeffneOrt() {
      if (z.laedt) return;
      const a = art();
      const weg = a === "zufall" ? "/api/radar/ueberraschung" : `/api/radar/ort?f=${a}&s=${encodeURIComponent((z.listen[a] || [])[z.wahl]?.slug || "")}`;
      if (a !== "zufall" && !(z.listen[a] || []).length) return;
      z.laedt = true;
      api.hole(weg).then((o) => { z.ort = o; ton("ok"); zeige(); })
        .catch((f) => { z.fehler[a === "zufall" ? "zufall" : a] = f.message; zeige(); })
        .finally(() => { z.laedt = false; });
    }

    lade();
    return {
      taste(t) {
        if (z.ort) {
          if (t === "Escape" || t === "Backspace") { z.ort = null; zeige(); return true; }
          if (t === "Enter" && art() === "zufall") { oeffneOrt(); return true; }
          return t === "ArrowUp" || t === "ArrowDown" || t === "ArrowLeft" || t === "ArrowRight" || t === "Enter";
        }
        if (t === "ArrowLeft" || t === "ArrowRight") {
          z.reiter = (z.reiter + (t === "ArrowRight" ? 1 : REITER.length - 1)) % REITER.length;
          z.wahl = 0; ton("bewegen"); lade(); return true;
        }
        const l = z.listen[art()] || [];
        if ((t === "ArrowUp" || t === "ArrowDown") && l.length) {
          z.wahl = Math.max(0, Math.min(l.length - 1, z.wahl + (t === "ArrowDown" ? 1 : -1))); ton("bewegen"); zeige(); return true;
        }
        if (t === "Enter") { oeffneOrt(); return true; }
        return t !== "Escape" && t !== "Backspace";
      },
      schliesse() {},
    };
  },
};
