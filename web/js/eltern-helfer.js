/* FernsehFranzi 8.0.144 – Bausteine der Eltern-Seite (aus eltern-handy.js ausgelagert, Block 5).
 *
 * Reine Oberflächen-Bausteine ohne Zustand der Seite: Rückmeldung (zeige), verzögertes Speichern (speichere),
 * Knöpfe, Karten, Zeilen, Eingaben, Schalter, Auswahlen, Wochentage. Die Seite (elternHandy) hängt `meldung` in den
 * Baum und reicht ihre Daten (d) nur an die Bereiche weiter, nie hierher.
 */
import { sende, el } from "./gemeinsam.js";

export const TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];

/* ---------------------------------------------------------------- Rückmeldung */
export const meldung = el("div", { class: "eh-meldung", role: "status" });
let meldungTimer = 0;
export function zeige(text, fehler = false) {
  meldung.textContent = text;
  meldung.className = "eh-meldung zeigen" + (fehler ? " fehler" : "");
  clearTimeout(meldungTimer);
  meldungTimer = setTimeout(() => { meldung.className = "eh-meldung"; }, fehler ? 7000 : 1800);
}
export const fehlerText = (e) => e.message + (e.daten?.details ? ": " + e.daten.details.join(" · ") : "");

/* Speichern mit kurzer Verzögerung (beim Tippen nicht bei jedem Buchstaben) */
const wartend = new Map();
export function speichere(schluessel, tun, { sofort = false, feld = null } = {}) {
  clearTimeout(wartend.get(schluessel));
  wartend.set(schluessel, setTimeout(async () => {
    wartend.delete(schluessel);
    try {
      await tun();
      feld?.classList.remove("eh-falsch");
      zeige("Gespeichert ✔");
    } catch (e) {
      feld?.classList.add("eh-falsch");
      zeige(fehlerText(e), true);
    }
  }, sofort ? 0 : 700));
}
export const einstellung = (feld, wert, opt) => speichere("e:" + feld, () => sende("/api/eltern/einstellungen", { einstellungen: { [feld]: wert } }), opt);

export async function aktion(knopfEl, tun, danach = "Erledigt ✔") {
  knopfEl.disabled = true;
  try { await tun(); if (danach) zeige(danach); } catch (e) { zeige(fehlerText(e), true); } finally { knopfEl.disabled = false; }
}

/* ---------------------------------------------------------------- Bausteine */
export const knopf = (text, tun, art = "", danach) => {
  const k = el("button", { class: "eh-knopf " + art, type: "button", text });
  k.addEventListener("click", () => aktion(k, tun, danach));
  return k;
};
/* 8.0.2: Erklärtexte (hilfe) stehen nicht mehr überall im Weg - eine Karte sammelt sie hinter „ⓘ“ in ihrem Kopf */
export const karte = (titel, ...inhalt) => {
  const teile = inhalt.flat().filter(Boolean);
  const texte = teile.filter((x) => x?.classList?.contains("eh-hilfe-block"));
  const rest = teile.filter((x) => !texte.includes(x));
  const info = texte.length ? el("details", { class: "eh-info" }, el("summary", { title: "Erklärung", text: "ⓘ" }),
    ...texte.map((t) => el("p", { class: "eh-hilfe", text: t.textContent }))) : null;
  return el("section", { class: "eh-karte" }, titel || info ? el("div", { class: "eh-karte-kopf" }, titel ? el("h3", { text: titel }) : el("span"), info) : null, ...rest);
};
/* 6.0/8.0.2: als direkter Teil einer Karte wandert der Text hinter „ⓘ“; sonst bleibt er eine kleine Zeile */
export const hilfe = (text) => el("p", { class: "eh-hilfe eh-hilfe-block", text });
/* 4.2: lange Sammlungen nach n Einträgen einklappen („… weitere anzeigen“), sonst werden die Seiten endlos */
export const kurzliste = (elemente, n = 5) => elemente.length <= n + 1 ? elemente : [...elemente.slice(0, n),
  el("details", { class: "eh-mehr" }, el("summary", { text: `${elemente.length - n} weitere anzeigen` }), ...elemente.slice(n))];
export const zeile = (beschriftung, ...rechts) => el("label", { class: "eh-zeile" }, el("span", { text: beschriftung }), el("span", { class: "eh-rechts" }, ...rechts));

export function eingabe(wert, bei, attr = {}) {
  const i = el("input", { value: wert ?? "", ...attr });
  i.addEventListener("input", () => bei(i.value, i));
  return i;
}
export function zahl(wert, min, max, bei) {
  return eingabe(wert, (v, i) => { if (v !== "") bei(+v, i); }, { type: "number", min, max, inputmode: "numeric", class: "eh-zahl" });
}
/** 9.3.2: eigener Preis, leer = der gemeinsame (steht blass im Feld). bei(Zahl oder null, Feld) */
export function preisFeld(eigen, gemeinsam, name, bei) {
  const i = eingabe(eigen, (v, f) => { if (v !== "" || !f.validity.badInput) bei(v === "" ? null : +v, f); }, { type: "number", min: 0, max: 1000, inputmode: "numeric", class: "eh-zahl", placeholder: String(gemeinsam), "aria-label": `Preis für ${name}`, title: "Leer = gemeinsamer Preis" });
  return el("span", { class: "eh-preis" }, i, el("small", { text: "💎" }));
}
export function uhr(wert, bei) { return eingabe(wert, (v, i) => v && bei(v, i), { type: "time", class: "eh-uhr" }); }
export function schalter(an, bei) {
  const c = el("input", { type: "checkbox", class: "eh-schalter", role: "switch" });
  c.checked = Boolean(an);
  c.addEventListener("change", () => bei(c.checked, c));
  return c;
}
export function segment(optionen, wert, bei) {
  const box = el("div", { class: "eh-segment" });
  const knoepfe = optionen.map(([w, t]) => {
    const k = el("button", { type: "button", text: t, class: w === wert ? "an" : "" });
    k.addEventListener("click", () => { knoepfe.forEach((x) => x.classList.toggle("an", x === k)); bei(w); });
    return k;
  });
  box.append(...knoepfe);
  return box;
}
export function auswahl(optionen, wert, bei) {
  const s = el("select", {}, ...optionen.map(([w, t]) => { const o = el("option", { value: w, text: t }); o.selected = w === wert; return o; }));
  s.addEventListener("change", () => bei(s.value, s));
  return s;
}
export function tageWahl(tage, bei) {
  const gewaehlt = new Set(tage && tage.length ? tage : [0, 1, 2, 3, 4, 5, 6]);
  const box = el("div", { class: "eh-tage" });
  TAGE.forEach((t, i) => {
    const k = el("button", { type: "button", text: t, class: gewaehlt.has(i) ? "an" : "" });
    k.addEventListener("click", () => {
      if (gewaehlt.has(i) && gewaehlt.size > 1) gewaehlt.delete(i); else gewaehlt.add(i);
      k.classList.toggle("an", gewaehlt.has(i));
      bei([...gewaehlt].sort());
    });
    box.append(k);
  });
  return box;
}

/* 9.1.1: Lange Seiten haben oben Reiter; zu sehen ist immer nur eine Gruppe. Gebaut werden alle, damit die Suche jede Einstellung findet
 * und direkt dorthin springt (Ereignis „eh-tab“). Die Wahl bleibt, auch wenn die Seite neu gezeichnet wird. */
const tabWahl = new Map();
export const tabMerken = (seite, tab) => { if (tab) tabWahl.set(seite, tab); };
/** gruppen: [[Kürzel, Beschriftung, Karten], …]; leere Gruppen fallen weg */
export function unterseiten(seite, gruppen) {
  const da = gruppen.map(([k, t, karten]) => [k, t, [].concat(karten).filter(Boolean)]).filter((x) => x[2].length);
  if (da.length < 2) return da.flatMap((x) => x[2]);
  const flaechen = da.map(([k, , karten]) => el("div", { class: "eh-tab", "data-tab": k, role: "tabpanel" }, ...karten));
  const knoepfe = da.map(([k, t]) => el("button", { type: "button", role: "tab", "data-tab": k, text: t }));
  const oeffne = (k) => da.forEach(([x], i) => { flaechen[i].hidden = x !== k; knoepfe[i].classList.toggle("an", x === k); knoepfe[i].setAttribute("aria-selected", String(x === k)); });
  const waehle = (k) => {
    oeffne(k); tabWahl.set(seite, k);
    const teile = location.hash.slice(1).split("/");
    if (teile[1] === seite) history.replaceState(null, "", `#${teile[0]}/${seite}/${k}`);
  };
  da.forEach(([k], i) => { knoepfe[i].addEventListener("click", () => waehle(k)); flaechen[i].addEventListener("eh-tab", () => waehle(k)); });
  oeffne(da.some(([k]) => k === tabWahl.get(seite)) ? tabWahl.get(seite) : da[0][0]);
  return [el("div", { class: "eh-tabs", role: "tablist" }, ...knoepfe), ...flaechen];
}

/** 9.0.8: lange Listen nach Anfangsbuchstaben bündeln: [{von: "A", bis: "D", es: [...]}, …], höchstens etwa ``je`` Einträge zusammen */
export function nachBuchstaben(alle, name, je = 18) {
  const nach = new Map(), aus = [];
  for (const e of alle) {
    const z = name(e).normalize("NFD").replace(/^[^\p{L}\p{N}]+/u, "").charAt(0).toUpperCase(), b = /[A-Z]/.test(z) ? z : "#";
    nach.set(b, [...(nach.get(b) || []), e]);
  }
  for (const [b, es] of [...nach].sort(([p], [q]) => (p < q ? -1 : 1))) {
    const letzte = aus[aus.length - 1];
    if (letzte && letzte.es.length + es.length <= je) { letzte.bis = b; letzte.es.push(...es); } else aus.push({ von: b, bis: b, es: [...es] });
  }
  return aus;
}
