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
 */
import { el, stufe } from "../gemeinsam.js";
import { kopf, ton, takt, canvasScharf, konfetti, menue } from "./kern.js";

/* # Boden · = Block · * Stern · s Schnecke · f Fähnchen (Zwischenstand) · Z Ziel · Leerzeichen = Luft
   8.0.23: ^ Stacheln · ~ Wasser · Deko ohne Wirkung: t T Baum · r Stein · b Busch · z Zaun · p Schild */
const LEVEL = [
  { name: "🌳 Wiese", himmel: ["#8fd3ff", "#e6f7ff"], boden: "#5bbf6a", block: "#c98a4b", karte: [
    "                                                                ",
    "                                                                ",
    "            * *                    * * *                        ",
    "           =====      *           =======                       ",
    "    *  *             ===                         * *          Z ",
    "   ======    s   f            s         f    s  =====      s  # ",
    "###################   ##########   ###################   #######",
    "###################   ##########   ###################   #######"] },
  { name: "🌲 Wald", himmel: ["#9fd8ff", "#eaf8ff"], boden: "#5bbf6a", block: "#c98a4b", karte: [          /* 8.0.23 */
    "                                                                        ",
    "                     * * *                          * *                 ",
    "                    =======             * *        =====                ",
    "          * *                 =====    =====                  * *    Z  ",
    "   t     =====    T     b                          f    t    =====   #  ",
    "  r  b  p     s  f   ^^   z  r   s  t    b   ^^      r    s   T  b   #  ",
    "##############################~~~~##########################~~~#########",
    "##############################~~~~##########################~~~#########"] },
  { name: "🪨 Höhle", welt: "hoehle", himmel: ["#2b2140", "#54406e"], boden: "#7a6a8a", block: "#a08cb8", karte: [
    "################################################################",
    "                                                                ",
    "            * * *                    *   *            * * * *   ",
    "           =======      =====       =======          =======    ",
    "     *                          s               f             Z ",
    "    ===    s      f   ===   ========    s   ===     s    ===  # ",
    "#############  ########   ############ ####### ###############  ",
    "#############  ########   ############ ####### ###############  "] },
  { name: "☁️ Wolken", welt: "wolken", himmel: ["#ffb6d9", "#fff0f8"], boden: "#ffffff", block: "#ffd6ec", karte: [
    "                                                                ",
    "                            * *                    * * *        ",
    "                  * *      =====        *  *       =====    *Z  ",
    "         * *     =====              s  ======  f         =====  ",
    "        =====                   =====               ====        ",
    "   f                  f   ===                ===                ",
    "#######   ######   #####   #####   ####   #####   ####          ",
    "#######   ######   #####   #####   ####   #####   ####          "] },
];
const T = 40;                       /* Kachelgröße */
/* 8.0.23: Pixel-Grafiken (8.0.68: eigene der Eltern, privat oder mitgelieferte Beispiele) */
const PIX = {};
const PIX_NAMEN = ["gras", "erde", "block", "stacheln", "wasser-oben", "wasser", "baum", "baum2", "stein", "busch", "zaun", "schild", "huegel", "huegel2", "halm",
                   "gras-links", "gras-rechts", "steg", "steg-links", "steg-rechts"];        /* 8.0.106 */
/* 8.0.118: Bilder der eigenen Kacheln (einmal je Seite geladen) */
const EIGEN_PIX = {};
const eigenBild = (id) => {
  if (!EIGEN_PIX[id]) { const i = new Image(); i.src = `/api/huepfen/kachel?id=${encodeURIComponent(id)}&v=${LADE_STAND}`; EIGEN_PIX[id] = i; }
  return EIGEN_PIX[id].complete && EIGEN_PIX[id].naturalWidth ? EIGEN_PIX[id] : null;
};
const LADE_STAND = Date.now();
function pixLaden() {
  for (const n of PIX_NAMEN) { if (PIX[n]) continue; const i = new Image(); i.onload = () => { PIX[n] = i; }; i.src = `/bilder/spiele/huepfen/${n}.png`; }
}
/* 8.0.136: eigene Texturen der Eltern für alle übrigen Teile (Hintergrund, Ziel, Tür, Gegenstände, Gegner …) - nur die, die es
   wirklich gibt (Liste kommt mit /api/huepfen/sets); sonst zeichnet das Spiel wie bisher selbst */
const TEX = {};
function texLaden(namen) {
  for (const n of namen || []) { if (TEX[n]) continue; const i = new Image(); i.src = `/bilder/spiele/huepfen/${n}.png?v=${LADE_STAND}`; TEX[n] = i; }
}
const tex = (n) => (TEX[n]?.complete && TEX[n].naturalWidth ? TEX[n] : null);
const TEX_ZEICHEN = { "*": "stern", M: "muenze", h: "herz", k: "schluessel", W: "fluegel", G: "portalkanone", Q: "seifenblase", U: "magnet", P: "pilz",
                      f: "faehnchen", F: "faehnchen-an", Z: "ziel", H: "leiter", A: "schwimmwasser", V: "wind", E: "tor", L: "schalter", l: "schalter-an",
                      X: "ausgang", o: "portal-blau", O: "portal-orange", I: "eis", J: "feder", x: "broeckel", D: "tuer", "/": "hang-hoch", "\\": "hang-runter" };
/* 8.0.125: Kachel-Sets - je Set eigene Bilder je Rolle (gleiche Namen wie PIX, dazu Schrägen, Eis, Tür …, Hintergrund) */
const SET_PIX = {};
function setPix(set) {
  if (!SET_PIX[set.id]) {
    const p = SET_PIX[set.id] = {};
    for (const [rolle, url] of Object.entries(set.rollen || {})) { const i = new Image(); i.onload = () => { p[rolle] = i; }; i.src = url; }
  }
  return SET_PIX[set.id];
}
/* 8.0.127: austauschbare Spielfigur - Posen aus Bildstreifen oder Einzelbildern ([Adresse, Nummer, Bilder im Streifen]) */
const FIGUR_PIX = {};
const figurBild = (url) => {
  if (!FIGUR_PIX[url]) { const i = new Image(); i.src = url; FIGUR_PIX[url] = i; }
  return FIGUR_PIX[url].complete && FIGUR_PIX[url].naturalWidth ? FIGUR_PIX[url] : null;
};
const figurWahlLesen = () => { try { return localStorage.getItem("ff-huepfen-figur"); } catch (_) { return null; } };
const figurWahlMerken = (id) => { try { localStorage.setItem("ff-huepfen-figur", id); } catch (_) { /* ohne */ } };
const DEKO = { t: ["baum", "🌳"], T: ["baum2", "🌲"], r: ["stein", "🪨"], b: ["busch", "🌸"], z: ["zaun", "🪵"], p: ["schild", "🪧"] };

/** 8.0.139: Boden und Blöcke für Höhle (Stein mit Kristallen) und Wolken (weiche Wolken, rosa Kissen) - alles selbst gezeichnet */
function weltKacheln(art, L, kachel) {
  if (art === "hoehle") return {
    gras: kachel((e) => { e.fillStyle = L.boden; e.fillRect(0, 0, T, T);
      e.fillStyle = "rgba(255,255,255,.28)"; e.fillRect(0, 0, T, 4); e.fillStyle = "rgba(0,0,0,.18)"; e.fillRect(0, 4, T, 3);
      e.strokeStyle = "rgba(30,20,50,.35)"; e.lineWidth = 2; e.beginPath(); e.moveTo(6, 14); e.lineTo(14, 22); e.lineTo(11, 32);
      e.moveTo(26, 10); e.lineTo(30, 20); e.lineTo(36, 24); e.stroke();
      e.fillStyle = "#9ee8ff"; e.beginPath(); e.moveTo(20, 4); e.lineTo(23, -4 + 4); e.lineTo(26, 4); e.fill(); }),
    erde: kachel((e) => { e.fillStyle = L.boden; e.fillRect(0, 0, T, T); e.fillStyle = "rgba(0,0,0,.25)"; e.fillRect(0, 0, T, T);
      e.strokeStyle = "rgba(20,10,40,.35)"; e.lineWidth = 2;
      e.strokeRect(1, 1, T / 2 - 2, T / 2 - 2); e.strokeRect(T / 2 + 1, 1, T / 2 - 2, T / 2 - 2); e.strokeRect(T / 4, T / 2 + 1, T / 2, T / 2 - 2);
      e.fillStyle = "rgba(199,155,255,.5)"; e.fillRect(8, 26, 3, 3); }),
    block: kachel((e) => { e.fillStyle = L.block; e.beginPath(); e.roundRect(1, 1, T - 2, T - 2, 4); e.fill();
      e.fillStyle = "rgba(255,255,255,.3)"; e.beginPath(); e.moveTo(3, 3); e.lineTo(T - 3, 3); e.lineTo(T / 2, T / 2); e.fill();
      e.fillStyle = "rgba(0,0,0,.2)"; e.beginPath(); e.moveTo(3, T - 3); e.lineTo(T - 3, T - 3); e.lineTo(T / 2, T / 2); e.fill();
      e.strokeStyle = "rgba(40,20,70,.45)"; e.lineWidth = 2; e.strokeRect(2, 2, T - 4, T - 4); }),
  };
  return {
    gras: kachel((e) => { e.fillStyle = "#ffe3f1"; e.fillRect(0, 12, T, T - 12); e.fillStyle = L.boden;
      for (const [x, r] of [[6, 9], [18, 12], [31, 10], [40, 8]]) { e.beginPath(); e.arc(x, 14, r, 0, Math.PI * 2); e.fill(); }
      e.fillRect(0, 14, T, T - 18); e.fillStyle = "rgba(255,170,210,.35)"; e.fillRect(0, T - 6, T, 6); }),
    erde: kachel((e) => { e.fillStyle = L.boden; e.fillRect(0, 0, T, T); e.fillStyle = "rgba(255,170,210,.25)";
      for (const [x, y] of [[8, 10], [26, 18], [14, 30], [33, 34]]) { e.beginPath(); e.arc(x, y, 5, 0, Math.PI * 2); e.fill(); } }),
    block: kachel((e) => { e.fillStyle = L.block; e.beginPath(); e.roundRect(2, 4, T - 4, T - 8, 12); e.fill();
      e.strokeStyle = "rgba(200,90,150,.45)"; e.lineWidth = 2; e.stroke();
      e.fillStyle = "rgba(255,255,255,.6)"; e.beginPath(); e.ellipse(T / 2, 11, 11, 3, 0, 0, Math.PI * 2); e.fill();
      e.fillStyle = "rgba(200,90,150,.5)"; e.beginPath(); e.arc(T / 2, T / 2 + 2, 2.5, 0, Math.PI * 2); e.fill(); }),
  };
}

/** 6.9.17: Hintergrund-Ebenen und Kacheln einmal vorzeichnen (je Level) - je Bild nur drawImage */
function vorzeichnen(L, B, H, hoch) {
  const leinwand = (b, h) => { const c = document.createElement("canvas"); c.width = b; c.height = h; return [c, c.getContext("2d")]; };
  const [himmel, h1] = leinwand(B, H);
  const v = h1.createLinearGradient(0, 0, 0, H);
  v.addColorStop(0, L.himmel[0]); v.addColorStop(1, L.himmel[1]);
  h1.fillStyle = v; h1.fillRect(0, 0, B, H);
  const art = L.welt || "wiese";                              /* 8.0.139: Höhle und Wolken - eigene, selbst gezeichnete Welt */
  const ebene = (farbe, hoehe, wellen, extra) => {
    const [c, e] = leinwand(B, H);
    e.fillStyle = farbe; e.beginPath(); e.moveTo(0, H);
    for (let x = 0; x <= B; x += 10) e.lineTo(x, H * hoehe + Math.sin(x / B * Math.PI * 2 * wellen) * H * 0.06);
    e.lineTo(B, H); e.fill();
    extra?.(e);
    return c;
  };
  const wolke = (e, x, y, s, farbe) => { e.fillStyle = farbe; e.beginPath(); e.ellipse(x, y, 40 * s, 16 * s, 0, 0, Math.PI * 2);
    e.arc(x - 16 * s, y - 8 * s, 16 * s, 0, Math.PI * 2); e.arc(x + 12 * s, y - 12 * s, 20 * s, 0, Math.PI * 2); e.fill(); };
  let fern, nah, schweber;
  if (art === "hoehle") {
    fern = ebene("rgba(40,30,70,.7)", 0.7, 3, (e) => { e.fillStyle = "rgba(160,140,220,.35)";
      for (let i = 0; i < 9; i++) { const x = i * B / 9 + 20; e.beginPath(); e.moveTo(x, 0); e.lineTo(x + 14, 40 + (i % 3) * 30); e.lineTo(x + 28, 0); e.fill(); } });
    nah = ebene("rgba(70,50,110,.6)", 0.8, 2, (e) => { for (let i = 0; i < 6; i++) { e.fillStyle = i % 2 ? "#7fe0ff" : "#c79bff";
      const x = i * B / 6 + 40, y = H * 0.78; e.beginPath(); e.moveTo(x, y); e.lineTo(x + 8, y - 26); e.lineTo(x + 16, y); e.fill(); } });
    schweber = "#bfa8ff";
  } else if (art === "wolken") {
    fern = ebene("rgba(255,255,255,.55)", 0.75, 2, (e) => { for (let i = 0; i < 4; i++) wolke(e, i * B / 4 + 80, 70 + (i % 2) * 40, 1.4, "rgba(255,255,255,.7)"); });
    nah = ebene("rgba(255,220,240,.5)", 0.85, 3, (e) => { e.fillStyle = "rgba(255,240,250,.8)";
      e.fillRect(B * 0.6, H * 0.45, 60, H * 0.4); e.beginPath(); e.moveTo(B * 0.6 - 6, H * 0.45); e.lineTo(B * 0.6 + 30, H * 0.33); e.lineTo(B * 0.6 + 66, H * 0.45); e.fill(); });
    schweber = "#ffffff";
  } else {
    fern = ebene("#a9dcae", 0.62, 2, (e) => { for (let i = 0; i < 3; i++) wolke(e, i * B / 3 + 120, 60 + (i % 2) * 30, 1, "rgba(255,255,255,.9)"); });
    nah = ebene("#86c98f", 0.74, 3, (e) => { for (let i = 0; i < 7; i++) { const x = i * B / 7 + 30, y = H * 0.72;
      e.fillStyle = "#6b4a2f"; e.fillRect(x - 3, y - 10, 6, 22); e.fillStyle = "#4f9a5a"; e.beginPath(); e.arc(x, y - 18, 16, 0, Math.PI * 2); e.fill(); } });
    schweber = "#fff8c0";
  }
  const kachel = (zeichne) => { const [c, e] = leinwand(T, T); zeichne(e); return c; };
  if (art === "hoehle" || art === "wolken") return { himmel, fern, nah: hoch ? nah : null, schweber, ...weltKacheln(art, L, kachel) };
  const gras = kachel((e) => { e.fillStyle = L.boden; e.fillRect(0, 0, T, T); e.fillStyle = "rgba(0,0,0,.12)"; e.fillRect(0, 10, T, T - 10);
    e.fillStyle = "rgba(255,255,255,.35)"; e.fillRect(0, 0, T, 5);
    for (let i = 0; i < 5; i++) { e.fillStyle = "rgba(0,0,0,.1)"; e.fillRect(4 + i * 8, 16 + (i % 2) * 10, 3, 3); } });
  const erde = kachel((e) => { e.fillStyle = L.boden; e.fillRect(0, 0, T, T); e.fillStyle = "rgba(0,0,0,.2)"; e.fillRect(0, 0, T, T);
    for (let i = 0; i < 4; i++) { e.fillStyle = "rgba(0,0,0,.12)"; e.fillRect(6 + i * 9, 8 + (i % 3) * 9, 4, 4); } });
  const block = kachel((e) => { e.fillStyle = L.block; e.beginPath(); e.roundRect(1, 1, T - 2, T - 2, 5); e.fill();
    e.strokeStyle = "rgba(60,30,60,.35)"; e.lineWidth = 2; e.stroke();                     /* Rand: auch auf hellem Himmel gut zu sehen */
    e.fillStyle = "rgba(255,255,255,.35)"; e.fillRect(3, 3, T - 6, 5); e.fillStyle = "rgba(0,0,0,.15)"; e.fillRect(3, T - 7, T - 6, 4);
    e.fillStyle = "rgba(0,0,0,.2)"; for (const [x, y] of [[7, 13], [T - 10, 13], [7, T - 13], [T - 10, T - 13]]) e.fillRect(x, y, 3, 3); });
  return { himmel, fern, nah: hoch ? nah : null, schweber, gras, erde, block };
}

export default {
  symbol: "🦘",
  oeffne(box, api) {
    const { inhalt, punkte, hilfe } = kopf(box, "🦘 Franzi hüpft", "→ / ← laufen und anhalten · OK springen · STOP zurück");
    let spiel = null, auswahl = null;
    pixLaden();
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
        .map((x) => ({ name: "🎨 " + String(x.name || "Level").slice(0, 30), himmel: ["#8fd3ff", "#e6f7ff"], boden: "#5bbf6a", block: "#c98a4b", karte: x.karte, eigen: x.eigen || {}, set: x.set || "",
                       schluessel: x.datei || "", ziele: x.ziele || {}, weiter: x.weiter || "" }));   /* 8.0.128: Verknüpfungen */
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
          spielen: (l) => { probe = { name: "🧪 " + l.name, himmel: ["#8fd3ff", "#e6f7ff"], boden: "#5bbf6a", block: "#c98a4b", karte: l.karte, eigen: {} }; starte(probe); },
          fertig: () => { bau = null; hilfe.textContent = "→ / ← laufen und anhalten · OK springen · STOP zurück"; farbkartenLaden(); menueZeigen(); },
        });
      }).catch(() => { menueZeigen("⚠️ Der Baukasten lädt gerade nicht."); });
    }
    /* 8.0.125: Kachel-Sets und Zuordnung je Level (eingebaute: „eingebaut-<nr>“, sonst Vorlage des Levels) */
    let sets = [], levelInfo = {}, eigenePixNamen = [];
    (api.hole ? api.hole("/api/huepfen/sets") : fetch("/api/huepfen/sets").then((a) => a.json())).then((d) => {
      sets = Array.isArray(d.sets) ? d.sets : []; levelInfo = d.level_info || {};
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
    const testWelt = test && { name: "🧪 " + String(test.name || "Level").slice(0, 30), himmel: ["#8fd3ff", "#e6f7ff"], boden: "#5bbf6a", block: "#c98a4b", karte: test.karte, eigen: test.eigen || {} };
    const alleLevel = () => (test ? [testWelt] : LEVEL.map((l, i) => ({ ...l, schluessel: "eingebaut-" + i })).concat(farbkarten, eigene));
    const levelNr = (schluessel) => (schluessel ? alleLevel().findIndex((l) => l.schluessel === schluessel) : -1);   /* 8.0.128 */

    let menueStelle = 0;
    function menueZeigen(text = "Welche Welt?") {
      spiel?.stopp(); spiel = null;
      punkte.textContent = "";
      const spalte = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text }));
      inhalt.replaceChildren(spalte);
      const eintraege = alleLevel().map((l, i) => ({ text: l.name, aktion: () => starte(i) }));
      if (kindBaut) eintraege.push({ text: "🛠 Level bauen", aktion: () => bauOeffnen() });
      if (kindWaehlt) {
        const namen = [["", "🦘 Franzi"], ...figuren.map((f) => [f.id, "🧸 " + f.name])];
        const jetzt = namen.find(([id]) => id === figurId) || namen[0];
        eintraege.push({ text: "Figur: " + jetzt[1].slice(3), aktion: () => {
          const i = namen.findIndex(([id]) => id === figurId);
          figurId = namen[(i + 1) % namen.length][0]; figurWahlMerken(figurId); ton("bewegen");
          menueStelle = eintraege.length - 1;
          menueZeigen(text);
        } });
      }
      auswahl = menue(spalte, eintraege, menueStelle);
      menueStelle = 0;
    }

    function starte(nr) {
      auswahl = null;
      const L0 = typeof nr === "object" ? nr : alleLevel()[nr], laenge = Math.max(...L0.karte.map((z) => z.length));
      const set = test || typeof nr === "object" ? null : setFuer(L0, nr);                                   /* 8.0.125 */
      const L = set ? { ...L0, himmel: set.himmel || L0.himmel } : L0;
      /* 8.0.139: Höhle und Wolken nehmen nur Bilder, die die Eltern wirklich hochgeladen haben - nie die grünen Beispiele */
      const P = set ? setPix(set) : L0.welt ? Object.fromEntries(eigenePixNamen.filter((n) => PIX[n]).map((n) => [n, PIX[n]])) : PIX;
      const karte = L.karte.map((z) => [...z.padEnd(laenge, " ")]);
      /* 8.0.118: eigene Kacheln - im Spiel gilt das Zeichen ihrer Art, gezeichnet wird ihr Bild (bildKarte) */
      const eigen = L.eigen || {};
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
      const hoch = stufe() === "hoch";
      const bilder = vorzeichnen(L, B, H, hoch);
      const teilchen = [];
      const staub = (x, y, n, farbe) => { for (let i = 0; i < n; i++) teilchen.push({ x, y, vx: (Math.random() - 0.5) * 4, vy: -Math.random() * 3, leben: 16 + Math.random() * 10, farbe }); };
      const breite = karte[0].length * T;
      const schnecken = [], bienen = [], froesche = [], fahrer = [];
      karte.forEach((zeile, y) => zeile.forEach((c, x) => {
        const bild = "sBg".includes(c) && c !== " " ? bildKarte[y][x]?.id : null;   /* Gegner tragen ihr Bild selbst */
        if (bild) bildKarte[y][x] = null;
        if (c === "s") { schnecken.push({ x: x * T + 4, y: y * T + T - 22, v: -1.2, platt: 0, bild }); zeile[x] = " "; }
        else if (c === "B") { bienen.push({ x: x * T + 6, y0: y * T + 6, y: y * T + 6, t: x * 7, platt: 0, bild }); zeile[x] = " "; }     /* 8.0.106 */
        else if (c === "g") { froesche.push({ x: x * T + 4, y: y * T + T - 24, vy: 0, warte: 30 + (x % 4) * 15, v: -1, platt: 0, bild }); zeile[x] = " "; }
        else if (c === "m") { fahrer.push({ x: x * T, y: y * T, x0: x * T, v: 1.5 }); zeile[x] = " "; }
      }));
      /* 8.0.106: "-" (Steg) trägt nur von oben (siehe Landen) - für Wände und Köpfe zählt er nicht */
      const fest = (x, y) => "#=IJxDE".includes(karte[Math.floor(y / T)]?.[Math.floor(x / T)] ?? " ");
      const feld = (x, y) => karte[Math.floor(y / T)]?.[Math.floor(x / T)] ?? " ";
      /* 8.0.133: Leiter (H), Schwimm-Wasser (A), Wind (V) - gemessen in der Mitte der Figur */
      const mitteFeld = (oy) => feld(z.x + 15, z.y + oy);
      const leiterSpalte = (oy) => {                               /* großzügig: Mitte oder eine Seite der Figur reicht */
        for (const ox of [15, 6, 24]) if (feld(z.x + ox, z.y + oy) === "H") return Math.floor((z.x + ox) / T);
        return -1;
      };
      const anLeiter = () => leiterSpalte(12) >= 0 || leiterSpalte(34) >= 0;
      const ueberLeiter = () => leiterSpalte(38) >= 0;
      function packeLeiter(richtung) {                              /* an die Leiter: mittig hinstellen, Laufen aus */
        const kx = [12, 34, 38].map(leiterSpalte).find((k) => k >= 0);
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
      karte.forEach((zeile, y) => zeile.forEach((c, x) => { if (c === "S") { startPos = { x: x * T + 5, y: y * T + T - 36 }; zeile[x] = " "; } }));
      const z = { x: startPos.x, y: startPos.y, vx: 0, vy: 0, lauf: 0, amBoden: false, sterne: 0, start: { ...startPos }, kamera: 0, takt: 0, aus: false };
      const alles = karte.map((zl) => zl.join("")).join("");                 /* 8.0.118: nach dem Ersetzen - eigene Sterne zählen mit */
      const alleSterne = alles.split("*").length - 1 + (alles.split("M").length - 1) * 5;
      const zeigePunkte = () => { punkte.textContent = `⭐ ${z.sterne} / ${alleSterne}` + (z.schutz ? "  ❤️" : "") + (z.schluessel ? `  🔑×${z.schluessel}` : "") + (z.doppel ? "  🪽" : "") + (z.kanone ? "  🔫" : "") + (z.magnet ? "  🧲" : "") + (z.riese ? "  🍄" : ""); };
      zeigePunkte();
      z.schluessel = 0; z.schutz = false; z.unverwundbar = 0;
      /* 8.0.128: neue Gegenstände - Portalkanone (G, ↓ schießt), feste Portale o/O, Seifenblase Q, Magnet U, Riesenpilz P,
         Schalter L öffnet alle Tore E, Ausgang X führt in ein anderes Level */
      z.kanone = false; z.portale = [null, null]; z.naechstes = 0; z.blase = 0; z.magnet = 0; z.riese = 0;
      const festePortale = { o: null, O: null };
      karte.forEach((zeile, y) => zeile.forEach((c, x) => { if ((c === "o" || c === "O") && !festePortale[c]) festePortale[c] = { x, y }; }));
      const schuesse = [];
      const ziele = L.ziele || {};
      /* 8.0.106: das Herz schützt einmal vor Stacheln, Wasser und Gegnern (kurz blinken statt zurück) */
      function getroffen() {
        if (z.unverwundbar || z.riese) return;
        if (z.schutz) { z.schutz = false; z.unverwundbar = 45; z.vy = -8; ton("fehler"); zeigePunkte(); return; }
        zurueck();
      }
      function zurueck() { z.x = z.start.x; z.y = z.start.y; z.vx = 0; z.vy = 0; z.lauf = 0; z.unverwundbar = 20; z.amLeiter = false; z.kletter = 0; ton("fehler"); }
      function logik() {
        z.takt++;
        const aufEis = z.amBoden && (feld(z.x + 6, z.y + 38) === "I" || feld(z.x + 24, z.y + 38) === "I");   /* 8.0.106: Eis rutscht */
        z.vx = aufEis ? z.vx * 0.94 + z.lauf * 4.2 * 0.06 : z.lauf * 4.2;
        if (z.traeger) z.x += z.traeger.v;                           /* fahrende Plattform nimmt mit */
        const leiter = anLeiter(), wasser = mitteFeld(20) === "A", wind = mitteFeld(20) === "V" || mitteFeld(34) === "V";
        if (z.amLeiter && !leiter && !ueberLeiter()) { z.amLeiter = false; z.kletter = 0; }
        z.imWasser = wasser;
        if (z.amLeiter) { z.vy = z.kletter * 3.5; z.zweiter = false; }                 /* 8.0.133: klettern */
        else if (wasser) { z.vy = Math.min(2.5, z.vy + 0.25); z.vx *= 0.65; z.zweiter = false; }   /* 8.0.133: schwimmen */
        else z.vy = z.blase ? Math.max(-3, z.vy - 0.4) : Math.min(14, z.vy + 0.8);      /* 8.0.128: Seifenblase trägt nach oben */
        if (wind && !z.amLeiter) z.vy = Math.max(-6.5, z.vy - 1.5);                    /* 8.0.133: Wind trägt nach oben */
        if (wasser && z.takt % 20 === 0) staub(z.x + 15, z.y + 4, 2, "#d8f4ff");
        if (z.blase && --z.blase === 0) { staub(z.x + 15, z.y + 10, 12, "#d8f4ff"); ton("bewegen", { faktor: 1.8 }); }
        /* waagrecht */
        const nx = z.x + z.vx;
        /* an einer Wand bleibt sie stehen, will aber weiter - ein Sprung reicht, dann läuft sie weiter (Fernbedienung) */
        const vorn = nx + (z.vx > 0 ? 28 : 2), kopfFrei = !fest(vorn, z.y + 4), fussFrei = !fest(vorn, z.y + 34);
        if (kopfFrei && fussFrei) z.x = nx;
        else if (kopfFrei && z.amBoden && hang(z.x + 15, z.y + 37) !== null) {     /* 8.0.118: am Ende einer Schräge eine kleine Stufe hinauf */
          const oberkante = Math.floor((z.y + 34) / T) * T;
          if (z.y + 36 - oberkante <= 20 && !fest(vorn, oberkante - 32)) { z.y = oberkante - 36; z.x = nx; }
        }
        z.x = Math.max(0, Math.min(breite - 30, z.x));
        /* senkrecht */
        const ny = z.y + z.vy;
        const warAmBodenVorher = z.amBoden;
        z.amBoden = false;
        z.traeger = null;
        const oben = Math.floor((ny + 36) / T) * T;                  /* Oberkante der Kachel unter den Füßen */
        const steg = (x) => (feld(x, ny + 36) === "-" || (feld(x, ny + 36) === "H" && feld(x, ny + 36 - T) !== "H" && !z.amLeiter))   /* 8.0.133: oben auf der Leiter steht man */
          && z.y + 36 <= oben + 1;
        const traeger = z.vy >= 0 && fahrer.find((p) => z.x + 26 > p.x && z.x + 4 < p.x + T && z.y + 36 <= p.y + 2 && ny + 36 >= p.y);
        const warAmBoden = warAmBodenVorher;
        const hangY = z.vy >= 0 ? hang(z.x + 15, ny + 36) : null;
        if (traeger) { z.y = traeger.y - 36; z.vy = 0; z.amBoden = true; z.traeger = traeger; z.zweiter = false; }
        else if (hangY !== null && ny + 36 >= hangY - (warAmBoden ? 10 : 0) && z.y + 36 <= hangY + 14) {   /* 8.0.118: auf der Schräge */
          z.y = hangY - 36; z.vy = 0; z.amBoden = true; z.zweiter = false;
        }
        else if (z.vy > 0 && (fest(z.x + 4, ny + 36) || fest(z.x + 26, ny + 36) || steg(z.x + 4) || steg(z.x + 26))) {
          if (z.vy > 6) { z.stauch = 6; staub(z.x + 15, oben, hoch ? 10 : 5, "rgba(255,255,255,.8)"); }
          z.y = oben - 36; z.vy = 0; z.amBoden = true; z.zweiter = false;
          for (const fx of [z.x + 4, z.x + 26]) {                    /* 8.0.106: Feder und Bröckelblock */
            const kx = Math.floor(fx / T), ky = Math.floor((oben + 2) / T), c = karte[ky]?.[kx];
            if (c === "J") { z.vy = -19; z.amBoden = false; z.stauch = 8; ton("punkt", { faktor: 1.5 }); }
            if (c === "x" && !broeckel.has(kx + "," + ky)) broeckel.set(kx + "," + ky, 18);
          }
        }
        else if (z.vy < 0 && (fest(z.x + 4, ny) || fest(z.x + 26, ny))) { z.vy = 0; }
        else z.y = ny;
        if (z.imWasser && z.y + 40 > H) { z.y = H - 40; z.vy = Math.min(0, z.vy); }   /* 8.0.134: Schwimm-Wasser bis zum Rand hat einen Grund */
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
        for (const [ox, oy] of [[6, 34], [24, 34], [15, 20]]) {
          const c = karte[Math.floor((z.y + oy) / T)]?.[Math.floor((z.x + ox) / T)];
          if ((c === "^" || c === "~") && !z.unverwundbar && !(z.riese && c === "^")) { staub(z.x + 15, z.y + 30, 8, c === "~" ? "#7fd0ff" : "#ffffff"); getroffen(); return; }
        }
        /* Sterne, Fähnchen, Ziel: jede Berührung zählt (alle Felder, die Franzi gerade berührt) */
        let ziel = false, ausgang = "";
        for (const [ox, oy] of [[3, 3], [27, 3], [3, 33], [27, 33], [15, 18]]) {
          const kx = Math.floor((z.x + ox) / T), ky = Math.floor((z.y + oy) / T), c = karte[ky]?.[kx];
          if (c === "*") { karte[ky][kx] = " "; z.sterne++; ton("punkt", { faktor: 1 + z.sterne * 0.04 }); zeigePunkte(); staub(kx * T + T / 2, ky * T + T / 2, hoch ? 14 : 7, "#ffd34d"); }
          if (c === "f") { z.start = { x: kx * T, y: ky * T }; karte[ky][kx] = "F"; ton("ok"); }
          if (c === "Z") ziel = true;
          if (c === "M") { karte[ky][kx] = " "; z.sterne += 5; ton("punkt", { faktor: 1.6 }); zeigePunkte(); staub(kx * T + T / 2, ky * T + T / 2, hoch ? 20 : 10, "#ffe88a"); }
          if (c === "h") { karte[ky][kx] = " "; z.schutz = true; ton("ok"); staub(kx * T + T / 2, ky * T + T / 2, 10, "#ff69b4"); zeigePunkte(); }
          if (c === "k") { karte[ky][kx] = " "; z.schluessel++; ton("ok"); zeigePunkte(); }
          if (c === "G") { karte[ky][kx] = " "; z.kanone = true; ton("sieg"); zeigePunkte(); hilfe.textContent = "🔫 Portalkanone: ↓ schießt ein Portal (blau, dann orange) – lauf hinein!"; }
          if (c === "Q") { karte[ky][kx] = " "; z.blase = 75; z.vy = -2; ton("ok"); }
          if (c === "U") { karte[ky][kx] = " "; z.magnet = 300; ton("ok"); zeigePunkte(); }
          if (c === "P") { karte[ky][kx] = " "; z.riese = 300; ton("sieg"); zeigePunkte(); staub(kx * T + T / 2, ky * T + T / 2, hoch ? 18 : 9, "#ff6b6b"); }
          if (c === "L") {                                          /* Schalter: alle Tore auf */
            karte[ky][kx] = "l"; ton("sieg");
            karte.forEach((zl, yy) => zl.forEach((cc, xx) => { if (cc === "E") { zl[xx] = " "; staub(xx * T + T / 2, yy * T + T / 2, hoch ? 6 : 3, "#9aa3b5"); } }));
          }
          if (c === "X" && !z.aus) { ausgang = ziele[kx + "," + ky] || "-"; }
          if (c === "W") { karte[ky][kx] = " "; z.doppel = true; ton("sieg"); staub(kx * T + T / 2, ky * T + T / 2, hoch ? 18 : 9, "#9cc4ff"); zeigePunkte(); }   /* 8.0.114 */
        }
        /* 8.0.106: Tür geht auf, wenn Franzi mit Schlüssel davorsteht */
        if (z.schluessel) for (const [ox, oy] of [[-4, 18], [34, 18], [15, -4], [15, 40]]) {
          const kx = Math.floor((z.x + ox) / T), ky = Math.floor((z.y + oy) / T);
          if (karte[ky]?.[kx] === "D") {                            /* die ganze Tür (übereinander liegende Felder) geht auf */
            for (let yy = ky; karte[yy]?.[kx] === "D"; yy--) karte[yy][kx] = " ";
            for (let yy = ky + 1; karte[yy]?.[kx] === "D"; yy++) karte[yy][kx] = " ";
            z.schluessel--; zeigePunkte(); ton("sieg"); staub(kx * T + T / 2, ky * T + T / 2, 12, "#c98ac9"); break; }
        }
        if ((ziel || ausgang) && !z.aus) {
          z.aus = true; ton("sieg");
          const weiter = levelNr(ausgang && ausgang !== "-" ? ausgang : L.weiter);    /* 8.0.128: verknüpftes Level */
          if (weiter >= 0) { staub(z.x + 15, z.y + 18, hoch ? 24 : 12, "#c9a0ff"); setTimeout(() => starte(weiter), 700); return; }
          konfetti(box);
          if (probe) { setTimeout(() => bauOeffnen(`🏁 Geschafft – ${z.sterne} von ${alleSterne} Sternen! Weiterbauen oder 💾 speichern.`), 900); return; }
          setTimeout(() => menueZeigen(`🏁 Geschafft – ${z.sterne} von ${alleSterne} Sternen! Noch eine Welt?`), 900);
          return;
        }
        /* 8.0.128: Magnet zieht Sterne und Münzen in der Nähe an (3 Felder) */
        if (z.magnet) {
          z.magnet--; if (!z.magnet) zeigePunkte();
          if (z.takt % 3 === 0) {
            const cx = Math.floor((z.x + 15) / T), cy = Math.floor((z.y + 18) / T);
            for (let yy = cy - 3; yy <= cy + 3; yy++) for (let xx = cx - 3; xx <= cx + 3; xx++) {
              const c = karte[yy]?.[xx];
              if (c === "*" || c === "M") { karte[yy][xx] = " "; z.sterne += c === "M" ? 5 : 1; ton("punkt", { faktor: 1.3 }); zeigePunkte();
                teilchen.push({ x: xx * T + T / 2, y: yy * T + T / 2, vx: (z.x + 15 - xx * T - T / 2) / 8, vy: (z.y + 18 - yy * T - T / 2) / 8 - 1, leben: 8, farbe: "#ffd34d" }); }
            }
          }
        }
        if (z.riese && --z.riese === 0) { zeigePunkte(); ton("bewegen"); }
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
          const cx = Math.floor((z.x + 15) / T), cy = Math.floor((z.y + 20) / T), feldJetzt = cx + "," + cy;
          if (feldJetzt !== z.portalFeld) {
            z.portalFeld = feldJetzt;
            for (const [a, b] of [[z.portale[0], z.portale[1]], [festePortale.o, festePortale.O]]) {
              if (!a || !b) continue;
              const ziel_ = a.x === cx && a.y === cy ? b : b.x === cx && b.y === cy ? a : null;
              if (ziel_) { z.x = ziel_.x * T + 5; z.y = ziel_.y * T + T - 38; z.portalFeld = ziel_.x + "," + ziel_.y; ton("bewegen", { faktor: 0.7 });
                staub(z.x + 15, z.y + 18, hoch ? 16 : 8, "#c9a0ff"); break; }
            }
          }
        }
        /* Schnecken */
        for (const s of schnecken) {
          if (s.platt) { s.platt--; continue; }
          const vor = s.x + (s.v < 0 ? -2 : 34);
          if (fest(vor, s.y + 10) || !fest(vor, s.y + 30)) s.v *= -1;
          s.x += s.v;
          if (Math.abs(s.x + 16 - (z.x + 15)) < 26 && Math.abs(s.y + 11 - (z.y + 18)) < 26) {
            if (z.riese || (z.vy > 0 && z.y + 36 < s.y + 14)) { s.platt = 99999; if (!z.riese) z.vy = -9; ton("punkt"); }   /* 8.0.128: Riese walzt alles platt */
            else getroffen();
          }
        }
        /* 8.0.106: Bienen fliegen auf und ab, Frösche hüpfen - beide von oben besiegbar */
        const trifft = (g, b, h) => Math.abs(g.x + b / 2 - (z.x + 15)) < b / 2 + 12 && Math.abs(g.y + h / 2 - (z.y + 18)) < h / 2 + 14;
        const stampf = (g) => z.riese || (z.vy > 0 && z.y + 36 < g.y + 14);
        for (const b of bienen) {
          if (b.platt) continue;
          b.t++; b.y = b.y0 + Math.sin(b.t * 0.06) * T * 1.2;
          if (trifft(b, 28, 24)) { if (stampf(b)) { b.platt = 1; z.vy = -9; ton("punkt"); } else getroffen(); }
        }
        for (const f of froesche) {
          if (f.platt) continue;
          f.vy = Math.min(12, f.vy + 0.7); const ny2 = f.y + f.vy;
          if (f.vy > 0 && fest(f.x + 14, ny2 + 24)) { f.y = Math.floor((ny2 + 24) / T) * T - 24; f.vy = 0;
            if (--f.warte <= 0) { f.vy = -10; f.warte = 70; if (fest(f.x + (f.v < 0 ? -6 : 34), f.y + 10)) f.v *= -1; } }
          else { f.y = ny2; if (f.vy) { const nx2 = f.x + f.v * 1.6; if (!fest(nx2 + (f.v < 0 ? 0 : 28), f.y + 12)) f.x = nx2; else f.v *= -1; } }
          if (f.y > H) f.platt = 1;
          if (trifft(f, 28, 24)) { if (stampf(f)) { f.platt = 1; z.vy = -9; ton("punkt"); } else getroffen(); }
        }
        z.kamera = Math.max(0, Math.min(breite - B, z.x - B * 0.35));
        if (z.lauf) z.blick = z.lauf;
        if (z.stauch) z.stauch--;
        for (const t of teilchen) { t.x += t.vx; t.y += t.vy; t.vy += 0.2; t.leben--; }
        for (let i = teilchen.length - 1; i >= 0; i--) if (teilchen[i].leben <= 0) teilchen.splice(i, 1);
      }
      /* 8.0.118: Bild eines eigenen Gegners (schaut in Laufrichtung - gezeichnet wird nach links schauend) */
      function portalZeichnen(px, py, farbe) {                     /* 8.0.128 */
        const pb = tex(farbe === "#3da5ff" ? "portal-blau" : "portal-orange");
        if (pb) { g.drawImage(pb, px, py, T, T); return; }          /* 8.0.136 */
        const w = 1 + Math.sin(z.takt * 0.15) * 0.08;
        g.save(); g.translate(px + T / 2, py + T / 2); g.scale(w, 1);
        g.fillStyle = farbe; g.globalAlpha = 0.35; g.beginPath(); g.ellipse(0, 0, T / 2, T * 0.62, 0, 0, Math.PI * 2); g.fill();
        g.globalAlpha = 1; g.strokeStyle = farbe; g.lineWidth = 4; g.beginPath(); g.ellipse(0, 0, T / 2 - 4, T * 0.56, 0, 0, Math.PI * 2); g.stroke();
        g.restore();
      }
      function gegnerBild(bild, x, y, rechts) {
        if (!rechts) { g.drawImage(bild, x, y, T, T); return; }
        g.save(); g.translate(x + T, y); g.scale(-1, 1); g.drawImage(bild, 0, 0, T, T); g.restore();
      }
      function zeichne() {
        /* Hintergrund: Himmel fest, Ebenen ziehen langsamer als das Spielfeld (Parallax) */
        const pix = Boolean(P.gras);
        const hg = !set && tex("hintergrund");                         /* 8.0.136: eigener Hintergrund (Set-Hintergründe gehen vor) */
        if (hg) {
          const w = Math.round(hg.width * (H / hg.height)), x0 = -((z.kamera * 0.08) % w);
          g.imageSmoothingEnabled = true;
          for (let x = x0; x < B; x += w) g.drawImage(hg, x, 0, w, H);
        } else g.drawImage(bilder.himmel, 0, 0, B, H);
        g.imageSmoothingEnabled = !pix;                                   /* Pixel-Grafik scharf */
        if (pix && P.huegel && !hg) {                                   /* blaue Hügel weit hinten (Parallax) */
          const w = P.huegel.width * 3, h = P.huegel.height * 3, x0 = -((z.kamera * 0.15) % (w * 2));
          for (let x = x0; x < B; x += w * 2) { g.drawImage(P.huegel, x, H - T * 2 - h + 12, w, h); if (P.huegel2) g.drawImage(P.huegel2, x + w, H - T * 2 - h * 0.8 + 12, w * 0.8, h * 0.8); }
        }
        const ebene = (bild, faktor) => { const x = -((z.kamera * faktor) % bild.width); g.drawImage(bild, x, 0); g.drawImage(bild, x + bild.width, 0); };
        /* 8.0.125: Hintergrund-Bilder des Sets (ganz hinten → vorn) statt der gemalten Ebenen; sparsam nur das hinterste */
        const hinten = ["hinten-1", "hinten-2", "hinten-3"].filter((r) => P[r]);
        if (hinten.length) {
          (hoch ? hinten : hinten.slice(0, 1)).forEach((r, i) => {
            const bild = P[r], h = H, w = Math.round(bild.width * (h / bild.height)), f = [0.05, 0.15, 0.3][i];
            const x0 = -((z.kamera * f) % w);
            for (let x = x0; x < B; x += w) g.drawImage(bild, x, 0, w, h);
          });
        } else if (!hg) ebene(bilder.fern, 0.2);
        if (hoch && !hinten.length && !hg) {
          ebene(bilder.nah, 0.45);
          g.fillStyle = bilder.schweber;
          for (let i = 0; i < 24; i++) {
            const x = ((i * 157 + z.takt * (0.4 + (i % 3) * 0.2) - z.kamera * 0.6) % B + B) % B, y = (i * 53) % (H - 80) + Math.sin(z.takt * 0.03 + i) * 8;
            g.globalAlpha = 0.35 + (i % 4) * 0.12; g.beginPath(); g.arc(x, y, 2 + (i % 3), 0, Math.PI * 2); g.fill();
          }
          g.globalAlpha = 1;
        }
        g.save(); g.translate(-Math.round(z.kamera), 0);
        const von = Math.floor(z.kamera / T), bis = Math.min(karte[0].length, von + Math.ceil(B / T) + 1);
        g.textAlign = "center"; g.textBaseline = "middle"; g.font = `${T - 8}px "FF Emoji", sans-serif`;
        /* 8.0.23: Deko zuerst (steht hinter Sternen und Blöcken, auf dem Boden darunter) - etwas weiter links/rechts mitnehmen */
        for (let y = 0; y < karte.length; y++) {
          for (let x = Math.max(0, von - 2); x < Math.min(karte[0].length, bis + 2); x++) {
            const c = karte[y][x];
            if (!DEKO[c]) continue;
            const px = x * T, py = y * T, bildD = pix && P[DEKO[c][0]];
            if (bildD) { const f = 2.2, w = bildD.width * f, h = bildD.height * f; g.drawImage(bildD, px + T / 2 - w / 2, py + T - h, w, h); }
            else { g.fillStyle = "#000"; g.fillText(DEKO[c][1], px + T / 2, py + T / 2 + 4); }
          }
        }
        for (let y = 0; y < karte.length; y++) {
          for (let x = von; x < bis; x++) {
            const c = karte[y][x], px = x * T, py = y * T;
            const ek = bildKarte[y][x], eb = ek && (c === ek.wie || (ek.wie === "f" && c === "F")) ? eigenBild(ek.id) : null;   /* 8.0.118 */
            if (eb) { g.drawImage(eb, px, py + ("*MhW".includes(c) ? Math.sin(z.takt * 0.12 + x) * 3 : 0), T, T); continue; }
            const rolleBild = { "/": "hang-hoch", "\\": "hang-runter", I: "eis", x: "broeckel", D: "tuer", J: "feder" }[c];   /* 8.0.125: Set-Bilder */
            const tb = TEX_ZEICHEN[c] && !(rolleBild && P[rolleBild]) ? tex(TEX_ZEICHEN[c]) : null;     /* 8.0.136: eigene Textur der Eltern */
            if (tb) {
              const wackel = c === "x" ? Math.sin((broeckel.get(x + "," + y) || 0) * 2) * 2 : 0;
              const hops = "*MhWGQU".includes(c) ? Math.sin(z.takt * 0.12 + x) * 3 : 0;
              g.drawImage(tb, px + wackel, py + hops, T, T); continue;
            }
            if (rolleBild && P[rolleBild]) {
              const w = c === "x" ? Math.sin((broeckel.get(x + "," + y) || 0) * 2) * 2 : 0;
              g.drawImage(P[rolleBild], px + w, py, T, T); continue;
            }
            if (c === "/" || c === "\\") {                                /* 8.0.118: Schräge ohne eigenes Bild */
              g.fillStyle = L.boden || "#5bbf6a"; g.beginPath();
              if (c === "/") { g.moveTo(px, py + T); g.lineTo(px + T, py); g.lineTo(px + T, py + T); } else { g.moveTo(px, py); g.lineTo(px + T, py + T); g.lineTo(px, py + T); }
              g.fill(); continue;
            }
            if (c === "#") {
              /* 8.0.106: Grasränder links/rechts (Tiles), sonst wie bisher */
              const innen = karte[y - 1]?.[x] === "#", li = x > 0 && !"#=IJxDE".includes(karte[y][x - 1]), re = x < karte[y].length - 1 && !"#=IJxDE".includes(karte[y][x + 1]);
              const rand = !innen && pix && (li && P["gras-links"] ? P["gras-links"] : re && P["gras-rechts"] ? P["gras-rechts"] : null);
              g.drawImage(rand || (pix ? (innen ? P.erde : P.gras) : (innen ? bilder.erde : bilder.gras)), px, py, T, T);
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
            else if (c === "J") {                                          /* Sprungfeder */
              g.strokeStyle = "#8a93a6"; g.lineWidth = 3; g.beginPath();
              for (let i = 0; i <= 4; i++) g.lineTo(px + (i % 2 ? 10 : T - 10), py + T - 4 - i * 6);
              g.stroke(); g.fillStyle = "#2e9e4a"; g.beginPath(); g.roundRect(px + 4, py + 8, T - 8, 7, 3); g.fill();
              g.fillStyle = "#555"; g.fillRect(px + 6, py + T - 5, T - 12, 5);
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
            else if (c === "=") g.drawImage(pix && P.block ? P.block : bilder.block, px, py, T, T);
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
          const sb = (sn.bild && eigenBild(sn.bild)) || tex("schnecke");   /* 8.0.118: eigener Gegner, 8.0.136: Textur */
          if (sb) { gegnerBild(sb, sn.x - 3, sn.y + 22 - T, sn.v > 0); continue; }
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
          if (tex("plattform")) { g.drawImage(tex("plattform"), p.x, p.y, T, T); continue; }   /* 8.0.136 */
          g.fillStyle = "#3b5bdb"; g.beginPath(); g.roundRect(p.x, p.y, T, 14, 5); g.fill();
          g.fillStyle = "rgba(255,255,255,.4)"; g.fillRect(p.x + 4, p.y + 3, T - 8, 3);
        }
        g.font = `${T - 10}px "FF Emoji", sans-serif`; g.fillStyle = "#000";
        for (const b of bienen) if (!b.platt) { const bb = (b.bild && eigenBild(b.bild)) || tex("biene"); if (bb) gegnerBild(bb, b.x - 6, b.y - 8, false); else g.fillText("🐝", b.x + 14, b.y + 12); }
        for (const f of froesche) if (!f.platt) { const fb = (f.bild && eigenBild(f.bild)) || tex("frosch"); if (fb) gegnerBild(fb, f.x - 6, f.y + 24 - T, f.v > 0); else g.fillText("🐸", f.x + 14, f.y + 12 - (f.vy < 0 ? 2 : 0)); }
        for (const t of teilchen) { g.globalAlpha = Math.max(0, t.leben / 26); g.fillStyle = t.farbe; g.fillRect(t.x - 2, t.y - 2, 4, 4); }
        g.globalAlpha = 1;
        /* 8.0.128: geschossene Portale, Schüsse, Seifenblase */
        z.portale.forEach((p, i) => { if (p) portalZeichnen(p.x * T, p.y * T, i ? "#ff9b3d" : "#3da5ff"); });
        for (const sch of schuesse) { g.fillStyle = sch.nr ? "#ff9b3d" : "#3da5ff"; g.beginPath(); g.arc(sch.x, sch.y, 6, 0, Math.PI * 2); g.fill(); }
        if (z.blase) { g.strokeStyle = "rgba(160,220,255,.9)"; g.fillStyle = "rgba(200,240,255,.25)"; g.lineWidth = 2;
          g.beginPath(); g.arc(Math.round(z.x) + 15, Math.round(z.y) + 16, 30, 0, Math.PI * 2); g.fill(); g.stroke(); }
        if (z.riese && (z.riese > 60 || z.takt % 6 < 3)) { g.fillStyle = `hsla(${(z.takt * 12) % 360},90%,60%,.35)`; g.beginPath();
          g.ellipse(Math.round(z.x) + 15, Math.round(z.y) + 16, 26, 30, 0, 0, Math.PI * 2); g.fill(); }
        /* 8.0.127: eigene Figur der Eltern - Pose nach Zustand, Bild unten mittig an den Füßen, gespiegelt nach links */
        const F = figur();
        if (F && figurZeichnen(F)) { g.restore(); return; }
        /* Franzi: Fernseher-Körper, Antennen, Beine, Gesicht in Blickrichtung; staucht beim Landen */
        const fx = Math.round(z.x), fy = Math.round(z.y), bein = z.amBoden && z.lauf ? Math.sin(z.takt * 0.7) * 4 : 0;
        const st = z.stauch ? 1 - z.stauch * 0.03 : 1, blick = z.blick || 1, gross = z.riese ? 1.35 : 1;   /* 8.0.128: Riesenpilz */
        g.save(); g.translate(fx + 15, fy + 36); g.scale((2 - st) * gross, st * gross); g.translate(-15, -36);
        if (z.unverwundbar && z.takt % 6 < 3) g.globalAlpha = 0.35;                /* 8.0.106: blinkt nach einem Treffer */
        if (z.doppel) { g.fillStyle = "#e8f1ff"; for (const sx of [-1, 1]) { g.beginPath(); g.ellipse(15 + sx * 19, 14 + (z.zweiter ? -2 : 0), 8, 4, sx * -0.5, 0, Math.PI * 2); g.fill(); } }   /* kleine Flügel */
        if (z.schutz) { g.strokeStyle = "rgba(255,105,180,.7)"; g.lineWidth = 2; g.beginPath(); g.ellipse(15, 15, 22, 24, 0, 0, Math.PI * 2); g.stroke(); }
        g.fillStyle = "rgba(0,0,0,.18)"; if (z.amBoden) { g.beginPath(); g.ellipse(15, 37, 16, 3, 0, 0, Math.PI * 2); g.fill(); }
        g.strokeStyle = "#3b4566"; g.lineWidth = 2; g.beginPath(); g.moveTo(10, 2); g.lineTo(6, -7); g.moveTo(20, 2); g.lineTo(25, -6); g.stroke();
        g.fillStyle = "#ffd54f"; g.beginPath(); g.arc(6, -7, 2.6, 0, Math.PI * 2); g.fill();
        g.fillStyle = "#7fdcaa"; g.beginPath(); g.arc(25, -6, 2.6, 0, Math.PI * 2); g.fill();
        g.fillStyle = "#c94f35"; g.fillRect(4 + bein, 29, 8, 7); g.fillRect(18 - bein, 29, 8, 7);
        g.fillStyle = "#ff7a59"; g.beginPath(); g.roundRect(0, 0, 30, 30, 7); g.fill();
        g.fillStyle = "#ff9472"; g.beginPath(); g.roundRect(0, 0, 30, 12, [7, 7, 0, 0]); g.fill();
        g.fillStyle = "#1e2a4a"; g.beginPath(); g.roundRect(4, 4, 22, 20, 5); g.fill();
        g.fillStyle = "#fff"; g.fillRect(9 + blick * 2, 9, 3, 5); g.fillRect(17 + blick * 2, 9, 3, 5);
        g.strokeStyle = "#fff"; g.lineWidth = 1.6; g.beginPath(); g.arc(15 + blick * 2, 16, 4, 0.2, Math.PI - 0.2); g.stroke();
        g.restore();
        g.restore();
      }
      function figurZeichnen(F) {
        const P = F.posen || {};
        const pose = z.aus ? (P.jubeln || P.stehen) : !z.amBoden ? (z.vy < 0 ? P.springen || P.fallen : P.fallen || P.springen) || P.stehen
          : z.lauf ? P.laufen || P.stehen : P.stehen;
        if (!pose?.length) return false;
        const [url, nr, von] = pose[Math.floor(z.takt / (z.lauf && z.amBoden ? 3 : 5)) % pose.length];
        const bild = figurBild(url);
        if (!bild) return false;
        const sb = bild.naturalWidth / von, sh = bild.naturalHeight;
        const hoehe = 52 * (F.groesse || 1) * (z.riese ? 1.35 : 1), breite = hoehe * sb / sh;   /* 8.0.128: Riesenpilz */
        const fx = Math.round(z.x), fy = Math.round(z.y);
        g.save();
        if (z.unverwundbar && z.takt % 6 < 3) g.globalAlpha = 0.35;
        if (z.schutz) { g.strokeStyle = "rgba(255,105,180,.7)"; g.lineWidth = 2; g.beginPath(); g.ellipse(fx + 15, fy + 15, 22, 24, 0, 0, Math.PI * 2); g.stroke(); }
        g.translate(fx + 15, fy + 37);
        if ((z.blick || 1) < 0) g.scale(-1, 1);
        g.imageSmoothingEnabled = false;
        g.drawImage(bild, nr * sb, 0, sb, sh, -breite / 2, -hoehe, breite, hoehe);
        g.restore();
        return true;
      }
      const steuer = takt(1000 / 30, logik, zeichne);
      spiel = {
        stopp: () => steuer.stopp(),
        taste(t) {
          if (t === "ArrowRight") { z.lauf = z.lauf < 0 ? 0 : 1; return true; }
          if (t === "ArrowLeft") { z.lauf = z.lauf > 0 ? 0 : -1; return true; }
          if (t === "ArrowUp" && anLeiter() && packeLeiter(-1)) return true;                       /* 8.0.133: klettern / anhalten */
          if (t === "ArrowDown" && (anLeiter() || ueberLeiter()) && packeLeiter(1)) return true;
          if (t === "Enter" || t === " " || t === "ArrowUp") {
            if (z.blase) { z.blase = 1; return true; }                 /* 8.0.128: Sprung lässt die Blase platzen */
            if (z.amLeiter) { z.amLeiter = false; z.kletter = 0; z.vy = -11; ton("bewegen"); return true; }   /* von der Leiter abspringen */
            if (z.imWasser) { z.vy = -5.5; ton("bewegen", { faktor: 0.8, laut: 0.05 }); return true; }        /* paddeln */
            if (z.amBoden) { z.vy = -13.5; ton("bewegen"); }
            else if (z.doppel && !z.zweiter) { z.vy = -12; z.zweiter = true; ton("bewegen", { faktor: 1.4 }); staub(z.x + 15, z.y + 36, hoch ? 10 : 5, "#cfe0ff"); }   /* 8.0.114: Doppelsprung */
            return true;
          }
          if (t === "ArrowDown" && z.kanone && !schuesse.length) {    /* 8.0.128: Portalkanone */
            schuesse.push({ x: z.x + 15, y: z.y + 18, v: z.blick || 1, nr: z.naechstes, leben: 30 });
            z.naechstes = 1 - z.naechstes; ton("bewegen", { faktor: 1.6 });
            return true;
          }
          return t === "ArrowDown";
        },
      };
    }

    if (test) starte(0); else menueZeigen();
    return {
      taste(t) {
        if (bau && !spiel) return bau.taste(t);
        if (t === "Escape" || t === "Backspace") { if (spiel) { if (probe) bauOeffnen(); else menueZeigen(); return true; } return false; }
        if (spiel) return spiel.taste(t);
        return auswahl ? auswahl.taste(t) : true;
      },
      schliesse() { spiel?.stopp(); bau?.stopp(); },
    };
  },
};
