/* FernsehFranzi 8.1 - 📖 Songbuch: das frühere Song-Archiv der Musik-Akademie, jetzt im Bass-Abenteuer (und im Studio).
 *
 *   🔎 Tabs & Akkorde suchen   Bildschirm-Tastatur → Suche auf ultimate-guitar.com im Kiosk-Browser
 *   🎵 Songs der Eltern        je Song: 📄 Tabs & Noten · 🥁 Backing Track · 🎬 Erklärvideo (nur, wo YouTube flüssig läuft)
 *   📺 / 🥁 Plex-Bibliotheken  Bass-Unterricht und Backing Tracks, wenn die Eltern sie eingetragen haben
 * Die Seiten öffnet der Server (nur Adressen der Eltern, die Suche nur auf ultimate-guitar.com). Sie zählen wie das
 * Bass-Abenteuer; „Zurück“ führt wieder hierher (#spiel-musikstudio/songbuch bzw. #spiel-bassabenteuer/songbuch).
 * Daten: GET /api/bass (songs, bibliotheken), POST /api/bass/oeffne, /api/bass/bibliothek, /api/musik/suche. */
import { el, protokoll } from "../gemeinsam.js";
import { ton } from "./kern.js";
import { kartenMenue } from "./musik-karten.js";

const ARTEN = { tab: ["📄", "Tabs & Noten", "Zum Mitspielen"], backing: ["🥁", "Backing Track", "Die Band spielt, du spielst Bass"],
                video: ["🎬", "Erklärvideo", "Jemand zeigt dir, wie es geht"] };
const ART_REIHE = ["tab", "backing", "video"];
const BIBLIOTHEKEN = { unterricht: ["📺", "Bass-Unterricht", "Videos in Plex"], backing: ["🥁", "Backing Tracks", "Zum Mitspielen in Plex"] };
const TASTATUR = ["QWERTZUIOPÜ", "ASDFGHJKLÖÄ", "YXCVBNM-' ⌫", "1234567890"];

/** k: {api, inhalt, hilfe, seite(gesicht, satz, ...knoten), modus(m), zurueck()} - Rückgabe nichts; setzt den Modus selbst. */
export async function songbuch(k, gewaehlt = 0) {
  let d = { songs: [], bibliotheken: [] };
  try { d = await k.api.hole("/api/bass"); } catch (e) { protokoll("/api/bass")(e); }
  if (!k.offen()) return;
  const karten = [{ symbol: "🔎", titel: "Tabs & Akkorde suchen", unter: "Jeden Song finden", aktion: () => suche(k) }];
  for (const song of d.songs || []) {
    if (!song.arten.length) continue;
    karten.push({ symbol: "🎸", titel: song.titel, unter: ART_REIHE.filter((a) => song.arten.includes(a)).map((a) => ARTEN[a][1]).join(" · "),
                  aktion: () => songSeite(k, song, karten.length) });
  }
  for (const art of d.bibliotheken || []) {
    if (!BIBLIOTHEKEN[art]) continue;
    const [symbol, titel, unter] = BIBLIOTHEKEN[art];
    karten.push({ symbol, titel, unter, aktion: () => oeffnen(k, "/api/bass/bibliothek", { art }) });
  }
  const eigene = karten.length > 1;
  k.seite("froh", eigene ? "Das ist dein Songbuch! Such dir einen Song aus – ich öffne die Tabs für dich."
    : "Das ist dein Songbuch! Such nach einem Song, dann zeige ich dir die Tabs.",
  ...(eigene ? [] : [el("p", { class: "leise ba-songbuch-tipp", text: "Mama oder Papa können dir Lieblingssongs mit Tabs und Videos eintragen." })]));
  const spalte = k.inhalt.querySelector(".ba-seite");
  const m = kartenMenue(spalte, karten, Math.min(gewaehlt, karten.length - 1));
  m.knoepfe[0]?.parentElement.classList.add("ba-vier", "ba-songbuch");
  m.unter = true;
  m.zurueck = k.zurueck;
  k.hilfe.textContent = "Pfeile wählen · OK öffnen · STOP zurück";
  k.modus(m);
}

function songSeite(k, song, nr) {
  const karten = ART_REIHE.filter((a) => song.arten.includes(a)).map((a) => {
    const [symbol, titel, unter] = ARTEN[a];
    return { symbol, titel, unter, aktion: () => oeffnen(k, "/api/bass/oeffne", { nr: song.nr, art: a }) };
  });
  k.seite("froh", `🎵 ${song.titel} – was brauchst du?`);
  const m = kartenMenue(k.inhalt.querySelector(".ba-seite"), karten);
  m.unter = true;
  m.zurueck = () => songbuch(k, nr - 1);
  k.hilfe.textContent = "Pfeile wählen · OK öffnen · STOP zurück";
  k.modus(m);
}

async function oeffnen(k, pfad, daten) {
  try { k.api.hinweis((await k.api.sende(pfad, daten)).meldung || "Öffnet …"); ton("ok"); }
  catch (e) { k.api.hinweis(e.message); ton("fehler"); }
}

/* Bildschirm-Tastatur: Pfeile wählen einen Buchstaben, OK tippt, „Suchen“ öffnet die Ergebnisse */
function suche(k) {
  let text = "", zeile = 0, spalte = 0;
  const feld = el("div", { class: "such-feld" });
  const tasten = el("div", { class: "such-tastatur" });
  const zeige = () => {
    feld.textContent = text || "Song oder Band …";
    feld.classList.toggle("leer", !text);
    const reihen = TASTATUR.map((r, z) => el("div", { class: "such-reihe" }, ...[...r].map((c, s) =>
      el("span", { class: z === zeile && s === spalte ? "gewaehlt" : "", text: c === " " ? "␣" : c }))));
    reihen.push(el("div", { class: "such-reihe" }, el("span", { class: "breit" + (zeile === TASTATUR.length ? " gewaehlt" : ""), text: "🔎 Suchen" })));
    tasten.replaceChildren(...reihen);
  };
  k.seite("froh", "Welchen Song suchst du? Tipp den Namen ein.", el("div", { class: "such-ansicht" }, feld, tasten));
  k.hilfe.textContent = "Pfeile Buchstabe · OK tippen · „Suchen“ öffnet die Tabs · STOP zurück";
  zeige();
  const tippe = () => {
    if (zeile === TASTATUR.length) {
      if (text.trim().length < 2) { k.api.hinweis("Bitte mindestens zwei Buchstaben."); ton("fehler"); return; }
      oeffnen(k, "/api/musik/suche", { text: text.trim() });
      return;
    }
    const c = TASTATUR[zeile][spalte];
    if (c === "⌫") text = text.slice(0, -1); else if (text.length < 40) text += c.toLowerCase();
    ton("bewegen", { laut: 0.3 });
    zeige();
  };
  k.modus({ unter: true, zurueck: () => songbuch(k), taste(t) {
    if (t === "ArrowUp") { zeile = Math.max(0, zeile - 1); spalte = Math.min(spalte, TASTATUR[zeile].length - 1); zeige(); return true; }
    if (t === "ArrowDown") { zeile = Math.min(TASTATUR.length, zeile + 1); if (zeile < TASTATUR.length) spalte = Math.min(spalte, TASTATUR[zeile].length - 1); zeige(); return true; }
    if (t === "ArrowLeft" && zeile < TASTATUR.length) { spalte = (spalte + TASTATUR[zeile].length - 1) % TASTATUR[zeile].length; zeige(); return true; }
    if (t === "ArrowRight" && zeile < TASTATUR.length) { spalte = (spalte + 1) % TASTATUR[zeile].length; zeige(); return true; }
    if (t === "ArrowLeft" || t === "ArrowRight") return true;
    if (t === "Enter" || t === " ") { tippe(); return true; }
    if (/^[a-zäöüß0-9]$/i.test(t)) { text = (text + t.toLowerCase()).slice(0, 40); zeige(); return true; }   /* echte Tastatur geht auch */
    return false;
  } });
}
