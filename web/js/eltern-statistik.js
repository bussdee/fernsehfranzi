/* FernsehFranzi 8.0.146 – Eltern-Seite: Statistik (aus eltern-handy.js ausgelagert).
 *
 * statistikSeite(ctx) bekommt von der Seite, was sie teilt; die Daten vom Server reicht die Seite nach jedem Laden mit
 * setzeDaten(d) herein. Die Seite legt das Modul am Ende von elternHandy() an und leitet mit kleinen function-
 * Weiterleitungen dorthin weiter (so dürfen sich die Teile gegenseitig aufrufen). */
import { hole, el, bereichVon } from "./gemeinsam.js";
import { TAGE, knopf, karte, hilfe, kurzliste, zeile, uhr, segment } from "./eltern-helfer.js";

export function statistikSeite({ apps, bereiche, familie }) {
  let d = null;                     /* Daten vom Server - setzt die Seite nach jedem Laden */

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
        karte("💎 Diamanten",
          el("div", { class: "st-kacheln" },
            kachel(String(sterneSumme), "Diamanten verdient"), getauscht ? kachel(`${getauscht} min`, "gegen Zeit getauscht (bis 9.0.5)") : null,
            kachel(String(st.konto || 0), "Diamanten auf dem Konto")),
          bereich > 1 ? el("div", { class: "eh-balken st-tage" }, ...auswahl_.map((t, i) => el("div", { title: `${t}: ${sterneZ[i]} Diamanten` },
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
          el("div", { class: "eh-eintrag" }, el("span", { text: `${c.art === "besonders" ? "⭐" : c.art === "bildschirm" ? "📺" : { gaming: "🎮", internet: "🌐", multimedia: "🎬" }[c.art] || "🎟️"} ${c.minuten} min` }),
            el("small", { text: `${c.eingeloest.slice(8, 10)}.${c.eingeloest.slice(5, 7)}. ${c.eingeloest.slice(11, 16)}` }))), 5)) : null,
      ].filter(Boolean));
    };
    zeichne_();
  }

  return {
    setzeDaten(neu) { d = neu; },
    seiteStatistik,
  };
}
