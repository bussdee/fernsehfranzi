/* FernsehFranzi 6.6 (6.9.25: Amsel, Kuckuck, Stereo im Wald) - Geräusche der Weckszenen, selbst erzeugt (keine fremden Dateien):
 *   ostsee: Wellenrauschen (gefiltertes Rauschen, das langsam an- und abschwillt) und ab und zu Möwen
 *   wald:   leiser Wind in den Bäumen und Vogelzwitschern
 * Alles wird über die Dauer des Sonnenaufgangs sanft lauter (von still bis ZIEL), damit niemand erschrickt.
 * starte(szene, dauerMs) -> Funktion zum Beenden (oder null, wenn die Szene keine Geräusche hat).
 * 8.0.30: Hügel mit Wind, Feldlerche und Kuhglocke; Ostsee mit Brandung und Boje; Wald mit Bach und Specht.
 *   Eigener Klang aus dem Weckton-Ordner statt der erzeugten Geräusche; eingebaute Weckmelodien (melodie()).
 */
const ZIEL = 0.7;            /* 8.0.39: lauter (vorher 0.35 und sehr langsam lauter - kaum zu hören) */

/** 8.0.39: Lautstärke-Anteil in Minute k (0 = erste Minute) bei n Minuten Sonnenaufgang: Start 20 %, jede Minute
 *  mindestens 25 % mehr, spätestens zur Weckzeit 100 %. Beispiel 5 min: 20, 45, 70, 95, 100 %. */
export function stufe(k, n) {
  const gleichmaessig = n > 1 ? 0.2 + 0.8 * k / (n - 1) : 1;
  return Math.min(1, Math.max(gleichmaessig, 0.2 + 0.25 * k));
}
function stufenPlan(gain, ac, dauerMs, ziel) {
  const n = Math.max(1, Math.round(dauerMs / 60000));
  gain.setValueAtTime(0.0001, ac.currentTime);
  for (let k = 0; k < n; k++) gain.linearRampToValueAtTime(ziel * stufe(k, n), ac.currentTime + k * 60 + 3);   /* 3 s gleiten */
}

function rauschen(ac, sekunden = 3) {
  const puffer = ac.createBuffer(1, ac.sampleRate * sekunden, ac.sampleRate);
  const d = puffer.getChannelData(0);
  let braun = 0;
  for (let i = 0; i < d.length; i++) {        /* braunes Rauschen klingt weicher als weißes */
    braun = (braun + 0.02 * (Math.random() * 2 - 1)) / 1.02;
    d[i] = braun * 3.5;
  }
  const quelle = ac.createBufferSource();
  quelle.buffer = puffer;
  quelle.loop = true;
  return quelle;
}

function zwitschern(ac, ziel, t, { von = 2600, bis = 3800, anzahl = 4, laut = 0.12 } = {}) {
  for (let i = 0; i < anzahl; i++) {
    const o = ac.createOscillator(), g = ac.createGain(), s = t + i * (0.11 + Math.random() * 0.08);
    const f = von + Math.random() * (bis - von);
    o.type = "sine";
    o.frequency.setValueAtTime(f, s);
    o.frequency.exponentialRampToValueAtTime(f * (1.2 + Math.random() * 0.4), s + 0.06);
    o.frequency.exponentialRampToValueAtTime(f * 0.9, s + 0.1);
    g.gain.setValueAtTime(0.0001, s);
    g.gain.exponentialRampToValueAtTime(laut, s + 0.015);
    g.gain.exponentialRampToValueAtTime(0.0001, s + 0.1);
    o.connect(g).connect(ziel);
    o.start(s);
    o.stop(s + 0.12);
  }
}

function moewe(ac, ziel, t) {
  for (let i = 0; i < 2 + Math.floor(Math.random() * 2); i++) {
    const o = ac.createOscillator(), filter = ac.createBiquadFilter(), g = ac.createGain(), s = t + i * 0.42;
    o.type = "sawtooth";
    o.frequency.setValueAtTime(1500, s);
    o.frequency.exponentialRampToValueAtTime(950, s + 0.32);
    filter.type = "bandpass"; filter.frequency.value = 1400; filter.Q.value = 3;
    g.gain.setValueAtTime(0.0001, s);
    g.gain.exponentialRampToValueAtTime(0.09, s + 0.05);
    g.gain.exponentialRampToValueAtTime(0.0001, s + 0.34);
    o.connect(filter).connect(g).connect(ziel);
    o.start(s);
    o.stop(s + 0.36);
  }
}

/* 6.9.25: Ruf von links oder rechts (Stereo) - jeder Vogel sitzt woanders */
function seite(ac, ziel) {
  try { const p = ac.createStereoPanner(); p.pan.value = Math.random() * 1.6 - 0.8; p.connect(ziel); return p; } catch (_) { return ziel; }
}

/** Amsel: kleine Melodie aus 5-8 gleitenden Tönen (eigene Erfindung, klingt nach Frühlingsmorgen) */
function amsel(ac, ziel, t) {
  const aus = seite(ac, ziel);
  let s = t, f = 1500 + Math.random() * 500;
  for (let i = 0; i < 5 + Math.floor(Math.random() * 4); i++) {
    const o = ac.createOscillator(), g = ac.createGain(), lang = 0.1 + Math.random() * 0.16;
    const naechste = Math.max(1100, Math.min(2800, f * (0.8 + Math.random() * 0.5)));
    o.type = "sine";
    o.frequency.setValueAtTime(f, s); o.frequency.exponentialRampToValueAtTime(naechste, s + lang);
    g.gain.setValueAtTime(0.0001, s); g.gain.exponentialRampToValueAtTime(0.07, s + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, s + lang);
    o.connect(g).connect(aus); o.start(s); o.stop(s + lang + 0.02);
    f = naechste; s += lang + 0.03 + Math.random() * 0.06;
  }
}

/** Kuckuck in der Ferne: zwei weiche Töne, leise */
function kuckuck(ac, ziel, t) {
  const aus = seite(ac, ziel);
  for (const [f, s] of [[680, 0], [560, 0.38]]) {
    const o = ac.createOscillator(), g = ac.createGain();
    o.type = "sine"; o.frequency.setValueAtTime(f, t + s); o.frequency.linearRampToValueAtTime(f * 0.97, t + s + 0.28);
    g.gain.setValueAtTime(0.0001, t + s); g.gain.exponentialRampToValueAtTime(0.05, t + s + 0.04); g.gain.exponentialRampToValueAtTime(0.0001, t + s + 0.3);
    o.connect(g).connect(aus); o.start(t + s); o.stop(t + s + 0.32);
  }
}

/** 8.0.30: Feldlerche - schnelles, hohes Trillern über den Hügeln */
function lerche(ac, ziel, t) {
  const aus = seite(ac, ziel);
  for (let i = 0; i < 10 + Math.floor(Math.random() * 10); i++) {
    const o = ac.createOscillator(), g = ac.createGain(), s = t + i * 0.07, f = 3000 + Math.random() * 1400;
    o.type = "sine"; o.frequency.setValueAtTime(f, s); o.frequency.exponentialRampToValueAtTime(f * (0.85 + Math.random() * 0.3), s + 0.05);
    g.gain.setValueAtTime(0.0001, s); g.gain.exponentialRampToValueAtTime(0.045, s + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, s + 0.06);
    o.connect(g).connect(aus); o.start(s); o.stop(s + 0.07);
  }
}
/** 8.0.30: Glocke (Kuhglocke auf der Weide / Boje im Meer) - mehrere unharmonische Teiltöne, langes Ausklingen */
function glocke(ac, ziel, t, grund = 520, laut = 0.05, lang = 1.6) {
  const aus = seite(ac, ziel);
  for (const [faktor, anteil] of [[1, 1], [2.4, 0.5], [3.9, 0.3], [5.4, 0.15]]) {
    const o = ac.createOscillator(), g = ac.createGain();
    o.type = "sine"; o.frequency.value = grund * faktor;
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(laut * anteil, t + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t + lang / faktor * 1.5);
    o.connect(g).connect(aus); o.start(t); o.stop(t + lang * 1.6);
  }
}
/** 8.0.30: Specht - kurze Klopf-Folge */
function specht(ac, ziel, t) {
  const aus = seite(ac, ziel);
  for (let i = 0; i < 8 + Math.floor(Math.random() * 6); i++) {
    const o = ac.createOscillator(), g = ac.createGain(), s = t + i * 0.055;
    o.type = "triangle"; o.frequency.setValueAtTime(900, s); o.frequency.exponentialRampToValueAtTime(300, s + 0.03);
    g.gain.setValueAtTime(0.0001, s); g.gain.exponentialRampToValueAtTime(0.06 * (1 - i * 0.05), s + 0.003); g.gain.exponentialRampToValueAtTime(0.0001, s + 0.04);
    o.connect(g).connect(aus); o.start(s); o.stop(s + 0.05);
  }
}

/* 8.0.30: eigener Klang aus dem Weckton-Ordner (Eltern wählen ihn) - läuft in Schleife und wird langsam lauter */
function eigenerKlang(pfad, dauerMs, ziel) {
  const a = new Audio(`/api/wecker/ton?pfad=${encodeURIComponent(pfad)}`);
  a.loop = true; a.volume = 0.02;
  a.play().catch(() => {});
  const start = Date.now();
  const n = Math.max(1, Math.round(dauerMs / 60000));
  const takt = setInterval(() => { a.volume = Math.min(1, ziel * stufe(Math.floor((Date.now() - start) / 60000), n)); }, 1000);   /* 8.0.39 */
  return () => { clearInterval(takt); a.pause(); a.removeAttribute("src"); a.load(); };
}

/** Szenen-Geräusche (Sonnenaufgang, auf Wunsch auch zur Weckzeit). eigener = Pfad aus dem Weckton-Ordner statt der
 *  erzeugten Geräusche; ziel = Endlautstärke (zur Weckzeit lauter). */
export function starte(szene, dauerMs, eigener = "", ziel = ZIEL) {
  if (eigener) return eigenerKlang(eigener, dauerMs, Math.min(1, ziel * 2));
  if (!["ostsee", "wald", "huegel"].includes(szene)) return null;
  let ac;
  try { ac = new AudioContext(); } catch (_) { return null; }
  const haupt = ac.createGain();
  if (dauerMs >= 60000) stufenPlan(haupt.gain, ac, dauerMs, ziel);                 /* 8.0.39: Stufen je Minute */
  else { haupt.gain.setValueAtTime(0.0001, ac.currentTime); haupt.gain.linearRampToValueAtTime(ziel, ac.currentTime + 3); }
  haupt.connect(ac.destination);

  /* Grundrauschen: Ostsee zwei Wellen-Schichten, Wald Wind + Bach, Hügel leiser Wind */
  const schicht = (typ, freq, q, laut) => { const r = rauschen(ac), f = ac.createBiquadFilter(), g = ac.createGain();
    f.type = typ; f.frequency.value = freq; f.Q.value = q; g.gain.value = laut; r.connect(f).connect(g).connect(haupt); r.start(); return g; };
  const welle = szene === "ostsee" ? schicht("lowpass", 700, 0.7, 0.5) : schicht("bandpass", szene === "wald" ? 450 : 380, 0.6, szene === "wald" ? 0.18 : 0.12);
  const brandung = szene === "ostsee" ? schicht("bandpass", 1800, 0.8, 0.08) : null;
  if (szene === "wald") schicht("bandpass", 2600, 1.2, 0.05);                          /* Bach */

  let naechsteWelle = ac.currentTime, naechsterRuf = ac.currentTime + 3, naechsteGlocke = ac.currentTime + 12;
  const takt = setInterval(() => {               /* Ereignisse immer ein Stück im Voraus planen */
    const t = ac.currentTime;
    if (szene === "ostsee" && t + 1 > naechsteWelle) {
      const lang = 5 + Math.random() * 3;
      welle.gain.setTargetAtTime(0.75 + Math.random() * 0.25, naechsteWelle, lang * 0.25);
      welle.gain.setTargetAtTime(0.25, naechsteWelle + lang * 0.5, lang * 0.2);
      brandung.gain.setTargetAtTime(0.14, naechsteWelle + lang * 0.3, lang * 0.1);
      brandung.gain.setTargetAtTime(0.03, naechsteWelle + lang * 0.55, lang * 0.2);
      naechsteWelle += lang;
    }
    if (t + 1 > naechsterRuf) {
      const w = Math.random();
      if (szene === "ostsee") moewe(ac, haupt, naechsterRuf);
      else if (szene === "huegel") { if (w < 0.45) lerche(ac, haupt, naechsterRuf); else if (w < 0.7) amsel(ac, haupt, naechsterRuf);
        else zwitschern(ac, seite(ac, haupt), naechsterRuf, { anzahl: 3 + Math.floor(Math.random() * 3) }); }
      else if (w < 0.05) kuckuck(ac, haupt, naechsterRuf);
      else if (w < 0.1) specht(ac, haupt, naechsterRuf);
      else if (w < 0.36) amsel(ac, haupt, naechsterRuf);
      else zwitschern(ac, seite(ac, haupt), naechsterRuf, { anzahl: 3 + Math.floor(Math.random() * 5) });
      naechsterRuf += szene === "ostsee" ? 7 + Math.random() * 10 : szene === "huegel" ? 3 + Math.random() * 5 : 1.5 + Math.random() * 4;
    }
    if (szene !== "wald" && t + 1 > naechsteGlocke) {                  /* Kuhglocke / Boje, selten */
      glocke(ac, haupt, naechsteGlocke, szene === "ostsee" ? 330 : 620, szene === "ostsee" ? 0.04 : 0.025, szene === "ostsee" ? 3 : 1.2);
      naechsteGlocke += 15 + Math.random() * 20;
    }
  }, 500);
  if (ac.state === "suspended") ac.resume().catch(() => {});
  return () => { clearInterval(takt); try { ac.close(); } catch (_) { /* schon zu */ } };
}

/* 8.0.30: eingebaute Weckmelodien (selbst erzeugt), laufen in Schleife; lauter(ziel) regelt die Lautstärke */
export const MELODIEN = { spieluhr: "🎶 Spieluhr", glocken: "🔔 Glocken", fanfare: "🎺 Fanfare", vogel: "🐦 Vogelkonzert" };
const NOTEN = { spieluhr: [[784, 0.3], [659, 0.3], [523, 0.3], [659, 0.3], [784, 0.3], [1047, 0.6], [988, 0.3], [784, 0.6]],
                glocken: [[523, 0.5], [659, 0.5], [784, 0.5], [1047, 1.0]],
                fanfare: [[523, 0.18], [523, 0.18], [523, 0.18], [659, 0.5], [523, 0.25], [659, 0.25], [784, 0.9]] };
export function melodie(name) {
  let ac;
  try { ac = new AudioContext(); } catch (_) { return null; }
  const haupt = ac.createGain(); haupt.gain.value = 0.15; haupt.connect(ac.destination);
  let naechste = ac.currentTime + 0.2;
  const spiele = () => {
    if (name === "vogel") { for (let i = 0; i < 4; i++) (i % 2 ? amsel : lerche)(ac, haupt, naechste + i * 1.4); naechste += 6; return; }
    for (const [f, lang] of NOTEN[name] || NOTEN.spieluhr) {
      if (name === "glocken") glocke(ac, haupt, naechste, f / 2, 0.25, 2);
      else {
        const o = ac.createOscillator(), g = ac.createGain();
        o.type = name === "fanfare" ? "sawtooth" : "triangle"; o.frequency.value = f;
        const filt = ac.createBiquadFilter(); filt.type = "lowpass"; filt.frequency.value = name === "fanfare" ? 2400 : 3000;
        g.gain.setValueAtTime(0.0001, naechste); g.gain.exponentialRampToValueAtTime(name === "fanfare" ? 0.18 : 0.3, naechste + 0.02);
        g.gain.exponentialRampToValueAtTime(0.0001, naechste + lang * 0.95);
        o.connect(filt).connect(g).connect(haupt); o.start(naechste); o.stop(naechste + lang);
      }
      naechste += lang;
    }
    naechste += 1.2;                                     /* kurze Pause, dann von vorn */
  };
  const takt = setInterval(() => { if (ac.currentTime + 2 > naechste) spiele(); }, 300);
  if (ac.state === "suspended") ac.resume().catch(() => {});
  return { lauter(v) { haupt.gain.setTargetAtTime(Math.max(0.01, Math.min(1, v)), ac.currentTime, 0.5); },
           stopp() { clearInterval(takt); try { ac.close(); } catch (_) { /* zu */ } } };
}
