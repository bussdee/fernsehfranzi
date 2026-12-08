/* FernsehFranzi 8.0.53 - zwei kleine Spiele bei Franzi (ohne Sterne, wie die anderen Minispiele bei ihr):
 *   Zähne putzen: sechs Zahn-Bereiche (oben/unten, links/Mitte/rechts). ← → ↑ ↓ wählt den Bereich, OK schrubbt.
 *     Jeder Bereich braucht 8× OK, dann glitzert er. Dazu läuft das Zahnputz-Lied. Höchstens 2 Minuten, STOP beendet.
 *   Schlaflied: Jedes OK spielt den nächsten Ton einer Spieluhr-Melodie; Franzi wird müder, nach 16 Tönen schläft sie.
 * DOM statt Canvas (ruhig für den Pi 3), keine Daueranimation - nur ein Glitzern beim Fertigwerden. */
import { el, franzi } from "../gemeinsam.js";
import { ton, liedSpielen } from "./kern.js";
import { ZEICHNUNG } from "./franzi-daten.js";
import { einsatzHoerer } from "./mikro.js";             /* 8.0.122: Pst-Spiel */

const BEREICHE = [["oben", "links"], ["oben", "mitte"], ["oben", "rechts"], ["unten", "links"], ["unten", "mitte"], ["unten", "rechts"]];
const NOETIG = 8;
const DAUER_MS = 120000;

export function zaehnePutzen(flaeche, fertig) {
  const z = { wahl: 1, putz: BEREICHE.map(() => 0), aus: false, start: performance.now() };
  const zaehne = BEREICHE.map(([reihe, seite]) => el("div", { class: `zp-bereich zp-b-${reihe} zp-b-${seite}` },
    el("span", { class: "zp-zahn", text: "🦷" }), el("span", { class: "zp-zahn", text: "🦷" }), el("i", { class: "zp-balken" }, el("b"))));
  const zeit = el("div", { class: "zp-zeit" });
  const satz = el("div", { class: "zp-satz", text: "Wir putzen zusammen! Wähle eine Stelle und drück OK zum Schrubben." });
  flaeche.append(el("div", { class: "zp-wurzel" },
    el("div", { class: "zp-franzi" }, franzi("jubel", "zp-figur")),
    el("div", { class: "zp-mund" }, el("div", { class: "zp-reihe" }, ...zaehne.slice(0, 3)), el("div", { class: "zp-reihe" }, ...zaehne.slice(3))),
    el("div", { class: "zp-unten" }, satz, zeit)));
  const liedStopp = liedSpielen("zaehne", 0.12);
  const zeige = () => {
    zaehne.forEach((k, i) => {
      k.classList.toggle("gewaehlt", i === z.wahl);
      k.classList.toggle("sauber", z.putz[i] >= NOETIG);
      k.querySelector("b").style.width = `${Math.min(100, z.putz[i] / NOETIG * 100)}%`;
    });
    const rest = Math.max(0, Math.ceil((DAUER_MS - (performance.now() - z.start)) / 1000));
    zeit.textContent = `⏱️ ${Math.floor(rest / 60)}:${String(rest % 60).padStart(2, "0")}`;
  };
  const anteil = () => Math.round(z.putz.reduce((s, p) => s + Math.min(p, NOETIG), 0) / (NOETIG * BEREICHE.length) * 100);
  const ende = () => {
    if (z.aus) return;
    z.aus = true; liedStopp(); clearInterval(uhr);
    fertig({ geputzt: z.putz.some((p) => p > 0), anteil: anteil() });
  };
  const uhr = setInterval(() => { zeige(); if (performance.now() - z.start >= DAUER_MS) ende(); }, 1000);
  zeige();
  return {
    taste(t) {
      if (z.aus) return true;
      const spalte = z.wahl % 3, reihe = Math.floor(z.wahl / 3);
      if (t === "ArrowLeft" || t === "ArrowRight") { z.wahl = reihe * 3 + (spalte + (t === "ArrowLeft" ? 2 : 1)) % 3; ton("bewegen"); zeige(); return true; }
      if (t === "ArrowUp" || t === "ArrowDown") { z.wahl = (1 - reihe) * 3 + spalte; ton("bewegen"); zeige(); return true; }
      if (t === "Enter" || t === " ") {
        if (z.putz[z.wahl] >= NOETIG) { satz.textContent = "Hier ist es schon blitzblank – such eine andere Stelle!"; ton("anschlag"); return true; }
        z.putz[z.wahl]++;
        ton(z.putz[z.wahl] >= NOETIG ? "punkt" : "bewegen");
        if (z.putz[z.wahl] >= NOETIG) satz.textContent = z.putz.every((p) => p >= NOETIG) ? "Alles blitzblank! ✨" : "✨ Sauber! Weiter zur nächsten Stelle.";
        zeige();
        if (z.putz.every((p) => p >= NOETIG)) setTimeout(ende, 1200);
        return true;
      }
      return false;                                         /* STOP: das Zimmer beendet das Spiel (ergebnis) */
    },
    ergebnis: () => ({ geputzt: z.putz.some((p) => p > 0), anteil: anteil() }),
    schliesse() { z.aus = true; liedStopp(); clearInterval(uhr); },
  };
}

/* Schlaflied: eigene, ruhige Spieluhr-Melodie (16 Töne, C-Dur, langsam) */
const MELODIE = [523, 659, 784, 659, 587, 698, 659, 523, 494, 587, 523, 440, 392, 494, 523, 392];
export function schlaflied(flaeche, fertig) {
  const z = { n: 0, aus: false };
  const figur = el("div", { class: "sl-franzi" });
  const balken = el("i", { class: "sl-balken" }, el("b"));
  const satz = el("div", { class: "sl-satz", text: "Sing Franzi in den Schlaf: Drück OK für jeden Ton der Spieluhr." });
  flaeche.append(el("div", { class: "sl-wurzel" }, el("div", { class: "sl-mond", text: "🌙" }), figur, el("div", { class: "sl-unten" }, satz, balken)));
  const zeige = () => {
    const stimmung = z.n >= MELODIE.length ? "schlaf" : z.n >= 10 ? "muede" : "froh";
    figur.replaceChildren(franzi(stimmung, "sl-figur"));
    balken.querySelector("b").style.width = `${z.n / MELODIE.length * 100}%`;
  };
  zeige();
  return {
    taste(t) {
      if (z.aus) return true;
      if (t === "Enter" || t === " ") {
        if (z.n >= MELODIE.length) return true;
        ton("ok", { dauer: 0.6, laut: 0.08, faktor: MELODIE[z.n] / 660 });
        z.n++;
        if (z.n === 6) satz.textContent = "Gääähn … das ist schön …";
        if (z.n === 12) satz.textContent = "Mir fallen gleich die Augen zu …";
        if (z.n >= MELODIE.length) { satz.textContent = "Schlaf gut, Franzi. 💤"; z.aus = true; setTimeout(() => fertig({ geschlafen: true }), 1800); }
        zeige();
        return true;
      }
      return t !== "Escape" && t !== "Backspace" ? true : false;
    },
    ergebnis: () => ({ geschlafen: z.n >= MELODIE.length }),
    schliesse() { z.aus = true; },
  };
}

/* 8.0.110: Doktor spielen - vier ruhige Schritte (DOM, keine Daueranimation). Jeder Schritt: OK drücken, Franzi reagiert.
   Schnupfen: abhören, Fieber messen, Tee, Taschentuch · Bauchweh: abhören, Bauch abtasten, Wärmflasche, Kamillentee. */
const DOKTOR = {
  schnupfen: [["🩺", "Abhören", "Bumm-bumm … das Herz klingt gut!", 3], ["🌡️", "Fieber messen", "37,6 Grad – ein kleines bisschen warm.", 2],
              ["🍵", "Tee mit Honig", "Mmmh, schön warm im Hals.", 2], ["🤧", "Taschentuch", "Hatschi! … Puh, schon viel besser!", 3]],
  bauchweh: [["🩺", "Abhören", "Grummel-grummel … da ist ganz schön was los!", 3], ["🤲", "Bauch abtasten", "Hihi, das kitzelt!", 2],
             ["🫖", "Kamillentee", "Der tut dem Bauch gut.", 2], ["🧸", "Wärmflasche & kuscheln", "Ahhh … so ist's gemütlich.", 3]],
};
export function doktorSpielen(flaeche, art, fertig) {
  const schritte = DOKTOR[art] || DOKTOR.schnupfen;
  const z = { schritt: 0, druck: 0, aus: false };
  const figur = el("div", { class: "dk-franzi" }, franzi("muede", "dk-figur"));
  const liste = el("div", { class: "dk-schritte" }, ...schritte.map(([s, t]) => el("div", { class: "dk-schritt" }, (ZEICHNUNG[s] ? el("img", { class: "dk-symbol", src: `/bilder/dinge/${ZEICHNUNG[s]}.png`, alt: "" }) : el("span", { class: "dk-symbol", text: s })), el("span", { text: t }))));
  const satz = el("div", { class: "dk-satz", text: "Franzi geht's nicht gut. Drück OK – los geht's mit dem ersten Schritt!" });
  const werkzeug = el("div", { class: "dk-werkzeug" });
  flaeche.append(el("div", { class: "dk-wurzel" }, el("div", { class: "dk-links" }, figur, werkzeug), el("div", { class: "dk-rechts" }, el("h3", { text: "🩺 Doktor spielen" }), liste, satz)));
  const zeige = () => {
    [...liste.children].forEach((k, i) => { k.classList.toggle("dran", i === z.schritt); k.classList.toggle("fertig", i < z.schritt); });
    const w = schritte[z.schritt]?.[0] || "💛";            /* 8.0.116: Thermometer/Teekanne gezeichnet */
    werkzeug.replaceChildren(ZEICHNUNG[w] ? el("img", { src: `/bilder/dinge/${ZEICHNUNG[w]}.png`, alt: "" }) : document.createTextNode(w));
  };
  zeige();
  return {
    taste(t) {
      if (z.aus) return true;
      if (t !== "Enter" && t !== " ") return t.startsWith("Arrow");
      const [, , text, noetig] = schritte[z.schritt];
      z.druck++;
      werkzeug.classList.remove("tipp"); void werkzeug.offsetWidth; werkzeug.classList.add("tipp");
      ton(z.druck >= noetig ? "punkt" : "bewegen");
      if (z.druck < noetig) { satz.textContent = "Noch einmal OK …"; return true; }
      satz.textContent = text; z.schritt++; z.druck = 0;
      if (z.schritt >= schritte.length) {
        z.aus = true; zeige();
        figur.replaceChildren(franzi("jubel", "dk-figur"));
        satz.textContent = "Geschafft – Franzi ist wieder gesund! 💛";
        ton("sieg");
        setTimeout(() => fertig({ geschafft: true }), 1600);
      } else zeige();
      return true;
    },
    ergebnis: () => ({ geschafft: z.schritt >= schritte.length }),
    schliesse() { z.aus = true; },
  };
}

/* 8.0.111: Trick-Training - Franzi macht Pfeile vor (← ↑ → ↓), das Kind macht sie nach. Länge wächst mit den gelernten
   Tricks (3 bis 6). Zwei Versuche. DOM, ruhig. */
const PFEILE = { ArrowLeft: "⬅️", ArrowUp: "⬆️", ArrowRight: "➡️", ArrowDown: "⬇️" };
export function trickUeben(flaeche, info, fertig) {
  const n = info?.naechster;
  const laenge = Math.min(6, 3 + (info?.gelernt?.length || 0));
  const z = { folge: [], eingabe: 0, versuch: 1, zeigt: true, aus: false, uhr: null };
  const figur = el("div", { class: "tr-franzi" }, franzi("froh", "tr-figur"));
  const anzeige = el("div", { class: "tr-pfeil" });
  const reihe = el("div", { class: "tr-reihe" });
  const satz = el("div", { class: "tr-satz", text: "Schau genau hin – ich zeige dir die Bewegung!" });
  flaeche.append(el("div", { class: "tr-wurzel" },
    el("div", { class: "tr-links" }, figur, anzeige),
    el("div", { class: "tr-rechts" }, el("h3", { text: n ? `🎪 Trick-Training: ${n.symbol} ${n.name}` : "🎪 Trick-Training" }),
      n ? el("p", { class: "tr-stand", text: `Geübt: ${n.uebung} von ${n.noetig} Tagen` + (info.heute_geuebt ? " · heute schon geübt" : "") }) : null,
      reihe, satz)));
  const neu = () => { z.folge = Array.from({ length: laenge }, () => Object.keys(PFEILE)[Math.floor(Math.random() * 4)]); };
  const zeigeReihe = () => reihe.replaceChildren(...z.folge.map((p, i) => el("span", { class: "tr-feld" + (i < z.eingabe ? " ok" : ""), text: i < z.eingabe ? PFEILE[p] : "?" })));
  function vormachen() {
    z.zeigt = true; z.eingabe = 0; zeigeReihe();
    let i = 0;
    clearInterval(z.uhr);
    z.uhr = setInterval(() => {
      if (i >= z.folge.length) { clearInterval(z.uhr); anzeige.textContent = ""; z.zeigt = false; satz.textContent = "Jetzt du! Drück die Pfeile in der gleichen Reihenfolge."; return; }
      anzeige.textContent = PFEILE[z.folge[i]]; anzeige.classList.remove("an"); void anzeige.offsetWidth; anzeige.classList.add("an");
      ton("bewegen", { faktor: 1 + i * 0.1 }); i++;
    }, 800);
  }
  neu(); vormachen();
  const ende = (geschafft) => { z.aus = true; clearInterval(z.uhr); setTimeout(() => fertig({ geschafft }), 1400); };
  return {
    taste(t) {
      if (z.aus || z.zeigt) return true;
      if (!PFEILE[t]) return t === "Enter" || t === " ";
      if (t === z.folge[z.eingabe]) {
        z.eingabe++; ton("punkt", { faktor: 1 + z.eingabe * 0.08 }); zeigeReihe();
        if (z.eingabe >= z.folge.length) {
          figur.replaceChildren(franzi("jubel", "tr-figur")); figur.classList.add("tr-geschafft");
          satz.textContent = "Super! Genau so geht das! 🌟"; ton("sieg"); ende(true);
        }
      } else if (z.versuch < 2) {
        z.versuch++; ton("fehler"); satz.textContent = "Ups – nochmal! Ich zeige es dir noch einmal."; setTimeout(vormachen, 900);
      } else {
        ton("fehler"); satz.textContent = "Fast! Wir üben einfach weiter."; ende(false);
      }
      return true;
    },
    ergebnis: () => ({ geschafft: false }),
    schliesse() { z.aus = true; clearInterval(z.uhr); },
  };
}

/* 8.0.122: „Pst – Franzi schläft“ (ersetzt den Drachen): Franzi schläft im Bett, das Kind bringt auf Zehenspitzen
   Teddy, Nachtlicht und Decke. → ein Schritt; dreht sich Franzi um („Hm?“): stillhalten. Lärm am Mikro (Pegel) und
   Klatscher (Einsatz im Audio-Faden) lassen sie unruhig werden. DOM, Takt 10×/s – sparsam am Pi 3. Ohne Mikro geht es auch. */
const PST_DINGE = [["🧸", "den Teddy"], ["🌙", "das Nachtlicht"], ["🛏️", "die Decke"]];
const PST_SCHRITTE = 8;
export function pstSpiel(flaeche, mik, fertig) {
  const z = { ding: 0, schritt: 0, tief: 100, umdrehen: 0, naechstes: 30 + Math.random() * 40, aus: false, versuche: 1, hoerer: null };
  const bett = el("img", { class: "pst-bett", src: "/bilder/dinge/moebel-bett-schlaf.png", alt: "" });
  bett.addEventListener("error", () => bett.replaceWith(el("div", { class: "pst-bett pst-ersatz" }, franzi("schlaf", "pst-figur"))), { once: true });
  const zzz = el("div", { class: "pst-zzz", text: "z Z z" });
  const blase = el("div", { class: "pst-blase", hidden: true, text: "Hm …?" });
  const weg = el("div", { class: "pst-weg" });
  const getragen = el("div", { class: "pst-ding" });
  const abgelegt = el("div", { class: "pst-abgelegt" });
  const balken = el("i", { class: "pst-balken" }, el("b"));
  const satz = el("div", { class: "pst-satz" });
  flaeche.append(el("div", { class: "pst-wurzel" },
    el("div", { class: "pst-mond", text: "🌙" }),
    el("div", { class: "pst-bettbox" }, bett, zzz, blase, abgelegt), weg,
    el("div", { class: "pst-unten" }, satz, el("div", { class: "pst-reihe" }, el("span", { text: "😴" }), balken))));
  const sagen = (t) => { satz.textContent = t; };
  const zeigeWeg = () => {
    weg.replaceChildren(...Array.from({ length: PST_SCHRITTE }, (_, i) => el("span", { class: "pst-tapse" + (i < z.schritt ? " da" : ""), text: "🦶" })));
    getragen.textContent = PST_DINGE[z.ding]?.[0] || "";
    weg.children[Math.min(z.schritt, PST_SCHRITTE - 1)]?.append(getragen);
  };
  const zeige = () => {
    balken.firstChild.style.width = `${Math.max(0, z.tief)}%`;
    balken.classList.toggle("unruhig", z.tief < 40);
    zzz.style.transform = `scale(${(0.6 + z.tief / 140).toFixed(2)})`;
    zzz.style.opacity = (0.3 + z.tief / 140).toFixed(2);
    blase.hidden = z.umdrehen <= 0;
    bett.classList.toggle("pst-dreht", z.umdrehen > 0);
  };
  function aufgewacht() {
    z.versuche++; z.schritt = 0; z.tief = 70; z.umdrehen = 0;
    ton("fehler");
    sagen("😳 Franzi hat die Augen aufgemacht … sie schläft gleich wieder ein. Nochmal ganz leise!");
    zeigeWeg(); zeige();
  }
  function stoerung(menge) {
    z.tief -= menge;
    if (z.tief <= 0) aufgewacht();
  }
  sagen(`Bring Franzi ${PST_DINGE[0][1]} – ganz leise! → ein Schritt · wenn sie sich umdreht: stillhalten.`);
  zeigeWeg(); zeige();
  if (mik?.ac && mik.knoten) einsatzHoerer(mik.ac, mik.knoten, { aufEinsatz: () => { if (!z.aus) { stoerung(30); sagen("👏 Huch – das war laut!"); zeige(); } }, mindest: 0.3 })
    .then((h) => { if (z.aus) h?.stopp(); else z.hoerer = h; });
  const uhr = setInterval(() => {
    if (z.aus) return;
    if (mik) { const { laut } = mik.lies(); if (laut > 0.35) stoerung(laut * 6); else z.tief = Math.min(100, z.tief + 0.4); }
    else z.tief = Math.min(100, z.tief + 0.4);
    if (z.umdrehen > 0) z.umdrehen--;
    else if (--z.naechstes <= 0) { z.umdrehen = 20; z.naechstes = 25 + Math.random() * 45; ton("bewegen", { laut: 0.03 }); }
    zeige();
  }, 100);
  function schliesse() { z.aus = true; clearInterval(uhr); z.hoerer?.stopp(); }
  return {
    taste(t) {
      if (z.aus) return true;
      if (t === "ArrowRight" || t === "Enter" || t === " ") {
        if (z.umdrehen > 0) { stoerung(35); if (z.tief > 0) sagen("👁️ Pssst! Wenn sich Franzi umdreht: stillhalten."); zeige(); return true; }
        z.schritt++;
        stoerung(3);                                         /* jeder Schritt knarzt ein bisschen */
        if (z.schritt >= PST_SCHRITTE) {
          abgelegt.append(el("span", { text: PST_DINGE[z.ding][0] }));
          ton("ok", { laut: 0.05 });
          z.ding++; z.schritt = 0;
          if (z.ding >= PST_DINGE.length) {
            z.aus = true; clearInterval(uhr); z.hoerer?.stopp();
            sagen(z.versuche === 1 ? "💤 Geschafft – Franzi hat gar nichts gemerkt! Schlaf schön, Franzi." : `💤 Geschafft – nach ${z.versuche} Versuchen. Schlaf schön, Franzi.`);
            setTimeout(() => fertig({ geschafft: true, versuche: z.versuche }), 2200);
          } else sagen(`Gut gemacht! Jetzt noch ${PST_DINGE[z.ding][1]}.`);
        }
        zeigeWeg(); zeige();
        return true;
      }
      return t !== "Escape" && t !== "Backspace";
    },
    ergebnis: () => ({ geschafft: z.ding >= PST_DINGE.length }),
    schliesse,
  };
}
