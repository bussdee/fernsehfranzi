/* FernsehFranzi 8.0.257 – Eltern-Seite: Inhalte und Gestaltung (aus eltern-handy.js ausgelagert, Block 5).
 *
 * Designs, Hintergründe, Wetter, Schule, Kinderwelten, Kinder-News, Franzi hüpft (Level, Texturen, Kacheln, Sets, Figuren),
 * Ausmalbilder, Bildplätze, Lied-Bastler, Motivation/Sterne, Franzi-Test, Testen und erweiterte Einstellungen.
 * inhalteKarten(ctx) bekommt von der Seite, was sie teilt (anmelden, erweitert, klangWahl, laden, ordnerListe,
 * ordnerFeld, zeichne); die Daten vom Server reicht die Seite nach jedem Laden mit setzeDaten(d) herein.
 */
import { hole, sende, el, leseElternToken, franzi as franziFigur, FRANZI_STIMMUNGEN, FRANZI_FARBEN_LISTE, FRANZI_KLEIDUNG,
         anfrageKopf } from "./gemeinsam.js";
import { zeige, fehlerText, speichere, einstellung, knopf, karte, hilfe, kurzliste, zeile, eingabe, zahl, uhr, schalter, segment,
         auswahl } from "./eltern-helfer.js";
import { klassenkisteKonto } from "./eltern-klassenkiste.js";       /* 9.0.2 */
import { ausmalVorlage } from "./eltern-grafik.js";                   /* v9 P13 */
import { dateienVorbereiten, streifenVorschau, moeglicheAnzahlen, bildLaden, streifenVonBild } from "./spiele/streifen.js";   /* 8.0.158 */

/* 8.0.158: Auswahl „Bilder im Streifen“ (Animation) - erscheint nur, wenn das Bild überhaupt ein Streifen sein kann.
   auto: mit Eintrag „automatisch“ (Kachel-Sets: dann erkennt das Spiel selbst); aendern(n | null) */
function streifenWahl(url, aktuell, aendern, { auto = false } = {}) {
  const w = el("select", { class: "eh-streifen-wahl", title: "Wie viele Bilder hat der Streifen? (Animation)", hidden: true });
  bildLaden(url).then((b) => {
    const moeglich = moeglicheAnzahlen(b.naturalWidth, b.naturalHeight);
    if (moeglich.length < 2) return;
    const erkannt = streifenVonBild(b);
    w.replaceChildren(...(auto ? [el("option", { value: "", text: `automatisch (${erkannt === 1 ? "Einzelbild" : erkannt + " Bilder"})` })] : []),
      ...moeglich.map((n) => el("option", { value: String(n), text: n === 1 ? "Einzelbild" : `🎞 ${n} Bilder` })));
    w.value = aktuell ? String(aktuell) : auto ? "" : "1";
    w.hidden = false;
  }).catch(() => {});
  w.addEventListener("click", (e) => e.stopPropagation());
  w.addEventListener("keydown", (e) => e.stopPropagation());
  w.addEventListener("change", (e) => { e.stopPropagation(); aendern(w.value ? Number(w.value) : null); });
  return w;
}
const streifenText = (n) => (n > 1 ? ` · 🎞 ${n} Bilder` : "");

export function inhalteKarten({ anmelden, erweitert, geheZu, klangWahl, laden, ordnerListe, ordnerFeld, zeichne }) {
  let d = null;                     /* Daten vom Server - setzt die Seite nach jedem Laden */

  /* ================================================================ 5.0: Designs, Wetter, Schule, Kinderwelten, Kinder-News */
  /* 6.9.42: das ganze Design speichern (Farben, Abend, Animation, eigene Hintergründe) - eine Stelle für alle Karten */
  const designSpeichern = (opt) => { const ds = d.design; return einstellung("design", { erlaubt: ds.erlaubt, ansichten: ds.ansichten,
    abend_aktiv: ds.abend_aktiv, abend_ab: ds.abend_ab, morgen_ab: ds.morgen_ab, animation: ds.animation || "sparsam",
    hintergruende: ds.hintergruende || {}, hintergrund_ordner: ds.hintergrund_ordner || "" }, opt); };

  /* 8.0.33: Schalter für selten gebrauchte, technische Einstellungen (Bild-Plätze, Klang-Ordner, Retro-Bilder) */
  function karteErweitert() {
    const ea = Object.assign({ erweitert: false }, d.einstellungen.eltern_ansicht || {});
    return karte("🛠️ Erweiterter Modus",
      zeile("Erweiterter Modus", schalter(ea.erweitert, (an) => {
        d.einstellungen.eltern_ansicht = Object.assign({}, ea, { erweitert: an });
        einstellung("eltern_ansicht", d.einstellungen.eltern_ansicht, { sofort: true });
        zeichne();
      })),
      el("p", { class: "eh-hilfe", text: "Für Bastler: eigene Grafiken und Bildersätze, Texturen für „Franzi hüpft“, alle Ordner auf einen Blick, Apps im Browser ausprobieren und Bilder für Retro-Spiele. Im Alltag braucht ihr das nicht." }),
      ea.erweitert ? knopf("Eigene Grafiken öffnen ›", () => { geheZu("mehr", "bildplaetze"); return Promise.resolve(); }, "leise", "") : null,
      el("p", { class: "eh-hilfe", text: "Bilder, die ihr schon hochgeladen habt, bleiben auch bei ausgeschaltetem Modus am Fernseher." }));
  }

  /* 6.9.52: Bild-Plätze - je Platz ein eigenes Bild hochladen oder zurück zur Vorgabe; Schablonen zum Herunterladen */
  function karteBildplaetze(nurGruppe = null) {
    const HUEPFEN = "Franzi hüpft";                     /* 8.0.68: eigene Seite unter Aussehen */
    /* 8.0.194: die Bass-Spiele haben ihren eigenen Menüeintrag (nurGruppe = "bass": alle Gruppen „Bass…“) */
    const istBass = (g) => g.startsWith("Bass");
    const gruppen = [...new Set((d.bildplaetze || []).map((b) => b.gruppe))].filter((g) =>
      (nurGruppe === "bass" ? istBass(g) : nurGruppe ? g === nurGruppe : g !== HUEPFEN && !istBass(g)));
    const stempel = Date.now(), zaehler = new Map();
    const zaehlen = () => { for (const [g, k] of zaehler) { const alle = (d.bildplaetze || []).filter((b) => b.gruppe === g), n = alle.filter((b) => b.eigen).length;
      k.textContent = `${alle.length} Bilder${n ? ` · ${n} von euch` : ""}`; } };
    /* v9 P13: je Gruppe zugeklappt, die Bilder entstehen erst beim Aufklappen (sonst über 100 Vorschauen auf einmal) */
    const gruppe = (g, ...oben) => {
      const zahl = el("small"), innen = el("div", { class: "eh-liste" });
      zaehler.set(g, zahl);
      const det = el("details", { class: "eh-karte eg-gruppe" }, el("summary", {}, el("b", { text: g }), zahl), innen);
      det.addEventListener("toggle", () => { if (det.open && !innen.childElementCount) innen.append(...oben.filter(Boolean), ...(d.bildplaetze || []).filter((b) => b.gruppe === g).map(zeile_)); });
      return det;
    };
    const zeile_ = (b) => {
      /* Finale Runde: Spiel-Grafiken, die das Spiel selbst zeichnet, zeigen ohne eigenes Bild die gerenderte Vorgabe */
      const bildUrl = () => (b.eigen || b.satz || !b.vorgabe ? `/bilder/${b.platz}?v=${Date.now()}` : `${b.vorgabe}?v=${stempel}`);
      const vorschau = el("img", { class: "eh-bp-bild", alt: "", loading: "lazy", src: bildUrl() });
      const vorgabe = b.gezeichnet ? b.vorgabe : `/bilder/${b.platz}?vorgabe=1`, dateiName = b.platz.split("/").pop();
      const marke = el("span", { class: "eg-marke" });                    /* v9 P13: welches Bild gerade gilt */
      const stand = () => { marke.textContent = b.eigen ? "euer Bild" : b.satz ? "aus dem Bildersatz" : "mitgeliefert"; marke.classList.toggle("an", b.eigen); zaehlen(); };
      const malen = el("button", { type: "button", class: "eh-bp-vorgabe eg-malen", text: "🖍 Zum Ausmalen" });
      malen.addEventListener("click", () => ausmalVorlage(vorgabe, dateiName.replace(/\.\w+$/, "-ausmalen.png")).catch((e) => zeige(fehlerText(e), true)));
      const datei = el("input", { type: "file", accept: b.alpha ? "image/png" : "image/png,image/jpeg,image/webp", class: "eh-datei" });
      datei.addEventListener("change", () => {
        const f = datei.files?.[0];
        if (!f) return;
        if (f.size > 6 * 1024 * 1024) { zeige("Das Bild ist zu groß (höchstens 6 MB).", true); datei.value = ""; return; }
        const leser = new FileReader();
        leser.onload = async () => {
          try { await sende("/api/eltern/bildplatz", { platz: b.platz, daten: leser.result }); b.eigen = true; zeige("Bild gespeichert ✔");
                vorschau.src = bildUrl(); zurueck.hidden = false; stand(); }
          catch (e) { zeige(fehlerText(e), true); }
          datei.value = "";
        };
        leser.readAsDataURL(f);
      });
      const zurueck = knopf("Zurücksetzen", async () => {
        if (!confirm(`Euer Bild für „${b.name}“ entfernen?\n\nDanach gilt wieder ${b.satz ? "das Bild aus dem Bildersatz" : "das mitgelieferte Bild"}.`)) return;
        await sende("/api/eltern/bildplatz-zuruecksetzen", { platz: b.platz }); b.eigen = false;
        vorschau.src = bildUrl(); zurueck.hidden = true; stand(); zeige("Zurückgesetzt ✔");
      }, "leise", "");
      zurueck.hidden = !b.eigen; stand();
      return el("div", { class: "eh-eintrag eh-bp", "data-platz": b.platz }, vorschau,
        el("div", { class: "eh-bp-text" }, el("b", { text: b.name + (b.gemalt && !b.eigen ? " · ✏️ gemalt" : "") }), marke, el("small", { text: (b.ideal && (b.ideal[0] !== b.min[0] || b.ideal[1] !== b.min[1]) ? `am besten ${b.ideal[0]} × ${b.ideal[1]} · ` : "") +
                                                                      `mind. ${b.min[0]} × ${b.min[1]}${b.alpha ? " · PNG durchsichtig" : ""}` }),
          el("div", { class: "eg-links" }, el("a", { href: vorgabe, target: "_blank", class: "eh-bp-vorgabe", text: "👁 Mitgeliefertes Bild" }),   /* 8.0.118 */
            el("a", { href: vorgabe, download: dateiName, class: "eh-bp-vorgabe", text: "⬇ Laden" }), malen), datei),
        zurueck);
    };
    const SCHABLONEN = [["Franzi (512 × 512)", "franzi-schablone-zeichnen"], ["Raum (1600 × 1320)", "raum-schablone-zeichnen"],
                        ["Postkarte Vorderseite", "postkarte-vorderseite-schablone-beschriftet"], ["Postkarte Rückseite", "postkarte-rueckseite-schablone-beschriftet"],
                        ["Hintergrund (1920 × 1080)", "hintergrund-schablone-zeichnen"], ["Gegenstand (512 × 512)", "gegenstand-schablone-beschriftet"]];
    if (nurGruppe && nurGruppe !== "bass") {
      return [karte("🦘 Texturen für „Franzi hüpft“",
        hilfe("Eigene Bilder für Boden, Blöcke, Wasser und Deko im Jump'n'Run – je Platz hochladen, „Vorgabe“ holt das Beispiel zurück. " +
              "Am besten kleine quadratische Pixel-Bilder (z. B. 48 × 48 für Boden und Blöcke, 64 × 64 für Deko); Deko, Stacheln und Hügel " +
              "als PNG mit durchsichtigem Hintergrund. Die Bilder bleiben auf dem Fernseher, auch bei Updates."),
        el("p", { class: "eh-hilfe", text: "Mitgeliefert sind nur einfache eigene Beispiele." })),
        ...gruppen.map((g) => karte(g, ...(d.bildplaetze || []).filter((b) => b.gruppe === g).map(zeile_)))];
    }
    /* 8.0.148: Handyspiele mit Neige-Steuerung - Hinweis und alle Vorlagen als ZIP */
    const LENKSPIELE = { "Murmel-Labyrinth": ["murmel", "Brett und Wand werden gekachelt (nahtlos zeichnen). Die Murmel hell lassen – das Spiel färbt sie je Spieler ein."],
                         "RC-Wettrennen": ["rennen", "Gras und Straße werden gekachelt (nahtlos zeichnen). Das Auto von oben mit der Spitze nach rechts, hell – das Spiel färbt es je Spieler ein."],
                         "Bass-Spiele": ["bass", "Für die Bass-Spiele im Bass-Abenteuer (Flitzer, Ballons, Bass-Steine). Ballons und Bausteine je Saite in deren Farbe: E rot, A gelb, D grün, G blau. Der Hintergrund wird auf die Spielfläche gestreckt."],
                         "Bass: Enten-Ampel": ["bass-ampel", "Die Straße liegt in der Mitte (38–68 % der Höhe), die vier Zebrastreifen bei 20, 40, 60 und 80 % der Breite – so landen Enten und Ampeln richtig. Ente und Auto schauen nach rechts."],
                         "Bass: Zauberin": ["bass-zauber", "Der Weg liegt bei 76–86 % der Höhe – dort stehen Zauberin und Schleimis. Jeder Schleimi in der Farbe seiner Saite (E rot, A gelb, D grün, G blau), die Zauber fliegen nach rechts."],
                         "Bass: Hüpf-Frosch": ["bass-frosch", "Der Boden beginnt bei 80 % der Höhe. Der Hintergrund läuft endlos nach links – der rechte Rand muss an den linken passen."],
                         "Bass: Hühner-Hof": ["bass-huhn", "Die vier Nester stehen bei 20/40/60/80 % der Breite und 78 % der Höhe – dort sollte Wiese sein."] };   /* 8.0.193–8.0.198 */
    /* Finale Runde: Grafiken der TV-Spiele - je Spiel ein Hinweis und alle Vorlagen als ZIP (Ordner = b.spiel) */
    const SPIELE = { fuettern: "Franzi hält den Korb und fängt ihr Essen. Gesundes, Süßes (kostet ein Herz) und Sachen, die man nicht essen kann; dazu Goldstern, Herz, Funkeln und Zusammenstoß.",
                     keks: "Boden und Weg werden gekachelt (nahtlos zeichnen). Krabbler werden nicht gedreht – am besten von vorn oder schräg zeichnen.",
                     garten: "Die Pflanzen stehen im Beet, die Deko am Gartenzaun. Bilder erscheinen so groß wie die bisherigen Zeichen.",
                     vier: "Die zwei Spielsteine – rund und gut zu unterscheiden.",
                     memory: "Die 16 Kartenbilder des normalen Memorys (quadratisch). Der Holztisch ist der Hintergrund.",
                     labyrinth: "Wände sind 256 × 256 und nahtlos links/rechts. Ohne eigenes Bild zeichnet das Spiel die Türen selbst.",
                     franzi: "Hintergründe für Doktor spielen und Trick üben (wie ein Raum, 1600 × 1320)." };
    const gruppenKarte = (g) => {
      const erstes = (d.bildplaetze || []).find((b) => b.gruppe === g);
      const lenk = LENKSPIELE[g] || (erstes?.spiel && SPIELE[erstes.spiel] ? [erstes.spiel, SPIELE[erstes.spiel]] : null);
      if (!lenk) return gruppe(g);
      const zip = async () => {
        const antwort = await fetch(`/api/eltern/spiel-vorlagen.zip?spiel=${lenk[0]}`, { headers: { "X-FF-Eltern": leseElternToken() } });
        if (!antwort.ok) throw new Error("Die Vorlagen ließen sich nicht laden.");
        const a = el("a", { href: URL.createObjectURL(await antwort.blob()), download: `${lenk[0]}-vorlagen.zip` });
        document.body.append(a); a.click(); a.remove();
      };
      return gruppe(g, el("p", { class: "eh-hilfe", text: lenk[1] }), el("div", { class: "eh-reihe" }, knopf("⬇ Alle Vorlagen (ZIP)", zip, "leise", "")));
    };
    const fertig = (...karten) => { zaehlen(); return karten; };
    if (nurGruppe === "bass") return fertig(...gruppen.map(gruppenKarte));
    return fertig(karte("Einzelne Bilder",
      el("p", { class: "eh-hilfe", text: "Gruppe aufklappen, Bild hochladen, fertig. „Zurücksetzen“ holt das mitgelieferte Bild zurück. Eure Bilder bleiben auch bei Updates. „Zum Ausmalen“ lädt das Bild als Linien zum Ausdrucken oder Übermalen." }),
      el("h4", { text: "Leere Schablonen zum Zeichnen" }),
      el("div", { class: "eh-reihe" }, ...SCHABLONEN.map(([n, f]) => el("a", { class: "eh-knopf leise", href: `/bilder/schablonen/${f}.png`, download: f + ".png", text: "⬇ " + n })))),
      ...gruppen.map(gruppenKarte));
  }

  /* 8.0.136: Texturen für „Franzi hüpft“ - alle Teile eines Levels, in Gruppen, als Kachel-Raster mit Vorschau auf Karo
     (zeigt die Durchsicht), Status „eigen“/„Vorgabe“, Bild ablegen oder antippen, mehrere auf einmal (Dateiname = Platz),
     alle Vorlagen als ZIP zum Übermalen, Testen direkt hier. */
  function karteHuepfenTexturen() {
    const TEILE = [["hintergrund", "🌄 Hintergrund"], ["boden", "🧱 Boden & Wege"], ["gefahr", "⚠️ Gefahr"], ["sammeln", "⭐ Sammeln & Extras"],
                   ["gegner", "🐌 Gegner"], ["ablauf", "🏁 Start, Ziel & Türen"], ["deko", "🌳 Deko"]];
    const NUR_EIGEN_TEXT = "Ohne eigenes Bild zeichnet das Spiel diesen Teil selbst – die Vorgabe zeigt nur Größe und Stil.";
    const plaetze = () => (d.bildplaetze || []).filter((b) => b.gruppe === "Franzi hüpft");
    const kurz = (b) => b.platz.replace("spiele/huepfen/", "").replace(/\.png$/, "");
    const stand = el("p", { class: "eh-tex-stand" });
    const zeigeStand = () => {
      const p = plaetze(), n = p.filter((b) => b.eigen).length, offen = p.filter((b) => b.gemalt && !b.eigen).length;
      stand.textContent = `${n} von ${p.length} Teilen mit eigenem Bild` + (offen ? ` · ✏️ ${offen} am Fernseher als gemalt markiert – noch nicht eingefügt` : "");
    };
    const lies = (f) => new Promise((ok, nein) => { const l = new FileReader(); l.onload = () => ok(l.result); l.onerror = nein; l.readAsDataURL(f); });
    const kacheln = new Map();
    async function hochladen(b, dateien) {
      const liste = dateien instanceof File ? [dateien] : [...dateien];
      for (const f of liste) if (f.size > 6 * 1024 * 1024) throw new Error(`${f.name}: zu groß (höchstens 6 MB).`);
      /* 8.0.158: Streifen erkennen; mehrere Einzelbilder (Münze 1 … 6) werden zu einem Streifen */
      const v = b.streifen ? await dateienVorbereiten(liste) : { daten: await lies(liste[0]), bilder: 1 };
      await sende("/api/eltern/bildplatz", { platz: b.platz, daten: v.daten, bilder: v.bilder });
      b.eigen = true; b.bilder = v.bilder; kacheln.get(b.platz)?.neu(); zeigeStand();
      return v.bilder;
    }
    function kachel(b) {
      const bild = kurz(b) === "hintergrund" ? el("img", { class: "eh-tex-bild breit", alt: "", src: `/bilder/${b.platz}?v=${Date.now()}` })
        : streifenVorschau(`/bilder/${b.platz}?v=${Date.now()}`, b.bilder || 1, { klasse: "eh-tex-bild", groesse: 96 });   /* 8.0.158: Animation läuft */
      const marke = el("span", { class: "eh-tex-marke" });
      const wahlPlatz = el("span", { class: "eh-tex-streifen" });
      const datei = el("input", { type: "file", accept: b.alpha ? "image/png" : "image/png,image/jpeg,image/webp", hidden: true, multiple: Boolean(b.streifen) });
      const zurueck = el("button", { type: "button", class: "eh-tex-zurueck", title: "Zurück zur Vorgabe", text: "↩ Vorgabe" });
      const box = el("div", { class: "eh-tex", tabindex: "0", title: "Antippen oder ein Bild hierher ziehen" },
        el("div", { class: "eh-tex-karo" }, bild), el("b", { text: b.name }),
        el("small", { text: `${kurz(b)}.png · ab ${b.min[0]} × ${b.min[1]}${b.alpha ? " · durchsichtig" : ""}` }), marke, wahlPlatz, zurueck, datei);
      if (nurEigen.has(kurz(b))) box.title += " – ohne eigenes Bild zeichnet das Spiel ihn selbst";
      const neu = () => {
        const url = `/bilder/${b.platz}?v=${Date.now()}`;
        if (bild.streifen) bild.streifen.setze(url, b.eigen ? b.bilder || 1 : 1); else bild.src = url;
        wahlPlatz.replaceChildren(b.eigen && b.streifen ? streifenWahl(url, b.bilder || 1, async (n) => {     /* 8.0.158: Zahl korrigieren */
          try { await sende("/api/eltern/bildplatz-bilder", { platz: b.platz, bilder: n }); b.bilder = n; neu(); zeige(`${b.name}: ${n === 1 ? "Einzelbild" : n + " Bilder"} ✔`); }
          catch (e) { zeige(fehlerText(e), true); neu(); }
        }) : "");
        marke.textContent = b.eigen ? "✔ eigenes Bild" + streifenText(b.bilder) : b.gemalt ? "✏️ gemalt – bitte einfügen" : nurEigen.has(kurz(b)) ? "gezeichnet" : "Vorgabe";   /* 8.0.150 */
        marke.classList.toggle("an", b.eigen); marke.classList.toggle("gemalt", Boolean(b.gemalt && !b.eigen));
        box.classList.toggle("eigen", b.eigen); zurueck.hidden = !b.eigen;
      };
      kacheln.set(b.platz, { neu });
      const nimm = async (dateien) => {
        if (!dateien?.length) return;
        box.classList.add("laedt");
        try { const n = await hochladen(b, dateien); zeige(`${b.name}: gespeichert ✔` + (n > 1 ? ` – als Animation mit ${n} Bildern erkannt (unten änderbar)` : "")); }
        catch (e) { zeige(fehlerText(e), true); }
        box.classList.remove("laedt");
      };
      box.addEventListener("click", (e) => { if (e.target !== zurueck) datei.click(); });
      box.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); datei.click(); } });
      datei.addEventListener("change", () => { nimm([...(datei.files || [])]); datei.value = ""; });
      box.addEventListener("dragover", (e) => { e.preventDefault(); box.classList.add("ziel"); });
      box.addEventListener("dragleave", () => box.classList.remove("ziel"));
      box.addEventListener("drop", (e) => { e.preventDefault(); box.classList.remove("ziel"); nimm([...(e.dataTransfer.files || [])].slice(0, b.streifen ? 48 : 1)); });
      zurueck.addEventListener("click", async (e) => {
        e.stopPropagation();
        try { await sende("/api/eltern/bildplatz-zuruecksetzen", { platz: b.platz }); b.eigen = false; b.bilder = 1; neu(); zeigeStand(); zeige("Zurück zur Vorgabe ✔"); }
        catch (f) { zeige(fehlerText(f), true); }
      });
      neu();
      return box;
    }
    /* Mehrere auf einmal: der Dateiname sagt, wohin (stern.png → Stern) */
    const viele = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", multiple: true, hidden: true });
    viele.addEventListener("change", async () => {
      const nachName = new Map(plaetze().map((b) => [kurz(b), b]));
      let gut = 0; const unbekannt = [];
      for (const f of [...(viele.files || [])]) {
        const b = nachName.get(f.name.replace(/\.[a-z0-9]+$/i, "").toLowerCase().trim());
        if (!b) { unbekannt.push(f.name); continue; }
        try { await hochladen(b, [f]); gut++; } catch (e) { zeige(fehlerText(e), true); }
      }
      viele.value = "";
      zeige(`${gut} ${gut === 1 ? "Bild" : "Bilder"} gespeichert ✔` + (unbekannt.length ? ` · unbekannt: ${unbekannt.slice(0, 4).join(", ")}${unbekannt.length > 4 ? " …" : ""}` : ""), Boolean(unbekannt.length && !gut));
    });
    const zipLaden = async () => {
      const antwort = await fetch("/api/eltern/huepfen-vorlagen.zip", { headers: { "X-FF-Eltern": leseElternToken() } });
      if (!antwort.ok) throw new Error("Die Vorlagen ließen sich nicht laden.");
      const a = el("a", { href: URL.createObjectURL(await antwort.blob()), download: "franzi-huepft-vorlagen.zip" });
      document.body.append(a); a.click(); a.remove();
    };
    const nurEigen = new Set(["hintergrund", "eis", "feder", "broeckel", "hang-hoch", "hang-runter", "plattform", "leiter", "schwimmwasser", "wind",
      "stern", "muenze", "herz", "schluessel", "fluegel", "portalkanone", "seifenblase", "magnet", "pilz", "schnecke", "biene", "frosch", "igel", "spuckblume", "samen",
      "faehnchen", "faehnchen-an", "ziel", "tuer", "schalter", "schalter-an", "tor", "ausgang", "portal-blau", "portal-orange",
      "kiste", "wunderblock", "block-leer", "erdloch", "skateboard", "batterie", "blitz"]);   /* 8.0.155, 8.0.158 */
    zeigeStand();
    return [
      karte("🦘 Texturen für „Franzi hüpft“",
        hilfe("Jedes Teil eines Levels kann ein eigenes Bild bekommen. Antippen oder ein Bild auf die Kachel ziehen. Boden, Blöcke und Gegenstände " +
              "am besten quadratisch (z. B. 64 × 64), Gegenstände, Gegner und Deko als PNG mit durchsichtigem Hintergrund. " +
              "Animationen gehen auch: ein Bildstreifen (alle Bilder nebeneinander) wird erkannt, die Zahl der Bilder lässt sich danach ändern; " +
              "mehrere Einzelbilder (z. B. Münze 1 bis 6) zusammen auswählen – sie werden zu einer Animation. Gegner schauen nach links " +
              "(das Spiel spiegelt sie). Der Hintergrund ist ein breites Bild (z. B. 1920 × 1080) und läuft langsam mit. Die Bilder bleiben auf dem Fernseher, auch bei Updates. " +
              "Ein Kachel-Set (Figuren & Kachel-Sets) geht für seine Teile vor."),
        stand,
        el("div", { class: "eh-reihe" },
          knopf("⬇ Alle Vorlagen (ZIP)", zipLaden, "leise", ""),
          knopf("📤 Mehrere Bilder auf einmal", async () => viele.click(), "", ""),
          knopf("▶ Testen", async () => levelTesten(null), "leise", ""), viele),
        el("p", { class: "eh-hilfe", text: "Tipp: ZIP laden, Bilder übermalen, mit gleichem Dateinamen (z. B. stern.png) alle auf einmal wieder hochladen." })),
      ...TEILE.map(([teil, titel]) => {
        const liste = plaetze().filter((b) => (b.teil || "deko") === teil);
        if (!liste.length) return null;
        const alle = liste.every((b) => nurEigen.has(kurz(b))), manche = !alle && liste.some((b) => nurEigen.has(kurz(b)));
        return karte(titel, alle ? el("p", { class: "eh-hilfe", text: NUR_EIGEN_TEXT }) : manche ? el("p", { class: "eh-hilfe", text: "Teile mit „gezeichnet“: " + NUR_EIGEN_TEXT }) : null,
          el("div", { class: "eh-tex-raster" + (teil === "hintergrund" ? " breit" : "") }, ...liste.map(kachel)));
      }),
    ];
  }

  /* 8.0.66: eigene Ausmalbilder für „Malen“ am Fernseher */
  function karteAusmalbilder() {
    const box = el("div", { class: "eh-hg-galerie" });
    const laden = () => hole("/api/ausmalbilder").then(({ bilder }) => {
      box.replaceChildren(...(bilder.length ? bilder.map((b, n) => el("figure", { class: "eh-hg eh-ausmal" },
        el("img", { src: b.url, alt: `Ausmalbild ${n + 1}`, loading: "lazy" }),
        el("figcaption", {}, el("span", { text: `Ausmalbild ${n + 1}` }),            /* 8.0.167: nur noch eigene - alle löschbar */
          knopf("Löschen", async () => {
            if (!confirm(`Ausmalbild ${n + 1} löschen?`)) return;
            await sende("/api/eltern/ausmalbild-loeschen", { datei: b.name });
            await laden();
          }, "gefahr leise", "Gelöscht ✔"))))
        : [hilfe("Noch keine Ausmalbilder – hier eigene hochladen, dann erscheinen sie am Fernseher unter „Malen“.")]));
    }).catch((e) => box.replaceChildren(hilfe("⚠️ " + e.message)));
    laden();
    const datei = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", multiple: true, class: "eh-datei" });
    datei.addEventListener("change", async () => {
      const dateien = [...(datei.files || [])];
      let fertig = 0;
      for (const f of dateien) {
        if (f.size > 6 * 1024 * 1024) { zeige(`${f.name}: zu groß (höchstens 6 MB).`, true); continue; }
        const daten = await new Promise((ok) => { const l = new FileReader(); l.onload = () => ok(l.result); l.readAsDataURL(f); });
        try { await sende("/api/eltern/ausmalbild", { daten }); fertig++; } catch (e) { zeige(`${f.name}: ${fehlerText(e)}`, true); }
      }
      datei.value = "";
      if (fertig) zeige(fertig === 1 ? "Ausmalbild hochgeladen ✔" : `${fertig} Ausmalbilder hochgeladen ✔`);
      await laden();
    });
    return karte("🖍️ Ausmalbilder",
      hilfe("Eigene Bilder zum Ausmalen am Fernseher (Spielzimmer → Malen). Am besten schwarze Linien auf weißem Grund, geschlossene Flächen, " +
            "PNG oder JPEG, etwa 1600 × 1200 Pixel, höchstens 6 MB. Das Weiß wird durchsichtig; die Linien bleiben beim Malen immer obendrauf, " +
            "„Füllen“ hält an den Linien an. Mehrere Bilder auf einmal gehen auch."),
      el("div", { class: "eh-feld" }, el("span", { text: "Bilder hochladen" }), datei),
      box);
  }

  /* 8.0.104: eigene Level für „Franzi hüpft“ als Farbkarte - Prüfung zeigt Fehler und Hinweise sofort
     8.0.126: Level-Editor (malen statt Farbkarte), Liste mit Vorschau, Kopieren, Reihenfolge, an/aus */
  function karteHuepfenLevel() {
    const box = el("div", { class: "eh-liste" });
    const editorOeffnen = async (l) => {
      const { levelEditor } = await import("./eltern-level-editor.js");
      try {
        const level = l ? await hole("/api/eltern/huepfen-level-editor?datei=" + encodeURIComponent(l.datei)) : null;
        const eigene = (await hole("/api/eltern/huepfen-level")).level;   /* 8.0.128: Ziele für Ausgänge und „weiter“ */
        const levelZiele = [...EINGEBAUTE_LEVEL.map((n, i) => ["eingebaut-" + i, n]), ...eigene.map((x) => [x.datei, "🎨 " + x.name])];
        await levelEditor({ hole, sende, zeige, fehlerText, testen: levelTesten, levelZiele }, level, laden);
      } catch (e) { zeige(fehlerText(e), true); }
    };
    const laden = () => Promise.all([hole("/api/eltern/huepfen-level"), hole("/api/eltern/huepfen-kacheln"), import("./eltern-level-editor.js"),
                                     hole("/api/eltern/huepfen-sets").catch(() => ({ sets: [] }))])
      .then(([{ level, kind_darf }, { farben, kacheln }, { levelVorschau }, { sets }]) => {
        kindSchalter.checked = Boolean(kind_darf);
        /* 8.0.163: Aussehen je Level gleich hier (wie im Editor) */
        const setWahl = (l) => auswahl([["", "🎨 Vorgaben"], ...(sets || []).map((x) => ["" + x.id, "🎨 " + x.name])], l.set || "", async (v) => {
          try { await sende("/api/eltern/huepfen-level-set", { level: l.datei, set: v }); l.set = v; zeige("Aussehen gespeichert ✔"); }
          catch (e) { zeige(fehlerText(e), true); }
        });
        const eintrag = (l, nr) => el("div", { class: "eh-eintrag spalte eh-hl-eintrag" + (l.aus ? " aus" : "") },
          el("div", { class: "eh-hl-vorschau", title: "Bearbeiten", onclick: () => editorOeffnen(l) }, levelVorschau(l.vorschau, farben, kacheln)),
          el("div", { class: "eh-reihe eng" },
            el("span", { class: "eh-breit", text: `${nr}. ${l.kind ? "🧒 " : ""}${l.name} · ${l.breite} Felder` + (Object.keys(l.ebenen || {}).length ? " · mit " + Object.keys(l.ebenen).map((e) => e === "himmel" ? "Himmel" : "Erde").join(" & ") : "") + (l.fehler.length ? " · ⚠ noch nicht am Fernseher" : l.aus ? " · ausgeblendet" : "") }),
            setWahl(l),
            knopf("✏️ Bearbeiten", () => editorOeffnen(l), "", ""),
            l.karte ? knopf("▶ Testen", () => { levelTesten(l); return Promise.resolve(); }, "leise", "") : null),
          el("div", { class: "eh-reihe eng" },
            knopf("▲", async () => { await sende("/api/eltern/huepfen-level-verschieben", { datei: l.datei, richtung: -1 }); await laden(); }, "leise", ""),
            knopf("▼", async () => { await sende("/api/eltern/huepfen-level-verschieben", { datei: l.datei, richtung: 1 }); await laden(); }, "leise", ""),
            knopf("⧉ Kopieren", async () => { await sende("/api/eltern/huepfen-level-kopieren", { datei: l.datei }); await laden(); }, "leise", "Kopiert ✔"),
            knopf(l.aus ? "👁 Einblenden" : "🙈 Ausblenden", async () => { await sende("/api/eltern/huepfen-level-aktiv", { datei: l.datei, an: l.aus }); await laden(); }, "leise", "Gespeichert ✔"),
            knopf("Löschen", async () => {
              if (!confirm(`Level „${l.name}“ löschen?`)) return;
              await sende("/api/eltern/huepfen-level-loeschen", { datei: l.datei });
              await laden();
            }, "gefahr leise", "Gelöscht ✔")),
          ...[...l.fehler.map((t) => "⚠ " + t), ...l.hinweise.map((t) => "💡 " + t)].map((t) => el("p", { class: "eh-hilfe", text: t })));
        /* 8.0.163: getrennt nach Eltern-Level und Kinder-Level, je in der Reihenfolge am Fernseher (▲ ▼ verschiebt innerhalb der Gruppe) */
        const gruppen = [["👨‍👩‍👧 Eure Level", level.filter((l) => !l.kind)], ["🧒 Vom Kind gebaut", level.filter((l) => l.kind)]];
        box.replaceChildren(...(level.length ? gruppen.filter(([, ls]) => ls.length).flatMap(([titel, ls]) => [
          el("h4", { class: "eh-hl-gruppe", text: `${titel} (${ls.length})` }), ...ls.map((l, i) => eintrag(l, i + 1))])
          : [hilfe("Noch keine eigenen Level.")]));
      }).catch((e) => box.replaceChildren(hilfe("⚠️ " + e.message)));
    /* 8.0.138: das Kind baut am Fernseher eigene Level (Menü von „Franzi hüpft“ → 🛠 Level bauen) */
    const kindSchalter = schalter(true, async (an, c) => {
      try { await sende("/api/eltern/huepfen-kind-bauen", { darf: an }); zeige(an ? "Das Kind darf jetzt am Fernseher Level bauen ✔" : "Level bauen am Fernseher ist aus ✔"); }
      catch (e) { c.checked = !an; zeige(fehlerText(e), true); }
    });
    laden();
    const name = el("input", { type: "text", class: "eh-breit", placeholder: "Name, z. B. Gruselwald", maxlength: 40 });
    const datei = el("input", { type: "file", accept: "image/png", class: "eh-datei" });
    datei.addEventListener("change", async () => {
      const f = datei.files?.[0];
      if (!f) return;
      if (f.size > 512 * 1024) { zeige("Die Farbkarte ist zu groß (höchstens 512 KB).", true); datei.value = ""; return; }
      const daten = await new Promise((ok) => { const l = new FileReader(); l.onload = () => ok(l.result); l.readAsDataURL(f); });
      try {
        const r = await sende("/api/eltern/huepfen-level", { name: name.value.trim() || f.name.replace(/\.png$/i, ""), daten });
        zeige("Level übernommen ✔" + (r.hinweise?.length ? " – Hinweise: " + r.hinweise.join(" ") : ""));
        name.value = "";
      } catch (e) { zeige(fehlerText(e), true); }
      datei.value = "";
      await laden();
    });
    /* 8.0.120: Testen ohne eigenes Level - das ganze Spiel mit allen Welten wie am Fernseher */
    const allesTesten = el("button", { type: "button", class: "eh-knopf eh-hl-test", text: "▶ Spiel hier testen (alle Welten)" });
    allesTesten.addEventListener("click", () => levelTesten(null));
    const neuKnopf = el("button", { type: "button", class: "eh-knopf eh-hl-neu", text: "＋ Neues Level malen", onclick: () => editorOeffnen(null) });
    return karte("🦘 Franzi hüpft – eigene Level", el("div", { class: "eh-reihe eng" }, neuKnopf, allesTesten),
      hilfe("Am einfachsten malst du ein Level im Level-Editor (am besten am PC: Maus, Strg+Z, Zoom). Alternativ: Ein Level ist eine kleine Farbkarte (PNG, genau 12 Pixel hoch, 1 Pixel = 1 Feld): Schwarz Boden, Braun Plattform, Grau Stein, " +
            "Rot Stacheln, Blau Wasser, Gelb Stern, Grün Start, Magenta Ziel, Orange Schnecke, Türkis Fähnchen, Weiß Luft – " +
            "dazu Eis, Steg, Sprungfeder, Bröckelblock, fahrende Plattform, Herz, Flügel (Doppelsprung), Schlüssel und Tür, Münze, Biene und Frosch (Farben in der Anleitung); Igel, Spuckblume, Kisten, Wunderblöcke, Skateboard, Batterie und die Ebenen Himmel & Erde gibt es im Level-Editor. " +
            "Die Prüfung meldet Fehler sofort. Mit „▶ Testen“ spielst du ein Level hier am Handy durch (◀ ▶ laufen/anhalten, ⤒ springen; Handy am besten quer halten). Anleitung und Vorlage: Level-Anleitung."),
      el("p", {}, el("a", { href: "/level-anleitung.html", target: "_blank", text: "📖 Level-Anleitung mit Vorlage" })),
      el("label", { class: "eh-reihe eng eh-hl-kind" }, kindSchalter, el("span", { class: "eh-breit", text: "🧒 Kind darf am Fernseher Level bauen (Franzi hüpft → 🛠 Level bauen, höchstens 12 eigene). Seine Level stehen hier mit 🧒 – du kannst sie wie jedes Level bearbeiten, ausblenden oder löschen." })),
      box,
      el("div", { class: "eh-reihe" }, knopf("🏆 Alle Highscores löschen", async () => {     /* 8.0.151 */
        if (!confirm("Alle Highscores von „Franzi hüpft“ löschen?")) throw new Error("Abgebrochen.");
        await sende("/api/eltern/huepfen-highscores-loeschen", {});
      }, "gefahr leise", "Highscores gelöscht ✔")),
      el("details", { class: "eh-hl-import" }, el("summary", { text: "Farbkarte (PNG) hochladen" }),
        el("div", { class: "eh-feld" }, el("span", { text: "Name" }), name),
        el("div", { class: "eh-feld" }, el("span", { text: "Farbkarte (PNG)" }), datei)));
  }

  /* 8.0.118: Kachel-Baukasten - alle Farben auf einen Blick (eingebaut + eigene), eigene Kacheln mit Bild, Farbe und Art */
  function karteHuepfenKacheln() {
    const box = el("div", { class: "eh-liste" }), eingebaut = el("div", { class: "eh-hk-tabelle" });
    let arten = [];
    const artWahl = (wert) => el("select", { class: "eh-breit" }, ...arten.map(([a, , t]) => el("option", { value: a, text: t, selected: a === wert })));
    const leseBild = (f) => new Promise((ok) => { const l = new FileReader(); l.onload = () => ok(l.result); l.readAsDataURL(f); });
    const groesse = (dateien) => { for (const f of dateien) if (f.size > 512 * 1024) throw new Error("Das Bild ist zu groß (höchstens 512 KB)."); };
    const laden = () => hole("/api/eltern/huepfen-kacheln").then((r) => {
      arten = r.arten;
      eingebaut.replaceChildren(...r.farben.map(([hex, zeichen, name, wofuer]) => el("div", { class: "eh-hk-zeile" },
        el("span", { class: "eh-hk-farbe", style: `background:${hex}` }), el("code", { text: hex }), el("span", { text: `${name}: ${wofuer}` }))));
      box.replaceChildren(...(r.kacheln.length ? r.kacheln.map((k) => {
        const name = el("input", { type: "text", value: k.name, maxlength: 30, class: "eh-breit", "aria-label": "Name" });
        const farbe = el("input", { type: "color", value: k.farbe, "aria-label": "Farbe in der Farbkarte" });
        const art = artWahl(k.art);
        const datei = el("input", { type: "file", accept: "image/png", class: "eh-datei", multiple: true });
        const url = `/api/huepfen/kachel?id=${k.id}&v=${k.stand || 0}`;
        const bild = streifenVorschau(url, k.bilder || 1, { klasse: "eh-hk-bild", groesse: 48 });   /* 8.0.158: Animation */
        let bilder = k.bilder || null;
        const wahl = streifenWahl(url, k.bilder || 1, (n) => { bilder = n; bild.streifen.setze(url, n || 1); });
        return el("div", { class: "eh-eintrag spalte" },
          el("div", { class: "eh-reihe eng" }, bild, el("span", { class: "eh-hk-farbe gross", style: `background:${k.farbe}` }), el("code", { text: k.farbe }), name),
          el("div", { class: "eh-reihe eng" }, farbe, art, wahl),
          el("div", { class: "eh-reihe eng" }, el("small", { text: "Neues Bild:" }), datei,
            knopf("Speichern", async () => {
              const dateien = [...(datei.files || [])];
              groesse(dateien);
              const v = dateien.length ? await dateienVorbereiten(dateien) : null;
              await sende("/api/eltern/huepfen-kachel", { id: k.id, name: name.value, farbe: farbe.value, art: art.value, daten: v ? v.daten : "",
                                                           bilder: v ? v.bilder : bilder });
              await laden();
            }, "", "Gespeichert ✔"),
            knopf("Löschen", async () => {
              if (!confirm(`Kachel „${k.name}“ löschen? Level mit ihrer Farbe zeigen dann „unbekannte Farbe“.`)) return;
              await sende("/api/eltern/huepfen-kachel-loeschen", { id: k.id }); await laden();
            }, "gefahr leise", "Gelöscht ✔")));
      }) : [hilfe("Noch keine eigenen Kacheln.")]));
      neuArt.replaceChildren(...artWahl("boden").children);
    }).catch((e) => box.replaceChildren(hilfe("⚠️ " + fehlerText(e))));
    const neuName = el("input", { type: "text", class: "eh-breit", placeholder: "Name (z. B. Schräger Waldboden)", maxlength: 30 });
    const neuFarbe = el("input", { type: "color", value: "#c8506e", "aria-label": "Farbe in der Farbkarte" });
    const neuArt = el("select", { class: "eh-breit" });
    const neuDatei = el("input", { type: "file", accept: "image/png", class: "eh-datei", multiple: true });
    const anlegen = knopf("Kachel anlegen", async () => {
      const dateien = [...(neuDatei.files || [])];
      if (!dateien.length) throw new Error("Bitte ein Bild (PNG) wählen.");
      groesse(dateien);
      const v = await dateienVorbereiten(dateien);                       /* 8.0.158: Streifen erkennen / Einzelbilder zusammensetzen */
      await sende("/api/eltern/huepfen-kachel", { name: neuName.value, farbe: neuFarbe.value, art: neuArt.value, daten: v.daten, bilder: v.bilder });
      neuName.value = ""; neuDatei.value = "";
      await laden();
    }, "", "Angelegt ✔");
    laden();
    return karte("🧱 Franzi hüpft – Kachel-Baukasten",
      hilfe("Eigene Kacheln selbst zeichnen: Bild hochladen (PNG, quadratisch, z. B. 32 × 32 oder 64 × 64, gern mit durchsichtigem Hintergrund), " +
            "eine eigene Farbe für die Farbkarte wählen und festlegen, was die Kachel kann – Hintergrund, Boden/Wand, Weg (nur von oben), Schräge, " +
            "Gefahr, Gegenstand (Stern, Münze, Herz, Schlüssel, Flügel …) oder Gegner (läuft, fliegt, hüpft). Gegner zeichnest du nach links schauend. " +
            "Die Farbe muss sich deutlich von den eingebauten Farben unterscheiden (Liste unten)."),
      el("div", { class: "eh-feld" }, el("span", { text: "Name" }), neuName),
      el("div", { class: "eh-feld" }, el("span", { text: "Farbe in der Farbkarte" }), neuFarbe),
      el("div", { class: "eh-feld" }, el("span", { text: "Was kann sie?" }), neuArt),
      el("div", { class: "eh-feld" }, el("span", { text: "Bild (PNG)" }), neuDatei),
      anlegen, box,
      el("details", { class: "eh-hk-details" }, el("summary", { text: "🎨 Eingebaute Farben (Vorgaben)" }), eingebaut));
  }

  /* 8.0.125: Kachel-Sets - ZIP hochladen (roh, große Pakete), Bilder den Rollen zuordnen, je Level ein Set */
  const EINGEBAUTE_LEVEL = ["🌳 Wiese", "🌲 Wald", "🪨 Höhle", "☁️ Wolken", "🌈 Himmel & Erde"];   /* 8.0.156 */
  /* 8.0.129: Lied-Bastler - gespeicherte Lieder und Aufnahmen vom USB-Mikro (anhören, umbenennen, löschen)
   * 8.0.156: Tonstudio - Sound-Archiv (mp3/ogg/wav/m4a hochladen, Name, Kategorie, ein/aus), große Lieder, Aufnahmen mit Bild und Schutz */
  function karteLiedBastler() {
    const box = el("div", { class: "eh-liste" }), archivBox = el("div", { class: "eh-liste" });
    let spieler = null;
    const kategorie = el("input", { type: "text", class: "eh-breit", style: "min-width:0;max-width:100%", maxlength: 30, placeholder: "Kategorie, z. B. Tiere", "aria-label": "Kategorie für neue Klänge" });
    const dateien = el("input", { type: "file", accept: "audio/mpeg,audio/ogg,audio/wav,audio/x-wav,audio/mp4,.mp3,.ogg,.wav,.m4a", multiple: true, style: "max-width:100%" });
    const fortschritt = el("p", { class: "eh-hilfe" });
    dateien.addEventListener("change", async () => {
      const liste = [...(dateien.files || [])];
      dateien.value = "";
      let gut = 0;
      for (const [n, f] of liste.entries()) {
        if (f.size > 4 * 1024 * 1024) { zeige(`„${f.name}“ ist zu groß (höchstens 4 MB).`, true); continue; }
        fortschritt.textContent = `⏳ ${n + 1} von ${liste.length}: „${f.name}“ …`;
        try {
          const antwort = await fetch(`/api/eltern/klang-archiv?name=${encodeURIComponent(f.name)}&kategorie=${encodeURIComponent(kategorie.value.trim())}`,
            { method: "POST", body: f, headers: { ...anfrageKopf(false), "Content-Type": "application/octet-stream" } });
          const d_ = await antwort.json();
          if (!antwort.ok) throw new Error(d_.fehler || "Hochladen ging nicht.");
          gut++;
        } catch (e) { zeige(`„${f.name}“: ${fehlerText(e)}`, true); }
      }
      fortschritt.textContent = gut ? `✔ ${gut} Klang${gut === 1 ? "" : "e"} im Archiv.` : "";
      await laden();
    });
    const archivHoeren = async (id) => {
      try {
        const a = await fetch("/api/eltern/klang-archiv?id=" + encodeURIComponent(id), { headers: anfrageKopf(false) });
        if (!a.ok) throw new Error("Klang fehlt.");
        spieler?.pause(); spieler = new Audio(URL.createObjectURL(await a.blob())); spieler.play();
      } catch (e) { zeige(fehlerText(e), true); }
    };
    const anhoeren = async (id) => {
      try {
        const a = await fetch("/api/eltern/lied-aufnahme?id=" + encodeURIComponent(id), { headers: anfrageKopf(false) });
        if (!a.ok) throw new Error("Aufnahme fehlt.");
        spieler?.pause(); spieler = new Audio(URL.createObjectURL(await a.blob())); spieler.play();
      } catch (e) { zeige(fehlerText(e), true); }
    };
    const laden = async () => {
      try {
        const st = await hole("/api/eltern/lieder");
        const kats = [...new Set(st.archiv.map((k) => k.kategorie || "Ohne Kategorie"))].sort((a, b) => a.localeCompare(b, "de"));
        archivBox.replaceChildren(...(st.archiv.length ? kats.flatMap((kat) => [el("h4", { class: "eh-hs-gruppe", text: `🎧 ${kat}` }),
          ...st.archiv.filter((k) => (k.kategorie || "Ohne Kategorie") === kat).map((k) => {
            const name = el("input", { type: "text", class: "eh-breit", value: k.name, maxlength: 40, "aria-label": "Name des Klangs" });
            const kat_ = el("input", { type: "text", value: k.kategorie, maxlength: 30, placeholder: "Kategorie", "aria-label": "Kategorie", style: "max-width:11em" });
            const an = el("input", { type: "checkbox", class: "eh-schalter", checked: k.an !== false, title: "Am Fernseher zeigen" });
            name.addEventListener("change", () => speichere("arc:" + k.id, () => sende("/api/eltern/klang-archiv-aendern", { id: k.id, name: name.value })));
            kat_.addEventListener("change", async () => { await sende("/api/eltern/klang-archiv-aendern", { id: k.id, kategorie: kat_.value }); zeige("Gespeichert ✔"); laden(); });
            an.addEventListener("change", () => speichere("arc-an:" + k.id, () => sende("/api/eltern/klang-archiv-aendern", { id: k.id, an: an.checked }), { sofort: true }));
            return el("div", { class: "eh-reihe eng eh-eintrag", style: "flex-wrap:wrap" }, an, name, kat_, el("span", { class: "eh-hilfe", text: k.endung }),
              knopf("▶", () => archivHoeren(k.id), "leise", ""),
              knopf("Löschen", async () => { if (!confirm(`Klang „${k.name}“ aus dem Archiv löschen?`)) return; await sende("/api/eltern/klang-archiv-loeschen", { id: k.id }); await laden(); }, "gefahr leise", "Gelöscht ✔"));
          })]) : [hilfe("Noch keine Klänge im Archiv.")]));
        box.replaceChildren(
          el("h4", { class: "eh-hs-gruppe", text: `🎼 Lieder aus Takten (${st.songs.length})` }),
          ...(st.songs.length ? st.songs.slice().reverse().map((g) => el("div", { class: "eh-reihe eng eh-eintrag" },
            el("span", { class: "eh-breit", text: `${g.name} · ${g.folge.length} Takte · ${String(g.zeit || "").slice(0, 10)}` }))) : [hilfe("Noch keine Lieder.")]),
          el("h4", { class: "eh-hs-gruppe", text: `🥁 Takte (${st.lieder.length})` }),
          ...(st.lieder.length ? st.lieder.slice().reverse().map((l) => el("div", { class: "eh-reihe eng eh-eintrag" },
            el("span", { class: "eh-breit", text: `${l.name} · Tempo ${l.tempo} · ${l.spuren.length} Spuren · ${String(l.zeit || "").slice(0, 10)}` }),
            knopf("Löschen", async () => { if (!confirm(`Takt „${l.name}“ löschen?`)) return; await sende("/api/eltern/lied-loeschen", { id: l.id }); await laden(); }, "gefahr leise", "Gelöscht ✔")))
            : [hilfe("Noch keine Takte gespeichert.")]),
          el("h4", { class: "eh-hs-gruppe", text: `🎙 Kurze Geräusche (${st.aufnahmen.length} von höchstens ${st.aufnahmen_grenze})` }),
          grenzeZeile(st),                                                              /* 8.0.168 */
          ...(st.aufnahmen.length ? st.aufnahmen.slice().reverse().map((a) => {
            const name = el("input", { type: "text", class: "eh-breit", value: a.name, maxlength: 30, "aria-label": "Name der Aufnahme" });
            name.addEventListener("change", () => speichere("auf:" + a.id, () => sende("/api/eltern/lied-aufnahme-name", { id: a.id, name: name.value })));
            return el("div", { class: "eh-reihe eng eh-eintrag" }, el("span", { text: (a.bild || "🎙") + (a.fest ? " ⭐" : "") }), name,
              knopf("▶", () => anhoeren(a.id), "leise", ""),
              knopf("Löschen", async () => { if (!confirm(`Aufnahme „${a.name}“ löschen?`)) return; await sende("/api/eltern/lied-aufnahme-loeschen", { id: a.id }); await laden(); }, "gefahr leise", "Gelöscht ✔"));
          }) : [hilfe("Noch keine Aufnahmen.")]),
          st.samples ? hilfe("✔ Der Ordner „Samples“ ist eingetragen – seine Klänge stehen im Musikstudio zur Auswahl – Ordner für Ordner wie auf dem Server (Unterordner = Kategorie).")
            : el("p", { class: "eh-hilfe", text: "Tipp: Unter Gerät & Aussehen → Klänge einen Ordner „Samples“ eintragen (kurze mp3/ogg/wav, Unterordner = Kategorie wie Trommeln, Tiere, Stimmen) – dann gibt es mehr Klänge zur Auswahl." }));
      } catch (e) { box.replaceChildren(hilfe("⚠️ " + e.message)); }
    };
    /* 8.0.168: Höchstzahl der Aufnahmen einstellbar, mit belegtem Platz */
    function grenzeZeile(st) {
      const zahl = el("input", { type: "number", min: 5, max: 100, step: 5, value: st.aufnahmen_grenze, class: "eh-zahl", "aria-label": "Höchstens so viele Aufnahmen" });
      zahl.addEventListener("change", async () => {
        const n = Math.max(5, Math.min(100, Math.round(Number(zahl.value) || 60)));
        if (n < st.aufnahmen.length && !confirm(`Es gibt schon ${st.aufnahmen.length} Aufnahmen. Beim nächsten Aufnehmen werden die ältesten ohne ⭐ gelöscht, bis es ${n} sind. Weiter?`)) { zahl.value = st.aufnahmen_grenze; return; }
        try { await sende("/api/eltern/aufnahmen-grenze", { anzahl: n }); zeige(`Höchstens ${n} Aufnahmen ✔`); await laden(); }
        catch (e) { zeige(fehlerText(e), true); }
      });
      const mb = (st.aufnahmen_bytes / 1024 / 1024).toFixed(1).replace(".", ",");
      return el("div", { class: "eh-eintrag spalte" }, zeile("Höchstens so viele Aufnahmen behalten", zahl),
        hilfe(`Belegt: ${mb} MB. Eine Aufnahme hat bis zu 10 Sekunden (etwa 0,4 MB). Ist die Grenze erreicht, ersetzt eine neue Aufnahme die älteste ohne ⭐.`));
    }
    laden();
    return karte("🎹 Takte, Geräusche und Klänge", hilfe("Am Fernseher baut euer Kind Takte (4 Spuren × 16 Schritte), legt sie zu einem Lied hintereinander, " +
      "nimmt über das USB-Mikro auf (2, 5 oder 10 Sekunden; beschriften, sortieren, mit ⭐ schützen, löschen) und spielt alles auf zwölf Klang-Tasten (Soundboard). " +
      "Aufnahmen bleiben auf dem Fernseher; wie viele, stellt ihr unten bei „Kurze Geräusche“ ein."),
      el("h4", { class: "eh-hs-gruppe", text: "🎧 Sound-Archiv – Klänge für euer Kind" }),
      hilfe("Ladet kurze Klänge hoch (mp3, ogg, wav oder m4a, je höchstens 4 MB, mehrere auf einmal). Nur selbst aufgenommene oder frei nutzbare Klänge. " +
            "Die Kategorie gilt für alle Dateien dieses Hochladens. Ein Haken = am Fernseher zu sehen (in Takten und auf den Klang-Tasten)."),
      el("div", { class: "eh-reihe eng", style: "flex-wrap:wrap" }, kategorie, dateien), fortschritt, archivBox, box);
  }

  /* 8.0.127: austauschbare Spielfigur - ZIP mit Posen (Bildstreifen oder Einzelbilder), Zuordnung, Größe, Auswahl */
  /* 8.0.163: Größe der Gegner im Spiel - je Art ein Regler (50-200 %), gilt in allen Leveln */
  function karteHuepfenGegner() {
    const box = el("div", { class: "eh-liste" });
    const ARTEN = [["schnecke", "🐌 Schnecke"], ["biene", "🐝 Biene"], ["frosch", "🐸 Frosch"], ["igel", "🦔 Igel"], ["spuckblume", "🌻 Spuckblume"], ["samen", "🌰 Samen"]];
    hole("/api/eltern/huepfen-gegner").then(({ groessen }) => {
      box.replaceChildren(...ARTEN.map(([n, name]) => {
        /* Vorschau: das Bild im Feld (gestrichelt = ein Feld, so groß wie ein Block) */
        const bild = el("img", { class: "eh-gegner-bild", alt: "", src: `/bilder/spiele/huepfen/${n}.png` });
        const feld = el("div", { class: "eh-gegner-feld" }, bild);
        const wert = el("span", { class: "eh-gegner-wert" });
        const regler = el("input", { type: "range", min: 0.5, max: 2, step: 0.1, value: groessen[n] ?? 1, "aria-label": name + ": Größe" });
        const zeigen = () => { const f = Number(regler.value); wert.textContent = Math.round(f * 100) + " %"; bild.style.width = bild.style.height = (f * 100) + "%"; };
        regler.addEventListener("input", zeigen);
        regler.addEventListener("change", async () => {
          try { await sende("/api/eltern/huepfen-gegner", { name: n, faktor: Number(regler.value) }); zeige(`${name.slice(2)}: ${wert.textContent} ✔`); }
          catch (e) { zeige(fehlerText(e), true); }
        });
        zeigen();
        return el("div", { class: "eh-reihe eng eh-gegner" }, feld, el("span", { class: "eh-gegner-name", text: name }), regler, wert);
      }));
    }).catch((e) => box.replaceChildren(hilfe("⚠️ " + fehlerText(e))));
    return karte("🐌 Franzi hüpft – Größe der Gegner",
      hilfe("Wie groß die Gegner im Spiel erscheinen – praktisch, wenn ein Bild aus einem Kachel-Set zu klein oder zu groß wirkt. " +
            "Gilt in allen Leveln, egal ob das Bild aus einem Set, einer eigenen Textur oder den Vorgaben kommt. Der gestrichelte Rahmen ist ein Feld. " +
            "Nur das Bild ändert sich – wo man den Gegner trifft, bleibt gleich."), box);
  }

  function karteHuepfenFiguren() {
    const box = el("div", { class: "eh-liste" }), kopfBox = el("div");
    let stand = { figuren: [], posen: [], aktiv: "", kind_waehlt: true };
    const bildUrl = (f, d) => `/api/huepfen/figur-bild?figur=${f.id}&datei=${d}`;
    const streifen = (f, d) => { const [b, h] = f.groessen?.[d] || [1, 1]; const n = h ? b / h : 1; return Number.isInteger(n) && n >= 2 && n <= 24 ? n : 1; };
    /* erstes Bild einer Pose (aus dem Streifen ausgeschnitten) */
    function posenBild(f, pose, hoehe = 48) {
      const c = el("canvas", { class: "eh-fig-bild", width: hoehe, height: hoehe });
      const v = f.posen?.[pose];
      if (!v) return el("span", { class: "eh-hs-leer", text: "–" });
      const img = new Image();
      img.onload = () => { const sb = img.naturalWidth / (v.dateien.length > 1 ? 1 : v.bilder), sh = img.naturalHeight, k = Math.min(hoehe / sb, hoehe / sh);
        const g = c.getContext("2d"); g.imageSmoothingEnabled = false; g.drawImage(img, 0, 0, sb, sh, (hoehe - sb * k) / 2, hoehe - sh * k, sb * k, sh * k); };
      img.src = bildUrl(f, v.dateien[0]);
      return c;
    }
    function posenEditor(f, ziel) {
      const gitter = el("div", { class: "eh-hs-gitter", hidden: true });
      const speichern = async (aenderung) => {
        try { Object.assign(f, (await sende("/api/eltern/huepfen-figur-aendern", { id: f.id, ...aenderung })).figur); zeige("Gespeichert ✔"); zeichneEditor(); }
        catch (e) { zeige(fehlerText(e), true); }
      };
      function gitterOeffnen(pose, dazu) {
        gitter.hidden = false;
        gitter.replaceChildren(el("p", { class: "eh-hilfe", text: dazu ? "Weiteres Bild für die Pose antippen:" : "Bild (oder Bildstreifen) für die Pose antippen:" }),
          ...Object.keys(f.dateien).map((d) => el("button", { type: "button", class: "eh-hs-wahl", title: f.dateien[d], onclick: () => {
            gitter.hidden = true;
            const alt = f.posen[pose];
            const neu = dazu && alt ? { dateien: [...alt.dateien, d], bilder: 1 } : { dateien: [d], bilder: streifen(f, d) };
            speichern({ posen: { ...f.posen, [pose]: neu } });
          } }, el("img", { class: "eh-hs-bild", alt: "", loading: "lazy", src: bildUrl(f, d) }))));
        gitter.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
      function zeichneEditor() {
        const groesse = el("input", { type: "range", min: 0.4, max: 3, step: 0.1, value: f.groesse || 1 });
        groesse.addEventListener("change", () => speichern({ groesse: Number(groesse.value) }));
        ziel.replaceChildren(
          zeile("Größe im Spiel", groesse),
          ...stand.posen.map(([pose, text]) => {
            const v = f.posen[pose];
            const bilder = el("input", { type: "number", min: 1, max: 24, value: v?.bilder || 1, class: "eh-zahl", title: "Bilder im Streifen", disabled: !v || v.dateien.length > 1 });
            bilder.addEventListener("change", () => speichern({ posen: { ...f.posen, [pose]: { ...v, bilder: Math.max(1, Math.min(24, Number(bilder.value) || 1)) } } }));
            return el("div", { class: "eh-reihe eng eh-hs-rolle" }, posenBild(f, pose, 40),
              el("span", { class: "eh-breit", text: text + (v ? ` · ${v.dateien.length > 1 ? v.dateien.length + " Einzelbilder" : v.bilder + " Bild(er) im Streifen"}` : "") }),
              v && v.dateien.length === 1 ? bilder : null,
              knopf("wählen", () => { gitterOeffnen(pose, false); return Promise.resolve(); }, "leise", ""),
              v ? knopf("＋", () => { gitterOeffnen(pose, true); return Promise.resolve(); }, "leise", "") : null,
              v && pose !== "stehen" ? knopf("✖", () => { const n = { ...f.posen }; delete n[pose]; return speichern({ posen: n }); }, "leise", "") : null);
          }),
          gitter);
      }
      zeichneEditor();
    }
    function zeichne() {
      kopfBox.replaceChildren(
        zeile("Im Spiel hüpft", auswahl([["", "🦘 Franzi (eingebaut)"], ...stand.figuren.map((f) => [f.id, f.name])], stand.aktiv, async (v) => {
          try { Object.assign(stand, await sende("/api/eltern/huepfen-figur-wahl", { aktiv: v })); zeige("Gespeichert ✔"); } catch (e) { zeige(fehlerText(e), true); }
        })),
        zeile("Kind darf im Spiel die Figur wechseln", schalter(stand.kind_waehlt, async (an) => {
          try { Object.assign(stand, await sende("/api/eltern/huepfen-figur-wahl", { kind_waehlt: an })); zeige("Gespeichert ✔"); } catch (e) { zeige(fehlerText(e), true); }
        })));
      box.replaceChildren(...(stand.figuren.length ? stand.figuren.map((f) => {
        const editor = el("div", { class: "eh-hs-editor", hidden: true });
        return el("div", { class: "eh-eintrag spalte" },
          el("div", { class: "eh-reihe eng" },
            el("div", { class: "eh-hs-vorschau" }, ...stand.posen.filter(([p]) => f.posen[p]).map(([p]) => posenBild(f, p))),
            el("span", { class: "eh-breit", text: `${f.name} · ${Object.keys(f.posen).length} von ${stand.posen.length} Posen` }),
            knopf("🧩 Posen", () => { editor.hidden = !editor.hidden; if (!editor.hidden) posenEditor(f, editor); return Promise.resolve(); }, "leise", ""),
            knopf("Löschen", async () => { if (!confirm(`Figur „${f.name}“ löschen?`)) return; await sende("/api/eltern/huepfen-figur-loeschen", { id: f.id }); await laden(); }, "gefahr leise", "Gelöscht ✔")),
          editor);
      }) : [hilfe("Noch keine eigene Figur – im Spiel hüpft Franzi.")]));
    }
    async function laden() {
      try { stand = await hole("/api/eltern/huepfen-figuren"); zeichne(); } catch (e) { box.replaceChildren(hilfe("⚠️ " + e.message)); }
    }
    const name = el("input", { type: "text", class: "eh-breit", placeholder: "Name (z. B. Ritterin)", maxlength: 30 });
    const datei = el("input", { type: "file", accept: ".zip,application/zip", class: "eh-datei" });
    const fortschritt = el("p", { class: "eh-hilfe" });
    datei.addEventListener("change", async () => {
      const f = datei.files?.[0];
      datei.value = "";
      if (!f) return;
      if (f.size > 60 * 1024 * 1024) { zeige("Das ZIP ist zu groß (höchstens 60 MB).", true); return; }
      fortschritt.textContent = `⏳ „${f.name}“ wird hochgeladen …`;
      try {
        const antwort = await fetch("/api/eltern/huepfen-figur?name=" + encodeURIComponent(name.value.trim() || f.name.replace(/\.zip$/i, "")), { method: "POST", body: f,
          headers: { ...anfrageKopf(false), "Content-Type": "application/zip" } });
        const d_ = await antwort.json();
        if (!antwort.ok) throw new Error(d_.fehler || "Hochladen ging nicht.");
        const alle = d_.figuren || [d_.figur];                      /* 8.0.157: Pakete mit mehreren Figuren */
        fortschritt.textContent = alle.length > 1 ? `✔ ${alle.length} Figuren angelegt: ${alle.map((x) => x.name).join(", ")} – erkannt: ${Object.keys(d_.figur.posen).join(", ")}.`
          : `✔ „${d_.figur.name}“: ${Object.keys(d_.figur.dateien).length} Bilder, erkannt: ${Object.keys(d_.figur.posen).join(", ")}.`;
        name.value = "";
        await laden();
      } catch (e) { fortschritt.textContent = ""; zeige(fehlerText(e), true); }
    });
    laden();
    return karte("🧸 Spielfigur", kopfBox,
      hilfe("Statt Franzi kann eine eigene Figur hüpfen. Zeichne sie selbst und lade ein ZIP mit PNG-Bildern hoch: " +
            "Posen Stehen, Laufen, Springen, Fallen, Jubeln. Bildstreifen (mehrere Bilder nebeneinander, z. B. Run.png) und Einzelbilder (run1.png, run2.png …) " +
            "werden an den Dateinamen erkannt (idle/stand, run/walk, jump, fall, win/happy) – danach kannst du jede Pose selbst zuordnen. Nur „Stehen“ ist Pflicht."),
      box,
      el("div", { class: "eh-feld" }, el("span", { text: "Name" }), name),
      el("div", { class: "eh-feld" }, el("span", { text: "Figur als ZIP" }), datei),
      fortschritt);
  }

  function karteHuepfenSets() {
    const box = el("div", { class: "eh-liste" }), zuordnung = el("div", { class: "eh-liste" });
    const setUrl = (s, datei) => `/api/huepfen/set-bild?set=${s.id}&datei=${datei}`;
    const setBild = (s, datei) => el("img", { class: "eh-hs-bild", alt: "", loading: "lazy", src: setUrl(s, datei) });
    /* 8.0.158: zugeordnete Bilder als laufende Vorschau (Streifen: gewählte Zahl oder erkannt) */
    const setAnim = (s, datei) => {
      const c = streifenVorschau(setUrl(s, datei), s.bilder?.[datei] || 1, { klasse: "eh-hs-bild", groesse: 40 });
      if (!s.bilder?.[datei]) bildLaden(setUrl(s, datei)).then((b) => { const n = streifenVonBild(b); if (n > 1) c.streifen.setze(setUrl(s, datei), n); }).catch(() => {});
      return c;
    };
    let stand = { sets: [], rollen: [], level_info: {} }, eigeneLevel = [];
    function rollenEditor(s, ziel) {
      const gruppen = { kachel: "Spielfeld", ding: "Gegenstände, Gegner, Ziel & Türen", deko: "Deko auf dem Boden", hinten: "Hintergrund" };   /* 8.0.158 */
      const auswahlGitter = el("div", { class: "eh-hs-gitter", hidden: true });
      let offeneRolle = null;
      const speichern = async (rollen) => {
        try { const r = await sende("/api/eltern/huepfen-set-aendern", { id: s.id, rollen }); Object.assign(s, r.set); zeige("Gespeichert ✔"); zeichneEditor(); }
        catch (e) { zeige(fehlerText(e), true); }
      };
      function gitterOeffnen(rolle) {
        offeneRolle = rolle;
        auswahlGitter.hidden = false;
        auswahlGitter.replaceChildren(el("p", { class: "eh-hilfe", text: `Bild für „${stand.rollen.find((x) => x[0] === rolle)?.[1]}“ antippen:` }),
          ...Object.keys(s.dateien).map((d) => { const b = el("button", { type: "button", class: "eh-hs-wahl" + (s.rollen[rolle] === d ? " an" : ""), title: s.dateien[d] }, setBild(s, d));
            b.addEventListener("click", () => { auswahlGitter.hidden = true; speichern({ ...s.rollen, [offeneRolle]: d }); }); return b; }));
        auswahlGitter.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
      /* 8.0.139: je Rolle ein eigenes, selbst gezeichnetes Bild hochladen */
      function rollenUpload(rolle) {
        const f = el("input", { type: "file", accept: "image/png", hidden: true, multiple: true });
        f.addEventListener("change", async () => {
          const dateien = [...(f.files || [])]; f.value = "";
          if (!dateien.length) return;
          if (dateien.some((d_) => d_.size > 1024 * 1024)) { zeige("Das Bild ist zu groß (höchstens 1 MB).", true); return; }
          try {
            const v = await dateienVorbereiten(dateien);                 /* 8.0.158: Streifen / mehrere Einzelbilder */
            Object.assign(s, (await sende("/api/eltern/huepfen-set-rollenbild", { id: s.id, rolle, daten: v.daten, bilder: v.bilder })).set);
            zeige("Bild übernommen ✔" + (v.bilder > 1 ? ` – Animation mit ${v.bilder} Bildern` : "")); zeichneEditor();
          } catch (e) { zeige(fehlerText(e), true); }
        });
        return el("label", { class: "eh-knopf leise eh-hs-upload" }, "⬆ Eigenes Bild", f);
      }
      function zeichneEditor() {
        const himmel = (i) => { const f = el("input", { type: "color", value: s.himmel[i] });
          f.addEventListener("change", async () => { const h = [...s.himmel]; h[i] = f.value;
            try { Object.assign(s, (await sende("/api/eltern/huepfen-set-aendern", { id: s.id, himmel: h })).set); zeige("Gespeichert ✔"); } catch (e) { zeige(fehlerText(e), true); } }); return f; };
        ziel.replaceChildren(
          zeile("Himmel oben / unten", himmel(0), himmel(1)),
          ...Object.entries(gruppen).flatMap(([g, titel]) => [el("h4", { class: "eh-hs-gruppe", text: titel }),
            ...stand.rollen.filter((x) => x[2] === g).map(([rolle, text]) => el("div", { class: "eh-reihe eng eh-hs-rolle" },
              s.rollen[rolle] ? setAnim(s, s.rollen[rolle]) : el("span", { class: "eh-hs-leer", text: "–" }),
              el("span", { class: "eh-breit", text }),
              s.rollen[rolle] && g !== "hinten" ? streifenWahl(setUrl(s, s.rollen[rolle]), s.bilder?.[s.rollen[rolle]] || null, async (n) => {   /* 8.0.158 */
                try { Object.assign(s, (await sende("/api/eltern/huepfen-set-aendern", { id: s.id, bilder: { [s.rollen[rolle]]: n } })).set); zeige("Gespeichert ✔"); zeichneEditor(); }
                catch (e) { zeige(fehlerText(e), true); }
              }, { auto: true }) : null,
              rollenUpload(rolle),
              Object.keys(s.dateien).length ? knopf("wählen", () => { gitterOeffnen(rolle); return Promise.resolve(); }, "leise", "") : null,
              s.rollen[rolle] ? knopf("✖", () => { const n = { ...s.rollen }; delete n[rolle]; return speichern(n); }, "leise", "") : null))]),
          auswahlGitter);
      }
      zeichneEditor();
    }
    function zeichne() {
      box.replaceChildren(...(stand.sets.length ? stand.sets.map((s) => {
        const editor = el("div", { class: "eh-hs-editor", hidden: true });
        const vorschau = el("div", { class: "eh-hs-vorschau" }, ...["gras", "erde", "block", "steg", "baum", "busch"].filter((r) => s.rollen[r]).map((r) => setBild(s, s.rollen[r])));
        return el("div", { class: "eh-eintrag spalte" },
          el("div", { class: "eh-reihe eng" }, vorschau,
            el("span", { class: "eh-breit", text: `${s.name} · ${Object.keys(s.dateien).length} Bilder · ${Object.keys(s.rollen).length} zugeordnet` +
              (Object.keys(s.rollen).length ? "" : " ⚠️ noch nichts zugeordnet – das Spiel zeigt die Vorgaben") }),
            knopf("🧩 Zuordnen", () => { editor.hidden = !editor.hidden; if (!editor.hidden) rollenEditor(s, editor); return Promise.resolve(); }, "leise", ""),
            knopf("Löschen", async () => { if (!confirm(`Kachel-Set „${s.name}“ löschen?`)) return; await sende("/api/eltern/huepfen-set-loeschen", { id: s.id }); await laden(); }, "gefahr leise", "Gelöscht ✔")),
          editor);
      }) : [hilfe("Noch kein Kachel-Set. Leg eins an und lade deine eigenen Bilder hoch.")]));
      const setWahl = (schluessel) => {
        const aktuell = stand.level_info[schluessel]?.set || "";
        const w = auswahl([["", "ohne Set (Vorgaben)"], ...stand.sets.map((s) => [s.id, s.name])], aktuell, async (v) => {
          try { stand.level_info = (await sende("/api/eltern/huepfen-level-set", { level: schluessel, set: v })).level_info; zeige("Gespeichert ✔"); }
          catch (e) { zeige(fehlerText(e), true); }
        });
        return w;
      };
      zuordnung.replaceChildren(
        ...EINGEBAUTE_LEVEL.map((n, i) => zeile(n, setWahl("eingebaut-" + i))),
        ...eigeneLevel.map((l) => zeile("🎨 " + l.name, setWahl(l.datei, false))));
    }
    async function laden() {
      try {
        stand = await hole("/api/eltern/huepfen-sets");
        eigeneLevel = (await hole("/api/eltern/huepfen-level")).level.filter((l) => l.karte);
        zeichne();
      } catch (e) { box.replaceChildren(hilfe("⚠️ " + e.message)); }
    }
    const name = el("input", { type: "text", class: "eh-breit", placeholder: "Name der Welt (z. B. Frühling)", maxlength: 40 });
    const datei = el("input", { type: "file", accept: ".zip,application/zip", class: "eh-datei" });
    const fortschritt = el("p", { class: "eh-hilfe" });
    datei.addEventListener("change", async () => {
      const f = datei.files?.[0];
      datei.value = "";
      if (!f) return;
      if (f.size > 150 * 1024 * 1024) { zeige("Das ZIP ist zu groß (höchstens 150 MB).", true); return; }
      fortschritt.textContent = `⏳ „${f.name}“ wird hochgeladen und ausgepackt (${Math.round(f.size / 1024 / 1024)} MB) …`;
      try {
        const antwort = await fetch("/api/eltern/huepfen-set?name=" + encodeURIComponent(name.value.trim()), { method: "POST", body: f,
          headers: { ...anfrageKopf(false), "Content-Type": "application/zip" } });
        const d_ = await antwort.json();
        if (!antwort.ok) throw new Error(d_.fehler || "Hochladen ging nicht.");
        const zu = Object.keys(d_.set.rollen || {}).length;                /* 8.0.158: nach Dateinamen zugeordnet */
        fortschritt.textContent = `✔ „${d_.set.name}“: ${Object.keys(d_.set.dateien).length} Bilder` +
          (zu ? ` – ${zu} davon nach dem Dateinamen schon zugeordnet; den Rest unter „🧩 Zuordnen“.` : " – jetzt unter „🧩 Zuordnen“ die Bilder den Rollen zuordnen.");
        name.value = "";
        await laden();
      } catch (e) { fortschritt.textContent = ""; zeige(fehlerText(e), true); }
    });
    laden();
    /* 8.0.139: leeres Set - danach je Rolle ein eigenes Bild */
    const leerKnopf = knopf("＋ Neue Welt aus eigenen Bildern", async () => {
      const r = await sende("/api/eltern/huepfen-set-leer", { name: name.value.trim() });
      name.value = ""; await laden();
      zeige(`„${r.set.name}“ angelegt – unter „🧩 Zuordnen“ lädst du für jede Rolle dein Bild hoch.`);
    }, "", "Angelegt ✔");
    return karte("🗂️ Franzi hüpft – Kachel-Sets",
      hilfe("Ein Kachel-Set ist das Aussehen einer Welt (Frühling, Wolken, Höhle …) – aus deinen eigenen, selbst gezeichneten Bildern. " +
            "Leg eine neue Welt an und lade unter „🧩 Zuordnen“ für jede Rolle (Boden, Block, Steg, Baum, Hintergrund …) ein PNG hoch. " +
            "Hast du viele Bilder, geht auch ein ZIP mit allen PNGs auf einmal: Heißen die Dateien wie die Rollen (Gras.png, Stacheln.png, Schlüssel.png …, " +
            "auch englisch wie spikes oder key), ordnet das Set sie selbst zu; den Rest tippst du je Rolle an. Bildstreifen laufen als Animation. " +
            "Die Bilder bleiben auf dem Fernseher. Unten wählst du für jedes Level ein Set – Rollen ohne Bild zeichnet das Spiel selbst."),
      el("div", { class: "eh-feld" }, el("span", { text: "Name" }), name),
      el("div", { class: "eh-reihe eng" }, leerKnopf),
      el("details", { class: "eh-hl-import" }, el("summary", { text: "Viele Bilder auf einmal (ZIP mit PNGs)" }),
        el("div", { class: "eh-feld" }, el("span", { text: "ZIP-Datei" }), datei)),
      fortschritt, box,
      el("h4", { class: "eh-hs-gruppe", text: "Welches Set für welches Level?" }),
      hilfe("Ohne Set: Wiese und Wald nehmen die Texturen der Texturen-Seite, Höhle und Wolken zeichnen ihre eigene Welt (und nehmen nur deine hochgeladenen Bilder)."),
      zuordnung);
  }

  /* 8.0.105: ein Level am Handy/PC durchspielen - dasselbe Spiel wie am Fernseher, Steuerung per Tipp-Knöpfen oder Tastatur */
  async function levelTesten(l) {   /* 8.0.120: l = null spielt alle Welten */
    const { default: huepfen } = await import("./spiele/huepfen.js");
    const box = el("div", { class: "eh-spieltest-box" });
    const schicht = el("div", { class: "eh-spieltest", role: "dialog", "aria-label": "Level testen" }, box);
    let spiel = null;
    const taste = (t) => { if (!spiel?.taste(t) && (t === "Escape" || t === "Backspace")) zu(); };
    const tasten = (e) => {
      if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Enter", " ", "Escape"].includes(e.key)) { e.preventDefault(); taste(e.key); }
    };
    function zu() { spiel?.schliesse(); document.removeEventListener("keydown", tasten); schicht.remove(); }
    const tipp = (text, t, titel) => { const b = el("button", { type: "button", class: "eh-spieltest-knopf", text, title: titel });
      b.addEventListener("pointerdown", (e) => { e.preventDefault(); taste(t); }); return b; };
    schicht.append(el("div", { class: "eh-spieltest-leiste" },
      tipp("◀", "ArrowLeft", "nach links / anhalten"), tipp("▶", "ArrowRight", "nach rechts / anhalten"),
      tipp("⤒", "Enter", "springen / paddeln"), tipp("↑", "ArrowUp", "Leiter hoch (sonst springen)"), tipp("⤓", "ArrowDown", "Leiter runter / Portal schießen"), el("button", { type: "button", class: "eh-spieltest-knopf", text: "Ende", title: "Test beenden", onclick: () => zu() })));   /* 8.0.126: sofort zu (nicht erst ins Welt-Menü) */
    document.body.append(schicht);
    document.addEventListener("keydown", tasten);
    spiel = huepfen.oeffne(box, l ? { testLevel: { name: l.name, karte: l.karte, eigen: l.eigen || {}, ebenen: l.ebenen || {}, set: l.set || "" } } : { hole });
  }

  /* 6.9.42: eigene Hintergründe - hochladen oder aus einem FileBrowser-Ordner übernehmen, je Farbe wählen */
  function karteHintergruende() {
    const ds = d.design;
    ds.hintergruende = ds.hintergruende || {};
    const box = el("div");
    const neuLaden = async () => { d.hintergruende = (await hole("/api/eltern/daten")).hintergruende; zeichneBox(); };
    const bildName = (n) => `Bild ${d.hintergruende.indexOf(n) + 1}`;
    function zeichneBox() {
      const galerie = el("div", { class: "eh-hg-galerie" }, ...(d.hintergruende || []).map((n) => el("figure", { class: "eh-hg", "data-datei": n },
        el("img", { src: "/api/hintergrund?datei=" + n, alt: bildName(n), loading: "lazy" }),
        el("figcaption", {}, el("span", { text: bildName(n) }), knopf("Löschen", async () => {
          if (!confirm(`${bildName(n)} löschen?`)) return;
          await sende("/api/eltern/hintergrund-loeschen", { datei: n });
          for (const [k, v] of Object.entries(ds.hintergruende)) if (v === n) delete ds.hintergruende[k];
          await neuLaden();
        }, "gefahr leise", "Gelöscht ✔")))));
      const wahl = el("div", { class: "eh-liste eh-hg-wahl" }, ...ds.alle.filter((x) => ds.erlaubt.includes(x.id)).map((x) =>
        zeile(x.name, auswahl([["", "Gezeichnetes Motiv"], ...(d.hintergruende || []).map((n) => [n, bildName(n)])], ds.hintergruende[x.id] || "", (v) => {
          if (v) ds.hintergruende[x.id] = v; else delete ds.hintergruende[x.id];
          designSpeichern({ sofort: true });
        }))));
      box.replaceChildren(d.hintergruende?.length ? galerie : hilfe("Noch keine eigenen Bilder."),
                          d.hintergruende?.length ? el("h4", { text: "Welches Bild zu welcher Farbe?" }) : "",
                          d.hintergruende?.length ? wahl : "");
    }
    zeichneBox();
    const datei = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", class: "eh-datei" });
    datei.addEventListener("change", () => {
      const f = datei.files?.[0];
      if (!f) return;
      if (f.size > 6 * 1024 * 1024) { zeige("Das Bild ist zu groß (höchstens 6 MB).", true); datei.value = ""; return; }
      const leser = new FileReader();
      leser.onload = async () => {
        try { await sende("/api/eltern/hintergrund", { daten: leser.result }); zeige("Bild hochgeladen ✔"); await neuLaden(); }
        catch (e) { zeige(fehlerText(e), true); }
        datei.value = "";
      };
      leser.readAsDataURL(f);
    });
    /* aus einem FileBrowser-Ordner */
    const ordnerListe = el("div", { class: "eh-liste" });
    const ordnerLaden = () => {
      if (!ds.hintergrund_ordner) { ordnerListe.replaceChildren(); return Promise.resolve(); }
      return hole("/api/eltern/hintergrund-ordner").then((r) => ordnerListe.replaceChildren(...(r.bilder.length ? r.bilder.map((pfad) =>
        zeile(pfad, knopf("Übernehmen", async () => { await sende("/api/eltern/hintergrund-aus-ordner", { pfad }); await neuLaden(); }, "leise", "Übernommen ✔")))
        : [hilfe("Im Ordner sind keine Bilder (PNG, JPEG, WebP).")])))
        .catch((e) => ordnerListe.replaceChildren(hilfe("⚠️ " + e.message)));
    };
    ordnerLaden();
    return karte("🖼️ Eigene Hintergründe",
      hilfe("Eigene Bilder statt des gezeichneten Motivs – je Farbe wählbar. Am besten 1920 × 1080 Pixel (Querformat), höchstens 6 MB. " +
            "Das Kind wählt weiter seine Farbe unter „Gestalten“; zu der Farbe erscheint dann euer Bild."),
      el("div", { class: "eh-feld" }, el("span", { text: "Bild hochladen" }), datei),
      box,
      el("details", { class: "eh-mehr" }, el("summary", { text: "Aus einem FileBrowser-Ordner übernehmen" }),
        hilfe("Bilder aus dem Hintergrund-Ordner einzeln übernehmen – sie werden auf den Fernseher kopiert."),
        ordnerFeld("hintergruende", "Hintergrund-Ordner"), ordnerListe));
  }

  /* 8.0.42: jede Funktion per Knopf am Fernseher starten (zählt nie zur Zeit; STOP am Fernseher beendet den Test) */
  function karteTesten() {
    const t = (was, text) => knopf(text, () => sende("/api/eltern/test", { was }), "schnell", "Läuft am TV ✔");
    return karte("🧪 Am Fernseher testen",
      hilfe("Startet die Funktion sofort am Fernseher – zum Ausprobieren, ohne auf die Uhrzeit zu warten. Sonnenaufgänge laufen im " +
            "Schnelldurchlauf (1 Minute). Eine Taste am Fernseher beendet den Test."),
      el("h4", { text: "Morgens" }),
      el("div", { class: "eh-reihe" }, t("sonne-huegel", "🌄 Sonnenaufgang Hügel"), t("sonne-ostsee", "🌊 Sonnenaufgang Ostsee"), t("sonne-wald", "🌲 Sonnenaufgang Wald")),
      el("h4", { text: "Abends und Ruhe" }),
      el("div", { class: "eh-reihe" }, t("nacht", "🌙 Nachtruhe-Frage"), t("nachtbitte", "🥱 Franzi bittet um Ruhe"), t("gute-nacht", "🎧 Gute Nacht"), t("schoner", "😴 Bildschirmschoner"), t("pause", "🤸 Bewegungspause")),
      el("h4", { text: "Franzi" }),
      el("div", { class: "eh-reihe" }, t("franzi-reise", "✈️ Franzi auf Reise schicken (Postkarte)")),   /* 8.0.51 */
      el("h4", { text: "Fernseher" }),
      el("div", { class: "eh-reihe" }, t("tv-an", "📺 TV an"), t("tv-aus", "📴 TV aus"), t("hinweis", "📣 Test-Hinweis"), t("startseite", "🏠 Zur Startseite")),
      karteLeistung());
  }

  /* 8.0.74: Leistung am Gerät messen (CPU je Chromium-Teil, Neuzeichnen der Seite) und Chromium-Schalter zum Gegenprüfen */
  function karteLeistung() {
    const box = el("div", { class: "eh-liste" });
    const zeigen = async () => {
      let m = [];
      try { m = (await hole("/api/eltern/leistung")).messungen || []; } catch (_) { /* leer */ }
      box.replaceChildren(...(m.length ? m.map((x) => {
        const cpu = x.cpu || {}, sp = x.seite || {};
        const summe = Object.values(cpu).reduce((a, b) => a + b, 0);
        return el("div", { class: "eh-eintrag spalte" },
          el("b", { text: `${(x.zeit || "").replace("T", " ").slice(0, 16)} · Chromium gesamt ${summe.toFixed(0)} % CPU` +
                          (x.barrierefreiheit_aus ? " · Barrierefreiheit aus" : "") }),
          el("small", { text: `Seite ${cpu.renderer ?? "–"} % · Grafik ${cpu.gpu ?? "–"} % · Browser ${cpu.browser ?? "–"} % · andere ${cpu.andere ?? "–"} %` }),
          el("small", { text: `In ${x.sekunden} s: ${sp.LayoutCount ?? "–"}× Layout, ${sp.RecalcStyleCount ?? "–"}× Stil, Skript ${sp.ScriptDuration ?? "–"} s · ` +
                              `Last ${(x.last || []).join(" / ") || "–"} · ${x.temperatur ?? "–"} °C` + (x.start_ms ? ` · Start ${x.start_ms} ms` : "") }),
          x.fehler ? el("small", { text: "⚠️ " + x.fehler }) : null,
          el("small", { class: "leise", text: x.adresse || "" }));
      }) : [hilfe("Noch keine Messung.")]));
    };
    const cr = Object.assign({ barrierefreiheit_aus: true, aufloesung: "720p" }, d.einstellungen.chromium || {});   /* 8.0.80/8.0.81 */
    zeigen();
    return karte("📈 Leistung am Fernseher",
      hilfe("Misst 30 Sekunden lang, wie viel Rechenzeit Chromium am Fernseher braucht – am besten auf der ruhenden Startseite. " +
            "Ziel: zusammen unter 10 %. Das Ergebnis erscheint hier nach etwa 35 Sekunden."),
      el("div", { class: "eh-reihe" },
        knopf("📈 Leistung 30 s messen", () => sende("/api/eltern/test", { was: "leistung" }).then(() => setTimeout(zeigen, 36000)), "schnell", "Misst … ✔"),
        knopf("Ergebnisse neu laden", () => zeigen(), "leise", "")),
      zeile("Chromium sparsam: Barrierefreiheit aus (Vorgabe seit 8.0.80)", schalter(cr.barrierefreiheit_aus, (an) => {
        d.einstellungen.chromium = { ...cr, barrierefreiheit_aus: an };
        cr.barrierefreiheit_aus = an;
        einstellung("chromium", d.einstellungen.chromium, { sofort: true });
      })),
      hilfe("Bildausgabe 720p/1080p: Gerät → „🖥️ Bild & Auflösung“ (8.0.257)."),
      hilfe("Raspberry Pi OS schaltet in Chromium eine Hilfe für Bildschirmleser fest ein; sie steht im Verdacht, die Startseite " +
            "am Pi zu bremsen. Der Schalter hebt das für den Fernseher auf – Chromium startet dafür einmal neu (die Startseite ist " +
            "gleich wieder da). Vorher und nachher messen."),
      box);
  }

  /* 8.0.43: Franzi-Testumgebung - nur zum Ansehen (Stimmung, Farbe, Kleidung, Raum, Größe), nichts wird gespeichert */
  const FT_NAMEN = { froh: "froh", hallo: "winkt", jubel: "jubelt", staunen: "staunt", schlaf: "schläft", muede: "müde", verliebt: "verliebt",
                     frech: "frech", schwindelig: "schwindelig", grummelig: "grummelig", genervt: "genervt", traurig: "traurig" };
  const FT_RAEUME = [["raum-1", "Kinderzimmer"], ["raum-2", "Sonnenzimmer"], ["raum-3", "Proberaum"], ["raum-garten", "Garten"],
                     ["raum-kueche", "Küche"], ["raum-spiel", "Spielzimmer"]];
  /* 8.0.59: Raum-Kennung am TV -> Bild (wie RAUM_BILDER in franzi-raum.js), Stimmung -> Gesicht (wie GESICHT in franzi.js) */
  const FT_RAUM_BILD = { "raum-zimmer": "raum-1", "raum-hell": "raum-2", "raum-probe": "raum-3", "raum-garten": "raum-garten", "raum-kueche": "raum-kueche", "raum-spiel": "raum-spiel" };
  const FT_GESICHT = { froehlich: "froh", anhaenglich: "verliebt", muede: "muede", schlaefrig: "schlaf", vertraeumt: "schlaf", hungrig: "traurig",
                       schmutzig: "traurig", gelangweilt: "traurig", trotzig: "grummelig", genervt: "genervt", grummelig: "grummelig", stolz: "jubel",
                       neugierig: "froh", gestresst: "schwindelig", krank: "muede", aufgedreht: "frech", verschlafen: "muede", kuschelig: "verliebt", unterwegs: "froh", bockig: "grummelig", traurig: "traurig" };
  function karteFranziTest() {
    const z = { stimmung: "froh", farbe: "grau", raum: "raum-1", groesse: "", nacht: false, kleidung: new Set(), zustand: "" };
    /* 8.0.113: Zustände aus Block 7 zum Ansehen (Schlafen, Wehwehchen, Bedürfnisse, Trick) */
    const ZUSTAENDE = [["", "normal"], ["schlaf", "schläft"], ["schnupfen", "Schnupfen 🤧"], ["bauchweh", "Bauchweh 🤢"], ["hunger", "Hunger (grrr…)"],
                       ["schmutz", "schmutzig"], ["muede", "müde (*gähn*)"], ["herzen", "rundum glücklich 💛"], ["trick", "zeigt einen Trick 🤸"]];
    const ZUSTAND_TEXT = { schnupfen: "🤧 Hatschi!", bauchweh: "🤢 Aua …", hunger: "🍽️ grrr…", muede: "*gähn*", herzen: "💛 💛 💛", trick: "🤸", schlaf: "z z Z" };
    const buehne = el("div", { class: "eh-ft-buehne" });
    const zeichne = () => {
      const sachen = {};
      for (const id of z.kleidung) { const k = FRANZI_KLEIDUNG[id]; if (k && k[0] !== "farbe" && k[0] !== "groesse") sachen[k[0]] = k[1]; }
      sachen.farbe = z.farbe;
      if (z.groesse) sachen.groesse = z.groesse;
      buehne.style.backgroundImage = `url("/bilder/raeume/${z.raum}.jpg")`;
      const gesicht = z.zustand === "schlaf" ? "schlaf" : ["schnupfen", "bauchweh", "muede"].includes(z.zustand) ? "muede" : z.zustand === "herzen" ? "verliebt" : z.stimmung;
      buehne.className = "eh-ft-buehne" + (z.nacht || z.zustand === "schlaf" ? " nacht" : "") + (z.zustand ? " eh-ft-" + z.zustand : "");
      buehne.replaceChildren(franziFigur(gesicht, "fz-figur eh-ft-figur", z.zustand === "schlaf" ? { farbe: z.farbe } : sachen),
                             z.zustand === "schmutz" ? el("div", { class: "eh-ft-flecken" }, el("i"), el("i"), el("i")) : "",
                             ZUSTAND_TEXT[z.zustand] ? el("div", { class: "eh-ft-blase", text: ZUSTAND_TEXT[z.zustand] }) : "");
    };
    const kleider = Object.keys(FRANZI_KLEIDUNG).filter((id) => !["farbe", "groesse"].includes(FRANZI_KLEIDUNG[id][0]));
    zeichne();
    /* 8.0.59: groß wie am Fernseher - Bühne über die ganze Breite, Vollbild per Knopf; „wie gerade am TV“ übernimmt den echten Stand */
    const gross = knopf("🖥️ Groß wie am Fernseher", () => (buehne.requestFullscreen ? buehne.requestFullscreen() : Promise.resolve()), "leise", "");
    const echt = knopf("📺 Wie Franzi gerade am Fernseher ist", () => hole("/api/eltern/franzi-jetzt").then((f) => {
      z.stimmung = FT_GESICHT[f.stimmung] || "froh"; z.farbe = f.farbe || "grau"; z.raum = FT_RAUM_BILD[f.raum] || z.raum; z.groesse = f.groesse || "";
      z.kleidung = new Set(f.kleidung || []); zeichne(); zeige(`Franzi ist gerade ${({ froehlich: "fröhlich", anhaenglich: "verschmust", muede: "müde", schlaefrig: "schläfrig", vertraeumt: "verträumt", hungrig: "hungrig", schmutzig: "schmutzig", gelangweilt: "gelangweilt", trotzig: "trotzig", genervt: "genervt", grummelig: "grummelig", stolz: "stolz", neugierig: "neugierig", gestresst: "gestresst", krank: "krank", aufgedreht: "aufgedreht", verschlafen: "verschlafen", kuschelig: "kuschelig", unterwegs: "auf Reise", bockig: "bockig", traurig: "traurig" })[f.stimmung] || f.stimmung}`);
    }), "leise", "");
    return karte("🐾 Franzi ansehen und testen",
      hilfe("So sieht Franzi am Fernseher aus. Hier könnt ihr alles durchprobieren – an der echten Franzi ändert sich nichts."),
      buehne, el("div", { class: "eh-reihe" }, gross, echt),
      zeile("Stimmung", auswahl(FRANZI_STIMMUNGEN.map((s) => [s, FT_NAMEN[s] || s]), z.stimmung, (v) => { z.stimmung = v; zeichne(); })),
      zeile("Farbe", auswahl(FRANZI_FARBEN_LISTE.map((f) => [f, f]), z.farbe, (v) => { z.farbe = v; zeichne(); })),
      zeile("Raum", auswahl(FT_RAEUME, z.raum, (v) => { z.raum = v; zeichne(); })),
      zeile("Größe", auswahl([["", "klein (Start)"], ["1", "gewachsen (ab Level 25)"]], z.groesse, (v) => { z.groesse = v; zeichne(); })),
      zeile("Nacht", schalter(false, (an) => { z.nacht = an; zeichne(); })),
      zeile("Zustand", auswahl(ZUSTAENDE, "", (v) => { z.zustand = v; zeichne(); })),
      el("h4", { text: "Kleidung" }),
      el("div", { class: "eh-chips" }, ...kleider.map((id) => {
        const b = el("button", { class: "eh-chip", type: "button", text: id.replace(/^kleid-/, "") });
        b.addEventListener("click", () => { z.kleidung.has(id) ? z.kleidung.delete(id) : z.kleidung.add(id); b.classList.toggle("an", z.kleidung.has(id)); zeichne(); });
        return b;
      })));
  }

  /* 8.0.65: Motivation - Franzis Tagesaufgaben, Schatztruhe der Woche, frühere Erinnerungen, Lern-Sticker */
  function karteMotivation() {
    const m = d.einstellungen.motivation = Object.assign({ aktiv: false, ziel: 20, belohnung_sterne: 5, belohnung_geschenk: false,
                                                           belohnung_text: "", serie_tage: 0, serie_sterne: 3 }, d.einstellungen.motivation || {});
    const speichernM = (opt) => einstellung("motivation", m, opt);
    return karte("⭐ Aufgaben des Tages und Schatztruhe",
      zeile("Einschalten", schalter(m.aktiv, (an) => { m.aktiv = an; speichernM({ sofort: true }); })),
      zeile("Schatztruhe: Ziel der Woche", zahl(m.ziel, 5, 200, (v, i) => { m.ziel = v; speichernM({ feld: i }); }), el("small", { text: "Punkte" })),
      /* 8.0.84: was in der Truhe steckt - frei kombinierbar */
      el("h4", { text: "🧰 In der Truhe" }),
      zeile("Diamanten", zahl(m.belohnung_sterne, 0, 50, (v, i) => { m.belohnung_sterne = v; speichernM({ feld: i }); }), el("small", { text: "💎" })),
      d.franzi?.aktiv ? zeile("Überraschung für Franzi (ihr Wunsch, sonst etwas Neues aus dem Shop)",
        schalter(m.belohnung_geschenk, (an) => { m.belohnung_geschenk = an; speichernM({ sofort: true }); })) : null,
      el("div", { class: "eh-feld" }, el("span", { text: "Eigene Belohnung (z. B. „Eis essen mit Papa“, „Kinoabend“)" }),
        eingabe(m.belohnung_text, (v, i) => { m.belohnung_text = v; speichernM({ feld: i }); },
          { type: "text", maxlength: 60, placeholder: "leer = keine", class: "eh-breit" })),
      hilfe("Die eigene Belohnung steht am Fernseher in der Truhe; wenn sie aufgeht, bekommt ihr eine Telegram-Nachricht zum Einlösen."),
      el("h4", { text: "🔥 Serien-Belohnung" }),
      el("div", { class: "eh-feld" }, el("span", { text: "Alle … Tage am Stück alles geschafft" }),
        segment([[0, "aus"], [3, "3"], [5, "5"], [7, "7"], [14, "14"]], m.serie_tage, (w) => { m.serie_tage = w; speichernM({ sofort: true }); zeichne(); })),
      m.serie_tage ? zeile("dafür Diamanten", zahl(m.serie_sterne, 0, 20, (v, i) => { m.serie_sterne = v; speichernM({ feld: i }); }), el("small", { text: "💎" })) : null,
      hilfe("Jeden Tag stellt Franzi bis zu drei kleine Aufgaben – immer eine Lernrunde, dazu z. B. einen Lesetext, eine Mein-Tag-Liste, " +
            "den Ranzen packen oder Franzi versorgen. Erledigt wird automatisch, sobald es geschafft ist; jede Aufgabe gibt Diamanten, " +
            "alles geschafft verlängert die Serie 🔥. Einmal in der Woche darf ein Tag fehlen, ohne dass die Serie reißt. Den Ranzen bis 18 Uhr gepackt: Extra-Diamanten (Franzi erinnert um 17 Uhr, ans Lernen um 16 Uhr)."),
      hilfe("Schatztruhe der Woche: Lernrunde und Lesetext zählen je 2 Punkte, jede Aufgabe 1 Punkt. Ist das Ziel erreicht, geht die Truhe " +
            "am Sonntag (ab 9 Uhr) auf und bringt alles, was ihr oben „In der Truhe“ eingestellt habt. Lern-Sticker im Album zeigen, wie fleißig gelernt wurde (10, 50, 100 Runden, Tage am Stück …). " +
            "Am Fernseher stehen sie in „Heute für dich“."));
  }

  function karteDesign() {
    const ds = d.design;
    const speichernD = (opt) => designSpeichern(opt);
    const liste = el("div", { class: "eh-liste" }, ...ds.alle.map((x) => zeile(`${x.name}${x.hell ? " (hell)" : ""}`,
      schalter(ds.erlaubt.includes(x.id), (an, c) => {
        const neu = an ? [...ds.erlaubt, x.id] : ds.erlaubt.filter((y) => y !== x.id);
        if (!neu.length) { c.checked = true; zeige("Mindestens ein Design muss bleiben.", true); return; }
        ds.erlaubt = ds.alle.map((y) => y.id).filter((y) => neu.includes(y));
        speichernD({ sofort: true });
      }))));
    /* 8.0.316: Ansichten (Konsole, Studio, Kino, Bühne) ein- und ausschalten - alte, nicht mehr wirksame (Seitenleiste,
       Karussell) fallen beim Speichern weg */
    const wirksam = (ds.alle_ansichten || []).map((y) => y.id);
    const ansichten = el("div", { class: "eh-liste" }, ...(ds.alle_ansichten || []).map((x) => zeile(x.name,
      schalter(ds.ansichten.includes(x.id), (an, c) => {
        const neu = an ? [...ds.ansichten, x.id] : ds.ansichten.filter((y) => y !== x.id);
        if (!wirksam.some((y) => neu.includes(y))) { c.checked = true; zeige("Mindestens eine Ansicht muss bleiben.", true); return; }
        ds.ansichten = wirksam.filter((y) => neu.includes(y));
        speichernD({ sofort: true });
      }))));
    return karte("🎨 Themes der Startseite",
      hilfe("Am Fernseher wählt das Kind unter „Gestalten“ das Theme und bis zu 6 Lieblinge. Hier legt ihr fest, welche Themes es gibt. " +
            "Spiele, Player und der Elternbereich bleiben immer dunkel."),
      el("h4", { text: "Themes" }),
      liste,
      el("h4", { text: "Ansichten" }),
      hilfe("Der Aufbau der Startseite (Gestalten → „Ansicht“). Bedienung ist überall gleich: Pfeile, OK, STOP."),
      ansichten,

      /* 8.0.41: ohne helle Farben gibt es keine Abend-Automatik mehr (Themes bleiben abends gleich) */

      hilfe("Wie viel sich bewegt (Animationen): Gerät → „🖥️ Bild & Auflösung“ (8.0.257)."));
  }

  function karteWetter() {
    const w = d.wetter;
    const speichernW = (opt) => einstellung("wetter", { aktiv: w.aktiv, ort: w.ort, kopf: w.kopf, draussen: w.draussen }, opt);
    const ortText = el("b", { text: w.ort ? w.ort.name : "noch keiner" });
    const treffer = el("div", { class: "eh-liste" });
    const such = el("input", { type: "search", placeholder: "Ort oder PLZ", class: "eh-breit", maxlength: 60 });
    const suchen = async () => {
      const { orte } = await hole("/api/eltern/wetter/orte?q=" + encodeURIComponent(such.value.trim()));
      treffer.replaceChildren(...(orte.length ? orte.map((o) => {
        const k = el("button", { type: "button", class: "eh-knopf leise", text: `${o.name}${o.zusatz ? " – " + o.zusatz : ""}` });
        k.addEventListener("click", () => { w.ort = { name: o.name, lat: o.lat, lon: o.lon }; ortText.textContent = o.name; treffer.replaceChildren();
                                           speichernW({ sofort: true }); });
        return k;
      }) : [hilfe("Nichts gefunden.")]));
    };
    such.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); suchen().catch((f) => zeige(f.message, true)); } });
    const j = w.jetzt || {};
    return karte("🌤️ Wetter",
      hilfe("Vorhersage von Open-Meteo, ohne Konto und ohne Schlüssel, mit denselben Regen-Regeln wie im Familien Dashboard. " +
            "Der Fernseher fragt höchstens alle 30 Minuten nach, nur für den Ort, den ihr hier eintragt."),
      el("div", { class: "eh-feld" }, el("span", {}, "Ort: ", ortText)),
      el("div", { class: "eh-reihe eh-suche" }, such, knopf("Suchen", suchen, "", "")),
      treffer,
      zeile("Wetter einschalten", schalter(w.aktiv, (an, c) => {
        if (an && !w.ort) { c.checked = false; zeige("Bitte zuerst einen Ort suchen und antippen.", true); return; }
        w.aktiv = an; speichernW({ sofort: true }); })),
      zeile("Oben auf der Startseite zeigen", schalter(w.kopf, (an) => { w.kopf = an; speichernW({ sofort: true }); })),
      zeile("Draußen-Spiele vorschlagen, wenn es trocken ist", schalter(w.draussen, (an) => { w.draussen = an; speichernW({ sofort: true }); })),
      j.daten ? hilfe(`Jetzt: ${j.daten.symbol} ${j.daten.temp}° · ${j.daten.regen.text}`) : j.fehler ? hilfe(j.fehler) : null);
  }

  function karteSchule() {
    const sc = d.schule;
    const speichernS = (opt) => einstellung("schule", { aktiv: sc.aktiv, tv_hinweis: sc.tv_hinweis, telegram: sc.telegram,
                                                         morgen_check: sc.morgen_check, morgen_check_um: sc.morgen_check_um,
                                                         klang: sc.klang, klang_morgen: sc.klang_morgen }, opt);
    const st = sc.stand || {};
    const an = (feld) => schalter(sc[feld], (x) => { sc[feld] = x; speichernS({ sofort: true }); });
    return [
      karte("1. Konto verbinden",
        hilfe("Am einfachsten verbindet ihr euer Eltern-Konto. Ohne Eltern-Konto nimmt der Fernseher die Anmeldung eures Kindes; " +
              "dafür muss es in der Kachel „Klassenkiste“ einmal angemeldet sein."),
        sc.eingerichtet ? null : hilfe("⚠️ Die Kachel „Klassenkiste“ hat keine Adresse. Tragt sie unter „🧩 Apps“ ein."),
        klassenkisteKonto()),
      karte("2. Schul-Seite am Fernseher",
        el("p", { class: "eh-hilfe", text: sc.aktiv ? "Eingeschaltet." : "Ausgeschaltet. Der Schalter ist oben bei der Kachel „Schule“." }),
        hilfe("Euer Kind sieht heutige Stunden mit Ausfall und Vertretung, Hausaufgaben, Termine und Klassennachrichten. Der Fernseher hakt nichts ab und markiert nichts als gelesen."),
        st.stand ? hilfe(`Zuletzt ${st.zeit || ""}: ${st.stand.hausaufgaben.length} offene Hausaufgaben, ${st.stand.nachrichten.length} Nachrichten.` +
                         (st.stand.morgen?.satz ? " " + st.stand.morgen.satz : "") + (st.hinweis ? " (" + st.hinweis + ")" : "")) : st.fehler ? hilfe("⚠️ " + st.fehler) : null,
        sc.aktiv ? knopf("Jetzt abrufen", async () => { const r = await sende("/api/eltern/schule/abrufen", {});
          zeige(`✔ ${r.hausaufgaben} Hausaufgaben, ${r.nachrichten} Nachrichten, ${r.stunden} Stunden heute`); }, "leise", "") : null),
      karte("3. Meldungen bei Neuem",
        hilfe("Alle 15 Minuten schaut der Fernseher nach. Gemeldet werden neue Hausaufgaben, neue Klassennachrichten und Stundenausfälle oder Vertretungen, jeweils einmal."),
        zeile("Hinweis am Fernseher", an("tv_hinweis")),
        zeile("Klang", klangWahl(sc.klang, (k) => { sc.klang = k; speichernS({ sofort: true }); }, { art: "erinnerung" })),
        zeile("Telegram an die Eltern", an("telegram"))),
      karte("4. Morgen-Check am Abend",
        hilfe("Nur am Abend vor einem Schultag: erste Stunde und Hausaufgaben bis morgen."),
        zeile("Morgen-Check", an("morgen_check")),
        zeile("Uhrzeit", uhr(sc.morgen_check_um, (v, i) => { sc.morgen_check_um = v; speichernS({ feld: i }); })),
        zeile("Klang", klangWahl(sc.klang_morgen, (k) => { sc.klang_morgen = k; speichernS({ sofort: true }); }, { art: "erinnerung" }))),
    ];
  }

  function karteKinderwelten() {
    const kw = d.kinderwelten;
    const speichernK = () => einstellung("kinderwelten", { ...kw }, { sofort: true });
    const TEIL_NAMEN = [["geschichten", "📖 Geschichten"], ["buecher", "📚 Bücher (frei lesbare, kapitelweise)"], ["news", "📰 News der Familienfabrik"],
                        ["draussen", "🌳 Spiele für draußen"], ["raetsel", "🧩 Rätsel des Tages"]];   /* 8.0.52; 9.3.2: Detektivfälle schaltet ihre eigene Kachel */
    return karte("📖 Was steht in „Geschichten & Rätsel“?",
      ...TEIL_NAMEN.map(([id, name]) => zeile(name, schalter(kw[id], (an) => { kw[id] = an; speichernK(); }))));
  }

  /* v10: Jede Quelle wird beim Hinzufügen geprüft und zeigt danach, ob sie geht und was gerade drinsteht */
  function karteNews() {
    const n = d.news = { feeds: [], ...d.news }, opt = (url) => (n.optionen?.[url] || {});
    const liste = el("div", { class: "eh-news" }), ergebnis = el("div", { class: "eh-news-ergebnis", role: "status" });
    let stand = null;
    const sichern = async () => { await sende("/api/eltern/einstellungen", { einstellungen: { news: { feeds: n.feeds, optionen: n.optionen || {} } } }); };
    const setze = (url, was) => { n.optionen = { ...n.optionen, [url]: { ...opt(url), ...was } }; return sichern().then(holen); };
    const fehler = (e) => zeige(fehlerText(e), true);
    const titel = (t) => el("ul", { class: "eh-news-titel" }, ...t.map((x) => el("li", { text: x })));
    function zeichneListe() {
      liste.replaceChildren(...(n.feeds.length ? n.feeds.map((url) => {
        const s = stand?.find((x) => x.url === url), o = opt(url), host = new URL(url).hostname.replace(/^www\./, "");
        const filter = eingabe(o.filter || "", () => {}, { type: "text", maxlength: 120, class: "eh-breit", placeholder: "alles zeigen, oder z. B. bass, gitarre" });
        filter.addEventListener("change", () => setze(url, { filter: filter.value }).then(() => zeige("Gespeichert ✔")).catch(fehler));
        return el("div", { class: "eh-eintrag spalte" + (o.aus ? " eh-band-aus" : "") },
          el("div", { class: "eh-reihe" }, el("b", { class: "eh-breit", text: s?.name || host }), schalter(!o.aus, (an) => setze(url, { aus: !an }).catch(fehler)),
            knopf("🗑️", async () => { if (!confirm(`„${s?.name || host}“ entfernen?`)) return; n.feeds = n.feeds.filter((x) => x !== url); delete n.optionen?.[url]; await sichern(); await holen(); }, "", "")),
          el("p", { class: "eh-app-stand " + (!s ? "" : s.ok ? "gut" : "schlecht"), text: !s ? "⏳ Wird geprüft …" : !s.ok ? `⚠️ ${s.grund}` : s.anzahl ? `✅ ${s.anzahl} Meldungen` : "✅ Geht, aber kein Wort aus dem Filter kommt gerade vor." }),
          s?.ok && !o.aus ? titel(s.vorschau) : null,
          s?.ok ? zeile("Nur Meldungen mit diesen Wörtern", filter) : null,
          s?.mit_bild ? zeile("Bilder zeigen", schalter(o.bilder, (an) => setze(url, { bilder: an }).catch(fehler))) : null,
          el("p", { class: "eh-hilfe", text: url }));
      }) : [el("p", { class: "eh-hilfe", text: "Noch keine Quelle. Solange hier nichts steht, gibt es am Fernseher keine Kachel „Kinder-News“." })]));
    }
    async function holen() { zeichneListe(); stand = n.feeds.length ? (await hole("/api/eltern/news")).quellen : []; zeichneListe(); }
    const feld = el("input", { type: "text", class: "eh-breit", inputmode: "url", autocapitalize: "off", autocomplete: "off", spellcheck: "false", placeholder: "z. B. www.beispiel.de" });
    async function dazu(adresse) {
      if (!adresse.trim()) throw new Error("Bitte erst eine Internetadresse eintragen.");
      ergebnis.replaceChildren(el("p", { class: "eh-app-stand", text: "⏳ Ich schaue nach, ob es dort News gibt …" }));
      let e;
      try { e = (await sende("/api/eltern/news-pruefen", { adresse })).ergebnis; } catch (f) { ergebnis.replaceChildren(); throw f; }
      if (e.auswahl) {
        ergebnis.replaceChildren(el("p", { class: "eh-app-stand", text: "Diese Seite hat mehrere News-Listen. Welche soll es sein?" }),
          ...e.auswahl.map((a) => el("div", { class: "eh-eintrag" }, el("span", { class: "eh-breit" }, el("b", { text: a.name }), el("small", { text: ` Neueste Meldung: ${a.titel}` })), knopf("Diese", () => dazu(a.url), "", ""))));
        return;
      }
      if (!e.ok) { ergebnis.replaceChildren(el("p", { class: "eh-app-stand schlecht", text: `⚠️ ${e.grund}` })); return; }
      if (n.feeds.includes(e.url)) { ergebnis.replaceChildren(el("p", { class: "eh-app-stand", text: `„${e.name}“ steht schon in der Liste.` })); return; }
      if (n.feeds.length >= 10) throw new Error("Mehr als 10 Quellen gehen nicht. Bitte erst eine entfernen.");
      n.feeds = [...n.feeds, e.url];
      try { await sichern(); } catch (f) { n.feeds = n.feeds.filter((x) => x !== e.url); ergebnis.replaceChildren(); throw f; }
      feld.value = "";
      ergebnis.replaceChildren(el("p", { class: "eh-app-stand gut", text: `✅ „${e.name}“ ist dabei.` + (e.gesucht ? " Die passende Adresse habe ich selbst gefunden." : "") }));
      await holen();
    }
    const plus = knopf("Hinzufügen", () => dazu(feld.value), "haupt", "");
    feld.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); plus.click(); } });
    holen().catch(fehler);
    return karte("📰 Quellen für Kinder-News",
      hilfe("Am Fernseher stehen Überschrift und kurzer Text, ohne Links. Was in einer Quelle steht, sucht die Seite selbst aus. Schaut sie euch deshalb vorher an. Es gehen höchstens 10 Quellen. Bilder sind ab Werk aus."),
      el("p", { class: "eo-text", text: "Die normale Adresse der Internetseite genügt. FernsehFranzi sucht dort selbst nach News und sagt sofort, ob es klappt." }),
      el("div", { class: "eh-news-neu" }, feld, plus), ergebnis, liste);
  }

  /* 8.0.257: Alle Auflösungs- und Leistungs-Schalter an EINER Stelle (Wunsch Sebastian 17.12.): Geräte-Stufe als Vorlage,
     darunter die einzelnen Schalter (Bildausgabe, Animationen, YouTube auf dem Pi 3, Bildrand). */
  const STUFEN = {
    pi3: { name: "Pi 3 – sparsam", aufloesung: "720p", animation: "sparsam", text: "720p, wenig Bewegung. Flüssig auf dem Pi 3." },
    pi4: { name: "Pi 4 – ausgewogen", aufloesung: "1080p", animation: "sparsam", text: "Volles HD-Bild, wenig Bewegung." },
    pi5: { name: "Pi 5 / PC – volle Qualität", aufloesung: "1080p", animation: "hoch", text: "Volles HD-Bild, alles bewegt sich flüssig." },
  };
  function karteAufloesung() {
    const cr = d.einstellungen.chromium = Object.assign({ barrierefreiheit_aus: true, aufloesung: "720p" }, d.einstellungen.chromium || {});
    const ds = d.design;
    const y = d.youtube = d.youtube || { kategorien: [] };
    /* dasselbe Objekt wie in „Bildschirmschoner & Standby“, damit keine Karte die andere überschreibt */
    const bs = d.einstellungen.bildschirm || {};
    const b = d.einstellungen.bildschirm = Object.assign(bs, Object.assign({ schoner_min: 5, schoner_art: "bautrupp", standby_min: 0, rand_prozent: 0 }, d.bildschirm || {}, { ...bs }));
    const geraet = d.leistung || "pc";
    const empfohlen = geraet === "pi3" ? "pi3" : geraet === "pi4" ? "pi4" : "pi5";
    const aktuell = () => Object.keys(STUFEN).find((k) => STUFEN[k].aufloesung === cr.aufloesung && STUFEN[k].animation === (ds.animation || "sparsam")) || "";
    const speichernC = () => einstellung("chromium", { ...cr }, { sofort: true });
    const speichernB = () => einstellung("bildschirm", { schoner_min: b.schoner_min, schoner_art: b.schoner_art, standby_min: b.standby_min, rand_prozent: b.rand_prozent }, { sofort: true });
    const speichernY = () => speichere("youtube", () => sende("/api/eltern/einstellungen", { einstellungen: { youtube: y } }), { sofort: true });
    const box = el("div", { class: "eh-spalte" });
    const zeichneBox = () => {
      box.replaceChildren(
        el("h4", { text: "Geräte-Stufe (Vorlage)" }),
        segment(Object.entries(STUFEN).map(([k, s]) => [k, s.name + (k === empfohlen ? " ⭐" : "")]), aktuell(), (k) => {
          cr.aufloesung = STUFEN[k].aufloesung; ds.animation = STUFEN[k].animation;
          Promise.all([speichernC(), designSpeichern({ sofort: true })]).then(zeichneBox, zeichneBox);
        }),
        hilfe(`Erkannt: ${{ pi3: "Raspberry Pi 3", pi4: "Raspberry Pi 4", pi5: "Raspberry Pi 5", pc: "PC" }[geraet] || geraet} – ⭐ = empfohlen. ` +
              (aktuell() ? STUFEN[aktuell()].text : "Eigene Mischung (unten einzeln eingestellt).")),
        el("h4", { text: "Bildausgabe" }),
        segment([["720p", "720p (flüssiger)"], ["1080p", "1080p (schärfer)"]], cr.aufloesung === "1080p" ? "1080p" : "720p", (w) => {
          cr.aufloesung = w; speichernC(); zeichneBox(); }),
        hilfe("720p sind 2,25-mal weniger Bildpunkte, der Fernseher rechnet hoch. Chromium startet dafür einmal neu."),
        el("h4", { text: "Animationen" }),
        segment([["aus", "Aus"], ["sparsam", "Sparsam"], ["hoch", "Hoch"]], ds.animation || "sparsam", (w) => {
          ds.animation = w; designSpeichern({ sofort: true }); zeichneBox(); }),
        hilfe("Sparsam: Deko und Franzi bewegen sich nur ab und zu. Hoch: alles flüssig (Pi 5). Aus: alles steht still. Spiele laufen immer flüssig. " +
              "Gilt nach dem nächsten Neuladen der Startseite."),
        geraet === "pi3" ? el("h4", { text: "YouTube auf dem Pi 3" }) : "",
        geraet === "pi3" ? zeile("YouTube-Kachel trotzdem zeigen", schalter(y.auf_pi3 === true, (an) => { y.auf_pi3 = an; speichernY(); })) : "",
        geraet === "pi3" ? hilfe("Ab Werk aus, weil YouTube auf dem Pi 3 ruckeln kann. Seit 8.0.254 wählt YouTube die Qualität selbst.") : "",
        el("h4", { text: "Bildrand-Ausgleich" }),
        zeile("Rand je Seite", auswahl([0, 1, 2, 3, 4, 5, 6, 7, 8].map((p) => [String(p), p ? `${p} % je Rand` : "aus"]),
          String(b.rand_prozent || 0), (v) => { b.rand_prozent = +v; speichernB(); })),
        el("div", { class: "eh-reihe" }, knopf("🖼️ Prüfbild am Fernseher zeigen", () => sende("/api/eltern/test", { was: "bildrand" }), "schnell", "Prüfbild läuft ✔")),
        hilfe("Fehlen Ränder oder wirkt alles hineingezoomt? Erst im Fernseher „Bildgröße → An Bildschirm anpassen“ (Samsung) bzw. „Overscan aus“ wählen. " +
              "Geht das nicht, den Ausgleich erhöhen, bis im Prüfbild alle vier gelben Ecken zu sehen sind."));
    };
    zeichneBox();
    return karte("🖥️ Bild & Auflösung", box);
  }

  return {
    setzeDaten(neu) { d = neu; },
    karteAufloesung,
    karteErweitert,
    karteBildplaetze,
    karteHuepfenTexturen,
    karteAusmalbilder,
    karteHuepfenLevel,
    karteHuepfenKacheln,
    karteLiedBastler,
    karteHuepfenFiguren,
    karteHuepfenGegner,
    karteHuepfenSets,
    karteHintergruende,
    karteTesten,
    karteFranziTest,
    karteMotivation,
    karteDesign,
    karteWetter,
    karteSchule,
    karteKinderwelten,
    karteNews,
  };
}
