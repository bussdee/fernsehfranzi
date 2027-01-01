/* FernsehFranzi 10.0 - Stile, Akkorde und Musiker im Jam-Keller (ohne Bild und Ton, auch in Node prüfbar). Alles selbst ausgedacht. */
export const T = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "H"], SAITEN = [["G", 7], ["D", 2], ["A", 9], ["E", 4]], BUENDE = 5;
/* akk: Akkord je Takt (m = Moll) · leiter: passt immer · schlag/klavier/gitarre: 8 Achtel · melodie: Ton der Leiter je Achtel über zwei Takte */
export const STILE = [
  { id: "rock", symbol: "🤘", name: "Rock", satz: "Kräftig und geradeaus. Fang mit dem goldenen Ton an!", tempo: 96, akk: ["Em", "Em", "G", "A"], leiter: "E G A H D", schlag: "b.s.bbs.", klavier: "x...x...", gitarre: "x.xxx.xx", melodie: "4.3.2...2.3.4..." },
  { id: "reggae", symbol: "🌴", name: "Reggae", satz: "Ganz locker. Lass auch mal einen Schlag frei.", tempo: 72, akk: ["Am", "Am", "Dm", "Am"], leiter: "A C D E G", schlag: "....s...", klavier: ".x.x.x.x", gitarre: "..x...x.", melodie: "....4.3.....2.0." },
  { id: "blues", symbol: "🎷", name: "Blues", satz: "Zwölf Takte im Kreis. Schau, wann der Akkord wechselt.", tempo: 84, akk: "E A E E A A E E H A E H".split(" "), leiter: "E G A H D", schlag: "b.s.b.s.", klavier: "x.x.x.x.", gitarre: "x..xx..x", melodie: "0.1.2...4.2.1..." },
  { id: "funk", symbol: "🕺", name: "Funk", satz: "Kurze Töne, viele Pausen. Das kribbelt in den Füßen!", tempo: 92, akk: ["Em", "Em", "Em", "A"], leiter: "E G A H D", schlag: "b.sb.bs.", klavier: "..x..x..", gitarre: ".xx..xx.", melodie: "4..4..3.2..2..1." },
  { id: "disco", symbol: "🪩", name: "Disco", satz: "Versuch mal: tief, hoch, tief, hoch!", tempo: 108, akk: ["Am", "F", "C", "G"], leiter: "A C D E G", schlag: "b.s.b.s.", klavier: ".x.x.x.x", gitarre: "x.x.xxx.", melodie: "0.2.3.4.3.2.3..." },
  { id: "ballade", symbol: "🌙", name: "Ballade", satz: "Langsam und schön. Lass jeden Ton lange klingen.", tempo: 62, akk: ["C", "G", "Am", "F"], leiter: "C D E G A", schlag: "b...s...", klavier: "x.x.x.x.", gitarre: "x.......", melodie: "4...2...3......." },
];
export const MUSIKER = [["🥁", "Schlagzeug", 0, "das"], ["🎹", "Klavier", 8, "das"], ["🎸", "Gitarre", 24, "die"], ["🎺", "Trompete", 48, "die"], ["👏", "Publikum", 80, "das"]];
/** Die Töne eines Akkords: [Grundton, Terz, Quinte] als Nummern 0–11 */
export function akkordToene(name) { const moll = name.endsWith("m"), g = T.indexOf(moll ? name.slice(0, -1) : name); return [g, (g + (moll ? 3 : 4)) % 12, (g + 7) % 12]; }
export const musikerDa = (n) => MUSIKER.filter(([, , ab]) => n >= ab).length;
/** Wie gut passt ein Ton gerade? grund, akkord, leiter oder frei (frei ist nicht falsch, nur mutig) */
export function passt(name, akkord, stil) { const i = T.indexOf(name), a = akkordToene(akkord); return i === a[0] ? "grund" : a.includes(i) ? "akkord" : stil.leiter.split(" ").includes(name) ? "leiter" : "frei"; }
