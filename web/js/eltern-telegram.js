/* FernsehFranzi 9.0.5 – Eltern-Seite: Telegram (aus eltern-handy.js ausgelagert und neu aufgebaut).
 *
 * Oben der Stand auf einen Blick (welche Bots laufen, „Bot öffnen“, Testnachricht), darunter ein Reiter je Thema:
 * Kontakte · Klassenkiste · Befehle · Meldungen · Nachrichten · Bots. Ohne Bot führt die Seite Schritt für Schritt zum ersten.
 */
import { hole, sende, el } from "./gemeinsam.js";
import { zeige, einstellung, aktion, knopf, karte, hilfe, zeile, eingabe, zahl, uhr, schalter, auswahl } from "./eltern-helfer.js";

const geh = (tun) => () => { tun(); return Promise.resolve(); };
let offenerReiter = "";                                              /* bleibt beim Neuzeichnen stehen, ebenso aufgeklappte Kontakte */
const offen = new Set();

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
/* v9 P13: Warum kommen Knöpfe und Befehle nicht an? Der Server merkt es beim Abholen (409, 401); der Token steht nirgends. */
function telegramStoerung(d) {
  const box = el("div", { class: "eh-stoerung-box" }), eigener = Boolean(d.einstellungen.telegram?.eltern_token);
  const BOT = { familie: eigener ? "Familien-Bot" : "Bot", eltern: "Eltern-Bot" };
  const TEXT = {
    webhook: (n, s) => [`Euer ${n} ist noch mit einem anderen Dienst verbunden`, `Telegram schickt alles, was ihr dem ${n} schreibt oder antippt, an den Server „${s}“. ` +
      "Meldungen vom Fernseher kommen deshalb an, eure Antworten, Knöpfe und Befehle aber nicht. Der fremde Dienst liest mit.",
      [`Den ${n} beim fremden Dienst (${s}) trennen oder dort löschen. Oft ist das ein Bot-Baukasten.`,
       "In Telegram @BotFather öffnen, /revoke senden und den Bot wählen. Ihr bekommt einen neuen Token, der alte gilt nicht mehr.",
       "Den neuen Token hier unter „Bots“ eintragen. Danach „Jetzt prüfen“ antippen."]],
    doppelt: (n) => [`Euer ${n} wird von zwei Stellen gleichzeitig abgefragt`, "Ein zweites Gerät oder Programm benutzt denselben Token. Knöpfe und Befehle landen dann mal hier, mal dort.",
      ["Das zweite Programm beenden, oder bei @BotFather mit /revoke einen neuen Token holen und hier unter „Bots“ eintragen."]],
    token: (n) => [`Der Token vom ${n} gilt nicht mehr`, "Telegram lehnt die Anmeldung ab. Vielleicht wurde der Bot gelöscht oder ein neuer Token geholt.",
      ["In Telegram @BotFather öffnen, /mybots, den Bot wählen, „API Token“, und den Token hier unter „Bots“ eintragen."]],
  };
  const male = (nichtErreicht = null) => {
    const eintraege = Object.entries(d.telegram_stoerung || {}).filter(([bot, s]) => BOT[bot] && TEXT[s.grund]);
    const pruefen = d.einstellungen.telegram?.aktiv ? knopf("Jetzt prüfen", async () => {
      const a = await sende("/api/eltern/telegram-pruefen", {});
      d.telegram_stoerung = a.stoerungen; male(a.nicht_erreicht);
    }, "leise", "") : null;
    box.replaceChildren(...eintraege.map(([bot, s]) => {
      const [titel, text, schritte] = TEXT[s.grund](BOT[bot], s.server);
      return el("div", { class: "eh-stoerung", role: "alert", "data-bot": bot }, el("b", { text: "⚠️ " + titel }), el("p", { text }), el("ol", {}, ...schritte.map((x) => el("li", { text: x }))));
    }), ...(pruefen ? [el("div", { class: "eh-reihe eng eh-pruefen" }, el("span", { class: "eh-hilfe", text: nichtErreicht?.length ? "Telegram ist gerade nicht erreichbar. Bitte später noch einmal."
      : eintraege.length ? "" : nichtErreicht ? "✅ Alles in Ordnung. Kein fremder Dienst hängt am Bot." : "Kommen Knöpfe oder Befehle nicht an?" }), pruefen)] : []));
  };
  male();
  return box;
}
/* Eine kleine Unterhaltung als Beispiel, gezeichnet wie im Handy */
const blase = (von, zeilen, tasten = []) => el("div", { class: "tg-blase " + von },
  ...zeilen.map((z) => el("p", { text: z })),
  tasten.length ? el("div", { class: "tg-tasten" }, ...tasten.map((t) => el("span", { text: t }))) : null);
const handy = (titel, ...blasen) => el("figure", { class: "tg-handy" },
  el("figcaption", {}, el("b", { text: titel }), el("small", { text: "Beispiel" })), el("div", { class: "tg-verlauf" }, ...blasen));

export function seiteTelegram(d, { laden, geheZu, klangWahl, mediumZeigen }) {
  const t = d.einstellungen.telegram = Object.assign({ aktiv: false, token: "", chats: [], antworten: [] }, d.einstellungen.telegram || {});
  const speichernT = (opt) => einstellung("telegram", { ...t, antworten: t.antworten.filter((a) => a.trim()),
                                                        chats: t.chats.filter((c) => c.name.trim() && Number.isInteger(c.id)),
                                                        gruppen: (t.gruppen || []).filter((g) => g.name.trim() && g.mitglieder.length >= 2) }, opt);   /* 8.0.57: nur fertige Gruppen */
  const eltern = () => t.chats.filter((c) => c.eltern);
  const stoerung = Object.keys(d.telegram_stoerung || {}).length > 0;
  let s = null;                                                      /* /api/eltern/telegram-seite: Namen der Bots, Befehle, Klassenkiste */

  /* ------------------------------------------------------------ Kopf */
  const kopf = el("section", { class: "tg-kopf" });
  const kachel = (symbol, wert, text, reiter) => {
    const k = el("button", { class: "tg-kachel", type: "button" }, el("span", { text: symbol }), el("b", { text: wert }), el("small", { text }));
    k.addEventListener("click", () => waehle(reiter));
    return k;
  };
  function zeichneKopf() {
    const an = t.aktiv && t.token, kk = s?.klassenkiste;
    const oeffnen = (bot, text) => s?.bots?.[bot]?.adresse ? el("a", { class: "eh-knopf tg-hell", href: "https://t.me/" + s.bots[bot].adresse, target: "_blank", rel: "noopener noreferrer", text }) : null;
    kopf.className = "tg-kopf" + (an ? stoerung ? " warnt" : "" : " aus");
    kopf.replaceChildren(
      el("div", { class: "tg-kopf-oben" }, el("span", { class: "tg-logo", text: "✈️" }),
        el("div", {}, el("h2", { text: "Telegram" }),
          el("p", { text: !t.token ? "Noch kein Bot eingerichtet" : !t.aktiv ? "Ausgeschaltet" : stoerung ? "Knöpfe und Befehle kommen nicht an" : t.eltern_token ? "Läuft mit Familien-Bot und Eltern-Bot" : "Läuft" }))),
      ...(an ? [
        el("div", { class: "tg-kacheln" },
          kachel("👪", String(eltern().length), eltern().length === 1 ? "Elternteil" : "Eltern", "kontakte"),
          kachel("🧒", String(t.chats.length - eltern().length), "Freunde und Familie", "kontakte"),
          kachel("✉️", s ? `${s.gesendet} / ${s.grenze}` : "…", "Nachrichten heute", "nachrichten"),
          kachel("🏫", !kk ? "…" : kk.verbunden ? "Verbunden" : "Aus", "Klassenkiste", "schule")),
        el("div", { class: "eh-reihe" },
          oeffnen(t.eltern_token ? "eltern" : "familie", t.eltern_token ? "Eltern-Bot öffnen" : "Bot öffnen"),
          t.eltern_token ? oeffnen("familie", "Familien-Bot öffnen") : null)] : []));
  }

  /* ------------------------------------------------------------ Kontakte */
  const chatBox = el("div", { class: "eh-liste" });
  /* 4.3: je Kontakt Grenzen und Verlauf. Eltern dürfen alles; neue Kontakte (z. B. Freunde) starten streng. */
  const verlauf = Object.fromEntries((d.telegram_verlauf || []).map((v) => [v.id, v.nachrichten]));
  const kontaktKarte = (c, n) => {
    const schalterZeile = (text, feld, an) => zeile(text, schalter(c[feld], (wert) => { c[feld] = wert; speichernT({ sofort: true }); zeichneChats(); zeichneKopf(); }), an);
    const nachrichten = (verlauf[c.id] || []).slice().reverse().map((m) => el("div", { class: "eh-verlauf " + m.richtung },
      el("small", { text: `${m.richtung === "rein" ? "⬅" : "➡"} ${m.zeit.slice(8, 10)}.${m.zeit.slice(5, 7)}. ${m.zeit.slice(11, 16)}${m.wartet ? " · wartete bis nach der Sperrzeit" : ""}` }),
      el("div", { text: m.text }),
      /* 8.0.93: Sticker als Bild (vorher „▶ Abspielen“ ohne Datei = /medien/undefined), Medien nur mit Datei */
      m.medium?.art === "sticker" && m.medium.code ? el("img", { src: `/icons/${m.medium.code}.png`, class: "eh-tg-sticker", alt: "Sticker" })
        : m.medium?.datei ? knopf(m.medium.art === "foto" ? "📷 Foto ansehen" : `▶ Abspielen${m.medium.dauer ? ` (${m.medium.dauer} s)` : ""}`, () => mediumZeigen(m.medium), "chip", "") : null));
    const rechte = c.eltern ? ["darf alles", c.schule === false && "ohne Klassenkiste"]
      : [c.darf_schreiben ? "euer Kind darf antworten" : "euer Kind liest nur", c.medien && "mit Fotos", c.mitlesen && "ihr lest mit"];
    const box = el("details", { class: "eh-eintrag spalte tg-kontakt" },
      el("summary", {}, el("span", { class: "tg-bild", text: c.symbol || "💬" }), el("span", { class: "tg-wer" }, el("b", { text: c.name }), el("small", { text: rechte.filter(Boolean).join(" · ") }))),
      el("div", { class: "eh-reihe eng" },
        eingabe(c.symbol, (v, i) => { c.symbol = v.trim() || "💬"; speichernT({ feld: i }); }, { type: "text", maxlength: 8, class: "eh-symbol", "aria-label": "Symbol" }),
        eingabe(c.name, (v, i) => { c.name = v; speichernT({ feld: i }); }, { type: "text", maxlength: 30, class: "eh-breit", "aria-label": "Name" }),
        knopf("×", () => { if (!confirm(`${c.name} entfernen?`)) return Promise.resolve(); t.chats.splice(n, 1); zeichneChats(); speichernT({ sofort: true }); return Promise.resolve(); }, "rund", "")),
      el("small", { class: "eh-hilfe", text: `Chat ${c.id}` }),
      schalterZeile("Eltern (darf alles)", "eltern"),
      zeile("Klang bei Nachrichten", klangWahl(c.klang, (k) => { if (k) c.klang = k; else delete c.klang; speichernT({ sofort: true }); }, { art: "klingel" })),
      c.eltern ? null : schalterZeile("Kind darf schreiben", "darf_schreiben"),
      /* v9: Zu wem gehört dieser Freund? Nur bei mehreren Profilen eine Frage. Gilt für neue Nachrichten. */
      c.eltern || (d.empfaenger || []).length < 2 || !d.postfach?.[c.id] ? null
        : zeile("Schreibt mit", auswahl(d.empfaenger.map((p) => [p.id, p.name]), d.postfach[c.id], (v, s) =>
          aktion(s, () => sende("/api/eltern/postfach", { chat: c.id, profil: v }).then(() => { d.postfach[c.id] = v; }), "Gespeichert ✔"))),
      c.eltern || !c.darf_schreiben ? null : schalterZeile("Eigene Texte (Tastatur) erlaubt", "eigene_texte"),
      c.eltern ? null : schalterZeile("Fotos, Sprachnachrichten und Videos erlaubt", "medien"),
      c.eltern ? null : schalterZeile("In Sperrzeiten nur zählen (lesen und antworten erst danach)", "nur_freizeit"),
      /* 8.0.18: Mitlesen je Freund - ab Werk aus, beim Einschalten eine Warnung */
      c.eltern ? null : zeile("👀 Eltern lesen mit (Kopie per Telegram, Verlauf hier)", schalter(c.mitlesen === true, (an, sw) => {
        if (an && !confirm(`Mitlesen bei ${c.name} einschalten?\n\nIhr bekommt dann jede Nachricht zwischen eurem Kind und ${c.name} als Kopie. ` +
                           "Das ist ein Eingriff in die Privatsphäre eures Kindes – sprecht vorher mit ihm darüber. Zeitweise stumm: /stumm Name heute.")) { sw.checked = false; return; }
        c.mitlesen = an; speichernT({ sofort: true }); zeichneChats(); })),
      nachrichten.length ? el("details", { class: "eh-mehr" }, el("summary", { text: `Verlauf (${nachrichten.length})` }), ...nachrichten)
        : (!c.eltern && !c.mitlesen ? el("small", { class: "eh-hilfe", text: "Verlauf nicht sichtbar – Mitlesen ist aus." }) : null));
    box.open = offen.has(c.id);
    box.addEventListener("toggle", () => { if (box.open) offen.add(c.id); else offen.delete(c.id); });
    return box;
  };
  const bitte = (u) => el("div", { class: "eh-eintrag tg-neu" },
    el("div", { class: "eh-app-name" }, el("b", { text: `Neu: ${u.name}` }), el("small", { text: `„${u.text}“ · Chat ${u.id}` })),
    knopf("Erlauben", async () => {
      t.chats.push({ id: u.id, name: u.name, symbol: "💬", eltern: false, darf_schreiben: false, eigene_texte: false, nur_freizeit: true, medien: false,
                     mitlesen: false });
      zeichneChats(); zeichneKopf(); speichernT({ sofort: true });
    }, "chip", ""));
  const gruppe = (titel, chats) => chats.length ? [el("h4", { text: titel }), ...chats.map((c) => kontaktKarte(c, t.chats.indexOf(c)))] : [];
  const zeichneChats = () => chatBox.replaceChildren(
    ...(d.telegram_unbekannt || []).filter((u) => !t.chats.some((c) => c.id === u.id)).map(bitte),
    ...gruppe("Eltern", eltern()), ...gruppe("Freunde und Familie", t.chats.filter((c) => !c.eltern)),
    ...(t.chats.length ? [] : [el("p", { class: "eh-hilfe", text: "Noch niemand da. Schreibt dem Bot einmal „Hallo“ und ladet diese Seite neu." })]));
  zeichneChats();
  const kontakte = () => [karte("Kontakte",
    hilfe("Wer dem Bot zum ersten Mal schreibt, erscheint hier als „Neu“. Neue Kontakte dürfen erst nur schreiben. Ob euer Kind antworten darf, stellt ihr je Kontakt ein."),
    chatBox, knopf("Neu laden (neue Chats anzeigen)", () => laden(), "leise", "")), karte("Gruppen", gruppenBox(t, speichernT))];

  /* ------------------------------------------------------------ Klassenkiste */
  function schule() {
    const k = s?.klassenkiste, sc = d.schule;
    if (!k) return [karte("🏫 Klassenkiste", el("p", { class: "eh-hilfe", text: "Einen Moment …" }))];
    const zurSchule = (text, art) => knopf(text, geh(() => geheZu("lernen", "schule")), art, "");
    const bild = el("div", { class: "tg-beispiele" },
      handy("Alles auf einen Blick", blase("ich", ["/schule"]), blase("bot", ["🏫 Klassenkiste", "👧 Mia · Klasse 3b", "📚 2 Hausaufgaben offen", "🕗 Morgen: ab 08:00 Uhr, 5 Stunden", "📄 Ein Elternbrief wartet"],
        ["📚 Hausaufgaben", "🕗 Stundenplan", "💬 Gespräche (1)", "📄 Elternbriefe (1)"])),
      handy("Antworten mit Vorschau", blase("bot", ["💌 Persönliche Nachricht von Frau Beispiel"], ["💬 Lesen", "✍️ Antworten"]), blase("ich", ["Gern, ab 17 Uhr passt es."]),
        blase("bot", ["✉️ So geht es raus", "An Frau Beispiel", "Gern, ab 17 Uhr passt es."], ["✅ Senden", "✖ Verwerfen"])),
      handy("Krankmelden", blase("ich", ["/krank heute"]), blase("bot", ["🤒 Mia · heute", "Warum?"], ["Krankheit", "Arzttermin", "Familie", "Sonstiges"]), blase("bot", ["✅ Mia ist krankgemeldet."])));
    if (!k.verbunden) return [karte("🏫 Klassenkiste in Telegram",
      el("p", { class: "tg-satz", text: "Verbindet euer Eltern-Konto. Dann lest und beantwortet ihr alles aus der Schule direkt im Chat." }),
      k.abgelaufen ? el("p", { class: "eh-warnung", text: "Eure Anmeldung bei der Klassenkiste ist abgelaufen." }) : null,
      zurSchule("Eltern-Konto verbinden ›", "haupt"), bild)];
    const speichernS = () => einstellung("schule", Object.fromEntries(["aktiv", "tv_hinweis", "telegram", "morgen_check", "morgen_check_um", "klang", "klang_morgen"].map((f) => [f, sc[f]])), { sofort: true });
    return [
      karte("🏫 Klassenkiste in Telegram",
        el("p", { class: "tg-satz", text: `Verbunden als ${k.name || "Eltern-Konto"}. Tippt im Chat auf /schule, von dort geht alles mit Knöpfen.` }),
        el("h4", { text: "Wer darf sie im Chat benutzen?" }),
        ...eltern().map((c) => zeile(`${c.symbol} ${c.name}`, schalter(c.schule !== false, (an) => { c.schule = an; speichernT({ sofort: true }); }))),
        eltern().length ? null : el("p", { class: "eh-hilfe", text: "Noch kein Kontakt ist als „Eltern“ eingetragen." }),
        el("h4", { text: "Was soll sich melden?" }),
        zeile("Neue Hausaufgaben, Mitteilungen und Stundenausfall", schalter(sc.telegram, (an) => { sc.telegram = an; speichernS(); })),
        zeile("Persönliche Nachrichten, Elternbriefe und bestätigte Krankmeldungen", schalter(k.melden, async (an, c) => {
          try { k.melden = (await sende("/api/eltern/schule/konto-melden", { an })).konto.melden; zeige("Gespeichert ✔"); } catch (e) { c.checked = !an; zeige(e.message, true); }
        })),
        zeile(`Morgen-Check am Abend (${sc.morgen_check_um} Uhr)`, schalter(sc.morgen_check, (an) => { sc.morgen_check = an; speichernS(); })),
        sc.telegram ? null : el("p", { class: "eh-hilfe", text: "Solange der erste Schalter aus ist, meldet sich die Klassenkiste gar nicht in Telegram." }),
        el("div", { class: "eh-reihe" }, zurSchule("Zur Schul-Seite ›", "leise"))),
      karte("So sieht es aus", bild,
        el("ul", { class: "tg-punkte" }, ...["Eine Meldung nennt nur, wer geschrieben hat und worum es geht. Den Text schickt der Bot erst, wenn ihr ihn öffnet. Dann liegt er auch bei Telegram.",
          "Geöffnete Nachrichten gelten in der Klassenkiste als gelesen.", "Bevor etwas an die Schule geht, seht ihr es noch einmal und tippt auf „Senden“.",
          "Am Fernseher und bei eurem Kind erscheint davon nichts."].map((x) => el("li", { text: x }))))];
  }

  /* ------------------------------------------------------------ Befehle */
  function befehle() {
    if (!s) return [karte("Befehle", el("p", { class: "eh-hilfe", text: "Einen Moment …" }))];
    const gruppen = s.befehle.filter((g) => g.titel !== "Klassenkiste" || s.klassenkiste.verbunden);
    const kopiere = async (b) => {
      try { await navigator.clipboard.writeText(b); zeige("Kopiert ✔ Im Chat einfügen und senden"); }
      catch { zeige("Tippt im Chat: " + b); }                        /* ohne HTTPS gibt der Browser die Zwischenablage nicht frei */
    };
    const boxen = gruppen.map((g) => el("section", { class: "tg-befehle " + g.farbe }, el("h3", {}, el("span", { text: g.symbol }), el("span", { text: g.titel })),
      ...g.befehle.map((b) => {
        const k = el("button", { class: "tg-befehl", type: "button", title: "Kopieren" }, el("code", { text: b.befehl }), el("span", { text: b.text }));
        k.addEventListener("click", () => kopiere(b.befehl));
        return k;
      })));
    const leer = el("p", { class: "eh-hilfe", text: "Dazu gibt es keinen Befehl.", hidden: true });
    const suche = eingabe("", (v) => {
      const w = v.trim().toLowerCase();
      for (const box of boxen) {
        const zeilen = [...box.querySelectorAll(".tg-befehl")];
        zeilen.forEach((z) => { z.hidden = !z.textContent.toLowerCase().includes(w) && !box.querySelector("h3").textContent.toLowerCase().includes(w); });
        box.hidden = zeilen.every((z) => z.hidden);
      }
      leer.hidden = !boxen.every((b) => b.hidden);
    }, { type: "search", class: "eh-breit", placeholder: "Befehl suchen, zum Beispiel: Hausaufgaben", "aria-label": "Befehl suchen" });
    return [el("div", { class: "tg-suche" }, suche, el("p", { class: "eh-hilfe", text: "Im Chat zeigt euch die Taste „/“ alle Befehle. Hier kopiert ihr einen mit einem Tipp." })), leer,
      el("div", { class: "tg-befehl-gruppen" }, ...boxen)];
  }

  /* ------------------------------------------------------------ Meldungen */
  function meldungen() {
    const e = eltern(), arten = Object.entries(d.telegram_meldungen || {});
    const an = (c, art) => (c.meldungen || {})[art] !== false;
    return [karte("Wer bekommt was?",
      e.length ? el("div", { class: "tg-tabelle", style: `--spalten:${e.length}` },
        el("div", { class: "tg-reihe kopf" }, el("span"), ...e.map((c) => el("b", { text: c.name }))),
        ...arten.map(([art, text]) => el("div", { class: "tg-reihe" }, el("span", { text }), ...e.map((c) => {
          const x = schalter(an(c, art), (wert) => { c.meldungen = { ...(c.meldungen || {}), [art]: wert }; speichernT({ sofort: true }); });
          x.setAttribute("aria-label", `${text}: ${c.name}`);
          return x;
        })))) : el("p", { class: "eh-hilfe", text: "Noch kein Kontakt ist als „Eltern“ eingetragen." }),
      zeile("Tagesbericht um", uhr(t.bericht_uhr || "19:30", (v, i) => { t.bericht_uhr = v; speichernT({ feld: i }); })),
      hilfe("Fragen eures Kindes und unbekannte Absender kommen mit Knöpfen. Wer zuerst tippt, entscheidet; bei den anderen Eltern steht dann das Ergebnis."))];
  }

  /* ------------------------------------------------------------ Nachrichten des Kindes */
  function nachrichten() {
    const box = el("div", { class: "eh-liste" });
    const male = () => box.replaceChildren(...t.antworten.map((a, n) => el("div", { class: "eh-reihe eng" },
      eingabe(a, (v, i) => { t.antworten[n] = v; speichernT({ feld: i }); }, { type: "text", maxlength: 60, class: "eh-breit" }),
      knopf("×", geh(() => { t.antworten.splice(n, 1); male(); speichernT({ sofort: true }); }), "rund", ""))));
    male();
    return [
      karte("Nachrichten eures Kindes",
        zeile("Nachrichten am Tag", zahl(t.senden_pro_tag || 60, 10, 300, (v, i) => { t.senden_pro_tag = v; speichernT({ feld: i }); })),
        zeile("Eigene Texte erlauben (Tastatur)", schalter(t.eigene_texte !== false, (an) => { t.eigene_texte = an; speichernT({ sofort: true }); })),
        zeile("Nachrichten in Sperrzeiten ohne Ton (Eltern-Nachrichten kommen trotzdem an)", schalter(t.sperrzeit_still !== false, (an) => { t.sperrzeit_still = an; speichernT({ sofort: true }); })),
        hilfe("Am Fernseher steht „✉️ 12 / 60 heute“. Mehr für heute: /mehr 20 im Chat mit dem Bot.")),
      karte("Fertige Antworten", hilfe("Diese Sätze tippt euer Kind am Fernseher einfach an."), box,
        t.antworten.length < 12 ? knopf("+ Antwort", geh(() => { t.antworten.push(""); male(); }), "leise", "") : null)];
  }

  /* ------------------------------------------------------------ Bots */
  const tokenFeld = (feld, platz) => eingabe(t[feld] || "", (v, i) => { t[feld] = v.trim(); speichernT({ feld: i }); zeichneKopf(); }, { type: "password", class: "eh-breit", autocomplete: "off", placeholder: platz });
  const schritt = (fertig, nr, titel, ...inhalt) => el("li", { class: fertig ? "fertig" : "" }, el("span", { class: "tg-nr", text: fertig ? "✔" : String(nr) }), el("div", {}, el("b", { text: titel }), ...inhalt));
  const einrichten = () => karte("Euer Bot",
    el("ol", { class: "tg-schritte" },
      schritt(Boolean(t.token), 1, "Bot anlegen", el("p", { text: "In Telegram @BotFather öffnen, /newbot senden, einen Namen vergeben und den Token kopieren." }),
        el("a", { class: "eh-knopf leise", href: "https://t.me/BotFather", target: "_blank", rel: "noopener noreferrer", text: "@BotFather öffnen" })),
      schritt(Boolean(t.token), 2, "Token eintragen", el("div", { class: "eh-feld" }, el("span", { text: "Bot-Token (wird danach nicht mehr angezeigt)" }), tokenFeld("token", "123456:ABC…"))),
      schritt(Boolean(t.aktiv), 3, "Einschalten", zeile("Telegram an", schalter(t.aktiv, (an) => { t.aktiv = an; speichernT({ sofort: true }); zeichneKopf(); if (an) setTimeout(laden, 1500); }))),
      schritt(t.chats.length > 0, 4, "„Hallo“ schreiben", el("p", { text: "Jeder aus der Familie schreibt dem Bot einmal. Danach erscheint er unter „Kontakte“, dort tippt ihr auf „Erlauben“ und schaltet bei euch „Eltern“ ein." })),
      schritt(Boolean(t.eltern_token), 5, "Eigener Eltern-Bot (freiwillig)", el("p", { text: "Mit einem zweiten Bot trennt ihr beides: Meldungen, Knöpfe und Befehle kommen in den Eltern-Bot, im Familien-Bot schreibt ihr nur mit eurem Kind. " +
        "Legt ihn genauso an und schreibt ihm einmal /start." }),
        el("div", { class: "eh-feld" }, el("span", { text: "Token des Eltern-Bots (wird danach nicht mehr angezeigt)" }), tokenFeld("eltern_token", "leer = kein eigener Eltern-Bot")))));
  const bots = () => [einrichten(), t.aktiv && eltern().length ? karte("Kommt alles an?", el("p", { class: "tg-satz", text: "Schickt euch eine Testnachricht." }),
    el("div", { class: "eh-reihe" }, ...eltern().map((c) => knopf(`An ${c.name}`, async () => { await sende("/api/eltern/telegram-probe", { chat: c.id }); }, "leise", "Verschickt ✔ Schaut aufs Handy")))) : null];

  /* ------------------------------------------------------------ Reiter */
  const REITER = [["kontakte", "👪", "Kontakte", kontakte], ["schule", "🏫", "Klassenkiste", schule], ["befehle", "⌨️", "Befehle", befehle],
                  ["meldungen", "🔔", "Meldungen", meldungen], ["nachrichten", "✉️", "Nachrichten", nachrichten], ["bots", "🤖", "Bots", bots]];
  const leiste = el("div", { class: "tg-reiter", role: "tablist", "aria-label": "Telegram" }), inhalt = el("div", { class: "tg-inhalt", role: "tabpanel" });
  const reiterKnoepfe = REITER.map(([id, symbol, name]) => {
    const k = el("button", { type: "button", role: "tab", "data-reiter": id }, el("span", { text: symbol }), el("span", { text: name }));
    k.addEventListener("click", () => waehle(id));
    return k;
  });
  leiste.append(...reiterKnoepfe);
  function waehle(id) {
    offenerReiter = id;
    reiterKnoepfe.forEach((k) => {
      const an = k.dataset.reiter === id;
      k.classList.toggle("an", an);
      k.setAttribute("aria-selected", String(an));
      if (an && k.offsetParent) leiste.scrollTo({ left: k.offsetLeft - 40, behavior: "smooth" });
    });
    inhalt.replaceChildren(...REITER.find((r) => r[0] === id)[3]().filter(Boolean));
  }
  zeichneKopf();
  waehle(!t.token || !t.aktiv ? "bots" : offenerReiter || "kontakte");
  const seite = el("div", { class: "tg-seite" }, kopf, telegramStoerung(d), leiste, inhalt);
  /* Die Eltern-Seite baut alle Karten auf Vorrat. Gefragt wird erst, wenn diese wirklich zu sehen ist. */
  requestAnimationFrame(() => seite.isConnected && hole("/api/eltern/telegram-seite").then((a) => { s = a.seite; zeichneKopf(); if (["schule", "befehle"].includes(offenerReiter)) waehle(offenerReiter); })
    .catch((e) => console.warn("[telegram]", e.message)));
  return seite;
}
