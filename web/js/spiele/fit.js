/* FernsehFranzi 9.3 - Fit mit Franzi: zehn kurze Kurse zum Mitturnen und der Regenbogen-Teller (fit.py). Kein Wiegen, keine Kalorien, keine Noten.
 * Übungen und Fakten stehen in fit-daten.js, die bewegliche Figur in fit-figur.js. */
import { el, franzi, protokoll, schreibe, stufe } from "../gemeinsam.js";
import { waehlbar, knopf, seitenFokus, hilfe } from "../bausteine.js";
import { sage, stimmeAn, stimmeVorab, verstumme } from "../sprache.js";
import { ton, konfetti, liedSpielen, musikDaneben } from "./kern.js";
import { motiveDa } from "./spielgrafik.js";
import { feier, flaechen } from "./abenteuer.js";
import { andenkenKarte } from "./spielstand.js";
import { turner, haltungBei } from "./fit-figur.js";
import { BEWEGUNG, UEBUNGEN, LIED, GRUPPE, SPEISE } from "./fit-daten.js";

for (const href of ["/css/spielgrafik.css", "/css/fit.css"]) if (!document.querySelector(`link[href="${href}"]`)) document.head.append(el("link", { rel: "stylesheet", href }));
const TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], BEREIT_S = 9;
const minuten = (k) => Math.round((UEBUNGEN[k].reduce((s, u) => s + u[3], 0) + UEBUNGEN[k].length * BEREIT_S) / 60);

export default {
  titel: "Fit mit Franzi", symbol: "👟",
  oeffne(box, api) {
    const wurzel = el("div", { class: "b-wurzel ab fit" });
    box.append(wurzel);
    let d = null, ansicht = null, karte = null, tot = false, figur = null;
    const fehler = (e) => { api.hinweis(e.message || "Das hat nicht geklappt."); ton("fehler"); };
    const zurueckTaste = (t) => t === "Escape" || t === "Backspace";
    stimmeAn().catch(() => {});

    function seite(klasse, [titel, unter = "", marke = ""], inhalt, fuss = [["OK", "auswählen"], ["STOP", "zurück"]]) {
      ansicht?.ende?.(); ansicht = null; karte?.zu(); karte = null; flaechen().frei(wurzel);
      wurzel.className = "b-wurzel ab fit " + klasse;
      wurzel.replaceChildren(el("div", { class: "ab-seite" }, el("header", { class: "ab-kopf" }, el("div", {}, el("h1", { text: titel }), unter ? el("p", { text: unter }) : null), marke ? el("div", { class: "ab-marke", text: marke }) : null), ...inhalt.filter(Boolean), hilfe(...fuss)));
      const f = seitenFokus(wurzel, { ton });
      f.waehle(wurzel.querySelector("[data-start]") || wurzel.querySelector("[data-f]"));
      return f;
    }

    /* ---------------------------------------------------------------- Übersicht */
    function eingang(start = "") {
      const erster = start || d.kurse.find((k) => k.frei && !k.oft)?.id || d.kurse.find((k) => k.frei).id;
      const kurse = d.kurse.map((k) => {
        const fehlt = k.ab - d.trainingstage;
        const e = waehlbar(el("button", { class: "fit-kurs" + (k.frei ? "" : " zu") + (d.heute.includes(k.id) ? " heute" : "") }, el("i", { text: k.frei ? k.zeichen : "🔒" }), el("b", { text: k.name }),
          el("span", { text: k.frei ? `${minuten(k.id)} Minuten${k.oft ? ` · ${k.oft}-mal` : ""}` : fehlt === 1 ? "Noch 1 Trainingstag" : `Noch ${fehlt} Trainingstage` })), () => {
          if (!k.frei) { ton("fehler"); return api.hinweis(fehlt === 1 ? "Noch ein Trainingstag, dann geht dieser Kurs auf." : `Noch ${fehlt} Trainingstage, dann geht dieser Kurs auf.`); }
          ton("ok"); turnen(k);
        });
        if (k.id === erster) e.dataset.start = "1";
        return e;
      });
      const farben = Object.entries(d.farben).map(([f, da]) => el("i", { class: da.length ? "da" : "", style: `--f: ${GRUPPE[f][1]}` })), n = Object.values(d.farben).filter((x) => x.length).length;
      const teller = waehlbar(el("button", { class: "fit-teller-tuer" }, el("i", { text: "🌈" }), el("div", {}, el("b", { text: "Regenbogen-Teller" }), el("span", { text: d.regenbogen_woche ? "Alle fünf Farben geschafft!" : `${n} von 5 Farben diese Woche` })), el("div", { class: "fit-farben" }, ...farben)), () => { ton("ok"); tellerSeite(); });
      if (start === "teller") { teller.dataset.start = "1"; for (const k of kurse) delete k.dataset.start; }
      const f = seite("fit-start", ["Fit mit Franzi", d.heute.length ? "Heute hast du schon geturnt. Noch eine Runde?" : "Such dir einen Kurs aus und mach mit.", `👟 ${d.trainingstage} ${d.trainingstage === 1 ? "Trainingstag" : "Trainingstage"}`],
        [el("div", { class: "fit-kurse" }, ...kurse), el("div", { class: "fit-unten" }, el("div", { class: "fit-woche" }, ...TAGE.map((t, i) => el("div", { class: (d.woche[i] ? "da" : "") + (i === d.wochentag ? " heute" : "") }, el("i", { text: d.woche[i] ? "👟" : "" }), el("span", { text: t })))), teller)]);
      ansicht = { taste: (t) => f.taste(t), haupt: true };
    }

    /* ---------------------------------------------------------------- Mitturnen */
    async function turnen(k) {
      const liste = UEBUNGEN[k.id], leinwand = el("canvas", { width: 1100, height: 900 }), g = leinwand.getContext("2d");
      const name = el("h2", {}), ansage = el("p", {}), rest = el("b", {}), wort = el("span", {}), ring = el("div", { class: "fit-ring" }, rest, wort), punkte = el("div", { class: "fit-punkte" }, ...liste.map(() => el("i", {})));
      const pauseSchild = el("div", { class: "fit-pause", hidden: true }, el("b", { text: "Pause" }), el("span", { text: "OK: weiter" }));
      let nr = 0, teil = "bereit", t0 = 0, vorher = 0, rahmen = 0, letzte = -1, pausiert = false, weg = false, lied = null, gemalt = -1, bewegt = 0, gefuellt = "";
      const jetzt = () => performance.now(), ruhig = k.id === "ruhe", stehen = stufe() === "aus";
      seite("fit-turnen", [k.name], [el("div", { class: "fit-buehne" }, leinwand, pauseSchild), el("div", { class: "fit-tafel" }, punkte, name, ansage, ring)], [["OK", "Pause"], ["STOP", "aufhören"]]);
      wurzel.style.setProperty("--kurs", ruhig ? "#8fb8e8" : "#ffd046");
      const musik = (an) => { lied?.(); lied = an && !musikDaneben() ? liedSpielen(LIED[k.id], .07) : null; };
      function beginne(was) {
        teil = was; t0 = jetzt(); letzte = -1; bewegt = 0;
        const u = liste[nr];
        [...punkte.children].forEach((p, i) => { p.className = i < nr ? "da" : i === nr ? "jetzt" : ""; });
        name.textContent = u[1]; ansage.textContent = u[2]; wurzel.classList.toggle("bereit", was === "bereit"); wort.textContent = was === "bereit" ? "gleich geht es los" : "mach mit!";
        if (was === "bereit") { musik(false); sage(`${u[1]}. ${u[2]}`); } else { ton("ok"); musik(true); }
      }
      function pause(an) {
        pausiert = an; pauseSchild.hidden = !an; ton(an ? "bewegen" : "ok");
        if (an) { vorher = jetzt() - t0; musik(false); verstumme(); } else { t0 = jetzt() - vorher; if (teil === "los") musik(true); wach(); rahmen = requestAnimationFrame(schleife); }
      }
      const wach = () => { const ff = window.FernsehFranzi?.zustand; if (ff) ff.letzteTaste = Date.now(); };          /* beim Turnen drückt niemand Tasten: kein Bildschirmschoner */
      function schleife() {
        if (weg || pausiert) return;
        rahmen = requestAnimationFrame(schleife);
        const ms = jetzt() - t0, dauer = teil === "bereit" ? BEREIT_S : liste[nr][3], s = Math.max(0, Math.ceil(dauer - ms / 1000));
        if (s !== letzte) {
          letzte = s; schreibe(rest, s); wach();
          if (s > 0 && s <= 3) ton("bewegen");
          if (s === 0) {
            if (teil === "bereit") return beginne("los");
            ton("sieg"); nr++;
            if (nr < liste.length) return beginne("bereit");
            weg = true; cancelAnimationFrame(rahmen); musik(false); return fertig();
          }
        }
        const anteil = (Math.floor(Math.min(1, ms / 1000 / dauer) * (stufe() === "hoch" ? 720 : 120)) / 120 / (stufe() === "hoch" ? 6 : 1)).toFixed(4);
        if (anteil !== gefuellt) ring.style.setProperty("--t", gefuellt = anteil);                            /* v10: der Ring muss nicht 60-mal in der Sekunde neu gemalt werden */
        const bild = Math.floor(ms / 33);                                                                    /* 30 Bilder je Sekunde genügen, auch am Pi 3 */
        if (!figur || bild === gemalt || (stehen && Math.floor(ms / 100) === bewegt)) return;
        gemalt = bild; bewegt = Math.floor(ms / 100);
        const b = BEWEGUNG[liste[nr][0]], p = haltungBei(b, teil === "bereit" && !stehen ? ms * .8 : ms, !stehen);
        g.clearRect(0, 0, 1100, 900); figur.zeichne(g, p, 550, 850, 600);
      }
      async function fertig() {
        try {
          const a = await api.sende("/api/fit/geschafft", { kurs: k.id });
          if (tot) return;
          if (a.kurse) d = a;
          const neu = a.neuer_kurs;
          sage("Geschafft! Das war stark. Trink einen Schluck Wasser.");
          karte = feier(wurzel, { titel: "Stark geturnt!", text: `${k.name}: alle ${liste.length} Übungen geschafft. Trink jetzt einen Schluck Wasser.`, jubel: true, neu: [...(a.diamanten ? [{ text: "Für dein Training heute", diamanten: a.diamanten }] : []), ...(neu ? [{ text: `Neuer Kurs: ${neu}` }] : [])],
            knoepfe: [["Fertig", () => eingang(k.id)], ["Noch ein Kurs", () => eingang()]] });
          andenkenKarte(a.neu);
        } catch (e) { fehler(e); if (!tot) eingang(k.id); }
      }
      ansicht = {
        taste(t) { if (zurueckTaste(t)) { eingang(k.id); return true; } if (t === "Enter" || t === " ") pause(!pausiert); return true; },
        ende() { weg = true; cancelAnimationFrame(rahmen); musik(false); verstumme(); },
        pruefen: { spring: (n, was = "los") => { nr = n; beginne(was); }, ende: () => { nr = liste.length - 1; beginne("los"); t0 -= (liste[nr][3] - .2) * 1000; }, stand: () => ({ nr, teil, rest: letzte, pausiert }) },
      };
      wurzel.querySelector(".fit-buehne").addEventListener("click", () => pause(!pausiert));
      stimmeVorab(liste.map((u) => `${u[1]}. ${u[2]}`));
      beginne("bereit"); rahmen = requestAnimationFrame(schleife);
      if (!figur) { try { const f = await turner(); if (tot) f.frei(); else figur = f; } catch (e) { protokoll("fit/figur")(e); } }
    }

    /* ---------------------------------------------------------------- Regenbogen-Teller */
    function regenbogen() {
      const bogen = Object.entries(GRUPPE).map(([f, [, farbe]], i) => { const r = 172 - i * 26, da = d.farben[f].length; return `<path d="M${200 - r} 190A${r} ${r} 0 0 1 ${200 + r} 190" fill="none" stroke="#4a1808" stroke-width="28"/><path d="M${200 - r} 190A${r} ${r} 0 0 1 ${200 + r} 190" fill="none" stroke="${da ? farbe : "#efe3d2"}" stroke-width="21"/>`; }).join("");
      const k = el("div", { class: "fit-bogen" }); k.innerHTML = `<svg viewBox="0 0 400 206" xmlns="http://www.w3.org/2000/svg">${bogen}</svg>`;      /* fester Inhalt aus diesem Modul */
      return k;
    }
    function tellerSeite(start = "", satz = "") {
      const n = Object.values(d.farben).filter((x) => x.length).length;
      const reihen = Object.entries(d.speisen).map(([f, liste]) => el("div", { class: "fit-reihe", style: `--f: ${GRUPPE[f][1]}` }, el("h3", { text: GRUPPE[f][0] }), ...liste.map((s, i) => {
        const auf = d.teller.includes(s), k = waehlbar(el("button", { class: "fit-speise" + (auf ? " auf" : "") + (d.probiert.includes(s) ? " kennt" : "") }, el("i", { text: SPEISE[s][0] }), el("span", { text: SPEISE[s][1] })), () => essen(s), { name: SPEISE[s][1] });
        if (s === start || (!start && f === "rot" && !i)) k.dataset.start = "1";
        return k;
      })));
      const teller = el("div", { class: "fit-teller" }, ...(d.teller.length ? d.teller.slice(-9).map((s) => el("i", { text: SPEISE[s][0] })) : [el("span", { text: "Noch leer" })]));
      const f = seite("fit-essen", ["Regenbogen-Teller", "Was hast du heute gegessen? Schaffst du in einer Woche alle fünf Farben?", `${d.probiert.length} von 30 probiert`],
        [el("div", { class: "fit-tisch" }, el("div", { class: "fit-regal" }, ...reihen), el("aside", { class: "fit-links" }, regenbogen(), el("b", { class: "fit-zahl", text: d.regenbogen_woche ? "Regenbogen voll!" : `${n} von 5 Farben` }), teller, el("p", { class: "fit-satz", text: satz || "Tipp an, was du heute gegessen hast." })))],
        [["OK", "auf den Teller"], ["STOP", "zurück"]]);
      ansicht = { taste: (t) => (zurueckTaste(t) ? (eingang("teller"), true) : f.taste(t)) };
    }
    let isst = false;
    async function essen(s) {
      if (isst) return;
      isst = true;
      try {
        const a = await api.sende("/api/fit/teller", { speise: s });
        if (tot) return;
        if (a.speisen) d = a;
        const auf = d.teller.includes(s);
        ton(a.voll ? "sieg" : auf ? "ok" : "bewegen");
        tellerSeite(s, auf ? SPEISE[s][2] : "");
        if (a.voll) {
          if (stufe() !== "aus") konfetti(wurzel);
          karte = feier(wurzel, { titel: "Regenbogen voll!", text: "Du hast in dieser Woche alle fünf Farben gegessen.", jubel: true, neu: a.diamanten ? [{ text: "Für deinen Regenbogen", diamanten: a.diamanten }] : [], knoepfe: [["Lecker!", () => tellerSeite(s)]] });
        }
        andenkenKarte(a.neu);
      } catch (e) { fehler(e); }
      finally { isst = false; }
    }

    wurzel.append(el("p", { class: "ab-laedt", text: "Franzi zieht die Turnschuhe an …" }));
    Promise.all([api.hole("/api/fit"), motiveDa("👟🌈🔒" + Object.values(SPEISE).map((s) => s[0]).join(""))]).then(([a]) => { if (!tot) { d = a; eingang(); } }).catch((e) => { protokoll("fit")(e); if (!tot) fehler(e); });
    return {
      taste(t) {
        if (karte) return karte.taste(t) || (zurueckTaste(t) ? (eingang(), true) : true);
        if (!ansicht) return false;
        if (ansicht.haupt && zurueckTaste(t)) return false;
        return ansicht.taste(t);
      },
      schliesse() { tot = true; ansicht?.ende?.(); karte?.zu(); figur?.frei(); flaechen().schluss(wurzel); },
      pruefen: () => ansicht?.pruefen, stand: () => d,
    };
  },
};
