/* FernsehFranzi 9 - Eltern-Seite, Lernort: Bericht, Klasse und Fächer, Tagesrunde, Belohnung, Pakete, eigene Aufgaben, Urkunden.
 * Daten: GET/POST /api/eltern/lernen (lernen_anschluss.fuer_eltern / eltern_aendern). Gesendet wird immer nur das geänderte Feld. */
import { hole, sende, el } from "./gemeinsam.js";
import { TAGE, speichere, knopf, karte, hilfe, kurzliste, zeile, eingabe, zahl, schalter, segment, auswahl, tageWahl } from "./eltern-helfer.js";

const FARBE = { mathe: "#4f8ff7", deutsch: "#e8734f", sachkunde: "#3fa863", englisch: "#9a6fe0", wissen: "#d99a1c", tippen: "#2fa3b3" };
const KLASSEN = [1, 2, 3, 4].map((k) => [String(k), `${k}. Klasse`]);
const ARTEN = [["wahl", "Auswahl (1 ist richtig)"], ["zahl", "Zahl eintippen"], ["legen", "Wort aus Buchstaben legen"], ["ordnen", "Reihenfolge herstellen"]];
const kennung = (vorsatz) => `${vorsatz}-${Date.now().toString(36)}${Math.floor(Math.random() * 1296).toString(36)}`;
const datum = (iso) => new Date(iso + "T12:00").toLocaleDateString("de-DE", { day: "numeric", month: "long", year: "numeric" });
const offen = new Set();                                           /* aufgeklappte Gruppen überleben das Neuzeichnen */
const gruppe = (id, titel, unter, ...inhalt) => {
  const g = el("details", { class: "eh-mt-gruppe", "data-gruppe": id }, el("summary", {}, el("b", { text: titel }), unter ? el("small", { text: " · " + unter }) : null), ...inhalt);
  g.open = offen.has(id);
  g.addEventListener("toggle", () => { if (g.open) offen.add(id); else offen.delete(id); });
  return g;
};

export function lernKarten() {
  const box = el("div", { class: "eh-lernen" }, el("p", { class: "eh-hilfe", text: "Einen Moment …" }));
  let d = null, e = null, eigene = [];
  const speichern = (feld, wert, opt = {}) => speichere("lernen:" + feld, () => sende("/api/eltern/lernen", { [feld]: wert }).then((neu) => { d = neu; e = Object.assign(e, neu.einstellungen, { eigene: e.eigene }); opt.danach?.(); }), opt);
  const laden = () => hole("/api/eltern/lernen").then((neu) => { d = neu; e = d.einstellungen; eigene = e.eigene.map((s) => ({ ...s, aufgaben: s.aufgaben.map((a) => ({ art: "wahl", ...a })) })); zeichne(); })
    .catch((f) => box.replaceChildren(el("p", { class: "eh-leer-text", text: "Der Lernort antwortet nicht: " + f.message }), knopf("Noch einmal versuchen", laden, "leise", "")));
  const sofort = { sofort: true }, neuZeichnen = { sofort: true, danach: () => zeichne() };

  /* ------------------------------------------------ Bericht */
  function bericht() {
    const b = d.bericht, w = b.woche, v = b.davor, max = Math.max(5, ...b.tage.map((t) => t.minuten));
    const punkte = (l, leer) => (l.length ? l.map((x) => zeile(`${x.symbol} ${x.name}`, el("small", { text: `${x.quote} % richtig` }))) : [el("p", { class: "eh-hilfe", text: leer })]);
    const mehr = w.minuten - v.minuten, ziel = b.ziel;
    return karte("Lernbericht",
      hilfe("Der Bericht vergleicht nur mit der eigenen Vorwoche. Eine Station gilt als gekonnt, wenn sie an drei verschiedenen Tagen gut lief. Falsch gelöste Aufgaben kommen nach 1, 3, 7 und 16 Tagen von selbst wieder."),
      el("div", { class: "el-zahlen" }, ...[[`${w.minuten} min`, "in 7 Tagen"], [`${ziel.fertig} von ${ziel.ziel}`, "Tagesrunden diese Woche"], [w.n ? `${Math.round(100 * w.r / w.n)} %` : "–", w.n ? `von ${w.n} Aufgaben richtig` : "noch keine Aufgaben"], [String(b.faellig), "warten auf Wiederholung"]].map(([z, t]) => el("div", {}, el("b", { text: z }), el("small", { text: t })))),
      el("div", { class: "el-tage", role: "img", "aria-label": "Minuten je Tag, letzte 14 Tage" }, ...b.tage.map((t) => el("div", { title: `${datum(t.tag)}: ${t.minuten} Minuten` }, el("i", { style: `height: ${Math.max(2, Math.round(t.minuten / max * 72))}px`, class: t.minuten ? "" : "leer" }), el("small", { text: TAGE[(new Date(t.tag + "T12:00").getDay() + 6) % 7] })))),
      v.minuten ? el("p", { class: "eh-hilfe", text: Math.abs(mehr) < 3 ? "Etwa so viel wie in der Woche davor." : `${Math.abs(mehr)} Minuten ${mehr > 0 ? "mehr" : "weniger"} als in der Woche davor.` }) : null,
      el("div", { class: "el-tipp" }, el("b", { text: "Vorschlag für nächste Woche" }), ...b.vorschlag.map((t) => el("p", { text: t }))),
      el("h4", { text: "Das läuft gut" }), ...punkte(b.stark, "Hier stehen Stationen, sobald genug Aufgaben gelöst sind."),
      el("h4", { text: "Hier hilft Üben" }), ...punkte(b.luecken, "Keine Lücken aufgefallen."),
      el("h4", { text: "Stand je Fach" }), ...b.faecher.map((f) => el("div", { class: "el-fach" }, el("span", { text: f.name }), el("div", { class: "el-balken" }, el("i", { style: `width: ${f.stationen ? Math.round(100 * f.gekonnt / f.stationen) : 0}%; background: ${FARBE[f.id]}` })), el("small", { text: `${f.gekonnt} von ${f.stationen}` }))));
  }

  /* ------------------------------------------------ Klasse und Fächer */
  function faecher() {
    const da = d.faecher.filter((f) => d.pakete.some((p) => p.fach === f.id && (d.aelter ? p.stufe === "jugend" : p.stufe !== "jugend")) || f.id in e.faecher || eigene.some((s) => s.fach === f.id));
    return karte(d.aelter ? "Fächer" : "Klasse und Fächer",
      hilfe(d.aelter ? "Jugendliche und Erwachsene bekommen eigene Pakete und eine ruhige Gestaltung ohne Diamanten." : "Die Klasse gilt für alle Fächer. Ist euer Kind in einem Fach weiter oder braucht es dort mehr Zeit, stellt ihr das Fach einzeln ein. Andere Klassen kann das Kind auf der Karte trotzdem anschauen."),
      d.aelter ? null : zeile("Klasse", auswahl([["0", "wählt das Kind"], ...KLASSEN], String(e.klasse || d.klasse || 0), (v) => { e.klasse = +v; speichern("klasse", +v, neuZeichnen); })),
      ...da.map((f) => {
        const an = f.id in e.faecher ? e.faecher[f.id] : d.bericht.faecher.some((x) => x.id === f.id);
        return zeile(`${f.symbol} ${f.name}`, d.aelter || !an || ["wissen", "tippen"].includes(f.id) ? null : auswahl([["0", "wie oben"], ...KLASSEN], String(e.stufen[f.id] || 0), (v) => { if (+v) e.stufen[f.id] = +v; else delete e.stufen[f.id]; speichern("stufen", e.stufen, sofort); }),
          schalter(an, (x) => { e.faecher[f.id] = x; speichern("faecher", e.faecher, neuZeichnen); }));
      }));
  }

  /* ------------------------------------------------ Tagesrunde */
  function tagesrunde() {
    const [w, n, k] = e.anteile, summe = el("small", { class: "el-summe" });
    const felder = [w, n, k], zeigeSumme = () => { const s = felder[0] + felder[1] + felder[2]; summe.textContent = s === 100 ? "zusammen 100 %" : `zusammen ${s} % – es müssen 100 sein`; summe.classList.toggle("falsch", s !== 100); return s === 100; };
    const feld = (i, text) => zeile(text, zahl(felder[i], 0, 100, (v) => { felder[i] = v; if (zeigeSumme()) { e.anteile = [...felder]; speichern("anteile", e.anteile); } }), el("small", { text: "%" }));
    zeigeSumme();
    return karte("Tagesrunde",
      hilfe("Die Runde passt sich dem Tempo an: Die Zahl der Aufgaben ergibt sich aus der Zeit, die das Kind zuletzt je Aufgabe gebraucht hat. Freie Lerntage unterbrechen die Serie nicht, dazu gibt es zwei Joker im Monat."),
      zeile("Dauer", zahl(e.minuten, 3, 30, (v, i) => speichern("minuten", v, { feld: i })), el("small", { text: "Minuten" })),
      feld(0, "Wiederholung"), feld(1, "Neues"), feld(2, "Knobelei"), el("div", { class: "el-rechts" }, summe),
      el("div", { class: "eh-reihe" }, knopf("Vorgabe 60 / 30 / 10", () => sende("/api/eltern/lernen", { anteile: [60, 30, 10] }).then((x) => { d = x; e.anteile = [60, 30, 10]; zeichne(); }), "leise", "Gespeichert ✔")),
      zeile("Vorlesen", segment([["auto", "bis Klasse 2"], ["an", "immer"], ["aus", "nie"]], e.vorlesen, (v) => { e.vorlesen = v; speichern("vorlesen", v, sofort); })),
      el("h4", { text: "Lerntage" }), tageWahl(e.lerntage, (t) => { e.lerntage = t; speichern("lerntage", t, sofort); }));
  }

  /* ------------------------------------------------ Belohnung */
  function belohnung() {
    return karte("Belohnung",
      hilfe("Diamanten gibt es nur für Fortschritt: für die erste Tagesrunde des Tages und für jede Station, die neu sitzt. Leichte Runden zu wiederholen bringt keine. Nach einer geschafften Woche öffnet sich die Schatztruhe mit etwas für Franzi, dazu eure eigene Belohnung."),
      d.aelter ? null : zeile("Diamanten am Tag, höchstens", zahl(e.diamanten_tag, 0, 10, (v, i) => speichern("diamanten_tag", v, { feld: i }))),
      zeile("Wochenziel", zahl(e.ziel_tage, 1, 7, (v, i) => speichern("ziel_tage", v, { feld: i })), el("small", { text: "Tage" })),
      d.truhe_aufgaben ? el("p", { class: "eh-hilfe", text: "Die Schatztruhe kommt bei euch schon aus den Tagesaufgaben. Hier gibt es deshalb keine zweite." })
        : zeile("Eure Belohnung in der Schatztruhe", eingabe(e.truhe_text, (v, i) => speichern("truhe_text", v.trim(), { feld: i }), { type: "text", maxlength: 80, placeholder: "z. B. Eis essen" })));
  }

  /* ------------------------------------------------ Pakete */
  function pakete() {
    const je = new Map();
    for (const p of d.pakete) { const s = p.stufe === "jugend" ? "Jugend" : p.stufe ? `Klasse ${p.stufe}` : "Alle Klassen"; if (!je.has(s)) je.set(s, []); je.get(s).push(p); }
    const name = Object.fromEntries(d.faecher.map((f) => [f.id, f.name]));
    return karte("Aufgaben-Pakete",
      hilfe("Alle Aufgaben sind eigene Aufgaben von FernsehFranzi, nichts stammt aus Schulbüchern. Ein ausgeschaltetes Paket verschwindet von der Karte und aus der Tagesrunde. Der Lernstand bleibt erhalten."),
      ...[...je].map(([s, l]) => gruppe("paket-" + s, s, `${l.length} ${l.length === 1 ? "Paket" : "Pakete"}${l.some((p) => e.pakete_aus.includes(p.id)) ? ", nicht alle an" : ""}`, el("div", { class: "eh-liste el-pakete" },
        ...l.map((p) => el("div", { class: "eh-eintrag spalte" }, el("div", { class: "eh-reihe eng" }, el("span", { class: "el-paketname" }, el("i", { style: `background: ${FARBE[p.fach]}` }), el("b", { text: p.titel }), el("small", { text: name[p.fach] })),
          schalter(!e.pakete_aus.includes(p.id), (an) => { e.pakete_aus = an ? e.pakete_aus.filter((x) => x !== p.id) : [...e.pakete_aus, p.id]; speichern("pakete_aus", e.pakete_aus, sofort); })),
          el("p", { class: "eh-hilfe", text: `${p.stationen} Stationen: ${p.namen.map((n) => n.replace(/^\S+\s/, "")).join(", ")}` })))))),
      ...d.fehler.map((f) => el("p", { class: "eh-leer-text", text: `⚠️ ${f.datei || "Paket"}: ${f.grund}` })));
  }

  /* ------------------------------------------------ Eigene Aufgaben */
  const fertig = (a) => {
    if (!a.frage?.trim()) return null;
    const g = { id: a.id, art: a.art, frage: a.frage.trim() };
    if (a.erklaerung?.trim()) g.erklaerung = a.erklaerung.trim();
    if (a.art === "zahl") return /^\d{1,8}$/.test(String(a.richtig ?? "").trim()) ? { ...g, richtig: Number(a.richtig) } : null;
    if (a.art === "ordnen") { const r = (a.reihe || []).map((x) => x.trim()).filter(Boolean); return r.length >= 3 ? { ...g, reihe: r } : null; }
    const r = String(a.richtig ?? "").trim();
    if (!r) return null;
    if (a.art === "legen") return { ...g, richtig: r };
    const f = (a.falsch || []).map((x) => x.trim()).filter(Boolean);
    return f.length ? { ...g, richtig: r, falsch: f } : null;
  };
  function eigeneKarte() {
    const liste = el("div", { class: "eh-liste" });
    const sichern = (opt = {}) => speichern("eigene", eigene.filter((s) => s.name.trim()).map((s) => ({ id: s.id, name: s.name.trim(), fach: s.fach, aufgaben: s.aufgaben.map(fertig).filter(Boolean) })), opt);
    const text = (a, feld, platz, nr = null) => eingabe(nr === null ? a[feld] : a[feld][nr], (v, i) => { if (nr === null) a[feld] = v; else a[feld][nr] = v; stand(a); sichern({ feld: i }); }, { type: "text", class: "eh-breit", placeholder: platz, maxlength: feld === "frage" ? 200 : feld === "erklaerung" ? 200 : 60 });
    const zeichen = new WeakMap(), stand = (a) => { const k = zeichen.get(a); if (k) { const ok = fertig(a); k.textContent = ok ? "" : "Noch nicht vollständig, wird noch nicht gezeigt."; k.hidden = Boolean(ok); } };
    function aufgabe(s, a, n) {
      const felder = el("div", { class: "el-felder" }), noch = el("small", { class: "el-noch" });
      zeichen.set(a, noch);
      const bau = () => {
        if (a.art === "wahl" && !Array.isArray(a.falsch)) a.falsch = [];
        if (a.art === "wahl") while (a.falsch.length < 3) a.falsch.push("");
        const reihe = el("textarea", { rows: 4, class: "eh-breit", maxlength: 600, placeholder: "In der richtigen Reihenfolge, eins pro Zeile" });
        reihe.value = (a.reihe || []).join("\n");
        reihe.addEventListener("input", () => { a.reihe = reihe.value.split("\n"); stand(a); sichern({ feld: reihe }); });
        felder.replaceChildren(text(a, "frage", "Frage oder Aufgabe"), ...(a.art === "ordnen" ? [reihe] : [text(a, "richtig", a.art === "zahl" ? "Richtige Zahl" : a.art === "legen" ? "Wort, 2 bis 14 Buchstaben" : "Richtige Antwort")]),
          ...(a.art === "wahl" ? [0, 1, 2].map((i) => text(a, "falsch", i ? `Falsche Antwort ${i + 1}` : "Falsche Antwort", i)) : []), text(a, "erklaerung", "Erklärung (freiwillig)"));
        stand(a);
      };
      bau();
      return el("div", { class: "eh-eintrag spalte" }, el("div", { class: "eh-reihe eng" }, Object.assign(auswahl(ARTEN, a.art, (v) => { a.art = v; bau(); sichern(); }), { className: "eh-weit" }), knopf("×", () => { s.aufgaben.splice(n, 1); zeichneListe(); sichern(sofort); return Promise.resolve(); }, "rund", "")), felder, noch);
    }
    function zeichneListe() {
      liste.replaceChildren(...eigene.map((s, n) => {
        const g = gruppe("eigen-" + s.id, s.name || "Neue Station", `${d.faecher.find((f) => f.id === s.fach)?.name}, ${s.aufgaben.length} ${s.aufgaben.length === 1 ? "Aufgabe" : "Aufgaben"}`,
          el("div", { class: "eh-eintrag spalte" }, el("div", { class: "eh-reihe eng" }, eingabe(s.name, (v, i) => { s.name = v; g.querySelector("summary b").textContent = v || "Neue Station"; sichern({ feld: i }); }, { type: "text", class: "eh-breit fett", maxlength: 40, placeholder: "Name, z. B. Diktat Woche 12" }),
            knopf("×", async () => { if (!confirm(`„${s.name || "Neue Station"}“ mit allen Aufgaben löschen?`)) return; eigene.splice(n, 1); zeichneListe(); sichern(sofort); }, "rund", "")),
          zeile("Fach", auswahl(d.faecher.filter((f) => f.id !== "tippen").map((f) => [f.id, f.name]), s.fach, (v) => { s.fach = v; sichern(sofort); }))),
          el("div", { class: "eh-liste" }, ...s.aufgaben.map((a, i) => aufgabe(s, a, i))),
          knopf("+ Aufgabe", () => { s.aufgaben.push({ id: kennung("a"), art: s.aufgaben[s.aufgaben.length - 1]?.art || "wahl", frage: "" }); zeichneListe(); return Promise.resolve(); }, "leise", ""));
        return g;
      }));
    }
    zeichneListe();
    return karte("Eigene Aufgaben",
      hilfe("Eine Station ist eine kleine Sammlung, zum Beispiel die Lernwörter dieser Woche. Mit vier oder mehr Aufgaben kann sie wie jede andere Station gekonnt werden. Mit weniger Aufgaben lässt sie sich üben, bringt aber keine Diamanten. Eure Englisch-Vokabeln erscheinen von selbst als eigene Station."),
      eigene.length ? null : el("p", { class: "eh-leer-text", text: "Noch keine eigene Station." }), liste,
      knopf("+ Station", () => { if (eigene.length >= 30) throw new Error("Höchstens 30 eigene Stationen."); const s = { id: kennung("s"), name: "", fach: "deutsch", aufgaben: [] }; eigene.push(s); offen.add("eigen-" + s.id); zeichneListe(); return Promise.resolve(); }, "leise", ""));
  }

  /* ------------------------------------------------ Urkunden */
  function urkunden() {
    const drucken = (x) => {
      const w = window.open("", "_blank");                         /* sofort öffnen, sonst hält der Browser es für Werbung */
      return hole("/api/eltern/lernen/urkunde?sid=" + encodeURIComponent(x.sid)).then((u) => { const ziel = "/urkunde.html#" + encodeURIComponent(JSON.stringify(u)); if (w) w.location = ziel; else location.href = ziel; }).catch((f) => { w?.close(); throw f; });
    };
    return karte("Urkunden", hilfe("Für jede gekonnte Station gibt es eine Urkunde im Format A4 quer. Der Name kommt aus dem Profil."),
      ...(d.abzeichen.length ? kurzliste(d.abzeichen.map((x) => zeile(`${x.symbol} ${x.name}`, el("small", { text: datum(x.seit) }), knopf("Drucken", () => drucken(x), "leise chip", ""))), 6) : [el("p", { class: "eh-leer-text", text: "Noch keine. Die erste kommt, sobald eine Station an drei Tagen sitzt." })]));
  }

  function zeichne() { box.replaceChildren(bericht(), faecher(), tagesrunde(), belohnung(), pakete(), eigeneKarte(), urkunden()); }
  laden();
  return box;
}
