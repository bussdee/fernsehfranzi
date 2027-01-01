/* FernsehFranzi 9 – Eltern-Seite: Buchungen des Diamanten-Kontos (vorher 8.0.70 „Diamanten-Liste“ in eltern-inhalte.js).
 * Zeigt das Profil, das gerade am Fernseher aktiv ist – wie die ganze Eltern-Seite. */
import { hole, sende, el } from "./gemeinsam.js";
import { karte, hilfe, knopf, kurzliste, schalter, segment, zeile, zahl } from "./eltern-helfer.js";

const FILTER = [["alle", "Alle"], ["ein", "Bekommen"], ["aus", "Ausgegeben"]];
const ART = { ausgabe: "ausgegeben", erstattung: "erstattet", ruecknahme: "von euch zurückgenommen" };
const zeit = (z) => `${z.slice(8, 10)}.${z.slice(5, 7)}. ${z.slice(11, 16)}`;
const diamanten = (n) => `${n} ${n === 1 ? "Diamant" : "Diamanten"}`;

/** 9.0.6: für jede Tätigkeit die Zahl der Diamanten (0 = keine). d.belohnungen kommt vom Server (belohnungen.py). */
export function karteBelohnungen(d, einstellung) {
  const liste = d.belohnungen || [], werte = Object.fromEntries(liste.map((b) => [b.id, b.anzahl]));
  const gruppen = [...new Set(liste.map((b) => b.gruppe))];
  return karte("🎁 Wofür gibt es wie viele Diamanten?",
    hilfe("Alles, was euer Kind schafft, bringt Diamanten. 0 = dafür gibt es keine."),
    ...gruppen.flatMap((g) => [el("h4", { text: g }), ...liste.filter((b) => b.gruppe === g).map((b) => zeile(`${b.symbol} ${b.text}`,
      zahl(b.anzahl, 0, 20, (v, i) => { b.anzahl = werte[b.id] = v; einstellung("belohnungen", werte, { feld: i }); }), el("small", { text: "💎" })))]),
    hilfe("An anderer Stelle stellt ihr ein: Schatztruhe und Serie (Karte darunter), Lernzeit (Erinnerungen & Pausen), Ämter (je Aufgabe) und wie viele Diamanten " +
          "es im Lernort höchstens am Tag gibt (Lernort → Belohnung)."));
}

/** 9.3.1: Der Shop am Fernseher hat viele Regale, eingestellt wird jedes bei seinem Thema. Hier steht, welche offen sind. d.shop_regale: laden.py regale_da() */
export function karteRegale(d, geheZu) {
  const offen = new Set(d.shop_regale || []);
  const REGALE = [["filme", "🎬 Filme & Serien", "medien", "videothek"], ["musik", "🎵 Musik", "musik", "musik"], ["hoerbuch", "🎧 Hörbücher", "musik", "hoerbuecher"], ["spiele", "🕹️ Retro-Spiele", "spiele", "retro"]];
  return karte("🛒 Welche Regale sind offen?", hilfe("Preise und was es umsonst gibt, stellt ihr bei jedem Thema selbst ein. „Diamanten gegen Zeit“ steht gleich darunter."),
    el("div", { "data-auskunft": "" }, ...REGALE.map(([id, name, seite, bereich]) => zeile(name, el("small", { class: offen.has(id) ? "eh-gut" : "", text: offen.has(id) ? "offen ✔" : "zu" }),
      knopf("Einstellen ›", () => { geheZu(seite, bereich); return Promise.resolve(); }, "leise", "")))));
}

/** 9.3: Andenken aus allen Spielen und die neuesten Abzeichen aus Retro-Spielen; nur: Kacheln, um die es geht (9.3.1) */
export function karteAndenken(nur = null) {
  const box = el("div", { "data-auskunft": "" }, hilfe("Lädt …"));
  hole("/api/eltern/andenken").then((d) => {
    if (nur) {
      const spiele = d.spiele.filter((s) => nur.includes(s.kachel)), ziele = spiele.flatMap((s) => s.ziele);
      d = { spiele, abzeichen: [], da: ziele.filter((z) => z.da).length, gesamt: ziele.length };
    }
    const reihe = (s) => el("details", { class: "eh-falte" }, el("summary", { text: `${s.symbol} ${s.name}: ${s.ziele.filter((z) => z.da).length} von ${s.ziele.length}` }),
      ...s.ziele.map((z) => zeile(`${z.da ? "✔" : "○"} ${z.text}`, el("small", { text: [z.diamanten ? `${z.diamanten} 💎` : "", z.ding?.name].filter(Boolean).join(" · ") }))));
    /* 9.3.2: bei den Spielen nur der Stand, die ganze Liste steht einmal unter „Andenken & Ziele“ */
    if (nur) return box.replaceChildren(...d.spiele.map((s) => zeile(`${s.symbol} ${s.name}`, el("b", { text: `${s.ziele.filter((z) => z.da).length} von ${s.ziele.length} Zielen` }))),
      el("div", { class: "eh-reihe" }, el("a", { class: "eh-knopf leise", href: "#franzi/andenken", text: "🏺 Alle Ziele ansehen ›" })));
    box.replaceChildren(el("p", { class: "eh-hilfe", text: `${d.da} von ${d.gesamt} Zielen geschafft.` }), ...d.spiele.map(reihe),
      ...(d.abzeichen.length ? [el("h4", { text: "🏅 Neueste Abzeichen aus Retro-Spielen" }), ...d.abzeichen.slice(0, 15).map((a) => zeile(`${a.titel} (${a.spiel})`, el("small", { text: `${a.datum.slice(8, 10)}.${a.datum.slice(5, 7)}.` })))] : []));
  }).catch((f) => box.replaceChildren(hilfe(f.message)));
  if (nur) return karte("🏝️ So weit ist euer Kind", hilfe("Jedes dieser Spiele wächst mit: Neues öffnet sich nach und nach, und am Tag gibt es nur eine bestimmte Menge an Aufträgen und Belohnungen. So bleibt es lange spannend."), box);
  return karte("🎁 Andenken aus den Spielen", hilfe("In jedem Spiel gibt es Ziele. Wer sie erreicht, bekommt Diamanten und oft ein Andenken für Franzis Zimmer. Am Fernseher steht die Sammlung in „Mein Konto“. " +
    "Abzeichen aus Retro-Spielen zählen mit: je Abzeichen Diamanten, dazu drei eigene Andenken."), box);
}

/** 9.3: eigene Briefe für die Überraschungspost und die Liste der Zeitkapseln (schatzkiste.py). Was in einer Kapsel liegt, bleibt auch hier geheim. */
export function karteSchatzkiste() {
  const schoen = (t) => `${t.slice(8, 10)}.${t.slice(5, 7)}.${t.slice(0, 4)}`;
  const text = el("textarea", { class: "eh-breit", rows: 5, maxlength: 600, placeholder: "Liebe …" }), datum = el("input", { type: "date" }), von = el("input", { type: "text", maxlength: 40, value: "Mama und Papa" });
  const dia = el("input", { type: "number", min: 0, max: 20, value: 0, class: "eh-zahl" });
  const briefe = el("div", { "data-auskunft": "" }, hilfe("Lädt …")), kapseln = el("div", {});
  const feld = (name, f) => el("label", { class: "eh-zeile eh-band-feld" }, el("span", { text: name }), f);
  const malen = (d) => {
    datum.min = d.heute; datum.value ||= d.heute;
    const offen = d.briefe.filter((b) => !b.auf), alt = d.briefe.filter((b) => b.auf).reverse();
    const brief = (b) => el("div", { class: "eh-eintrag spalte" }, el("b", { text: b.auf ? `Gelesen am ${schoen(b.auf)}` : `Kommt am ${schoen(b.datum)}` }), el("p", { text: b.text }),
      el("small", { text: `Von ${b.von}${b.diamanten ? ` · ${b.diamanten} 💎` : ""}` }), knopf("Löschen", async () => { malen(await sende("/api/eltern/schatzkiste", { aktion: "brief-weg", id: b.id })); }, "leise", "Gelöscht ✔"));
    briefe.replaceChildren(el("h4", { text: "Warten im Briefkasten" }), ...(offen.length ? offen.map(brief) : [hilfe("Gerade wartet kein Brief von euch.")]),
      ...(alt.length ? [el("h4", { text: "Schon gelesen" }), ...kurzliste(alt.map(brief), 3)] : []));
    kapseln.replaceChildren(...(d.kapseln.length ? d.kapseln.map((k) => zeile(`⏳ ${k.name}`, el("small", { text: `${schoen(k.seit)} bis ${schoen(k.bis)}` }), knopf("Löschen", async () => {
      if (!confirm(`Die Zeitkapsel „${k.name}“ mit allem darin für immer löschen? Das lässt sich nicht zurückholen.`)) throw new Error("Nichts gelöscht.");
      malen(await sende("/api/eltern/schatzkiste", { aktion: "kapsel-weg", id: k.id }));
    }, "leise", "Gelöscht ✔"))) : [hilfe("Noch keine Zeitkapsel vergraben.")]));
  };
  hole("/api/eltern/schatzkiste").then(malen).catch((f) => briefe.replaceChildren(hilfe(f.message)));
  return [karte("✉️ Ein Brief von euch", hilfe("Euer Brief liegt an dem Tag, den ihr aussucht, als Päckchen in „Meine Schatzkiste“: zum Zeugnis, vor einer Reise oder einfach so. Jede Woche kommt dort außerdem ein Päckchen von Franzi, zu Festen ein besonderes."),
    feld("Euer Brief", text), feld("Von", von), feld("Kommt am", datum), feld("Diamanten dazu (0 bis 20)", dia),
    knopf("✉️ In den Briefkasten legen", async () => { malen(await sende("/api/eltern/schatzkiste", { aktion: "brief", text: text.value, von: von.value, datum: datum.value, diamanten: Math.round(Number(dia.value) || 0) })); text.value = ""; dia.value = 0; }, "haupt", "Liegt bereit ✔"), briefe),
  karte("⏳ Zeitkapseln", hilfe("Euer Kind schreibt sich selbst und sucht aus, wann die Kapsel wieder aufgeht. Was darin liegt, zeigt FernsehFranzi vorher niemandem, auch euch nicht. Es passen sechs Kapseln in den Garten; hier könnt ihr alte wegräumen."), kapseln)];
}

/** 9.3: Diamanten gegen Zeit (zeittausch.py) - ein Regal im Shop am Fernseher */
export function karteZeittausch(d, einstellung) {
  const e = d.zeittausch, arten = [["gaming", "🎮 Spiele"], ["multimedia", "🎬 Filme & Videos"], ["internet", "🌐 Internet"], ["bildschirm", "📺 alles außer Spiele"]];
  const senden = (feld) => { const { heute, ...werte } = e; einstellung("zeittausch", werte, { feld }); };
  const mehr = el("div", {});
  const malen = () => mehr.replaceChildren(...(e.an ? [
    zeile("So viel Zeit gibt es je Tausch", zahl(e.minuten, 5, 60, (v, i) => { e.minuten = v; senden(i); }), el("small", { text: "Minuten" })),
    zeile("Das kostet", zahl(e.preis, 1, 50, (v, i) => { e.preis = v; senden(i); }), el("small", { text: "💎" })),
    zeile("Höchstens am Tag", zahl(e.max_tag, 5, 180, (v, i) => { e.max_tag = v; senden(i); }), el("small", { text: "Minuten" })),
    el("h4", { text: "Wofür darf getauscht werden?" }),
    ...arten.map(([id, name]) => zeile(name, schalter(e.arten.includes(id), (an) => { e.arten = an ? [...e.arten, id] : e.arten.filter((x) => x !== id); senden(); }))),
    hilfe(`Heute getauscht: ${e.heute} Minuten.`)] : []));
  malen();
  return karte("⏱️ Diamanten gegen Zeit tauschen",
    hilfe("Euer Kind findet dafür ein eigenes Regal im Shop. Sperrzeiten und Bettzeit gelten weiter, getauscht wird nur mehr Zeit bis zur Tagesgrenze."),
    zeile("Tauschen erlauben", schalter(e.an, (an) => { e.an = an; senden(); malen(); })), mehr);
}

export function karteDiamanten() {
  const kopf = el("p", { class: "eh-hilfe" }), box = el("div", {}, hilfe("Lädt …"));
  let stand = null, filter = "alle";

  const zeichne = () => {
    if (!stand) return;
    if (!stand.moeglich) {
      kopf.textContent = "Dieses Profil ist erwachsen und sammelt keine Diamanten." + (stand.sterne ? ` Aufgehoben: ${stand.sterne} 💎.` : "");
      box.replaceChildren();
      return;
    }
    kopf.textContent = `Auf dem Konto: ${stand.sterne} 💎 · insgesamt verdient: ${stand.verdient} (Level ${stand.level})` +
      (stand.reserviert ? ` · gerade reserviert: ${stand.reserviert} 💎` : "");
    const tage = new Map();
    for (const e of stand.eintraege) {
      if ((filter === "ein" && e.anzahl <= 0) || (filter === "aus" && e.anzahl > 0)) continue;
      const tag = e.zeit.slice(0, 10);
      tage.set(tag, [...(tage.get(tag) || []), e]);
    }
    if (!tage.size) { box.replaceChildren(hilfe("Keine Buchungen in den letzten 60 Tagen.")); return; }
    box.replaceChildren(...kurzliste([...tage].map(([tag, liste]) => el("div", { class: "eh-sterne-tag" },
      el("h4", { text: new Date(tag + "T12:00").toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" }) }),
      ...liste.map(buchung))), 4));
  };

  function buchung(e) {
    const info = [e.zeit.slice(11, 16) + " Uhr", e.art === "verdienst" ? "" : ART[e.art],
                  e.zurueck ? `${e.art === "ausgabe" ? "erstattet" : "zurückgenommen"} am ${zeit(e.zurueck)}` : ""].filter(Boolean).join(" · ");
    return el("div", { class: "eh-eintrag eh-stern" + (e.zurueck ? " zurueck" : "") + (e.anzahl > 0 ? "" : " aus"), "data-nr": String(e.nr) },
      el("b", { class: "eh-stern-n", text: `${e.anzahl > 0 ? "+" : ""}${e.anzahl} 💎` }),
      el("div", { class: "eh-app-name" }, el("span", { text: e.grund || "Diamanten" }), el("small", { text: info })),
      e.art === "verdienst" && !e.zurueck ? knopf("Zurücknehmen", async () => {
        if (!confirm(`${diamanten(e.anzahl)} für „${e.grund}“ zurücknehmen?\n\nDer Kontostand sinkt (nie unter 0), ` +
                     "Level und Diamanten-Tage zählen sie nicht mehr. Am Fernseher erscheint ein kurzer Hinweis.")) return;
        stand = await sende("/api/eltern/sterne-zuruecknehmen", { nr: e.nr });
        zeichne();
      }, "gefahr leise", "Zurückgenommen ✔") : null);
  }

  hole("/api/eltern/sterne").then((x) => { stand = x; zeichne(); }).catch((f) => box.replaceChildren(hilfe("⚠️ " + f.message)));
  return karte("📜 Diamanten-Buchungen",
    hilfe("Wofür es in den letzten 60 Tagen Diamanten gab und wofür sie ausgegeben wurden. Wurde etwas erschummelt (z. B. Liste abgehakt, " +
          "aber nicht gemacht), nehmt die Diamanten hier zurück."),
    kopf, segment(FILTER, filter, (w) => { filter = w; zeichne(); }), box);
}
