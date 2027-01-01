/* FernsehFranzi 9 (P18) - Benachrichtigungs-Center: Seitenleiste vom rechten Rand, über jeder eigenen Seite.
 *
 * Gruppen Zeit, Wecker, System, Franzi (ohne Franzi „Erinnerungen“) und Belohnungen, die mit dem Neuesten zuerst. Nachrichten von Menschen
 * stehen hier nicht, sie haben das Postfach; oben führt eine Zeile dorthin. Nichts verschwindet durch Lesen. Daten: GET /api/mitteilungen,
 * Zustand: POST /api/eingang. Wird erst beim ersten Öffnen geladen. */
import { el, hole, sende, bild, protokoll } from "./gemeinsam.js";
import { zeichen, hilfe, stoss } from "./bausteine.js";
import { ton } from "./spiele/kern.js";
import { timerZeilen, zaehlen } from "./kurzzeit.js";                /* 9.3 */

const bereit = new Promise((fertig) => {
  if (document.querySelector('link[href="/css/mitteilungen.css"]')) return fertig();
  document.head.append(el("link", { rel: "stylesheet", href: "/css/mitteilungen.css", onload: fertig, onerror: fertig }));
});
const GRUPPEN = { zeit: ["wartet", "Zeit"], wecker: ["wecker", "Wecker"], system: ["system", "System"], franzi: ["welt", "Franzi"], belohnung: ["belohnung", "Belohnungen"] };
const ZUERST = 3;                                                    /* so viele je Gruppe, der Rest auf Wunsch */
const TAGE = ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"];
function wann(iso) {
  const d = new Date(iso), jetzt = new Date(), tag = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()), her = Math.round((tag(jetzt) - tag(d)) / 864e5), uhr = iso.slice(11, 16);
  return her <= 0 ? uhr : her === 1 ? `Gestern, ${uhr}` : her < 7 ? `${TAGE[d.getDay()]}, ${uhr}` : `${iso.slice(8, 10)}.${iso.slice(5, 7)}., ${uhr}`;
}

/** oeffneZiel(app-id), darfOeffnen(app-id) -> bool, nachDraussen() räumt den Platz in start.js, hinweis(text) */
export function mitteilungen({ oeffneZiel, darfOeffnen, zu, hinweis, timer = [] }) {
  const zeit = { liste: timer, wofuer: "timer", auf: false }, zaehler = setInterval(() => zaehlen(liste), 500);
  let d = null, wahl = 0, knopfNr = 0, weg = false, laeuft = false;
  const offen = new Set(), liste = el("div", { class: "mz-liste" }), stand = el("span", { class: "mz-stand" });
  const leiste = el("aside", { class: "mz-leiste", role: "dialog", "aria-label": "Benachrichtigungen" }, el("div", { class: "mz-kopf" }, zeichen("glocke"), el("h1", { text: "Benachrichtigungen" }), stand), liste,
    hilfe(["↑ ↓", "wählen"], ["OK", "drücken"], ["STOP", "schließen"]));
  const wurzel = el("div", { id: "mitteilungen", class: "b-wurzel" }, leiste);
  wurzel.addEventListener("click", (e) => { if (e.target === wurzel) zu(); });
  liste.append(el("p", { class: "mz-leer", text: "Einen Moment …" }));
  bereit.then(() => { if (!weg) document.body.append(wurzel); });
  let punkte = [];                                                    /* Anwählbares von oben nach unten: {k, knoepfe:[{k, ok}]} */

  async function setzen(nummern, zustand) {
    if (!nummern.length) return;
    await sende("/api/eingang", { nummern, zustand });
    for (const e of d.eintraege) if (nummern.includes(e.nr)) { e.zustand = zustand; e.neu = zustand === "neu"; }
    d.benachrichtigungen = d.eintraege.filter((e) => e.neu).length;
  }
  const tue = (was) => async () => {
    if (laeuft) return;
    laeuft = true;
    try { await was(); } catch (f) { hinweis(f.message, 5000); ton("fehler"); } finally { laeuft = false; }
  };
  const knopf = (text, ok, name = "") => { const k = el("button", { class: "b-knopf mz-knopf", type: "button", tabindex: "-1" }, name ? zeichen(name) : null, el("span", { text })); return { k, ok }; };
  function punkt(k, knoepfe) {
    const p = { k, knoepfe };
    punkte.push(p);
    knoepfe.forEach((b, j) => b.k.addEventListener("click", () => { wahl = punkte.indexOf(p); knopfNr = j; b.ok(); }));
    return k;
  }
  function eintragBauen(e) {
    const knoepfe = [];
    if (e.ziel && darfOeffnen(e.ziel)) knoepfe.push(knopf("Öffnen", tue(async () => { if (e.neu) await setzen([e.nr], "gelesen").catch(protokoll("/api/eingang")); ton("ok"); oeffneZiel(e.ziel); })));
    if (e.neu) knoepfe.push(knopf("Gelesen", tue(async () => { await setzen([e.nr], "gelesen"); ton("ok"); bauen(); }), "haken"));
    const zeile = el("div", { class: "mz-knoepfe" }, ...knoepfe.map((b) => b.k));
    const k = el("div", { class: "mz-eintrag" + (e.neu ? " neu" : ""), "data-nr": e.nr }, e.symbol ? bild(e.symbol) : zeichen(GRUPPEN[e.gruppe]?.[0] || "glocke"),
      el("div", { class: "mz-text" }, el("div", { class: "mz-wer" }, el("b", { text: e.quelle || { zeit: "Fernsehzeit", belohnung: "Belohnung", system: "Fernseher", wecker: "Wecker" }[e.gruppe] || "" }), el("time", { text: wann(e.zeit) })), el("p", { text: e.lang || e.text }), knoepfe.length ? zeile : null));
    return punkt(k, knoepfe);
  }
  function bauen(halte = "") {
    const alt = halte || punkte[wahl]?.k.dataset.nr;
    punkte = [];
    const teile = [], neu = d.eintraege.filter((e) => e.neu);
    stand.textContent = neu.length ? `${neu.length} neu` : "";
    teile.push(...timerZeilen({ punkt, knopf, hinweis, z: zeit, neu: (halte2 = "") => { if (weg) return; const nr = punkte[wahl]?.k.dataset.nr; bauen(halte2 || nr); } }));
    if (d.nachrichten && darfOeffnen("spiel-nachrichten")) teile.push(punkt(el("div", { class: "mz-post" }, zeichen("post"), el("b", { text: d.nachrichten === 1 ? "Eine neue Nachricht" : `${d.nachrichten} neue Nachrichten` }), el("span", { text: "Öffnen" })), [{ k: el("i"), ok: () => { ton("ok"); oeffneZiel("spiel-nachrichten"); } }]));
    if (neu.length > 1) { const b = knopf("Alle gelesen", tue(async () => { await setzen(neu.slice(0, 100).map((e) => e.nr), "gelesen"); ton("ok"); wahl = 0; bauen("-"); }), "haken"); teile.push(punkt(el("div", { class: "mz-alle" }, b.k), [b])); }
    for (const g of [...new Set(d.eintraege.map((e) => e.gruppe))]) {                         /* die Liste kommt schon mit dem Neuesten zuerst */
      const alle = d.eintraege.filter((e) => e.gruppe === g), [name, text] = GRUPPEN[g] || ["glocke", g], ganz = offen.has(g);
      const zeigen = ganz ? alle.slice(0, 40) : alle.filter((e, i) => i < ZUERST || e.neu).slice(0, 12), rest = Math.min(alle.length, 40) - zeigen.length;
      teile.push(el("h2", { class: "mz-gruppe mz-g-" + g }, zeichen(name), el("span", { text: g === "franzi" && d.franzi === "aus" ? "Erinnerungen" : text })), ...zeigen.map(eintragBauen));
      if (rest > 0) { const b = knopf(rest === 1 ? "Eine ältere zeigen" : `${rest} ältere zeigen`, () => { offen.add(g); ton("ok"); bauen(String(alle.find((e) => !zeigen.includes(e))?.nr || "")); }); teile.push(punkt(el("div", { class: "mz-mehr" }, b.k), [b])); }
    }
    if (!d.eintraege.length) teile.push(el("div", { class: "mz-leer" }, zeichen("glocke"), el("b", { text: "Hier ist alles ruhig." })));
    const roll = liste.scrollTop;
    liste.replaceChildren(...teile);
    liste.scrollTop = roll;
    const i = punkte.findIndex((p) => p.k.dataset.nr && p.k.dataset.nr === alt);
    wahl = i >= 0 ? i : Math.max(0, Math.min(wahl, punkte.length - 1));
    knopfNr = Math.max(0, punkte[wahl]?.knoepfe.findIndex((b) => b.start) ?? 0);
    markieren();
  }
  function markieren() {
    liste.querySelectorAll(".gewaehlt, .dran").forEach((k) => k.classList.remove("gewaehlt", "dran"));
    const p = punkte[wahl];
    if (!p) return;
    p.k.classList.add("dran");
    p.knoepfe[knopfNr]?.k.classList.add("gewaehlt");
    const a = p.k.getBoundingClientRect(), b = liste.getBoundingClientRect(), rand = b.height * 0.06;
    if (wahl === 0) liste.scrollTop = 0; else if (a.top < b.top + rand) liste.scrollTop -= b.top + rand - a.top; else if (a.bottom > b.bottom - rand) liste.scrollTop += a.bottom - b.bottom + rand;
  }
  async function laden() {
    try { const neu = await hole("/api/mitteilungen"); if (weg) return; const gleich = d && JSON.stringify(neu) === JSON.stringify(d); d = neu; if (!gleich) bauen(); } catch (f) {
      if (!weg && !d) liste.replaceChildren(el("p", { class: "mz-leer", text: f.message || "Gerade geht es nicht." }));
    }
  }
  laden();
  return {
    laden,
    taste(t) {
      if (t === "Escape" || t === "Backspace") { ton("bewegen"); zu(); return; }
      const p = punkte[wahl];
      if (t === "Enter" || t === " ") { p?.knoepfe[knopfNr]?.ok(); return; }
      if (t === "ArrowUp" || t === "ArrowDown" || /^Page/.test(t)) {
        const n = Math.max(0, Math.min(punkte.length - 1, wahl + ({ ArrowUp: -1, ArrowDown: 1, PageUp: -4, PageDown: 4 })[t]));
        if (n === wahl) { if (p) stoss(p.k, 0, t === "ArrowUp" || t === "PageUp" ? -1 : 1); return ton("anschlag"); }
        wahl = n; knopfNr = Math.max(0, punkte[n].knoepfe.findIndex((b) => b.start)); ton("bewegen"); markieren(); return;
      }
      if (t === "ArrowLeft" || t === "ArrowRight") {
        const n = knopfNr + (t === "ArrowLeft" ? -1 : 1);
        if (!p?.knoepfe[n]) return ton("anschlag");
        knopfNr = n; ton("bewegen"); markieren();
      }
    },
    timer(neu) { if (JSON.stringify(neu) !== JSON.stringify(zeit.liste)) { zeit.liste = neu; if (d) bauen(); } },
    schliesse() { weg = true; clearInterval(zaehler); wurzel.remove(); },
  };
}
