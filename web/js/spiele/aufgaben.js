/* FernsehFranzi 10 - „Heute für dich“ (vorher „Franzis Aufgaben“ und „Diamanten holen“ in Mein Konto): alles, was heute geht, an einem Ort.
 *   Heute            je Bereich (Mein Tag, Lernen, Bass und Musik, Franzi) die Aufgaben mit Lohn; OK öffnet sie gleich, STOP kommt hierher zurück
 *   Alles entdecken  was es zum Lernen, Üben und Musikmachen überhaupt gibt - auch das, was sie noch nie geöffnet hat
 *   Truhe & Sticker  Schatztruhe der Woche, Serie und Lern-Sticker
 * Nichts wird hier abgehakt: Der Server merkt selbst, was geschafft ist (verdienen.py, motivation.py). */
import { el, bild, franzi, protokoll } from "../gemeinsam.js";
import { waehlbar, knopf, hilfe, seitenFokus } from "../bausteine.js";
import { ton } from "./kern.js";

let gemerkt = { reiter: "heute", id: "" };                            /* nach dem Zurückkommen steht die Wahl, wo sie war */

export default {
  symbol: "⭐",
  oeffne(box, api) {
    box.className = "overlay b-wurzel b-seite b-rein hf";
    const kopfRechts = el("div", { class: "hf-marken" }), unter = el("p", { class: "hf-unter" }), reiterBox = el("nav", { class: "hf-reiter" }), flaeche = el("div", { class: "hf-flaeche", "data-rollt": "" });
    const figur = el("div", { class: "hf-figur" });
    box.append(el("header", { class: "hf-kopf" }, figur, el("div", {}, el("h1", { text: "Heute für dich" }), unter), kopfRechts), reiterBox, flaeche,
      hilfe(["← → ↑ ↓", "wählen"], ["OK", "öffnen"], ["STOP", "zurück"]));
    const fokus = seitenFokus(box, { ton });
    let d = null, a = null, zu = false, reiter = api.start || gemerkt.reiter;

    const lohn = (e) => (e.dia ? `+${e.dia} 💎` : "");
    function zeile(e, aktion, rechts) {
      const fertig = e.stand === "geschafft", k = el("button", { class: `hf-zeile ${e.stand || ""}`, type: "button", tabindex: "-1", "data-id": e.id || `${e.ziel}-${e.start}-${e.name}` },
        bild(fertig ? "✅" : e.stand === "wartet" ? "⏳" : e.symbol), el("span", { class: "hf-text" }, el("b", { text: e.text && !e.name ? e.text : e.name }), (e.name ? e.text : e.hinweis) ? el("small", { text: e.name ? e.text : e.hinweis }) : null),
        rechts ? el("span", { class: "hf-lohn", text: rechts }) : null);
      return waehlbar(k, aktion);
    }
    function oeffne(e) {
      if (!e.ziel) return api.hinweis(e.id === "bewegung" ? "Franzi ruft dich, wenn die Bewegungspause beginnt." : "Das geht gerade nicht. Schau später noch mal vorbei.");
      gemerkt = { reiter, id: fokus.jetzt()?.dataset.id || "" };
      ton("ok");
      return api.oeffneApp(e.ziel, e.start || "");
    }
    const karte = (b, zeilen) => el("section", { class: "hf-karte b-karte" }, el("h2", {}, bild(b.symbol), el("span", { text: b.name }), b.rechts ? el("small", { text: b.rechts }) : null), ...zeilen);

    /* Karten auf zwei Spalten verteilen, immer in die kürzere */
    function spalten(karten) {
      const s = [el("div", { class: "hf-spalte" }), el("div", { class: "hf-spalte" })], lang = [0, 0];
      for (const k of karten) { const i = lang[1] < lang[0] ? 1 : 0; s[i].append(k); lang[i] += k.childElementCount + 0.6; }
      return s.filter((x) => x.childElementCount);
    }
    const SEITEN = {
      heute: () => (d.bereiche.length ? spalten(d.bereiche.map((b) => {
        const zaehlt = b.eintraege.filter((e) => e.stand !== "immer"), fertig = zaehlt.filter((e) => e.stand === "geschafft").length;
        return karte({ ...b, rechts: zaehlt.length ? `${fertig} von ${zaehlt.length}` : "" }, b.eintraege.map((e) => zeile(e, () => oeffne(e), lohn(e))));
      })) : [el("div", { class: "b-leer" }, franzi("froh"), el("div", { text: "Heute steht nichts an. Such dir etwas aus!" }), knopf("Alles entdecken", () => wechsle("entdecken")))]),
      entdecken: () => spalten(d.angebote.map((g) => karte(g, [el("div", { class: "hf-paare" }, ...g.eintraege.map((e) => zeile(e, () => oeffne(e))))]))),
      truhe: () => {
        const t = a?.truhe, anteil = t ? Math.min(1, t.punkte / Math.max(1, t.ziel)) : 0, rest = a?.serie_ziel ? a.serie_ziel - (a.serie % a.serie_ziel) : 0;
        return spalten([
          a?.aktiv ? karte({ symbol: "🧰", name: "Schatztruhe der Woche" }, [el("div", { class: "hf-balken" }, el("i", { style: `transform:scaleX(${anteil.toFixed(3)})` })),
            el("p", { text: t.offen ? "Offen! Viel Freude mit deiner Belohnung." : t.bereit ? "Voll! Am Sonntag geht sie auf." : `${t.punkte} von ${t.ziel} Punkten` }),
            (t.inhalt || []).length ? el("p", { class: "hf-inhalt", text: "Darin: " + t.inhalt.join(" · ") }) : null,
            el("p", { class: "leise", text: "Lernrunde und Lesetext geben 2 Punkte, jede Aufgabe des Tages 1 Punkt." })].filter(Boolean)) : null,
          a?.aktiv && (a.serie || rest) ? karte({ symbol: "🔥", name: "Am Stück" }, [el("p", { text: a.serie ? `${a.serie} ${a.serie === 1 ? "Tag" : "Tage"} alles geschafft` : "Schaff heute alle Aufgaben des Tages, dann geht es los." }),
            rest ? el("p", { class: "leise", text: `Noch ${rest} ${rest === 1 ? "Tag" : "Tage"} bis zur Serien-Belohnung.` + (a.joker ? " Einmal in der Woche darfst du einen Tag auslassen." : "") }) : null].filter(Boolean)) : null,
          karte({ symbol: "🏅", name: "Meine Lern-Sticker", rechts: `${(a?.sticker || []).filter((s) => s.hat).length} von ${(a?.sticker || []).length}` }, [el("div", { class: "hf-sticker" }, ...(a?.sticker || []).map((s) =>
            waehlbar(el("button", { class: "hf-st" + (s.hat ? "" : " zu"), type: "button", tabindex: "-1", "data-id": "st-" + s.name }, bild(s.hat ? s.symbol : "🔒"), el("b", { text: s.hat ? s.name : "???" }), el("small", { text: s.bedingung })), () => api.hinweis(s.hat ? `${s.name}: geschafft!` : s.bedingung))))]),
        ].filter(Boolean));
      },
    };
    const NAMEN = [["heute", "📋", "Heute"], ["entdecken", "🧭", "Alles entdecken"], ["truhe", "🧰", "Truhe und Sticker"]];
    function wechsle(neu) { reiter = neu; ton("bewegen"); zeige(true); }
    function zeige(amReiter = false) {
      if (zu || !d) return;
      const alles = d.gesamt && d.geschafft === d.gesamt;
      figur.replaceChildren(franzi(alles ? "jubel" : "froh"));
      unter.textContent = !d.gesamt ? "Such dir aus, worauf du Lust hast." : alles ? "Alles geschafft. Super!" : `${d.geschafft} von ${d.gesamt} geschafft` + (d.diamanten ? ` · heute gibt es noch ${d.diamanten} 💎` : "");
      kopfRechts.replaceChildren(...(d.serie ? [el("span", { class: "b-marke" }, bild("🔥"), el("span", { text: `${d.serie} ${d.serie === 1 ? "Tag" : "Tage"} am Stück` }))] : []));
      reiterBox.replaceChildren(...NAMEN.map(([id, symbol, name]) => { const k = waehlbar(el("button", { class: "hf-reiter-knopf" + (id === reiter ? " an" : ""), type: "button", tabindex: "-1", "data-id": "r-" + id }, bild(symbol), el("span", { text: name })), () => wechsle(id)); return k; }));
      flaeche.className = "hf-flaeche hf-" + reiter;
      flaeche.replaceChildren(...SEITEN[reiter]());
      flaeche.scrollTop = 0;
      const merk = gemerkt.reiter === reiter && gemerkt.id && flaeche.querySelector(`[data-id="${CSS.escape(gemerkt.id)}"]`);
      fokus.waehle(amReiter ? reiterBox.querySelector(".an") : merk || flaeche.querySelector(".hf-zeile.offen") || flaeche.querySelector("[data-f]") || reiterBox.querySelector(".an"));
    }
    flaeche.append(el("div", { class: "b-warten", text: "Einen Moment …" }));
    if (!SEITEN[reiter]) reiter = "heute";
    Promise.all([api.hole("/api/heute"), api.hole("/api/aufgaben").catch(protokoll("/api/aufgaben"))]).then(([h, x]) => { d = h; a = x || null; zeige(); })
      .catch((f) => { protokoll("/api/heute")(f); if (!zu) flaeche.replaceChildren(el("div", { class: "b-leer" }, el("div", { text: "Die Liste ist gerade nicht da. Versuch es gleich noch einmal." }))); });
    return {
      taste(t) {
        if (t === "Escape" || t === "Backspace") { gemerkt = { reiter: "heute", id: "" }; return false; }
        /* ← → auf den Reitern schaltet gleich um */
        const r = fokus.jetzt()?.closest?.(".hf-reiter");
        if (d && r && (t === "ArrowLeft" || t === "ArrowRight")) {
          const i = NAMEN.findIndex(([id]) => id === reiter) + (t === "ArrowRight" ? 1 : -1);
          if (NAMEN[i]) wechsle(NAMEN[i][0]); else ton("anschlag");
          return true;
        }
        return fokus.taste(t);
      },
      schliesse() { zu = true; },
    };
  },
};
