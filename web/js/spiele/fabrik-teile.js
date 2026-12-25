/* FernsehFranzi 9.0.2 - Detektivfälle, Abenteuer und Quiz (Familienfabrik): gemeinsame Teile.
 * - buehne(): Seiten mit Pfeil-Fokus, Lesen in blätterbaren Seiten, Rückfragen, Vorlesen, Spielstand sichern
 * Alle Texte kommen vom Server (fabrikspiele.py) und werden nur als Text gesetzt. Aussehen: css/fabrik.css auf den Bausteinen.
 * Bewegung nur als Antwort auf eine Taste - im Leerlauf steht alles still (Pi 3). */
import { el, bild, protokoll } from "../gemeinsam.js";
import { waehlbar, knopf, hilfe, seitenFokus, zeichen } from "../bausteine.js";
import { ton } from "./kern.js";
import { stimmeAn } from "../sprache.js";
import { vorlesen, leseStopp } from "../postfach-teile.js";

/** Text aus den Spieldaten: unverändert (die Anrede für Jugendliche gilt nur für unsere eigenen Sätze) */
export function txt(tag, klasse, inhalt) { const k = el(tag, klasse ? { class: klasse } : {}); k.textContent = inhalt || ""; return k; }
export const bildWeg = (name) => "/api/kinderwelten/fabrik/bild?b=" + encodeURIComponent(name);
/** Bild aus den Spieldaten, sonst das Symbol. Lädt das Bild nicht, bleibt der Platz leer statt eines Bruchzeichens. */
export function motiv(d, klasse = "") {
  if (d?.bild) return el("img", { class: "fa-bild " + klasse, src: bildWeg(d.bild), alt: "", draggable: "false", onerror: (e) => { e.target.style.visibility = "hidden"; } });
  const k = el("span", { class: "fa-symbol " + klasse, "aria-hidden": "true" });
  k.append(bild(d?.symbol || "🔎"));
  return k;
}
export const marke = (symbol, text, name) => el("span", { class: "b-marke", title: name, "aria-label": `${name}: ${text}` }, bild(symbol), el("span", { text }));
/** Kleine Zeile auf einer Karte: offen, „neu“ oder „fertig“ mit gezeichnetem Haken statt eines Schriftzeichens */
export const zustandszeile = (art, text) => el("em", { class: art }, art === "fertig" ? zeichen("haken") : null, txt("span", "", text));
export const sterne = (n) => el("span", { class: "fa-sterne", role: "img", "aria-label": `Schwierigkeit ${n} von 3` }, ...[1, 2, 3].map((i) => el("i", { class: i <= n ? "an" : "" }, zeichen("belohnung"))));
export const kopfzeile = (titel, unter = "", ...rechts) => el("header", { class: "fa-kopf" }, el("div", { class: "fa-kopf-text" }, txt("h1", "", titel), unter ? txt("p", "", unter) : null),
  el("div", { class: "fa-marken" }, ...rechts.filter(Boolean)));
/** Knopf mit Kopfzeile, Bild und Zusatz - für Orte, Fälle, Personen und Antworten */
export function karte(klasse, ok, ...teile) { return waehlbar(el("button", { class: "fa-karte " + klasse, type: "button", tabindex: "-1" }, ...teile.filter(Boolean)), ok); }
/** Größte Schrift nehmen, mit der alles hineinpasst */
export function einpassen(knoten, groessen) {
  for (const g of groessen) { knoten.style.fontSize = g + "rem"; if (knoten.scrollHeight <= knoten.clientHeight + 1) return g; }
  return 0;
}
/** Text in Seiten teilen, gemessen am echten Kasten: erst an Absätzen, dann an Sätzen, dann an Wörtern */
export function seitenTeilen(kasten, text) {
  const passt = (t) => { kasten.textContent = t; return kasten.scrollHeight <= kasten.clientHeight + 1; };
  if (!kasten.clientHeight || passt(text)) return [text];
  const seiten = [];
  let rest = text;
  while (rest) {
    if (passt(rest)) { seiten.push(rest); break; }
    /* längster passender Anfang (Wortgrenzen), dann zurück bis zum letzten Satzende, wenn dafür genug stehen bleibt */
    const grenzen = [...rest.matchAll(/\s+/g)].map((m) => m.index);
    let a = 0, b = grenzen.length - 1, best = -1;
    while (a <= b) { const m = (a + b) >> 1; if (passt(rest.slice(0, grenzen[m]))) { best = grenzen[m]; a = m + 1; } else b = m - 1; }
    if (best < 0) { seiten.push(rest); break; }
    const stueck = rest.slice(0, best), enden = [...stueck.matchAll(/\n\s*\n|[.!?…]["“”'’]?(?=\s)/g)], satz = enden.length ? enden.at(-1).index + enden.at(-1)[0].length : 0;
    const schnitt = satz > best * 0.5 ? satz : best;
    seiten.push(rest.slice(0, schnitt).trim());
    rest = rest.slice(schnitt).trim();
  }
  return seiten;
}
const ohneSymbole = (t) => String(t || "").replace(/[\p{Extended_Pictographic}\u{FE0F}\u{200D}]/gu, "").replace(/_{2,}/g, " Strich ").replace(/[„“”"»«]/g, "");

export function buehne(box, api) {
  let seite = null, zu = false, stimme = false, kette = Promise.resolve(), gewarnt = false;
  stimmeAn().then((ja) => { stimme = ja; }).catch(() => {});
  const b = {
    api, box,
    get zu() { return zu; },
    taste: (t) => (seite ? seite.taste(t) : t !== "Escape" && t !== "Backspace"),
    schliesse() { zu = true; leseStopp(); seite?.schliesse?.(); seite = null; },
    melde: (text) => { if (!zu) api.hinweis(text); },

    /** Seite mit Pfeil-Fokus. liest = Text für die PLAY-Taste, taste = eigene Tasten zuerst, zu = Aufräumen */
    blatt(teile, { klasse = "", start = null, zurueck, beiWahl = null, taste = null, liest = null, schliesse = null } = {}) {
      leseStopp();
      seite?.schliesse?.();
      const k = el("div", { class: "fa-seite " + klasse }, ...teile.filter(Boolean)), fokus = seitenFokus(k, { ton });
      box.replaceChildren(k);
      const melde = () => beiWahl?.(fokus.jetzt());
      const erster = start || k.querySelector("[data-start]") || k.querySelector("[data-f]");
      if (erster) fokus.waehle(erster);
      melde();
      k.addEventListener("click", melde);
      seite = {
        schliesse,
        taste(t) {
          if (t === "Escape" || t === "Backspace") { ton("bewegen"); zurueck(); return true; }
          if (/^(MediaPlay|MediaPlayPause|p|P)$/.test(t)) { const s = liest?.(); if (s && stimme) vorlesen(ohneSymbole(s)); return true; }
          const hier = seite;
          if (!taste?.(t, fokus) && !fokus.taste(t)) return /^[0-9]$/.test(t);        /* 0 öffnet hier keine Sprechblase */
          if (seite === hier) melde();
          return true;
        },
      };
      return { knoten: k, fokus };
    },
    tasten: (...paare) => hilfe(...paare, ...(stimme ? [["PLAY", "vorlesen"]] : []), ["STOP", "zurück"]),

    /** Lange Texte in Seiten: ← → blättern, OK weiter. d = {marke, titel, bild, symbol, breit, text, stempel, zusatz} */
    lesen(d, weiter, { knopfText = "Weiter", zurueck = weiter } = {}) {
      const text = txt("div", "fa-text", ""), stand = el("span", { class: "fa-seitenzahl" });
      const mit = Boolean(d.bild || d.symbol), titel = d.titel ? txt("h1", "", d.titel) : null;
      let seiten = [d.text], nr = 0;
      const los = knopf(knopfText, () => { if (nr < seiten.length - 1) { nr++; zeige(); ton("ok"); } else { ton("ok"); weiter(); } });
      const zeige = () => {
        text.textContent = seiten[nr];
        stand.textContent = seiten.length > 1 ? `Seite ${nr + 1} von ${seiten.length}` : "";
        los.textContent = nr < seiten.length - 1 ? "Umblättern" : knopfText;
      };
      const { knoten } = b.blatt([
        el("div", { class: `fa-akte b-papier${mit ? (d.breit ? " mit-streifen" : " mit-bild") : ""}` },
          d.marke ? txt("span", "fa-lasche", d.marke) : null, mit ? el("div", { class: "fa-foto" }, motiv(d)) : null,
          el("div", { class: "fa-blatt" }, titel, d.stempel ? txt("span", "fa-stempel", d.stempel) : null, text, d.zusatz ? txt("p", "fa-zusatz", d.zusatz) : null)),
        el("div", { class: "fa-fuss" }, los, stand),
        b.tasten(["OK", "weiter"], ["← →", "blättern"])],
        { klasse: "fa-lesen", zurueck, liest: () => [nr ? "" : d.titel, seiten[nr]].filter(Boolean).join(". "), taste(t) {
          if (t !== "ArrowLeft" && t !== "ArrowRight" && t !== "ArrowUp" && t !== "ArrowDown") return false;
          const neu = nr + (t === "ArrowLeft" || t === "ArrowUp" ? -1 : 1);
          if (neu < 0 || neu >= seiten.length) { ton("anschlag"); return true; }
          leseStopp(); nr = neu; zeige(); ton("bewegen");
          return true;
        } });
      /* kurze Texte groß, lange in Seiten statt klein */
      const teilen = () => {
        if (!knoten.isConnected) return;
        text.textContent = d.text; einpassen(text, [4, 3.6, 3.3, 3.1]);
        seiten = seitenTeilen(text, d.text); nr = Math.min(nr, seiten.length - 1); zeige();
      };
      teilen();
      document.fonts?.ready.then(() => { if (document.fonts.status === "loaded" && knoten.isConnected && nr === 0) teilen(); });
    },
    /** Kurze Frage mit wenigen Knöpfen: knoepfe = [[Text, tun], …] */
    frage(titel, text, knoepfe, { zurueck, symbol = "", start = 0 } = {}) {
      const k = knoepfe.map(([t, tun]) => knopf(t, () => { ton("ok"); tun(); }));
      b.blatt([el("div", { class: "fa-frage b-papier" }, symbol ? motiv({ symbol }) : null, txt("h1", "", titel), text ? txt("p", "", text) : null, el("div", { class: "fa-knoepfe" }, ...k)),
        b.tasten(["← →", "wählen"], ["OK", "bestätigen"])], { klasse: "fa-mittig", zurueck, start: k[start], liest: () => `${titel}. ${text}` });
    },
    /** Laden mit klarer Fehlerseite */
    async lade(weg, zurueck) {
      try { await kette; const d = await api.hole(weg); return zu ? null : d; } catch (e) {
        protokoll(weg)(e);
        if (!zu) b.frage("Das klappt gerade nicht.", e.status ? e.message : "Der Fernseher antwortet nicht.", [["Zurück", zurueck]], { zurueck });
        return null;
      }
    },
    /** Spielstand der Reihe nach senden. Klappt es nicht, geht das Spiel weiter und sagt einmal Bescheid. */
    sichere(daten) {
      const p = kette.then(() => api.sende("/api/kinderwelten/fabrik/stand", daten)).catch((e) => {
        protokoll("Spielstand")(e);
        if (!gewarnt && !zu) { gewarnt = true; api.hinweis("Dein Spielstand konnte gerade nicht gespeichert werden."); }
        return {};
      });
      kette = p;
      return p;
    },
  };
  return b;
}
