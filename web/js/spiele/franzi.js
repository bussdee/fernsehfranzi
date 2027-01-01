/* FernsehFranzi 6.9.1 - Franzi als Haustier (eigener Entwurf): ihr Zimmer, Pflege, Minispiele, Sterne-Shop, Schrank, Tagebuch.
 *
 * ← → Reiter · ↑ ↓ wählen · OK machen · STOP zurück.
 * Ruhe im Alltag: Das Zimmer steht still, Franzi bewegt sich nur kurz (Animations-Stufe aus 6.8.12); kein Takt im
 * Hintergrund außer dem Nachladen alle 60 s. Nur Minispiele zeichnen flüssig - und nur, solange sie laufen.
 * Minispiele geben keine Sterne (sie machen Franzi glücklich). Sterne gibt es in „Mein Tag“, ausgeben kann man sie im Shop.
 */
import { el, bild, franzi, kleidungZuSachen, setzeFranziLaune, protokoll } from "../gemeinsam.js";
import { einmal } from "../anfrage.js";
import fotoalbum from "./fotoalbum.js";
import { kopf, ton, ereignis } from "./kern.js";
import { zaehnePutzen } from "./zaehneputzen.js";
import { schlaflied, doktorSpielen, trickUeben, pstSpiel, hausaufgabeMachen } from "./franzi-mini.js";
import { mikroOeffnen } from "./mikro.js";
import { schreckWache, SCHRECK, SCHRECK_SAETZE, SCHRECK_SAETZE_SCHLAF, BERUHIGT } from "./franzi-schreck.js";   /* 8.0.238 */                                                   /* 8.0.122 */       /* 8.0.53 */
import { reiter, liste, hinweisZeile } from "./seite.js";
import { raumSzene } from "./franzi-raum.js";
import { essenFangen, schrubben } from "./franzi-pflege.js";   /* 8.0.107 */
import { REITER, AKTIONEN, WERTE, GESICHT, PFLEGE_GESICHT, reaktion, RAUM_NAME, RAUM_DEKO, ZEICHNUNG, RAUM_TIPP, DING, BESCHREIBUNG, DING_AKTIONEN, DING_APP, DING_SATZ_NEU, OHNE_FREUDE, ART_NAME } from "./franzi-daten.js";   /* 8.0.107 */
import { musikQuelle, musikSpieler } from "../musik.js";
import { taktFolgen } from "./tanzen.js";
import { gespraechPlan, reaktion as gespraechReaktion, erinnerung } from "./franzi-gespraech.js";   /* 8.0.287 */
import { sprachBereit, stimmeAn, stimmeVorab, sage, verstumme } from "../sprache.js";   /* 8.0.292: Franzi spricht */
import { DING_SVG, dingBilderLaden, hatDingBild } from "./dinge.js";
import memory from "./memory.js";
import stimmspiele from "./stimmspiele.js";
import huepfen from "./huepfen.js";

/* 6.9.55: gezeichnete Gegenstände - PNG aus web/bilder/dinge (wenn vorhanden), sonst SVG aus dinge.js, sonst 3D-Symbol */
dingBilderLaden();
let dingNacht = false, dingWachstum = {}, dingPoster = "";
function dingBild(k) {
  /* 6.9.60: Nachttisch-Lampe leuchtet nur nachts */
  const stufe = dingWachstum[k.id];                                  /* 8.0.4: Hochbeet wächst Tag für Tag */
  const datei = k.id === "moebel-nachttisch" && !dingNacht ? "moebel-nachttisch-aus" : stufe ? `${k.id}-${stufe}` : k.id;
  if (k.id === "moebel-poster" && dingPoster) return el("img", { class: "fz-ding-png", src: dingPoster, alt: "" });        /* 9.2: das eigene Poster aus dem Modeatelier */
  if (hatDingBild(k.id)) return el("img", { class: "fz-ding-png", src: `/bilder/dinge/${datei}.png`, alt: "" });
  if (!DING_SVG[k.id]) return bild(k.symbol);
  const b = el("span", { class: "fz-ding-svg" });
  b.innerHTML = DING_SVG[k.id];                     /* fester Inhalt aus diesem Modul */
  return b;
}
/* 6.9.56: was ein Gegenstand Besonderes kann (Shop-Vorschau) */
/* 8.1: Bass und Tonstudio (Gitarre/Keyboard im Zimmer) sind groß - sie laden erst, wenn Franzi sie öffnet */
const SPAETER = { "spiel-bassabenteuer": () => import("./bass-abenteuer.js"), "spiel-lieder": () => import("./liedbastler.js") };
const EINGEBAUT = { "spiel-fotoalbum": fotoalbum, "spiel-memory": memory, "spiel-stimme": stimmspiele, "spiel-huepfen": huepfen };

export default {
  symbol: "🐾",
  oeffne(box, api) {
    const { inhalt, punkte, hilfe } = kopf(box, "🐾 Franzi", "← → Reiter · ↑ ↓ wählen · OK machen · STOP zurück");
    box.classList.add("franzi-haus");
    const z = { d: null, reiter: 0, wahl: 0, satz: "", jubel: 0, kaufen: null, spiel: null, fehler: "" };

    async function lade(besuch = false) {
      try {
        const vorher = z.d?.laune;
        z.d = await api.hole("/api/franzi" + (besuch ? "?besuch=1" : ""));
        setzeFranziLaune(z.d?.laune);                               /* 8.0.205 */
        if (!besuch && vorher !== z.d?.laune) z.satz = z.d.satz;     /* 9.0.10: Laune beginnt oder endet, während ihr Zimmer offen ist */
        if (besuch && z.d.satz) z.satz = z.d.satz;
        z.fehler = "";
      } catch (e) { z.fehler = e.message || "Franzi ist gerade nicht erreichbar."; }
      zeige();
    }
    async function sende(pfad, daten, danach) {
      try {
        z.d = /\/(kaufen|angebot)$/.test(pfad)                        /* v9: ein Druck kauft nie doppelt */
          ? await einmal(pfad + (daten.item || daten.nr), (anfrage) => api.sende(pfad, { ...daten, anfrage })) : await api.sende(pfad, daten);
        setzeFranziLaune(z.d?.laune);
        if (z.d.satz) z.satz = z.d.satz;
        danach?.();
        if (z.jubel > Date.now()) setTimeout(() => { if (z.jubel <= Date.now()) zeige(); }, z.jubel - Date.now() + 100);
      } catch (e) { api.hinweis(e.message || "Das ging gerade nicht."); ton("fehler"); }
      zeige();
    }

    /* ---------------------------------------------------------------- Einträge je Reiter */
    const ohneDia = () => z.d?.diamanten === false;                                  /* v9: Erwachsene haben keine Diamanten - kein Shop, kein Zähler */
    const reiterDa = () => (ohneDia() ? REITER.filter(([r]) => r !== "shop") : REITER);
    const art = () => (reiterDa()[z.reiter] || REITER[0])[0];
    function eintraege() {
      const d = z.d;
      if (!d) return [];
      /* 8.0.287: Gespräch - Franzi fragt, das Kind antwortet */
      if (z.gespraech) return z.gespraech.wartet ? [] : [
        { antwort: "ja", symbol: "👍", titel: "Ja", rechts: z.gespraech.sprache ? "oder sag es 🎤" : "" },
        { antwort: "nein", symbol: "👎", titel: "Nein" }, { antwort: "weiss-nicht", symbol: "🤷", titel: "Weiß nicht" }];
      /* 8.0.6: wie in der Musik-Seite - Künstler → Alben → Lieder; „Alle Lieder“ sammelt auch aus Unterordnern */
      /* 8.0.119: Liederbox - freie Kategorien, dazu ein Hinweis, wie viele Lieder noch warten */
      if (art() === "zimmer" && z.tanz?.box) return [
        ...z.tanz.box.map((k, i) => ({ tanz: "box", nr: i, symbol: "🎵", titel: k.name, rechts: `${k.lieder.length} ${k.lieder.length === 1 ? "Lied" : "Lieder"}` })),
        ...(z.tanz.gesperrt ? [{ tanz: "gesperrt", symbol: "🔒", titel: `${z.tanz.gesperrt} warten`,
                                 rechts: d.liederbox?.naechste ? `noch ${d.liederbox.naechste}× hören` : "" }] : []),
        { tanz: "zurueck", symbol: "‹", titel: "Zurück" }];
      if (art() === "zimmer" && z.tanz?.alben) return [
        z.tanz.ort ? { tanz: "alle", pfad: z.tanz.ort, symbol: "▶️", titel: `Alle Lieder von ${z.tanz.ort.split("/").pop()}` } : { tanz: "zufall", symbol: "🔀", titel: "Alles zufällig" },
        ...z.tanz.alben.map((a) => ({ tanz: "album", pfad: a.pfad, direkt: a.direkt, symbol: a.ordner ? "📁" : "💿", titel: a.name })), { tanz: "zurueck", symbol: "‹", titel: "Zurück" }];
      if (art() === "zimmer" && z.tanz?.spieler) {
        const p = z.tanz.spieler.audio.paused;
        return [{ tanz: "pause", symbol: p ? "▶️" : "⏸️", titel: p ? "Weiter tanzen" : "Pause" }, { tanz: "weiter", symbol: "⏭️", titel: "Nächstes Lied" },
                z.tanz.lieder ? { tanz: "liederbox", symbol: "🎵", titel: "Andere Lieder" } : { tanz: "auswahl", symbol: "💿", titel: "Andere Musik" },
                { tanz: "aus", symbol: "⏹️", titel: "Musik aus" }];
      }
      /* 8.0.234: in der Schule ist Franzi weg - nur ein Hinweis; danach stehen die Hausaufgaben ganz oben */
      if ((art() === "zimmer" || art() === "spielen") && d.schule?.jetzt) return [{ schulweg: true, symbol: "🏫", titel: "In der Schule", rechts: `bis ${d.schule.bis} Uhr` }];
      const trost = d.laune === "traurig";                                    /* 9.0.10: was Franzi jetzt hilft, steht ganz oben */
      if (art() === "zimmer") return [...(d.krank ? [{ id: "doktor", symbol: "🩺", titel: "Doktor spielen" }] : []),   /* 8.0.110 */
        ...(trost ? [{ id: "streicheln", symbol: "🤗", titel: "Franzi trösten" }] : []),
        ...(d.geschichte ? [{ geschichte: true, symbol: "📖", titel: "Geschichte von heute", rechts: "✨ neu" }] : []),   /* 8.1: statt Fenster */
        ...(d.schule?.hausaufgabe ? [{ id: "hausaufgabe", symbol: "✏️", titel: "Hausaufgaben", rechts: d.schule.symbol }] : []),
        ...(d.schlaeft ? [{ id: "pst", symbol: "🤫", titel: "Pst – leise zudecken", rechts: d.pst_heute ? "✔ heute" : "" }] : []),   /* 8.0.122 */
        ...(d.advent_offen ? [{ id: "advent", symbol: "🚪", titel: "Adventstürchen öffnen", rechts: "🎄 heute" }] : []),   /* 8.0.111 */
        ...AKTIONEN.filter(([a]) => !(trost && a === "streicheln")).filter(([a]) => a !== "ball" || d.besitz.includes("spielzeug-ball"))
        .map(([a, s, t]) => ({ id: a, symbol: s, titel: t })),
        ...(d.tricks?.naechster ? [{ id: "trick", symbol: "🎪", titel: "Trick üben", rechts: d.tricks.heute_geuebt ? "✔ heute" : `${d.tricks.naechster.symbol} ${d.tricks.naechster.uebung}/${d.tricks.naechster.noetig}` }] : []),   /* 8.0.111 */
        ...(d.musikbox ? [{ id: "musik", symbol: "🎶", titel: "Musik & tanzen" }] : []),
        ...(d.liederbox ? [{ tanz: "liederbox", symbol: "🎵", titel: "Liederbox", rechts: `Stufe ${d.liederbox.stufe}` }] : []),   /* 8.0.119 */
        /* 6.9.59: Mikrofon und Gitarre im Zimmer starten die Stimm- und Bass-Spiele (zusätzlich zu den Kacheln) */
        ...DING_AKTIONEN.filter((x) => d.besitz.includes(x.ding)).map((x) => ({ spiel: x.spiel, symbol: x.symbol, titel: x.titel })),
        ...(d.schlaeft ? [] : [{ reden: true, symbol: "💬", titel: "Mit Franzi reden" }]),   /* 8.0.287 */
        ...(d.schlaeft ? [] : [{ witz: true, symbol: "😂", titel: !z.witz ? "Erzähl mir einen Witz" : z.witz.i < z.witz.zeilen.length - 1 ? "Und dann? 🤔" : "Noch einen Witz!" }]),   /* 8.1 */
        ...(zimmerDinge().length ? [{ anfassen: true, symbol: "👆", titel: "Etwas anfassen" }] : [])];
      if (art() === "spielen") return d.katalog.filter((k) => k.art === "spiel" && k.hat)
        .map((k) => ({ id: k.id, symbol: k.symbol, titel: k.name, rechts: d.rekorde[k.id] ? `Rekord ${d.rekorde[k.id]}` : "" }));
      if (art() === "shop") return [
        ...d.angebote.map((a) => ({ angebot: a.nr, symbol: a.symbol, titel: a.name, preis: a.preis,
                                    zeile: "von Mama oder Papa",
                                    rechts: `${a.preis} 💎` + (a.noch === 0 ? " · diese Woche schon" : "") })),
        /* 8.0.4: was noch nicht aufgestellt werden kann (kein passender Raum), ist gesperrt - und steht weiter unten */
        /* 8.0.16: Angebot der Woche steht ganz oben, halber Preis */
        ...d.katalog.filter((k) => !k.hat && !k.level && !k.spiel).sort((a, b) => (b.id === d.wunsch?.id) - (a.id === d.wunsch?.id) || Boolean(b.angebot) - Boolean(a.angebot) || Boolean(a.raum_fehlt) - Boolean(b.raum_fehlt))
          .map((k) => ({ item: k.id, symbol: k.symbol, titel: (d.wunsch?.id === k.id ? "💭 " : "") + (k.angebot ? `🏷️ ${k.name}` : k.name), preis: k.preis, gesperrt: k.raum_fehlt || "",
                         zeile: (d.wunsch?.id === k.id ? "Franzis Wunsch! · " : "") + (k.angebot ? `Angebot der Woche – statt ${k.statt} 💎 · ` : "") + ART_NAME[k.art] + (k.info ? ` · ${k.info}` : (k.nur_in || []).length ? ` · für ${k.nur_in.map((r) => RAUM_NAME[r] || r).join(" und ")}` : ""),   /* 8.0.44: was es kann */
                         rechts: k.raum_fehlt ? `🔒 ${k.preis} 💎` : `${k.preis} 💎` })),
        /* 6.9.37: Level-Belohnungen stehen am Ende, nicht käuflich (bis Level 4 Gegenstände, danach Räume) */
        ...d.katalog.filter((k) => !k.hat && k.level).sort((a, b) => a.level - b.level)
          .map((k) => ({ stufe: k.level, vorschauId: k.id, symbol: k.symbol, titel: k.name, zeile: `${ART_NAME[k.art]} · Belohnung`,
                         tage: Math.max(0, (k.tage || 0) - (d.sammeltage || 0)),
                         rechts: `🔒 Level ${k.level}` + ((k.tage || 0) > (d.sammeltage || 0) ? ` · noch ${(k.tage || 0) - (d.sammeltage || 0)} Tage` : "") })),
        /* 9.2: Mitbringsel gibt es nur in den großen Spielen - hier steht, wo */
        ...d.katalog.filter((k) => !k.hat && k.spiel).map((k) => ({ fund: k.spiel, vorschauId: k.id, symbol: k.symbol, titel: k.name, zeile: `${ART_NAME[k.art]} · Mitbringsel`, rechts: `🎁 ${k.spiel}` }))];
      if (art() === "schrank") {
        const hat = (a) => d.katalog.filter((k) => k.art === a && k.hat);
        const steht = (id) => Array.isArray((d.zimmer || {})[id]);
        return [
          ...hat("raum").map((k) => ({ raum: k.id, symbol: k.symbol, titel: k.name, rechts: d.raum === k.id ? "✔ hier" : "hingehen" })),
          ...hat("kleidung").map((k) => ({ kleid: k.id, symbol: k.symbol, titel: k.name, rechts: d.angezogen.includes(k.id) ? "✔ an" : "anziehen" })),
          ...[...hat("moebel"), ...hat("spielzeug")].map((k) => ({ ding: k.id, symbol: k.symbol, titel: k.name,
                                                                    rechts: steht(k.id) ? "✔ verschieben" :
                                                                      (k.nur_in || []).length && !k.nur_in.includes(d.raum) ? `nur ${RAUM_NAME[k.nur_in[0]] || ""}` : "hinstellen" })),
          /* 8.0.94: alles im Zimmer auf einmal zurück in den Schrank (am Ende der Liste) */
          ...(Object.keys(d.zimmer || {}).length ? [{ aufraeumen: true, symbol: "🧹", titel: "Zimmer aufräumen", rechts: "alles in den Schrank" }] : [])];
      }
      const album = (d.postkarten || []).length ? [{ album: true, symbol: "📮", titel: `Postkarten-Album (${d.postkarten.length})`, zeile: "OK = ansehen" }] : [];
      /* 8.0.109: Steckbrief - was das Kind schon über Franzi weiß (Unbekanntes bleibt „???“, sie verrät es nach und nach) */
      const sb = d.steckbrief || {};
      const steck = [
        { symbol: "🪪", titel: "Steckbrief: " + [sb.essen ? `mag ${sb.essen[1]} ${sb.essen[0]}` : "Lieblingsessen ???",
                                               sb.nicht ? `mag keine ${sb.nicht[1]} ${sb.nicht[0]}` : "mag nicht ???"].join(" · "),
          zeile: [sb.farbe ? `Lieblingsfarbe ${sb.farbe}` : "Lieblingsfarbe ???", sb.spiel ? `Lieblingsspiel ${sb.spiel}` : "Lieblingsspiel ???"].join(" · ") }];
      const sammel = [{ sammelalbum: true, symbol: "📒", titel: `Sammelalbum (${d.album?.verschieden || 0} von ${d.album?.gesamt || 0})`, zeile: "OK = ansehen" }];   /* 8.0.111 */
      return [...steck, ...sammel, ...album, ...d.tagebuch.map((t) => ({ symbol: { fund: "📒", freund: "💖", vorliebe: "💛", trick: "🎪", krank: "🤒", gesund: "💪", hallo: "👋", reise: "🧳", wieder: "🎨", spiel: "🎮", neu: "🎁", angebot: "💎", ereignis: "✨", geschenk: "🎁", wunsch: "💭", geschichte: "📖", rekord: "🏆", zaehne: "🪥" }[t.art] || "📔",
                                       titel: t.text, zeile: t.zeit.slice(8, 10) + "." + t.zeit.slice(5, 7) + ". " + t.zeit.slice(11, 16) }))];
    }

    /* ---------------------------------------------------------------- 6.9.49: Postkarten (Vorderseite, OK dreht) */
    const datumText = (iso) => { const [j, m, t] = String(iso || "").split("-"); return t ? `${+t}.${+m}.${j}` : ""; };
    function postkarteKnoten(k, hinten) {
      const vorn = el("div", { class: "pk-seite pk-vorn" }, el("img", { src: `/bilder/postkarten/${k.karte}.jpg`, alt: "" }));
      const stempel = el("div", { class: "pk-stempel" }, el("b", { text: (k.gruss_aus || "").replace(/^(aus|vom) (dem |den )?/, "") }), el("small", { text: datumText(k.datum) }));
      const rueck = el("div", { class: "pk-seite pk-hinten" }, el("img", { class: "pk-papier", src: "/bilder/postkarten/rueckseite.png", alt: "" }),
        el("div", { class: "pk-text" }, el("p", { class: "pk-anrede", text: z.d?.kind ? `Hallo ${z.d.kind}!` : "Hallo du!" }),
          el("p", { text: k.text || "" }), el("p", { class: "pk-gruss", text: `Viele Grüße ${k.gruss_aus || ""}!` }), el("p", { class: "pk-name", text: "Deine Franzi 💛" })),
        el("img", { class: "pk-marke", src: `/bilder/postkarten/marke-${k.marke || 1}.png`, alt: "" }), stempel,
        el("div", { class: "pk-an" }, el("span", { text: "An" }), el("b", { text: z.d?.kind || "mein liebstes Kind" }), el("span", { text: "Franzis Zimmer" })));
      return el("div", { class: "pk-karte" + (hinten ? " gedreht" : "") }, el("div", { class: "pk-innen" }, vorn, rueck));
    }
    function zeigeKarte() {
      const k = z.karte;
      if (!k) { inhalt.querySelector(".pk-ansicht")?.remove(); return; }
      const karte = k.liste[k.i];
      const hilfe = k.abenteuer ? (k.hinten ? "OK: Franzi kommt heim" : "OK: Karte umdrehen") :
        `OK umdrehen · ← → blättern (${k.i + 1} von ${k.liste.length}) · STOP zurück`;
      const alt = inhalt.querySelector(".pk-ansicht");
      const neu = el("div", { class: "pk-ansicht" }, postkarteKnoten(karte, k.hinten), el("div", { class: "pk-hilfe", text: hilfe }));
      if (alt) alt.replaceWith(neu); else inhalt.append(neu);
    }
    /* 8.0.111: Sammelalbum - alle Fundstücke als Raster (STOP oder OK schließt) */
    function zeigeSammelalbum() {
      const a = z.d?.album || { funde: [], verschieden: 0, gesamt: 0 };
      inhalt.querySelector(".sa-ansicht")?.remove();
      if (!z.sammel) return;
      inhalt.append(el("div", { class: "sa-ansicht" }, el("div", { class: "sa-blatt" },
        el("h3", { text: `📒 Mein Sammelalbum – ${a.verschieden} von ${a.gesamt}` }),
        a.funde.length ? el("div", { class: "sa-raster" }, ...a.funde.map((f) => el("div", { class: "sa-fund" }, bild(f.symbol),
          el("span", { text: f.name + (f.anzahl > 1 ? ` ×${f.anzahl}` : "") }))))
          : el("p", { text: "Noch leer. Franzi bringt dir Sachen mit, wenn ihr beste Freunde seid – und es gibt Überraschungen für erfüllte Bitten und im Advent." }),
        el("p", { class: "pk-hilfe", text: "OK oder STOP: zurück" }))));
    }
    /* 8.0.37: Geschichte des Tages - Karte über dem Zimmer. 8.1: öffnet sich nicht mehr von selbst, sondern über den ersten
       Eintrag im Zimmer („📖 Franzis Geschichte von heute“); ← → wählt die Antwort, OK antwortet, STOP = später */
    const geschichteOffen = () => z.geschichteAuf && z.d?.geschichte && !z.karte && !z.spiel && !z.einrichten && !z.anfassen;
    function zeigeGeschichte() {
      const alt = inhalt.querySelector(".fg-ansicht");
      if (!geschichteOffen()) { alt?.remove(); return; }
      const g = z.d.geschichte;
      const neu = el("div", { class: "fg-ansicht" }, el("div", { class: "fg-karte" },
        el("div", { class: "fg-titel", text: "📖 Franzis Geschichte von heute" }), el("p", { class: "fg-text", text: g.text }),
        el("div", { class: "fg-wahl" }, el("div", { class: "fg-knopf ja" + (z.gw === 0 ? " gewaehlt" : "") }, el("span", { text: g.ja })),
          el("div", { class: "fg-knopf nein" + (z.gw === 1 ? " gewaehlt" : "") }, el("span", { text: g.nein }))),
        el("p", { class: "fg-hilfe", text: "← → wählen · OK antworten · STOP später" })));
      if (alt) alt.replaceWith(neu); else inhalt.append(neu);
    }
    function geschichteTaste(t) {
      if (t === "ArrowLeft" || t === "ArrowRight") { z.gw = 1 - z.gw; zeigeGeschichte(); ton("bewegen"); return true; }
      if (t === "Escape" || t === "Backspace") { z.geschichteAuf = false; zeigeGeschichte(); zeige(); return true; }   /* später */
      if (t !== "Enter" && t !== " ") return true;
      if (performance.now() < offenAb) return true;
      const ja = z.gw === 0;
      z.geschichteAuf = false; z.d.geschichte = null; zeigeGeschichte();
      sende("/api/franzi/tun", { aktion: "geschichte", ja }, () => {
        const r = z.d.reaktion;
        if (r) { z.satz = r.text; z.jubelGesicht = r.gesicht; z.jubel = Date.now() + 5000; ereignis("franzi", "ok"); }
        zeige();
      });
      return true;
    }
    function karteOeffnen(liste, i = 0, abenteuer = false) { z.karte = { liste, i, hinten: false, abenteuer }; zeigeKarte(); ton("ok"); }
    function karteTaste(t) {
      const k = z.karte;
      if (t === "Enter" || t === " ") {
        if (!k.hinten) {
          k.hinten = true;
          const knoten = inhalt.querySelector(".pk-karte");
          if (knoten) { knoten.classList.add("gedreht"); inhalt.querySelector(".pk-hilfe").textContent = k.abenteuer ? "OK: Franzi kommt heim" : inhalt.querySelector(".pk-hilfe").textContent; }
          ton("bewegen");
        } else if (k.abenteuer) { z.karte = null; zeigeKarte(); lade(true); ton("sieg"); }
        else { k.hinten = false; zeigeKarte(); ton("bewegen"); }
        return true;
      }
      if (!k.abenteuer && (t === "ArrowLeft" || t === "ArrowRight")) {
        k.i = (k.i + (t === "ArrowLeft" ? k.liste.length - 1 : 1)) % k.liste.length; k.hinten = false; zeigeKarte(); ton("bewegen"); return true;
      }
      if (t === "Escape" || t === "Backspace") { if (k.abenteuer) return true; z.karte = null; zeigeKarte(); ton("bewegen"); return true; }
      return true;
    }

    /* ---------------------------------------------------------------- Zeichnen */
    let szeneSpeicher = {};
    /* 6.9.56: Vorschau im Shop - was gewählt ist, erscheint im Zimmer (Kleidung an Franzi, Möbel im Raum, ein neuer Raum
       als Ansicht), dazu ein Kasten, was es kann. Erst sehen, dann kaufen. */
    function shopVorschau(d) {
      if (art() !== "shop" || z.einrichten || z.jubel > Date.now()) return null;   /* nach dem Kauf erst Franzis Danke */
      const x = eintraege()[z.wahl];
      const id = x?.item || x?.vorschauId;
      return id ? d.katalog.find((k) => k.id === id) || null : null;
    }
    function vorschauText(k) {
      const extra = BESCHREIBUNG[k.id] || { raum: "Ein neuer Raum zum Einrichten.", kleidung: "Franzi kann es anziehen.",
        spiel: "Ein Minispiel, das du mit Franzi spielen kannst.", moebel: "Kannst du im Zimmer aufstellen.", spielzeug: "Kannst du im Zimmer aufstellen." }[k.art] || "";
      const wo = (k.nur_in || []).length ? ` Passt in: ${k.nur_in.map((r) => RAUM_NAME[r] || r).join(" und ")}.` : "";
      const preis = k.spiel ? `Mitbringsel aus dem Spiel „${k.spiel}“` : k.level ? `Belohnung für Level ${k.level}` : `${k.preis} 💎`;
      return `👀 ${k.name} – ${extra}${wo} (${preis})`;
    }
    function zimmerBild(d) {
      const vorschau = shopVorschau(d);
      const raumId = vorschau?.art === "raum" ? vorschau.id : d.raum;
      const schule = d.schule?.jetzt;                                               /* 8.0.234 */
      const stimmung = d.abenteuer || schule ? "unterwegs" : d.stimmung;
      const schlaeft = d.schlaeft && !vorschau && !(z.jubel > Date.now());          /* 8.0.108: schläft sichtbar (im Bett) */
      const gesicht = z.jubel > Date.now() ? (z.jubelGesicht || "jubel") : vorschau ? "froh" : schlaeft ? "schlaf" : GESICHT[stimmung] || "froh";
      const raum = el("div", { class: "fz-raum" + (vorschau ? " fz-mit-vorschau" : ""), "data-raum": raumId, "data-nacht": d.nacht ? "1" : "0",
                               "data-schlaf": schlaeft ? "1" : "0" });
      /* 6.9.15: gezeichnete Szene (einmal je Raum/Tageszeit/Wetter erzeugt, dann aus dem Zwischenspeicher) */
      const schluessel = `${raumId}|${d.nacht}|${d.wetter}`;
      if (szeneSpeicher.schluessel !== schluessel) szeneSpeicher = { schluessel, svg: raumSzene(raumId, { nacht: d.nacht, wetter: d.wetter }) };
      const hinten = el("div", { class: "fz-szene-box" });
      hinten.innerHTML = szeneSpeicher.svg;                    /* fester Inhalt aus franzi-raum.js */
      raum.append(hinten);
      const gezeichnet = (s_) => ZEICHNUNG[s_] ? el("img", { class: "fz-deko-png", src: `/bilder/dinge/${ZEICHNUNG[s_]}.png`, alt: "" }) : bild(s_);
      for (const [symbol, lage] of RAUM_DEKO[raumId] || []) raum.append(el("div", { class: "fz-deko " + lage }, gezeichnet(symbol)));
      /* 8.0.111: Feste und Jahreszeit schmücken das Zimmer (Advent, Weihnachten, Ostern, Halloween …) */
      if (d.fest?.deko) raum.append(el("div", { class: "fz-fest", title: d.fest.name }, ...d.fest.deko.map((s_, i) => el("span", { class: "f" + i }, gezeichnet(s_)))));
      /* 6.9.54: Gegenstände frei im Raum - [x, y, Reihenfolge]; zuletzt gestellt liegt vorne (Teddy aufs Bett).
         Alles steht hinter Franzi (8.0.1). Beim Einrichten folgt eins den Pfeilen. */
      dingNacht = Boolean(d.nacht); dingWachstum = d.wachstum || {}; dingPoster = d.poster || "";
      const lagen = vorschau?.art === "raum" ? [] : Object.entries(d.zimmer || {}).filter(([, v]) => Array.isArray(v));
      if (vorschau && (vorschau.art === "moebel" || vorschau.art === "spielzeug") && !lagen.some(([id]) => id === vorschau.id)) {
        const [art_] = DING[vorschau.id] || ["klein"];
        lagen.push([vorschau.id, art_ === "wand" ? [62, 55, 1e9] : art_ === "gross" ? [74, 14, 1e9] : [72, 4, 1e9]]);
      }
      if (z.einrichten && !lagen.some(([id]) => id === z.einrichten.id)) lagen.push([z.einrichten.id, [z.einrichten.x, z.einrichten.y, 1e9]]);
      lagen.sort((a, b) => a[1][2] - b[1][2]).forEach(([id, [x0, y0]], rang) => {
        const k = d.katalog.find((x) => x.id === id);
        if (!k) return;
        const einrichten_ = z.einrichten?.id === id;
        const aktiv = einrichten_ || vorschau?.id === id || z.anfassen?.id === id;   /* leuchtet: Einrichten, Vorschau, Anfassen */
        const [x, y] = einrichten_ ? [z.einrichten.x, z.einrichten.y] : [x0, y0];
        const hoehe = (DING[id] || ["klein", 11])[1];
        /* 8.0.1: gesetzte Gegenstände stehen immer HINTER Franzi (Franzi: z-index 10); untereinander zählt die
           Reihenfolge (zuletzt gestellt vorne, Teddy aufs Bett). Nur beim Einrichten liegt das bewegte Ding vorne. */
        const ebene = 1 + Math.min(rang, 8) + (einrichten_ ? 30 : 0);
        const png = hatDingBild(id);
        const offen = id === "moebel-spielkiste" && z.effekt?.id === id;           /* 6.9.63: Kiste geht beim Anfassen auf */
        const bettSchlaf = id === "moebel-bett" && png && schlaeft;                  /* 8.0.116: gezeichnet - Franzi schläft im Bett */
        const inhalt_ = bettSchlaf ? el("img", { class: "fz-ding-png", src: "/bilder/dinge/moebel-bett-schlaf.png", alt: "" }) : offen && png ? el("img", { class: "fz-ding-png", src: "/bilder/dinge/moebel-spielkiste-offen.png", alt: "" }) : dingBild(k);
        const fische = id === "moebel-aquarium" && png ? el("div", { class: "fz-fische" + (z.effekt?.id === id ? " schnell" : "") },
          ...["blau", "orange", "gruen"].map((f) => el("img", { class: "fz-fisch " + f, src: `/bilder/dinge/fisch-${f}.png`, alt: "" }))) : null;
        raum.append(el("div", { class: "fz-ding" + (id === "moebel-aquarium" && !png ? " fz-aquarium" : "") + (aktiv ? " fz-einrichten" : "") +
                                (z.effekt?.id === id ? " fz-effekt" : ""), "data-ding": id,
                                style: `font-size:${hoehe}cqh;left:${x}%;bottom:${y}%;z-index:${ebene}` }, inhalt_, fische));
      });
      if (d.ereignis?.symbol) raum.append(el("div", { class: "fz-ereignis" }, bild(d.ereignis.symbol)));
      /* 8.0.36: Franzis Wunsch als kleine Denkblase (steht still, keine Animation) */
      if (d.wunsch && !ohneDia()) raum.append(el("div", { class: "fz-wunsch", title: `Franzi wünscht sich: ${d.wunsch.name}` }, el("span", { text: "💭" }), bild(d.wunsch.symbol)));
      if (schule) raum.append(el("div", { class: "fz-postkarte fz-schulkarte" }, el("div", { class: "fz-schul-symbol", text: "🎒" }),
                                el("div", { text: `Franzi ist in der Schule: ${d.schule.symbol} ${d.schule.fach}` }), el("div", { text: `Um ${d.schule.bis} Uhr ist sie wieder da.` })));
      else if (d.abenteuer) raum.append(el("div", { class: "fz-postkarte" }, d.abenteuer.postkarte ? el("img", { src: `/bilder/postkarten/${d.abenteuer.postkarte.karte}.jpg`, alt: "" }) : bild("🧳"),
                                      el("div", { text: `Postkarte ${d.abenteuer.ort}` })));
      else {
        /* 6.9.5: Wetter zieht Franzi an - nur, was das Kind nicht selbst gewählt hat */
        const sachen = kleidungZuSachen(vorschau?.art === "kleidung" ? [...d.angezogen, vorschau.id] : d.angezogen);
        if (d.wetter === "kalt" || d.wetter === "schnee") sachen.extra = sachen.extra || "schal";
        if (d.wetter === "sonne" && !d.nacht) sachen.brille = sachen.brille || "sonne";
        if (z.tanz?.spieler && !z.tanz.spieler.audio.paused) {
          /* 6.9.50: Franzi tanzt - drei Haltungen, je Schlag die nächste; dazu Discolicht */
          raum.append(el("div", { class: "fz-disco" }));
          /* 6.9.60: Discokugel im Raum wirft Lichtpunkte, die sich drehen */
          const kugel = lagen.find(([id]) => id === "moebel-discokugel");
          if (kugel) raum.append(el("div", { class: "fz-kugellicht", style: `left:${kugel[1][0]}%;bottom:${kugel[1][1] + 12}%` }));
          /* 6.9.60: Hat Franzi eine Gitarre, spielt sie mit (Anschlag und Greifhand animiert) */
          const mitGitarre = d.besitz.includes("spielzeug-gitarre") ? { ...sachen, gitarre: true } : sachen;
          raum.append(el("div", { class: "fz-franzi fz-tanzt " + (z.tanz.bewegung || "huepf") },
            ...["jubel", "frech", "verliebt"].map((g, i) => el("div", { class: "fz-tanz-haltung" + (i === (z.tanz.haltung || 0) ? " an" : "") }, franzi(g, "fz-figur", mitGitarre)))));
        } else {
          /* 8.0.108: schlafend liegt sie im Bett (wenn eins im Raum steht), sonst auf ihrem Kissen am Boden */
          const bett = schlaeft && lagen.find(([id]) => id === "moebel-bett");
          const lage = bett ? `left:${bett[1][0] + 6}%;bottom:${bett[1][1] + 9}%;transform:translateX(-50%) rotate(-78deg) scale(.82)` : "";
          /* 8.0.111: einen gelernten Trick zeigt sie beim Hereinkommen einmal von selbst (nur die ersten Sekunden) */
          if (!z.trickZeit) z.trickZeit = Date.now();
          const trick = !schlaeft && !d.krank && d.tricks?.zeigen && Date.now() - z.trickZeit < 4000 ? d.tricks.zeigen : null;
          const zeichen_ = schlaeft ? [] : [...(d.krank ? ["krank-" + d.krank] : []), ...(d.zeichen || [])];
          const akt = z.akt && z.akt.bis > Date.now() && !schlaeft ? z.akt.art : null;          /* 8.0.112 */
          raum.append(el("div", { class: "fz-franzi" + (schlaeft ? " fz-schlaeft" + (bett ? " fz-im-bett" + (hatDingBild("moebel-bett") ? " fz-bett-bild" : "") : "") : "") + (trick ? " fz-trick-" + trick : "") + (akt ? " fz-akt-" + akt : "") +
                                  zeichen_.map((x) => " fz-z-" + x).join(""), style: lage },
            franzi(akt === "ball" ? "jubel" : akt === "streicheln" ? "verliebt" : gesicht, "fz-figur",
              { ...(schlaeft ? { groesse: sachen.groesse, farbe: sachen.farbe } : sachen), haltung: HALTUNG_AKT[akt] || (d.krank === "bauchweh" ? "bauch" : "") }),
            ...zeichenKnoten(zeichen_),
            akt ? el("div", { class: "fz-akt-teile" }, ...({ fuettern: ["🍎", "😋", "🍌"], waschen: ["🫧", "🫧", "🫧"], streicheln: ["💛", "💗", "💛"],
                                                          ball: ["⚽"], zaehne: ["✨"], advent: ["🎄", "✨"] }[akt] || []).map((e, i) => el("span", { class: "t" + i }, bild(e)))) : null,
            trick ? el("div", { class: "fz-trick-symbol" }, bild((d.tricks.gelernt.find((t) => t.id === trick) || {}).symbol || "✨")) : null,
            d.wetter === "regen" && !schlaeft ? el("div", { class: "fz-schirm" }, bild("☂️")) : null));
          if (schlaeft) raum.append(el("div", { class: "fz-zzz", style: bett ? `left:${bett[1][0] + 14}%;bottom:${bett[1][1] + 30}%` : "" },
            ...["z", "z", "Z"].map((t, i) => el("span", { text: t, style: `animation-delay:${i * 0.9}s` }))));
        }
      }
      raum.append(vorschau ? el("div", { class: "fz-blase fz-vorschau-text", text: vorschauText(vorschau) })
                           : el("div", { class: "fz-blase", text: z.satz || d.satz }));
      return raum;
    }
    const HALTUNG_AKT = { fuettern: "essen", waschen: "rubbeln", ball: "schuss", zaehne: "putzen" };        /* 9.1: nur gewachsen sichtbar */
    /* 8.0.108: Bedürfnisse sieht man Franzi an - kurze Zeichen (einmal animiert, dann still) */
    function zeichenKnoten(liste) {
      const k = [];
      if (liste.includes("krank-schnupfen")) k.push(el("div", { class: "fz-zeichen fz-krank" }, bild("🤧"), el("span", { text: "Hatschi!" })));
      if (liste.includes("krank-bauchweh")) k.push(el("div", { class: "fz-zeichen fz-krank" }, bild("🤢"), el("span", { text: "Aua …" })));
      if (liste.includes("hunger")) k.push(el("div", { class: "fz-zeichen fz-knurr" }, el("span", { text: "grrr…" }), bild("🍽️")));
      if (liste.includes("schmutz")) k.push(el("div", { class: "fz-flecken" }, ...[0, 1, 2, 3].map((i) => el("i", { class: "f" + i }))));
      if (liste.includes("muede")) k.push(el("div", { class: "fz-zeichen fz-gaehn" }, el("span", { text: "*gähn*" })));
      if (liste.includes("unruhig")) k.push(el("div", { class: "fz-zeichen fz-wirr" }, el("span", { text: "〰️" })));
      if (liste.includes("herzen")) k.push(el("div", { class: "fz-herzen" }, ...[0, 1, 2].map((i) => el("span", { class: "h" + i }, bild("💛")))));
      return k;
    }
    function werteLeiste(d) {
      /* 8.1: ruhiger - die fünf Werte als eine kompakte Zeile (Symbol + kurzer Balken), Name nur bei niedrigem Wert */
      return el("div", { class: "fz-werte kompakt" }, el("div", { class: "fz-werte-zeile" }, ...WERTE.map(([k, s, t]) =>
        el("div", { class: "fz-wert" + (d.werte[k] < 25 ? " niedrig" : ""), title: t }, bild(s),
          el("span", { class: "fz-balken" }, el("span", { style: `width:${d.werte[k]}%` })),
          d.werte[k] < 25 ? el("span", { class: "fz-wert-name", text: t }) : null))),
        d.typ ? el("div", { class: "fz-typ", text: `✨ ${d.typ}` }) : null,
        /* 8.0.111: Freundschaft und die Bitte der Woche */
        d.freundschaft ? el("div", { class: "fz-ziel" }, el("span", { text: `${d.freundschaft.symbol} ${d.freundschaft.name}` }),
          d.freundschaft.naechste ? el("span", { class: "leise", text: `→ ${d.freundschaft.naechste.name}` + (d.freundschaft.naechste.fehlt_tage ? ` (noch ${d.freundschaft.naechste.fehlt_tage} Tage)` : "") }) : null) : null,
        d.bitte ? el("div", { class: "fz-ziel" + (d.bitte.fertig ? " fertig" : "") }, el("span", { text: `${d.bitte.symbol} ${d.bitte.text}` }),
          el("span", { class: "leise", text: d.bitte.fertig ? "✔ geschafft" : `${d.bitte.stand}/${d.bitte.noetig}` })) : null);
    }
    function zeige() {
      if (z.spiel) return;
      const d = z.d;
      if (z.fehler) { inhalt.replaceChildren(hinweisZeile(z.fehler, "😴")); return; }
      if (!d) { inhalt.replaceChildren(hinweisZeile("Franzi kommt …")); return; }
      punkte.textContent = ohneDia() ? "" : `💎 ${d.sterne}`;
      const e = eintraege();
      z.wahl = Math.min(z.wahl, Math.max(0, e.length - 1));
      const leer = { spielen: ohneDia() ? "Noch keine Spiele." : "Noch keine Spiele – im Shop gibt es Memory, Franzi hüpft und die Stimm-Spiele.", shop: "Du hast schon alles! 🎉", schrank: "Noch nichts im Schrank.", tagebuch: "Noch keine Einträge." }[art()];
      const rechts = z.einrichten ? el("div", { class: "fz-seite fz-einrichten-hilfe" },
        el("h3", { text: "🏠 Einrichten" }),
        z.einrichten.menue ? liste([{ symbol: "✔️", titel: "Hier hinstellen" }, { symbol: "🧹", titel: "Wegräumen" }, { symbol: "↔️", titel: "Weiter verschieben" }],
                                   z.einrichten.menue.wahl, { sichtbar: 3 })
          : el("div", { class: "fz-tasten-hilfe" }, el("p", { text: "← ↑ → ↓  verschieben" }), el("p", { text: "OK  fertig oder wegräumen" }),
               el("p", { text: "STOP  abbrechen" }), el("p", { class: "leise", text: "Tipp: Was du zuletzt hinstellst, liegt vorne – so kann der Teddy auf dem Bett sitzen." })))
      : el("div", { class: "fz-seite" },
        art() === "zimmer" ? werteLeiste(d) : null,
        liste(e.map((x, i) => (z.kaufen === i ? { ...x, rechts: "Nochmal OK = kaufen" } : x)), z.wahl,
              { sichtbar: art() === "zimmer" ? 5 : 7, leer, markieren: art() !== "tagebuch" }));
      inhalt.replaceChildren(el("div", { class: "fz-wurzel" }, reiter(reiterDa().map((r) => r[1]), z.reiter), el("div", { class: "fz-haupt" }, zimmerBild(d), rechts)));
      if (z.karte) zeigeKarte();                          /* 6.9.49: offene Postkarte bleibt beim Neuzeichnen */
      if (z.sammel) zeigeSammelalbum();                   /* 8.0.111 */
      zeigeGeschichte();                                  /* 8.0.37 */
    }

    /* ---------------------------------------------------------------- 6.9.54: Einrichten (frei platzieren) */
    const SCHRITT = 2;
    function einrichtenTaste(t) {
      const e = z.einrichten;
      if (e.menue) {                                     /* kleines Menü nach OK: Fertig · Wegräumen · Weiter schieben */
        if (t === "ArrowUp" || t === "ArrowDown") { e.menue.wahl = (e.menue.wahl + (t === "ArrowUp" ? 2 : 1)) % 3; ton("bewegen"); zeige(); return true; }
        if (t === "Enter" || t === " ") {
          const was = e.menue.wahl;
          if (was === 2) { e.menue = null; ton("bewegen"); zeige(); return true; }
          z.einrichten = null;
          if (was === 0) sende("/api/franzi/tun", { aktion: "setzen", item: e.id, x: e.x, y: e.y }, () => { ton("ok"); z.satz = "Schön so!"; });
          else sende("/api/franzi/tun", { aktion: "wegraeumen", item: e.id }, () => { ton("bewegen"); z.satz = "Aufgeräumt!"; });
          return true;
        }
        if (t === "Escape" || t === "Backspace") { e.menue = null; zeige(); return true; }
        return true;
      }
      const d_ = { ArrowLeft: [-SCHRITT, 0], ArrowRight: [SCHRITT, 0], ArrowUp: [0, SCHRITT], ArrowDown: [0, -SCHRITT] }[t];
      if (d_) {
        e.x = Math.max(3, Math.min(97, e.x + d_[0])); e.y = Math.max(0, Math.min(80, e.y + d_[1]));
        const knoten = inhalt.querySelector(`.fz-ding[data-ding="${e.id}"]`);
        if (knoten) { knoten.style.left = e.x + "%"; knoten.style.bottom = e.y + "%"; }      /* ohne Neuzeichnen - flüssig */
        return true;
      }
      if (t === "Enter" || t === " ") { e.menue = { wahl: 0 }; ton("ok"); zeige(); return true; }
      if (t === "Escape" || t === "Backspace") { z.einrichten = null; z.satz = ""; ton("bewegen"); zeige(); return true; }
      return true;
    }

    /* ---------------------------------------------------------------- 6.9.63: Zimmer zum Anfassen */
    /* Was ein Gegenstand beim Anfassen tut: Spiel/Seite, Pflege, Musik - oder eine kleine Überraschung */
    const DING_PFLEGE = { "moebel-napf": "fuettern", "moebel-bett": "schlafen", "moebel-kissen": "schlafen", "moebel-obstkorb": "fuettern", "moebel-regenbogenkorb": "fuettern", "moebel-esstisch": "fuettern",
                          "spielzeug-kuchen": "fuettern", "moebel-badeente": "waschen", "spielzeug-ball": "ball", "spielzeug-teddy": "streicheln",
                          "spielzeug-hase": "streicheln", "spielzeug-fuchs": "streicheln" };
    const DING_MUSIK = new Set(["spielzeug-musikbox", "moebel-verstaerker", "moebel-discokugel"]);
    const DING_SATZ = { "moebel-aquarium": "Schau mal, wie die Fische flitzen! 🐠", "moebel-spielkiste": "Oh, so viele Spielsachen!",
                        "moebel-pflanze": "Ich gieße sie – plitsch!", "moebel-blumenbeet": "Hmm, die duften!", "moebel-hochbeet": "Bald gibt's Karotten! 🥕",
                        "spielzeug-zug": "Tschu-tschuuu! 🚂", "spielzeug-kreisel": "Wiiiie er sich dreht!", "spielzeug-buch": "Lies du mir was vor?",
                        "moebel-gartenzwerg": "Psst, der passt auf den Garten auf.", "moebel-stehlampe": "Klick – Licht an!", "moebel-nachttisch": "Klick!",
                        "spielzeug-drachen": "Wenn's windig ist, lassen wir ihn steigen!", "spielzeug-rakete": "3 … 2 … 1 … Start! 🚀",
                        "spielzeug-ballon": "Nicht loslassen!", "moebel-girlande": "Party-Stimmung! 🎉", "spielzeug-planschbecken": "Platsch!",
                        "spielzeug-sandkasten": "Wir bauen eine Sandburg!", "spielzeug-schaukelpferd": "Hü-hott!", "spielzeug-zelt": "Hier ist mein Versteck!",
                        "spielzeug-rutsche": "Wiiiieh!", "spielzeug-schaukel": "Höher, höher!",
                        "spielzeug-geschenk": "Oh, eine Überraschung – das ist ja … Liebe! 💛", "moebel-tvbild": "Das bin ja ich! 📺", ...DING_SATZ_NEU };
    function zimmerDinge() {
      const d = z.d;
      if (!d || art() !== "zimmer") return [];
      return Object.entries(d.zimmer || {}).filter(([, v]) => Array.isArray(v)).sort((a, b) => a[1][0] - b[1][0]).map(([id]) => id);
    }
    function anfassenTaste(t) {
      const l = zimmerDinge(), a = z.anfassen;
      if (!l.length) { z.anfassen = null; zeige(); return true; }
      if (t === "ArrowLeft" || t === "ArrowRight" || t === "ArrowUp" || t === "ArrowDown") {
        a.i = (l.indexOf(a.id) + (t === "ArrowLeft" || t === "ArrowUp" ? l.length - 1 : 1)) % l.length;
        a.id = l[a.i];
        const k = z.d.katalog.find((x) => x.id === a.id);
        z.satz = k ? `${k.symbol} ${k.name}` : ""; ton("bewegen"); zeige(); return true;
      }
      if (t === "Enter" || t === " ") { dingAnfassen(a.id); return true; }
      if (t === "Escape" || t === "Backspace") { z.anfassen = null; z.satz = ""; ton("bewegen"); zeige(); return true; }
      return true;
    }
    function dingAnfassen(id) {
      const spiel = DING_AKTIONEN.find((x) => x.ding === id);
      if (spiel) { z.anfassen = null; starteSpiel(spiel.spiel); return; }
      if (DING_MUSIK.has(id) && z.d.musikbox) { z.anfassen = null; tanzAktion({ id: "musik" }); return; }
      if (id === "spielzeug-liederbox" && z.d.liederbox) { z.anfassen = null; tanzAktion({ tanz: "liederbox" }); return; }   /* 8.0.119 */
      if (id === "moebel-zahnputzbecher" || (id === "moebel-arztkoffer" && z.d.krank)) { z.anfassen = null; starteMini(id === "moebel-arztkoffer" ? "doktor" : "zaehne"); return; }      /* 9.2 */
      const pflege = DING_PFLEGE[id];
      if (pflege === "waschen") { z.anfassen = null; starteWaschen(); return; }   /* 8.0.15: Badeente startet das Waschen-Spiel */
      if (pflege) { pflegen(pflege); return; }
      z.effekt = { id, bis: Date.now() + 4000 };
      z.satz = DING_SATZ[id] || "Das mag ich! 💛";
      z.jubelGesicht = "jubel"; z.jubel = Date.now() + 2500;
      ereignis("franzi", "ok"); zeige();
      const app = DING_APP[id];                                   /* 9.2: erst freut sie sich kurz, dann geht die passende App auf */
      const tv = window.FernsehFranzi?.zustand, auf = app === "retro" ? tv?.retro?.anzahl > 0 && (() => api.oeffneOrdner?.("retro")) : app && (tv?.alle || []).some((x) => x.id === app) && (() => api.oeffneApp?.(app));
      if (auf) setTimeout(() => { if (z.effekt?.id === id && box.isConnected && !z.spiel) auf(); }, 1100);
      setTimeout(() => { if (z.effekt?.id === id && Date.now() >= z.effekt.bis) { z.effekt = null; zeige(); } }, 4100);
    }

    /* ---------------------------------------------------------------- 6.9.50: Musikbox und Tanzen */
    const quelle = musikQuelle(api, "archiv-musik");
    const BEWEGUNGEN = ["huepf", "wiege", "dreh", "seit"];
    function tanzSchlag() {
      const t = z.tanz;
      if (!t) return;
      t.schlaege = (t.schlaege || 0) + 1;
      t.haltung = ((t.haltung || 0) + 1) % 3;
      if (t.schlaege % 8 === 0) t.bewegung = BEWEGUNGEN[(t.schlaege / 8) % BEWEGUNGEN.length];
      const fz = inhalt.querySelector(".fz-tanzt");
      if (!fz) return;
      fz.querySelectorAll(".fz-tanz-haltung").forEach((h, i) => h.classList.toggle("an", i === t.haltung));
      BEWEGUNGEN.forEach((b) => fz.classList.toggle(b, b === (t.bewegung || "huepf")));
      fz.classList.remove("schlag"); void fz.offsetWidth; fz.classList.add("schlag");
      inhalt.querySelector(".fz-disco")?.style.setProperty("--disco", String((t.schlaege * 47) % 360));
    }
    function tanzStopp() {
      if (!z.tanz) return;
      z.tanz.takt?.(); z.tanz.spieler?.stopp();
      z.tanz = null;
    }
    async function tanzOrdner(pfad, stapel) {
      const d = await quelle.liste(pfad);
      const alben = [...d.ordner.map((o) => ({ pfad: o.pfad, name: o.name, ordner: true })),
                     ...(d.titel.length ? [{ pfad, name: pfad ? "Lieder hier" : "Einzelne Lieder", direkt: true }] : [])];
      if (!alben.length) { api.hinweis(pfad ? "Hier sind keine Lieder." : "Es ist noch keine Musik freigegeben."); return; }
      z.tanz = { ...(z.tanz || {}), alben, ort: pfad, stapel };
      z.wahl = 0; ton("ok"); zeige();
    }
    /* 8.0.119: Liederbox - Lieder aus dem Klang-Ordner „Timer- & Routine-Musik“; Unterordner = Kategorie */
    const routineQuelle = musikQuelle(api, "routine-lieder");
    /* 8.0.285: Band-Songs (Bass-Bühne) spielen über ihre eigene Adresse; Pfad „band:<url>“ */
    const liederQuelle = { ...routineQuelle, datei: (pfad) => (pfad.startsWith("band:") ? pfad.slice(5) : routineQuelle.datei(pfad)) };
    async function liederboxAuf() {
      const alle = await routineQuelle.titelTief("", 400, 1).catch(() => []);
      /* 8.0.285: Band-Songs kommen erst nach allen Routine-Liedern dazu, einer nach dem anderen (Server zählt band_frei) */
      const band = ((await api.hole("/api/band-songs").catch(() => null))?.songs || [])
        .map((b) => ({ name: b.titel, pfad: "band:" + b.url, album: "🤘 Band-Songs", albumPfad: "", merken: false }));
      const bandFrei = z.d.liederbox?.band_frei ?? 0;
      /* 8.0.130: selbst gebaute Lieder aus dem Lied-Bastler kommen als eigene Kategorie dazu (immer frei) */
      const gebaut = ((await api.hole("/api/lieder").catch(() => null))?.lieder || []).map((l) => ({ name: l.name, pfad: "lied:" + l.id, lied: l }));
      if (!alle.length && !gebaut.length) { api.hinweis("In der Liederbox sind noch keine Lieder."); return; }
      const frei = z.d.liederbox?.frei ?? alle.length;
      const box = gebaut.length ? [{ name: "🎹 Selbst gebaut", lieder: gebaut, gebaut: true }] : [];
      for (const t of alle.slice(0, frei)) {
        const name = t.albumPfad ? t.album : "Lieder";
        (box.find((k) => k.name === name) || box[box.push({ name, lieder: [] }) - 1]).lieder.push(t);
      }
      if (bandFrei > 0) box.push({ name: "🤘 Band-Songs", lieder: band.slice(0, bandFrei) });
      if (z.tanz?.spieler && !z.tanz.lieder) tanzStopp();          /* Musik aus dem Archiv aus, die Liederbox spielt */
      z.tanz = { ...(z.tanz || {}), box, gesperrt: Math.max(0, alle.length - frei) + Math.max(0, band.length - bandFrei), alben: null };
      z.wahl = 0; ton("ok"); zeige();
    }
    async function tanzAktion(x) {
      try {
        if (x.tanz === "liederbox") { await liederboxAuf(); return; }
        if (x.tanz === "gesperrt") { z.satz = "Hör weiter Lieder mit mir – dann wächst die Liederbox! 🎵"; ton("bewegen"); zeige(); return; }
        if (x.tanz === "box") {
          const k = z.tanz.box[x.nr];
          if (k.gebaut || z.tanz.gebaut) {                            /* 8.0.130: eigener Spieler für Lied-Bastler-Lieder */
            z.tanz.takt?.(); z.tanz.spieler?.stopp(); z.tanz.spieler = null; z.tanz.gebaut = false;
          }
          if (k.gebaut) {
            const { liedSpieler } = await import("./liedbastler.js");
            z.tanz.lieder = true; z.tanz.gebaut = true;
            z.tanz.spieler = liedSpieler(musikQuelle(api, "lied-samples"), tanzSchlag, () => {
              const t = z.tanz?.spieler?.aktuell();
              if (t) z.satz = `🎹 ${t.name} – selbst gebaut!`;
              zeige();
            });
            z.tanz.takt = null;
          }
          if (!z.tanz.spieler) {
            z.tanz.lieder = true;
            z.tanz.spieler = musikSpieler(api, liederQuelle, () => {
              const t = z.tanz?.spieler?.aktuell();
              if (t && z.tanz.gezaehlt !== t.pfad) { z.tanz.gezaehlt = t.pfad; sende("/api/franzi/tun", { aktion: "lied" }, () => {}); }   /* jedes Lied zählt einmal */
              if (t) z.satz = `🎵 ${t.name}`;
              zeige();
            });
            z.tanz.takt = taktFolgen(z.tanz.spieler.audio, tanzSchlag);
          }
          z.tanz.box = null;
          z.tanz.spieler.starte(k.lieder, 0, {});
          z.wahl = 0; ton("ok"); zeige(); return;
        }
        if (x.tanz === "zurueck" && z.tanz?.box) { z.tanz.box = null; if (!z.tanz.spieler) z.tanz = null; z.wahl = 0; zeige(); return; }
        if (x.id === "musik" || x.tanz === "auswahl") {
          await tanzOrdner("", []);
          return;
        }
        if (x.tanz === "zurueck") {
          const stapel = z.tanz?.stapel || [];
          if (stapel.length) { await tanzOrdner(stapel[stapel.length - 1], stapel.slice(0, -1)); return; }
          if (z.tanz?.spieler) z.tanz.alben = null; else z.tanz = null; z.wahl = 0; zeige(); return;
        }
        if (x.tanz === "album" && !x.direkt) {                      /* Ordner mit Unterordnern: hinein, sonst abspielen */
          const d = await quelle.liste(x.pfad);
          if (d.ordner.length) { await tanzOrdner(x.pfad, [...(z.tanz.stapel || []), z.tanz.ort || ""]); return; }
        }
        if (x.tanz === "album" || x.tanz === "zufall" || x.tanz === "alle") {
          let liste = [];
          if (x.tanz === "album") liste = await quelle.titel(x.pfad);
          else if (x.tanz === "alle") liste = await quelle.titelTief(x.pfad);
          else {                                                     /* Zufall: aus einigen zufälligen Ordnern sammeln */
            const ordner = [...z.tanz.alben].sort(() => Math.random() - 0.5).slice(0, 8);
            for (const a of ordner) liste.push(...await quelle.titelTief(a.pfad, 60));
          }
          if (!liste.length) { api.hinweis("Hier sind keine Lieder."); return; }
          if (!z.tanz.spieler) {
            z.tanz.spieler = musikSpieler(api, quelle, () => {
              const t = z.tanz?.spieler?.aktuell();
              if (t) z.satz = `💃 Tanz mit mir! 🎵 ${t.name}`;
              zeige();
            });
            z.tanz.takt = taktFolgen(z.tanz.spieler.audio, tanzSchlag);
          }
          z.tanz.alben = null;
          z.tanz.spieler.starte(liste, x.tanz === "zufall" ? Math.floor(Math.random() * liste.length) : 0, { zufall: x.tanz === "zufall" });
          z.wahl = 0; ton("ok"); zeige(); return;
        }
        const sp = z.tanz?.spieler;
        if (!sp) return;
        if (x.tanz === "pause") sp.umschalten();
        else if (x.tanz === "weiter") sp.weiter(1);
        else if (x.tanz === "aus") { tanzStopp(); z.satz = "Das hat Spaß gemacht! 💛"; z.wahl = 0; }
        ton("ok"); zeige();
      } catch (e) { api.hinweis(e.message || "Die Musik geht gerade nicht."); ton("fehler"); }
    }

    /* ---------------------------------------------------------------- OK */
    /* 8.0.205: „Kein Bock“ (Laune der Eltern): Alles, was Spaß macht (Spiele, Tanzen, Ball, Tricks, Anfassen, Shop, Schrank,
       Räume, Alben), lehnt Franzi ab. Pflege-Minispiele erst nach dem 5. Bitten. Pflege per Knopf entscheidet der Server genauso. */
    const BOCKIG = ["Nö. Keine Lust! 😤", "Mag nicht. Später vielleicht.", "Hmpf. Lass mich!", "Nein, nein und nochmal nein!",
                    "Frag mich nochmal … NEIN.", "*dreht sich weg* 🙄", "Bin gar nicht da."];
    const BOCKIG_SPASS = ["Spielen? Kein Bock! 😤", "Pfff, langweilig.", "Nö. Heute nicht.", "Mach doch alleine.", "*verschränkt die Arme* 😒",
                          "Shoppen? Anziehen? Keine Lust auf gar nix.", "Ich bleib hier. Basta."];
    function bockigNein(immer = false) {
      if (z.d?.laune !== "bockig") return false;
      z.bockigN = (z.bockigN || 0) + 1;
      z.jubelGesicht = "grummelig"; z.jubel = Date.now() + 3000;
      if (immer || z.bockigN % 5) {
        z.satz = immer ? BOCKIG_SPASS[(z.bockigN - 1) % BOCKIG_SPASS.length] : BOCKIG[(z.bockigN - 1) % BOCKIG.length];
        ton("fehler"); zeige(); return true;
      }
      z.satz = "Na gut … aber nur, weil du so nervst. 😒";
      return false;
    }
    function pflegen(aktion) {
      sende("/api/franzi/tun", { aktion }, () => {
        if (!z.d.reaktion || z.d.reaktion.gesicht !== "genervt") z.akt = { art: aktion, bis: Date.now() + 2600 };   /* 8.0.112: Aktion sichtbar */
        /* 6.9.45: Franzi mag nicht immer - dann sagt sie es freundlich (und es passiert nichts) */
        const r = z.d.reaktion;
        if (r) { z.satz = r.text; z.jubelGesicht = r.gesicht; z.jubel = Date.now() + 3500; ton(r.gesicht === "genervt" ? "fehler" : "bewegen"); }
        else { z.satz = reaktion(aktion); z.jubelGesicht = PFLEGE_GESICHT[aktion]; z.jubel = Date.now() + 2500; ereignis("franzi", "ok"); }
        setTimeout(zeige, (r ? 3600 : 2600));
      });
    }
    function ok() {
      const d = z.d, x = eintraege()[z.wahl];
      if (!d || !x) return;
      if (z.gespraech) { antworte(x.antwort); return; }                     /* 8.0.287 */
      if (x.reden) { redenStart(); return; }
      if (x.witz) { witzWeiter(); return; }                                  /* 8.1: Witze erzählt jetzt Franzi */
      if (x.geschichte) { z.geschichteAuf = true; z.gw = 0; zeigeGeschichte(); ton("ok"); return; }   /* 8.1 */
      if (d.abenteuer) {
        if (d.abenteuer.postkarte) { karteOeffnen([d.abenteuer.postkarte], 0, true); return; }    /* 6.9.49: erst die Karte */
        lade(true); ton("sieg"); return;
      }
      if (x.schulweg) { z.satz = `Franzi lernt gerade ${d.schule.fach}. Um ${d.schule.bis} Uhr ist sie wieder da!`; ton("bewegen"); zeige(); return; }   /* 8.0.234 */
      if (x.id === "hausaufgabe") { starteMini("hausaufgabe"); return; }
      if (d.laune === "bockig") {                                  /* 8.0.205: Kein Bock */
        const pflege = art() === "zimmer" && ["fuettern", "waschen", "zaehne", "schlaflied"].includes(x.id);
        const server = art() === "zimmer" && ["streicheln", "schlafen", "doktor", "pst"].includes(x.id);   /* zählt der Server */
        if (!server && bockigNein(!pflege)) return;
      }
      if (x.album) { karteOeffnen(d.postkarten, 0); return; }
      if (x.sammelalbum) { z.sammel = true; ton("ok"); zeigeSammelalbum(); return; }
      if (x.id === "musik" || x.tanz) { tanzAktion(x); return; }
      if (x.spiel) { starteSpiel(x.spiel); return; }
      if (x.anfassen) { const l = zimmerDinge(); z.anfassen = { id: l[0], i: 0 }; z.satz = "← → aussuchen · OK anfassen · STOP fertig"; ton("ok"); zeige(); return; }
      if (art() === "zimmer") {
        if (x.id === "fuettern") starteFuettern(); else if (x.id === "waschen") starteWaschen();
        else if (x.id === "zaehne" || x.id === "schlaflied" || x.id === "doktor" || x.id === "trick" || x.id === "pst") starteMini(x.id);       /* 8.0.53, 8.0.110, 8.0.122 */
        else pflegen(x.id);
      } else if (art() === "spielen") {
        starteSpiel(x.id);
      } else if (art() === "shop") {
        if (x.stufe) { z.satz = `${x.titel} bekommen wir mit Level ${x.stufe}` + (x.tage ? ` – und nach ${x.tage} weiteren Diamanten-Tagen` : "") +
                       ". Sammle Diamanten in „Mein Tag“!"; ton("bewegen"); zeige(); return; }
        if (x.fund) { ton("bewegen"); api.hinweis(`${x.titel} kann man nicht kaufen. Das finden wir im Spiel „${x.fund}“!`); return; }
        if (x.gesperrt) { z.satz = `Dafür brauchst du zuerst ${x.gesperrt}. Spare lieber auf etwas anderes!`; ton("fehler"); zeige(); return; }
        if (d.sterne < x.preis) { z.satz = `Dafür brauchst du ${x.preis} Diamanten – sammle sie in „Mein Tag“!`; ton("fehler"); zeige(); return; }
        if (z.kaufen !== z.wahl) { z.kaufen = z.wahl; ton("bewegen"); zeige(); return; }
        z.kaufen = null;
        if (x.item) sende("/api/franzi/kaufen", { item: x.item }, () => { ereignis("kauf", "sieg"); z.jubel = Date.now() + 3000; });
        else sende("/api/franzi/angebot", { nr: x.angebot }, () => { ereignis("kauf", "sieg"); z.satz = `${x.titel} – viel Spaß! 🎉`; z.jubel = Date.now() + 3000; });
      } else if (art() === "schrank") {
        if (x.aufraeumen) sende("/api/franzi/tun", { aktion: "aufraeumen" }, () => { ton("ok"); z.satz = "Alles aufgeräumt – schön ordentlich! 🧹"; });   /* 8.0.94 */
        else if (x.raum) sende("/api/franzi/tun", { aktion: "raum", raum: x.raum }, () => { ton("ok"); z.satz = RAUM_TIPP[x.raum] || ""; });
        else if (x.kleid) sende("/api/franzi/tun", { aktion: "anziehen", item: x.kleid, an: !d.angezogen.includes(x.kleid) }, () => ton("ok"));
        else if (x.ding) {
          const nurIn = d.katalog.find((k) => k.id === x.ding)?.nur_in || [];
          if (nurIn.length && !nurIn.includes(d.raum)) {                /* 6.9.55: passt nur in bestimmte Räume */
            z.satz = `Das passt in: ${nurIn.map((r) => RAUM_NAME[r] || r).join(" und ")}. Geh dorthin, dann kannst du es aufstellen!`; ton("fehler"); zeige(); return;
          }
          /* 6.9.54: OK = einrichten - mit den Pfeilen hinschieben, OK = fertig/wegräumen, STOP = abbrechen */
          const lage = (d.zimmer || {})[x.ding];
          const [art_] = DING[x.ding] || ["klein"];
          const start = Array.isArray(lage) ? lage : { gross: [30, 17], wand: [40, 55], fenster: [22, 45] }[art_] || [62, 4];
          z.einrichten = { id: x.ding, x: start[0], y: start[1], war: Array.isArray(lage), menue: null };
          z.satz = "Schieb es mit den Pfeilen hin – OK, wenn es passt!"; ton("ok"); zeige();
        }
      }
    }

    /* ---------------------------------------------------------------- Minispiele */
    function spielEnde(id, punkte_ = 0) {
      if (ZEIT_ID[id]) api.sende("/api/ort", { app: "spiel-franzi" }).catch((e) => console.warn("[/api/ort]", e?.message || e));   /* 8.0.169: Zeit stoppt */
      const dauer = performance.now() - (z.spielStart || 0);
      z.spiel?.schliesse?.();
      z.spiel = null;
      box.classList.remove("fz-spielt");
      wacheWeiter();                                   /* 8.0.272: Schreck-Wache wieder an */
      if (OHNE_FREUDE.has(id)) { z.satz = "Schöne Bilder!"; zeige(); return; }
      /* 6.9.4: nur wer wirklich gespielt hat (mindestens 15 s oder Punkte), macht Franzi glücklich */
      if (dauer < 15000 && !punkte_) { z.satz = "Doch nicht? Okay, vielleicht später!"; zeige(); return; }
      sende("/api/franzi/tun", { aktion: "gespielt", spiel: id, punkte: punkte_ }, () => {
        const r = z.d.reaktion;                                    /* 8.0.37: Rekord oder Trost */
        z.satz = r ? r.text : punkte_ ? `${punkte_} Punkte – das hat Spaß gemacht!` : "Das hat Spaß gemacht! Nochmal?";
        if (r) { z.jubelGesicht = r.gesicht; if (r.gesicht === "jubel") ereignis("franzi", "sieg"); }
        z.jubel = Date.now() + (r ? 3500 : 2500);
      });
    }
    /* 8.0.7: Füttern ist ein kleines Spiel - am Ende zählt, was Franzi gegessen hat */
    function starteFuettern() {
      tanzStopp();
      z.spielStart = performance.now();
      const flaeche = el("div", { class: "fz-spiel" });
      inhalt.replaceChildren(flaeche);
      box.classList.add("fz-spielt");
      const ende = (erg) => {
        z.spiel?.schliesse?.(); z.spiel = null; box.classList.remove("fz-spielt");
        if (!erg || erg.gesund + erg.ungesund + erg.falsch === 0) { z.satz = "Doch keinen Hunger? Okay!"; zeige(); return; }
        sende("/api/franzi/tun", { aktion: "gefuettert", ...erg }, () => {
          z.akt = { art: "fuettern", bis: Date.now() + 2600 };   /* 8.0.112 */
          const r = z.d.reaktion;
          if (r) { z.satz = r.text; z.jubelGesicht = r.gesicht; z.jubel = Date.now() + 3000; }
          ereignis(erg.gesund >= erg.ungesund + erg.falsch ? "franzi" : "fehler", "ok");
        });
      };
      const spiel = essenFangen(flaeche, z.d?.werte?.hunger ?? 50, ende, z.d?.essen_vorliebe || {});
      z.spiel = { taste: (t) => spiel.taste(t), schliesse: () => spiel.schliesse(), id: "fuettern", punkte: () => 0, ergebnis: spiel.ergebnis, fuettern: ende };
    }
    /* 8.0.15: Waschen ist ein kleines Spiel - Schmutzflecken wegschrubben */
    function starteWaschen() {
      if ((z.d?.werte?.sauber ?? 0) >= 95) { z.satz = "Ich bin doch schon blitzsauber!"; ton("fehler"); zeige(); return; }
      tanzStopp();
      z.spielStart = performance.now();
      const flaeche = el("div", { class: "fz-spiel" });
      inhalt.replaceChildren(flaeche);
      box.classList.add("fz-spielt");
      const ende = (erg) => {
        z.spiel?.schliesse?.(); z.spiel = null; box.classList.remove("fz-spielt");
        if (!erg || !erg.geschrubbt) { z.satz = "Heute kein Bad? Okay!"; zeige(); return; }
        sende("/api/franzi/tun", { aktion: "gewaschen", anteil: erg.anteil }, () => {
          z.akt = { art: "waschen", bis: Date.now() + 2600 };   /* 8.0.112 */
          const r = z.d.reaktion;
          if (r) { z.satz = r.text; z.jubelGesicht = r.gesicht; z.jubel = Date.now() + 3000; }
          ereignis(erg.anteil >= 40 ? "franzi" : "fehler", "ok");
        });
      };
      const spiel = schrubben(flaeche, z.d?.werte?.sauber ?? 50, ende);
      z.spiel = { taste: (t) => spiel.taste(t), schliesse: () => spiel.schliesse(), id: "waschen", punkte: () => 0, ergebnis: spiel.ergebnis, fuettern: ende };
    }
    /* 8.0.53: Zähne putzen (Wirkung: sauber, froh) und Schlaflied (danach schläft sie wie bei „Schlafen legen“) */
    function starteMini(art) {
      tanzStopp();
      z.spielStart = performance.now();
      const flaeche = el("div", { class: "fz-spiel" });
      inhalt.replaceChildren(flaeche);
      box.classList.add("fz-spielt");
      const ende = (erg) => {
        z.spiel?.schliesse?.(); z.spiel = null; box.classList.remove("fz-spielt"); wacheWeiter();   /* 8.0.272 */
        if (art === "schlaflied") { if (erg?.geschlafen) pflegen("schlafen"); else { z.satz = "Doch noch nicht müde? Okay!"; zeige(); } return; }
        if (art === "trick") {                                                     /* 8.0.111 */
          sende("/api/franzi/tun", { aktion: "trick", ja: Boolean(erg?.geschafft) }, () => {
            const r = z.d.reaktion;
            if (r) { z.satz = r.text; z.jubelGesicht = r.gesicht; z.jubel = Date.now() + 3000; }
            z.trickZeit = 0;                                                       /* neuen Trick gleich vorführen */
            ereignis(erg?.geschafft ? "franzi" : "fehler", "ok");
          });
          return;
        }
        if (art === "pst") {                                                       /* 8.0.122: Pst – Franzi schläft */
          if (!erg?.geschafft) { z.satz = "Psst … Franzi schläft weiter. Ein andermal zudecken?"; zeige(); return; }
          sende("/api/franzi/tun", { aktion: "pst", ja: true }, () => { const r = z.d.reaktion; if (r) z.satz = r.text; ereignis("franzi", "ok"); });
          return;
        }
        if (art === "hausaufgabe") {                                               /* 8.0.234 */
          if (!erg?.fertig) { z.satz = "Später weitermachen? Die Hausaufgaben warten auf uns."; zeige(); return; }
          sende("/api/franzi/tun", { aktion: "hausaufgabe", richtig: erg.richtig }, () => {
            const r = z.d.reaktion;
            if (r) { z.satz = r.text; z.jubelGesicht = r.gesicht; z.jubel = Date.now() + 3500; }
            ereignis(erg.richtig ? "franzi" : "ok", "ok");
          });
          return;
        }
        if (art === "doktor") {                                                    /* 8.0.110 */
          if (!erg?.geschafft) { z.satz = "Später weiter Doktor spielen? Ich warte im Bett …"; zeige(); return; }
          sende("/api/franzi/tun", { aktion: "doktor", ja: true }, () => {
            z.akt = { art: "streicheln", bis: Date.now() + 2600 };
            const r = z.d.reaktion;
            if (r) { z.satz = r.text; z.jubelGesicht = r.gesicht; z.jubel = Date.now() + 3000; }
            ereignis("franzi", "ok");
          });
          return;
        }
        if (!erg || !erg.geputzt) { z.satz = "Heute nicht putzen? Morgen aber!"; zeige(); return; }
        sende("/api/franzi/tun", { aktion: "geputzt", anteil: erg.anteil }, () => {
          z.akt = { art: "zaehne", bis: Date.now() + 2600 };   /* 8.0.112 */
          const r = z.d.reaktion;
          if (r) { z.satz = r.text; z.jubelGesicht = r.gesicht; z.jubel = Date.now() + 3000; }
          if (z.d.lohn) z.satz = `+${z.d.lohn} 💎 ${z.satz || ""}`;         /* 9.0.6: einmal am Tag */
          ereignis(erg.anteil >= 50 ? "franzi" : "fehler", "ok");
        });
      };
      if (art === "pst") {                                                         /* 8.0.122: Mikro öffnen (ohne geht es auch) */
        wachePause();                                                              /* 8.0.272 */
        z.spiel = { taste: (t) => t !== "Escape" && t !== "Backspace", schliesse: () => {}, id: art, punkte: () => 0, ergebnis: () => null, fuettern: ende };
        mikroOeffnen().then((mik) => {
          if (z.spiel?.id !== "pst") { mik?.stopp(); return; }
          const spiel = pstSpiel(flaeche, mik, ende);
          z.spiel = { taste: (t) => spiel.taste(t), schliesse: () => { spiel.schliesse(); mik?.stopp(); }, id: art, punkte: () => 0, ergebnis: spiel.ergebnis, fuettern: ende };
        });
        return;
      }
      const spiel = art === "hausaufgabe" ? hausaufgabeMachen(flaeche, z.d?.schule, ende) : art === "zaehne" ? zaehnePutzen(flaeche, ende) : art === "doktor" ? doktorSpielen(flaeche, z.d?.krank, ende) : art === "trick" ? trickUeben(flaeche, z.d?.tricks, ende) : schlaflied(flaeche, ende);
      z.spiel = { taste: (t) => spiel.taste(t), schliesse: () => spiel.schliesse(), id: art, punkte: () => 0, ergebnis: spiel.ergebnis, fuettern: ende };
    }
    /* 8.0.169: die Spiele im Reiter „Spielen“ zählen wie ihre Kachel - Gaming-Zeit, Sperrzeiten und Limits gelten.
       Franzi selbst (füttern, Zimmer, Shop) bleibt, wie die Eltern es bei der App „Franzi“ eingestellt haben. */
    const ZEIT_ID = { "spiel-memory": "spiel-memory", "spiel-stimme": "spiel-stimme", "spiel-huepfen": "spiel-huepfen",
                      "spiel-bassabenteuer": "spiel-bassabenteuer", "spiel-lieder": "spiel-lieder" };   /* 8.1: zählen wie im Studio; ohne Snake & Co. */
    async function starteSpiel(id) {
      if (ZEIT_ID[id] && !z.spiel) {
        try { await api.sende("/api/start", { id: ZEIT_ID[id], innen: true }); }
        catch (e) { api.hinweis(e.message || "Das Spiel geht gerade nicht."); ton("fehler"); return; }
      }
      tanzStopp();                                       /* 6.9.50: Spiel beendet die Musik */
      wachePause();                                      /* 8.0.272: Stimm-Spiele brauchen das Mikro allein */
      z.spielStart = performance.now();
      const flaeche = el("div", { class: "fz-spiel" });
      inhalt.replaceChildren(flaeche);
      box.classList.add("fz-spielt");
      let modul = EINGEBAUT[id];
      if (!modul && SPAETER[id]) {
        try { modul = (await SPAETER[id]()).default; } catch (e) { protokoll("Franzi: " + id)(e); }
        if (!box.isConnected) return;
      }
      if (!modul) { api.hinweis("Dieses Spiel kommt bald."); z.spiel = null; zeige(); return; }
      const innen = modul.oeffne(flaeche, api);
      z.spiel = { taste: (t) => innen.taste(t), schliesse: () => innen.schliesse?.(), id };
    }

    /* ---------------------------------------------------------------- 8.1: Franzi erzählt Witze (vorher die Kachel „Witz“)
       Zeile für Zeile in ihrer Sprechblase, OK = weiter, die Pointe mit frechem Gesicht. Eigene Witze der Eltern kommen zuerst,
       danach die eingebauten in zufälliger Reihenfolge (GET /api/witze). Mit Franzis Stimme liest sie die Zeilen auch vor. */
    let witze = null, witzNr = 0;
    async function witzWeiter() {
      if (!witze) {
        try { witze = (await api.hole("/api/witze")).witze || []; }
        catch (f) { api.hinweis(f.message || "Mir fällt gerade kein Witz ein."); ton("fehler"); return; }
        const eigene = witze.filter((w) => w.eigen), andere = witze.filter((w) => !w.eigen);
        for (let i = andere.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [andere[i], andere[j]] = [andere[j], andere[i]]; }
        witze = [...eigene, ...andere];
        if (!witze.length) { api.hinweis("Mir fällt gerade kein Witz ein."); return; }
      }
      if (!z.witz || z.witz.i >= z.witz.zeilen.length - 1) z.witz = { zeilen: witze[witzNr++ % witze.length].zeilen, i: 0 };
      else z.witz.i++;
      const pointe = z.witz.i === z.witz.zeilen.length - 1 && z.witz.i > 0;
      z.satz = (pointe ? "😂 " : "") + z.witz.zeilen[z.witz.i];
      if (pointe) { z.jubelGesicht = "frech"; z.jubel = Date.now() + 3500; ereignis("franzi", "sieg"); } else ton("ok");
      const zeile = z.witz.zeilen[z.witz.i];
      stimmeAn().then((an) => (an ? sage(zeile) : null)).catch(protokoll("Franzis Stimme"));
      zeige();
    }

    /* ---------------------------------------------------------------- 8.0.287: Mit Franzi reden */
    function redenStart() {
      wachePause();
      if (z.tanz?.spieler) tanzStopp();                  /* zum Zuhören ist es leise */
      const g = { schritte: gespraechPlan(z.d), i: 0, token: 0, wartet: false, sprache: false, stimme: false };
      z.gespraech = g;
      sprachBereit().then((ok_) => { g.sprache = ok_; if (z.gespraech === g) zeige(); });
      const e = erinnerung(z.d.kennt);
      ton("ok");
      stimmeAn().then((an) => {                       /* 8.0.292: alle Sätze schon vorbereiten lassen */
        g.stimme = an;
        if (an) stimmeVorab([e, ...g.schritte.flatMap((x) => [x.frage, ...[x.ja, x.nein, x.weiss].map((a) => (typeof a === "string" ? a : a?.satz))])].filter(Boolean));
        if (e) { g.wartet = true; z.satz = "💭 " + e; z.wahl = 0; zeige(); Promise.all([sage(e), warte(2600)]).then(() => frageZeigen(g)); }
        else frageZeigen(g);
      });
    }
    const warte = (ms) => new Promise((f) => setTimeout(f, ms));
    function frageZeigen(g) {
      if (z.gespraech !== g) return;
      const s = g.schritte[g.i];
      if (!s) { redenEnde(); return; }
      g.wartet = false; z.satz = "💬 " + s.frage; z.wahl = 0; zeige();
      sage(s.frage).then(() => { if (z.gespraech === g && !g.wartet) zuhoerenVonSelbst(g); });   /* erst ausreden, dann zuhören */
    }
    /* Mit Sprachsteuerung hört Franzi nach jeder Frage von selbst zu - nur hier im Gespräch, das das Kind selbst begonnen hat */
    async function zuhoerenVonSelbst(g) {
      if (!api.janein || !(await sprachBereit())) return;
      const meins = ++g.token, frage = g.schritte[g.i]?.frage;
      const wert = await api.janein(frage);
      if (z.gespraech === g && g.token === meins && !g.wartet && wert) antworte(wert);
    }
    function antworte(wert) {
      const g = z.gespraech, s = g?.schritte[g.i];
      if (!s || g.wartet || !wert) return;
      g.wartet = true; g.token++;
      const r = gespraechReaktion(s, wert);
      if (s.merk && wert !== "weiss-nicht") api.sende("/api/franzi/tun", { aktion: "antwort", frage: s.merk, wert }).catch(protokoll("/api/franzi/tun"));
      if (r.folge) g.schritte.splice(g.i + 1, 0, ...r.folge);
      z.satz = r.satz;
      if (r.gesicht === "jubel" || r.gesicht === "verliebt" || wert === "ja") z.jubel = Date.now() + 2200;
      ton(wert === "ja" ? "ok" : "bewegen"); zeige();
      Promise.all([sage(r.satz), warte(2600)]).then(() => {
        if (z.gespraech !== g) return;
        if (r.app) { redenEnde(r.app); return; }
        g.i++; frageZeigen(g);
      });
    }
    function redenEnde(app) {
      if (!z.gespraech) return;
      verstumme();
      z.gespraech = null; z.wahl = 0;
      sende("/api/franzi/tun", { aktion: "reden" }, () => {
        const r = z.d.reaktion;
        if (r) { z.satz = r.text; z.jubel = Date.now() + 2500; sage(r.text); }
        ereignis("franzi", "ok");
        if (app) setTimeout(() => api.oeffneApp?.(app), 1400);
      });
      wacheWeiter();
    }

    /* 8.0.238: Bei lautem Krach erschrickt Franzi eine Weile (nur hier, solange die App offen ist; Eltern → Mein Tag → Franzi).
       Während Spielen, Musik, Schule und Abenteuer hört sie nicht hin. */
    let wache = null, wacheStartet = false, geschlossen = false, beruhigen = 0;
    const zufall = (liste) => liste[Math.floor(Math.random() * liste.length)];
    const darfErschrecken = () => Boolean(z.d && z.d.schreck && !z.d.schule?.jetzt && !z.d.abenteuer && !z.spiel && !z.karte && !geschichteOffen()
      && !(z.tanz?.spieler && !z.tanz.spieler.audio.paused) && !document.hidden);
    function erschrecken() {
      if (!darfErschrecken()) return;
      const schlief = Boolean(z.d.schlaeft);
      z.satz = zufall(schlief ? SCHRECK_SAETZE_SCHLAF : SCHRECK_SAETZE);
      z.jubelGesicht = "staunen"; z.jubel = Date.now() + SCHRECK.dauerMs;
      box.classList.add("fz-schreck");
      zeige();
      clearTimeout(beruhigen);
      beruhigen = setTimeout(() => {
        box.classList.remove("fz-schreck");
        if (geschlossen || z.spiel) return;
        z.satz = zufall(BERUHIGT); z.jubelGesicht = "froh"; z.jubel = Date.now() + 4000;
        zeige();
      }, SCHRECK.dauerMs);
    }
    /* 8.0.272: Sebastian 21.12. „Stimm-Spiele reagieren nicht“ (gestartet in Franzi): die Schreck-Wache hielt das Mikro
       mit eigenem AudioContext offen, während das Spiel ein zweites öffnete. Während Spielen ist sie jetzt ganz aus. */
    function wachePause() { wache?.stopp(); wache = null; }
    function wacheWeiter() { if (!geschlossen) setTimeout(() => { if (!z.spiel && !geschlossen) wacheStarten(); }, 800); }
    async function wacheStarten() {
      if (wache || wacheStartet || geschlossen || !z.d?.schreck) return;
      wacheStartet = true;
      try { wache = await schreckWache(erschrecken, darfErschrecken); }
      catch (fehler) { console.warn("Franzi-Schreck: Mikro nicht nutzbar", fehler); wache = null; }
      if (geschlossen) { wache?.stopp(); wache = null; }
    }

    lade(true).then(wacheStarten);
    const offenAb = performance.now() + 500;          /* das OK, das die Kachel geöffnet hat, füttert Franzi nicht gleich mit */
    const auffrischen = setInterval(() => { if (!z.spiel && !document.hidden) lade(); }, 60 * 1000);

    return {
      taste(t) {
        if (z.karte) return karteTaste(t);                 /* 6.9.49: Postkarte offen */
        if (z.sammel) { if (["Enter", " ", "Escape", "Backspace"].includes(t)) { z.sammel = false; zeigeSammelalbum(); ton("bewegen"); } return true; }   /* 8.0.111 */
        if (z.einrichten) return einrichtenTaste(t);       /* 6.9.54: Gegenstand wird verschoben */
        if (z.anfassen) return anfassenTaste(t);           /* 6.9.63: Gegenstände im Zimmer anwählen */
        if (geschichteOffen()) return geschichteTaste(t);  /* 8.0.37: Geschichte des Tages */
        if (z.gespraech) {                                 /* 8.0.287: im Gespräch - STOP beendet, ← → wechseln keinen Reiter */
          if (t === "Escape" || t === "Backspace") { redenEnde(); ton("bewegen"); return true; }
          if (t === "ArrowLeft" || t === "ArrowRight") return true;
        }
        if (z.spiel) {
          const weiter = z.spiel.taste(t);
          if (!weiter && (t === "Escape" || t === "Backspace")) {
            if (z.spiel.fuettern) { const e = z.spiel.ergebnis(); z.spiel.fuettern(e); return true; }
            if (z.spiel.id) spielEnde(z.spiel.id, z.spiel.punkte?.() || 0);
          }
          return true;
        }
        if (t === "ArrowLeft" || t === "ArrowRight") {
          z.reiter = (z.reiter + (t === "ArrowLeft" ? reiterDa().length - 1 : 1)) % reiterDa().length;
          z.wahl = 0; z.kaufen = null; z.satz = ""; ton("bewegen"); zeige();
          return true;
        }
        if (t === "ArrowUp" || t === "ArrowDown") {
          const n = eintraege().length;
          if (n) { z.wahl = (z.wahl + (t === "ArrowUp" ? n - 1 : 1)) % n; z.kaufen = null; ton("bewegen"); zeige(); }
          return true;
        }
        if (t === "Enter" || t === " ") { if (performance.now() >= offenAb) ok(); return true; }
        return t !== "Escape" && t !== "Backspace";
      },
      schliesse() { verstumme(); z.gespraech = null; geschlossen = true; clearInterval(auffrischen); clearTimeout(beruhigen); wache?.stopp(); wache = null; tanzStopp(); z.spiel?.schliesse?.(); },
      /* 6.9.1: ist Franzis Zimmer offen, sagt sie Meldungen selbst (statt des Meldungsfensters) */
      sagen(text) { if (z.spiel) return false; z.satz = text; z.jubel = Date.now() + 2000; zeige(); return true; },
      /* 8.0.287: Sprechtaste im Gespräch = Antwort sagen */
      sprechTaste() {
        const g = z.gespraech;
        if (!g || g.wartet || !api.janein) return false;
        const meins = ++g.token;
        api.janein(g.schritte[g.i]?.frage).then((wert) => { if (z.gespraech === g && g.token === meins && wert) antworte(wert); });
        return true;
      },
    };
  },
};

