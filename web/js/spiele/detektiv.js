/* FernsehFranzi 9.0.2 - Kachel „Detektiv & Abenteuer“: die Spiele der Familienfabrik direkt von der Startseite.
 * Drei Karten, dahinter fabrikspiele.js. Die Kachel erscheint erst, wenn die Spieldaten einmal geladen sind (Hub.kacheln). */
import { el } from "../gemeinsam.js";
import { ton } from "./kern.js";
import { buehne, txt, motiv, kopfzeile, karte } from "./fabrik-teile.js";
import { oeffneFabrik, stilLaden } from "./fabrikspiele.js";

const SYMBOL = { detektiv: "🔎", abenteuer: "🗺️", quiz: "💡" };

export default {
  symbol: "🔎",
  oeffne(box, api) {
    let teil = null, zu = false, gemerkt = "";
    async function menue() {
      await stilLaden();
      if (zu) return;
      box.classList.add("b-wurzel", "fabrik");
      const b = teil = buehne(box, api), hinaus = () => api.schliessen();
      const d = await b.lade("/api/kinderwelten/spiele", hinaus);
      if (!d) return;
      const karten = d.eintraege.filter((x) => x.eigen).map((x) => {
        const k = karte("fa-fall fa-wahl b-papier", () => auf(x.adresse), motiv({ symbol: SYMBOL[x.adresse] }), txt("b", "", x.titel.replace(/^\S+\s/, "")), txt("small", "", x.anriss), x.rechts ? txt("em", "", x.rechts) : null);
        if (x.adresse === gemerkt) k.dataset.start = "";
        return k;
      });
      if (!karten.length) { b.frage("Das klappt gerade nicht.", "Die Spiele sind gerade nicht da. Versuch es später noch einmal.", [["Zurück", hinaus]], { zurueck: hinaus }); return; }
      b.blatt([kopfzeile("Detektiv & Abenteuer", "Worauf hast du heute Lust?"), el("div", { class: "fa-faelle", "data-rollt": "", style: `--n: ${karten.length}` }, ...karten),
        b.tasten(["← →", "wählen"], ["OK", "öffnen"])], { klasse: "fa-auswahl", zurueck: hinaus });
    }
    async function auf(art) {
      ton("ok");
      gemerkt = art;
      teil.schliesse();
      teil = null;
      const s = await oeffneFabrik(box, api, art, menue);
      if (zu) s.schliesse(); else teil ??= s;
    }
    menue();
    return { taste: (t) => (teil ? teil.taste(t) : t !== "Escape" && t !== "Backspace"), schliesse() { zu = true; teil?.schliesse(); } };
  },
};
