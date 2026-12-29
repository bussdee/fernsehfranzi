/* FernsehFranzi 8.0.175 - Rhythmus im Bass-Abenteuer: Soll-Zeiten, Anschläge zuordnen, freundlich bewerten.
 * Reine Rechnung ohne Browser-Teile (in Node testbar). Zeiten in Millisekunden auf derselben Uhr (AudioContext).
 *
 *   sollZeiten(start, tempo, muster)  muster "xx.x": x = zupfen, . = Pause; je Zeichen ein Viertel → [{t, spielen}]
 *   auswerten(soll, anschlaege)       ordnet jedem Schlag den nächsten Anschlag zu → {schlaege: [{spielen, abw, stufe}], zuViel, treffer, versuche, versatz}
 *        treffer = Schläge mit „sehr gut“/„gut“, abzüglich Töne in Pausen.
 *        Eine gleichbleibende Verzögerung (Lautsprecher, Mikro, Reaktion) wird herausgerechnet: der Median der Abweichungen,
 *        höchstens 40 ms zu früh bis 150 ms zu spät. Gezählt wird, wie gleichmäßig im Takt gespielt wurde.
 *   stufe(abw)  sehr-gut ≤ 80 ms · gut ≤ 150 · fast ≤ 250 · nochmal (Startwerte aus dem Konzept, am Gerät zu prüfen)
 */
export const STUFEN = [[80, "sehr-gut"], [150, "gut"], [250, "fast"]];
export const STUFE_TEXT = { "sehr-gut": "Sehr gut", gut: "Gut", fast: "Fast geschafft", nochmal: "Noch einmal probieren", verpasst: "Verpasst", gezupft: "In der Pause gezupft" };
export const VERSATZ = [-40, 150];

export function stufe(abw) {
  const a = Math.abs(abw);
  for (const [grenze, name] of STUFEN) if (a <= grenze) return name;
  return "nochmal";
}

export function sollZeiten(start, tempo, muster) {
  const schlag = 60000 / tempo;
  return [...muster].map((z, i) => ({ t: start + i * schlag, spielen: z === "x" }));
}

export function auswerten(soll, anschlaege) {
  const schlag = soll.length > 1 ? soll[1].t - soll[0].t : 1000;
  const fenster = Math.min(300, schlag * 0.45);
  const frei = [...anschlaege].sort((a, b) => a - b);
  const benutzt = new Set();
  const nimm = (t, breite) => {
    let best = -1;
    frei.forEach((a, i) => { if (!benutzt.has(i) && Math.abs(a - t) <= breite && (best < 0 || Math.abs(a - t) < Math.abs(frei[best] - t))) best = i; });
    if (best >= 0) benutzt.add(best);
    return best >= 0 ? frei[best] - t : null;
  };
  const roh = soll.map((s) => (s.spielen ? nimm(s.t, fenster) : null));
  const da = roh.filter((x) => x !== null).sort((a, b) => a - b);
  const versatz = da.length >= 3 ? Math.max(VERSATZ[0], Math.min(VERSATZ[1], da[Math.floor(da.length / 2)])) : 0;
  const schlaege = soll.map((s, i) => {
    if (!s.spielen) return { spielen: false, abw: null, stufe: null };
    if (roh[i] === null) return { spielen: true, abw: null, stufe: "verpasst" };
    const abw = Math.round(roh[i] - versatz);
    return { spielen: true, abw, stufe: stufe(abw) };
  });
  /* in einer Pause gezupft (nahe am Pausen-Schlag, nicht schon einem Ton zugeordnet) */
  let zuViel = 0;
  soll.forEach((s, i) => { if (!s.spielen && nimm(s.t + versatz, schlag * 0.3) !== null) { zuViel++; schlaege[i].stufe = "gezupft"; } });
  /* jeder Ton in einer Pause hebt einen Treffer auf - sonst bestünde „jeder zweite Schlag“ auch mit Durchzupfen */
  const treffer = Math.max(0, schlaege.filter((x) => x.stufe === "sehr-gut" || x.stufe === "gut").length - zuViel);
  return { schlaege, zuViel, treffer, versuche: soll.filter((s) => s.spielen).length + zuViel, versatz: Math.round(versatz) };
}

/** 9.1: Rückmeldung schon beim Spielen. Rückgabe: Funktion (Zeit eines Anschlags) → { i, abw, richtung: "genau"|"frueh"|"spaet" } oder null.
    `anfang` = Versatz der letzten Runde; ab dem dritten Ton gilt der Median dieser Runde (wie in auswerten). */
export function mitzaehler(soll, anfang = 40) {
  const schlag = soll.length > 1 ? soll[1].t - soll[0].t : 1000, fenster = Math.min(300, schlag * 0.45);
  const benutzt = new Set(), roh = [];
  return (t) => {
    let i = -1;
    soll.forEach((s, j) => { if (s.spielen && !benutzt.has(j) && Math.abs(t - s.t) <= fenster && (i < 0 || Math.abs(t - s.t) < Math.abs(t - soll[i].t))) i = j; });
    if (i < 0) return null;
    benutzt.add(i);
    roh.push(t - soll[i].t);
    const mitte = roh.length < 3 ? anfang : [...roh].sort((a, b) => a - b)[Math.floor(roh.length / 2)];
    const abw = Math.round(t - soll[i].t - Math.max(VERSATZ[0], Math.min(VERSATZ[1], mitte)));
    return { i, abw, stufe: stufe(abw), richtung: Math.abs(abw) <= STUFEN[0][0] ? "genau" : abw < 0 ? "frueh" : "spaet" };
  };
}

/** 9.1: Neigung einer Runde für den Tipp danach: "frueh" (eilt), "spaet" (hinkt) oder null */
export function neigung(schlaege) {
  const da = schlaege.filter((x) => x.spielen && x.abw !== null && Math.abs(x.abw) > STUFEN[0][0]);
  const frueh = da.filter((x) => x.abw < 0).length, spaet = da.length - frueh;
  if (da.length < 2 || frueh === spaet) return null;
  return frueh > spaet ? "frueh" : "spaet";
}
