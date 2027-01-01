/* FernsehFranzi 9.2 - Karten und Regale für den gemeinsamen Shop, „Meine Sachen“ und die Musik-Kachel.
 * Eine Karte: {art, id, name, unter, bild, marke, preis, wunsch}. Bilder laden erst, wenn die Karte zu sehen ist (Pi 3). */
import { el, bild } from "./gemeinsam.js";
import { waehlbar } from "./bausteine.js";

export const SYMBOL = { film: "🎬", serie: "📺", album: "💿", buch: "📖", spiel: "🕹️", paket: "🎁", lied: "🎵", zeit: "⏱️" };
export const viele = (n, eins, mehr) => `${n} ${n === 1 ? eins : mehr}`;
const GRUND = ["#34506e", "#5b3f63", "#3d5a4a", "#6a4636", "#4a4a72", "#6b3b48", "#2f5c62", "#5d5232"];
export const grund = (text) => GRUND[[...String(text)].reduce((s, z) => (s * 31 + z.codePointAt(0)) >>> 0, 7) % GRUND.length];

export function stilLaden(href) {
  if (document.querySelector(`link[href="${href}"]`)) return Promise.resolve();
  return new Promise((ok) => {
    const l = el("link", { rel: "stylesheet", href });
    l.onload = l.onerror = ok;
    document.head.append(l);
  });
}

const sicht = "IntersectionObserver" in window ? new IntersectionObserver((alle) => alle.forEach((x) => {
  if (x.isIntersecting) { sicht.unobserve(x.target); x.target.laden(); }
}), { rootMargin: "20% 10%" }) : null;

/** Titelbild; ohne Bild stehen Symbol und Name auf einer ruhigen Farbe */
export function titelbild(k, gleich = false) {
  const b = el("div", { class: "rg-bild", style: `--grund: ${grund(k.id || k.name)}` }, el("span", { class: "rg-ohne" }, bild(k.symbol || SYMBOL[k.art] || "⭐"), el("b", { text: k.name })));
  if (k.art === "paket") b.classList.add("mit-band"), b.append(el("span", { class: "rg-band", text: k.name }));
  if (k.bilder?.length > 1) {                              /* 9.3.1: Film-Paket, die Titelbilder nebeneinander */
    const stapel = el("div", { class: "rg-stapel n" + k.bilder.length });
    b.laden = () => {
      b.prepend(stapel);
      stapel.append(...k.bilder.map((src) => { const i = el("img", { alt: "", decoding: "async", src }); i.addEventListener("load", () => b.classList.add("da")); i.addEventListener("error", () => { i.style.visibility = "hidden"; }); return i; }));
    };
    if (gleich || !sicht) b.laden(); else sicht.observe(b);
    return b;
  }
  if (!k.bild) return b;
  b.laden = () => {
    const img = el("img", { alt: "", decoding: "async", src: k.bild });
    img.addEventListener("load", () => { b.append(img); b.classList.add("da"); });
  };
  if (gleich || !sicht) b.laden(); else sicht.observe(b);
  return b;
}

/** Karte im Regal. preis: Zahl = Preisschild, null = keins */
export function regalKarte(k, ok, { breit = false } = {}) {
  const schild = k.preis === null || k.preis === undefined ? (k.marke ? el("em", { class: "rg-marke", text: k.marke }) : null)
    : el("em", { class: "rg-preis", text: k.preis ? `${k.ab ? "ab " : ""}💎 ${k.preis}` : "geschenkt" });
  return Object.assign(waehlbar(el("button", { class: `rg-karte rg-${k.art}` + (breit ? " breit" : ""), type: "button", tabindex: "-1", "data-id": k.id },
    titelbild(k), k.wunsch ? el("i", { class: "rg-wunsch" }, bild("💝")) : null, schild), ok, { name: k.name, info: k.unter || "" }), { __karte: k });
}
/** letzte Karte eines Regals */
export const mehrKarte = (text, unter, ok, id = "") => waehlbar(el("button", { class: "rg-karte rg-mehr", type: "button", tabindex: "-1", "data-id": id || null }, el("div", { class: "rg-bild" }, el("span", { class: "rg-ohne" }, el("b", { text }), el("small", { text: unter })))), ok, { name: text, info: unter });

/** Regalbrett mit Überschrift */
export function regal(symbol, name, rechts, karten, id = "") {
  return el("section", { class: "rg-regal", "data-regal": id }, el("div", { class: "rg-kopf" }, el("h2", {}, bild(symbol), " " + name), rechts ? el("span", { text: rechts }) : null),
    el("div", { class: "rg-brett" }, ...karten));
}
