/* FernsehFranzi 9 - Bandmaschine: öffnet Mikro und Ton-Ausgabe für die Mehrspur-Aufnahme und spricht mit ton-worklet.js.
 * Die Spuren gehören danach dem Audio-Faden (übergeben, nicht kopiert). Ist nichts mehr zu tun, schläft die Ton-Ausgabe. */
import { protokoll, anfrageKopf } from "../gemeinsam.js";
import { RATE, MESS, laufzeit, ausWav, huelle } from "./ton-mischer.js";

export const kennung = (art) => art + [...crypto.getRandomValues(new Uint8Array(5))].map((b) => b.toString(16).padStart(2, "0")).join("");

const zusammen = (stuecke) => {
  const alles = new Int16Array(stuecke.reduce((a, s) => a + s.length, 0));
  let o = 0;
  for (const s of stuecke) { alles.set(s, o); o += s.length; }
  return alles;
};

export async function bandmaschine({ rate = RATE, beiStand = () => {} } = {}) {
  const ac = new AudioContext({ sampleRate: rate, latencyHint: "playback" });
  await ac.audioWorklet.addModule(new URL("./ton-worklet.js", import.meta.url));
  const band = new AudioWorkletNode(ac, "ff-band", { numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [1], channelCount: 1, channelCountMode: "explicit" });
  band.connect(ac.destination);
  let strom = null, quelle = null, lauf = null, zu = false;
  const wach = () => (ac.state === "suspended" ? ac.resume() : Promise.resolve());
  const ruhe = () => { if (!zu && !lauf && !strom) ac.suspend().catch(() => {}); };
  band.port.onmessage = ({ data: d }) => {
    if (d.art === "stand") beiStand({ sekunde: d.pos === null ? null : d.pos / rate, spitze: d.spitze });
    else if (d.art === "proben") lauf?.stuecke.push(d.proben);
    else if (d.art === "ende") {
      const l = lauf;
      lauf = null;
      if (!l) return;
      l.fertig({ warum: d.warum, proben: zusammen(l.stuecke), sekunde: d.pos / rate });
      ruhe();
    }
  };
  const start = async (nachricht) => {
    if (lauf) return null;
    let fertig;
    const ende = new Promise((f) => { fertig = f; });
    lauf = { stuecke: [], fertig };
    await wach();
    band.port.postMessage(nachricht);
    return ende;
  };
  return {
    ac, rate,
    get laeuft() { return Boolean(lauf); },
    get mikroDa() { return Boolean(strom); },
    /** Mikro öffnen; wirft nicht, sondern meldet false */
    async mikro() {
      if (strom) return true;
      try {
        strom = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 } });
      } catch (e) { protokoll("Mehrspur: Mikro")(e); return false; }
      if (zu) { strom.getTracks().forEach((t) => t.stop()); return false; }
      quelle = ac.createMediaStreamSource(strom);
      quelle.connect(band);
      await wach();
      return true;
    },
    mikroZu() { quelle?.disconnect(); strom?.getTracks().forEach((t) => t.stop()); strom = quelle = null; ruhe(); },
    lade(s, proben) { band.port.postMessage({ art: "hinzu", spur: { ...s, proben } }, [proben.buffer]); },
    /** Spur vom Server holen und einlegen - Rückgabe: Hüllkurve zum Zeichnen */
    async hole(s) {
      const a = await fetch(s.url, { headers: anfrageKopf(false) });
      if (!a.ok) throw new Error("Eine Spur fehlt.");
      const proben = ausWav(await a.arrayBuffer()), h = huelle(proben);
      if (!zu) this.lade(s, proben);
      return h;
    },
    weg(id) { band.port.postMessage({ art: "weg", id }); },
    aendere(id, werte) { band.port.postMessage({ art: "aendere", id, werte }); },
    /** Abspielen (und aufnehmen) ab/bis in Sekunden. tempo: Schläge je Minute fürs Einzählen und den Klick. Rückgabe: Promise beim Ende */
    spiele({ ab = 0, bis, aufnehmen = false, tempo = 0, einzaehlen = false, klick = false }) {
      const schlag = tempo ? Math.round(rate * 60 / tempo) : 0;
      return start({ art: "los", ab: Math.round(ab * rate), bis: Math.round(bis * rate), aufnehmen, schlag, vorlauf: einzaehlen ? 4 * schlag : 0, klick });
    },
    /** Laufzeit messen: {ms, treffer, streuung} */
    async miss() { const e = await start({ art: "messen" }); return e && laufzeit(e.proben, rate); },
    messdauer: MESS.vorlauf + MESS.zahl * MESS.abstand,
    halt() { if (lauf) band.port.postMessage({ art: "halt" }); },
    /** Schließt das Studio mitten in der Aufnahme (Schlafenszeit, Startseite), bleibt alles bis hierhin Aufgenommene erhalten */
    schliesse() { zu = true; this.mikroZu(); band.port.onmessage = null; ac.close().catch(() => {}); lauf?.fertig(lauf.stuecke.length ? { warum: "zu", proben: zusammen(lauf.stuecke), sekunde: 0 } : null); lauf = null; },
  };
}
