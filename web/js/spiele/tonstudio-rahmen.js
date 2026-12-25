/* FernsehFranzi 9 - Rahmen aller Seiten im Tonstudio: Kopf, Inhalt, Tastenhilfe, Dialoge, Texteingabe und der Weg zurück.
 *
 * Eine Seite ist eine Funktion seite(st, ich, args). Sie baut sich mit st.baue(ich, {…}) auf; kommt null zurück, ist sie schon
 * wieder verlassen (Antwort kam zu spät). ich.ende räumt auf, ich.taste(t) sieht Tasten vor dem Fokus. Beim Zurückgehen wird die
 * vorige Seite neu gebaut und der Fokus steht wieder dort, wo er war (data-merk). */
import { el, protokoll, franzi } from "../gemeinsam.js";
import { knopf, waehlbar, hilfe, seitenFokus } from "../bausteine.js";
import { ton } from "./kern.js";
import { namensTastatur } from "./huepfen-highscore.js";
import { zeichen } from "./tonstudio-bilder.js";

if (typeof document !== "undefined" && document.head && !document.querySelector('link[href="/css/tonstudio.css"]')) {
  document.head.append(el("link", { rel: "stylesheet", href: "/css/tonstudio.css" }));
}
export { zeichen };

export const datum = (iso) => (iso ? `${+iso.slice(8, 10)}.${+iso.slice(5, 7)}.` : "");
export const dauer = (s) => `${Math.floor(Math.max(0, s || 0) / 60)}:${String(Math.floor(Math.max(0, s || 0) % 60)).padStart(2, "0")}`;
export const mehrzahl = (n, eins, viele) => `${n} ${n === 1 ? eins : viele}`;

/** Kachel im Tonstudio: Zeichen, Name, Zusatz. art: "quer" oder "" */
export function kachel({ symbol, name, zusatz = "", farbe = "", ok, merk = "", erst = false, quer = false, grund = "", klasse = "", bild = null, marke = "" }) {
  const k = el("div", { class: `kachel ${quer ? "b-quer" : ""} ${bild ? "b-bild" : ""} ${grund ? "gesperrt" : ""} ${klasse}`, ...(farbe ? { style: `--farbe: ${farbe}` } : {}) },
    bild ? el("div", { class: "motiv" }, bild) : null,
    symbol ? el("div", { class: "symbol" }, zeichen(grund ? "schloss" : symbol)) : null,
    el("div", { class: "unten" }, el("div", { class: "name", text: name }), grund || zusatz ? el("div", { class: grund ? "grund" : "zusatz", text: grund || zusatz }) : null),
    marke ? el("div", { class: "kachel-hinweis", text: marke }) : null);
  if (merk) k.dataset.merk = merk;
  if (erst) k.dataset.erst = "";
  return waehlbar(k, ok, { name });
}
/** Knopf mit Zeichen davor */
export function zeichenKnopf(symbol, text, ok, klasse = "", merk = "") {
  const k = knopf("", ok, "tn-knopf " + klasse);
  k.append(zeichen(symbol), el("span", { text }));
  if (merk) k.dataset.merk = merk;
  k.setze = (s, t) => { k.replaceChildren(zeichen(s), el("span", { text: t })); };
  return k;
}
export const leer = (text, unter, sachlich) => el("div", { class: "b-leer" }, sachlich ? el("div", { class: "tn-leer-zeichen" }, zeichen("musik")) : franzi("froh"), el("p", { text }), unter ? el("p", { class: "leise", text: unter }) : null);

export function rahmen(box, api) {
  const stapel = [], tonLeise = (n) => ton(n, { laut: 0.5 });
  let jetzt = null, wurzel = null, fokus = null, dlg = null, zu = false;

  const st = {
    api, box, sachlich: false,
    gilt: (ich) => !zu && jetzt === ich,
    get offen() { return Boolean(dlg); },
    get zu() { return zu; },

    /** Rahmen einer Seite. marken: [[Zeichen, Text]], tasten: Paare für die Hilfe */
    baue(ich, { ort = "", titel, marken = [], tasten = [], klasse = "" }) {
      if (!st.gilt(ich)) return null;
      dialogZu();
      const inhalt = el("div", { class: "tn-inhalt" }), fuss = el("div", { class: "tn-fuss" }), rechts = el("div", { class: "tn-marken" });
      wurzel = el("div", { class: "b-wurzel tn " + klasse },
        el("header", { class: "tn-kopf" }, el("div", { class: "tn-titel" }, ort ? el("p", { class: "tn-ort", text: ort }) : null, el("h1", { text: titel })), rechts), inhalt, fuss);
      const s = {
        wurzel, inhalt,
        marken(liste) { rechts.replaceChildren(...liste.map(([z, t]) => el("div", { class: "b-marke" }, z ? zeichen(z) : null, el("span", { text: t })))); },
        hilfe(...paare) { fuss.replaceChildren(hilfe(...paare)); },
        titel(t) { wurzel.querySelector("h1").textContent = t; },
      };
      s.marken(marken);
      s.hilfe(...(tasten.length ? tasten : [["Pfeile", "wählen"], ["OK", "öffnen"], ["STOP", stapel.length ? "zurück" : "Startseite"]]));
      box.replaceChildren(wurzel);
      fokus = seitenFokus(wurzel, { ton: tonLeise });
      return s;
    },
    /** Fokus setzen: gemerkte Stelle, sonst data-erst, sonst das erste */
    fokus(ich, ziel = null) {
      if (!st.gilt(ich)) return;
      const f = [...wurzel.querySelectorAll("[data-f]")];
      fokus.waehle(ziel || (ich.merk && f.find((k) => k.dataset.merk === ich.merk)) || f.find((k) => "erst" in k.dataset) || f[0]);
    },
    gewaehlt: () => fokus?.jetzt(),

    async oeffne(seite, args = {}) { if (jetzt) { jetzt.merk = fokus?.jetzt()?.dataset.merk || jetzt.merk; stapel.push(jetzt); } await zeige({ seite, args, merk: "" }); },
    async ersetze(seite, args = {}) { await zeige({ seite, args, merk: "" }); },
    /** Dieselbe Seite frisch aufbauen */
    async neu(ich, args) { if (st.gilt(ich)) await zeige({ seite: ich.seite, args: args || ich.args, merk: fokus?.jetzt()?.dataset.merk || ich.merk }); },
    async zurueck() {
      if (!stapel.length) { api.schliessen(); return; }
      ton("bewegen");
      await zeige(stapel.pop());
    },
    /** Zurück zu einer Seite, die weiter unten liegt - fehlt sie, ersetzt sie die jetzige */
    async zurueckZu(seite, args) {
      const i = stapel.findIndex((x) => x.seite === seite && x.args.id === args.id);
      if (i < 0) { await st.ersetze(seite, args); return; }
      const s = stapel[i];
      stapel.length = i;
      await zeige(s);
    },
    /** Seiten unter die nächste legen, ohne sie zu zeigen (Sprung direkt hinein) */
    lege(...liste) { stapel.push(...liste.map((seite) => ({ seite, args: {}, merk: "" }))); },

    /** Dialog mit Knöpfen [{text, ok, klasse, symbol}]. STOP ruft ab(). Ein Knopf schließt den Dialog, außer ok gibt true zurück. */
    dialog({ titel, text = "", inhalt = null, knoepfe = [], ab = null, wahl = 0, klasse = "" }) {
      dialogZu();
      const reihe = el("div", { class: "tn-dialog-knoepfe" }, ...knoepfe.map((k) => {
        const tun = () => { if (k.gesperrt) { api.hinweis(k.gesperrt); ton("fehler"); return; } ton("ok"); if (k.bleibt) { k.ok?.(); return; } dialogZu(); k.ok?.(); };
        const kn = k.symbol ? zeichenKnopf(k.symbol, k.text, tun, k.klasse || "") : knopf(k.text, tun, k.klasse || "");
        return kn;
      }));
      const d = el("div", { class: "b-schleier" }, el("div", { class: "b-dialog tn-dialog " + klasse }, titel ? el("h1", { text: titel }) : null, text ? el("p", { text }) : null, inhalt, knoepfe.length ? reihe : null));
      wurzel.append(d);
      const f = seitenFokus(d, { ton: tonLeise });
      f.waehle(reihe.children[wahl] || d.querySelector("[data-f]"));
      dlg = { d, ab, taste: null, f };
      return { knoten: d, zu: () => { if (dlg?.d === d) dialogZu(); }, offen: () => dlg?.d === d, taste: (fn) => { if (dlg?.d === d) dlg.taste = fn; }, waehle: (k) => f.waehle(k) };
    },
    /** Ein Wort oder eine Zeile eingeben - Text oder null bei Abbruch. Pfeile und OK oder echte Tastatur. */
    eingabe({ titel, start = "", max = 40, vorschlaege = [], mehr = "" }) {
      return new Promise((fertig) => {
        const feld = el("div", { class: "tn-tastatur" });
        const d = st.dialog({ inhalt: feld, klasse: "tn-eingabe", ab: () => fertig(null) });
        const taste = namensTastatur(feld, { titel, start, max, mehr, vorschlaege: vorschlaege.map((v) => [v, v]),
          hinweis: "Pfeile wählen · OK nimmt den Buchstaben · STOP löscht · Fertig speichert",
          ok: (n) => { d.zu(); fertig(n); }, abbruch: () => { d.zu(); fertig(null); } });
        d.taste(taste);
      });
    },
    fehler(e) { api.hinweis(e?.message || "Das ging gerade nicht."); ton("fehler"); },

    taste(t) {
      if (dlg) {
        if (dlg.taste && dlg.taste(t)) return true;
        if (t === "Escape" || t === "Backspace") { const ab = dlg.ab; dialogZu(); ton("bewegen"); ab?.(); return true; }
        dlg.f.taste(t);
        return true;
      }
      if (!jetzt) return false;
      if (jetzt.taste?.(t)) return true;
      if (t === "Escape" || t === "Backspace") { st.zurueck(); return true; }
      return Boolean(!jetzt.ganz && fokus?.taste(t));
    },
    anhalten() { jetzt?.anhalten?.(); },
    fortsetzen() { jetzt?.fortsetzen?.(); },
    schliesse() { zu = true; ende(jetzt); jetzt = null; },
  };
  function dialogZu() { dlg?.d.remove(); dlg = null; }
  function ende(s) { const f = s?.ende; if (s) { s.ende = s.taste = s.anhalten = s.fortsetzen = null; s.ganz = false; } try { f?.(); } catch (e) { protokoll("Tonstudio: Seite schließen")(e); } }
  async function zeige(s) {
    if (jetzt !== s) ende(jetzt);
    jetzt = s;
    try { await s.seite(st, s, s.args); } catch (e) {
      protokoll("Tonstudio: Seite")(e);
      if (!st.gilt(s)) return;
      const r = st.baue(s, { titel: "Das lädt gerade nicht", tasten: [["OK", "noch einmal"], ["STOP", "zurück"]] });
      r.inhalt.append(leer((e?.status && e.message) || "Bitte gleich noch einmal versuchen.", "", true), el("div", { class: "tn-mitte" }, knopf("Noch einmal", () => st.neu(s))));
      st.fokus(s);
    }
  }
  return st;
}
