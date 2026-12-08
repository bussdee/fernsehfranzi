/* FernsehFranzi 8.0.129 - Lied-Bastler: eigene Lieder aus Klängen bauen (Step-Sequencer).
 *
 * Raster mit 4 Spuren × 16 Schritten (eine Spur = ein Klang). Pfeile wählen, OK setzt/entfernt einen Klotz, OK auf dem
 * Klang links wählt einen anderen Klang. Unten: Abspielen, Tempo, Aufnehmen, Speichern, Meine Lieder, Leeren.
 * Klänge: eingebaut (im Browser erzeugt, gehen immer), eigene Aufnahmen (USB-Mikro, 2 s) und Samples aus dem Klang-Ordner
 * „Samples“ der Eltern (Unterordner = Kategorie). Gespeichert wird das Lied als Liste (verweist auf die Klänge).
 * Pi 3: Web-Audio mit vorab dekodierten Puffern, Zeitplan 120 ms voraus, höchstens 6 Spuren.
 */
import { el, sichtbarMachen, franzi as franziFigur, anfrageKopf } from "../gemeinsam.js";
import { kopf, ton } from "./kern.js";
import { mikroOeffnen } from "./mikro.js";
import { musikQuelle } from "../musik.js";

export const EINGEBAUT = {
  trommel: ["🥁", "Trommel"], klatschen: ["👏", "Klatschen"], hihat: ["✨", "Zischen"], bass: ["🎸", "Bass"],
  glocke: ["🔔", "Glocke"], piep: ["🐤", "Piep"], tom: ["🛢️", "Tonne"], rassel: ["🎊", "Rassel"], pups: ["💨", "Pups"], miau: ["🐱", "Miau"],
};
const VORLAGE = [["ein:trommel", "x...x...x...x..."], ["ein:klatschen", "....x.......x..."], ["ein:hihat", "..x...x...x...x."], ["ein:glocke", "................"]];
const AUFNAHME_MS = 2000;

let ac = null;
const acHolen = () => { ac = ac || new AudioContext(); if (ac.state === "suspended") ac.resume().catch(() => {}); return ac; };
const puffer = new Map();                                    /* Klang → AudioBuffer (oder Promise beim Laden) */
let rauschen = null;
function rauschPuffer(a) {
  if (!rauschen) { rauschen = a.createBuffer(1, a.sampleRate, a.sampleRate); const d = rauschen.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; }
  return rauschen;
}

/** eingebauten Klang zur Zeit t spielen */
function synth(name, t, laut, ziel) {
  const a = acHolen(), g = a.createGain();
  g.connect(ziel);
  const osz = (typ, f0, f1, dauer, v = 1) => {
    const o = a.createOscillator(); o.type = typ; o.frequency.setValueAtTime(f0, t);
    if (f1) o.frequency.exponentialRampToValueAtTime(f1, t + dauer);
    const e = a.createGain(); e.gain.setValueAtTime(v * laut, t); e.gain.exponentialRampToValueAtTime(0.001, t + dauer);
    o.connect(e).connect(g); o.start(t); o.stop(t + dauer + 0.02);
    return o;
  };
  const geraeusch = (filterTyp, hz, dauer, v = 1, q = 1) => {
    const s = a.createBufferSource(); s.buffer = rauschPuffer(a);
    const f = a.createBiquadFilter(); f.type = filterTyp; f.frequency.value = hz; f.Q.value = q;
    const e = a.createGain(); e.gain.setValueAtTime(v * laut, t); e.gain.exponentialRampToValueAtTime(0.001, t + dauer);
    s.connect(f).connect(e).connect(g); s.start(t, Math.random() * 0.5); s.stop(t + dauer + 0.02);
  };
  if (name === "trommel") osz("sine", 150, 45, 0.32, 1.2);
  else if (name === "klatschen") { for (const d of [0, 0.012, 0.024]) { const t0 = t; t = t0 + d; geraeusch("bandpass", 1400, 0.12, 0.9, 1.2); t = t0; } }
  else if (name === "hihat") geraeusch("highpass", 7000, 0.06, 0.6);
  else if (name === "bass") osz("triangle", 98, 0, 0.35, 1.1);
  else if (name === "glocke") { osz("sine", 1320, 0, 0.9, 0.5); osz("sine", 2640, 0, 0.5, 0.15); }
  else if (name === "piep") osz("square", 880, 0, 0.09, 0.25);
  else if (name === "tom") osz("sine", 240, 110, 0.28, 0.9);
  else if (name === "rassel") geraeusch("bandpass", 5200, 0.14, 0.7, 2);
  else if (name === "pups") { const o = osz("sawtooth", 95, 70, 0.4, 0.5); const w = a.createOscillator(), wg = a.createGain(); w.frequency.value = 18; wg.gain.value = 18; w.connect(wg).connect(o.frequency); w.start(t); w.stop(t + 0.42); }
  else if (name === "miau") { const o = osz("triangle", 650, 0, 0.42, 0.45); o.frequency.linearRampToValueAtTime(1050, t + 0.12); o.frequency.linearRampToValueAtTime(560, t + 0.42); }
}

/** Klang laden (Aufnahme oder Sample) - eingebaute brauchen nichts */
function laden(klang, quelle) {
  if (klang.startsWith("ein:") || puffer.has(klang)) return Promise.resolve(puffer.get(klang));
  const url = klang.startsWith("auf:") ? `/api/lieder/aufnahme?id=${encodeURIComponent(klang.slice(4))}` : quelle?.datei(klang.slice(4));
  if (!url) return Promise.resolve(null);
  const p = fetch(url).then((a) => (a.ok ? a.arrayBuffer() : Promise.reject(new Error("fehlt"))))
    .then((b) => acHolen().decodeAudioData(b)).then((buf) => { puffer.set(klang, buf); return buf; })
    .catch(() => { puffer.delete(klang); return null; });
  puffer.set(klang, p);
  return p;
}

export function klangSpielen(klang, t, laut = 1, ziel = null) {
  const a = acHolen();
  ziel = ziel || a.destination;
  if (klang.startsWith("ein:")) { synth(klang.slice(4), t, laut, ziel); return; }
  const buf = puffer.get(klang);
  if (!(buf instanceof AudioBuffer)) return;
  const s = a.createBufferSource(), g = a.createGain(); s.buffer = buf; g.gain.value = laut;
  s.connect(g).connect(ziel); s.start(t);
}

/** Abspieler für ein Lied: beiSchritt(nr) wird passend zum Klang gerufen. Rückgabe {stopp, tempo(neu)} */
export function liedAbspielen(lied, quelle, beiSchritt = () => {}, schleife = true) {
  const a = acHolen();
  lied.spuren.forEach((s) => laden(s.klang, quelle));
  const laenge = lied.spuren[0]?.schritte.length || 16;
  let schritt = 0, naechste = a.currentTime + 0.08, aus = false, tempo = lied.tempo;
  const uhr = setInterval(() => {
    while (!aus && naechste < a.currentTime + 0.12) {
      for (const s of lied.spuren) if (s.schritte[schritt] === "x") klangSpielen(s.klang, naechste, s.laut ?? 1);
      const nr = schritt, wann = (naechste - a.currentTime) * 1000;
      setTimeout(() => { if (!aus) beiSchritt(nr); }, Math.max(0, wann));
      naechste += 60 / tempo / 4;
      schritt = (schritt + 1) % laenge;
      if (schritt === 0 && !schleife) { aus = true; setTimeout(() => beiSchritt(-1), Math.max(0, (naechste - a.currentTime) * 1000)); }
    }
  }, 25);
  return { stopp() { aus = true; clearInterval(uhr); }, tempo(t) { tempo = t; }, get laeuft() { return !aus; } };
}

/** 8.0.130: selbst gebaute Lieder wie eine Musikliste abspielen (für Franzis Liederbox) - gleiche Schnittstelle wie
 *  musikSpieler: audio.paused, starte(liste, nr), umschalten(), weiter(n), aktuell(), stopp(). Jedes Lied läuft 4 Runden. */
export function liedSpieler(quelle, beiSchlag = () => {}, beiWechsel = () => {}) {
  let liste = [], nr = 0, abspieler = null, pausiert = false, runden = 0;
  const RUNDEN = 4;
  function spiele() {
    abspieler?.stopp();
    const t = liste[nr];
    if (!t) return;
    runden = 0;
    abspieler = liedAbspielen(t.lied, quelle, (schritt) => {
      if (schritt % 4 === 0) beiSchlag();
      if (schritt === t.lied.spuren[0].schritte.length - 1 && ++runden >= RUNDEN) setTimeout(() => weiter(1), 60000 / t.lied.tempo / 4);
    });
    beiWechsel();
  }
  function weiter(n) { if (!liste.length) return; nr = (nr + n + liste.length) % liste.length; pausiert = false; spiele(); }
  return {
    audio: { get paused() { return pausiert; } },
    starte(neu, ab = 0) { liste = neu; nr = ab; pausiert = false; spiele(); },
    umschalten() { if (pausiert) { pausiert = false; spiele(); } else { pausiert = true; abspieler?.stopp(); } beiWechsel(); },
    weiter,
    aktuell: () => liste[nr] || null,
    stopp() { abspieler?.stopp(); abspieler = null; liste = []; },
  };
}

/** WAV (16 Bit, mono) aus Proben */
function wav(proben, rate) {
  const b = new ArrayBuffer(44 + proben.length * 2), v = new DataView(b);
  const s = (o, t) => [...t].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  s(0, "RIFF"); v.setUint32(4, 36 + proben.length * 2, true); s(8, "WAVE"); s(12, "fmt ");
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true);
  v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); s(36, "data"); v.setUint32(40, proben.length * 2, true);
  proben.forEach((x, i) => v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x)) * 32767, true));
  return new Blob([b], { type: "audio/wav" });
}

export default {
  symbol: "🎹",
  oeffne(box, api) {
    box.classList.add("liedbastler");
    const { inhalt, punkte, hilfe } = kopf(box, "🎹 Lied-Bastler", "Pfeile wählen · OK setzt einen Klotz · OK auf dem Klang links: anderer Klang");
    const quelle = musikQuelle(api, "lied-samples");
    let stand = { lieder: [], aufnahmen: [], samples: false }, samples = [];
    let lied = { id: "", name: "Mein Lied", tempo: 100, spuren: VORLAGE.map(([klang, schritte]) => ({ klang, schritte, laut: 1 })) };
    let zeile = 0, spalte = 1, spieler = null, kopfSchritt = -1, auswahl = null, nimmt = false, aus = false;
    const KNOEPFE = [["spielen", "▶ Abspielen"], ["langsamer", "🐢 −"], ["schneller", "🐇 +"], ["aufnehmen", "🎙 Aufnehmen"],
                     ["speichern", "💾 Speichern"], ["lieder", "📂 Meine Lieder"], ["leeren", "🧹 Leeren"]];
    const tanz = el("div", { class: "lb-tanz" }, franziFigur("froh", "lb-franzi"));
    const raster = el("div", { class: "lb-raster" });
    const knopfLeiste = el("div", { class: "lb-knoepfe" });
    const info = el("div", { class: "lb-info" });
    const ebene = el("div", { class: "lb-ebene", hidden: true });
    inhalt.replaceChildren(el("div", { class: "lb" }, el("div", { class: "lb-oben" }, info, tanz), raster, knopfLeiste, ebene));

    const klangName = (k) => {
      if (k.startsWith("ein:")) { const e = EINGEBAUT[k.slice(4)]; return e ? `${e[0]} ${e[1]}` : k; }
      if (k.startsWith("auf:")) return "🎙 " + (stand.aufnahmen.find((x) => x.id === k.slice(4))?.name || "Aufnahme");
      const s = samples.find((x) => "smp:" + x.pfad === k);
      return "🥁 " + (s ? s.name : k.split("/").pop().replace(/\.[a-z0-9]+$/i, ""));
    };
    function zeichne() {
      info.textContent = `„${lied.name}“ · Tempo ${lied.tempo}` + (lied.id ? "" : " · noch nicht gespeichert");
      punkte.textContent = spieler ? "▶ spielt" : "";
      const laenge = lied.spuren[0].schritte.length;
      raster.replaceChildren(...lied.spuren.map((s, y) => el("div", { class: "lb-zeile" },
        el("div", { class: "lb-klang" + (zeile === y && spalte === 0 ? " gewaehlt" : ""), text: klangName(s.klang) }),
        ...[...s.schritte].map((c, x) => el("div", { class: "lb-feld" + (c === "x" ? " an" : "") + (x % 4 === 0 ? " takt" : "") +
          (x === kopfSchritt ? " kopf" : "") + (zeile === y && spalte === x + 1 ? " gewaehlt" : ""), "data-x": x })))));
      raster.style.setProperty("--schritte", laenge);
      knopfLeiste.replaceChildren(...KNOEPFE.map(([id, text], i) => el("button", { type: "button", tabindex: "-1",
        class: "knopf" + (zeile === lied.spuren.length && spalte === i ? " gewaehlt" : ""), text: id === "spielen" && spieler ? "■ Stopp" : text,
        onclick: () => { zeile = lied.spuren.length; spalte = i; knopfAktion(id); } })));
    }
    /* nur den Abspielkopf neu setzen (ohne alles neu zu bauen - Pi 3) */
    function kopfZeigen(nr) {
      kopfSchritt = nr;
      for (const f of raster.querySelectorAll(".lb-feld.kopf")) f.classList.remove("kopf");
      if (nr >= 0) for (const f of raster.querySelectorAll(`.lb-feld[data-x="${nr}"]`)) f.classList.add("kopf");
      if (nr % 4 === 0) { tanz.classList.remove("hops"); void tanz.offsetWidth; tanz.classList.add("hops"); }
    }
    function abspielen(an) {
      spieler?.stopp(); spieler = null; kopfZeigen(-1);
      if (an) spieler = liedAbspielen(lied, stand.samples ? quelle : null, kopfZeigen);
      zeichne();
    }
    async function knopfAktion(id) {
      if (id === "spielen") { abspielen(!spieler); ton("ok"); }
      else if (id === "langsamer" || id === "schneller") {
        lied.tempo = Math.max(60, Math.min(180, lied.tempo + (id === "schneller" ? 10 : -10))); spieler?.tempo(lied.tempo); ton("bewegen"); zeichne();
      }
      else if (id === "aufnehmen") aufnehmen();
      else if (id === "speichern") nameUndSpeichern();
      else if (id === "lieder") liederZeigen();
      else if (id === "leeren") { lied.spuren.forEach((s) => { s.schritte = ".".repeat(s.schritte.length); }); ton("fehler"); zeichne(); }
    }

    /* ---------- Auswahl-Ebene (Klang wählen, Lieder, Name) */
    function ebeneZeigen(titel, eintraege, gewaehlt = 0) {
      ebene.hidden = false;
      let i = Math.max(0, gewaehlt);
      const liste = el("div", { class: "lb-liste" });
      const knoepfe = eintraege.map((e, n) => el("button", { type: "button", tabindex: "-1", class: "knopf", text: e.text, onclick: () => { i = n; e.aktion(); } }));
      liste.append(...knoepfe);
      ebene.replaceChildren(el("h3", { text: titel }), liste);
      const zeige = () => { knoepfe.forEach((k, n) => k.classList.toggle("gewaehlt", n === i)); if (knoepfe[i]) sichtbarMachen(knoepfe[i]); };
      zeige();
      auswahl = {
        taste(t) {
          if (t === "ArrowUp" || t === "ArrowLeft") { i = (i + knoepfe.length - 1) % knoepfe.length; zeige(); ton("bewegen"); return true; }
          if (t === "ArrowDown" || t === "ArrowRight") { i = (i + 1) % knoepfe.length; zeige(); ton("bewegen"); return true; }
          if (t === "Enter" || t === " ") { eintraege[i]?.aktion(); return true; }
          return false;
        },
      };
    }
    const ebeneZu = () => { ebene.hidden = true; auswahl = null; zeichne(); };
    function klangWaehlen(y) {
      const jetzt = lied.spuren[y].klang;
      const alle = [...Object.keys(EINGEBAUT).map((k) => "ein:" + k), ...stand.aufnahmen.slice().reverse().map((a) => "auf:" + a.id), ...samples.map((s) => "smp:" + s.pfad)];
      ebeneZeigen("Welcher Klang für diese Spur?", alle.map((k) => ({
        text: k.startsWith("smp:") ? `${klangName(k)}${samples.find((s) => "smp:" + s.pfad === k)?.kategorie ? " · " + samples.find((s) => "smp:" + s.pfad === k).kategorie : ""}` : klangName(k),
        aktion: () => { lied.spuren[y].klang = k; laden(k, quelle).then(() => klangSpielen(k, acHolen().currentTime + 0.02)); ebeneZu(); },
      })), alle.indexOf(jetzt));
    }
    function liederZeigen() {
      if (!stand.lieder.length) { hilfe.textContent = "Noch keine gespeicherten Lieder – bau eins und drück 💾."; ton("fehler"); return; }
      ebeneZeigen("Meine Lieder", [...stand.lieder.slice().reverse().map((l) => ({ text: `🎵 ${l.name}`, aktion: () => {
        abspielen(false);
        lied = JSON.parse(JSON.stringify(l)); zeile = 0; spalte = 1; ebeneZu(); hilfe.textContent = `„${l.name}“ geladen – ▶ zum Anhören.`;
        lied.spuren.forEach((s) => laden(s.klang, quelle));
      } })), { text: "↩ Zurück", aktion: ebeneZu }]);
    }
    function nameUndSpeichern() {
      const namen = ["Mein Lied", "Franzis Tanz", "Trommel-Party", "Gute-Laune-Lied", "Pups-Konzert", "Schlaflied", "Hüpf-Lied", "Zauber-Melodie"];
      const eintraege = [...(lied.id ? [{ text: `💾 „${lied.name}“ überschreiben`, aktion: () => speichern(lied.name, lied.id) }] : []),
        ...namen.map((n) => ({ text: (lied.id ? "Neu als: " : "") + n, aktion: () => speichern(n, "") })), { text: "↩ Zurück", aktion: ebeneZu }];
      ebeneZeigen("Wie heißt dein Lied?", eintraege);
    }
    async function speichern(name, id) {
      try {
        const r = await api.sende("/api/lieder/lied", { ...lied, name, id });
        lied = r.lied; stand = await api.hole("/api/lieder");
        ebeneZu(); ton("sieg"); hilfe.textContent = `💾 „${lied.name}“ ist gespeichert.`;
      } catch (e) { ebeneZu(); hilfe.textContent = "⚠ " + e.message; ton("fehler"); }
    }

    /* ---------- Aufnehmen (2 s vom USB-Mikro → Aufnahme → neuer Klang der gewählten Spur) */
    async function aufnehmen() {
      if (nimmt) return;
      const y = Math.min(zeile, lied.spuren.length - 1);
      abspielen(false);
      nimmt = true;
      const mik = await mikroOeffnen();
      if (!mik) { nimmt = false; hilfe.textContent = "🎙 Kein Mikrofon gefunden."; ton("fehler"); return; }
      try {
        for (const n of ["3", "2", "1"]) { if (aus) return; hilfe.textContent = `🎙 Gleich geht's los … ${n}`; ton("bewegen"); await new Promise((f) => setTimeout(f, 600)); }
        hilfe.textContent = "🔴 Jetzt! Mach ein Geräusch …";
        box.classList.add("lb-nimmt");
        const q = mik.ac, n = Math.round(q.sampleRate * AUFNAHME_MS / 1000), daten = new Float32Array(n);
        let pos = 0;
        const proc = q.createScriptProcessor(2048, 1, 1), still = q.createGain(); still.gain.value = 0;
        proc.onaudioprocess = (e) => { const ein = e.inputBuffer.getChannelData(0), k = Math.min(ein.length, n - pos);
          for (let i = 0; i < k; i++) daten[pos + i] = ein[i] / 4; pos += k; };
        mik.knoten.connect(proc); proc.connect(still).connect(q.destination);
        await new Promise((f) => setTimeout(f, AUFNAHME_MS + 120));
        mik.knoten.disconnect(proc); proc.disconnect(); still.disconnect();
        box.classList.remove("lb-nimmt");
        if (aus) return;
        /* Stille vorn weg, lauter machen, auf 22 kHz verkleinern */
        let start = daten.findIndex((x) => Math.abs(x) > 0.02);
        if (start < 0) { hilfe.textContent = "🤫 Das war zu leise – noch mal!"; ton("fehler"); return; }
        start = Math.max(0, start - Math.round(q.sampleRate * 0.01));
        const teil = daten.subarray(start, pos);
        let spitze = 0; for (const x of teil) spitze = Math.max(spitze, Math.abs(x));
        const faktor = Math.min(8, 0.9 / Math.max(spitze, 0.01)), ziel = 22050, schritt = q.sampleRate / ziel;
        const klein = new Float32Array(Math.floor(teil.length / schritt));
        for (let i = 0; i < klein.length; i++) { const p = i * schritt, a = Math.floor(p), b = Math.min(teil.length - 1, a + 1);
          klein[i] = (teil[a] + (teil[b] - teil[a]) * (p - a)) * faktor; }
        const antwort = await fetch("/api/lieder/aufnahme?name=" + encodeURIComponent(`Aufnahme ${stand.aufnahmen.length + 1}`), { method: "POST", body: wav(klein, ziel), headers: { ...anfrageKopf(false), "Content-Type": "audio/wav" } });
        const d = await antwort.json();
        if (!antwort.ok) throw new Error(d.fehler || "Speichern ging nicht.");
        stand = await api.hole("/api/lieder");
        const k = "auf:" + d.aufnahme.id;
        lied.spuren[y].klang = k;
        await laden(k, quelle);
        klangSpielen(k, acHolen().currentTime + 0.05);
        hilfe.textContent = "🎙 Aufgenommen! Dein Geräusch ist jetzt in der Spur.";
        ton("sieg");
      } catch (e) { hilfe.textContent = "⚠ " + e.message; ton("fehler"); }
      finally { nimmt = false; box.classList.remove("lb-nimmt"); mik.stopp(); zeichne(); }
    }

    /* ---------- Laden */
    api.hole("/api/lieder").then(async (d) => {
      stand = d;
      if (d.samples) {
        try {
          samples = (await quelle.titelTief("", 200, 2)).map((t) => ({ pfad: t.pfad, name: t.name, kategorie: t.albumPfad ? t.album : "" }));
        } catch (_) { samples = []; }
      }
      zeichne();
    }).catch(() => {});
    zeichne();

    return {
      taste(t) {
        if (auswahl) {
          if (t === "Escape" || t === "Backspace") { ebeneZu(); return true; }
          return auswahl.taste(t);
        }
        const n = lied.spuren.length, laenge = lied.spuren[0].schritte.length;
        if (t === "ArrowUp") { if (zeile === n) spalte = 1; zeile = Math.max(0, zeile - 1); }
        else if (t === "ArrowDown") { if (zeile === n - 1) spalte = 0; zeile = Math.min(n, zeile + 1); }   /* in die Knopfleiste: auf „Abspielen“ */
        else if (t === "ArrowLeft") spalte = zeile === n ? (spalte + KNOEPFE.length - 1) % KNOEPFE.length : Math.max(0, spalte - 1);
        else if (t === "ArrowRight") spalte = zeile === n ? (spalte + 1) % KNOEPFE.length : Math.min(laenge, spalte + 1);
        else if (t === "Enter" || t === " ") {
          if (zeile === n) { knopfAktion(KNOEPFE[spalte][0]); return true; }
          if (spalte === 0) { klangWaehlen(zeile); return true; }
          const s = lied.spuren[zeile], x = spalte - 1, an = s.schritte[x] !== "x";
          s.schritte = s.schritte.slice(0, x) + (an ? "x" : ".") + s.schritte.slice(x + 1);
          if (an) { laden(s.klang, quelle); klangSpielen(s.klang, acHolen().currentTime + 0.01, s.laut ?? 1); }
        }
        else if (["MediaPlayPause", "MediaPlay", "MediaPause", "p"].includes(t)) { abspielen(!spieler); return true; }
        else return false;
        ton("bewegen", { laut: 0.3 });
        zeichne();
        return true;
      },
      schliesse() { aus = true; spieler?.stopp(); },
    };
  },
};
