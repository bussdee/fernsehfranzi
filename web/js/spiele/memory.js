/* Memory: Größen 3×4 / 4×4 / 4×6, allein oder zu zweit.
 * 8.0.20: Holztisch als Hintergrund; „👪 Familien-Memory“ mit eigenen Bildern aus web/bilder/privat/memory/ (01..16.jpg) -
 * die Bilder sind privat (nicht im Repository) und nur auf dem eigenen Gerät; ohne sie gibt es den Eintrag nicht.
 * 8.1 (A11): acht Motiv-Sets (eins frei, jedes geschaffte Memory schaltet das nächste frei) und Foto-Sets (Fotoalbum,
 * Familienfotos, eigene Bilder - immer frei, sobald genug Bilder da sind). Größe „Riesig“ (5×6) nach dem ersten großen
 * Memory. Neuer Modus „Gegen Franzi“: Franzi merkt sich aufgedeckte Karten - ihr Gedächtnis passt sich an (gewinnt das
 * Kind, merkt sie sich mehr, verliert es, weniger). Rekord je Größe (wenigste Züge), Paar-Serien mit Rückmeldung. */
import { protokoll, el, franzi } from "../gemeinsam.js";
import { kopf, ton, menue, konfetti } from "./kern.js";
import { eigeneBilder } from "./eigene-bilder.js";      /* Finale Runde: eigene Kartenbilder der Eltern (Ordner „memory“) */
import { gemalt } from "./spielgrafik.js";
import { stand, aendern, rekord, istFrei, freischalten, zaehle, schweben, banner, erfolg } from "./spielstand.js";

/* Bild-Platz je Motiv (memory/motiv-<name>.png) */
const MOTIV = { "🐶": "hund", "🐱": "katze", "🦊": "fuchs", "🐼": "panda", "🐸": "frosch", "🦁": "loewe", "🐵": "affe", "🐧": "pinguin",
                "🦄": "einhorn", "🐢": "schildkroete", "🐙": "krake", "🦋": "schmetterling", "🍓": "erdbeere", "🍌": "banane", "🚀": "rakete", "⚽": "ball" };
const BILDER = ["🐶", "🐱", "🦊", "🐼", "🐸", "🦁", "🐵", "🐧", "🦄", "🐢", "🐙", "🦋", "🍓", "🍌", "🚀", "⚽"];
/* 8.1: Motiv-Sets - je 16 Karten (genug für „Riesig“ mit 15 Paaren), Reihenfolge = Freischalt-Reihenfolge */
export const SETS = [
  { id: "klassik", name: "🐶 Klassik", karten: BILDER },
  { id: "lecker", name: "🍓 Leckereien", karten: ["🍓", "🍌", "🍎", "🍐", "🍇", "🍉", "🍒", "🥕", "🌽", "🍕", "🍩", "🧁", "🍪", "🍦", "🥨", "🍋"] },
  { id: "meer", name: "🐠 Unterwasser", karten: ["🐠", "🐟", "🐡", "🦈", "🐳", "🐬", "🐙", "🦀", "🦞", "🐚", "🪸", "🐢", "🦭", "🐋", "🦑", "🪼"] },
  { id: "musik", name: "🎸 Musik & Spiel", karten: ["🎸", "🥁", "🎹", "🎺", "🎻", "🎤", "🎧", "🪇", "🎷", "🪕", "🎮", "🧸", "🪁", "🎲", "🧩", "🪀"] },
  { id: "reise", name: "🚀 Fahrzeuge & Weltall", karten: ["🚗", "🚌", "🚂", "🚁", "🛸", "🚲", "🛴", "⛵", "🚒", "🚜", "🌍", "🌙", "⭐", "🪐", "🚀", "🛶"] },
  { id: "natur", name: "🌻 Natur & Wetter", karten: ["🌸", "🌻", "🌷", "🍄", "🌵", "🌳", "🍁", "🍀", "🌈", "⛄", "❄️", "🔥", "🌞", "☔", "🌊", "⚡"] },
  { id: "fabel", name: "🐉 Drachen & Fabelwesen", karten: ["🦖", "🦕", "🐉", "🐲", "🦄", "🧚", "🧙", "👻", "🤖", "👽", "👾", "🎃", "🦸", "🧞", "🐍", "🦇"] },
  { id: "fest", name: "🎄 Winter & Feste", karten: ["🎄", "🎅", "⛄", "🎁", "🔔", "🕯️", "🧦", "🍪", "❄️", "🦌", "🎿", "⛸️", "🧣", "🧤", "🌟", "🎉"] },
];
export const GROESSEN = [{ name: "Klein (3×4)", z: 3, s: 4 }, { name: "Mittel (4×4)", z: 4, s: 4 }, { name: "Groß (4×6)", z: 4, s: 6 },
                         { name: "Riesig (5×6)", z: 5, s: 6 }];
const SPIEL = "memory";
const MODI = [["allein", "👤 Allein"], ["zweit", "👥 Zu zweit"], ["franzi", "📺 Gegen Franzi"]];

/** Ist ein Motiv-Set frei? Klassik immer, sonst nach dem Freischalten. */
export const setFrei = (i) => i === 0 || istFrei(SPIEL, "set-" + SETS[i].id);
export const riesigFrei = () => istFrei(SPIEL, "riesig");
/** Franzis Gedächtnis 0,3 … 0,9 (Anteil der aufgedeckten Karten, die sie sich merkt). */
export const franziGedaechtnis = () => Math.max(0.3, Math.min(0.9, stand(SPIEL).franzi ?? 0.5));

/** Franzis Zug: zwei Kartennummern. merk = Map(nr -> bild) ihrer gemerkten Karten. */
export function franziZug(karten, merk, zufall = Math.random) {
  const offen = karten.map((k, i) => (!k.gefunden ? i : -1)).filter((i) => i >= 0);
  const bekannt = [...merk.entries()].filter(([i]) => !karten[i].gefunden);
  for (let a = 0; a < bekannt.length; a++) for (let b = a + 1; b < bekannt.length; b++) {
    if (bekannt[a][1] === bekannt[b][1]) return [bekannt[a][0], bekannt[b][0], true];   /* sie kennt ein Paar */
  }
  const unbekannt = offen.filter((i) => !merk.has(i));
  const erste = (unbekannt.length ? unbekannt : offen)[Math.floor(zufall() * (unbekannt.length || offen.length))];
  const passt = bekannt.find(([i, b]) => i !== erste && b === karten[erste].bild);
  if (passt) return [erste, passt[0], true];
  const rest = (unbekannt.length > 1 ? unbekannt : offen).filter((i) => i !== erste);
  return [erste, rest[Math.floor(zufall() * rest.length)]];
}

export default {
  symbol: "🧠",
  oeffne(box, api) {
    const { inhalt, punkte } = kopf(box, "Memory", "Pfeile wählen · OK umdrehen · STOP zurück");
    gemalt(box, "brett");
    const eigen = eigeneBilder("memory");
    const FAMILIE = Array.from({ length: 16 }, (_, i) => `bild:/bilder/privat/memory/${String(i + 1).padStart(2, "0")}.jpg`);
    let familie = false, offen = true;
    { const probe = new Image(); probe.onload = () => { familie = true; if (!spiel && wahlSichtbar) auswahl(); }; probe.src = FAMILIE[15].slice(5); }
    let modus = null, spiel = null, spieler = 1, groesse = 0, wahlSichtbar = false;
    let setNr = Math.max(0, Math.min(SETS.length - 1, stand(SPIEL).set ?? 0));
    let fotoSet = null;                                 /* "album" | "familie" | "eigene" | null (dann setNr) */

    let eigene = [], album = [];                       /* 4.0: Adressen der eigenen Zeichnungen · 8.1: Fotoalbum */
    api?.hole?.("/api/zeichnungen").then((d) => { eigene = (d.zeichnungen || []).map((z_) => z_.url); if (!spiel && wahlSichtbar) auswahl(); }).catch(protokoll("/api/zeichnungen"));
    api?.hole?.("/api/album").then((d) => { album = (d.bilder || []).map((b) => b.url).filter(Boolean); if (!spiel && wahlSichtbar) auswahl(); }).catch(protokoll("/api/album"));

    const FOTO_SETS = () => [
      ...(album.length >= 6 ? [{ id: "album", name: "📷 Mein Fotoalbum", karten: album.slice(0, 16).map((u) => "bild:" + u) }] : []),
      ...(familie ? [{ id: "familie", name: "👪 Familienfotos", karten: FAMILIE }] : []),
      ...(eigene.length >= 6 ? [{ id: "eigene", name: "🎨 Meine Bilder", karten: eigene.slice(0, 16).map((u) => "bild:" + u) }] : []),
    ];
    const aktuellesSet = () => (fotoSet && FOTO_SETS().find((f) => f.id === fotoSet)) || SETS[setFrei(setNr) ? setNr : 0];

    function auswahl() {
      spiel = null; wahlSichtbar = true;
      inhalt.replaceChildren();
      const set = aktuellesSet(), paareMax = Math.floor(set.karten.length);
      const spalte = el("div", { class: "mp-wahl" }, el("p", { class: "punkte", text: "Welche Karten – wie groß – mit wem?" }));
      inhalt.append(spalte);
      const eintraege = [{ text: `🃏 Karten: ${set.name} ›`, aktion: setWahl, breit: true }];
      GROESSEN.forEach((g, i) => {
        const zu = i === 3 && !riesigFrei(), zuWenig = (g.z * g.s) / 2 > paareMax;
        MODI.forEach(([m, name]) => eintraege.push({
          text: zu ? `🔒 ${g.name}` : g.name, zu: zu || zuWenig, spalte: name,
          aktion: () => (zu ? (ton("fehler"), banner(box, "Erst ein großes Memory (4×6) schaffen!", "gesperrt"))
            : zuWenig ? (ton("fehler"), banner(box, "Dafür sind es zu wenige Bilder.", "gesperrt")) : starte(i, m)),
        }));
      });
      eintraege.push({ text: "🔦 Im Dunkeln (4×4)", aktion: () => starte(1, "allein", true), breit: true });
      const kopfzeile = el("div", { class: "mp-spalten" }, ...MODI.map(([, n]) => el("span", { text: n })));
      spalte.append(kopfzeile);
      modus = menue(spalte, eintraege, 1);
      const reihe = modus.knoepfe[0]?.parentElement;
      reihe?.classList.add("mp-raster");
      reihe?.prepend(modus.knoepfe[0]);
      kopfzeile.remove(); modus.knoepfe[1]?.before(kopfzeile);
      modus.knoepfe.forEach((k, i) => { if (eintraege[i].breit) k.classList.add("mp-breit"); if (eintraege[i].zu) k.classList.add("sp-zu"); });
      const s = stand(SPIEL), rek = GROESSEN.map((g, i) => s.rekorde["zuege-" + i] ? `${g.name.split(" ")[0]} ${s.rekorde["zuege-" + i]}` : "").filter(Boolean);
      spalte.append(el("p", { class: "sp-leise", text: (rek.length ? `🏆 Deine Rekorde (wenigste Züge): ${rek.join(" · ")}` : "Jedes geschaffte Memory schaltet neue Karten frei!") +
        ` · 📺 Franzi merkt sich ${Math.round(franziGedaechtnis() * 100)} %` }));
      punkte.textContent = "";
    }

    /* 8.1: Karten-Set wählen (gesperrte mit 🔒, Foto-Sets am Ende) */
    function setWahl() {
      inhalt.replaceChildren();
      const spalte = el("div", { class: "mp-wahl" }, el("p", { class: "punkte", text: "Welche Karten?" }));
      inhalt.append(spalte);
      const fotos = FOTO_SETS();
      const eintraege = SETS.map((st, i) => ({
        text: setFrei(i) ? `${st.name}  ${st.karten.slice(0, 3).join("")}` : `🔒 ${st.name.slice(st.name.indexOf(" ") + 1)}`, zu: !setFrei(i),
        aktion: () => { if (!setFrei(i)) { ton("fehler"); banner(box, "Schaff noch ein Memory – dann kommt das nächste Set!", "gesperrt"); return; }
                        setNr = i; fotoSet = null; aendern(SPIEL, (s) => { s.set = i; }); ton("ok"); auswahl(); } }))
        .concat(fotos.map((f) => ({ text: f.name, foto: true, aktion: () => { fotoSet = f.id; ton("ok"); auswahl(); } })));
      const aktiv = fotoSet ? SETS.length + fotos.findIndex((f) => f.id === fotoSet) : setNr;
      modus = menue(spalte, eintraege, Math.max(0, aktiv));
      modus.knoepfe[0]?.parentElement.classList.add("mp-sets");
      modus.knoepfe.forEach((k, i) => { if (eintraege[i].zu) k.classList.add("sp-zu"); if (eintraege[i].foto) k.classList.add("mp-foto"); });
      const frei = SETS.filter((_, i) => setFrei(i)).length;
      spalte.append(el("p", { class: "sp-leise", text: `${frei} von ${SETS.length} Sets frei${fotos.length ? " · Foto-Sets sind immer frei" : ""} · STOP zurück` }));
    }

    function starte(g, m, dunkel = false) {
      modus = null; wahlSichtbar = false;
      groesse = g;
      spieler = m === "zweit" ? 2 : 1;
      const { z, s } = GROESSEN[g];
      const quelle = aktuellesSet().karten;
      const paare = quelle.slice().sort(() => Math.random() - 0.5).slice(0, (z * s) / 2);
      const karten = paare.concat(paare).sort(() => Math.random() - 0.5)
        .map((bild) => ({ bild, offen: false, gefunden: false }));
      const feld = el("div", { class: "memory-feld" + (dunkel ? " memory-dunkel" : "") + (z * s > 24 ? " mp-riesig" : ""), style: `grid-template-columns: repeat(${s}, auto)` });
      karten.forEach((k) => {
        const inhalt_ = k.bild.startsWith("bild:") ? el("span", {}, el("img", { class: "memory-bild", src: k.bild.slice(5), alt: "" }))
                                                   : el("span", {}, MOTIV[k.bild] ? eigen.knoten("motiv-" + MOTIV[k.bild], k.bild) : k.bild);
        k.knoten = el("div", { class: "karte" }, inhalt_);
        feld.append(k.knoten);
      });
      const kasten = el("div", { class: "mp-spiel" }, feld);
      if (m === "franzi") {
        spiel_franzi = el("div", { class: "mp-franzi" }, el("div", { class: "mp-franzi-bild" }, franzi("froh")), el("div", { class: "mp-franzi-text", text: "Franzi spielt mit!" }));
        kasten.prepend(spiel_franzi);
      }
      inhalt.replaceChildren(kasten);
      spiel = { karten, s, z, pos: 0, offen: [], sperre: false, dran: 0, stand: [0, 0], zuege: 0, serie: 0, modus: m, dunkel,
                merk: new Map(), gedaechtnis: franziGedaechtnis(), start: performance.now() };
      zeige();
    }
    let spiel_franzi = null;
    const franziSagt = (t) => { const k = spiel_franzi?.querySelector(".mp-franzi-text"); if (k) k.textContent = t; };

    function zeige() {
      spiel.karten.forEach((k, i) => {
        k.knoten.classList.toggle("gewaehlt", i === spiel.pos && !(spiel.modus === "franzi" && spiel.dran === 1));
        k.knoten.classList.toggle("offen", k.offen);
        k.knoten.classList.toggle("gefunden", k.gefunden);
        const dx = Math.abs((i % spiel.s) - (spiel.pos % spiel.s)), dy = Math.abs(Math.floor(i / spiel.s) - Math.floor(spiel.pos / spiel.s));
        k.knoten.classList.toggle("licht", dx <= 1 && dy <= 1);                 /* 8.0.223: Taschenlampe (nur im Dunkeln sichtbar) */
      });
      const rek = stand(SPIEL).rekorde["zuege-" + groesse];
      punkte.textContent = spiel.modus === "zweit" ? `Spieler 1: ${spiel.stand[0]} · Spieler 2: ${spiel.stand[1]} · dran: ${spiel.dran + 1}`
        : spiel.modus === "franzi" ? `Du: ${spiel.stand[0]} · 📺 Franzi: ${spiel.stand[1]} · ${spiel.dran ? "Franzi ist dran" : "du bist dran"}`
        : `Züge: ${spiel.zuege}` + (rek && !spiel.dunkel ? ` · 🏆 Rekord ${rek}` : "");
      spiel_franzi?.classList.toggle("dran", spiel.dran === 1);
    }

    /* Franzi sieht jede aufgedeckte Karte - und merkt sie sich mit ihrer Gedächtnis-Wahrscheinlichkeit */
    function franziSieht(i) { if (spiel.modus === "franzi" && Math.random() < spiel.gedaechtnis) spiel.merk.set(i, spiel.karten[i].bild); }

    function umdrehen(nr = spiel.pos, durchFranzi = false) {
      const k = spiel.karten[nr];
      if (spiel.sperre && !durchFranzi) return ton("anschlag");
      if (k.offen || k.gefunden) return ton("anschlag");
      k.offen = true;
      spiel.offen.push(k);
      franziSieht(nr);
      ton("bewegen");
      if (spiel.offen.length === 2) {
        spiel.zuege++;
        const [a, b] = spiel.offen;
        if (a.bild === b.bild) {
          a.gefunden = b.gefunden = true;
          spiel.stand[spiel.dran]++;
          spiel.offen = [];
          spiel.serie = spiel.dran === 0 || spiel.modus === "zweit" ? spiel.serie + 1 : 0;
          ton("punkt", { faktor: 1 + Math.min(4, spiel.serie - 1) * 0.12 });
          for (const [i, x] of spiel.karten.entries()) if (x === a || x === b) spiel.merk.delete(i);
          const wer = spiel.modus === "franzi" && spiel.dran === 1;
          schweben(box, wer ? "📺 Paar!" : spiel.serie >= 2 ? `${spiel.serie}er-Serie! 🔥` : "Paar! ✨", b.knoten, wer ? "" : spiel.serie >= 2 ? "gold" : "gut");
          if (spiel.karten.every((x) => x.gefunden)) { zeige(); spiel.sperre = true; return setTimeout(fertig, 600); }
          if (wer) { zeige(); spiel.sperre = true; setTimeout(franziZiehen, 900); return; }   /* wer ein Paar findet, ist nochmal dran */
        } else {
          spiel.sperre = true;
          spiel.serie = 0;
          const nach = spiel;
          setTimeout(() => {
            if (!offen || spiel !== nach) return;
            a.offen = b.offen = false;
            spiel.offen = [];
            spiel.sperre = false;
            if (spieler === 2 || spiel.modus === "franzi") spiel.dran = 1 - spiel.dran;
            zeige();
            if (spiel.modus === "franzi" && spiel.dran === 1) { spiel.sperre = true; franziSagt("Hmm, wo war das nochmal …"); setTimeout(franziZiehen, 700); }
            else if (spiel.modus === "franzi") franziSagt("Du bist dran!");
          }, 1100);
        }
      }
      zeige();
    }

    function franziZiehen() {
      if (!offen || !spiel || spiel.modus !== "franzi") return;
      const [a, b, gemerkt] = franziZug(spiel.karten, spiel.merk);
      spiel.pos = a; umdrehen(a, true);
      setTimeout(() => {
        if (!offen || !spiel) return;
        spiel.pos = b;
        if (spiel.karten[a].bild === spiel.karten[b].bild) franziSagt(gemerkt ? "Ha! Das habe ich mir gemerkt!" : "Glück gehabt!");
        umdrehen(b, true);
      }, 700);
    }

    function fertig() {
      if (!offen || !spiel) return;
      const sekunden = Math.round((performance.now() - spiel.start) / 1000);
      const gross = groesse >= 2;
      let text = `Geschafft in ${spiel.zuege} Zügen!`, gewonnen = true;
      if (spiel.modus === "zweit") {
        const [a, b] = spiel.stand;
        text = a === b ? `Unentschieden – ${a} zu ${b}!` : `Spieler ${a > b ? 1 : 2} gewinnt – ${Math.max(a, b)} zu ${Math.min(a, b)}!`;
      } else if (spiel.modus === "franzi") {
        const [a, b] = spiel.stand;
        gewonnen = a > b;
        text = a === b ? `Unentschieden – ${a} zu ${b}!` : gewonnen ? `Du gewinnst gegen Franzi – ${a} zu ${b}! 🎉` : `Franzi gewinnt – ${b} zu ${a}. Revanche?`;
        aendern(SPIEL, (s) => { s.franzi = Math.max(0.3, Math.min(0.9, (s.franzi ?? 0.5) + (gewonnen ? 0.1 : a === b ? 0 : -0.1))); });
        if (gewonnen) erfolg(api, "memory-franzi", 1);
      }
      if (gewonnen || spiel.modus === "zweit") { ton("sieg"); konfetti(box); } else ton("verloren");
      if (spiel.modus !== "zweit" && gewonnen) {
        erfolg(api, gross ? "memory-gross" : "memory", 1);
        if (spiel.dunkel) erfolg(api, "memory-dunkel", 1);   /* art: "memory-dunkel" - 8.0.227 */
        zaehle(SPIEL, "geschafft");
        if (spiel.modus === "allein" && !spiel.dunkel) {
          const r = rekord(SPIEL, "zuege-" + groesse, spiel.zuege, { kleiner: true });
          rekord(SPIEL, "zeit-" + groesse, sekunden, { kleiner: true });
          if (r.neu && r.alt !== undefined) banner(box, `🏆 Neuer Rekord: nur ${spiel.zuege} Züge (vorher ${r.alt})!`);
        }
        if (gross && freischalten(SPIEL, "riesig")) banner(box, "🔓 Neu: Riesen-Memory mit 30 Karten!", "frei");
        const naechstes = SETS.findIndex((_, i) => !setFrei(i));
        if (naechstes > 0 && freischalten(SPIEL, "set-" + SETS[naechstes].id)) banner(box, `🔓 Neue Karten: ${SETS[naechstes].name}!`, "frei");
        erfolg(api, "memory-sets", SETS.filter((_, i) => setFrei(i)).length);
      }
      const ende = el("div", { style: "text-align:center" }, el("p", { class: "punkte", text }),
        el("p", { class: "sp-leise", text: `⏱️ ${Math.floor(sekunden / 60)}:${String(sekunden % 60).padStart(2, "0")} · ${aktuellesSet().name}` }));
      inhalt.replaceChildren(ende);
      const m = spiel.modus, d = spiel.dunkel;
      spiel = null; spiel_franzi = null;
      modus = menue(ende, [{ text: "Nochmal", aktion: () => starte(groesse, m, d) }, { text: "Andere Karten oder Größe", aktion: auswahl }]);
    }

    auswahl();
    return {
      taste(t) {
        if (modus) {
          if ((t === "Escape" || t === "Backspace") && inhalt.querySelector(".mp-sets")) { auswahl(); return true; }
          return modus.taste(t);
        }
        if (!spiel) return false;
        if (spiel.modus === "franzi" && spiel.dran === 1) return t !== "Escape" && t !== "Backspace";   /* Franzi ist dran */
        const { s } = spiel, n = spiel.karten.length;
        const bewegung = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -s, ArrowDown: s }[t];
        if (bewegung !== undefined) {
          const ziel = spiel.pos + bewegung;
          const zeilenwechsel = Math.abs(bewegung) === 1 && Math.floor(ziel / s) !== Math.floor(spiel.pos / s);
          if (ziel < 0 || ziel >= n || zeilenwechsel) ton("anschlag"); else { spiel.pos = ziel; ton("bewegen"); }
          zeige();
          return true;
        }
        if (t === "Enter" || t === " ") { umdrehen(); return true; }
        return false;
      },
      schliesse() { offen = false; spiel = null; },
    };
  },
};
