/* FernsehFranzi 9 - Mein Tag: die Listen der Eltern (Morgen, Abend …) am Fernseher abhaken, dazu der Tag auf einen Blick.
 *
 * 9.1: Zuerst die Übersicht „Heute“ - je Liste, Ranzen, Aufgaben … eine Karte mit ihrem Stand. OK öffnet, STOP geht eine Ebene
 * zurück. Läuft gerade eine Liste, steht man gleich darin.
 * In einer Liste: ↑ ↓ Schritt wählen · OK abhaken (oder Timer starten) · ← → nächste Liste
 * Oben steht groß, was gerade gewählt ist (nach jedem Haken der nächste Schritt), daneben die Zeit-Scheibe: wie lange noch bis
 * „fertig um“. Rechts Termine, Ranzen und Woche, nur zum Ansehen. Morgens und abends steht davor ein kurzer Blick auf den Tag.
 * Schritte mit Timer (z. B. Zähne putzen, 2 Minuten): eine Zeit-Scheibe läuft ab, ein kleines Lied spielt.
 * 6.8.9: Wer früher fertig ist, drückt OK - der Schritt ist abgehakt, der nächste kommt (STOP bricht ohne Haken ab).
 * Franzi begleitet nur: Ohne sie fehlen ihre Figur und ihre Sätze, sonst nichts. Freundlich, nie beschämend.
 * Das Kind kann nur abhaken - die Listen legen die Eltern auf der Eltern-Seite an. Aussehen: css/mein-tag.css.
 */
import { protokoll, el, bild, franzi, persoenlich, tastenHilfe } from "../gemeinsam.js";
import { ton, ereignis, konfetti, liedSpielen, liedFuerSchritt } from "./kern.js";
import { uebersicht, weiter } from "./uebersicht.js";
import aufgabenSeite from "./aufgaben.js";
import { pegel } from "./stimme.js";
import { zeichen } from "../bausteine.js";
import { meinPlan } from "./mein-plan.js";

if (typeof document !== "undefined" && document.head && !document.querySelector('link[href="/css/mein-tag.css"]')) {
  document.head.append(el("link", { rel: "stylesheet", href: "/css/mein-tag.css" }));
}

const SVG = "http://www.w3.org/2000/svg";

/** Zeit-Scheibe: Kreis, der mit der Zeit kleiner wird (anteil 1 = voll, 0 = leer) */
export function scheibe(anteil, text, klasse = "") {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", "0 0 100 100");
  svg.setAttribute("class", "mt-scheibe " + klasse);
  const grund = document.createElementNS(SVG, "circle");
  for (const [k, v] of [["cx", 50], ["cy", 50], ["r", 46], ["class", "mt-scheibe-grund"]]) grund.setAttribute(k, v);
  const rest = document.createElementNS(SVG, "circle");
  for (const [k, v] of [["cx", 50], ["cy", 50], ["r", 23], ["class", "mt-scheibe-rest"], ["pathLength", 100],
                        ["transform", "rotate(-90 50 50)"]]) rest.setAttribute(k, v);
  const wert = Math.max(0, Math.min(1, anteil));
  rest.setAttribute("stroke-dasharray", `${(wert * 100).toFixed(2)} 100`);
  svg.append(grund, rest);
  return el("div", { class: "mt-scheibe-box" }, svg, text ? el("div", { class: "mt-scheibe-text", text }) : null);
}

const minuten = (s) => (s >= 60 ? `${Math.ceil(s / 60)} ${Math.ceil(s / 60) === 1 ? "Minute" : "Minuten"}` : `${s} Sekunden`);
const uhrText = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

const ohneFerien = (name) => String(name || "").replace(/\s*\(Ferien\)$/, "");      /* die Marke oben sagt schon „Ferien“ */
const viele = (n, eins, mehr) => `${n} ${n === 1 ? eins : mehr}`;
const datumText = (iso) => new Date(iso + "T12:00").toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
/* Franzi ist nur dabei, wenn sie an, gerade da und Begleiterin ist */
const mitFranzi = () => { const d = document.documentElement.dataset; return d.franzi === "an" && (d.franziArt || "begleiterin") === "begleiterin"; };

const HILFE = "↑ ↓ wählen · OK abhaken · ← → nächste Seite · STOP zurück";
const HILFE_HEUTE = "Pfeile wählen · OK öffnen · STOP zurück";
const HILFE_BLICK = "OK weiter · STOP zurück";
const BLICK_WEITER_MS = 20000;            /* läuft gerade eine Liste, wartet der Morgen-Blick nicht ewig auf OK */
const BLICK_NACH_LISTE_MS = 4000;         /* nach der letzten Liste am Abend: erst jubeln, dann der Abend-Blick */
const TAG_FRISCH_MS = 5 * 60 * 1000;

export default {
  symbol: "📋",
  oeffne(box, api) {
    box.className = "overlay b-wurzel b-seite mt b-rein";
    const punkte = el("span", { class: "mt-punkte" }), marken = el("div", { class: "mt-marken" }), datum = el("span", { class: "mt-datum" }), ort = el("span", { class: "mt-ort" });
    const inhalt = el("div", { class: "mt-inhalt" }), hilfe = tastenHilfe(el("div", { class: "b-hilfe hilfe", text: HILFE }));
    box.append(el("header", { class: "mt-kopf" }, el("h1", { text: "Mein Tag" }), ort, datum, marken, punkte), inhalt, hilfe);
    const z = { daten: null, tag: null, liste: 0, wahl: 0, timer: null, geladen: 0, tagGeladen: 0, folge: 0, sendet: false, bild: "", zu: false, blickUhr: 0, extra: null, gast: null, ort: null };
    const leer = (symbol, text, unter = "") => el("div", { class: "b-leer" }, mitFranzi() ? franzi("froh") : el("div", { class: "mt-leer-bild" }, bild(symbol)),
      el("div", { text }), unter ? el("div", { class: "leise", text: unter }) : null);

    /* v9: „Meins“ (Jugend) - eigene Listen, Prüfungen, Lern-Timer. Das Modul liefert Zeilen, gezeichnet wird hier. */
    const plan = meinPlan({ api, senden: (tun) => senden(tun, false), inhalt, scheibe, timer: (an) => { z.timer = an; if (!an) z.bild = ""; },
      hilfe: (text) => { hilfe.textContent = text; }, zeige: (wahl) => { if (wahl !== undefined) z.wahl = wahl; if (!z.zu && !z.timer) zeige(); } });

    /* Seiten: vorn die Übersicht, dahinter der Blick auf den Tag, die Listen der Eltern, 🎒 Ranzen, ⭐ Aufgaben, 📖 Lesen.
       9.1: Diamanten und Level stehen nur noch in „Mein Konto“, Anziehen geht bei Franzi. */
    const seiten = () => {
      const d = z.daten, eigen = z.tag?.eigenes && plan.da() ? [{ art: "eigen" }] : [];
      const alle = !d?.aktiv ? eigen
        : [z.tag?.blick ? { art: "blick" } : null, ...d.routinen.map((r) => ({ art: "routine", r })), d.ranzen ? { art: "ranzen" } : null,
           d.aufgaben?.length ? { art: "aufgaben" } : null, ...eigen, d.lesen ? { art: "lesen" } : null, z.extra ? { art: "extra" } : null].filter(Boolean);
      return alle.length > 1 || d?.woche || (alle.length === 1 && alle[0].art === "extra") ? [{ art: "heute" }, ...alle] : alle;
    };
    const seite = () => seiten()[z.liste];
    const platz = (ort) => seiten().findIndex((x) => x.art === ort.art && x.r?.nr === ort.nr);
    const routine = () => (seite()?.art === "routine" ? seite().r : null);
    const ohneDia = () => z.daten?.diamanten === false;                              /* v9: Erwachsene haben keine Diamanten */
    const AUFGABE_STAND = { wartet: "⏳ Mama oder Papa schauen nach", ja: "💎 bestätigt", nein: "Fast – nochmal schauen?" };
    function eintraege() {
      const s = seite(), d = z.daten;
      if (!s || s.art === "blick" || s.art === "extra") return [];
      if (s.art === "heute") return karten();
      if (s.art === "routine") return s.r.schritte;
      if (s.art === "eigen") return plan.zeilen();
      if (s.art === "ranzen") return d.ranzen.sachen.map((x) => ({ text: x.text, symbol: "", erledigt: x.erledigt, chip: x.fach }));
      if (s.art === "lesen") return [{ text: d.lesen.stempel_heute ? "Weiter vorlesen" : `Vorlesen starten (${d.lesen.ziel_min} Minuten)`,
                                         symbol: "🎤", lesen: true, chip: `heute ${Math.floor(d.lesen.heute_min)} min` }];
      return d.aufgaben.map((a) => ({ text: a.text, symbol: a.symbol, erledigt: a.stand === "ja", wartet: a.stand === "wartet",
                                      chip: (ohneDia() && a.stand === "ja" ? "✔ bestätigt" : AUFGABE_STAND[a.stand]) || (ohneDia() ? "" : "💎".repeat(a.sterne || 1)) }));
    }
    const ersterOffene = () => { const l = eintraege(), jetzt = l.findIndex((x) => x.jetzt); return jetzt >= 0 ? jetzt : Math.max(0, l.findIndex((x) => !x.erledigt && !x.fertig)); };
    const laeuft = () => z.daten.routinen?.find((r) => r.laeuft && !r.geschafft);
    const zurListe = () => {                                   /* zur laufenden Liste, sonst zur Übersicht (oder zur einzigen Seite) */
      const alle = seiten(), r = laeuft(), i = r ? alle.findIndex((x) => x.art === "routine" && x.r.nr === r.nr) : -1;
      return i >= 0 ? i : Math.max(0, alle.findIndex((x) => x.art !== "blick"));
    };

    /* ------------------------------------------------ Übersicht „Heute“: eine Karte je Seite */
    const vonAnzahl = (n, m) => `${n} von ${m}`;
    function karte(x) {
      const d = z.daten, name = seitenName(x);
      if (x.art === "blick") return { symbol: z.tag.blick.art === "morgen" ? "🌅" : "🌙", name, wert: z.tag.blick.art === "morgen" ? "Das bringt der Tag" : "So war dein Tag", unter: "Termine, Wetter und mehr", ruhig: true };
      if (x.art === "routine") {
        const r = x.r, los = r.laeuft && !r.geschafft;
        return { symbol: r.symbol || "📋", name, jetzt: los, fertig: Boolean(r.geschafft), ruhig: r.vorbei, anteil: r.erledigt / r.anzahl,
                 wert: r.geschafft ? "Geschafft!" : los || r.erledigt ? `${vonAnzahl(r.erledigt, r.anzahl)} erledigt` : r.vorbei ? "Noch offen" : `Ab ${r.zeit} Uhr`,
                 unter: r.geschafft ? `um ${r.geschafft} Uhr` : r.vorbei ? "Abhaken geht noch" : `fertig bis ${r.fertig} Uhr` };
      }
      if (x.art === "ranzen") {
        const n = d.ranzen.sachen.length, e = d.ranzen.erledigt;
        return { symbol: "🎒", name, fertig: e === n, anteil: e / Math.max(1, n), wert: e === n ? "Alles eingepackt!" : `${vonAnzahl(e, n)} eingepackt`, unter: `für ${d.ranzen.name || "morgen"}` };
      }
      if (x.art === "aufgaben") {
        const offen = d.aufgaben.filter((a) => a.stand !== "ja" && a.stand !== "wartet").length, wartet = d.aufgaben.some((a) => a.stand === "wartet");
        return { symbol: "⭐", name, fertig: !offen && !wartet, wert: offen ? viele(offen, "Aufgabe offen", "Aufgaben offen") : wartet ? "Wird nachgeschaut" : "Alles geschafft!", unter: "von deinen Eltern" };
      }
      if (x.art === "lesen") {
        const l = d.lesen;
        return { symbol: "📖", name, fertig: Boolean(l.stempel_heute), anteil: l.heute_min / Math.max(1, l.ziel_min),
                 wert: l.stempel_heute ? "Stempel geholt!" : `${Math.floor(l.heute_min)} von ${l.ziel_min} Minuten`, unter: "laut vorlesen" };
      }
      if (x.art === "extra") {
        const a = z.extra, e = a.aufgaben.filter((y) => y.erledigt).length, n = a.aufgaben.length;
        return { symbol: "🧰", name, fertig: Boolean(n) && e === n, anteil: n ? e / n : undefined, wert: n ? `${vonAnzahl(e, n)} geschafft` : "Schatztruhe",
                 unter: a.truhe.offen ? "Die Schatztruhe ist offen!" : a.truhe.bereit ? "Die Schatztruhe ist voll!" : `Schatztruhe: ${vonAnzahl(a.truhe.punkte, a.truhe.ziel)}` };
      }
      const zeilen = plan.zeilen().filter((y) => y.erledigt !== undefined && !y.ruhig), e = zeilen.filter((y) => y.erledigt).length;
      return { symbol: "🎯", name, wert: zeilen.length ? `${vonAnzahl(e, zeilen.length)} erledigt` : "Eigene Listen", unter: "Ziele, Prüfungen, Lernen" };
    }
    /* der Blick auf den Tag und verpasste Listen sind nie vorausgewählt, darum gelten sie hier als erledigt */
    const karten = () => seiten().slice(1).map((x) => { const k = karte(x); return { ...k, erledigt: k.fertig || k.ruhig }; });
    function heuteSeite() {
      const d = z.daten, w = d.woche;
      punkte.textContent = "";
      return [w ? el("div", { class: "mt-woche", text: "🎉 Diese Woche geschafft: " +
        ([w.listen ? viele(w.listen, "Liste", "Listen") : "", w.sterne && !ohneDia() ? `💎 ${viele(w.sterne, "Diamant", "Diamanten")}` : ""].filter(Boolean).join(" und ") || "Zeit zum Ausruhen") + "!" }) : null,
      uebersicht(karten(), z.wahl, (i) => { z.wahl = i; ok(); })].filter(Boolean);
    }
    function oeffneKarte() {
      const x = seiten()[z.wahl + 1];
      if (!x) return;
      ton("ok");
      if (x.art === "extra") { gastAuf(); return; }
      z.liste = z.wahl + 1; plan.anfang(); z.wahl = ersterOffene();
      zeige();
    }
    /** „Franzis Aufgaben“ liegt als eigene Seite über Mein Tag; STOP führt hierher zurück */
    function gastAuf() {
      const box2 = el("div", { class: "overlay mt-gast" });
      box.append(box2);
      z.gast = { box: box2, teil: aufgabenSeite.oeffne(box2, api) };
    }
    function gastZu() { z.gast?.teil.schliesse(); z.gast?.box.remove(); z.gast = null; }
    function zurUebersicht() {
      const war = z.liste;
      if (seiten()[0]?.art !== "heute" || war === 0) return false;
      z.liste = 0; z.wahl = war - 1; ton("bewegen"); zeige();
      return true;
    }

    /* ------------------------------------------------ Laden */
    const BLICK_GESEHEN = persoenlich("ff-meintag-blick");
    const blickNeu = () => { try { return Boolean(z.tag?.blick) && localStorage.getItem(BLICK_GESEHEN) !== `${z.tag.datum} ${z.tag.blick.art}`; } catch (_) { return Boolean(z.tag?.blick); } };
    const blickMerken = () => { try { localStorage.setItem(BLICK_GESEHEN, `${z.tag.datum} ${z.tag.blick.art}`); } catch (_) { /* egal */ } };
    async function tagLaden() {                                /* Termine, Wetter, Blick: Zugabe - ohne sie laufen die Listen weiter */
      const mitExtra = window.FernsehFranzi?.zustand?.alle?.some((a) => a.id === "spiel-aufgaben");
      const [tag, extra] = await Promise.all([api.hole("/api/meintag/tag").catch(protokoll("/api/meintag/tag")),
                                              mitExtra ? api.hole("/api/aufgaben").catch(protokoll("/api/aufgaben")) : null]);
      if (tag) { z.tag = tag; z.tagGeladen = Date.now(); }
      if (extra) z.extra = extra.aktiv ? extra : null;
      const folge = z.folge;
      if (z.tag?.eigenes) await plan.laden(() => folge === z.folge && !z.sendet && !z.timer).catch(protokoll("/api/meintag/plan"));
    }
    async function lade(ersteMal = false) {
      const folge = z.folge;
      const [daten] = await Promise.all([api.hole("/api/meintag").catch((f) => f), ersteMal || Date.now() - z.tagGeladen > TAG_FRISCH_MS ? tagLaden() : null]);
      if (z.zu) return;
      if (daten instanceof Error) { if (!z.daten) inhalt.replaceChildren(leer("⚠️", daten.message, "Bitte später noch einmal versuchen.")); return; }
      if (folge !== z.folge || z.sendet) return;               /* inzwischen abgehakt: diese Antwort ist älter */
      z.daten = daten;
      z.geladen = Date.now();
      if (ersteMal) {
        z.liste = zurListe();
        if (blickNeu() && (z.tag.blick.art === "morgen" || !laeuft())) z.liste = seiten().findIndex((x) => x.art === "blick");
        z.wahl = ersterOffene();
      } else if (z.ort) {                                        /* der Blick kam dazu oder fiel weg: bei derselben Liste bleiben */
        const i = platz(z.ort);        /* wo man JETZT steht: Während des Ladens kann eine Karte geöffnet worden sein */
        if (i >= 0) z.liste = i; else { z.liste = zurListe(); z.wahl = ersterOffene(); }
      }
      if (!z.timer) zeige();
    }

    /* ------------------------------------------------ Teile der Seite */
    /* 8.1: Wochen-Streifen - Mo bis So, geschaffte Tage leuchten, dazu „🔥 3 Tage am Stück“ */
    const WT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
    function serieZeile(d) {
      if (!d.wochen_tage) return null;
      return el("section", { class: "b-karte mt-serie" }, el("h3", { text: "Diese Woche" }),
        el("div", { class: "mt-serie-tage" }, ...d.wochen_tage.map((t, i) => el("span", {
          class: "mt-serie-tag" + (t.geschafft ? " geschafft" : "") + (t.heute ? " heute" : "") + (t.kommt ? " kommt" : "") }, t.geschafft ? zeichen("haken") : WT[i]))),
        el("div", { class: "mt-serie-text", text: d.serie >= 2 ? `🔥 ${d.serie} Tage am Stück!` : d.serie === 1 ? "🔥 1 Tag – mach weiter!" : "Schaffst du heute eine Liste?" }));
    }
    const terminText = (x) => [x.zeit, x.symbol, x.titel].filter(Boolean).join(" ");
    function terminKarte() {
      const t = z.tag, heute = t?.termine || [], morgen = t?.termine_morgen?.[0];
      if (!t) return null;
      return el("section", { class: "b-karte mt-kalender" }, el("h3", { text: "Heute" }),
        ...(heute.length ? heute.slice(0, 3).map((x) => el("div", { class: "mt-termin", text: terminText(x) })) : [el("div", { class: "leise", text: "Keine Termine" })]),
        heute.length > 3 ? el("div", { class: "leise", text: `und ${heute.length - 3} weitere` }) : null,
        morgen ? el("div", { class: "leise mt-morgen", text: `Morgen: ${terminText(morgen)}` }) : null);
    }
    function ranzenKarte(d) {
      if (!d.ranzen || seite()?.art === "ranzen") return null;
      const offen = d.ranzen.sachen.filter((x) => !x.erledigt).map((x) => x.text);
      return el("section", { class: "b-karte" }, el("h3", { text: `Ranzen für ${d.ranzen.name || "morgen"}` }),
        el("div", { class: "b-zeile" + (offen.length ? "" : " fertig") }, bild("🎒"), el("span", { text: offen.length ? offen.join(", ") : "alles eingepackt" }),
          el("b", { text: `${d.ranzen.erledigt} / ${d.ranzen.sachen.length}` })));
    }
    function franziSatz(r) {
      if (!r) return "Schön, dass du da bist!";
      if (r.geschafft) return r.puenktlich ? "Ich bin stolz auf dich!" : "Du hast es geschafft!";
      if (!r.laeuft) return r.vorbei ? "Komm, den Rest schaffen wir auch noch." : "Bis dahin ist noch Zeit.";
      return r.erledigt === 0 ? "Los geht's, ich mache mit!" : r.erledigt * 2 >= r.anzahl ? "Schon mehr als die Hälfte!" : "Weiter so!";
    }
    function spalte(d) {
      const r = routine();
      return el("aside", { class: "mt-spalte" }, terminKarte(), ranzenKarte(d), serieZeile(d),
        mitFranzi() && !r?.geschafft ? el("div", { class: "mt-begleitung" }, franzi("froh"), el("p", { class: "b-papier", text: franziSatz(r) })) : null);
    }
    function kopfzeile() {
      const t = z.tag, w = t?.wetter;
      datum.textContent = datumText(t?.datum || new Date().toLocaleDateString("sv-SE"));
      marken.replaceChildren(...[z.daten?.ferien ? el("span", { class: "b-marke", text: "🏖️ Ferien" }) : null,
        w && w.temp !== undefined ? el("span", { class: "b-marke" }, bild(w.symbol), `${w.temp}°`) : null].filter(Boolean));
    }
    const seitenName = (x) => (x.art === "blick" ? (z.tag.blick.art === "morgen" ? "Morgen-Blick" : "Abend-Blick") : x.art === "routine" ? ohneFerien(x.r.name)
      : { heute: "Heute", ranzen: "Ranzen", eigen: "Meins", lesen: "Lesen", aufgaben: "Aufgaben", extra: "Franzis Aufgaben" }[x.art]);

    const gestartet = new Set();                       /* 8.0.8: Listen, deren Zeitmessung schon läuft */
    /** Zeichnet nur neu, wenn sich etwas geändert hat (Pi 3: im Leerlauf bleibt alles stehen). */
    function zeige() {
      const alle = seiten();
      z.liste = Math.max(0, Math.min(z.liste, alle.length - 1));
      z.wahl = Math.max(0, Math.min(z.wahl, eintraege().length - 1));
      clearTimeout(z.blickUhr);
      const hier = seite(), r = routine();
      z.ort = hier ? { art: hier.art, nr: hier.r?.nr } : null;
      /* 8.0.8: ab dem Öffnen misst Mein Tag die Zeit für den ersten Schritt (einmal je Liste und Tag) */
      if (r?.laeuft && !r.geschafft && !gestartet.has(r.nr)) { gestartet.add(r.nr); api.sende("/api/meintag/start", { nr: r.nr }).catch(protokoll("/api/meintag/start")); }
      if (seite()?.art === "blick") {
        blickMerken();
        if (z.daten.routinen.some((x) => x.laeuft && !x.geschafft)) z.blickUhr = setTimeout(blickWeiter, BLICK_WEITER_MS);
      }
      const stand = JSON.stringify([z.daten.routinen?.map((x) => ({ ...x, rest_s: x.rest_s > 60 ? Math.ceil(x.rest_s / 60) * 60 : x.rest_s })), { ...z.daten, routinen: 0 }, z.tag, z.extra, z.liste, z.wahl, mitFranzi(), seite()?.art === "eigen" ? plan.stand() : 0]);
      if (stand === z.bild && inhalt.querySelector(".mt-seite")) return;
      z.bild = stand;
      kopfzeile();
      const vorn = alle[0]?.art === "heute", art = seite()?.art;
      ort.textContent = art && vorn && art !== "heute" ? `› ${seitenName(seite())}` : "";
      datum.hidden = Boolean(ort.textContent);
      hilfe.textContent = art === "heute" ? HILFE_HEUTE : seite()?.art === "blick" ? HILFE_BLICK : seite()?.art === "eigen" ? plan.hilfe() : HILFE;
      if (!alle.length) {
        punkte.textContent = "";
        inhalt.replaceChildren(el("div", { class: "mt-seite" }, el("div", { class: "mt-haupt" }, leer("🌈", "Heute gibt es keine Liste.", "Einen schönen Tag!")), spalte(z.daten)));
        return;
      }
      if (seite().art === "blick") inhalt.replaceChildren(el("div", { class: "mt-seite breit" }, blickSeite()));
      else {
        const teile = art === "heute" ? heuteSeite() : r ? listenSeite(r) : andereSeite();
        inhalt.replaceChildren(el("div", { class: "mt-seite" }, el("div", { class: "mt-haupt" }, ...teile), spalte(z.daten)));
      }
      insBild();
    }
    function insBild() {
      const rollt = inhalt.querySelector(".mt-schritte"), k = rollt?.querySelector(".gewaehlt");
      if (!k) return;
      const a = k.getBoundingClientRect(), b = rollt.getBoundingClientRect(), rand = a.height * 0.3;
      if (a.top < b.top + rand) rollt.scrollTop -= b.top + rand - a.top; else if (a.bottom > b.bottom - rand) rollt.scrollTop += a.bottom - b.bottom + rand;
    }

    const hakenFeld = (s) => el("div", { class: "mt-haken" }, s.erledigt ? zeichen("haken") : s.gesperrt ? "🔒" : s.wartet ? "⏳" : null);
    function zeileVon(s, i) {
      const k = el("div", { "data-f": true, class: "mt-schritt" + (i === z.wahl ? " gewaehlt" : "") + (s.erledigt ? " erledigt" : "") + (s.gesperrt ? " gesperrt" : "") +
                                    (s.wartet ? " wartet" : "") + (s.sache || s.ruhig ? " sache" : "") },
        s.ohne || (seite()?.art === "eigen" && s.erledigt === undefined) ? null : hakenFeld(s), s.symbol ? el("div", { class: "mt-symbol" }, bild(s.symbol)) : null, el("div", { class: "mt-text", text: s.text }),
        s.timer ? el("div", { class: "mt-timer-chip", text: `⏱ ${uhrText(s.timer)}` }) : s.chip ? el("div", { class: "mt-timer-chip", text: s.chip }) : null);
      k.addEventListener("click", () => { z.wahl = i; ok(); });
      return k;
    }
    const zeilen = () => el("div", { class: "mt-schritte" }, ...eintraege().map(zeileVon));
    const balken = (anteil) => el("div", { class: "mt-balken" }, el("span", { style: `transform:scaleX(${Math.max(0, Math.min(1, anteil))})` }));

    /* ------------------------------------------------ Liste: groß der gewählte Schritt, daneben die Zeit */
    function listenSeite(r) {
      const rest = Math.max(0, Math.round(r.rest_s - (Date.now() - z.geladen) / 1000)), s = r.schritte[z.wahl];
      punkte.textContent = `${r.erledigt} von ${r.anzahl}`;
      let zeit, wort, gross, unter;
      if (r.geschafft) {
        zeit = r.puenktlich ? `Super, pünktlich geschafft! (${r.geschafft} Uhr)${ohneDia() ? "" : " 💎💎"}`
          : ohneDia() ? `Fertig um ${r.geschafft} Uhr.` : `Fertig um ${r.geschafft} Uhr – das war nach ${r.fertig} Uhr, darum gibt es diesmal keine Diamanten.`;
      } else if (r.laeuft) zeit = rest > 0 ? `Noch ${minuten(rest)} bis ${r.fertig} Uhr${ohneDia() ? "." : " – bis dahin gibt's 💎💎!"}` : `Gleich ${r.fertig} Uhr`;
      else if (!r.vorbei) zeit = `Ab ${r.zeit} Uhr · fertig um ${r.fertig} Uhr`;
      else zeit = `Die Zeit ist um (${r.fertig} Uhr). Abhaken geht noch${ohneDia() ? "." : ", aber Diamanten gibt es nur, wenn du rechtzeitig fertig bist."}`;   /* 8.0.69 */
      if (r.geschafft) [wort, gross, unter] = ["Alles erledigt", `${ohneFerien(r.name)} geschafft!`, mitFranzi() ? franziSatz(r) : ""];
      else if (s.erledigt) [wort, gross, unter] = ["Schon erledigt", s.text, "OK nimmt den Haken zurück"];
      else if (s.gesperrt) [wort, gross, unter] = ["Kommt noch", s.text, "Schritt für Schritt, der Reihe nach"];
      else [wort, gross, unter] = [r.laeuft || r.vorbei ? "Jetzt dran" : "Als Erstes", s.text, s.timer ? `OK startet den Timer (${uhrText(s.timer)})` : "OK, wenn du fertig bist"];
      const held = el("section", { class: "mt-held" + (r.geschafft ? " geschafft" : "") },
        el("div", { class: "mt-held-bild" }, r.geschafft && mitFranzi() ? franzi("verliebt") : bild(r.geschafft ? "🎉" : s.symbol || r.symbol || "📋")),
        el("div", { class: "mt-held-text" }, el("div", { class: "mt-wort", text: wort }), el("div", { class: "mt-gross", text: gross }),
          unter ? el("div", { class: "mt-unter", text: unter }) : null, balken(r.erledigt / r.anzahl)),
        el("div", { class: "mt-oben" + (r.geschafft ? " geschafft" : "") },
          r.laeuft && !r.geschafft ? scheibe(rest / Math.max(1, r.dauer_s), "", "klein") : null, el("div", { class: "mt-oben-text", text: zeit })));
      return [held, zeilen()];
    }

    /* ------------------------------------------------ 6.3: Ranzen, Aufgaben, Lesen */
    function andereSeite() {
      const d = z.daten, art = seite().art;
      const held = (symbol, wort, gross, unten, mehr = null) => el("section", { class: "mt-held" }, el("div", { class: "mt-held-bild" }, typeof symbol === "string" ? bild(symbol) : symbol),
        el("div", { class: "mt-held-text mt-oben" }, el("div", { class: "mt-wort", text: wort }), el("div", { class: "mt-gross", text: gross }),
          unten ? el("div", { class: "mt-unter", text: unten }) : null, mehr));
      if (art === "eigen") {
        const alle = eintraege(), x = alle[z.wahl], offen = alle.filter((y) => y.erledigt !== undefined && !y.ruhig);
        punkte.textContent = offen.length ? `${offen.filter((y) => y.erledigt).length} von ${offen.length}` : "";
        return [held(x.bild || x.symbol, x.wort, x.gross || x.text, x.unter), zeilen()];
      }
      if (art === "ranzen") {
        const n = d.ranzen.sachen.length, fertig = d.ranzen.erledigt === n;
        punkte.textContent = `${d.ranzen.erledigt} von ${n}`;
        return [held(fertig && mitFranzi() ? franzi("verliebt") : "🎒", `Für ${d.ranzen.name || "morgen"}`, fertig ? "Ranzen fertig gepackt – super!" : d.ranzen.faecher.join(", "), "",
          balken(d.ranzen.erledigt / n)), zeilen()];
      }
      if (art === "lesen") {
        punkte.textContent = `📖 ${d.lesen.stempel} Stempel`;
        return [held("📖", "Lesepass", d.lesen.stempel_heute ? "Heute hast du deinen Stempel – super gelesen!" : `Lies ${d.lesen.ziel_min} Minuten laut vor.`,
          d.lesen.stempel_heute ? "" : `Dann bekommst du einen Stempel${ohneDia() ? "" : " und einen Diamanten"}.`),
        el("div", { class: "mt-stempel-reihe" }, ...d.lesen.tage.map((t) => el("div", { class: "mt-stempel" + (t.stempel ? " an" : "") },
          el("div", { class: "mt-stempel-kreis", text: t.stempel ? "📖" : "" }), el("span", { text: t.kurz })))),
        zeilen(), el("p", { class: "mt-klein", text: "Das Mikro hört nur, ob du vorliest – es nimmt nichts auf." })];
      }
      punkte.textContent = ohneDia() ? "" : `💎 ${d.sterne}`;
      const x = eintraege()[z.wahl];
      return [held(x?.symbol || "⭐", x?.erledigt ? "Bestätigt" : x?.wartet ? "Mama oder Papa schauen nach" : "Aufgabe", x?.text || "",
        ohneDia() ? "OK = „Hab ich gemacht!“" : `OK = „Hab ich gemacht!“ · Mama oder Papa bestätigen. Heute: 💎 ${d.sterne_heute || 0}`), zeilen()];
    }

    /* ------------------------------------------------ Morgen-Blick und Abend-Blick: kurz, jede Taste führt weiter */
    const blickKarte = (titel, ...teile) => el("section", { class: "b-karte mt-blick-karte" }, el("h3", { text: titel }), ...teile.filter(Boolean));
    const punkt = (symbol, text, klasse = "") => el("div", { class: "mt-punkt " + klasse }, bild(symbol), el("span", { text }));
    function wetterKarte(titel, w) {
      return blickKarte(titel, el("div", { class: "mt-wetter" }, bild(w.symbol), el("b", { text: w.temp !== undefined ? `${w.temp}°` : `${w.max}°` }), el("span", { text: w.text })),
        w.temp !== undefined ? punkt("🌡️", `heute ${w.min}° bis ${w.max}°`) : w.regen >= 50 ? punkt("☔", "Regen ist wahrscheinlich") : null, w.anziehen ? punkt("👕", w.anziehen) : null);
    }
    const mehrPunkte = (liste, n, wie) => [...liste.slice(0, n).map(wie), liste.length > n ? el("div", { class: "leise", text: `und ${liste.length - n} mehr` }) : null];
    function blickSeite() {
      const t = z.tag, b = t.blick, morgens = b.art === "morgen", karten = [];
      punkte.textContent = "";
      if (morgens) {
        if (t.wetter) karten.push(wetterKarte("Draußen", t.wetter));
        karten.push(blickKarte("Heute", ...(t.termine.length ? mehrPunkte(t.termine, 5, (x) => punkt(x.symbol || "📌", [x.zeit, x.titel].filter(Boolean).join(" · ")))
          : [punkt("🌈", "Keine Termine")])));
        if (b.mit.length) karten.push(blickKarte("Das muss mit", ...mehrPunkte(b.mit, 6, (x) => punkt(x.gepackt ? "✅" : "🎒", x.text, x.gepackt ? "fertig" : ""))));
      } else {
        karten.push(blickKarte("Das war gut", ...(b.gut.length ? mehrPunkte(b.gut, 5, (x) => punkt(x.symbol, ohneFerien(x.text.replace(" (Ferien)", ""))))
          : [punkt("🌙", "Ruh dich gut aus.")]), b.diamanten && !ohneDia() ? punkt("💎", `Heute verdient: ${viele(b.diamanten, "Diamant", "Diamanten")}`) : null));
        const morgen = [b.ferien ? punkt("🏖️", "Ferien") : null, b.faecher.length ? punkt("🏫", b.faecher.join(", ")) : null,
          ...mehrPunkte(t.termine_morgen, 4, (x) => punkt(x.symbol || "📌", [x.zeit, x.titel].filter(Boolean).join(" · "))), b.ranzen_offen ? punkt("🎒", "Der Ranzen ist noch nicht gepackt") : null].filter(Boolean);
        karten.push(blickKarte(`Morgen, ${b.tag}`, ...(morgen.length ? morgen : [punkt("🌈", "Nichts geplant")])));
        if (b.wetter) karten.push(wetterKarte("Wetter morgen", b.wetter));
      }
      const wohin = seiten()[zurListe()], ziel = wohin?.art === "routine" && !wohin.r.geschafft ? `Weiter: ${ohneFerien(wohin.r.name)}` : "Weiter";
      const k = el("button", { class: "b-knopf gewaehlt", type: "button", tabindex: "-1", "data-f": true, text: ziel });
      k.addEventListener("click", blickWeiter);
      return el("div", { class: "mt-blick" },
        el("div", { class: "mt-blick-kopf" }, mitFranzi() ? franzi(morgens ? "hallo" : "schlaf") : null, el("h2", { class: "mt-gruss", text: `${morgens ? "Guten Morgen" : "Guten Abend"}${b.name ? ", " + b.name : ""}!` })),
        el("div", { class: "mt-blick-karten" }, ...karten), k);
    }
    function blickWeiter() {
      clearTimeout(z.blickUhr);
      if (seite()?.art !== "blick" || z.timer) return;
      if (seiten().length < 2) { api.schliessen(); return; }
      z.liste = zurListe();
      z.wahl = ersterOffene();
      zeige();
    }
    /** Die letzte Liste am Abend ist geschafft: kurz jubeln, dann kommt der Abend-Blick - außer jemand drückt vorher eine Taste */
    async function vielleichtAbendBlick() {
      if (z.daten.routinen.some((r) => !r.geschafft && !r.vorbei)) return;
      await tagLaden();
      if (z.zu || z.tag?.blick?.art !== "abend") return;
      const hier = z.ort ? platz(z.ort) : -1;
      if (hier >= 0) z.liste = hier;      /* der neue Reiter schiebt sich davor */
      zeige();
      if (!blickNeu()) return;
      z.blickUhr = setTimeout(() => { if (!z.timer && !z.zu && !z.gast) { z.liste = Math.max(0, seiten().findIndex((x) => x.art === "blick")); z.wahl = 0; zeige(); } }, BLICK_NACH_LISTE_MS);
    }

    /* ------------------------------------------------ OK */
    /** Eine Änderung senden: währenddessen zählt kein zweites OK, und ältere Antworten überschreiben den neuen Stand nicht. */
    async function senden(tun, listen = true) {
      if (z.sendet) return false;
      z.sendet = true;
      z.folge += 1;
      try {
        const neu = await tun();
        if (listen) { z.daten = neu; z.geladen = Date.now(); }
        return !z.zu;
      } catch (fehler) { if (!z.zu) { api.hinweis(fehler.message, 5000); ton("fehler"); } return false; } finally { z.sendet = false; }
    }
    async function andereOk() {
      const art = seite().art, x = eintraege()[z.wahl];
      if (!x) return;
      if (art === "lesen") { leseStart(); return; }
      if (art === "eigen") { x.tun(); return; }
      if (art === "ranzen") {
        const gepackt = () => Boolean(z.daten.ranzen) && z.daten.ranzen.erledigt === z.daten.ranzen.sachen.length, vorher = gepackt();
        if (!await senden(() => api.sende("/api/meintag/ranzen", { nr: z.wahl, an: !x.erledigt }))) return;
        if (gepackt() && !vorher) { ereignis("geschafft", "sieg"); konfetti(box); } else ton(x.erledigt ? "bewegen" : "ok");
        if (!x.erledigt) { const w = eintraege().findIndex((y, i) => i > z.wahl && !y.erledigt); if (w >= 0) z.wahl = w; }
      } else {
        if (x.erledigt) { api.hinweis(ohneDia() ? "Schon bestätigt." : "Schon bestätigt – toll gemacht! 💎"); return; }
        if (x.wartet) { api.hinweis("Mama oder Papa schauen gleich nach."); return; }
        if (!await senden(() => api.sende("/api/meintag/aufgabe", { nr: z.daten.aufgaben[z.wahl].nr }))) return;
        api.hinweis("Prima! Mama oder Papa schauen gleich nach.");
        ton("ok");
      }
      zeige();
    }

    async function haken(an) {
      const r = routine(), s = r?.schritte[z.wahl];
      if (!s) return;
      if (an && s.gesperrt) {                                /* 8.0.8: Schritt für Schritt - zum nächsten offenen springen */
        const naechster = r.schritte.findIndex((x) => !x.erledigt);
        api.hinweis(`Schritt für Schritt: erst „${r.schritte[naechster]?.text}“!`, 4000); ton("fehler");
        if (naechster >= 0) { z.wahl = naechster; zeige(); }
        return;
      }
      const vorher = r.geschafft;
      if (!await senden(() => api.sende("/api/meintag/abhaken", { nr: r.nr, schritt: z.wahl, an }))) { if (!z.zu) zeige(); return; }
      const neu = routine(), fertig = Boolean(an && neu?.geschafft && !vorher);
      if (fertig && neu.puenktlich) { ereignis("geschafft", "sieg"); konfetti(box); }   /* 8.0.69: zu spät = kein Jubel */
      else ton(an ? "ok" : "bewegen");
      if (an && neu) {                       /* zum nächsten offenen Schritt */
        const weiter = neu.schritte.findIndex((x, i) => i > z.wahl && !x.erledigt);
        if (weiter >= 0) z.wahl = weiter;
      }
      zeige();
      if (fertig) vielleichtAbendBlick();
    }
    function ok() {
      const r = routine();
      if (seite()?.art === "blick") { blickWeiter(); return; }
      if (seite()?.art === "heute") { oeffneKarte(); return; }
      if (!r) { andereOk(); return; }
      const s = r.schritte[z.wahl];
      if (s.timer && !s.erledigt && !s.gesperrt) timerStart(s); else haken(!s.erledigt);
    }

    /* ------------------------------------------------ Timer (z. B. Zähne putzen) */
    /* 6.8.10: Ton im Timer am Fernseher aus- und einschalten (↓), merkt sich der Fernseher */
    const tonAus = () => { try { return localStorage.getItem(persoenlich("ff-meintag-ton")) === "aus"; } catch (_) { return false; } };
    const setzeTonAus = (aus) => { try { localStorage.setItem(persoenlich("ff-meintag-ton"), aus ? "aus" : "an"); } catch (_) { /* egal */ } };
    function timerStart(s) {
      /* "stumm" = ohne, "lied:<id>" = eingebautes Lied (8.0.4), sonst ein Klang; ein Schritt darf ein eigenes Lied haben.
       * 8.0.32: "" (keine Wahl) = jeder Timer der Liste ein eigenes Lied; „ohne Lied“ je Schritt; keine Listen-Musik mehr */
      const r = routine();
      const musik = s.lied || "lied:" + liedFuerSchritt(r?.schritte || [s], Math.max(0, (r?.schritte || [s]).indexOf(s)));
      const ende = Date.now() + s.timer * 1000;
      /* einmal aufbauen, danach nur Scheibe und Zahl ändern (Pi 3: nichts jede Sekunde neu zeichnen) */
      const sch = scheibe(1, uhrText(s.timer), "gross");
      const rest_ = sch.querySelector(".mt-scheibe-rest"), zahl = sch.querySelector(".mt-scheibe-text");
      const satz = el("div", { class: "mt-timer-text", text: "Los geht's!" });
      const anzeige = el("div", { class: "mt-timer" },
        el("div", { class: "mt-timer-titel" }, s.symbol ? bild(s.symbol) : null, el("span", { text: s.text })),
        el("div", { class: "mt-timer-mitte" }, sch, mitFranzi() ? el("div", { class: "mt-franzi-platz" }, franzi("froh", "mt-franzi-gross"),
          /* 6.9.34: beim Zähneputzen hält Franzi eine Zahnbürste (schrubbt nur in der Stufe „hoch“) */
          /zahn|zähne/i.test(s.text) ? el("div", { class: "mt-buerste" }, bild("🪥")) : null) : null), satz);
      let audio = null, lied = null;
      const tonAn = () => {
        if (tonAus() || musik === "stumm") return;
        if (!musik || musik.startsWith("lied:")) { lied = liedSpielen(musik.slice(5)); return; }
        audio = new Audio("/api/klang?id=" + encodeURIComponent(musik));   /* Archiv oder eigener Klang der Eltern */
        audio.loop = !musik.startsWith("eigen@timer:"); audio.volume = 0.7;   /* 8.0.119: Routine-Lied einmal, dann läuft der Timer still */
        audio.play().catch(() => { audio = null; });
      };
      const tonWeg = () => { lied?.(); lied = null; if (audio) { audio.pause(); audio = null; } };
      const tonZeile = el("div", { class: "mt-timer-ton" });
      const zeigeTon = () => { tonZeile.textContent = musik === "stumm" ? "" : tonAus() ? "🔇 Ton aus · ↓ an" : "🔊 Ton an · ↓ aus"; };
      zeigeTon();
      tonAn();
      const schritt = () => {
        const rest = Math.max(0, Math.round((ende - Date.now()) / 1000));
        rest_.setAttribute("stroke-dasharray", `${(100 * rest / s.timer).toFixed(2)} 100`);
        zahl.textContent = uhrText(rest);
        satz.textContent = rest === 0 ? "Fertig – super gemacht!" : rest <= s.timer / 2 ? "Schon die Hälfte – weiter so!" : "Los geht's!";
        if (rest === 0) fertig(true);
      };
      const id = setInterval(schritt, 1000);
      anzeige.append(tonZeile);
      z.timer = { stopp() { clearInterval(id); tonWeg(); },
                  ton() { setzeTonAus(!tonAus()); tonWeg(); tonAn(); zeigeTon(); } };
      hilfe.textContent = "OK = fertig · STOP abbrechen";          /* 6.8.9: früher fertig? OK hakt ab */
      inhalt.replaceChildren(anzeige);
      schritt();
      ton("ok");
      function fertig(geschafft) {
        if (!z.timer) return;
        z.timer.stopp();
        z.timer = null;
        hilfe.textContent = HILFE;
        if (geschafft) haken(true); else zeige();
      }
      z.timer.abbrechen = () => fertig(false);
      z.timer.frueh = () => fertig(true);
    }

    /* ------------------------------------------------ 6.5: Vorlesen - nur der Pegel zählt, nichts wird aufgenommen */
    async function leseStart() {
      let strom;
      try {
        strom = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      } catch (_) {
        api.hinweis("Kein Mikrofon gefunden – bitte Mama oder Papa fragen.", 5000); ton("fehler"); return;
      }
      if (z.zu || z.timer) { strom.getTracks().forEach((t) => t.stop()); return; }         /* inzwischen geschlossen: Mikro gleich wieder frei */
      const ziel = z.daten.lesen.ziel_min * 60, schon = z.daten.lesen.heute_min * 60;
      const ac = new AudioContext(), analyse = ac.createAnalyser();
      analyse.fftSize = 2048;
      ac.createMediaStreamSource(strom).connect(analyse);
      const puffer = new Float32Array(analyse.fftSize);
      const sch = scheibe(Math.max(0, 1 - schon / ziel), uhrText(Math.max(0, Math.ceil(ziel - schon))) || "✔", "gross");
      const rest_ = sch.querySelector(".mt-scheibe-rest"), zahl = sch.querySelector(".mt-scheibe-text");
      const satz = el("div", { class: "mt-timer-text", text: mitFranzi() ? "Lies laut vor – Franzi hört zu!" : "Lies laut vor!" });
      if (ac.state === "suspended") ac.resume().catch(() => {});
      inhalt.replaceChildren(el("div", { class: "mt-timer" },
        el("div", { class: "mt-timer-titel" }, bild("📖"), el("span", { text: "Vorlese-Zeit" })),
        el("div", { class: "mt-timer-mitte" }, sch, mitFranzi() ? el("div", { class: "mt-franzi-platz" }, franzi("froh", "mt-franzi-gross")) : null), satz));
      hilfe.textContent = "STOP beenden";
      let gelesen = 0, gesendet = 0, still = 0, zuletzt = performance.now(), gemeldet = false;
      const id = setInterval(() => {
        const jetzt = performance.now(), dt = Math.min(1, (jetzt - zuletzt) / 1000);
        zuletzt = jetzt;
        analyse.getFloatTimeDomainData(puffer);
        const laut = pegel(puffer) > 0.06;
        /* kurze Atempausen zählen mit, längere Stille nicht */
        if (laut) still = 0; else still += dt;
        if (laut || still < 2) gelesen += dt;
        const gesamt = schon + gelesen, rest = Math.max(0, Math.ceil(ziel - gesamt));
        rest_.setAttribute("stroke-dasharray", `${(100 * rest / ziel).toFixed(2)} 100`);
        zahl.textContent = rest ? uhrText(rest) : "✔";
        satz.textContent = rest === 0 ? "Geschafft – toll vorgelesen! Du darfst weiterlesen." : still >= 2 ? "Lies weiter laut vor …" : mitFranzi() ? "Franzi hört zu …" : "Schön, weiter so …";
        if (rest === 0 && !gemeldet && schon < ziel) { gemeldet = true; melden(); }
      }, 250);
      z.timer = { stopp() { clearInterval(id); strom.getTracks().forEach((t) => t.stop()); ac.close(); } };
      async function melden() {
        const sek = Math.round(gelesen - gesendet);
        gesendet += sek;
        try {
          const d = await api.sende("/api/meintag/lesen", { sekunden: sek });
          if (d.neuer_stempel) { ereignis("stern", "sieg"); konfetti(box); }
        } catch (fehler) { api.hinweis(fehler.message, 5000); }
      }
      z.timer.abbrechen = async () => {
        z.timer.stopp(); z.timer = null;
        hilfe.textContent = HILFE;
        if (gelesen - gesendet >= 10) await melden();
        await lade();
      };
    }

    inhalt.replaceChildren(el("p", { class: "b-warten", text: "Einen Moment …" }));
    lade(true);
    const auffrischen = setInterval(() => lade(), 30 * 1000);     /* Zeit-Scheibe und neue Listen */

    return {
      taste(t) {
        const zurueck = t === "Escape" || t === "Backspace", bestaetigt = t === "Enter" || t === " ";
        if (z.gast) { if (!z.gast.teil.taste(t)) { gastZu(); lade(); } return true; }
        if (z.timer) {
          if (z.timer.taste) return z.timer.taste(t);                                        /* v9: Tastatur in „Meins“ */
          if (zurueck) z.timer.abbrechen();
          else if (bestaetigt) z.timer.frueh?.();                                           /* 6.8.9: schon fertig */
          else if (t === "ArrowDown") z.timer.ton?.();                                       /* 6.8.10: Ton aus/an */
          return true;                                    /* während des Timers keine anderen Tasten */
        }
        if (seite()?.art === "eigen" && !z.sendet && (zurueck ? plan.zurueck() : plan.taste(t))) return true;
        if (zurueck) { clearTimeout(z.blickUhr); return !z.sendet && zurUebersicht(); }
        const n = seiten().length;
        if (!n || z.sendet) return true;
        clearTimeout(z.blickUhr);
        if (seite().art === "heute" && t.startsWith("Arrow")) {
          const neu = weiter(t, z.wahl, eintraege().length);
          if (neu !== z.wahl) { z.wahl = neu; ton("bewegen"); zeige(); }
          return true;
        }
        if (t === "ArrowLeft" || t === "ArrowRight") {             /* von Seite zu Seite blättern, die Übersicht und Franzis Aufgaben ausgelassen */
          const ziele = seiten().map((x, i) => i).filter((i) => !["heute", "extra"].includes(seiten()[i].art)), hier = ziele.indexOf(z.liste);
          if (ziele.length > 1) { z.liste = ziele[(hier + (t === "ArrowLeft" ? ziele.length - 1 : 1)) % ziele.length]; plan.anfang(); z.wahl = ersterOffene(); ton("bewegen"); zeige(); }
          return true;
        }
        if (seite().art === "blick" && (bestaetigt || t === "ArrowDown")) { ton("ok"); blickWeiter(); return true; }
        if (t === "ArrowUp" || t === "ArrowDown") {
          const m = eintraege().length;
          if (m > 1) { z.wahl = (z.wahl + (t === "ArrowUp" ? m - 1 : 1)) % m; ton("bewegen"); zeige(); }
          return true;
        }
        if (bestaetigt) ok();
        return true;
      },
      schliesse() { z.zu = true; gastZu(); clearInterval(auffrischen); clearTimeout(z.blickUhr); z.timer?.stopp(); z.timer = null; },
    };
  },
};
