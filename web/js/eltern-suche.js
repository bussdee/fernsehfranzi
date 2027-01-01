/* FernsehFranzi 9 (P13) – Eltern-Seite: Suche über jede einzelne Einstellung, mit Sprung genau dorthin.
 *
 * Das Verzeichnis entsteht erst beim ersten Suchen: Jede Seite wird einmal unsichtbar gebaut und nach Überschriften,
 * Schaltern und Feldern durchgesehen. So kann keine Liste veralten. Dabei geht nichts ins Netz und nichts läuft weiter
 * (ohneSpuren), und die Seite reicht dafür eine Kopie ihrer Daten herein. */
import { el } from "./gemeinsam.js";
import { retroMerker } from "./eltern-retro.js";

/* Was erst nach dem Laden auf der Seite steht oder umgangssprachlich anders heißt: [Suchwörter, Titel, Bereich, Text zum Hinspringen] */
const STICHWORTE = [
  ["pin passwort kennwort ändern", "Eltern-PIN ändern", "geraet", "PIN wieder abfragen nach"],
  ["backup sicherung kopie wiederherstellen", "Sicherung", "geraet", "Sicherung"],
  ["wlan handy zertifikat verschlüsselung sicher https", "HTTPS im Heimnetz", "geraet", "HTTPS"],
  ["bluetooth kopfhörer joypad controller lautsprecher verbinden koppeln", "Bluetooth", "geraet", "Bluetooth"],
  ["auflösung animation grafik ruckelt langsam full hd 720p 1080p", "Bild & Auflösung", "geraet", "Bild & Auflösung"],
  ["e-mail mail imap smtp postfach server", "E-Mail-Konto", "post", ""],
  ["whatsapp messenger bot freunde chat eltern-bot webhook", "Statt WhatsApp: Telegram & Kontakte", "telegram", "Telegram"],
  ["telegram befehle bot kommandos liste schule krank zeit", "Telegram: alle Befehle", "telegram", "Befehle"],                          /* 9.0.5 */
  ["krankmelden krankmeldung lehrkraft elternbrief elternsprechtag schulpost umfrage mitteilung", "Schulpost der Klassenkiste", "schule", "Schulpost"],
  ["klassenkiste registrieren konto anlegen anmelden premium karaoke kosten schule stundenplan hausaufgaben", "Klassenkiste: Konto und Kosten", "schule", "Was ist die Klassenkiste?"],   /* 9.3.2 */
  ["online internet projekte familienfabrik netzwerk geschichten rätsel detektiv", "Kinderwelten", "kinderwelten", ""],
  ["ausflug ausflüge regentag ziele karte stadtteil", "Familienradar: Ausflugstipps", "radar", ""],
  ["spende spenden paypal unterstützen weitersagen teilen empfehlen link qr fehler melden idee github bussdee entwickler", "Unterstützen & Weitersagen", "danke", ""],
  ["mitlesen privatsphäre vereinbarung lesen", "Wer liest mit?", "post", ""],
  ["profil person geschwister kind anlegen erwachsene jugend schutzstufe altersstufe name", "Wer schaut fern?", "profile", ""],
  ["lernen fächer 🔢 mathe 📝 deutsch 🔬 sachkunde 💬 englisch 🧠 wissen klasse stand je fach", "Lernen: Fächer & Klasse", "lernquiz", ""],
  ["lernen dauer wiederholung neues knobelei vorlesen lerntage tagesrunde", "Lernen: Tagesrunde", "lernquiz", "Dauer"],
  ["lernen belohnung diamanten am tag, höchstens wochenziel eure belohnung in der schatztruhe", "Lernen: Belohnung", "lernquiz", "Belohnung"],
  ["quizfragen eigene fragen familie fragen von zu hause", "Lernen: Eigene Quizfragen", "lernquiz", "Quizfragen"],
  ["lernen bericht statistik das läuft gut hier hilft üben stand je fach", "Lernen: Bericht", "lernquiz", ""],
  ["bastler erweitert experte profi", "Erweiterter Modus", "geraet", "Erweiterter Modus"],
  ["eigene grafik bilder bildersatz textur ausmalen vorlage", "Eigene Grafiken (erweiterter Modus)", "bildplaetze", ""],
  ["schlafenszeit nachtruhe nacht ausschalten sperre", "Sperrzeiten", "zeit", "Sperrzeiten"],
  ["schulferien feiertage bundesland", "Ferien", "zeit", "Ferien"],
  ["spielzeit minuten pro tag limit zeitlimit bildschirmzeit", "Zeit am Tag", "zeit", ""],
  ["drucker papier tinte epson hp canon brother wlan-drucker probeseite ausdrucken", "Drucker einrichten", "drucken", "Drucker"],      /* 9.0.4 */
  ["druck-bitten freigabe blatt bild foto urkunde ausdrucken", "Blätter freigeben", "drucken", "Diese Blätter warten"],
  ["zeichentablett grafiktablett stift huion wacom taste drehen linkshänder das tablett liegt andersherum", "Zeichentablett", "geraet", "Zeichentablett"],
  ["gutschein drucken", "Gutscheine", "gutscheine_sticker", "Gutscheine"],
  ["konsole rom emulator retropie nintendo sega", "Retro-Spiele", "retro", ""],
  ["spiele-shop retro shop diamanten kaufen spiele preis gratis freischalten wunschzettel", "Spiele-Shop einschalten", "retro", "Spiele-Shop einschalten"],   /* 9.2 */
  ["abzeichen retroachievements achievements benutzername passwort web-api-schlüssel", "Abzeichen in Retro-Spielen", "retro", ""],   /* 9.1.2 */
  ["hintergrundbild tapete wallpaper", "Eigene Hintergründe", "design", "Hintergr"],
  ["leise laut lautstärke ton", "Lautstärke", "klaenge", "Lautstärke"],
  ["plex film serie freigeben fsk", "Filme freigeben", "videothek", "Film-Ordner"],
  ["diamanten tauschen gegen zeit spielzeit bildschirmzeit minuten kaufen shop", "Diamanten gegen Zeit tauschen", "shop", "Diamanten gegen Zeit"],   /* 9.3 */
  ["andenken mitbringsel ziele meilensteine abzeichen retroachievements erfolge spiele", "Andenken aus den Spielen", "andenken", "Andenken"],
  ["brief schreiben überraschung überraschungspost päckchen zeitkapsel schatzkiste jahrbuch", "Einen Brief von euch schicken", "schatzkiste", "Ein Brief von euch"],
  ["zeitkapsel kapsel löschen vergraben", "Zeitkapseln", "schatzkiste", "Zeitkapseln"],
  ["musik shop musikshop diamanten kaufen alben lieder preis gratis kinderlieder", "Musik-Shop einschalten", "musik", "Musik-Shop einschalten"],
  ["hörbuch hörbücher hörspiel shop kaufen preis gratis reihe diamanten", "Hörbuch-Shop einschalten", "hoerbuecher", "Hörbuch-Shop einschalten"],
  ["band künstler album freigeben gratis im shop kinderlieder", "Welche Musik darf euer Kind hören?", "musik", "Welche Musik"],
  ["einschlafen sleep-timer nachtruhe hörbuch schlafen", "Gute Nacht (Hörbuch zum Einschlafen)", "hoerbuecher", "Gute Nacht"],
  ["film-archiv filmarchiv filme ausleihen leihen einzeln preis netflix kategorien diamanten", "Film-Archiv", "videothek", "Film-Archiv"],
  ["serien serie folgen episoden staffel preis ganze serie folgen am tag serien-ordner youtube-serien tv-serien minuten länge", "Serien", "serien", ""],
  ["fernseher ansehen vorschau kinderansicht kacheln ausprobieren probelauf einsehen", "Fernseher ansehen", "ausprobieren", ""],
  ["filmpaket weihnachten geburtstag ferien mehrere filme zu einem preis angebot aktion", "Film-Pakete für besondere Tage", "videothek", "Film-Pakete"],
  ["datenschutz daten privat speichern gespeichert internet dsgvo export exportieren mitnehmen tracking cloud", "Eure Daten", "daten", ""],
  ["lizenz urheber quelle impressum copyright tmdb emoji schrift info", "Über und Lizenzen", "daten", "Danke und Quellen"],
  ["handbuch anleitung buch amazon taschenbuch pdf drucken hilfe kurzanleitung", "Anleitungen und Buch", "hilfe", ""],
  ["update version neu aktualisieren", "Update", "geraet", "Update"],
];

/* Beschriftungen auf Seiten, die ihren Inhalt erst nach dem Öffnen vom Fernseher holen. Fehlt hier eine, meldet das
 * test_v9_eltern_verwalten (test_suche_kennt_jede_einstellung). */
const NACHGELADEN = {
  schule: ["Euer Eltern-Konto", "E-Mail", "Passwort", "Euer Kind", "Offene Hausaufgaben", "Zuletzt erledigt", "Persönliche Nachrichten", "Persönliche Nachrichten melden"],
  huepfen_level: ["Kind darf im Spiel die Figur wechseln", "🌳 Wiese", "🌲 Wald", "🪨 Höhle", "☁️ Wolken", "🌈 Himmel & Erde"],
  bass_fortschritt: ["Fähigkeiten", "➕ Neuen Band-Song oder Paket (ZIP) hochladen", "Aufnahme oder Paket (ZIP)", "Tempo (Schläge/min)", "Takt 0 beginnt bei (Sekunden)", "🎉 Nur zum Spaß (ohne Sterne)"],
  lieder: ["🎼 Lieder aus Takten", "🥁 Takte", "🎙 Kurze Geräusche", "Soundboard", "Klang-Tasten", "Höchstens so viele Aufnahmen behalten"],
  videothek: ["📊 Was wurde geschaut?", "📦 Wochenpaket", "Automatik (ohne Bestätigung)", "Filme und Serien im Paket", "Neues Paket am", "💎 Ausleihen", "Kostet Diamanten", "🎁 Film-Pakete für besondere Tage",
    "Preis für einen Film", "Ausleihen je Woche", "Höchstens am Tag", "Serie: Minuten je Ausleihe", "Filme bis", "📚 Freies Archiv", "✨ Premium", "Premium anbieten",
    "Aufschlag in Prozent", "Freitag ab", "Sonntag bis", "Morgens frühestens", "Späteste Endzeit", "👋 Nach dem Film", "Folgen bis zum Schluss", "Nächste Folge von selbst",
    "🎞️ Film-Archiv", "Film-Archiv anbieten", "📺 Serien"],
  serien: ["📺 Serien", "Alle Serien zusammen, Minuten am Tag", "📁 Serien-Ordner", "Neuer Serien-Ordner", "Name am Fernseher", "🎬 Serien im Film-Ordner", "Bilder und Texte von TMDB", "Einzelne Folgen ausleihen", "Ganze Serie kaufen", "Folgen am Tag, höchstens", "Minuten am Tag, höchstens"],
  profile: ["Name", "Schutzstufe", "Oberfläche am Fernseher", "Franzi: Begleiterin, im Hintergrund oder aus", "am Fernseher selbst umstellen darf", "Schaut noch jemand fern?", "Person hinzufügen"],
  daten: ["Was das Haus verlässt", "Was gespeichert ist", "Mikrofon und Kamera", "Danke und Quellen", "Mitgelieferte Teile", "Dienste und Programme, die nicht mitgeliefert werden", "Hinweis"],
  retro: ["🕹️ Welche Retro-Spiele darf euer Kind spielen?", "🛍️ Spiele-Shop", "Spiele-Shop einschalten", "Preis je Spiel 💎"],      /* 9.2 */
  musik: ["Welche Musik darf euer Kind hören?", "Musik-Shop einschalten", "Preis je Album 💎", "Preis je Lied 💎", "💝 Wunschzettel"],
  hoerbuecher: ["Welche Hörbücher darf euer Kind hören?", "Hörbuch-Shop einschalten", "Preis je Hörbuch 💎"],
  bildplaetze: ["Bildersatz", "Eigenen Bildersatz hinzufügen", "Name des Bildersatzes"],
};

/** Baut etwas nur zum Durchsehen: kein Abruf, kein Timer, keine Bilder. */
export function ohneSpuren(tun) {
  const leer = document.implementation.createHTMLDocument("");      /* Bilder in einem leeren Dokument lädt der Browser nicht */
  const nie = () => new Promise(() => { /* bleibt offen */ });
  const echt = { fetch: window.fetch, setInterval: window.setInterval, setTimeout: window.setTimeout }, retro = retroMerker.lies();
  Object.assign(window, { fetch: nie, setInterval: () => 0, setTimeout: () => 0 });
  document.createElement = leer.createElement.bind(leer);
  try { return tun(); } finally {
    delete document.createElement;
    Object.assign(window, echt);
    retroMerker.setze(retro);
  }
}

const sauber = (text) => String(text || "").replace(/\s+/g, " ").trim();
const klein = (text) => sauber(text).toLowerCase();
/* Beschriftung ohne die Werte daneben: „Tagesbericht um“, nicht „Tagesbericht um 19:30“ */
const beschriftung = (knoten) => {
  const text = sauber(knoten.textContent);
  return text.length >= 3 && text.length <= 110 && /\p{L}{2}/u.test(text) ? text : "";
};
const MARKEN = ".eh-karte-kopf h3, h3, h4, .eh-zeile > span:first-child:not(.eh-rechts), .eh-feld > span:first-child, summary:not([title]), .eh-knopf:not(.rund)";

/** Eine Seite (Karten) → [{ titel, karte, text }] */
export function seiteDurchsehen(knoten) {
  const aus = [], gesehen = new Set();
  for (const k of [].concat(knoten).filter((x) => x?.querySelectorAll)) {
    const karten = k.matches(".eh-karte") ? [k] : [...k.querySelectorAll(".eh-karte")];
    for (const karte of karten.length ? karten : [k]) {
      const kopf = sauber(karte.querySelector("h3")?.textContent);
      const hilfe = klein([...karte.querySelectorAll(".eh-hilfe")].map((x) => x.textContent).join(" "));
      for (const m of karte.querySelectorAll(MARKEN)) {
        if (m.localName !== "h3" && m.closest(".ed-box, [data-auskunft]")) continue;     /* v9 P15: „Eure Daten“ und Lizenzen sind Auskunft, keine Einstellungen */
        const titel = beschriftung(m);
        if (!titel || gesehen.has(titel)) continue;
        gesehen.add(titel);
        aus.push({ titel, karte: titel === kopf ? "" : kopf, text: titel === kopf ? hilfe : "", knopf: m.matches(".eh-knopf") });
      }
    }
  }
  return aus;
}

/** Verzeichnis: seiten = [{ symbol, titel, ort, text, ziel, bauen, start }] */
export function verzeichnis(seiten) {
  const aus = [];
  for (const s of seiten) {
    aus.push({ symbol: s.symbol, titel: s.titel, ort: s.ort, wort: klein(s.titel), mehr: klein(s.text), ziel: s.ziel, rang: 0 });
    if (!s.bauen) continue;
    let teile = [];
    try { teile = seiteDurchsehen(s.bauen()); } catch (e) { console.warn("Suche:", s.titel, e.message); }
    for (const t of teile) {
      if (t.titel === s.titel) continue;
      aus.push({ symbol: s.symbol, titel: t.titel, ort: [s.titel, t.karte].filter(Boolean).join(" › "), wort: klein(t.titel), mehr: t.text,
                 ziel: s.ziel, sprung: t.titel, rang: t.knopf ? 2 : 1 });
    }
  }
  const seite = new Map(seiten.map((s) => [s.ziel[1], s]));
  for (const [woerter, titel, bereich, sprung] of STICHWORTE) {
    const s = seite.get(bereich);
    if (s) aus.push({ symbol: s.symbol, titel, ort: s.titel, wort: klein(titel), mehr: woerter, ziel: s.ziel, sprung, rang: 1, stichwort: true });
  }
  for (const [bereich, liste] of Object.entries(NACHGELADEN)) {
    const s = seite.get(bereich);
    for (const t of s ? liste : []) aus.push({ symbol: s.symbol, titel: t.replace(/^am Fernseher selbst/, "Was das Kind am Fernseher selbst"), ort: s.titel, wort: klein(t), mehr: "",
      ziel: s.ziel, sprung: t.startsWith("Franzi:") ? "Franzi" : t, rang: 1 });
  }
  return aus;
}

/** Treffer, die besten zuerst. Alle Wörter müssen vorkommen, die Reihenfolge ist egal. */
export function finde(liste, eingabe) {
  const woerter = klein(eingabe).split(" ").filter(Boolean), aus = [], schon = new Set();
  for (const x of liste) {
    let punkte = 0;
    for (const w of woerter) {
      const n = x.wort === w ? 60 : x.wort.startsWith(w) ? 50 : x.wort.includes(" " + w) ? 40 : x.wort.includes(w) ? 30
        : klein(x.ort).includes(w) ? 12 : x.mehr?.includes(w) ? (x.stichwort ? 35 : x.rang === 0 ? 20 : 8) : -1;
      if (n < 0) { punkte = -1; break; }
      punkte += n;
    }
    if (punkte < 0) continue;
    aus.push({ ...x, punkte: punkte - x.rang * 4 });
  }
  aus.sort((a, b) => b.punkte - a.punkte);
  return aus.filter((x) => { const k = x.titel + "|" + x.ziel.join("/"); if (schon.has(k)) return false; schon.add(k); return true; });
}

/** Zur Einstellung rollen und sie kurz hervorheben. Manche Karten laden ihren Inhalt nach – dann bis zu 4 Sekunden warten. */
export function hinspringen(wurzel, text) {
  if (!text) return;
  const bis = Date.now() + 4000;
  const suche = () => {
    const alle = [...wurzel.querySelectorAll(`main :is(${MARKEN})`)];
    const m = alle.find((x) => sauber(x.textContent) === text) || alle.find((x) => sauber(x.textContent).includes(text));
    if (!m) { if (Date.now() < bis) setTimeout(suche, 200); return; }
    m.closest(".eh-tab[hidden]")?.dispatchEvent(new CustomEvent("eh-tab"));
    for (let auf = m.closest("details"); auf; auf = auf.parentElement?.closest("details")) auf.open = true;
    const ziel = m.closest(".eh-zeile, .eh-feld") || (m.matches("h3") && m.closest(".eh-karte")) || m;
    ziel.scrollIntoView({ block: ziel.matches(".eh-karte") ? "start" : "center" });
    ziel.classList.add("eh-gefunden");
    setTimeout(() => ziel.classList.remove("eh-gefunden"), 2600);
  };
  requestAnimationFrame(suche);
}

/* Das Symbol der Seite steht schon davor */
const ohneSymbol = (text) => text.replace(/^[^\p{L}\p{N}„(+]+/u, "") || text;

/** Suchfeld mit Trefferliste. liste(): Verzeichnis, geheZu(reiter, bereich), wurzel: die ganze Seite */
export function suchFeld({ liste, geheZu, wurzel }) {
  const feld = el("input", { type: "search", class: "eh-breit eh-menue-suche", placeholder: "🔍 Suchen …",
                             "aria-label": "Einstellung oder App suchen", autocomplete: "off" });
  const box = el("div", { class: "eh-such-treffer", hidden: true, role: "listbox" });
  const zeige = (alle = false) => {
    const t = feld.value.trim();
    if (t.length < 2) { box.hidden = true; box.replaceChildren(); return; }
    const treffer = finde(liste(), t), n = alle ? 60 : 12;
    box.hidden = false;
    box.replaceChildren(...(treffer.length ? treffer.slice(0, n).map((x) => {
      const a = el("a", { href: "#" + x.ziel.filter(Boolean).join("/"), class: "eh-menue-punkt", role: "option" }, el("span", { text: x.symbol }),
        el("div", {}, el("b", { text: ohneSymbol(x.titel) }), el("small", { text: x.ort.split(" › ").map(ohneSymbol).join(" › ") })));
      a.addEventListener("click", (e) => { e.preventDefault(); geheZu(...x.ziel); hinspringen(wurzel, x.sprung); });
      return a;
    }) : [el("p", { class: "eh-hilfe eh-such-leer", text: "Nichts gefunden – vielleicht anders schreiben, z. B. „Zeit“, „Ordner“ oder den Namen einer App." })]));
    if (treffer.length > n && !alle) {
      const mehr = el("button", { type: "button", class: "eh-such-mehr", text: `${treffer.length - n} weitere anzeigen` });
      mehr.addEventListener("click", () => zeige(true));
      box.append(mehr);
    }
  };
  feld.addEventListener("input", () => zeige());
  feld.addEventListener("keydown", (e) => {
    const punkte = [...box.querySelectorAll("a")];
    if (e.key === "Enter" && punkte[0]) { e.preventDefault(); punkte[0].click(); }
    if (e.key === "ArrowDown" && punkte[0]) { e.preventDefault(); punkte[0].focus(); }
    if (e.key === "Escape") { feld.value = ""; zeige(); }
  });
  box.addEventListener("keydown", (e) => {
    const punkte = [...box.querySelectorAll("a")], i = punkte.indexOf(document.activeElement);
    if (e.key === "ArrowDown") { e.preventDefault(); punkte[Math.min(i + 1, punkte.length - 1)]?.focus(); }
    if (e.key === "ArrowUp") { e.preventDefault(); (i > 0 ? punkte[i - 1] : feld).focus(); }
    if (e.key === "Escape") { feld.focus(); }
  });
  return el("div", { class: "eh-suchbox" }, feld, box);
}
