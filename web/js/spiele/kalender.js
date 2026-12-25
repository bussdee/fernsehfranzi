/* FernsehFranzi 8.0.289 - Kalender: Monatsblatt, Vorfreude-Countdowns, der gewählte Tag - und selbst eintragen.
 *
 * Blatt: Pfeile = Tag wählen (über den Monatsrand hinaus), Bild ↑ ↓ / LT RT = Monat, OK = Tag öffnen, STOP = zurück.
 * Tag:   ↑ ↓ wählen · OK (eigener Eintrag: löschen? · ➕ eintragen) · STOP zurück zum Blatt.
 * Eintragen: ↑ ↓ Zeile · ← → ändern · OK (Was: Vorschläge oder selbst tippen; Speichern).
 * Daten kommen von GET /api/kalender (Server: kalender.py - eigene Einträge, Feiertage, Ferien, Schule, Feste). */
import { sachlich } from "../jugend.js";
import { el, bild } from "../gemeinsam.js";
import { kopf, ton } from "./kern.js";
import { liste } from "./seite.js";

const WOCHE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
const TAGNAME = ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"];
const SYMBOLE = ["📌", "⚽", "🎸", "🎤", "🏊", "🧑‍🤝‍🧑", "🛏️", "🎂", "🚗", "🦷", "📚", "🎒", "👵", "🎬", "🎨", "🎉", "🐶", "🌟"];

export const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
export const ausIso = (s) => { const [j, m, t] = s.split("-").map(Number); return new Date(j, m - 1, t); };
const plusTage = (s, n) => { const d = ausIso(s); d.setDate(d.getDate() + n); return iso(d); };
const monatVon = (s) => s.slice(0, 7);

/** „Morgen“, „Do 24. Dez.“ - kurz für Listen */
export function kurz(s, heute) {
  if (s === heute) return "Heute";
  if (s === plusTage(heute, 1)) return "Morgen";
  const d = ausIso(s);
  return `${TAGNAME[d.getDay()].slice(0, 2)} ${d.getDate()}. ${MONATE[d.getMonth()].slice(0, 3)}.`;
}
/** „Noch 3× schlafen“ - für Kinder statt „in 3 Tagen“. */
export function schlafen(tage) {
  if (tage <= 0) return "Heute!";
  if (tage === 1) return "Morgen!";
  return sachlich() ? `in ${tage} Tagen` : `Noch ${tage}× schlafen`;
}
export function tagText(s, heute) {
  if (s === heute) return "Heute";
  if (s === plusTage(heute, 1)) return "Morgen";
  const d = ausIso(s);
  return `${TAGNAME[d.getDay()]}, ${d.getDate()}. ${MONATE[d.getMonth()]}`;
}

/** Die 6×7 Felder des Monatsblatts (Montag zuerst), mit Tagen der Nachbarmonate. */
export function felder(monat) {
  const erster = ausIso(monat + "-01");
  const start = new Date(erster);
  start.setDate(1 - ((erster.getDay() + 6) % 7));
  return Array.from({ length: 42 }, (_, i) => { const d = new Date(start); d.setDate(start.getDate() + i); return iso(d); });
}

export default {
  symbol: "📅",
  oeffne(box, api) {
    const { inhalt, hilfe } = kopf(box, "📅 Kalender", "");
    const z = { d: null, wahl: null, ansicht: "blatt", tagWahl: 0, form: null, formZeile: 0, auswahl: null, auswahlWahl: 0, loeschen: null };

    async function lade(monat = "") {
      try {
        z.d = await api.hole("/api/kalender" + (monat ? "?monat=" + monat : ""));
        if (!z.wahl) z.wahl = z.d.heute;
      } catch (fehler) { inhalt.replaceChildren(el("div", { class: "meldung-fehler", text: fehler.message })); return; }
      zeige();
    }
    const ereignisse = (s) => (z.d?.tage?.[s] || []);
    const eigeneAm = (s) => (z.d?.eigene || []).filter((e) => e.datum === s);

    function zeige() {
      if (!z.d) return;
      if (z.form) return zeigeForm();
      if (z.ansicht === "tag") return zeigeTag();
      zeigeBlatt();
    }

    /* ------------------------------------------------ Monatsblatt + rechte Spalte */
    function zeigeBlatt() {
      hilfe.textContent = "Pfeile Tag wählen · OK öffnen · Bild ↑ ↓ Monat · STOP zurück";
      const [j, m] = z.d.monat.split("-").map(Number);
      const ferien = new Set(z.d.ferientage || []);
      const raster = el("div", { class: "kal-raster" }, ...WOCHE.map((w) => el("div", { class: "kal-kopf", text: w })),
        ...felder(z.d.monat).map((s, i) => {
          const ev = monatVon(s) === z.d.monat ? ereignisse(s) : [];
          const k = ["kal-tag"];
          if (monatVon(s) !== z.d.monat) k.push("fremd");
          if (s === z.d.heute) k.push("heute");
          if (s === z.wahl) k.push("gewaehlt");
          if (i % 7 >= 5) k.push("wochenende");
          if (ferien.has(s)) k.push("ferien");
          if (ev.some((x) => x.art === "feiertag" || x.art === "fest")) k.push("fest");
          return el("div", { class: k.join(" ") }, el("span", { class: "kal-zahl", text: String(ausIso(s).getDate()) }),
            el("span", { class: "kal-symbole" }, ...ev.slice(0, 3).map((x) => bild(x.symbol))));
        }));
      const tag = el("div", { class: "kal-tagbox" }, el("h3", { text: tagText(z.wahl, z.d.heute) }),
        ...(ereignisse(z.wahl).length ? ereignisse(z.wahl).map((x) => ereignisZeile(x)) :
          [el("p", { class: "leise", text: z.d.darf_eintragen ? "Noch nichts los. OK – selbst etwas eintragen!" : "Noch nichts los." })]));
      const cds = el("div", { class: "kal-countdowns" }, ...(z.d.countdowns || []).map((c) =>
        el("div", { class: "kal-countdown" + (c.tage <= 1 ? " bald" : "") }, el("span", { class: "kal-cd-symbol" }, bild(c.symbol)),
          el("span", { class: "kal-cd-text" }, el("b", { text: c.titel + (c.alter ? ` (${c.alter})` : "") }), el("span", { text: schlafen(c.tage) })))));
      const bald = (z.d.bald || []).filter((t) => t.datum !== z.wahl).flatMap((t) => t.ereignisse.map((x) => ({ t: t.datum, x }))).slice(0, 5);
      const demnaechst = bald.length ? el("div", { class: "kal-bald" }, el("h4", { text: "Demnächst" }),
        ...bald.map(({ t, x }) => el("div", { class: "kal-bald-zeile" }, el("span", { class: "kal-bald-tag", text: kurz(t, z.d.heute) }),
          bild(x.symbol), el("span", { text: x.titel + (x.alter ? ` (${x.alter})` : "") })))) : null;
      inhalt.replaceChildren(el("div", { class: "kal-seite" },
        el("div", { class: "kal-links" }, el("h3", { class: "kal-monat", text: `${MONATE[m - 1]} ${j}` }), raster),
        el("div", { class: "kal-rechts" }, cds, tag, demnaechst)));
    }
    function ereignisZeile(x) {
      return el("div", { class: "kal-ereignis " + x.art }, el("span", { class: "kal-e-symbol" }, bild(x.symbol)),
        el("span", { class: "kal-e-text", text: x.titel + (x.alter ? ` wird ${x.alter}` : "") }),
        el("span", { class: "kal-e-zeit", text: x.zeit ? `${x.zeit} Uhr` : x.von === "kind" ? "von dir" : "" }));
    }
    async function waehle(s) {
      z.wahl = s;
      if (monatVon(s) !== z.d.monat) await lade(monatVon(s)); else zeige();
      ton("bewegen");
    }

    /* ------------------------------------------------ Tagesansicht */
    function tagEintraege() {
      const eigen = new Set(eigeneAm(z.wahl).map((e) => e.id));
      const aus = ereignisse(z.wahl).map((x) => ({ symbol: x.symbol, titel: x.titel + (x.alter ? ` wird ${x.alter}` : ""),
        zeile: x.zeit ? `${x.zeit} Uhr` : "", rechts: eigen.has(x.id) ? (z.loeschen === x.id ? "OK = wirklich löschen" : "🗑️ OK löscht") : "",
        id: eigen.has(x.id) ? x.id : null }));
      if (z.d.darf_eintragen) aus.push({ symbol: "➕", titel: "Etwas eintragen", neu: true, eintragen: true });
      return aus;
    }
    function zeigeTag() {
      hilfe.textContent = "↑ ↓ wählen · OK · STOP zurück";
      const l = tagEintraege();
      z.tagWahl = Math.min(z.tagWahl, Math.max(0, l.length - 1));
      inhalt.replaceChildren(el("div", { class: "kal-tagseite" }, el("h3", { class: "kal-monat", text: tagText(z.wahl, z.d.heute) }),
        liste(l, z.tagWahl, { sichtbar: 6, leer: "An diesem Tag ist nichts eingetragen." })));
    }
    async function tagOk() {
      const x = tagEintraege()[z.tagWahl];
      if (!x) return;
      if (x.eintragen) { neueForm(); return; }
      if (!x.id) { ton("bewegen"); return; }
      if (z.loeschen !== x.id) { z.loeschen = x.id; ton("bewegen"); zeige(); return; }
      try {
        await api.sende("/api/kalender/loeschen", { id: x.id });
        api.hinweis("Gelöscht 🗑️"); ton("ok");
        z.loeschen = null;
        await lade(z.d.monat);
      } catch (fehler) { api.hinweis(fehler.message, 4000); ton("fehler"); }
    }

    /* ------------------------------------------------ Eintragen */
    function neueForm() {
      z.form = { titel: "", symbol: "📌", datum: z.wahl < z.d.heute ? z.d.heute : z.wahl, zeit: "", erinnern: true };
      z.formZeile = 0; z.auswahl = null;
      ton("ok"); zeige();
    }
    const ZEILEN = ["was", "symbol", "tag", "zeit", "erinnern", "speichern"];
    function zeigeForm() {
      const f = z.form;
      if (z.auswahl) return zeigeAuswahl();
      hilfe.textContent = "↑ ↓ Zeile · ← → ändern · OK · STOP abbrechen";
      const zeile = (name, titel, wert) => el("div", { class: "kal-form-zeile" + (ZEILEN[z.formZeile] === name ? " gewaehlt" : "") },
        el("span", { class: "kal-form-name", text: titel }), el("span", { class: "kal-form-wert" }, ...(Array.isArray(wert) ? wert : [wert])));
      const knoten = el("div", { class: "kal-form" }, el("h3", { class: "kal-monat", text: "➕ In den Kalender eintragen" }),
        zeile("was", "Was?", f.titel || "OK – aussuchen oder selbst schreiben"),
        zeile("symbol", "Bild", [el("span", { text: "‹ " }), bild(f.symbol), el("span", { text: " ›" })]),
        zeile("tag", "Wann?", `‹ ${tagText(f.datum, z.d.heute)} ›`),
        zeile("zeit", "Uhrzeit", `‹ ${f.zeit ? f.zeit + " Uhr" : "ganzer Tag"} ›`),
        zeile("erinnern", "Erinnern", f.zeit ? (f.erinnern ? "🔔 15 Minuten vorher" : "🔕 nein") : "–"),
        zeile("speichern", "", el("span", { class: "kal-speichern", text: "💾 Speichern" })));
      if (f.tippen) {                       /* wie im Messenger: die Tasten bauen den Text (kein Eingabefeld - Pfeile bleiben Navigation) */
        knoten.append(el("p", { class: "leise", text: "Mit der Tastatur tippen · OK fertig · ⌫ löschen" }),
          el("div", { class: "kal-tippen" }, el("span", { text: f.titel }), el("span", { class: "schreibmarke", text: "▏" })));
      }
      inhalt.replaceChildren(knoten);
    }
    function zeigeAuswahl() {
      hilfe.textContent = "↑ ↓ wählen · OK · STOP zurück";
      const l = [{ symbol: "✏️", titel: "Selbst schreiben (Tastatur)", tippen: true }, ...z.d.vorschlaege];
      inhalt.replaceChildren(el("div", { class: "kal-tagseite" }, el("h3", { class: "kal-monat", text: "Was steht an?" }), liste(l, z.auswahlWahl, { sichtbar: 7 })));
      z.auswahl = l;
    }
    function formAendern(richtung) {
      const f = z.form, name = ZEILEN[z.formZeile];
      if (name === "symbol") { const i = SYMBOLE.indexOf(f.symbol); f.symbol = SYMBOLE[(Math.max(0, i) + richtung + SYMBOLE.length) % SYMBOLE.length]; }
      else if (name === "tag") { const neu = plusTage(f.datum, richtung); if (neu >= z.d.heute) f.datum = neu; }
      else if (name === "zeit") {
        const schritte = ["", ...Array.from({ length: 61 }, (_, i) => { const min = 6 * 60 + i * 15; return `${String(Math.floor(min / 60)).padStart(2, "0")}:${String(min % 60).padStart(2, "0")}`; })];
        const i = schritte.indexOf(f.zeit);
        f.zeit = schritte[(Math.max(0, i) + richtung + schritte.length) % schritte.length];
      } else if (name === "erinnern") f.erinnern = !f.erinnern;
      else return;
      ton("bewegen"); zeige();
    }
    async function speichern() {
      const f = z.form;
      if (!f.titel.trim()) { api.hinweis("Was steht an? Erst oben „Was?“ aussuchen."); ton("fehler"); z.formZeile = 0; zeige(); return; }
      try {
        await api.sende("/api/kalender/eintrag", { titel: f.titel, symbol: f.symbol, datum: f.datum, zeit: f.zeit, erinnern: Boolean(f.zeit && f.erinnern) });
        api.hinweis("Eingetragen ✔ 📅"); ton("sieg");
        z.wahl = f.datum; z.form = null; z.ansicht = "blatt";
        await lade(monatVon(f.datum));
      } catch (fehler) { api.hinweis(fehler.message, 5000); ton("fehler"); }
    }

    lade();
    return {
      taste(t) {
        if (!z.d) return t !== "Escape" && t !== "Backspace";
        if (z.form) {
          const f = z.form;
          if (f.tippen) {                                         /* Tastatur: Buchstaben bauen den Titel */
            if (t === "Enter" || t === "Escape" || t === "ArrowDown" || t === "ArrowUp") { f.tippen = false; f.titel = f.titel.trim(); if (t !== "Escape") z.formZeile = 1; ton("ok"); zeige(); return true; }
            if (t === "Backspace") { f.titel = [...f.titel].slice(0, -1).join(""); zeige(); return true; }
            if ([...t].length === 1 && f.titel.length < 40) { f.titel += t; zeige(); }
            return true;
          }
          if (z.auswahl) {
            if (t === "ArrowUp" || t === "ArrowDown") { const n = z.auswahl.length; z.auswahlWahl = (z.auswahlWahl + (t === "ArrowUp" ? n - 1 : 1)) % n; ton("bewegen"); zeigeAuswahl(); return true; }
            if (t === "Enter" || t === " ") {
              const x = z.auswahl[z.auswahlWahl];
              z.auswahl = null;
              if (x.tippen) f.tippen = true; else { f.titel = x.titel; f.symbol = x.symbol; z.formZeile = 2; }
              ton("ok"); zeige(); return true;
            }
            if (t === "Escape" || t === "Backspace") { z.auswahl = null; zeige(); return true; }
            return true;
          }
          if (t === "ArrowUp" || t === "ArrowDown") { z.formZeile = (z.formZeile + (t === "ArrowUp" ? ZEILEN.length - 1 : 1)) % ZEILEN.length; ton("bewegen"); zeige(); return true; }
          if (t === "ArrowLeft" || t === "ArrowRight") { formAendern(t === "ArrowLeft" ? -1 : 1); return true; }
          if (t === "Enter" || t === " ") {
            const name = ZEILEN[z.formZeile];
            if (name === "was") { z.auswahlWahl = 0; zeigeAuswahl(); ton("ok"); return true; }
            if (name === "speichern") { speichern(); return true; }
            formAendern(1); return true;
          }
          if (t === "Escape" || t === "Backspace") { z.form = null; ton("bewegen"); zeige(); return true; }
          return true;
        }
        if (z.ansicht === "tag") {
          const n = tagEintraege().length;
          if (t === "ArrowUp" || t === "ArrowDown") { if (n) z.tagWahl = (z.tagWahl + (t === "ArrowUp" ? n - 1 : 1)) % n; z.loeschen = null; ton("bewegen"); zeige(); return true; }
          if (t === "Enter" || t === " ") { tagOk(); return true; }
          if (t === "Escape" || t === "Backspace") { z.ansicht = "blatt"; z.loeschen = null; ton("bewegen"); zeige(); return true; }
          return true;
        }
        const schritt = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[t];
        if (schritt) { waehle(plusTage(z.wahl, schritt)); return true; }
        if (t === "PageUp" || t === "PageDown") {
          const d = ausIso(z.d.monat + "-01"); d.setMonth(d.getMonth() + (t === "PageUp" ? -1 : 1));
          waehle(iso(d)); return true;
        }
        if (t === "Enter" || t === " ") { z.ansicht = "tag"; z.tagWahl = 0; ton("ok"); zeige(); return true; }
        if (t === "Home") { waehle(z.d.heute); return true; }
        return t !== "Escape" && t !== "Backspace";
      },
      schliesse() {},
    };
  },
};
