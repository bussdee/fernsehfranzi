/* FernsehFranzi 9.0.6 - Musik per Sprache: abspielen, „Meintest du …?“, „Was läuft?“ (Erkennen: server/fernsehfranzi/sprachmusik.py) */
import { el, sende, protokoll } from "./gemeinsam.js";
import { knopf, hilfe, seitenFokus } from "./bausteine.js";
import { sprachBlase } from "./sprache.js";

const ART = { ordner: "💿", playlist: "📋", lied: "🎵" };

export async function musikAktion(a, h) {
  const offen = h.overlay()?.id === "archiv-musik" ? h.overlay() : null;
  if (a.aktion === "musik_aus") {
    const lief = offen || h.musik?.aktuell();
    if (offen) h.zu();
    h.musik?.aus();
    if (lief) return sprachBlase("Musik aus.", "ok", 2000);
    return sprachBlase("Hier läuft gerade keine Musik.", "nichts", 3000);
  }
  if (a.aktion === "was_laeuft") {
    const t = offen?.laeuft?.() || (h.musik?.laeuft() ? h.musik.aktuell() : null);
    return t ? sprachBlase(`🎵 ${t.name}${t.album ? ` – ${t.album}` : ""}`, "ok", 6000) : sprachBlase("Gerade läuft keine Musik.", "nichts", 3000);
  }
  if (!h.app) return sprachBlase("Musik gibt es hier gerade nicht.", "nichts", 3000);
  if (a.aktion === "musik_unbekannt") return sprachBlase(`„${a.gehoert}“ habe ich in deiner Musik nicht gefunden.`, "nichts", 4500);
  if (a.aktion === "musik_wahl") return fragen(a, h);
  return spiele(a, h);
}

function spiele(a, h) {
  if (a.name) sprachBlase(`🎵 ${a.name}`, "ok", 3000);
  const offen = h.overlay()?.id === "archiv-musik" ? h.overlay() : null;
  return offen?.spiele ? offen.spiele(a) : h.oeffne(h.app, a);
}

/* Nicht sicher verstanden: zur Wahl stellen. Die Antwort merkt sich der Server - beim nächsten Mal klappt es gleich. */
function fragen(a, h) {
  if (h.overlay()) h.zu();
  const box = el("section", { class: "overlay sprach-wahl" });
  const nimm = (w) => () => {
    sende("/api/hoeren/musik", { gehoert: a.gehoert, art: w.art, pfade: w.pfade }).catch(protokoll("hoeren/musik"));
    h.zu();
    return spiele(w, h);
  };
  box.append(el("h2", { text: "🎤 Meintest du …?" }),
    el("div", { class: "sw-liste" }, ...a.wahl.map((w) => knopf(`${ART[w.art] || "🎵"} ${w.name}`, nimm(w))), knopf("✖ Nein, nichts davon", () => h.zu(), "leise")),
    hilfe(["Pfeile", "wählen"], ["OK", "abspielen"], ["STOP", "zurück"]));
  document.getElementById("overlay-wurzel").replaceChildren(box);
  document.getElementById("sprach-blase")?.classList.remove("zeigen");
  const fokus = seitenFokus(box, { ton: h.ton });
  fokus.waehle(box.querySelector("[data-f]"));
  h.setzeOverlay({ id: "sprach-wahl", taste: (t) => fokus.taste(t), schliesse() {} });
}
