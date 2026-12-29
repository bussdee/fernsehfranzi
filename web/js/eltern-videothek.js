/* FernsehFranzi 9 - Eltern-Seite „Videothek“: Wochenübersicht, Film-Archiv, Serien, Wochenpaket, Ausleihe, freies Archiv und einzelne Titel.
 * Alles gilt für die Person, die oben auf der Eltern-Seite gewählt ist. Rechnen und Prüfen macht der Server (videothek.py). */
import { hole, sende, el } from "./gemeinsam.js";
import { fernseherAnsehen } from "./eltern-ausprobieren.js";
import { TAGE, speichere, karte, hilfe, knopf, zeile, zahl, uhr, schalter, segment, auswahl, unterseiten } from "./eltern-helfer.js";

const TAG_LANG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"];
const ART = { standard: "💎 ausgeliehen", premium: "✨ Premium", archiv: "📚 Archiv", andere: "📺 andere App" };
const std = (min) => (min >= 60 ? `${Math.floor(min / 60)} Std. ${min % 60 ? `${min % 60} Min.` : ""}`.trim() : `${min} Min.`);
const viele = (n, eins, mehr) => `${n} ${n === 1 ? eins : mehr}`;
const datum = (iso) => { const [, m, t] = iso.slice(0, 10).split("-"); return `${+t}.${+m}.`; };

/** freigeben, infos: Karten der Eltern-Seite (Filme freigeben, Cover), die hier als eigene Reiter stehen */
export function karteVideothek({ geheZu, freigeben = [], infos = [] }) {
  const box = el("div", { class: "eh-videothek" }, ...unterseiten("videothek", [["angebot", "🍿 Angebot", karte("🍿 Videothek", el("p", { class: "eh-hilfe", text: "Wird geladen …" }))],
    ["freigeben", "✅ Freigeben", freigeben], ["infos", "🖼️ Cover & Infos", infos]]));
  let v = null, wocheKarte = null, zurueck = 0, suche = "", wahl = null, entwurf = null;
  const titelOffen = new Set();

  const laden = () => hole("/api/eltern/videothek").then((r) => { v = r; malen(); }).catch((f) => box.replaceChildren(el("p", { class: "eh-hinweis-warn", text: "⚠️ " + f.message }), knopf("Noch einmal", laden, "leise", "")));
  /** Einzelnes Feld speichern. neu: die Seite danach neu zeichnen (nur, wenn sich sichtbare Karten ändern) */
  const setze = (angaben, { neu = false, feld = null, sofort = false } = {}) => speichere("videothek:" + JSON.stringify(Object.keys(angaben)) + Object.keys(Object.values(angaben)[0] || {}), () =>
    sende("/api/eltern/videothek", angaben).then((r) => { v = r; if (neu) malen(); }), { feld, sofort: sofort || neu });
  const paket = (angaben) => sende("/api/eltern/videothek-paket", angaben).then((r) => { v = r; wahl = null; malen(); });

  function malen() {
    const erwachsen = v.stufe === "erwachsen";
    box.replaceChildren(...[
      v.umstieg ? umstieg() : null,
      !v.ordner ? karte("🍿 Videothek", el("p", { class: "eh-hinweis-warn", text: "Es ist noch kein Film-Ordner eingetragen." }), knopf("Ordner eintragen ›", () => { geheZu("medien", "videothek", "freigeben"); return Promise.resolve(); }, "", "")) : null,
      ...unterseiten("videothek", [                                          /* 9.1.1: Reiter statt einer langen Seite */
        ["angebot", "🍿 Angebot", erwachsen ? [ansehen(), archiv(true), ende()] : [ansehen(), filmArchiv(), archiv(false)]],
        ["pakete", "📦 Pakete", erwachsen ? [] : [v.paket_an ? wochenpaket() : null, filmpakete()]],
        ["freigeben", "✅ Freigeben", freigeben],
        ["regeln", "💎 Regeln", erwachsen ? [] : [ausleihe(), premium(), ende()]],
        ["titel", "🎬 Einzelne Titel", titel(erwachsen)],
        ["infos", "🖼️ Cover & Infos", infos],
        ["woche", "📊 Geschaut", wocheKarte = wocheKarte || woche()]])].filter(Boolean));
    if (v.scan) setTimeout(() => { if (box.isConnected) laden(); }, 5000);
  }

  function umstieg() {
    return el("section", { class: "eh-karte eh-vt-neu" }, el("h3", { text: "🍿 Neu: die Videothek" }),
      el("p", { text: `Filme leiht euer Kind jetzt für Diamanten aus: höchstens ${v.einstellungen.woche_max} in der Woche und ${v.einstellungen.tag_max} am Tag. Das freie Archiv ist dafür ausgeschaltet.` }),
      el("p", { text: "Es ist nichts gelöscht. Freigaben, Merkliste und angefangene Filme sind noch da. Mit dem Schalter „Freies Archiv“ ist alles wie vorher." }),
      knopf("Verstanden", () => sende("/api/eltern/videothek-gelesen", {}).then(() => { v.umstieg = false; malen(); }), "haupt", ""));
  }

  /** 9.0.8: Die Videothek so ansehen, wie sie am Fernseher aussieht */
  const ansehen = () => el("div", { class: "eh-reihe" }, el("button", { type: "button", class: "eh-knopf haupt", text: "▶ So sieht es euer Kind", onclick: () => fernseherAnsehen("archiv-video", "Videothek") }));

  /* ------------------------------------------------ Film-Archiv (9.0.8) */
  function filmArchiv() {
    const a = v.einstellungen.film_archiv, n = v.film_archiv, feld = (name) => (w, i) => setze({ film_archiv: { [name]: w } }, { feld: i });
    return karte("🎞️ Film-Archiv", hilfe("Alle freigegebenen Filme stehen am Fernseher unter „Filme“, sortiert nach euren Ordnern. Euer Kind leiht jeden Film einzeln und sieht ihn einmal an, innerhalb von 48 Stunden ab dem Start. Der Film kostet keine Bildschirmzeit und zählt nicht zu den Ausleihen der Woche. Sperrzeiten gelten weiter."),
      zeile("Film-Archiv anbieten", schalter(a.an, (an) => setze({ film_archiv: { an } }, { neu: true }))),
      el("p", { class: "eh-hilfe", text: `${viele(n.filme, "Film", "Filme")} ${a.an ? "zum Ausleihen" : "wären dabei"}.` + (n.zu_alt ? ` ${viele(n.zu_alt, "Film fehlt", "Filme fehlen")}, weil die FSK über eurer Grenze liegt (ab ${v.einstellungen.alter}).` : "") }),
      ...(a.an ? [v.einstellungen.diamanten ? zeile("Preis je Film 💎", zahl(a.preis, 0, 1000, feld("preis"))) : null, zeile("Filme am Tag, höchstens (0 = egal)", zahl(a.tag, 0, 20, feld("tag"))),
        hilfe("Einen anderen Preis für einzelne Filme oder ganze Ordner tragt ihr unten bei „Einzelne Filme und Serien“ ein. Im Wochenpaket gilt der Preis unter „Ausleihen“, so ist das Paket das Sonderangebot.")] : []));
  }

  /* ------------------------------------------------ Wochenübersicht */
  function woche() {
    const inhalt = el("div", {}, el("p", { class: "eh-hilfe", text: "Wird geladen …" }));
    const zeigen = () => hole("/api/eltern/videothek-woche?zurueck=" + zurueck).then((w) => {
      const vor = knopf("‹", () => { zurueck++; return zeigen(); }, "leise", ""), nach = knopf("›", () => { zurueck--; return zeigen(); }, "leise", "");
      vor.setAttribute("aria-label", "Woche davor"); nach.setAttribute("aria-label", "Woche danach");
      vor.disabled = zurueck >= 9; nach.disabled = !zurueck;
      const hoch = Math.max(60, ...w.tage.map((t) => t.min)), arten = Object.entries(w.arten).filter(([, m]) => m);
      inhalt.replaceChildren(...[el("div", { class: "eh-reihe eng eh-vt-woche-kopf" }, vor, el("b", { text: zurueck === 0 ? "Diese Woche" : zurueck === 1 ? "Letzte Woche" : `Woche ab ${datum(w.von)}` }), nach),
        el("p", { class: "eh-vt-summe" }, el("b", { text: std(w.min) }), ` geschaut · ${viele(w.leihen.filter((x) => x.zustand !== "zurueck" && x.zustand !== "fehlt").length, "Ausleihe", "Ausleihen")} · ${w.diamanten} 💎`),
        arten.length > 1 ? el("p", { class: "eh-hilfe", text: arten.map(([a, m]) => `${ART[a]}: ${std(m)}`).join(" · ") }) : null,
        el("div", { class: "eh-vt-tage" }, ...w.tage.map((t, i) => el("details", { class: "eh-vt-tag" + (t.min ? "" : " leer") },
          el("summary", {}, el("span", { text: TAGE[i] }), el("i", {}, el("i", { style: `width:${t.min / hoch * 100}%` })), el("b", { text: t.min ? std(t.min) : "–" })),
          ...t.titel.map((x) => el("p", {}, el("span", { text: x.name + (x.teile > 1 ? ` (${x.teile} Folgen)` : "") }), el("small", { text: `${ART[x.art]} · ${std(x.min)}` }))))))].filter(Boolean));
    }).catch((f) => inhalt.replaceChildren(el("p", { class: "eh-hinweis-warn", text: "⚠️ " + f.message })));
    zeigen();
    return karte("📊 Was wurde geschaut?", hilfe("Gezählt wird nur, was wirklich lief, keine Pausen. Auf einen Tag tippen zeigt die Titel."), inhalt);
  }

  /* ------------------------------------------------ Wochenpaket */
  const passend = () => v.titel.filter((t) => t.modus === "paket");
  function wochenpaket() {
    const e = v.einstellungen, vor = v.vorschlag, d = new Date(v.wechsel), wann = `${TAG_LANG[(d.getDay() + 6) % 7]}, ${datum(v.wechsel)} um ${d.toTimeString().slice(0, 5)} Uhr`;
    const name = new Map(v.titel.map((t) => [t.pfad, t.name]));
    const liste = (pfade) => el("div", { class: "eh-liste" }, ...pfade.map((p) => el("div", { class: "eh-eintrag" }, el("span", { text: name.get(p) || p }))));
    const teile = [];
    if (wahl) return auswaehlen();
    if (vor) {
      teile.push(el("div", { class: "eh-eintrag spalte eh-vt-vorschlag" }, el("b", { text: vor.ok ? "Nächste Woche (bestätigt ✔)" : v.paket ? "Vorschlag für die nächste Woche" : "Vorschlag für das erste Paket" }), liste(vor.titel),
        el("div", { class: "eh-reihe" }, vor.ok ? null : knopf("So übernehmen", () => paket({ aktion: "ja" }), "haupt", "Wochenpaket bestätigt ✔"), knopf("Ändern", () => { wahl = { aktiv: false, titel: new Set(vor.titel) }; malen(); return Promise.resolve(); }, "leise", ""),
          knopf("Andere vorschlagen", () => paket({ aktion: "neu" }), "leise", ""))));
    } else if (!v.paket) {
      teile.push(el("p", { class: "eh-hinweis-warn", text: v.scan ? "Die Filme werden gerade gelesen. Danach kommt der erste Vorschlag." : passend().length ? "Es gibt noch kein Wochenpaket. Wählt die Filme selbst aus." : "Es sind noch keine Filme freigegeben." }),
        passend().length ? knopf("Filme auswählen", () => { wahl = { aktiv: false, titel: new Set() }; malen(); return Promise.resolve(); }, "", "") : knopf("Filme freigeben ›", () => { geheZu("medien", "videothek", "freigeben"); return Promise.resolve(); }, "", ""));
    }
    if (v.paket) {
      teile.push(el("div", { class: "eh-eintrag spalte" }, el("b", { text: "Diese Woche" }), liste(v.paket.titel),
        el("div", { class: "eh-reihe" }, knopf("Ändern", () => { wahl = { aktiv: true, titel: new Set(v.paket.titel) }; malen(); return Promise.resolve(); }, "leise", ""))));
    }
    const p = (feld, neu) => (w, i) => setze({ paket: { [feld]: w } }, { feld: i instanceof Element ? i : null, neu });
    teile.push(zeile("Automatik (ohne Bestätigung)", schalter(e.paket.automatik, p("automatik", true))), zeile("Filme und Serien im Paket", zahl(e.paket.groesse, 1, 30, p("groesse"))),
      zeile("Neues Paket am", auswahl(TAG_LANG.map((t, i) => [i, t]), e.paket.tag, (w) => p("tag", true)(+w))), zeile("um", uhr(e.paket.zeit, p("zeit"))));
    return karte("📦 Wochenpaket", hilfe("Aus diesen Filmen darf euer Kind in der Woche ausleihen. Der Fernseher schlägt sie vor, ihr bestätigt mit einem Tipp. Ohne Bestätigung bleibt das alte Paket. Mit der Automatik gilt der Vorschlag von selbst, dann aber nur Titel mit eingetragenem Alter. Bereits Ausgeliehenes bleibt beim Wechsel erhalten."),
      el("p", { class: "eh-hilfe", text: `Nächster Wechsel: ${wann}` }), ...teile);
  }
  const ordnerName = (pfad) => v.kategorien.find((k) => k.pfad === pfad)?.name || pfad.split("/").pop() || "Ohne Ordner";
  const alterText = (t) => (t.alter !== null ? `ab ${t.alter}` : t.fsk !== null && t.fsk !== undefined ? `FSK ${t.fsk}` : "Alter fehlt");
  /** Liste nach Ordnern, jeder Ordner zum Aufklappen, nichts abgeschnitten. eintrag(t) baut eine Zeile, vorne(pfad) etwas über den Titeln */
  function nachOrdnern(liste, titel, offen, eintrag, vorne = null, zusatz = null) {
    const gruppen = new Map();
    for (const t of titel) { if (!gruppen.has(t.gruppe)) gruppen.set(t.gruppe, []); gruppen.get(t.gruppe).push(t); }
    const namen = [...gruppen.keys()].sort((a, b) => (a === "") - (b === "") || ordnerName(a).localeCompare(ordnerName(b), "de"));
    liste.replaceChildren(...namen.map((g) => {
      const darin = gruppen.get(g), klein = el("small");
      const d = el("details", { class: "eh-mt-gruppe eh-vt-ordner" }, el("summary", {}, el("span", { text: `📁 ${ordnerName(g)}` }), klein));
      const stand = () => { klein.textContent = zusatz ? zusatz(darin) : viele(darin.length, "Titel", "Titel"); };
      const fuellen = () => { if (d.children.length === 1) d.append(el("div", { class: "eh-liste" }, ...[g && vorne ? vorne(g) : null, ...darin.map((t) => eintrag(t, stand))].filter(Boolean))); };
      d.addEventListener("toggle", () => { if (d.open) { offen.add(g); fuellen(); } else offen.delete(g); });
      stand();
      if (offen.has(g) || namen.length === 1) { d.open = true; fuellen(); }
      return d;
    }));
    if (!namen.length) liste.replaceChildren(el("p", { class: "eh-hilfe", text: "Nichts gefunden." }));
  }
  /** Filme auswählen (Wochenpaket, Film-Paket): Suche, Ordner, Schalter je Titel */
  function filmWahl(titel, menge, geaendert) {
    const filter = el("input", { type: "search", class: "eh-breit", placeholder: "Film suchen", "aria-label": "Film suchen" }), liste = el("div", { class: "eh-liste eh-vt-wahl" }), offen = new Set();
    const zeichnen = () => {
      const w = filter.value.trim().toLowerCase(), t = titel.filter((x) => x.name.toLowerCase().includes(w));
      nachOrdnern(liste, t, w ? new Set(t.map((x) => x.gruppe)) : offen, (x, stand) => zeile(`${x.name} · ${alterText(x)}`, schalter(menge.has(x.pfad), (an) => { if (an) menge.add(x.pfad); else menge.delete(x.pfad); stand(); geaendert(); })),
        null, (darin) => { const n = darin.filter((x) => menge.has(x.pfad)).length; return (n ? `${n} gewählt · ` : "") + viele(darin.length, "Titel", "Titel"); });
    };
    filter.addEventListener("input", zeichnen);
    zeichnen();
    return [filter, liste];
  }
  function auswaehlen() {
    const stand = el("b"), zaehlen = () => { stand.textContent = `${viele(wahl.titel.size, "Titel", "Titel")} gewählt`; };
    zaehlen();
    return karte(wahl.aktiv ? "📦 Paket dieser Woche ändern" : "📦 Wochenpaket auswählen", stand, ...filmWahl(passend(), wahl.titel, zaehlen),
      el("div", { class: "eh-reihe" }, knopf("Speichern", () => paket({ aktion: "ja", titel: [...wahl.titel], aktiv: wahl.aktiv }), "haupt", "Wochenpaket gespeichert ✔"), knopf("Abbrechen", () => { wahl = null; malen(); return Promise.resolve(); }, "leise", "")));
  }

  /* ------------------------------------------------ Film-Pakete für besondere Tage */
  const aktionSenden = (angaben) => sende("/api/eltern/videothek-aktion", angaben).then((r) => { v = r; entwurf = null; malen(); });
  const tagPlus = (iso, n) => { const d = new Date(iso + "T12:00"); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
  function filmpakete() {
    if (entwurf) return entwurfKarte();
    const STAND = { "läuft": "gibt es gerade", kommt: "kommt", ausgeliehen: "ausgeliehen ✔", vorbei: "vorbei" };
    const zeilen = (v.aktionen || []).map((a) => el("div", { class: "eh-eintrag spalte" }, el("b", { text: `${a.symbol} ${a.name}` }),
      el("p", { class: "eh-hilfe", text: `${STAND[a.stand]} · ${a.von === a.bis ? datum(a.von) : `${datum(a.von)} bis ${datum(a.bis)}`} · ${viele(a.titel.length, "Film", "Filme")} für ${a.preis} 💎` }),
      el("p", { class: "eh-hilfe", text: a.namen.join(", ") }),
      el("div", { class: "eh-reihe" }, a.stand === "ausgeliehen" ? null : knopf(a.stand === "vorbei" ? "Noch einmal anbieten" : "Ändern", () => {
        const neu = a.stand === "vorbei"; entwurf = { ...a, titel: new Set(a.titel), ...(neu ? { von: v.heute, bis: v.heute } : {}) }; malen(); return Promise.resolve(); }, "leise", ""),
        knopf("Löschen", () => (confirm(`Film-Paket „${a.name}“ löschen? Schon Ausgeliehenes bleibt.`) ? aktionSenden({ loeschen: a.id }) : Promise.resolve()), "leise", ""))));
    return karte("🎁 Film-Pakete für besondere Tage", hilfe("Mehrere Filme zu einem Preis, zum Beispiel für Weihnachten, einen Geburtstag oder die Ferien. Am Fernseher steht das Paket an diesen Tagen ganz oben in der Videothek. Es zählt nicht zu den Ausleihen der Woche."),
      ...zeilen, el("div", { class: "eh-reihe eh-vt-dazu" }, knopf("＋ Neues Film-Paket", () => { entwurf = { name: "", symbol: v.symbole[0], titel: new Set(), preis: null, tag: 2, von: v.heute, bis: tagPlus(v.heute, 2) }; malen(); return Promise.resolve(); }, "haupt", "")));
  }
  function entwurfKarte() {
    const x = entwurf, stand = el("b"), rechnung = el("p", { class: "eh-hilfe" }), filme = passend().filter((t) => t.typ === "film");
    const preis = zahl(x.preis ?? "", 0, 5000, (w) => { x.preis = w; });
    const einzeln = () => [...x.titel].reduce((s, p) => s + (v.eigene.titel?.[p]?.preis ?? v.einstellungen.preis), 0);
    const zaehlen = () => { stand.textContent = `${viele(x.titel.size, "Film", "Filme")} gewählt (2 bis 12)`; rechnung.textContent = x.titel.size ? `Einzeln würden sie zusammen ${einzeln()} 💎 kosten.` : ""; preis.placeholder = Math.round(einzeln() * 0.7) || ""; };
    zaehlen();
    const tag = (feld, wort) => { const i = el("input", { type: "date", value: x[feld], min: v.heute, "aria-label": wort }); i.addEventListener("change", () => { if (i.value) x[feld] = i.value; }); return zeile(wort, i); };
    const name = el("input", { type: "text", maxlength: 30, value: x.name, placeholder: "z. B. Weihnachtskino", class: "eh-breit", "aria-label": "Name des Pakets" });
    name.addEventListener("input", () => { x.name = name.value; });
    return karte(x.id ? "🎁 Film-Paket ändern" : "🎁 Neues Film-Paket", el("div", { class: "eh-reihe eng" }, auswahl(v.symbole.map((s) => [s, s]), x.symbol, (w) => { x.symbol = w; }), name),
      tag("von", "Erster Tag"), tag("bis", "Letzter Tag"), stand, ...filmWahl(filme, x.titel, zaehlen), rechnung,
      v.einstellungen.diamanten ? zeile("Preis für alle zusammen 💎", preis) : null, zeile("Filme daraus am Tag, höchstens", zahl(x.tag, 1, 12, (w) => { x.tag = w; })),
      el("div", { class: "eh-reihe" }, knopf("Speichern", () => aktionSenden({ aktion: { ...(x.id ? { id: x.id } : {}), name: x.name, symbol: x.symbol, titel: [...x.titel], tag: x.tag, von: x.von, bis: x.bis,
        preis: x.preis ?? (v.einstellungen.diamanten ? Math.round(einzeln() * 0.7) : 0) } }), "haupt", "Film-Paket gespeichert ✔"), knopf("Abbrechen", () => { entwurf = null; malen(); return Promise.resolve(); }, "leise", "")));
  }

  /* ------------------------------------------------ Regeln */
  function ausleihe() {
    const e = v.einstellungen, feld = (name) => (w, i) => setze({ [name]: w }, { feld: i });
    return karte("💎 Ausleihen", hilfe("Diese Regeln gelten für das Wochenpaket. Ein Film wird einmal bezahlt und darf dann 48 Stunden lang geschaut werden, gerechnet ab dem Start. Vor dem Start kann euer Kind ihn zurückgeben und bekommt alles wieder. Eine Serie wird mit mehreren Folgen am Stück ausgeliehen, zusammen etwa so lang wie ein Film; das zählt wie ein Film."),
      zeile("Kostet Diamanten", schalter(e.diamanten, (an) => setze({ diamanten: an }, { neu: true }))), e.diamanten ? zeile("Preis für einen Film", zahl(e.preis, 0, 1000, feld("preis"))) : null,
      zeile("Ausleihen je Woche", zahl(e.woche_max, 0, 21, feld("woche_max"))), zeile("Höchstens am Tag", zahl(e.tag_max, 1, 5, feld("tag_max"))), zeile("Serie: Minuten je Ausleihe", zahl(e.folgen_min, 20, 240, feld("folgen_min"))),
      zeile("Filme bis", auswahl(v.alter_auswahl.map((a) => [a, `ab ${a} Jahren`]), e.alter, (w) => setze({ alter: +w }, { neu: true }))),
      v.leihen.some((x) => x.weg !== "ganz") ? el("p", { class: "eh-hilfe", text: "Gerade ausgeliehen: " + v.leihen.filter((x) => x.weg !== "ganz").map((x) => x.name + (x.weg === "folge" ? ` (${x.teile[0].name})` : "")).join(", ") }) : null);
  }
  function archiv(erwachsen) {
    const e = v.einstellungen, m = e.archiv_min || {};
    if (erwachsen) return null;
    const grenze = (name, text) => {
      const an = m[name] !== null && m[name] !== undefined;
      return [zeile(text, schalter(an, (x) => setze({ archiv_min: { [name]: x ? (name === "frei" ? 90 : 45) : null } }, { neu: true }))), an ? zeile("Minuten", zahl(m[name], 0, 1440, (w, i) => setze({ archiv_min: { [name]: w } }, { feld: i }))) : null];
    };
    return karte("📚 Freies Archiv", hilfe("Ist es an, darf euer Kind freigegebene Filme ohne Diamanten schauen, so oft es will, innerhalb der Bildschirmzeit und der Tagesgrenze hier. Ist es aus, gibt es nur das Wochenpaket. Freigaben, Merkliste und angefangene Filme bleiben dabei immer erhalten."),
      zeile("Freies Archiv", schalter(e.archiv, (an) => setze({ archiv: an }, { neu: true }))),
      ...(e.archiv ? [...grenze("schultag", "Tagesgrenze an Schultagen"), ...grenze("frei", "Tagesgrenze an freien Tagen"),
        zeile("Filme sind", segment([["archiv", "im Archiv"], ["paket", "im Paket"]], e.vorgabe.film, (w) => setze({ vorgabe: { film: w } }, { neu: true }))),
        zeile("Serien sind", segment([["archiv", "im Archiv"], ["paket", "im Paket"]], e.vorgabe.serie, (w) => setze({ vorgabe: { serie: w } }, { neu: true })))] : []));
  }
  function premium() {
    const p = v.einstellungen.premium, feld = (name) => (w, i) => setze({ premium: { [name]: w } }, { feld: i });
    return karte("✨ Premium", hilfe("Eine Premium-Ausleihe darf auch in der Sperrzeit laufen: von Freitagabend bis Sonntagmittag, in den Ferien und an Feiertagen. Der Film muss vorher ausgeliehen sein. Sonst ist die Videothek in der Sperrzeit zu, auch zum Stöbern. Vor einem Schultag gilt abends wieder die normale Sperrzeit. Nach der spätesten Endzeit ist immer Schluss."),
      zeile("Premium anbieten", schalter(p.an, (an) => setze({ premium: { an } }, { neu: true }))),
      ...(p.an ? [zeile("Aufschlag in Prozent", zahl(p.aufschlag, 0, 300, feld("aufschlag"))), zeile("Freitag ab", uhr(p.ab, feld("ab"))), zeile("Sonntag bis", uhr(p.bis, feld("bis"))),
        zeile("Morgens frühestens", uhr(p.morgens, feld("morgens"))), zeile("Späteste Endzeit", uhr(p.ende, feld("ende")))] : []));
  }
  function ende() {
    const e = v.einstellungen;
    return karte("👋 Nach dem Film", hilfe("Nach einem Film oder nach zwei Folgen kommt eine Seite mit Ideen für danach, zum Beispiel Bass üben oder rausgehen. Die nächste Folge beginnt nur von selbst, wenn ihr es hier einschaltet."),
      zeile("Folgen bis zum Schluss", zahl(e.folgen, 1, 10, (w, i) => setze({ folgen: w }, { feld: i }))), zeile("Nächste Folge von selbst", schalter(e.autoplay, (an) => setze({ autoplay: an }))));
  }

  /* ------------------------------------------------ Einzelne Titel und Ordner */
  function titel(erwachsen) {
    if (!v.titel.length) return null;
    const eigen = v.eigene.titel || {}, liste = el("div", { class: "eh-liste" });
    const ordner = v.kategorien.filter((k) => v.titel.some((t) => t.gruppe === k.pfad)).map((k) => ({ pfad: k.pfad, name: "Ganzer Ordner", ordner: true }));
    const such = el("input", { type: "search", class: "eh-breit", placeholder: "Film oder Ordner suchen", value: suche });
    const felder = (t) => {
      const x = eigen[t.pfad] || {}, s = (angaben, feld) => setze({ titel: { [t.pfad]: angaben } }, { feld, sofort: !feld });
      const merke = (name, w) => { eigen[t.pfad] = Object.assign(eigen[t.pfad] || {}, { [name]: w }); return { [name]: w }; };
      const preis = zahl(x.preis ?? "", 0, 1000, () => {});
      preis.placeholder = v.einstellungen.preis;
      preis.addEventListener("input", () => s(merke("preis", preis.value === "" ? null : +preis.value), preis));
      const archivPreis = zahl(x.preis_archiv ?? "", 0, 1000, () => {});
      archivPreis.placeholder = v.einstellungen.film_archiv.preis;
      archivPreis.addEventListener("input", () => s(merke("preis_archiv", archivPreis.value === "" ? null : +archivPreis.value), archivPreis));
      return [zeile("Alter", auswahl([["", t.ordner || t.alter === null ? "nicht eingetragen" : `wie Ordner (ab ${t.alter})`], ...v.alter_auswahl.map((a) => [a, `ab ${a} Jahren`])], x.alter ?? "", (w) => s(merke("alter", w === "" ? null : +w)))),
        erwachsen || !v.einstellungen.archiv ? null : zeile("Gehört zu", auswahl([["", "wie üblich"], ["archiv", "Archiv"], ["paket", "Wochenpaket"]], x.modus ?? "", (w) => s(merke("modus", w || null)))),
        erwachsen || !v.einstellungen.diamanten ? null : zeile(v.einstellungen.film_archiv.an ? "Preis im Wochenpaket 💎" : "Preis 💎", preis),
        ...(erwachsen || !v.einstellungen.film_archiv.an || t.typ === "serie" ? [] : [zeile("Im Film-Archiv", auswahl([["", t.ordner ? "ja" : "wie Ordner"], ["ja", "ja"], ["nein", "nein"]], x.im_archiv === undefined || x.im_archiv === null ? "" : x.im_archiv ? "ja" : "nein", (w) => s(merke("im_archiv", w === "" ? null : w === "ja")))),
          v.einstellungen.diamanten ? zeile("Preis im Film-Archiv 💎", archivPreis) : null])].filter(Boolean);
    };
    const eintrag = (t) => {
      const x = eigen[t.pfad] || {}, d = el("details", { class: "eh-mt-gruppe" }, el("summary", {}, el("span", { text: t.name }), el("small", { text: t.ordner ? (x.alter === undefined || x.alter === null ? "" : `ab ${x.alter}`) : alterText({ ...t, alter: x.alter ?? t.alter }) })));
      d.addEventListener("toggle", () => { if (d.open && d.children.length === 1) d.append(el("div", { class: "eh-eintrag spalte" }, ...felder(t))); });
      return d;
    };
    const zeichnen = () => {
      const w = suche.trim().toLowerCase(), alle = v.titel.filter((t) => t.name.toLowerCase().includes(w) || (t.gruppe && ordnerName(t.gruppe).toLowerCase().includes(w)));
      nachOrdnern(liste, alle, w ? new Set(alle.map((t) => t.gruppe)) : titelOffen, eintrag, (g) => eintrag(ordner.find((o) => o.pfad === g) || { pfad: g, name: "Ganzer Ordner", ordner: true, alter: null }));
    };
    such.addEventListener("input", () => { suche = such.value; zeichnen(); });
    zeichnen();
    const fehlt = v.titel.filter((t) => t.alter === null), fsk = fehlt.filter((t) => t.fsk !== null && t.fsk !== undefined), zuAlt = fsk.filter((t) => t.fsk > v.einstellungen.alter).length;
    return karte("🎬 Einzelne Filme und Serien", hilfe("Alter, Preis und Archiv oder Paket je Titel oder für einen ganzen Ordner. Was beim Titel steht, gilt vor dem Ordner. Titel ohne Alter könnt ihr selbst ins Paket nehmen; die Automatik nimmt sie nie."),
      el("p", {}, el("b", { text: viele(v.titel.length, "Titel", "Titel") }), ` in ${viele(new Set(v.titel.map((t) => t.gruppe)).size, "Ordner", "Ordnern")}${v.scan ? " · wird gerade neu gelesen …" : ""}`),
      v.nicht_frei ? el("p", { class: "eh-hinweis", text: `${viele(v.nicht_frei, "Eintrag", "Einträge")} im Film-Ordner ${v.nicht_frei === 1 ? "ist" : "sind"} noch nicht freigegeben.` }) : null,
      v.unvollstaendig ? el("p", { class: "eh-hinweis-warn", text: "Der Film-Ordner ist sehr groß, es wurde nicht alles gelesen." }) : null,
      fehlt.length ? el("p", { class: "eh-hinweis", text: `Bei ${viele(fehlt.length, "Titel", "Titeln")} habt ihr noch kein Alter eingetragen.` }) : null,
      fsk.length ? el("div", {}, knopf(`FSK für ${viele(fsk.length, "Titel", "Titel")} übernehmen`, () => (!zuAlt || confirm(`${viele(zuAlt, "Titel liegt", "Titel liegen")} über eurer Grenze (ab ${v.einstellungen.alter}) und ${zuAlt === 1 ? "ist" : "sind"} danach für euer Kind nicht mehr zu sehen. Übernehmen?`)
        ? sende("/api/eltern/videothek", { titel: Object.fromEntries(fsk.map((t) => [t.pfad, { alter: t.fsk }])) }).then((r) => { v = r; malen(); }) : Promise.resolve()), "", "FSK übernommen ✔"),
        hilfe("Die Altersfreigaben kommen mit den Film-Infos von TMDB. Bitte schaut kurz drüber.")) : null, such, liste,
      knopf("Filme freigeben und Cover ›", () => { geheZu("medien", "videothek", "freigeben"); return Promise.resolve(); }, "leise", ""));
  }

  laden();
  return box;
}
