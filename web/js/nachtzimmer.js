/* FernsehFranzi 10.0 - Nachtbild bei „Gute Nacht“: Franzi schläft in ihrem Zimmer, mit den Möbeln, die das Kind hingestellt
 * hat. Alles ist stark abgedunkelt und steht still; nur im Fenster funkeln ein paar Sterne, selten fällt eine Schnuppe.
 * Ist Franzi ausgeschaltet, bleibt der Sternenhimmel (sternenhimmel.js).
 *
 * Sparsam: Das Zimmer wird einmal gezeichnet. Danach ändert sich nur die kleine Fensterfläche dahinter (2 Bilder pro
 * Sekunde, in „hoch“ 8, in „aus“ keins). Die Raumbilder mit ausgeschnittenen Scheiben macht werkzeuge/nachtzimmer.py.
 *
 * nachtBild(box) -> Funktion zum Beenden (räumt auch auf). Bis das Bild da ist, bleibt die Box schwarz.
 */
import { el, bild, hole } from "./gemeinsam.js";
import { starte as sternenhimmel } from "./sternenhimmel.js";
import { DING } from "./spiele/franzi-daten.js";
import { DING_SVG, dingBilderLaden, hatDingBild } from "./spiele/dinge.js";

const ANIMATION = () => document.documentElement.dataset.animation || "sparsam";
const FENSTER = { x: 0.405, y: 0.1, b: 0.19, h: 0.425 };      /* etwas größer als die Scheiben, der Rahmen deckt den Rand ab */
const RAUM_B = 1125 / 1600;                                     /* so breit ist der Raum im Bild, daneben läuft er ins Dunkel */
const NACHT = "rgb(36, 45, 82)";                               /* damit wird das fertige Zimmer malgenommen */

export function nachtBild(box) {
  let zu = false, halt = null;
  const himmel = () => { const c = el("canvas", { class: "nacht-himmel" }); box.append(c); const stopp = sternenhimmel(c); halt = () => { stopp(); c.remove(); }; };
  (async () => {
    let d = null;
    try { d = await hole("/api/nachtzimmer"); } catch (_) { /* dann eben der Sternenhimmel */ }
    if (zu) return;
    if (!d?.aktiv) return himmel();
    try {
      const fertig = await zimmerMalen(d);
      if (zu) { fertig.width = fertig.height = 0; return; }
      halt = zeigen(box, fertig);
    } catch (_) { if (!zu) himmel(); }
  })();
  return () => { zu = true; halt?.(); halt = null; };
}

function laden(quelle) {
  return new Promise((ok, nein) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => nein(new Error(quelle)); i.src = quelle; });
}

async function dingBildLaden(d, id, symbol) {
  const stufe = d.wachstum?.[id];
  if (id === "moebel-bett") return laden(`/bilder/dinge/moebel-bett${d.da ? "-schlaf" : ""}.png`);
  if (id === "moebel-poster" && d.poster) return laden(d.poster);
  if (id === "moebel-nachttisch") return laden("/bilder/dinge/moebel-nachttisch-aus.png");                 /* Licht aus */
  if (hatDingBild(id)) return laden(`/bilder/dinge/${stufe ? `${id}-${stufe}` : id}.png`);
  if (DING_SVG[id]) {
    const k = document.createElement("div");
    k.innerHTML = DING_SVG[id];                                  /* fester Inhalt aus dinge.js */
    const svg = k.firstElementChild, v = (svg.getAttribute("viewBox") || "0 0 100 100").split(/\s+/);
    svg.setAttribute("xmlns", "http://www.w3.org/2000/svg"); svg.setAttribute("width", v[2] * 4); svg.setAttribute("height", v[3] * 4);
    return laden("data:image/svg+xml," + encodeURIComponent(svg.outerHTML));
  }
  const zeichen = bild(symbol);
  return zeichen.tagName === "IMG" ? laden(zeichen.getAttribute("src")) : null;
}

/** Das ganze Zimmer einmal zeichnen: Raum, Möbel, Bett mit Franzi, dann Nacht darüber. Die Scheiben bleiben durchsichtig. */
async function zimmerMalen(d) {
  const hoch = ANIMATION() === "hoch", B = hoch ? 1920 : 1280, H = hoch ? 1080 : 720;
  const dinge = d.dinge.some(([id]) => id === "moebel-bett") ? d.dinge : [...d.dinge, ["moebel-bett", 20, 12, 1e9, ""]];      /* schlafen kann sie immer im Bett */
  await dingBilderLaden();
  const [raum, ...bilder] = await Promise.all([laden(`/bilder/raeume/nacht/${d.raum}.webp`),
    ...dinge.map(([id, , , , symbol]) => dingBildLaden(d, id, symbol).catch(() => null))]);
  const neu = () => { const c = document.createElement("canvas"); c.width = B; c.height = H; return [c, c.getContext("2d")]; };
  const [hell, h] = neu(), [aus, g] = neu(), links = B * (1 - RAUM_B) / 2;
  h.drawImage(raum, 0, 0, B, H);
  dinge.forEach(([id, x, y], i) => {
    const b = bilder[i];
    if (!b) return;
    const hoehe = (DING[id] || ["klein", 11])[1] / 100 * H, breite = hoehe * (b.naturalWidth / b.naturalHeight || 1);
    h.drawImage(b, links + x / 100 * B * RAUM_B - breite / 2, H - y / 100 * H - hoehe, breite, hoehe);
  });
  g.fillStyle = "#000"; g.fillRect(0, 0, B, H);
  g.drawImage(hell, 0, 0);
  g.globalCompositeOperation = "saturation"; g.fillStyle = "rgba(128, 128, 128, .45)"; g.fillRect(0, 0, B, H);      /* nachts sieht man kaum Farben */
  g.globalCompositeOperation = "multiply"; g.fillStyle = NACHT; g.fillRect(0, 0, B, H);
  /* Mondlicht: ein schwacher Fleck auf dem Boden vor dem Fenster */
  g.globalCompositeOperation = "screen";
  const licht = g.createRadialGradient(B * .5, H * .86, 0, B * .5, H * .86, B * .2);
  licht.addColorStop(0, "rgba(70, 90, 150, .13)"); licht.addColorStop(1, "rgba(70, 90, 150, 0)");
  g.save(); g.translate(0, H * .86 * .6); g.scale(1, .4); g.fillStyle = licht; g.fillRect(0, 0, B, H * 2); g.restore();
  /* zu den Rändern hin ganz dunkel */
  g.globalCompositeOperation = "multiply";
  const rand = g.createRadialGradient(B * .5, H * .5, H * .35, B * .5, H * .5, B * .56);
  rand.addColorStop(0, "#fff"); rand.addColorStop(.55, "#8a8a8a"); rand.addColorStop(1, "#000");
  g.fillStyle = rand; g.fillRect(0, 0, B, H);
  g.globalCompositeOperation = "destination-in"; g.drawImage(hell, 0, 0);
  hell.width = hell.height = 0;
  return aus;
}

function zeigen(box, zimmer) {
  zimmer.className = "nacht-himmel nacht-zimmer";
  const fenster = el("canvas", { class: "nacht-fenster", style: `left:${FENSTER.x * 100}%;top:${FENSTER.y * 100}%;width:${FENSTER.b * 100}%;height:${FENSTER.h * 100}%` });
  box.append(fenster, zimmer);
  const B = fenster.width = Math.round(zimmer.width * FENSTER.b), H = fenster.height = Math.round(zimmer.height * FENSTER.h);
  const g = fenster.getContext("2d", { alpha: false }), fest = hintergrund(B, H), s = H / 290;
  const sterne = Array.from({ length: 34 }, () => ({ x: Math.random() * B, y: Math.pow(Math.random(), 1.2) * H * .8, r: (Math.random() < .85 ? .8 : 1.5) * s,
                                                     a: .18 + Math.random() * .34, tempo: .4 + Math.random() * 1.1, phase: Math.random() * 6.3 }));
  let schnuppe = null, naechste = performance.now() + 20000 + Math.random() * 30000, uhr = 0, laeuft = true;
  const male = () => {
    const jetzt = performance.now(), t = jetzt / 1000;
    g.drawImage(fest, 0, 0);
    for (const k of sterne) {
      g.fillStyle = `rgba(214, 222, 255, ${(k.a * (.6 + .4 * Math.sin(t * k.tempo + k.phase))).toFixed(3)})`;
      g.fillRect(k.x, k.y, k.r, k.r);
    }
    if (!schnuppe && jetzt > naechste) { schnuppe = { x: B * (.1 + Math.random() * .4), y: H * (.05 + Math.random() * .25), start: jetzt }; naechste = jetzt + 45000 + Math.random() * 60000; }
    if (schnuppe) {
      const p = (jetzt - schnuppe.start) / 1400;
      if (p >= 1) schnuppe = null;
      else {
        const x = schnuppe.x + p * B * .45, y = schnuppe.y + p * H * .22, v = g.createLinearGradient(x, y, x - B * .16, y - H * .08);
        v.addColorStop(0, `rgba(225, 232, 255, ${(.5 * Math.sin(Math.PI * p)).toFixed(3)})`); v.addColorStop(1, "rgba(225, 232, 255, 0)");
        g.strokeStyle = v; g.lineWidth = 1.4 * s; g.beginPath(); g.moveTo(x, y); g.lineTo(x - B * .16, y - H * .08); g.stroke();
      }
    }
    g.drawImage(baeume, 0, 0);
  };
  const baeume = silhouette(B, H);
  const takt = () => {
    if (!laeuft) return;
    if (!document.hidden && !document.documentElement.dataset.app) male();
    uhr = setTimeout(takt, schnuppe ? 50 : ANIMATION() === "hoch" ? 125 : 500);          /* nur die Schnuppe braucht kurz mehr Bilder */
  };
  if (ANIMATION() === "aus") male(); else takt();
  return () => { laeuft = false; clearTimeout(uhr); for (const c of [fenster, zimmer, fest, baeume]) { c.width = c.height = 0; c.remove(); } };      /* gibt den Grafikspeicher gleich frei */
}

/** Nachthimmel mit dem Mond, wie er heute wirklich aussieht */
function hintergrund(B, H) {
  const c = document.createElement("canvas"); c.width = B; c.height = H;
  const g = c.getContext("2d"), v = g.createLinearGradient(0, 0, 0, H);
  v.addColorStop(0, "#03060f"); v.addColorStop(.6, "#081026"); v.addColorStop(1, "#101c3c");
  g.fillStyle = v; g.fillRect(0, 0, B, H);
  const x = B * .81, y = H * .24, r = H * .066, phase = ((Date.now() / 86400000 - 10962.76) / 29.530588853) % 1;      /* 0 = Neumond, .5 = Vollmond */
  const schein = g.createRadialGradient(x, y, r * .5, x, y, r * 4);
  const hell = (1 - Math.cos(phase * 2 * Math.PI)) / 2;
  schein.addColorStop(0, `rgba(170, 185, 235, ${(.03 + .1 * hell).toFixed(3)})`); schein.addColorStop(1, "rgba(170, 185, 235, 0)");
  g.fillStyle = schein; g.fillRect(0, 0, B, H);
  g.fillStyle = "rgba(160, 170, 205, .07)"; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();                        /* die dunkle Seite ahnt man */
  const zu = phase < .5 ? 1 : -1, rund = Math.cos(phase * 2 * Math.PI);
  g.fillStyle = "rgba(236, 231, 206, .42)"; g.beginPath();
  g.arc(x, y, r, -Math.PI / 2, Math.PI / 2, zu < 0);
  g.ellipse(x, y, r * Math.abs(rund), r, 0, Math.PI / 2, -Math.PI / 2, zu > 0 ? rund > 0 : rund < 0);
  g.fill();
  return c;
}

/** Bäume vor dem Fenster als Schattenriss */
function silhouette(B, H) {
  const c = document.createElement("canvas"); c.width = B; c.height = H;
  const g = c.getContext("2d");
  const kugeln = (farbe, liste) => { g.fillStyle = farbe; g.beginPath(); for (const [x, y, r] of liste) { g.moveTo(x * B + r * H, y * H); g.arc(x * B, y * H, r * H, 0, 7); } g.fill(); };
  kugeln("#060c1c", [[0, .98, .2], [.2, 1.02, .16], [.42, 1.06, .15], [.62, 1.04, .15], [.82, .98, .18], [1, .9, .2]]);
  kugeln("#03070f", [[-.02, .8, .12], [.06, .9, .13], [.16, .98, .11], [1.02, .62, .13], [.94, .74, .13], [1.02, .84, .16], [.86, .95, .12]]);
  return c;
}
