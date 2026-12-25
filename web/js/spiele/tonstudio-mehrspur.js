/* FernsehFranzi 9 - Mehrspur: zu einer Begleitung und zu den eigenen Spuren aufnehmen, Lautstärke, Schnitt und Effekt je Spur, mischen.
 *
 * Aufgenommen wird immer vom Anfang an. Was das Mikro hört, kommt um die eingemessene Laufzeit zu spät und wird beim Speichern genau
 * so weit nach vorn gelegt. Klappt das Speichern nicht (Karte voll, Server weg), bleibt die Aufnahme im Speicher, bis es klappt.
 * Die Rechnung läuft im Audio-Faden (ton-worklet.js), die Mischung in einem Worker (ton-mischen.js). */
import { el, protokoll, anfrageKopf } from "../gemeinsam.js";
import { waehlbar } from "../bausteine.js";
import { ton } from "./kern.js";
import { kopfhoererFragen, kopfhoererBestaetigt } from "./kopfhoerer.js";
import { bandmaschine, kennung } from "./bandmaschine.js";
import { RATE, NACHKLANG, alsWav, ausWav, huelle, schafft } from "./ton-mischer.js";
import { zeichen, zeichenKnopf, dauer } from "./tonstudio-rahmen.js";
import { seiten } from "./musikstudio.js";

const FARBEN = ["#e8a33d", "#e2607f", "#4fb3a5", "#7f8ff0", "#b27be0"];
const NACHLAUF_S = 1.5;                       /* nach der Begleitung noch ausklingen lassen */
const EFFEKT_NAME = { ohne: "Ohne", warm: "Warm", hall: "Hall", echo: "Echo", radio: "Radio" };
const klemme = (x, a, b) => Math.max(a, Math.min(b, x));

async function hochladen(pfad, roh) {
  const a = await fetch(pfad, { method: "POST", body: roh, headers: { ...anfrageKopf(false), "Content-Type": "application/octet-stream" } });
  const d = await a.json().catch(() => ({}));
  if (!a.ok) throw new Error(d.fehler || "Das Speichern ging nicht.");
  return d;
}

export async function mehrspur(st, ich, { id, name = "" }) {
  const w = st.baue(ich, { titel: "Mehrspur" });
  w?.inhalt.append(el("div", { class: "b-warten", text: "Ich lege die Spuren ein …" }));
  let p = await st.api.hole("/api/projekte/projekt?id=" + id), mess = await st.api.hole("/api/einmessung");
  if (!st.gilt(ich)) return;
  let zustand = "ruhe", laeuftAb = 0, klick = null, zeiger = null, pegel = null;
  const maschine = await bandmaschine({ beiStand: (d) => { if (d.sekunde !== null) laufe(d.sekunde); if (pegel) pegel.style.transform = `scaleX(${Math.min(1, d.spitze * 1.4)})`; } });
  ich.ende = () => maschine.schliesse();
  if (!st.gilt(ich)) { maschine.schliesse(); return; }
  st.spurenMax = st.spurenMax || schafft(p.grenzen.spuren).spuren;      /* einmal je Sitzung messen, was dieses Gerät schafft */
  const huellen = new Map(), fehlt = new Set();
  await Promise.all(p.spuren.map((s) => maschine.hole(s).then((h) => huellen.set(s.id, h)).catch((e) => { protokoll("Mehrspur: Spur laden")(e); fehlt.add(s.id); })));
  if (!st.gilt(ich)) return;
  const s = st.baue(ich, { ort: p.titel, titel: "Mehrspur", klasse: "tn-mehrspur" });
  if (!s) return;
  const eigene = () => p.spuren.filter((x) => x.art === "mikro"), begleitung = () => p.spuren.find((x) => x.art === "begleitung");
  const hoechstens = Math.min(p.grenzen.spuren, st.spurenMax);
  const laenge = (alle = false) => Math.max(0, ...p.spuren.filter((x) => alle || !x.stumm).map((x) => x.bis + x.versatz_ms / 1000 + (NACHKLANG[x.effekt] || 0)));
  const mitKlick = () => klick ?? !begleitung();

  /* ---------------------------------------- Bild */
  const uhr = el("b", { class: "tn-uhr", text: "0:00" }), spurBox = el("div", { class: "tn-spuren" }), kopfLinie = el("div", { class: "tn-kopflinie", hidden: true });
  const pegelBox = el("div", { class: "tn-pegel", hidden: true }, el("i"));
  const rec = zeichenKnopf("aufnahme", "Aufnehmen", () => aufnehmen(), "gross", "rec"), play = zeichenKnopf("spielen", "Anhören", () => abspielen(), "gross", "play");
  rec.dataset.erst = "";
  const klickKnopf = zeichenKnopf("metronom", "", () => { klick = !mitKlick(); zeigeKlick(); }, "", "klick"), tempoKnopf = zeichenKnopf("tempo", "", () => tempoDialog(), "", "tempo");
  const zeigeKlick = () => { klickKnopf.setze("metronom", mitKlick() ? "Klick an" : "Klick aus"); tempoKnopf.setze("tempo", `Tempo ${p.tempo}`); };
  s.inhalt.append(el("div", { class: "tn-band" }, spurBox, kopfLinie), el("div", { class: "tn-reihe tn-transport" }, rec, play, uhr, pegelBox),
    el("div", { class: "tn-reihe" }, zeichenKnopf("reihe", "Begleitung", () => begleitungWaehlen(), "", "begleitung"), klickKnopf, tempoKnopf, zeichenKnopf("mischen", "Mischen", () => mischen(), "", "mischen")));
  pegel = pegelBox.firstChild;
  let breite = 1;                                                      /* Sekunden, die die Leiste zeigt */
  function zeichne() {
    breite = Math.max(8, laenge(true));
    s.marken([["spuren", `${eigene().length} von ${hoechstens} Spuren`], mess.ms === null ? ["uhr", "Mikro noch nicht eingestellt"] : null].filter(Boolean));
    s.hilfe(["Pfeile", "wählen"], ["OK", "drücken, Spur bearbeiten"], ["PLAY", "anhören"], ["STOP", "zurück"]);
    spurBox.replaceChildren(...(p.spuren.length ? p.spuren.map((x, i) => {
      const welle = el("canvas", { width: 1000, height: 60 }), farbe = FARBEN[i % FARBEN.length];
      const k = el("div", { class: "tn-spur" + (x.stumm ? " stumm" : ""), style: `--spur: ${farbe}` }, el("div", { class: "tn-spurname" }, el("b", { text: x.name }),
        el("span", {}, zeichen(x.stumm ? "stumm" : "laut"), x.stumm ? "stumm" : `${Math.round(x.laut * 100)} %`, x.effekt !== "ohne" ? ` · ${EFFEKT_NAME[x.effekt]}` : "")),
        el("div", { class: "tn-welle" }, fehlt.has(x.id) ? el("span", { class: "leise", text: "Lädt gerade nicht" }) : welle));
      malen(welle, x, huellen.get(x.id), farbe);
      k.dataset.merk = "spur-" + x.id;
      return waehlbar(k, () => spurDialog(x));
    }) : [el("div", { class: "tn-leerband" }, el("b", { text: "Noch keine Spur" }), el("span", { text: "Drück auf „Aufnehmen“ und leg los. Mit einer Begleitung bleibst du leichter im Takt." }))]));
    zeigeKlick();
  }
  function malen(c, x, h, farbe) {
    if (!h) return;
    const g = c.getContext("2d"), ab = x.versatz_ms / 1000, px = c.width / breite, b = Math.max(1, x.sekunden / h.length * px * 0.7);
    for (let i = 0; i < h.length; i++) {
      const t = i / h.length * x.sekunden, drin = t >= x.von && t <= x.bis, hoch = Math.max(2, Math.min(1, h[i] * x.laut) * c.height);
      g.globalAlpha = drin ? 1 : 0.22;
      g.fillStyle = farbe;
      g.fillRect((ab + t) * px, (c.height - hoch) / 2, b, hoch);
    }
  }
  function laufe(sek) {
    if (zustand === "aufnahme" && sek < 0) { uhr.textContent = String(Math.max(1, Math.ceil(-sek * p.tempo / 60))); kopfLinie.hidden = true; return; }
    uhr.textContent = zustand === "aufnahme" ? `${dauer(sek)} von ${dauer(laeuftAb)}` : dauer(sek);
    const w = spurBox.querySelector(".tn-welle");
    if (!w) return;
    if (!zeiger) {
      const reihen = spurBox.children, letzte = reihen[reihen.length - 1];
      zeiger = { links: w.offsetLeft + w.parentElement.offsetLeft, breit: w.offsetWidth };
      kopfLinie.style.top = `${reihen[0].offsetTop - 6}px`;
      kopfLinie.style.height = `${letzte.offsetTop + letzte.offsetHeight - reihen[0].offsetTop + 12}px`;
    }
    kopfLinie.hidden = sek > breite;
    kopfLinie.style.transform = `translateX(${zeiger.links + zeiger.breit * Math.min(1, Math.max(0, sek) / breite)}px)`;
  }
  function ruhe() { zustand = "ruhe"; zeiger = null; kopfLinie.hidden = true; pegelBox.hidden = true; s.wurzel.classList.remove("nimmt"); rec.setze("aufnahme", "Aufnehmen"); play.setze("spielen", "Anhören"); uhr.textContent = dauer(laenge()); }

  /* ---------------------------------------- Anhören und aufnehmen */
  async function abspielen() {
    if (zustand === "spielt") { maschine.halt(); return; }
    if (zustand !== "ruhe") return;
    if (!laenge()) { st.api.hinweis("Es gibt noch nichts zum Anhören."); ton("fehler"); return; }
    zustand = "spielt"; zeiger = null; play.setze("stopp", "Stopp");
    await maschine.spiele({ bis: laenge() });
    if (st.gilt(ich)) ruhe();
  }
  async function aufnehmen() {
    if (zustand === "aufnahme") { maschine.halt(); return; }
    if (zustand === "spielt") { maschine.halt(); return; }
    if (zustand !== "ruhe") return;
    if (eigene().length >= hoechstens) {
      st.dialog({ titel: "Alle Spuren sind belegt", text: `Mehr als ${hoechstens} eigene Spuren schafft der Fernseher nicht. Misch dein Lied und nimm die fertige Fassung als Begleitung, dann sind alle Spuren wieder frei.`, knoepfe: [{ text: "Verstanden" }] });
      ton("fehler");
      return;
    }
    if (!name) { name = await was(); if (!name) return; }
    if (p.spuren.some((x) => !x.stumm) && await kopfhoererFragen(st.api)) {
      const weiter = await new Promise((f) => st.dialog({ titel: "Hast du Kopfhörer auf?", text: "Ohne Kopfhörer nimmt das Mikro die Musik aus dem Fernseher mit auf.", ab: () => f(false), knoepfe: [
        { text: "Kopfhörer sind auf", ok: () => { kopfhoererBestaetigt(); f(true); } }, { text: "Ohne, leise gestellt", ok: () => f(true) }] }));
      if (!weiter || !st.gilt(ich)) return;
    }
    if (mess.ms === null && p.spuren.length && !st.ohneMessung) {
      const weiter = await new Promise((f) => st.dialog({ titel: "Mikro kurz einstellen?", text: "Dann passen deine Spuren genau aufeinander. Es dauert zehn Sekunden.", ab: () => f(false), knoepfe: [
        { text: "Einstellen", ok: () => { f(false); st.oeffne(seiten.einmessen); } }, { text: "Später", ok: () => { st.ohneMessung = true; f(true); } }] }));
      if (!weiter || !st.gilt(ich)) return;
    }
    zustand = "wartet";
    if (!(await maschine.mikro())) { if (st.gilt(ich)) { ruhe(); st.dialog({ titel: "Kein Mikrofon gefunden", text: "Steck das USB-Mikrofon an und versuch es noch einmal.", knoepfe: [{ text: "Gut" }] }); ton("fehler"); } return; }
    if (!st.gilt(ich)) return;
    const b = begleitung();
    laeuftAb = b ? Math.min(p.grenzen.sekunden, b.bis + b.versatz_ms / 1000 + NACHLAUF_S) : p.grenzen.sekunden;
    zustand = "aufnahme"; breite = Math.max(breite, b ? laeuftAb : 30); zeiger = null;
    s.wurzel.classList.add("nimmt"); rec.setze("stopp", "Fertig"); pegelBox.hidden = false;
    s.hilfe(["OK", "Aufnahme beenden"], ["STOP", "Aufnahme beenden"]);
    const e = await maschine.spiele({ bis: laeuftAb, aufnehmen: true, tempo: p.tempo, einzaehlen: true, klick: mitKlick() });
    maschine.mikroZu();
    if (!e) return;
    if (st.gilt(ich)) ruhe();
    if (e.proben.length < RATE * 0.5) { if (st.gilt(ich)) { zeichne(); st.api.hinweis("Das war zu kurz. Die Aufnahme beginnt nach dem Einzählen."); } return; }
    await sichern({ sid: kennung("w"), proben: e.proben, titel: zaehle(name), art: "mikro", versatz: -(mess.ms || 0) });
  }
  const zaehle = (n) => { const da = new Set(p.spuren.map((x) => x.name)); let i = 1, t = n; while (da.has(t)) t = `${n} ${++i}`; return t; };
  const was = () => new Promise((f) => st.dialog({ titel: "Was nimmst du auf?", ab: () => f(""), knoepfe: ["Stimme", "Bass", "Gitarre", "Instrument"].map((t) => ({ text: t, ok: () => f(t) })) }));

  /** Spur speichern und einlegen. Die Kennung steht fest, deshalb darf ein zweiter Versuch nichts verdoppeln. */
  async function sichern(x) {
    zustand = "sichert";
    uhr.textContent = "Ich speichere …";
    try {
      p = await hochladen(`/api/projekte/spur?projekt=${p.id}&id=${x.sid}&name=${encodeURIComponent(x.titel)}&art=${x.art}&versatz_ms=${x.versatz}`, alsWav(x.proben));
    } catch (e) {
      protokoll("Mehrspur: speichern")(e);
      if (!st.gilt(ich)) return;
      ruhe(); zustand = "sichert";
      ton("fehler");
      st.dialog({ titel: "Noch nicht gespeichert", text: `${e.message} Deine Aufnahme ist noch da.`, ab: () => sichern(x), knoepfe: [{ text: "Noch mal speichern", ok: () => sichern(x) },
        { text: "Verwerfen", ok: () => st.dialog({ titel: "Aufnahme wirklich verwerfen?", wahl: 1, ab: () => sichern(x), knoepfe: [{ text: "Verwerfen", ok: () => { ruhe(); zeichne(); } }, { text: "Behalten und speichern", ok: () => sichern(x) }] }) }] });
      return;
    }
    if (!st.gilt(ich)) return;
    huellen.set(x.sid, huelle(x.proben));
    const neu = p.spuren.find((y) => y.id === x.sid);
    for (const alt of [...huellen.keys()]) if (!p.spuren.some((y) => y.id === alt)) { huellen.delete(alt); maschine.weg(alt); }
    maschine.lade(neu, x.proben);
    ruhe(); zeichne();
    ton("ok");
    ich.merk = x.art === "mikro" ? "play" : "rec";
    st.fokus(ich);
  }

  /* ---------------------------------------- Eine Spur bearbeiten */
  function spurDialog(x) {
    if (zustand !== "ruhe" && zustand !== "spielt") return;
    let uhrwerk = 0, offen = {};
    const setze = (was) => {
      Object.assign(x, was); Object.assign(offen, was); maschine.aendere(x.id, was); zeige();
      clearTimeout(uhrwerk); uhrwerk = setTimeout(spuele, 500);          /* nicht jeder Druck schreibt auf die Karte */
    };
    const spuele = async () => {
      clearTimeout(uhrwerk);
      if (!Object.keys(offen).length) return;
      const was = offen; offen = {};
      try { await st.api.sende("/api/projekte/spur-aendern", { projekt: p.id, id: x.id, ...was }); } catch (e) { st.fehler(e); }
    };
    const regler = (titel, wert, weniger, mehr) => { const b = el("b"); const k = (t, f) => { const n = zeichenKnopf("neu", t, () => { f(); ton("bewegen"); }); n.firstChild.remove(); return n; };
      return { b, wert, k: el("div", { class: "tn-regler" }, el("span", { text: titel }), k("−", weniger), b, k("+", mehr)) }; };
    const r = [
      regler("Lautstärke", () => `${Math.round(x.laut * 100)} %`, () => setze({ laut: klemme(+(x.laut - 0.1).toFixed(2), 0, 1.5) }), () => setze({ laut: klemme(+(x.laut + 0.1).toFixed(2), 0, 1.5) })),
      regler("Anfang", () => `${x.von.toFixed(1)} s`, () => setze({ von: klemme(+(x.von - 0.2).toFixed(2), 0, x.bis - 0.4) }), () => setze({ von: klemme(+(x.von + 0.2).toFixed(2), 0, Math.max(0, x.bis - 0.4)) })),
      regler("Ende", () => `${x.bis.toFixed(1)} s`, () => setze({ bis: klemme(+(x.bis - 0.2).toFixed(2), x.von + 0.4, x.sekunden) }), () => setze({ bis: klemme(+(x.bis + 0.2).toFixed(2), 0, x.sekunden) })),
      regler("Früher, später", () => `${x.versatz_ms > 0 ? "+" : ""}${Math.round(x.versatz_ms)} ms`, () => setze({ versatz_ms: klemme(x.versatz_ms - 10, -1000, 1000) }), () => setze({ versatz_ms: klemme(x.versatz_ms + 10, -1000, 1000) }))];
    const effekte = p.effekte.map((e) => { const k = zeichenKnopf("musik", EFFEKT_NAME[e], () => { setze({ effekt: e }); ton("ok"); }); k.firstChild.remove(); return k; });
    const stumm = zeichenKnopf("laut", "", () => { setze({ stumm: !x.stumm }); ton("ok"); });
    const zeige = () => { r.forEach((y) => { y.b.textContent = y.wert(); }); effekte.forEach((k, i) => k.classList.toggle("an", p.effekte[i] === x.effekt)); stumm.setze(x.stumm ? "stumm" : "laut", x.stumm ? "Stumm" : "Zu hören"); };
    zeige();
    const zu = async () => { await spuele(); if (st.gilt(ich)) { zeichne(); if (zustand === "ruhe") ruhe(); ich.merk = "spur-" + x.id; st.fokus(ich); } };
    const d = st.dialog({ titel: x.name, klasse: "tn-spurdialog", ab: zu,
      inhalt: el("div", { class: "tn-regler-gitter" }, ...r.map((y) => y.k), el("div", { class: "tn-reihe" }, el("span", { class: "tn-label", text: "Effekt" }), ...effekte)),
      knoepfe: [{ text: "Fertig", symbol: "haken", ok: zu }, { text: "Anhören", symbol: "spielen", bleibt: true, ok: () => abspielen() },
        { text: "Umbenennen", symbol: "text", ok: async () => { const n = await st.eingabe({ titel: "Name der Spur", start: x.name, max: 24, vorschlaege: ["Stimme", "Bass", "Gitarre", "Chor"] }); if (n) setze({ name: n }); zu(); } },
        { text: "Weglegen", symbol: "korb", ok: async () => { maschine.halt(); try { await spuele(); p = await st.api.sende("/api/projekte/ton-loeschen", { projekt: p.id, id: x.id }); maschine.weg(x.id); huellen.delete(x.id); st.api.hinweis("Die Spur liegt 30 Tage im Papierkorb."); } catch (e) { st.fehler(e); } if (st.gilt(ich)) { zeichne(); ich.merk = "rec"; st.fokus(ich); } } }] });
    d.knoten.querySelector(".tn-dialog-knoepfe").prepend(stumm);
    d.taste((t) => { if (PLAY.includes(t)) { abspielen(); return true; } return false; });
  }

  /* ---------------------------------------- Begleitung, Tempo */
  function tempoDialog() {
    if (zustand !== "ruhe") return;
    const b = el("b", { class: "tn-tempo", text: p.tempo });
    const um = (n) => () => { p.tempo = klemme(p.tempo + n, 40, 220); b.textContent = p.tempo; };
    const fertig = async () => { zeigeKlick(); try { await st.api.sende("/api/projekte/aendern", { id: p.id, tempo: p.tempo }); } catch (e) { st.fehler(e); } };
    st.dialog({ titel: "Tempo fürs Einzählen", inhalt: b, wahl: 2, ab: fertig, knoepfe: [{ text: "− 10", bleibt: true, ok: um(-10) }, { text: "− 1", bleibt: true, ok: um(-1) }, { text: "Fertig", ok: fertig }, { text: "+ 1", bleibt: true, ok: um(1) }, { text: "+ 10", bleibt: true, ok: um(10) }] });
  }
  async function begleitungWaehlen() {
    if (zustand !== "ruhe") return;
    let musik = [], band = [];
    try { [musik, band] = await Promise.all([st.api.hole("/api/meine-musik").then((d) => d.eintraege), st.api.hole("/api/band-songs").then((d) => (d.songs || []).filter((x) => !x.stufe))]); } catch (e) { st.fehler(e); return; }
    if (!st.gilt(ich)) return;
    const takte = musik.filter((x) => x.art === "takt"), lieder = musik.filter((x) => x.art === "song" && x.folge.length);
    const gruppe = (titel, liste) => () => st.dialog({ titel, klasse: "hoch", ab: begleitungWaehlen, knoepfe: liste });
    const ausTakten = (x, folge) => ({ text: x.titel, symbol: x.art === "takt" ? "raster" : "reihe", ok: () => rechne(x.titel, folge[0].tempo, async () => {
      const [lb, mq] = await Promise.all([import("./liedbastler.js"), import("../musik.js")]);
      return lb.folgeRechnen(folge, mq.musikQuelle(st.api, "lied-samples"), RATE, p.grenzen.sekunden);
    }) });
    const lang = (x) => Array(Math.max(1, Math.min(64, Math.floor(90 / ((x.spuren[0]?.schritte.length || 16) * 15 / x.tempo))))).fill(x);     /* ein Takt läuft als Schleife, gut 90 Sekunden */
    st.dialog({ titel: "Wozu spielst du?", klasse: "hoch", knoepfe: [
      takte.length ? { text: "Eigener Takt", symbol: "raster", ok: gruppe("Welcher Takt?", takte.slice(0, 12).map((x) => ausTakten(x, lang(x)))) } : null,
      lieder.length ? { text: "Dein Lied aus Takten", symbol: "reihe", ok: gruppe("Welches Lied?", lieder.slice(0, 12).map((x) => ausTakten(x, x.folge.map((t) => takte.find((y) => y.id === t)).filter(Boolean)))) } : null,
      band.length ? { text: "Band-Song", symbol: "band", ok: gruppe("Welcher Band-Song?", band.slice(0, 12).map((x) => ({ text: x.titel, symbol: "band", ok: () => rechne(x.titel, Math.round(x.tempo), () => ausDatei(x.url)) }))) } : null,
      p.mischungen.length ? { text: "Fertige Fassung von hier", symbol: "mischen", ok: gruppe("Welche Fassung?", [...p.mischungen].reverse().map((m) => ({ text: m.name, symbol: "mischen", ok: () => rechne(m.name, p.tempo, async () => ausWav(await (await fetch(m.url)).arrayBuffer()).slice()) }))) } : null,
      begleitung() ? { text: "Ohne Begleitung", symbol: "stumm", ok: async () => { const b = begleitung(); try { p = await st.api.sende("/api/projekte/ton-loeschen", { projekt: p.id, id: b.id }); maschine.weg(b.id); huellen.delete(b.id); zeichne(); ruhe(); } catch (e) { st.fehler(e); } } } : null,
      { text: takte.length || band.length || lieder.length || p.mischungen.length ? "Zurück" : "Nur mit Klick" }].filter(Boolean) });
  }
  async function ausDatei(url) {
    const a = await fetch(url);
    if (!a.ok) throw new Error("Der Song lädt gerade nicht.");
    const b = await new OfflineAudioContext(1, 1, RATE).decodeAudioData(await a.arrayBuffer()), n = Math.min(b.length, p.grenzen.sekunden * RATE), aus = new Int16Array(n), k = b.numberOfChannels;
    for (let c = 0; c < k; c++) { const x = b.getChannelData(c); for (let i = 0; i < n; i++) aus[i] += klemme(x[i], -1, 1) * 32767 / k; }
    return aus;
  }
  async function rechne(titel, tempo, tun) {
    zustand = "rechnet"; uhr.textContent = "Ich rechne …";
    try {
      const proben = await tun();
      if (!st.gilt(ich)) return;
      if (tempo && tempo !== p.tempo) p = await st.api.sende("/api/projekte/aendern", { id: p.id, tempo: klemme(tempo, 40, 220) });
      await sichern({ sid: kennung("w"), proben, titel: titel.slice(0, 24), art: "begleitung", versatz: 0 });
    } catch (e) { st.fehler(e); if (st.gilt(ich)) { ruhe(); zeichne(); } }
  }

  /* ---------------------------------------- Mischen */
  async function mischen() {
    if (zustand !== "ruhe") return;
    const spuren = p.spuren.filter((x) => !x.stumm && !fehlt.has(x.id));
    if (!spuren.length) { st.api.hinweis("Nimm erst etwas auf, dann kann ich mischen."); ton("fehler"); return; }
    if (p.mischungen.length >= p.grenzen.mischungen) { st.dialog({ titel: "Genug gemischt", text: `Ein Lied hat Platz für ${p.grenzen.mischungen} fertige Fassungen. Leg erst eine in den Papierkorb.`, knoepfe: [{ text: "Gut" }] }); return; }
    zustand = "mischt";
    const balken = el("i", { style: "transform:scaleX(0)" });
    let worker = null, gestoppt = false;
    const d = st.dialog({ titel: "Ich mische dein Lied", inhalt: el("div", { class: "tn-balken gross" }, balken), knoepfe: [{ text: "Abbrechen", ok: () => stopp() }], ab: () => stopp() });
    const stopp = () => { gestoppt = true; worker?.terminate(); st.neu(ich); };
    ich.ende = () => { gestoppt = true; worker?.terminate(); maschine.schliesse(); };
    p.spuren.forEach((x) => maschine.weg(x.id));                          /* der Worker holt sich die Spuren selbst, doppelt wäre zu viel für 1 GB */
    const mid = kennung("m");
    let wav;
    try {
      wav = await new Promise((ja, nein) => {
        worker = new Worker(new URL("./ton-mischen.js", import.meta.url), { type: "module" });
        worker.onmessage = ({ data }) => { if (data.stand !== undefined) balken.style.transform = `scaleX(${data.stand})`; else if (data.wav) ja(data.wav); else nein(new Error(data.fehler)); };
        worker.onerror = () => nein(new Error("Das Mischen hat nicht geklappt."));
        worker.postMessage({ spuren: spuren.map(({ url, laut, stumm, versatz_ms, von, bis, effekt, id: sid }) => ({ id: sid, url: new URL(url, location.href).href, laut, stumm, versatz_ms, von, bis, effekt })), rate: RATE, hoechstens: (p.grenzen.sekunden + 1) * RATE });
      });
    } catch (e) { if (!gestoppt && st.gilt(ich)) { st.fehler(e); st.neu(ich); } return; } finally { worker?.terminate(); worker = null; }
    const speichere = async () => {
      try { await hochladen(`/api/projekte/mischung?projekt=${p.id}&id=${mid}`, wav); } catch (e) {
        if (st.gilt(ich)) st.dialog({ titel: "Noch nicht gespeichert", text: e.message, ab: () => st.neu(ich), knoepfe: [{ text: "Noch mal speichern", ok: speichere }, { text: "Später mischen", ok: () => st.neu(ich) }] });
        return;
      }
      if (gestoppt || !st.gilt(ich)) return;
      d.zu(); ton("sieg");
      st.dialog({ titel: "Dein Lied ist gemischt", text: "Die fertige Fassung steht jetzt bei deinem Lied. Du kannst auch dazu singen.", ab: () => st.neu(ich), knoepfe: [{ text: "Zum Lied", ok: () => st.zurueckZu(seiten.projekt, { id: p.id }) }, { text: "Weiter aufnehmen", ok: () => st.neu(ich) }] });
    };
    await speichere();
  }

  const PLAY = ["MediaPlayPause", "MediaPlay", "MediaPause", "p", "P"];
  ich.taste = (t) => {
    if (zustand === "aufnahme") { if (["Enter", " ", "Escape", "Backspace", ...PLAY].includes(t)) maschine.halt(); return true; }
    if (["wartet", "sichert", "rechnet", "mischt"].includes(zustand)) return true;
    if (PLAY.includes(t)) { abspielen(); return true; }
    if (zustand === "spielt" && (t === "Escape" || t === "Backspace")) { maschine.halt(); return true; }
    return false;
  };
  ich.anhalten = () => maschine.halt();
  ruhe(); zeichne();
  st.fokus(ich);
}

/* ------------------------------------------------------------ Einmessen */
export async function einmessen(st, ich) {
  const m = await st.api.hole("/api/einmessung"), WO = { hdmi: "am Fernseher", klinke: "an der Klinke", kopfhoerer: "im Kopfhörer" };
  const s = st.baue(ich, { ort: "Aufnehmen", titel: "Mikro einstellen", klasse: "tn-messen", tasten: [["OK", "messen"], ["STOP", "zurück"]], marken: [["uhr", m.ms === null ? "Noch nicht gemessen" : `${Math.round(m.ms)} ms ${WO[m.ausgang]}`]] });
  if (!s) return;
  const text = el("p", { text: "Der Ton braucht einen Moment, bis er zu hören ist, und das Mikro noch einen. Der Fernseher misst das mit sechs kurzen Pieptönen und rückt deine Spuren dann genau zurecht." });
  const tipp = el("p", { class: "leise", text: `Halte das Mikro nah an den Lautsprecher${m.ausgang === "hdmi" ? " vom Fernseher" : " oder eine Kopfhörer-Muschel"} und sei kurz ganz leise. Gemessen wird je Ausgang, gerade ${WO[m.ausgang]}.` });
  const lichter = el("div", { class: "tn-lampen" }, ...Array.from({ length: 6 }, () => el("i")));
  let maschine = null, uhr = 0, misst = false;
  ich.ende = () => { clearInterval(uhr); maschine?.schliesse(); };
  const los = zeichenKnopf("uhr", "Messen", async () => {
    if (misst) return;
    misst = true;
    maschine = maschine || await bandmaschine();
    if (!st.gilt(ich)) { maschine.schliesse(); return; }
    if (!(await maschine.mikro())) { misst = false; text.textContent = "Ich finde kein Mikrofon. Steck es an und versuch es noch einmal."; ton("fehler"); return; }
    text.textContent = "Psst, ich messe …";
    const ab = performance.now();
    uhr = setInterval(() => [...lichter.children].forEach((l, i) => l.classList.toggle("an", performance.now() - ab > 400 + i * 1000)), 100);
    const e = await maschine.miss();
    clearInterval(uhr); misst = false;
    if (!st.gilt(ich)) return;
    maschine.mikroZu();
    if (!e || e.ms === null) { [...lichter.children].forEach((l) => l.classList.remove("an")); text.textContent = "Ich habe die Pieptöne nicht gut gehört. Mach den Ton lauter, halte das Mikro näher daran und miss noch einmal."; ton("fehler"); return; }
    try { await st.api.sende("/api/einmessung", { ausgang: m.ausgang, ms: Math.round(e.ms * 10) / 10 }); } catch (f) { st.fehler(f); return; }
    if (!st.gilt(ich)) return;
    s.marken([["haken", `${Math.round(e.ms)} ms ${WO[m.ausgang]}`]]);
    text.textContent = "Geschafft. Ab jetzt passen neue Spuren genau auf die alten.";
    ton("sieg"); los.setze("uhr", "Noch einmal");
  }, "gross");
  s.inhalt.append(el("div", { class: "tn-pult" }, lichter, el("div", { class: "tn-erklaerung" }, text, tipp), el("div", { class: "tn-reihe" }, los)));
  st.fokus(ich);
}
