/* FernsehFranzi 8.0.192 - Bass-Tabulatur (Text) → Schritte für eine eigene Linie. Reine Rechnung, auch in Node testbar.
 *
 *   tabLesen(text) → { schritte: [[saite, bund] | null, …], teilung: 1 | 2 | 4, hinweise: [string] }
 *   Erkennt Zeilen wie   G|-----------|   D|-----------|   A|-----5-7-|   E|-0-0-------|
 *   (Groß/klein egal, „|“ oder „:“ nach dem Namen, Takt-Striche in der Zeile). Mehrere Blöcke hintereinander werden
 *   aneinandergehängt. Mehrere Töne in derselben Spalte: der tiefste zählt (Bass).
 *   8.0.200: Rhythmus aus den Taktstrichen - jeder Takt (zwischen zwei „|“) ist 4 Schläge lang, egal wie breit er im Text
 *   ist; die Stelle im Takt wird auf Sechzehntel gerundet. Danach die gröbste Teilung, die alle Töne trifft
 *   (4 = Sechzehntel, 2 = Achtel, 1 = Viertel je Schritt). Ohne Taktstriche wie bisher grob nach Abständen.
 *   8.0.202: Wiederholungszeichen („*“, „:“) am Taktrand zählen nicht mit, und der übliche Füllstrich vorne
 *   (Takt = 1 + 16 Zeichen, wie bei den meisten Tab-Seiten) wird abgezogen - vorher lagen die Töne leicht daneben.
 *   Die Eltern kopieren den Text selbst (z. B. aus einem Liederbuch oder einer Tab-Seite) - es wird nichts abgerufen.
 */
export const TAB_SAITEN = ["G", "D", "A", "E"];
const TIEF = { E: 0, A: 1, D: 2, G: 3 };
const SCHRITTE_MAX = 128;                                  /* 8.0.200: 8 Takte in Sechzehnteln */
const BUND_MAX = 12;

function bloecke(text) {
  const aus = [];
  let block = null;
  for (const roh of String(text || "").split(/\r?\n/)) {
    const m = /^\s*([GDAEgdae])\s*[|:]\s?(.*)$/.exec(roh);
    if (!m || !/-/.test(m[2])) { block = null; continue; }
    const saite = m[1].toUpperCase();
    if (!block || saite in block) { block = {}; aus.push(block); }
    /* 8.0.203: Text hinter dem letzten Taktstrich ohne Striche („| x2“, „| (2x)“) ist kein Ton */
    const letzter = m[2].lastIndexOf("|");
    block[saite] = letzter >= 0 && !/-/.test(m[2].slice(letzter + 1)) ? m[2].slice(0, letzter + 1) : m[2];
  }
  return aus.filter((b) => Object.keys(b).length >= 2);
}

/** Takte eines Blocks: [{von, bis, rand}] Spalten zwischen den „|“ (aus der Zeile mit den meisten Strichen).
 *  8.0.202: „*“/„:“ (Wiederholung) an den Rändern in irgendeiner Zeile schieben den Rand weiter; rand = 1, wenn vorne ein
 *  Füllstrich steht (Breite 4n+1), sonst 0. */
function takte(block) {
  const zeilen = Object.values(block);
  const zeichen = (c) => zeilen.some((z) => z[c] === "*" || z[c] === ":");
  const zeile = Object.values(block).sort((a, b) => (b.match(/\|/g) || []).length - (a.match(/\|/g) || []).length)[0];
  const striche = [];
  for (let c = 0; c < zeile.length; c++) if (zeile[c] === "|") striche.push(c);
  const grenzen = [-1, ...striche, zeile.replace(/\s+$/, "").length];
  const aus = [];
  for (let i = 1; i < grenzen.length; i++) {
    let von = grenzen[i - 1] + 1, bis = grenzen[i];
    while (von < bis && zeichen(von)) von++;
    while (bis > von && zeichen(bis - 1)) bis--;
    const breite = bis - von;
    if (breite < 4) continue;                                  /* „||“, „|:“ usw. sind keine Takte */
    const rand = breite % 4 === 1 && zeilen.every((z) => !/[0-9]/.test(z[von] || "")) ? 1 : 0;
    aus.push({ von, bis, rand, raster: [8, 16, 32].includes(breite - rand) });
  }
  return aus;
}

function toeneIn(zeile, saite, wohin, zuHoch) {
  for (let c = 0; c < zeile.length; c++) {
    if (!/[0-9]/.test(zeile[c]) || /[0-9]/.test(zeile[c - 1] || "")) continue;
    const zwei = /[0-9]/.test(zeile[c + 1] || "") ? zeile.slice(c, c + 2) : zeile[c];
    const bund = parseInt(zwei, 10);
    if (bund > BUND_MAX) { zuHoch.n++; continue; }
    wohin.push({ spalte: c, saite, bund });
  }
}

function tiefster(liste) {
  const je = new Map();
  for (const e of liste) {
    const da = je.get(e.pos);
    if (!da || TIEF[e.saite] < TIEF[da.saite]) je.set(e.pos, e);
  }
  return je;
}

export function tabLesen(text) {
  const hinweise = [];
  const zuHoch = { n: 0 };
  const alle = bloecke(text);
  /* 8.0.203: nur Takte im Raster (8/16/32 Zeichen, ggf. + Füllstrich) haben verlässlichen Rhythmus - ein breiter Kasten
     mit ungleichen Abständen (mehrere Takte ohne Striche dazwischen) wird geschätzt wie ohne Taktstriche */
  const mitTakten = alle.length && alle.every((b) => takte(b).length >= 1 && takte(b).every((t) => t.raster) && Object.values(b).some((z) => z.includes("|")));
  const ungleich = !mitTakten && alle.some((b) => takte(b).length && Object.values(b).some((z) => z.includes("|")));
  let schritte = [], teilung = 1;
  if (mitTakten) {
    /* Sechzehntel-Raster über alle Takte */
    const ereignisse = [];
    let taktNr = 0;
    for (const b of alle) {
      const tk = takte(b);
      const roh = [];
      for (const [saite, zeile] of Object.entries(b)) toeneIn(zeile, saite, roh, zuHoch);
      for (const e of roh) {
        const i = tk.findIndex((t) => e.spalte >= t.von && e.spalte < t.bis);
        if (i < 0) continue;
        const t = tk[i];
        const sechzehntel = Math.max(0, Math.min(15, Math.round(((e.spalte - t.von - t.rand) / (t.bis - t.von - t.rand)) * 16)));
        ereignisse.push({ ...e, pos: (taktNr + i) * 16 + sechzehntel });
      }
      taktNr += tk.length;
    }
    if (ereignisse.length) {
      const je = tiefster(ereignisse);
      const lagen = [...je.keys()];
      teilung = lagen.every((p) => p % 4 === 0) ? 1 : lagen.every((p) => p % 2 === 0) ? 2 : 4;
      const proSchritt = 16 / (teilung * 4);
      /* nur so viele Takte, wie Töne haben (leere Takte am Ende fallen weg) */
      const takteGenutzt = Math.floor(Math.max(...lagen) / 16) + 1;
      schritte = Array(takteGenutzt * teilung * 4).fill(null);
      for (const [p, e] of je) schritte[p / proSchritt] = [e.saite, e.bund];
      hinweise.push(`Rhythmus aus ${takteGenutzt} ${takteGenutzt === 1 ? "Takt" : "Takten"} gelesen (${{ 1: "Viertel", 2: "Achtel", 4: "Sechzehntel" }[teilung]}).`);
    }
  } else {
    /* ohne Taktstriche: grob nach Abständen (häufigster Abstand = 1 Schritt) */
    const ereignisse = [];
    let versatz = 0;
    for (const b of alle) {
      let breite = 0;
      for (const [saite, zeile] of Object.entries(b)) {
        breite = Math.max(breite, zeile.length);
        const roh = [];
        toeneIn(zeile, saite, roh, zuHoch);
        for (const e of roh) ereignisse.push({ ...e, pos: versatz + e.spalte });
      }
      versatz += breite + 2;
    }
    if (ereignisse.length) {
      const je = tiefster(ereignisse);
      const spalten = [...je.keys()].sort((a, b) => a - b);
      const zaehl = new Map();
      spalten.slice(1).map((s, i) => s - spalten[i]).filter((x) => x > 0).forEach((l) => zaehl.set(l, (zaehl.get(l) || 0) + 1));
      const grund = [...zaehl.entries()].sort((a, b) => b[1] - a[1] || a[0] - b[0])[0]?.[0] || 1;
      spalten.forEach((s, i) => {
        if (i) for (let p = 1; p < Math.max(1, Math.round((s - spalten[i - 1]) / grund)); p++) schritte.push(null);
        const e = je.get(s);
        schritte.push([e.saite, e.bund]);
      });
      hinweise.push(ungleich
        ? "In diesem Tab stehen die Töne nicht im Takt-Raster (ungleiche Abstände, mehrere Takte in einem Kasten) – die Reihenfolge stimmt, den Rhythmus bitte im Raster nachbessern."
        : "Keine Taktstriche gefunden – der Rhythmus ist nur grob geschätzt. Mit „|“ zwischen den Takten klappt es genauer.");
    }
  }
  if (!schritte.length) return { schritte: [], teilung: 1, hinweise: ["Keine Tabulatur gefunden – Zeilen wie „E|--0--3--|“ einfügen."] };
  if (zuHoch.n) hinweise.push(`${zuHoch.n} Ton/Töne über dem ${BUND_MAX}. Bund weggelassen.`);
  if (schritte.length > SCHRITTE_MAX) {
    hinweise.push(`Gekürzt auf ${SCHRITTE_MAX} Schritte (die ersten Takte) – für mehr einen zweiten Song anlegen.`);
    schritte.length = SCHRITTE_MAX;
  }
  return { schritte, teilung, hinweise };
}
