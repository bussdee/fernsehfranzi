/* FernsehFranzi 8.0.129 - Lied-Bastler: eigene Lieder aus Klängen bauen (Step-Sequencer).
 *
 * Raster mit 4 Spuren × 16 Schritten (eine Spur = ein Klang). Pfeile wählen, OK setzt/entfernt einen Klotz, OK auf dem
 * Klang links wählt einen anderen Klang. Unten: Abspielen, Tempo, Aufnehmen, Speichern, Meine Lieder, Leeren.
 * Klänge: eingebaut (im Browser erzeugt, gehen immer), eigene Aufnahmen (USB-Mikro, 2 s) und Samples aus dem Klang-Ordner
 * „Samples“ der Eltern (Unterordner = Kategorie). Gespeichert wird das Lied als Liste (verweist auf die Klänge).
 * Pi 3: Web-Audio mit vorab dekodierten Puffern, Zeitplan 120 ms voraus, höchstens 6 Spuren.
 * 8.0.156 Tonstudio: Reiter oben - 🥁 Takte (das Raster), 🎼 Großes Lied (Takte hintereinander), 🎙 Aufnahmen (beschriften,
 * sortieren, löschen), 🔊 Soundboard (tonstudio.js). Klänge auch aus dem Sound-Archiv der Eltern (arc:).
 */
import { el, sichtbarMachen, franzi as franziFigur, anfrageKopf } from "../gemeinsam.js";
import { kopf, ton } from "./kern.js";
import { mikroOeffnen } from "./mikro.js";
import { musikQuelle } from "../musik.js";
import { MODI, liedAnsicht, aufnahmenAnsicht, boardAnsicht } from "./tonstudio.js";
import { namensTastatur } from "./huepfen-highscore.js";

export const EINGEBAUT = {
  trommel: ["🥁", "Trommel"], klatschen: ["👏", "Klatschen"], hihat: ["✨", "Zischen"], bass: ["🎸", "Bass"],
  glocke: ["🔔", "Glocke"], piep: ["🐤", "Piep"], tom: ["🛢️", "Tonne"], rassel: ["🎊", "Rassel"], pups: ["💨", "Pups"], miau: ["🐱", "Miau"],
};
const VORLAGE = [["ein:trommel", "x...x...x...x..."], ["ein:klatschen", "....x.......x..."], ["ein:hihat", "..x...x...x...x."], ["ein:glocke", "................"]];
const AUFNAHME_MS = 2000;

let ac = null;
const acHolen = () => { ac = ac || new AudioContext(); if (ac.state === "suspended") ac.resume().catch(() => {}); return ac; };
window.addEventListener("ff-zu", () => ac?.suspend?.()?.catch?.(() => {}));   /* v9: Ton-Ausgabe schlafen legen */
const puffer = new Map();                                    /* Klang → AudioBuffer (oder Promise beim Laden) */
let rauschen = null;
function rauschPuffer(a) {
  if (!rauschen) { rauschen = a.createBuffer(1, a.sampleRate, a.sampleRate); const d = rauschen.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; }
  return rauschen;
}

/** eingebauten Klang zur Zeit t spielen */
function synth(name, t, laut, ziel) {
  const a = ziel.context, g = a.createGain();                  /* v9: auch in einem Rechen-Kontext (folgeRechnen) */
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
  const url = klang.startsWith("auf:") ? `/api/lieder/aufnahme?id=${encodeURIComponent(klang.slice(4))}`
    : klang.startsWith("arc:") ? `/api/lieder/archiv?id=${encodeURIComponent(klang.slice(4))}` : quelle?.datei(klang.slice(4));
  if (!url) return Promise.resolve(null);
  const p = fetch(url).then((a) => (a.ok ? a.arrayBuffer() : Promise.reject(new Error("fehlt"))))
    .then((b) => acHolen().decodeAudioData(b)).then((buf) => { puffer.set(klang, buf); return buf; })
    .catch(() => { puffer.delete(klang); return null; });
  puffer.set(klang, p);
  return p;
}

export function klangSpielen(klang, t, laut = 1, ziel = null) {
  ziel = ziel || acHolen().destination;
  const a = ziel.context;
  if (klang.startsWith("ein:")) { synth(klang.slice(4), t, laut, ziel); return; }
  const buf = puffer.get(klang);
  if (!(buf instanceof AudioBuffer)) return;
  const s = a.createBufferSource(), g = a.createGain(); s.buffer = buf; g.gain.value = laut;
  s.connect(g).connect(ziel); s.start(t);
  return s;
}

/** Abspieler für ein Lied: beiSchritt(nr) wird passend zum Klang gerufen. Rückgabe {stopp, tempo(neu)} */
export function liedAbspielen(lied, quelle, beiSchritt = () => {}, schleife = true) {
  return folgeAbspielen([lied], quelle, (nr) => beiSchritt(nr), schleife);
}

/** 8.0.156: mehrere Takte lückenlos hintereinander (jeder mit seinem Tempo). beiSchritt(schritt, taktNr); am Ende (-1, -1). */
export function folgeAbspielen(takte, quelle, beiSchritt = () => {}, schleife = true) {
  const a = acHolen();
  takte.forEach((l) => l.spuren.forEach((s) => laden(s.klang, quelle)));
  let t = 0, schritt = 0, naechste = a.currentTime + 0.1, aus = false, tempo = null;
  const uhr = setInterval(() => {
    while (!aus && naechste < a.currentTime + 0.12) {
      const lied = takte[t], laenge = lied.spuren[0]?.schritte.length || 16;
      for (const s of lied.spuren) if (s.schritte[schritt] === "x") klangSpielen(s.klang, naechste, s.laut ?? 1);
      const nr = schritt, tn = t, wann = (naechste - a.currentTime) * 1000;
      setTimeout(() => { if (!aus) beiSchritt(nr, tn); }, Math.max(0, wann));
      naechste += 60 / (tempo ?? lied.tempo) / 4;
      if (++schritt >= laenge) {
        schritt = 0;
        if (++t >= takte.length) {
          t = 0;
          if (!schleife) { aus = true; clearInterval(uhr); setTimeout(() => beiSchritt(-1, -1), Math.max(0, (naechste - a.currentTime) * 1000)); }
        }
      }
    }
  }, 25);
  return { stopp() { aus = true; clearInterval(uhr); }, tempo(neu) { tempo = neu; }, get laeuft() { return !aus; } };
}

/** v9: Takte hintereinander als Proben (mono) rechnen - die Begleitung für die Mehrspur-Aufnahme. Jeder Takt wird nur einmal
 *  gerechnet und dann aneinandergelegt, Ausklänge überlappen. Rückgabe Int16Array, höchstens sekunden lang. */
export async function folgeRechnen(takte, quelle, rate, sekunden) {
  const lange = (l) => (l.spuren[0]?.schritte.length || 16) * 15 / l.tempo, AUSKLANG = 1.5, fertig = new Map();
  for (const l of new Set(takte)) {
    await Promise.all(l.spuren.map((s) => laden(s.klang, quelle)));
    const oc = new OfflineAudioContext(1, Math.ceil((lange(l) + AUSKLANG) * rate), rate);
    for (const s of l.spuren) [...s.schritte].forEach((x, i) => { if (x === "x") klangSpielen(s.klang, i * 15 / l.tempo, s.laut ?? 1, oc.destination); });
    fertig.set(l, (await oc.startRendering()).getChannelData(0));
  }
  const gesamt = Math.min(sekunden, takte.reduce((a, l) => a + lange(l), 0)), summe = new Float32Array(Math.round(gesamt * rate));
  let t = 0, spitze = 0.001;
  for (const l of takte) {
    const o = Math.round(t * rate), d = fertig.get(l);
    for (let i = 0, n = Math.min(d.length, summe.length - o); i < n; i++) summe[o + i] += d[i];
    t += lange(l);
  }
  for (const x of summe) if (Math.abs(x) > spitze) spitze = Math.abs(x);
  const mal = 32767 * Math.min(1, 0.9 / spitze);
  return Int16Array.from(summe, (x) => x * mal);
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
    const { inhalt, punkte, hilfe } = kopf(box, "🎹 Tonstudio", "Pfeile wählen · OK setzt einen Klotz · OK auf dem Klang links: anderer Klang · ↑ oben: Reiter");
    const quelle = musikQuelle(api, "lied-samples");
    let stand = { lieder: [], aufnahmen: [], samples: false };
    let lied = { id: "", name: "Mein Lied", tempo: 100, spuren: VORLAGE.map(([klang, schritte]) => ({ klang, schritte, laut: 1 })) };
    let zeile = 0, spalte = 1, spieler = null, kopfSchritt = -1, auswahl = null, nimmt = false, aus = false;
    const KNOEPFE = [["spielen", "▶ Abspielen"], ["langsamer", "🐢 −"], ["schneller", "🐇 +"], ["aufnehmen", "🎙 Aufnehmen"],
                     ["speichern", "💾 Speichern"], ["lieder", "📂 Meine Takte"], ["leeren", "🧹 Leeren"]];
    const tanz = el("div", { class: "lb-tanz" }, franziFigur("froh", "lb-franzi"));
    const raster = el("div", { class: "lb-raster" });
    const knopfLeiste = el("div", { class: "lb-knoepfe" });
    const info = el("div", { class: "lb-info" });
    const ebene = el("div", { class: "lb-ebene", hidden: true });
    /* 8.0.156: Reiter oben; zeile -1 = in der Reiter-Leiste */
    let modus = "takt", ansicht = null;
    /* v9: Im Tonstudio ist jeder Bereich eine eigene Tür - dann ohne Reiter */
    const EINZELN = { takt: "Takt bauen", lied: "Lied bauen", aufnahmen: "Kurze Geräusche", board: "Klang-Tasten" };
    const einzeln = api.imStudio && EINZELN[api.start] ? api.start : "";
    const reiter = el("div", { class: "ts-reiter" });
    const taktBox = el("div", { class: "ts-taktbox" }, raster, knopfLeiste);
    const bereich = el("div", { class: "ts-bereich" });
    inhalt.replaceChildren(el("div", { class: "lb" }, el("div", { class: "lb-oben" }, reiter, info, tanz), taktBox, bereich, ebene));
    const hops = () => { tanz.classList.remove("hops"); void tanz.offsetWidth; tanz.classList.add("hops"); };
    function reiterZeigen() {
      if (einzeln) return;
      reiter.replaceChildren(...MODI.map(([id, text]) => el("button", { type: "button", tabindex: "-1",
        class: "knopf ts-r" + (modus === id ? " aktiv" : "") + (zeile === -1 && modus === id ? " gewaehlt" : ""), text,
        onclick: () => modusWechseln(id) })));
    }
    function modusWechseln(id) {
      ansicht?.weg(); abspielen(false);
      modus = id; ansicht = null;
      taktBox.hidden = id !== "takt"; info.hidden = id !== "takt"; bereich.hidden = id === "takt";
      if (id !== "takt") {
        ansicht = ansichten[id]; bereich.replaceChildren(ansicht.wurzel); ansicht.zeichne();
        neuLaden().catch(() => {});                              /* frisch vom Server (z. B. neue Archiv-Klänge der Eltern) */
        hilfe.textContent = { lied: "OK auf ＋ legt einen Takt dazu · OK auf einem Takt: verdoppeln, verschieben, austauschen",
          aufnahmen: "OK auf einer Aufnahme: anhören, Name, Bild, schützen, verschieben, löschen",
          board: "OK spielt ab · ✏️ Felder belegen · Tastatur 1 … 0" }[id];
      } else hilfe.textContent = "Pfeile wählen · OK setzt einen Klotz · OK auf dem Klang links: anderer Klang · ↑ oben: Reiter";
      zeichne();
    }

    const klangName = (k) => {
      if (k.startsWith("ein:")) { const e = EINGEBAUT[k.slice(4)]; return e ? `${e[0]} ${e[1]}` : k; }
      if (k.startsWith("auf:")) { const a = stand.aufnahmen.find((x) => x.id === k.slice(4)); return (a?.bild || "🎙") + " " + (a?.name || "Aufnahme"); }
      if (k.startsWith("arc:")) return "🎧 " + (stand.archiv?.find((x) => x.id === k.slice(4))?.name || "Klang");
      if (k.startsWith("lied:")) return "🥁 " + (stand.lieder.find((x) => x.id === k.slice(5))?.name || "Takt");
      if (k.startsWith("song:")) return "🎼 " + (stand.songs?.find((x) => x.id === k.slice(5))?.name || "Lied");
      return "🥁 " + k.split("/").pop().replace(/\.[a-z0-9]+$/i, "");          /* 8.0.185: Name aus dem Dateinamen */
    };
    function zeichne() {
      reiterZeigen();
      if (modus !== "takt") { ansicht?.zeichne(); return; }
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
      if (nr % 4 === 0) hops();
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
    function ebeneZeigen(titel, eintraege, gewaehlt = 0, klasse = "") {
      ebene.hidden = false;
      let i = Math.max(0, gewaehlt);
      const liste = el("div", { class: "lb-liste " + klasse });
      const knoepfe = eintraege.map((e, n) => el("button", { type: "button", tabindex: "-1", class: "knopf", text: e.text, onclick: () => { i = n; e.aktion(); } }));
      liste.append(...knoepfe);
      ebene.replaceChildren(el("h3", { text: titel }), liste);
      const zeige = () => { knoepfe.forEach((k, n) => k.classList.toggle("gewaehlt", n === i)); if (knoepfe[i]) sichtbarMachen(knoepfe[i]); eintraege[i]?.vorher?.(); };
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
    /* 8.0.156: Namen eintippen (Fernbedienung/Joypad) und Ja/Nein-Frage in der Auswahl-Ebene */
    function tastatur(opt) {
      ebene.hidden = false;
      const f = namensTastatur(ebene, { ...opt, ok: (n) => { auswahl = null; opt.ok(n); }, abbruch: () => { (opt.abbruch || ebeneZu)(); } });
      auswahl = { taste: f, eigenesStop: true };
    }
    function frage(text, ja) {
      ebeneZeigen(text, [{ text: "↩ Nein, lieber nicht", aktion: ebeneZu }, { text: "✔ Ja", aktion: async () => { ebeneZu(); await ja(); zeichne(); } }]);
    }
    /* 8.0.185: Samples Ordner für Ordner wie auf dem Server (Unterordner = Kategorie), erst beim Öffnen geladen */
    async function samplesZeigen(pfad, nimm, zurueck) {
      let d;
      try { d = await quelle.liste(pfad); }
      catch (e) { hilfe.textContent = "⚠ Samples: " + e.message; ton("fehler"); return; }
      const name = pfad ? pfad.split("/").pop() : "Samples";
      const hoch = () => (pfad ? samplesZeigen(pfad.split("/").slice(0, -1).join("/"), nimm, zurueck) : zurueck());
      const eintraege = [
        ...d.ordner.map((o) => ({ text: `📁 ${o.name}`, aktion: () => samplesZeigen(o.pfad, nimm, () => samplesZeigen(pfad, nimm, zurueck)) })),
        ...d.titel.map((t) => {
          const k = "smp:" + t.pfad;
          return { text: klangName(k), aktion: () => nimm(k), vorher: () => laden(k, quelle).then(() => klangSpielen(k, acHolen().currentTime + 0.02)) };
        }),
        { text: "↩ Zurück", aktion: hoch }];
      if (eintraege.length === 1) eintraege.unshift({ text: "(dieser Ordner ist leer)", aktion: hoch });
      ebeneZeigen(`📁 ${name}`, eintraege);
    }
    /* 8.0.185: erst die Art wählen (eingebaut, Aufnahmen, Mama & Papa nach Kategorie, Samples nach Ordnern) */
    function klangWaehlen(y) {
      const nimm = (k) => { lied.spuren[y].klang = k; laden(k, quelle).then(() => klangSpielen(k, acHolen().currentTime + 0.02)); ebeneZu(); };
      const probe = (k) => () => laden(k, quelle).then(() => klangSpielen(k, acHolen().currentTime + 0.02));
      const zurueck = () => klangWaehlen(y);
      const gruppe = (titel, ks) => () => ebeneZeigen(titel, [...ks.map((k) => ({ text: klangName(k), aktion: () => nimm(k), vorher: probe(k) })),
        { text: "↩ Zurück", aktion: zurueck }], Math.max(0, ks.indexOf(lied.spuren[y].klang)));
      const archiv = stand.archiv || [];
      const kategorien = [...new Set(archiv.map((a) => a.kategorie || ""))];
      const archivGruppe = () => (kategorien.length <= 1 ? gruppe("Klänge von Mama & Papa", archiv.map((a) => "arc:" + a.id))()
        : ebeneZeigen("Klänge von Mama & Papa", [...kategorien.map((kat) => ({ text: `📁 ${kat || "Ohne Kategorie"}`,
          aktion: () => ebeneZeigen(kat || "Ohne Kategorie", [...archiv.filter((a) => (a.kategorie || "") === kat).map((a) => ({ text: klangName("arc:" + a.id), aktion: () => nimm("arc:" + a.id), vorher: probe("arc:" + a.id) })),
            { text: "↩ Zurück", aktion: archivGruppe }]) })), { text: "↩ Zurück", aktion: zurueck }]));
      ebeneZeigen("Welcher Klang für diese Spur?", [
        { text: "🥁 Eingebaute Klänge", aktion: gruppe("Eingebaute Klänge", Object.keys(EINGEBAUT).map((k) => "ein:" + k)) },
        ...(stand.aufnahmen.length ? [{ text: "🎙 Meine Aufnahmen", aktion: gruppe("Meine Aufnahmen", stand.aufnahmen.map((a) => "auf:" + a.id)) }] : []),
        ...(archiv.length ? [{ text: "🎧 Klänge von Mama & Papa", aktion: archivGruppe }] : []),
        ...(stand.samples ? [{ text: "📁 Samples", aktion: () => samplesZeigen("", nimm, zurueck) }] : []),
        { text: "↩ Zurück", aktion: ebeneZu }]);
    }
    function liederZeigen() {
      if (!stand.lieder.length) { hilfe.textContent = "Noch keine gespeicherten Lieder – bau eins und drück 💾."; ton("fehler"); return; }
      ebeneZeigen("Meine Takte", [...stand.lieder.slice().reverse().map((l) => ({ text: `🥁 ${l.name}`, aktion: () => ebeneZeigen(l.name, [
        { text: "📂 Öffnen", aktion: () => {
          abspielen(false);
          lied = JSON.parse(JSON.stringify(l)); zeile = 0; spalte = 1; ebeneZu(); hilfe.textContent = `„${l.name}“ geladen – ▶ zum Anhören.`;
          lied.spuren.forEach((s) => laden(s.klang, quelle));
        } },
        { text: "🔊 Auf eine Klang-Taste", aktion: () => { ebeneZu(); ansichten.board.belegeMit("lied:" + l.id, "🥁"); } },
        { text: "🗑 Löschen", aktion: () => frage(`Takt „${l.name}“ wirklich löschen?`, async () => {
          try { await api.sende("/api/lieder/lied-loeschen", { id: l.id }); if (lied.id === l.id) lied.id = ""; await neuLaden(); hilfe.textContent = "🗑 Gelöscht."; }
          catch (e) { hilfe.textContent = "⚠ " + e.message; ton("fehler"); }
        }) },
        { text: "↩ Zurück", aktion: ebeneZu }]) })), { text: "↩ Zurück", aktion: ebeneZu }]);
    }
    function nameUndSpeichern() {
      const namen = ["Mein Lied", "Franzis Tanz", "Trommel-Party", "Gute-Laune-Lied", "Pups-Konzert", "Schlaflied", "Hüpf-Lied", "Zauber-Melodie"];
      const eintraege = [...(lied.id ? [{ text: `💾 „${lied.name}“ überschreiben`, aktion: () => speichern(lied.name, lied.id) }] : []),
        ...namen.map((n) => ({ text: (lied.id ? "Neu als: " : "") + n, aktion: () => speichern(n, "") })), { text: "↩ Zurück", aktion: ebeneZu }];
      ebeneZeigen("Wie heißt dein Lied?", eintraege);
    }
    async function speichern(name, id) {
      try {
        const r = await api.sende("/api/lieder/lied", { ...lied, name, id, projekt: api.projekt });
        lied = r.lied; stand = await api.hole("/api/lieder");
        ebeneZu(); ton("sieg"); hilfe.textContent = `💾 „${lied.name}“ ist gespeichert.`;
      } catch (e) { ebeneZu(); hilfe.textContent = "⚠ " + e.message; ton("fehler"); }
    }

    /* ---------- Aufnehmen (2 s vom USB-Mikro → Aufnahme → neuer Klang der gewählten Spur) */
    async function aufnehmen() {
      const y = Math.max(0, Math.min(zeile, lied.spuren.length - 1));
      const a = await aufnahmeMachen(AUFNAHME_MS / 1000);
      if (!a) return;
      const k = "auf:" + a.id;
      lied.spuren[y].klang = k;
      await laden(k, quelle);
      klangSpielen(k, acHolen().currentTime + 0.05);
      hilfe.textContent = "🎙 Aufgenommen! Dein Geräusch ist jetzt in der Spur. Name und Bild: Reiter 🎙 Aufnahmen.";
      zeichne();
    }
    /* 8.0.156: Aufnahme von 2, 5 oder 10 Sekunden → Eintrag vom Server (oder null) */
    async function aufnahmeMachen(sekunden) {
      if (nimmt) return null;
      abspielen(false);
      nimmt = true;
      const mik = await mikroOeffnen();
      if (!mik) { nimmt = false; hilfe.textContent = "🎙 Kein Mikrofon gefunden."; ton("fehler"); return null; }
      try {
        for (const n of ["3", "2", "1"]) { if (aus) return null; hilfe.textContent = `🎙 Gleich geht's los … ${n}`; ton("bewegen"); await new Promise((f) => setTimeout(f, 600)); }
        hilfe.textContent = sekunden > 2 ? `🔴 Jetzt! ${sekunden} Sekunden …` : "🔴 Jetzt! Mach ein Geräusch …";
        box.classList.add("lb-nimmt");
        const q = mik.ac, n = Math.round(q.sampleRate * sekunden), daten = new Float32Array(n);
        let pos = 0;
        const proc = q.createScriptProcessor(2048, 1, 1), still = q.createGain(); still.gain.value = 0;
        proc.onaudioprocess = (e) => { const ein = e.inputBuffer.getChannelData(0), k = Math.min(ein.length, n - pos);
          for (let i = 0; i < k; i++) daten[pos + i] = ein[i] / 4; pos += k; };
        mik.knoten.connect(proc); proc.connect(still).connect(q.destination);
        for (let rest = sekunden; rest > 0; rest--) {
          if (sekunden > 2) hilfe.textContent = `🔴 Aufnahme … noch ${rest} s`;
          await new Promise((f) => setTimeout(f, 1000));
        }
        await new Promise((f) => setTimeout(f, 120));
        mik.knoten.disconnect(proc); proc.disconnect(); still.disconnect();
        box.classList.remove("lb-nimmt");
        if (aus) return null;
        /* Stille vorn weg, lauter machen, auf 22 kHz verkleinern */
        let start = daten.findIndex((x) => Math.abs(x) > 0.02);
        if (start < 0) { hilfe.textContent = "🤫 Das war zu leise – noch mal!"; ton("fehler"); return null; }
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
        hilfe.textContent = "🎙 Aufgenommen!";
        ton("sieg");
        return d.aufnahme;
      } catch (e) { hilfe.textContent = "⚠ " + e.message; ton("fehler"); return null; }
      finally { nimmt = false; box.classList.remove("lb-nimmt"); mik.stopp(); zeichne(); }
    }

    /* ---------- 8.0.156: die Tonstudio-Bereiche */
    async function neuLaden() { stand = await api.hole("/api/lieder"); zeichne(); }
    const ctx = {
      api, stand: () => stand, neuLaden, hops, eingebaut: EINGEBAUT, klangName,
      hilfe: (t) => { hilfe.textContent = t; },
      liste: ebeneZeigen, zu: ebeneZu, tastatur, frage,
      klangLaden: (k) => laden(k, quelle),
      klangSpielen: (k) => klangSpielen(k, acHolen().currentTime + 0.02),
      folgeAbspielen: (takte, bei, schleife) => folgeAbspielen(takte, stand.samples ? quelle : null, bei, schleife),
      aufnehmen: aufnahmeMachen,
      aufsBoard: (k, bild) => ansichten.board.belegeMit(k, bild),
      samplesZeigen,                                                 /* 8.0.185: auch fürs Soundboard */
    };
    const ansichten = { lied: liedAnsicht(ctx), aufnahmen: aufnahmenAnsicht(ctx), board: boardAnsicht(ctx) };
    bereich.hidden = true;
    if (einzeln) {
      box.classList.add("lb-einzeln");                               /* v9: ohne Reiter gehört der ganze Platz diesem Bereich */
      box.querySelector(".overlay-kopf h2").textContent = EINZELN[einzeln];
      hilfe.textContent = "Pfeile wählen · OK setzt einen Klotz · OK auf dem Klang links: anderer Klang";
      if (einzeln !== "takt") { modusWechseln(einzeln); zeile = 0; zeichne(); }
    }

    /* ---------- Laden */
    api.hole("/api/lieder").then(async (d) => {
      stand = d;
      zeichne();
    }).catch(() => {});
    zeichne();

    return {
      taste(t) {
        if (auswahl) {
          if ((t === "Escape" || t === "Backspace") && !auswahl.eigenesStop) { ebeneZu(); return true; }
          return auswahl.taste(t);
        }
        if (zeile === -1) {                                      /* Reiter-Leiste */
          const i = MODI.findIndex(([id]) => id === modus);
          if (t === "ArrowLeft" || t === "ArrowRight") { modusWechseln(MODI[(i + (t === "ArrowLeft" ? MODI.length - 1 : 1)) % MODI.length][0]); ton("bewegen"); return true; }
          if (t === "ArrowDown" || t === "Enter") { zeile = 0; spalte = modus === "takt" ? 1 : spalte; zeichne(); return true; }
          if (t === "ArrowUp") return true;
          return false;
        }
        if (ansicht) {
          const r = ansicht.taste(t);
          if (r === "oben") { if (einzeln) return true; zeile = -1; zeichne(); ton("bewegen", { laut: 0.3 }); return true; }
          return r;
        }
        const n = lied.spuren.length, laenge = lied.spuren[0].schritte.length;
        if (t === "ArrowUp") { if (zeile === 0) { if (einzeln) return true; zeile = -1; zeichne(); return true; } if (zeile === n) spalte = 1; zeile = zeile - 1; }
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
      schliesse() { aus = true; spieler?.stopp(); ansicht?.weg(); ansichten.board.weg(); },
    };
  },
};
