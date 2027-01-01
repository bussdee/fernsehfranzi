/* FernsehFranzi 8.0.191, 9.1 - Noten-Bahn: die kommenden Töne früh zeigen und den Takt sehen (Rhythmus, Basslinien, Bühne).
 *
 *   notenBahn({ noten, sichtbar, teilung, takt, schritte, knopf }) → { knoten, starte(jetzt), markiere(i, stufe), meldung(richtung), stopp() }
 *     noten: [{ schlag (Schritt ab 0), saite: "E"|"A"|"D"|"G"|null (null = egal welche), bund, text }]
 *     Vier Saiten-Bahnen (G oben, E unten - wie man auf den Bass schaut). Die Noten wandern von rechts auf das Zupf-Tor links zu.
 *     9.1: Taktstriche wandern mit. Am Tor hat jede Saite einen Knopf: Er bekommt einen Ring, wenn sein Ton gleich kommt, und leuchtet genau
 *     auf dem Schlag. Greift man, steht der Bund darin. Darunter zählen Lampen „1 und 2 und …“ mit. `knopf` (Element) leuchtet auf jedem Ton mit.
 *     jetzt(): aktueller Schritt - aus tonUhr(ac), also passend zu dem, was man HÖRT.
 *   9.3, Pi 3: Den Streifen schiebt der Grafikteil des Browsers selbst (eine gleichmäßige Animation über die ganze Linie). Er ruckelt auch dann
 *     nicht, wenn das Programm gerade rechnet. Nach der Ton-Uhr wird nur nachgestellt, wenn beide mehr als NACHSTELLEN_MS auseinander sind.
 *     Im Baum hängen nur die Noten, die gleich dran sind (Stücke von einer Bildbreite); Klassen wechseln nur an den Schlägen.
 */
import { el } from "../gemeinsam.js";

export const BAHN_SAITEN = ["G", "D", "A", "E"];         /* oben → unten */
const TREFFER_ANTEIL = 0.16;                              /* Zupf-Tor bei 16 % der Breite */
const NACHSTELLEN_MS = 14, TAKT_MS = [12, 120];              /* so genau folgt der Streifen dem Ton; so oft sieht das Programm nach */
const LEUCHTET = 0.3, GLEICH = 0.9;                       /* Schläge: so lange leuchtet ein Knopf, so früh kommt der Ring */
const MELDUNG = { genau: "Genau! ✨", frueh: "◀ zu früh", spaet: "zu spät ▶" };

/** Uhr dessen, was gerade aus dem Lautsprecher kommt (Sekunden wie ac.currentTime). currentTime springt in Stufen (auf dem Pi 20-40 ms);
    hier läuft sie glatt mit performance.now() und zieht die bekannte Verzögerung der Ausgabe ab. So leuchtet es, wenn es klickt. */
export function tonUhr(ac, jetztMs = () => performance.now()) {
  let versatz = null;
  return () => {
    const p = jetztMs() / 1000, neu = ac.currentTime - p;
    if (versatz === null || Math.abs(neu - versatz) > 0.15) versatz = neu;       /* Start oder Aussetzer */
    else versatz = Math.max(neu, versatz - 0.00002);                             /* die jüngste Stufe ist die genaueste */
    return p + versatz - (ac.outputLatency || 0);
  };
}

export function notenBahn({ noten, sichtbar = 6, teilung = 1, takt = 4, schritte = 0, knopf = null }) {
  const laenge = Math.max(schritte, ...noten.map((n) => n.schlag + 1), 1);
  const streifen = el("div", { class: "nb-streifen" });
  const bahnen = BAHN_SAITEN.map((s, i) => el("div", { class: "nb-bahn", style: `--i:${i}` }));
  const platten = BAHN_SAITEN.map((s, i) => el("div", { class: `nb-platte s-${s.toLowerCase()}`, style: `--i:${i}`, text: s }));
  const puls = el("i", { class: "nb-puls" }), linie = el("div", { class: "nb-linie" }, puls), sagt = el("div", { class: "nb-meldung" });
  const feld = el("div", { class: "nb-feld" }, ...bahnen, linie, streifen, ...platten, sagt);
  const lampen = [];
  for (let i = 0; i < takt; i++) {
    lampen.push(el("span", { class: "nb-lampe", text: String(i + 1) }));
    if (teilung > 1) lampen.push(el("span", { class: "nb-lampe und", text: "und" }));
  }
  const knoten = el("div", { class: "nb-ganz" }, feld, el("div", { class: "nb-lampen" }, ...lampen));
  const marken = noten.map((n) => {
    const reihe = n.saite ? BAHN_SAITEN.indexOf(n.saite) : -1;
    const k = el("div", { class: "nb-note" + (reihe < 0 ? " alle" : ` s-${n.saite.toLowerCase()}`), style: reihe < 0 ? "" : `--i:${reihe}`,
      text: n.text ?? (n.bund ? String(n.bund) : n.saite || "") });
    return k;
  });
  let laeuft = false, uhr = 0, breite = 0, fahrt = null, stuecke = [], proStueck = 1, lampe = null, naechste = 0, an = -1, ring = -1, meldeUhr = 0;

  /* Stücke von einer Bildbreite: Taktstriche und Noten. Nur die sichtbaren und das nächste hängen im Baum - ein langer Song wäre sonst
     ein Bild von über 100 000 Punkten Breite, das der Pi 3 im Speicher halten müsste. */
  function lege() {
    breite = feld.clientWidth || 1000;
    const proSchritt = breite * (1 - TREFFER_ANTEIL - 0.04) / sichtbar, vor = takt * teilung;      /* ein Takt Vorzählen gehört dazu */
    proStueck = sichtbar;
    stuecke = Array.from({ length: Math.ceil((laenge + vor) / proStueck) + 1 }, () => []);
    const stueck = (schritt) => stuecke[Math.floor((schritt + vor) / proStueck)];
    for (let i = -takt; i <= Math.ceil(laenge / teilung); i++) {
      stueck(i * teilung)?.push(el("div", { class: "nb-strich" + (i % takt ? "" : " eins"), style: `left:${Math.round(i * teilung * proSchritt)}px` }));
    }
    noten.forEach((n, i) => {
      marken[i].style.left = `${Math.round(n.schlag * proSchritt)}px`;
      marken[i].style.width = `${Math.round(Math.max(56, Math.min(proSchritt - 10, 190)))}px`;
      stueck(n.schlag).push(marken[i]);
    });
    streifen.replaceChildren();
    return proSchritt;
  }
  function haengeEin(s) {
    const dran = Math.max(0, Math.floor((s + takt * teilung) / proStueck));
    stuecke.forEach((teile, i) => {
      const soll = i >= dran - 1 && i <= dran + 2;
      if (soll === Boolean(teile.da)) return;
      teile.da = soll;
      if (soll) streifen.append(...teile); else teile.forEach((k) => k.remove());
    });
  }
  const zuPlatte = (i, klasse, w) => {
    if (i < 0 || !noten[i]) return;
    platten.forEach((k, r) => { if (noten[i].saite && BAHN_SAITEN[r] !== noten[i].saite) return;
      k.classList.toggle(klasse, w);
      k.textContent = w && noten[i].bund ? String(noten[i].bund) : BAHN_SAITEN[r];          /* gegriffen: der Knopf nennt den Bund */
    });
  };
  function zeige(s) {
    /* Zähllampen: schon beim Vorzählen, bis zum letzten Schlag */
    const halb = teilung > 1 ? 2 : 1, n = Math.floor(s / teilung * halb + 0.02), neu = n >= -takt * halb && s < laenge ? n : null;
    if (neu !== lampe) {
      lampe = neu;
      const dran = neu === null ? -1 : ((neu % (takt * halb)) + takt * halb) % (takt * halb);
      lampen.forEach((k, i) => k.classList.toggle("an", i === dran));
      const voll = neu !== null && neu % halb === 0;
      linie.classList.toggle("schlag", voll);
      if (voll) puls?.animate?.([{ opacity: 0.6 }, { opacity: 0 }], { duration: 300, easing: "ease-out" });
    }
    while (naechste < noten.length && s >= noten[naechste].schlag) {
      zuPlatte(an, "an", false); zuPlatte(ring, "gleich", false); ring = -1;
      an = naechste++; zuPlatte(an, "an", true); knopf?.classList.add("nb-an");
    }
    if (an >= 0 && s > noten[an].schlag + LEUCHTET * teilung) { zuPlatte(an, "an", false); knopf?.classList.remove("nb-an"); an = -1; }
    if (ring < 0 && an < 0 && naechste < noten.length && s >= noten[naechste].schlag - GLEICH * teilung) { ring = naechste; zuPlatte(ring, "gleich", true); }
  }
  /** Wann (in Schritten) ändert sich als Nächstes etwas? So oft muss das Programm nachsehen - nicht bei jedem Bild. */
  function naechstesMal(s) {
    const halb = teilung > 1 ? 2 : 1, je = teilung / halb;
    const mal = [(Math.floor(s / je + 0.02) + 1) * je];
    if (naechste < noten.length) mal.push(noten[naechste].schlag, noten[naechste].schlag - GLEICH * teilung);
    if (an >= 0) mal.push(noten[an].schlag + LEUCHTET * teilung);
    return Math.min(...mal.filter((x) => x > s));
  }
  return {
    knoten,
    /** jetzt() = aktueller Schritt; schrittMs = Dauer eines Schritts */
    starte(jetzt, schrittMs) {
      laeuft = true;
      let proSchritt = lege(), stueck = null;
      const vorn = -takt * teilung * 3, hinten = laenge + sichtbar;                    /* Strecke der Animation in Schritten */
      const x = (s) => `translate3d(${breite * TREFFER_ANTEIL - s * proSchritt}px,0,0)`;
      const fahre = () => {
        fahrt?.cancel();
        fahrt = streifen.animate([{ transform: x(vorn) }, { transform: x(hinten) }], { duration: (hinten - vorn) * schrittMs, easing: "linear", fill: "both" });
      };
      fahre();
      let gestellt = false;
      const schau = () => {
        if (!laeuft) return;
        if (feld.clientWidth !== breite) { proSchritt = lege(); stueck = null; fahre(); gestellt = false; }
        const s = jetzt(), soll = Math.max(0, (s - vorn) * schrittMs), ab = soll - (Number(fahrt.currentTime) || 0);
        if (!gestellt || Math.abs(ab) > NACHSTELLEN_MS) { fahrt.currentTime = soll; gestellt = true; }
        const dran = Math.max(0, Math.floor((s + takt * teilung) / proStueck));
        if (dran !== stueck) { stueck = dran; haengeEin(s); }
        zeige(s);
        uhr = setTimeout(schau, Math.max(TAKT_MS[0], Math.min(TAKT_MS[1], (naechstesMal(s) - s) * schrittMs + 1)));
      };
      schau();
    },
    /** Rückmeldung je Note: "sehr-gut" | "gut" | "fast" | "ton" | "verpasst" … */
    markiere(i, stufe) { if (marken[i]) marken[i].dataset.stufe = stufe; },
    /** 9.1: gleich nach dem Zupfen: "genau" | "frueh" | "spaet" */
    meldung(richtung) {
      clearTimeout(meldeUhr);
      sagt.textContent = MELDUNG[richtung] || ""; sagt.dataset.wie = richtung;
      meldeUhr = setTimeout(() => { sagt.textContent = ""; }, 900);
    },
    stopp() { laeuft = false; clearTimeout(uhr); clearTimeout(meldeUhr); fahrt?.pause(); knopf?.classList.remove("nb-an"); },
  };
}

/** Rhythmus-/Linien-Mission → Noten für die Bahn (Pausen fallen weg; Index = Schlag im Muster). */
export function notenAusMuster(muster, toene, ziel, griff) {
  const aus = [];
  [...muster].forEach((z, i) => {
    if (z !== "x") return;
    const ton = toene ? toene[i] : ziel;
    const g = ton && ton !== "*" ? griff(ton, i) : null;                 /* 8.0.203: i = Schritt (eigener Griff) */
    aus.push({ schlag: i, index: i, saite: g ? g.saite : null, bund: g ? g.bund : 0,
               text: toene ? ton : g ? g.saite : "" });
  });
  return aus;
}
