/* FernsehFranzi 3.3 - Eltern-Seite im Heimnetz (Handy/PC), neu aufgebaut.
 *
 * 4.5: Leiste unten nur noch Heute · Menü · Statistik. Das Menü zeigt große Kacheln in Gruppen (5.0: fünf); jede Kachel öffnet
 *      einen Bereich zu genau einem Thema (mit „‹ Menü“ und einem Satz, worum es geht). Die Zurück-Taste des Handys geht
 *      zurück. Die Einstellungskarten sind dieselben wie vorher, nur sortiert.
 * - früher: Leiste unten: Heute · Regeln · Apps · Bass · Mehr (je eine Seite statt einer langen Liste)
 * - echte Eingabefelder (Uhrzeit, Wochentage zum Antippen, Datum) statt "a | b | c"-Textzeilen
 * - speichert von selbst (kurz nach der Eingabe) und zeigt „Gespeichert ✔“; Fehler stehen am Feld
 * Die PIN prüft der Server; alle Änderungen gehen über dieselben /api/eltern/...-Aufrufe wie bisher.
 */
import { hole, sende, el, profilSetzen, leseProfil, setzeElternToken, leseElternToken, BEREICHE, bereichVon,
         franzi as franziFigur, FRANZI_STIMMUNGEN, FRANZI_FARBEN_LISTE, FRANZI_KLEIDUNG, anfrageKopf } from "./gemeinsam.js";
/* 8.0.144 (F1): Bausteine ohne Seitenzustand in eigenem Modul */
import { TAGE, meldung, zeige, fehlerText, speichere, einstellung, aktion, knopf, karte, hilfe, kurzliste, zeile, eingabe, zahl, uhr,
         schalter, segment, auswahl, tageWahl, unterseiten, tabMerken } from "./eltern-helfer.js";
import { inhalteKarten } from "./eltern-inhalte.js";
import { karteDiamanten, karteBelohnungen, karteZeittausch, karteAndenken, karteSchatzkiste, karteRegale } from "./eltern-diamanten.js";
import { karteBassFortschritt, karteEigeneLinien, karteBandSongs } from "./eltern-basslinien.js";   /* 8.0.194 */
import { karteProfile } from "./eltern-profile.js";
import { karteBildersatz } from "./eltern-grafik.js";
import { kartenDaten, kartenUeber } from "./eltern-daten.js";             /* v9 P15 */
import { hinspringen, ohneSpuren, suchFeld, verzeichnis } from "./eltern-suche.js";   /* v9 P13 */
import { appsSeite } from "./eltern-apps.js";
import { statistikSeite } from "./eltern-statistik.js";
import { karteAusprobieren, karteFernseher } from "./eltern-ausprobieren.js";   /* 8.0.168 */
import { meinTagKarten } from "./eltern-meintag.js";
import { zeitSeite } from "./eltern-zeit.js";                              /* 8.1: Zeit & Regeln neu geordnet */
import { karteMedien } from "./eltern-medien.js";
import { karteSerien } from "./eltern-serien.js";                          /* 9.0.9 */
import { shopTeil } from "./eltern-musikshop.js";                  /* 9.1 */
import { karteVideothek } from "./eltern-videothek.js";                    /* v9 */
import { karteSprache } from "./eltern-sprache.js";                       /* 8.0.286 */
import { karteKalender } from "./eltern-kalender.js";                     /* 8.0.289 */
import { karteRetroAbzeichen, kartenRetro, karteRetroStatistik } from "./eltern-retro.js";  /* 8.1: Retro-Bereich */
import { karteDruckBitten, karteDrucker, karteTablett } from "./eltern-drucken.js";      /* 9.0.4 */
import { karteKreativ, karteMeineMusik } from "./eltern-kreativ.js";                     /* 8.0.296 */
import { steckbrief, onlineVorwort, unterstuetzenKarten } from "./eltern-online.js";      /* 9.3.2 */
import { lernKarten } from "./eltern-lernen.js";                           /* 9.0: Lernort */
import { seiteTelegram } from "./eltern-telegram.js";                      /* 9.0.5 */
import { kartenPostfach } from "./eltern-postfach.js";                             /* 8.0.304 */
import { appStart, abzeichen, geteilt, karteGeteilt, karteApp, empfaengerWahl } from "./eltern-app.js";   /* 8.0.280: PWA */                          /* Filme & Musik prüfen, Cover, Kategorien */

const GUTSCHEIN_ART = { normal: "🎟️ Spielzeit", bildschirm: "📺 Bildschirmzeit", besonders: "⭐ besonders",          /* 8.0.4 */
                        gaming: "🎮 nur Spiele", internet: "🌐 nur Internet", multimedia: "🎬 nur Filme",          /* 8.1 */
                        nachrichten: "💬 Nachrichten", vip: "💎 VIP-Freunde" };                                       /* 8.0.18 */
const GUTSCHEIN_TOPF = { gaming: ["🎮", "Spielzeit (nur Spiele)"], internet: ["🌐", "Internet-Zeit"], multimedia: ["🎬", "Zeit für Filme & Videos"] };   /* 8.1 */
const BUNDESLAND_HINWEIS = "Die Ferien stammen aus den amtlichen Tabellen der Kultusministerkonferenz und kommen mit den Updates – abgefragt wird kein fremder Dienst.";
/* Symbole für eigene Sticker - nur solche, die die Emoji-Schrift am Fernseher sicher hat (sie steht in dieser Datei) */
const STICKER_SYMBOLE = ["🦄", "🌟", "🏆", "🥇", "💎", "👑", "🚀", "🌈", "🎉", "💖", "🧹", "🛏️", "🦷", "🍎", "🥦", "📚",
                         "✏️", "🎹", "🎤", "🐶", "🐱", "🦋", "🌻", "⚽", "🚲", "🏊", "🧩", "🎨", "🌙", "☀️"];
/* 6.0: Reiter unten statt Menü - jeder Reiter zeigt seine Bereiche als kurze Zeilen, ein Tipp klappt einen auf.
 * 6.9.38: sechs Reiter (Heute · Regeln · Apps · Franzi · Aussehen · Mehr). „Apps“ ist eine eigene Seite: Übersicht nach
 * Bereichen der Startseite, je App eine Detailseite mit allem, was zu ihr gehört (#apps/<id>). */
/* 8.0.8: „Mein Tag“ und „Statistik“ sind eigene Reiter (vorher in Franzi bzw. versteckt unter Heute) */
/* 8.0.21: aufgeräumt - neun Kategorien (Familie eigene Kategorie, „Mehr“ heißt „Gerät & Hilfe“). Am PC links mit
   einklappbaren Unterpunkten, am Handy unten nur die fünf häufigsten + „📂 Menü“ (alle Kategorien, einklappbar). */
/* 8.0.168: neu sortiert - erst der Alltag (Zeit, Mein Tag, Franzi), dann Inhalte (Apps, Franzi hüpft), dann „Ausprobieren“
   (alle TV-Apps hier spielen, Funktionen am Fernseher auslösen), Familie, Aussehen & Klang, Statistik, Gerät & Hilfe */
/* 8.0.271 (finale Runde): Jede App und jede Funktion mit eigenen Inhalten hat einen EIGENEN Menüeintrag, logisch gruppiert.
   Die App-Liste („🧩 Apps“) zeigt nur noch die gemeinsamen Schalter je App (an/aus, Zeit, Lernzeit, Bewegungspause,
   Bereich/Reihenfolge) und verlinkt mit „Einstellungen ›“ auf den Menüeintrag der App - keine versteckten Detailseiten mehr.
   Symbole sind im ganzen Menü eindeutig (Test: tests/test_eltern_menue.py). */
/* 8.1 (C1–C8): weniger Bereiche - Belohnungen in drei, Test-Werkzeuge als ein „Ausprobieren“ (nur Erweitert), Hüpfen in einem,
   alle eigenen Bilder unter Aussehen (kein eigener Reiter mehr), Zeiten in Mein Tag */
/* 9.1.1: elf statt dreizehn Kategorien und deutlich weniger Seiten. Ein Thema = eine Seite; lange Seiten haben oben Reiter (unterseiten):
   Filme stehen ganz in der Videothek, Musik und Hörbücher je auf einer Seite (Auswahl, Shop, Ordner …), das Bass-Abenteuer auf einer. */
/* 9.3.1: Was 9.2 und 9.3 dazukam, hat einen festen Platz: Shop-Übersicht, Briefe & Schatzkiste, Andenken, Franzis große Spiele. Lernen und Spiele sind getrennt */
const LEISTE = [["heute", "🏠", "Heute"], ["regeln", "⏰", "Zeit & Regeln"], ["meintag", "📋", "Mein Tag"],
                ["franzi", "🐾", "Franzi & Belohnungen"], ["apps", "🧩", "Apps"], ["medien", "📺", "Filme & Videos"], ["musik", "🎵", "Musik & Hörbücher"],
                ["lernen", "🎓", "Lernen"], ["spiele", "🎮", "Spiele & Malen"], ["familie", "👪", "Familie & Post"],
                ["online", "🛰️", "Online-Angebote"], ["statistik", "📊", "Statistik"], ["mehr", "⚙️", "Gerät & Aussehen"]];
const MENUE_SATZ = { heute: "Restzeit, Zeit schenken, sperren, Nachricht senden", apps: "Jede Kachel an oder aus, mit eigener Zeit", statistik: "Womit wie viel Zeit verging" };
const GROSSE_SPIELE = ["spiel-zauberstift", "spiel-insel", "spiel-tierrettung", "spiel-atelier", "spiel-fit"];
const HANDY_LEISTE = ["heute", "regeln", "apps", "meintag"];
const REITER = {
  regeln: { titel: "Zeit & Regeln", bereiche: ["zeit", "internet", "wecker", "erinnerungen"] },
  meintag: { titel: "Mein Tag", bereiche: ["meintag", "kalender", "aufgaben", "ranzen", "lesen", "wetter"] },
  franzi: { titel: "Franzi & Belohnungen", bereiche: ["belohnungen", "shop", "schatzkiste", "andenken", "gutscheine_sticker", "franzi", "witze"] },
  medien: { titel: "Filme & Videos", bereiche: ["videothek", "serien", "youtube"] },
  musik: { titel: "Musik & Hörbücher", bereiche: ["musik", "hoerbuecher", "bass_fortschritt", "kreativ", "lieder"] },
  lernen: { titel: "Lernen", bereiche: ["lernquiz", "news"] },
  spiele: { titel: "Spiele & Malen", bereiche: ["grosse_spiele", "retro", "huepfen_level", "handyspiele", "malen"] },
  familie: { titel: "Familie & Post", bereiche: ["profile", "post", "telegram", "fotoalbum", "drucken"] },
  online: { titel: "Online-Angebote", bereiche: ["schule", "kinderwelten", "radar"] },          /* 9.3.2: andere Projekte, klar getrennt */
  mehr: { titel: "Gerät & Aussehen", bereiche: ["geraet", "design", "klaenge", "sprache", "ausprobieren", "hilfe", "danke", "daten", "ordner", "bildplaetze"] },
};
/* Lesezeichen von früher führen weiter: alter Name → kategorie[/seite[/reiter]] */
const ALTE_SEITEN = { filme: "medien/videothek/freigeben", filme_musik: "musik/musik", gutenacht: "musik/hoerbuecher/nacht", mehr_alt: "mehr", technik: "mehr", inhalte: "apps",
                      huepfen: "spiele/huepfen_level", belohnung: "franzi", netz: "regeln/internet", aussehen: "mehr", bass: "musik/bass_fortschritt",
                      abend: "regeln/wecker", bilder: "familie/fotoalbum",
                      uploads: "mehr/bildplaetze", sterne: "franzi/belohnungen", motivation: "franzi/belohnungen/level",
                      gutscheine: "franzi/gutscheine_sticker", sticker: "franzi/gutscheine_sticker/sticker", mt_zeiten: "meintag/meintag/zeiten",
                      franzitest: "mehr/ausprobieren", probe_apps: "mehr/ausprobieren", testen: "mehr/ausprobieren",
                      huepfen_sets: "spiele/huepfen_level", bass_grafik: "mehr/bildplaetze",
                      netzwerk: "online", extras: "meintag/wetter", klassenkiste: "online/schule", spenden: "mehr/danke", app: "mehr/hilfe/app", ueber: "mehr/daten/ueber",
                      bass_linien: "musik/bass_fortschritt/songs", band_songs: "musik/bass_fortschritt/band", songbuch: "musik/bass_fortschritt/songbuch", bass_ecke: "musik/bass_fortschritt/songbuch" };
/* 9.3.1: Reiter, die eine eigene Seite geworden sind (Lesezeichen, Handbuch 9.3) */
const UMGEZOGEN = { "belohnungen/andenken": "franzi/andenken", "belohnungen/schatzkiste": "franzi/schatzkiste",
                    "extras/news": "lernen/news", "extras/wetter": "meintag/wetter", "extras/projekte": "online" };
/* 9.3.2: Was zusammengehört, ist von jeder Seite aus einen Tipp entfernt */
const PASST = { zeit: ["erinnerungen", "shop", "internet"], erinnerungen: ["meintag", "kalender", "belohnungen"], wecker: ["meintag", "hoerbuecher", "klaenge"], internet: ["youtube", "zeit"],
  meintag: ["aufgaben", "ranzen", "lesen", "wecker"], kalender: ["erinnerungen", "schatzkiste"], aufgaben: ["belohnungen", "meintag"], ranzen: ["schule", "meintag"], lesen: ["lernquiz", "meintag"], wetter: ["meintag", "news"],
  belohnungen: ["shop", "gutscheine_sticker", "andenken"], shop: ["belohnungen", "videothek", "serien", "musik", "hoerbuecher", "retro"], schatzkiste: ["kalender", "post"], andenken: ["grosse_spiele", "retro", "belohnungen"],
  gutscheine_sticker: ["belohnungen", "shop"], franzi: ["witze", "shop", "sprache"], witze: ["franzi", "lernquiz"], videothek: ["serien", "youtube", "shop"], serien: ["videothek", "shop"], youtube: ["videothek", "internet"],
  musik: ["hoerbuecher", "shop", "kreativ"], hoerbuecher: ["musik", "shop", "wecker"], bass_fortschritt: ["kreativ", "lieder"], kreativ: ["bass_fortschritt", "lieder"], lieder: ["kreativ", "klaenge"],
  lernquiz: ["lesen", "belohnungen", "drucken"], news: ["wetter", "internet"], grosse_spiele: ["andenken", "shop"], retro: ["shop", "andenken"], huepfen_level: ["grosse_spiele"], handyspiele: ["lernquiz"], malen: ["fotoalbum", "drucken"],
  schule: ["telegram", "ranzen", "kreativ"], kinderwelten: ["lernquiz", "radar"], radar: ["kinderwelten", "kalender"], profile: ["zeit", "design"], post: ["telegram", "profile"], telegram: ["post", "schule"],
  fotoalbum: ["malen", "drucken"], drucken: ["malen", "fotoalbum", "lernquiz"], geraet: ["klaenge", "hilfe"], design: ["profile", "geraet"], klaenge: ["wecker", "erinnerungen"], sprache: ["franzi", "hilfe"],
  ausprobieren: ["hilfe"], hilfe: ["ausprobieren", "danke"], daten: ["danke", "geraet"], danke: ["hilfe"] };
/* 8.0.33: Bereiche nur im „Erweiterten Modus“ (Gerät → 🛠️) - für den normalen Alltag nicht nötig */
const ERWEITERT = new Set(["ordner", "bildplaetze"]);    /* 8.1: C1 + C8; v9 P13: eigene Grafiken nur für Bastler */
const reiterVon = (bereich) => Object.keys(REITER).find((r) => REITER[r].bereiche.includes(bereich));
/** Adresse → [Kategorie, Seite, Reiter]; kennt auch alte Namen und Seiten, die umgezogen sind */
function aufloesen(r, b = null, t = null) {
  const alt = (x) => { const [r2, b2 = null, t2 = null] = ALTE_SEITEN[x].split("/"); return [r2, b2, t2]; };
  if (r === "menue" || r === "apps") return [r, b, t];
  const neu = UMGEZOGEN[`${b}/${t}`] || UMGEZOGEN[`${r}/${b}`];
  if (neu) { const [r2, b2 = null] = neu.split("/"); return [r2, b2, null]; }
  if (ALTE_SEITEN[r] === "apps") return ["apps", b, t];
  if (b && reiterVon(b)) return [reiterVon(b), b, t];
  if (b && ALTE_SEITEN[b]) return alt(b);
  if (LEISTE.some(([id]) => id === r)) return [r, b, t];
  if (ALTE_SEITEN[r]) return alt(r);
  return reiterVon(r) ? [reiterVon(r), r, b] : ["heute", null, null];
}

/* 8.1: Einschlaf-Protokoll - wann Gute Nacht anfing und wann der Sleep-Timer endete (≈ eingeschlafen) */
function schlafProtokoll() {
  const box = el("div", { class: "eh-liste" }, el("p", { class: "eh-app-stand", text: "Einen Moment …" }));
  const TAG = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
  hole("/api/eltern/schlaf").then((p) => {
    if (!p.naechte.length) { box.replaceChildren(el("p", { class: "eh-app-stand", text: "Noch keine Nacht mit Gute Nacht aufgezeichnet." })); return; }
    box.replaceChildren(el("h4", { text: "🌙 Einschlafen" + (p.schnitt_ende ? ` – im Schnitt Timer-Ende um ${p.schnitt_ende} Uhr` : "") }),
      ...p.naechte.slice(0, 7).map((n) => el("div", { class: "eh-eintrag" },
        el("b", { text: `${TAG[new Date(n.nacht + "T12:00").getDay()]} ${n.nacht.slice(8, 10)}.${n.nacht.slice(5, 7)}.` }),
        el("span", { text: ` ${n.start || "?"} – ${n.ende || "läuft/aus"}` }),
        n.titel ? el("small", { text: ` · ${n.titel}` }) : null)));
  }).catch((f) => box.replaceChildren(el("p", { text: "⚠️ " + f.message })));
  return box;
}

export function elternHandy(wurzel) {
  appStart();                       /* 8.0.280: Service Worker, Installieren */
  let teil = geteilt();             /* 8.0.280: aus einer anderen App geteilt (Link/Text) */
  let d = null;                     /* Daten vom Server (wird beim Speichern mitgeändert) */
  /* Adresse: #reiter oder #reiter/bereich (aufgeklappt); ein einzelner Bereichsname führt in seinen Reiter */
  function ausAdresse() {
    const [r, b, t] = aufloesen(...(decodeURIComponent((location.hash || "#heute").slice(1)) || "heute").split("/").map((x) => x || null));
    tabMerken(b, t);
    return { r, b: b || null };
  }
  let { r: seite, b: offen } = ausAdresse();
  const offenerBereich = () => offen;                          /* 8.0.146: für ausgelagerte Seiten */
  const vonAdresse = () => { if (d) { ({ r: seite, b: offen } = ausAdresse()); zeichne(); } };
  window.addEventListener("popstate", vonAdresse);   /* Zurück-Taste des Handys */
  window.addEventListener("hashchange", vonAdresse);
  /* 9.1.1: ein Link auf eine andere Seite beginnt oben (die Zurück-Taste behält ihre Stelle) */
  let linkGetippt = false;
  document.addEventListener("click", (e) => { linkGetippt = Boolean(e.target.closest?.('a[href^="#"]')); }, true);
  window.addEventListener("hashchange", () => { if (linkGetippt) scrollTo(0, 0); linkGetippt = false; });
  /* geheZu(reiter, bereich): liegt der Bereich in einer anderen Kategorie (oder fehlt der Reiter), geht es dorthin */
  function geheZu(ziel, bereich = null, reiter = null) {
    [ziel, bereich, reiter] = aufloesen(ziel || reiterVon(bereich) || bereich, ziel || reiterVon(bereich) ? bereich : null, reiter);
    tabMerken(bereich, reiter);
    seite = ziel; offen = bereich;
    history.pushState(null, "", "#" + [ziel, bereich, reiter].filter(Boolean).join("/"));
    zeichne();
    scrollTo(0, 0);
  }

  const erweitert = () => Boolean(d.einstellungen.eltern_ansicht?.erweitert);
  const sichtbar = (r) => (REITER[r]?.bereiche || []).filter((b) => erweitert() || !ERWEITERT.has(b));
  const nurErweitert = (x) => (erweitert() ? x : null);
  const familie = (opt) => speichere("familie", () => sende("/api/eltern/einstellungen", { einstellungen: { familie: d.familie } }), opt);
  const regeln = (opt) => speichere("zeit", () => sende("/api/eltern/einstellungen", { einstellungen: { zeit: d.regeln } }), opt);
  const apps = (opt) => speichere("apps", () => sende("/api/eltern/apps", { apps: d.apps }), opt);

  /* 5.2: Klang aus dem Archiv wählen - ▶ hört am Handy, 📺 am Fernseher. 6.0: dazu die eigenen Klänge aus dem Klang-Ordner */
  let probeTon = null;
  let auszeitAuf = false;                               /* 6.0: Auszeit-Minuten auf „Heute“ aufgeklappt */
  /* 6.9.40: eigene Klänge je Ordner ("" = allgemeiner Klang-Ordner, sonst eine Art) - je Sitzung einmal geholt */
  const eigeneCache = new Map(), eigeneFehlerJe = new Map();
  let eigeneKlaenge = null, eigeneFehler = "";          /* allgemeiner Ordner (wie bisher) */
  const ordnerVon = (art) => (art ? d?.einstellungen?.klaenge?.ordner_arten?.[art] : d?.einstellungen?.klaenge?.ordner) || "";
  function eigeneLaden(neu = false, art = "") {
    if (eigeneCache.has(art) && !neu) return Promise.resolve(eigeneCache.get(art));
    const fertig = (l, f) => { eigeneCache.set(art, l); eigeneFehlerJe.set(art, f); if (!art) { eigeneKlaenge = l; eigeneFehler = f; } return l; };
    if (!ordnerVon(art)) return Promise.resolve(fertig([], ""));
    return hole("/api/eltern/klaenge-eigen" + (art ? "?art=" + art : "")).then((r) => fertig(r.klaenge || [], ""))
      .catch((e) => fertig([], e.message));
  }
  function klangWahl(wert, bei, { leer = "🔔 Gong (Standard)", leerId = "gong", art = "", nurEigene = false } = {}) {      /* 6.8.10: eigene Vorgabe (Timer-Musik) */
    const liste = nurEigene ? [] : (d.klaenge || []).filter((k) => k.id !== leerId);
    const s = auswahl([["", leer], ...liste.map((k) => [k.id, `${k.symbol} ${k.name}`])], wert || "", (v) => bei(v || null));
    const artName = (a) => (d.klang_arten || []).find((x) => x.id === a);
    const ordner = [...new Set([art, ""])].filter((a) => a === "" || ordnerVon(a));
    const gruppen = new Map();
    const eigeneGruppe = (a, namen) => {
      gruppen.get(a)?.remove();
      const vorne = a ? `eigen@${a}:` : "eigen:";
      const bekannt = new Set(namen.map((k) => k.id));
      if (wert && String(wert).startsWith(vorne) && !bekannt.has(wert)) namen = [...namen, { id: wert, name: wert.slice(vorne.length) + " (fehlt im Ordner)" }];
      if (!namen.length) return;
      const titel = a ? `${artName(a)?.symbol || "📁"} ${artName(a)?.name || a}` : "🎵 Eigene Klänge";
      const g = el("optgroup", { label: titel }, ...namen.map((k) => { const o = el("option", { value: k.id, text: "🎵 " + k.name }); o.selected = k.id === wert; return o; }));
      gruppen.set(a, g);
      s.append(g);
    };
    for (const a of ordner) {
      eigeneGruppe(a, eigeneCache.get(a) || []);
      if (!eigeneCache.has(a)) eigeneLaden(false, a).then((l) => eigeneGruppe(a, l));
    }
    const id = () => s.value || leerId;
    const hoeren = el("button", { type: "button", class: "eh-knopf rund", text: "▶", title: "Am Handy anhören" });
    hoeren.addEventListener("click", (e) => {
      e.preventDefault();
      if (id() === "stumm") { zeige("Ohne Ton – hier gibt es nichts zu hören."); return; }
      if (!id()) { zeige("Der eingebaute Ton kommt nur vom Fernseher."); return; }
      try { probeTon?.pause(); } catch (_) { /* weiter */ }
      probeTon = new Audio("/api/klang?id=" + encodeURIComponent(id()));
      probeTon.play().catch(() => zeige("Das Handy spielt den Ton gerade nicht ab.", true));
    });
    const tv = knopf("📺", () => (id() === "stumm" || !id() ? Promise.resolve() : sende("/api/eltern/klang-test", { klang: id() })), "rund", "Am Fernseher ✔");
    tv.title = "Am Fernseher anhören";
    return el("span", { class: "eh-klang" }, s, hoeren, tv);
  }
  /* 8.0.4: Lied für Timer - eingebaute Lieder, ohne Lied, zufällig oder ein Klang (Archiv/eigener Ordner) */
  const MT_LIEDER = [["lied:zaehne", "🦷 Zahnputz-Lied"], ["lied:aufraeumen", "🧹 Aufräum-Lied"], ["lied:anziehen", "👕 Anzieh-Lied"],
                     ["lied:waschen", "🫧 Wasch-Lied"], ["lied:ruhig", "🌙 Ruhiges Lied"], ["lied:huepfen", "🐰 Hüpf-Lied"],
                     ["lied:marsch", "🥁 Marsch-Lied"], ["lied:eisenbahn", "🚂 Eisenbahn-Lied"], ["lied:tropfen", "💧 Tropfen-Lied"],
                     ["lied:sterne", "⭐ Sternen-Lied"], ["lied:tanz", "💃 Tanz-Lied"], ["lied:zufall", "🎲 Zufällig"], ["stumm", "🔇 Ohne Lied"]];
  function liedWahl(wert, bei, leer) {
    /* 8.0.85: auch der Ordner „Timer- & Routine-Musik“ (vorher nur der allgemeine Klang-Ordner) */
    const w = klangWahl(wert && !String(wert).startsWith("lied:") && wert !== "stumm" ? wert : "", bei, { leer, leerId: "", art: "timer" });
    const sel = w.querySelector("select");
    const g = el("optgroup", { label: "Eingebaute Lieder" }, ...MT_LIEDER.map(([v, t]) => { const o = el("option", { value: v, text: t }); o.selected = v === wert; return o; }));
    sel.insertBefore(g, sel.children[1] || null);
    if (wert === "stumm" || String(wert || "").startsWith("lied:")) sel.value = wert;
    return w;
  }
  /* ---------------------------------------------------------------- Anmelden */
  function anmelden(fehler = "") {
    const feld = el("input", { type: "password", inputmode: "numeric", autocomplete: "current-password", placeholder: "PIN", class: "eh-pin" });
    const box = el("div", { class: "eh-fehlertext", text: fehler });
    const form = el("form", { class: "eh-anmelden" },
      el("div", { class: "eh-logo", text: "📺" }), el("h1", { text: "FernsehFranzi" }), el("p", { class: "eh-hilfe", text: "Eltern-Bereich" }),
      feld, el("button", { class: "eh-knopf haupt", type: "submit", text: "Anmelden" }), box,
      el("a", { href: "/anleitung.pdf", target: "_blank", text: "📖 Anleitung (PDF)" }));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      try { setzeElternToken((await sende("/api/eltern/anmelden", { pin: feld.value })).token); laden(); }
      catch (err) { box.textContent = err.message; feld.value = ""; }
    });
    wurzel.replaceChildren(form);
    feld.focus();
  }

  /* v9: Die Formulare gehören zu der Person, die am Fernseher dran ist. Erst die ID, dann die Daten: Wechselt dazwischen
     jemand, lehnt der Server das Speichern ab (409), statt es der falschen Person zu geben. */
  const datenHolen = async () => {
    const { aktiv } = await hole("/api/eltern/profile"), neu = await hole("/api/eltern/daten");
    return { aktiv, neu };
  };
  addEventListener("ff-anderes-profil", () => setTimeout(() => {
    zeige("Am Fernseher schaut jetzt jemand anderes. Hier stehen nun die Einstellungen dieser Person.");
    laden();
  }, 1500));
  async function laden() {
    try { const g = await datenHolen(); d = g.neu; profilSetzen(g.aktiv); zuletztGeholt = JSON.stringify(d); inhalte.setzeDaten(d); appsSeiteTeil?.setzeDaten(d); statistikSeiteTeil?.setzeDaten(d); meinTagKartenTeil?.setzeDaten(d); zeitTeil?.setzeDaten(d); } catch (_) { return anmelden(); }
    suchListe = null;
    abzeichen(d);
    zeichne();
  }

  /* 8.0.267: Elternbereich frischt sich selbst auf (Sebastian 17.12.: „man muss immer erst neu einloggen, damit viele Dinge
     aktualisiert werden“). Alle 20 s und beim Zurückkehren in den Tab: neue Daten holen und NUR neu zeichnen, wenn sich
     etwas geändert hat - nie während getippt/gewählt wird oder kurz nach einer Bedienung (15 s), Scrollstand bleibt. */
  let letzteBedienung = Date.now();
  for (const art of ["pointerdown", "keydown", "input", "wheel", "touchstart"]) {
    addEventListener(art, () => { letzteBedienung = Date.now(); }, { passive: true, capture: true });
  }
  let auffrischenLaeuft = false, zuletztGeholt = "";
  async function auffrischen(sofort = false) {
    if (!d || document.hidden || auffrischenLaeuft || !wurzel.isConnected) return;
    const fokus = document.activeElement;
    if (fokus && /^(INPUT|TEXTAREA|SELECT)$/.test(fokus.tagName) || fokus?.isContentEditable) return;
    if (!sofort && Date.now() - letzteBedienung < 15000) return;
    if (wurzel.querySelector("dialog[open], .eh-editor-offen")) return;
    auffrischenLaeuft = true;
    try {
      const { aktiv, neu } = await datenHolen();
      const text = JSON.stringify(neu);
      if (text === zuletztGeholt && aktiv === leseProfil()) return;                 /* Server-Stand vergleichen (die Karten ergänzen d lokal um Vorgaben) */
      zuletztGeholt = text;
      const y = window.scrollY;
      d = neu; profilSetzen(aktiv); inhalte.setzeDaten(d); appsSeiteTeil?.setzeDaten(d); statistikSeiteTeil?.setzeDaten(d); meinTagKartenTeil?.setzeDaten(d); zeitTeil?.setzeDaten(d);
      abzeichen(d); suchListe = null;
      zeichne();
      window.scrollTo(0, y);
    } catch (_) { /* abgemeldet oder kein Netz: beim nächsten Mal wieder */ } finally { auffrischenLaeuft = false; }
  }
  setInterval(auffrischen, 20000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) auffrischen(true); });

  function zeichne() {
    appMenueCache = null;
    const inhalt = el("main", { class: `eh-inhalt seite-${seite}${offen ? " mit-bereich" : ""}` });
    if (seite !== "menue" && !LEISTE.some(([id]) => id === seite)) seite = "heute";
    const aktiv = seite;
    /* 8.0.2: unten (Handy) bzw. links (PC). 8.0.21: am PC Unterpunkte je Kategorie einklappbar (gemerkt), die aktive offen */
    const alleB = bereiche();
    const auf = offeneGruppen();
    const leiste = el("nav", { class: "eh-leiste" }, ...LEISTE.flatMap(([id, symbol, name]) => {
      const hatUnter = Boolean(sichtbar(id).length);
      const zu = hatUnter && !(auf.has(id) || id === aktiv);
      const a = el("a", { href: "#" + id, class: "eh-reiter" + (id === aktiv && !offen ? " an" : id === aktiv ? " an halb" : "") +
                          (HANDY_LEISTE.includes(id) ? " eh-handy" : "") + (hatUnter ? " eh-hat-unter" : "") },
        el("span", { text: symbol }), el("small", {}, ...(name === "Zeit & Regeln" ? ["Zeit", el("span", { class: "eh-lang", text: " & Regeln" })] : [name])));      /* am Handy ist unten nur Platz für „Zeit“ */
      a.addEventListener("click", (e) => { e.preventDefault(); geheZu(id); });
      if (hatUnter) {
        const pfeil = el("button", { type: "button", class: "eh-klapp" + (zu ? "" : " auf"), "aria-label": `${name} ${zu ? "aufklappen" : "zuklappen"}`, text: "›" });
        pfeil.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); gruppeUmschalten(id, zu); zeichne(); });
        a.append(pfeil);
      }
      const unter = zu ? [] : sichtbar(id).map((b) => {
        const u = el("a", { href: `#${id}/${b}`, class: "eh-unter" + (id === aktiv && offen === b ? " an" : "") },
          el("span", { text: alleB[b].symbol }), el("small", { text: alleB[b].titel }));
        u.addEventListener("click", (e) => { e.preventDefault(); geheZu(id, b); });
        return u;
      });
      return [a, ...unter];
    }));
    const menueKnopf = el("a", { href: "#menue", class: "eh-reiter eh-handy eh-nur-handy" + (aktiv === "menue" || !HANDY_LEISTE.includes(aktiv) ? " an" : "") },
      el("span", { text: "📂" }), el("small", { text: "Menü" }));
    menueKnopf.addEventListener("click", (e) => { e.preventDefault(); geheZu("menue"); });
    leiste.append(menueKnopf);
    leiste.prepend(el("div", { class: "eh-nur-pc eh-leiste-suche" }, suche()));
    const kopf = kopfZeile();
    if (seite === "heute") inhalt.append(...seiteHeute());
    else if (seite === "menue") inhalt.append(...seiteMenue(alleB));
    else if (seite === "statistik") inhalt.append(el("h2", { class: "eh-reiter-titel", text: "Statistik" }), ...seiteStatistik(), karteMeinTagZeiten(14), karteRetroStatistik());
    else if (seite === "apps") inhalt.append(...seiteApps());
    else inhalt.append(...seiteReiter(seite));
    wurzel.replaceChildren(kopf, leiste, inhalt, meldung);
  }

  function kopfZeile() {
    const h = d.heute, person = (d.empfaenger || []).length > 1 ? d.empfaenger.find((p) => p.id === leseProfil()) : null;
    const wer = person ? el("a", { href: "#familie/profile", class: "eh-chip eh-wer", title: "Alle Einstellungen gelten für diese Person", text: `👤 ${person.name}` }) : null;   /* v9 P13 */
    wer?.addEventListener("click", (e) => { e.preventDefault(); geheZu("familie", "profile"); });
    return el("header", { class: "eh-kopf" }, el("b", {}, "📺", el("span", { class: "eh-marke-name", text: " FernsehFranzi" })), el("span", { class: "eh-kopf-rechts" }, wer,
      el("span", { class: "eh-chip" + (d.gesperrt ? " rot" : ""), text: d.gesperrt ? "gesperrt" : h.ohne_limit ? "ohne Limit" : `${h.rest_min ?? "–"} min übrig` })));
  }

  /* 8.0.21: einklappbare Gruppen (am PC gemerkt) und das Handy-Menü */
  function offeneGruppen() {
    try { return new Set(JSON.parse(localStorage.getItem("eh-gruppen") || "[]")); } catch (_) { return new Set(); }
  }
  function gruppeUmschalten(id, auf) {
    const g = offeneGruppen();
    if (auf) g.add(id); else g.delete(id);
    try { localStorage.setItem("eh-gruppen", JSON.stringify([...g])); } catch (_) { /* egal */ }
  }
  /* 8.0.271: Suche (am Handy im Menü, am PC oben in der Seitenleiste). v9: findet jede einzelne Einstellung (eltern-suche.js) */
  let suchListe = null;
  const setzeUeberall = () => { for (const t of [inhalte, appsSeiteTeil, statistikSeiteTeil, meinTagKartenTeil, zeitTeil]) t?.setzeDaten(d); };
  function suchVerzeichnis() {
    if (suchListe) return suchListe;
    const echt = d;
    d = structuredClone(d);                                              /* die Karten ergänzen beim Bauen Vorgaben */
    setzeUeberall();
    try {
      suchListe = ohneSpuren(() => {
        const alleB = bereiche();
        return verzeichnis(LEISTE.flatMap(([rid, symbol, name]) => [
          { symbol, titel: name, ort: "Kategorie", ziel: [rid, null], bauen: rid === "heute" ? seiteHeute : rid === "statistik" ? seiteStatistik : null },
          ...(REITER[rid]?.bereiche || []).filter((b) => sichtbar(rid).includes(b) || b === "bildplaetze").map((b) => ({
            symbol: alleB[b].symbol, titel: alleB[b].titel, text: alleB[b].text, ort: name, ziel: [rid, b], bauen: sichtbar(rid).includes(b) ? () => [alleB[b].vorspann?.(), ...[].concat(alleB[b].inhalt())].filter(Boolean) : null }))]));
      });
    } finally { d = echt; setzeUeberall(); }
    suchListe.push(...appsSeiteTeil.appTreffer("").map((x) => ({ ...x, wort: x.titel.toLowerCase(), rang: 0 })));
    return suchListe;
  }
  const suche = () => suchFeld({ liste: suchVerzeichnis, geheZu, wurzel });
  function seiteMenue(alleB) {
    const auf = offeneGruppen();
    return [el("h2", { class: "eh-reiter-titel", text: "Menü" }), el("div", { class: "eh-nur-handy-block" }, suche()),
      ...LEISTE.map(([id, symbol, name]) => {
        const unter = sichtbar(id);
        const kopfLink = el("a", { href: "#" + id, class: "eh-menue-kopf" }, el("span", { text: symbol }), el("div", {}, el("b", { text: name }), el("small", { text: MENUE_SATZ[id] || "" })));
        kopfLink.addEventListener("click", (e) => { e.preventDefault(); geheZu(id); });
        if (!unter.length) return el("div", { class: "eh-karte eh-menue-gruppe" }, kopfLink);
        const det = el("details", { class: "eh-karte eh-menue-gruppe" }, el("summary", {}, el("span", { text: symbol }), el("div", {}, el("b", { text: name }),
          el("small", { text: unter.map((b) => alleB[b].titel).join(" · ") }))),
          ...unter.map((b) => {
            const a = el("a", { href: `#${id}/${b}`, class: "eh-menue-punkt" }, el("span", { text: alleB[b].symbol }),
              el("div", {}, el("b", { text: alleB[b].titel }), el("small", { text: alleB[b].status || alleB[b].text })));
            a.addEventListener("click", (e) => { e.preventDefault(); geheZu(id, b); });
            return a;
          }));
        det.open = auf.has(id);
        det.addEventListener("toggle", () => gruppeUmschalten(id, det.open));
        return det;
      })];
  }

  /* ================================================================ 4.5: Menü und Bereiche */
  /* 9.1.1: Ist der Shop an, aber nichts gratis, hört das Kind womöglich nichts - das steht schon in der Übersicht */
  function musikStand() {
    const m = d.archiv?.musik || {}, frei = Object.values(m.freigaben || {}), gratis = frei.filter((x) => x?.gratis).length, shop = d.einstellungen.musikshop?.an;
    if (!m.ordner) return { status: "noch kein Ordner" };
    return { status: shop ? (gratis ? `Shop an · ${gratis} gratis` : "Shop an, aber nichts ist gratis") : `${frei.length} freigegeben`, warn: Boolean(shop && !gratis) };
  }

  function bereiche() {
    const tg = d.einstellungen.telegram || {};
    const blockiert = Object.entries(d.domains || {}).filter(([h, x]) => x.blockiert > 0 && !(d.einstellungen.whitelist?.zusatz || []).includes(h)).length;
    const r = () => seiteRegeln(), m = () => seiteMehr();
    const gn = d.apps.find((a) => a.id === "gute-nacht");
    const eigeneBilder = (f) => { const n = (d.bildplaetze || []).filter((b) => b.eigen && f(b)).length; return n ? `${n} eigene` : ""; };
    const anAus = (x) => (x ? "an" : "aus");
    /* Jeder Eintrag: symbol, titel, text (ein Satz, worum es geht), status (kurz), inhalt() → Karten.
       apps: die Kacheln der Startseite, die hierher gehören - oben steht ihr Schalter und „Zeit & Regeln ›“ */
    return {
      /* ---------------------------------------------------------------- Zeit & Regeln */
      zeit: { symbol: "⏳", titel: "Zeit, Zusatzzeit & Sperrzeiten", text: "Wie viel Zeit je Art, Zusatzzeit schenken, wann Pause ist, Ferien.",
              status: `${d.regeln.budget_min.schultag} / ${d.regeln.budget_min.frei} min am Tag` + (d.erst_dann?.aktiv ? " · Erst-dann" : ""),
              inhalt: () => zeitTeil.karten() },                                                 /* 8.1: eltern-zeit.js */
      erinnerungen: { symbol: "🔔", titel: "Erinnerungen & Pausen", text: "Erinnerungen zur Uhrzeit und Bewegungspausen.",
                      status: ((n) => n === 1 ? "1 Erinnerung" : `${n} Erinnerungen`)((d.familie.erinnerungen || []).length), inhalt: () => { const x = r(); return [x.erinnerungen, x.bewegung]; } },
      wecker: { symbol: "🌅", titel: "Wecker", text: "Weckzeiten, Grenzen für das Kind, Wecktöne.", apps: ["spiel-wecker"],
                status: "", inhalt: () => [r().wecker] },
      /* ---------------------------------------------------------------- Mein Tag */
      meintag: { symbol: "📝", titel: "Listen (Routinen)", text: "Morgen- und Abend-Listen zum Abhaken, Timer, Lieder, Erinnerungen.", apps: ["spiel-meintag"],
                 status: d.meintag.aktiv ? `${d.meintag.routinen.length === 1 ? "1 Liste" : d.meintag.routinen.length + " Listen"} · ${d.meintag.aufgaben.length === 1 ? "1 Aufgabe" : d.meintag.aufgaben.length + " Aufgaben"}`
                   : d.meintag.routinen.length || d.meintag.aufgaben.length ? "angelegt, aber aus" : "aus",
                 warn: !d.meintag.aktiv && Boolean(d.meintag.routinen.length || d.meintag.aufgaben.length),
                 inhalt: () => unterseiten("meintag", [["listen", "📝 Listen", karteMeinTag()], ["eigenes", "🧒 Vom Kind", meinTagKartenTeil.karteEigenes()], ["zeiten", "📈 Zeiten & Verlauf", karteMeinTagZeiten(30)]]) },                    /* 8.1: C4 - Zeiten & Verlauf gleich darunter */
      aufgaben: { symbol: "🧹", titel: "Ämter & Aufgaben", text: "Aufgaben an bestimmten Tagen, die ihr bestätigt.",
                  status: d.meintag.aufgaben.length ? (d.meintag.aufgaben.length === 1 ? "1 Aufgabe" : `${d.meintag.aufgaben.length} Aufgaben`) : "keine", inhalt: () => [karteAufgaben()] },
      ranzen: { symbol: "🎒", titel: "Ranzen-Check", text: "Packliste aus dem Stundenplan.", status: anAus(d.meintag.ranzen?.aktiv),
                inhalt: () => [karteRanzen()] },
      lesen: { symbol: "📖", titel: "Lesen üben", text: "Vorlesen mit Lesepass und Tagesziel.", status: anAus(d.meintag.lesen?.aktiv),
               inhalt: () => [karteLesen()] },
      /* ---------------------------------------------------------------- Belohnungen */
      /* 8.1: C5 - Diamanten, Level und Franzis Aufgaben zusammen; Gutscheine und Sticker zusammen; der Shop bleibt bei Franzi.
         Das Kind sieht alles davon in der Kachel „Mein Konto“ (Reiter Diamanten, Sticker, Gutschein). */
      belohnungen: { symbol: "💎", titel: "Diamanten, Level & Aufgaben", text: "Wofür es wie viele Diamanten gibt, was die Level bringen, Franzis Tagesaufgaben und Schatztruhe; Kachel „Mein Konto“.",
                     apps: ["spiel-konto", "spiel-aufgaben"],
                     status: d.meintag.aktiv ? `💎 ${d.meintag_heute?.sterne ?? 0} · Level ${d.meintag_heute?.level ?? 1}` : "",
                     inhalt: () => unterseiten("belohnungen", [["wofuer", "💎 Wofür?", [karteSterne(), karteBelohnungen(d, einstellung), seiteRegeln().lernbonus]], ["level", "⭐ Level & Aufgaben", karteMotivation()], ["konto", "📒 Konto", karteDiamanten()]]) },
      gutscheine_sticker: { symbol: "🎟️", titel: "Gutscheine & Sticker", text: "Gutscheine für Spielzeit, Bildschirmzeit, Nachrichten verschenken; Sticker-Album und eigene Sticker. Eingelöst und angesehen wird in „Mein Konto“.",
                            status: `🌟 ${(d.sticker || []).filter((s) => s.seit).length} von ${(d.sticker || []).length}`,
                            inhalt: () => { const x = m(); return unterseiten("gutscheine_sticker", [["gutscheine", "🎟️ Gutscheine", x.gutscheine], ["sticker", "🌟 Sticker", [x.stickerEigen, x.sticker]]]); } },
      /* ---------------------------------------------------------------- Franzi */
      franzi: { symbol: "💚", titel: "Franzi als Haustier", text: "Laune vorgeben, ein- und ausschalten, Abenteuer-Pause, Geburtstag, was Franzi sagt.", apps: ["spiel-franzi"],
                status: anAus(d.franzi.aktiv), inhalt: () => [karteFranziLaune(), karteFranzi(), karteFranziLaerm(), karteSprueche()] },
      shop: { symbol: "🛍️", titel: "Shop & Preise", text: "Alle Regale im Shop auf einen Blick, Diamanten gegen Zeit, eure Angebote (Eis essen …), Preise für Franzis Sachen.", apps: ["spiel-shop"],
              status: (() => { const n = (d.shop_regale || []).length; return n ? `${n} ${n === 1 ? "Regal" : "Regale"} offen` : "nur Franzis Sachen"; })(),
              inhalt: () => unterseiten("shop", [["regale", "🛒 Alle Regale", [karteRegale(d, geheZu), karteZeittausch(d, einstellung)]], ["franzi", "👗 Angebote & Franzis Sachen", karteShop()]]) },
      schatzkiste: { symbol: "✉️", titel: "Briefe & Schatzkiste", text: "Eurem Kind einen Überraschungsbrief für einen bestimmten Tag schreiben, Zeitkapseln ansehen.", apps: ["spiel-schatzkiste"],
                     status: "", inhalt: () => karteSchatzkiste() },
      andenken: { symbol: "🏺", titel: "Andenken & Ziele", text: "Was euer Kind in den Spielen geschafft hat und was es dafür gibt, auch Abzeichen aus Retro-Spielen.",
                  status: "", inhalt: () => [karteAndenken()] },

      /* ---------------------------------------------------------------- Lernen */
      lernquiz: { symbol: "✏️", titel: "Lernort", text: "Lernbericht, Klasse und Fächer, Tagesrunde, Aufgaben-Pakete, eigene Aufgaben und Quizfragen, Englisch-Wörter aus der Schule und Urkunden.", apps: ["spiel-lernen"],
                  status: (() => { const n = (d.einstellungen.inhalte?.englisch || []).length; return n ? `${n} eigene Wörter` : ""; })(),
                  inhalt: () => [lernKarten(), karteQuizfragen(), karteEnglischWoerter()] },
      news: { symbol: "📰", titel: "Kinder-News", text: "Nachrichten für Kinder aus Quellen, die ihr selbst eintragt.", apps: ["spiel-news"], status: (d.news?.feeds || []).length ? "" : "noch keine Quelle", inhalt: () => [karteNews()] },
      /* ---------------------------------------------------------------- Online-Angebote (9.3.2) */
      schule: { symbol: "🏫", titel: "Klassenkiste", text: "Schul-Plattform: Stundenplan, Hausaufgaben, Termine und Nachrichten der Klasse.", apps: ["spiel-schule", "klassenkiste"],
                status: d.schule?.aktiv ? "Schul-Seite an" : "Konto nötig, Grundfunktionen kostenlos", vorspann: () => angebot("schule"), inhalt: () => karteSchule() },
      kinderwelten: { symbol: "📚", titel: "Kinderwelten", text: "Geschichten, Rätsel, Detektivfälle und Abenteuer der Familienfabrik.", apps: ["spiel-kinderwelten", "spiel-detektiv", "kinderwelten"],
                      status: d.kinderwelten?.aktiv ? "an" : "kostenlos, ohne Konto", vorspann: () => angebot("kinderwelten"), inhalt: () => [karteKinderwelten()] },
      radar: { symbol: "🗺️", titel: "Familienradar", text: "Ausflugstipps für Familien, auch für Regentage.", apps: ["spiel-radar"],
               status: d.radar?.aktiv ? "an" : "kostenlos, ohne Konto", vorspann: () => angebot("radar"), inhalt: () => [karteRadar()] },
      /* ---------------------------------------------------------------- Spiele */
      grosse_spiele: { symbol: "🏝️", titel: "Franzis große Spiele", text: "Zauberstift, Inselreise, Tierrettung, Modeatelier und Fit mit Franzi: an oder aus, und wie weit euer Kind ist.",
                       apps: GROSSE_SPIELE, status: "", inhalt: () => [karteAndenken(GROSSE_SPIELE)] },
      retro: { symbol: "👾", titel: "Retro-Spiele", text: "Welche Konsolen und Spiele euer Kind sieht, Lieblingsspiele, Rekorde – und wie lange es was gespielt hat.",   /* 8.1 */
               apps: ["games"], status: "", inhalt: () => [...kartenRetro(), karteRetroAbzeichen(), karteRetroStatistik(), karteScraper()] },
      /* 8.1: C2 - alles zu Franzi hüpft an einem Ort: Level, Figuren, Welten, Gegner, Texturen, Kacheln */
      huepfen_level: { symbol: "🦘", titel: "Franzi hüpft", text: "Eigene Level malen und verknüpfen, eigene Spielfigur, Welten, Gegner, Texturen und Kacheln.", apps: ["spiel-huepfen"],
                       status: eigeneBilder((b) => b.gruppe === "Franzi hüpft") || "",
                       inhalt: () => [karteHuepfenLevel(), karteHuepfenFiguren(), karteHuepfenSets(), karteHuepfenGegner(), ...(erweitert() ? [...karteHuepfenTexturen(), karteHuepfenKacheln()] : [])] },
      malen: { symbol: "🖍️", titel: "Malen & Ausmalbilder", text: "Gemalte Bilder ansehen und löschen, eigene Ausmalbilder hochladen.", apps: ["spiel-malen"],
               status: "", inhalt: () => [m().bilder, karteAusmalbilder()] },
      witze: { symbol: "😂", titel: "Witze", text: "Eigene Witze, die Franzi in ihrem Zimmer erzählt.",
               status: (() => { const i = d.einstellungen.inhalte || {}; const n = (i.witze || []).length; return n ? `${n} eigene` : ""; })(),
               inhalt: () => [karteWitze()] },
      handyspiele: { symbol: "📱", titel: "Mit Handys spielen", text: "Spiele, bei denen alle mit dem eigenen Handy mitspielen.", apps: ["spiel-handys"],
                     status: anAus(d.einstellungen.handyspiele?.aktiv), inhalt: () => [m().handyspiele] },
      /* ---------------------------------------------------------------- Bass & Musik */
      bass_fortschritt: { symbol: "🎸", titel: "Bass-Abenteuer", text: "Wie weit euer Kind ist, eigene Songs und Tabs, Band-Songs für die Bühne, Songbuch.", apps: ["spiel-bassabenteuer"],
                          status: (d.band_songs || []).length ? `${d.band_songs.length} Band-Songs` : "",
                          inhalt: () => unterseiten("bass_fortschritt", [["stand", "📈 Fortschritt", karteBassFortschritt()], ["songs", "🎼 Meine Songs", karteEigeneLinien()], ["band", "🤘 Band-Songs", karteBandSongs()], ["songbuch", "📒 Songbuch", seiteBass()]]) },
      lieder: { symbol: "🥁", titel: "Lied-Bastler", text: "Eigene Lieder, Aufnahmen und der Ordner für Samples.", apps: ["spiel-lieder"],
                status: "", inhalt: () => [karteLiedBastler(), karte("🥁 Eigene Samples", hilfe("Den Ordner für eigene Samples tragt ihr bei den Klängen ein."),
                  knopf("🔊 Klänge & Lautstärke öffnen ›", () => { geheZu("mehr", "klaenge"); return Promise.resolve(); }, "leise", ""))] },
      /* ---------------------------------------------------------------- Filme & Hören */
      youtube: { symbol: "▶️", titel: "YouTube", text: "Kategorien, Kanäle und Videos, die euer Kind sehen darf.",
                 apps: ["youtube", ...d.apps.filter((a) => a.typ === "youtube" && a.id !== "youtube").map((a) => a.id)],
                 status: ((n) => n === 1 ? "1 Kategorie" : `${n} Kategorien`)((d.youtube?.kategorien || []).length), inhalt: () => [karteYoutube()] },
      videothek: { symbol: "🍿", titel: "Videothek", text: "Alles zu Filmen: freigeben, Preise und Regeln, Cover, was geschaut wurde.",
                   apps: ["archiv-video"], status: "", inhalt: () => [karteVideothek({ geheZu, freigeben: [karteArchiv("video")], infos: [karteMetadaten("video"), karteMedien("video")] })] },
      serien: { symbol: "📼", titel: "Serien", text: "Serien-Ordner, Preise je Folge und Serie, Grenzen am Tag.", apps: [], status: "", inhalt: () => [karteSerien({ geheZu })] },
      /* ---------------------------------------------------------------- Musik & Hörbücher (9.1.1) */
      musik: { symbol: "🎶", titel: "Musik", text: "Was euer Kind hören darf, Musik-Shop, Cover, Playlisten.", apps: ["archiv-musik"], ...musikStand(),
               inhalt: () => { const t = shopTeil("musik", { d, ordner: (neu) => ordnerFeld("archiv-musik", "Musik-Ordner", neu) });
                 return unterseiten("musik", [["auswahl", "🎁 Auswahl", t.auswahl], ["shop", "🛍️ Shop", t.shop], ["playlisten", "📋 Playlisten", kartePlaylisten()], ["infos", "🖼️ Cover & Infos", [karteMetadaten("musik"), karteMedien("musik")]],
                   ["ordner", "📁 Ordner", karte("📁 Woher kommt die Musik?", t.ordner)]]); } },
      hoerbuecher: { symbol: "🎧", titel: "Hörbücher & Gute Nacht", text: "Was euer Kind hören darf, Hörbuch-Shop, Einschlafen mit Timer.", apps: ["gute-nacht"],
                     status: gn?.start ? (d.einstellungen.musikshop?.hoerbuch_an ? "Shop an" : "") : "noch kein Ordner", warn: !gn?.start,
                     inhalt: () => { const t = shopTeil("hoerbuch", { d, ordner: (neu) => ordnerFeld("app-gute-nacht", "Hörbuch-Ordner", neu) });
                       return unterseiten("hoerbuecher", [["auswahl", "🎁 Auswahl", t.auswahl], ["shop", "🛍️ Shop", t.shop], ["nacht", "🌙 Gute Nacht", r().gutenacht], ["ordner", "📁 Ordner", karte("📁 Woher kommen die Hörbücher?", t.ordner)]]); } },
      /* ---------------------------------------------------------------- Internet & Netzwerk */
      internet: { symbol: "🛡️", titel: "Internetseiten", text: "Kinder-Browser, welche Seiten der Fernseher laden darf, Fragen an euch.", apps: ["spiel-browser"],
                  status: blockiert ? `${blockiert} blockiert` : "", warn: blockiert > 0, inhalt: () => { const x = m(); return unterseiten("internet", [["browser", "🧒 Kinder-Browser", [karteBrowser(), karteFragen()]], ["seiten", "🛡️ Erlaubte Seiten", [x.internet, x.zusatz]]]); } },
      wetter: { symbol: "🌤️", titel: "Wetter", text: "Wetter und Regen für euren Ort, auch im Morgen-Blick.", apps: ["spiel-wetter"], status: "", inhalt: () => [karteWetter()] },
      /* ---------------------------------------------------------------- Familie & Fotos */
      profile: { symbol: "👥", titel: "Wer schaut fern?", text: "Name, Schutzstufe, Oberfläche und Franzi. Auch für Geschwister und Erwachsene.",   /* v9 P13 */
                 status: (d.empfaenger || []).length > 1 ? `${d.empfaenger.length} Personen` : "",
                 inhalt: () => [karteProfile({ geaendert: stillNeu, geheZu, nameSetzen: (n) => sende("/api/eltern/einstellungen", { einstellungen: { name: n } }) })] },
      telegram: { symbol: "💬", titel: "Telegram & Kontakte", text: "Bots, Befehle, Klassenkiste im Chat, Freunde freigeben, mitlesen, Hilfe-Knopf.", apps: ["spiel-hilfe"],
                  status: Object.keys(d.telegram_stoerung || {}).length ? "Knöpfe und Befehle kommen nicht an" : tg.aktiv ? `${(tg.chats || []).length} Kontakte` : "aus", warn: Boolean(Object.keys(d.telegram_stoerung || {}).length), inhalt: () => [m().telegram, karteHilfe()] },
      post: { symbol: "📮", titel: "Postfach", text: "E-Mail, Telegram, Familie und Umfragen je Person: lesen, freigeben, schreiben, Kontakte.",   /* 8.0.304; v9 */
              apps: ["spiel-nachrichten"], status: postWartet(), warn: Boolean(postWartet()), inhalt: () => kartenPostfach({ geheZu, geaendert: postGeaendert }) },
      drucken: { symbol: "🖨️", titel: "Drucken", text: "Euer Kind schickt Bilder, Fotos und Urkunden – gedruckt wird erst, wenn ihr ja sagt.",   /* 9.0.4 */
                 status: d.druck_bitten ? (d.druck_bitten === 1 ? "1 Blatt wartet" : `${d.druck_bitten} Blätter warten`) : d.einstellungen.drucken?.aktiv ? "an" : "aus", warn: Boolean(d.druck_bitten),
                 inhalt: () => [karteDruckBitten({ geaendert: laden }), karteDrucker({ einst: d.einstellungen.drucken, geaendert: laden })] },
      fotoalbum: { symbol: "🖼️", titel: "Fotoalbum & Speicher", text: "Familienfotos am Fernseher, Speicherplatz für Bilder und Aufnahmen.", apps: ["spiel-fotoalbum"],
                   status: d.speicher ? `${d.speicher.belegt_mb} von ${d.speicher.limit_mb} MB` + (d.speicher.voll ? " – voll" : "") : "", warn: Boolean(d.speicher?.voll),
                   inhalt: () => [m().fotoalbum] },
      /* ---------------------------------------------------------------- Aussehen & Klang */
      design: { symbol: "🌈", titel: "Farben & Themes", text: "Themes und Ansichten der Startseite, eigene Hintergründe.", apps: ["spiel-gestalten"],
                status: `${d.design.erlaubt.length} Themes`, inhalt: () => [karteDesign(), karteHintergruende(), eigeneGrafikHinweis()] },
      klaenge: { symbol: "🔊", titel: "Klänge & Lautstärke", text: "Lautstärke, Klang je Ereignis, Ordner für eigene Klänge, Hintergrundmusik.",
                 status: Object.values(d.einstellungen.klaenge?.ereignisse || {}).some(Boolean) ? "eigene Auswahl" : "",
                 inhalt: () => { const x = r(); return unterseiten("klaenge", [["laut", "🔊 Lautstärke", [x.lautstaerke, karteMusik()]], ["ereignisse", "🔔 Klang je Ereignis", karteKlangEreignisse()], ["eigene", "📁 Eigene Klänge", karteEigeneKlaenge()]]); } },
      /* ---------------------------------------------------------------- Eigene Bilder */
      /* 8.1: C2 - alle Bild-Plätze an einem Ort (Räume, Postkarten, Franzi, Spiele, Bass) */
      bildplaetze: { symbol: "🖌️", titel: "Eigene Grafiken", text: "Einen ganzen Bildersatz wählen oder einzelne Bilder von Räumen, Franzi und Spielen ersetzen, mit Vorlagen zum Ausmalen.",
                     status: eigeneBilder(() => true), inhalt: () => (erweitert() ? [karteBildersatz({ geaendert: laden }), ...[].concat(karteBildplaetze()), ...[].concat(karteBildplaetze("bass"))]
                       : [karteErweitert()]) },
      /* ---------------------------------------------------------------- Gerät & Hilfe */
      geraet: { symbol: "🔧", titel: "Gerät", text: "Updates, Bild & Auflösung, Bildschirmschoner, Standby, Bluetooth, Sicherung, Neustart.",
                status: `Version ${d.version || ""}` + (d.update?.neu ? ` · 🆕 ${d.update.version} verfügbar` : ""), warn: Boolean(d.update?.neu),
                inhalt: () => { const x = m(); return unterseiten("geraet", [["geraet", "🔧 Gerät", [karteUpdate(), x.geraet, karteErweitert()]], ["bild", "🖥️ Bild", [karteAufloesung(), karteBildschirm()]], ["zubehoer", "🎮 Zubehör", [x.bluetooth, karteFernbedienung(), karteTablett()]],
                  ["sicher", "💾 Sicherung & HTTPS", [x.sicherung, karteHttps()]]]); } },
      kreativ: { symbol: "✍️", titel: "Meine Musik", text: "Alles, was euer Kind im Musikstudio gemacht hat – Löschen-Bitten beantworten, Lieder lesen, Auftritte anhören.",   /* 8.0.296; 8.1 */
                 apps: ["spiel-musikstudio", "spiel-karaoke"], status: d.musik_bitten ? `🕓 ${d.musik_bitten} ${d.musik_bitten === 1 ? "Bitte" : "Bitten"}` : "",
                 warn: Boolean(d.musik_bitten), inhalt: () => [karteMeineMusik(), karteKreativ()] },
      kalender: { symbol: "📅", titel: "Kalender", text: "Termine, Geburtstage und Vorfreude für den Kalender eures Kindes – Erinnerungen am Fernseher.",   /* 8.0.289 */
                  apps: ["spiel-kalender"], status: "", inhalt: () => [karteKalender(d)] },
      sprache: { symbol: "🎤", titel: "Sprachsteuerung", text: "Euer Kind sagt „Musik“, „zurück“ oder „Ja“ – erkannt nur auf dem Fernseher, ohne Internet.",   /* 8.0.286 */
                 status: d.einstellungen.sprache?.aktiv ? "an" : "aus", inhalt: () => [karteSprache(d)] },
      ordner: { symbol: "📁", titel: "Ordner & Quellen", text: "Alle freigegebenen Ordner: Filme, Musik, Hörbücher, Fotos, Wecktöne, Hintergründe, Klänge.",
                status: (() => { const n = ordnerListe().filter((o) => o.wert).length; return `${n} von ${ordnerListe().filter((o) => !o.verweis).length} eingetragen`; })(),
                inhalt: () => [karteOrdner(), karte("🔊 Eigene Klänge", hilfe("Den Klang-Ordner und die Ordner je Art stellt ihr bei den Klängen ein."),   /* v9: nur noch an einem Ort */
                  knopf("Klänge & Lautstärke öffnen ›", () => { geheZu("mehr", "klaenge"); return Promise.resolve(); }, "leise", ""))] },
      /* 8.1: C1 - an einem Ort; 9.0.8: für alle, nur die Werkzeuge für Bastler bleiben in „Erweitert“ */
      ausprobieren: { symbol: "👀", titel: "Fernseher ansehen", text: "Den Fernseher eures Kindes mit allen Kacheln ansehen und jede App hier ausprobieren. Zählt nicht für euer Kind.",
                      status: "", inhalt: () => [karteFernseher(), karteAusprobieren(), nurErweitert(karteTesten()), nurErweitert(karteFranziTest())] },
      danke: { symbol: "💛", titel: "Unterstützen & Weitersagen", text: "Spenden, den Link weitergeben, Fehler und Ideen melden.", status: "", inhalt: () => unterstuetzenKarten({ zeige }) },
      /* v9 P15: Datenseite und Lizenzen */
      daten: { symbol: "🔒", titel: "Eure Daten & Lizenzen", text: "Was gespeichert ist, wer es sieht, was das Haus verlässt; Version, Quellen und Lizenzen.",
               status: "", inhalt: () => unterseiten("daten", [["daten", "🔒 Eure Daten", kartenDaten()], ["ueber", "⚖️ Über und Lizenzen", kartenUeber(d.version)]]) },
      hilfe: { symbol: "❓", titel: "Hilfe & Anleitungen", text: "Handbuch, Kurzanleitung, Anleitung für Kinder, diese Seite als App aufs Handy.",
               status: "", inhalt: () => unterseiten("hilfe", [["lesen", "📖 Anleitungen", [m().anleitungen, karte("So funktioniert diese Seite",
                 hilfe("Am Handy unten: Heute, Zeit & Regeln, Apps, Mein Tag und „📂 Menü“ mit allen Kategorien und der Suche. Am PC links alle Kategorien – der Pfeil klappt die Unterpunkte auf und zu, oben sucht ihr nach jeder Einstellung. Lange Seiten haben oben Reiter."),
                 hilfe("Jede App mit eigenen Inhalten hat einen eigenen Menüeintrag. Unter „🧩 Apps“ stellt ihr für alle Apps dasselbe ein: an/aus, Zeit, Lernzeit, Bewegungspause, Bereich und Reihenfolge."),
                 hilfe("Es gibt keine Speichern-Knöpfe: Jede Änderung wird kurz nach der Eingabe gespeichert, unten erscheint „Gespeichert ✔“. Nur lange Textlisten haben einen eigenen Knopf."),
                 hilfe("Die Seite geht nur im Heimnetz. Von unterwegs steuert ihr den Fernseher über Telegram (/status, /zeit 30 …)."))]], ["app", "📲 Als App aufs Handy", karteApp(d, zeichne, sende)]]) },
    };
  }

  /* v9 P13: ohne erweiterten Modus steht nur da, dass eigene Bilder weiter gelten */
  function eigeneGrafikHinweis() {
    const n = (d.bildplaetze || []).filter((b) => b.eigen).length;
    if (erweitert() || !n) return null;
    return karte("Eigene Grafiken", el("p", { class: "eh-app-stand", text: n === 1 ? "Am Fernseher ist 1 Bild von euch aktiv und bleibt es." : `Am Fernseher sind ${n} Bilder von euch aktiv und bleiben es.` }),
      el("p", { class: "eh-hilfe", text: "Zum Ändern schaltet ihr unter Gerät den erweiterten Modus ein." }),
      el("div", { class: "eh-reihe" }, knopf("Zum Schalter ›", () => { geheZu("mehr", "geraet"); hinspringen(wurzel, "Erweiterter Modus"); return Promise.resolve(); }, "leise", "")));
  }
  /* v9 P13: Daten nach einer Änderung holen, ohne die offene Seite neu aufzubauen (sie zeichnet sich selbst) */
  async function stillNeu(nurDaten = false) {
    const { aktiv, neu } = await datenHolen();
    d = neu; zuletztGeholt = JSON.stringify(neu); profilSetzen(aktiv); setzeUeberall(); suchListe = null;
    if (!nurDaten) wurzel.querySelector(".eh-kopf")?.replaceWith(kopfZeile());
  }

  /* v9 P18: was im Postfach auf die Eltern wartet */
  const postWartet = () => {
    const p = d.postfach_offen || {}, frei = (p.freigaben || 0) + (p.unbekannt || 0), antw = p.antworten || 0;
    return [frei ? (frei === 1 ? "1 Freigabe wartet" : `${frei} Freigaben warten`) : "", antw ? (antw === 1 ? "1 neue Antwort" : `${antw} neue Antworten`) : ""].filter(Boolean).join(" · ");
  };
  const postGeaendert = () => hole("/api/eltern/daten").then((neu) => { d.postfach_offen = neu.postfach_offen; d.telegram_fragen = neu.telegram_fragen; abzeichen(d); }).catch(() => { /* beim nächsten Auffrischen */ });
  /* 6.0: ein Reiter = Liste seiner Bereiche; der aufgeklappte zeigt seine Einstellungen */
  /* 8.0.2: Ein Reiter ist eine ruhige Liste seiner Bereiche; ein Bereich öffnet sich als EIGENE Seite (mit „‹ Zurück“),
     statt in der Liste aufzuklappen - keine Karte-in-Karte-in-Kachel mehr. */
  function seiteReiter(r) {
    const alle = bereiche();
    if (offen && REITER[r].bereiche.includes(offen)) return [abschnitt(r, offen, alle[offen])];
    return [el("h2", { class: "eh-reiter-titel", text: REITER[r].titel }), ...(r === "online" ? [onlineVorwort()] : []),
            el("div", { class: "eh-gruppe eh-uebersicht" }, ...sichtbar(r).map((id) => abschnitt(r, id, alle[id])))];
  }
  /* 9.3.2 */
  const angebot = (id) => steckbrief(id);
  function passtDazu(id) {
    const alle = bereiche(), ziele = (PASST[id] || []).filter((x) => reiterVon(x) && sichtbar(reiterVon(x)).includes(x));
    if (!ziele.length) return null;
    return el("nav", { class: "eh-passt", "aria-label": "Passt dazu" }, el("b", { text: "Passt dazu" }), ...ziele.map((x) => {
      const a = el("a", { href: `#${reiterVon(x)}/${x}`, class: "eh-app-link", text: `${alle[x].symbol} ${alle[x].titel}` });
      a.addEventListener("click", (e) => { e.preventDefault(); geheZu(reiterVon(x), x); });
      return a;
    }));
  }
  function abschnitt(r, id, b) {
    const auf = offen === id;
    if (auf) {
      const zurueck = el("button", { type: "button", class: "eh-zurueck", text: "‹ " + (REITER[r]?.titel || "Zurück") });
      zurueck.addEventListener("click", () => geheZu(r));
      return el("section", { class: "eh-abschnitt offen", "data-bereich": id }, zurueck,
        el("div", { class: "eh-seitenkopf" }, el("span", { class: "eh-kachel-symbol", text: b.symbol }),
          el("div", {}, el("h2", { text: b.titel }), el("small", { text: b.text }))),
        b.vorspann ? b.vorspann() : null, b.apps ? appsSeiteTeil.appLeiste(b.apps) : null,                               /* 8.0.271: Kachel an/aus + Zeit & Regeln */
        el("div", { class: "eh-abschnitt-inhalt" }, ...[].concat(b.inhalt()).filter(Boolean)), passtDazu(id));
    }
    const kopf = el("button", { type: "button", class: "eh-abschnitt-kopf", "aria-expanded": "false" },
      el("span", { class: "eh-kachel-symbol", text: b.symbol }),
      el("span", { class: "eh-kachel-text" }, el("b", { text: b.titel }),
        b.text ? el("span", { class: "eh-beschreibung", text: b.text }) : null,                     /* 8.0.230: was steckt dahinter */
        b.status ? el("small", { class: b.warn ? "warn" : "", text: b.status }) : null),
      el("span", { class: "eh-pfeil", text: "›" }));
    kopf.addEventListener("click", () => geheZu(r, id));
    return el("section", { class: "eh-abschnitt", "data-bereich": id }, kopf);
  }

  /* ================================================================ Heute */
  let an = "";                                                         /* v9: Empfänger der Nachricht, bleibt beim Neuzeichnen */
  function seiteHeute() {
    const h = d.heute;
    const nachricht = el("input", { type: "text", maxlength: 140, placeholder: "Nachricht …", class: "eh-breit" });
    /* 5.3: Absender - die Eltern-Kontakte aus Telegram; jedes Handy merkt sich seine Wahl */
    const elternKontakte = (d.einstellungen.telegram?.chats || []).filter((c) => c.eltern !== false && Number.isInteger(c.id));
    let von = "";
    try { von = localStorage.getItem("ff-eltern-von") || ""; } catch (_) { /* ohne */ }
    if (von !== "franzi" && !elternKontakte.some((c) => String(c.id) === von)) von = "";
    /* 8.0.4: auch „als Franzi“ schreiben - z. B. „Trink mal was!“ kommt dann von Franzi */
    const vonWahl = zeile("Von", auswahl([["", "Mama oder Papa"], ["franzi", "📺 Franzi"],
      ...elternKontakte.map((c) => [String(c.id), `${c.symbol || "💬"} ${c.name}`])], von, (v) => {
        von = v; try { localStorage.setItem("ff-eltern-von", v); } catch (_) { /* ohne */ }
      }));
    /* v9: Bei mehreren Profilen wählen die Eltern, wer die Nachricht bekommt. Es ist nichts vorausgewählt. */
    const anWahl = empfaengerWahl(d, (v) => { an = v; }, an);
    const senden = async (text) => {
      await sende("/api/eltern/nachricht", { text, von: von === "franzi" ? "franzi" : von ? Number(von) : null, empfaenger: an || null });
      nachricht.value = "";
    };
    const sendenKnopf = el("button", { class: "eh-knopf haupt", type: "submit", text: "Senden" });
    const form = el("form", { class: "eh-reihe eng" }, nachricht, sendenKnopf);
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      if (nachricht.value.trim()) aktion(sendenKnopf, () => senden(nachricht.value), "Gesendet ✔");
    });
    const woche = Object.entries(d.woche || {}).slice(-7);
    const groesste = Math.max(30, ...woche.map(([, w]) => w.genutzt_min));
    const ton = d.ton_jetzt || d.einstellungen.ton?.ziel || "hdmi";
    const datum = new Date().toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
    const jetzt = [
      el("div", { class: "eh-heute-kopf" }, el("h2", { class: "eh-reiter-titel", text: "Heute" }), el("small", { text: datum })),   /* 8.0.230 */
      teil ? karteGeteilt(teil, sende, d, () => { teil = null; return laden(); }) : null,                                          /* 8.0.280 */
      postWartet() ? el("section", { class: "eh-karte ep-hinweis" }, el("b", { text: `📮 ${postWartet()}` }), knopf("Postfach öffnen ›", () => { geheZu("familie", "post"); return Promise.resolve(); }, "haupt", "")) : null,   /* v9 */
      Object.keys(d.telegram_stoerung || {}).length ? el("section", { class: "eh-karte ep-hinweis" }, el("b", { text: "⚠️ Telegram: Knöpfe und Befehle kommen nicht an" }),   /* v9 P13 */
        knopf("Grund und Lösung ›", () => { geheZu("familie", "telegram"); return Promise.resolve(); }, "haupt", "")) : null,
      d.zeit_pruefen ? karte("", el("b", { text: "Neu in 3.4: Sperrzeiten" }),
        hilfe("Die Zeitregeln wurden übernommen (Zeitfenster → Sperrzeiten „Nacht“ und „Schule“). Bitte unter Regeln und bei den Apps kurz prüfen."),
        el("div", { class: "eh-reihe" }, knopf("Zu den Regeln", () => { geheZu("regeln", "zeit"); return Promise.resolve(); }, "haupt", ""),
          knopf("✔ Gesehen", () => sende("/api/eltern/einstellungen", { einstellungen: { zeit: d.einstellungen.zeit } }).then(() => { d.zeit_pruefen = false; zeichne(); }), "leise", ""))) : null,   /* 6.9.65 */
      (d.sperrzeiten_jetzt || []).length ? karte("", el("div", { text: `🌙 Gerade Sperrzeit: ${d.sperrzeiten_jetzt.join(", ")}` })) : null,
      /* 8.0.75: falsche PIN-Versuche heute (Fernseher / Eltern-Seite) */
      (d.pin_fehler_heute?.tv || d.pin_fehler_heute?.lan) ? karte("", el("div", { text: "🔐 Heute falsche PIN-Versuche: " +
        [d.pin_fehler_heute.tv ? `${d.pin_fehler_heute.tv}× am Fernseher` : "", d.pin_fehler_heute.lan ? `${d.pin_fehler_heute.lan}× auf der Eltern-Seite` : ""]
          .filter(Boolean).join(", ") })) : null,
      d.update?.neu ? karte("", el("b", { text: `🆕 FernsehFranzi ${d.update.version} ist da (ihr habt ${d.update.eigene})` }),   /* 8.0.29 */
        el("div", { class: "eh-reihe" }, knopf("Was ist neu? So geht das Update ›", () => { geheZu("mehr", "geraet"); return Promise.resolve(); }, "haupt", ""))) : null,
      /* 8.0.2: oben der Stand, darunter große Schnell-Knöpfe für den Alltag, dann Schnellzugriff auf die Einstellungen */
      el("section", { class: "eh-karte eh-stand" },
        el("div", { class: "eh-gross", text: d.gesperrt?.auszeit ? `⏳ bis ${d.gesperrt.bis_uhr}`
                                                    : d.gesperrt ? "🔒 gesperrt" : h.ohne_limit ? "ohne Limit" : `${h.rest_min ?? "–"} min` }),
        el("div", { class: "eh-stand-text" }, el("b", { text: d.gesperrt ? "Der Fernseher ist gesperrt" : "übrig heute" }),
          el("small", { text: `${h.tagesart === "frei" ? "freier Tag" : "Schultag"} · gespielt ${h.genutzt_min} min` +
                              (h.gaming_rest_min != null ? ` · Gaming noch ${h.gaming_rest_min} min` : "") +
                              (h.teile_rest_min?.internet != null ? ` · Internet noch ${h.teile_rest_min.internet} min` : "") +
                              (h.teile_rest_min?.multimedia != null ? ` · Filme noch ${h.teile_rest_min.multimedia} min` : "") +
                              (h.bonus_min ? ` · Bonus ${h.bonus_min} min` : "") }))),
      el("div", { class: "eh-schnell" },
        knopf("➕ 15 min", () => sende("/api/eltern/bonus", { art: "15" }).then(laden), "schnell"),
        knopf("➕ 30 min", () => sende("/api/eltern/bonus", { art: "30" }).then(laden), "schnell"),
        knopf("♾️ ohne Limit", () => sende("/api/eltern/bonus", { art: "ohne_limit" }).then(laden), "schnell"),
        d.gesperrt ? knopf(d.gesperrt.auszeit ? "🔓 Auszeit beenden" : "🔓 Freigeben", () => sende("/api/eltern/sperre", { frei: true }).then(laden), "schnell haupt")
                   : knopf("🔒 Sperren", () => sende("/api/eltern/sperre", { text: "Der Fernseher macht jetzt Pause." }).then(laden), "schnell gefahr"),
        auszeitSchalter(d.gesperrt?.auszeit ? "⏳ Verlängern" : "⏳ Auszeit …"),
        knopf("🌙 Gute Nacht", () => sende("/api/eltern/gute-nacht"), "schnell", "Gute Nacht läuft ✔"),
        knopf("📺 TV an", () => sende("/api/eltern/fernseher-an"), "schnell", "TV geht an ✔"),        /* 8.0.40 */
        knopf("📴 TV aus", () => sende("/api/eltern/fernseher-aus"), "schnell gefahr")),
      auszeitAuf ? karteAuszeit() : null,
      karte("Nachricht", anWahl, vonWahl, form,
        el("div", { class: "eh-chips" }, ...["Essen ist fertig!", "Bitte Zähne putzen!", "In 5 Minuten ausschalten, bitte.", "Komm mal kurz zu mir"]
          .map((t) => knopf(t, () => senden(t), "chip", "Gesendet ✔")))),
      karte("Fernseher",
        zeile("Ton", segment([["hdmi", "Fernseher"], ["klinke", "Klinke"], ...(d.kopfhoerer ? [["kopfhoerer", "🎧 Kopfhörer"]] : [])], ton,
          (z) => speichere("ton", async () => {
            await sende("/api/eltern/ton", { ziel: z });
            if (z !== "kopfhoerer") d.einstellungen.ton = { ...(d.einstellungen.ton || {}), ziel: z };
            d.ton_jetzt = z;
          }, { sofort: true }))),
        zeile("Lautstärke", knopf("−", () => sende("/api/eltern/lautstaerke", { richtung: "leiser" }), "rund", ""),
          knopf("+", () => sende("/api/eltern/lautstaerke", { richtung: "lauter" }), "rund", "")),
        fotoBereich()),
      fragenHeute(),
      d.druck_bitten ? karteDruckBitten({ geaendert: laden, kurz: true }) : null,      /* 9.0.4 */
      meinTagKartenTeil.nachrichtenFragen(),
      meintagHeute(),
    ].filter(Boolean);
    const rueckblick = [karteNachrichtenHeute(),
      (d.meldungen || []).length ? karte("Nachrichten und Erinnerungen", ...kurzliste(d.meldungen.map((m) => el("div", { class: "eh-eintrag" },
        el("div", { class: "eh-app-name" }, el("b", { text: m.text }),
          el("small", { text: `${m.quelle ? m.quelle + " · " : ""}${m.zeit.slice(11, 16)} Uhr` })),
        el("small", { class: m.gesehen ? "eh-gut" : "eh-warn", text: m.gesehen ? `gesehen ${m.gesehen.slice(11, 16)} ✔` : "noch nicht gesehen" }))), 3)) : null,
      woche.length ? karte("Letzte 7 Tage", el("div", { class: "eh-balken" }, ...woche.map(([tag, w]) =>
        el("div", { title: `${w.genutzt_min} min` }, el("i", { style: `height:${Math.round(w.genutzt_min / groesste * 100)}%` }),
          el("small", { text: TAGE[(new Date(tag).getDay() + 6) % 7] }), el("b", { text: String(w.genutzt_min) })))),
        hilfe("Minuten Spielzeit pro Tag (nur was zählt)")) : null,
      karte("Lernen & Üben",   /* 8.0.231: als Zeilen wie in den anderen Karten */
        zeile("📚 Heute gelernt", el("b", { text: `${d.lernstand.bestaetigt_min} min bestätigt` + (d.lernstand.offen_min ? `, ${d.lernstand.offen_min} min offen` : "") +
                          (d.lernstand.diamanten ? ` · ${d.lernstand.diamanten} 💎` : "") })),
        zeile("🎸 Bass geübt", el("b", { text: d.bass_tagebuch.serie ? `${d.bass_tagebuch.serie} Tage am Stück · ${d.bass_tagebuch.gesamt_min} min`
                                                : `insgesamt ${d.bass_tagebuch.gesamt_min} min` }))),
      karteLernwoche()];
    const fuss = el("p", { class: "eh-fuss" }, `FernsehFranzi ${d.version || ""} · `, el("a", { href: "#mehr/danke", text: "Unterstützen & Weitersagen" }));
    return [jetzt[0], ...unterseiten("heute", [["jetzt", "🏠 Jetzt", jetzt.slice(1)], ["rueckblick", "🗓️ Rückblick", rueckblick]]), fuss];
  }

  /* 8.0.29: Updates - einmal am Tag bei GitHub nachsehen; aufgespielt wird bewusst vom PC aus (sicher) */
  function karteUpdate() {
    const u = d.update || {}, e = d.einstellungen.update = d.einstellungen.update || { aktiv: true };
    const stand = el("div");
    const zeigeStand = (x) => stand.replaceChildren(
      el("div", { text: x.neu ? `🆕 Neue Version ${x.version}: „${x.titel}“` : x.version ? `✔ Aktuell (${x.eigene}; neueste Veröffentlichung ${x.version})` : "Noch nicht nachgesehen." }),
      x.geprueft ? hilfe(`Zuletzt nachgesehen: ${x.geprueft.slice(8, 10)}.${x.geprueft.slice(5, 7)}. ${x.geprueft.slice(11, 16)} Uhr` + (x.fehler ? ` · ⚠️ ${x.fehler}` : "")) : "",
      x.neu && x.text ? el("details", { class: "eh-mehr" }, el("summary", { text: "Was ist neu?" }), el("pre", { class: "eh-update-text", text: x.text })) : "",
      x.neu ? el("details", { class: "eh-hilfe-box", open: true }, el("summary", { text: "So spielt ihr das Update auf" }),
        el("ol", {},
          el("li", { text: "Am PC im FernsehFranzi-Ordner die neue Version holen:  git pull" }),
          el("li", { text: "Aufspielen:  make v3-deploy  (fragt zweimal nach, dann das Admin-Passwort)" }),
          el("li", { text: "Gerät neu starten und prüfen:  make v3-pruefen" })),
        hilfe("Ohne PC-Ordner: neu einrichten wie in der Anleitung (Download auf GitHub). Direkt vom Fernseher aus geht es bewusst nicht – so kann niemand über das Netz etwas am Gerät verändern."),
        el("a", { class: "eh-knopf leise", href: x.url || "https://github.com/bussdee/fernsehfranzi/releases/latest", target: "_blank", rel: "noopener", text: "Auf GitHub ansehen ›" })) : "");
    zeigeStand(u);
    return karte("🆕 Updates",
      zeile("Einmal am Tag nach neuen Versionen sehen", schalter(e.aktiv !== false, (an) => { e.aktiv = an; einstellung("update", e, { sofort: true }); })),
      hilfe("Fragt nur die öffentliche GitHub-Seite von FernsehFranzi ab – ohne Konto und ohne Daten über euer Gerät."),
      stand,
      knopf("Jetzt nachsehen", () => sende("/api/eltern/update-pruefen", {}).then((x) => { d.update = x; zeigeStand(x); return x; }), "leise", "Nachgesehen ✔"));
  }

  /* 8.0.26: Nachrichten auf einen Blick - ungelesen, verschickt/Grenze, VIP; „+20 heute“ */
  /* 8.0.54: Lernwoche - was diese Woche geübt wurde (Runden der Lernspiele), Sterne je Thema, was noch schwer fällt */
  function karteLernwoche() {
    const w = d.lernwoche;
    if (!w || !w.aufgaben) return karte("📚 Lernen diese Woche", el("p", { class: "eh-leer-text", text: "Diese Woche wurde am Fernseher noch keine Lernrunde gespielt." }));   /* 8.0.230: sichtbar statt nur im ⓘ */
    return karte("📚 Lernen diese Woche",
      el("p", { class: "eh-hilfe", text: `${w.aufgaben} Aufgaben an ${w.tage} ${w.tage === 1 ? "Tag" : "Tagen"}, ${Math.round(100 * w.richtig / w.aufgaben)} % richtig` }),
      ...w.themen.slice(0, 8).map((t) => zeile(`${t.thema}`, el("small", { text: `${"⭐".repeat(t.sterne) || "–"} · ${t.richtig}/${t.gesamt}` }))),
      w.schwierig.length ? hilfe("Noch schwierig: " + w.schwierig.join(", ")) : null,
      hilfe("Sonntags steht diese Übersicht auch im Telegram-Tagesbericht."),
      el("div", { class: "eh-reihe" }, knopf("Lernbericht ansehen", () => { geheZu("lernen", "lernquiz"); return Promise.resolve(); }, "leise", "")));
  }
  function karteNachrichtenHeute() {
    const n = d.nachrichten_stand, tg = d.einstellungen.telegram || {};
    if (!n || !tg.aktiv) return null;
    return karte("💬 Nachrichten heute",
      zeile(`Verschickt: ${n.gesendet} von ${n.grenze}` + (n.vip ? ` · 💎 VIP bis ${n.vip}` : ""),
        knopf("+20 heute", () => sende("/api/eltern/nachrichten-mehr", { anzahl: 20 }).then((a) => { n.gesendet = a.gesendet; n.grenze = a.grenze; zeichne(); }), "leise", "Erhöht ✔")),
      n.neu ? hilfe(`${n.neu} ungelesene Nachricht${n.neu === 1 ? "" : "en"} von Freunden am Fernseher.`) : null,
      el("div", { class: "eh-reihe" }, knopf("Kontakte & Mitlesen ›", () => { geheZu("familie", "telegram"); return Promise.resolve(); }, "leise", "")));
  }

  /* ================================================================ Regeln */
  function seiteRegeln() {
    const r = d.regeln, f = d.familie;
    const timer = (art, topf = "budget_min") => zeile(art === "schultag" ? "Schultag" : "Wochenende & Ferien",
      zahl(r[topf][art], 0, 1440, (v, i) => { r[topf][art] = v; regeln({ feld: i }); }), el("small", { text: "min" }));
    /* 8.0.10: Teil-Limit, das leer bleiben darf (= kein eigenes Limit) */
    const timerLeer = (art, topf) => {
      r[topf] = r[topf] || { schultag: null, frei: null };
      const f = eingabe(r[topf][art] ?? "", (v, i) => { r[topf][art] = v === "" ? null : Math.max(0, Math.min(1440, +v)); regeln({ feld: i }); },
        { type: "number", min: 0, max: 1440, inputmode: "numeric", class: "eh-zahl", placeholder: "–" });
      return zeile(art === "schultag" ? "Schultag" : "Wochenende & Ferien", f, el("small", { text: "min" }));
    };

    const sperrBox = el("div", { class: "eh-liste" });
    const zeichneSperren = () => sperrBox.replaceChildren(...r.sperrzeiten.map((s, n) => el("div", { class: "eh-eintrag spalte eh-sperre" },
      el("div", { class: "eh-reihe eng" },
        eingabe(s.name, (v, i) => { const alt = s.name; s.name = v.trim(); if (s.name) { umbenennen(alt, s.name); regeln({ feld: i }); } },
          { type: "text", maxlength: 30, placeholder: "Name, z. B. Nacht", class: "eh-breit fett" }),
        knopf("×", () => { if (!confirm(`Sperrzeit „${s.name}“ löschen?`)) return Promise.resolve();
          r.sperrzeiten.splice(n, 1); zeichneSperren(); regeln({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      el("div", { class: "eh-reihe eng" }, el("span", { text: "von" }), uhr(s.von, (v, i) => { s.von = v; regeln({ feld: i }); }),
        el("span", { text: "bis" }), uhr(s.bis, (v, i) => { s.bis = v; regeln({ feld: i }); })),
      tageWahl(s.tage, (tage) => { s.tage = tage; regeln(); }),
      zeile("nicht in den Ferien", schalter(s.ferien_frei, (an) => { s.ferien_frei = an; regeln({ sofort: true }); })),
      zeile("Nachtruhe (Gute Nacht / Countdown)", schalter(s.nacht, (an) => { s.nacht = an; regeln({ sofort: true }); })))));
    const umbenennen = (alt, neu) => {             /* Apps, die in der Sperrzeit erlaubt waren, behalten das */
      let geaendert = false;
      for (const a of d.apps) {
        if (Array.isArray(a.sperr_erlaubt) && a.sperr_erlaubt.includes(alt)) { a.sperr_erlaubt = a.sperr_erlaubt.map((x) => (x === alt ? neu : x)); geaendert = true; }
      }
      if (geaendert) apps();
    };
    zeichneSperren();

    const ferienBox = el("div", { class: "eh-liste eh-ferienliste" });
    const neueFerien = new WeakSet();
    const landKnopf = knopf("📅 Ferien eintragen", async () => {
      const a = await sende("/api/eltern/ferien-eintragen", { land: r.bundesland, feiertage: r.ferien_feiertage !== false, auto: Boolean(r.ferien_auto) });
      r.ferien = a.ferien; zeichneFerien();
      zeige(`${a.land}: ${a.neu} Zeiträume neu eingetragen ✔`);
    }, "haupt breit", "");
    landKnopf.disabled = !r.bundesland;
    /* 4.6: fertige Zeiträume als Text (auf dem Handy sind Datumsfelder zu schmal), neue eigene Einträge als Felder */
    const tagText = (iso) => { const t = new Date(iso + "T12:00"); return `${TAGE[(t.getDay() + 6) % 7]} ${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}`; };
    const zeichneFerien = () => ferienBox.replaceChildren(...kurzliste(r.ferien.map((zeitraum, n) => {
      const weg = knopf("×", () => { r.ferien.splice(n, 1); zeichneFerien(); regeln({ sofort: true }); return Promise.resolve(); }, "rund", "");
      if (zeitraum[0] && zeitraum[1] && !neueFerien.has(zeitraum)) {
        return el("div", { class: "eh-eintrag eh-ferien" }, el("span", { class: "eh-breit",
          text: zeitraum[0] === zeitraum[1] ? `${tagText(zeitraum[0])} (1 Tag)` : `${tagText(zeitraum[0])} – ${tagText(zeitraum[1])}` }), weg);
      }
      return el("div", { class: "eh-eintrag spalte" },
        el("div", { class: "eh-reihe eng" }, el("span", { text: "von" }),
          eingabe(zeitraum[0], (v, i) => { zeitraum[0] = v; if (v && zeitraum[1]) regeln({ feld: i }); }, { type: "date", class: "eh-breit" }), weg),
        el("div", { class: "eh-reihe eng" }, el("span", { text: "bis" }),
          eingabe(zeitraum[1], (v, i) => { zeitraum[1] = v; if (v && zeitraum[0]) regeln({ feld: i }); }, { type: "date", class: "eh-breit" })));
    }), 4));
    zeichneFerien();

    const erinnerungBox = el("div", { class: "eh-liste" });
    const zeichneErinnerungen = () => erinnerungBox.replaceChildren(...f.erinnerungen.map((e, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        uhr(e.zeit, (v, i) => { e.zeit = v; if (e.text.trim()) familie({ feld: i }); }),
        eingabe(e.text, (v, i) => { e.text = v; if (v.trim()) familie({ feld: i }); }, { type: "text", maxlength: 120, placeholder: "z. B. Zähneputzen!", class: "eh-breit" }),
        knopf("×", () => { f.erinnerungen.splice(n, 1); zeichneErinnerungen(); familie({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      tageWahl(e.tage, (tage) => { e.tage = tage; if (e.text.trim()) familie(); }),
      segment([["immer", "immer"], ["schule", "nicht in den Ferien"], ["ferien", "nur in den Ferien"]], e.wann || "immer",
        (w) => { e.wann = w; if (e.text.trim()) familie({ sofort: true }); }),
      zeile("Klang", klangWahl(e.klang, (k) => { if (k) e.klang = k; else delete e.klang; if (e.text.trim()) familie({ sofort: true }); }, { art: "erinnerung" })))));
    zeichneErinnerungen();

    const b = f.bewegungspause, l = f.lernbonus;
    const gn = d.apps.find((a) => a.id === "gute-nacht");
    return {
      timer: karte("Wie viel Spielzeit am Tag?",
        el("h4", { text: "📺 Bildschirmzeit (alles zusammen)" }), timer("schultag"), timer("frei"),
        el("h4", { text: "🎮 davon höchstens Gaming" }), timer("schultag", "gaming_min"), timer("frei", "gaming_min"),
        el("h4", { text: "🌐 davon höchstens Internet" }), timerLeer("schultag", "internet_min"), timerLeer("frei", "internet_min"),
        el("h4", { text: "🎬 davon höchstens Filme & Videos" }), timerLeer("schultag", "multimedia_min"), timerLeer("frei", "multimedia_min"),
        hilfe("Bildschirmzeit gilt für alle Apps, die Zeit kosten. Gaming-, Internet- und Multimedia-Zeit sind Teile davon: Ist ein Teil " +
              "aufgebraucht, gehen nur diese Apps nicht mehr, alles andere schon. Internet und Multimedia leer lassen = kein eigenes Limit. " +
              "Welche App wovon abzieht, steht unter Apps (je App „Wovon geht die Zeit ab?“)."),
        zeile("Fernseher aus, wenn der Timer abgelaufen ist", schalter(f.tv_aus_bei_zeitende, (an) => { f.tv_aus_bei_zeitende = an; familie({ sofort: true }); }))),
      sperrzeiten: karte("Sperrzeiten (z. B. Nacht, Schule)", sperrBox,
        hilfe("In einer Sperrzeit sind alle Apps gesperrt – außer die, die sie ausdrücklich erlauben (🧩 Apps → App antippen → „Erlaubt in Sperrzeiten“). 10, 5 und 1 Minute vorher kommt ein Hinweis."),
        knopf("+ Sperrzeit", () => { r.sperrzeiten.push({ name: "Pause " + (r.sperrzeiten.length + 1), von: "12:00", bis: "13:00",
          tage: [0, 1, 2, 3, 4, 5, 6], ferien_frei: false, nacht: false }); zeichneSperren(); regeln({ sofort: true }); return Promise.resolve(); }, "leise", "")),
      gutenacht: karte("Gute Nacht (Hörbuch zum Einschlafen)",
        zeile("Zur Nachtruhe automatisch öffnen", schalter(f.gute_nacht?.automatisch, (an) => { f.gute_nacht = { automatisch: an }; familie({ sofort: true }); })),
        hilfe("An: Zu Beginn der Nachtruhe öffnet sich Gute Nacht und fragt nach der Zeit, dann geht das Hörbuch dort weiter, wo es gestern aufgehört hat. " +
              "Aus: ein 15-Sekunden-Countdown fragt „Fernseher aus / an / Gute Nacht“."),
        zeile("längster Sleep-Timer", auswahl([[15, "15 min"], [30, "30 min"], [45, "45 min"], [60, "1 Stunde"], [90, "1½ Stunden"], [120, "2 Stunden"]]
          .map(([w, t]) => [String(w), t]), String(f.hoerbuch?.schlaf_max_min ?? 60), (v) => { f.hoerbuch = { ...(f.hoerbuch || {}), schlaf_max_min: +v }; familie({ sofort: true }); })),
        /* 8.1: vor freien Tagen (Fr, Sa, vor Ferien) darf es länger sein */
        zeile("… vor freien Tagen (Fr, Sa, Ferien)", auswahl([["", "wie sonst"], ...[[30, "30 min"], [45, "45 min"], [60, "1 Stunde"], [90, "1½ Stunden"], [120, "2 Stunden"], [180, "3 Stunden"]]
          .map(([w, t]) => [String(w), t])], String(f.hoerbuch?.schlaf_max_min_frei ?? ""), (v) => {
          const hb = { ...(f.hoerbuch || {}) }; if (v) hb.schlaf_max_min_frei = +v; else delete hb.schlaf_max_min_frei;
          f.hoerbuch = hb; familie({ sofort: true }); })),
        schlafProtokoll()),
      wecker: karteWecker(),
      ferien: karte("Ferien und freie Tage",
        zeile("Bundesland", auswahl([["", "bitte wählen …"], ...Object.entries(d.bundeslaender || {}).sort((a, b) => a[1].localeCompare(b[1]))],
          r.bundesland || "", (v) => { r.bundesland = v; landKnopf.disabled = !v; })),
        zeile("gesetzliche Feiertage mit eintragen", schalter(r.ferien_feiertage !== false, (an) => { r.ferien_feiertage = an; })),
        zeile("jedes Jahr automatisch", schalter(r.ferien_auto, (an) => { r.ferien_auto = an; if (r.bundesland) regeln({ sofort: true }); })),
        landKnopf,
        hilfe(BUNDESLAND_HINWEIS + (d.ferien_bekannt_bis ? ` Bekannt bis ${d.ferien_bekannt_bis.split("-").reverse().join(".")}.` : "")),
        el("h4", { text: "Eingetragen" }), ferienBox,
        knopf("+ eigene freie Tage", () => { const z = ["", ""]; neueFerien.add(z); r.ferien.unshift(z); zeichneFerien(); return Promise.resolve(); }, "leise", ""),
        hilfe("Eigene Einträge (z. B. bewegliche Ferientage der Schule) bleiben beim Eintragen erhalten.")),
      klaengeEigen: karteEigeneKlaenge(),
      erinnerungen: karte("Erinnerungen", erinnerungBox,
        el("div", { class: "eh-feld" }, el("span", { text: "Klang für Nachrichten von Mama oder Papa" }),
          klangWahl(f.klang_nachricht, (k) => { f.klang_nachricht = k; familie({ sofort: true }); }, { art: "klingel" })),
        hilfe("Erscheinen zur Uhrzeit am Fernseher (mit ihrem Klang, ▶ zum Anhören) und bleiben stehen, bis sie mit OK bestätigt werden – alle 5 Minuten kommen sie wieder. " +
              "„nicht in den Ferien“: z. B. Sportsachen oder Training – an Ferien und Feiertagen (Zeit → Spielzeit & Sperrzeiten → Ferien) kommt sie dann nicht."),
        knopf("+ Erinnerung", () => { f.erinnerungen.push({ zeit: "19:00", text: "", tage: [0, 1, 2, 3, 4, 5, 6], wann: "immer" }); zeichneErinnerungen(); return Promise.resolve(); }, "leise", "")),
      bewegung: karte("Bewegungspause",
        zeile("Bewegungspause", schalter(b.aktiv, (an) => { b.aktiv = an; familie({ sofort: true }); })),
        zeile("nach … Spielen am Stück", zahl(b.nach_min, 10, 240, (v, i) => { b.nach_min = v; familie({ feld: i }); }), el("small", { text: "min" })),
        zeile("Dauer", zahl(b.dauer_min, 1, 15, (v, i) => { b.dauer_min = v; familie({ feld: i }); }), el("small", { text: "min" })),
        el("details", { class: "eh-mehr eh-bewegung-liste" }, el("summary", { text: "Bei welchen Angeboten? (antippen)" }),
          hilfe("Gezählt wird nur die Zeit in den eingeschalteten Angeboten. Alles andere (z. B. die Startseite) zählt als Erholung."),
          ...[...d.apps.map((a) => [a, false]), ...(d.spielzimmer || []).map((a) => [a, true])].map(([a, eingebaut]) =>
            zeile(a.name, schalter(a.bewegung ?? ["zaehlt", "gaming"].includes(a.zeit), (an) => {
              a.bewegung = an; (eingebaut ? spielzimmer : apps)({ sofort: true }); }))))),
      lernbonus: karte("Lernzeit bringt Diamanten",
        zeile("Diamanten für Lernzeit", schalter(l.aktiv, (an) => { l.aktiv = an; familie({ sofort: true }); })),
        zeile("je … Lernen", zahl(l.lernen_min, 5, 120, (v, i) => { l.lernen_min = v; familie({ feld: i }); }), el("small", { text: "min" })),
        zeile("gibt es", zahl(l.diamanten, 1, 20, (v, i) => { l.diamanten = v; familie({ feld: i }); }), el("small", { text: "💎" })),
        zeile("höchstens am Tag", zahl(l.max_diamanten, 0, 50, (v, i) => { l.max_diamanten = v; familie({ feld: i }); }), el("small", { text: "💎" })),
        el("details", {}, el("summary", { text: "Wie wird geprüft?" }),
          zeile("mindestens Tasten pro Minute", zahl(l.tasten_pro_minute ?? 3, 1, 30, (v, i) => { l.tasten_pro_minute = v; familie({ feld: i }); })),
          zeile("„Bist du noch da?“ alle", zahl(l.check_min ?? 10, 3, 60, (v, i) => { l.check_min = v; familie({ feld: i }); }), el("small", { text: "min" })),
          hilfe("Es zählen nur aktive Minuten. Wer die Frage (drei Pfeile in Folge) verpasst, bekommt die Zeit seit der letzten Frage nicht gutgeschrieben."))),
      lautstaerke: karte("Ton und Lautstärke",
        zeile("höchstens", zahl(d.einstellungen.ton?.max ?? 100, 20, 100, (v, i) => {
          d.einstellungen.ton = { ...(d.einstellungen.ton || {}), max: v }; einstellung("ton", d.einstellungen.ton, { feld: i }); }), el("small", { text: "%" })),
        hilfe("Am Fernseher: GELB, dann ↑ ↓ (Controller: Back + ↑ ↓). Die TV-Lautstärketasten regeln nur den Fernseher selbst."),
        zeile("Ton automatisch in den Bluetooth-Kopfhörer", schalter(d.einstellungen.ton?.kopfhoerer_auto !== false, (an) => {
          d.einstellungen.ton = { ...(d.einstellungen.ton || {}), kopfhoerer_auto: an };
          einstellung("ton", d.einstellungen.ton, { sofort: true });
        }))),
    };
  }

  /* ================================================================ 8.0.146: Apps (Übersicht, Detailseite, Ordner, Reihenfolge) in eltern-apps.js */
  let appsSeiteTeil = null;
  let zeitTeil = null;                                          /* 8.1: Zeit & Regeln (eltern-zeit.js) */
  function karteOrdner(...a) { return appsSeiteTeil.karteOrdner(...a); }
  function ordnerListe(...a) { return appsSeiteTeil.ordnerListe(...a); }
  function ordnerFeld(...a) { return appsSeiteTeil.ordnerFeld(...a); }
  function quellenFelder(...a) { return appsSeiteTeil.quellenFelder(...a); }
  function seiteApps(...a) { return appsSeiteTeil.seiteApps(...a); }
  function sortiert(...a) { return appsSeiteTeil.sortiert(...a); }
  function spielzimmer(...a) { return appsSeiteTeil.spielzimmer(...a); }
  function verschiebe(...a) { return appsSeiteTeil.verschiebe(...a); }
  function karteArchiv(...a) { return appsSeiteTeil.karteArchiv(...a); }
  function karteMetadaten(...a) { return appsSeiteTeil.karteMetadaten(...a); }
  function kartePlaylisten(...a) { return appsSeiteTeil.kartePlaylisten(...a); }
  function karteRadar(...a) { return appsSeiteTeil.karteRadar(...a); }
  /* 8.0.271: zu welchem Menüeintrag gehört eine App? (aus bereiche()[…].apps, YouTube-Kacheln immer zu YouTube) */
  let appMenueCache = null;
  function menueFuerApp(id) {
    if (!appMenueCache) {
      appMenueCache = new Map();
      for (const [bid, b] of Object.entries(bereiche())) for (const a of b.apps || []) appMenueCache.set(a, { id: bid, titel: b.titel, symbol: b.symbol });
    }
    return appMenueCache.get(id) || null;
  }

  /* ================================================================ Bass */
  function seiteBass() {
    const songs = d.einstellungen.bass = d.einstellungen.bass || [];
    const speichernSongs = (opt) => einstellung("bass", songs.filter((s) => s.titel && s.titel.trim()), opt);
    const box = el("div", { class: "eh-liste" });
    const feld = (song, art, platzhalter) => eingabe(song[art] || "", (v, i) => {
      if (v.trim()) song[art] = v.trim(); else delete song[art]; speichernSongs({ feld: i }); }, { type: "url", placeholder: platzhalter, class: "eh-breit" });
    const zeichneSongs = () => box.replaceChildren(...songs.map((song, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        eingabe(song.titel || "", (v, i) => { song.titel = v; speichernSongs({ feld: i }); }, { type: "text", placeholder: "Titel des Songs", class: "eh-breit fett" }),
        knopf("×", () => { songs.splice(n, 1); zeichneSongs(); speichernSongs({ sofort: true }); }, "rund", "")),
      feld(song, "video", "🎬 Erklärvideo (YouTube …)"), feld(song, "tab", "📄 Tabs / Noten (Adresse)"),
      feld(song, "backing", "🥁 Backing Track"))));
    zeichneSongs();
    const bib = d.familie.bass_bibliotheken;
    return [
      karte("Songs", hilfe("Erscheinen im Bass-Abenteuer unter „📖 Songbuch“ (auch im Musikstudio). Die Seiten werden automatisch in der Browser-Whitelist erlaubt. " +
                           "Erklärvideos zeigt das Songbuch nur, wo YouTube flüssig läuft."), box,
        knopf("+ Song", () => { songs.push({ titel: "" }); zeichneSongs(); return Promise.resolve(); }, "leise", "")),
      karte("Plex-Bibliotheken",
        el("div", { class: "eh-feld" }, el("span", { text: "Bass-Unterricht" }),
          eingabe(bib.unterricht, (v, i) => { bib.unterricht = v.trim(); familie({ feld: i }); }, { type: "url", placeholder: "Plex-Adresse", class: "eh-breit" })),
        el("div", { class: "eh-feld" }, el("span", { text: "Backing Tracks" }),
          eingabe(bib.backing, (v, i) => { bib.backing = v.trim(); familie({ feld: i }); }, { type: "url", placeholder: "Plex-Adresse", class: "eh-breit" })),
        hilfe("In Plex die Bibliothek bzw. Playlist öffnen und die Adresse aus der Adresszeile kopieren.")),
    ];
  }

  /* ================================================================ YouTube-Bereich (3.5) */
  function karteYoutube() {
    const y = d.youtube = d.youtube || { kategorien: [] };
    const speichernY = (opt) => speichere("youtube", () => sende("/api/eltern/einstellungen", { einstellungen: { youtube: y } }), opt);
    const box = el("div", { class: "eh-liste" });
    const ytKacheln = () => (d.apps || []).filter((a) => a.typ === "youtube").sort((a, b) => (a.id === "youtube" ? -1 : b.id === "youtube" ? 1 : 0));
    let katWahl = y.kategorien[0]?.name || "";
    const link = el("input", { type: "url", class: "eh-breit", placeholder: "Video- oder Playlist-Link" });
    const neuKat = el("input", { type: "text", class: "eh-breit", maxlength: 30, placeholder: "neue Kategorie, z. B. Basteln" });
    const katAuswahl = el("div");
    const zeichneAuswahl = () => katAuswahl.replaceChildren(y.kategorien.length ?
      auswahl(y.kategorien.map((k) => [k.name, k.name]).concat([["", "➕ neue Kategorie …"]]), katWahl, (v) => { katWahl = v; neuKat.hidden = Boolean(v); })
      : el("span"));
    /* 6.0: Reihenfolge ändern - Kategorien und Videos mit ↑ ↓; offene Kategorien bleiben beim Neuzeichnen offen */
    const offen = new Set();
    const verschiebe = (liste, i, schritt) => {
      const j = i + schritt;
      if (j < 0 || j >= liste.length) return false;
      [liste[i], liste[j]] = [liste[j], liste[i]];
      return true;
    };
    const pfeile = (liste, i, danach) => el("span", { class: "eh-pfeile" },
      knopf("↑", () => { if (verschiebe(liste, i, -1)) danach(); return Promise.resolve(); }, "rund" + (i === 0 ? " aus" : ""), ""),
      knopf("↓", () => { if (verschiebe(liste, i, 1)) danach(); return Promise.resolve(); }, "rund" + (i === liste.length - 1 ? " aus" : ""), ""));
    const neuOrdnen = () => { zeichneListe(); zeichneAuswahl(); speichernY({ sofort: true }); };
    const zeichneListe = () => box.replaceChildren(...y.kategorien.map((k, n) => el("details", { class: "eh-app", open: offen.has(k) ? true : null,
      ontoggle: (ev) => { if (ev.target.open) offen.add(k); else offen.delete(k); } },
      el("summary", { class: k.aktiv === false ? "eh-aus" : "" }, el("span", { class: "eh-app-name" }, el("b", { text: k.name }),
        el("small", { text: `${k.eintraege.length} Einträge` + (k.aktiv === false ? " · gerade aus" : "") }))),
      y.kategorien.length > 1 ? zeile("Reihenfolge der Kategorie", pfeile(y.kategorien, n, neuOrdnen)) : null,
      zeile("Am Fernseher zeigen", schalter(k.aktiv !== false, (an) => { if (an) delete k.aktiv; else k.aktiv = false; speichernY({ sofort: true }); zeichneListe(); })),
      /* 8.0.218: mehrere YouTube-Kacheln - auf welcher steht diese Kategorie? */
      ytKacheln().length > 1 ? zeile("Auf der Kachel", auswahl(ytKacheln().map((a) => [a.id, a.name]), k.kachel || ytKacheln()[0].id,
        (v) => { if (v === "youtube") delete k.kachel; else k.kachel = v; speichernY({ sofort: true }); zeichneListe(); })) : null,
      eingabe(k.name, (v, i) => { const neu = v.trim(); if (neu) { k.name = neu; speichernY({ feld: i }); zeichneAuswahl(); } },
        { type: "text", maxlength: 30, class: "eh-breit fett" }),
      ...k.eintraege.map((e, m) => el("div", { class: "eh-eintrag" },
        e.bild ? el("img", { src: e.bild, alt: "", class: "eh-yt-bild" }) : null,
        el("div", { class: "eh-app-name" }, el("b", { text: e.titel }), el("small", { text: e.art === "playlist" ? "Playlist" : "Video" })),
        k.eintraege.length > 1 ? pfeile(k.eintraege, m, neuOrdnen) : null,
        knopf("×", () => { k.eintraege.splice(m, 1); zeichneListe(); speichernY({ sofort: true }); return Promise.resolve(); }, "rund", ""))),
      knopf("Kategorie löschen", () => { if (!confirm(`„${k.name}“ mit allen Einträgen löschen?`)) return Promise.resolve();
        y.kategorien.splice(n, 1); zeichneListe(); zeichneAuswahl(); speichernY({ sofort: true }); return Promise.resolve(); }, "gefahr leise", ""))));
    zeichneListe(); zeichneAuswahl();
    neuKat.hidden = y.kategorien.length > 0;
    return karte("YouTube-Bereich",
      hilfe("Hier gespeicherte Videos und Playlists sieht das Kind in der Kachel „YouTube“ – nur das Video, ohne YouTube-Seite, ohne Vorschläge und ohne Suche. Zeit: wie jede App (oben bei „YouTube“)."),
      d.leistung === "pi3" ? hilfe("⚡ Raspberry Pi 3: Die Kachel ist ab Werk ausgeblendet. Einschalten unter Gerät → „🖥️ Bild & Auflösung“.") : null,
      katAuswahl, neuKat, link,
      knopf("Hinzufügen", async () => {
        const kategorie = (katWahl || neuKat.value).trim();
        if (!kategorie) throw new Error("Bitte eine Kategorie wählen oder eingeben.");
        const antwort = await sende("/api/eltern/youtube-eintrag", { kategorie, link: link.value.trim() });
        let k = y.kategorien.find((x) => x.name === kategorie);
        if (!k) { k = { name: kategorie, eintraege: [] }; y.kategorien.push(k); }
        k.eintraege.push(antwort.eintrag);
        link.value = ""; neuKat.value = ""; katWahl = kategorie; neuKat.hidden = true;
        zeichneListe(); zeichneAuswahl();
      }, "haupt", "Hinzugefügt ✔"),
      box);
  }

  /* ================================================================ Wecker (3.5) */
  function karteWecker() {
    const w = d.wecker;
    /* 8.0.90: nächster Tag, an dem dieser Wecker klingeln würde (Wochentage; Ferien prüft der Fernseher selbst) */
    const heuteIso = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    const naechsterTag = (e) => {
      const jetzt = new Date();
      for (let plus = 0; plus < 8; plus++) {
        const t = new Date(jetzt.getFullYear(), jetzt.getMonth(), jetzt.getDate() + plus);
        const [h, m] = e.zeit.split(":").map(Number);
        if (plus === 0 && (jetzt.getHours() * 60 + jetzt.getMinutes()) >= h * 60 + m) continue;
        if ((e.tage || []).includes((t.getDay() + 6) % 7))
          return `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
      }
      return null;
    };
    const speichernW = (opt) => speichere("wecker", () => sende("/api/eltern/einstellungen", { einstellungen: { wecker: w } }), opt);
    let toene = [""];
    const box = el("div", { class: "eh-liste" });
    const tonWahl = (e) => auswahl(toene.map((t) => [t, t ? t.replace(/\.[^.]+$/, "") : "🎵 Sanfter Ton"]), e.ton || "",
      (v) => { e.ton = v; speichernW({ sofort: true }); });
    const zeichne_ = () => box.replaceChildren(...w.liste.map((e, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        uhr(e.zeit, (v, i) => { e.zeit = v; speichernW({ feld: i }); }),
        schalter(e.an !== false, (an) => { e.an = an; speichernW({ sofort: true }); }),
        el("span", { class: "eh-breit" }),
        knopf("×", () => { w.liste.splice(n, 1); zeichne_(); speichernW({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      tageWahl(e.tage, (tage) => { e.tage = tage; speichernW(); }),
      /* 8.0.90: Schultage / freie Tage (Ferien und Feiertage aus „Spielzeit & Sperrzeiten“) und einmal auslassen */
      el("div", { class: "eh-feld" }, el("span", { text: "An welchen Tagen?" }),
        segment([["immer", "immer"], ["schule", "nur Schultage"], ["frei", "nur Ferien/Feiertage"]], e.wann || "immer",
          (v) => { e.wann = v; speichernW({ sofort: true }); })),
      e.aus_am && e.aus_am >= heuteIso() ? zeile(`⏭ Klingelt am ${e.aus_am.slice(8, 10)}.${e.aus_am.slice(5, 7)}. nicht`,
        knopf("Doch klingeln", () => { delete e.aus_am; zeichne_(); speichernW({ sofort: true }); return Promise.resolve(); }, "leise", ""))
        : knopf("⏭ Nächstes Mal nicht klingeln", () => {
            const n = naechsterTag(e);
            if (!n) { zeige("An keinem der nächsten Tage fällig.", true); return Promise.resolve(); }
            e.aus_am = n; zeichne_(); speichernW({ sofort: true }); return Promise.resolve(); }, "leise", ""),
      zeile("Ton", tonWahl(e)),
      zeile("Lautstärke", zahl(e.laut ?? w.max_laut, 5, 100, (v, i) => { e.laut = v; speichernW({ feld: i }); }), el("small", { text: "%" })),
      zeile("🌅 Sonnenaufgang vorher", auswahl([[0, "aus"], [5, "5 min"], [10, "10 min"], [15, "15 min"], [20, "20 min"], [30, "30 min"]]
        .map(([v, t]) => [String(v), t]), String(e.sonne || 0), (v) => { e.sonne = +v; speichernW({ sofort: true }); })),
      zeile("Szene", auswahl([["huegel", "⛰️ Hügel (Wind, Lerchen)"], ["ostsee", "🌊 Ostsee (Wellen, Möwen)"], ["wald", "🌲 Wald (Vögel, Bach)"]], e.szene || "huegel",
        (v) => { e.szene = v; speichernW({ sofort: true }); })),
      /* 8.0.30: eigener Klang beim Sonnenaufgang und was zur Weckzeit klingt (falls die Szenen-Töne nicht wecken) */
      zeile("Klang beim Sonnenaufgang", auswahl([["", "🌄 Geräusche der Szene"], ...toene.filter(Boolean).map((t) => [t, "🎵 " + t.replace(/\.[^.]+$/, "")])],
        e.szene_ton || "", (v) => { e.szene_ton = v; speichernW({ sofort: true }); })),
      zeile("Zur Weckzeit", auswahl([["", "⏰ Weckton (oben)"], ["szene", "🌄 Szenen-Töne, lauter"], ["melodie-spieluhr", "🎶 Spieluhr"],
        ["melodie-glocken", "🔔 Glocken"], ["melodie-fanfare", "🎺 Fanfare"], ["melodie-vogel", "🐦 Vogelkonzert"]], e.klang || "",
        (v) => { e.klang = v; speichernW({ sofort: true }); })),
      /* 8.0.60: genau diesen Wecker am Fernseher ausprobieren - Sonnenaufgang im Schnelldurchlauf (1 min), dann der Weckton */
      knopf("▶ Diesen Wecker jetzt testen", () => sende("/api/eltern/wecker-test", { nr: e.nr }), "leise", "Läuft am Fernseher ✔"))));
    zeichne_();
    if (w.toene) hole("/api/eltern/wecker-toene").then((a) => { toene = ["", ...a.toene]; zeichne_(); })
      .catch((e) => zeige("Eigene Wecktöne nicht geladen: " + fehlerText(e), true));                            /* 8.0.144 (F4) */
    return karte("Wecker",
      hilfe("Das Kind stellt seine Wecker selbst am Fernseher ein (Kachel „Wecker“). Hier: Grenzen und dieselben Wecker bearbeiten. Zur Weckzeit geht der Fernseher an und der Ton wird langsam lauter; OK = schlummern, STOP = aus. " +
            "Eigene Klänge (für den Sonnenaufgang oder zum Wecken) legt ihr in den Weckton-Ordner."),
      d.wecker_naechster ? el("p", { class: "eh-hilfe", text: `⏰ Nächster Wecker: ${["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"][new Date(d.wecker_naechster.zeit).getDay()]} ` +
        `${d.wecker_naechster.zeit.slice(8, 10)}.${d.wecker_naechster.zeit.slice(5, 7)}. um ${d.wecker_naechster.uhr} Uhr` }) : el("p", { class: "eh-hilfe", text: "⏰ In den nächsten zwei Wochen klingelt kein Wecker." }),
      zeile("Wecker erlaubt", schalter(w.aktiv, (an) => { w.aktiv = an; speichernW({ sofort: true }); })),
      /* 8.1: Ferien gelten für alle Wecker, auch für die, die euer Kind selbst stellt */
      zeile("🏖️ In den Ferien und an freien Tagen kein Wecker", schalter(w.ferien_aus === true, (an) => { w.ferien_aus = an; speichernW({ sofort: true }); })),
      zeile("Kind darf am Fernseher Wecker stellen", schalter(w.kind_darf !== false, (an) => { w.kind_darf = an; speichernW({ sofort: true }); })),
      zeile("frühestens", uhr(w.fruehestens, (v, i) => { w.fruehestens = v; speichernW({ feld: i }); })),
      zeile("höchste Lautstärke", zahl(w.max_laut, 10, 100, (v, i) => { w.max_laut = v; speichernW({ feld: i }); }), el("small", { text: "%" })),
      ordnerFeld("wecktoene", "Weckton-Ordner"),
      box,
      w.liste.length < 5 ? knopf("+ Wecker", () => {
        w.liste.push({ nr: Math.max(0, ...w.liste.map((x) => x.nr)) + 1, zeit: w.fruehestens > "07:00" ? w.fruehestens : "07:00",
                       tage: [0, 1, 2, 3, 4], ton: "", laut: w.max_laut, an: true });
        zeichne_(); speichernW({ sofort: true }); return Promise.resolve(); }, "leise", "") : null,
      standbyTest());
  }

  /* 6.1: Geht der Fernseher nachts aus (Standby), muss der Wecker ihn morgens per HDMI-CEC wieder einschalten können.
     Der Test schaltet ihn aus und nach 15 s wieder an und fragt jeweils, ob er wirklich aus bzw. an ist. */
  function standbyTest() {
    const stand = el("div", { class: "eh-hilfe" }, "Einen Moment …");
    const text = (t) => {
      const wann = t.geprueft ? ` (geprüft am ${t.geprueft.slice(8, 10)}.${t.geprueft.slice(5, 7)}. um ${t.geprueft.slice(11, 16)})` : "";
      if (t.laeuft) return "⏳ Test läuft: Der Fernseher geht gleich aus und nach etwa 15 Sekunden wieder an …";
      if (t.cec_an === true) return `✅ Der Wecker kann den Fernseher einschalten${wann}. Nach Gute Nacht geht er in den Standby und spart Strom.`;
      if (t.cec_an === false) return (t.cec_aus ? "⚠️ Der Fernseher ging aus, ließ sich aber nicht wieder einschalten" :
        "⚠️ Der Fernseher hat auf den Befehl nicht geantwortet") + `${wann}. Ist ein Wecker gestellt, bleibt er nachts an und zeigt den dunklen Nachthimmel.`;
      return "Noch nicht geprüft. Ist ein Wecker gestellt, bleibt der Fernseher nachts an und zeigt den dunklen Nachthimmel – " +
        "bis der Test zeigt, dass der Wecker ihn einschalten kann. Ohne Wecker geht er wie bisher aus.";
    };
    const zeige = (t) => stand.replaceChildren(text(t));
    const holen = () => hole("/api/eltern/cec-test").then((t) => { zeige(t); return t; });
    holen().catch(() => stand.replaceChildren(""));
    return el("div", { class: "eh-eintrag spalte" },
      el("b", { text: "📴 Fernseher nachts ausschalten" }), stand,
      knopf("Jetzt testen (aus und wieder an)", async () => {
        await sende("/api/eltern/cec-test");
        zeige({ laeuft: true });
        for (let i = 0; i < 25; i++) {
          await new Promise((f) => setTimeout(f, 3000));
          const t = await holen();
          if (!t.laeuft) return;
        }
        stand.replaceChildren("Keine Antwort vom Fernseher. Läuft die Eingabe (Fernbedienung)?");
      }, "leise", ""));
  }

  /* 4.2: Bilder für Retro-Spiele holen (EmulationStation zeigt sie in der Spieleliste) */
  function karteScraper() {
    const stand = el("div", { class: "eh-liste" }, hilfe("Einen Moment …"));
    let wache = null;
    const uhrzeit = (s) => s ? new Date(s * 1000).toTimeString().slice(0, 5) : "";
    const zeichne_ = (s) => {
      clearTimeout(wache);
      const systeme = Object.entries(s.systeme || {});
      const neu = systeme.reduce((n, [, x]) => n + (x.neu || 0), 0);
      const kopfzeile = s.laeuft ? `⏳ Läuft seit ${uhrzeit(s.start)} Uhr …` :
        s.ende ? `Zuletzt ${new Date(s.ende * 1000).toLocaleDateString("de-DE")} ${uhrzeit(s.ende)} Uhr: ${neu} neue Bilder` : "Noch nie gelaufen.";
      stand.replaceChildren(el("div", { text: kopfzeile }), s.fehler ? hilfe("⚠️ " + s.fehler) : "",
        ...systeme.filter(([, x]) => x.neu || (x.ohne || []).length || x.fehler).map(([name, x]) => el("details", { class: "eh-hilfe-box" },
          el("summary", { text: `${name}: ${x.neu} neu` + ((x.ohne || []).length ? ` · ${x.ohne.length} ohne Bild` : "") + (x.fehler ? " · " + x.fehler : "") }),
          (x.ohne || []).length ? hilfe("Ohne Bild: " + x.ohne.join(", ")) : null)));
      if (s.laeuft) wache = setTimeout(holen, 5000);
    };
    const holen = () => hole("/api/eltern/scraper").then(zeichne_).catch((e) => stand.replaceChildren(hilfe(e.message)));
    holen();
    return karte("Retro-Spiele: Bilder", stand,
      knopf("🖼️ Bilder für neue Spiele holen", async () => { await sende("/api/eltern/scraper"); setTimeout(holen, 1500); }, "", "Gestartet ✔"),
      hilfe("Nach dem Hochladen neuer ROMs. Holt nur, was fehlt (freie Bilder des libretro-Projekts), und läuft außerdem jede Nacht um 4 Uhr. RetroPie darf dabei nicht laufen – die Bilder erscheinen beim nächsten Start der Spieleliste."));
  }

  /* 4.1: Bluetooth - Tastatur, Controller, Kopfhörer koppeln (nur die Eltern, nicht am Fernseher) */
  function karteBluetooth() {
    const liste = el("div", { class: "eh-liste" }, hilfe("Einen Moment …"));
    const gefunden = el("div", { class: "eh-liste" });
    const bt = (aktion, mac) => sende("/api/eltern/bluetooth", { aktion, mac });
    const zeichne_ = (geraete) => liste.replaceChildren(...(geraete.length ? geraete.map((g) => el("div", { class: "eh-eintrag" },
      el("div", { class: "eh-app-name" }, el("b", { text: g.name }),
        el("small", { text: (g.verbunden ? "verbunden ✔" : "nicht verbunden") + (g.akku !== null ? ` · Akku ${g.akku} %` : "") })),
      el("div", { class: "eh-reihe eng" },
        g.verbunden ? knopf("Trennen", async () => zeichne_((await bt("trennen", g.mac)).geraete), "chip", "")
                    : knopf("Verbinden", async () => zeichne_((await bt("verbinden", g.mac)).geraete), "chip", ""),
        knopf("×", async () => { if (confirm(`„${g.name}“ entfernen? Danach muss es neu gekoppelt werden.`)) zeichne_((await bt("entfernen", g.mac)).geraete); }, "rund", ""))))
      : [hilfe("Noch keine Geräte gekoppelt.")]));
    hole("/api/eltern/bluetooth").then((a) => (a.fehler ? liste.replaceChildren(hilfe(a.fehler)) : zeichne_(a.geraete)))
      .catch((e) => liste.replaceChildren(hilfe(e.message)));
    const suchen = async () => {
      gefunden.replaceChildren(hilfe("Suche läuft (12 Sekunden) – das Gerät jetzt in den Kopplungsmodus schalten …"));
      const a = await bt("suchen");
      gefunden.replaceChildren(...(a.gefunden.length ? a.gefunden.map((g) => el("div", { class: "eh-eintrag" },
        el("div", { class: "eh-app-name" }, el("b", { text: g.name }), el("small", { text: g.mac })),
        knopf("Koppeln", async () => { zeichne_((await bt("koppeln", g.mac)).geraete); gefunden.replaceChildren(); }, "chip", "Gekoppelt ✔")))
        : [hilfe("Nichts gefunden. Ist das Gerät im Kopplungsmodus (meist eine Taste lange drücken, bis es blinkt)?")]));
    };
    return karte("Bluetooth", liste,
      knopf("🔍 Neue Geräte suchen", suchen, "leise", ""), gefunden,
      hilfe("Für Tastatur, Controller und Kopfhörer. Geräte, die beim Koppeln eine Zahl zum Eintippen verlangen, bitte per SSH koppeln (Anleitung)."));
  }

  /* 4.1: Sicherung herunterladen / einspielen (ohne PIN und Telegram-Token) */
  function karteSicherung() {
    const datei = el("input", { type: "file", accept: ".zip,application/zip", hidden: true });
    const laden_ = async (ohneBilder = false) => {
      const antwort = await fetch("/api/eltern/sicherung" + (ohneBilder === true ? "?bilder=0" : ""), { headers: { "X-FF-Eltern": leseElternToken() } });
      if (!antwort.ok) {
        const grund = (await antwort.json().catch(() => ({}))).fehler || "Sicherung ging nicht.";
        kleiner.hidden = ohneBilder === true;                       /* v9: zu groß für den Pi - dann eben ohne Bilder */
        throw new Error(grund);
      }
      kleiner.hidden = true;
      const name = (antwort.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || "fernsehfranzi-sicherung.zip";
      const a = el("a", { href: URL.createObjectURL(await antwort.blob()), download: name });
      document.body.append(a); a.click(); a.remove();
    };
    const kleiner = knopf("⬇ Ohne Bilder herunterladen", () => laden_(true), "leise", "Heruntergeladen ✔");
    kleiner.hidden = true;
    datei.addEventListener("change", async () => {
      const f = datei.files[0];
      datei.value = "";
      if (!f || !confirm(`„${f.name}“ einspielen? Der jetzige Stand wird vorher auf dem Pi gesichert, danach lädt der Fernseher neu.`)) return;
      try {
        const antwort = await fetch("/api/eltern/sicherung-einspielen", { method: "POST", body: f,
          headers: { ...anfrageKopf(false), "Content-Type": "application/zip" } });
        const d_ = await antwort.json();
        if (!antwort.ok) throw new Error(d_.fehler || "Einspielen ging nicht.");
        zeige(d_.meldung);
        setTimeout(laden, 8000);
      } catch (e) { zeige(fehlerText(e), true); }
    });
    return karte("Sicherung",
      hilfe("Alles Eingestellte, Zeitkonto, Statistik, Gutscheine, Nachrichten, Sticker und die gemalten Bilder – als ZIP-Datei. Ohne PIN und ohne Telegram-Token."),
      el("div", { class: "eh-reihe" },
        knopf("⬇ Sicherung herunterladen", () => laden_(), "", "Heruntergeladen ✔"), kleiner,
        knopf("⬆ Sicherung einspielen …", () => { datei.click(); return Promise.resolve(); }, "leise", "")),
      datei);
  }

  /* 4.1: Was läuft gerade? Ein Bild vom Fernseher (nur Chromium; am TV erscheint kurz „📷“) */
  function fotoBereich() {
    const bild = el("img", { class: "eh-foto", alt: "Bild vom Fernseher", hidden: true });
    const text = el("small", { class: "eh-hilfe" });
    const holen = async () => {
      text.textContent = "Einen Moment …";
      const antwort = await fetch("/api/eltern/bildschirm", { headers: { "X-FF-Eltern": leseElternToken() } });
      if (!antwort.ok) {
        let grund = "Kein Bild.";
        try { grund = (await antwort.json()).fehler || grund; } catch (_) { /* kein JSON */ }
        bild.hidden = true; text.textContent = grund;
        throw new Error(grund);
      }
      if (bild.src) URL.revokeObjectURL(bild.src);
      bild.src = URL.createObjectURL(await antwort.blob());
      bild.hidden = false;
      text.textContent = `Stand ${new Date().toTimeString().slice(0, 5)} Uhr · am Fernseher erschien kurz „📷“`;
    };
    return el("div", { class: "eh-foto-box" }, knopf("📷 Was läuft gerade?", holen, "", "Bild geholt ✔"), bild, text);
  }

  /* 4.4: Fotos/Sprache/Videos aus dem Verlauf (mit Eltern-Sitzung geholt, als blob angezeigt) */
  async function mediumZeigen(medium) {
    /* 8.0.93: iPhone/Safari spielen kein Ogg-Opus - dann holt der Server eine m4a-Fassung */
    const ogg = /\.ogg$/.test(medium.datei || "") && !document.createElement("audio").canPlayType('audio/ogg; codecs="opus"');
    const a = await fetch("/medien/" + medium.datei + (ogg ? "?format=m4a" : ""), { headers: { "X-FF-Eltern": leseElternToken() } });
    if (!a.ok) throw new Error("Nicht mehr da (nach 7 Tagen gelöscht).");
    const url = URL.createObjectURL(await a.blob());
    const inhalt = medium.art === "foto" ? el("img", { src: url, class: "eh-foto" })
      : el(medium.art === "video" ? "video" : "audio", { src: url, controls: true, autoplay: true, class: "eh-foto" });
    const box = el("div", { class: "eh-medium-box" }, inhalt, knopf("Schließen", () => { box.remove(); URL.revokeObjectURL(url); return Promise.resolve(); }, "", ""));
    document.body.append(box);
  }

  /* ================================================================ Speicherplatz und Fotoalbum (4.4) */
  function karteSpeicherFotoalbum() {
    const sp = d.einstellungen.speicher = Object.assign({ limit_mb: 200 }, d.einstellungen.speicher || {});
    const fa = d.einstellungen.fotoalbum = Object.assign({ erlaubt: false, ordner: "", bildschirmschoner: false, auswahl: [] }, d.einstellungen.fotoalbum || {});
    const s = d.speicher || { belegt_mb: 0, limit_mb: sp.limit_mb };
    return karte("🖼️ Fotoalbum und Speicherplatz",
      hilfe(`Zeichnungen und Album-Fotos belegen ${s.belegt_mb} von ${s.limit_mb} MB.` + (s.voll ? " Der Speicher ist voll – das Kind muss erst alte Bilder löschen (Fotoalbum am Fernseher)." : "")),
      zeile("Speicherplatz für das Kind (MB)", zahl(sp.limit_mb, 10, 5000, (v, i) => { sp.limit_mb = v; einstellung("speicher", sp, { feld: i }); })),
      zeile("Fotoalbum erlauben", schalter(fa.erlaubt, (an) => { fa.erlaubt = an; einstellung("fotoalbum", fa, { sofort: true }); })),
      ordnerFeld("fotos", "Foto-Ordner"),
      hilfe("Am Fernseher wählt das Kind in der Kachel „Fotoalbum“ Bilder aus diesem Ordner und aus seinem Album (⭐) und startet mit „▶ Diashow“ " +
            "selbst eine Diashow, zum Beispiel wenn Freunde zu Besuch sind. Als Bildschirmschoner gibt es sie unter Gerät → Bildschirmschoner & Standby."));
  }

  /* ================================================================ Handy-Spiele (4.3) */
  function karteHandyspiele() {
    const hs = d.einstellungen.handyspiele = Object.assign({ aktiv: false, port: 8767 }, d.einstellungen.handyspiele || {});
    return karte("📱 Handy-Spiele",
      hilfe("Am Fernseher gibt es dann die Kachel „Mit Handys spielen“: Der Fernseher zeigt einen QR-Code, jeder scannt ihn " +
            "und spielt am eigenen Handy mit – Buzzer-Runde, Quizrennen, Malen & Raten, Raumschiff-Rettung und Ton-Treffer. " +
            "Das Kind spielt mit der Fernbedienung. Der Zugang fürs Heimnetz ist nur offen, solange am Fernseher ein Spiel läuft, " +
            "und kann nur das Spiel. Die Zeit zählt wie bei jedem Spiel mit Timer."),
      zeile("Handy-Spiele erlauben", schalter(hs.aktiv, (an) => { hs.aktiv = an; einstellung("handyspiele", hs, { sofort: true }); })),
      zeile("Neigen und Schütteln erlauben", schalter(hs.bewegung !== false, (an) => { hs.bewegung = an; einstellung("handyspiele", hs, { sofort: true }); })),
      hilfe("Gelenkt wird ab Werk mit dem Daumen. Auf dem Handy kann jeder auf Bewegung umstellen, wenn das hier erlaubt ist."),
      hilfe(`Die Handys verbinden sich über Port ${hs.port}. Ton-Treffer braucht das USB-Mikrofon am Fernseher.`));
  }

  /* ================================================================ HTTPS im Heimnetz (8.0.141) */
  function karteHttps() {
    const lan = d.einstellungen.eltern_lan = Object.assign({ aktiv: true, port: 8766 }, d.einstellungen.eltern_lan || {});
    const t = d.tls || {};
    return karte("🔒 Verschlüsselt im Heimnetz (HTTPS)",
      hilfe("Eltern-Seite und Mitspielen laufen dann über https:// – niemand im WLAN kann mitlesen, und Handys dürfen bei der " +
            "Lautstärke-Rakete ihr eigenes Mikrofon benutzen. Das Zertifikat stellt der Fernseher selbst aus: Beim ersten Öffnen " +
            "warnt der Browser einmal („nicht sicher“/„Zertifikat unbekannt“) – dort „Erweitert → trotzdem öffnen“ wählen. " +
            "Ohne jede Warnung (und als installierbare App): Zertifikat des Fernsehers einmal aufs Handy laden – siehe Hilfe & Anleitungen → 📲 Als App aufs Handy."),
      zeile("HTTPS benutzen", schalter(Boolean(lan.tls), (an) => {
        lan.tls = an;
        einstellung("eltern_lan", lan, { sofort: true });
        /* der Server startet in wenigen Sekunden mit der neuen Adresse neu - dorthin wechseln */
        zeige((an ? "HTTPS an – die Seite wechselt gleich zu https://" : "HTTPS aus – die Seite wechselt gleich zu http://") + " (danach einmal die PIN eingeben).");
        setTimeout(() => { location.href = location.href.replace(/^https?:/, an ? "https:" : "http:"); }, 7000);
      })),
      t.an && t.fingerabdruck ? hilfe(`Fingerabdruck (steht auch am Fernseher im Elternbereich): ${t.fingerabdruck.slice(0, 23)} …` +
                                      (t.bis ? ` · gültig bis ${t.bis.split("-").reverse().join(".")}` : "")) : null,
      httpsAnleitung());
  }
  /* 8.0.150: Kurzanleitung für die Handys (Neige-Steuerung und Handy-Mikrofon gibt es nur mit https://) */
  function httpsAnleitung() {
    const schritte = (titel, liste) => el("div", { class: "eh-anleitung" }, el("b", { text: titel }),
      el("ol", {}, ...liste.map((t) => el("li", { text: t }))));
    return el("details", { class: "eh-mehr" }, el("summary", { text: "📱 So geht’s auf dem Handy" }),
      schritte("Einmal einrichten", [
        "Hier „HTTPS benutzen“ einschalten. Die Seite lädt nach ein paar Sekunden neu mit https:// – einmal die PIN eingeben.",
        "Am Fernseher „📱 Mit Handys spielen“ öffnen und den QR-Code mit der Handy-Kamera scannen. Die Adresse beginnt jetzt mit https://.",
        "Der Browser warnt einmal, weil der Fernseher sein Zertifikat selbst ausstellt. Das ist bei diesem Gerät in Ordnung.",
        "Die Eltern-Seite und das Mitspielen haben verschiedene Ports – die Warnung kann deshalb für jede Adresse einmal kommen."]),
      schritte("iPhone / iPad (Safari)", [
        "Bei „Diese Verbindung ist nicht privat“ auf „Details einblenden“ tippen.",
        "Unten „diese Website besuchen“ antippen und noch einmal mit „Website besuchen“ bestätigen.",
        "Beim Mitspielen „📱 Bewegen“ antippen und „Bewegung und Ausrichtung“ erlauben. Im Spiel „Mitte setzen“, wie das Kind das Handy hält."]),
      schritte("Android (Chrome)", [
        "Bei „Die Verbindung ist nicht privat“ auf „Erweitert“ tippen.",
        "„Weiter zu … (unsicher)“ antippen. Oben steht danach „Nicht sicher“ – das ist hier normal, die Verbindung ist trotzdem verschlüsselt.",
        "Beim Mitspielen „📱 Bewegen“ antippen. Im Spiel „Mitte setzen“ tippen, wie das Kind das Handy hält."]),
      hilfe("Fragt der Browser nach einigen Tagen oder nach einem Update wieder, einfach erneut bestätigen. Ohne HTTPS lenken die Kinder " +
            "mit dem Daumen – das klappt immer. Wer sichergehen will: Der Fingerabdruck oben steht auch am " +
            "Fernseher im Elternbereich; im Browser bei der Warnung unter „Zertifikat anzeigen“ muss derselbe stehen."));
  }

  /* 8.0.98: Englisch-Wörter aus der Schule - eine Zeile je Wort „englisch = deutsch“ */
  function karteEnglischWoerter() {
    /* 8.0.266: während der Fernseher einspricht, die Anzeige alle 10 s auffrischen (nicht beim Tippen) */
    if (d.englisch_ton?.laeuft) setTimeout(() => { if (text.isConnected && document.activeElement !== text) laden(); }, 10000);
    const inh = d.einstellungen.inhalte = d.einstellungen.inhalte || { witze: [], quiz: [] };
    const text = el("textarea", { rows: 8, class: "eh-breit", maxlength: 12000, placeholder: "dog = Hund\nschool bag = Schulranzen\nI like apples. = Ich mag Äpfel." });
    text.value = (inh.englisch || []).map((w) => `${w.en} = ${w.de}`).join("\n");
    const lesen = () => text.value.split("\n").map((z) => z.split("=")).filter((t) => t.length === 2 && t[0].trim() && t[1].trim())
      .map(([en, de]) => ({ en: en.trim().slice(0, 40), de: de.trim().slice(0, 40) })).slice(0, 300);
    return karte("🇬🇧 Englisch-Wörter aus der Schule",
      hilfe("Tragt die Vokabeln aus der Schule ein – eine Zeile je Wort: englisch = deutsch. Am Fernseher erscheinen sie unter " +
            "Lernort → Englisch → „Wörter aus der Schule“. Falsche Wörter kommen in die Wiederholen-Kartei; der Wochenbericht nennt sie."),
      /* 8.0.263: Vorsprechen mit Piper auf dem Gerät */
      d.englisch_ton ? hilfe(d.englisch_ton.piper
        ? `🔊 Vorsprechen: ${d.englisch_ton.fertig} von ${d.englisch_ton.gesamt} Wörtern haben Ton` + (d.englisch_ton.laeuft ? " – der Fernseher spricht gerade die neuen ein …" : "") +
          (d.englisch_ton.fehler ? ` ⚠️ ${d.englisch_ton.fehler}` : "")
        : "🔇 Eure eigenen Wörter haben noch keinen Ton: Dafür muss die Sprachausgabe Piper auf dem Fernseher eingerichtet sein. Die eingebauten Wörter sprechen trotzdem.") : "",
      text,
      knopf("Speichern", () => {
        /* 8.0.265: Zeilen ohne „=“ nicht mehr stillschweigend verwerfen (Sebastian: Wort verschwand nach dem Speichern) */
        const falsch = text.value.split("\n").map((z, i) => [z.trim(), i + 1]).filter(([z]) => z && !/^[^=]+=[^=]+$/.test(z));
        if (falsch.length) {
          throw new Error(`Zeile ${falsch.map(([, n]) => n).join(", ")}: bitte „englisch = deutsch“ schreiben, z. B. „${falsch[0][0].replace(/=.*/, "").trim() || "dog"} = …“. Nichts gespeichert.`);
        }
        inh.englisch = lesen(); text.value = inh.englisch.map((w) => `${w.en} = ${w.de}`).join("\n");
        return sende("/api/eltern/einstellungen", { einstellungen: { inhalte: { witze: inh.witze || [], quiz: inh.quiz || [], klasse: inh.klasse || 0, englisch: inh.englisch } } })
          .then(() => { zeige(`${inh.englisch.length} Wörter gespeichert ✔`); setTimeout(() => { if (text.isConnected) laden(); }, 1500); }); }));
  }

  /* ================================================================ Eigene Inhalte (3.5) */
  function eigeneInhalte() {
    const inh = d.einstellungen.inhalte = d.einstellungen.inhalte || { witze: [], quiz: [] };
    inh.quiz = inh.quiz || [];
    /* 6.8.8: ein Witz = mehrere Zeilen (alte Frage/Pointe werden zu zwei Zeilen) */
    inh.witze = (inh.witze || []).map((w) => (Array.isArray(w.zeilen) ? w : { zeilen: [w.frage || "", w.pointe || ""].filter((z) => z.trim()) }));
    return { inh, speichernI: (opt) => einstellung("inhalte", {
      witze: inh.witze.map((w) => ({ zeilen: w.zeilen.map((z) => z.trim()).filter(Boolean).slice(0, 10) })).filter((w) => w.zeilen.length),
      quiz: inh.quiz.filter(frageFertig), klasse: inh.klasse || 0, englisch: inh.englisch || [] }, opt) };
  }
  const frageFertig = (q) => Boolean(q.frage.trim() && q.richtig.trim() && q.falsch.every((f) => f.trim()));

  function karteWitze() {
    const { inh, speichernI } = eigeneInhalte();
    const witzBox = el("div", { class: "eh-liste" });
    const zeichneW = () => witzBox.replaceChildren(...inh.witze.map((w, n) => {
      const text = el("textarea", { rows: Math.max(2, w.zeilen.length), class: "eh-breit", maxlength: 1500,
                                    placeholder: "Eine Zeile pro Zeile – am Fernseher erscheint jede mit OK.\nDie letzte ist die Pointe." });
      text.value = w.zeilen.join("\n");
      text.addEventListener("input", () => { w.zeilen = text.value.split("\n"); speichernI({ feld: text }); });
      return el("div", { class: "eh-eintrag spalte" }, el("div", { class: "eh-reihe eng" }, text,
        knopf("×", () => { inh.witze.splice(n, 1); zeichneW(); speichernI({ sofort: true }); return Promise.resolve(); }, "rund", "")));
    }));
    zeichneW();
    return karte("😄 Eigene Witze",
      hilfe("Kommen zu den eingebauten dazu: Franzi erzählt sie in ihrem Zimmer. Ein Witz darf mehrere Zeilen haben (z. B. ein Gespräch): Am Fernseher erscheint jede Zeile mit OK, die letzte ist die Pointe."),
      witzBox, knopf("+ Witz", () => { inh.witze.push({ zeilen: [""] }); zeichneW(); return Promise.resolve(); }, "leise", ""));
  }

  /* 9.3.2: Quizfragen gehören zum Lernort - einzeln in den Runden ihres Fachs, nicht mehr als eigene Station */
  const FRAGE_FAECHER = [["mathe", "Mathe"], ["deutsch", "Deutsch"], ["sachkunde", "Sachkunde"], ["englisch", "Englisch"], ["wissen", "Wissen"], ["aus", "Nicht beim Lernen"]];
  function karteQuizfragen() {
    const { inh, speichernI } = eigeneInhalte();
    const quizBox = el("div", { class: "eh-liste" });
    const zeichneQ = () => quizBox.replaceChildren(...inh.quiz.map((q, n) => {
      const noch = el("small", { class: "el-noch", text: "Noch nicht vollständig, wird noch nicht gefragt." });
      noch.hidden = frageFertig(q);
      const feld = (platz, lies, setze, max = 60) => eingabe(lies, (v, i) => { setze(v); noch.hidden = frageFertig(q); speichernI({ feld: i }); }, { type: "text", class: "eh-breit", placeholder: platz, maxlength: max });
      return el("div", { class: "eh-eintrag spalte" },
        el("div", { class: "eh-reihe eng" }, feld("Frage", q.frage, (v) => { q.frage = v; }, 120),
          knopf("×", () => { inh.quiz.splice(n, 1); zeichneQ(); speichernI({ sofort: true }); return Promise.resolve(); }, "rund", "")),
        zeile("Kommt dran in", auswahl(FRAGE_FAECHER, q.fach || "wissen", (v) => { q.fach = v; speichernI({ sofort: true }); })),
        feld("Richtige Antwort", q.richtig, (v) => { q.richtig = v; }),
        ...[0, 1, 2].map((i) => feld(`Falsche Antwort ${i + 1}`, q.falsch[i], (v) => { q.falsch[i] = v; })), noch);
    }));
    zeichneQ();
    return karte("❓ Eigene Quizfragen",
      hilfe("Eure Fragen kommen einzeln in den normalen Runden des Fachs vor, das ihr wählt: höchstens eine je Runde. War die Antwort richtig, kommt die Frage erst nach einer Woche wieder, danach immer seltener. " +
            "Für diese Fragen gibt es keine Diamanten. Im Quizrennen mit Handys sind sie immer dabei."),
      inh.quiz.length ? null : el("p", { class: "eh-leer-text", text: "Noch keine eigene Frage." }), quizBox,
      knopf("+ Quizfrage", () => { inh.quiz.push({ frage: "", richtig: "", falsch: ["", "", ""], fach: "wissen" }); zeichneQ(); return Promise.resolve(); }, "leise", ""));
  }

  /* 8.0.279: Sticker-Album als Raster - gesammelte hell mit Datum, offene blass mit „wofür“ */
  function karteStickerAlbum() {
    const alle = d.sticker || [];
    const gesammelt = alle.filter((s) => s.seit).length;
    const datum = (t) => `${t.slice(8, 10)}.${t.slice(5, 7)}.${t.slice(2, 4)}`;
    const zelle = (s) => el("div", { class: "eh-st-zelle" + (s.seit ? " da" : ""), title: s.seit ? `${s.name} – ${datum(s.seit)}` : `Noch offen: ${s.bedingung || s.name}` },
      el("div", { class: "eh-st-bild" }, s.bild ? el("img", { src: s.bild, alt: "", loading: "lazy" }) : el("span", { text: s.symbol })),
      el("b", { text: s.name }), el("small", { text: s.seit ? datum(s.seit) : (s.bedingung || "noch offen") }));
    const da = alle.filter((s) => s.seit).sort((a, b) => b.seit.localeCompare(a.seit));
    const offen = alle.filter((s) => !s.seit);
    return karte(`Sticker-Album (${gesammelt} von ${alle.length})`,
      da.length ? el("div", { class: "eh-st-raster" }, ...da.map(zelle)) : hilfe("Noch keine Sticker gesammelt."),
      offen.length ? el("details", { class: "eh-mehr" }, el("summary", { text: `Noch offen (${offen.length}) – wofür es Sticker gibt` }),
        el("div", { class: "eh-st-raster" }, ...offen.map(zelle))) : "");
  }

  /* 8.0.279: Sticker-Bild vom Handy: quadratisch auf 256 px, PNG (Transparenz bleibt) */
  function stickerBild(datei) {
    return new Promise((ok, fehler) => {
      const url = URL.createObjectURL(datei);
      const img = new Image();
      img.onload = () => {
        const g = 256, k = g / Math.max(img.naturalWidth, img.naturalHeight);   /* kleine Bilder werden groß gezogen */
        const b = Math.round(img.naturalWidth * k), h = Math.round(img.naturalHeight * k);
        const c = el("canvas", { width: g, height: g });
        c.getContext("2d").drawImage(img, (g - b) / 2, (g - h) / 2, b, h);
        URL.revokeObjectURL(url);
        ok(c.toDataURL("image/png"));
      };
      img.onerror = () => { URL.revokeObjectURL(url); fehler(new Error("Das Bild lässt sich nicht öffnen.")); };
      img.src = url;
    });
  }

  function karteStickerEigen() {
    const eigene = d.einstellungen.sticker_eigen = d.einstellungen.sticker_eigen || [];
    const gueltig = () => eigene.filter((s) => s.name.trim() && s.symbol.trim());
    const speichernS = (opt) => einstellung("sticker_eigen", gueltig(), opt);
    const info = (id) => d.sticker.find((s) => s.id === id) || {};
    const seit = (id) => info(id).seit;
    const box = el("div", { class: "eh-liste" });
    const bildKnoepfe = (s) => {
      const datei = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", hidden: true });
      datei.addEventListener("change", async () => {
        const f = datei.files[0]; datei.value = "";
        if (!f) return;
        if (!s.name.trim()) { zeige("Bitte zuerst einen Namen eintragen.", true); return; }
        try {
          await sende("/api/eltern/einstellungen", { einstellungen: { sticker_eigen: gueltig() } });
          await sende("/api/eltern/sticker-bild", { id: s.id, bild: await stickerBild(f) });
          zeige("Bild gespeichert ✔");
          await laden();
        } catch (e) { zeige(fehlerText(e), true); }
      });
      return [datei,
        knopf(info(s.id).bild ? "🖼️ Anderes Bild" : "🖼️ Eigenes Bild", () => { datei.click(); return Promise.resolve(); }, "leise", ""),
        info(s.id).bild ? knopf("Bild entfernen", () => sende("/api/eltern/sticker-bild-loeschen", { id: s.id }).then(laden), "leise", "Entfernt ✔") : null];
    };
    const vorschau = (s) => el("div", { class: "eh-st-bild klein" },
      info(s.id).bild ? el("img", { src: info(s.id).bild, alt: "" }) : el("span", { text: s.symbol || "❔" }));
    const zeichne_ = () => box.replaceChildren(...eigene.map((s, n) => el("div", { class: "eh-eintrag spalte eh-st-eigen" },
      el("div", { class: "eh-reihe eng" },
        vorschau(s),
        auswahl([["", "Symbol"], ...STICKER_SYMBOLE.map((z) => [z, z])], s.symbol, (v) => { s.symbol = v; zeichne_(); speichernS({ sofort: true }); }),
        eingabe(s.name, (v, i) => { s.name = v; speichernS({ feld: i }); }, { type: "text", class: "eh-breit", maxlength: 30, placeholder: "Name, z. B. Zimmer-Profi" }),
        knopf("×", () => { eigene.splice(n, 1); zeichne_(); speichernS({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      eingabe(s.bedingung || "", (v, i) => { s.bedingung = v; speichernS({ feld: i }); }, { type: "text", class: "eh-breit", maxlength: 80, placeholder: "wofür, z. B. Zimmer aufgeräumt" }),
      el("div", { class: "eh-reihe eng" }, ...bildKnoepfe(s)),
      seit(s.id) ? el("small", { class: "eh-gut", text: `vergeben am ${seit(s.id)} ✔` }) :
        knopf("🏅 Jetzt vergeben", async () => {
          await speichernS({ sofort: true });
          await sende("/api/eltern/einstellungen", { einstellungen: { sticker_eigen: eigene.filter((x) => x.name.trim() && x.symbol.trim()) } });
          await sende("/api/eltern/sticker-vergeben", { id: s.id });
          await laden();
        }, "haupt", "Vergeben ✔"))));
    zeichne_();
    return karte("Eigene Sticker",
      hilfe("Eigene Belohnungs-Sticker für das Album – zum Beispiel fürs Zimmeraufräumen. Vergeben von Hand, das Kind sieht sie im Sticker-Album. " +
            "Statt eines Symbols könnt ihr ein eigenes Bild hochladen (PNG mit durchsichtigem Hintergrund sieht am schönsten aus, es wird quadratisch auf 256 px verkleinert)."),
      box,
      eigene.length < 30 ? knopf("+ Sticker", () => {
        eigene.push({ id: "eigen-" + Math.random().toString(36).slice(2, 10), name: "", symbol: "🌟", bedingung: "" });
        zeichne_(); return Promise.resolve(); }, "leise", "") : null);
  }

  /* ================================================================ Gutscheine (3.5) */
  function karteGutscheine() {
    /* 8.0.49: je Art nur die passenden Felder - Nachrichten: wie viele; VIP: Minuten und Nachrichten; sonst Minuten */
    const z = { art: "normal", minuten: 15, nachrichten: 10, anzahl: 1 };
    const felder = el("div");
    const liste = el("div", { class: "eh-liste" });
    const zeichneListe = () => {
      const codes = (d.gutscheine || []).slice().reverse();
      liste.replaceChildren(...(codes.length ? kurzliste(codes.slice(0, 200).map((c) => el("div", { class: "eh-eintrag" },
        el("div", { class: "eh-app-name" }, el("b", { class: "eh-code", text: c.code.replace(/(\d{3})(\d{3})/, "$1 $2") }),
          el("small", { text: `${GUTSCHEIN_ART[c.art] || c.art} · ${c.minuten}${c.art === "nachrichten" ? " Nachrichten" : " min"}` +
                              (c.nachrichten ? ` + ${c.nachrichten} Nachrichten` : "") +
                              (c.eingeloest ? ` · eingelöst ${c.eingeloest.slice(8, 10)}.${c.eingeloest.slice(5, 7)}. ${c.eingeloest.slice(11, 16)}` : "") })),
        c.eingeloest ? el("small", { class: "eh-gut", text: "✔" }) :
          knopf("×", async () => { await sende("/api/eltern/gutschein-loeschen", { code: c.code });
            d.gutscheine = d.gutscheine.filter((x) => x.code !== c.code); zeichneListe(); }, "rund", "Gelöscht ✔"))), 8)
        : [hilfe("Noch keine Gutscheine.")]));
    };
    zeichneListe();
    const MINUTEN = [15, 30, 45, 60, 90, 120].map((w) => [String(w), `${w} min`]);
    const NACHRICHTEN = [5, 10, 15, 20, 30, 50].map((w) => [String(w), `${w} Nachrichten`]);
    function zeichneFelder() {
      if (z.art === "nachrichten" && !NACHRICHTEN.some(([w]) => +w === z.minuten)) z.minuten = 10;
      if (z.art !== "nachrichten" && !MINUTEN.some(([w]) => +w === z.minuten)) z.minuten = 15;
      felder.replaceChildren(...[
        z.art === "nachrichten" ? zeile("Nachrichten mehr", auswahl(NACHRICHTEN, String(z.minuten), (v) => { z.minuten = +v; }))
          : zeile(z.art === "vip" ? "Zeit mit Freunden" : "Minuten", auswahl(MINUTEN, String(z.minuten), (v) => { z.minuten = +v; })),
        z.art === "vip" ? zeile("Nachrichten mehr", auswahl([["0", "keine"], ...NACHRICHTEN], String(z.nachrichten), (v) => { z.nachrichten = +v; })) : null,
      ].filter(Boolean));
    }
    zeichneFelder();
    const drucken = () => {
      const offen = (d.gutscheine || []).filter((c) => !c.eingeloest);
      if (!offen.length) { zeige("Keine offenen Gutscheine zum Drucken.", true); return; }
      const fenster = window.open("", "_blank");
      if (!fenster) { zeige("Bitte Pop-ups für diese Seite erlauben.", true); return; }
      fenster.document.write(`<!doctype html><meta charset="utf-8"><title>Gutscheine</title><style>
        body{font-family:sans-serif;display:grid;grid-template-columns:repeat(2,1fr);gap:8mm;padding:10mm}
        .g{border:2px dashed #888;border-radius:6mm;padding:6mm;text-align:center;break-inside:avoid}
        .c{font-size:30pt;font-weight:800;letter-spacing:4pt;margin:3mm 0}.a{font-size:13pt}</style>` +
        offen.map((c) => `<div class="g"><div class="a">${c.art === "besonders" ? "⭐ Besonderer Gutschein" : c.art === "bildschirm" ? "📺 Bildschirmzeit-Gutschein"
          : GUTSCHEIN_TOPF[c.art] ? `${GUTSCHEIN_TOPF[c.art][0]} Gutschein` : c.art === "nachrichten" || c.art === "vip" ? "💎 VIP-Gutschein" : "🎟️ Gutschein"}</div>` +
          `<div class="c">${c.code.replace(/(\d{3})(\d{3})/, "$1 $2")}</div><div class="a">${c.art === "nachrichten" ? `${c.minuten} Nachrichten mehr` : `${c.minuten} Minuten`}` +
          `${c.art === "besonders" ? " – geht immer" : c.art === "bildschirm" ? " mehr Bildschirmzeit (Filme, Musik)" : GUTSCHEIN_TOPF[c.art] ? ` mehr ${GUTSCHEIN_TOPF[c.art][1]}` : c.art === "vip" ? " mit Freunden schreiben, auch in der Pause" + (c.nachrichten ? ` + ${c.nachrichten} Nachrichten` : "")
          : c.art === "nachrichten" ? " im Messenger" : " mehr Spielzeit"}</div></div>`).join(""));
      fenster.document.close();
      fenster.focus();
      fenster.print();
    };
    return karte("Gutscheine",
      hilfe("Zum Ausdrucken: Das Kind tippt den Code am Fernseher ein (Kachel „Gutschein“). Spielzeit = mehr Zeit für alles (auch Spiele), Bildschirmzeit = mehr Zeit für alles außer Spiele (Filme, Musik, Internet), nur Spiele/Internet/Filme = gezielt nur dafür (kostet die übrige Bildschirmzeit nicht) – alle nur außerhalb der Sperrzeiten. Besonders = so viele Minuten geht alles, auch nachts, und nichts zählt. Eingelöster Bonus steht am Fernseher oben bei der Restzeit."),
      el("div", { class: "eh-feld" }, el("span", { text: "Art" }), segment([["normal", "🎟️ Spielzeit"], ["bildschirm", "📺 Bildschirmzeit"], ["gaming", "🎮 nur Spiele"], ["internet", "🌐 nur Internet"],
        ["multimedia", "🎬 nur Filme"], ["besonders", "⭐ besonders"],
        ["nachrichten", "💬 Nachrichten"], ["vip", "💎 VIP-Freunde"]], z.art, (w) => { z.art = w; zeichneFelder(); })),
      felder,
      hilfe("💬 Nachrichten = heute so viele Nachrichten mehr im Messenger. 💎 VIP-Freunde = so viele Minuten mit Freunden schreiben und lesen, auch in Sperrzeiten, und so viele Nachrichten mehr."),
      zeile("Wie viele Gutscheine erstellen?", auswahl([1, 2, 3, 5, 10].map((n) => [String(n), n === 1 ? "1 Gutschein" : `${n} Gutscheine`]), String(z.anzahl), (v) => { z.anzahl = +v; })),
      el("div", { class: "eh-reihe" },
        knopf("Gutscheine erstellen", async () => {
          const antwort = await sende("/api/eltern/gutscheine", { art: z.art, minuten: z.minuten, anzahl: z.anzahl, nachrichten: z.art === "vip" ? z.nachrichten : 0 });
          d.gutscheine = (d.gutscheine || []).concat(antwort.neu); zeichneListe();
        }, "haupt", "Erstellt ✔"),
        knopf("🖨️ Offene drucken", async () => drucken(), "leise", "")),
      liste);
  }

  /* ================================================================ 8.0.146: Statistik in eltern-statistik.js */
  let statistikSeiteTeil = null;
  function seiteStatistik(...a) { return statistikSeiteTeil.seiteStatistik(...a); }

  /* ================================================================ 6.0: Klang-Ordner (eigene Klänge) */
  /* 6.9.47: Bildschirmschoner (Franzi + Uhr) und Standby nach Minuten ohne Eingabe */
  function karteBildschirm() {
    const bs = d.einstellungen.bildschirm || {};   /* 8.0.257: dasselbe Objekt wie „Bild & Auflösung“ */
    const b = d.einstellungen.bildschirm = Object.assign(bs, Object.assign({ schoner_min: 5, schoner_art: "bautrupp", standby_min: 0, rand_prozent: 0 }, d.bildschirm || {}, { ...bs }));
    const speichernB = () => einstellung("bildschirm", { schoner_min: b.schoner_min, schoner_art: b.schoner_art, standby_min: b.standby_min, rand_prozent: b.rand_prozent }, { sofort: true });
    return karte("🖥️ Bildschirmschoner & Standby",
      zeile("Bildschirmschoner nach", auswahl([["0", "aus"], ["2", "2 min"], ["5", "5 min"], ["10", "10 min"], ["15", "15 min"], ["30", "30 min"]],
        String(b.schoner_min), (v) => { b.schoner_min = +v; speichernB(); })),
      zeile("Was zu sehen ist", auswahl([["bautrupp", "Franzis Bautrupp"], ["franzi", "Franzi und Uhr"], ["fotos", "Diashow"]], b.schoner_art, (v) => { b.schoner_art = v; speichernB(); })),
      hilfe("Franzis Bautrupp: Viele bunte Franzis bauen jede Minute die große Uhr um. Franzi und Uhr: ruhig, Franzi döst. Diashow: Bilder aus dem Fotoalbum oder eigene Zeichnungen. " +
            "Das Bild wandert immer ein wenig, das schont den Fernseher. Nachts kommt das dunkle Nachtbild."),
      zeile("Fernseher aus (Standby) nach", auswahl([["0", "nie"], ["15", "15 min"], ["30", "30 min"], ["60", "1 Stunde"], ["90", "1½ Stunden"], ["120", "2 Stunden"]],
        String(b.standby_min), (v) => { b.standby_min = +v; speichernB(); })),
      hilfe("Nur, wenn niemand eine Taste drückt und nichts läuft (kein Video, Hörbuch, Musik, Spiel). Eine Minute vorher erscheint ein Hinweis. Ist ein Wecker eingestellt und das Einschalten per CEC nicht geprüft, bleibt der Fernseher an."),
      hilfe("Bildrand-Ausgleich, Bildausgabe und Animationen: Karte „🖥️ Bild & Auflösung“ (8.0.257)."));
  }

  /* 6.9.40: EIN gemeinsames Objekt für alle Klang-Karten (sonst überschreibt eine Karte beim Speichern die andere) */
  function klangEinst() {
    const kl = d.einstellungen.klaenge = d.einstellungen.klaenge || {};
    for (const [k, v] of Object.entries({ ordner: "", ordner_arten: {}, ereignisse: {}, bedienung_laut: 100, musik: {}, weiter: true })) if (kl[k] === undefined) kl[k] = v;
    return kl;
  }
  function karteEigeneKlaenge() {
    const kl = klangEinst();
    /* Ordner: allgemein + je Art (6.9.40) */
    const ordnerZeile = (art, titel, symbol) => {
      const stand = el("small", { class: "eh-klang-stand" });
      const zeigeStand = () => {
        if (!ordnerVon(art)) { stand.textContent = "kein Ordner"; return Promise.resolve(); }
        stand.textContent = "wird gesucht …";
        return eigeneLaden(true, art).then((l) => { const f = eigeneFehlerJe.get(art); stand.textContent = f ? "⚠️ " + f : `${l.length} Klänge`; });
      };
      if (ordnerVon(art)) zeigeStand();
      const feld = quellenFelder(art ? kl.ordner_arten[art] || "" : kl.ordner, (v, _, i) => {      /* 8.0.13: mehrere Quellen */
        if (art) kl.ordner_arten = { ...kl.ordner_arten, [art]: v }; else kl.ordner = v;
        speichere("klaenge", () => sende("/api/eltern/einstellungen", { einstellungen: { klaenge: kl } }).then(zeigeStand), { feld: i });
      });
      return el("div", { class: "eh-feld eh-klang-ordner", "data-art": art || "allgemein" }, el("span", {}, `${symbol} ${titel} `, stand), feld);
    };
    /* 8.0.60: klarere Namen - ein Ordner für alles, dazu auf Wunsch eigene Ordner je Zweck */
    const ordnerKarte = karte("🎵 Ordner für eigene Klänge",
      hilfe("So geht's: einen Ordner mit Klängen (mp3, ogg, wav …) im FileBrowser freigeben (unbefristet, ohne Passwort) und den Link hier eintragen. " +
            "Die Klänge erscheinen dann in den Klang-Auswahlen oben (je Ereignis). Der Ordner „für alles“ steht überall zur Wahl; " +
            "Ordner je Zweck erscheinen nur dort, wo sie passen (z. B. Wecktöne nur beim Wecker). Höchstens 10 Minuten, 50 MB je Klang."),
      ordnerZeile("", "Ordner für alles", "📁"),
      el("details", { class: "eh-mehr" }, el("summary", { text: "Eigene Ordner je Zweck (optional)" }),
        ...(d.klang_arten || []).map((a) => ordnerZeile(a.id, `nur für ${a.name}`, a.symbol))));
    return ordnerKarte;
  }

  /* 6.9.40: Klang je Ereignis, Pakete, Lautstärke der Bedienung */
  function karteKlangEreignisse() {
    const kl = klangEinst();
    const speichernKl = (opt) => speichere("klaenge", () => sende("/api/eltern/einstellungen", { einstellungen: { klaenge: kl } }), opt);
    const tabelle = el("div", { class: "eh-liste" });
    const zeichneTabelle = () => {
      let gruppe = "";
      tabelle.replaceChildren(...(d.klang_ereignisse || []).flatMap((e) => {
        const kopf_ = e.gruppe !== gruppe ? [el("h4", { text: (gruppe = e.gruppe) })] : [];
        const leer = e.id === "meldung" ? "🔔 Gong (Standard)" : "Eingebaut";
        return [...kopf_, el("div", { class: "eh-eintrag spalte eh-ereignis", "data-ereignis": e.id }, el("span", { text: e.name }),
          klangWahl(kl.ereignisse[e.id] || "", (v) => { kl.ereignisse = { ...kl.ereignisse, [e.id]: v || "" }; speichernKl({ sofort: true }); },
                    { leer, leerId: e.id === "meldung" ? "gong" : "", art: e.art }))];
      }));
    };
    zeichneTabelle();
    const paketKnoepfe = el("div", { class: "eh-chips eh-pakete" }, ...Object.entries(d.klang_pakete || {}).map(([id, p]) => {
      const k = el("button", { type: "button", class: "eh-knopf leise", text: p.name, "data-paket": id });
      k.addEventListener("click", () => {
        kl.ereignisse = { ...p.ereignisse }; kl.bedienung_laut = p.bedienung_laut;
        laut.value = String(p.bedienung_laut); lautText.textContent = `${p.bedienung_laut} %`;
        zeichneTabelle(); speichernKl({ sofort: true });
      });
      return k;
    }));
    const laut = el("input", { type: "range", min: 0, max: 100, step: 10, value: String(kl.bedienung_laut ?? 100), class: "eh-regler" });
    const lautText = el("small", { text: `${kl.bedienung_laut ?? 100} %` });
    laut.addEventListener("input", () => { kl.bedienung_laut = +laut.value; lautText.textContent = `${laut.value} %`; speichernKl(); });
    return karte("🎛️ Klang je Ereignis",
      hilfe("Welcher Ton wann spielt. „Eingebaut“ ist der Ton des Fernsehers, „Ohne Ton“ macht still. Töne in den Spielen selbst bleiben fest."),
      el("div", { class: "eh-feld" }, el("span", { text: "Paket (setzt alles auf einmal)" }), paketKnoepfe),
      zeile("Lautstärke der Bedienung", laut, lautText),
      tabelle);
  }

  /* 6.9.40: Hintergrundmusik auf der Startseite und in Franzis Zimmer (ab Werk aus) */
  /* 8.0.312: eigene Tastenbelegung der Fernbedienung (das Kind stellt sie unter Gestalten ein) - ansehen und zurücksetzen */
  function karteFernbedienung() {
    const box = el("div", { class: "eh-liste" }, hilfe("Wird geladen …"));
    const laden = () => hole("/api/eltern/fernbedienung").then((d) => {
      const eigen = (d.funktionen || []).filter((f) => f.eigen);
      box.replaceChildren(...(eigen.length
        ? kurzliste(eigen.map((f) => el("div", { class: "eh-eintrag", text: `${f.name}: ${f.taste_name}` })), 20)
        : [hilfe("Alle Tasten sind wie ab Werk.")]));
    }).catch((f) => box.replaceChildren(hilfe(fehlerText(f))));
    laden();
    return karte("Fernbedienung",
      hilfe("Unter Gestalten → „Meine Fernbedienung“ kann euer Kind jeder Funktion eine eigene Taste geben (wie bei einem Emulator). " +
            "Pfeile, OK und EXIT bleiben immer gleich, der geheime Weg in den Elternbereich steht dort nicht."),
      box,
      knopf("Alles wie ab Werk", () => sende("/api/eltern/fernbedienung/zuruecksetzen", {}).then(laden), "leise", "Tastenbelegung zurückgesetzt"));
  }

  function karteMusik() {
    const kl = klangEinst();
    const speichernKl = (opt) => speichere("klaenge", () => sende("/api/eltern/einstellungen", { einstellungen: { klaenge: kl } }), opt);
    const ort = (id, titel) => {
      const m = kl.musik[id] = Object.assign({ an: false, klang: "", laut: 30 }, kl.musik[id] || {});
      const an = schalter(m.an, (v, c) => { if (v && !m.klang) { c.checked = false; zeige("Erst ein Stück wählen, dann einschalten.", true); return; } m.an = v; speichernKl({ sofort: true }); });
      const laut = el("input", { type: "range", min: 5, max: 100, step: 5, value: String(m.laut), class: "eh-regler" });
      laut.addEventListener("input", () => { m.laut = +laut.value; speichernKl(); });
      return el("div", { class: "eh-eintrag spalte", "data-musik": id }, zeile(titel, an),
        klangWahl(m.klang, (v) => { m.klang = v || ""; if (!m.klang) { m.an = false; an.checked = false; } speichernKl({ sofort: true }); },
                  { leer: "– kein Stück –", leerId: "", art: "musik", nurEigene: true }),
        zeile("Lautstärke", laut));
    };
    return karte("🎶 Hintergrundmusik",
      hilfe("Leise Musik in Schleife – nur, wenn gerade nichts anderes läuft. Stücke kommen aus dem Ordner „Hintergrundmusik“ (oder dem allgemeinen)."),
      zeile("Franzis Player läuft weiter", schalter(kl.weiter !== false, (v) => { kl.weiter = v; speichernKl({ sofort: true }); })),
      hilfe("Musik aus der Kachel „Musik“ spielt auf der Startseite, beim Malen und in ruhigen Spielen weiter. Bei Videos, Bass, Mikrofon und nachts macht sie Pause."),
      ort("start", "Startseite"), hilfe("In Franzis Zimmer gibt es dafür die Musikbox aus dem Diamanten-Shop – Franzi tanzt mit."));
  }

  /* ================================================================ 5.1: Auszeit */
  function auszeitSchalter(text) {
    const k = el("button", { type: "button", class: "eh-knopf schnell" + (auszeitAuf ? " an" : ""), text });
    k.addEventListener("click", () => { auszeitAuf = !auszeitAuf; zeichne(); });
    return k;
  }
  function karteAuszeit() {
    if (d.gesperrt && !d.gesperrt.auszeit) return null;             /* fest gesperrt: erst freigeben */
    const laeuft = Boolean(d.gesperrt?.auszeit);
    const feld = el("input", { type: "number", min: 1, max: 240, value: 20, inputmode: "numeric", class: "eh-zahl", "aria-label": "Minuten" });
    const starte = (min) => sende("/api/eltern/auszeit", { minuten: min }).then((a) => { laden(); return a; });
    return el("div", { class: "eh-auszeit" },
      el("h4", { text: laeuft ? `⏳ Auszeit verlängern (noch ${Math.ceil((d.gesperrt.rest_s || 0) / 60)} min)` : "⏳ Auszeit" }),
      hilfe(laeuft ? "Die Minuten kommen zur laufenden Auszeit dazu."
                   : "Alles wird gesperrt, am Fernseher läuft nur ein Countdown. Danach ist er von selbst wieder frei."),
      el("div", { class: "eh-chips" }, ...(laeuft ? [5, 10, 15] : [5, 10, 15, 30, 60]).map((m) =>
        knopf(`${laeuft ? "+" : ""}${m} min`, () => starte(m), "chip", laeuft ? "Verlängert ✔" : "Auszeit läuft ✔"))),
      el("div", { class: "eh-reihe eh-suche" }, feld,
        knopf(laeuft ? "Verlängern" : "Auszeit starten", () => {
          const m = parseInt(feld.value, 10);
          if (!(m >= 1 && m <= 240)) return Promise.reject(new Error("Bitte 1 bis 240 Minuten."));
          return starte(m);
        }, laeuft ? "" : "gefahr", laeuft ? "Verlängert ✔" : "Auszeit läuft ✔")));
  }

  /* ================================================================ 8.0.144 (F1): Inhalte & Gestaltung in eltern-inhalte.js */
  const inhalte = inhalteKarten({ anmelden, erweitert, geheZu, klangWahl, laden, ordnerListe, ordnerFeld, zeichne });
  const { karteErweitert, karteBildplaetze, karteHuepfenTexturen, karteAusmalbilder, karteHuepfenLevel, karteHuepfenKacheln, karteLiedBastler,
          karteHuepfenFiguren, karteHuepfenGegner, karteHuepfenSets, karteHintergruende, karteTesten, karteFranziTest, karteMotivation, karteDesign, karteAufloesung, karteWetter, karteSchule, karteKinderwelten, karteNews } = inhalte;

  /* ================================================================ 8.0.146: Mein Tag in eltern-meintag.js */
  let meinTagKartenTeil = null;
  function fragenHeute(...a) { return meinTagKartenTeil.fragenHeute(...a); }
  function karteAufgaben(...a) { return meinTagKartenTeil.karteAufgaben(...a); }
  function karteBrowser(...a) { return meinTagKartenTeil.karteBrowser(...a); }
  function karteErstDann(...a) { return meinTagKartenTeil.karteErstDann(...a); }
  function karteFragen(...a) { return meinTagKartenTeil.karteFragen(...a); }
  function karteFranzi(...a) { return meinTagKartenTeil.karteFranzi(...a); }
  function karteFranziLaerm(...a) { return meinTagKartenTeil.karteFranziLaerm(...a); }
  function karteFranziLaune(...a) { return meinTagKartenTeil.karteFranziLaune(...a); }
  function karteHilfe(...a) { return meinTagKartenTeil.karteHilfe(...a); }
  function karteLesen(...a) { return meinTagKartenTeil.karteLesen(...a); }
  function karteMeinTag(...a) { return meinTagKartenTeil.karteMeinTag(...a); }
  function karteMeinTagZeiten(...a) { return meinTagKartenTeil.karteMeinTagZeiten(...a); }
  function karteRanzen(...a) { return meinTagKartenTeil.karteRanzen(...a); }
  function karteShop(...a) { return meinTagKartenTeil.karteShop(...a); }
  function karteSprueche(...a) { return meinTagKartenTeil.karteSprueche(...a); }
  function karteSterne(...a) { return meinTagKartenTeil.karteSterne(...a); }
  function meintagHeute(...a) { return meinTagKartenTeil.meintagHeute(...a); }

  /* ================================================================ Mehr */
  function seiteMehr() {
    const w = d.einstellungen.whitelist = d.einstellungen.whitelist || {};
    const domains = Object.entries(d.domains || {}).sort((a, b) => (b[1].blockiert - a[1].blockiert) || (b[1].anzahl - a[1].anzahl));
    const erlaubt = new Set(w.zusatz || []);
    const blockiert = domains.filter(([host, x]) => x.blockiert > 0 && !erlaubt.has(host));
    const zusatz = el("textarea", { rows: 3, class: "eh-breit", placeholder: "eine Domain pro Zeile, z. B. beispiel.de" });
    zusatz.value = (w.zusatz || []).join("\n");
    zusatz.addEventListener("input", () => {
      w.zusatz = zusatz.value.split(/\s+/).filter(Boolean); einstellung("whitelist", w, { feld: zusatz }); });
    const exportiere = (format) => async () => {
      const antwort = await fetch("/api/eltern/whitelist?format=" + format, { headers: { "X-FF-Eltern": leseElternToken() } });
      el("a", { href: URL.createObjectURL(await antwort.blob()), download: `fernsehfranzi-${format}.txt` }).click();
    };
    const bilder = el("div", { class: "eh-bilder" });
    const bilderTitel = el("h3", { text: "Bilder" });
    hole("/api/eltern/zeichnungen").then(({ zeichnungen }) => {
      const gesehen = d.zeichnungen_gesehen || 0;
      const neu = zeichnungen.filter((z) => z.zeit > gesehen).length;
      if (neu) {
        bilderTitel.textContent = `Bilder – ${neu} neu ✨`;
        bilderTitel.after(knopf("Als gesehen markieren", () => sende("/api/eltern/zeichnungen-gesehen", { zeit: Date.now() / 1000 }).then(laden), "leise"));
      }
      for (const z of zeichnungen) {
        const bild = el("img", { alt: z.datei, class: z.zeit > gesehen ? "neu" : "" });
        fetch(z.url, { headers: { "X-FF-Eltern": leseElternToken() } }).then((a) => a.blob()).then((b) => { bild.src = URL.createObjectURL(b); });
        bilder.append(el("figure", {}, bild, knopf("Löschen", () => sende("/api/eltern/zeichnung-loeschen", { datei: z.datei }).then(laden), "leise gefahr", "Gelöscht ✔")));
      }
      if (!zeichnungen.length) bilder.append(hilfe("Noch keine Bilder gemalt."));
    }).catch((e) => bilder.append(hilfe("⚠️ Bilder konnten nicht geladen werden: " + fehlerText(e))));   /* 8.0.144 (F4) */
    return {
      fotoalbum: karteSpeicherFotoalbum(),
      handyspiele: karteHandyspiele(),
      telegram: seiteTelegram(d, { laden, geheZu, klangWahl, mediumZeigen }),
      gutscheine: karteGutscheine(),
      stickerEigen: karteStickerEigen(),
      internet: karte(`Internetseiten${blockiert.length ? ` – ${blockiert.length} blockiert` : ""}`,
        hilfe("Was der Fernseher-Browser geladen hat. Fehlen auf einer Seite Bilder oder Videos, steht hier oft ein blockierter Eintrag."),
        blockiert.length > 1 ? knopf(`Alle ${blockiert.length} blockierten erlauben`, () =>
          sende("/api/eltern/domains-erlauben", { hosts: blockiert.map(([h]) => h) }).then(laden), "haupt") : null,
        ...(domains.length ? kurzliste(domains.slice(0, 200).map(([host, x]) => el("div", { class: "eh-eintrag" },
          el("div", { class: "eh-app-name" }, el("b", { text: host }),
            el("small", { text: `${x.anzahl}× geladen${x.blockiert ? `, ${x.blockiert}× blockiert` : ""} · ${x.apps.join(", ")}` })),
          erlaubt.has(host) || !x.blockiert ? el("small", { text: erlaubt.has(host) ? "erlaubt" : "" }) :
            knopf("Erlauben", () => sende("/api/eltern/domains-erlauben", { hosts: [host] }).then(laden), "chip"))), 8)
          : [hilfe("Noch nichts aufgezeichnet.")])),
      zusatz: karte("Zusätzlich erlaubte Seiten", zusatz,
        el("div", { class: "eh-reihe" }, knopf("Export Pi-hole", exportiere("pihole"), "leise", ""), knopf("Export Fritzbox", exportiere("fritzbox"), "leise", ""))),
      bilder: karte("", bilderTitel, bilder),
      sticker: karteStickerAlbum(),
      anleitungen: karte("Anleitungen zum Lesen und Drucken",
        el("div", { class: "eh-reihe" },                                                               /* 9.0.8 */
          el("a", { class: "eh-knopf haupt", href: "https://link.amazon/B0b8f0np1", target: "_blank", rel: "noopener noreferrer", text: "📕 Die Anleitung als Buch bei Amazon (Werbelink)" })),
        el("div", { class: "eh-reihe" },
          el("a", { class: "eh-knopf leise", href: "/handbuch.pdf", target: "_blank", text: "📖 Handbuch (PDF, alles)" }),
          el("a", { class: "eh-knopf leise", href: "/kurzanleitung.pdf", target: "_blank", text: "🗒️ Kurzanleitung zum Ausdrucken" })),
        el("div", { class: "eh-reihe" },
          el("a", { class: "eh-knopf leise", href: "/anleitung.pdf", target: "_blank", text: "📖 Anleitung" }),
          el("a", { class: "eh-knopf leise", href: "/kinder-anleitung.pdf", target: "_blank", text: "🧒 Kinder-Anleitung" })),
        el("div", { class: "eh-reihe" },                                                               /* 9.0.6 */
          el("a", { class: "eh-knopf leise", href: "https://fernsehfranzi.familienfabrik.at/", target: "_blank", rel: "noopener noreferrer", text: "▶️ Demo zum Zeigen (Internet)" })),
        el("div", { class: "eh-reihe" },                                                               /* 8.0.23 */
          el("a", { class: "eh-knopf leise", href: "/level-anleitung.html", target: "_blank", text: "🦘 Eigene Level für „Franzi hüpft“ (mit Quellen der Grafiken)" })),
        el("div", { class: "eh-reihe" },                                                               /* 8.0.57; v9 P15: eigene Seiten */
          el("a", { class: "eh-knopf leise", href: "#mehr/daten", text: "🔒 Eure Daten" }),
          el("a", { class: "eh-knopf leise", href: "#mehr/ueber", text: "⚖️ Über und Lizenzen" }))),
      geraet: karte("Gerät",
        zeile("Name und Schutzstufe eures Kindes", knopf("Ändern ›", () => { geheZu("familie", "profile"); return Promise.resolve(); }, "leise", "")),   /* v9: nur noch an einem Ort */
        el("div", { class: "eh-reihe" },
          knopf("Neustart", () => confirm("Fernseher-Pi neu starten?") ? sende("/api/eltern/geraet", { aktion: "neustart" }) : null, "gefahr leise"),
          knopf("Ausschalten", () => confirm("Fernseher-Pi ausschalten?") ? sende("/api/eltern/geraet", { aktion: "aus" }) : null, "gefahr leise"),
          knopf("Abmelden", () => sende("/api/eltern/abmelden").then(() => { setzeElternToken(""); anmelden(); }), "leise", "")),
        zeile("PIN wieder abfragen nach", auswahl([[15, "15 Minuten"], [30, "30 Minuten"], [60, "1 Stunde"], [120, "2 Stunden"], [240, "4 Stunden"]],
          d.einstellungen.eltern_ansicht?.sitzung_min ?? 60, (v) => {                                         /* 8.0.190 */
            d.einstellungen.eltern_ansicht = { ...(d.einstellungen.eltern_ansicht || {}), sitzung_min: +v };
            einstellung("eltern_ansicht", d.einstellungen.eltern_ansicht, { sofort: true });
          })),
        hilfe("So lange ohne Tippen bleibt ihr im Elternbereich angemeldet. Danach fragt er wieder nach der PIN."),
        hardwareKnopf(),                                                                                /* 8.0.186 */
        hilfe(`Version ${d.version || ""} · Die PIN wird am Fernseher festgelegt und geändert (GELB, dann BLAU – oder ↑ ↓ ↑ ↓ ← → ← →, falls die Farbtasten nicht gehen).`)),
      bluetooth: karteBluetooth(),
      sicherung: karteSicherung(),
    };
  }

  /* 8.0.186: Hardware-Infos nur auf Knopfdruck (eine kurze Abfrage, kein Dauer-Messen) */
  function hardwareKnopf() {
    const box = el("div", { class: "eh-hardware", hidden: true });
    const gb = (b) => (b == null ? "–" : b >= 1e9 ? `${(b / 1e9).toFixed(1).replace(".", ",")} GB` : `${Math.round(b / 1e6)} MB`);
    const balken = (anteil, warn) => el("span", { class: "eh-hw-balken" + (warn ? " warn" : "") },
      el("i", { style: `width:${Math.max(2, Math.min(100, Math.round(anteil)))}%` }));
    const dauer = (s) => { if (s == null) return "–"; const t = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
      return (t ? `${t} Tg. ` : "") + `${h} h ${m} min`; };
    const wert = (name, text, extra = null) => el("div", { class: "eh-hw-zeile" }, ...[el("span", { text: name }), el("b", { text }), extra].filter(Boolean));
    async function laden() {
      box.hidden = false;
      box.replaceChildren(hilfe("Frage kurz ab …"));
      const h = await hole("/api/eltern/hardware");
      const ramBelegt = h.ram_gesamt ? 100 * (1 - h.ram_frei / h.ram_gesamt) : 0;
      box.replaceChildren(...[
        wert("Modell", h.modell || "–"),
        wert("CPU", h.cpu_prozent == null ? "–" : `${h.cpu_prozent} % · ${h.kerne} Kerne${h.takt_mhz ? ` · ${h.takt_mhz} MHz` : ""}`,
          h.cpu_prozent == null ? null : balken(h.cpu_prozent, h.cpu_prozent > 85)),
        wert("Last (1/5/15 min)", h.last.length ? h.last.map((x) => x.toFixed(2).replace(".", ",")).join(" · ") : "–"),
        wert("Temperatur", h.temperatur == null ? "–" : `${String(h.temperatur).replace(".", ",")} °C`,
          h.temperatur == null ? null : balken(h.temperatur, h.temperatur >= 75)),
        wert("Arbeitsspeicher", h.ram_gesamt ? `${gb(h.ram_frei)} frei von ${gb(h.ram_gesamt)}` : "–", h.ram_gesamt ? balken(ramBelegt, ramBelegt > 85) : null),
        h.swap_gesamt ? wert("Auslagerung", `${gb(h.swap_gesamt - h.swap_frei)} von ${gb(h.swap_gesamt)} belegt`) : null,
        ...h.platz.map((p) => wert(`Speicher ${p.name}`, `${gb(p.frei)} frei von ${gb(p.gesamt)}`, balken(100 * (1 - p.frei / p.gesamt), p.frei / p.gesamt < 0.1))),
        wert("Läuft seit", dauer(h.laufzeit_s)),
        h.strom ? wert("Strom", h.strom) : null,
        h.prozesse.length ? el("p", { class: "eh-hilfe", text: "Größte Programme: " + h.prozesse.map((p) => `${p.name} ${gb(p.bytes)}`).join(" · ") }) : null,
        el("div", { class: "eh-reihe" }, knopf("Neu abfragen", laden, "leise", ""), knopf("Schließen", () => { box.hidden = true; }, "leise", ""))].filter(Boolean));
    }
    return el("div", {}, el("div", { class: "eh-reihe" }, knopf("📊 Hardware-Infos", laden, "leise", "")), box);
  }

  meinTagKartenTeil = meinTagKarten({ klangWahl, laden, liedWahl, zeichne });
  statistikSeiteTeil = statistikSeite({ apps, bereiche, familie });
  appsSeiteTeil = appsSeite({ apps, geheZu, laden, menueFuerApp, offenerBereich, zeichne });
  zeitTeil = zeitSeite({ laden, familie, karteErstDann, karteFerien: () => seiteRegeln().ferien, zeichne });   /* 8.1 */
  anmelden();
}
