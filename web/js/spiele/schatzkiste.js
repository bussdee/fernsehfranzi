/* FernsehFranzi 9.3 - Meine Schatzkiste: drei Türen auf dem Dachboden. Hier: Eingang und Überraschungspost (schatzkiste.py, ueberraschungen.py);
 * die Zeitkapsel steht in zeitkapsel.js, das Jahrbuch in jahrbuch.js. */
import { el, franzi, protokoll, stufe } from "../gemeinsam.js";
import { waehlbar, knopf, seitenFokus, hilfe } from "../bausteine.js";
import { ton, konfetti } from "./kern.js";
import { motiveDa } from "./spielgrafik.js";
import { flaechen } from "./abenteuer.js";
import { andenkenKarte } from "./spielstand.js";
import { kapseln } from "./zeitkapsel.js";
import { jahrbuch } from "./jahrbuch.js";

for (const href of ["/css/spielgrafik.css", "/css/postfach.css", "/css/schatzkiste.css"]) if (!document.querySelector(`link[href="${href}"]`)) document.head.append(el("link", { rel: "stylesheet", href }));

export const datum = (iso, lang = true) => new Date(iso + "T12:00").toLocaleDateString("de-DE", lang ? { day: "numeric", month: "long", year: "numeric" } : { day: "numeric", month: "long" });
const tageBis = (iso, heute) => Math.round((Date.parse(iso + "T12:00Z") - Date.parse(heute + "T12:00Z")) / 864e5);
const inTagen = (n) => (n <= 0 ? "heute" : n === 1 ? "morgen" : `in ${n} Tagen`);

export default {
  titel: "Meine Schatzkiste", symbol: "🎁",
  oeffne(box, api) {
    const wurzel = el("div", { class: "b-wurzel ab sk" });
    box.append(wurzel);
    let d = null, ansicht = null, tot = false;
    const fehler = (e) => { api.hinweis(e.message || "Das hat nicht geklappt."); ton("fehler"); };

    /** Neue Seite. inhalt: Knoten unter der Überschrift. Rückgabe: Fokus */
    function seite(klasse, [titel, unter = "", marke = ""], inhalt, fuss = [["OK", "auswählen"], ["STOP", "zurück"]]) {
      ansicht?.ende?.(); ansicht = null; flaechen().frei(wurzel);
      wurzel.className = "b-wurzel ab sk " + klasse;
      wurzel.replaceChildren(el("div", { class: "ab-seite" }, el("header", { class: "ab-kopf" }, el("div", {}, el("h1", { text: titel }), unter ? el("p", { text: unter }) : null),
        marke ? el("div", { class: "ab-marke", text: marke }) : null), ...inhalt.filter(Boolean), hilfe(...fuss)));
      const f = seitenFokus(wurzel, { ton });
      f.waehle(wurzel.querySelector("[data-start]") || wurzel.querySelector("[data-f]"));
      return f;
    }
    const zurueckTaste = (t) => t === "Escape" || t === "Backspace";
    const ctx = { api, wurzel, seite, fehler, zurueckTaste, stand: () => d, setze: (neu) => { d = neu; }, zeige: (a) => { ansicht = a; }, heim: (id) => eingang(id), lebt: () => !tot, datum };

    /* ---------------------------------------------------------------- Eingang */
    function eingang(start = "") {
      const offen = d.post.pakete.filter((p) => !p.morgen).length, reif = d.kapseln.filter((k) => k.reif && !k.geoeffnet).length, zu = d.kapseln.filter((k) => !k.reif);
      const naechste = zu.length ? Math.min(...zu.map((k) => k.tage)) : 0;
      const tuer = (id, sym, name, text, zahl, tun) => { const k = waehlbar(el("button", { class: "sk-tuer" }, el("i", { text: sym }), el("b", { text: name }), el("span", { text }), zahl ? el("em", { text: String(zahl) }) : null), () => { ton("ok"); tun(); });
        if (id === (start || "post")) k.dataset.start = "1"; return k; };
      const post = d.post, morgen = post.pakete.some((p) => p.morgen);
      const f = seite("sk-eingang", ["Meine Schatzkiste", "Post von Franzi, ein Geheimnis für später und dein Buch des Jahres."], [el("div", { class: "sk-boden" },
        el("img", { class: "sk-kiste" + (offen && stufe() !== "aus" ? " wackelt" : ""), src: "/bilder/spiele/schatzkiste/kiste.png", alt: "", draggable: "false" }),
        el("div", { class: "sk-tueren" },
          tuer("post", "🎁", "Überraschungspost", offen ? (offen === 1 ? "Ein Päckchen wartet auf dich!" : `${offen} Päckchen warten auf dich!`) : morgen ? "Morgen darfst du das nächste öffnen" : post.naechstes ? `Neue Post ${inTagen(tageBis(post.naechstes, d.heute))}` : "Alle Päckchen sind offen", offen, () => postSeite()),
          tuer("kapsel", "⏳", "Zeitkapsel", reif ? "Eine Kapsel darf auf!" : zu.length ? (naechste === 1 ? "Morgen geht eine auf" : `Die nächste geht in ${naechste} Tagen auf`) : "Schreib dir selbst, für später", reif, () => kapseln(ctx)),
          tuer("buch", "📖", "Jahrbuch", "Blättern und ausdrucken", 0, () => jahrbuch(ctx))))]);
      ansicht = { taste: (t) => f.taste(t), haupt: true };
    }

    /* ---------------------------------------------------------------- Überraschungspost */
    function postSeite(start = "") {
      const p = d.post, neu = p.pakete.slice(0, 4);
      const paket = (x, i) => {
        const k = waehlbar(el("button", { class: `sk-paket sk-${x.art}` + (x.morgen ? " morgen" : stufe() !== "aus" ? " wackelt" : "") }, el("i", { text: x.art === "brief" ? "✉" : "🎁" }), x.art === "fest" ? el("u", { text: x.zeichen }) : null,
          el("b", { text: x.titel.replace(/(.{5,})päckchen/, "$1\u00adpäckchen") }), el("span", { text: x.morgen ? "Morgen geht es auf" : x.warten ? `Dahinter ${x.warten === 1 ? "wartet noch eins" : `warten noch ${x.warten}`}` : "Aufmachen!" })), () => {
          if (x.morgen) { ton("fehler"); api.hinweis("Ein Päckchen am Tag. Morgen darfst du das nächste öffnen."); } else auspacken(x, k);
        });
        if (!i && !start) k.dataset.start = "1";
        return k;
      };
      const satz = el("div", { class: "sk-satz", "aria-label": "Franzis geheimer Satz" }, ...p.satz.map((w) => el("span", {}, ...[...w].map((b) => el("i", { class: b === "_" ? "" : "da", text: b === "_" ? "" : b })))));
      const funde = el("div", { class: "sk-funde", "data-rollt": "" }, ...Array.from({ length: p.gesamt }, (_, i) => {
        const x = p.funde[i];
        if (!x) return el("div", { class: "sk-fund leer", text: String(i + 1) });
        const k = waehlbar(el("button", { class: "sk-fund" }, el("i", { text: x.zeichen })), () => { ton("ok"); brief({ ...x, art_paket: "woche", von: "Franzi" }, { alt: true }); }, { name: x.fund });
        if (x.id === start) k.dataset.start = "1";
        return k;
      }));
      const leer = el("div", { class: "sk-leer" }, el("div", {}, franzi("froh")), el("p", { text: p.naechstes ? `Heute ist nichts im Kasten. Neue Post kommt ${inTagen(tageBis(p.naechstes, d.heute))}.` : "Du hast alle Päckchen geöffnet. Wahnsinn!" }));
      const briefe = p.briefe.length ? knopf(`✉ Alte Briefe (${p.briefe.length})`, () => { ton("ok"); briefeSeite(); }, "sk-alt") : null;
      const f = seite("sk-post", ["Überraschungspost", "Jede Woche ein Päckchen. Jedes bringt einen Buchstaben für den geheimen Satz.", `${p.funde.length} von ${p.gesamt}`],
        [el("div", { class: "sk-oben" }, neu.length ? el("div", { class: "sk-pakete" }, ...neu.map(paket)) : leer, el("div", { class: "sk-geheim" }, el("h2", { text: "Der geheime Satz" }), satz, briefe)), funde]);
      ansicht = { taste: (t) => (zurueckTaste(t) ? (eingang("post"), true) : f.taste(t)) };
    }
    function briefeSeite() {
      const f = seite("sk-post", ["Alte Briefe", "Alles, was du schon geöffnet hast."], [el("div", { class: "sk-briefe", "data-rollt": "" }, ...[...d.post.briefe].reverse().map((b) => waehlbar(el("button", { class: "sk-briefzeile" }, el("i", { text: "✉" }), el("b", { text: `Von ${b.von}` }), el("span", { text: datum(b.tag) }), el("p", { text: b.text })),
        () => { ton("ok"); brief({ zeichen: "✉", fund: `Brief von ${b.von}`, brief: b.text, von: b.von, art_paket: "brief" }, { alt: true, zurueck: briefeSeite }); })))]);
      ansicht = { taste: (t) => (zurueckTaste(t) ? (postSeite(), true) : f.taste(t)) };
    }
    let packt = false;
    async function auspacken(x, k) {
      if (packt) return;
      packt = true; ton("ok"); k.classList.add("auf");
      try {
        const [a] = await Promise.all([api.sende("/api/schatzkiste/oeffnen", { id: x.id }), new Promise((ok) => setTimeout(ok, stufe() === "aus" ? 0 : 700))]);
        if (tot) return;
        if (!a.inhalt) { api.hinweis("Beim Ausprobieren bleibt das Päckchen zu."); k.classList.remove("auf"); return; }
        d = a;
        brief(a.inhalt); ton("sieg");
        if (stufe() !== "aus") konfetti(wurzel);
        andenkenKarte(a.neu);
      } catch (e) { k.classList.remove("auf"); fehler(e); }
      finally { packt = false; }
    }

    /** Der Brief aus dem Päckchen, mit Aufgabe oder Rätsel */
    function brief(x, { alt = false, zurueck = null } = {}) {
      const heim = () => { ton("ok"); (zurueck || (() => postSeite(alt ? x.id : "")))(); };
      const fakt = el("div", { class: "sk-fakt", hidden: x.art === "frage" && !alt }, el("b", { text: "Stimmt wirklich!" }), el("p", { text: x.fakt || "" }));
      const reihe = el("div", { class: "ab-knoepfe" }), aufgabe = el("p", { class: "sk-aufgabe", text: x.aufgabe || "" });
      const fertig = (text) => { const k = knopf(text, heim); k.dataset.start = "1"; return k; };
      const einKnopf = (text) => { const k = fertig(text); reihe.replaceChildren(k); return k; };
      if (x.art === "frage" && !alt) {
        x.antworten.forEach((t, i) => { const k = knopf(t, () => {
          if (i === x.richtig) { ton("sieg"); aufgabe.textContent = `Genau! ${t}.`; fakt.hidden = false; f.waehle(einKnopf("Schön!")); }
          else { ton("fehler"); k.disabled = true; delete k.dataset.f; k.classList.add("falsch"); f.waehle(reihe.querySelector("[data-f]")); }
        }); if (!i) k.dataset.start = "1"; reihe.append(k); });
      } else if (x.art === "app") {
        const k = knopf(x.knopf, () => { ton("ok"); api.oeffneApp?.(x.app); }); if (!alt) k.dataset.start = "1";
        const z = knopf(alt ? "Zurück" : "Später", heim); if (alt) z.dataset.start = "1";
        reihe.append(k, z);
      } else einKnopf(alt ? "Zurück" : x.art === "tun" ? "Mach ich!" : "Danke!");
      const n = (x.brief || "").length, art = n > 260 ? " lang" : n < 130 && !x.aufgabe ? " kurz" : "";
      const f = seite("sk-lesen", [x.fund, ""], [el("div", { class: "sk-blatt" + art }, el("div", { class: "sk-bild" }, el("i", { text: x.zeichen }),
        x.buchstabe ? el("div", { class: "sk-buchstabe" }, el("span", { text: "Dein Buchstabe" }), el("b", { text: x.buchstabe })) : null, x.diamanten ? el("div", { class: "sk-dia", text: `+${x.diamanten} 💎` }) : null),
      el("div", { class: "sk-text" }, el("p", { class: "sk-brief", text: x.brief }), el("p", { class: "sk-von", text: x.von === "Franzi" ? "Deine Franzi" : x.von }),
        x.aufgabe ? aufgabe : null, x.fakt ? fakt : null, reihe))], [["OK", "auswählen"], ["STOP", "zurück"]]);
      ansicht = { taste: (t) => (zurueckTaste(t) ? (heim(), true) : f.taste(t)), pruefen: x };
    }

    wurzel.append(el("p", { class: "ab-laedt", text: "Franzi sucht den Schlüssel …" }));
    Promise.all([api.hole("/api/schatzkiste"), motiveDa("🎁✉⏳📖🔒")]).then(([a]) => { if (!tot) { d = a; eingang(); } })
      .catch((e) => { protokoll("schatzkiste")(e); if (!tot) fehler(e); });
    return {
      taste(t) {
        if (!ansicht) return false;
        if (ansicht.haupt && zurueckTaste(t)) return false;
        return ansicht.taste(t);
      },
      schliesse() { tot = true; ansicht?.ende?.(); flaechen().schluss(wurzel); },
      pruefen: () => ansicht?.pruefen, stand: () => d,
    };
  },
};
