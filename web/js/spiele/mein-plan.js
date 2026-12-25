/* FernsehFranzi 9 - Mein Tag, Reiter „Meins“ (ab Stufe „Jugend“): eigene Aufgaben und Gewohnheiten, Prüfungen mit Countdown,
 * Lern-Timer mit Pausen und was Mama und Papa davon sehen.
 *
 * meintag.js zeichnet die Zeilen und gibt Tasten weiter; dieses Modul sagt, was in den Zeilen steht und was OK tut.
 * Unterseiten (Neu, Löschen, Lernen …) sind nur andere Zeilen; STOP führt von dort zurück zur Übersicht. */
import { el, bild, protokoll } from "../gemeinsam.js";
import { ton } from "./kern.js";
import { namensTastatur } from "./huepfen-highscore.js";

const RUNDEN = 4;                                                /* danach ist Schluss, auch wenn niemand mehr davor sitzt */
const TIMER = [[25, 5, "Der Klassiker"], [45, 10, "Für lange Themen"], [15, 5, "Für zwischendurch"]];
const SEHEN = [["listen", "Meine Listen", "📋"], ["pruefungen", "Meine Prüfungen", "🎓"], ["lernen", "Meine Lernzeit", "⏱️"]];
const dauer = (min) => (min >= 60 ? `${Math.floor(min / 60)} h ${min % 60} min` : `${min} min`);
const inTagen = (n) => (n === 0 ? "heute" : n === 1 ? "morgen" : `in ${n} Tagen`);
const plus = (iso, n) => { const [j, m, t] = iso.split("-").map(Number), d = new Date(j, m - 1, t + n, 12); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
const abstand = (von, bis) => Math.round((new Date(`${bis}T12:00:00`) - new Date(`${von}T12:00:00`)) / 86400000);
const lang = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
const uhrText = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

/** rahmen: { api, zeige(wahl), senden(tun), timer(an), inhalt, hilfe(text), scheibe } */
export function meinPlan({ api, zeige, senden, timer, inhalt, hilfe, scheibe }) {
  const p = { d: null, seite: "start", datum: "", fach: "", weg: null };
  const geh = (seite, wahl = 0) => { p.seite = seite; ton("ok"); zeige(wahl); };
  const aendern = (was) => senden(async () => { p.d = await api.sende("/api/meintag/plan", was); });

  function schreiben(titel, fertig, start = "") {
    const feld = el("div", { class: "mt-tastatur" });
    inhalt.replaceChildren(feld);
    hilfe("OK Buchstabe nehmen · STOP löschen");
    const zu = () => timer(null);
    const taste = namensTastatur(feld, { titel, start, max: 40, mehr: "1234567890.?!", hinweis: "Pfeile wählen · STOP bei leerem Feld geht zurück · Fertig speichert",
      ok: (text) => { zu(); fertig(text); }, abbruch: () => { zu(); zeige(); } });
    timer({ stopp() { /* nichts läuft */ }, taste });
  }
  async function neu(art, text) {
    if (await aendern({ tun: "neu", art, text })) { p.seite = "start"; ton("ok"); zeige(p.d.punkte.length - 1); }
    else schreiben(art === "aufgabe" ? "Was willst du erledigen?" : "Was willst du jeden Tag tun?", (x) => neu(art, x), text);       /* das Getippte bleibt */
  }

  const SEITEN = {
    start: () => [
      ...p.d.punkte.map((x) => ({ text: x.text, symbol: "", erledigt: x.erledigt, chip: x.art === "gewohnheit" ? (x.serie > 1 ? `🔥 ${x.serie} Tage` : "jeden Tag") : "",
        wort: x.erledigt ? "Für heute erledigt" : x.art === "gewohnheit" ? "Gewohnheit" : "Aufgabe", bild: x.art === "gewohnheit" ? "🔁" : "📌",
        unter: x.erledigt ? "OK nimmt den Haken zurück" : "OK hakt ab",
        tun: async () => { if (await aendern({ tun: "haken", id: x.id, an: !x.erledigt })) { ton(x.erledigt ? "bewegen" : "ok"); const w = p.d.punkte.findIndex((y) => !y.erledigt); zeige(!x.erledigt && w >= 0 ? w : undefined); } } })),
      { text: "Lernen", symbol: "⏱️", ohne: true, chip: `heute ${dauer(p.d.lernen.heute_min)}`, wort: "Lern-Timer mit Pausen", unter: `Diese Woche: ${dauer(p.d.lernen.woche_min)}`, tun: () => geh("lernen") },
      ...p.d.pruefungen.map((x) => ({ text: x.text, symbol: "🎓", ohne: true, chip: inTagen(x.tage), wort: `Prüfung ${inTagen(x.tage)}`, unter: `${lang(x.datum)} · OK: dafür lernen`, tun: () => geh("lernen") })),
      { text: "Neu", symbol: "➕", ohne: true, wort: "Eintragen", unter: "Aufgabe, Gewohnheit oder Prüfung", tun: () => geh("neu") },
      ...(p.d.punkte.length || p.d.pruefungen.length ? [{ text: "Löschen", symbol: "🗑️", ohne: true, wort: "Aufräumen", unter: "Einen Eintrag wegnehmen", tun: () => geh("loeschen") }] : []),
      { text: "Was Mama und Papa sehen", symbol: "🤝", ohne: true, chip: ((n) => (n ? `${n} von 3` : "nichts"))(SEHEN.filter(([k]) => p.d.teilen[k]).length),
        wort: "Du entscheidest", unter: "Nur was du freigibst, steht auf der Eltern-Seite", tun: () => geh("sehen") }],
    neu: () => [
      { text: "Aufgabe", symbol: "📌", wort: "Neu", unter: "Einmal erledigen, morgen ist sie weg", tun: () => schreiben("Was willst du erledigen?", (x) => neu("aufgabe", x)) },
      { text: "Gewohnheit", symbol: "🔁", wort: "Neu", unter: "Jeden Tag, mit Tagen am Stück", tun: () => schreiben("Was willst du jeden Tag tun?", (x) => neu("gewohnheit", x)) },
      { text: "Prüfung", symbol: "🎓", wort: "Neu", unter: "Mit Countdown bis zum Termin", tun: () => schreiben("Welche Prüfung?", (x) => { p.fach = x; p.datum = plus(p.d.datum, 7); geh("datum"); }) }],
    datum: () => [{ text: "Speichern", symbol: "🎓", wort: `${p.fach} · ${inTagen(abstand(p.d.datum, p.datum))}`, gross: lang(p.datum), unter: "← → Tag · ↑ ↓ Woche · OK speichert",
      tun: async () => { if (await aendern({ tun: "pruefung", text: p.fach, datum: p.datum })) geh("start", p.d.punkte.length); } }],
    loeschen: () => [...p.d.punkte.map((x) => [x, x.art === "gewohnheit" ? "🔁" : "📌", ""]), ...p.d.pruefungen.map((x) => [x, "🎓", inTagen(x.tage)])].map(([x, symbol, chip]) => (
      { text: x.text, symbol, chip, wort: "Löschen", unter: "OK wählt aus, danach kommt noch eine Frage", tun: () => { p.weg = x; geh("sicher"); } })),
    sicher: () => [
      { text: "Behalten", symbol: "↩️", wort: "Wirklich löschen?", gross: p.weg.text, unter: "", tun: () => geh("loeschen") },
      { text: "Löschen", symbol: "🗑️", wort: "Wirklich löschen?", gross: p.weg.text, unter: "Das lässt sich nicht zurückholen", tun: async () => { if (await aendern({ tun: "weg", id: p.weg.id })) geh("start"); } }],
    sehen: () => SEHEN.map(([k, text, symbol]) => ({ text, symbol, haken: true, erledigt: p.d.teilen[k], ruhig: true, chip: p.d.teilen[k] ? "sichtbar" : "nur für dich", wort: "Was Mama und Papa sehen",
      unter: p.d.teilen[k] ? "OK macht es wieder privat" : "OK gibt es frei", tun: async () => { if (await aendern({ tun: "teilen", was: k, an: !p.d.teilen[k] })) { ton("ok"); zeige(); } } })),
    lernen: () => TIMER.map(([l, pause, wann]) => ({ text: `${l} Minuten lernen, ${pause} Minuten Pause`, symbol: "⏱️", wort: wann, gross: `${l} / ${pause}`, unter: `Bis zu ${RUNDEN} Runden, STOP beendet`, tun: () => lernen(l, pause) })),
  };

  /* ------------------------------------------------ Lern-Timer: lernen, Pause, lernen … gezählt wird nur das Lernen */
  function lernen(lernMin, pauseMin) {
    const t = { runde: 1, pause: false, beginn: Date.now(), offen: 0, uhr: 0, zu: false, fertig: false };
    const laenge = () => (t.pause ? pauseMin : lernMin) * 60;
    const sch = scheibe(1, "0:00", "gross"), rest = sch.querySelector(".mt-scheibe-rest"), zahl = sch.querySelector(".mt-scheibe-text");
    const titel = el("span"), satz = el("div", { class: "mt-timer-text" }), symbol = el("span", { class: "mt-plan-symbol" });
    inhalt.replaceChildren(el("div", { class: "mt-timer mt-lernen" }, el("div", { class: "mt-timer-titel" }, symbol, titel), el("div", { class: "mt-timer-mitte" }, sch), satz));
    const gelaufen = () => Math.max(0, Math.min(laenge(), Math.floor((Date.now() - t.beginn) / 1000)));
    async function melden() {                                    /* Netz kurz weg: die Zeit geht mit der nächsten Meldung mit */
      while (t.offen >= 30) {
        const sekunden = Math.min(3600, t.offen);
        t.offen -= sekunden;
        try { p.d = await api.sende("/api/meintag/plan", { tun: "lernen", sekunden }); }
        catch (f) { t.offen += sekunden; protokoll("/api/meintag/plan")(f); if (t.zu) api.hinweis("Die Lernzeit ließ sich nicht speichern.", 5000); return; }
      }
    }
    function abschnitt() {
      symbol.replaceChildren(bild(t.pause ? "☕" : "📚"));
      titel.textContent = t.pause ? "Pause" : `Lernen · Runde ${t.runde} von ${RUNDEN}`;
      satz.textContent = t.pause ? "Steh kurz auf, trink etwas." : `Danach ${pauseMin} Minuten Pause`;
      sch.classList.toggle("pause", t.pause);
      hilfe(t.pause ? "OK weiterlernen · STOP beenden" : "OK jetzt Pause · STOP beenden");
    }
    function weiter() {
      if (!t.pause) t.offen += gelaufen();
      const ende = !t.pause && t.runde >= RUNDEN;
      ton(ende ? "sieg" : t.pause ? "ok" : "stern");
      if (ende) { beenden(); return; }
      if (t.pause) t.runde += 1; else melden();
      t.pause = !t.pause;
      t.beginn = Date.now();
      abschnitt();
      zeichnen();
    }
    function zeichnen() {
      const r = laenge() - gelaufen();
      rest.setAttribute("stroke-dasharray", `${(100 * r / laenge()).toFixed(2)} 100`);
      zahl.textContent = uhrText(r);
      if (r === 0) weiter();
    }
    const stopp = () => {                                        /* auch wenn die Seite von außen zugeht: das Gelernte zählt */
      if (t.zu) return Promise.resolve();
      clearInterval(t.uhr);
      if (!t.pause && !t.fertig) t.offen += gelaufen();
      t.zu = true;
      return melden();
    };
    async function beenden() {
      t.fertig = true;
      const gesendet = stopp();
      timer(null);
      p.seite = "start";
      zeige(p.d.punkte.length);
      await gesendet;
      zeige();
    }
    t.uhr = setInterval(zeichnen, 1000);
    timer({ stopp, abbrechen: () => { if (!t.pause) t.offen += gelaufen(); beenden(); }, frueh: weiter });
    abschnitt();
    zeichnen();
    ton("ok");
  }

  return {
    da: () => Boolean(p.d),
    /** Beim Laden darf nie ein älterer Stand einen neueren überschreiben: Den prüft ``gilt``. */
    async laden(gilt) { const d = await api.hole("/api/meintag/plan"); if (gilt()) p.d = d; },
    stand: () => [p.d, p.seite, p.datum],
    anfang() { p.seite = "start"; },
    hilfe: () => (p.seite === "start" ? "← → Liste · ↑ ↓ wählen · OK öffnen oder abhaken · STOP zurück"
      : p.seite === "datum" ? "← → Tag · ↑ ↓ Woche · OK speichern · STOP zurück" : "↑ ↓ wählen · OK nehmen · STOP zurück"),
    zeilen: () => SEITEN[p.seite](),
    /** Pfeile beim Datum; auf Unterseiten bleibt ← → auf der Seite */
    taste(t) {
      if (p.seite === "datum" && t.startsWith("Arrow")) {
        const n = plus(p.datum, { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[t]), a = abstand(p.d.datum, n);
        if (a < 0 || a > 366) ton("anschlag"); else { p.datum = n; ton("bewegen"); zeige(0); }
        return true;
      }
      return p.seite !== "start" && (t === "ArrowLeft" || t === "ArrowRight");
    },
    zurueck() {
      if (p.seite === "start") return false;
      ton("bewegen");
      p.seite = p.seite === "sicher" ? "loeschen" : p.seite === "datum" ? "neu" : "start";
      zeige(0);
      return true;
    },
  };
}
