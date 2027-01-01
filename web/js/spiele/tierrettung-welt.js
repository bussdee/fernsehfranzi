/* FernsehFranzi 9.2 - Franzis Tierrettung: Tiere, Wälder und Regeln (ohne Bild und Ton, auch in Node prüfbar). */
export const B = 3200, H = 2000;
/* Maße der Tierbilder: 240 × 280. f = Stellen, an denen etwas sein kann, futter = was es mag */
const SITZEND = [[100, 78], [120, 232], [88, 206], [152, 208], [172, 246], [142, 62]];
export const TIERE = {
  hase: { name: "Hase", der: "der", akk: "den Hasen", f: SITZEND, mund: [120, 118], futter: ["🥕", "🥬", "🍀"], wissen: "Hasen können sehr weit springen und beim Rennen blitzschnell Haken schlagen." },
  frosch: { name: "Frosch", der: "der", akk: "den Frosch", f: [[90, 92], [120, 226], [100, 240], [142, 236], [60, 232], [150, 84]], mund: [120, 128], futter: ["🐜", "🦗", "🐌"], wissen: "Frösche trinken nicht mit dem Mund. Sie nehmen Wasser durch die Haut auf." },
  schildkroete: { name: "Schildkröte", der: "die", akk: "die Schildkröte", f: [[86, 140], [120, 118], [160, 168], [78, 176], [122, 186], [104, 158]], mund: [214, 172], futter: ["🥬", "🍀", "🍓"], wissen: "Schildkröten gab es schon, als noch Dinosaurier lebten." },
  igel: { name: "Igel", der: "der", akk: "den Igel", f: [[96, 128], [146, 120], [178, 168], [128, 172], [58, 178], [196, 204]], mund: [42, 200], futter: ["🐌", "🐜", "🦗"], wissen: "Ein erwachsener Igel hat mehrere Tausend Stacheln. Milch verträgt er nicht." },
  eichhoernchen: { name: "Eichhörnchen", der: "das", akk: "das Eichhörnchen", f: [[96, 72], [120, 240], [78, 226], [160, 230], [206, 180], [150, 70]], mund: [118, 148], futter: ["🌰", "🍄", "🍎"], wissen: "Eichhörnchen vergraben im Herbst Nüsse und riechen sie sogar unter dem Schnee wieder." },
  fuchs: { name: "Fuchs", der: "der", akk: "den Fuchs", f: SITZEND, mund: [120, 140], futter: ["🍇", "🍒", "🍎"], wissen: "Füchse hören so gut, dass sie Mäuse sogar unter dem Schnee bemerken." },
  reh: { name: "Reh", der: "das", akk: "das Reh", f: SITZEND, mund: [120, 150], futter: ["🌿", "🍎", "🌰"], wissen: "Rehkitze haben weiße Punkte. Damit sind sie im hohen Gras fast unsichtbar." },
  vogel: { name: "Vogel", der: "der", akk: "den Vogel", f: [[104, 88], [160, 110], [110, 190], [184, 160], [140, 66], [150, 206]], mund: [52, 128], futter: ["🌾", "🍒", "🐜"], wissen: "Vögel plustern sich im Winter auf. Die Luft im Gefieder hält sie warm." },
  maus: { name: "Maus", der: "die", akk: "die Maus", f: SITZEND, mund: [120, 134], futter: ["🌾", "🌰", "🍓"], wissen: "Mäuse ertasten ihren Weg im Dunkeln mit den Schnurrhaaren." },
  eule: { name: "Eule", der: "die", akk: "die Eule", f: [[120, 68], [80, 190], [120, 212], [160, 192], [186, 130], [62, 130]], mund: [120, 150], futter: ["🦗", "🐌", "🐜"], wissen: "Eulen können den Kopf fast ganz nach hinten drehen und fliegen beinahe lautlos." },
  fledermaus: { name: "Fledermaus", der: "die", akk: "die Fledermaus", f: [[120, 104], [62, 150], [178, 150], [122, 194], [42, 132], [200, 132]], mund: [120, 172], futter: ["🦋", "🦗", "🐞"], wissen: "Fledermäuse schlafen mit dem Kopf nach unten und finden ihren Weg mit dem Gehör." },
  robbe: { name: "Robbe", der: "die", akk: "die Robbe", f: [[70, 88], [112, 176], [150, 200], [86, 214], [180, 226], [128, 142]], mund: [66, 128], futter: ["🐟", "🦀", "🐠"], wissen: "Robben können beim Tauchen ihre Nasenlöcher fest zumachen." },
  pinguin: { name: "Pinguin", der: "der", akk: "den Pinguin", f: [[120, 74], [120, 200], [92, 210], [150, 208], [58, 172], [184, 172]], mund: [120, 146], futter: ["🐟", "🦑", "🐠"], wissen: "Pinguine können nicht fliegen, aber unter Wasser sind sie schneller als jeder Mensch." },
  krabbe: { name: "Krabbe", der: "die", akk: "die Krabbe", f: [[120, 176], [84, 186], [160, 186], [120, 210], [52, 96], [190, 96]], mund: [120, 196], futter: ["🐚", "🌿", "🐌"], wissen: "Die meisten Krabben laufen seitwärts, weil ihre Beine zur Seite knicken." },
  kueken: { name: "Küken", der: "das", akk: "das Küken", f: [[120, 96], [84, 128], [156, 128], [120, 226], [84, 214], [160, 212]], mund: [120, 146], futter: ["🌾", "🌽", "🐜"], wissen: "Küken piepsen schon im Ei, kurz bevor sie schlüpfen." },
  ferkel: { name: "Ferkel", der: "das", akk: "das Ferkel", f: SITZEND, mund: [120, 126], futter: ["🌽", "🍎", "🥕"], wissen: "Schweine sind sehr schlau. Sie können ihren Namen lernen." },
  kalb: { name: "Kälbchen", der: "das", akk: "das Kälbchen", f: SITZEND, mund: [120, 140], futter: ["🌿", "🍀", "🌾"], wissen: "Jede Kuh hat ein eigenes Fleckenmuster. Keine sieht aus wie die andere." },
  affe: { name: "Affe", der: "der", akk: "den Affen", f: SITZEND, mund: [120, 138], futter: ["🍌", "🍇", "🍉"], wissen: "Affen putzen sich gegenseitig das Fell. So zeigen sie, dass sie Freunde sind." },
  papagei: { name: "Papagei", der: "der", akk: "den Papagei", f: [[116, 66], [112, 130], [118, 168], [150, 150], [142, 100], [104, 196]], mund: [70, 100], futter: ["🌻", "🍒", "🌰"], wissen: "Papageien halten ihr Futter mit einem Fuß fest, so wie wir mit der Hand." },
  loewe: { name: "Löwe", der: "der", akk: "den Löwen", f: SITZEND, mund: [120, 138], futter: ["🍳", "🐟", "🍉"], wissen: "Ein Löwe schläft bis zu zwanzig Stunden am Tag." },
  einhorn: { name: "Einhorn", der: "das", akk: "das Einhorn", f: [[128, 96], [120, 232], [88, 206], [152, 208], [172, 246], [104, 130]], mund: [62, 124], futter: ["🌈", "⭐", "🍓"], wissen: "Einhörner gibt es nur in Geschichten. Und im Zauberwald, aber das bleibt unser Geheimnis." },
  drache: { name: "Drachenkind", der: "das", akk: "das Drachenkind", f: SITZEND, mund: [120, 142], futter: ["🌶", "🔥", "🍅"], wissen: "Drachenkinder niesen Funken. Deshalb schlafen sie nie auf Stroh." },
  trex: { name: "Dinokind", der: "das", akk: "das Dinokind", f: [[150, 66], [140, 190], [112, 214], [128, 160], [164, 220], [90, 232]], mund: [184, 98], futter: ["🍳", "🌿", "🍉"], wissen: "Der Tyrannosaurus hatte Zähne so lang wie Bananen, aber ganz kurze Arme." },
  waschbaer: { name: "Waschbär", der: "der", akk: "den Waschbären", f: SITZEND, mund: [120, 146], futter: ["🐟", "🌽", "🍎"], wissen: "Waschbären haben sehr feine Pfoten und tasten damit im Wasser nach Futter." },
  /* 10.0 */
  elefant: { name: "Elefant", der: "der", akk: "den Elefanten", f: [[120, 52], [120, 232], [88, 206], [152, 208], [172, 246], [84, 76]], mund: [124, 158], futter: ["🍌", "🥜", "🌿"], wissen: "Elefanten trinken mit dem Rüssel wie mit einem Strohhalm, schlucken können sie das Wasser aber nur mit dem Mund." },
  giraffe: { name: "Giraffe", der: "die", akk: "die Giraffe", f: [[120, 62], [120, 232], [88, 206], [152, 208], [172, 246], [96, 148]], mund: [120, 154], futter: ["🌿", "🍎", "🍀"], wissen: "Giraffen haben im Hals genauso viele Knochen wie du, nämlich sieben. Ihre sind nur viel länger." },
  zebra: { name: "Zebra", der: "das", akk: "das Zebra", f: [[120, 80], [120, 232], [88, 206], [152, 208], [172, 246], [148, 92]], mund: [120, 160], futter: ["🌾", "🥕", "🍀"], wissen: "Jedes Zebra hat sein eigenes Streifenmuster, so wie du deinen eigenen Fingerabdruck hast." },
  panda: { name: "Panda", der: "der", akk: "den Panda", f: SITZEND, mund: [120, 152], futter: ["🎋", "🍏", "🍯"], wissen: "Pandas sind den halben Tag mit Essen beschäftigt, und fast alles davon ist Bambus." },
  tiger: { name: "Tiger", der: "der", akk: "den Tiger", f: SITZEND, mund: [120, 146], futter: ["🐟", "🍳", "🍉"], wissen: "Tiger schwimmen gern. Bei Hitze legen sie sich einfach ins kühle Wasser." },
  koala: { name: "Koala", der: "der", akk: "den Koala", f: [[86, 78], [120, 232], [88, 206], [152, 208], [172, 246], [156, 76]], mund: [120, 158], futter: ["🌿", "🍃", "🌱"], wissen: "Koalas schlafen ungefähr zwanzig Stunden am Tag, am liebsten in einer Astgabel." },
};
export const ALLES_FUTTER = [...new Set(Object.values(TIERE).flatMap((t) => t.futter))].concat("🍕", "🍩", "🍭", "🍦");
export const WAELDER = [
  { id: "wiese", name: "Blumenwiese", ab: 0, tiere: ["hase", "frosch", "schildkroete"], boden: "wiese", busch: ["busch", "busch-beeren"], baum: "🌳", teich: 2 },
  { id: "herbst", name: "Herbstwald", ab: 3, tiere: ["igel", "eichhoernchen", "fuchs"], boden: "herbst", busch: ["busch", "busch-beeren"], baum: "baum-herbst", teich: 1 },
  { id: "schnee", name: "Winterwald", ab: 6, tiere: ["reh", "vogel", "maus"], boden: "schnee", busch: ["busch-schnee"], baum: "baum-schnee", teich: 0 },
  { id: "nacht", name: "Nachtwald", ab: 9, tiere: ["eule", "fledermaus", "waschbaer"], boden: "wiese", busch: ["busch", "busch-beeren"], baum: "🌲", teich: 1, dunkel: true },
  /* 9.3 */
  { id: "strand", name: "Muschelstrand", ab: 14, tiere: ["robbe", "pinguin", "krabbe"], boden: "strand", busch: ["busch-farn"], baum: "🌴", teich: 2 },
  { id: "hof", name: "Bauernhof", ab: 20, tiere: ["kueken", "ferkel", "kalb"], boden: "wiese", busch: ["busch-beeren", "busch"], baum: "🌳", teich: 1 },
  { id: "dschungel", name: "Dschungel", ab: 27, tiere: ["affe", "papagei", "loewe"], boden: "dschungel", busch: ["busch-farn", "busch"], baum: "🌴", teich: 1 },
  { id: "zauber", name: "Zauberwald", ab: 35, tiere: ["einhorn", "drache", "trex"], boden: "zauber", busch: ["busch-zauber"], baum: "baum-zauber", teich: 1 },
  /* 10.0 */
  { id: "savanne", name: "Savanne", ab: 44, tiere: ["elefant", "giraffe", "zebra"], boden: "savanne", busch: ["busch-savanne"], baum: "baum-akazie", teich: 1 },
  { id: "bambus", name: "Bambuswald", ab: 54, tiere: ["panda", "tiger", "koala"], boden: "bambus", busch: ["busch-farn", "busch"], baum: "baum-bambus", teich: 1 },
];
export const AM_TAG = 3;              /* so viele neue Tiere brauchen an einem Tag Hilfe */
export const BETTEN = 3, GOLD = 4;    /* Körbchen für die Nacht; so oft gerettet = goldene Seite im Tierbuch */
export const RAENGE = [[0, "Neuling"], [1, "Tierfreund"], [4, "Helfer im Wald"], [8, "Spurenprofi"], [12, "Tierarzt-Team"], [18, "Waldlegende"], [27, "Dschungelheld"], [38, "Zaubertier-Flüsterer"], [50, "Ehrenplatz im Tierarzt-Team"], [70, "Legende der Tierrettung"]];
/* Verbände: Name, Farbe, Zeichen, ab wie vielen geretteten Tieren */
export const VERBAENDE = [["Weiß", "#fffaf0", "", 0], ["Rosa", "#ffb0cc", "", 0], ["Blau", "#8cc8f8", "", 0], ["Herzen", "#ffe0ea", "❤", 2], ["Sterne", "#3f5fb0", "⭐", 5], ["Blumen", "#d6f5b4", "🌼", 8], ["Fische", "#c4ecfa", "🐟", 12], ["Regenbogen", "#fff3dc", "🌈", 16], ["Pilze", "#ffe3c2", "🍄", 22], ["Muscheln", "#fbe0d0", "🐚", 28], ["Bananen", "#dff2c8", "🍌", 34], ["Monde", "#40408f", "🌙", 42]];

export const neuerStand = () => ({ gerettet: 0, buch: {}, patient: null, verband: 0, betten: [] });
/** Muss das Tier über Nacht bleiben? Ab dem fünften Tier manchmal, in den neuen Wäldern meistens - solange ein Körbchen frei ist. */
export const bleibt = (d, wald, zufall = Math.random) => (d.betten || []).length < BETTEN && d.gerettet >= 4 && zufall() < (WAELDER.findIndex((w) => w.id === wald) > 3 ? 0.6 : 0.35);
/** Der zweite Tag: gut geschlafen, jetzt noch einmal nachsehen */
export const zweiterTag = (zufall = Math.random) => ["hoeren", zufall() < 0.5 ? "medizin" : "verband", "futter", "streicheln"];
export const goldene = (d) => Object.values(d.buch).filter((n) => n >= GOLD).length;
export const rang = (n) => RAENGE.filter(([ab]) => n >= ab).pop()[1];
export const naechsterRang = (n) => RAENGE.find(([ab]) => ab > n) || null;
/** Welches Tier versteckt sich? Das am seltensten gerettete dieses Waldes. */
export function naechstesTier(d, wald, zufall = Math.random) {
  const w = WAELDER.find((x) => x.id === wald), wenig = Math.min(...w.tiere.map((t) => d.buch[t] || 0)), k = w.tiere.filter((t) => (d.buch[t] || 0) === wenig);
  return k[Math.floor(zufall() * k.length)];
}
/** Was fehlt dem Tier? Am Anfang wenig, später mehr. Futter und Streicheln gibt es immer. */
export function behandlung(gerettet, zufall = Math.random) {
  if (gerettet === 0) return ["waschen", "futter", "streicheln"];
  if (gerettet === 1) return ["verband", "futter", "streicheln"];
  if (gerettet === 2) return ["kletten", "verband", "futter", "streicheln"];
  const alle = ["waschen", "kletten", "verband"], weg = gerettet < 6 || zufall() < 0.4 ? Math.floor(zufall() * 3) : -1;
  const mehr = gerettet >= 14 && zufall() < 0.5 ? ["medizin"] : gerettet >= 8 && zufall() < 0.5 ? ["hoeren"] : [];
  return [...mehr, ...alle.filter((_, i) => i !== weg), "futter", "streicheln"].slice(mehr.length && weg < 0 ? 1 : 0);
}
/** Wald: Büsche, Bäume, Teiche, die echte Spur und falsche Spuren. Immer lösbar: Das Tier sitzt in busch[0], seine Spur führt vom Start dorthin. */
export function waldBauen(wald, gerettet, rnd) {
  const w = WAELDER.find((x) => x.id === wald), start = { x: 340, y: H / 2 }, buesche = [], baeume = [], teiche = [];
  const alle = () => [...buesche, ...baeume, ...teiche.map((t) => ({ ...t, r: 330 }))];
  const frei = (x, y, r) => Math.hypot(x - start.x, y - start.y) > 420 && alle().every((k) => Math.hypot(k.x - x, k.y - y) > r + (k.r || 0));
  const streu = (liste, zahl, abstand, tun, rand = 170) => { for (let n = 0, v = 0; n < zahl && v < 900; v++) { const x = Math.round(rand + rnd() * (B - 2 * rand)), y = Math.round(rand + 90 + rnd() * (H - 2 * rand - 90)); if (!frei(x, y, abstand)) continue; liste.push(tun(x, y)); n++; } };
  for (let v = 0; v < 500 && !buesche.length; v++) { const x = Math.round(1500 + rnd() * (B - 1750)), y = Math.round(280 + rnd() * (H - 500)); if (frei(x, y, 300)) buesche.push({ x, y, r: 0, tier: true, art: Math.floor(rnd() * w.busch.length) }); }
  streu(teiche, w.teich, 420, (x, y) => ({ x, y }), 420);
  streu(buesche, Math.min(13, 6 + Math.floor(gerettet / 2)), 330, (x, y) => ({ x, y, r: 0, art: Math.floor(rnd() * w.busch.length), drin: ["🦋", "🐞", "🍄", "🐌", "🍓", "🌼"][Math.floor(rnd() * 6)] }));
  const zahl = Math.min(3, gerettet < 2 ? 0 : 1 + Math.floor(gerettet / 6));
  const spuren = [spur(start, buesche[0], teiche, rnd, "echt"), ...buesche.slice(1, 1 + zahl).map((b) => spur(start, b, teiche, rnd, "falsch"))];
  const punkte = spuren.flatMap((s) => s.punkte);
  for (let n = 0, v = 0; n < 26 && v < 1500; v++) { const x = Math.round(120 + rnd() * (B - 240)), y = Math.round(260 + rnd() * (H - 330)); if (!frei(x, y, 230) || punkte.some((p) => Math.hypot(p.x - x, p.y - y) < 130)) continue; baeume.push({ x, y, r: 0, g: 0.85 + rnd() * 0.35 }); n++; }
  return { w, start, buesche, baeume, teiche, spuren };
}
function spur(a, b, teiche, rnd, art) {
  const punkte = [], l = Math.hypot(b.x - a.x, b.y - a.y), qx = -(b.y - a.y) / l, qy = (b.x - a.x) / l, bogen = (rnd() - 0.5) * 460, welle = (rnd() - 0.5) * 300;
  const n = Math.round(l / 74);
  for (let i = 2; i < n; i++) {
    const t = i / n, w = Math.sin(t * Math.PI) * bogen + Math.sin(t * Math.PI * 3) * welle * Math.sin(t * Math.PI);
    let x = a.x + (b.x - a.x) * t + qx * w, y = a.y + (b.y - a.y) * t + qy * w;
    for (const k of teiche) { const dx = (x - k.x) / 330, dy = (y - k.y) / 220, r = Math.hypot(dx, dy); if (r < 1) { x = k.x + dx / (r || 1) * 330; y = k.y + dy / (r || 1) * 220; } }
    punkte.push({ x: Math.max(80, Math.min(B - 80, x)), y: Math.max(170, Math.min(H - 60, y)), w: 0, sicht: 0 });
  }
  punkte.forEach((p, i) => { const q = punkte[i + 1] || b; p.w = Math.atan2(q.y - p.y, q.x - p.x); });
  return { art, punkte };
}
/** Sechs Dinge im Regal, drei davon mag das Tier */
export function regal(tier, rnd = Math.random) {
  const mag = TIERE[tier].futter, rest = ALLES_FUTTER.filter((f) => !mag.includes(f)), aus = [...mag];
  while (aus.length < 6) { const f = rest[Math.floor(rnd() * rest.length)]; if (!aus.includes(f)) aus.push(f); }
  return aus.map((f) => [rnd(), f]).sort((a, b) => a[0] - b[0]).map((x) => x[1]);
}
/** Tier ist gesund: ins Buch. Rückgabe: Meilensteine */
export function freilassen(d) {
  const t = d.patient.tier; d.gerettet++; d.buch[t] = (d.buch[t] || 0) + 1; d.patient = null;
  const n = Object.keys(d.buch).length;
  return [d.gerettet >= 1 && "tier-1", d.gerettet >= 6 && "tier-6", d.gerettet >= 15 && "tier-15", n >= 6 && "buch-6", n >= 12 && "buch-12", d.gerettet >= 30 && "tier-30", d.gerettet >= 60 && "tier-60", n >= 24 && "buch-24", n >= Object.keys(TIERE).length && "buch-30", goldene(d) >= 12 && "gold-12"].filter(Boolean);
}
