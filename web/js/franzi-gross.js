/* 9.1: die gewachsene Franzi (ab Level 25) - Arme und Beine aus zwölf gezeichneten Einzelteilen (Schablone 512 × 815).
   Jedes Glied dreht genau an Sebastians roten Kreuzen (franzi-schablone-V2_cuts): Schulter, Ellbogen, Handgelenk, Hüfte, Knie, Knöchel.
   HALTUNG gibt je Stimmung die Winkel vor (Grad, + im Uhrzeigersinn). Innen liegt je Gelenk eine Gruppe .f2-…, an der die Bewegungen
   aus start.css drehen; sie addieren sich zur Haltung. */
export const TEIL = { "oberarm-links": [69, 220, 56, 139], "unterarm-links": [46, 331, 54, 142], "hand-links": [24, 450, 91, 116],
  "oberarm-rechts": [386, 220, 55, 139], "unterarm-rechts": [410, 331, 55, 142], "hand-rechts": [396, 450, 91, 116],
  "oberschenkel-links": [160, 387, 61, 178], "unterschenkel-links": [164, 540, 56, 166], "fuss-links": [107, 689, 117, 69],
  "oberschenkel-rechts": [289, 387, 61, 178], "unterschenkel-rechts": [291, 539, 55, 166], "fuss-rechts": [286, 689, 117, 68] };
export const PUNKT = { "oberarm-links": [108, 275], "oberarm-rechts": [400, 275], "unterarm-links": [84, 340], "unterarm-rechts": [425, 340],
  "hand-links": [65, 456], "hand-rechts": [446, 455], "oberschenkel-links": [193, 438], "oberschenkel-rechts": [318, 438],
  "unterschenkel-links": [183, 551], "unterschenkel-rechts": [327, 551], "fuss-links": [201, 695], "fuss-rechts": [314, 695] };

/* al/ar = Arm links/rechts [Schulter, Ellbogen, Hand], bl/br = Bein [Hüfte, Knie, Knöchel]; vorn = diese Arme liegen vor dem Körper;
   kopf = Körper neigt sich; tief = alles sinkt (Hocke: die Füße bleiben am Boden) */
const HALTUNG = {
  froh: { al: [4, -8, -4], ar: [-4, 8, 4] },
  hallo: { al: [118, 28, 0], ar: [-26, 62, 14], br: [-5, 6, 0] },
  jubel: { al: [128, 18, 0], ar: [-128, -18, 0], bl: [6, -4, -2], br: [-6, 4, 2] },
  staunen: { al: [58, 82, 0], ar: [-58, -82, 0], bl: [3, 0, -3], br: [-3, 0, 3] },
  verliebt: { al: [6, -66, -30], ar: [-6, 66, 30], vorn: "lr", br: [-10, 26, -10], kopf: 3 },
  frech: { al: [112, 36, 0], ar: [-34, 74, 16], br: [-14, 44, -14], kopf: -3 },
  schlaf: { al: [-3, -6, 0], ar: [3, 6, 0], kopf: 3 },
  muede: { al: [-4, -4, 6], ar: [4, 4, -6], kopf: 4, bl: [4, -9, 5], br: [-4, 9, -5] },
  traurig: { al: [-6, -20, -4], ar: [6, 20, 4], kopf: 2, bl: [-3, 6, -3], br: [3, -6, 3] },
  grummelig: { al: [30, -72, -12], ar: [6, 12, 0], kopf: -2 },
  genervt: { al: [26, -62, -30], ar: [-26, 62, 30], bl: [4, 0, -4], br: [-6, 2, 4] },
  /* Pflege (Figur mit { haltung: … }): Gesicht und Haltung sind dann getrennt */
  essen: { al: [6, -94, -34], ar: [-26, 62, 14], vorn: "l", kopf: -2 },
  putzen: { al: [6, -84, -34], ar: [-4, 8, 4], vorn: "l" },
  schuss: { al: [44, 10, 0], ar: [-44, -10, 0], bl: [3, -4, 1], kopf: -3 },
  rubbeln: { al: [18, -70, 0], ar: [-18, 70, 0], vorn: "lr" },
  /* Trick-Training: Franzi zeigt den Pfeil mit dem ganzen Körper */
  links: { al: [66, 14, 0], ar: [-22, 66, 14], bl: [16, -8, -8], kopf: -6 },
  rechts: { al: [22, -66, -14], ar: [-66, -14, 0], br: [-16, 8, 8], kopf: 6 },
  hoch: { al: [138, 16, 0], ar: [-138, -16, 0] },
  runter: { al: [36, -14, 0], ar: [-36, 14, 0], bl: [34, -68, 34], br: [-34, 68, -34], tief: 42 },
  bauch: { al: [8, -70, -30], ar: [-8, 70, 30], vorn: "lr", kopf: 4, bl: [4, -9, 5], br: [-4, 9, -5] },
  schwindelig: { al: [70, 26, 10], ar: [-42, -34, -10], kopf: 7, bl: [8, -14, 6], br: [-4, 16, -12] },
};
const SEITE = { l: "links", r: "rechts" };

/** Teile der großen Franzi für eine Stimmung: { beine, hinten, vorn, kopf } als SVG-Text (fester Inhalt aus diesem Modul). */
export function franziGross(stimmung, farbe) {
  const h = HALTUNG[stimmung] || HALTUNG.froh, bunt = farbe === "grau" ? "" : `-${farbe}`;
  const teil = (n) => { const [x, y, b, ho] = TEIL[n]; return `<image href="/bilder/franzi-v2/${n}${bunt}.png" x="${x}" y="${y}" width="${b}" height="${ho}"/>`; };
  const gelenk = (n, grad, inhalt) => `<g transform="rotate(${grad} ${PUNKT[n].join(" ")})"><g class="f2-${n}">${inhalt}</g></g>`;
  const arm = (k) => { const s = SEITE[k], [a, b, c] = h["a" + k] || [0, 0, 0];
    return gelenk(`oberarm-${s}`, a, teil(`oberarm-${s}`) + gelenk(`unterarm-${s}`, b, teil(`unterarm-${s}`) + gelenk(`hand-${s}`, c, teil(`hand-${s}`)))); };
  const bein = (k) => { const s = SEITE[k], [a, b, c] = h["b" + k] || [0, 0, 0];
    return gelenk(`oberschenkel-${s}`, a, gelenk(`unterschenkel-${s}`, b, teil(`unterschenkel-${s}`) + gelenk(`fuss-${s}`, c, teil(`fuss-${s}`))) + teil(`oberschenkel-${s}`)); };
  const arme = (welche) => (welche ? `<g class="f2-arme">${[...welche].map(arm).join("")}</g>` : ""), vorn = h.vorn || "";
  return { beine: `<g class="f2-beine">${bein("l")}${bein("r")}</g>`, hinten: arme([..."lr"].filter((k) => !vorn.includes(k)).join("")), vorn: arme(vorn), kopf: h.kopf || 0, tief: h.tief || 0 };
}
/* Ganze Figur mit Armen; erhobene Hände dürfen oben hinausragen (overflow: visible) */
export const GROSS_FELD = "0 0 512 706", GROSS_SCHUB = -60;

/* Überall, wo Platz für die ganze Figur ist. In Kopfzeile, Kacheln und kleinen Ecken bleibt es beim Kopf mit Armen. */
export const GROSS_PLATZ = ["fz-figur", "mt-franzi-gross", "wecker-franzi", "nf-franzi", "franzi-sperre", "franzi-konfetti", "fs-figur",
  "melde-franzi", "welt-franzi", "wohnung-franzi", "lo-franzi", "le-franzi", "dk-figur", "tr-figur", "sl-figur", "ga-figur"];
