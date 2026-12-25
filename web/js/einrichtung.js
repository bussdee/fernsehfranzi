/* FernsehFranzi 8.0.79 - Einrichtung am Fernseher (nach der ersten PIN, oder „Einrichtung wiederholen“ im Elternbereich).
 *
 * Sechs Schritte, alles mit Fernbedienung, Controller oder Tastatur: Name · Franzi ja/nein · Bundesland (Ferien) ·
 * Zeit (Vorschlag übernehmen oder mit ← → ändern) · Eltern-Seite am Handy (QR-Code) · Fertig.
 * „Später“ beendet die Einrichtung und behält die Vorgaben (die sind ab Werk streng, CONTRACT 6).
 * Gespeichert wird über die vorhandenen Eltern-Schnittstellen; Telegram bleibt auf der Eltern-Seite.
 */
import { hole, sende, el, leseElternToken } from "./gemeinsam.js";

const BUCHSTABEN = [["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"], ["K", "L", "M", "N", "O", "P", "Q", "R", "S", "T"],
                    ["U", "V", "W", "X", "Y", "Z", "Ä", "Ö", "Ü", "ß"]];
const NAME_MAX = 20;

const minText = (m) => `${m} min`;
const uhrPlus = (hhmm, min) => {
  const [h, m] = hhmm.split(":").map(Number);
  const t = (h * 60 + m + min + 1440) % 1440;
  return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
};

export function oeffneEinrichtung(box, api, daten, fertig) {
  let d = daten;
  let schritt = 0;
  let aktiv = null;
  let qrUrl = "";
  const name = { wert: String(d.einstellungen.name || "") };
  const zeit = JSON.parse(JSON.stringify(d.einstellungen.zeit || {}));
  const gewaehlt = { franzi: null, land: zeit.bundesland || "", lan: Boolean(d.einstellungen.eltern_lan?.aktiv) };

  const speichern = (einst) => sende("/api/eltern/einstellungen", { einstellungen: einst });
  const fehler = (e) => api.hinweis(e?.message || "Das ging nicht – bitte noch einmal.");

  /* Raster aus Knopf-Reihen: ← → in der Reihe, ↑ ↓ zwischen den Reihen, OK löst aus, STOP = zurück */
  function seite(titel, text, reihen, { zurueck = true, inhalt = null, startZeile = 0 } = {}) {
    box.replaceChildren(el("div", { class: "overlay-kopf" },
      el("h2", { text: `Einrichtung · ${titel}` }),
      el("div", { class: "hilfe", text: `Schritt ${schritt + 1} von 6 · Pfeile wählen · OK · STOP ${schritt ? "Zurück" : "Später"}` })));
    const wurzel = el("div", { class: "einrichtung" }, text ? el("p", { class: "einrichtung-text", text }) : null, inhalt);
    box.append(wurzel);
    const knopfReihen = reihen.filter((r) => r.length).map((aktionen) => {
      const reihe = el("div", { class: "knopfreihe" });
      const knoepfe = aktionen.map(([beschriftung, tun, art]) => {
        const k = el("button", { class: "knopf" + (art ? " " + art : ""), type: "button", tabindex: "-1", text: beschriftung });
        k.addEventListener("click", tun);
        reihe.append(k);
        return k;
      });
      wurzel.append(reihe);
      return { aktionen, knoepfe };
    });
    let z = Math.min(startZeile, knopfReihen.length - 1), sp = 0;
    const zeige = () => knopfReihen.forEach((r, ri) => r.knoepfe.forEach((k, ki) => k.classList.toggle("gewaehlt", ri === z && ki === sp)));
    zeige();
    return {
      taste(t) {
        const n = knopfReihen[z].knoepfe.length;
        if (t === "ArrowLeft") { sp = (sp + n - 1) % n; zeige(); return true; }
        if (t === "ArrowRight") { sp = (sp + 1) % n; zeige(); return true; }
        if (t === "ArrowUp" || t === "ArrowDown") {
          z = (z + (t === "ArrowUp" ? knopfReihen.length - 1 : 1)) % knopfReihen.length;
          sp = Math.min(sp, knopfReihen[z].knoepfe.length - 1); zeige(); return true;
        }
        if (t === "Enter" || t === " ") { knopfReihen[z].aktionen[sp][1](); return true; }
        if (t === "Escape" || t === "Backspace") { if (zurueck) zurueckGehen(); return true; }
        return true;
      },
    };
  }

  const spaeter = ["Später – Vorgaben behalten", () => abschliessen(false), "leise"];
  const weiter = () => { schritt += 1; zeigeSchritt(); };
  function zurueckGehen() { if (schritt === 0) abschliessen(false); else { schritt -= 1; zeigeSchritt(); } }

  /* ---------------------------------------------------------------- 1 · Name */
  function schrittName() {
    const anzeige = el("div", { class: "einrichtung-name", text: name.wert || " " });
    const tippe = (zeichen) => {
      if (zeichen === "⌫") name.wert = name.wert.slice(0, -1);
      else if (name.wert.length < NAME_MAX) name.wert += name.wert && !name.wert.endsWith(" ") ? zeichen.toLowerCase() : zeichen;
      anzeige.textContent = name.wert || " ";
    };
    const reihen = BUCHSTABEN.map((r) => r.map((b) => [b, () => tippe(b)]));
    reihen.push([["Leerzeichen", () => tippe(" ")], ["⌫ Löschen", () => tippe("⌫")],
                 ["Weiter ›", async () => {
                   const n = name.wert.trim();
                   if (n) { try { await speichern({ name: n }); } catch (e) { return fehler(e); } }
                   weiter();
                 }, "gross"]]);
    reihen.push([spaeter]);
    const s = seite("Name", "Wie heißt euer Kind? Der Fernseher begrüßt es mit diesem Namen (kann leer bleiben).",
                    reihen, { inhalt: anzeige, startZeile: 3 });
    return {
      taste(t) {
        if (t.length === 1 && /[a-zäöüß]/i.test(t)) { tippe(t.toUpperCase() === "SS" ? "ß" : t.toUpperCase()); return true; }
        if (t === " " && document.activeElement === document.body) { tippe(" "); return true; }
        if (t === "Backspace") { tippe("⌫"); return true; }
        return s.taste(t);
      },
    };
  }

  /* ---------------------------------------------------------------- 2 · Franzi */
  function schrittFranzi() {
    /* beim Wiederholen sieht man die bisherige Wahl - Franzi soll nicht aus Versehen ausgehen */
    const bisher = d.einstellungen.einrichtung?.fertig ? Boolean(d.einstellungen.franzi?.aktiv) : null;
    const setze = async (an) => {
      try { await speichern({ franzi: { ...(d.einstellungen.franzi || {}), aktiv: an } }); } catch (e) { return fehler(e); }
      gewaehlt.franzi = an;
      weiter();
    };
    return seite("Franzi", "Franzi ist ein kleines Haustier auf dem Fernseher. Mit Franzi verdient euer Kind Diamanten (Mein Tag, Lernen) " +
                 "und kauft im Shop Spiele, Kleidung und Räume. Ohne Franzi sind alle Spiele gleich frei. Das lässt sich später ändern.",
                 [[[`🐾 Ja, Franzi einschalten${bisher === true ? " (bisher)" : ""}`, () => setze(true), "gross"],
                   [`Nein, ohne Franzi${bisher === false ? " (bisher)" : ""}`, () => setze(false)]], [spaeter]]);
  }

  /* ---------------------------------------------------------------- 3 · Bundesland */
  function schrittLand() {
    const laender = Object.entries(d.bundeslaender || {});
    const waehle = async (kurz) => {
      try { await sende("/api/eltern/ferien-eintragen", { land: kurz, feiertage: true, auto: true }); } catch (e) { return fehler(e); }
      gewaehlt.land = kurz;
      zeit.bundesland = kurz;
      weiter();
    };
    const reihen = [];
    for (let i = 0; i < laender.length; i += 4) reihen.push(laender.slice(i, i + 4).map(([kurz, lang]) => [lang, () => waehle(kurz)]));
    reihen.push([["Überspringen ›", weiter], spaeter]);
    return seite("Ferien", "In welchem Bundesland geht euer Kind zur Schule? Dann gelten in den Ferien und an Feiertagen die freien Regeln.", reihen);
  }

  /* ---------------------------------------------------------------- 4 · Zeit */
  function schrittZeit(aendern = false) {
    zeit.budget_min = zeit.budget_min || { schultag: 90, frei: 150 };
    const sperre = (n) => (zeit.sperrzeiten || []).find((s) => s.name === n);
    const nacht = sperre("Nacht"), schule = sperre("Schule");
    const zeilen = [
      ["Spielzeit am Schultag", () => minText(zeit.budget_min.schultag), (r) => { zeit.budget_min.schultag = Math.max(0, Math.min(600, zeit.budget_min.schultag + 15 * r)); }],
      ["Spielzeit am Wochenende und in den Ferien", () => minText(zeit.budget_min.frei), (r) => { zeit.budget_min.frei = Math.max(0, Math.min(600, zeit.budget_min.frei + 15 * r)); }],
      ...(nacht ? [["Nachtruhe ab", () => nacht.von, (r) => { nacht.von = uhrPlus(nacht.von, 15 * r); }],
                   ["Nachtruhe bis", () => nacht.bis, (r) => { nacht.bis = uhrPlus(nacht.bis, 15 * r); }]] : []),
      ...(schule ? [["Schulzeit (Mo–Fr) ab", () => schule.von, (r) => { schule.von = uhrPlus(schule.von, 15 * r); }],
                    ["Schulzeit (Mo–Fr) bis", () => schule.bis, (r) => { schule.bis = uhrPlus(schule.bis, 15 * r); }]] : []),
    ];
    const uebernehmen = async () => {
      try { await speichern({ zeit }); } catch (e) { return fehler(e); }
      weiter();
    };
    if (!aendern) {
      const liste = el("div", { class: "einrichtung-liste" }, ...zeilen.map(([t, wert]) => el("div", {}, el("span", { text: t }), el("b", { text: wert() }))));
      return seite("Zeit", "Unser Vorschlag – in den Sperrzeiten bleibt alles außer Gute Nacht und Mein Tag zu. Alles Weitere (Gaming-Zeit, " +
                   "einzelne Apps, Erst-dann) steht auf der Eltern-Seite.",
                   [[["✔ Passt so", uebernehmen, "gross"], ["Ändern", () => { aktiv = schrittZeit(true); }]], [spaeter]], { inhalt: liste });
    }
    /* Ändern: ↑ ↓ wählt die Zeile, ← → ändert in 15er-Schritten, OK speichert */
    box.replaceChildren(el("div", { class: "overlay-kopf" }, el("h2", { text: "Einrichtung · Zeit ändern" }),
      el("div", { class: "hilfe", text: "↑ ↓ Zeile · ← → weniger/mehr · OK Übernehmen · STOP zurück" })));
    const knoten = zeilen.map(([t, wert]) => el("div", { class: "einrichtung-zeile" }, el("span", { text: t }), el("b", { text: wert() })));
    const ok = el("button", { class: "knopf gross", type: "button", tabindex: "-1", text: "✔ Übernehmen" });
    ok.addEventListener("click", uebernehmen);
    box.append(el("div", { class: "einrichtung" }, el("div", { class: "einrichtung-liste" }, ...knoten), el("div", { class: "knopfreihe" }, ok)));
    let z = 0;
    const zeige = () => {
      knoten.forEach((k, i) => { k.classList.toggle("gewaehlt", i === z); k.querySelector("b").textContent = zeilen[i][1](); });
      ok.classList.toggle("gewaehlt", z === knoten.length);
    };
    zeige();
    return {
      taste(t) {
        if (t === "ArrowUp") { z = (z + knoten.length) % (knoten.length + 1); zeige(); return true; }
        if (t === "ArrowDown") { z = (z + 1) % (knoten.length + 1); zeige(); return true; }
        if ((t === "ArrowLeft" || t === "ArrowRight") && z < knoten.length) { zeilen[z][2](t === "ArrowRight" ? 1 : -1); zeige(); return true; }
        if (t === "Enter" || t === " ") { uebernehmen(); return true; }
        if (t === "Escape" || t === "Backspace") { aktiv = schrittZeit(false); return true; }
        return true;
      },
    };
  }

  /* ---------------------------------------------------------------- 5 · Eltern-Seite + QR */
  async function qrLaden() {
    const antwort = await fetch("/api/eltern/qr", { headers: { "X-FF-Eltern": leseElternToken() } });
    if (!antwort.ok) throw new Error("QR-Code nicht verfügbar");
    if (qrUrl) URL.revokeObjectURL(qrUrl);
    qrUrl = URL.createObjectURL(new Blob([await antwort.text()], { type: "image/svg+xml" }));
    return qrUrl;
  }
  function schrittLan() {
    if (!gewaehlt.lan) {
      const an = async () => {
        try {
          await speichern({ eltern_lan: { ...(d.einstellungen.eltern_lan || { port: 8766 }), aktiv: true } });
          d = await hole("/api/eltern/daten");
          gewaehlt.lan = true;
        } catch (e) { return fehler(e); }
        aktiv = schrittLan();
      };
      return seite("Eltern-Seite", "Alle Einstellungen gibt es auf der Eltern-Seite – am Handy im selben WLAN, mit derselben PIN. " +
                   "Soll sie eingeschaltet werden?", [[["📱 Ja, einschalten", an, "gross"], ["Nicht jetzt ›", weiter]], [spaeter]]);
    }
    const bildBox = el("div", { class: "einrichtung-qr" }, el("span", { class: "leise", text: "QR-Code lädt …" }));
    const adressen = el("div", { class: "einrichtung-text", text: (d.adressen || []).join("  oder  ") });
    qrLaden().then((url) => bildBox.replaceChildren(el("img", { src: url, alt: "QR-Code der Eltern-Seite" })))
      .catch(() => bildBox.replaceChildren(el("span", { class: "leise", text: "QR-Code nicht verfügbar – Adresse unten." })));
    return seite("Eltern-Seite", "Mit der Handy-Kamera scannen (gleiches WLAN), dann mit derselben PIN anmelden.",
                 [[["Weiter ›", weiter, "gross"]], [spaeter]], { inhalt: el("div", {}, bildBox, adressen) });
  }

  /* ---------------------------------------------------------------- 6 · Fertig */
  function schrittFertig() {
    const n = name.wert.trim();
    const zeilen = [
      n ? `Begrüßung: „Hallo, ${n}!“` : "Begrüßung ohne Namen",
      gewaehlt.franzi === null ? "Franzi: wie vorher" : gewaehlt.franzi ? "Franzi ist an" : "Ohne Franzi",
      gewaehlt.land ? `Ferien: ${(d.bundeslaender || {})[gewaehlt.land] || gewaehlt.land}` : "Ferien: noch kein Bundesland",
      `Spielzeit: ${zeit.budget_min?.schultag ?? 90} min am Schultag, ${zeit.budget_min?.frei ?? 150} min frei`,
      gewaehlt.lan ? "Eltern-Seite am Handy ist an" : "Eltern-Seite am Handy ist aus",
    ];
    return seite("Fertig", "", [[[`So sieht es ${n || "euer Kind"} jetzt ›`, () => abschliessen(true), "gross"]]],
                 { inhalt: el("div", { class: "einrichtung-liste" }, ...zeilen.map((z) => el("div", {}, el("span", { text: "✔ " + z })))),
                   zurueck: true });
  }

  async function abschliessen(zurStartseite) {
    try { await speichern({ einrichtung: { fertig: true } }); } catch (e) { return fehler(e); }
    if (qrUrl) URL.revokeObjectURL(qrUrl);
    api.hinweis(zurStartseite ? "Fertig eingerichtet. Viel Spaß!" : "Einrichtung später – die Vorgaben gelten.");
    fertig(zurStartseite);
  }

  function zeigeSchritt() {
    aktiv = [schrittName, schrittFranzi, schrittLand, () => schrittZeit(false), schrittLan, schrittFertig][schritt]();
  }
  zeigeSchritt();
  return { taste: (t) => (aktiv ? aktiv.taste(t) : true) };
}
