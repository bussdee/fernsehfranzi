/* FernsehFranzi 8.1 - Elternbereich „⏳ Zeit & Regeln“: eine aufgeräumte Seite für das ganze Zeit- und Limit-Management.
 *
 * Ein Modell, überall dieselben Begriffe (Server: zeitkonto.py):
 * - Zeit-Arten: 📺 Bildschirmzeit (alles, was Zeit kostet) und ihre Teile 🎮 Spiele, 🌐 Internet, 🎬 Filme & Videos.
 * - Zusatzzeit gibt es für jede Zeit-Art (Eltern-Knopf, Telegram „/zeit 15 filme“, Gutschein, Diamanten, Lernen).
 * - Sperrzeiten mit Ausnahmen je App; an freien Abenden andere Zeiten; Nacht-Sperrzeit mit „Gute Nacht bis“.
 * Die Seite bekommt ihre Daten wie die anderen Teile über setzeDaten(d); eltern-handy.js bindet nur karten() ein. */
import { karteVereinbarung } from "./eltern-vereinbarung.js";
import { sende, el } from "./gemeinsam.js";
import { unterseiten, zeige, speichere, knopf, karte, hilfe, zeile, eingabe, zahl, uhr, schalter, segment, auswahl, tageWahl } from "./eltern-helfer.js";

const TOPF_WAHL = [["alle", "⏱️ für alles"], ["bildschirm", "📺 Bildschirmzeit"], ["gaming", "🎮 Spiele"], ["internet", "🌐 Internet"], ["multimedia", "🎬 Filme"]];
const ART_NAME = { schultag: "Schultag", frei: "Wochenende & Ferien" };
const min = (n) => (n == null ? "–" : `${n} min`);

export function zeitSeite({ laden, familie, karteErstDann, karteFerien, zeichne }) {
  let d = null;
  let topf = "alle";                  /* gewählte Zeit-Art für die Zusatzzeit-Knöpfe */
  const speichereZeit = (opt) => speichere("zeit", () => sende("/api/eltern/einstellungen", { einstellungen: { zeit: d.regeln } }), opt);
  /* Umbenennen oder Löschen: der Server zieht die Ausnahmen der Apps nach - danach frisch laden, damit die Apps-Seite sie kennt */
  const speichereUndLaden = () => speichere("zeit", async () => {
    await sende("/api/eltern/einstellungen", { einstellungen: { zeit: d.regeln } });
    await laden();
  }, { sofort: true });

  /* ---------------------------------------------------------------- Heute: Stand je Zeit-Art und Zusatzzeit */
  function karteHeute() {
    const h = d.heute || {};
    const zeilen = (h.toepfe || []).map((t) => el("div", { class: "eh-eintrag eh-topf" },
      el("span", { class: "eh-breit", text: `${t.symbol} ${t.name}` }),
      el("b", { text: h.ohne_limit ? "ohne Limit" : `noch ${min(t.rest_min)}` }),
      el("small", { text: t.grund_min == null ? "kein eigenes Limit" : `${t.genutzt_min} von ${t.grund_min}` + (t.extra_min ? ` + ${t.extra_min}` : "") + " min" })));
    const s = h.sperre;
    const gib = (art) => sende("/api/eltern/bonus", { art, topf }).then(laden);
    return karte("📊 Heute",
      el("div", { class: "eh-liste" }, ...zeilen),
      s ? el("div", { class: "eh-hinweis", text: s.jetzt ? `${s.nacht ? "🌙" : "⏸️"} Gerade Sperrzeit „${s.name}“ bis ${s.uhr} Uhr`
                                                         : `${s.nacht ? "🌙" : "⏸️"} Nächste Sperrzeit: „${s.name}“ ab ${s.uhr} Uhr` }) : null,
      el("h4", { text: "Zusatzzeit schenken" }),
      segment(TOPF_WAHL, topf, (w) => { topf = w; }),
      el("div", { class: "eh-reihe" },
        knopf("➕ 15 min", () => gib("15"), "schnell"), knopf("➕ 30 min", () => gib("30"), "schnell"),
        knopf("♾️ heute ohne Limit", () => sende("/api/eltern/bonus", { art: "ohne_limit" }).then(laden), "schnell")),
      hilfe("„für alles“ hebt jede Grenze (Bildschirmzeit, Spiele, Internet, Filme und die Limits einzelner Apps). „Bildschirmzeit“ gilt für alles " +
            "außer Spiele. „Spiele“, „Internet“ oder „Filme“ gilt nur dafür und kostet die übrige Bildschirmzeit nicht. Per Telegram: /zeit 15, " +
            "/zeit 30 filme, /zeit 15 spiele … Übrige Zusatzzeit bleibt bis Sonntagabend."));
  }

  /* ---------------------------------------------------------------- Tageszeiten je Zeit-Art */
  function karteTageszeiten() {
    const r = d.regeln;
    const feld = (topfFeld, art, leer) => {
      r[topfFeld] = r[topfFeld] || { schultag: null, frei: null };
      if (!leer) return zahl(r[topfFeld][art], 0, 1440, (v, i) => { r[topfFeld][art] = v; speichereZeit({ feld: i }); });
      return eingabe(r[topfFeld][art] ?? "", (v, i) => { r[topfFeld][art] = v === "" ? null : Math.max(0, Math.min(1440, +v)); speichereZeit({ feld: i }); },
        { type: "number", min: 0, max: 1440, inputmode: "numeric", class: "eh-zahl", placeholder: "–" });
    };
    const reihe = (symbol, name, topfFeld, leer) => [el("h4", { text: `${symbol} ${name}` }),
      ...["schultag", "frei"].map((art) => zeile(ART_NAME[art], feld(topfFeld, art, leer), el("small", { text: "min" })))];
    const f = d.familie || {};
    return karte("⏳ Wie viel Zeit am Tag?",
      d.wochenkonto?.stand ? el("div", { class: "eh-hinweis", text: "Das Wochenkonto ist an. „Bildschirmzeit“ gilt hier erst wieder, wenn ihr es ausschaltet." }) : null,
      ...reihe("📺", "Bildschirmzeit (alles zusammen)", "budget_min", false),
      ...reihe("🎮", "davon höchstens Spiele", "gaming_min", false),
      ...reihe("🌐", "davon höchstens Internet (leer = kein eigenes Limit)", "internet_min", true),
      ...reihe("🎬", "davon höchstens Filme & Videos (leer = kein eigenes Limit)", "multimedia_min", true),
      zeile("Fernseher aus, wenn die Zeit abgelaufen ist", schalter(f.tv_aus_bei_zeitende, (an) => { f.tv_aus_bei_zeitende = an; familie({ sofort: true }); })),
      hilfe("Bildschirmzeit gilt für alle Apps, die Zeit kosten. Spiele, Internet und Filme sind Teile davon: Ist ein Teil aufgebraucht, gehen nur " +
            "diese Apps nicht mehr. Welche App wovon abzieht, steht bei der App („Wovon geht die Zeit ab?“). Extra-Zeit gibt es nur von euch: hier, per Telegram oder als Gutschein. Fürs Lernen und Üben gibt es Diamanten."));
  }

  /* ---------------------------------------------------------------- v9: Wochenkonto (nur Stufe „Jugend“) */
  function karteWochenkonto() {
    const w = d.wochenkonto;
    if (!w) return null;
    const e = w.einstellung, s = w.stand, b = w.bettzeit;
    const setze = (opt) => speichere("wochenkonto", async () => { const x = await sende("/api/eltern/wochenkonto", e); Object.assign(w, x.wochenkonto); if (opt?.neu) await laden(); }, opt);
    const std = (minuten) => String(Math.round(minuten / 6) / 10).replace(".", ",");
    const feld = (wert, max, bei) => {
      const klein = el("small", { text: `min = ${std(wert)} Std.` });
      return el("span", { class: "eh-reihe eng" }, zahl(wert, 0, max, (v, i) => { bei(v); klein.textContent = `min = ${std(v)} Std.`; setze({ feld: i }); }), klein);
    };
    return karte("🗓️ Wochenkonto",
      zeile("Zeit für die ganze Woche statt je Tag", schalter(e.aktiv, (an) => {
        if (an && !b) { alert("Bitte zuerst unter „Sperrzeiten“ eine Nachtruhe eintragen. Sie ist die feste Grenze des Wochenkontos."); return laden(); }
        e.aktiv = an; setze({ sofort: true, neu: true }); })),
      zeile("Zeit in der Woche (Montag bis Sonntag)", feld(e.woche_min, 10080, (v) => { e.woche_min = v; })),
      zeile("Höchstens an einem Schultag", feld(e.tag_max_min.schultag, 1440, (v) => { e.tag_max_min.schultag = v; })),
      zeile("Höchstens an einem freien Tag", feld(e.tag_max_min.frei, 1440, (v) => { e.tag_max_min.frei = v; })),
      zeile("Eigene Tagesgrenzen für Spiele, Internet und Filme gelten weiter", schalter(e.teile, (an) => { e.teile = an; setze({ sofort: true }); })),
      zeile("Bettzeit", el("span", { text: b ? `${b.von} bis ${b.bis} Uhr` + (b.von_frei !== b.von || b.bis_frei !== b.bis ? `, vor freien Tagen ${b.von_frei} bis ${b.bis_frei} Uhr` : "") : "Keine Nachtruhe eingetragen" })),
      s ? el("div", { class: "eh-hinweis", text: `Diese Woche genutzt: ${s.genutzt_min} von ${s.woche_min} min, noch ${s.rest_min} min. Heute noch ${s.heute_rest_min} min.` }) : null,
      s && s.wochen.length ? el("div", { class: "eh-liste" }, ...s.wochen.slice().reverse().map((x) => el("div", { class: "eh-eintrag" },
        el("span", { class: "eh-breit", text: `Woche ab ${new Date(x.montag + "T12:00:00").toLocaleDateString("de-DE", { day: "numeric", month: "long" })}` }), el("b", { text: min(x.min) })))) : null,
      hilfe("Euer Kind teilt sich die Zeit selbst ein. Solange das Wochenkonto an ist, ersetzt es die Bildschirmzeit je Tag. Bettzeit und andere Sperrzeiten, " +
            "Limits einzelner Apps und „Heute ohne Limit“ gelten wie sonst. Geschenkte Zeit kommt dazu und geht nicht vom Wochenkonto ab. " +
            "Schaltet ihr es mitten in der Woche ein, zählt mit, was seit Montag schon genutzt wurde. Euer Kind bekommt jede Änderung gemeldet."));
  }

  /* ---------------------------------------------------------------- Sperrzeiten */
  function karteSperrzeiten() {
    const r = d.regeln;
    const box = el("div", { class: "eh-liste" });
    const erlaubt = d.sperr_ausnahmen?.erlaubt || {};
    const leerUhr = (wert, bei) => {     /* Uhrzeit, die leer bleiben darf (= wie sonst) */
      const i = eingabe(wert || "", (v) => bei(v || ""), { type: "time", class: "eh-uhr" });
      const weg = el("button", { type: "button", class: "eh-knopf rund", text: "×", title: "wie sonst" });
      weg.addEventListener("click", () => { i.value = ""; bei(""); });
      return el("span", { class: "eh-reihe eng" }, i, weg);
    };
    const setze = (s, feld) => (v) => { if (v) s[feld] = v; else delete s[feld]; speichereZeit(); };
    const zeichneListe = () => box.replaceChildren(...r.sperrzeiten.map((s, n) => {
      const name = el("input", { value: s.name, type: "text", maxlength: 30, placeholder: "Name, z. B. Nacht", class: "eh-breit fett" });
      name.addEventListener("change", () => { const v = name.value.trim(); if (v && v !== s.name) { s.name = v; speichereUndLaden(); } });
      const apps = erlaubt[s.name] || [];
      return el("div", { class: "eh-eintrag spalte eh-sperre" },
        el("div", { class: "eh-reihe eng" }, name,
          knopf("×", () => { if (!confirm(`Sperrzeit „${s.name}“ löschen? Die Ausnahmen der Apps für sie fallen weg.`)) return Promise.resolve();
            r.sperrzeiten.splice(n, 1); speichereUndLaden(); return Promise.resolve(); }, "rund", "")),
        el("div", { class: "eh-reihe eng" }, el("span", { text: "von" }), uhr(s.von, (v, i) => { s.von = v; speichereZeit({ feld: i }); }),
          el("span", { text: "bis" }), uhr(s.bis, (v, i) => { s.bis = v; speichereZeit({ feld: i }); })),
        el("details", { class: "eh-mehr", open: Boolean(s.von_frei || s.bis_frei) },
          el("summary", { text: "An freien Tagen andere Zeiten (Wochenende, Ferien)" }),
          zeile("Beginn", leerUhr(s.von_frei, setze(s, "von_frei"))), zeile("Ende", leerUhr(s.bis_frei, setze(s, "bis_frei"))),
          hilfe("Leer = wie sonst. Geht die Sperrzeit über Mitternacht, zählt der nächste Morgen: Freitag- und Samstagabend und Abende vor " +
                "Ferientagen beginnen dann später, morgens an freien Tagen endet sie zur „freien“ Zeit.")),
        tageWahl(s.tage, (tage) => { s.tage = tage; speichereZeit(); }),
        zeile("nicht in den Ferien", schalter(s.ferien_frei, (an) => { s.ferien_frei = an; speichereZeit({ sofort: true }); })),
        zeile("🌙 Nachtruhe (Gute Nacht / Countdown)", schalter(s.nacht, (an) => { s.nacht = an; speichereZeit({ sofort: true }); zeichneListe(); })),
        s.nacht ? el("div", { class: "eh-feld" },
          zeile("Gute Nacht (Hörbuch) bis", leerUhr(s.gute_nacht_bis, setze(s, "gute_nacht_bis"))),
          zeile("… an freien Abenden bis", leerUhr(s.gute_nacht_bis_frei, setze(s, "gute_nacht_bis_frei"))),
          hilfe("Gute Nacht ist in der Nachtruhe immer erlaubt – bis zu dieser Uhrzeit. Dann geht das Hörbuch aus und der Fernseher auch. Leer = die ganze Nacht.")) : null,
        el("small", { class: "eh-leise", text: apps.length ? `Hier erlaubt: ${apps.join(", ")}` : "Hier ist keine App erlaubt." }));
    }));
    zeichneListe();
    const veraltet = d.sperr_ausnahmen?.veraltet || [];
    return karte("🌙 Sperrzeiten (Nacht, Schule …)", box,
      knopf("+ Sperrzeit", () => { r.sperrzeiten.push({ name: "Pause " + (r.sperrzeiten.length + 1), von: "12:00", bis: "13:00",
        tage: [0, 1, 2, 3, 4, 5, 6], ferien_frei: false, nacht: false }); zeichneListe(); speichereZeit({ sofort: true }); return Promise.resolve(); }, "leise", ""),
      veraltet.length ? el("div", { class: "eh-hinweis" },
        el("div", { text: `⚠️ Ausnahmen für Sperrzeiten, die es nicht mehr gibt: ${veraltet.map((v) => `${v.app} („${v.sperrzeit}“)`).join(", ")}` }),
        knopf("Aufräumen", () => sende("/api/eltern/sperr-ausnahmen-aufraeumen", {}).then((x) => { zeige(`${x.entfernt} Ausnahmen entfernt ✔`); return laden(); }), "leise", "")) : null,
      hilfe("In einer Sperrzeit sind alle Apps gesperrt – außer die, die ihr bei der App ausdrücklich erlaubt („Erlaubt in Sperrzeiten“). " +
            "Umbenennen behält diese Ausnahmen. 10, 5 und 1 Minute vorher kommt ein Hinweis mit dem Namen der Sperrzeit; eine App, die nicht " +
            "erlaubt ist, wird beendet – auch wenn ihr eine Sperrzeit ändert, die schon begonnen hat."),
      hilfe("Was gilt zuerst? 1. „Sperren“/Auszeit der Eltern · 2. Besonderer Gutschein (dann geht alles) · 3. Sperrzeit (außer Ausnahmen und " +
            "Belohnungs-Filme „auch in Sperrzeiten“) · 4. Franzis Laune · 5. Erst-dann · 6. die Zeit (Zusatzzeit, „ohne Limit“)."));
  }

  return {
    setzeDaten(neu) { d = neu; },
    karten() {
      return unterseiten("zeit", [["tag", "⏳ Zeit am Tag", [karteHeute(), karteTageszeiten(), karteErstDann()]], ["sperren", "🌙 Sperrzeiten", karteSperrzeiten()],
        ["konto", "🗓️ Wochenkonto", [karteWochenkonto(), karteVereinbarung(d.vereinbarung)]], ["ferien", "🏖️ Ferien", karteFerien()]]);
    },
    zeichne,
  };
}
