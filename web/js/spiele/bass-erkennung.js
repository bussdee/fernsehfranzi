/* FernsehFranzi 8.0.172 - Bass-Erkennung: reine Rechnung ohne Browser-Teile (auch in Node testbar).
 *
 *   bassHz(puffer, rate)     Grundton 30–420 Hz (YIN wie stimme.js, aber für den Bass) → {hz, klarheit} oder null.
 *                            Erst auf ~5,5–6 kHz verkleinern (davor Tiefpass 1 kHz): so rechnet der Pi 3 nur etwa 60 000 Schritte je Messung.
 *   naechsterTon(hz)         {name, oktave, cent} (H statt B, wie in der Schule)
 *   tonPasst(hz, name)       gleicher Tonname, Oktave egal (über das Mikro klingt der tiefe Bass oft eine Oktave höher)
 *   leereSaite(name)         die leere Saite zu einem Tonnamen (E, A, D, G) oder null
 *   tonFolger(optionen)      macht aus Messungen (~12 je Sekunde) Ereignisse:
 *        {art: "anschlag", staerke, t}          die Saite wurde angeschlagen (Pegel springt deutlich hoch)
 *        {art: "ton", hz, name, oktave, cent, sicher, t}   ein Ton klingt stabil (mehrere gleiche Messungen)
 *        {art: "unsicher", t}                   laut genug, aber kein klarer Ton (Rauschen, Musik, Klopfen)
 *   Ein gemeldeter Ton kommt erst nach einem neuen Anschlag oder einer Pause wieder - so zählt „dreimal E“ dreimal.
 * 8.0.187: Stimmen nach Zielsaite (nicht nach dem nächsten Ton - eine Saite einen Halbton daneben hieße sonst „D#, stimmt“):
 *   abstandZurSaite(hz, name)   Cent zur leeren Saite, Oktave ausgeglichen (−600 … +600)
 *   stimmGlaetter()             glättet die Messungen (Median der letzten 7 klaren) → {cent, stimmt, ruhig} oder null
 */
export const TOENE = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "H"];
export const SAITEN = [{ name: "E", hz: 41.2 }, { name: "A", hz: 55.0 }, { name: "D", hz: 73.42 }, { name: "G", hz: 98.0 }];   /* tief → hoch */

export function naechsterTon(hz) {
  const halbton = 12 * Math.log2(hz / 440) + 57;            /* 57 = A4 ab C0 */
  const rund = Math.round(halbton);
  return { name: TOENE[((rund % 12) + 12) % 12], oktave: Math.floor(rund / 12), cent: Math.round((halbton - rund) * 100) };
}

export function tonPasst(hz, zielName) {
  return Boolean(hz) && naechsterTon(hz).name === zielName;
}

export function leereSaite(name) {
  return SAITEN.find((s) => s.name === name) || null;
}

export function bassHz(puffer, rate) {
  const faktor = Math.max(1, Math.floor(rate / 5512));
  let n = Math.floor(puffer.length / faktor);
  const x = faktor > 1 ? new Float32Array(n) : puffer;
  if (faktor > 1) for (let i = 0; i < n; i++) { let s = 0; for (let k = 0; k < faktor; k++) s += puffer[i * faktor + k]; x[i] = s / faktor; }
  const r = rate / faktor;
  n = Math.min(n, 700);
  let energie = 0;
  for (let i = 0; i < n; i++) energie += x[i] * x[i];
  if (Math.sqrt(energie / n) < 0.002) return null;
  const tauMin = Math.max(2, Math.floor(r / 420)), tauMax = Math.min(Math.ceil(r / 30), Math.floor(n / 2));
  const fenster = n - tauMax;
  const d = new Float32Array(tauMax + 2);
  let laufend = 0;
  d[0] = 1;
  for (let tau = 1; tau <= tauMax + 1; tau++) {
    let summe = 0;
    for (let i = 0; i < fenster; i++) { const diff = x[i] - x[i + tau]; summe += diff * diff; }
    laufend += summe;
    d[tau] = laufend > 0 ? summe * tau / laufend : 1;
  }
  let tau = -1;
  for (let t = tauMin; t <= tauMax; t++) {
    if (d[t] < 0.15) { while (t + 1 <= tauMax && d[t + 1] < d[t]) t++; tau = t; break; }
  }
  if (tau < 0) {
    let best = tauMin;
    for (let t = tauMin + 1; t <= tauMax; t++) if (d[t] < d[best]) best = t;
    if (d[best] > 0.4) return null;
    tau = best;
  }
  const a = d[tau - 1], b = d[tau], c = d[tau + 1] ?? b, nenner = a - 2 * b + c;
  const genau = tau + (nenner ? 0.5 * (a - c) / nenner : 0);
  const hz = r / genau;
  return hz >= 29 && hz <= 440 ? { hz, klarheit: Math.max(0, Math.min(1, 1 - b)) } : null;
}

/** Messungen → Ereignisse. messung = {t (ms), laut 0..1 über dem Zimmer, db, hz, klarheit}.
 *  mindest: so viele gleiche Messungen hintereinander gelten als Ton (3 ≈ 0,25 s). */
export function tonFolger({ mindest = 3, ab = 0.08, klar = 0.5, sprungDb = 6 } = {}) {
  let letzter = null, gleich = 0, gemeldet = null, tiefDb = 0, unklarSeit = 0, unsicherGemeldet = false, vorherLaut = false;
  return {
    neu({ t, laut, db, hz, klarheit }) {
      const aus = [];
      const hoerbar = laut >= ab;
      /* Anschlag: hörbar und deutlich lauter als das letzte Tal (klingt eine Saite aus, sinkt das Tal mit) */
      if (hoerbar && (!vorherLaut || db - tiefDb >= sprungDb)) {
        aus.push({ art: "anschlag", staerke: laut, t });
        gemeldet = null; gleich = 0; tiefDb = db;
      }
      tiefDb = Math.min(tiefDb, db);
      if (!hoerbar) { tiefDb = db; gemeldet = null; letzter = null; gleich = 0; unklarSeit = 0; unsicherGemeldet = false; }
      vorherLaut = hoerbar;
      if (!hoerbar) return aus;
      const ton = hz && klarheit >= klar ? naechsterTon(hz) : null;
      if (!ton) {
        unklarSeit = unklarSeit || t;
        if (!unsicherGemeldet && !gemeldet && t - unklarSeit > 700) { unsicherGemeldet = true; aus.push({ art: "unsicher", t }); }
        letzter = null; gleich = 0;
        return aus;
      }
      unklarSeit = 0;
      if (ton.name === letzter) gleich++; else { letzter = ton.name; gleich = 1; }
      if (gleich >= mindest && gemeldet !== ton.name) {
        gemeldet = ton.name;
        aus.push({ art: "ton", hz, name: ton.name, oktave: ton.oktave, cent: ton.cent, sicher: klarheit, t });
      }
      return aus;
    },
  };
}

/** 8.0.187: Abstand in Cent zur leeren Saite `name`; die Oktave zählt nicht (Mikro hört oft eine Oktave höher). */
export function abstandZurSaite(hz, name) {
  const s = leereSaite(name);
  if (!s || !hz) return null;
  const c = 1200 * Math.log2(hz / s.hz);
  return Math.round(((c % 1200) + 1800) % 1200 - 600);
}

export const STIMMT_CENT = 4;                    /* 8.0.188: 4 statt 6 Cent - am TV war 6 zu großzügig */

/** 8.0.187: Messungen (pegel-Ereignisse) → geglätteter Abstand. ruhig = so viele stimmende Messungen hintereinander. */
export function stimmGlaetter({ klar = 0.7, anzahl = 7 } = {}) {   /* 8.0.188: strenger, ruhiger */
  let letzte = [], ruhig = 0, leer = 0;
  return {
    neu(hz, klarheit, name) {
      const c = klarheit >= klar ? abstandZurSaite(hz, name) : null;
      /* 8.0.188: kurze Aussetzer (Saite klingt aus, Klopfen) zählen nicht - erst ~1,2 s ohne klaren Ton fängt es neu an */
      if (c === null) { if (++leer >= 15) { letzte = []; ruhig = 0; } return null; }
      leer = 0;
      letzte = [...letzte, c].slice(-anzahl);
      const sortiert = letzte.slice().sort((a, b) => a - b), cent = sortiert[Math.floor(sortiert.length / 2)];
      const stimmt = letzte.length >= 5 && Math.abs(cent) <= STIMMT_CENT;
      ruhig = stimmt ? ruhig + 1 : 0;
      return { cent, stimmt, ruhig };
    },
    zuruecksetzen() { letzte = []; ruhig = 0; leer = 0; },
  };
}
