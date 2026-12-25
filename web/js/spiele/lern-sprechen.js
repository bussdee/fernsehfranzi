/* FernsehFranzi 9 - Lernort: Nachsprechen (Englisch). Franzi spricht vor, das Kind spricht nach. Es zählt nur, DASS gesprochen wurde:
 * keine Spracherkennung, nichts wird aufgenommen. OK = weiter ohne Sprechen. */
import { el, bild, protokoll } from "../gemeinsam.js";
import { hilfe, knopf, seitenFokus } from "../bausteine.js";
import { ton } from "./kern.js";
import { mikroOeffnen } from "./mikro.js";
import { sprichEnglisch, stoppeEnglisch } from "./englisch.js";
import { fachZeichen } from "./lern-bilder.js";

export async function sprechen(o, station) {
  const { box, api } = o;
  const { woerter } = await api.hole("/api/lernen/woerter?sid=" + encodeURIComponent(station.sid));
  const mik = await mikroOeffnen();
  if (!mik) { ton("fehler"); throw new Error("Kein Mikrofon gefunden. Steckt das Mikrofon am Fernseher?"); }
  const liste = woerter.map((w) => [Math.random(), w]).sort((a, b) => a[0] - b[0]).map((x) => x[1]).slice(0, 10);
  const wurzel = el("div", { class: "lo-seite lo-runde lo-sprechen" }), fokus = seitenFokus(wurzel, { ton });
  let nr = 0, gesprochen = 0, geschafft = 0, fertigBis = 0, hoertZu = false, lauf = 0, zu = false, ende = false;
  const bildBox = el("div", { class: "ls-bild" }), wort = el("h1"), de = el("p", { class: "la-tipp" }), balken = el("div", { class: "ls-balken" }, el("i")), satz = el("p", { class: "ls-satz" }), nummer = el("span", { class: "lr-nr" });
  wurzel.append(el("div", { class: "lr-kopf" }, fachZeichen("englisch"), el("div", { class: "lr-name" }, el("b", { text: station.name }), el("span", { text: "Nachsprechen" })), el("div", { class: "lr-weg" }), nummer),
    el("div", { class: "lr-mitte" }, el("div", { class: "lr-aufgabe" }, bildBox, wort, de, balken, satz)), hilfe(["PLAY", "noch mal hören"], ["OK", "weiter"], ["STOP", "zurück"]));
  box.replaceChildren(wurzel);

  async function vor() {
    const mein = ++lauf;
    hoertZu = false; gesprochen = 0; satz.textContent = "Hör gut zu …";
    const ok = await sprichEnglisch(liste[nr].en);
    await new Promise((r) => setTimeout(r, ok ? 350 : 0));             /* Nachhall abwarten */
    if (zu || mein !== lauf || fertigBis) return;
    satz.textContent = ok ? "Jetzt du: Sag es nach!" : "Sag es laut!"; hoertZu = true;
  }
  function zeige() {
    const w = liste[nr];
    bildBox.replaceChildren(bild(w.bild, "lb-bild")); wort.textContent = w.en; de.textContent = w.de;
    fertigBis = 0; balken.firstChild.style.transform = "scaleX(0)"; nummer.textContent = `${nr + 1} / ${liste.length}`;
    vor();
  }
  function weiter() { if (++nr < liste.length) zeige(); else fertig(); }
  function fertig() {
    aus(); ende = true;
    api.sende("/api/lernen/runde", { thema: "en:sprechen:" + station.sid.split("/")[1], name: `Nachsprechen ${station.name}`, richtig: geschafft, gesamt: liste.length }).catch(protokoll("/api/lernen/runde"));
    const z = knopf("Fertig", o.zurueck);
    wurzel.replaceChildren(el("div", { class: "lr-mitte" }, el("div", { class: "lr-aufgabe" }, el("h1", { text: geschafft === liste.length ? "Alle Wörter laut gesagt!" : `${geschafft} von ${liste.length} Wörtern laut gesagt` }),
      el("div", { class: "la-knoepfe" }, z, knopf("Noch einmal", () => o.nochmal(station))))), hilfe(["← →", "wählen"], ["OK", "los"]));
    fokus.waehle(z); ton("sieg");
  }
  const uhr = setInterval(() => {                                       /* 10-mal je Sekunde reicht (Pi 3) */
    const w = mik.lies();
    if (fertigBis) { if (performance.now() > fertigBis) weiter(); return; }
    if (!hoertZu) return;
    if (w.spricht) gesprochen += 0.1;
    balken.firstChild.style.transform = `scaleX(${Math.min(1, gesprochen / 0.4)})`;
    if (gesprochen >= 0.4) { geschafft++; ton("sieg"); satz.textContent = "Super gesagt!"; fertigBis = performance.now() + 1100; }
  }, 100);
  let offen = true;
  function aus() { if (!offen) return; offen = false; clearInterval(uhr); mik.stopp(); stoppeEnglisch(); }
  zeige();
  return {
    taste(t) {
      if (t === "Escape" || t === "Backspace") { o.zurueck(); return true; }
      if (ende) return fokus.taste(t);
      if (t === "Enter" || t === " ") { if (!fertigBis) { stoppeEnglisch(); ton("bewegen"); weiter(); } return true; }
      if (/^(MediaPlay|MediaPlayPause|p|P)$/.test(t)) { if (!fertigBis) vor(); return true; }
      return /^Arrow/.test(t);
    },
    schliesse() { zu = true; aus(); },
  };
}
