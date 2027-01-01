/* FernsehFranzi 9.2 - Der gemeinsame Shop: Filme, Serien, Musik, Hörbücher und Retro-Spiele an einem Ort, dazu „Meine Sachen“.
 *
 * Oben die Abteilungen, darunter Regale wie in einem Laden. Franzi steht an der Kasse und sagt, was gerade gewählt ist. OK öffnet die Seite einer Ware:
 * ansehen, reinhören, wünschen, kaufen. Gestöbert wird immer hier im Laden (9.3.1 auch bei Filmen und Serien); nur die Seite eines einzelnen Titels liegt in der Videothek, STOP führt zurück ins Regal.
 * Preise, Besitz und Bezahlen prüft der Server (laden.py, musikshop.py, retroshop.py, videothek.py); hier wird nur gezeigt und gefragt. */
import { el, bild, franzi, tastenHilfe } from "../gemeinsam.js";
import { ton } from "./kern.js";
import { knopf, waehlbar, seitenFokus } from "../bausteine.js";
import { stilLaden, regal, regalKarte, mehrKarte, titelbild, viele } from "../regal.js";

const PROBE_S = 30, ABC_AB = 48;
const JE_BRETT = { pakete: 6, filme: 8, serien: 8, musik: 6, hoerbuch: 6, spiele: 6, zeit: 6 };
const WORTE = { pakete: ["Paket", "Pakete"], filme: ["Film", "Filme"], serien: ["Serie", "Serien"], musik: ["Album", "Alben"], hoerbuch: ["Hörbuch", "Hörbücher"], spiele: ["Spiel", "Spiele"], zeit: ["Angebot", "Angebote"] };
const ART = { album: "musik", buch: "hoerbuch" };
const anfang = (n) => { const b = String(n).normalize("NFD").replace(/[^A-Za-z0-9]/g, "").charAt(0).toUpperCase(); return /[A-Z]/.test(b) ? b : "0-9"; };

export default {
  symbol: "🛍️",
  /** api.start: „abteilung|gewählte Karte|Stelle beim Stöbern“ (Rückweg aus der Videothek, Kachel „Shop“ in den Bereichen) */
  oeffne(box, api) {
    box.className = "overlay b-wurzel b-seite b-papier sh b-rein";
    const [startWo, startKarte = "", startStelle = ""] = String(api.start || "").split("|");
    const z = { d: null, meine: null, wo: startWo || "alles", weg: [], stelle: "", dialog: null, kauft: false, zu: false, nr: 0 };
    const reiter = el("nav", { class: "sh-reiter" }), konto = el("div", { class: "sh-konto" }), flaeche = el("div", { class: "sh-flaeche", "data-rollt": "" });
    const blase = el("div", { class: "sh-blase" }), figur = el("div", { class: "sh-franzi" }), hilfe = el("div", { class: "b-hilfe sh-hilfe" });
    const kopf = el("div", { class: "sh-kopf" }, el("div", { class: "sh-schild" }, bild("🛍️"), el("h1", { text: "Shop" })), reiter, konto);
    const kasse = el("div", { class: "sh-kasse" }, figur, blase);
    const inhalt = el("div", { class: "sh-inhalt" }, el("div", { class: "sh-markise", "aria-hidden": "true" }), kopf, flaeche, kasse, hilfe);
    const fokus = seitenFokus(inhalt, { ton });
    const medien = api.oeffneMedien || (() => api.hinweis("Das geht nur am Fernseher selbst.")), retro = api.starteRetro || medien;      /* zum Ausprobieren im Elternbereich */
    let gesicht = "";
    const sagt = (text, g = "froh") => { blase.textContent = text; if (g !== gesicht) { gesicht = g; figur.replaceChildren(franzi(g)); } };
    const hilfeText = (text) => hilfe.replaceChildren(tastenHilfe(el("span", { text })));
    const geld = (n) => { if (n !== undefined && n !== null) z.geld = n; konto.replaceChildren(bild("💎"), ` ${z.geld ?? 0}`); };

    /* ---------------------------------------------------------------- Reinhören */
    let probe = null, probeUhr = 0, probeZeile = null;
    function probeAus() {
      clearTimeout(probeUhr);
      if (probe) { probe.pause(); probe.removeAttribute("src"); probe.load(); probe = null; }
      probeZeile?.classList.remove("laeuft"); probeZeile = null;
    }
    function reinhoeren(art, pfad, zeile) {
      const dieselbe = probeZeile === zeile;
      probeAus();
      if (dieselbe) return;
      probe = new Audio(`/api/musikshop/probe?art=${art}&pfad=${encodeURIComponent(pfad)}`);
      probeZeile = zeile; zeile.classList.add("laeuft");
      const ich = probe;
      probe.addEventListener("ended", probeAus);
      probe.addEventListener("playing", () => { clearTimeout(probeUhr); probeUhr = setTimeout(probeAus, PROBE_S * 1000); });
      probe.play().catch(() => { if (probe === ich) { probeAus(); api.hinweis("Reinhören geht gerade nicht."); } });
    }

    /* ---------------------------------------------------------------- Seiten wechseln */
    function zeige(knoten, zuerst, hilfeSatz) {
      probeAus();
      flaeche.replaceChildren(...knoten.filter(Boolean));
      flaeche.scrollTop = 0;
      fokus.waehle((typeof zuerst === "string" ? flaeche.querySelector(`[data-id="${CSS.escape(zuerst)}"]`) : zuerst) || flaeche.querySelector("[data-f]") || reiter.querySelector(".an"));
      erzaehlen();
      hilfeText(hilfeSatz);
    }
    /** Seite öffnen und merken, wohin STOP führt */
    function weiter(seite) {
      const vorher = z.jetzt, karte = fokus.jetzt()?.dataset.id || "";
      z.weg.push(() => vorher(karte));
      z.jetzt = seite; z.imRegal = false; z.stelle = ""; ton("ok"); return seite();
    }
    function zurueck() {
      const seite = z.weg.pop();
      if (!seite) return false;
      z.stelle = ""; ton("bewegen"); probeAus(); seite(); return true;
    }
    async function holen(adresse) {
      const nr = ++z.nr;
      try { const d = await api.hole(adresse); return z.zu || nr !== z.nr ? null : d; } catch (f) {
        if (!z.zu && nr === z.nr) { sagt(f.message, "traurig"); api.hinweis(f.message); }
        return null;
      }
    }

    /* ---------------------------------------------------------------- Franzi an der Kasse */
    function erzaehlen() {
      const k = fokus.jetzt(), w = k?.__karte;
      if (!w) { if (k?.dataset.info) sagt(k.dataset.info); return; }
      if (w.nein) { sagt(w.nein); return; }
      const preis = w.preis === null || w.preis === undefined ? "" : w.preis ? `${w.ab ? "ab " : ""}${viele(w.preis, "Diamant", "Diamanten")}${w.je ? " je " + w.je : ""}` : "kostet nichts";
      const fehlt = w.preis > (z.geld ?? 0) ? ` Dir fehlen noch ${w.preis - z.geld}.` : "";
      sagt([w.name, w.unter, preis || w.marke].filter(Boolean).join(" · ") + (fehlt && preis ? "." + fehlt : ""), w.wunsch ? "verliebt" : fehlt && preis ? "staunen" : "froh");
    }

    /* ---------------------------------------------------------------- Abteilungen */
    const hat = (id) => z.d?.regale.some((r) => r.id === id);
    function reiterMalen() {
      const alle = [["alles", "✨", "Alles"], ...(z.d?.regale || []).filter((r) => r.id !== "pakete" || !hat("filme")).map((r) => [r.id, r.symbol, r.name]), ["meine", "🎒", "Meine Sachen"]];
      if (!alle.some(([id]) => id === z.wo)) z.wo = z.d?.regale.length ? "alles" : "meine";
      reiter.replaceChildren(...alle.filter(([id]) => id !== "alles" || z.d?.regale.length > 1).map(([id, symbol, name]) => waehlbar(el("button", { class: "sh-abteilung" + (id === z.wo ? " an" : ""), type: "button", tabindex: "-1", "data-id": "abt-" + id },
        bild(symbol), el("span", { text: name })), () => { ton("ok"); abteilung(id, "abt-" + id); }, { name, info: id === "meine" ? "Hier liegt alles, was du schon hast." : id === "alles" ? "Schau dich um!" : `Alles aus der Abteilung ${name}` })));
    }
    function abteilung(id, karte = "") {
      if (id === "filme" && !hat("filme") && hat("pakete")) id = "pakete";      /* alle Filme ausgeliehen: die Pakete haben dann ihren eigenen Reiter */
      z.wo = id; z.imRegal = true; z.weg = []; z.stelle = ""; z.jetzt = (k) => abteilung(id, k);
      if (!z.d.regale.length) id = z.wo = "meine";
      reiterMalen();                                              /* v10: Shop ganz leer -> gleich „Meine Sachen“ */
      if (id === "meine") { meine(karte); return; }
      const nur = z.d.regale.filter((r) => id === "alles" || r.id === id), pakete = z.d.regale.filter((r) => id === "filme" && r.id === "pakete");      /* 9.3.1: Pakete stehen bei den Filmen ganz oben */
      const teile = [...pakete, ...nur].flatMap((r) => (id === "alles" || r.id === "pakete" ? [brett(r)] : grosseAbteilung(r)));
      zeige(teile, karte.startsWith("abt-") ? reiter.querySelector(".an") : karte, "Pfeile wählen · OK ansehen · STOP zurück");
      if (!karte) sagt(id === "alles" ? "Willkommen in meinem Laden! Such dir etwas Schönes aus." : `Das sind meine ${viele(nur[0]?.anzahl || 0, ...WORTE[id])}. Was gefällt dir?`);
    }
    const oeffnen = (k) => () => (k.art === "zeit" ? zeitTauschen(k) : k.art === "paket" ? weiter((merke) => paket(k, typeof merke === "string" ? merke : "")) : k.art === "film" || k.art === "serie" ? film(k) : weiter((merke) => ware(k, typeof merke === "string" ? merke : "")));
    const karten = (liste) => liste.map((k) => regalKarte(k, oeffnen(k)));
    const alleText = (r) => ({ filme: "Alle Filme", serien: "Alle Serien", musik: "Alle Alben", hoerbuch: "Alle Hörbücher", spiele: "Alle Spiele" })[r.id];
    const stoebernTun = (r, k = "", name = "") => () => weiter((karte) => stoebern(r, k, "", karte, name));

    function brett(r) {
      const n = JE_BRETT[r.id], mehr = r.anzahl > n;
      return regal(r.symbol, r.name, `${viele(r.anzahl, ...WORTE[r.id])}`, [...karten(r.karten.slice(0, mehr ? n : n + 1)), ...(mehr ? [mehrKarte("Mehr …", alleText(r), () => { ton("ok"); abteilung(r.id); })] : [])], r.id);
    }
    function zeitTauschen(k) {                              /* 9.3: Diamanten gegen Zeit */
      if (k.nein) { ton("fehler"); sagt(k.nein, "traurig"); api.hinweis(k.nein); return; }
      fragen(k.name, k.preis, (anfrage) => api.sende("/api/zeittausch", { art: k.id, preis: k.preis, anfrage }).then(() => () => {}), { frage: `Möchtest du ${k.preis} Diamanten gegen ${k.name} tauschen?`, ja: "Ja, tauschen", danach: `Getauscht! Du hast ${k.name} mehr.` });
    }
    /* 9.3.1: Film-Paket der Eltern - alle Filme zu einem Preis ausleihen */
    function paket(k, merke = "") {
      z.jetzt = (m) => paket(k, m); z.stelle = ["paket", k.id].map(encodeURIComponent).join("~");
      const n = k.filme.length, spart = k.preis ? k.einzeln - k.preis : 0, bis = new Date(k.bis + "T12:00").toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
      if (k.geliehen) {                                    /* 9.3.2: schon ausgeliehen - bleibt im Regal stehen */
        const hin = knopf("🎒 Zu meinen Sachen", () => { z.meine = null; abteilung("meine"); }, "haupt");
        hin.dataset.id = "kaufen";
        zeige([wareSeite(k, [el("h2", { class: "sh-name", text: `${k.symbol} ${k.name}` }), el("p", { class: "sh-satz", text: "Dieses Paket hast du schon ausgeliehen." }),
          el("p", { class: "sh-satz leise", text: "Die Filme liegen in „Meine Sachen“. Jeder hat ab seinem Start 48 Stunden Zeit." }), el("div", { class: "sh-knoepfe" }, hin)]),
          regal("🎬", "Diese Filme sind drin", "", karten(k.filme))], merke || "kaufen", "Pfeile wählen · OK auswählen · STOP zurück");
        if (!merke) sagt("Das Paket hast du schon. Viel Spaß beim Gucken!", "jubel");
        return;
      }
      const los = knopf(k.preis ? `💎 ${k.preis} · Alle ${n} ausleihen` : `🎁 Alle ${n} ausleihen`, () => {
        if (k.grund) { ton("fehler"); sagt(k.grund, "traurig"); api.hinweis(k.grund); return; }
        fragen("", k.preis, () => api.sende("/api/videothek/paket-leihen", { id: k.id.split(":")[1], preis: k.preis }).then(() => () => { z.meine = null; abteilung("meine"); }),
          { frage: `Möchtest du das Paket „${k.name}“ ausleihen?`, ja: "Ja, ausleihen", danach: `Viel Spaß! Alle ${n} Filme liegen jetzt in „Meine Sachen“.` });
      }, "haupt" + (k.grund ? " zu" : ""));
      los.dataset.id = "kaufen";
      zeige([wareSeite(k, [el("h2", { class: "sh-name", text: `${k.symbol} ${k.name}` }), el("p", { class: "sh-satz leise", text: `${n} Filme zusammen, nur bis ${bis}` }),
        k.grund ? el("p", { class: "sh-satz mahnung", text: k.grund }) : fehltSatz(k.preis) || (spart > 0 ? el("p", { class: "sh-satz", text: `Einzeln kosten sie ${k.einzeln} Diamanten. Du sparst ${spart}!` }) : null),
        el("p", { class: "sh-satz leise", text: `Jeder Film hat ab seinem Start 48 Stunden Zeit. Am Tag gehen bis zu ${viele(Math.min(k.tag, n), "Film", "Filme")}.` }),
        el("div", { class: "sh-knoepfe" }, los)]), regal("🎬", "Diese Filme sind drin", "", karten(k.filme))], merke || "kaufen", "Pfeile wählen · OK auswählen · STOP zurück");
      if (!merke) sagt(`${n} Filme auf einmal! Schau mal, was alles im Paket ist.`, "jubel");
    }
    function grosseAbteilung(r) {
      if (r.id === "zeit") return [regal(r.symbol, "Diamanten gegen Zeit", r.karten[0]?.unter || "", karten(r.karten), r.id), el("p", { class: "sh-satz", text: r.karten[0]?.nein || "Die Zeit bekommst du sofort dazu. Bettzeit und Ruhezeiten bleiben, wie sie sind." })];
      const n = JE_BRETT[r.id] + 1, alle = knopf(`${alleText(r)} ansehen (${r.anzahl})`, stoebernTun(r), "haupt");
      alle.dataset.id = "alle";
      alle.dataset.info = r.id === "spiele" ? "Von A bis Z, Konsole für Konsole" : "Hier findest du wirklich alles.";
      const faecher = [...(r.kategorien || []).map((k) => waehlbar(el("button", { class: "sh-fach", type: "button", tabindex: "-1", "data-id": "fach-" + k.id }, bild(k.symbol), el("b", { text: k.name }), el("small", { text: viele(k.anzahl, ...WORTE[r.id]) })),
        stoebernTun(r, k.id, k.name), { info: `${k.name}: ${viele(k.anzahl, ...WORTE[r.id])}` }))];
      const reihen = [];
      for (let i = 0; i < r.karten.length; i += n) reihen.push(r.karten.slice(i, i + n));
      return [r.sperrzeit ? el("p", { class: "sh-satz", text: "Gerade ist Sperrzeit. Die Videothek öffnet danach wieder." }) : null,
        ...reihen.slice(0, 2).map((x, i) => (i ? el("section", { class: "rg-regal" }, el("div", { class: "rg-brett" }, ...karten(x))) : regal(r.symbol, r.id === "spiele" || r.id === "musik" || r.id === "hoerbuch" ? "Diese Woche im Schaufenster" : r.name, "", karten(x), r.id))),
        el("div", { class: "sh-knoepfe" }, alle), faecher.length > 1 ? el("div", { class: "sh-faecher" }, ...faecher) : null];
    }

    /* ---------------------------------------------------------------- Stöbern: alles einer Abteilung, bei vielen nach Buchstaben */
    async function stoebern(r, kat, b = "", karte = "", name = "") {
      const art = r.id, video = art === "filme" || art === "serien";
      const d = await holen(video ? `/api/laden/videothek?art=${art}&kat=${encodeURIComponent(kat)}${r.meine ? "&meine=1" : ""}` : art === "spiele" ? `/api/retroshop/spiele?system=${encodeURIComponent(kat)}` : `/api/musikshop/alben?art=${art}&kat=${encodeURIComponent(kat)}&b=${encodeURIComponent(b)}`);
      if (!d) return;
      let waren = [], buchstaben = [], jetzt = "", anzahl = 0;
      if (art === "spiele" || video) {
        waren = video ? d.karten : d.spiele.map((x) => ({ art: "spiel", id: x.id, name: x.name, unter: x.konsole, wunsch: x.wunsch, preis: x.preis, bild: x.bild ? `/api/retro/bild?id=${encodeURIComponent(x.id)}&v=${x.bild}` : "" }));
        anzahl = waren.length;
        if (anzahl > ABC_AB && !r.meine) {
          buchstaben = [...new Set(waren.map((x) => anfang(x.name)))].sort();
          jetzt = buchstaben.includes(b) ? b : buchstaben.find((x) => x !== "0-9") || buchstaben[0];
          waren = waren.filter((x) => anfang(x.name) === jetzt);
        }
      } else {
        const app = art === "musik" ? "archiv-musik" : "gute-nacht";
        waren = d.alben.map((x) => ({ art: art === "musik" ? "album" : "buch", id: x.pfad, name: x.name, unter: x.kuenstler, wunsch: x.wunsch, datei: x.datei, preis: x.preis,
          bild: `/api/hoerbuch/cover?app=${app}&pfad=${encodeURIComponent(x.pfad)}` }));
        buchstaben = d.buchstaben; jetzt = d.buchstabe; anzahl = d.anzahl;
      }
      z.jetzt = (k) => stoebern(r, kat, jetzt, k, name);
      if (video) z.stelle = [r.meine ? "meine" : "alle", art, kat, jetzt, name].map(encodeURIComponent).join("~");       /* STOP auf der Seite des Films führt genau hierher zurück */
      const leiste = buchstaben.map((x) => { const k = knopf(x, () => { ton("ok"); stoebern(r, kat, x, "abc-" + x, name); }, "sh-abc" + (x === jetzt ? " an" : "")); k.dataset.id = "abc-" + x; k.dataset.info = `Alles mit ${x}`; return k; });
      zeige([el("h2", { class: "sh-titel", text: `${name || (art === "spiele" && kat ? d.titel : r.meine ? `Meine ${WORTE[art][1]}` : alleText(r))} · ${viele(anzahl, ...WORTE[art])}` }),
        leiste.length ? el("div", { class: "sh-abcs" }, ...leiste) : null, el("div", { class: "sh-raster" }, ...waren.map((k) => regalKarte(k, oeffnen(k))))],
      karte || (waren[0] ? waren[0].id : ""), "Pfeile wählen · OK ansehen · STOP zurück");
    }

    /* ---------------------------------------------------------------- Eine Ware */
    async function ware(k, merke = "") {
      if (k.art === "spiel") {
        const x = await holen(`/api/retroshop/spiel?id=${encodeURIComponent(k.id)}`);
        if (x) spielZeigen(k, x, merke);
        return;
      }
      const a = await holen(`/api/musikshop/album?art=${ART[k.art]}&pfad=${encodeURIComponent(k.id)}`);
      if (a) albumZeigen(k, a, merke);
    }
    const wunschKnopf = (an, senden, neu) => { const x = knopf(an ? "💝 Auf dem Wunschzettel" : "🤍 Auf den Wunschzettel", async () => { try { await senden(!an); ton("ok"); neu(!an); } catch (f) { api.hinweis(f.message); } }); x.dataset.id = "wunsch"; return x; };
    const fehltSatz = (preis) => (preis > z.geld ? el("p", { class: "sh-satz mahnung", text: `Dir fehlen noch ${viele(preis - z.geld, "Diamant", "Diamanten")}. Mit Lernen und „Mein Tag“ verdienst du neue.` }) : null);
    const wareSeite = (k, teile, liste) => el("div", { class: "sh-ware" + (liste ? " mit-liste" : "") }, el("div", { class: `sh-gross rg-${k.art}` }, titelbild(k, true)), el("div", { class: "sh-ware-text" }, ...teile), liste);

    function spielZeigen(k, x, merke) {
      geld(x.diamanten);
      const haupt = x.meins ? knopf("▶ Jetzt spielen", () => spielen(x), "haupt") : knopf(x.preis ? `💎 ${x.preis} · Kaufen` : "🎁 Mitnehmen", () => fragen(`das Spiel „${x.name}“`, x.preis, (anfrage) => api.sende("/api/retroshop/kaufen", { id: x.id, preis: x.preis, anfrage }).then((r) => () => spielZeigen(k, r.spiel, "kaufen"))), "haupt");
      haupt.dataset.id = "kaufen";
      const satz = [x.konsole, x.genre, x.jahr, x.spieler && x.spieler !== "1" ? `${x.spieler} Spieler` : ""].filter(Boolean).join(" · ");
      zeige([wareSeite(k, [el("h2", { class: "sh-name", text: x.name }), el("p", { class: "sh-satz leise", text: satz }),
        x.meins ? el("p", { class: "sh-satz", text: "Das Spiel gehört dir. Du findest es immer unter „Retro-Spiele“ und in „Meine Sachen“." }) : fehltSatz(x.preis) || el("p", { class: "sh-satz", text: "Einmal kaufen, für immer behalten." }),
        el("div", { class: "sh-knoepfe" }, haupt, x.meins ? null : wunschKnopf(x.wunsch, (an) => api.sende("/api/retroshop/wunsch", { id: x.id, an }), (an) => spielZeigen(k, { ...x, wunsch: an }, "wunsch")))]), ...auchGut(x)], merke || "kaufen", "OK auswählen · STOP zurück");
      sagt(x.meins ? `Viel Spaß mit ${x.name}!` : `${x.name}? Das kenne ich! Das ist ein tolles Spiel.`, x.meins ? "jubel" : "froh");
    }
    const auchGut = (x) => {
      const mehr = (z.d?.regale.find((r) => r.id === "spiele")?.karten || []).filter((k) => k.id !== x.id).slice(0, 7);
      return mehr.length ? [regal("✨", "Das könnte dir auch gefallen", "", karten(mehr))] : [];
    };
    async function spielen(x) {
      const teile = x.id.split("/");
      retro({ system: x.system || teile[0], rom: x.rom || teile.slice(1).join("/") });
    }

    function albumZeigen(k, a, merke) {
      geld(a.diamanten);
      const art = ART[k.art], buch = art === "hoerbuch", neu = (r, m) => () => albumZeigen(k, r, m);
      const kaufen = (pfad, was, preis, m) => fragen(was, preis, (anfrage) => api.sende("/api/musikshop/kaufen", { art, pfad, preis, anfrage }).then((r) => neu(r.album, m)));
      const haupt = a.meins ? knopf("▶ Jetzt anhören", () => medien({ art: k.art, id: a.pfad, name: a.name, datei: a.datei }), "haupt")
        : knopf(a.preis ? `💎 ${a.preis} · ${buch ? "Kaufen" : "Ganzes Album kaufen"}` : "🎁 Mitnehmen", () => kaufen(a.pfad, buch ? `„${a.name}“` : `das Album „${a.name}“`, a.preis, "kaufen"), "haupt");
      haupt.dataset.id = "kaufen";
      const zeilen = a.titel.map((t, i) => {
        const hoeren = waehlbar(el("button", { class: "sh-lied", type: "button", tabindex: "-1", "data-id": "lied-" + i }, el("b", { text: String(i + 1) }), el("span", { text: t.name }), el("em", {}, bild("🎧"), " Reinhören")), () => reinhoeren(art, t.pfad, hoeren), { info: `Hör mal rein: ${t.name}` });
        const rechts = t.meins && !a.meins ? el("span", { class: "sh-lied-preis", text: "✔ deins" }) : a.meins || a.preis_lied === null ? null
          : waehlbar(el("button", { class: "sh-lied-preis", type: "button", tabindex: "-1", "data-id": "kauf-" + i, text: a.preis_lied ? `💎 ${a.preis_lied}` : "nehmen" }), () => kaufen(t.pfad, `das Lied „${t.name}“`, a.preis_lied, "kauf-" + i), { info: `Nur dieses Lied kaufen: ${t.name}` });
        return el("div", { class: "sh-lied-reihe" }, hoeren, rechts);
      });
      zeige([wareSeite(k, [el("h2", { class: "sh-name", text: a.name }), el("p", { class: "sh-satz leise", text: [a.kuenstler, viele(a.titel.length, ...(buch ? ["Kapitel", "Kapitel"] : ["Lied", "Lieder"])), a.jahr].filter(Boolean).join(" · ") }),
        a.meins ? el("p", { class: "sh-satz", text: "Gehört dir!" }) : fehltSatz(a.preis),
        el("div", { class: "sh-knoepfe" }, haupt, a.meins ? null : wunschKnopf(a.wunsch, (an) => api.sende("/api/musikshop/wunsch", { art, pfad: a.pfad, an }), (an) => albumZeigen(k, { ...a, wunsch: an }, "wunsch")))],
      el("div", { class: "sh-lieder", "data-rollt": "" }, ...zeilen))], merke || "kaufen", "Pfeile wählen · OK auswählen · STOP zurück");
      sagt(a.meins ? "Das gehört dir. Viel Spaß beim Hören!" : "Hör erst mal rein, bevor du dich entscheidest.", a.meins ? "jubel" : "froh");
    }

    /* ---------------------------------------------------------------- Kaufen: immer erst fragen, zweimal OK kauft nichts aus Versehen */
    function fragen(was, preis, senden, worte = {}) {
      probeAus();
      if (preis > z.geld) { ton("fehler"); sagt(`Dir fehlen noch ${viele(preis - z.geld, "Diamant", "Diamanten")}. Mit Lernen und „Mein Tag“ verdienst du neue.`, "traurig"); api.hinweis(blase.textContent); return; }
      const anfrage = `l${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
      const zu = () => { z.dialog = null; schleier.remove(); };
      const ja = knopf(preis ? `💎 ${preis} · ${worte.ja || "Ja, kaufen"}` : "Ja, mitnehmen", async () => {
        if (z.kauft) return;
        z.kauft = true;
        try {
          const danach = await senden(anfrage);
          zu(); geld((z.geld ?? 0) - preis); ton("sieg"); danach(); frisch();
          const satz = worte.danach || "Gekauft! Das gehört jetzt für immer dir."; sagt(satz, "jubel"); api.hinweis(satz + " 🎉");
        } catch (f) { zu(); ton("fehler"); sagt(f.message, "traurig"); api.hinweis(f.message); } finally { z.kauft = false; }
      }, "haupt"), nein = knopf("Lieber nicht", () => { ton("bewegen"); zu(); });
      const schleier = el("div", { class: "b-schleier" }, el("div", { class: "b-dialog sh-dialog" }, el("h2", { text: worte.frage || `Möchtest du ${was} kaufen?` }),
        el("p", { text: preis ? `Du hast ${viele(z.geld, "Diamant", "Diamanten")}. Danach sind es ${z.geld - preis}.` : "Das kostet nichts." }), el("div", { class: "sh-knoepfe" }, ja, nein)));
      box.append(schleier);
      const f = seitenFokus(schleier, { ton });
      f.waehle(nein); ton("ok");
      z.dialog = (t) => { if (t === "Escape" || t === "Backspace") { ton("bewegen"); zu(); } else f.taste(t); };
    }
    /** Nach dem Kauf stimmen die Regale nicht mehr: im Hintergrund neu holen, gezeigt wird es beim Zurückgehen */
    const frisch = () => { z.meine = null; api.hole("/api/laden").then((d) => { if (z.zu) return; z.d = d; geld(d.diamanten); if (z.imRegal && !z.dialog && z.wo !== "meine") abteilung(z.wo, fokus.jetzt()?.dataset.id || "abt-"); }).catch(() => {}); };

    /* ---------------------------------------------------------------- Meine Sachen */
    async function meine(karte = "") {
      if (!z.meine) { flaeche.replaceChildren(el("p", { class: "b-warten", text: "Ich hole deine Sachen …" })); if (karte.startsWith("abt-")) fokus.waehle(reiter.querySelector(".an")); const d = await holen("/api/laden/meine"); if (!d || z.wo !== "meine") return; z.meine = d; }
      const auf = (k) => () => (k.art === "spiel" ? spielen(k) : k.art === "film" || k.art === "serie" ? film(k) : medien(k, "meine|" + k.id));
      const alles = { filme: () => weiter((k) => stoebern({ id: "filme", meine: true }, "", "", k)), serien: () => weiter((k) => stoebern({ id: "serien", meine: true }, "", "", k)), musik: () => medien({ art: "musik" }, "meine|"), hoerbuch: () => medien({ art: "hoerbuch" }, "meine|"), spiele: () => api.oeffneOrdner("retro") };
      const faecher = z.meine.faecher.map((f) => {
        const n = JE_BRETT[f.id], mehr = f.anzahl > n + 1;
        const liste = f.karten.slice(0, mehr ? n : n + 1).map((k) => regalKarte(k, auf(k)));
        return regal(f.symbol, f.name, f.anzahl ? viele(f.anzahl, ...WORTE[f.id]) : "", f.anzahl ? [...liste, ...(mehr ? [mehrKarte("Alle", `${f.anzahl} ansehen`, alles[f.id], "alle-" + f.id)] : [])] : [el("p", { class: "sh-leer", text: f.leer })], f.id);
      });
      zeige(faecher.length ? faecher : [el("p", { class: "sh-satz", text: "Hier ist noch nichts. Mama oder Papa können etwas freischalten." })], karte.startsWith("abt-") ? reiter.querySelector(".an") : karte, "Pfeile wählen · OK starten · STOP zurück");
      if (!karte) sagt("Das gehört alles dir. Was machen wir heute?", "jubel");
    }

    /* ---------------------------------------------------------------- Filme und Serien: die Seite gibt es schon in der Videothek */
    const hier = (karte = "") => `${z.wo}|${karte}|${z.stelle}`;
    const film = (k) => { probeAus(); medien({ art: "film", id: k.id }, hier(k.id)); };
    /** Rückweg aus der Videothek mitten ins Stöbern */
    function anDieStelle(stelle, karte) {
      if (stelle.startsWith("paket~")) {
        const k = z.d.regale.find((x) => x.id === "pakete")?.karten.find((x) => x.id === decodeURIComponent(stelle.split("~")[1])), wo = z.wo;
        if (!k) return false;
        reiterMalen(); z.weg = [() => abteilung(wo, k.id)]; z.imRegal = false;
        paket(k, karte); return true;
      }
      const [was, art, kat, b, name] = stelle.split("~").map(decodeURIComponent), r = was === "meine" ? { id: art, meine: true } : z.d.regale.find((x) => x.id === art);
      if (!r) return false;
      z.wo = was === "meine" ? "meine" : art; z.imRegal = false; reiterMalen();
      z.weg = [() => abteilung(z.wo, was === "meine" ? "alle-" + art : "alle")];
      stoebern(r, kat, b, karte, name); return true;
    }

    hilfeText("STOP zurück");
    stilLaden("/css/shop.css").then(async () => {
      if (z.zu) return;
      box.replaceChildren(inhalt);
      sagt("Einen Moment, ich schließe auf …");
      const d = await holen("/api/laden");
      if (!d) { if (!z.zu) flaeche.replaceChildren(el("p", { class: "sh-satz", text: "Der Shop geht gerade nicht auf. Versuch es gleich noch einmal." })); return; }
      z.d = d; geld(d.diamanten);
      if (!startStelle || !anDieStelle(startStelle, startKarte)) abteilung(z.wo, startKarte);
    });

    return {
      taste(t) {
        if (z.dialog) { z.dialog(t); return true; }
        if (t === "Escape" || t === "Backspace") {
          if (zurueck()) return true;
          if (z.wo !== "alles" && z.wo !== (startWo || "alles") && z.d?.regale.length > 1) { ton("bewegen"); abteilung("alles"); return true; }
          return false;
        }
        const da = fokus.taste(t);
        if (/^Arrow/.test(t)) erzaehlen();
        return da || !/^F\d/.test(t);
      },
      schliesse() { z.zu = true; probeAus(); },
    };
  },
};
