/* 8.0.220: Vier in einer Reihe - 7 Spalten, 6 Reihen. ← → Spalte wählen, OK Stein fallen lassen.
   8.1 (A11): fünf Gegner mit klaren Stufen (Küken · Hase · Fuchs · Eule · Drache), die nacheinander frei werden (ein Sieg
   gegen den einen öffnet den nächsten). Neuer Rechenkern: Negamax mit Alpha-Beta auf einem Zahlenfeld, Sieg-Prüfung nur
   am letzten Stein, Mitte zuerst, schrittweise tiefer mit Zeitgrenze - der Drache denkt bis zu 9 Züge voraus, bleibt auf
   dem Pi 3 aber unter ~1,5 s (dann nimmt er den besten Zug der letzten fertigen Tiefe).
   Anpassung: Wer gegen einen Gegner mehrmals hintereinander verliert, bekommt einen etwas gemütlicheren Gegner
   (Patzer-Anteil steigt), ein Sieg setzt das zurück. Wer anfängt, wechselt jede Runde. Rekorde: Siege je Gegner,
   längste Siegesserie, schnellster Sieg. */
import { el } from "../gemeinsam.js";
import { kopf, ton, menue, konfetti } from "./kern.js";
import { eigeneBilder } from "./eigene-bilder.js";      /* Finale Runde: eigene Steine der Eltern (Ordner „vier“) */
import { gemalt } from "./spielgrafik.js";             /* v9 P19: gezeichnete Gegner, Steine und Brett */
import { stand, aendern, rekord, istFrei, freischalten, zaehle, schweben, banner, erfolg } from "./spielstand.js";

export const SPALTEN = 7, REIHEN = 6;
const DU = "🟡", TV = "🔴";
/* id, Name, Denktiefe, Patzer-Anteil (zufälliger Zug), Zeitgrenze ms, Wert für den Sticker (familie.ERFOLGE „vier“) */
export const STUFEN = [
  { id: "kueken", name: "🐣 Küken", tiefe: 1, patzer: 0.35, zeit: 200, wert: 1, spruch: "Piep! Ich übe noch." },
  { id: "hase", name: "🐰 Hase", tiefe: 2, patzer: 0.12, zeit: 300, wert: 2, spruch: "Ich bin flink – aber nicht immer schlau!" },
  { id: "fuchs", name: "🦊 Fuchs", tiefe: 4, patzer: 0.04, zeit: 600, wert: 4, spruch: "Ich habe ein paar Tricks auf Lager …" },
  { id: "eule", name: "🦉 Eule", tiefe: 6, patzer: 0, zeit: 900, wert: 6, spruch: "Ich denke sechs Züge voraus. Huhu!" },
  { id: "drache", name: "🐉 Drache", tiefe: 9, patzer: 0, zeit: 1400, wert: 8, spruch: "Nur die Mutigsten schlagen mich!" },
];
const RICHTUNGEN = [[1, 0], [0, 1], [1, 1], [1, -1]];
const SPIEL = "vier";

const at = (feld, x, y) => (x >= 0 && x < SPALTEN && y >= 0 && y < REIHEN ? feld[y * SPALTEN + x] : undefined);

/** Unterste freie Reihe einer Spalte (0 = oben) oder -1, wenn voll. */
export function freieReihe(feld, x) {
  for (let y = REIHEN - 1; y >= 0; y--) if (!feld[y * SPALTEN + x]) return y;
  return -1;
}

/** Sieger mit den vier Feldern, "unentschieden" oder null. */
export function sieger(feld) {
  for (let y = 0; y < REIHEN; y++) {
    for (let x = 0; x < SPALTEN; x++) {
      const wer = at(feld, x, y);
      if (!wer) continue;
      for (const [dx, dy] of RICHTUNGEN) {
        const linie = [0, 1, 2, 3].map((i) => [x + dx * i, y + dy * i]);
        if (linie.every(([a, b]) => at(feld, a, b) === wer)) return { wer, linie: linie.map(([a, b]) => b * SPALTEN + a) };
      }
    }
  }
  return feld.every(Boolean) ? { wer: "unentschieden", linie: [] } : null;
}

/* ------------------------------------------------------------------ Rechenkern
   Brett als Int8Array (1 = Fernseher, -1 = Kind, 0 = leer), Höhe je Spalte. */
const REIHENFOLGE = [3, 2, 4, 1, 5, 0, 6];   /* Mitte zuerst: Alpha-Beta schneidet dann mehr ab */
const FENSTER = (() => {                      /* alle 69 Vierer-Fenster als Feldnummern */
  const f = [];
  for (let y = 0; y < REIHEN; y++) for (let x = 0; x < SPALTEN; x++) for (const [dx, dy] of RICHTUNGEN) {
    const ex = x + dx * 3, ey = y + dy * 3;
    if (ex < 0 || ex >= SPALTEN || ey < 0 || ey >= REIHEN) continue;
    f.push([0, 1, 2, 3].map((i) => (y + dy * i) * SPALTEN + x + dx * i));
  }
  return f;
})();
const SIEG = 100000;

function vierAn(b, x, y, w) {                 /* liegt am Stein (x, y) eine Vierer-Reihe der Farbe w? */
  for (const [dx, dy] of RICHTUNGEN) {
    let n = 1;
    for (let s = 1; s < 4; s++) { const a = x + dx * s, c = y + dy * s; if (a < 0 || a >= SPALTEN || c < 0 || c >= REIHEN || b[c * SPALTEN + a] !== w) break; n++; }
    for (let s = 1; s < 4; s++) { const a = x - dx * s, c = y - dy * s; if (a < 0 || a >= SPALTEN || c < 0 || c >= REIHEN || b[c * SPALTEN + a] !== w) break; n++; }
    if (n >= 4) return true;
  }
  return false;
}
/* Bewertung aus Sicht von w: offene Dreier/Zweier, die Mitte zählt extra */
function bewerte(b, w) {
  let wert = 0;
  for (const f of FENSTER) {
    let mein = 0, dein = 0;
    for (const i of f) { const z = b[i]; if (z === w) mein++; else if (z === -w) dein++; }
    if (mein && dein) continue;
    if (mein) wert += mein === 3 ? 50 : mein === 2 ? 6 : 1;
    else if (dein) wert -= dein === 3 ? 60 : dein === 2 ? 7 : 1;
  }
  for (let y = 0; y < REIHEN; y++) wert += b[y * SPALTEN + 3] * w * 4;
  return wert;
}
function negamax(b, h, w, tiefe, alpha, beta, uhr) {
  if ((++uhr.knoten & 1023) === 0 && performance.now() > uhr.bis) uhr.aus = true;
  if (uhr.aus) return 0;
  let frei = 0;
  for (const x of REIHENFOLGE) {                          /* sofortiger eigener Sieg */
    if (h[x] >= REIHEN) continue;
    frei++;
    const y = REIHEN - 1 - h[x];
    b[y * SPALTEN + x] = w;
    const s = vierAn(b, x, y, w);
    b[y * SPALTEN + x] = 0;
    if (s) return SIEG + tiefe;
  }
  if (!frei) return 0;
  if (tiefe === 0) return bewerte(b, w);
  let bester = -Infinity;
  for (const x of REIHENFOLGE) {
    if (h[x] >= REIHEN) continue;
    const y = REIHEN - 1 - h[x];
    b[y * SPALTEN + x] = w; h[x]++;
    const v = -negamax(b, h, -w, tiefe - 1, -beta, -alpha, uhr);
    b[y * SPALTEN + x] = 0; h[x]--;
    if (uhr.aus) return 0;
    if (v > bester) bester = v;
    if (v > alpha) alpha = v;
    if (alpha >= beta) break;
  }
  return bester;
}

/** Spalte für den Fernseher. tiefe 1 gewinnt/blockt nur und spielt sonst zufällig.
    opt.patzer: Anteil zufälliger Züge (nach dem eigenen Sieg geprüft), opt.zeit: höchstens so viele ms rechnen. */
export function computerZug(feld, tiefe, zufall = Math.random, { patzer = 0, zeit = 1500 } = {}) {
  const b = new Int8Array(SPALTEN * REIHEN), h = new Int8Array(SPALTEN);
  feld.forEach((z, i) => { b[i] = z === TV ? 1 : z ? -1 : 0; });
  for (let x = 0; x < SPALTEN; x++) { let n = 0; for (let y = 0; y < REIHEN; y++) if (b[y * SPALTEN + x]) n++; h[x] = n; }
  const frei = REIHENFOLGE.filter((x) => h[x] < REIHEN);
  if (!frei.length) return -1;
  const probe = (x, w) => { const y = REIHEN - 1 - h[x]; b[y * SPALTEN + x] = w; const s = vierAn(b, x, y, w); b[y * SPALTEN + x] = 0; return s; };
  for (const x of frei) if (probe(x, 1)) return x;                       /* gewinnen */
  if (patzer > 0 && zufall() < patzer) return frei[Math.floor(zufall() * frei.length)];   /* gemütlicher Gegner */
  for (const x of frei) if (probe(x, -1)) return x;                      /* blocken */
  if (tiefe <= 1) return frei[Math.floor(zufall() * frei.length)];
  /* Züge, nach denen das Kind sofort gewinnt, nur nehmen, wenn es nichts anderes gibt */
  const sicher = frei.filter((x) => {
    if (h[x] + 1 >= REIHEN) return true;
    const y = REIHEN - 1 - h[x];
    b[y * SPALTEN + x] = 1; h[x]++;
    const schlecht = probe(x, -1);
    b[y * SPALTEN + x] = 0; h[x]--;
    return !schlecht;
  });
  /* etwas Abwechslung: gleich gute Züge in zufälliger Reihenfolge (die Mitte bleibt eher vorn - gut für Alpha-Beta) */
  const kandidaten = (sicher.length ? sicher : frei).map((x, i) => [x, i + zufall() * 2.5]).sort((p, q) => p[1] - q[1]).map(([x]) => x);
  if (kandidaten.length === 1) return kandidaten[0];
  const uhr = { bis: performance.now() + zeit, aus: false, knoten: 0 };
  let beste = kandidaten[0];
  for (let t = 1; t <= tiefe; t++) {                                     /* schrittweise tiefer, solange Zeit ist */
    let wertT = -Infinity, besteT = kandidaten[0];
    const reihe = [beste, ...kandidaten.filter((x) => x !== beste)];
    for (const x of reihe) {
      const y = REIHEN - 1 - h[x];
      b[y * SPALTEN + x] = 1; h[x]++;
      const v = -negamax(b, h, -1, t - 1, -Infinity, -wertT, uhr);
      b[y * SPALTEN + x] = 0; h[x]--;
      if (uhr.aus) break;
      if (v > wertT) { wertT = v; besteT = x; }
    }
    if (uhr.aus) break;
    beste = besteT;
    if (wertT >= SIEG) break;                                             /* sicherer Sieg gefunden */
  }
  return beste;
}

/* ------------------------------------------------------------------ Fortschritt */
/** Ist der Gegner frei? Küken immer, sonst nach einem Sieg gegen den davor. */
export const gegnerFrei = (i) => i === 0 || istFrei(SPIEL, STUFEN[i].id);
/** Patzer-Anteil mit Anpassung: je verlorener Runde in Folge etwas mehr (höchstens +0,24). */
export function patzerFuer(i) {
  const s = stand(SPIEL), folge = Math.min(3, s.zaehler["verloren-" + STUFEN[i].id] || 0);
  return Math.min(0.6, STUFEN[i].patzer + folge * 0.08);
}

export default {
  symbol: "🟡",
  oeffne(box, api) {
    const { inhalt, punkte } = kopf(box, "Vier in einer Reihe", "← → Spalte wählen · OK Stein fallen lassen · STOP zurück");
    gemalt(box, "brett");
    let modus = null, spiel = null, letzteWahl = null, warte = null, offen = true;
    const eigen = eigeneBilder("vier", () => spiel && zeige());
    const stein = (z) => el("span", { class: "vier-stein" }, eigen.knoten(z === DU ? "stein-du" : "stein-tv", z));

    function auswahl() {
      clearTimeout(warte); warte = null;
      spiel = null;
      const s = stand(SPIEL);
      const spalte = el("div", { class: "vp-wahl" }, el("p", { class: "punkte", text: "Gegen wen spielst du?" }));
      inhalt.replaceChildren(spalte);
      const eintraege = STUFEN.map((st, i) => {
        const frei = gegnerFrei(i), siege = s.zaehler["sieg-" + st.id] || 0;
        return { text: frei ? `${st.name}${siege ? `  🏆 ${siege}` : ""}` : `🔒 ${st.name.slice(st.name.indexOf(" ") + 1)}`,
          aktion: () => (frei ? starte({ stufe: i }) : (ton("fehler"), banner(box, `Erst ${STUFEN[i - 1].name} besiegen!`, "gesperrt"))) };
      });
      eintraege.push({ text: "👥 Zu zweit", aktion: () => starte({ zweit: true }) });
      modus = menue(spalte, eintraege);
      modus.knoepfe.forEach((k, i) => { if (i < STUFEN.length && !gegnerFrei(i)) k.classList.add("vp-zu"); });
      const serie = s.rekorde.serie;
      spalte.append(el("p", { class: "vp-leise", text: serie ? `🔥 Deine längste Siegesserie: ${serie}` : "Besiege einen Gegner, dann kommt der nächste dazu." }));
      punkte.textContent = "";
    }

    function starte(wahl) {
      clearTimeout(warte); warte = null;
      letzteWahl = wahl;
      modus = null;
      const zeiger = el("div", { class: "vier-zeiger" });
      const raster = el("div", { class: "vier-feld" });
      const zellen = Array.from({ length: SPALTEN * REIHEN }, () => { const z = el("div", { class: "zelle" }); raster.append(z); return z; });
      const pfeile = Array.from({ length: SPALTEN }, () => { const p = el("div"); zeiger.append(p); return p; });
      const st = wahl.zweit ? null : STUFEN[wahl.stufe];
      const gesicht = el("div", { class: "vp-gegner-bild", text: st ? st.name.split(" ")[0] : "👥" });
      const spruch = el("div", { class: "vp-spruch", text: st ? st.spruch : "Abwechselnd – wer schafft zuerst vier?" });
      const seite = el("div", { class: "vp-seite" }, gesicht, el("div", { class: "vp-gegner-name", text: st ? st.name.slice(st.name.indexOf(" ") + 1) : "Zu zweit" }), spruch);
      inhalt.replaceChildren(el("div", { class: "vp-buehne" }, seite, el("div", { class: "vier-brett" }, zeiger, raster)));
      /* wer anfängt, wechselt jede Runde (gemerkt) */
      const tvBeginnt = !wahl.zweit && aendern(SPIEL, (s) => { s.tvBeginnt = !s.tvBeginnt; return !s.tvBeginnt; });
      spiel = { feld: Array(SPALTEN * REIHEN).fill(null), zellen, pfeile, spalte: 3, dran: tvBeginnt ? TV : DU, aus: false, neu: -1, zuege: 0,
                spruch, gesicht, st, ...wahl };
      if (st) {
        const p = patzerFuer(wahl.stufe);
        if (p > st.patzer + 0.01) sag(`${st.name.split(" ")[0]} Ich spiele heute etwas gemütlicher.`);
      }
      zeige();
      if (tvBeginnt) tvZiehen();
    }
    function sag(text) { if (spiel?.spruch) spiel.spruch.textContent = text; }

    function zeige(linie = []) {
      spiel.zellen.forEach((z, i) => {
        const war = z.dataset.stein || "", jetzt = spiel.feld[i] || "";
        if (war !== jetzt) { z.replaceChildren(jetzt ? stein(jetzt) : ""); z.dataset.stein = jetzt; }
        z.classList.toggle("sieg", linie.includes(i));
        z.classList.toggle("neu", i === spiel.neu);
        if (i === spiel.neu) z.style.setProperty("--reihen", String(Math.floor(i / SPALTEN) + 1));
      });
      spiel.pfeile.forEach((p, x) => { p.replaceChildren(x === spiel.spalte && !spiel.aus && !warte && (spiel.zweit || spiel.dran === DU) ? stein(spiel.dran) : ""); });
      punkte.textContent = spiel.aus ? "" : spiel.zweit ? `${spiel.dran} ist dran` : spiel.dran === DU ? `Du bist dran ${DU}` : `${spiel.st.name.split(" ")[0]} überlegt …`;
      spiel.gesicht.classList.toggle("denkt", Boolean(warte));
    }

    function wirf(x, wer) {
      const y = freieReihe(spiel.feld, x);
      if (y < 0) return false;
      spiel.feld[y * SPALTEN + x] = wer;
      spiel.neu = y * SPALTEN + x;
      spiel.zuege++;
      ton("anschlag", { faktor: 1 + (REIHEN - y) * 0.12 });
      return true;
    }

    function tvZiehen() {
      zeige();
      warte = setTimeout(() => {
        if (!offen || !spiel || spiel.aus) { warte = null; return; }
        const i = spiel.stufe, st = STUFEN[i];
        const x = computerZug(spiel.feld, st.tiefe, Math.random, { patzer: patzerFuer(i), zeit: st.zeit });
        warte = null;
        if (!spiel || spiel.aus) return;
        wirf(x, TV);
        if (!pruefe()) { spiel.dran = DU; zeige(); }
      }, 450);
    }

    function setze() {
      if (spiel.aus || warte) return;
      if (!wirf(spiel.spalte, spiel.dran)) { ton("fehler"); sag("Die Spalte ist voll – nimm eine andere!"); return; }
      if (pruefe()) return;
      spiel.dran = spiel.dran === DU ? TV : DU;
      if (!spiel.zweit && spiel.dran === TV) tvZiehen(); else zeige();
    }

    function pruefe() {
      const s = sieger(spiel.feld);
      if (!s) return false;
      spiel.aus = true;
      zeige(s.linie);
      let text = "Unentschieden – das Brett ist voll!";
      if (s.wer !== "unentschieden") {
        text = spiel.zweit ? `${s.wer} gewinnt!` : s.wer === DU ? "Vier in einer Reihe – du hast gewonnen!" : `${spiel.st.name.split(" ")[0]} hat gewonnen!`;
        if (spiel.zweit || s.wer === DU) { ton("sieg"); konfetti(box); } else ton("verloren");
        if (spiel.zweit) erfolg(api, "duell", 1);
        else if (s.wer === DU) gewonnen(); else verloren();
      } else if (!spiel.zweit) sag("Gleich stark – nochmal?");
      const nach = spiel;
      setTimeout(() => {
        if (!offen || spiel !== nach) return;
        const ende = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text }));
        inhalt.replaceChildren(ende);
        const naechster = !spiel.zweit && s.wer === DU && spiel.stufe + 1 < STUFEN.length ? spiel.stufe + 1 : null;
        modus = menue(ende, [
          ...(naechster !== null ? [{ text: `Weiter: ${STUFEN[naechster].name}`, aktion: () => starte({ stufe: naechster }) }] : []),
          { text: "Nochmal", aktion: () => starte(letzteWahl) }, { text: "Andere Wahl", aktion: auswahl }]);
      }, 1800);
      return true;
    }

    function gewonnen() {
      const st = spiel.st, i = spiel.stufe;
      erfolg(api, "vier", st.wert);   /* art: "vier" - 8.0.227 */
      const siege = zaehle(SPIEL, "sieg-" + st.id);
      aendern(SPIEL, (s) => { s.zaehler["verloren-" + st.id] = 0; s.zaehler.folge = (s.zaehler.folge || 0) + 1; });
      const folge = stand(SPIEL).zaehler.folge;
      if (rekord(SPIEL, "serie", folge).neu && folge > 1) banner(box, `🔥 Neue Bestleistung: ${folge} Siege hintereinander!`);
      const schnell = rekord(SPIEL, "schnell-" + st.id, spiel.zuege, { kleiner: true });
      if (schnell.neu && schnell.alt !== undefined) banner(box, `⚡ Neuer Rekord: so schnell hast du ${st.name.split(" ")[0]} noch nie besiegt!`);
      if (i + 1 < STUFEN.length && freischalten(SPIEL, STUFEN[i + 1].id)) banner(box, `🔓 Neu: ${STUFEN[i + 1].name} will gegen dich spielen!`, "frei");
      sag(siege === 1 ? "Wow, du hast mich besiegt!" : `Schon ${siege}-mal besiegt – du bist richtig gut!`);
      schweben(box, "🏆", spiel.zellen[spiel.neu]);
    }
    function verloren() {
      const st = spiel.st;
      aendern(SPIEL, (s) => { s.zaehler["verloren-" + st.id] = (s.zaehler["verloren-" + st.id] || 0) + 1; s.zaehler.folge = 0; });
      sag(patzerFuer(spiel.stufe) > st.patzer ? "Gut gekämpft! Nächstes Mal spiele ich etwas gemütlicher." : "Gut gekämpft – probier's gleich nochmal!");
    }

    auswahl();
    return {
      taste(t) {
        if (modus) return modus.taste(t);
        if (!spiel) return false;
        if (t === "ArrowLeft" || t === "ArrowRight") {
          const x = spiel.spalte + (t === "ArrowLeft" ? -1 : 1);
          if (x < 0 || x >= SPALTEN) ton("anschlag"); else { spiel.spalte = x; ton("bewegen"); }
          zeige();
          return true;
        }
        if (t === "ArrowDown" || t === "Enter" || t === " ") { setze(); return true; }
        if (/^[1-7]$/.test(t)) { spiel.spalte = +t - 1; setze(); return true; }
        return t === "ArrowUp";
      },
      schliesse() { offen = false; clearTimeout(warte); warte = null; spiel = null; },
    };
  },
};
