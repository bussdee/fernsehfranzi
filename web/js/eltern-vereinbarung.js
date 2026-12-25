/* FernsehFranzi 9 (P11) – Eltern-Seite: Vereinbarung mit der jugendlichen Person. Es gilt nur, was beide bestätigt haben (Server: vereinbarung.py). */
import { hole, sende, el } from "./gemeinsam.js";
import { karte, hilfe, knopf, eingabe, zeige, fehlerText } from "./eltern-helfer.js";

const tag = (zeit) => new Date(zeit).toLocaleDateString("de-DE", { day: "numeric", month: "long", year: "numeric" });
const punkte = (regeln, klasse = () => "") => el("ul", { class: "vb-liste" }, ...regeln.map((r) => el("li", { class: klasse(r), text: r })));

export function karteVereinbarung(start) {
  if (!start) return null;
  const box = el("div", {});
  let v = start, entwurf = null;
  const handeln = async (d) => {
    try {
      v = (await sende("/api/eltern/vereinbarung", { ...d, nr: v.nr })).vereinbarung;
      entwurf = null; zeige("Gespeichert ✔");
    } catch (e) {
      zeige(fehlerText(e), true);
      const neu = await hole("/api/eltern/vereinbarung").catch(() => null);        /* Entwurf bleibt stehen */
      if (neu) v = neu.vereinbarung;
    }
    zeichne();
  };
  const bearbeiten = () => { entwurf = [...((v.offen || v.gilt)?.regeln || []), ""]; zeichne(); return Promise.resolve(); };

  function schreiben() {
    return el("div", {}, ...entwurf.map((r, i) => el("div", { class: "eh-reihe eng vb-regel" },
      eingabe(r, (w) => { entwurf[i] = w; }, { type: "text", maxlength: v.grenzen.zeichen, class: "eh-breit", placeholder: "Neue Regel", "aria-label": `Regel ${i + 1}`, oninput: (e) => { entwurf[i] = e.target.value; } }),
      knopf("×", () => { entwurf.splice(i, 1); zeichne(); return Promise.resolve(); }, "leise rund", ""))),
    el("div", { class: "eh-reihe" },
      entwurf.length < v.grenzen.regeln ? knopf("+ Regel", () => { entwurf.push(""); zeichne(); return Promise.resolve(); }, "leise", "") : null,
      knopf("Vorschlag schicken", () => handeln({ aktion: "vorschlagen", regeln: entwurf }), "haupt", ""),
      knopf("Abbrechen", () => { entwurf = null; zeichne(); return Promise.resolve(); }, "leise", "")));
  }
  function zeichne() {
    const o = v.offen;
    box.replaceChildren(karte("🤝 Vereinbarung",
      v.gilt ? el("div", {}, el("b", { text: `Gilt seit ${tag(v.gilt.seit)}` }), punkte(v.gilt.regeln)) : el("p", { class: "eh-hilfe", text: "Noch nichts vereinbart." }),
      o && !entwurf ? el("div", { class: "vb-offen" }, el("b", { text: o.meiner ? "Euer Vorschlag wartet auf euer Kind" : "Vorschlag von eurem Kind" }),
        o.regeln.length ? punkte(o.regeln, (r) => (o.neu.includes(r) ? "neu" : "")) : el("p", { text: "Die Vereinbarung soll aufgehoben werden." }),
        o.weg.length ? el("div", {}, el("small", { text: "Fällt weg:" }), punkte(o.weg, () => "weg")) : null,
        el("div", { class: "eh-reihe" }, ...(o.meiner ? [knopf("Zurückziehen", () => handeln({ aktion: "zurueckziehen" }), "leise", "")]
          : [knopf("Zustimmen", () => handeln({ aktion: "zustimmen" }), "haupt", ""), knopf("Nicht zustimmen", () => handeln({ aktion: "ablehnen" }), "leise", "")]))) : null,
      entwurf ? schreiben() : knopf(o || v.gilt ? "Änderung vorschlagen" : "Regeln vorschlagen", bearbeiten, "", ""),
      v.verlauf.length ? el("details", { class: "eh-mehr" }, el("summary", { text: "Frühere Fassungen" }), ...v.verlauf.slice().reverse().map((f) =>
        el("div", {}, el("small", { text: `${tag(f.seit)} bis ${tag(f.bis)}` }), punkte(f.regeln)))) : null,
      hilfe("Haltet hier zusammen fest, was bei euch gilt. Eine Änderung gilt erst, wenn beide zugestimmt haben: ihr hier, euer Kind am Fernseher unter „Mein Konto“. " +
            "Die Vereinbarung stellt nichts am Fernseher um. Zeiten und Freigaben ändert ihr weiter in den Einstellungen.")));
  }
  zeichne();
  return box;
}
