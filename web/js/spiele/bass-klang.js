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
