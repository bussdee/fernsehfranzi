/* FernsehFranzi 10.0 - Zauberstift-Werkstatt: eigene Rätsel bauen, selbst lösen und die Familie knobeln lassen.
 *
 * Links die Teile, rechts das Feld aus 16 × 9 Kästchen. Pfeile und OK setzen ein Teil (noch einmal OK nimmt es weg), Stift und Maus malen die Kästchen direkt.
 * Gespeichert wird im Spielstand des Zauberstifts (S.d.eigene). Erst wer sein Rätsel selbst gelöst hat, bekommt den Haken „geschafft“. */
import { el } from "../gemeinsam.js";
import { waehlbar, zeichen as symbol, knopf, seitenFokus, hilfe } from "../bausteine.js";
import { ton, hafter } from "./kern.js";
import { zeichen, szene, motiveDa } from "./spielgrafik.js";
import { feier, zufall } from "./abenteuer.js";
import { B, H, WELTEN, HELL } from "./zauberstift-welt.js";
import { TINTE, WIRBEL, kasten, stacheln, wirbel, tuer, eis, schalter, tor } from "./zauberstift-bild.js";
import { BREIT, HOCH, K, MAX, TEILE, TINTEN, neuesFeld, zelle, setzen, fehlt, raetselAus, nameFinden, merkbar } from "./zauberstift-bau.js";

const bilder = new Map();
const hintergrund = (name, fertig) => { const b = bilder.get(name); if (b?.complete && b.naturalWidth) return b; if (!b) bilder.set(name, szene(name, fertig)); else b.addEventListener("load", () => fertig(b), { once: true }); return null; };

/** Das ganze Rätsel als Bild (Werkstatt und kleine Vorschau) */
function malen(g, d, fertig = null) {
  const r = raetselAus(d), welt = WELTEN[r.welt], rnd = zufall(17), b = hintergrund(welt.bild, fertig || (() => {}));
  g.clearRect(0, 0, B, H);
  if (b) { const m = Math.max(B / b.width, H / b.height); g.drawImage(b, (B - b.width * m) / 2, H - b.height * m, b.width * m, b.height * m); } else { g.fillStyle = "#9fd4f4"; g.fillRect(0, 0, B, H); }
  for (const s of r.stachel || []) stacheln(g, s, welt);
  r.block.forEach((x, i) => kasten(g, x, welt, rnd, i, () => false));
  for (const e of r.eis || []) eis(g, e);
  for (const t of r.tor || []) tor(g, t, false);
  (r.portal || []).forEach((p) => { wirbel(g, p[0], p[1], WIRBEL[0]); wirbel(g, p[2], p[3], WIRBEL[0]); });
  if (!r.portal) for (let i = 0; i < d.feld.length; i++) if (d.feld[i] === "w") wirbel(g, (i % BREIT) * K + 50, Math.floor(i / BREIT) * K + 50, WIRBEL[0]);
  if (!r.tor?.length) for (let i = 0; i < d.feld.length; i++) if (d.feld[i] === "T") tor(g, [(i % BREIT) * K + 24, Math.floor(i / BREIT) * K, 52, K], false);
  if (r.schalter) schalter(g, r.schalter, false);
  tuer(g, r.ziel, !r.schluessel);
  for (const [x, y] of r.sterne) zeichen(g, "⭐", x, y, 62);
  if (r.schluessel) zeichen(g, "🔑", ...r.schluessel, 66);
  return r;
}
const MOTIVE = "⭐🔑🔒";

/** api, wurzel, S = Spielstand, franzi(g, x, y) malt Franzi, spielen(eigen) startet ein Rätsel, zurueck() führt zur Karte */
export function werkstatt({ api, wurzel, S, franzi, spielen, zurueck, setze }) {
  const liste = () => (Array.isArray(S.d.eigene) ? S.d.eigene : (S.d.eigene = []));
  let karte = null;
  const zu = () => { karte?.zu(); karte = null; };
  const frage = (o) => { zu(); karte = feier(wurzel, { jubel: false, gesicht: "froh", neu: [], ...o }); };
  const ansicht = (taste, ende = () => {}, pruefen = null) => setze({ taste: (t) => { if (karte) { if (t === "Escape" || t === "Backspace") { zu(); return true; } return karte.taste(t); } return taste(t); }, ende() { zu(); ende(); }, pruefen });

  /* ------------------------------------------------------------ Liste */
  function uebersicht(platz = 0) {
    const alle = liste(), karten = alle.map((d, i) => {
      const c = el("canvas", { width: 400, height: 225 }), g = c.getContext("2d"); g.scale(0.25, 0.25);
      const zeichnen = () => { const r = malen(g, d, zeichnen); franzi(g, ...r.start); }; zeichnen(); motiveDa(MOTIVE).then(zeichnen);
      return waehlbar(el("button", { class: "zw-karte" }, c, el("b", { text: d.name }), el("span", { text: d.geloest ? "✔ geschafft" : "noch nicht gelöst" })), () => was(i), { name: d.name });
    });
    const neu = waehlbar(el("button", { class: "zw-karte neu" }, el("i", { text: "🔨" }), el("b", { text: "Neues Rätsel" }), el("span", { text: alle.length ? `${alle.length} von ${MAX}` : "Bau dein erstes!" })), () => {
      if (alle.length >= MAX) { ton("fehler"); api.hinweis("Deine Werkstatt ist voll. Lösch erst ein altes Rätsel."); return; }
      ton("ok"); bauen({ name: nameFinden(), welt: Math.floor(Math.random() * WELTEN.length), feld: neuesFeld(), tinte: TINTEN[1][0] }, -1);
    }, { name: "Neues Rätsel" });
    wurzel.replaceChildren(el("div", { class: "ab-seite zs-karte zw-liste" }, el("header", { class: "ab-kopf" }, el("div", {}, el("h1", { text: "Rätsel-Werkstatt" }), el("p", { text: "Bau eigene Rätsel und lass die anderen knobeln." })), el("div", { class: "ab-marke", text: `${alle.filter((d) => d.geloest).length} geschafft` })),
      el("div", { class: "zw-karten" }, ...karten, neu), hilfe(["OK", "öffnen"], ["STOP", "zurück"])));
    const f = seitenFokus(wurzel, { ton }); f.waehle(karten[platz] || neu);
    ansicht((t) => { if (t === "Escape" || t === "Backspace") { zurueck(); return true; } return f.taste(t); });
  }
  function was(i) {
    const d = liste()[i]; ton("ok");
    frage({ titel: d.name, text: d.geloest ? "Dieses Rätsel hast du schon selbst gelöst." : "Löse es einmal selbst, dann bekommt es einen Haken.", knoepfe: [["Spielen", () => { zu(); los(d, i); }], ["Weiter bauen", () => { zu(); bauen({ ...d }, i); }],
      ["Löschen", () => frage({ titel: "Wirklich löschen?", text: `„${d.name}“ ist dann weg.`, knoepfe: [["Behalten", () => { zu(); }], ["Löschen", () => { zu(); liste().splice(i, 1); S.sichern(); uebersicht(Math.max(0, i - 1)); }]] })]] });
  }
  function los(d, i) {
    spielen({ r: raetselAus(d), klein: "Meine Rätsel", zurueck: () => uebersicht(i), fertig(striche) {
      const erst = !d.geloest; d.geloest = true; d.loesung = merkbar(striche); S.sichern();
      const n = liste().filter((x) => x.geloest).length;
      return { erst, melden: S.melden(n >= 1 && "bau-1", n >= 5 && "bau-5") };
    }, aendern: () => bauen({ ...d }, i) });
  }

  /* ------------------------------------------------------------ Bauen */
  function bauen(d, nr) {
    const hh = hafter(), c = el("canvas", { width: 1280, height: 720 }), o = el("canvas", { width: 1280, height: 720 }), g = c.getContext("2d"), go = o.getContext("2d"); g.scale(0.8, 0.8); go.scale(0.8, 0.8);
    const z = { teil: "#", x: 7, y: 6, feld: false, d, verlauf: [], geaendert: nr < 0, zeiger: null };
    const tasten = {}, feld = el("div", { class: "zs-feld" }, c, o), titel = el("h1", { text: d.name }), satz = el("div", { class: "zs-satz", text: "Teil wählen, Pfeile und OK setzen es. Mit dem Stift kannst du direkt malen." });
    const bild = (t) => { const k = el("canvas", { width: 96, height: 96, class: "zw-teil-bild" }), q = k.getContext("2d"); q.scale(0.75, 0.75); q.translate(14, 14); const w = WELTEN[d.welt];
      if (t === "#") kasten(q, [2, 30, 96, 66], w, zufall(3), 0, () => false); else if (t === "e") { kasten(q, [2, 30, 96, 66], w, zufall(3), 0, () => false); eis(q, [2, 30, 96]); } else if (t === "x") stacheln(q, [4, 44, 92, 46], w); else if (t === "*") zeichen(q, "⭐", 50, 50, 84); else if (t === "k") zeichen(q, "🔑", 50, 50, 84);
      else if (t === "w") { q.translate(8, 2); q.scale(0.78, 0.78); wirbel(q, 54, 60, WIRBEL[0]); } else if (t === "t") schalter(q, [50, 50], false); else if (t === "T") tor(q, [24, 2, 52, 96], false); else if (t === "s") franzi(q, 50, 54); else if (t === "z") { q.translate(8, 4); q.scale(0.72, 0.72); tuer(q, [56, 88], true); }
      else { q.lineCap = "round"; q.lineWidth = 20; q.strokeStyle = TINTE; q.beginPath(); q.moveTo(22, 22); q.lineTo(78, 78); q.moveTo(78, 22); q.lineTo(22, 78); q.stroke(); q.lineWidth = 10; q.strokeStyle = "#ff6a5a"; q.stroke(); }
      return k; };
    const taste = (id, name, sym, tun, klasse = "") => (tasten[id] = waehlbar(el("button", { class: "zs-taste zw-taste " + klasse }, sym, el("span", { text: name })), tun, { name }));
    const em = (t) => el("em", { text: t });
    const teile = TEILE.map(([t, name]) => taste(t, name, bild(t), () => { z.teil = t; markieren(); ton("ok"); insFeld(); }, "zs-stift"));
    const leiste = el("nav", { class: "zs-leiste zw-leiste" }, el("div", { class: "zw-teile" }, ...teile, taste("zurueck", "Zurück", symbol("zurueck"), () => rueckgaengig())),
      el("div", { class: "zw-art" }, taste("welt", "", em("🖼️"), () => { merken(); d.welt = (d.welt + 1) % WELTEN.length; ton("bewegen"); neu(); for (const [t] of TEILE) tasten[t].replaceChild(bild(t), tasten[t].firstChild); }), taste("tinte", "", em("🖍️"), () => { merken(); d.tinte = TINTEN[(TINTEN.findIndex(([n]) => n === d.tinte) + 1) % TINTEN.length][0]; ton("bewegen"); neu(); }),
        taste("name", "Neuer Name", em("🎲"), () => { d.name = nameFinden(); z.geaendert = true; ton("bewegen"); neu(); })),
      el("div", { class: "zw-ende" }, taste("los", "Ausprobieren", symbol("play"), () => probieren(), "zs-los"), taste("fertig", "Speichern", symbol("haken"), () => speichern(), "zw-fertig")));
    wurzel.replaceChildren(el("div", { class: "zs-spiel zw-bau", style: `--bild: url(/bilder/spiele/gemalt/${WELTEN[d.welt].bild}.jpg)` }, el("header", { class: "zs-kopf" }, el("div", {}, el("small", { text: "Rätsel-Werkstatt" }), titel), satz), leiste, feld));
    const fokus = seitenFokus(leiste, { ton });
    const markieren = () => { for (const [t] of TEILE) tasten[t].classList.toggle("an", t === z.teil); };
    const merken = () => { z.verlauf.push({ feld: d.feld, welt: d.welt, tinte: d.tinte }); if (z.verlauf.length > 60) z.verlauf.shift(); z.geaendert = true; };
    function rueckgaengig() { const v = z.verlauf.pop(); if (!v) { ton("fehler"); return; } Object.assign(d, v); ton("bewegen"); neu(); }
    function neu() {
      titel.textContent = d.name; tasten.welt.querySelector("span").textContent = WELTEN[d.welt].name; tasten.tinte.querySelector("span").textContent = `Tinte: ${TINTEN.find(([n]) => n === d.tinte)?.[1] || "normal"}`;
      const r = malen(g, d, neu); franzi(g, ...r.start);
      g.strokeStyle = HELL.includes(d.welt) ? "rgba(60,40,30,.2)" : "rgba(255,255,255,.24)"; g.lineWidth = 2.5; g.beginPath(); for (let x = 1; x < BREIT; x++) { g.moveTo(x * K, 0); g.lineTo(x * K, H); } for (let y = 1; y < HOCH; y++) { g.moveTo(0, y * K); g.lineTo(B, y * K); } g.stroke();
      rahmen();
    }
    function rahmen() {
      go.clearRect(0, 0, B, H); if (!z.feld) return;
      for (const [f, b] of [[TINTE, 16], ["#fff", 8]]) { go.strokeStyle = f; go.lineWidth = b; go.beginPath(); go.roundRect(z.x * K + 5, z.y * K + 5, K - 10, K - 10, 16); go.stroke(); }
    }
    function setze1(x, y, was) { const f = setzen(d.feld, x, y, was); if (f === d.feld) return false; merken(); d.feld = f; d.geloest = false; d.loesung = []; neu(); return true; }
    function insFeld() { z.feld = true; leiste.classList.add("ruht"); rahmen(); }
    function inLeiste(ziel = tasten[z.teil]) { z.feld = false; leiste.classList.remove("ruht"); fokus.waehle(ziel); rahmen(); }
    const ort = (e) => { const b = o.getBoundingClientRect(); return [Math.max(0, Math.min(BREIT - 1, Math.floor((e.clientX - b.left) * BREIT / b.width))), Math.max(0, Math.min(HOCH - 1, Math.floor((e.clientY - b.top) * HOCH / b.height)))]; };
    hh.an(feld, "contextmenu", (e) => { e.preventDefault(); e.stopPropagation(); });
    hh.an(feld, "pointerdown", (e) => { if (karte || !(e.button === 0 || (e.pointerType === "pen" && e.pressure > 0))) return; e.preventDefault(); z.zeiger = e.pointerId; try { feld.setPointerCapture(e.pointerId); } catch (_) { /* nur echte Zeiger */ } [z.x, z.y] = ort(e); insFeld(); z.malt = zelle(d.feld, z.x, z.y) === z.teil && z.teil !== "#" && z.teil !== "e" ? "." : z.teil; ton(setze1(z.x, z.y, z.malt) ? "punkt" : "bewegen"); });
    hh.an(feld, "pointermove", (e) => { if (z.zeiger !== e.pointerId) return; const [x, y] = ort(e); if (x === z.x && y === z.y) return; z.x = x; z.y = y; if ("#ex.T".includes(z.malt) && setze1(x, y, z.malt)) ton("punkt"); else rahmen(); });
    for (const art of ["pointerup", "pointercancel"]) hh.an(feld, art, (e) => { if (z.zeiger === e.pointerId) z.zeiger = null; });

    const ablegen = () => { d.name ||= nameFinden(); if (nr < 0) { liste().push(d); nr = liste().length - 1; } else liste()[nr] = d; z.geaendert = false; S.sichern(); };
    function probieren() { const f = fehlt(d.feld); if (f) { ton("fehler"); satz.textContent = f; return; } ablegen(); los(d, nr); }
    function speichern() { ton("sieg"); ablegen(); api.hinweis("Gespeichert!"); uebersicht(nr); }
    markieren(); fokus.waehle(tasten["#"]); neu(); motiveDa(MOTIVE).then(() => { neu(); for (const t of "*k") tasten[t].replaceChild(bild(t), tasten[t].firstChild); });
    ansicht((t) => {
      if (t === "F18") { rueckgaengig(); return true; }
      if (t === "F19") { z.teil = TEILE[(TEILE.findIndex(([c]) => c === z.teil) + 1) % TEILE.length][0]; markieren(); ton("bewegen"); return true; }
      if (z.feld) {
        const w = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[t];
        if (w) { if (z.x + w[0] < 0) { ton("bewegen"); inLeiste(); return true; } z.x = Math.min(BREIT - 1, z.x + w[0]); z.y = Math.max(0, Math.min(HOCH - 1, z.y + w[1])); rahmen(); return true; }
        if (t === "Enter" || t === " ") { const gleich = zelle(d.feld, z.x, z.y) === z.teil; if (setze1(z.x, z.y, gleich ? "." : z.teil)) ton("punkt"); else { ton("fehler"); if ("sz".includes(zelle(d.feld, z.x, z.y))) satz.textContent = "Start und Tür müssen bleiben. Setz sie einfach woanders hin."; } return true; }
        if (t === "Escape" || t === "Backspace") { inLeiste(); return true; }
        return true;
      }
      if (t === "Escape" || t === "Backspace") {
        if (!z.geaendert) { uebersicht(Math.max(0, nr)); return true; }
        frage({ titel: "Rätsel speichern?", text: `„${d.name}“ wartet dann in deiner Werkstatt.`, knoepfe: [["Speichern", () => { zu(); speichern(); }], ["Weiter bauen", () => zu()], ["Wegwerfen", () => { zu(); uebersicht(Math.max(0, nr)); }]] });
        return true;
      }
      return fokus.taste(t);
    }, () => hh.alles(), { z, d, neu });
  }
  return { uebersicht, bauen };
}
