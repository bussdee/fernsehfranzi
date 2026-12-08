/* Lernspiele (3.2, eigene Entwürfe): Einmaleins, Uhr lesen, Englisch (8.0.98: englisch.js).
 * Bedienung überall gleich: vier Antworten, ← → (oder ↑ ↓) wählen, OK. Ziffern 1-4 wählen direkt.
 * Zählt als Lernen (Lernbonus mit Lern-Check), Erfolge geben Sticker. */
import { el } from "../gemeinsam.js";
import { kopf, ton, menue, konfetti, canvasScharf } from "./kern.js";
import { FAECHER, themen } from "./grundschule.js";
import { LESETEXTE } from "./lesetexte.js";        /* 8.0.54 */
import { THEMEN, STUFEN, GRAMMATIK, themaRunde, grammatikRunde, eigeneRunde } from "./englisch.js";   /* 8.0.98 */
import { mikroOeffnen } from "./mikro.js";            /* 8.0.102: Nachsprechen */

/* 3.5: Wissens-Quiz (die Eltern können eigene Fragen dazutun) */
const QUIZ = [
  ["Wie viele Beine hat eine Spinne?", "8", ["6", "10", "4"]],
  ["Welcher Planet ist der Sonne am nächsten?", "Merkur", ["Mars", "Venus", "Erde"]],
  ["Wie viele Tage hat eine Woche?", "7", ["5", "6", "8"]],
  ["Welches Tier ist das größte der Welt?", "Blauwal", ["Elefant", "Giraffe", "Hai"]],
  ["Wie heißt die Hauptstadt von Deutschland?", "Berlin", ["München", "Hamburg", "Köln"]],
  ["Woraus machen Bienen Honig?", "Blütennektar", ["Blättern", "Wasser", "Zucker"]],
  ["Wie viele Monate hat ein Jahr?", "12", ["10", "11", "13"]],
  ["Welche Farbe entsteht aus Blau und Gelb?", "Grün", ["Lila", "Orange", "Braun"]],
  ["Welches Tier schläft im Winter (Winterschlaf)?", "Igel", ["Hund", "Pferd", "Huhn"]],
  ["Wie viele Saiten hat ein Bass meistens?", "4", ["6", "5", "3"]],
  ["Wie viele Saiten hat eine Gitarre meistens?", "6", ["4", "5", "8"]],
  ["Was ist bei 0 Grad Celsius mit Wasser?", "Es gefriert", ["Es kocht", "Es verdampft", "Nichts"]],
  ["Welcher Kontinent ist der größte?", "Asien", ["Afrika", "Europa", "Amerika"]],
  ["Welches Tier legt Eier?", "Huhn", ["Kuh", "Katze", "Hund"]],
  ["Wie heißt der längste Fluss in Deutschland?", "Rhein", ["Elbe", "Donau", "Main"]],
  ["Wie viele Minuten hat eine Stunde?", "60", ["100", "30", "24"]],
  ["Wie nennt man ein Baby-Pferd?", "Fohlen", ["Kalb", "Lamm", "Ferkel"]],
  ["Welches Instrument hat schwarze und weiße Tasten?", "Klavier", ["Geige", "Trommel", "Flöte"]],
  ["Welche Form hat ein Fußball?", "Kugel", ["Würfel", "Kegel", "Zylinder"]],
  ["Was brauchen Pflanzen zum Wachsen?", "Licht und Wasser", ["Nur Erde", "Musik", "Dunkelheit"]],
  ["Wie viele Ecken hat ein Dreieck?", "3", ["4", "5", "6"]],
  ["Welches ist das schnellste Landtier?", "Gepard", ["Löwe", "Pferd", "Hase"]],
  ["Was ist die Hälfte von 100?", "50", ["25", "10", "75"]],
  ["In welcher Jahreszeit fallen die Blätter?", "Herbst", ["Frühling", "Sommer", "Winter"]],
  ["Wie viele Zähne hat ein Erwachsener normalerweise?", "32", ["20", "28", "40"]],
  ["Welcher Vogel kann nicht fliegen?", "Pinguin", ["Adler", "Spatz", "Möwe"]],
  ["Wie heißt der Erdtrabant, der nachts leuchtet?", "Mond", ["Mars", "Venus", "Sirius"]],
  ["Was ist größer: ein Meter oder ein Zentimeter?", "Ein Meter", ["Ein Zentimeter", "Gleich groß", "Weiß niemand"]],
];
const mische = (liste) => liste.map((x) => [Math.random(), x]).sort((a, b) => a[0] - b[0]).map((x) => x[1]);

/** Vier Antworten zur richtigen (ohne Doppelte). */
export function antworten(richtig, falscheQuelle) {
  const falsch = mische([...new Set(falscheQuelle.filter((x) => String(x) !== String(richtig)))]).slice(0, 3);
  return mische([richtig, ...falsch]);
}

function erfolg(api, art, wert) { api.sende("/api/erfolg", { art, wert }).catch(() => {}); }
const RUNDE_N = 10;                                    /* 8.0.54: eine Runde = 10 Aufgaben */

export default {
  symbol: "🎓",
  oeffne(box, api) {
    const { inhalt, punkte, hilfe } = kopf(box, "Lernspiele", "Pfeile Wählen · OK · STOP Zurück");
    let modus = null;
    let klasse = 0;                                      /* 8.0.22: Klasse aus dem Elternbereich (0 = nicht eingestellt) */
    const sterneStand = {};                              /* 8.0.54: Sterne je Thema vom Server */
    api.hole?.("/api/lernstand").then((d) => Object.assign(sterneStand, d.sterne || {})).catch(() => {});
    api.hole?.("/api/inhalte").then((d) => { klasse = d.klasse || 0; if (modus && modus.unter === false) hauptmenue(); }).catch(() => {});

    box.classList.add("lernen");                         /* 8.0.54: große Kacheln, großes Quiz */
    function hauptmenue() {
      hilfe.textContent = "Pfeile Wählen · OK · STOP Zurück";
      punkte.textContent = "";
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: "Was möchtest du üben?" }));
      inhalt.replaceChildren(spalte);
      modus = menue(spalte, [
        { text: klasse ? `🏫 Grundschule · Klasse ${klasse}` : "🏫 Grundschule (Klasse 1–4)", aktion: () => (klasse ? fachWahl(klasse) : klassenWahl()) },
        { text: "📖 Lesen & verstehen", aktion: lesenWahl },          /* 8.0.54 */
        { text: "✖️ Einmaleins", aktion: einmaleinsWahl },
        { text: "🕰️ Uhr lesen", aktion: uhrWahl },
        { text: "🇬🇧 Englisch", aktion: englischWahl },
        { text: "➕ Rechnen", aktion: rechnenWahl },
        { text: "❓ Wissens-Quiz", aktion: wissensQuiz },
      ]);
      modus.unter = false;
    }

    /* Gemeinsamer Ablauf: Frage + vier Antworten. 8.0.54: Runde mit 10 Aufgaben, Sterne je Thema (Server merkt das beste
       Ergebnis), große Antwort-Kacheln 2 × 2 mit Ziffer, Rückmeldung direkt auf der Kachel, Fortschritt als Punkte. */
    function quiz({ titel, naechste, art, serie = false, anzeige, thema = "", zurueck = hauptmenue, anzahl = RUNDE_N, nachAntwort = null }) {
      let richtig = 0, folge = 0, pos = 0, aufgabe = null, gesperrt = false, nr = 0;
      const frage = el("div", { class: "lq-frage" });
      const bild = el("div", { class: "lq-bild" });
      const wahl = el("div", { class: "lq-antworten" });
      const punktReihe = el("div", { class: "lq-punkte" });
      const ergebnisse = [];
      box.classList.add("lernen");
      inhalt.replaceChildren(el("div", { class: "lq-wurzel" }, punktReihe, el("div", { class: "lq-karte" }, frage, bild), wahl));
      hilfe.textContent = "← → ↑ ↓ Wählen · OK Antworten · 1–4 direkt · STOP Zurück";
      const zeige = (markiert = null) => {
        wahl.replaceChildren(...aufgabe.antworten.map((a, i) => el("div", {
          class: "lq-antwort" + (i === pos ? " gewaehlt" : "") + (markiert && i === markiert.i ? (markiert.ok ? " richtig" : " falsch") : "")
                 + (markiert && !markiert.ok && String(a) === String(aufgabe.richtig) ? " loesung" : "") },
          el("b", { text: String(i + 1) }), el("span", { text: anzeige ? anzeige(a) : String(a) }))));
        punktReihe.replaceChildren(...Array.from({ length: anzahl }, (_, i) =>
          el("i", { class: i < ergebnisse.length ? (ergebnisse[i] ? "ok" : "nein") : i === ergebnisse.length ? "jetzt" : "" })));
        punkte.textContent = `${titel} · Aufgabe ${Math.min(nr, anzahl)} von ${anzahl}` + (serie && folge > 1 ? ` · Serie ${folge}` : "");
      };
      const neu = () => {
        if (ergebnisse.length >= anzahl) return rundeEnde();
        aufgabe = naechste(); nr++;
        pos = 0;
        frage.textContent = aufgabe.frage;
        bild.replaceChildren(...(aufgabe.bild ? [aufgabe.bild] : aufgabe.bildText ? [el("div", { class: "lern-bildtext", text: aufgabe.bildText })] : []));
        gesperrt = false;
        zeige();
      };
      const antworte = () => {
        if (gesperrt) return;
        gesperrt = true;
        const ok = String(aufgabe.antworten[pos]) === String(aufgabe.richtig);
        ergebnisse.push(ok);
        if (nachAntwort) nachAntwort(aufgabe, ok);           /* 8.0.98: z. B. Lernkartei */
        if (ok) {
          richtig++; folge++;
          ton("sieg");
          if (art === "einmaleins") { if (folge === 10) erfolg(api, art, 10); }
          else erfolg(api, art, 1);
          zeige({ i: pos, ok: true });
          setTimeout(neu, 800);
        } else {
          folge = 0;
          ton("fehler");
          zeige({ i: pos, ok: false });
          setTimeout(neu, 1800);
        }
      };
      function rundeEnde() {
        const anteil = richtig / anzahl;
        const stern = anteil >= 1 ? 3 : anteil >= 0.8 ? 2 : anteil >= 0.6 ? 1 : 0;
        if (stern === 3) konfetti(box);
        ton(stern ? "sieg" : "ok");
        if (thema) api.sende("/api/lernen/runde", { thema, name: titel, richtig, gesamt: anzahl })
          .then((r) => { sterneStand[thema] = r.beste_sterne; if (r.neu_bester && stern) api.hinweis(`Neuer Rekord bei ${titel}! ⭐`); }).catch(() => {});
        const knoepfe = [{ text: "🔁 Nochmal", aktion: () => quiz({ titel, naechste, art, serie, anzeige, thema, zurueck, anzahl, nachAntwort }) },
                         { text: "‹ Zurück", aktion: zurueck }];
        const spalte = el("div", { class: "lq-ende" },
          el("div", { class: "lq-sterne" }, ...[0, 1, 2].map((i) => el("span", { class: i < stern ? "" : "aus", text: "⭐" }))),   /* leere Sterne grau (Zeichen fehlt in der Schrift) */
          el("div", { class: "lq-frage", text: `${richtig} von ${anzahl} richtig!` }),
          el("p", { class: "leise", text: stern === 3 ? "Alles richtig – super!" : stern ? "Gut gemacht! Schaffst du noch mehr Sterne?" : "Übung macht den Meister – probier es nochmal!" }));
        inhalt.replaceChildren(spalte);
        modus = menue(spalte, knoepfe);
        modus.unter = true; modus.zurueck = zurueck;
      }
      neu();
      modus = { unter: true, zurueck, taste(t) {
        const n = aufgabe.antworten.length;
        if (t === "ArrowLeft") { pos = (pos + n - 1) % n; zeige(); ton("bewegen"); return true; }
        if (t === "ArrowRight") { pos = (pos + 1) % n; zeige(); ton("bewegen"); return true; }
        if (t === "ArrowUp" || t === "ArrowDown") { pos = n === 4 ? (pos + 2) % 4 : (pos + (t === "ArrowUp" ? n - 1 : 1)) % n; zeige(); ton("bewegen"); return true; }
        if (/^[1-4]$/.test(t) && +t <= n) { pos = +t - 1; antworte(); return true; }
        if (t === "Enter" || t === " ") { antworte(); return true; }
        return false;
      } };
    }
    const sterneText = (k) => { const n = sterneStand[k] || 0; return n ? "  " + "⭐".repeat(n) : ""; };

    /* ---------------------------------------------------- 8.0.22: Grundschule Klasse 1-4 */
    function klassenWahl() {
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: "Welche Klasse?" }));
      inhalt.replaceChildren(spalte);
      modus = menue(spalte, [1, 2, 3, 4].map((k) => ({ text: `${k}. Klasse` + (k === klasse ? " ⭐" : ""), aktion: () => fachWahl(k) })));
      modus.unter = true; modus.zurueck = hauptmenue;
    }
    function fachWahl(k) {
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: `Klasse ${k} – welches Fach?` }));
      inhalt.replaceChildren(spalte);
      modus = menue(spalte, FAECHER.map(([id, name]) => ({ text: name, aktion: () => themaWahl(k, id, name) }))
        .concat([{ text: "↕️ Andere Klasse", aktion: klassenWahl }]));
      modus.unter = true; modus.zurueck = hauptmenue;
    }
    function themaWahl(k, fach, fachName) {
      const liste = themen(fach, k);
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: `${fachName} · Klasse ${k}` }));
      inhalt.replaceChildren(spalte);
      const zur = () => themaWahl(k, fach, fachName);
      modus = menue(spalte, [{ text: "🎲 Alles gemischt" + sterneText(`gs:${k}:${fach}:mix`), aktion: () => quiz({ titel: `${fachName} ${k}`, art: "einmaleins", serie: true,
          thema: `gs:${k}:${fach}:mix`, zurueck: zur, naechste: () => liste[Math.floor(Math.random() * liste.length)].naechste() }) },
        ...liste.map((t) => ({ text: t.name + sterneText(`gs:${k}:${fach}:${t.name.replace(/^\S+\s/, "")}`),
          aktion: () => quiz({ titel: t.name.replace(/^\S+\s/, ""), art: "einmaleins", serie: true, naechste: t.naechste,
                               thema: `gs:${k}:${fach}:${t.name.replace(/^\S+\s/, "")}`, zurueck: zur }) }))]);
      modus.unter = true; modus.zurueck = () => fachWahl(k);
    }

    /* ---------------------------------------------------- 8.0.54: Lesen & verstehen */
    function lesenWahl() {
      box.classList.add("lernen");
      const k = klasse || 2;
      const texte = [...(LESETEXTE[k] || []), ...[1, 2, 3, 4].filter((x) => x !== k).flatMap((x) => (LESETEXTE[x] || []).map((t) => ({ ...t, klasse: x })))];
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: `Lesen & verstehen${klasse ? ` · Klasse ${klasse}` : ""}` }));
      inhalt.replaceChildren(spalte);
      modus = menue(spalte, texte.map((t) => ({ text: `${t.titel}${t.klasse ? ` (Kl. ${t.klasse})` : ""}${sterneText("lesen:" + t.id)}`, aktion: () => lesen(t) })));
      modus.unter = true; modus.zurueck = hauptmenue;
    }
    function lesen(t) {
      hilfe.textContent = "↑ ↓ Lesen · OK zu den Fragen · STOP Zurück";
      punkte.textContent = t.titel;
      const blatt = el("div", { class: "lq-lesen" }, el("h3", { text: t.titel }), ...t.text.map((x) => el("p", { text: x })),
        el("div", { class: "lq-weiter", text: "Fertig gelesen? Drück OK für die Fragen." }));
      inhalt.replaceChildren(blatt);
      modus = { unter: true, zurueck: lesenWahl, taste(k) {
        if (k === "ArrowDown" || k === "ArrowUp") { blatt.scrollBy({ top: (k === "ArrowDown" ? 1 : -1) * blatt.clientHeight * 0.6 }); return true; }
        if (k === "Enter" || k === " ") {
          let i = 0;
          const fragen = t.fragen;
          quiz({ titel: t.titel, art: "lesen", thema: "lesen:" + t.id, zurueck: lesenWahl, anzahl: fragen.length, naechste: () => {
            const [frage, richtig, falsch] = fragen[i++ % fragen.length];
            return { frage, richtig, antworten: antworten(richtig, falsch) };
          } });
          return true;
        }
        return false;
      } };
    }

    /* ---------------------------------------------------- Einmaleins */
    function einmaleinsWahl() {
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: "Welche Reihe?" }));
      inhalt.replaceChildren(spalte);
      const reihen = [2, 3, 4, 5, 6, 7, 8, 9, 10];
      modus = menue(spalte, [{ text: "Alle gemischt" + sterneText("1x1:alle"), aktion: () => einmaleins(null) },
                             ...reihen.map((r) => ({ text: `${r}er-Reihe` + sterneText(`1x1:${r}`), aktion: () => einmaleins(r) }))]);
      modus.unter = true;
      modus.zurueck = hauptmenue;
    }

    function einmaleins(reihe) {
      quiz({ titel: reihe ? `${reihe}er-Reihe` : "Einmaleins", art: "einmaleins", serie: true, thema: `1x1:${reihe || "alle"}`, zurueck: einmaleinsWahl, naechste: () => {
        const a = reihe || 2 + Math.floor(Math.random() * 9), b = 1 + Math.floor(Math.random() * 10);
        const r = a * b;
        const nahe = [r + a, r - a, r + b, r - b, r + 1, r - 1, (a + 1) * b, a * (b + 1)].filter((x) => x > 0);
        return { frage: `${b} × ${a} = ?`, richtig: r, antworten: antworten(r, nahe) };
      } });
    }

    /* ---------------------------------------------------- Uhr lesen */
    function uhrWahl() {
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: "Wie schwer?" }));
      inhalt.replaceChildren(spalte);
      modus = menue(spalte, [
        { text: "Volle Stunden", aktion: () => uhr(60) }, { text: "Halbe Stunden", aktion: () => uhr(30) },
        { text: "Viertelstunden", aktion: () => uhr(15) }, { text: "5 Minuten", aktion: () => uhr(5) },
      ]);
      modus.unter = true;
      modus.zurueck = hauptmenue;
    }

    function zifferblatt(h, m) {
      const groesse = Math.floor(Math.min(innerHeight * 0.42, 360));
      const canvas = el("canvas", { class: "spielfeld", style: "background:transparent" });
      const g = canvasScharf(canvas, groesse, groesse);
      const r = groesse / 2 - 6, c = groesse / 2;
      g.fillStyle = "#f4f6fb"; g.beginPath(); g.arc(c, c, r, 0, 7); g.fill();
      g.strokeStyle = "#2a3550"; g.lineWidth = 6; g.stroke();
      g.fillStyle = "#1d2636"; g.font = `700 ${groesse / 11}px system-ui, sans-serif`; g.textAlign = "center"; g.textBaseline = "middle";
      for (let i = 1; i <= 12; i++) {
        const w = (i / 12) * Math.PI * 2 - Math.PI / 2;
        g.fillText(String(i), c + Math.cos(w) * r * 0.8, c + Math.sin(w) * r * 0.8);
      }
      for (let i = 0; i < 60; i++) {
        const w = (i / 60) * Math.PI * 2, lang = i % 5 === 0 ? 0.08 : 0.04;
        g.lineWidth = i % 5 === 0 ? 3 : 1;
        g.beginPath();
        g.moveTo(c + Math.sin(w) * r * (0.97 - lang), c - Math.cos(w) * r * (0.97 - lang));
        g.lineTo(c + Math.sin(w) * r * 0.97, c - Math.cos(w) * r * 0.97);
        g.stroke();
      }
      const zeiger = (winkel, laenge, breite, farbe) => {
        g.strokeStyle = farbe; g.lineWidth = breite; g.lineCap = "round";
        g.beginPath(); g.moveTo(c, c); g.lineTo(c + Math.sin(winkel) * r * laenge, c - Math.cos(winkel) * r * laenge); g.stroke();
      };
      zeiger(((h % 12) + m / 60) / 12 * Math.PI * 2, 0.5, 10, "#1d2636");   /* Stundenzeiger: kurz, dick */
      zeiger((m / 60) * Math.PI * 2, 0.78, 6, "#e4002b");                   /* Minutenzeiger: lang, rot */
      g.fillStyle = "#1d2636"; g.beginPath(); g.arc(c, c, 8, 0, 7); g.fill();
      return canvas;
    }

    function uhr(schritt) {
      const text = (h, m) => `${h}:${String(m).padStart(2, "0")}`;
      quiz({ titel: "Uhr lesen", art: "uhr", thema: `uhr:${schritt}`, zurueck: uhrWahl, naechste: () => {
        const h = 1 + Math.floor(Math.random() * 12), m = schritt === 60 ? 0 : Math.floor(Math.random() * (60 / schritt)) * schritt;
        const richtig = text(h, m);
        const falsch = [text(h, (m + 30) % 60), text((h % 12) + 1, m), text(h === 1 ? 12 : h - 1, m),
                        text(Math.floor(m / 5) || 12, h * 5 % 60), text(h, (m + schritt) % 60)];
        return { frage: "Wie spät ist es?", bild: zifferblatt(h, m), richtig, antworten: antworten(richtig, falsch) };
      } });
    }

    /* ---------------------------------------------------- Rechnen (3.5) */
    function rechnenWahl() {
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: "Was rechnen wir?" }));
      inhalt.replaceChildren(spalte);
      modus = menue(spalte, [{ text: "Plus und Minus bis 20", aktion: () => rechnen(20) },
                             { text: "Plus und Minus bis 100", aktion: () => rechnen(100) },
                             { text: "Geteilt (Einmaleins rückwärts)", aktion: () => rechnen("geteilt") }]);
      modus.unter = true;
      modus.zurueck = hauptmenue;
    }

    function rechnen(art) {
      quiz({ titel: "Rechnen", art: "einmaleins", thema: "rechnen", naechste: () => {
        let a, b, zeichen, r;
        if (art === "geteilt") { b = 2 + Math.floor(Math.random() * 9); r = 1 + Math.floor(Math.random() * 10); a = b * r; zeichen = ":"; }
        else if (Math.random() < 0.5) { a = Math.floor(Math.random() * art); b = Math.floor(Math.random() * (art - a + 1)); r = a + b; zeichen = "+"; }
        else { a = Math.floor(Math.random() * (art + 1)); b = Math.floor(Math.random() * (a + 1)); r = a - b; zeichen = "−"; }
        const nahe = [r + 1, r - 1, r + 2, r - 2, r + 10, r - 10, r + 5].filter((x) => x >= 0);
        return { frage: `${a} ${zeichen} ${b} = ?`, richtig: r, antworten: antworten(r, nahe) };
      } });
    }

    /* ---------------------------------------------------- Wissens-Quiz (3.5) */
    async function wissensQuiz() {
      let fragen = QUIZ.map(([frage, richtig, falsch]) => ({ frage, richtig, falsch }));
      try { fragen = fragen.concat((await api.hole("/api/inhalte")).quiz || []); } catch (_) { /* nur die eingebauten */ }
      let stapel = [];
      quiz({ titel: "Wissens-Quiz", art: "einmaleins", thema: "wissen", naechste: () => {
        if (!stapel.length) stapel = mische(fragen);            /* jede Frage einmal, dann neu gemischt */
        const q = stapel.pop();
        return { frage: q.frage, richtig: q.richtig, antworten: mische([q.richtig, ...q.falsch]) };
      } });
    }

    /* ---------------------------------------------------- 8.0.98: Englisch - Wortschatz, Grammatik, Lernkartei, Schulwörter */
    let kartei = [], schulWoerter = [], mikroAus = null;   /* mikroAus: Mikro beim Schließen sicher freigeben */
    const karteiLaden = () => api.hole?.("/api/lernen/kartei").then((d) => { kartei = d.woerter || []; }).catch(() => {});
    api.hole?.("/api/inhalte").then((d) => { schulWoerter = Array.isArray(d.englisch) ? d.englisch : []; }).catch(() => {});
    karteiLaden();
    const karteiMelden = (aufgabe, ok) => { if (aufgabe.wort) api.sende("/api/lernen/kartei", { en: aufgabe.wort.en, de: aufgabe.wort.de, ok }).catch(() => {}); };
    function englischWahl() {
      punkte.textContent = "";
      karteiLaden().then(() => { if (modus?.englischMenue && kartei.length && !modus.mitKartei) englischWahl(); });
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: "🇬🇧 Englisch – was üben wir?" }));
      inhalt.replaceChildren(spalte);
      modus = menue(spalte, [
        { text: "🖼️ Wörter mit Bildern", aktion: englischThemen },
        { text: "🧱 Sätze und Grammatik", aktion: englischGrammatik },
        { text: "🎤 Nachsprechen", aktion: () => englischThemen(true) },
        ...(kartei.length ? [{ text: `🔁 Wiederholen (${kartei.length} ${kartei.length === 1 ? "Wort" : "Wörter"})`, aktion: englischKartei }] : []),
        ...(schulWoerter.length ? [{ text: `📝 Wörter aus der Schule (${schulWoerter.length})` + sterneText("en:schule"), aktion: englischSchule }] : []),
      ]);
      modus.unter = true; modus.englischMenue = true; modus.mitKartei = kartei.length > 0;
      modus.zurueck = hauptmenue;
    }
    const themaSterne = (t) => Math.max(0, ...STUFEN.map(([s]) => (sterneStand[`en:${t.id}:${s}`] ? s : 0)));
    function englischThemen(sprechen = false) {
      punkte.textContent = sprechen ? "🎤 Nachsprechen – welches Thema?" : "";
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: "Welches Thema?" }));
      inhalt.replaceChildren(spalte);
      modus = menue(spalte, THEMEN.map((t) => ({ text: `${t.symbol} ${t.name}` + (themaSterne(t) ? "  " + "⭐".repeat(themaSterne(t)) : ""), aktion: () => (sprechen ? nachsprechen(t) : englischStufe(t)) })));
      modus.unter = true; modus.zurueck = englischWahl;
    }
    function englischStufe(t) {
      punkte.textContent = "";
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: `${t.symbol} ${t.name} – ${t.woerter.length} Wörter` }));
      inhalt.replaceChildren(spalte);
      const zur = () => englischStufe(t);
      modus = menue(spalte, STUFEN.map(([s, name]) => ({ text: name + sterneText(`en:${t.id}:${s}`),
        aktion: () => quiz({ titel: `${t.name} ${"⭐".repeat(s)}`, art: "englisch", thema: `en:${t.id}:${s}`, naechste: themaRunde(t, s), zurueck: zur, nachAntwort: karteiMelden }) })));
      modus.unter = true; modus.zurueck = englischThemen;
    }
    function englischGrammatik() {
      punkte.textContent = "";
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text: "Sätze und Grammatik" }));
      inhalt.replaceChildren(spalte);
      modus = menue(spalte, GRAMMATIK.map((g) => ({ text: `${g.symbol} ${g.name}` + sterneText(`en:gr:${g.id}`), aktion: () => erklaerKarte(g) })));
      modus.unter = true; modus.zurueck = englischWahl;
    }
    /* Erst die Erklärkarte (kurz, groß), dann die Aufgaben */
    function erklaerKarte(g) {
      punkte.textContent = "Erst kurz lesen, dann üben";
      const spalte = el("div", { class: "lq-ende lq-erklaer" }, el("div", { class: "lq-frage", text: `${g.symbol} ${g.name}` }),
        ...g.erklaerung.map((z) => el("p", { text: z })));
      inhalt.replaceChildren(spalte);
      modus = menue(spalte, [{ text: "▶ Los geht's", aktion: () => quiz({ titel: g.name, art: "englisch", thema: `en:gr:${g.id}`, naechste: grammatikRunde(g), zurueck: englischGrammatik }) },
                             { text: "‹ Zurück", aktion: englischGrammatik }]);
      modus.unter = true; modus.zurueck = englischGrammatik;
    }
    /* 8.0.102: Nachsprechen - Bild und Wort erscheinen, das Kind sagt es laut. Es zählt nur, DASS gesprochen wurde
       (keine Spracherkennung, nichts wird aufgenommen). OK = weiter ohne Sprechen, STOP = zurück. */
    async function nachsprechen(t) {
      const mik = await mikroOeffnen();
      if (mik) mikroAus = () => { clearInterval(uhr); mik.stopp(); mikroAus = null; };
      if (!mik) { api.hinweis?.("🎤 Kein Mikro gefunden – steckt das USB-Mikro am Fernseher?", 5000); ton("fehler"); return; }
      const woerter = t.woerter.map((w) => [Math.random(), w]).sort((a, b) => a[0] - b[0]).map((x) => x[1]).slice(0, RUNDE_N);
      let nr = 0, gesprochen = 0, geschafft = 0, fertigBis = 0, uhr = null;
      const bildBox = el("div", { class: "lern-bildtext" }), wort = el("div", { class: "lq-frage" }), de = el("p", { class: "leise" });
      const balken = el("div", { class: "lq-sprech" }, el("i")), satz = el("p", { class: "punkte" });
      box.classList.add("lernen");
      inhalt.replaceChildren(el("div", { class: "lq-wurzel" }, el("div", { class: "lq-karte" }, bildBox, wort, de), balken, satz));
      hilfe.textContent = "Sag das Wort laut · OK weiter · STOP Zurück";
      const zeige = () => {
        const [b, en, d] = woerter[nr];
        bildBox.textContent = b; wort.textContent = en; de.textContent = d;
        satz.textContent = "🎤 Sag es laut!"; gesprochen = 0; fertigBis = 0;
        punkte.textContent = `🎤 ${t.name} · Wort ${nr + 1} von ${woerter.length}`;
      };
      const weiter = () => { nr++; if (nr >= woerter.length) return ende(); zeige(); };
      const ende = () => {
        mikroAus?.();
        api.sende("/api/lernen/runde", { thema: `en:sprechen:${t.id}`, name: `Nachsprechen ${t.name}`, richtig: geschafft, gesamt: woerter.length }).catch(() => {});
        if (geschafft === woerter.length) konfetti(box);
        const spalte = el("div", { class: "lq-ende" }, el("div", { class: "lq-frage", text: `${geschafft} von ${woerter.length} Wörtern laut gesagt!` }));
        inhalt.replaceChildren(spalte);
        modus = menue(spalte, [{ text: "🔁 Nochmal", aktion: () => nachsprechen(t) }, { text: "‹ Zurück", aktion: () => englischThemen(true) }]);
        modus.unter = true; modus.zurueck = () => englischThemen(true);
      };
      zeige();
      uhr = setInterval(() => {                             /* 10-mal je Sekunde reicht (Pi 3) */
        const w = mik.lies();
        if (fertigBis) { if (performance.now() > fertigBis) weiter(); return; }
        if (w.spricht) gesprochen += 0.1;
        balken.firstChild.style.width = `${Math.min(100, gesprochen / 0.4 * 100)}%`;
        if (gesprochen >= 0.4) { geschafft++; ton("sieg"); satz.textContent = "✔ Super gesagt!"; fertigBis = performance.now() + 1100; }
      }, 100);
      modus = { unter: true, zurueck: () => { mikroAus?.(); englischThemen(true); }, taste(k) {
        if (k === "Enter" || k === " ") { if (!fertigBis) { ton("bewegen"); weiter(); } return true; }
        return false;
      } };
    }
    function englischKartei() {
      quiz({ titel: "Wiederholen", art: "englisch", thema: "en:kartei", naechste: eigeneRunde(kartei), anzahl: Math.min(RUNDE_N, Math.max(4, kartei.length)),
             zurueck: englischWahl, nachAntwort: karteiMelden });
    }
    function englischSchule() {
      quiz({ titel: "Wörter aus der Schule", art: "englisch", thema: "en:schule", naechste: eigeneRunde(schulWoerter), zurueck: englischWahl, nachAntwort: karteiMelden });
    }

    hauptmenue();
    return {
      taste(t) {
        if (modus?.taste(t)) return true;
        if ((t === "Escape" || t === "Backspace") && modus?.unter) { (modus.zurueck || hauptmenue)(); return true; }
        return false;
      },
      schliesse() { mikroAus?.(); },
    };
  },
};
