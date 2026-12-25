/* FernsehFranzi 8.0.126 - Level-Editor für „Franzi hüpft“ (Eltern-Seite).
 *
 * Gedacht vor allem für den PC-Browser im Heimnetz (Maus, Tastatur), geht aber auch am Handy. Ein Level ist ein Raster aus
 * 12 Zeilen; jedes Feld ist eine Kachel (dieselben Zeichen wie im Spiel). Gespeichert wird als JSON am Fernseher
 * (spiele/huepfen/level/NN-name.json) - auch halbfertig: der Fernseher zeigt nur Level ohne Fehler.
 *
 * Werkzeuge: Stift, Rechteck, Füllen, Radierer, Pipette · Rückgängig/Wiederholen (Strg+Z / Strg+Y) · Zoom · Übersicht
 * (Mini-Karte, Klick springt hin) · Breite ändern · Testen (dasselbe Spiel wie am Fernseher) · als Farbkarte (PNG) sichern.
 * Kinder-Modus: große Felder, wenige Bausteine, nur Stift und Radierer - zum gemeinsamen Bauen.
 *
 * 8.0.155/156: neue Bausteine (Kiste, Wunderblöcke, Skateboard, Batterie, Erdloch) und Ebenen: Hauptkarte, Himmel (oben hinaus)
 * und Erde (durch ein Erdloch) - jede Ebene hat 12 Zeilen und eine eigene Breite.
 * Die Felder zeigt der Editor bewusst einfach (Farbe + Zeichen); die Bilder kommen im Spiel aus Kachel-Set bzw. Bild-Plätzen.
 *
 * 8.0.158: leichter zu bedienen - Palette zeigt beide Spalten ganz (vorher waren Münze und Schlüssel abgeschnitten), Suche,
 * „zuletzt benutzt“, eine Zeile mit dem gewählten Baustein und was er tut, auf Wunsch die echten Bilder (eigene Texturen und
 * Beispiele) statt Farbe + Zeichen, Mausrad scrollt das Level seitwärts.
 */
import { el } from "./gemeinsam.js";
import { streifenVonBild } from "./spiele/streifen.js";

const HOEHE = 12;
const BREITE_MIN = 20, BREITE_MAX = 1000;
const LUFT = " ";
/* Zeichen → Symbol im Raster (Farbe kommt aus der Farbkarten-Liste des Servers) */
const SYMBOL = { "*": "⭐", S: "🙂", Z: "🏁", s: "🐌", f: "🚩", h: "❤️", k: "🔑", D: "🚪", M: "🪙", B: "🐝", g: "🐸", W: "🪽",
                 J: "🌀", m: "↔", x: "▦", "^": "▲", "~": "≈", I: "❄", "-": "═", "/": "◢", "\\": "◣",
                 t: "🌳", T: "🌲", r: "🪨", b: "🌸", z: "🪵", p: "🪧",
                 G: "🔫", o: "🔵", O: "🟠", Q: "🫧", U: "🧲", P: "🍄", L: "🕹", E: "▥", X: "➡",          /* 8.0.128 */
                 H: "🪜", A: "🏊", V: "🌬", i: "🦔", Y: "🌻",
                 K: "📦", "?": "❓", "!": "❗", "%": "⚡", u: "▪", R: "🛹", C: "🔋", d: "⬇" };                              /* 8.0.155/156 */                                                    /* 8.0.152 */                                                                   /* 8.0.133 */
/* 8.0.158: was ein Baustein im Spiel tut (Zeile unter der Werkzeugleiste) */
const ERKLAERUNG = {
  "#": "Fester Boden. Oben wächst Gras, darunter Erde.", "=": "Fester Block in der Luft.", "-": "Steg: von unten durchspringen, oben stehen.",
  I: "Eis: rutschig.", x: "Bröckelblock: fällt kurz nach dem Betreten herunter.", J: "Sprungfeder: wirft Franzi hoch.", m: "Fährt hin und her, Franzi fährt mit.",
  "/": "Schräge hinauf.", "\\": "Schräge hinunter (↓ rutscht).", K: "Kiste: von unten zerschlagen.", "?": "Von unten anspringen: eine Münze kommt heraus.",
  "!": "Von unten anspringen: ein Riesenpilz kommt heraus.", "%": "Von unten anspringen: eine Batterie kommt heraus.", u: "Leerer Block (fest).",
  "*": "Stern: 1 Punkt.", M: "Münze: 5 Punkte.", h: "Herz: schützt einmal.", k: "Schlüssel: öffnet eine Tür 🚪 (je Tür ein Schlüssel).",
  W: "Flügel: danach kann Franzi doppelt springen.", G: "Portalkanone: ↓ schießt Portale.", Q: "Seifenblase: trägt Franzi nach oben.", U: "Magnet: zieht Sterne an.",
  P: "Riesenpilz: Franzi wird groß.", R: "Skateboard: schneller, springt höher, schützt einmal.", C: "Batterie: Blitze schießen bis zum nächsten Leben.",
  "^": "Stacheln: zurück zum Fähnchen.", "~": "Wasser: zurück zum Fähnchen.", s: "Schnecke: läuft hin und her, draufspringen.", B: "Biene: fliegt auf und ab.",
  g: "Frosch: hüpft.", i: "Igel: nicht draufspringen!", Y: "Spuckblume: spuckt Samen.", S: "Start: hier beginnt Franzi (genau einer).", Z: "Ziel 🏁.",
  f: "Fähnchen: Zwischenstand.", D: "Tür: geht mit einem Schlüssel 🔑 auf. Übereinander gestapelte Felder sind eine Tür.", L: "Schalter: öffnet die Tore.", E: "Tor: geht mit dem Schalter auf.",
  X: "Ausgang in ein anderes Level (Ziel wählst du danach).", o: "Portal blau: führt zum orangen Portal.", O: "Portal orange: führt zum blauen Portal.",
  H: "Leiter / Ranke: ↑ ↓ klettern, auch oben in den Himmel.", A: "Wasser zum Schwimmen: OK paddelt.", V: "Wind: trägt Franzi nach oben.", d: "Erdloch: hinunter in die Erde-Ebene.",
  t: "Deko: Baum.", T: "Deko: Tanne.", r: "Deko: Stein.", b: "Deko: Busch.", z: "Deko: Zaun.", p: "Deko: Schild.",
};
/* 8.0.158: Bild je Baustein (gleiche Namen wie die Texturen im Spiel) - für „🖼 Bilder“ */
const BILD = { "#": "gras", "=": "block", "-": "steg", "^": "stacheln", "~": "wasser", t: "baum", T: "baum2", r: "stein", b: "busch", z: "zaun", p: "schild",
  "*": "stern", M: "muenze", h: "herz", k: "schluessel", W: "fluegel", G: "portalkanone", Q: "seifenblase", U: "magnet", P: "pilz", f: "faehnchen", Z: "ziel",
  H: "leiter", A: "schwimmwasser", V: "wind", E: "tor", L: "schalter", X: "ausgang", o: "portal-blau", O: "portal-orange", I: "eis", J: "feder", x: "broeckel",
  D: "tuer", "/": "hang-hoch", "\\": "hang-runter", K: "kiste", "?": "wunderblock", "!": "wunderblock", "%": "wunderblock", u: "block-leer", R: "skateboard",
  C: "batterie", d: "erdloch", s: "schnecke", B: "biene", g: "frosch", i: "igel", Y: "spuckblume", m: "plattform", erde: "erde" };
const IMMER_BILD = new Set(["gras", "erde", "block", "stacheln", "wasser", "steg", "baum", "baum2", "stein", "busch", "zaun", "schild"]);   /* mitgelieferte Beispiele */
/* 8.0.128: neue Gegenstände und Wege (keine Farbe in der Farbkarte) */
const EXTRA = [["G", "Portalkanone (↓ schießt)", "#5b6cff"], ["Q", "Seifenblase", "#bfe8ff"], ["U", "Magnet", "#e04848"], ["P", "Riesenpilz", "#ff6b6b"],
               ["L", "Schalter", "#7a8090"], ["E", "Tor (Schalter öffnet)", "#59617a"], ["X", "Ausgang in anderes Level", "#6a4bc4"],
               ["o", "Portal blau", "#3da5ff"], ["O", "Portal orange", "#ff9b3d"],
               ["H", "Leiter / Ranke (↑ ↓ klettern)", "#b07a3a"], ["A", "Wasser zum Schwimmen (OK paddelt)", "#4aa8e8"], ["V", "Wind nach oben", "#cfe8f5"],   /* 8.0.133 */
               ["i", "Igel (Stacheln – nicht draufspringen)", "#8a6a4a"], ["Y", "Spuckblume (spuckt Samen)", "#f4c430"],   /* 8.0.152 */
               ["K", "Kiste (von unten zerschlagen)", "#c98a4b"], ["?", "Wunderblock: Münze (von unten)", "#ffc933"],          /* 8.0.155 */
               ["!", "Wunderblock: Riesenpilz (von unten)", "#ff7a59"], ["%", "Wunderblock: Batterie (von unten)", "#5fb8ff"],
               ["u", "Leerer Block", "#a08060"], ["R", "Skateboard (fährt von allein, schützt einmal)", "#e8603f"],
               ["C", "Batterie (Blitze schießen bis zum nächsten Leben)", "#7be05a"], ["d", "Erdloch (hinunter in die Erde-Ebene)", "#2a1d14"]];   /* 8.0.156 */
const DEKO = [["t", "Baum", "#7cc47f"], ["T", "Tanne", "#4f9a5a"], ["r", "Stein", "#9a9a9a"], ["b", "Busch", "#f2a7c8"],
              ["z", "Zaun", "#b08050"], ["p", "Schild", "#d8b070"]];
const SCHRAEGEN = [["/", "Schräge hinauf", "#6b8e4e"], ["\\", "Schräge hinunter", "#6b8e4e"]];
/* Gruppen der Bausteine (Reihenfolge im Werkzeugkasten) */
const GRUPPEN = [
  ["Boden", "#=-IxJm/\\"], ["Blöcke", "K?!%u"], ["Sammeln", "*MhkW"], ["Extras", "GQUPRC"], ["Gefahr", "^~sBgiY"], ["Ablauf", "SZfDLE"], ["Wege", "XoOHAVd"], ["Deko", "tTrbzp"],
];
const KIND_BAUSTEINE = "#=*s^SZ";
const WERKZEUGE = [["stift", "✏️", "Stift (B)"], ["rechteck", "▭", "Rechteck (R)"], ["fuellen", "🪣", "Füllen (F)"],
                   ["radierer", "🧽", "Radierer (E)"], ["pipette", "💧", "Pipette (I) – Feld aufnehmen"]];

function neueKarte(breite = 60) {
  const k = Array.from({ length: HOEHE }, () => LUFT.repeat(breite));
  const setze = (x, y, c) => { k[y] = k[y].slice(0, x) + c + k[y].slice(x + 1); };
  k[HOEHE - 2] = "#".repeat(breite); k[HOEHE - 1] = "#".repeat(breite);
  setze(2, HOEHE - 3, "S"); setze(breite - 3, HOEHE - 3, "Z");
  return k;
}

/** Editor öffnen. ctx: {hole, sende, zeige, fehlerText, testen(level)}; level: {datei, name, karte} oder null (neu).
 *  danach(): wird nach dem Schließen gerufen (Liste neu laden). */
export async function levelEditor(ctx, level, danach) {
  const { kacheln, farben, arten } = await ctx.hole("/api/eltern/huepfen-kacheln");
  /* 8.0.158: Bilder der Bausteine (eigene Texturen der Eltern, sonst die mitgelieferten Beispiele) - erstes Bild eines Streifens */
  const bilderAn = { an: localStorage.getItem("ff-le-bilder") !== "0" };
  let bausteinBild = {};
  /* 8.0.163: mit gewähltem Kachel-Set zeigt der Editor dessen Bilder (wie das Spiel: Set vor eigener Textur vor Beispiel) */
  let setsTv = null, setId = level?.set || "";
  const setsTvLaden = ctx.hole("/api/huepfen/sets").then((d) => { setsTv = d; }).catch(() => { setsTv = {}; });
  function bilderLaden() {
    const d = setsTv || {}, eigene = new Set(d.texturen || []), streifen = d.streifen || {};
    const set = (d.sets || []).find((x) => x.id === setId);
    const neu = bausteinBild = {};
    for (const [z, n] of Object.entries(BILD)) {
      const url = set?.rollen?.[n];
      if (!url && !IMMER_BILD.has(n) && !eigene.has(n)) continue;
      const img = new Image();
      img.onload = () => {
        if (bausteinBild !== neu) return;                     /* inzwischen anderes Set gewählt */
        neu[z] = { img, n: url ? (set.bilder?.[n] ?? streifenVonBild(img)) : streifen[n] || 1 };
        if (bilderAn.an) { zeichne(); paletteNeu(); }
      };
      img.src = url || `/bilder/spiele/huepfen/${n}.png?v=${Date.now()}`;
    }
  }
  let paletteZeit = 0;
  const paletteNeu = () => { clearTimeout(paletteZeit); paletteZeit = setTimeout(() => aufbauen(), 150); };
  setsTvLaden.then(bilderLaden);
  const bildZeichnen = (c, z, x, y, g) => {
    const b = bausteinBild[z]; if (!b) return false;
    const fw = b.img.naturalWidth / b.n, fh = b.img.naturalHeight, s = Math.min(g / fw, g / fh);
    c.imageSmoothingEnabled = false;
    c.drawImage(b.img, 0, 0, fw, fh, x + (g - fw * s) / 2, y + g - fh * s, fw * s, fh * s);
    return true;
  };
  /* Bausteine: Zeichen → {farbe, name, bild} */
  const B = new Map();
  for (const [farbe, z, , wofuer] of farben) if (!B.has(z)) B.set(z, { farbe, name: wofuer });
  B.set(LUFT, { farbe: "#ffffff", name: "Luft" });
  for (const [z, name, farbe] of [...DEKO, ...SCHRAEGEN, ...EXTRA]) B.set(z, { farbe, name, deko: !SCHRAEGEN.some((d) => d[0] === z) });
  const eigenBilder = {};
  kacheln.forEach((k, i) => {
    const z = String.fromCharCode(0xE000 + i);
    const img = new Image(); img.src = `/api/huepfen/kachel?id=${encodeURIComponent(k.id)}`; img.onload = () => zeichne();
    eigenBilder[z] = img;
    B.set(z, { farbe: k.farbe, name: k.name, eigen: true });
  });

  let datei = level?.datei || "";
  let karte = (level?.karte || neueKarte()).map((z) => z.padEnd((level?.karte?.[0] || "").length, LUFT));
  /* 8.0.156: Ebenen - karten hält alle, karte ist die gerade bearbeitete */
  const karten = { haupt: karte, himmel: level?.ebenen?.himmel || null, erde: level?.ebenen?.erde || null };
  let ebene = "haupt";
  const neueEbene = (art, breiteF) => Array.from({ length: HOEHE }, (_, y) => (art === "erde" && (y === 0 || y >= HOEHE - 1) ? "#" : LUFT).repeat(breiteF));
  let ziele = { ...(level?.ziele || {}) }, weiter = level?.weiter || "";        /* 8.0.128: Ausgänge (X) und Level nach dem Ziel */
  const levelName = (k) => (ctx.levelZiele || []).find(([s]) => s === k)?.[1] || k;
  let gewaehlt = "#", werkzeug = "stift", groesse = Math.max(20, Math.min(48, Math.floor((window.innerHeight - 260) / HOEHE))), kind = false, geaendert = false;
  const rueck = [], vor = [];

  /* ---------- Oberfläche */
  const name = el("input", { type: "text", class: "le-name", maxlength: 40, value: level?.name || "Neues Level", "aria-label": "Name des Levels" });
  const leinwand = el("canvas", { class: "le-raster" });
  const rahmen = el("div", { class: "le-rahmen" }, leinwand);
  const mini = el("canvas", { class: "le-mini", title: "Übersicht – klicken springt hin" });
  const meldung = el("div", { class: "le-pruefung" });
  const palette = el("div", { class: "le-palette" });
  /* 8.0.158: Suche, zuletzt benutzt, Anzeige des gewählten Bausteins, Bilder an/aus */
  const zuletzt = [];
  let suche = "";
  const suchFeld = el("input", { type: "search", class: "le-suche", placeholder: "🔎 Baustein suchen (z. B. Schlüssel)", "aria-label": "Baustein suchen",
    oninput: (e) => { suche = e.target.value.trim().toLowerCase(); aufbauen(); } });
  const gewaehltZeile = el("div", { class: "le-gewaehlt" });
  const bilderSchalter = el("label", { class: "le-kind", title: "Felder mit den echten Bildern zeigen (eigene Texturen, sonst Beispiele) – oder nur Farbe und Zeichen" },
    el("input", { type: "checkbox", checked: bilderAn.an, onchange: (e) => { bilderAn.an = e.target.checked; localStorage.setItem("ff-le-bilder", e.target.checked ? "1" : "0"); aufbauen(); } }), " 🖼 Bilder");
  const werkzeugLeiste = el("div", { class: "le-werkzeuge" });
  const info = el("span", { class: "le-info" });
  const knopf = (text, titel, tun, art = "") => el("button", { type: "button", class: "le-knopf " + art, text, title: titel, onclick: tun });
  const weiterWahl = el("select", { class: "le-weiter", title: "Wohin geht es nach dem Ziel (🏁)?", onchange: (e) => { weiter = e.target.value; geaendert = true; zeichne(); } },
    el("option", { value: "", text: "Nach dem Ziel: Welt-Menü" }),
    ...(ctx.levelZiele || []).filter(([k]) => k !== level?.datei).map(([k, n]) => el("option", { value: k, text: "Nach dem Ziel weiter: " + n })));
  weiterWahl.value = weiter;
  const ebenenWahl = el("select", { class: "le-weiter", title: "Welche Ebene bearbeiten? Himmel: oben aus dem Level hinaus (Leiter, Feder). Erde: durch ein Erdloch ⬇.",
    onchange: (e) => ebeneWechseln(e.target.value) },
    el("option", { value: "haupt", text: "🌍 Ebene: Hauptkarte" }), el("option", { value: "himmel", text: "☁️ Ebene: Himmel" }), el("option", { value: "erde", text: "🪨 Ebene: Erde" }));
  function ebeneWechseln(neu) {
    karten[ebene] = karte;
    ebene = neu;
    if (!karten[neu]) karten[neu] = neueEbene(neu, karten.haupt[0].length);
    karte = karten[neu]; rueck.length = 0; vor.length = 0;
    ctx.zeige(neu === "haupt" ? "Hauptkarte" : neu === "himmel" ? "☁️ Himmel: Franzi kommt unten herein, wenn sie oben aus der Hauptkarte klettert oder springt. Unten herausfallen = zurück." :
      "🪨 Erde: Franzi fällt oben herein, wenn sie in ein Erdloch ⬇ springt. Eine Leiter oben hinaus führt zurück.");
    zeichne();
  }
  const ebenenFuerServer = () => { karten[ebene] = karte; const leer = (k) => !k || !k.some((z) => /[^ #]/.test(z));
    return Object.fromEntries(["himmel", "erde"].filter((a) => !leer(karten[a])).map((a) => [a, karten[a]])); };
  /* 8.0.163: Aussehen (Kachel-Set) gleich hier wählen - wird mit dem Level gespeichert */
  const setWahl = el("select", { class: "le-weiter", title: "Aussehen des Levels: ein Kachel-Set (unter „Franzi hüpft – Kachel-Sets“ angelegt) oder die Vorgaben",
    onchange: (e) => { setId = e.target.value; geaendert = true; bilderLaden(); zeichne(); } },
    el("option", { value: "", text: "🎨 Aussehen: Vorgaben" }));
  ctx.hole("/api/eltern/huepfen-sets").then((d) => {
    for (const x of d.sets || []) setWahl.append(el("option", { value: x.id, text: "🎨 Aussehen: " + x.name }));
    setWahl.value = setId;
    if (setWahl.value !== setId) { setId = ""; setWahl.value = ""; }
  }).catch(() => {});
  const kindSchalter = el("label", { class: "le-kind" }, el("input", { type: "checkbox", onchange: (e) => { kind = e.target.checked; aufbauen(); } }), " 🧒 Kinder-Modus");
  const schicht = el("div", { class: "le-schicht", role: "dialog", "aria-label": "Level-Editor" },
    el("div", { class: "le-kopf" },
      el("strong", { text: "🦘 Level-Editor" }), name,
      knopf("💾 Speichern", "Speichern (Strg+S)", () => speichern()),
      knopf("▶ Testen", "Das Level hier durchspielen", () => testen()),
      knopf("🖼 Als Farbkarte", "Als PNG-Farbkarte herunterladen (zum Weitergeben oder Malen im Malprogramm)", () => alsPng()),
      setWahl, weiterWahl, ebenenWahl,
      kindSchalter, bilderSchalter,
      knopf("✖ Schließen", "Schließen", () => schliessen(), "zu")),
    el("div", { class: "le-leiste" }, werkzeugLeiste,
      el("span", { class: "le-trenner" }),
      knopf("↩", "Rückgängig (Strg+Z)", () => rueckgaengig()), knopf("↪", "Wiederholen (Strg+Y)", () => wiederholen()),
      el("span", { class: "le-trenner" }),
      knopf("−", "Kleiner", () => zoom(-4)), knopf("+", "Größer", () => zoom(4)),
      el("span", { class: "le-trenner" }),
      knopf("◀ −10", "10 Spalten am Ende weg", () => breite(-10)), knopf("+10 ▶", "10 Spalten am Ende dazu", () => breite(10)),
      info),
    gewaehltZeile,
    mini,
    el("div", { class: "le-mitte" }, el("div", { class: "le-seite" }, suchFeld, palette), rahmen),
    meldung);

  /* ---------- Bausteine und Werkzeuge */
  function aufbauen() {
    if (kind) { groesse = Math.max(groesse, 44); if (!["stift", "radierer"].includes(werkzeug)) werkzeug = "stift"; }
    werkzeugLeiste.replaceChildren(...WERKZEUGE.filter(([w]) => !kind || ["stift", "radierer"].includes(w)).map(([w, sym, titel]) =>
      el("button", { type: "button", class: "le-knopf le-wz" + (w === werkzeug ? " an" : ""), text: sym, title: titel, "aria-pressed": String(w === werkzeug),
                     onclick: () => { werkzeug = w; aufbauen(); } })));
    const baustein = (z) => {
      const b = B.get(z);
      if (!b) return null;
      const k = el("button", { type: "button", class: "le-baustein" + (z === gewaehlt ? " an" : ""), title: b.name + (ERKLAERUNG[z] ? " – " + ERKLAERUNG[z] : ""), "data-zeichen": z,
                               onclick: () => { waehle(z); } },
        el("span", { class: "le-muster", style: `background:${b.farbe}` }, b.eigen ? (eigenBilder[z].cloneNode()) : musterBild(z) || SYMBOL[z] || ""),
        el("span", { class: "le-bname", text: b.name.replace(/ \(.*\)$/, "") }));
      return k;
    };
    const gruppen = kind ? [["Bausteine", KIND_BAUSTEINE]] : [...(zuletzt.length ? [["Zuletzt benutzt", zuletzt.join("")]] : []), ...GRUPPEN,
      ...(kacheln.length ? [["Eigene Kacheln", kacheln.map((_, i) => String.fromCharCode(0xE000 + i)).join("")]] : [])];
    const passt = (z) => { if (!suche) return true; const b = B.get(z); return Boolean(b) && (b.name + " " + (ERKLAERUNG[z] || "")).toLowerCase().includes(suche); };
    const teile = gruppen.map(([titel, zeichen]) => {
      const liste = [...zeichen].filter((z) => z !== " " && passt(z)).map(baustein).filter(Boolean);
      return liste.length ? el("div", { class: "le-gruppe" }, el("div", { class: "le-gtitel", text: titel }), ...liste) : null;
    }).filter(Boolean);
    palette.replaceChildren(...(teile.length ? teile : [el("p", { class: "le-leer", text: "Nichts gefunden." })]));
    suchFeld.hidden = kind;
    const gb = B.get(gewaehlt);
    gewaehltZeile.replaceChildren(werkzeug === "radierer" ? el("span", { text: "🧽 Radierer: Felder wieder zu Luft machen. (Rechtsklick auf ein Feld nimmt es als Baustein auf.)" })
      : el("span", {}, el("b", { text: `${SYMBOL[gewaehlt] || "▪"} ${gb?.name || ""}` }), ERKLAERUNG[gewaehlt] ? " – " + ERKLAERUNG[gewaehlt] : "",
        el("span", { class: "le-tipp", text: "  · Rechtsklick = Feld aufnehmen · Strg+Z rückgängig · Mausrad = seitwärts" })));
    zeichne();
  }

  function waehle(z) {
    gewaehlt = z;
    if (werkzeug === "radierer" || werkzeug === "pipette") werkzeug = "stift";
    if (!kind && z !== "#") { const i = zuletzt.indexOf(z); if (i >= 0) zuletzt.splice(i, 1); zuletzt.unshift(z); zuletzt.length = Math.min(zuletzt.length, 6); }
    aufbauen();
  }
  /* Palette: echtes Bild (erstes Bild eines Streifens) als kleines Canvas */
  function musterBild(z) {
    if (!bilderAn.an || !bausteinBild[z]) return null;
    const c = el("canvas", { class: "le-musterbild" }); c.width = c.height = 26;
    bildZeichnen(c.getContext("2d"), z, 0, 0, 26);
    return c;
  }
  /* ---------- Zeichnen */
  function zeichne() {
    const breiteF = karte[0].length, g = groesse;
    const dpr = window.devicePixelRatio || 1;
    leinwand.width = breiteF * g * dpr; leinwand.height = HOEHE * g * dpr;
    leinwand.style.width = breiteF * g + "px"; leinwand.style.height = HOEHE * g + "px";
    const c = leinwand.getContext("2d");
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    const v = c.createLinearGradient(0, 0, 0, HOEHE * g); v.addColorStop(0, "#8fd3ff"); v.addColorStop(1, "#e6f7ff");
    c.fillStyle = v; c.fillRect(0, 0, breiteF * g, HOEHE * g);
    c.textAlign = "center"; c.textBaseline = "middle"; c.font = `${Math.round(g * 0.62)}px sans-serif`;
    for (let y = 0; y < HOEHE; y++) for (let x = 0; x < breiteF; x++) {
      const z = karte[y][x];
      if (z === LUFT) continue;
      const b = B.get(z) || { farbe: "#f0f" };
      const fest = !SYMBOL[z] || "#=-IxJmE/\\".includes(z);
      if (b.eigen && eigenBilder[z]?.naturalWidth) c.drawImage(eigenBilder[z], x * g, y * g, g, g);
      else if (bilderAn.an && z === "#" && karte[y - 1]?.[x] === "#" && bausteinBild.erde) bildZeichnen(c, "erde", x * g, y * g, g);
      else if (bilderAn.an && bildZeichnen(c, z, x * g, y * g, g)) { /* echtes Bild */ }
      else if (z === "/" || z === "\\") {
        c.fillStyle = b.farbe; c.beginPath();
        if (z === "/") { c.moveTo(x * g, (y + 1) * g); c.lineTo((x + 1) * g, y * g); c.lineTo((x + 1) * g, (y + 1) * g); }
        else { c.moveTo(x * g, y * g); c.lineTo((x + 1) * g, (y + 1) * g); c.lineTo(x * g, (y + 1) * g); }
        c.fill();
      } else if (fest) { c.fillStyle = b.farbe; c.fillRect(x * g, y * g, g, g); if (SYMBOL[z]) { c.fillStyle = "rgba(255,255,255,.85)"; c.fillText(SYMBOL[z], x * g + g / 2, y * g + g / 2 + 1); } }
      else { c.fillStyle = b.farbe + "55"; c.fillRect(x * g + 2, y * g + 2, g - 4, g - 4); c.fillStyle = "#000"; c.fillText(SYMBOL[z], x * g + g / 2, y * g + g / 2 + 1); }
    }
    /* 8.0.128: Ziel der Ausgänge anschreiben */
    c.font = `bold ${Math.max(10, Math.round(g * 0.34))}px sans-serif`;
    for (const [k, ziel] of Object.entries(ziele)) {
      const [x, y] = k.split(",").map(Number);
      if (karte[y]?.[x] !== "X") continue;
      const text = levelName(ziel).replace(/^\S+\s/, "").slice(0, 14), w = c.measureText(text).width + 8;
      c.fillStyle = "rgba(40,20,90,.85)"; c.fillRect(x * g + g / 2 - w / 2, y * g - g * 0.42, w, g * 0.42);
      c.fillStyle = "#fff"; c.fillText(text, x * g + g / 2, y * g - g * 0.2);
    }
    c.font = `${Math.round(g * 0.62)}px sans-serif`;
    /* Raster: dünne Linien, jede 10. Spalte kräftiger (zum Abzählen) */
    c.lineWidth = 1;
    for (let x = 0; x <= breiteF; x++) { c.strokeStyle = x % 10 ? "rgba(0,0,0,.08)" : "rgba(0,0,0,.3)"; c.beginPath(); c.moveTo(x * g + 0.5, 0); c.lineTo(x * g + 0.5, HOEHE * g); c.stroke(); }
    for (let y = 0; y <= HOEHE; y++) { c.strokeStyle = "rgba(0,0,0,.08)"; c.beginPath(); c.moveTo(0, y * g + 0.5); c.lineTo(breiteF * g, y * g + 0.5); c.stroke(); }
    if (rechteckVon && rechteckBis) {
      const [x0, y0, x1, y1] = ecken(rechteckVon, rechteckBis);
      c.strokeStyle = "#ff3b8d"; c.lineWidth = 3; c.strokeRect(x0 * g, y0 * g, (x1 - x0 + 1) * g, (y1 - y0 + 1) * g);
    }
    zeichneMini();
    info.textContent = `${breiteF} Felder breit` + (geaendert ? " · nicht gespeichert" : "");
  }
  function zeichneMini() {
    const breiteF = karte[0].length, s = Math.max(1, Math.min(4, Math.floor((schicht.clientWidth || 800) / breiteF)));
    mini.width = breiteF * s; mini.height = HOEHE * s;
    mini.style.width = breiteF * s + "px";
    const c = mini.getContext("2d");
    c.fillStyle = "#cfeeff"; c.fillRect(0, 0, mini.width, mini.height);
    for (let y = 0; y < HOEHE; y++) for (let x = 0; x < breiteF; x++) {
      const z = karte[y][x];
      if (z !== LUFT) { c.fillStyle = (B.get(z) || { farbe: "#f0f" }).farbe; c.fillRect(x * s, y * s, s, s); }
    }
    /* sichtbarer Ausschnitt */
    const sl = rahmen.scrollLeft / groesse, sb = rahmen.clientWidth / groesse;
    c.strokeStyle = "#ff3b8d"; c.lineWidth = 2; c.strokeRect(sl * s + 1, 1, Math.min(sb, breiteF) * s - 2, mini.height - 2);
  }
  rahmen.addEventListener("scroll", () => zeichneMini());
  /* 8.0.158: Mausrad scrollt seitwärts (das Level ist breit, aber nur 12 Felder hoch) */
  rahmen.addEventListener("wheel", (e) => {
    if (e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY) || rahmen.scrollHeight > rahmen.clientHeight + 4) return;
    e.preventDefault(); rahmen.scrollLeft += e.deltaY;
  }, { passive: false });
  mini.addEventListener("pointerdown", (e) => {
    const r = mini.getBoundingClientRect(), x = (e.clientX - r.left) / r.width * karte[0].length;
    rahmen.scrollLeft = x * groesse - rahmen.clientWidth / 2;
  });

  /* ---------- Bearbeiten */
  const merken = () => { rueck.push(karte.slice()); if (rueck.length > 100) rueck.shift(); vor.length = 0; geaendert = true; };
  const setze = (x, y, z) => { if (karte[y][x] !== z) karte[y] = karte[y].slice(0, x) + z + karte[y].slice(x + 1); };
  function malen(x, y) {
    const z = werkzeug === "radierer" ? LUFT : gewaehlt;
    if (ebene !== "haupt" && (z === "S" || z === "X")) { ctx.zeige("Start und Ausgang gehören in die Hauptkarte.", true); return; }   /* 8.0.156 */
    if (z === "S") for (let yy = 0; yy < HOEHE; yy++) karte[yy] = karte[yy].replaceAll("S", LUFT);   /* genau ein Start */
    if (z === "X") neuerAusgang = [x, y];
    setze(x, y, z);
  }
  function fuellen(x, y) {
    const alt = karte[y][x], neu = gewaehlt;
    if (alt === neu || neu === "S") return;
    const zeilen = karte.map((z) => [...z]), stapel = [[x, y]];
    while (stapel.length) {
      const [a, b] = stapel.pop();
      if (a < 0 || b < 0 || b >= HOEHE || a >= zeilen[0].length || zeilen[b][a] !== alt) continue;
      zeilen[b][a] = neu;
      stapel.push([a + 1, b], [a - 1, b], [a, b + 1], [a, b - 1]);
    }
    karte = zeilen.map((z) => z.join(""));
  }
  const ecken = (a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])];
  let zieht = false, rechteckVon = null, rechteckBis = null, neuerAusgang = null;
  const feld = (e) => {
    const r = leinwand.getBoundingClientRect();
    return [Math.max(0, Math.min(karte[0].length - 1, Math.floor((e.clientX - r.left) / groesse))),
            Math.max(0, Math.min(HOEHE - 1, Math.floor((e.clientY - r.top) / groesse)))];
  };
  leinwand.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    leinwand.setPointerCapture(e.pointerId);
    const [x, y] = feld(e);
    if (werkzeug === "pipette" || e.button === 2) { werkzeug = "stift"; waehle(karte[y][x] === LUFT ? gewaehlt : karte[y][x]); return; }
    merken();
    if (werkzeug === "fuellen") { fuellen(x, y); zeichne(); return; }
    if (werkzeug === "rechteck") { rechteckVon = rechteckBis = [x, y]; zeichne(); return; }
    zieht = true; malen(x, y); zeichne();
  });
  leinwand.addEventListener("pointermove", (e) => {
    const [x, y] = feld(e);
    leinwand.title = `Spalte ${x + 1}, Zeile ${y + 1}` + (karte[y][x] !== LUFT ? ` – ${(B.get(karte[y][x]) || {}).name || ""}` : "");
    if (rechteckVon) { rechteckBis = [x, y]; zeichne(); return; }
    if (zieht) { malen(x, y); zeichne(); }
  });
  const loslassen = () => {
    if (rechteckVon && rechteckBis) {
      const [x0, y0, x1, y1] = ecken(rechteckVon, rechteckBis), z = gewaehlt === "S" ? "#" : gewaehlt;
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) setze(x, y, z);
    }
    zieht = false; rechteckVon = rechteckBis = null; zeichne();
    if (neuerAusgang) { const [x, y] = neuerAusgang; neuerAusgang = null; zielWaehlen(x, y); }
  };
  /* 8.0.128: wohin führt dieser Ausgang? */
  function zielWaehlen(x, y) {
    const wahl = el("select", { class: "le-name" }, ...(ctx.levelZiele || []).filter(([k]) => k !== datei).map(([k, n]) => el("option", { value: k, text: n })));
    if (!wahl.options.length) { ctx.zeige("Es gibt noch kein anderes Level – der Ausgang wirkt wie das Ziel.", true); return; }
    if (ziele[x + "," + y]) wahl.value = ziele[x + "," + y];
    const fenster = el("div", { class: "le-dialog-schicht" }, el("div", { class: "le-dialog" },
      el("strong", { text: "➡ Dieser Ausgang führt nach …" }), wahl,
      el("div", { class: "le-leiste" },
        knopf("OK", "Übernehmen", () => { ziele[x + "," + y] = wahl.value; geaendert = true; fenster.remove(); zeichne(); }),
        knopf("Abbrechen", "Ohne Ziel (wirkt wie das Ziel 🏁)", () => fenster.remove()))));
    schicht.append(fenster);
    wahl.focus();
  }
  leinwand.addEventListener("pointerup", loslassen);
  leinwand.addEventListener("pointercancel", loslassen);
  leinwand.addEventListener("contextmenu", (e) => e.preventDefault());

  function rueckgaengig() { if (!rueck.length) return; vor.push(karte); karte = rueck.pop(); geaendert = true; zeichne(); }
  function wiederholen() { if (!vor.length) return; rueck.push(karte); karte = vor.pop(); geaendert = true; zeichne(); }
  function zoom(d) {
    const mitte = (rahmen.scrollLeft + rahmen.clientWidth / 2) / groesse;
    groesse = Math.max(12, Math.min(64, groesse + d));
    zeichne();
    rahmen.scrollLeft = mitte * groesse - rahmen.clientWidth / 2;
  }
  function breite(d) {
    const neu = Math.max(BREITE_MIN, Math.min(BREITE_MAX, karte[0].length + d));
    if (neu === karte[0].length) return;
    if (d < 0 && karte.some((z) => /[^ ]/.test(z.slice(neu))) && !confirm("Am Ende stehen noch Felder – trotzdem abschneiden?")) return;
    merken();
    karte = karte.map((z, y) => (neu < z.length ? z.slice(0, neu) : z + ((ebene === "haupt" ? y >= HOEHE - 2 : ebene === "erde" && (y === 0 || y === HOEHE - 1)) ? "#" : LUFT).repeat(neu - z.length)));
    zeichne();
  }

  /* ---------- Prüfen, Speichern, Testen */
  function pruefung(fehler, hinweise) {
    meldung.replaceChildren(...(fehler.length || hinweise.length
      ? [...fehler.map((t) => el("p", { class: "le-fehler", text: "⚠ " + t + " – so zeigt der Fernseher das Level noch nicht." })),
         ...hinweise.map((t) => el("p", { text: "💡 " + t }))]
      : [el("p", { class: "le-gut", text: "✔ Alles in Ordnung – das Level erscheint am Fernseher." })]));
  }
  async function speichern() {
    try {
      karten[ebene] = karte;
      const r = await ctx.sende("/api/eltern/huepfen-level-editor", { datei, name: name.value.trim(), karte: karten.haupt, ziele, weiter, ebenen: ebenenFuerServer(), set: setId });
      datei = r.datei; geaendert = false;
      pruefung(r.fehler || [], r.hinweise || []);
      ctx.zeige("Level gespeichert ✔");
      zeichne();
      return true;
    } catch (e) { ctx.zeige(ctx.fehlerText(e), true); return false; }
  }
  function testen() {
    karten[ebene] = karte;
    const haupt = karten.haupt, ebenen = ebenenFuerServer(), alle = [haupt, ...Object.values(ebenen)];
    if (!haupt.some((z) => z.includes("S"))) { ctx.zeige("Zum Testen braucht die Hauptkarte einen Start (🙂).", true); return; }
    const eigen = {};
    kacheln.forEach((k, i) => { const z = String.fromCharCode(0xE000 + i); if (alle.some((kk) => kk.some((r) => r.includes(z)))) eigen[z] = { id: k.id, art: k.art, wie: (arten.find((a) => a[0] === k.art) || [0, " "])[1] }; });
    ctx.testen({ name: name.value.trim() || "Level", karte: haupt, eigen, ebenen, set: setId });
  }
  function alsPng() {
    const c = el("canvas"); c.width = karte[0].length; c.height = HOEHE;
    const g = c.getContext("2d");
    let ohne = 0;
    g.fillStyle = "#ffffff"; g.fillRect(0, 0, c.width, c.height);
    for (let y = 0; y < HOEHE; y++) for (let x = 0; x < c.width; x++) {
      const z = karte[y][x], b = B.get(z);
      if (z === LUFT) continue;
      if (!b || b.deko || z === "/" || z === "\\") { ohne++; continue; }   /* Deko, Schrägen und Extras haben keine Farbe */
      g.fillStyle = b.farbe; g.fillRect(x, y, 1, 1);
    }
    c.toBlob((blob) => {
      const a = el("a", { href: URL.createObjectURL(blob), download: (name.value.trim() || "level").replace(/[^\wäöüÄÖÜß-]+/g, "-") + ".png" });
      document.body.append(a); a.click(); a.remove();
    }, "image/png");
    if (ohne) ctx.zeige(`${ohne} Feld(er) (Deko, Schrägen, Extras) haben keine Farbe und fehlen in der Farbkarte.`, true);
  }
  function schliessen() {
    if (geaendert && !confirm("Änderungen sind nicht gespeichert – trotzdem schließen?")) return;
    document.removeEventListener("keydown", tasten);
    schicht.remove();
    danach?.();
  }
  const KUERZEL = { b: "stift", r: "rechteck", f: "fuellen", e: "radierer", i: "pipette" };
  function tasten(e) {
    if (document.querySelector(".eh-spieltest")) return;          /* der Test läuft gerade */
    if (e.target === name || schicht.querySelector(".le-dialog")) return;
    const strg = e.ctrlKey || e.metaKey;
    if (strg && e.key.toLowerCase() === "z") { e.preventDefault(); e.shiftKey ? wiederholen() : rueckgaengig(); }
    else if (strg && e.key.toLowerCase() === "y") { e.preventDefault(); wiederholen(); }
    else if (strg && e.key.toLowerCase() === "s") { e.preventDefault(); speichern(); }
    else if (!strg && KUERZEL[e.key.toLowerCase()] && !(kind && !["stift", "radierer"].includes(KUERZEL[e.key.toLowerCase()]))) { werkzeug = KUERZEL[e.key.toLowerCase()]; aufbauen(); }
    else if (e.key === "Escape") schliessen();
  }
  document.addEventListener("keydown", tasten);
  document.body.append(schicht);
  aufbauen();
  if (level?.fehler || level?.hinweise) pruefung(level.fehler || [], level.hinweise || []);
  return { schliessen };
}

/** Kleine Vorschau eines Levels (1 Feld = 2 Pixel) für die Level-Liste. farben/kacheln wie /api/eltern/huepfen-kacheln. */
export function levelVorschau(karte, farben, kacheln = []) {
  const c = el("canvas", { class: "le-vorschau" });
  if (!karte?.length) return c;
  const s = 2, farbe = new Map();
  for (const [f, z] of farben) if (!farbe.has(z)) farbe.set(z, f);
  for (const [z, , f] of [...DEKO, ...SCHRAEGEN, ...EXTRA]) farbe.set(z, f);
  kacheln.forEach((k, i) => farbe.set(String.fromCharCode(0xE000 + i), k.farbe));
  c.width = karte[0].length * s; c.height = karte.length * s;
  const g = c.getContext("2d");
  g.fillStyle = "#cfeeff"; g.fillRect(0, 0, c.width, c.height);
  karte.forEach((zeile, y) => [...zeile].forEach((z, x) => { if (z !== LUFT) { g.fillStyle = farbe.get(z) || "#f0f"; g.fillRect(x * s, y * s, s, s); } }));
  return c;
}
