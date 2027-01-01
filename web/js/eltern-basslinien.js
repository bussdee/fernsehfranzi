/* FernsehFranzi 8.0.192 - Elternbereich → Bass-Abenteuer (8.0.194: eigener Menüeintrag) → Fortschritt und „🎼 Meine Songs“ (bis 8.0.198 „Eigene Linien“).
 * Eltern setzen eine Bass-Linie im Raster (vier Saiten × Schritte, Zahl = Bund) oder fügen eine Tabulatur als Text ein.
 * Gedacht für PC/Tablet im Querformat (das Raster scrollt waagerecht). Gespeichert nur auf dem Fernseher (bass_linien.json).
 */
import { hole, sende, el, anfrageKopf } from "./gemeinsam.js";
import { karte, hilfe, knopf, schalter, zeige, fehlerText } from "./eltern-helfer.js";
import { tabLesen, TAB_SAITEN } from "./spiele/bass-tab.js";

export function karteBassFortschritt() {
  const inhalt = el("div", { class: "eh-liste" }, el("p", { class: "eh-hilfe", text: "Lädt …" }));
  const datum = (t) => (t ? new Date(t).toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" }) : "noch nie");
  const ZEICHEN = { gelernt: "✅ gelernt", in_uebung: "🔸 übt noch", offen: "⚪ noch nicht" };
  hole("/api/eltern/bass-abenteuer").then((st) => {
    const geschafft = st.missionen.filter((m) => m.geschafft);
    const offen = st.missionen.find((m) => m.id === st.naechste.id);
    const geuebt = st.faehigkeiten.filter((f) => f.status !== "offen");
    /* Zeilen dürfen umbrechen - am Handy ist kein Platz für Name links und Wert rechts */
    const zeilePlus = (name, wert) => el("p", { class: "ba-eltern-zeile" }, el("strong", { text: name + ": " }), wert);
    const tb = st.tagebuch;
    inhalt.replaceChildren(
      zeilePlus("Letzte Übung", datum(st.zuletzt)),
      zeilePlus("Übungsserie", `${tb.serie} ${tb.serie === 1 ? "Tag" : "Tage"} · ${tb.gesamt_min} Minuten Bass insgesamt`),
      zeilePlus("Missionen", `${geschafft.length} von ${st.missionen.length} geschafft · ${st.punkte} Punkte`),
      zeilePlus("Als Nächstes", offen ? `${offen.titel}${st.naechste.grund === "wiederholen" ? " (Wiederholung)" : ""}` : "–"),
      zeilePlus("Mikro eingestellt", st.mikro ? datum(st.mikro.zeit) : "noch nicht – am Fernseher unter „Mikro einstellen“"),
      el("h4", { text: "Fähigkeiten" }),
      ...(geuebt.length ? geuebt.map((f) =>
        zeilePlus(f.name, `${ZEICHEN[f.status]} · ${f.treffer} von ${f.versuche} richtig, ${f.runden} ${f.runden === 1 ? "Runde" : "Runden"}`))
        : [el("p", { class: "eh-hilfe", text: "Noch keine Fähigkeit geübt." })]),
      geschafft.length ? el("p", { class: "eh-hilfe", text: "Geschafft: " + geschafft.map((m) => m.titel).join(" · ") }) : "");
  }).catch((e) => inhalt.replaceChildren(el("p", { class: "eh-hilfe", text: "⚠️ Fortschritt nicht abrufbar: " + fehlerText(e) })));
  return karte("🎸 Fortschritt im Bass-Abenteuer", inhalt,
    hilfe("Eine Fähigkeit gilt als gelernt nach mindestens 5 Treffern aus zwei Runden, wenn meistens richtig gespielt wurde. Die Zeit zählt ins Bass-Übungs-Tagebuch, nicht zur Spielzeit."));
}

const SCHRITTE_START = 16;
const SCHRITTE_MAX = 128;                                    /* 8.0.200 */
const TEILUNG_TEXT = [[1, "Viertel – 1 Schritt je Schlag"], [2, "Achtel – 2 Schritte je Schlag"], [4, "Sechzehntel – 4 Schritte je Schlag"]];

/** 8.0.200: Raster auf eine andere Teilung umrechnen; null, wenn dabei Töne verloren gingen. */
export function umrechnen(schritte, von, nach) {
  if (von === nach) return [...schritte];
  if (nach > von) {
    const f = nach / von, aus = [];
    for (const s of schritte) aus.push(s, ...Array(f - 1).fill(null));
    return aus;
  }
  const f = von / nach;
  if (schritte.some((s, i) => s && i % f)) return null;
  return schritte.filter((_, i) => i % f === 0);
}

/** 8.0.203: gröber machen und dabei Töne zwischen den Schlägen auf den nächsten Schritt runden.
 *  → { schritte, verschoben, weg } (weg = Töne, deren Platz schon belegt war) */
export function rundenAuf(schritte, von, nach) {
  const f = von / nach, aus = Array(Math.ceil(schritte.length / f)).fill(null);
  let verschoben = 0, weg = 0;
  schritte.forEach((s, i) => {
    if (!s) return;
    const j = Math.min(aus.length - 1, Math.round(i / f));
    if (i % f) verschoben++;
    if (aus[j]) { weg++; return; }
    aus[j] = s;
  });
  return { schritte: aus, verschoben, weg };
}

export function karteEigeneLinien() {
  const inhalt = el("div", { class: "eh-liste" }, el("p", { class: "eh-hilfe", text: "Lädt …" }));
  const k = karte("🎼 Meine Songs für Franzi",
    hilfe("Hier stellt ihr Bass-Linien aus Liedern ein, die Franzi lernen möchte. Am Fernseher stehen sie im Bass-Abenteuer unter „🎼 Meine Songs“: zum Anhören (Franzi spielt vor, geht auch ohne Mikro – gut zum Ausprobieren am PC) und zum Mitspielen mit Metronom und Noten-Bahn. Die Songs bleiben nur auf eurem Fernseher."),
    inhalt);
  async function liste() {
    let d;
    try { d = await hole("/api/eltern/bass-linien"); } catch (e) { inhalt.replaceChildren(el("p", { class: "eh-hinweis-warn", text: fehlerText(e) })); return; }
    inhalt.replaceChildren(
      ...d.linien.map((l) => el("div", { class: "eh-eintrag bl-eintrag" },
        el("span", { text: `🎼 ${l.titel} · ${l.tempo}/min · ${l.schritte.filter(Boolean).length} Töne` }),
        el("span", { class: "eh-reihe" },
          knopf("Bearbeiten", () => { editor(l); return Promise.resolve(); }, "leise", ""),
          knopf("Löschen", async () => {
            if (!confirm(`„${l.titel}“ löschen?`)) return;
            await sende("/api/eltern/bass-linie-loeschen", { id: l.id });
            liste();
          }, "gefahr leise", "Gelöscht ✔")))),
      d.linien.length ? "" : el("p", { class: "eh-hilfe", text: "Noch kein Song eingetragen." }),
      el("div", { class: "eh-reihe" }, knopf("＋ Neuer Song", () => { editor(null); return Promise.resolve(); }, "haupt", "")));
  }

  function editor(linie) {
    const schritte = linie ? linie.schritte.map((s) => (s ? [...s] : null)) : Array(SCHRITTE_START).fill(null);
    let teilung = linie?.teilung || 1;
    const taktLaenge = () => 4 * teilung;
    while (schritte.length % taktLaenge()) schritte.push(null);
    const teilungWahl = el("select", { class: "eh-breit" }, ...TEILUNG_TEXT.map(([w, t]) => el("option", { value: String(w), text: t })));
    teilungWahl.value = String(teilung);
    const name = el("input", { type: "text", maxlength: 40, value: linie?.titel || "", placeholder: "z. B. Lieblingslied – Strophe", class: "eh-breit" });
    const tempo = el("input", { type: "number", min: 40, max: 160, value: linie?.tempo || 80, class: "eh-zahl" });
    const raster = el("div", { class: "bl-raster" });
    const meldung = el("p", { class: "eh-hilfe" });
    function zeichne() {
      raster.replaceChildren(
        ...TAB_SAITEN.map((saite) => el("div", { class: "bl-zeile" }, el("b", { text: saite }),
          ...schritte.map((s, i) => {
            const f = el("input", { type: "text", inputmode: "numeric", maxlength: 2, class: "bl-feld" + (i % taktLaenge() === 0 ? " takt" : i % teilung === 0 ? " schlag" : "") + (s && s[0] === saite ? " voll" : ""),
              value: s && s[0] === saite ? String(s[1]) : "", title: `Schritt ${i + 1}, ${saite}-Saite` });
            f.addEventListener("change", () => {
              const v = f.value.trim();
              if (v === "") { if (schritte[i]?.[0] === saite) schritte[i] = null; }
              else if (/^[0-9]{1,2}$/.test(v) && +v <= 12) schritte[i] = [saite, +v];     /* ein Ton je Schritt */
              else { f.value = ""; meldung.textContent = "Bund 0 bis 12 (0 = leere Saite)."; return; }
              zeichne();
            });
            return f;
          }))),
        el("div", { class: "bl-zeile bl-nummern" }, el("b", { text: "" }),
          ...schritte.map((_, i) => el("span", { class: "bl-nr" + (i % taktLaenge() === 0 ? " takt" : i % teilung === 0 ? " schlag" : ""),
            text: i % taktLaenge() === 0 ? `T${i / taktLaenge() + 1}` : i % teilung === 0 ? String((i / teilung) % 4 + 1) : "·" }))));
    }
    zeichne();
    teilungWahl.addEventListener("change", () => {
      const neu = +teilungWahl.value;
      let r = umrechnen(schritte, teilung, neu), text = "";
      if (!r) {                                               /* 8.0.203: statt Abbruch auf den nächsten Schritt runden */
        const g = rundenAuf(schritte, teilung, neu);
        r = g.schritte;
        text = `${g.verschoben} ${g.verschoben === 1 ? "Ton lag" : "Töne lagen"} zwischen den Schritten und ${g.verschoben === 1 ? "ist" : "sind"} auf den nächsten gerückt`
          + (g.weg ? `, ${g.weg} fielen dabei weg (Platz schon belegt)` : "") + ". Bitte kurz im Raster prüfen.";
      }
      schritte.splice(0, schritte.length, ...r.slice(0, SCHRITTE_MAX));
      teilung = neu;
      while (schritte.length % taktLaenge()) schritte.push(null);
      meldung.textContent = text;
      zeichne();
    });
    const tabText = el("textarea", { rows: 6, class: "bl-tab", placeholder: "G|----------------|\nD|----------------|\nA|-------------5--|\nE|-0-0-0-------3--|" });
    const panel = el("div", { class: "bl-editor" },
      el("div", { class: "eh-feld" }, el("span", { text: "Name" }), name),
      el("div", { class: "eh-feld" }, el("span", { text: "Tempo (Schläge pro Minute – langsam anfangen, z. B. 60–80)" }), tempo),
      el("div", { class: "eh-feld" }, el("span", { text: "Teilung (wie fein das Raster ist)" }), teilungWahl),
      el("p", { class: "eh-hilfe", text: "Raster: je Saite die Bund-Zahl eintragen (0 = leere Saite), leer = Pause. Ein Ton je Schritt. „T1, T2 …“ = Takt (4 Schläge), die Zahlen darunter sind die Schläge – bei Achteln und Sechzehnteln liegen dazwischen die „·“-Schritte." }),
      raster,
      el("div", { class: "eh-reihe" },
        knopf("＋ 1 Takt", () => { if (schritte.length + taktLaenge() <= SCHRITTE_MAX) schritte.push(...Array(taktLaenge()).fill(null)); zeichne(); return Promise.resolve(); }, "leise", ""),
        knopf("− 1 Takt", () => { if (schritte.length > taktLaenge()) schritte.splice(-taktLaenge()); zeichne(); return Promise.resolve(); }, "leise", "")),
      el("details", { class: "bl-tab-box" }, el("summary", { text: "📋 Tabulatur einfügen" }),
        el("p", { class: "eh-hilfe", text: "Bass-Tabulatur als Text hier einfügen (Zeilen G| D| A| E|). Den Text kopiert ihr selbst, z. B. von einer Tab-Seite oder aus einem Liederbuch. Der Rhythmus kommt aus den Taktstrichen „|“: jeder Takt sind 4 Schläge, die Stelle im Takt wird auf Sechzehntel gerundet. Die Teilung wird so grob gewählt, wie es geht – oben lässt sie sich danach auch gröber stellen (Töne dazwischen rücken dann auf den nächsten Schritt)." }),
        tabText,
        el("div", { class: "eh-reihe" }, knopf("Übernehmen", () => {
          const r = tabLesen(tabText.value);
          if (!r.schritte.length) { meldung.textContent = r.hinweise.join(" "); return Promise.resolve(); }
          schritte.splice(0, schritte.length, ...r.schritte);
          teilung = r.teilung; teilungWahl.value = String(teilung);
          while (schritte.length % taktLaenge()) schritte.push(null);
          zeichne();
          meldung.textContent = `✔ ${r.schritte.filter(Boolean).length} Töne übernommen. ${r.hinweise.join(" ")}`;
          return Promise.resolve();
        }, "", ""))),
      meldung,
      el("div", { class: "eh-reihe" },
        knopf("💾 Speichern", async () => {
          const id = (await sende("/api/eltern/bass-linie", { linie: { id: linie?.id ?? null, titel: name.value, tempo: +tempo.value, teilung, schritte } })).id;
          linie = { ...(linie || {}), id };
          liste();
        }, "haupt", "Gespeichert ✔"),
        knopf("Schließen", () => { liste(); return Promise.resolve(); }, "leise", "")));
    inhalt.replaceChildren(panel);
    name.focus();
  }
  liste().catch((e) => zeige(fehlerText(e), true));
  return k;
}

/* ================================================================ 8.0.281: Band-Songs (echte Aufnahme für die Bass-Bühne) */
export function karteBandSongs() {
  const liste = el("div", { class: "eh-liste" });
  const neu = el("div", { class: "eh-liste" });
  let linien = [];
  const zahl = (wert, attr) => el("input", { type: "number", class: "eh-zahl", value: String(wert ?? ""), ...attr });
  const linienWahl = (gewaehlt) => el("select", {}, ...linien.map((l) => {
    const o = el("option", { value: l.id, text: `${l.titel} · ${l.takte} Takte` });
    if (l.id === gewaehlt) o.selected = true;
    return o;
  }));
  const zeileF = (text, feld) => el("label", { class: "eh-zeile eh-band-feld" }, el("span", { text }), feld);
  /* 8.0.285: Spaß-Fassung - ohne Sterne, außerhalb der Freischalt-Reihe */
  const spassFeld = (an) => { const c = el("input", { type: "checkbox", class: "eh-schalter eh-band-spass" }); c.checked = Boolean(an); return c; };
  const spassZeile = (feld) => el("label", { class: "eh-zeile eh-band-feld" }, el("span", { text: "🎉 Nur zum Spaß (ohne Sterne)" }), feld);
  /* 9.3: Ausschalten und Löschen stehen sichtbar auf der Karte; der Schalter an der Überschrift gilt für alle Fassungen des Songs */
  const schalten = (ids, an) => sende("/api/eltern/band-songs-schalten", { ids, an }).then(laden).catch((e) => zeige(fehlerText(e), true));
  const anSchalter = (songs, name) => {
    const c = schalter(songs.some((x) => !x.aus), (an) => schalten(songs.map((x) => x.id), an));
    c.setAttribute("aria-label", `„${name}“ am Fernseher zeigen`);
    return el("label", { class: "eh-band-an" }, el("small", { text: songs.some((x) => !x.aus) ? "an" : "aus" }), c);
  };
  function songKarte(s) {
    const titel = el("input", { type: "text", maxlength: 40, value: s.titel, class: "eh-breit" });
    const linie = linienWahl(s.linie);
    const tempo = zahl(s.tempo, { min: 40, max: 200, step: "0.01" });
    const start = zahl(s.start, { min: 0, max: 60, step: "0.001" });
    const einsaetze = el("input", { type: "text", value: s.einsaetze.join(", "), class: "eh-breit" });
    const spass = spassFeld(s.spass), leicht = spassFeld(s.leicht);
    const text = el("textarea", { class: "eh-breit eh-band-text", rows: 4, maxlength: 3000,
                                  placeholder: "Liedtext für Karaoke – je Einsatz eine Strophe, Strophen durch eine Leerzeile trennen" });
    text.value = s.text || "";                                                     /* 8.0.291 */
    /* 8.0.309: eingeklappt - Titel, was gespielt wird, Abspielen; die Einstellungen erst beim Aufklappen (18+ Songs bleiben übersichtlich) */
    const was = s.stufen?.length ? s.stufen.join(" · ") : `Linie: ${linien.find((l) => l.id === s.linie)?.titel || s.linie || "–"}`;
    return el("div", { class: "eh-eintrag spalte eh-band-song" + (s.spass ? " eh-band-spass" : "") + (s.aus ? " eh-band-aus" : "") },
      el("div", { class: "eh-band-kopf" },
        el("span", { class: "eh-band-marke", text: s.spass ? "🎉" : "🤘" }),
        el("span", { class: "eh-band-name" }, el("b", { text: s.titel }),
          el("small", { text: `${was} · ${Math.round(s.tempo)}/min${s.text ? " · 🎤 Text" : ""}${s.spass ? " · zum Spaß" : ""}${s.leicht ? " · 🌱 leicht" : ""}` })),
        el("span", { class: "eh-band-tun" }, anSchalter([s], s.titel),
          knopf("🗑️", () => (confirm(`„${s.titel}“ mit Aufnahme löschen? Das lässt sich nicht rückgängig machen.`) ? sende("/api/eltern/band-song-loeschen", { id: s.id }).then(laden) : Promise.resolve()),
            "leise gefahr eh-band-weg", ""))),
      el("audio", { controls: true, preload: "none", src: s.url }),
      el("details", { class: "eh-mehr eh-band-einst" }, el("summary", { text: "✏️ Einstellungen" }),
        zeileF("Titel", titel),
        s.stufen?.length ? zeileF("Bass-Linien (aus dem Paket)", el("span", { text: s.stufen.join(" · ") })) : zeileF("Bass-Linie", linie),   /* 8.1 */
        zeileF("Tempo (Schläge/min)", tempo),
        zeileF("Takt 0 beginnt bei (Sekunden)", start), zeileF("Linie setzt ein in Takt", einsaetze), spassZeile(spass),
        el("label", { class: "eh-zeile eh-band-feld" }, el("span", { text: "🌱 Leichter Song (steht vorn, eigene Freischalt-Reihe)" }), leicht),
        el("details", { class: "eh-mehr", open: false }, el("summary", { text: s.text ? "🎤 Liedtext (Karaoke)" : "🎤 Liedtext für Karaoke hinzufügen" }), text),
        el("div", { class: "eh-reihe eng" },
          knopf("Speichern", () => sende("/api/eltern/band-song-aendern", { id: s.id, titel: titel.value, linie: s.stufen?.length ? "" : linie.value, tempo: tempo.value,
            start: start.value, einsaetze: einsaetze.value, spass: spass.checked, leicht: leicht.checked, text: text.value }).then(laden), "haupt", "Gespeichert ✔"))));
  }
  function formular() {
    const datei = el("input", { type: "file", accept: "audio/*,.ogg,.opus,.flac,.mp3,.wav,.webm,.zip" });
    const titel = el("input", { type: "text", maxlength: 40, placeholder: "Titel, z. B. Weihnachts-Rock", class: "eh-breit" });
    const linie = linienWahl("");
    const tempo = zahl("", { min: 40, max: 200, step: "0.01", placeholder: "z. B. 90" });
    const start = zahl("0", { min: 0, max: 60, step: "0.001" });
    const einsaetze = el("input", { type: "text", placeholder: "z. B. 4, 20, 36", class: "eh-breit" });
    const spass = spassFeld(false);
    const stand = el("p", { class: "eh-hilfe" });
    linie.addEventListener("change", () => { const l = linien.find((x) => x.id === linie.value); if (l && !tempo.value) tempo.value = l.tempo; });
    const hoch = knopf("⬆️ Hochladen", async () => {
      const f = datei.files[0];
      if (!f) throw new Error("Bitte erst eine Aufnahme (oder ein Band-Song-Paket als ZIP) wählen.");
      if (f.size > 40 * 1024 * 1024) throw new Error("Die Datei ist zu groß (höchstens 40 MB) – als OGG oder MP3 ist sie viel kleiner.");
      const paket = f.name.toLowerCase().endsWith(".zip");          /* Paket: Angaben kommen aus song.json */
      const q = new URLSearchParams(paket ? {} : { titel: titel.value, linie: linie.value, tempo: tempo.value, start: start.value, einsaetze: einsaetze.value,
                                                      spass: spass.checked ? "1" : "" });
      stand.textContent = `⏳ „${f.name}“ wird hochgeladen …`;
      const antwort = await fetch("/api/eltern/band-song?" + q, { method: "POST", body: f, headers: { ...anfrageKopf(false), "Content-Type": "application/octet-stream" } });
      const d = await antwort.json();
      if (!antwort.ok) { stand.textContent = ""; throw new Error(d.fehler || "Hochladen ging nicht."); }
      stand.textContent = (d.songs || [d.song]).length > 1 ? `✔ ${d.songs.length} Songs sind auf der Bühne: ${d.songs.map((x) => x.titel).join(", ")}.`
        : `✔ „${d.song.titel}“ ist auf der Bühne.`;
      await laden();
    }, "haupt", "");
    return el("div", { class: "eh-eintrag spalte" },
      el("b", { text: "➕ Neuer Band-Song" }),
      zeileF("Aufnahme oder Paket (ZIP)", datei), zeileF("Titel", titel), zeileF("Bass-Linie aus „Meine Songs“", linie),
      zeileF("Tempo (Schläge/min)", tempo), zeileF("Takt 0 beginnt bei (Sekunden)", start), zeileF("Linie setzt ein in Takt", einsaetze),
      spassZeile(spass), el("div", { class: "eh-reihe" }, hoch), stand);
  }
  /* 8.0.309: nach Song gruppiert (gruppe, sonst dieselbe Linie) - Hauptfassung zuerst, Spaß-Fassungen darunter */
  const ueberblick = el("p", { class: "eh-app-stand" });
  async function laden() {
    try {
      const d = await hole("/api/eltern/band-songs");
      linien = d.linien;
      const familien = new Map();
      for (const s of d.songs) {
        const f = s.gruppe || s.linie || s.id;
        if (!familien.has(f)) familien.set(f, []);
        familien.get(f).push(s);
      }
      const gruppen = [...familien.values()].map((alle) => {
        const erster = alle.find((x) => !x.spass) || alle[0];
        const name = erster.gruppe || erster.titel.replace(/\s*\([^()]*\)\s*$/, "") || erster.titel;
        const normal = alle.filter((x) => !x.spass), extra = alle.filter((x) => x.spass);
        return el("div", { class: "eh-band-familie" },
          el("div", { class: "eh-band-kopf" }, el("h4", { class: "eh-hs-gruppe", text: name }), alle.length > 1 ? anSchalter(alle, `${name}, alle Fassungen`) : null),
          ...normal.map(songKarte),
          ...(extra.length ? [el("details", { class: "eh-mehr eh-band-extra" },
            el("summary", { text: `🎉 ${extra.length} Spaß-Fassung${extra.length > 1 ? "en" : ""}: ${extra.map((x) => x.titel.match(/\(([^()]+)\)\s*$/)?.[1] || x.titel).join(", ")}` }),
            ...extra.map(songKarte))] : []));
      });
      const spass = d.songs.filter((x) => x.spass).length;
      ueberblick.textContent = d.songs.length ? `${familien.size === 1 ? "1 Song" : familien.size + " Songs"} · ${d.songs.length === 1 ? "1 Aufnahme" : d.songs.length + " Aufnahmen"}${spass ? ` (davon ${spass} zum Spaß)` : ""} · Platz für ${Math.max(0, 60 - d.songs.length)} weitere` + (d.songs.some((x) => x.aus) ? ` · ${d.songs.filter((x) => x.aus).length} ausgeschaltet` : "") : "";
      liste.replaceChildren(...(d.songs.length ? gruppen : [el("p", { class: "eh-app-stand", text: "Noch kein Band-Song." })]));
      neu.replaceChildren(el("details", { class: "eh-mehr eh-band-neu", open: !d.songs.length }, el("summary", { text: "➕ Neuen Band-Song oder Paket (ZIP) hochladen" }), formular()));
    } catch (e) { liste.replaceChildren(el("p", { text: "⚠️ " + fehlerText(e) })); }
  }
  laden();
  return karte("🤘 Band-Songs mit echter Aufnahme",
    hilfe("Auf der Bass-Bühne spielt dann eine echte Aufnahme (z. B. ein selbst gemachter Song), und euer Kind spielt die Bass-Linie mit. " +
          "Die Linie kommt aus „Meine Songs“ (auch die Kinderlieder). Tempo, Beginn von Takt 0 und die Takte, in denen die Linie einsetzt, " +
          "müssen zur Aufnahme passen – sonst laufen Noten und Musik auseinander. Ein Band-Song-Paket (ZIP mit song.json) bringt alles schon mit. " +
          "Am Fernseher wird die Aufnahme unten herum leiser gefiltert, damit das Mikrofon den Bass eures Kindes hört. Am besten OGG oder MP3 (klein). " +
          "Der Schalter zeigt einen Song am Fernseher oder lässt ihn weg, der Mülleimer löscht ihn samt Aufnahme. " +
          "Freischalten: Der erste Band-Song ist frei, jeder weitere ab ⭐⭐ beim Song davor (Reihenfolge wie hier). 🌱 Leichte Songs haben ihre eigene Reihe. " +
          "🎉 Spaß-Fassungen (z. B. andere Stilrichtungen) laufen ohne Sterne und Wertung und sind frei, sobald euer Kind den " +
          "normalen Song mit derselben Linie kann (⭐⭐). In Franzis Liederbox kommen Band-Songs erst nach allen Routine-Liedern dazu, einer nach dem anderen."),
    ueberblick, liste, neu);
}
