/* FernsehFranzi 10.0 - Ablauf des Bildschirmschoners „Franzis Bautrupp“: wer welches Stück der Uhr wann holt, trägt und
 * einsetzt. Nur Rechnen, kein Zeichnen (bautrupp.js zeichnet).
 *
 * Nach SegmentCrew (https://github.com/pcupit/SegmentCrew), Copyright (c) 2026 SegmentCrew contributors, MIT-Lizenz.
 * Geändert: nach JavaScript übertragen, Kommazahlen statt ganzer Pixel, die Stücke werden über dem Kopf getragen,
 * Freudenhüpfer und ein Spaziergänger sind neu.
 *
 * Zeiten in Millisekunden ab Sekunde 50 der alten Minute; die neue Minute beginnt bei WECHSEL. Maße in Einheiten der
 * Vorlage (Ziffern von x 22 bis 298, Boden bei y 224).
 */
export const WECHSEL = 10000, BODEN = 224, VORLAUF = 3000, TRAGHOEHE = 31;
const UEBERGABE = 7000, ABGANG = 12000, ABSTAND = 600, MS_JE_EINHEIT = 8;
const MASKEN = [0x3f, 6, 0x5b, 0x4f, 0x66, 0x6d, 0x7d, 7, 0x7f, 0x6f];          /* Teile A … G je Ziffer */
export const ZIFFER_X = [22, 82, 186, 246];
const MITTE_X = [26, 46, 46, 26, 6, 6, 26], MITTE_Y = [71, 94, 136, 159, 136, 94, 115];
const LINKS = -35, RECHTS = 355;

const rampe = (t, a, b) => { if (t <= a) return 0; if (t >= b) return 1; const f = (t - a) / (b - a); return f * f * (3 - 2 * f); };
const misch = (a, b, f) => a + (b - a) * f;
const abstand = Math.abs;

export const gesicht = (stunde, minute) => [stunde / 10 | 0, stunde % 10, minute / 10 | 0, minute % 10].map((z) => MASKEN[z]);
export const aufrecht = (teil) => teil !== 0 && teil !== 6 && teil !== 3;
export const mitte = (platz) => ({ x: ZIFFER_X[platz / 7 | 0] + MITTE_X[platz % 7], y: MITTE_Y[platz % 7] });

/** Plan für einen Minutenwechsel: {jobs, erster, ende, vorher, nachher} */
export function planen(vorher, nachher, saat = 1) {
  let s = saat >>> 0;
  const zufall = () => (s = (Math.imul(1664525, s) + 1013904223) >>> 0);
  const jobs = [];
  for (let z = 0; z < 4; z++) for (let i = 0; i < 7; i++) {
    if (!((vorher[z] ^ nachher[z]) & (1 << i))) continue;
    const c = mitte(7 * z + i);
    jobs.push({ platz: 7 * z + i, cx: c.x, cy: c.y, partner: -1, tuer: zufall() >>> 31 ? RECHTS : LINKS, los: 0, spur: jobs.length % 3, bau: Boolean(nachher[z] & (1 << i)), fuss: 0, da: 0, reichY: 0, weg: 0, raus: 0 });
  }
  /* Paare: Was hier abgebaut wird, wird dort gebraucht - immer die zwei nächsten zusammen */
  for (;;) {
    let best = Infinity, a = -1, b = -1;
    jobs.forEach((x, i) => { if (!x.bau && x.partner < 0) jobs.forEach((y, j) => { if (!y.bau || y.partner >= 0) return; const k = (x.cx - y.cx) ** 2 + (x.cy - y.cy) ** 2; if (k < best) { best = k; a = i; b = j; } }); });
    if (a < 0) break;
    jobs[a].partner = b; jobs[b].partner = a; jobs[b].spur = jobs[a].spur;
  }
  leitern(jobs);
  const erster = jobs.length > 5 ? -VORLAUF : 0;
  eingaenge(jobs, erster, zufall);
  return { jobs, erster, ende: abgaenge(jobs), vorher, nachher };
}

/* Nahe Paare stellen ihre Leitern nebeneinander und reichen das Stück oben weiter; alle anderen bekommen Abstand */
function leitern(jobs) {
  for (const a of jobs) {
    if (a.bau || a.partner < 0) continue;
    const b = jobs[a.partner];
    if (abstand(a.cx - b.cx) > 48 || abstand(a.cy - b.cy) > 48) continue;
    const m = (a.cx + b.cx) / 2, r = a.cx <= b.cx ? 1 : -1, ax = m - 12 * r, bx = m + 12 * r;
    if (m < 22 || m > 297 || jobs.some((k) => k.reichY && (abstand(k.fuss - ax) < 18 || abstand(k.fuss - bx) < 18))) continue;
    a.fuss = ax; b.fuss = bx; a.reichY = b.reichY = (a.cy + b.cy) / 2;
  }
  jobs.forEach((j, i) => {
    if (j.reichY) return;
    let best = -1;
    for (let v = -16; v <= 16; v += 2) {
      const x = j.cx + v;
      if (x < 10 || x > 309) continue;
      let luecke = 22;
      jobs.forEach((k, n) => { if (n < i || k.reichY) luecke = Math.min(luecke, abstand(k.fuss - x)); });
      const gut = luecke * 20 - abstand(abstand(v) - 12);
      if (gut > best) { best = gut; j.fuss = x; }
    }
  });
}

const spaetestens = (j) => (j.reichY ? (j.bau ? 4300 : 3300) : j.partner >= 0 ? (j.bau ? 3800 : 1800) : j.bau ? 7500 : 6900);
const holt = (j) => (j.partner < 0 ? WECHSEL : j.reichY ? 5400 : 4000);
const laufX = (j, t) => (t <= j.los ? j.tuer : t >= j.da ? j.fuss : j.tuer + (j.fuss - j.tuer) * (t - j.los) / (j.da - j.los));

/* Wer kommt wann durch welche Tür? Die Eiligsten zuerst; Gedränge und Kreuzen kosten Punkte */
function eingaenge(jobs, erster, zufall) {
  const reihe = [...jobs].sort((a, b) => spaetestens(a) - spaetestens(b));
  reihe.forEach((j, n) => {
    let best = Infinity, wahl = null;
    for (const tuer of [LINKS, RECHTS]) {
      const bis = spaetestens(j), lauf = Math.min(bis - erster, 400 + 8 * abstand(tuer - j.fuss));
      for (let t = erster; t + lauf <= bis; t += 200) {
        const probe = { ...j, tuer, los: t, da: t + lauf };
        let kosten = (zufall() >>> 24) + (tuer === j.tuer ? 0 : 90) + abstand(t - Math.min(erster + n * 650, bis - lauf)) / 4;
        for (let k = 0; k < n; k++) {
          const o = reihe[k], luecke = abstand(o.los - t);
          if (o.tuer === tuer && luecke < 600) kosten += 10000; else if (luecke < 400) kosten += 500;
          for (let ms = Math.max(t, o.los); ms < Math.min(probe.da + 400, o.da + 501); ms += 200) {
            const d = abstand(laufX(probe, ms) - laufX(o, ms));
            if (d < 24) kosten += (24 - d) * 30;
          }
        }
        if (kosten < best) { best = kosten; wahl = probe; }
      }
    }
    Object.assign(j, { tuer: wahl.tuer, los: wahl.los, da: wahl.da });
  });
}

/* Nach Hause: je Seite der Nächste zuerst */
function abgaenge(jobs) {
  let ende = ABGANG;
  for (const j of jobs) j.raus = j.fuss < 160 ? LINKS : RECHTS;
  const beide = jobs.some((j) => j.raus !== jobs[0].raus);
  jobs.forEach((j, i) => {
    const vor = jobs.filter((o, k) => o.raus === j.raus && (o.fuss === j.fuss ? k < i : abstand(o.fuss - j.raus) < abstand(j.fuss - j.raus))).length;
    j.weg = ABGANG + (beide && j.raus > 0 ? ABSTAND / 2 : 0) + vor * ABSTAND;
    j.frei = j.weg + abstand(j.raus - j.fuss) * MS_JE_EINHEIT;
    ende = Math.max(ende, j.frei);
  });
  return ende;
}

/** Welche Stücke der Uhr gerade fest sitzen */
export function fest(plan, t) {
  const f = [...plan.vorher];
  for (const j of plan.jobs) {
    const z = j.platz / 7 | 0, teil = 1 << (j.platz % 7);
    if (j.bau ? t >= WECHSEL : t >= holt(j)) f[z] = j.bau ? f[z] | teil : f[z] & ~teil;
  }
  return f;
}

/** Haltung von Franzi Nummer nr: {x, fuss, leiter, boden, richtung, schritt, traegt, last, winkel, arm, frei} */
export function haltung(plan, nr, t) {
  const j = plan.jobs[nr], boden = BODEN - j.spur * 6, paar = j.partner >= 0, oben = j.reichY !== 0, seite = j.tuer < 0 ? 1 : -1;
  const steigt = paar && !oben && j.bau ? 8000 : j.da + 400, istOben = steigt + 1500, runter = !j.bau && paar ? (oben ? 7700 : 4600) : 10500;
  const hoehe = rampe(t, steigt, istOben) - rampe(t, runter, runter + 1400);
  let x = laufX(j, t), ziel = j.cy, richtung = t < steigt ? seite : j.cx > j.fuss ? 1 : -1, griff = 0, hand = 0, arm = 0;
  if (oben) ziel = misch(j.cy, j.reichY, j.bau ? 1 - rampe(t, 7450, 9000) : rampe(t, 5900, 6600));
  if (paar) {
    const dort = plan.jobs[j.partner].fuss, hin = dort > j.fuss ? 1 : dort < j.fuss ? -1 : j.bau ? -1 : 1;
    if (oben) {
      hand = rampe(t, 6150, 6800) - rampe(t, 7200, 7900);
      if (hand > 0) richtung = hin;
      arm = 6 * hin * hand; griff = 12 * hin * hand;
    } else {
      const reise = (j.bau ? rampe(t, 3900, 7000) : rampe(t, 6000, 7000)) - rampe(t, 7000, 8000);
      if (reise > 0) { x = misch(j.fuss, (j.fuss + dort) / 2 - 12 * hin, reise); richtung = t < 7000 ? hin : -hin; }
      griff = 12 * hin * reise; arm = 5 * hin * reise;
    }
  }
  if (t >= j.weg) { richtung = j.raus < 0 ? -1 : 1; x = t >= j.frei ? j.raus : j.fuss + richtung * (t - j.weg) / MS_JE_EINHEIT; }
  const fuss = misch(boden, ziel + TRAGHOEHE, Math.max(0, hoehe));
  const traegt = j.bau ? (!paar || t >= UEBERGABE) && t < WECHSEL : t >= holt(j) && (!paar || t < UEBERGABE);
  const sitz = j.bau ? rampe(t, 9300, WECHSEL) : 1 - rampe(t, holt(j), holt(j) + 600);
  const geht = (t > j.los && t < j.da) || (hoehe > 0 && hoehe < 1) || (paar && !oben && t > (j.bau ? 3900 : 6000) && t < 8000) ||
    (oben && (j.bau ? t > 7450 && t < 9000 : t > 5900 && t < 6600)) || (t > j.weg && t < j.frei);
  const phase = geht ? Math.sin((t - j.los) / 165 * Math.PI) : 0;
  return {
    x, boden, richtung, traegt, arm, schritt: phase, weg: t <= j.los || t >= j.frei,
    fuss: fuss - freude(j, t, hoehe), klettert: hoehe > 0.02, leiterX: j.fuss,
    leiter: misch(boden, Math.min(oben ? j.reichY : j.cy, j.cy) + 12, rampe(t, steigt - 400, steigt) - rampe(t, runter + 1400, runter + 1900)),
    last: { x: misch(x + griff, j.cx, sitz), y: misch(fuss - TRAGHOEHE, j.cy, sitz) },
    winkel: misch((-.16 + .05 * phase) * (1 - hand) * richtung, aufrecht(j.platz % 7) ? -Math.PI / 2 : 0, sitz),
  };
}
/* Die Uhr stimmt: Wer schon unten steht, hüpft zweimal vor Freude */
function freude(j, t, hoehe) {
  if (t < WECHSEL + 100 || t > WECHSEL + 1300 || hoehe > 0.02) return 0;
  return 7 * abstand(Math.sin((t - WECHSEL - 100) / 600 * Math.PI));
}
