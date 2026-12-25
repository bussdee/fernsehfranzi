/* FernsehFranzi 9 - Lernort: die zehn Aufgabenarten am Bildschirm. baue(a, u) liefert
 *   knoten    der Antwortbereich, alles Anwählbare trägt data-f (bausteine.js)
 *   start     Knoten, der zuerst gewählt ist
 *   taste(t)  Ziffern und Buchstaben, die zur Aufgabe gehören (true = verbraucht)
 *   zeige(l, antwort)  Lösung einzeichnen; danach ist nichts mehr anwählbar
 * u: antworte(wert), waehle(knoten), ton(art). Ein Knoten mit __taste bekommt seine Pfeile zuerst (Uhr, Zahlenstrahl). */
import { el, stufe } from "../gemeinsam.js";
import { waehlbar, stoss } from "../bausteine.js";
import { uhr, strahl, zahl } from "./lern-bilder.js";

const nurBild = (text) => !/[\p{L}\d]/u.test(text) && /\p{Extended_Pictographic}/u.test(text);
const f = (klasse, text, ok, mehr = {}) => waehlbar(el("button", { class: klasse + (nurBild(text) ? " bildchen" : ""), type: "button", tabindex: "-1", ...mehr }, el("span", { class: "t", text })), ok);
const fertigKnopf = (ok) => f("b-knopf la-fertig", "Fertig", ok);
const leeren = (k, ...neu) => k.replaceChildren(...neu.filter(Boolean));

/* ------------------------------------------------ Auswahl */
function wahl(a, u) {
  const lang = Math.max(...a.antworten.map((x) => x.length)), n = a.antworten.length;
  const knoten = el("div", { class: "la-wahl " + (a.text || lang > 38 ? "w-eins" : lang <= 12 && n <= 4 ? "w-reihe" : "w-zwei"), style: `--n: ${n}` });
  const k = a.antworten.map((x, i) => f("la-antwort", x, () => u.antworte(x), { "data-nr": i + 1 }));
  knoten.append(...k);
  const ziffern = n <= 9 && !a.antworten.every((x) => /^\d+$/.test(x));       /* sind die Antworten selbst Zahlen, wären Zifferntasten missverständlich */
  if (!ziffern) knoten.classList.add("ohne-nr");
  return { knoten, start: k[0],
    taste: (t) => { if (!/^\d$/.test(t)) return false; if (ziffern && k[t - 1]) { u.waehle(k[t - 1]); u.antworte(a.antworten[t - 1]); } return true; },
    zeige: (l, antwort) => a.antworten.forEach((x, i) => k[i].classList.add(x === l ? "gut" : x === antwort ? "falsch" : "blass")) };
}

/* ------------------------------------------------ Zahl eingeben */
function zahlArt(a, u) {
  let wert = "";
  const feld = el("div", { class: "la-feld" }), rest = el("small", { text: a.einheit || "" });
  const zeichne = () => leeren(feld, el("span", { class: wert ? "" : "leer", text: wert ? zahl(wert) : "?" }), a.einheit ? rest : null);
  const dazu = (z) => { if (wert.length < 8) wert = wert === "0" ? z : wert + z; zeichne(); };
  const ok = f("la-taste ok", "Fertig", () => (wert ? u.antworte(Number(wert)) : (stoss(feld, 1, 0), u.ton("anschlag"))));
  const weg = f("la-taste", "⌫", () => { wert = wert.slice(0, -1); zeichne(); }, { "aria-label": "Letzte Ziffer löschen" });
  const taste = (z) => f("la-taste", z, () => { dazu(z); u.ton("bewegen"); });
  const z = [..."123456789"].map(taste);
  zeichne();
  return { knoten: el("div", { class: "la-zahl" }, feld, el("div", { class: "la-block" }, ...z, weg, taste("0"), ok)), start: z[4],
    taste(t) {
      if (/^\d$/.test(t)) { dazu(t); u.waehle(ok); return true; }
      if (t === "Backspace" && wert) { wert = wert.slice(0, -1); zeichne(); return true; }
      return false;
    },
    zeige(l, antwort) {
      feld.classList.add(antwort === l ? "gut" : "falsch");
      if (antwort !== l) leeren(feld, wert ? el("s", { text: zahl(wert) }) : null, el("span", { class: "l", text: zahl(l) }), a.einheit ? rest : null);
    } };
}

/* ------------------------------------------------ Zahlenstrahl: ← → schiebt den Zeiger */
function strahlArt(a, u) {
  let wert = a.von;
  const flaeche = waehlbar(el("div", { class: "la-strahl" }), () => u.antworte(wert));
  const zeichne = (l = null) => leeren(flaeche, strahl(a, wert, l));
  flaeche.__taste = (t) => {
    if (t !== "ArrowLeft" && t !== "ArrowRight") return false;
    const neu = wert + (t === "ArrowRight" ? a.schritt : -a.schritt);
    if (neu < a.von || neu > a.bis) { stoss(flaeche, t === "ArrowRight" ? 1 : -1, 0); u.ton("anschlag"); return true; }
    wert = neu; zeichne(); u.ton("bewegen");
    return true;
  };
  flaeche.addEventListener("click", (e) => {                                   /* Maus: hinspringen statt antworten */
    e.stopImmediatePropagation();
    const r = flaeche.firstChild.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width * 1500 - 60) / 1380;
    wert = Math.min(a.bis, Math.max(a.von, a.von + Math.round(x * (a.bis - a.von) / a.schritt) * a.schritt)); zeichne();
  }, true);
  const fertig = fertigKnopf(() => u.antworte(wert));
  zeichne();
  return { knoten: el("div", { class: "la-spalte" }, flaeche, el("p", { class: "la-tipp", text: "Mit ← und → schiebst du den Zeiger. OK, wenn er richtig steht." }), fertig), start: flaeche,
    taste: () => false, zeige(l, antwort) { if (antwort === null) wert = l; zeichne(l); fertig.style.visibility = "hidden"; } };
}

/* ------------------------------------------------ Uhr stellen: ← → wählt den Zeiger, ↑ ↓ dreht ihn */
function uhrArt(a, u) {
  let h = 12, m = 0, an = "h";
  const blatt = el("div", { class: "la-uhrblatt" });
  const zeichne = () => leeren(blatt, uhr(h, m, an));
  const zeiger = (art, text, dreh) => {
    const k = f("b-knopf la-zeiger", text, () => u.waehle(k.nextElementSibling));
    k.append(el("span", { class: "pfeile", "aria-hidden": "true", text: "▲▼" }));
    k.__taste = (t) => {
      if (t !== "ArrowUp" && t !== "ArrowDown") return false;
      dreh(t === "ArrowUp" ? 1 : -1); zeichne(); u.ton("bewegen");
      return true;
    };
    k.__gewaehlt = () => { an = art; zeichne(); };
    return k;
  };
  const kh = zeiger("h", "Kurzer Zeiger", (d) => { h = (h - 1 + d + 12) % 12 + 1; });
  const km = zeiger("m", "Langer Zeiger", (d) => { m = (m + d * 5 + 60) % 60; });
  const fertig = fertigKnopf(() => u.antworte(`${h}:${String(m).padStart(2, "0")}`));
  fertig.__gewaehlt = () => { an = ""; zeichne(); };
  blatt.addEventListener("click", (e) => {                                     /* Maus: dorthin zeigen, wo geklickt wird */
    const r = blatt.getBoundingClientRect(), w = (Math.atan2(e.clientX - r.left - r.width / 2, r.top + r.height / 2 - e.clientY) * 180 / Math.PI + 360) % 360;
    if (an === "m") m = Math.round(w / 30) % 12 * 5; else h = Math.round(w / 30) || 12;
    zeichne();
  });
  zeichne();
  return { knoten: el("div", { class: "la-uhr" }, blatt, el("div", { class: "la-knoepfe" }, kh, km, fertig)), start: kh, taste: () => false,
    zeige(l) { const [lh, lm] = l.split(":").map(Number); an = ""; h = lh; m = lm; zeichne(); blatt.classList.add("gut"); } };
}

/* ------------------------------------------------ Im Satz finden */
function finden(a, u) {
  const k = a.teile.map((x, i) => f("la-wort", x, () => u.antworte(i)));
  const blank = (x) => x.replace(/^[\s.,;:!?„“»«()–-]+|[\s.,;:!?„“»«()–-]+$/g, "");
  return { knoten: el("div", { class: "la-satz" }, ...k), start: k[0], taste: () => false,
    zeige: (l, antwort) => k.forEach((x, i) => x.classList.add(blank(a.teile[i]) === l ? "gut" : i === antwort ? "falsch" : "blass")) };
}

/* ------------------------------------------------ Reihenfolge und Wörter legen: aus dem Vorrat nach oben holen */
function stapel(a, u, teile, { buchstaben = false, plaetze = teile.length, muster = "" } = {}) {
  const gelegt = [], hoch = !buchstaben && (Math.max(...teile.map((x) => x.length)) > 24 || teile.join("").length > 72);
  const oben = el("div", { class: "la-gelegt" }), unten = el("div", { class: "la-vorrat" }), fertig = fertigKnopf(() => senden());
  const klasse = buchstaben ? "la-stein" : "la-teil";
  const vorrat = teile.map((x, i) => f(klasse, x, () => nimm(i)));
  const senden = () => u.antworte(buchstaben ? gelegt.map((i) => teile[i]).join("") : gelegt.map((i) => teile[i]));
  const voll = () => gelegt.length >= plaetze;
  function zeichne() {
    const felder = [];
    let n = 0;
    for (const z of muster || "_".repeat(plaetze)) {
      if (z === " ") { felder.push(el("i", { class: "luecke" })); continue; }
      const i = gelegt[n], platz = n++;
      felder.push(i === undefined ? el("div", { class: klasse + " leer", text: buchstaben ? "" : hoch ? `${platz + 1}.` : "" }) : f(klasse + " liegt", teile[i], () => zurueck(platz)));
    }
    leeren(oben, ...felder);
    vorrat.forEach((k, i) => { k.style.visibility = gelegt.includes(i) ? "hidden" : ""; k.toggleAttribute("data-f", !gelegt.includes(i)); });
    fertig.style.visibility = voll() ? "" : "hidden"; fertig.toggleAttribute("data-f", voll());
  }
  function nimm(i) {
    if (voll()) return stoss(oben, 1, 0);
    gelegt.push(i); zeichne(); u.ton("bewegen");
    if (voll()) return u.waehle(fertig);
    const frei = vorrat.map((_, j) => j).filter((j) => !gelegt.includes(j));     /* der nächste freie rechts, sonst links */
    return u.waehle(vorrat[frei.find((j) => j > i) ?? frei[frei.length - 1]]);
  }
  function zurueck(platz) { const [i] = gelegt.splice(platz, 1); zeichne(); u.ton("bewegen"); u.waehle(vorrat[i]); }
  leeren(unten, ...vorrat); zeichne();
  return { knoten: el("div", { class: `la-stapel ${buchstaben ? "buchstaben" : ""} ${hoch ? "hoch" : ""}` }, oben, unten, fertig), start: vorrat[0],
    taste(t) {
      if (t === "Backspace" && gelegt.length) { zurueck(gelegt.length - 1); return true; }
      if (!buchstaben || t.length !== 1 || !/\p{L}/u.test(t)) return false;
      const frei = teile.map((x, i) => [x, i]).filter(([, i]) => !gelegt.includes(i));
      const treffer = frei.find(([x]) => x === t) || frei.find(([x]) => x.toLowerCase() === t.toLowerCase());
      if (treffer) nimm(treffer[1]); else { stoss(oben, 1, 0); u.ton("anschlag"); }
      return true;
    },
    zeige(l, antwort) {
      const soll = buchstaben ? [...l] : l, ok = antwort !== null && (buchstaben ? antwort === l.replace(/ /g, "") : l.every((x, i) => x === antwort[i]));
      leeren(oben, ...soll.map((x) => (x === " " ? el("i", { class: "luecke" }) : el("div", { class: klasse + (ok ? " gut" : " l"), text: x }))));
      if (!ok && antwort?.length) leeren(unten, el("p", { class: "la-tipp", text: "Du hattest: " + (buchstaben ? antwort : antwort.join(hoch ? " → " : " ")) })); else leeren(unten);
      fertig.style.visibility = "hidden";
    } };
}

/* ------------------------------------------------ Paare: zum hervorgehobenen Ding links das passende rechts wählen */
function paare(a, u) {
  const n = a.links.length, zu = Array(n).fill(null);
  let an = 0;
  const links = a.links.map((x, i) => f("la-teil links", x, () => { zu[i] = null; an = i; zeichne(); u.waehle(rechts.find((k) => k.hasAttribute("data-f"))); }));
  const platz = a.links.map(() => el("div", { class: "la-teil platz" }));
  const rechts = a.rechts.map((x, j) => f("la-teil", x, () => {
    zu[an] = j; u.ton("bewegen");
    an = zu.indexOf(null); zeichne();
    u.waehle(an < 0 ? fertig : rechts.slice(j).concat(rechts).find((k) => k.hasAttribute("data-f")));
  }));
  const fertig = fertigKnopf(() => u.antworte(zu.map((j, i) => [a.links[i], a.rechts[j]])));
  function zeichne() {
    links.forEach((k, i) => k.classList.toggle("dran", i === an));
    platz.forEach((k, i) => { k.textContent = zu[i] === null ? (i === an ? "?" : "") : a.rechts[zu[i]]; k.classList.toggle("voll", zu[i] !== null); k.classList.toggle("dran", i === an); });
    rechts.forEach((k, j) => { const weg = zu.includes(j); k.style.visibility = weg ? "hidden" : ""; k.toggleAttribute("data-f", !weg); });
    fertig.style.visibility = an < 0 ? "" : "hidden"; fertig.toggleAttribute("data-f", an < 0);
  }
  zeichne();
  return { knoten: el("div", { class: "la-spalte" }, el("div", { class: "la-paare" }, el("div", { class: "la-gitter" }, ...links.flatMap((k, i) => [k, platz[i]])), el("div", { class: "la-vorrat hoch" }, ...rechts)), fertig),
    start: rechts[0], taste: () => false,
    zeige(l) {
      const soll = new Map(l);
      links.forEach((k, i) => { k.classList.remove("dran"); const r = soll.get(a.links[i]), ist = zu[i] === null ? null : a.rechts[zu[i]]; platz[i].textContent = r; platz[i].className = "la-teil platz " + (ist === r ? "gut" : "l"); });
      rechts.forEach((k) => { k.style.visibility = "hidden"; }); fertig.style.visibility = "hidden";
    } };
}

/* ------------------------------------------------ Sortieren: jedes Ding in seinen Korb */
function sortieren(a, u) {
  const wohin = [];
  const ding = el("div", { class: "la-ding" }), rest = el("p", { class: "la-tipp" });
  const inhalt = a.koerbe.map(() => el("div", { class: "drin" }));
  const korb = a.koerbe.map((x, i) => { const k = f("la-korb", x, () => { wohin.push(i); u.ton("bewegen"); zeichne(); }, { "data-nr": i + 1 }); k.append(inhalt[i]); return k; });
  const fertig = fertigKnopf(() => u.antworte([...wohin])), nochmal = f("b-knopf", "Eins zurück", () => { wohin.pop(); zeichne(); u.waehle(korb[0]); });
  const knoepfe = el("div", { class: "la-knoepfe" }, fertig, nochmal);
  function zeichne() {
    const n = wohin.length, da = n < a.dinge.length;
    ding.textContent = da ? a.dinge[n] : "Fertig!"; ding.classList.toggle("alle", !da);
    rest.textContent = da ? `Noch ${a.dinge.length - n}` : "Alles einsortiert";
    inhalt.forEach((k, i) => leeren(k, ...a.dinge.slice(0, n).filter((_, j) => wohin[j] === i).map((x) => el("span", { text: x }))));
    fertig.style.visibility = da ? "hidden" : ""; fertig.toggleAttribute("data-f", !da);
    nochmal.style.visibility = n ? "" : "hidden"; nochmal.toggleAttribute("data-f", n > 0);
    korb.forEach((k) => k.toggleAttribute("data-f", da));
    if (!da) u.waehle(fertig);
  }
  zeichne();
  return { knoten: el("div", { class: "la-spalte sortieren" }, el("div", { class: "la-dran" }, ding, rest), el("div", { class: "la-koerbe", style: `--n: ${korb.length}` }, ...korb), knoepfe), start: korb[0],
    taste: (t) => { if (!/^\d$/.test(t)) return false; if (korb[t - 1]?.hasAttribute("data-f")) { u.waehle(korb[t - 1]); korb[t - 1].__ok(); } return true; },
    zeige(l) {
      inhalt.forEach((k, i) => leeren(k, ...a.dinge.map((x, j) => [x, l[j], wohin[j]]).filter(([, soll]) => soll === i).map(([x, soll, ist]) => el("span", { class: ist === soll ? "gut" : ist === undefined ? "" : "l", text: x }))));
      ding.parentNode.style.display = "none"; knoepfe.style.display = "none";
    } };
}

/* ------------------------------------------------ Tippen: Text abschreiben, die nächste Taste leuchtet */
const TASTEN = ["1234567890ß", "qwertzuiopü", "asdfghjklöä", "yxcvbnm,.-"], UMSCHALT = { "!": "1", '"': "2", "§": "3", "$": "4", "%": "5", "&": "6", "/": "7", "(": "8", ")": "9", "=": "0", "?": "ß", ";": ",", ":": ".", "_": "-" };
const FINGER = { 1: "q a y 1", 2: "w s x 2", 3: "e d c 3", 4: "r f v t g b 4 5", 5: "z h n u j m 6 7", 6: "i k , 8", 7: "o l . 9", 8: "p ö - ü ä 0 ß" };
const FINGERNAME = ["", "kleiner Finger links", "Ringfinger links", "Mittelfinger links", "Zeigefinger links", "Zeigefinger rechts", "Mittelfinger rechts", "Ringfinger rechts", "kleiner Finger rechts"];
function tippen(a, u) {
  const ziel = [...a.vorlage];
  let n = 0, fehler = 0, seit = 0, ende = false;
  const zeichen = ziel.map((z) => el("span", { class: z === " " ? "leer" : "", text: z === " " ? "\u00a0" : z }));
  const wer = el("p", { class: "la-tipp" }), tasten = new Map();
  const reihe = (r) => el("div", {}, ...[...r].map((z) => { const nr = Object.keys(FINGER).find((k) => FINGER[k].split(" ").includes(z)) || 0; const k = el("span", { "data-finger": nr, text: z === "ß" ? z : z.toUpperCase() }); tasten.set(z, k); return k; }));
  const gross = el("span", { class: "breit", text: "Umschalt" }), leer = el("span", { class: "leertaste", text: "Leertaste" });
  const brett = el("div", { class: "la-brett" }, ...TASTEN.map(reihe), el("div", {}, gross, leer));
  function zeichne() {
    zeichen.forEach((k, i) => { k.classList.toggle("fertig", i < n); k.classList.toggle("dran", i === n); });
    brett.querySelectorAll(".dran").forEach((k) => k.classList.remove("dran"));
    const z = ziel[n];
    if (z === undefined) { wer.textContent = ""; return; }
    const grund = UMSCHALT[z] || z.toLowerCase(), k = z === " " ? leer : tasten.get(grund);
    k?.classList.add("dran");
    if (UMSCHALT[z] || z !== z.toLowerCase()) gross.classList.add("dran");
    wer.textContent = z === " " ? "Daumen" : FINGERNAME[k?.dataset.finger || 0] || "";
  }
  zeichne();
  const flaeche = waehlbar(el("div", { class: "la-vorlage" }, ...zeichen), () => {});
  return { knoten: el("div", { class: "la-spalte la-tippen" }, flaeche, brett, wer), start: flaeche, tippt: true,
    taste(t) {
      if (ende || [...t].length !== 1) return false;
      seit ||= performance.now();
      if (t === ziel[n]) { n++; zeichne(); if (n === ziel.length) { ende = true; u.antworte({ text: a.vorlage, fehler }); } }
      else { fehler++; zeichen[n].classList.add("daneben"); if (stufe() !== "aus") stoss(zeichen[n], 1, 0); u.ton("anschlag"); }
      return true;
    },
    zeige() {
      ende = true; brett.querySelectorAll(".dran").forEach((k) => k.classList.remove("dran"));
      wer.textContent = n === ziel.length && seit ? `${Math.round(n / Math.max(1, (performance.now() - seit) / 1000) * 60)} Anschläge pro Minute · ${fehler === 1 ? "1 Fehler" : fehler + " Fehler"}` : "";
    } };
}

export function baue(a, u) {
  switch (a.art) {
    case "zahl": return zahlArt(a, u);
    case "strahl": return strahlArt(a, u);
    case "uhr": return uhrArt(a, u);
    case "finden": return finden(a, u);
    case "ordnen": return stapel(a, u, a.teile);
    case "legen": return stapel(a, u, [...a.buchstaben], { buchstaben: true, plaetze: a.laenge, muster: a.muster });
    case "paare": return paare(a, u);
    case "sortieren": return sortieren(a, u);
    case "tippen": return tippen(a, u);
    default: return wahl(a, u);
  }
}

/** Die Lösung als kurzer Satz, wenn sie nicht schon im Bild steht */
export function loesungText(a, l) {
  if (a.art === "zahl" || a.art === "strahl") return zahl(l) + (a.einheit ? " " + a.einheit : "");
  if (a.art === "uhr") return l + " Uhr";
  return ["wahl", "finden", "legen"].includes(a.art) ? String(l) : "";
}
