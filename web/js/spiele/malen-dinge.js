/* FernsehFranzi 9.1 - Zubehör für Malen: Formen, Stempel, Hintergründe und besondere Pinsel. Alles selbst gezeichnet oder aus der
 * mitgelieferten Emoji-Schrift („FF Emoji“) - auf dem Gerät ist keine andere installiert (deshalb blieben Emoji-Sticker unsichtbar). */
import { el } from "../gemeinsam.js";

export const EMOJI = '"FF Emoji", "Noto Color Emoji", "FF Text", sans-serif';
/** Die Schrift lädt erst, wenn die Seite sie braucht: vor dem Zeichnen auf eine Leinwand darauf warten. */
export const emojiBereit = () => document.fonts.load('40px "FF Emoji"', "⭐").catch(() => {});

export const STEMPEL = [
  { id: "tiere", sym: "🐾", name: "Tiere", liste: ["🐶", "🐱", "🐰", "🦊", "🐻", "🐼", "🐯", "🦁", "🐮", "🐷", "🐸", "🐵", "🐧", "🐤", "🦉", "🦄", "🐝", "🦋", "🐞", "🐌", "🐢", "🐙", "🐠", "🐬", "🐳", "🦕", "🦖", "🐉", "🐴", "🦔"] },
  { id: "natur", sym: "🌳", name: "Draußen", liste: ["☀️", "🌙", "⭐", "☁️", "🌈", "⚡", "❄️", "🔥", "💧", "🌳", "🌲", "🌴", "🌵", "🌸", "🌻", "🌹", "🌷", "🍀", "🍁", "🍄", "⛰️", "🌋", "🏝️", "⛺", "🌍", "🪐", "☂️", "⛄", "🐚", "🪨"] },
  { id: "leute", sym: "😀", name: "Gesichter", liste: ["😀", "😂", "😊", "😎", "🥰", "🤪", "😱", "😴", "😢", "😡", "🤔", "🤩", "👶", "👧", "👦", "👩", "👨", "👵", "👴", "🧙", "🧚", "👻", "👽", "🤖", "👋", "👍", "💪", "👀", "👄", "🐾"] },
  { id: "essen", sym: "🍕", name: "Essen", liste: ["🍎", "🍌", "🍓", "🍉", "🍇", "🍒", "🍋", "🍍", "🥕", "🌽", "🍅", "🥦", "🍕", "🍝", "🥪", "🍞", "🧀", "🥚", "🍦", "🍰", "🎂", "🧁", "🍩", "🍪", "🍫", "🍬", "🍭", "🍿", "🥤", "🍵"] },
  { id: "dinge", sym: "🚀", name: "Sachen", liste: ["🚀", "🛸", "🚗", "🚌", "🚒", "🚜", "🚂", "🚲", "🛶", "⛵", "🚁", "🏠", "🏰", "🎸", "🥁", "🎹", "🎤", "🎧", "🎈", "🎁", "🎀", "👑", "💎", "⚽", "🎨", "📚", "🧸", "🪁", "🛹", "💡"] },
  { id: "liebe", sym: "💖", name: "Herzen und mehr", liste: ["❤️", "🧡", "💛", "💚", "💙", "💜", "🖤", "💖", "💓", "💞", "💌", "✨", "🌟", "💥", "💨", "💤", "💬", "💭", "🎵", "🎶", "✅", "❌", "❓", "❗", "🎉", "🎊", "🏆", "🥇", "🍀", "🦸"] },
];

/* ---------------------------------------------------------------- Formen in der gewählten Farbe */
const FORM = {
  stern: (g, r) => { for (let i = 0; i < 10; i++) { const w = -Math.PI / 2 + i * Math.PI / 5, d = i % 2 ? r * .45 : r; g.lineTo(Math.cos(w) * d, Math.sin(w) * d); } },
  herz: (g, r) => { g.moveTo(0, r * .9); g.bezierCurveTo(-r * 1.5, -r * .1, -r * .8, -r * 1.15, 0, -r * .4); g.bezierCurveTo(r * .8, -r * 1.15, r * 1.5, -r * .1, 0, r * .9); },
  blume: (g, r) => { for (let i = 0; i < 6; i++) { const w = i * Math.PI / 3, x = Math.cos(w) * r * .58, y = Math.sin(w) * r * .58; g.moveTo(x + r * .4, y); g.arc(x, y, r * .4, 0, Math.PI * 2); } },
  mond: (g, r) => { g.arc(0, 0, r, Math.PI * .3, Math.PI * 1.7); g.quadraticCurveTo(-r * .35, 0, Math.cos(Math.PI * .3) * r, Math.sin(Math.PI * .3) * r); },
  wolke: (g, r) => { for (const [x, y, d] of [[-.55, .15, .42], [0, -.15, .55], [.55, .15, .42], [0, .25, .4]]) { g.moveTo((x + d) * r, y * r); g.arc(x * r, y * r, d * r, 0, Math.PI * 2); } },
  dreieck: (g, r) => { g.moveTo(0, -r * .9); g.lineTo(r, r * .8); g.lineTo(-r, r * .8); },
  raute: (g, r) => { g.moveTo(0, -r); g.lineTo(r * .75, 0); g.lineTo(0, r); g.lineTo(-r * .75, 0); },
  kreis: (g, r) => g.arc(0, 0, r * .9, 0, Math.PI * 2),
  sprechblase: (g, r) => { g.roundRect(-r, -r * .8, r * 2, r * 1.25, r * .35); g.moveTo(-r * .45, r * .4); g.lineTo(-r * .6, r); g.lineTo(r * .05, r * .4); },
  pfeil: (g, r) => { for (const [x, y] of [[-1, -.28], [.1, -.28], [.1, -.75], [1, 0], [.1, .75], [.1, .28], [-1, .28]]) g.lineTo(x * r, y * r); },
};
export const FORMEN = [["stern", "Stern"], ["herz", "Herz"], ["blume", "Blume"], ["mond", "Mond"], ["wolke", "Wolke"], ["dreieck", "Dreieck"], ["raute", "Raute"], ["kreis", "Punkt"],
                       ["sprechblase", "Sprechblase"], ["pfeil", "Pfeil"]].map(([form, name]) => ({ form, name }));
export function formZeichnen(g, form, r, farbe) {
  g.beginPath(); FORM[form](g, r); g.closePath(); g.fillStyle = farbe; g.fill();
}
export function formBild(form, farbe, gross = 120) {
  const c = el("canvas", { width: gross, height: gross }), g = c.getContext("2d");
  g.translate(gross / 2, gross / 2); formZeichnen(g, form, gross * .42, farbe);
  return c;
}

/* ---------------------------------------------------------------- Hintergründe */
const verlauf = (g, w, h, ...farben) => { const v = g.createLinearGradient(0, 0, 0, h); farben.forEach(([wo, f]) => v.addColorStop(wo, f)); g.fillStyle = v; g.fillRect(0, 0, w, h); };
const huegel = (g, w, h, y, hoch, farbe, wellen = 1) => { g.fillStyle = farbe; g.beginPath(); g.moveTo(0, h); for (let x = 0; x <= w; x += 12) g.lineTo(x, h * y - Math.sin(x / w * Math.PI * 2 * wellen + y * 9) * h * hoch); g.lineTo(w, h); g.fill(); };
const kreis = (g, x, y, r, farbe) => { g.fillStyle = farbe; g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill(); };
const zufall = (saat) => () => (saat = (saat * 16807) % 2147483647) / 2147483647;           /* immer dasselbe Bild */
const sterne = (g, w, h, wieviel, bis) => { const z = zufall(7); for (let i = 0; i < wieviel; i++) kreis(g, z() * w, z() * h * bis, 1 + z() * 2.4, "#fff"); };
export const HINTERGRUENDE = [
  { id: "weiss", name: "Weiß", mal: (g, w, h) => { g.fillStyle = "#fff"; g.fillRect(0, 0, w, h); } },
  { id: "wiese", name: "Wiese", mal: (g, w, h) => { verlauf(g, w, h, [0, "#8fd3ff"], [.7, "#e4f7ff"]); huegel(g, w, h, .72, .05, "#8fd16a"); huegel(g, w, h, .84, .04, "#5fb548", 1.5); } },
  { id: "strand", name: "Strand", mal: (g, w, h) => { verlauf(g, w, h, [0, "#7cc9ff"], [.5, "#d9f3ff"]); g.fillStyle = "#2f9fd0"; g.fillRect(0, h * .5, w, h * .3); huegel(g, w, h, .76, .02, "#f6dfa4", 1.5); kreis(g, w * .85, h * .16, h * .07, "#ffe066"); } },
  { id: "nacht", name: "Nacht", mal: (g, w, h) => { verlauf(g, w, h, [0, "#0d1440"], [1, "#3b3f8f"]); sterne(g, w, h, 90, .75); kreis(g, w * .82, h * .2, h * .08, "#fdf3c4"); huegel(g, w, h, .86, .04, "#141a3d"); } },
  { id: "weltall", name: "Weltall", mal: (g, w, h) => { verlauf(g, w, h, [0, "#07071c"], [1, "#2a1147"]); sterne(g, w, h, 170, 1); kreis(g, w * .15, h * .25, h * .1, "#e08a4f"); kreis(g, w * .87, h * .8, h * .15, "#4f8fe0"); } },
  { id: "wasser", name: "Unter Wasser", mal: (g, w, h) => { verlauf(g, w, h, [0, "#7fe0ef"], [1, "#0f5f9c"]); huegel(g, w, h, .9, .03, "#e2c98a", 2); const z = zufall(3); for (let i = 0; i < 26; i++) { g.strokeStyle = "rgba(255,255,255,.6)"; g.lineWidth = 2; g.beginPath(); g.arc(z() * w, z() * h * .85, 4 + z() * 11, 0, 7); g.stroke(); } } },
  { id: "schnee", name: "Schnee", mal: (g, w, h) => { verlauf(g, w, h, [0, "#9dbfe6"], [.7, "#e6f0fb"]); huegel(g, w, h, .74, .05, "#f3f8ff"); huegel(g, w, h, .86, .04, "#ffffff", 1.5); sterne(g, w, h, 110, 1); } },
  { id: "abend", name: "Abendrot", mal: (g, w, h) => { verlauf(g, w, h, [0, "#5b3b8c"], [.45, "#f0627a"], [.75, "#ffc46b"]); kreis(g, w * .5, h * .72, h * .12, "#fff0b8"); huegel(g, w, h, .78, .05, "#4a2a5e"); } },
  { id: "buehne", name: "Bühne", mal: (g, w, h) => { verlauf(g, w, h, [0, "#1b1030"], [.75, "#43205e"]); for (const [x, f] of [[.2, "rgba(255,90,160,.35)"], [.5, "rgba(90,200,255,.35)"], [.8, "rgba(255,210,80,.35)"]]) { g.fillStyle = f; g.beginPath(); g.moveTo(w * x, 0); g.lineTo(w * (x - .16), h * .8); g.lineTo(w * (x + .16), h * .8); g.fill(); } g.fillStyle = "#8a5a3b"; g.fillRect(0, h * .8, w, h * .2); } },
  { id: "papier", name: "Schwarzes Papier", mal: (g, w, h) => { g.fillStyle = "#1c1c22"; g.fillRect(0, 0, w, h); } },
];

/* ---------------------------------------------------------------- besondere Pinsel: ein Tupfer an der Stelle x, y */
export function tupfer(g, art, x, y, dicke, farbe, weg) {
  if (art === "regenbogen") { g.fillStyle = `hsl(${Math.round(weg * .7) % 360} 90% 55%)`; g.beginPath(); g.arc(x, y, dicke / 2, 0, Math.PI * 2); g.fill(); return; }
  g.fillStyle = farbe;
  const weit = Math.max(9, dicke * 1.3);
  if (art === "spruehen") {
    for (let i = 0; i < 14; i++) { const w = Math.random() * 7, r = Math.sqrt(Math.random()) * weit; g.fillRect(x + Math.cos(w) * r, y + Math.sin(w) * r, 2, 2); }
  } else for (let i = 0; i < 2; i++) {                                     /* Glitzer: kleine Sterne in der Farbe, dazwischen Gold und Weiß */
    const w = Math.random() * 7, r = Math.random() * weit, s = 3 + Math.random() * (3 + dicke * .22);
    g.save(); g.translate(x + Math.cos(w) * r, y + Math.sin(w) * r); g.rotate(w); formZeichnen(g, "stern", s, [farbe, farbe, "#ffd23f", "#fff6cf"][Math.floor(Math.random() * 4)]); g.restore();
  }
}
/** Wie weit zwei Tupfer auseinander liegen. */
export const abstand = (art, dicke) => (art === "regenbogen" ? Math.max(1, dicke / 5) : art === "spruehen" ? 5 : Math.max(9, dicke * .6));

/* ---------------------------------------------------------------- Entwurf: übersteht Zeit um, EXIT, Neustart (IndexedDB, je Person einer) */
const lager = () => new Promise((ok, fehler) => {
  const a = indexedDB.open("ff-malen", 1);
  a.onupgradeneeded = () => a.result.createObjectStore("entwurf");
  a.onsuccess = () => ok(a.result); a.onerror = () => fehler(a.error);
});
async function imLager(art, tun) {
  const db = await lager();
  try { return await new Promise((ok, fehler) => { const t = db.transaction("entwurf", art), a = tun(t.objectStore("entwurf")); t.oncomplete = () => ok(a.result); t.onerror = t.onabort = () => fehler(t.error); }); }
  finally { db.close(); }
}
export const entwurf = {
  hole: (wer) => imLager("readonly", (o) => o.get(wer)).catch(() => null),
  merke: (wer, blob) => imLager("readwrite", (o) => o.put(blob, wer)).catch(() => {}),
  weg: (wer) => imLager("readwrite", (o) => o.delete(wer)).catch(() => {}),
};
