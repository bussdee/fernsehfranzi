/* FernsehFranzi 9.2 - Der Zauberstift: Linien malen, die echt werden. Regeln und Rätsel stehen in zauberstift-welt.js.
 *
 * Bedienung: Stift oder Maus malen direkt ins Bild. Mit Joypad und Fernbedienung führen die Pfeile eine Stiftspitze; OK setzt den Anfang, noch einmal OK
 * das Ende (von dort geht es gleich weiter). Links neben dem Bild liegt die Leiste mit Stiften, „Zurück“, „Tipp“ und „Los!“.
 * Zwei Leinwände: unten Welt und Striche (nur neu, wenn sich etwas ändert), oben Franzi und alles, was sich bewegt (nur ihre Stellen werden erneuert). */
import { el, schreibe, stufe } from "../gemeinsam.js";
import { waehlbar, zeichen as symbol, knopf, seitenFokus, hilfe } from "../bausteine.js";
import { ton, gehalten, hafter } from "./kern.js";
import { zeichen, szene, motiveDa } from "./spielgrafik.js";
import { TINTE, WIRBEL, strich, kasten, stacheln, nebel, wirbel, kanone, tuer, eis, schalter, tor } from "./zauberstift-bild.js";
import { spielstand, feier, flaechen, franziBild, zufall } from "./abenteuer.js";
import { TAGE } from "./zauberstift-tage.js";
import { werkstatt } from "./zauberstift-werkstatt.js";
import { rest as nochHeute, zaehle, tag } from "./tagesmass.js";
import { B, H, R, DT, WELTEN, HELL, RAETSEL, laenge, inNebel, verbraucht, fahrt, alsStriche, wertung } from "./zauberstift-welt.js";

const STIFTE = { holz: ["Holz", "Brücken und Rampen"], gummi: ["Gummi", "lässt Franzi hüpfen"], seil: ["Seil", "Franzi saust daran entlang"] };
const OFFEN_VORAUS = 2, NEU_AM_TAG = 3;          /* so viele ungelöste Rätsel sind zugleich offen - niemand bleibt hängen */

/* ------------------------------------------------------------------ Spiel */
export default {
  titel: "Der Zauberstift", symbol: "🪄",
  oeffne(box, api) {
    const h = hafter(), wurzel = el("div", { class: "b-wurzel ab zs" });
    box.append(wurzel);
    let S = null, ansicht = null, karte = null, tot = false;
    const f = {};                                                       /* fertige Franzi-Bilder */
    const wach = () => { const ff = window.FernsehFranzi?.zustand; if (ff) ff.letzteTaste = Date.now(); };

    const sterneVon = (i) => S.d.sterne[i] || 0;
    const summe = () => RAETSEL.reduce((s, _, i) => s + sterneVon(i), 0);
    const offen = (i) => { let zu = 0; for (let n = 0; n < i; n++) if (!sterneVon(n)) zu++; return zu < OFFEN_VORAUS; };

    const geloest = () => S.d.tage || 0, heuteFertig = () => S.d.tagAm === tag();      /* Rätsel des Tages: jeden Tag das nächste, 100 Stück, dann von vorn */
    const nochNeues = () => nochHeute(S.d, "neu", NEU_AM_TAG);
    const morgen = () => { ton("ok"); karte = feier(wurzel, { titel: "Für heute ist der Zauberstift leer", text: "Drei neue Rätsel hast du heute geschafft! Morgen ist er wieder voll. Alte Rätsel und das Rätsel des Tages kannst du trotzdem spielen.", jubel: false, knoepfe: [["Gut", () => { karte.zu(); karte = null; }]] }); };

    /* ---------------------------------------------------------------- Karte mit allen Rätseln */
    function zeigeKarte(wahl = null) {
      ansicht?.ende?.(); karte?.zu(); karte = null;
      const naechstes = wahl ?? Math.max(0, RAETSEL.findIndex((_, i) => !sterneVon(i) && offen(i)));
      const wege = WELTEN.map((w, wi) => el("section", { class: "zs-weg", style: `--bild: url(/bilder/spiele/gemalt/${w.bild}.jpg)` }, el("h2", { text: w.name }),
        el("div", { class: "zs-punkte" }, ...RAETSEL.map((r, i) => {
          if (r.welt !== wi) return null;
          const auf = offen(i), k = waehlbar(el("button", { class: "zs-punkt" + (sterneVon(i) ? " fertig" : "") + (auf ? "" : " zu") }, el("b", { text: auf ? String(i + 1) : "🔒" }),
            auf ? el("span", { class: "zs-mini", text: "⭐".repeat(sterneVon(i)) }) : null), () => (!auf ? (ton("fehler"), api.hinweis("Löse erst die Rätsel davor.")) : !sterneVon(i) && !nochNeues() ? morgen() : zeigeRaetsel(i)), { name: `${r.name}, ${sterneVon(i)} Sterne` });
          if (i === naechstes) k.dataset.start = "1";
          return k;
        }))));
      const kopf = el("header", { class: "ab-kopf" }, el("div", {}, el("h1", { text: "Der Zauberstift" }), el("p", { text: "Mal Linien. Sie werden echt." })), el("div", { class: "ab-marke", text: `⭐ ${summe()} von ${RAETSEL.length * 3}` }));
      const fertigHeute = heuteFertig(), tages = waehlbar(el("button", { class: "zs-tages" + (fertigHeute ? " fertig" : "") }, el("i", { text: fertigHeute ? "✔" : "🌞" }), el("span", {}, el("b", { text: fertigHeute ? "Rätsel des Tages gelöst!" : "Rätsel des Tages" }), el("small", { text: fertigHeute ? "Morgen wartet ein neues." : TAGE[geloest() % TAGE.length].name })), el("em", { text: `${geloest()} gelöst` })), () => zeigeRaetsel(-1), { name: "Rätsel des Tages" });
      const eigene = (S.d.eigene || []).length, bauen = waehlbar(el("button", { class: "zs-tages zs-bauen" }, el("i", { text: "🔨" }), el("span", {}, el("b", { text: "Rätsel-Werkstatt" }), el("small", { text: eigene ? `${eigene} eigene Rätsel` : "Bau dein eigenes Rätsel!" }))), () => { ton("ok"); werkstattAuf(); }, { name: "Rätsel-Werkstatt" });
      if (wahl === -2) { wurzel.querySelector("[data-start]")?.removeAttribute("data-start"); wege.forEach((w) => w.querySelector("[data-start]")?.removeAttribute("data-start")); tages.removeAttribute("data-start"); bauen.dataset.start = "1"; }
      if (wahl === -1 || (wahl === null && !fertigHeute && !nochNeues())) { wurzel.querySelector("[data-start]")?.removeAttribute("data-start"); tages.dataset.start = "1"; wege.forEach((w) => w.querySelector("[data-start]")?.removeAttribute("data-start")); }
      wurzel.replaceChildren(el("div", { class: "ab-seite zs-karte" }, kopf, el("div", { class: "zs-oben" }, tages, bauen), el("div", { class: "zs-wege" }, ...wege), hilfe(["OK", "spielen"], ["STOP", "zurück"])));
      const fokus = seitenFokus(wurzel, { ton });
      fokus.waehle(wurzel.querySelector("[data-start]") || wurzel.querySelector("[data-f]"));
      ansicht = { taste: (t) => fokus.taste(t) };
    }

    /* ---------------------------------------------------------------- 10.0: eigene Rätsel */
    function werkstattAuf() {
      ansicht?.ende?.(); karte?.zu(); karte = null; ansicht = null;
      werkstatt({ api, wurzel, S, franzi: (g, x, y) => { if (f.froh) { g.drawImage(f.froh, x - 41, y - R * 0.2 - 40, 82, 82); g.beginPath(); g.arc(x, y - R * 0.2 + 2, R + 6, 0, 7); g.fillStyle = "rgba(190,235,255,.28)"; g.fill(); g.lineWidth = 5; g.strokeStyle = TINTE; g.stroke(); } },
        setze: (a) => { karte?.zu(); karte = null; ansicht?.ende?.(); ansicht = a; }, zurueck: () => zeigeKarte(-2), spielen: (e) => zeigeRaetsel(-9, e) }).uebersicht();
    }

    /* ---------------------------------------------------------------- Ein Rätsel (eigen = aus der Werkstatt) */
    function zeigeRaetsel(nr, eigen = null) {
      ansicht?.ende?.(); karte?.zu(); karte = null;
      const tages = !eigen && nr < 0, tnr = heuteFertig() ? Math.max(0, geloest() - 1) : geloest(), r = eigen ? eigen.r : tages ? TAGE[tnr % TAGE.length] : RAETSEL[nr], welt = WELTEN[r.welt], hh = hafter(), sparsam = stufe() !== "hoch", F = sparsam ? 2 / 3 : 0.8, fl = flaechen();      /* so fein wie der Fernseher sie zeigt */
      const unten = fl.neu(Math.round(B * F), H * F), oben = fl.neu(Math.round(B * F), H * F);
      const gu = unten.getContext("2d"), go = oben.getContext("2d"); gu.scale(F, F); go.scale(F, F);
      const z = { striche: [], stift: r.stifte[0], fokus: "leiste", x: r.start[0] + 90, y: r.start[1] - 60, zug: null, lauf: null, versuche: 0, tipp: 0, schmutz: [], funken: [] };
      const feld = el("div", { class: "zs-feld" }, unten, oben);
      const balken = el("i"), rest = el("span"), blase = el("div", { class: "zs-satz", text: r.satz });
      const tasten = {};
      const taste = (id, name, sym, tun, klasse = "") => (tasten[id] = waehlbar(el("button", { class: "zs-taste " + klasse }, sym, el("span", { text: name })), tun, { name }));
      const probe = (s) => { const c = el("canvas", { width: 150, height: 56, class: "zs-probe" }); strich(c.getContext("2d"), s, s === "seil" ? [[22, 38], [70, 16], [116, 24]] : [[18, 38], [60, 22], [132, 26]]); return c; };
      const leiste = el("nav", { class: "zs-leiste" },
        ...r.stifte.map((s) => taste("stift-" + s, STIFTE[s][0], probe(s), () => { z.stift = s; markieren(); ton("ok"); insFeld(); }, "zs-stift")),
        taste("zurueck", "Zurück", symbol("zurueck"), () => { if (z.lauf) halt(); if (z.striche.length) { z.striche.pop(); ton("bewegen"); malen(); } else ton("fehler"); }),
        taste("tipp", "Tipp", el("em", { text: "💡" }), () => { if (z.lauf) halt(); z.tipp = Math.min(r.loesung.length, z.tipp + 1); ton("ok"); malen(); api.hinweis("Mal die gepunktete Linie nach."); }),
        el("div", { class: "zs-luft" }), taste("los", "Los!", symbol("play"), () => (z.lauf ? halt() : los()), "zs-los"));
      wurzel.replaceChildren(el("div", { class: "zs-spiel", style: `--bild: url(/bilder/spiele/gemalt/${welt.bild}.jpg)` }, el("header", { class: "zs-kopf" },
        el("div", {}, el("small", { text: eigen ? eigen.klein : tages ? `Rätsel des Tages · ${tnr + 1}` : `${welt.name} · Rätsel ${nr + 1}` }), el("h1", { text: r.name })), blase, el("div", { class: "zs-tinte" }, el("span", { text: "🖍️" }), el("div", { class: "zs-rohr" }, balken), rest)), leiste, feld));
      const fokus = seitenFokus(leiste, { ton });
      const markieren = () => { for (const s of r.stifte) tasten["stift-" + s].classList.toggle("an", s === z.stift); };
      const tinteRest = (dazu = 0) => r.tinte - verbraucht(z.striche) - dazu;
      const tinteZeigen = (dazu = 0) => { const t = Math.max(0, tinteRest(dazu)); balken.style.transform = `scaleX(${t / r.tinte})`; schreibe(rest, `${Math.round(100 * t / r.tinte)} %`); balken.classList.toggle("knapp", t < r.tinte * 0.2); };
      tasten.tipp.hidden = true;

      /* Welt einmal fertig zeichnen, dann nur noch kopieren */
      const grund = fl.neu(Math.round(B * F), H * F), g0 = grund.getContext("2d"); g0.scale(F, F);
      let hintergrund = null;
      function grundMalen() {
        const g = g0, rnd = zufall(eigen ? 17 : tages ? tnr + 500 : nr + 1);
        g.clearRect(0, 0, B, H);
        if (hintergrund) { const m = Math.max(B / hintergrund.width, H / hintergrund.height); g.drawImage(hintergrund, (B - hintergrund.width * m) / 2, H - hintergrund.height * m, hintergrund.width * m, hintergrund.height * m); } else { g.fillStyle = "#9fd4f4"; g.fillRect(0, 0, B, H); }
        g.fillStyle = HELL.includes(r.welt) ? "rgba(255,250,235,.16)" : "rgba(20,14,50,.12)"; g.fillRect(0, 0, B, H);
        for (const w of r.wind || []) windMalen(g, w);
        for (const s of r.stachel || []) stacheln(g, s, welt);
        const frei = (x, y) => ![r.start, r.ziel, ...r.sterne, ...(r.kanone || []), ...(r.portal || []).flatMap((p) => [[p[0], p[1]], [p[2], p[3]]])].some(([a, b]) => Math.abs(a - x) < 85 && Math.abs(b - y) < 160);
        r.block.forEach((b, i) => kasten(g, b, welt, rnd, i, frei));
        for (const e of r.eis || []) eis(g, e);
        for (const n of r.nebel || []) nebel(g, n, rnd);
        (r.portal || []).forEach((p, i) => { wirbel(g, p[0], p[1], WIRBEL[i % 3]); wirbel(g, p[2], p[3], WIRBEL[i % 3]); });
        for (const k of r.kanone || []) kanone(g, k);
      }
      function windMalen(g, w) {
        g.save(); const v = g.createLinearGradient(0, w[1], 0, w[1] + w[3]); v.addColorStop(0, "rgba(190,230,255,0)"); v.addColorStop(1, "rgba(190,230,255,.45)"); g.fillStyle = v; g.fillRect(w[0], w[1], w[2], w[3]);
        g.strokeStyle = "rgba(240,250,255,.85)"; g.lineWidth = 7; g.lineCap = g.lineJoin = "round";
        for (let i = 0; i < 9; i++) { const x = w[0] + 40 + (i % 3) * (w[2] - 80) / 2, y = w[1] + 90 + Math.floor(i / 3) * w[3] / 3 + (i % 2) * 60; g.beginPath(); g.moveTo(x, y + 60); g.lineTo(x, y); g.moveTo(x - 16, y + 18); g.lineTo(x, y); g.lineTo(x + 16, y + 18); g.stroke(); }
        g.restore();
      }
      function malen() {
        gu.clearRect(0, 0, B, H); gu.drawImage(grund, 0, 0, B, H);
        if (z.tipp) for (const s of alsStriche(r.loesung).slice(0, z.tipp)) { gu.save(); gu.setLineDash([2, 22]); gu.lineCap = "round"; gu.lineWidth = 11; gu.strokeStyle = HELL.includes(r.welt) ? "#7a2fb0" : "#ffe58a"; gu.beginPath(); s.p.forEach(([x, y], i) => (i ? gu.lineTo(x, y) : gu.moveTo(x, y))); gu.stroke(); gu.restore(); }
        for (const s of z.striche) strich(gu, s.stift, s.p);
        tinteZeigen(); obenMalen(true);
      }
      const stelle = (x, y, b, hoch = b) => z.schmutz.push([x - b / 2, y - hoch / 2, b, hoch]);
      function franziMalen(x, y, dreh, gesicht) {
        const g = go; g.save(); g.translate(x, y - R * 0.2); g.scale(1.2, 1.2);
        const bild = f[gesicht] || f.froh; if (bild) g.drawImage(bild, -34, -33, 68, 68);
        g.rotate(dreh); g.beginPath(); g.arc(0, 0, R - 2, 0, 7); const v = g.createRadialGradient(-12, -14, 4, 0, 0, R); v.addColorStop(0, "rgba(255,255,255,.45)"); v.addColorStop(0.55, "rgba(190,235,255,.12)"); v.addColorStop(1, "rgba(110,190,240,.55)"); g.fillStyle = v; g.fill();
        g.lineWidth = 5; g.strokeStyle = TINTE; g.stroke(); g.lineWidth = 5; g.lineCap = "round"; g.strokeStyle = "#ffd046"; for (const w of [0, 2.09, 4.19]) { g.beginPath(); g.arc(0, 0, R - 8, w, w + 0.7); g.stroke(); }
        g.restore(); stelle(x, y - 8, 116);
      }
      function obenMalen(alles = false) {
        if (alles) go.clearRect(0, 0, B, H); else for (const [x, y, b, hh_] of z.schmutz) go.clearRect(x, y, b, hh_);
        z.schmutz = [];
        const l = z.lauf, da = l || { sterne: new Set(), schluessel: !r.schluessel };
        if (alles || z.neu) { go.clearRect(0, 0, B, H); z.neu = false; }
        if (r.schalter) { const auf = !!l?.offen; for (const t of r.tor) { tor(go, t, auf); stelle(t[0] + t[2] / 2, t[1] + t[3] / 2, t[2] + 24, t[3] + 24); } schalter(go, r.schalter, auf); stelle(...r.schalter, 100); }
        tuer(go, r.ziel, da.schluessel); stelle(r.ziel[0], r.ziel[1] - 40, 290, 300);
        r.sterne.forEach(([x, y], i) => { if (!da.sterne.has(i)) { zeichen(go, "⭐", x, y, 58); stelle(x, y, 84); } });
        if (r.schluessel && !da.schluessel) { go.save(); go.beginPath(); go.arc(r.schluessel[0], r.schluessel[1], 44, 0, 7); go.fillStyle = "rgba(255,255,255,.8)"; go.fill(); go.lineWidth = 5; go.strokeStyle = "#ffd046"; go.stroke(); go.restore(); zeichen(go, "🔑", ...r.schluessel, 62); stelle(...r.schluessel, 110); }
        if (l) franziMalen(l.x, l.y, l.dreh, l.ende === "ziel" ? "jubel" : l.ende ? "schwindelig" : l.seil || l.vy < -300 ? "staunen" : "froh"); else franziMalen(...r.start, 0, "froh");
        for (const p of z.funken) { zeichen(go, p.s, p.x, p.y, p.g); stelle(p.x, p.y, p.g * 1.6); }
        const q = z.zug; if (q) { strich(go, z.stift, q.p); z.neu = true; }
        if (!l && z.fokus === "feld") { stiftMalen(z.x, z.y); }
      }
      function stiftMalen(x, y) {                                      /* Zauberstift: Spitze auf x/y */
        const g = go; g.save(); g.translate(x, y); g.rotate(0.62); g.lineJoin = "round"; g.lineWidth = 6; g.strokeStyle = TINTE;
        const farbe = { holz: "#b87438", gummi: "#f0569a", seil: "#d8a54e" }[z.stift];
        g.beginPath(); g.moveTo(0, 0); g.lineTo(-13, -30); g.lineTo(13, -30); g.closePath(); g.fillStyle = farbe; g.fill(); g.stroke();
        g.beginPath(); g.roundRect(-14, -108, 28, 80, 6); g.fillStyle = "#7a4fc2"; g.fill(); g.stroke(); g.fillStyle = "#b89cf0"; g.fillRect(-8, -102, 6, 66);
        g.beginPath(); g.roundRect(-16, -122, 32, 20, 6); g.fillStyle = "#ffd046"; g.fill(); g.stroke(); g.restore(); zeichen(g, "⭐", x + 70, y - 100, 44); stelle(x + 40, y - 55, 230, 240);
      }

      /* ------------------------------ malen */
      const innen = (x, y) => [Math.max(4, Math.min(B - 4, x)), Math.max(4, Math.min(H - 4, y))];
      function beginne(x, y) {
        if (z.lauf || inNebel(r, x, y) || tinteRest() < 12) { ton("fehler"); if (tinteRest() < 12) api.hinweis("Die Tinte ist leer. „Zurück“ gibt sie dir wieder."); return false; }
        const l = z.striche.at(-1), e = l?.p.at(-1);                      /* gleicher Stift ab dem letzten Ende: die Linie geht weiter */
        z.weiter = l && l.stift === z.stift && Math.hypot(e[0] - x, e[1] - y) < 24;
        z.zug = { p: [z.weiter ? [...e] : [x, y]] }; return true;
      }
      /** Freihand anhängen; Ende bei Nebel oder leerer Tinte */
      function weiter(x, y) {
        const p = z.zug.p, l = p.at(-1), d = Math.hypot(x - l[0], y - l[1]);
        if (d < 9) return true;
        if (inNebel(r, x, y) || laenge(p) + d > tinteRest()) { ton("fehler"); fertig(); return false; }
        p.push([x, y]); return true;
      }
      function gerade(x, y) {                                          /* Joypad: gerade Linie, gekürzt auf Tinte und Nebel */
        const a = z.zug.p[0], l = Math.hypot(x - a[0], y - a[1]), max = Math.min(l, tinteRest()); let gut = 0;
        for (let s = 0; s <= max; s += 6) { if (inNebel(r, a[0] + (x - a[0]) * s / (l || 1), a[1] + (y - a[1]) * s / (l || 1))) break; gut = s; }
        if (max - gut < 6) gut = max;
        return [a, [a[0] + (x - a[0]) * gut / (l || 1), a[1] + (y - a[1]) * gut / (l || 1)]];
      }
      function fertig() {
        const q = z.zug; z.zug = null; z.neu = true;
        if (q && laenge(q.p) >= 14) { if (z.weiter) z.striche.at(-1).p.push(...q.p.slice(1)); else z.striche.push({ stift: z.stift, p: q.p }); ton("ok"); }
        malen();
      }
      const ort = (e) => { const b = oben.getBoundingClientRect(); return innen((e.clientX - b.left) * B / b.width, (e.clientY - b.top) * H / b.height); };
      let zeiger = null;
      hh.an(feld, "contextmenu", (e) => { e.preventDefault(); e.stopPropagation(); });
      hh.an(feld, "pointerdown", (e) => {
        if (karte || zeiger !== null || !(e.button === 0 || (e.pointerType === "pen" && e.pressure > 0))) return;
        e.preventDefault(); wach(); if (z.lauf) { halt(); return; }
        if (z.zug) fertig();
        [z.x, z.y] = ort(e); insFeld(true);
        if (beginne(z.x, z.y)) { zeiger = e.pointerId; try { feld.setPointerCapture(e.pointerId); } catch (_) { /* nur echte Zeiger */ } }
      });
      hh.an(feld, "pointermove", (e) => {
        if (karte || z.lauf) return;
        wach();
        if (zeiger === e.pointerId && z.zug) for (const t of (e.getCoalescedEvents?.() || []).concat(e)) { if (!weiter(...ort(t))) { zeiger = null; break; } }
        [z.x, z.y] = ort(e); if (z.fokus === "feld") bald();
      });
      for (const art of ["pointerup", "pointercancel"]) hh.an(feld, art, (e) => { if (zeiger === e.pointerId) { zeiger = null; if (z.zug) fertig(); } });
      let bild = 0;
      const bald = () => { bild ||= requestAnimationFrame(() => { bild = 0; if (!tot && !z.lauf) { obenMalen(); if (z.zug) tinteZeigen(laenge(z.zug.p)); } }); };

      function insFeld(mitZeiger = false) { z.fokus = "feld"; leiste.classList.add("ruht"); feld.classList.toggle("mit-zeiger", mitZeiger); obenMalen(); }
      function inLeiste(ziel = tasten.los) { if (z.zug) { z.zug = null; z.neu = true; } z.fokus = "leiste"; leiste.classList.remove("ruht"); fokus.waehle(ziel); obenMalen(); }

      /* ------------------------------ Joypad und Fernbedienung: Stiftspitze gleitet, solange eine Richtung gehalten wird */
      let tempo = 0, letzte = 0;
      hh.takt(1000 / 60, () => {
        if (z.lauf) { laufen(); return; }
        if (z.fokus !== "feld" || karte) return;
        const dx = (gehalten("ArrowRight") ? 1 : 0) - (gehalten("ArrowLeft") ? 1 : 0), dy = (gehalten("ArrowDown") ? 1 : 0) - (gehalten("ArrowUp") ? 1 : 0);
        if (!dx && !dy) { tempo = 0; return; }
        if (performance.now() - letzte < 140) return;                       /* der erste Druck ist ein kleiner Schritt */
        tempo = Math.min(11, tempo + 0.35);
        if (z.x + dx * tempo < 0 && !z.zug) { inLeiste(); return; }
        [z.x, z.y] = innen(z.x + dx * tempo, z.y + dy * tempo); vorschau();
      }, () => {});
      const vorschau = () => { if (z.zug) z.zug.p = gerade(z.x, z.y); bald(); };
      function feldTaste(t) {
        const d = { ArrowLeft: [-12, 0], ArrowRight: [12, 0], ArrowUp: [0, -12], ArrowDown: [0, 12] }[t];
        if (d) { if (z.x + d[0] < 4 && !z.zug) { inLeiste(); return true; } if (tempo < 1) { [z.x, z.y] = innen(z.x + d[0], z.y + d[1]); letzte = performance.now(); } feld.classList.remove("mit-zeiger"); vorschau(); return true; }
        if (t === "Enter" || t === " ") {
          if (z.zug) { const e = z.zug.p.at(-1); fertig(); [z.x, z.y] = e; obenMalen(); } else if (beginne(z.x, z.y)) { ton("anschlag"); vorschau(); }
          return true;
        }
        if (t === "Escape" || t === "Backspace") { if (z.zug) { z.zug = null; z.neu = true; obenMalen(); tinteZeigen(); } else inLeiste(); return true; }
        return true;
      }

      /* ------------------------------ Franzi rollt */
      const losTaste = (laeuft) => tasten.los.replaceChildren(symbol(laeuft ? "pause" : "play"), el("span", { text: laeuft ? "Halt" : "Los!" }));
      function los() {
        if (z.zug) fertig();
        ton("ok"); z.lauf = fahrt(r, z.striche.map((s) => ({ ...s }))); z.fokus = "leiste"; leiste.classList.remove("ruht"); fokus.waehle(tasten.los);
        z.funken = []; losTaste(true); z.neu = true;
      }
      function halt() { z.lauf = null; z.funken = []; losTaste(false); z.neu = true; obenMalen(true); }
      const funkeln = (x, y, s, n) => { if (sparsam) n = Math.ceil(n / 3); for (let i = 0; i < n; i++) { const w = Math.random() * 7; z.funken.push({ s, x, y, vx: Math.cos(w) * 5, vy: Math.sin(w) * 5 - 3, g: 26 + Math.random() * 16, t: 26 }); } };
      function laufen() {
        const l = z.lauf; wach(); l.schritt();
        for (const e of l.ereignis.splice(0)) {
          if (e === "stern") { ton("punkt", { faktor: 1 + l.sterne.size * 0.15 }); funkeln(l.x, l.y - 20, "✨", 6); z.neu = true; } else if (e === "schalter") { ton("glocke"); funkeln(l.x, l.y, "✨", 9); z.neu = true; } else if (e === "schluessel") { ton("sieg"); funkeln(l.x, l.y, "✨", 9); z.neu = true; } else if (e === "feder") ton("anschlag", { faktor: 3 }); else if (e === "seil") ton("glocke"); else if (e === "wand") ton("anschlag"); else if (e === "portal") { ton("glocke"); funkeln(l.x, l.y, "✨", 6); z.neu = true; } else if (e === "kanone") { ton("sieg"); funkeln(l.x, l.y, "💥", 3); z.neu = true; }
        }
        z.funken = z.funken.filter((p) => { p.x += p.vx; p.y += p.vy; p.vy += 0.4; return --p.t > 0; });
        if (z.neu) obenMalen(true); else obenMalen();
        if (l.ende) { z.lauf = null; hh.spaeter(() => auswertung(l), l.ende === "ziel" ? 250 : 500); }
      }
      function auswertung(l) {
        losTaste(false);
        if (l.ende !== "ziel") {
          z.versuche++; ton("verloren"); obenMalen(true);
          blase.textContent = { gefallen: "Huch, ein Loch! Da fehlt noch etwas.", gepiekst: "Autsch, das piekst! Bau einen anderen Weg.", verlaufen: "Hier komme ich nicht weiter." }[l.grund];
          if (z.versuche >= 2 && tasten.tipp.hidden && r.loesung.length) { tasten.tipp.hidden = false; api.hinweis("Links gibt es jetzt einen Tipp."); }
          return;
        }
        const s = wertung(r, l, z.striche), vorher = sterneVon(nr);
        if (eigen) {
          const e = eigen.fertig(z.striche);
          e.melden.then((neu) => { if (tot) return; karte = feier(wurzel, { titel: e.erst ? "Dein Rätsel funktioniert!" : "Geschafft!", text: e.erst ? "Jetzt dürfen die anderen knobeln. Ob sie es schaffen?" : "Selbst gebaut und wieder gelöst!", sterne: s, neu, knoepfe: [["Meine Rätsel", () => eigen.zurueck()], ["Noch einmal", () => { karte.zu(); karte = null; halt(); z.striche = []; inLeiste(tasten["stift-holz"]); malen(); }], ["Umbauen", () => eigen.aendern()]] }); });
          return;
        }
        if (tages) {
          const neuHeute = !heuteFertig(); if (neuHeute) { S.d.tage = geloest() + 1; S.d.tagAm = tag(); S.sichern(); }
          const n = geloest(), sage = n < 7 ? `${7 - n} fehlen noch bis zum Zauberbuch.` : `Schon ${n} gelöst!`;
          (neuHeute ? S.melden(n >= 7 && "tage-7", n >= 30 && "tage-30", n >= 100 && "tage-100") : Promise.resolve([])).then((neu) => {
            if (tot) return;
            karte = feier(wurzel, { titel: "Rätsel des Tages gelöst!", text: `${sage} Morgen gibt es ein neues.`, sterne: s, neu, knoepfe: [["Alle Rätsel", () => zeigeKarte()], ["Noch einmal", () => { karte.zu(); karte = null; halt(); inLeiste(); }]] });
          });
          return;
        }
        if (!vorher) zaehle(S.d, "neu");
        S.d.sterne[nr] = Math.max(vorher, s); S.sichern();
        const alleIn = (w) => RAETSEL.every((q, i) => q.welt !== w || sterneVon(i));
        S.melden(...WELTEN.map((_, i) => alleIn(i) && `welt-${i + 1}`), summe() >= 30 && "sterne-30", summe() >= 60 && "sterne-60", summe() >= 120 && "sterne-120").then((neu) => {
          if (tot) return;
          const da = [l.sterne.size === r.sterne.length ? "" : `Dir fehlen noch ${r.sterne.length - l.sterne.size} Sterne am Weg.`, verbraucht(z.striche) <= r.tinte * 0.8 ? "" : "Mit weniger Tinte gibt es noch einen Stern."].filter(Boolean);
          const weiterNr = nr + 1 < RAETSEL.length && (sterneVon(nr + 1) || nochNeues()) ? nr + 1 : null;
          karte = feier(wurzel, { titel: s === 3 ? "Perfekt!" : "Geschafft!", text: (da[0] || "Alle Sterne, und Tinte ist auch noch übrig.") + (nochNeues() || sterneVon(nr + 1) || nr + 1 >= RAETSEL.length ? "" : " Morgen gibt es neue Rätsel."), sterne: s, neu,
            knoepfe: [...(weiterNr === null ? [] : [["Nächstes Rätsel", () => zeigeRaetsel(weiterNr)]]), ["Noch einmal", () => { karte.zu(); karte = null; halt(); inLeiste(); }], ["Alle Rätsel", () => zeigeKarte(nr)]] });
        });
      }

      markieren(); fokus.waehle(tasten["stift-" + r.stifte[0]]);
      ansicht = {
        taste(t) {
          if (t === "F18") { tasten.zurueck.click(); return true; }                  /* Taste 1 am Stift: zurück, Taste 2: nächster Stift */
          if (t === "F19") { z.stift = r.stifte[(r.stifte.indexOf(z.stift) + 1) % r.stifte.length]; markieren(); ton("bewegen"); obenMalen(); return true; }
          if (z.lauf) { if (["Enter", " ", "Escape", "Backspace"].includes(t)) { halt(); return true; } return true; }
          if (z.fokus === "feld") return feldTaste(t);
          if (t === "Escape" || t === "Backspace") { if (eigen) eigen.zurueck(); else zeigeKarte(nr); return true; }
          if (t === "ArrowRight") { ton("bewegen"); insFeld(); return true; }
          return fokus.taste(t);
        },
        ende() { hh.alles(); cancelAnimationFrame(bild); fl.frei(leiste); },
        pruefen: { z, los, malen, r }, eigen,
      };
      grundMalen(); malen();
      szene(welt.bild, (b) => { if (tot || ansicht?.pruefen?.z !== z) return; hintergrund = b; grundMalen(); malen(); });
      motiveDa("⭐🔑🔒✨☁🌼🌷🍄🌿🐚🪸🪨🚩🌸🎈🥁🎪💥🌺🌴❄⛄🌲").then(() => { if (!tot && ansicht?.pruefen?.z === z) { grundMalen(); malen(); } });
    }

    wurzel.append(el("p", { class: "ab-laedt", text: "Franzi spitzt den Zauberstift …" }));
    Promise.all([spielstand(api, "zauberstift", { sterne: {} }), ...["froh", "jubel", "staunen", "schwindelig"].map((s) => franziBild(s, 136).then((b) => { f[s] = b; }))]).then(([s]) => { if (tot) return; S = s; zeigeKarte(); });
    return {
      taste(t) {
        if (karte) { if (t === "Escape" || t === "Backspace") { if (ansicht?.eigen) ansicht.eigen.zurueck(); else zeigeKarte(); return true; } return karte.taste(t); }
        if (!ansicht) return false;
        if ((t === "Escape" || t === "Backspace") && !ansicht.ende) return false;
        return ansicht.taste(t);
      },
      schliesse() { tot = true; ansicht?.ende?.(); S?.ende(); h.alles(); flaechen().schluss(wurzel); for (const b of Object.values(f)) b.width = b.height = 0; },
      pruefen: () => ansicht?.pruefen, zeigeRaetsel, werkstattAuf,
    };
  },
};
