/* FernsehFranzi 9 (P18) - Eltern-Seite: das Postfach je Person.
 *
 * Oben die Person, dann was auf die Eltern wartet (Mail an neue Adresse, Mail zum Freigeben, Absender unbekannt). Darunter Reiter: Postfach
 * (links Liste, rechts Lesebereich; am Handy nacheinander), Kontakte, Vereinbarung, Meldungen des Fernsehers, E-Mail-Konto.
 * Daten: GET /api/eltern/postfach. Was die Eltern laut Vereinbarung nicht lesen, schickt der Server gar nicht erst. */
import { hole, sende, el } from "./gemeinsam.js";
import { zeichen } from "./bausteine.js";
import { karte, hilfe, zeile, segment, auswahl, knopf, kurzliste, zeige, fehlerText } from "./eltern-helfer.js";
import { bildLaden, SYMBOLE, karteKonto } from "./eltern-post.js";

const ARTEN = { mail: ["post", "E-Mail"], telegram: ["telegram", "Telegram"], familie: ["familie", "Familie"], umfrage: ["umfrage", "Umfrage"] };
const FAECHER = [["alle", "alle", "Alle"], ["mail", "post", "E-Mail"], ["telegram", "telegram", "Telegram"], ["familie", "familie", "Familie"], ["umfrage", "umfrage", "Umfragen"], ["raus", "gesendet", "Vom Kind"]];
const GRUPPEN = { zeit: ["wartet", "Zeit"], wecker: ["wecker", "Wecker"], system: ["system", "System"], franzi: ["welt", "Franzi und Erinnerungen"], belohnung: ["belohnung", "Belohnungen"] };
const GRUENDE = ["Schreib mir vorher kurz, wer das ist.", "Bitte ohne Adresse und Telefonnummer.", "Lass uns das zusammen schreiben.", "Schau noch einmal über den Text."];
const FREIGABE = [["jede", "Jede E-Mail"], ["neue", "Nur an neue Adressen"]], EINSICHT = [["alles", "Eltern lesen mit"], ["absender", "Eltern sehen nur, mit wem"]];
const TAGE = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"], MEDIUM = { foto: "Foto", sprache: "Sprachnachricht", musik: "Musik", video: "Video", sticker: "Sticker" };
/* Bleibt beim Neuzeichnen der Seite: gewählte Person, Reiter, offene Unterhaltung, angefangene Texte */
const m = { person: "", reiter: "postfach", fach: "alle", offen: "", suche: "", freigabe: new Map(), brief: null };

function wann(iso, lang = false) {
  if (!iso) return "";
  const d = new Date(iso), j = new Date(), tag = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()), her = Math.round((tag(j) - tag(d)) / 864e5), uhr = iso.slice(11, 16);
  const wort = her <= 0 ? (lang ? "Heute" : "") : her === 1 ? "Gestern" : her < 7 ? TAGE[d.getDay()] : `${iso.slice(8, 10)}.${iso.slice(5, 7)}.`;
  return !wort ? uhr : lang ? `${wort}, ${uhr}` : wort;
}
const marke = (art) => el("span", { class: `ep-marke ep-${art}`, "aria-hidden": "true" }, zeichen(ARTEN[art][0]));
const artName = (art) => el("span", { class: `ep-art ep-${art}`, text: ARTEN[art][1] });
const mitZeichen = (k, name) => { k.prepend(zeichen(name)); return k; };
const ohneRe = (s) => String(s || "").replace(/^((re|aw|fwd?|wg):\s*)+/i, "").trim();
const fertig = () => Promise.resolve();
const bilderBox = (dateien) => {
  const box = el("div", { class: "eh-reihe eng eh-umbruch" });
  (dateien || []).forEach((datei) => bildLaden(datei).then((url) => box.append(el("img", { class: "eh-post-bild", src: url, alt: "Bild aus der E-Mail" })), () => box.append(el("small", { text: "Bild nicht mehr da" }))));
  return box;
};

export function kartenPostfach({ geheZu, geaendert = () => {} }) {
  const box = el("div", { class: "ep" }), dialog = el("dialog", { class: "ep-dialog" });
  let d = null, faden = null, stand = "", nr = 0, suchUhr = 0;

  async function laden(still = false) {
    const meine = ++nr;
    try {
      const neu = await hole(`/api/eltern/postfach?person=${encodeURIComponent(m.person)}&suche=${encodeURIComponent(m.suche)}`);
      const f = m.offen ? await hole(`/api/eltern/postfach-faden?person=${encodeURIComponent(neu.person)}&id=${encodeURIComponent(m.offen)}`).catch((e) => { if (e.status !== 400) throw e; return null; }) : null;
      if (meine !== nr) return;
      const text = JSON.stringify([neu, f]);
      if (still && text === stand) return;
      stand = text; d = neu; faden = f; m.person = neu.person;
      if (!f) m.offen = "";
      zeichne();
    } catch (e) {
      if (meine !== nr) return;
      if (!d) box.replaceChildren(karte("Postfach", el("p", { class: "eh-app-stand", text: "Das Postfach lädt gerade nicht: " + fehlerText(e) }), knopf("Noch einmal versuchen", () => laden(), "", "")));
      else if (!still) throw e;
    }
  }
  const danach = async () => { await laden(); geaendert(); };
  const waehle = (was) => { Object.assign(m, was); return laden().catch((e) => zeige(fehlerText(e), true)); };

  /* ---------------------------------------------------------------- Was wartet */
  function freigabe(f) {
    const b = m.freigabe.get(f.id) || { text: f.text, betreff: f.betreff, name: f.name, symbol: f.symbol || SYMBOLE[0], ohneBild: false, nein: false, grund: "", sperren: false };
    const merke = (feld) => (e) => { b[feld] = e.target.value; m.freigabe.set(f.id, b); };
    const neuBauen = () => { m.freigabe.set(f.id, b); zeichne(); return fertig(); };
    const feld = (text, attr, name) => { const i = el(attr.rows ? "textarea" : "input", { class: "eh-breit", ...attr }); i.value = b[name]; i.addEventListener("input", merke(name)); return el("label", { class: "ep-feld" }, el("span", { text }), i); };
    const weg = (p) => p.then(() => { m.freigabe.delete(f.id); return danach(); });
    const wer = f.name || f.adresse, kopf = (titel, unter) => el("div", { class: "ep-frage" }, marke("mail"), el("div", {}, el("b", { text: titel }), el("small", { text: unter })));
    if (f.art === "unbekannt") {
      return el("div", { class: "eh-eintrag spalte ep-wartet", "data-id": f.id }, kopf(f.neu ? `${wer} möchte ${d.name} schreiben` : `Stimmt der Absender ${wer}?`, `${f.adresse} · ${wann(f.zeit, true)}`),
        f.warnung ? el("p", { class: "eh-warnung", text: f.warnung }) : null,
        el("div", { class: "ep-brief" }, f.betreff ? el("b", { text: f.betreff }) : null, el("p", { text: f.text || "Ohne Text" })), bilderBox(f.bilder),
        f.nicht_gespeichert.length ? el("small", { text: "Nicht gespeicherte Anhänge: " + f.nicht_gespeichert.join(", ") }) : null,
        f.neu ? feld("Name für euer Kind", { type: "text", maxlength: 30 }, "name") : null,
        el("div", { class: "eh-reihe eng eh-umbruch" },
          knopf(f.neu ? "Als Kontakt freigeben" : "E-Mail zeigen", () => weg(sende("/api/eltern/post-absender", { id: f.id, name: b.name })), "haupt", "Freigegeben ✔"),
          knopf("Löschen", () => (confirm(`Die E-Mail von ${wer} löschen? ${d.name} bekommt sie dann nie zu sehen.`) ? weg(sende("/api/eltern/post-loeschen", { id: f.id })) : fertig()), "leise gefahr", "")));
    }
    const nein = b.nein ? el("div", { class: "ep-nein" }, el("b", { text: `Was soll ${d.name} dazu lesen?` }), el("div", { class: "eh-chips" }, ...GRUENDE.map((g) => knopf(g, () => { b.grund = g; return neuBauen(); }, "chip", ""))),
      feld("Grund (freiwillig)", { type: "text", maxlength: 200, placeholder: "Freundlich und kurz" }, "grund"),
      f.neu ? (() => { const c = el("input", { type: "checkbox", class: "eh-schalter", role: "switch" }); c.checked = b.sperren; c.addEventListener("change", () => { b.sperren = c.checked; m.freigabe.set(f.id, b); }); return zeile("Diese Adresse sperren", c); })() : null,
      el("div", { class: "eh-reihe eng eh-umbruch" }, knopf("Nicht senden", () => weg(sende("/api/eltern/post-ablehnen", { id: f.id, grund: b.grund, sperren: b.sperren })), "gefahr", "Nicht verschickt ✔"), knopf("Zurück", () => { b.nein = false; return neuBauen(); }, "leise", ""))) : null;
    return el("div", { class: "eh-eintrag spalte ep-wartet", "data-id": f.id }, kopf(`${d.name} möchte an ${wer} schreiben`, `${f.adresse} · ${wann(f.zeit, true)}`),
      f.neu ? el("p", { class: "ep-neu", text: "Neue Adresse. Mit dem Senden wird sie ein Kontakt." }) : null,
      f.fehler ? el("p", { class: "eh-warnung", text: "Senden hat nicht geklappt: " + f.fehler }) : null,
      f.neu ? el("div", { class: "ep-zwei" }, feld("Name des Kontakts", { type: "text", maxlength: 30 }, "name"), el("label", { class: "ep-feld" }, el("span", { text: "Bild" }), auswahl(SYMBOLE.map((s) => [s, s]), b.symbol, (s) => { b.symbol = s; m.freigabe.set(f.id, b); }))) : null,
      feld("Betreff", { type: "text", maxlength: 120, placeholder: `Post von ${d.name}` }, "betreff"), feld("Text", { rows: Math.min(12, Math.max(4, b.text.split("\n").length + 1)) }, "text"),
      f.bilder.length ? (b.ohneBild ? el("small", { text: "Die Bilder werden nicht mitgeschickt." }) : bilderBox(f.bilder)) : null,
      nein || el("div", { class: "eh-reihe eng eh-umbruch" },
        knopf(f.neu ? "Senden und Kontakt freigeben" : "Senden", () => {
          if (f.neu && !b.name.trim()) throw new Error("Bitte gebt dem Kontakt einen Namen.");
          return weg(sende("/api/eltern/post-senden", { id: f.id, betreff: b.betreff, ...(b.text !== f.text ? { text: b.text } : {}), ohne_bild: b.ohneBild, ...(f.neu ? { kontakt: { name: b.name, symbol: b.symbol } } : {}) }));
        }, "haupt", "Verschickt ✔"),
        f.bilder.length ? knopf(b.ohneBild ? "Bilder doch mitschicken" : "Ohne Bilder", () => { b.ohneBild = !b.ohneBild; return neuBauen(); }, "leise", "") : null,
        knopf("Nicht senden …", () => { b.nein = true; return neuBauen(); }, "leise gefahr", "")));
  }

  /** Per Telegram ohne Namen geschrieben: Solange ihr nicht wählt, sieht die Nachricht niemand. Gilt für alle Personen, steht deshalb immer da. */
  const fuerWen = (f) => el("div", { class: "eh-eintrag spalte ep-wartet", "data-frage": f.nr },
    el("div", { class: "ep-frage" }, marke("telegram"), el("div", {}, el("b", { text: "Für wen ist das?" }), el("small", { text: [f.von ? `Von ${f.von}` : "Telegram", f.zeit ? wann(f.zeit, true) : ""].filter(Boolean).join(" · ") }))),
    el("div", { class: "ep-brief" }, el("p", { text: f.text || "Bild oder Ton ohne Text" })),
    el("div", { class: "eh-reihe eng eh-umbruch" }, ...d.personen.map((p) => knopf(p.name, () => sende("/api/eltern/nachricht-fuer", { nr: f.nr, profil: p.id }).then(danach), "", `Zugestellt an ${p.name} ✔`))));

  /* ---------------------------------------------------------------- Liste und Lesebereich */
  const imFach = (f) => m.fach === "alle" || (m.fach === "raus" ? Boolean(f.raus) : f.art === m.fach);
  const vorschau = (f) => (f.art === "umfrage" ? (f.antwort ? `Antwort: ${f.antwort}` : "Noch keine Antwort") : f.wartet ? "Wartet auf euch" : f.vorschau || (f.einsicht === "absender" ? "Inhalt bleibt privat" : ""));
  const ungelesen = (f) => (f.art === "familie" ? f.neu_eltern || 0 : 0);
  function listeBauen() {
    const da = d.faeden.filter(imFach);
    return el("div", { class: "ep-liste" }, ...(da.length ? da.slice(0, 80).map((f) => {
      const k = el("button", { type: "button", class: `ep-zeile${f.id === m.offen ? " an" : ""}${ungelesen(f) ? " neu" : ""}`, "data-id": f.id }, marke(f.art),
        el("span", { class: "ep-text" }, el("span", { class: "ep-z1" }, el("b", { text: f.art === "familie" ? `Ihr und ${d.name}` : f.name }), ungelesen(f) ? el("i", { class: "ep-zahl", text: "neu" }) : null, el("time", { text: wann(f.zeit) })),
          f.betreff ? el("span", { class: "ep-z2", text: f.betreff }) : null, el("span", { class: "ep-z3" }, artName(f.art), el("span", { text: vorschau(f) }))));
      k.addEventListener("click", () => waehle({ offen: f.id }).then(() => {
        if (f.art === "familie") sende("/api/eltern/postfach-gelesen", { person: d.person, id: f.id }).then(danach).catch( (e) => zeige(fehlerText(e), true));
        if (matchMedia("(max-width: 999px)").matches) box.querySelector(".ep-leser")?.scrollIntoView({ block: "start" });
      }));
      return k;
    }) : [el("p", { class: "ep-leer", text: m.suche ? "Nichts gefunden." : m.fach === "alle" ? "Noch keine Nachrichten." : "Hier ist noch nichts." })]));
  }
  const standVon = (n, f) => (n.fehler ? "Senden hat nicht geklappt" : { wartet: "Wartet auf euch", sendet: "Wird verschickt", abgelehnt: "Nicht verschickt", fehler: "Senden hat nicht geklappt", unbekannt: "Wartet auf euch" }[n.stand]
    || (n.richtung === "raus" ? (f.art === "familie" ? "" : "Verschickt") : n.stand === "neu" ? `Von ${d.name} noch nicht gelesen` : `Von ${d.name} gelesen`));
  function leserBauen() {
    const f = faden, zurueck = el("button", { type: "button", class: "eh-zurueck ep-zurueck", text: "‹ Alle Nachrichten" });
    zurueck.addEventListener("click", () => waehle({ offen: "" }));
    if (!f) return el("div", { class: "ep-leser leer" }, el("p", { class: "ep-leer", text: "Wählt links eine Unterhaltung aus." }));
    const privat = f.einsicht === "absender";
    const teile = f.nachrichten.map((n) => el("div", { class: `ep-blase ${n.richtung}` }, el("div", { class: "ep-z1" }, el("b", { text: n.richtung === "raus" ? d.name : f.art === "familie" || f.art === "umfrage" ? n.von || "Ihr" : f.name }), el("time", { text: wann(n.zeit, true) })),
      n.betreff && ohneRe(n.betreff) !== ohneRe(f.betreff) ? el("b", { text: n.betreff }) : null,
      n.verborgen ? null : el("p", { text: n.text || (n.medium ? MEDIUM[n.medium.art] || "Anhang" : "") }), n.bilder?.length ? bilderBox(n.bilder) : null,
      n.nicht_gespeichert?.length ? el("small", { text: "Nicht gespeicherte Anhänge: " + n.nicht_gespeichert.join(", ") }) : null,
      n.grund ? el("small", { text: `Euer Grund: „${n.grund}“` }) : null, standVon(n, f) ? el("small", { text: standVon(n, f) }) : null));
    let unten = null;
    if (f.art === "familie") {
      const text = el("textarea", { rows: 2, maxlength: 2000, placeholder: `Antwort an ${d.name}`, "aria-label": `Antwort an ${d.name}` });
      text.value = m.antwort?.id === f.id ? m.antwort.text : "";
      text.addEventListener("input", () => { m.antwort = { id: f.id, text: text.value }; });
      unten = el("div", { class: "ep-antwort" }, text, knopf("Senden", async () => {
        if (!text.value.trim()) throw new Error("Schreibt erst etwas.");
        await sende("/api/eltern/postfach-nachricht", { personen: [d.person], text: text.value, von: absender(), faden: f.id.slice(4) });
        m.antwort = null; await danach();
      }, "haupt", "Gesendet ✔"));
    }
    if (f.art === "umfrage") unten = el("div", { class: "ep-wahl" }, ...f.antworten.map((a) => el("div", { class: a === f.antwort ? "an" : "" }, a === f.antwort ? zeichen("haken") : null, el("span", { text: a }))), f.antwort ? null : el("small", { text: `${d.name} hat noch nicht geantwortet.` }));
    const k = el("div", { class: "ep-leser" }, zurueck, el("div", { class: "ep-kopf" }, el("h3", { text: f.betreff || (f.art === "familie" ? `Ihr und ${d.name}` : f.name) }),
      el("div", { class: "ep-z3" }, artName(f.art), el("span", { text: f.art === "mail" ? `${f.name} · ${f.adresse}` : f.art === "familie" ? `Ihr und ${d.name}` : f.name }))),
      privat ? el("p", { class: "ep-privat" }, zeichen("auge"), el("span", { text: `Ihr seht, wann und mit wem ${d.name} schreibt, aber nicht was. Das weiß ${d.name}.` })) : null,
      f.wartet ? el("p", { class: "ep-neu", text: "Eine Nachricht daraus wartet oben auf euer Ja." }) : null, el("div", { class: "ep-verlauf" }, ...teile), unten);
    requestAnimationFrame(() => { const v = k.querySelector(".ep-verlauf"); if (v) v.scrollTop = v.scrollHeight; });
    return k;
  }
  function postfach() {
    const zahl = (id) => (id === "alle" ? d.faeden.length : id === "raus" ? 0 : d.faeden.filter((f) => f.art === id).length);
    const suche = el("input", { type: "search", class: "ep-suche", placeholder: "Suchen", "aria-label": "In den Nachrichten suchen", maxlength: 60 });
    suche.value = m.suche;
    suche.addEventListener("input", () => { m.suche = suche.value; clearTimeout(suchUhr); suchUhr = setTimeout(() => laden().then(() => { const s = box.querySelector(".ep-suche"); s?.focus(); s?.setSelectionRange(s.value.length, s.value.length); }).catch((e) => zeige(fehlerText(e), true)), 350); });
    return el("section", { class: `eh-karte ep-karte${faden ? " liest" : ""}` },
      el("div", { class: "ep-werkzeug" }, mitZeichen(knopf("Neue Nachricht", () => { schreiben(); return fertig(); }, "haupt", ""), "entwurf"), suche),
      el("div", { class: "ep-faecher", role: "group", "aria-label": "Art der Nachrichten" }, ...FAECHER.filter(([id]) => ["alle", "familie", "raus", "umfrage"].includes(id) || zahl(id) || (id === "mail" ? d.mail.aktiv : d.telegram)).map(([id, z, text]) => {
        const k = el("button", { type: "button", class: `ep-fach ep-${id}${m.fach === id ? " an" : ""}`, "aria-pressed": String(m.fach === id) }, zeichen(z), el("span", { text: id === "raus" ? `Von ${d.name}` : text }), zahl(id) ? el("small", { text: String(zahl(id)) }) : null);
        k.addEventListener("click", () => { m.fach = id; m.offen = ""; faden = null; zeichne(); });
        return k;
      })), el("div", { class: "ep-flaeche" }, listeBauen(), leserBauen()));
  }

  /* ---------------------------------------------------------------- Schreiben */
  function absender() {
    let von = "";
    try { von = localStorage.getItem("ff-eltern-von") || ""; } catch (_) { /* ohne */ }
    return von === "franzi" ? "franzi" : d.absender.some((a) => String(a.id) === von) ? Number(von) : null;
  }
  function schreiben() {
    const b = m.brief = m.brief || { art: "nachricht", an: new Set([d.person]), betreff: "", text: "", frage: "", optionen: ["", ""] };
    const nurDa = () => { for (const p of b.an) if (!d.personen.some((x) => x.id === p)) b.an.delete(p); };
    nurDa();
    const feld = (text, wert, bei, attr = {}) => { const i = el(attr.rows ? "textarea" : "input", { class: "eh-breit", ...attr }); i.value = wert; i.addEventListener("input", () => bei(i.value)); return el("label", { class: "ep-feld" }, el("span", { text }), i); };
    const schliessen = () => { dialog.close(); return fertig(); };
    const bauen = () => dialog.replaceChildren(el("div", { class: "ep-dialog-kopf" }, el("h3", { text: b.art === "umfrage" ? "Neue Umfrage" : "Neue Nachricht" }), knopf("×", schliessen, "rund leise", "")),
      segment([["nachricht", "Nachricht"], ["umfrage", "Umfrage"]], b.art, (a) => { b.art = a; bauen(); }),
      d.personen.length > 1 ? el("div", { class: "ep-feld" }, el("span", { text: "An" }), el("div", { class: "ep-an" }, ...d.personen.map((p) => {
        const k = el("button", { type: "button", class: "ep-person" + (b.an.has(p.id) ? " an" : ""), "aria-pressed": String(b.an.has(p.id)) }, b.an.has(p.id) ? zeichen("haken") : null, el("span", { text: p.name }));
        k.addEventListener("click", () => { if (b.an.has(p.id)) b.an.delete(p.id); else b.an.add(p.id); bauen(); });
        return k;
      }))) : "",
      el("label", { class: "ep-feld" }, el("span", { text: "Von" }), auswahl([["", "Mama oder Papa"], ...(b.art === "nachricht" ? [["franzi", "Franzi"]] : []), ...d.absender.map((a) => [String(a.id), a.name])], String(absender() ?? ""), (v) => { try { localStorage.setItem("ff-eltern-von", v); } catch (_) { /* ohne */ } })),
      ...(b.art === "umfrage" ? [feld("Frage", b.frage, (v) => { b.frage = v; }, { type: "text", maxlength: 140, placeholder: "Was wollen wir am Samstag machen?" }),
        ...b.optionen.map((o, i) => feld(`Antwort ${i + 1}`, o, (v) => { b.optionen[i] = v; }, { type: "text", maxlength: 40 })), b.optionen.length < 4 ? knopf("Noch eine Antwort", () => { b.optionen.push(""); bauen(); return fertig(); }, "leise", "") : null]
        : [feld("Betreff (freiwillig)", b.betreff, (v) => { b.betreff = v; }, { type: "text", maxlength: 120 }), feld("Nachricht", b.text, (v) => { b.text = v; }, { rows: 6, maxlength: 2000 })]),
      el("p", { class: "eh-hilfe", text: b.an.size > 1 ? "Jede Person bekommt ihre eigene Nachricht. Antworten seht nur ihr." : "Erscheint am Fernseher und bleibt dort im Postfach." }),
      el("div", { class: "eh-reihe eng eh-umbruch" }, knopf("Senden", async () => {
        const personen = [...b.an];
        if (!personen.length) throw new Error("Für wen ist das? Bitte wählt mindestens eine Person.");
        const a = b.art === "umfrage" ? await sende("/api/eltern/postfach-umfrage", { personen, frage: b.frage, optionen: b.optionen.map((o) => o.trim()).filter(Boolean), name: d.absender.find((x) => x.id === absender())?.name || "" })
          : await sende("/api/eltern/postfach-nachricht", { personen, text: b.text, betreff: b.betreff, von: absender() });
        m.brief = null; dialog.close(); zeige(`Gesendet an ${a.an.join(" und ")} ✔`);
        await danach();
      }, "haupt", ""), knopf("Verwerfen", () => { m.brief = null; return schliessen(); }, "leise", "")));
    bauen();
    dialog.showModal();
  }

  /* ---------------------------------------------------------------- Kontakte, Vereinbarung, Meldungen */
  function kontakte() {
    const k = d.kontakte, neu = { name: "", adresse: "", symbol: SYMBOLE[0] };
    const eintrag = (art, x, unter, ...rechts) => el("div", { class: "eh-eintrag ep-kontakt" }, el("span", { class: "ep-kopfbild", text: x.symbol || "👤" }), el("span", { class: "ep-text" }, el("b", { text: x.name }), el("small", { text: unter })), ...rechts);
    const eingabe = (text, name, attr) => { const i = el("input", { class: "eh-breit", ...attr }); i.addEventListener("input", () => { neu[name] = i.value; }); return el("label", { class: "ep-feld" }, el("span", { text }), i); };
    return [d.mail.moeglich ? karte(`E-Mail-Kontakte von ${d.name}`, hilfe("An diese Adressen schreibt euer Kind, und nur deren E-Mails kommen direkt an. Alles andere fragt euch zuerst."),
      el("div", { class: "eh-liste" }, ...(k.mail.length ? k.mail.map((x) => eintrag("mail", x, x.adresse, knopf("×", () => (confirm(`${x.name} als Kontakt entfernen? Neue E-Mails von dort warten dann wieder auf euch.`) ? sende("/api/eltern/post-kontakt-loeschen", { id: x.id }).then(danach) : fertig()), "rund leise", "")))
        : [el("p", { class: "ep-leer", text: "Noch keine E-Mail-Kontakte." })])),
      el("details", { class: "eh-mehr" }, el("summary", { text: "Kontakt hinzufügen" }), eingabe("Name", "name", { type: "text", maxlength: 30, placeholder: "z. B. Oma" }), eingabe("E-Mail-Adresse", "adresse", { type: "email", placeholder: "z. B. oma@example.org", autocomplete: "off" }),
        el("label", { class: "ep-feld" }, el("span", { text: "Bild" }), auswahl(SYMBOLE.map((s) => [s, s]), neu.symbol, (s) => { neu.symbol = s; })), knopf("Freigeben", () => sende("/api/eltern/post-kontakt", neu).then(danach), "haupt", "Freigegeben ✔")),
      k.gesperrt.length ? el("details", { class: "eh-mehr" }, el("summary", { text: `Gesperrte Adressen (${k.gesperrt.length})` }), ...k.gesperrt.map((a) => el("div", { class: "eh-eintrag" }, el("span", { class: "ep-text", text: a }), knopf("Entsperren", () => sende("/api/eltern/post-entsperren", { adresse: a }).then(danach), "leise", "Entsperrt ✔")))) : null) : null,
      karte(`Telegram-Kontakte von ${d.name}`, el("div", { class: "eh-liste" }, ...(k.telegram.length ? k.telegram.map((x) => eintrag("telegram", x, [x.eltern ? "Eltern" : x.darf_schreiben ? "Schreiben und lesen" : "Nur lesen", x.eltern ? "" : x.mitlesen ? "ihr lest mit" : "ohne Mitlesen", x.nur_freizeit ? "nur in der Freizeit" : ""].filter(Boolean).join(" · ")))
        : [el("p", { class: "ep-leer", text: d.telegram ? "Noch keine Telegram-Kontakte." : "Telegram ist aus." })])),
        knopf("Telegram einstellen ›", () => { geheZu("familie", "telegram"); return fertig(); }, "leise", ""))].filter(Boolean);
  }
  function vereinbarung() {
    const r = d.regeln, setzen = (was) => sende("/api/eltern/postfach-regeln", { person: d.person, freigabe: r.freigabe, einsicht: r.einsicht, ...was }).then(() => { zeige(`Gespeichert ✔ ${d.name} bekommt es gesagt.`); return laden(); }).catch((e) => { zeige(fehlerText(e), true); return laden(); });
    return karte(`Vereinbarung mit ${d.name}`,
      r.waehlbar ? el("div", {}, el("h4", { text: "Was wartet auf euer Ja?" }), segment(FREIGABE, r.freigabe, (v) => setzen({ freigabe: v })), el("p", { class: "eh-hilfe", text: "Eine neue Adresse fragt euch immer." }),
        el("h4", { text: "Was seht ihr von den E-Mails?" }), segment(EINSICHT, r.einsicht, (v) => setzen({ einsicht: v })), el("p", { class: "eh-hilfe", text: "Was auf euer Ja wartet, könnt ihr immer lesen." }))
        : el("p", { class: "eh-app-stand", text: "Jede E-Mail wartet auf euer Ja, und ihr könnt mitlesen. Ab der Stufe „Jugend“ könnt ihr das lockern." }),
      d.mail.moeglich ? null : el("p", { class: "eh-hilfe", text: `Ein E-Mail-Konto hat bisher nur ${d.personen.find((p) => p.mail)?.name || "das erste Profil"}. Für ${d.name} gilt das, sobald es eines gibt.` }),
      el("p", { class: "ep-privat" }, zeichen("auge"), el("span", { text: `${d.name} sieht am Fernseher unter „Wer liest mit?“ genau diese Vereinbarung.` })));
  }
  function meldungen() {
    const da = [...new Set(d.meldungen.map((e) => e.gruppe))];
    return karte(`Meldungen des Fernsehers für ${d.name}`, hilfe("Das steht am Fernseher im Benachrichtigungs-Center. Nachrichten von Menschen findet ihr im Postfach."),
      ...(da.length ? da.flatMap((g) => [el("h4", { class: "ep-gruppe" }, zeichen(GRUPPEN[g]?.[0] || "glocke"), el("span", { text: GRUPPEN[g]?.[1] || g })), el("div", { class: "eh-liste" }, ...kurzliste(d.meldungen.filter((e) => e.gruppe === g).map((e) => el("div", { class: "eh-eintrag" },
        el("span", { class: "ep-text" }, el("span", { text: e.lang || e.text }), el("small", { text: [e.quelle, wann(e.zeit, true)].filter(Boolean).join(" · ") })), el("small", { class: e.neu ? "eh-warn" : "eh-gut", text: e.neu ? "neu" : "gesehen" }))), 4))]) : [el("p", { class: "ep-leer", text: "Keine Meldungen." })]));
  }

  /* ---------------------------------------------------------------- Seite */
  function zeichne() {
    const wartet = d.fragen.length + d.freigaben.length;
    const reiter = [["postfach", wartet ? `Postfach (${wartet})` : "Postfach"], ["kontakte", "Kontakte"], ["regeln", "Vereinbarung"], ["meldungen", "Meldungen"], ...(d.mail.moeglich ? [["konto", "E-Mail-Konto"]] : [])];
    if (!reiter.some(([id]) => id === m.reiter)) m.reiter = "postfach";
    const roll = box.querySelector(".ep-liste")?.scrollTop || 0;
    const inhalt = { postfach: () => [postfach()], kontakte, regeln: () => [vereinbarung()], meldungen: () => [meldungen()], konto: () => [karteKonto(danach)] }[m.reiter]();
    box.replaceChildren(...[d.personen.length > 1 ? el("div", { class: "ep-personen", role: "group", "aria-label": "Person" }, ...d.personen.map((p) => {
      const k = el("button", { type: "button", class: "ep-person" + (p.id === d.person ? " an" : ""), "aria-pressed": String(p.id === d.person) }, el("span", { text: p.name }), p.offen ? el("i", { class: "ep-zahl", text: String(p.offen) }) : null);
      k.addEventListener("click", () => waehle({ person: p.id, offen: "", suche: "", fach: "alle" }));
      return k;
    })) : null,
    el("div", { class: "ep-reiter" }, segment(reiter, m.reiter, (r) => { m.reiter = r; zeichne(); })),
    wartet && m.reiter === "postfach" ? karte(`Wartet auf euch (${wartet})`, el("div", { class: "eh-liste ep-freigaben" }, ...d.fragen.map(fuerWen), ...d.freigaben.map(freigabe))) : null, ...inhalt].filter(Boolean));
    const l = box.querySelector(".ep-liste");
    if (l) l.scrollTop = roll;
  }
  box.append(el("p", { class: "ep-leer", text: "Einen Moment …" }));
  laden();
  let war = false;
  const uhr = setInterval(() => {
    if (!box.isConnected) { if (war) clearInterval(uhr); return; }
    war = true;
    if (document.hidden || dialog.open || m.reiter === "konto" || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || "")) return;
    laden(true);
  }, 15000);
  return [box, dialog];
}
