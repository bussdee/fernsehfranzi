/* FernsehFranzi 8.0.191, 9.1 - Noten-Bahn: die kommenden Töne früh zeigen und den Takt sehen (Rhythmus, Basslinien, Bühne).
 *
 *   notenBahn({ noten, sichtbar, teilung, takt, schritte, knopf }) → { knoten, starte(jetzt), markiere(i, stufe), meldung(richtung), stopp() }
 *     noten: [{ schlag (Schritt ab 0), saite: "E"|"A"|"D"|"G"|null (null = egal welche), bund, text }]
 *     Vier Saiten-Bahnen (G oben, E unten - wie man auf den Bass schaut). Die Noten wandern von rechts auf das Zupf-Tor links zu.
 *     9.1: Taktstriche wandern mit. Am Tor hat jede Saite einen Knopf: Er bekommt einen Ring, wenn sein Ton gleich kommt, und leuchtet genau
 *     auf dem Schlag. Greift man, steht der Bund darin. Darunter zählen Lampen „1 und 2 und …“ mit. `knopf` (Element) leuchtet auf jedem Ton mit.
 *     jetzt(): aktueller Schritt - aus tonUhr(ac), also passend zu dem, was man HÖRT.
 *   Pi 3: je Bild nur eine Verschiebung (transform am Streifen); Klassen wechseln nur an den Schlägen.
 */
import { el } from "../gemeinsam.js";

export const BAHN_SAITEN = ["G", "D", "A", "E"];         /* oben → unten */
const TREFFER_ANTEIL = 0.16;                              /* Zupf-Tor bei 16 % der Breite */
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
  const raster = el("div", { class: "nb-raster" });
  const streifen = el("div", { class: "nb-streifen" }, raster);
  const bahnen = BAHN_SAITEN.map((s, i) => el("div", { class: "nb-bahn", style: `--i:${i}` }));
  const platten = BAHN_SAITEN.map((s, i) => el("div", { class: `nb-platte s-${s.toLowerCase()}`, style: `--i:${i}`, text: s }));
  const linie = el("div", { class: "nb-linie" }), sagt = el("div", { class: "nb-meldung" });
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
    streifen.append(k);
    return k;
  });
  let laeuft = false, rahmen = 0, breite = 0, letztesX = null, lampe = null, naechste = 0, an = -1, ring = -1, meldeUhr = 0;

  function lege() {
    breite = feld.clientWidth || 1000;
    const proSchritt = breite * (1 - TREFFER_ANTEIL - 0.04) / sichtbar, proSchlag = proSchritt * teilung;
    noten.forEach((n, i) => {
      marken[i].style.left = `${Math.round(n.schlag * proSchritt)}px`;
      marken[i].style.width = `${Math.round(Math.max(56, Math.min(proSchritt - 10, 190)))}px`;
    });
    raster.style.left = `${-Math.round(takt * proSchlag)}px`;                    /* ein Takt Vorzählen gehört dazu */
    raster.style.width = `${Math.round((Math.ceil(laenge / teilung / takt) + 1) * takt * proSchlag) + 4}px`;
    raster.style.setProperty("--s", `${proSchlag}px`);
    raster.style.setProperty("--t", `${takt * proSchlag}px`);
    return proSchritt;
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
      if (voll) { linie.classList.remove("puls"); requestAnimationFrame(() => linie.classList.add("puls")); }
    }
    while (naechste < noten.length && s >= noten[naechste].schlag) {
      zuPlatte(an, "an", false); zuPlatte(ring, "gleich", false); ring = -1;
      an = naechste++; zuPlatte(an, "an", true); knopf?.classList.add("nb-an");
    }
    if (an >= 0 && s > noten[an].schlag + LEUCHTET * teilung) { zuPlatte(an, "an", false); knopf?.classList.remove("nb-an"); an = -1; }
    if (ring < 0 && an < 0 && naechste < noten.length && s >= noten[naechste].schlag - GLEICH * teilung) { ring = naechste; zuPlatte(ring, "gleich", true); }
  }
  return {
    knoten,
    starte(jetzt) {
      laeuft = true;
      let proSchritt = lege();
      const bild = () => {
        if (!laeuft) return;
        if (feld.clientWidth !== breite) proSchritt = lege();
        const s = jetzt(), x = Math.round(breite * TREFFER_ANTEIL - s * proSchritt);
        if (x !== letztesX) { streifen.style.transform = `translateX(${x}px)`; letztesX = x; }
        zeige(s);
        rahmen = requestAnimationFrame(bild);
      };
      bild();
    },
    /** Rückmeldung je Note: "sehr-gut" | "gut" | "fast" | "ton" | "verpasst" … */
    markiere(i, stufe) { if (marken[i]) marken[i].dataset.stufe = stufe; },
    /** 9.1: gleich nach dem Zupfen: "genau" | "frueh" | "spaet" */
    meldung(richtung) {
      clearTimeout(meldeUhr);
      sagt.textContent = MELDUNG[richtung] || ""; sagt.dataset.wie = richtung;
      meldeUhr = setTimeout(() => { sagt.textContent = ""; }, 900);
    },
    stopp() { laeuft = false; cancelAnimationFrame(rahmen); clearTimeout(meldeUhr); knopf?.classList.remove("nb-an"); },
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
