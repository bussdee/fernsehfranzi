/* FernsehFranzi 3.0 - Startseite.
 *
 * Kacheln kommen vom Server (/api/apps: App-Katalog + Spielzimmer, mit Sperrgrund aus dem
 * Zeitkonto). Eingabe: Tastatur-Ereignisse - Fernbedienung und Controller übersetzt
 * eingabe.py in Tasten, die Startseite liest keine Gamepads selbst (ein Besitzer pro Aufgabe).
 */
import { anrede, sachlichSetzen } from "./jugend.js";
import { hole, sende, sendeSicher, protokoll, el, pause, bild, mitBild, franzi, setzeFranzi, setzeFranziLaune, kleidungZuSachen, bereichVon, profilErwarten, profilMerken, profilGeht, tastenHilfe } from "./gemeinsam.js";
import { oeffneElternbereich } from "./eltern.js";
import { nachtBild } from "./nachtzimmer.js";
import { starte as weckklang, melodie as weckmelodie } from "./weckklang.js";
import { ton, setzeKlaenge, pauseTaste, pauseEingabe, spielPausiert } from "./spiele/kern.js";
import { designZeigen, lichtStellen } from "./spiele/gestalten.js";
import { nachtwacheStarten } from "./nachtwache.js";
import { ersetzt, ueberSperre, verdecktMeldungen } from "./vorrang.js";              /* 8.0.144: Vorrang der Ebenen als Tabelle */
import { zuhoeren, janein, sprachBlase, sprachBereit, sage, stimmeAn, verstumme } from "./sprache.js";           /* 8.0.286: Sprachsteuerung */
import { heuteStand, heuteVeraltet } from "./heute-stand.js";
import { studioStart } from "./studio.js";                                             /* 8.0.290: Ansicht für Große */
import { oeffneAbzeichen, oeffneRekorde, RETRO_FARBE } from "./retro.js";                               /* 8.1: Retro-Bereich */
import { startseite, tagHolen, FARBEN } from "./startseite.js";                       /* v9: Aufbau, Kacheln und Fokus */
import { waehlbar, zeichen, knopf } from "./bausteine.js";
import { silvesterStarten } from "./silvester.js";                                     /* 9.3.2: Countdown am 31.12. */
import { diamantenZeigen } from "./diamanten.js";                                      /* 9.0.6: Marke, Feier, Karte */

/* 8.0.73: Spiele und Player werden erst beim Öffnen geladen (vorher alle ~40 Module bei jedem Chromium-Start, auch
   nach jedem Retro-Spiel). Symbol und Ladeweg stehen hier, damit die Kacheln ohne Laden gezeichnet werden; ein Test
   vergleicht die Symbole mit den Modulen. Lieblinge und „Weiter, wo du warst“ werden im Leerlauf vorgeladen. */
const SPIEL_INFO = { "spiel-memory": ["🧠", "memory"], "spiel-vier": ["🟡", "vier"], "spiel-puzzle": ["🧩", "puzzle"], "spiel-garten": ["🌻", "garten"], "spiel-keks": ["🍪", "keks"], "spiel-malen": ["🎨", "malen"], "spiel-lernen": ["🎓", "lernen"], "spiel-wecker": ["⏰", "wecker"], "spiel-nachrichten": ["📨", "nachrichten"], "spiel-kalender": ["📅", "kalender"],
  "spiel-gestalten": ["🌈", "gestalten"], "spiel-handys": ["📱", "handys"], "spiel-fotoalbum": ["🖼️", "fotoalbum"],
  "spiel-karaoke": ["🎤", "karaoke"], "spiel-wetter": ["🌤️", "wetter"], "spiel-schule": ["🏫", "schule"],
  "spiel-kinderwelten": ["📖", "kinderwelten"], "spiel-detektiv": ["🔎", "detektiv"], "spiel-radar": ["🗺️", "radar"], "spiel-news": ["📰", "news"], "spiel-meintag": ["📋", "meintag"], "spiel-labyrinth": ["🏰", "labyrinth"],
  "spiel-huepfen": ["🦘", "huepfen"], "spiel-hilfe": ["🆘", "hilfe"], "spiel-franzi": ["🐾", "franzi"],
  "spiel-konto": ["📊", "konto"], "spiel-browser": ["🌐", "browser"], "spiel-aufgaben": ["⭐", "aufgaben"], "spiel-shop": ["🛍️", "shop"],
  "spiel-lieder": ["🎹", "liedbastler"], "spiel-bassabenteuer": ["🎸", "bass-abenteuer"],
  "spiel-zauberstift": ["🪄", "zauberstift"], "spiel-insel": ["⛵", "insel"], "spiel-tierrettung": ["🦊", "tierrettung"], "spiel-atelier": ["🧵", "atelier"], "spiel-schatzkiste": ["🎁", "schatzkiste"], "spiel-fit": ["👟", "fit"],   /* 9.2 */
  "spiel-musikstudio": ["🎵", "musikstudio"],                                                                                                 /* 8.1 */                                                             /* 8.0.129 */
};
/* 9.0.8: dieselbe Seite im Elternbereich zum Ansehen: nichts ist gesperrt, kein Schoner, kein Profilwechsel, kein Mikrofon */
const ANSICHT = document.documentElement.dataset.ansicht === "1";
const geladen = new Map();          // Pfad -> Promise des Moduls
function lade(pfad) {
  if (!geladen.has(pfad)) geladen.set(pfad, import(pfad).catch((fehler) => { geladen.delete(pfad); throw fehler; }));
  return geladen.get(pfad);
}
const spielModul = (id) => lade(`./spiele/${SPIEL_INFO[id][1]}.js`).then((m) => m.default);
const symbolVon = (id) => SPIEL_INFO[id]?.[0];

/* im Leerlauf nacheinander vorladen (ein Modul je Leerlauf), erst 10 s nach dem Start und nie, während etwas offen ist */
let vorladenListe = [], vorladenLaeuft = false;
function vorladenMerken(ids) { vorladenListe = ids.filter((id) => SPIEL_INFO[id]); }
function vorladen() {
  if (vorladenLaeuft) return;
  vorladenLaeuft = true;
  const naechstes = () => {
    const id = vorladenListe.find((i) => !geladen.has(`./spiele/${SPIEL_INFO[i][1]}.js`));
    if (!id) { vorladenLaeuft = false; return; }
    const warte = window.requestIdleCallback || ((f) => setTimeout(f, 200));
    warte(() => {
      if (zustand.overlay) { setTimeout(naechstes, 5000); return; }
      spielModul(id).catch(() => {}).finally(naechstes);
    });
  };
  naechstes();
}

const TON_NAMEN = { hdmi: "Fernseher (HDMI)", klinke: "Klinke (Kopfhörer / Anlage)", kopfhoerer: "🎧 Bluetooth-Kopfhörer" };

const zustand = {
  reihen: [[], [], []],      // [Apps, Spielzimmer, Zuletzt gespielt] - je eine Liste von {daten, knoten}
  letzteTaste: Date.now(), schoner: null, meldungen: null, nachtSchwarz: null, still: false,
  zeile: 0, spalte: 0, zone: "reihen", fokus: null,     // Fokuszone: reihen, kopf oder spalte (startseite.js)
  profil: null, oberflaeche: "konsole",                 // v9: aus /api/status (P1), ohne Profile die gewählte Ansicht
  spaeter: new Set(),                                   // Meldungen, die „Später“ haben: nicht noch einmal zeigen, nur zählen
                             // overlay (unten): offenes Spiel oder Elternbereich: {taste(key) -> bool, schliesse()}
  meldungNr: null, tonNr: null, retropie: false, retropieMarke: null,
  gesperrt: null, letzteEingabeGemeldet: 0,
  lebendig: null,           // v10: schwebender Hintergrund in der Stufe „Hoch“ (lebendig.js)
  player: null,              // v10: Franzis Player, sobald einmal Musik lief (hintergrundmusik.js)
};
/* v10: Jede offene Seite läuft über zustand.overlay - der Player erfährt so, wann er Pause machen muss */
{ let offen = null; Object.defineProperty(zustand, "overlay", { get: () => offen, set(v) { offen = v; zustand.player?.ort(v?.id); } }); }

/* ------------------------------------------------------------ Hinweis */
let hinweisTimer = 0;
export function hinweis(text, ms = 3500) {
  const box = document.getElementById("hinweis");
  /* 8.1: höchstens eine Blase - Franzis Kopf-Blase und die Sprech-Blase machen Platz */
  document.querySelector("#franzi-kopf .kopf-blase")?.remove();
  document.getElementById("sprach-blase")?.classList.remove("zeigen");
  box.textContent = anrede(text);
  box.classList.add("zeigen");
  clearTimeout(hinweisTimer);
  hinweisTimer = setTimeout(() => box.classList.remove("zeigen"), ms);
}

/* 9.3.2: Startbildschirm nach dem Hochfahren sanft ausblenden */
function startbildWeg() {
  const box = document.getElementById("startbild");
  if (document.documentElement.dataset.startbild !== "1") { box?.remove(); return; }
  box.classList.add("weg");
  setTimeout(() => { box.remove(); delete document.documentElement.dataset.startbild; }, 700);
}

/* ------------------------------------------------------------ Uhr und Gruß */
/* 8.0.74: Text nur schreiben, wenn er sich ändert - jede Änderung zwingt Chromium zum Neuzeichnen (am Pi 3 teuer) */
function setzeText(id, text) {
  text = anrede(text);
  const knoten = typeof id === "string" ? document.getElementById(id) : id;
  if (knoten && knoten.textContent !== text) knoten.textContent = text;
}

/* v9: dasselbe für „versteckt“ - der Status läuft alle 2 s durch, meist unverändert */
function zeigeWenn(id, ja) {
  const knoten = typeof id === "string" ? document.getElementById(id) : id;
  if (knoten && knoten.hidden === ja) knoten.hidden = !ja;
}

function uhrStellen() {
  const jetzt = new Date();
  setzeText("uhr", jetzt.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }));
  setzeText("datum", jetzt.toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" }));
}

const NAME_LANG = 16;                                     /* längere Namen passen nicht neben Zeit, Eingang und Profil; das Profil nennt sie */
function gruessen(name) {
  const h = new Date().getHours();
  const gruss = h < 11 ? "Guten Morgen" : h < 17 ? "Hallo" : "Guten Abend";
  zustand.name = name || "";
  setzeText("gruss", name && name.length <= NAME_LANG ? `${gruss}, ${name}!` : `${gruss}!`);
}

/* ------------------------------------------------------------ Kacheln */
/* 6.0: „Zuhause + Ordner“, v9: Aufbau, Kacheln und Fokus stehen in startseite.js */
const seite = startseite({ zustand, symbolVon, oeffne, hinweis, franziZusatz: () => franziZusatz(), franziGesicht: () => franziGesicht(), franziZuSehen: () => franziZuSehen(), vorladenMerken });
const { baueSeite, markiere, bewege, zuhause } = seite;

let kachelStand = "";
async function ladeKacheln() {
  let apps;
  try {
    apps = (await hole("/api/apps")).apps;
    if (ANSICHT) apps = apps.map((a) => ({ ...a, frei: true, grund: "" }));
  } catch (_) {
    if (!zustand.alle) setzeText(document.querySelector("#reihen .b-warten"), "Die Startseite wartet auf den Server …");
    return false;
  }
  /* 8.1: Retro-Bereich (Weiter spielen, Lieblinge, Zuletzt, Konsolen, Rekorde) - eine Anfrage; ohne RetroPie bleibt er aus */
  try { zustand.retro = await hole("/api/retro/bereich"); } catch (fehler) { protokoll("/api/retro/bereich")(fehler); zustand.retro = zustand.retro || { da: false }; }
  let gestaltung = { lieblinge: [], thema: "huegel", zuletzt: [] };
  try { gestaltung = await hole("/api/startseite"); } catch (_) { /* Vorgabe */ }
  if (zustand.profil === null) await profilHolen();
  const oberflaeche = zustand.profil?.oberflaeche || gestaltung.design?.ansicht || "konsole";
  if (oberflaeche === "klar" || oberflaeche === "franzis-welt") zustand.tag = await tagHolen();
  const planDa = apps.some((a) => a.id === "spiel-aufgaben");                            /* v10: Marke oben, in Klar auch die Reihe */
  if (oberflaeche === "klar") zustand.tag.plan = planDa ? (await heuteStand())?.naechstes || [] : []; else if (planDa) heuteStand();
  if (oberflaeche !== zustand.oberflaeche) { zustand.oberflaeche = oberflaeche; if (!zustand.ordner || zustand.ordner === "welt") zustand.ordner = seite.grundseite(); }
  /* v9: Das stille Nachladen jede Minute baut die Seite nur neu, wenn der Server wirklich etwas anderes meldet */
  const stand = JSON.stringify([apps, zustand.retro, gestaltung, oberflaeche, zustand.tag || null]);
  if (stand === kachelStand && zustand.gezeigteSeite === seite.seitenName()) return true;
  kachelStand = stand;
  designZeigen(gestaltung.design?.jetzt || gestaltung.thema, gestaltung.design?.hell,   /* 6.0: Farbe (abends dunkel) */
               oberflaeche, gestaltung.design?.eigen);                                       /* 8.0.290: Ansicht; v9: aus dem Profil */
  lichtStellen(gestaltung.design?.eigen, gestaltung.design?.abend_ab);                 /* v9: „Klar“ hell oder dunkel */
  document.documentElement.dataset.animation = gestaltung.design?.animation || "sparsam";   /* 6.8.12: aus/sparsam/hoch */
  lebendigStellen();
  setzeKlaenge(gestaltung.klang); zustand.musikWeiter = gestaltung.klang?.weiter !== false; zustand.player?.erlauben(zustand.musikWeiter);                                   /* 6.9.40: Klang je Ereignis */
  zustand.bildschirm = gestaltung.bildschirm || { schoner_min: 5 };    /* 6.9.47: Franzi-Schoner nach X Minuten */
  /* 6.9.42: eigenes Hintergrundbild der Eltern für diese Farbe (sonst das gezeichnete Motiv aus start.css) */
  /* leicht abgedunkelt, damit Schrift und Kacheln auf jedem Foto lesbar bleiben (helle Farben etwas weniger) */
  if (gestaltung.design?.bild) document.body.style.setProperty("--motiv",
    `linear-gradient(rgba(0,0,0,${gestaltung.design.hell ? ".18" : ".38"}), rgba(0,0,0,${gestaltung.design.hell ? ".18" : ".38"})), url("${gestaltung.design.bild}")`);
  else document.body.style.removeProperty("--motiv");
  zustand.musik = gestaltung.klang?.musik || {};
  zustand.alle = apps;
  zustand.gestaltung = gestaltung;
  baueSeite(seite.fokusId());
  return true;
}
/* v9: Wer schaut? Steht im Status (P1). Ohne Profile bleibt alles wie bisher. */
async function profilHolen() {
  try { const s = await hole("/api/status"); zustand.name = s.name || ""; profilUebernehmen(s.profil); } catch (_) { /* der Status bringt es später */ }
}
function profilUebernehmen(p) {
  const neu = p || false, alt = zustand.profil;
  profilMerken(neu?.id);                                                        /* gilt nur beim ersten Mal */
  /* Anderes Profil dran oder Rückfall nach Leerlauf: frisch laden, damit nichts von der vorigen Person bleibt */
  if (!ANSICHT && alt && neu && (alt.id !== neu.id || (neu.auswahl_noetig && !alt.auswahl_noetig))) return neuLaden();
  zustand.profil = neu;
  sachlichSetzen(neu?.sachlich);
  const knoten = document.getElementById("profil");
  zeigeWenn(knoten, Boolean(neu?.mehrere));
  if (neu) { setzeText(knoten.querySelector("span"), neu.name || "Profil"); knoten.dataset.info = "OK wechselt das Profil"; }
  document.documentElement.dataset.franziArt = neu?.franzi || "begleiterin";
  if (alt && (alt.oberflaeche !== neu?.oberflaeche || alt.franzi !== neu?.franzi || alt.sachlich !== neu?.sachlich)) { kachelStand = ""; if (!zustand.overlay) ladeKacheln(); }
}
/* Laufendes beenden, letzte Stände noch unter der alten ID senden, dann neu laden */
let laedtNeu = false;
function neuLaden() {
  if (laedtNeu) return;
  laedtNeu = true;
  profilGeht();
  try { zustand.overlay?.schliesse?.(); } catch (_) { /* weiter */ }
  setTimeout(() => { history.replaceState(null, "", location.pathname); location.reload(); }, 150);
}
window.addEventListener("ff-anderes-profil", neuLaden);
/* Nach Start und Rückfall hat noch niemand gewählt: bis dahin startet nichts, und die Auswahl lässt sich nicht wegdrücken */
const auswahlNoetig = () => !ANSICHT && Boolean(zustand.profil?.auswahl_noetig && zustand.profil.mehrere);
function oeffneWerSchaut() {
  if (ANSICHT) return hinweis("Das Profil wechselt ihr am Fernseher.");
  if (zustand.overlay) { if (zustand.overlay.id === "wer-schaut") return; schliesseOverlay(); }
  const box = el("section");
  document.getElementById("overlay-wurzel").replaceChildren(box);
  const platz = zustand.overlay = { id: "wer-schaut", taste: () => true };
  lade("./wer-schaut.js").then(({ werSchaut }) => { if (zustand.overlay === platz) zustand.overlay = { ...werSchaut(box, { schliessen: schliesseOverlay, hinweis, muss: auswahlNoetig() }), id: "wer-schaut" }; })
    .catch((f) => { console.error("wer-schaut", f); if (zustand.overlay === platz) schliesseOverlay(); hinweis("Das hat gerade nicht geklappt."); });
}
/* v9 P18: Benachrichtigungs-Center - über allen eigenen Seiten; ein laufendes Spiel macht so lange Pause */
function centerZu() { const c = zustand.center; zustand.center = null; c?.schliesse(); }
function centerSchalten() {
  if (zustand.center) { ton("bewegen"); return centerZu(); }
  if (zustand.gesperrt || zustand.still || ueberSperre(zustand.overlay?.id) || verdecktMeldungen(zustand.overlay?.id) || ["wer-schaut", "pause", "nacht"].includes(zustand.overlay?.id)) return;
  if (zustand.overlay && !spielPausiert()) pauseTaste();
  ton("ok");
  const platz = zustand.center = { taste(t) { if (t === "Escape" || t === "Backspace") centerZu(); }, schliesse() {} };
  const app = (id) => (zustand.alle || []).find((a) => a.id === id);
  lade("./mitteilungen.js").then((m) => {
    if (zustand.center !== platz) return;
    zustand.center = m.mitteilungen({ hinweis, zu: centerZu, timer: zustand.timer || [], darfOeffnen: (id) => Boolean(app(id)) && app(id).frei !== false,
      oeffneZiel: (id) => { centerZu(); if (zustand.overlay?.id === id) return; const a = app(id); if (!a) return; if (zustand.overlay) schliesseOverlay(); oeffne(a); } });
  }).catch((f) => { console.error("mitteilungen", f); if (zustand.center === platz) centerZu(); hinweis("Das hat gerade nicht geklappt."); });
}
/* Kopf: Restzeit, Nachrichten, Benachrichtigungen, Profil - mit ↑ erreichbar */
function kopfBauen() {
  const app = (id) => (zustand.alle || []).find((a) => a.id === id);
  const glocke = document.getElementById("glocke"), profil = document.getElementById("profil");
  waehlbar(document.getElementById("restzeit"), () => { const a = app("spiel-konto"); if (a) oeffne(a); }, { name: "Deine Zeit", info: "OK zeigt dein Konto" });
  const dia = document.getElementById("dia-marke");                            /* 9.0.6 */
  dia.append(el("i", { class: "als-text", text: "💎" }), el("span"));
  waehlbar(dia, () => { const a = app("spiel-konto"); if (a) return a.frei === false ? oeffne(a) : oeffneSpiel(a, "diamanten"); return undefined; }, { name: "Deine Diamanten", info: "OK zeigt dein Sparziel" });
  const heute = document.getElementById("heute-marke");                       /* v10: „Heute für dich“ in jeder Ansicht */
  heute.append(zeichen("heute"), el("span"));
  waehlbar(heute, () => { const a = app("spiel-aufgaben"); if (a) oeffne(a); }, { name: "Heute für dich", info: "OK zeigt, was du heute alles machen kannst" });
  const musik = document.getElementById("musik-marke");                       /* v10: was gerade im Hintergrund läuft */
  musik.append(zeichen("musik"), el("span"));
  waehlbar(musik, () => { const a = app("archiv-musik"); if (a) oeffne(a); }, { name: "Deine Musik", info: "OK öffnet die Musik · PAUSE hält sie an" });
  const post = document.getElementById("post-marke");
  post.append(zeichen("post"), el("span", { text: "Post" }));
  waehlbar(post, () => {
    const a = app("spiel-nachrichten");
    if (a) return oeffne(a);
    zustand.spaeter.clear();                                                  /* ohne Nachrichten-Kachel: die offenen noch einmal zeigen */
    return zustand.meldungenOffen?.length ? zeigeMeldungen(zustand.meldungenOffen) : hinweis("Gerade gibt es nichts Neues.");
  }, { name: "Nachrichten", info: "E-Mail, Telegram, Familie und Umfragen" });
  glocke.append(zeichen("glocke"), el("span"));
  waehlbar(glocke, centerSchalten, { name: "Benachrichtigungen", info: "Zeit, Wecker, System, Erinnerungen und Belohnungen" });
  profil.append(zeichen("profil"), el("span"));
  waehlbar(profil, oeffneWerSchaut, { name: "Profil", info: "OK wechselt das Profil" });
}
function oeffneRetroRekorde(abzeichen = false) {
  if (zustand.overlay) schliesseOverlay();
  const box = el("section", { class: "overlay spiel-seite", style: `--spielfarbe: ${RETRO_FARBE}` });
  document.getElementById("overlay-wurzel").replaceChildren(box);
  zustand.overlay = abzeichen ? { ...oeffneAbzeichen(box), id: "retro-abzeichen" } : { ...oeffneRekorde(box, zustand.retro), id: "retro-rekorde" };
  ton("ok");
}

/* ------------------------------------------------------------ Öffnen */
async function oeffne(app) {
  if (app.ordner) return seite.oeffneOrdner(app.ordner);                                  /* 6.0: Bereich öffnen */
  if (app.stelle) return vonHier("", app.verweis, app.stelle);
  if (app.verweis) { const ziel = (zustand.alle || []).find((a) => a.id === app.verweis); return ziel && oeffne(ziel); }
  if (!app.frei) { hinweis(app.grund); ton("fehler"); return; }
  if (app.eingerichtet === false) { hinweis(`${app.name} ist noch nicht eingerichtet. Bitte Mama oder Papa fragen.`); ton("fehler"); return; }
  if (app.typ === "retro-system") return seite.oeffneRetroSystem(app);                   /* 8.1 */
  if (app.typ === "retro-rekorde") return oeffneRetroRekorde();
  if (app.typ === "retro-abzeichen") return oeffneRetroRekorde(true);                     /* 9.1.2 */
  if (app.typ === "retro-neu") {                                                          /* 9.1.2 */
    hinweis("Ich suche neue Spiele …"); ton("ok");
    try { const a = await sende("/api/retro/neu", {}); await ladeKacheln(); hinweis(a.meldung + (a.bilder ? " Bilder kommen gleich." : "")); } catch (f) { hinweis(f.message); ton("fehler"); }
    return;
  }
  if (app.typ === "retro") {
    try {
      hinweis((await sende("/api/retro/start", { system: app.spiel.system, rom: app.spiel.rom, weiter: Boolean(app.weiter) })).meldung);
      zustand.retropieAngefordert = Date.now();
      zustand.retropieMarke = zustand.letzteMarke;
      ton("ok");
    } catch (e) { hinweis(e.message); ton("fehler"); }
    return;
  }
  if (app.regal) return oeffneSpiel((zustand.alle || []).find((a) => a.id === "spiel-shop") || app, app.regal);     /* 9.2: Kachel „Shop“ in einem Bereich */
  if (app.typ === "konsole" && zustand.retro?.shop) return seite.oeffneOrdner("retro", true);                       /* 9.2: Mit dem Spiele-Shop bleibt das RetroPie-Menü zu */
  if (app.typ === "spiel") return oeffneSpiel(app);
  if (app.id === "archiv-musik") return oeffneMusikSeite(app);                     /* 6.9.48: Musik-App statt Hörbuch-Player */
  if (app.typ === "hoerbuch") return oeffneHoerbuecher(app, { weiter: app.id === GUTE_NACHT });
  if (app.typ === "youtube") return oeffneYoutubeBereich(app);
  if (app.id === "archiv-video") return oeffneVideothekBereich(app);               /* v9 */
  if (app.typ === "video") return oeffneVideoBereich(app);
  if (ANSICHT) return hinweis(`${app.name} läuft nur am Fernseher selbst.`);
  try {
    const antwort = await sende("/api/start", { id: app.id });
    hinweis(antwort.meldung || "Los geht's!");
    ton("ok");
    if (app.typ === "konsole") { zustand.retropieAngefordert = Date.now(); zustand.retropieMarke = zustand.letzteMarke; }
  } catch (fehler) {
    hinweis(fehler.message);
    ton("fehler");
    ladeKacheln();
  }
}

async function oeffneSpiel(app, start = "") {
  if (!SPIEL_INFO[app.id]) return;
  /* Sofort öffnen (Tasten direkt danach gehören schon dem Spiel), anmelden im Hintergrund */
  sende("/api/start", { id: app.id }).catch((fehler) => {
    if (zustand.overlay?.id === app.id) { schliesseOverlay(); hinweis(fehler.message); ton("fehler"); }
  });
  const wurzel = document.getElementById("overlay-wurzel");
  const box = el("section", { class: "overlay spiel-seite", style: `--spielfarbe: ${FARBEN[app.id] || "#2b4a7a"}` });   /* 8.0.210: Farbe der Kachel */
  wurzel.replaceChildren(box);
  /* 8.0.73: solange das Modul lädt, steht schon der Rahmen da; STOP schließt auch jetzt */
  const name = (zustand.alle || []).find((a) => a.id === app.id)?.name || "";
  box.append(el("div", { class: "overlay-kopf" }, el("h2", {}, ...mitBild(`${symbolVon(app.id)} ${name}`.trim(), "icon kopf-icon"))),
    el("div", { class: "overlay-inhalt laedt" }, el("p", { class: "leise", text: "Einen Moment …" })));
  /* Tasten während des Ladens merken und danach dem Spiel geben (wie früher: Tasten gehören sofort dem Spiel) */
  const gepuffert = [];
  const platzhalter = { id: app.id, laedt: true,
                        taste: (t) => { if (t === "Escape" || t === "Backspace") return false; if (gepuffert.length < 10) gepuffert.push(t); return true; } };
  zustand.overlay = platzhalter;
  if (app.id === "spiel-nachrichten") zeigeMeldungen(zustand.meldungenOffen || []);
  let spiel;
  try { spiel = await spielModul(app.id); } catch (fehler) {
    console.error("Spiel lädt nicht:", app.id, fehler);
    if (zustand.overlay === platzhalter) { schliesseOverlay(); hinweis("Das Spiel konnte nicht starten. Bitte noch einmal versuchen."); ton("fehler"); }
    return;
  }
  if (zustand.overlay !== platzhalter) return;          /* inzwischen geschlossen oder etwas anderes geöffnet */
  box.replaceChildren();
  const steuerung = spiel.oeffne(box, { hinweis, sende, hole, schliessen: schliesseOverlay, hoere: zuhoeren, janein, start,   /* 8.0.286; 8.1: start = Ziel im Spiel */
                                       oeffneApp: (id, ziel) => (ziel === undefined ? sprachAktion({ aktion: "oeffne", app: id }) : vonHier(app.id, id, ziel)),   /* 8.0.287: z. B. Franzi schlägt Bass vor; v10: mit Ziel und Rückweg */
                                       oeffneOrdner: (id) => { schliesseOverlay(); seite.oeffneOrdner(id, true); },          /* v9: vom Lernort zu Klassenkiste, Tux Math … */
                                       oeffneMedien: (k, rueck) => ausDemShop(k, app, rueck),                             /* 9.2 */
                                       starteRetro: (x) => { schliesseOverlay(); oeffne({ typ: "retro", spiel: x }); },
                                       diashow: () => { schliesseOverlay(); schonerPruefen(true); } });   /* 6.0 */
  zustand.overlay = { ...steuerung, id: app.id };
  for (const t of gepuffert) { if (zustand.overlay?.id !== app.id) break; try { zustand.overlay.taste?.(t); } catch (e) { console.error(e); } }
  /* 6.0: jede Überschrift mit dem Symbol des Spiels (einheitlich) */
  const titel = box.querySelector(".overlay-kopf h2");
  if (titel && spiel.symbol && !titel.querySelector(".icon") && !/^\p{Extended_Pictographic}/u.test(titel.textContent))
    titel.replaceChildren(...mitBild(`${spiel.symbol} ${titel.textContent}`, "icon kopf-icon"));
  ton("ok");
}

/* 3.3: Hörbücher - Player als Overlay auf der Startseite. 3.4: "Gute Nacht" ist die Hörbuch-App gute-nacht */
const GUTE_NACHT = "gute-nacht";
async function oeffneHoerbuecher(app, opt = {}) {
  if (zustand.overlay) schliesseOverlay();
  try {
    await sende("/api/start", { id: app.id });
  } catch (fehler) { hinweis(fehler.message); ton("fehler"); return; }
  const box = el("section", { class: "overlay" });
  document.getElementById("overlay-wurzel").replaceChildren(box);
  const { oeffneHoerbuch } = await lade("./hoerbuch.js");                 /* 8.0.73: erst jetzt laden */
  zustand.overlay = { ...oeffneHoerbuch(box, { hinweis, sende, hole }, app, opt), id: app.id };
  if (!opt.automatisch) ton("ok");
}

/* 6.9.48: Musik-Seite (Musik-Archiv) - ohne Schlaf-Timer, mit Alben, Lieblingsliedern, Zufall und Wiederholen */
async function oeffneMusikSeite(app, ziel = null) {
  if (zustand.overlay) schliesseOverlay();
  try { await sende("/api/start", { id: app.id }); } catch (fehler) { hinweis(fehler.message); ton("fehler"); return; }
  const box = el("section", { class: "overlay" });
  document.getElementById("overlay-wurzel").replaceChildren(box);
  const [{ oeffneMusik }, { hintergrundMusik }] = await Promise.all([lade("./musik.js"), lade("./hintergrundmusik.js")]);                 /* 8.0.73: erst jetzt laden */
  if (!box.isConnected) return;
  zustand.player = hintergrundMusik({ hinweis, sende, hole }, musikMarke);
  zustand.player.erlauben(zustand.musikWeiter);
  zustand.overlay = { ...oeffneMusik(box, { hinweis, sende, hole, musik: zustand.player, hoerbuecher: (zustand.alle || []).some((a) => a.id === GUTE_NACHT && a.eingerichtet !== false), guteNacht: (buch) => guteNachtOeffnen(false, buch),
    shop: (wo) => { const a = (zustand.alle || []).find((x) => x.id === "spiel-shop"); if (a) { schliesseOverlay(); oeffneSpiel(a, wo); } } }, app, ziel), id: app.id };
  ton("ok");
}

function musikMarke(t, laeuft) {
  const k = document.getElementById("musik-marke");
  zeigeWenn(k, Boolean(t));
  k.classList.toggle("laeuft", Boolean(laeuft));
  k.querySelector("span").textContent = t ? t.name : "";
}

/* 3.5: YouTube-Bereich (eigener Player, nur Videos/Playlists der Eltern) */
async function oeffneYoutubeBereich(app) {
  if (zustand.overlay) schliesseOverlay();
  try { await sende("/api/start", { id: app.id }); } catch (fehler) { hinweis(fehler.message); ton("fehler"); return; }
  const box = el("section", { class: "overlay" });
  document.getElementById("overlay-wurzel").replaceChildren(box);
  const { oeffneYoutube } = await lade("./youtube.js");                 /* 8.0.73: erst jetzt laden */
  zustand.overlay = { ...oeffneYoutube(box, { hinweis, sende, hole }, app.id, app.name || "YouTube"), id: app.id, youtube: true };
  ton("ok");
}

/* 9.2: Aus dem Shop oder „Meine Sachen“ in die Videothek oder die Musik; STOP führt genau dorthin zurück */
function ausDemShop(k, shop, rueck = "") {
  const id = k.art === "film" || k.art === "serie" ? "archiv-video" : "archiv-musik", ziel = (zustand.alle || []).find((a) => a.id === id);
  const zurueck = () => { schliesseOverlay(); oeffneSpiel(shop, rueck || "meine|"); };
  if (id === "archiv-video" && ziel) return oeffneVideothekBereich(ziel, { pfad: k.id, bereich: k.bereich, zurueck });
  if (ziel && ziel.eingerichtet !== false) return oeffneMusikSeite(ziel, { art: "oeffnen", karte: k, zurueck });
  if (k.art === "buch") return guteNachtOeffnen(false, k.id);
  return hinweis("Das geht gerade nicht.");
}

/* v9: Videothek - Filme und Serien der Familie ansehen und ausleihen */
async function oeffneVideothekBereich(app, ziel = null) {
  if (zustand.overlay) schliesseOverlay();
  try { await sende("/api/start", { id: app.id }); } catch (fehler) { hinweis(fehler.message); ton("fehler"); return; }
  const box = el("section", { class: "overlay" });
  document.getElementById("overlay-wurzel").replaceChildren(box);
  const oeffneApp = (id) => { const ziel = (zustand.alle || []).find((x) => x.id === id); if (ziel) oeffne(ziel); };
  const { oeffneVideothek } = await lade("./videothek.js");
  zustand.overlay = { ...oeffneVideothek(box, { hinweis, sende, hole, oeffneApp, ziel }), id: app.id };
  ton("ok");
}

/* 4.0: eigener Video-Player (Filme/Serien aus einer FileBrowser-Freigabe) */
async function oeffneVideoBereich(app) {
  if (zustand.overlay) schliesseOverlay();
  try { await sende("/api/start", { id: app.id }); } catch (fehler) { hinweis(fehler.message); ton("fehler"); return; }
  const box = el("section", { class: "overlay" });
  document.getElementById("overlay-wurzel").replaceChildren(box);
  const { oeffneVideo } = await lade("./video.js");                 /* 8.0.73: erst jetzt laden */
  zustand.overlay = { ...oeffneVideo(box, { hinweis, sende, hole }, app), id: app.id };
  ton("ok");
}

async function guteNachtOeffnen(automatisch, buch = "") {
  let apps = [];
  try { apps = (await hole("/api/apps")).apps; } catch (_) { /* unten */ }
  const app = apps.find((a) => a.id === GUTE_NACHT);
  if (!app || app.eingerichtet === false) { hinweis("Gute Nacht ist noch nicht eingerichtet. Bitte Mama oder Papa fragen."); return; }
  oeffneHoerbuecher(app, { weiter: !buch, automatisch, buch });
}

/* 3.4: Beginn der Nachtruhe ohne automatische Gute Nacht - 15 s Countdown mit drei Knöpfen */
/* 6.9.21: Nachtszene hinter der Nachtruhe-Frage (fester Inhalt) - Sterne funkeln nur in der Stufe „hoch“ */
/* 8.0.31: ein paar Sterne, die ab und zu kurz aufleuchten (Nachtruhe, Sperre, Auszeit, Schoner) */
export function funkeln() {
  /* 8.0.87: statt sieben Dauer-Animationen (liefen ununterbrochen, auch in „sparsam“ - der Schoner brauchte am Pi 3 fast die
     Hälfte der Rechenzeit) leuchtet alle 2,4 s genau ein Stern einmal kurz auf (0,9 s); dazwischen steht alles still.
     Endet von selbst, sobald die Sterne nicht mehr auf der Seite sind. */
  const sterne = [[8, 18], [21, 9], [34, 26], [52, 12], [66, 30], [79, 8], [91, 22]]
    .map(([x, y]) => el("i", { style: `left:${x}%;top:${y * 2}%` }));
  const box = el("div", { class: "funkeln", "aria-hidden": "true" }, ...sterne);
  let nr = 0, gestartet = false;
  const uhr = setInterval(() => {
    if (!box.isConnected) { if (gestartet) clearInterval(uhr); return; }
    gestartet = true;
    if (document.hidden || document.documentElement.dataset.animation === "aus") return;
    if (box.checkVisibility && !box.checkVisibility()) return;     /* z. B. Sperr-Bild gerade ausgeblendet */
    nr = (nr + 3) % sterne.length;                                  /* springt über den Himmel, nicht der Reihe nach */
    sterne[nr].animate?.([{ opacity: 0.12, transform: "scale(.8)" }, { opacity: 1, transform: "scale(1.6)" }, { opacity: 0.12, transform: "scale(.8)" }],
                         { duration: 900, easing: "ease-in-out" });
  }, 2400);
  return box;
}

function nachtFrage() {
  if (!ersetzt("nacht", zustand.overlay?.id)) return;                /* 8.0.144: ein klingelnder Wecker bleibt */
  if (zustand.overlay) schliesseOverlay();
  const box = el("section", { class: "overlay nacht-frage" });
  const zahl = el("div", { class: "nacht-zahl" });
  const wahl = [["aus", "📴 Fernseher aus"], ["an", "📺 Fernseher an"], ["gute-nacht", "🌙 Gute Nacht"]];
  const knoepfe = wahl.map(([w, t]) => { const k = el("button", { class: "knopf", type: "button", tabindex: "-1", text: t });
    k.addEventListener("click", () => fertig(w)); return k; });
  const ring = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  ring.setAttribute("viewBox", "0 0 100 100"); ring.setAttribute("class", "nf-ring");
  ring.innerHTML = '<circle cx="50" cy="50" r="44" class="nf-ring-grund"/><circle cx="50" cy="50" r="44" class="nf-ring-rest" pathLength="100" transform="rotate(-90 50 50)"/>';
  box.append(funkeln(), el("div", { class: "nf-inhalt" }, franzi("schlaf", "nf-franzi"), el("h2", { text: "Jetzt ist Nachtruhe" }),
    el("div", { class: "nf-uhr" }, ring, zahl), el("div", { class: "knopfreihe" }, ...knoepfe)));
  document.getElementById("overlay-wurzel").replaceChildren(box);
  let i = 2, rest = 15;
  const zeige = () => knoepfe.forEach((k, n) => k.classList.toggle("gewaehlt", n === i));
  const takt = () => {
    zahl.textContent = String(rest);
    ring.querySelector(".nf-ring-rest").setAttribute("stroke-dasharray", `${(rest / 15 * 100).toFixed(1)} 100`);
    if (rest <= 0) return fertig("aus");
    if (!zustand.still) ton(rest <= 5 ? "glocke" : "leise");                 /* 6.9.21: sanft statt Spieltöne */
    rest--;
  };
  const timer = setInterval(takt, 1000);
  function fertig(w) {
    clearInterval(timer);
    zustand.overlay = null;
    box.remove();
    sendeSicher("/api/nacht", { wahl: w === "gute-nacht" ? "an" : w })                 /* 8.0.144 (F4): nicht still verlieren */
      .then((ok) => { if (!ok) hinweis("Das hat gerade nicht geklappt. Bitte Mama oder Papa Bescheid sagen."); });
    if (w === "aus") nachtSchwarz();
    else if (w === "gute-nacht") guteNachtOeffnen(false);
    else ladeKacheln();
  }
  zeige(); takt();
  zustand.overlay = { id: "nacht", schliesse: () => clearInterval(timer), taste(t) {
    if (t === "ArrowLeft" || t === "ArrowUp") { i = (i + 2) % 3; zeige(); return true; }
    if (t === "ArrowRight" || t === "ArrowDown") { i = (i + 1) % 3; zeige(); return true; }
    if (t === "Enter" || t === " ") { fertig(wahl[i][0]); return true; }
    return true;
  } };
}

/* 9.0.11: Mitten in der Nacht ist es lange laut (laerm.py) - eine verschlafene Franzi bittet darum, wieder ins Bett zu gehen.
   Dunkel und leise, danach geht der Fernseher von selbst wieder aus. 9.2: Der Server schickt sie erst, wenn der Fernseher an ist.
   Bis das Bild steht, dauert es noch ein paar Sekunden, dann spricht sie und sagt es einmal noch kürzer. Eine Taste beendet es. */
const NACHTBITTE = [["muede", 7, "*gähn* … Ich hab gerade so schön geschlafen!", "Uaaah … Ich hab gerade so schön geschlafen. Es ist mitten in der Nacht. Bitte sei leise und geh wieder ins Bett."],
                    ["schlaf", 35, "Pssst … Licht aus, Augen zu. Schlaf schön!", "Pssst. Licht aus, Augen zu. Schlaf schön!"]];
const NACHTBITTE_ENDE_S = 60;
function nachtBitte() {
  if (!ersetzt("nachtbitte", zustand.overlay?.id)) return;
  if (zustand.overlay) schliesseOverlay();
  nachtSchwarzWeg();
  if (zustand.schoner) schonerAus();
  const figur = el("div", { class: "nb-franzi" }), spruch = el("h2"), box = el("section", { class: "overlay nacht-frage nachtbitte" });
  const zeige = ([gesicht, , text]) => { figur.replaceChildren(franzi(gesicht, "nf-franzi")); spruch.textContent = text; };
  box.append(funkeln(), el("div", { class: "nf-inhalt" }, figur, spruch, el("p", { text: "Es ist mitten in der Nacht. Bitte sei leise und geh wieder ins Bett." })));
  document.getElementById("overlay-wurzel").replaceChildren(box);
  zeige(NACHTBITTE[0]);
  const uhren = NACHTBITTE.map((s) => setTimeout(async () => { zeige(s); if (await stimmeAn()) sage(s[3]); }, s[1] * 1000));
  uhren.push(setTimeout(() => fertig(false), NACHTBITTE_ENDE_S * 1000));
  const schluss = () => { uhren.forEach(clearTimeout); verstumme(); };
  function fertig(wach) {
    schluss();
    zustand.overlay = null;
    box.remove();
    sendeSicher("/api/franzi/nachtbitte", { wach });
    if (!wach && zustand.nacht) nachtSchwarz(); else ladeKacheln();
  }
  zustand.overlay = { id: "nachtbitte", schliesse: schluss, taste: () => { fertig(true); return true; } };
}

/* 3.5: Wecker klingelt - große Uhr, Ton wird langsam lauter. OK = schlummern (5 min), STOP = aus. */
function weckerKlingelt(info) {
  if (!ersetzt("wecker-klingelt", zustand.overlay?.id)) return;
  meldungBoxWeg();                                                  /* 8.0.93: der Wecker geht vor */
  if (zustand.overlay) schliesseOverlay();
  nachtSchwarzWeg();
  if (zustand.schoner) schonerAus();
  const box = el("section", { class: "overlay wecker-klingelt" });
  const uhr = el("div", { class: "wecker-uhr" });
  /* 8.0.30: gezeichnete Morgenszene des Weckers als Hintergrund, nichts bewegt sich */
  box.style.backgroundImage = `url("/bilder/themes/${SZENEN.includes(info.szene) ? info.szene : "huegel"}.jpg")`;
  box.append(el("div", { class: "wecker-kopf" }, franzi("jubel", "wecker-franzi")), uhr, el("h2", { text: "Guten Morgen!" }),
    el("div", { class: "knopfreihe wecker-knoepfe" }, el("div", { class: "knopf gewaehlt", "data-aktion": "schlummern", text: "😴 Noch 5 Minuten" }),
      el("div", { class: "knopf", "data-aktion": "aus", text: "⏹ Wecker aus" })),
    el("div", { class: "leise", text: "◀ ▶ wählen · OK bestätigen · STOP = aus" }));
  document.getElementById("overlay-wurzel").replaceChildren(box);
  const stellen = () => { uhr.textContent = new Date().toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }); };
  stellen();
  let lautstaerke = 0.15, audio = null, sanft = null, szeneKlang = null, mel = null;
  if (info.klang === "szene") szeneKlang = weckklang(SZENEN.includes(info.szene) ? info.szene : "huegel", 30000, "", 0.8);   /* 8.0.30 */
  else if (String(info.klang || "").startsWith("melodie-")) { mel = weckmelodie(info.klang.slice(8)); mel?.lauter(lautstaerke); }
  else if (info.ton) {
    audio = new Audio(`/api/wecker/ton?pfad=${encodeURIComponent(info.ton)}`);
    audio.loop = true;
    audio.volume = lautstaerke;
    audio.play().catch(() => { audio = null; sanft = setInterval(() => ton("sieg", { laut: lautstaerke }), 2500); });
  } else sanft = setInterval(() => ton("sieg", { laut: Math.min(0.35, lautstaerke) }), 2500);
  const lauter = setInterval(() => {                            /* in 30 s auf volle Lautstärke (die Höhe setzt der Server) */
    lautstaerke = Math.min(1, lautstaerke + 0.03);
    if (audio) audio.volume = lautstaerke;
    mel?.lauter(lautstaerke);
    stellen();
  }, 1000);
  const vonSelbstAus = setTimeout(() => fertig("aus"), 15 * 60 * 1000);
  function fertig(aktion) {
    clearInterval(lauter); clearInterval(sanft); clearTimeout(vonSelbstAus);
    if (audio) { audio.pause(); audio.removeAttribute("src"); audio.load(); }
    szeneKlang?.(); mel?.stopp();
    zustand.overlay = null;
    box.remove();
    sendeSicher("/api/wecker/aktion", { aktion })                                       /* 8.0.144 (F4): sonst klingelt er gleich wieder */
      .then((ok) => { if (!ok) hinweis("Der Wecker hat das nicht gehört – bitte gleich noch einmal drücken.", 6000); });
    hinweis(aktion === "schlummern" ? "😴 Noch 5 Minuten …" : "☀️ Einen schönen Tag!");
    ladeKacheln();
  }
  zustand.overlay = { id: "wecker-klingelt", schliesse: () => { clearInterval(lauter); clearInterval(sanft); clearTimeout(vonSelbstAus); audio?.pause(); szeneKlang?.(); mel?.stopp(); },
    /* 4.4: Pfeile wählen zwischen den Knöpfen (Pfeile = immer Navigation), OK bestätigt die Auswahl, STOP = aus.
       Vorher war jede Taste „Schlummern“ - auch die Pfeile, mit denen man „Aus“ wählen wollte. */
    taste(t) {
      if (t === "Escape" || t === "Backspace" || t === "MediaStop") { fertig("aus"); return true; }
      if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(t)) {
        const knoepfe = [...box.querySelectorAll(".wecker-knoepfe .knopf")];
        const jetzt = knoepfe.findIndex((k) => k.classList.contains("gewaehlt"));
        knoepfe.forEach((k, i) => k.classList.toggle("gewaehlt", i === (jetzt + 1) % knoepfe.length));
        ton("bewegen");
        return true;
      }
      if (t === "Enter" || t === " " || t === "MediaPlayPause") {
        fertig(box.querySelector(".wecker-knoepfe .knopf.gewaehlt")?.dataset.aktion || "schlummern");
        return true;
      }
      return true;                                             /* andere Tasten tun nichts (kein versehentliches Schlummern) */
    } };
}

/* 4.0: Sonnenaufgang - der Bildschirm wird über einige Minuten hell, eine Taste beendet ihn; der Wecker klingelt trotzdem.
   8.0.30 (abgestimmt): gezeichnete Szene (web/bilder/themes/<szene>.jpg), die NUR heller wird - ein dunkler Schleier wird
   über die Aufwach-Zeit durchsichtig. Sonst bewegt sich nichts. Alle 2 s ein neuer Wert, dazwischen gleitet CSS (opacity). */
const SZENEN = ["huegel", "ostsee", "wald"];
function meldungBoxWeg() { if (zustand.meldungen) { zustand.meldungen.box.remove(); zustand.meldungen = null; } }   /* 8.0.93 */
function sonnenaufgang(minuten, szene = "huegel") {
  meldungBoxWeg();
  if (zustand.overlay) schliesseOverlay();
  nachtSchwarzWeg();
  if (zustand.schoner) schonerAus();
  if (!SZENEN.includes(szene)) szene = "huegel";
  const dunkel = el("div", { class: "sa-dunkel" });
  const box = el("section", { class: "overlay sonne szene-" + szene, style: `background-image: url("/bilder/themes/${szene}.jpg")` }, dunkel);
  document.getElementById("overlay-wurzel").replaceChildren(box);
  const start = Date.now(), dauer = minuten * 60000;
  /* 8.0.39: startet fast schwarz (Schleier 96 %), zur Weckzeit ganz sichtbar */
  const schritt = () => { dunkel.style.opacity = (0.96 * (1 - Math.min(1, (Date.now() - start) / dauer))).toFixed(3); };
  schritt();
  const timer = setInterval(schritt, 2000);
  let geraeusch = null, aus = false;                               /* 8.0.30: eigener Klang der Eltern, sonst erzeugt */
  hole("/api/status").then((st) => st.sonne_ton || "").catch(() => "").then((eigen) => { if (!aus) geraeusch = weckklang(szene, dauer, eigen); });
  zustand.overlay = { id: "sonne", schliesse: () => { aus = true; clearInterval(timer); geraeusch?.(); }, taste() { schliesseOverlay(); return true; } };
}

/* Fernseher aus: zusätzlich schwarzes Bild (falls der Fernseher CEC nicht befolgt); eine Taste weckt */
function nachtSchwarz() {
  const box = el("div", { id: "nacht-schwarz" });
  document.body.append(box);
  zustand.nachtSchwarz = box;
  setTimeout(() => { if (zustand.nachtSchwarz === box && zustand.nachthimmel && !box.stopp) himmelIn(box); }, 2500);
}
function nachtSchwarzWeg() {
  zustand.nachtSchwarz?.stopp?.();
  zustand.nachtSchwarz?.remove();
  zustand.nachtSchwarz = null;
}

/* 3.4: Erinnerungen und Nachrichten bleiben stehen, bis OK gedrückt wird */
function zeigeMeldungen(liste) {
  zustand.meldungenOffen = liste;
  liste = liste.filter((m) => !zustand.spaeter.has(m.nr));
  /* v9: Was bei „Franzi aus“ erscheint, entscheidet nur der Server (eingang.darstellung) */
  /* 8.0.305: Eine Frage der Eltern (/umfrage) steht allein da, mit Antwort-Knöpfen; STOP schiebt sie 5 Minuten auf */
  /* v9 P18: Im offenen Postfach stehen Nachrichten und Umfragen schon da - keine Karte darüber; beim Schreiben unterbricht gar nichts */
  if (zustand.overlay?.id === "spiel-nachrichten") liste = liste.filter((m) => !["eltern", "umfrage"].includes(m.art));
  if (zustand.overlay?.ungestoert?.()) liste = [];
  if (zustand.umfrageSpaeter > Date.now()) liste = liste.filter((m) => !m.umfrage);
  const frage = liste.find((m) => m.umfrage);
  if (frage) liste = [frage];
  const nummern = liste.map((m) => m.nr).join(",");
  if (!liste.length || zustand.still) {
    if (zustand.meldungen) { zustand.meldungen.box.remove(); zustand.meldungen = null; }
    return;
  }
  /* 8.0.93: Sonnenaufgang und Weckbildschirm gehen vor - offene Nachrichten (z. B. aus der Nacht) warten, bis der Wecker
     aus ist oder schlummert (vorher stand morgens nur die Nachricht da, der Wecker war verdeckt) */
  if (verdecktMeldungen(zustand.overlay?.id)) {
    if (zustand.meldungen) { zustand.meldungen.box.remove(); zustand.meldungen = null; }
    return;
  }
  if (zustand.meldungen?.nummern === nummern) return;
  /* 8.0.39: Nachrichten „als Franzi“ sagt Franzi selbst in ihrer Sprechblase oben (eine Minute lang), statt in der Box */
  if (frage && !verdecktMeldungen(zustand.overlay?.id)) return zeigeUmfrage(frage, nummern);
  /* 8.0.317: nur wenn ihr Kopf wirklich zu sehen ist - in „Studio“ war er ausgeblendet, die Meldung galt trotzdem als gesehen */
  const kopfSichtbar = Boolean(document.getElementById("franzi-kopf")?.getClientRects().length);
  /* v9: nachts schläft sie und sagt nichts - dann steht die Meldung in der Box (vorher galt sie ungesehen als gesehen) */
  const vonFranzi = franziZuSehen() && kopfSichtbar && franziGesicht() !== "schlaf" && !zustand.overlay ? liste.filter((m) => m.quelle === "Franzi" && !m.medium) : [];
  if (vonFranzi.length) {
    spruchJetzt = { text: vonFranzi.map((m) => m.text).join("  ·  "), gesicht: "hallo", bis: Date.now() + 60000 };
    spruchZuletzt = Date.now();
    document.getElementById("hinweis")?.classList.remove("zeigen");      /* 8.0.317: nur einmal - ihre Blase reicht */
    kopfFranzi();
    sende("/api/meldungen/gesehen", { nummern: vonFranzi.map((m) => m.nr) }).catch(protokoll("/api/meldungen/gesehen"));
    ton("ok");
    liste = liste.filter((m) => !vonFranzi.includes(m));
    if (!liste.length) { zustand.meldungen?.box.remove(); zustand.meldungen = null; return; }
  }
  /* 6.9.1: Ist Franzis Zimmer offen, sagt sie die Meldung selbst (in der Sprechblase) - dann gilt sie als gesehen */
  if (zustand.overlay?.sagen && liste.every((m) => !m.medium) && zustand.overlay.sagen(liste.map((m) => (m.quelle && m.quelle !== "Franzi" ? m.quelle + ": " : "") + m.text).join("  ·  "))) {
    zustand.meldungen?.box.remove();
    zustand.meldungen = null;
    sende("/api/meldungen/gesehen", { nummern: liste.map((m) => m.nr) }).catch(protokoll("/api/meldungen/gesehen"));
    ton("ok");
    return;
  }
  zustand.meldungen?.box.remove();
  meldungsKarte(liste, nummern);
}

/* v9: Eine Meldung, zwei Gesichter: Ist Franzi Begleiterin, sagt sie es in ihrer Sprechblase; im Hintergrund oder ohne Franzi
   steht eine schlichte Karte oben rechts. „Später“ und STOP lassen die Meldung neu, sie wartet dann im Eingang. */
const MELDUNG_SCHUTZ_MS = 700;                                /* ein OK, das noch dem Film galt, darf nichts wegklicken */
function meldungsRahmen(symbol, ...inhalt) {
  const mitFranzi = franziZuSehen() && document.documentElement.dataset.franziArt === "begleiterin";
  return el("div", { id: "meldungen", class: "b-wurzel " + (mitFranzi ? "mit-franzi" : "schlicht"), role: "alertdialog" },
    el("div", { class: "meldungen-karte b-rein" + (mitFranzi ? " b-papier" : "") }, symbol ? el("div", { class: "meldungen-symbol" }, bild(symbol)) : null, ...inhalt),
    mitFranzi ? franzi("hallo", "melde-franzi") : null);
}
function meldungsKarte(liste, nummern) {
  const symbol = liste.every((m) => m.symbol && m.symbol === liste[0].symbol) ? liste[0].symbol : "";      /* 4.3: Wer schreibt? */
  const zeigen = liste.slice(-3), mehr = liste.length - zeigen.length;
  const box = meldungsRahmen(symbol, el("div", { class: "meldungen-text" },
    mehr ? el("div", { class: "meldung-wer", text: mehr === 1 ? "Und eine ältere" : `Und ${mehr} ältere` }) : null,
    ...zeigen.map((m) => el("div", { class: "meldung-zeile" }, el("div", { class: "meldung-wer", text: [m.quelle || "Nachricht", m.zeit.slice(11, 16)].join(" · ") }), el("div", { class: "meldung-text", text: m.text }))),
    mediumAnzeige(liste.filter((m) => m.medium).pop()?.medium),
    el("div", { class: "meldung-knoepfe" }, knopf("OK, gesehen", meldungenBestaetigen, "gewaehlt"), knopf("Später", meldungenSpaeter))));
  document.body.append(box);
  zustand.meldungen = { box, nummern, liste, seit: Date.now(), wahl: 0 };
  ton("ok");
}
function meldungsTaste(taste) {
  const m = zustand.meldungen, knoepfe = [...m.box.querySelectorAll(".b-knopf")];
  if (taste.startsWith("Arrow")) {
    m.wahl = taste === "ArrowLeft" || taste === "ArrowUp" ? 0 : 1;
    knoepfe.forEach((k, i) => k.classList.toggle("gewaehlt", i === m.wahl));
    ton("bewegen");
    return true;
  }
  if (taste === "Escape" || taste === "Backspace") { meldungenSpaeter(); return true; }
  if (taste !== "Enter" && taste !== " ") return false;
  if (Date.now() - m.seit >= MELDUNG_SCHUTZ_MS) knoepfe[m.wahl].__ok();
  return true;
}
function meldungenSpaeter() {
  zustand.meldungen?.liste.forEach((m) => zustand.spaeter.add(m.nr));
  meldungBoxWeg();
  ton("bewegen");
}

function zeigeUmfrage(m, nummern) {
  zustand.meldungen?.box.remove();
  const u = { m, wahl: 0, knoepfe: [] };
  u.knoepfe = m.umfrage.optionen.map((o, i) => knopf(o, () => { u.wahl = i; umfrageAntworten(); }, "knopf" + (i === 0 ? " gewaehlt" : "")));
  const box = meldungsRahmen("", el("div", { class: "meldungen-text" },
    el("div", { class: "meldung-zeile" }, el("div", { class: "meldung-wer", text: m.quelle || "Frage" }), el("div", { class: "meldung-text", text: m.text })),
    el("div", { class: "meldung-knoepfe umfrage-knoepfe" }, ...u.knoepfe),
    el("div", { class: "b-hilfe" }, el("span", {}, el("b", { text: "OK" }), " antworten"), el("span", {}, el("b", { text: "STOP" }), " später"))));
  box.classList.add("umfrage");
  document.body.append(box);
  zustand.meldungen = { box, nummern, liste: [m], umfrage: u };
  ton("ok");
}
function umfrageTaste(taste) {
  const u = zustand.meldungen?.umfrage;
  if (!u) return false;
  const n = u.knoepfe.length;
  if (/^Arrow(Left|Up)$/.test(taste) || /^Arrow(Right|Down)$/.test(taste)) {
    u.wahl = (u.wahl + (/Left|Up/.test(taste) ? n - 1 : 1)) % n;
    u.knoepfe.forEach((k, i) => k.classList.toggle("gewaehlt", i === u.wahl));
    ton("bewegen");
    return true;
  }
  if (taste === "Enter" || taste === " ") { umfrageAntworten(); return true; }
  if (taste === "Escape" || taste === "Backspace") { zustand.umfrageSpaeter = Date.now() + 5 * 60000; meldungBoxWeg(); return true; }
  return true;                                       /* solange die Frage steht, gehören die Tasten ihr */
}
function umfrageAntworten() {
  const u = zustand.meldungen?.umfrage;
  if (!u || u.sendet) return;
  u.sendet = true;
  sende("/api/umfrage", { nr: u.m.nr, wahl: u.wahl })
    .then((a) => { meldungBoxWeg(); ton("sieg"); hinweis(`Danke! Deine Antwort „${a.antwort}“ ist unterwegs. 📊`); })
    .catch((f) => { u.sendet = false; protokoll("/api/umfrage")(f); meldungBoxWeg(); });
}

/* 4.4: Foto, Sprachnachricht, Musik oder Video von Telegram - groß in der Meldung, Ton/Video spielt einmal von selbst */
function mediumAnzeige(medium) {
  if (!medium?.datei) return null;
  const quelle = "/medien/" + medium.datei;
  if (medium.art === "foto") return el("img", { class: "meldung-foto", src: quelle, alt: "" });
  if (medium.art === "video") return el("video", { class: "meldung-video", src: quelle, autoplay: true, playsinline: true });
  return el("audio", { src: quelle, autoplay: true });
}

function meldungenBestaetigen() {
  if (!zustand.meldungen) return;
  const nummern = zustand.meldungen.liste.map((m) => m.nr);
  zustand.meldungen.box.remove();
  zustand.meldungen = null;
  sende("/api/meldungen/gesehen", { nummern }).catch(protokoll("/api/meldungen/gesehen"));
}

/* v10: Aus „Heute für dich“ geöffnet, führt STOP dorthin zurück (und nicht auf die Startseite) */
let rueckweg = null;
function vonHier(her, id, ziel) {
  const a = (zustand.alle || []).find((x) => x.id === id);
  if (!a) return hinweis("Das gibt es hier gerade nicht.");
  if (zustand.overlay) schliesseOverlay();
  if (a.frei === false) return oeffne(a);
  rueckweg = her ? { von: id, zu: her } : null;
  return ziel && SPIEL_INFO[id] ? oeffneSpiel(a, ziel) : oeffne(a);
}
function zuMitRueckweg() {
  const r = rueckweg?.von === zustand.overlay?.id ? rueckweg : null;
  rueckweg = null;
  schliesseOverlay();
  const a = r && (zustand.alle || []).find((x) => x.id === r.zu);
  if (a && a.frei !== false) oeffneSpiel(a);
}
function schliesseOverlay() {
  if (!zustand.overlay) return;
  if (zustand.overlay.id === "spiel-meintag") zustand.meintagZu = Date.now();          /* 8.1: B4 - nicht gleich wieder öffnen */
  if (zustand.overlay.youtube) {     /* 8.0.249: wer schließt YouTube? (brach am TV nach Sekunden ab) */
    const wer = (new Error().stack || "").split("\n").slice(2, 5).map((z) => z.trim().replace(/\(.*\//, "(")).join(" < ");
    sende("/api/youtube/protokoll", { text: "Bereich geschlossen durch " + wer }).catch(() => null);
  }
  try { zustand.overlay.schliesse?.(); } catch (_) { /* weiter */ }
  const war = zustand.overlay.id;
  zustand.overlay = null;
  window.dispatchEvent(new Event("ff-zu"));       /* v9: die Musik-Spiele legen ihre Ton-Ausgabe schlafen */
  document.getElementById("overlay-wurzel").replaceChildren();
  if (war && war !== "eltern") sende("/api/ort", { app: null }).catch(protokoll("/api/ort"));
  if (location.hash) history.replaceState(null, "", location.pathname);
  if (laedtNeu) return;
  heuteVeraltet();
  ladeKacheln();
  if (auswahlNoetig() && war !== "wer-schaut") setTimeout(() => { if (!zustand.overlay) oeffneWerSchaut(); }, 0);   /* z. B. nach Wecker oder Elternbereich */
  kopfFranzi();                                    /* 6.9.59: z. B. nach Mein Tag gleich mit Herzaugen */
}

function oeffneEltern() {
  centerZu();
  if (zustand.overlay) schliesseOverlay();
  const box = el("section", { class: "overlay" });
  document.getElementById("overlay-wurzel").replaceChildren(box);
  zustand.overlay = { ...oeffneElternbereich(box, { hinweis, schliessen: schliesseOverlay, amFernseher: true }), id: "eltern" };
}

/* ------------------------------------------------------------ Tasten */
/* Tastendrücke gesammelt melden (Server: aktive Lernminuten, „Bist du noch da?“-Prüfung) */
/* Joypad-Knöpfe in Hilfezeilen und Pause-Schild (eigene Datei, damit index.html unverändert bleibt) */
if (!document.querySelector('link[href="/css/joypad.css"]')) document.head.append(el("link", { rel: "stylesheet", href: "/css/joypad.css" }));
if (!document.querySelector('link[href="/css/retro.css"]')) document.head.append(el("link", { rel: "stylesheet", href: "/css/retro.css" }));   /* 8.1 */
/* Joypad überall: jede Hilfezeile in Spielen und Seiten bekommt die Joypad-Knöpfe (Ⓐ vor OK, Ⓑ vor STOP …), auch die,
   die ein Spiel selbst baut. Nur neu eingefügte Elemente werden angesehen - Spiele zeichnen fast nur auf Leinwände. */
const HILFE_WAHL = ".hilfe, .leise, .pk-hilfe, .fz-tasten-hilfe p";
function hilfenAusstatten(wurzel) {
  if (!(wurzel instanceof Element)) return;
  if (wurzel.matches(HILFE_WAHL)) tastenHilfe(wurzel);
  if (wurzel.firstElementChild) wurzel.querySelectorAll(HILFE_WAHL).forEach(tastenHilfe);
}
{
  const wurzel = document.getElementById("overlay-wurzel");
  if (wurzel && window.MutationObserver) {
    new MutationObserver((liste) => { for (const m of liste) m.addedNodes.forEach(hilfenAusstatten); })
      .observe(wurzel, { childList: true, subtree: true });
  }
}
const HALTE_SPIELE = new Set(["spiel-huepfen", "spiel-franzi"]);     /* wie HALTE_SPIELE in eingabe.py */
const TASTEN_NAME = { ArrowLeft: "LEFT", ArrowRight: "RIGHT", ArrowUp: "UP", ArrowDown: "DOWN", Enter: "ENTER", Escape: "ESC" };
let gedrueckt = [];
function eingabeMelden(taste) {
  gedrueckt.push(TASTEN_NAME[taste] || String(taste).slice(0, 12).toUpperCase());
  const jetzt = Date.now();
  if (jetzt - zustand.letzteEingabeGemeldet > 5000) {
    zustand.letzteEingabeGemeldet = jetzt;
    const tasten = gedrueckt.slice(0, 60);
    gedrueckt = [];
    sende("/api/eingabe", { tasten }).catch(protokoll("/api/eingabe"));
  }
}

let tonZeit = 0;
function tonAusgang(ziel) {
  if (Date.now() - tonZeit < 1500) return;
  tonZeit = Date.now();
  sende("/api/audio", { ziel }).then(() => hinweis("Ton: " + TON_NAMEN[ziel]))
    .catch(() => hinweis("Ton-Umschaltung fehlgeschlagen"));
}

document.addEventListener("keydown", (event) => {
  if (zustand.wartung) { event.preventDefault(); event.stopPropagation(); return; }   /* 5.3: Wartung - keine Taste wirkt */
  if (event.ctrlKey || event.metaKey) return;
  if (event.altKey) {
    /* EXIT der Fernbedienung (kurz) = Alt+F4: im Spiel nur das Spiel schließen */
    if (event.key === "F4") { event.preventDefault(); if (zustand.overlay) schliesseOverlay(); }
    return;
  }
  /* 4.1: „Zurück“ einer Tastatur ist wie STOP (sonst ginge Chromium im Verlauf zurück) */
  /* 8.0.151: F15/F16/F17 = Controller lässt ← → los / hält sie / lässt A los (nur im Jump'n'Run, von eingabe.py) - nach dem Tastencode,
     weil die Tastenbelegung F13–F24 je nach System anders benennt */
  /* 8.0.311: eingabe.py legt Zurück/Suche nur hier auf Escape/F21 um - kommt die Taste doch einmal unverändert, gilt dasselbe */
  const taste = event.key === "BrowserBack" ? "Escape" : event.key === "BrowserSearch" ? "F21"
    : /^F1[5-9]$/.test(event.code) ? event.code : event.key;
  if (taste !== event.key || /^(BrowserHome|BrowserSearch|ContextMenu)$/.test(taste)) event.preventDefault();
  /* Joypad-Marken F15/F16 (gehalten/losgelassen, siehe kern.js gehalten()) bekommt nur das Jump'n'Run selbst zu sehen -
     sonst würde eine Marke wie „irgendeine Taste“ wirken (Meldung weg, Bildschirmschoner aus, Spiel weiter …) */
  if ((taste === "F15" || taste === "F16") && !HALTE_SPIELE.has(zustand.overlay?.id)) return;
  /* 9.0.4: F18/F19 = die zwei Tasten am Stift des Zeichentabletts - nur „Malen“ und die Prüfseite hören darauf */
  if (taste === "F18" || taste === "F19") {
    event.preventDefault();
    if (["spiel-malen", "spiel-gestalten", "spiel-zauberstift", "spiel-atelier", "spiel-tierrettung"].includes(zustand.overlay?.id) && !zustand.gesperrt && !zustand.schoner) { zustand.letzteTaste = Date.now(); zustand.overlay.taste(taste); }
    return;
  }
  eingabeMelden(taste);
  zustand.letzteTaste = Date.now();
  if (zustand.timerKarte) { event.preventDefault(); if (!event.repeat) zustand.timerKarte.taste(taste); return; }                    /* 9.3 */
  if (zustand.nachtSchwarz) { event.preventDefault(); nachtSchwarzWeg(); ladeKacheln(); return; }
  if ((taste === "F9" || taste === "ContextMenu") && !zustand.schoner) { event.preventDefault(); if (!event.repeat) centerSchalten(); return; }     /* v9 P18: Tastatur Menü oder F9, Fernbedienung Info, Joypad BACK + Y */
  if (zustand.center) { event.preventDefault(); zustand.center.taste(taste); return; }                                      /* liegt auch über Karten */
  if (zustand.meldungen?.umfrage && umfrageTaste(taste)) { event.preventDefault(); return; }   /* 8.0.305 */
  if (zustand.meldungen && meldungsTaste(taste)) { event.preventDefault(); return; }
  if (zustand.schoner) { event.preventDefault(); schonerAus(); return; }
  if (taste === "F8") { event.preventDefault(); sprechTaste(); return; }       /* 8.0.286: Sprechtaste (Controller BACK, Tastatur F8; 8.0.302: Fernbedienung 0) */
  if (taste === "F13") { event.preventDefault(); return tonAusgang("hdmi"); }
  if (taste === "F14") { event.preventDefault(); return tonAusgang("klinke"); }
  /* Enter/Leertaste: kein natives Auslösen der fokussierten Kachel (sonst öffnet sie ein zweites Mal) */
  if (taste === "F7" || taste === "Tab" || taste.startsWith("Arrow") || taste.startsWith("Page") || taste === " " || taste === "Enter" ||
      taste === "Backspace" || /^[0-9]$/.test(taste) || /^F(9|1[0-2])$/.test(taste)) event.preventDefault();
  if (zustand.gesperrt && !ueberSperre(zustand.overlay?.id)) return;
  if (taste.startsWith("Media") && zustand.player?.taste(taste)) { event.preventDefault(); return; }       /* v10 */

  if (zustand.overlay) {
    if (pauseEingabe(taste)) return;                  /* Spiel per Start-Knopf angehalten: nur weiter oder zurück */
    if ((taste === "p" || taste === "P") && pauseTaste()) return;   /* Start-Knopf (Joypad) / P: Pause im Spiel (8.0.278: vor dem Spiel) */
    /* 8.0.302: 0 der Fernbedienung = Sprechtaste - hört das Spiel gerade selbst zu (Franzi fragt), zuerst dorthin;
       braucht das Spiel Ziffern (PIN, Gutschein, Tonstudio), behält es die 0 */
    if (taste === "0" && zustand.overlay.sprechTaste?.(taste)) return;
    if (zustand.overlay.taste(taste)) return;
    if (taste === "0") { sprechTaste(); return; }
    if (taste === "Escape" || taste === "Backspace") zuMitRueckweg();
    return;
  }
  switch (taste) {
    case "ArrowLeft": return bewege(-1, 0);
    case "ArrowRight": return bewege(1, 0);
    case "ArrowUp": return bewege(0, -1);
    case "ArrowDown": return bewege(0, 1);
    case "PageUp": case "PageDown": {                  /* 8.0.278: Joypad LT/RT (Tastatur Bild ↑ ↓) blättert drei Reihen */
      const d = taste === "PageUp" ? -3 : 3;
      return zustand.zone === "reihen" && !seite.inWelt() ? bewege(0, d) : bewege(0, Math.sign(d));
    }
    case "Enter": case " ": return seite.ok();
    case "Home": return seite.ganzNachHause();
    case "Escape": case "Backspace":                  /* 6.0: STOP = eine Ebene zurück, aus Kopf und Spalte zurück in die Reihen */
      if (zustand.zone !== "reihen") return markiere(zustand.zeile, zustand.spalte);
      return zustand.ordner && zustand.ordner !== seite.grundseite() || zustand.retroSystem ? zuhause() : undefined;
    case "F21": {                                     /* 4.1: Suche-Taste der Tastatur = Nachrichten */
      const app = (zustand.alle || []).find((a) => a.id === "spiel-nachrichten");
      return app && oeffne(app);
    }
    default:
      if (/^[1-9]$/.test(taste) && seite.ziffer(taste)) return undefined;     /* 3.5: Ziffern gelten in der gewählten Reihe */
      if (taste === "0") return sprechTaste();       /* 8.0.302: Kacheln haben nur 1 … 9 - die 0 ist die Sprechtaste */
  }
}, true);

/* ------------------------------------------------------------ 8.0.286: Sprachsteuerung */
/** Gesprochenes wirkt wie die Fernbedienung: dieselbe Taste geht durch denselben Weg (Startseite oder offenes Spiel). */
function tasteAusloesen(taste) {
  document.dispatchEvent(new KeyboardEvent("keydown", { key: taste, bubbles: true, cancelable: true }));
}
async function sprechTaste() {
  if (zustand.overlay?.sprechTaste?.()) return;          /* ein Spiel hört selbst zu (z. B. Franzi fragt etwas) */
  const d = await zuhoeren("befehl");
  if (d?.aktion) sprachAktion(d.aktion);
}
function sprachAktion(a) {
  switch (a.aktion) {
    case "taste": return tasteAusloesen(a.taste);
    case "startseite": if (zustand.overlay) schliesseOverlay(); return seite.ganzNachHause();
    case "oeffne": {
      const app = (zustand.alle || []).find((x) => x.id === a.app);
      if (!app) return sprachBlase("Das gibt es hier gerade nicht.", "nichts", 3000);
      if (zustand.overlay) schliesseOverlay();
      for (let z = 0; z < zustand.reihen.length; z++) {
        const sp = zustand.reihen[z].findIndex((k) => k.daten?.id === app.id);
        if (sp >= 0) { markiere(z, sp); break; }
      }
      return oeffne(app);
    }
    case "lautstaerke": return sende("/api/lautstaerke", { richtung: a.richtung }).catch(protokoll("lautstaerke"));
    case "uhrzeit": {
      const d = new Date();
      return sprachBlase(`Es ist ${d.getHours()}:${String(d.getMinutes()).padStart(2, "0")} Uhr.`, "ok", 5000);
    }
    case "restzeit": {
      const box = document.getElementById("restzeit");
      return sprachBlase(box && !box.hidden && box.textContent.trim() ? box.textContent.trim() : "Heute hast du kein Zeitlimit. 🙂", "ok", 5000);
    }
    case "sagen": sprachBlase(a.text, "ok", Math.max(5000, a.text.length * 80)); return zustand.still ? undefined : sage(a.text);   /* 9.0.6: Antwort auf eine Frage */
    case "musik": case "musik_wahl": case "musik_unbekannt": case "musik_aus": case "was_laeuft":
      return lade("./sprachmusik.js").then((m) => m.musikAktion(a, { app: (zustand.alle || []).find((x) => x.id === "archiv-musik"), overlay: () => zustand.overlay, musik: zustand.player,
        oeffne: oeffneMusikSeite, zu: schliesseOverlay, ton, setzeOverlay: (o) => { zustand.overlay = o; } })).catch(protokoll("sprachmusik"));
    case "hilfe": return sprachBlase(a.hilfe, "ok", 12000);
    case "hallo": return sprachBlase("Hallo! Schön, dass du da bist! 👋", "ok", 4000);
    default: return undefined;
  }
}
/* Ist die Sprachsteuerung bereit, steht die Sprechtaste unten in der Tastenhilfe (einmal nach dem Laden, dann alle 10 min) */
async function sprechHinweis() {
  const da = await sprachBereit(true);
  const hilfe = document.getElementById("hilfe");
  let k = document.getElementById("sprech-hinweis");
  if (da && hilfe && !k) hilfe.append(k = el("span", { id: "sprech-hinweis" }, el("b", { text: "🎤 0" }), " Sprechen"));
  if (!da && k) k.remove();
}
window.addEventListener("load", () => { setTimeout(sprechHinweis, 5000); setInterval(sprechHinweis, 10 * 60 * 1000); });
studioStart((ziele) => {                                          /* v9: OK auf eine Karte der Seitenspalte */
  if (ziele[0] === "ordner-retro") return seite.oeffneOrdner("retro");
  if (ziele[0] === "diamanten") return document.getElementById("dia-marke").__ok();
  const a = ziele.map((id) => (zustand.alle || []).find((x) => x.id === id)).find(Boolean);
  return a ? oeffne(a) : hinweis("Das ist gerade ausgeschaltet.");
});

/* ------------------------------------------------------------ Status (alle 2 s) */
let restzeitStand = "";
function zeigeRestzeit(rest, budget, bonus = 0, erstDann = null) {
  const box = document.getElementById("restzeit");
  const stand = JSON.stringify([rest, budget, bonus, erstDann]);         /* 8.0.74: nur bei Änderung neu zeichnen */
  if (stand === restzeitStand && box.childElementCount) return;
  restzeitStand = stand;
  if ((rest === null || rest === undefined) && !erstDann) { box.hidden = true; return; }
  box.hidden = false;
  box.replaceChildren(...[rest === null || rest === undefined ? null :
    el("span", { text: rest <= 0 ? "Spielzeit für heute vorbei" : `Noch ${rest} ${rest === 1 ? "Minute" : "Minuten"}` },
      bonus > 0 ? el("small", { class: "rest-bonus", text: ` · +${bonus} Bonus` }) : null),
    rest === null || rest === undefined ? null :
    el("span", { class: "balken" }, el("span", { style: `width: ${budget ? Math.max(0, Math.min(100, Math.round((100 * rest) / budget))) : 100}%` })),
    /* 8.0.49: Erst-dann - das Kind sieht, dass die Spiele nach dem Lernen gehen (nicht „Zeit um“) */
    erstDann ? el("span", { class: "rest-erst", text: /lernen/.test(erstDann) ? "Erst lernen, dann spielen" : "Erst „Mein Tag“, dann spielen" }) : null].filter(Boolean));
  box.dataset.info = erstDann || "OK zeigt dein Konto";                    /* 9.0.9: im Kopf nur kurz, der ganze Satz steht unten, wenn das Feld gewählt ist */
  const zahl = rest === null || rest === undefined ? 99 : rest;
  box.classList.toggle("aus", zahl <= 0);
  box.classList.toggle("knapp", zahl > 0 && zahl <= 10);
}

/* 5.0: Wetter oben rechts (alle 5 Minuten; der Server fragt Open-Meteo höchstens alle 30 Minuten) */
async function wetterKopf() {
  const box = document.getElementById("wetter-kopf");
  let w;
  try { w = await hole("/api/wetter"); } catch (_) { return; }
  const d = w.aktiv && w.kopf ? w.daten : null;
  box.hidden = !d;
  if (!d) return;
  box.replaceChildren(bild(d.symbol, "icon wk-icon"), el("span", { class: "wk-temp", text: `${d.temp}°` }),
    el("span", { class: "wk-satz" + (d.regen.nass || d.regen.ab ? " nass" : ""), text: d.regen.text }));
}

async function statusAbfrage() {
  let s;
  try { s = await hole("/api/status"); } catch (_) { return; }
  statusVerarbeiten(s);
}

/* 8.0.147: Server-Push - der Server schickt den Status nur, wenn sich etwas geändert hat (sofort nach Änderungen, sonst
   spätestens alle 2 s geprüft). Bricht der Strom ab, verbindet EventSource von selbst neu; solange er weg ist, fragt der
   Fernseher wie früher alle 2 s (bzw. 6 s, wenn eine App läuft). */
const strom = { quelle: null, offen: false, zuletzt: 0, letzter: null };
function statusStromStarten() {
  if (!window.EventSource) return;
  try { strom.quelle = new EventSource("/api/status/strom"); } catch (e) { console.warn("[status/strom]", e); return; }
  strom.quelle.onopen = () => { strom.offen = true; };
  strom.quelle.onerror = () => { strom.offen = false; };           /* EventSource versucht es nach 3 s erneut */
  strom.quelle.onmessage = (ev) => {
    strom.offen = true; strom.zuletzt = Date.now();
    let s; try { s = JSON.parse(ev.data); } catch (e) { console.warn("[status/strom]", e); return; }
    strom.letzter = s;
    statusVerarbeiten(s);
  };
}

function statusVerarbeiten(s) {
  setzeText("version", "FERNSEHFRANZI · V" + s.version);
  window.__ffYoutubeMax = s.youtube_max || 720;            /* 8.0.19 */
  window.__ffLeistung = s.leistung || "pc";
  if (s.untertitel) setzeText("untertitel", s.untertitel);
  if ("profil" in s) profilUebernehmen(s.profil);
  gruessen(s.name);
  zeigeRestzeit(s.rest_min, s.budget_min, s.bonus_min, s.erst_dann);

  if (zustand.meldungNr !== null && s.meldung.nr !== zustand.meldungNr && s.meldung.text) {
    if (!zustand.overlay?.sagen?.(s.meldung.text)) hinweis(s.meldung.text, 6000);    /* 6.9.7: bei Franzi in der Sprechblase */
  }
  zustand.meldungNr = s.meldung.nr;
  if (zustand.tonNr !== null && s.ton_nummer !== zustand.tonNr && s.ton && Date.now() - tonZeit > 3000) {
    hinweis("Ton: " + (TON_NAMEN[s.ton] || s.ton));
  }
  zustand.tonNr = s.ton_nummer;

  /* RetroPie: Startmarke wechselt = lief seit der Anforderung (auch wenn wir es nicht gesehen haben) */
  zustand.letzteMarke = s.retropie_start;
  const warDa = zustand.retropie || (zustand.retropieAngefordert && s.retropie_start !== zustand.retropieMarke);
  if (s.running) zustand.retropie = true;
  else if (warDa) {
    zustand.retropie = false;
    zustand.retropieAngefordert = 0;
    hinweis("Willkommen zurück!");
    ladeKacheln();
  } else if (zustand.retropieAngefordert && Date.now() - zustand.retropieAngefordert > 30000) {
    zustand.retropieAngefordert = 0;
    hinweis("RetroPie ist nicht gestartet. Bitte Mama oder Papa holen.");
  }

  timerZeigen(s.timer || []);
  if (s.pause_rest > 0 && !zustand.pauseLaeuft) bewegungspause(Math.min(900, s.pause_rest));   /* 4.2.1: ohne Neuladen */

  zustand.still = Boolean(s.still);
  diamantenZeigen(s.diamanten, { leise: Boolean(s.still || s.nachtruhe || s.gesperrt || s.wecker || s.running) });
  /* 6.1: Sperrzeit und Nacht - keine Diashow; nachts statt dessen der Nachthimmel */
  zustand.sperrzeit = s.sperrzeit || null;
  zustand.nacht = Boolean(s.nachtruhe || s.still || s.sperrzeit?.nacht);
  zustand.nachthimmel = Boolean(s.nachthimmel);
  if (zustand.player?.aktuell() && (s.gesperrt || s.nachtruhe || s.sperrzeit?.nacht) && zustand.overlay?.id !== "archiv-musik") zustand.player.aus();      /* v10 */
  if (zustand.schoner && !zustand.schoner.nacht && !zustand.schoner.test && (zustand.nacht || zustand.sperrzeit || s.gesperrt)) schonerAus();
  if (zustand.nachthimmel && zustand.nachtSchwarz && !zustand.nachtSchwarz.stopp) himmelIn(zustand.nachtSchwarz);
  zeigeMeldungen(s.meldungen || []);
  /* 3.5: Glocke oben mit Zahl der neuen Nachrichten (und auf der Kachel) */
  /* 4.4: Nachrichten von Freunden in der Sperrzeit zählen nur mit (lesen erst danach) */
  /* v9 P18: zwei Zähler - Nachrichten von Menschen (Postfach) und Benachrichtigungen (Glocke) */
  const anzahl = (s.eingang?.nachrichten || 0) + (s.freunde_spaeter || 0), leise = s.eingang?.benachrichtigungen || 0;
  if (anzahl !== (zustand.meldungenAnzahl || 0)) {          /* 6.0: „2 neu“ auf der Kachel „Familie“ */
    zustand.meldungenAnzahl = anzahl;
    window.dispatchEvent(new Event("ff-post"));             /* v9: die Seitenspalte zeigt es auch */
    const k = document.querySelector('.kachel[data-id="ordner-familie"]');
    k?.querySelector(".kachel-hinweis:not(.routine)")?.remove();
    if (k && anzahl && document.body.dataset.ansicht !== "klar") k.append(el("div", { class: "kachel-hinweis", text: `${anzahl} neu` }));
  }
  const post = document.getElementById("post-marke"), glocke = document.getElementById("glocke");
  post.classList.toggle("hat-neue", anzahl > 0);
  setzeText(post.querySelector("span"), anzahl ? `${anzahl} neu` : "Post");
  glocke.classList.toggle("hat-neue", leise > 0);
  setzeText(glocke.querySelector("span"), leise ? String(leise) : "");
  if (zustand.center && (s.gesperrt || s.still || s.wecker || s.wartung?.rest_s)) centerZu();
  if (leise !== zustand.leiseAnzahl) { zustand.leiseAnzahl = leise; zustand.center?.laden?.(); }
  document.querySelector('.kachel[data-id="spiel-nachrichten"]')?.classList.toggle("hat-neue", anzahl > 0);
  if (s.wecker && ersetzt("wecker-klingelt", zustand.overlay?.id)) weckerKlingelt(s.wecker);
  routineJetzt(s);

  /* 5.3: Wartungsmodus (Ausliefern läuft) - Warnbildschirm über allem, offene Spiele und Player schließen */
  const warAn = Boolean(zustand.wartung);
  vorwarnung(s.wartung?.vorwarnung_s);
  zustand.wartung = s.wartung?.rest_s ? s.wartung : null;
  zeigeWenn("wartung", Boolean(zustand.wartung));
  if (zustand.wartung && !warAn) { if (zustand.overlay) schliesseOverlay(); if (zustand.schoner) schonerAus(); }
  if (!zustand.wartung && warAn) { hinweis("Fertig – weiter geht's! 🎉"); ladeKacheln(); }

  zustand.gesperrt = s.gesperrt;
  zeigeWenn("sperre", Boolean(s.gesperrt) && !ueberSperre(zustand.overlay?.id));
  if (s.gesperrt) setzeText("sperre-text", s.gesperrt.text);
  auszeitZeigen(s.gesperrt);
}

/* 9.3: Timer („Pizza“) - das Modul kommt erst, wenn einer läuft */
let timerModul = null;
function timerZeigen(liste) {
  const gleich = JSON.stringify(liste) === JSON.stringify(zustand.timer || []);
  if (gleich) return;
  zustand.timer = liste;
  zustand.center?.timer?.(liste);
  timerModul ||= lade("./kurzzeit.js").then((m) => m.timerAnzeige({
    offen: () => Boolean(zustand.overlay || zustand.schoner || zustand.gesperrt || zustand.nachtSchwarz), oeffnen: () => { if (!zustand.center) centerSchalten(); },
    klingelt: (karte) => {
      zustand.timerKarte = karte;
      if (!karte) return;
      centerZu();
      if (zustand.nachtSchwarz) nachtSchwarzWeg();
      if (zustand.schoner) schonerAus();
      if (zustand.overlay && !spielPausiert()) pauseTaste();
    } }));
  timerModul.then((m) => m.setze(zustand.timer)).catch((f) => { timerModul = null; protokoll("kurzzeit")(f); });
}

/* 6.9.58: Morgen-/Abend-Routine deutlich auslösen. Läuft eine Liste von Mein Tag (und ist noch nicht geschafft), leuchtet
   die Kachel, und steht der Fernseher auf der Startseite (kein Spiel, kein Player, kein Wecker), öffnet sich Mein Tag von
   selbst - zu Beginn und bei jeder Erinnerung (alle 10 Minuten), auch direkt nach dem Wecker. Je Runde nur einmal: wer
   Mein Tag schließt, wird erst bei der nächsten Erinnerung wieder geholt. Eltern schalten das je Liste ab („oeffnen“). */
const routineGeoeffnet = new Set();
const MEINTAG_RUHE_MS = 15 * 60000;
function routineJetzt(s) {
  const r = s.routine;
  /* liegt Mein Tag in einem Bereich, leuchtet der Ordner (und im Ordner die Kachel selbst) */
  const app = (zustand.alle || []).find((a) => a.id === "spiel-meintag");
  document.querySelectorAll(".kachel.routine-jetzt").forEach((k) => {
    if (!r || (k.dataset.id !== "spiel-meintag" && k.dataset.id !== `ordner-${app && bereichVon(app)}`)) {
      k.classList.remove("routine-jetzt"); k.querySelector(".kachel-hinweis.routine")?.remove();
    }
  });
  for (const kachel of document.querySelectorAll(`.kachel[data-id="spiel-meintag"]${app ? `, .kachel[data-id="ordner-${bereichVon(app)}"]` : ""}`)) {
    kachel.classList.toggle("routine-jetzt", Boolean(r));
    const alt = kachel.querySelector(".kachel-hinweis.routine");
    const text = r ? `${r.name} · ${r.offen}` : "";
    if (alt && alt.textContent !== text) alt.remove();
    if (r && (!alt || alt.textContent !== text)) kachel.append(el("div", { class: "kachel-hinweis routine" },
      el("span", { class: "hinweis-name", text: `${r.name} · ` }), el("span", { text: String(r.offen) })));      /* schmale Bereichs-Kacheln zeigen nur „noch 3“ */
  }
  if (!r || !r.oeffnen || !SPIEL_INFO["spiel-meintag"]) return;
  const runde = `${r.schluessel}-${r.runde}`;
  if (routineGeoeffnet.has(runde)) return;
  if (Date.now() - (zustand.meintagZu || 0) < MEINTAG_RUHE_MS) return;      /* 8.1: nach STOP 15 Minuten Ruhe */
  /* Sperrzeit (auch nachts) hält Mein Tag nicht auf - es kostet keine Zeit; nur Nachtruhe/Still, Spiel, Player, Auszeit */
  if (zustand.overlay || s.aktuell || s.running || zustand.gesperrt || zustand.wartung || s.nachtruhe || s.still || zustand.nachtSchwarz) return;
  routineGeoeffnet.add(runde);
  if (zustand.schoner) schonerAus();
  oeffneSpiel({ id: "spiel-meintag" });
}

/* 5.3: Vorwarnung - Countdown oben rechts (über Spielen und Playern), zählt jede Sekunde selbst weiter */
let vorwarnEnde = 0, vorwarnTimer = 0;
function vorwarnung(sekunden) {
  const box = document.getElementById("wartung-bald");
  if (!sekunden) { zeigeWenn(box, false); clearInterval(vorwarnTimer); vorwarnTimer = 0; return; }
  if (!vorwarnTimer) ton("fehler");
  vorwarnEnde = Date.now() + sekunden * 1000;
  box.hidden = false;
  const zeichne = () => {
    const rest = Math.max(0, Math.ceil((vorwarnEnde - Date.now()) / 1000));
    document.getElementById("wartung-bald-zahl").textContent = String(rest);
  };
  zeichne();
  if (!vorwarnTimer) vorwarnTimer = setInterval(zeichne, 1000);
}

/* 5.1: Auszeit - alles gesperrt, groß nur der Countdown (läuft jede Sekunde, der Status bringt alle 2 s den genauen Rest) */
let auszeitEnde = 0, auszeitTimer = 0;
function auszeitZeigen(g) {
  const uhr = document.getElementById("sperre-uhr");
  const auszeit = Boolean(g && g.auszeit && typeof g.rest_s === "number");
  document.getElementById("sperre").classList.toggle("auszeit", auszeit);
  const sym = document.getElementById("sperre-symbol"), soll = auszeit ? "⏳" : "franzi";
  if (sym.dataset.bild !== soll) {                                                              /* nicht alle 2 s neu */
    sym.dataset.bild = soll;
    sym.replaceChildren(auszeit ? el("span", { class: "sperre-auszeit" }, franzi("muede", "franzi-sperre"), el("span", { class: "fe-zeichen", text: "⏳" }))   /* 6.9.62 */
      : franzi("schlaf", "franzi-sperre"));
  }
  setzeText("sperre-klein", auszeit
    ? `Bis ${g.bis_uhr} Uhr · Mama oder Papa können sie früher beenden.` : "Mama oder Papa können ihn wieder freigeben.");
  zeigeWenn(uhr, auszeit);
  if (!auszeit) { clearInterval(auszeitTimer); auszeitTimer = 0; return; }
  auszeitEnde = Date.now() + g.rest_s * 1000;
  const zeichne = () => {
    const rest = Math.max(0, Math.round((auszeitEnde - Date.now()) / 1000));
    const h = Math.floor(rest / 3600), m = Math.floor((rest % 3600) / 60), sek = rest % 60;
    uhr.textContent = (h ? `${h}:${String(m).padStart(2, "0")}` : String(m)) + ":" + String(sek).padStart(2, "0");
  };
  zeichne();
  if (!auszeitTimer) auszeitTimer = setInterval(zeichne, 1000);
}

/* ------------------------------------------------------------ Diashow (3.1 Zeichnungen, 4.4 Fotoalbum)
   6.8.7: startet nur noch von Hand („▶ Diashow jetzt“ im Fotoalbum) - die automatische Diashow nach 5 Minuten hat den Pi 3
   auf 60 °C gebracht. Sparsam: jedes Bild wird einmal auf Bildschirmgröße verkleinert (createImageBitmap) und auf eine
   von zwei Leinwänden gemalt, der Wechsel ist eine einzige Überblendung (opacity) alle 10 s, dazwischen ruht alles.
   Das nächste Bild wird vorher vorbereitet, alte Bilder werden freigegeben. Nachts kommt weiter der Nachthimmel. */
const DIA_TAKT_MS = 10000;
function auswahlUrl(id) {
  const [art, ...rest] = id.split(":"), wert = rest.join(":");
  if (art === "ordner") return "/api/fotoalbum/bild?pfad=" + encodeURIComponent(wert);
  return (art === "album" ? "/album/" : "/zeichnung/") + encodeURIComponent(wert);
}
const NACHTHIMMEL_NACH_MS = 60 * 1000;
function bildElement(url) {
  return new Promise((ja, nein) => { const img = new Image(); img.onload = () => ja(img); img.onerror = nein; img.src = url; });
}
async function bildFuerSchirm(url, breite, hoehe) {
  const blob = await (await fetch(url)).blob();
  const roh = await createImageBitmap(blob).catch(() => bildElement(url).then((img) => createImageBitmap(img)));
  const faktor = Math.min(1, breite / roh.width, hoehe / roh.height);
  if (faktor >= 1) return roh;
  const klein = await createImageBitmap(roh, { resizeWidth: Math.round(roh.width * faktor), resizeHeight: Math.round(roh.height * faktor),
                                               resizeQuality: "medium" });
  roh.close();
  return klein;
}
async function schonerPruefen(sofort = false) {
  if (ANSICHT || zustand.schoner || zustand.overlay || zustand.center || zustand.gesperrt?.auszeit || zustand.wartung || zustand.nachtSchwarz) return;
  /* 6.1: In Sperrzeiten keine Diashow (stört beim Schlafen); nachts nach einer Minute der dunkle Nachthimmel */
  if (zustand.nacht || zustand.sperrzeit || zustand.gesperrt) {
    if (zustand.nacht && Date.now() - zustand.letzteTaste >= NACHTHIMMEL_NACH_MS) nachthimmelSchoner();
    return;
  }
  if (!sofort) {                                         /* 6.8.7: keine automatische Diashow mehr - 6.9.47: Franzi + Uhr */
    const min = zustand.bildschirm?.schoner_min ?? 5;
    if (min > 0 && Date.now() - zustand.letzteTaste >= min * 60 * 1000) {
      const art = zustand.bildschirm?.schoner_art || "bautrupp";                      /* v10: Wahl der Eltern */
      if (art === "fotos") return diaSchoner();
      if (art === "bautrupp" && franziZuSehen()) return bautruppSchoner();
      franziSchoner();
    }
    return;
  }
  return diaSchoner();
}
/* v10: lebendiger Hintergrund nur in der Stufe „Hoch“; der Pi 3 lädt die Datei nicht einmal */
async function lebendigStellen() {
  const an = document.documentElement.dataset.animation === "hoch";
  if (an === Boolean(zustand.lebendig)) return;
  if (!an) { zustand.lebendig(); zustand.lebendig = null; return; }
  zustand.lebendig = () => { };
  try {
    const { lebendig } = await lade("./lebendig.js");
    if (document.documentElement.dataset.animation === "hoch") zustand.lebendig = lebendig(() => Boolean(zustand.overlay || zustand.schoner || !document.querySelector("#sperre")?.hidden));
    else zustand.lebendig = null;
  } catch (_) { /* dann bleibt das Bild ruhig */ }
}
async function diaSchoner() {
  let bilder = [];
  try {
    const fa = await hole("/api/fotoalbum").catch(() => null);
    if (fa?.erlaubt && fa.auswahl.length) bilder = fa.auswahl.map((id) => auswahlUrl(id));
    else bilder = (await hole("/api/zeichnungen")).zeichnungen.map((z_) => z_.url);
  } catch (_) { return; }
  if (zustand.schoner || zustand.overlay) return;
  const box = el("div", { id: "schoner" });
  const B = Math.min(1280, innerWidth), H = Math.min(720, innerHeight);
  const leinwand = [0, 1].map(() => el("canvas", { class: "dia-bild", width: B, height: H }));
  const uhr = el("div", { class: "schoner-uhr" });
  box.append(...leinwand, uhr);
  if (!bilder.length) box.append(el("div", { class: "schoner-leer", text: "Noch keine Bilder – such dir im Fotoalbum welche aus (⭐)." }));
  document.body.append(box);
  let i = 0, vorn = 0, naechstes = null, aus = false, diaMini = null;
  const vorbereiten = () => {
    if (!bilder.length) return null;
    const url = bilder[i++ % bilder.length];
    return bildFuerSchirm(url, B, H).catch(() => null);
  };
  const zeigen = async () => {
    const jetzt = new Date();
    uhr.replaceChildren(el("b", { text: jetzt.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) }),
      el("small", { text: jetzt.toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" }) }));
    const bild = await (naechstes || vorbereiten());
    if (aus) { bild?.close?.(); return; }
    if (bild) {
      const hinten = leinwand[1 - vorn], g = hinten.getContext("2d");
      g.fillStyle = "#000"; g.fillRect(0, 0, B, H);
      /* 6.9.22: Ränder mit demselben Foto füllen - unscharf und dunkel. Unschärfe billig über ein winziges Zwischenbild
         (der Browser vergrößert weich) - geht auch auf dem Pi 3, einmal je Bild */
      if (bild.width < B - 4 || bild.height < H - 4) {
        const mini = diaMini || (diaMini = document.createElement("canvas"));
        mini.width = 32; mini.height = Math.max(1, Math.round(32 * H / B));
        const m = mini.getContext("2d"), f = Math.max(mini.width / bild.width, mini.height / bild.height);
        m.drawImage(bild, (mini.width - bild.width * f) / 2, (mini.height - bild.height * f) / 2, bild.width * f, bild.height * f);
        g.imageSmoothingQuality = "low"; g.drawImage(mini, 0, 0, B, H);
        g.fillStyle = "rgba(0,0,0,.55)"; g.fillRect(0, 0, B, H);
        g.save(); g.shadowColor = "rgba(0,0,0,.6)"; g.shadowBlur = 40; g.fillStyle = "#000";
        g.fillRect(Math.round((B - bild.width) / 2), Math.round((H - bild.height) / 2), bild.width, bild.height); g.restore();
      }
      g.drawImage(bild, Math.round((B - bild.width) / 2), Math.round((H - bild.height) / 2));
      hinten.dataset.zoom = String((i % 4));                         /* Stufe „hoch“: Richtung des langsamen Zooms */
      bild.close?.();
      hinten.classList.add("an"); leinwand[vorn].classList.remove("an");
      vorn = 1 - vorn;
    }
    naechstes = bilder.length > 1 ? vorbereiten() : null;          /* das nächste schon jetzt, in Ruhe */
  };
  zeigen();
  zustand.schoner = { box, timer: setInterval(zeigen, DIA_TAKT_MS), stopp: () => {
    aus = true; naechstes?.then((b) => b?.close?.());
    for (const c of [...leinwand, diaMini]) if (c) c.width = c.height = 0;                 /* 9.3: Grafikspeicher sofort frei */
  } };
}

/* 6.9.47: Bildschirmschoner tagsüber - ruhig: große Uhr, Franzi döst (später schläft sie). Alle 30 s wandert alles sanft
   an eine andere Stelle (schont den Fernseher vor Einbrennen), sonst bewegt sich nichts - kaum Last für den Pi 3. */
async function bautruppSchoner(test = false) {
  const box = el("div", { id: "schoner", class: "bautrupp" });
  document.body.append(box);
  const s = zustand.schoner = { box, timer: 0, test };
  try { const { bautrupp } = await lade("./bautrupp.js"); if (zustand.schoner === s) s.stopp = bautrupp(box); }
  catch (_) { if (zustand.schoner === s) { schonerAus(); franziSchoner(test); } }
}
function franziSchoner(test = false) {
  const box = el("div", { id: "schoner", class: "franzi-schoner" });
  const wandern = el("div", { class: "fs-wandern" });
  const figur = el("div", { class: "fs-franzi" }, franzi("muede", "fs-figur"));
  const uhr = el("div", { class: "schoner-uhr fs-uhr" });
  wandern.append(figur, uhr);
  box.append(funkeln(), wandern);
  document.body.append(box);
  const seit = Date.now();
  const takt = () => {
    const jetzt = new Date();
    uhr.replaceChildren(el("b", { text: jetzt.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) }),
      el("small", { text: jetzt.toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" }) }));
    if (Date.now() - seit > 2 * 60 * 1000 && !figur.dataset.schlaeft) { figur.dataset.schlaeft = "1"; figur.replaceChildren(franzi("schlaf", "fs-figur")); }
    const x = Math.round((Math.random() - 0.5) * 36), y = Math.round((Math.random() - 0.5) * 30);
    wandern.style.transform = `translate(${x}vw, ${y}vh)`;
  };
  takt();
  zustand.schoner = { box, timer: setInterval(takt, 30000), test };   /* 8.0.167: Test der Eltern bleibt auch nachts */
}

function schonerAus() {
  clearInterval(zustand.schoner.timer);
  zustand.schoner.stopp?.();
  zustand.schoner.box.remove();
  zustand.schoner = null;
}

/* 6.1: Nachthimmel als „Schoner“ in der Nacht - sehr dunkel, eine Taste beendet ihn */
function himmelIn(box) {
  box.stopp = nachtBild(box);
  return box.stopp;
}
function nachthimmelSchoner() {
  const box = el("div", { id: "schoner", class: "nacht" });
  document.body.append(box);
  zustand.schoner = { box, timer: 0, nacht: true, stopp: himmelIn(box) };
}

/* ------------------------------------------------------------ Bewegungspause (3.1) */
/* 4.2.1: Die Pause legt sich ÜBER das, was gerade offen ist (YouTube, Video, Hörbuch, Spiel), und hält nur an. Danach
   geht es an derselben Stelle weiter. Vorher wurde die Startseite neu geladen und der Film begann von vorn. */
function medienAnhalten(offen) {
  const liefen = [...document.querySelectorAll("video, audio")].filter((m) => !m.paused);
  liefen.forEach((m) => m.pause());
  try { offen?.anhalten?.(); } catch (_) { /* weiter */ }
  return () => {
    liefen.forEach((m) => m.play().catch(() => {}));
    try { offen?.fortsetzen?.(); } catch (_) { /* weiter */ }
  };
}

function bewegungspause(sekunden) {
  if (zustand.pauseLaeuft) return;
  zustand.pauseLaeuft = true;
  const vorher = zustand.overlay?.id === "pause" ? null : zustand.overlay;
  const weiter = medienAnhalten(vorher);
  const box = el("section", { class: "overlay pause-ebene", style: "align-items:center;justify-content:center;gap:4vh;text-align:center;z-index:50" });
  const zahl = el("div", { class: "witz", style: "font-size:clamp(70px,12vw,170px)" });
  const uebungen = ["Hampelmann! 🤸", "Auf einem Bein stehen 🦩", "Arme kreisen 🌀", "Hüpfen wie ein Frosch 🐸", "Strecken bis zur Decke 🙆"];
  const uebung = el("div", { class: "witz" });
  box.append(el("div", { class: "punkte", text: "Bewegungspause" }), uebung, zahl);
  if (vorher) box.append(el("div", { class: "hilfe", text: "Danach geht es genau hier weiter." }));
  document.getElementById("overlay-wurzel").append(box);     /* anhängen, nicht ersetzen: der Player bleibt, wie er ist */
  let rest = sekunden;
  const ende = () => {
    clearInterval(timer);
    box.remove();
    zustand.pauseLaeuft = false;
    zustand.overlay = vorher;
    weiter();
    hinweis(vorher ? "Super gemacht! Weiter geht's 🎉" : "Super gemacht! 🎉");
    ton("sieg");
  };
  const tick = () => {
    zahl.textContent = `${Math.floor(rest / 60)}:${String(rest % 60).padStart(2, "0")}`;
    uebung.textContent = uebungen[Math.floor((sekunden - rest) / 20) % uebungen.length];
    if (rest-- <= 0) ende();
  };
  const timer = setInterval(tick, 1000);
  tick();
  zustand.overlay = { id: "pause", taste: () => true,
                      /* wird die Pause von außen beendet (Elternbereich, Zur Startseite), schließt das Darunter mit */
                      schliesse: () => { clearInterval(timer); zustand.pauseLaeuft = false;
                                         try { vorher?.schliesse?.(); } catch (_) { /* weiter */ } } };
}

/* ------------------------------------------------------------ Los */
function hashPruefen() {
  if (location.hash === "#eltern") oeffneEltern();
  const gn = location.hash.match(/^#gute-nacht(-auto)?$/);
  if (gn) { history.replaceState(null, "", location.pathname); guteNachtOeffnen(Boolean(gn[1])); }
  if (location.hash === "#bildrand") { history.replaceState(null, "", location.pathname); bildrandPruefen(); }   /* 8.0.200 */
  if (location.hash === "#schoner") { history.replaceState(null, "", location.pathname); setTimeout(() => ((zustand.bildschirm?.schoner_art || "bautrupp") === "bautrupp" && franziZuSehen() ? bautruppSchoner(true) : franziSchoner(true)), 800); }   /* 8.0.42: Test-Seite */
  if (location.hash === "#nachtbitte") { history.replaceState(null, "", location.pathname); nachtBitte(); }   /* 9.0.11 */
  if (location.hash === "#nacht") { history.replaceState(null, "", location.pathname); nachtFrage(); }
  const sonne = location.hash.match(/^#sonne-(\d+)(?:-(huegel|ostsee|wald))?$/);
  if (sonne) { history.replaceState(null, "", location.pathname); sonnenaufgang(Math.min(60, Math.max(1, +sonne[1])), sonne[2] || "huegel"); }
  if (location.hash === "#wecker") { history.replaceState(null, "", location.pathname); statusAbfrage(); }   /* Status bringt den Wecker */
  if (location.hash === "#zurueck") { history.replaceState(null, "", location.pathname); hinweis("Willkommen zurück!"); }   /* 4.1: nach dem Retro-Spiel */
  const pause = location.hash.match(/^#pause-(\d+)$/);
  if (pause) { history.replaceState(null, "", location.pathname); bewegungspause(Math.min(900, +pause[1])); }
  /* 6.9.8: ein Spiel direkt öffnen (#spiel-franzi) - der Server prüft beim Start, ob es gerade erlaubt ist */
  const spiel = location.hash.match(/^#(spiel-[a-z]+)(?:\/([a-z-]+))?$/);                     /* 8.1: #spiel-musikstudio/songbuch */
  if (spiel && SPIEL_INFO[spiel[1]]) { history.replaceState(null, "", location.pathname); oeffneSpiel({ id: spiel[1] }, spiel[2] || ""); }
}

/* 6.4: was Franzi trägt (aus „Mein Tag“) - danach den Kopf neu zeichnen */
export async function franziAnziehen() {
  try { setzeFranzi((await hole("/api/meintag")).franzi); } catch (_) { return; }
  kopfFranzi();
}

/* 6.9.32: Franzi oben im Kopf passt zur Tageszeit (nachts schläft sie, früh staunt sie). Ist Franzi als Haustier an,
   zeigt sie ihre echte Stimmung und Kleidung. Abfrage nur alle 15 Minuten. */
const KOPF_GESICHT = { muede: "muede", schlaefrig: "schlaf", vertraeumt: "schlaf", hungrig: "traurig", gelangweilt: "traurig", schmutzig: "traurig",   /* 8.0.38 */
                       anhaenglich: "verliebt", trotzig: "grummelig", genervt: "genervt", grummelig: "grummelig",
                       stolz: "jubel", neugierig: "froh", gestresst: "schwindelig", krank: "muede", aufgedreht: "frech",   /* 8.0.27 */
                       verschlafen: "muede", kuschelig: "verliebt", bockig: "grummelig", traurig: "traurig" };   /* 8.0.36, 8.0.205 */
const WETTER_GESICHT = { sonne: "jubel", schnee: "staunen", regen: "muede", kalt: "grummelig" };
if (typeof window !== "undefined" && !window.__ffKopf) window.__ffKopf = setInterval(() => { if (!document.hidden && !zustand.overlay) kopfFranzi(); }, 30000);
/* 8.0.78: Was Franzi gerade braucht - für die Franzi-Kachel auf „Zuhause“ (Text ohne Emoji, ruhiges Bild) */
const FRANZI_BRAUCHT = { hungrig: "hat Hunger", schmutzig: "möchte baden", gelangweilt: "langweilt sich", muede: "ist müde",
                         schlaefrig: "ist müde", verschlafen: "ist noch müde", gestresst: "braucht Ruhe", krank: "ist krank", genervt: "braucht Ruhe",
                         grummelig: "ist grummelig", trotzig: "ist trotzig", stolz: "ist stolz", kuschelig: "will kuscheln",
                         bockig: "hat keine Lust", traurig: "ist traurig", aufgedreht: "ist aufgedreht", anhaenglich: "hat dich lieb" };   /* 8.0.205 */
function franziZusatz() {
  const f = zustand.franziLage;
  if (!f?.aktiv) return "Dein Haustier";
  if (f.schule?.jetzt) return "ist in der Schule";                    /* 8.0.234 */
  if (f.schule?.hausaufgabe) return "braucht dich kurz";
  if (FRANZI_BRAUCHT[f.stimmung]) return FRANZI_BRAUCHT[f.stimmung];
  if (f.wunsch?.item) return "hat einen Wunsch";
  return "hat gute Laune";
}
function franziGesicht() {
  const f = zustand.franziLage, stunde = new Date().getHours();
  if (stunde >= 21 || stunde < 6) return "schlaf";
  return (f?.aktiv && (KOPF_GESICHT[f.stimmung] || (f.lob ? "verliebt" : ""))) || "froh";
}
function franziKachelAktualisieren() {
  const k = document.querySelector('.zeile-kacheln.lieblinge .kachel[data-id="spiel-franzi"]');
  if (!k) return;
  setzeText(k.querySelector(".zusatz"), franziZusatz());
  const bildBox = k.querySelector(".franzi-symbol"), gesicht = franziGesicht();
  if (bildBox && bildBox.dataset.gesicht !== gesicht) { bildBox.dataset.gesicht = gesicht; bildBox.replaceChildren(franzi(gesicht, "", null)); }
}

async function kopfFranzi() {
  const stunde = new Date().getHours();
  let gesicht = stunde >= 21 || stunde < 6 ? "schlaf" : stunde < 8 ? "muede" : "froh", sachen = null, f = null;
  try {
    f = await hole("/api/franzi");
    zustand.franziLage = f;                                       /* 8.0.78: für die Franzi-Kachel */
    setzeFranziLaune(f?.aktiv && !f.abenteuer && !f.schule?.jetzt ? f.laune : null);   /* 8.0.205: Laune gilt für jede Franzi */
    franziKachelAktualisieren();
    /* 6.9.59: Reihenfolge - Schlafenszeit, Lob (Stern in den letzten 45 Min. = Herzaugen), was Franzi braucht, Wetter, Uhrzeit */
    if (f?.aktiv && !f.abenteuer && !f.schule?.jetzt) {
      sachen = { ...kleidungZuSachen(f.angezogen) };
      setzeFranzi(sachen);                                        /* 8.0.94: auch Schoner, Mein Tag, Weckbild tragen das */
      if (gesicht !== "schlaf") gesicht = f.laune ? KOPF_GESICHT[f.laune] || "froh"
        : f.lob ? "verliebt" : KOPF_GESICHT[f.stimmung] || WETTER_GESICHT[f.wetter] || gesicht;
    }
  } catch (_) { /* dann eben nach der Uhr */ }
  /* 6.9.61: Franzi sagt etwas - alle paar Minuten für ein paar Sekunden (nur auf der Startseite, nicht nachts) */
  const neu = spruchFaellig(f, gesicht);
  if (neu) spruchJetzt = { ...neu, bis: Date.now() + SPRUCH_SICHTBAR_MS };
  const blase = spruchJetzt && Date.now() < spruchJetzt.bis && gesicht !== "schlaf" ? spruchJetzt : null;
  if (blase) gesicht = blase.gesicht || gesicht;
  const kopf = document.getElementById("franzi-kopf");
  const bildStand = JSON.stringify([gesicht, sachen, blase?.text || "", f?.laune || ""]);       /* v9: nur neu zeichnen, wenn sie anders aussieht */
  if (kopf && kopf.dataset.stand === bildStand && !neu) return;
  if (kopf) kopf.dataset.stand = bildStand;
  kopf?.replaceChildren(franzi(gesicht, "", sachen && Object.keys(sachen).length ? sachen : null),
    ...(blase ? [el("div", { class: "kopf-blase" + (neu ? "" : " ruhig"), text: blase.text })] : []));
  if (blase) { clearTimeout(kopfFranzi.blaseWeg); kopfFranzi.blaseWeg = setTimeout(() => kopf?.querySelector(".kopf-blase")?.remove(), blase.bis - Date.now()); }
}
/* 8.0.39: Franzi aus, Kachel ausgeblendet oder auf Reise = überall unsichtbar (html[data-franzi="aus"] in start.css).
   Ab Start versteckt, bis der Server Bescheid gibt; danach jede Minute nachfragen. */
async function franziSichtbarPruefen() {
  let neu;
  try { neu = (await hole("/api/franzi/sichtbar")).sichtbar ? "an" : "aus"; } catch (_) { return; /* bleibt */ }
  const vorher = document.documentElement.dataset.franzi;
  document.documentElement.dataset.franzi = neu;
  /* 8.0.78: Franzi-Kachel auf „Zuhause“ erscheint/verschwindet sofort (nicht erst beim Nachladen jede Minute) */
  if (vorher !== neu && zustand.alle && !zustand.overlay && (!zustand.ordner || seite.inWelt())) baueSeite(seite.fokusId());
}
const franziZuSehen = () => document.documentElement.dataset.franzi === "an";
if (typeof window !== "undefined" && !window.__ffSichtbar) window.__ffSichtbar = setInterval(() => { if (!document.hidden) franziSichtbarPruefen(); }, 60000);
let spruchJetzt = null;
const SPRUCH_ABSTAND_MS = 3 * 60 * 1000, SPRUCH_SICHTBAR_MS = 12000;
let spruchZuletzt = Date.now() - SPRUCH_ABSTAND_MS + 20000;      /* erster Satz kurz nach dem Start */
function spruchFaellig(f, gesicht) {
  if (!f?.spruch?.text || gesicht === "schlaf" || zustand.overlay || zustand.schoner || document.hidden) return null;
  if (!document.getElementById("franzi-kopf")?.getClientRects().length) return null;       /* v9: ihr Kopf ist gar nicht da */
  if (zustand.meldungen || document.querySelector("#hinweis.zeigen, #sprach-blase.zeigen")) return null;   /* 8.1: nur eine Blase */
  if (Date.now() - spruchZuletzt < SPRUCH_ABSTAND_MS) return null;
  spruchZuletzt = Date.now();
  return f.spruch;
}

/* 6.9.40: Hintergrundmusik (Eltern: Aussehen → Klänge) - auf der Startseite oder in Franzis Zimmer, in Schleife.
   Nur, wenn nichts anderes läuft (kein Spiel, kein Video, keine Sperre, Seite sichtbar). Ab Werk aus. */
let musikSpieler = null, musikKlang = "";
function musikPruefen() {
  const m = zustand.player?.aktuell() ? {} : zustand.musik || {};                      /* v10: nie zwei Musiken zugleich */
  const ov = zustand.overlay;
  const ort = document.hidden || zustand.schoner || !document.getElementById("sperre")?.hidden || !document.getElementById("wartung")?.hidden ? null
    : !ov ? "start" : null;                                        /* 6.9.50: im Zimmer spielt die Musikbox */
  const wahl = ort && m[ort];
  if (!wahl) { if (musikSpieler && !musikSpieler.paused) musikSpieler.pause(); return; }
  if (!musikSpieler || musikKlang !== wahl.klang) {
    musikSpieler?.pause();
    musikSpieler = new Audio("/api/klang?id=" + encodeURIComponent(wahl.klang));
    musikSpieler.loop = true;
    musikKlang = wahl.klang;
  }
  musikSpieler.volume = Math.max(0, Math.min(1, (wahl.laut ?? 30) / 100));
  if (musikSpieler.paused) musikSpieler.play().catch(() => { /* Autoplay verweigert: beim nächsten Mal */ });
}

async function start() {
  profilErwarten();
  franziSichtbarPruefen();
  /* 6.0: feste Symbole der Seite als 3D-Bilder */
  document.querySelectorAll("#wartung .gross, #sperre .gross").forEach((g) => g.replaceChildren(bild(g.textContent.trim())));
  document.getElementById("franzi-kopf").replaceChildren(franzi("hallo"));    /* 6.0: Maskottchen winkt zur Begrüßung (6.9.45: danach Arme unten) */
  /* fehlt ein Bild (Karte voll, Datei weg), bleibt der Platz leer statt mit dem Zeichen für „kaputt“ */
  document.querySelector("main").addEventListener("error", (e) => { if (e.target.tagName === "IMG") e.target.style.visibility = "hidden"; }, true);
  kopfBauen();
  uhrStellen();
  document.getElementById("sperre")?.prepend(funkeln());            /* 8.0.31: Sterne auch bei Sperre/Auszeit */
  /* 8.0.19: Ist ein Overlay (App, Spiel, Video) offen, ruht die Startseite dahinter: kein Sternenhimmel, keine Franzi-
     Bewegung, die Reihen sind unsichtbar - die volle Leistung gehört der App. */
  new MutationObserver(() => {
    const offen = document.getElementById("overlay-wurzel").childElementCount > 0;
    if (offen) document.documentElement.dataset.app = "1"; else delete document.documentElement.dataset.app;
  }).observe(document.getElementById("overlay-wurzel"), { childList: true });
  const uhrTakt = () => { uhrStellen(); lichtStellen(zustand.gestaltung?.design?.eigen, zustand.gestaltung?.design?.abend_ab); setTimeout(uhrTakt, 60050 - (Date.now() % 60000)); };   /* v9: einmal je Minute, genau beim Wechsel */
  uhrTakt();
  if (!ANSICHT) silvesterStarten(() => ({ offen: Boolean(zustand.overlay), schoner: zustand.schoner && !zustand.schoner.test, gesperrt: !document.getElementById("sperre").hidden,
    auszeit: Boolean(zustand.gesperrt?.auszeit), schwarz: Boolean(zustand.nachtSchwarz || zustand.schoner?.nacht || zustand.still), wartung: !document.getElementById("wartung").hidden }));
  setInterval(musikPruefen, 2000);                                  /* 6.9.40: billig, nur ein Vergleich */
  if (!ANSICHT) nachtwacheStarten();                                              /* 8.0.123: Lärm, während Franzi schläft (fragt alle 5 min) */
  document.addEventListener("visibilitychange", musikPruefen);
  gruessen("");
  while (!(await ladeKacheln())) await pause(2000);
  startbildWeg();
  if (auswahlNoetig() && !location.hash) oeffneWerSchaut();
  window.FernsehFranzi.startMs = Math.round(performance.now());   /* 8.0.73: Zeit bis zu den ersten Kacheln (Leistung messen) */
  setTimeout(vorladen, 10000);
  franziAnziehen();
  setTimeout(kopfFranzi, 5000);                                    /* 6.9.45: nach dem Winken Arme runter (Stimmung/Tageszeit) */
  setInterval(kopfFranzi, 15 * 60 * 1000);
  await statusAbfrage();
  let statusZaehler = 0;                                           /* 8.0.19: läuft eine App, nur alle 6 s */
  if (!ANSICHT) statusStromStarten();                              /* 8.0.147: Server-Push */
  setInterval(() => {
    if (document.hidden || (document.documentElement.dataset.app && ++statusZaehler % 3 !== 0)) return;
    /* Strom offen: den letzten Status lokal erneut anwenden (ohne Netz) - Dinge wie „Mein Tag öffnen, sobald nichts mehr
       offen ist“ hängen am Zustand des Fernsehers und reagieren so weiter im gewohnten Takt */
    if (strom.offen && strom.letzter) statusVerarbeiten(strom.letzter);
    else statusAbfrage();
  }, 2000);
  setInterval(() => { if (!document.hidden && !zustand.overlay) ladeKacheln(); }, 60000);
  wetterKopf();
  setInterval(() => { if (!document.hidden) wetterKopf(); }, 5 * 60 * 1000);
  window.addEventListener("hashchange", hashPruefen);
  hashPruefen();
  if (auswahlNoetig() && !zustand.overlay) oeffneWerSchaut();
  setInterval(schonerPruefen, 30000);
}

window.FernsehFranzi = { zustand, ladeKacheln, oeffneEltern, oeffneApp: (id) => { const a = (zustand.alle || []).find((x) => x.id === id); if (a) oeffne(a); return Boolean(a); }, zeige: seite.zeigeKachel, zuhause };   // für Tests und Fehlersuche
start();

/* 8.0.200: Prüfbild für den Bildrand-Ausgleich - Rahmen genau am Bildschirmrand, Pfeile in den Ecken. Schneidet der
   Fernseher etwas ab (Overscan), fehlen Teile der Pfeile; dann im Elternbereich den Bildrand erhöhen. */
function bildrandPruefen() {
  document.getElementById("ff-bildrand")?.remove();
  const ecke = (cls) => el("b", { class: `ff-br-ecke ${cls}` });         /* Winkel per CSS (Pfeil-Zeichen fehlen in der Schrift) */
  const box = el("div", { id: "ff-bildrand", class: "ff-bildrand" },
    ecke("lo"), ecke("ro"), ecke("lu"), ecke("ru"),
    el("div", { class: "ff-br-text" },
      el("strong", { text: "Prüfbild: Bildrand" }),
      el("p", { text: "Siehst du den weißen Rahmen und alle vier gelben Ecken ganz?" }),
      el("p", { text: "Fehlt ein Stück, im Elternbereich unter Gerät → Bildschirm den Bildrand-Ausgleich erhöhen." }),
      el("small", { text: "Eine Taste drücken zum Schließen." })));
  document.body.append(box);
  const zu = () => { box.remove(); removeEventListener("keydown", zu, true); };
  setTimeout(() => addEventListener("keydown", zu, true), 400);
  setTimeout(zu, 60000);
}
