/* FernsehFranzi 8.0.150 - Bilder zum Nachmalen (für das Kind, mit der Fernbedienung).
 *
 * Alle Bilder der Spiele (Franzi hüpft, Murmel-Labyrinth, RC-Wettrennen) als Raster. Pfeile wählen, OK zeigt das Bild groß –
 * das Kind malt es auf Papier nach, die Eltern laden es später als eigenes Bild hoch (Eltern → Aussehen → Bild-Plätze).
 * In der Großansicht: OK setzt/entfernt den Haken „fertig gemalt“, ← → blättern, STOP zurück zur Liste.
 * Der Haken liegt auf dem Fernseher (/api/nachmalen) - die Eltern sehen ihn bei den Bild-Plätzen.
 */
import { el } from "../gemeinsam.js";
import { ton, hafter } from "./kern.js";
import { streifenVorschau } from "./streifen.js";            /* 8.0.158 */

/* 8.0.158: Animationen (Bildstreifen) als ein Bild - in der Liste das erste, groß läuft die Animation */
function bildVon(b, url, laufen) {
  if ((b.bilder || 1) > 1) return streifenVorschau(url, b.bilder, { klasse: "pixel nm-streifen", groesse: 128, laufen });
  const img = el("img", { alt: "", src: url });
  img.addEventListener("load", () => img.classList.toggle("pixel", img.naturalWidth <= 128));
  return img;
}

/* kurzer Name fürs Kind: ohne Klammer-Erklärungen und ohne „Gegner:“ */
export const kurzName = (n) => String(n || "").split(" (")[0].replace(/^Gegner:\s*/, "").trim();

/** inhalt/punkte/hilfe: Spielbereich wie bei den anderen Spielen; api: {hole, sende}; fertig(): zurück ins Menü */
export function nachmalen(inhalt, punkte, hilfe, api, { fertig }) {
  let bilder = [], wahl = 0, gross = false, nurOffen = false, stempel = Date.now();
  const h = hafter();
  const raster = el("div", { class: "nm-raster" });
  const kopfzeile = el("div", { class: "nm-kopf" });
  const ansicht = el("div", { class: "nm-gross", hidden: true });
  const seite = el("div", { class: "nm" }, kopfzeile, raster, ansicht);
  const LISTE = "Pfeile wählen · OK zeigt das Bild groß · STOP zurück";
  const GROSS = "Male das Bild auf ein Blatt Papier! · OK = fertig gemalt ✅ · ← → nächstes Bild · STOP zur Liste";

  const sichtbar = () => (nurOffen ? bilder.filter((b) => !b.gemalt || b.filter) : bilder);
  function zaehler() {
    const n = bilder.filter((b) => b.gemalt).length;
    punkte.textContent = `✅ ${n} von ${bilder.length} gemalt`;
  }

  function kachel(b) {
    const img = bildVon(b, `${b.url}?v=${stempel}`, false);
    return el("div", { class: "nm-kachel" + (b.gemalt ? " gemalt" : "") },
      el("div", { class: "nm-karo" }, img), el("small", { text: kurzName(b.name) }),
      b.gemalt ? el("span", { class: "nm-haken", text: "✅" }) : "", b.eigen ? el("span", { class: "nm-stern", title: "schon im Spiel", text: "⭐" }) : "");
  }
  function liste() {
    gross = false; ansicht.hidden = true; raster.hidden = false; kopfzeile.hidden = false;
    const zeigen = sichtbar();
    wahl = Math.max(0, Math.min(zeigen.length - 1, wahl));
    kopfzeile.replaceChildren(el("span", { text: "🖍️ Welches Bild malst du?" }),
      el("span", { class: "nm-filter" + (nurOffen ? " an" : ""), text: nurOffen ? "🔎 nur noch offene (↑ oben: alle)" : "🔎 alle Bilder (↑ oben: nur offene)" }));
    const teile = [];
    let gruppe = null;
    zeigen.forEach((b) => {
      if (b.gruppe !== gruppe) { gruppe = b.gruppe; teile.push(el("h3", { class: "nm-gruppe", text: gruppe })); }
      teile.push(kachel(b));
    });
    if (!zeigen.length) teile.push(el("p", { class: "nm-leer", text: "🎉 Alles gemalt! ↑ zeigt wieder alle Bilder." }));
    raster.replaceChildren(...teile);
    hilfe.textContent = LISTE;
    markiere();
    zaehler();
  }
  const kacheln = () => [...raster.querySelectorAll(".nm-kachel")];
  function markiere() {
    kacheln().forEach((k, i) => k.classList.toggle("gewaehlt", i === wahl));
    kacheln()[wahl]?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
  /* ↑/↓ im Raster: nächste Kachel in der Reihe darüber/darunter (auch über Gruppen-Überschriften hinweg) */
  function reihe(richtung) {
    const k = kacheln(), jetzt = k[wahl];
    if (!jetzt) return -1;
    const mitte = (x) => x.offsetLeft + x.offsetWidth / 2;
    const andere = k.filter((x) => (richtung > 0 ? x.offsetTop > jetzt.offsetTop + 2 : x.offsetTop < jetzt.offsetTop - 2));
    if (!andere.length) return -1;
    const ziel = richtung > 0 ? Math.min(...andere.map((x) => x.offsetTop)) : Math.max(...andere.map((x) => x.offsetTop));
    const kand = andere.filter((x) => Math.abs(x.offsetTop - ziel) < 3).sort((a, b) => Math.abs(mitte(a) - mitte(jetzt)) - Math.abs(mitte(b) - mitte(jetzt)));
    return k.indexOf(kand[0]);
  }

  function grossZeigen() {
    const b = sichtbar()[wahl];
    if (!b) return;
    gross = true; raster.hidden = true; kopfzeile.hidden = true; ansicht.hidden = false;
    const img = bildVon(b, `${b.url}?v=${stempel}`, true);
    ansicht.replaceChildren(
      el("div", { class: "nm-gross-karo" }, img),
      el("div", { class: "nm-gross-text" },
        el("small", { text: b.gruppe }), el("h2", { text: kurzName(b.name) }),
        el("div", { class: "nm-gross-haken" + (b.gemalt ? " an" : ""), text: b.gemalt ? "✅ Fertig gemalt!" : "⬜ Noch nicht gemalt" }),
        b.eigen ? el("p", { text: "⭐ Ein eigenes Bild ist schon im Spiel." }) : "",
        el("p", { class: "nm-zahl", text: `Bild ${wahl + 1} von ${sichtbar().length}` })));
    hilfe.textContent = GROSS;
  }
  async function haken() {
    const b = sichtbar()[wahl];
    if (!b) return;
    const neu = !b.gemalt;
    try {
      await api.sende("/api/nachmalen/gemalt", { platz: b.platz, gemalt: neu });
      b.gemalt = neu; b.filter = true;             /* bleibt im Filter „nur offene“ sichtbar, bis man zur Liste zurückgeht */
      ton(neu ? "sieg" : "bewegen");
      grossZeigen(); zaehler();
    } catch (e) { ton("fehler"); hilfe.textContent = "⚠️ " + (e.message || "Das ging gerade nicht."); }
  }

  inhalt.replaceChildren(seite);
  raster.replaceChildren(el("p", { class: "nm-leer", text: "Bilder werden geladen …" }));
  api.hole("/api/nachmalen").then((d) => {
    bilder = (d.gruppen || []).flatMap((g) => (g.bilder || []).map((b) => ({ ...b, gruppe: g.name })));
    stempel = Date.now();
    liste();
  }).catch(() => { raster.replaceChildren(el("p", { class: "nm-leer", text: "⚠️ Die Bilder laden gerade nicht." })); });
  hilfe.textContent = LISTE;

  return {
    taste(t) {
      if (gross) {
        if (t === "Escape" || t === "Backspace") { bilder.forEach((b) => { delete b.filter; }); liste(); ton("bewegen"); }
        else if (t === "Enter" || t === " ") haken();
        else if (t === "ArrowLeft" || t === "ArrowRight") {
          const n = sichtbar().length;
          if (n) { wahl = (wahl + (t === "ArrowLeft" ? n - 1 : 1)) % n; ton("bewegen"); grossZeigen(); }
        }
        return true;
      }
      if (t === "Escape" || t === "Backspace") { h.alles(); fertig(); return true; }
      const n = sichtbar().length;
      if (t === "ArrowLeft" && wahl > 0) { wahl--; ton("bewegen"); markiere(); }
      else if (t === "ArrowRight" && wahl < n - 1) { wahl++; ton("bewegen"); markiere(); }
      else if (t === "ArrowUp" || t === "ArrowDown") {
        const z = reihe(t === "ArrowDown" ? 1 : -1);
        if (z >= 0) { wahl = z; ton("bewegen"); markiere(); }
        else if (t === "ArrowUp") { nurOffen = !nurOffen; wahl = 0; ton("ok"); liste(); }   /* ganz oben: Filter umschalten */
      } else if ((t === "Enter" || t === " ") && n) { ton("ok"); grossZeigen(); }
      return true;
    },
    stopp() { h.alles(); },
  };
}
