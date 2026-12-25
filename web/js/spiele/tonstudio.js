/* FernsehFranzi 8.0.156 - Tonstudio: die drei neuen Bereiche des Lied-Bastlers.
 *
 * 🎼 Großes Lied: Takte (die 4/4-Bausteine aus „Takte“) hintereinander legen, verdoppeln, verschieben, austauschen -
 *    lückenlos abspielen und als großes Lied speichern.
 * 🎙 Aufnahmen: alle Mikro-Aufnahmen als Regal - anhören, beschriften (Name + Bild), mit ⭐ schützen, verschieben,
 *    sortieren und löschen; neue Aufnahmen 2, 5 oder 10 Sekunden lang.
 * 🔊 Soundboard: 12 große Felder - OK spielt sofort (noch mal OK = Stopp). Belegt mit Klängen, Aufnahmen,
 *    Archiv-Klängen der Eltern, Takten oder großen Liedern.
 * Alles mit Pfeilen + OK (Joypad A, Fernbedienung OK, Tastatur Enter); STOP/B geht eine Ebene zurück.
 */
import { el, sichtbarMachen } from "../gemeinsam.js";
import { ton } from "./kern.js";
import { namensTastatur } from "./huepfen-highscore.js";

export const MODI = [["takt", "🥁 Takt bauen"], ["lied", "🎼 Lied bauen"], ["aufnahmen", "🎙 Kurze Geräusche"], ["board", "🔊 Klang-Tasten"]];
const FARBEN = ["#ff7ab0", "#ffd34d", "#6fd3ff", "#8be08b", "#c79bff", "#ffa36b", "#7be0d0", "#ff8f8f"];
const farbe = (id) => FARBEN[(parseInt(String(id).slice(1), 10) || 0) % FARBEN.length];
const NAMEN_LIED = [["🎉 Party", "Party-Lied"], ["🌙 Schlaflied", "Schlaflied"], ["🦄 Zauber", "Zauberlied"], ["🎂 Geburtstag", "Geburtstagslied"]];
const NAMEN_AUF = [["😂 Lachen", "Lachen"], ["🗣️ Hallo", "Hallo"], ["🎵 Singen", "Mein Lied"], ["🐶 Tier", "Tiergeräusch"]];

/* ------------------------------------------------------------------ 🎼 Großes Lied */
export function liedAnsicht(ctx) {
  const wurzel = el("div", { class: "ts-lied" });
  let song = { id: "", name: "Mein Lied", folge: [] }, zeile = 0, i = 0, spieler = null, spieltTakt = -1;
  const KNOEPFE = [["spielen", "▶ Abspielen"], ["speichern", "💾 Speichern"], ["meine", "📂 Meine Lieder"], ["neu", "🧹 Neu"]];
  const takt = (id) => ctx.stand().lieder.find((l) => l.id === id);
  const stopp = () => { spieler?.stopp(); spieler = null; spieltTakt = -1; };

  function zeichne() {
    const leiste = el("div", { class: "ts-folge" },
      ...song.folge.map((id, n) => {
        const t = takt(id);
        return el("div", { class: "ts-takt" + (zeile === 0 && i === n ? " gewaehlt" : "") + (spieltTakt === n ? " spielt" : ""),
          style: `--farbe:${farbe(id)}`, "data-n": n }, el("b", { text: String(n + 1) }), el("span", { text: t ? t.name : "?" }));
      }),
      el("div", { class: "ts-takt plus" + (zeile === 0 && i === song.folge.length ? " gewaehlt" : ""), text: "＋ Takt" }));
    const sek = song.folge.reduce((s, id) => { const t = takt(id); return s + (t ? t.spuren[0].schritte.length * 15 / t.tempo : 0); }, 0);
    wurzel.replaceChildren(
      el("div", { class: "ts-titel", text: `„${song.name}“ · ${song.folge.length} ${song.folge.length === 1 ? "Takt" : "Takte"} · ${Math.round(sek)} Sekunden${song.id ? "" : " · noch nicht gespeichert"}` }),
      leiste,
      el("div", { class: "lb-knoepfe" }, ...KNOEPFE.map(([id, text], n) => el("button", { type: "button", tabindex: "-1",
        class: "knopf" + (zeile === 1 && i === n ? " gewaehlt" : ""), text: id === "spielen" && spieler ? "■ Stopp" : text,
        onclick: () => { zeile = 1; i = n; aktion(id); } }))));
    const g = wurzel.querySelector(".ts-takt.gewaehlt"); if (g) sichtbarMachen(g);
  }
  function abspielen(ab = 0, nur = false) {
    stopp();
    const takte = (nur ? [song.folge[ab]] : song.folge.slice(ab)).map(takt).filter(Boolean);
    if (!takte.length) { ctx.hilfe("Erst Takte dazulegen: ＋ Takt."); ton("fehler"); zeichne(); return; }
    spieler = ctx.folgeAbspielen(takte, (nr, tn) => {
      if (nr < 0) { stopp(); zeichne(); return; }
      if (nr === 0 && spieltTakt !== ab + tn) { spieltTakt = ab + tn; for (const e of wurzel.querySelectorAll(".ts-takt")) e.classList.toggle("spielt", +e.dataset.n === spieltTakt); }
      if (nr % 4 === 0) ctx.hops();
    }, false);
    zeichne();
  }
  function taktWaehlen(titel, fertig) {
    const alle = ctx.stand().lieder.slice().reverse();
    if (!alle.length) { ctx.hilfe("Noch keine Takte – bau erst unter 🥁 Takte einen und speichere ihn."); ton("fehler"); return; }
    ctx.liste(titel, [...alle.map((l) => ({ text: `🥁 ${l.name} · Tempo ${l.tempo}`, aktion: () => { ctx.zu(); fertig(l.id); } })),
      { text: "↩ Zurück", aktion: ctx.zu }]);
  }
  function taktMenue(n) {
    const t = takt(song.folge[n]);
    const schiebe = (d) => { const j = n + d; if (j < 0 || j >= song.folge.length) return; [song.folge[n], song.folge[j]] = [song.folge[j], song.folge[n]]; i = j; };
    ctx.liste(`Takt ${n + 1}: ${t ? t.name : "?"}`, [
      { text: "▶ Nur diesen anhören", aktion: () => { ctx.zu(); abspielen(n, true); } },
      { text: "▶ Ab hier abspielen", aktion: () => { ctx.zu(); abspielen(n); } },
      { text: "🔁 Noch mal dahinter", aktion: () => { if (song.folge.length < 64) song.folge.splice(n + 1, 0, song.folge[n]); i = n + 1; ctx.zu(); ton("ok"); } },
      { text: "⬅ Nach vorn", aktion: () => { schiebe(-1); ctx.zu(); } },
      { text: "➡ Nach hinten", aktion: () => { schiebe(1); ctx.zu(); } },
      { text: "🔄 Anderen Takt nehmen", aktion: () => taktWaehlen("Welcher Takt statt dessen?", (id) => { song.folge[n] = id; zeichne(); }) },
      { text: "🗑 Herausnehmen", aktion: () => { song.folge.splice(n, 1); i = Math.min(i, song.folge.length); ctx.zu(); ton("fehler"); } },
      { text: "↩ Zurück", aktion: ctx.zu }]);
  }
  async function speichern(name, id) {
    try {
      const r = await ctx.api.sende("/api/lieder/song", { id, name, folge: song.folge, projekt: ctx.api.projekt });
      song = JSON.parse(JSON.stringify(r.song)); await ctx.neuLaden();
      ctx.zu(); ton("sieg"); ctx.hilfe(`💾 „${song.name}“ ist gespeichert.`);
    } catch (e) { ctx.zu(); ctx.hilfe("⚠ " + e.message); ton("fehler"); }
  }
  function aktion(id) {
    if (id === "spielen") { if (spieler) { stopp(); zeichne(); } else abspielen(0); }
    else if (id === "speichern") {
      if (!song.folge.length) { ctx.hilfe("Erst Takte dazulegen: ＋ Takt."); ton("fehler"); return; }
      ctx.liste("Speichern", [...(song.id ? [{ text: `💾 „${song.name}“ überschreiben`, aktion: () => speichern(song.name, song.id) }] : []),
        { text: "✏️ Mit neuem Namen", aktion: () => ctx.tastatur({ titel: "Wie heißt dein Lied?", start: song.id ? "" : "", vorschlaege: NAMEN_LIED, max: 24,
          ok: (n) => speichern(n, "") }) },
        { text: "↩ Zurück", aktion: ctx.zu }]);
    }
    else if (id === "meine") {
      const alle = ctx.stand().songs.slice().reverse();
      if (!alle.length) { ctx.hilfe("Noch keine Lieder gespeichert."); ton("fehler"); return; }
      ctx.liste("Meine Lieder", [...alle.map((s) => ({ text: `🎼 ${s.name} · ${s.folge.length} ${s.folge.length === 1 ? "Takt" : "Takte"}`, aktion: () => ctx.liste(s.name, [
        { text: "📂 Öffnen", aktion: () => { stopp(); song = JSON.parse(JSON.stringify(s)); zeile = 0; i = 0; ctx.zu(); ctx.hilfe(`„${s.name}“ geöffnet – ▶ zum Anhören.`); } },
        { text: "🗑 Löschen", aktion: () => ctx.frage(`„${s.name}“ wirklich löschen?`, async () => {
          try { await ctx.api.sende("/api/lieder/song-loeschen", { id: s.id }); if (song.id === s.id) song.id = ""; await ctx.neuLaden(); ctx.hilfe("🗑 Gelöscht."); }
          catch (e) { ctx.hilfe("⚠ " + e.message); }
        }) },
        { text: "↩ Zurück", aktion: ctx.zu }]) })), { text: "↩ Zurück", aktion: ctx.zu }]);
    }
    else if (id === "neu") { stopp(); song = { id: "", name: "Mein Lied", folge: [] }; zeile = 0; i = 0; zeichne(); }
  }
  return {
    wurzel, zeichne,
    taste(t) {
      const n = zeile === 0 ? song.folge.length + 1 : KNOEPFE.length;
      if (t === "ArrowLeft") i = (i + n - 1) % n;
      else if (t === "ArrowRight") i = (i + 1) % n;
      else if (t === "ArrowUp") { if (zeile === 0) return "oben"; zeile = 0; i = Math.min(i, song.folge.length); }
      else if (t === "ArrowDown") { if (zeile === 1) return true; zeile = 1; i = 0; }
      else if (t === "Enter" || t === " ") {
        if (zeile === 1) { aktion(KNOEPFE[i][0]); return true; }
        if (i === song.folge.length) taktWaehlen("Welcher Takt kommt dazu?", (id) => { song.folge.push(id); i = song.folge.length; ton("ok"); zeichne(); });
        else taktMenue(i);
        return true;
      }
      else if (["MediaPlayPause", "MediaPlay", "MediaPause", "p"].includes(t)) { aktion("spielen"); return true; }
      else return false;
      ton("bewegen", { laut: 0.3 }); zeichne(); return true;
    },
    weg() { stopp(); },
  };
}

/* ------------------------------------------------------------------ 🎙 Aufnahmen */
export function aufnahmenAnsicht(ctx) {
  const wurzel = el("div", { class: "ts-auf" });
  let zeile = 0, i = 0;
  const KNOEPFE = [["neu", "🎙 Neue Aufnahme"], ["sortieren", "↕ Sortieren"], ["anhoeren", "▶ Alle anhören"]];
  const SPALTEN = 4;
  const liste = () => ctx.stand().aufnahmen || [];
  function zeichne() {
    const l = liste();
    wurzel.replaceChildren(
      el("div", { class: "ts-titel", text: l.length ? `${l.length} ${l.length === 1 ? "Aufnahme" : "Aufnahmen"}` + (l.some((a) => a.fest) ? " · ⭐ geschützt" : "") : "Noch keine Aufnahmen – nimm etwas auf!" }),
      el("div", { class: "ts-regal" }, ...l.map((a, n) => el("div", { class: "ts-karte" + (zeile === 0 && i === n ? " gewaehlt" : "") },
        el("div", { class: "ts-bild", text: a.bild || "🎙" }), el("div", { class: "ts-name", text: a.name }),
        el("div", { class: "ts-mehr", text: `${a.fest ? "⭐ " : ""}${a.sekunden ? a.sekunden + " s · " : ""}${String(a.zeit || "").slice(8, 10)}.${String(a.zeit || "").slice(5, 7)}.` })))),
      el("div", { class: "lb-knoepfe" }, ...KNOEPFE.map(([id, text], n) => el("button", { type: "button", tabindex: "-1",
        class: "knopf" + (zeile === 1 && i === n ? " gewaehlt" : ""), text, onclick: () => { zeile = 1; i = n; aktion(id); } }))));
    const g = wurzel.querySelector(".ts-karte.gewaehlt"); if (g) sichtbarMachen(g);
  }
  const anhoeren = (a) => ctx.klangLaden("auf:" + a.id).then(() => ctx.klangSpielen("auf:" + a.id));
  async function aendern(a, was) {
    try { await ctx.api.sende("/api/lieder/aufnahme-aendern", { id: a.id, ...was }); await ctx.neuLaden(); ton("ok"); }
    catch (e) { ctx.hilfe("⚠ " + e.message); ton("fehler"); }
  }
  async function ordnen(ids, neuI) {
    try { await ctx.api.sende("/api/lieder/aufnahmen-ordnen", { ids }); await ctx.neuLaden(); if (neuI !== undefined) i = neuI; zeichne(); }
    catch (e) { ctx.hilfe("⚠ " + e.message); }
  }
  function bildWaehlen(titel, fertig) {
    ctx.liste(titel, ctx.stand().bilder.map((b) => ({ text: b, aktion: () => { ctx.zu(); fertig(b); } })), 0, "ts-bilder");
  }
  function menue(n) {
    const a = liste()[n], ids = liste().map((x) => x.id);
    anhoeren(a);
    const schiebe = (d) => { const j = n + d; if (j < 0 || j >= ids.length) return; [ids[n], ids[j]] = [ids[j], ids[n]]; ctx.zu(); ordnen(ids, j); };
    ctx.liste(`${a.bild || "🎙"} ${a.name}`, [
      { text: "▶ Anhören", aktion: () => anhoeren(a), bleibt: true },
      { text: "✏️ Neuer Name", aktion: () => ctx.tastatur({ titel: "Wie heißt die Aufnahme?", start: a.name, vorschlaege: NAMEN_AUF, max: 24,
        ok: (name) => { ctx.zu(); aendern(a, { name }); } }) },
      { text: "🖼 Bild aussuchen", aktion: () => bildWaehlen("Welches Bild passt?", (bild) => aendern(a, { bild })) },
      { text: a.fest ? "🔓 Schutz wegnehmen" : "⭐ Schützen", aktion: () => { ctx.zu(); aendern(a, { fest: !a.fest }); } },
      { text: "⬅ Nach vorn", aktion: () => schiebe(-1) },
      { text: "➡ Nach hinten", aktion: () => schiebe(1) },
      { text: "🔊 Auf eine Klang-Taste", aktion: () => { ctx.zu(); ctx.aufsBoard("auf:" + a.id, a.bild || "🎙"); } },
      { text: "🗑 Löschen", aktion: () => ctx.frage(`„${a.name}“ wirklich löschen?${a.fest ? " Sie ist geschützt ⭐." : ""}`, async () => {
        try { await ctx.api.sende("/api/lieder/aufnahme-loeschen", { id: a.id }); await ctx.neuLaden(); i = Math.max(0, Math.min(i, liste().length - 1)); ctx.hilfe("🗑 Gelöscht."); }
        catch (e) { ctx.hilfe("⚠ " + e.message); }
      }) },
      { text: "↩ Zurück", aktion: ctx.zu }]);
  }
  function aktion(id) {
    if (id === "neu") {
      ctx.liste("Wie lang soll die Aufnahme sein?", [
        { text: "⏱ 2 Sekunden – ein Geräusch", aktion: () => neu(2) }, { text: "⏱ 5 Sekunden – ein Wort, ein Satz", aktion: () => neu(5) },
        { text: "⏱ 10 Sekunden – ein Stück Lied", aktion: () => neu(10) }, { text: "↩ Zurück", aktion: ctx.zu }]);
    }
    else if (id === "sortieren") {
      const l = liste().slice(), weiter = (s) => { ctx.zu(); ordnen(s.map((x) => x.id), 0); ctx.hilfe("↕ Sortiert."); };
      ctx.liste("Wie sortieren?", [
        { text: "🆕 Neueste zuerst", aktion: () => weiter(l.sort((a, b) => String(b.zeit).localeCompare(String(a.zeit)))) },
        { text: "📅 Älteste zuerst", aktion: () => weiter(l.sort((a, b) => String(a.zeit).localeCompare(String(b.zeit)))) },
        { text: "🔤 A bis Z", aktion: () => weiter(l.sort((a, b) => a.name.localeCompare(b.name, "de"))) },
        { text: "🖼 Nach Bild", aktion: () => weiter(l.sort((a, b) => ctx.stand().bilder.indexOf(a.bild) - ctx.stand().bilder.indexOf(b.bild))) },
        { text: "⭐ Geschützte zuerst", aktion: () => weiter(l.sort((a, b) => (b.fest ? 1 : 0) - (a.fest ? 1 : 0))) },
        { text: "↩ Zurück", aktion: ctx.zu }]);
    }
    else if (id === "anhoeren") {
      const l = liste(); let n = 0;
      if (!l.length) return;
      const naechste = async () => {
        if (n >= l.length || !wurzel.isConnected) return;
        i = n; zeile = 0; zeichne();
        const k = "auf:" + l[n].id, buf = await ctx.klangLaden(k);
        ctx.klangSpielen(k); n++;
        setTimeout(naechste, ((buf?.duration || 1) + 0.4) * 1000);
      };
      naechste();
    }
  }
  async function neu(sek) {
    ctx.zu();
    const a = await ctx.aufnehmen(sek);
    if (!a) return;
    i = liste().findIndex((x) => x.id === a.id); zeile = 0; zeichne();
    ctx.tastatur({ titel: "Gut gemacht! Wie heißt die Aufnahme?", vorschlaege: NAMEN_AUF, max: 24,
      ok: (name) => bildWaehlen("Welches Bild passt dazu?", (bild) => aendern(a, { name, bild })), abbruch: ctx.zu });
  }
  return {
    wurzel, zeichne,
    taste(t) {
      const n = liste().length;
      if (zeile === 0 && n) {
        if (t === "ArrowLeft") i = (i + n - 1) % n;
        else if (t === "ArrowRight") i = (i + 1) % n;
        else if (t === "ArrowUp") { if (i < SPALTEN) return "oben"; i -= SPALTEN; }
        else if (t === "ArrowDown") { if (i + SPALTEN < n) i += SPALTEN; else { zeile = 1; i = 0; } }
        else if (t === "Enter" || t === " ") { menue(i); return true; }
        else return false;
      } else {
        if (t === "ArrowLeft") i = (i + KNOEPFE.length - 1) % KNOEPFE.length;
        else if (t === "ArrowRight") i = (i + 1) % KNOEPFE.length;
        else if (t === "ArrowUp") { if (!n) return "oben"; zeile = 0; i = Math.max(0, n - 1); }
        else if (t === "ArrowDown") return true;
        else if (t === "Enter" || t === " ") { zeile = 1; aktion(KNOEPFE[i][0]); return true; }
        else return false;
      }
      ton("bewegen", { laut: 0.3 }); zeichne(); return true;
    },
    weg() {},
  };
}

/* ------------------------------------------------------------------ 🔊 Soundboard */
export function boardAnsicht(ctx) {
  const wurzel = el("div", { class: "ts-board" });
  let zeile = 0, i = 0, bearbeiten = false;
  const laeuft = new Map();                                     /* Feld → {stopp()} */
  const KNOEPFE = [["bearbeiten", "✏️ Tasten belegen"], ["stopp", "⏹ Alles still"]];
  const SPALTEN = 4;
  const felder = () => ctx.stand().soundboard || [];                /* v9: die eigene Tür zeichnet schon vor der Antwort */
  function zeichne() {
    wurzel.replaceChildren(
      el("div", { class: "ts-titel", text: bearbeiten ? "✏️ Feld wählen und OK – dann einen Klang aussuchen. Fertig: ✏️ noch mal drücken." : "OK spielt ab · noch mal OK = Stopp" }),
      el("div", { class: "ts-felder" + (bearbeiten ? " bearbeiten" : "") }, ...felder().map((f, n) => el("div", {
        class: "ts-feld" + (zeile === 0 && i === n ? " gewaehlt" : "") + (laeuft.has(n) ? " spielt" : "") + (f ? "" : " leer"),
        style: `--farbe:${FARBEN[n % FARBEN.length]}` },
        el("div", { class: "ts-bild", text: f ? f.bild : "＋" }), el("div", { class: "ts-name", text: f ? ctx.klangName(f.klang).replace(/^\S+\s/, "") : "leer" }),
        el("div", { class: "ts-nr", text: n < 10 ? String((n + 1) % 10) : "" })))),
      el("div", { class: "lb-knoepfe" }, ...KNOEPFE.map(([id, text], n) => el("button", { type: "button", tabindex: "-1",
        class: "knopf" + (zeile === 1 && i === n ? " gewaehlt" : "") + (id === "bearbeiten" && bearbeiten ? " an" : ""), text: id === "bearbeiten" && bearbeiten ? "✔ Fertig belegen" : text,
        onclick: () => { zeile = 1; i = n; aktion(id); } }))));
  }
  const markiere = () => wurzel.querySelectorAll(".ts-feld").forEach((e, n) => e.classList.toggle("spielt", laeuft.has(n)));
  async function spiele(n) {
    const f = felder()[n];
    if (!f) { belegen(n); return; }                            /* leeres Feld: gleich belegen */
    if (laeuft.has(n)) { laeuft.get(n).stopp(); laeuft.delete(n); markiere(); return; }
    const fertig = () => { laeuft.delete(n); markiere(); };
    if (f.klang.startsWith("lied:") || f.klang.startsWith("song:")) {
      const st = ctx.stand(), id = f.klang.slice(5);
      const takte = f.klang.startsWith("lied:") ? [st.lieder.find((l) => l.id === id)] : (st.songs.find((s) => s.id === id)?.folge || []).map((t) => st.lieder.find((l) => l.id === t));
      if (!takte.length || takte.some((t) => !t)) { ctx.hilfe("Diesen Takt gibt es nicht mehr – Feld neu belegen."); ton("fehler"); return; }
      const sp = ctx.folgeAbspielen(takte, (nr) => { if (nr < 0) fertig(); }, false);
      laeuft.set(n, sp);
    } else {
      const buf = await ctx.klangLaden(f.klang);
      const quelle = ctx.klangSpielen(f.klang);
      const uhr = setTimeout(fertig, ((buf?.duration || 0.5) + 0.05) * 1000);
      laeuft.set(n, { stopp() { clearTimeout(uhr); try { quelle?.stop(); } catch (_) { /* schon aus */ } } });
    }
    markiere();
  }
  async function speichern(neu) {
    try { await ctx.api.sende("/api/lieder/soundboard", { felder: neu }); await ctx.neuLaden(); ton("sieg"); }
    catch (e) { ctx.hilfe("⚠ " + e.message); ton("fehler"); }
  }
  function setze(n, klang, bild) { const neu = felder().slice(); neu[n] = klang ? { klang, bild } : null; speichern(neu); }
  function belegen(n) {
    const st = ctx.stand();
    const gruppe = (titel, eintraege) => () => ctx.liste(titel, [...eintraege, { text: "↩ Zurück", aktion: () => belegen(n) }]);
    const nimm = (k, bild) => ({ aktion: () => { ctx.zu(); setze(n, k, bild); } });
    const probe = (k) => () => ctx.klangLaden(k).then(() => ctx.klangSpielen(k));
    ctx.liste(`Feld ${n + 1}: Was soll erklingen?`, [
      { text: "🎙 Meine Geräusche", aktion: gruppe("Meine Aufnahmen", st.aufnahmen.map((a) => ({ text: `${a.bild || "🎙"} ${a.name}`, ...nimm("auf:" + a.id, a.bild || "🎙"), vorher: probe("auf:" + a.id) }))) },
      ...(st.archiv.length ? [{ text: "🎧 Klänge von Mama & Papa", aktion: gruppe("Klänge von Mama & Papa", st.archiv.map((k) => ({ text: `🎧 ${k.name}${k.kategorie ? " · " + k.kategorie : ""}`, ...nimm("arc:" + k.id, "🎧"), vorher: probe("arc:" + k.id) }))) }] : []),
      ...(st.samples ? [{ text: "📁 Samples", aktion: () => ctx.samplesZeigen("", (k) => { ctx.zu(); setze(n, k, "🥁"); }, () => belegen(n)) }] : []),   /* 8.0.185 */
      { text: "🥁 Eingebaute Klänge", aktion: gruppe("Eingebaute Klänge", Object.entries(ctx.eingebaut).map(([k, [b, name]]) => ({ text: `${b} ${name}`, ...nimm("ein:" + k, b), vorher: probe("ein:" + k) }))) },
      ...(st.lieder.length ? [{ text: "🥁 Meine Takte", aktion: gruppe("Meine Takte", st.lieder.slice().reverse().map((l) => ({ text: `🥁 ${l.name}`, ...nimm("lied:" + l.id, "🥁") }))) }] : []),
      ...(st.songs.length ? [{ text: "🎼 Meine Lieder aus Takten", aktion: gruppe("Meine Lieder", st.songs.slice().reverse().map((s) => ({ text: `🎼 ${s.name}`, ...nimm("song:" + s.id, "🎼") }))) }] : []),
      ...(felder()[n] ? [{ text: "🖼 Anderes Bild", aktion: () => ctx.liste("Welches Bild?", st.bilder.map((b) => ({ text: b, aktion: () => { ctx.zu(); setze(n, felder()[n].klang, b); } })), 0, "ts-bilder") },
        { text: "🧹 Taste leeren", aktion: () => { ctx.zu(); setze(n, null); } }] : []),
      { text: "↩ Zurück", aktion: ctx.zu }]);
  }
  function aktion(id) {
    if (id === "bearbeiten") { bearbeiten = !bearbeiten; if (!bearbeiten) zeile = 0; zeichne(); }
    else if (id === "stopp") { for (const s of laeuft.values()) s.stopp(); laeuft.clear(); markiere(); }
  }
  return {
    wurzel, zeichne,
    belegeMit(klang, bild) {                                    /* aus dem Aufnahmen-Regal: erstes freies Feld */
      const n = felder().findIndex((f) => !f);
      if (n < 0) { ctx.hilfe("Alle Klang-Tasten sind belegt. Mach erst eine leer."); ton("fehler"); return; }
      setze(n, klang, bild); ctx.hilfe(`🔊 Liegt jetzt auf Feld ${n + 1}.`);
    },
    taste(t) {
      const n = felder().length;
      if (/^[0-9]$/.test(t)) { spiele((+t + 9) % 10); return true; }   /* Tastatur: 1 … 0 = Feld 1 … 10 */
      if (zeile === 0) {
        if (t === "ArrowLeft") i = (i + n - 1) % n;
        else if (t === "ArrowRight") i = (i + 1) % n;
        else if (t === "ArrowUp") { if (i < SPALTEN) return "oben"; i -= SPALTEN; }
        else if (t === "ArrowDown") { if (i + SPALTEN < n) i += SPALTEN; else { zeile = 1; i = 0; } }
        else if (t === "Enter" || t === " ") { if (bearbeiten) belegen(i); else spiele(i); return true; }
        else return false;
      } else {
        if (t === "ArrowLeft" || t === "ArrowRight") i = (i + 1) % KNOEPFE.length;
        else if (t === "ArrowUp") { zeile = 0; i = n - SPALTEN; }
        else if (t === "ArrowDown") return true;
        else if (t === "Enter" || t === " ") { aktion(KNOEPFE[i][0]); return true; }
        else return false;
      }
      ton("bewegen", { laut: 0.2 }); zeichne(); return true;
    },
    weg() { for (const s of laeuft.values()) s.stopp(); laeuft.clear(); },
  };
}
