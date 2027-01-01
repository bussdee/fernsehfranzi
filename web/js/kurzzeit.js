/* FernsehFranzi 9.3 - Timer für zwischendurch („Pizza in 12 Minuten“).
 * Stellen: oben in der Glocken-Leiste (mitteilungen.js) oder mit der Stimme. Laufende Timer stehen auf der Startseite unten rechts, in Spielen und Filmen
 * erst in der letzten Minute. Klingelt er, liegt die Karte über allem und hält ein laufendes Spiel an. Server: kurzzeit.py, Stand kommt mit dem Status. */
import { el, franzi, sende, protokoll } from "./gemeinsam.js";
import { ton } from "./spiele/kern.js";

for (const href of ["/css/spielgrafik.css", "/css/kurzzeit.css"]) if (!document.querySelector(`link[href="${href}"]`)) document.head.append(el("link", { rel: "stylesheet", href }));     /* spielgrafik: unsere eigenen Bildzeichen */
export const WOFUER = [["timer", "Timer", "⏰"], ["pizza", "Pizza", "🍕"], ["kuchen", "Kuchen", "🧁"], ["tee", "Tee", "🍵"], ["lesen", "Lesen", "📖"], ["ueben", "Üben", "🎸"], ["aufraeumen", "Aufräumen", "🧸"], ["pause", "Pause", "💤"]];
/** 754000 ms → „12:34“ */
export const restText = (ms) => { const s = Math.max(0, Math.ceil(ms / 1000)), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60; return `${h ? h + ":" + String(m).padStart(2, "0") : m}:${String(s % 60).padStart(2, "0")}`; };
const fertigSatz = (t) => ({ Timer: "Der Timer ist abgelaufen!", Pizza: "Die Pizza ist fertig!", Kuchen: "Der Kuchen ist fertig!", Tee: "Der Tee ist fertig!", Lesen: "Die Lesezeit ist um!", "Üben": "Die Übezeit ist um!", "Aufräumen": "Fertig aufgeräumt?", Pause: "Die Pause ist um!" })[t.name] || `${t.name}: Zeit ist um!`;

/** offen(): liegt gerade ein Spiel oder Film über der Startseite? · klingelt(karte|null): start.js gibt ihr die Tasten · oeffnen(): Glocken-Leiste */
export function timerAnzeige({ offen, klingelt, oeffnen }) {
  const band = el("div", { id: "timer-band", role: "status", onclick: oeffnen });
  let liste = [], uhr = 0, karte = null, gezeigt = 0;
  const still = new Set();                                          /* hier schon beendet, der Status hinkt noch nach */
  document.body.append(band);

  function zeichne() {
    const jetzt = Date.now(), da = liste.filter((t) => !still.has(t.nr)), um = da.find((t) => t.ende <= jetzt), laufend = da.filter((t) => t.ende > jetzt);
    const zeigen = laufend.filter((t) => !offen() || t.ende - jetzt < 60500 || jetzt < gezeigt);
    band.hidden = !zeigen.length;
    band.replaceChildren(...zeigen.map((t) => el("span", { class: t.ende - jetzt < 60500 ? "bald" : "" }, el("i", { text: t.symbol }), el("b", { text: restText(t.ende - jetzt) }))));
    if (um && !karte) klingeln(um);
    if (!da.length) { clearInterval(uhr); uhr = 0; }
  }
  function klingeln(t) {
    const laeuten = () => ["punkt", "punkt", "sieg"].forEach((x, i) => setTimeout(() => karte && ton(x, { laut: .3 }), i * 260));
    let wahl = 0;
    const tun = (aktion, mehr = {}) => { still.add(t.nr); if (aktion === "plus") setTimeout(() => still.delete(t.nr), 1500); zu(); sende("/api/kurzzeit", { aktion, nr: t.nr, ...mehr }).then((d) => { still.delete(t.nr); setze(d.liste); }).catch(protokoll("/api/kurzzeit")); ton("ok"); };
    const knoepfe = [["Danke, Franzi!", () => tun("stopp")], ["Noch 5 Minuten", () => tun("plus", { minuten: 5 })]].map(([text, los], i) => el("button", { type: "button", class: "tk-knopf" + (i ? "" : " gewaehlt"), tabindex: "-1", text, onclick: los }));
    const zu = () => { clearInterval(takt); karte.knoten.remove(); karte = null; klingelt(null); zeichne(); };
    const takt = setInterval(laeuten, 3000);
    karte = { knoten: el("div", { id: "timer-karte", role: "alertdialog", "aria-label": "Timer" }, el("div", { class: "tk-karte" }, el("div", { class: "tk-franzi" }, franzi("jubel"), el("i", { text: t.symbol })), el("div", { class: "tk-text" }, el("h2", { text: fertigSatz(t) }), el("div", { class: "tk-knoepfe" }, ...knoepfe)))),
      taste(k) {
        if (k === "Escape" || k === "Backspace" || k === "MediaStop") return tun("stopp");
        if (/^Arrow/.test(k)) { wahl = k === "ArrowLeft" || k === "ArrowUp" ? 0 : 1; knoepfe.forEach((x, i) => x.classList.toggle("gewaehlt", i === wahl)); return ton("bewegen"); }
        if (k === "Enter" || k === " ") knoepfe[wahl].click();
      } };
    document.body.append(karte.knoten);
    klingelt(karte);
    laeuten();
  }
  function setze(neu) {
    if (neu.some((t) => !liste.some((x) => x.nr === t.nr && x.ende === t.ende))) gezeigt = Date.now() + 5000;     /* frisch gestellt: kurz zeigen, auch im Spiel */
    liste = neu;
    if (karte && !neu.length) { /* am Server beendet */ karte.knoten.isConnected && karte.taste("Escape"); }
    if (!uhr && liste.length) uhr = setInterval(zeichne, 500);
    zeichne();
  }
  return { setze };
}

/** Oberer Teil der Glocken-Leiste: laufende Timer und „Timer stellen“. punkt(knoten, [{k, ok}]) macht eine Zeile anwählbar. */
export function timerZeilen({ punkt, knopf, neu, hinweis, z }) {
  const holen = (d) => sende("/api/kurzzeit", d).then((a) => { z.liste = a.liste; ton("ok"); }).catch((f) => { hinweis(f.message, 5000); ton("fehler"); }).then(neu);
  const aus = [], zeile = (klasse, ...k) => el("div", { class: "mz-timer " + klasse }, ...k);
  const mitKnoepfen = (klasse, id, kopf, liste) => { const k = zeile(klasse, ...kopf, el("div", { class: "mz-knoepfe" }, ...liste.map((b) => b.k))); k.dataset.nr = id; return punkt(k, liste); };
  for (const t of z.liste) aus.push(mitKnoepfen("laeuft", "timer-" + t.nr, [el("i", { text: t.symbol }), el("b", { text: t.name }), el("strong", { "data-ende": String(t.ende), text: restText(t.ende - Date.now()) })],
    [knopf("Stopp", () => holen({ aktion: "stopp", nr: t.nr })), knopf("+5 Minuten", () => holen({ aktion: "plus", nr: t.nr, minuten: 5 }))]));
  if (z.liste.length < 3 && !z.auf) aus.push(mitKnoepfen("neu", "timer-neu", [el("i", { text: "⏰" }), el("b", { text: z.liste.length ? "Noch ein Timer" : "Timer stellen" })], [knopf("Stellen", () => { z.auf = true; ton("ok"); neu("timer-wofuer"); })]));
  if (z.auf) {
    const w = WOFUER.map(([id, name, symbol], i) => { const b = knopf(`${symbol} ${name}`, () => { z.wofuer = id; ton("ok"); neu("timer-minuten"); }); if (id === z.wofuer) { b.k.classList.add("an"); b.start = true; } return b; });
    const m = [1, 3, 5, 10, 12, 15, 20, 30, 45, 60].map((n) => { const b = knopf(String(n), () => { z.auf = false; holen({ aktion: "start", wofuer: z.wofuer, minuten: n }); }); if (n === 10) b.start = true; return b; });
    aus.push(mitKnoepfen("wofuer", "timer-wofuer", [el("b", { text: "Wofür?" })], w), mitKnoepfen("minuten", "timer-minuten", [el("b", { text: "Wie viele Minuten?" })], m));
  }
  return aus;
}
/** Zahlen in der offenen Leiste nachzählen */
export const zaehlen = (wo) => { for (const k of wo.querySelectorAll("[data-ende]")) k.textContent = restText(Number(k.dataset.ende) - Date.now()); };
