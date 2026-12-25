/* FernsehFranzi 8.0.158 - Bildstreifen (Animationen) für „Franzi hüpft“ erkennen, zusammensetzen und als Vorschau zeigen.
 *
 * Viele Grafik-Pakete liefern animierte Teile (Stacheln, Münzen, Schlüssel …) als waagrechten Streifen: alle Bilder der
 * Animation nebeneinander, gleich breit. Daneben gibt es breite Einzelbilder (ein liegender Schlüssel, 128 × 64), die man
 * nicht zerschneiden darf. Die Erkennung schaut deshalb auf den Inhalt: Ein Streifen hat Zellen, die einander ähneln, und
 * die Grenzen zwischen den Zellen gehen kaum durch das Motiv. Die Eltern können die erkannte Zahl jederzeit ändern.
 *
 * Gebraucht von der Eltern-Seite (Hochladen, Vorschau) und vom Kinder-Archiv „Bilder zum Nachmalen“ (erstes Bild zeigen).
 */

export const STREIFEN_MAX = 48;

/** Mögliche Bildzahlen eines Streifens w × h: Breite teilbar, ein Bild zwischen 0,4 und 2,5 mal so breit wie hoch. */
export function moeglicheAnzahlen(w, h) {
  const aus = [1];
  for (let n = 2; n <= STREIFEN_MAX; n++) {
    if (w % n) continue;
    const fw = w / n;
    if (fw >= 8 && fw / h >= 0.4 && fw / h <= 2.5) aus.push(n);
  }
  return aus;
}

/** Erkennen aus der Deckkraft: alpha ist ein Feld mit w*h Werten (0…255). Rückgabe: Zahl der Bilder (1 = Einzelbild). */
export function streifenErkennen(alpha, w, h) {
  const voll = (x, y) => alpha[y * w + x] > 40;
  let beste = 1;
  for (const n of moeglicheAnzahlen(w, h)) {
    if (n === 1) continue;
    const fw = w / n;
    /* Zellen als Mengen deckender Pixel */
    const zellen = [];
    for (let k = 0; k < n; k++) {
      const z = new Uint8Array(fw * h);
      let anzahl = 0;
      for (let y = 0; y < h; y++) for (let x = 0; x < fw; x++) if (voll(k * fw + x, y)) { z[y * fw + x] = 1; anzahl++; }
      zellen.push({ z, anzahl });
    }
    const leer = zellen.filter((c) => !c.anzahl).length;
    if (leer > n / 3 || n - leer < 2) continue;
    /* Ähnlichkeit benachbarter Zellen (Jaccard-Abstand), leere Zellen übersprungen */
    const gefuellt = zellen.filter((c) => c.anzahl);
    let abstand = 0;
    for (let i = 1; i < gefuellt.length; i++) {
      const a = gefuellt[i - 1].z, b = gefuellt[i].z;
      let und = 0, oder = 0;
      for (let p = 0; p < a.length; p++) { if (a[p] && b[p]) und++; if (a[p] || b[p]) oder++; }
      abstand += oder ? 1 - und / oder : 0;
    }
    abstand /= gefuellt.length - 1;
    /* Grenzen: wie viel vom Motiv liegt auf den Spalten links und rechts jeder Zellgrenze? */
    let kante = 0;
    for (let k = 1; k < n; k++) for (let y = 0; y < h; y++) { if (voll(k * fw - 1, y)) kante++; if (voll(k * fw, y)) kante++; }
    kante /= (n - 1) * 2 * h;
    const motivHoehe = Math.max(...zellen.map((c) => { let o = h, u = -1; for (let y = 0; y < h; y++) for (let x = 0; x < fw; x++) if (c.z[y * fw + x]) { o = Math.min(o, y); u = Math.max(u, y); } return u - o + 1; }));
    if (abstand < 0.5 && kante < 0.25 * Math.max(1, motivHoehe / h)) beste = n;    /* die größte passende Zahl gewinnt */
  }
  return beste;
}

/** Erkennen an einem geladenen Bild (Image oder Canvas). */
export function streifenVonBild(bild) {
  const w = bild.naturalWidth || bild.width, h = bild.naturalHeight || bild.height;
  if (!w || !h || w < h * 1.4 || w * h > 4096 * 512) return 1;
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  const g = c.getContext("2d", { willReadFrequently: true });
  g.drawImage(bild, 0, 0);
  const daten = g.getImageData(0, 0, w, h).data, alpha = new Uint8Array(w * h);
  for (let i = 0; i < alpha.length; i++) alpha[i] = daten[i * 4 + 3];
  return streifenErkennen(alpha, w, h);
}

export const bildLaden = (url) => new Promise((ok, nein) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => nein(new Error("Das Bild ließ sich nicht lesen.")); i.src = url; });
const alsUrl = (datei) => new Promise((ok, nein) => { const l = new FileReader(); l.onload = () => ok(l.result); l.onerror = nein; l.readAsDataURL(datei); });

/** Eine oder mehrere Dateien vorbereiten: mehrere Einzelbilder (Münze 01 … 06) werden zu einem Streifen nebeneinander
 *  (gleiche Höhe wie das erste Bild). Rückgabe {daten: Data-URL, bilder: erkannte Zahl, breite, hoehe}. */
export async function dateienVorbereiten(dateien) {
  const liste = [...dateien].sort((a, b) => a.name.localeCompare(b.name, "de", { numeric: true }));
  if (liste.length === 1) {
    const daten = await alsUrl(liste[0]);
    let bilder = 1, bild = null;
    try { bild = await bildLaden(daten); bilder = streifenVonBild(bild); } catch { /* der Server meldet, was nicht passt */ }
    return { daten, bilder, breite: bild?.naturalWidth || 0, hoehe: bild?.naturalHeight || 0 };
  }
  if (liste.length > STREIFEN_MAX) throw new Error(`Höchstens ${STREIFEN_MAX} Bilder auf einmal.`);
  const bilder = await Promise.all(liste.map(async (f) => bildLaden(await alsUrl(f))));
  const h = bilder[0].naturalHeight, w = Math.max(...bilder.map((b) => Math.round(b.naturalWidth * h / b.naturalHeight)));
  const c = document.createElement("canvas"); c.width = w * bilder.length; c.height = h;
  const g = c.getContext("2d"); g.imageSmoothingEnabled = false;
  bilder.forEach((b, i) => { const bw = Math.round(b.naturalWidth * h / b.naturalHeight); g.drawImage(b, i * w + (w - bw) / 2, 0, bw, h); });
  return { daten: c.toDataURL("image/png"), bilder: bilder.length, breite: c.width, hoehe: h };
}

/* ---------------------------------------------------------------- Vorschau: Streifen läuft als kleine Animation */
const LAUFEND = new Set();
let uhr = 0;
function takt() {
  const nr = Math.floor(performance.now() / 125);
  for (const v of LAUFEND) { if (!v.c.isConnected) { LAUFEND.delete(v); continue; } v.zeichne(nr); }
  if (!LAUFEND.size) { clearInterval(uhr); uhr = 0; }
}

/** Canvas mit dem Bild: Streifen (bilder > 1) laufen Bild für Bild (8 Bilder je Sekunde), quadratisch eingepasst.
 *  klasse: CSS-Klasse; laufen=false zeigt nur das erste Bild (sparsam, z. B. am Fernseher mit vielen Bildern). */
export function streifenVorschau(url, bilder = 1, { klasse = "", laufen = true, groesse = 64 } = {}) {
  const c = document.createElement("canvas");
  c.width = c.height = groesse; if (klasse) c.className = klasse;
  const g = c.getContext("2d");
  const v = { c, bild: null, n: Math.max(1, bilder | 0), zuletzt: -1,
    zeichne(nr) {
      if (!this.bild) return;
      const i = this.n > 1 ? nr % this.n : 0;
      if (i === this.zuletzt) return;
      this.zuletzt = i;
      const fw = Math.floor(this.bild.naturalWidth / this.n), fh = this.bild.naturalHeight, s = Math.min(groesse / fw, groesse / fh);
      g.clearRect(0, 0, groesse, groesse);
      g.imageSmoothingEnabled = fw * s > fw * 2 ? false : true;
      g.drawImage(this.bild, i * fw, 0, fw, fh, (groesse - fw * s) / 2, (groesse - fh * s) / 2, fw * s, fh * s);
    } };
  v.setze = (neueUrl, n) => { v.n = Math.max(1, n | 0); v.zuletzt = -1; bildLaden(neueUrl).then((b) => { v.bild = b; v.zeichne(0); if (v.n > 1 && laufen) { LAUFEND.add(v); if (!uhr) uhr = setInterval(takt, 125); } }).catch(() => {}); };
  c.streifen = v;
  v.setze(url, bilder);
  return c;
}
