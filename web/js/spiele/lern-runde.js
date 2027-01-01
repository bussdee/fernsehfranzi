/* FernsehFranzi 9 - Lernort: eine Runde von der ersten Aufgabe bis zur Belohnung. Der Server führt Buch (lernen.py): Jede Antwort ist
 * sofort gespeichert, STOP mitten in der Runde verliert nichts. o = {box, api, u: Übersicht, zurueck(), nochmal(), truhe()} */
import { el, franzi, bild, protokoll } from "../gemeinsam.js";
import { knopf, hilfe, seitenFokus } from "../bausteine.js";
import { ton, konfetti } from "./kern.js";
import { sage, verstumme, stimmeAn, stimmeVorab } from "../sprache.js";
import { sprichEnglisch, stoppeEnglisch } from "./englisch.js";
import { fachZeichen, aufgabenBild, haken } from "./lern-bilder.js";
import { druckFrage, druckStand } from "./druckblatt.js";      /* 9.1: Urkunde gleich beim Abzeichen drucken */
import { baue, loesungText } from "./lern-aufgaben.js";

const LOB = ["Richtig!", "Stimmt genau!", "Sehr gut!", "Genau so!", "Klasse!", "Ja, richtig!"], TROST = ["Fast!", "Noch nicht ganz.", "Knapp daneben.", "Das üben wir noch."];
const WOFUER = { karte: "Wiederholung", wied: "Üben", neu: "Neu für dich", knobel: "Knobelei", nochmal: "Noch einmal", familie: "Extra für dich" };
const HILFE = {
  wahl: ["← → ↑ ↓", "wählen"], zahl: ["0–9", "oder Tastenfeld"], strahl: ["← →", "Zeiger schieben"], uhr: ["↑ ↓", "Zeiger drehen"], finden: ["← → ↑ ↓", "Wort suchen"],
  ordnen: ["OK", "nächstes Teil legen"], legen: ["OK", "Buchstaben legen"], paare: ["OK", "Partner wählen"], sortieren: ["← →", "Korb wählen"], tippen: ["Tastatur", "Text abschreiben"] };
const zufall = (l) => l[Math.floor(Math.random() * l.length)];
/** Sätze für das Vorlesen: ohne Emojis, Lücken hörbar */
const sprechbar = (t) => t.replace(/[\p{Extended_Pictographic}\u{FE0F}]/gu, "").replace(/_+|…/g, " hm ").replace(/ [×·] /g, " mal ").replace(/ : (?=\d)/g, " geteilt durch ").replace(/ − /g, " minus ").replace(/\s+/g, " ").trim();

export function runde(o, stand) {
  const { box, api, u } = o, ruhig = u.aelter, wurzel = el("div", { class: "lo-seite lo-runde" + (ruhig ? "" : " szene") });
  let fokus = seitenFokus(wurzel, { ton }), a = null, auf = null, seit = 0, phase = "", ereignisse = [], zu = false, stimme = false, gelesen = "", ohne = false, frage = null;
  const waehle = (k) => { if (!k) return; fokus.waehle(k); k.__gewaehlt?.(); };

  /* ------------------------------------------------ Vorlesen und Ton */
  async function sprich(vonHand = false) {
    verstumme(); stoppeEnglisch();
    const jetzt = a;
    if (phase === "text") { if (stimme) for (const z of [a.text.titel, ...a.text.zeilen]) { if (zu || phase !== "text" || a !== jetzt) return; await sage(z); } return; }
    if (!a.ton && !(stimme && (u.vorlesen || vonHand))) return;
    if (stimme && (u.vorlesen || vonHand) && a.fach !== "englisch") { await sage(sprechbar(a.frage)); if (zu || a !== jetzt || phase !== "frage") return; }
    if (!a.ton) return;
    const [sp, ...t] = a.ton.split(":"), text = t.join(":");
    const ok = sp === "en" ? await sprichEnglisch(text) : await sage(text);
    if (!ok && !zu && a === jetzt && phase === "frage" && !a.bild && !ohne) zeigeKurz(text);
  }
  /* Ohne Stimme darf niemand raten müssen: Das Wort steht kurz da, dann schreibt man es aus dem Kopf. */
  function zeigeKurz(text) {
    ohne = true;
    const k = wurzel.querySelector(".lr-merk");
    if (!k) return;
    k.textContent = a.nur_ton || a.art === "wahl" ? text : `Merk dir: ${text}`;
    if (a.art !== "wahl") setTimeout(() => { if (k.isConnected && phase === "frage") k.textContent = "Und jetzt aus dem Kopf!"; }, 4500);
  }

  /* ------------------------------------------------ Rahmen */
  function kopf() {
    const punkte = el("div", { class: "lr-weg", "aria-label": `Aufgabe ${stand.pos + 1} von ${stand.gesamt}` });
    for (let i = 0; i < stand.gesamt; i++) punkte.append(el("i", { class: i < stand.pos ? (stand.erg[i] ? "gut" : "ueben") : i === stand.pos ? "jetzt" : "" }));
    return el("div", { class: "lr-kopf" }, fachZeichen(a.fach), el("div", { class: "lr-name" }, el("b", { text: a.name }), el("span", { text: a.knobel ? WOFUER.knobel : WOFUER[a.wofuer] || "" })),
      punkte, el("span", { class: "lr-nr", text: `${stand.pos + 1} / ${stand.gesamt}` }));
  }
  const textBlatt = () => el("div", { class: "lr-text" }, el("h2", { text: a.text.titel }), ...a.text.zeilen.map((z) => el("p", { text: z })));

  function zeigeText() {
    phase = "text"; gelesen = a.text.id;
    const los = knopf("Fertig gelesen", () => zeigeFrage());
    wurzel.replaceChildren(kopf(), el("div", { class: "lr-lesen" }, textBlatt()), el("div", { class: "lr-fuss" }, los, stimme ? knopf("Vorlesen", () => sprich(true)) : null),
      hilfe(["OK", "weiter zu den Fragen"], ["STOP", "Pause"]));
    waehle(los);
    if (u.vorlesen) sprich();
  }

  function zeige() {
    a = stand.aufgabe; ohne = false;
    if (!a) return ende();
    if (a.text && a.text.id !== gelesen) return zeigeText();
    return zeigeFrage();
  }

  function zeigeFrage() {
    phase = "frage"; seit = performance.now();
    auf = baue(a, { antworte, waehle, ton });
    const hoeren = a.ton || stimme ? knopf(a.ton && a.fach === "englisch" ? "Noch mal hören" : "Vorlesen", () => sprich(true), "leise-knopf") : null;
    wurzel.replaceChildren(kopf(),
      el("div", { class: "lr-mitte" + (a.text ? " mit-text" : "") }, a.text ? textBlatt() : null,
        el("div", { class: "lr-aufgabe", "data-art": a.art }, el("h1", { class: a.frage.length > 60 ? "lang" : "", text: a.frage }), a.bild ? aufgabenBild(a.bild) : null, a.ton && !a.bild ? el("div", { class: "lr-merk", text: a.nur_ton ? "Hör gut zu!" : "" }) : null, auf.knoten)),
      el("div", { class: "lr-fuss" }, hoeren, knopf(a.art === "tippen" ? "Überspringen" : "Zeig es mir", () => antworte(null), "leise-knopf")),
      hilfe(HILFE[a.art] || HILFE.wahl, ...((HILFE[a.art] || HILFE.wahl)[0] === "OK" || a.art === "tippen" ? [] : [["OK", "antworten"]]), ...(hoeren ? [["PLAY", "anhören"]] : []), ["STOP", "Pause"]));
    waehle(auf.start);
    sprich();
  }

  /* ------------------------------------------------ Antwort und Rückmeldung */
  async function antworte(wert) {
    if (phase !== "frage") return;
    phase = "wartet"; verstumme(); stoppeEnglisch();
    let erg;
    try { erg = await api.sende("/api/lernen/antwort", { runde: stand.runde, pos: stand.pos, antwort: wert, sekunden: Math.round((performance.now() - seit) / 1000) }); } catch (e) {
      if (zu) return;
      phase = "frage"; api.hinweis(e.status ? e.message : "Gerade keine Verbindung. Bitte noch einmal OK drücken."); ton("fehler");
      if (e.status === 400) o.zurueck();                      /* Runde inzwischen vorbei (zweiter Bildschirm) */
      return;
    }
    if (zu) return;
    phase = "antwort"; ereignisse.push(...erg.ereignisse);
    auf.zeige(erg.loesung, wert);
    wurzel.querySelectorAll("[data-f]").forEach((k) => { k.removeAttribute("data-f"); k.classList.remove("gewaehlt"); });
    wurzel.querySelectorAll(".lr-weg i")[stand.pos]?.classList.replace("jetzt", erg.richtig ? "gut" : "ueben");
    const l = erg.richtig ? "" : loesungText(a, erg.loesung), sitzt = erg.ereignisse.find((e) => e.art === "gekonnt") || erg.ereignisse.find((e) => e.art !== "tag");
    const weiter = knopf("Weiter", () => { verstumme(); stoppeEnglisch(); stand = erg.weiter; zeige(); });
    const uebersprungen = wert === null && a.art === "tippen";
    const titel = uebersprungen ? "Übersprungen" : erg.richtig ? (ruhig ? "Richtig" : zufall(LOB)) : wert === null ? "So geht es:" : ruhig ? "Nicht ganz" : zufall(TROST);
    const satz = [l ? `Richtig ist: ${l}` : "", uebersprungen ? "" : erg.erklaerung].filter(Boolean);
    const panel = el("div", { class: "lr-rueck " + (erg.richtig ? "gut" : "ueben") }, u.franzi ? franzi(erg.richtig ? "jubel" : "froh", "lr-franzi") : el("span", { class: "lr-haken" }, erg.richtig ? haken() : "!"),
      el("div", { class: "lr-satz" }, el("b", { text: titel }), ...satz.map((t) => el("p", { text: t })), sitzt ? el("p", { class: "sitzt", text: meldung(sitzt) }) : null), weiter);
    wurzel.querySelector(".lr-fuss").replaceWith(panel);
    wurzel.querySelector(".b-hilfe").replaceWith(hilfe(["OK", "weiter"], ["STOP", "Pause"]));
    waehle(weiter);
    ton(erg.richtig ? "sieg" : "fehler");
    if (erg.weiter.aufgabe && stimme && u.vorlesen) stimmeVorab([sprechbar(erg.weiter.aufgabe.frage)]);
    if (erg.sprich) await sprichEnglisch(erg.sprich);
    else if (u.vorlesen && stimme && !erg.richtig && a.fach !== "englisch") await sage(sprechbar([titel, ...satz].join(" ")));
  }
  const meldung = (e) => e.art === "gekonnt" ? `„${e.name}“ kannst du jetzt richtig gut!` : e.art === "wieder" ? `„${e.name}“ sitzt wieder!` : `„${e.name}“ sitzt heute! Tag ${e.mal} von ${e.ziel}.`;

  /* ------------------------------------------------ Ergebnis */
  async function ende() {
    phase = "ende";
    let d;
    try { d = await api.sende("/api/lernen/ende", { runde: stand.runde }); } catch (e) { protokoll("/api/lernen/ende")(e); api.hinweis(e.message); return o.zurueck(); }
    if (zu) return undefined;
    ereignisse.push(...d.ereignisse);
    const dia = ereignisse.reduce((n, e) => n + (e.diamanten || 0), 0), quote = d.gesamt ? d.richtig / d.gesamt : 0;
    const karte = (symbol, titel, text, mehr = "") => el("div", { class: "le-karte " + mehr }, bild(symbol), el("div", {}, el("b", { text: titel }), el("span", { text })));
    const gekonnt = ereignisse.filter((e) => e.art === "gekonnt"), karten = [];
    const mitDruck = gekonnt.length > 0 && (await druckStand(api)).aktiv;
    if (zu) return undefined;
    for (const e of gekonnt) karten.push(karte("🏅", e.name, mitDruck ? "Neues Abzeichen mit Urkunde!" : "Neues Abzeichen! Die Urkunde gibt es bei Mama und Papa.", "gold"), e.geschenk && karte("🎁", e.geschenk, "Neu für Franzis Wohnung", "gold"));
    for (const e of ereignisse.filter((x) => (x.art === "sitzt" && !gekonnt.some((g) => g.sid === x.sid)) || x.art === "wieder")) karten.push(karte("🎯", e.name, e.art === "wieder" ? "Sitzt wieder!" : `Sitzt heute. Tag ${e.mal} von ${e.ziel}`));
    if (dia) karten.unshift(karte("💎", dia === 1 ? "1 Diamant" : `${dia} Diamanten`, "Für deinen Fortschritt", "gold"));
    if (d.zurueck) karten.push(karte("🔁", d.zurueck === 1 ? "1 Fehler ausgebügelt" : `${d.zurueck} Fehler ausgebügelt`, "Beim zweiten Mal richtig"));
    if (d.art === "tag" && d.serie.tage > 1) karten.push(karte("📅", `${d.serie.tage} Lerntage am Stück`, d.serie.joker === 1 ? "Noch 1 Joker in diesem Monat" : `Noch ${d.serie.joker} Joker in diesem Monat`));
    if (d.sticker.length) karten.push(karte("⭐", "Neuer Sticker", "Schau in dein Stickeralbum"));
    const titel = d.art === "tag" ? "Tagesrunde geschafft!" : quote >= .8 ? "Richtig stark!" : "Gut geübt!";
    const bereit = d.truhe === "bereit" && o.truhe;
    const fertig = knopf("Fertig", o.zurueck), los = bereit ? knopf("Schatztruhe öffnen", o.truhe) : knopf("Noch eine Runde", () => o.nochmal(d));
    /* 9.1: der Drucker läuft täglich - die Urkunde ist der erste, große Knopf (bei mehreren Abzeichen eine nach der anderen) */
    const offen = mitDruck ? [...gekonnt] : [], druckText = () => (gekonnt.length > 1 ? `Urkunde „${offen[0].name}“ drucken` : "Urkunde ausdrucken");
    const drucken = offen.length ? knopf("🖨️ " + druckText(), async () => {
      const e = offen[0];
      if (!e || frage) return;
      try {
        const f = druckFrage(wurzel, api, { art: "urkunde", titel: "Urkunde: " + e.name, urkunde: await api.hole("/api/lernen/urkunde?sid=" + encodeURIComponent(e.sid)) }, (gefragt) => {
          frage = null;
          if (!gefragt) return;
          offen.shift();
          if (offen.length) { drucken.textContent = "🖨️ " + druckText(); return; }
          drucken.replaceWith(el("div", { class: "le-gefragt", text: "✅ Mama und Papa wissen Bescheid" })); waehle(bereit ? los : fertig);
        });
        frage = f;
      } catch (x) { api.hinweis(x.message, 5000); ton("fehler"); }
    }) : null;
    drucken?.classList.add("le-druck");
    const w = d.woche;
    wurzel.classList.remove("szene"); wurzel.classList.add("lo-ende");
    wurzel.replaceChildren(
      el("div", { class: "le-oben" }, u.franzi ? franzi(quote >= .5 ? "jubel" : "froh", "le-franzi") : null,
        el("div", {}, el("h1", { text: titel }), ruhig ? null : el("div", { class: "le-sterne", role: "img", "aria-label": `${d.sterne} von 3 Sternen` }, ...[1, 2, 3].map((i) => el("span", { class: i <= d.sterne ? "an" : "", style: `--i: ${i}` }, bild("⭐")))),
          el("p", { text: `${d.richtig} von ${d.gesamt} beim ersten Mal richtig` + (d.sekunden >= 60 ? ` · ${Math.round(d.sekunden / 60)} Minuten` : "") }))),
      el("div", { class: "le-karten" }, ...karten.filter(Boolean).slice(0, 6)),
      el("div", { class: "le-woche" }, el("span", { text: `Deine Woche: ${w.fertig} von ${w.ziel} Tagen` }), wochenPunkte(w)),
      el("div", { class: "lr-fuss" }, drucken, bereit ? los : fertig, bereit ? fertig : los), hilfe(["← →", "wählen"], ["OK", "los"]));
    waehle(drucken || (bereit ? los : fertig));
    if (!ruhig && (quote >= .8 || gekonnt.length || d.art === "tag") && document.documentElement.dataset.animation !== "aus") feier(wurzel, u.franzi);
    ton("sieg");
    if (u.vorlesen && stimme) sage(titel);
    return undefined;
  }

  box.replaceChildren(wurzel);
  stimmeAn().then((an) => { stimme = an; }).catch(() => {}).finally(() => { if (!zu) zeige(); });
  return {
    taste(t) {
      if (frage) return frage.taste(t);
      if (t === "Escape") { if (phase === "ende") o.zurueck(); else { ton("bewegen"); api.hinweis(`Pause. Aufgabe ${stand.pos + 1} von ${stand.gesamt} wartet auf dich.`); o.zurueck(); } return true; }
      if (phase === "wartet" || phase === "") return true;
      const k = fokus.jetzt();
      if (phase === "frage") {
        if (auf.taste(t)) return true;
        if (k?.isConnected && k.__taste?.(t)) return true;
        if (/^(MediaPlay|MediaPlayPause|p|P)$/.test(t)) { sprich(true); return true; }
      }
      if (/^\d$/.test(t) && t !== "0") return true;
      if (fokus.taste(t)) { const neu = fokus.jetzt(); if (neu !== k) neu?.__gewaehlt?.(); return true; }
      if (t === "Backspace") { o.zurueck(); return true; }
      return false;
    },
    schliesse() { zu = true; frage?.schliesse(); verstumme(); stoppeEnglisch(); },
  };
}

const TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
export const wochenPunkte = (w) => el("div", { class: "lo-tage" }, ...w.tage.map((t, i) => el("div", { class: (t.fertig ? "fertig" : t.n ? "etwas" : "") + (t.heute ? " heute" : "") }, el("i", {}, t.fertig ? haken() : null), el("span", { text: TAGE[i] }))));
/** Konfetti; Franzi jubelt nur mit, wenn die Person sie eingeschaltet hat */
export function feier(wurzel, mitFranzi) { konfetti(wurzel); if (!mitFranzi) wurzel.querySelector(".franzi-konfetti")?.remove(); }
