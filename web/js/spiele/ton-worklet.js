/* FernsehFranzi 9 - Bandmaschine im Audio-Faden: spielt alle Spuren und nimmt zugleich auf, mit einem gemeinsamen Zeitzähler.
 * Nachrichten hinein: spuren, hinzu, weg, aendere, los {ab, bis, aufnehmen, schlag, vorlauf, klick}, messen, halt.
 * Nachrichten hinaus: stand {pos, spitze} (10× je Sekunde), proben {ab, proben} (Aufnahme in Stücken), ende. */
import { Mischer, klickProbe, pfiff, MESS } from "./ton-mischer.js";

const STUECK = 8192;

class Band extends AudioWorkletProcessor {
  constructor() {
    super();
    this.m = new Mischer(sampleRate);
    this.lauf = null; this.still = 0; this.zaehl = 0; this.spitze = 0;
    this.port.onmessage = ({ data: d }) => {
      if (d.art === "spuren") this.m.setze(d.spuren);
      else if (d.art === "hinzu") this.m.hinzu(d.spur);
      else if (d.art === "weg") this.m.weg(d.id);
      else if (d.art === "aendere") this.m.aendere(d.id, d.werte);
      else if (d.art === "halt") this.halt("halt");
      else if (d.art === "los") { this.m.frisch(); this.lauf = { ...d, pos: d.ab - (d.vorlauf || 0) }; this.stueck = null; }
      else if (d.art === "messen") {
        this.pfiff = pfiff(sampleRate);
        this.lauf = { messen: true, pos: 0, aufnehmen: true, ab: 0, bis: Math.round((MESS.vorlauf + MESS.zahl * MESS.abstand) * sampleRate) };
        this.stueck = null;
      }
    };
  }

  halt(warum) {
    const l = this.lauf;
    if (!l) return;
    this.lauf = null;
    if (this.stueck && this.voll) this.port.postMessage({ art: "proben", ab: this.stueckAb, proben: this.stueck.slice(0, this.voll) });
    this.stueck = null;
    this.port.postMessage({ art: "ende", warum, pos: l.pos });
  }

  process(ein, aus) {
    const o = aus[0][0], x = ein[0] && ein[0][0], l = this.lauf, n = o.length;
    if (x) for (let i = 0; i < n; i++) { const b = x[i] < 0 ? -x[i] : x[i]; if (b > this.spitze) this.spitze = b; }
    if (l) {
      if (l.messen) {
        for (let i = 0; i < n; i++) {
          const t = l.pos + i - Math.round(MESS.vorlauf * sampleRate), a = Math.round(MESS.abstand * sampleRate);
          o[i] = t >= 0 ? this.pfiff[t % a] || 0 : 0;
        }
      } else if (l.pos + n > l.ab) this.m.fuelle(o, l.pos); else o.fill(0);
      if (l.schlag && (l.klick || l.pos < l.ab)) {
        for (let i = 0; i < n; i++) {
          const t = l.pos + i - l.ab, s = Math.floor(t / l.schlag);
          if (t < 0 || l.klick) o[i] += klickProbe(t - s * l.schlag, sampleRate, ((s % 4) + 4) % 4 === 0);
        }
      }
      if (l.aufnehmen && l.pos >= l.ab) {
        if (!this.stueck) { this.stueck = new Int16Array(STUECK); this.stueckAb = l.pos; this.voll = 0; }
        for (let i = 0; i < n; i++) { const v = x ? x[i] : 0; this.stueck[this.voll + i] = (v > 1 ? 1 : v < -1 ? -1 : v) * 32767; }
        this.voll += n;
        if (this.voll >= STUECK) { this.port.postMessage({ art: "proben", ab: this.stueckAb, proben: this.stueck }, [this.stueck.buffer]); this.stueck = null; }
      }
      l.pos += n;
      if (l.pos >= l.bis) this.halt("fertig");
    } else o.fill(0);
    if ((this.zaehl += n) >= sampleRate / 10) {
      this.zaehl = 0;
      if (l || x) this.port.postMessage({ art: "stand", pos: l ? l.pos : null, spitze: this.spitze });
      this.spitze = 0;
    }
    return true;
  }
}
registerProcessor("ff-band", Band);
