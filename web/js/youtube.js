/* FernsehFranzi 9 - YouTube-Bereich: Kategorien -> Videos der Eltern. Abgespielt wird in einem eigenen Fenster.
 *
 * Im Kiosk-Browser bricht YouTube nach etwa 44 s ab, in einem normalen Chromium-Fenster nicht. OK schickt deshalb nur Kachel,
 * Kategorie und Eintrag an den Server; der prüft die Freigabe und lässt kiosk.py das Fenster öffnen (yt-rahmen.html). Es liegt
 * vor dieser Seite und bekommt die Tasten. Die Liste wartet dahinter und ist wieder da, sobald es zugeht.
 * Tasten: ↑ ↓ ← → wählen · OK öffnen/abspielen · STOP zurück
 */
import { el, tastenHilfe } from "./gemeinsam.js";
import { ton } from "./spiele/kern.js";
import { fehlerZeile } from "./spiele/seite.js";

const FRAGE_MS = 2000;

export function oeffneYoutube(box, api, appId = "youtube", name = "YouTube") {   /* 8.0.218: mehrere YouTube-Kacheln */
  box.classList.add("yt");
  const titel = el("h2", { text: "▶️ " + name });
  const hilfe = tastenHilfe(el("div", { class: "hilfe" }));
  const inhalt = el("div", { class: "yt-inhalt" });
  box.append(el("div", { class: "overlay-kopf" }, titel, hilfe), inhalt);
  const z = { kategorien: [], kat: 0, eintrag: 0, ebene: "kategorien", uhr: 0, zu: false };

  async function lade() {
    try { z.kategorien = (await api.hole("/api/youtube?app=" + encodeURIComponent(appId))).kategorien.filter((k) => k.eintraege.length); }
    catch (fehler) { inhalt.replaceChildren(fehlerZeile(fehler, "📺")); return; }
    if (!z.kategorien.length) {
      inhalt.replaceChildren(el("div", { class: "witz", text: "Hier sind noch keine Videos. Mama oder Papa können welche aussuchen." }));
      return;
    }
    zeigeKategorien();
  }

  /* ------------------------------------------------ Kategorien und Videos */
  function zeigeKategorien() {
    z.ebene = "kategorien";
    titel.textContent = "▶️ " + name;
    hilfe.textContent = "← → wählen · OK öffnen · STOP zurück";
    inhalt.replaceChildren(el("div", { class: "yt-kategorien" }, ...z.kategorien.map((k, i) =>
      el("div", { class: "yt-kategorie" + (i === z.kat ? " gewaehlt" : "") },
        el("div", { class: "yt-vorschau", style: k.eintraege[0]?.bild ? `background-image:url("${k.eintraege[0].bild}")` : "" }),
        el("div", { class: "yt-name", text: k.name }), el("small", { text: `${k.eintraege.length} ${k.eintraege.length === 1 ? "Video" : "Videos"}` })))));
    inhalt.querySelector(".gewaehlt")?.scrollIntoView({ block: "nearest", inline: "center" });
  }

  function zeigeVideos() {
    z.ebene = "videos";
    const k = z.kategorien[z.kat];
    titel.textContent = "▶️ " + k.name;
    hilfe.textContent = "Pfeile wählen · OK abspielen · STOP zurück";
    inhalt.replaceChildren(el("div", { class: "yt-raster" }, ...k.eintraege.map((e, i) =>
      el("div", { class: "yt-video" + (i === z.eintrag ? " gewaehlt" : "") },
        el("div", { class: "yt-vorschau", style: e.bild ? `background-image:url("${e.bild}")` : "" },
          e.art === "playlist" ? el("span", { class: "yt-liste", text: "📃 Playlist" }) : null),
        el("div", { class: "yt-name", text: e.titel })))));
    inhalt.querySelector(".gewaehlt")?.scrollIntoView({ block: "nearest" });
  }

  /* ------------------------------------------------ Abspielen im eigenen Fenster */
  async function spiele() {
    const k = z.kategorien[z.kat], e = k.eintraege[z.eintrag];
    z.ebene = "fenster";
    titel.textContent = "▶️ " + e.titel;
    hilfe.textContent = "STOP zurück";
    inhalt.replaceChildren(el("div", { class: "yt-buehne" }, el("div", { class: "yt-deckel" },
      el("div", { class: "yt-deckel-symbol", text: "⏳" }), el("div", { class: "yt-deckel-text", text: `${e.titel} startet …` }))));
    let fehler = "";
    try {
      const r = await api.sende("/api/youtube/extern", { app: appId, kategorie: k.name, eintrag: e.id });
      if (!r?.ok) fehler = r?.text || "Das Video startet gerade nicht.";
    } catch (f) { fehler = f?.message || "Das Video startet gerade nicht."; }
    if (z.zu) return;
    if (fehler) { zeigeVideos(); api.hinweis(fehler); ton("fehler"); return; }
    clearTimeout(z.uhr);
    z.uhr = setTimeout(fragen, FRAGE_MS);
  }

  /* Ist das Fenster noch offen? Danach steht die Auswahl auf dem Video, das zuletzt lief. */
  async function fragen() {
    if (z.zu || z.ebene !== "fenster") return;
    let s = null;
    try { s = await api.hole("/api/youtube/fenster"); } catch (_) { /* Server startet gerade neu - gleich nochmal */ }
    if (z.zu || z.ebene !== "fenster") return;
    if (s && !s.offen) {
      if (Number.isInteger(s.eintrag) && z.kategorien[z.kat].eintraege[s.eintrag]) z.eintrag = s.eintrag;
      zeigeVideos();
      return;
    }
    z.uhr = setTimeout(fragen, FRAGE_MS);
  }

  lade();
  return {
    taste(t) {
      if (z.ebene === "kategorien") {
        if (t === "ArrowLeft" || t === "ArrowUp") { z.kat = Math.max(0, z.kat - 1); zeigeKategorien(); ton("bewegen"); return true; }
        if (t === "ArrowRight" || t === "ArrowDown") { z.kat = Math.min(z.kategorien.length - 1, z.kat + 1); zeigeKategorien(); ton("bewegen"); return true; }
        if (t === "Enter" || t === " ") { if (z.kategorien.length) { z.eintrag = 0; zeigeVideos(); ton("ok"); } return true; }
        return false;
      }
      if (z.ebene === "videos") {
        const n = z.kategorien[z.kat].eintraege.length, spalten = 4;
        const schritt = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -spalten, ArrowDown: spalten }[t];
        if (schritt !== undefined) { z.eintrag = Math.max(0, Math.min(n - 1, z.eintrag + schritt)); zeigeVideos(); ton("bewegen"); return true; }
        if (t === "Enter" || t === " " || t === "MediaPlay" || t === "MediaPlayPause") { spiele(); return true; }
        if (t === "Escape" || t === "Backspace") { zeigeKategorien(); return true; }
        return true;
      }
      /* Tasten kommen hier nur an, solange das Fenster noch nicht da ist */
      if (t === "Escape" || t === "Backspace") {
        clearTimeout(z.uhr);
        api.sende("/api/youtube/fenster", { art: "zu" }).catch((f) => console.warn("[youtube/fenster]", f?.message || f));
        zeigeVideos();
      }
      return true;
    },
    schliesse() { z.zu = true; clearTimeout(z.uhr); },                 /* das Fenster schließt der Server, sobald er „ort“ hört */
  };
}
