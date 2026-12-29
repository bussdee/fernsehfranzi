/* FernsehFranzi 8.0.53 - kleine Spiele bei Franzi (ohne Sterne, wie die anderen Minispiele bei ihr; Zähne putzen: zaehneputzen.js):
 *   Schlaflied: Jedes OK spielt den nächsten Ton einer Spieluhr-Melodie; Franzi wird müder, nach 16 Tönen schläft sie.
 * DOM statt Canvas (ruhig für den Pi 3), keine Daueranimation - nur ein Glitzern beim Fertigwerden. */
import { el, franzi, franziTraegt } from "../gemeinsam.js";
import { ton, liedSpielen, hafter } from "./kern.js";
import { ZEICHNUNG } from "./franzi-daten.js";
import { gemalt } from "./spielgrafik.js";              /* v9 P19: gezeichnete Motive und Szenen */
import { einsatzHoerer } from "./mikro.js";             /* 8.0.122: Pst-Spiel */

/* Schlaflied: eigene, ruhige Spieluhr-Melodie (16 Töne, C-Dur, langsam) */
const MELODIE = [523, 659, 784, 659, 587, 698, 659, 523, 494, 587, 523, 440, 392, 494, 523, 392];
export function schlaflied(flaeche, fertig) {
  gemalt(flaeche, "pflege");
  const haft = hafter();                                     /* 8.0.145: Zeitgeber/Takte/Tasten beim Schließen abbauen */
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
        if (z.n >= MELODIE.length) { satz.textContent = "Schlaf gut, Franzi. 💤"; z.aus = true; haft.spaeter(() => fertig({ geschlafen: true }), 1800); }
        zeige();
        return true;
      }
      return t !== "Escape" && t !== "Backspace" ? true : false;
    },
    ergebnis: () => ({ geschlafen: z.n >= MELODIE.length }),
    schliesse() { haft.alles(); z.aus = true; },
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
  gemalt(flaeche, "pflege");
  const haft = hafter();                                     /* 8.0.145: Zeitgeber/Takte/Tasten beim Schließen abbauen */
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
        haft.spaeter(() => fertig({ geschafft: true }), 1600);
      } else zeige();
      return true;
    },
    ergebnis: () => ({ geschafft: z.schritt >= schritte.length }),
    schliesse() { haft.alles(); z.aus = true; },
  };
}

/* 8.0.111: Trick-Training - Franzi macht Pfeile vor (← ↑ → ↓), das Kind macht sie nach. Länge wächst mit den gelernten
   Tricks (3 bis 6). Zwei Versuche. DOM, ruhig. */
const PFEILE = { ArrowLeft: "⬅️", ArrowUp: "⬆️", ArrowRight: "➡️", ArrowDown: "⬇️" };
export function trickUeben(flaeche, info, fertig) {
  gemalt(flaeche, "pflege");
  const haft = hafter();                                     /* 8.0.145: Zeitgeber/Takte/Tasten beim Schließen abbauen */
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
  /* 9.1: gewachsen macht Franzi jeden Pfeil mit Armen und Beinen vor (klein bleibt es beim Pfeil) */
  const ZEIGT = { ArrowLeft: "links", ArrowRight: "rechts", ArrowUp: "hoch", ArrowDown: "runter" };
  const zeigFigur = (pfeil = "") => figur.replaceChildren(franzi("froh", "tr-figur", { ...franziTraegt(), haltung: ZEIGT[pfeil] || "" }));
  function vormachen() {
    z.zeigt = true; z.eingabe = 0; zeigeReihe();
    let i = 0;
    z.uhr?.();
    z.uhr = haft.intervall(() => {
      if (i >= z.folge.length) { z.uhr?.(); zeigFigur(); anzeige.textContent = ""; z.zeigt = false; satz.textContent = "Jetzt du! Drück die Pfeile in der gleichen Reihenfolge."; return; }
      zeigFigur(z.folge[i]); anzeige.textContent = PFEILE[z.folge[i]]; anzeige.classList.remove("an"); void anzeige.offsetWidth; anzeige.classList.add("an");
      ton("bewegen", { faktor: 1 + i * 0.1 }); i++;
    }, 800);
  }
  neu(); vormachen();
  const ende = (geschafft) => { z.aus = true; z.uhr?.(); haft.spaeter(() => fertig({ geschafft }), 1400); };
  return {
    taste(t) {
      if (z.aus || z.zeigt) return true;
      if (!PFEILE[t]) return t === "Enter" || t === " ";
      if (t === z.folge[z.eingabe]) {
        z.eingabe++; zeigFigur(t); ton("punkt", { faktor: 1 + z.eingabe * 0.08 }); zeigeReihe();
        if (z.eingabe >= z.folge.length) {
          figur.replaceChildren(franzi("jubel", "tr-figur")); figur.classList.add("tr-geschafft");
          satz.textContent = "Super! Genau so geht das! 🌟"; ton("sieg"); ende(true);
        }
      } else if (z.versuch < 2) {
        z.versuch++; ton("fehler"); satz.textContent = "Ups – nochmal! Ich zeige es dir noch einmal."; haft.spaeter(vormachen, 900);
      } else {
        ton("fehler"); satz.textContent = "Fast! Wir üben einfach weiter."; ende(false);
      }
      return true;
    },
    ergebnis: () => ({ geschafft: false }),
    schliesse() { haft.alles(); z.aus = true; z.uhr?.(); },
  };
}

/* 8.0.122: „Pst – Franzi schläft“ (ersetzt den Drachen): Franzi schläft im Bett, das Kind bringt auf Zehenspitzen
   Teddy, Nachtlicht und Decke. → ein Schritt; dreht sich Franzi um („Hm?“): stillhalten. Lärm am Mikro (Pegel) und
   Klatscher (Einsatz im Audio-Faden) lassen sie unruhig werden. DOM, Takt 10×/s – sparsam am Pi 3. Ohne Mikro geht es auch. */
const PST_DINGE = [["🧸", "den Teddy"], ["🌙", "das Nachtlicht"], ["🛏️", "die Decke"]];
const PST_SCHRITTE = 6;
/* 8.0.154: Schleichen statt Klicken - ein Schritt braucht Ruhe davor (der nächste Fuß wird erst nach PST_RUHE_MS bereit);
   zu schnell = es knarzt laut. Vor dem Umdrehen murmelt Franzi kurz (Vorwarnung), dann 2–3 s stillhalten. Mit Mikro:
   schon normales Sprechen stört, flüstern geht. */
export const PST_RUHE_MS = 900;
export const PST = { knarz: 22, schritt: 2, erholung: 0.35, umdrehen: 38, laut: 0.22 };
export function pstSpiel(flaeche, mik, fertig) {
  gemalt(flaeche, "pflege");
  const haft = hafter();                                     /* 8.0.145: Zeitgeber/Takte/Tasten beim Schließen abbauen */
  const z = { ding: 0, schritt: 0, tief: 100, umdrehen: 0, warnung: 0, naechstes: 40 + Math.random() * 40, aus: false, versuche: 1, hoerer: null,
              letzter: 0, knarzt: 0 };
  const bett = el("img", { class: "pst-bett", src: "/bilder/dinge/moebel-bett-schlaf.png", alt: "" });
  bett.addEventListener("error", () => bett.replaceWith(el("div", { class: "pst-bett pst-ersatz" }, franzi("schlaf", "pst-figur"))), { once: true });
  const zzz = el("div", { class: "pst-zzz", text: "z Z z" });
  const blase = el("div", { class: "pst-blase", hidden: true, text: "Hm …?" });
  const weg = el("div", { class: "pst-weg" });
  const getragen = el("div", { class: "pst-ding" });
  const abgelegt = el("div", { class: "pst-abgelegt" });
  const balken = el("i", { class: "pst-balken" }, el("b"));
  const satz = el("div", { class: "pst-satz" });
  const bereit = () => performance.now() - z.letzter >= PST_RUHE_MS;
  flaeche.append(el("div", { class: "pst-wurzel" },
    el("div", { class: "pst-mond", text: "🌙" }),
    el("div", { class: "pst-bettbox" }, bett, zzz, blase, abgelegt), weg,
    el("div", { class: "pst-unten" }, satz, el("div", { class: "pst-reihe" }, el("span", { text: "😴" }), balken))));
  const sagen = (t) => { satz.textContent = t; };
  const zeigeWeg = () => {
    weg.replaceChildren(...Array.from({ length: PST_SCHRITTE }, (_, i) => el("span", {
      class: "pst-tapse" + (i < z.schritt ? " da" : i === z.schritt ? (bereit() ? " bereit" : " warte") : ""), text: "🦶" })));
    getragen.textContent = PST_DINGE[z.ding]?.[0] || "";
    weg.children[Math.min(z.schritt, PST_SCHRITTE - 1)]?.append(getragen);
  };
  const zeige = () => {
    balken.firstChild.style.width = `${Math.max(0, z.tief)}%`;
    balken.classList.toggle("unruhig", z.tief < 40);
    zzz.style.transform = `scale(${(0.6 + z.tief / 140).toFixed(2)})`;
    zzz.style.opacity = (0.3 + z.tief / 140).toFixed(2);
    blase.hidden = z.umdrehen <= 0 && z.warnung <= 0;
    blase.textContent = z.umdrehen > 0 ? "Hm …?" : "mmh …";
    blase.classList.toggle("pst-warnt", z.warnung > 0);
    bett.classList.toggle("pst-dreht", z.umdrehen > 0);
    bett.classList.toggle("pst-wackelt", z.warnung > 0 || z.knarzt > 0);
    const naechste = weg.children[z.schritt];             /* der nächste Fuß wird hell, wenn er wieder bereit ist */
    if (naechste) { naechste.classList.toggle("bereit", bereit()); naechste.classList.toggle("warte", !bereit()); }
  };
  function aufgewacht() {
    z.versuche++; z.schritt = 0; z.tief = 70; z.umdrehen = 0; z.warnung = 0; z.letzter = performance.now();
    ton("fehler");
    sagen("😳 Franzi hat die Augen aufgemacht … sie schläft gleich wieder ein. Nochmal ganz leise!");
    zeigeWeg(); zeige();
  }
  function stoerung(menge) {
    z.tief -= menge;
    if (z.tief <= 0) aufgewacht();
  }
  sagen(`Bring Franzi ${PST_DINGE[0][1]} – ganz leise und langsam! → ein Schritt, wenn der Fuß hell ist · „mmh …“ = gleich dreht sie sich um: stillhalten.`);
  zeigeWeg(); zeige();
  if (mik?.ac && mik.knoten) einsatzHoerer(mik.ac, mik.knoten, { aufEinsatz: () => { if (!z.aus && !steuer?.pausiert) { stoerung(30); sagen("👏 Huch – das war laut!"); zeige(); } }, mindest: 0.3 })
    .then((h) => { if (z.aus) h?.stopp(); else z.hoerer = h; });
  let steuer = null;
  steuer = haft.takt(100, () => {                           /* 8.0.278: Takt statt Intervall - der Start-Knopf hält ihn an */
    if (z.aus) return;
    if (mik) {
      const { laut } = mik.lies();
      if (laut > PST.laut) { stoerung(laut * (z.umdrehen > 0 ? 9 : 5)); if (laut > 0.45 && !z.aus) sagen("🤫 Pssst – zu laut!"); }
      else z.tief = Math.min(100, z.tief + PST.erholung);
    } else z.tief = Math.min(100, z.tief + PST.erholung);
    if (z.knarzt > 0) z.knarzt--;
    if (z.warnung > 0) { if (--z.warnung === 0) { z.umdrehen = 22 + Math.floor(Math.random() * 10); ton("bewegen", { laut: 0.03 }); } }
    else if (z.umdrehen > 0) { if (--z.umdrehen === 0) sagen("😴 Sie schläft wieder tief – weiter schleichen."); }
    else if (--z.naechstes <= 0) { z.warnung = 8; z.naechstes = 30 + Math.random() * 50; }
    zeige();
  }, () => {});
  steuer.pausierbar = true;
  function schliesse() { haft.alles(); z.aus = true; z.hoerer?.stopp(); }
  return {
    taste(t) {
      if (z.aus) return true;
      if (t === "ArrowRight" || t === "Enter" || t === " ") {
        if (z.umdrehen > 0) { stoerung(PST.umdrehen); if (z.tief > 0) sagen("👁️ Pssst! Wenn sich Franzi umdreht: stillhalten."); z.letzter = performance.now(); zeige(); return true; }
        if (!bereit()) {                                     /* 8.0.154: zu schnell - der Boden knarzt, kein Schritt */
          z.letzter = performance.now(); z.knarzt = 4; ton("fehler", { laut: 0.04 });
          stoerung(PST.knarz);
          if (z.tief > 0) sagen("🪵 Knarz! Langsamer – erst wenn der Fuß hell ist.");
          zeigeWeg(); zeige(); return true;
        }
        z.letzter = performance.now();
        z.schritt++;
        stoerung(PST.schritt);                               /* auch ein vorsichtiger Schritt ist ein bisschen zu hören */
        if (z.schritt >= PST_SCHRITTE) {
          abgelegt.append(el("span", { text: PST_DINGE[z.ding][0] }));
          ton("ok", { laut: 0.05 });
          z.ding++; z.schritt = 0;
          if (z.ding >= PST_DINGE.length) {
            z.aus = true; steuer.stopp(); z.hoerer?.stopp();
            sagen(z.versuche === 1 ? "💤 Geschafft – Franzi hat gar nichts gemerkt! Schlaf schön, Franzi." : `💤 Geschafft – nach ${z.versuche} Versuchen. Schlaf schön, Franzi.`);
            haft.spaeter(() => fertig({ geschafft: true, versuche: z.versuche }), 2200);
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

/* 8.0.234: Hausaufgaben mit Franzi - drei Fragen zum Fach des Tages. ← → (oder ↑ ↓) wählt die Antwort, OK prüft.
   Richtig: Franzi jubelt; falsch: sie zeigt die richtige Antwort. DOM, ruhig. */
export function hausaufgabeMachen(flaeche, info, fertig) {
  gemalt(flaeche, "pflege");
  const haft = hafter();
  const fragen = (info?.hausaufgabe || []).slice(0, 3);
  const z = { nr: 0, wahl: 0, richtig: 0, warten: false, aus: false };
  const figur = el("div", { class: "dk-franzi" }, franzi("froh", "dk-figur"));
  const kopf = el("h3", { text: `✏️ Hausaufgaben: ${info?.symbol || ""} ${info?.fach || ""}` });
  const stand = el("div", { class: "ha-stand" });
  const frage = el("div", { class: "ha-frage" });
  const antworten = el("div", { class: "ha-antworten" });
  const satz = el("div", { class: "dk-satz", text: "Hilf mir bitte! ← → aussuchen, OK antworten." });
  flaeche.append(el("div", { class: "dk-wurzel ha-wurzel" }, el("div", { class: "dk-links" }, figur), el("div", { class: "dk-rechts" }, kopf, stand, frage, antworten, satz)));
  const zeige = (markiert = null) => {
    const f = fragen[z.nr];
    stand.textContent = `Frage ${Math.min(z.nr + 1, fragen.length)} von ${fragen.length} · ${z.richtig} richtig`;
    frage.textContent = f ? f.frage : "";
    antworten.replaceChildren(...(f ? f.antworten : []).map((a, i) => el("div", {
      class: "ha-antwort" + (i === z.wahl ? " dran" : "") + (markiert && i === f.richtig ? " richtig" : "") + (markiert && i === markiert.i && !markiert.ok ? " falsch" : ""),
      text: a })));
  };
  zeige();
  const fertigMachen = () => {
    z.aus = true;
    figur.replaceChildren(franzi(z.richtig === fragen.length ? "jubel" : "froh", "dk-figur"));
    satz.textContent = z.richtig === fragen.length ? "Alles richtig – danke! 🌟" : `Fertig! ${z.richtig} von ${fragen.length} richtig.`;
    ton(z.richtig ? "sieg" : "punkt");
    haft.spaeter(() => fertig({ richtig: z.richtig, fertig: true }), 1600);
  };
  return {
    taste(t) {
      if (z.aus || z.warten) return true;
      const f = fragen[z.nr];
      if (!f) { fertigMachen(); return true; }
      if (t === "ArrowLeft" || t === "ArrowUp") { z.wahl = (z.wahl + f.antworten.length - 1) % f.antworten.length; ton("bewegen"); zeige(); return true; }
      if (t === "ArrowRight" || t === "ArrowDown") { z.wahl = (z.wahl + 1) % f.antworten.length; ton("bewegen"); zeige(); return true; }
      if (t !== "Enter" && t !== " ") return false;
      const ok = z.wahl === f.richtig;
      if (ok) z.richtig++;
      figur.replaceChildren(franzi(ok ? "jubel" : "staunen", "dk-figur"));
      satz.textContent = ok ? "Richtig! 🎉" : `Ach so – richtig ist „${f.antworten[f.richtig]}“.`;
      ton(ok ? "punkt" : "fehler");
      zeige({ i: z.wahl, ok });
      z.warten = true;
      haft.spaeter(() => {
        z.warten = false; z.nr++; z.wahl = 0;
        figur.replaceChildren(franzi("froh", "dk-figur"));
        if (z.nr >= fragen.length) fertigMachen(); else { satz.textContent = "Nächste Frage!"; zeige(); }
      }, ok ? 1200 : 2200);
      return true;
    },
    ergebnis: () => ({ richtig: z.richtig, fertig: z.aus }),
    schliesse() { haft.alles(); z.aus = true; },
  };
}
