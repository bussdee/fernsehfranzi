/* FernsehFranzi 9.0.4 - Drucken am Fernseher. Aus Bild, Foto oder Urkunde wird ein fertiges A4-Blatt (JPEG); genau dieses Blatt
 * sieht das Kind als Vorschau, sehen die Eltern bei der Freigabe und druckt der Drucker. Gedruckt wird nie von hier aus:
 * Das Blatt geht als Bitte an die Eltern (/api/drucken). ← → wählen · OK · STOP zurück; Stift und Maus gehen genauso. */
import { el, franzi } from "../gemeinsam.js";
import { ton } from "./kern.js";

const KURZ = 1654, LANG = 2339;                    /* A4 bei 200 dpi */
const STAND = { offen: "🕓 wartet auf Mama oder Papa", druckt: "🖨️ wird gedruckt", fehler: "🖨️ Mama oder Papa schauen nach dem Drucker", gedruckt: "✅ gedruckt", nein: "diesmal nicht" };

export const druckStand = (api) => api.hole("/api/drucken").catch(() => ({ aktiv: false, bitten: [] }));

function ladeBild(url) {
  return new Promise((ok, fehler) => {
    const b = new Image();
    b.onload = () => ok(b); b.onerror = () => fehler(new Error("Das Bild lädt gerade nicht."));
    b.src = url;
  });
}
function leinwand(b, h) {
  const c = el("canvas", { width: b, height: h }), g = c.getContext("2d");
  g.fillStyle = "#fff"; g.fillRect(0, 0, b, h);
  g.imageSmoothingQuality = "high";
  return [c, g];
}
/** Bild mittig und ganz auf das Blatt; Querformat bekommt ein Querblatt. */
async function bildBlatt(url) {
  const b = await ladeBild(url), w = b.naturalWidth || 1000, h = b.naturalHeight || 1000, quer = w > h;
  const [c, g] = leinwand(quer ? LANG : KURZ, quer ? KURZ : LANG), rand = 70;
  const f = Math.min((c.width - 2 * rand) / w, (c.height - 2 * rand) / h);
  if (w * f / w > 3 && Math.max(w, h) <= 128) g.imageSmoothingEnabled = false;       /* Pixel-Bilder bleiben scharf */
  g.drawImage(b, (c.width - w * f) / 2, (c.height - h * f) / 2, w * f, h * f);
  return c;
}
/** Urkunde wie im Elternbereich (web/urkunde.html), hier selbst gezeichnet. */
async function urkundeBlatt(u) {
  await Promise.all(["500", "600", "800"].map((d) => document.fonts.load(`${d} 40px "FF Text"`))).catch(() => {});
  const [c, g] = leinwand(LANG, KURZ), mm = LANG / 297, mitte = LANG / 2;
  g.fillStyle = "#fffdf6"; g.fillRect(0, 0, LANG, KURZ);
  g.strokeStyle = "#d99a1c";
  for (const [r, dick, rund] of [[9, 1.6, 7], [12.5, .4, 4.5]]) { g.lineWidth = dick * mm; g.beginPath(); g.roundRect(r * mm, r * mm, LANG - 2 * r * mm, KURZ - 2 * r * mm, rund * mm); g.stroke(); }
  g.textAlign = "center"; g.textBaseline = "middle";
  const schreibe = (text, y, gross, dicke, farbe, breite = 235) => {
    let s = gross * mm;
    do { g.font = `${dicke} ${s}px "FF Text", sans-serif`; s *= .95; } while (g.measureText(text).width > breite * mm && s > 3 * mm);
    g.fillStyle = farbe; g.fillText(text, mitte, y * mm);
  };
  schreibe("Urkunde", 38, 17, 800, "#a8650c");
  if (u.name) schreibe(u.name, 64, 15, 800, "#2b2116"); else { g.fillStyle = "#2b2116"; g.fillRect(mitte - 65 * mm, 70 * mm, 130 * mm, .4 * mm); }
  schreibe(u.name ? `hat im Fach ${u.fach} an mehreren Tagen gezeigt, was ${u.name} kann:` : `hat im Fach ${u.fach} an mehreren Tagen gezeigt, was in dir steckt:`, 82, 6, 500, "#2b2116");
  schreibe(u.station, 100, 12, 800, "#1f5f43");
  if (u.ziel) schreibe(u.ziel, 113, 6, 500, "#2b2116");
  const unten = 178;
  g.fillStyle = "#2b2116"; g.fillRect(36 * mm, unten * mm, 80 * mm, .4 * mm); g.fillRect(181 * mm, unten * mm, 80 * mm, .4 * mm);
  g.font = `500 ${4.6 * mm}px "FF Text", sans-serif`;
  g.fillText(new Date(u.datum + "T12:00").toLocaleDateString("de-DE", { day: "numeric", month: "long", year: "numeric" }), 76 * mm, (unten + 5) * mm);
  g.fillText("Unterschrift", 221 * mm, (unten + 5) * mm);
  if (!u.aelter) try {
    const f = await ladeBild("/bilder/franzi/versteck.png"), s = Math.min(40 * mm / f.naturalWidth, 40 * mm / f.naturalHeight);
    g.drawImage(f, mitte - f.naturalWidth * s / 2, unten * mm - f.naturalHeight * s, f.naturalWidth * s, f.naturalHeight * s);
  } catch (_) { /* ohne Franzi ist es auch eine Urkunde */ }
  return c;
}
/** Der Drucker bekommt immer ein Hochblatt; quer = um 90° im Uhrzeigersinn gedreht (der Server sagt es der Vorschau). */
function alsDaten(c) {
  if (c.height >= c.width) return { quer: false, daten: c.toDataURL("image/jpeg", .9) };
  const [d, g] = leinwand(KURZ, LANG);
  g.translate(KURZ, 0); g.rotate(Math.PI / 2); g.drawImage(c, 0, 0);
  const daten = d.toDataURL("image/jpeg", .9);
  d.width = d.height = 1;
  return { quer: true, daten };
}

/** Vorschau mit „Soll ich fragen?“ über der Seite. was: {titel, art, url}, {titel, art: "urkunde", urkunde} oder {titel, art, blatt: async () => A4-Leinwand}. fertig(gefragt) */
export function druckFrage(wo, api, was, fertig) {
  let wahl = 0, blatt = null, laeuft = false, zu = false;
  const platz = el("div", { class: "dr-blatt" }, el("p", { text: "Einen Moment …" })), text = el("p", { class: "dr-text", text: "Dein Blatt wird vorbereitet." });
  const knoepfe = [["🖨️ Mama und Papa fragen", fragen], ["Zurück", () => ende(false)]].map(([t, tun]) => {
    const k = el("button", { type: "button", tabindex: "-1", class: "dr-knopf", text: t }); k.addEventListener("click", tun); return k;
  });
  const box = el("div", { class: "dr-box", role: "dialog" }, platz, el("div", { class: "dr-seite" }, el("h2", { text: "🖨️ Ausdrucken" }), el("b", { class: "dr-titel", text: was.titel }), text, ...knoepfe));
  const zeige = () => knoepfe.forEach((k, i) => k.classList.toggle("gewaehlt", i === wahl));
  function ende(gefragt) { if (zu) return; zu = true; box.remove(); if (blatt) blatt.width = blatt.height = 1; fertig?.(gefragt); }
  async function fragen() {
    if (!blatt || laeuft) return;
    laeuft = true; text.textContent = "Dein Blatt geht an Mama und Papa …";
    try {
      const a = await api.sende("/api/drucken", { titel: was.titel, art: was.art, ...alsDaten(blatt) });
      ton("sieg");
      api.hinweis(a.schon ? "Danach hast du schon gefragt. Mama oder Papa schauen bald nach." : "Mama und Papa wissen Bescheid. Sagen sie ja, kommt dein Blatt aus dem Drucker!", 6000);
      ende(true);
    } catch (f) { laeuft = false; ton("fehler"); text.textContent = "⚠️ " + (f.message || "Das ging gerade nicht."); }
  }
  wo.append(box); zeige();
  (was.blatt ? was.blatt() : was.urkunde ? urkundeBlatt(was.urkunde) : bildBlatt(was.url)).then((c) => {
    if (zu) return;
    blatt = c; platz.replaceChildren(c); platz.classList.toggle("quer", c.width > c.height);
    text.textContent = "So sieht dein Blatt aus. Gedruckt wird, wenn Mama oder Papa ja sagen.";
  }).catch((f) => { if (!zu) { platz.replaceChildren(el("p", { text: "🙈" })); text.textContent = "⚠️ " + f.message; wahl = 1; zeige(); } });
  return {
    taste(t) {
      if (t === "Escape" || t === "Backspace") ende(false);
      else if (/^Arrow/.test(t)) { wahl = 1 - wahl; ton("bewegen"); zeige(); }
      else if (t === "Enter" || t === " ") { if (!wahl) fragen(); else ende(false); }
      return true;
    },
    schliesse: () => ende(false),
  };
}

/** Seite „Was möchtest du ausdrucken?“ in Malen: gemalte Bilder, Bilder aus Tux Paint und Ausmalbilder, darüber die letzten Bitten. */
export function druckAuswahl(inhalt, api, { fertig, hilfe, nachbar }) {
  let kacheln = [], eintraege = [], wahl = 0, frage = null, zu = false;
  const stand = el("div", { class: "dr-stand" }), raster = el("div", { class: "dr-raster" }, el("p", { class: "leise", text: "Einen Moment …" }));
  inhalt.replaceChildren(el("div", { class: "dr-auswahl" }, el("h3", { text: "🖨️ Was möchtest du ausdrucken?" }), stand, raster));
  hilfe.textContent = "Pfeile wählen · OK Vorschau · STOP zurück";
  const markiere = () => { kacheln.forEach((k, i) => k.classList.toggle("gewaehlt", i === wahl)); kacheln[wahl]?.scrollIntoView({ block: "nearest" }); };
  const bitten = () => druckStand(api).then((d) => stand.replaceChildren(...d.bitten.slice(0, 3).map((b) => el("span", {}, el("b", { text: b.titel }), " " + (STAND[b.stand] || "")))));
  const oeffne = () => {
    const e = eintraege[wahl];
    if (e) { ton("ok"); frage = druckFrage(inhalt, api, e, () => { frage = null; bitten(); }); }
  };
  const leer = () => [];
  Promise.all([api.hole("/api/zeichnungen").then((d) => d.zeichnungen).catch(leer), api.hole("/api/drucken/tux").then((d) => d.bilder).catch(leer),
               api.hole("/api/ausmalbilder").then((d) => d.bilder).catch(leer)]).then((listen) => {
    if (zu) return;
    const teile = [];
    [["🎨 Deine Bilder", "malen", "Mein Bild"], ["🐧 Aus Tux Paint", "tuxpaint", "Mein Tux-Paint-Bild"], ["🖍️ Ausmalbilder", "ausmalbild", "Ausmalbild"]].forEach(([titel, art, name], n) => {
      if (!listen[n]?.length) return;
      teile.push(el("h4", { text: titel }), el("div", { class: "dr-reihe" }, ...listen[n].map((b, i) => {
        const e = { art, url: b.url, titel: `${name} ${i + 1}` }, nr = eintraege.push(e) - 1;
        const k = el("button", { type: "button", tabindex: "-1", class: "dr-kachel" }, el("img", { src: b.url, alt: "", loading: "lazy" }));
        k.addEventListener("click", () => { if (!frage) { wahl = nr; markiere(); oeffne(); } });
        kacheln.push(k);
        return k;
      })));
    });
    raster.replaceChildren(...(teile.length ? teile : [el("div", { class: "dr-leer" }, franzi("froh"), el("p", { text: "Mal zuerst ein Bild und speichere es. Dann kannst du es hier ausdrucken." }))]));
    markiere();
  });
  bitten();
  return {
    taste(t) {
      if (frage) return frage.taste(t);
      if (t === "Escape" || t === "Backspace") { fertig(); return true; }
      if (/^Arrow/.test(t)) { if (kacheln.length) { wahl = nachbar(kacheln, wahl, t); markiere(); ton("bewegen"); } return true; }
      if (t === "Enter" || t === " ") oeffne();
      return true;
    },
    schliesse() { zu = true; frage?.schliesse(); },
  };
}
