/* FernsehFranzi 8.1 - gemeinsamer Ton-Baukasten (früher in der Musik-Akademie bass.js):
 *   ctx()    der eine AudioContext der Musik-Spiele (Karaoke, Bass-Abenteuer, Mikro- und Handy-Spiele)
 *   zupfe()  gezupfter Basston (Sägezahn durch Tiefpass, abklingend) - auf TV-Lautsprechern hörbar */
let audio = null;
export function ctx() {
  audio = audio || new AudioContext();
  if (audio.state === "suspended") audio.resume?.()?.catch?.(() => {});
  return audio;
}
/* v9: Spiel zu (start.js) = Ton-Ausgabe schlafen legen, sonst rechnet der Pi dauernd Stille */
window.addEventListener("ff-zu", () => audio?.suspend?.()?.catch?.(() => {}));

export function zupfe(hz, dauer = 1.6, laut = 0.25, wann = null, ausgang = null) {   /* 8.0.199: wann/ausgang zum Vorspielen */
  const a = ctx(), t = wann ?? a.currentTime;
  const osz = a.createOscillator(), filter = a.createBiquadFilter(), g = a.createGain();
  osz.type = "sawtooth";
  osz.frequency.value = hz;
  filter.type = "lowpass";
  filter.frequency.setValueAtTime(hz * 8, t);
  filter.frequency.exponentialRampToValueAtTime(hz * 2, t + dauer);
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(laut, t + 0.01);
  g.gain.exponentialRampToValueAtTime(0.0001, t + dauer);
  osz.connect(filter).connect(g).connect(ausgang || a.destination);
  osz.start(t);
  osz.stop(t + dauer + 0.05);
}

/** 8.0.264: Bühnen-Schlagzeug - nur Rauschen über 1,5 kHz (keine Bass-Trommel: das Mikro soll nur den Bass hören) */
let rauschen = null;
export function trommel(ac, wann, art, ausgang = null, staerke = 1) {
  if (!rauschen || rauschen.sampleRate !== ac.sampleRate) {
    rauschen = ac.createBuffer(1, ac.sampleRate, ac.sampleRate);
    const d = rauschen.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  }
  const q = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain();
  const [hz, laut, lang] = { hihat: [7000, 0.08, 0.05], snare: [1800, 0.22, 0.16], becken: [5000, 0.1, 0.6] }[art];
  q.buffer = rauschen; f.type = "highpass"; f.frequency.value = hz;
  g.gain.setValueAtTime(0.0001, wann);
  g.gain.exponentialRampToValueAtTime(laut * staerke, wann + 0.004);
  g.gain.exponentialRampToValueAtTime(0.0001, wann + lang);
  q.connect(f).connect(g).connect(ausgang || ac.destination);
  q.start(wann, Math.random() * 0.3); q.stop(wann + lang + 0.02);
}
