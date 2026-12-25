/* FernsehFranzi 8.0.32 / 8.1 - „Mein Konto“: alles, was dem Kind gehört, an einem Ort - mit Reitern.
 *   ⏳ Heute      Zeit heute (je Zeit-Art), Sperrzeit, Bonus mit Herkunft, „Um mehr Zeit bitten“ (8.0.35)
 *   ✨ Verdienen  wo es heute noch Diamanten gibt, OK öffnet die App dazu (9.0.4, server: verdienen.py)
 *   📅 Woche      Minuten am Fernseher, Diamanten und Lernaufgaben je Tag, Serie und Schatztruhe
 *   💎 Diamanten  Kontostand, Level mit Fortschritt, das Sparziel zum Aussuchen (9.0.6), die letzten Bewegungen
 *   🏅 Sticker    das Sticker-Album (8.1: vorher eigene Kachel)
 *   🎟️ Gutschein  Code vom Zettel einlösen (8.1: vorher eigene Kachel)
 * Bedienung (Fernbedienung, Controller, Tastatur): ← → wechselt den Reiter, ↓ oder OK geht in den Reiter hinein,
 * dort bewegen die Pfeile (Pfeile = immer Navigation), ↑ ganz oben geht zurück zu den Reitern. STOP: im Reiter zurück zu
 * den Reitern, auf den Reitern schließt es. Ziffern springen von überall in den Gutschein. Keine Dauer-Animation. */
import { el, bild, protokoll, sichtbarMachen } from "../gemeinsam.js";
import { kopf, konfetti, ton } from "./kern.js";
import { vereinbarung } from "./vereinbarung.js";

const TAGE = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
const min = (n) => (n == null ? "–" : n >= 60 ? `${Math.floor(n / 60)} h ${String(n % 60).padStart(2, "0")} min` : `${n} min`);
const datum = (tag) => new Date(tag + "T12:00:00").toLocaleDateString("de-DE", { day: "numeric", month: "numeric" });
const STICKER_SPALTEN = 8;
const TASTEN = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", "OK"];
/* 8.0.35: Zeile „Um Zeit bitten“ - Text je nach Stand der letzten Bitte von heute */
function bitteText(b) {
  if (b.stand === "offen") return `🙋 Gefragt um ${b.zeit} – Mama oder Papa antworten gleich.`;
  if (b.stand === "ja") return b.minuten === "frei" ? "🎉 Mama oder Papa sagen ja: heute ohne Limit!" : `🎉 Mama oder Papa schenken dir ${b.minuten} Minuten!`;
  if (b.stand === "nein") return "Mama oder Papa sagen: heute keine Extra-Zeit.";
  return "";
}
const karte = (titel, ...kinder) => el("section", { class: "kt-karte" }, el("h3", { text: titel }), ...kinder.filter(Boolean));

export default {
  symbol: "📊",
  oeffne(box, api) {
    const { inhalt, punkte, hilfe } = kopf(box, "📊 Mein Konto", "");
    box.classList.add("konto");
    const leiste = el("div", { class: "seite-reiter kt-reiter" });
    const flaeche = el("div", { class: "kt-flaeche" });
    inhalt.replaceChildren(el("div", { class: "kt-wurzel" }, leiste, flaeche));
    let k = null, reiter = [], nr = 0, drin = false, wahl = 0, sticker = null, stickerFehler = "", einblick = null, einblickFehler = "";
    let ziel = api.start || "";
    const vb = vereinbarung(api, () => { if (art() === "vereinbarung") zeige(); });
    const g = { code: "", pos: 0, sperre: false, meldung: "", gut: null };      /* Gutschein */

    /* ------------------------------------------------ Laden */
    function laden() {
      return api.hole("/api/mein-konto").then((neu) => {
        k = neu;
        reiter = [["heute", "⏳ Heute"], ...(k.verdienen?.length ? [["verdienen", "✨ Verdienen"]] : []), ...(k.wochenkonto ? [["konto", "🗓️ Wochenkonto"]] : []), ["woche", k.wochenkonto ? "📅 7 Tage" : "📅 Woche"], ...(k.diamanten?.moeglich ? [["diamanten", "💎 Diamanten"]] : []),
                  ...(k.sachlich ? [] : [["sticker", "🏅 Sticker"]]), ["gutschein", "🎟️ Gutschein"], ...(k.einblick ? [["vereinbarung", "🤝 Vereinbarung"], ["einblick", "👁️ Was Eltern sehen"]] : [])];
        if (ziel) { nr = Math.max(0, reiter.findIndex(([id]) => id === ziel)); ziel = ""; }        /* 9.0.6: von der Diamanten-Marke */
        nr = Math.min(nr, reiter.length - 1);
        zeige();
      }).catch((f) => flaeche.replaceChildren(el("div", { class: "meldung-fehler", text: f.message })));
    }
    function stickerLaden() {
      api.hole("/api/sticker").then((d) => { sticker = d.sticker || []; if (art() === "sticker") zeige(); })
        .catch((f) => { stickerFehler = f.message || "Das Album ist gerade nicht erreichbar."; protokoll("/api/sticker")(f); if (art() === "sticker") zeige(); });
    }
    function einblickLaden() {                             /* immer frisch: Die Regeln können sich gerade geändert haben */
      einblick = null; einblickFehler = "";
      api.hole("/api/einblick").then((d) => { einblick = d.karten; if (art() === "einblick") zeige(); })
        .catch((f) => { einblickFehler = f.message || "Die Übersicht ist gerade nicht erreichbar."; protokoll("/api/einblick")(f); if (art() === "einblick") zeige(); });
    }
    flaeche.replaceChildren(el("div", { class: "leise", text: "Einen Moment …" }));
    laden();

    const art = () => reiter[nr]?.[0];
    /* Wie viele Ziele hat der aktuelle Reiter (für die Pfeile im Inneren)? 0 = nichts zum Auswählen */
    function ziele() {
      if (!k) return 0;
      if (art() === "heute") return bitteMoeglich() ? 1 : 0;
      if (art() === "diamanten") return sparWahl().length;
      if (art() === "sticker") return (sticker || []).length;
      if (art() === "gutschein") return TASTEN.length;
      if (art() === "vereinbarung") return vb.ziele();
      if (art() === "verdienen") return k.verdienen.length;
      if (art() === "einblick") return (einblick || []).length;
      return 0;
    }

    /* ------------------------------------------------ Zeichnen */
    function zeige() {
      if (!k) return;
      leiste.replaceChildren(...reiter.map(([, name], i) => el("span", { class: "seite-reiter-knopf" + (i === nr ? " an" : "") + (i === nr && !drin ? " fokus" : ""), text: name })));
      const teil = { heute: zeigeHeute, verdienen: zeigeVerdienen, konto: zeigeWochenkonto, woche: zeigeWoche, diamanten: zeigeDiamanten, sticker: zeigeSticker, einblick: zeigeEinblick, vereinbarung: () => vb.zeige(drin), gutschein: zeigeGutschein }[art()]();
      flaeche.replaceChildren(teil);
      flaeche.classList.toggle("drin", drin);
      const d = k.diamanten || {};
      punkte.textContent = [d.moeglich ? `${d.stand} 💎` : "", k.sticker && !k.sachlich ? `🏅 ${k.sticker.gesammelt}/${k.sticker.gesamt}` : ""].filter(Boolean).join(" · ");
      hilfe.textContent = drin
        ? (art() === "vereinbarung" && vb.schreibt() ? "Pfeile wählen · OK schreibt · STOP fertig" : art() === "gutschein" ? "Ziffern tippen · Pfeile + OK · STOP zurück zu den Reitern" : "Pfeile wählen · OK · STOP zurück zu den Reitern")
        : (ziele() ? "← → Reiter · ↓ oder OK hinein · STOP zurück" : "← → Reiter · STOP zurück");
      const gewaehlt = flaeche.querySelector(".gewaehlt");
      if (gewaehlt) sichtbarMachen(gewaehlt);
    }

    /* ---------- ⏳ Heute */
    const bitteMoeglich = () => { const b = k.zeitbitte; return Boolean(b && b.aktiv && !k.heute.ohne_limit && b.stand !== "offen" && !b.warten_min); };
    function zeigeHeute() {
      const h = k.heute, b = k.zeitbitte;
      const anteil = h.ohne_limit || h.erlaubt_min == null ? 0 : Math.min(1, h.genutzt_min / Math.max(1, h.erlaubt_min));
      let bitte = null;
      if (b && b.aktiv && !h.ohne_limit) {
        const text = bitteText(b);
        bitte = bitteMoeglich()
          ? el("div", { class: "kt-bitte" + (drin ? " gewaehlt" : "") }, text ? el("small", { text }) : null, el("b", { text: "🙋 Um mehr Zeit bitten – OK drücken" }))
          : el("div", { class: "kt-bitte gefragt" }, el("span", { text: text || (b.warten_min === -1 ? "Heute hast du schon oft gefragt. Morgen wieder!" : `In ${b.warten_min} Minuten darfst du wieder fragen.`) }));
      }
      const zeit = karte("⏳ Meine Zeit heute", el("div", { class: "kt-gross", text: h.ohne_limit ? k.sachlich ? "ohne Limit" : "ohne Limit 🎉" : `${min(h.rest_min)} übrig` }),
        k.wochenkonto ? el("div", { class: "kt-zeile", text: `Im Wochenkonto noch ${min(k.wochenkonto.rest_min)}` }) : null,
        h.ohne_limit ? null : el("div", { class: "kt-balken" }, el("span", { style: `width:${(anteil * 100).toFixed(0)}%` })),
        el("div", { class: "kt-zeile", text: `${k.sachlich ? "Genutzt" : "Gespielt"}: ${min(h.genutzt_min)}` + (h.erlaubt_min != null && !h.ohne_limit ? ` von ${min(h.erlaubt_min)}` : "") }),
        ...(h.toepfe || []).filter((t) => t.art !== "bildschirm").map((t) => el("div", { class: "kt-zeile kt-topf" },
          el("span", { text: `${t.symbol} ${t.name} noch` }), el("b", { text: h.ohne_limit ? "frei" : min(t.rest_min) }),
          t.extra_min ? el("small", { text: `+${t.extra_min} Bonus` }) : el("small"))),
        !h.toepfe && h.gaming_rest_min != null ? el("div", { class: "kt-zeile", text: `🎮 Spiele noch: ${min(h.gaming_rest_min)}` }) : null,
        h.sperre ? el("div", { class: "kt-zeile kt-sperre", text: `${h.sperre.nacht ? "🌙" : "⏸️"} ${h.sperre.name} ${h.sperre.jetzt ? "bis" : "ab"} ${h.sperre.uhr} Uhr` }) : null,
        el("div", { class: "kt-klein", text: h.tagesart === "frei" ? "Heute ist ein freier Tag." : "Heute ist ein Schultag." }), bitte);
      /* 8.0.182: Bonuszeit bleibt bis Sonntagabend - was übrig ist, und der Übertrag aus den Vortagen als eigene Zeile */
      const bonus = karte(`🎁 Bonus: ${min(h.bonus_min)}`,
        ...(h.bonus.length ? h.bonus.slice().reverse().slice(0, 6).map((x) => el("div", { class: "kt-zeile kt-bonus" + (x.art === "uebertrag" ? " kt-uebertrag" : "") },
          el("span", { text: x.quelle }), el("b", { text: `+${x.min} min` }), el("small", { text: x.art === "uebertrag" ? "" : x.zeit })))
          : [el("div", { class: "kt-klein", text: k.sachlich ? "Heute noch kein Bonus." : "Noch kein Bonus. Extra-Zeit schenken dir Mama und Papa." })]),
        h.bonus_min && h.bonus_rest_min != null ? el("div", { class: "kt-zeile kt-bonus-rest" }, el("span", { text: "Davon noch übrig" }), el("b", { text: min(h.bonus_rest_min) })) : null,
        h.bonus_min ? el("div", { class: "kt-klein", text: `Bonuszeit verfällt nicht – sie bleibt bis ${h.bonus_bis || "Sonntagabend"}.` }) : null);
      const d = k.diamanten || {};
      const geschafft = karte("✅ Heute geschafft",
        d.moeglich ? el("div", { class: "kt-zeile", text: `💎 ${d.heute} ${d.heute === 1 ? "Diamant" : "Diamanten"} verdient` }) : null,
        el("div", { class: "kt-zeile", text: `📚 Gelernt: ${min(k.lernen_min)}` }),
        k.listen?.length ? el("div", { class: "kt-zeile", text: `📋 ${k.listen.join(", ")}` }) : null,
        k.nachrichten ? el("div", { class: "kt-zeile", text: `✉️ Nachrichten: ${k.nachrichten.gesendet} von ${k.nachrichten.grenze}` }) : null);
      return el("div", { class: "kt-raster" }, zeit, bonus, geschafft);
    }

    /* ---------- ✨ Verdienen (9.0.4) */
    const lohn = (e) => [e.dia ? `+${e.dia} 💎` : "", e.extra].filter(Boolean).join(" · ");
    function zeigeVerdienen() {
      const l = k.verdienen, zahl = { offen: 0, geschafft: 0 };
      const zeile = (e, i) => el("div", { class: `kt-tausch kt-lohn ${e.stand}` + (drin && i === wahl ? " gewaehlt" : ""), "data-id": e.id },
        bild(e.stand === "geschafft" ? "✅" : e.symbol, "icon kt-lohn-bild"),
        el("div", {}, el("span", { text: e.text }), e.hinweis ? el("small", { text: e.hinweis }) : null), el("b", { text: lohn(e) }));
      const block = (titel, stand) => { const x = l.map((e, i) => [e, i]).filter(([e]) => stand.includes(e.stand)); zahl[stand[0]] = x.length; return x.length ? karte(titel, ...x.map(([e, i]) => zeile(e, i))) : null; };
      const offen = block("⭐ Heute noch", ["offen", "wartet"]), immer = block("🔁 Geht immer wieder", ["immer"]), fertig = block("✅ Schon geholt", ["geschafft"]);
      const summe = l.filter((e) => e.stand === "offen").reduce((s, e) => s + e.dia, 0);
      return el("div", { class: "kt-verdienen" },
        el("p", { class: "kt-lohn-kopf", text: summe ? `Heute kannst du noch ${summe} 💎 holen.` : zahl.offen ? "Heute wartet noch etwas auf dich." : "Für heute hast du alles geholt. Stark!" }),
        el("div", { class: "kt-raster" }, ...[offen, el("div", { class: "kt-spalte" }, ...[immer, fertig].filter(Boolean))].filter(Boolean)));
    }
    function verdienenOeffnen(e) {
      if (e?.ziel) { ton("ok"); api.oeffneApp?.(e.ziel); }
      else api.hinweis(e?.id === "bewegung" ? "Franzi ruft dich, wenn die Bewegungspause beginnt." : "Das geht gerade nicht – schau später noch mal vorbei.");
    }

    /* ---------- 🗓️ Wochenkonto (v9, ab „Jugend“): Montag bis Sonntag, selbst eingeteilt */
    function zeigeWochenkonto() {
      const w = k.wochenkonto, groesste = Math.max(30, ...w.tage.map((t) => Math.max(t.min, t.hoechstens)));
      const uebrig = w.tage.filter((t) => t.heute || t.kommt).length;
      const rest = karte("🗓️ Diese Woche", el("div", { class: "kt-gross", text: `${min(w.rest_min)} übrig` }),
        el("div", { class: "kt-balken" }, el("span", { style: `width:${Math.min(100, Math.round(w.genutzt_min / Math.max(1, w.woche_min) * 100))}%` })),
        el("div", { class: "kt-zeile", text: `Genutzt: ${min(w.genutzt_min)} von ${min(w.woche_min)}` }),
        el("div", { class: "kt-zeile", text: w.ohne_limit ? "Heute ohne Limit" : `Heute noch höchstens ${min(w.heute_rest_min)}` }),
        w.rest_min && uebrig > 1 && w.rest_min / uebrig <= w.tag_max_min.schultag ? el("div", { class: "kt-klein", text: `Gleichmäßig verteilt: ${min(Math.floor(w.rest_min / uebrig))} am Tag bis Sonntag.` }) : null,
        !w.rest_min ? el("div", { class: "kt-klein", text: "Am Montag beginnt ein neues Wochenkonto." }) : null);
      const tage = karte("Tage", el("div", { class: "kt-woche kt-wk" }, ...w.tage.map((t) =>
        el("div", { class: "kt-tag" + (t.heute ? " heute" : "") + (t.kommt ? " kommt" : "") }, el("b", { text: t.kommt ? "" : String(t.min) }),
          el("i", { style: `height:${Math.round(t.min / groesste * 100)}%` }), el("small", { text: t.heute ? "heute" : TAGE[new Date(t.tag + "T12:00:00").getDay()] }),
          el("span", { class: "kt-tag-extra", text: `max. ${t.hoechstens}` })))),
        el("div", { class: "kt-klein", text: "Minuten je Tag. Geschenkte Zeit zählt nicht mit." }));
      const b = w.bettzeit;
      const regeln = karte("Regeln", el("div", { class: "kt-zeile", text: `Schultag: höchstens ${min(w.tag_max_min.schultag)}` }), el("div", { class: "kt-zeile", text: `Freier Tag: höchstens ${min(w.tag_max_min.frei)}` }),
        b ? el("div", { class: "kt-zeile", text: `Bettzeit: ${b.von} bis ${b.bis} Uhr` }) : null,
        b && (b.von_frei !== b.von || b.bis_frei !== b.bis) ? el("div", { class: "kt-zeile", text: `Vor freien Tagen: ${b.von_frei} bis ${b.bis_frei} Uhr` }) : null);
      const frueher = w.wochen.length ? karte("Frühere Wochen", ...w.wochen.slice().reverse().map((x) => el("div", { class: "kt-zeile kt-verlauf" }, el("span", { text: `Woche ab ${datum(x.montag)}` }), el("b", { text: min(x.min) })))) : null;
      return el("div", { class: "kt-raster kt-raster-woche" }, ...[tage, rest, frueher, regeln].filter(Boolean));
    }

    /* ---------- 📅 Woche */
    function zeigeWoche() {
      const w = k.woche, groesste = Math.max(30, ...w.map((t) => t.min));
      const summe = (f) => w.reduce((s, t) => s + (t[f] || 0), 0);
      const d = k.diamanten || {}, m = k.motivation;
      const balken = karte("📺 Minuten am Fernseher", el("div", { class: "kt-woche" }, ...w.map((t, i) =>
        el("div", { class: "kt-tag" + (i === w.length - 1 ? " heute" : "") }, el("b", { text: String(t.min) }),
          el("i", { style: `height:${Math.round(t.min / groesste * 100)}%` }), el("small", { text: i === w.length - 1 ? "heute" : TAGE[new Date(t.tag + "T12:00:00").getDay()] }),
          el("span", { class: "kt-tag-extra" }, d.moeglich ? el("span", { text: `💎${t.diamanten || 0}` }) : null, el("span", { text: `📚${t.lernen || 0}` }))))),
        el("div", { class: "kt-klein", text: "Nur was von deiner Zeit abgeht. " + (d.moeglich ? "Darunter: 💎 verdiente Diamanten und 📚 Lernaufgaben." : "Darunter: 📚 Lernaufgaben.") }));
      const zahlen = karte("🏁 Diese Woche",
        el("div", { class: "kt-zahlen" },
          el("div", {}, el("b", { text: min(summe("min")) }), el("small", { text: "am Fernseher" })),
          d.moeglich ? el("div", {}, el("b", { text: `${summe("diamanten")} 💎` }), el("small", { text: "verdient" })) : null,
          el("div", {}, el("b", { text: String(summe("lernen")) }), el("small", { text: "Lernaufgaben" })),
          el("div", {}, el("b", { text: String(w.filter((t) => t.lernen).length) }), el("small", { text: "Tage gelernt" }))));
      const truhe = m ? karte("🧰 Schatztruhe & Serie",
        el("div", { class: "kt-zeile", text: m.truhe.offen ? "Die Truhe ist schon offen – nächste Woche gibt es eine neue!" :
          m.truhe.bereit ? "🎉 Die Truhe ist voll – öffne sie in „Franzis Aufgaben“!" : `Noch ${Math.max(0, m.truhe.ziel - m.truhe.punkte)} Punkte bis zur Truhe` }),
        el("div", { class: "kt-balken kt-balken-gold" }, el("span", { style: `width:${Math.min(100, Math.round(m.truhe.punkte / Math.max(1, m.truhe.ziel) * 100))}%` })),
        el("div", { class: "kt-zeile", text: m.serie ? `🔥 ${m.serie} ${m.serie === 1 ? "Tag" : "Tage"} am Stück alle Aufgaben geschafft` : "🔥 Heute kannst du eine neue Serie starten!" }),
        m.serie_ziel ? el("div", { class: "kt-klein", text: `Bei ${m.serie_ziel} Tagen am Stück gibt es eine Belohnung.` + (m.joker ? " Einmal in der Woche darfst du aussetzen." : " Den freien Tag dieser Woche hast du schon genutzt.") }) : null) : null;
      return el("div", { class: "kt-raster kt-raster-woche" }, balken, zahlen, truhe);
    }

    /* ---------- 💎 Diamanten */
    /* 9.0.6: Sparziel - das Kind sucht sich etwas aus, der Balken steht auch auf der Startseite */
    const sparWahl = () => k.diamanten?.sparziel?.waehlbar || [];
    function zeigeDiamanten() {
      const d = k.diamanten, sz = d.sparziel?.ziel;
      const noch = d.je_level - d.im_level;
      const stand = karte("💎 Meine Diamanten", el("div", { class: "kt-diamant" }, bild("💎", "icon kt-diamant-bild"), el("b", { text: String(d.stand) })),
        el("div", { class: "kt-klein", text: `Insgesamt verdient: ${d.verdient}` }));
      const level = karte(`⭐ Level ${d.level}`, el("div", { class: "kt-balken kt-balken-gold" }, el("span", { style: `width:${Math.round(d.im_level / d.je_level * 100)}%` })),
        el("div", { class: "kt-zeile", text: `Noch ${noch} ${noch === 1 ? "Diamant" : "Diamanten"} bis Level ${d.level + 1}` }),
        el("div", { class: "kt-klein", text: d.franzi ? "Mit jedem Level bekommt Franzi neue Sachen und Räume." : "Jeder verdiente Diamant bringt dich dem nächsten Level näher." }));
      const ziel = karte("🎯 Mein Sparziel", ...(sz ? [
        el("div", { class: "kt-spar" }, bild(sz.symbol, "icon kt-lohn-bild"), el("b", { text: sz.name }), el("span", { text: `${sz.hat} von ${sz.preis} 💎` })),
        el("div", { class: "kt-balken kt-balken-gold" }, el("span", { style: `width:${Math.round(sz.hat / sz.preis * 100)}%` })),
        el("div", { class: "kt-klein", text: sz.fehlt ? `Noch ${sz.fehlt} ${sz.fehlt === 1 ? "Diamant" : "Diamanten"}, dann gehört es dir.` : "Geschafft! Du kannst es dir in Franzis Shop holen." })]
        : [el("div", { class: "kt-klein", text: sparWahl().length ? "Such dir unten etwas aus, auf das du sparen möchtest." : "Gerade gibt es nichts zum Aussuchen." })]));
      const wahlListe = sparWahl().length ? karte("🛍️ Worauf möchtest du sparen?", ...sparWahl().map((x, i) =>
        el("div", { class: "kt-tausch kt-lohn" + (drin && i === wahl ? " gewaehlt" : ""), "data-id": x.id }, bild(x.symbol, "icon kt-lohn-bild"),
          el("div", {}, el("span", { text: x.name }), el("small", { text: x.id === sz?.id ? "🎯 dein Sparziel" : x.von === "eltern" ? "von Mama oder Papa" : d.stand >= x.preis ? "reicht schon" : `noch ${x.preis - d.stand} 💎` })),
          el("b", { text: `${x.preis} 💎` })))) : null;
      const verlauf = karte("📜 Zuletzt", ...(d.verlauf.length ? d.verlauf.map((e) => el("div", { class: "kt-zeile kt-verlauf" + (e.anzahl < 0 ? " minus" : "") },
        el("b", { text: `${e.anzahl > 0 ? "+" : ""}${e.anzahl} 💎` }), el("span", { text: e.grund || (e.anzahl > 0 ? "verdient" : "ausgegeben") }), el("small", { text: datum(e.tag) })))
        : [el("div", { class: "kt-klein", text: "Noch keine Diamanten. Es gibt sie für „Mein Tag“, Franzis Aufgaben und den Lesepass!" })]));
      return el("div", { class: "kt-raster kt-raster-diamanten" }, ...[stand, ziel, wahlListe, el("div", { class: "kt-spalte" }, level, verlauf)].filter(Boolean));
    }

    /* ---------- 🏅 Sticker */
    function zeigeSticker() {
      if (!sticker) {
        if (!stickerFehler) stickerLaden();
        return el("div", { class: "leise", text: stickerFehler || "Das Album wird aufgeschlagen …" });
      }
      wahl = Math.min(wahl, Math.max(0, sticker.length - 1));
      const gesammelt = sticker.filter((s) => s.seit).length;
      const raster = el("div", { class: "sticker-raster", style: `grid-template-columns:repeat(${STICKER_SPALTEN},auto)` },
        ...sticker.map((s, i) => el("div", { class: "karte sticker-karte" + (s.seit ? " offen" : "") + (drin && i === wahl ? " gewaehlt" : "") },
          s.seit && s.bild ? el("img", { class: "sticker-bild", src: s.bild, alt: "" }) : el("span", { text: s.seit ? s.symbol : "❔" }))));
      const s = sticker[wahl];
      const info = !drin ? "↓ drücken und mit den Pfeilen durch dein Album blättern"
        : s ? (s.seit ? `${s.symbol} ${s.name} – gesammelt am ${new Date(s.seit).toLocaleDateString("de-DE")}` : `❔ Noch offen: ${s.bedingung}`) : "";
      return el("div", { class: "kt-sticker" },
        el("div", { class: "kt-sticker-kopf" }, el("b", { text: `${gesammelt} von ${sticker.length} gesammelt` }),
          el("div", { class: "kt-balken kt-balken-gold" }, el("span", { style: `width:${Math.round(gesammelt / Math.max(1, sticker.length) * 100)}%` }))),
        raster, el("p", { class: "kt-sticker-info", text: info }));
    }

    /* ---------- 👁️ Was sehen meine Eltern? (v9, Stufe „Jugend“; Inhalt aus den echten Einstellungen, server: einblick.py) */
    const EINBLICK = { sehen: "Sehen sie", teils: "Zum Teil", nicht: "Sehen sie nicht" };
    function zeigeEinblick() {
      if (!einblick) return el("p", { class: "leise", text: einblickFehler || "Einen Moment …" });
      return el("div", { class: "kt-raster kt-einblick" }, ...einblick.map((x, i) => {
        const k2 = karte(`${x.symbol} ${x.titel}`, el("span", { class: "kt-marke " + x.stand, text: EINBLICK[x.stand] }), ...x.punkte.map((p) => el("p", { text: p })));
        if (drin && i === wahl) k2.classList.add("gewaehlt");
        return k2;
      }));
    }

    /* ---------- 🎟️ Gutschein */
    function zeigeGutschein() {
      return el("div", { class: "gutschein kt-gutschein" }, el("p", { class: "leise", text: "Tipp den Code von deinem Gutschein-Zettel ein:" }),
        el("div", { class: "pinfeld gutschein-feld" }, ...Array.from({ length: 6 }, (_, i) => el("span", { text: g.code[i] || "" }))),
        el("div", { class: "gutschein-meldung" + (g.gut === true ? " gut" : g.gut === false ? " schlecht" : ""), text: g.meldung }),
        el("div", { class: "gutschein-tasten" }, ...TASTEN.map((t, i) => el("span", { class: "knopf" + (drin && i === g.pos ? " gewaehlt" : ""), text: t }))));
    }
    async function einloesen() {
      if (g.code.length !== 6 || g.sperre) return;
      g.sperre = true; g.meldung = "Einen Moment …"; g.gut = null; zeige();
      try {
        const antwort = await api.sende("/api/gutschein", { code: g.code });
        g.meldung = "🎉 " + antwort.meldung; g.gut = true;
        ton("sieg"); konfetti(box);
        laden();                                           /* Bonus und Zeit stehen gleich im Reiter „Heute“ */
      } catch (fehler) {
        g.meldung = fehler.message; g.gut = false; ton("fehler");
      }
      g.code = ""; g.sperre = false; zeige();
    }
    function ziffer(t) {
      if (t === "⌫") g.code = g.code.slice(0, -1);
      else if (t === "OK") { einloesen(); return; }
      else if (g.code.length < 6) { g.code += t; g.meldung = ""; g.gut = null; }
      if (g.code.length === 6) g.pos = 11;
      zeige();
    }

    /* ------------------------------------------------ Aktionen */
    function bitten() {
      api.sende("/api/zeitbitte", {}).then((b) => {
        k.zeitbitte = { ...b, aktiv: true, stand: b.stand || "offen" };
        drin = false; ton("ok"); zeige();
        if (b.schon) api.hinweis("Du hast schon gefragt – warte kurz auf die Antwort.");
      }).catch((f) => { api.hinweis(f.message); ton("fehler"); });
    }
    function sparen(x) {
      const weg = k.diamanten.sparziel.ziel?.id === x.id;
      api.sende("/api/sparziel", { id: weg ? "" : x.id }).then((s) => { k.diamanten.sparziel = s; ton(weg ? "bewegen" : "ok"); zeige(); })
        .catch((f) => { api.hinweis(f.message); ton("fehler"); });
    }
    function reiterWechsel(neu) {
      nr = (neu + reiter.length) % reiter.length; wahl = 0; drin = false; ton("bewegen");
      if (art() === "einblick") einblickLaden();
      if (art() === "vereinbarung") vb.laden();
      zeige();
    }

    function tasteDrin(t) {
      const a = art();
      if (a === "gutschein") {
        if (/^[0-9]$/.test(t)) { ziffer(t); return true; }
        if (t === "Backspace" && g.code) { ziffer("⌫"); return true; }
        if (t === "Enter" || t === " ") { ziffer(TASTEN[g.pos]); return true; }
        if (t === "ArrowUp" && g.pos < 3) { drin = false; zeige(); return true; }
        const schritt = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -3, ArrowDown: 3 }[t];
        if (schritt !== undefined) { const neu = g.pos + schritt; if (neu >= 0 && neu < TASTEN.length) { g.pos = neu; ton("bewegen"); zeige(); } return true; }
      } else if (a === "sticker") {
        const n = sticker?.length || 0;
        if (t === "ArrowUp" && wahl < STICKER_SPALTEN) { drin = false; zeige(); return true; }
        const d = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -STICKER_SPALTEN, ArrowDown: STICKER_SPALTEN }[t];
        if (d !== undefined && n) { wahl = Math.max(0, Math.min(n - 1, wahl + d)); ton("bewegen"); zeige(); return true; }
        if (t === "Enter" || t === " ") return true;
      } else if (a === "vereinbarung") {
        if (!vb.taste(t)) { drin = false; ton("bewegen"); zeige(); }
        return true;
      } else if (a === "einblick") {
        const n = (einblick || []).length;
        if (t === "ArrowUp" && wahl < 2) { drin = false; flaeche.scrollTop = 0; zeige(); return true; }
        const d = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -2, ArrowDown: 2 }[t];
        if (d !== undefined && n) { wahl = Math.max(0, Math.min(n - 1, wahl + d)); ton("bewegen"); zeige(); return true; }
      } else if (a === "verdienen") {
        const n = k.verdienen.length;
        if ((t === "ArrowUp" || t === "ArrowLeft") && wahl === 0) { drin = false; flaeche.scrollTop = 0; zeige(); return true; }
        const d = { ArrowUp: -1, ArrowLeft: -1, ArrowDown: 1, ArrowRight: 1 }[t];
        if (d) { wahl = Math.max(0, Math.min(n - 1, wahl + d)); ton("bewegen"); zeige(); return true; }
        if (t === "Enter" || t === " ") { verdienenOeffnen(k.verdienen[wahl]); return true; }
      } else if (a === "diamanten") {
        const n = sparWahl().length;
        if (t === "ArrowUp" && wahl === 0) { drin = false; flaeche.scrollTop = 0; zeige(); return true; }
        if (t === "ArrowUp" || t === "ArrowLeft") { wahl = Math.max(0, wahl - 1); ton("bewegen"); zeige(); return true; }
        if (t === "ArrowDown" || t === "ArrowRight") { wahl = Math.min(n - 1, wahl + 1); ton("bewegen"); zeige(); return true; }
        if (t === "Enter" || t === " ") { sparen(sparWahl()[wahl]); return true; }
      } else if (a === "heute") {
        if (t === "Enter" || t === " ") { if (bitteMoeglich()) bitten(); return true; }
        if (t === "ArrowUp") { drin = false; zeige(); return true; }
        if (t.startsWith("Arrow")) return true;
      }
      if (t === "Escape" || t === "Backspace") { drin = false; ton("bewegen"); zeige(); return true; }
      return true;
    }

    return {
      taste(t) {
        if (!k) return t !== "Escape" && t !== "Backspace";
        if (drin && art() === "vereinbarung" && vb.schreibt()) return tasteDrin(t);     /* Ziffern gehören dort dem Text */
        if (/^[0-9]$/.test(t)) {                            /* Ziffern = Gutschein-Code, egal wo man gerade ist */
          const i = reiter.findIndex(([a]) => a === "gutschein");
          if (art() !== "gutschein" || !drin) { nr = i; drin = true; g.pos = 0; }
          ziffer(t);
          return true;
        }
        if (drin) return tasteDrin(t);
        if (t === "ArrowLeft") { reiterWechsel(nr - 1); return true; }
        if (t === "ArrowRight") { reiterWechsel(nr + 1); return true; }
        if (t === "ArrowDown" || t === "Enter" || t === " ") {
          if (ziele()) { drin = true; wahl = 0; ton("ok"); zeige(); }
          return true;
        }
        if (t === "ArrowUp") return true;
        return t !== "Escape" && t !== "Backspace";       /* STOP auf den Reitern schließt */
      },
      schliesse() {},
    };
  },
};
