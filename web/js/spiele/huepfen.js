/* FernsehFranzi 6.8.4 (6.9.17 schöner) - „Franzi hüpft“: ein Jump'n'Run (eigener Entwurf im bekannten Genre).
 *
 * Steuerung passend zur Fernbedienung (kurze Tastendrücke): → einmal = Franzi läuft nach rechts, bis man ← drückt
 * (← hält an, nochmal ← läuft nach links) · OK oder ↑ springt · STOP zurück.
 * Sterne sammeln, über Lücken springen, Schnecken von oben plattdrücken (seitlich berührt: zurück zum letzten Fähnchen),
 * am Ende wartet die Zielflagge. Drei Level als kleine Textbilder. 30 Bilder pro Sekunde, nur sichtbare Kacheln (Pi 3).
 * 8.0.23: Stacheln (^) und Wasser (~) schicken zurück zum Fähnchen; Deko (t T Baum, r Stein, b Busch, z Zaun, p Schild).
 * 8.0.68: Texturen kommen von /bilder/spiele/huepfen/<name>.png - der Server liefert das eigene Bild der Eltern (Bild-Plätze →
 * „Franzi hüpft“), sonst die mitgelieferten, selbst gezeichneten Beispiele (8.0.139: kein privater Bilder-Ordner mehr; Höhle und
 * Wolken zeichnen ihre eigene Welt und nehmen nur hochgeladene Bilder). Eigene Level kommen aus web/bilder/privat/huepfen/level.json (Anleitung: /level-anleitung.html).
 * 8.0.104: Farbkarten-Level (PNG, 1 Pixel = 1 Kachel, 12 hoch) lädt die Eltern-Seite hoch - S = Start.
 * 8.0.106: neue Elemente - I Eis · - Steg (von unten durchspringbar) · J Sprungfeder · x Bröckelblock · m fahrende Plattform ·
 * 8.0.118: Kachel-Baukasten - eigene Kacheln (Bild + Art) aus der Eltern-Seite, Schrägen / und \.
 * W Flügel (8.0.114: danach Doppelsprung) · h Herz (schützt einmal) · k Schlüssel · D Tür · M Münze (5 Sterne) · B Biene · g Frosch; Grasränder und Stege aus den Tiles.
 * 8.0.152: feste Sprungmaße (2 Blöcke hoch, über 3er-Lücken) · Pilz = 2 Felder groß, doppelt so hoch und weit, bis zum nächsten Treffer ·
 * Flügel geben den Doppelsprung bis zum Zurück ans Fähnchen · Sprungfeder J lässt sich schieben · i Igel (Stacheln, nicht draufspringen) ·
 * Y Spuckblume (spuckt Samen) · ↓ auf einer Schräge = Rutschen (unverwundbar, räumt alle Gegner ab).
 * 8.0.155: 3 Leben (100 Sterne = +1, alle weg = Level von vorn) · K Kiste und ? ! % Wunderblöcke (von unten anspringen: zerbricht /
 * Münze, Pilz, Batterie kommt heraus; u = leerer Block) · R Skateboard (fährt schnell, nur springen, 1 Feld höher, schützt einmal) ·
 * C Batterie (Blitze: Joypad X/Y, Fernbedienung ↓, Tastatur M) · Sterne, Ziel und Gegenstände im Schwimm-Wasser.
 * 8.0.156: Ebenen - Himmel (Leiter/Sprung oben hinaus, unten herausfallen = zurück) und Erde (Erdloch d, Leiter oben hinaus = zurück).
 * Joypad zuerst (A springt, X/Y blitzt), Fernbedienung und Tastatur gehen auch.
 */
import { el, stufe, persoenlich } from "../gemeinsam.js";
import { kopf, ton, takt, canvasScharf, konfetti } from "./kern.js";
import { gemalt, ZEICHEN, schild } from "./spielgrafik.js";   /* v9 P19 */
import { highscoreAblauf, zeitText, EXTRAS } from "./huepfen-highscore.js";      /* 8.0.151 */
import { streifenVonBild } from "./streifen.js";                                  /* 8.0.158 */
import { istFrei, freischalten, stand, banner, erfolg } from "./spielstand.js";   /* 8.1 (A11) */

/* 8.0.207: alle eingebauten Level nach den Sprungmaßen von 8.0.152 neu gebaut (2 Blöcke hoch, 3er-Lücken, Stacheln einzeln,
   über Lücken frei) - geprüft mit tests/test_80207.py (Erreichbarkeit von Ziel und allen Sternen).
   # Boden · = Block · * Stern · s Schnecke · f Fähnchen (Zwischenstand) · Z Ziel · Leerzeichen = Luft
   8.0.23: ^ Stacheln · ~ Wasser · Deko ohne Wirkung: t T Baum · r Stein · b Busch · z Zaun · p Schild */
const LEVEL = [
  { name: "🌳 Wiese", himmel: ["#8fd3ff", "#e6f7ff"], boden: "#5bbf6a", block: "#c98a4b", karte: [
    "                                                                ",
    "                            * *                                 ",
    "                           =====                                ",
    "     * *                                  * *                   ",
    "    =====             ====         *     =====     *            ",
    "            s * *    f       s         f     s*           s  Z  ",
    "##################  ##############   ##############  ###########",
    "##################  ##############   ##############  ###########"] },
  { name: "🌲 Wald", bild: "wald", himmel: ["#9fd8ff", "#eaf8ff"], boden: "#5bbf6a", block: "#c98a4b", karte: [          /* 8.0.23 */
    "                                                                        ",
    "                                        * *                             ",
    "                                       =====                            ",
    "         * *                                        * *          * *    ",
    "        =====                *   =====             =====   *    ====    ",
    "   t r      s bp ^    f Tz          st     b   ^  f    sr     T    sb Z ",
    "############################~~~###########################~~~###########",
    "############################~~~###########################~~~###########"] },
  { name: "🪨 Höhle", welt: "hoehle", himmel: ["#2b2140", "#54406e"], boden: "#7a6a8a", block: "#a08cb8", karte: [
    "################################################################",
    "   * *                           * *                            ",
    "  ====                          ====                            ",
    "                  * *                               * *         ",
    "       ====      =====  *  =====      *        *   =====        ",
    "          s     f             s           f s            s   Z  ",
    "#############  ########   ############  #######  ###############",
    "#############  ########   ############  #######  ###############"] },
  { name: "☁️ Wolken", welt: "wolken", himmel: ["#ffb6d9", "#fff0f8"], boden: "#ffffff", block: "#ffd6ec", karte: [
    "                                                                ",
    "                        * *                                   Z ",
    "                        ===                                 ====",
    "            * *             * *            * *                  ",
    "        *   ===  *  ===  *  ===  *      *  ===  *      ====     ",
    "                    f         s            f s                  ",
    "#######   ######   #####   #####   ####   #####   ####          ",
    "#######   ######   #####   #####   ####   #####   ####          "] },
  { name: "🌈 Himmel & Erde", himmel: ["#8fd3ff", "#e6f7ff"], boden: "#5bbf6a", block: "#c98a4b", karte: [
    "                                          H                             ",
    "                                          H                             ",
    "                                          H                             ",
    "                       * * * *            H              C              ",
    "    *  *    ?!%        KKKKKKK AAAAAAA    H                             ",
    "  S                  f         A*A*A*A    H   R            i     f   Z  ",
    "###############################A*AAA*A######d###########   ############ ",
    "###############################AAAAAAA######d###########   ############ ",
  ],          /* 8.0.156 */
    ebenen: { himmel: [
    "                                                                        ",
    "                                      * W *                             ",
    "                                    =======                             ",
    "                              * *            M   * *                    ",
    "                             =====         =====-----                   ",
    "                                                                        ",
    "                                    -----------                         ",
    "                                                                        ",
  ], erde: [
    "############################################   ###################H#####",
    "############################################   ###################H#####",
    "                                     * * *                        H     ",
    "                                    KKKKKKK                       H     ",
    "                                  *            ?    * * *         H     ",
    "                                 ===     M        =======         H     ",
    "                                                                  H     ",
    "########################################################################",
  ] } },
  { name: "❄️ Eiswelt", welt: "eis", himmel: ["#bfe3ff", "#f4fbff"], boden: "#ffffff", block: "#8cc6ea",   /* 8.0.228 */ karte: [
    "                                                                        ",
    "                                  * *                                   ",
    "                                 IIIII                                  ",
    "        * *                                       * *                   ",
    "       -----          *    IIII        *    h    =====         *        ",
    "   r        s  *  *  f   ^      s         f    g         s   ^   s  Z   ",
    "#######IIIIIII###   ######IIIIII####   #########IIIII###   #############",
    "#######IIIIIII###   ######IIIIII####   #########IIIII###   #############"] },
  { name: "🌻 Blumenwiese", bild: "blumen", himmel: ["#9ee6ff", "#fff6e0"], boden: "#5bbf6a", block: "#e89ac7",                 /* 8.0.228 */ karte: [
    "                                                                        ",
    "              * W *                              * M *                  ",
    "             =======                            =======                 ",
    "     ?  M                    * *       B                      * *       ",
    "        ====                =====           ====        *    =====      ",
    "  S  b    g     f    Y   b        g   f       s  b       Y        g  Z  ",
    "###########################   ##########   #########   ###############  ",
    "###########################   ##########   #########   ###############  "] },
  { name: "🏰 Burg", welt: "burg", himmel: ["#f6c48b", "#fde9d0"], boden: "#8a8580", block: "#a39d96",          /* 8.0.228 */ karte: [
    "                                                                        ",
    "                      * *                               * *             ",
    "                     xxxxx                             =====            ",
    "     * *                         * *            M                 * *   ",
    "    =====       KKKK            =====          === ====          ====   ",
    "  S       s  f          i           ^             f         s        Z  ",
    "##########################~~~############   ################~~~#######  ",
    "##########################~~~############   ################~~~#######  "] },
  /* 8.1 (A11): vier neue Welten, eine nach der anderen frei (neu: true) - geprüft mit tests/test_80207.py */
  { name: "🏖️ Strand", bild: "strand", neu: true, himmel: ["#7fd6ff", "#fff3d6"], boden: "#f3d58a", block: "#e0a96d", karte: [
    "                                                                        ",
    "                         *M*                            * *             ",
    "                        =====                          ====             ",
    "      * *                             * *                               ",
    "     =====           =====           =====          ====          *     ",
    "  S  b       s    f    r           f  s    J      f   g         b  s Z  ",
    "##############~~~#############~~~#############~~~###########~~~#########",
    "##############~~~#############~~~#############~~~###########~~~#########"] },
  { name: "🍭 Zuckerland", bild: "zucker", neu: true, welt: "wolken", himmel: ["#ffd1ec", "#fff7fb"], boden: "#ff9ccf", block: "#ffd36e", karte: [
    "                                                                        ",
    "                      ***                          *W*                  ",
    "                     -----                         ====                 ",
    "                                 B % M                          * *     ",
    "      ?!           -----          =====         =====                   ",
    "  S       s f          g                f        s            K  i  fZ  ",
    "################   ##########   ############   ###########   ###########",
    "################   ##########   ############   ###########   ###########"] },
  { name: "🌙 Nachtwald", bild: "nacht", neu: true, himmel: ["#0d1240", "#3a3f7a"], boden: "#3f6f4a", block: "#7a5a3a", karte: [
    "                                                                        ",
    "                            * *                                         ",
    "                           =====                                        ",
    "       * *               h                    *M*                       ",
    "      =====             =====                 ====            *         ",
    "  S  t   s  ^   T  f          i  ^        f  t  s          ^   i   T Z  ",
    "####################   ###############   ##############   ##############",
    "####################   ###############   ##############   ##############"] },
  { name: "🌋 Vulkan", bild: "vulkan", neu: true, welt: "hoehle", himmel: ["#3a0d0d", "#a8431c"], boden: "#5a3a3a", block: "#c0623a", karte: [
    "################################################################        ",
    "                      *M*                                               ",
    "                     =====                                              ",
    "     * *                           * *             * *                  ",
    "    =====         xxxxx            KKK            =====         *       ",
    "  S     i       f   s           f  ^            f   i  J       s   Z    ",
    "###########~~~#############~~~#############~~~############~~~###########",
    "###########~~~#############~~~#############~~~############~~~###########"] },
];
const T = 40;                       /* Kachelgröße */
/* 8.0.152: Sprungmaße - Franzi ist 1 Feld groß, springt auf 2 Blöcke (nicht auf 3) und über ein 3er-Loch (nicht über ein 4er).
   Mit Pilz ist sie 2 Felder groß und springt doppelt so hoch und doppelt so weit (Sprung und Laufen × √2). */
const SCHWERE = 1.0, SPRUNG = 14.5, LAUF = 4.0, DOPPEL = 13, FEDER_SPRUNG = 20, KLEIN = 36, GROSS = 76;
const RUTSCH_MAX = 7;
/* 8.0.155: Leben, Skateboard (schnell, Sprung 1 Feld höher), Blitze */
const LEBEN_START = 3, STERNE_FUER_LEBEN = 100, BRETT_TEMPO = 7.5, BRETT_SPRUNG = 17, BLITZ_TEMPO = 10;
const BLOCK_INHALT = { "?": "M", "!": "P", "%": "C" };       /* Wunderblock → was oben herauskommt */
const IM_WASSER = "*MZhkWfFCRPGQUL";                         /* diese Felder liegen im Schwimm-Wasser, wenn es sie umgibt */
/* 8.0.158: Bildstreifen (Animation) und nicht quadratische Bilder. Das Spiel zeichnet überall „ein Bild in ein Feld“; statt des
   geladenen Bildes bekommt es dafür ein kleines Zeichenblatt mit dem gerade laufenden Bild des Streifens (8 Bilder je Sekunde).
   quadrat: ins Feld eingepasst (unten bündig, mittig) - für Felder und Gegenstände; Deko behält ihre eigene Größe.
   anzahl: Zahl der Bilder (von den Eltern) oder null = selbst erkennen. Unveränderte quadratische Einzelbilder bleiben, wie sie sind. */
const ANIM = [];
/* 8.0.169: Vorrats-Bilder (Bildstreifen, Hintergründe, Kacheln) im Arbeitsspeicher statt im knappen Grafikspeicher des Pi 3.
   Lief der voll, setzte sich der Grafikchip zurück (Fernseher sekundenlang schwarz) und die Vorrats-Bilder waren danach leer -
   ohne deckenden Hintergrund zogen alle Bilder Schlieren über das Spielfeld. */
const CPU = { willReadFrequently: true };
/* 8.0.162: Felder, die ein ganzes Feld füllen (Boden, Blöcke, Wasser …) - nie auf den sichtbaren Teil zuschneiden */
const KACHEL_NAMEN = new Set(["gras", "erde", "block", "wasser-oben", "wasser", "gras-links", "gras-rechts", "steg", "steg-links", "steg-rechts",
  "hang-hoch", "hang-runter", "eis", "broeckel", "block-leer", "kiste", "wunderblock", "tor", "tuer", "leiter", "schwimmwasser", "wind",
  "erdloch", "hintergrund", "huegel", "huegel2"]);
/* 8.0.162: sichtbarer Teil über alle Bilder des Streifens (Pakete: kleiner Frosch im 48er-Feld) - nur Bilder aus Kachel-Sets
   und nur bei sehr viel leerem Rand (sichtbar höchstens 40 % des Felds); die mitgelieferten Bilder bleiben, wie sie sind */
function sichtbar(bild, n, fw, fh) {
  try {
    const c = document.createElement("canvas"); c.width = fw * n; c.height = fh;
    const cg = c.getContext("2d", { willReadFrequently: true }); cg.drawImage(bild, 0, 0);
    const d = cg.getImageData(0, 0, c.width, fh).data;
    /* deckende Pixel je Spalte/Zeile über alle Bilder zählen - vereinzelte Glitzer-Punkte am Rand zählen nicht */
    const sp = new Array(fw).fill(0), ze = new Array(fh).fill(0);
    for (let y = 0; y < fh; y++) for (let x = 0; x < c.width; x++) if (d[(y * c.width + x) * 4 + 3] >= 128) { sp[x % fw]++; ze[y]++; }
    const grenze = (a) => Math.max(1, Math.max(...a) * 0.08);
    const gs = grenze(sp), gz = grenze(ze);
    let x0 = sp.findIndex((v) => v >= gs), x1 = fw - 1 - [...sp].reverse().findIndex((v) => v >= gs);
    const y0 = ze.findIndex((v) => v >= gz), y1 = fh - 1 - [...ze].reverse().findIndex((v) => v >= gz);
    if (x0 < 0) x1 = -1;
    if (x1 < 0) return null;
    const b = x1 - x0 + 1, h = y1 - y0 + 1;
    return b * h <= fw * fh * 0.4 ? { x: x0, y: y0, b, h } : null;
  } catch (_) { return null; }                                  /* fremde Adresse ohne Freigabe: ganzes Bild */
}
/* fest: nicht von selbst laufen (Bröckelblock zerfällt nur, wenn Franzi darauf steht - bildNr wählt das Bild) */
function streifen(bild, anzahl, quadrat, { zuschneiden = false, fest = false } = {}) {
  const n = Math.max(1, anzahl ?? streifenVonBild(bild));
  const zw = Math.floor(bild.naturalWidth / n), zh = bild.naturalHeight;
  const r = zuschneiden && quadrat ? sichtbar(bild, n, zw, zh) : null;
  const fw = r ? r.b : zw, fh = r ? r.h : zh;
  if (n === 1 && !r && (!quadrat || fw === fh)) return bild;
  const s = Math.max(fw, fh), c = document.createElement("canvas");
  c.width = quadrat ? s : fw; c.height = quadrat ? s : fh;
  const e = { bild, c, g: c.getContext("2d", CPU), n, zw, fw, fh, sx: r ? r.x : 0, sy: r ? r.y : 0, nr: -1 };
  animBild(e, 0);
  if (n > 1 && !fest) ANIM.push(e);
  if (fest) c.anim = e;
  return c;
}
function animBild(e, nr) {
  if (nr === e.nr) return;
  e.nr = nr;
  e.g.clearRect(0, 0, e.c.width, e.c.height);
  e.g.drawImage(e.bild, nr * e.zw + e.sx, e.sy, e.fw, e.fh, (e.c.width - e.fw) / 2, e.c.height - e.fh, e.fw, e.fh);
}
const bildNr = (b, anteil) => { if (b?.anim) animBild(b.anim, Math.min(b.anim.n - 1, Math.max(0, Math.floor(anteil * b.anim.n)))); return b; };
function animTakt() {
  const t = Math.floor(performance.now() / 125);
  for (let i = ANIM.length - 1; i >= 0; i--) animBild(ANIM[i], t % ANIM[i].n);
}
let STREIFEN = {};
let GEGNER_GROESSE = {};           /* 8.0.163: Größe der Gegner-Bilder je Art (Eltern-Regler, 0.5-2) */                 /* Bild-Platz-Name → Bilder im Streifen (vom Server; sonst 1) */
/* 8.0.23: Pixel-Grafiken (8.0.68: eigene der Eltern, privat oder mitgelieferte Beispiele) */
const PIX = {};
const PIX_NAMEN = ["gras", "erde", "block", "stacheln", "wasser-oben", "wasser", "baum", "baum2", "stein", "busch", "zaun", "schild", "huegel", "huegel2", "halm",
                   "gras-links", "gras-rechts", "steg", "steg-links", "steg-rechts"];        /* 8.0.106 */
/* 8.0.118: Bilder der eigenen Kacheln (einmal je Seite geladen) */
const EIGEN_PIX = {}, EIGEN_FERTIG = {}, EIGEN_BILDER = {};      /* 8.0.158: Bilder im Streifen je eigener Kachel */
const eigenBild = (id) => {
  if (EIGEN_FERTIG[id]) return EIGEN_FERTIG[id];
  if (!EIGEN_PIX[id]) { const i = new Image(); i.src = `/api/huepfen/kachel?id=${encodeURIComponent(id)}&v=${LADE_STAND}`; EIGEN_PIX[id] = i; }
  const i = EIGEN_PIX[id];
  return i.complete && i.naturalWidth ? (EIGEN_FERTIG[id] = streifen(i, EIGEN_BILDER[id] ?? null, true)) : null;
};
const LADE_STAND = Date.now();
const PIX_ROH = {};
const PIX_FREI = new Set(["huegel", "huegel2"]);                    /* Hügel: breite Bilder, nie zerschneiden */
const pixSetzen = (n) => { const i = PIX_ROH[n]; if (i) PIX[n] = PIX_FREI.has(n) ? i : streifen(i, STREIFEN[n] || 1, !DEKO_NAMEN.has(n)); };
function pixLaden() {
  for (const n of PIX_NAMEN) {
    if (PIX_ROH[n]) continue;
    const i = new Image(); PIX_ROH[n] = i; i.onload = () => pixSetzen(n); i.src = `/bilder/spiele/huepfen/${n}.png?v=${LADE_STAND}`;
  }
}
/* 8.0.136: eigene Texturen der Eltern für alle übrigen Teile (Hintergrund, Ziel, Tür, Gegenstände, Gegner …) - nur die, die es
   wirklich gibt (Liste kommt mit /api/huepfen/sets); sonst zeichnet das Spiel wie bisher selbst */
const TEX = {}, TEX_FERTIG = {};
function texLaden(namen) {
  for (const n of namen || []) { if (TEX[n]) continue; const i = new Image(); i.src = `/bilder/spiele/huepfen/${n}.png?v=${LADE_STAND}`; TEX[n] = i; }
}
const tex = (n) => TEX_FERTIG[n] || (TEX[n]?.complete && TEX[n].naturalWidth
  ? (TEX_FERTIG[n] = n === "hintergrund" ? TEX[n] : streifen(TEX[n], STREIFEN[n] || 1, true, { fest: n === "broeckel" })) : null);
const TEX_ZEICHEN = { "*": "stern", M: "muenze", h: "herz", k: "schluessel", W: "fluegel", G: "portalkanone", Q: "seifenblase", U: "magnet", P: "pilz",
                      f: "faehnchen", F: "faehnchen-an", Z: "ziel", H: "leiter", A: "schwimmwasser", V: "wind", E: "tor", L: "schalter", l: "schalter-an",
                      X: "ausgang", o: "portal-blau", O: "portal-orange", I: "eis", J: "feder", x: "broeckel", D: "tuer", "/": "hang-hoch", "\\": "hang-runter",
                      K: "kiste", "?": "wunderblock", "!": "wunderblock", "%": "wunderblock", u: "block-leer", R: "skateboard", C: "batterie", d: "erdloch" };   /* 8.0.155/156 */
/* 8.0.125: Kachel-Sets - je Set eigene Bilder je Rolle (gleiche Namen wie PIX, dazu Schrägen, Eis, Tür …, Hintergrund) */
const SET_PIX = {};
function setPix(set) {
  if (!SET_PIX[set.id]) {
    const p = SET_PIX[set.id] = {};
    for (const [rolle, url] of Object.entries(set.rollen || {})) {
      const i = new Image();
      i.onload = () => { p[rolle] = /^(hinten-|huegel)/.test(rolle) ? i : streifen(i, set.bilder?.[rolle] ?? null, !DEKO_NAMEN.has(rolle),
        { zuschneiden: !KACHEL_NAMEN.has(rolle), fest: rolle === "broeckel" }); };   /* 8.0.158, 8.0.162 */
      i.src = url;
    }
  }
  return SET_PIX[set.id];
}
/* 8.0.127: austauschbare Spielfigur - Posen aus Bildstreifen oder Einzelbildern ([Adresse, Nummer, Bilder im Streifen]) */
const FIGUR_PIX = {};
const figurBild = (url) => {
  if (!FIGUR_PIX[url]) { const i = new Image(); i.src = url; FIGUR_PIX[url] = i; }
  return FIGUR_PIX[url].complete && FIGUR_PIX[url].naturalWidth ? FIGUR_PIX[url] : null;
};
/* 8.0.157: sichtbarer Teil eines Bildes (Pakete haben oft viel leeren Rand, z. B. kleiner Slime im 128er-Feld) -
   einmal je Bild ausgemessen: Vereinigung über alle Bilder des Streifens, in Pixeln einer Zelle {x, y, b, h} */
const FIGUR_RAHMEN = {};
function figurRahmen(bild, url, von) {
  if (FIGUR_RAHMEN[url]) return FIGUR_RAHMEN[url];
  const sb = Math.floor(bild.naturalWidth / von), sh = bild.naturalHeight;
  let r = { x: 0, y: 0, b: sb, h: sh };
  try {
    const c = document.createElement("canvas"); c.width = bild.naturalWidth; c.height = sh;
    const cg = c.getContext("2d", { willReadFrequently: true }); cg.drawImage(bild, 0, 0);
    const d = cg.getImageData(0, 0, c.width, sh).data;
    let x0 = sb, y0 = sh, x1 = -1, y1 = -1;
    for (let y = 0; y < sh; y++) for (let x = 0; x < c.width; x++) {
      if (d[(y * c.width + x) * 4 + 3] < 24) continue;
      const cx = x % sb;
      if (cx < x0) x0 = cx; if (cx > x1) x1 = cx; if (y < y0) y0 = y; if (y > y1) y1 = y;
    }
    if (x1 >= x0 && y1 >= y0) r = { x: x0, y: y0, b: x1 - x0 + 1, h: y1 - y0 + 1 };
  } catch (_) { /* fremde Herkunft o. Ä.: ganzes Bild */ }
  return (FIGUR_RAHMEN[url] = r);
}
const figurWahlLesen = () => { try { return localStorage.getItem(persoenlich("ff-huepfen-figur")); } catch (_) { return null; } };
const figurWahlMerken = (id) => { try { localStorage.setItem(persoenlich("ff-huepfen-figur"), id); } catch (_) { /* ohne */ } };
const DEKO = { t: ["baum", "🌳"], T: ["baum2", "🌲"], r: ["stein", "🪨"], b: ["busch", "🌸"], z: ["zaun", "🪵"], p: ["schild", "🪧"] };
const DEKO_NAMEN = new Set(["baum", "baum2", "stein", "busch", "zaun", "schild", "halm"]);

/* v9 P19: gezeichnete Grafik (werkzeuge/spielgrafik.py huepfen). Je Welt ein Streifen mit 12 Kacheln und drei Hintergrund-Lagen,
   geladen erst mit dem Level; dazu die Teile (Sterne, Gegner, Türen …). Alles wird einmal auf die Bildschirmgröße gebracht und
   danach nur noch kopiert (Pi 3). Bilder der Eltern (Kachel-Sets, Bild-Plätze, eigene Kacheln) gehen weiter vor. */
const WELT_KACHELN = ["gras", "erde", "block", "gras-links", "gras-rechts", "erde-links", "erde-rechts", "steg", "steg-links", "steg-rechts", "hang-hoch", "hang-runter"];
const BODEN_NAMEN = new Set(WELT_KACHELN);
const TEILE = ["eis", "feder", "broeckel", "plattform", "leiter", "stern", "muenze", "herz", "schluessel", "fluegel", "portalkanone", "seifenblase", "magnet",
  "pilz", "schnecke", "biene", "frosch", "igel", "spuckblume", "samen", "kiste", "wunderblock", "wunderblock-pilz", "wunderblock-blitz", "block-leer", "erdloch",
  "skateboard", "batterie", "blitz", "faehnchen", "faehnchen-an", "ziel", "tuer", "schalter", "schalter-an", "tor", "ausgang", "portal-blau", "portal-orange"];
const DEKO_BREIT = { baum: 100, baum2: 104, stein: 44, busch: 60, zaun: 44, schild: 48, halm: 30 };   /* Breite in Spiel-Einheiten (Feld = 40) */
const GEMALT = {}, WELT_BILD = {};
const LEER = {};                    /* einfarbiges Feld, bis die Bilder geladen sind (oder wenn ein Set keine hat) */
const LEER_KACHEL = (farbe) => { if (!LEER[farbe]) { const c = LEER[farbe] = document.createElement("canvas"); c.width = c.height = T; const w = c.getContext("2d", CPU);
  w.fillStyle = farbe || "#5bbf6a"; w.fillRect(0, 0, T, T); w.strokeStyle = "rgba(74,24,8,.35)"; w.lineWidth = 2; w.strokeRect(1, 1, T - 2, T - 2); } return LEER[farbe]; };
const bildLaden = (url) => { const i = new Image(); i.src = url; return i; };
/** Bild (oder Ausschnitt) in der Größe b × h Spiel-Einheiten für den Maßstab m vorzeichnen; .logik = Breite in Spiel-Einheiten */
function passend(bild, m, b, h = b, sx = 0, sb = bild.naturalWidth) {
  const c = document.createElement("canvas"); c.width = Math.max(1, Math.round(b * m)); c.height = Math.max(1, Math.round(h * m));
  const w = c.getContext("2d", CPU); w.imageSmoothingQuality = "high";
  w.drawImage(bild, sx, 0, sb, bild.naturalHeight, 0, 0, c.width, c.height);
  c.logik = b;
  return c;
}
/* Kacheln des Levels: eigene Bilder der Eltern, sonst die gezeichneten der Welt. Liefert ein Objekt, das sich beim Laden füllt. */
function weltBilder(welt, m, eigene) {
  const P = {};
  const setzen = () => { for (const n of eigene) if (PIX[n]) P[n] = PIX[n]; };
  const w = WELT_BILD[welt] ||= bildLaden(`/bilder/spiele/huepfen/gemalt/${welt}.png`);
  const boden = () => { WELT_KACHELN.forEach((n, i) => { P[n] = passend(w, m, T, T, i * w.naturalHeight, w.naturalHeight); });
    if (eigene.has("gras") || eigene.has("erde")) for (const n of WELT_KACHELN) if (/^(gras-|erde-)/.test(n)) delete P[n];   /* eigener Boden: keine gezeichneten Ränder dazwischen */
    setzen(); };
  if (w.complete && w.naturalWidth) boden(); else w.addEventListener("load", boden, { once: true });
  for (const n of ["stacheln", ...(welt === "vulkan" ? [] : ["wasser", "wasser-oben"]), ...Object.keys(DEKO_BREIT)]) {
    if (eigene.has(n)) continue;
    const i = PIX_ROH[n]; if (!i) continue;
    const fertig = () => { P[n] = passend(i, m, DEKO_BREIT[n] || T); };
    if (i.complete && i.naturalWidth) fertig(); else i.addEventListener("load", fertig, { once: true });
  }
  if (welt === "vulkan") for (const n of ["wasser", "wasser-oben"]) {      /* im Vulkan fließt Lava (dieselbe Gefahr) */
    if (eigene.has(n)) continue;
    const i = bildLaden(`/bilder/spiele/huepfen/${n.replace("wasser", "lava")}.png`); i.onload = () => { P[n] = passend(i, m, T); };
  }
  setzen();
  return P;
}
/* Teile ohne eigenes Bild: gezeichnet, einmal je Maßstab */
let TEIL_FERTIG = {}, TEIL_MASS = 0;
function teil(n) {
  if (TEIL_FERTIG[n]) return TEIL_FERTIG[n];
  const i = GEMALT[n];
  return i?.complete && i.naturalWidth ? (TEIL_FERTIG[n] = passend(i, TEIL_MASS, T)) : null;
}
function teileLaden() { for (const n of TEILE) GEMALT[n] ||= bildLaden(`/bilder/spiele/huepfen/${n}.png?v=${LADE_STAND}`); }

/** 6.9.17: Hintergrund-Lagen einmal vorzeichnen (je Level) - je Bild nur drawImage. v9 P19: gemalte Szene je Welt; bis sie da ist,
    steht der Himmel-Verlauf. „nah“ gibt es nur in der Stufe hoch. */
function vorzeichnen(L, B, H, hoch, welt, gemalterHimmel, m) {
  const leinwand = () => { const c = document.createElement("canvas"); c.width = Math.round(B * m); c.height = Math.round(H * m); const w = c.getContext("2d", CPU); w.scale(c.width / B, c.height / H); return [c, w]; };
  const [himmel, h1] = leinwand();                          /* in Bildschirm-Auflösung: jedes Bild nur kopieren, nie skalieren (Pi 3) */
  const v = h1.createLinearGradient(0, 0, 0, H);
  v.addColorStop(0, L.himmel[0]); v.addColorStop(1, L.himmel[1]);
  h1.fillStyle = v; h1.fillRect(0, 0, B, H);
  const aus = { himmel, fern: null, nah: null, schweber: { hoehle: "#bfa8ff", burg: "#ffe9a8", wiese: "#fff8c0", vulkan: "#ffb03c", nacht: "#fff0a8" }[welt] || "#ffffff" };
  /* Lage unten bündig, Höhe = Spielfeld; so breit, dass sie sich ohne Naht wiederholt */
  const lage = (n) => { const i = bildLaden(`/bilder/spiele/huepfen/gemalt/${welt}-${n}.png`); i.onload = () => {
    const h = Math.min(H, 480), b = Math.max(B, Math.round(i.naturalWidth * h / i.naturalHeight)), c = document.createElement("canvas");
    c.width = Math.round(b * m); c.height = Math.round(H * m); const w = c.getContext("2d", CPU); w.imageSmoothingQuality = "high"; w.drawImage(i, 0, Math.round((H - h) * m), c.width, Math.round(h * m));
    /* der leere Himmel über Hügeln und Bäumen wird abgeschnitten - durchsichtige Fläche zu mischen kostet am Pi 3 so viel wie volle */
    let y = 0; try { const d = w.getImageData(0, 0, c.width, c.height).data; y = Math.floor(d.findIndex((v, k) => k % 4 === 3 && v > 8) / 4 / c.width); } catch (_) { y = 0; }
    if (y > 0) { const s = document.createElement("canvas"); s.width = c.width; s.height = c.height - y; s.getContext("2d", CPU).drawImage(c, 0, -y); s.oben = y; aus[n] = s; } else aus[n] = c; }; };
  if (gemalterHimmel) { const i = bildLaden(`/bilder/spiele/huepfen/gemalt/${welt}-himmel.jpg`);
    i.onload = () => { const f = Math.max(B / i.naturalWidth, H / i.naturalHeight), b = i.naturalWidth * f, h = i.naturalHeight * f;
      h1.imageSmoothingQuality = "high"; h1.drawImage(i, (B - b) / 2, H - h, b, h); }; }
  lage("fern"); if (hoch) lage("nah");
  return aus;
}

export const _intern = { streifen, bildNr, ANIM };   /* 8.0.162: nur für Browser-Tests */
export default {
  symbol: "🦘",
  oeffne(box, api) {
    const { inhalt, punkte, hilfe } = kopf(box, "🦘 Franzi hüpft", "→ / ← laufen und anhalten · OK springen · ↓ am Hang rutschen · STOP zurück");
    let spiel = null, auswahl = null;
    gemalt(box, "action");
    pixLaden(); teileLaden();
    const test = api.testLevel;                           /* 8.0.105: Eltern-Seite testet genau ein Level */
    let eigene = [];                                      /* 8.0.23: eigene Level (level.json im privaten Ordner) */
    if (!test) fetch("/bilder/privat/huepfen/level.json").then((a) => (a.ok ? a.json() : [])).then((l) => {
      eigene = (Array.isArray(l) ? l : []).filter((x) => x && Array.isArray(x.karte) && x.karte.length >= 4 && x.karte.length <= 12)
        .map((x) => ({ name: "⭐ " + String(x.name || "Eigenes Level").slice(0, 30), himmel: x.himmel || ["#8fd3ff", "#e6f7ff"], boden: x.boden || "#5bbf6a",
                       block: x.block || "#c98a4b", karte: x.karte.map((z) => String(z).slice(0, 400)) }));
      if (eigene.length && auswahl && !spiel) menueZeigen();
    }).catch(() => {});
    /* 8.0.104: Farbkarten-Level der Eltern (Eltern-Seite → Franzi hüpft → Level) - der Server hat sie schon geprüft */
    let farbkarten = [];
    const farbkartenLaden = () => (api.hole ? api.hole("/api/huepfen/level") : fetch("/api/huepfen/level").then((a) => a.json())).then((d) => {
      farbkarten = (d.level || []).filter((x) => Array.isArray(x.karte) && x.karte.length === 12)
        .map((x) => ({ name: (x.kind ? "🧒 " : "🎨 ") + String(x.name || "Level").slice(0, 30), kind: Boolean(x.kind), gruppe: x.kind ? "kind" : "eltern", himmel: ["#8fd3ff", "#e6f7ff"], boden: "#5bbf6a", block: "#c98a4b", karte: x.karte, eigen: x.eigen || {}, set: x.set || "",
                       schluessel: x.datei || "", ziele: x.ziele || {}, weiter: x.weiter || "", ebenen: x.ebenen || {} }));   /* 8.0.128: Verknüpfungen, 8.0.156: Ebenen */
      if (farbkarten.length && auswahl && !spiel) menueZeigen();
    }).catch(() => {});
    if (!test) farbkartenLaden();
    /* 8.0.138: Level bauen am Fernseher - nur mit Fernseher-API (sende) und wenn die Eltern es erlauben */
    let kindBaut = false, bau = null, probe = null;
    if (!test && api.sende && api.hole) api.hole("/api/huepfen/kind-level").then((d) => {
      kindBaut = Boolean(d.darf);
      if (kindBaut && auswahl && !spiel) menueZeigen();
    }).catch(() => {});
    function bauOeffnen(text) {
      spiel?.stopp(); spiel = null; auswahl = null; probe = null;
      if (bau) { bau.zeigen(text); return; }
      import("./levelbau.js").then(({ levelBau }) => {
        bau = levelBau(inhalt, punkte, hilfe, api, {
          spielen: (l) => { probe = { name: "🧪 " + l.name, himmel: ["#8fd3ff", "#e6f7ff"], boden: "#5bbf6a", block: "#c98a4b", karte: l.karte, eigen: {}, ebenen: l.ebenen || {} }; starte(probe); },
          fertig: () => { bau = null; hilfe.textContent = "→ / ← laufen und anhalten · OK springen · ↓ am Hang rutschen · STOP zurück"; farbkartenLaden(); menueZeigen(); },
        });
      }).catch(() => { menueZeigen("⚠️ Der Baukasten lädt gerade nicht."); });
    }
    /* 8.0.150: Bilder zum Nachmalen - das Kind sucht sich ein Bild aus, malt es auf Papier, die Eltern laden es hoch */
    let malen = null;
    function malenOeffnen() {
      spiel?.stopp(); spiel = null; auswahl = null;
      import("./nachmalen.js").then(({ nachmalen }) => {
        malen = nachmalen(inhalt, punkte, hilfe, api, {
          fertig: () => { malen = null; hilfe.textContent = "→ / ← laufen und anhalten · OK springen · ↓ am Hang rutschen · STOP zurück"; menueZeigen(); },
        });
      }).catch(() => { menueZeigen("⚠️ Die Bilder laden gerade nicht."); });
    }
    /* 8.0.125: Kachel-Sets und Zuordnung je Level (eingebaute: „eingebaut-<nr>“, sonst Vorlage des Levels) */
    let sets = [], levelInfo = {}, eigenePixNamen = [];
    const setsGeladen = (api.hole ? api.hole("/api/huepfen/sets") : fetch("/api/huepfen/sets").then((a) => a.json())).then((d) => {
      sets = Array.isArray(d.sets) ? d.sets : []; levelInfo = d.level_info || {};
      GEGNER_GROESSE = d.gegner_groessen && typeof d.gegner_groessen === "object" ? d.gegner_groessen : {};   /* 8.0.163 */
      STREIFEN = d.streifen && typeof d.streifen === "object" ? d.streifen : {};   /* 8.0.158: vor den Bildern */
      for (const n of Object.keys(STREIFEN)) { delete TEX_FERTIG[n]; pixSetzen(n); }
      texLaden(d.texturen);                                    /* 8.0.136 */
      eigenePixNamen = Array.isArray(d.eigene_pix) ? d.eigene_pix : [];   /* 8.0.139 */
      sets.forEach(setPix);                                    /* Bilder schon im Menü vorladen */
    }).catch(() => {});
    const setFuer = (L, nr) => {
      const id = L.set || (nr < LEVEL.length ? levelInfo["eingebaut-" + nr]?.set : "");
      return sets.find((s) => s.id === id) || null;            /* 8.0.139: keine automatische Zuordnung fremder Pakete mehr */
    };
    /* 8.0.127: Figuren - die Eltern wählen eine aus; darf das Kind wählen, kommt „Figur wechseln“ ins Menü */
    let figuren = [], figurId = "", kindWaehlt = false;
    (api.hole ? api.hole("/api/huepfen/figuren") : fetch("/api/huepfen/figuren").then((a) => a.json())).then((d) => {
      figuren = Array.isArray(d.figuren) ? d.figuren : [];
      kindWaehlt = Boolean(d.kind_waehlt) && figuren.length > 0;
      const gemerkt = figurWahlLesen();
      figurId = kindWaehlt && gemerkt !== null && (gemerkt === "" || figuren.some((f) => f.id === gemerkt)) ? gemerkt : d.aktiv || "";
      for (const f of figuren) for (const bilder of Object.values(f.posen || {})) for (const [url] of bilder) figurBild(url);
      if (kindWaehlt && auswahl && !spiel) menueZeigen();
    }).catch(() => {});
    const figur = () => figuren.find((f) => f.id === figurId) || null;
    const testWelt = test && { name: "🧪 " + String(test.name || "Level").slice(0, 30), himmel: ["#8fd3ff", "#e6f7ff"], boden: "#5bbf6a", block: "#c98a4b", karte: test.karte, eigen: test.eigen || {}, ebenen: test.ebenen || {}, set: test.set || "" };   /* 8.0.163: mit Kachel-Set */
    const alleLevel = () => (test ? [testWelt] : LEVEL.map((l, i) => ({ ...l, schluessel: "eingebaut-" + i })).concat(farbkarten, eigene));
    const levelNr = (schluessel) => (schluessel ? alleLevel().findIndex((l) => l.schluessel === schluessel) : -1);   /* 8.0.128 */

    /* 8.0.151: Highscores je Level (beste Punktzahl steht im Menü) */
    let highscores = {}, ende = null;
    const highscoresLaden = () => (api.hole ? api.hole("/api/huepfen/highscores").then((d) => {
      highscores = d.highscores || {};
      if (auswahl && !spiel && !ende) menueZeigen();
    }).catch(() => {}) : null);
    if (!test) highscoresLaden();
    const bester = (l) => highscores[l.schluessel]?.[0];

    let menueStelle = 0;
    /* 8.1 (A11): neue Welten nacheinander frei (die erste sofort); geschaffte eingebaute Level zählen für die Sticker,
       alle Sterne eines Levels geben eine Krone 👑 im Menü */
    const SPIEL = "huepfen";
    const NEUE = LEVEL.map((l, i) => (l.neu ? "eingebaut-" + i : null)).filter(Boolean);
    function weltFrei(l) {
      const i = NEUE.indexOf(l.schluessel);
      return i <= 0 || istFrei(SPIEL, "ziel-" + NEUE[i - 1]);
    }
    function geschafftMerken(schluessel, alleSterne) {
      if (!schluessel || !String(schluessel).startsWith("eingebaut-") || test) return;
      const neu = freischalten(SPIEL, "ziel-" + schluessel);
      if (alleSterne && freischalten(SPIEL, "alle-" + schluessel)) banner(box, "👑 Alle Sterne in dieser Welt!");
      if (!neu) return;
      const i = NEUE.indexOf(schluessel);
      if (i >= 0 && i + 1 < NEUE.length) banner(box, `🔓 Neue Welt: ${LEVEL[+NEUE[i + 1].split("-")[1]].name}!`, "frei");
      erfolg(api, "huepfen", stand(SPIEL).frei.filter((x) => x.startsWith("ziel-eingebaut-")).length);
    }
    /* 8.0.163: Menü in Gruppen (Welten · Extra-Level · Meine Level · Mehr) - ← → wählt, ↑ ↓ springt in die Gruppe darüber/darunter */
    const GRUPPEN = [["welt", "🌍 Welten"], ["neu", "✨ Neue Welten"], ["eltern", "🎨 Extra-Level"], ["kind", "🧒 Meine Level"], ["mehr", "⚙️ Mehr"]];
    function menueGruppen(box, eintraege, gewaehlt = 0) {
      const knoepfe = [], start = [];
      for (const [id, titel] of GRUPPEN) {
        const hier = eintraege.map((e, i) => [e, i]).filter(([e]) => e.gruppe === id);
        if (!hier.length) continue;
        start.push(hier[0][1]);
        const reihe = el("div", { class: "knopfreihe gross hf-gruppe" });
        for (const [e, i] of hier) {
          const k = el("button", { class: "knopf", type: "button", tabindex: "-1", text: e.text });
          k.addEventListener("click", () => e.aktion()); reihe.append(k); knoepfe[i] = k;
        }
        box.append(el("p", { class: "hf-gruppe-titel", text: titel }), reihe);
      }
      let i = Math.min(gewaehlt, eintraege.length - 1);
      const zeige = () => knoepfe.forEach((k, n) => k?.classList.toggle("gewaehlt", n === i));
      zeige();
      const gruppeVon = (n) => start.filter((s) => s <= n).length - 1;
      return {
        knoepfe,
        taste(t) {
          if (t === "ArrowLeft") { i = (i + eintraege.length - 1) % eintraege.length; }
          else if (t === "ArrowRight") { i = (i + 1) % eintraege.length; }
          else if (t === "ArrowUp" || t === "ArrowDown") {
            const g = gruppeVon(i), ziel = g + (t === "ArrowUp" ? -1 : 1);
            if (ziel < 0 || ziel >= start.length) { ton("fehler"); return true; }
            i = start[ziel];
          } else if (t === "Enter" || t === " ") { eintraege[i].aktion(); return true; }
          else return false;
          zeige(); knoepfe[i]?.scrollIntoView?.({ block: "nearest" }); ton("bewegen"); return true;
        },
      };
    }
    function menueZeigen(text = "Welche Welt?") {
      spiel?.stopp(); spiel = null;
      punkte.textContent = "";
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text }));
      inhalt.replaceChildren(spalte);
      ende = null;
      const eintraege = alleLevel().map((l, i) => {
        const zu = !weltFrei(l), krone = l.schluessel && istFrei(SPIEL, "alle-" + l.schluessel);
        return { text: zu ? `🔒 ${l.name.slice(l.name.indexOf(" ") + 1)}` : l.name + (krone ? " 👑" : "") + (bester(l) ? `  🏆 ${bester(l).punkte}` : ""),
                 zu, aktion: () => (zu ? (ton("fehler"), banner(box, "Schaff erst die Welt davor!", "gesperrt")) : starte(i)), gruppe: l.neu ? "neu" : l.gruppe || "welt" };
      });
      if (kindBaut) eintraege.push({ text: "🛠 Level bauen", aktion: () => bauOeffnen(), gruppe: "mehr" });
      if (!test && api.sende && api.hole) eintraege.push({ text: "🖍️ Bilder zum Nachmalen", aktion: () => malenOeffnen(), gruppe: "mehr" });
      if (kindWaehlt) {
        const namen = [["", "🦘 Franzi"], ...figuren.map((f) => [f.id, "🧸 " + f.name])];
        const jetzt = namen.find(([id]) => id === figurId) || namen[0];
        eintraege.push({ text: "Figur: " + jetzt[1].slice(3), gruppe: "mehr", aktion: () => {
          const i = namen.findIndex(([id]) => id === figurId);
          figurId = namen[(i + 1) % namen.length][0]; figurWahlMerken(figurId); ton("bewegen");
          menueStelle = eintraege.length - 1;
          menueZeigen(text);
        } });
      }
      auswahl = menueGruppen(spalte, eintraege, menueStelle);
      auswahl.knoepfe.forEach((k, i) => { if (eintraege[i]?.zu) k?.classList.add("sp-zu"); });
      menueStelle = 0;
    }

    /* 8.0.155/156: ein „Lauf“ = ein Level von Anfang bis Ziel - Leben und Veränderungen der Karten (gesammelt, zerschlagen …)
       je Ebene bleiben über Ebenen-Wechsel erhalten. opt.ebene fehlt = neuer Lauf. */
    let lauf = null;
    function starte(nr, opt = {}) {
      auswahl = null;
      const ebene = opt.ebene || "haupt";
      if (!opt.ebene) lauf = { leben: opt.leben ?? LEBEN_START, lebenSterne: opt.lebenSterne ?? 0, weg: { haupt: new Map(), himmel: new Map(), erde: new Map() } };
      const LL = typeof nr === "object" ? nr : alleLevel()[nr];
      const quelle = ebene === "haupt" ? LL.karte : LL.ebenen?.[ebene];
      if (!quelle) { starte(nr); return; }
      /* 8.0.156: Himmel sieht aus wie die Wolken-Welt, Erde wie die Höhle (eigene Kachel-Sets gelten weiter) */
      const EBENEN_WELT = { himmel: { welt: "wolken", himmel: ["#9fd8ff", "#f4fbff"], boden: "#ffffff", block: "#ffd6ec" },
                            erde: { welt: "hoehle", himmel: ["#2b2140", "#54406e"], boden: "#7a6a8a", block: "#a08cb8" } };
      const L0 = ebene === "haupt" ? LL : { ...LL, ...EBENEN_WELT[ebene], karte: quelle }, laenge = Math.max(...L0.karte.map((z) => z.length));
      const set = test ? sets.find((s) => s.id === test.set) || null : typeof nr === "object" ? null : setFuer(L0, nr);   /* 8.0.125, 8.0.163 */
      const L = set ? { ...L0, himmel: set.himmel || L0.himmel } : L0;
      /* 8.0.139: Höhle und Wolken nehmen nur Bilder, die die Eltern wirklich hochgeladen haben - nie die grünen Beispiele */
      const welt = L0.bild || L0.welt || "wiese", eigenePix = new Set(eigenePixNamen);
      let P = set ? setPix(set) : {};                      /* v9 P19: ohne Set die gezeichneten Kacheln der Welt (weltBilder, sobald der Maßstab feststeht) */
      const tx = (n) => P[n] || tex(n) || teil(n);          /* 8.0.158: Bild aus dem Kachel-Set vor dem eigenen Bild-Platz, dann das gezeichnete */
      const karte = L.karte.map((z) => [...z.padEnd(laenge, " ")]);
      for (const [k, c] of lauf.weg[ebene]) { const [kx, ky] = k.split(",").map(Number); if (karte[ky]?.[kx] !== undefined) karte[ky][kx] = c; }   /* 8.0.156 */
      /* 8.0.118: eigene Kacheln - im Spiel gilt das Zeichen ihrer Art, gezeichnet wird ihr Bild (bildKarte) */
      const eigen = L.eigen || {};
      for (const v of Object.values(eigen)) if (v?.id && v.bilder) EIGEN_BILDER[v.id] = v.bilder;   /* 8.0.158 */
      const bildKarte = karte.map((zeile) => zeile.map((c) => (eigen[c] ? { id: eigen[c].id, wie: eigen[c].wie || " " } : null)));
      karte.forEach((zeile) => zeile.forEach((c, x) => { if (eigen[c]) zeile[x] = eigen[c].wie || " "; }));
      /* 6.9.17: Spielfeld so groß wie möglich - gezeichnet wird in Spiel-Einheiten, der Maßstab k vergrößert */
      const H = karte.length * T;
      const k = Math.max(1, Math.min((innerHeight * 0.72) / H, (innerWidth * 0.92) / 800));   /* mind. 800 Einheiten sichtbar */
      const B = Math.round(Math.min(1200 * k, innerWidth * 0.92) / k);
      const canvas = el("canvas", { class: "spielfeld" });
      inhalt.replaceChildren(canvas);
      const g = canvasScharf(canvas, Math.round(B * k), Math.round(H * k));
      g.scale(k, k);
      /* 8.0.169: nach einem Neustart des Grafikchips ist die Leinwand frisch - Maßstab wieder setzen (gezeichnet wird ohnehin jedes Bild neu) */
      const basis = g.getTransform();
      const hoch = stufe() === "hoch";
      const mass = Math.min(3, basis.a);                /* Bildpunkte je Spiel-Einheit */
      if (TEIL_MASS !== mass) { TEIL_MASS = mass; TEIL_FERTIG = {}; }
      if (!set) P = weltBilder(welt, mass, eigenePix);
      const bilder = vorzeichnen(L, B, H, hoch, welt, !set?.himmel, mass);
      const teilchen = [];
      const staub = (x, y, n, farbe) => { for (let i = 0; i < n; i++) teilchen.push({ x, y, vx: (Math.random() - 0.5) * 4, vy: -Math.random() * 3, leben: 16 + Math.random() * 10, farbe }); };
      const breite = karte[0].length * T;
      const schnecken = [], bienen = [], froesche = [], fahrer = [], igel = [], blumen = [], samen = [], federn = [];
      karte.forEach((zeile, y) => zeile.forEach((c, x) => {
        const bild = "sBgYiJ".includes(c) && c !== " " ? bildKarte[y][x]?.id : null;   /* Gegner tragen ihr Bild selbst */
        if (bild) bildKarte[y][x] = null;
        if (c === "s") { schnecken.push({ x: x * T + 4, y: y * T + T - 22, v: -1.2, platt: 0, bild }); zeile[x] = " "; }
        else if (c === "B") { bienen.push({ x: x * T + 6, y0: y * T + 6, y: y * T + 6, t: x * 7, platt: 0, bild }); zeile[x] = " "; }     /* 8.0.106 */
        else if (c === "g") { froesche.push({ x: x * T + 4, y: y * T + T - 24, vy: 0, warte: 30 + (x % 4) * 15, v: -1, platt: 0, bild }); zeile[x] = " "; }
        else if (c === "m") { fahrer.push({ x: x * T, y: y * T, x0: x * T, v: 1.5 }); zeile[x] = " "; }
        /* 8.0.152: Igel (Stacheln - nicht draufspringen), Spuckblume (schießt Samen), Sprungfeder (lässt sich schieben) */
        else if (c === "i") { igel.push({ x: x * T + 4, y: y * T + T - 24, v: -0.8, platt: 0, bild }); zeile[x] = " "; }
        else if (c === "Y") { blumen.push({ x: x * T + 4, y: y * T + 4, warte: 60 + (x % 5) * 12, platt: 0, blick: -1, bild }); zeile[x] = " "; }
        else if (c === "J") { federn.push({ x: x * T + 2, y: y * T + 8, x0: x * T + 2, y0: y * T + 8, vy: 0, stauch: 0, bild }); zeile[x] = " "; }
      }));
      /* 8.0.155: Sterne, Ziel und Gegenstände mitten im Schwimm-Wasser liegen im Wasser (mind. 2 Nachbarn sind Wasser) */
      const wasserGrund = new Set();
      for (let runde = 0; runde < 4; runde++) karte.forEach((zeile, y) => zeile.forEach((c, x) => {
        if (!IM_WASSER.includes(c) || wasserGrund.has(x + "," + y)) return;
        const nass = [[1, 0], [-1, 0], [0, 1], [0, -1]].filter(([dx, dy]) => karte[y + dy]?.[x + dx] === "A" || wasserGrund.has((x + dx) + "," + (y + dy))).length;
        if (nass >= 2) wasserGrund.add(x + "," + y);
      }));
      const nassFeld = (kx, ky) => karte[ky]?.[kx] === "A" || wasserGrund.has(kx + "," + ky);
      const leer = (kx, ky) => (wasserGrund.has(kx + "," + ky) ? "A" : " ");
      /* bleibende Änderung der Karte (gesammelt, zerschlagen, geöffnet) - übersteht den Wechsel der Ebene */
      const setze = (kx, ky, c) => { if (!karte[ky] || karte[ky][kx] === undefined) return; karte[ky][kx] = c; lauf.weg[ebene].set(kx + "," + ky, c); };
      const nimm = (kx, ky) => setze(kx, ky, leer(kx, ky));
      /* 8.0.106: "-" (Steg) trägt nur von oben (siehe Landen) - für Wände und Köpfe zählt er nicht */
      const FEST_Z = "#=IJxDEK?!%u";                                /* 8.0.155: Kiste, Wunderblöcke, leerer Block */
      const fest = (x, y) => FEST_Z.includes(karte[Math.floor(y / T)]?.[Math.floor(x / T)] ?? " ");
      const feld = (x, y) => karte[Math.floor(y / T)]?.[Math.floor(x / T)] ?? " ";
      /* 8.0.133: Leiter (H), Schwimm-Wasser (A), Wind (V) - gemessen in der Mitte der Figur */
      const mitteFeld = (oy) => feld(z.x + 15, z.y + oy);
      const mitteNass = (oy) => nassFeld(Math.floor((z.x + 15) / T), Math.floor((z.y + oy) / T));
      /* 8.0.152: Schräge unter den Füßen ("/" oder "\\") - zum Rutschen */
      const hangZeichen = (x, fy) => {
        for (const ky of [Math.floor(fy / T), Math.floor(fy / T) - 1]) { const c = karte[ky]?.[Math.floor(x / T)]; if (c === "/" || c === "\\") return c; }
        return "";
      };
      const leiterSpalte = (oy) => {                               /* großzügig: Mitte oder eine Seite der Figur reicht */
        for (const ox of [15, 6, 24]) if (feld(z.x + ox, z.y + oy) === "H") return Math.floor((z.x + ox) / T);
        return -1;
      };
      const anLeiter = () => leiterSpalte(12) >= 0 || leiterSpalte(z.h - 2) >= 0;
      const ueberLeiter = () => leiterSpalte(z.h + 2) >= 0;
      function packeLeiter(richtung) {                              /* an die Leiter: mittig hinstellen, Laufen aus */
        const kx = [12, z.h - 2, z.h + 2].map(leiterSpalte).find((k) => k >= 0);
        if (kx === undefined) return false;
        if (!z.amLeiter) { z.x = kx * T + T / 2 - 15; z.lauf = 0; }
        z.amLeiter = true;
        z.kletter = z.kletter === richtung ? 0 : richtung;
        return true;
      }
      /* 8.0.118: Schrägen - "/" steigt nach rechts, "\\" fällt nach rechts; Oberfläche (y) an der Stelle x oder null */
      const hang = (x, fy) => {
        const kx = Math.floor(x / T);
        for (const ky of [Math.floor(fy / T), Math.floor(fy / T) - 1]) {
          const c = karte[ky]?.[kx];
          if (c === "/" || c === "\\") { const lx = x - kx * T; return ky * T + (c === "/" ? T - lx : lx); }
        }
        return null;
      };
      const broeckel = new Map();                                   /* "x,y" → Bilder bis zum Fallen (dann negativ: bis zurück) */
      /* 8.0.104: Start aus der Karte (S, grüner Pixel der Farbkarte), sonst wie bisher links */
      let startPos = { x: T, y: T * 4 };
      karte.forEach((zeile, y) => zeile.forEach((c, x) => { if (c === "S") { startPos = { x: x * T + 5, y: y * T + T - KLEIN }; zeile[x] = " "; } }));
      const mit = opt.mit || {};                                     /* 8.0.156: von der vorigen Ebene übernommen */
      const z = { x: startPos.x, y: startPos.y, vx: 0, vy: 0, lauf: 0, amBoden: false, sterne: 0, start: { ...startPos, ebene: "haupt" }, kamera: 0, takt: 0, aus: false, extras: 0,
                  h: KLEIN, rutsch: 0, brett: 0, blitz: false, blitzPause: 0, ...mit };
      z.h = z.riese ? GROSS : KLEIN;
      if (opt.ankunft) {                                             /* aus einer anderen Ebene herein */
        const a = opt.ankunft, breiteHier = karte[0].length * T;
        z.x = Math.max(0, Math.min(breiteHier - 30, a.x)); z.vy = a.vy || 0; z.y = a.y ?? 0;
        if (a.oberflaeche) {                                         /* von unten herauf: oben auf den Boden dieser Spalte stellen */
          const kx = Math.floor((z.x + 15) / T);
          let ky = -1;
          for (let yy = karte.length - 2; yy >= 0; yy--) if (!FEST_Z.includes(karte[yy][kx]) && FEST_Z.includes(karte[yy + 1][kx]) && karte[yy][kx] !== "d") { ky = yy; break; }
          z.y = ky >= 0 ? (ky + 1) * T - z.h : 0; z.vy = ky >= 0 ? -6 : 0;
        }
        if (a.tod) z.unverwundbar = 30;
        if (a.portal) z.portalFeld = a.portal;                       /* 8.0.169: aus einem Portal - nicht gleich wieder zurück */
      }
      const kraft = () => (z.riese ? Math.SQRT2 : 1);                         /* 8.0.152: groß = doppelt so hoch und weit */
      /* alle Sterne des Levels (alle Ebenen, Münzen und Münz-Blöcke = 5) - aus den Original-Karten, eigene Kacheln nach ihrer Art */
      const eigenWie = (c) => (eigen[c] ? eigen[c].wie || " " : c);
      const alleSterne = [LL.karte, ...Object.values(LL.ebenen || {})].reduce((summe, k) => summe + k.join("").split("").reduce((n, c) => {
        const w = eigenWie(c); return n + (w === "*" ? 1 : w === "M" || w === "?" ? 5 : 0); }, 0), 0);
      const zeigePunkte = () => { punkte.textContent = `🧡×${lauf.leben}  ⏱ ${zeitText(z.takt / 30)}  ⭐ ${z.sterne} / ${alleSterne}` + (z.schutz ? "  ❤️" : "") + (z.schluessel ? `  🔑×${z.schluessel}` : "") + (z.doppel ? "  🪽" : "") + (z.kanone ? "  🔫" : "") + (z.magnet ? "  🧲" : "") + (z.riese ? "  🍄" : "") + (z.brett ? "  🛹" : "") + (z.blitz ? "  ⚡" : "") + (ebene !== "haupt" ? (ebene === "himmel" ? "  ☁️ Himmel" : "  🪨 Erde") : ""); };
      /* 8.0.155: Sterne zählen - je 100 gibt es ein Leben dazu */
      function sternePlus(n) {
        z.sterne += n; lauf.lebenSterne += n;
        while (lauf.lebenSterne >= STERNE_FUER_LEBEN) {
          lauf.lebenSterne -= STERNE_FUER_LEBEN; lauf.leben++; ton("sieg"); staub(z.x + 15, z.y, hoch ? 24 : 12, "#ff9b3d");
          hilfe.textContent = `🧡 100 Sterne – ein Leben dazu! Jetzt ${lauf.leben} Leben.`;
        }
        zeigePunkte();
      }
      /* 8.0.156: in eine andere Ebene wechseln - Zustand von Franzi geht mit */
      const uebernahme = () => ({ sterne: z.sterne, extras: z.extras, takt: z.takt, schluessel: z.schluessel, schutz: z.schutz, kanone: z.kanone,
        doppel: z.doppel, riese: z.riese, blitz: z.blitz, start: z.start, blick: z.blick, magnet: z.magnet });
      function wechsel(ziel, ankunft) {
        if (z.aus) return;
        z.aus = true; steuer.stopp(); ton("bewegen", { faktor: ziel === "himmel" ? 1.5 : 0.6 });
        starte(nr, { ebene: ziel, ankunft, mit: { ...uebernahme(), brett: 0 } });
      }
      zeigePunkte();
      z.schluessel = 0; z.schutz = false; z.unverwundbar = 0;
      /* 8.0.128: neue Gegenstände - Portalkanone (G, ↓ schießt), feste Portale o/O, Seifenblase Q, Magnet U, Riesenpilz P,
         Schalter L öffnet alle Tore E, Ausgang X führt in ein anderes Level */
      z.kanone = false; z.portale = [null, null]; z.naechstes = 0; z.blase = 0; z.magnet = 0; z.riese = false; z.wachsen = false;
      /* 8.0.169: feste Portale über alle Ebenen - wer in ein blaues (o) läuft, kommt aus einem orangen (O) heraus und umgekehrt.
         Zuerst gilt das Gegenstück auf derselben Ebene, sonst das erste auf einer anderen (Hauptebene, Himmel, Erde). */
      const portalOrte = { o: [], O: [] };
      for (const [art, k] of [["haupt", LL.karte], ["himmel", LL.ebenen?.himmel], ["erde", LL.ebenen?.erde]]) {
        if (!Array.isArray(k)) continue;
        (art === ebene ? karte : k.map((zl) => [...String(zl)].map(eigenWie))).forEach((zl, y) => zl.forEach((c, x) => {
          if (c === "o" || c === "O") portalOrte[c].push({ x, y, ebene: art });
        }));
      }
      const portalZiel = (c) => { const andere = portalOrte[c === "o" ? "O" : "o"]; return andere.find((p) => p.ebene === ebene) || andere[0] || null; };
      const schuesse = [], blitze = [], funde = [];                  /* 8.0.155: funde = Gegenstände aus Wunderblöcken (fallen, rollen) */
      /* 8.0.160: Franzi trägt immer nur EIN Werkzeug - das zuletzt aufgesammelte. Portalkanone, Batterie, Flügel und Magnet
         schließen sich aus (sonst liegen Portal und Blitz beide auf ↓). Pilz, Herz, Skateboard, Schlüssel und Blase bleiben. */
      function werkzeug(art) {
        z.kanone = false; z.blitz = false; z.doppel = false; z.zweiter = false; z.magnet = 0;
        if (art === "kanone") z.kanone = true;
        else if (art === "blitz") z.blitz = true;
        else if (art === "doppel") z.doppel = true;
        else if (art === "magnet") z.magnet = 300;
      }
      function fundNehmen(c) {
        if (c === "P") { z.wachsen = true; staub(z.x + 15, z.y + 10, hoch ? 18 : 9, "#ff6b6b"); }
        else if (c === "C") { werkzeug("blitz"); ton("sieg"); staub(z.x + 15, z.y + 10, hoch ? 18 : 9, "#ffe14d"); zeigePunkte();
          hilfe.textContent = "⚡ Geladen! Blitze: Joypad X oder Y · Fernbedienung ↓ · Tastatur M – bis Franzi ein Leben verliert."; }
      }
      function blitzen() {                                          /* 8.0.155 */
        if (!z.blitz || z.aus || z.blitzPause || blitze.length >= 3) return false;
        const r = z.blick || 1;
        blitze.push({ x: z.x + 15 + r * 16, y: z.y + Math.min(18, z.h * 0.45), v: r * BLITZ_TEMPO, leben: 45 });
        z.blitzPause = 9; ton("bewegen", { faktor: 2.2, laut: 0.06 });
        return true;
      }
      const ziele = L.ziele || {};
      /* 8.0.106: das Herz schützt einmal vor Stacheln, Wasser und Gegnern (kurz blinken statt zurück) */
      function getroffen() {
        if (z.unverwundbar || z.rutsch) return;
        if (z.brett) { z.brett = 0; z.unverwundbar = 45; z.vy = -7; ton("fehler"); staub(z.x + 15, z.y + z.h, hoch ? 14 : 7, "#c98a4b"); zeigePunkte(); return; }   /* 8.0.155: das Brett fängt den Treffer ab */
        if (z.schutz) { z.schutz = false; z.unverwundbar = 45; z.vy = -8; ton("fehler"); zeigePunkte(); return; }
        if (z.riese) { schrumpfen(); return; }                       /* 8.0.152: wie im Jump'n'Run - erst wieder klein */
        zurueck();
      }
      function schrumpfen() {
        z.riese = false; z.y += GROSS - KLEIN; z.h = KLEIN; z.unverwundbar = 60; ton("fehler"); zeigePunkte();
        staub(z.x + 15, z.y + 10, hoch ? 12 : 6, "#ff6b6b");
      }
      function wachsen() {                                           /* nur, wenn über dem Kopf ein Feld frei ist */
        if (z.riese) { z.wachsen = false; return; }
        const frei = [z.x + 4, z.x + 26].every((x) => !fest(x, z.y - (GROSS - KLEIN) + 2) && !fest(x, z.y - 4));
        if (!frei) return;
        z.wachsen = false; z.riese = true; z.y -= GROSS - KLEIN; z.h = GROSS; z.stauch = 6; ton("sieg"); zeigePunkte();
        staub(z.x + 15, z.y + GROSS / 2, hoch ? 18 : 9, "#ff6b6b");
      }
      /* 8.0.152: Sprungfeder schieben - Franzi läuft seitlich dagegen (nicht von oben): die Feder rutscht mit, an einer Wand
         oder einer anderen Feder bleibt beides stehen. Gibt die neue x-Stelle von Franzi zurück. */
      function federSchieben(nx) {
        if (!z.vx) return nx;
        const r = z.vx > 0 ? 1 : -1;
        for (const f of federn) {
          const seitlich = z.y + z.h > f.y + 8 && z.y < f.y + 32;
          if (!seitlich || !(nx + 26 > f.x && nx + 4 < f.x + 36) || (r > 0 ? z.x + 26 > f.x + 6 : z.x + 4 < f.x + 30)) continue;
          const langsam = z.x + z.vx * 0.6;                               /* schieben geht etwas langsamer */
          const fx = r > 0 ? langsam + 26 : langsam + 4 - 36;
          const vorne = r > 0 ? fx + 36 : fx;
          const frei = !fest(vorne, f.y + 4) && !fest(vorne, f.y + 28) && fx >= 0 && fx + 36 <= breite
            && !federn.some((o) => o !== f && fx + 36 > o.x && fx < o.x + 36 && Math.abs(o.y - f.y) < 30);
          if (frei) { f.x = fx; if (z.takt % 8 === 0) staub(f.x + 18, f.y + 32, 1, "rgba(120,100,80,.6)"); return langsam; }
          return r > 0 ? f.x - 26 : f.x + 36 - 4;                           /* klemmt: davor stehen bleiben */
        }
        return nx;
      }
      const pad = { haelt: false, an: false, zeit: 0 };               /* 8.0.151: Controller hält ← → (siehe taste) */
      /* 8.0.152: zurück zum Fähnchen = Franzi ist „gestorben“: Flügel und Pilz sind weg, die Sprungfedern stehen wieder am Anfang */
      function zurueck() {
        if (z.aus) return;
        lauf.leben--;                                              /* 8.0.155: ein Leben weniger; alle weg = Level ganz von vorn */
        if (lauf.leben <= 0) {
          z.aus = true; z.gameOver = 60; ton("verloren"); zeigePunkte();
          hilfe.textContent = "💔 Keine Leben mehr – das Level fängt von vorn an.";
          setTimeout(() => { if (spiel === meinSpiel) { steuer.stopp(); starte(nr); } }, 2200);
          return;
        }
        z.doppel = false; z.zweiter = false; z.riese = false; z.wachsen = false; z.h = KLEIN; z.rutsch = 0; z.brett = 0; z.blitz = false;
        if (z.start.ebene && z.start.ebene !== ebene) {             /* 8.0.156: Fähnchen liegt in einer anderen Ebene */
          z.aus = true; steuer.stopp(); ton("fehler");
          starte(nr, { ebene: z.start.ebene, ankunft: { x: z.start.x, y: z.start.y, tod: true }, mit: uebernahme() });
          return;
        }
        z.x = z.start.x; z.y = z.start.y; z.vx = 0; z.vy = 0; z.lauf = 0; z.unverwundbar = 20; z.amLeiter = false; z.kletter = 0;
        for (const f of federn) { f.x = f.x0; f.y = f.y0; f.vy = 0; }
        ton("fehler"); zeigePunkte();
      }
      /* 8.0.155: von unten gegen einen Block springen - Kiste zerbricht, Wunderblock gibt seinen Inhalt nach oben frei */
      const stoss = new Map();                                     /* "x,y" → Bilder, solange der Block hüpft */
      function kopfStoss(ny) {
        const ky = Math.floor(ny / T);
        const spalten = [Math.floor((z.x + 15) / T), Math.floor((z.x + 4) / T), Math.floor((z.x + 26) / T)];
        const kx = spalten.find((x) => "K?!%".includes(karte[ky]?.[x] ?? "#"));
        if (kx === undefined) return;
        const c = karte[ky][kx];
        if (c === "K") { kisteWeg(kx, ky); return; }
        setze(kx, ky, "u"); stoss.set(kx + "," + ky, 8); ton("punkt", { faktor: 0.8 });
        const inhalt_ = BLOCK_INHALT[c];
        if (" A".includes(karte[ky - 1]?.[kx] ?? "#")) {
          if (inhalt_ === "M") { sternePlus(5); staub(kx * T + T / 2, ky * T - 10, hoch ? 16 : 8, "#ffe88a"); ton("punkt", { faktor: 1.6 });   /* Münze springt heraus und zählt gleich */
            teilchen.push({ x: kx * T + T / 2, y: ky * T - 6, vx: 0, vy: -5, leben: 18, farbe: "#ffd34d" }); }
          else funde.push({ x: kx * T + 4, y: (ky - 1) * T + 6, vx: (z.blick || 1) * 1.8, vy: -5, c: inhalt_, warte: 10 });   /* springt heraus, rollt herunter */
        } else if (inhalt_ === "M") sternePlus(5);
      }
      function kisteWeg(kx, ky) {
        setze(kx, ky, " "); ton("bewegen", { faktor: 0.5 });
        for (let i = 0; i < (hoch ? 10 : 5); i++) teilchen.push({ x: kx * T + 8 + Math.random() * 24, y: ky * T + 8 + Math.random() * 24,
          vx: (Math.random() - 0.5) * 6, vy: -3 - Math.random() * 3, leben: 22, farbe: i % 2 ? "#a86f3a" : "#e0a868" });
      }
      function logik() {
        if (z.gameOver) { teilchen.length = 0; return; }             /* 8.0.155: Spiel steht, gleich geht es von vorn los */
        z.takt++;
        if (z.takt % 30 === 0 && !z.aus) zeigePunkte();               /* 8.0.151: die Zeit läuft mit */
        const aufEis = z.amBoden && (feld(z.x + 6, z.y + z.h + 2) === "I" || feld(z.x + 24, z.y + z.h + 2) === "I");   /* 8.0.106: Eis rutscht */
        if (pad.haelt && performance.now() - pad.zeit > 650) { pad.haelt = false; z.lauf = 0; }   /* 8.0.151: Loslassen verpasst → stehen */
        if (z.wachsen) wachsen();
        const tempo = LAUF * kraft();
        if (z.rutsch) {                                                 /* 8.0.152: den Hang hinunterrutschen */
          const hz = z.amBoden ? hangZeichen(z.x + 15, z.y + z.h + 2) : "";
          if (hz) { z.rutsch = hz === "/" ? -1 : 1; z.vx = Math.max(-RUTSCH_MAX, Math.min(RUTSCH_MAX, z.vx + z.rutsch * 0.7)); }
          else if (z.amBoden) z.vx *= 0.97;                             /* unten auf dem Boden ausrollen (≈ 6 Felder) */
          if (z.amBoden && !hz && Math.abs(z.vx) < 0.8) { z.rutsch = 0; z.vx = 0; z.unverwundbar = Math.max(z.unverwundbar, 12); }
          if (z.takt % 3 === 0 && z.amBoden) staub(z.x + 15 - z.rutsch * 12, z.y + z.h, hoch ? 3 : 1, "rgba(255,255,255,.8)");
        } else if (z.brett) {                                           /* 8.0.155: Skateboard fährt von allein */
          z.vx = z.brett * BRETT_TEMPO; z.blick = z.brett;
          if (z.takt % 4 === 0 && z.amBoden) staub(z.x + 15 - z.brett * 14, z.y + z.h, 1, "rgba(255,255,255,.7)");
        } else {
          z.vx = aufEis ? z.vx * 0.94 + z.lauf * tempo * 0.06
            : pad.an ? z.vx + (z.lauf * tempo - z.vx) * (z.lauf ? 0.3 : 0.4) : z.lauf * tempo;   /* Controller: kurz anlaufen/abbremsen wie bei Mario */
          if (pad.an && !z.lauf && Math.abs(z.vx) < 0.15) z.vx = 0;
        }
        if (z.traeger) z.x += z.traeger.v;                           /* fahrende Plattform nimmt mit */
        const leiter = anLeiter(), wasser = mitteNass(z.h - 16), wind = mitteFeld(z.h - 16) === "V" || mitteFeld(z.h - 2) === "V";
        if (z.amLeiter && !leiter && !ueberLeiter()) { z.amLeiter = false; z.kletter = 0; }
        z.imWasser = wasser;
        if (z.brett && (wasser || z.amLeiter)) { z.brett = 0; zeigePunkte(); }
        if (z.amLeiter) { z.vy = z.kletter * 3.5; z.zweiter = false; }                 /* 8.0.133: klettern */
        else if (wasser) { z.vy = Math.min(2.5, z.vy + 0.25); z.vx *= 0.65; z.zweiter = false; }   /* 8.0.133: schwimmen */
        else z.vy = z.blase ? Math.max(-3, z.vy - 0.4) : Math.min(14 * kraft(), z.vy + SCHWERE);   /* 8.0.128: Seifenblase trägt nach oben */
        if (wind && !z.amLeiter) z.vy = Math.max(-6.5, z.vy - 1.5);                    /* 8.0.133: Wind trägt nach oben */
        if (wasser && z.takt % 20 === 0) staub(z.x + 15, z.y + 4, 2, "#d8f4ff");
        if (z.blase && --z.blase === 0) { staub(z.x + 15, z.y + 10, 12, "#d8f4ff"); ton("bewegen", { faktor: 1.8 }); }
        /* waagrecht */
        let nx = z.x + z.vx;
        nx = federSchieben(nx);                                         /* 8.0.152: gegen die Sprungfeder laufen schiebt sie */
        /* an einer Wand bleibt sie stehen, will aber weiter - ein Sprung reicht, dann läuft sie weiter (Fernbedienung) */
        const vorn = nx + (z.vx > 0 ? 28 : 2), kopfFrei = !fest(vorn, z.y + 4), fussFrei = !fest(vorn, z.y + z.h - 2);
        const mitteFrei = z.h <= T || !fest(vorn, z.y + z.h / 2);     /* groß: passt nicht mehr durch 1 Feld hohe Gänge */
        if (kopfFrei && fussFrei && mitteFrei) z.x = nx;
        else if (kopfFrei && mitteFrei && z.amBoden && hang(z.x + 15, z.y + z.h + 1) !== null) {   /* 8.0.118: am Ende einer Schräge eine kleine Stufe hinauf */
          const oberkante = Math.floor((z.y + z.h - 2) / T) * T;
          if (z.y + z.h - oberkante <= 20 && !fest(vorn, oberkante - z.h + 4)) { z.y = oberkante - z.h; z.x = nx; }
        } else if (z.rutsch && z.amBoden) { z.rutsch = 0; z.vx = 0; }  /* an der Wand ist das Rutschen vorbei */
        else if (z.brett) {                                             /* 8.0.155: an der Wand bleibt das Brett stehen, Franzi steigt ab */
          const kx = Math.floor((z.x + 15) / T), ky = Math.floor((z.y + z.h - 4) / T);
          if (karte[ky]?.[kx] === " ") { setze(kx, ky, "R"); z.brettSperre = kx + "," + ky; }
          z.brett = 0; z.vx = 0; z.lauf = 0; ton("bewegen", { faktor: 0.8 }); zeigePunkte();
        }
        z.x = Math.max(0, Math.min(breite - 30, z.x));
        /* senkrecht */
        if (z.vy >= 0) z.federFlug = false;                           /* A loslassen bremst den Federsprung nicht */
        const ny = z.y + z.vy;
        const warAmBodenVorher = z.amBoden;
        z.amBoden = false;
        z.traeger = null;
        const fh = z.h;                                               /* Füße = z.y + fh (klein 36, groß 76) */
        const oben = Math.floor((ny + fh) / T) * T;                  /* Oberkante der Kachel unter den Füßen */
        const steg = (x) => (feld(x, ny + fh) === "-" || (feld(x, ny + fh) === "H" && feld(x, ny + fh - T) !== "H" && !z.amLeiter))   /* 8.0.133: oben auf der Leiter steht man */
          && z.y + fh <= oben + 1;
        const traeger = z.vy >= 0 && fahrer.find((p) => z.x + 26 > p.x && z.x + 4 < p.x + T && z.y + fh <= p.y + 2 && ny + fh >= p.y);
        const feder = z.vy > 0 && federn.find((f) => z.x + 26 > f.x + 2 && z.x + 4 < f.x + 34 && z.y + fh <= f.y + 9 && ny + fh >= f.y);
        const warAmBoden = warAmBodenVorher;
        const hangY = z.vy >= 0 ? hang(z.x + 15, ny + fh) : null;
        if (feder) {                                                  /* 8.0.152: Sprungfeder als eigenes Teil */
          z.y = feder.y - fh; z.vy = -Math.min(22, FEDER_SPRUNG * kraft()); feder.stauch = 8; z.stauch = 8; z.zweiter = false; z.rutsch = 0; z.federFlug = true;
          ton("punkt", { faktor: 1.5 });
        }
        else if (traeger) { z.y = traeger.y - fh; z.vy = 0; z.amBoden = true; z.traeger = traeger; z.zweiter = false; }
        else if (hangY !== null && ny + fh >= hangY - (warAmBoden ? 10 : 0) && z.y + fh <= hangY + 14) {   /* 8.0.118: auf der Schräge */
          z.y = hangY - fh; z.vy = 0; z.amBoden = true; z.zweiter = false;
        }
        else if (z.vy > 0 && (fest(z.x + 4, ny + fh) || fest(z.x + 26, ny + fh) || steg(z.x + 4) || steg(z.x + 26))) {
          if (z.vy > 6) { z.stauch = 6; staub(z.x + 15, oben, hoch ? 10 : 5, "rgba(255,255,255,.8)"); }
          z.y = oben - fh; z.vy = 0; z.amBoden = true; z.zweiter = false;
          for (const fx of [z.x + 4, z.x + 26]) {                    /* 8.0.106: Bröckelblock */
            const kx = Math.floor(fx / T), ky = Math.floor((oben + 2) / T), c = karte[ky]?.[kx];
            if (c === "x" && !broeckel.has(kx + "," + ky)) broeckel.set(kx + "," + ky, 18);
          }
        }
        else if (z.vy < 0 && (fest(z.x + 4, ny) || fest(z.x + 26, ny))) { kopfStoss(ny); z.vy = 0; }
        else z.y = ny;
        z.kante = z.amBoden ? 3 : Math.max(0, (z.kante || 0) - 1);      /* 8.0.152: kurz nach der Kante zählt der Sprung noch (2 Bilder) */
        if (z.imWasser && z.y + z.h + 4 > H) { z.y = H - z.h - 4; z.vy = Math.min(0, z.vy); }   /* 8.0.134: Schwimm-Wasser bis zum Rand hat einen Grund */
        /* 8.0.156: oben hinaus (Leiter, Feder, Wind) in den Himmel bzw. aus der Erde zurück; aus dem Himmel unten hinaus = zurück */
        if (z.y + z.h < 0 && z.vy < 0) {
          if (ebene === "haupt" && LL.ebenen?.himmel) { wechsel("himmel", { x: z.x, y: H - z.h - 2, vy: Math.min(z.vy, -13) }); return; }
          if (ebene === "erde") { wechsel("haupt", { x: z.x, oberflaeche: true }); return; }
        }
        if (z.y > H + 10 && ebene === "himmel") { wechsel("haupt", { x: z.x, y: -z.h, vy: Math.min(z.vy, 8) }); return; }
        if (z.y > H + 40) { zurueck(); return; }
        /* 8.0.106: Bröckelblöcke fallen und kommen nach 4 s zurück */
        for (const [k, n] of broeckel) {
          const [kx, ky] = k.split(",").map(Number);
          if (n === 1) { karte[ky][kx] = " "; staub(kx * T + T / 2, ky * T + T / 2, hoch ? 12 : 6, "#8a7a6a"); broeckel.set(k, -120); }
          else if (n === -1) { karte[ky][kx] = "x"; broeckel.delete(k); }
          else broeckel.set(k, n > 0 ? n - 1 : n + 1);
        }
        /* fahrende Plattformen: 3 Felder hin und her, drehen an Wänden um */
        for (const p of fahrer) {
          p.x += p.v;
          if (Math.abs(p.x - p.x0) > T * 3 || fest(p.v > 0 ? p.x + T + 1 : p.x - 1, p.y + T / 2)) p.v *= -1;
        }
        if (z.unverwundbar) z.unverwundbar--;
        /* 8.0.23: Stacheln und Wasser - zurück zum letzten Fähnchen */
        for (const [ox, oy] of [[6, z.h - 2], [24, z.h - 2], [15, z.h - 16]]) {
          const c = karte[Math.floor((z.y + oy) / T)]?.[Math.floor((z.x + ox) / T)];
          if ((c === "^" || c === "~") && !z.unverwundbar && !(z.rutsch && c === "^")) { staub(z.x + 15, z.y + z.h - 6, 8, c === "~" ? "#7fd0ff" : "#ffffff"); getroffen(); return; }
        }
        /* Sterne, Fähnchen, Ziel: jede Berührung zählt (alle Felder, die Franzi gerade berührt) */
        let ziel = false, ausgang = "", erdloch = false;
        const beruehrt = new Set();
        const fuehler = [[3, 3], [27, 3], [3, z.h - 3], [27, z.h - 3], [15, z.h / 2]].concat(z.h > T ? [[3, z.h / 2], [27, z.h / 2]] : []);
        for (const [ox, oy] of fuehler) {
          const kx = Math.floor((z.x + ox) / T), ky = Math.floor((z.y + oy) / T), c = karte[ky]?.[kx];
          if (c && EXTRAS.includes(c)) z.extras++;                     /* 8.0.151: für den Highscore */
          if (c === "*") { nimm(kx, ky); ton("punkt", { faktor: 1 + ((z.sterne + 1) % 25) * 0.04 }); sternePlus(1); staub(kx * T + T / 2, ky * T + T / 2, hoch ? 14 : 7, "#ffd34d"); }
          if (c === "f") { z.start = { x: kx * T, y: ky * T, ebene }; setze(kx, ky, "F"); ton("ok"); }
          if (c === "Z") ziel = true;
          if (c === "M") { nimm(kx, ky); ton("punkt", { faktor: 1.6 }); sternePlus(5); staub(kx * T + T / 2, ky * T + T / 2, hoch ? 20 : 10, "#ffe88a"); }
          if (c === "h") { nimm(kx, ky); z.schutz = true; ton("ok"); staub(kx * T + T / 2, ky * T + T / 2, 10, "#ff69b4"); zeigePunkte(); }
          if (c === "k") { nimm(kx, ky); z.schluessel++; ton("ok"); zeigePunkte(); }
          if (c === "G") { nimm(kx, ky); werkzeug("kanone"); ton("sieg"); zeigePunkte(); hilfe.textContent = "🔫 Portalkanone: ↓ schießt ein Portal (blau, dann orange) – lauf hinein!"; }
          if (c === "Q") { nimm(kx, ky); z.blase = 75; z.vy = -2; ton("ok"); }
          if (c === "U") { nimm(kx, ky); werkzeug("magnet"); ton("ok"); zeigePunkte(); }
          if (c === "P") { nimm(kx, ky); z.wachsen = true; staub(kx * T + T / 2, ky * T + T / 2, hoch ? 18 : 9, "#ff6b6b"); }   /* 8.0.152: groß bis zum nächsten Treffer */
          if (c === "L") {                                          /* Schalter: alle Tore auf */
            setze(kx, ky, "l"); ton("sieg");
            karte.forEach((zl, yy) => zl.forEach((cc, xx) => { if (cc === "E") { setze(xx, yy, " "); staub(xx * T + T / 2, yy * T + T / 2, hoch ? 6 : 3, "#9aa3b5"); } }));
            for (const [art, k] of [["haupt", LL.karte], ...Object.entries(LL.ebenen || {})]) {   /* 8.0.161: auch die Tore der anderen Ebenen */
              if (art === ebene || !Array.isArray(k)) continue;
              k.forEach((zl, yy) => [...String(zl)].forEach((cc, xx) => { if (cc === "E" && !lauf.weg[art].has(xx + "," + yy)) lauf.weg[art].set(xx + "," + yy, " "); }));
            }
          }
          if (c === "X" && !z.aus) { ausgang = ziele[kx + "," + ky] || "-"; }
          if (c === "C") { nimm(kx, ky); werkzeug("blitz"); ton("sieg"); staub(kx * T + T / 2, ky * T + T / 2, hoch ? 18 : 9, "#ffe14d"); zeigePunkte();   /* 8.0.155 */
            hilfe.textContent = "⚡ Geladen! Blitze: Joypad X oder Y · Fernbedienung ↓ · Tastatur M – bis Franzi ein Leben verliert."; }
          if (c === "R" && !z.brett && z.brettSperre !== kx + "," + ky && !z.amLeiter && !z.imWasser) {   /* 8.0.155: Skateboard */
            nimm(kx, ky); z.brett = z.vx > 0.5 ? 1 : z.vx < -0.5 ? -1 : z.blick || 1; z.lauf = 0; z.rutsch = 0; ton("ok"); zeigePunkte();
            hilfe.textContent = "🛹 Skateboard! Es fährt von allein – nur springen (A / OK). Ein Treffer kostet nur das Brett.";
          }
          if (c === "d" && ebene === "haupt" && LL.ebenen?.erde && !z.aus) erdloch = true;           /* 8.0.156: hinunter in die Erde */
          beruehrt.add(kx + "," + ky);
          if (c === "W") { nimm(kx, ky); werkzeug("doppel"); ton("sieg"); staub(kx * T + T / 2, ky * T + T / 2, hoch ? 18 : 9, "#9cc4ff"); zeigePunkte(); }   /* 8.0.114 */
        }
        if (z.brettSperre && !beruehrt.has(z.brettSperre)) z.brettSperre = null;     /* erst wieder aufsteigen, wenn man einmal weg war */
        if (erdloch) { wechsel("erde", { x: z.x, y: -z.h, vy: Math.max(2, z.vy) }); return; }
        /* 8.0.106: Tür geht auf, wenn Franzi mit Schlüssel davorsteht */
        if (z.schluessel) for (const [ox, oy] of [[-4, z.h / 2], [34, z.h / 2], [15, -4], [15, z.h + 4]]) {
          const kx = Math.floor((z.x + ox) / T), ky = Math.floor((z.y + oy) / T);
          if (karte[ky]?.[kx] === "D") {                            /* die ganze Tür (übereinander liegende Felder) geht auf */
            for (let yy = ky; karte[yy]?.[kx] === "D"; yy--) setze(kx, yy, " ");
            for (let yy = ky + 1; karte[yy]?.[kx] === "D"; yy++) setze(kx, yy, " ");
            z.schluessel--; zeigePunkte(); ton("sieg"); staub(kx * T + T / 2, ky * T + T / 2, 12, "#c98ac9"); break; }
        }
        if ((ziel || ausgang) && !z.aus) {
          z.aus = true; ton("sieg");
          geschafftMerken(L0.schluessel, z.sterne >= alleSterne && alleSterne > 0);   /* 8.1: Freischalten und Sticker */
          const weiter = levelNr(ausgang && ausgang !== "-" ? ausgang : L.weiter);    /* 8.0.128: verknüpftes Level */
          if (weiter >= 0) { staub(z.x + 15, z.y + 18, hoch ? 24 : 12, "#c9a0ff"); setTimeout(() => starte(weiter, { leben: lauf.leben, lebenSterne: lauf.lebenSterne }), 700); return; }
          konfetti(box);
          if (probe) { setTimeout(() => bauOeffnen(`🏁 Geschafft – ${z.sterne} von ${alleSterne} Sternen! Weiterbauen oder 💾 speichern.`), 900); return; }
          if (!L0.schluessel || !api.sende) { setTimeout(() => menueZeigen(`🏁 Geschafft – ${z.sterne} von ${alleSterne} Sternen! Noch eine Welt?`), 900); return; }
          const ergebnis = { sek: z.takt / 30, sterne: z.sterne, extras: z.extras, laenge };      /* 8.0.151: Highscore */
          const meins = spiel;
          setTimeout(() => {
            if (spiel !== meins) return;                                 /* inzwischen mit STOP zurück ins Menü */
            if (spiel?.stopp) spiel.stopp();
            spiel = null;
            ende = highscoreAblauf(inhalt, api, { level: L0.schluessel, titel: L0.name, liste: highscores[L0.schluessel] || [], ergebnis,
              fertig: () => { ende = null; highscoresLaden(); menueZeigen("Noch eine Welt?"); } });
          }, 1100);
          return;
        }
        /* 8.0.128: Magnet zieht Sterne und Münzen in der Nähe an (3 Felder) */
        if (z.magnet) {
          z.magnet--; if (!z.magnet) zeigePunkte();
          if (z.takt % 3 === 0) {
            const cx = Math.floor((z.x + 15) / T), cy = Math.floor((z.y + z.h / 2) / T);
            for (let yy = cy - 3; yy <= cy + 3; yy++) for (let xx = cx - 3; xx <= cx + 3; xx++) {
              const c = karte[yy]?.[xx];
              if (c === "*" || c === "M") { nimm(xx, yy); sternePlus(c === "M" ? 5 : 1); ton("punkt", { faktor: 1.3 });
                teilchen.push({ x: xx * T + T / 2, y: yy * T + T / 2, vx: (z.x + 15 - xx * T - T / 2) / 8, vy: (z.y + z.h / 2 - yy * T - T / 2) / 8 - 1, leben: 8, farbe: "#ffd34d" }); }
            }
          }
        }
        /* 8.0.128: Portale - wer in eines läuft, kommt aus dem anderen (kurze Pause gegen Hin und Her) */
        for (const sch of schuesse) {
          sch.x += sch.v * 14; sch.leben--;
          if (fest(sch.x, sch.y) || sch.leben <= 0) {
            if (fest(sch.x, sch.y)) {                                  /* Portal ins freie Feld vor der Wand */
              const kx = Math.floor(sch.x / T) - sch.v, ky = Math.floor(sch.y / T);
              if (!fest(kx * T + 1, ky * T + 1)) { z.portale[sch.nr] = { x: kx, y: ky }; staub(kx * T + T / 2, ky * T + T / 2, hoch ? 12 : 6, sch.nr ? "#ff9b3d" : "#3da5ff"); ton("ok"); }
            }
            sch.leben = -1;
          }
        }
        for (let i = schuesse.length - 1; i >= 0; i--) if (schuesse[i].leben < 0) schuesse.splice(i, 1);
        {                                                           /* nur beim Hineinlaufen (Feldwechsel), nicht beim Herauskommen */
          const cx = Math.floor((z.x + 15) / T), cy = Math.floor((z.y + z.h - 16) / T), feldJetzt = cx + "," + cy;
          if (feldJetzt !== z.portalFeld) {
            z.portalFeld = feldJetzt;
            const [a, b] = z.portale;
            let ziel_ = a && b ? (a.x === cx && a.y === cy ? b : b.x === cx && b.y === cy ? a : null) : null;
            const hier = karte[cy]?.[cx];
            if (!ziel_ && (hier === "o" || hier === "O")) ziel_ = portalZiel(hier);
            if (ziel_ && ziel_.ebene && ziel_.ebene !== ebene) {           /* 8.0.169: Portal auf einer anderen Ebene */
              wechsel(ziel_.ebene, { x: ziel_.x * T + 5, y: ziel_.y * T + T - z.h - 2, vy: 0, portal: ziel_.x + "," + ziel_.y });
              return;
            }
            if (ziel_) { z.x = ziel_.x * T + 5; z.y = ziel_.y * T + T - z.h - 2; z.portalFeld = ziel_.x + "," + ziel_.y; ton("bewegen", { faktor: 0.7 });
              staub(z.x + 15, z.y + 18, hoch ? 16 : 8, "#c9a0ff"); }
          }
        }
        /* Gegner: von oben draufspringen besiegt sie (außer den Igel), beim Rutschen fliegt alles weg (8.0.152) */
        const trifft = (g, b, h) => Math.abs(g.x + b / 2 - (z.x + 15)) < b / 2 + 12 && Math.abs(g.y + h / 2 - (z.y + z.h / 2)) < h / 2 + z.h / 2 - 4;
        const stampf = (g) => z.vy > 0 && z.y + z.h < g.y + 14;
        const weg = (g, b) => { g.platt = 99999; staub(g.x + b / 2, g.y + 10, hoch ? 14 : 7, "#ffffff"); ton("punkt", { faktor: 1.3 }); };
        for (const f of funde) {                                     /* 8.0.155: Gegenstand aus dem Wunderblock */
          if (f.warte) { f.warte--; f.vy = Math.min(f.vy + 0.5, 0); f.y += f.vy; continue; }
          f.vy = Math.min(10, f.vy + SCHWERE * 0.8);
          const nx = f.x + f.vx;
          if (fest(f.vx > 0 ? nx + 32 : nx, f.y + 16) || nx < 0 || nx > breite - 32) f.vx *= -1; else f.x = nx;
          const ny = f.y + f.vy;
          if (f.vy > 0 && (fest(f.x + 4, ny + 32) || fest(f.x + 28, ny + 32))) { f.y = Math.floor((ny + 32) / T) * T - 32; f.vy = 0; } else f.y = ny;
          if (f.y > H + T) f.weg = true;
          if (!f.weg && Math.abs(f.x + 16 - (z.x + 15)) < 26 && f.y + 30 > z.y && f.y < z.y + z.h) { f.weg = true; fundNehmen(f.c); }
        }
        for (let i = funde.length - 1; i >= 0; i--) if (funde[i].weg) funde.splice(i, 1);
        /* 8.0.155: Blitze fliegen geradeaus, besiegen jeden Gegner (auch den Igel) und zerschlagen Kisten und Bröckelblöcke */
        if (z.blitzPause) z.blitzPause--;
        for (const bl of blitze) {
          bl.x += bl.v; bl.leben--;
          const kx = Math.floor(bl.x / T), ky = Math.floor(bl.y / T), c = karte[ky]?.[kx];
          if (c === "K") { kisteWeg(kx, ky); bl.leben = -1; continue; }
          if (c === "x") { karte[ky][kx] = " "; broeckel.set(kx + "," + ky, -120); staub(kx * T + T / 2, ky * T + T / 2, hoch ? 10 : 5, "#8a7a6a"); bl.leben = -1; continue; }
          if (fest(bl.x, bl.y) || bl.leben <= 0 || bl.x < 0 || bl.x > breite) { if (bl.leben > 0) staub(bl.x, bl.y, 4, "#ffe14d"); bl.leben = -1; continue; }
          for (const [liste, b, h] of [[schnecken, 32, 22], [igel, 32, 24], [blumen, 32, 36], [bienen, 28, 24], [froesche, 28, 24]]) {
            const gg = liste.find((e) => !e.platt && bl.x > e.x - 6 && bl.x < e.x + b + 6 && bl.y > e.y - 8 && bl.y < e.y + h + 8);
            if (gg) { weg(gg, b); gg.platt = 99999; bl.leben = -1; break; }
          }
          if (bl.leben > 0) for (const sa of samen) if (Math.abs(sa.x - bl.x) < 14 && Math.abs(sa.y - bl.y) < 14) { sa.leben = -1; bl.leben = -1; }
        }
        for (let i = blitze.length - 1; i >= 0; i--) if (blitze[i].leben < 0) blitze.splice(i, 1);
        for (const s of schnecken) {
          if (s.platt) { s.platt--; continue; }
          const vor = s.x + (s.v < 0 ? -2 : 34);
          if (fest(vor, s.y + 10) || !fest(vor, s.y + 30)) s.v *= -1;
          s.x += s.v;
          if (trifft(s, 32, 22)) {
            if (z.rutsch) weg(s, 32);
            else if (stampf(s)) { s.platt = 99999; z.vy = -9; ton("punkt"); }
            else getroffen();
          }
        }
        /* 8.0.152: Igel läuft langsam hin und her - Stacheln oben, draufspringen tut weh; nur Rutschen besiegt ihn */
        for (const ig of igel) {
          if (ig.platt) continue;
          const vor = ig.x + (ig.v < 0 ? -2 : 34);
          if (fest(vor, ig.y + 10) || !fest(vor, ig.y + 30)) ig.v *= -1;
          ig.x += ig.v;
          if (trifft(ig, 32, 24)) {
            if (z.rutsch) weg(ig, 32);
            else { if (stampf(ig)) z.vy = -8; getroffen(); }
          }
        }
        /* 8.0.152: Spuckblume steht still und spuckt Samen in Franzis Richtung, wenn sie nah ist (vorher bläht sie sich auf) */
        for (const bl of blumen) {
          if (bl.platt) continue;
          const dx = z.x + 15 - (bl.x + 16), nah = Math.abs(dx) < T * 9 && Math.abs(z.y + z.h / 2 - (bl.y + 18)) < T * 3;
          if (nah) bl.blick = dx < 0 ? -1 : 1;
          if (--bl.warte <= 0) {
            bl.warte = 95;
            if (nah) { samen.push({ x: bl.x + 16 + bl.blick * 14, y: bl.y + 14, v: bl.blick * 4.5, leben: 150 }); ton("bewegen", { faktor: 0.6, laut: 0.05 }); }
          }
          if (trifft(bl, 32, 36)) {
            if (z.rutsch) weg(bl, 32);
            else if (stampf(bl)) { bl.platt = 1; z.vy = -9; ton("punkt"); staub(bl.x + 16, bl.y + 10, hoch ? 12 : 6, "#ffd34d"); }
            else getroffen();
          }
        }
        for (const sa of samen) {
          sa.x += sa.v; sa.leben--;
          if (fest(sa.x, sa.y) || sa.leben <= 0) { sa.leben = -1; staub(sa.x, sa.y, 3, "#8a5a2b"); continue; }
          if (Math.abs(sa.x - (z.x + 15)) < 18 && sa.y > z.y - 4 && sa.y < z.y + z.h + 4) { sa.leben = -1; if (!z.rutsch) getroffen(); }
        }
        for (let i = samen.length - 1; i >= 0; i--) if (samen[i].leben < 0) samen.splice(i, 1);
        /* 8.0.152: Sprungfedern fallen, wenn unter ihnen nichts ist (geschoben über eine Kante) */
        for (const f of federn) {
          if (f.stauch) f.stauch--;
          f.vy = Math.min(14, f.vy + SCHWERE);
          const fy = f.y + f.vy, unten = fy + 32, hy = hang(f.x + 18, unten);
          if (hy !== null && unten >= hy) { f.y = hy - 32; f.vy = 0; }
          else if (fest(f.x + 4, unten) || fest(f.x + 32, unten) || feld(f.x + 18, unten) === "-") { f.y = Math.floor(unten / T) * T - 32; f.vy = 0; }
          else f.y = fy;
          if (f.y > H + T) { f.x = f.x0; f.y = f.y0; f.vy = 0; }    /* ins Loch gefallen: zurück an den Anfang */
        }
        /* 8.0.106: Bienen fliegen auf und ab, Frösche hüpfen - beide von oben besiegbar */
        for (const b of bienen) {
          if (b.platt) continue;
          b.t++; b.y = b.y0 + Math.sin(b.t * 0.06) * T * 1.2;
          if (trifft(b, 28, 24)) { if (z.rutsch) weg(b, 28); else if (stampf(b)) { b.platt = 1; z.vy = -9; ton("punkt"); } else getroffen(); }
        }
        for (const f of froesche) {
          if (f.platt) continue;
          f.vy = Math.min(12, f.vy + 0.7); const ny2 = f.y + f.vy;
          if (f.vy > 0 && fest(f.x + 14, ny2 + 24)) { f.y = Math.floor((ny2 + 24) / T) * T - 24; f.vy = 0;
            if (--f.warte <= 0) { f.vy = -10; f.warte = 70; if (fest(f.x + (f.v < 0 ? -6 : 34), f.y + 10)) f.v *= -1; } }
          else { f.y = ny2; if (f.vy) { const nx2 = f.x + f.v * 1.6; if (!fest(nx2 + (f.v < 0 ? 0 : 28), f.y + 12)) f.x = nx2; else f.v *= -1; } }
          if (f.y > H) f.platt = 1;
          if (trifft(f, 28, 24)) { if (z.rutsch) weg(f, 28); else if (stampf(f)) { f.platt = 1; z.vy = -9; ton("punkt"); } else getroffen(); }
        }
        z.kamera = Math.max(0, Math.min(breite - B, z.x - B * 0.35));
        for (const [k, n] of stoss) { if (n <= 1) stoss.delete(k); else stoss.set(k, n - 1); }
        if (z.lauf) z.blick = z.lauf;
        if (z.stauch) z.stauch--;
        for (const t of teilchen) { t.x += t.vx; t.y += t.vy; t.vy += 0.2; t.leben--; }
        for (let i = teilchen.length - 1; i >= 0; i--) if (teilchen[i].leben <= 0) teilchen.splice(i, 1);
      }
      /* 8.0.118: Bild eines eigenen Gegners (schaut in Laufrichtung - gezeichnet wird nach links schauend) */
      function portalZeichnen(px, py, farbe) {                     /* 8.0.128 */
        const pb = tx(farbe === "#3da5ff" ? "portal-blau" : "portal-orange");
        if (pb) { const b = T * (1 + Math.sin(z.takt * 0.15) * 0.05); g.drawImage(pb, px + (T - b) / 2, py - T * 0.1, b, T * 1.2); return; }          /* 8.0.136 */
        const w = 1 + Math.sin(z.takt * 0.15) * 0.08;
        g.save(); g.translate(px + T / 2, py + T / 2); g.scale(w, 1);
        g.fillStyle = farbe; g.globalAlpha = 0.35; g.beginPath(); g.ellipse(0, 0, T / 2, T * 0.62, 0, 0, Math.PI * 2); g.fill();
        g.globalAlpha = 1; g.strokeStyle = farbe; g.lineWidth = 4; g.beginPath(); g.ellipse(0, 0, T / 2 - 4, T * 0.56, 0, 0, Math.PI * 2); g.stroke();
        g.restore();
      }
      function batterie(px, oy) {                                 /* 8.0.155 */
        const tb = tx("batterie"); if (tb) { g.drawImage(tb, px, oy, T, T); return; }
        g.fillStyle = "#3a3f55"; g.beginPath(); g.roundRect(px + 9, oy + 6, T - 18, T - 10, 4); g.fill();
        g.fillStyle = "#c9ced8"; g.fillRect(px + T / 2 - 4, oy + 2, 8, 5);
        g.fillStyle = "#7be05a"; g.fillRect(px + 12, oy + T / 2, T - 24, T / 2 - 7);
        g.fillStyle = "#ffe14d"; g.beginPath(); g.moveTo(px + T / 2 + 3, oy + 10); g.lineTo(px + T / 2 - 5, oy + 22); g.lineTo(px + T / 2, oy + 22);
        g.lineTo(px + T / 2 - 3, oy + 32); g.lineTo(px + T / 2 + 6, oy + 19); g.lineTo(px + T / 2 + 1, oy + 19); g.fill();
      }
      const koerper = (() => {
        const q = mass * 1.5, c = document.createElement("canvas"); c.width = Math.ceil(42 * q); c.height = Math.ceil(46 * q);
        const w = c.getContext("2d", CPU); w.scale(q, q); w.translate(6, 13); w.lineJoin = "round"; w.lineCap = "round";
        const kugel = (x, y, farbe) => { const v = w.createRadialGradient(x - 1, y - 1.2, 0.2, x, y, 3.4); v.addColorStop(0, "#fff"); v.addColorStop(0.45, farbe); v.addColorStop(1, farbe);
          w.fillStyle = v; w.strokeStyle = "#4a1808"; w.lineWidth = 1.4; w.beginPath(); w.arc(x, y, 3.3, 0, Math.PI * 2); w.fill(); w.stroke(); };
        for (const [x0, x1] of [[10, 6], [20, 25]]) for (const [f, b] of [["#4a1808", 3.6], ["#8a93a6", 1.4]]) { w.strokeStyle = f; w.lineWidth = b; w.beginPath(); w.moveTo(x0, 2); w.lineTo(x1, -7); w.stroke(); }
        kugel(6, -8, "#ffd54f"); kugel(25, -7.5, "#5fd394");
        const v = w.createRadialGradient(9, 5, 1, 15, 16, 24); v.addColorStop(0, "#ffb48e"); v.addColorStop(0.45, "#ff7a59"); v.addColorStop(1, "#cf4630");
        w.fillStyle = v; w.strokeStyle = "#4a1808"; w.lineWidth = 1.9; w.beginPath(); w.roundRect(0, 0, 30, 30, 8); w.fill(); w.stroke();
        w.strokeStyle = "rgba(255,246,220,.85)"; w.lineWidth = 1.5; w.beginPath(); w.moveTo(2.6, 11); w.lineTo(2.6, 8); w.quadraticCurveTo(3, 2.6, 8, 2.4); w.lineTo(16, 2.4); w.stroke();
        const s = w.createLinearGradient(4, 4, 24, 26); s.addColorStop(0, "#34487c"); s.addColorStop(1, "#141d38");
        w.fillStyle = s; w.strokeStyle = "#4a1808"; w.lineWidth = 1.4; w.beginPath(); w.roundRect(4.2, 4.6, 21.6, 20, 5); w.fill(); w.stroke();
        w.fillStyle = "rgba(255,255,255,.14)"; w.beginPath(); w.moveTo(6, 20); w.lineTo(17, 6); w.lineTo(22, 6); w.lineTo(8, 23); w.fill();
        return c;
      })();
      function gegnerBild(bild, x, y, rechts, art) {
        const s = T * (GEGNER_GROESSE[art] || 1);                   /* 8.0.163: unten mittig größer/kleiner (Treffer-Fläche bleibt) */
        x += (T - s) / 2; y += T - s;
        if (!rechts) { g.drawImage(bild, x, y, s, s); return; }
        g.save(); g.translate(x + s, y); g.scale(-1, 1); g.drawImage(bild, 0, 0, s, s); g.restore();
      }
      function zeichne() {
        animTakt();                                                        /* 8.0.158: Bildstreifen weiterschalten */
        /* Hintergrund: Himmel fest, Ebenen ziehen langsamer als das Spielfeld (Parallax) */
        const pix = Boolean(P.gras), grob = Boolean(set) || eigenePix.size > 0;   /* grob: Pixel-Bilder der Eltern bleiben scharf */
        const hg = !set && tex("hintergrund");                         /* 8.0.136: eigener Hintergrund (Set-Hintergründe gehen vor) */
        if (hg) {
          const w = Math.round(hg.width * (H / hg.height)), x0 = -((z.kamera * 0.08) % w);
          g.drawImage(bilder.himmel, 0, 0, B, H);                         /* 8.0.169: deckend darunter - durchsichtige Hintergründe ziehen sonst Schlieren */
          g.imageSmoothingEnabled = true;
          for (let x = x0; x < B; x += w) g.drawImage(hg, x, 0, w, H);
        } else { g.imageSmoothingEnabled = false; g.drawImage(bilder.himmel, 0, 0, B, H); }
        g.imageSmoothingEnabled = true;
        if (pix && P.huegel && !hg) {                                   /* blaue Hügel weit hinten (Parallax) */
          const w = P.huegel.width * 3, h = P.huegel.height * 3, x0 = -((z.kamera * 0.15) % (w * 2));
          for (let x = x0; x < B; x += w * 2) { g.drawImage(P.huegel, x, H - T * 2 - h + 12, w, h); if (P.huegel2) g.drawImage(P.huegel2, x + w, H - T * 2 - h * 0.8 + 12, w * 0.8, h * 0.8); }
        }
        const ebene = (bild, faktor) => {                              /* auf ganze Bildpunkte gelegt; nur der sichtbare Teil */
          const x = -Math.round((z.kamera * mass * faktor) % bild.width), w = canvas.width, rest = bild.width + x;
          g.save(); g.setTransform(1, 0, 0, 1, 0, 0);
          g.drawImage(bild, x, bild.oben || 0);
          if (rest < w) g.drawImage(bild, rest, bild.oben || 0);
          g.restore();
        };
        /* 8.0.125: Hintergrund-Bilder des Sets (ganz hinten → vorn) statt der gemalten Ebenen; sparsam nur das hinterste */
        const hinten = ["hinten-1", "hinten-2", "hinten-3"].filter((r) => P[r]);
        if (hinten.length) {
          (hoch ? hinten : hinten.slice(0, 1)).forEach((r, i) => {
            const bild = P[r], h = H, w = Math.round(bild.width * (h / bild.height)), f = [0.05, 0.15, 0.3][i];
            const x0 = -((z.kamera * f) % w);
            for (let x = x0; x < B; x += w) g.drawImage(bild, x, 0, w, h);
          });
        } else if (!hg && bilder.fern) ebene(bilder.fern, 0.2);
        if (hoch && !hinten.length && !hg) {
          if (bilder.nah) ebene(bilder.nah, 0.45);
          g.fillStyle = bilder.schweber;
          for (let i = 0; i < 24; i++) {
            const x = ((i * 157 + z.takt * (0.4 + (i % 3) * 0.2) - z.kamera * 0.6) % B + B) % B, y = (i * 53) % (H - 80) + Math.sin(z.takt * 0.03 + i) * 8;
            g.globalAlpha = 0.35 + (i % 4) * 0.12; g.beginPath(); g.arc(x, y, 2 + (i % 3), 0, Math.PI * 2); g.fill();
          }
          g.globalAlpha = 1;
        }
        g.imageSmoothingEnabled = !grob;                                  /* Pixel-Grafik scharf */
        g.save(); g.translate(-Math.round(z.kamera), 0);
        const von = Math.floor(z.kamera / T), bis = Math.min(karte[0].length, von + Math.ceil(B / T) + 1);
        g.textAlign = "center"; g.textBaseline = "middle"; g.font = `${T - 8}px ${ZEICHEN}`;
        /* 8.0.23: Deko zuerst (steht hinter Sternen und Blöcken, auf dem Boden darunter) - etwas weiter links/rechts mitnehmen */
        for (let y = 0; y < karte.length; y++) {
          for (let x = Math.max(0, von - 2); x < Math.min(karte[0].length, bis + 2); x++) {
            const c = karte[y][x];
            if (!DEKO[c]) continue;
            const px = x * T, py = y * T, bildD = pix && P[DEKO[c][0]];
            if (bildD) { const w = bildD.logik || bildD.width * 2.2, h = w * bildD.height / bildD.width; g.drawImage(bildD, px + T / 2 - w / 2, py + T - h, w, h); }
            else { g.fillStyle = "#000"; g.fillText(DEKO[c][1], px + T / 2, py + T / 2 + 4); }
          }
        }
        for (let y = 0; y < karte.length; y++) {
          for (let x = von; x < bis; x++) {
            const c = karte[y][x], px = x * T, py = y * T;
            if (wasserGrund.has(x + "," + y) && c !== "A") {              /* 8.0.155: Stern/Ziel im Wasser - Wasser dahinter */
              g.fillStyle = "rgba(70,160,230,.5)"; g.fillRect(px, py, T, T);
              if (!nassFeld(x, y - 1)) { g.strokeStyle = "rgba(220,245,255,.9)"; g.lineWidth = 3; g.beginPath();
                for (let k = 0; k <= T; k += 4) g.lineTo(px + k, py + 3 + Math.sin((k + x * T + z.takt * 2) * 0.12) * 2); g.stroke(); }
            }
            const ek = bildKarte[y][x], eb = ek && (c === ek.wie || (ek.wie === "f" && c === "F")) ? eigenBild(ek.id) : null;   /* 8.0.118 */
            if (eb) { g.drawImage(eb, px, py + ("*MhW".includes(c) ? Math.sin(z.takt * 0.12 + x) * 3 : 0), T, T); continue; }
            const rolleBild = { "/": "hang-hoch", "\\": "hang-runter", I: "eis", x: "broeckel", D: "tuer", J: "feder" }[c];   /* 8.0.125: Set-Bilder */
            const tb = TEX_ZEICHEN[c] ? tx(TEX_ZEICHEN[c]) : null;     /* 8.0.136: eigene Textur der Eltern */
            const hupf = stoss.get(x + "," + y) ? -Math.sin(stoss.get(x + "," + y) / 8 * Math.PI) * 8 : 0;   /* 8.0.155: Block hüpft beim Anstoßen */
            if (tb && "?!%".includes(c)) {                                 /* eigenes Bild für alle Wunderblöcke - Zeichen darüber */
              const eigenerBlock = P.wunderblock || tex("wunderblock");
              if (!eigenerBlock) { g.drawImage((c === "!" && teil("wunderblock-pilz")) || (c === "%" && teil("wunderblock-blitz")) || tb, px, py + hupf, T, T); continue; }
              g.drawImage(tb, px, py + hupf, T, T); g.fillStyle = "#fff"; g.font = "bold 20px sans-serif";
              g.fillText(c === "%" ? "⚡" : c, px + T / 2, py + T / 2 + 2 + hupf); g.font = `${T - 8}px ${ZEICHEN}`; continue;
            }
            if (tb && hupf) { g.drawImage(tb, px, py + hupf, T, T); continue; }
            if (tb) {
              if (c === "x") bildNr(tb, Math.max(0, 18 - (broeckel.get(x + "," + y) || 18)) / 18);   /* 8.0.162: zerfällt erst beim Betreten */
              const wackel = c === "x" && !tb.anim ? Math.sin((broeckel.get(x + "," + y) || 0) * 2) * 2 : 0;
              const hops = "*MhWGQU".includes(c) ? Math.sin(z.takt * 0.12 + x) * 3 : 0;
              if (c === "X" && !P.ausgang && !tex("ausgang")) { g.drawImage(tb, px - 2, py - T * 0.4, T + 4, T * 1.4); continue; }
              g.drawImage(tb, px + wackel, py + hops, T, T); continue;
            }
            if (rolleBild && P[rolleBild]) {
              if (c === "x") bildNr(P[rolleBild], Math.max(0, 18 - (broeckel.get(x + "," + y) || 18)) / 18);
              const w = c === "x" && !P[rolleBild].anim ? Math.sin((broeckel.get(x + "," + y) || 0) * 2) * 2 : 0;
              g.drawImage(P[rolleBild], px + w, py, T, T); continue;
            }
            if (c === "/" || c === "\\") {                                /* 8.0.118: Schräge ohne eigenes Bild */
              g.fillStyle = L.boden || "#5bbf6a"; g.beginPath();
              if (c === "/") { g.moveTo(px, py + T); g.lineTo(px + T, py); g.lineTo(px + T, py + T); } else { g.moveTo(px, py); g.lineTo(px + T, py + T); g.lineTo(px, py + T); }
              g.fill(); continue;
            }
            if (c === "#") {
              /* 8.0.106: Grasränder links/rechts (Tiles), sonst wie bisher */
              const innen = karte[y - 1]?.[x] === "#", li = x > 0 && !FEST_Z.includes(karte[y][x - 1]), re = x < karte[y].length - 1 && !FEST_Z.includes(karte[y][x + 1]);
              const rand = pix && (innen ? (li && P["erde-links"]) || (re && P["erde-rechts"]) : (li && P["gras-links"]) || (re && P["gras-rechts"])) || null;
              g.drawImage(rand || (innen ? P.erde || P.gras : P.gras) || LEER_KACHEL(L.boden), px, py, T, T);   /* 8.0.169: Erde fehlt/lädt noch */
            }
            else if (c === "-") {                                          /* 8.0.106: Steg */
              const li = karte[y][x - 1] !== "-", re = karte[y][x + 1] !== "-";
              const b = pix && ((li && P["steg-links"]) || (re && P["steg-rechts"]) || P.steg);
              if (b) g.drawImage(b, px, py, T, T);
              else { g.fillStyle = "#8a5a2b"; g.fillRect(px, py + 4, T, 10); g.fillStyle = "#7ccf5a"; g.fillRect(px, py, T, 6); }
            }
            else if (c === "I") {                                          /* Eis */
              g.fillStyle = "#bfe6ff"; g.beginPath(); g.roundRect(px + 1, py + 1, T - 2, T - 2, 4); g.fill();
              g.fillStyle = "rgba(255,255,255,.75)"; g.fillRect(px + 4, py + 4, T - 8, 4); g.fillRect(px + 8, py + 12, 4, 14);
              g.strokeStyle = "#6fb4e0"; g.lineWidth = 2; g.stroke();
            }
            else if (c === "x") {                                          /* Bröckelblock - wackelt kurz vor dem Fallen */
              const n = broeckel.get(x + "," + y) || 0, w = n > 0 ? Math.sin(n * 2) * 2 : 0;
              g.fillStyle = "#9a8670"; g.fillRect(px + 1 + w, py + 1, T - 2, T - 2);
              g.strokeStyle = "#5e4e3e"; g.lineWidth = 2; g.beginPath();
              g.moveTo(px + 8 + w, py + 2); g.lineTo(px + 16 + w, py + 18); g.lineTo(px + 10 + w, py + T - 2);
              g.moveTo(px + 26 + w, py + 2); g.lineTo(px + 22 + w, py + 22); g.lineTo(px + 32 + w, py + T - 6); g.stroke();
            }
            else if (c === "D") {                                          /* Tür */
              g.fillStyle = "#8a3a8a"; g.beginPath(); g.roundRect(px + 3, py, T - 6, T, [12, 12, 2, 2]); g.fill();
              g.fillStyle = "#ffd34d"; g.beginPath(); g.arc(px + T - 12, py + T / 2 + 2, 3, 0, Math.PI * 2); g.fill();
              g.fillStyle = "rgba(0,0,0,.25)"; g.fillRect(px + T / 2 - 1, py + 6, 2, T - 6);
            }
            else if (c === "=") g.drawImage(P.block || LEER_KACHEL(L.block), px, py, T, T);
            else if (c === "K") {                                          /* 8.0.155: Kiste (zerbricht von unten) */
              g.fillStyle = "#c98a4b"; g.fillRect(px + 2, py + 2, T - 4, T - 4);
              g.strokeStyle = "#7a4f24"; g.lineWidth = 3; g.strokeRect(px + 3, py + 3, T - 6, T - 6);
              g.beginPath(); g.moveTo(px + 4, py + 4); g.lineTo(px + T - 4, py + T - 4); g.moveTo(px + T - 4, py + 4); g.lineTo(px + 4, py + T - 4); g.stroke();
            }
            else if (c === "?" || c === "!" || c === "%") {                /* Wunderblock: glänzt, Zeichen in der Mitte */
              const glanz = 0.75 + Math.sin(z.takt * 0.1 + x) * 0.25, oy = py + hupf;
              g.fillStyle = c === "!" ? "#ff7a59" : c === "%" ? "#5fb8ff" : "#ffc933"; g.beginPath(); g.roundRect(px + 1, oy + 1, T - 2, T - 2, 6); g.fill();
              g.strokeStyle = "rgba(90,50,10,.55)"; g.lineWidth = 2; g.stroke();
              g.fillStyle = `rgba(255,255,255,${(0.35 * glanz).toFixed(2)})`; g.fillRect(px + 4, oy + 4, T - 8, 5);
              g.fillStyle = "#fff"; g.font = "bold 26px sans-serif"; g.fillText(c === "%" ? "⚡" : c === "!" ? "!" : "?", px + T / 2, oy + T / 2 + 2);
              g.font = `${T - 8}px ${ZEICHEN}`;
            }
            else if (c === "u") {                                          /* leerer Block */
              g.fillStyle = "#a08060"; g.beginPath(); g.roundRect(px + 1, py + 1 + hupf, T - 2, T - 2, 6); g.fill();
              g.fillStyle = "rgba(0,0,0,.25)"; for (const [qx, qy] of [[6, 6], [T - 9, 6], [6, T - 9], [T - 9, T - 9]]) g.fillRect(px + qx, py + qy + hupf, 3, 3);
            }
            else if (c === "R") {                                          /* Skateboard */
              const oy = py + T - 14;
              g.fillStyle = "#e8603f"; g.beginPath(); g.roundRect(px + 2, oy, T - 4, 7, 4); g.fill();
              g.fillStyle = "#2b2b2b"; g.beginPath(); g.arc(px + 9, oy + 10, 4, 0, Math.PI * 2); g.arc(px + T - 9, oy + 10, 4, 0, Math.PI * 2); g.fill();
            }
            else if (c === "C") batterie(px, py + Math.sin(z.takt * 0.12 + x) * 3);   /* Batterie */
            else if (c === "d") {                                          /* 8.0.156: Erdloch */
              g.fillStyle = "#2a1d14"; g.beginPath(); g.ellipse(px + T / 2, py + 10, T / 2, 9, 0, 0, Math.PI * 2); g.fill();
              g.fillStyle = "rgba(42,29,20,.55)"; g.fillRect(px + 2, py + 10, T - 4, T - 10);
              g.fillStyle = "rgba(255,255,255,.7)"; g.font = "bold 20px sans-serif"; g.fillText("⬇", px + T / 2, py + T / 2 + 6);
              g.font = `${T - 8}px ${ZEICHEN}`;
            }
            else if (c === "^") {                                          /* 8.0.23: Stacheln */
              if (pix && P.stacheln) g.drawImage(P.stacheln, px, py, T, T);
              else { g.fillStyle = "#c9ced8"; g.beginPath(); for (let i = 0; i < 4; i++) { g.moveTo(px + i * 10, py + T); g.lineTo(px + i * 10 + 5, py + T - 16); g.lineTo(px + i * 10 + 10, py + T); } g.fill(); }
            } else if (c === "~") {                                        /* 8.0.23: Wasser */
              const oben = karte[y - 1]?.[x] !== "~";
              if (pix && P.wasser) g.drawImage(oben && P["wasser-oben"] ? P["wasser-oben"] : P.wasser, px, py, T, T);
              else { g.fillStyle = oben ? "#6fc6f2" : "#3f8fd2"; g.fillRect(px, py + (oben ? 6 : 0), T, T); }
            }
            else if (c === "E") {                                          /* 8.0.128: Tor (Schalter öffnet) */
              g.fillStyle = "#59617a"; g.fillRect(px + 2, py, T - 4, T);
              g.fillStyle = "#9aa3b5"; for (let i = 0; i < 4; i++) g.fillRect(px + 5 + i * 8, py + 2, 4, T - 4);
            }
            else if (c === "L" || c === "l") {                             /* Schalter (l = umgelegt) */
              g.fillStyle = "#59617a"; g.fillRect(px + 8, py + T - 8, T - 16, 8);
              g.strokeStyle = c === "L" ? "#ff5a5a" : "#4cd964"; g.lineWidth = 4; g.beginPath(); g.moveTo(px + T / 2, py + T - 8);
              g.lineTo(px + T / 2 + (c === "L" ? -10 : 10), py + 12); g.stroke();
              g.fillStyle = g.strokeStyle; g.beginPath(); g.arc(px + T / 2 + (c === "L" ? -10 : 10), py + 12, 5, 0, Math.PI * 2); g.fill();
            }
            else if (c === "o" || c === "O") portalZeichnen(px, py, c === "o" ? "#3da5ff" : "#ff9b3d");
            else if (c === "H") {                                          /* 8.0.133: Leiter */
              g.fillStyle = "#8a5a2b"; g.fillRect(px + 8, py, 5, T); g.fillRect(px + T - 13, py, 5, T);
              g.fillStyle = "#b07a3a"; for (let k = 6; k < T; k += 12) g.fillRect(px + 8, py + k, T - 16, 4);
            }
            else if (c === "A") {                                          /* 8.0.133: Wasser zum Schwimmen */
              g.fillStyle = "rgba(70,160,230,.5)"; g.fillRect(px, py, T, T);
              if (karte[y - 1]?.[x] !== "A") {
                g.strokeStyle = "rgba(220,245,255,.9)"; g.lineWidth = 3; g.beginPath();
                for (let k = 0; k <= T; k += 4) g.lineTo(px + k, py + 3 + Math.sin((k + x * T + z.takt * 2) * 0.12) * 2);
                g.stroke();
              }
            }
            else if (c === "V") {                                          /* 8.0.133: Wind nach oben */
              g.strokeStyle = "rgba(255,255,255,.45)"; g.lineWidth = 2;
              for (let k = 0; k < 3; k++) {
                const wy = py + T - ((z.takt * 3 + k * 16 + x * 7) % T), wx = px + 8 + k * 12;
                g.beginPath(); g.moveTo(wx, wy); g.lineTo(wx, Math.max(py, wy - 10)); g.stroke();
              }
            }
            else if (c === "X") {                                          /* Ausgang in ein anderes Level */
              g.fillStyle = "#6a4bc4"; g.beginPath(); g.roundRect(px + 3, py - T * 0.5, T - 6, T * 1.5, [14, 14, 2, 2]); g.fill();
              g.fillStyle = "#c9b6ff"; g.beginPath(); g.roundRect(px + 8, py - T * 0.5 + 6, T - 16, T * 1.5 - 6, [10, 10, 0, 0]); g.fill();
              g.fillStyle = "#3a2a7a"; g.fillText("➡", px + T / 2, py + T / 2);
            }
            else if ("*fFZMhkWGQUP".includes(c)) g.fillStyle = "#000";            /* Emojis deckend zeichnen (Chrome übernimmt die Deckkraft) */
            if (c === "*") g.fillText("⭐", px + T / 2, py + T / 2 + Math.sin(z.takt * 0.12 + x) * 3);
            else if (c === "f" || c === "F") g.fillText(c === "F" ? "🚩" : "🏳️", px + T / 2, py + T / 2);
            else if (c === "Z") g.fillText("🏁", px + T / 2, py + T / 2);
            else if (c === "M") g.fillText("🪙", px + T / 2, py + T / 2 + Math.sin(z.takt * 0.1 + x) * 3);      /* 8.0.106 */
            else if (c === "h") g.fillText("❤️", px + T / 2, py + T / 2 + Math.sin(z.takt * 0.15 + x) * 2);
            else if (c === "k") g.fillText("🔑", px + T / 2, py + T / 2);
            else if (c === "W") g.fillText("🪽", px + T / 2, py + T / 2 + Math.sin(z.takt * 0.12 + x) * 4);
            else if (c === "G") g.fillText("🔫", px + T / 2, py + T / 2 + Math.sin(z.takt * 0.1 + x) * 3);
            else if (c === "Q") g.fillText("🫧", px + T / 2, py + T / 2 + Math.sin(z.takt * 0.08 + x) * 5);
            else if (c === "U") g.fillText("🧲", px + T / 2, py + T / 2 + Math.sin(z.takt * 0.1 + x) * 3);
            else if (c === "P") g.fillText("🍄", px + T / 2, py + T / 2);
          }
        }
        for (const sn of schnecken) {
          if (sn.platt > 9000 || sn.x < z.kamera - T || sn.x > z.kamera + B) continue;
          const sb = (sn.bild && eigenBild(sn.bild)) || tx("schnecke");   /* 8.0.118: eigener Gegner, 8.0.136: Textur */
          if (sb) { gegnerBild(sb, sn.x - 3, sn.y + 22 - T, sn.v > 0, "schnecke"); continue; }
          const kr = sn.v < 0 ? 1 : -1;                                   /* Blickrichtung */
          g.fillStyle = "#9bd07a"; g.beginPath(); g.roundRect(sn.x, sn.y + 13, 34, 9, 4); g.fill();
          g.strokeStyle = "#9bd07a"; g.lineWidth = 2; g.beginPath();
          const kx = sn.x + (kr > 0 ? 4 : 30); g.moveTo(kx, sn.y + 14); g.lineTo(kx - kr * 3, sn.y + 4); g.stroke();
          g.fillStyle = "#1e2a4a"; g.beginPath(); g.arc(kx - kr * 3, sn.y + 3, 2, 0, Math.PI * 2); g.fill();
          g.fillStyle = "#e0a040"; g.beginPath(); g.arc(sn.x + 18, sn.y + 8, 11, 0, Math.PI * 2); g.fill();
          g.strokeStyle = "#b8742a"; g.lineWidth = 2; g.beginPath();
          for (let w = 0; w < 9; w += 0.3) { const r = 9 - w; g.lineTo(sn.x + 18 + Math.cos(w * 1.4) * r, sn.y + 8 + Math.sin(w * 1.4) * r); }
          g.stroke();
        }
        /* 8.0.106: fahrende Plattformen, Bienen, Frösche */
        for (const p of fahrer) {
          if (tx("plattform")) { g.drawImage(tx("plattform"), p.x, p.y, T, T); continue; }   /* 8.0.136 */
          g.fillStyle = "#3b5bdb"; g.beginPath(); g.roundRect(p.x, p.y, T, 14, 5); g.fill();
          g.fillStyle = "rgba(255,255,255,.4)"; g.fillRect(p.x + 4, p.y + 3, T - 8, 3);
        }
        g.font = `${T - 10}px ${ZEICHEN}`; g.fillStyle = "#000";
        /* 8.0.152: Sprungfedern (eigenes Bild, Textur oder gezeichnet - staucht beim Abspringen), Igel, Spuckblumen, Samen */
        for (const f of federn) {
          if (f.x < z.kamera - T || f.x > z.kamera + B) continue;
          const fb = (f.bild && eigenBild(f.bild)) || P.feder || tx("feder"), px = f.x - 2, py = f.y - 8, sq = f.stauch ? f.stauch * 1.5 : 0;
          if (fb) { g.drawImage(fb, px, py + sq, T, T - sq); continue; }
          g.strokeStyle = "#8a93a6"; g.lineWidth = 3; g.beginPath();
          for (let i = 0; i <= 4; i++) g.lineTo(px + (i % 2 ? 10 : T - 10), py + T - 4 - i * (6 - sq / 5));
          g.stroke(); g.fillStyle = "#2e9e4a"; g.beginPath(); g.roundRect(px + 4, py + 8 + sq, T - 8, 7, 3); g.fill();
          g.fillStyle = "#555"; g.fillRect(px + 6, py + T - 5, T - 12, 5);
        }
        for (const ig of igel) {
          if (ig.platt || ig.x < z.kamera - T || ig.x > z.kamera + B) continue;
          const ib = (ig.bild && eigenBild(ig.bild)) || tx("igel");
          if (ib) { gegnerBild(ib, ig.x - 4, ig.y + 24 - T, ig.v > 0, "igel"); continue; }
          g.save(); g.translate(ig.x + 16, 0); if (ig.v > 0) g.scale(-1, 1);              /* schaut nach links, Stacheln oben */
          g.fillStyle = "#6b4f3a"; g.beginPath();
          for (let i = 0; i <= 6; i++) { g.lineTo(-14 + i * 5, ig.y + 10); g.lineTo(-11.5 + i * 5, ig.y - 2 + (i % 2) * 3); }
          g.lineTo(18, ig.y + 14); g.fill();
          g.fillStyle = "#c9a27a"; g.beginPath(); g.ellipse(0, ig.y + 15, 16, 9, 0, 0, Math.PI * 2); g.fill();
          g.fillStyle = "#1e2a4a"; g.beginPath(); g.arc(-13, ig.y + 12, 2, 0, Math.PI * 2); g.arc(-17, ig.y + 16, 2.2, 0, Math.PI * 2); g.fill();
          g.restore();
        }
        for (const bl of blumen) {
          if (bl.platt || bl.x < z.kamera - T || bl.x > z.kamera + B) continue;
          const bb = (bl.bild && eigenBild(bl.bild)) || tx("spuckblume"), auf = bl.warte < 20 ? 1 + (20 - bl.warte) * 0.012 : 1;   /* bläht sich vor dem Spucken auf */
          if (bb) { g.save(); g.translate(bl.x + 16, bl.y + 36); g.scale(auf, auf); gegnerBild(bb, -T / 2, -T, bl.blick > 0, "spuckblume"); g.restore(); continue; }
          g.fillStyle = "#3f9a4a"; g.fillRect(bl.x + 14, bl.y + 16, 4, 20);
          g.beginPath(); g.ellipse(bl.x + 9, bl.y + 30, 7, 3, -0.5, 0, Math.PI * 2); g.ellipse(bl.x + 23, bl.y + 28, 7, 3, 0.5, 0, Math.PI * 2); g.fill();
          g.save(); g.translate(bl.x + 16, bl.y + 12); g.scale(auf, auf);
          g.fillStyle = "#ffcf33"; for (let i = 0; i < 8; i++) { g.beginPath(); g.ellipse(Math.cos(i * Math.PI / 4) * 9, Math.sin(i * Math.PI / 4) * 9, 6, 3.5, i * Math.PI / 4, 0, Math.PI * 2); g.fill(); }
          g.fillStyle = "#8a5a2b"; g.beginPath(); g.arc(0, 0, 7, 0, Math.PI * 2); g.fill();
          g.fillStyle = "#3a2410"; g.beginPath(); g.ellipse(bl.blick * 4, 1, 3, 2.5, 0, 0, Math.PI * 2); g.fill();   /* Mund in Blickrichtung */
          g.restore();
        }
        for (const sa of samen) {
          const sb = tx("samen");
          if (sb) { const q = 20 * (GEGNER_GROESSE.samen || 1); g.drawImage(sb, sa.x - q / 2, sa.y - q / 2, q, q); continue; }   /* 8.0.163 */
          g.fillStyle = "#6b4226"; g.beginPath(); g.ellipse(sa.x, sa.y, 6, 4, 0, 0, Math.PI * 2); g.fill();
          g.fillStyle = "rgba(255,255,255,.5)"; g.fillRect(sa.x - 2, sa.y - 2, 3, 2);
        }
        g.fillStyle = "#000";
        for (const b of bienen) if (!b.platt) { const bb = (b.bild && eigenBild(b.bild)) || tx("biene"); if (bb) gegnerBild(bb, b.x - 6, b.y - 8, false, "biene"); else g.fillText("🐝", b.x + 14, b.y + 12); }
        for (const f of froesche) if (!f.platt) { const fb = (f.bild && eigenBild(f.bild)) || tx("frosch"); if (fb) gegnerBild(fb, f.x - 6, f.y + 24 - T, f.v > 0, "frosch"); else g.fillText("🐸", f.x + 14, f.y + 12 - (f.vy < 0 ? 2 : 0)); }
        for (const t of teilchen) { g.globalAlpha = Math.max(0, t.leben / 26); g.fillStyle = t.farbe; g.fillRect(t.x - 2, t.y - 2, 4, 4); }
        g.globalAlpha = 1;
        /* 8.0.128: geschossene Portale, Schüsse, Seifenblase */
        z.portale.forEach((p, i) => { if (p) portalZeichnen(p.x * T, p.y * T, i ? "#ff9b3d" : "#3da5ff"); });
        for (const sch of schuesse) { g.fillStyle = sch.nr ? "#ff9b3d" : "#3da5ff"; g.beginPath(); g.arc(sch.x, sch.y, 6, 0, Math.PI * 2); g.fill(); }
        if (z.blase) { g.strokeStyle = "rgba(90,150,200,.95)"; g.fillStyle = "rgba(200,240,255,.32)"; g.lineWidth = 2.5;
          g.beginPath(); g.arc(Math.round(z.x) + 15, Math.round(z.y) + 16, 30, 0, Math.PI * 2); g.fill(); g.stroke(); }
        for (const f of funde) {                                     /* 8.0.155: Gegenstände aus Wunderblöcken */
          if (f.c === "C") batterie(f.x - 4, f.y - 6);
          else { const pb = tx("pilz"); if (pb) g.drawImage(pb, f.x - 4, f.y - 6, T, T); else { g.fillStyle = "#000"; g.font = `${T - 8}px ${ZEICHEN}`; g.fillText("🍄", f.x + 16, f.y + 14); } }
        }
        /* 8.0.155: Blitze, Skateboard unter den Füßen, Ladung (Funken) */
        g.strokeStyle = "#ffe14d"; g.lineWidth = 3;
        const blitzBild = tx("blitz");                                     /* 8.0.158: eigenes Bild (schaut nach rechts) */
        for (const bl of blitze) {
          if (blitzBild) { g.save(); g.translate(bl.x, bl.y); if (bl.v < 0) g.scale(-1, 1); g.drawImage(blitzBild, -T / 2, -T / 2, T, T); g.restore(); continue; }
          g.beginPath(); g.moveTo(bl.x - bl.v * 1.6, bl.y);
          for (let k = 1; k <= 4; k++) g.lineTo(bl.x - bl.v * 1.6 + bl.v * 0.4 * k, bl.y + (k % 2 ? -6 : 6));
          g.stroke();
          g.fillStyle = "rgba(255,240,150,.5)"; g.beginPath(); g.arc(bl.x, bl.y, 7, 0, Math.PI * 2); g.fill();
        }
        if (z.brett && tx("skateboard")) g.drawImage(tx("skateboard"), Math.round(z.x) - 5, Math.round(z.y) + z.h - 30, 40, 40);   /* 8.0.158 */
        else if (z.brett) {
          const bx = Math.round(z.x) - 4, by = Math.round(z.y) + z.h - 2;
          g.fillStyle = "#e8603f"; g.beginPath(); g.roundRect(bx, by - 3, 38, 7, 4); g.fill();
          g.fillStyle = "#2b2b2b"; g.beginPath(); g.arc(bx + 8, by + 6, 4, 0, Math.PI * 2); g.arc(bx + 30, by + 6, 4, 0, Math.PI * 2); g.fill();
        }
        if (z.blitz && z.takt % 12 < 6) {
          g.fillStyle = "#ffe14d";
          for (let k = 0; k < 3; k++) { const w = z.takt * 0.4 + k * 2.1; g.fillRect(Math.round(z.x) + 15 + Math.cos(w) * 20 - 2, Math.round(z.y) + z.h / 2 + Math.sin(w) * (z.h / 2 + 6) - 2, 4, 4); }
        }
        if (z.gameOver) {                                              /* 8.0.155: keine Leben mehr */
          g.restore(); g.fillStyle = "rgba(20,10,40,.55)"; g.fillRect(0, 0, B, H);
          schild(g, "Keine Leben mehr", B / 2, H / 2 - 20, 38); schild(g, "Das Level fängt von vorn an …", B / 2, H / 2 + 44, 20);
          g.fillStyle = "#000"; g.textAlign = "center"; g.textBaseline = "middle"; g.font = `64px ${ZEICHEN}`; g.fillText("💔", B / 2, H / 2 - 92);
          return;
        }
        /* 8.0.127: eigene Figur der Eltern - Pose nach Zustand, Bild unten mittig an den Füßen, gespiegelt nach links */
        const F = figur();
        if (F && figurZeichnen(F)) { g.restore(); return; }
        /* Franzi: Fernseher-Körper, Antennen, Beine, Gesicht in Blickrichtung; staucht beim Landen */
        const fx = Math.round(z.x), fy = Math.round(z.y), bein = z.amBoden && (z.lauf || pad.an && Math.abs(z.vx) > 0.5) && !z.rutsch ? Math.sin(z.takt * 0.7) * 4 : 0;
        const st = z.stauch ? 1 - z.stauch * 0.03 : 1, blick = z.blick || 1;
        const gx = z.riese ? 1.45 : 1, gy = z.h / KLEIN;                     /* 8.0.152: groß = 2 Felder hoch */
        g.save(); g.translate(fx + 15, fy + z.h);
        if (z.rutsch) g.rotate(-z.rutsch * 0.45);                          /* 8.0.152: rutscht schräg den Hang hinunter */
        g.scale((2 - st) * gx, st * gy); g.translate(-15, -36);
        if (z.unverwundbar && z.takt % 6 < 3) g.globalAlpha = 0.35;                /* 8.0.106: blinkt nach einem Treffer */
        if (z.doppel) { g.fillStyle = "#e8f1ff"; for (const sx of [-1, 1]) { g.beginPath(); g.ellipse(15 + sx * 19, 14 + (z.zweiter ? -2 : 0), 8, 4, sx * -0.5, 0, Math.PI * 2); g.fill(); } }   /* kleine Flügel */
        if (z.schutz) { g.strokeStyle = "rgba(255,105,180,.7)"; g.lineWidth = 2; g.beginPath(); g.ellipse(15, 15, 22, 24, 0, 0, Math.PI * 2); g.stroke(); }
        g.fillStyle = "rgba(0,0,0,.18)"; if (z.amBoden) { g.beginPath(); g.ellipse(15, 37, 16, 3, 0, 0, Math.PI * 2); g.fill(); }
        /* v9 P19: dieselbe Figur (oranger Fernseher, gelbe und grüne Antenne), einmal mit Verlauf und Kontur vorgezeichnet; Beine und Gesicht bewegen sich */
        for (const [lx, d] of [[3, bein], [17, -bein]]) { g.fillStyle = "#c94f35"; g.strokeStyle = "#4a1808"; g.lineWidth = 1.6; g.beginPath(); g.roundRect(lx + d, 27, 10, 9, [2, 2, 4, 4]); g.fill(); g.stroke(); }
        g.imageSmoothingEnabled = true;
        g.drawImage(koerper, -6, -13, 42, 46);
        g.fillStyle = "#fff"; for (const ax of [8, 16.4]) { g.beginPath(); g.ellipse(ax + 1.8 + blick * 2, 11.5, 2.1, z.amBoden ? 3 : 3.6, 0, 0, Math.PI * 2); g.fill(); }
        g.strokeStyle = "#fff"; g.lineWidth = 1.8; g.lineCap = "round"; g.beginPath(); g.arc(14.2 + blick * 2, 16, 4, 0.25, Math.PI - 0.25); g.stroke(); g.lineCap = "butt";
        g.restore();
        g.restore();
      }
      function figurZeichnen(F) {
        const P = F.posen || {};
        const pose = z.aus ? (P.jubeln || P.stehen) : !z.amBoden ? (z.vy < 0 ? P.springen || P.fallen : P.fallen || P.springen) || P.stehen
          : z.lauf ? P.laufen || P.stehen : P.stehen;
        if (!pose?.length) return false;
        /* 8.0.157: in der Luft ohne eigene Fall-Pose: Bild nach Flughöhe (Absprung … oben … Landung) statt im Kreis */
        const luft = !z.amBoden && !z.aus && pose === P.springen && !P.fallen && pose.length >= 3;
        const idx = luft ? Math.max(0, Math.min(pose.length - 1, Math.round((z.vy + SPRUNG) / (2 * SPRUNG) * (pose.length - 1))))
          : Math.floor(z.takt / (z.lauf && z.amBoden ? 3 : 5)) % pose.length;
        const [url, nr, von] = pose[idx];
        const bild = figurBild(url);
        if (!bild) return false;
        const sb = Math.floor(bild.naturalWidth / von);
        /* Maßstab aus der Steh-Pose, damit die Figur in jeder Pose gleich groß bleibt; gezeichnet wird nur der sichtbare Teil */
        const steh = P.stehen?.[0], stehBild = steh && figurBild(steh[0]);
        const r = figurRahmen(bild, url, von), rs = stehBild ? figurRahmen(stehBild, steh[0], steh[2]) : r;
        const k = Math.min(52 / rs.h, 60 / rs.b) * (F.groesse || 1) * (z.riese ? GROSS / KLEIN : 1);   /* höchstens 52 hoch, 60 breit; Pilz = 2 Felder */
        const hoehe = r.h * k, breite = r.b * k;
        const fx = Math.round(z.x), fy = Math.round(z.y);
        g.save();
        if (z.unverwundbar && z.takt % 6 < 3) g.globalAlpha = 0.35;
        if (z.schutz) { g.strokeStyle = "rgba(255,105,180,.7)"; g.lineWidth = 2; g.beginPath(); g.ellipse(fx + 15, fy + z.h / 2 - 3, 22, z.h / 2 + 6, 0, 0, Math.PI * 2); g.stroke(); }
        g.translate(fx + 15, fy + z.h + 1);
        if (z.rutsch) g.rotate(-z.rutsch * 0.45);
        if ((z.blick || 1) < 0) g.scale(-1, 1);
        g.imageSmoothingEnabled = false;
        g.drawImage(bild, nr * sb + r.x, r.y, r.b, r.h, -breite / 2, -hoehe, breite, hoehe);
        g.restore();
        return true;
      }
      z.kamera = Math.max(0, Math.min(breite - B, z.x - B * 0.35));
      /* 8.0.169: jedes Bild beginnt sauber - bricht eines mittendrin ab (Bild fehlt, Grafikchip neu gestartet), bleibt sonst die
         Verschiebung der Kamera stehen, das nächste Bild sitzt versetzt und alles zieht Schlieren */
      let zeichenFehler = 0;
      const zeichneSicher = () => {
        g.setTransform(basis); g.globalAlpha = 1;
        try { zeichne(); } catch (e) {
          if (!zeichenFehler++) console.error("Franzi hüpft – Bild nicht gezeichnet:", e);
          g.reset?.();                                                   /* offene save() verwerfen (Stapel wächst sonst je Bild) */
        }
      };
      const steuer = takt(1000 / 30, logik, zeichneSicher);
      steuer.pausierbar = true;                              /* Joypad überall: Start-Knopf / P = Pause */
      api.testZustand?.({ z, federn, igel, blumen, samen, lauf, ebene, karte, blitze, funde });   /* 8.0.152: nur für Browser-Tests (Zustand ansehen) */
      const meinSpiel = spiel = {
        stopp: () => steuer.stopp(),
        taste(t) {
          /* 8.0.151: Controller (eingabe.py meldet F16 = hält ← →, F15 = losgelassen, F17 = A losgelassen): laufen nur,
             solange gedrückt; A kurz = kleiner Sprung. Fernbedienung und Tastatur: antippen = laufen/anhalten wie bisher. */
          if (t === "F16") { pad.haelt = true; pad.an = true; return true; }
          if (t === "F15") { if (pad.haelt) { pad.haelt = false; z.lauf = 0; } return true; }
          if (t === "F17") { if (z.vy < -6 && !z.amLeiter && !z.imWasser && !z.blase && !z.federFlug) z.vy = -6; return true; }
          if (t === "m" || t === "M" || t === "b") { blitzen(); return true; }        /* 8.0.155: Joypad Y / Tastatur: Blitz */
          if (t === " " && z.blitz) { blitzen(); return true; }                      /* Joypad X: Blitz (ohne Ladung: springen) */
          if (z.brett && (t === "ArrowRight" || t === "ArrowLeft" || t === "F16" || t === "F15")) return true;   /* 8.0.155: Skateboard lenkt man nicht */
          if (z.rutsch && (t === "ArrowRight" || t === "ArrowLeft" || t === "ArrowDown")) return true;   /* 8.0.152: beim Rutschen nicht lenken */
          if ((t === "ArrowRight" || t === "ArrowLeft") && pad.haelt) { z.lauf = t === "ArrowRight" ? 1 : -1; pad.zeit = performance.now(); return true; }
          if (t === "ArrowRight") { z.lauf = z.lauf < 0 ? 0 : 1; return true; }
          if (t === "ArrowLeft") { z.lauf = z.lauf > 0 ? 0 : -1; return true; }
          if (t === "ArrowUp" && anLeiter() && packeLeiter(-1)) return true;                       /* 8.0.133: klettern / anhalten */
          if (t === "ArrowDown" && (anLeiter() || ueberLeiter()) && packeLeiter(1)) return true;
          if (t === "ArrowDown" && z.amBoden && !z.amLeiter && hangZeichen(z.x + 15, z.y + z.h + 2)) {   /* 8.0.152: Hang hinunterrutschen */
            z.rutsch = hangZeichen(z.x + 15, z.y + z.h + 2) === "/" ? -1 : 1; z.lauf = 0; pad.haelt = false; z.blick = z.rutsch;
            ton("bewegen", { faktor: 0.7 }); return true;
          }
          if (t === "Enter" || t === " " || t === "ArrowUp") {
            if (z.blase) { z.blase = 1; return true; }                 /* 8.0.128: Sprung lässt die Blase platzen */
            if (z.amLeiter) { z.amLeiter = false; z.kletter = 0; z.vy = -11 * kraft(); ton("bewegen"); return true; }   /* von der Leiter abspringen */
            if (z.imWasser) { z.vy = -5.5; ton("bewegen", { faktor: 0.8, laut: 0.05 }); return true; }        /* paddeln */
            if (z.amBoden || (z.kante > 0 && z.vy >= 0)) { z.vy = -(z.brett ? BRETT_SPRUNG : SPRUNG) * kraft(); z.kante = 0; ton("bewegen"); if (z.rutsch) { z.rutsch = 0; z.lauf = 0; } }
            else if (z.doppel && !z.zweiter) { z.vy = -DOPPEL * kraft(); z.zweiter = true; ton("bewegen", { faktor: 1.4 }); staub(z.x + 15, z.y + z.h, hoch ? 10 : 5, "#cfe0ff"); }   /* 8.0.114: Doppelsprung (8.0.152: bis zum nächsten Fähnchen-Zurück) */
            return true;
          }
          if (t === "ArrowDown" && z.kanone && !schuesse.length) {    /* 8.0.128: Portalkanone */
            schuesse.push({ x: z.x + 15, y: z.y + 18, v: z.blick || 1, nr: z.naechstes, leben: 30 });
            z.naechstes = 1 - z.naechstes; ton("bewegen", { faktor: 1.6 });
            return true;
          }
          if (t === "ArrowDown" && blitzen()) return true;            /* 8.0.155: Fernbedienung: ↓ blitzt */
          return t === "ArrowDown";
        },
      };
    }

    if (test?.set) setsGeladen.finally(() => { if (!spiel) starte(0); });   /* 8.0.163: Test mit Kachel-Set wartet auf die Bilder-Liste */
    else if (test) starte(0); else menueZeigen();
    return {
      taste(t) {
        if (malen) return malen.taste(t);
        if (ende) return ende.taste(t);
        if (bau && !spiel) return bau.taste(t);
        if (t === "Escape" || t === "Backspace") { if (spiel) { if (probe) bauOeffnen(); else menueZeigen(); return true; } return false; }
        if (spiel) return spiel.taste(t);
        return auswahl ? auswahl.taste(t) : true;
      },
      schliesse() { spiel?.stopp(); bau?.stopp(); malen?.stopp(); },
    };
  },
};
