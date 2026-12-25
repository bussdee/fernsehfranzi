/* FernsehFranzi 8.0.150 - Level bauen am Fernseher (für das Kind, mit der Fernbedienung).
 *
 * Drei Zeilen untereinander: Spielfeld · Bausteine · Knöpfe. Pfeile bewegen, ↓/↑ wechselt die Zeile.
 *   Spielfeld: OK setzt den Baustein und schaltet den Pinsel an - jede Bewegung malt weiter; OK nochmal = Pinsel aus.
 *   Bausteine: ← → wählen, OK nimmt ihn und springt zurück ins Spielfeld.
 *   Knöpfe:    Spielen (sofort ausprobieren) · Speichern · Rückgängig · Neu · Meine Level.
 * Gespeichert wird als Kinder-Level auf dem Fernseher (/api/huepfen/kind-level); es steht danach im Menü von „Franzi hüpft“.
 * Das Kind ändert und löscht nur eigene Level. Start und Ziel setzt der Editor selbst, wenn sie fehlen.
 * 8.0.152: Namen tippt das Kind selbst (Buchstaben-Tasten, Vorschläge in der ersten Reihe); ein geladenes Level lässt sich
 * unter gleichem Namen, mit neuem Namen oder als Kopie speichern. Neu: Igel und Spuckblume.
 * 8.0.155/156: Kiste, Wunderblöcke, Skateboard, Batterie, Erdloch · Knopf „Ebene“ wechselt Hauptkarte / Himmel / Erde.
 */
import { el } from "../gemeinsam.js";
import { ton, hafter } from "./kern.js";
import { ZEICHEN } from "./spielgrafik.js";   /* v9 P19 */
import { namensTastatur } from "./huepfen-highscore.js";          /* 8.0.152: eigener Name für das Level */

const HOEHE = 12, BREITE_START = 40, BREITE_MAX = 120, SICHTBAR = 24;
/* 8.0.150: alle Bausteine, die das Spiel kennt - außer „Ausgang in ein anderes Level“ (braucht ein Ziel-Level) und
   8.0.151: ohne Hintergrund-Deko (Baum, Tanne, Stein, Busch, Zaun, Schild), so gewünscht */
export const BAUSTEINE = [["#", "🟫", "Boden"], ["=", "🧱", "Block"], ["-", "➖", "Steg"], ["I", "🧊", "Eis"], ["x", "🧇", "Bröckel"],
  ["J", "🌀", "Feder"], ["m", "↔️", "Fahrbrett"], ["/", "◢", "Hang hoch"], ["\\", "◣", "Hang runter"], ["H", "🪜", "Leiter"],
  ["A", "🏊", "Schwimmen"], ["V", "🌬️", "Wind"], ["K", "📦", "Kiste"], ["?", "❓", "Münz-Block"], ["!", "❗", "Pilz-Block"],
  ["%", "⚡", "Batterie-Block"], ["u", "🟫", "Leerer Block"], ["d", "⬇️", "Erdloch"],
  ["*", "⭐", "Stern"], ["M", "🪙", "Münze"], ["h", "❤️", "Herz"], ["k", "🔑", "Schlüssel"], ["W", "🪽", "Flügel"],
  ["P", "🍄", "Riesenpilz"], ["Q", "🫧", "Blase"], ["U", "🧲", "Magnet"], ["G", "🔫", "Portal-Kanone"], ["R", "🛹", "Skateboard"], ["C", "🔋", "Batterie"],
  ["^", "🔺", "Stacheln"], ["~", "🌊", "Gift-Wasser"], ["s", "🐌", "Schnecke"], ["B", "🐝", "Biene"], ["g", "🐸", "Frosch"],
  ["i", "🦔", "Igel"], ["Y", "🌻", "Spuckblume"],
  ["S", "🙂", "Start"], ["Z", "🏁", "Ziel"], ["f", "🏳️", "Fähnchen"], ["D", "🚪", "Tür"], ["L", "🕹️", "Schalter"], ["E", "🚧", "Tor"],
  ["o", "🔵", "Portal blau"], ["O", "🟠", "Portal orange"],
  [" ", "🧽", "Radierer"]];
const FARBE = { "#": "#7a5233", "=": "#c98a4b", "-": "#a8743f", "^": "#d9dde6", A: "#6fb8ee", J: "#9aa3b5", H: "#b07a3a", D: "#8a4a2c",
  I: "#c8eeff", x: "#b98e5a", "~": "#2f7fd0", E: "#59617a", V: "#e3f3fb", K: "#c98a4b", "?": "#ffc933", "!": "#ff7a59", "%": "#5fb8ff", d: "#2a1d14" };
/* v9 P19: dieselben gezeichneten Teile wie im Spiel (eigene Bilder der Eltern kommen vom Server unter demselben Namen) */
const TEIL = { "#": "gras", "=": "block", "-": "steg", I: "eis", x: "broeckel", J: "feder", m: "plattform", "/": "hang-hoch", "\\": "hang-runter", H: "leiter",
  A: "schwimmwasser", V: "wind", K: "kiste", "?": "wunderblock", "!": "wunderblock-pilz", "%": "wunderblock-blitz", u: "block-leer", d: "erdloch",
  "*": "stern", M: "muenze", h: "herz", k: "schluessel", W: "fluegel", P: "pilz", Q: "seifenblase", U: "magnet", G: "portalkanone", R: "skateboard", C: "batterie",
  "^": "stacheln", "~": "wasser-oben", s: "schnecke", B: "biene", g: "frosch", i: "igel", Y: "spuckblume", Z: "ziel", f: "faehnchen", D: "tuer", L: "schalter",
  E: "tor", o: "portal-blau", O: "portal-orange" };
const teilUrl = (n) => `/bilder/spiele/huepfen/${n}.png`;
const OHNE_SYMBOL = "#=-/\\ ";                              /* diese zeichnet der Baukasten als Fläche */
const KNOEPFE = [["spielen", "▶ Spielen"], ["ebene", "🌍 Ebene"], ["speichern", "💾 Speichern"], ["rueck", "↩ Rückgängig"], ["neu", "🧹 Neu"], ["laden", "📂 Meine Level"]];
const EBENEN = [["haupt", "🌍 Hauptkarte", "#bfe6ff"], ["himmel", "☁️ Himmel", "#e6f4ff"], ["erde", "🪨 Erde", "#5a4a66"]];   /* 8.0.156 */
const NAMEN = ["Sternenberg", "Schneckenwiese", "Wolkenhüpfer", "Superlevel", "Bienenstock", "Froschteich", "Leiterturm", "Schatzinsel",
  "Stachelwald", "Franzis Welt", "Hüpfburg", "Regenbogen"];

function neueEbene(art, breite) {                           /* 8.0.156: Himmel leer, Erde mit Decke und Boden */
  return Array.from({ length: HOEHE }, (_, y) => [...((art === "erde" && (y <= 1 || y >= 10) ? "#" : " ").repeat(breite))]);
}
function neueKarte(breite = BREITE_START) {
  const k = Array.from({ length: HOEHE }, () => [..." ".repeat(breite)]);
  for (const y of [9, 10, 11]) k[y].fill("#");
  k[8][2] = "S"; k[8][breite - 3] = "Z";
  return k;
}

/** box: Spielbereich; api: {hole, sende}; spielen(level): Level testen; fertig(): zurück ins Menü */
export function levelBau(inhalt, punkte, hilfe, api, { spielen, fertig }) {
  let karte = neueKarte(), datei = "", name = "", geaendert = false;
  let karten = { haupt: karte, himmel: null, erde: null }, ebeneJetzt = "haupt";   /* 8.0.156 */
  let x = 3, y = 8, links = 0, zone = "feld", wahl = 0, knopf = 0, pinsel = false, rueck = [], dialog = null, sicher = "";
  const leinwand = el("canvas", { class: "lb2-feld" });
  const palette = el("div", { class: "lb2-palette" }, ...BAUSTEINE.map(([z_, sym, n]) => el("div", { class: "lb2-stein" }, TEIL[z_] ? el("span", {}, el("img", { src: teilUrl(TEIL[z_]), alt: sym })) : el("span", { text: sym }), el("small", { text: n }))));
  const knoepfe = el("div", { class: "lb2-knoepfe" }, ...KNOEPFE.map(([, t]) => el("div", { class: "lb2-knopf", text: t })));
  const status = el("div", { class: "lb2-status" });
  const ebene = el("div", { class: "lb2-ebene", hidden: true });
  inhalt.replaceChildren(el("div", { class: "lb2" }, status, leinwand, palette, knoepfe, ebene));
  const g = leinwand.getContext("2d");
  let zelle = 32;
  function groesse() {
    zelle = Math.floor(Math.min((innerWidth * 0.9) / SICHTBAR, (innerHeight * 0.52) / HOEHE));
    leinwand.width = zelle * SICHTBAR; leinwand.height = zelle * HOEHE;
  }
  groesse();

  const teile = {};
  let gleich = 0;                                            /* neu zeichnen, sobald die Bilder da sind (gebündelt) */
  for (const n of ["erde", ...Object.values(TEIL)]) { const i = teile[n] = new Image(); i.onload = () => { cancelAnimationFrame(gleich); gleich = requestAnimationFrame(() => leinwand.isConnected && zeichne()); }; i.src = teilUrl(n); }

  const breite = () => karte[0].length;
  function merken() { rueck.push(karte.map((z) => z.slice())); if (rueck.length > 40) rueck.shift(); }
  function setze(cx, cy, c) {
    if (karte[cy][cx] === c) return;
    if (c === "S" && ebeneJetzt !== "haupt") { hinweis("🙂 Der Start gehört in die Hauptkarte."); ton("fehler"); return; }   /* 8.0.156 */
    if (c === "S" || c === "Z") karte.forEach((z) => z.forEach((v, i) => { if (v === c) z[i] = " "; }));   /* Start und Ziel gibt es nur einmal */
    karte[cy][cx] = c; geaendert = true; sicher = "";
  }
  function zeichne() {
    if (x < links + 2) links = x - 2;                          /* Kamera folgt dem Zeiger */
    if (x > links + SICHTBAR - 3) links = x - SICHTBAR + 3;
    links = Math.max(0, Math.min(breite() - SICHTBAR, links));
    g.fillStyle = EBENEN.find((e) => e[0] === ebeneJetzt)[2]; g.fillRect(0, 0, leinwand.width, leinwand.height);
    g.textAlign = "center"; g.textBaseline = "middle"; g.font = `${Math.round(zelle * 0.78)}px ${ZEICHEN}`;
    for (let yy = 0; yy < HOEHE; yy++) for (let i = 0; i < SICHTBAR; i++) {
      const xx = links + i, c = karte[yy][xx];
      if (c === undefined) continue;
      const px = i * zelle, py = yy * zelle;
      const teil = c === "#" && karte[yy - 1]?.[xx] === "#" ? "erde" : TEIL[c], b_ = teil && teile[teil];
      if (b_?.complete && b_.naturalWidth) {
        g.drawImage(b_, 0, 0, b_.naturalHeight, b_.naturalHeight, px, py, zelle, zelle);      /* bei Streifen das erste Bild */
        g.strokeStyle = "rgba(0,0,0,.06)"; g.strokeRect(px + 0.5, py + 0.5, zelle - 1, zelle - 1); continue;
      }
      if (FARBE[c]) { g.fillStyle = FARBE[c]; g.fillRect(px, py, zelle, zelle); }
      if (c === "#" && karte[yy - 1]?.[xx] !== "#") { g.fillStyle = "#5bbf6a"; g.fillRect(px, py, zelle, Math.max(3, zelle / 5)); }
      const sym = BAUSTEINE.find((b) => b[0] === c)?.[1];
      if (c === "/" || c === "\\") {                          /* Schräge als Dreieck */
        g.fillStyle = "#6b8e4e"; g.beginPath();
        if (c === "/") { g.moveTo(px, py + zelle); g.lineTo(px + zelle, py); g.lineTo(px + zelle, py + zelle); }
        else { g.moveTo(px, py); g.lineTo(px + zelle, py + zelle); g.lineTo(px, py + zelle); }
        g.fill();
      }
      if (sym && !OHNE_SYMBOL.includes(c)) { g.fillStyle = "#000"; g.fillText(sym, px + zelle / 2, py + zelle / 2 + 1); }
      g.strokeStyle = "rgba(0,0,0,.06)"; g.strokeRect(px + 0.5, py + 0.5, zelle - 1, zelle - 1);
    }
    if (zone === "feld") {                                     /* Zeiger: dicker Rahmen, beim Malen gelb */
      const px = (x - links) * zelle, py = y * zelle;
      g.lineWidth = 4; g.strokeStyle = pinsel ? "#ffcc00" : "#ff3b6b"; g.strokeRect(px + 2, py + 2, zelle - 4, zelle - 4);
      g.lineWidth = 1;
    }
    palette.querySelectorAll(".lb2-stein").forEach((k, i) => { k.classList.toggle("an", i === wahl); k.classList.toggle("gewaehlt", zone === "palette" && i === wahl); });
    palette.children[wahl]?.scrollIntoView({ block: "nearest", inline: "center" });   /* 8.0.151: eine Reihe, die mitrollt */
    knoepfe.querySelectorAll(".lb2-knopf").forEach((k, i) => k.classList.toggle("gewaehlt", zone === "knoepfe" && i === knopf));
    const [, sym, n] = BAUSTEINE[wahl];
    status.textContent = `${name ? "✏️ " + name : "Neues Level"}${geaendert ? " •" : ""}${ebeneJetzt !== "haupt" ? " · " + EBENEN.find((e) => e[0] === ebeneJetzt)[1] : ""} · Baustein: ${sym} ${n} · ${pinsel ? "✏️ Pinsel an – bewegen malt" : "OK setzt"} · Spalte ${x + 1}/${breite()}`;
    punkte.textContent = "";
  }
  function hinweis(text) { hilfe.textContent = text; }
  const STANDARD = "Pfeile bewegen · OK setzt (Pinsel) · ↓ Bausteine und Knöpfe · STOP zurück";
  hinweis(STANDARD);

  function startZielSicher() {
    karten[ebeneJetzt] = karte;
    const zurueck = karte; karte = karten.haupt;               /* Start und Ziel gehören in die Hauptkarte */
    startZielSicherHaupt();
    karte = zurueck;
  }
  function startZielSicherHaupt() {                                 /* fehlt Start oder Ziel, setzt der Editor sie auf den Boden */
    const boden = (cx) => { for (let yy = 1; yy < HOEHE; yy++) if ("#=-".includes(karte[yy][cx])) return yy - 1; return 8; };
    if (!karte.some((z) => z.includes("S"))) { const cx = 1; karte[boden(cx)][cx] = "S"; }
    if (!karte.some((z) => z.includes("Z"))) { const cx = breite() - 2; karte[boden(cx)][cx] = "Z"; }
  }
  const alsText = (k = karte) => k.map((z) => z.join(""));
  const ebenenText = () => {                                   /* nur Ebenen, in denen etwas steht */
    karten[ebeneJetzt] = karte;
    const aus = {};
    for (const a of ["himmel", "erde"]) if (karten[a] && karten[a].some((z) => z.some((c) => c !== " " && c !== "#"))) aus[a] = alsText(karten[a]);
    return aus;
  };
  function ebeneWechseln(neu) {
    karten[ebeneJetzt] = karte;
    ebeneJetzt = neu;
    if (!karten[neu]) karten[neu] = neueEbene(neu, karten.haupt[0].length);
    karte = karten[neu]; rueck = []; x = Math.min(x, karte[0].length - 1);
    hinweis(neu === "himmel" ? "☁️ Himmel: Hierher kommt Franzi, wenn sie oben aus dem Level klettert. Unten herausfallen = zurück."
      : neu === "erde" ? "🪨 Erde: Hierher fällt Franzi durch ein Erdloch ⬇️. Mit einer Leiter oben hinaus geht es zurück." : STANDARD);
    zeichne();
  }

  /* ---------------- Dialoge (Namen, Meine Level) */
  function auswahlDialog(titel, eintraege, beiOk, start = 0) {
    let i = start;
    const liste = eintraege.map((e) => el("div", { class: "lb2-wahl", text: e }));
    ebene.replaceChildren(el("div", { class: "lb2-dialog" }, el("h3", { text: titel }), el("div", { class: "lb2-wahlen" }, ...liste),
      el("p", { class: "lb2-klein", text: "← → wählen · OK · STOP zurück" })));
    ebene.hidden = false;
    const zeig = () => liste.forEach((k, n) => k.classList.toggle("gewaehlt", n === i));
    zeig();
    dialog = (t) => {
      if (t === "ArrowLeft" || t === "ArrowUp") { i = (i + liste.length - 1) % liste.length; zeig(); ton("bewegen"); }
      else if (t === "ArrowRight" || t === "ArrowDown") { i = (i + 1) % liste.length; zeig(); ton("bewegen"); }
      else if (t === "Enter" || t === " ") { schliesseDialog(); beiOk(i); }
      else if (t === "Escape" || t === "Backspace") schliesseDialog();
      return true;
    };
  }
  function schliesseDialog() { dialog = null; ebene.hidden = true; ebene.replaceChildren(); zeichne(); }
  /* 8.0.152: Namen eintippen - erste Reihe: ein paar Vorschläge, darunter alle Buchstaben */
  function namenDialog(titel, start, beiOk) {
    const box = el("div", { class: "lb2-dialog lb2-namen" });
    ebene.replaceChildren(box); ebene.hidden = false;
    const vorschlaege = [...NAMEN].sort(() => Math.random() - 0.5).slice(0, 4).map((n) => ["💡 " + n, n]);
    dialog = namensTastatur(box, { titel, start, max: 24, vorschlaege,
      hinweis: "Pfeile wählen · OK nimmt den Buchstaben · STOP löscht · ✔ Fertig speichert",
      ok: (n) => { schliesseDialog(); beiOk(n); }, abbruch: schliesseDialog });
  }

  async function speichern(neuerName, kopie = false) {
    startZielSicher();
    try {
      const r = await api.sende("/api/huepfen/kind-level", { datei: kopie ? "" : datei, name: neuerName, karte: alsText(karten.haupt), ebenen: ebenenText() });
      datei = r.datei; name = r.name || neuerName; geaendert = false;
      ton("sieg");
      hinweis(r.fehler?.length ? `💾 Gespeichert – aber noch nicht spielbar: ${r.fehler[0]}` : `💾 Gespeichert! Du findest „${name}“ im Menü von Franzi hüpft.`);
    } catch (e) { ton("fehler"); hinweis("⚠️ " + (e.message || "Speichern ging nicht.")); }
    zeichne();
  }
  async function meineLevel() {
    let stand;
    try { stand = await api.hole("/api/huepfen/kind-level"); } catch (e) { hinweis("⚠️ " + e.message); return; }
    if (!stand.level.length) { hinweis("Du hast noch kein Level gespeichert."); ton("fehler"); return; }
    const eintraege = [...stand.level.map((l) => "✏️ " + l.name), "🗑 Eins löschen …"];
    auswahlDialog("📂 Meine Level", eintraege, (i) => {
      if (i < stand.level.length) {
        const l = stand.level[i];
        karte = l.karte.map((z) => [...z.padEnd(BREITE_START, " ")]); datei = l.datei; name = l.name; geaendert = false; rueck = [];
        karten = { haupt: karte, himmel: l.ebenen?.himmel?.map((z) => [...z]) || null, erde: l.ebenen?.erde?.map((z) => [...z]) || null }; ebeneJetzt = "haupt";
        x = 3; y = 8; links = 0; zone = "feld"; hinweis(`„${name}“ geladen – weiterbauen!`); zeichne();
      } else {
        auswahlDialog("🗑 Welches löschen?", stand.level.map((l) => l.name), (j) => {
          const l = stand.level[j];
          auswahlDialog(`„${l.name}“ wirklich löschen?`, ["Nein", "Ja, löschen"], async (k) => {
            if (k !== 1) return;
            try { await api.sende("/api/huepfen/kind-level-loeschen", { datei: l.datei }); ton("ok"); hinweis(`„${l.name}“ ist gelöscht.`);
                  if (datei === l.datei) { datei = ""; name = ""; geaendert = true; } }
            catch (e) { hinweis("⚠️ " + e.message); }
          });
        });
      }
    });
  }
  function aktion(a) {
    if (a === "spielen") { startZielSicher(); zeichne(); spielen({ name: name || "Mein Level", karte: alsText(karten.haupt), ebenen: ebenenText() }); return; }
    if (a === "ebene") {
      const i = EBENEN.findIndex((e) => e[0] === ebeneJetzt);
      auswahlDialog("🌍 Welche Ebene bauen?", EBENEN.map((e) => e[1]), (j) => ebeneWechseln(EBENEN[j][0]), i);
      return;
    }
    if (a === "speichern") {
      if (!datei) { namenDialog("💾 Wie heißt dein Level?", name, (n) => speichern(n)); return; }
      auswahlDialog(`💾 „${name}“`, ["💾 Speichern", "✏️ Neuer Name", "📄 Als neues Level (Kopie)"], (i) => {
        if (i === 0) speichern(name);
        else if (i === 1) namenDialog("✏️ Wie soll dein Level heißen?", name, (n) => speichern(n));
        else namenDialog("📄 Wie heißt das neue Level?", name, (n) => speichern(n, true));
      });
      return;
    }
    if (a === "rueck") { if (rueck.length) { karte = rueck.pop(); geaendert = true; ton("bewegen"); } else ton("fehler"); zeichne(); return; }
    if (a === "neu") {
      auswahlDialog("🧹 Ganz neu anfangen?", ["Nein", "Ja, neues Level"], (i) => {
        if (i !== 1) return;
        merken(); karte = neueKarte(); karten = { haupt: karte, himmel: null, erde: null }; ebeneJetzt = "haupt";
        datei = ""; name = ""; geaendert = false; x = 3; y = 8; links = 0; zone = "feld"; zeichne();
      });
      return;
    }
    if (a === "laden") meineLevel();
  }

  function bewege(dx, dy) {
    x += dx; y += dy;
    if (x >= breite() && breite() < BREITE_MAX) {             /* rechts weiter: das Level wird länger */
      const boden = (yy) => (ebeneJetzt === "haupt" ? yy >= 9 : ebeneJetzt === "erde" && (yy <= 1 || yy >= 10));
      karte.forEach((z, yy) => z.push(...(boden(yy) ? "##########" : "          ")));
      hinweis("Das Level ist länger geworden ➡");
    }
    x = Math.max(0, Math.min(breite() - 1, x)); y = Math.max(0, Math.min(HOEHE - 1, y));
    if (pinsel) setze(x, y, BAUSTEINE[wahl][0]);
  }

  zeichne();
  const h = hafter();                                        /* 8.0.144: Aufräumen gesammelt */
  h.an(window, "resize", groesse);
  return {
    zeigen(text) { inhalt.replaceChildren(el("div", { class: "lb2" }, status, leinwand, palette, knoepfe, ebene)); groesse(); hinweis(text || STANDARD); zeichne(); },
    taste(t) {
      if (dialog) return dialog(t);
      if (t === "Escape" || t === "Backspace") {
        if (zone !== "feld") { zone = "feld"; zeichne(); return true; }
        if (geaendert && sicher !== "raus") { sicher = "raus"; hinweis("Noch nicht gespeichert! STOP nochmal = trotzdem raus · ↓ zu 💾 Speichern"); ton("fehler"); return true; }
        h.alles(); fertig(); return true;
      }
      if (zone === "feld") {
        if (t === "ArrowLeft") bewege(-1, 0);
        else if (t === "ArrowRight") bewege(1, 0);
        else if (t === "ArrowUp") bewege(0, -1);
        else if (t === "ArrowDown") { if (y === HOEHE - 1) { zone = "palette"; pinsel = false; } else bewege(0, 1); }
        else if (t === "Enter" || t === " ") {
          if (pinsel) pinsel = false;
          else { merken(); setze(x, y, BAUSTEINE[wahl][0]); pinsel = !"SZ".includes(BAUSTEINE[wahl][0]); ton("ok", { laut: 0.2 }); }
        } else return true;
      } else if (zone === "palette") {
        if (t === "ArrowLeft" || t === "ArrowRight") { wahl = (wahl + (t === "ArrowLeft" ? BAUSTEINE.length - 1 : 1)) % BAUSTEINE.length; ton("bewegen"); }
        else if (t === "ArrowUp") zone = "feld";
        else if (t === "ArrowDown") zone = "knoepfe";
        else if (t === "Enter" || t === " ") { zone = "feld"; ton("ok"); }
      } else {
        if (t === "ArrowLeft" || t === "ArrowRight") { knopf = (knopf + (t === "ArrowLeft" ? KNOEPFE.length - 1 : 1)) % KNOEPFE.length; ton("bewegen"); }
        else if (t === "ArrowUp") zone = "palette";
        else if (t === "Enter" || t === " ") { zeichne(); aktion(KNOEPFE[knopf][0]); return true; }
      }
      zeichne();
      return true;
    },
    stopp() { h.alles(); },
  };
}
