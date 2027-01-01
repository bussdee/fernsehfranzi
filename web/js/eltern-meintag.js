/* FernsehFranzi 8.0.146 – Eltern-Seite: Mein Tag (aus eltern-handy.js ausgelagert).
 *
 * meinTagKarten(ctx) bekommt von der Seite, was sie teilt; die Daten vom Server reicht die Seite nach jedem Laden mit
 * setzeDaten(d) herein. Die Seite legt das Modul am Ende von elternHandy() an und leitet mit kleinen function-
 * Weiterleitungen dorthin weiter (so dürfen sich die Teile gegenseitig aufrufen). */
import { hole, sende, el, protokoll } from "./gemeinsam.js";
import { zeige, einstellung, knopf, karte, hilfe, zeile, eingabe, zahl, uhr, schalter, segment, auswahl, tageWahl } from "./eltern-helfer.js";

export function meinTagKarten({ klangWahl, laden, liedWahl, zeichne }) {
  let d = null;                     /* Daten vom Server - setzt die Seite nach jedem Laden */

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
      a.stand === "wartet" ? el("span", { class: "eh-reihe eng" }, knopf("👍 Ja", () => antwort(a.nr, true), "haupt", "Diamanten gutgeschrieben ✔"),
                                knopf("Nein", () => antwort(a.nr, false), "", "Gesendet ✔")) : null));
    const ranzen = h.ranzen ? el("div", { class: "eh-eintrag" },
      el("div", { class: "eh-app-name" }, el("b", { text: `🎒 Ranzen für ${h.ranzen.name || "morgen"}` }),
        el("small", { text: h.ranzen.sachen.filter((x) => !x.erledigt).map((x) => x.text).join(", ") || "alles eingepackt" })),
      el("small", { class: h.ranzen.erledigt === h.ranzen.sachen.length ? "eh-gut" : "", text: `${h.ranzen.erledigt} / ${h.ranzen.sachen.length}` })) : null;
    return karte(`📋 Mein Tag · 💎 ${h.sterne}`, ...aufgaben, ranzen, lesen, ...h.routinen.map((r) => el("div", { class: "eh-eintrag" },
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
    /* v9: höchstens 6 Listen an einem Tag - Schul- und Ferien-Fassung nehmen sich nichts weg (wie meintag.pruefe) */
    const platz = (wann) => m.routinen.filter((r) => ["immer", wann].includes(r.wann || "immer")).length < 6;
    const ferienName = (r) => `${r.name.slice(0, 21).trim()} (Ferien)`;
    const hatFerien = (r) => m.routinen.some((x) => x.wann === "ferien" && x.name === ferienName(r));
    const blick = d.meintag_blick || { morgen: true, abend: true };
    const blickSchalter = (feld, text) => zeile(text, schalter(blick[feld], (an) => { blick[feld] = an; einstellung("meintag_blick", blick, { sofort: true }); }));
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
          "🎵 Eigenes Lied")) : null)));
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
        /* 8.1: eine Ferien-Variante mit einem Tipp - die Liste gilt dann nur an Schultagen, die Kopie nur in den Ferien */
        r.wann !== "ferien" && !hatFerien(r) && platz("ferien") ? knopf("🏖️ Ferien-Variante anlegen", () => {
          const nr = Math.max(0, ...m.routinen.map((x) => x.nr)) + 1;
          const kopie = JSON.parse(JSON.stringify(r));
          Object.assign(kopie, { nr, name: ferienName(r), wann: "ferien" });
          r.wann = "schule";
          m.routinen.splice(n + 1, 0, kopie);
          mtOffen.add(nr);
          zeichne(); speichernM({ sofort: true });
          zeige("Ferien-Liste angelegt – jetzt Uhrzeit und Schritte anpassen.");
          return Promise.resolve();
        }, "leise", "") : null,
        r.wann === "ferien" && !(d.regeln?.ferien || []).length ? el("div", { class: "eh-warnung", text: "Es sind noch keine Ferien eingetragen, darum erscheint diese Liste nie. Eintragen unter „Zeit & Regeln“." }) : null,
        zeile("Erinnern: zu Beginn und alle 10 Min., bis geschafft (sonst Nachricht an euch)",
          schalter(r.erinnern, (an) => { r.erinnern = an; speichernM({ sofort: true }); })),
        zeile("Schritt für Schritt (in dieser Reihenfolge abhaken)", schalter(r.reihenfolge !== false, (an) => {   /* 8.0.8 */
          if (an) delete r.reihenfolge; else r.reihenfolge = false; speichernM({ sofort: true }); })),
        zeile("Mein Tag am Fernseher von selbst öffnen", schalter(r.oeffnen !== false, (an) => {      /* 6.9.58 */
          if (an) delete r.oeffnen; else r.oeffnen = false; speichernM({ sofort: true }); })),
        zeile("Klang zum Beginn", klangWahl(r.klang, (k) => { if (k) r.klang = k; else delete r.klang; speichernM({ sofort: true }); }, { art: "timer" })),
        /* 8.0.216: eigener Klang für „10 Minuten sind um“ (ohne Wahl: Fahrradklingel) */
        zeile("Klang alle 10 Minuten", klangWahl(r.klang_wieder, (k) => { if (k) r.klang_wieder = k; else delete r.klang_wieder; speichernM({ sofort: true }); }, { art: "timer", leer: "🚲 Fahrradklingel (Standard)", leerId: "klingel" })),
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
      blickSchalter("morgen", "🌅 Morgen-Blick (Wetter, Termine, was mitmuss)"),
      blickSchalter("abend", "🌙 Abend-Blick (was gut war, was morgen ansteht)"),
      hilfe("Listen für den Morgen, den Abend oder die Hausaufgaben. Am Fernseher hakt euer Kind die Schritte mit OK ab – ändern kann es nichts. " +
            "Schritte mit Timer (z. B. Zähne putzen, 2 Minuten) zeigen eine ablaufende Zeit-Scheibe mit Lied. Oben zeigt eine kleine Scheibe, " +
            "wie lange es noch bis „fertig um“ ist. Ist eine Liste geschafft, kommt eine Telegram-Meldung (Familie → Telegram, je Kontakt abschaltbar). " +
            "Jeden Tag beginnt die Liste neu. Den Stand seht ihr unter „Heute“."),
      box,
      platz("schule") && platz("ferien") ? el("div", { class: "eh-reihe" }, knopf("+ Morgen-Liste", neu("morgen"), "leise", ""), knopf("+ Abend-Liste", neu("abend"), "leise", "")) : null);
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
      hilfe("Aus dem Stundenplan der Klassenkiste (Online-Angebote → Klassenkiste, Kachel „Schule“ muss an sein) entsteht für den nächsten Schultag eine Packliste: " +
            "was immer mit muss, dazu die Sachen der Fächer, die dran sind. Fällt eine Stunde aus, fehlt auch ihr Fach. Am Fernseher steht sie " +
            "in „Mein Tag“ unter „🎒 Ranzen“ und gilt bis zum Schultag. An Tagen ohne Haken (z. B. Samstag) erscheint kein Ranzen-Check."),
      el("div", { class: "eh-feld" }, el("span", { text: "Immer dabei" }),
        eingabe(kommaListe(r.immer), (v, i) => { r.immer = ausKomma(v); speichernM({ feld: i }); }, { type: "text", maxlength: 300, placeholder: "z. B. Federmäppchen, Brotdose", class: "eh-breit" })),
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
  /* v9: Per Telegram geschrieben, aber ohne Namen davor - hier wählbar, auch wenn die Rückfrage im Chat nicht ankam */
  function nachrichtenFragen() {
    const offen = d.telegram_fragen || [];
    if (!offen.length) return null;
    return karte("✉️ Für wen ist das?", hilfe("Diese Nachrichten sieht noch niemand am Fernseher."), ...offen.map((f) => el("div", { class: "eh-eintrag" },
      el("div", { class: "eh-app-name" }, el("b", { text: f.text }), el("small", { text: [f.von, f.zeit.slice(11, 16)].filter(Boolean).join(" · ") })),
      el("span", { class: "eh-reihe eng" }, ...(d.empfaenger || []).map((p) =>
        knopf(p.name, () => sende("/api/eltern/nachricht-fuer", { nr: f.nr, profil: p.id }).then(laden), "", "Zugestellt ✔"))))));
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
            "(Controller: Y, Tastatur: Suche-Taste.) Ihr bekommt per Telegram die Frage mit der Adresse und tippt " +
            "auf ✅ Erlauben oder 🚫 Ablehnen (oder /erlauben 2 · /ablehnen 2) – oder hier unter „Heute“. Bei Ja kommt die Seite dauerhaft auf die Liste (unten bei den eigenen Seiten, dort auch wieder löschbar). " +
            "Dieselbe Seite fragt höchstens alle 10 Minuten. Solange keine Seite gesperrt ist, schalten ROT/GRÜN wie gewohnt den Ton."),
      hilfe("Um mehr Zeit bitten (ab Werk aus): Im Spielzimmer unter „📊 Mein Konto“ kann euer Kind mit OK um Extra-Zeit bitten. Ihr bekommt " +
            "die Bitte mit der Restzeit per Telegram und tippt auf ➕ 15 min, ➕ 30 min oder 🚫 Heute nicht (oder /zeit 15, /zeit frei, /keinezeit). Höchstens alle 30 Minuten, " +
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
            "oder erkannt. Ist das Ziel erreicht, gibt es einen Stempel im Lesepass und Diamanten. Ohne USB-Mikro geht es nicht."));
  }
  /* 6.4: Diamanten und Level */
  function karteSterne() {
    const h = d.meintag_heute || {};
    return karte("💎 Diamanten & Franzi",
      h.aktiv ? el("div", { class: "eh-gross", text: `💎 ${h.sterne} · Level ${h.level}` }) : el("p", { class: "eh-app-stand", text: "Den Kontostand und jede Buchung seht ihr oben unter „Konto“." }),
      hilfe("Wie viele Diamanten es wofür gibt, stellt ihr unter „Wofür gibt es wie viele Diamanten?“ ein. Listen zählen nur, wenn sie bis „fertig um“ geschafft sind. " +
            "Alle 10 verdienten Diamanten steigt Franzi ein Level. Level 2 bis 7 bringen je einen neuen Raum. " +
            "Dafür braucht es außerdem genug Diamanten-Tage (Tage mit mindestens einem Diamanten: 4 für den ersten neuen Raum, 30 für den letzten). " +
            "Mit Level 10 wird Franzi golden, mit Level 25 bekommt sie Arme und Beine. Alles andere gibt es im Shop. Ist Franzi als Haustier aus, " +
            "zieht euer Kind die Sachen unter „Mein Tag → 🌟 Franzi“ an. Sonntags zeigt der Fernseher einen Wochenrückblick."),
      hilfe("Diamanten gegen Zeit tauschen geht nur, wenn ihr es unter „Shop & Preise“ erlaubt. Extra-Zeit schenken könnt ihr immer: unter „Zeit & Regeln“, per Telegram oder mit einem Gutschein."));
  }
  /* 6.9: Franzi als Haustier + Sterne-Shop */
  function karteFranzi() {
    const f = d.franzi;
    const speichernF = (opt) => einstellung("franzi", f, opt);
    return karte("🐾 Franzi als Haustier",
      hilfe("Franzi wohnt am Fernseher in ihrem Zimmer: füttern, waschen, streicheln, schlafen legen, mit ihr spielen. Ohne Pflege sind ihre " +
            "Werte nach etwa einem Tag leer (nachts langsamer), Fernsehzeit macht sie zusätzlich müde. Sie stirbt nie und nichts geht verloren. Mit der Zeit bekommt sie eine eigene Persönlichkeit. " +
            "Minispiele bei Franzi geben keine Diamanten – Diamanten gibt es in „Mein Tag“, ausgeben kann euer Kind sie im Diamanten-Shop. " +
            "Wie viel Zeit bei Franzi zählt, stellt ihr unter „🧩 Apps“ ein (Kachel „Franzi“)."),
      hilfe("Neu (8.0.27): Franzi erlebt den Alltag mit. 😌 Ruhe sinkt bei viel Zocken und in vollen, lauten Zimmern (Discokugel, Trommel) " +
            "und steigt durch Lernen, Vorlesen, Bewegungspausen, Streicheln und ruhige Dinge (Aquarium, Pflanzen, Kuscheltiere). Geschaffte " +
            "Listen und Aufgaben machen sie stolz, Lernen neugierig, pünktliches Aufstehen wach – mit Satz und Tagebuch-Eintrag."),
      zeile("Franzi ist da", schalter(f.aktiv, (an) => { f.aktiv = an; speichernF({ sofort: true }); })),
      zeile("Abenteuerreise nach", zahl(f.abenteuer_tage, 1, 60, (v, i) => { f.abenteuer_tage = v; speichernF({ feld: i }); }), el("small", { text: "Tagen Pause" })),
      hilfe("War euer Kind so lange nicht bei Franzi, geht sie auf Abenteuerreise und schickt eine Postkarte. Beim nächsten Besuch kommt sie fröhlich zurück – ohne Vorwürfe."),
      zeile("Franzi geht zur Schule", schalter(f.schule !== false, (an) => { f.schule = an; speichernF({ sofort: true }); })),   /* 8.0.234 */
      hilfe("Ab Level 25 (wenn Franzi Arme und Beine bekommt) geht sie an Schultagen (Mo–Fr, nicht in den Ferien) von 8 bis 12 Uhr zur Schule und ist dann am Fernseher nicht zu sehen. Danach erzählt sie, was sie gelernt hat, und macht mit eurem Kind drei kleine Hausaufgaben."),
      /* 8.0.238: nur, solange die Franzi-App offen ist; nichts wird aufgenommen */
      zeile("Franzi erschrickt bei lautem Krach", schalter(f.schreck === true, (an) => { f.schreck = an; speichernF({ sofort: true }); })),
      hilfe("Nur bei offener Franzi-App: Schreit jemand oder knallt es, erschrickt Franzi eine Weile und braucht danach etwas Ruhe. Das Mikro misst nur die Lautstärke, nichts wird aufgenommen."),
      zeile("Geburtstag eures Kindes", eingabe(f.geburtstag || "", (v, i) => { f.geburtstag = v.trim(); if (!v.trim() || /^\d{1,2}\.\d{1,2}\.?$/.test(v.trim())) speichernF({ feld: i }); },
                                              { type: "text", maxlength: 6, placeholder: "TT.MM.", class: "eh-zahl breiter" })),
      hilfe("Freiwillig: Dann gratuliert Franzi an diesem Tag. Nur Tag und Monat, kein Jahr."));
  }
  /* 8.0.205: Franzis Laune vorgeben - z. B. bockig wie das Kind. Gilt für eine gewählte Zeit, dann ist Franzi wieder wie sonst. */
  function karteFranziLaune() {
    let dauer = "60", uhr = null;
    const stand = el("div", { class: "eh-laune-stand", text: "…" });   /* 8.0.231: Satz, keine Riesenzahl */
    const folge = el("p", { class: "eh-hinweis" });
    const wahl = el("div", { class: "eh-launen", role: "group", "aria-label": "Laune wählen" });
    const setze = (art, text) => sende("/api/eltern/franzi-laune", art ? { art, minuten: Number(dauer) } : { art: "" }).then((i) => { zeigeStand(i); zeige(text); return i; });
    const ende = knopf("↩️ Wieder normale Laune", () => setze("", "Franzi hat wieder ihre eigene Laune."), "leise");
    ende.hidden = true;
    const zeigeStand = (i) => {
      const l = i.launen.find((x) => x.id === i.art);
      stand.textContent = l ? `${l.symbol} Franzis Laune: ${l.name} – bis ${new Date(i.bis).toLocaleString("de-DE", { weekday: "short", hour: "2-digit", minute: "2-digit" })} Uhr`
                            : "Franzi hat ihre eigene Laune (aus Hunger, Müdigkeit, Spaß …).";
      const pflege = { traurig: ["Noch nicht getröstet.", "✅ Schon getröstet – Spiele gehen wieder."], krank: ["Der Doktor war noch nicht da.", "✅ Schon verarztet."] }[i.art];
      folge.textContent = pflege ? pflege[i.getroestet ? 1 : 0] : "";
      ende.hidden = !l;
      wahl.replaceChildren(...i.launen.map((x) => {
        const k = knopf("", () => setze(x.id, `Franzis Laune: ${x.name}.`), "eh-laune" + (x.id === i.art ? " an" : ""));
        k.setAttribute("aria-pressed", String(x.id === i.art));
        k.append(el("span", { class: "eh-laune-bild", text: x.symbol, "aria-hidden": "true" }),
                 el("span", { class: "eh-laune-text" }, el("b", { text: x.name }), el("small", { text: x.folge })));
        return k;
      }));
      clearTimeout(uhr);                                      /* 9.0.10: Ist die Zeit um, zeigt die Karte es von selbst */
      const rest = l ? new Date(i.bis) - Date.now() : 0;
      if (rest > 0) uhr = setTimeout(() => { if (wahl.isConnected) laden(); }, rest + 1500);
    };
    const laden = () => hole("/api/eltern/franzi-laune").then(zeigeStand)
      .catch((e) => { stand.textContent = "Die Laune lässt sich gerade nicht laden: " + (e.message || e); });
    laden();
    return karte("🎭 Franzis Laune",
      hilfe("Hier gebt ihr Franzi für eine Weile eine Laune vor – zum Beispiel „Kein Bock“, wenn euer Kind selbst gerade keine Lust hat. " +
            "Franzi zeigt das Gesicht und sagt passende Sätze. Was die Laune am Fernseher bewirkt, steht auf jedem Knopf; euer Kind bekommt dazu eine kurze Nachricht. " +
            "Mit „Kein Bock“ wehrt sie sich gegen Spiele, Tanzen, Ball, Tricks, Shop, Schrank und Räume; Füttern, Waschen und Schlafen gehen erst nach dem fünften Bitten, Streicheln beim zweiten. " +
            "Ist die Zeit um, hat Franzi wieder ihre eigene Laune."),
      stand, folge, ende,
      zeile("Wie lange", auswahl([["15", "15 Minuten"], ["30", "30 Minuten"], ["60", "1 Stunde"], ["120", "2 Stunden"], ["240", "4 Stunden"], ["1440", "einen Tag"]],
                                 dauer, (v) => { dauer = v; })),
      wahl);
  }
  /* 8.0.123: Lärm, während Franzi schläft - Schalter, Empfindlichkeit, Protokoll der letzten Nächte (nur Zahlen) */
  function karteFranziLaerm() {
    const f = d.franzi;
    const speichernF = (opt) => einstellung("franzi", f, opt);
    const liste = el("div", { class: "eh-liste" });
    const nachtName = (n) => new Date(n + "T12:00").toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" });
    hole("/api/eltern/franzi-laerm").then(({ naechte }) => {
      /* 8.0.215: je Nacht ein Satz in klaren Worten und eine Zeitleiste 21–7 Uhr (10-Minuten-Stücke) */
      const LEGENDE = [["ruhig", "ruhig"], ["laut", "kurz laut"], ["stoerung", "lange laut (Störung)"], ["stumm", "Mikro ohne Signal"], ["leer", "nicht gemessen"]];
      const kopfzeile = (n) => n.stoerungen.length ? `⚠️ ${n.stoerungen.length}× lange laut` : n.gemessen ? "😴 ruhig" : "❔ nicht gemessen";
      const leiste = (n) => el("div", { class: "eh-nacht-leiste" },
        el("div", { class: "eh-nacht-band" }, ...n.zeitleiste.map((t) => el("i", { class: "nl-" + t.art, title: `${t.zeit} Uhr` }))),
        el("div", { class: "eh-nacht-uhr" }, ...["21", "23", "1", "3", "5", "7"].map((u) => el("span", { text: u }))));
      liste.replaceChildren(...(naechte.length ? [
        el("div", { class: "eh-nacht-legende" }, ...LEGENDE.map(([k, t]) => el("span", {}, el("i", { class: "nl-" + k }), t))),
        ...naechte.slice(0, 14).map((n, i) => {
          const det = el("details", { class: "eh-mt-gruppe eh-nacht" },
            el("summary", {}, el("b", { text: `${nachtName(n.nacht)} → ${kopfzeile(n)}` })),
            leiste(n), el("p", { class: "eh-nacht-satz", text: n.satz }));
          det.open = i === 0;
          return det;
        })] :
        [hilfe(f.laerm ? "Noch keine Nacht gemessen – das Protokoll füllt sich, sobald Franzi schläft." : "Noch nichts gemessen.")]));
    }).catch((e) => liste.replaceChildren(hilfe("⚠️ " + e.message)));
    return karte("🌙 Nachtruhe – Lärm, während Franzi schläft",
      hilfe("Während Franzi schläft (21–7 Uhr), hört das USB-Mikro am Fernseher mit – auch wenn der Fernseher aus ist. Nichts wird aufgenommen, nur Zahlen bleiben 30 Nächte. " +
            "„Lange laut“ (eine Störung) heißt: mindestens 5 Minuten laut innerhalb von 15 Minuten – ein Krankenwagen, eine Tür oder Husten zählen nicht. " +
            "Grau in der Zeitleiste = nicht gemessen; gestreift = das Mikro hatte kein Signal. Bis 9.0.10 hörte die Messung oft auf, sobald der Fernseher ausging; seitdem misst das Gerät selbst die ganze Nacht. " +
            "Jede Störung kostet Franzi Ruhe, ab 2 Störungen in einer Nacht bekommt sie Schnupfen (harmlos, Doktor-Spiel hilft). Am besten vorher unter Stimm-Spiele → Mikro testen einmessen."),
      zeile("Lärm-Wache", schalter(f.laerm === true, (an) => { f.laerm = an; speichernF({ sofort: true }); })),
      zeile("Empfindlichkeit", auswahl([["niedrig", "niedrig (nur sehr lange laut)"], ["mittel", "mittel"], ["hoch", "hoch (auch leiseres Reden)"]],
                                       f.laerm_stufe || "mittel", (v) => { f.laerm_stufe = v; speichernF({ sofort: true }); })),
      zeile("Franzi bittet um Ruhe", schalter(f.laerm_tv !== false, (an) => { f.laerm_tv = an; speichernF({ sofort: true }); })),
      hilfe("Ist es nachts lange laut, geht der Fernseher an und eine verschlafene Franzi bittet leise darum, wieder ins Bett zu gehen. Nach gut einer Minute geht er wieder aus. Höchstens dreimal je Nacht und nie, wenn gerade etwas läuft. " +
            "Ausprobieren: „Am Fernseher testen“ → „Franzi bittet um Ruhe“."),
      zeile("Nachricht an euch per Telegram", schalter(f.laerm_telegram === true, (an) => { f.laerm_telegram = an; speichernF({ sofort: true }); })),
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

  /* v9: Was Jugendliche aus ihrem Reiter „Meins“ freigegeben haben. Nur ansehen; ändern können sie es selbst am Fernseher. */
  let eigene = null, eigeneSeit = 0, eigeneZeigen = null;
  function karteEigenes() {
    const platz = el("div", { class: "eh-eigenes" });
    const fuellen = () => platz.replaceChildren(...(eigene?.personen || []).map((p) => {
      const nichts = !p.punkte && !p.pruefungen && !p.lernen, oben = (text) => el("small", { text });
      return karte(`🎯 Eigene Liste von ${p.name}`,
        hilfe("Ab der Stufe „Jugend“ gibt es in Mein Tag eigene Listen, Prüfungen und einen Lern-Timer. Was davon hier steht, legt die Person am Fernseher unter „Was Mama und Papa sehen“ selbst fest. Diamanten gibt es dafür nicht."),
        nichts ? el("p", { class: "eh-hilfe", text: `${p.name} hat hier noch nichts freigegeben. Das geht am Fernseher unter Mein Tag → Meins.` }) : null,
        ...(p.punkte ? p.punkte.length ? p.punkte.map((x) => zeile(x.text, oben(x.erledigt ? "✔ heute erledigt" : x.art === "gewohnheit" && x.serie > 1 ? `${x.serie} Tage am Stück` : "offen"))) : [el("p", { class: "eh-hilfe", text: "Die eigene Liste ist leer." })] : []),
        ...(p.pruefungen ? p.pruefungen.length ? p.pruefungen.map((x) => zeile(`🎓 ${x.text}`, oben(`${new Date(x.datum + "T12:00").toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" })} · ${x.tage === 0 ? "heute" : x.tage === 1 ? "morgen" : `in ${x.tage} Tagen`}`))) : [el("p", { class: "eh-hilfe", text: "Keine Prüfung eingetragen." })] : []),
        p.lernen ? zeile("⏱️ Lernzeit", oben(`heute ${p.lernen.heute_min} min · diese Woche ${p.lernen.woche_min} min`)) : null);
    }));
    eigeneZeigen = fuellen;                      /* zeichnet die Seite neu, während noch geladen wird, füllt die Antwort die neue Karte */
    fuellen();
    if (Date.now() - eigeneSeit > 10000) {
      eigeneSeit = Date.now();
      hole("/api/eltern/mein-plan").then((neu) => { eigene = neu; eigeneZeigen(); }).catch((f) => { eigeneSeit = 0; protokoll("/api/eltern/mein-plan")(f); });
    }
    return platz;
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
      zeile("😄 Witze auch in der Sprechblase (im Zimmer erzählt Franzi sie immer)", schalter(sp.witze, (an) => { sp.witze = an; speichernF({ sofort: true }); })),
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
        if (k.level || k.spiel) { preise.append(eintrag(k, k.spiel ? `Mitbringsel aus dem Spiel „${k.spiel}“` : `Belohnung für Level ${k.level}` + (k.tage ? ` + ${k.tage} Diamanten-Tage` : ""),
          hat ? el("small", { text: "✔ hat sie" }) : knopf("🎁", () => sende("/api/eltern/franzi-geschenk", { item: k.id }).then((a) => {
            d.franzi_besitz = a.besitz; zeige(`${a.name} ist bei Franzi – sie sagt es beim nächsten Besuch.`); return a; }), "leise rund"))); continue; }
        /* 8.0.16: je Ding „im Shop“ an/aus; ohne eigenen Preis gilt der Grundpreis × „Alle Preise“ */
        const imShop = schalter(!f.aus.includes(k.id), (an) => { f.aus = an ? f.aus.filter((x) => x !== k.id) : [...f.aus, k.id]; speichernF({ sofort: true }); });
        imShop.title = "im Shop zeigen"; imShop.setAttribute("aria-label", `${k.name} im Shop zeigen`);
        /* div statt label: ein Tipp auf den Namen soll nicht den Schalter umlegen */
        preise.append(eintrag(k, "", imShop,
          zahl(f.preise[k.id] ?? Math.max(1, Math.round(k.preis * (f.faktor || 100) / 100)), 0, 999, (v, i) => { f.preise[k.id] = v; speichernF({ feld: i }); }), el("small", { text: "💎" }),
          hat ? el("small", { text: "✔ hat sie" }) : knopf("🎁", () => sende("/api/eltern/franzi-geschenk", { item: k.id }).then((a) => {
            d.franzi_besitz = a.besitz; zeige(`${a.name} ist bei Franzi – sie sagt es beim nächsten Besuch.`); return a; }), "leise rund")));
      }
      void preiseHaupt;
    }
    const angebote = el("div", { class: "eh-liste" });
    const zeichne = () => angebote.replaceChildren(...f.angebote.map((a, n) => el("div", { class: "eh-eintrag spalte" },
      el("div", { class: "eh-reihe eng" },
        auswahl([["🎁", "🎁"], ["⏰", "⏰"], ["🎮", "🎮"], ["🍦", "🍦"], ["🎬", "🎬"], ["🌙", "🌙"], ["🏊", "🏊"], ["🎳", "🎳"], ["🍕", "🍕"]], a.symbol || "🎁", (v) => { a.symbol = v; speichernF({ sofort: true }); }),
        eingabe(a.name, (v, i) => { a.name = v; if (v.trim()) speichernF({ feld: i }); }, { type: "text", maxlength: 60, placeholder: "z. B. Eis essen gehen", class: "eh-breit" }),
        knopf("×", () => { f.angebote.splice(n, 1); zeichne(); speichernF({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      zeile("Preis", zahl(a.preis, 1, 999, (v, i) => { a.preis = v; speichernF({ feld: i }); }), el("small", { text: "💎" })),
      zeile("je Woche höchstens", zahl(a.pro_woche ?? 1, 0, 50, (v, i) => { a.pro_woche = v; speichernF({ feld: i }); }), el("small", { text: "mal (0 = immer)" })),
      zeile("Angebot an", schalter(a.aktiv !== false, (an) => { a.aktiv = an; speichernF({ sofort: true }); })))));
    zeichne();
    return karte("🛍️ Diamanten-Shop",
      hilfe("Preise in Diamanten. Gekauftes gehört eurem Kind für immer (Spiele, Räume, Kleidung, Spielzeug, Möbel). " +
            "Eure Angebote sind gemeinsame Dinge (Eis essen, Schwimmbad, Filmabend …): Löst euer Kind eins ein, bekommt ihr eine Telegram-Nachricht. " +
            "Euer Kind kann ein Angebot als Sparziel wählen, dann steht es mit Balken auf der Startseite."),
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
        f.angebote.push({ nr: Math.max(0, ...f.angebote.map((a) => a.nr)) + 1, name: "Eis essen gehen", symbol: "🍦", art: "frei", preis: 15, pro_woche: 1, aktiv: true });
        zeichne(); speichernF({ sofort: true }); return Promise.resolve(); }, "leise", "") : null,
      el("h4", { text: "Dinge im Shop" }),
      hilfe("Schalter = im Shop zeigen (Ausgeblendetes kann euer Kind nicht kaufen; was es schon hat, bleibt). Zahl = Preis in Diamanten. " +
            "🎁 schenkt Franzi etwas direkt – ohne Diamanten. Sie freut sich beim nächsten Besuch und schreibt es ins Tagebuch."),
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
      zeile("Diamanten", auswahl([1, 2, 3, 4, 5].map((x) => [String(x), "💎".repeat(x)]), String(a.sterne || 1), (v) => { a.sterne = +v; if (a.text.trim()) speichernM({ sofort: true }); })))));
    zeichne();
    return karte("⭐ Ämter & Aufgaben",
      hilfe("Aufgaben an bestimmten Tagen (z. B. Tisch decken, Blumen gießen). Am Fernseher drückt euer Kind „Hab ich gemacht!“; ihr bestätigt " +
            "unter „Heute“ oder per Telegram mit /ja 3 bzw. /nein 3 (die Nummer steht in der Meldung). Bei Ja gibt es Diamanten, bei Nein heißt es " +
            "freundlich „fast geschafft, schau nochmal nach“. Ausgeben kann euer Kind die Diamanten im Diamanten-Shop bei Franzi."),
      box,
      m.aufgaben.length < 12 ? knopf("+ Aufgabe", () => {
        m.aufgaben.push({ nr: Math.max(0, ...m.aufgaben.map((a) => a.nr)) + 1, text: "", symbol: "🧹", tage: [0, 1, 2, 3, 4, 5, 6], sterne: 1 });
        zeichne(); return Promise.resolve(); }, "leise", "") : null);
  }

  return {
    setzeDaten(neu) { d = neu; },
    fragenHeute,
    karteAufgaben,
    karteBrowser,
    karteEigenes,
    karteErstDann,
    karteFragen,
    nachrichtenFragen,
    karteFranzi,
    karteFranziLaerm,
    karteFranziLaune,
    karteHilfe,
    karteLesen,
    karteMeinTag,
    karteMeinTagZeiten,
    karteRanzen,
    karteShop,
    karteSprueche,
    karteSterne,
    meintagHeute,
  };
}
