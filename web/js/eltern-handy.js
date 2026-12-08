/* FernsehFranzi 3.3 - Eltern-Seite im Heimnetz (Handy/PC), neu aufgebaut.
 *
 * 4.5: Leiste unten nur noch Heute · Menü · Statistik. Das Menü zeigt große Kacheln in Gruppen (5.0: fünf); jede Kachel öffnet
 *      einen Bereich zu genau einem Thema (mit „‹ Menü“ und einem Satz, worum es geht). Die Zurück-Taste des Handys geht
 *      zurück. Die Einstellungskarten sind dieselben wie vorher, nur sortiert.
 * - früher: Leiste unten: Heute · Regeln · Apps · Bass · Mehr (je eine Seite statt einer langen Liste)
 * - echte Eingabefelder (Uhrzeit, Wochentage zum Antippen, Datum) statt "a | b | c"-Textzeilen
 * - speichert von selbst (kurz nach der Eingabe) und zeigt „Gespeichert ✔“; Fehler stehen am Feld
 * Die PIN prüft der Server; alle Änderungen gehen über dieselben /api/eltern/...-Aufrufe wie bisher.
 */
import { hole, sende, el, setzeElternToken, leseElternToken, BEREICHE, bereichVon,
         franzi as franziFigur, FRANZI_STIMMUNGEN, FRANZI_FARBEN_LISTE, FRANZI_KLEIDUNG, anfrageKopf } from "./gemeinsam.js";

const GUTSCHEIN_ART = { normal: "🎟️ Spielzeit", bildschirm: "📺 Bildschirmzeit", besonders: "⭐ besonders",          /* 8.0.4 */
                        nachrichten: "💬 Nachrichten", vip: "💎 VIP-Freunde" };                                       /* 8.0.18 */
const TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const SYMBOL_WAHL = [["film", "🎬 Film"], ["musik", "🎵 Musik"], ["lernen", "🎓 Lernen"], ["buch", "📚 Buch"],
                     ["haus", "🏠 Haus"], ["spiel", "🕹️ Spiel"], ["stern", "⭐ Stern"], ["web", "🌐 Internet"],
                     ["malen", "🎨 Malen"], ["tier", "🐾 Tiere"], ["ball", "⚽ Sport"], ["mond", "🌙 Mond"], ["video", "▶️ Video"]];
/* 4.6: Wovon geht die Zeit ab? Bildschirmzeit · Gaming-Zeit (Teil der Bildschirmzeit) · nur ein eigenes Limit · kein Limit.
 * Optional zusätzlich „höchstens X min“ je App. Sperrzeiten gelten für alle Apps. */
const ZEIT_WAHL = [["zaehlt", "Bildschirmzeit"], ["gaming", "Gaming-Zeit"], ["internet", "Internet-Zeit"], ["multimedia", "Multimedia-Zeit"],
                   ["limit", "Nur eigenes Limit"], ["frei", "Kein Limit"]];      /* 8.0.10: Internet und Multimedia */
const ZEIT_KURZ = { zaehlt: "Bildschirmzeit", gaming: "Gaming-Zeit", internet: "Internet-Zeit", multimedia: "Multimedia-Zeit", limit: "eigenes Limit", frei: "kein Limit" };
const ZEIT_ERKLAERT = {
  zaehlt: "Zieht von der Bildschirmzeit ab (Zeit → Spielzeit & Sperrzeiten).",
  gaming: "Zieht von der Bildschirmzeit UND von der Gaming-Zeit ab – Spiele sind ein Teil der Bildschirmzeit.",
  internet: "Zieht von der Bildschirmzeit UND von der Internet-Zeit ab (z. B. Kinder-Browser, Webseiten).",
  multimedia: "Zieht von der Bildschirmzeit UND von der Multimedia-Zeit ab (Filme, YouTube, Plex …).",
  limit: "Kostet keine Bildschirmzeit, hat aber eine eigene Höchstgrenze am Tag (unten eintragen).",
  frei: "Kostet keine Zeit – nur die Sperrzeiten gelten.",
};
const hatLimit = (app) => { const l = app.limit_min; return typeof l === "number" ? l > 0 : Boolean(l && (l.schultag || l.frei)); };
const zeitart = (app) => (["zaehlt", "gaming", "internet", "multimedia"].includes(app.zeit) ? app.zeit : hatLimit(app) ? "limit" : "frei");
const BUNDESLAND_HINWEIS = "Die Ferien stammen aus den amtlichen Tabellen der Kultusministerkonferenz und kommen mit den Updates – abgefragt wird kein fremder Dienst.";
const TYP_NAME = { web: "Webseite", hoerbuch: "Hörbücher", konsole: "Retro-Spiele", desktop: "Programm", youtube: "YouTube", video: "Videos" };
/* Symbole für eigene Sticker - nur solche, die die Emoji-Schrift am Fernseher sicher hat (sie steht in dieser Datei) */
const STICKER_SYMBOLE = ["🦄", "🌟", "🏆", "🥇", "💎", "👑", "🚀", "🌈", "🎉", "💖", "🧹", "🛏️", "🦷", "🍎", "🥦", "📚",
                         "✏️", "🎹", "🎤", "🐶", "🐱", "🦋", "🌻", "⚽", "🚲", "🏊", "🧩", "🎨", "🌙", "☀️"];
/* 6.0: Reiter unten statt Menü - jeder Reiter zeigt seine Bereiche als kurze Zeilen, ein Tipp klappt einen auf.
 * 6.9.38: sechs Reiter (Heute · Regeln · Apps · Franzi · Aussehen · Mehr). „Apps“ ist eine eigene Seite: Übersicht nach
 * Bereichen der Startseite, je App eine Detailseite mit allem, was zu ihr gehört (#apps/<id>). */
/* 8.0.8: „Mein Tag“ und „Statistik“ sind eigene Reiter (vorher in Franzi bzw. versteckt unter Heute) */
/* 8.0.21: aufgeräumt - neun Kategorien (Familie eigene Kategorie, „Mehr“ heißt „Gerät & Hilfe“). Am PC links mit
   einklappbaren Unterpunkten, am Handy unten nur die fünf häufigsten + „📂 Menü“ (alle Kategorien, einklappbar). */
const LEISTE = [["heute", "🏠", "Heute"], ["regeln", "⏰", "Regeln"], ["apps", "🧩", "Apps"], ["meintag", "📋", "Mein Tag"],
                ["franzi", "⭐", "Franzi"], ["familie", "💬", "Familie"], ["statistik", "📊", "Statistik"], ["huepfen", "🦘", "Franzi hüpft"], ["aussehen", "🎨", "Aussehen"],
                ["mehr", "⚙️", "Gerät & Hilfe"]];
const HANDY_LEISTE = ["heute", "regeln", "apps", "meintag"];
const REITER = {
  regeln: { titel: "Zeit und Regeln", bereiche: ["zeit", "abend", "erinnerungen", "internet"] },
  meintag: { titel: "Mein Tag", bereiche: ["motivation", "meintag", "mt_zeiten", "aufgaben", "ranzen", "lesen", "sterne"] },   /* 8.0.65 */
  franzi: { titel: "Franzi", bereiche: ["franzi", "shop", "franzitest"] },   /* 8.0.59: Franzi testen gehört hierher */
  familie: { titel: "Familie und Nachrichten", bereiche: ["telegram", "bilder"] },
  huepfen: { titel: "Franzi hüpft", bereiche: ["huepfen_level", "huepfen_sets", "huepfen"] },   /* 8.0.120: eigener Reiter (Level testen war unter Aussehen versteckt) */
  aussehen: { titel: "Aussehen", bereiche: ["design", "bildplaetze"] },
  mehr: { titel: "Gerät, Klang, Ordner und Hilfe", bereiche: ["geraet", "klaenge", "ordner", "testen", "hilfe"] },   /* 8.0.60: Klänge hierher */
};
/* Lesezeichen von früher führen weiter (auch die Reiter und Bereiche bis 6.9.37) */
const ALTE_SEITEN = { menue: "regeln", mehr_alt: "mehr", technik: "mehr", familie: "mehr", inhalte: "apps",
                      bass: "apps/spiel-bass", musik: "apps/spiel-bass", youtube: "apps/youtube", spiele: "apps",
                      wetter: "apps/spiel-wetter", schule: "apps/spiel-schule", kinderwelten: "apps/spiel-kinderwelten" };
/* 8.0.33: Bereiche nur für „Erweiterte Einstellungen“ (Gerät → 🛠️) - für den normalen Alltag nicht nötig */
const ERWEITERT = new Set(["bildplaetze", "testen", "franzitest"]);   /* 8.0.43: Franzi-Testumgebung */      /* 8.0.42: Test-Seite */
const reiterVon = (bereich) => Object.keys(REITER).find((r) => REITER[r].bereiche.includes(bereich));

export function elternHandy(wurzel) {
  let d = null;                     /* Daten vom Server (wird beim Speichern mitgeändert) */
  /* Adresse: #reiter oder #reiter/bereich (aufgeklappt); ein einzelner Bereichsname führt in seinen Reiter */
  function ausAdresse() {
    const s = decodeURIComponent((location.hash || "#heute").slice(1)) || "heute";
    let [r, b] = s.split("/");
    if (r === "menue") return { r, b: null };                        /* 8.0.21: Handy-Menü */
    if (!LEISTE.some(([id]) => id === r)) {
      const ziel = (b && ALTE_SEITEN[b]) || ALTE_SEITEN[r];
      if (ziel) [r, b] = ziel.split("/");
      else { b = r; r = reiterVon(r) || "heute"; }
    } else if (b && REITER[r] && !REITER[r].bereiche.includes(b) && reiterVon(b)) r = reiterVon(b);   /* z. B. #regeln/franzi */
    return { r, b: b || null };
  }
  let { r: seite, b: offen } = ausAdresse();
  const vonAdresse = () => { if (d) { ({ r: seite, b: offen } = ausAdresse()); zeichne(); } };
  window.addEventListener("popstate", vonAdresse);   /* Zurück-Taste des Handys */
  window.addEventListener("hashchange", vonAdresse);
  function geheZu(ziel, bereich = null) {
    seite = ziel; offen = bereich;
    history.pushState(null, "", "#" + ziel + (bereich ? "/" + bereich : ""));
    zeichne();
    scrollTo(0, 0);
  }

  /* ---------------------------------------------------------------- Rückmeldung */
  const meldung = el("div", { class: "eh-meldung", role: "status" });
  let meldungTimer = 0;
  function zeige(text, fehler = false) {
    meldung.textContent = text;
    meldung.className = "eh-meldung zeigen" + (fehler ? " fehler" : "");
    clearTimeout(meldungTimer);
    meldungTimer = setTimeout(() => { meldung.className = "eh-meldung"; }, fehler ? 7000 : 1800);
  }
  const fehlerText = (e) => e.message + (e.daten?.details ? ": " + e.daten.details.join(" · ") : "");

  /* Speichern mit kurzer Verzögerung (beim Tippen nicht bei jedem Buchstaben) */
  const wartend = new Map();
  function speichere(schluessel, tun, { sofort = false, feld = null } = {}) {
    clearTimeout(wartend.get(schluessel));
    wartend.set(schluessel, setTimeout(async () => {
      wartend.delete(schluessel);
      try {
        await tun();
        feld?.classList.remove("eh-falsch");
        zeige("Gespeichert ✔");
      } catch (e) {
        feld?.classList.add("eh-falsch");
        zeige(fehlerText(e), true);
      }
    }, sofort ? 0 : 700));
  }
  const erweitert = () => Boolean(d.einstellungen.eltern_ansicht?.erweitert);
  const sichtbar = (r) => (REITER[r]?.bereiche || []).filter((b) => erweitert() || !ERWEITERT.has(b));
  const nurErweitert = (x) => (erweitert() ? x : null);
  const einstellung = (feld, wert, opt) => speichere("e:" + feld, () => sende("/api/eltern/einstellungen", { einstellungen: { [feld]: wert } }), opt);
  const familie = (opt) => speichere("familie", () => sende("/api/eltern/einstellungen", { einstellungen: { familie: d.familie } }), opt);
  const regeln = (opt) => speichere("zeit", () => sende("/api/eltern/einstellungen", { einstellungen: { zeit: d.regeln } }), opt);
  const apps = (opt) => speichere("apps", () => sende("/api/eltern/apps", { apps: d.apps }), opt);

  async function aktion(knopf, tun, danach = "Erledigt ✔") {
    knopf.disabled = true;
    try { await tun(); if (danach) zeige(danach); } catch (e) { zeige(fehlerText(e), true); } finally { knopf.disabled = false; }
  }

  /* ---------------------------------------------------------------- Bausteine */
  const knopf = (text, tun, art = "", danach) => {
    const k = el("button", { class: "eh-knopf " + art, type: "button", text });
    k.addEventListener("click", () => aktion(k, tun, danach));
    return k;
  };
  /* 8.0.2: Erklärtexte (hilfe) stehen nicht mehr überall im Weg - eine Karte sammelt sie hinter „ⓘ“ in ihrem Kopf */
  const karte = (titel, ...inhalt) => {
    const teile = inhalt.flat().filter(Boolean);
    const texte = teile.filter((x) => x?.classList?.contains("eh-hilfe-block"));
    const rest = teile.filter((x) => !texte.includes(x));
    const info = texte.length ? el("details", { class: "eh-info" }, el("summary", { title: "Erklärung", text: "ⓘ" }),
      ...texte.map((t) => el("p", { class: "eh-hilfe", text: t.textContent }))) : null;
    return el("section", { class: "eh-karte" }, titel || info ? el("div", { class: "eh-karte-kopf" }, titel ? el("h3", { text: titel }) : el("span"), info) : null, ...rest);
  };
  /* 6.0: lange Erklärungen klappen ein („ℹ️ Mehr dazu“), damit die Seiten kurz bleiben */
  /* 8.0.2: als direkter Teil einer Karte wandert der Text hinter „ⓘ“; sonst bleibt er eine kleine Zeile */
  const hilfe = (text) => el("p", { class: "eh-hilfe eh-hilfe-block", text });
  /* 4.2: lange Sammlungen nach n Einträgen einklappen („… weitere anzeigen“), sonst werden die Seiten endlos */
  const kurzliste = (elemente, n = 5) => elemente.length <= n + 1 ? elemente : [...elemente.slice(0, n),
    el("details", { class: "eh-mehr" }, el("summary", { text: `${elemente.length - n} weitere anzeigen` }), ...elemente.slice(n))];
  const zeile = (beschriftung, ...rechts) => el("label", { class: "eh-zeile" }, el("span", { text: beschriftung }), el("span", { class: "eh-rechts" }, ...rechts));

  function eingabe(wert, bei, attr = {}) {
    const i = el("input", { value: wert ?? "", ...attr });
    i.addEventListener("input", () => bei(i.value, i));
    return i;
  }
  function zahl(wert, min, max, bei) {
    return eingabe(wert, (v, i) => { if (v !== "") bei(+v, i); }, { type: "number", min, max, inputmode: "numeric", class: "eh-zahl" });
  }
  function uhr(wert, bei) { return eingabe(wert, (v, i) => v && bei(v, i), { type: "time", class: "eh-uhr" }); }
  function schalter(an, bei) {
    const c = el("input", { type: "checkbox", class: "eh-schalter", role: "switch" });
    c.checked = Boolean(an);
    c.addEventListener("change", () => bei(c.checked, c));
    return c;
  }
  function segment(optionen, wert, bei) {
    const box = el("div", { class: "eh-segment" });
    const knoepfe = optionen.map(([w, t]) => {
      const k = el("button", { type: "button", text: t, class: w === wert ? "an" : "" });
      k.addEventListener("click", () => { knoepfe.forEach((x) => x.classList.toggle("an", x === k)); bei(w); });
      return k;
    });
    box.append(...knoepfe);
    return box;
  }
  function auswahl(optionen, wert, bei) {
    const s = el("select", {}, ...optionen.map(([w, t]) => { const o = el("option", { value: w, text: t }); o.selected = w === wert; return o; }));
    s.addEventListener("change", () => bei(s.value, s));
    return s;
  }
  /* 5.2: Klang aus dem Archiv wählen - ▶ hört am Handy, 📺 am Fernseher. 6.0: dazu die eigenen Klänge aus dem Klang-Ordner */
  let probeTon = null;
  let auszeitAuf = false;                               /* 6.0: Auszeit-Minuten auf „Heute“ aufgeklappt */
  /* 6.9.40: eigene Klänge je Ordner ("" = allgemeiner Klang-Ordner, sonst eine Art) - je Sitzung einmal geholt */
  const eigeneCache = new Map(), eigeneFehlerJe = new Map();
  let eigeneKlaenge = null, eigeneFehler = "";          /* allgemeiner Ordner (wie bisher) */
  const ordnerVon = (art) => (art ? d?.einstellungen?.klaenge?.ordner_arten?.[art] : d?.einstellungen?.klaenge?.ordner) || "";
  function eigeneLaden(neu = false, art = "") {
    if (eigeneCache.has(art) && !neu) return Promise.resolve(eigeneCache.get(art));
    const fertig = (l, f) => { eigeneCache.set(art, l); eigeneFehlerJe.set(art, f); if (!art) { eigeneKlaenge = l; eigeneFehler = f; } return l; };
    if (!ordnerVon(art)) return Promise.resolve(fertig([], ""));
    return hole("/api/eltern/klaenge-eigen" + (art ? "?art=" + art : "")).then((r) => fertig(r.klaenge || [], ""))
      .catch((e) => fertig([], e.message));
  }
  function klangWahl(wert, bei, { leer = "🔔 Gong (Standard)", leerId = "gong", art = "", nurEigene = false } = {}) {      /* 6.8.10: eigene Vorgabe (Timer-Musik) */
    const liste = nurEigene ? [] : (d.klaenge || []).filter((k) => k.id !== leerId);
    const s = auswahl([["", leer], ...liste.map((k) => [k.id, `${k.symbol} ${k.name}`])], wert || "", (v) => bei(v || null));
    const artName = (a) => (d.klang_arten || []).find((x) => x.id === a);
    const ordner = [...new Set([art, ""])].filter((a) => a === "" || ordnerVon(a));
    const gruppen = new Map();
    const eigeneGruppe = (a, namen) => {
      gruppen.get(a)?.remove();
      const vorne = a ? `eigen@${a}:` : "eigen:";
      const bekannt = new Set(namen.map((k) => k.id));
      if (wert && String(wert).startsWith(vorne) && !bekannt.has(wert)) namen = [...namen, { id: wert, name: wert.slice(vorne.length) + " (fehlt im Ordner)" }];
      if (!namen.length) return;
      const titel = a ? `${artName(a)?.symbol || "📁"} ${artName(a)?.name || a}` : "🎵 Eigene Klänge";
      const g = el("optgroup", { label: titel }, ...namen.map((k) => { const o = el("option", { value: k.id, text: "🎵 " + k.name }); o.selected = k.id === wert; return o; }));
      gruppen.set(a, g);
      s.append(g);
    };
    for (const a of ordner) {
      eigeneGruppe(a, eigeneCache.get(a) || []);
      if (!eigeneCache.has(a)) eigeneLaden(false, a).then((l) => eigeneGruppe(a, l));
    }
    const id = () => s.value || leerId;
    const hoeren = el("button", { type: "button", class: "eh-knopf rund", text: "▶", title: "Am Handy anhören" });
    hoeren.addEventListener("click", (e) => {
      e.preventDefault();
      if (id() === "stumm") { zeige("Ohne Ton – hier gibt es nichts zu hören."); return; }
      if (!id()) { zeige("Der eingebaute Ton kommt nur vom Fernseher."); return; }
      try { probeTon?.pause(); } catch (_) { /* weiter */ }
      probeTon = new Audio("/api/klang?id=" + encodeURIComponent(id()));
      probeTon.play().catch(() => zeige("Das Handy spielt den Ton gerade nicht ab.", true));
    });
    const tv = knopf("📺", () => (id() === "stumm" || !id() ? Promise.resolve() : sende("/api/eltern/klang-test", { klang: id() })), "rund", "Am Fernseher ✔");
    tv.title = "Am Fernseher anhören";
    return el("span", { class: "eh-klang" }, s, hoeren, tv);
  }
  /* 8.0.4: Lied für Timer - eingebaute Lieder, ohne Lied, zufällig oder ein Klang (Archiv/eigener Ordner) */
  const MT_LIEDER = [["lied:zaehne", "🦷 Zahnputz-Lied"], ["lied:aufraeumen", "🧹 Aufräum-Lied"], ["lied:anziehen", "👕 Anzieh-Lied"],
                     ["lied:waschen", "🫧 Wasch-Lied"], ["lied:ruhig", "🌙 Ruhiges Lied"], ["lied:huepfen", "🐰 Hüpf-Lied"],
                     ["lied:marsch", "🥁 Marsch-Lied"], ["lied:eisenbahn", "🚂 Eisenbahn-Lied"], ["lied:tropfen", "💧 Tropfen-Lied"],
                     ["lied:sterne", "⭐ Sternen-Lied"], ["lied:tanz", "💃 Tanz-Lied"], ["lied:zufall", "🎲 Zufällig"], ["stumm", "🔇 Ohne Lied"]];
  function liedWahl(wert, bei, leer) {
    /* 8.0.85: auch der Ordner „Timer- & Routine-Musik“ (vorher nur der allgemeine Klang-Ordner) */
    const w = klangWahl(wert && !String(wert).startsWith("lied:") && wert !== "stumm" ? wert : "", bei, { leer, leerId: "", art: "timer" });
    const sel = w.querySelector("select");
    const g = el("optgroup", { label: "Eingebaute Lieder" }, ...MT_LIEDER.map(([v, t]) => { const o = el("option", { value: v, text: t }); o.selected = v === wert; return o; }));
    sel.insertBefore(g, sel.children[1] || null);
    if (wert === "stumm" || String(wert || "").startsWith("lied:")) sel.value = wert;
    return w;
  }
  function tageWahl(tage, bei) {
    const gewaehlt = new Set(tage && tage.length ? tage : [0, 1, 2, 3, 4, 5, 6]);
    const box = el("div", { class: "eh-tage" });
    TAGE.forEach((t, i) => {
      const k = el("button", { type: "button", text: t, class: gewaehlt.has(i) ? "an" : "" });
      k.addEventListener("click", () => {
        if (gewaehlt.has(i) && gewaehlt.size > 1) gewaehlt.delete(i); else gewaehlt.add(i);
        k.classList.toggle("an", gewaehlt.has(i));
        bei([...gewaehlt].sort());
      });
      box.append(k);
    });
    return box;
  }

  /* ---------------------------------------------------------------- Anmelden */
  function anmelden(fehler = "") {
    const feld = el("input", { type: "password", inputmode: "numeric", autocomplete: "current-password", placeholder: "PIN", class: "eh-pin" });
    const box = el("div", { class: "eh-fehlertext", text: fehler });
    const form = el("form", { class: "eh-anmelden" },
      el("div", { class: "eh-logo", text: "📺" }), el("h1", { text: "FernsehFranzi" }), el("p", { class: "eh-hilfe", text: "Eltern-Bereich" }),
      feld, el("button", { class: "eh-knopf haupt", type: "submit", text: "Anmelden" }), box,
      el("a", { href: "/anleitung.pdf", target: "_blank", text: "📖 Anleitung (PDF)" }));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      try { setzeElternToken((await sende("/api/eltern/anmelden", { pin: feld.value })).token); laden(); }
      catch (err) { box.textContent = err.message; feld.value = ""; }
    });
    wurzel.replaceChildren(form);
    feld.focus();
  }

  async function laden() {
    try { d = await hole("/api/eltern/daten"); } catch (_) { return anmelden(); }
    zeichne();
  }

  function zeichne() {
    const inhalt = el("main", { class: `eh-inhalt seite-${seite}${offen ? " mit-bereich" : ""}` });
    if (seite !== "menue" && !LEISTE.some(([id]) => id === seite)) seite = "heute";
    const aktiv = seite;
    /* 8.0.2: unten (Handy) bzw. links (PC). 8.0.21: am PC Unterpunkte je Kategorie einklappbar (gemerkt), die aktive offen */
    const alleB = bereiche();
    const auf = offeneGruppen();
    const leiste = el("nav", { class: "eh-leiste" }, ...LEISTE.flatMap(([id, symbol, name]) => {
      const hatUnter = Boolean(sichtbar(id).length);
      const zu = hatUnter && !(auf.has(id) || id === aktiv);
      const a = el("a", { href: "#" + id, class: "eh-reiter" + (id === aktiv && !offen ? " an" : id === aktiv ? " an halb" : "") +
                          (HANDY_LEISTE.includes(id) ? " eh-handy" : "") + (hatUnter ? " eh-hat-unter" : "") },
        el("span", { text: symbol }), el("small", { text: name }));
      a.addEventListener("click", (e) => { e.preventDefault(); geheZu(id); });
      if (hatUnter) {
        const pfeil = el("button", { type: "button", class: "eh-klapp" + (zu ? "" : " auf"), "aria-label": `${name} ${zu ? "aufklappen" : "zuklappen"}`, text: "›" });
        pfeil.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); gruppeUmschalten(id, zu); zeichne(); });
        a.append(pfeil);
      }
      const unter = zu ? [] : sichtbar(id).map((b) => {
        const u = el("a", { href: `#${id}/${b}`, class: "eh-unter" + (id === aktiv && offen === b ? " an" : "") },
          el("span", { text: alleB[b].symbol }), el("small", { text: alleB[b].titel }));
        u.addEventListener("click", (e) => { e.preventDefault(); geheZu(id, b); });
        return u;
      });
      return [a, ...unter];
    }));
    const menueKnopf = el("a", { href: "#menue", class: "eh-reiter eh-handy eh-nur-handy" + (aktiv === "menue" || !HANDY_LEISTE.includes(aktiv) ? " an" : "") },
      el("span", { text: "📂" }), el("small", { text: "Menü" }));
    menueKnopf.addEventListener("click", (e) => { e.preventDefault(); geheZu("menue"); });
    leiste.append(menueKnopf);
    const h = d.heute;
    const kopf = el("header", { class: "eh-kopf" }, el("b", { text: "📺 FernsehFranzi" }),
      el("span", { class: "eh-chip" + (d.gesperrt ? " rot" : ""), text: d.gesperrt ? "gesperrt" : h.ohne_limit ? "ohne Limit" : `${h.rest_min ?? "–"} min übrig` }));
    if (seite === "heute") inhalt.append(...seiteHeute());
    else if (seite === "menue") inhalt.append(...seiteMenue(alleB));
    else if (seite === "statistik") inhalt.append(el("h2", { class: "eh-reiter-titel", text: "Statistik" }), ...seiteStatistik(), karteMeinTagZeiten(14));
    else if (seite === "apps") inhalt.append(...seiteApps());
    else inhalt.append(...seiteReiter(seite));
    wurzel.replaceChildren(kopf, leiste, inhalt, meldung);
  }

  /* 8.0.21: einklappbare Gruppen (am PC gemerkt) und das Handy-Menü */
  function offeneGruppen() {
    try { return new Set(JSON.parse(localStorage.getItem("eh-gruppen") || "[]")); } catch (_) { return new Set(); }
  }
  function gruppeUmschalten(id, auf) {
    const g = offeneGruppen();
    if (auf) g.add(id); else g.delete(id);
    try { localStorage.setItem("eh-gruppen", JSON.stringify([...g])); } catch (_) { /* egal */ }
  }
  function seiteMenue(alleB) {
    const auf = offeneGruppen();
    return [el("h2", { class: "eh-reiter-titel", text: "Menü" }),
      ...LEISTE.map(([id, symbol, name]) => {
        const unter = sichtbar(id);
        const kopfLink = el("a", { href: "#" + id, class: "eh-menue-kopf" }, el("span", { text: symbol }), el("b", { text: name }));
        kopfLink.addEventListener("click", (e) => { e.preventDefault(); geheZu(id); });
        if (!unter.length) return el("div", { class: "eh-karte eh-menue-gruppe" }, kopfLink);
        const det = el("details", { class: "eh-karte eh-menue-gruppe" }, el("summary", {}, el("span", { text: symbol }), el("b", { text: name }),
          el("small", { text: `${unter.length}` })),
          ...unter.map((b) => {
            const a = el("a", { href: `#${id}/${b}`, class: "eh-menue-punkt" }, el("span", { text: alleB[b].symbol }),
              el("div", {}, el("b", { text: alleB[b].titel }), el("small", { text: alleB[b].status || alleB[b].text })));
            a.addEventListener("click", (e) => { e.preventDefault(); geheZu(id, b); });
            return a;
          }));
        det.open = auf.has(id);
        det.addEventListener("toggle", () => gruppeUmschalten(id, det.open));
        return det;
      })];
  }

  /* ================================================================ 4.5: Menü und Bereiche */
  function bereiche() {
    const tg = d.einstellungen.telegram || {};
    const blockiert = Object.entries(d.domains || {}).filter(([h, x]) => x.blockiert > 0 && !(d.einstellungen.whitelist?.zusatz || []).includes(h)).length;
    const r = () => seiteRegeln(), m = () => seiteMehr();
    return {
      zeit: { symbol: "⏰", titel: "Spielzeit & Sperrzeiten", text: "Wie lange am Tag gespielt werden darf, wann Pause ist, Ferien.",
              status: `${d.regeln.budget_min.schultag} / ${d.regeln.budget_min.frei} min am Tag` + (d.erst_dann?.aktiv ? " · Erst-dann" : ""),
              inhalt: () => { const x = r(); return [x.timer, karteErstDann(), x.sperrzeiten, x.ferien]; } },
      abend: { symbol: "🌙", titel: "Gute Nacht & Wecker", text: "Hörbuch zum Einschlafen und der Wecker am Morgen.",
               status: d.apps.find((a) => a.id === "gute-nacht")?.start ? "" : "Hörbuch-Ordner fehlt", warn: !d.apps.find((a) => a.id === "gute-nacht")?.start, inhalt: () => { const x = r(); return [x.gutenacht, x.wecker]; } },
      erinnerungen: { symbol: "🔔", titel: "Erinnerungen & Pausen", text: "Erinnerungen zur Uhrzeit, Bewegungspause, Lernen bringt Spielzeit.",
                      status: `${(d.familie.erinnerungen || []).length} Erinnerungen`, inhalt: () => { const x = r(); return [x.erinnerungen, x.bewegung, x.lernbonus]; } },
      /* 6.2 */
      meintag: { symbol: "📋", titel: "Listen (Routinen)", text: "Morgen- und Abend-Listen zum Abhaken, Timer, Lieder, Erinnerungen.",
                 status: d.meintag.aktiv ? `${d.meintag.routinen.length} Listen · ${d.meintag.aufgaben.length} Aufgaben`
                   : d.meintag.routinen.length || d.meintag.aufgaben.length ? "angelegt, aber aus" : "aus",
                 warn: !d.meintag.aktiv && Boolean(d.meintag.routinen.length || d.meintag.aufgaben.length),
                 inhalt: () => [karteMeinTag()] },
      /* 8.0.8: Mein Tag als eigener Reiter - jede Sache eine Seite, dazu die Zeiten je Schritt */
      mt_zeiten: { symbol: "⏱️", titel: "Zeiten & Verlauf", text: "Wie lange jeder Schritt gedauert hat – Tag für Tag.",
                   status: (() => { const n = Object.keys(d.meintag_verlauf || {}).length; return n ? `${n} ${n === 1 ? "Tag" : "Tage"}` : ""; })(),
                   inhalt: () => [karteMeinTagZeiten(30)] },
      aufgaben: { symbol: "⭐", titel: "Ämter & Aufgaben", text: "Aufgaben an bestimmten Tagen, die Eltern bestätigen.",
                  status: d.meintag.aufgaben.length ? `${d.meintag.aufgaben.length} Aufgaben` : "", inhalt: () => [karteAufgaben()] },
      ranzen: { symbol: "🎒", titel: "Ranzen-Check", text: "Packliste aus dem Stundenplan.", status: d.meintag.ranzen?.aktiv ? "an" : "aus",
                inhalt: () => [karteRanzen()] },
      lesen: { symbol: "📖", titel: "Lesen üben", text: "Vorlesen mit Lesepass und Tagesziel.", status: d.meintag.lesen?.aktiv ? "an" : "aus",
               inhalt: () => [karteLesen()] },
      /* 6.9.38 */
      sterne: { symbol: "🌟", titel: "Sterne & Level", text: "Wofür es Sterne gibt, was die Level bringen, Tausch gegen Spielzeit.",
                status: d.meintag.aktiv ? `⭐ ${d.meintag_heute?.sterne ?? 0} · Level ${d.meintag_heute?.level ?? 1}` : "", inhalt: () => [karteSterne(), karteSterneListe()] },
      /* 6.9 */
      franzi: { symbol: "🐾", titel: "Franzi als Haustier", text: "Ein- und ausschalten, Abenteuer-Pause, Geburtstag, Zeit bei Franzi.",
                status: d.franzi.aktiv ? "an" : "aus", inhalt: () => [karteFranzi(), karteFranziLaerm(), karteSprueche()] },   /* 8.0.123: Lärm-Wache */
      shop: { symbol: "🛍️", titel: "Sterne-Shop", text: "Eure Angebote (Spielzeit …), Preise für Spiele, Kleidung, Möbel; schenken.",
              status: d.franzi.aktiv ? `${d.franzi.angebote.length} Angebote` : "Franzi aus", inhalt: () => [karteShop()] },
      /* 8.0.65 */
      motivation: { symbol: "⭐", titel: "Franzis Aufgaben & Schatztruhe", text: "Tägliche kleine Aufgaben, Serie, Schatztruhe der Woche, Lern-Sticker.",
                    status: d.einstellungen.motivation?.aktiv ? `Ziel ${d.einstellungen.motivation.ziel ?? 20} Punkte` : "aus", inhalt: () => [karteMotivation()] },
      /* 8.0.42 */
      testen: { symbol: "🧪", titel: "Am Fernseher testen", text: "Sonnenaufgang, Nachtruhe, Schoner, Pause, TV an/aus … per Knopf ausprobieren.",
                status: "", inhalt: () => [karteTesten()] },
      franzitest: { symbol: "🐾", titel: "Franzi ansehen und testen", text: "Franzi in jeder Stimmung, Farbe und Kleidung ansehen – ändert nichts an der echten Franzi.",
                    status: "", inhalt: () => [karteFranziTest()] },
      /* 8.0.105: eigene Level als eigene Karte unter Aussehen (vorher fälschlich bei Bilder & Fotoalbum) */
      huepfen_level: { symbol: "🦘", titel: "Franzi hüpft: Level", text: "Eigene Level malen, als Farbkarte hochladen, testen, sortieren und verknüpfen.",
                       status: "", inhalt: () => [karteHuepfenLevel()] },   /* 8.0.136: Kachel-Baukasten wohnt jetzt bei den Texturen */
      /* 8.0.125: Kachel-Sets (eigene Bilder) und je Level das Set */
      huepfen_sets: { symbol: "🗂️", titel: "Franzi hüpft: Figuren & Kachel-Sets", text: "Eigene Spielfigur und eigene Welten (Frühling, Wolken, Höhle …) aus selbst gezeichneten Bildern, je Level ein Set wählen.",
                      status: "", inhalt: () => [karteHuepfenFiguren(), karteHuepfenSets()] },   /* 8.0.127: Spielfigur */
      /* 8.0.68 */
      huepfen: { symbol: "🎨", titel: "Franzi hüpft: Texturen & Kacheln", text: "Das ganze Level aus eigenen Bildern: Hintergrund, Boden, Gegenstände, Gegner, Ziel, Türen, Deko – und eigene Kacheln.",
                 status: (() => { const n = (d.bildplaetze || []).filter((b) => b.eigen && b.gruppe === "Franzi hüpft").length; return n ? `${n} eigene` : "Beispiele"; })(),
                 inhalt: () => [...karteHuepfenTexturen(), karteHuepfenKacheln()] },   /* 8.0.136: Untergruppen, darunter der Kachel-Baukasten */
      /* 6.9.52 */
      bildplaetze: { symbol: "🧩", titel: "Bild-Plätze", text: "Räume, Postkarten, Briefmarken, Franzis Augen und Münder durch eigene Bilder ersetzen.",
                     status: (() => { const n = (d.bildplaetze || []).filter((b) => b.eigen).length; return n ? `${n} eigene` : ""; })(),
                     inhalt: () => karteBildplaetze() },
      klaenge: { symbol: "🎵", titel: "Klänge & Lautstärke", text: "Lautstärke, Klang je Ereignis, Ordner für eigene Klänge, Hintergrundmusik.",
                 status: Object.values(d.einstellungen.klaenge?.ereignisse || {}).some(Boolean) ? "eigene Auswahl" : "",
                 /* 8.0.60: die Ordner für eigene Klänge stehen direkt hier (nicht mehr nur hinter „Erweitert“) */
                 inhalt: () => { const x = r(); return [x.lautstaerke, karteKlangEreignisse(), karteEigeneKlaenge(), karteMusik()]; } },
      /* 8.0.9: alle Ordner (FileBrowser-Freigaben) an EINER Stelle - in den einzelnen Einstellungen steht nur der Stand */
      ordner: { symbol: "📁", titel: "Ordner & Quellen", text: "Alle freigegebenen Ordner: Filme, Musik, Hörbücher, Fotos, Wecktöne, Hintergründe, Klänge.",
                status: (() => { const n = ordnerListe().filter((o) => o.wert).length; return `${n} von ${ordnerListe().length} eingetragen`; })(),
                inhalt: () => [karteOrdner(), karteEigeneKlaenge()] },
      telegram: { symbol: "💬", titel: "Telegram & Kontakte", text: "Nachrichten und Fotos ans Handy, Freunde freigeben, mitlesen.",
                  status: tg.aktiv ? `${(tg.chats || []).length} Kontakte` : "aus", inhalt: () => [m().telegram, karteHilfe()] },
      bilder: { symbol: "🖼️", titel: "Bilder & Fotoalbum", text: "Gemalte Bilder ansehen, Ausmalbilder hochladen, Fotoalbum und Speicherplatz.",
                status: d.speicher ? `${d.speicher.belegt_mb} von ${d.speicher.limit_mb} MB` + (d.speicher.voll ? " – voll" : "") : "", warn: Boolean(d.speicher?.voll), inhalt: () => { const x = m(); return [x.fotoalbum, x.bilder, karteAusmalbilder()]; } },
      /* 5.0 */
      design: { symbol: "🎨", titel: "Farben & Animationen", text: "Themes der Startseite und wie viel sich bewegt.",
                status: `${d.design.erlaubt.length} Themes`,
                inhalt: () => [karteDesign(), karteHintergruende()] },
      internet: { symbol: "🌐", titel: "Internetseiten", text: "Welche Seiten der Fernseher laden darf.",
                  status: blockiert ? `${blockiert} blockiert` : "", warn: blockiert > 0, inhalt: () => { const x = m(); return [karteBrowser(), karteFragen(), x.internet, x.zusatz]; } },
      geraet: { symbol: "🔧", titel: "Gerät", text: "Name, Updates, Bildschirmschoner, Standby, Bluetooth, Retro-Bilder, Sicherung, Neustart.",
                status: `Version ${d.version || ""}` + (d.update?.neu ? ` · 🆕 ${d.update.version} verfügbar` : ""), warn: Boolean(d.update?.neu),
                inhalt: () => { const x = m(); return [karteUpdate(), x.geraet, karteBildschirm(), x.bluetooth, nurErweitert(x.scraper), x.sicherung, karteErweitert()]; } },
      hilfe: { symbol: "📖", titel: "Hilfe & Anleitungen", text: "Handbuch, Kurzanleitung zum Ausdrucken, Anleitung für Kinder.",
               status: "", inhalt: () => [m().anleitungen, karte("So funktioniert diese Seite",
                 hilfe("Am Handy unten: Heute, Regeln, Apps, Mein Tag und „📂 Menü“ mit allen Kategorien (antippen klappt auf). Am PC links alle Kategorien – der Pfeil klappt die Unterpunkte auf und zu."),
                 hilfe("Es gibt keine Speichern-Knöpfe: Jede Änderung wird kurz nach der Eingabe gespeichert, unten erscheint „Gespeichert ✔“."),
                 hilfe("Die Seite geht nur im Heimnetz. Von unterwegs steuert ihr den Fernseher über Telegram (/status, /zeit 30 …)."))] },
    };
  }

  /* 6.0: ein Reiter = Liste seiner Bereiche; der aufgeklappte zeigt seine Einstellungen */
  /* 8.0.2: Ein Reiter ist eine ruhige Liste seiner Bereiche; ein Bereich öffnet sich als EIGENE Seite (mit „‹ Zurück“),
     statt in der Liste aufzuklappen - keine Karte-in-Karte-in-Kachel mehr. */
  function seiteReiter(r) {
    const alle = bereiche();
    if (offen && REITER[r].bereiche.includes(offen)) return [abschnitt(r, offen, alle[offen])];
    return [el("h2", { class: "eh-reiter-titel", text: REITER[r].titel }),
            el("div", { class: "eh-gruppe" }, ...sichtbar(r).map((id) => abschnitt(r, id, alle[id])))];
  }
  function abschnitt(r, id, b) {
    const auf = offen === id;
    if (auf) {
      const zurueck = el("button", { type: "button", class: "eh-zurueck", text: "‹ " + (REITER[r]?.titel || "Zurück") });
      zurueck.addEventListener("click", () => geheZu(r));
      return el("section", { class: "eh-abschnitt offen", "data-bereich": id }, zurueck,
        el("div", { class: "eh-seitenkopf" }, el("span", { class: "eh-kachel-symbol", text: b.symbol }),
          el("div", {}, el("h2", { text: b.titel }), el("small", { text: b.text }))),
        el("div", { class: "eh-abschnitt-inhalt" }, ...b.inhalt().filter(Boolean)));
    }
    const kopf = el("button", { type: "button", class: "eh-abschnitt-kopf", "aria-expanded": "false" },
      el("span", { class: "eh-kachel-symbol", text: b.symbol }),
      el("span", { class: "eh-kachel-text" }, el("b", { text: b.titel }), b.status ? el("small", { class: b.warn ? "warn" : "", text: b.status }) : null),
      el("span", { class: "eh-pfeil", text: "›" }));
    kopf.addEventListener("click", () => geheZu(r, id));
    return el("section", { class: "eh-abschnitt", "data-bereich": id }, kopf);
  }

  /* ================================================================ Heute */
  function seiteHeute() {
    const h = d.heute;
    const nachricht = el("input", { type: "text", maxlength: 140, placeholder: "Nachricht an den Fernseher …", class: "eh-breit" });
    /* 5.3: Absender - die Eltern-Kontakte aus Telegram; jedes Handy merkt sich seine Wahl */
    const elternKontakte = (d.einstellungen.telegram?.chats || []).filter((c) => c.eltern !== false && Number.isInteger(c.id));
    let von = "";
    try { von = localStorage.getItem("ff-eltern-von") || ""; } catch (_) { /* ohne */ }
    if (von !== "franzi" && !elternKontakte.some((c) => String(c.id) === von)) von = "";
    /* 8.0.4: auch „als Franzi“ schreiben - z. B. „Trink mal was!“ kommt dann von Franzi */
    const vonWahl = zeile("Von", auswahl([["", "Mama oder Papa"], ["franzi", "📺 Franzi"],
      ...elternKontakte.map((c) => [String(c.id), `${c.symbol || "💬"} ${c.name}`])], von, (v) => {
        von = v; try { localStorage.setItem("ff-eltern-von", v); } catch (_) { /* ohne */ }
      }));
    const senden = async (text) => { await sende("/api/eltern/nachricht", { text, von: von === "franzi" ? "franzi" : von ? Number(von) : null }); nachricht.value = ""; };
    const sendenKnopf = el("button", { class: "eh-knopf haupt", type: "submit", text: "Senden" });
    const form = el("form", { class: "eh-reihe eng" }, nachricht, sendenKnopf);
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      if (nachricht.value.trim()) aktion(sendenKnopf, () => senden(nachricht.value), "Gesendet ✔");
    });
    const woche = Object.entries(d.woche || {}).slice(-7);
    const groesste = Math.max(30, ...woche.map(([, w]) => w.genutzt_min));
    const ton = d.ton_jetzt || d.einstellungen.ton?.ziel || "hdmi";
    return [
      d.zeit_pruefen ? karte("", el("b", { text: "Neu in 3.4: Sperrzeiten" }),
        hilfe("Die Zeitregeln wurden übernommen (Zeitfenster → Sperrzeiten „Nacht“ und „Schule“). Bitte unter Regeln und bei den Apps kurz prüfen."),
        el("div", { class: "eh-reihe" }, knopf("Zu den Regeln", () => { geheZu("regeln", "zeit"); return Promise.resolve(); }, "haupt", ""),
          knopf("✔ Gesehen", () => sende("/api/eltern/einstellungen", { einstellungen: { zeit: d.einstellungen.zeit } }).then(() => { d.zeit_pruefen = false; zeichne(); }), "leise", ""))) : null,   /* 6.9.65 */
      (d.sperrzeiten_jetzt || []).length ? karte("", el("div", { text: `🌙 Gerade Sperrzeit: ${d.sperrzeiten_jetzt.join(", ")}` })) : null,
      /* 8.0.75: falsche PIN-Versuche heute (Fernseher / Eltern-Seite) */
      (d.pin_fehler_heute?.tv || d.pin_fehler_heute?.lan) ? karte("", el("div", { text: "🔐 Heute falsche PIN-Versuche: " +
        [d.pin_fehler_heute.tv ? `${d.pin_fehler_heute.tv}× am Fernseher` : "", d.pin_fehler_heute.lan ? `${d.pin_fehler_heute.lan}× auf der Eltern-Seite` : ""]
          .filter(Boolean).join(", ") })) : null,
      d.update?.neu ? karte("", el("b", { text: `🆕 FernsehFranzi ${d.update.version} ist da (ihr habt ${d.update.eigene})` }),   /* 8.0.29 */
        el("div", { class: "eh-reihe" }, knopf("Was ist neu? So geht das Update ›", () => { geheZu("mehr", "geraet"); return Promise.resolve(); }, "haupt", ""))) : null,
      /* 8.0.2: oben der Stand, darunter große Schnell-Knöpfe für den Alltag, dann Schnellzugriff auf die Einstellungen */
      el("section", { class: "eh-karte eh-stand" },
        el("div", { class: "eh-gross", text: d.gesperrt?.auszeit ? `⏳ bis ${d.gesperrt.bis_uhr}`
                                                    : d.gesperrt ? "🔒 gesperrt" : h.ohne_limit ? "ohne Limit" : `${h.rest_min ?? "–"} min` }),
        el("div", { class: "eh-stand-text" }, el("b", { text: d.gesperrt ? "Der Fernseher ist gesperrt" : "übrig heute" }),
          el("small", { text: `${h.tagesart === "frei" ? "freier Tag" : "Schultag"} · gespielt ${h.genutzt_min} min` +
                              (h.gaming_rest_min != null ? ` · Gaming noch ${h.gaming_rest_min} min` : "") +
                              (h.teile_rest_min?.internet != null ? ` · Internet noch ${h.teile_rest_min.internet} min` : "") +
                              (h.teile_rest_min?.multimedia != null ? ` · Filme noch ${h.teile_rest_min.multimedia} min` : "") +
                              (h.bonus_min ? ` · Bonus ${h.bonus_min} min` : "") }))),
      el("div", { class: "eh-schnell" },
        knopf("➕ 15 min", () => sende("/api/eltern/bonus", { art: "15" }).then(laden), "schnell"),
        knopf("➕ 30 min", () => sende("/api/eltern/bonus", { art: "30" }).then(laden), "schnell"),
        knopf("♾️ ohne Limit", () => sende("/api/eltern/bonus", { art: "ohne_limit" }).then(laden), "schnell"),
        d.gesperrt ? knopf(d.gesperrt.auszeit ? "🔓 Auszeit beenden" : "🔓 Freigeben", () => sende("/api/eltern/sperre", { frei: true }).then(laden), "schnell haupt")
                   : knopf("🔒 Sperren", () => sende("/api/eltern/sperre", { text: "Der Fernseher macht jetzt Pause." }).then(laden), "schnell gefahr"),
        auszeitSchalter(d.gesperrt?.auszeit ? "⏳ Verlängern" : "⏳ Auszeit …"),
        knopf("🌙 Gute Nacht", () => sende("/api/eltern/gute-nacht"), "schnell", "Gute Nacht läuft ✔"),
        knopf("📺 TV an", () => sende("/api/eltern/fernseher-an"), "schnell", "TV geht an ✔"),        /* 8.0.40 */
        knopf("📴 TV aus", () => sende("/api/eltern/fernseher-aus"), "schnell gefahr")),
      auszeitAuf ? karteAuszeit() : null,
      karte("Nachricht", vonWahl, form,
        el("div", { class: "eh-chips" }, ...["Essen ist fertig!", "Bitte Zähne putzen!", "In 5 Minuten ausschalten, bitte.", "Komm mal kurz zu mir"]
          .map((t) => knopf(t, () => senden(t), "chip", "Gesendet ✔")))),
      karteNachrichtenHeute(),                                                                      /* 8.0.26 */
      karteLernwoche(),                                                                             /* 8.0.54 */
      karte("Schnellzugriff", el("div", { class: "eh-sprung" }, ...[["regeln", "zeit", "⏰", "Spielzeit"], ["meintag", null, "📋", "Mein Tag"],
        ["apps", null, "🧩", "Apps"], ["franzi", "shop", "🛍️", "Sterne-Shop"], ["franzi", "franzi", "🐾", "Franzi"], ["mehr", "klaenge", "🎵", "Klänge"],
        ["familie", "telegram", "💬", "Telegram"], ["statistik", null, "📊", "Statistik"], ["mehr", "ordner", "📁", "Ordner"],
        ["apps", "spiel-lernen", "🏫", "Lernen"], ["apps", "spiel-gutschein", "🎟️", "Gutscheine"], ["regeln", "internet", "🌐", "Internet"]]
        .map(([r, b, sym, t]) => { const k = el("button", { type: "button", class: "eh-sprung-knopf" }, el("span", { text: sym }), el("small", { text: t }));
          k.addEventListener("click", () => geheZu(r, b)); return k; }))),
      karte("Fernseher",
        zeile("Ton", segment([["hdmi", "Fernseher"], ["klinke", "Klinke"], ...(d.kopfhoerer ? [["kopfhoerer", "🎧 Kopfhörer"]] : [])], ton,
          (z) => speichere("ton", async () => {
            await sende("/api/eltern/ton", { ziel: z });
            if (z !== "kopfhoerer") d.einstellungen.ton = { ...(d.einstellungen.ton || {}), ziel: z };
            d.ton_jetzt = z;
          }, { sofort: true }))),
        zeile("Lautstärke", knopf("–", () => sende("/api/eltern/lautstaerke", { richtung: "leiser" }), "rund", ""),
          knopf("+", () => sende("/api/eltern/lautstaerke", { richtung: "lauter" }), "rund", "")),
        fotoBereich()),
      (d.meldungen || []).length ? karte("Nachrichten und Erinnerungen", ...kurzliste(d.meldungen.map((m) => el("div", { class: "eh-eintrag" },
        el("div", { class: "eh-app-name" }, el("b", { text: m.text }),
          el("small", { text: `${m.quelle ? m.quelle + " · " : ""}${m.zeit.slice(11, 16)} Uhr` })),
        el("small", { class: m.gesehen ? "eh-gut" : "eh-warn", text: m.gesehen ? `gesehen ${m.gesehen.slice(11, 16)} ✔` : "noch nicht gesehen" }))), 3)) : null,
      woche.length ? karte("Letzte 7 Tage", el("div", { class: "eh-balken" }, ...woche.map(([tag, w]) =>
        el("div", { title: `${w.genutzt_min} min` }, el("i", { style: `height:${Math.round(w.genutzt_min / groesste * 100)}%` }),
          el("small", { text: TAGE[(new Date(tag).getDay() + 6) % 7] }), el("b", { text: String(w.genutzt_min) })))),
        hilfe("Minuten Spielzeit pro Tag (nur was zählt)")) : null,
      fragenHeute(),
      meintagHeute(),
      karte("Lernen & Üben",
        el("div", { text: `Heute gelernt: ${d.lernstand.bestaetigt_min} min bestätigt` + (d.lernstand.offen_min ? `, ${d.lernstand.offen_min} min offen` : "") +
                          (d.lernstand.bonus_min ? ` · Bonus ${d.lernstand.bonus_min} min` : "") }),
        el("div", { text: d.bass_tagebuch.serie ? `🎸 ${d.bass_tagebuch.serie} Tage am Stück geübt · insgesamt ${d.bass_tagebuch.gesamt_min} min`
                                                : `🎸 insgesamt ${d.bass_tagebuch.gesamt_min} min geübt` })),
    ].filter(Boolean);
  }

  /* 8.0.29: Updates - einmal am Tag bei GitHub nachsehen; aufgespielt wird bewusst vom PC aus (sicher) */
  function karteUpdate() {
    const u = d.update || {}, e = d.einstellungen.update = d.einstellungen.update || { aktiv: true };
    const stand = el("div");
    const zeigeStand = (x) => stand.replaceChildren(
      el("div", { text: x.neu ? `🆕 Neue Version ${x.version}: „${x.titel}“` : x.version ? `✔ Aktuell (${x.eigene}; neueste Veröffentlichung ${x.version})` : "Noch nicht nachgesehen." }),
      x.geprueft ? hilfe(`Zuletzt nachgesehen: ${x.geprueft.slice(8, 10)}.${x.geprueft.slice(5, 7)}. ${x.geprueft.slice(11, 16)} Uhr` + (x.fehler ? ` · ⚠️ ${x.fehler}` : "")) : null,
      x.neu && x.text ? el("details", { class: "eh-mehr" }, el("summary", { text: "Was ist neu?" }), el("pre", { class: "eh-update-text", text: x.text })) : null,
      x.neu ? el("details", { class: "eh-hilfe-box", open: true }, el("summary", { text: "So spielt ihr das Update auf" }),
        el("ol", {},
          el("li", { text: "Am PC im FernsehFranzi-Ordner die neue Version holen:  git pull" }),
          el("li", { text: "Aufspielen:  make v3-deploy  (fragt zweimal nach, dann das Admin-Passwort)" }),
          el("li", { text: "Gerät neu starten und prüfen:  make v3-pruefen" })),
        hilfe("Ohne PC-Ordner: neu einrichten wie in der Anleitung (Download auf GitHub). Direkt vom Fernseher aus geht es bewusst nicht – so kann niemand über das Netz etwas am Gerät verändern."),
        el("a", { class: "eh-knopf leise", href: x.url || "https://github.com/bussdee/fernsehfranzi/releases/latest", target: "_blank", rel: "noopener", text: "Auf GitHub ansehen ›" })) : null);
    zeigeStand(u);
    return karte("🆕 Updates",
      zeile("Einmal am Tag nach neuen Versionen sehen", schalter(e.aktiv !== false, (an) => { e.aktiv = an; einstellung("update", e, { sofort: true }); })),
      hilfe("Fragt nur die öffentliche GitHub-Seite von FernsehFranzi ab – ohne Konto und ohne Daten über euer Gerät."),
      stand,
      knopf("Jetzt nachsehen", () => sende("/api/eltern/update-pruefen", {}).then((x) => { d.update = x; zeigeStand(x); return x; }), "leise", "Nachgesehen ✔"));
  }

  /* 8.0.26: Nachrichten auf einen Blick - ungelesen, verschickt/Grenze, VIP; „+20 heute“ */
  /* 8.0.54: Lernwoche - was diese Woche geübt wurde (Runden der Lernspiele), Sterne je Thema, was noch schwer fällt */
  function karteLernwoche() {
    const w = d.lernwoche;
    if (!w || !w.aufgaben) return karte("📚 Lernen diese Woche", hilfe("Diese Woche wurde in den Lernspielen noch keine Runde gespielt."));
    return karte("📚 Lernen diese Woche",
      el("p", { class: "eh-hilfe", text: `${w.aufgaben} Aufgaben an ${w.tage} ${w.tage === 1 ? "Tag" : "Tagen"}, ${Math.round(100 * w.richtig / w.aufgaben)} % richtig` }),
      ...w.themen.slice(0, 8).map((t) => zeile(`${t.thema}`, el("small", { text: `${"⭐".repeat(t.sterne) || "–"} · ${t.richtig}/${t.gesamt}` }))),
      w.schwierig.length ? hilfe("Noch schwierig: " + w.schwierig.join(", ")) : null,
      hilfe("Sonntags steht diese Übersicht auch im Telegram-Tagesbericht."));
  }
  function karteNachrichtenHeute() {
    const n = d.nachrichten_stand, tg = d.einstellungen.telegram || {};
    if (!n || !tg.aktiv) return null;
    return karte("💬 Nachrichten heute",
      zeile(`Verschickt: ${n.gesendet} von ${n.grenze}` + (n.vip ? ` · 💎 VIP bis ${n.vip}` : ""),
        knopf("+20 heute", () => sende("/api/eltern/nachrichten-mehr", { anzahl: 20 }).then((a) => { n.gesendet = a.gesendet; n.grenze = a.grenze; zeichne(); }), "leise", "Erhöht ✔")),
      n.neu ? hilfe(`${n.neu} ungelesene Nachricht${n.neu === 1 ? "" : "en"} von Freunden am Fernseher.`) : null,
      el("div", { class: "eh-reihe" }, knopf("Kontakte & Mitlesen ›", () => { geheZu("familie", "telegram"); return Promise.resolve(); }, "leise", "")));
  }

  /* ================================================================ Regeln */
  function seiteRegeln() {
    const r = d.regeln, f = d.familie;
    const timer = (art, topf = "budget_min") => zeile(art === "schultag" ? "Schultag" : "Wochenende & Ferien",
      zahl(r[topf][art], 0, 1440, (v, i) => { r[topf][art] = v; regeln({ feld: i }); }), el("small", { text: "min" }));
    /* 8.0.10: Teil-Limit, das leer bleiben darf (= kein eigenes Limit) */
    const timerLeer = (art, topf) => {
      r[topf] = r[topf] || { schultag: null, frei: null };
      const f = eingabe(r[topf][art] ?? "", (v, i) => { r[topf][art] = v === "" ? null : Math.max(0, Math.min(1440, +v)); regeln({ feld: i }); },
        { type: "number", min: 0, max: 1440, inputmode: "numeric", class: "eh-zahl", placeholder: "–" });
      return zeile(art === "schultag" ? "Schultag" : "Wochenende & Ferien", f, el("small", { text: "min" }));
    };

    const sperrBox = el("div", { class: "eh-liste" });
    const zeichneSperren = () => sperrBox.replaceChildren(...r.sperrzeiten.map((s, n) => el("div", { class: "eh-eintrag spalte eh-sperre" },
      el("div", { class: "eh-reihe eng" },
        eingabe(s.name, (v, i) => { const alt = s.name; s.name = v.trim(); if (s.name) { umbenennen(alt, s.name); regeln({ feld: i }); } },
          { type: "text", maxlength: 30, placeholder: "Name, z. B. Nacht", class: "eh-breit fett" }),
        knopf("×", () => { if (!confirm(`Sperrzeit „${s.name}“ löschen?`)) return Promise.resolve();
          r.sperrzeiten.splice(n, 1); zeichneSperren(); regeln({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      el("div", { class: "eh-reihe eng" }, el("span", { text: "von" }), uhr(s.von, (v, i) => { s.von = v; regeln({ feld: i }); }),
        el("span", { text: "bis" }), uhr(s.bis, (v, i) => { s.bis = v; regeln({ feld: i }); })),
      tageWahl(s.tage, (tage) => { s.tage = tage; regeln(); }),
      zeile("nicht in den Ferien", schalter(s.ferien_frei, (an) => { s.ferien_frei = an; regeln({ sofort: true }); })),
      zeile("Nachtruhe (Gute Nacht / Countdown)", schalter(s.nacht, (an) => { s.nacht = an; regeln({ sofort: true }); })))));
    const umbenennen = (alt, neu) => {             /* Apps, die in der Sperrzeit erlaubt waren, behalten das */
      let geaendert = false;
      for (const a of d.apps) {
        if (Array.isArray(a.sperr_erlaubt) && a.sperr_erlaubt.includes(alt)) { a.sperr_erlaubt = a.sperr_erlaubt.map((x) => (x === alt ? neu : x)); geaendert = true; }
      }
      if (geaendert) apps();
    };
    zeichneSperren();

    const ferienBox = el("div", { class: "eh-liste eh-ferienliste" });
    const neueFerien = new WeakSet();
    const landKnopf = knopf("📅 Ferien eintragen", async () => {
      const a = await sende("/api/eltern/ferien-eintragen", { land: r.bundesland, feiertage: r.ferien_feiertage !== false, auto: Boolean(r.ferien_auto) });
      r.ferien = a.ferien; zeichneFerien();
      zeige(`${a.land}: ${a.neu} Zeiträume neu eingetragen ✔`);
    }, "haupt breit", "");
    landKnopf.disabled = !r.bundesland;
    /* 4.6: fertige Zeiträume als Text (auf dem Handy sind Datumsfelder zu schmal), neue eigene Einträge als Felder */
    const tagText = (iso) => { const t = new Date(iso + "T12:00"); return `${TAGE[(t.getDay() + 6) % 7]} ${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}`; };
    const zeichneFerien = () => ferienBox.replaceChildren(...kurzliste(r.ferien.map((zeitraum, n) => {
      const weg = knopf("×", () => { r.ferien.splice(n, 1); zeichneFerien(); regeln({ sofort: true }); return Promise.resolve(); }, "rund", "");
      if (zeitraum[0] && zeitraum[1] && !neueFerien.has(zeitraum)) {
        return el("div", { class: "eh-eintrag eh-ferien" }, el("span", { class: "eh-breit",
          text: zeitraum[0] === zeitraum[1] ? `${tagText(zeitraum[0])} (1 Tag)` : `${tagText(zeitraum[0])} – ${tagText(zeitraum[1])}` }), weg);
      }
      return el("div", { class: "eh-eintrag spalte" },
        el("div", { class: "eh-reihe eng" }, el("span", { text: "von" }),
          eingabe(zeitraum[0], (v, i) => { zeitraum[0] = v; if (v && zeitraum[1]) regeln({ feld: i }); }, { type: "date", class: "eh-breit" }), weg),
        el("div", { class: "eh-reihe eng" }, el("span", { text: "bis" }),
          eingabe(zeitraum[1], (v, i) => { zeitraum[1] = v; if (v && zeitraum[0]) regeln({ feld: i }); }, { type: "date", class: "eh-breit" })));
    }), 4));
    zeichneFerien();

    const erinnerungBox = el("div", { class: "eh-liste" });
    const zeichneErinnerungen = () => erinnerungBox.replaceChildren(...f.erinnerungen.map((e, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        uhr(e.zeit, (v, i) => { e.zeit = v; if (e.text.trim()) familie({ feld: i }); }),
        eingabe(e.text, (v, i) => { e.text = v; if (v.trim()) familie({ feld: i }); }, { type: "text", maxlength: 120, placeholder: "z. B. Zähneputzen!", class: "eh-breit" }),
        knopf("×", () => { f.erinnerungen.splice(n, 1); zeichneErinnerungen(); familie({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      tageWahl(e.tage, (tage) => { e.tage = tage; if (e.text.trim()) familie(); }),
      segment([["immer", "immer"], ["schule", "nicht in den Ferien"], ["ferien", "nur in den Ferien"]], e.wann || "immer",
        (w) => { e.wann = w; if (e.text.trim()) familie({ sofort: true }); }),
      zeile("Klang", klangWahl(e.klang, (k) => { if (k) e.klang = k; else delete e.klang; if (e.text.trim()) familie({ sofort: true }); }, { art: "erinnerung" })))));
    zeichneErinnerungen();

    const b = f.bewegungspause, l = f.lernbonus;
    const gn = d.apps.find((a) => a.id === "gute-nacht");
    return {
      timer: karte("Wie viel Spielzeit am Tag?",
        el("h4", { text: "📺 Bildschirmzeit (alles zusammen)" }), timer("schultag"), timer("frei"),
        el("h4", { text: "🎮 davon höchstens Gaming" }), timer("schultag", "gaming_min"), timer("frei", "gaming_min"),
        el("h4", { text: "🌐 davon höchstens Internet" }), timerLeer("schultag", "internet_min"), timerLeer("frei", "internet_min"),
        el("h4", { text: "🎬 davon höchstens Filme & Videos" }), timerLeer("schultag", "multimedia_min"), timerLeer("frei", "multimedia_min"),
        hilfe("Bildschirmzeit gilt für alle Apps, die Zeit kosten. Gaming-, Internet- und Multimedia-Zeit sind Teile davon: Ist ein Teil " +
              "aufgebraucht, gehen nur diese Apps nicht mehr, alles andere schon. Internet und Multimedia leer lassen = kein eigenes Limit. " +
              "Welche App wovon abzieht, steht unter Apps (je App „Wovon geht die Zeit ab?“)."),
        zeile("Fernseher aus, wenn der Timer abgelaufen ist", schalter(f.tv_aus_bei_zeitende, (an) => { f.tv_aus_bei_zeitende = an; familie({ sofort: true }); }))),
      sperrzeiten: karte("Sperrzeiten (z. B. Nacht, Schule)", sperrBox,
        hilfe("In einer Sperrzeit sind alle Apps gesperrt – außer die, die sie ausdrücklich erlauben (Inhalte → Apps & Kacheln → „erlaubt in“). 10, 5 und 1 Minute vorher kommt ein Hinweis."),
        knopf("+ Sperrzeit", () => { r.sperrzeiten.push({ name: "Pause " + (r.sperrzeiten.length + 1), von: "12:00", bis: "13:00",
          tage: [0, 1, 2, 3, 4, 5, 6], ferien_frei: false, nacht: false }); zeichneSperren(); regeln({ sofort: true }); return Promise.resolve(); }, "leise", "")),
      gutenacht: karte("Gute Nacht (Hörbuch zum Einschlafen)",
        zeile("Zur Nachtruhe automatisch öffnen", schalter(f.gute_nacht?.automatisch, (an) => { f.gute_nacht = { automatisch: an }; familie({ sofort: true }); })),
        hilfe("An: Zu Beginn der Nachtruhe öffnet sich Gute Nacht und fragt nach der Zeit, dann geht das Hörbuch dort weiter, wo es gestern aufgehört hat. " +
              "Aus: ein 15-Sekunden-Countdown fragt „Fernseher aus / an / Gute Nacht“."),
        zeile("längster Sleep-Timer", auswahl([[15, "15 min"], [30, "30 min"], [45, "45 min"], [60, "1 Stunde"], [90, "1½ Stunden"], [120, "2 Stunden"]]
          .map(([w, t]) => [String(w), t]), String(f.hoerbuch?.schlaf_max_min ?? 60), (v) => { f.hoerbuch = { ...(f.hoerbuch || {}), schlaf_max_min: +v }; familie({ sofort: true }); })),
        hilfe(gn && gn.start ? "Hörbuch-Ordner: eingerichtet (Inhalte → Apps & Kacheln → Gute Nacht)." : "⚠️ Noch kein Hörbuch-Ordner: Inhalte → Apps & Kacheln → Gute Nacht → Freigabelink eintragen.")),
      wecker: karteWecker(),
      ferien: karte("Ferien und freie Tage",
        zeile("Bundesland", auswahl([["", "bitte wählen …"], ...Object.entries(d.bundeslaender || {}).sort((a, b) => a[1].localeCompare(b[1]))],
          r.bundesland || "", (v) => { r.bundesland = v; landKnopf.disabled = !v; })),
        zeile("gesetzliche Feiertage mit eintragen", schalter(r.ferien_feiertage !== false, (an) => { r.ferien_feiertage = an; })),
        zeile("jedes Jahr automatisch", schalter(r.ferien_auto, (an) => { r.ferien_auto = an; if (r.bundesland) regeln({ sofort: true }); })),
        landKnopf,
        hilfe(BUNDESLAND_HINWEIS + (d.ferien_bekannt_bis ? ` Bekannt bis ${d.ferien_bekannt_bis.split("-").reverse().join(".")}.` : "")),
        el("h4", { text: "Eingetragen" }), ferienBox,
        knopf("+ eigene freie Tage", () => { const z = ["", ""]; neueFerien.add(z); r.ferien.unshift(z); zeichneFerien(); return Promise.resolve(); }, "leise", ""),
        hilfe("Eigene Einträge (z. B. bewegliche Ferientage der Schule) bleiben beim Eintragen erhalten.")),
      klaengeEigen: karteEigeneKlaenge(),
      erinnerungen: karte("Erinnerungen", erinnerungBox,
        el("div", { class: "eh-feld" }, el("span", { text: "Klang für Nachrichten von Mama oder Papa" }),
          klangWahl(f.klang_nachricht, (k) => { f.klang_nachricht = k; familie({ sofort: true }); }, { art: "klingel" })),
        hilfe("Erscheinen zur Uhrzeit am Fernseher (mit ihrem Klang, ▶ zum Anhören) und bleiben stehen, bis sie mit OK bestätigt werden – alle 5 Minuten kommen sie wieder. " +
              "„nicht in den Ferien“: z. B. Sportsachen oder Training – an Ferien und Feiertagen (Zeit → Spielzeit & Sperrzeiten → Ferien) kommt sie dann nicht."),
        knopf("+ Erinnerung", () => { f.erinnerungen.push({ zeit: "19:00", text: "", tage: [0, 1, 2, 3, 4, 5, 6], wann: "immer" }); zeichneErinnerungen(); return Promise.resolve(); }, "leise", "")),
      bewegung: karte("Bewegungspause",
        zeile("Bewegungspause", schalter(b.aktiv, (an) => { b.aktiv = an; familie({ sofort: true }); })),
        zeile("nach … Spielen am Stück", zahl(b.nach_min, 10, 240, (v, i) => { b.nach_min = v; familie({ feld: i }); }), el("small", { text: "min" })),
        zeile("Dauer", zahl(b.dauer_min, 1, 15, (v, i) => { b.dauer_min = v; familie({ feld: i }); }), el("small", { text: "min" })),
        el("details", { class: "eh-mehr eh-bewegung-liste" }, el("summary", { text: "Bei welchen Angeboten? (antippen)" }),
          hilfe("Gezählt wird nur die Zeit in den eingeschalteten Angeboten. Alles andere (z. B. die Startseite) zählt als Erholung."),
          ...[...d.apps.map((a) => [a, false]), ...(d.spielzimmer || []).map((a) => [a, true])].map(([a, eingebaut]) =>
            zeile(a.name, schalter(a.bewegung ?? ["zaehlt", "gaming"].includes(a.zeit), (an) => {
              a.bewegung = an; (eingebaut ? spielzimmer : apps)({ sofort: true }); }))))),
      lernbonus: karte("Lernen bringt Spielzeit",
        zeile("Lernbonus", schalter(l.aktiv, (an) => { l.aktiv = an; familie({ sofort: true }); })),
        zeile("je … Lernen", zahl(l.lernen_min, 5, 120, (v, i) => { l.lernen_min = v; familie({ feld: i }); }), el("small", { text: "min" })),
        zeile("gibt es Bonus", zahl(l.bonus_min, 1, 60, (v, i) => { l.bonus_min = v; familie({ feld: i }); }), el("small", { text: "min" })),
        zeile("höchstens am Tag", zahl(l.max_bonus_min, 0, 240, (v, i) => { l.max_bonus_min = v; familie({ feld: i }); }), el("small", { text: "min" })),
        el("details", {}, el("summary", { text: "Wie wird geprüft?" }),
          zeile("mindestens Tasten pro Minute", zahl(l.tasten_pro_minute ?? 3, 1, 30, (v, i) => { l.tasten_pro_minute = v; familie({ feld: i }); })),
          zeile("„Bist du noch da?“ alle", zahl(l.check_min ?? 10, 3, 60, (v, i) => { l.check_min = v; familie({ feld: i }); }), el("small", { text: "min" })),
          hilfe("Es zählen nur aktive Minuten. Wer die Frage (drei Pfeile in Folge) verpasst, bekommt die Zeit seit der letzten Frage nicht gutgeschrieben."))),
      lautstaerke: karte("Ton und Lautstärke",
        zeile("höchstens", zahl(d.einstellungen.ton?.max ?? 100, 20, 100, (v, i) => {
          d.einstellungen.ton = { ...(d.einstellungen.ton || {}), max: v }; einstellung("ton", d.einstellungen.ton, { feld: i }); }), el("small", { text: "%" })),
        hilfe("Am Fernseher: GELB, dann ↑ ↓ (Controller: Back + ↑ ↓). Die TV-Lautstärketasten regeln nur den Fernseher selbst."),
        zeile("Ton automatisch in den Bluetooth-Kopfhörer", schalter(d.einstellungen.ton?.kopfhoerer_auto !== false, (an) => {
          d.einstellungen.ton = { ...(d.einstellungen.ton || {}), kopfhoerer_auto: an };
          einstellung("ton", d.einstellungen.ton, { sofort: true });
        }))),
    };
  }

  /* ================================================================ Apps */
  /* 4.6: eingebaute Spiele speichern - je Spiel an/aus, Zeitart, Limit, Sperrzeiten, Bewegungspause */
  const SPIELZIMMER_FELDER = ["aktiv", "zeit", "limit_min", "sperr_erlaubt", "bewegung", "erst_lernen"];   /* 8.0.64 */
  const spielzimmer = (opt) => einstellung("spielzimmer", Object.fromEntries((d.spielzimmer || []).map((a) =>
    [a.id, Object.fromEntries(SPIELZIMMER_FELDER.filter((f) => a[f] !== undefined).map((f) => [f, a[f]]))])), opt);
  /* Handy-Spiele und Fotoalbum haben schon einen eigenen Schalter - die Kachel nutzt genau den */
  const EIGENER_SCHALTER = {
    "spiel-handys": { lies: () => Boolean(d.einstellungen.handyspiele?.aktiv),
      setze: (an) => { d.einstellungen.handyspiele = { ...(d.einstellungen.handyspiele || {}), aktiv: an }; einstellung("handyspiele", d.einstellungen.handyspiele, { sofort: true }); } },
    "spiel-fotoalbum": { lies: () => Boolean(d.einstellungen.fotoalbum?.erlaubt),
      setze: (an) => { d.einstellungen.fotoalbum = { ...(d.einstellungen.fotoalbum || {}), erlaubt: an }; einstellung("fotoalbum", d.einstellungen.fotoalbum, { sofort: true }); } },
  };
  const appAn = (app) => (EIGENER_SCHALTER[app.id] ? EIGENER_SCHALTER[app.id].lies() && app.aktiv !== false : app.aktiv !== false);

  /* ================================================================ 6.9.38: Apps - Übersicht und Detailseite */
  const alleApps = () => [...d.apps.map((app) => ({ app, eingebaut: false })),
                          ...(d.spielzimmer || []).map((app) => ({ app, eingebaut: true }))];
  const startBereich = ({ app, eingebaut }) => bereichVon(eingebaut ? { ...app, typ: app.typ || "spiel" } : app);
  const nichtEingerichtet = ({ app, eingebaut }) => !eingebaut && !app.start && !["konsole", "youtube"].includes(app.typ);
  function appText({ app, eingebaut }) {
    const l = app.limit_min;
    const limit = !hatLimit(app) ? "" : typeof l === "number" ? ` · höchstens ${l} min` : ` · höchstens ${l.schultag ?? "–"}/${l.frei ?? "–"} min`;
    const erlaubt = app.sperr_erlaubt === "alle" ? " · auch in Sperrzeiten" :
      (app.sperr_erlaubt || []).length ? ` · erlaubt in: ${app.sperr_erlaubt.join(", ")}` : "";
    return (appAn(app) ? "" : "ausgeschaltet · ") + (eingebaut ? "" : `${TYP_NAME[app.typ] || app.typ} · `) +
      ZEIT_KURZ[zeitart(app)] + limit + erlaubt + (nichtEingerichtet({ app, eingebaut }) ? " · ⚠️ nicht eingerichtet" : "");
  }
  function sichtbarSchalter(e, danach) {
    const { app, eingebaut } = e, speichern = eingebaut ? spielzimmer : apps;
    const sch = schalter(appAn(app), (an) => {
      if (EIGENER_SCHALTER[app.id]) { EIGENER_SCHALTER[app.id].setze(an); if (an && app.aktiv === false) { app.aktiv = true; speichern({ sofort: true }); } }
      else { app.aktiv = an; speichern({ sofort: true }); }
      danach?.();
    });
    sch.setAttribute("aria-label", `${app.name} auf der Startseite zeigen`);
    sch.addEventListener("click", (ev) => ev.stopPropagation());
    return sch;
  }

  let appSuche = "", appFilter = "alle";
  const APP_FILTER = [["alle", "Alle"], ["aus", "Aus"], ["offen", "⚠️ Einrichten"], ["zeit", "⏱ Zeit"]];
  const passt = (e) => (!appSuche || e.app.name.toLowerCase().includes(appSuche)) &&
    (appFilter === "alle" || (appFilter === "aus" && !appAn(e.app)) || (appFilter === "offen" && nichtEingerichtet(e)) ||
     (appFilter === "zeit" && ["zaehlt", "gaming"].includes(zeitart(e.app))));

  /* 8.0.46: Apps neu - Startseite = je Bereich eine Karte mit Zahlen; ein Tipp öffnet die Liste dieses Bereichs
     (Schalter, Reihenfolge, Zeit für alle). Suche und Filter zeigen die Treffer aus allen Bereichen. */
  function seiteApps() {
    const e = offen && alleApps().find((x) => x.app.id === offen);
    if (e) return appDetail(e);
    const liste = alleApps();
    const bereichOffen = offen && offen.startsWith("bereich-") ? BEREICHE.find((b) => "bereich-" + b.id === offen) : null;
    if (bereichOffen) return appBereich(bereichOffen, liste);
    const inhalt = el("div", { class: "eh-app-gruppen" });
    const zeige_ = () => {
      if (appSuche || appFilter !== "alle") {                    /* Treffer aus allen Bereichen */
        inhalt.replaceChildren(...BEREICHE.map((b) => {
          const drin = sortiert(b.id, liste.filter((x) => startBereich(x) === b.id && passt(x)));
          return drin.length ? el("section", { class: "eh-karte eh-gruppe", "data-gruppe": b.id },
            el("h3", { class: "eh-gruppe-kopf" }, el("span", { text: `${b.symbol} ${b.name}` }), el("small", { text: `${drin.length}` })),
            ...drin.map((x) => appZeile(x))) : null;
        }).filter(Boolean));
        if (!inhalt.children.length) inhalt.append(hilfe("Keine App passt zur Suche."));
        return;
      }
      inhalt.replaceChildren(el("div", { class: "eh-bereich-raster" }, ...BEREICHE.map((b) => {
        const drin = liste.filter((x) => startBereich(x) === b.id);
        if (!drin.length) return null;
        const an = drin.filter((x) => appAn(x.app)).length, offen_ = drin.filter(nichtEingerichtet).length;
        const k = el("button", { type: "button", class: "eh-bereich-karte", "data-gruppe": b.id },
          el("span", { class: "eh-bereich-symbol", text: b.symbol }),
          el("b", { text: b.name }),
          el("small", { text: `${an} an` + (drin.length - an ? ` · ${drin.length - an} aus` : "") }),
          offen_ ? el("small", { class: "eh-warn", text: `⚠️ ${offen_} einrichten` }) : null);
        k.addEventListener("click", () => geheZu("apps", "bereich-" + b.id));
        return k;
      }).filter(Boolean)));
    };
    const suche = el("input", { type: "search", placeholder: "🔍 App suchen …", class: "eh-breit eh-suche", value: appSuche });
    suche.addEventListener("input", () => { appSuche = suche.value.trim().toLowerCase(); zeige_(); });
    const filter = segment(APP_FILTER, appFilter, (w) => { appFilter = w; zeige_(); });
    zeige_();
    const offenZahl = liste.filter(nichtEingerichtet).length;
    return [el("h2", { class: "eh-reiter-titel", text: "Apps & Kacheln" }),
            hilfe("Wie auf der Startseite eures Kindes: je Bereich eine Karte. Antippen zeigt die Apps darin – mit Schalter zum Ausblenden, " +
                  "Reihenfolge und „Zeit für alle“. Suche und Filter durchsuchen alle Bereiche."),
            el("div", { class: "eh-app-werkzeug" }, suche, filter),
            offenZahl ? el("p", { class: "eh-hinweis-warn", text: `⚠️ ${offenZahl} ${offenZahl === 1 ? "App muss" : "Apps müssen"} noch eingerichtet werden.` }) : null,
            inhalt, neueApp()].filter(Boolean);
  }
  function appBereich(b, liste) {
    const box = el("div");
    const zeige_ = () => {
      const drin = sortiert(b.id, liste.filter((x) => startBereich(x) === b.id));
      box.replaceChildren(el("section", { class: "eh-karte eh-gruppe", "data-gruppe": b.id },
        zeitFuerAlle(b, drin), ...drin.map((x, i) => appZeile(x, { bereich: b.id, oben: i === 0, unten: i === drin.length - 1, neu: zeige_ }))));
    };
    zeige_();
    const zurueck = el("a", { href: "#apps", class: "eh-zurueck", text: "‹ Alle Bereiche" });
    zurueck.addEventListener("click", (ev) => { ev.preventDefault(); geheZu("apps"); });
    return [el("div", { class: "eh-detail-kopf" }, zurueck, el("h2", { class: "eh-reiter-titel", text: `${b.symbol} ${b.name}` })),
            hilfe("↑ ↓ ändert die Reihenfolge auf der Startseite. Antippen öffnet die Einstellungen einer App."), box];
  }

  /* 6.9.52: Reihenfolge je Bereich (wie auf der Startseite) */
  const reihenfolge = () => (d.kachel_reihenfolge = d.kachel_reihenfolge || {});
  function sortiert(bereich, liste_) {
    const r = reihenfolge()[bereich] || [];
    const rang = (x) => { const i = r.indexOf(x.app.id); return i < 0 ? 1e6 : i; };
    return liste_.map((x, i) => [x, i]).sort((a, b) => rang(a[0]) - rang(b[0]) || a[1] - b[1]).map(([x]) => x);
  }
  function verschiebe(bereich, id, schritt, neu) {
    const alle_ = sortiert(bereich, alleApps().filter((x) => startBereich(x) === bereich)).map((x) => x.app.id);
    const i = alle_.indexOf(id), j = i + schritt;
    if (i < 0 || j < 0 || j >= alle_.length) return;
    [alle_[i], alle_[j]] = [alle_[j], alle_[i]];
    reihenfolge()[bereich] = alle_;
    einstellung("kachel_reihenfolge", reihenfolge(), { sofort: true });
    neu();
  }

  function appZeile(e, ort = null) {
    const { app } = e;
    const unter = el("small", { text: appText(e) });
    const zeile_ = el("div", { class: "eh-app-zeile" + (appAn(app) ? "" : " eh-aus"), "data-app": app.id });
    const name = el("button", { type: "button", class: "eh-app-name" }, el("b", { text: app.name }), unter);
    name.addEventListener("click", () => geheZu("apps", app.id));
    const pfeile = ort && !appSuche && appFilter === "alle" ? el("span", { class: "eh-pfeile" },
      ...[["↑", -1, ort.oben], ["↓", 1, ort.unten]].map(([t, s_, aus]) => {
        const k = el("button", { type: "button", class: "eh-knopf rund", text: t, "aria-label": t === "↑" ? "nach oben" : "nach unten" });
        k.disabled = aus;
        k.addEventListener("click", (ev) => { ev.stopPropagation(); verschiebe(ort.bereich, app.id, s_, ort.neu); });
        return k;
      })) : null;
    zeile_.append(...[pfeile, name, schnellSchalter(e), sichtbarSchalter(e, () => { unter.textContent = appText(e); zeile_.classList.toggle("eh-aus", !appAn(app)); }),
                  el("span", { class: "eh-pfeil", text: "›" })].filter(Boolean));
    return zeile_;
  }

  /* 8.0.83: „Erst nach dem Lernen“ und „Bewegungspause“ direkt in der Liste (vorher nur auf der Detailseite der App).
     Gleiche Felder und Vorgaben wie auf der Detailseite; Lern-Apps sind nie „erst nach dem Lernen“. */
  function schnellSchalter(e) {
    const { app, eingebaut } = e;
    const speichern = eingebaut ? spielzimmer : apps;
    const knopf_ = (text, titel, an, setze) => {
      const k = el("button", { type: "button", class: "eh-app-chip" + (an ? " an" : ""), "aria-pressed": String(an), title: titel, "aria-label": titel, text });
      k.addEventListener("click", (ev) => {
        ev.stopPropagation();
        an = !an; k.classList.toggle("an", an); k.setAttribute("aria-pressed", String(an));
        setze(an); speichern({ sofort: true });
      });
      return k;
    };
    const teile = [];
    if (!app.lernen) teile.push(knopf_("📚 erst lernen", "Erst nach dem Lernen (Erst-dann)", app.erst_lernen ?? zeitart(app) === "gaming",
                                       (an) => { app.erst_lernen = an; }));
    teile.push(knopf_("🤸 Pause", "Bewegungspause", app.bewegung ?? ["zaehlt", "gaming", "internet", "multimedia"].includes(app.zeit),
                      (an) => { app.bewegung = an; }));
    return el("span", { class: "eh-app-schalter" }, ...teile);
  }

  /* 6.9.39: Zeit für alle Apps eines Bereichs auf einmal (eine Sammel-Einstellung, kein neues Datenmodell:
     sie setzt die Felder jeder App; danach kann jede App einzeln abweichen) */
  const limitKurz = (app) => { const l = app.limit_min; return !hatLimit(app) ? "" : typeof l === "number" ? `${l}` : `${l.schultag ?? "–"}/${l.frei ?? "–"}`; };
  function zeitFuerAlle(b, drin) {
    const arten = new Set(drin.map(({ app }) => zeitart(app) + "|" + limitKurz(app)));
    const erste = drin[0].app;
    const stand = arten.size === 1 ? ZEIT_KURZ[zeitart(erste)] + (limitKurz(erste) ? ` · höchstens ${limitKurz(erste)} min` : "") : "unterschiedlich";
    let wahl = arten.size === 1 ? zeitart(erste) : "gaming";
    const lim = { schultag: "", frei: "" };
    if (arten.size === 1 && typeof erste.limit_min === "object" && erste.limit_min) Object.assign(lim, erste.limit_min);
    const limitBox = el("div");
    const feld = (art) => eingabe(lim[art] ?? "", (v) => { lim[art] = v; }, { type: "number", min: 1, max: 600, placeholder: "–", class: "eh-zahl" });
    const zeigeLimit = () => limitBox.replaceChildren(...(wahl === "frei" ? [] : [
      zeile("höchstens am Schultag", feld("schultag"), el("small", { text: "min" })),
      zeile("höchstens Wochenende/Ferien", feld("frei"), el("small", { text: "min" }))]));
    zeigeLimit();
    const box = el("details", { class: "eh-alle" },
      el("summary", {}, el("span", { text: "⏱ Zeit für alle" }), el("small", { text: stand })),
      hilfe(`Setzt alle ${drin.length} Apps in „${b.name}“ auf einmal. Einzelne Apps könnt ihr danach auf ihrer Seite anders einstellen.`),
      segment(ZEIT_WAHL, wahl, (w) => { wahl = w; zeigeLimit(); }), limitBox,
      knopf(`Für alle ${drin.length} übernehmen`, async () => {
        const zahl_ = (v) => (v === "" || v == null ? null : Math.max(1, Math.min(600, +v)));
        const neuLimit = Object.fromEntries(["schultag", "frei"].map((a) => [a, zahl_(lim[a])]).filter(([, v]) => v));
        for (const { app } of drin) {
          if (wahl === "frei") { app.zeit = "frei"; delete app.limit_min; continue; }
          app.zeit = wahl === "limit" ? "frei" : wahl;
          if (Object.keys(neuLimit).length) app.limit_min = { ...neuLimit };
          else if (wahl === "limit") app.limit_min = { schultag: 30, frei: 60 };
          else delete app.limit_min;
        }
        const eigene = drin.some((e) => !e.eingebaut), eingebaute = drin.some((e) => e.eingebaut);
        if (eigene) await sende("/api/eltern/apps", { apps: d.apps });
        if (eingebaute) await sende("/api/eltern/einstellungen", { einstellungen: { spielzimmer: Object.fromEntries((d.spielzimmer || []).map((a) =>
          [a.id, Object.fromEntries(SPIELZIMMER_FELDER.filter((f) => a[f] !== undefined).map((f) => [f, a[f]]))])) } });
        zeichne();
      }, "haupt", "Für alle übernommen ✔"));
    return box;
  }

  /* Was zu einer App gehört (früher eigene Bereiche) */
  function verweis(reiter, bereich, text) {
    return karte("", hilfe("Das stellt ihr an anderer Stelle ein:"), knopf(text, () => { geheZu(reiter, bereich); return Promise.resolve(); }, "breit", ""));
  }
  function appInhalt(id) {
    const m = () => seiteMehr(), r = () => seiteRegeln();
    const INHALT = {
      youtube: () => [karteYoutube()],
      "spiel-bass": () => seiteBass(),
      "spiel-lernen": () => [karteLernKlasse(), karteEnglischWoerter()],          /* 8.0.22, 8.0.98 */
      "spiel-witz": () => [m().inhalte],
      "spiel-sticker": () => { const x = m(); return [x.stickerEigen, x.sticker]; },
      "spiel-gutschein": () => [m().gutscheine],
      "spiel-handys": () => [m().handyspiele],
      "spiel-wetter": () => [karteWetter()],
      "spiel-schule": () => [karteSchule()], klassenkiste: () => [karteSchule()],
      "spiel-kinderwelten": () => [karteKinderwelten()], kinderwelten: () => [karteKinderwelten()],
      "spiel-news": () => [karteNews()],
      "spiel-fotoalbum": () => [m().fotoalbum],
      "spiel-malen": () => [m().bilder],
      "gute-nacht": () => [r().gutenacht],
      "spiel-wecker": () => [r().wecker],
      "spiel-hilfe": () => [karteHilfe()],
      "spiel-lieder": () => [karteLiedBastler(), verweis("mehr", "klaenge", "🥁 Ordner „Samples“ eintragen (Klänge)")],   /* 8.0.129 */
      "spiel-meintag": () => [verweis("meintag", "meintag", "📋 Mein Tag einstellen")],
      "spiel-franzi": () => [verweis("franzi", "franzi", "🐾 Franzi einstellen"), verweis("franzi", "shop", "🛍️ Sterne-Shop")],
      "spiel-nachrichten": () => [verweis("mehr", "telegram", "💬 Telegram & Kontakte")],
      "spiel-gestalten": () => [verweis("aussehen", "design", "🎨 Farben & Animationen")],
      "archiv-video": () => [karteArchiv("video"), karteMetadaten("video")],
      "archiv-musik": () => [karteArchiv("musik"), karteMetadaten("musik"), kartePlaylisten()],
    };
    return (INHALT[id]?.() || []).filter(Boolean);
  }

  /* 6.9.41: Archiv-Ordner (Filme, Musik) - Ordner eintragen, Inhalt laden, Einträge einzeln freigeben; Filme als Belohnung */
  /* 8.0.25: Cover, Beschreibungen und Titellisten per Knopf (MusicBrainz / TMDB mit eigenem Schlüssel) */
  function karteMetadaten(art) {
    const film = art === "video";
    const md = d.einstellungen.metadaten = d.einstellungen.metadaten || {};
    const stand = el("small", { class: "eh-hilfe" });
    const zeigeStand = (st) => {
      const s_ = st || d.metadaten_stand || {};
      stand.textContent = s_.laeuft ? `⏳ Hole Infos … ${s_.fertig} von ${s_.gesamt || "?"} (gefunden: ${s_.gefunden})`
        : `${film ? s_.filme ?? 0 : s_.musik ?? 0} ${film ? "Filme/Serien" : "Alben"} mit Infos` + (s_.fehler ? ` · ⚠️ ${s_.fehler}` : "");
      if (s_.laeuft) setTimeout(() => hole("/api/eltern/metadaten").then((n) => { d.metadaten_stand = n; zeigeStand(n); }).catch(() => {}), 2500);
    };
    zeigeStand();
    const holen = (neu) => sende("/api/eltern/metadaten", { art, neu }).then((n) => { d.metadaten_stand = n; zeigeStand(n); return n; });
    return karte(film ? "🎞️ Cover & Beschreibungen" : "💿 Cover & Titellisten",
      hilfe(film ? "Holt für jeden freigegebenen Film und jede Serie Poster, Jahr und eine kurze Beschreibung von TMDB (The Movie Database) – " +
                   "nur wenn ihr den Knopf drückt, gespeichert auf dem Fernseher. Dafür braucht ihr einen kostenlosen TMDB-Schlüssel."
                 : "Holt für jedes Album (Künstler-Ordner → Album-Ordner) Cover, Jahr und Titelliste von MusicBrainz – ohne Konto, nur wenn ihr " +
                   "den Knopf drückt, gespeichert auf dem Fernseher. Eigene Cover im Ordner (cover.jpg) bleiben, wo nichts gefunden wird."),
      film ? el("div", { class: "eh-feld" }, el("span", { text: "TMDB-Schlüssel (API-Schlüssel v3, wird danach nicht mehr angezeigt)" }),
        eingabe(md.tmdb || "", (v, i) => { md.tmdb = v.trim(); einstellung("metadaten", md, { feld: i }); },
          { type: "password", class: "eh-breit", autocomplete: "off", placeholder: "32 Zeichen von themoviedb.org → Einstellungen → API" })) : null,
      el("div", { class: "eh-reihe" }, knopf("🔎 Infos holen", () => holen(false), "haupt", "Läuft ✔"), knopf("Alles neu holen", () => holen(true), "leise", "Läuft ✔")),
      stand,
      film ? filmeVonHand() : null,
      film ? hilfe("Dieses Produkt nutzt die TMDB-API, ist aber nicht von TMDB unterstützt oder zertifiziert.")
           : hilfe("Daten: MusicBrainz und Cover Art Archive (frei nutzbar)."));
  }

  /* 8.0.45: Filme einzeln - ohne Cover zuerst; 🔍 sucht bei TMDB, ein Tipp auf ein Poster übernimmt Titel, Beschreibung und Cover */
  function filmeVonHand() {
    const box = el("div", { class: "eh-liste" });
    const auf = el("details", { class: "eh-mehr" }, el("summary", { text: "🔍 Filme einzeln prüfen und von Hand suchen" }), box);
    const laden = () => hole("/api/eltern/metadaten-filme").then(({ filme }) => {
      filme.sort((a, b) => a.cover - b.cover || a.name.localeCompare(b.name));
      const ohne = filme.filter((f) => !f.cover).length;
      box.replaceChildren(hilfe(`${filme.length} freigegeben, ${ohne} ohne Cover.`), ...filme.map(filmZeile));
    }).catch((e) => box.replaceChildren(hilfe("⚠️ " + fehlerText(e))));
    auf.addEventListener("toggle", () => { if (auf.open && !box.childElementCount) laden(); });
    function filmZeile(f) {
      const ergebnis = el("div", { class: "eh-film-treffer" });
      const feld = eingabe(f.suche, () => {}, { type: "text", class: "eh-breit", maxlength: 100 });
      const suchen = () => sende("/api/eltern/metadaten-suche", { text: feld.value }).then(({ treffer }) => {
        ergebnis.replaceChildren(...(treffer.length ? treffer.map((t) => {
          const b = el("button", { class: "eh-film-wahl", type: "button" },
            t.poster ? el("img", { src: t.poster, alt: "", loading: "lazy" }) : el("div", { class: "eh-film-leer", text: "🎞️" }),
            el("b", { text: t.titel }), el("small", { text: `${t.jahr || "?"} · ${t.art === "tv" ? "Serie" : "Film"}` }));
          b.addEventListener("click", () => sende("/api/eltern/metadaten-waehlen", { pfad: f.pfad, id: t.id, art: t.art })
            .then((e) => { zeige(`Übernommen: ${e.titel}`); laden(); }).catch((e) => zeige(fehlerText(e), true)));
          return b;
        }) : [hilfe("Nichts gefunden – anders schreiben, z. B. ohne Untertitel oder auf Englisch.")]));
        return { treffer };
      });
      const zeile_ = el("div", { class: "eh-eintrag spalte" },
        el("div", { class: "eh-app-name" }, el("b", { text: `${f.cover ? "✔" : "–"} ${f.titel || f.name}` }),
          el("small", { text: (f.titel ? f.name : "noch keine Infos") + (f.jahr ? ` · ${f.jahr}` : "") + (f.von_hand ? " · von Hand gewählt" : "") })));
      const such = el("div", { class: "eh-film-suche", hidden: true }, el("div", { class: "eh-reihe eng" }, feld, knopf("Suchen", suchen, "haupt", "")), ergebnis);
      zeile_.append(knopf("🔍", () => { such.hidden = !such.hidden; return Promise.resolve(); }, "leise rund", ""), such);
      return zeile_;
    }
    return auf;
  }

  /* 8.0.17: Playlisten - ihr legt Listen an, euer Kind füllt sie am Fernseher (beim Lied 📋) */
  function kartePlaylisten() {
    const pl = d.einstellungen.playlisten = d.einstellungen.playlisten || d.playlisten || [];
    const speichernP = (opt) => einstellung("playlisten", pl.filter((p) => p.name.trim()), opt);
    const SYMBOLE = ["🎉", "🌙", "🚗", "💃", "🎂", "🎄", "☀️", "🏃", "🧸", "🎵"].map((x) => [x, x]);
    const box = el("div", { class: "eh-liste" });
    const zeichne = () => box.replaceChildren(...pl.map((p, n) => el("div", { class: "eh-reihe eng eh-playlist" },
      auswahl(SYMBOLE, p.symbol || "🎵", (v) => { p.symbol = v; speichernP({ sofort: true }); }),
      eingabe(p.name, (v, i) => { p.name = v; if (v.trim()) speichernP({ feld: i }); }, { type: "text", maxlength: 30, class: "eh-breit", placeholder: "Name der Liste" }),
      knopf("×", () => { pl.splice(n, 1); zeichne(); speichernP({ sofort: true }); return Promise.resolve(); }, "rund", ""))));
    zeichne();
    return karte("📋 Playlisten",
      hilfe("Am Fernseher drückt euer Kind in einem Album beim Lied auf 📋 und wählt eine Liste. Die Listen stehen oben auf der Musik-Seite " +
            "und spielen wie ein Album. Name oder Symbol ändern behält die Lieder; × löscht die Liste."),
      box,
      pl.length < 8 ? knopf("+ Liste", () => {
        let id = "liste-1"; for (let i = 1; pl.some((p) => p.id === id); i++) id = "liste-" + i;
        pl.push({ id, name: "Neue Liste", symbol: "🎵" }); zeichne(); speichernP({ sofort: true }); return Promise.resolve(); }, "leise", "") : null);
  }
  function karteArchiv(art) {
    const a = d.archiv = d.archiv || {};
    const x = a[art] = Object.assign({ ordner: "", freigaben: {} }, a[art] || {});
    const speichernA = (opt) => einstellung("archiv", d.archiv, opt);
    const film = art === "video";
    const liste = el("div", { class: "eh-liste eh-archiv-liste" });
    const stand = el("p", { class: "eh-hilfe" });
    let eintraege = [];
    const zeichneListe = () => {
      const n = Object.keys(x.freigaben).length;
      stand.textContent = !x.ordner ? "Noch kein Ordner eingetragen." : eintraege.length ? `${n} von ${eintraege.length} freigegeben.` : stand.textContent;
      liste.replaceChildren(...eintraege.map((e) => {
        const fr = x.freigaben[e.pfad];
        const reihe = el("div", { class: "eh-eintrag spalte eh-archiv", "data-pfad": e.pfad });
        reihe.append(zeile(`${e.ordner ? "📁" : film ? "🎬" : "🎵"} ${e.name}`, schalter(Boolean(fr), (an) => {
          if (an) x.freigaben[e.pfad] = film ? { frei: false, sperre: false } : {}; else delete x.freigaben[e.pfad];
          zeichneListe(); speichernA({ sofort: true });
        })));
        if (fr && film) {
          const chip = (feld, text) => {
            const k = el("button", { type: "button", class: fr[feld] ? "an" : "", text });
            k.addEventListener("click", () => { fr[feld] = !fr[feld]; k.classList.toggle("an", fr[feld]); speichernA({ sofort: true }); });
            return k;
          };
          reihe.append(el("div", { class: "eh-tage eh-chips-breit" }, chip("frei", "🎁 zählt nicht zur Zeit"), chip("sperre", "🌙 auch in Sperrzeiten")));
        }
        return reihe;
      }));
    };
    const laden_ = () => {
      if (!x.ordner) { eintraege = []; zeichneListe(); return Promise.resolve(); }
      stand.textContent = "Inhalt wird geladen …";
      return hole("/api/eltern/archiv?art=" + art).then((r) => { eintraege = r.eintraege || []; if (!eintraege.length) stand.textContent = "Der Ordner ist leer."; zeichneListe(); })
        .catch((f) => { eintraege = []; liste.replaceChildren(); stand.textContent = "⚠️ " + f.message; });
    };
    const feld = eingabe(x.ordner, (v, i) => {
      x.ordner = v.trim();
      speichere("archiv", () => sende("/api/eltern/einstellungen", { einstellungen: { archiv: d.archiv } }).then(laden_), { feld: i });
    }, { type: "url", placeholder: "http://server:8080/share/…", class: "eh-breit" });
    const alle = (an) => knopf(an ? "Alle freigeben" : "Keine", () => {
      x.freigaben = an ? Object.fromEntries(eintraege.map((e) => [e.pfad, x.freigaben[e.pfad] || (film ? { frei: false, sperre: false } : {})])) : {};
      zeichneListe(); speichernA({ sofort: true }); return Promise.resolve();
    }, "leise", "");
    laden_();
    return karte(film ? "🎬 Film-Archiv" : "🎵 Musik-Archiv",
      hilfe((film ? "Einen Ordner mit Filmen (am besten .mp4) im FileBrowser freigeben" : "Einen Ordner mit Musik (mp3 …) im FileBrowser freigeben") +
            " (unbefristet, ohne Passwort) und den Link eintragen. Dann jeden Eintrag einzeln freigeben – am Fernseher erscheint nur, was hier an ist." +
            (film ? " Ein Film als Belohnung kann ohne Zeitlimit laufen und/oder auch in Sperrzeiten (z. B. am Wochenende morgens)." : "")),
      ordnerVerweis(film ? "Film-Ordner" : "Musik-Ordner", x.ordner), stand,
      el("div", { class: "eh-reihe" }, alle(true), alle(false), knopf("Neu laden", () => laden_(), "leise", "")),
      liste);
  }

  function appDetail(e) {
    const { app, eingebaut } = e;
    const speichern = eingebaut ? spielzimmer : apps;
    const geaendert = (o) => speichern(o);
    const bereich_ = BEREICHE.find((b) => b.id === startBereich(e));             /* 8.0.46: zurück in den Bereich */
    const zurueck = el("a", { href: "#apps", class: "eh-zurueck", text: `‹ ${bereich_ ? bereich_.name : "Apps"}` });
    zurueck.addEventListener("click", (ev) => { ev.preventDefault(); geheZu("apps", bereich_ ? "bereich-" + bereich_.id : undefined); });
    const kopf = el("div", { class: "eh-detail-kopf" }, zurueck,
      el("h2", { class: "eh-reiter-titel", text: app.name }),
      zeile("auf der Startseite", sichtbarSchalter(e)),
      el("p", { class: "eh-hilfe", text: `${BEREICHE.find((b) => b.id === startBereich(e))?.name || ""}${eingebaut ? " · eingebaut" : " · " + (TYP_NAME[app.typ] || app.typ)}` }));
    /* Zeit */
    const limitBox = el("div");
    const limitFeld = (art) => {
      const l = app.limit_min;
      const wert = l == null ? "" : typeof l === "number" ? l : (l[art] ?? "");
      return eingabe(wert, (v, i) => {
        const neu = typeof app.limit_min === "object" && app.limit_min ? { ...app.limit_min } :
          (typeof app.limit_min === "number" ? { schultag: app.limit_min, frei: app.limit_min } : {});
        if (v === "") delete neu[art]; else neu[art] = +v;
        if (Object.keys(neu).length) app.limit_min = neu; else delete app.limit_min;
        geaendert({ feld: i });
      }, { type: "number", min: 1, max: 600, placeholder: "–", class: "eh-zahl" });
    };
    const zeigeLimit = () => limitBox.replaceChildren(...(zeitart(app) !== "frei" ? [
      zeile("höchstens am Schultag", limitFeld("schultag"), el("small", { text: "min" })),
      zeile("höchstens Wochenende/Ferien", limitFeld("frei"), el("small", { text: "min" })),
      zeitart(app) === "limit" ? null : hilfe("Leer lassen = keine eigene Grenze.")].filter(Boolean) : []));
    const erkl = hilfe(ZEIT_ERKLAERT[zeitart(app)]);
    const zeitKarte = karte("⏰ Zeit",
      el("div", { class: "eh-feld" }, el("span", { text: "Wovon geht die Zeit ab?" }),
        segment(ZEIT_WAHL, zeitart(app), (w) => {
          if (w === "frei") { app.zeit = "frei"; delete app.limit_min; }
          else if (w === "limit") { app.zeit = "frei"; if (!hatLimit(app)) app.limit_min = { schultag: 30, frei: 60 }; }
          else app.zeit = w;
          erkl.textContent = ZEIT_ERKLAERT[w]; zeigeLimit(); geaendert({ sofort: true }); })),
      erkl, limitBox, sperrWahl(app, () => geaendert({ sofort: true })),
      zeile("Bewegungspause", schalter(app.bewegung ?? ["zaehlt", "gaming", "internet", "multimedia"].includes(app.zeit), (an) => { app.bewegung = an; geaendert({ sofort: true }); })),
      /* 8.0.64: Erst-dann je App - ohne eigene Wahl gilt es für Apps mit Gaming-Zeit; Lern-Apps sind nie gesperrt */
      app.lernen ? null : zeile("📚 Erst nach dem Lernen (Erst-dann)", schalter(app.erst_lernen ?? zeitart(app) === "gaming", (an) => { app.erst_lernen = an; geaendert({ sofort: true }); })),
      app.lernen || d.erst_dann?.aktiv ? null : hilfe("Wirkt nur, wenn Erst-dann eingeschaltet ist (Regeln → Spielzeit → Erst-dann)."));
    zeigeLimit();
    /* Allgemein (nur eigene Apps haben Adresse, Bereich, Löschen) */
    const allgemein = [];
    if (!eingebaut && app.typ !== "konsole") {
      if (["hoerbuch", "video"].includes(app.typ)) allgemein.push(ordnerVerweis("Ordner dieser App", app.start));   /* 8.0.9 */
      else {
        const adresse = eingabe(app.start, (v, i) => { app.start = v.trim(); geaendert({ feld: i }); }, { type: "url", class: "eh-breit", placeholder: "https://…" });
        allgemein.push(el("div", { class: "eh-feld" }, el("span", { text: "Adresse" }), adresse));
      }
    }
    if (!eingebaut) {
      allgemein.push(zeile("Bereich auf der Startseite", auswahl([["", "automatisch"], ["start", "📨 Mein Zimmer"], ["spiele", "🎮 Spiele"],
        ["lernen", "🎓 Lernen"], ["musik", "🎵 Musik"], ["filme", "🎬 Filme"], ["retro", "🕹️ Retro"]], app.bereich || "",
        (v) => { if (v) app.bereich = v; else delete app.bereich; geaendert({ sofort: true }); })));
    }
    if (app.id === "plex") {
      allgemein.push(el("div", { class: "eh-feld" }, el("span", { text: "Kinderprofil in Plex (Name genau wie in Plex, ohne PIN)" }),
        eingabe(app.plex_profil || "", (v, i) => { if (v.trim()) app.plex_profil = v.trim(); else delete app.plex_profil; geaendert({ feld: i }); },
          { type: "text", maxlength: 40, class: "eh-breit", placeholder: "z. B. Kinder" })),
        hilfe("Erscheint beim Öffnen die Profilauswahl, wählt der Fernseher dieses Profil von selbst."));
    }
    if (!eingebaut && app.typ === "web") {
      allgemein.push(el("div", { class: "eh-feld" }, el("span", { text: "Weitere erlaubte Internetseiten" }),
        eingabe((app.domains || []).join(" "), (v, i) => { app.domains = v.split(/[\s,]+/).filter(Boolean); geaendert({ feld: i }); },
          { type: "text", class: "eh-breit", placeholder: "z. B. cdn.beispiel.de" })),
        zeile("Lernangebot (Lernbonus, Lern-Check)", schalter(app.lernen, (an) => { app.lernen = an; geaendert({ sofort: true }); })));
    }
    if (!eingebaut && app.typ !== "konsole") {
      allgemein.push(knopf("App löschen", async () => {
        if (!confirm(`„${app.name}“ wirklich löschen?`)) return;
        d.apps = d.apps.filter((a) => a !== app);
        await sende("/api/eltern/apps", { apps: d.apps });
        geheZu("apps");
      }, "gefahr leise", "Gelöscht ✔"));
    }
    const inhalt_ = appInhalt(app.id);
    return [kopf,
            nichtEingerichtet(e) ? el("p", { class: "eh-hinweis-warn", text: "⚠️ Diese App ist noch nicht eingerichtet – unten bei „Allgemein“ die Adresse eintragen." }) : null,
            ...(inhalt_.length ? [el("h3", { class: "eh-zwischen", text: "Inhalt" }), ...inhalt_] : []),
            zeitKarte,
            allgemein.length ? karte("⚙️ Allgemein", ...allgemein) : null].filter(Boolean);
  }

  /* In welchen Sperrzeiten ist die App trotzdem erlaubt? (Vorgabe: in keiner) */
  function sperrWahl(app, geaendert) {
    const box = el("div", { class: "eh-feld" }, el("span", { text: "Erlaubt in Sperrzeiten" }));
    const chips = el("div", { class: "eh-tage eh-chips-breit" });
    const zeige = () => {
      const alle = app.sperr_erlaubt === "alle";
      const liste = alle ? [] : (app.sperr_erlaubt || []);
      chips.replaceChildren(...d.regeln.sperrzeiten.map((s) => {
        const k = el("button", { type: "button", text: s.name, class: alle || liste.includes(s.name) ? "an" : "" });
        k.disabled = alle;
        k.addEventListener("click", () => {
          const neu = liste.includes(s.name) ? liste.filter((x) => x !== s.name) : liste.concat([s.name]);
          app.sperr_erlaubt = neu; zeige(); geaendert();
        });
        return k;
      }));
    };
    box.append(chips, zeile("immer erlaubt (auch in neuen Sperrzeiten)", schalter(app.sperr_erlaubt === "alle", (an) => {
      app.sperr_erlaubt = an ? "alle" : []; zeige(); geaendert(); })));
    zeige();
    return box;
  }

  /* 8.0.9: Ordner & Quellen - jede Freigabe mit klarem Namen, Speichern und Prüfen an einer Stelle */
  function ordnerListe() {
    const a = d.archiv = d.archiv || {};
    const fa = d.einstellungen.fotoalbum = Object.assign({ erlaubt: false, ordner: "", bildschirmschoner: false, auswahl: [] }, d.einstellungen.fotoalbum || {});
    const ds = d.design || {};
    const liste = [
      { id: "archiv-video", symbol: "🎬", titel: "Filme (Film-Archiv)", text: "Ordner mit Filmen und Serien (am besten .mp4).", wert: (a.video || {}).ordner || "",
        setze: (v) => { a.video = Object.assign({ ordner: "", freigaben: {} }, a.video || {}, { ordner: v }); return sende("/api/eltern/einstellungen", { einstellungen: { archiv: a } }); },
        weiter: ["apps", "archiv-video"] },
      { id: "archiv-musik", symbol: "🎵", titel: "Musik (Musik-Archiv)", text: "Ordner mit Musik – Künstler/Alben/Lieder (mp3 …).", wert: (a.musik || {}).ordner || "",
        setze: (v) => { a.musik = Object.assign({ ordner: "", freigaben: {} }, a.musik || {}, { ordner: v }); return sende("/api/eltern/einstellungen", { einstellungen: { archiv: a } }); },
        weiter: ["apps", "archiv-musik"] },
      ...(d.apps || []).filter((x) => ["hoerbuch", "video"].includes(x.typ)).map((x) => ({
        id: "app-" + x.id, symbol: x.typ === "video" ? "📼" : "🎧", titel: `${x.name} (${x.typ === "video" ? "Videos" : "Hörbücher"})`,
        text: x.id === "gute-nacht" ? "Hörbücher zum Einschlafen." : "Ordner dieser Kachel.", wert: x.start || "",
        setze: (v) => { x.start = v; return sende("/api/eltern/apps", { apps: d.apps }); }, weiter: ["apps", x.id] })),
      { id: "fotos", symbol: "🖼️", titel: "Fotos (Fotoalbum)", text: "Familienfotos für das Fotoalbum am Fernseher.", wert: fa.ordner || "",
        setze: (v) => { fa.ordner = v; return sende("/api/eltern/einstellungen", { einstellungen: { fotoalbum: fa } }); }, weiter: ["mehr", "bilder"] },
      { id: "wecktoene", symbol: "⏰", titel: "Wecktöne", text: "Lieder/Töne, die das Kind als Weckton wählen kann.", wert: (d.wecker || {}).toene || "",
        setze: (v) => { d.wecker.toene = v; return sende("/api/eltern/einstellungen", { einstellungen: { wecker: d.wecker } }); }, weiter: ["regeln", "abend"] },
      { id: "hintergruende", symbol: "🌄", titel: "Hintergründe", text: "Eigene Bilder für die Startseite (1920 × 1080).", wert: ds.hintergrund_ordner || "",
        setze: (v) => { ds.hintergrund_ordner = v; return sende("/api/eltern/einstellungen", { einstellungen: { design: { erlaubt: ds.erlaubt, ansichten: ds.ansichten,
          abend_aktiv: ds.abend_aktiv, abend_ab: ds.abend_ab, morgen_ab: ds.morgen_ab, animation: ds.animation || "sparsam",
          hintergruende: ds.hintergruende || {}, hintergrund_ordner: v } } }); }, weiter: ["aussehen", "design"] },
    ];
    return liste;
  }
  /** 8.0.13: Eingabe für mehrere Freigabelinks (eine Zeile je Quelle, höchstens 8); bei(text, anzahl, feld) */
  function quellenFelder(wert, bei) {
    const felder = el("div", { class: "eh-ordner-felder" });
    const sichern = (feld) => {
      const v = [...felder.querySelectorAll("input")].map((i) => i.value.trim()).filter(Boolean);
      bei(v.join("\n"), v.length, feld);
    };
    const zeileNeu = (w) => {
      const feld = eingabe(w, (_, i) => sichern(i), { type: "url", class: "eh-breit", placeholder: "http://server:8080/share/…" });
      const weg = el("button", { type: "button", class: "eh-knopf leise eh-ordner-weg", title: "Quelle entfernen", "aria-label": "Quelle entfernen", text: "×" });
      const reihe = el("div", { class: "eh-reihe eng eh-ordner-zeile" }, feld, weg);
      weg.addEventListener("click", () => { const war = feld.value.trim(); reihe.remove();
        if (!felder.children.length) felder.append(zeileNeu(""));
        if (war) sichern(felder.querySelector("input")); });
      return reihe;
    };
    const werte = String(wert || "").split("\n").map((x) => x.trim()).filter(Boolean);
    (werte.length ? werte : [""]).forEach((w) => felder.append(zeileNeu(w)));
    const mehr = el("button", { type: "button", class: "eh-knopf leise eh-ordner-mehr", text: "➕ weitere Quelle" });
    mehr.addEventListener("click", () => { if (felder.children.length >= 8) return; const r = zeileNeu(""); felder.append(r); r.querySelector("input").focus(); });
    return el("div", { class: "spalte eh-quellen" }, felder, mehr);
  }
  function karteOrdner() {
    const zeilen = ordnerListe().map((o) => {
      /* 8.0.13: mehrere Quellen je Ordner - eine Zeile je Freigabelink, am Fernseher erscheint alles zusammen */
      const standText = (n) => n ? (n > 1 ? `✔ ${n} Quellen` : "✔ eingetragen") : "– kein Ordner";
      const n0 = String(o.wert || "").split("\n").filter((x) => x.trim()).length;
      const stand = el("small", { class: "eh-ordner-stand " + (n0 ? "gut" : "leer"), text: standText(n0) });
      const feld = quellenFelder(o.wert, (text, n, i) => speichere("ordner:" + o.id, () => o.setze(text).then(() => { o.wert = text;
        stand.textContent = standText(n).replace("eingetragen", "gespeichert"); stand.className = "eh-ordner-stand " + (n ? "gut" : "leer"); }), { feld: i }));
      const hin = el("button", { type: "button", class: "eh-knopf leise", text: "Einstellungen ›" });
      hin.addEventListener("click", () => geheZu(o.weiter[0], o.weiter[1]));
      return el("div", { class: "eh-eintrag spalte eh-ordner", "data-ordner": o.id },
        el("div", { class: "eh-reihe eng" }, el("b", { text: `${o.symbol} ${o.titel}` }), stand),
        el("small", { class: "eh-hilfe", text: o.text }), feld, el("div", { class: "eh-reihe eng" }, hin));
    });
    return karte("📁 Ordner & Quellen",
      hilfe("Jeden Ordner im FileBrowser freigeben (Teilen → unbefristet, ohne Passwort) und den Link hier eintragen. Mehrere Orte? " +
            "„➕ weitere Quelle“ – am Fernseher erscheint alles zusammen (bis zu 8 Quellen je Ordner). Was im Ordner angezeigt " +
            "wird (Freigaben je Eintrag, Belohnungen, Reihenfolge), stellt ihr bei der jeweiligen App ein (Knopf „Einstellungen“)."),
      hoerbuchHilfe(), ...zeilen);
  }
  /** kurzer Stand mit Sprung zur Seite „Ordner & Quellen“ (statt eines Eingabefelds in jeder Einstellung) */
  function ordnerVerweis(titel, wert) {
    const k = el("button", { type: "button", class: "eh-knopf leise", text: "📁 Ordner & Quellen ›" });
    k.addEventListener("click", () => geheZu("mehr", "ordner"));
    const n = String(wert || "").split("\n").filter((x) => x.trim()).length;
    return zeile(`${titel}: ${n > 1 ? `✔ ${n} Quellen` : n ? "✔ eingetragen" : "– noch kein Ordner"}`, k);
  }
  function hoerbuchHilfe() {
    return el("details", { class: "eh-hilfe-box" }, el("summary", { text: "Wie bekomme ich den Freigabelink?" }),
      el("ol", {},
        el("li", { text: "FileBrowser auf dem Server öffnen und zum Hörbuch-Ordner gehen." }),
        el("li", { text: "Ordner markieren → „Teilen“ (Symbol mit dem Pfeil)." }),
        el("li", { text: "Zeit „unbefristet“ lassen, kein Passwort → Link erstellen und kopieren." }),
        el("li", { text: "Hier einfügen. Unterordner erscheinen am Fernseher als einzelne Hörbücher." })),
      hilfe("Der Fernseher kann darüber nur lesen und abspielen, nichts löschen."));
  }

  function neueApp() {
    const z = { typ: "web", name: "", start: "", zeit: "frei", symbol: "lernen", lernen: true };
    const name = eingabe("", (v) => { z.name = v; }, { type: "text", maxlength: 40, placeholder: "Name, z. B. Anton", class: "eh-breit" });
    const adresse = eingabe("", (v) => { z.start = v.trim(); }, { type: "url", placeholder: "https://…", class: "eh-breit" });
    const hilfeBox = el("div");
    const lernen = zeile("Lernangebot (Lernbonus, Lern-Check)", schalter(true, (an) => { z.lernen = an; }));
    /* 8.0.11: installierte Linux-Programme (z. B. Audacity) mit einem Tipp einbinden */
    const programmBox = el("div", { class: "eh-liste", hidden: true });
    const programmeZeigen = () => {
      programmBox.replaceChildren(hilfe("Programme werden gesucht …"));
      hole("/api/eltern/programme").then((r) => programmBox.replaceChildren(
        hilfe("Ein installiertes Programm antippen – Name und Befehl werden übernommen. Am Fernseher startet es im Vollbild; die " +
              "Zurück-/Home-Taste bringt das Kind zur Startseite (das Programm wird dann beendet). Neue Programme installiert ihr wie gewohnt auf dem Pi."),
        ...(r.programme.length ? r.programme.map((p) => { const k = el("button", { type: "button", class: "eh-knopf leise eh-programm", text: `🖥️ ${p.name}` });
          k.addEventListener("click", () => { z.name = p.name; name.value = p.name; z.start = p.befehl; adresse.value = p.befehl;
            programmBox.querySelectorAll(".eh-programm").forEach((x) => x.classList.toggle("an", x === k)); }); return k; })
          : [hilfe("Keine Programme mit Fenster gefunden.")]))).catch((e) => programmBox.replaceChildren(hilfe("⚠️ " + e.message)));
    };
    const typ = segment([["web", "🌐 Webseite"], ["desktop", "🖥️ Programm"], ["hoerbuch", "🎧 Hörbuch-Ordner"], ["video", "🎬 Video-Ordner"]], "web", (w) => {
      z.typ = w;
      adresse.type = w === "desktop" ? "text" : "url";
      adresse.placeholder = w === "desktop" ? "Befehl, z. B. audacity" : w !== "web" ? "http://…:8080/share/…" : "https://…";
      hilfeBox.replaceChildren(w === "hoerbuch" || w === "video" ? hoerbuchHilfe() : "");
      programmBox.hidden = w !== "desktop";
      if (w === "desktop") { programmeZeigen(); z.zeit = "zaehlt"; z.symbol = "malen"; z.lernen = false; }
      lernen.hidden = w !== "web";
      if (w === "hoerbuch") { z.zeit = "frei"; z.symbol = "musik"; z.lernen = false; }
      if (w === "video") { z.zeit = "zaehlt"; z.symbol = "film"; z.lernen = false; }
    });
    return el("details", { class: "eh-karte eh-neu" }, el("summary", { text: "➕ Neue App anlegen" }),
      el("div", { class: "eh-feld" }, el("span", { text: "Art" }), typ), programmBox, name, adresse, hilfeBox,
      el("div", { class: "eh-feld" }, el("span", { text: "Symbol" }), auswahl(SYMBOL_WAHL, z.symbol, (v) => { z.symbol = v; })),
      lernen,
      knopf("Anlegen", async () => {
        const kennung = (z.name.trim().toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss")
          .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 30) || "app");
        let id = /^[a-z]/.test(kennung) ? kennung : "app-" + kennung;
        while (d.apps.some((a) => a.id === id)) id += "-2";
        const host = (() => { try { return z.typ === "web" ? new URL(z.start).hostname : ""; } catch (_) { return ""; } })();
        const neu = { id, name: z.name.trim(), typ: z.typ, start: z.start, zeit: z.zeit, lernen: z.typ === "web" && z.lernen, sperr_erlaubt: [],
                      eingabe: z.typ === "desktop" ? "maus" : "tasten", domains: host ? [host] : [], aktiv: true, symbol: z.symbol,
                      farbe: z.typ === "hoerbuch" ? "#5e35b1" : z.typ === "video" ? "#b23a3a" : z.typ === "desktop" ? "#00897b" : "#3949ab",
                      reihenfolge: 100 + d.apps.length };
        await sende("/api/eltern/apps", { apps: d.apps.concat([neu]) });
        await laden();
      }, "haupt breit", "Angelegt ✔"));
  }

  /* ================================================================ Bass */
  function seiteBass() {
    const songs = d.einstellungen.bass = d.einstellungen.bass || [];
    const speichernSongs = (opt) => einstellung("bass", songs.filter((s) => s.titel && s.titel.trim()), opt);
    const box = el("div", { class: "eh-liste" });
    const feld = (song, art, platzhalter) => eingabe(song[art] || "", (v, i) => {
      if (v.trim()) song[art] = v.trim(); else delete song[art]; speichernSongs({ feld: i }); }, { type: "url", placeholder: platzhalter, class: "eh-breit" });
    const zeichneSongs = () => box.replaceChildren(...songs.map((song, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        eingabe(song.titel || "", (v, i) => { song.titel = v; speichernSongs({ feld: i }); }, { type: "text", placeholder: "Titel des Songs", class: "eh-breit fett" }),
        knopf("×", () => { songs.splice(n, 1); zeichneSongs(); speichernSongs({ sofort: true }); }, "rund", "")),
      feld(song, "video", "🎬 Erklärvideo (YouTube …)"), feld(song, "tab", "📄 Tabs / Noten (z. B. ultimate-guitar.com)"),
      feld(song, "backing", "🥁 Backing Track"))));
    zeichneSongs();
    const bib = d.familie.bass_bibliotheken;
    return [
      karte("Songs", hilfe("Erscheinen in der Bass-Ecke. Die Seiten werden automatisch in der Browser-Whitelist erlaubt."), box,
        knopf("+ Song", () => { songs.push({ titel: "" }); zeichneSongs(); return Promise.resolve(); }, "leise", "")),
      karte("Plex-Bibliotheken",
        el("div", { class: "eh-feld" }, el("span", { text: "Bass-Unterricht" }),
          eingabe(bib.unterricht, (v, i) => { bib.unterricht = v.trim(); familie({ feld: i }); }, { type: "url", placeholder: "Plex-Adresse", class: "eh-breit" })),
        el("div", { class: "eh-feld" }, el("span", { text: "Backing Tracks" }),
          eingabe(bib.backing, (v, i) => { bib.backing = v.trim(); familie({ feld: i }); }, { type: "url", placeholder: "Plex-Adresse", class: "eh-breit" })),
        hilfe("In Plex die Bibliothek bzw. Playlist öffnen und die Adresse aus der Adresszeile kopieren.")),
      karte("Tagebuch",
        el("div", { class: "eh-gross klein", text: d.bass_tagebuch.serie ? `🔥 ${d.bass_tagebuch.serie} Tage am Stück` : "noch keine Serie" }),
        hilfe(`Insgesamt ${d.bass_tagebuch.gesamt_min} min geübt`),
        el("div", { class: "eh-balken" }, ...d.bass_tagebuch.tage.slice(-7).map((t) => el("div", {},
          el("i", { style: `height:${Math.min(100, t.minuten / 60 * 100)}%` }), el("small", { text: TAGE[(new Date(t.datum).getDay() + 6) % 7] }),
          el("b", { text: String(t.minuten) }))))),
    ];
  }

  /* ================================================================ YouTube-Bereich (3.5) */
  function karteYoutube() {
    const y = d.youtube = d.youtube || { kategorien: [] };
    const speichernY = (opt) => speichere("youtube", () => sende("/api/eltern/einstellungen", { einstellungen: { youtube: y } }), opt);
    const box = el("div", { class: "eh-liste" });
    let katWahl = y.kategorien[0]?.name || "";
    const link = el("input", { type: "url", class: "eh-breit", placeholder: "YouTube-Link (Video oder Playlist)" });
    const neuKat = el("input", { type: "text", class: "eh-breit", maxlength: 30, placeholder: "neue Kategorie, z. B. Basteln" });
    const katAuswahl = el("div");
    const zeichneAuswahl = () => katAuswahl.replaceChildren(y.kategorien.length ?
      auswahl(y.kategorien.map((k) => [k.name, k.name]).concat([["", "➕ neue Kategorie …"]]), katWahl, (v) => { katWahl = v; neuKat.hidden = Boolean(v); })
      : el("span"));
    /* 6.0: Reihenfolge ändern - Kategorien und Videos mit ↑ ↓; offene Kategorien bleiben beim Neuzeichnen offen */
    const offen = new Set();
    const verschiebe = (liste, i, schritt) => {
      const j = i + schritt;
      if (j < 0 || j >= liste.length) return false;
      [liste[i], liste[j]] = [liste[j], liste[i]];
      return true;
    };
    const pfeile = (liste, i, danach) => el("span", { class: "eh-pfeile" },
      knopf("↑", () => { if (verschiebe(liste, i, -1)) danach(); return Promise.resolve(); }, "rund" + (i === 0 ? " aus" : ""), ""),
      knopf("↓", () => { if (verschiebe(liste, i, 1)) danach(); return Promise.resolve(); }, "rund" + (i === liste.length - 1 ? " aus" : ""), ""));
    const neuOrdnen = () => { zeichneListe(); zeichneAuswahl(); speichernY({ sofort: true }); };
    const zeichneListe = () => box.replaceChildren(...y.kategorien.map((k, n) => el("details", { class: "eh-app", open: offen.has(k) ? true : null,
      ontoggle: (ev) => { if (ev.target.open) offen.add(k); else offen.delete(k); } },
      el("summary", { class: k.aktiv === false ? "eh-aus" : "" }, el("span", { class: "eh-app-name" }, el("b", { text: k.name }),
        el("small", { text: `${k.eintraege.length} Einträge` + (k.aktiv === false ? " · gerade aus" : "") }))),
      y.kategorien.length > 1 ? zeile("Reihenfolge der Kategorie", pfeile(y.kategorien, n, neuOrdnen)) : null,
      zeile("Am Fernseher zeigen", schalter(k.aktiv !== false, (an) => { if (an) delete k.aktiv; else k.aktiv = false; speichernY({ sofort: true }); zeichneListe(); })),
      eingabe(k.name, (v, i) => { const neu = v.trim(); if (neu) { k.name = neu; speichernY({ feld: i }); zeichneAuswahl(); } },
        { type: "text", maxlength: 30, class: "eh-breit fett" }),
      ...k.eintraege.map((e, m) => el("div", { class: "eh-eintrag" },
        e.bild ? el("img", { src: e.bild, alt: "", class: "eh-yt-bild" }) : null,
        el("div", { class: "eh-app-name" }, el("b", { text: e.titel }), el("small", { text: e.art === "playlist" ? "Playlist" : "Video" })),
        k.eintraege.length > 1 ? pfeile(k.eintraege, m, neuOrdnen) : null,
        knopf("×", () => { k.eintraege.splice(m, 1); zeichneListe(); speichernY({ sofort: true }); return Promise.resolve(); }, "rund", ""))),
      knopf("Kategorie löschen", () => { if (!confirm(`„${k.name}“ mit allen Einträgen löschen?`)) return Promise.resolve();
        y.kategorien.splice(n, 1); zeichneListe(); zeichneAuswahl(); speichernY({ sofort: true }); return Promise.resolve(); }, "gefahr leise", ""))));
    zeichneListe(); zeichneAuswahl();
    neuKat.hidden = y.kategorien.length > 0;
    return karte("YouTube-Bereich",
      hilfe("Hier gespeicherte Videos und Playlists sieht das Kind in der Kachel „YouTube“ – nur das Video, ohne YouTube-Seite, ohne Vorschläge und ohne Suche. Zeit: wie jede App (oben bei „YouTube“)."),
      /* 8.0.19: Pi 3 - YouTube ruckelt; ab Werk aus, mit 480p trotzdem erlaubbar */
      d.leistung === "pi3" ? el("div", { class: "eh-hinweis-box" },
        hilfe("⚡ Dieser Fernseher läuft auf einem Raspberry Pi 3 – YouTube ruckelt dort. Darum ist die Kachel ab Werk ausgeblendet. " +
              "Ab Pi 4 läuft es flüssig (dann von selbst an)."),
        zeile("Trotzdem zeigen (kleiner, 480p)", schalter(y.auf_pi3 === true, (an) => { y.auf_pi3 = an; speichernY({ sofort: true }); }))) : null,
      katAuswahl, neuKat, link,
      knopf("Hinzufügen", async () => {
        const kategorie = (katWahl || neuKat.value).trim();
        if (!kategorie) throw new Error("Bitte eine Kategorie wählen oder eingeben.");
        const antwort = await sende("/api/eltern/youtube-eintrag", { kategorie, link: link.value.trim() });
        let k = y.kategorien.find((x) => x.name === kategorie);
        if (!k) { k = { name: kategorie, eintraege: [] }; y.kategorien.push(k); }
        k.eintraege.push(antwort.eintrag);
        link.value = ""; neuKat.value = ""; katWahl = kategorie; neuKat.hidden = true;
        zeichneListe(); zeichneAuswahl();
      }, "haupt", "Hinzugefügt ✔"),
      box);
  }

  /* ================================================================ Wecker (3.5) */
  function karteWecker() {
    const w = d.wecker;
    /* 8.0.90: nächster Tag, an dem dieser Wecker klingeln würde (Wochentage; Ferien prüft der Fernseher selbst) */
    const heuteIso = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    const naechsterTag = (e) => {
      const jetzt = new Date();
      for (let plus = 0; plus < 8; plus++) {
        const t = new Date(jetzt.getFullYear(), jetzt.getMonth(), jetzt.getDate() + plus);
        const [h, m] = e.zeit.split(":").map(Number);
        if (plus === 0 && (jetzt.getHours() * 60 + jetzt.getMinutes()) >= h * 60 + m) continue;
        if ((e.tage || []).includes((t.getDay() + 6) % 7))
          return `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
      }
      return null;
    };
    const speichernW = (opt) => speichere("wecker", () => sende("/api/eltern/einstellungen", { einstellungen: { wecker: w } }), opt);
    let toene = [""];
    const box = el("div", { class: "eh-liste" });
    const tonWahl = (e) => auswahl(toene.map((t) => [t, t ? t.replace(/\.[^.]+$/, "") : "🎵 Sanfter Ton"]), e.ton || "",
      (v) => { e.ton = v; speichernW({ sofort: true }); });
    const zeichne_ = () => box.replaceChildren(...w.liste.map((e, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        uhr(e.zeit, (v, i) => { e.zeit = v; speichernW({ feld: i }); }),
        schalter(e.an !== false, (an) => { e.an = an; speichernW({ sofort: true }); }),
        el("span", { class: "eh-breit" }),
        knopf("×", () => { w.liste.splice(n, 1); zeichne_(); speichernW({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      tageWahl(e.tage, (tage) => { e.tage = tage; speichernW(); }),
      /* 8.0.90: Schultage / freie Tage (Ferien und Feiertage aus „Spielzeit & Sperrzeiten“) und einmal auslassen */
      el("div", { class: "eh-feld" }, el("span", { text: "An welchen Tagen?" }),
        segment([["immer", "immer"], ["schule", "nur Schultage"], ["frei", "nur Ferien/Feiertage"]], e.wann || "immer",
          (v) => { e.wann = v; speichernW({ sofort: true }); })),
      e.aus_am && e.aus_am >= heuteIso() ? zeile(`⏭ Klingelt am ${e.aus_am.slice(8, 10)}.${e.aus_am.slice(5, 7)}. nicht`,
        knopf("Doch klingeln", () => { delete e.aus_am; zeichne_(); speichernW({ sofort: true }); return Promise.resolve(); }, "leise", ""))
        : knopf("⏭ Nächstes Mal nicht klingeln", () => {
            const n = naechsterTag(e);
            if (!n) { zeige("An keinem der nächsten Tage fällig.", true); return Promise.resolve(); }
            e.aus_am = n; zeichne_(); speichernW({ sofort: true }); return Promise.resolve(); }, "leise", ""),
      zeile("Ton", tonWahl(e)),
      zeile("Lautstärke", zahl(e.laut ?? w.max_laut, 5, 100, (v, i) => { e.laut = v; speichernW({ feld: i }); }), el("small", { text: "%" })),
      zeile("🌅 Sonnenaufgang vorher", auswahl([[0, "aus"], [5, "5 min"], [10, "10 min"], [15, "15 min"], [20, "20 min"], [30, "30 min"]]
        .map(([v, t]) => [String(v), t]), String(e.sonne || 0), (v) => { e.sonne = +v; speichernW({ sofort: true }); })),
      zeile("Szene", auswahl([["huegel", "⛰️ Hügel (Wind, Lerchen)"], ["ostsee", "🌊 Ostsee (Wellen, Möwen)"], ["wald", "🌲 Wald (Vögel, Bach)"]], e.szene || "huegel",
        (v) => { e.szene = v; speichernW({ sofort: true }); })),
      /* 8.0.30: eigener Klang beim Sonnenaufgang und was zur Weckzeit klingt (falls die Szenen-Töne nicht wecken) */
      zeile("Klang beim Sonnenaufgang", auswahl([["", "🌄 Geräusche der Szene"], ...toene.filter(Boolean).map((t) => [t, "🎵 " + t.replace(/\.[^.]+$/, "")])],
        e.szene_ton || "", (v) => { e.szene_ton = v; speichernW({ sofort: true }); })),
      zeile("Zur Weckzeit", auswahl([["", "⏰ Weckton (oben)"], ["szene", "🌄 Szenen-Töne, lauter"], ["melodie-spieluhr", "🎶 Spieluhr"],
        ["melodie-glocken", "🔔 Glocken"], ["melodie-fanfare", "🎺 Fanfare"], ["melodie-vogel", "🐦 Vogelkonzert"]], e.klang || "",
        (v) => { e.klang = v; speichernW({ sofort: true }); })),
      /* 8.0.60: genau diesen Wecker am Fernseher ausprobieren - Sonnenaufgang im Schnelldurchlauf (1 min), dann der Weckton */
      knopf("▶ Diesen Wecker jetzt testen", () => sende("/api/eltern/wecker-test", { nr: e.nr }), "leise", "Läuft am Fernseher ✔"))));
    zeichne_();
    if (w.toene) hole("/api/eltern/wecker-toene").then((a) => { toene = ["", ...a.toene]; zeichne_(); }).catch(() => {});
    return karte("Wecker",
      hilfe("Das Kind stellt seine Wecker selbst am Fernseher ein (Kachel „Wecker“). Hier: Grenzen und dieselben Wecker bearbeiten. Zur Weckzeit geht der Fernseher an und der Ton wird langsam lauter; OK = schlummern, STOP = aus. " +
            "Eigene Klänge (für den Sonnenaufgang oder zum Wecken) legt ihr in den Weckton-Ordner."),
      d.wecker_naechster ? el("p", { class: "eh-hilfe", text: `⏰ Nächster Wecker: ${["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"][new Date(d.wecker_naechster.zeit).getDay()]} ` +
        `${d.wecker_naechster.zeit.slice(8, 10)}.${d.wecker_naechster.zeit.slice(5, 7)}. um ${d.wecker_naechster.uhr} Uhr` }) : el("p", { class: "eh-hilfe", text: "⏰ In den nächsten zwei Wochen klingelt kein Wecker." }),
      zeile("Wecker erlaubt", schalter(w.aktiv, (an) => { w.aktiv = an; speichernW({ sofort: true }); })),
      zeile("frühestens", uhr(w.fruehestens, (v, i) => { w.fruehestens = v; speichernW({ feld: i }); })),
      zeile("höchste Lautstärke", zahl(w.max_laut, 10, 100, (v, i) => { w.max_laut = v; speichernW({ feld: i }); }), el("small", { text: "%" })),
      ordnerVerweis("Weckton-Ordner", w.toene),
      box,
      w.liste.length < 5 ? knopf("+ Wecker", () => {
        w.liste.push({ nr: Math.max(0, ...w.liste.map((x) => x.nr)) + 1, zeit: w.fruehestens > "07:00" ? w.fruehestens : "07:00",
                       tage: [0, 1, 2, 3, 4], ton: "", laut: w.max_laut, an: true });
        zeichne_(); speichernW({ sofort: true }); return Promise.resolve(); }, "leise", "") : null,
      standbyTest());
  }

  /* 6.1: Geht der Fernseher nachts aus (Standby), muss der Wecker ihn morgens per HDMI-CEC wieder einschalten können.
     Der Test schaltet ihn aus und nach 15 s wieder an und fragt jeweils, ob er wirklich aus bzw. an ist. */
  function standbyTest() {
    const stand = el("div", { class: "eh-hilfe" }, "Einen Moment …");
    const text = (t) => {
      const wann = t.geprueft ? ` (geprüft am ${t.geprueft.slice(8, 10)}.${t.geprueft.slice(5, 7)}. um ${t.geprueft.slice(11, 16)})` : "";
      if (t.laeuft) return "⏳ Test läuft: Der Fernseher geht gleich aus und nach etwa 15 Sekunden wieder an …";
      if (t.cec_an === true) return `✅ Der Wecker kann den Fernseher einschalten${wann}. Nach Gute Nacht geht er in den Standby und spart Strom.`;
      if (t.cec_an === false) return (t.cec_aus ? "⚠️ Der Fernseher ging aus, ließ sich aber nicht wieder einschalten" :
        "⚠️ Der Fernseher hat auf den Befehl nicht geantwortet") + `${wann}. Ist ein Wecker gestellt, bleibt er nachts an und zeigt den dunklen Nachthimmel.`;
      return "Noch nicht geprüft. Ist ein Wecker gestellt, bleibt der Fernseher nachts an und zeigt den dunklen Nachthimmel – " +
        "bis der Test zeigt, dass der Wecker ihn einschalten kann. Ohne Wecker geht er wie bisher aus.";
    };
    const zeige = (t) => stand.replaceChildren(text(t));
    const holen = () => hole("/api/eltern/cec-test").then((t) => { zeige(t); return t; });
    holen().catch(() => stand.replaceChildren(""));
    return el("div", { class: "eh-eintrag spalte" },
      el("b", { text: "📴 Fernseher nachts ausschalten" }), stand,
      knopf("Jetzt testen (aus und wieder an)", async () => {
        await sende("/api/eltern/cec-test");
        zeige({ laeuft: true });
        for (let i = 0; i < 25; i++) {
          await new Promise((f) => setTimeout(f, 3000));
          const t = await holen();
          if (!t.laeuft) return;
        }
        stand.replaceChildren("Keine Antwort vom Fernseher. Läuft die Eingabe (Fernbedienung)?");
      }, "leise", ""));
  }

  /* 4.2: Bilder für Retro-Spiele holen (EmulationStation zeigt sie in der Spieleliste) */
  function karteScraper() {
    const stand = el("div", { class: "eh-liste" }, hilfe("Einen Moment …"));
    let wache = null;
    const uhrzeit = (s) => s ? new Date(s * 1000).toTimeString().slice(0, 5) : "";
    const zeichne_ = (s) => {
      clearTimeout(wache);
      const systeme = Object.entries(s.systeme || {});
      const neu = systeme.reduce((n, [, x]) => n + (x.neu || 0), 0);
      const kopfzeile = s.laeuft ? `⏳ Läuft seit ${uhrzeit(s.start)} Uhr …` :
        s.ende ? `Zuletzt ${new Date(s.ende * 1000).toLocaleDateString("de-DE")} ${uhrzeit(s.ende)} Uhr: ${neu} neue Bilder` : "Noch nie gelaufen.";
      stand.replaceChildren(el("div", { text: kopfzeile }), s.fehler ? hilfe("⚠️ " + s.fehler) : null,
        ...systeme.filter(([, x]) => x.neu || (x.ohne || []).length || x.fehler).map(([name, x]) => el("details", { class: "eh-hilfe-box" },
          el("summary", { text: `${name}: ${x.neu} neu` + ((x.ohne || []).length ? ` · ${x.ohne.length} ohne Bild` : "") + (x.fehler ? " · " + x.fehler : "") }),
          (x.ohne || []).length ? hilfe("Ohne Bild: " + x.ohne.join(", ")) : null)));
      if (s.laeuft) wache = setTimeout(holen, 5000);
    };
    const holen = () => hole("/api/eltern/scraper").then(zeichne_).catch((e) => stand.replaceChildren(hilfe(e.message)));
    holen();
    return karte("Retro-Spiele: Bilder", stand,
      knopf("🖼️ Bilder für neue Spiele holen", async () => { await sende("/api/eltern/scraper"); setTimeout(holen, 1500); }, "", "Gestartet ✔"),
      hilfe("Nach dem Hochladen neuer ROMs. Holt nur, was fehlt (freie Bilder des libretro-Projekts), und läuft außerdem jede Nacht um 4 Uhr. RetroPie darf dabei nicht laufen – die Bilder erscheinen beim nächsten Start der Spieleliste."));
  }

  /* 4.1: Bluetooth - Tastatur, Controller, Kopfhörer koppeln (nur die Eltern, nicht am Fernseher) */
  function karteBluetooth() {
    const liste = el("div", { class: "eh-liste" }, hilfe("Einen Moment …"));
    const gefunden = el("div", { class: "eh-liste" });
    const bt = (aktion, mac) => sende("/api/eltern/bluetooth", { aktion, mac });
    const zeichne_ = (geraete) => liste.replaceChildren(...(geraete.length ? geraete.map((g) => el("div", { class: "eh-eintrag" },
      el("div", { class: "eh-app-name" }, el("b", { text: g.name }),
        el("small", { text: (g.verbunden ? "verbunden ✔" : "nicht verbunden") + (g.akku !== null ? ` · Akku ${g.akku} %` : "") })),
      el("div", { class: "eh-reihe eng" },
        g.verbunden ? knopf("Trennen", async () => zeichne_((await bt("trennen", g.mac)).geraete), "chip", "")
                    : knopf("Verbinden", async () => zeichne_((await bt("verbinden", g.mac)).geraete), "chip", ""),
        knopf("×", async () => { if (confirm(`„${g.name}“ entfernen? Danach muss es neu gekoppelt werden.`)) zeichne_((await bt("entfernen", g.mac)).geraete); }, "rund", ""))))
      : [hilfe("Noch keine Geräte gekoppelt.")]));
    hole("/api/eltern/bluetooth").then((a) => (a.fehler ? liste.replaceChildren(hilfe(a.fehler)) : zeichne_(a.geraete)))
      .catch((e) => liste.replaceChildren(hilfe(e.message)));
    const suchen = async () => {
      gefunden.replaceChildren(hilfe("Suche läuft (12 Sekunden) – das Gerät jetzt in den Kopplungsmodus schalten …"));
      const a = await bt("suchen");
      gefunden.replaceChildren(...(a.gefunden.length ? a.gefunden.map((g) => el("div", { class: "eh-eintrag" },
        el("div", { class: "eh-app-name" }, el("b", { text: g.name }), el("small", { text: g.mac })),
        knopf("Koppeln", async () => { zeichne_((await bt("koppeln", g.mac)).geraete); gefunden.replaceChildren(); }, "chip", "Gekoppelt ✔")))
        : [hilfe("Nichts gefunden. Ist das Gerät im Kopplungsmodus (meist eine Taste lange drücken, bis es blinkt)?")]));
    };
    return karte("Bluetooth", liste,
      knopf("🔍 Neue Geräte suchen", suchen, "leise", ""), gefunden,
      hilfe("Für Tastatur, Controller und Kopfhörer. Geräte, die beim Koppeln eine Zahl zum Eintippen verlangen, bitte per SSH koppeln (Anleitung)."));
  }

  /* 4.1: Sicherung herunterladen / einspielen (ohne PIN und Telegram-Token) */
  function karteSicherung() {
    const datei = el("input", { type: "file", accept: ".zip,application/zip", hidden: true });
    const laden_ = async () => {
      const antwort = await fetch("/api/eltern/sicherung", { headers: { "X-FF-Eltern": leseElternToken() } });
      if (!antwort.ok) throw new Error("Sicherung ging nicht.");
      const name = (antwort.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || "fernsehfranzi-sicherung.zip";
      const a = el("a", { href: URL.createObjectURL(await antwort.blob()), download: name });
      document.body.append(a); a.click(); a.remove();
    };
    datei.addEventListener("change", async () => {
      const f = datei.files[0];
      datei.value = "";
      if (!f || !confirm(`„${f.name}“ einspielen? Der jetzige Stand wird vorher auf dem Pi gesichert, danach lädt der Fernseher neu.`)) return;
      try {
        const antwort = await fetch("/api/eltern/sicherung-einspielen", { method: "POST", body: f,
          headers: { ...anfrageKopf(false), "Content-Type": "application/zip" } });
        const d_ = await antwort.json();
        if (!antwort.ok) throw new Error(d_.fehler || "Einspielen ging nicht.");
        zeige(d_.meldung);
        setTimeout(laden, 8000);
      } catch (e) { zeige(fehlerText(e), true); }
    });
    return karte("Sicherung",
      hilfe("Alles Eingestellte, Zeitkonto, Statistik, Gutscheine, Nachrichten, Sticker und die gemalten Bilder – als ZIP-Datei. Ohne PIN und ohne Telegram-Token."),
      el("div", { class: "eh-reihe" },
        knopf("⬇ Sicherung herunterladen", laden_, "", "Heruntergeladen ✔"),
        knopf("⬆ Sicherung einspielen …", () => { datei.click(); return Promise.resolve(); }, "leise", "")),
      datei);
  }

  /* 4.1: Was läuft gerade? Ein Bild vom Fernseher (nur Chromium; am TV erscheint kurz „📷“) */
  function fotoBereich() {
    const bild = el("img", { class: "eh-foto", alt: "Bild vom Fernseher", hidden: true });
    const text = el("small", { class: "eh-hilfe" });
    const holen = async () => {
      text.textContent = "Einen Moment …";
      const antwort = await fetch("/api/eltern/bildschirm", { headers: { "X-FF-Eltern": leseElternToken() } });
      if (!antwort.ok) {
        let grund = "Kein Bild.";
        try { grund = (await antwort.json()).fehler || grund; } catch (_) { /* kein JSON */ }
        bild.hidden = true; text.textContent = grund;
        throw new Error(grund);
      }
      if (bild.src) URL.revokeObjectURL(bild.src);
      bild.src = URL.createObjectURL(await antwort.blob());
      bild.hidden = false;
      text.textContent = `Stand ${new Date().toTimeString().slice(0, 5)} Uhr · am Fernseher erschien kurz „📷“`;
    };
    return el("div", { class: "eh-foto-box" }, knopf("📷 Was läuft gerade?", holen, "", "Bild geholt ✔"), bild, text);
  }

  /* 4.4: Fotos/Sprache/Videos aus dem Verlauf (mit Eltern-Sitzung geholt, als blob angezeigt) */
  async function mediumZeigen(medium) {
    /* 8.0.93: iPhone/Safari spielen kein Ogg-Opus - dann holt der Server eine m4a-Fassung */
    const ogg = /\.ogg$/.test(medium.datei || "") && !document.createElement("audio").canPlayType('audio/ogg; codecs="opus"');
    const a = await fetch("/medien/" + medium.datei + (ogg ? "?format=m4a" : ""), { headers: { "X-FF-Eltern": leseElternToken() } });
    if (!a.ok) throw new Error("Nicht mehr da (nach 7 Tagen gelöscht).");
    const url = URL.createObjectURL(await a.blob());
    const inhalt = medium.art === "foto" ? el("img", { src: url, class: "eh-foto" })
      : el(medium.art === "video" ? "video" : "audio", { src: url, controls: true, autoplay: true, class: "eh-foto" });
    const box = el("div", { class: "eh-medium-box" }, inhalt, knopf("Schließen", () => { box.remove(); URL.revokeObjectURL(url); return Promise.resolve(); }, "", ""));
    document.body.append(box);
  }

  /* ================================================================ Speicherplatz und Fotoalbum (4.4) */
  function karteSpeicherFotoalbum() {
    const sp = d.einstellungen.speicher = Object.assign({ limit_mb: 200 }, d.einstellungen.speicher || {});
    const fa = d.einstellungen.fotoalbum = Object.assign({ erlaubt: false, ordner: "", bildschirmschoner: false, auswahl: [] }, d.einstellungen.fotoalbum || {});
    const s = d.speicher || { belegt_mb: 0, limit_mb: sp.limit_mb };
    return karte("🖼️ Fotoalbum und Speicherplatz",
      hilfe(`Zeichnungen und Album-Fotos belegen ${s.belegt_mb} von ${s.limit_mb} MB.` + (s.voll ? " Der Speicher ist voll – das Kind muss erst alte Bilder löschen (Fotoalbum am Fernseher)." : "")),
      zeile("Speicherplatz für das Kind (MB)", zahl(sp.limit_mb, 10, 5000, (v, i) => { sp.limit_mb = v; einstellung("speicher", sp, { feld: i }); })),
      zeile("Fotoalbum erlauben", schalter(fa.erlaubt, (an) => { fa.erlaubt = an; einstellung("fotoalbum", fa, { sofort: true }); })),
      ordnerVerweis("Foto-Ordner", fa.ordner),
      hilfe("Am Fernseher wählt das Kind in der Kachel „Fotoalbum“ Bilder aus diesem Ordner und aus seinem Album (⭐) und startet mit „▶ Diashow“ " +
            "selbst eine Diashow – z. B. wenn Freunde zu Besuch sind. Seit 6.8.7 startet die Diashow nie mehr von allein (sie hat den Pi zu warm werden lassen)."));
  }

  /* ================================================================ Handy-Spiele (4.3) */
  function karteHandyspiele() {
    const hs = d.einstellungen.handyspiele = Object.assign({ aktiv: false, port: 8767 }, d.einstellungen.handyspiele || {});
    return karte("📱 Handy-Spiele",
      hilfe("Am Fernseher gibt es dann die Kachel „Mit Handys spielen“: Der Fernseher zeigt einen QR-Code, jeder scannt ihn " +
            "und spielt am eigenen Handy mit – Buzzer-Runde, Quizrennen, Malen & Raten, Raumschiff-Rettung und Ton-Treffer. " +
            "Das Kind spielt mit der Fernbedienung. Der Zugang fürs Heimnetz ist nur offen, solange am Fernseher ein Spiel läuft, " +
            "und kann nur das Spiel. Die Zeit zählt wie bei jedem Spiel mit Timer."),
      zeile("Handy-Spiele erlauben", schalter(hs.aktiv, (an) => { hs.aktiv = an; einstellung("handyspiele", hs, { sofort: true }); })),
      hilfe(`Die Handys verbinden sich über Port ${hs.port}. Ton-Treffer braucht das USB-Mikrofon am Fernseher.`));
  }

  /* ================================================================ Telegram (4.0) */
  /* 8.0.57: Gruppen (z. B. Oma + Opa) - eine Nachricht des Kindes geht an alle Mitglieder; am Fernseher ein Gespräch */
  function gruppenBox(t, speichernT) {
    t.gruppen = t.gruppen || [];
    const box = el("div", { class: "eh-liste" });
    const zeichne = () => box.replaceChildren(...t.gruppen.map((gr, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        auswahl([["👪", "👪"], ["👵", "👵"], ["👴", "👴"], ["🏠", "🏠"], ["🎉", "🎉"], ["⚽", "⚽"]], gr.symbol || "👪", (v) => { gr.symbol = v; speichernT({ sofort: true }); }),
        eingabe(gr.name, (v, i) => { gr.name = v; if (v.trim()) speichernT({ feld: i }); }, { type: "text", maxlength: 30, placeholder: "z. B. Oma und Opa", class: "eh-breit" }),
        knopf("×", () => { t.gruppen.splice(n, 1); zeichne(); speichernT({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      el("div", { class: "eh-chips" }, ...t.chats.filter((c) => c.name.trim()).map((c) => {
        const b = el("button", { class: "eh-chip" + (gr.mitglieder.includes(c.id) ? " an" : ""), type: "button", text: `${c.symbol || "💬"} ${c.name}` });
        b.addEventListener("click", () => {
          gr.mitglieder = gr.mitglieder.includes(c.id) ? gr.mitglieder.filter((x) => x !== c.id) : [...gr.mitglieder, c.id];
          b.classList.toggle("an", gr.mitglieder.includes(c.id));
          if (gr.mitglieder.length >= 2) speichernT({ sofort: true }); else zeige("Eine Gruppe braucht mindestens zwei Kontakte.", true);
        });
        return b;
      })))));
    zeichne();
    return el("div", {}, box,
      t.gruppen.length < 5 ? knopf("+ Gruppe", () => { t.gruppen.push({ name: "Gruppe " + (t.gruppen.length + 1), symbol: "👪", mitglieder: [] }); zeichne(); return Promise.resolve(); }, "leise", "") : null,
      hilfe("Kontakte antippen, die zur Gruppe gehören (mindestens zwei). Am Fernseher erscheint die Gruppe als Gespräch: Antworten, Tippen und Sticker gehen an alle, die das Kind anschreiben darf; ihre Nachrichten stehen zusammen."));
  }
  function karteTelegram() {
    const t = d.einstellungen.telegram = Object.assign({ aktiv: false, token: "", chats: [], antworten: [] }, d.einstellungen.telegram || {});
    const speichernT = (opt) => einstellung("telegram", { ...t, antworten: t.antworten.filter((a) => a.trim()),
                                                          chats: t.chats.filter((c) => c.name.trim() && Number.isInteger(c.id)),
                                                          gruppen: (t.gruppen || []).filter((g) => g.name.trim() && g.mitglieder.length >= 2) }, opt);   /* 8.0.57: nur fertige Gruppen */
    const chatBox = el("div", { class: "eh-liste" });
    /* 4.3: je Kontakt Grenzen und Verlauf. Eltern dürfen alles; neue Kontakte (z. B. Freunde) starten streng. */
    const verlauf = Object.fromEntries((d.telegram_verlauf || []).map((v) => [v.id, v.nachrichten]));
    const kontaktKarte = (c, n) => {
      const schalterZeile = (text, feld, an) => zeile(text, schalter(c[feld], (wert) => { c[feld] = wert; speichernT({ sofort: true }); zeichneChats(); }), an);
      const nachrichten = (verlauf[c.id] || []).slice().reverse().map((m) => el("div", { class: "eh-verlauf " + m.richtung },
        el("small", { text: `${m.richtung === "rein" ? "⬅" : "➡"} ${m.zeit.slice(8, 10)}.${m.zeit.slice(5, 7)}. ${m.zeit.slice(11, 16)}${m.wartet ? " · wartete bis nach der Sperrzeit" : ""}` }),
        el("div", { text: m.text }),
        /* 8.0.93: Sticker als Bild (vorher „▶ Abspielen“ ohne Datei = /medien/undefined), Medien nur mit Datei */
        m.medium?.art === "sticker" && m.medium.code ? el("img", { src: `/icons/${m.medium.code}.png`, class: "eh-sticker", alt: "Sticker" })
          : m.medium?.datei ? knopf(m.medium.art === "foto" ? "📷 Foto ansehen" : `▶ Abspielen${m.medium.dauer ? ` (${m.medium.dauer} s)` : ""}`, () => mediumZeigen(m.medium), "chip", "") : null));
      return el("div", { class: "eh-eintrag spalte" },
        el("div", { class: "eh-reihe eng" },
          eingabe(c.symbol, (v, i) => { c.symbol = v.trim() || "💬"; speichernT({ feld: i }); }, { type: "text", maxlength: 8, class: "eh-symbol", "aria-label": "Symbol" }),
          eingabe(c.name, (v, i) => { c.name = v; speichernT({ feld: i }); }, { type: "text", maxlength: 30, class: "eh-breit", "aria-label": "Name" }),
          knopf("×", () => { if (!confirm(`${c.name} entfernen?`)) return Promise.resolve(); t.chats.splice(n, 1); zeichneChats(); speichernT({ sofort: true }); return Promise.resolve(); }, "rund", "")),
        el("small", { class: "eh-hilfe", text: `Chat ${c.id}` }),
        schalterZeile("Eltern (darf alles)", "eltern"),
        zeile("Klang bei Nachrichten", klangWahl(c.klang, (k) => { if (k) c.klang = k; else delete c.klang; speichernT({ sofort: true }); }, { art: "klingel" })),
        c.eltern ? null : schalterZeile("Kind darf schreiben", "darf_schreiben"),
        c.eltern || !c.darf_schreiben ? null : schalterZeile("Eigene Texte (Tastatur) erlaubt", "eigene_texte"),
        c.eltern ? null : schalterZeile("Fotos, Sprachnachrichten und Videos erlaubt", "medien"),
        c.eltern ? null : schalterZeile("In Sperrzeiten nur zählen (lesen und antworten erst danach)", "nur_freizeit"),
        /* 8.0.18: Mitlesen je Freund - ab Werk aus, beim Einschalten eine Warnung */
        c.eltern ? null : zeile("👀 Eltern lesen mit (Kopie per Telegram, Verlauf hier)", schalter(c.mitlesen === true, (an, sw) => {
          if (an && !confirm(`Mitlesen bei ${c.name} einschalten?\n\nIhr bekommt dann jede Nachricht zwischen eurem Kind und ${c.name} als Kopie. ` +
                             "Das ist ein Eingriff in die Privatsphäre eures Kindes – sprecht vorher mit ihm darüber. Zeitweise stumm: /stumm Name heute.")) { sw.checked = false; return; }
          c.mitlesen = an; speichernT({ sofort: true }); zeichneChats(); })),
        c.eltern ? el("details", { class: "eh-mehr" }, el("summary", { text: "Meldungen an diesen Elternteil" }),
          ...Object.entries(d.telegram_meldungen || {}).map(([art, text]) => zeile(text, schalter((c.meldungen || {})[art] !== false, (an) => {
            c.meldungen = { ...(c.meldungen || {}), [art]: an }; speichernT({ sofort: true });
          })))) : null,
        nachrichten.length ? el("details", { class: "eh-mehr" }, el("summary", { text: `Verlauf (${nachrichten.length})` }), ...nachrichten)
          : (!c.eltern && !c.mitlesen ? el("small", { class: "eh-hilfe", text: "Verlauf nicht sichtbar – Mitlesen ist aus." }) : null));
    };
    const zeichneChats = () => chatBox.replaceChildren(...t.chats.map(kontaktKarte),
      ...(d.telegram_unbekannt || []).filter((u) => !t.chats.some((c) => c.id === u.id)).map((u) => el("div", { class: "eh-eintrag" },
        el("div", { class: "eh-app-name" }, el("b", { text: `Neu: ${u.name}` }), el("small", { text: `„${u.text}“ · Chat ${u.id}` })),
        knopf("Erlauben", async () => {
          t.chats.push({ id: u.id, name: u.name, symbol: "💬", eltern: false, darf_schreiben: false, eigene_texte: false, nur_freizeit: true, medien: false,
                         mitlesen: false });
          zeichneChats(); speichernT({ sofort: true });
        }, "chip", ""))));
    zeichneChats();
    const antwortBox = el("div", { class: "eh-liste" });
    const zeichneAntworten = () => antwortBox.replaceChildren(...t.antworten.map((a, n) => el("div", { class: "eh-reihe eng" },
      eingabe(a, (v, i) => { t.antworten[n] = v; speichernT({ feld: i }); }, { type: "text", maxlength: 60, class: "eh-breit" }),
      knopf("×", () => { t.antworten.splice(n, 1); zeichneAntworten(); speichernT({ sofort: true }); return Promise.resolve(); }, "rund", ""))));
    zeichneAntworten();
    return karte("Telegram",
      el("details", { class: "eh-hilfe-box" }, el("summary", { text: "So richtest du es ein" }),
        el("ol", {},
          el("li", { text: "In Telegram @BotFather öffnen → /newbot → Namen vergeben → den Token kopieren." }),
          el("li", { text: "Token hier eintragen, Telegram einschalten." }),
          el("li", { text: "Jeder aus der Familie schreibt dem Bot einmal „Hallo“ – er erscheint unten als „Neu“ → „Erlauben“." }),
          el("li", { text: "Neue Kontakte (z. B. eine Freundin) dürfen erst nur schreiben. Ob das Kind ihnen antworten darf, eigene Texte tippen darf und ob ihre Nachrichten in Sperrzeiten warten, stellt ihr je Kontakt ein. Unter „Verlauf“ lest ihr mit." }),
          el("li", { text: "Ab dann erscheinen eure Nachrichten am Fernseher, und das Kind antwortet in der Kachel „Nachrichten“." }))),
      zeile("Telegram an", schalter(t.aktiv, (an) => { t.aktiv = an; speichernT({ sofort: true }); })),
      el("div", { class: "eh-feld" }, el("span", { text: "Bot-Token (wird danach nicht mehr angezeigt)" }),
        eingabe(t.token, (v, i) => { t.token = v.trim(); speichernT({ feld: i }); }, { type: "password", class: "eh-breit", autocomplete: "off", placeholder: "123456:ABC…" })),
      zeile("Nachrichten des Kindes am Tag", zahl(t.senden_pro_tag || 60, 10, 300, (v, i) => { t.senden_pro_tag = v; speichernT({ feld: i }); })),
      hilfe("Am Fernseher steht „✉️ 12 / 60 heute“. Mehr für heute: /mehr 20 im Chat mit dem Bot."),
      el("h4", { text: "Kontakte" }), chatBox,
      knopf("Neu laden (neue Chats anzeigen)", () => laden(), "leise", ""),
      el("h4", { text: "Gruppen" }), gruppenBox(t, speichernT),                                          /* 8.0.57 */
      zeile("Eigene Texte erlauben (Tastatur)", schalter(t.eigene_texte !== false, (an) => { t.eigene_texte = an; speichernT({ sofort: true }); })),
      zeile("Nachrichten in Sperrzeiten ohne Ton (Eltern-Nachrichten kommen trotzdem an)", schalter(t.sperrzeit_still !== false, (an) => { t.sperrzeit_still = an; speichernT({ sofort: true }); })),
      zeile("Tagesbericht um", uhr(t.bericht_uhr || "19:30", (v, i) => { t.bericht_uhr = v; speichernT({ feld: i }); })),
      hilfe("Befehle für Eltern im Chat mit dem Bot: /status, /zeit 15, /zeit 30, /zeit frei, /sperren, /auszeit 15, /freigeben, /gutenacht, /aus, /foto, /bericht, " +
            "/mehr 20 (mehr Nachrichten heute), /freunde, /stumm Name heute (oder 2h, 30m, immer), /laut Name"),
      el("h4", { text: "Antworten des Kindes" }), antwortBox,
      t.antworten.length < 12 ? knopf("+ Antwort", () => { t.antworten.push(""); zeichneAntworten(); return Promise.resolve(); }, "leise", "") : null);
  }

  /* 8.0.22: Klasse für die Grundschul-Lernspiele */
  function karteLernKlasse() {
    const inh = d.einstellungen.inhalte = d.einstellungen.inhalte || { witze: [], quiz: [] };
    return karte("🏫 Grundschule",
      hilfe("Die Lernspiele haben Aufgaben für die Klassen 1 bis 4 (Mathe, Deutsch, Englisch, Sachkunde). Mit der Klasse eures Kindes " +
            "geht es am Fernseher gleich los – andere Klassen kann es trotzdem wählen. Lernzeit zählt nicht von der Bildschirmzeit ab."),
      zeile("Klasse", auswahl([["0", "nicht festgelegt"], ["1", "1. Klasse"], ["2", "2. Klasse"], ["3", "3. Klasse"], ["4", "4. Klasse"]], String(inh.klasse || 0),
        (v) => { inh.klasse = +v; sende("/api/eltern/einstellungen", { einstellungen: { inhalte: { witze: inh.witze || [], quiz: inh.quiz || [], klasse: inh.klasse, englisch: inh.englisch || [] } } })
          .then(() => zeige("Gespeichert ✔")).catch((f) => zeige(f.message, true)); })));
  }

  /* 8.0.98: Englisch-Wörter aus der Schule - eine Zeile je Wort „englisch = deutsch“ */
  function karteEnglischWoerter() {
    const inh = d.einstellungen.inhalte = d.einstellungen.inhalte || { witze: [], quiz: [] };
    const text = el("textarea", { rows: 8, class: "eh-breit", maxlength: 12000, placeholder: "dog = Hund\nschool bag = Schulranzen\nI like apples. = Ich mag Äpfel." });
    text.value = (inh.englisch || []).map((w) => `${w.en} = ${w.de}`).join("\n");
    const lesen = () => text.value.split("\n").map((z) => z.split("=")).filter((t) => t.length === 2 && t[0].trim() && t[1].trim())
      .map(([en, de]) => ({ en: en.trim().slice(0, 40), de: de.trim().slice(0, 40) })).slice(0, 300);
    return karte("🇬🇧 Englisch-Wörter aus der Schule",
      hilfe("Tragt die Vokabeln aus der Schule ein – eine Zeile je Wort: englisch = deutsch. Am Fernseher erscheinen sie unter " +
            "Lernspiele → Englisch → „Wörter aus der Schule“. Falsche Wörter kommen in die Wiederholen-Kartei; der Wochenbericht nennt sie."),
      text,
      knopf("Speichern", () => { inh.englisch = lesen(); text.value = inh.englisch.map((w) => `${w.en} = ${w.de}`).join("\n");
        return sende("/api/eltern/einstellungen", { einstellungen: { inhalte: { witze: inh.witze || [], quiz: inh.quiz || [], klasse: inh.klasse || 0, englisch: inh.englisch } } })
          .then(() => zeige(`${inh.englisch.length} Wörter gespeichert ✔`)); }));
  }

  /* ================================================================ Eigene Inhalte (3.5) */
  function karteInhalte() {
    const inh = d.einstellungen.inhalte = d.einstellungen.inhalte || { witze: [], quiz: [] };
    inh.witze = inh.witze || []; inh.quiz = inh.quiz || [];
    /* 6.8.8: ein Witz = mehrere Zeilen (alte Frage/Pointe werden zu zwei Zeilen) */
    inh.witze = inh.witze.map((w) => (Array.isArray(w.zeilen) ? w : { zeilen: [w.frage || "", w.pointe || ""].filter((z) => z.trim()) }));
    const fertigeWitze = () => inh.witze.map((w) => ({ zeilen: w.zeilen.map((z) => z.trim()).filter(Boolean).slice(0, 10) }))
      .filter((w) => w.zeilen.length);
    const fertigeQuiz = () => inh.quiz.filter((q) => q.frage.trim() && q.richtig.trim() && q.falsch.every((f) => f.trim()));
    const speichernI = (opt) => einstellung("inhalte", { witze: fertigeWitze(), quiz: fertigeQuiz(), klasse: inh.klasse || 0, englisch: inh.englisch || [] }, opt);
    const witzBox = el("div", { class: "eh-liste" }), quizBox = el("div", { class: "eh-liste" });
    const feld = (obj, schluessel, platz, i_ = null) => eingabe(i_ === null ? obj[schluessel] : obj[schluessel][i_], (v, i) => {
      if (i_ === null) obj[schluessel] = v; else obj[schluessel][i_] = v; speichernI({ feld: i }); }, { type: "text", class: "eh-breit", placeholder: platz, maxlength: 120 });
    const zeichneW = () => witzBox.replaceChildren(...inh.witze.map((w, n) => {
      const text = el("textarea", { rows: Math.max(2, w.zeilen.length), class: "eh-breit", maxlength: 1500,
                                    placeholder: "Eine Zeile pro Zeile – am Fernseher erscheint jede mit OK.\nDie letzte ist die Pointe." });
      text.value = w.zeilen.join("\n");
      text.addEventListener("input", () => { w.zeilen = text.value.split("\n"); speichernI({ feld: text }); });
      return el("div", { class: "eh-eintrag spalte" }, el("div", { class: "eh-reihe eng" }, text,
        knopf("×", () => { inh.witze.splice(n, 1); zeichneW(); speichernI({ sofort: true }); return Promise.resolve(); }, "rund", "")));
    }));
    const zeichneQ = () => quizBox.replaceChildren(...inh.quiz.map((q, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" }, feld(q, "frage", "Frage"),
        knopf("×", () => { inh.quiz.splice(n, 1); zeichneQ(); speichernI({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      feld(q, "richtig", "✅ richtige Antwort"), feld(q, "falsch", "❌ falsch 1", 0), feld(q, "falsch", "❌ falsch 2", 1), feld(q, "falsch", "❌ falsch 3", 2))));
    zeichneW(); zeichneQ();
    return karte("Eigene Witze und Quizfragen",
      hilfe("Kommen zu den eingebauten dazu: Witze im Spiel „Witz“, Fragen im Lernspiel „Wissens-Quiz“. Witze dürfen mehrere Zeilen haben " +
            "(z. B. ein Gespräch): Am Fernseher erscheint jede Zeile mit OK, die letzte ist die Pointe."),
      el("h4", { text: "😄 Witze" }), witzBox,
      knopf("+ Witz", () => { inh.witze.push({ zeilen: [""] }); zeichneW(); return Promise.resolve(); }, "leise", ""),
      el("h4", { text: "❓ Quizfragen" }), quizBox,
      knopf("+ Quizfrage", () => { inh.quiz.push({ frage: "", richtig: "", falsch: ["", "", ""] }); zeichneQ(); return Promise.resolve(); }, "leise", ""));
  }

  function karteStickerEigen() {
    const eigene = d.einstellungen.sticker_eigen = d.einstellungen.sticker_eigen || [];
    const speichernS = (opt) => einstellung("sticker_eigen", eigene.filter((s) => s.name.trim() && s.symbol.trim()), opt);
    const seit = (id) => (d.sticker.find((s) => s.id === id) || {}).seit;
    const box = el("div", { class: "eh-liste" });
    const zeichne_ = () => box.replaceChildren(...eigene.map((s, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        auswahl([["", "Symbol"], ...STICKER_SYMBOLE.map((z) => [z, z])], s.symbol, (v) => { s.symbol = v; speichernS({ sofort: true }); }),
        eingabe(s.name, (v, i) => { s.name = v; speichernS({ feld: i }); }, { type: "text", class: "eh-breit", maxlength: 30, placeholder: "Name, z. B. Zimmer-Profi" }),
        knopf("×", () => { eigene.splice(n, 1); zeichne_(); speichernS({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      eingabe(s.bedingung || "", (v, i) => { s.bedingung = v; speichernS({ feld: i }); }, { type: "text", class: "eh-breit", maxlength: 80, placeholder: "wofür, z. B. Zimmer aufgeräumt" }),
      seit(s.id) ? el("small", { class: "eh-gut", text: `vergeben am ${seit(s.id)} ✔` }) :
        knopf("🏅 Jetzt vergeben", async () => {
          await speichernS({ sofort: true });
          await sende("/api/eltern/einstellungen", { einstellungen: { sticker_eigen: eigene.filter((x) => x.name.trim() && x.symbol.trim()) } });
          await sende("/api/eltern/sticker-vergeben", { id: s.id });
          await laden();
        }, "haupt", "Vergeben ✔"))));
    zeichne_();
    return karte("Eigene Sticker",
      hilfe("Eigene Belohnungs-Sticker für das Album – zum Beispiel fürs Zimmeraufräumen. Vergeben von Hand, das Kind sieht sie im Sticker-Album."),
      box,
      eigene.length < 30 ? knopf("+ Sticker", () => {
        eigene.push({ id: "eigen-" + Math.random().toString(36).slice(2, 10), name: "", symbol: "", bedingung: "" });
        zeichne_(); return Promise.resolve(); }, "leise", "") : null);
  }

  /* ================================================================ Gutscheine (3.5) */
  function karteGutscheine() {
    /* 8.0.49: je Art nur die passenden Felder - Nachrichten: wie viele; VIP: Minuten und Nachrichten; sonst Minuten */
    const z = { art: "normal", minuten: 15, nachrichten: 10, anzahl: 1 };
    const felder = el("div");
    const liste = el("div", { class: "eh-liste" });
    const zeichneListe = () => {
      const codes = (d.gutscheine || []).slice().reverse();
      liste.replaceChildren(...(codes.length ? kurzliste(codes.slice(0, 200).map((c) => el("div", { class: "eh-eintrag" },
        el("div", { class: "eh-app-name" }, el("b", { class: "eh-code", text: c.code.replace(/(\d{3})(\d{3})/, "$1 $2") }),
          el("small", { text: `${GUTSCHEIN_ART[c.art] || c.art} · ${c.minuten}${c.art === "nachrichten" ? " Nachrichten" : " min"}` +
                              (c.nachrichten ? ` + ${c.nachrichten} Nachrichten` : "") +
                              (c.eingeloest ? ` · eingelöst ${c.eingeloest.slice(8, 10)}.${c.eingeloest.slice(5, 7)}. ${c.eingeloest.slice(11, 16)}` : "") })),
        c.eingeloest ? el("small", { class: "eh-gut", text: "✔" }) :
          knopf("×", async () => { await sende("/api/eltern/gutschein-loeschen", { code: c.code });
            d.gutscheine = d.gutscheine.filter((x) => x.code !== c.code); zeichneListe(); }, "rund", "Gelöscht ✔"))), 8)
        : [hilfe("Noch keine Gutscheine.")]));
    };
    zeichneListe();
    const MINUTEN = [15, 30, 45, 60, 90, 120].map((w) => [String(w), `${w} min`]);
    const NACHRICHTEN = [5, 10, 15, 20, 30, 50].map((w) => [String(w), `${w} Nachrichten`]);
    function zeichneFelder() {
      if (z.art === "nachrichten" && !NACHRICHTEN.some(([w]) => +w === z.minuten)) z.minuten = 10;
      if (z.art !== "nachrichten" && !MINUTEN.some(([w]) => +w === z.minuten)) z.minuten = 15;
      felder.replaceChildren(...[
        z.art === "nachrichten" ? zeile("Nachrichten mehr", auswahl(NACHRICHTEN, String(z.minuten), (v) => { z.minuten = +v; }))
          : zeile(z.art === "vip" ? "Zeit mit Freunden" : "Minuten", auswahl(MINUTEN, String(z.minuten), (v) => { z.minuten = +v; })),
        z.art === "vip" ? zeile("Nachrichten mehr", auswahl([["0", "keine"], ...NACHRICHTEN], String(z.nachrichten), (v) => { z.nachrichten = +v; })) : null,
      ].filter(Boolean));
    }
    zeichneFelder();
    const drucken = () => {
      const offen = (d.gutscheine || []).filter((c) => !c.eingeloest);
      if (!offen.length) { zeige("Keine offenen Gutscheine zum Drucken.", true); return; }
      const fenster = window.open("", "_blank");
      if (!fenster) { zeige("Bitte Pop-ups für diese Seite erlauben.", true); return; }
      fenster.document.write(`<!doctype html><meta charset="utf-8"><title>Gutscheine</title><style>
        body{font-family:sans-serif;display:grid;grid-template-columns:repeat(2,1fr);gap:8mm;padding:10mm}
        .g{border:2px dashed #888;border-radius:6mm;padding:6mm;text-align:center;break-inside:avoid}
        .c{font-size:30pt;font-weight:800;letter-spacing:4pt;margin:3mm 0}.a{font-size:13pt}</style>` +
        offen.map((c) => `<div class="g"><div class="a">${c.art === "besonders" ? "⭐ Besonderer Gutschein" : c.art === "bildschirm" ? "📺 Bildschirmzeit-Gutschein"
          : c.art === "nachrichten" || c.art === "vip" ? "💎 VIP-Gutschein" : "🎟️ Gutschein"}</div>` +
          `<div class="c">${c.code.replace(/(\d{3})(\d{3})/, "$1 $2")}</div><div class="a">${c.art === "nachrichten" ? `${c.minuten} Nachrichten mehr` : `${c.minuten} Minuten`}` +
          `${c.art === "besonders" ? " – geht immer" : c.art === "bildschirm" ? " mehr Bildschirmzeit (Filme, Musik)" : c.art === "vip" ? " mit Freunden schreiben, auch in der Pause" + (c.nachrichten ? ` + ${c.nachrichten} Nachrichten` : "")
          : c.art === "nachrichten" ? " im Messenger" : " mehr Spielzeit"}</div></div>`).join(""));
      fenster.document.close();
      fenster.focus();
      fenster.print();
    };
    return karte("Gutscheine",
      hilfe("Zum Ausdrucken: Das Kind tippt den Code am Fernseher ein (Kachel „Gutschein“). Spielzeit = mehr Zeit für alles (auch Spiele), Bildschirmzeit = mehr Zeit nur für Filme, Musik und Co. (nicht für Spiele mit Gaming-Zeit) – beide nur außerhalb der Sperrzeiten. Besonders = so viele Minuten geht alles, auch nachts, und nichts zählt. Eingelöster Bonus steht am Fernseher oben bei der Restzeit."),
      el("div", { class: "eh-feld" }, el("span", { text: "Art" }), segment([["normal", "🎟️ Spielzeit"], ["bildschirm", "📺 Bildschirmzeit"], ["besonders", "⭐ besonders"],
        ["nachrichten", "💬 Nachrichten"], ["vip", "💎 VIP-Freunde"]], z.art, (w) => { z.art = w; zeichneFelder(); })),
      felder,
      hilfe("💬 Nachrichten = heute so viele Nachrichten mehr im Messenger. 💎 VIP-Freunde = so viele Minuten mit Freunden schreiben und lesen, auch in Sperrzeiten, und so viele Nachrichten mehr."),
      zeile("Wie viele Gutscheine erstellen?", auswahl([1, 2, 3, 5, 10].map((n) => [String(n), n === 1 ? "1 Gutschein" : `${n} Gutscheine`]), String(z.anzahl), (v) => { z.anzahl = +v; })),
      el("div", { class: "eh-reihe" },
        knopf("Gutscheine erstellen", async () => {
          const antwort = await sende("/api/eltern/gutscheine", { art: z.art, minuten: z.minuten, anzahl: z.anzahl, nachrichten: z.art === "vip" ? z.nachrichten : 0 });
          d.gutscheine = (d.gutscheine || []).concat(antwort.neu); zeichneListe();
        }, "haupt", "Erstellt ✔"),
        knopf("🖨️ Offene drucken", async () => drucken(), "leise", "")),
      liste);
  }

  /* ================================================================ Statistik (4.0) */
  function seiteStatistik() {
    const box = el("div", { class: "eh-inhalt" }, hilfe("Lädt …"));
    hole("/api/eltern/statistik").then((s) => statistikZeichnen(box, s)).catch((e) => box.replaceChildren(hilfe(e.message)));
    return [box];
  }

  /* 8.0.67: Bereiche der Statistik (vom Server je App zugeordnet) */
  const ST_BEREICHE = { filme: ["🎬", "Filme & Videos", "#e5a00d"], spiele: ["🎮", "Spiele", "#e4002b"], lernen: ["📚", "Lernen & Lesen", "#00a389"],
    musik: ["🎵", "Musik & Hörbücher", "#9c4dcc"], kreativ: ["🎨", "Malen & Gestalten", "#f06292"], franzi: ["🐾", "Franzi & Mein Tag", "#ffb300"],
    familie: ["💬", "Familie & Nachrichten", "#42a5f5"], internet: ["🌐", "Internet", "#78909c"], gutenacht: ["🌙", "Gute Nacht", "#5c6bc0"],
    sonstiges: ["✨", "Sonstiges", "#9e9e9e"] };

  function statistikZeichnen(box, s) {
    const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    const tage = Object.keys(s.tage).sort();
    const heute = iso(new Date());
    let bereich = 7, tagWahl = tage.includes(heute) ? heute : (tage[tage.length - 1] || heute);
    const name = (id) => s.apps[id]?.name || id;
    const farbe = (id) => s.apps[id]?.farbe || "#7fa8ff";
    const bereichVon = (id) => s.apps[id]?.bereich || "sonstiges";
    const min = (sek) => Math.round(sek / 60);
    const dauer = (sek) => { const m = min(sek); return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`; };
    /* die n Kalendertage bis „ende“ (einschließlich) */
    const zeitraum = (n, versatz = 0) => Array.from({ length: n }, (_, i) => { const d = new Date(); d.setDate(d.getDate() - versatz - (n - 1 - i)); return iso(d); });
    function summen(liste) {
      const r = { summe: {}, aktiv: {}, stunden: Array(24).fill(0), proTag: {}, bereiche: {}, heat: Array.from({ length: 7 }, () => Array(24).fill(0)), gesamt: 0 };
      for (const t of liste) {
        r.proTag[t] = 0;
        const wt = (new Date(t + "T12:00").getDay() + 6) % 7;
        for (const [app, h] of Object.entries(s.tage[t] || {})) {
          for (const [stunde, [offen, akt]] of Object.entries(h)) {
            r.summe[app] = (r.summe[app] || 0) + offen; r.aktiv[app] = (r.aktiv[app] || 0) + akt;
            r.stunden[+stunde] += offen; r.proTag[t] += offen; r.gesamt += offen;
            r.heat[wt][+stunde] += offen;
            r.bereiche[bereichVon(app)] = (r.bereiche[bereichVon(app)] || 0) + offen;
          }
        }
      }
      return r;
    }
    const trend = (jetzt, vorher) => {
      if (!vorher) return jetzt ? "neu" : "";
      const p = Math.round((jetzt - vorher) / vorher * 100);
      return Math.abs(p) < 5 ? "≈ gleich" : p > 0 ? `▲ ${p} %` : `▼ ${-p} %`;
    };
    const zeichne_ = () => {
      const auswahl_ = zeitraum(bereich), davor = zeitraum(bereich, bereich);
      const r = summen(auswahl_), v = summen(davor);
      const vorherVoll = davor.some((t) => s.tage[t]);
      const vergleich = bereich === 1 ? "als gestern" : `als die ${bereich} Tage davor`;
      const art = (x, pred) => Object.entries(x.summe).filter(([id]) => pred(s.apps[id] || {}, id)).reduce((a, [, w]) => a + w, 0);
      const mitZeit = art(r, (a, id) => a.zeit === "zaehlt" || id === "games");
      const top = Object.entries(r.summe).sort((a, b) => b[1] - a[1]);
      const groesste = top[0]?.[1] || 1;
      const maxStunde = Math.max(1, ...r.stunden);
      const maxTag = Math.max(1, ...Object.values(r.proTag));
      const maxHeat = Math.max(1, ...r.heat.flat());
      const bereicheSortiert = Object.entries(r.bereiche).sort((a, b) => b[1] - a[1]);
      /* Lernen und Sterne im Zeitraum */
      const ln = s.lernen || { tage: {} }, lz = auswahl_.map((t) => ln.tage[t] || { runden: 0, aufgaben: 0, richtig: 0, lesen: 0 });
      const lSumme = lz.reduce((a, x) => ({ runden: a.runden + x.runden, aufgaben: a.aufgaben + x.aufgaben, richtig: a.richtig + x.richtig, lesen: a.lesen + x.lesen }),
                               { runden: 0, aufgaben: 0, richtig: 0, lesen: 0 });
      const lVorher = davor.reduce((a, t) => a + ((ln.tage[t] || {}).runden || 0), 0);
      const lernTage = lz.filter((x) => x.runden || x.lesen).length;
      const maxRunden = Math.max(1, ...lz.map((x) => x.runden + x.lesen));
      const st = s.sterne || { tage: {}, getauscht: {} };
      const sterneZ = auswahl_.map((t) => st.tage[t] || 0), sterneSumme = sterneZ.reduce((a, b) => a + b, 0);
      const getauscht = auswahl_.reduce((a, t) => a + (st.getauscht[t] || 0), 0);
      const maxSterne = Math.max(1, ...sterneZ);
      const kurzTag = (t) => bereich <= 7 ? TAGE[(new Date(t + "T12:00").getDay() + 6) % 7] : t.slice(8);
      /* ein Tag im Detail */
      const tag = s.tage[tagWahl] || {};
      const zeitstrahl = Array.from({ length: 24 }, (_, h) => {
        const hh = String(h).padStart(2, "0");
        const inStunde = Object.entries(tag).map(([app, x]) => [app, (x[hh] || [0])[0]]).filter(([, w]) => w > 0).sort((a, b) => b[1] - a[1]);
        return { h, apps: inStunde, summe: inStunde.reduce((a, [, w]) => a + w, 0) };
      });
      const kachel = (wert, text, zusatz = "") => el("div", {}, el("b", { text: wert }), el("small", { text }), zusatz ? el("small", { class: "st-trend", text: zusatz }) : null);
      box.replaceChildren(...[
        karte("", segment([["1", "Heute"], ["7", "7 Tage"], ["30", "30 Tage"]], String(bereich), (w) => { bereich = +w; zeichne_(); }),
          el("div", { class: "st-kacheln" },
            kachel(dauer(r.gesamt), "insgesamt am Fernseher", vorherVoll ? `${trend(r.gesamt, v.gesamt)} ${vergleich}` : ""),
            bereich > 1 ? kachel(dauer(r.gesamt / bereich), "pro Tag im Schnitt") : kachel(dauer(mitZeit), "mit Spielzeit"),
            bereich > 1 ? kachel(dauer(mitZeit), "mit Spielzeit", vorherVoll ? `${trend(mitZeit, art(v, (a, id) => a.zeit === "zaehlt" || id === "games"))} ${vergleich}` : "")
                        : kachel(dauer(r.bereiche.lernen || 0), "Lernen & Lesen"),
            bereich > 1 ? kachel(dauer(r.bereiche.lernen || 0), "Lernen & Lesen", vorherVoll ? `${trend(r.bereiche.lernen || 0, v.bereiche.lernen || 0)} ${vergleich}` : "")
                        : kachel(dauer(r.bereiche.gutenacht || 0), "Gute Nacht"))),
        karte("Nach Bereich", ...(bereicheSortiert.length ? [
          el("div", { class: "st-stapel" }, ...bereicheSortiert.map(([b, w]) => el("i", { title: `${ST_BEREICHE[b]?.[1] || b}: ${dauer(w)}`,
            style: `flex:${w};background:${ST_BEREICHE[b]?.[2] || "#9e9e9e"}` }))),
          ...bereicheSortiert.map(([b, w]) => el("div", { class: "st-bereich" },
            el("span", { class: "st-punkt", style: `background:${ST_BEREICHE[b]?.[2] || "#9e9e9e"}` }),
            el("span", { class: "st-b-name", text: `${ST_BEREICHE[b]?.[0] || ""} ${ST_BEREICHE[b]?.[1] || b}` }),
            el("b", { text: dauer(w) }), el("small", { text: `${Math.round(w / Math.max(1, r.gesamt) * 100)} %` }),
            el("small", { class: "st-trend", text: vorherVoll ? trend(w, v.bereiche[b] || 0) : "" }))),
          vorherVoll ? hilfe(`▲/▼ = Vergleich mit ${bereich === 1 ? "gestern" : `den ${bereich} Tagen davor`}.`) : null].filter(Boolean)
          : [hilfe("Noch keine Nutzung in diesem Zeitraum.")])),
        karte("Was am meisten", ...(top.length ? top.slice(0, 12).map(([id, w]) => el("div", { class: "st-zeile" },
          el("div", { class: "st-name" }, el("span", { text: name(id) }), el("small", { text: `${dauer(w)} · davon aktiv ${dauer(r.aktiv[id] || 0)}` })),
          el("div", { class: "st-balken" }, el("i", { style: `width:${w / groesste * 100}%;background:${farbe(id)}` }),
            el("i", { class: "aktiv", style: `width:${(r.aktiv[id] || 0) / groesste * 100}%` }))))
          : [hilfe("Noch keine Nutzung in diesem Zeitraum.")])),
        karte("📚 Lernen",
          el("div", { class: "st-kacheln" },
            kachel(String(lSumme.runden), lSumme.runden === 1 ? "Lernrunde" : "Lernrunden", vorherVoll || lVorher ? `${trend(lSumme.runden, lVorher)} ${vergleich}` : ""),
            kachel(lSumme.aufgaben ? `${Math.round(lSumme.richtig / lSumme.aufgaben * 100)} %` : "–", `richtig (${lSumme.aufgaben} Aufgaben)`),
            kachel(String(lSumme.lesen), "Lesetexte"),
            kachel(bereich > 1 ? `${lernTage} von ${bereich}` : (lernTage ? "ja" : "nein"), bereich > 1 ? "Tagen gelernt" : "heute gelernt")),
          bereich > 1 ? el("div", { class: "eh-balken st-tage" }, ...auswahl_.map((t, i) => el("div", { title: `${t}: ${lz[i].runden} Runden, ${lz[i].lesen} Texte` },
            el("i", { style: `height:${(lz[i].runden + lz[i].lesen) / maxRunden * 100}%;background:#00a389` }), el("small", { text: kurzTag(t) }),
            el("b", { text: String(lz[i].runden + lz[i].lesen || "") })))) : null,
          hilfe(`Insgesamt ${ln.runden_gesamt || 0} Lernrunden · ${ln.lerntage_folge || 0} ${ln.lerntage_folge === 1 ? "Tag" : "Tage"} am Stück · ` +
                `${ln.themen_stern || 0} Themen mit ⭐, ${ln.themen_drei || 0} mit ⭐⭐⭐. Details: Mein Tag → Lernwoche.`)),
        karte("🌟 Sterne",
          el("div", { class: "st-kacheln" },
            kachel(String(sterneSumme), "Sterne verdient"), kachel(`${getauscht} min`, "gegen Zeit getauscht"),
            kachel(String(st.konto || 0), "Sterne auf dem Konto")),
          bereich > 1 ? el("div", { class: "eh-balken st-tage" }, ...auswahl_.map((t, i) => el("div", { title: `${t}: ${sterneZ[i]} Sterne` },
            el("i", { style: `height:${sterneZ[i] / maxSterne * 100}%;background:#ffc107` }), el("small", { text: kurzTag(t) }),
            el("b", { text: String(sterneZ[i] || "") })))) : null),
        karte("Wann am Tag", el("div", { class: "st-uhr" }, ...r.stunden.map((w, h) => el("div", { title: `${h}–${h + 1} Uhr: ${dauer(w)}` },
          el("i", { style: `height:${w / maxStunde * 100}%` }), el("small", { text: h % 3 === 0 ? String(h) : "" })))),
          hilfe("Summe je Stunde im gewählten Zeitraum."),
          bereich > 1 ? el("div", { class: "st-heat" }, ...r.heat.flatMap((zeile, wt) => [el("small", { text: TAGE[wt] }),
            ...zeile.map((w, h) => el("i", { title: `${TAGE[wt]} ${h}–${h + 1} Uhr: ${dauer(w)}`, style: `opacity:${w ? 0.15 + 0.85 * w / maxHeat : 0.06}` }))]),
            el("small", {}), ...Array.from({ length: 24 }, (_, h) => el("small", { class: "st-heat-h", text: h % 6 === 0 ? String(h) : "" }))) : null,
          bereich > 1 ? hilfe("Je heller, desto mehr: Wochentag und Uhrzeit.") : null),
        bereich > 1 ? karte("Jeder Tag", el("div", { class: "eh-balken st-tage" }, ...auswahl_.map((t) => el("div", { title: `${t}: ${dauer(r.proTag[t])}` },
          el("i", { style: `height:${r.proTag[t] / maxTag * 100}%` }), el("small", { text: kurzTag(t) }),
          el("b", { text: String(min(r.proTag[t]) || "") }))))) : null,
        karte("Ein Tag im Detail",
          el("div", { class: "eh-reihe eng" },
            knopf("‹", () => { const i = tage.indexOf(tagWahl); if (i > 0) { tagWahl = tage[i - 1]; zeichne_(); } return Promise.resolve(); }, "rund", ""),
            el("b", { class: "eh-breit st-datum", text: new Date(tagWahl + "T12:00").toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" }) }),
            knopf("›", () => { const i = tage.indexOf(tagWahl); if (i < tage.length - 1) { tagWahl = tage[i + 1]; zeichne_(); } return Promise.resolve(); }, "rund", "")),
          el("div", { class: "st-strahl" }, ...zeitstrahl.map((z) => el("div", { title: `${z.h} Uhr` },
            ...z.apps.map(([app, w]) => el("i", { style: `flex:${w};background:${farbe(app)}` })),
            z.summe < 3600 ? el("i", { class: "leer", style: `flex:${3600 - z.summe}` }) : null))),
          el("div", { class: "st-achse" }, ...[0, 6, 12, 18, 24].map((h) => el("small", { text: `${h}` }))),
          ...kurzliste(zeitstrahl.filter((z) => z.summe).map((z) => el("div", { class: "eh-eintrag" },
            el("b", { class: "st-stunde", text: `${String(z.h).padStart(2, "0")}:00` }),
            el("div", { class: "eh-app-name" }, ...z.apps.map(([app, w]) => el("small", { text: `${name(app)} · ${dauer(w)}` }))))), 6)),
        (s.gutscheine || []).length ? karte("Eingelöste Gutscheine", ...kurzliste(s.gutscheine.slice(-50).reverse().map((c) =>
          el("div", { class: "eh-eintrag" }, el("span", { text: `${c.art === "besonders" ? "⭐" : c.art === "bildschirm" ? "📺" : "🎟️"} ${c.minuten} min` }),
            el("small", { text: `${c.eingeloest.slice(8, 10)}.${c.eingeloest.slice(5, 7)}. ${c.eingeloest.slice(11, 16)}` }))), 5)) : null,
      ].filter(Boolean));
    };
    zeichne_();
  }

  /* ================================================================ 6.0: Klang-Ordner (eigene Klänge) */
  /* 6.9.47: Bildschirmschoner (Franzi + Uhr) und Standby nach Minuten ohne Eingabe */
  function karteBildschirm() {
    const b = d.einstellungen.bildschirm = Object.assign({ schoner_min: 5, standby_min: 0 }, d.bildschirm || {}, d.einstellungen.bildschirm || {});
    const speichernB = () => einstellung("bildschirm", { schoner_min: b.schoner_min, standby_min: b.standby_min }, { sofort: true });
    return karte("🖥️ Bildschirmschoner & Standby",
      zeile("Bildschirmschoner nach", auswahl([["0", "aus"], ["2", "2 min"], ["5", "5 min"], ["10", "10 min"], ["15", "15 min"], ["30", "30 min"]],
        String(b.schoner_min), (v) => { b.schoner_min = +v; speichernB(); })),
      hilfe("Tagsüber: große Uhr und eine dösende Franzi auf dunklem Grund, alles wandert alle 30 Sekunden ein Stück (schont den Fernseher). Nachts kommt wie bisher der Nachthimmel."),
      zeile("Fernseher aus (Standby) nach", auswahl([["0", "nie"], ["15", "15 min"], ["30", "30 min"], ["60", "1 Stunde"], ["90", "1½ Stunden"], ["120", "2 Stunden"]],
        String(b.standby_min), (v) => { b.standby_min = +v; speichernB(); })),
      hilfe("Nur, wenn niemand eine Taste drückt und nichts läuft (kein Video, Hörbuch, Musik, Spiel). Eine Minute vorher erscheint ein Hinweis. Ist ein Wecker eingestellt und das Einschalten per CEC nicht geprüft, bleibt der Fernseher an."));
  }

  /* 6.9.40: EIN gemeinsames Objekt für alle Klang-Karten (sonst überschreibt eine Karte beim Speichern die andere) */
  function klangEinst() {
    const kl = d.einstellungen.klaenge = d.einstellungen.klaenge || {};
    for (const [k, v] of Object.entries({ ordner: "", ordner_arten: {}, ereignisse: {}, bedienung_laut: 100, musik: {} })) if (kl[k] === undefined) kl[k] = v;
    return kl;
  }
  function karteEigeneKlaenge() {
    const kl = klangEinst();
    /* Ordner: allgemein + je Art (6.9.40) */
    const ordnerZeile = (art, titel, symbol) => {
      const stand = el("small", { class: "eh-klang-stand" });
      const zeigeStand = () => {
        if (!ordnerVon(art)) { stand.textContent = "kein Ordner"; return Promise.resolve(); }
        stand.textContent = "wird gesucht …";
        return eigeneLaden(true, art).then((l) => { const f = eigeneFehlerJe.get(art); stand.textContent = f ? "⚠️ " + f : `${l.length} Klänge`; });
      };
      if (ordnerVon(art)) zeigeStand();
      const feld = quellenFelder(art ? kl.ordner_arten[art] || "" : kl.ordner, (v, _, i) => {      /* 8.0.13: mehrere Quellen */
        if (art) kl.ordner_arten = { ...kl.ordner_arten, [art]: v }; else kl.ordner = v;
        speichere("klaenge", () => sende("/api/eltern/einstellungen", { einstellungen: { klaenge: kl } }).then(zeigeStand), { feld: i });
      });
      return el("div", { class: "eh-feld eh-klang-ordner", "data-art": art || "allgemein" }, el("span", {}, `${symbol} ${titel} `, stand), feld);
    };
    /* 8.0.60: klarere Namen - ein Ordner für alles, dazu auf Wunsch eigene Ordner je Zweck */
    const ordnerKarte = karte("🎵 Ordner für eigene Klänge",
      hilfe("So geht's: einen Ordner mit Klängen (mp3, ogg, wav …) im FileBrowser freigeben (unbefristet, ohne Passwort) und den Link hier eintragen. " +
            "Die Klänge erscheinen dann in den Klang-Auswahlen oben (je Ereignis). Der Ordner „für alles“ steht überall zur Wahl; " +
            "Ordner je Zweck erscheinen nur dort, wo sie passen (z. B. Wecktöne nur beim Wecker). Höchstens 10 Minuten, 50 MB je Klang."),
      ordnerZeile("", "Ordner für alles", "📁"),
      el("details", { class: "eh-mehr" }, el("summary", { text: "Eigene Ordner je Zweck (optional)" }),
        ...(d.klang_arten || []).map((a) => ordnerZeile(a.id, `nur für ${a.name}`, a.symbol))));
    return ordnerKarte;
  }

  /* 6.9.40: Klang je Ereignis, Pakete, Lautstärke der Bedienung */
  function karteKlangEreignisse() {
    const kl = klangEinst();
    const speichernKl = (opt) => speichere("klaenge", () => sende("/api/eltern/einstellungen", { einstellungen: { klaenge: kl } }), opt);
    const tabelle = el("div", { class: "eh-liste" });
    const zeichneTabelle = () => {
      let gruppe = "";
      tabelle.replaceChildren(...(d.klang_ereignisse || []).flatMap((e) => {
        const kopf_ = e.gruppe !== gruppe ? [el("h4", { text: (gruppe = e.gruppe) })] : [];
        const leer = e.id === "meldung" ? "🔔 Gong (Standard)" : "Eingebaut";
        return [...kopf_, el("div", { class: "eh-eintrag spalte eh-ereignis", "data-ereignis": e.id }, el("span", { text: e.name }),
          klangWahl(kl.ereignisse[e.id] || "", (v) => { kl.ereignisse = { ...kl.ereignisse, [e.id]: v || "" }; speichernKl({ sofort: true }); },
                    { leer, leerId: e.id === "meldung" ? "gong" : "", art: e.art }))];
      }));
    };
    zeichneTabelle();
    const paketKnoepfe = el("div", { class: "eh-chips eh-pakete" }, ...Object.entries(d.klang_pakete || {}).map(([id, p]) => {
      const k = el("button", { type: "button", class: "eh-knopf leise", text: p.name, "data-paket": id });
      k.addEventListener("click", () => {
        kl.ereignisse = { ...p.ereignisse }; kl.bedienung_laut = p.bedienung_laut;
        laut.value = String(p.bedienung_laut); lautText.textContent = `${p.bedienung_laut} %`;
        zeichneTabelle(); speichernKl({ sofort: true });
      });
      return k;
    }));
    const laut = el("input", { type: "range", min: 0, max: 100, step: 10, value: String(kl.bedienung_laut ?? 100), class: "eh-regler" });
    const lautText = el("small", { text: `${kl.bedienung_laut ?? 100} %` });
    laut.addEventListener("input", () => { kl.bedienung_laut = +laut.value; lautText.textContent = `${laut.value} %`; speichernKl(); });
    return karte("🎛️ Klang je Ereignis",
      hilfe("Welcher Ton wann spielt. „Eingebaut“ ist der Ton des Fernsehers, „Ohne Ton“ macht still. Töne in den Spielen selbst bleiben fest."),
      el("div", { class: "eh-feld" }, el("span", { text: "Paket (setzt alles auf einmal)" }), paketKnoepfe),
      zeile("Lautstärke der Bedienung", laut, lautText),
      tabelle);
  }

  /* 6.9.40: Hintergrundmusik auf der Startseite und in Franzis Zimmer (ab Werk aus) */
  function karteMusik() {
    const kl = klangEinst();
    const speichernKl = (opt) => speichere("klaenge", () => sende("/api/eltern/einstellungen", { einstellungen: { klaenge: kl } }), opt);
    const ort = (id, titel) => {
      const m = kl.musik[id] = Object.assign({ an: false, klang: "", laut: 30 }, kl.musik[id] || {});
      const an = schalter(m.an, (v, c) => { if (v && !m.klang) { c.checked = false; zeige("Erst ein Stück wählen, dann einschalten.", true); return; } m.an = v; speichernKl({ sofort: true }); });
      const laut = el("input", { type: "range", min: 5, max: 100, step: 5, value: String(m.laut), class: "eh-regler" });
      laut.addEventListener("input", () => { m.laut = +laut.value; speichernKl(); });
      return el("div", { class: "eh-eintrag spalte", "data-musik": id }, zeile(titel, an),
        klangWahl(m.klang, (v) => { m.klang = v || ""; if (!m.klang) { m.an = false; an.checked = false; } speichernKl({ sofort: true }); },
                  { leer: "– kein Stück –", leerId: "", art: "musik", nurEigene: true }),
        zeile("Lautstärke", laut));
    };
    return karte("🎶 Hintergrundmusik",
      hilfe("Leise Musik in Schleife – nur, wenn gerade nichts anderes läuft. Stücke kommen aus dem Ordner „Hintergrundmusik“ (oder dem allgemeinen)."),
      ort("start", "Startseite"), hilfe("In Franzis Zimmer gibt es dafür die Musikbox aus dem Sterne-Shop – Franzi tanzt mit."));
  }

  /* ================================================================ 5.1: Auszeit */
  function auszeitSchalter(text) {
    const k = el("button", { type: "button", class: "eh-knopf schnell" + (auszeitAuf ? " an" : ""), text });
    k.addEventListener("click", () => { auszeitAuf = !auszeitAuf; zeichne(); });
    return k;
  }
  function karteAuszeit() {
    if (d.gesperrt && !d.gesperrt.auszeit) return null;             /* fest gesperrt: erst freigeben */
    const laeuft = Boolean(d.gesperrt?.auszeit);
    const feld = el("input", { type: "number", min: 1, max: 240, value: 20, inputmode: "numeric", class: "eh-zahl", "aria-label": "Minuten" });
    const starte = (min) => sende("/api/eltern/auszeit", { minuten: min }).then((a) => { laden(); return a; });
    return el("div", { class: "eh-auszeit" },
      el("h4", { text: laeuft ? `⏳ Auszeit verlängern (noch ${Math.ceil((d.gesperrt.rest_s || 0) / 60)} min)` : "⏳ Auszeit" }),
      hilfe(laeuft ? "Die Minuten kommen zur laufenden Auszeit dazu."
                   : "Alles wird gesperrt, am Fernseher läuft nur ein Countdown. Danach ist er von selbst wieder frei."),
      el("div", { class: "eh-chips" }, ...(laeuft ? [5, 10, 15] : [5, 10, 15, 30, 60]).map((m) =>
        knopf(`${laeuft ? "+" : ""}${m} min`, () => starte(m), "chip", laeuft ? "Verlängert ✔" : "Auszeit läuft ✔"))),
      el("div", { class: "eh-reihe eh-suche" }, feld,
        knopf(laeuft ? "Verlängern" : "Auszeit starten", () => {
          const m = parseInt(feld.value, 10);
          if (!(m >= 1 && m <= 240)) return Promise.reject(new Error("Bitte 1 bis 240 Minuten."));
          return starte(m);
        }, laeuft ? "" : "gefahr", laeuft ? "Verlängert ✔" : "Auszeit läuft ✔")));
  }

  /* ================================================================ 5.0: Designs, Wetter, Schule, Kinderwelten, Kinder-News */
  /* 6.9.42: das ganze Design speichern (Farben, Abend, Animation, eigene Hintergründe) - eine Stelle für alle Karten */
  const designSpeichern = (opt) => { const ds = d.design; return einstellung("design", { erlaubt: ds.erlaubt, ansichten: ds.ansichten,
    abend_aktiv: ds.abend_aktiv, abend_ab: ds.abend_ab, morgen_ab: ds.morgen_ab, animation: ds.animation || "sparsam",
    hintergruende: ds.hintergruende || {}, hintergrund_ordner: ds.hintergrund_ordner || "" }, opt); };

  /* 8.0.33: Schalter für selten gebrauchte, technische Einstellungen (Bild-Plätze, Klang-Ordner, Retro-Bilder) */
  function karteErweitert() {
    const ea = Object.assign({ erweitert: false }, d.einstellungen.eltern_ansicht || {});
    return karte("🛠️ Erweiterte Einstellungen",
      zeile("Erweiterte Einstellungen zeigen", schalter(ea.erweitert, (an) => {
        d.einstellungen.eltern_ansicht = Object.assign({}, ea, { erweitert: an });
        einstellung("eltern_ansicht", d.einstellungen.eltern_ansicht, { sofort: true });
        zeichne();
      })),
      hilfe("Für Bastler: Bild-Plätze (eigene Bilder für Räume, Franzis Augen …), Klang-Ordner und Retro-Spiele-Bilder. Für den Alltag nicht nötig."));
  }

  /* 6.9.52: Bild-Plätze - je Platz ein eigenes Bild hochladen oder zurück zur Vorgabe; Schablonen zum Herunterladen */
  function karteBildplaetze(nurGruppe = null) {
    const HUEPFEN = "Franzi hüpft";                     /* 8.0.68: eigene Seite unter Aussehen */
    const gruppen = [...new Set((d.bildplaetze || []).map((b) => b.gruppe))].filter((g) => (nurGruppe ? g === nurGruppe : g !== HUEPFEN));
    const stempel = Date.now();
    const zeile_ = (b) => {
      const vorschau = el("img", { class: "eh-bp-bild", alt: "", src: `/bilder/${b.platz}?v=${stempel}` });
      const datei = el("input", { type: "file", accept: b.alpha ? "image/png" : "image/png,image/jpeg,image/webp", class: "eh-datei" });
      datei.addEventListener("change", () => {
        const f = datei.files?.[0];
        if (!f) return;
        if (f.size > 6 * 1024 * 1024) { zeige("Das Bild ist zu groß (höchstens 6 MB).", true); datei.value = ""; return; }
        const leser = new FileReader();
        leser.onload = async () => {
          try { await sende("/api/eltern/bildplatz", { platz: b.platz, daten: leser.result }); b.eigen = true; zeige("Bild gespeichert ✔");
                vorschau.src = `/bilder/${b.platz}?v=${Date.now()}`; zurueck.hidden = false; }
          catch (e) { zeige(fehlerText(e), true); }
          datei.value = "";
        };
        leser.readAsDataURL(f);
      });
      const zurueck = knopf("Vorgabe", async () => {
        await sende("/api/eltern/bildplatz-zuruecksetzen", { platz: b.platz }); b.eigen = false;
        vorschau.src = `/bilder/${b.platz}?v=${Date.now()}`; zurueck.hidden = true;
      }, "leise", "Zurück zur Vorgabe ✔");
      zurueck.hidden = !b.eigen;
      return el("div", { class: "eh-eintrag eh-bp", "data-platz": b.platz }, vorschau,
        el("div", { class: "eh-bp-text" }, el("b", { text: b.name }), el("small", { text: `mind. ${b.min[0]} × ${b.min[1]}${b.alpha ? " · PNG durchsichtig" : ""}` }),
          el("a", { href: `/bilder/${b.platz}?vorgabe=1`, target: "_blank", class: "eh-bp-vorgabe", text: "👁 Vorgabe ansehen" }), datei),   /* 8.0.118 */
        zurueck);
    };
    const SCHABLONEN = [["Franzi (512 × 512)", "franzi-schablone-zeichnen"], ["Raum (1600 × 1320)", "raum-schablone-zeichnen"],
                        ["Postkarte Vorderseite", "postkarte-vorderseite-schablone-beschriftet"], ["Postkarte Rückseite", "postkarte-rueckseite-schablone-beschriftet"],
                        ["Hintergrund (1920 × 1080)", "hintergrund-schablone-zeichnen"], ["Gegenstand (512 × 512)", "gegenstand-schablone-beschriftet"]];
    if (nurGruppe) {
      return [karte("🦘 Texturen für „Franzi hüpft“",
        hilfe("Eigene Bilder für Boden, Blöcke, Wasser und Deko im Jump'n'Run – je Platz hochladen, „Vorgabe“ holt das Beispiel zurück. " +
              "Am besten kleine quadratische Pixel-Bilder (z. B. 48 × 48 für Boden und Blöcke, 64 × 64 für Deko); Deko, Stacheln und Hügel " +
              "als PNG mit durchsichtigem Hintergrund. Die Bilder bleiben auf dem Fernseher, auch bei Updates."),
        el("p", { class: "eh-hilfe", text: "Mitgeliefert sind nur einfache eigene Beispiele." })),
        ...gruppen.map((g) => karte(g, ...(d.bildplaetze || []).filter((b) => b.gruppe === g).map(zeile_)))];
    }
    return [karte("🧩 Bild-Plätze",
      hilfe("Eigene Bilder statt der mitgelieferten – je Platz hochladen; „Vorgabe“ holt das Original zurück. Die Bilder bleiben auf dem Fernseher (auch bei Updates). Schablonen helfen beim Zeichnen."),
      el("div", { class: "eh-reihe" }, ...SCHABLONEN.map(([n, f]) => el("a", { class: "eh-knopf leise", href: `/bilder/schablonen/${f}.png`, download: f + ".png", text: "⬇ " + n })))),
      ...gruppen.map((g) => karte(g, ...(d.bildplaetze || []).filter((b) => b.gruppe === g).map(zeile_)))];
  }

  /* 8.0.136: Texturen für „Franzi hüpft“ - alle Teile eines Levels, in Gruppen, als Kachel-Raster mit Vorschau auf Karo
     (zeigt die Durchsicht), Status „eigen“/„Vorgabe“, Bild ablegen oder antippen, mehrere auf einmal (Dateiname = Platz),
     alle Vorlagen als ZIP zum Übermalen, Testen direkt hier. */
  function karteHuepfenTexturen() {
    const TEILE = [["hintergrund", "🌄 Hintergrund"], ["boden", "🧱 Boden & Wege"], ["gefahr", "⚠️ Gefahr"], ["sammeln", "⭐ Sammeln & Extras"],
                   ["gegner", "🐌 Gegner"], ["ablauf", "🏁 Start, Ziel & Türen"], ["deko", "🌳 Deko"]];
    const NUR_EIGEN_TEXT = "Ohne eigenes Bild zeichnet das Spiel diesen Teil selbst – die Vorgabe zeigt nur Größe und Stil.";
    const plaetze = () => (d.bildplaetze || []).filter((b) => b.gruppe === "Franzi hüpft");
    const kurz = (b) => b.platz.replace("spiele/huepfen/", "").replace(/\.png$/, "");
    const stand = el("p", { class: "eh-tex-stand" });
    const zeigeStand = () => { const p = plaetze(), n = p.filter((b) => b.eigen).length; stand.textContent = `${n} von ${p.length} Teilen mit eigenem Bild`; };
    const lies = (f) => new Promise((ok, nein) => { const l = new FileReader(); l.onload = () => ok(l.result); l.onerror = nein; l.readAsDataURL(f); });
    const kacheln = new Map();
    async function hochladen(b, f) {
      if (f.size > 6 * 1024 * 1024) throw new Error(`${f.name}: zu groß (höchstens 6 MB).`);
      await sende("/api/eltern/bildplatz", { platz: b.platz, daten: await lies(f) });
      b.eigen = true; kacheln.get(b.platz)?.neu(); zeigeStand();
    }
    function kachel(b) {
      const bild = el("img", { class: "eh-tex-bild" + (kurz(b) === "hintergrund" ? " breit" : ""), alt: "", src: `/bilder/${b.platz}?v=${Date.now()}` });
      const marke = el("span", { class: "eh-tex-marke" });
      const datei = el("input", { type: "file", accept: b.alpha ? "image/png" : "image/png,image/jpeg,image/webp", hidden: true });
      const zurueck = el("button", { type: "button", class: "eh-tex-zurueck", title: "Zurück zur Vorgabe", text: "↩ Vorgabe" });
      const box = el("div", { class: "eh-tex", tabindex: "0", title: "Antippen oder ein Bild hierher ziehen" },
        el("div", { class: "eh-tex-karo" }, bild), el("b", { text: b.name }),
        el("small", { text: `${kurz(b)}.png · ab ${b.min[0]} × ${b.min[1]}${b.alpha ? " · durchsichtig" : ""}` }), marke, zurueck, datei);
      if (nurEigen.has(kurz(b))) box.title += " – ohne eigenes Bild zeichnet das Spiel ihn selbst";
      const neu = () => {
        bild.src = `/bilder/${b.platz}?v=${Date.now()}`;
        marke.textContent = b.eigen ? "✔ eigenes Bild" : nurEigen.has(kurz(b)) ? "gezeichnet" : "Vorgabe"; marke.classList.toggle("an", b.eigen);
        box.classList.toggle("eigen", b.eigen); zurueck.hidden = !b.eigen;
      };
      kacheln.set(b.platz, { neu });
      const nimm = async (f) => { if (!f) return; box.classList.add("laedt"); try { await hochladen(b, f); zeige(`${b.name}: gespeichert ✔`); } catch (e) { zeige(fehlerText(e), true); } box.classList.remove("laedt"); };
      box.addEventListener("click", (e) => { if (e.target !== zurueck) datei.click(); });
      box.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); datei.click(); } });
      datei.addEventListener("change", () => { nimm(datei.files?.[0]); datei.value = ""; });
      box.addEventListener("dragover", (e) => { e.preventDefault(); box.classList.add("ziel"); });
      box.addEventListener("dragleave", () => box.classList.remove("ziel"));
      box.addEventListener("drop", (e) => { e.preventDefault(); box.classList.remove("ziel"); nimm(e.dataTransfer.files?.[0]); });
      zurueck.addEventListener("click", async (e) => {
        e.stopPropagation();
        try { await sende("/api/eltern/bildplatz-zuruecksetzen", { platz: b.platz }); b.eigen = false; neu(); zeigeStand(); zeige("Zurück zur Vorgabe ✔"); }
        catch (f) { zeige(fehlerText(f), true); }
      });
      neu();
      return box;
    }
    /* Mehrere auf einmal: der Dateiname sagt, wohin (stern.png → Stern) */
    const viele = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", multiple: true, hidden: true });
    viele.addEventListener("change", async () => {
      const nachName = new Map(plaetze().map((b) => [kurz(b), b]));
      let gut = 0; const unbekannt = [];
      for (const f of [...(viele.files || [])]) {
        const b = nachName.get(f.name.replace(/\.[a-z0-9]+$/i, "").toLowerCase().trim());
        if (!b) { unbekannt.push(f.name); continue; }
        try { await hochladen(b, f); gut++; } catch (e) { zeige(fehlerText(e), true); }
      }
      viele.value = "";
      zeige(`${gut} ${gut === 1 ? "Bild" : "Bilder"} gespeichert ✔` + (unbekannt.length ? ` · unbekannt: ${unbekannt.slice(0, 4).join(", ")}${unbekannt.length > 4 ? " …" : ""}` : ""), Boolean(unbekannt.length && !gut));
    });
    const zipLaden = async () => {
      const antwort = await fetch("/api/eltern/huepfen-vorlagen.zip", { headers: { "X-FF-Eltern": leseElternToken() } });
      if (!antwort.ok) throw new Error("Die Vorlagen ließen sich nicht laden.");
      const a = el("a", { href: URL.createObjectURL(await antwort.blob()), download: "franzi-huepft-vorlagen.zip" });
      document.body.append(a); a.click(); a.remove();
    };
    const nurEigen = new Set(["hintergrund", "eis", "feder", "broeckel", "hang-hoch", "hang-runter", "plattform", "leiter", "schwimmwasser", "wind",
      "stern", "muenze", "herz", "schluessel", "fluegel", "portalkanone", "seifenblase", "magnet", "pilz", "schnecke", "biene", "frosch",
      "faehnchen", "faehnchen-an", "ziel", "tuer", "schalter", "schalter-an", "tor", "ausgang", "portal-blau", "portal-orange"]);
    zeigeStand();
    return [
      karte("🦘 Texturen für „Franzi hüpft“",
        hilfe("Jedes Teil eines Levels kann ein eigenes Bild bekommen. Antippen oder ein Bild auf die Kachel ziehen. Boden, Blöcke und Gegenstände " +
              "am besten quadratisch (z. B. 64 × 64), Gegenstände, Gegner und Deko als PNG mit durchsichtigem Hintergrund. Gegner schauen nach links " +
              "(das Spiel spiegelt sie). Der Hintergrund ist ein breites Bild (z. B. 1920 × 1080) und läuft langsam mit. Die Bilder bleiben auf dem Fernseher, auch bei Updates. " +
              "Ein Kachel-Set (Figuren & Kachel-Sets) geht für seine Teile vor."),
        stand,
        el("div", { class: "eh-reihe" },
          knopf("⬇ Alle Vorlagen (ZIP)", zipLaden, "leise", ""),
          knopf("📤 Mehrere Bilder auf einmal", async () => viele.click(), "", ""),
          knopf("▶ Testen", async () => levelTesten(null), "leise", ""), viele),
        el("p", { class: "eh-hilfe", text: "Tipp: ZIP laden, Bilder übermalen, mit gleichem Dateinamen (z. B. stern.png) alle auf einmal wieder hochladen." })),
      ...TEILE.map(([teil, titel]) => {
        const liste = plaetze().filter((b) => (b.teil || "deko") === teil);
        if (!liste.length) return null;
        const alle = liste.every((b) => nurEigen.has(kurz(b))), manche = !alle && liste.some((b) => nurEigen.has(kurz(b)));
        return karte(titel, alle ? el("p", { class: "eh-hilfe", text: NUR_EIGEN_TEXT }) : manche ? el("p", { class: "eh-hilfe", text: "Teile mit „gezeichnet“: " + NUR_EIGEN_TEXT }) : null,
          el("div", { class: "eh-tex-raster" + (teil === "hintergrund" ? " breit" : "") }, ...liste.map(kachel)));
      }),
    ];
  }

  /* 8.0.70: Sterne-Liste - wofür es Sterne gab (und wofür sie ausgegeben wurden); Erschummeltes zurücknehmen */
  function karteSterneListe() {
    const box = el("div", {}, hilfe("Lädt …"));
    const kopf = el("p", { class: "eh-hilfe" });
    let nurVerdient = false;
    let stand = null;
    const zeit = (z) => `${z.slice(8, 10)}.${z.slice(5, 7)}. ${z.slice(11, 16)}`;
    function zeichne() {
      if (!stand) return;
      kopf.textContent = `Auf dem Konto: ${stand.sterne} ⭐ · insgesamt verdient: ${stand.verdient} (Level ${stand.level})`;
      const liste = stand.eintraege.filter((e) => !nurVerdient || e.anzahl > 0);
      if (!liste.length) { box.replaceChildren(hilfe("Noch keine Sterne in den letzten 60 Tagen.")); return; }
      const tage = [];
      for (const e of liste) {
        const tag = e.zeit.slice(0, 10);
        if (!tage.length || tage[tage.length - 1].tag !== tag) tage.push({ tag, eintraege: [] });
        tage[tage.length - 1].eintraege.push(e);
      }
      box.replaceChildren(...kurzliste(tage.map((t) => el("div", { class: "eh-sterne-tag" },
        el("h4", { text: new Date(t.tag + "T12:00").toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" }) }),
        ...t.eintraege.map((e) => el("div", { class: "eh-eintrag eh-stern" + (e.zurueck ? " zurueck" : "") + (e.anzahl < 0 ? " aus" : ""), "data-nr": String(e.nr) },
          el("b", { class: "eh-stern-n", text: e.anzahl > 0 ? `+${e.anzahl} ⭐` : `${e.anzahl} ⭐` }),
          el("div", { class: "eh-app-name" }, el("span", { text: e.grund || "Sterne" }),
            el("small", { text: e.zeit.slice(11, 16) + " Uhr" + (e.zurueck ? ` · zurückgenommen am ${zeit(e.zurueck)}` : e.anzahl < 0 ? " · ausgegeben" : "") }),
          e.anzahl > 0 && !e.zurueck ? knopf("Zurücknehmen", async () => {
            if (!confirm(`${e.anzahl} ${e.anzahl === 1 ? "Stern" : "Sterne"} für „${e.grund}“ zurücknehmen?\n\nDer Kontostand sinkt (nie unter 0), ` +
                         "Level und Sternentage zählen sie nicht mehr. Am Fernseher erscheint ein kurzer Hinweis.")) return;
            stand = await sende("/api/eltern/sterne-zuruecknehmen", { nr: e.nr });
            zeichne();
          }, "gefahr leise", "Zurückgenommen ✔") : null))))), 4));
    }
    hole("/api/eltern/sterne").then((x) => { stand = x; zeichne(); }).catch((f) => box.replaceChildren(hilfe("⚠️ " + f.message)));
    return karte("📜 Sterne-Liste",
      hilfe("Wofür es in den letzten 60 Tagen Sterne gab – und wofür sie ausgegeben wurden. Wurde etwas erschummelt (z. B. Liste abgehakt, " +
            "aber nicht gemacht), nehmt die Sterne hier zurück."),
      kopf,
      el("label", { class: "eh-zeile" }, el("span", { text: "Nur verdiente Sterne zeigen" }),
        el("span", { class: "eh-rechts" }, schalter(nurVerdient, (an) => { nurVerdient = an; zeichne(); }))),
      box);
  }

  /* 8.0.66: eigene Ausmalbilder für „Malen“ am Fernseher */
  function karteAusmalbilder() {
    const box = el("div", { class: "eh-hg-galerie" });
    const laden = () => hole("/api/ausmalbilder").then(({ bilder }) => {
      box.replaceChildren(...(bilder.length ? bilder.map((b, n) => el("figure", { class: "eh-hg eh-ausmal" },
        el("img", { src: b.url, alt: `Ausmalbild ${n + 1}`, loading: "lazy" }),
        el("figcaption", {}, el("span", { text: b.eigen ? `Ausmalbild ${n + 1}` : `Ausmalbild ${n + 1} (mitgeliefert)` }),
          b.eigen ? knopf("Löschen", async () => {
            if (!confirm(`Ausmalbild ${n + 1} löschen?`)) return;
            await sende("/api/eltern/ausmalbild-loeschen", { datei: b.name });
            await laden();
          }, "gefahr leise", "Gelöscht ✔") : null)))
        : [hilfe("Noch keine Ausmalbilder.")]));
    }).catch((e) => box.replaceChildren(hilfe("⚠️ " + e.message)));
    laden();
    const datei = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", multiple: true, class: "eh-datei" });
    datei.addEventListener("change", async () => {
      const dateien = [...(datei.files || [])];
      let fertig = 0;
      for (const f of dateien) {
        if (f.size > 6 * 1024 * 1024) { zeige(`${f.name}: zu groß (höchstens 6 MB).`, true); continue; }
        const daten = await new Promise((ok) => { const l = new FileReader(); l.onload = () => ok(l.result); l.readAsDataURL(f); });
        try { await sende("/api/eltern/ausmalbild", { daten }); fertig++; } catch (e) { zeige(`${f.name}: ${fehlerText(e)}`, true); }
      }
      datei.value = "";
      if (fertig) zeige(fertig === 1 ? "Ausmalbild hochgeladen ✔" : `${fertig} Ausmalbilder hochgeladen ✔`);
      await laden();
    });
    return karte("🖍️ Ausmalbilder",
      hilfe("Eigene Bilder zum Ausmalen am Fernseher (Spielzimmer → Malen). Am besten schwarze Linien auf weißem Grund, geschlossene Flächen, " +
            "PNG oder JPEG, etwa 1600 × 1200 Pixel, höchstens 6 MB. Das Weiß wird durchsichtig; die Linien bleiben beim Malen immer obendrauf, " +
            "„Füllen“ hält an den Linien an. Mehrere Bilder auf einmal gehen auch."),
      el("div", { class: "eh-feld" }, el("span", { text: "Bilder hochladen" }), datei),
      box);
  }

  /* 8.0.104: eigene Level für „Franzi hüpft“ als Farbkarte - Prüfung zeigt Fehler und Hinweise sofort
     8.0.126: Level-Editor (malen statt Farbkarte), Liste mit Vorschau, Kopieren, Reihenfolge, an/aus */
  function karteHuepfenLevel() {
    const box = el("div", { class: "eh-liste" });
    const editorOeffnen = async (l) => {
      const { levelEditor } = await import("./eltern-level-editor.js");
      try {
        const level = l ? await hole("/api/eltern/huepfen-level-editor?datei=" + encodeURIComponent(l.datei)) : null;
        const eigene = (await hole("/api/eltern/huepfen-level")).level;   /* 8.0.128: Ziele für Ausgänge und „weiter“ */
        const levelZiele = [...EINGEBAUTE_LEVEL.map((n, i) => ["eingebaut-" + i, n]), ...eigene.map((x) => [x.datei, "🎨 " + x.name])];
        await levelEditor({ hole, sende, zeige, fehlerText, testen: levelTesten, levelZiele }, level, laden);
      } catch (e) { zeige(fehlerText(e), true); }
    };
    const laden = () => Promise.all([hole("/api/eltern/huepfen-level"), hole("/api/eltern/huepfen-kacheln"), import("./eltern-level-editor.js")])
      .then(([{ level, kind_darf }, { farben, kacheln }, { levelVorschau }]) => {
        kindSchalter.checked = Boolean(kind_darf);
        box.replaceChildren(...(level.length ? level.map((l, i) => el("div", { class: "eh-eintrag spalte eh-hl-eintrag" + (l.aus ? " aus" : "") },
          el("div", { class: "eh-hl-vorschau", title: "Bearbeiten", onclick: () => editorOeffnen(l) }, levelVorschau(l.vorschau, farben, kacheln)),
          el("div", { class: "eh-reihe eng" },
            el("span", { class: "eh-breit", text: `${i + 1}. ${l.kind ? "🧒 " : ""}${l.name} · ${l.breite} Felder` + (l.kind ? " · vom Kind gebaut" : "") + (l.fehler.length ? " · ⚠ noch nicht am Fernseher" : l.aus ? " · ausgeblendet" : "") }),
            knopf("✏️ Bearbeiten", () => editorOeffnen(l), "", ""),
            l.karte ? knopf("▶ Testen", () => { levelTesten(l); return Promise.resolve(); }, "leise", "") : null),
          el("div", { class: "eh-reihe eng" },
            knopf("▲", async () => { await sende("/api/eltern/huepfen-level-verschieben", { datei: l.datei, richtung: -1 }); await laden(); }, "leise", ""),
            knopf("▼", async () => { await sende("/api/eltern/huepfen-level-verschieben", { datei: l.datei, richtung: 1 }); await laden(); }, "leise", ""),
            knopf("⧉ Kopieren", async () => { await sende("/api/eltern/huepfen-level-kopieren", { datei: l.datei }); await laden(); }, "leise", "Kopiert ✔"),
            knopf(l.aus ? "👁 Einblenden" : "🙈 Ausblenden", async () => { await sende("/api/eltern/huepfen-level-aktiv", { datei: l.datei, an: l.aus }); await laden(); }, "leise", "Gespeichert ✔"),
            knopf("Löschen", async () => {
              if (!confirm(`Level „${l.name}“ löschen?`)) return;
              await sende("/api/eltern/huepfen-level-loeschen", { datei: l.datei });
              await laden();
            }, "gefahr leise", "Gelöscht ✔")),
          ...[...l.fehler.map((t) => "⚠ " + t), ...l.hinweise.map((t) => "💡 " + t)].map((t) => el("p", { class: "eh-hilfe", text: t }))))
          : [hilfe("Noch keine eigenen Level.")]));
      }).catch((e) => box.replaceChildren(hilfe("⚠️ " + e.message)));
    /* 8.0.138: das Kind baut am Fernseher eigene Level (Menü von „Franzi hüpft“ → 🛠 Level bauen) */
    const kindSchalter = schalter(true, async (an, c) => {
      try { await sende("/api/eltern/huepfen-kind-bauen", { darf: an }); zeige(an ? "Das Kind darf jetzt am Fernseher Level bauen ✔" : "Level bauen am Fernseher ist aus ✔"); }
      catch (e) { c.checked = !an; zeige(fehlerText(e), true); }
    });
    laden();
    const name = el("input", { type: "text", class: "eh-breit", placeholder: "Name des Levels (z. B. Gruselwald)", maxlength: 40 });
    const datei = el("input", { type: "file", accept: "image/png", class: "eh-datei" });
    datei.addEventListener("change", async () => {
      const f = datei.files?.[0];
      if (!f) return;
      if (f.size > 512 * 1024) { zeige("Die Farbkarte ist zu groß (höchstens 512 KB).", true); datei.value = ""; return; }
      const daten = await new Promise((ok) => { const l = new FileReader(); l.onload = () => ok(l.result); l.readAsDataURL(f); });
      try {
        const r = await sende("/api/eltern/huepfen-level", { name: name.value.trim() || f.name.replace(/\.png$/i, ""), daten });
        zeige("Level übernommen ✔" + (r.hinweise?.length ? " – Hinweise: " + r.hinweise.join(" ") : ""));
        name.value = "";
      } catch (e) { zeige(fehlerText(e), true); }
      datei.value = "";
      await laden();
    });
    /* 8.0.120: Testen ohne eigenes Level - das ganze Spiel mit allen Welten wie am Fernseher */
    const allesTesten = el("button", { type: "button", class: "eh-knopf eh-hl-test", text: "▶ Spiel hier testen (alle Welten)" });
    allesTesten.addEventListener("click", () => levelTesten(null));
    const neuKnopf = el("button", { type: "button", class: "eh-knopf eh-hl-neu", text: "＋ Neues Level malen", onclick: () => editorOeffnen(null) });
    return karte("🦘 Franzi hüpft – eigene Level", el("div", { class: "eh-reihe eng" }, neuKnopf, allesTesten),
      hilfe("Am einfachsten malst du ein Level im Level-Editor (am besten am PC: Maus, Strg+Z, Zoom). Alternativ: Ein Level ist eine kleine Farbkarte (PNG, genau 12 Pixel hoch, 1 Pixel = 1 Feld): Schwarz Boden, Braun Plattform, Grau Stein, " +
            "Rot Stacheln, Blau Wasser, Gelb Stern, Grün Start, Magenta Ziel, Orange Schnecke, Türkis Fähnchen, Weiß Luft – " +
            "dazu Eis, Steg, Sprungfeder, Bröckelblock, fahrende Plattform, Herz, Flügel (Doppelsprung), Schlüssel und Tür, Münze, Biene und Frosch (Farben in der Anleitung). " +
            "Die Prüfung meldet Fehler sofort. Mit „▶ Testen“ spielst du ein Level hier am Handy durch (◀ ▶ laufen/anhalten, ⤒ springen; Handy am besten quer halten). Anleitung und Vorlage: Level-Anleitung."),
      el("p", {}, el("a", { href: "/level-anleitung.html", target: "_blank", text: "📖 Level-Anleitung mit Vorlage" })),
      el("label", { class: "eh-reihe eng eh-hl-kind" }, kindSchalter, el("span", { class: "eh-breit", text: "🧒 Kind darf am Fernseher Level bauen (Franzi hüpft → 🛠 Level bauen, höchstens 12 eigene). Seine Level stehen hier mit 🧒 – du kannst sie wie jedes Level bearbeiten, ausblenden oder löschen." })),
      box,
      el("details", { class: "eh-hl-import" }, el("summary", { text: "Farbkarte (PNG) hochladen" }),
        el("div", { class: "eh-feld" }, el("span", { text: "Name" }), name),
        el("div", { class: "eh-feld" }, el("span", { text: "Farbkarte (PNG)" }), datei)));
  }

  /* 8.0.118: Kachel-Baukasten - alle Farben auf einen Blick (eingebaut + eigene), eigene Kacheln mit Bild, Farbe und Art */
  function karteHuepfenKacheln() {
    const box = el("div", { class: "eh-liste" }), eingebaut = el("div", { class: "eh-hk-tabelle" });
    let arten = [];
    const artWahl = (wert) => el("select", { class: "eh-breit" }, ...arten.map(([a, , t]) => el("option", { value: a, text: t, selected: a === wert })));
    const leseBild = (f) => new Promise((ok) => { const l = new FileReader(); l.onload = () => ok(l.result); l.readAsDataURL(f); });
    const laden = () => hole("/api/eltern/huepfen-kacheln").then((r) => {
      arten = r.arten;
      eingebaut.replaceChildren(...r.farben.map(([hex, zeichen, name, wofuer]) => el("div", { class: "eh-hk-zeile" },
        el("span", { class: "eh-hk-farbe", style: `background:${hex}` }), el("code", { text: hex }), el("span", { text: `${name}: ${wofuer}` }))));
      box.replaceChildren(...(r.kacheln.length ? r.kacheln.map((k) => {
        const name = el("input", { type: "text", value: k.name, maxlength: 30, class: "eh-breit", "aria-label": "Name" });
        const farbe = el("input", { type: "color", value: k.farbe, "aria-label": "Farbe in der Farbkarte" });
        const art = artWahl(k.art);
        const datei = el("input", { type: "file", accept: "image/png", class: "eh-datei" });
        const bild = el("img", { class: "eh-hk-bild", alt: "", src: `/api/huepfen/kachel?id=${k.id}&v=${k.stand || 0}` });
        return el("div", { class: "eh-eintrag spalte" },
          el("div", { class: "eh-reihe eng" }, bild, el("span", { class: "eh-hk-farbe gross", style: `background:${k.farbe}` }), el("code", { text: k.farbe }), name),
          el("div", { class: "eh-reihe eng" }, farbe, art),
          el("div", { class: "eh-reihe eng" }, el("small", { text: "Neues Bild:" }), datei,
            knopf("Speichern", async () => {
              const f = datei.files?.[0];
              await sende("/api/eltern/huepfen-kachel", { id: k.id, name: name.value, farbe: farbe.value, art: art.value, daten: f ? await leseBild(f) : "" });
              await laden();
            }, "", "Gespeichert ✔"),
            knopf("Löschen", async () => {
              if (!confirm(`Kachel „${k.name}“ löschen? Level mit ihrer Farbe zeigen dann „unbekannte Farbe“.`)) return;
              await sende("/api/eltern/huepfen-kachel-loeschen", { id: k.id }); await laden();
            }, "gefahr leise", "Gelöscht ✔")));
      }) : [hilfe("Noch keine eigenen Kacheln.")]));
      neuArt.replaceChildren(...artWahl("boden").children);
    }).catch((e) => box.replaceChildren(hilfe("⚠️ " + fehlerText(e))));
    const neuName = el("input", { type: "text", class: "eh-breit", placeholder: "Name (z. B. Schräger Waldboden)", maxlength: 30 });
    const neuFarbe = el("input", { type: "color", value: "#c8506e", "aria-label": "Farbe in der Farbkarte" });
    const neuArt = el("select", { class: "eh-breit" });
    const neuDatei = el("input", { type: "file", accept: "image/png", class: "eh-datei" });
    const anlegen = knopf("Kachel anlegen", async () => {
      const f = neuDatei.files?.[0];
      if (!f) throw new Error("Bitte ein Bild (PNG) wählen.");
      if (f.size > 512 * 1024) throw new Error("Das Bild ist zu groß (höchstens 512 KB).");
      await sende("/api/eltern/huepfen-kachel", { name: neuName.value, farbe: neuFarbe.value, art: neuArt.value, daten: await leseBild(f) });
      neuName.value = ""; neuDatei.value = "";
      await laden();
    }, "", "Angelegt ✔");
    laden();
    return karte("🧱 Franzi hüpft – Kachel-Baukasten",
      hilfe("Eigene Kacheln selbst zeichnen: Bild hochladen (PNG, quadratisch, z. B. 32 × 32 oder 64 × 64, gern mit durchsichtigem Hintergrund), " +
            "eine eigene Farbe für die Farbkarte wählen und festlegen, was die Kachel kann – Hintergrund, Boden/Wand, Weg (nur von oben), Schräge, " +
            "Gefahr, Gegenstand (Stern, Münze, Herz, Schlüssel, Flügel …) oder Gegner (läuft, fliegt, hüpft). Gegner zeichnest du nach links schauend. " +
            "Die Farbe muss sich deutlich von den eingebauten Farben unterscheiden (Liste unten)."),
      el("div", { class: "eh-feld" }, el("span", { text: "Name" }), neuName),
      el("div", { class: "eh-feld" }, el("span", { text: "Farbe in der Farbkarte" }), neuFarbe),
      el("div", { class: "eh-feld" }, el("span", { text: "Was kann sie?" }), neuArt),
      el("div", { class: "eh-feld" }, el("span", { text: "Bild (PNG)" }), neuDatei),
      anlegen, box,
      el("details", { class: "eh-hk-details" }, el("summary", { text: "🎨 Eingebaute Farben (Vorgaben)" }), eingebaut));
  }

  /* 8.0.125: Kachel-Sets - ZIP hochladen (roh, große Pakete), Bilder den Rollen zuordnen, je Level ein Set */
  const EINGEBAUTE_LEVEL = ["🌳 Wiese", "🌲 Wald", "🪨 Höhle", "☁️ Wolken"];
  /* 8.0.129: Lied-Bastler - gespeicherte Lieder und Aufnahmen vom USB-Mikro (anhören, umbenennen, löschen) */
  function karteLiedBastler() {
    const box = el("div", { class: "eh-liste" });
    let spieler = null;
    const anhoeren = async (id) => {
      try {
        const a = await fetch("/api/eltern/lied-aufnahme?id=" + encodeURIComponent(id), { headers: anfrageKopf(false) });
        if (!a.ok) throw new Error("Aufnahme fehlt.");
        spieler?.pause(); spieler = new Audio(URL.createObjectURL(await a.blob())); spieler.play();
      } catch (e) { zeige(fehlerText(e), true); }
    };
    const laden = async () => {
      try {
        const st = await hole("/api/eltern/lieder");
        box.replaceChildren(
          el("h4", { class: "eh-hs-gruppe", text: `🎵 Lieder (${st.lieder.length})` }),
          ...(st.lieder.length ? st.lieder.slice().reverse().map((l) => el("div", { class: "eh-reihe eng eh-eintrag" },
            el("span", { class: "eh-breit", text: `${l.name} · Tempo ${l.tempo} · ${l.spuren.length} Spuren · ${String(l.zeit || "").slice(0, 10)}` }),
            knopf("Löschen", async () => { if (!confirm(`Lied „${l.name}“ löschen?`)) return; await sende("/api/eltern/lied-loeschen", { id: l.id }); await laden(); }, "gefahr leise", "Gelöscht ✔")))
            : [hilfe("Noch keine Lieder gespeichert.")]),
          el("h4", { class: "eh-hs-gruppe", text: `🎙 Aufnahmen (${st.aufnahmen.length})` }),
          ...(st.aufnahmen.length ? st.aufnahmen.slice().reverse().map((a) => {
            const name = el("input", { type: "text", class: "eh-breit", value: a.name, maxlength: 30, "aria-label": "Name der Aufnahme" });
            name.addEventListener("change", () => speichere("auf:" + a.id, () => sende("/api/eltern/lied-aufnahme-name", { id: a.id, name: name.value })));
            return el("div", { class: "eh-reihe eng eh-eintrag" }, name,
              knopf("▶", () => anhoeren(a.id), "leise", ""),
              knopf("Löschen", async () => { if (!confirm(`Aufnahme „${a.name}“ löschen?`)) return; await sende("/api/eltern/lied-aufnahme-loeschen", { id: a.id }); await laden(); }, "gefahr leise", "Gelöscht ✔"));
          }) : [hilfe("Noch keine Aufnahmen.")]),
          st.samples ? hilfe("✔ Der Ordner „Samples“ ist eingetragen – seine Klänge (Unterordner = Kategorie) stehen im Lied-Bastler zur Auswahl.")
            : el("p", { class: "eh-hilfe", text: "Tipp: Unter Gerät & Hilfe → Klänge einen Ordner „Samples“ eintragen (kurze mp3/ogg/wav, Unterordner = Kategorie wie Trommeln, Tiere, Stimmen) – dann gibt es mehr Klänge zur Auswahl." }));
      } catch (e) { box.replaceChildren(hilfe("⚠️ " + e.message)); }
    };
    laden();
    return karte("🎹 Lied-Bastler", hilfe("Am Fernseher baut euer Kind eigene Lieder aus Klängen: 4 Spuren × 16 Schritte, eingebaute Klänge, " +
      "eigene Aufnahmen (2 Sekunden über das USB-Mikro) und eure Samples. Aufnahmen bleiben auf dem Fernseher; die ältesten werden nach 40 ersetzt."), box);
  }

  /* 8.0.127: austauschbare Spielfigur - ZIP mit Posen (Bildstreifen oder Einzelbilder), Zuordnung, Größe, Auswahl */
  function karteHuepfenFiguren() {
    const box = el("div", { class: "eh-liste" }), kopfBox = el("div");
    let stand = { figuren: [], posen: [], aktiv: "", kind_waehlt: true };
    const bildUrl = (f, d) => `/api/huepfen/figur-bild?figur=${f.id}&datei=${d}`;
    const streifen = (f, d) => { const [b, h] = f.groessen?.[d] || [1, 1]; const n = h ? b / h : 1; return Number.isInteger(n) && n >= 2 && n <= 24 ? n : 1; };
    /* erstes Bild einer Pose (aus dem Streifen ausgeschnitten) */
    function posenBild(f, pose, hoehe = 48) {
      const c = el("canvas", { class: "eh-fig-bild", width: hoehe, height: hoehe });
      const v = f.posen?.[pose];
      if (!v) return el("span", { class: "eh-hs-leer", text: "–" });
      const img = new Image();
      img.onload = () => { const sb = img.naturalWidth / (v.dateien.length > 1 ? 1 : v.bilder), sh = img.naturalHeight, k = Math.min(hoehe / sb, hoehe / sh);
        const g = c.getContext("2d"); g.imageSmoothingEnabled = false; g.drawImage(img, 0, 0, sb, sh, (hoehe - sb * k) / 2, hoehe - sh * k, sb * k, sh * k); };
      img.src = bildUrl(f, v.dateien[0]);
      return c;
    }
    function posenEditor(f, ziel) {
      const gitter = el("div", { class: "eh-hs-gitter", hidden: true });
      const speichern = async (aenderung) => {
        try { Object.assign(f, (await sende("/api/eltern/huepfen-figur-aendern", { id: f.id, ...aenderung })).figur); zeige("Gespeichert ✔"); zeichneEditor(); }
        catch (e) { zeige(fehlerText(e), true); }
      };
      function gitterOeffnen(pose, dazu) {
        gitter.hidden = false;
        gitter.replaceChildren(el("p", { class: "eh-hilfe", text: dazu ? "Weiteres Bild für die Pose antippen:" : "Bild (oder Bildstreifen) für die Pose antippen:" }),
          ...Object.keys(f.dateien).map((d) => el("button", { type: "button", class: "eh-hs-wahl", title: f.dateien[d], onclick: () => {
            gitter.hidden = true;
            const alt = f.posen[pose];
            const neu = dazu && alt ? { dateien: [...alt.dateien, d], bilder: 1 } : { dateien: [d], bilder: streifen(f, d) };
            speichern({ posen: { ...f.posen, [pose]: neu } });
          } }, el("img", { class: "eh-hs-bild", alt: "", loading: "lazy", src: bildUrl(f, d) }))));
        gitter.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
      function zeichneEditor() {
        const groesse = el("input", { type: "range", min: 0.4, max: 3, step: 0.1, value: f.groesse || 1 });
        groesse.addEventListener("change", () => speichern({ groesse: Number(groesse.value) }));
        ziel.replaceChildren(
          zeile("Größe im Spiel", groesse),
          ...stand.posen.map(([pose, text]) => {
            const v = f.posen[pose];
            const bilder = el("input", { type: "number", min: 1, max: 24, value: v?.bilder || 1, class: "eh-zahl", title: "Bilder im Streifen", disabled: !v || v.dateien.length > 1 });
            bilder.addEventListener("change", () => speichern({ posen: { ...f.posen, [pose]: { ...v, bilder: Math.max(1, Math.min(24, Number(bilder.value) || 1)) } } }));
            return el("div", { class: "eh-reihe eng eh-hs-rolle" }, posenBild(f, pose, 40),
              el("span", { class: "eh-breit", text: text + (v ? ` · ${v.dateien.length > 1 ? v.dateien.length + " Einzelbilder" : v.bilder + " Bild(er) im Streifen"}` : "") }),
              v && v.dateien.length === 1 ? bilder : null,
              knopf("wählen", () => { gitterOeffnen(pose, false); return Promise.resolve(); }, "leise", ""),
              v ? knopf("＋", () => { gitterOeffnen(pose, true); return Promise.resolve(); }, "leise", "") : null,
              v && pose !== "stehen" ? knopf("✖", () => { const n = { ...f.posen }; delete n[pose]; return speichern({ posen: n }); }, "leise", "") : null);
          }),
          gitter);
      }
      zeichneEditor();
    }
    function zeichne() {
      kopfBox.replaceChildren(
        zeile("Im Spiel hüpft", auswahl([["", "🦘 Franzi (eingebaut)"], ...stand.figuren.map((f) => [f.id, f.name])], stand.aktiv, async (v) => {
          try { Object.assign(stand, await sende("/api/eltern/huepfen-figur-wahl", { aktiv: v })); zeige("Gespeichert ✔"); } catch (e) { zeige(fehlerText(e), true); }
        })),
        zeile("Kind darf im Spiel die Figur wechseln", schalter(stand.kind_waehlt, async (an) => {
          try { Object.assign(stand, await sende("/api/eltern/huepfen-figur-wahl", { kind_waehlt: an })); zeige("Gespeichert ✔"); } catch (e) { zeige(fehlerText(e), true); }
        })));
      box.replaceChildren(...(stand.figuren.length ? stand.figuren.map((f) => {
        const editor = el("div", { class: "eh-hs-editor", hidden: true });
        return el("div", { class: "eh-eintrag spalte" },
          el("div", { class: "eh-reihe eng" },
            el("div", { class: "eh-hs-vorschau" }, ...stand.posen.filter(([p]) => f.posen[p]).map(([p]) => posenBild(f, p))),
            el("span", { class: "eh-breit", text: `${f.name} · ${Object.keys(f.posen).length} von ${stand.posen.length} Posen` }),
            knopf("🧩 Posen", () => { editor.hidden = !editor.hidden; if (!editor.hidden) posenEditor(f, editor); return Promise.resolve(); }, "leise", ""),
            knopf("Löschen", async () => { if (!confirm(`Figur „${f.name}“ löschen?`)) return; await sende("/api/eltern/huepfen-figur-loeschen", { id: f.id }); await laden(); }, "gefahr leise", "Gelöscht ✔")),
          editor);
      }) : [hilfe("Noch keine eigene Figur – im Spiel hüpft Franzi.")]));
    }
    async function laden() {
      try { stand = await hole("/api/eltern/huepfen-figuren"); zeichne(); } catch (e) { box.replaceChildren(hilfe("⚠️ " + e.message)); }
    }
    const name = el("input", { type: "text", class: "eh-breit", placeholder: "Name (z. B. Ritterin)", maxlength: 30 });
    const datei = el("input", { type: "file", accept: ".zip,application/zip", class: "eh-datei" });
    const fortschritt = el("p", { class: "eh-hilfe" });
    datei.addEventListener("change", async () => {
      const f = datei.files?.[0];
      datei.value = "";
      if (!f) return;
      if (f.size > 60 * 1024 * 1024) { zeige("Das ZIP ist zu groß (höchstens 60 MB).", true); return; }
      fortschritt.textContent = `⏳ „${f.name}“ wird hochgeladen …`;
      try {
        const antwort = await fetch("/api/eltern/huepfen-figur?name=" + encodeURIComponent(name.value.trim() || f.name.replace(/\.zip$/i, "")), { method: "POST", body: f,
          headers: { ...anfrageKopf(false), "Content-Type": "application/zip" } });
        const d_ = await antwort.json();
        if (!antwort.ok) throw new Error(d_.fehler || "Hochladen ging nicht.");
        fortschritt.textContent = `✔ „${d_.figur.name}“: ${Object.keys(d_.figur.dateien).length} Bilder, erkannt: ${Object.keys(d_.figur.posen).join(", ")}.`;
        name.value = "";
        await laden();
      } catch (e) { fortschritt.textContent = ""; zeige(fehlerText(e), true); }
    });
    laden();
    return karte("🧸 Spielfigur", kopfBox,
      hilfe("Statt Franzi kann eine eigene Figur hüpfen. Zeichne sie selbst und lade ein ZIP mit PNG-Bildern hoch: " +
            "Posen Stehen, Laufen, Springen, Fallen, Jubeln. Bildstreifen (mehrere Bilder nebeneinander, z. B. Run.png) und Einzelbilder (run1.png, run2.png …) " +
            "werden an den Dateinamen erkannt (idle/stand, run/walk, jump, fall, win/happy) – danach kannst du jede Pose selbst zuordnen. Nur „Stehen“ ist Pflicht."),
      box,
      el("div", { class: "eh-feld" }, el("span", { text: "Name" }), name),
      el("div", { class: "eh-feld" }, el("span", { text: "Figur als ZIP" }), datei),
      fortschritt);
  }

  function karteHuepfenSets() {
    const box = el("div", { class: "eh-liste" }), zuordnung = el("div", { class: "eh-liste" });
    const setBild = (s, datei) => el("img", { class: "eh-hs-bild", alt: "", loading: "lazy", src: `/api/huepfen/set-bild?set=${s.id}&datei=${datei}` });
    let stand = { sets: [], rollen: [], level_info: {} }, eigeneLevel = [];
    function rollenEditor(s, ziel) {
      const gruppen = { kachel: "Spielfeld", deko: "Deko auf dem Boden", hinten: "Hintergrund" };
      const auswahlGitter = el("div", { class: "eh-hs-gitter", hidden: true });
      let offeneRolle = null;
      const speichern = async (rollen) => {
        try { const r = await sende("/api/eltern/huepfen-set-aendern", { id: s.id, rollen }); Object.assign(s, r.set); zeige("Gespeichert ✔"); zeichneEditor(); }
        catch (e) { zeige(fehlerText(e), true); }
      };
      function gitterOeffnen(rolle) {
        offeneRolle = rolle;
        auswahlGitter.hidden = false;
        auswahlGitter.replaceChildren(el("p", { class: "eh-hilfe", text: `Bild für „${stand.rollen.find((x) => x[0] === rolle)?.[1]}“ antippen:` }),
          ...Object.keys(s.dateien).map((d) => { const b = el("button", { type: "button", class: "eh-hs-wahl" + (s.rollen[rolle] === d ? " an" : ""), title: s.dateien[d] }, setBild(s, d));
            b.addEventListener("click", () => { auswahlGitter.hidden = true; speichern({ ...s.rollen, [offeneRolle]: d }); }); return b; }));
        auswahlGitter.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
      /* 8.0.139: je Rolle ein eigenes, selbst gezeichnetes Bild hochladen */
      function rollenUpload(rolle) {
        const f = el("input", { type: "file", accept: "image/png", hidden: true });
        f.addEventListener("change", async () => {
          const datei = f.files?.[0]; f.value = "";
          if (!datei) return;
          if (datei.size > 1024 * 1024) { zeige("Das Bild ist zu groß (höchstens 1 MB).", true); return; }
          const daten = await new Promise((ok) => { const l = new FileReader(); l.onload = () => ok(l.result); l.readAsDataURL(datei); });
          try { Object.assign(s, (await sende("/api/eltern/huepfen-set-rollenbild", { id: s.id, rolle, daten })).set); zeige("Bild übernommen ✔"); zeichneEditor(); }
          catch (e) { zeige(fehlerText(e), true); }
        });
        return el("label", { class: "eh-knopf leise eh-hs-upload" }, "⬆ Eigenes Bild", f);
      }
      function zeichneEditor() {
        const himmel = (i) => { const f = el("input", { type: "color", value: s.himmel[i] });
          f.addEventListener("change", async () => { const h = [...s.himmel]; h[i] = f.value;
            try { Object.assign(s, (await sende("/api/eltern/huepfen-set-aendern", { id: s.id, himmel: h })).set); zeige("Gespeichert ✔"); } catch (e) { zeige(fehlerText(e), true); } }); return f; };
        ziel.replaceChildren(
          zeile("Himmel oben / unten", himmel(0), himmel(1)),
          ...Object.entries(gruppen).flatMap(([g, titel]) => [el("h4", { class: "eh-hs-gruppe", text: titel }),
            ...stand.rollen.filter((x) => x[2] === g).map(([rolle, text]) => el("div", { class: "eh-reihe eng eh-hs-rolle" },
              s.rollen[rolle] ? setBild(s, s.rollen[rolle]) : el("span", { class: "eh-hs-leer", text: "–" }),
              el("span", { class: "eh-breit", text }),
              rollenUpload(rolle),
              Object.keys(s.dateien).length ? knopf("wählen", () => { gitterOeffnen(rolle); return Promise.resolve(); }, "leise", "") : null,
              s.rollen[rolle] ? knopf("✖", () => { const n = { ...s.rollen }; delete n[rolle]; return speichern(n); }, "leise", "") : null))]),
          auswahlGitter);
      }
      zeichneEditor();
    }
    function zeichne() {
      box.replaceChildren(...(stand.sets.length ? stand.sets.map((s) => {
        const editor = el("div", { class: "eh-hs-editor", hidden: true });
        const vorschau = el("div", { class: "eh-hs-vorschau" }, ...["gras", "erde", "block", "steg", "baum", "busch"].filter((r) => s.rollen[r]).map((r) => setBild(s, s.rollen[r])));
        return el("div", { class: "eh-eintrag spalte" },
          el("div", { class: "eh-reihe eng" }, vorschau,
            el("span", { class: "eh-breit", text: `${s.name} · ${Object.keys(s.dateien).length} Bilder · ${Object.keys(s.rollen).length} zugeordnet`  }),
            knopf("🧩 Zuordnen", () => { editor.hidden = !editor.hidden; if (!editor.hidden) rollenEditor(s, editor); return Promise.resolve(); }, "leise", ""),
            knopf("Löschen", async () => { if (!confirm(`Kachel-Set „${s.name}“ löschen?`)) return; await sende("/api/eltern/huepfen-set-loeschen", { id: s.id }); await laden(); }, "gefahr leise", "Gelöscht ✔")),
          editor);
      }) : [hilfe("Noch kein Kachel-Set. Leg eins an und lade deine eigenen Bilder hoch.")]));
      const setWahl = (schluessel) => {
        const aktuell = stand.level_info[schluessel]?.set || "";
        const w = auswahl([["", "ohne Set (Vorgaben)"], ...stand.sets.map((s) => [s.id, s.name])], aktuell, async (v) => {
          try { stand.level_info = (await sende("/api/eltern/huepfen-level-set", { level: schluessel, set: v })).level_info; zeige("Gespeichert ✔"); }
          catch (e) { zeige(fehlerText(e), true); }
        });
        return w;
      };
      zuordnung.replaceChildren(
        ...EINGEBAUTE_LEVEL.map((n, i) => zeile(n, setWahl("eingebaut-" + i))),
        ...eigeneLevel.map((l) => zeile("🎨 " + l.name, setWahl(l.datei, false))));
    }
    async function laden() {
      try {
        stand = await hole("/api/eltern/huepfen-sets");
        eigeneLevel = (await hole("/api/eltern/huepfen-level")).level.filter((l) => l.karte);
        zeichne();
      } catch (e) { box.replaceChildren(hilfe("⚠️ " + e.message)); }
    }
    const name = el("input", { type: "text", class: "eh-breit", placeholder: "Name der Welt (z. B. Frühling)", maxlength: 40 });
    const datei = el("input", { type: "file", accept: ".zip,application/zip", class: "eh-datei" });
    const fortschritt = el("p", { class: "eh-hilfe" });
    datei.addEventListener("change", async () => {
      const f = datei.files?.[0];
      datei.value = "";
      if (!f) return;
      if (f.size > 150 * 1024 * 1024) { zeige("Das ZIP ist zu groß (höchstens 150 MB).", true); return; }
      fortschritt.textContent = `⏳ „${f.name}“ wird hochgeladen und ausgepackt (${Math.round(f.size / 1024 / 1024)} MB) …`;
      try {
        const antwort = await fetch("/api/eltern/huepfen-set?name=" + encodeURIComponent(name.value.trim()), { method: "POST", body: f,
          headers: { ...anfrageKopf(false), "Content-Type": "application/zip" } });
        const d_ = await antwort.json();
        if (!antwort.ok) throw new Error(d_.fehler || "Hochladen ging nicht.");
        fortschritt.textContent = `✔ „${d_.set.name}“: ${Object.keys(d_.set.dateien).length} Bilder` +
          " – jetzt unter „🧩 Zuordnen“ die Bilder den Rollen zuordnen.";
        name.value = "";
        await laden();
      } catch (e) { fortschritt.textContent = ""; zeige(fehlerText(e), true); }
    });
    laden();
    /* 8.0.139: leeres Set - danach je Rolle ein eigenes Bild */
    const leerKnopf = knopf("＋ Neue Welt aus eigenen Bildern", async () => {
      const r = await sende("/api/eltern/huepfen-set-leer", { name: name.value.trim() });
      name.value = ""; await laden();
      zeige(`„${r.set.name}“ angelegt – unter „🧩 Zuordnen“ lädst du für jede Rolle dein Bild hoch.`);
    }, "", "Angelegt ✔");
    return karte("🗂️ Franzi hüpft – Kachel-Sets",
      hilfe("Ein Kachel-Set ist das Aussehen einer Welt (Frühling, Wolken, Höhle …) – aus deinen eigenen, selbst gezeichneten Bildern. " +
            "Leg eine neue Welt an und lade unter „🧩 Zuordnen“ für jede Rolle (Boden, Block, Steg, Baum, Hintergrund …) ein PNG hoch. " +
            "Hast du viele Bilder, geht auch ein ZIP mit allen PNGs auf einmal; danach tippst du je Rolle das passende Bild an. " +
            "Die Bilder bleiben auf dem Fernseher. Unten wählst du für jedes Level ein Set – Rollen ohne Bild zeichnet das Spiel selbst."),
      el("div", { class: "eh-feld" }, el("span", { text: "Name" }), name),
      el("div", { class: "eh-reihe eng" }, leerKnopf),
      el("details", { class: "eh-hl-import" }, el("summary", { text: "Viele Bilder auf einmal (ZIP mit PNGs)" }),
        el("div", { class: "eh-feld" }, el("span", { text: "ZIP-Datei" }), datei)),
      fortschritt, box,
      el("h4", { class: "eh-hs-gruppe", text: "Welches Set für welches Level?" }),
      hilfe("Ohne Set: Wiese und Wald nehmen die Texturen der Texturen-Seite, Höhle und Wolken zeichnen ihre eigene Welt (und nehmen nur deine hochgeladenen Bilder)."),
      zuordnung);
  }

  /* 8.0.105: ein Level am Handy/PC durchspielen - dasselbe Spiel wie am Fernseher, Steuerung per Tipp-Knöpfen oder Tastatur */
  async function levelTesten(l) {   /* 8.0.120: l = null spielt alle Welten */
    const { default: huepfen } = await import("./spiele/huepfen.js");
    const box = el("div", { class: "eh-spieltest-box" });
    const schicht = el("div", { class: "eh-spieltest", role: "dialog", "aria-label": "Level testen" }, box);
    let spiel = null;
    const taste = (t) => { if (!spiel?.taste(t) && (t === "Escape" || t === "Backspace")) zu(); };
    const tasten = (e) => {
      if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Enter", " ", "Escape"].includes(e.key)) { e.preventDefault(); taste(e.key); }
    };
    function zu() { spiel?.schliesse(); document.removeEventListener("keydown", tasten); schicht.remove(); }
    const tipp = (text, t, titel) => { const b = el("button", { type: "button", class: "eh-spieltest-knopf", text, title: titel });
      b.addEventListener("pointerdown", (e) => { e.preventDefault(); taste(t); }); return b; };
    schicht.append(el("div", { class: "eh-spieltest-leiste" },
      tipp("◀", "ArrowLeft", "nach links / anhalten"), tipp("▶", "ArrowRight", "nach rechts / anhalten"),
      tipp("⤒", "Enter", "springen / paddeln"), tipp("↑", "ArrowUp", "Leiter hoch (sonst springen)"), tipp("⤓", "ArrowDown", "Leiter runter / Portal schießen"), el("button", { type: "button", class: "eh-spieltest-knopf", text: "Ende", title: "Test beenden", onclick: () => zu() })));   /* 8.0.126: sofort zu (nicht erst ins Welt-Menü) */
    document.body.append(schicht);
    document.addEventListener("keydown", tasten);
    spiel = huepfen.oeffne(box, l ? { testLevel: { name: l.name, karte: l.karte, eigen: l.eigen || {} } } : { hole });
  }

  /* 6.9.42: eigene Hintergründe - hochladen oder aus einem FileBrowser-Ordner übernehmen, je Farbe wählen */
  function karteHintergruende() {
    const ds = d.design;
    ds.hintergruende = ds.hintergruende || {};
    const box = el("div");
    const neuLaden = async () => { d.hintergruende = (await hole("/api/eltern/daten")).hintergruende; zeichneBox(); };
    const bildName = (n) => `Bild ${d.hintergruende.indexOf(n) + 1}`;
    function zeichneBox() {
      const galerie = el("div", { class: "eh-hg-galerie" }, ...(d.hintergruende || []).map((n) => el("figure", { class: "eh-hg", "data-datei": n },
        el("img", { src: "/api/hintergrund?datei=" + n, alt: bildName(n), loading: "lazy" }),
        el("figcaption", {}, el("span", { text: bildName(n) }), knopf("Löschen", async () => {
          if (!confirm(`${bildName(n)} löschen?`)) return;
          await sende("/api/eltern/hintergrund-loeschen", { datei: n });
          for (const [k, v] of Object.entries(ds.hintergruende)) if (v === n) delete ds.hintergruende[k];
          await neuLaden();
        }, "gefahr leise", "Gelöscht ✔")))));
      const wahl = el("div", { class: "eh-liste eh-hg-wahl" }, ...ds.alle.filter((x) => ds.erlaubt.includes(x.id)).map((x) =>
        zeile(x.name, auswahl([["", "Gezeichnetes Motiv"], ...(d.hintergruende || []).map((n) => [n, bildName(n)])], ds.hintergruende[x.id] || "", (v) => {
          if (v) ds.hintergruende[x.id] = v; else delete ds.hintergruende[x.id];
          designSpeichern({ sofort: true });
        }))));
      box.replaceChildren(d.hintergruende?.length ? galerie : hilfe("Noch keine eigenen Bilder."),
                          d.hintergruende?.length ? el("h4", { text: "Welches Bild zu welcher Farbe?" }) : null,
                          d.hintergruende?.length ? wahl : null);
    }
    zeichneBox();
    const datei = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", class: "eh-datei" });
    datei.addEventListener("change", () => {
      const f = datei.files?.[0];
      if (!f) return;
      if (f.size > 6 * 1024 * 1024) { zeige("Das Bild ist zu groß (höchstens 6 MB).", true); datei.value = ""; return; }
      const leser = new FileReader();
      leser.onload = async () => {
        try { await sende("/api/eltern/hintergrund", { daten: leser.result }); zeige("Bild hochgeladen ✔"); await neuLaden(); }
        catch (e) { zeige(fehlerText(e), true); }
        datei.value = "";
      };
      leser.readAsDataURL(f);
    });
    /* aus einem FileBrowser-Ordner */
    const ordnerListe = el("div", { class: "eh-liste" });
    const ordnerLaden = () => {
      if (!ds.hintergrund_ordner) { ordnerListe.replaceChildren(); return Promise.resolve(); }
      return hole("/api/eltern/hintergrund-ordner").then((r) => ordnerListe.replaceChildren(...(r.bilder.length ? r.bilder.map((pfad) =>
        zeile(pfad, knopf("Übernehmen", async () => { await sende("/api/eltern/hintergrund-aus-ordner", { pfad }); await neuLaden(); }, "leise", "Übernommen ✔")))
        : [hilfe("Im Ordner sind keine Bilder (PNG, JPEG, WebP).")])))
        .catch((e) => ordnerListe.replaceChildren(hilfe("⚠️ " + e.message)));
    };
    ordnerLaden();
    return karte("🖼️ Eigene Hintergründe",
      hilfe("Eigene Bilder statt des gezeichneten Motivs – je Farbe wählbar. Am besten 1920 × 1080 Pixel (Querformat), höchstens 6 MB. " +
            "Das Kind wählt weiter seine Farbe unter „Gestalten“; zu der Farbe erscheint dann euer Bild."),
      el("div", { class: "eh-feld" }, el("span", { text: "Bild hochladen" }), datei),
      box,
      el("details", { class: "eh-mehr" }, el("summary", { text: "Aus einem FileBrowser-Ordner übernehmen" }),
        hilfe("Bilder aus dem Hintergrund-Ordner einzeln übernehmen – sie werden auf den Fernseher kopiert."),
        ordnerVerweis("Hintergrund-Ordner", ds.hintergrund_ordner), ordnerListe));
  }

  /* 8.0.42: jede Funktion per Knopf am Fernseher starten (zählt nie zur Zeit; STOP am Fernseher beendet den Test) */
  function karteTesten() {
    const t = (was, text) => knopf(text, () => sende("/api/eltern/test", { was }), "schnell", "Läuft am TV ✔");
    return karte("🧪 Am Fernseher testen",
      hilfe("Startet die Funktion sofort am Fernseher – zum Ausprobieren, ohne auf die Uhrzeit zu warten. Sonnenaufgänge laufen im " +
            "Schnelldurchlauf (1 Minute). Eine Taste am Fernseher beendet den Test."),
      el("h4", { text: "Morgens" }),
      el("div", { class: "eh-reihe" }, t("sonne-huegel", "🌄 Sonnenaufgang Hügel"), t("sonne-ostsee", "🌊 Sonnenaufgang Ostsee"), t("sonne-wald", "🌲 Sonnenaufgang Wald")),
      el("h4", { text: "Abends und Ruhe" }),
      el("div", { class: "eh-reihe" }, t("nacht", "🌙 Nachtruhe-Frage"), t("gute-nacht", "🎧 Gute Nacht"), t("schoner", "😴 Bildschirmschoner"), t("pause", "🤸 Bewegungspause")),
      el("h4", { text: "Franzi" }),
      el("div", { class: "eh-reihe" }, t("franzi-reise", "✈️ Franzi auf Reise schicken (Postkarte)")),   /* 8.0.51 */
      el("h4", { text: "Fernseher" }),
      el("div", { class: "eh-reihe" }, t("tv-an", "📺 TV an"), t("tv-aus", "📴 TV aus"), t("hinweis", "📣 Test-Hinweis"), t("startseite", "🏠 Zur Startseite")),
      karteLeistung());
  }

  /* 8.0.74: Leistung am Gerät messen (CPU je Chromium-Teil, Neuzeichnen der Seite) und Chromium-Schalter zum Gegenprüfen */
  function karteLeistung() {
    const box = el("div", { class: "eh-liste" });
    const zeigen = async () => {
      let m = [];
      try { m = (await hole("/api/eltern/leistung")).messungen || []; } catch (_) { /* leer */ }
      box.replaceChildren(...(m.length ? m.map((x) => {
        const cpu = x.cpu || {}, sp = x.seite || {};
        const summe = Object.values(cpu).reduce((a, b) => a + b, 0);
        return el("div", { class: "eh-eintrag spalte" },
          el("b", { text: `${(x.zeit || "").replace("T", " ").slice(0, 16)} · Chromium gesamt ${summe.toFixed(0)} % CPU` +
                          (x.barrierefreiheit_aus ? " · Barrierefreiheit aus" : "") }),
          el("small", { text: `Seite ${cpu.renderer ?? "–"} % · Grafik ${cpu.gpu ?? "–"} % · Browser ${cpu.browser ?? "–"} % · andere ${cpu.andere ?? "–"} %` }),
          el("small", { text: `In ${x.sekunden} s: ${sp.LayoutCount ?? "–"}× Layout, ${sp.RecalcStyleCount ?? "–"}× Stil, Skript ${sp.ScriptDuration ?? "–"} s · ` +
                              `Last ${(x.last || []).join(" / ") || "–"} · ${x.temperatur ?? "–"} °C` + (x.start_ms ? ` · Start ${x.start_ms} ms` : "") }),
          x.fehler ? el("small", { text: "⚠️ " + x.fehler }) : null,
          el("small", { class: "leise", text: x.adresse || "" }));
      }) : [hilfe("Noch keine Messung.")]));
    };
    const cr = Object.assign({ barrierefreiheit_aus: true, aufloesung: "720p" }, d.einstellungen.chromium || {});   /* 8.0.80/8.0.81 */
    zeigen();
    return karte("📈 Leistung am Fernseher",
      hilfe("Misst 30 Sekunden lang, wie viel Rechenzeit Chromium am Fernseher braucht – am besten auf der ruhenden Startseite. " +
            "Ziel: zusammen unter 10 %. Das Ergebnis erscheint hier nach etwa 35 Sekunden."),
      el("div", { class: "eh-reihe" },
        knopf("📈 Leistung 30 s messen", () => sende("/api/eltern/test", { was: "leistung" }).then(() => setTimeout(zeigen, 36000)), "schnell", "Misst … ✔"),
        knopf("Ergebnisse neu laden", () => zeigen(), "leise", "")),
      zeile("Chromium sparsam: Barrierefreiheit aus (Vorgabe seit 8.0.80)", schalter(cr.barrierefreiheit_aus, (an) => {
        d.einstellungen.chromium = { ...cr, barrierefreiheit_aus: an };
        cr.barrierefreiheit_aus = an;
        einstellung("chromium", d.einstellungen.chromium, { sofort: true });
      })),
      /* 8.0.81: Bildausgabe - 720p ist am Pi 3 deutlich flüssiger (2,25-mal weniger Pixel), der Fernseher skaliert hoch */
      zeile("Bild in 720p ausgeben (flüssiger, Vorgabe seit 8.0.81)", schalter(cr.aufloesung !== "1080p", (an) => {
        cr.aufloesung = an ? "720p" : "1080p";
        d.einstellungen.chromium = { ...cr };
        einstellung("chromium", d.einstellungen.chromium, { sofort: true });
      })),
      hilfe("Raspberry Pi OS schaltet in Chromium eine Hilfe für Bildschirmleser fest ein; sie steht im Verdacht, die Startseite " +
            "am Pi zu bremsen. Der Schalter hebt das für den Fernseher auf – Chromium startet dafür einmal neu (die Startseite ist " +
            "gleich wieder da). Vorher und nachher messen."),
      box);
  }

  /* 8.0.43: Franzi-Testumgebung - nur zum Ansehen (Stimmung, Farbe, Kleidung, Raum, Größe), nichts wird gespeichert */
  const FT_NAMEN = { froh: "froh", hallo: "winkt", jubel: "jubelt", staunen: "staunt", schlaf: "schläft", muede: "müde", verliebt: "verliebt",
                     frech: "frech", schwindelig: "schwindelig", grummelig: "grummelig", genervt: "genervt", traurig: "traurig" };
  const FT_RAEUME = [["raum-1", "Kinderzimmer"], ["raum-2", "Sonnenzimmer"], ["raum-3", "Proberaum"], ["raum-garten", "Garten"],
                     ["raum-kueche", "Küche"], ["raum-spiel", "Spielzimmer"]];
  /* 8.0.59: Raum-Kennung am TV -> Bild (wie RAUM_BILDER in franzi-raum.js), Stimmung -> Gesicht (wie GESICHT in franzi.js) */
  const FT_RAUM_BILD = { "raum-zimmer": "raum-1", "raum-hell": "raum-2", "raum-probe": "raum-3", "raum-garten": "raum-garten", "raum-kueche": "raum-kueche", "raum-spiel": "raum-spiel" };
  const FT_GESICHT = { froehlich: "froh", anhaenglich: "verliebt", muede: "muede", schlaefrig: "schlaf", vertraeumt: "schlaf", hungrig: "traurig",
                       schmutzig: "traurig", gelangweilt: "traurig", trotzig: "grummelig", genervt: "genervt", grummelig: "grummelig", stolz: "jubel",
                       neugierig: "froh", gestresst: "schwindelig", krank: "muede", aufgedreht: "frech", verschlafen: "muede", kuschelig: "verliebt", unterwegs: "froh" };
  function karteFranziTest() {
    const z = { stimmung: "froh", farbe: "grau", raum: "raum-1", groesse: "", nacht: false, kleidung: new Set(), zustand: "" };
    /* 8.0.113: Zustände aus Block 7 zum Ansehen (Schlafen, Wehwehchen, Bedürfnisse, Trick) */
    const ZUSTAENDE = [["", "normal"], ["schlaf", "schläft"], ["schnupfen", "Schnupfen 🤧"], ["bauchweh", "Bauchweh 🤢"], ["hunger", "Hunger (grrr…)"],
                       ["schmutz", "schmutzig"], ["muede", "müde (*gähn*)"], ["herzen", "rundum glücklich 💛"], ["trick", "zeigt einen Trick 🤸"]];
    const ZUSTAND_TEXT = { schnupfen: "🤧 Hatschi!", bauchweh: "🤢 Aua …", hunger: "🍽️ grrr…", muede: "*gähn*", herzen: "💛 💛 💛", trick: "🤸", schlaf: "z z Z" };
    const buehne = el("div", { class: "eh-ft-buehne" });
    const zeichne = () => {
      const sachen = {};
      for (const id of z.kleidung) { const k = FRANZI_KLEIDUNG[id]; if (k && k[0] !== "farbe" && k[0] !== "groesse") sachen[k[0]] = k[1]; }
      sachen.farbe = z.farbe;
      if (z.groesse) sachen.groesse = z.groesse;
      buehne.style.backgroundImage = `url("/bilder/raeume/${z.raum}.jpg")`;
      const gesicht = z.zustand === "schlaf" ? "schlaf" : ["schnupfen", "bauchweh", "muede"].includes(z.zustand) ? "muede" : z.zustand === "herzen" ? "verliebt" : z.stimmung;
      buehne.className = "eh-ft-buehne" + (z.nacht || z.zustand === "schlaf" ? " nacht" : "") + (z.zustand ? " eh-ft-" + z.zustand : "");
      buehne.replaceChildren(franziFigur(gesicht, "fz-figur eh-ft-figur", z.zustand === "schlaf" ? { farbe: z.farbe } : sachen),
                             z.zustand === "schmutz" ? el("div", { class: "eh-ft-flecken" }, el("i"), el("i"), el("i")) : null,
                             ZUSTAND_TEXT[z.zustand] ? el("div", { class: "eh-ft-blase", text: ZUSTAND_TEXT[z.zustand] }) : null);
    };
    const kleider = Object.keys(FRANZI_KLEIDUNG).filter((id) => !["farbe", "groesse"].includes(FRANZI_KLEIDUNG[id][0]));
    zeichne();
    /* 8.0.59: groß wie am Fernseher - Bühne über die ganze Breite, Vollbild per Knopf; „wie gerade am TV“ übernimmt den echten Stand */
    const gross = knopf("🖥️ Groß wie am Fernseher", () => (buehne.requestFullscreen ? buehne.requestFullscreen() : Promise.resolve()), "leise", "");
    const echt = knopf("📺 Wie Franzi gerade am Fernseher ist", () => hole("/api/eltern/franzi-jetzt").then((f) => {
      z.stimmung = FT_GESICHT[f.stimmung] || "froh"; z.farbe = f.farbe || "grau"; z.raum = FT_RAUM_BILD[f.raum] || z.raum; z.groesse = f.groesse || "";
      z.kleidung = new Set(f.kleidung || []); zeichne(); zeige(`Franzi ist gerade ${({ froehlich: "fröhlich", anhaenglich: "verschmust", muede: "müde", schlaefrig: "schläfrig", vertraeumt: "verträumt", hungrig: "hungrig", schmutzig: "schmutzig", gelangweilt: "gelangweilt", trotzig: "trotzig", genervt: "genervt", grummelig: "grummelig", stolz: "stolz", neugierig: "neugierig", gestresst: "gestresst", krank: "krank", aufgedreht: "aufgedreht", verschlafen: "verschlafen", kuschelig: "kuschelig", unterwegs: "auf Reise" })[f.stimmung] || f.stimmung}`);
    }), "leise", "");
    return karte("🐾 Franzi ansehen und testen",
      hilfe("So sieht Franzi am Fernseher aus. Hier könnt ihr alles durchprobieren – an der echten Franzi ändert sich nichts."),
      buehne, el("div", { class: "eh-reihe" }, gross, echt),
      zeile("Stimmung", auswahl(FRANZI_STIMMUNGEN.map((s) => [s, FT_NAMEN[s] || s]), z.stimmung, (v) => { z.stimmung = v; zeichne(); })),
      zeile("Farbe", auswahl(FRANZI_FARBEN_LISTE.map((f) => [f, f]), z.farbe, (v) => { z.farbe = v; zeichne(); })),
      zeile("Raum", auswahl(FT_RAEUME, z.raum, (v) => { z.raum = v; zeichne(); })),
      zeile("Größe", auswahl([["", "klein (Start)"], ["1", "gewachsen (ab Level 25)"]], z.groesse, (v) => { z.groesse = v; zeichne(); })),
      zeile("Nacht", schalter(false, (an) => { z.nacht = an; zeichne(); })),
      zeile("Zustand", auswahl(ZUSTAENDE, "", (v) => { z.zustand = v; zeichne(); })),
      el("h4", { text: "Kleidung" }),
      el("div", { class: "eh-chips" }, ...kleider.map((id) => {
        const b = el("button", { class: "eh-chip", type: "button", text: id.replace(/^kleid-/, "") });
        b.addEventListener("click", () => { z.kleidung.has(id) ? z.kleidung.delete(id) : z.kleidung.add(id); b.classList.toggle("an", z.kleidung.has(id)); zeichne(); });
        return b;
      })));
  }

  /* 8.0.65: Motivation - Franzis Tagesaufgaben, Schatztruhe der Woche, frühere Erinnerungen, Lern-Sticker */
  function karteMotivation() {
    const m = d.einstellungen.motivation = Object.assign({ aktiv: false, ziel: 20, belohnung_min: 30, belohnung_sterne: 0, belohnung_geschenk: false,
                                                           belohnung_text: "", serie_tage: 0, serie_sterne: 3, serie_min: 0 }, d.einstellungen.motivation || {});
    const speichernM = (opt) => einstellung("motivation", m, opt);
    return karte("⭐ Franzis Aufgaben & Schatztruhe",
      zeile("Einschalten", schalter(m.aktiv, (an) => { m.aktiv = an; speichernM({ sofort: true }); })),
      zeile("Schatztruhe: Ziel der Woche", zahl(m.ziel, 5, 200, (v, i) => { m.ziel = v; speichernM({ feld: i }); }), el("small", { text: "Punkte" })),
      /* 8.0.84: was in der Truhe steckt - frei kombinierbar */
      el("h4", { text: "🧰 In der Truhe" }),
      zeile("Bonuszeit", zahl(m.belohnung_min, 0, 240, (v, i) => { m.belohnung_min = v; speichernM({ feld: i }); }), el("small", { text: "min" })),
      zeile("Sterne", zahl(m.belohnung_sterne, 0, 50, (v, i) => { m.belohnung_sterne = v; speichernM({ feld: i }); }), el("small", { text: "⭐" })),
      d.franzi?.aktiv ? zeile("Überraschung für Franzi (ihr Wunsch, sonst etwas Neues aus dem Shop)",
        schalter(m.belohnung_geschenk, (an) => { m.belohnung_geschenk = an; speichernM({ sofort: true }); })) : null,
      el("div", { class: "eh-feld" }, el("span", { text: "Eigene Belohnung (z. B. „Eis essen mit Papa“, „Kinoabend“)" }),
        eingabe(m.belohnung_text, (v, i) => { m.belohnung_text = v; speichernM({ feld: i }); },
          { type: "text", maxlength: 60, placeholder: "leer = keine", class: "eh-breit" })),
      hilfe("Die eigene Belohnung steht am Fernseher in der Truhe; wenn sie aufgeht, bekommt ihr eine Telegram-Nachricht zum Einlösen."),
      el("h4", { text: "🔥 Serien-Belohnung" }),
      el("div", { class: "eh-feld" }, el("span", { text: "Alle … Tage am Stück alles geschafft" }),
        segment([[0, "aus"], [3, "3"], [5, "5"], [7, "7"], [14, "14"]], m.serie_tage, (w) => { m.serie_tage = w; speichernM({ sofort: true }); zeichne(); })),
      m.serie_tage ? zeile("dafür Sterne", zahl(m.serie_sterne, 0, 20, (v, i) => { m.serie_sterne = v; speichernM({ feld: i }); }), el("small", { text: "⭐" })) : null,
      m.serie_tage ? zeile("dafür Bonuszeit", zahl(m.serie_min, 0, 60, (v, i) => { m.serie_min = v; speichernM({ feld: i }); }), el("small", { text: "min" })) : null,
      hilfe("Jeden Tag stellt Franzi bis zu drei kleine Aufgaben – immer eine Lernrunde, dazu z. B. einen Lesetext, eine Mein-Tag-Liste, " +
            "den Ranzen packen oder Franzi versorgen. Erledigt wird automatisch, sobald es geschafft ist; jede Aufgabe gibt einen Stern, " +
            "alles geschafft verlängert die Serie 🔥. Den Ranzen bis 18 Uhr gepackt: ein Extra-Stern (Franzi erinnert um 17 Uhr, ans Lernen um 16 Uhr)."),
      hilfe("Schatztruhe der Woche: Lernrunde und Lesetext zählen je 2 Punkte, jede Aufgabe 1 Punkt. Ist das Ziel erreicht, geht die Truhe " +
            "am Sonntag (ab 9 Uhr) auf und bringt alles, was ihr oben „In der Truhe“ eingestellt habt. Lern-Sticker im Album zeigen, wie fleißig gelernt wurde (10, 50, 100 Runden, Tage am Stück …). " +
            "Am Fernseher: Mein Zimmer → „⭐ Franzis Aufgaben“."));
  }

  function karteDesign() {
    const ds = d.design;
    const speichernD = (opt) => designSpeichern(opt);
    const liste = el("div", { class: "eh-liste" }, ...ds.alle.map((x) => zeile(`${x.name}${x.hell ? " (hell)" : ""}`,
      schalter(ds.erlaubt.includes(x.id), (an, c) => {
        const neu = an ? [...ds.erlaubt, x.id] : ds.erlaubt.filter((y) => y !== x.id);
        if (!neu.length) { c.checked = true; zeige("Mindestens ein Design muss bleiben.", true); return; }
        ds.erlaubt = ds.alle.map((y) => y.id).filter((y) => neu.includes(y));
        speichernD({ sofort: true });
      }))));
    return karte("🎨 Themes der Startseite",
      hilfe("Am Fernseher wählt das Kind unter „Gestalten“ das Theme und bis zu 6 Lieblinge. Hier legt ihr fest, welche Themes es gibt. " +
            "Spiele, Player und der Elternbereich bleiben immer dunkel."),
      el("h4", { text: "Themes" }),
      liste,

      /* 8.0.41: ohne helle Farben gibt es keine Abend-Automatik mehr (Themes bleiben abends gleich) */

      el("h4", { text: "Animationen" }),
      segment([["aus", "Aus"], ["sparsam", "Sparsam"], ["hoch", "Hoch"]], ds.animation || "sparsam", (w) => { ds.animation = w; speichernD({ sofort: true }); }),
      hilfe("Sparsam (Vorgabe) schont den Pi 3: Deko und Franzi bewegen sich nur ab und zu, der Sternenhimmel zieht langsam. " +
            "Hoch = flüssig wie früher (für einen Pi 5). Aus = alles steht still. Spiele laufen immer flüssig. Gilt nach dem nächsten Neuladen der Startseite."));
  }

  function karteWetter() {
    const w = d.wetter;
    const speichernW = (opt) => einstellung("wetter", { aktiv: w.aktiv, ort: w.ort, kopf: w.kopf, draussen: w.draussen }, opt);
    const ortText = el("b", { text: w.ort ? w.ort.name : "noch keiner" });
    const treffer = el("div", { class: "eh-liste" });
    const such = el("input", { type: "search", placeholder: "Ort oder Postleitzahl", class: "eh-breit", maxlength: 60 });
    const suchen = async () => {
      const { orte } = await hole("/api/eltern/wetter/orte?q=" + encodeURIComponent(such.value.trim()));
      treffer.replaceChildren(...(orte.length ? orte.map((o) => {
        const k = el("button", { type: "button", class: "eh-knopf leise", text: `${o.name}${o.zusatz ? " – " + o.zusatz : ""}` });
        k.addEventListener("click", () => { w.ort = { name: o.name, lat: o.lat, lon: o.lon }; ortText.textContent = o.name; treffer.replaceChildren();
                                           speichernW({ sofort: true }); });
        return k;
      }) : [hilfe("Nichts gefunden.")]));
    };
    such.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); suchen().catch((f) => zeige(f.message, true)); } });
    const j = w.jetzt || {};
    return karte("🌤️ Wetter",
      hilfe("Vorhersage von Open-Meteo, ohne Konto und ohne Schlüssel, mit denselben Regen-Regeln wie im Familien Dashboard. " +
            "Der Fernseher fragt höchstens alle 30 Minuten nach, nur für den Ort, den ihr hier eintragt."),
      el("div", { class: "eh-feld" }, el("span", {}, "Ort: ", ortText)),
      el("div", { class: "eh-reihe eh-suche" }, such, knopf("Suchen", suchen, "", "")),
      treffer,
      zeile("Wetter einschalten", schalter(w.aktiv, (an, c) => {
        if (an && !w.ort) { c.checked = false; zeige("Bitte zuerst einen Ort suchen und antippen.", true); return; }
        w.aktiv = an; speichernW({ sofort: true }); })),
      zeile("Oben auf der Startseite zeigen", schalter(w.kopf, (an) => { w.kopf = an; speichernW({ sofort: true }); })),
      zeile("Draußen-Spiele vorschlagen, wenn es trocken ist", schalter(w.draussen, (an) => { w.draussen = an; speichernW({ sofort: true }); })),
      j.daten ? hilfe(`Jetzt: ${j.daten.symbol} ${j.daten.temp}° · ${j.daten.regen.text}`) : j.fehler ? hilfe(j.fehler) : null);
  }

  function karteSchule() {
    const sc = d.schule;
    const speichernS = (opt) => einstellung("schule", { aktiv: sc.aktiv, tv_hinweis: sc.tv_hinweis, telegram: sc.telegram,
                                                         morgen_check: sc.morgen_check, morgen_check_um: sc.morgen_check_um,
                                                         klang: sc.klang, klang_morgen: sc.klang_morgen }, opt);
    const st = sc.stand || {};
    return karte("🏫 Schule (Klassenkiste)",
      hilfe("Der Fernseher liest mit der Anmeldung des Kindes aus der Klassenkiste: heutige Stunden mit Ausfall und Vertretung, " +
            "Hausaufgaben, Termine und Klassennachrichten. Er hakt nichts ab und markiert nichts als gelesen – er liest nur."),
      sc.eingerichtet ? null : hilfe("⚠️ Zuerst unter „Apps & Kacheln“ die Kachel „Klassenkiste“ einrichten und am Fernseher einmal anmelden."),
      zeile("Schul-Seite einschalten", schalter(sc.aktiv, (an) => { sc.aktiv = an; speichernS({ sofort: true }); })),
      el("h4", { text: "Was ist neu? (alle 15 Minuten)" }),
      zeile("Hinweis am Fernseher", schalter(sc.tv_hinweis, (an) => { sc.tv_hinweis = an; speichernS({ sofort: true }); })),
      zeile("Klang", klangWahl(sc.klang, (k) => { sc.klang = k; speichernS({ sofort: true }); }, { art: "erinnerung" })),
      zeile("Telegram an die Eltern", schalter(sc.telegram, (an) => { sc.telegram = an; speichernS({ sofort: true }); })),
      hilfe("Gemeldet werden neue Hausaufgaben, neue Klassennachrichten und Stundenausfälle oder Vertretungen – jeweils einmal."),
      el("h4", { text: "Morgen-Check am Abend" }),
      zeile("Morgen-Check", schalter(sc.morgen_check, (an) => { sc.morgen_check = an; speichernS({ sofort: true }); })),
      zeile("Uhrzeit", uhr(sc.morgen_check_um, (v, i) => { sc.morgen_check_um = v; speichernS({ feld: i }); })),
      zeile("Klang", klangWahl(sc.klang_morgen, (k) => { sc.klang_morgen = k; speichernS({ sofort: true }); }, { art: "erinnerung" })),
      hilfe("Nur am Abend vor einem Schultag: erste Stunde und Hausaufgaben bis morgen."),
      st.stand ? hilfe(`Zuletzt ${st.zeit || ""}: ${st.stand.hausaufgaben.length} offene Hausaufgaben, ${st.stand.nachrichten.length} Nachrichten.` +
                       (st.stand.morgen?.satz ? " " + st.stand.morgen.satz : "") + (st.hinweis ? " (" + st.hinweis + ")" : "")) : st.fehler ? hilfe("⚠️ " + st.fehler) : null,
      sc.aktiv ? knopf("Jetzt abrufen", async () => { const r = await sende("/api/eltern/schule/abrufen", {});
        zeige(`✔ ${r.hausaufgaben} Hausaufgaben, ${r.nachrichten} Nachrichten, ${r.stunden} Stunden heute`); }, "leise", "") : null);
  }

  function karteKinderwelten() {
    const kw = d.kinderwelten;
    const speichernK = () => einstellung("kinderwelten", { ...kw }, { sofort: true });
    const TEIL_NAMEN = [["geschichten", "📖 Geschichten"], ["buecher", "📚 Bücher (frei lesbare, kapitelweise)"], ["news", "📰 News der Familienfabrik"],
                        ["draussen", "🌳 Spiele für draußen"], ["raetsel", "🧩 Rätsel des Tages"], ["spiele", "🎲 Abenteuer & Detektivfälle"]];   /* 8.0.52 */
    return karte("📖 Kinderwelten (Familienfabrik)",
      hilfe("Kachel „Geschichten & Rätsel“: Inhalte der Kinderwelten in großer Schrift zum Selberlesen – direkt von familienfabrik.at, " +
            "ohne Anmeldung, nur lesen. Die Kachel „Kinderwelten“ (die ganze App im Browser) bleibt daneben bestehen."),
      zeile("Geschichten & Rätsel einschalten", schalter(kw.aktiv, (an) => { kw.aktiv = an; speichernK(); })),
      ...TEIL_NAMEN.map(([id, name]) => zeile(name, schalter(kw[id], (an) => { kw[id] = an; speichernK(); }))));
  }

  function karteNews() {
    const feld = el("textarea", { rows: 4, class: "eh-breit", placeholder: "eine RSS-Adresse pro Zeile, z. B. https://…/feed" });
    feld.value = (d.news.feeds || []).join("\n");
    feld.addEventListener("change", () => {
      d.news.feeds = feld.value.split(/\s+/).filter(Boolean);
      einstellung("news", { feeds: d.news.feeds }, { feld, sofort: true });
    });
    return karte("📰 Kinder-News",
      hilfe("Tragt hier die RSS-Adressen ein, die ihr selbst ausgesucht habt (höchstens 10). Ohne Adresse gibt es keine Kachel. " +
            "Gezeigt werden Überschrift und kurzer Text, ohne Links und Bilder. Gespeichert wird, sobald ihr das Feld verlasst."),
      feld);
  }

  /* ================================================================ 6.2: Mein Tag */
  const MT_SYMBOLE = ["☀️", "🌙", "🎒", "🦷", "👕", "🛏️", "🥣", "🧹", "📚", "✏️", "🚿", "🧦", "🍎", "💧", "🐶", "🌻", "⭐", "📋"];
  const MT_TIMER = [[0, "kein Timer"], [30, "½ Minute"], [60, "1 Minute"], [90, "1½ Minuten"], [120, "2 Minuten"], [180, "3 Minuten"], [300, "5 Minuten"], [600, "10 Minuten"], [900, "15 Minuten"]];
  const MT_VORLAGEN = {
    morgen: { name: "Morgen", symbol: "☀️", zeit: "06:45", fertig: "07:30", tage: [0, 1, 2, 3, 4], wann: "schule",
              schritte: [["Anziehen", "👕"], ["Frühstücken", "🥣"], ["Zähne putzen", "🦷", 120], ["Ranzen packen", "🎒"]] },
    abend: { name: "Abend", symbol: "🌙", zeit: "19:00", fertig: "19:45", tage: [0, 1, 2, 3, 4, 5, 6], wann: "immer",
             schritte: [["Zimmer aufräumen", "🧹"], ["Duschen", "🚿"], ["Zähne putzen", "🦷", 120], ["Schlafanzug an", "🛏️"]] },
  };
  function meintagHeute() {
    const h = d.meintag_heute;
    if (!h?.aktiv || (!h.routinen.length && !h.aufgaben?.length && !h.ranzen && !h.lesen)) return null;
    const lesen = h.lesen ? el("div", { class: "eh-eintrag" },
      el("div", { class: "eh-app-name" }, el("b", { text: "📖 Vorlesen" }), el("small", { text: `${h.lesen.stempel} Stempel im Lesepass` })),
      el("small", { class: h.lesen.stempel_heute ? "eh-gut" : "", text: `heute ${Math.floor(h.lesen.heute_min)} / ${h.lesen.ziel_min} min` + (h.lesen.stempel_heute ? " ✔" : "") })) : null;
    const antwort = (nr, ja) => sende("/api/eltern/meintag-aufgabe", { nr, ja }).then(laden);
    const aufgaben = (h.aufgaben || []).map((a) => el("div", { class: "eh-eintrag" },
      el("div", { class: "eh-app-name" }, el("b", { text: `${a.symbol || "⭐"} ${a.text}` }),
        el("small", { text: { wartet: "sagt: erledigt – stimmt das?", ja: "bestätigt ✔", nein: "noch nicht ganz" }[a.stand] || "noch offen" })),
      a.stand === "wartet" ? el("span", { class: "eh-reihe eng" }, knopf("👍 Ja", () => antwort(a.nr, true), "haupt", "Sterne gutgeschrieben ✔"),
                                knopf("Nein", () => antwort(a.nr, false), "", "Gesendet ✔")) : null));
    const ranzen = h.ranzen ? el("div", { class: "eh-eintrag" },
      el("div", { class: "eh-app-name" }, el("b", { text: `🎒 Ranzen für ${h.ranzen.name || "morgen"}` }),
        el("small", { text: h.ranzen.sachen.filter((x) => !x.erledigt).map((x) => x.text).join(", ") || "alles eingepackt" })),
      el("small", { class: h.ranzen.erledigt === h.ranzen.sachen.length ? "eh-gut" : "", text: `${h.ranzen.erledigt} / ${h.ranzen.sachen.length}` })) : null;
    return karte(`📋 Mein Tag · ⭐ ${h.sterne}`, ...aufgaben, ranzen, lesen, ...h.routinen.map((r) => el("div", { class: "eh-eintrag" },
      el("div", { class: "eh-app-name" }, el("b", { text: `${r.symbol || "📋"} ${r.name}` }),
        el("small", { text: r.schritte.filter((s) => !s.erledigt).map((s) => s.text).join(", ") || "alles erledigt" })),
      el("small", { class: r.geschafft ? "eh-gut" : r.vorbei ? "eh-warn" : "",
                    text: r.geschafft ? `geschafft ${r.geschafft} ✔` : `${r.erledigt} / ${r.anzahl}` + (r.vorbei ? "" : ` · bis ${r.fertig}`) }))));
  }
  function karteMeinTag() {
    const m = d.meintag;
    const speichernM = (opt) => einstellung("meintag", m, opt);
    const box = el("div", { class: "eh-liste" });
    const symbolWahl = (wert, bei) => auswahl([["", "–"], ...MT_SYMBOLE.map((x) => [x, x])], wert || "", bei);
    const mtOffen = karteMeinTag.offen = karteMeinTag.offen || new Set();
    const zeichne = () => box.replaceChildren(...m.routinen.map((r, n) => {
      const schritte = el("div", { class: "eh-liste" }, ...r.schritte.map((s, i) => el("div", { class: "eh-eintrag spalte" },
        el("div", { class: "eh-reihe eng" },
          symbolWahl(s.symbol, (v) => { s.symbol = v; speichernM({ sofort: true }); }),
          eingabe(s.text, (v, f) => { s.text = v; if (v.trim()) speichernM({ feld: f }); }, { type: "text", maxlength: 60, placeholder: "z. B. Zähne putzen", class: "eh-breit" }),
          knopf("×", () => { if (r.schritte.length < 2) { zeige("Eine Liste braucht mindestens einen Schritt.", true); return Promise.resolve(); }
            r.schritte.splice(i, 1); zeichne(); speichernM({ sofort: true }); return Promise.resolve(); }, "rund", "")),
        zeile("Timer", auswahl(MT_TIMER.map(([w, t]) => [String(w), t]), String(s.timer || 0), (v) => {
          if (+v) s.timer = +v; else { delete s.timer; delete s.lied; } speichernM({ sofort: true }); zeichne(); })),
        /* 8.0.4: eigenes Lied je Timer-Schritt (Zähne putzen = Zahnputz-Lied, Aufräumen = Aufräum-Lied …) */
        s.timer ? zeile("Lied", liedWahl(s.lied, (k) => { if (k) s.lied = k; else delete s.lied; speichernM({ sofort: true }); },
          "🎵 Eigenes Lied (automatisch)")) : null)));
      /* 6.9.65: jede Liste als zuklappbare Karte - Kopf mit Name, Uhrzeit und Erinnerung */
      const auf = el("details", { class: "eh-mt-gruppe" }, el("summary", {},
        el("b", { text: `${r.symbol || "📋"} ${r.name || "Neue Liste"}` }),
        el("small", { text: ` · ${r.zeit}–${r.fertig} · ${r.schritte.length} Schritte${r.erinnern ? " · 🔔 erinnert" : ""}${r.oeffnen === false ? "" : " · 📺 öffnet"}` })));
      if (mtOffen.has(r.nr)) auf.open = true;
      auf.addEventListener("toggle", () => { if (auf.open) mtOffen.add(r.nr); else mtOffen.delete(r.nr); });
      auf.append(el("div", { class: "eh-eintrag spalte eh-meintag" },
        el("div", { class: "eh-reihe eng" },
          symbolWahl(r.symbol, (v) => { r.symbol = v; speichernM({ sofort: true }); }),
          eingabe(r.name, (v, f) => { r.name = v; if (v.trim()) speichernM({ feld: f }); }, { type: "text", maxlength: 30, placeholder: "Name, z. B. Morgen", class: "eh-breit fett" }),
          knopf("×", () => { if (!confirm(`Liste „${r.name}“ löschen?`)) return Promise.resolve();
            m.routinen.splice(n, 1); zeichne(); speichernM({ sofort: true }); return Promise.resolve(); }, "rund", "")),
        el("div", { class: "eh-reihe eng" }, el("span", { text: "ab" }), uhr(r.zeit, (v, f) => { r.zeit = v; speichernM({ feld: f }); }),
          el("span", { text: "fertig um" }), uhr(r.fertig, (v, f) => { r.fertig = v; speichernM({ feld: f }); })),
        tageWahl(r.tage, (tage) => { r.tage = tage; speichernM(); }),
        segment([["immer", "immer"], ["schule", "nicht in den Ferien"], ["ferien", "nur in den Ferien"]], r.wann || "immer",
          (w) => { r.wann = w; speichernM({ sofort: true }); }),
        zeile("Erinnern: zu Beginn und alle 10 Min., bis geschafft (sonst Nachricht an euch)",
          schalter(r.erinnern, (an) => { r.erinnern = an; speichernM({ sofort: true }); })),
        zeile("Schritt für Schritt (in dieser Reihenfolge abhaken)", schalter(r.reihenfolge !== false, (an) => {   /* 8.0.8 */
          if (an) delete r.reihenfolge; else r.reihenfolge = false; speichernM({ sofort: true }); })),
        zeile("Mein Tag am Fernseher von selbst öffnen", schalter(r.oeffnen !== false, (an) => {      /* 6.9.58 */
          if (an) delete r.oeffnen; else r.oeffnen = false; speichernM({ sofort: true }); })),
        zeile("Klang", klangWahl(r.klang, (k) => { if (k) r.klang = k; else delete r.klang; speichernM({ sofort: true }); }, { art: "timer" })),
        el("small", { class: "eh-hilfe", text: "Lieder: Jeder Timer-Schritt wählt sein eigenes Lied. Ohne Wahl spielt jeder Timer ein anderes (passend zum Schritt), „🔇 Ohne Lied“ = Timer ohne Musik." }),
        el("h4", { text: "Schritte" }), schritte,
        r.schritte.length < 12 ? knopf("+ Schritt", () => { r.schritte.push({ text: "", symbol: "" }); zeichne(); return Promise.resolve(); }, "leise", "") : null));
      return auf;
    }));
    zeichne();
    const neu = (art) => () => {
      const v = MT_VORLAGEN[art];
      const nr = Math.max(0, ...m.routinen.map((r) => r.nr)) + 1;
      mtOffen.add(nr);
      m.routinen.push({ nr, name: v.name, symbol: v.symbol, zeit: v.zeit, fertig: v.fertig, tage: [...v.tage], wann: v.wann, erinnern: true,
                        schritte: v.schritte.map(([text, symbol, timer]) => (timer ? { text, symbol, timer } : { text, symbol })) });
      zeichne(); speichernM({ sofort: true });
      return Promise.resolve();
    };
    const ausAberAngelegt = !m.aktiv && (m.routinen.length || m.aufgaben.length || m.ranzen.aktiv || m.lesen.aktiv);
    return karte("📋 Mein Tag",
      ausAberAngelegt ? el("div", { class: "eh-warnung", text: "⚠️ Listen sind angelegt, aber Mein Tag ist noch aus – am Fernseher erscheint nichts. Hier einschalten:" }) : null,
      zeile("Mein Tag einschalten", schalter(m.aktiv, (an, c) => {
        if (an && !m.routinen.length && !m.aufgaben.length && !m.ranzen.aktiv) { c.checked = false; zeige("Bitte zuerst eine Liste, eine Aufgabe oder den Ranzen-Check anlegen.", true); return; }
        m.aktiv = an; speichernM({ sofort: true }); })),
      hilfe("Listen für den Morgen, den Abend oder die Hausaufgaben. Am Fernseher hakt euer Kind die Schritte mit OK ab – ändern kann es nichts. " +
            "Schritte mit Timer (z. B. Zähne putzen, 2 Minuten) zeigen eine ablaufende Zeit-Scheibe mit Lied. Oben zeigt eine kleine Scheibe, " +
            "wie lange es noch bis „fertig um“ ist. Ist eine Liste geschafft, kommt eine Telegram-Meldung (Familie → Telegram, je Kontakt abschaltbar). " +
            "Jeden Tag beginnt die Liste neu. Den Stand seht ihr unter „Heute“."),
      box,
      m.routinen.length < 6 ? el("div", { class: "eh-reihe" }, knopf("+ Morgen-Liste", neu("morgen"), "leise", ""), knopf("+ Abend-Liste", neu("abend"), "leise", "")) : null);
  }
  /* 6.3: Ranzen-Check aus dem Stundenplan der Klassenkiste (nur lesen) */
  const kommaListe = (liste) => (liste || []).join(", ");
  const ausKomma = (text) => text.split(",").map((x) => x.trim()).filter(Boolean);
  function karteRanzen() {
    const m = d.meintag, r = m.ranzen;
    const speichernM = (opt) => einstellung("meintag", m, opt);
    const box = el("div", { class: "eh-liste" });
    const zeichne = () => box.replaceChildren(...r.faecher.map((f, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        eingabe(f.fach, (v, i) => { f.fach = v; if (v.trim()) speichernM({ feld: i }); }, { type: "text", maxlength: 40, placeholder: "Fach, z. B. Sport", class: "eh-breit fett", list: "eh-faecher" }),
        knopf("×", () => { r.faecher.splice(n, 1); zeichne(); speichernM({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      eingabe(kommaListe(f.sachen), (v, i) => { f.sachen = ausKomma(v); speichernM({ feld: i }); }, { type: "text", maxlength: 300, placeholder: "Sachen, mit Komma getrennt: Turnbeutel, Trinkflasche", class: "eh-breit" }))));
    zeichne();
    const faecher = d.meintag_faecher || [];
    return karte("🎒 Ranzen-Check",
      zeile("Ranzen-Check einschalten", schalter(r.aktiv, (an) => { r.aktiv = an; speichernM({ sofort: true }); })),
      el("div", { class: "eh-feld eh-ranzen-tage" }, el("span", { text: "Packen an diesen Tagen" }),            /* 8.0.13 */
        tageWahl(r.tage || [0, 1, 2, 3, 4, 5, 6], (tage) => { r.tage = tage; speichernM({ sofort: true }); })),
      hilfe("Aus dem Stundenplan der Klassenkiste (Inhalte → Schule muss an sein) entsteht für den nächsten Schultag eine Packliste: " +
            "was immer mit muss, dazu die Sachen der Fächer, die dran sind. Fällt eine Stunde aus, fehlt auch ihr Fach. Am Fernseher steht sie " +
            "in „Mein Tag“ unter „🎒 Ranzen“ und gilt bis zum Schultag. An Tagen ohne Haken (z. B. Samstag) erscheint kein Ranzen-Check."),
      el("div", { class: "eh-feld" }, el("span", { text: "Immer dabei" }),
        eingabe(kommaListe(r.immer), (v, i) => { r.immer = ausKomma(v); speichernM({ feld: i }); }, { type: "text", maxlength: 300, placeholder: "Federmäppchen, Hausaufgabenheft, Brotdose", class: "eh-breit" })),
      el("h4", { text: "Fach → Sachen" }), box,
      el("datalist", { id: "eh-faecher" }, ...faecher.map((f) => el("option", { value: f }))),
      faecher.length ? hilfe("Fächer im Stundenplan: " + faecher.join(", ")) : hilfe("Fächer werden vorgeschlagen, sobald die Schule-Seite den Stundenplan geholt hat."),
      r.faecher.length < 20 ? knopf("+ Fach", () => { r.faecher.push({ fach: "", sachen: [] }); zeichne(); return Promise.resolve(); }, "leise", "") : null);
  }
  /* 6.8.6: „Mama/Papa fragen“ bei gesperrten Seiten */
  function fragenHeute() {
    const offen = (d.fragen || []).filter((f) => f.stand === "offen");
    if (!offen.length) return null;
    const antwort = (nr, ja) => sende("/api/eltern/frage", { nr, ja }).then(laden);
    return karte("❓ Seite freigeben?", ...offen.map((f) => el("div", { class: "eh-eintrag" },
      el("div", { class: "eh-app-name" }, el("b", { text: f.host }), el("small", { text: `gefragt um ${f.zeit} Uhr` })),
      el("span", { class: "eh-reihe eng" }, knopf("✅ Erlauben", () => antwort(f.nr, true), "haupt", "Erlaubt ✔"),
        knopf("Nein", () => antwort(f.nr, false), "", "Abgelehnt ✔")))));
  }
  /* 8.0.47: Browser am Fernseher - nur Seiten von der Liste unten, alles andere: Mama/Papa fragen */
  function karteBrowser() {
    const b = d.einstellungen.browser = d.einstellungen.browser || { aktiv: false };
    return karte("🌐 Internet am Fernseher",
      zeile("Kachel „Internet“ zeigen", schalter(Boolean(b.aktiv), (an) => { b.aktiv = an; einstellung("browser", b, { sofort: true }); })),
      hilfe("Ab Werk aus. Euer Kind findet im Bereich Lernen die Kachel „Internet“: Kacheln mit allen Seiten, die ihr unten bei den eigenen " +
            "Seiten eintragt, und „Adresse eingeben“ mit einer Bildschirm-Tastatur. Eine Seite, die nicht auf der Liste steht, öffnet sich nicht – " +
            "euer Kind kann euch dann fragen (Telegram, wenn „Mama/Papa fragen“ an ist). Die Zeit zählt als Internet-Zeit."));
  }
  function karteFragen() {
    const fr = d.einstellungen.fragen = d.einstellungen.fragen || { aktiv: false };
    const tg = d.einstellungen.telegram || {};
    const bereit = tg.aktiv && (tg.chats || []).some((c) => c.eltern !== false);
    return karte("❓ Mama/Papa fragen",
      zeile("Bei gesperrten Seiten fragen lassen", schalter(fr.aktiv, (an) => { fr.aktiv = an; einstellung("fragen", fr, { sofort: true }); })),
      zeile("Um mehr Zeit bitten lassen", schalter(!!fr.zeit, (an) => { fr.zeit = an; einstellung("fragen", fr, { sofort: true }); })),   /* 8.0.35 */
      hilfe("Landet euer Kind auf einer Seite, die nicht auf der Liste steht, zeigt der Fernseher: „Drück ROT, dann fragen wir Mama oder Papa.“ " +
            "(Controller: Y, Tastatur: Suche-Taste.) Ihr bekommt per Telegram die Frage mit der Adresse und antwortet mit /erlauben 2 oder " +
            "/ablehnen 2 – oder hier unter „Heute“. Bei Ja kommt die Seite dauerhaft auf die Liste (unten bei den eigenen Seiten, dort auch wieder löschbar). " +
            "Dieselbe Seite fragt höchstens alle 10 Minuten. Solange keine Seite gesperrt ist, schalten ROT/GRÜN wie gewohnt den Ton."),
      hilfe("Um mehr Zeit bitten (ab Werk aus): Im Spielzimmer unter „📊 Mein Konto“ kann euer Kind mit OK um Extra-Zeit bitten. Ihr bekommt " +
            "die Bitte mit der Restzeit per Telegram und antwortet mit /zeit 15, /zeit 30, /zeit frei oder /keinezeit. Höchstens alle 30 Minuten, " +
            "dreimal am Tag."),
      bereit ? null : hilfe("⚠️ Dafür muss Telegram mit mindestens einem Eltern-Kontakt eingerichtet sein."));
  }
  /* 6.8.5: „Ich brauche Hilfe“ - Knopf am Fernseher, schickt sofort Telegram an die Eltern-Kontakte (ab Werk aus) */
  function karteHilfe() {
    const hi = d.einstellungen.hilfe = d.einstellungen.hilfe || { aktiv: false };
    const tg = d.einstellungen.telegram || {};
    const bereit = tg.aktiv && (tg.chats || []).some((c) => c.eltern !== false);
    return karte("🆘 Hilfe-Knopf am Fernseher",
      zeile("„Ich brauche Hilfe“ anzeigen", schalter(hi.aktiv, (an) => { hi.aktiv = an; einstellung("hilfe", hi, { sofort: true }); })),
      hilfe("Eine rote Kachel in „Mein Zimmer“. Drückt euer Kind dort OK, bekommen alle Eltern-Kontakte sofort eine Telegram-Nachricht " +
            "(höchstens alle 2 Minuten). Gedacht für Momente, in denen es allein zu Hause ist. Die Meldung lässt sich je Kontakt abschalten – " +
            "besser anlassen."),
      bereit ? null : hilfe("⚠️ Dafür muss Telegram eingerichtet sein und mindestens ein Kontakt „Eltern“ sein – sonst erscheint die Kachel nicht."));
  }
  /* 6.5: Lesen üben - Vorlese-Zeit mit dem USB-Mikro (nur Pegel, keine Aufnahme) */
  function karteLesen() {
    const m = d.meintag, le = m.lesen;
    const speichernM = (opt) => einstellung("meintag", m, opt);
    return karte("📖 Lesen üben",
      zeile("Lesen üben einschalten", schalter(le.aktiv, (an) => { le.aktiv = an; speichernM({ sofort: true }); })),
      zeile("Ziel am Tag", zahl(le.ziel_min, 2, 60, (v, i) => { le.ziel_min = v; speichernM({ feld: i }); }), el("small", { text: "min vorlesen" })),
      hilfe("Am Fernseher unter „Mein Tag → 📖 Lesen“: Euer Kind liest laut vor (z. B. ein Buch oder eine Geschichte aus „Geschichten & Rätsel“), " +
            "eine Scheibe zeigt, wie lange noch. Das USB-Mikro misst nur, ob gerade gesprochen wird – es wird nichts aufgenommen, gespeichert " +
            "oder erkannt. Ist das Ziel erreicht, gibt es einen Stempel im Lesepass und einen Stern. Ohne USB-Mikro geht es nicht."));
  }
  /* 6.4: Sterne, Level und Tausch gegen Spielzeit (ab Werk aus) */
  function karteSterne() {
    const m = d.meintag, t = m.tausch, h = d.meintag_heute || {};
    const speichernM = (opt) => einstellung("meintag", m, opt);
    return karte("🌟 Sterne & Franzi",
      h.aktiv ? el("div", { class: "eh-gross", text: `⭐ ${h.sterne} · Level ${h.level}` }) : null,
      hilfe("Sterne gibt es für jede bis „fertig um“ geschaffte Liste (2 – später abgehakt gibt es keine), den gepackten Ranzen (1) und bestätigte Aufgaben (wie eingestellt). " +
            "Alle 10 verdienten Sterne steigt Franzi ein Level. Level 2–4 bringen je ein Kleidungsstück (Mütze, Blau, Sonnenbrille), " +
            "ab Level 5 je einen neuen Raum – dafür braucht es außerdem genug Sternentage (Tage mit mindestens einem Stern: Raum 2 ab 4, Raum 3 ab 10). Alles andere gibt es im Sterne-Shop. Ist Franzi als Haustier aus, " +
            "zieht euer Kind die Sachen unter „Mein Tag → 🌟 Franzi“ an. Sonntags zeigt der Fernseher einen Wochenrückblick."),
      zeile("Sterne gegen Spielzeit tauschen", schalter(t.aktiv, (an) => { t.aktiv = an; speichernM({ sofort: true }); })),
      zeile("… auch gegen Bildschirmzeit (Filme, Musik)", schalter(t.bildschirm !== false, (an) => { t.bildschirm = an; speichernM({ sofort: true }); })),   /* 8.0.120 */
      zeile("Minuten je Stern", zahl(t.minuten, 1, 30, (v, i) => { t.minuten = v; speichernM({ feld: i }); }), el("small", { text: "min" })),
      zeile("höchstens am Tag", zahl(t.max_tag, 0, 240, (v, i) => { t.max_tag = v; speichernM({ feld: i }); }), el("small", { text: "min" })),
      hilfe("Getauschte Zeit kommt als Bonus zur Bildschirmzeit dazu. Beim Tauschen sinkt der Sterne-Stand, das Level bleibt."));
  }
  /* 6.9: Franzi als Haustier + Sterne-Shop */
  function karteFranzi() {
    const f = d.franzi;
    const speichernF = (opt) => einstellung("franzi", f, opt);
    return karte("🐾 Franzi als Haustier",
      hilfe("Franzi wohnt am Fernseher in ihrem Zimmer: füttern, waschen, streicheln, schlafen legen, mit ihr spielen. Ohne Pflege sind ihre " +
            "Werte nach etwa einem Tag leer (nachts langsamer), Fernsehzeit macht sie zusätzlich müde. Sie stirbt nie und nichts geht verloren. Mit der Zeit bekommt sie eine eigene Persönlichkeit. " +
            "Minispiele bei Franzi geben keine Sterne – Sterne gibt es in „Mein Tag“, ausgeben kann euer Kind sie im Sterne-Shop. " +
            "Wie viel Zeit bei Franzi zählt, stellt ihr unter „Apps & Kacheln“ ein (Kachel „Franzi“)."),
      hilfe("Neu (8.0.27): Franzi erlebt den Alltag mit. 😌 Ruhe sinkt bei viel Zocken und in vollen, lauten Zimmern (Discokugel, Trommel) " +
            "und steigt durch Lernen, Vorlesen, Bewegungspausen, Streicheln und ruhige Dinge (Aquarium, Pflanzen, Kuscheltiere). Geschaffte " +
            "Listen und Aufgaben machen sie stolz, Lernen neugierig, pünktliches Aufstehen wach – mit Satz und Tagebuch-Eintrag."),
      zeile("Franzi ist da", schalter(f.aktiv, (an) => { f.aktiv = an; speichernF({ sofort: true }); })),
      zeile("Abenteuerreise nach", zahl(f.abenteuer_tage, 1, 60, (v, i) => { f.abenteuer_tage = v; speichernF({ feld: i }); }), el("small", { text: "Tagen Pause" })),
      hilfe("War euer Kind so lange nicht bei Franzi, geht sie auf Abenteuerreise und schickt eine Postkarte. Beim nächsten Besuch kommt sie fröhlich zurück – ohne Vorwürfe."),
      zeile("Geburtstag eures Kindes", eingabe(f.geburtstag || "", (v, i) => { f.geburtstag = v.trim(); if (!v.trim() || /^\d{1,2}\.\d{1,2}\.?$/.test(v.trim())) speichernF({ feld: i }); },
                                              { type: "text", maxlength: 6, placeholder: "TT.MM.", class: "eh-zahl" })),
      hilfe("Freiwillig: Dann gratuliert Franzi an diesem Tag. Nur Tag und Monat, kein Jahr."));
  }
  /* 8.0.123: Lärm, während Franzi schläft - Schalter, Empfindlichkeit, Protokoll der letzten Nächte (nur Zahlen) */
  function karteFranziLaerm() {
    const f = d.franzi;
    const speichernF = (opt) => einstellung("franzi", f, opt);
    const liste = el("div", { class: "eh-liste" });
    const nachtName = (n) => new Date(n + "T12:00").toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" });
    hole("/api/eltern/franzi-laerm").then(({ naechte }) => {
      liste.replaceChildren(...(naechte.length ? naechte.slice(0, 14).map((n) => el("details", { class: "eh-mt-gruppe" },
        el("summary", {}, el("b", { text: `${nachtName(n.nacht)} → ${n.stoerungen.length ? `⚠️ ${n.stoerungen.length} Störung${n.stoerungen.length > 1 ? "en" : ""}` : "😴 ruhig"}` }),
          el("small", { text: ` · ${n.laut} laute von ${n.gemessen} Minuten` + (n.stoerungen.length ? ` · um ${n.stoerungen.join(", ")} Uhr` : "") })),
        el("div", { class: "eh-laerm-stunden" }, ...n.stunden.map((h) => el("div", { class: "eh-laerm-stunde", title: `${h.stunde} Uhr: ${h.laut} von ${h.gemessen} Minuten laut` },
          el("i", { style: `height:${Math.round(h.laut / Math.max(1, h.gemessen) * 100)}%` }), el("small", { text: h.stunde })))))) :
        [hilfe(f.laerm ? "Noch keine Nacht gemessen – das Protokoll füllt sich, sobald Franzi schläft." : "Noch nichts gemessen.")]));
    }).catch((e) => liste.replaceChildren(hilfe("⚠️ " + e.message)));
    return karte("🌙 Nachtruhe – Lärm, während Franzi schläft",
      hilfe("Während Franzi schläft, hört das USB-Mikro am Fernseher sparsam mit (5 Messwerte je Sekunde, nichts wird aufgenommen, nur Zahlen bleiben 30 Nächte). " +
            "Eine Störung ist es erst, wenn es mindestens 5 Minuten innerhalb von 15 Minuten laut ist – ein Krankenwagen, eine Tür oder Husten zählen nicht. " +
            "Jede Störung kostet Franzi Ruhe, ab 2 Störungen in einer Nacht bekommt sie Schnupfen (harmlos, Doktor-Spiel hilft). Am besten vorher unter Stimm-Spiele → Mikro testen einmessen."),
      zeile("Lärm-Wache", schalter(f.laerm === true, (an) => { f.laerm = an; speichernF({ sofort: true }); })),
      zeile("Empfindlichkeit", auswahl([["niedrig", "niedrig (nur sehr lange laut)"], ["mittel", "mittel"], ["hoch", "hoch (auch leiseres Reden)"]],
                                       f.laerm_stufe || "mittel", (v) => { f.laerm_stufe = v; speichernF({ sofort: true }); })),
      liste);
  }
  /* 8.0.8: Zeiten je Schritt aus dem Verlauf - je Tag und Liste, kurze Schritte (unter 60 % des Timers) markiert */
  function karteMeinTagZeiten(tage) {
    const v = d.meintag_verlauf || {};
    const tageListe = Object.keys(v).sort().reverse().slice(0, tage);
    const dauer = (sek) => (sek == null ? "–" : sek >= 60 ? `${Math.floor(sek / 60)}:${String(sek % 60).padStart(2, "0")}` : `${sek} s`);
    if (!tageListe.length) return karte("⏱️ Zeiten je Schritt", el("p", { class: "eh-hilfe", text: "Noch keine geschaffte Liste mit Zeiten – sie erscheinen hier nach dem ersten Abhaken." }));
    return karte("⏱️ Zeiten je Schritt",
      hilfe("Gemessen wird vom Öffnen der Liste am Fernseher (bzw. vom vorigen Schritt) bis zum Abhaken. ⚠️ = deutlich kürzer als der Timer des Schritts (z. B. nur 45 Sekunden Zähne geputzt bei 2 Minuten Timer)."),
      ...tageListe.flatMap((tag) => Object.values(v[tag]).map((b) => el("details", { class: "eh-mt-gruppe" },
        el("summary", {}, el("b", { text: `${new Date(tag).toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" })} · ${b.symbol || "📋"} ${b.name}` }),
          el("small", { text: ` · ${b.start}–${b.fertig} Uhr · ${dauer(b.dauer_s)}${b.puenktlich ? " · ⭐ pünktlich" : ""}` +
                              (b.schritte.some((s) => s.timer_s && (s.dauer_s || 0) < s.timer_s * 0.6) ? " · ⚠️" : "") })),
        el("div", { class: "eh-liste", style: "padding:0 14px 12px" }, ...b.schritte.map((s) => zeile(`${s.symbol || "•"} ${s.text}`,
          el("b", { text: dauer(s.dauer_s) + (s.timer_s && (s.dauer_s || 0) < s.timer_s * 0.6 ? " ⚠️" : "") }),
          s.timer_s ? el("small", { text: `Timer ${dauer(s.timer_s)}` }) : null)))))));
  }

  /* 6.9.66: Erst-dann - Spiele erst nach Lernen oder einer geschafften Mein-Tag-Liste */
  function karteErstDann() {
    const e = d.erst_dann = Object.assign({ aktiv: false, lernen_min: 15, liste: true }, d.erst_dann || {});
    const speichernE = (opt) => einstellung("erst_dann", e, opt);
    return karte("🎓 Erst-dann (Lernen vor Daddeln)",
      hilfe("Gesperrte Apps gehen erst, wenn euer Kind heute gelernt oder eine Liste in „Mein Tag“ geschafft hat. Ohne eigene Wahl sind das " +
            "die Spiele mit „Gaming-Zeit“; bei jeder App (Apps → App antippen) könnt ihr „📚 Erst nach dem Lernen“ ein- oder ausschalten – " +
            "z. B. auch Filme, YouTube oder Franzi. Lern-Apps gehen immer. Ab Werk aus."),
      zeile("Erst-dann einschalten", schalter(e.aktiv, (an) => { e.aktiv = an; speichernE({ sofort: true }); })),
      zeile("… nach so viel Lernen", auswahl([[0, "– nicht nötig –"], [5, "5 min"], [10, "10 min"], [15, "15 min"], [20, "20 min"], [30, "30 min"],
                                             [45, "45 min"], [60, "60 min"]].map(([w, t]) => [String(w), t]), String(e.lernen_min),
                                            (v) => { e.lernen_min = +v; speichernE({ sofort: true }); })),
      zeile("… oder nach einer geschafften Mein-Tag-Liste", schalter(e.liste, (an) => { e.liste = an; speichernE({ sofort: true }); })));
  }

  /* 6.9.61: Was Franzi auf der Startseite sagt */
  function karteSprueche() {
    const f = d.franzi;
    f.sprueche = Object.assign({ witze: false, ordnung: false, schule: false, eigene: [] }, f.sprueche || {});
    const sp = f.sprueche;
    const speichernF = (opt) => einstellung("franzi", f, opt);
    const ANLAESSE = [["immer", "immer"], ["morgens", "morgens"], ["abends", "abends"], ["schule", "vor Schultagen"],
                      ["wochenende", "am Wochenende"], ["geschafft", "wenn etwas geschafft ist"], ["witz", "als Witz"]];
    const liste = el("div", { class: "eh-liste" });
    const zeichne = () => liste.replaceChildren(...sp.eigene.map((e, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        eingabe(e.text, (v, i) => { e.text = v; if (v.trim()) speichernF({ feld: i }); }, { type: "text", maxlength: 120, placeholder: "z. B. Hast du heute schon getrunken?", class: "eh-breit" }),
        knopf("×", () => { sp.eigene.splice(n, 1); zeichne(); speichernF({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      zeile("Wann", auswahl(ANLAESSE, e.anlass || "immer", (v) => { e.anlass = v; speichernF({ sofort: true }); })))));
    zeichne();
    return karte("💬 Was Franzi sagt",
      hilfe("Alle paar Minuten sagt Franzi auf der Startseite etwas Passendes: zum Wetter, zur laufenden Routine, zu Aufgaben, " +
            "wenn etwas geschafft ist – oder tröstet, wenn es mal nicht geklappt hat. Hier schaltet ihr weitere Arten dazu und " +
            "schreibt eigene Sätze."),
      zeile("😄 Witze (die Witze-Kachel fällt dann weg)", schalter(sp.witze, (an) => { sp.witze = an; speichernF({ sofort: true }); })),
      zeile("🧹 Ordnungs-Tipps", schalter(sp.ordnung, (an) => { sp.ordnung = an; speichernF({ sofort: true }); })),
      zeile("🎒 Schule & Kleidung (abends vor Schultagen)", schalter(sp.schule, (an) => { sp.schule = an; speichernF({ sofort: true }); })),
      el("h4", { text: "Eigene Sätze" }), liste,
      sp.eigene.length < 40 ? knopf("+ Satz", () => { sp.eigene.push({ text: "", anlass: "immer" }); zeichne(); return Promise.resolve(); }, "leise", "") : null);
  }
  function karteShop() {
    const f = d.franzi;
    f.aus = f.aus || []; f.faktor = f.faktor || 100; f.preise = f.preise || {};
    const speichernF = (opt) => einstellung("franzi", f, opt);
    const ARTEN = [["spiel", "🎮 Spiele (bei Franzi)"], ["raum", "🏠 Räume"], ["kleidung", "👗 Kleidung"], ["spielzeug", "🧸 Spielzeug"], ["moebel", "🪴 Möbel"]];
    const preise = el("div", { class: "eh-liste" });
    for (const [art, titel] of ARTEN) {
      /* 6.9.59: je Art aufklappbar und als Raster (am PC mehrspaltig) statt einer endlosen Liste */
      const gruppe = el("div", { class: "eh-shop-raster" });
      const alle = d.franzi_katalog.filter((x) => x.art === art);
      const auf = el("details", { class: "eh-shop-gruppe" }, el("summary", { text: `${titel} (${alle.length})` }), gruppe);
      preise.append(auf);
      const preiseHaupt = preise;
      /* 8.0.44: jede Zeile = links Name (darunter Bedingung/Info), rechts die Knöpfe - nichts ragt mehr aus der Karte;
         Dinge mit besonderen Eigenschaften haben ℹ️ (zeigt, was sie tun) */
      const eintrag = (k, unten, ...rechts) => {
        const info = k.info ? el("small", { class: "eh-shop-info", hidden: true, text: "ℹ️ " + k.info }) : null;
        const infoKnopf = k.info ? el("button", { class: "eh-shop-i", type: "button", text: "ℹ️", title: "Was kann das?", "aria-label": `Was kann ${k.name}?` }) : null;
        infoKnopf?.addEventListener("click", () => { info.hidden = !info.hidden; infoKnopf.classList.toggle("an", !info.hidden); });
        return el("div", { class: "eh-shop-eintrag" },
          el("div", { class: "eh-shop-links" }, el("div", { class: "eh-shop-name" }, el("span", { text: `${k.symbol} ${k.name}` }), infoKnopf),
            unten ? el("small", { class: "eh-shop-unten", text: unten }) : null, info),
          el("div", { class: "eh-shop-rechts" }, ...rechts));
      };
      for (const k of alle) {
        const preise = gruppe;                              /* Einträge landen in der Gruppe */
        if (k.start) { preise.append(eintrag(k, "von Anfang an da")); continue; }
        const hat = (d.franzi_besitz || []).includes(k.id);
        /* 6.9.37: Level-Belohnungen haben keinen Preis (verschenken geht trotzdem) */
        if (k.level) { preise.append(eintrag(k, `Belohnung für Level ${k.level}` + (k.tage ? ` + ${k.tage} Sternentage` : ""),
          hat ? el("small", { text: "✔ hat sie" }) : knopf("🎁", () => sende("/api/eltern/franzi-geschenk", { item: k.id }).then((a) => {
            d.franzi_besitz = a.besitz; zeige(`${a.name} ist bei Franzi – sie sagt es beim nächsten Besuch.`); return a; }), "leise rund"))); continue; }
        /* 8.0.16: je Ding „im Shop“ an/aus; ohne eigenen Preis gilt der Grundpreis × „Alle Preise“ */
        const imShop = schalter(!f.aus.includes(k.id), (an) => { f.aus = an ? f.aus.filter((x) => x !== k.id) : [...f.aus, k.id]; speichernF({ sofort: true }); });
        imShop.title = "im Shop zeigen"; imShop.setAttribute("aria-label", `${k.name} im Shop zeigen`);
        /* div statt label: ein Tipp auf den Namen soll nicht den Schalter umlegen */
        preise.append(eintrag(k, "", imShop,
          zahl(f.preise[k.id] ?? Math.max(1, Math.round(k.preis * (f.faktor || 100) / 100)), 0, 999, (v, i) => { f.preise[k.id] = v; speichernF({ feld: i }); }), el("small", { text: "⭐" }),
          hat ? el("small", { text: "✔ hat sie" }) : knopf("🎁", () => sende("/api/eltern/franzi-geschenk", { item: k.id }).then((a) => {
            d.franzi_besitz = a.besitz; zeige(`${a.name} ist bei Franzi – sie sagt es beim nächsten Besuch.`); return a; }), "leise rund")));
      }
      void preiseHaupt;
    }
    const angebote = el("div", { class: "eh-liste" });
    const ART_A = [["minuten", "Spielzeit"], ["wochenende", "Spielzeit am Wochenende"], ["sperrzeit", "Spielzeit in der Pause (Sperrzeit)"], ["frei", "Etwas anderes (Text)"]];
    const zeichne = () => angebote.replaceChildren(...f.angebote.map((a, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        auswahl([["🎁", "🎁"], ["⏰", "⏰"], ["🎮", "🎮"], ["🍦", "🍦"], ["🎬", "🎬"], ["🌙", "🌙"], ["🏊", "🏊"]], a.symbol || "🎁", (v) => { a.symbol = v; speichernF({ sofort: true }); }),
        eingabe(a.name, (v, i) => { a.name = v; if (v.trim()) speichernF({ feld: i }); }, { type: "text", maxlength: 60, placeholder: "z. B. 30 Minuten extra", class: "eh-breit" }),
        knopf("×", () => { f.angebote.splice(n, 1); zeichne(); speichernF({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      zeile("Art", auswahl(ART_A, a.art, (v) => { a.art = v; if (v !== "frei" && !a.minuten) a.minuten = 30; zeichne(); speichernF({ sofort: true }); })),
      a.art !== "frei" ? zeile("Minuten", zahl(a.minuten || 30, 1, 240, (v, i) => { a.minuten = v; speichernF({ feld: i }); })) : null,
      zeile("Preis", zahl(a.preis, 1, 999, (v, i) => { a.preis = v; speichernF({ feld: i }); }), el("small", { text: "⭐" })),
      zeile("je Woche höchstens", zahl(a.pro_woche ?? 1, 0, 50, (v, i) => { a.pro_woche = v; speichernF({ feld: i }); }), el("small", { text: "mal (0 = immer)" })),
      zeile("Angebot an", schalter(a.aktiv !== false, (an) => { a.aktiv = an; speichernF({ sofort: true }); })))));
    zeichne();
    return karte("🛍️ Sterne-Shop",
      hilfe("Preise in Sternen. Gekauftes gehört eurem Kind für immer (Spiele, Räume, Kleidung, Spielzeug, Möbel). " +
            "Eure Angebote: Spielzeit kommt als Bonus dazu (nicht während einer Pause), „in der Pause“ gibt Minuten, in denen alles geht, " +
            "„Etwas anderes“ meldet nur per Telegram, dass es eingelöst wurde."),
      el("h4", { text: "Shop einstellen" }),                                                  /* 8.0.16 */
      zeile("Alle Preise", auswahl([["50", "günstig (50 %)"], ["75", "etwas günstiger (75 %)"], ["100", "normal"], ["150", "teurer (150 %)"], ["200", "doppelt (200 %)"]],
        String(f.faktor), (v) => { f.faktor = +v; speichernF({ sofort: true }); })),
      hilfe("Gilt für alles ohne eigenen Preis. Eigene Preise (unten je Ding) bleiben, wie ihr sie eingetragen habt."),
      zeile("🏷️ Angebot der Woche (ein Ding zum halben Preis)", schalter(f.woche_angebot, (an) => { f.woche_angebot = an; speichernF({ sofort: true }); })),
      el("div", { class: "eh-reihe" },
        knopf("Eigene Preise zurücksetzen", () => { f.preise = {}; return sende("/api/eltern/einstellungen", { einstellungen: { franzi: f } }).then(laden); }, "leise", "Zurückgesetzt ✔"),
        knopf("Alles wieder im Shop", () => { f.aus = []; return sende("/api/eltern/einstellungen", { einstellungen: { franzi: f } }).then(laden); }, "leise", "Alles da ✔")),
      el("h4", { text: "Eure Angebote" }),
      angebote,
      f.angebote.length < 12 ? knopf("+ Angebot", () => {
        f.angebote.push({ nr: Math.max(0, ...f.angebote.map((a) => a.nr)) + 1, name: "30 Minuten extra", symbol: "⏰", art: "minuten", minuten: 30, preis: 5, pro_woche: 1, aktiv: true });
        zeichne(); speichernF({ sofort: true }); return Promise.resolve(); }, "leise", "") : null,
      el("h4", { text: "Dinge im Shop" }),
      hilfe("Schalter = im Shop zeigen (Ausgeblendetes kann euer Kind nicht kaufen; was es schon hat, bleibt). Zahl = Preis in Sternen. " +
            "🎁 schenkt Franzi etwas direkt – ohne Sterne. Sie freut sich beim nächsten Besuch und schreibt es ins Tagebuch."),
      preise);
  }
  /* 6.3: Ämter und Aufgaben - das Kind meldet „erledigt“, die Eltern bestätigen → Sterne */
  function karteAufgaben() {
    const m = d.meintag;
    const speichernM = (opt) => einstellung("meintag", m, opt);
    const box = el("div", { class: "eh-liste" });
    const zeichne = () => box.replaceChildren(...m.aufgaben.map((a, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        auswahl([["", "–"], ...MT_SYMBOLE.map((x) => [x, x])], a.symbol || "", (v) => { a.symbol = v; speichernM({ sofort: true }); }),
        eingabe(a.text, (v, i) => { a.text = v; if (v.trim()) speichernM({ feld: i }); }, { type: "text", maxlength: 60, placeholder: "z. B. Zimmer aufräumen", class: "eh-breit" }),
        knopf("×", () => { m.aufgaben.splice(n, 1); zeichne(); speichernM({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      tageWahl(a.tage, (tage) => { a.tage = tage; if (a.text.trim()) speichernM(); }),
      zeile("Sterne", auswahl([1, 2, 3, 4, 5].map((x) => [String(x), "⭐".repeat(x)]), String(a.sterne || 1), (v) => { a.sterne = +v; if (a.text.trim()) speichernM({ sofort: true }); })))));
    zeichne();
    return karte("⭐ Ämter & Aufgaben",
      hilfe("Aufgaben an bestimmten Tagen (z. B. Tisch decken, Blumen gießen). Am Fernseher drückt euer Kind „Hab ich gemacht!“; ihr bestätigt " +
            "unter „Heute“ oder per Telegram mit /ja 3 bzw. /nein 3 (die Nummer steht in der Meldung). Bei Ja gibt es Sterne, bei Nein heißt es " +
            "freundlich „fast geschafft, schau nochmal nach“. Wofür die Sterne gut sind, kommt mit der nächsten Version."),
      box,
      m.aufgaben.length < 12 ? knopf("+ Aufgabe", () => {
        m.aufgaben.push({ nr: Math.max(0, ...m.aufgaben.map((a) => a.nr)) + 1, text: "", symbol: "🧹", tage: [0, 1, 2, 3, 4, 5, 6], sterne: 1 });
        zeichne(); return Promise.resolve(); }, "leise", "") : null);
  }

  /* ================================================================ Mehr */
  function seiteMehr() {
    const w = d.einstellungen.whitelist = d.einstellungen.whitelist || {};
    const domains = Object.entries(d.domains || {}).sort((a, b) => (b[1].blockiert - a[1].blockiert) || (b[1].anzahl - a[1].anzahl));
    const erlaubt = new Set(w.zusatz || []);
    const blockiert = domains.filter(([host, x]) => x.blockiert > 0 && !erlaubt.has(host));
    const zusatz = el("textarea", { rows: 3, class: "eh-breit", placeholder: "eine Domain pro Zeile, z. B. beispiel.de" });
    zusatz.value = (w.zusatz || []).join("\n");
    zusatz.addEventListener("input", () => {
      w.zusatz = zusatz.value.split(/\s+/).filter(Boolean); einstellung("whitelist", w, { feld: zusatz }); });
    const exportiere = (format) => async () => {
      const antwort = await fetch("/api/eltern/whitelist?format=" + format, { headers: { "X-FF-Eltern": leseElternToken() } });
      el("a", { href: URL.createObjectURL(await antwort.blob()), download: `fernsehfranzi-${format}.txt` }).click();
    };
    const bilder = el("div", { class: "eh-bilder" });
    const bilderTitel = el("h3", { text: "Bilder" });
    hole("/api/eltern/zeichnungen").then(({ zeichnungen }) => {
      const gesehen = d.zeichnungen_gesehen || 0;
      const neu = zeichnungen.filter((z) => z.zeit > gesehen).length;
      if (neu) {
        bilderTitel.textContent = `Bilder – ${neu} neu ✨`;
        bilderTitel.after(knopf("Als gesehen markieren", () => sende("/api/eltern/zeichnungen-gesehen", { zeit: Date.now() / 1000 }).then(laden), "leise"));
      }
      for (const z of zeichnungen) {
        const bild = el("img", { alt: z.datei, class: z.zeit > gesehen ? "neu" : "" });
        fetch(z.url, { headers: { "X-FF-Eltern": leseElternToken() } }).then((a) => a.blob()).then((b) => { bild.src = URL.createObjectURL(b); });
        bilder.append(el("figure", {}, bild, knopf("Löschen", () => sende("/api/eltern/zeichnung-loeschen", { datei: z.datei }).then(laden), "leise gefahr", "Gelöscht ✔")));
      }
      if (!zeichnungen.length) bilder.append(hilfe("Noch keine Bilder gemalt."));
    }).catch(() => {});
    const sticker = d.sticker.filter((s) => s.seit);
    const name = eingabe(d.einstellungen.name || "", (v, i) => einstellung("name", v.trim(), { feld: i }), { type: "text", maxlength: 40, placeholder: "Name des Kindes" });
    return {
      fotoalbum: karteSpeicherFotoalbum(),
      handyspiele: karteHandyspiele(),
      telegram: karteTelegram(),
      gutscheine: karteGutscheine(),
      inhalte: karteInhalte(),
      stickerEigen: karteStickerEigen(),
      internet: karte(`Internetseiten${blockiert.length ? ` – ${blockiert.length} blockiert` : ""}`,
        hilfe("Was der Fernseher-Browser geladen hat. Fehlen auf einer Seite Bilder oder Videos, steht hier oft ein blockierter Eintrag."),
        blockiert.length > 1 ? knopf(`Alle ${blockiert.length} blockierten erlauben`, () =>
          sende("/api/eltern/domains-erlauben", { hosts: blockiert.map(([h]) => h) }).then(laden), "haupt") : null,
        ...(domains.length ? kurzliste(domains.slice(0, 200).map(([host, x]) => el("div", { class: "eh-eintrag" },
          el("div", { class: "eh-app-name" }, el("b", { text: host }),
            el("small", { text: `${x.anzahl}× geladen${x.blockiert ? `, ${x.blockiert}× blockiert` : ""} · ${x.apps.join(", ")}` })),
          erlaubt.has(host) || !x.blockiert ? el("small", { text: erlaubt.has(host) ? "erlaubt" : "" }) :
            knopf("Erlauben", () => sende("/api/eltern/domains-erlauben", { hosts: [host] }).then(laden), "chip"))), 8)
          : [hilfe("Noch nichts aufgezeichnet.")])),
      zusatz: karte("Zusätzlich erlaubte Seiten", zusatz,
        el("div", { class: "eh-reihe" }, knopf("Export Pi-hole", exportiere("pihole"), "leise", ""), knopf("Export Fritzbox", exportiere("fritzbox"), "leise", ""))),
      bilder: karte("", bilderTitel, bilder),
      sticker: karte(`Sticker (${sticker.length} von ${d.sticker.length})`,
        el("div", { class: "eh-sticker", text: sticker.map((s) => s.symbol).join(" ") || "Noch keine." }),
        ...kurzliste(sticker.slice().reverse().map((s) => hilfe(`${s.symbol} ${s.name} – ${s.seit}`)), 5)),
      anleitungen: karte("Anleitungen zum Lesen und Drucken",
        el("div", { class: "eh-reihe" },
          el("a", { class: "eh-knopf leise", href: "/handbuch.pdf", target: "_blank", text: "📕 Handbuch (alles)" }),
          el("a", { class: "eh-knopf leise", href: "/kurzanleitung.pdf", target: "_blank", text: "🗒️ Kurzanleitung zum Ausdrucken" })),
        el("div", { class: "eh-reihe" },
          el("a", { class: "eh-knopf leise", href: "/anleitung.pdf", target: "_blank", text: "📖 Anleitung" }),
          el("a", { class: "eh-knopf leise", href: "/kinder-anleitung.pdf", target: "_blank", text: "🧒 Kinder-Anleitung" })),
        el("div", { class: "eh-reihe" },                                                               /* 8.0.23 */
          el("a", { class: "eh-knopf leise", href: "/level-anleitung.html", target: "_blank", text: "🦘 Eigene Level für „Franzi hüpft“ (mit Quellen der Grafiken)" })),
        el("div", { class: "eh-reihe" },                                                               /* 8.0.57 */
          el("a", { class: "eh-knopf leise", href: "/datenschutz.html", target: "_blank", text: "🔒 Datenschutz und Lizenzen" }))),
      geraet: karte("Gerät",
        el("div", { class: "eh-feld" }, el("span", { text: "Begrüßung mit Namen" }), name),
        el("div", { class: "eh-reihe" },
          knopf("Neustart", () => confirm("Fernseher-Pi neu starten?") ? sende("/api/eltern/geraet", { aktion: "neustart" }) : null, "gefahr leise"),
          knopf("Ausschalten", () => confirm("Fernseher-Pi ausschalten?") ? sende("/api/eltern/geraet", { aktion: "aus" }) : null, "gefahr leise"),
          knopf("Abmelden", () => sende("/api/eltern/abmelden").then(() => { setzeElternToken(""); anmelden(); }), "leise", "")),
        hilfe(`Version ${d.version || ""} · Die PIN wird am Fernseher festgelegt und geändert (GELB, dann BLAU – oder ↑ ↓ ↑ ↓ ← → ← →, falls die Farbtasten nicht gehen).`)),
      scraper: karteScraper(),
      bluetooth: karteBluetooth(),
      sicherung: karteSicherung(),
    };
  }

  anmelden();
}
