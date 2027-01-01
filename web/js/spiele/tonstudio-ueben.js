/* FernsehFranzi 9 - Übungsraum: Tagesplan (10 Minuten), Metronom, Tempo-Trainer und Fortschritt.
 * Der Plan und alle Zahlen kommen vom Server (/api/ueben). Gemeldet wird nur Zeit, in der wirklich etwas passiert (uebungsuhr). */
import { el, protokoll } from "../gemeinsam.js";
import { waehlbar } from "../bausteine.js";
import { ton } from "./kern.js";
import { kachel, zeichen, zeichenKnopf, datum, mehrzahl, leer } from "./tonstudio-rahmen.js";
import { anschlagHoerer, bassHoeren } from "./bass-audio.js";
import { auswerten } from "./bass-rhythmus.js";
import { seiten, teil } from "./musikstudio.js";

const PAUSE_MS = 45000;                       /* länger still: das zählt nicht als Üben */
const TEMPO = [40, 220];
const klemme = (x, [von, bis] = TEMPO) => Math.max(von, Math.min(bis, x));
const NAMEN = { stimmen: "Bass stimmen", aufwaermen: "Aufwärmen", neues: "Bass-Abenteuer", song: "Songs", frei: "Freies Üben" };

/* ------------------------------------------------------------ Zeit messen und melden */
export function uebungsuhr(st, was) {
  let zuletzt = performance.now(), ms = 0;
  const regung = () => { const t = performance.now(); ms += Math.min(t - zuletzt, PAUSE_MS); zuletzt = t; };
  anschlagHoerer.add(regung);
  return { regung, ende(mehr = {}) { regung(); anschlagHoerer.delete(regung); return ms >= 5000 ? melden(st, { was, sekunden: Math.round(ms / 1000), ...mehr }) : null; } };
}
async function melden(st, was) {
  try {
    const d = await st.api.sende("/api/ueben", was);
    if (st.zu) return;
    if (d.plan_geschafft) st.api.hinweis(d.diamant ? "Übungsplan geschafft! Dafür gibt es einen Diamanten." : "Übungsplan für heute geschafft!", 5000);
    else if (d.neu?.length) st.api.hinweis(`Schritt geschafft: ${NAMEN[d.neu[0]]}`);
  } catch (e) { protokoll("/api/ueben")(e); }
}

/* ------------------------------------------------------------ Der Raum */
export async function raumUeben(st, ich) {
  await st.wartet;
  const [d, m] = await Promise.all([st.api.hole("/api/ueben"), st.api.hole("/api/musikstudio")]);
  st.sachlich = Boolean(m.sachlich);
  const bass = m.teile.find((t) => t.teil === "bass"), zu = bass && !bass.frei ? bass.grund || "Gerade nicht frei" : "", farbe = "#d9743f";
  const s = st.baue(ich, { ort: "Mein Musikstudio", titel: "Üben", klasse: "tn-ueben",
    marken: [["ziel", `Diese Woche ${d.tage_geuebt} von ${mehrzahl(d.ziel, "Tag", "Tagen")}`], ...(d.serie > 1 ? [["stern", `${d.serie} Wochen dabei`]] : [])] });
  if (!s) return;
  const mitBass = (extra) => (bass ? teil(st, bass, extra) : (st.api.hinweis("Das Bass-Abenteuer ist hier nicht eingerichtet."), ton("fehler")));
  const TUN = {
    stimmen: () => mitBass({ start: "stimmen", was: "stimmen" }),
    aufwaermen: () => st.oeffne(seiten.tempo, { was: "aufwaermen" }),
    neues: () => mitBass({ was: "neues" }),
    song: (x) => mitBass(x.song ? { start: "buehne", song: x.song } : { was: "song" }),
  };
  const schritte = d.heute.schritte, naechster = schritte.find((x) => !x.fertig);
  const plan = el("section", { class: "b-karte tn-plan" }, el("h2", { text: d.heute.geschafft ? "Für heute geschafft" : "Dein Plan für heute: 10 Minuten" }),
    ...schritte.map((x, i) => {
      const anteil = x.fertig ? 1 : Math.min(1, x.sekunden / x.soll);
      const k = el("div", { class: "tn-schritt" + (x.fertig ? " fertig" : "") }, el("div", { class: "tn-nr" }, x.fertig ? zeichen("haken") : el("b", { text: i + 1 })),
        el("div", { class: "tn-text" }, el("b", { text: x.titel }), el("span", { text: x.text }), el("div", { class: "tn-balken" }, el("i", { style: `transform:scaleX(${anteil})` }))),
        el("span", { class: "tn-rechts", text: x.fertig ? "fertig" : `${Math.max(1, Math.ceil((x.soll - x.sekunden) / 60))} min` }));
      k.dataset.merk = "plan-" + x.was;
      if (x === naechster) k.dataset.erst = "";
      return waehlbar(k, () => { ton("ok"); TUN[x.was](x); });
    }),
    d.belohnung && !d.heute.geschafft ? el("p", { class: "tn-klein", text: "Alle vier Schritte bringen einen Diamanten." }) : null);
  const tuer = (symbol, name, zusatz, merk, ok, sperre = "") => kachel({ symbol, name, zusatz, merk, ok, farbe, quer: true, grund: sperre });
  s.inhalt.append(el("div", { class: "tn-zwei" }, plan, el("div", { class: "tn-tuerliste" },
    ...(bass ? [tuer("gitarre", "Bass-Abenteuer", "Missionen und Spiele", "abenteuer", () => mitBass({ was: "neues" }), zu),
      tuer("band", "Bass-Bühne", "Songs am Bass mitspielen", "buehne", () => mitBass({ start: "buehne" }), zu),
      tuer("trommel", "Jam-Keller", "Frei mit der Band spielen", "jam", () => mitBass({ start: "jam", was: "frei" }), zu),
      tuer("stimmen", "Stimmgerät", "Saite für Saite", "stimmen", () => mitBass({ start: "stimmen", was: "stimmen" }), zu)] : []),
    tuer("metronom", "Metronom", "Der Klick zum Üben", "metronom", () => st.oeffne(seiten.metronom)),
    tuer("tempo", "Tempo-Trainer", "Jede Runde schneller", "tempo", () => st.oeffne(seiten.tempo)),
    bass ? tuer("buch", "Songbuch", "Tabs, Akkorde, Videos", "songbuch", () => mitBass({ start: "songbuch" }), zu) : null,
    tuer("statistik", "Fortschritt", `${d.gesamt_min} Minuten geübt`, "fortschritt", () => st.oeffne(seiten.fortschritt)))));
  st.fokus(ich);
}

/* ------------------------------------------------------------ Klick
 * Die Schläge stehen 120 ms im Voraus im Audio-Kalender, deshalb wackelt der Klick auch auf dem Pi 3 nicht. */
function klickwerk(beiSchlag) {
  const ac = new AudioContext();
  let uhr = 0, naechster = 0, nr = 0, tempo = 80, takt = 4, laeuft = false;
  const klick = (t, betont) => {
    const o = ac.createOscillator(), g = ac.createGain();
    o.frequency.value = betont ? 2400 : 1900;                          /* hoch: so verwechselt ihn die Bass-Erkennung nicht mit einer Saite */
    g.gain.setValueAtTime(betont ? 0.5 : 0.3, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.05);
    o.connect(g).connect(ac.destination); o.start(t); o.stop(t + 0.06);
  };
  const planen = () => {
    while (naechster < ac.currentTime + 0.12) {
      const n = nr++, wann = Math.max(0, (naechster - ac.currentTime) * 1000), um = performance.now() + wann;
      klick(naechster, n % takt === 0);
      setTimeout(() => { if (laeuft) beiSchlag(n, um); }, wann);
      naechster += 60 / tempo;
    }
  };
  return {
    get laeuft() { return laeuft; },
    setze(t, k = takt) { tempo = t; takt = k; },
    async start() { if (laeuft) return; laeuft = true; await ac.resume(); nr = 0; naechster = ac.currentTime + 0.15; clearInterval(uhr); uhr = setInterval(planen, 25); },
    stopp() { laeuft = false; clearInterval(uhr); ac.suspend().catch(() => {}); },
    zu() { laeuft = false; clearInterval(uhr); ac.close().catch(() => {}); },
  };
}
function lampen(n) {
  const k = el("div", { class: "tn-lampen" }), setze = (zahl) => k.replaceChildren(...Array.from({ length: zahl }, (_, i) => el("i", { class: i ? "" : "eins" })));
  setze(n);
  return { k, setze, zeige(i) { [...k.children].forEach((x, j) => x.classList.toggle("an", j === i)); } };
}

/* ------------------------------------------------------------ Metronom */
const TAKTE = [2, 3, 4, 6];
const LAUF_MAX_MS = 20 * 60 * 1000;           /* vergessen? dann ist nach 20 Minuten Ruhe */
export async function metronom(st, ich) {
  const d = await st.api.hole("/api/ueben");
  const s = st.baue(ich, { ort: "Üben", titel: "Metronom", klasse: "tn-metronom", tasten: [["OK", "drücken"], ["PLAY", "Start und Stopp"], ["STOP", "zurück"]] });
  if (!s) return;
  let tempo = klemme(d.tempo), takt = 4, seit = 0, gesamt = 0, ende = 0, tipp = [];
  const zahl = el("b", { class: "tn-tempo", text: tempo }), wort = el("p", { class: "leise" }), licht = lampen(takt);
  const werk = klickwerk((n) => licht.zeige(n % takt));
  const WORTE = [[60, "sehr langsam"], [80, "langsam"], [110, "gemütlich"], [140, "flott"], [180, "schnell"], [999, "rasend schnell"]];
  const zeige = () => { zahl.textContent = tempo; wort.textContent = WORTE.find(([b]) => tempo < b)[1]; werk.setze(tempo, takt); };
  const stelle = (n) => () => { tempo = klemme(tempo + n); zeige(); };
  const halt = () => { if (!werk.laeuft) return; werk.stopp(); licht.zeige(-1); gesamt += performance.now() - seit; clearTimeout(ende); los.setze("spielen", "Start"); };
  const schalte = () => {
    if (werk.laeuft) { halt(); return; }
    seit = performance.now(); werk.start(); ende = setTimeout(halt, LAUF_MAX_MS); los.setze("stopp", "Stopp");
  };
  const los = zeichenKnopf("spielen", "Start", schalte, "gross", "los");
  los.dataset.erst = "";
  const tippen = zeichenKnopf("tempo", "Tempo tippen", () => {
    const t = performance.now();
    tipp = tipp.length && t - tipp[tipp.length - 1] < 2000 ? [...tipp, t].slice(-6) : [t];
    if (tipp.length > 2) { tempo = klemme(Math.round(60000 * (tipp.length - 1) / (t - tipp[0]))); zeige(); }
    else st.api.hinweis("Drück OK im Takt, dann übernehme ich dein Tempo.");
  });
  const taktKnoepfe = TAKTE.map((n) => { const k = zeichenKnopf("metronom", `${n} Schläge`, () => { takt = n; licht.setze(n); taktKnoepfe.forEach((x, i) => x.classList.toggle("an", TAKTE[i] === n)); zeige(); }); k.classList.toggle("an", n === takt); return k; });
  s.inhalt.append(el("div", { class: "tn-pult" }, licht.k, el("div", { class: "tn-anzeige" }, zahl, el("span", { text: "Schläge pro Minute" }), wort),
    el("div", { class: "tn-reihe" }, ...[[-10, "− 10"], [-1, "− 1"]].map(([n, t]) => zeichenlos(t, stelle(n))), los, ...[[1, "+ 1"], [10, "+ 10"]].map(([n, t]) => zeichenlos(t, stelle(n)))),
    el("div", { class: "tn-reihe" }, ...taktKnoepfe, tippen)));
  zeige();
  st.fokus(ich);
  ich.taste = (t) => { if (["MediaPlayPause", "MediaPlay", "MediaPause", "p", "P"].includes(t)) { schalte(); return true; } return false; };
  ich.anhalten = halt;
  ich.ende = () => { halt(); werk.zu(); const sek = Math.round(gesamt / 1000); st.wartet = sek >= 5 ? melden(st, { was: "frei", sekunden: Math.min(sek, 1800) }) : null; };
}
const zeichenlos = (text, ok) => { const k = zeichenKnopf("neu", text, ok); k.firstChild.remove(); return k; };

/* ------------------------------------------------------------ Tempo-Trainer: vier Takte zum Klick, dann entscheidet dein Spiel */
const RUNDE = 16, SCHRITT = 5;
export async function tempoTrainer(st, ich, { was = "aufwaermen" } = {}) {
  const [d, b] = await Promise.all([st.api.hole("/api/ueben"), st.api.hole("/api/bass-abenteuer").catch(() => null)]);
  const s = st.baue(ich, { ort: "Üben", titel: "Tempo-Trainer", klasse: "tn-metronom", tasten: [["OK", "drücken"], ["PLAY", "Start und Stopp"], ["STOP", "zurück"]] });
  if (!s) return;
  let start = klemme(d.tempo, [40, 180]), tempo = start, runde = 0, gut = 0, gesamt = 0, seit = 0, griff = null, soll = [], treffer = [], anschlag = 0, bestes = 0, startet = false;
  const zahl = el("b", { class: "tn-tempo", text: tempo }), rat = el("p", { class: "tn-rat" }), licht = lampen(4), punkte = el("div", { class: "tn-runde" }, ...Array.from({ length: 4 }, () => el("i")));
  const werk = klickwerk((n, um) => {
    licht.zeige(n % 4);
    if (n < 4) { rat.textContent = `Gleich geht es los: ${4 - n}`; return; }
    const i = (n - 4) % RUNDE;
    if (i === 0 && n > 4) auswertung();
    if (i === 0) { soll = []; treffer = []; if (n === 4) rat.textContent = griff ? "Zupf bei jedem Klick einen Ton." : "Spiel bei jedem Klick einen Ton."; }
    soll.push({ t: um, spielen: true });
    [...punkte.children].forEach((p, j) => p.classList.toggle("an", j <= i / 4));
  });
  function auswertung() {
    runde++;
    let weiter = SCHRITT, text = `Runde ${runde} geschafft.`;
    if (griff) {
      const n = Math.min(RUNDE, auswerten(soll, treffer).treffer);
      if (n >= RUNDE * 0.75) { text = `${n} von ${RUNDE} im Takt. Jetzt etwas schneller.`; gut++; bestes = tempo; }
      else if (n >= RUNDE * 0.45) { weiter = 0; text = `${n} von ${RUNDE} im Takt. Gleiches Tempo noch einmal.`; }
      else { weiter = -SCHRITT; text = n ? `${n} von ${RUNDE} im Takt. Etwas langsamer, das wird.` : "Ich habe kaum Töne gehört. Etwas langsamer."; }
    } else bestes = tempo;
    tempo = klemme(tempo + weiter);
    werk.setze(tempo, 4);
    zahl.textContent = tempo;
    rat.textContent = text;
  }
  const halt = () => {
    if (!werk.laeuft) return;
    werk.stopp(); griff?.stopp?.(); griff = null; licht.zeige(-1); gesamt += performance.now() - seit;
    [...punkte.children].forEach((p) => p.classList.remove("an"));
    los.setze("spielen", "Start");
    rat.textContent = bestes ? `Stark! Bis Tempo ${bestes} hat es geklappt.` : "Pause. Mach weiter, wann du magst.";
  };
  const schalte = async () => {
    if (startet) return;
    if (werk.laeuft) { halt(); return; }
    startet = true;
    const g = await bassHoeren((e) => {
      if (e.art === "anschlag") anschlag = performance.now();
      else if (e.art === "ton" && anschlag && performance.now() - anschlag < 500) { treffer.push(anschlag); anschlag = 0; }   /* nur Töne zählen, nie der Klick selbst */
    }, { einmessung: b?.mikro || null });
    startet = false;
    if (!st.gilt(ich)) { g.stopp?.(); return; }
    griff = g.fehler ? null : g;
    seit = performance.now(); runde = 0; werk.setze(tempo, 4); werk.start(); los.setze("stopp", "Stopp");
    if (!griff) st.api.hinweis("Ohne Mikrofon höre ich nicht zu. Der Klick wird trotzdem jede Runde schneller.", 5000);
  };
  const los = zeichenKnopf("spielen", "Start", schalte, "gross", "los");
  los.dataset.erst = "";
  const stelle = (n) => () => { if (werk.laeuft) { st.api.hinweis("Das Tempo stelle ich beim Üben selbst. Erst Stopp drücken."); ton("fehler"); return; } start = tempo = klemme(tempo + n, [40, 200]); zahl.textContent = tempo; };
  rat.textContent = "Vier Takte lang spielen. Sitzt es, wird es schneller.";
  s.inhalt.append(el("div", { class: "tn-pult" }, licht.k, el("div", { class: "tn-anzeige" }, zahl, el("span", { text: "Schläge pro Minute" }), rat), punkte,
    el("div", { class: "tn-reihe" }, zeichenlos("− 5", stelle(-5)), los, zeichenlos("+ 5", stelle(5)))));
  st.fokus(ich);
  ich.taste = (t) => { if (["MediaPlayPause", "MediaPlay", "MediaPause", "p", "P"].includes(t)) { schalte(); return true; } return false; };
  ich.anhalten = halt;
  ich.ende = () => {
    halt(); werk.zu();
    const sek = Math.round(gesamt / 1000);
    st.wartet = sek >= 5 ? melden(st, { was, sekunden: Math.min(sek, 1800), tempo: klemme(bestes ? Math.max(start, bestes - 10) : start, [40, 180]) }) : null;
  };
}

/* ------------------------------------------------------------ Fortschritt */
const STUFEN = [["leicht", "Leicht"], ["mittel", "Mittel"], ["profi", "Profi"]];
export async function fortschritt(st, ich) {
  const d = await st.api.hole("/api/ueben");
  const s = st.baue(ich, { ort: "Üben", titel: "Fortschritt", klasse: "tn-fortschritt", marken: [["uhr", `${d.gesamt_min} Minuten insgesamt`]], tasten: [["↑ ↓", "blättern"], ["OK", "ändern"], ["STOP", "zurück"]] });
  if (!s) return;
  const TAG = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], heute = new Date().toLocaleDateString("sv-SE");
  const woche = el("section", { class: "b-karte" }, el("h3", { text: "Diese Woche" }), el("div", { class: "tn-woche" }, ...d.woche.map((x, i) =>
    el("div", { class: (x.minuten >= 5 ? "da" : "") + (x.datum === heute ? " heute" : "") }, el("span", { text: TAG[i] }), el("i", {}, x.minuten >= 5 ? zeichen("haken") : null), el("small", { text: x.minuten ? `${x.minuten} min` : "" })))));
  const max = Math.max(30, ...d.wochen.map((w) => w.minuten));
  const verlauf = el("section", { class: "b-karte" }, el("h3", { text: "Minuten in den letzten 8 Wochen" }), el("div", { class: "tn-saeulen" }, ...d.wochen.map((w, i) =>
    el("div", {}, el("b", { text: w.minuten || "" }), el("i", { style: `height:${Math.max(w.minuten ? 4 : 1, 100 * w.minuten / max)}%` }), el("small", { text: i === d.wochen.length - 1 ? "jetzt" : datum(w.ab) })))));
  const arten = Object.entries(d.arten).filter(([, m]) => m > 0), am = Math.max(1, ...arten.map(([, m]) => m));
  const womit = el("section", { class: "b-karte" }, el("h3", { text: "Womit, letzte 4 Wochen" }), arten.length ? el("div", { class: "tn-anteile" }, ...arten.map(([a, m]) =>
    el("div", {}, el("span", { text: NAMEN[a] }), el("i", {}, el("i", { style: `width:${100 * m / am}%` })), el("b", { text: `${m} min` })))) : el("p", { class: "leise", text: "Hier steht bald, was du geübt hast." }));
  const ziel = kachel({ symbol: "ziel", quer: true, name: `Wochenziel: ${mehrzahl(d.ziel, "Tag", "Tage")}`, zusatz: d.serie > 1 ? `Schon ${d.serie} Wochen geschafft` : "Eine Woche Pause ist erlaubt", merk: "ziel", ok: () => st.dialog({
    titel: "An wie vielen Tagen willst du üben?", text: "Fünf Minuten zählen schon als Tag.", wahl: Math.max(0, [2, 3, 4, 5].indexOf(d.ziel)),
    knoepfe: [2, 3, 4, 5].map((n) => ({ text: `${n} Tage`, ok: async () => { try { await st.api.sende("/api/ueben/ziel", { tage: n }); st.neu(ich); } catch (e) { st.fehler(e); } } })) }) });
  const songs = el("div", { class: "tn-songs", "data-rollt": "" }, ...(d.songs.length ? d.songs.map((x) => {
    const k = el("div", { class: "tn-song" }, el("div", { class: "tn-text" }, el("b", { text: x.titel }), el("span", { text: [x.mal ? `${x.mal}-mal gespielt` : "", x.zuletzt ? `zuletzt ${datum(x.zuletzt)}` : ""].filter(Boolean).join(" · ") || "Von früher" })),
      el("div", { class: "tn-stufen" }, ...STUFEN.map(([id, name]) => el("div", {}, el("small", { text: name }), el("span", {}, ...[1, 2, 3].map((n) => el("i", { class: n <= (x.sterne[id] || 0) ? "an" : "" })))))));
    k.dataset.merk = "song-" + x.id;
    return waehlbar(k, null);
  }) : [leer("Noch kein Song gespielt.", "Auf der Bass-Bühne geht es los.", st.sachlich)]));
  s.inhalt.append(el("div", { class: "tn-zwei" }, el("div", { class: "tn-spalte" }, woche, verlauf, womit, ziel), el("section", { class: "tn-spalte" }, el("h2", { text: "Deine Songs" }), songs)));
  st.fokus(ich);
}
