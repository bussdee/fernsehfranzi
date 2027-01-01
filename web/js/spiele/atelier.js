/* FernsehFranzi 9.2 - Franzis Modeatelier: Stoffe malen, Kleider nähen, Kunden glücklich machen, Modenschau.
 *
 * Ein Stoff ist eine Kachel (512 × 512), die nahtlos weiterläuft: Was am Rand hinausgeht, kommt gegenüber wieder herein. Genähte Stücke liegen als PNG auf dem
 * Gerät (abenteuer.py), Franzi trägt sie danach überall. Schnittmuster: atelier-schnitt.js. Neue Stempel und Schnitte bringen die Kunden mit. */
import { el, franzi, setzeFranzi, kleidungZuSachen, protokoll, stufe } from "../gemeinsam.js";
import { waehlbar, zeichen as symbol, knopf, seitenFokus, hilfe } from "../bausteine.js";
import { ton, hafter } from "./kern.js";
import { zeichen, motiveDa } from "./spielgrafik.js";
import { spielstand, feier, flaechen, malflaeche, bildLaden } from "./abenteuer.js";
import { rest as nochHeute, zaehle } from "./tagesmass.js";
import { SCHNITTE, schneidern, rahmen, stoffZu } from "./atelier-schnitt.js";
import { anziehen, passtZu } from "./atelier-kunden.js";

const W = 512;
/* Farbe, Name, Gruppe (so heißt sie bei den Kunden) */
export const FARBEN = [["#e8443a", "rot"], ["#ff8a2a", "orange"], ["#ffd046", "gelb"], ["#8ed14f", "grün"], ["#2f9a4a", "grün"], ["#46c8c0", "blau"], ["#2f8fe0", "blau"], ["#2b3f9a", "blau"],
  ["#7a4fc2", "lila"], ["#c08ae8", "lila"], ["#f0569a", "rosa"], ["#ffb3d1", "rosa"], ["#8a5630", "braun"], ["#e9cfa4", "beige"], ["#ffffff", "weiß"], ["#2b2430", "schwarz"]];
/* Farbtupfer auf den Wunschzetteln */
const TUPFER = { rot: "#e8443a", orange: "#ff8a2a", gelb: "#ffd046", "grün": "#5cb84a", blau: "#2f8fe0", lila: "#7a4fc2", rosa: "#f0569a", "weiß": "#ffffff" };
const WUNSCHFARBEN = Object.keys(TUPFER).filter((f) => f !== "weiß");
/* Stempel: Zeichen, Name in der Mehrzahl, ab wie vielen glücklichen Kunden */
export const STEMPEL = [["⭐", "Sterne", 0], ["❤", "Herzen", 0], ["🌸", "Blüten", 0], ["🍓", "Erdbeeren", 1], ["🐟", "Fische", 2], ["🌙", "Monde", 4], ["🍀", "Kleeblätter", 6], ["⚡", "Blitze", 8],
  ["🦋", "Schmetterlinge", 10], ["❄", "Schneeflocken", 12], ["🍕", "Pizzas", 14], ["🐞", "Marienkäfer", 16], ["🚀", "Raketen", 18], ["🌈", "Regenbögen", 21], ["👑", "Kronen", 25], ["🦄", "Einhörner", 30],
  ["🎈", "Luftballons", 34], ["🐬", "Delfine", 38], ["🎸", "Gitarren", 42], ["🍄", "Pilze", 46], ["🦖", "Dinos", 50], ["🎂", "Torten", 55], ["🦉", "Eulen", 60], ["🤖", "Roboter", 66], ["🦜", "Papageien", 72], ["💖", "Funkelherzen", 80], ["🐉", "Drachen", 90], ["🐼", "Pandas", 100], ["🌻", "Sonnenblumen", 110], ["⛵", "Segelboote", 120]];
const SCHNITT_AB = { shirt: 0, bommel: 0, poster: 0, kappe: 3, umhang: 5, zipfel: 9, krone: 20, kleid: 28, pirat: 36, fluegel: 48 };
const KUNDEN_AM_TAG = 5, SCHAU_AM_TAG = 1;
const KUNDEN = [["🐰", "Hase Hoppel"], ["🦊", "Fuchs Ferdi"], ["🦉", "Eule Ella"], ["🐻", "Bär Bruno"], ["🐸", "Frosch Quaki"], ["🐼", "Panda Pia"], ["🦁", "Löwe Leo"], ["🐧", "Pinguin Pit"], ["🐵", "Äffchen Momo"], ["🐱", "Katze Mia-Mau"],
  ["🐶", "Hund Wuschel"], ["🦄", "Einhorn Stella"], ["🐭", "Maus Mimi"], ["🐷", "Schwein Rosa"],
  ["🐢", "Schildkröte Tilda"], ["🐙", "Krake Kuno"], ["🐲", "Drache Funki"], ["👻", "Gespenst Huibuh"], ["🤖", "Roboter Blip"], ["🧚", "Fee Flora"], ["🦖", "Dino Rex"], ["🦜", "Papagei Polly"], ["🦝", "Waschbär Willi"], ["👽", "Außerirdischer Zib"], ["🧙", "Zauberer Zappo"], ["🦔", "Igel Igor"]];
/* Modenschau: Motto, Farben, Stempel, die dazu passen */
const MOTTOS = [["Blumenwiese", ["grün", "gelb", "rosa"], ["🌸", "🍀", "🦋", "🐞", "🍓"], "natur-sommer"], ["Unter Wasser", ["blau", "weiß"], ["🐟"], "meer"], ["Sternennacht", ["lila", "blau", "gelb"], ["⭐", "🌙", "🚀"], "weltall"],
  ["Regenbogenfest", ["rot", "orange", "gelb", "grün", "blau", "lila"], ["🌈", "🦄", "❤"], "buehne"], ["Winterzauber", ["weiß", "blau"], ["❄", "⭐"], "natur-winter"], ["Leckerschmecker", ["rot", "orange", "gelb"], ["🍓", "🍕"], "buehne"],
  ["Urwald-Party", ["grün", "orange", "gelb"], ["🦜", "🦋", "🦖", "🍀"]], ["Königlicher Ball", ["lila", "gelb", "rosa"], ["👑", "💖", "⭐"]], ["Rocknacht", ["rot", "blau", "lila"], ["🎸", "⚡", "⭐"]], ["Geburtstagsfest", ["rosa", "gelb", "blau"], ["🎂", "🎈", "🍓"]],
  ["Zauberwald", ["grün", "lila", "rot"], ["🍄", "🦉", "🐉", "🦄"]], ["Zukunft 3000", ["weiß", "blau", "lila"], ["🤖", "🚀", "⚡"]], ["Liebesbrief", ["rosa", "rot", "weiß"], ["❤", "💖", "🌸"]], ["Sommerferien", ["blau", "gelb", "orange"], ["🐬", "🐟", "🎈"]]];
const TEIL_NAME = { shirt: "Pulli", bommel: "Bommelmütze", kappe: "Kappe", zipfel: "Zauberhut", umhang: "Umhang", krone: "Krone", kleid: "Kleid", pirat: "Piratenhut", fluegel: "Flügel", poster: "Poster" };
const EINEN = { shirt: "einen Pulli", bommel: "eine Bommelmütze", kappe: "eine Kappe", zipfel: "einen Zauberhut", umhang: "einen Umhang", krone: "eine Krone", kleid: "ein Kleid", pirat: "einen Piratenhut", fluegel: "Flügel" };

const leinwand = () => { const c = document.createElement("canvas"); c.width = c.height = W; return c; };
/** Drei Stoffballen, die immer da sind */
function ballen(art) {
  const c = leinwand(), g = c.getContext("2d");
  if (art === "punkte") { g.fillStyle = "#e8443a"; g.fillRect(0, 0, W, W); g.fillStyle = "#fff"; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { g.beginPath(); g.arc(64 + i * 128, 64 + j * 128, 32, 0, 7); g.fill(); } }
  if (art === "streifen") { g.fillStyle = "#2f8fe0"; g.fillRect(0, 0, W, W); g.fillStyle = "#ffd046"; for (let i = 0; i < 4; i++) g.fillRect(i * 128, 0, 56, W); }
  if (art === "karo") { g.fillStyle = "#8ed14f"; g.fillRect(0, 0, W, W); g.fillStyle = "rgba(255,255,255,.55)"; for (let i = 0; i < 4; i++) { g.fillRect(i * 128, 0, 56, W); g.fillRect(0, i * 128, W, 56); } }
  return c;
}
/** Welche Farben hat ein Bild? {gruppe: Anteil 0..1} */
export function farbanteile(bild) {
  const c = document.createElement("canvas"); c.width = c.height = 48; const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(bild, 0, 0, 48, 48);
  const d = g.getImageData(0, 0, 48, 48).data, aus = {}, rgb = FARBEN.map(([f, n]) => [parseInt(f.slice(1, 3), 16), parseInt(f.slice(3, 5), 16), parseInt(f.slice(5), 16), n]);
  let zahl = 0;
  for (let i = 0; i < d.length; i += 4) {
    if (d[i + 3] < 128) continue;
    let gut = null, best = 1e9; for (const f of rgb) { const a = (d[i] - f[0]) ** 2 + (d[i + 1] - f[1]) ** 2 + (d[i + 2] - f[2]) ** 2; if (a < best) { best = a; gut = f[3]; } }
    aus[gut] = (aus[gut] || 0) + 1; zahl++;
  }
  for (const k of Object.keys(aus)) aus[k] = Math.round(aus[k] / zahl * 100) / 100;
  return aus;
}

export default {
  titel: "Franzis Modeatelier", symbol: "🧵",
  oeffne(box, api) {
    const wurzel = el("div", { class: "b-wurzel ab at" }), aussen = hafter();
    box.append(wurzel);
    let S = null, werke = [], traegt = {}, ansicht = null, karte = null, tot = false, basis = [], probe = null;
    const url = (id) => `/api/atelier/bild?id=${id}`;
    const nimm = (d) => { werke = d.werke; traegt = d.traegt; };
    const info = (id) => S.d.info[id] || {};
    const sachen = (dazu = {}) => ({ ...kleidungZuSachen(basis.filter((x) => !x.startsWith("eigen:"))), ...Object.fromEntries(["shirt", "hut", "umhang"].filter((a) => traegt[a]).map((a) => ["eigen_" + a, url(traegt[a])])), ...dazu });
    const franziNeu = () => setzeFranzi(sachen());
    const frei = (ab) => S.d.kunden >= ab;
    const fehler = (e) => { api.hinweis(e.message || "Das hat nicht geklappt."); ton("fehler"); };

    function seite(klasse, kopf, inhalt, fuss = [["OK", "auswählen"], ["STOP", "zurück"]]) {
      ansicht?.ende?.(); karte?.zu(); karte = null; ansicht = null; flaechen().frei(wurzel); if (probe) probe.width = probe.height = 0; probe = null;
      wurzel.className = "b-wurzel ab at " + klasse;
      wurzel.replaceChildren(el("div", { class: "ab-seite" }, el("header", { class: "ab-kopf" }, el("div", {}, el("h1", { text: kopf[0] }), kopf[1] ? el("p", { text: kopf[1] }) : null), kopf[2] ? el("div", { class: "ab-marke", text: kopf[2] }) : null), ...inhalt, hilfe(...fuss)));
      const f = seitenFokus(wurzel, { ton });
      f.waehle(wurzel.querySelector("[data-start]") || wurzel.querySelector("[data-f]"));
      return f;
    }

    /* ---------------------------------------------------------------- Eingang */
    function eingang(start = "stoff") {
      const tuer = (id, sym, name, text, tun, zu = "") => { const k = waehlbar(el("button", { class: "at-tuer" + (zu ? " zu" : "") }, el("i", { text: zu ? "🔒" : sym }), el("b", { text: name }), el("span", { text: zu || text })), zu ? () => { ton("fehler"); api.hinweis(zu); } : tun, { name }); if (id === start) k.dataset.start = "1"; return k; };
      const f = seite("at-eingang", ["Franzis Modeatelier", "Mal einen Stoff und näh etwas daraus.", `😊 ${S.d.kunden} glückliche Kunden`], [el("div", { class: "at-laden" }, el("div", { class: "at-podest" }, franzi("froh", "", sachen())),
        el("div", { class: "at-tueren" }, tuer("stoff", "🎨", "Stoff malen", "Eigene Muster mit Pinsel und Stempel", () => malen()), tuer("naehen", "🧵", "Nähen", "Aus Stoff wird Kleidung", () => naehen()),
          tuer("schrank", "👕", "Kleiderschrank", "Anziehen, aufhängen, aufräumen", () => schrank()), tuer("kunden", "🛎️", "Kunden", kundenRest() ? `${S.d.wuensche.length} warten schon` : "Morgen kommen wieder welche", () => kunden()),
          tuer("schau", "🌟", "Modenschau", schauRest() ? "Motto: " + motto()[0] : "Morgen: " + motto()[0], () => schau(), S.d.kunden < 3 ? "Erst 3 Kunden glücklich machen" : "")))]);
      ansicht = { taste: (t) => f.taste(t), haupt: true };
    }

    /* ---------------------------------------------------------------- Stoff malen */
    function malen(vorlage = null) {
      ansicht?.ende?.(); karte?.zu(); karte = null;
      const hh = hafter(), stoff = leinwand(), g = stoff.getContext("2d", { willReadFrequently: true });
      const z = { farbe: 0, stempel: 0, werkzeug: "pinsel", dick: 1, spiegel: 0, verlauf: [], stempelZahl: {}, letzter: null, teil: "shirt", geaendert: false };
      if (vorlage) g.drawImage(vorlage.bild, 0, 0, W, W); else { g.fillStyle = "#fffaf0"; g.fillRect(0, 0, W, W); }
      if (vorlage) Object.assign(z.stempelZahl, info(vorlage.id).stempel || {});
      const zeiger = el("canvas", { width: W, height: W }), gz = zeiger.getContext("2d"), feld = el("div", { class: "at-feld" }, stoff, zeiger), probe = el("div", { class: "at-probe" });
      const DICKEN = [10, 24, 54], GROSS = [54, 92, 150];
      const taste = (name, sym, tun, klasse = "") => waehlbar(el("button", { class: "at-werkzeug " + klasse }, sym, el("span", { text: name })), tun, { name });
      const zk = (t) => el("em", { text: t });
      const werkzeug = (w) => { z.werkzeug = w; ton("ok"); zeigen(); };
      const spiegelBild = ["Einmal", "Gespiegelt", "Stern"];
      const K = { pinsel: taste("Pinsel", zk("🖌️"), () => werkzeug("pinsel")), stempel: taste("Stempel", zk("⭐"), () => werkzeug("stempel")), grund: taste("Grundfarbe", zk("🪣"), () => { werkzeug("grund"); }), dick: taste("Größe", el("i", { class: "at-dick" }), () => { z.dick = (z.dick + 1) % 3; ton("bewegen"); zeigen(); }),
        spiegel: taste("", zk("🪞"), () => { z.spiegel = (z.spiegel + 1) % 3; ton("bewegen"); zeigen(); }), zurueck: taste("Zurück", symbol("zurueck"), () => zurueck()) };
      const palette = el("div", { class: "at-palette" });
      const fertig = knopf("Stoff ist fertig", () => speichern(), "at-fertig");
      const teile = el("div", { class: "at-teile" }, ...["shirt", "bommel", "umhang"].map((t) => { const k = waehlbar(el("button", { class: "at-teil", text: TEIL_NAME[t] }), () => { z.teil = t; ton("bewegen"); anprobe(); }, { name: TEIL_NAME[t] }); k.dataset.teil = t; return k; }));
      const flaeche = waehlbar(feld, () => insFeld(), { name: "Malen" });
      wurzel.className = "b-wurzel ab at at-malen";
      wurzel.replaceChildren(el("nav", { class: "at-werkzeuge" }, el("h1", { text: "Stoff malen" }), ...Object.values(K)), el("div", { class: "at-mitte" }, flaeche, palette), el("aside", { class: "at-rechts" }, probe, teile, fertig));
      const fokus = seitenFokus(wurzel, { ton });

      function paletteZeigen() {
        const war = palette.contains(fokus.jetzt()) ? [...palette.children].indexOf(fokus.jetzt()) : -1, st = z.werkzeug === "stempel";
        palette.classList.toggle("stempel", st);
        palette.replaceChildren(...(st ? STEMPEL.map(([s, n, ab], i) => waehlbar(el("button", { class: "at-farbe motiv" + (frei(ab) ? "" : " zu") + (i === z.stempel ? " an" : ""), text: frei(ab) ? s : "🔒" }), () => { if (!frei(ab)) { ton("fehler"); api.hinweis(`${n} gibt es nach ${ab} glücklichen Kunden.`); return; } z.stempel = i; ton("ok"); zeigen(); }, { name: n }))
          : FARBEN.map(([f, n], i) => waehlbar(el("button", { class: "at-farbe" + (i === z.farbe ? " an" : ""), style: `--f: ${f}` }), () => { z.farbe = i; ton("ok"); if (z.werkzeug === "grund") grundieren(); zeigen(); }, { name: n }))));
        if (war >= 0) fokus.waehle(palette.children[Math.min(war, palette.children.length - 1)]);
      }
      function zeigen() {
        for (const w of ["pinsel", "stempel", "grund"]) K[w].classList.toggle("an", z.werkzeug === w);
        K.spiegel.querySelector("span").textContent = spiegelBild[z.spiegel]; K.dick.querySelector("i").style.cssText = `--d: ${[1.6, 2.8, 4.4][z.dick]}rem; --f: ${FARBEN[z.farbe][0]}`;
        K.stempel.querySelector("em").textContent = STEMPEL[z.stempel][0];
        paletteZeigen(); spitze(ma.x, ma.y);
      }
      const merken = () => { z.verlauf.push({ b: g.getImageData(0, 0, W, W), s: { ...z.stempelZahl } }); if (z.verlauf.length > 12) z.verlauf.shift(); z.geaendert = true; };
      function zurueck() { const v = z.verlauf.pop(); if (!v) { ton("fehler"); return; } g.putImageData(v.b, 0, 0); z.stempelZahl = v.s; ton("bewegen"); anprobe(); }
      function grundieren() { merken(); g.fillStyle = FARBEN[z.farbe][0]; g.fillRect(0, 0, W, W); z.stempelZahl = {}; anprobe(); }
      /* alle Stellen, an denen ein Punkt landet: gespiegelt und über den Rand hinweg (damit das Muster nahtlos weiterläuft) */
      const orte = (x, y) => (z.spiegel === 0 ? [[x, y, 0]] : z.spiegel === 1 ? [[x, y, 0], [W - x, y, 0], [x, W - y, 0], [W - x, W - y, 0]]
        : [0, 1, 2, 3, 4, 5].map((i) => { const a = i * Math.PI / 3, dx = x - W / 2, dy = y - W / 2; return [W / 2 + dx * Math.cos(a) - dy * Math.sin(a), W / 2 + dx * Math.sin(a) + dy * Math.cos(a), a]; }));
      const nahtlos = (rand, tun) => { for (const dx of [-W, 0, W]) for (const dy of [-W, 0, W]) tun(dx, dy, rand); };
      function linie(ax, ay, bx, by, d) {
        const a = orte(ax, ay), b = orte(bx, by);
        g.strokeStyle = FARBEN[z.farbe][0]; g.lineWidth = d; g.lineCap = "round";
        a.forEach(([px, py], i) => nahtlos(d, (dx, dy, r) => { const x1 = px + dx, y1 = py + dy, x2 = b[i][0] + dx, y2 = b[i][1] + dy; if (Math.max(x1, x2) < -r || Math.min(x1, x2) > W + r || Math.max(y1, y2) < -r || Math.min(y1, y2) > W + r) return; g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2 + 0.01, y2); g.stroke(); }));
      }
      function stempeln(x, y) {
        const [s] = STEMPEL[z.stempel], p = GROSS[z.dick];
        for (const [px, py, a] of orte(x, y)) nahtlos(p * 0.7, (dx, dy, r) => { const x1 = px + dx, y1 = py + dy; if (x1 < -r || x1 > W + r || y1 < -r || y1 > W + r) return; g.save(); g.translate(x1, y1); g.rotate(a); zeichen(g, s, 0, 0, p); g.restore(); });
        z.stempelZahl[s] = (z.stempelZahl[s] || 0) + orte(x, y).length; ton("punkt");
      }
      const ma = malflaeche(feld, W, W, hh, {
        beginne(x, y, d, e) {
          if (e) { fokus.waehle(flaeche); z.stift = Date.now(); }
          if (z.werkzeug === "grund") { grundieren(); return false; }
          merken();
          if (z.werkzeug === "stempel") { stempeln(x, y); anprobe(); return false; }
          z.letzter = [x, y, DICKEN[z.dick] * d]; linie(x, y, x, y, z.letzter[2]); return true;
        },
        weiter(x, y, d) { const l = z.letzter; if (!l || Math.hypot(x - l[0], y - l[1]) < 1.5) return; const dick = l[2] + (DICKEN[z.dick] * d - l[2]) * 0.4; linie(l[0], l[1], x, y, dick); z.letzter = [x, y, dick]; },
        ende() { z.letzter = null; if (!ma.an) z.stift = Date.now(); anprobe(); },
        zeiger: (x, y) => spitze(x, y),
        raus: () => { fokus.waehle(flaeche); spitze(); },
      });
      function insFeld() { if (Date.now() - z.stift < 500) return; ma.aktiv(true); ton("ok"); }
      function spitze(x, y) {                                          /* was der nächste Druck malt */
        gz.clearRect(0, 0, W, W);
        if (x === undefined || !(ma?.an || feld.classList.contains("mit-zeiger"))) return;
        if (z.werkzeug === "stempel") { gz.globalAlpha = 0.6; zeichen(gz, STEMPEL[z.stempel][0], x, y, GROSS[z.dick]); gz.globalAlpha = 1; return; }
        gz.beginPath(); gz.arc(x, y, Math.max(7, DICKEN[z.dick] / 2), 0, 7); gz.fillStyle = z.werkzeug === "grund" ? "transparent" : FARBEN[z.farbe][0]; gz.fill(); gz.lineWidth = 3; gz.strokeStyle = "#2b1a14"; gz.stroke(); gz.lineWidth = 1.5; gz.strokeStyle = "#fff"; gz.stroke();
      }
      let uhr = 0;
      function anprobe() {
        for (const k of teile.children) k.classList.toggle("an", k.dataset.teil === z.teil);
        uhr ||= setTimeout(() => { uhr = 0; if (tot) return; const art = SCHNITTE[z.teil].art; probe.replaceChildren(franzi("froh", "", { ...sachen(), eigen_shirt: "", eigen_hut: "", eigen_umhang: "", ["eigen_" + art]: schneidern(z.teil, stoff).toDataURL() })); }, 260);
      }
      async function speichern() {
        if (!z.geaendert && !vorlage) { ton("fehler"); api.hinweis("Mal erst etwas auf den Stoff."); fokus.waehle(flaeche); return; }
        try {
          const d = await api.sende("/api/atelier/werk", { art: "stoff", bild: stoff.toDataURL("image/png") });
          nimm(d); S.d.info[d.werk] = { farben: farbanteile(stoff), stempel: z.stempelZahl }; S.sichern();
          const neu = await S.melden("stoff-1");
          if (tot) return;
          karte = feier(wurzel, { titel: "Ein neuer Stoff!", text: "Er liegt jetzt im Regal.", neu, bild: stoffRolle(stoff), jubel: true, knoepfe: [["Gleich nähen", () => naehen(d.werk)], ["Noch einen malen", () => malen()], ["Zum Eingang", () => eingang("naehen")]] });
        } catch (e) { fehler(e); }
      }
      zeigen(); anprobe(); fokus.waehle(flaeche);
      motiveDa(STEMPEL.map((s) => s[0]).join("")).then(() => { if (!tot) zeigen(); });
      ansicht = {
        ende() { hh.alles(); clearTimeout(uhr); uhr = 1; },
        taste(t) {
          if (t === "F18") { zurueck(); return true; }
          if (t === "F19") { z.werkzeug = z.werkzeug === "stempel" ? "pinsel" : "stempel"; ton("bewegen"); zeigen(); return true; }
          if (ma.an) return ma.taste(t);
          if (t === "Escape" || t === "Backspace") {
            if (!z.geaendert) { eingang("stoff"); return true; }
            karte = feier(wurzel, { titel: "Stoff speichern?", gesicht: "froh", jubel: false, bild: stoffRolle(stoff), knoepfe: [["Speichern", () => { karte.zu(); karte = null; speichern(); }], ["Weiter malen", () => { karte.zu(); karte = null; }], ["Wegwerfen", () => eingang("stoff")]] });
            return true;
          }
          return fokus.taste(t);
        },
        pruefen: { z, stoff, ma, zeigen },
      };
    }

    function stoffRolle(bild) {                                          /* Stoffballen mit Rolle und Falten */
      const c = el("canvas", { width: 360, height: 360 }), g = c.getContext("2d");
      const m = g.createPattern(bild, "repeat"); m.setTransform(new DOMMatrix().scaleSelf(0.5));
      g.lineJoin = "round"; g.lineWidth = 8; g.strokeStyle = "#4a1808";
      g.beginPath(); g.moveTo(40, 96); g.lineTo(320, 96); g.lineTo(320, 300); for (let i = 0; i < 7; i++) g.lineTo(320 - i * 40 - 20, i % 2 ? 300 : 326), g.lineTo(320 - (i + 1) * 40, 300); g.closePath(); g.fillStyle = m; g.fill();
      const v = g.createLinearGradient(40, 0, 320, 0); for (let i = 0; i <= 6; i++) v.addColorStop(i / 6, i % 2 ? "rgba(50,14,30,.20)" : "rgba(255,250,230,.12)"); g.fillStyle = v; g.fill(); g.stroke();
      const w = g.createLinearGradient(0, 40, 0, 112); w.addColorStop(0, "rgba(255,255,240,.55)"); w.addColorStop(0.5, "rgba(255,255,240,0)"); w.addColorStop(1, "rgba(50,14,30,.42)");
      g.beginPath(); g.roundRect(26, 38, 308, 76, 30); g.fillStyle = m; g.fill(); g.fillStyle = w; g.fill(); g.stroke();
      g.beginPath(); g.ellipse(326, 76, 16, 36, 0, 0, 7); g.fillStyle = "#e0a662"; g.fill(); g.stroke(); g.beginPath(); g.ellipse(326, 76, 5, 12, 0, 0, 7); g.fillStyle = "#4a1808"; g.fill();
      return c;
    }
    async function stoffe() {
      const eigene = await Promise.all(werke.filter((w) => w.art === "stoff").reverse().map(async (w) => ({ id: w.id, bild: await bildLaden(url(w.id)) })));
      return [...eigene.filter((s) => s.bild), ...["punkte", "streifen", "karo"].map((a) => ({ id: "ballen-" + a, bild: ballen(a), fest: true }))];
    }

    /* ---------------------------------------------------------------- Nähen: Stoff und Schnitt wählen, Naht läuft, fertig */
    async function naehen(stoffId = null, wunsch = null) {
      const alle = await stoffe();
      if (tot) return;
      let st = alle.find((s) => s.id === stoffId) || alle[0], teil = wunsch?.teil || "shirt", laeuft = false;
      const vorschau = el("div", { class: "at-podest" });
      const regal = el("div", { class: "at-regal", "data-rollt": "" }, ...alle.map((s) => { const k = waehlbar(el("button", { class: "at-stoff" }, stoffRolle(s.bild)), () => { st = s; ton("ok"); zeige(); }, { name: "Stoff" }); k.dataset.id = s.id; if (s === st) k.dataset.start = "1"; return k; }));
      const schnitte = el("div", { class: "at-schnitte" }, ...Object.keys(SCHNITT_AB).map((t) => { const auf = frei(SCHNITT_AB[t]), k = waehlbar(el("button", { class: "at-schnitt" + (auf ? "" : " zu") }, el("canvas", { width: 200, height: 200 }), el("span", { text: auf ? TEIL_NAME[t] : `ab ${SCHNITT_AB[t]} 😊` })), () => { if (!auf) { ton("fehler"); api.hinweis(`Den Schnitt bringt der ${SCHNITT_AB[t]}. glückliche Kunde mit.`); return; } teil = t; ton("ok"); zeige(); }, { name: TEIL_NAME[t] }); k.dataset.teil = t; return k; }));
      const los = knopf("Nähen!", () => naht(), "at-los");
      const f = seite("at-naehen", ["Nähen", wunsch ? `${wunsch.name} möchte ${EINEN[wunsch.teil]}.` : "Such einen Stoff und einen Schnitt aus."], [el("div", { class: "at-tisch" }, regal, el("div", { class: "at-naehen-mitte" }, schnitte, los), vorschau)]);
      function fertigBild() { return teil === "poster" ? rahmen(st.bild) : schneidern(teil, st.bild); }
      function zeige() {
        for (const k of regal.children) k.classList.toggle("an", k.dataset.id === st.id);
        for (const k of schnitte.children) { k.classList.toggle("an", k.dataset.teil === teil); const g = k.firstElementChild.getContext("2d"); g.clearRect(0, 0, 200, 200); const b = k.dataset.teil === "poster" ? rahmen(st.bild) : schneidern(k.dataset.teil, st.bild); if (k.classList.contains("zu")) g.globalAlpha = 0.25; const hut = SCHNITTE[k.dataset.teil]?.art === "hut"; if (hut) g.drawImage(b, 56, 0, 440, 230, 6, 44, 188, 98); else g.drawImage(b, 0, 0, b.width, b.height, 6, 6, 188, 188); g.globalAlpha = 1; }
        const b = fertigBild();
        vorschau.replaceChildren(teil === "poster" ? el("img", { class: "at-poster", src: b.toDataURL(), alt: "" }) : franzi("froh", "", { ...sachen(), ["eigen_" + SCHNITTE[teil].art]: b.toDataURL() }));
      }
      /** Die Nadel fährt einmal um das Stück: kurz zusehen, dann ist es da */
      async function naht() {
        if (laeuft) return; laeuft = true;
        const b = fertigBild(), stand = el("canvas", { width: 512, height: 512, class: "at-naht" }), g = stand.getContext("2d");
        vorschau.replaceChildren(stand); let n = 0;
        const schritte = stufe() === "aus" ? 1 : 40;
        await new Promise((ok) => {
          const uhr = aussen.intervall(() => {
            n++; const w = n / schritte; if (n % 3 === 1) ton("anschlag", { faktor: 2 + (n % 2) * 0.3, laut: 0.05 });
            g.clearRect(0, 0, 512, 512); g.globalAlpha = 0.25; g.drawImage(b, 0, 0, 512, 512); g.globalAlpha = 1;
            g.save(); g.beginPath(); g.moveTo(256, 256); g.arc(256, 256, 400, -Math.PI / 2, -Math.PI / 2 + w * Math.PI * 2); g.closePath(); g.clip(); g.drawImage(b, 0, 0, 512, 512); g.restore();
            const a = -Math.PI / 2 + w * Math.PI * 2, x = 256 + Math.cos(a) * 200, y = 256 + Math.sin(a) * 200 + (n % 2) * 10;
            g.lineWidth = 12; g.lineCap = "round"; g.strokeStyle = "#4a1808"; g.beginPath(); g.moveTo(x, y); g.lineTo(x + 16, y - 84); g.stroke(); g.lineWidth = 5; g.strokeStyle = "#e6ebf5"; g.stroke();
            if (n >= schritte) { uhr(); ok(); }
          }, 32);
        });
        if (tot) return;
        try {
          const art = teil === "poster" ? "poster" : SCHNITTE[teil].art;
          const d = await api.sende("/api/atelier/werk", { art, name: TEIL_NAME[teil], bild: b.toDataURL("image/png") });
          nimm(d); const quelle = st.fest ? { farben: farbanteile(st.bild), stempel: {} } : info(st.id);
          S.d.info[d.werk] = { ...quelle, teil, stoff: st.id }; S.sichern();
          if (wunsch) { laeuft = false; anprobieren(wunsch, d.werk); return; }
          if (art === "poster") { nimm(await api.sende("/api/atelier/tragen", { art, id: d.werk })); } else { nimm(await api.sende("/api/atelier/tragen", { art, id: d.werk })); franziNeu(); }
          const neu = art === "poster" ? await S.melden("poster-1") : [];
          if (tot) return;
          karte = feier(wurzel, { titel: "Fertig!", text: art === "poster" ? "Dein Poster hängt jetzt in Franzis Zimmer, sobald du es dort aufstellst." : "Franzi hat es gleich angezogen.", neu, bild: art === "poster" ? el("img", { src: b.toDataURL(), alt: "" }) : franzi("jubel", "", sachen()),
            knoepfe: [["Noch etwas nähen", () => naehen(st.id)], ["Neuen Stoff malen", () => malen()], ["Zum Eingang", () => eingang("schrank")]] });
        } catch (e) { fehler(e); zeige(); }
        laeuft = false;
      }
      zeige();
      ansicht = { taste: (t) => { if (laeuft) return true; if (t === "Escape" || t === "Backspace") { if (wunsch) kunden(); else eingang("naehen"); return true; } return f.taste(t); } };
    }

    /* ---------------------------------------------------------------- Kleiderschrank */
    function schrank(platz = 0) {
      const teile = werke.filter((w) => w.art !== "stoff").reverse(), rolle = werke.filter((w) => w.art === "stoff").reverse(), alle = [...teile, ...rolle];
      const puppe = el("div", { class: "at-podest" }, franzi("froh", "", sachen()));
      const karten = alle.map((w, i) => {
        const k = waehlbar(el("button", { class: "at-stueck" + (traegt[w.art] === w.id ? " an" : "") + (w.art === "hut" ? " hut" : "") }, el("img", { src: url(w.id), alt: "" }), el("span", { text: w.name })), () => stueck(w, i), { name: w.name });
        if (i === Math.min(platz, alle.length - 1)) k.dataset.start = "1"; return k;
      });
      const f = seite("at-schrank", ["Kleiderschrank", `${alle.length} von 60 Plätzen belegt`], [el("div", { class: "at-laden" }, puppe, alle.length ? el("div", { class: "at-stange", "data-rollt": "" }, ...karten) : el("div", { class: "at-leer" }, el("p", { text: "Hier hängt noch nichts." }), knopf("Etwas nähen", () => naehen())))]);
      ansicht = { taste: (t) => { if (t === "Escape" || t === "Backspace") { eingang("schrank"); return true; } return f.taste(t); } };
    }
    function stueck(w, platz) {
      const an = traegt[w.art] === w.id, zurueck = () => { karte.zu(); karte = null; schrank(platz); };
      const tun = async (weg, daten) => { try { nimm(await api.sende(weg, daten)); franziNeu(); ton("ok"); zurueck(); } catch (e) { fehler(e); } };
      const anziehen = w.art === "stoff" ? ["Damit nähen", () => naehen(w.id)] : w.art === "poster" ? [an ? "Hängt schon" : "In Franzis Zimmer hängen", () => tun("/api/atelier/tragen", { art: w.art, id: w.id })] : [an ? "Ausziehen" : "Anziehen", () => tun("/api/atelier/tragen", { art: w.art, id: an ? "" : w.id })];
      karte = feier(wurzel, { titel: w.name, jubel: false, bild: el("img", { src: url(w.id), alt: "" }), knoepfe: [anziehen, ...(w.art === "stoff" ? [["Weiter bemalen", async () => { const b = await bildLaden(url(w.id)); if (b && !tot) malen({ id: w.id, bild: b }); }]] : []), ["Wegräumen", () => {
        karte.zu(); karte = feier(wurzel, { titel: `${w.name} wegwerfen?`, text: "Dann ist das Stück für immer weg.", jubel: false, gesicht: "traurig", knoepfe: [["Behalten", zurueck], ["Ja, weg damit", () => tun("/api/atelier/loeschen", { id: w.id })]] }); }], ["Zurück", zurueck]] });
    }

    /* ---------------------------------------------------------------- Kunden */
    const kundenRest = () => nochHeute(S.d, "kunden", KUNDEN_AM_TAG), schauRest = () => nochHeute(S.d, "schau", SCHAU_AM_TAG);
    /** Feierabend: genug für heute, morgen geht es weiter */
    const feierabend = (titel, text, zurueck) => { ton("ok"); karte?.zu(); karte = feier(wurzel, { titel, text, jubel: false, knoepfe: [["Stoff malen", () => malen()], ["Etwas nähen", () => naehen()], ["Zum Eingang", () => eingang(zurueck)]] }); };
    const wuerfel = (liste) => liste[Math.floor(Math.random() * liste.length)];
    function neuerWunsch() {
      const da = new Set(S.d.wuensche.map((w) => w.tier)), [tier, name] = wuerfel(KUNDEN.filter(([t]) => !da.has(t))), k = S.d.kunden;
      const teil = wuerfel(Object.keys(EINEN).filter((t) => frei(SCHNITT_AB[t]) && passtZu(tier, t))), farbe = wuerfel(WUNSCHFARBEN), w = { tier, name, teil, farben: [farbe] };
      if (k >= 2 && Math.random() < 0.75) w.stempel = wuerfel(STEMPEL.filter((s) => frei(s[2])))[0];
      if (k >= 7 && Math.random() < 0.5) w.farben.push(wuerfel(WUNSCHFARBEN.filter((f) => f !== farbe)));
      return w;
    }
    const wuenscheFuellen = () => { S.d.wuensche = S.d.wuensche.filter((w) => passtZu(w.tier, w.teil)); while (S.d.wuensche.length < 3) S.d.wuensche.push(neuerWunsch()); S.sichern(); };
    const satz = (w) => `Ich wünsche mir ${EINEN[w.teil]} in ${w.farben.join(" und ")}${w.stempel ? ` mit ${STEMPEL.find((s) => s[0] === w.stempel)[1].replace(/([^n])$/, "$1").replace(/e$/, "en").replace(/er$/, "ern")}` : ""}.`;
    /** 1 Herz fürs richtige Stück, dazu Farben und Stempel */
    function passt(w, id) {
      const i = info(id), f = w.farben.filter((x) => (i.farben?.[x] || 0) >= (w.farben.length > 1 ? 0.12 : 0.22)).length, s = !w.stempel || (i.stempel?.[w.stempel] || 0) >= 1;
      return i.teil !== w.teil ? 0 : 1 + (f === w.farben.length ? 1 : 0) + (s ? 1 : 0);
    }
    function kunden(platz = 0) {
      if (!kundenRest()) { feierabend("Feierabend!", `Heute sind ${KUNDEN_AM_TAG} Kunden glücklich geworden. Morgen kommen neue! Bis dahin kannst du schon Stoffe malen und nähen.`, "kunden"); return; }
      wuenscheFuellen();
      const karten = S.d.wuensche.map((w, i) => { const k = waehlbar(el("button", { class: "at-kunde" }, el("i", { text: w.tier }), el("b", { text: w.name }), el("p", { text: satz(w) }), el("div", { class: "at-wunsch" }, ...w.farben.map((f) => el("em", { style: `--f: ${TUPFER[f]}` })), w.stempel ? el("strong", { text: w.stempel }) : null, el("span", { text: TEIL_NAME[w.teil] }))), () => bedienen(w, i), { name: w.name }); if (i === platz) k.dataset.start = "1"; return k; });
      const naechster = STEMPEL.map((s) => [s[2], s[0]]).concat(Object.entries(SCHNITT_AB).map(([t, n]) => [n, "Schnitt: " + TEIL_NAME[t]])).filter(([n]) => n > S.d.kunden).sort((a, b) => a[0] - b[0])[0];
      const f = seite("at-kunden", ["Kunden", naechster ? `Noch ${naechster[0] - S.d.kunden} bis zur nächsten Überraschung: ${naechster[1]}` : "Du hast alle Stempel und Schnitte.", `😊 ${S.d.kunden}`], [el("div", { class: "at-tresen" }, ...karten)]);
      ansicht = { taste: (t) => { if (t === "Escape" || t === "Backspace") { eingang("kunden"); return true; } return f.taste(t); } };
    }
    function bedienen(w, i) {
      const passende = werke.filter((x) => info(x.id).teil === w.teil).reverse().slice(0, 4);
      const zu = () => { karte.zu(); karte = null; };
      karte = feier(wurzel, { titel: w.name, text: satz(w), jubel: false, bild: el("div", { class: "at-tier", text: w.tier }), knoepfe: [...(passende.length ? [["Etwas aus dem Schrank zeigen", () => { zu(); zeigen(w, i, passende); }]] : []), ["Neu nähen", () => naehen(null, { ...w, platz: i })], ["Erst einen Stoff malen", () => malen()], ["Jemand anderes", () => { S.d.wuensche.splice(i, 1); S.sichern(); zu(); kunden(i); }]] });
    }
    function zeigen(w, i, passende) {
      const f = seite("at-schrank", [w.name, satz(w)], [el("div", { class: "at-laden" }, el("div", { class: "at-tier gross", text: w.tier }), el("div", { class: "at-stange" }, ...passende.map((x) => waehlbar(el("button", { class: "at-stueck" + (x.art === "hut" ? " hut" : "") }, el("img", { src: url(x.id), alt: "" }), el("span", { text: x.name })), () => anprobieren({ ...w, platz: i }, x.id), { name: x.name }))))]);
      ansicht = { taste: (t) => { if (t === "Escape" || t === "Backspace") { kunden(i); return true; } return f.taste(t); } };
    }
    async function anprobieren(w, id) {
      const teil = info(id).teil || w.teil, bild = await bildLaden(url(id)), kunde = bild && !tot ? await anziehen(w.tier, teil, bild, ["shirt", "kleid"].includes(teil) ? stoffZu(teil, bild, await stoffe(), info(id).stoff) : null) : null;
      if (tot) return;
      const n = passt(w, id), zufrieden = n >= 2, vorher = S.d.kunden;
      if (zufrieden) { S.d.kunden++; zaehle(S.d, "kunden"); S.d.herzen += n; S.d.wuensche.splice(w.platz, 1); wuenscheFuellen(); }
      const frisch = zufrieden ? [...STEMPEL.filter((s) => s[2] === S.d.kunden).map((s) => `Neuer Stempel: ${s[0]} ${s[1]}`), ...Object.entries(SCHNITT_AB).filter(([, ab]) => ab === S.d.kunden).map(([t]) => `Neuer Schnitt: ${TEIL_NAME[t]}`)] : [];
      const neu = zufrieden ? await S.melden(...[5, 15, 30, 60, 100].map((z) => vorher < z && S.d.kunden >= z && `kunden-${z}`)) : [];
      if (tot) return;
      if (!zufrieden) ton("verloren");
      const text = n === 3 ? "„Genau so habe ich mir das vorgestellt!“" : zufrieden ? "„Das ist schön! Ich nehme es gern.“" : `„Hm. ${w.farben.length ? `Ich hätte es gern mit mehr ${w.farben.join(" und ")}.` : ""}“`;
      karte?.zu();
      karte = feier(wurzel, { titel: n === 3 ? "Volltreffer!" : zufrieden ? "Verkauft!" : "Noch nicht ganz", text: [text, ...frisch].join(" "), sterne: n, neu, jubel: zufrieden, bild: kunde ? el("div", { class: "at-verkauf" }, probe = kunde) : el("div", { class: "at-tier", text: w.tier }),
        knoepfe: zufrieden ? [[kundenRest() ? "Nächster Kunde" : "Feierabend", () => kunden()], ["Zum Eingang", () => eingang("kunden")]] : [["Stoff malen", () => malen()], ["Anderes Stück", () => kunden(w.platz)]] });
    }

    /* ---------------------------------------------------------------- Modenschau: Franzi läuft, drei Tiere geben Punkte */
    const motto = () => MOTTOS[S.d.schauen % MOTTOS.length];
    function schau() {
      if (!schauRest()) { feierabend("Der Vorhang ist zu", `Die Modenschau von heute ist vorbei. Morgen heißt das Motto: ${motto()[0]}. Hast du schon etwas Passendes?`, "schau"); return; }
      const m = motto(), farben = m[1].map((f) => el("em", { style: `--f: ${TUPFER[f]}` }));
      const f = seite("at-schau", ["Modenschau", `Motto: ${m[0]}`], [el("div", { class: "at-buehne" }, el("div", { class: "at-laeufer" }, franzi("froh", "", sachen())), el("div", { class: "at-zettel" }, el("b", { text: "Das gefällt der Jury heute:" }), el("div", { class: "at-wunsch" }, ...farben, ...m[2].map((s) => el("strong", { text: s }))), el("p", { text: "Pulli, Hut und Umhang zusammen geben die meisten Punkte." }), knopf("Vorhang auf!", () => laufen())))]);
      let laeuft = false;
      ansicht = { taste: (t) => { if (laeuft) return true; if (t === "Escape" || t === "Backspace") { eingang("schau"); return true; } return f.taste(t); } };
      async function laufen() {
        const an = ["shirt", "hut", "umhang"].filter((a) => traegt[a]).map((a) => info(traegt[a]));
        if (!an.length) { ton("fehler"); api.hinweis("Zieh Franzi erst etwas Selbstgenähtes an."); return; }
        laeuft = true;
        const stuecke = an.length, farbe = Math.max(...an.map((i) => m[1].reduce((s, x) => s + (i.farben?.[x] || 0), 0))), stempel = an.some((i) => m[2].some((s) => i.stempel?.[s])), viele = new Set(an.flatMap((i) => Object.keys(i.farben || {}).filter((x) => i.farben[x] > 0.05))).size;
        const punkte = [Math.min(3, stuecke), farbe > 0.5 ? 3 : farbe > 0.25 ? 2 : 1, (stempel ? 2 : 0) + (viele >= 4 ? 1 : 0) || 1], jury = [["🦉", "Eule Ella", ["Ein Teil. Da geht noch was.", "Zwei Teile, schick!", "Von Kopf bis Fuß!"]], ["🐻", "Bär Bruno", ["Die Farben passen noch nicht.", "Schöne Farben.", "Genau meine Farben!"]], ["🐱", "Katze Mia-Mau", ["Mir fehlen die Muster.", "Tolle Muster!", "Das Muster ist ein Traum!"]]];
        const b = wurzel.querySelector(".at-buehne"), l = wurzel.querySelector(".at-laeufer"); wurzel.querySelector(".at-zettel").hidden = true; b.classList.add("laeuft");
        ["lied1", "lied3", "lied2", "lied4"].forEach((x, i) => aussen.spaeter(() => ton(x), i * 1050));
        await new Promise((ok) => aussen.spaeter(ok, stufe() === "aus" ? 300 : 4300));
        if (tot) return;
        l.replaceChildren(franzi("jubel", "", sachen()));
        const tafel = el("div", { class: "at-jury" }); b.append(tafel);
        for (let i = 0; i < 3; i++) { tafel.append(el("div", { class: "at-richter" }, el("i", { text: jury[i][0] }), el("b", { text: "⭐".repeat(punkte[i]) }), el("span", { text: jury[i][2][punkte[i] - 1] }))); ton("glocke"); await new Promise((ok) => aussen.spaeter(ok, 900)); if (tot) return; }
        const s = punkte.reduce((a, x) => a + x, 0); S.d.schauen++; zaehle(S.d, "schau"); S.d.beste = Math.max(S.d.beste || 0, s); S.sichern();
        const neu = await S.melden("schau-1", S.d.schauen >= 5 && "schau-5", S.d.schauen >= 15 && "schau-15");
        await new Promise((ok) => aussen.spaeter(ok, 1500));
        if (tot) return;
        karte = feier(wurzel, { titel: `${s} von 9 Sternen!`, text: s >= 8 ? "Das Publikum tobt!" : `Motto von morgen: ${motto()[0]}`, sterne: s >= 8 ? 3 : s >= 5 ? 2 : 1, neu, bild: franzi("jubel", "", sachen()), knoepfe: [["Zum Eingang", () => eingang("schau")], ["Etwas Neues nähen", () => naehen()]] });
      }
    }

    wurzel.append(el("p", { class: "ab-laedt", text: "Franzi fädelt den Faden ein …" }));
    Promise.all([spielstand(api, "atelier", { info: {}, wuensche: [], kunden: 0, herzen: 0, schauen: 0 }), api.hole("/api/atelier"), api.hole("/api/franzi").catch(() => ({})), motiveDa("⭐❤🌸" + KUNDEN.map((k) => k[0]).join(""))]).then(([s, a, f]) => {
      if (tot) return;
      S = s; nimm(a); basis = f.angezogen || []; wuenscheFuellen(); eingang();
    }).catch((e) => { protokoll("atelier")(e); if (!tot) fehler(e); });
    return {
      taste(t) {
        if (karte) return karte.taste(t) || (t === "Escape" || t === "Backspace" ? (eingang(), true) : true);
        if (!ansicht) return false;
        if (ansicht.haupt && (t === "Escape" || t === "Backspace")) return false;
        return ansicht.taste(t);
      },
      schliesse() { tot = true; ansicht?.ende?.(); S?.ende(); aussen.alles(); if (probe) probe.width = probe.height = 0; flaechen().schluss(wurzel); },
      pruefen: () => ansicht?.pruefen, stand: () => S.d,
    };
  },
};
