/* 8.0.121: Einsatz-Erkennung im Audio-Faden (AudioWorklet) - Klatschen, Klopfen, Rufe.
 * Läuft neben dem Spiel, nicht im Hauptfaden: Am Pi 3 kamen Abfragen per setTimeout oft erst nach 50–100 ms, Klatscher
 * gingen verloren und ihre Zeit war ungenau. Hier wird jede Probe angesehen; der Zeitstempel stimmt auf die Probe genau.
 * Nachrichten an das Spiel:
 *   {art: "einsatz", t: Sekunden (AudioContext-Zeit), spitze: 0..1}   – ein Klatscher/Schlag
 *   {art: "pegel", t, rms, spitze, grund}                             – etwa 20× je Sekunde
 * Einstellungen (port.postMessage): {totzeit_ms, faktor, mindest, hochpass_hz, tiefpass_hz, kurz_faktor}
 * 8.0.175: hochpass_hz (sonst 250) und tiefpass_hz (sonst aus) - der Bass braucht 30–400 Hz, ein Metronom-Klick (2 kHz) soll
 * dabei nicht als Anschlag zählen. kurz_faktor (sonst faktor × 1,8): eine noch klingende Saite darf neu angeschlagen werden. */
class FFEinsatz extends AudioWorkletProcessor {
  constructor() {
    super();
    this.hpVorher = 0; this.hpAus = 0;          // Hochpass (~250 Hz) gegen Brummen und Trittschall
    this.grund = 0.01;                          // langsamer Rausch-Pegel
    this.huelle = 0;                            // schnelle Hüllkurve
    this.kurz = 0.01;                           // Mittel der letzten ~100 ms: Dauerlärm (Singen, Staubsauger) löst nichts aus
    this.totBis = 0;
    this.totzeit = 0.08; this.faktor = 5; this.mindest = 0.12;
    this.hpHz = 250; this.tpHz = 0; this.tpAus = 0; this.tp2 = 0; this.kurzFaktor = 0;
    this.pegelSumme = 0; this.pegelSpitze = 0; this.pegelN = 0;
    this.port.onmessage = (e) => {
      const d = e.data || {};
      if (d.totzeit_ms) this.totzeit = d.totzeit_ms / 1000;
      if (d.faktor) this.faktor = d.faktor;
      if (d.mindest) this.mindest = d.mindest;
      if (d.hochpass_hz) this.hpHz = d.hochpass_hz;
      if (d.tiefpass_hz) this.tpHz = d.tiefpass_hz;
      if (d.kurz_faktor) this.kurzFaktor = d.kurz_faktor;
    };
  }

  process(eingaenge) {
    const kanal = eingaenge[0] && eingaenge[0][0];
    if (!kanal) return true;
    const a = Math.exp(-2 * Math.PI * this.hpHz / sampleRate);
    const tp = this.tpHz ? 1 - Math.exp(-2 * Math.PI * this.tpHz / sampleRate) : 0;
    const fallen = Math.exp(-1 / (0.03 * sampleRate));
    const kurzK = 1 / (0.1 * sampleRate);
    const kurzMal = this.kurzFaktor ? this.kurzFaktor / this.faktor : 1.8;   // 8.0.175: Bass - klingende Saite neu anschlagen
    for (let i = 0; i < kanal.length; i++) {
      const x = kanal[i];
      let y = a * (this.hpAus + x - this.hpVorher);    // Hochpass erster Ordnung
      this.hpVorher = x; this.hpAus = y;
      if (tp) { this.tpAus += (y - this.tpAus) * tp; y = this.tpAus; }   // 8.0.175: Tiefpass (zweimal = steiler)
      if (tp) { this.tp2 += (y - this.tp2) * tp; y = this.tp2; }
      const b = Math.abs(y);
      this.huelle = b > this.huelle ? b : this.huelle * fallen;
      this.pegelSumme += y * y; this.pegelN++;
      if (b > this.pegelSpitze) this.pegelSpitze = b;
      const t = currentTime + i / sampleRate;
      if (t >= this.totBis && b > this.mindest && b > this.grund * this.faktor && b > this.kurz * this.faktor * kurzMal) {   // Rauschen erreicht kaum 6σ
        this.totBis = t + this.totzeit;
        this.port.postMessage({ art: "einsatz", t, spitze: Math.min(1, b) });
      }
      this.kurz += (b - this.kurz) * kurzK;
      /* Rausch-Pegel: sinkt schnell, steigt sehr langsam - ein Klatscher hebt ihn kaum */
      this.grund = this.huelle < this.grund ? this.grund * 0.999 + this.huelle * 0.001 : this.grund * 0.99999 + this.huelle * 0.00001;
      if (this.grund < 0.002) this.grund = 0.002;
    }
    if (this.pegelN >= sampleRate / 20) {
      this.port.postMessage({ art: "pegel", t: currentTime, rms: Math.sqrt(this.pegelSumme / this.pegelN), spitze: this.pegelSpitze, grund: this.grund });
      this.pegelSumme = 0; this.pegelSpitze = 0; this.pegelN = 0;
    }
    return true;
  }
}

registerProcessor("ff-einsatz", FFEinsatz);
