/* FernsehFranzi 8.0.56 - Labyrinth-Abenteuer, Stufe 1–5 (Plan: .local/intern/docs/LABYRINTH-ABENTEUER.md).
 *
 * Felder im Gitter k[y][x]:
 *   0 Gang · 1 Wand · 2 Schlüssel-Tür · 3 Rätsel-Tür · 4/5/6 rote/blaue/gelbe Tür · 7 Gitter (Hebel oder Druckplatte)
 *   8 Wand mit Riss (Geheimgang: „Wand abtasten“) · 9 Schloss-Tür (Geschicklichkeit: Takt, Fackeln, Zahlenschloss)
 * Gegenstände: {x, y, art} mit art schluessel (farbe: null/rot/blau/gelb), hebel, platte, truhe, karte, stern, brief (text)
 * Stufe 1–3: zufallsAbenteuer() baut Türen, Schlüssel, Gitter, Geheimkammern, Truhen und Karten-Schnipsel in ein
 * Zufalls-Labyrinth - immer lösbar (jeder Schlüssel liegt vor seiner Tür). Stufe 4: STOCKWERKE (handgebaut, mit Geschichte).
 * Stufe 5: tippZiel() sagt, wohin es als Nächstes geht (Franzi als Begleiterin). Geprüft mit tests/test_8056.py.
 * 8.1 (A11): zweites Kapitel „Der Drachenturm“ (Stockwerk 6–10, KAPITEL), eins davon im Dunkeln. */
export const TUER_FARBE = { 4: "rot", 5: "blau", 6: "gelb" };
const FARBE_TUER = { rot: 4, blau: 5, gelb: 6 };
const RICHTUNG = [[1, 0], [0, 1], [-1, 0], [0, -1]];
export const BLOCKIERT = (f) => f !== 0;                 /* alles außer Gang hält auf (Türen, Gitter, Riss) */

/* ---------------------------------------------------------------- Hilfen */
function bfs(k, start, offen) {
  const n = k.length, weit = new Map([[start[0] + "," + start[1], 0]]), vor = new Map(), q = [start];
  while (q.length) {
    const [x, y] = q.shift();
    for (const [dx, dy] of RICHTUNG) {
      const nx = x + dx, ny = y + dy, key = nx + "," + ny;
      if (ny < 0 || nx < 0 || ny >= n || nx >= k[0].length || weit.has(key) || !offen(k[ny][nx], nx, ny)) continue;
      weit.set(key, weit.get(x + "," + y) + 1); vor.set(key, [x, y]); q.push([nx, ny]);
    }
  }
  return { weit, vor };
}
function weg(k, start, ziel, offen) {
  const { vor } = bfs(k, start, offen);
  const l = []; let p = ziel;
  while (p && !(p[0] === start[0] && p[1] === start[1])) { l.unshift(p); p = vor.get(p[0] + "," + p[1]); }
  return p ? [start, ...l] : [];
}
const sackgasse = (k, x, y) => RICHTUNG.filter(([dx, dy]) => k[y + dy]?.[x + dx] === 0).length === 1;

/* ---------------------------------------------------------------- Stufe 1–3: Zufalls-Abenteuer */
export function zufallsAbenteuer(k, schatz, zufall = Math.random) {
  const start = [1, 1];
  const pfad = weg(k, start, schatz, (f) => f === 0);
  const auf = (anteil) => { for (let i = Math.floor(pfad.length * anteil); i < pfad.length - 1; i++) { const [x, y] = pfad[i]; if ((x + y) % 2 === 1 && k[y][x] === 0) return [x, y]; } return null; };
  const farben = ["rot", "blau", "gelb"];
  const farbe = farben[Math.floor(zufall() * 3)];
  const plan = [[0.2, FARBE_TUER[farbe]], [0.4, 7], [0.6, 3], [0.8, 9]];        /* Farb-Tür, Gitter, Rätsel, Schloss */
  const tueren = [];
  for (const [anteil, art] of plan) { const t = auf(anteil); if (t && !tueren.some((d) => d.x === t[0] && d.y === t[1])) { k[t[1]][t[0]] = art; tueren.push({ x: t[0], y: t[1], art }); } }
  const benutzt = new Set([start.join(","), schatz.join(",")]);
  const gegenstaende = [];
  /* Für jede Tür mit Schlüssel/Hebel: weiteste freie Sackgasse, die man erreicht, ohne diese und spätere Türen zu öffnen */
  tueren.forEach((t, i) => {
    if (t.art === 3 || t.art === 9) return;
    const zu = new Set(tueren.slice(i).map((d) => d.x + "," + d.y));
    const { weit } = bfs(k, start, (f, x, y) => f === 0 || ((f >= 2 && f <= 9 && f !== 8) && !zu.has(x + "," + y)));
    let best = null;
    for (const [key, w] of weit) {
      const [x, y] = key.split(",").map(Number);
      if (benutzt.has(key) || k[y][x] !== 0 || (x + y) % 2) continue;
      const wert = w + (sackgasse(k, x, y) ? 1000 : 0);
      if (!best || wert > best.wert) best = { x, y, wert };
    }
    if (!best) { k[t.y][t.x] = 0; return; }                                       /* kein Platz: Tür weg */
    benutzt.add(best.x + "," + best.y);
    if (t.art === 7) gegenstaende.push({ x: best.x, y: best.y, art: zufall() < 0.5 ? "hebel" : "platte" });
    else gegenstaende.push({ x: best.x, y: best.y, art: "schluessel", farbe: TUER_FARBE[t.art] || null });
  });
  /* Sackgassen abseits vom Weg: Geheimkammern (Zugang wird zur Wand mit Riss, drinnen eine Truhe), Truhen, Karten-Schnipsel */
  const aufPfad = new Set(pfad.map((p) => p.join(",")));
  const gassen = [];
  for (let y = 1; y < k.length - 1; y += 2) for (let x = 1; x < k[0].length - 1; x += 2) {
    if (k[y][x] === 0 && sackgasse(k, x, y) && !benutzt.has(x + "," + y) && !aufPfad.has(x + "," + y)) gassen.push([x, y]);
  }
  for (let i = gassen.length - 1; i > 0; i--) { const j = Math.floor(zufall() * (i + 1)); [gassen[i], gassen[j]] = [gassen[j], gassen[i]]; }
  let kammern = 0, truhen = 0, karten = 0;
  for (const [x, y] of gassen) {
    const [dx, dy] = RICHTUNG.find(([a, b]) => k[y + b][x + a] === 0);
    const zugang = [x + dx, y + dy];
    if (kammern < 2 && !aufPfad.has(zugang.join(","))) {
      k[zugang[1]][zugang[0]] = 8; kammern++;
      gegenstaende.push({ x, y, art: "truhe" }); truhen++;
    } else if (karten < 3) { gegenstaende.push({ x, y, art: "karte" }); karten++; }
    else if (truhen < 3) { gegenstaende.push({ x, y, art: "truhe" }); truhen++; }
    benutzt.add(x + "," + y);
  }
  return { gegenstaende, start, schatz };
}

/* ---------------------------------------------------------------- Stufe 4: handgebaute Stockwerke „Franzis Burg“ */
/* Zeichen: # Wand · . Gang · S Start · Z Schatz · K Schlüssel · T Schlüssel-Tür · ? Rätsel-Tür · L Schloss-Tür
   r/b/y Schlüssel rot/blau/gelb · R/B/Y Türen · H Hebel · P Druckplatte · X Gitter · % Riss · C Truhe · M Kartenteil
   * Stern · F Brief von Franzi (Text in briefe, der Reihe nach) */
export const STOCKWERKE = [
  { titel: "Das Burgtor", intro: "Franzi hat dir eine Nachricht hinterlassen: „Komm in meine Burg! Den Schlüssel fürs Tor habe ich versteckt.“",
    ende: "Das Tor ist geschafft! Eine Treppe führt nach oben …", briefe: ["„Gut gemacht! Der Schlüssel öffnet die Holztür.“"],
    karte: [
      "###########",
      "#S..#.....#",
      "###.#.###.#",
      "#K..#*..#.#",
      "#.#####.#.#",
      "#..F....T.#",
      "#########.#",
      "#.....*...#",
      "#.#######.#",
      "#........Z#",
      "###########"] },
  { titel: "Die bunten Türen", intro: "Zwei Türen in Rot und Blau! Jede öffnet nur mit dem passenden Schlüssel.",
    ende: "Rot und Blau – geschafft! Weiter geht's in den Hebelsaal.", briefe: ["„Schau in jede Ecke – Schlüssel verstecken sich gern.“"],
    karte: [
      "#############",
      "#S....#....r#",
      "#.###.#.###.#",
      "#.#...#.#...#",
      "#.#.#####.#.#",
      "#.#...F...#.#",
      "#.#######R#.#",
      "#b......#...#",
      "#######.#.###",
      "#.....B.#..*#",
      "#.#######.#.#",
      "#.........#Z#",
      "#############"] },
  { titel: "Der Hebelsaal", intro: "Ein schweres Gitter versperrt den Weg. Irgendwo gibt es einen Hebel … und eine Wand hat einen Riss.",
    ende: "Das Gitter ist offen! Hast du die Geheimkammer gefunden?", briefe: ["„Wände mit Riss kann man abtasten – drück OK!“"],
    karte: [
      "#############",
      "#S..........#",
      "#.#########.#",
      "#.#C%.....#.#",
      "#.#########.#",
      "#H....F.....#",
      "#####X#######",
      "#...#...#..*#",
      "#.#.#.#.#.#.#",
      "#.#...#...#.#",
      "#.#########.#",
      "#..........Z#",
      "#############"] },
  { titel: "Die Rätselkammer", intro: "Hier fragen die Türen! Und eine Tür hat ein kniffliges Schloss. Drei Kartenteile zeigen dir den Weg.",
    ende: "Alle Rätsel gelöst – nur noch die Schatzkammer!", briefe: ["„Drei Kartenteile – dann siehst du den Schatz auf der Karte.“"],
    karte: [
      "#############",
      "#S...#M.....#",
      "#.##.#.####.#",
      "#.#..?...#..#",
      "#.#.###.##.##",
      "#M#...#..F..#",
      "#.###.#####.#",
      "#.....#...L.#",
      "#####.#.#####",
      "#M....#.....#",
      "#.#########.#",
      "#..........Z#",
      "#############"] },
  { titel: "Franzis Schatzkammer", intro: "Das letzte Stockwerk! Gelbe Tür, Gitter, Rätsel – alles, was du gelernt hast.",
    ende: "Du hast Franzis Schatzkammer gefunden! Du bist ein echter Abenteurer! 🏆", briefe: ["„Ich bin so stolz auf dich! Der Schatz ist ganz nah.“", "„Die Druckplatte öffnet das Gitter.“"],
    karte: [
      "###############",
      "#S....#.......#",
      "#.###.#.#####.#",
      "#.#C%.#.#.....#",
      "#.###.#.#.#####",
      "#y....Y.#.F...#",
      "#######.#####.#",
      "#.......#...#.#",
      "#.#####.#.#.#.#",
      "#.#...#...#...#",
      "#.#.#.#####.#.#",
      "#...#P.F..?.#.#",
      "#############X#",
      "#*...........Z#",
      "###############"] },
  /* 8.1 (A11): Kapitel 2 „Der Drachenturm“ (Stockwerk 6–10) - frei, wenn die Burg geschafft ist; dunkel = nur die Laterne */

  { titel: "Der Kerker", dunkel: true, intro: "Der Drachenturm! Ganz unten ist der Kerker – stockdunkel. Nur deine Laterne leuchtet ein Stück weit.",
    ende: "Raus aus dem Kerker! Eine Wendeltreppe führt hinauf …", briefe: ["„Mutig! Im Dunkeln hilft die Karte – drück OK.“"],
    karte: [
      "#############",
      "#S..#...*...#",
      "###.#.#####.#",
      "#...#.#...#.#",
      "#.###.#.#.#.#",
      "#.....#.#...#",
      "#######.#####",
      "#K..F...T...#",
      "#.#########.#",
      "#.#*....#...#",
      "#.#.###.#.#.#",
      "#...#...#.#Z#",
      "#############"] },
  { titel: "Die Bibliothek", intro: "Bücher bis unter die Decke! Hier stellen die Türen Fragen, und eine gelbe Tür sucht ihren Schlüssel.",
    ende: "Alle Fragen beantwortet – du bist eine echte Leseratte!", briefe: ["„Die Kartenteile zeigen dir, wo es weitergeht.“"],
    karte: [
      "#############",
      "#S....#M....#",
      "#.###.#.###.#",
      "#.#M..?...#.#",
      "#.#######.#.#",
      "#.......#..y#",
      "#######Y#####",
      "#...#.....#M#",
      "###.#.###.#.#",
      "#...#.#F#...#",
      "#.###.#.#####",
      "#.....?....Z#",
      "#############"] },
  { titel: "Die Spiegelhalle", intro: "Alles sieht gleich aus … Irgendwo ist eine Wand nur gemalt. Und ein Schloss will im Takt geknackt werden.",
    ende: "Geheimgang gefunden! Die Spiegel glitzern zum Abschied.", briefe: ["„Taste die Wände ab – eine hat einen Riss!“"],
    karte: [
      "###############",
      "#S......#.....#",
      "#.#####.#.###.#",
      "#.#.*.#...#K#.#",
      "#.#.#.#####.#.#",
      "#...#..F....#.#",
      "#############T#",
      "#C%...........#",
      "#############L#",
      "#*..#.......#.#",
      "#.###.#####.#.#",
      "#.........#...#",
      "#######.#.#####",
      "#.........%..Z#",
      "###############"] },
  { titel: "Die Schatzgrube", intro: "Rote Tür, blaue Tür, ein schweres Gitter – und irgendwo eine Druckplatte.",
    ende: "Die Grube ist geschafft! Ganz oben wartet der Drache …", briefe: ["„Erst Rot, dann Blau – dann die Platte!“"],
    karte: [
      "###############",
      "#S....#.....b.#",
      "#.###.#.#####.#",
      "#.#r#.#.#...#.#",
      "#.#.#...#.#.#.#",
      "#.#.#####.#...#",
      "#...#..F..#####",
      "###R#.#####...#",
      "#...#...#*#.#.#",
      "#.#####.#.#.#.#",
      "#.....#.B...P.#",
      "#####.#########",
      "#*........X...#",
      "#############Z#",
      "###############"] },
  { titel: "Der Drachenhort", intro: "Ganz oben schläft der Drache auf seinem Gold. Schlüssel, Gitter, Rätsel, Geheimgang – alles, was du kannst!",
    ende: "Der Drache gähnt – und schenkt dir einen Goldtaler. Du hast den Drachenturm bezwungen! 🐉🏆",
    briefe: ["„Psst – der Drache schläft. Such zuerst den Schlüssel.“", "„Fast geschafft! Der Hebel öffnet das Gitter.“", "„Ich bin so stolz auf dich!“"],
    karte: [
      "###############",
      "#S..#.....#..K#",
      "#.#.#.###.#.###",
      "#.#...#.F.#...#",
      "#.#####.#####.#",
      "#.....#...*...#",
      "#####T#########",
      "#y..#...?...#H#",
      "#.#.#.#####.#.#",
      "#.#...#C%.....#",
      "#.#####.#######",
      "#...F...Y.L...#",
      "#############X#",
      "#*.........F.Z#",
      "###############"] },
];
/** 8.1: Kapitel - Stockwerke von (einschließlich) bis (ausschließlich) */
export const KAPITEL = [{ id: "burg", name: "🏰 Franzis Burg", von: 0, bis: 5 }, { id: "turm", name: "🐉 Der Drachenturm", von: 5, bis: 10 }];
const ZEICHEN = { "#": 1, ".": 0, S: 0, Z: 0, K: 0, r: 0, b: 0, y: 0, H: 0, P: 0, C: 0, M: 0, "*": 0, F: 0,
                  T: 2, "?": 3, R: 4, B: 5, Y: 6, X: 7, "%": 8, L: 9 };
const DING = { K: ["schluessel", null], r: ["schluessel", "rot"], b: ["schluessel", "blau"], y: ["schluessel", "gelb"],
               H: ["hebel"], P: ["platte"], C: ["truhe"], M: ["karte"], "*": ["stern"], F: ["brief"] };
export function stockwerk(nr) {
  const s = STOCKWERKE[nr];
  let start = [1, 1], schatz = [1, 1], brief = 0;
  const gegenstaende = [];
  const k = s.karte.map((zeile, y) => [...zeile].map((c, x) => {
    if (c === "S") start = [x, y];
    if (c === "Z") schatz = [x, y];
    if (DING[c]) gegenstaende.push({ x, y, art: DING[c][0], farbe: DING[c][1] ?? null, text: c === "F" ? s.briefe[brief++ % s.briefe.length] : undefined });
    return ZEICHEN[c] ?? 1;
  }));
  return { k, start, schatz, gegenstaende, titel: s.titel, intro: s.intro, ende: s.ende, dunkel: Boolean(s.dunkel) };
}

/* ---------------------------------------------------------------- Lösbarkeit (für Tests und als Schutz) */
/** Spielt das Labyrinth „schlau“ durch: sammelt alles Erreichbare, öffnet, was sich öffnen lässt. true, wenn der Schatz erreichbar wird. */
export function loesbar(welt) {
  const k = welt.k.map((z) => z.slice());
  const dinge = welt.gegenstaende.map((d) => ({ ...d }));
  const hat = { schluessel: 0, rot: false, blau: false, gelb: false, gitter: false };
  for (let runde = 0; runde < 50; runde++) {
    const { weit } = bfs(k, welt.start, (f) => f === 0);
    if (weit.has(welt.schatz.join(","))) return true;
    let fortschritt = false;
    for (const d of dinge) if (!d.weg && weit.has(d.x + "," + d.y)) {
      d.weg = true; fortschritt = true;
      if (d.art === "schluessel") { if (d.farbe) hat[d.farbe] = true; else hat.schluessel++; }
      if (d.art === "hebel" || d.art === "platte") hat.gitter = true;
    }
    for (let y = 0; y < k.length; y++) for (let x = 0; x < k[0].length; x++) {
      const f = k[y][x];
      if (f <= 1) continue;
      if (!RICHTUNG.some(([dx, dy]) => weit.has((x + dx) + "," + (y + dy)))) continue;
      const auf = f === 3 || f === 9 || f === 8 || (f === 2 && hat.schluessel > 0) || (TUER_FARBE[f] && hat[TUER_FARBE[f]]) || (f === 7 && hat.gitter);
      if (auf) { if (f === 2) hat.schluessel--; k[y][x] = 0; fortschritt = true; }
    }
    if (!fortschritt) return false;
  }
  return false;
}

/* ---------------------------------------------------------------- Stufe 5: Franzis Tipp */
/** Nächstes sinnvolles Ziel: ein erreichbarer Gegenstand, der eine Tür öffnet, sonst die nächste Tür, sonst der Schatz.
    Rückgabe {x, y, was} oder null. */
export function tippZiel(k, von, gegenstaende, schatz) {
  const { weit } = bfs(k, von, (f) => f === 0);
  if (weit.has(schatz.join(","))) return { x: schatz[0], y: schatz[1], was: "den Schatz" };
  const offen = gegenstaende.filter((d) => !d.weg && ["schluessel", "hebel", "platte"].includes(d.art) && weit.has(d.x + "," + d.y));
  if (offen.length) { const d = offen.sort((a, b) => weit.get(a.x + "," + a.y) - weit.get(b.x + "," + b.y))[0]; return { x: d.x, y: d.y, was: d.art === "schluessel" ? "einen Schlüssel" : d.art === "hebel" ? "einen Hebel" : "eine Druckplatte" }; }
  let best = null;
  for (let y = 0; y < k.length; y++) for (let x = 0; x < k[0].length; x++) {
    if (k[y][x] <= 1 || k[y][x] === 8) continue;
    const w = RICHTUNG.map(([dx, dy]) => weit.get((x + dx) + "," + (y + dy))).filter((v) => v !== undefined);
    if (w.length && (!best || Math.min(...w) < best.w)) best = { x, y, w: Math.min(...w), was: "eine Tür" };
  }
  return best;
}
/** Richtung zum Ziel als Wort, vom Blick aus (richtung 0..3 = Osten, Süden, Westen, Norden) */
export function richtungsWort(k, von, ziel, richtung) {
  const p = weg(k, von, [ziel.x, ziel.y], (f, x, y) => f === 0 || (x === ziel.x && y === ziel.y));
  if (p.length < 2) return "hier";
  const [nx, ny] = p[1], dx = nx - von[0], dy = ny - von[1];
  const r = RICHTUNG.findIndex(([a, b]) => a === dx && b === dy);
  return ["geradeaus", "rechts", "zurück", "links"][(r - richtung + 4) % 4];
}

/* ---------------------------------------------------------------- Stufe 3: Schloss-Spiele (20–40 s) */
/** Takt-Schloss: ein Zeiger läuft hin und her, OK im grünen Feld - dreimal treffen. fertig(true/false). */
export function taktSchloss(el, ton, box, fertig) {
  const z = { pos: 0, dir: 1, treffer: 0, fehler: 0, aus: false, ziel: 0.35 + Math.random() * 0.3 };
  const zeiger = el("i", { class: "ls-zeiger" }), feld = el("b", { class: "ls-feld" });
  const info = el("div", { class: "ls-info", text: "Drück OK, wenn der Zeiger im grünen Feld ist! (3×)" });
  const knoten = el("div", { class: "lab-raetsel ls-takt" }, el("p", { class: "punkte", text: "🔐 Ein Takt-Schloss!" }), el("div", { class: "ls-bahn" }, feld, zeiger), info);
  box.append(knoten);
  const zeige = () => { feld.style.left = `${(z.ziel - 0.08) * 100}%`; feld.style.width = "16%"; zeiger.style.left = `${z.pos * 100}%`; };
  const uhr = setInterval(() => { z.pos += z.dir * (0.018 + z.treffer * 0.006); if (z.pos > 1 || z.pos < 0) { z.dir *= -1; z.pos = Math.max(0, Math.min(1, z.pos)); } zeige(); }, 33);
  zeige();
  const ende = (ok) => { z.aus = true; clearInterval(uhr); knoten.remove(); fertig(ok); };
  return { taste(t) {
    if (z.aus) return true;
    if (t === "Enter" || t === " ") {
      if (Math.abs(z.pos - z.ziel) <= 0.08) { z.treffer++; ton("punkt"); info.textContent = `Klick! ${z.treffer} von 3`; z.ziel = 0.2 + Math.random() * 0.6; if (z.treffer >= 3) ende(true); }
      else { z.fehler++; ton("fehler"); info.textContent = z.fehler >= 5 ? "Hm, das Schloss klemmt – gleich nochmal!" : "Daneben – nochmal!"; if (z.fehler >= 5) ende(false); }
    }
    if (t === "Escape" || t === "Backspace") ende(false);
    return true;
  }, stopp() { if (!z.aus) { z.aus = true; clearInterval(uhr); } } };
}
/** Fackeln-Merkspiel: Fackeln leuchten nacheinander auf, dann in derselben Reihenfolge anzünden (← → wählen, OK). */
export function fackelSchloss(el, ton, box, fertig, laenge = 4) {
  const folge = Array.from({ length: laenge }, () => Math.floor(Math.random() * 4));
  const z = { zeigt: true, wahl: 0, eingabe: [], aus: false };
  const fackeln = [0, 1, 2, 3].map(() => el("div", { class: "ls-fackel", text: "🔥" }));
  const info = el("div", { class: "ls-info", text: "Merk dir die Reihenfolge …" });
  const knoten = el("div", { class: "lab-raetsel ls-fackeln" }, el("p", { class: "punkte", text: "🔥 Ein Fackel-Schloss!" }), el("div", { class: "ls-reihe" }, ...fackeln), info);
  box.append(knoten);
  const zeige = (an = -1) => fackeln.forEach((f, i) => { f.classList.toggle("an", i === an); f.classList.toggle("gewaehlt", !z.zeigt && i === z.wahl); });
  let i = 0;
  const uhr = setInterval(() => {
    if (i >= folge.length * 2) { clearInterval(uhr); z.zeigt = false; info.textContent = "Jetzt du: ← → wählen, OK anzünden."; zeige(); return; }
    zeige(i % 2 === 0 ? folge[i / 2] : -1); if (i % 2 === 0) ton("punkt", { faktor: 0.8 + folge[i / 2] * 0.15 }); i++;
  }, 550);
  const ende = (ok) => { z.aus = true; clearInterval(uhr); knoten.remove(); fertig(ok); };
  return { taste(t) {
    if (z.aus) return true;
    if (t === "Escape" || t === "Backspace") { ende(false); return true; }
    if (z.zeigt) return true;
    if (t === "ArrowLeft" || t === "ArrowRight") { z.wahl = (z.wahl + (t === "ArrowLeft" ? 3 : 1)) % 4; ton("bewegen"); zeige(); }
    if (t === "Enter" || t === " ") {
      z.eingabe.push(z.wahl); zeige(z.wahl); ton("punkt", { faktor: 0.8 + z.wahl * 0.15 });
      if (z.eingabe[z.eingabe.length - 1] !== folge[z.eingabe.length - 1]) { ton("fehler"); info.textContent = "Falsche Fackel – das Schloss bleibt zu."; setTimeout(() => ende(false), 900); z.aus = true; }
      else if (z.eingabe.length === folge.length) { info.textContent = "Alle Fackeln brennen!"; setTimeout(() => ende(true), 700); z.aus = true; }
    }
    return true;
  }, stopp() { if (!z.aus) { z.aus = true; clearInterval(uhr); } } };
}
