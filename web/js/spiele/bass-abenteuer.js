/* FernsehFranzi 8.0.171 - Bass-Abenteuer: mit Franzi Schritt für Schritt Bass spielen lernen.
 *
 * Eigene Kachel (spiel-bassabenteuer, Lern-App, zählt ins Bass-Übungs-Tagebuch wie die Musik-Akademie).
 * Hauptmenü: Weiterlernen · Meine Missionen · Meine Songs (8.0.192/8.0.199) · Mit der Band spielen 🔒 · Freies Spielen · Meine Erfolge
 *            · Mikro einstellen. Was noch nicht fertig ist, steht mit Schloss da („kommt bald“).
 * 8.0.172: Freies Spielen mit Stimmgerät und Saiten-Anzeige (Mikro über bass-audio.js, Erkennung bass-erkennung.js).
 * 8.0.173: Mikro einstellen (Stille + E-Saite messen, am Server gespeichert), Lernstand von /api/bass-abenteuer.
 * 8.0.174: Missionen (Begrüßung → vorspielen → üben → Abschluss → nächste), Weiterlernen, Meine Missionen, Meine Erfolge.
 * 8.0.193: Bass-Spiele: Saiten-Echo, Ballon-Platzer, Bass-Steine; eigene Grafiken (Bild-Plätze „Bass-Spiele“).
 * 8.0.192: Eigene Linien - von den Eltern eingetragene Bass-Linien (Elternbereich) mit Metronom und Noten-Bahn üben.
 * 8.0.199: heißen jetzt „Meine Songs“; jeder Song lässt sich auch anhören (Franzi spielt vor) - das geht ohne Mikro.
 * 8.0.191: Rhythmus und Basslinien mit Noten-Bahn - die kommenden Saiten laufen früh von rechts auf die Trefferlinie zu.
 * 8.0.189: Bass-Spiele - Saiten-Flitzer und Ton-Flitzer (Figur mit dem Bass lenken), Bestwerte auf dem Fernseher.
 * 8.0.188: Freihändig - auf Startseiten startet ein Zupfen die Übung, nach dem Ergebnis geht es von selbst weiter
 *          (Bass bleibt in der Hand; OK geht weiterhin).
 * 8.0.187: Bass stimmen - Saite für Saite nach Zielsaite (auch einen Halbton daneben), Zeiger, „spannen“/„lockern“.
 * 8.0.183: Basslinien - Rhythmus-Missionen mit einem Ton je Schlag (m.toene), Fingerpunkt wandert mit.
 * 8.0.181: schöner - Karten mit Symbol, Untertitel und Fortschritt (Hauptmenü, Missionskarte, Missionen), Erfolge nach Bereichen.
 * 8.0.178: Griffbrett-Missionen (typ „griff“): Saite + Bund aus m.griffe, Griffbrett mit Fingerpunkt.
 * 8.0.175: Rhythmus-Missionen - Metronom im Audio-Takt, Anschläge probengenau aus dem AudioWorklet (Bass-Filter), Bewertung bass-rhythmus.js.
 * 8.1: Die Musik-Akademie gibt es nicht mehr; ihr Song-Archiv ist hier das „📖 Songbuch“ (Tabs, Akkorde, Erklärvideos, Plex).
 *      Das Bass-Abenteuer ist ein Teil von „Mein Musikstudio“ (musikstudio.js) und öffnet sich dort auch direkt im Songbuch. */
import { el, protokoll, persoenlich } from "../gemeinsam.js";
import { sagtZeile, kartenMenue } from "./musik-karten.js";
import { kopf, menue, ton, konfetti } from "./kern.js";
import { stimmUhr } from "./stimme.js";
import { zupfe, trommel, ctx as tonKiste } from "./bass-klang.js";
import { SAITEN, leereSaite, stimmGlaetter } from "./bass-erkennung.js";
import { BASS_LEVEL, levelBuende, levelToene, griffText, mitLevel, flitzer, FLITZER, SPIELE, saitenEcho, ballons, bassSteine, entenAmpel, bassZauberin, huepfFrosch, huehnerHof } from "./bass-spiele.js";   /* 8.0.189; 8.0.193–8.0.198 */
import { ARCADE, sternenFaenger, maeuseFlucht, raketenBadewanne } from "./bass-arcade.js";   /* 8.0.259–8.0.261 */
import { notenBahn, notenAusMuster, tonUhr } from "./noten-bahn.js";               /* 8.0.191 */
import { bassHoeren, mikroFehlerText } from "./bass-audio.js";
import { gemalt } from "./spielgrafik.js";                                  /* v9: Bass-Spiele im gemalten Stil */
import { kopfhoererFragen, kopfhoererBestaetigt, kopfhoererBitte } from "./kopfhoerer.js";   /* 8.0.313 */
import { sollZeiten, auswerten, STUFE_TEXT, mitzaehler, neigung, abgleichWert } from "./bass-rhythmus.js";
import { tonZiel, versatz, versatzMerken, AUSGABE } from "./bass-versatz.js";   /* 9.3 */
import { einsatzHoerer } from "./mikro.js";
import { konzertZeile, tourSeite, tourKurz } from "./tournee.js";                /* 9.3 */
import { songbuch } from "./songbuch.js";                                   /* 8.1: früher Song-Archiv der Musik-Akademie */

const HILFE_MENUE = "Pfeile wählen · OK · STOP zurück";
const TAUB_MS = 1900;                   /* 8.0.179: so lange hört das Mikro nach Franzis Vorspielen weg (Ton 1,6 s + Nachhall) */

/** Wie viele Halbtöne liegt hz neben dem Ziel? (Oktave egal, −6..+5) */
export function halbtoeneDaneben(hz, zielHz) {
  if (!hz || !zielHz) return 0;
  const d = Math.round(12 * Math.log2(hz / zielHz));
  return ((d % 12) + 18) % 12 - 6;
}

export { sagtZeile, kartenMenue };                                         /* 8.1: wohnen jetzt in musik-karten.js (auch fürs Studio) */

export default {
  symbol: "🎸",
  oeffne(box, api) {
    const { inhalt, punkte, hilfe } = kopf(box, "🎸 Bass-Abenteuer", HILFE_MENUE);
    let modus = null, aufraeumen = null;
    let stand = null;                    /* Lernstand vom Server (ab 8.0.173) */

    function stopp() { const f = aufraeumen; aufraeumen = null; f?.(); }

    /** Seite mit Franzis Satz oben und einem Inhalt. Die Sprechblase bleibt auch, wenn Franzi ausgeschaltet ist
        (dann fehlt nur die Figur). */
    function seite(gesicht, sagt, ...knoten) {
      stopp();
      punkte.textContent = "";
      inhalt.replaceChildren(el("div", { class: "ba-seite" }, sagtZeile(gesicht, sagt), ...knoten));
    }

    /** Pegel-Balken und die vier Saiten (leuchten, wenn ihr Ton klingt) - von mehreren Seiten benutzt. */
    function saitenAnzeige({ mitPegel = true, buende = false } = {}) {
      const saiten = SAITEN.map((x) => el("div", { class: "ba-saite", "data-saite": x.name }, el("span", { text: x.name })));
      const balken = el("div", { class: "ba-pegel" }, el("span"));
      /* 8.0.178: Griffbrett - 4 Bünde als Linien, ein Punkt zeigt, wo der Finger hin soll */
      const punkt = el("div", { class: "ba-punkt", hidden: true, text: "☝️" });
      /* 8.0.203: buende = true (4 Bünde) oder eine Zahl - eigene Songs greifen auch Bund 5 bis 12 */
      const anzahl = buende === true ? 4 : Math.max(4, Math.min(12, Number(buende) || 0));
      const brett = el("div", { class: "ba-saiten" + (buende ? " ba-buende" : ""), style: buende ? `--n:${anzahl + 1}` : null }, ...saiten);
      if (buende) brett.append(punkt, ...Array.from({ length: anzahl }, (_, i) => el("i", { class: "ba-bundnr", style: `--b:${i + 1}`, text: String(i + 1) })));
      let pegelJetzt = null, leuchtet = null, griffJetzt = "";                   /* 9.3: nur ändern, was sich ändert (Pi 3) */
      return {
        knoten: el("div", { class: "ba-anzeige" }, brett, mitPegel ? balken : null),
        pegel(laut) { const w = Math.round(Math.max(0, Math.min(1, laut)) * 25) / 25; if (w !== pegelJetzt) balken.firstChild.style.transform = `scaleX(${pegelJetzt = w})`; },
        leuchte(name) { if (name === leuchtet) return; leuchtet = name; saiten.forEach((k) => k.classList.toggle("an", k.dataset.saite === name)); },
        griff(saite, bund) {
          if (griffJetzt === `${saite}${bund}`) return;
          griffJetzt = `${saite}${bund}`;
          const k = saiten.find((x) => x.dataset.saite === saite);
          punkt.hidden = !k || !bund;
          if (!k || !bund) return;
          punkt.style.setProperty("--b", bund);
          punkt.style.top = `${k.offsetTop + k.offsetHeight / 2}px`;
        },
      };
    }

    /* 8.0.178: gegriffener Ton → {saite, bund, hz}; ein leeres Ziel (E, A, D, G) ist Bund 0 */
    function griffVon(m, z) {
      const [saite, bund] = m.griffe?.[z] || (leereSaite(z) ? [z, 0] : [null, 0]);
      const s = saite && SAITEN.find((x) => x.name === saite);
      return s ? { saite, bund, hz: s.hz * 2 ** (bund / 12) } : null;
    }
    /** 8.0.203: Griff genau dieses Schritts (eigene Songs haben je Schritt [saite, bund]) - sonst über den Tonnamen */
    function griffAuf(m, i, z) {
      const st = m.schritte?.[i];
      const s = st && SAITEN.find((x) => x.name === st[0]);
      return s ? { saite: st[0], bund: Number(st[1]) || 0, hz: s.hz * 2 ** ((Number(st[1]) || 0) / 12) } : griffVon(m, z);
    }
    /** 8.0.203: so viele Bünde, wie der Song greift (mindestens 4) */
    const buendeFuer = (m) => (m.toene ? Math.max(4, ...[...Object.values(m.griffe || {}), ...(m.schritte || [])].map((g) => Number(g?.[1]) || 0)) : false);
    const griffText = (g) => (g.bund ? `${g.saite}-Saite, ${g.bund}. Bund` : `leere ${g.saite}-Saite`);

    /** 8.0.188: Freihändig - solange `ich` die Seite ist, startet ein neuer Anschlag mit klarem Ton `los()`.
        Erst nach `pause` ms (Nachklang der letzten Übung zählt nicht). Ohne Mikro bleibt einfach OK. */
    const ZUPF_PAUSE_MS = 1500;
    async function freihaendig(ich, los, pause = ZUPF_PAUSE_MS) {
      const ab = performance.now() + pause;
      let angeschlagen = false;
      await hoeren((e) => {
        if (modus !== ich) return;
        if (e.art === "anschlag") { angeschlagen = performance.now() >= ab; return; }
        if (e.art === "ton" && angeschlagen) { angeschlagen = false; los(); }
      }, () => {});
    }
    /** 8.0.188: Auswahl nach dem Ergebnis - Zupfen wählt den markierten Knopf; mit `sekunden` läuft der erste von selbst
        (jede Pfeiltaste hält die Uhr an). */
    function freiesMenue(spalte, wahl, sekunden = 0) {
      const m = menue(spalte, wahl);
      m.unter = true;
      let rest = sekunden, uhr = 0;
      const text0 = wahl[0].text, k0 = m.knoepfe?.[0] || spalte.querySelector(".knopf");
      const halt = () => { clearInterval(uhr); uhr = 0; if (k0) k0.textContent = text0; };
      if (sekunden && k0) {
        k0.textContent = `${text0} (${rest})`;
        uhr = setInterval(() => {
          if (modus !== ich) { halt(); return; }
          rest -= 1;
          if (rest <= 0) { halt(); wahl[0].aktion(); } else k0.textContent = `${text0} (${rest})`;
        }, 1000);
      }
      const ich = modus = { ...m, taste(t) { if (t.startsWith("Arrow")) halt(); else if (t === "Enter" || t === " ") halt(); return m.taste(t); } };
      freihaendig(ich, () => { halt(); ich.taste("Enter"); });
      return ich;
    }

    /** Mikro öffnen; ohne Mikro eine freundliche Seite (oder ohne(text), wenn die Seite auch so etwas kann).
        Rückgabe: Griff oder null. */
    async function hoeren(beiEreignis, ohne = null) {
      const vorher = modus;
      const g = await bassHoeren(beiEreignis, { einmessung: stand?.mikro || null });
      if (modus !== vorher) { g.stopp?.(); return null; }          /* inzwischen weg (STOP) */
      if (g.fehler) {
        if (ohne) { ohne(mikroFehlerText(g.fehler)); return null; }
        seite("traurig", mikroFehlerText(g.fehler), el("p", { class: "leise", text: "Frag Mama oder Papa, ob das Mikrofon angesteckt ist." }));
        hilfe.textContent = "STOP zurück";
        modus = { unter: true, taste: () => false };
        return null;
      }
      aufraeumen = () => g.stopp();
      return g;
    }

    /* ---------------------------------------------------- Freies Spielen: ohne Bewertung, mit Stimmgerät */
    async function freiesSpielen() {
      const uhr = stimmUhr(), anzeige = saitenAnzeige();
      const info = el("p", { class: "leise", text: "Spiel einfach los! Ich zeige dir, welchen Ton ich höre." });
      seite("froh", "Spiel, was du magst – ich höre zu!", uhr.knoten, anzeige.knoten, info);
      hilfe.textContent = "← → Saite vorspielen · STOP zurück";
      let vorspiel = 0, taubBis = 0;
      const ich = modus = { unter: true, taste(t) {
        if (t === "ArrowLeft" || t === "ArrowRight") {
          vorspiel = (vorspiel + (t === "ArrowRight" ? 1 : 3)) % 4;
          zupfe(SAITEN[vorspiel].hz * 2, 2);
          taubBis = performance.now() + TAUB_MS + 400;           /* 8.0.179: den eigenen Ton nicht als „ich höre“ zeigen */
          info.textContent = `So klingt die leere ${SAITEN[vorspiel].name}-Saite (eine Oktave höher, damit der Fernseher sie spielen kann).`;
          return true;
        }
        return false;
      } };
      const g = await hoeren((e) => {
        if (modus !== ich) return;
        if (e.art !== "pegel" && performance.now() < taubBis) return;
        if (e.art === "pegel") {
          anzeige.pegel(e.laut);
          if (e.laut < 0.05) anzeige.leuchte(null);
        } else if (e.art === "ton") {
          uhr.zeige(e.name, e.cent, leereSaite(e.name) ? `wie die leere ${e.name}-Saite` : "");
          anzeige.leuchte(leereSaite(e.name) ? e.name : null);
          info.textContent = `Ich höre ${e.name} (${e.hz.toFixed(1)} Hz)`;
        } else if (e.art === "unsicher") {
          info.textContent = "Ich höre dich, aber nicht deutlich. Zupf kräftig und lass die Saite klingen.";
        }
      }, (text) => { uhr.leer(text); info.textContent = "Mit ← → spiele ich dir die Saiten vor."; });
      if (g) uhr.leer("Zupf eine Saite …");
    }

    /* ---------------------------------------------------- 10.0: Jam-Keller - frei mit einer Band spielen (bass-jam.js) */
    async function jammen(stil = "") {
      const vorher = modus, { jam } = await import("./bass-jam.js");
      if (modus !== vorher) return;
      stopp();
      modus = jam({ seite, hilfe, punkte, hoeren, menue: kartenMenue, aufraeumen: (f) => { const v = aufraeumen; aufraeumen = () => { f(); v?.(); }; }, setze: (m) => { modus = m; }, jetzt: () => modus, hauptmenue, neu: jammen, api, stil });
    }

    /* ---------------------------------------------------- 8.0.187: Bass stimmen (nach Zielsaite) */
    const STIMM_RUHIG = 25;                                      /* 8.0.188: ~2 s genau (vorher 0,8 s - zu schnell „stimmt“) */
    const STIMM_SKALA = 200;                                     /* Zeiger reicht ±2 Halbtöne */
    async function bassStimmen(start = "E") {
      let nr = Math.max(0, SAITEN.findIndex((x) => x.name === start)), taubBis = 0, fertigSeit = 0;
      const gestimmt = new Set();
      const glaetter = stimmGlaetter();
      const reihe = el("div", { class: "ba-stimm-saiten" });
      const buchstabe = el("div", { class: "ba-stimm-ziel" });
      const nadel = el("i", { class: "ba-stimm-nadel" });
      const skala = el("div", { class: "ba-stimm-skala" }, el("span", { class: "ba-stimm-mitte" }), nadel,
        el("small", { class: "links", text: "zu tief" }), el("small", { class: "rechts", text: "zu hoch" }));
      const rat = el("p", { class: "witz ba-stimm-rat", text: "" });
      const info = el("p", { class: "leise", text: "" });
      seite("froh", "Wir stimmen deinen Bass – Saite für Saite.", reihe, buchstabe, skala, rat, info);
      hilfe.textContent = "← → Saite wählen · OK Ton vorspielen · STOP zurück";
      const zeigeSaiten = () => {
        reihe.replaceChildren(...SAITEN.map((x, i) => el("span", { class: (i === nr ? "jetzt " : "") + (gestimmt.has(x.name) ? "fertig" : ""),
          text: (gestimmt.has(x.name) ? "✔ " : "") + x.name })));
        buchstabe.textContent = SAITEN[nr].name;
        buchstabe.className = "ba-stimm-ziel";
        skala.classList.remove("stimmt");
        nadel.style.left = "50%"; nadel.hidden = true;
        rat.textContent = `Zupf die leere ${SAITEN[nr].name}-Saite und lass sie klingen.`;
        info.textContent = "Mit OK spiele ich dir den Ton vor (eine Oktave höher).";
        glaetter.zuruecksetzen(); fertigSeit = 0;
      };
      const waehle = (i) => { nr = (i + SAITEN.length) % SAITEN.length; zeigeSaiten(); };
      zeigeSaiten();
      const ich = modus = { unter: true, taste(t) {
        if (t === "ArrowLeft" || t === "ArrowRight") { waehle(nr + (t === "ArrowRight" ? 1 : -1)); return true; }
        if (t === "Enter" || t === " ") {
          zupfe(SAITEN[nr].hz * 2, 2);
          taubBis = performance.now() + TAUB_MS + 400;
          glaetter.zuruecksetzen();
          info.textContent = `So klingt die ${SAITEN[nr].name}-Saite. Jetzt du!`;
          return true;
        }
        return false;
      } };
      const g = await hoeren((e) => {
        if (modus !== ich || e.art !== "pegel" || performance.now() < taubBis || fertigSeit) return;
        const r = glaetter.neu(e.hz, e.klarheit, SAITEN[nr].name);
        if (!r) return;
        nadel.hidden = false;
        nadel.style.left = `${50 + 50 * Math.max(-1, Math.min(1, r.cent / STIMM_SKALA))}%`;
        skala.classList.toggle("stimmt", r.stimmt);
        const a = Math.abs(r.cent), halb = Math.round(r.cent / 100);
        rat.textContent = r.stimmt ? `✔ Genau richtig – lass sie klingen … ${"●".repeat(Math.min(5, Math.ceil(5 * r.ruhig / STIMM_RUHIG)))}${"○".repeat(5 - Math.min(5, Math.ceil(5 * r.ruhig / STIMM_RUHIG)))}`
          : a <= 25 ? `Fast! Ein kleines bisschen ${r.cent < 0 ? "spannen (höher)" : "lockern (tiefer)"}.`
          : a >= 80 && Math.abs(halb) >= 1 ? `Etwa ${Math.abs(halb) === 1 ? "einen Halbton" : Math.abs(halb) + " Halbtöne"} zu ${r.cent < 0 ? "tief – Saite spannen ⤴" : "hoch – Saite lockern ⤵"}`
          : `Zu ${r.cent < 0 ? "tief – Saite etwas spannen ⤴" : "hoch – Saite etwas lockern ⤵"}`;
        info.textContent = `${r.cent > 0 ? "+" : ""}${r.cent} Cent`;
        if (r.ruhig >= STIMM_RUHIG) {
          gestimmt.add(SAITEN[nr].name);
          fertigSeit = performance.now();
          buchstabe.className = "ba-stimm-ziel fertig";
          rat.textContent = `🎉 Die ${SAITEN[nr].name}-Saite stimmt!`;
          reihe.children[nr].className = "jetzt fertig"; reihe.children[nr].textContent = "✔ " + SAITEN[nr].name;
          setTimeout(() => {
            if (modus !== ich) return;
            const offen = SAITEN.findIndex((x, i) => i > nr && !gestimmt.has(x.name));
            const naechste = offen >= 0 ? offen : SAITEN.findIndex((x) => !gestimmt.has(x.name));
            if (naechste < 0) {
              rat.textContent = "🎉 Dein ganzer Bass ist gestimmt! Jetzt klingt alles richtig.";
              info.textContent = "STOP: zurück ins Menü · ← → eine Saite noch einmal prüfen";
              buchstabe.textContent = "🎸"; nadel.hidden = true;     /* fertigSeit bleibt gesetzt: nichts hört mehr zu, bis ← → */
              return;
            }
            waehle(naechste);
          }, 1400);
        }
      }, (text) => { rat.textContent = text; });
      if (!g) return;
    }

    /* ---------------------------------------------------- 8.0.192: Eigene Linien (aus dem Elternbereich) */
    const EIGEN_SCHLUESSEL = "ff-bass-eigene-best";
    const eigenBestwerte = () => { try { return JSON.parse(localStorage.getItem(persoenlich(EIGEN_SCHLUESSEL)) || "{}"); } catch (_) { return {}; } };
    function eigenBest(m, treffer) {
      const b = eigenBestwerte();
      if ((b[m.linie] || 0) >= treffer) return;
      b[m.linie] = treffer;
      try { localStorage.setItem(persoenlich(EIGEN_SCHLUESSEL), JSON.stringify(b)); } catch (e) { protokoll("eigene Linien: Bestwert")(e); }
    }
    async function eigeneLinien(gewaehlt = 0) {
      stopp();
      hilfe.textContent = HILFE_MENUE;
      const ich = modus = { unter: true, taste: () => false };
      let linien = null;
      try { linien = (await api.hole("/api/bass-linien")).linien.filter((l) => !l.band); } catch (e) { protokoll("/api/bass-linien")(e); }   /* 8.1: Stufen der Band-Songs nur auf der Bühne */
      if (modus !== ich) return;
      if (!linien) { seite("froh", "Hm, die Songs laden gerade nicht.", el("p", { class: "leise", text: "Versuch es gleich noch einmal." })); hilfe.textContent = "STOP zurück"; return; }
      if (!linien.length) {
        seite("froh", "Hier kommen deine Lieblings-Songs hin!",
          el("p", { class: "witz", text: "🎼 Meine Songs" }),
          el("p", { class: "ba-text", text: "Mama oder Papa können im Elternbereich Songs eintragen – dann hörst du sie hier an und spielst sie mit Klick und Noten-Bahn mit." }));
        hilfe.textContent = "STOP zurück";
        return;
      }
      const best = eigenBestwerte();
      const spalte = el("div", { class: "ba-seite" }, sagtZeile("froh", "Welchen Song spielen wir?"));
      inhalt.replaceChildren(spalte);
      modus = kartenMenue(spalte, linien.map((l) => {
        const n = l.toene.filter((t) => t !== "-").length;
        return { symbol: l.eingebaut ? "🎶" : "🎼", titel: l.titel, unter: best[l.id] ? `Bestwert: ${best[l.id]} von ${n}` : `${n} Töne · ${l.tempo} pro Minute`,
          aktion: () => songWahl({ id: `eigen-${l.id}`, linie: l.id, eigen: true, typ: "rhythmus", titel: l.titel, ziel: "*",
            muster: l.muster, toene: l.toene, griffe: l.griffe, schritte: l.schritte, takt: l.takt, tempo: l.tempo, teilung: l.teilung || 1, bestehen: Math.max(1, Math.ceil(n * 0.7)),
            franzi: l.eingebaut ? `„${l.titel}“ – das Lied kennst du bestimmt! Jetzt spielst du es auf dem Bass.`   /* 8.0.229 */
              : `Das ist „${l.titel}“ – von Mama oder Papa für dich eingetragen!`, nr: linien.indexOf(l) }) };
      }), gewaehlt);
      modus.unter = true;
    }

    /** 8.0.199: Song gewählt - anhören (ohne Mikro) oder mitspielen */
    function songWahl(m, gewaehlt = 0) {
      stopp();
      hilfe.textContent = HILFE_MENUE;
      const spalte = el("div", { class: "ba-seite" }, sagtZeile("froh", `„${m.titel}“ – hören oder mitspielen?`));
      inhalt.replaceChildren(spalte);
      modus = kartenMenue(spalte, [
        { symbol: "🎧", titel: "Anhören", unter: "Franzi spielt dir den Song vor", aktion: () => songAnhoeren(m) },
        { symbol: "🎸", titel: "Mitspielen", unter: "Franzi hört dir zu (Mikro)", aktion: () => missionStart(m) },
        { symbol: "🐢", titel: "Langsam anhören", unter: `${Math.max(40, Math.round(m.tempo * 0.7))} statt ${m.tempo} pro Minute`,
          aktion: () => songAnhoeren(m, Math.max(40, Math.round(m.tempo * 0.7))) },
      ], gewaehlt);
      modus.unter = true;
      modus.zurueck = () => eigeneLinien(m.nr || 0);
    }

    /** 8.0.199: Franzi spielt den Song vor - Klick, Noten-Bahn, Fingerpunkt und Bass-Ton (eine Oktave höher, damit der
        Fernseher ihn spielen kann). Braucht kein Mikro. `hinweis`: z. B. warum es statt Mitspielen nur Anhören gibt. */
    function songAnhoeren(m, tempo = m.tempo, hinweis = "") {
      let vers = 0;                                                /* 9.3: so viel später ist der Ton zu hören (Takt-Abgleich) */
      tonZiel(api).then((z) => { vers = (versatz(z) || 0) / 1000; });
      const gross = el("div", { class: "ba-gross ba-gross-klein", text: "🎧" });
      const rueck = el("p", { class: "ba-text", text: hinweis || "Hör gut zu – und schau, wo die Finger hinkommen." });
      const saiten = saitenAnzeige({ mitPegel: false, buende: buendeFuer(m) });
      const noten = notenAusMuster(m.muster, m.toene, m.ziel, (z, i) => griffAuf(m, i, z));
      noten.forEach((n) => { if (m.toene && n.bund) n.text = `${n.text}·${n.bund}`; });
      const tl = m.teilung || 1;
      const tk = m.takt || 4;                                      /* 9.1: Schläge je Takt (Walzer: 3) */
      const bahn = notenBahn({ noten, sichtbar: tl === 1 ? 6 : 4 * tl, teilung: tl, takt: tk, schritte: m.muster.length, knopf: gross });
      seite("froh", `Ich spiele dir „${m.titel}“ vor!`, gross, bahn.knoten, rueck, saiten.knoten);   /* Noten-Bahn reicht, die Leiste wäre bei langen Songs zu hoch */
      hilfe.textContent = "STOP zurück";
      const ac = tonKiste();
      ac.resume?.().catch(protokoll("Song anhören: Ton"));
      const bus = ac.createGain();
      bus.connect(ac.destination);
      const timer = [];
      let fertig = false;
      const ich = modus = { unter: true, taste: () => false, zurueck: () => (m.eigen ? songWahl(m) : rhythmusStart(m)) };
      aufraeumen = () => { fertig = true; bahn.stopp(); timer.forEach(clearTimeout); try { bus.disconnect(); } catch (_) { /* schon getrennt */ } };
      const schlag = 60 / tempo, schritt = schlag / tl, start = ac.currentTime + 0.6, n = m.muster.length, los = start + tk * schlag;
      const spaeter = (wann, f) => timer.push(setTimeout(() => { if (modus === ich && !fertig) f(); }, Math.max(0, (wann - ac.currentTime) * 1000)));
      const klickBus = (wann, betont) => {
        const osz = ac.createOscillator(), g = ac.createGain();
        osz.frequency.value = betont ? 2400 : 1900;
        g.gain.setValueAtTime(0.0001, wann);
        g.gain.exponentialRampToValueAtTime(0.12, wann + 0.003);
        g.gain.exponentialRampToValueAtTime(0.0001, wann + 0.04);
        osz.connect(g).connect(bus); osz.start(wann); osz.stop(wann + 0.05);
      };
      for (let i = 0; i < tk + Math.ceil(n / tl); i++) klickBus(start + i * schlag, i % tk === 0);
      for (let i = 0; i < n; i++) {
        if (m.muster[i] !== "x") continue;
        const g = m.toene ? griffAuf(m, i, m.toene[i]) : griffVon(m, m.ziel === "*" ? "E" : m.ziel);
        /* Ton klingt bis zum nächsten Ton (höchstens 1,4 s) */
        let bis = i + 1; while (bis < n && m.muster[bis] !== "x") bis++;
        if (g) zupfe(g.hz * 2, Math.min(1.4, (bis - i) * schritt * 0.95), 0.25, los + i * schritt, bus);
      }
      const uhr = tonUhr(ac);
      bahn.starte(() => (uhr() - vers - los) / schritt, schritt * 1000);
      const zeigeGriff = (i) => {
        if (!m.toene) return;
        const j = m.toene.findIndex((t, k) => k >= i && t !== "-");             /* 8.0.203: Griff des Schritts */
        const g = j >= 0 && griffAuf(m, j, m.toene[j]);
        if (g) { saiten.leuchte(g.saite); saiten.griff(g.saite, g.bund); }
      };
      requestAnimationFrame(() => zeigeGriff(0));
      for (let i = 0; i < tk; i++) spaeter(start + i * schlag, () => { gross.textContent = String(i + 1); });
      for (let i = 0; i < n; i++) spaeter(los + i * schritt, () => {
        gross.textContent = m.toene ? (m.toene[i] === "-" ? "🤫" : m.toene[i]) : (m.muster[i] === "x" ? "🎸" : "🤫");
        zeigeGriff(i);
      });
      spaeter(los + n * schritt + 0.6, () => {
        aufraeumen?.(); aufraeumen = null;
        const spalte = el("div", { class: "ba-seite" }, sagtZeile("froh", `Das war „${m.titel}“! Noch mal?`));
        inhalt.replaceChildren(spalte);
        hilfe.textContent = HILFE_MENUE;
        modus = kartenMenue(spalte, [
          { symbol: "🎧", titel: "Nochmal anhören", unter: `${tempo} pro Minute`, aktion: () => songAnhoeren(m, tempo) },
          { symbol: "🎸", titel: "Jetzt mitspielen", unter: "Franzi hört dir zu (Mikro)", aktion: () => missionStart(m) },
          ...(m.eigen ? [{ symbol: "🎼", titel: "Anderer Song", unter: "Zurück zu „Meine Songs“", aktion: () => eigeneLinien(m.nr || 0) }] : []),
        ]);
        modus.unter = true;
        modus.zurueck = () => (m.eigen ? songWahl(m) : rhythmusStart(m));
      });
    }

    /* ---------------------------------------------------- 8.0.189: Bass-Spiele (mit dem Bass steuern) */
    const BEST_SCHLUESSEL = "ff-bass-spiele-best";
    const bestwerte = () => { try { return JSON.parse(localStorage.getItem(persoenlich(BEST_SCHLUESSEL)) || "{}"); } catch (_) { return {}; } };
    const geschafftId = (id) => Boolean(stand?.missionen?.find((m) => m.id === id)?.geschafft);
    function bassSpiele(gewaehlt = 0) {
      stopp();
      hilfe.textContent = HILFE_MENUE;
      const best = bestwerte();
      const spalte = el("div", { class: "ba-seite" }, sagtZeile("froh", "Bass-Spiele! Hier steuerst du mit deinem Bass."));
      inhalt.replaceChildren(spalte);
      const tonFrei = geschafftId("bund-f");
      const karte = (art, sonst) => ({ symbol: INFO(art).symbol, titel: INFO(art).titel,
        unter: best[art] ? `Bestwert: ${INFO(art).zeichen} ${best[art]} · Level ${levelFrei(art)}` : sonst,
        aktion: () => (art === "toene" ? spielStarten(art, 1) : levelWahl(art)) });
      modus = kartenMenue(spalte, [
        karte("saiten", "Mit den vier Saiten lenken"),
        tonFrei ? karte("toene", "Mit Tönen auf der E-Saite lenken")
          : { symbol: "🔒", titel: FLITZER.toene.titel, unter: "Erst „Der F-Ton“ schaffen", zustand: "zu", aktion: () => kommtBald(FLITZER.toene.titel) },
        karte("echo", "Saiten merken und nachspielen"),                                                     /* 8.0.193 */
        karte("ballons", "Ballons mit Saiten platzen lassen"),
        karte("steine", "Steine mit dem Bass stapeln"),
        karte("ampel", "Enten sicher über die Straße bringen"),                                              /* 8.0.195 */
        karte("zauber", "Mit Saiten-Zaubern Schleimis vertreiben"),                                           /* 8.0.196 */
        karte("frosch", "Zupfen = springen, zweimal = doppelt"),                                               /* 8.0.197 */
        karte("huhn", "Hungrige Küken füttern, Mama schlafen lassen"),                                       /* 8.0.198 */
        karte("sterne", "Fallende Sterne mit Saiten fangen"),                                                 /* 8.0.259 */
        karte("maus", "Die Maus vor der Katze retten"),                                                       /* 8.0.260 */
        karte("rakete", "Mit Saiten-Folgen Raketen starten"),                                                 /* 8.0.261 */
      ], gewaehlt);
      modus.unter = true;
    }
    /* 8.0.260: Schwierigkeitsgrade. Level 1 = leere Saiten; das nächste Level öffnet sich mit LEVEL_ZIEL Punkten im
       vorigen (Bestwert je Level unter "<art>@<level>", Level 1 = der alte Bestwert "<art>"). */
    const LEVEL_ZIEL = { echo: 5, steine: 3, frosch: 6, maus: 8, rakete: 4 };
    const bestKey = (art, lv) => (lv > 1 ? `${art}@${lv}` : art);
    const levelFrei = (art) => {
      const best = bestwerte(); let lv = 1;
      while (lv < BASS_LEVEL.length && (best[bestKey(art, lv)] || 0) >= (LEVEL_ZIEL[art] || 10)) lv++;
      return lv;
    };
    function levelWahl(art, gewaehlt = null) {
      stopp();
      const a = INFO(art), best = bestwerte(), frei = levelFrei(art), ziel = LEVEL_ZIEL[art] || 10;
      const spalte = el("div", { class: "ba-seite" }, sagtZeile("froh", `${a.titel}: Welches Level?`));
      inhalt.replaceChildren(spalte);
      hilfe.textContent = HILFE_MENUE;
      modus = kartenMenue(spalte, BASS_LEVEL.map((l) => {
        const zu = l.nr > frei, b = best[bestKey(art, l.nr)];
        const griffe = l.buende ? levelToene(l.buende).join(" ") : "?";
        return zu ? { symbol: "🔒", titel: `Level ${l.nr}: ${l.name}`, unter: `Erst ${ziel} ${a.zeichen} in Level ${l.nr - 1}`, zustand: "zu",
                      aktion: () => kommtBald(`Level ${l.nr}`) }
          : { symbol: ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"][l.nr - 1], titel: `Level ${l.nr}: ${l.name}`,
              unter: `${l.unter} · ${griffe}` + (b ? ` · Bestwert ${a.zeichen} ${b}` : ""), aktion: () => spielStarten(art, l.nr) };
      }), gewaehlt ?? frei - 1);
      modus.unter = true;
      modus.zurueck = () => bassSpiele(SPIEL_REIHE.indexOf(art));
    }
    /* 8.0.193: ein Ablauf für alle Bass-Spiele (Flitzer, Echo, Ballons, Steine) */
    const SPIEL_REIHE = ["saiten", "toene", "echo", "ballons", "steine", "ampel", "zauber", "frosch", "huhn", "sterne", "maus", "rakete"];
    const INFO = (art) => FLITZER[art] ? { ...FLITZER[art], zeichen: "⭐", hilfe: "🎸 Ton spielen = Bahn wechseln · ↑ ↓ · STOP zurück" }
      : { ...(SPIELE[art] || ARCADE[art]), zeichen: (SPIELE[art] || ARCADE[art]).symbol };
    async function spielStarten(art, level = 1) {
      const a = INFO(art);
      const buende = levelBuende(art === "toene" ? 1 : level), toene = levelToene(buende);
      const flaeche = el("div", { class: `bs-flaeche bs-art-${art}` });
      gemalt(flaeche, "bass");
      const rat = el("p", { class: "ba-text", text: a.erklaerung });
      const griffe = level > 1 ? el("p", { class: "ba-griffe", text: "🎸 " + toene.map((t, i) => `${t} = ${griffText(i, buende[i])}`).join(" · ") }) : "";
      seite("froh", `${a.titel} – Level ${level}: Los geht's!`, rat, griffe, flaeche);
      hilfe.textContent = "🎸 Nur mit dem Bass spielen · STOP zurück";        /* 8.0.260: keine Pfeile - nur das Mikro zählt */
      let spiel = null;
      const zurueck = () => (art === "toene" ? bassSpiele(SPIEL_REIHE.indexOf(art)) : levelWahl(art, level - 1));
      const ich = modus = { unter: true, zurueck, taste: () => false };        /* 8.0.260: Fernbedienung/Joypad steuern das Spiel nicht */
      const o = { ende: (e) => spielEnde({ ...e, level }, ich), info: (t) => { rat.textContent = t; }, toene: level > 1 ? toene : undefined };
      const bahnen = art === "saiten" && level > 1 ? toene.map((t, i) => [t, `${t} · ${griffText(i, buende[i])}`]) : null;
      spiel = FLITZER[art] ? flitzer(flaeche, { art, ...o, bahnen })
        : art === "echo" ? saitenEcho(flaeche, { ...o, spiele: (n) => zupfe(SAITEN.find((x) => x.name === n).hz * 2, 0.7) })
        : art === "ballons" ? ballons(flaeche, o) : art === "ampel" ? entenAmpel(flaeche, o)
        : art === "zauber" ? bassZauberin(flaeche, o) : art === "frosch" ? huepfFrosch(flaeche, o)
        : art === "huhn" ? huehnerHof(flaeche, o) : art === "sterne" ? sternenFaenger(flaeche, o)
        : art === "maus" ? maeuseFlucht(flaeche, o) : art === "rakete" ? raketenBadewanne(flaeche, o) : bassSteine(flaeche, o);
      if (level > 1 && !FLITZER[art] && art !== "frosch" && !ARCADE[art]) spiel = mitLevel(spiel, flaeche, toene);   /* 8.0.260 */
      aufraeumen = () => spiel.stopp();                    /* STOP, während das Mikro noch aufgeht: Spiel trotzdem anhalten */
      await hoeren((e) => {
        if (modus !== ich) return;
        if (e.art === "anschlag" && spiel.beiAnschlag) { spiel.beiAnschlag(); return; }      /* 8.0.197: Springen sofort beim Anschlag */
        if (e.art !== "ton") return;
        if (!spiel.beiTon(e.name)) rat.textContent = level > 1 ? `Ich höre ${e.name} – gesucht sind ${toene.join(", ")}.` : `Ich höre ${e.name} – das ist keine leere Saite. ${a.erklaerung}`;
        else if (FLITZER[art]) rat.textContent = a.erklaerung;
      }, (text) => { spiel.stopp(); rat.textContent = `${text} Ohne Mikro geht es hier nicht – stell es im Menü „Mikro einstellen“ ein.`; });
      const alt = aufraeumen;
      aufraeumen = () => { spiel.stopp(); alt?.(); };
    }
    function spielEnde(e, ich) {
      if (modus !== ich) return;
      stopp();
      const art = e.art, a = INFO(art);
      const punkte_ = e.punkte ?? e.sterne;
      const lv = e.level || 1, key = bestKey(art, lv), freiVorher = levelFrei(art);
      const best = bestwerte(), neu = punkte_ > (best[key] || 0);
      if (neu) { best[key] = punkte_; try { localStorage.setItem(persoenlich(BEST_SCHLUESSEL), JSON.stringify(best)); } catch (_) { /* voll */ } }
      if (neu && punkte_) konfetti(box);
      const satz = FLITZER[art] ? (e.geschafft ? `Geschafft! ⭐ ${punkte_} Sterne gesammelt!` : `Autsch, die Steine! Aber ⭐ ${punkte_} Sterne!`)
        : art === "echo" ? `Du hast dir ${punkte_} ${punkte_ === 1 ? "Saite" : "Saiten"} gemerkt!`
        : art === "ballons" ? `🎈 ${punkte_} Ballons geplatzt!`
        : art === "huhn" ? `🐣 ${punkte_} Küken satt gemacht!`
        : ARCADE[art] ? ARCADE[art].ende(punkte_)
        : art === "frosch" ? `🐝 ${punkte_} ${punkte_ === 1 ? "Fliege" : "Fliegen"} gefangen!`
        : art === "zauber" ? `✨ ${punkte_} ${punkte_ === 1 ? "Schleimi" : "Schleimis"} weggezaubert!`
        : art === "ampel" ? `🦆 ${punkte_} ${punkte_ === 1 ? "Ente" : "Enten"} sicher über die Straße gebracht!`
        : `🧱 ${punkte_} ${punkte_ === 1 ? "Reihe" : "Reihen"} geschafft!`;
      seite(punkte_ ? "jubel" : "froh", satz,
        el("p", { class: "witz", text: a.titel }),
        el("p", { class: "ba-text", text: (neu && punkte_ ? `🏆 Neuer Bestwert in Level ${lv}: ${a.zeichen} ${punkte_}` : `Bestwert Level ${lv}: ${a.zeichen} ${best[key] || 0}`) +
          (levelFrei(art) > freiVorher ? ` · 🔓 Level ${levelFrei(art)} ist frei!` : "") }));
      hilfe.textContent = "🎸 Zupfen oder OK · Pfeile wählen · STOP zurück";
      freiesMenue(inhalt.querySelector(".ba-seite"), [
        { text: "🔁 Nochmal", aktion: () => spielStarten(art, lv) },
        ...(art !== "toene" ? [{ text: "📶 Level wählen", aktion: () => levelWahl(art, lv - 1) }] : []),
        { text: "🎮 Andere Spiele", aktion: () => bassSpiele(SPIEL_REIHE.indexOf(art)) },
        { text: "🏠 Zum Menü", aktion: hauptmenue },
      ]);
    }

    async function ladeStand() {
      try { stand = await api.hole("/api/bass-abenteuer"); } catch (e) { protokoll("/api/bass-abenteuer")(e); }
      return stand;                      /* bei einem Fehler bleibt der letzte bekannte Stand */
    }

    /* ---------------------------------------------------- Mikro einstellen (einmessen) */
    function mikroEinstellen(danach = null) {
      const fortschritt = el("div", { class: "ba-pegel ba-fortschritt" }, el("span"));
      const text = el("p", { class: "witz", text: "Drück OK, dann höre ich ganz genau hin." });
      const info = el("p", { class: "leise", text: stand?.mikro ? `Zuletzt eingestellt: ${new Date(stand.mikro.zeit).toLocaleDateString("de-DE")}` :
        "Das musst du nur einmal machen – oder wenn das Mikro an einem anderen Platz steht." });
      seite("froh", "Stell das Mikro nah an deinen Bass. Dann messen wir zusammen!", text, fortschritt, info);
      hilfe.textContent = "OK los · STOP zurück";
      let laeuft = false, fertig = false;
      const ich = modus = { unter: true, taste(t) {
        if ((t === "Enter" || t === " ") && fertig && danach) { danach(); return true; }
        if ((t === "Enter" || t === " ") && !laeuft) { messen(); return true; }
        return false;
      } };
      const balken = (a) => { fortschritt.firstChild.style.width = `${Math.round(Math.max(0, Math.min(1, a)) * 100)}%`; };

      async function messen() {
        laeuft = true;
        const werte = [], toene = [];
        let phase = "anlauf";
        const g = await hoeren((e) => {
          if (e.art === "pegel" && e.roh > 1e-5) werte.push({ phase, roh: e.roh });
          else if (e.art === "ton" && phase === "zupfen") toene.push(e.name);
        });
        if (!g || modus !== ich) { laeuft = false; return; }
        const warte = async (ms, ph, satz) => {
          phase = ph; text.textContent = satz;
          const start = performance.now();
          while (performance.now() - start < ms && modus === ich) {
            balken((performance.now() - start) / ms);
            if (ph === "zupfen" && toene.length && werte.filter((w) => w.phase === "zupfen").length > 25) break;
            await new Promise((ok) => setTimeout(ok, 100));
          }
        };
        await warte(800, "anlauf", "🎤 Das Mikro startet …");
        await warte(2000, "still", "🤫 Ganz still sein …");
        const still = werte.filter((w) => w.phase === "still").map((w) => w.roh).sort((a, b) => a - b);
        const grund = still[Math.floor(still.length / 2)] || 0;
        await warte(8000, "zupfen", "🎸 Jetzt die E-Saite zupfen – die dickste – und klingen lassen!");
        g.stopp();
        aufraeumen = null;
        if (modus !== ich) return;
        const laut = werte.filter((w) => w.phase === "zupfen" && w.roh > grund * 2).map((w) => w.roh).sort((a, b) => a - b);
        const anschlag = laut[Math.floor(laut.length * 0.8)] || 0;
        laeuft = false;
        balken(0);
        if (!still.length) { text.textContent = "Vom Mikro kam noch nichts an. Drück OK und probier es nochmal."; ton("fehler"); return; }
        if (laut.length < 4) {
          text.textContent = "Der Bass ist noch etwas leise. Stell das Mikro näher an den Bass oder den Verstärker – dann OK.";
          ton("fehler");
          return;
        }
        try {
          stand = await api.sende("/api/bass-abenteuer/mikro", { grund, anschlag });
        } catch (e) { text.textContent = e.message; ton("fehler"); return; }
        if (modus !== ich) return;
        const gehoert = toene[0];
        text.textContent = gehoert === "E" ? "Ich höre dich! Das war ein E. 🎉"
          : gehoert ? `Ich höre dich! Ich habe ein ${gehoert} gehört – vielleicht ist der Bass verstimmt. Unter „🎚️ Bass stimmen“ im Menü stimmen wir ihn zusammen.`
          : "Ich höre dich! Den Ton konnte ich noch nicht genau erkennen – zupf in den Missionen schön kräftig.";
        fertig = true;
        info.textContent = danach ? "Fertig! Drück OK – dann geht es los." : "Fertig! Drück STOP für das Menü – oder OK, um nochmal zu messen.";
        hilfe.textContent = danach ? "OK weiter · STOP zurück" : "OK nochmal · STOP zurück";
        ton("sieg");
      }
    }

    /* ---------------------------------------------------- Missionen */
    const missionVon = (id) => stand?.missionen.find((m) => m.id === id);
    const SAITE_TIPP = { E: "die dickste Saite", A: "die zweite von oben", D: "die zweite von unten", G: "die dünnste Saite" };

    /** 9.0.6: Bass-Mission des Tages - der Server wählt sie aus (abwechselnd neu und zum Auffrischen) */
    async function tagesMission() {
      const vorher = modus;
      if (!(await ladeStand())) { kommtNichts(); return; }
      if (modus !== vorher) return;
      const q = stand.tagesmission, m = q && missionVon(q.id);
      if (!m) { weiterlernen(); return; }
      if (!stand.mikro && m.typ !== "kennenlernen") { weiterlernen(); return; }      /* erst das Mikro einstellen */
      missionStart(m, !q.neu);
    }
    async function weiterlernen() {
      const vorher = modus;
      if (!(await ladeStand())) { kommtNichts(); return; }
      if (modus !== vorher) return;                                  /* inzwischen weitergedrückt */
      const m = missionVon(stand.naechste.id);
      if (!stand.mikro && m.typ !== "kennenlernen") {
        mikroEinstellen(() => missionStart(m));
        hilfe.textContent = "OK los · STOP zurück";
        inhalt.querySelector(".ba-blase").textContent = "Bevor es losgeht, stellen wir dein Mikro ein!";
        return;
      }
      missionStart(m, stand.naechste.grund === "wiederholen");
    }

    function kommtNichts() {
      seite("traurig", "Ich komme gerade nicht an deinen Lernstand.", el("p", { class: "leise", text: "Probier es gleich noch einmal." }));
      hilfe.textContent = "STOP zurück";
      modus = { unter: true, taste: () => false };
    }

    async function regionen() {
      const vorher = modus;
      if (!(await ladeStand())) { kommtNichts(); return; }
      if (modus !== vorher) return;                                  /* inzwischen weitergedrückt */
      seite("froh", "Wohin geht die Reise?");
      hilfe.textContent = HILFE_MENUE;
      const karten = stand.regionen.map((r) => {
        const ms = stand.missionen.filter((m) => m.region === r.id);
        const geschafft = ms.filter((m) => m.geschafft).length;
        const frei = ms.some((m) => m.frei);
        if (r.bald) return { symbol: "🔒", titel: r.name, unter: "Kommt bald", zustand: "zu", aktion: () => kommtBald(r.name) };
        if (!frei) {
          const vorher = missionVon(ms[0]?.voraus[0]);
          return { symbol: r.symbol, titel: r.name, unter: `🔒 Erst „${vorher?.titel || "die Mission davor"}“ schaffen`, zustand: "zu",
                   aktion: () => { api.hinweis(`Erst „${vorher?.titel || "die Mission davor"}“ schaffen!`); ton("fehler"); } };
        }
        return { symbol: r.symbol, titel: r.name, anteil: geschafft / ms.length,
                 unter: geschafft === ms.length ? (ms.length === 1 ? "✅ Geschafft" : `✅ Alle ${ms.length} geschafft`) : `${geschafft} von ${ms.length} geschafft`,
                 zustand: geschafft === ms.length ? "fertig" : "", aktion: () => missionsListe(r) };
      });
      const offen = stand.regionen.findIndex((r) => stand.missionen.some((m) => m.region === r.id && m.frei && !m.geschafft));
      modus = kartenMenue(inhalt.querySelector(".ba-seite"), karten, Math.max(0, offen));
      modus.unter = true;
    }

    function missionsListe(region) {
      const ms = stand.missionen.filter((m) => m.region === region.id);
      seite("froh", region.name);
      hilfe.textContent = HILFE_MENUE;
      modus = kartenMenue(inhalt.querySelector(".ba-seite"), ms.map((m) => ({
        symbol: m.geschafft ? "✅" : m.frei ? "▶️" : "🔒", titel: m.titel,
        unter: missionKurz(m) + (m.abschluesse > 1 ? ` · ${m.abschluesse}× geschafft` : ""),
        zustand: m.geschafft ? "fertig" : m.frei ? "jetzt" : "zu",
        aktion: () => {
          if (!m.frei) { api.hinweis(`Erst „${missionVon(m.voraus[0])?.titel || "die Mission davor"}“ schaffen!`); ton("fehler"); return; }
          missionStart(m);
        },
      })), Math.max(0, ms.findIndex((m) => m.frei && !m.geschafft)));
      modus.unter = true;
      modus.zurueck = regionen;
    }

    /** 8.0.181: eine Zeile, worum es in einer Mission geht (Missionsliste) */
    function missionKurz(m) {
      if (m.typ === "kennenlernen") return "🎸 Irgendeine Saite zupfen";
      if (m.typ === "mix") return "🎲 Alle vier Saiten durcheinander";
      if (m.typ === "rhythmus" && m.toene) return `🥁 ${m.tempo} pro Minute · ${m.toene.slice(0, 8).map((t) => (t === "-" ? "–" : t)).join(" ")}`;
      if (m.typ === "rhythmus") return `🥁 ${m.tempo} Schläge pro Minute · ${[...m.muster].slice(0, 8).map((z) => (z === "x" ? "●" : "○")).join("")}`
        + (m.ziel !== "*" ? ` · ${m.ziel}-Saite` : "");
      if (m.typ === "griff") {
        const orte = [...new Set(m.ziele)].map((z) => { const g = griffVon(m, z); return g ? `${z}: ${griffText(g)}` : z; });
        return "☝️ " + orte.join(" · ");
      }
      return "🎯 " + m.ziele.join(" · ");
    }

    /** 1 Begrüßung + Erklärung → 2 kurz vorspielen → 3 üben (Mikro) → 4 Abschluss → 5 nächste Mission vorschlagen */
    function missionStart(m, wiederholen = false) {
      if (m.typ === "rhythmus") { rhythmusStart(m, wiederholen); return; }
      const saiten = saitenAnzeige({ mitPegel: false, buende: m.typ === "griff" });
      const erklaerung = m.typ === "griff"
        ? "Drück die Saite mit der Fingerspitze kurz hinter dem Bundstäbchen herunter – der Punkt zeigt dir, wo. Mit der anderen Hand zupfst du. Ich spiele dir jeden Ton vor."
        : m.typ === "kennenlernen"
        ? "Dein Bass hat vier Saiten: E, A, D und G. Die dickste heißt E und klingt am tiefsten. Zupf mit einem Finger einfach irgendeine Saite!"
        : m.typ === "mix" ? "Ich sage dir eine Saite – du spielst sie. Schau dir die Saiten unten an, wenn du nicht sicher bist."
          : `Spiel ${m.ziele.length}-mal die gesuchte Saite. Ich spiele sie dir vorher einmal vor.`;
      seite("froh", wiederholen ? `Lass uns „${m.titel}“ noch einmal gemeinsam üben.` : m.franzi,
        el("p", { class: "witz", text: m.titel }), el("p", { class: "ba-text", text: erklaerung }), saiten.knoten,
        el("p", { class: "leise", text: "🎸 Zupf eine Saite, wenn du bereit bist – oder drück OK." + (stand?.mikro ? "" : " Tipp: Unter „Mikro einstellen“ hört Franzi dich noch besser.") }));
      if (m.typ === "griff") {
        const g = griffVon(m, m.ziele[0]);
        saiten.leuchte(g.saite);
        requestAnimationFrame(() => saiten.griff(g.saite, g.bund));       /* erst wenn die Seite steht, kennt sie die Höhen */
      } else if (m.typ !== "kennenlernen") saiten.leuchte(m.ziele[0]);
      hilfe.textContent = "🎸 Zupfen oder OK: Los · STOP zurück";
      const ich = modus = { unter: true, taste(t) { if (t === "Enter" || t === " ") { missionUeben(m); return true; } return false; } };
      freihaendig(ich, () => missionUeben(m));                                    /* 8.0.188 */
    }

    async function missionUeben(m) {
      const ziele = m.typ === "mix" ? [...m.ziele].sort(() => Math.random() - 0.5) : [...m.ziele];
      const gesucht = el("div", { class: "ba-gross" });
      const gehoert = el("div", { class: "ba-gehoert", text: "Ich höre: –" });
      const rueck = el("p", { class: "ba-text" });
      const schritte = el("div", { class: "ba-schritte" }, ...ziele.map(() => el("span")));
      const saiten = saitenAnzeige({ buende: m.typ === "griff" });
      const wo = el("p", { class: "ba-text ba-wo" });
      seite("froh", "", schritte, gesucht, wo, gehoert, rueck, saiten.knoten);
      const blase = inhalt.querySelector(".ba-blase");
      hilfe.textContent = m.typ === "kennenlernen" ? "Zupf eine Saite · STOP zurück" : "OK Ton nochmal vorspielen · STOP zurück";
      const r = { nr: 0, treffer: 0, versuche: 0, je: {}, pause: false, ende: false, taubBis: 0, daneben: {} };
      const hoechst = ziele.length * 6;
      const ziel = () => ziele[r.nr];
      const griff = () => griffVon(m, ziel());
      const zielSaite = () => griff()?.saite || null;
      const vorspielen = () => { const g = griff(); if (g) { zupfe(g.hz * 2, 1.6); r.taubBis = performance.now() + TAUB_MS; } };
      const zeigeAufgabe = () => {
        const z = ziel(), g = griff();
        blase.textContent = z === "*" ? "Zupf irgendeine Saite!" : m.typ === "griff" ? `Spiele ein ${z}!` : `Spiele die ${z}-Saite!`;
        gesucht.textContent = z === "*" ? "🎸" : z;
        wo.textContent = m.typ === "griff" && g ? griffText(g) : "";
        saiten.leuchte(zielSaite());
        if (m.typ === "griff") saiten.griff(g.saite, g.bund);
        [...schritte.children].forEach((k, i) => { k.className = i < r.nr ? "ok" : i === r.nr ? "jetzt" : ""; });
        punkte.textContent = `Aufgabe ${Math.min(r.nr + 1, ziele.length)}/${ziele.length}`;
      };
      const ich = modus = { unter: true, taste(t) {
        if ((t === "Enter" || t === " ") && !r.ende) { vorspielen(); return true; }
        return false;
      }, zurueck: () => { abschicken(m, r, true); hauptmenue(); } };
      zeigeAufgabe();
      const g = await hoeren((e) => {
        if (modus !== ich || r.pause || r.ende) return;
        if (e.art !== "pegel" && performance.now() < r.taubBis) return;  /* 8.0.179: Franzis Vorspielen zählt nicht */
        if (e.art === "pegel") { saiten.pegel(e.laut); if (e.laut < 0.05) saiten.leuchte(zielSaite()); return; }
        if (e.art === "unsicher") { rueck.textContent = "Ich höre dich, aber nicht deutlich. Zupf kräftig und lass die Saite klingen."; return; }
        if (e.art !== "ton") return;
        const z = ziel();
        gehoert.textContent = `Ich höre: ${e.name}`;
        if (r.versuche < hoechst) {
          r.versuche++;
          if (z !== "*") { r.je[z] = r.je[z] || [0, 0]; r.je[z][1]++; }
        }
        if (z === "*" || e.name === z) {
          r.treffer++;
          if (z !== "*") r.je[z][0]++;
          ton("sieg");
          saiten.leuchte(leereSaite(e.name) ? e.name : null);
          rueck.textContent = z === "*" ? `Super! Das war ${leereSaite(e.name) ? `die ${e.name}-Saite` : `ein ${e.name}`}!`
            : m.typ === "griff" ? `Super! Das war ein ${z}!` : `Super! Du hast die ${z}-Saite gefunden!`;
          r.nr++;
          r.pause = true;
          setTimeout(() => {
            if (modus !== ich) return;
            r.pause = false;
            if (r.nr >= ziele.length) { r.ende = true; aufraeumen?.(); aufraeumen = null; abschluss(m, r); return; }
            zeigeAufgabe();
            if (ziele[r.nr] !== ziele[r.nr - 1]) vorspielen();
          }, 1100);
        } else {
          ton("ok");
          const g = griff();
          if (m.typ === "griff") {
            rueck.textContent = g.bund && e.name === g.saite
              ? `Das war die leere ${g.saite}-Saite. Drück mit einem Finger den ${g.bund}. Bund und zupf nochmal.`
              : `Das war ein ${e.name}. Gesucht ist ${z}: ${griffText(g)}.`
                + (g.bund && e.name !== g.saite ? " Drück fest und nah am Bundstäbchen." : "");
            return;
          }
          /* 8.0.179: einen Halbton daneben, zweimal hintereinander → die Saite ist wohl verstimmt */
          const ab = halbtoeneDaneben(e.hz, g?.hz);
          r.daneben[z] = Math.abs(ab) === 1 ? (r.daneben[z] || 0) + 1 : 0;
          if (r.daneben[z] >= 2 && leereSaite(z)) {
            rueck.textContent = `Ich glaube, deine ${z}-Saite ist verstimmt – sie klingt etwas zu ${ab < 0 ? "tief" : "hoch"}. `
              + "Frag Mama oder Papa, ob ihr sie zusammen nachstimmt (im Menü unter „🎚️ Bass stimmen“). Dann geht es weiter!";
            return;
          }
          rueck.textContent = leereSaite(e.name)
            ? `Das war die ${e.name}-Saite. Gesucht ist die ${z}-Saite – ${SAITE_TIPP[z]}. Versuch es noch einmal ganz in Ruhe.`
            : `Das war schon nah dran (${e.name}). Spiel die ${z}-Saite, ohne zu greifen – ${SAITE_TIPP[z]}.`;
        }
      });
      if (g && ziel() !== "*") vorspielen();
    }

    /** Ergebnis an den Server. abbruch: nur Übung zählen (wenn überhaupt gespielt). */
    async function abschicken(m, r, abbruch = false) {
      if (abbruch && !r.versuche) return null;
      if (m.eigen) { eigenBest(m, r.treffer); return { eigen: true }; }        /* 8.0.192: eigene Linien zählen nicht als Mission */
      const je = Object.fromEntries(Object.entries(r.je).filter(([z]) => leereSaite(z)));    /* nur E, A, D, G zählen je Saite */
      /* 8.1: Sticker „Griffbrett-Kennerin“ (vorher Musik-Akademie) - gefundene Griff-Töne zählen über alle Tage */
      if (m.typ === "griff" && r.treffer && !abbruch) api.sende("/api/erfolg", { art: "griffbrett", wert: r.treffer }).catch(protokoll("/api/erfolg"));
      try {
        const antwort = await api.sende("/api/bass-abenteuer/ergebnis", { mission: m.id, treffer: Math.min(r.treffer, m.bestehen), versuche: r.versuche, je_ziel: je });
        if (antwort && antwort.missionen) stand = antwort;
        return antwort;
      } catch (e) { protokoll("/api/bass-abenteuer/ergebnis")(e); return null; }
    }

    async function abschluss(m, r) {
      punkte.textContent = "";
      const vorher = modus;
      const antwort = await abschicken(m, r);
      if (modus !== vorher) return;                                  /* inzwischen STOP gedrückt */
      const e = antwort?.ergebnis;
      const probe = antwort && !e && !antwort.eigen;
      konfetti(box);
      ton("sieg");
      const zeilen = [el("p", { class: "witz", text: `🎉 ${m.titel} – geschafft!` })];
      if (e?.punkte) zeilen.push(el("p", { class: "ba-text", text: `+${e.punkte} Punkte · zusammen ${stand.punkte}` }));
      if (e?.diamanten) zeilen.push(el("p", { class: "ba-text", text: `+${e.diamanten} 💎 für dich!` }));                /* 9.0.6 */
      for (const st of e?.sticker || []) zeilen.push(el("p", { class: "ba-text", text: `Neuer Sticker: ${st.symbol} ${st.name}` }));
      if (probe) zeilen.push(el("p", { class: "leise", text: "Probelauf – es wird nichts gespeichert." }));
      if (!antwort) zeilen.push(el("p", { class: "leise", text: "Speichern hat gerade nicht geklappt – beim nächsten Mal wieder." }));
      const naechste = stand && missionVon(stand.naechste.id);
      seite("jubel", r.versuche > r.treffer + 2 ? "Super, du bist drangeblieben!" : "Wow, das hast du toll gemacht!", ...zeilen);
      const spalte = inhalt.querySelector(".ba-seite");
      const wahl = [];
      if (naechste && naechste.id !== m.id && !probe && !m.eigen) wahl.push({ text: `▶️ Weiter: ${naechste.titel}`, aktion: () => missionStart(naechste, stand.naechste.grund === "wiederholen") });
      wahl.push({ text: "🔁 Nochmal", aktion: () => missionStart(missionVon(m.id) || m) },
        m.eigen ? { text: "🎼 Anderer Song", aktion: () => eigeneLinien(m.nr || 0) } : { text: "🏠 Zum Menü", aktion: hauptmenue });
      hilfe.textContent = "🎸 Zupfen oder OK · Pfeile wählen · STOP zurück";
      freiesMenue(spalte, wahl, wahl.length === 3 ? 8 : 0);                      /* 8.0.188: „Weiter“ läuft von selbst */
    }

    /* ---------------------------------------------------- Rhythmus-Missionen (8.0.175) */
    /** 8.0.200: `teilung` Schritte je Schlag; lange Songs bekommen kleine Felder (passt sonst nicht auf den Bildschirm) */
    function musterLeiste(muster, toene = null, teilung = 1) {
      const klein = muster.length > 24;
      return el("div", { class: "ba-muster" + (toene ? " ba-mit-toenen" : "") + (klein ? " klein" : "") }, ...[...muster].map((z, i) =>
        el("span", { class: (z === "x" ? "zupf" : "pause") + (i && i % (4 * teilung) === 0 ? " takt" : i && i % teilung === 0 ? " schlag" : ""),
          text: z === "x" ? (toene ? toene[i] : String((Math.floor(i / teilung) % 4) + 1)) : "–" })));
    }
    /** 8.0.183: welcher Ton auf Schlag i gespielt werden soll ("*" = egal) */
    const tonAuf = (m, i) => (m.toene ? m.toene[i] : m.ziel);

    function rhythmusStart(m, wiederholen = false, tempo = m.tempo) {
      const ziel = m.ziel === "*" ? "eine Saite" : `die ${m.ziel}-Saite`;
      seite("froh", wiederholen ? `Lass uns „${m.titel}“ noch einmal gemeinsam üben.` : m.franzi,
        el("p", { class: "witz", text: m.titel }),
        el("p", { class: "ba-text", text: m.toene
          ? "Erst zählen die Lampen einen Takt vor. Dann zupfst du immer, wenn der runde Knopf am Zupf-Tor aufleuchtet."
          : `Erst zählen die Lampen einen Takt vor. Dann zupfst du ${ziel} immer, wenn die Knöpfe am Zupf-Tor aufleuchten.` }),
        musterLeiste(m.muster, m.toene, m.teilung || 1),
        el("p", { class: "leise", text: `${tempo} Schläge pro Minute · 🎸 Zupf eine Saite, wenn du bereit bist – oder drück OK.` }));
      hilfe.textContent = "🎸 Zupfen oder OK: Los · Pfeile wählen · STOP zurück";
      const langsam = Math.max(40, Math.round(m.tempo * 0.75));                   /* 9.1: erst hören, erst langsam */
      freiesMenue(inhalt.querySelector(".ba-seite"), [
        { text: "🎸 Los geht's", aktion: () => rhythmusUeben(m, tempo) },
        { text: "🎧 Erst anhören", aktion: () => songAnhoeren(m, tempo) },
        ...(langsam < tempo ? [{ text: `🐢 Langsam (${langsam})`, aktion: () => rhythmusUeben(m, langsam) }] : []),
      ]);
    }

    function klick(ac, wann, betont) {
      const osz = ac.createOscillator(), g = ac.createGain();
      osz.frequency.value = betont ? 2400 : 1900;               /* hoch: der Bass-Filter der Anschlag-Erkennung hört ihn kaum */
      g.gain.setValueAtTime(0.0001, wann);
      g.gain.exponentialRampToValueAtTime(0.22, wann + 0.003);
      g.gain.exponentialRampToValueAtTime(0.0001, wann + 0.04);
      osz.connect(g).connect(ac.destination);
      osz.start(wann); osz.stop(wann + 0.05);
    }

    /** 8.0.281: Aufnahme eines Band-Songs abspielen - unten herum gefiltert (Bass und Kick der Aufnahme raus), damit das
        Mikrofon den Bass des Kindes hört. Gibt { beginn (ac-Zeit von Sekunde 0 der Aufnahme), stopp() } oder null. */
    async function bandStarten(ac, url) {
      const audio = new Audio();
      audio.preload = "auto";
      audio.src = url;
      try {
        await new Promise((ok, fehler) => {
          audio.addEventListener("canplaythrough", ok, { once: true });
          audio.addEventListener("error", () => fehler(new Error("Aufnahme fehlt")), { once: true });
          setTimeout(ok, 10000);
        });
        let knoten = ac.createMediaElementSource(audio);
        for (let i = 0; i < 3; i++) {                              /* 36 dB/Oktave unter 220 Hz */
          const f = ac.createBiquadFilter(); f.type = "highpass"; f.frequency.value = 220; f.Q.value = 0.707;
          knoten.connect(f); knoten = f;
        }
        const laut = ac.createGain(); laut.gain.value = 0.85;
        knoten.connect(laut).connect(ac.destination);
        await audio.play();
        await new Promise((ok) => { if (audio.currentTime > 0) ok(); else audio.addEventListener("timeupdate", ok, { once: true }); });
        return {
          beginn: ac.currentTime - audio.currentTime,              /* ac-Zeit, zu der Sekunde 0 der Aufnahme lief */
          dauer: Number.isFinite(audio.duration) ? audio.duration : 0,
          stopp() {
            laut.gain.setTargetAtTime(0, ac.currentTime, 0.4);
            setTimeout(() => { audio.pause(); audio.removeAttribute("src"); audio.load(); }, 1500);
          },
        };
      } catch (e) {
        protokoll("/api/band-song-audio")(e);
        audio.pause();
        return null;
      }
    }

    /* ---------------------------------------------------- 8.0.264: Bass-Bühne - Songs mit Band, drei Stufen, Sterne */
    const BUEHNE_SCHLUESSEL = "ff-bass-buehne";
    let buehneZiel = api.song || 0, buehneAb = 0;
    const buehneBest = () => { try { return JSON.parse(localStorage.getItem(persoenlich(BUEHNE_SCHLUESSEL)) || "{}"); } catch (_) { return {}; } };
    const STUFEN_BUEHNE = [
      { id: "leicht", symbol: "🟢", titel: "Leicht", unter: "Nur der Takt zählt – jede Saite ist richtig" },
      { id: "mittel", symbol: "🟡", titel: "Mittel", unter: "Die richtige leere Saite (ohne Greifen)" },
      { id: "profi", symbol: "🔴", titel: "Profi", unter: "Der richtige Ton mit Griff" },
    ];
    const sterneText = (n) => "⭐".repeat(n) + "🌑".repeat(3 - n);   /* 🌑 = noch kein Stern */
    /* 8.0.284: Band-Songs nach und nach freischalten - der erste ist frei, jeder weitere ab ⭐⭐ beim Song davor.
     * 8.0.285: Spaß-Fassungen (b.spass, z. B. NDH/Soul) stehen außerhalb der Reihe: frei, sobald das Kind den Song kann (⭐⭐ bei einem
     * normalen Song mit derselben Linie), und sie laufen ohne Sterne und Wertung - einfach mitspielen, auch wenn es nicht
     * ganz genau passt. */
    /* 8.1: Band-Songs mit Stufen (🌱 Grundton → 🎸 Groove → 🔥 Profi-Linie) - jede Stufe ist eine eigene Karte; die nächste
     * Stufe geht ab ⭐⭐ in der vorigen auf, der nächste Song ab ⭐⭐ in der ersten Stufe des vorigen Songs. Spaß-Fassungen
     * hängen an der Song-Familie (gruppe). */
    const familie = (b) => b.gruppe || b.linie;
    /* 8.0.314: Spaß-Fassungen sind sofort frei (Wunsch der Eltern) - sie zählen ja nicht, sie machen nur Lust aufs Spielen */
    const spassFrei = () => true;
    const BAND_FREI_STERNE = 2;
    let bandReihe = [], bandSongsAlle = [];
    const bandSterne = (best, id) => Math.max(0, ...STUFEN_BUEHNE.map((x) => best[`band-${id}@${x.id}`] || 0));
    const bandVorher = (nr) => {                            /* wessen ⭐⭐ öffnet diese Karte? */
      const b = bandReihe[nr];
      if (b?.stufe) return bandReihe.find((x) => x.song === b.song && x.stufe === b.stufe - 1) || null;
      for (let i = nr - 1; i >= 0; i--) if (!bandReihe[i].stufe && Boolean(bandReihe[i].leicht) === Boolean(b?.leicht)) return bandReihe[i];   /* 9.3: leichte Songs haben ihre eigene Reihe */
      return null;
    };
    const bandFrei = (best, nr) => { const v = nr > 0 ? bandVorher(nr) : null; return !v || bandSterne(best, v.id) >= BAND_FREI_STERNE; };
    const bandName = (b) => (b.stufe_name ? `${b.titel} · ${b.stufe_name}` : b.titel);
    /* 8.0.309: Bühne als Setlist - eine Zeile je Song (Song-Familie), daneben die Stufen und Spaß-Fassungen als Knöpfe.
     * ↑↓ Song, ←→ Stufe/Fassung, OK spielen; unten sagt eine Zeile, was der gewählte Knopf ist (oder was ihn aufschließt).
     * Vorher je Stufe und Fassung eine große Karte - mit 18 Band-Songs waren das über 30 Karten. Freischalt-Regeln unverändert. */
    const klammer = (t) => (/\(([^()]+)\)\s*$/.exec(t || "") || [])[1] || "";
    const ohneKlammer = (t) => String(t || "").replace(/\s*\([^()]*\)\s*$/, "").trim();
    async function buehne(gewaehlt = 0) {
      gewaehlt = gewaehlt || buehneZiel;                                               /* v9: Song aus dem Übungsplan vorwählen */
      buehneZiel = 0;
      stopp();
      hilfe.textContent = "↑↓ Song · ←→ Stufe · OK spielen · STOP zurück";
      const ich = modus = { unter: true, taste: () => false };
      let linien = null, bandSongs = [];
      try { linien = (await api.hole("/api/bass-linien")).linien; } catch (e) { protokoll("/api/bass-linien")(e); }
      try { bandSongs = (await api.hole("/api/band-songs")).songs || []; } catch (e) { protokoll("/api/band-songs")(e); }   /* 8.0.281 */
      if (modus !== ich) return;
      if (!linien?.length) { seite("froh", "Hm, die Songs laden gerade nicht.", el("p", { class: "leise", text: "Versuch es gleich noch einmal." })); hilfe.textContent = "STOP zurück"; return; }
      const nurLinien = linien.filter((l) => !l.band);                                  /* 8.1: Stufen gehören zu ihrem Band-Song */
      const best = buehneBest();
      bestwerteMelden(best, linien, bandSongs);
      /* 8.0.281: Band-Songs (echte Aufnahme) zuerst - die Linie kommt aus „Meine Songs“ oder dem Paket, die Aufnahme spielt die Band */
      const mitBand = bandSongs.map((b) => ({ b, l: linien.find((l) => l.id === b.linie) })).filter((x) => x.l);
      bandReihe = mitBand.filter((x) => !x.b.spass).map((x) => x.b);
      bandSongsAlle = mitBand.map((x) => x.b);
      const reiheFrei = (b) => bandFrei(best, bandReihe.indexOf(b));
      const songVon = (l, schluessel, titel, tempo) => ({ id: `buehne-${schluessel}`, linie: schluessel, eigen: true, typ: "rhythmus", titel, ziel: "*",
        muster: l.muster, toene: l.toene, griffe: l.griffe, schritte: l.schritte, tempo, teilung: l.teilung || 1, nr: schluessel });
      const sterneVon = (schluessel) => Math.max(0, ...STUFEN_BUEHNE.map((x) => best[`${schluessel}@${x.id}`] || 0));

      /* Knopf für einen Band-Song (Stufe, Fassung oder Spaß-Fassung) */
      const familien = new Map();
      for (const x of mitBand) {
        const f = familie(x.b);
        if (!familien.has(f)) familien.set(f, []);
        familien.get(f).push(x);
      }
      const titelVon = (b) => { const alle = familien.get(familie(b)) || [], erster = (alle.find((x) => !x.b.spass) || alle[0])?.b || b;
        return erster.gruppe || ohneKlammer(erster.titel) || erster.titel; };
      const bandKnopf = ({ b, l }) => {
        const schluessel = `band-${b.id}`, sterne = sterneVon(schluessel);
        const song = songVon(l, schluessel, bandName(b), b.tempo);
        if (b.spass) {
          const grund = bandReihe.find((x) => familie(x) === familie(b) && !x.stufe);
          const name = klammer(b.titel) || b.titel;
          if (!spassFrei(best, b)) {
            return { id: schluessel, symbol: "🎉", name, zustand: "zu", info: `🔒 ${name}: erst ⭐⭐ bei „${grund?.titel || "dem Song"}“`,
              aktion: () => { api.hinweis(`Spiel erst „${grund?.titel || "den Song"}“ mit ⭐⭐ – dann gibt es diese Fassung zum Spaß dazu!`); ton("fehler"); } };
          }
          return { id: schluessel, symbol: "🎉", name, zustand: "spass", info: `🎉 ${b.titel} – zum Spaß, ohne Sterne, einfach mitrocken`,
            aktion: () => rhythmusUeben({ ...buehneSong(mitAufnahme(song, b), "leicht"), spass: true }, song.tempo) };
        }
        const symbol = b.stufe_name ? [...b.stufe_name][0] : "🤘";
        const name = b.stufe_name ? b.stufe_name.replace(/^\S+\s*/, "") : klammer(b.titel) || (b.titel === titelVon(b) ? "Mit Band" : b.titel);
        if (!reiheFrei(b)) {
          const vorher = bandName(bandVorher(bandReihe.indexOf(b)));
          return { id: schluessel, symbol, name, zustand: "zu", info: `🔒 ${name}: erst ⭐⭐ bei „${vorher}“`,
            aktion: () => { api.hinweis(`Spiel erst „${vorher}“ mit ⭐⭐ – dann geht das hier auf!`); ton("fehler"); } };
        }
        return { id: schluessel, symbol, name, sterne, zustand: sterne >= BAND_FREI_STERNE ? "fertig" : "",
          info: `${symbol} ${name} · mit echter Band · ${Math.round(b.tempo)} pro Minute` + (sterne ? ` · ${sterneText(sterne)}` : " · noch keine Sterne"),
          aktion: () => buehneStufe(mitAufnahme(song, b)) };
      };
      const reihen = [];
      for (const [f, alle] of familien) {
        const normal = alle.filter((x) => !x.b.spass), spass = alle.filter((x) => x.b.spass);
        const erster = (normal[0] || alle[0]).b;
        const titel = titelVon(erster);
        const stufen = normal.filter((x) => x.b.stufe_name).length;
        reihen.push({ gruppe: erster.leicht ? "🌱 Leichte Songs – nur leere Saiten" : "🤘 Mit echter Band", symbol: erster.leicht ? "🌱" : "🤘", titel, f,
          unter: [stufen ? `${stufen} Stufen` : "", spass.length ? `${spass.length} Spaß-Fassung${spass.length > 1 ? "en" : ""}` : "", `${Math.round(erster.tempo)}/min`].filter(Boolean).join(" · "),
          knoepfe: [...normal, ...spass].map(bandKnopf) });
      }
      for (const l of nurLinien) {
        const sterne = sterneVon(l.id), song = songVon(l, l.id, l.titel, l.tempo);
        reihen.push({ gruppe: l.eingebaut ? "🎶 Kinderlieder" : "🎼 Meine Songs", symbol: l.eingebaut ? "🎶" : "🎼", titel: l.titel, unter: `${l.tempo}/min · mit Schlagzeug`,
          knoepfe: [{ id: l.id, symbol: "▶️", name: "Spielen", sterne, zustand: sterne >= BAND_FREI_STERNE ? "fertig" : "",
            info: `${l.titel} · mit Schlagzeug · ${l.tempo} pro Minute` + (sterne ? ` · ${sterneText(sterne)}` : " · noch keine Sterne"),
            aktion: () => buehneStufe(song) }] });
      }

      const info = el("div", { class: "bb-info" });
      const liste = el("div", { class: "bb-liste" });
      let gruppeVorher = "";
      reihen.forEach((r) => {
        if (r.gruppe !== gruppeVorher) { liste.append(el("div", { class: "bb-gruppe", text: r.gruppe })); gruppeVorher = r.gruppe; }
        r.knoten = el("div", { class: "bb-reihe" });
        r.knopfKnoten = r.knoepfe.map((k) => {
          const n = el("button", { type: "button", tabindex: "-1", class: "bb-knopf" + (k.zustand ? " bb-" + k.zustand : ""), "data-id": k.id, "data-info": k.info },
            el("span", { class: "bb-k-symbol", text: k.symbol }),
            el("span", { class: "bb-k-text" }, el("b", { text: k.name }),
              el("small", { text: k.zustand === "zu" ? "🔒 ab ⭐⭐" : k.zustand === "spass" ? "zum Spaß" : k.sterne ? sterneText(k.sterne) : "neu" })));
          n.addEventListener("click", () => k.aktion());
          return n;
        });
        r.knoten.append(el("div", { class: "bb-cover", text: r.symbol }),
          el("div", { class: "bb-titel" }, el("b", { text: r.titel }), el("small", { text: r.unter })),
          el("div", { class: "bb-knoepfe" }, ...r.knopfKnoten));
        liste.append(r.knoten);
      });
      const offen = bandReihe.filter((b) => reiheFrei(b)).length;
      const spalte = el("div", { class: "ba-seite ba-buehne bb-seite" },
        sagtZeile("jubel", offen ? "Die Bühne gehört dir! Welchen Song spielen wir mit der Band?" : "Die Bühne gehört dir! Such dir einen Song aus."),
        liste, info);
      inhalt.replaceChildren(spalte);
      /* Position: Reihe r, Knopf k - gewaehlt ist die Kennung des zuletzt gespielten Knopfs */
      let r = 0, k = 0;
      reihen.forEach((x, i) => x.knoepfe.forEach((y, j) => { if (y.id === gewaehlt) { r = i; k = j; } }));
      if (typeof gewaehlt === "number" && !reihen.some((x) => x.knoepfe.some((y) => y.id === gewaehlt))) {
        /* sonst: der erste offene Band-Song ohne ⭐⭐ - da geht es weiter */
        outer: for (let i = 0; i < reihen.length && reihen[i].f !== undefined; i++) for (let j = 0; j < reihen[i].knoepfe.length; j++) {
          const y = reihen[i].knoepfe[j];
          if (y.zustand === "") { r = i; k = j; break outer; }
        }
      }
      const zeige = (scrollen = true) => {
        reihen.forEach((x, i) => {
          x.knoten.classList.toggle("gewaehlt", i === r);
          x.knopfKnoten.forEach((n, j) => n.classList.toggle("gewaehlt", i === r && j === k));
        });
        const y = reihen[r]?.knoepfe[k];
        info.textContent = y ? y.info + (y.zustand === "zu" ? "" : "  ·  OK: los geht's") : "";
        info.classList.toggle("bb-info-zu", y?.zustand === "zu");
        if (scrollen) reihen[r]?.knoten.scrollIntoView({ block: "nearest" });
      };
      zeige();
      requestAnimationFrame(() => reihen[r]?.knoten.scrollIntoView({ block: "center" }));
      modus = {
        unter: true,
        taste(t) {
          if (!reihen.length) return false;
          if (t === "ArrowDown" || t === "ArrowUp") {
            const n = r + (t === "ArrowDown" ? 1 : -1);
            if (n < 0 || n >= reihen.length) return true;
            r = n; k = Math.min(k, reihen[r].knoepfe.length - 1); zeige(); ton("bewegen"); return true;
          }
          if (t === "ArrowRight") {
            if (k < reihen[r].knoepfe.length - 1) k++;
            else if (r < reihen.length - 1) { r++; k = 0; } else return true;
            zeige(); ton("bewegen"); return true;
          }
          if (t === "ArrowLeft") {
            if (k > 0) k--;
            else if (r > 0) { r--; k = reihen[r].knoepfe.length - 1; } else return true;
            zeige(); ton("bewegen"); return true;
          }
          if (t === "Enter" || t === " ") { reihen[r].knoepfe[k].aktion(); return true; }
          return false;
        },
      };
    }
    /** v9: Sterne von früher kennt nur dieser Browser - einmal für die Statistik an den Server geben (die alten bleiben hier stehen) */
    function bestwerteMelden(best, linien, bandSongs) {
      const marke = persoenlich("ff-bass-buehne-gemeldet");
      if (localStorage.getItem(marke)) return;
      const titel = (k) => (bandSongs.find((b) => `band-${b.id}` === k) || linien.find((l) => l.id === k))?.titel;
      const songs = Object.entries(best).map(([k, sterne]) => ({ song: k.split("@")[0], titel: titel(k.split("@")[0]), stufe: k.split("@")[1], sterne })).filter((x) => x.titel && x.stufe).slice(0, 400);
      const fertig = () => { try { localStorage.setItem(marke, "1"); } catch (_) { /* voll: nächstes Mal wieder */ } };
      if (songs.length) api.sende("/api/ueben/bestwerte", { songs }).then(fertig).catch(protokoll("/api/ueben/bestwerte")); else fertig();
    }
    /** v9: gespielten Song für Übungsplan und Statistik melden. Die Zeit läuft vom Start bis zum Ergebnis. */
    function buehneMelden(m, sterne = null) {
      const sekunden = buehneAb ? Math.min(900, Math.round((performance.now() - buehneAb) / 1000)) : 0;
      buehneAb = 0;
      api.sende("/api/ueben", { was: "song", sekunden, song: String(m.linie || m.nr), titel: m.titel, ...(sterne === null ? {} : { stufe: m.buehne, sterne }) })
        .catch(protokoll("/api/ueben"));
    }
    function buehneStufe(m, gewaehlt = 0) {
      stopp();
      hilfe.textContent = HILFE_MENUE;
      const best = buehneBest();
      const spalte = el("div", { class: "ba-seite ba-buehne" }, sagtZeile("froh", `„${m.titel}“ – wie schwer soll es sein?`));
      inhalt.replaceChildren(spalte);
      const langsam = Math.max(40, Math.round(m.tempo * 0.75));
      modus = kartenMenue(spalte, [...STUFEN_BUEHNE.map((x) => ({ symbol: x.symbol, titel: x.titel,
        unter: x.unter + (best[`${m.linie}@${x.id}`] ? " · " + sterneText(best[`${m.linie}@${x.id}`]) : ""),
        aktion: () => rhythmusUeben(buehneSong(m, x.id), m.tempo) })),
        ...(m.aufnahme ? [] : [{ symbol: "🐢", titel: "Langsam üben", unter: `Leicht mit ${langsam} statt ${m.tempo} pro Minute`, aktion: () => rhythmusUeben(buehneSong(m, "leicht"), langsam) }]),
        { symbol: "🎯", titel: "Takt-Abgleich", unter: "Noten und Musik genau übereinander legen (gut bei Funk-Kopfhörern)", aktion: () => abgleich(() => buehneStufe(m), () => buehneStufe(m)) }],
      gewaehlt);
      modus.unter = true;
      modus.zurueck = () => buehne(m.nr || 0);
    }
    /** 9.3: Takt-Abgleich - zupfen, wenn der Klick zu hören ist (kein Bild, sonst misst man das Auge mit). `danach` = womit es weitergeht. */
    let abgleichGefragt = false;
    function abgleich(danach, zurueck = () => hauptmenue()) {
      stopp();
      abgleichGefragt = true;
      hilfe.textContent = HILFE_MENUE;
      seite("froh", "Dein Kopfhörer braucht einen kleinen Moment, bis der Ton da ist. Lass uns das kurz ausmessen!",
        el("p", { class: "ba-gross ba-gross-klein", text: "🎧" }),
        el("p", { class: "ba-text", text: "Mach die Augen zu, hör auf den Klick und zupf jedes Mal genau mit. Welche Saite, ist egal. Dauert nur 12 Sekunden." }));
      freiesMenue(inhalt.querySelector(".ba-seite"), [{ text: "🎯 Los geht's", aktion: messen }, { text: "Später", aktion: danach }]);
      modus.zurueck = zurueck;
      async function messen() {
        const gross = el("div", { class: "ba-gross", text: "👂" }), wie = el("p", { class: "ba-text", text: "Erst vier Klicks nur hören …" });
        seite("froh", "Zupf genau mit dem Klick!", gross, wie);
        hilfe.textContent = "Im Takt zupfen · STOP zurück";
        const ich = modus = { unter: true, taste: () => false, zurueck }, gezupft = [];
        let hoerer = null;
        const g = await hoeren((e) => { if (e.art === "anschlag" && !hoerer) gezupft.push(e.t); });
        if (!g || modus !== ich) return;
        const ac = g.ac, schlag = 60 / 85, start = ac.currentTime + 0.6;
        hoerer = await einsatzHoerer(ac, g.quelle, { aufEinsatz: (e) => gezupft.push(e.t), hochpass_hz: 30, tiefpass_hz: 400, faktor: 3, kurz_faktor: 2,
          mindest: stand?.mikro ? Math.max(0.003, Math.min(0.08, stand.mikro.anschlag * 0.6)) : 0.01, totzeit_ms: 180 });
        if (modus !== ich) { hoerer?.stopp(); return; }
        const vorher = aufraeumen, warten = [];
        aufraeumen = () => { warten.forEach(clearTimeout); hoerer?.stopp(); vorher?.(); };
        const wann = (t, f) => warten.push(setTimeout(() => { if (modus === ich) f(); }, (t - ac.currentTime) * 1000));
        for (let i = 0; i < 14; i++) klick(ac, start + i * schlag, i % 4 === 0);
        wann(start + 3.5 * schlag, () => { gross.textContent = "🎸"; wie.textContent = "Jetzt du – mit jedem Klick!"; });
        wann(start + 14.4 * schlag, async () => {
          stopp();
          const lat = ((ac.outputLatency || 0) + (ac.baseLatency || 0)) * 1000, ziel = await tonZiel(api);
          const ms = abgleichWert(Array.from({ length: 10 }, (_, i) => (start + (i + 4) * schlag) * 1000 + lat), gezupft);
          if (modus !== ich) return;
          if (ms === null) {
            seite("froh", "Das war noch nicht gleichmäßig genug. Versuch es gleich noch einmal!", el("p", { class: "ba-text", text: gezupft.length < 5 ? "Zupf kräftig, damit ich dich höre." : "Hör erst vier Klicks zu, dann zupf mit jedem Klick einmal." }));
          } else {
            versatzMerken(ziel, ms); letzterVersatz[ziel] = 0; ton("sieg");
            seite("jubel", "Perfekt! Ab jetzt laufen die Noten genau zur Musik.", el("p", { class: "ba-text", text: `${AUSGABE[ziel] || "Der Ton"} kommt ${(ms / 1000).toLocaleString("de-DE", { maximumFractionDigits: 2 })} Sekunden später an. Das rechne ich ein.` }));
          }
          hilfe.textContent = HILFE_MENUE;
          freiesMenue(inhalt.querySelector(".ba-seite"), ms === null ? [{ text: "🔁 Nochmal", aktion: messen }, { text: "Später", aktion: danach }]
            : [{ text: "🎸 Weiter", aktion: danach }, { text: "🔁 Nochmal messen", aktion: messen }]);
          modus.zurueck = zurueck;
        });
      }
    }
    /** 8.0.281: Band-Song - die Linie liegt an den Einsätzen (Takte) über der ganzen Aufnahme, dazwischen Pause („🤫“).
        Takt 0 beginnt bei b.start Sekunden; die Bühne spielt die Aufnahme statt Klick und Schlagzeug. */
    function mitAufnahme(m, b) {
      const tl = m.teilung || 1, proTakt = 4 * tl;
      const takte = Math.ceil(m.muster.length / proTakt);
      const ende = Math.max(...b.einsaetze) + takte;
      const muster = Array(ende * proTakt).fill("."), toene = Array(ende * proTakt).fill("-"), schritte = Array(ende * proTakt).fill(null);
      for (const e of b.einsaetze) {
        for (let i = 0; i < m.muster.length; i++) {
          const j = e * proTakt + i;
          muster[j] = m.muster[i]; toene[j] = m.toene[i]; schritte[j] = m.schritte?.[i] || null;
        }
      }
      return { ...m, muster: muster.join(""), toene, schritte, aufnahme: { url: b.url, start: b.start, erster: Math.min(...b.einsaetze) * proTakt, stellen: b.einsaetze.map((e) => e * proTakt), lang: m.muster.length } };
    }
    /** Song für eine Stufe: Leicht zeigt die Töne, zählt aber nur den Takt; Mittel macht aus jedem Griff die leere Saite. */
    function buehneSong(m, stufe) {
      const b = { ...m, buehne: stufe, nurTakt: stufe === "leicht", franzi: "", original: m };
      if (stufe === "mittel") {
        const saite = (t, i) => (t === "-" ? "-" : griffAuf(m, i, t)?.saite || t);
        b.toene = m.toene.map(saite);
        b.schritte = b.toene.map((t) => (t === "-" ? null : [t, 0]));
        b.griffe = {};
      }
      return b;
    }
    /** 9.3: lange Songs - statt Hunderter Kästchen je Stelle ein Balken: So viel hast du getroffen. */
    function stellenLeiste(m, e) {
      return el("div", { class: "ba-stellen", "data-fertig": "1" }, ...m.aufnahme.stellen.map((ab, i) => {
        const teil = e.schlaege.slice(ab, ab + m.aufnahme.lang).filter((x) => x.spielen), gut = teil.filter((x) => x.stufe === "sehr-gut" || x.stufe === "gut").length;
        return el("div", { class: "ba-stelle" }, el("b", { text: String(i + 1) }), el("i", {}, el("span", { style: `transform:scaleY(${teil.length ? gut / teil.length : 0})` })), el("small", { text: `${gut}/${teil.length}` }));
      }));
    }
    /** 8.0.285: Spaß-Fassung - kein Stern, kein Bestwert, keine Freischaltung; nur Applaus. */
    function spassErgebnis(m, tempo, e, leiste) {
      buehneMelden(m);
      const konzert = konzertZeile(api, m, e);
      [...leiste.children].forEach((k) => k.classList.remove("jetzt"));
      konfetti(box); ton("sieg");
      seite("jubel", "Was für eine Show! Die Band rockt mit dir! 🤘",
        el("p", { class: "witz", text: `🎉 ${m.titel}` }),
        el("p", { class: "ba-text", text: "Zum Spaß gespielt – hier gibt es keine Sterne, nur Applaus! 👏" }), konzert.zeile);
      hilfe.textContent = "🎸 Zupfen oder OK · Pfeile wählen · STOP zurück";
      freiesMenue(inhalt.querySelector(".ba-seite"), [
        { text: "🔁 Nochmal", aktion: () => rhythmusUeben(m, tempo) },
        { text: "🎤 Anderer Song", aktion: () => buehne(m.nr || 0) },
        { text: "🚌 Zur Tournee", aktion: () => tournee(konzert.stand) },
      ]);
    }
    function buehneErgebnis(m, tempo, e, leiste) {
      if (m.spass) { spassErgebnis(m, tempo, e, leiste); return; }
      const zeichen = { "sehr-gut": "🟢", gut: "🟡", fast: "🟠", nochmal: "⚪", verpasst: "⚪", ton: "🔵", gezupft: "✋" };
      if (!leiste.dataset.fertig) [...leiste.children].forEach((k, i) => { k.classList.remove("jetzt"); if (e.schlaege[i]?.stufe) k.textContent = zeichen[e.schlaege[i].stufe]; });
      const anzahl = Math.max(1, e.schlaege.filter((x) => x.spielen).length);
      const anteil = e.treffer / anzahl;
      const sterne = tempo < m.tempo ? Math.min(1, anteil >= 0.4 ? 1 : 0) : anteil >= 0.9 ? 3 : anteil >= 0.7 ? 2 : anteil >= 0.4 ? 1 : 0;
      const key = `${m.linie}@${m.buehne}`, best = buehneBest(), neu = sterne > (best[key] || 0);
      const bandNr = bandReihe.findIndex((b) => `band-${b.id}` === m.linie), naechster = bandReihe[bandNr + 1];
      /* 8.1: was geht mit diesem Ergebnis auf? die nächste Stufe dieses Songs und/oder der nächste Song */
      const zuVorher = bandNr >= 0 ? bandReihe.map((x, i) => i).filter((i) => i > bandNr && !bandFrei(best, i)) : [];
      const warZu = naechster && !bandFrei(best, bandNr + 1);
      const spassVorher = bandNr >= 0 ? bandSongsAlle.filter((b) => b.spass && familie(b) === familie(bandReihe[bandNr]) && !spassFrei(best, b)) : [];
      if (neu) { best[key] = sterne; try { localStorage.setItem(persoenlich(BUEHNE_SCHLUESSEL), JSON.stringify(best)); } catch (_) { /* voll */ } }
      buehneMelden(m, sterne);
      const konzert = konzertZeile(api, m, e);                                     /* 9.3: Jeder Song ist ein Konzert der Tournee */
      if (sterne >= 2) { konfetti(box); ton("sieg"); }
      const aufgegangen = warZu && bandFrei(best, bandNr + 1);                   /* 8.0.284 */
      const neuFrei = zuVorher.filter((i) => bandFrei(best, i)).map((i) => bandReihe[i]);   /* 8.1: Stufe und Song */
      const spassNeu = spassVorher.filter((b) => spassFrei(best, b));
      const stufe = STUFEN_BUEHNE.find((x) => x.id === m.buehne);
      seite(sterne ? "jubel" : "froh", sterne === 3 ? "Wahnsinn! Die Leute jubeln! 👏👏👏" : sterne === 2 ? "Super Auftritt! 👏" : sterne ? "Gut gemacht – das Publikum klatscht! 👏" : "Fast! Probier es gleich noch einmal.",
        el("p", { class: "witz", text: `${m.titel} · ${stufe.symbol} ${stufe.titel}` + (tempo < m.tempo ? " · 🐢 langsam" : "") }),
        el("p", { class: "ba-sterne", text: sterneText(sterne) }),
        leiste, konzert.zeile,
        el("p", { class: "ba-text", text: `${e.treffer} von ${anzahl} getroffen` + (neu && sterne ? " · 🏆 Neuer Bestwert!" : "") +
          (tempo < m.tempo ? " · Langsam gibt höchstens einen Stern." : "") }),
        ...(neuFrei.length ? neuFrei.map((b) => el("p", { class: "ba-text ba-frei", text: b.stufe ? `🔓 Neue Stufe frei: „${bandName(b)}“!` : `🔓 Neuer Band-Song frei: „${b.titel}“!` }))
          : aufgegangen ? [el("p", { class: "ba-text ba-frei", text: `🔓 Neuer Band-Song frei: „${naechster.titel}“!` })] : []),
        ...spassNeu.map((b) => el("p", { class: "ba-text ba-frei", text: `🎉 Zum Spaß frei: „${b.titel}“!` })),
        leiste.dataset.fertig ? null : el("p", { class: "leise", text: "🟢 Sehr gut · 🟡 Gut · 🟠 Fast · ⚪ Verpasst" + (m.nurTakt ? "" : " · 🔵 anderer Ton") + " · ✋ in der Pause gezupft" }));
      hilfe.textContent = "🎸 Zupfen oder OK · Pfeile wählen · STOP zurück";
      freiesMenue(inhalt.querySelector(".ba-seite"), [
        { text: "🔁 Nochmal", aktion: () => rhythmusUeben(m, tempo) },
        { text: "🎚️ Andere Stufe", aktion: () => buehneStufe(m.original || m, STUFEN_BUEHNE.indexOf(stufe)) },
        { text: "🎤 Anderer Song", aktion: () => buehne(m.nr || 0) },
        { text: "🚌 Zur Tournee", aktion: () => tournee(konzert.stand) },
      ]);
    }
    /** 9.3: Franzis Band-Tournee - die Landkarte; OK führt zur Setlist */
    async function tournee(fertig = null) {
      stopp();
      punkte.textContent = "";
      const ich = modus = { unter: true, taste: () => false };
      const seite_ = await tourSeite(api, { stand: await fertig, spielen: () => buehne() });
      if (modus !== ich) return;
      if (!seite_) { seite("froh", "Hm, der Tourbus springt gerade nicht an.", el("p", { class: "leise", text: "Versuch es gleich noch einmal." })); hilfe.textContent = "STOP zurück"; return; }
      inhalt.replaceChildren(seite_.knoten);
      hilfe.textContent = "←→ Orte ansehen · OK Konzert geben · STOP zurück";
      modus = { unter: true, taste: seite_.taste };
      seite_.zeige();
    }

    const letzterVersatz = {};                                                     /* 9.1: wie viel später das Zupfen ankommt (letzte Runde); 9.3: je Tonausgabe */
    async function rhythmusUeben(m, tempo) {
      /* 8.0.313: mit Band aus dem Fernseher erst Kopfhörer - sonst hört das Mikro die Band (Pfeifen, falsche Töne) */
      if (m.aufnahme && await kopfhoererFragen(api)) {
        stopp();
        hilfe.textContent = HILFE_MENUE;
        const spalte = el("div", { class: "ba-seite ba-buehne" }, kopfhoererBitte());
        inhalt.replaceChildren(spalte);
        modus = kartenMenue(spalte, [
          { symbol: "🎧", titel: "Kopfhörer sind auf", unter: "Los geht's", aktion: () => { kopfhoererBestaetigt(); rhythmusUeben(m, tempo); } },
          { symbol: "↩️", titel: "Zurück", unter: "Erst Kopfhörer holen", aktion: () => buehne(m.original?.nr || 0) }]);
        modus.unter = true;
        modus.zurueck = () => buehne(m.original?.nr || 0);
        return;
      }
      const davor = modus, ziel = await tonZiel(api), gemessen = versatz(ziel);     /* 9.3: Funk-Kopfhörer spielen später - einmal ausmessen */
      if (modus !== davor) return;
      if (ziel === "kopfhoerer" && gemessen === null && !abgleichGefragt) { abgleich(() => rhythmusUeben(m, tempo)); return; }
      const vers = (gemessen || 0) / 1000, weit = m.buehne === "leicht" ? 1.5 : 1;   /* „Leicht“ verzeiht mehr */
      const lang = Boolean(m.aufnahme) && m.muster.length > 64;
      let leiste = lang ? null : musterLeiste(m.muster, m.toene, m.teilung || 1);
      const gross = el("div", { class: "ba-gross", text: "🎧" });
      const rueck = el("p", { class: "ba-text", text: "Hör gut zu …" });
      const saiten = saitenAnzeige({ buende: buendeFuer(m) });
      /* 8.0.183: der Fingerpunkt zeigt den Ton des Schlags (bei Pausen schon den nächsten) */
      const zeigeGriff = (i) => {
        if (!m.toene) return;
        const j = m.toene.findIndex((t, k) => k >= i && t !== "-");             /* 8.0.203: Griff des Schritts */
        const g = j >= 0 && griffAuf(m, j, m.toene[j]);
        if (g) { saiten.leuchte(g.saite); saiten.griff(g.saite, g.bund); }
      };
      /* 8.0.191: Noten-Bahn statt erst im Moment des Spielens - Franzi sieht 6 Schläge im Voraus, schon beim Vorzählen */
      const noten = notenAusMuster(m.muster, m.toene, m.ziel, (z, i) => griffAuf(m, i, z));
      noten.forEach((n) => { if (m.toene && n.bund) n.text = `${n.text}·${n.bund}`; });
      const tl = m.teilung || 1;                                   /* 8.0.200: Schritte je Schlag */
      const tk = m.takt || 4;                                      /* 9.1: Schläge je Takt (Walzer: 3) */
      const bahn = notenBahn({ noten, sichtbar: tl === 1 ? 6 : 4 * tl, teilung: tl, takt: tk, schritte: m.muster.length, knopf: gross });
      gross.classList.add("ba-gross-klein");
      seite("froh", "Hör zu und zähl mit!", ...[gross, bahn.knoten, rueck, m.toene ? saiten.knoten : null].filter(Boolean));
      const blase = inhalt.querySelector(".ba-blase");
      hilfe.textContent = "Im Takt zupfen · STOP zurück";
      const anschlaege = [], toene = [], timer = [];
      let hoerer = null, fertig = false, zaehler = null;
      /* 9.1: gleich sagen, ob es genau, zu früh oder zu spät war - die Note bekommt sofort ihre Farbe */
      const gezupft = (t) => {
        anschlaege.push(t);
        const r = zaehler?.(t);
        if (!r) return;
        bahn.markiere(noten.findIndex((n) => n.index === r.i), r.stufe);
        bahn.meldung(r.richtung);
      };
      buehneAb = m.buehne ? performance.now() : 0;
      const ich = modus = { unter: true, taste: () => false, zurueck: () => hauptmenue() };
      const g = await hoeren((e) => {
        if (modus !== ich || fertig) return;
        if (e.art === "pegel") saiten.pegel(e.laut);
        else if (e.art === "ton") { toene.push(e); if (!m.toene) saiten.leuchte(leereSaite(e.name) ? e.name : null); }   /* Linie: Brett zeigt das Ziel */
        else if (e.art === "anschlag" && !hoerer) gezupft(e.t);          /* ohne AudioWorklet: gröber (80 ms) */
      }, m.eigen ? (text) => songAnhoeren(m, tempo, `${text} Mitspielen geht nur mit Mikro – ich spiele dir den Song solange vor.`) : null);   /* 8.0.199 */
      if (!g || modus !== ich) return;
      const ac = g.ac;
      const mindest = stand?.mikro ? Math.max(0.003, Math.min(0.08, stand.mikro.anschlag * 0.6)) : 0.01;
      hoerer = await einsatzHoerer(ac, g.quelle, { aufEinsatz: (e) => { if (!fertig) gezupft(e.t); },
        hochpass_hz: 30, tiefpass_hz: 400, faktor: 3, kurz_faktor: 2, mindest, totzeit_ms: Math.min(180, 24000 / (tempo * tl)) });
      if (modus !== ich) { hoerer?.stopp(); return; }
      const vorher = aufraeumen;
      aufraeumen = () => { fertig = true; bahn.stopp(); timer.forEach(clearTimeout); hoerer?.stopp(); vorher?.(); };
      const schlag = 60 / tempo, schritt = schlag / tl, n = m.muster.length;
      let bandEnde = 0;
      let start = ac.currentTime + 0.8, los = start + tk * schlag;  /* nach einem Takt Vorzählen */
      if (m.aufnahme) {                                            /* 8.0.281: echte Band - Takt 0 der Aufnahme ist der erste Schritt */
        rueck.textContent = "Die Band stimmt sich ein …";
        const band = await bandStarten(ac, m.aufnahme.url);
        if (modus !== ich || !band) { band?.stopp(); if (modus === ich) seite("froh", "Die Aufnahme lädt gerade nicht.", el("p", { class: "leise", text: "Frag Mama oder Papa." })); return; }
        const vorher_ = aufraeumen;
        aufraeumen = () => { band.stopp(); vorher_?.(); };
        bandEnde = band.dauer ? band.beginn + band.dauer : 0;
        los = band.beginn + m.aufnahme.start;
        start = los + Math.max(0, m.aufnahme.erster - 4 * tl) * schritt;   /* vorzählen im Takt vor dem ersten Einsatz */
      }
      const uhr = tonUhr(ac);
      bahn.starte(() => (uhr() - vers - los) / schritt, schritt * 1000);
      zaehler = mitzaehler(sollZeiten((los + vers + (ac.outputLatency || 0) + (ac.baseLatency || 0)) * 1000, tempo * tl, m.muster), letzterVersatz[ziel] ?? 40, weit);
      if (m.aufnahme) inhalt.querySelector(".ba-seite")?.classList.add("ba-buehne");
      else if (m.buehne || m.band) {                                    /* 8.0.264: Band - nach dem Vorzählen Schlagzeug statt Klick; 9.1: auch in Missionen */
        for (let i = 0; i < tk; i++) klick(ac, start + i * schlag, i === 0);
        for (let i = 0; i < Math.ceil(n / tl); i++) {
          const t = los + i * schlag;
          trommel(ac, t, "hihat"); trommel(ac, t + schlag / 2, "hihat");
          if (tk === 3 ? i % 3 : i % 2) trommel(ac, t, "snare");
          if (i % tk === 0) trommel(ac, t, "becken");
        }
        if (m.buehne) inhalt.querySelector(".ba-seite")?.classList.add("ba-buehne");
      } else for (let i = 0; i < tk + Math.ceil(n / tl); i++) if (!(m.leise || []).includes(Math.floor(i / tk) - 1)) klick(ac, start + i * schlag, i % tk === 0);   /* 9.1: leise = Takte ohne Klick */
      const spaeter = (wann, f) => timer.push(setTimeout(() => { if (modus === ich && !fertig) f(); }, Math.max(0, (wann - ac.currentTime) * 1000)));
      for (let i = 0; i < tk; i++) spaeter(start + vers + i * schlag, () => { gross.textContent = String(i + 1); });
      requestAnimationFrame(() => zeigeGriff(0));
      spaeter(vers + (m.aufnahme ? start + tk * schlag : los) - 0.05, () => {   /* 8.0.281: bei der Band erst zum ersten Einsatz */
        blase.textContent = m.toene ? "Jetzt du – spiel die Linie!" : m.ziel === "*" ? "Jetzt du!" : `Jetzt du – ${m.ziel}-Saite!`;
        gross.textContent = "🎸";
        rueck.textContent = "Zupf, wenn der Knopf aufleuchtet.";
      });
      /* 9.3: ein Zeitgeber, der sich weiterreicht (vorher einer je Schritt, bei langen Songs über 700), und nur ändern, was sich ändert */
      const pause = (i) => {                                       /* lange Pause: wie viele Takte noch? */
        const j = m.muster.indexOf("x", i), noch = j < 0 ? 0 : Math.ceil((j - i) / (tk * tl));
        return noch > 1 ? `🤫 noch ${noch} Takte` : "🤫";
      };
      let zuletzt = "";
      const weiter = (i) => {
        if (leiste) { leiste.children[i - 1]?.classList.remove("jetzt"); leiste.children[i]?.classList.add("jetzt"); }
        if (m.toene) {
          const text = m.toene[i] === "-" ? pause(i) : m.toene[i];
          if (text !== zuletzt) gross.textContent = zuletzt = text;
          zeigeGriff(i);
        }
        if (i + 1 < n) spaeter(los + vers + (i + 1) * schritt, () => weiter(i + 1));
      };
      spaeter(los + vers, () => weiter(0));
      spaeter(los + vers + n * schritt + 0.5, () => {
        fertig = true;
        const lat = ((ac.outputLatency || 0) + (ac.baseLatency || 0)) * 1000;     /* der Klick kommt so viel später aus dem Fernseher */
        const soll = sollZeiten((los + vers) * 1000 + lat, tempo * tl, m.muster);
        const e = auswerten(soll, anschlaege, weit);
        if (anschlaege.length > 2) letzterVersatz[ziel] = e.versatz;
        if ((m.ziel !== "*" || m.toene) && !m.nurTakt) {                         /* richtiger Ton? (Saite oder Ton der Linie); 8.0.264: Bühne „Leicht“ nur Takt */
          e.schlaege.forEach((x, i) => {
            const soll_ = tonAuf(m, i);
            if (x.abw === null || !soll_ || soll_ === "*" || soll_ === "-") return;
            const t = soll[i].t + x.abw + e.versatz;
            const passt = (ton_) => ton_.name === soll_ && ton_.t >= t - 150 && ton_.t <= t + 700 && (!m.aufnahme || ton_.hz < 260);   /* 8.0.281: Gesang der Aufnahme zählt nicht */
            if (!toene.some(passt) && (x.stufe === "sehr-gut" || x.stufe === "gut")) x.stufe = "ton";
          });
          e.treffer = Math.max(0, e.schlaege.filter((x) => x.stufe === "sehr-gut" || x.stufe === "gut").length - e.zuViel);
        }
        if (lang) leiste = stellenLeiste(m, e);
        const zeigen = () => {
          aufraeumen?.(); aufraeumen = null;
          if (m.buehne) buehneErgebnis(m, tempo, e, leiste);                     /* 8.0.264 */
          else rhythmusErgebnis(m, tempo, e, leiste);
        };
        /* 9.3: Die Band spielt den Song zu Ende - vorher brach er nach der letzten Stelle ab und wirkte wie ein Absturz */
        const rest = bandEnde - ac.currentTime;
        if (rest < 3) { zeigen(); return; }
        blase.textContent = "Geschafft! Die Band spielt noch das Finale. Spiel frei mit oder genieß es!";
        gross.textContent = "🎉";
        rueck.textContent = "OK: gleich zum Applaus";
        hilfe.textContent = "OK Applaus · STOP zurück";
        const schluss = setTimeout(() => { if (modus === ich) zeigen(); }, rest * 1000);
        timer.push(schluss);
        ich.taste = (t) => { if (t !== "Enter" && t !== " ") return false; clearTimeout(schluss); zeigen(); return true; };
      });
    }

    async function rhythmusErgebnis(m, tempo, e, leiste) {
      const r = { treffer: e.treffer, versuche: e.versuche, je: {} };
      const geschafft = e.treffer >= m.bestehen;
      if (geschafft) { abschluss(m, r); return; }
      const vorher = modus;
      const antwort = await abschicken(m, r, true);
      if (modus !== vorher) return;
      const zeichen = { "sehr-gut": "🟢", gut: "🟡", fast: "🟠", nochmal: "⚪", verpasst: "⚪", ton: "🔵", gezupft: "✋" };
      [...leiste.children].forEach((k, i) => {
        const x = e.schlaege[i];
        k.classList.remove("jetzt");
        if (x.stufe) k.textContent = zeichen[x.stufe];
      });
      const imTakt = e.schlaege.filter((x) => x.stufe === "sehr-gut" || x.stufe === "gut").length;
      const anzahl = e.schlaege.filter((x) => x.spielen).length;
      const fast = e.schlaege.filter((x) => x.stufe === "fast").length;
      const tipp = e.zuViel ? "Bei „–“ ist Pause – da bleibt die Saite still." :
        e.schlaege.some((x) => x.stufe === "ton") ? (m.toene ? "Im Takt warst du gut – jetzt noch die richtigen Töne. Übe die Linie erst langsam!" : `Im Takt warst du gut – denk an die ${m.ziel}-Saite!`) :
        e.schlaege.filter((x) => x.stufe === "verpasst").length > 2 ? "Zupf kräftig, damit ich jeden Ton höre." :
        neigung(e.schlaege) === "frueh" ? "Du warst oft ein bisschen zu früh. Warte, bis der Knopf leuchtet." :
        neigung(e.schlaege) === "spaet" ? "Du warst oft ein bisschen zu spät. Schau, wann der Ring kommt – dann zupfst du gleich." :
        fast ? "Ganz knapp! Hör genau auf den Klick." : "Hör auf den Klick und zupf genau mit ihm.";
      seite("froh", e.zuViel && imTakt >= m.bestehen ? "Im Takt warst du super – jetzt noch die Pausen!"
        : `${imTakt} von ${anzahl} im Takt – das war schon nah dran!`,
        el("p", { class: "witz", text: m.titel }), leiste,
        el("p", { class: "ba-text", text: tipp }),
        el("p", { class: "leise", text: "🟢 Sehr gut · 🟡 Gut · 🟠 Fast geschafft · ⚪ Noch einmal probieren" + (m.toene ? " · 🔵 anderer Ton" : m.ziel !== "*" ? " · 🔵 andere Saite" : "") + (e.zuViel ? " · ✋ in der Pause gezupft" : "") }),
        antwort ? null : el("p", { class: "leise", text: "Speichern hat gerade nicht geklappt." }));
      hilfe.textContent = "🎸 Zupfen oder OK · Pfeile wählen · STOP zurück";
      const langsamer = Math.max(40, tempo - 10);
      freiesMenue(inhalt.querySelector(".ba-seite"), [
        { text: "🔁 Nochmal", aktion: () => rhythmusUeben(m, tempo) },
        ...(langsamer < tempo ? [{ text: `🐢 Langsamer (${langsamer})`, aktion: () => rhythmusUeben(m, langsamer) }] : []),
        { text: "🏠 Zum Menü", aktion: hauptmenue },
      ]);
    }

    /* ---------------------------------------------------- Meine Erfolge (8.0.181: nach Bereichen) */
    async function erfolge() {
      const vorher = modus;
      await ladeStand();
      let album = [], buch = null;
      try { album = (await api.hole("/api/sticker")).sticker.filter((x) => x.id.startsWith("bass-")); } catch (e) { protokoll("/api/sticker")(e); }
      try { buch = (await api.hole("/api/bass")).tagebuch; } catch (e) { protokoll("/api/bass")(e); }
      if (modus !== vorher) return;
      const regel = stand?.regel || { treffer: 5, runden: 2 };
      const ms = stand?.missionen || [];
      const geschafft = ms.filter((m) => m.geschafft).length;
      const kachel = (symbol, wert, name) => el("div", { class: "ba-wert" }, el("b", { text: `${symbol} ${wert}` }), el("span", { text: name }));
      const werte = el("div", { class: "ba-werte" },
        kachel("⭐", stand?.punkte || 0, "Punkte"), kachel("🏁", `${geschafft}/${ms.length}`, "Missionen"),
        buch ? kachel("🔥", buch.serie, buch.serie === 1 ? "Tag am Stück" : "Tage am Stück") : null,
        buch ? kachel("⏱️", buch.gesamt_min, "Minuten Bass") : null);
      /* Fortschritt einer Fähigkeit: Treffer und Runden zur Regel (gelernt = voll) */
      const anteil = (f) => (f.status === "gelernt" ? 1 : 0.9 * (Math.min(1, f.treffer / regel.treffer) + Math.min(1, f.runden / regel.runden)) / 2);
      const zeichen = { gelernt: "✅", in_uebung: "🔸", offen: "⚪" };
      const bereiche = el("div", { class: "ba-bereiche" }, ...(stand?.regionen || []).filter((r) => !r.bald).map((r) => {
        const fs = stand.faehigkeiten.filter((f) => f.region === r.id);
        return el("section", { class: "ba-bereich" }, el("h3", { text: `${r.symbol} ${r.name}` }),
          ...fs.map((f) => el("div", { class: "ba-fz ba-" + f.status },
            el("span", { text: zeichen[f.status] }), el("span", { class: "ba-fz-name", text: f.name }),
            el("span", { class: "ba-k-balken" }, el("i", { style: `width:${Math.round(anteil(f) * 100)}%` })))));
      }));
      const abenteuer = new Set(ms.map((m) => m.sticker).filter(Boolean));
      const stickerReihe = (liste) => el("div", { class: "ba-sticker" }, ...liste.map((x) =>
        el("span", { class: x.seit ? "hat" : "", title: x.bedingung, text: x.seit ? `${x.symbol} ${x.name}` : `🔒 ${x.name}` })));
      seite("jubel", stand && !geschafft ? "Hier siehst du bald alles, was du geschafft hast!" : stand ? `Du hast schon ${geschafft} ${geschafft === 1 ? "Mission" : "Missionen"} geschafft!` : "Deine Erfolge",
        werte, bereiche,
        el("p", { class: "ba-unter-titel", text: "Sticker aus dem Abenteuer" }), stickerReihe(album.filter((x) => abenteuer.has(x.id))),
        el("p", { class: "leise", text: "✅ gelernt · 🔸 übst du noch · ⚪ kommt noch · Der Balken zeigt, wie weit du bist." }));
      const blatt = inhalt.querySelector(".ba-seite");
      blatt.classList.add("ba-erfolge");
      const rollt = blatt.scrollHeight > blatt.clientHeight + 4;               /* 9.0: passt es nicht auf den Bildschirm, rollen ↑ ↓ */
      hilfe.textContent = rollt ? "↑ ↓ blättern · STOP zurück" : "STOP zurück";
      modus = { unter: true, taste: (t) => {
        if (!rollt || (t !== "ArrowDown" && t !== "ArrowUp")) return false;
        blatt.scrollTop += (t === "ArrowDown" ? .6 : -.6) * blatt.clientHeight;
        return true;
      } };
    }

    function kommtBald(was) {
      seite("froh", "Das bauen wir gerade!", el("p", { class: "witz", text: `🔒 ${was}` }),
        el("p", { class: "leise", text: "Kommt bald. Lern erst die Saiten kennen – dann geht es hier weiter." }));
      hilfe.textContent = "STOP zurück";
      modus = { unter: true, taste: () => false };
    }

    const BASS_ZIEL_MIN = 5;                     /* 8.0.314: wie motivation.BASS_MIN (Tagesaufgabe) */
    function hauptmenue() {
      if (api.imStudio && api.start) { api.schliessen(); return; }                 /* v9: durch eine Tür des Studios hereingekommen */
      stopp();
      hilfe.textContent = HILFE_MENUE;
      punkte.textContent = "";
      /* 8.0.314: Tagesziel (5 Minuten, wie die Tagesaufgabe „Bass üben“) und Serie gleich oben - klein, nicht drängelnd */
      const heute = el("div", { class: "ba-heute", hidden: true });
      const spalte = el("div", { class: "ba-seite ba-start" }, sagtZeile("froh", "Hallo! Was spielen wir heute auf dem Bass?"), heute);
      inhalt.replaceChildren(spalte);
      api.hole("/api/bass").then((d) => {
        const tb = d.tagebuch || {}, min = (tb.tage || []).slice(-1)[0]?.minuten || 0, serie = tb.serie || 0;
        const ziel = BASS_ZIEL_MIN, fertig = min >= ziel;
        heute.replaceChildren(
          el("span", { class: "ba-heute-text", text: fertig ? `✅ Heute ${min} Minuten geübt – super!` : `🎯 Heute: ${min} von ${ziel} Minuten` }),
          el("span", { class: "ba-heute-balken" }, el("i", { style: `width:${Math.min(100, Math.round(min / ziel * 100))}%` })),
          serie ? el("span", { class: "ba-heute-text", text: `🔥 ${serie} ${serie === 1 ? "Tag" : "Tage"} am Stück` + (serie < 14 ? ` · nächster Sticker bei ${serie < 3 ? 3 : serie < 7 ? 7 : 14}` : "") }) : "");
        heute.hidden = false;
      }).catch(protokoll("/api/bass"));
      /* v9: Im Tonstudio haben Stimmgerät, Bühne und Songbuch eigene Türen - jede Funktion steht genau einmal da */
      const karten = [
        { symbol: "▶️", id: "weiter", titel: "Weiterlernen", unter: "…", gross: true, zustand: "jetzt", aktion: weiterlernen },
        { symbol: "🗺️", id: "missionen", titel: "Meine Missionen", unter: "", aktion: regionen },
        { symbol: "🎷", id: "jam", tuer: true, titel: "Jam-Keller", unter: "Frei mit der Band spielen", aktion: () => jammen() },               /* 10.0 */
        { symbol: "🎸", titel: "Freies Spielen", unter: "Spielen und hören, was ich höre", aktion: freiesSpielen },
        { symbol: "🎚️", id: "stimmen", tuer: true, titel: "Bass stimmen", unter: "Saite für Saite", aktion: () => bassStimmen() },          /* 8.0.187 */
        { symbol: "🎯", id: "tages", titel: "Mission des Tages", unter: "…", aktion: tagesMission },                /* 9.0.6 */
        { symbol: "🎮", titel: "Bass-Spiele", unter: "Mit dem Bass steuern", aktion: () => bassSpiele() },          /* 8.0.189 */
        { symbol: "🏅", id: "erfolge", titel: "Meine Erfolge", unter: "", aktion: erfolge },
        { symbol: "🎤", id: "mikro", titel: "Mikro einstellen", unter: "", aktion: mikroEinstellen },
        { symbol: "💿", titel: "Meine Songs", unter: "Anhören und mitspielen", aktion: () => eigeneLinien() },        /* 8.0.192; 8.0.199: umbenannt */
        { symbol: "🤘", id: "buehne", tuer: true, titel: "Bass-Bühne", unter: "Mit der Band spielen", aktion: () => buehne() },                   /* 8.0.264; 8.0.309: 🤘 (🎤 = Mikro) */
        { symbol: "🚌", id: "tournee", titel: "Band-Tournee", unter: "Vom Kinderzimmer ins Stadion", aktion: () => tournee() },                 /* 9.3 */
        { symbol: "📖", id: "songbuch", tuer: true, titel: "Songbuch", unter: "Tabs, Akkorde und Videos", aktion: () => songbuchZeigen() },          /* 8.1 */
      ].filter((k) => !(api.imStudio && k.tuer));
      const ich = modus = kartenMenue(spalte, karten), setze = (id, was) => { const i = karten.findIndex((k) => k.id === id); if (i >= 0) ich.setze(i, was); };
      modus.unter = false;
      ich.knoepfe?.[0]?.parentElement.classList.add("ba-vier");                 /* 8.0.208: 4 Karten je Reihe */
      /* Untertitel aus dem Lernstand (immer frisch - nach einer Mission stimmen die Zahlen sofort) */
      /* 8.0.309: Bühne zeigt, was da ist und was sie schon kann */
      api.hole("/api/band-songs").then((d) => {
        if (modus !== ich) return;
        const songs = d.songs || [], familien = new Set(songs.map((x) => x.gruppe || x.linie));
        const best = buehneBest(), sterne = Object.entries(best).filter(([k]) => k.startsWith("band-")).reduce((n, [, v]) => n + (v || 0), 0);
        if (songs.length) setze("buehne", { unter: `${familien.size} Songs mit echter Band` + (sterne ? ` · ⭐ ${sterne}` : "") });
      }).catch(() => {});
      tourKurz(api).then((t) => { if (modus === ich && t) setze("tournee", t); });
      ladeStand().then((st) => {
        if (modus !== ich || !st) return;
        const n = st.missionen.length, g = st.missionen.filter((m) => m.geschafft).length;
        const naechste = missionVon(st.naechste.id);
        setze("weiter", { unter: st.naechste.grund === "neu" ? `Als Nächstes: ${naechste?.titel || ""}`
          : `Nochmal üben: ${naechste?.titel || ""}`, anteil: g / n });
        const q = st.tagesmission;
        setze("tages", q ? { unter: q.geschafft ? "Heute schon geschafft!" : `${q.titel}${q.diamanten ? ` · +${q.diamanten} 💎` : ""}`, zustand: q.geschafft ? "fertig" : "" } : { unter: "Heute keine" });
        setze("missionen", { unter: `${g} von ${n} geschafft` });
        setze("erfolge", { unter: `⭐ ${st.punkte} Punkte` });
        setze("mikro", { unter: st.mikro ? `Eingestellt am ${new Date(st.mikro.zeit).toLocaleDateString("de-DE", { day: "numeric", month: "numeric" })}` : "Noch nicht eingestellt" });
      });
    }

    /* 8.1: Songbuch - im Studio direkt geöffnet (api.start), führt STOP dorthin zurück */
    function songbuchZeigen(direkt = false) {
      stopp();
      punkte.textContent = "";
      const zurueck = direkt && api.imStudio ? () => api.schliessen() : hauptmenue;
      modus = { unter: true, taste: () => false, zurueck };                 /* STOP geht schon, während das Songbuch lädt */
      const songbuchSeite = (...x) => { seite(...x); punkte.textContent = "📖 Songbuch"; };
      songbuch({ api, inhalt, hilfe, seite: songbuchSeite, modus: (m) => { modus = m; }, offen: () => modus !== null, zurueck });
    }

    /* v9: Türen aus dem Übungsraum führen direkt hinein, STOP führt dorthin zurück */
    const direkt = { songbuch: () => songbuchZeigen(true), stimmen: () => bassStimmen(), buehne: () => buehne(),
                     /* v10: Ziele aus „Heute für dich“ */
                     tages: tagesMission, weiter: weiterlernen, missionen: regionen, spiele: () => bassSpiele(), songs: () => eigeneLinien(), frei: freiesSpielen, jam: () => jammen(), tournee: () => tournee() }[api.start];
    if (direkt) direkt(); else hauptmenue();
    return {
      taste(t) {
        if (modus?.taste(t)) return true;
        if ((t === "Escape" || t === "Backspace") && modus?.unter) { (modus.zurueck || hauptmenue)(); return true; }
        return false;
      },
      /* modus = null: jede Seite, die gerade auf das Mikro oder den Server wartet, merkt so, dass sie weg ist
         (sonst bliebe ein Mikro offen, das erst nach dem Schließen fertig geöffnet wurde) */
      schliesse() { modus = null; stopp(); },
    };
  },
};
