/* FernsehFranzi 9.3 - Franzis Jahrbuch: Was in einem Jahr am Fernseher entstanden ist, als Buch zum Blättern und Ausdrucken.
 * Jede Seite wird in Einheiten von 1000 × 1414 (A4 hoch) gezeichnet; Bildschirm und Drucker bekommen dieselbe Seite in ihrer Größe. */
import { el, protokoll, stufe } from "../gemeinsam.js";
import { waehlbar, knopf } from "../bausteine.js";
import { ton } from "./kern.js";
import { ZEICHEN, motiveDa } from "./spielgrafik.js";
import { bildLaden, franziBild } from "./abenteuer.js";
import { DING_SVG } from "./dinge.js";
import { druckFrage, druckStand } from "./druckblatt.js";

const B = 1000, H = 1414, T = "#4a1808", LEISE = "#7a5a46";
const PAPIER = { rosa: ["#fff3f3", "#f28fb0"], blau: ["#f1f8ff", "#62a8e0"], gelb: ["#fffaea", "#f0b429"], gruen: ["#f3fbec", "#74b84f"], lila: ["#f8f2ff", "#a67fdc"] };
const zahl = (n) => Number(n || 0).toLocaleString("de-DE");
const tagText = (iso) => new Date(iso + "T12:00").toLocaleDateString("de-DE", { day: "numeric", month: "long" });

/* ---------------------------------------------------------------- Zeichenhilfen */
function schrift(g, text, x, y, px, { dicke = 800, farbe = T, breite = 860, mitte = true } = {}) {
  let s = px;
  do { g.font = `${dicke} ${s}px "FF Text", sans-serif`; s *= .95; } while (g.measureText(text).width > breite && s > 12);
  g.textAlign = mitte ? "center" : "left"; g.textBaseline = "middle"; g.fillStyle = farbe; g.fillText(text, x, y);
}
/** Text auf höchstens zwei Zeilen, mittig um y */
function zeilen(g, text, x, y, px, breite, stil = {}) {
  g.font = `${stil.dicke || 800} ${px}px "FF Text", sans-serif`;
  const w = String(text).split(" "); let eins = w.shift() || "";
  while (w.length && g.measureText(`${eins} ${w[0]}`).width <= breite) eins += " " + w.shift();
  if (!w.length) return schrift(g, eins, x, y, px, { ...stil, breite });
  schrift(g, eins, x, y - px * .56, px, { ...stil, breite }); schrift(g, w.join(" "), x, y + px * .56, px, { ...stil, breite });
}
function motiv(g, z, x, y, px) { g.font = `${px}px ${ZEICHEN}`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillStyle = "#000"; g.fillText(z, x, y); }
function kasten(g, x, y, b, h, r, farbe, rand = 5) { g.beginPath(); g.roundRect(x, y, b, h, r); g.fillStyle = farbe; g.fill(); if (rand) { g.lineWidth = rand; g.strokeStyle = T; g.stroke(); } }
/** Bild ganz in das Feld, mittig; liefert die Fläche */
function einpassen(g, bild, x, y, b, h) { const w = bild.naturalWidth || bild.width, k = bild.naturalHeight || bild.height, f = Math.min(b / w, h / k), nb = w * f, nh = k * f; g.drawImage(bild, x + (b - nb) / 2, y + (h - nh) / 2, nb, nh); return [x + (b - nb) / 2, y + (h - nh) / 2, nb, nh]; }
function papier(g, art, titel, unter = "") {
  const [grund, rand] = PAPIER[art];
  g.fillStyle = grund; g.fillRect(0, 0, B, H);
  g.strokeStyle = rand; g.lineWidth = 10; g.beginPath(); g.roundRect(34, 34, B - 68, H - 68, 46); g.stroke();
  g.lineWidth = 3; g.setLineDash([16, 14]); g.beginPath(); g.roundRect(54, 54, B - 108, H - 108, 32); g.stroke(); g.setLineDash([]);
  if (titel) { schrift(g, titel, B / 2, 134, 64); if (unter) schrift(g, unter, B / 2, 198, 30, { dicke: 600, farbe: LEISE }); }
}
async function ding(id) {
  if (!DING_SVG[id]) return bildLaden(`/bilder/dinge/${id}.png`);
  const code = DING_SVG[id].replace("<svg ", '<svg width="300" height="300" ');
  return bildLaden("data:image/svg+xml;charset=utf-8," + encodeURIComponent(code));
}
/** Bleibt unten viel Platz, schaut Franzi zu */
async function franziUnten(g, y, stimmung = "froh") {
  const h = Math.min(480, 1310 - y); if (h < 260) return;
  const f = await franziBild(stimmung, h, true), m = y + (1310 - y) / 2; g.drawImage(f, B / 2 - f.width / 2, m - h / 2); f.width = f.height = 0;
}
const stuecke = (liste, n) => Array.from({ length: Math.ceil(liste.length / n) }, (_, i) => liste.slice(i * n, i * n + n));

/* ---------------------------------------------------------------- Seiten */
const buchname = (d) => (!d.name ? "Mein Jahrbuch" : /[sßxz]$/i.test(d.name) ? `Das Jahrbuch von ${d.name}` : `${d.name}s Jahrbuch`);
function seitenVon(d) {
  const aus = [];
  aus.push(["Titelseite", async (g) => {
    const v = g.createLinearGradient(0, 0, 0, H); v.addColorStop(0, "#ffd46b"); v.addColorStop(1, "#ff9a6b"); g.fillStyle = v; g.fillRect(0, 0, B, H);
    g.strokeStyle = "#fff6e0"; g.lineWidth = 12; g.beginPath(); g.roundRect(40, 40, B - 80, H - 80, 54); g.stroke();
    kasten(g, 100, 130, 800, 330, 60, "#fffaf0", 8);
    schrift(g, buchname(d), B / 2, 235, 76, { breite: 720 }); schrift(g, String(d.jahr), B / 2, 360, 130, { farbe: "#c8431c" });
    g.beginPath(); g.arc(B / 2, 880, 320, 0, 7); g.fillStyle = "#fff0c4"; g.fill(); g.lineWidth = 8; g.strokeStyle = T; g.stroke();
    const f = await franziBild("jubel", 620, true); g.drawImage(f, B / 2 - 328, 630, 656, 500); f.width = f.height = 0;
    for (const [z, x, y, px] of [["⭐", 130, 560, 92], ["🎨", 860, 570, 96], ["🎸", 128, 1140, 110], ["🎁", 872, 1130, 100], ["🌸", 112, 870, 64], ["💎", 890, 860, 64]]) motiv(g, z, x, y, px);
    schrift(g, "Gesammelt von Franzi", B / 2, 1296, 40, { farbe: T });
  }]);
  if (d.zahlen.length) aus.push(["Das hast du geschafft", async (g) => {
    papier(g, "gelb", "Das hast du geschafft", d.jahre[0] === d.jahr ? "So viel ist bis heute zusammengekommen" : "So viel war am Ende des Jahres zusammengekommen");
    const n = Math.min(12, d.zahlen.length), sp = n > 6 ? 2 : 1, z = Math.ceil(n / sp), hoch = Math.min(170, 1050 / z), b = sp === 2 ? 410 : 760;
    d.zahlen.slice(0, 12).forEach((x, i) => { const px = (B - sp * b - (sp - 1) * 30) / 2 + (i % sp) * (b + 30), y = 260 + Math.floor(i / sp) * hoch;
      kasten(g, px, y, b, hoch - 22, 30, "#fffdf6"); motiv(g, x.zeichen, px + 74, y + (hoch - 22) / 2, 82); schrift(g, zahl(x.wert), px + 140, y + hoch * .29, 54, { mitte: false, breite: b - 165, farbe: "#c8431c" }); schrift(g, x.text, px + 140, y + hoch * .6, 28, { mitte: false, breite: b - 165, dicke: 600 }); });
    await franziUnten(g, 260 + z * hoch, "jubel");
  }]);
  const bilder = stuecke(d.bilder, 3), farben = ["rosa", "blau", "gruen", "lila"];
  bilder.forEach((teil, s) => aus.push([bilder.length > 1 ? `Deine Bilder, Seite ${s + 1}` : "Deine Bilder", async (g) => {
    papier(g, farben[s % 4], "Deine Bilder");
    const geladen = (await Promise.all(teil.map((n) => bildLaden("/zeichnung/" + encodeURIComponent(n))))).filter(Boolean), hoch = teil.length === 1 ? 900 : teil.length === 2 ? 530 : 356, breit = teil.length === 1 ? 800 : teil.length === 2 ? 760 : 600;
    geladen.forEach((b, i) => { const f = Math.min((breit - 36) / b.naturalWidth, (hoch - 36) / b.naturalHeight), w = b.naturalWidth * f, h = b.naturalHeight * f, mx = teil.length < 3 ? B / 2 : B / 2 + (i % 2 ? 110 : -110), my = 210 + (hoch + 14) * i + hoch / 2;
      g.save(); g.translate(mx, my); g.rotate((teil.length === 1 ? -.02 : [-.035, .03, -.025][i % 3])); g.fillStyle = "rgba(74,24,8,.18)"; g.fillRect(-w / 2 - 10, -h / 2 - 6, w + 36, h + 36);
      g.fillStyle = "#fff"; g.fillRect(-w / 2 - 18, -h / 2 - 18, w + 36, h + 36); g.drawImage(b, -w / 2, -h / 2, w, h); g.strokeStyle = "rgba(74,24,8,.5)"; g.lineWidth = 2; g.strokeRect(-w / 2 - 18, -h / 2 - 18, w + 36, h + 36);
      g.fillStyle = "rgba(255,212,107,.85)"; g.fillRect(-60, -h / 2 - 36, 120, 34); g.restore(); });
  }]));
  if (d.tournee.konzerte) aus.push(["Franzis Band-Tournee", async (g) => {
    papier(g, "lila", "Franzis Band-Tournee", `${d.tournee.orte.length} von ${d.tournee.von} Orten · ${zahl(d.tournee.konzerte)} ${d.tournee.konzerte === 1 ? "Konzert" : "Konzerte"} · ${zahl(d.tournee.fans)} Fans`);
    const o = d.tournee.orte.slice(0, 16), sp = o.length > 8 ? 2 : 1, z = Math.ceil(o.length / sp), hoch = Math.min(118, 940 / Math.max(1, z)), b = sp === 2 ? 410 : 640;
    o.forEach((name, i) => { const x = (B - sp * b - (sp - 1) * 30) / 2 + Math.floor(i / z) * (b + 30), y = 260 + (i % z) * hoch; kasten(g, x, y, b, hoch - 18, 26, "#fffdf6"); motiv(g, "🎸", x + 54, y + (hoch - 18) / 2, 56); schrift(g, name, x + 100, y + (hoch - 18) / 2, 34, { mitte: false, breite: b - 120 }); });
    if (z * hoch < 620) { const s = await bildLaden("/bilder/spiele/tournee/stadion.png"); if (s) einpassen(g, s, 230, 280 + z * hoch, 540, 1040 - z * hoch); }
  }]);
  if (d.werke.length) aus.push(["Selbst genäht", async (g) => {
    papier(g, "rosa", "Selbst genäht", "Aus Franzis Modeatelier");
    const n = d.werke.length, sp = n > 1 ? 2 : 1, hoch = n > 4 ? 350 : n > 2 ? 520 : 700, b = sp === 2 ? 410 : 700;
    const bilder = await Promise.all(d.werke.map((w) => bildLaden("/api/atelier/bild?id=" + encodeURIComponent(w.id))));
    d.werke.forEach((w, i) => { const x = (B - sp * b - (sp - 1) * 30) / 2 + (i % sp) * (b + 30), y = 250 + Math.floor(i / sp) * (hoch + 10); kasten(g, x, y, b, hoch - 16, 34, "#fffdf6"); if (bilder[i]) einpassen(g, bilder[i], x + 24, y + 20, b - 48, hoch - 110); schrift(g, w.name, x + b / 2, y + hoch - 52, 32, { breite: b - 40 }); });
  }]);
  if (d.urkunden.length) aus.push(["Deine Lernsterne", async (g) => {
    papier(g, "blau", "Das kannst du jetzt", "Deine Urkunden aus Franzis Lernwelt");
    const hoch = Math.min(130, 1080 / d.urkunden.length);
    d.urkunden.forEach((u, i) => { const y = 250 + i * hoch; kasten(g, 110, y, 780, hoch - 16, 24, "#fffdf6"); motiv(g, u.zeichen, 166, y + (hoch - 16) / 2, Math.min(64, hoch * .55)); schrift(g, u.name, 220, y + (hoch - 16) / 2, 34, { mitte: false, breite: 440 }); schrift(g, tagText(u.tag), 690, y + (hoch - 16) / 2, 26, { mitte: false, breite: 180, dicke: 600, farbe: LEISE }); });
  }]);
  stuecke(d.andenken, 20).forEach((teil, s, alle) => aus.push([alle.length > 1 ? `Andenken, Seite ${s + 1}` : "Andenken", async (g) => {
    papier(g, "gruen", "Andenken aus allen Spielen", "Für Franzis Zimmer gesammelt");
    const n = teil.length, sp = n > 9 ? 4 : n > 4 ? 3 : 2, z = Math.ceil(n / sp), b = 820 / sp, hoch = Math.min(330, 1090 / z), bilder = await Promise.all(teil.map((x) => ding(x.id)));
    teil.forEach((x, i) => { const px = 90 + (i % sp) * b, y = 246 + Math.floor(i / sp) * hoch; kasten(g, px + 8, y, b - 16, hoch - 16, 26, "#fffdf6", 4); if (bilder[i]) einpassen(g, bilder[i], px + 26, y + 16, b - 52, hoch - 104); zeilen(g, x.name, px + b / 2, y + hoch - 52, 23, b - 40); });
    await franziUnten(g, 246 + z * hoch, "verliebt");
  }]));
  if (d.funde.length) aus.push(["Fundstücke", async (g) => {
    papier(g, "gelb", "Post von Franzi", "Deine Fundstücke aus den Päckchen");
    const n = d.funde.length, sp = n > 24 ? 6 : n > 9 ? 4 : Math.min(3, n), z = Math.ceil(n / sp), b = Math.min(300, 820 / sp), hoch = Math.min(n > 24 ? 250 : 290, 1090 / z);
    d.funde.forEach((x, i) => { const px = (B - sp * b) / 2 + (i % sp) * b, y = 246 + Math.floor(i / sp) * hoch; kasten(g, px + 6, y, b - 12, hoch - 12, 22, "#fffdf6", 4); motiv(g, x.zeichen, px + b / 2, y + hoch * .36, Math.min(b, hoch) * .46); zeilen(g, x.name, px + b / 2, y + hoch * .77, Math.min(24, hoch * .13), b - 26); });
    await franziUnten(g, 246 + z * hoch, "froh");
  }]);
  aus.push(["Platz für dich", async (g) => {
    papier(g, "blau", "Und was war am schönsten?", "Druck die Seite aus und schreib oder mal hinein");
    ["Das hat am meisten Spaß gemacht:", "Darüber habe ich gelacht:", "Das wünsche ich mir für nächstes Jahr:"].forEach((t, i) => { const y = 280 + i * 190; schrift(g, t, 110, y, 34, { mitte: false, breite: 780 }); g.strokeStyle = LEISE; g.lineWidth = 3; for (const d2 of [70, 126]) { g.beginPath(); g.moveTo(110, y + d2); g.lineTo(890, y + d2); g.stroke(); } });
    kasten(g, 110, 860, 780, 440, 34, "#ffffff"); schrift(g, "Platz für ein Bild oder Foto", B / 2, 1262, 24, { dicke: 600, farbe: "#b49c8c" });
  }]);
  if (aus.length % 2) aus.push(["Schluss", async (g) => {
    papier(g, "rosa", "");
    const f = await franziBild("verliebt", 560, true); g.drawImage(f, B / 2 - f.width / 2, 320); f.width = f.height = 0;
    schrift(g, "Fortsetzung folgt!", B / 2, 990, 76); schrift(g, "Bis bald, deine Franzi", B / 2, 1080, 40, { dicke: 600, farbe: LEISE });
    ["⭐", "🌸", "🎈", "🌸", "⭐"].forEach((z, i) => motiv(g, z, 260 + i * 120, 1210, 70));
  }]);
  return aus;
}
/** Eine Seite in b Bildpunkten Breite */
async function zeichne(seite, nr, b) {
  const c = document.createElement("canvas"); c.width = b; c.height = Math.round(b * H / B);
  const g = c.getContext("2d"); g.imageSmoothingQuality = "high"; g.scale(b / B, b / B); g.lineJoin = "round";
  await seite[1](g);
  if (nr) schrift(g, String(nr + 1), B / 2, H - 78, 24, { dicke: 600, farbe: LEISE });
  return c;
}

/* ---------------------------------------------------------------- Am Fernseher */
export async function jahrbuch(ctx, jahr = null) {
  const { api, wurzel, seite, fehler, zurueckTaste } = ctx;
  let weg = false, druckt = false, frage = null, blatt = 0, lauf = 0;
  seite("jb", ["Jahrbuch"], [el("p", { class: "ab-laedt", text: "Franzi klebt die Seiten ein …" })]);
  ctx.zeige({ taste: (t) => (zurueckTaste(t) ? (ctx.heim("buch"), true) : true), ende: () => { weg = true; } });
  let d;
  try {
    [d, { aktiv: druckt }] = await Promise.all([api.hole("/api/jahrbuch" + (jahr ? `?jahr=${jahr}` : "")), druckStand(api), ...["600", "800"].map((x) => document.fonts.load(`${x} 40px "FF Text"`).catch(() => {}))]);
    await motiveDa([...d.zahlen, ...d.funde, ...d.urkunden].map((x) => x.zeichen).join("") + "⭐🎨🎸🎁🌸💎🎈");
  } catch (e) { protokoll("jahrbuch")(e); if (!weg && ctx.lebt()) { fehler(e); ctx.heim("buch"); } return; }
  if (weg || !ctx.lebt()) return;
  const buch = seitenVon(d), breit = 640;
  const links = waehlbar(el("button", { class: "jb-seite links" }), () => drucke(0)), rechts = waehlbar(el("button", { class: "jb-seite rechts" }), () => drucke(1));
  const z = knopf("◀", () => blaettern(-1), "jb-pfeil"), v = knopf("▶", () => blaettern(1), "jb-pfeil");
  z.setAttribute("aria-label", "Zurückblättern"); v.setAttribute("aria-label", "Weiterblättern");
  const jahre = d.jahre.length > 1 ? el("div", { class: "jb-jahre" }, ...d.jahre.map((j) => knopf(String(j), () => { ton("ok"); jahrbuch(ctx, j); }, j === d.jahr ? "an" : ""))) : null;
  rechts.dataset.start = "1";
  const f = seite("jb", [`${buchname(d)} ${d.jahr}`, "", " "], [jahre, el("div", { class: "jb-buch" }, z, el("div", { class: "jb-aufschlag" }, links, rechts), v)],
    [["◀ ▶", "blättern"], ...(druckt ? [["OK", "Seite ausdrucken"]] : []), ["STOP", "zurück"]]);
  weg = false;                                                    /* der Seitenwechsel hat die Warteseite beendet */
  const marke = wurzel.querySelector(".ab-marke");
  async function zeigen(richtung = 0) {
    const ich = ++lauf, paar = [buch[blatt * 2], buch[blatt * 2 + 1]];
    marke.textContent = `Seite ${blatt * 2 + 1} und ${blatt * 2 + 2} von ${buch.length}`;
    z.classList.toggle("blass", !blatt); v.classList.toggle("blass", (blatt + 1) * 2 >= buch.length);
    let neu;
    try { neu = await Promise.all(paar.map((s, i) => zeichne(s, blatt * 2 + i, breit))); } catch (e) { protokoll("jahrbuch/seite")(e); return; }
    if (weg || ich !== lauf) { for (const c of neu) c.width = c.height = 0; return; }
    [links, rechts].forEach((k, i) => { for (const c of k.querySelectorAll("canvas")) c.width = c.height = 0; k.replaceChildren(neu[i]); k.setAttribute("aria-label", paar[i][0]); });
    if (richtung && stufe() !== "aus") { const k = richtung > 0 ? rechts : links; k.classList.remove("blaettert"); void k.offsetWidth; k.classList.add("blaettert"); }
  }
  function blaettern(um) {
    if ((blatt + um) * 2 >= buch.length || blatt + um < 0) { ton("anschlag"); return; }
    blatt += um; ton("bewegen"); zeigen(um);
  }
  function drucke(i) {
    const nr = blatt * 2 + i;
    if (!druckt) { ton("fehler"); return api.hinweis("Es ist gerade kein Drucker eingerichtet."); }
    ton("ok");
    frage = druckFrage(wurzel, api, { titel: `Jahrbuch ${d.jahr}: ${buch[nr][0]}`, art: "jahrbuch", blatt: () => zeichne(buch[nr], nr, 1654) }, () => { frage = null; });
  }
  ctx.zeige({ taste(t) {
    if (frage) return frage.taste(t);
    if (zurueckTaste(t)) { ctx.heim("buch"); return true; }
    const k = f.jetzt();
    if (t === "ArrowLeft" && (k === links || k === z)) { blaettern(-1); f.waehle(rechts); return true; }
    if (t === "ArrowRight" && (k === rechts || k === v)) { const war = blatt; blaettern(1); f.waehle(war === blatt ? rechts : links); return true; }
    return f.taste(t);
  }, ende: () => { weg = true; lauf++; frage?.schliesse(); }, pruefen: { d, buch, blaettern, zeichne: (i, b) => zeichne(buch[i], i, b) } });
  await zeigen();
}
