/* 8.0.221: Schiebepuzzle mit eigenen Bildern - Fotoalbum des Kindes, eigene Zeichnungen, Familien-Memory-Fotos;
   ohne eigene Bilder die eingebauten Zeichnungen. Das Bild wird quadratisch zugeschnitten und in 3×3, 4×4 oder 5×5
   Teile zerlegt; ein Feld bleibt frei. Die Pfeile schieben das Teil neben der Lücke hinein (← schiebt das rechte Teil
   nach links). Gemischt wird mit lauter erlaubten Zügen - jedes Puzzle ist also lösbar.
   8.1 (A11): zwölf gezeichnete Bilder (drei sofort frei, jedes gelöste Puzzle schaltet
   eins frei), Größe 6×6 nach dem ersten 5×5, Teile gleiten (transform), Zahlen-Hilfe zum Ein- und Ausschalten, Uhr und
   Rekord je Größe (wenigste Züge, schnellste Zeit). */
import { el, protokoll } from "../gemeinsam.js";
import { kopf, ton, menue, konfetti } from "./kern.js";
import { gemalt } from "./spielgrafik.js";
import { stand, aendern, rekord, istFrei, freischalten, zeit, banner, erfolg } from "./spielstand.js";

const STUFEN = [["Leicht (3×3)", 3], ["Mittel (4×4)", 4], ["Schwer (5×5)", 5], ["Riesig (6×6)", 6]];
const SPIEL = "puzzle";
/* v9 P19: zwölf gezeichnete Bilder (web/bilder/spiele/gemalt/puzzle-<id>.jpg, 600 × 600). Die ersten drei sind immer frei. */
export const SZENEN = [
  { id: "einhorn", name: "Einhorn" }, { id: "fisch", name: "Fisch" }, { id: "rakete", name: "Rakete" },
  { id: "bauernhof", name: "Bauernhof" }, { id: "unterwasser", name: "Unterwasser" }, { id: "weltall", name: "Weltall" },
  { id: "drache", name: "Drachenburg" }, { id: "winter", name: "Winterwald" }, { id: "garten", name: "Franzis Garten" },
  { id: "band", name: "Rockband" }, { id: "dschungel", name: "Dschungel" }, { id: "kuchen", name: "Geburtstag" },
];
const szenenBild = (s) => `/bilder/spiele/gemalt/puzzle-${s.id}.jpg`;
export const szeneFrei = (i) => i < 3 || istFrei(SPIEL, "bild-" + SZENEN[i].id);
const FAMILIE = Array.from({ length: 16 }, (_, i) => `/bilder/privat/memory/${String(i + 1).padStart(2, "0")}.jpg`);
const GROESSE = 600;                       /* Kantenlänge des zugeschnittenen Bildes in Pixeln */

/** Lücke verschieben: richtung ← → ↑ ↓ bewegt das Teil NEBEN der Lücke in sie hinein. Gibt das neue Feld oder null. */
export function schiebe(feld, n, richtung) {
  const l = feld.indexOf(n * n - 1), x = l % n, y = Math.floor(l / n);
  const [dx, dy] = { ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[richtung] || [9, 9];
  const tx = x + dx, ty = y + dy;
  if (tx < 0 || tx >= n || ty < 0 || ty >= n) return null;
  const neu = feld.slice();
  [neu[l], neu[ty * n + tx]] = [neu[ty * n + tx], neu[l]];
  return neu;
}

export const geloest = (feld) => feld.every((t, i) => t === i);

/** Gemischtes, lösbares Feld (Teil n*n-1 = Lücke). */
export function mische(n, zufall = Math.random) {
  let feld = Array.from({ length: n * n }, (_, i) => i), zurueck = null;
  const GEGEN = { ArrowLeft: "ArrowRight", ArrowRight: "ArrowLeft", ArrowUp: "ArrowDown", ArrowDown: "ArrowUp" };
  for (let i = 0; i < n * n * 30 || geloest(feld); i++) {
    const moeglich = Object.keys(GEGEN).filter((r) => r !== zurueck && schiebe(feld, n, r));
    const r = moeglich[Math.floor(zufall() * moeglich.length)];
    feld = schiebe(feld, n, r);
    zurueck = GEGEN[r];
  }
  return feld;
}

/* Foto laden und mittig quadratisch zuschneiden (gleiche Herkunft - das Canvas bleibt lesbar) */
function quadrat(url) {
  return new Promise((ok, fehler) => {
    const bild = new Image();
    bild.onload = () => {
      const k = Math.min(bild.naturalWidth, bild.naturalHeight);
      const c = document.createElement("canvas");
      c.width = c.height = GROESSE;
      c.getContext("2d").drawImage(bild, (bild.naturalWidth - k) / 2, (bild.naturalHeight - k) / 2, k, k, 0, 0, GROESSE, GROESSE);
      ok(c.toDataURL("image/jpeg", 0.88));
    };
    bild.onerror = () => fehler(new Error("Bild lässt sich nicht laden: " + url));
    bild.src = url;
  });
}

export default {
  symbol: "🧩",
  oeffne(box, api) {
    const { inhalt, punkte } = kopf(box, "Schiebe-Puzzle", "Pfeile wählen · OK · STOP zurück");
    gemalt(box, "brett");
    const z = { bilder: [], wahl: 0, raster: null, modus: null, spiel: null, bild: null, n: 3, offen: true, eigene: 0, uhr: 0 };

    async function bilderSammeln() {
      const liste = [];
      const dazu = async (pfad, feld) => { try { (await api.hole(pfad))[feld].forEach((b) => liste.push(b.url)); } catch (e) { protokoll(pfad)(e); } };
      await dazu("/api/album", "bilder");
      await dazu("/api/zeichnungen", "zeichnungen");
      await new Promise((ok) => { const p = new Image(); p.onload = () => { liste.push(...FAMILIE); ok(); }; p.onerror = ok; p.src = FAMILIE[15]; });
      return liste.slice(0, 40);
    }
    /* Nummer eines eingebauten Bildes in z.bilder (oder -1 bei eigenen Fotos) */
    const szeneNr = (i) => (i >= z.eigene ? i - z.eigene : -1);
    const bildFrei = (i) => szeneNr(i) < 0 || szeneFrei(szeneNr(i));

    function bildWahl() {
      clearInterval(z.uhr);
      z.spiel = null; z.modus = null;
      punkte.textContent = "";
      const raster = el("div", { class: "puzzle-wahl" });
      z.bilder.forEach((b, i) => raster.append(el("div", { class: "puzzle-bild" + (bildFrei(i) ? "" : " pp-zu"), style: `background-image:url("${b}")` },
        bildFrei(i) ? null : el("span", { class: "pp-schloss", text: "🔒" }))));
      const frei = SZENEN.filter((_, i) => szeneFrei(i)).length;
      inhalt.replaceChildren(el("div", { class: "puzzle-spalte" }, el("p", { class: "punkte", text: "Welches Bild?" }), raster,
        el("p", { class: "sp-leise", text: `${frei} von ${SZENEN.length} Bildern frei – jedes gelöste Puzzle schaltet ein neues frei.` })));
      z.raster = raster;
      zeigeWahl();
    }

    function zeigeWahl() {
      [...z.raster.children].forEach((k, i) => k.classList.toggle("gewaehlt", i === z.wahl));
      z.raster.children[z.wahl]?.scrollIntoView({ block: "nearest" });
    }

    async function stufeWahl() {
      if (!bildFrei(z.wahl)) { ton("fehler"); banner(box, "Löse ein Puzzle – dann wird dieses Bild frei!", "gesperrt"); return; }
      const url = z.bilder[z.wahl];
      try { z.bild = szeneNr(z.wahl) >= 0 ? url : await quadrat(url); }
      catch (f) { punkte.textContent = f.message; return ton("anschlag"); }
      if (!z.offen) return;
      z.raster = null;
      stufenMenue();
    }
    function stufenMenue() {
      const s = stand(SPIEL);
      const spalte = el("div", { class: "puzzle-spalte" }, el("div", { class: "puzzle-vorschau", style: `background-image:url("${z.bild}")` }),
        el("p", { class: "punkte", text: "Wie viele Teile?" }));
      inhalt.replaceChildren(spalte);
      const zu = (n) => n === 6 && !istFrei(SPIEL, "6");
      z.modus = menue(spalte, [
        ...STUFEN.map(([name, n]) => ({ text: (zu(n) ? "🔒 " : "") + name + (s.rekorde["zuege-" + n] ? ` · 🏆 ${s.rekorde["zuege-" + n]}` : ""),
          aktion: () => (zu(n) ? (ton("fehler"), banner(box, "Erst ein 5×5-Puzzle lösen!", "gesperrt")) : starte(n)) })),
        { text: s.zahlen ? "🔢 Zahlen: an" : "🔢 Zahlen: aus", aktion: () => { aendern(SPIEL, (x) => { x.zahlen = !x.zahlen; }); ton("bewegen"); stufenMenue(); } },
        { text: "Anderes Bild", aktion: bildWahl }]);
      z.modus.knoepfe.forEach((k, i) => { if (i < STUFEN.length && zu(STUFEN[i][1])) k.classList.add("sp-zu"); });
    }

    function starte(n) {
      clearInterval(z.uhr);
      z.modus = null; z.n = n;
      const zahlen = Boolean(stand(SPIEL).zahlen);
      const brett = el("div", { class: "puzzle-brett pp-brett" + (zahlen ? " pp-zahlen" : ""), style: `--n:${n}` });
      const teile = Array.from({ length: n * n }, (_, t) => {
        const x = t % n, y = Math.floor(t / n);
        return el("div", { class: "puzzle-teil", style: `background-image:url("${z.bild}");background-position:${(x * 100) / (n - 1)}% ${(y * 100) / (n - 1)}%` },
          el("span", { class: "pp-nr", text: String(t + 1) }));
      });
      brett.append(...teile);
      const uhrText = el("p", { class: "pp-uhr", text: "⏱️ 0:00" });
      const rek = stand(SPIEL).rekorde;
      inhalt.replaceChildren(el("div", { class: "puzzle-spiel" }, brett,
        el("div", { class: "puzzle-seite" }, el("div", { class: "puzzle-vorschau klein", style: `background-image:url("${z.bild}")` }),
          uhrText,
          el("p", { class: "puzzle-tipp", text: rek["zuege-" + n] ? `🏆 Dein Rekord: ${rek["zuege-" + n]} Züge · ${zeit(rek["zeit-" + n] || 0)}` : "So soll es aussehen. Die Pfeile schieben ein Teil in die Lücke." }))));
      z.spiel = { feld: mische(n), teile, zuege: 0, fertig: false, start: 0, uhrText };
      z.uhr = setInterval(() => { if (z.spiel?.start && !z.spiel.fertig) uhrText.textContent = "⏱️ " + zeit((Date.now() - z.spiel.start) / 1000); }, 1000);
      zeigeSpiel();
    }

    function zeigeSpiel() {
      const { feld, teile } = z.spiel, n = z.n;
      feld.forEach((t, platz) => {
        teile[t].style.transform = `translate(${(platz % n) * 100}%, ${Math.floor(platz / n) * 100}%)`;
        teile[t].classList.toggle("luecke", t === n * n - 1 && !z.spiel.fertig);
        teile[t].classList.toggle("pp-richtig", t === platz);
      });
      punkte.textContent = z.spiel.fertig ? `Geschafft in ${z.spiel.zuege} Zügen!` : `${z.spiel.zuege} Züge`;
    }

    function ziehe(r) {
      const neu = schiebe(z.spiel.feld, z.n, r);
      if (!neu) return ton("anschlag");
      if (!z.spiel.start) z.spiel.start = Date.now();
      z.spiel.feld = neu; z.spiel.zuege++;
      ton("bewegen");
      if (geloest(neu)) geschafft();
      zeigeSpiel();
    }

    function geschafft() {
      const n = z.n, sp = z.spiel, sek = Math.max(1, Math.round((Date.now() - sp.start) / 1000));
      sp.fertig = true;
      clearInterval(z.uhr);
      ton("sieg"); konfetti(box);
      erfolg(api, "puzzle", n);   /* art: "puzzle" - 8.0.227 */
      const r = rekord(SPIEL, "zuege-" + n, sp.zuege, { kleiner: true });
      const rz = rekord(SPIEL, "zeit-" + n, sek, { kleiner: true });
      if (r.neu && r.alt !== undefined) banner(box, `🏆 Neuer Rekord: ${sp.zuege} Züge (vorher ${r.alt})!`);
      else if (rz.neu && rz.alt !== undefined) banner(box, `⚡ So schnell warst du noch nie: ${zeit(sek)}!`);
      if (n === 5 && freischalten(SPIEL, "6")) banner(box, "🔓 Neu: das Riesen-Puzzle mit 6×6 Teilen!", "frei");
      const naechste = SZENEN.findIndex((_, i) => !szeneFrei(i));
      if (naechste > 0 && freischalten(SPIEL, "bild-" + SZENEN[naechste].id)) banner(box, `🔓 Neues Bild: ${SZENEN[naechste].name}!`, "frei");
      setTimeout(() => {
        if (!z.offen || z.spiel !== sp) return;
        const ende = el("div", { class: "puzzle-spalte" }, el("div", { class: "puzzle-vorschau", style: `background-image:url("${z.bild}")` }),
          el("p", { class: "punkte", text: `Geschafft in ${sp.zuege} Zügen und ${zeit(sek)}!` }));
        inhalt.replaceChildren(ende);
        z.spiel = null;
        z.modus = menue(ende, [{ text: "Nochmal", aktion: () => starte(n) }, { text: "Anderes Bild", aktion: bildWahl }]);
      }, 1800);
    }

    inhalt.replaceChildren(el("p", { class: "punkte", text: "Bilder werden geholt …" }));
    bilderSammeln().then((eigene) => {
      if (!z.offen) return;
      z.eigene = eigene.length;
      z.bilder = [...eigene, ...SZENEN.map(szenenBild)];
      bildWahl();
    });

    return {
      taste(t) {
        if (z.modus) return z.modus.taste(t);
        if (z.spiel) {
          if (z.spiel.fertig) return true;
          if (t.startsWith("Arrow")) { ziehe(t); return true; }
          return t === "Enter" || t === " ";
        }
        if (!z.raster) return false;
        const spalten = Math.max(1, Math.round(z.raster.clientWidth / (z.raster.children[0]?.offsetWidth + 16 || 1)));
        const schritt = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -spalten, ArrowDown: spalten }[t];
        if (schritt) {
          const neu = z.wahl + schritt;
          if (neu < 0 || neu >= z.bilder.length) ton("anschlag"); else { z.wahl = neu; ton("bewegen"); }
          zeigeWahl();
          return true;
        }
        if (t === "Enter" || t === " ") { stufeWahl(); return true; }
        return false;
      },
      schliesse() { z.offen = false; z.spiel = null; clearInterval(z.uhr); },
    };
  },
};
