/* FernsehFranzi 8.0.289 - Elternbereich: Kalender des Kindes (Termine, Geburtstage, Vorfreude; Einträge des Kindes sehen). */
import { hole, sende, el } from "./gemeinsam.js";
import { karte, hilfe, zeile, schalter, einstellung, knopf, fehlerText } from "./eltern-helfer.js";

const ARTEN = [["termin", "📌 Termin"], ["geburtstag", "🎂 Geburtstag (jedes Jahr, mit Alter)"], ["vorfreude", "🎉 Vorfreude (Countdown)"]];
const WIEDER = [["nie", "einmal"], ["woechentlich", "jede Woche"], ["jaehrlich", "jedes Jahr"]];
const datumText = (s) => { const [j, m, t] = s.split("-"); return `${t}.${m}.${j}`; };

export function karteKalender(d) {
  const e = { kind_eintragen: true, melden: true, geschenk: true, ...(d.einstellungen.kalender || {}) };
  const liste = el("div", { class: "eh-liste" });
  const auswahl = (paare, wert) => el("select", {}, ...paare.map(([v, t]) => { const o = el("option", { value: v, text: t }); o.selected = v === wert; return o; }));
  const feld = (text, f) => el("label", { class: "eh-zeile eh-band-feld" }, el("span", { text }), f);

  function formular() {
    const titel = el("input", { type: "text", maxlength: 40, placeholder: "z. B. Omas Geburtstag", class: "eh-breit" });
    const symbol = el("input", { type: "text", maxlength: 8, placeholder: "📌", class: "eh-zahl" });
    const datum = el("input", { type: "date" });
    const zeit = el("input", { type: "time" });
    const art = auswahl(ARTEN, "termin"), wieder = auswahl(WIEDER, "nie");
    const erinnern = el("input", { type: "checkbox", class: "eh-schalter" });
    erinnern.checked = true;
    art.addEventListener("change", () => { if (art.value === "geburtstag") wieder.value = "jaehrlich"; });
    const neu = knopf("📅 Eintragen", async () => {
      await sende("/api/eltern/kalender", { titel: titel.value, symbol: symbol.value, datum: datum.value, zeit: zeit.value,
                                             art: art.value, wiederholen: wieder.value, erinnern: erinnern.checked });
      titel.value = ""; zeit.value = "";
      await laden();
    }, "haupt", "Eingetragen ✔");
    return el("div", { class: "eh-eintrag spalte" }, el("b", { text: "➕ Neuer Eintrag" }),
      feld("Was", titel), feld("Bild (Emoji)", symbol), feld("Datum", datum), feld("Uhrzeit (leer = ganzer Tag)", zeit),
      feld("Art", art), feld("Wiederholen", wieder), feld("Am Fernseher erinnern (15 min vorher)", erinnern),
      hilfe("Bei Geburtstagen das Geburtsdatum eintragen (mit Jahr) – dann zeigt der Kalender das Alter („wird 10“)."), neu);
  }
  async function laden() {
    try {
      const k = await hole("/api/eltern/kalender");
      const heute = new Date().toISOString().slice(0, 10);
      const eintraege = k.eintraege.filter((x) => x.wiederholen !== "nie" || x.datum >= heute);
      const alt = k.eintraege.length - eintraege.length;
      liste.replaceChildren(...(eintraege.length ? eintraege.map((x) => el("div", { class: "eh-eintrag eh-kal-eintrag" },
        el("span", { class: "eh-kal-symbol", text: x.symbol }),
        el("span", { class: "eh-kal-text" }, el("b", { text: x.titel }),
          el("small", { text: ` ${datumText(x.datum)}${x.zeit ? " · " + x.zeit + " Uhr" : ""}${x.wiederholen === "woechentlich" ? " · jede Woche" : x.wiederholen === "jaehrlich" ? " · jedes Jahr" : ""}${x.von === "kind" ? " · 🧒 vom Kind" : ""}` })),
        knopf("×", () => sende("/api/eltern/kalender-loeschen", { id: x.id }).then(laden), "rund", ""))) :
        [el("p", { class: "eh-app-stand", text: "Noch keine eigenen Einträge. Feiertage, Ferien, Schultermine und Weihnachten stehen schon von selbst im Kalender." })]),
        alt ? el("p", { class: "eh-hilfe", text: `${alt} vergangene Einträge werden nicht mehr gezeigt.` }) : "");
    } catch (f) { liste.replaceChildren(el("p", { text: "⚠️ " + fehlerText(f) })); }
  }
  laden();
  return karte("📅 Kalender",
    hilfe("Die Kalender-Kachel zeigt eurem Kind den Monat, die nächsten Tage und Countdowns („noch 3× schlafen bis Weihnachten“). " +
          "Von selbst drin: Feiertage eures Bundeslands, Ferien (Zeit & Regeln), Termine der Klassenkiste, Weihnachten, Silvester, Ostern. " +
          "Termine mit Uhrzeit erinnern am Fernseher 15 Minuten vorher, Geburtstage am Morgen. Per Telegram: /termin 24.12. 18:00 Bescherung · /termine."),
    zeile("Kind darf selbst eintragen", schalter(e.kind_eintragen, (an) => { e.kind_eintragen = an; d.einstellungen.kalender = e; einstellung("kalender", e, { sofort: true }); })),
    zeile("Bescheid per Telegram, wenn das Kind etwas einträgt", schalter(e.melden, (an) => { e.melden = an; d.einstellungen.kalender = e; einstellung("kalender", e, { sofort: true }); })),
    zeile("🎁 Geschenk-Erinnerung per Telegram (7 Tage und 1 Tag vor jedem Geburtstag)", schalter(e.geschenk !== false, (an) => { e.geschenk = an; d.einstellungen.kalender = e; einstellung("kalender", e, { sofort: true }); })),
    hilfe("Der Geburtstag eures Kindes steht von selbst im Kalender, sobald er unter Franzi → „Franzi als Haustier“ eingetragen ist."),
    liste, formular());
}
