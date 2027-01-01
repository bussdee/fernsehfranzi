/* FernsehFranzi 9.2 - Franzis Tierrettung: im Wald einer Spur folgen, das Tier in der Station pflegen (waschen, Kletten zupfen, Verband malen, Futter mischen, streicheln)
 * und gesund wieder freilassen. Pflege mit Stift, Maus, Joypad und Fernbedienung (malflaeche). Regeln und Tiere: tierrettung-welt.js. */
import { el, protokoll, stufe } from "../gemeinsam.js";
import { waehlbar, knopf, seitenFokus, hilfe } from "../bausteine.js";
import { ton, hafter, gehalten } from "./kern.js";
import { zeichen, motiveDa } from "./spielgrafik.js";
import { spielstand, feier, flaechen, bildLaden, franziBild, malflaeche } from "./abenteuer.js";
import * as W from "./tierrettung-welt.js";
import { tag, rest, zaehle } from "./tagesmass.js";

const SB = 1600, SH = 900, ORT = "/bilder/spiele/tierrettung/", KACHEL = 480;
const roh = new Map();
const bildVon = async (n) => { if (!roh.has(n)) { const b = await bildLaden(ORT + n); if (!b) throw new Error("Bild fehlt: " + n); roh.set(n, b); } return roh.get(n); };
const tierBild = (t, klasse = "") => el("img", { class: "tt-tier " + klasse, src: `${ORT}${t}.png`, alt: W.TIERE[t].name });
/* Pflege: Überschrift, Anleitung, Zeichen */
const SCHRITTE = {
  waschen: ["Sauber machen", "Wisch mit dem Schwamm über alle Schlammflecken.", "🧽"], kletten: ["Kletten zupfen", "Nimm eine Klette und zieh sie weg vom Tier.", "✋"],
  verband: ["Verband malen", "Such ein Muster aus und mal über den Kratzer, bis er ganz bedeckt ist.", "🩺"], futter: ["Futter mischen", "Such die drei Sachen aus, die auf dem Zettel stehen.", "🥕"], streicheln: ["Streicheln", "Streichle das Tier, bis alle Herzen da sind.", "✋"],
  hoeren: ["Herz abhören", "Such mit dem Hörrohr das Herz. Wo es am lautesten pocht, hältst du kurz still.", "🩺"], medizin: ["Medizin geben", "Der Löffel wandert. Lass den Tropfen fallen, wenn er genau über dem Maul ist.", "💧"] };
const GRIFF = { waschen: "🧽", kletten: "✋", streicheln: "✋" };

export default {
  titel: "Franzis Tierrettung", symbol: "🦊",
  oeffne(box, api) {
    const wurzel = el("div", { class: "b-wurzel ab tt" }), haft = hafter();
    box.append(wurzel);
    const voll = stufe() === "hoch", F = voll ? 0.8 : 0.6;
    let S = null, d = null, seite = null, karte = null, tot = false;
    const seiteWeg = () => { seite?.ende?.(); seite = null; wurzel.replaceChildren(); };

    /* ================================================================= Station */
    function station() {
      seiteWeg();
      const p = d.patient, n = Object.keys(d.buch).length, alleTiere = Object.keys(W.TIERE).length, wach = d.betten.filter((b) => b.seit !== tag()), frei1 = rest(d, "tiere", W.AM_TAG), naechst = W.naechsterRang(d.gerettet);
      const waelder = W.WAELDER.map((w) => {
        const offen = d.gerettet >= w.ab, tiere = el("span", { class: "tt-wer" }, ...w.tiere.map((t) => el("img", { class: d.buch[t] ? "" : "schatten", src: `${ORT}${t}.png`, alt: "" })));
        const k = waehlbar(el("button", { class: `tt-wald ${w.id}${offen ? "" : " zu"}` }, el("b", { text: w.name }), offen ? tiere : el("span", { class: "tt-zu" }, el("i", { text: "🔒" }), `ab ${w.ab} Tieren`)), () => {
          if (!offen) { ton("fehler"); api.hinweis(`Rette noch ${w.ab - d.gerettet} ${w.ab - d.gerettet === 1 ? "Tier" : "Tiere"}, dann darfst du in den ${w.name}.`); return; }
          if (d.patient) { ton("fehler"); api.hinweis(`Erst ${W.TIERE[d.patient.tier].akk} gesund pflegen.`); return; }
          if (!frei1) { ton("fehler"); api.hinweis(wach.length ? "Schau erst nach den Tieren in den Körbchen." : "Für heute sind alle Tiere gefunden. Morgen braucht wieder jemand deine Hilfe!"); return; }
          ton("ok"); wald(w.id);
        }, { name: w.name });
        return k;
      });
      const koerbe = d.betten.map((b) => { const schlaeft = b.seit === tag(), k = waehlbar(el("button", { class: "tt-korb" + (schlaeft ? " schlaeft" : "") }, tierBild(b.tier), el("i", { text: schlaeft ? "💤" : "❤" }), el("span", { text: schlaeft ? "schläft bis morgen" : "ist wach!" })), () => {
        if (schlaeft) { ton("leise"); api.hinweis(`Psst! ${W.TIERE[b.tier].name} schläft. Morgen siehst du noch einmal nach.`); return; }
        if (d.patient) { ton("fehler"); api.hinweis(`Erst ${W.TIERE[d.patient.tier].akk} gesund pflegen.`); return; }
        d.betten.splice(d.betten.indexOf(b), 1); d.patient = { tier: b.tier, plan: W.zweiterTag(), fertig: 0, saat: Math.floor(Math.random() * 9999), verband: b.verband, zweite: true }; S.sichern(); ton("ok"); pflege();
      }, { name: W.TIERE[b.tier].name }); return k; });
      const wecken = koerbe[d.betten.findIndex((b) => b.seit !== tag())];
      const weiter = p ? knopf("Weiter pflegen", () => pflege()) : null, buchKnopf = knopf("Tierbuch", () => buch());
      const letzter = W.WAELDER.filter((w) => d.gerettet >= w.ab).sort((a, b) => Math.min(...a.tiere.map((t) => d.buch[t] || 0)) - Math.min(...b.tiere.map((t) => d.buch[t] || 0)))[0];
      (weiter || wecken || waelder[W.WAELDER.indexOf(letzter)]).dataset.start = "1";
      const knoten = el("div", { class: "tt-station" },
        el("header", { class: "ab-kopf" }, el("div", {}, el("h1", { text: "Franzis Tierrettung" }), el("p", { text: p ? `${W.TIERE[p.tier].name} wartet auf deine Hilfe.` : wach.length ? "Guten Morgen! In den Körbchen ist schon jemand wach." : frei1 ? `Heute ${frei1 === 1 ? "braucht noch ein Tier" : `brauchen noch ${frei1} Tiere`} Hilfe. Wo suchst du?` : "Für heute geht es allen Tieren gut. Bis morgen!" })), el("div", { class: "ab-marke" }, el("b", { text: W.rang(d.gerettet) }), el("span", { text: naechst ? `${d.gerettet} gerettet · noch ${naechst[0] - d.gerettet} bis „${naechst[1]}“` : `${d.gerettet} Tiere gerettet` }))),
        el("div", { class: "tt-platz" }, p ? tierBild(p.tier) : el("p", { class: "tt-leer", text: "Das Kissen ist frei." })),
        el("div", { class: "tt-rechts" }, koerbe.length ? el("div", { class: "tt-koerbe" }, el("b", { text: "Über Nacht hier" }), ...koerbe) : null, el("div", { class: "tt-waelder" }, ...waelder), el("div", { class: "ab-knoepfe" }, weiter, buchKnopf, el("span", { class: "tt-zahl", text: `${n} von ${alleTiere} Tieren im Buch` }))),
        hilfe(["OK", "auswählen"], ["STOP", "beenden"]));
      wurzel.append(knoten);
      const f = seitenFokus(knoten, { ton }); f.waehle(knoten.querySelector("[data-start]"));
      seite = { art: "station", taste: (t) => f.taste(t) };
    }
    function buch() {
      seiteWeg(); ton("ok");
      const text = el("p", { class: "tt-wissen" }), zeig = (t) => { const x = W.TIERE[t], n = d.buch[t] || 0; text.textContent = n ? `${x.name}: ${x.wissen}${n < W.GOLD ? ` (Noch ${W.GOLD - n}-mal retten, dann wird die Seite golden.)` : ""}` : "Dieses Tier hast du noch nicht gefunden."; };
      const karten = Object.entries(W.TIERE).map(([t, x]) => { const n = d.buch[t] || 0; const k = waehlbar(el("button", { class: "tt-bild" + (n ? "" : " fehlt") + (n >= W.GOLD ? " gold" : "") }, tierBild(t), el("b", { text: n ? x.name : "?" }), el("span", { class: "tt-herzen", text: n ? "❤".repeat(Math.min(W.GOLD, n)) : "" })), () => { ton(n ? "ok" : "fehler"); zeig(t); }, { name: n ? x.name : "Noch unbekannt" }); k.addEventListener("pointerenter", () => zeig(t)); k.dataset.tier = t; return k; });
      const knoten = el("div", { class: "tt-buch" }, el("header", { class: "ab-kopf" }, el("div", {}, el("h1", { text: "Mein Tierbuch" }), el("p", { text: `${Object.keys(d.buch).length} von ${Object.keys(W.TIERE).length} Tieren · ${W.goldene(d)} goldene Seiten` }))), el("div", { class: "tt-seiten" }, ...karten), text, hilfe(["STOP", "zurück"]));
      wurzel.append(knoten);
      const f = seitenFokus(knoten, { ton }), nach = () => { const g = knoten.querySelector(".gewaehlt"); if (g?.dataset.tier) zeig(g.dataset.tier); }; f.waehle(karten[0]); nach();
      seite = { art: "buch", taste(t) { if (t === "Escape" || t === "Backspace") { station(); return true; } const r = f.taste(t); nach(); return r; } };
    }

    /* ================================================================= Wald */
    async function wald(id) {
      seiteWeg();
      const h = hafter(), fl = flaechen(), tier = W.naechstesTier(d, id), w = W.waldBauen(id, d.gerettet, Math.random);
      const leinwand = el("canvas", { class: "in-meer", width: SB * F, height: SH * F }), g = leinwand.getContext("2d", { alpha: false }), rat = el("div", { class: "in-rat" });
      wurzel.append(el("p", { class: "ab-laedt", text: `Franzi packt den Rucksack …` }));
      const ich = { x: w.start.x, y: w.start.y, links: false, ziel: null, zeit: 0, geht: 0 }, sicht = { x: 0, y: Math.max(0, w.start.y - SH / 2) };
      let bild = null, nah = null, ratBis = 0, fertig = false, zuletzt = 0;
      const sagen = (t, ms) => { rat.textContent = t; rat.hidden = false; ratBis = performance.now() + ms; };
      const ende = () => { h.alles(); fl.frei(wurzel); };
      seite = { art: "wald", ende, taste, pruefen: () => ({ w, ich, sicht, tier, nah: () => nah }) };
      const meine = seite;
      const vor = (b, q, z) => { const c = fl.neu(Math.ceil(q * F), Math.ceil(z * F)); const k = c.getContext("2d"); k.imageSmoothingQuality = "high"; k.drawImage(b, 0, 0, c.width, c.height); return c; };
      try {
        const eigen = w.w.baum.startsWith("baum") ? [w.w.baum] : [];
        const geholt = await Promise.all([...w.w.busch, "teich", ...eigen].map(async (n) => [n, await bildVon(n + ".png")]));
        bild = { boden: vor(await bildVon(w.w.boden + ".jpg"), KACHEL, KACHEL), froh: vor(await franziBild("froh", 240), 128, 128), jubel: vor(await franziBild("jubel", 240), 128, 128), tier: vor(await bildVon(tier + ".png"), 144, 168) };
        for (const [n, b] of geholt) bild[n] = n === "teich" ? vor(b, 640, 400) : n.startsWith("baum") ? vor(b, 260, 320) : vor(b, 228, 190);
        await motiveDa("🌳🌲🌴🦋🐞🍄🐌🍓🌼💨");
        if (w.w.dunkel) { bild.nacht = fl.neu(SB * F, SH * F); const k = bild.nacht.getContext("2d"), m = k.createRadialGradient(SB / 2 * F, SH / 2 * F, 130 * F, SB / 2 * F, SH / 2 * F, 430 * F); m.addColorStop(0, "rgba(255,226,140,.06)"); m.addColorStop(0.45, "rgba(14,16,52,.34)"); m.addColorStop(1, "rgba(10,12,42,.9)"); k.fillStyle = m; k.fillRect(0, 0, bild.nacht.width, bild.nacht.height); }
      } catch (e) { protokoll("tierrettung")(e); if (seite === meine) { station(); api.hinweis("Der Wald ist gerade nicht erreichbar. Versuch es noch einmal."); } return; }
      if (tot || seite !== meine) return;
      wurzel.replaceChildren(leinwand, el("div", { class: "in-oben" }, el("i", { class: "tt-spur", text: "👣" }), el("b", { class: "tt-wo", text: w.w.name })), rat);
      sagen(d.gerettet ? "Folge der Spur!" : "Pfeile halten: laufen. Folge den Pfotenspuren!", 6000);
      const da = (x, y, r) => x > sicht.x - r && x < sicht.x + SB + r && y > sicht.y - r && y < sicht.y + SH + r, X = (x) => (x - sicht.x) * F, Y = (y) => (y - sicht.y) * F;
      const male = (b, x, y) => g.drawImage(b, Math.round(X(x)), Math.round(Y(y)));
      function schritt() {
        const dt = 1 / 60; if (karte || fertig) return;
        ich.zeit += dt;
        let rx = (gehalten("ArrowRight") ? 1 : 0) - (gehalten("ArrowLeft") ? 1 : 0), ry = (gehalten("ArrowDown") ? 1 : 0) - (gehalten("ArrowUp") ? 1 : 0);
        if (rx || ry) ich.ziel = null; else if (ich.ziel) { const a = Math.hypot(ich.ziel[0] - ich.x, ich.ziel[1] - ich.y); if (a < 12) ich.ziel = null; else { rx = (ich.ziel[0] - ich.x) / a; ry = (ich.ziel[1] - ich.y) / a; } }
        const l = Math.hypot(rx, ry); ich.geht = l ? Math.min(1, ich.geht + dt * 5) : Math.max(0, ich.geht - dt * 7);
        if (l) { ich.x += rx / l * 370 * ich.geht * dt; ich.y += ry / l * 370 * ich.geht * dt; if (Math.abs(rx) > 0.2) ich.links = rx < 0; }
        ich.x = Math.max(60, Math.min(W.B - 60, ich.x)); ich.y = Math.max(140, Math.min(W.H - 30, ich.y));
        const weg = (x, y, a, b) => { const p = (ich.x - x) / a, q = (ich.y - y) / b, r = Math.hypot(p, q); if (r < 1) { ich.x = x + p / (r || 1) * a; ich.y = y + (r ? q / r : 1) * b; } };
        for (const k of w.baeume) weg(k.x, k.y, 54, 36);
        for (const k of w.buesche) weg(k.x, k.y - 26, 112, 58);
        for (const k of w.teiche) weg(k.x, k.y, 300, 172);
        for (const s of w.spuren) for (const p of s.punkte) if (p.sicht < 1 && Math.hypot(p.x - ich.x, p.y - ich.y) < (w.w.dunkel ? 230 : 330)) p.sicht = Math.min(1, p.sicht + dt * 2.5);
        const b = w.buesche.find((k) => !k.offen && Math.hypot(k.x - ich.x, k.y - ich.y) < 165);
        if (b !== nah) { nah = b; if (b) sagen("OK: im Busch nachsehen", 1e9); else ratBis = Math.min(ratBis, performance.now() + 80); }
        const e = w.buesche[0]; if (Math.hypot(e.x - ich.x, e.y - ich.y) < 420 && ich.zeit - zuletzt > 2.4) { zuletzt = ich.zeit; e.wackel = 1; ton("leise"); }
        for (const k of w.buesche) { k.wackel = Math.max(0, (k.wackel || 0) - dt * 1.4); if (k.offen) k.offen = Math.min(1, k.offen + dt * 0.7); }
        if (!rat.hidden && performance.now() > ratBis) rat.hidden = true;
        sicht.x += (Math.max(0, Math.min(W.B - SB, ich.x - SB / 2)) - sicht.x) * Math.min(1, dt * 4); sicht.y += (Math.max(0, Math.min(W.H - SH, ich.y - 50 - SH / 2)) - sicht.y) * Math.min(1, dt * 4);
      }
      function malen() {
        const k = bild.boden.width, ox = -(Math.round(sicht.x * F) % k), oy = -(Math.round(sicht.y * F) % k);
        for (let x = ox; x < leinwand.width; x += k) for (let y = oy; y < leinwand.height; y += k) g.drawImage(bild.boden, x, y);
        for (const t of w.teiche) if (da(t.x, t.y, 340)) male(bild.teich, t.x - 320, t.y - 216);
        for (const s of w.spuren) s.punkte.forEach((p, i) => { if (p.sicht && da(p.x, p.y, 30)) pfote(p, i, s.art); });
        const liste = [{ y: ich.y, tun: franziMalen }];
        for (const b of w.buesche) if (da(b.x, b.y, 200)) liste.push({ y: b.y, tun: () => {
          const s = voll && b.wackel ? Math.sin(b.wackel * 40) * 6 * b.wackel : 0;
          if (b.offen && !b.tier && b.offen < 1) { g.globalAlpha = Math.min(1, (1 - b.offen) * 3); zeichen(g, b.drin, X(b.x), Y(b.y - 150 - b.offen * 90), 76 * F); g.globalAlpha = 1; }
          if (b.offen && b.tier) male(bild.tier, b.x - 72, b.y - 178 - 60 * Math.min(1, b.offen * 3));
          male(bild[w.w.busch[b.art]], b.x - 114 + s, b.y - 176);
          if (b.tier && b.wackel > 0.3 && !b.offen) { g.fillStyle = "#fffaf0"; g.strokeStyle = "#4a1808"; g.lineWidth = 5 * F; g.beginPath(); g.arc(X(b.x + 84), Y(b.y - 190), 30 * F, 0, 7); g.fill(); g.stroke(); g.fillStyle = "#e23b2e"; g.beginPath(); g.roundRect(X(b.x + 79), Y(b.y - 209), 10 * F, 24 * F, 5 * F); g.fill(); g.beginPath(); g.arc(X(b.x + 84), Y(b.y - 175), 6 * F, 0, 7); g.fill(); }
        } });
        for (const b of w.baeume) if (da(b.x, b.y - 100, 230)) liste.push({ y: b.y, tun: () => { const p = 260 * b.g; if (bild[w.w.baum]) g.drawImage(bild[w.w.baum], Math.round(X(b.x) - p / 2 * F), Math.round(Y(b.y) - p * 1.19 * F), p * F, p * 1.23 * F); else { g.fillStyle = "rgba(40,60,20,.2)"; g.beginPath(); g.ellipse(X(b.x), Y(b.y), 74 * F, 15 * F, 0, 0, 7); g.fill(); zeichen(g, w.w.baum, X(b.x), Y(b.y - 104), Math.round(230 * b.g / 10) * 10 * F); } } });
        liste.sort((a, b) => a.y - b.y).forEach((x) => x.tun());
        if (bild.nacht) { const c = bild.nacht, x = Math.round(X(ich.x) - c.width / 2), y = Math.round(Y(ich.y - 60) - c.height / 2); g.drawImage(c, x, y); g.fillStyle = "rgba(10,12,42,.9)"; if (x > 0) g.fillRect(0, 0, x, leinwand.height); if (x < 0) g.fillRect(x + c.width, 0, -x, leinwand.height); const l = Math.max(0, x), b = Math.min(leinwand.width, x + c.width) - l; if (y > 0) g.fillRect(l, 0, b, y); if (y < 0) g.fillRect(l, y + c.height, b, -y); }
      }
      function pfote(p, i, art) {
        g.save(); g.globalAlpha = p.sicht * 0.75; g.translate(X(p.x + Math.sin(p.w) * (i % 2 ? 13 : -13)), Y(p.y - Math.cos(p.w) * (i % 2 ? 13 : -13))); g.rotate(p.w + Math.PI / 2); g.scale(F, F);
        g.fillStyle = w.w.id === "schnee" ? "#7a9cc0" : w.w.dunkel ? "#ffe9a0" : "#5a3a1c";
        if (art === "echt") { g.beginPath(); g.ellipse(0, 5, 11, 9, 0, 0, 7); g.fill(); for (const [x, y] of [[-12, -6], [-4, -12], [5, -12], [13, -6]]) { g.beginPath(); g.ellipse(x, y, 4.4, 6, 0, 0, 7); g.fill(); } }
        else { for (const w1 of [-0.6, 0, 0.6]) { g.save(); g.rotate(w1); g.beginPath(); g.roundRect(-3, -17, 6, 20, 3); g.fill(); g.restore(); } }      /* dreizehig: ein Huhn */
        g.restore();
      }
      function franziMalen() {
        const s = Math.abs(Math.sin(ich.zeit * 10)) * 12 * ich.geht;
        g.fillStyle = "rgba(30,40,20,.24)"; g.beginPath(); g.ellipse(X(ich.x), Y(ich.y), 46 * F, 12 * F, 0, 0, 7); g.fill();
        g.save(); g.translate(X(ich.x), Y(ich.y)); g.scale(ich.links ? -1 : 1, 1); g.drawImage(fertig ? bild.jubel : bild.froh, -64 * F, (-124 - s) * F); g.restore();
      }
      function nachsehen() {
        const b = nah; if (!b) return; b.offen = 0.01; b.wackel = 1; nah = null; ich.ziel = null;
        if (!b.tier) { ton("bewegen"); sagen({ "🦋": "Nur ein Schmetterling.", "🐞": "Nur ein Marienkäfer.", "🍄": "Nur ein Pilz.", "🐌": "Nur eine Schnecke.", "🍓": "Nur Erdbeeren.", "🌼": "Nur Blümchen." }[b.drin] + " Such weiter!", 2600); return; }
        fertig = true; rat.hidden = true; ton("sieg");
        const plan = W.behandlung(d.gerettet), t = W.TIERE[tier]; zaehle(d, "tiere"); d.patient = { tier, plan, fertig: 0, saat: Math.floor(Math.random() * 9999), nacht: W.bleibt(d, id) }; S.sichern();
        h.spaeter(() => { if (tot || seite !== meine) return; karte = feier(wurzel, { titel: `Du hast ${t.akk} gefunden!`, text: { waschen: "Ganz schmutzig und hungrig.", kletten: "Überall hängen Kletten im Fell.", verband: "Da ist ein kleiner Kratzer.", hoeren: "Es ist ganz müde und schlapp.", medizin: "Es hat Bauchweh." }[plan[0]] + " Schnell in die Station!", bild: tierBild(tier), knoepfe: [["Mitnehmen", () => { karte.zu(); karte = null; pflege(); }]] }); }, 1100);
        h.takt(1000 / 60, () => { b.offen = Math.min(1, b.offen + 1 / 60); }, () => {});
      }
      h.takt(1000 / 60, schritt, malen);
      const zeigen = (e) => { if (karte || fertig) return; const r = leinwand.getBoundingClientRect(); ich.ziel = [sicht.x + (e.clientX - r.left) * SB / r.width, sicht.y + (e.clientY - r.top) * SH / r.height]; const ff = window.FernsehFranzi?.zustand; if (ff) ff.letzteTaste = Date.now(); };
      h.an(leinwand, "pointerdown", (e) => { e.preventDefault(); zeigen(e); if (nah && ich.ziel && Math.hypot(nah.x - ich.ziel[0], nah.y - 70 - ich.ziel[1]) < 130) nachsehen(); });
      h.an(leinwand, "pointermove", (e) => { if (e.buttons) zeigen(e); });
      function taste(t) {
        if (fertig) return true;
        if (t === "Enter" || t === " ") { if (nah) nachsehen(); else sagen("Folge den Pfoten mit vier Zehen. Raschelt ein Busch?", 3000); return true; }
        if (t === "Escape" || t === "Backspace") { station(); return true; }
        return t.startsWith("Arrow");
      }
    }

    /* ================================================================= Pflege */
    const PB = 720, PH = 840, M = PH / 280 * 0.96, OX = (PB - 240 * M) / 2, OY = 14;             /* Tierbild (240 × 280) auf der Pflegefläche */
    async function pflege() {
      seiteWeg();
      const p = d.patient, T = W.TIERE[p.tier], h = hafter(), fl = flaechen(), art = p.plan[p.fertig];
      if (!art) { if (p.nacht) schlafen(); else frei(); return; }
      let bild, klette;
      try { [bild, klette] = await Promise.all([bildVon(p.tier + ".png"), bildVon("klette.png"), motiveDa("🧽✋❤🤍🫧🩺💧" + W.ALLES_FUTTER.join("") + "⭐🌼🐟🌈")]); } catch (e) { protokoll("tierrettung")(e); station(); return; }
      if (tot) return;
      const [name, tun, symbol] = SCHRITTE[art], stellen = T.f.map(([x, y]) => [OX + x * M, OY + y * M]);
      let s = p.saat * 9301 + 49297; const rnd = () => { s = (s * 9301 + 49297) % 233280; return s / 233280; };
      const mische = (l) => l.map((x) => [rnd(), x]).sort((a, b) => a[0] - b[0]).map((x) => x[1]), wahl = mische(stellen);
      const haut = el("canvas", { width: PB, height: PH }), g = haut.getContext("2d"), oben = el("canvas", { class: "tt-hand", width: PB, height: PH }), go = oben.getContext("2d");
      const feld = el("div", { class: "tt-feld" }, haut, oben), rechts = el("div", { class: "tt-tun" });
      const knoten = el("div", { class: "tt-pflege" },
        el("ol", { class: "tt-plan" }, ...p.plan.map((a, i) => el("li", { class: i < p.fertig ? "da" : i === p.fertig ? "jetzt" : "" }, el("i", { text: i < p.fertig ? "✔" : SCHRITTE[a][2] }), el("span", { text: SCHRITTE[a][0] })))),
        feld, el("div", { class: "tt-seite" }, el("div", { class: "tt-sagt" }, el("h1", { text: name }), el("p", { text: art === "futter" ? `Das mag ${T.der} ${T.name} am liebsten. ${tun}` : tun })), rechts),
        hilfe(...(art === "futter" ? [["OK", "in die Schüssel"]] : art === "kletten" ? [["OK", "festhalten und loslassen"], ["Pfeile", "ziehen"]] : art === "streicheln" ? [["Pfeile halten", "streicheln"]] : art === "hoeren" ? [["Pfeile halten", "suchen"]] : art === "medizin" ? [["OK", "Tropfen fallen lassen"]] : [["OK", "Stift auf und ab"], ["Pfeile", "bewegen"]]), ["STOP", "Pause"]));
      wurzel.append(knoten);
      const ebene = () => fl.neu(PB, PH), maske = ebene(); maske.getContext("2d").drawImage(bild, OX, OY, 240 * M, 280 * M);
      const aufTier = (g2) => { g2.globalCompositeOperation = "destination-in"; g2.drawImage(maske, 0, 0); g2.globalCompositeOperation = "source-over"; };
      let offen = true, balken = null, ma = null, fokus = null; const herzen = [], balkenBau = () => { balken = el("i"); rechts.append(el("div", { class: "tt-balken" }, balken)); }, stand = (n) => { balken.style.width = `${Math.round(Math.min(1, n) * 100)}%`; };
      const ende = () => { h.alles(); fl.frei(knoten); };
      const jetztSeite = seite = { art: "pflege", schritt: art, ende, taste: (t) => { if (!offen) return true; if (fokus) { if (t === "Escape" || t === "Backspace") { station(); return true; } return fokus.taste(t); } return ma.taste(t); }, pruefen: () => ({ art, stellen: wahl, ma, PB, PH }) };
      const geschafft = () => {
        if (!offen) return; offen = false; ton("sieg"); p.fertig++; S.sichern(); oben.getContext("2d").clearRect(0, 0, PB, PH); feld.classList.add("froh");
        haft.spaeter(() => { if (!tot && seite === jetztSeite) pflege(); }, 1100);
      };
      const hand = (x, y, z, px) => { go.clearRect(0, 0, PB, PH); if (offen) zeichen(go, z, x, y, px); };
      const punkteIn = (x, y, rx, ry, a = 15) => { const l = []; for (let i = -rx; i <= rx; i += a) for (let j = -ry; j <= ry; j += a) if ((i / rx) ** 2 + (j / ry) ** 2 <= 1) l.push([x + i, y + j]); return l.filter(([q, w]) => amTier(q, w)).map(([q, w]) => ({ x: q, y: w })); };
      const alpha = maske.getContext("2d", { willReadFrequently: true }).getImageData(0, 0, PB, PH).data, amTier = (x, y) => x >= 0 && y >= 0 && x < PB && y < PH && alpha[((y | 0) * PB + (x | 0)) * 4 + 3] > 200;
      const verband = ebene(); if (p.verband) for (const v of p.verband) verbandMalen(verband.getContext("2d"), v);
      function verbandMalen(k, v) {                                           /* fertiger Verband, wenn das Tier später wieder zu sehen ist */
        k.save(); k.beginPath(); k.ellipse(v.x, v.y, 74, 50, v.w || 0, 0, 7); k.fillStyle = "#4a1808"; k.fill(); k.beginPath(); k.ellipse(v.x, v.y, 66, 42, v.w || 0, 0, 7); k.fillStyle = musterVon(k, v.nr); k.fill(); k.restore();
      }
      function grundbild() { g.clearRect(0, 0, PB, PH); g.drawImage(maske, 0, 0); g.drawImage(verband, 0, 0); }
      grundbild();
      const malen = (ruf) => { ma = malflaeche(feld, PB, PH, h, { raus: () => station(), ...ruf }); ma.aktiv(true); };

      if (art === "waschen") {
        const schmutz = ebene(), k = schmutz.getContext("2d"), punkte = [];
        for (const [x, y] of wahl.slice(0, 5)) {
          const f = (r, farbe, dx = 0, dy = 0) => { k.fillStyle = farbe; k.beginPath(); for (let i = 0; i <= 14; i++) { const w = i / 14 * Math.PI * 2, q = r * (0.86 + 0.2 * Math.sin(w * 3 + x) + 0.1 * Math.cos(w * 5 + y)); k[i ? "lineTo" : "moveTo"](x + dx + Math.cos(w) * q, y + dy + Math.sin(w) * q * 0.8); } k.closePath(); k.fill(); };
          f(66, "#5c3a1c"); f(56, "#8a5c30"); f(30, "#a87844", -12, -12); punkte.push(...punkteIn(x, y, 58, 46));
          for (let i = 0; i < 4; i++) { const w = rnd() * 7, r = 82 + rnd() * 16; k.fillStyle = "#7a4e28"; k.beginPath(); k.arc(x + Math.cos(w) * r, y + Math.sin(w) * r * 0.8, 7 + rnd() * 7, 0, 7); k.fill(); }
        }
        aufTier(k); balkenBau();
        const blasen = [], zeig = () => { grundbild(); g.drawImage(schmutz, 0, 0); for (const b of blasen) zeichen(g, "🫧", b[0], b[1], b[2]); }; zeig();
        const wisch = (x, y) => {
          k.globalCompositeOperation = "destination-out"; k.beginPath(); k.arc(x, y, 50, 0, 7); k.fill(); k.globalCompositeOperation = "source-over";
          for (const q of punkte) if (!q.weg && Math.hypot(q.x - x, q.y - y) < 50) q.weg = true;
          if (voll && Math.random() < 0.3) { blasen.push([x + (Math.random() - 0.5) * 90, y + (Math.random() - 0.5) * 70, 40 + Math.random() * 30]); if (blasen.length > 9) blasen.shift(); }
          const n = punkte.filter((q) => q.weg).length / punkte.length; stand(n / 0.94); if (n >= 0.94) { k.clearRect(0, 0, PB, PH); blasen.length = 0; zeig(); geschafft(); } else zeig();
        };
        malen({ beginne(x, y) { wisch(x, y); return true; }, weiter: wisch, zeiger: (x, y) => hand(x, y, GRIFF.waschen, 120) });
      } else if (art === "kletten") {
        const l = wahl.slice(0, d.gerettet < 6 ? 3 : 5).map(([x, y]) => ({ x, y, x0: x, y0: y, w: rnd() * 6 })); let hat = null;
        const zeig = () => { grundbild(); for (const q of l) if (!q.weg) { g.save(); g.translate(q.x, q.y); g.rotate(q.w); g.drawImage(klette, -46, -46, 92, 92); g.restore(); } };
        zeig(); balkenBau(); jetztSeite.kletten = l;
        const zieh = (x, y) => { if (!hat) return; hat.x = x; hat.y = y; if (Math.hypot(x - hat.x0, y - hat.y0) > 150) { hat.weg = true; hat = null; ma.unten = false; ton("punkt"); const n = l.filter((q) => q.weg).length / l.length; stand(n); if (n === 1) geschafft(); } zeig(); };
        malen({ beginne(x, y) { hat = l.filter((q) => !q.weg).sort((a, b) => Math.hypot(a.x - x, a.y - y) - Math.hypot(b.x - x, b.y - y))[0]; if (!hat || Math.hypot(hat.x - x, hat.y - y) > 74) { hat = null; return false; } ton("bewegen"); zieh(x, y); return true; }, weiter: zieh, ende() { if (hat) { hat.x = hat.x0; hat.y = hat.y0; hat = null; zeig(); } }, zeiger: (x, y) => hand(x, y + 26, GRIFF.kletten, 104) });
      } else if (art === "verband") {
        const orte = wahl.slice(0, d.gerettet < 6 ? 1 : 2), punkte = orte.flatMap(([x, y]) => punkteIn(x, y, 66, 38)), k = verband.getContext("2d"), rand = ebene(), stoff = ebene();
        const muster = W.VERBAENDE.filter((v) => d.gerettet >= v[3]); let nr = Math.min(d.verband, muster.length - 1); balkenBau();
        const farben = muster.map((v, i) => { const c = el("canvas", { width: 120, height: 80 }), q = c.getContext("2d"); q.fillStyle = musterVon(q, i); q.fillRect(0, 0, 120, 80); return waehlbar(el("button", { class: "tt-muster" + (i === nr ? " an" : "") }, c), () => { nimm(i); ton("ok"); fokus = null; ma.aktiv(true); }, { name: v[0] }); });
        const nimm = (i) => { nr = i; d.verband = i; S.sichern(); farben.forEach((f, q) => f.classList.toggle("an", q === i)); };
        rechts.append(el("div", { class: "tt-musterreihe" }, ...farben));
        const wahl1 = () => { fokus = seitenFokus(rechts, { ton }); fokus.waehle(farben[nr]); };
        const zeig = () => { g.clearRect(0, 0, PB, PH); g.drawImage(maske, 0, 0); for (const [x, y] of orte) kratzer(g, x, y); g.drawImage(rand, 0, 0); g.drawImage(stoff, 0, 0); }; zeig();
        let alt = null;
        const strich = (x, y) => {
          const [a, b] = alt || [x, y]; for (const [c, dick, f] of [[rand, 62, "#4a1808"], [stoff, 50, musterVon(k, nr)]]) { const q = c.getContext("2d"); q.lineCap = "round"; q.lineWidth = dick; q.strokeStyle = f; q.beginPath(); q.moveTo(a, b); q.lineTo(x + 0.1, y); q.stroke(); } alt = [x, y];
          for (const q of punkte) if (!q.weg && Math.hypot(q.x - x, q.y - y) < 32) q.weg = true;
          const n = punkte.filter((q) => q.weg).length / punkte.length; stand(n / 0.9); if (n >= 0.9) { k.clearRect(0, 0, PB, PH); p.verband = orte.map(([q, w]) => ({ x: Math.round(q), y: Math.round(w), nr })); p.verband.forEach((v) => verbandMalen(k, v)); grundbild(); geschafft(); } else zeig();
        };
        malen({ beginne(x, y) { alt = null; strich(x, y); return true; }, weiter: strich, ende() { alt = null; }, raus() { go.clearRect(0, 0, PB, PH); wahl1(); }, zeiger(x, y) { go.clearRect(0, 0, PB, PH); if (!offen) return; go.beginPath(); go.arc(x, y, 29, 0, 7); go.fillStyle = musterVon(go, nr); go.fill(); go.lineWidth = 6; go.strokeStyle = "#4a1808"; go.stroke(); } });
        ma.aktiv(false); wahl1();                                              /* erst das Muster aussuchen, dann malen; STOP führt zurück zum Muster */
      } else if (art === "hoeren") {
        const [hx, hy] = wahl.find(([x, y]) => y > PH * 0.45) || wahl[0]; let still = 0, schlag = 0; balkenBau(); jetztSeite.herz = [hx, hy]; let ort = [PB / 2, 90];
        malen({ beginne() { return true; }, zeiger(x, y) { if (Math.hypot(x - ort[0], y - ort[1]) > 6) still = Math.max(0, still - 0.04); ort = [x, y]; } });
        h.takt(1000 / 30, () => {
          if (!offen) return; const [x, y] = ort, nah = Math.max(0, 1 - Math.hypot(x - hx, y - hy) / 330); schlag += (0.5 + nah * 1.7) / 30;
          if (nah > 0.7) still = Math.min(1, still + 1 / 60); else still = Math.max(0, still - 1 / 90);
          if (schlag >= 1) { schlag = 0; if (nah > 0.12) ton("anschlag", { faktor: 0.6 + nah * 0.5, laut: 0.02 + nah * 0.13 }); }
          hand(x, y, "🩺", 130); if (nah > 0.12) zeichen(go, "❤", Math.min(PB - 60, x + 84), Math.max(60, y - 84), 30 + nah * 58 + (schlag < 0.25 ? 16 : 0)); stand(still); if (still >= 1) geschafft();
        }, () => {});
      } else if (art === "medizin") {
        const [mx, my] = [OX + T.mund[0] * M, OY + T.mund[1] * M], oben1 = Math.max(56, my - 270), s1 = { t: 0, x: PB / 2, y: 0, faellt: false, hat: 0 }, reihe = el("div", { class: "tt-liebe drei" }, ...[0, 1, 2].map(() => el("i", { class: "leer", text: "💧" }))); rechts.append(reihe); jetztSeite.tropfen = s1;
        const los = () => { if (!s1.faellt) { s1.faellt = true; s1.y = 0; s1.fx = s1.x; ton("bewegen"); } };
        malen({ beginne() { los(); return false; } });
        h.takt(1000 / 60, () => {
          if (!offen) return; s1.t += 1 / 60; s1.x = mx + Math.sin(s1.t * (1.5 + s1.hat * 0.35)) * Math.min(260, mx - 50, PB - mx - 50);
          if (s1.faellt) { s1.y += 11; if (oben1 + 60 + s1.y >= my) { s1.faellt = false; if (Math.abs(s1.fx - mx) < 62) { reihe.children[s1.hat].className = ""; s1.hat++; ton("punkt"); if (s1.hat === 3) { geschafft(); return; } } else { ton("fehler"); feld.classList.remove("nein"); void feld.offsetWidth; feld.classList.add("nein"); } } }
        }, () => { if (!offen) return; go.clearRect(0, 0, PB, PH); loeffel(go, s1.x, oben1); if (s1.faellt) zeichen(go, "💧", s1.fx, oben1 + 60 + s1.y, 62); });
      } else if (art === "streicheln") {
        let weg = 0, alt = null; const max = 6, reihe = el("div", { class: "tt-liebe" }, ...Array.from({ length: max }, () => { const k = el("i", { text: "🤍" }); herzen.push(k); return k; })); rechts.append(reihe);
        const flug = [];
        const reib = (x, y) => {
          if (alt && amTier(x, y)) weg += Math.min(40, Math.hypot(x - alt[0], y - alt[1])); alt = [x, y];
          const n = Math.floor(weg / 420); herzen.forEach((k, i) => { if (i < n && k.textContent !== "❤") { k.textContent = "❤"; ton("punkt"); flug.push({ x, y: y - 40, t: 1 }); } }); if (n >= max) geschafft();
        };
        malen({ beginne() { return true; }, zeiger(x, y) { reib(x, y); hand(x, y + 20, GRIFF.streicheln, 130); for (const f of flug) { f.t -= 0.02; f.y -= 2.4; if (f.t > 0) zeichen(go, "❤", f.x, f.y, 64); } } });
      } else {
        const mag = T.futter, dinge = W.regal(p.tier, rnd), schwer = d.gerettet >= 4, liste = el("div", { class: "tt-zettel" }, ...mag.map((f) => el("i", { text: f }))), schuessel = el("div", { class: "tt-schuessel" }), drin = new Set();
        const regal = dinge.map((f) => waehlbar(el("button", { class: "tt-futter" }, el("i", { text: f })), function () {
          if (!offen || drin.has(f)) return;
          if (!mag.includes(f)) { ton("fehler"); feld.classList.remove("nein"); void feld.offsetWidth; feld.classList.add("nein"); liste.classList.remove("zu"); jetztSeite.uhr?.(); if (schwer) jetztSeite.uhr = haft.spaeter(() => liste.classList.add("zu"), 3500); return; }
          drin.add(f); regal[dinge.indexOf(f)].classList.add("weg"); ton("punkt"); schuessel.append(el("i", { text: f }));
          if (drin.size === 3) fressen();
        }, { name: "Futter" }));
        const fressen = () => { offen = false; const [mx, my] = [OX + T.mund[0] * M, OY + T.mund[1] * M]; let n = 0; const biss = () => { go.clearRect(0, 0, PB, PH); if (n === 3) { offen = true; geschafft(); return; } zeichen(go, mag[n], mx, my + 20, 110); schuessel.children[n].style.visibility = "hidden"; ton("anschlag"); n++; haft.spaeter(biss, 480); }; haft.spaeter(biss, 350); };
        rechts.append(el("div", { class: "tt-kueche" }, liste, schuessel), el("div", { class: "tt-regal" }, ...regal));
        if (schwer) { rechts.append(el("p", { class: "tt-klein", text: "Gut merken! Der Zettel dreht sich gleich um." })); jetztSeite.uhr = haft.spaeter(() => liste.classList.add("zu"), 4000); }
        fokus = seitenFokus(rechts, { ton }); fokus.waehle(regal[0]);
      }
    }
    function loeffel(k, x, y) {                                                    /* Medizinlöffel mit Saft */
      k.save(); k.translate(x, y); k.lineJoin = k.lineCap = "round"; k.strokeStyle = "#4a1808";
      k.lineWidth = 24; k.beginPath(); k.moveTo(40, -8); k.lineTo(150, -44); k.stroke(); k.lineWidth = 12; k.strokeStyle = "#dfe6f2"; k.stroke(); k.strokeStyle = "#4a1808"; k.lineWidth = 7;
      k.beginPath(); k.ellipse(0, 0, 54, 34, -0.1, 0, 7); k.fillStyle = "#c8d2e4"; k.fill(); k.stroke(); k.beginPath(); k.ellipse(0, -5, 40, 20, -0.1, 0, 7); k.fillStyle = "#58c0f0"; k.fill(); k.beginPath(); k.ellipse(-13, -11, 13, 5, -0.2, 0, 7); k.fillStyle = "rgba(255,255,255,.75)"; k.fill(); k.restore();
    }
    /* ================================================================= Über Nacht */
    function schlafen() {
      const p = d.patient, T = W.TIERE[p.tier]; d.betten.push({ tier: p.tier, seit: tag(), verband: p.verband }); d.patient = null; S.sichern(); station();
      karte = feier(wurzel, { titel: `Gute Nacht, ${T.name}!`, text: `${T.der[0].toUpperCase() + T.der.slice(1)} ${T.name} ist müde und bleibt heute Nacht im Körbchen. Morgen siehst du noch einmal nach, dann darf ${T.der === "die" ? "sie" : T.der === "das" ? "es" : "er"} nach Hause.`, bild: tierBild(p.tier), knoepfe: [["Schlaf gut!", () => { karte.zu(); karte = null; station(); }]] });
    }
    const MUSTER = new Map();
    function musterVon(k, i) {
      const [, farbe, z] = W.VERBAENDE[i] || W.VERBAENDE[0]; if (!MUSTER.has(i)) { const c = document.createElement("canvas"); c.width = c.height = 44; const q = c.getContext("2d"); q.fillStyle = farbe; q.fillRect(0, 0, 44, 44); if (z) zeichen(q, z, 22, 22, 28); else { q.strokeStyle = "rgba(74,24,8,.16)"; q.lineWidth = 2; q.beginPath(); for (let n = 5; n < 44; n += 11) { q.moveTo(n, 0); q.lineTo(n, 44); q.moveTo(0, n); q.lineTo(44, n); } q.stroke(); } MUSTER.set(i, c); }
      return k.createPattern(MUSTER.get(i), "repeat");
    }
    function kratzer(k, x, y) {
      k.save(); k.translate(x, y); k.fillStyle = "rgba(255,120,120,.55)"; k.beginPath(); k.ellipse(0, 0, 66, 38, 0, 0, 7); k.fill(); k.lineCap = "round";
      for (const [b, f] of [[15, "#4a1808"], [7, "#ff6a6a"]]) { k.lineWidth = b; k.strokeStyle = f; k.beginPath(); for (const o of [-24, 0, 24]) { k.moveTo(-26 + o * 0.7, -18 + Math.abs(o) * 0.2); k.quadraticCurveTo(2 + o * 0.7, -2, 16 + o * 0.7, 18 - Math.abs(o) * 0.2); } k.stroke(); }
      k.restore();
    }
    /* ================================================================= Freilassen */
    function frei() {
      seiteWeg();
      const t = d.patient.tier, T = W.TIERE[t], neu1 = !d.buch[t], alterRang = W.rang(d.gerettet), w = W.WAELDER.find((x) => x.tiere.includes(t));
      const melde = W.freilassen(d); S.sichern();
      const knoten = el("div", { class: `tt-frei ${w.id}` }, el("div", { class: "tt-huepft" }, tierBild(t)), el("p", { class: "in-rat", text: `Mach es gut, ${T.name}!` })); wurzel.append(knoten);
      seite = { art: "frei", taste: () => true }; const meine = seite; ton("glocke");
      Promise.all([S.melden(...melde), new Promise((ok) => haft.spaeter(ok, stufe() === "aus" ? 900 : 3400))]).then(([neu]) => {
        if (tot || seite !== meine) return;
        const rangNeu = W.rang(d.gerettet), wald1 = W.WAELDER.find((x) => x.ab === d.gerettet && x.ab), verb = W.VERBAENDE.find((v) => v[3] === d.gerettet && v[3]);
        karte = feier(wurzel, { titel: neu1 ? `${T.name} ist neu im Tierbuch!` : `${T.name} ist wieder gesund!`, text: [T.wissen, rangNeu !== alterRang ? `Du bist jetzt: ${rangNeu}.` : "", wald1 ? `Neu: ${wald1.name}!` : "", verb ? `Neuer Verband: ${verb[0]}.` : ""].filter(Boolean).join(" "), neu, bild: tierBild(t), knoepfe: [["Zur Station", () => { karte.zu(); karte = null; station(); }], ["Ins Tierbuch", () => { karte.zu(); karte = null; buch(); }]] });
      });
    }

    wurzel.append(el("p", { class: "ab-laedt", text: "Franzi zieht den Kittel an …" }));
    spielstand(api, "tierrettung", W.neuerStand()).then((s) => { if (tot) return; S = s; d = s.d; if (d.patient && !W.TIERE[d.patient.tier]) d.patient = null; d.betten = (d.betten || []).filter((b) => W.TIERE[b.tier]); station(); }).catch(protokoll("tierrettung"));
    return {
      taste(t) { if (karte) { karte.taste(t); return true; } return seite ? seite.taste(t) : false; },
      schliesse() { tot = true; seite?.ende?.(); S?.ende(); haft.alles(); flaechen().schluss(wurzel); roh.clear(); },
      pruefen: () => ({ d, art: seite?.art, schritt: seite?.schritt, kletten: seite?.kletten, herz: seite?.herz, tropfen: seite?.tropfen, ...(seite?.pruefen?.() || {}) }),
    };
  },
};
