/* FernsehFranzi 9 - die Startseite: was auf „Zuhause“, in einem Bereich und in Franzis Welt steht und wie die Pfeile laufen.
 *
 * Aufbau je Oberfläche (Aussehen in css/bausteine.css, Anordnung in css/startseite.css):
 *   Klar               Weitermachen · Lieblinge · Heute · Bereiche
 *   Studio, Kino, …    Seitenspalte (studio.js) neben Weitermachen · Lieblinge · Bereiche
 *   Konsole            Lieblinge · Weitermachen · Bereiche, ohne Spalte
 *   Franzis Welt       eigene Szene (welt.js) statt Reihen
 *
 * Drei Fokuszonen: Kopf (↑ aus der obersten Reihe), Seitenspalte (← bzw. → am Rand) und die Reihen. zustand.reihen ist
 * eine Liste von Zeilen, jede Zeile eine Liste von {daten, knoten, taste}; .abschnitt ist ihr Kasten, .gruppe sind alle
 * Kacheln desselben Kastens (Ziffern gelten für die ganze Gruppe). */
import { sachlich, SACHLICHE_TEXTE } from "./jugend.js";
import { el, bild, franzi, hole, protokoll, BEREICHE, bereichVon } from "./gemeinsam.js";
import { ton } from "./spiele/kern.js";
import { zeichen, waehlbar, sichtbar, untereinander, stoss, seitenFokus } from "./bausteine.js";
import { retroReihen, systemReihen, RETRO_FARBE } from "./retro.js";
import { bibliothek } from "./spielebibliothek.js";
import { weltSeite, wohnungSeite } from "./welt.js";

export const SYMBOLE = { video: "▶️", film: "🎬", spiel: "🕹️", haus: "🏠", buch: "📚", lernen: "🎓", musik: "🎵",
                         malen: "🎨", web: "🌐", stern: "⭐", mond: "🌙", tier: "🐾", ball: "⚽", kiste: "🧰" };   /* 8.0.219: kiste */
export const FARBEN = { "spiel-memory": "#8a3b8a", "spiel-vier": "#2456a6", "spiel-puzzle": "#7a4fb3", "spiel-garten": "#4f9a3a", "spiel-keks": "#a8642a",
  "spiel-malen": "#6d3fa8", "spiel-musikstudio": "#7a3fb0", "spiel-bassabenteuer": "#b8452a", "spiel-lernen": "#00897b", "spiel-handys": "#2f5fa8",
  "spiel-fotoalbum": "#2f7a8d", "spiel-karaoke": "#a8326b", "spiel-wecker": "#d0782a", "spiel-kalender": "#2f8f7a", "spiel-nachrichten": "#c99a1e",
  "spiel-gestalten": "#8a4fc2", "spiel-wetter": "#2f86c9", "spiel-schule": "#3a7d44", "spiel-kinderwelten": "#e07b1a", "spiel-radar": "#1d4e89", "spiel-detektiv": "#7a5230",
  "spiel-news": "#6b4fb3", "spiel-meintag": "#e0a020", "spiel-labyrinth": "#6b5a2f", "spiel-huepfen": "#3f9a4f", "spiel-hilfe": "#c62f3e",
  "spiel-franzi": "#ff7a59", "spiel-konto": "#2f7a5e", "spiel-shop": "#c2413a", "spiel-browser": "#2f6db5", "spiel-aufgaben": "#e0a020", "spiel-lieder": "#c2477a",
  "spiel-zauberstift": "#7a4fc2", "spiel-insel": "#1f7fa8", "spiel-tierrettung": "#4f8a3a", "spiel-atelier": "#c2477a", "spiel-schatzkiste": "#a8542f", "spiel-fit": "#2f8a5a", "archiv-video": "#b23a3a", "archiv-musik": "#a8326b", "gute-nacht": "#2b2f6b", "retro": "#4a2b6b" };
const SPERR_SYMBOL = { laune: "🐾", lernen: "📚", zeit: "⏳", nacht: "🌙", schule: "🏫", sperrzeit: "🚫", eltern: "🔒", uhr: "🕐" };
const SPERR_KURZ = { laune: "Franzi", lernen: "erst lernen", zeit: "Zeit um", nacht: "Nachtruhe", schule: "Schulzeit", sperrzeit: "Sperrzeit", eltern: "gesperrt", uhr: "gleich" };
const DUNKEL = new Set(["🎵", "🎶", "🐾", "🎓"]);                       /* 9.0.1: fast schwarze Zeichen, siehe .symbol.dunkel */
const BESCHREIBUNG = { "gute-nacht": "Hörbuch zum Einschlafen", "spiel-wecker": "Deine Wecker", "spiel-kalender": "Termine, Geburtstage und Vorfreude",
  "spiel-musikstudio": "Bass, singen, aufnehmen, Musik bauen", "spiel-bassabenteuer": "Mit Franzi Bass spielen lernen", youtube: "Deine Videos", games: "Alle Retro-Spiele",
  "spiel-wetter": "Wann kann ich raus?", "spiel-schule": "Stundenplan und Hausaufgaben", "spiel-kinderwelten": "Geschichten, Rätsel, Draußen-Spiele",
  "spiel-detektiv": "Fälle lösen, Wege wählen, Quiz", "spiel-radar": "Ausflugstipps aus dem Familienradar", "spiel-news": "Nachrichten für Kinder", "spiel-meintag": "Was heute ansteht",
  "spiel-franzi": "Dein Haustier: pflegen, spielen, Shop", "archiv-video": "Filme und Serien ausleihen", "archiv-musik": "Deine Musik",
  "spiel-vier": "Vier Steine in eine Reihe bringen", "spiel-puzzle": "Eure Fotos wieder zusammenschieben", "spiel-garten": "Pflanzen, gießen, ernten",
  "spiel-keks": "Helfer aufstellen, Krabbler verscheuchen", "spiel-labyrinth": "Finde den Schatz in 3D", "spiel-huepfen": "Laufen, springen, Sterne sammeln",
  "spiel-konto": "Deine Zeit, Diamanten und Sticker", "spiel-shop": "Filme, Musik, Hörbücher und Spiele", "spiel-browser": "Seiten, die Mama und Papa erlauben", "spiel-aufgaben": "Heute für dich, Schatztruhe, Lern-Sticker",
  "spiel-zauberstift": "Mal eine Linie, und sie wird echt", "spiel-insel": "Mit dem Boot Inseln und Schätze finden",
  "spiel-tierrettung": "Tiere finden, pflegen, freilassen", "spiel-atelier": "Stoffe malen, Kleider für Franzi nähen",
  "spiel-schatzkiste": "Überraschungspost, Zeitkapsel und Jahrbuch", "spiel-fit": "Bewegen und bunt essen mit Franzi",
  "spiel-lieder": "Musik aus Klötzchen bauen", "spiel-hilfe": "Mama und Papa sofort Bescheid sagen",
  plex: "Filme und Serien", buecher: "Lesen und stöbern", "spiel-nachrichten": "E-Mail, Telegram, Familie und Umfragen", "spiel-malen": "Malen, stempeln und ausmalen",
  kinderwelten: "Geschichten, Rätsel, Draußen-Spiele", klassenkiste: "Üben für die Schule", "spiel-lernen": "Tagesrunde, Lernpfad und Abzeichen",
  "spiel-gestalten": "Lieblinge und Farben aussuchen", "spiel-fotoalbum": "Deine Bilder und die Diashow" };
const BEREICH_INFO = { filme: "Filme, Serien und Videos", musik: "Hören, singen und selbst machen", spiele: "Alle Spiele", lernen: "Üben und Lesen", tag: "Listen, Kalender, Wecker und mehr",
  familie: "Nachrichten und Hilfe", kreativ: "Malen, Fotos und Gestalten", ruhe: "Hörbücher und Gute Nacht", internet: "Erlaubte Seiten", netzwerk: "Klassenkiste, Kinderwelten, Ausflüge", welt: "Franzi und ihre Wohnung" };
/* Bild hinter „Weitermachen“, wenn eine App kein eigenes hat (web/bilder/start, aus unseren gezeichneten Themes) */
const MOTIV = { filme: ["ostsee", "wald", "huegel"], musik: ["rockband", "cyber"], spiele: ["cyber", "huegel", "rockband"], retro: ["cyber", "rockband"], lernen: ["werkstatt", "wald"],
                tag: ["huegel", "ostsee"], familie: ["huegel", "wald"], kreativ: ["werkstatt", "huegel"], ruhe: ["wald", "ostsee"], internet: ["werkstatt", "cyber"], netzwerk: ["huegel", "ostsee"] };
/* 9.1: Reihenfolge ab Werk - das Wichtigste vorn; die Eltern können sie je Bereich ändern */
const REGAL = { filme: "filme", musik: "musik", ruhe: "hoerbuch", spiele: "spiele" };        /* 9.2: „Shop“ steht in jedem Bereich, zu dem es etwas gibt */
const VORN = { tag: ["spiel-aufgaben", "spiel-meintag", "spiel-konto", "spiel-shop", "spiel-kalender", "spiel-franzi", "spiel-wecker"] };
const LIEBLINGE_MAX = 6, ZULETZT_MAX = 3;
const freiZuerst = (liste) => liste.filter((a) => a.frei !== false && a.eingerichtet !== false)
  .concat(liste.filter((a) => a.frei === false || a.eingerichtet === false));
const leer = (text, unter = "", gesicht = "traurig") => el("div", { class: "b-leer seite-leer" }, franzi(gesicht, "franzi-leer"), el("div", { text }), unter ? el("div", { class: "leise", text: unter }) : null);

export function startseite({ zustand, symbolVon, oeffne, hinweis, franziZusatz, franziGesicht, franziZuSehen, vorladenMerken }) {
  const $ = (id) => document.getElementById(id);
  const ansicht = () => document.body.dataset.ansicht || "konsole";
  const mitSpalte = () => Boolean(document.body.dataset.spalte);
  const grundseite = () => (zustand.oberflaeche === "franzis-welt" ? "welt" : null);      /* wohin „Zuhause“ führt */
  const inWelt = () => zustand.ordner === "welt" || zustand.ordner === "wohnung";
  const seitenName = () => (zustand.ordner || "zuhause") + (zustand.retroSystem ? ":" + zustand.retroSystem : "");
  const app = (id) => (zustand.alle || []).find((a) => a.id === id);
  const satz = (d) => d.info || (sachlich() && SACHLICHE_TEXTE[d.id]) || BESCHREIBUNG[d.id] || (d.zaehlt ? "Mit Spielzeit" : "Ohne Zeit");
  const retroDa = () => Boolean(zustand.retro?.da && app("games"));
  let szene = null;                                          /* Fokus in Franzis Welt */

  /* ---------------------------------------------------------------- Kachel */
  function baueKachel(a, nummer, form = "") {
    const farbe = a.farbe || FARBEN[a.id] || "#2a3550", zeichenName = ansicht() === "klar" && a.zeichen;
    const emoji = a.ordnerSymbol || SYMBOLE[a.symbol] || (a.typ === "spiel" && symbolVon(a.id)) || "⭐";
    const symbol = a.franziBild ? el("div", { class: "symbol franzi-symbol" }, franzi(franziGesicht(), "", null))
      : el("div", { class: "symbol" + (DUNKEL.has(emoji) ? " dunkel" : "") }, zeichenName ? zeichen(zeichenName) : bild(emoji));
    const alsBild = form === "b-bild" || a.cover || a.bildkachel;
    const motiv = !alsBild ? null : el("div", { class: "motiv", style: a.motiv ? `background-image: url("/bilder/start/${a.motiv}.jpg")` : `background-color: ${farbe}` },
      a.cover ? coverBild(a.cover, symbol) : symbol);
    const knoten = el("button", { class: ["kachel", alsBild ? "b-bild" : form, a.ordner ? "ordner-kachel" : "", a.cover ? "mit-cover" : "", a.gross ? "gross" : ""].filter(Boolean).join(" "),
                                  type: "button", tabindex: "-1", "data-f": true, "data-id": a.kennung || (a.ordner ? "ordner-" + a.ordner : a.id), style: `--farbe: ${farbe}` },
      el("div", { class: "bg" }), motiv || symbol,
      el("div", { class: "unten" }, el("div", { class: "name", text: a.name }), a.zusatz ? el("div", { class: "zusatz", text: a.zusatz }) : null),
      nummer ? el("span", { class: "taste", text: nummer }) : null);
    const sperre = a.frei === false ? (SPERR_SYMBOL[a.sperre] || "🔒") : a.eingerichtet === false ? "⚙️" : "";
    if (sperre) {
      knoten.classList.add("gesperrt");
      knoten.querySelector(".zusatz")?.remove();
      knoten.querySelector(".unten").append(el("div", { class: "grund", text: a.frei === false ? (SPERR_KURZ[a.sperre] || "geht gerade nicht") : "nicht eingerichtet" }));
      knoten.append(el("div", { class: "sperr-symbol" }, bild(sperre)));
    }
    if (a.hinweis) knoten.append(el("div", { class: "kachel-hinweis", text: a.hinweis }));
    knoten.addEventListener("click", () => oeffne(a));
    return knoten;
  }
  /* 8.1: Cover (Retro-Spiele) - lädt erst, wenn es gebraucht wird; fehlt das Bild, steht das Symbol da */
  function coverBild(url, symbol) {
    const img = el("img", { class: "cover", src: url, alt: "", loading: "lazy", decoding: "async", draggable: "false" });
    img.addEventListener("error", () => img.replaceWith(symbol), { once: true });
    return img;
  }

  /* ---------------------------------------------------------------- Eine Seite zeichnen */
  function neueReihe(titel, eintraege, art, { spalten = 6, form = "" } = {}) {
    if (!eintraege.length) return;
    const kasten = el("div", { class: `zeile-kacheln ${art}`, style: `--spalten: ${spalten}` });
    const abschnitt = el("section", { class: "zeile", "data-art": art }, titel ? el("h2", { class: "reihe-titel", text: titel }) : null, kasten);
    const gruppe = [];
    let zeile = null, platz = 0, ziffer = 0;
    for (const a of eintraege) {
      const taste = a.ohneTaste || ziffer > 8 ? "" : String(++ziffer);                /* 8.0.78: Franzi-Kachel ohne Ziffer */
      const k = { daten: a, knoten: a.knoten || baueKachel(a, taste, form), taste }, breit = a.gross ? 2 : 1;
      if (!zeile || platz + breit > spalten) { zeile = Object.assign([], { abschnitt, gruppe }); zustand.reihen.push(zeile); platz = 0; }
      platz += breit;
      zeile.push(k); gruppe.push(k); kasten.append(k.knoten);
    }
    $("reihen").append(abschnitt);
    return kasten;
  }

  function baueSeite(fokusId) {
    const box = $("reihen"), seite = seitenName(), neueSeite = zustand.gezeigteSeite !== seite, zone = zustand.zone;
    zustand.gezeigteSeite = seite;
    zustand.reihen = [];
    box.replaceChildren();
    if (neueSeite) { box.style.transform = "none"; box.dataset.versatz = "0"; }
    $("reihen-fenster").classList.toggle("im-ordner", Boolean(zustand.ordner));
    szeneWeg();
    if (inWelt()) return baueSzene(fokusId);
    $("pfad").replaceChildren();
    if (!zustand.ordner) baueZuhause();
    else if (zustand.ordner === "retro") baueRetro();
    else baueBereich();
    passeNamen(box);
    box.classList.remove("b-rein");
    if (neueSeite) { void box.offsetWidth; box.classList.add("b-rein"); }
    if (neueSeite && document.documentElement.dataset.animation === "hoch") {                       /* v10: Kacheln kommen nacheinander */
      const neu = [...box.querySelectorAll(".kachel")].slice(0, 40);
      neu.forEach((k, i) => { k.style.setProperty("--nr", i); k.classList.add("neu-da"); });
      setTimeout(() => neu.forEach((k) => k.classList.remove("neu-da")), 420 + neu.length * 28);
    }
    /* Fokus: dieselbe Kachel wie vorher, sonst die erste. Steht er in Kopf oder Spalte, bleibt er beim Nachladen dort. */
    if (!neueSeite && zone && zone !== "reihen" && zustand.fokus?.isConnected && sichtbar(zustand.fokus)) return;
    let z = Math.max(0, zustand.reihen.findIndex((r) => r[0]?.daten.filter === undefined)), s = 0;      /* nie auf der Auswahlleiste beginnen */
    if (fokusId) zustand.reihen.forEach((r, ri) => r.forEach((k, ki) => { if (k.knoten.dataset.id === fokusId) { z = ri; s = ki; } }));
    if (zustand.reihen.length) markiere(z, s); else info("", "");
  }

  /* 9.0.1: flache Kacheln - passt der Name nicht in eine Zeile, entfällt der Satz darunter (erst alles messen, dann ändern) */
  function passeNamen(box) {
    [...box.querySelectorAll(".kachel.b-quer")].filter((k) => k.querySelector(".zusatz, .grund"))
      .filter((k) => { const n = k.querySelector(".name"); return n.scrollWidth > n.clientWidth + 1; }).forEach((k) => k.classList.add("nur-name"));
  }

  function baueZuhause() {
    const alleDaten = zustand.alle || [], st = zustand.gestaltung || {}, spalte = mitSpalte(), wo = ansicht();
    /* 8.1: Teile des Musikstudios (im_studio) stehen nicht auf der Startseite - Lieblinge und „Zuletzt“ zeigen dann aufs Studio */
    const alle = alleDaten.filter((a) => !a.im_studio);
    const statt = (id) => (app(id)?.im_studio ? "spiel-musikstudio" : id);
    const holen = (ids) => [...new Set(ids.map(statt))].map((id) => alle.find((a) => a.id === id)).filter(Boolean);
    /* 8.0.78: Ist Franzi zu sehen, steht sie vorne in der Reihe (zählt nicht zu den 6 Lieblingen, keine Ziffer) */
    const franziApp = franziZuSehen() && wo !== "klar" ? alle.find((a) => a.id === "spiel-franzi") : null;
    const lieb = holen(st.lieblinge || []).filter((a) => a !== franziApp).slice(0, LIEBLINGE_MAX);
    const zuletzt = holen(st.zuletzt || []).filter((a) => a.frei !== false && !lieb.includes(a) && a !== franziApp).slice(0, ZULETZT_MAX);
    vorladenMerken([...lieb, ...zuletzt].map((a) => a.id));                       /* 8.0.73 */
    const lieblinge = [franziApp && { ...franziApp, name: "Franzi", zusatz: franziZusatz(), ohneTaste: true, franziBild: true },
      ...lieb, ...(lieb.length > (wo === "klar" ? 5 : 0) || (wo === "klar" && !lieb.length) ? [] : [{ id: "spiel-gestalten-hinweis", name: lieb.length ? "Mehr aussuchen" : "Lieblinge aussuchen", ordnerSymbol: "⭐", ohneTaste: lieb.length > 0, zusatz: spalte || lieb.length ? "" : "unter Gestalten",
        info: "Unter „Gestalten“ suchst du dir bis zu 6 Lieblinge aus", farbe: "#a8791c", frei: true, verweis: "spiel-gestalten" }])].filter(Boolean);
    const zeigeLieblinge = () => neueReihe("Meine Lieblinge", lieblinge, "lieblinge", wo === "konsole" || (wo === "eigen" && !spalte && lieblinge.length > 4) ? { spalten: Math.max(4, lieblinge.length) }     /* 9.0.1: sechs flache Kacheln nebeneinander sind zu schmal */
      : { spalten: spalte ? 4 : lieblinge.length, form: "b-quer" });
    const zeigeZuletzt = () => {
      const benutzt = new Set();
      const karten = zuletzt.map((a) => {
        const auswahl = MOTIV[bereichVon(a)] || MOTIV.tag, motiv = auswahl.find((m) => !benutzt.has(m)) || auswahl[0];
        benutzt.add(motiv);
        return { ...a, motiv, zusatz: BEREICHE.find((b) => b.id === bereichVon(a)).name };
      });
      neueReihe("Weitermachen", karten, "zuletzt", { spalten: 3, form: "b-bild" })?.classList.toggle("erste-gross", wo === "klar" && karten.length === 3);
    };
    if (wo === "konsole") { zeigeLieblinge(); zeigeZuletzt(); } else { zeigeZuletzt(); zeigeLieblinge(); }
    if (wo === "klar") baueHeute();
    const neu = zustand.meldungenAnzahl || 0;
    const bereiche = BEREICHE.map((b) => {
      if (b.id === "retro") return null;                                           /* steht im Bereich Spiele */
      const drin = alle.filter((a) => bereichVon(a) === b.id);
      if (b.id === "welt" ? !franziZuSehen() : !drin.length) return null;
      const frei = drin.filter((a) => a.frei !== false).length;
      return { id: "ordner-" + b.id, ordner: b.id, name: b.name, ordnerSymbol: b.symbol, zeichen: b.zeichen || b.id, farbe: b.farbe, frei: true,
               franziBild: b.id === "welt" && wo !== "klar", info: BEREICH_INFO[b.id] + (frei < drin.length ? ` · ${frei} von ${drin.length} gerade frei` : ""),
               hinweis: b.id === "familie" && neu && wo !== "klar" ? `${neu} neu` : "" };
    }).filter(Boolean);
    neueReihe(wo === "klar" ? "" : "Bereiche", bereiche, "bereiche", { form: wo === "kino" ? "b-quer" : "", spalten: spalte ? (bereiche.length > 8 ? 5 : 4) : Math.max(6, bereiche.length) });
  }

  /* „Heute“ in Klar: was noch kommt, auf einer Linie von jetzt bis zum Abend */
  function baueHeute() {
    const { kalender, meintag } = zustand.tag || {}, jetzt = new Date(), std = jetzt.getHours() + jetzt.getMinutes() / 60;
    const zahl = (t) => (/^\d\d:\d\d/.test(t || "") ? +t.slice(0, 2) + +t.slice(3, 5) / 60 : null);
    const heute = (kalender?.bald || []).find((t) => t.datum === kalender.heute)?.ereignisse || [];
    const termine = [...heute.map((x) => ({ zeit: x.zeit, titel: x.titel, unter: "Kalender", ziel: "spiel-kalender" })),
      ...(meintag?.aktiv ? meintag.routinen || [] : []).filter((r) => !r.geschafft).map((r) => ({ zeit: r.zeit, titel: r.name, unter: "Mein Tag", ziel: "spiel-meintag" }))]
      .filter((t) => zahl(t.zeit) !== null && zahl(t.zeit) >= std).sort((a, b) => a.zeit.localeCompare(b.zeit));
    const ganztags = heute.filter((x) => zahl(x.zeit) === null).map((x) => x.titel);
    const neben = el("span", { text: ganztags.length ? ganztags.join(", ") : termine.length || zustand.tag?.plan?.length ? "" : "Heute steht nichts mehr an." });
    const abschnitt = el("section", { class: "zeile", "data-art": "heute" }, el("div", { class: "heute-kopf" }, el("h2", { class: "reihe-titel", text: zustand.tag?.plan?.length ? "Heute für dich" : "Heute" }), neben));
    $("reihen").append(abschnitt);
    /* v10: was sie heute noch machen kann - OK öffnet es gleich */
    const plan = (zustand.tag?.plan || []).slice(0, 4);
    if (plan.length) {
      const reihe = Object.assign([], { abschnitt, gruppe: [] }), kasten = el("div", { class: "plan-reihe" });
      for (const x of plan) {
        const daten = { id: "plan-" + x.id, name: x.text, info: x.dia ? `Dafür gibt es ${x.dia} 💎` : "Heute für dich", verweis: x.ziel, stelle: x.start || " ", frei: true };
        const k = waehlbar(el("button", { class: "plan", type: "button", tabindex: "-1", "data-id": daten.id }, bild(x.symbol), el("span", { text: x.text }), x.dia ? el("b", { text: `+${x.dia} 💎` }) : null), null);
        k.addEventListener("click", () => oeffne(daten));
        kasten.append(k); reihe.push({ daten, knoten: k, taste: "" });
      }
      abschnitt.append(kasten);
      reihe.gruppe = reihe; zustand.reihen.push(reihe);
    }
    if (!termine.length) return;
    const ende = Math.min(24, Math.max(22, Math.ceil(zahl(termine.at(-1).zeit) + 1), std + 3)), x = (h) => ((h - std) / (ende - std)) * 100;
    const linie = el("div", { class: "taglinie" }, el("div", { class: "strich" }), el("div", { class: "jetzt" }));
    for (let h = Math.ceil(std), schritt = ende - std > 10 ? 2 : 1; h < ende; h += schritt) if (x(h) > 5 && x(h) < 96) linie.append(el("div", { class: "stunde", style: `left: ${x(h)}%`, text: `${h} Uhr` }));
    abschnitt.append(linie);
    const breite = linie.clientWidth, luft = breite / 90, zeile = Object.assign([], { abschnitt, gruppe: [] });
    let frei = 0, weitere = 0;
    for (const t of termine) {
      const knoten = waehlbar(el("button", { class: "termin", type: "button", tabindex: "-1", "data-id": "termin-" + t.zeit }, el("span", { class: "zeit", text: t.zeit.slice(0, 5) }),
        el("span", { class: "was", text: t.titel }, el("small", { text: t.unter }))), null);
      linie.append(knoten);
      const b = knoten.offsetWidth, punkt = (x(zahl(t.zeit)) / 100) * breite, links = Math.max(frei, Math.min(punkt - b * 0.12, breite - b));
      if (links + b > breite + 1) { knoten.remove(); weitere++; continue; }
      knoten.style.left = links + "px";
      if (punkt > links + luft && punkt < links + b - luft) linie.append(el("div", { class: "stiel", style: `left: ${punkt}px` }));
      frei = links + b + luft;
      const daten = { id: knoten.dataset.id, name: `${t.zeit.slice(0, 5)} ${t.titel}`, info: `Steht in „${t.unter}“`, verweis: t.ziel, frei: true };
      knoten.addEventListener("click", () => oeffne(daten));
      zeile.push({ daten, knoten, taste: "" });
    }
    if (weitere) neben.textContent = [neben.textContent, `und ${weitere} weitere`].filter(Boolean).join(" · ");
    zeile.gruppe = zeile;
    if (zeile.length) zustand.reihen.push(zeile);
  }

  const pfad = (name, davor = "") => $("pfad").replaceChildren(davor ? el("small", { text: davor + " ›" }) : "", document.createTextNode(name));
  const rasterSpalten = () => (mitSpalte() ? 5 : 6);
  function baueBereich() {
    const b = BEREICHE.find((x) => x.id === zustand.ordner), st = zustand.gestaltung || {};
    pfad(b.name);
    /* 6.9.52: Reihenfolge der Eltern je Bereich (Elternbereich → Apps, ↑↓); nicht Genannte danach wie bisher */
    const reihe = (st.reihenfolge || {})[b.id] || [], vorn = VORN[b.id] || [];
    const rang = (a) => { const i = reihe.indexOf(a.id), v = vorn.indexOf(a.id); return i >= 0 ? i : v >= 0 ? 1e5 + v : 1e6; };
    const alle = (zustand.alle || []).filter((a) => !a.im_studio && !a.in_musik);
    const drin = freiZuerst(alle.filter((a) => bereichVon(a) === b.id)
      .map((a, i) => [a, i]).sort((x, y) => rang(x[0]) - rang(y[0]) || x[1] - y[1]).map(([a]) => a));
    if (b.id === "spiele" && retroDa()) {
      const r = BEREICHE.find((x) => x.id === "retro"), g = app("games"), n = zustand.retro.anzahl;
      drin.push({ id: "ordner-retro", ordner: "retro", name: r.name, ordnerSymbol: r.symbol, farbe: r.farbe, frei: true, info: "Alle Konsolen, Lieblinge und Rekorde",
                  zusatz: g.frei === false ? (SPERR_KURZ[g.sperre] || "geht gerade nicht") : n === 1 ? "1 Spiel" : `${n} Spiele` });
    }
    const laden = REGAL[b.id] && drin.length && app("spiel-shop");
    if (laden) drin.push({ ...laden, id: "shop-" + b.id, regal: REGAL[b.id], ordnerSymbol: "🛍️", zusatz: "Für deine Diamanten" });
    if (b.id === "spiele" && drin.length) return baueBibliothek(drin);
    /* Wenige Apps: große Kacheln mit einem Satz dazu, statt oben links ein paar kleine und darunter nichts */
    const gross = drin.length <= 8, spalten = !gross ? rasterSpalten() : drin.length <= 2 ? 2 : drin.length <= 6 ? 3 : 4;
    neueReihe("", gross ? drin.map((a) => ({ ...a, zusatz: a.zusatz || satz(a) })) : drin, gross ? "raster gross" : "raster", { spalten });
    if (!drin.length) $("reihen").append(leer("Hier ist gerade nichts.", "Mama oder Papa können hier etwas freischalten."));
  }

  /* ---------------------------------------------------------------- v9: Spiele-Bibliothek (Daten aus spielebibliothek.js) */
  function baueBibliothek(drin) {
    const spalten = mitSpalte() ? 4 : 5;
    const b = bibliothek({ alle: zustand.alle || [], drin, retro: zustand.retro, games: app("games"), gestaltung: zustand.gestaltung || {}, wahl: zustand.spieleWahl, anzahl: spalten });
    neueReihe("Zuletzt gespielt", b.zuletzt, "bib bib-zuletzt", { spalten });
    const waehle = (f) => { zustand.spieleWahl = f.filter; baueSeite(f.id); ton("ok"); };
    neueReihe(b.zuletzt.length ? "Alle Spiele" : "", b.filter.map((f) => ({ ...f, ohneTaste: true, ok: () => waehle(f),
      knoten: waehlbar(el("button", { class: "b-knopf filter" + (f.an ? " an" : ""), type: "button", tabindex: "-1", "data-id": f.id, "aria-pressed": String(f.an), text: f.name }), () => waehle(f)) })), "filter-leiste", { spalten: 9 });
    neueReihe("", b.eintraege, "bib", { spalten });
  }

  /* ---------------------------------------------------------------- 8.1: Retro-Bereich */
  function baueRetro() {
    const r = zustand.retro || {}, games = app("games"), name = BEREICHE.find((x) => x.id === "retro").name, spalten = mitSpalte() ? 4 : 6;
    if (zustand.retroSystem) {
      const liste = zustand.retroListe;
      pfad(liste?.system?.name || name, name);
      if (!liste) { $("reihen").append(el("div", { class: "b-warten", text: "Einen Moment …" })); return; }
      systemReihen(liste, games, 1e6).forEach((x) => neueReihe(x.titel, x.eintraege, x.art, { spalten }));
      if (!(liste.spiele || []).length) $("reihen").append(leer("Hier sind noch keine Spiele."));
      return;
    }
    pfad(name, "Spiele");
    if (!r.da) { $("reihen").append(leer("Retro-Spiele gibt es auf diesem Fernseher nicht.")); return; }
    retroReihen(r, games).forEach((x) => neueReihe(x.titel, x.eintraege, x.art, { spalten }));
    if (!r.anzahl) $("reihen").append(leer("Noch keine Spiele auf dem Fernseher.", "Mama oder Papa können welche aufspielen, dann erscheinen sie hier.", "staunen"));
  }
  async function oeffneRetroSystem(a) {
    zustand.retroSystem = a.system;
    zustand.retroListe = null;
    baueSeite();
    ton("ok");
    try { zustand.retroListe = await hole(`/api/retro/system?id=${encodeURIComponent(a.system)}`); } catch (fehler) {
      hinweis(fehler.message); ton("fehler"); zustand.retroSystem = null; baueSeite(a.id); return;
    }
    if (zustand.retroSystem === a.system && zustand.ordner === "retro") { zustand.gezeigteSeite = ""; baueSeite(); }
  }

  /* ---------------------------------------------------------------- Franzis Welt und Wohnung: eine Szene statt Reihen */
  const MARKEN = ["restzeit", "dia-marke", "heute-marke", "musik-marke", "post-marke", "glocke", "profil"];                               /* wandern aus dem Kopf in die Szene und zurück */
  function szeneWeg() {
    const alt = $("welt");
    if (!alt) return;
    document.querySelector("main header").insertBefore($("glocke"), $("uhr"));
    $("glocke").before($("restzeit"), $("dia-marke"), $("heute-marke"), $("musik-marke"), $("post-marke")); $("glocke").after($("profil"));
    alt.remove();
    delete document.querySelector("main").dataset.seite;
    szene = null;
  }
  function baueSzene(fokusId) {
    const gehe = (ordner) => () => oeffneOrdner(ordner), start = (id) => () => { const a = app(id); if (a) oeffne(a); };
    const frei = (id) => { const a = app(id); return a && a.frei !== false && a.eingerichtet !== false ? a : null; };
    const helfer = { app, frei, gehe, start, symbol: (a) => SYMBOLE[a.symbol] || symbolVon(a.id) || "⭐", gesicht: franziGesicht, mitFranzi: franziZuSehen(),
                     name: zustand.name || "", zuletzt: (zustand.gestaltung?.zuletzt || []).map(frei).filter((a) => a && !a.im_studio && a.id !== "spiel-franzi"),
                     tag: zustand.tag, neu: zustand.meldungenAnzahl || 0,
                     bereiche: BEREICHE.filter((b) => b.id !== "retro" && b.id !== "welt" && (zustand.alle || []).some((a) => !a.im_studio && bereichVon(a) === b.id)) };
    const wohnung = zustand.ordner === "wohnung", k = wohnung ? wohnungSeite(helfer) : weltSeite(helfer);
    k.id = "welt";
    const main = document.querySelector("main");
    main.dataset.seite = "welt";
    main.append(k);
    k.querySelector(".marken").append(...MARKEN.map($));
    szene = seitenFokus(k, { frei: true, ton });
    zustand.zone = "reihen"; zustand.zeile = zustand.spalte = 0;
    szene.waehle((fokusId && k.querySelector(`[data-id="${fokusId}"]`)) || k.querySelector("[data-start]") || k.querySelector("[data-f]"));
  }

  /* ---------------------------------------------------------------- Hin und zurück */
  function oeffneOrdner(id, alles = false) {
    const ort = id === "lernen" && !alles && app("spiel-lernen");                 /* v9: „Lernen“ ist der Lernort, alles andere liegt darin unter „Mehr zum Lernen“ */
    if (ort && ort.frei !== false && ort.eingerichtet !== false) { oeffne(ort); return; }
    if (inWelt() && id !== "welt" && id !== "wohnung") zustand.vonWelt = { ordner: zustand.ordner, fokus: szene?.jetzt()?.dataset.id };
    else if (!inWelt() && id !== "retro") zustand.vonWelt = null;
    zustand.ordner = id;
    if (id !== "retro") zustand.spieleWahl = "alle";
    zustand.retroSystem = null;
    zustand.zone = "reihen";
    baueSeite();
    ton("ok");
  }
  /** STOP: eine Ebene zurück */
  function zuhause() {
    ton("bewegen");
    if (zustand.retroSystem) { const sys = zustand.retroSystem; zustand.retroSystem = null; return baueSeite("retro-sys:" + sys); }   /* 8.1 */
    const war = zustand.ordner;
    zustand.zone = "reihen";
    if (war === "retro") { zustand.ordner = "spiele"; return baueSeite("ordner-retro"); }
    if (war === "wohnung") { zustand.ordner = "welt"; return baueSeite("tuer-wohnung"); }
    if (zustand.vonWelt && war !== "welt") { const { ordner, fokus } = zustand.vonWelt; zustand.vonWelt = null; zustand.ordner = ordner; return baueSeite(fokus); }
    zustand.ordner = grundseite();
    return baueSeite(war ? "ordner-" + war : null);
  }
  /** Ganz nach vorn, egal wie tief */
  function ganzNachHause() {
    zustand.retroSystem = null; zustand.vonWelt = null; zustand.ordner = grundseite(); zustand.zone = "reihen";
    baueSeite();
  }

  /* ---------------------------------------------------------------- Fokus */
  const kopfListe = () => [...document.querySelectorAll("main > header [data-f]")].filter(sichtbar);
  const spaltenListe = () => [...document.querySelectorAll("#studio [data-f]")].filter(sichtbar);
  function info(name, text) {
    for (const [id, wert] of [["held-name", name], ["held-info", text]]) if ($(id).textContent !== wert) $(id).textContent = wert;
  }
  function waehle(knoten, zone) {
    zustand.fokus?.classList.remove("gewaehlt");
    zustand.fokus = knoten;
    zustand.zone = zone;
    knoten.classList.add("gewaehlt");
    if (zone !== "reihen") { zustand.reihen.forEach((r) => r.abschnitt.classList.remove("aktiv")); info(knoten.dataset.name || "", knoten.dataset.info || ""); }
  }
  function markiere(zeile, spalte) {
    if (!zustand.reihen[zeile]?.length) zeile = zustand.reihen.findIndex((r) => r.length);
    const reihe = zustand.reihen[zeile];
    if (!reihe) return;
    zustand.zeile = zeile;
    zustand.spalte = Math.max(0, Math.min(spalte, reihe.length - 1));
    const k = reihe[zustand.spalte], d = k.daten;
    waehle(k.knoten, "reihen");
    for (const r of zustand.reihen) r.abschnitt.classList.toggle("aktiv", r.abschnitt === reihe.abschnitt);
    rolle(reihe, k.knoten);
    /* Info-Zeile: Name und ein Satz (bei gesperrten Kacheln der Grund) */
    info(d.name, d.frei === false ? d.grund : d.eingerichtet === false ? "Noch nicht eingerichtet" : satz(d));
  }
  /* senkrecht nur so weit schieben, dass die gewählte Kachel (in der ersten Zeile mit Überschrift) ganz zu sehen ist */
  function rolle(reihe, knoten) {
    const fenster = $("reihen-fenster"), box = $("reihen"), basis = box.getBoundingClientRect().top, rand = fenster.clientHeight * 0.025;
    const erste = reihe.gruppe[0] === reihe[0], r = knoten.getBoundingClientRect(), sicht = fenster.clientHeight, ganz = box.scrollHeight;
    const oben = (erste ? reihe.abschnitt.getBoundingClientRect().top : r.top) - basis - rand, unten = r.bottom - basis + rand;
    let versatz = Number(box.dataset.versatz || 0);
    if (unten - versatz > sicht) versatz = unten - sicht;
    if (oben < versatz) versatz = oben;
    if (zustand.reihen[0] === reihe) versatz = 0;
    versatz = Math.round(Math.max(0, Math.min(versatz, ganz - sicht)));
    if (String(versatz) === box.dataset.versatz) return;
    box.dataset.versatz = String(versatz);
    box.style.transform = versatz ? `translateY(${-versatz}px)` : "none";
  }

  function bewege(dx, dy) {
    const taste = dx ? (dx < 0 ? "ArrowLeft" : "ArrowRight") : dy < 0 ? "ArrowUp" : "ArrowDown";
    if (szene) return void szene.taste(taste);
    if (zustand.zone !== "reihen" && !(zustand.fokus?.isConnected && sichtbar(zustand.fokus))) markiere(zustand.zeile, zustand.spalte);
    const zone = zustand.zone, hier = zustand.fokus, seite = document.body.dataset.spalte;
    const an = (knoten, z) => { waehle(knoten, z); ton("bewegen"); }, rand = () => { if (hier) stoss(hier, dx, dy); ton("anschlag"); };
    const zurSpalte = () => {
      const liste = spaltenListe(), r = hier.getBoundingClientRect(), y = (r.top + r.bottom) / 2;
      if (!liste.length) return rand();
      const abstand = (k) => { const q = k.getBoundingClientRect(); return y < q.top ? q.top - y : y > q.bottom ? y - q.bottom : 0; };
      return an(liste.reduce((a, b) => (abstand(b) < abstand(a) ? b : a)), "spalte");
    };
    const zurueck = () => { if (!zustand.reihen.length) return rand(); markiere(zustand.zeile, zustand.spalte); ton("bewegen"); };
    if (zone === "kopf") {
      if (dy) return dy > 0 ? zurueck() : rand();
      const liste = kopfListe(), i = liste.indexOf(hier) + dx;
      if (liste[i]) return an(liste[i], "kopf");
      return (dx < 0 && seite === "links") || (dx > 0 && seite === "rechts") ? zurSpalte() : rand();
    }
    if (zone === "spalte") {
      const liste = spaltenListe(), i = liste.indexOf(hier) + dy;
      if (dy) return liste[i] ? an(liste[i], "spalte") : rand();
      return (dx > 0) === (seite === "links") ? zurueck() : rand();
    }
    if (!zustand.reihen.length) {                                /* leerer Bereich: nur Kopf und Spalte sind da */
      const kopf = kopfListe();
      return dy < 0 && kopf.length ? an(kopf[0], "kopf") : undefined;
    }
    if (dy) {
      const ziel = Math.max(0, Math.min(zustand.reihen.length - 1, zustand.zeile + dy));
      if (ziel !== zustand.zeile) { const an = zustand.reihen[ziel].findIndex((k) => k.daten.an);      /* in die Auswahlleiste: auf das Gewählte */
        markiere(ziel, an >= 0 ? an : untereinander(hier, zustand.reihen[ziel].map((k) => k.knoten))); return ton("bewegen"); }
      const kopf = dy < 0 ? kopfListe() : [];
      return kopf.length ? an(kopf[untereinander(hier, kopf)], "kopf") : rand();
    }
    let z = zustand.zeile, s = zustand.spalte + dx;
    if (s < 0 && seite === "links" || s >= zustand.reihen[z].length && seite === "rechts") return zurSpalte();
    /* im Raster am Zeilenende in die nächste Zeile weiter */
    if (zustand.ordner && s >= zustand.reihen[z].length && z + 1 < zustand.reihen.length) { z++; s = 0; }
    else if (zustand.ordner && s < 0 && z > 0) { z--; s = zustand.reihen[z].length - 1; }
    if (s < 0 || s >= zustand.reihen[z].length) return rand();
    markiere(z, s);
    return ton("bewegen");
  }

  function ok() {
    if (szene) return void szene.taste("Enter");
    if (zustand.zone !== "reihen" && zustand.fokus?.isConnected) return void zustand.fokus.__ok?.();
    const k = zustand.reihen[zustand.zeile]?.[zustand.spalte];
    return k && (k.daten.ok ? k.daten.ok() : oeffne(k.daten));
  }
  /** Ziffer: gilt für die ganze Gruppe, in der man steht. Rückgabe: gab es sie? */
  function ziffer(t) {
    if (szene || zustand.zone === "kopf" || zustand.zone === "spalte") return false;
    const gruppe = zustand.reihen[zustand.zeile]?.gruppe || [], k = gruppe.find((x) => x.taste === t);
    if (!k) return false;
    zustand.reihen.forEach((r, ri) => { const i = r.indexOf(k); if (i >= 0) markiere(ri, i); });
    oeffne(k.daten);
    return true;
  }
  const fokusId = () => (szene ? szene.jetzt() : zustand.reihen[zustand.zeile]?.[zustand.spalte]?.knoten)?.dataset.id;

  /* Für Tests und Fehlersuche: zur Kachel einer App springen (öffnet ihren Bereich) und sie wählen */
  function zeigeKachel(id) {
    const a = app(id);
    if (!a) return false;
    const da = () => zustand.reihen.some((r) => r.some((k) => k.knoten.dataset.id === id));
    if (zustand.ordner || !da()) { zustand.ordner = bereichVon(a); zustand.retroSystem = null; baueSeite(id); }
    zustand.reihen.forEach((r, ri) => r.forEach((k, ki) => { if (k.knoten.dataset.id === id) markiere(ri, ki); }));
    return da();
  }

  return { baueSeite, seitenName, markiere, bewege, ok, ziffer, zuhause, ganzNachHause, oeffneOrdner, oeffneRetroSystem, zeigeKachel, fokusId, grundseite, inWelt, RETRO_FARBE };
}

/** Was „Heute“ in Klar braucht (nur dort geholt) */
export async function tagHolen() {
  const [kalender, meintag] = await Promise.all(["/api/kalender", "/api/meintag"].map((p) => hole(p).catch((f) => { protokoll(p)(f); return null; })));
  return { kalender: kalender && { heute: kalender.heute, bald: kalender.bald }, meintag: meintag && { aktiv: meintag.aktiv, routinen: meintag.routinen } };
}
