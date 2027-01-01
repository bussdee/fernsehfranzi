/* FernsehFranzi 9.3 - Zeitkapsel: Antworten, bis zu drei Bilder und eine Sprachnachricht an sich selbst, vergraben bis zu einem Tag.
 * Bis dahin gibt der Server nichts davon heraus (schatzkiste.py). Danach: damals und heute nebeneinander. */
import { el, franzi, protokoll, stufe } from "../gemeinsam.js";
import { waehlbar, knopf } from "../bausteine.js";
import { schreibtastatur } from "../schreibtastatur.js";
import { sprachBereit } from "../sprache.js";
import { ton, konfetti } from "./kern.js";
import { mikroOeffnen } from "./mikro.js";
import { andenkenKarte } from "./spielstand.js";

const TON_S = 20, RATE = 22050;
let entwurf = null;                                              /* bleibt, solange der Fernseher an ist: Wer kurz weggeht, verliert nichts */
const leer = () => ({ name: "Meine Zeitkapsel", bis: "", antworten: {}, bilder: [], ton: "", tonS: 0 });

/** Proben -> WAV als Data-URL */
function wavUrl(proben, rate) {
  const b = new ArrayBuffer(44 + proben.length * 2), v = new DataView(b), s = (o, t) => [...t].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  s(0, "RIFF"); v.setUint32(4, 36 + proben.length * 2, true); s(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true);
  v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); s(36, "data"); v.setUint32(40, proben.length * 2, true);
  proben.forEach((x, i) => v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x)) * 32767, true));
  return new Promise((ok, nein) => { const l = new FileReader(); l.onload = () => ok(String(l.result).replace(/^data:[^,]*,/, "data:audio/wav;base64,")); l.onerror = nein; l.readAsDataURL(new Blob([b], { type: "audio/wav" })); });
}
/** Bild vom Gerät auf höchstens 1280 Punkte Breite als Data-URL (JPEG auf Weiß) */
async function bildUrl(url) {
  const b = await new Promise((ok, nein) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => nein(new Error("Das Bild lädt gerade nicht.")); i.src = url; });
  const f = Math.min(1, 1280 / Math.max(b.naturalWidth, b.naturalHeight)), c = document.createElement("canvas"), g = c.getContext("2d");
  c.width = Math.round(b.naturalWidth * f); c.height = Math.round(b.naturalHeight * f);
  g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.imageSmoothingQuality = "high"; g.drawImage(b, 0, 0, c.width, c.height);
  const aus = c.toDataURL("image/jpeg", .88); c.width = c.height = 0;
  return aus;
}
const plus = (iso, tage, jahre = 0) => { const t = new Date(iso + "T12:00Z"); t.setUTCFullYear(t.getUTCFullYear() + jahre); t.setUTCDate(t.getUTCDate() + tage); return t.toISOString().slice(0, 10); };

export function kapseln(ctx) {
  const { api, seite, fehler, zurueckTaste, datum } = ctx;
  let klang = null, mikroDa = false;
  sprachBereit().then((ja) => { mikroDa = ja; }).catch(() => {});
  const stille = () => { if (klang) { klang.pause(); klang.removeAttribute("src"); klang.load(); klang = null; } };
  const spiele = (url) => { const war = Boolean(klang); stille(); if (war) return; klang = new Audio(url); klang.addEventListener("ended", stille); klang.play().catch(() => { stille(); api.hinweis("Das Anhören geht gerade nicht."); }); };

  /* ---------------------------------------------------------------- Der Garten mit allen Kapseln */
  function garten(start = "") {
    stille();
    const d = ctx.stand();
    const karte = (k) => {
      const text = k.geoeffnet ? "Geöffnet. Schau noch mal hinein." : k.reif ? "Heute darf sie auf!" : k.tage === 1 ? "Noch 1 Tag" : `Noch ${k.tage} Tage`;
      const e = waehlbar(el("button", { class: "zk-kapsel" + (k.reif && !k.geoeffnet ? " reif" + (stufe() !== "aus" ? " wackelt" : "") : k.reif ? " offen" : "") }, el("img", { src: "/bilder/dinge/moebel-zeitkapsel.png", alt: "" }), el("b", { text: k.name }), el("span", { text }),
        el("small", { text: k.reif ? `Vergraben am ${datum(k.seit)}` : `Geht auf am ${datum(k.bis)}` })), () => {
        if (!k.reif) { ton("fehler"); api.hinweis(`Psst, noch geheim! Am ${datum(k.bis)} darfst du hineinschauen.`); } else if (k.geoeffnet) { ton("ok"); offen(k.id); } else oeffnen(k);
      });
      if (k.id === start) e.dataset.start = "1";
      return e;
    };
    const voll = d.kapseln.length >= d.kapseln_max;
    const neu = waehlbar(el("button", { class: "zk-kapsel neu" }, el("i", { text: "✨" }), el("b", { text: entwurf ? "Weiter packen" : "Neue Zeitkapsel" }), el("span", { text: voll ? "Der Garten ist voll" : "Fragen, Bilder, deine Stimme" })), () => {
      if (voll) { ton("fehler"); return api.hinweis("Der Garten ist voll. Mama oder Papa können im Elternbereich eine alte Kapsel wegräumen."); }
      ton("ok"); entwurf ||= leer(); packen();
    });
    if (!start) neu.dataset.start = "1";
    const f = seite("zk-garten", ["Zeitkapsel", "Pack etwas für dich selbst ein. Erst am Tag, den du aussuchst, geht sie wieder auf."], [el("div", { class: "zk-reihe" }, ...d.kapseln.filter((k) => k.reif && !k.geoeffnet).map(karte), neu, ...d.kapseln.filter((k) => !(k.reif && !k.geoeffnet)).map(karte))]);
    const reif = !start && ctx.wurzel.querySelector(".zk-kapsel.reif"); if (reif) f.waehle(reif);
    ctx.zeige({ taste: (t) => (zurueckTaste(t) ? (ctx.heim("kapsel"), true) : f.taste(t)), ende: stille });
  }

  /* ---------------------------------------------------------------- Packen */
  function packen(start = "fragen") {
    stille();
    const e = entwurf, fragen = ctx.stand().fragen, n = Object.keys(e.antworten).length;
    const zeile = (id, sym, name, text, da, tun) => { const k = waehlbar(el("button", { class: "zk-zeile" + (da ? " da" : "") }, el("i", { text: sym }), el("b", { text: name }), el("span", { text }), el("em", { text: da ? "✔" : "" })), () => { ton("ok"); tun(); }); if (id === start) k.dataset.start = "1"; return k; };
    const etwas = n || e.bilder.length || e.ton;
    const zu = knopf("Vergraben", () => vergraben(), "zk-zu" + (etwas && e.bis ? "" : " blass")); if (start === "zu") zu.dataset.start = "1";
    const f = seite("zk-packen", [e.name, "Was soll hinein? Du musst nicht alles ausfüllen."], [el("div", { class: "zk-werkbank" }, el("div", { class: "zk-liste" },
      zeile("fragen", "✏", "Fragen beantworten", n ? `${n} von ${fragen.length} beantwortet` : "Wie bist du gerade?", n, () => fragenSeite()),
      zeile("bilder", "🎨", "Bilder hineinlegen", e.bilder.length ? (e.bilder.length === 1 ? "1 Bild" : `${e.bilder.length} Bilder`) : "Bis zu drei Bilder von dir", e.bilder.length, () => bilderSeite()),
      zeile("ton", "🎤", "Etwas sagen", e.ton ? `${Math.round(e.tonS)} Sekunden aufgenommen` : "Deine Stimme, bis zu 20 Sekunden", e.ton, () => tonSeite()),
      zeile("bis", "⏰", "Wann geht sie auf?", e.bis ? datum(e.bis) : "Such einen Tag aus", e.bis, () => tagSeite()),
      zeile("name", "💛", "Name der Kapsel", e.name, e.name !== leer().name, () => schreiben({ titel: "Wie soll die Kapsel heißen?", text: e.name, max: 40, fertig: (t) => { e.name = t || leer().name; packen("bis"); }, abbruch: () => packen("name") }))),
      el("div", { class: "zk-rechts" }, el("img", { src: "/bilder/dinge/moebel-zeitkapsel.png", alt: "" }), zu))]);
    ctx.zeige({ taste: (t) => (zurueckTaste(t) ? (garten(), true) : f.taste(t)), ende: stille });
  }

  /** Eine Seite zum Schreiben: Feld, Tastatur, Diktat */
  function schreiben({ titel, text = "", max, fertig, abbruch }) {
    let wert = text;
    const feld = el("div", { class: "zk-feld" }), zaehler = el("small", {});
    const zeige = (t, marke) => { feld.replaceChildren(el("span", { text: t.slice(0, marke) }), el("i", { class: "zk-marke" }), el("span", { text: t.slice(marke) })); zaehler.textContent = `${t.length} von ${max}`; };
    const tasten = schreibtastatur({ text, art: "zeile", max, mikro: mikroDa, ton, geaendert: (t, m) => { wert = t; zeige(t, m); }, fertig: () => { ton("ok"); fertig(wert.trim()); } });
    seite("zk-schreiben", [titel], [el("div", { class: "zk-blatt" }, feld, zaehler), tasten.knoten], [["OK", "Taste drücken"], ["STOP", "zurück, ohne zu ändern"]]);
    zeige(text, text.length);
    ctx.zeige({ taste: (t) => (t === "Escape" ? (abbruch(), true) : tasten.taste(t) || true) });
  }

  function fragenSeite(start = "") {
    const e = entwurf, fragen = ctx.stand().fragen;
    const erste = start || fragen.find((q) => !e.antworten[q.id])?.id || fragen[0].id;
    const f = seite("zk-fragen", ["Fragen an dich", "OK öffnet die Tastatur. Mit dem Mikrofon kannst du auch sprechen."], [el("div", { class: "zk-antworten", "data-rollt": "" }, ...fragen.map((q, i) => {
      const k = waehlbar(el("button", { class: "zk-frage" + (e.antworten[q.id] ? " da" : "") }, el("b", { text: q.text }), el("span", { text: e.antworten[q.id] || "…" })), () => { ton("ok"); schreiben({ titel: q.text, text: e.antworten[q.id] || "", max: 200,
        fertig: (t) => { if (t) e.antworten[q.id] = t; else delete e.antworten[q.id]; fragenSeite(fragen[Math.min(i + 1, fragen.length - 1)].id); }, abbruch: () => fragenSeite(q.id) }); });
      if (q.id === erste) k.dataset.start = "1";
      return k;
    }))]);
    ctx.zeige({ taste: (t) => (zurueckTaste(t) ? (packen("fragen"), true) : f.taste(t)) });
  }

  async function bilderSeite() {
    const e = entwurf, still = () => [];
    let liste;
    try { const [z, a] = await Promise.all([api.hole("/api/zeichnungen").then((x) => x.zeichnungen).catch(still), api.hole("/api/album").then((x) => x.bilder).catch(still)]); liste = [...z, ...a].slice(0, 60); } catch (_) { liste = []; }
    if (!ctx.lebt()) return;
    const marke = () => `${e.bilder.length} von 3`;
    const kacheln = liste.map((b, i) => { const k = waehlbar(el("button", { class: "zk-foto" + (e.bilder.includes(b.url) ? " da" : "") }, el("img", { src: b.url, alt: "", loading: "lazy" }), el("em", { text: "✔" })), () => {
      const da = e.bilder.indexOf(b.url);
      if (da >= 0) e.bilder.splice(da, 1); else if (e.bilder.length >= 3) { ton("fehler"); return api.hinweis("Drei Bilder passen hinein. Nimm erst eins wieder heraus."); } else e.bilder.push(b.url);
      ton("ok"); k.classList.toggle("da", da < 0); ctx.wurzel.querySelector(".ab-marke").textContent = marke();
    }); if (!i) k.dataset.start = "1"; return k; });
    const f = seite("zk-bilder", ["Bilder für die Kapsel", "Such bis zu drei Bilder aus. Es kommt eine Kopie hinein, dein Bild bleibt da.", marke()],
      [liste.length ? el("div", { class: "zk-fotos", "data-rollt": "" }, ...kacheln) : el("div", { class: "sk-leer gross" }, el("div", {}, franzi("froh")), el("p", { text: "Mal zuerst ein Bild und speichere es. Dann findest du es hier." }), knopf("Zurück", () => packen("bilder")))], [["OK", "hineinlegen"], ["STOP", "fertig"]]);
    ctx.zeige({ taste: (t) => (zurueckTaste(t) ? (packen(e.bilder.length ? "ton" : "bilder"), true) : f.taste(t)) });
  }

  function tonSeite() {
    const e = entwurf, satz = el("p", { class: "zk-satz", text: e.ton ? "Deine Aufnahme liegt schon bereit." : "Drück auf Aufnehmen und erzähl dir selbst etwas." }), balken = el("i", {}), pegel = el("div", { class: "zk-pegel" }, balken);
    let nimmt = false, stopp = null, weg = false;
    const an = knopf("🎤 Aufnehmen", () => (nimmt ? stopp?.() : aufnehmen())), hoeren = knopf("▶ Anhören", () => spiele(e.ton)), fertig = knopf("Fertig", () => { ton("ok"); packen("bis"); });
    an.dataset.start = "1"; hoeren.hidden = fertig.hidden = !e.ton;
    async function aufnehmen() {
      stille(); nimmt = true;
      const mik = await mikroOeffnen();
      if (!mik) { nimmt = false; ton("fehler"); satz.textContent = "Es ist gerade kein Mikrofon da."; return; }
      if (weg) return mik.stopp();
      try {
        for (const n of ["3", "2", "1"]) { satz.textContent = `Gleich geht es los … ${n}`; ton("bewegen"); await new Promise((ok) => setTimeout(ok, 650)); if (weg) return; }
        const q = mik.ac, daten = new Float32Array(Math.round(q.sampleRate * TON_S)), proc = q.createScriptProcessor(4096, 1, 1), still = q.createGain(); still.gain.value = 0;
        let pos = 0, laut = 0;
        an.textContent = "⏹ Fertig gesprochen"; ctx.wurzel.classList.add("zk-nimmt");
        await new Promise((ok) => {
          stopp = ok;
          proc.onaudioprocess = (x) => { const ein = x.inputBuffer.getChannelData(0), k = Math.min(ein.length, daten.length - pos); laut = 0; for (let i = 0; i < k; i++) { daten[pos + i] = ein[i] / 4; laut = Math.max(laut, Math.abs(ein[i]) / 4); } pos += k;
            satz.textContent = `Ich höre dir zu … noch ${Math.max(0, Math.ceil(TON_S - pos / q.sampleRate))} Sekunden`; balken.style.transform = `scaleX(${Math.min(1, laut * 3).toFixed(2)})`; if (pos >= daten.length) ok(); };
          mik.knoten.connect(proc); proc.connect(still).connect(q.destination);
        });
        mik.knoten.disconnect(proc); proc.disconnect(); still.disconnect();
        if (weg) return;
        const teil = daten.subarray(0, pos); let spitze = 0; for (const x of teil) spitze = Math.max(spitze, Math.abs(x));
        if (spitze < 0.01 || pos < q.sampleRate * 0.7) { satz.textContent = "Das war zu leise oder zu kurz. Versuch es noch einmal."; ton("fehler"); return; }
        const f = Math.min(8, 0.9 / spitze), schritt = q.sampleRate / RATE, klein = new Float32Array(Math.floor(teil.length / schritt));
        for (let i = 0; i < klein.length; i++) { const p = i * schritt, a = Math.floor(p), b = Math.min(teil.length - 1, a + 1); klein[i] = (teil[a] + (teil[b] - teil[a]) * (p - a)) * f; }
        e.ton = await wavUrl(klein, RATE); e.tonS = klein.length / RATE;
        satz.textContent = "Schön gesagt! Hör es dir an, oder nimm es noch einmal auf."; ton("sieg"); hoeren.hidden = fertig.hidden = false; fok.waehle(fertig);
      } catch (x) { protokoll("zeitkapsel/ton")(x); satz.textContent = "Die Aufnahme hat nicht geklappt."; ton("fehler"); }
      finally { nimmt = false; stopp = null; an.textContent = e.ton ? "🎤 Noch einmal" : "🎤 Aufnehmen"; ctx.wurzel.classList.remove("zk-nimmt"); balken.style.transform = ""; mik.stopp(); }
    }
    const fok = seite("zk-ton", ["Etwas sagen", "Wie klingst du gerade? Später wirst du staunen."], [el("div", { class: "zk-aufnahme" }, el("div", { class: "zk-franzi" }, franzi("froh")), el("div", {}, satz, pegel, el("div", { class: "ab-knoepfe" }, an, hoeren, fertig)))]);
    ctx.zeige({ taste: (t) => (zurueckTaste(t) ? (packen("ton"), true) : fok.taste(t)), ende: () => { weg = true; stopp?.(); stille(); }, pruefen: { aufnehmen } });
  }

  function tagSeite() {
    const d = ctx.stand(), h = d.heute, wahl = [];
    const dazu = (iso, name) => { if (iso && !wahl.some((w) => w[0] === iso)) wahl.push([iso, name]); };
    if (d.geburtstag) dazu(d.geburtstag, "An meinem Geburtstag");
    dazu(plus(h, 30), "In einem Monat"); dazu(plus(h, 182), "In einem halben Jahr"); dazu(plus(h, 0, 1), "In einem Jahr");
    const wn = `${h.slice(0, 4)}-12-24`; dazu(plus(h, 7) <= wn ? wn : plus(wn, 0, 1), "An Heiligabend"); dazu(plus(h, 0, 2), "In zwei Jahren"); dazu(plus(h, 0, 5), "In fünf Jahren");
    const f = seite("zk-tage", ["Wann geht sie auf?", "Bis dahin kann niemand hineinschauen, auch du nicht."], [el("div", { class: "zk-tagwahl" }, ...wahl.map(([iso, name], i) => { const k = waehlbar(el("button", { class: "zk-tag" + (entwurf.bis === iso ? " da" : "") }, el("b", { text: name }), el("span", { text: datum(iso) })), () => { ton("ok"); entwurf.bis = iso; packen("zu"); }); if (entwurf.bis ? entwurf.bis === iso : !i) k.dataset.start = "1"; return k; }))]);
    ctx.zeige({ taste: (t) => (zurueckTaste(t) ? (packen("bis"), true) : f.taste(t)) });
  }

  let graebt = false;
  async function vergraben() {
    const e = entwurf;
    if (graebt) return;
    if (!Object.keys(e.antworten).length && !e.bilder.length && !e.ton) { ton("fehler"); return api.hinweis("Leg zuerst etwas hinein: eine Antwort, ein Bild oder deine Stimme."); }
    if (!e.bis) { ton("fehler"); api.hinweis("Such zuerst aus, wann die Kapsel aufgehen soll."); return tagSeite(); }
    graebt = true;
    try {
      const bilder = []; for (const b of e.bilder) bilder.push(await bildUrl(b));
      const a = await api.sende("/api/schatzkiste/kapsel", { name: e.name, bis: e.bis, antworten: e.antworten, bilder, ton: e.ton });
      if (!a.id) { api.hinweis("Beim Ausprobieren wird nichts vergraben."); return; }
      entwurf = null; ctx.setze(a);
      if (!ctx.lebt()) return;
      ton("sieg"); garten(a.id);
      if (stufe() !== "aus") konfetti(ctx.wurzel);
      api.hinweis(`Vergraben! Am ${datum(e.bis)} geht die Kapsel wieder auf.`, 6000);
      andenkenKarte(a.neu);
    } catch (x) { fehler(x); }
    finally { graebt = false; }
  }

  /* ---------------------------------------------------------------- Öffnen: damals und heute */
  async function oeffnen(k) {
    try {
      const a = await api.sende("/api/schatzkiste/kapsel-aendern", { id: k.id, aktion: "oeffnen" });
      if (!a.kapseln) return;
      ctx.setze(a); if (!ctx.lebt()) return;
      ton("sieg"); offen(k.id); if (stufe() !== "aus") konfetti(ctx.wurzel);
    } catch (e) { fehler(e); }
  }
  function offen(id, start = "") {
    stille();
    const d = ctx.stand(), k = d.kapseln.find((x) => x.id === id);
    if (!k?.geoeffnet) return garten();
    const url = (nr) => `/api/schatzkiste/bild?id=${k.id}&nr=${nr}`;
    const zeilen = d.fragen.filter((q) => k.antworten[q.id]).map((q) => { const z = waehlbar(el("button", { class: "zk-damals" }, el("b", { text: q.text }), el("span", {}, el("small", { text: "Damals" }), k.antworten[q.id]), el("span", { class: k.heute[q.id] ? "" : "fehlt" }, el("small", { text: "Heute" }), k.heute[q.id] || "OK: Wie ist es jetzt?")), () => {
      ton("ok"); schreiben({ titel: q.text, text: k.heute[q.id] || "", max: 200, abbruch: () => offen(id, q.id), fertig: async (text) => { try { const a = await api.sende("/api/schatzkiste/kapsel-aendern", { id, aktion: "heute", frage: q.id, text }); if (a.kapseln) ctx.setze(a); } catch (e) { fehler(e); } if (ctx.lebt()) offen(id, q.id); } });
    }); if (q.id === start) z.dataset.start = "1"; return z; });
    const bilder = k.bilder.map((_, i) => waehlbar(el("button", { class: "zk-foto" }, el("img", { src: url(i + 1), alt: "" })), () => { ton("ok"); gross(id, i); }));
    const anhoeren = k.ton ? knopf("▶ Deine Stimme von damals", () => spiele(`/api/schatzkiste/ton?id=${k.id}`), "zk-stimme") : null;
    const zahlen = k.zahlen.slice(0, 6).map((z) => el("li", {}, el("i", { text: z.zeichen }), el("b", { text: z.wert.toLocaleString("de-DE") }), el("span", { text: z.text })));
    const f = seite("zk-offen", [k.name, `Vergraben am ${datum(k.seit)}, aufgegangen am ${datum(k.bis)}.`], [el("div", { class: "zk-inhalt" + (zeilen.length ? "" : " ohne") }, zeilen.length ? el("div", { class: "zk-antworten", "data-rollt": "" }, ...zeilen) : null,
      el("div", { class: "zk-seite" }, anhoeren, bilder.length ? el("div", { class: "zk-kleinbilder" }, ...bilder) : null, zahlen.length ? el("div", { class: "zk-zahlen" }, el("h2", { text: "So weit warst du damals" }), el("ul", {}, ...zahlen)) : null, zeilen.length || bilder.length || anhoeren ? null : knopf("Zurück", () => garten(id)))) ]);
    ctx.zeige({ taste: (t) => (zurueckTaste(t) ? (garten(id), true) : f.taste(t)), ende: stille });
  }
  function gross(id, i) {
    const k = ctx.stand().kapseln.find((x) => x.id === id);
    const f = seite("zk-gross", ["Dein Bild von damals"], [el("div", { class: "zk-bild" }, el("img", { src: `/api/schatzkiste/bild?id=${id}&nr=${i + 1}`, alt: "" })), knopf(k.bilder.length > 1 ? "Nächstes Bild" : "Zurück", () => { ton("ok"); if (k.bilder.length > 1) gross(id, (i + 1) % k.bilder.length); else offen(id); })]);
    ctx.zeige({ taste: (t) => (zurueckTaste(t) ? (offen(id), true) : f.taste(t)) });
  }
  garten();
}
