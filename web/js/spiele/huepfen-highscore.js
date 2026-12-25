/* FernsehFranzi 8.0.151 - Highscore für „Franzi hüpft“: Punkte aus Zeit und gesammelten Sachen, Namenseingabe mit der
 * Fernbedienung, Bestenliste je Level (gespeichert auf dem Fernseher: /api/huepfen/highscore).
 *
 * Punkte = Sterne × 10 (eine Münze zählt 5 Sterne) + Extras × 25 (Herz, Schlüssel, Flügel, Pilz, Blase, Magnet, Kanone)
 *        + Zeitbonus: für jede Sekunde unter der Richtzeit 10 Punkte. Richtzeit = 20 s + 0,4 s je Spalte des Levels.
 */
import { el } from "../gemeinsam.js";
import { ton } from "./kern.js";

export const PLAETZE = 10;
export const EXTRAS = "hkWGQUP";

/** reine Rechnung (auch für Tests): {sterne, extras, sek, laenge} → {punkte, sternPunkte, extraPunkte, bonus, richtzeit} */
export function punkteRechnen({ sterne = 0, extras = 0, sek = 0, laenge = 60 }) {
  const richtzeit = Math.round(20 + laenge * 0.4);
  const sternPunkte = Math.max(0, sterne) * 10, extraPunkte = Math.max(0, extras) * 25;
  const bonus = Math.max(0, Math.floor(richtzeit - sek)) * 10;
  return { punkte: sternPunkte + extraPunkte + bonus, sternPunkte, extraPunkte, bonus, richtzeit };
}

export const zeitText = (sek) => `${Math.floor(sek / 60)}:${String(Math.floor(sek % 60)).padStart(2, "0")}`;

/** Kommt das Ergebnis in die Liste (Top 10)? */
export function kommtRein(liste, punkte) {
  return (liste || []).length < PLAETZE || punkte > (liste[liste.length - 1]?.punkte ?? -1);
}

const NAMEN_KEY = "ff-huepfen-namen";
const gemerkteNamen = () => { try { return JSON.parse(localStorage.getItem(NAMEN_KEY) || "[]").filter((n) => typeof n === "string"); } catch (_) { return []; } };
const nameMerken = (n) => { try { localStorage.setItem(NAMEN_KEY, JSON.stringify([n, ...gemerkteNamen().filter((x) => x !== n)].slice(0, 6))); } catch (_) { /* ohne */ } };

const BUCHSTABEN = [..."ABCDEFGHIJ", ..."KLMNOPQRST", ..."UVWXYZÄÖÜ-"];
const SPALTEN = 10;

/**
 * Ergebnis zeigen, ggf. Namen eingeben lassen, eintragen, Bestenliste zeigen.
 * box: Spielbereich; api: {sende}; level: Schlüssel; liste: bisherige Bestenliste; ergebnis: {sek, sterne, extras, laenge};
 * fertig(): zurück ins Menü. Gibt {taste} zurück.
 */
export function highscoreAblauf(box, api, { level, titel, liste = [], ergebnis, fertig }) {
  const r = punkteRechnen(ergebnis);
  const zusammen = el("div", { class: "hsc-zusammen" },
    el("span", { text: `⏱ ${zeitText(ergebnis.sek)}` }), el("span", { text: `⭐ ${ergebnis.sterne} → ${r.sternPunkte}` }),
    el("span", { text: `🎁 ${ergebnis.extras} → ${r.extraPunkte}` }), el("span", { text: `⚡ Zeitbonus ${r.bonus}` }));
  const kopf = el("div", { class: "hsc-kopf" }, el("h2", { text: `🏁 ${titel} geschafft!` }), zusammen,
    el("div", { class: "hsc-punkte", text: `🏆 ${r.punkte} Punkte` }));
  const unten = el("div", { class: "hsc-unten" });
  box.replaceChildren(el("div", { class: "hsc" }, kopf, unten));
  let taste = () => true;

  function listeZeigen(eintraege, platz, text) {
    unten.replaceChildren(
      el("h3", { text: "🏆 Bestenliste" }),
      eintraege.length ? el("ol", { class: "hsc-liste" }, ...eintraege.map((e, i) => el("li", { class: i + 1 === platz ? "neu" : "" },
        el("b", { text: e.name }), el("span", { text: `${e.punkte}` }), el("small", { text: zeitText(e.zeit || 0) }))))
        : el("p", { text: "Noch niemand in der Liste." }),
      el("p", { class: "hsc-hinweis", text: text || "OK = weiter" }));
    const ab = performance.now() + 700;
    taste = (t) => { if (performance.now() >= ab && (t === "Enter" || t === " " || t === "Escape" || t === "Backspace")) { ton("ok"); fertig(); } return true; };
  }

  async function eintragen(name) {
    nameMerken(name);
    try {
      const a = await api.sende("/api/huepfen/highscore", { level, name, punkte: r.punkte, zeit: Math.round(ergebnis.sek),
                                                            sterne: ergebnis.sterne, extras: ergebnis.extras });
      ton(a.platz === 1 ? "sieg" : "ok");
      listeZeigen(a.liste, a.platz, a.platz === 1 ? "🥇 Neuer Rekord! OK = weiter" : `Platz ${a.platz}! OK = weiter`);
    } catch (e) { ton("fehler"); listeZeigen(liste, 0, "⚠️ " + (e.message || "Speichern ging nicht.") + " · OK = weiter"); }
  }

  function namenEingabe() {
    const bekannt = [...new Set([...gemerkteNamen(), ...liste.map((e) => e.name)])].slice(0, 6);
    const t = namensTastatur(unten, { titel: "Du kommst in die Bestenliste! Wie heißt du?", vorschlaege: bekannt.map((n) => ["🙂 " + n, n]),
      hinweis: "Pfeile wählen · OK nimmt den Buchstaben · STOP löscht · ✔ Fertig trägt ein",
      ok: (n) => { taste = () => true; eintragen(n); },
      abbruch: () => { ton("bewegen"); listeZeigen(liste, 0, "Ohne Namen nicht eingetragen · OK = weiter"); } });
    taste = t;
  }

  if (kommtRein(liste, r.punkte)) namenEingabe();
  else listeZeigen(liste, 0, "Diesmal nicht in den Top 10 – probier es nochmal! OK = weiter");
  return { taste: (t) => taste(t) };
}

/**
 * 8.0.152: Namen mit der Fernbedienung eintippen (auch für Level-Namen im Baukasten). Zeichnet in „ziel“ und gibt die
 * Tasten-Funktion zurück. vorschlaege: [[Text, Name], …] (erste Reihe, OK übernimmt den Namen); start: schon da stehender Name;
 * ok(name) mit dem fertigen Namen; abbruch(), wenn STOP bei leerem Namen gedrückt wird.
 */
export function namensTastatur(ziel, { titel, hinweis, vorschlaege = [], start = "", max = 16, mehr = "", ok, abbruch }) {
  let name = String(start || "").slice(0, max), zeile = 0, spalte = 0;
  const reihen = [];
  if (vorschlaege.length) reihen.push(vorschlaege.map(([text, wert]) => ({ art: "name", wert, text })));
  for (let i = 0; i < BUCHSTABEN.length; i += SPALTEN) reihen.push(BUCHSTABEN.slice(i, i + SPALTEN).map((b) => ({ art: "zeichen", wert: b, text: b })));
  if (mehr) reihen.push([...mehr].map((b) => ({ art: "zeichen", wert: b, text: b })));          /* v9: Satzzeichen für Liedtexte */
  reihen.push([{ art: "zeichen", wert: " ", text: "␣ Leer" }, { art: "weg", text: "⌫ Löschen" }, { art: "ok", text: "✔ Fertig" }]);
  if (name) { zeile = reihen.length - 1; spalte = 2; }                 /* Name steht schon: gleich auf ✔ */
  const feld = el("div", { class: "hsc-name" });
  const raster = el("div", { class: "hsc-tasten" }, ...reihen.map((reihe) => el("div", { class: "hsc-reihe" },
    ...reihe.map((k) => el("div", { class: "hsc-taste " + k.art, text: k.text })))));
  ziel.replaceChildren(el("h3", { text: titel }), feld, raster, el("p", { class: "hsc-hinweis", text: hinweis || "Pfeile wählen · OK nimmt den Buchstaben · STOP löscht · ✔ Fertig" }));
  const zeig = () => {
    feld.textContent = (name || " ") + "▏";
    raster.querySelectorAll(".hsc-reihe").forEach((rz, i) => rz.querySelectorAll(".hsc-taste").forEach((k, j) => k.classList.toggle("gewaehlt", i === zeile && j === spalte)));
  };
  zeig();
  const ab = performance.now() + 700;                     /* gehaltene Tasten (Laufen, Springen, OK im Dialog) nicht mitnehmen */
  let fertig = false;
  return (t) => {
    if (fertig || performance.now() < ab) return true;
    if (t === "ArrowLeft") spalte = (spalte + reihen[zeile].length - 1) % reihen[zeile].length;
    else if (t === "ArrowRight") spalte = (spalte + 1) % reihen[zeile].length;
    else if (t === "ArrowUp" || t === "ArrowDown") {
      const alt = reihen[zeile].length;
      zeile = (zeile + (t === "ArrowUp" ? reihen.length - 1 : 1)) % reihen.length;
      spalte = Math.min(reihen[zeile].length - 1, Math.round(spalte * (reihen[zeile].length - 1) / Math.max(1, alt - 1)));
    } else if (t === " ") { if (name && !name.endsWith(" ") && name.length < max) name += " "; }   /* echte Tastatur: Leertaste = Leerzeichen */
    else if (t === "Enter") {
      const k = reihen[zeile][spalte];
      if (k.art === "name") { name = String(k.wert).slice(0, max); zeile = reihen.length - 1; spalte = 2; }
      else if (k.art === "zeichen") { if (name.length < max) name += name && !name.endsWith(" ") ? k.wert.toLowerCase() : k.wert; }
      else if (k.art === "weg") name = name.slice(0, -1);
      else if (k.art === "ok") {
        const n = name.trim().replace(/\s+/g, " ");
        if (!n) { ton("fehler"); return true; }
        fertig = true; ok(n); return true;
      }
      ton("ok", { laut: 0.2 });
    } else if (t === "Escape" || t === "Backspace") {
      if (name) name = name.slice(0, -1);
      else { fertig = true; abbruch?.(); return true; }
    } else if (/^[\p{L}\p{N} -]$/u.test(t) || (t.length === 1 && mehr.includes(t))) { if (name.length < max) name += t; }       /* echte Tastatur: tippen */
    else return true;
    ton("bewegen");
    zeig();
    return true;
  };
}
