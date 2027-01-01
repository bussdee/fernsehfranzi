/* FernsehFranzi 9 - Lernort: ein Ort für alles Lernen. Übersicht mit Tagesrunde, Lernpfad je Fach, „Was kann ich?“ und Abzeichen.
 * Aufgaben, Auswertung und Belohnung kommen vom Server (lernen.py, lernen_anschluss.py), hier wird nur gezeigt und gewählt.
 * Aussehen: css/lernen.css auf den Bausteinen der Startseite. Jugendliche und Erwachsene bekommen dieselben Seiten ruhiger
 * (Klasse „ruhig“): ohne Konfetti und ohne Franzi, solange sie nicht eingeschaltet ist. */
import { el, bild, franzi, protokoll, bereichVon } from "../gemeinsam.js";
import { waehlbar, knopf, hilfe, seitenFokus } from "../bausteine.js";
import { ton } from "./kern.js";
import { druckFrage, druckStand } from "./druckblatt.js";      /* 9.0.4 */
import { fachZeichen, FACH, s, haken } from "./lern-bilder.js";
import { runde, wochenPunkte, feier } from "./lern-runde.js";

const KLASSEN = [1, 2, 3, 4];
let stil = null;
function stilLaden() {                                             /* erst beim Öffnen, dann bleibt es liegen */
  stil ||= new Promise((ok) => { const l = el("link", { rel: "stylesheet", href: "/css/lernen.css" }); l.onload = ok; l.onerror = () => { stil = null; l.remove(); ok(); }; document.head.append(l); });
  return stil;
}
const datum = (iso) => new Date(iso + "T12:00").toLocaleDateString("de-DE", { day: "numeric", month: "long" });

export default {
  symbol: "🎓",
  oeffne(box, api) {
    box.classList.add("b-wurzel", "lernort");
    let ziel = api.start || "", seite = null, zu = false, u = null, lauf = 0, heim = false, merkFach = "";
    /* 9.3.2: Klassenkiste und Kinderwelten liegen in der Online-Welt - ohne weitere Lern-Kachel führte der Knopf ins Leere */
    const mehrDa = () => api.oeffneOrdner && (window.FernsehFranzi?.zustand?.alle || []).some((a) => a.id !== "spiel-lernen" && !a.im_studio && bereichVon(a) === "lernen");
    const zeige = (neu) => { seite?.schliesse?.(); seite = neu; };
    /** Seite mit Pfeil-Fokus: teile = Knoten, zurueck = STOP, beiWahl = Rückruf für Infozeilen */
    function blatt(teile, { klasse = "", start = null, zurueck = null, beiWahl = null, taste = null, frei = false } = {}) {
      const k = el("div", { class: `lo-seite b-rein ${klasse}` }, ...teile.filter(Boolean)), fokus = seitenFokus(k, { ton, frei });
      box.replaceChildren(k);
      fokus.waehle(start || k.querySelector("[data-start]") || k.querySelector("[data-f]"));
      const melde = () => beiWahl?.(fokus.jetzt());
      melde();
      k.addEventListener("click", melde);
      zeige({ taste(t) {
        if (t === "Escape" || t === "Backspace") { if (!zurueck) return false; ton("bewegen"); zurueck(); return true; }
        if (taste?.(t, fokus)) { melde(); return true; }
        const ja = fokus.taste(t); melde();
        return ja;
      } });
      return fokus;
    }
    /* Laden mit klarer Fehlerseite; ein späteres Öffnen gewinnt */
    async function lade(tun, nochmal) {
      const mein = ++lauf;
      try { const d = await tun(); return zu || mein !== lauf ? null : d; } catch (e) {
        protokoll("Lernort")(e);
        if (!zu && mein === lauf) blatt([el("div", { class: "b-leer lo-leer" }, u?.aelter ? null : franzi("staunen"), el("span", { text: e.status ? e.message : "Der Lernort antwortet gerade nicht." }), el("div", { class: "la-knoepfe" }, knopf("Noch einmal versuchen", nochmal), knopf("Zurück", u ? uebersicht : api.schliessen)))], { zurueck: u ? uebersicht : null });
        return null;
      }
    }
    const kopf = (titel, unter, ...rechts) => el("header", { class: "lo-kopf" }, el("h1", { text: titel }), unter ? el("span", { class: "unter", text: unter }) : null, el("div", { class: "rechts" }, ...rechts.filter(Boolean)));
    const marke = (symbol, text, name) => el("span", { class: "b-marke", title: name, "aria-label": name }, symbol ? bild(symbol) : null, el("span", { text }));

    /* ---------------------------------------------------------------- Runden starten */
    async function starte(pfad, daten, mehr = {}) {
      const st = await lade(() => api.sende("/api/lernen/" + pfad, daten), () => starte(pfad, daten, mehr));
      if (!st) return;
      if (!st.aufgabe && !st.runde) return uebersicht();
      zeige(runde({ box, api, u, zurueck: mehr.zurueck || uebersicht, truhe, nochmal: (d) => (d.art === "station" ? starte("start", { art: "station", sid: d.sid }, mehr) : starte("start", { art: d.art }, mehr)) }, st));
    }

    /* ---------------------------------------------------------------- Übersicht */
    async function uebersicht() {
      heim = true;                                                 /* zweites STOP, während die Übersicht noch lädt: ganz hinaus, nicht verschlucken */
      const d = await lade(() => api.hole("/api/lernen"), uebersicht);
      heim = false;
      if (!d) return;
      u = d;
      box.classList.toggle("ruhig", u.aelter);
      if (u.klasse_waehlen) return klassenWahl();
      const hin = ziel; ziel = "";                                 /* v10: aus „Heute für dich“ gleich an die richtige Stelle, STOP führt zur Übersicht */
      if (hin === "tag") return u.tagesrunde.offen ? starte("weiter", {}) : starte("start", { art: "tag" });
      if (hin === "wackel" && u.faellig) return starte("start", { art: "wackel" });
      if (hin === "kann") return statistik();
      if (hin.startsWith("fach:") && u.faecher.some((f) => f.id === hin.slice(5))) return karte(hin.slice(5));
      const t = u.tagesrunde, w = u.woche, offen = t.offen;
      const titel = offen ? "Weitermachen" : t.fertig ? "Für heute geschafft!" : u.aelter ? "Tagesrunde" : "Deine Tagesrunde";
      const text = offen ? `Aufgabe ${offen.pos + 1} von ${offen.gesamt} wartet auf dich.` : t.fertig ? "Magst du noch eine Runde?" : `${t.aufgaben} Aufgaben, etwa ${t.minuten} Minuten`;
      const held = waehlbar(el("button", { class: "lo-held", type: "button", tabindex: "-1", "data-start": "" },
        el("div", { class: "lo-held-text" }, el("h2", { text: titel }), el("p", { text }), el("span", { class: "lo-los", text: offen ? "Weiter" : t.fertig ? "Noch eine Runde" : "Los geht’s" })),
        u.franzi ? franzi(t.fertig && !offen ? "jubel" : "hallo", "lo-franzi") : el("div", { class: "lo-faecherbild" }, ...u.faecher.slice(0, 4).map((f) => fachZeichen(f.id)))), () => (offen ? starte("weiter", {}) : starte("start", { art: "tag" })));
      const truheText = { bereit: "Die Schatztruhe ist bereit!", offen: "Schatztruhe geöffnet. Super Woche!", zu: `Noch ${w.ziel - w.fertig === 1 ? "1 Tag" : (w.ziel - w.fertig) + " Tage"} bis zur Schatztruhe` }[u.truhe] || (w.erreicht ? "Wochenziel geschafft!" : `Dein Ziel: ${w.ziel} Lerntage`);
      const woche = el("div", { class: "lo-woche b-karte" }, el("h3", { text: "Meine Woche" }), wochenPunkte(w), el("div", { class: "lo-truhe" }, u.aelter && u.truhe !== "bereit" ? null : bild(u.truhe === "offen" ? "🎉" : "🎁"), u.truhe === "bereit" ? knopf("Schatztruhe öffnen", truhe) : null, el("span", { text: u.truhe === "bereit" ? "" : u.aelter && !w.erreicht ? `Ziel: ${w.ziel} Lerntage` : truheText })),
        u.serie.tage > 1 ? el("p", { class: "lo-serie", text: `${u.serie.tage} Lerntage am Stück · ${u.serie.joker} Joker übrig` }) : null);
      const faecher = el("div", { class: "lo-faecher", style: `--n: ${Math.max(1, u.faecher.length)}` }, ...u.faecher.map((f) => {
        const k = waehlbar(el("button", { class: "lo-fachkarte", type: "button", tabindex: "-1", "data-fach": f.id, style: `--fach: ${FACH[f.id].farbe}` }, fachZeichen(f.id), el("b", { text: f.name }),
          el("div", { class: "lo-balken" }, el("i", { style: `transform: scaleX(${f.stationen ? f.gekonnt / f.stationen : 0})` })), el("span", { class: "stand", text: f.stationen ? `${f.gekonnt} von ${f.stationen} gekonnt` : "Noch leer" })), () => karte(f.id));
        return k;
      }));
      const abz = knopf(u.abzeichen ? `Abzeichen (${u.abzeichen})` : "Abzeichen", abzeichen);
      if (u.abzeichen) druckStand(api).then((x) => { if (x.aktiv) abz.textContent = `🖨️ Urkunden (${u.abzeichen})`; });      /* 9.1 */
      const unten = el("div", { class: "lo-unten" }, u.faellig ? knopf(`Wiederholen (${u.faellig})`, () => starte("start", { art: "wackel" })) : null, knopf("Was kann ich?", statistik), abz,
        mehrDa() ? knopf("Mehr zum Lernen", () => api.oeffneOrdner("lernen")) : null);
      if (!u.faecher.length) return void blatt([kopf("Lernen", ""), el("div", { class: "b-leer lo-leer" }, el("span", { text: "Hier ist gerade kein Fach eingeschaltet." }), el("span", { class: "leise", text: "Eure Eltern können Fächer auf der Eltern-Seite auswählen." }), mehrDa() ? knopf("Mehr zum Lernen", () => api.oeffneOrdner("lernen")) : null)]);
      blatt([kopf("Lernen", u.aelter ? "" : `Klasse ${u.klasse}`, u.aelter ? null : marke("⭐", String(u.sterne), `${u.sterne} Sterne gesammelt`), u.diamanten.grenze ? marke("💎", `${u.diamanten.heute} von ${u.diamanten.grenze} heute`, "Diamanten heute") : null),
        el("div", { class: "lo-oben" }, held, woche), el("h2", { class: "lo-titel", text: "Meine Fächer" }), faecher, unten,
        u.fehler.length ? el("p", { class: "lo-fehler", text: "Ein Aufgaben-Paket ist beschädigt und fehlt hier. Bitte den Eltern Bescheid sagen." }) : null,
        hilfe(["← → ↑ ↓", "wählen"], ["OK", "öffnen"], ["STOP", "zurück"])],
      { klasse: "lo-start", start: merkFach ? faecher.querySelector(`[data-fach="${merkFach}"]`) : null });
      merkFach = "";                                                /* vom Lernpfad zurück: dasselbe Fach ist gewählt */
      return undefined;
    }

    /* ---------------------------------------------------------------- Klasse wählen (nur wenn die Eltern nichts eingestellt haben) */
    function klassenWahl() {
      const waehle = async (k) => { const d = await lade(() => api.sende("/api/lernen/klasse", { klasse: k }), klassenWahl); if (d) { ton("ok"); uebersicht(); } };
      blatt([el("div", { class: "lo-klassen" }, u.franzi ? franzi("hallo", "lo-franzi") : null, el("h1", { text: "In welche Klasse gehst du?" }), el("p", { class: "leise", text: "Dann suche ich passende Aufgaben für dich aus." }),
        el("div", { class: "lo-klassenreihe" }, ...KLASSEN.map((k) => waehlbar(el("button", { class: "lo-klasse", type: "button", tabindex: "-1" }, el("b", { text: `${k}.` }), el("span", { text: "Klasse" })), () => waehle(k))))),
        hilfe(["← →", "wählen"], ["OK", "das bin ich"], ["STOP", "zurück"])], { taste: (t) => { if (!/^[1-4]$/.test(t)) return false; waehle(Number(t)); return true; } });
    }

    /* ---------------------------------------------------------------- Lernpfad: Stationen in Schlangenlinie */
    const REIHE = 6, BREIT = 172 / REIHE, HOCH = 27;
    const ZUSTAND = { gekonnt: "Das kannst du!", wackelt: "Das wackelt gerade. Eine Runde, und es sitzt wieder.", neu: "Noch neu für dich." };
    async function karte(fach, stufe = 0, sid = "") {
      merkFach = fach;
      const d = await lade(() => api.hole(`/api/lernen/karte?fach=${fach}&klasse=${stufe}`), () => karte(fach, stufe, sid));
      if (!d) return;
      const st = d.stationen, reihen = Math.ceil(st.length / REIHE), ort = (i) => { const r = Math.floor(i / REIHE), sp = i % REIHE; return [(r % 2 ? REIHE - 1 - sp : sp) * BREIT + BREIT / 2, r * HOCH + 10]; };
      let weg = "";
      st.forEach((_, i) => {
        const [x, y] = ort(i);
        if (!i) weg += `M${x} ${y}`; else if (i % REIHE) weg += `L${x} ${y}`; else { const aussen = x > 86 ? 1 : -1; weg += `C${x + aussen * 15} ${y - HOCH} ${x + aussen * 15} ${y} ${x} ${y}`; }
      });
      const feld = el("div", { class: "lp-feld", style: `height: ${reihen * HOCH}rem` }, s("svg", { viewBox: `0 0 172 ${Math.max(1, reihen * HOCH)}`, class: "lp-weg", "aria-hidden": "true" }, s("path", { d: weg })));
      const knoten = st.map((x, i) => {
        const [px, py] = ort(i);
        const ring = s("svg", { viewBox: "0 0 100 100", class: "ring", "aria-hidden": "true" });
        for (let j = 0; j < x.von; j++) {                          /* ein Bogen je Tag, an dem die Station sitzen muss */
          const teil = 360 / x.von, von = j * teil + (x.von > 1 ? 7 : 0), bis = (j + 1) * teil - (x.von > 1 ? 7 : .1), p = (w) => `${50 + 46 * Math.sin(w * Math.PI / 180)} ${50 - 46 * Math.cos(w * Math.PI / 180)}`;
          ring.append(s("path", { d: `M${p(von)}A46 46 0 ${bis - von > 180 ? 1 : 0} 1 ${p(bis)}`, class: j < x.tage ? "voll" : "" }));
        }
        const k = waehlbar(el("button", { class: `lp-station ${x.zustand}${/[➕➖✖➗]/u.test(x.symbol) ? " dunkel" : ""}`, type: "button", tabindex: "-1", "data-sid": x.sid, style: `left: ${px}rem; top: ${py}rem` }, el("span", { class: "kreis" }, ring, bild(x.symbol),
          x.zustand === "gekonnt" ? el("i", { class: "zeichen" }, haken()) : x.zustand === "wackelt" ? el("i", { class: "zeichen", text: "!" }) : null), el("span", { class: "name", text: x.name }), x.jetzt_dran ? el("span", { class: "hier", text: "Hier weiter" }) : null), () => waehleStation(x));
        k.__x = x;
        return k;
      });
      feld.append(...knoten);
      const info = el("div", { class: "lp-info" }), wahl = d.eigene_stufe && !u.aelter && fach !== "wissen" ? el("div", { class: "lp-klassen" }, ...KLASSEN.map((k) => waehlbar(el("button", { class: "b-marke" + (k === d.stufe ? " an" : ""), type: "button", tabindex: "-1", text: `Klasse ${k}` }), () => karte(fach, k)))) : null;
      const zurueck = () => karte(fach, stufe, letzte);
      let letzte = sid;
      const waehleStation = (x) => {
        letzte = x.sid;
        if (!x.sprechen) return starte("start", { art: "station", sid: x.sid }, { zurueck });
        return blatt([kopf(x.name, x.ziel), el("div", { class: "b-leer lo-leer" }, bild(x.symbol, "lb-bild"), el("span", { text: "Was möchtest du machen?" }), el("div", { class: "la-knoepfe" }, knopf("Üben", () => starte("start", { art: "station", sid: x.sid }, { zurueck })), knopf("Nachsprechen", () => nachsprechen(x, zurueck)))), hilfe(["← →", "wählen"], ["OK", "los"], ["STOP", "zurück"])], { zurueck });
      };
      const gekonnt = st.filter((x) => x.zustand === "gekonnt" || x.zustand === "wackelt").length;
      blatt([kopf(d.name, st.length ? `${gekonnt} von ${st.length} gekonnt` : "", wahl),
        st.length ? el("div", { class: "lp-rahmen", "data-rollt": "" }, feld) : el("div", { class: "b-leer lo-leer" }, el("span", { text: "Für diese Klasse gibt es hier noch keine Stationen." })), info,
        hilfe(["← → ↑ ↓", "Station wählen"], ["OK", "üben"], ["STOP", "zurück"])],
      { klasse: "lo-karte", zurueck: uebersicht, frei: true, start: knoten.find((k) => k.__x.sid === sid) || knoten.find((k) => k.__x.jetzt_dran) || knoten[0],
        beiWahl(k) {
          const x = k?.__x;
          info.replaceChildren(...(x ? [el("b", { text: x.ziel }), el("span", { text: x.zustand === "dran" ? (x.tage ? `Sitzt schon an ${x.tage} von ${x.von} Tagen.` : `Angefangen: ${x.richtig} von ${x.gesamt} richtig.`) + (x.vor ? ` Früher schon ${"⭐".repeat(x.vor)}` : "") : ZUSTAND[x.zustand] })] : [el("b", { text: "Du kannst auch in andere Klassen schauen." }), el("span", { text: "Auch dort zählt jede geschaffte Station." })]));
        } });
    }
    async function nachsprechen(x, zurueck) {
      const o = await lade(async () => (await import("./lern-sprechen.js")).sprechen({ box, api, zurueck, nochmal: () => nachsprechen(x, zurueck) }, x), () => nachsprechen(x, zurueck));
      if (o) zeige(o);
    }

    /* ---------------------------------------------------------------- Was kann ich? */
    async function statistik() {
      const d = await lade(() => api.hole("/api/lernen/statistik"), statistik);
      if (!d) return;
      const liste = (titel, l, leer, klasse) => el("div", { class: "b-karte ls-liste " + klasse }, el("h2", { text: titel }), l.length ? el("div", { class: "rollt", "data-rollt": "" }, ...l.map((x) => waehlbar(el("button", { class: "ls-eintrag", type: "button", tabindex: "-1" }, fachZeichen(x.fach, "klein"), el("span", { text: x.name })), () => starte("start", { art: "station", sid: x.sid }, { zurueck: statistik }))))
        : el("p", { class: "leise", text: leer }));
      const hoechst = Math.max(10, ...d.woche.tage.map((t) => t.minuten)), min = d.woche.tage.reduce((n, t) => n + t.minuten, 0);
      const woche = el("div", { class: "b-karte ls-woche" }, el("h2", { text: "Meine Woche" }), el("div", { class: "ls-saeulen", role: "img", "aria-label": `${min} Minuten gelernt` }, ...d.woche.tage.map((t, i) => el("div", { class: t.heute ? "heute" : "" }, el("small", { text: t.minuten || "" }), el("i", { style: `height: ${Math.max(.6, t.minuten / hoechst * 17)}rem` }), el("span", { text: ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][i] })))),
        el("p", { text: min ? `${min} ${min === 1 ? "Minute" : "Minuten"} gelernt` : "Diese Woche geht es frisch los." }));
      const f = el("div", { class: "b-karte ls-faecher" }, ...d.faecher.map((x) => el("div", { style: `--fach: ${FACH[x.id].farbe}` }, fachZeichen(x.id, "klein"), el("span", { text: x.name }), el("div", { class: "lo-balken" }, el("i", { style: `transform: scaleX(${x.stationen ? x.gekonnt / x.stationen : 0})` })), el("b", { text: `${x.gekonnt} / ${x.stationen}` }))));
      const zahlen = [[d.aufgaben, "Aufgaben gelöst"], [d.gelernt, "Fehler ausgebügelt"], [d.serie_best, "längste Serie (Tage)"]];
      blatt([kopf("Was kann ich?", u.name), el("div", { class: "ls-gitter" }, liste("Das kann ich", d.kann, "Hier sammeln sich deine Stationen, sobald sie an drei Tagen sitzen.", "kann"), liste("Das wackelt noch", d.wackelt, "Gerade wackelt nichts. Prima!", "wackelt"), woche, f,
        el("div", { class: "b-karte ls-zahlen" }, ...zahlen.map(([n, t]) => el("div", {}, el("b", { text: n.toLocaleString("de-DE") }), el("span", { text: t })))))
        , d.faellig || !d.kann.length && !d.wackelt.length ? el("div", { class: "lo-unten" }, knopf(d.faellig ? `Fehler wiederholen (${d.faellig})` : "Zur Tagesrunde", () => starte("start", { art: d.faellig ? "wackel" : "tag" }))) : null, hilfe(["← → ↑ ↓", "wählen"], ["OK", "üben"], ["STOP", "zurück"])], { klasse: "lo-stat", zurueck: uebersicht });
    }

    /* ---------------------------------------------------------------- Abzeichen */
    async function abzeichen() {
      const d = await lade(async () => ({ ...(await api.hole("/api/lernen/statistik")), ...await druckStand(api).then((x) => ({ druck: x.aktiv, bitten: x.bitten })) }), abzeichen);
      if (!d) return;
      const gefragt = (x) => d.bitten.some((b) => b.art === "urkunde" && b.titel === "Urkunde: " + x.name && b.stand !== "nein");
      const auffrischen = (x) => starte("start", { art: "station", sid: x.sid }, { zurueck: abzeichen });
      /* 9.0.4: mit Drucker fragt OK erst, was das Kind möchte */
      const waehle = (x) => { if (!d.druck) { auffrischen(x); return; }
        blatt([kopf(x.name, `Gekonnt seit ${datum(x.seit)}`), el("div", { class: "b-leer lo-leer" }, bild(x.symbol, "lb-bild"), knopf("🖨️ Urkunde ausdrucken", () => urkunde(x)), knopf("Noch einmal üben", () => auffrischen(x))),
          hilfe(["↑ ↓", "wählen"], ["OK", "los"], ["STOP", "zurück"])], { zurueck: abzeichen }); };
      const urkunde = async (x) => {
        try {
          const u = await api.hole("/api/lernen/urkunde?sid=" + encodeURIComponent(x.sid)), vorher = seite;
          const f = druckFrage(box, api, { art: "urkunde", titel: "Urkunde: " + x.name, urkunde: u }, () => { if (seite === ich) zeige(vorher); });
          const ich = { taste: (t) => f.taste(t), schliesse: () => f.schliesse() };
          zeige(ich);
        } catch (e) { api.hinweis(e.message, 5000); ton("fehler"); }
      };
      const info = el("div", { class: "lp-info" });
      const k = d.abzeichen.map((x) => { const m = waehlbar(el("button", { class: "lo-medaille", type: "button", tabindex: "-1", style: `--fach: ${FACH[x.fach].farbe}` }, el("span", { class: "band" }), el("span", { class: "muenze" }, bild(x.symbol)), el("span", { class: "name", text: x.name }), d.druck ? el("span", { class: "druck", text: gefragt(x) ? "✅ unterwegs" : "🖨️ Urkunde" }) : null), () => waehle(x)); m.__x = x; return m; });
      blatt([kopf(d.druck && k.length ? "Meine Abzeichen und Urkunden" : "Meine Abzeichen", k.length ? (k.length === 1 ? "1 Abzeichen" : `${k.length} Abzeichen`) : ""), k.length ? el("div", { class: "lo-medaillen", "data-rollt": "" }, ...k) : el("div", { class: "b-leer lo-leer" }, u.franzi ? franzi("froh") : null, el("span", { text: "Dein erstes Abzeichen wartet auf dich." }), el("span", { class: "leise", text: "Du bekommst es, wenn eine Station an drei Tagen sitzt." }), knopf("Zur Übersicht", uebersicht)), k.length ? info : null,
        hilfe(["← → ↑ ↓", "anschauen"], ["OK", k.length ? (d.druck ? "auswählen" : "auffrischen") : "zurück"], ["STOP", "zurück"])], { klasse: "lo-abz", zurueck: uebersicht,
        beiWahl: (m) => m?.__x && info.replaceChildren(el("b", { text: `Gekonnt seit ${datum(m.__x.seit)}` }), el("span", { text: d.druck ? "OK: Urkunde ausdrucken oder noch einmal üben" : u.aelter ? "" : "Mama und Papa können dir dafür eine Urkunde drucken." })) });
    }

    /* ---------------------------------------------------------------- Schatztruhe der Woche */
    async function truhe() {
      const d = await lade(() => api.sende("/api/lernen/truhe", {}), uebersicht);
      if (!d) return;
      blatt([el("div", { class: "b-leer lo-leer lo-schatz" }, bild("🎁", "lb-bild"), el("h1", { text: "Deine Schatztruhe!" }), ...d.inhalt.map((t) => el("p", { text: t })), knopf("Danke!", uebersicht))], { zurueck: uebersicht });
      ton("sieg");
      if (!u.aelter && document.documentElement.dataset.animation !== "aus") feier(box.firstChild, u.franzi);
    }

    box.append(el("div", { class: "b-warten", text: "Einen Moment …" }));
    stilLaden().then(() => { if (!zu) return uebersicht(); return null; });
    return { taste: (t) => (seite && !(heim && t === "Escape") ? seite.taste(t) : false), schliesse() { zu = true; seite?.schliesse?.(); } };
  },
};
