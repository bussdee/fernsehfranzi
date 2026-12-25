/* 8.0.235: Franzis Garten - ein ruhiges Gartenspiel, das in echter Zeit weiterwächst.
   Beete bepflanzen (Samen kosten Taler), gießen, ernten (bringt Taler), Unkraut zupfen und Schnecken zur Hecke tragen.
   Eine Pflanze wächst nur, solange sie Wasser hat und keine Schnecke an ihr knabbert - sie geht nie kaputt, sie wartet nur.
   Mit Talern gibt es neue Samen, mehr Beete und Deko. Der Garten bleibt im Fernseher gespeichert (localStorage).
   DOM statt Canvas, keine Daueranimation (Pi 3): alle 5 s wird neu gerechnet und nur das Nötige neu gezeichnet.
   8.1 (A11): Jahreszeiten nach dem echten Datum (Aussehen, Saison-Samen, Saison-Bonus +50 % Taler), Gärtner-Stufen aus der
   Zahl der Ernten (neue Samen werden nach und nach frei), Ereignisse beim Wiederkommen (Regen, Igel, Vogel-Geschenk,
   Markttag), Franzis Tageswunsch, Erntebuch, neue Deko (Bienenstock: +1 Taler je Ernte). handeln() bleibt unverändert -
   Boni rechnet bonus() dazu, damit die Regeln einfach prüfbar bleiben. */
import { el, franzi, protokoll, persoenlich } from "../gemeinsam.js";
import { kopf, ton, menue, hafter, konfetti } from "./kern.js";
import { schweben, banner, erfolg } from "./spielstand.js";
import { gemalt } from "./spielgrafik.js";
import { eigeneBilder } from "./eigene-bilder.js";      /* Finale Runde: eigene Bilder der Eltern (Ordner „garten“) */

const MIN = 60000;
const SPEICHER = "ff-garten";
export const WASSER_MS = 15 * MIN;                         /* so lange reicht einmal Gießen */
export const SPALTEN = 3;
/* 8.0.240: ab 7 Beeten 4 Spalten - mit 12 Beeten und Laden passten 5 Reihen nicht auf den Fernseher */
export const spaltenFuer = (beete) => (beete > 6 ? 4 : SPALTEN);
export const BEETE_START = 6, BEETE_MAX = 12;
/* id: [Name, Frucht, Minuten je Stufe (4 Stufen bis reif), Samen-Preis, Ernte-Taler] */
export const PFLANZEN = {
  salat: ["Salat", "🥬", 1, 1, 3], karotte: ["Karotte", "🥕", 2, 2, 5], erdbeere: ["Erdbeere", "🍓", 4, 3, 8],
  tomate: ["Tomate", "🍅", 6, 4, 12], sonnenblume: ["Sonnenblume", "🌻", 10, 5, 15], kuerbis: ["Kürbis", "🎃", 20, 8, 30],
  /* 8.1: Saison-Samen - nur in ihrer Jahreszeit zu kaufen (was wächst, wächst weiter) */
  tulpe: ["Tulpe", "🌷", 3, 3, 9], kirsche: ["Kirschen", "🍒", 9, 6, 22], melone: ["Melone", "🍉", 14, 7, 28], chili: ["Chili", "🌶️", 5, 4, 13],
  apfel: ["Apfel", "🍎", 11, 6, 24], mais: ["Mais", "🌽", 7, 5, 17], zwiebel: ["Zwiebel", "🧅", 3, 2, 8], tanne: ["Tannenbäumchen", "🎄", 18, 8, 34],
};
export const DEKO = [["igel", "🦔", "Igel", 10], ["vogel", "🐦", "Vogelhaus", 15], ["frosch", "🐸", "Teich-Frosch", 20],
                     ["baum", "🌳", "Apfelbaum", 30], ["brunnen", "⛲", "Brunnen", 40], ["regenbogen", "🌈", "Regenbogen", 60],
                     ["bienen", "🐝", "Bienenstock (+1 🪙 je Ernte)", 50], ["haus", "🏡", "Gartenhaus", 80], ["schneemann", "⛄", "Schneemann", 25]];
/* 8.1: Jahreszeiten - Monat 0..11 → Saison; Saison-Pflanzen bringen +50 % Taler */
export const SAISONS = {
  fruehling: { name: "Frühling", zeichen: "🌸", samen: ["tulpe", "kirsche"], bonus: ["salat", "erdbeere", "tulpe", "kirsche"] },
  sommer: { name: "Sommer", zeichen: "☀️", samen: ["melone", "chili"], bonus: ["tomate", "sonnenblume", "melone", "chili"] },
  herbst: { name: "Herbst", zeichen: "🍂", samen: ["apfel", "mais"], bonus: ["kuerbis", "karotte", "apfel", "mais"] },
  winter: { name: "Winter", zeichen: "❄️", samen: ["zwiebel", "tanne"], bonus: ["zwiebel", "tanne", "karotte"] },
};
export const saison = (jetzt) => ["winter", "winter", "fruehling", "fruehling", "fruehling", "sommer", "sommer", "sommer", "herbst", "herbst", "herbst", "winter"][new Date(jetzt).getMonth()];
const SAISON_SAMEN = new Set(Object.values(SAISONS).flatMap((x) => x.samen));
/* 8.1: Gärtner-Stufen aus der Zahl der Ernten; jede Stufe öffnet Samen (Saison-Samen ab Stufe 2) */
export const STUFE_ERNTEN = [0, 4, 12, 25, 45, 75, 120, 180];
export const gaertnerStufe = (st) => STUFE_ERNTEN.filter((n) => (st.ernte || 0) >= n).length;
export const SAMEN_STUFE = { salat: 1, karotte: 1, erdbeere: 2, tomate: 3, sonnenblume: 4, kuerbis: 5 };
/** Darf man diese Samen jetzt kaufen? Rückgabe true oder ein Satz, warum nicht. */
export function samenFrei(st, id, jetzt) {
  if (SAISON_SAMEN.has(id)) {
    if (gaertnerStufe(st) < 2) return "ab Gärtner-Stufe 2";
    const s = SAISONS[saison(jetzt)];
    return s.samen.includes(id) || `nur im ${Object.values(SAISONS).find((x) => x.samen.includes(id)).name}`;
  }
  return gaertnerStufe(st) >= (SAMEN_STUFE[id] || 1) || `ab Gärtner-Stufe ${SAMEN_STUFE[id]}`;
}
const tagVon = (jetzt) => new Date(jetzt).toISOString().slice(0, 10);
/** Zusätzliche Taler für eine Ernte: Saison +50 %, Markttag doppelt, Bienenstock +1. */
export function bonus(st, frucht, jetzt) {
  const grund = PFLANZEN[frucht][4];
  let extra = 0;
  if (SAISONS[saison(jetzt)].bonus.includes(frucht)) extra += Math.ceil(grund / 2);
  if (st.markt?.tag === tagVon(jetzt) && st.markt.pflanze === frucht) extra += grund;
  if (st.deko.includes("bienen")) extra += 1;
  return extra;
}
/** Franzis Wunsch für heute (gleich für den ganzen Tag): {tag, pflanze, anzahl, hat, fertig} */
export function wunsch(st, jetzt) {
  const tag = tagVon(jetzt);
  if (st.wunsch?.tag === tag) return st.wunsch;
  const moeglich = Object.keys(PFLANZEN).filter((id) => samenFrei(st, id, jetzt) === true && PFLANZEN[id][2] <= 12);
  const h = [...tag].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);
  const pflanze = moeglich[h % moeglich.length] || "salat";
  st.wunsch = { tag, pflanze, anzahl: PFLANZEN[pflanze][2] <= 2 ? 3 : 2, hat: 0, fertig: false };
  return st.wunsch;
}
/** Ereignis beim Wiederkommen (mind. 60 min weg, höchstens eins je Stunde) - ändert den Garten, gibt {art, text} oder null. */
export function ereignis(st, jetzt, weg_ms, zufall = Math.random) {
  if (weg_ms < 60 * MIN || jetzt - (st.ereignis_zuletzt || 0) < 60 * MIN) return null;
  const arten = ["regen", "vogel", "markt"];
  if (st.beete.some((b) => b.schnecke)) arten.push("igel", "igel");
  const art = arten[Math.floor(zufall() * arten.length)];
  st.ereignis_zuletzt = jetzt;
  if (art === "regen") {
    for (const b of st.beete) if (b.pflanze && !reif(b)) b.wasser_bis = Math.max(b.wasser_bis, jetzt + WASSER_MS);
    return { art, text: "Es hat geregnet! 🌧️ Alle Beete sind schön nass." };
  }
  if (art === "igel") {
    const n = st.beete.filter((b) => b.schnecke).length;
    st.beete.forEach((b) => { b.schnecke = false; });
    return { art, text: `Ein Igel war zu Besuch und hat ${n} ${n === 1 ? "Schnecke" : "Schnecken"} zur Hecke gebracht! 🦔` };
  }
  if (art === "vogel") { st.taler += 3; return { art, text: "Ein Vogel hat dir drei glänzende Taler gebracht! 🐦 (+3 🪙)" }; }
  const frei = Object.keys(PFLANZEN).filter((id) => samenFrei(st, id, jetzt) === true);
  const pflanze = frei[Math.floor(zufall() * frei.length)] || "salat";
  st.markt = { tag: tagVon(jetzt), pflanze };
  return { art: "markt", text: `Heute ist Markttag! ${PFLANZEN[pflanze][1]} ${PFLANZEN[pflanze][0]} bringt doppelt so viele Taler.` };
}
const STUFEN_BILD = ["🌰", "🌱", "🌿"];
const STUFEN_NAME = ["saat", "keimling", "jungpflanze"];
const DEKO_BILD = { igel: "igel", vogel: "vogelhaus", frosch: "frosch", baum: "apfelbaum", brunnen: "brunnen", regenbogen: "regenbogen" };
const SAETZE = {
  gepflanzt: ["Ich bin gespannt, was daraus wird!", "Gut eingebuddelt!", "Jetzt noch gießen, dann wächst es."],
  gegossen: ["Plitsch, platsch – das tut gut!", "Die Pflanze sagt Danke!", "Schön nass!"],
  geerntet: ["Mmmh, das sieht lecker aus!", "Was für eine Ernte!", "Super, das kommt in den Korb!"],
  unkraut: ["Weg mit dem Unkraut!", "Zupf – geschafft!"],
  schnecke: ["Na, kleine Schnecke – ab zur Hecke mit dir!", "Die Schnecke wohnt jetzt in der Hecke. 🐌"],
};

/** Neuer Garten (alle Beete leer, 6 Taler zum Anfangen). */
export function neu(jetzt) {
  return { v: 1, taler: 6, beete: Array.from({ length: BEETE_START }, () => leer()), deko: [], ernte: 0, zuletzt: jetzt, buch: {} };
}
const leer = () => ({ pflanze: null, wachs: 0, wasser_bis: 0, unkraut: false, schnecke: false });

/** Wachsen bis jetzt: Zeit zählt nur, solange Wasser da ist und keine Schnecke knabbert. zufall() für Unkraut/Schnecken. */
export function fortschreiben(st, jetzt, zufall = Math.random) {
  const von = Math.min(st.zuletzt || jetzt, jetzt);
  const weg = jetzt - von;
  for (const b of st.beete) {
    if (b.pflanze && !b.schnecke) b.wachs += Math.max(0, Math.min(jetzt, b.wasser_bis) - von);
    if (weg >= 30 * MIN) {                                  /* länger weg: hier und da Unkraut oder eine Schnecke */
      if (!b.pflanze && !b.unkraut && zufall() < 0.35) b.unkraut = true;
      else if (b.pflanze && !reif(b) && !b.schnecke && zufall() < 0.15) b.schnecke = true;
    }
  }
  st.zuletzt = jetzt;
  return st;
}

export const stufe = (b) => (b.pflanze ? Math.min(4, Math.floor(b.wachs / (PFLANZEN[b.pflanze][2] * MIN))) : -1);
export const reif = (b) => stufe(b) >= 4;
export const durstig = (b, jetzt) => Boolean(b.pflanze) && !reif(b) && b.wasser_bis <= jetzt;
/** Minuten, bis die Pflanze reif ist (wenn sie Wasser hat), sonst null. */
export function restMinuten(b) {
  if (!b.pflanze || reif(b)) return null;
  return Math.max(1, Math.ceil((4 * PFLANZEN[b.pflanze][2] * MIN - b.wachs) / MIN));
}

/** Eine Aktion auf einem Beet - gibt {art, ...} zurück oder wirft mit einem freundlichen Satz. */
export function handeln(st, nr, jetzt, samen = null) {
  const b = st.beete[nr];
  if (!b) throw new Error("Dieses Beet gibt es nicht.");
  if (b.unkraut) { b.unkraut = false; st.taler += 1; return { art: "unkraut" }; }
  if (b.schnecke) { b.schnecke = false; return { art: "schnecke" }; }
  if (b.pflanze && reif(b)) {
    const [, , , , taler] = PFLANZEN[b.pflanze];
    const frucht = b.pflanze;
    st.beete[nr] = leer(); st.taler += taler; st.ernte += 1;
    return { art: "geerntet", frucht, taler };
  }
  if (b.pflanze) {
    if (b.wasser_bis - jetzt > WASSER_MS * 0.8) throw new Error("Das Beet ist noch ganz nass.");
    b.wasser_bis = jetzt + WASSER_MS;
    return { art: "gegossen" };
  }
  if (!samen || !PFLANZEN[samen]) throw new Error("Welche Samen?");
  const preis = PFLANZEN[samen][3];
  if (st.taler < preis) throw new Error(`Dafür brauchst du ${preis} Taler.`);
  st.taler -= preis;
  Object.assign(b, { pflanze: samen, wachs: 0, wasser_bis: 0 });
  return { art: "gepflanzt" };
}

/** Kann man gerade gar nichts mehr tun (keine Taler, nichts gepflanzt)? Dann schenkt Franzi Salat-Samen. */
export const festgefahren = (st) => st.taler < PFLANZEN.salat[3] && !st.beete.some((b) => b.pflanze || b.unkraut);

export const beetPreis = (st) => (st.beete.length >= BEETE_MAX ? null : st.beete.length * 5);

export function laden(jetzt) {
  try {
    const st = JSON.parse(localStorage.getItem(persoenlich(SPEICHER)) || "null");
    if (st && st.v === 1 && Array.isArray(st.beete)) { st.buch = st.buch && typeof st.buch === "object" ? st.buch : {}; st.deko = Array.isArray(st.deko) ? st.deko : []; return st; }
  } catch (_) { /* kaputter Speicher: neu anfangen */ }
  return neu(jetzt);
}
const speichern = (st) => localStorage.setItem(persoenlich(SPEICHER), JSON.stringify(st));
const eins = (liste) => liste[Math.floor(Math.random() * liste.length)];

export default {
  symbol: "🌻",
  oeffne(box, api) {
    gemalt(box, "natur");
    const { inhalt, punkte } = kopf(box, "Franzis Garten", "← → ↑ ↓ Beet wählen · OK pflanzen, gießen, ernten · STOP zurück");
    const h = hafter();
    const eigen = eigeneBilder("garten", () => zeige());
    const roh = laden(Date.now()), weg = Date.now() - (roh.zuletzt || Date.now());
    const st = fortschreiben(roh, Date.now());
    const jz = saison(Date.now());
    box.dataset.saison = jz;                                /* v9 P19: gemalte Wiese passend zur Jahreszeit */
    let wahl = 0, modus = null, satz = `Hallo! Schön, dass du mir im Garten hilfst. Es ist ${SAISONS[jz].name}! ${SAISONS[jz].zeichen}`, gesicht = "froh";
    const neuesEreignis = ereignis(st, Date.now(), weg);       /* 8.1: Regen, Igel, Vogel, Markttag */
    if (neuesEreignis) satz = neuesEreignis.text;
    wunsch(st, Date.now());
    if (festgefahren(st)) { st.taler += PFLANZEN.salat[3]; satz = "Hier, ich schenk dir Salat-Samen – pflanz sie ein!"; }
    speichern(st);

    const zaun = el("div", { class: "ga-deko" });           /* Deko steht am gemalten Lattenzaun */
    const raster = el("div", { class: "ga-beete" });
    const figur = el("div", { class: "ga-franzi" });
    const blase = el("div", { class: "ga-blase" });
    const info = el("div", { class: "ga-info" });
    const menueOrt = el("div", { class: "ga-menue" });
    const wunschZeile = el("div", { class: "ga-wunsch" });
    inhalt.replaceChildren(el("div", { class: "ga-wurzel ga-saison-" + jz },
      el("div", { class: "ga-links" }, el("div", { class: "ga-himmel", text: Array(7).fill(SAISONS[jz].zeichen).join(" ") }), zaun, raster),
      el("div", { class: "ga-rechts" }, blase, figur, wunschZeile, info, menueOrt)));

    const LADEN = () => st.beete.length;                    /* letzter Platz im Raster = Laden */
    function beetKnoten(b, i, jetzt) {
      const s = stufe(b);
      const bild = !b.pflanze ? "" : s >= 3 ? PFLANZEN[b.pflanze][1] : STUFEN_BILD[s];
      const bildName = !b.pflanze ? "" : s >= 3 ? b.pflanze : STUFEN_NAME[s];
      return el("div", { class: "ga-beet" + (i === wahl ? " gewaehlt" : "") + (b.pflanze && b.wasser_bis > jetzt ? " nass" : "") +
                         (s === 3 ? " fast" : "") + (s >= 4 ? " reif" : "") },
        el("span", { class: "ga-pflanze" }, b.unkraut && !b.pflanze ? eigen.knoten("unkraut", "🌾") : eigen.knoten(bildName, bild)),
        b.schnecke ? el("span", { class: "ga-extra" }, eigen.knoten("schnecke", "🐌")) : null,
        durstig(b, jetzt) ? el("span", { class: "ga-durst", text: "💧?" }) : null,
        s >= 4 ? el("span", { class: "ga-funkeln" }, eigen.knoten("funkeln", "✨")) : null);
    }
    function infoText(jetzt) {
      if (wahl === LADEN()) return "🛒 Laden: Samen gibt es direkt am Beet – hier Deko und neue Beete.";
      const b = st.beete[wahl];
      if (b.unkraut) return "🌾 Unkraut – OK zupft es (1 Taler).";
      if (b.schnecke) return "🐌 Eine Schnecke knabbert! OK trägt sie zur Hecke.";
      if (!b.pflanze) return "Leeres Beet – OK: Samen aussuchen.";
      const [name, frucht] = PFLANZEN[b.pflanze];
      if (reif(b)) return `${frucht} ${name} ist reif – OK: ernten!`;
      const rest = restMinuten(b);
      return durstig(b, jetzt) ? `${frucht} ${name} hat Durst – OK: gießen. (noch ${rest} min Wachsen)`
        : `${frucht} ${name} wächst – noch etwa ${rest} min, solange sie Wasser hat.`;
    }
    function zeige() {
      const jetzt = Date.now();
      fortschreiben(st, jetzt);
      raster.dataset.spalten = String(spaltenFuer(st.beete.length));
      raster.replaceChildren(...st.beete.map((b, i) => beetKnoten(b, i, jetzt)),
        el("div", { class: "ga-beet ga-laden" + (wahl === LADEN() ? " gewaehlt" : "") }, el("span", { class: "ga-pflanze" }, eigen.knoten("laden", "🛒"))));
      zaun.replaceChildren(...st.deko.map((id) => el("span", { title: (DEKO.find((d) => d[0] === id) || [])[2] || "" },
        eigen.knoten(DEKO_BILD[id] || "", (DEKO.find((d) => d[0] === id) || [, "❔"])[1]))));
      if (figur.dataset.gesicht !== gesicht) { figur.dataset.gesicht = gesicht; figur.replaceChildren(franzi(gesicht, "ga-figur")); }
      blase.textContent = satz;
      info.textContent = infoText(jetzt);
      punkte.textContent = `🪙 ${st.taler}  🧺 ${st.ernte}  🌱 Stufe ${gaertnerStufe(st)}  ${SAISONS[jz].zeichen} ${SAISONS[jz].name}`;
      const w = wunsch(st, jetzt);
      wunschZeile.textContent = w.fertig ? `💛 Franzis Wunsch für heute ist erfüllt – danke!`
        : `💭 Franzi wünscht sich heute: ${w.anzahl}× ${PFLANZEN[w.pflanze][1]} ${PFLANZEN[w.pflanze][0]} (${w.hat}/${w.anzahl})`;
      wunschZeile.classList.toggle("fertig", w.fertig);
      speichern(st);
    }
    function sag(text, g = "froh") { satz = text; gesicht = g; }

    function samenMenue() {
      menueOrt.replaceChildren();
      const jetzt = Date.now(), zeigen = Object.keys(PFLANZEN).filter((id) => !SAISON_SAMEN.has(id) || SAISONS[jz].samen.includes(id));
      const eintraege = zeigen.map((id) => {
        const [name, frucht, min, preis] = PFLANZEN[id], frei = samenFrei(st, id, jetzt);
        return { text: frei === true ? `${frucht} ${name} ${preis}🪙 ${4 * min}′${SAISONS[jz].bonus.includes(id) ? " ⭐" : ""}` : `🔒 ${name}`,
                 zu: frei !== true, aktion: () => (frei === true ? tun(id) : (sag(`${frucht} ${name} gibt es ${frei}.`, "staunen"), ton("fehler"), zeige())) };
      });
      modus = menue(menueOrt, [...eintraege, { text: "‹ Zurück", aktion: schliesseMenue }]);
      modus.knoepfe.forEach((k, i) => { if (eintraege[i]?.zu) k.classList.add("sp-zu"); });
    }
    function ladenMenue() {
      menueOrt.replaceChildren();
      const preis = beetPreis(st);
      modus = menue(menueOrt, [
        ...(preis ? [{ text: `🟫 Neues Beet · ${preis} 🪙`, aktion: () => kaufen("beet", preis) }] : []),
        ...DEKO.filter(([id]) => !st.deko.includes(id)).map(([id, s, name, p]) => ({ text: `${s} ${name} · ${p} 🪙`, aktion: () => kaufen(id, p) })),
        { text: "📖 Erntebuch", aktion: erntebuch },
        { text: "‹ Zurück", aktion: schliesseMenue }]);
    }
    /* 8.1: Erntebuch - jede Frucht, die schon geerntet wurde, mit Anzahl; unbekannte als ❔ */
    function erntebuch() {
      menueOrt.replaceChildren(el("div", { class: "ga-buch" }, ...Object.entries(PFLANZEN).map(([id, [name, frucht]]) =>
        el("div", { class: "ga-buch-eintrag" + (st.buch[id] ? "" : " leer") }, el("span", { class: "ga-buch-bild", text: st.buch[id] ? frucht : "❔" }),
          el("span", { text: st.buch[id] ? `${name} ×${st.buch[id]}` : "noch nicht" })))));
      modus = menue(menueOrt, [{ text: "‹ Zurück", aktion: ladenMenue }]);
    }
    function schliesseMenue() { modus = null; menueOrt.replaceChildren(); zeige(); }
    function kaufen(was, preis) {
      if (st.taler < preis) { sag(`Dafür brauchen wir ${preis} Taler – erst noch ernten!`, "staunen"); ton("fehler"); schliesseMenue(); return; }
      st.taler -= preis;
      if (was === "beet") { st.beete.push(leer()); sag("Ein neues Beet – noch mehr Platz für Gemüse!", "jubel"); }
      else { st.deko.push(was); sag("Oh, wie schön! Das kommt an den Zaun. 💛", "verliebt"); }
      ton("sieg"); schliesseMenue();
    }
    function tun(samen = null) {
      const jetzt = Date.now();
      fortschreiben(st, jetzt);
      try {
        const e = handeln(st, wahl, jetzt, samen);
        let plus = e.taler || 0;
        if (e.art === "geerntet") { const extra = bonus(st, e.frucht, jetzt); st.taler += extra; plus += extra; }
        sag(eins(SAETZE[e.art]) + (e.art === "geerntet" ? ` (+${plus} 🪙)` : ""), e.art === "geerntet" ? "jubel" : "froh");
        ton(e.art === "geerntet" ? "sieg" : e.art === "gegossen" ? "punkt" : "ok");
        if (e.art === "geerntet") geerntet(e.frucht, plus, jetzt);
        else if (e.art === "gegossen") schweben(box, "💧", raster.children[wahl]);
      } catch (fehler) { sag(fehler.message, "staunen"); ton("fehler"); }
      modus = null; menueOrt.replaceChildren();
      if (festgefahren(st)) { st.taler += PFLANZEN.salat[3]; sag("Keine Taler mehr? Hier – Salat-Samen von mir! 🥬", "verliebt"); }
      zeige();
    }

    function geerntet(frucht, plus, jetzt) {
      api.sende("/api/erfolg", { art: "garten", wert: st.ernte }).catch(protokoll("/api/erfolg"));
      schweben(box, `${PFLANZEN[frucht][1]} +${plus} 🪙`, raster.children[wahl], "gold");
      const neuInBuch = !st.buch[frucht];
      st.buch[frucht] = (st.buch[frucht] || 0) + 1;
      if (neuInBuch && st.ernte > 1) banner(box, `📖 Neu im Erntebuch: ${PFLANZEN[frucht][1]} ${PFLANZEN[frucht][0]}!`, "info");
      const w = wunsch(st, jetzt);
      if (!w.fertig && w.pflanze === frucht && ++w.hat >= w.anzahl) {
        w.fertig = true; st.taler += 10; konfetti(box);
        sag(`Juhu, mein Wunsch ist erfüllt! Hier sind 10 Taler für dich! 💛`, "verliebt");
        banner(box, "💛 Franzis Wunsch erfüllt: +10 🪙");
      }
      const stufeNeu = gaertnerStufe(st);
      if (STUFE_ERNTEN[stufeNeu - 1] === st.ernte && stufeNeu > 1) {
        const neu = Object.keys(SAMEN_STUFE).filter((id) => SAMEN_STUFE[id] === stufeNeu).map((id) => PFLANZEN[id][1] + " " + PFLANZEN[id][0]);
        if (stufeNeu === 2) neu.push("Saison-Samen");
        banner(box, `🌱 Gärtner-Stufe ${stufeNeu}!${neu.length ? " Neu: " + neu.join(", ") : ""}`, "frei");
        konfetti(box);
        erfolg(api, "garten-stufe", stufeNeu);
      } else if (st.ernte % 25 === 0) konfetti(box);
    }

    zeige();
    h.intervall(() => { if (!document.hidden && !modus) zeige(); }, 5000);
    h.weg(() => { fortschreiben(st, Date.now()); speichern(st); });

    return {
      taste(t) {
        if (modus) {
          if (t === "Escape" || t === "Backspace") { schliesseMenue(); return true; }
          return modus.taste(t);
        }
        const anzahl = st.beete.length + 1;
        const sp = spaltenFuer(st.beete.length);
        const d = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -sp, ArrowDown: sp }[t];
        if (d) {
          const neu_ = wahl + d;
          if (neu_ >= 0 && neu_ < anzahl) { wahl = neu_; ton("bewegen"); }
          else if (t === "ArrowDown") { wahl = anzahl - 1; ton("bewegen"); }
          zeige();
          return true;
        }
        if (t === "Enter" || t === " ") {
          if (wahl === LADEN()) { ladenMenue(); return true; }
          const b = st.beete[wahl];
          if (!b.pflanze && !b.unkraut) samenMenue(); else tun();
          return true;
        }
        return false;
      },
      schliesse() { h.alles(); },
    };
  },
};
