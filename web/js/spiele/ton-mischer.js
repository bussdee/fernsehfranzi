/* FernsehFranzi 9 - Mischpult der Mehrspur-Aufnahme: reine Rechnung ohne Browser-Schnittstellen.
 * Dieselbe Klasse spielt am Fernseher ab (ton-worklet.js) und rechnet die fertige Mischung (ton-mischen.js) - was man hört, ist
 * genau das, was gespeichert wird. Alles mono, 32 kHz, 16 Bit: Das reicht für Bass und Stimme und halbiert den Speicher am Pi 3.
 *
 * Zeitachse in Proben. Probe i einer Spur klingt bei i + versatz. Eine Aufnahme kommt wegen der Laufzeit durch Fernseher und
 * Mikro zu spät an, ihr Versatz ist deshalb negativ. von/bis schneiden nur beim Abspielen, die Aufnahme bleibt, wie sie ist. */
export const RATE = 32000;
const BLENDE = 160;                                          /* 5 ms am Schnitt, sonst knackt es */

/* ------------------------------------------------ Effekte: Funktion Probe → Probe mit eigenem Gedächtnis */
const tiefpass = (hz, rate) => { const k = 1 - Math.exp(-2 * Math.PI * hz / rate); let y = 0; return (x) => (y += (x - y) * k); };
const hochpass = (hz, rate) => { const t = tiefpass(hz, rate); return (x) => x - t(x); };
const weich = (x) => (x > 1 ? 0.75 : x < -1 ? -0.75 : x - 0.25 * x * x * x);
function kamm(laenge, zurueck, daempf) {
  const b = new Float32Array(laenge);
  let i = 0, t = 0;
  return (x) => { const y = b[i]; t += (y - t) * daempf; b[i] = x + t * zurueck; if (++i === laenge) i = 0; return y; };
}
function allpass(laenge, g) {
  const b = new Float32Array(laenge);
  let i = 0;
  return (x) => { const y = b[i], w = x + y * g; b[i] = w; if (++i === laenge) i = 0; return y - w * g; };
}
export const EFFEKTE = {
  ohne: () => null,
  warm: (rate) => { const t = tiefpass(2400, rate); return (x) => weich(t(x) * 1.5); },
  radio: (rate) => { const h = hochpass(500, rate), t = tiefpass(2600, rate); return (x) => weich(h(t(x)) * 3) * 0.8; },
  echo: (rate) => { const e = kamm(Math.round(rate * 0.34), 0.38, 0.6); return (x) => x + e(x) * 0.45; },
  hall: (rate) => {
    const k = [0.0297, 0.0371, 0.0437].map((s) => kamm(Math.round(rate * s), 0.78, 0.55)), a = allpass(Math.round(rate * 0.0051), 0.6);
    return (x) => x * 0.85 + a(k[0](x) + k[1](x) + k[2](x)) * 0.22;
  },
};
/** Nachklang in Sekunden, damit Hall und Echo am Ende nicht abreißen */
export const NACHKLANG = { ohne: 0, warm: 0, radio: 0, echo: 1.4, hall: 1.2 };

export class Mischer {
  constructor(rate = RATE) { this.rate = rate; this.spuren = []; }

  /** s: {id, proben: Int16Array, laut, stumm, versatz_ms, von, bis (Sekunden), effekt} */
  setze(liste) { this.spuren = liste.map((s) => this.bereit({ ...s })); }
  hinzu(s) { this.weg(s.id); this.spuren.push(this.bereit({ ...s })); }
  weg(id) { this.spuren = this.spuren.filter((x) => x.id !== id); }
  aendere(id, werte) { const s = this.spuren.find((x) => x.id === id); if (s) this.bereit(Object.assign(s, werte), werte.effekt === undefined); }
  bereit(s, effektBleibt = false) {
    s.start = Math.round((s.versatz_ms || 0) * this.rate / 1000);
    s.ab = Math.max(0, Math.round((s.von || 0) * this.rate));
    s.ende = Math.min(s.proben.length, s.bis ? Math.round(s.bis * this.rate) : s.proben.length);
    if (!effektBleibt) s.fx = (EFFEKTE[s.effekt] || EFFEKTE.ohne)(this.rate);
    s.g = s.g ?? (s.stumm ? 0 : s.laut);
    return s;
  }
  /** Vor jedem Start: Hall und Echo vom letzten Mal vergessen, Lautstärke ohne Übergang */
  frisch() { for (const s of this.spuren) { s.fx = (EFFEKTE[s.effekt] || EFFEKTE.ohne)(this.rate); s.g = s.stumm ? 0 : s.laut; } }
  /** Länge der Mischung in Proben, mit Nachklang */
  laenge() {
    return Math.max(0, ...this.spuren.filter((s) => !s.stumm).map((s) => s.ende + s.start + Math.round((NACHKLANG[s.effekt] || 0) * this.rate)));
  }
  /** Proben ab Zeit t in aus schreiben (überschreibt aus) */
  fuelle(aus, t) {
    aus.fill(0);
    const n = aus.length;
    for (const s of this.spuren) {
      const ziel = s.stumm ? 0 : s.laut, fx = s.fx, p = s.proben;
      if (!ziel && s.g < 0.001) continue;                    /* stumme Spuren kosten nichts */
      const erste = s.ab, letzte = s.ende, start = t - s.start;
      if (!fx && (start >= letzte || start + n <= erste)) continue;
      let g = s.g;
      const schritt = (ziel - g) / n;                        /* Lautstärke gleitet über einen Block, sonst knistert es */
      for (let i = 0; i < n; i++) {
        const j = start + i;
        let x = 0;
        if (j >= erste && j < letzte) {
          x = p[j] / 32768;
          const rand = Math.min(j - erste + 1, letzte - j);
          if (rand < BLENDE) x *= rand / BLENDE;
        }
        if (fx) x = fx(x);
        g += schritt;
        aus[i] += x * g;
      }
      s.g = ziel;
    }
    for (let i = 0; i < n; i++) {                            /* weiche Grenze statt Übersteuern */
      const x = aus[i], b = x < 0 ? -x : x;
      if (b > 0.8) aus[i] = (x < 0 ? -1 : 1) * (0.8 + 0.2 * (1 - 1 / (1 + (b - 0.8) * 5)));
    }
  }
}

/** Die ganze Mischung als Int16Array, ausgesteuert (leise Mischungen höchstens 4-fach lauter) */
export function mische(spuren, rate = RATE, hoechstens = Infinity, beiStand = () => {}) {
  const m = new Mischer(rate);
  m.setze(spuren.filter((s) => !s.stumm));
  m.frisch();
  const n = Math.min(m.laenge(), hoechstens), aus = new Int16Array(n), block = new Float32Array(4096);
  let spitze = 0;
  for (let t = 0; t < n; t += block.length) {
    m.fuelle(block, t);
    const ende = Math.min(block.length, n - t);
    for (let i = 0; i < ende; i++) { const b = Math.abs(block[i]); if (b > spitze) spitze = b; aus[t + i] = block[i] * 32767; }
    if (t % 409600 === 0) beiStand(t / n);
  }
  const mal = spitze > 0.001 ? Math.min(4, 0.92 / spitze) : 1;
  if (mal > 1.02) for (let i = 0; i < n; i++) aus[i] = aus[i] * mal;
  return aus;
}

/* ------------------------------------------------ WAV */
export function alsWav(proben, rate = RATE) {
  const b = new ArrayBuffer(44 + proben.length * 2), v = new DataView(b), s = (o, t) => [...t].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  s(0, "RIFF"); v.setUint32(4, 36 + proben.length * 2, true); s(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); s(36, "data"); v.setUint32(40, proben.length * 2, true);
  new Int16Array(b, 44).set(proben);
  return b;
}
/** Proben unserer eigenen WAV-Dateien (Kopf immer 44 Bytes, der Server lässt nichts anderes zu) */
export const ausWav = (puffer) => new Int16Array(puffer, 44, (puffer.byteLength - 44) >> 1);

/** Hüllkurve zum Zeichnen: n Spitzen 0..1 */
export function huelle(proben, n = 240) {
  const aus = new Float32Array(n), schritt = proben.length / n, weit = Math.max(1, Math.floor(schritt / 40));
  for (let i = 0; i < n; i++) {
    let m = 0;
    for (let j = Math.floor(i * schritt), e = Math.floor((i + 1) * schritt); j < e; j += weit) { const b = proben[j] < 0 ? -proben[j] : proben[j]; if (b > m) m = b; }
    aus[i] = m / 32768;
  }
  return aus;
}

/* ------------------------------------------------ Klick und Einmessung */
/** Klick zum Einzählen: Probe j seit dem Schlag */
export const klickProbe = (j, rate, betont) => (j < rate * 0.04 ? Math.sin(2 * Math.PI * (betont ? 1760 : 1175) * j / rate) * Math.exp(-j / (rate * 0.009)) * 0.5 : 0);
const PFIFF_S = 0.012;
/** Messton: kurzer Anstieg 1 → 6 kHz. Er ist im Rauschen eindeutiger zu finden als ein Knacken. */
export function pfiff(rate) {
  const n = Math.round(rate * PFIFF_S);
  return Float32Array.from({ length: n }, (_, i) => { const t = i / rate; return Math.sin(2 * Math.PI * (1000 * t + 5000 / (2 * PFIFF_S) * t * t)) * Math.sin(Math.PI * i / n) * 0.7; });
}
export const MESS = { zahl: 6, abstand: 1.0, vorlauf: 0.4 };       /* Sekunden */
/** Laufzeit Lautsprecher → Mikro in ms. aufnahme: Int16Array vom selben Zeitzähler wie die Pfiffe.
    Rückgabe {ms, treffer, streuung} - ms = null, wenn die Pfiffe nicht sicher zu hören sind. */
export function laufzeit(aufnahme, rate = RATE) {
  const muster = pfiff(rate), m = muster.length, funde = [];
  for (let k = 0; k < MESS.zahl; k++) {
    const von = Math.round((MESS.vorlauf + k * MESS.abstand) * rate), weit = Math.min(Math.round(0.9 * rate), aufnahme.length - von - m);
    let best = 0, wo = -1, summe = 0;
    for (let l = 0; l < weit; l++) {
      let c = 0;
      for (let i = 0; i < m; i++) c += aufnahme[von + l + i] * muster[i];
      const b = Math.abs(c);
      summe += b;
      if (b > best) { best = b; wo = l; }
    }
    if (wo >= 0 && best > 8 * summe / weit && best > 2000) funde.push(wo * 1000 / rate);
  }
  funde.sort((a, b) => a - b);
  const mitte = funde[funde.length >> 1], nah = funde.filter((x) => Math.abs(x - mitte) < 6);
  if (nah.length < 4) return { ms: null, treffer: nah.length, streuung: null };
  return { ms: nah.reduce((a, b) => a + b, 0) / nah.length, treffer: nah.length, streuung: nah[nah.length - 1] - nah[0] };
}

/** Wie viele Spuren schafft dieses Gerät? Rechnet kurz die teuerste Spur (Hall) und lässt mindestens zwei Drittel des Kerns frei. */
export function schafft(hoechstens, rate = RATE, uhr = () => performance.now()) {
  const m = new Mischer(rate), aus = new Float32Array(128);
  m.setze([{ id: "x", proben: new Int16Array(rate).map((_, i) => (i * 7919) % 20000 - 10000), laut: 1, effekt: "hall" }]);
  for (let t = 0; t < rate / 4; t += 128) m.fuelle(aus, t);           /* warmlaufen, bis der Browser übersetzt hat */
  const a = uhr();
  let n = 0;
  for (let t = 0; t < rate / 2; t += 128, n += 128) m.fuelle(aus, t);
  const last = (uhr() - a) / 1000 / (n / rate);
  return { last, spuren: Math.max(1, Math.min(hoechstens, Math.floor(0.33 / Math.max(last, 1e-6)) - 1)) };
}
