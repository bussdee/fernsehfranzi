/* FernsehFranzi 9 (P11) – „Mein Konto“, Reiter Vereinbarung: ansehen, zustimmen oder selbst eine Änderung vorschlagen.
 * Pfeile wählen, OK drückt. Beim Ändern streicht OK eine Regel oder holt sie zurück; neue Regeln kommen über die Bildschirmtastatur. */
import { el } from "../gemeinsam.js";
import { schreibtastatur } from "../schreibtastatur.js";
import { ton } from "./kern.js";

const tag = (zeit) => new Date(zeit).toLocaleDateString("de-DE", { day: "numeric", month: "long", year: "numeric" });

/** neu(): neu zeichnen · Rückgabe { laden, zeige(drin), taste(t), ziele() } – taste gibt false zurück, wenn es oben hinausgeht */
export function vereinbarung(api, neu) {
  let v = null, fehler = "", wahl = 0, entwurf = null, schreibt = null, text = "", ziele = [];
  const holen = () => api.hole("/api/vereinbarung").then((d) => { v = d.vereinbarung; fehler = ""; }).catch((f) => { fehler = f.message || "Die Vereinbarung ist gerade nicht erreichbar."; });
  const handeln = (d) => api.sende("/api/vereinbarung", { ...d, nr: v.nr }).then((a) => { v = a.vereinbarung; entwurf = null; wahl = 0; ton("ok"); neu(); })
    .catch(async (f) => { api.hinweis(f.message); ton("fehler"); await holen(); neu(); });
  function schreiben() {
    text = "";
    schreibt = schreibtastatur({ art: "zeile", max: v.grenzen.zeichen, ton, geaendert: (t) => { text = t; const feld = document.querySelector(".vb-feld"); if (feld) feld.textContent = t || " "; },
      fertig: () => { const t = text.trim(); schreibt = null; if (t && !entwurf.some((r) => r.text === t)) entwurf.push({ text: t, neu: true }); neu(); } });
    neu();
  }
  const bleibt = () => entwurf.filter((r) => !r.weg);

  function zeige(drin) {
    if (!v) return el("p", { class: "leise", text: fehler || "Einen Moment …" });
    ziele = [];
    const ziel = (name, tun, klasse = "") => { const i = ziele.push(tun) - 1; return el("div", { class: `vb-ziel ${klasse}` + (drin && i === wahl ? " gewaehlt" : ""), text: name, onclick: tun }); };
    const karte = (titel, ...k) => el("section", { class: "kt-karte" }, el("h3", { text: titel }), ...k.filter(Boolean));
    const liste = (regeln, klasse = () => "") => el("ul", { class: "vb-liste" }, ...regeln.map((r) => el("li", { class: klasse(r), text: r })));
    if (schreibt) return el("div", { class: "vb-schreiben" }, el("h3", { text: "Neue Regel" }), el("div", { class: "vb-feld", text: text || " " }), schreibt.knoten);
    const o = v.offen, teile = [];
    if (entwurf) {
      teile.push(karte("Dein Vorschlag", el("p", { class: "kt-klein", text: "OK streicht eine Regel oder holt sie zurück." }),
        ...entwurf.map((r) => ziel(r.text, () => { if (r.neu) entwurf.splice(entwurf.indexOf(r), 1); else r.weg = !r.weg; ton("ok"); neu(); }, r.weg ? "weg" : r.neu ? "neu" : "")),
        bleibt().length < v.grenzen.regeln ? ziel("+ Regel schreiben", schreiben, "knopfig") : null,
        ziel("Vorschlag schicken", () => handeln({ aktion: "vorschlagen", regeln: bleibt().map((r) => r.text) }), "knopfig"),
        ziel("Abbrechen", () => { entwurf = null; wahl = 0; neu(); }, "knopfig")));
    } else {
      teile.push(karte(v.gilt ? `Gilt seit ${tag(v.gilt.seit)}` : "Vereinbarung", v.gilt ? liste(v.gilt.regeln) : el("p", { class: "kt-zeile", text: "Noch nichts vereinbart." }),
        el("p", { class: "kt-klein", text: "Eine Änderung gilt erst, wenn du und deine Eltern zugestimmt haben." })));
      const aendern = ziel.bind(null, v.gilt || o ? "Änderung vorschlagen" : "Regeln vorschlagen", () => { entwurf = ((o || v.gilt)?.regeln || []).map((r) => ({ text: r })); wahl = 0; ton("ok"); neu(); }, "knopfig");
      if (o) {
        teile.push(karte(o.meiner ? "Dein Vorschlag wartet auf deine Eltern" : "Vorschlag deiner Eltern",
          o.regeln.length ? liste(o.regeln, (r) => (o.neu.includes(r) ? "neu" : "")) : el("p", { class: "kt-zeile", text: "Die Vereinbarung soll aufgehoben werden." }),
          o.weg.length ? el("p", { class: "kt-klein", text: "Fällt weg:" }) : null, o.weg.length ? liste(o.weg, () => "weg") : null,
          o.meiner ? null : ziel("Zustimmen", () => handeln({ aktion: "zustimmen" }), "knopfig"),
          o.meiner ? ziel("Zurückziehen", () => handeln({ aktion: "zurueckziehen" }), "knopfig") : ziel("Nicht zustimmen", () => handeln({ aktion: "ablehnen" }), "knopfig"), aendern()));
      } else teile.push(karte("Ändern", aendern()));
      if (v.verlauf.length) teile.push(karte("Frühere Fassungen", ...v.verlauf.slice(-3).reverse().flatMap((f) => [el("p", { class: "kt-klein", text: `${tag(f.seit)} bis ${tag(f.bis)}` }), liste(f.regeln)])));
    }
    wahl = Math.min(wahl, ziele.length - 1);
    return el("div", { class: "kt-raster vb" + (entwurf ? " eins" : "") }, ...teile);
  }
  return {
    zeige, ziele: () => (v ? 1 : 0), schreibt: () => Boolean(schreibt),
    laden: () => { v = null; entwurf = schreibt = null; wahl = 0; return holen().then(neu); },
    taste(t) {
      if (schreibt) { schreibt.taste(t); return true; }
      if (t === "Escape" || t === "Backspace") { if (!entwurf) return false; entwurf = null; wahl = 0; ton("bewegen"); neu(); return true; }
      if (t === "ArrowUp" && wahl === 0) return false;
      const d = { ArrowUp: -1, ArrowLeft: -1, ArrowDown: 1, ArrowRight: 1 }[t];
      if (d) { wahl = Math.max(0, Math.min(ziele.length - 1, wahl + d)); ton("bewegen"); neu(); return true; }
      if (t === "Enter" || t === " ") ziele[wahl]?.();
      return true;
    },
  };
}
