/* FernsehFranzi 8.1 - Elternbereich: Retro-Spiele (welche Konsolen und Spiele sichtbar sind, Lieblingsspiele, Rekorde-Kachel,
 * Franzi erzählt davon) und die Spielzeit je Spiel und Konsole. Die Zeitregeln gelten wie bisher für die Kachel „Games“
 * (Zeit & Regeln); hier geht es nur um den Inhalt des Retro-Bereichs.
 * Daten: GET/POST /api/eltern/retro. Eingehängt in eltern-handy.js (Menü „Spiele“ → Retro-Spiele, Seite „Statistik“). */
import { hole, sende, el } from "./gemeinsam.js";
import { karte, hilfe, zeile, schalter, zeige, fehlerText, kurzliste } from "./eltern-helfer.js";

const LIEBLINGE_MAX = 24;
export const dauer = (sek) => { const m = Math.round((sek || 0) / 60); return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`; };
const wann = (z) => (z ? `${z.slice(6, 8)}.${z.slice(4, 6)}. ${z.slice(9, 11)}:${z.slice(11, 13)}` : "–");

let geladen = null;                 /* ein Abruf für beide Karten (Auswahl und Statistik) */
export const retroMerker = { lies: () => geladen, setze: (x) => { geladen = x; } };   /* v9: für die Suche, siehe eltern-suche.js */
function laden(neu = false) {
  if (!geladen || neu) geladen = hole("/api/eltern/retro");
  return geladen;
}

/** Auswahl: Konsolen und Spiele ein-/ausblenden, Lieblingsspiele, Rekorde und Franzi. */
export function karteRetroAuswahl() {
  const box = el("div", {}, hilfe("Lädt …"));
  laden(true).then((r) => zeichne(box, r)).catch((e) => box.replaceChildren(hilfe(fehlerText(e))));
  return karte("🕹️ Retro-Spiele: Auswahl", box,
    hilfe("Was euer Kind im Bereich „Retro-Spiele“ sieht. Ausgeblendete Spiele lassen sich auch nicht direkt starten. Die Spielzeit regelt ihr wie bisher bei der Kachel „Games“ unter Zeit & Regeln."));
}

function zeichne(box, r) {
  if (!r.da) {
    box.replaceChildren(el("p", { class: "eh-hilfe", text: "RetroPie ist auf diesem Fernseher nicht eingerichtet – der Bereich „Retro-Spiele“ bleibt deshalb ausgeblendet." }));
    return;
  }
  const e = { systeme_aus: [], spiele_aus: [], lieblinge: [], rekorde: true, franzi: true, ...r.einstellungen };
  const speichern = async () => {
    try { e.lieblinge = e.lieblinge.slice(0, LIEBLINGE_MAX); await sende("/api/eltern/retro", e); zeige("Gespeichert ✔"); } catch (f) { zeige(fehlerText(f), true); }
  };
  const umschalten = (liste, id, an) => { const i = liste.indexOf(id); if (an && i < 0) liste.push(id); if (!an && i >= 0) liste.splice(i, 1); };
  const lieblingsZahl = el("b");
  const zaehle = () => { lieblingsZahl.textContent = `${e.lieblinge.length} von ${LIEBLINGE_MAX}`; };
  zaehle();
  const systeme = r.systeme.map((s) => {
    const spiele = r.spiele.filter((x) => x.system === s.id);
    const zeilen = spiele.map((x) => {
      const sicht = schalter(!e.spiele_aus.includes(x.id), (an) => { umschalten(e.spiele_aus, x.id, !an); speichern(); });
      const stern = el("button", { type: "button", class: "eh-knopf leise", title: "Lieblingsspiel", text: "⭐" });
      const sternZeigen = () => { stern.style.opacity = e.lieblinge.includes(x.id) ? "1" : ".3"; stern.setAttribute("aria-pressed", String(e.lieblinge.includes(x.id))); };
      sternZeigen();
      stern.addEventListener("click", () => {
        const an = !e.lieblinge.includes(x.id);
        if (an && e.lieblinge.length >= LIEBLINGE_MAX) { zeige(`Höchstens ${LIEBLINGE_MAX} Lieblingsspiele.`, true); return; }
        umschalten(e.lieblinge, x.id, an);
        sternZeigen();
        zaehle();
        speichern();
      });
      return el("div", { class: "eh-eintrag" },
        el("span", { style: "flex:1;min-width:0" }, el("span", { text: x.name }),
          el("small", { class: "eh-hilfe", style: "display:block", text: [x.favorit ? "Favorit in EmulationStation" : "", x.s ? `${dauer(x.s)} gespielt` : ""].filter(Boolean).join(" · ") })),
        stern, sicht);
    });
    const kopfSchalter = schalter(!e.systeme_aus.includes(s.id), (an) => { umschalten(e.systeme_aus, s.id, !an); speichern(); });
    return el("details", { class: "eh-mehr" },
      el("summary", {}, el("span", { text: `${s.name} · ${s.anzahl} ${s.anzahl === 1 ? "Spiel" : "Spiele"}` })),
      zeile(`${s.name} zeigen`, kopfSchalter),
      el("div", { class: "eh-liste" }, ...zeilen));
  });
  box.replaceChildren(
    zeile("Kachel „Meine Rekorde“ zeigen", schalter(e.rekorde, (an) => { e.rekorde = an; speichern(); })),
    zeile("Franzi erzählt vom Spielen („Du warst heute 20 Minuten bei …“)", schalter(e.franzi, (an) => { e.franzi = an; speichern(); })),
    zeile("Lieblingsspiele (⭐)", lieblingsZahl),
    hilfe("Ohne eigene Auswahl zeigt die Reihe die Favoriten aus EmulationStation, sonst die meistgespielten Spiele."),
    el("h4", { text: "Konsolen und Spiele" }),
    ...systeme);
}

/** Statistik: Minuten je Tag (14 Tage), je Konsole, je Spiel (heute, 7 Tage, 30 Tage, gesamt, Starts, längste Runde). */
export function karteRetroStatistik() {
  const box = el("div", {}, hilfe("Lädt …"));
  laden().then((r) => statistik(box, r)).catch((e) => box.replaceChildren(hilfe(fehlerText(e))));
  return karte("🕹️ Retro-Spiele: Spielzeit je Spiel", box,
    hilfe("Gezählt wird, solange ein Spiel wirklich läuft (nicht die Spieleliste) – auch wenn es aus EmulationStation gestartet wurde. Die Tage bleiben 62 Tage gespeichert."));
}

function statistik(box, r) {
  if (!r.da) { box.replaceChildren(el("p", { class: "eh-hilfe", text: "RetroPie ist auf diesem Fernseher nicht eingerichtet." })); return; }
  const st = r.statistik;
  if (!st.spiele.length) { box.replaceChildren(el("p", { class: "eh-hilfe", text: "Noch keine Retro-Spielzeit gezählt. Sobald euer Kind spielt, steht hier, was und wie lange." })); return; }
  const tage = Object.entries(st.tage), hoechst = Math.max(1, ...tage.map(([, s]) => s));
  const balken = el("div", { class: "eh-balken", style: `grid-template-columns:repeat(${tage.length},1fr)` },
    ...tage.map(([tag, s]) => el("div", { title: `${tag}: ${dauer(s)}` },
      el("b", { text: s >= 60 ? String(Math.round(s / 60)) : "" }),
      el("i", { style: `height:${Math.round(s / hoechst * 100)}%` }),
      el("small", { text: `${tag.slice(8, 10)}.` }))));
  const laeuft = st.laufend ? el("p", { class: "eh-chip", text: `🎮 Läuft gerade: ${(st.spiele.find((x) => x.id === st.laufend.id) || {}).name || st.laufend.id} (${dauer(st.laufend.s)})` }) : null;
  const systeme = el("div", { class: "eh-liste" }, ...st.systeme.map((s) => el("div", { class: "eh-eintrag" },
    el("span", { style: "flex:1", text: s.name }), el("small", { class: "eh-hilfe", text: `heute ${dauer(s.heute_s)} · 7 Tage ${dauer(s.woche_s)} · 30 Tage ${dauer(s.monat_s)}` }))));
  const spiele = st.spiele.map((x) => el("div", { class: "eh-eintrag spalte" },
    el("span", {}, el("b", { text: x.name }), el("small", { class: "eh-hilfe", text: ` · ${x.system_name}${x.da ? "" : " · nicht mehr da"}` })),
    el("small", { class: "eh-hilfe", text: `heute ${dauer(x.heute_s)} · 7 Tage ${dauer(x.woche_s)} · 30 Tage ${dauer(x.monat_s)} · gesamt ${dauer(x.gesamt_s)}` }),
    el("small", { class: "eh-hilfe", text: `${x.starts}× gestartet · längste Runde ${dauer(x.laengste_s)} · zuletzt ${wann(x.zuletzt)}` })));
  box.replaceChildren(...[laeuft, el("h4", { text: "Minuten je Tag (14 Tage)" }), balken,
    el("h4", { text: "Je Konsole" }), systeme, el("h4", { text: "Je Spiel (meiste Zeit in 30 Tagen zuerst)" }),
    el("div", { class: "eh-liste" }, ...kurzliste(spiele, 8))].filter(Boolean));
}
