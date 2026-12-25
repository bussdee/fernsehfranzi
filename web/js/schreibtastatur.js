/* FernsehFranzi 9 (P18) - Schreiben am Fernseher: Bildschirmtastatur, echte Tastatur und Diktat für ein Textfeld.
 *
 * Fernbedienung und Joypad wählen Tasten auf dem Bildschirm (Pfeile, OK). Wer eine echte Tastatur hat, tippt einfach los: Dann gehört
 * Enter dem Text, bis wieder ein Pfeil kommt. Die Pfeile bewegen immer die Auswahl; die Schreibmarke wandert mit den Tasten ◀ ▶.
 * Rückgabe: { knoten, taste(t) -> bool, diktieren() }. Das Feld selbst zeichnet, wer es benutzt (geaendert(text, marke)). */
import { el } from "./gemeinsam.js";
import { zuhoeren } from "./sprache.js";

const BUCHSTABEN = ["1234567890ß", "qwertzuiopü", "asdfghjklöä", "yxcvbnm,."];
const LACHEN = ["😀", "😂", "😊", "😎", "🤩", "😢", "😴", "🤔", "👍", "👋", "🤗", "❤️", "💛", "⭐", "🎉", "🎂", "🎸", "🎮", "⚽", "🐶", "🐱", "🦄", "🌈", "☀️", "❄️", "🎄", "🍕", "🍦", "🚀", "🏠", "🎁", "📚", "🎨"];
const t = (art, text, breite = 1, wert = "") => ({ art, text, breite, wert });
const UNTEN = {
  text: (m) => [...(m ? [t("mikro", "🎤 Sprechen", 2.4)] : []), t("lachen", "😀"), t("zeichen", "!", 1, "!"), t("zeichen", "?", 1, "?"), t("zeichen", "Leer", m ? 2.6 : 5, " "), t("links", "◀"), t("rechts", "▶"), t("zeile", "Zeile", 1.3), t("fertig", "Fertig", 2)],
  zeile: (m) => [...(m ? [t("mikro", "🎤 Sprechen", 2.4)] : []), t("zeichen", "!", 1, "!"), t("zeichen", "?", 1, "?"), t("zeichen", "Leer", m ? 3.6 : 6, " "), t("links", "◀"), t("rechts", "▶"), t("fertig", "Fertig", 2)],
  adresse: () => [t("zeichen", "@", 1.4, "@"), t("zeichen", ".", 1, "."), t("zeichen", "-", 1, "-"), t("zeichen", "_", 1, "_"), t("zeichen", ".de", 1.5, ".de"), t("zeichen", ".com", 1.6, ".com"), t("links", "◀"), t("rechts", "▶"), t("fertig", "Fertig", 2)],
};
/** Gesprochene Satzzeichen („Komma“, „Fragezeichen“) und große Satzanfänge */
export function diktatText(roh, davor) {
  let s = ` ${roh} `.replace(/ (komma|punkt|fragezeichen|ausrufezeichen)(?= )/g, (_, w) => ({ komma: ",", punkt: ".", fragezeichen: "?", ausrufezeichen: "!" })[w]).trim();
  const anfang = !davor.trim() || /[.!?\n]\s*$/.test(davor);
  s = s.replace(/([.!?]\s+)(\p{L})/gu, (_, a, b) => a + b.toUpperCase());
  if (anfang) s = s.charAt(0).toUpperCase() + s.slice(1);
  return (davor && !/\s$/.test(davor) && !/^[,.?!]/.test(s) ? " " : "") + s;
}

export function schreibtastatur({ text = "", art = "text", max = 1500, mikro = false, ton = () => {}, geaendert, fertig, voll = () => {} }) {
  let marke = text.length, zeile = 1, spalte = 0, gross = false, lachen = false, tippt = false, horcht = false;
  const knoten = el("div", { class: "pf-tasten", role: "group", "aria-label": "Tastatur" });
  let reihen = [];
  const automatisch = () => art !== "adresse" && (!text.slice(0, marke).trim() || /[.!?\n]\s*$/.test(text.slice(0, marke)));
  const istGross = () => art !== "adresse" && (gross || automatisch());
  function bauen() {
    const mitte = lachen ? [0, 11, 22].map((i) => LACHEN.slice(i, i + 11)) : BUCHSTABEN.slice(0, 3).map((r) => [...r]);
    reihen = mitte.map((r) => r.map((b) => t("zeichen", b, 1, b)));
    reihen.push([t("umschalt", "Aa"), ...[...BUCHSTABEN[3]].map((b) => t("zeichen", b, 1, b)), t("weg", "⌫")], UNTEN[art](mikro));
    knoten.replaceChildren(...reihen.map((r, i) => el("div", { class: "pf-reihe" }, ...r.map((k, j) => {
      k.knoten = el("span", { class: `pf-taste pf-${k.art}`, style: `flex-grow: ${k.breite}`, text: k.text });
      k.knoten.addEventListener("click", () => { zeile = i; spalte = j; tippt = false; druecken(); zeigen(); });
      return k.knoten;
    }))));
    zeigen();
  }
  function zeigen() {
    const g = istGross();
    knoten.classList.toggle("tippt", tippt);
    reihen.forEach((r, i) => r.forEach((k, j) => {
      k.knoten.classList.toggle("gewaehlt", !tippt && i === zeile && j === spalte);
      if (k.art === "umschalt") k.knoten.classList.toggle("an", g);
      if (k.art === "zeichen" && /^\p{L}$/u.test(k.wert) && k.wert !== "ß") k.knoten.textContent = g ? k.wert.toUpperCase() : k.wert;
      if (k.art === "lachen") k.knoten.textContent = lachen ? "abc" : "😀";
    }));
  }
  const melden = () => { geaendert(text, marke); zeigen(); };
  function hinein(s) {
    const platz = max - text.length;
    if (platz <= 0 || s.length > platz) { s = platz > 0 && s.length > 3 ? s.slice(0, platz) : ""; voll(max); ton("fehler"); }
    if (!s) return;
    text = text.slice(0, marke) + s + text.slice(marke);
    marke += s.length;
    gross = false;
    melden();
  }
  function weg() {
    const vorn = [...text.slice(0, marke)];
    if (!vorn.length) return ton("anschlag");
    vorn.pop();
    const neu = vorn.join("").replace(/\u200d$/, "");
    text = neu + text.slice(marke);
    marke = neu.length;
    melden();
  }
  function wandern(d) {
    const z = d < 0 ? [...text.slice(0, marke)].at(-1) : [...text.slice(marke)][0];
    if (!z) return ton("anschlag");
    marke += d * z.length;
    melden();
  }
  async function diktieren() {
    if (horcht || !mikro) return;
    horcht = true; knoten.classList.add("horcht");
    try {
      const d = await zuhoeren("diktat", { frage: "Sprich jetzt. Sag auch „Komma“ und „Punkt“." });
      if (d?.text && knoten.isConnected) hinein(diktatText(d.text, text.slice(0, marke)));
    } finally { horcht = false; knoten.classList.remove("horcht"); }
  }
  function druecken() {
    const k = reihen[zeile][spalte];
    if (k.art === "zeichen") hinein(istGross() && k.wert.length === 1 && k.wert !== "ß" ? k.wert.toUpperCase() : k.wert);
    else if (k.art === "weg") weg();
    else if (k.art === "zeile") hinein("\n");
    else if (k.art === "umschalt") { gross = !gross; zeigen(); }
    else if (k.art === "lachen") { lachen = !lachen; bauen(); }
    else if (k.art === "links") wandern(-1);
    else if (k.art === "rechts") wandern(1);
    else if (k.art === "mikro") diktieren();
    else if (k.art === "fertig") return fertig();
    ton("bewegen", { laut: 0.2 });
  }
  function pfeil(k) {
    if (tippt) { tippt = false; zeigen(); return; }
    const alt = reihen[zeile];
    if (k === "ArrowLeft") spalte = (spalte + alt.length - 1) % alt.length;
    else if (k === "ArrowRight") spalte = (spalte + 1) % alt.length;
    else {                                          /* nach oben und unten zählt, was wirklich darüber oder darunter steht */
      const neu = zeile + (k === "ArrowUp" ? -1 : 1);
      if (neu < 0 || neu >= reihen.length) return ton("anschlag");
      const a = alt[spalte].knoten.getBoundingClientRect(), x = (a.left + a.right) / 2;
      zeile = neu;
      const abstand = (kn) => { const r = kn.getBoundingClientRect(); return x < r.left ? r.left - x : x > r.right ? x - r.right : 0; };
      spalte = reihen[neu].reduce((best, z, i) => (abstand(z.knoten) < abstand(reihen[neu][best].knoten) ? i : best), 0);
    }
    ton("bewegen");
    zeigen();
  }
  bauen();
  return {
    knoten, diktieren,
    taste(k) {
      if (/^Arrow/.test(k)) { pfeil(k); return true; }
      if (k === "Escape") { fertig(); return true; }
      if (k === "Backspace") { tippt = true; weg(); return true; }
      if (k === "Enter") {
        if (!tippt) { druecken(); return true; }
        if (art === "text") hinein("\n"); else fertig();
        return true;
      }
      if ([...k].length === 1 && k >= " ") { if (k !== " ") tippt = true; if (art !== "adresse" || k !== " ") hinein(k); return true; }
      return true;
    },
  };
}
