/* FernsehFranzi 8.0.66 - Malen, neu gebaut (vorher 3.0):
   Auswahl: ✏️ Frei malen · eigene Ausmalbilder der Eltern · 🖼️ Meine Bilder (Galerie).
   Malen: großer Zeiger, der beim Festhalten schneller wird; Werkzeuge Stift, Füllen, Radierer, Linie, Kreis, Rechteck und
   Sticker (Franzi-Posen und Franzis Gegenstände - nur freigeschaltete - und gesammelte Sticker); 16 Farben, 4 Größen,
   Rückgängig. Die Leiste rechts erreicht man mit 0 (Menü-Taste), dort Pfeile + OK.
   Ausmalbild: die Linien liegen auf einer eigenen Ebene obendrauf (Weiß wird durchsichtig) - Füllen hält an den Linien,
   Stift und Radierer malen nie über die Linien. Gespeichert wird beides zusammen in die Galerie.
   9.0.4: Zeichentablett und Maus - direkt aufs Bild malen, mit dem Stift je nach Druck dünner oder dicker; die zwei Tasten am
   Stift (F18/F19 von eingabe.py) tun, was das Kind unter „Mein Zeichentablett“ gewählt hat.
   9.1: Malen ist das einzige Malprogramm (Tux Paint fällt weg): Sprühdose, Regenbogen, Glitzer, gefüllte Formen, Spiegel-Malen,
   Hintergründe, Stempel für alle, gespeicherte Bilder weitermalen, automatisch sichern beim Verlassen. Zubehör in malen-dinge.js. */
import { el, protokoll, persoenlich, franziEbenen, FRANZI_MUND_MITTE_Y } from "../gemeinsam.js";
import { kopf, ton, menue } from "./kern.js";
import { EMOJI, emojiBereit, STEMPEL, FORMEN, HINTERGRUENDE, formBild, formZeichnen, tupfer, abstand, entwurf } from "./malen-dinge.js";
import { andenkenKarte } from "./spielstand.js";
import { druckBreite } from "./zeichentablett.js";
import { druckAuswahl, druckFrage, druckStand } from "./druckblatt.js";      /* 9.0.4 */

const FARBEN = ["#222222", "#ff4d4d", "#ff9f1c", "#ffd23f", "#3ecf6f", "#3a86ff", "#9b5de5", "#ffffff",
                "#8a5a3b", "#ff8fc7", "#ffd9a8", "#b8f06a", "#117a65", "#7fd6ff", "#1f3a93", "#9e9e9e",
                "#c2185b", "#b39ddb", "#f5f0c9", "#4e342e"];
const GROESSEN = [{ name: "fein", px: 4, st: 70 }, { name: "mittel", px: 10, st: 110 }, { name: "dick", px: 24, st: 160 },
                  { name: "riesig", px: 48, st: 240 }, { name: "gigantisch", px: 90, st: 380 }];
const WERKZEUGE = [{ id: "stift", sym: "✏️", name: "Stift" }, { id: "fuellen", sym: "🪣", name: "Füllen" }, { id: "radierer", sym: "🧽", name: "Radierer" },
                   { id: "spruehen", sym: "💨", name: "Sprühdose" }, { id: "regenbogen", sym: "🌈", name: "Regenbogen" },
                   { id: "glitzer", sym: "✨", name: "Glitzer" }, { id: "linie", sym: "📏", name: "Linie" }, { id: "kreis", sym: "⭕", name: "Kreis" },
                   { id: "rechteck", sym: "⬜", name: "Rechteck" }, { id: "sticker", sym: "⭐", name: "Sticker" }];
const PINSEL = ["stift", "spruehen", "regenbogen", "glitzer", "radierer"];       /* ziehen eine Spur, solange gemalt wird */
const AKTIONEN = [{ id: "zurueck", sym: "↩️", name: "Rückgängig" }, { id: "wieder", sym: "↪️", name: "Doch wieder hin" },
                  { id: "spiegel", sym: "🦋", name: "Spiegel-Malen" }, { id: "drehen", sym: "🔄", name: "Sticker drehen" }, { id: "grund", sym: "🌄", name: "Hintergrund" },
                  { id: "speichern", sym: "💾", name: "Speichern" }, { id: "drucken", sym: "🖨️", name: "Ausdrucken" },
                  { id: "neu", sym: "🧹", name: "Alles weg" }, { id: "auswahl", sym: "🏠", name: "Andere Bilder" }];
const SCHRITTE_ZURUECK = 10;
const LINIE = 100;                       // ab dieser Deckkraft ist ein Punkt des Ausmalbilds „Linie“ (Füllen hält dort an)
const PFEILE = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

/** Nächstes Element in Pfeilrichtung (nach Bildschirm-Lage) - für Raster mit unterschiedlich langen Zeilen. */
function naechstes(knoten, i, taste) {
  const [dx, dy] = PFEILE[taste];
  const a = knoten[i].getBoundingClientRect(), ax = a.left + a.width / 2, ay = a.top + a.height / 2;
  let best = -1, bestWert = Infinity;
  knoten.forEach((k, n) => {
    if (n === i) return;
    const b = k.getBoundingClientRect(), x = b.left + b.width / 2 - ax, y = b.top + b.height / 2 - ay;
    const vor = x * dx + y * dy, quer = Math.abs(x * dy) + Math.abs(y * dx);
    if (vor <= 4) return;
    const wert = vor + quer * 2.5;
    if (wert < bestWert) { bestWert = wert; best = n; }
  });
  return best < 0 ? i : best;
}

function bildLaden(src) {
  return new Promise((ok, fehler) => {
    const b = new Image();
    b.onload = () => ok(b);
    b.onerror = () => fehler(new Error("Bild nicht geladen: " + src));
    b.src = src;
  });
}

/** Franzi einer Stimmung als Bild (Canvas, Ausschnitt wie am TV) - aus ihren 512er-Ebenen zusammengesetzt. */
async function franziCanvas(stimmung) {
  const ebenen = franziEbenen(stimmung);
  const bilder = await Promise.all(ebenen.map((e) => bildLaden(e.src).catch(() => null)));
  const c = el("canvas", { width: 512, height: 512 });
  const g = c.getContext("2d", { willReadFrequently: true });
  ebenen.forEach((e, n) => {
    if (!bilder[n]) return;
    if (e.umdrehen) { g.save(); g.translate(0, FRANZI_MUND_MITTE_Y * 2); g.scale(1, -1); g.drawImage(bilder[n], 0, 0, 512, 512); g.restore(); }
    else g.drawImage(bilder[n], 0, 0, 512, 512);
  });
  return zuschneiden(c, g);
}

/** Durchsichtigen Rand abschneiden (Sticker sitzt dann genau unter dem Zeiger). */
function zuschneiden(c, g) {
  const d = g.getImageData(0, 0, c.width, c.height).data;
  let l = c.width, r = -1, o = c.height, u = -1;
  for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) {
    if (d[(y * c.width + x) * 4 + 3] > 8) { if (x < l) l = x; if (x > r) r = x; if (y < o) o = y; if (y > u) u = y; }
  }
  if (r < l) return c;
  const aus = el("canvas", { width: r - l + 1, height: u - o + 1 });
  aus.getContext("2d").drawImage(c, l, o, aus.width, aus.height, 0, 0, aus.width, aus.height);
  return aus;
}

export default {
  symbol: "🎨",
  oeffne(box, api) {
    const { inhalt, punkte, hilfe } = kopf(box, "Malen", "");
    box.classList.add("malen-spiel");
    const s = {
      ansicht: "auswahl", fokus: "bild", auswahl: { i: 0, kacheln: [], eintraege: [] },
      x: 0, y: 0, stift: false, werkzeug: "stift", farbe: 0, groesse: 1, tempo: 7, richtung: "", zeit: 0,
      spiegel: false, gefuellt: false, drehung: 0, grund: "weiss", weg: 0, rest: 0, anker: null, sticker: null, verlauf: [], wieder: [], geaendert: false, leisteI: 0, unter: null, galerie: null,
    };
    let W = 0, H = 0, farbe = null, g = null, linien = null, maske = null, zeiger = null, z = null, leiste = null, zellen = [], nameZeile = null;
    let stickerDaten = null, stickerSeite = 0, stickerVorrat = {}, grundBild = null, grundMuster = null, mitDrucker = false;
    let tablett = { tasten: { 1: "rueckgaengig", 2: "radierer" }, druck: "normal" }, zug = null, vorher = "stift";
    api.hole("/api/tablett").then((d) => { tablett = d; }).catch(() => {});       /* sonst gilt die Vorgabe */

    const wer = () => persoenlich("bild");
    let entwurfUhr = 0, zu = false;
    /** Nach jeder Änderung: vier Sekunden Ruhe, dann liegt der Stand als Entwurf bereit. */
    function entwurfBald() {
      clearTimeout(entwurfUhr);
      entwurfUhr = setTimeout(() => {
        if (zu || s.ansicht !== "malen" || !s.geaendert) return;
        if (zug || s.stift) { entwurfBald(); return; }
        zusammen().toBlob((b) => { if (b && !zu && s.geaendert) entwurf.merke(wer(), b); }, "image/png");
      }, 4000);
    }
    const erledigt = () => { clearTimeout(entwurfUhr); s.geaendert = false; return entwurf.weg(wer()); };

    /* ============================================================ Auswahl */
    async function zeigeAuswahl() {
      s.ansicht = "auswahl"; s.fokus = "bild"; schliesseUnter();
      hilfe.textContent = "Pfeile wählen · OK öffnen · STOP zurück";
      punkte.textContent = "";
      inhalt.replaceChildren(el("div", { class: "leise", text: "Einen Moment …" }));
      let bilder = [];
      try { bilder = (await api.hole("/api/ausmalbilder")).bilder || []; } catch (_) { /* ohne Ausmalbilder */ }
      const offen = await entwurf.hole(wer());                          /* 9.1: vom letzten Mal, nicht gespeichert */
      if (s.entwurfUrl) URL.revokeObjectURL(s.entwurfUrl);
      s.entwurfUrl = offen ? URL.createObjectURL(offen) : "";
      const druck = mitDrucker = (await druckStand(api)).aktiv;                      /* 9.0.4: nur, wenn die Eltern einen Drucker eingerichtet haben */
      if (s.ansicht !== "auswahl") return;
      const eintraege = [...(offen ? [{ art: "entwurf", titel: "Weitermalen", url: s.entwurfUrl }] : []), { art: "frei", titel: "Frei malen", sym: "✏️" },
                         ...bilder.map((b, n) => ({ art: "bild", titel: `Ausmalbild ${n + 1}`, url: b.url })),
                         { art: "galerie", titel: "Meine Bilder", sym: "🖼️" },
                         ...(druck ? [{ art: "drucken", titel: "Ausdrucken", sym: "🖨️" }] : [])];
      const kacheln = eintraege.map((e) => el("div", { class: "ml-kachel" + (e.art === "bild" ? " ml-vorlage" : "") },
        e.url ? el("img", { src: e.url, alt: "", loading: "lazy" }) : el("span", { class: "ml-sym", text: e.sym }),
        el("b", { text: e.titel })));
      const raster = el("div", { class: "ml-auswahl" }, ...kacheln);
      inhalt.replaceChildren(el("div", { class: "ml-auswahl-rahmen" }, raster,
        bilder.length ? null : el("p", { class: "leise ml-tipp", text: "Ausmalbilder können Mama oder Papa auf der Eltern-Seite hochladen (Spiele & Malen → Malen & Ausmalbilder)." })));
      s.auswahl = { i: Math.min(s.auswahl.i, kacheln.length - 1), kacheln, eintraege, raster };
      markiereAuswahl();
    }
    function markiereAuswahl() {
      const a = s.auswahl;
      a.kacheln.forEach((k, n) => k.classList.toggle("gewaehlt", n === a.i));
      a.kacheln[a.i]?.scrollIntoView({ block: "nearest" });
    }
    function auswahlOeffnen() {
      const e = s.auswahl.eintraege[s.auswahl.i];
      if (!e) return;
      ton("ok");
      if (e.art === "galerie") oeffneGalerie();
      else if (e.art === "drucken") {
        s.ansicht = "drucken";
        const seite = druckAuswahl(inhalt, api, { hilfe, nachbar: naechstes, fertig: () => { ton("bewegen"); zeigeAuswahl(); } });
        s.unter = { box: { remove: () => seite.schliesse() }, taste: (t) => seite.taste(t) };
      }
      else if (e.art === "entwurf") starteMalen(null, e.url).then(() => { s.geaendert = true; });
      else starteMalen(e.art === "bild" ? e.url : null);
    }

    /* ============================================================ Malen: Aufbau */
    async function starteMalen(url, weiter = null) {
      s.ansicht = "malen"; s.fokus = "bild"; s.verlauf = []; s.wieder = []; zug = null; s.geaendert = false; s.anker = null; s.stift = false; s.spiegel = false; s.drehung = 0;
      emojiBereit().then(() => { if (z && s.ansicht === "malen") zeichneZeiger(); });
      if (s.werkzeug === "sticker" && !s.sticker) s.werkzeug = "stift";
      hilfe.textContent = "Pfeile bewegen (festhalten = schneller) · OK malen · 1–8 Farbe · 9 Größe · 0 Leiste · STOP zurück";
      if (tablett.geraet) hilfe.textContent = "Mal mit dem Stift: fester drücken = dicker · Farben und Werkzeuge rechts antippen · STOP zurück";
      const platzB = Math.floor(innerWidth * 0.69), platzH = Math.floor(innerHeight * 0.76);
      let vorlage = null;
      if (url || weiter) {
        try { vorlage = await bildLaden(url || weiter); } catch (_) { api.hinweis("Das Bild ließ sich nicht laden.", 5000); ton("fehler"); zeigeAuswahl(); return; }
        const f = Math.min(platzB / vorlage.naturalWidth, platzH / vorlage.naturalHeight);
        W = Math.round(vorlage.naturalWidth * f); H = Math.round(vorlage.naturalHeight * f);
      } else { W = platzB; H = platzH; }
      const alt = weiter ? vorlage : null;
      if (weiter) vorlage = null;
      farbe = el("canvas", { class: "ml-farbe", width: W, height: H });
      linien = vorlage ? el("canvas", { class: "ml-ebene", width: W, height: H }) : null;
      zeiger = el("canvas", { class: "ml-ebene", width: W, height: H });
      g = farbe.getContext("2d", { willReadFrequently: true });
      z = zeiger.getContext("2d");
      grundSetzen("weiss"); g.drawImage(grundBild, 0, 0);
      if (alt) g.drawImage(alt, 0, 0, W, H);
      maske = null;
      if (vorlage) {
        const lg = linien.getContext("2d", { willReadFrequently: true });
        lg.drawImage(vorlage, 0, 0, W, H);
        const bild = lg.getImageData(0, 0, W, H), d = bild.data;
        maske = new Uint8Array(W * H);
        for (let p = 0, i = 0; p < maske.length; p++, i += 4) {
          const hell = (d[i] * 299 + d[i + 1] * 587 + d[i + 2] * 114) / 1000;
          const a = Math.max(0, Math.min(255, Math.round((235 - hell) * 255 / 175))) * d[i + 3] / 255;
          d[i] = d[i + 1] = d[i + 2] = 25; d[i + 3] = a;
          maske[p] = a;
        }
        lg.putImageData(bild, 0, 0);
      }
      s.x = Math.round(W / 2); s.y = Math.round(H / 2);
      const buehne = el("div", { class: "ml-buehne", style: `width:${W}px;height:${H}px` }, farbe, linien, zeiger);
      stiftAn(buehne);
      leiste = baueLeiste();
      inhalt.replaceChildren(el("div", { class: "ml-malen" }, buehne, leiste));
      zeichneZeiger();
    }

    function baueLeiste() {
      zellen = [];
      const zelle = (art, wert, inhaltKnoten, name) => {
        const k = el("span", { class: `ml-zelle ml-${art}`, "data-art": art, "data-wert": String(wert), title: name }, inhaltKnoten);
        k.dataset.name = name;
        k.addEventListener("click", () => { if (s.unter || s.galerie) return; s.leisteI = zellen.indexOf(k); leisteTaste("Enter"); });
        zellen.push(k);
        return k;
      };
      const gruppe = (titel, ...knoten) => el("div", { class: "ml-gruppe" }, el("small", { text: titel }), el("div", { class: "ml-raster" }, ...knoten));
      nameZeile = el("div", { class: "ml-name" });
      return el("div", { class: "ml-leiste" },
        gruppe("Werkzeug", ...WERKZEUGE.map((w) => zelle("werkzeug", w.id, el("span", { text: w.sym }), w.name))),
        gruppe("Farbe", ...FARBEN.map((f, n) => zelle("farbe", n, el("i", { style: `background:${f}` }), n < 8 ? `Farbe ${n + 1}` : "Farbe"))),
        gruppe("Größe", ...GROESSEN.map((gr, n) => zelle("groesse", n, el("i", { style: `width:${Math.min(40, gr.px + 4)}px;height:${Math.min(40, gr.px + 4)}px` }), gr.name))),
        gruppe("Bild", ...AKTIONEN.filter((a) => a.id !== "drucken" || mitDrucker).map((a) => zelle("aktion", a.id, el("span", { text: a.sym }), a.name))),
        nameZeile);
    }

    function zeigeLeiste() {
      if (!leiste) return;
      leiste.classList.toggle("fokus", s.fokus === "leiste");
      zellen.forEach((k, n) => {
        const art = k.dataset.art, w = k.dataset.wert;
        k.classList.toggle("aktiv", (art === "werkzeug" && w === s.werkzeug) || (art === "farbe" && +w === s.farbe) || (art === "groesse" && +w === s.groesse) || (w === "spiegel" && s.spiegel));
        k.classList.toggle("gewaehlt", s.fokus === "leiste" && n === s.leisteI);
      });
      const w = WERKZEUGE.find((x) => x.id === s.werkzeug);
      nameZeile.textContent = s.fokus === "leiste" ? zellen[s.leisteI].dataset.name
        : `${w.sym} ${w.name}` + (s.gefuellt && (s.werkzeug === "kreis" || s.werkzeug === "rechteck") ? " gefüllt" : "") + (PINSEL.includes(s.werkzeug) ? (s.stift ? " · malt" : " · OK = malen") : "")
          + (s.anker ? " · OK = fertig" : "");
      punkte.textContent = s.geaendert ? "" : (maske ? "Tipp: 🪣 Füllen und OK – die Fläche wird bunt" : "");
    }

    /* ============================================================ Malen: Zeichnen */
    const stand = () => ({ bild: g.getImageData(0, 0, W, H), grund: s.grund });
    function merke() {
      s.verlauf.push(stand());
      if (s.verlauf.length > SCHRITTE_ZURUECK) s.verlauf.shift();
      s.wieder = [];
      s.geaendert = true; entwurfBald();
    }

    /* ============================================================ 9.0.4: Stift und Maus */
    function stiftAn(buehne) {
      const ort = (e) => { const b = buehne.getBoundingClientRect();
        return { x: Math.max(0, Math.min(W - 1, (e.clientX - b.left) * W / b.width)), y: Math.max(0, Math.min(H - 1, (e.clientY - b.top) * H / b.height)) }; };
      const dicke = (e) => breite() * (e.pointerType === "pen" ? druckBreite(e.pressure, tablett.druck) : 1);
      const frei = () => !s.unter && !s.galerie && s.ansicht === "malen";
      buehne.addEventListener("contextmenu", (e) => { e.preventDefault(); e.stopPropagation(); });    /* Taste am Stift ist hier kein „Zurück“ */
      buehne.addEventListener("pointerdown", (e) => {
        /* Drückt der Stift auf, während seine Taste gehalten wird, meldet der Browser eine andere Maustaste - gemalt wird trotzdem */
        if (!frei() || zug || !(e.button === 0 || (e.pointerType === "pen" && e.pressure > 0))) return;
        e.preventDefault();
        try { buehne.setPointerCapture(e.pointerId); } catch (_) { /* nur bei echten Zeigern */ }
        s.fokus = "bild"; s.stift = false; Object.assign(s, ort(e));
        const w = s.werkzeug;
        if (PINSEL.includes(w)) {
          merke(); zug = { art: w, id: e.pointerId, x: s.x, y: s.y, d: dicke(e) };
          s.rest = 0; punkt(zug.d);
        } else if (w === "fuellen" || w === "sticker") { s.x = Math.round(s.x); s.y = Math.round(s.y); ok(); return; }
        else { zug = { art: w, id: e.pointerId }; s.anker = { x: s.x, y: s.y }; }
        zeichneZeiger();
      });
      buehne.addEventListener("pointermove", (e) => {
        if (!frei()) return;
        wach();
        if (zug && zug.id === e.pointerId && PINSEL.includes(zug.art)) {
          const teile = e.getCoalescedEvents?.() || [];
          for (const t of teile.length ? teile : [e]) {
            const n = ort(t);
            zug.d += (dicke(t) - zug.d) * .4;                     /* weich, damit der Strich nicht flattert */
            spur(zug.x, zug.y, n.x, n.y, zug.d);
            zug.x = n.x; zug.y = n.y;
          }
        }
        Object.assign(s, ort(e));
        zeigerBald();
      });
      const ende = (e) => { if (zug && zug.id === e.pointerId) zugEnde(e.type === "pointerup"); };
      buehne.addEventListener("pointerup", ende);
      buehne.addEventListener("pointercancel", ende);
    }
    function zugEnde(fertig) {
      const z0 = zug;
      zug = null;
      if (z0 && s.anker) { if (fertig) { merke(); form(g, z0.art, s.anker, s); } s.anker = null; }
      if (z) zeichneZeiger();
    }
    let bald = 0;
    const zeigerBald = () => { bald ||= requestAnimationFrame(() => { bald = 0; if (z && s.ansicht === "malen") zeichneZeiger(); }); };
    const wach = () => { const ff = window.FernsehFranzi?.zustand; if (ff) ff.letzteTaste = Date.now(); };     /* sonst käme mitten im Malen der Bildschirmschoner */

    function stiftTaste(nr) {
      const f = tablett.tasten?.[nr];
      if (s.unter || s.galerie || s.ansicht !== "malen" || !g || !f || f === "nichts") return;
      if (zug) zugEnde(true);
      s.fokus = "bild";
      const umschalten = (w) => { if (s.werkzeug === w) werkzeugWaehlen(vorher); else { vorher = s.werkzeug === "sticker" ? "stift" : s.werkzeug; werkzeugWaehlen(w); } ton("ok"); };
      if (f === "rueckgaengig") aktion("zurueck");
      else if (f === "wiederholen") aktion("wieder");
      else if (f === "radierer" || f === "fuellen") umschalten(f);
      else if (f === "farbe") { s.farbe = (s.farbe + 1) % FARBEN.length; if (s.werkzeug === "radierer") s.werkzeug = "stift"; ton("bewegen"); }
      else if (f === "groesse") { s.groesse = (s.groesse + 1) % GROESSEN.length; ton("bewegen"); }
      zeichneZeiger();
    }
    const pinselFarbe = () => (s.werkzeug === "radierer" ? "#ffffff" : FARBEN[s.farbe]);
    const breite = () => GROESSEN[s.groesse].px * (s.werkzeug === "radierer" ? 2 : 1);

    const strichFarbe = () => (s.werkzeug === "radierer" ? grundMuster : FARBEN[s.farbe]);      /* der Radierer holt den Hintergrund zurück */
    const seiten = (tun) => { tun((x) => x); if (s.spiegel) tun((x) => W - x); };
    function punkt(d = breite()) {
      if (s.werkzeug === "stift" || s.werkzeug === "radierer")
        seiten((sx) => { g.fillStyle = strichFarbe(); g.beginPath(); g.arc(sx(s.x), s.y, d / 2, 0, Math.PI * 2); g.fill(); });
      else seiten((sx) => tupfer(g, s.werkzeug, sx(s.x), s.y, d, FARBEN[s.farbe], s.weg));
    }
    function spur(ax, ay, bx, by, d) {
      const art = s.werkzeug;
      if (art === "stift" || art === "radierer") {
        g.strokeStyle = strichFarbe(); g.lineWidth = d; g.lineCap = "round"; g.lineJoin = "round";
        seiten((sx) => { g.beginPath(); g.moveTo(sx(ax), ay); g.lineTo(sx(bx), by); g.stroke(); });
        return;
      }
      const lang = Math.hypot(bx - ax, by - ay), schritt = abstand(art, d);
      let ab = schritt - s.rest;
      for (; ab <= lang; ab += schritt) {
        const f = ab / lang, x = ax + (bx - ax) * f, y = ay + (by - ay) * f;
        s.weg += schritt;
        seiten((sx) => tupfer(g, art, sx(x), y, d, FARBEN[s.farbe], s.weg));
      }
      s.rest = lang - (ab - schritt);
    }

    function bewege(dx, dy, taste) {
      const jetzt = performance.now();
      s.tempo = (s.richtung === taste && jetzt - s.zeit < 260) ? Math.min(60, s.tempo * 1.2 + 1) : 7;
      s.richtung = taste; s.zeit = jetzt;
      const ax = s.x, ay = s.y;
      s.x = Math.max(0, Math.min(W - 1, Math.round(s.x + dx * s.tempo)));
      s.y = Math.max(0, Math.min(H - 1, Math.round(s.y + dy * s.tempo)));
      if (s.stift && PINSEL.includes(s.werkzeug)) spur(ax, ay, s.x, s.y, breite());
      zeichneZeiger();
    }

    function form(ctx, art, a, b) {
      ctx.strokeStyle = ctx.fillStyle = FARBEN[s.farbe]; ctx.lineWidth = Math.max(3, GROESSEN[s.groesse].px); ctx.lineCap = "round"; ctx.lineJoin = "round";
      seiten((sx) => {
        const ax = sx(a.x), bx = sx(b.x);
        ctx.beginPath();
        if (art === "linie") { ctx.moveTo(ax, a.y); ctx.lineTo(bx, b.y); }
        else if (art === "rechteck") ctx.rect(Math.min(ax, bx), Math.min(a.y, b.y), Math.abs(bx - ax), Math.abs(b.y - a.y));
        else ctx.ellipse((ax + bx) / 2, (a.y + b.y) / 2, Math.abs(bx - ax) / 2 || 1, Math.abs(b.y - a.y) / 2 || 1, 0, 0, Math.PI * 2);
        if (s.gefuellt && art !== "linie") ctx.fill(); else ctx.stroke();
      });
    }

    /* Hintergrund: unbemalte Stellen (gleich dem alten Hintergrund) bekommen den neuen, Gemaltes bleibt */
    function grundSetzen(id) {
      const h = HINTERGRUENDE.find((x) => x.id === id) || HINTERGRUENDE[0];
      s.grund = h.id; grundBild = el("canvas", { width: W, height: H });
      h.mal(grundBild.getContext("2d", { willReadFrequently: true }), W, H);
      grundMuster = g.createPattern(grundBild, "no-repeat");
    }
    function grundWechseln(id) {
      if (id === s.grund) return;
      merke();
      const daten = (c) => c.getContext("2d").getImageData(0, 0, W, H), alt = daten(grundBild).data;
      grundSetzen(id);
      const neu = daten(grundBild).data, bild = g.getImageData(0, 0, W, H), d = bild.data;
      for (let i = 0; i < d.length; i += 4) {
        if (Math.abs(d[i] - alt[i]) + Math.abs(d[i + 1] - alt[i + 1]) + Math.abs(d[i + 2] - alt[i + 2]) < 12) { d[i] = neu[i]; d[i + 1] = neu[i + 1]; d[i + 2] = neu[i + 2]; }
      }
      g.putImageData(bild, 0, 0);
    }

    function stickerZeichnen(ctx, x, y, alpha = 1) {
      const st = s.sticker, groesse = GROESSEN[s.groesse].st;
      if (!st) return;
      seiten((sx) => {
        ctx.save(); ctx.globalAlpha = alpha; ctx.translate(sx(x), y);
        if (sx(x) !== x) ctx.scale(-1, 1);
        ctx.rotate(s.drehung * Math.PI / 4);
        if (st.form) formZeichnen(ctx, st.form, groesse / 2, FARBEN[s.farbe]);
        else if (st.text) {
          ctx.font = `${groesse}px ${EMOJI}`; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillStyle = "#222";
          ctx.fillText(st.text, 0, groesse * .06);
        } else {
          const f = groesse / Math.max(st.bild.width, st.bild.height), bw = st.bild.width * f, bh = st.bild.height * f;
          ctx.drawImage(st.bild, -bw / 2, -bh / 2, bw, bh);
        }
        ctx.restore();
      });
    }

    function zeichneZeiger() {
      z.clearRect(0, 0, W, H);
      if (s.werkzeug === "sticker" && s.sticker) stickerZeichnen(z, s.x, s.y, 0.55);
      if (s.anker) { z.save(); z.globalAlpha = 0.7; form(z, s.werkzeug, s.anker, s); z.restore(); }
      const r = s.werkzeug === "sticker" ? 10 : Math.max(10, breite() / 2 + 6);
      for (const [farbeStrich, dicke] of [["#000", 6], [s.stift || s.werkzeug === "fuellen" ? pinselFarbe() : "#fff", 3]]) {
        z.strokeStyle = farbeStrich; z.lineWidth = dicke;
        z.beginPath(); z.arc(s.x, s.y, r, 0, Math.PI * 2); z.stroke();
        if (!s.stift) { z.beginPath(); z.moveTo(s.x - r - 12, s.y); z.lineTo(s.x - r + 4, s.y); z.moveTo(s.x + r - 4, s.y); z.lineTo(s.x + r + 12, s.y);
          z.moveTo(s.x, s.y - r - 12); z.lineTo(s.x, s.y - r + 4); z.moveTo(s.x, s.y + r - 4); z.lineTo(s.x, s.y + r + 12); z.stroke(); }
      }
      const w = WERKZEUGE.find((x) => x.id === s.werkzeug);
      if (s.spiegel) { z.save(); z.setLineDash([10, 12]); z.lineWidth = 2; z.strokeStyle = "rgba(120, 120, 140, .7)"; z.beginPath(); z.moveTo(W / 2, 0); z.lineTo(W / 2, H); z.stroke(); z.restore(); }
      z.font = `30px ${EMOJI}`; z.fillStyle = "#222"; z.textAlign = "left"; z.textBaseline = "top";
      z.fillText(w.sym, Math.min(W - 40, s.x + r + 8), Math.min(H - 36, s.y + r + 4));
      zeigeLeiste();
    }

    function fuellen() {
      const x0 = Math.floor(s.x), y0 = Math.floor(s.y), start = y0 * W + x0;
      if (maske && maske[start] >= LINIE) { api.hinweis("Das ist eine Linie – geh ein Stück in die Fläche.", 2500); ton("fehler"); return; }
      const bild = g.getImageData(0, 0, W, H), d = bild.data;
      const t = [d[start * 4], d[start * 4 + 1], d[start * 4 + 2]];
      const neu = FARBEN[s.farbe].match(/\w\w/g).map((h) => parseInt(h, 16));
      if (t.every((v, i) => Math.abs(v - neu[i]) < 6)) return;
      const besucht = new Uint8Array(W * H);
      const frei = (p) => !besucht[p] && (!maske || maske[p] < LINIE)
        && Math.abs(d[p * 4] - t[0]) < 48 && Math.abs(d[p * 4 + 1] - t[1]) < 48 && Math.abs(d[p * 4 + 2] - t[2]) < 48;
      const setze = (p) => { besucht[p] = 1; d[p * 4] = neu[0]; d[p * 4 + 1] = neu[1]; d[p * 4 + 2] = neu[2]; d[p * 4 + 3] = 255; };
      merke();
      const stapel = [x0, y0];
      while (stapel.length) {
        const y = stapel.pop(), x = stapel.pop();
        if (!frei(y * W + x)) continue;
        let l = x, r = x;
        while (l > 0 && frei(y * W + l - 1)) l--;
        while (r < W - 1 && frei(y * W + r + 1)) r++;
        for (let i = l; i <= r; i++) setze(y * W + i);
        for (const ny of [y - 1, y + 1]) {
          if (ny < 0 || ny >= H) continue;
          let lauf = false;
          for (let i = l; i <= r; i++) {
            const f = frei(ny * W + i);
            if (f && !lauf) { stapel.push(i, ny); lauf = true; } else if (!f) lauf = false;
          }
        }
      }
      if (maske) {          // zwei Punkte unter die Linien hinein, damit am Rand kein weißer Saum bleibt
        for (let runde = 0; runde < 2; runde++) {
          const neuGesetzt = [];
          for (let p = 0; p < besucht.length; p++) {
            if (besucht[p] || maske[p] < LINIE) continue;
            const x = p % W;
            if ((x > 0 && besucht[p - 1] === 1) || (x < W - 1 && besucht[p + 1] === 1) || besucht[p - W] === 1 || besucht[p + W] === 1) neuGesetzt.push(p);
          }
          for (const p of neuGesetzt) setze(p);
        }
      }
      g.putImageData(bild, 0, 0);
      ton("ok");
    }

    function ok() {
      const w = s.werkzeug;
      if (PINSEL.includes(w)) { s.stift = !s.stift; if (s.stift) { merke(); s.rest = 0; punkt(); } ton("bewegen"); }
      else if (w === "fuellen") fuellen();
      else if (w === "sticker") { if (!s.sticker) { oeffneSticker(); return; } merke(); stickerZeichnen(g, s.x, s.y); ton("ok"); }
      else if (!s.anker) { s.anker = { x: s.x, y: s.y }; ton("bewegen"); }
      else { merke(); form(g, w, s.anker, s); s.anker = null; ton("ok"); }
      zeichneZeiger();
    }

    function werkzeugWaehlen(id) {
      s.gefuellt = (id === "kreis" || id === "rechteck") && s.werkzeug === id && !s.gefuellt;      /* noch einmal gewählt = gefüllt */
      s.werkzeug = id; s.stift = false; s.anker = null;
      if (id === "sticker") oeffneSticker();
    }

    function aktion(id) {
      if (id === "zurueck" || id === "wieder") {
        const [von, nach] = id === "zurueck" ? [s.verlauf, s.wieder] : [s.wieder, s.verlauf], b = von.pop();
        if (b) { nach.push(stand()); if (b.grund !== s.grund) grundSetzen(b.grund); g.putImageData(b.bild, 0, 0); s.geaendert = true; ton("bewegen"); } else ton("fehler");
      }
      else if (id === "speichern") speichern();
      else if (id === "neu") { merke(); g.drawImage(grundBild, 0, 0); }
      else if (id === "spiegel") { s.spiegel = !s.spiegel; api.hinweis(s.spiegel ? "🦋 Spiegel-Malen: Links und rechts wird es gleich." : "Spiegel-Malen ist aus.", 3000); }
      else if (id === "drehen") { s.drehung = (s.drehung + 1) % 8; if (!s.sticker) api.hinweis("Such dir zuerst einen Sticker aus.", 3000); else if (s.werkzeug !== "sticker") s.werkzeug = "sticker"; }
      else if (id === "grund") oeffneGrund();
      else if (id === "drucken") drucken();
      else if (id === "auswahl") verlassen();
    }

    function zusammen() {
      const aus = el("canvas", { width: W, height: H }), ag = aus.getContext("2d");
      ag.drawImage(farbe, 0, 0);
      if (linien) ag.drawImage(linien, 0, 0);
      return aus;
    }
    const fertigesBild = () => zusammen().toDataURL("image/png");
    function drucken() {
      const seite = druckFrage(box, api, { art: "malen", titel: "Mein Bild", url: fertigesBild() }, () => { if (s.unter === unter) schliesseUnter(); });
      const unter = { box: { remove() {} }, taste: (t) => seite.taste(t) };
      s.unter = unter;
    }
    async function speichern(danach) {
      try {
        const a = await api.sende("/api/zeichnung", { bild: fertigesBild() });
        andenkenKarte(a?.andenken);
        await erledigt();
        api.hinweis("Bild gespeichert – es ist jetzt in „Meine Bilder“.");
        ton("sieg");
        danach?.();
      } catch (f) { api.hinweis(f.message || "Speichern hat nicht geklappt.", 6000); ton("fehler"); }
    }

    function verlassen() {
      if (!s.geaendert) { zeigeAuswahl(); return; }
      const kasten = el("div", { class: "overlay ml-frage" }, el("h3", { text: "Dein Bild speichern?" }));
      box.append(kasten);
      const m = menue(kasten, [
        { text: "💾 Speichern", aktion: () => { schliesseUnter(); speichern(zeigeAuswahl); } },
        { text: "✏️ Weiter malen", aktion: schliesseUnter },
        { text: "🗑 Nicht speichern", aktion: () => { schliesseUnter(); erledigt().then(zeigeAuswahl); } },
      ]);
      s.unter = { box: kasten, taste: (t) => { if (t === "Escape" || t === "Backspace") { schliesseUnter(); return true; } return m.taste(t) || true; } };
    }
    function schliesseUnter() { s.unter?.box.remove(); s.unter = null; if (s.ansicht === "malen" && z) zeichneZeiger(); }

    /* ============================================================ Sticker-Auswahl: Seiten statt einer langen Liste (der Stift kann nicht rollen) */
    function stickerSeiten(d) {
      const emoji = [...new Set(d.emoji || [])].map((e) => ({ text: e, name: "Sticker" }));
      const bilder = (liste) => Promise.all(liste.map((x) => bildLaden(x.bild).then((b) => ({ bild: b, name: x.name })).catch(() => null))).then((l) => l.filter(Boolean));
      return [
        { id: "franzi", sym: "📺", name: "Franzi", da: (d.franzi || []).length, hole: () => Promise.all(d.franzi.map((st) => franziCanvas(st).then((c) => ({ bild: c, name: "Franzi" })).catch(() => null))).then((l) => l.filter(Boolean)) },
        { id: "sachen", sym: "🛋️", name: "Franzis Sachen", da: (d.dinge || []).length, hole: () => bilder(d.dinge) },
        { id: "meine", sym: "🏅", name: "Meine Sticker", da: emoji.length + (d.bilder || []).length, hole: async () => [...await bilder(d.bilder || []), ...emoji] },
        { id: "formen", sym: "🔷", name: "Formen", da: 1, hole: async () => FORMEN },
        ...STEMPEL.map((st) => ({ ...st, da: 1, hole: async () => st.liste.map((e) => ({ text: e, name: st.name })) })),
      ].filter((x) => x.da);
    }
    async function oeffneSticker() {
      const kasten = el("div", { class: "overlay ml-stickerwahl" }, el("h3", { text: "⭐ Sticker aussuchen" }), el("div", { class: "leise", text: "Einen Moment …" }));
      box.append(kasten);
      const unter = { box: kasten, i: 0, kacheln: [], eintraege: [], taste: (t) => { if (t === "Escape" || t === "Backspace") zurueck(); return true; } };
      const zurueck = () => { if (!s.sticker) s.werkzeug = "stift"; schliesseUnter(); };
      s.unter = unter;
      await emojiBereit();
      if (!stickerDaten) stickerDaten = await api.hole("/api/malen/sticker").catch(() => null);
      if (s.unter !== unter) return;
      const seiten = stickerSeiten(stickerDaten || {});                /* Ausfall: Stempel gehen trotzdem, beim nächsten Mal wird neu gefragt */
      stickerSeite = Math.min(stickerSeite, seiten.length - 1);
      const reiter = seiten.map((x, n) => {
        const k = el("span", { class: "ml-st-reiter", title: x.name }, el("span", { class: "ml-st-sym", text: x.sym }), el("b", { text: x.name }));
        k.addEventListener("click", () => { ton("bewegen"); zeigeSeite(n, true); });
        return k;
      });
      const raster = el("div", { class: "ml-st-raster" }), titel = el("h3", {}), tipp = el("div", { class: "leise" });
      kasten.replaceChildren(titel, el("div", { class: "ml-st-reiterzeile" }, ...reiter), raster, tipp);
      const n0 = stickerDaten?.naechste_runden;
      tipp.textContent = (n0 ? `Noch ${n0} ${n0 === 1 ? "Lernrunde" : "Lernrunden"} bis zum nächsten Franzi-Sticker 🎓 · ` : "") + "Pfeile wählen · OK nehmen · STOP zurück";
      const zeige = () => {
        unter.kacheln.forEach((k, n) => k.classList.toggle("gewaehlt", n === unter.i));
        reiter.forEach((k, n) => k.classList.toggle("an", n === stickerSeite));
      };
      async function zeigeSeite(n, imReiter) {
        stickerSeite = n;
        const x = seiten[n];
        titel.textContent = `${x.sym} ${x.name}`;
        unter.kacheln = [...reiter]; unter.eintraege = []; unter.i = n; zeige();
        raster.replaceChildren(el("p", { class: "leise", text: "Einen Moment …" }));
        const vorrat = await (stickerVorrat[x.id] ||= x.hole());
        if (s.unter !== unter || stickerSeite !== n) return;
        unter.eintraege = vorrat;
        const felder = vorrat.map((e, nr) => {
          const k = el("div", { class: "ml-st", title: e.name }, e.text ? el("span", { text: e.text }) : e.form ? formBild(e.form, FARBEN[s.farbe] === "#222222" ? "#ffd23f" : FARBEN[s.farbe]) : e.bild.toDataURL ? e.bild : el("img", { src: e.bild.src, alt: "" }));
          k.addEventListener("click", () => { unter.i = reiter.length + nr; unter.taste("Enter"); });
          return k;
        });
        raster.replaceChildren(...felder);
        unter.kacheln = [...reiter, ...felder];
        if (!imReiter && felder.length) unter.i = reiter.length;
        zeige();
      }
      unter.taste = (t) => {
        if (t === "Escape" || t === "Backspace") { zurueck(); return true; }
        const r = reiter.length;
        if (PFEILE[t]) {
          const neu = unter.i < r && (t === "ArrowLeft" || t === "ArrowRight") ? (unter.i + (t === "ArrowLeft" ? r - 1 : 1)) % r
            : unter.i >= r && t === "ArrowUp" && naechstes(unter.kacheln, unter.i, t) < r ? stickerSeite
            : unter.i < r && t === "ArrowDown" ? (unter.kacheln.length > r ? r : unter.i) : naechstes(unter.kacheln, unter.i, t);
          ton("bewegen");
          if (neu < r && neu !== stickerSeite) zeigeSeite(neu, true); else { unter.i = neu; zeige(); }
          return true;
        }
        if (t === "Enter" || t === " ") {
          const e = unter.eintraege[unter.i - r];
          if (!e) { if (unter.kacheln.length > r) { unter.i = r; zeige(); } return true; }
          s.sticker = e; s.werkzeug = "sticker"; s.drehung = 0; ton("ok"); schliesseUnter();
        }
        return true;
      };
      zeigeSeite(stickerSeite, false);
    }

    /* ============================================================ Hintergrund-Auswahl */
    function oeffneGrund() {
      const kasten = el("div", { class: "overlay ml-stickerwahl" }), unter = { box: kasten, i: Math.max(0, HINTERGRUENDE.findIndex((h) => h.id === s.grund)) };
      const kacheln = HINTERGRUENDE.map((h, n) => {
        const c = el("canvas", { width: 240, height: 135 });
        h.mal(c.getContext("2d"), 240, 135);
        const k = el("div", { class: "ml-gr" }, c, el("b", { text: h.name }));
        k.addEventListener("click", () => { unter.i = n; unter.taste("Enter"); });
        return k;
      });
      const zeige = () => kacheln.forEach((k, n) => k.classList.toggle("gewaehlt", n === unter.i));
      kasten.append(el("h3", { text: "🌄 Hintergrund aussuchen" }), el("div", { class: "ml-gr-raster" }, ...kacheln),
        el("div", { class: "leise", text: "Was du gemalt hast, bleibt · Pfeile wählen · OK nehmen · STOP zurück" }));
      unter.taste = (t) => {
        if (PFEILE[t]) { unter.i = naechstes(kacheln, unter.i, t); zeige(); ton("bewegen"); }
        else if (t === "Enter" || t === " ") { ton("ok"); grundWechseln(HINTERGRUENDE[unter.i].id); schliesseUnter(); }
        else if (t === "Escape" || t === "Backspace") schliesseUnter();
        return true;
      };
      box.append(kasten); s.unter = unter; zeige();
    }

    /* ============================================================ Galerie (Meine Bilder) */
    async function oeffneGalerie() {
      let bilder = [];
      try { bilder = (await api.hole("/api/zeichnungen")).zeichnungen; } catch (_) { /* leer */ }
      const kasten = el("div", { class: "overlay", style: "z-index:32;align-items:center;justify-content:center;gap:2vh" });
      const titel = el("div", { class: "punkte" });
      const bild = el("img", { class: "galerie-bild", alt: "" });
      const aktionen = el("div", { class: "knopfreihe" });
      kasten.append(titel, bild, aktionen, el("div", { class: "leise", text: "← → Blättern · OK: schicken oder löschen · STOP zurück" }));
      box.append(kasten);
      s.galerie = { box: kasten, i: 0, bilder, titel, bild, aktionen, menue: null };
      zeigeGaleriebild();
    }

    /* 4.4: Bild an einen freigegebenen Kontakt schicken oder löschen (Speicherplatz) */
    async function galerieMenue() {
      const ga = s.galerie, b = ga.bilder[ga.i];
      if (!b) return;
      let kontakte = [];
      try { const t = await api.hole("/api/telegram"); if (t.aktiv) kontakte = t.kontakte || []; } catch (_) { /* ohne Telegram */ }
      try { kontakte = [...kontakte, ...((await api.hole("/api/post/kontakte")).kontakte || [])]; } catch (_) { /* ohne E-Mail (8.0.304) */ }
      ga.menue = { wahl: 0, eintraege: [
        { text: "✏️ Weitermalen", tun: () => { ga.box.remove(); s.galerie = null; return starteMalen(null, b.url); } },
        ...kontakte.map((k) => ({ text: `📤 an ${k.symbol} ${k.name}`, tun: () => api.sende("/api/bild/teilen", { art: "zeichnung", name: b.datei, chat: k.id })
          .then((a) => { api.hinweis(a.meldung); ton("sieg"); }) })),
        ...((await druckStand(api)).aktiv ? [{ text: "🖨️ Ausdrucken", tun: () => { ga.druck = druckFrage(ga.box, api, { art: "malen", titel: `Mein Bild ${ga.i + 1}`, url: b.url }, () => { ga.druck = null; }); return Promise.resolve(); } }] : []),
        { text: "🗑 Löschen", tun: () => api.sende("/api/kind/loeschen", { art: "zeichnung", name: b.datei }).then(() => {
          ga.bilder.splice(ga.i, 1); ga.i = Math.max(0, Math.min(ga.i, ga.bilder.length - 1)); api.hinweis("Gelöscht."); }) },
        { text: "Zurück", tun: () => Promise.resolve() },
      ] };
      zeigeGaleriebild();
    }

    function zeigeGaleriebild() {
      const ga = s.galerie;
      const knopf = (klasse, text, tun) => { const k = el("span", { class: "knopf" + klasse, text }); k.addEventListener("click", tun); return k; };
      ga.aktionen.replaceChildren(...(ga.menue
        ? ga.menue.eintraege.map((e, n) => knopf(n === ga.menue.wahl ? " gewaehlt" : "", e.text, () => { ga.menue.wahl = n; galerieTaste("Enter"); }))
        : !ga.bilder.length ? [] : [["◀", "ArrowLeft"], ["Was soll damit passieren?", "Enter"], ["▶", "ArrowRight"]].map(([t, taste]) => knopf("", t, () => galerieTaste(taste)))));
      if (!ga.bilder.length) { ga.titel.textContent = "Noch keine Bilder gespeichert."; ga.bild.hidden = true; return; }
      ga.bild.hidden = false;
      ga.bild.src = ga.bilder[ga.i].url;
      ga.titel.textContent = `Bild ${ga.i + 1} von ${ga.bilder.length}`;
    }

    function galerieTaste(t) {
      const ga = s.galerie;
      if (ga.druck) return ga.druck.taste(t);
      if (ga.menue) {
        const m = ga.menue, n = m.eintraege.length;
        if (t === "ArrowLeft" || t === "ArrowUp") { m.wahl = (m.wahl + n - 1) % n; zeigeGaleriebild(); }
        else if (t === "ArrowRight" || t === "ArrowDown") { m.wahl = (m.wahl + 1) % n; zeigeGaleriebild(); }
        else if (t === "Enter" || t === " ") {
          const e = m.eintraege[m.wahl];
          ga.menue = null;
          e.tun().catch((f) => { api.hinweis(f.message, 5000); ton("fehler"); }).finally(() => s.galerie && zeigeGaleriebild());
        } else if (t === "Escape" || t === "Backspace") { ga.menue = null; zeigeGaleriebild(); }
        return true;
      }
      if (t === "Enter" || t === " ") galerieMenue();
      else if (t === "ArrowLeft" || t === "ArrowRight") {
        const n = ga.bilder.length;
        if (n) ga.i = (ga.i + (t === "ArrowLeft" ? n - 1 : 1)) % n;
        zeigeGaleriebild();
      } else if (t === "Escape" || t === "Backspace") { ga.box.remove(); s.galerie = null; }
      return true;
    }

    /* ============================================================ Tasten */
    function leisteTaste(t) {
      if (PFEILE[t]) { s.leisteI = naechstes(zellen, s.leisteI, t); ton("bewegen"); zeigeLeiste(); return true; }
      if (t === "Enter" || t === " ") {
        const k = zellen[s.leisteI], art = k.dataset.art, w = k.dataset.wert;
        s.fokus = "bild";
        if (art === "werkzeug") werkzeugWaehlen(w);
        else if (art === "farbe") { s.farbe = +w; if (s.werkzeug === "radierer" || s.werkzeug === "regenbogen") s.werkzeug = "stift"; }
        else if (art === "groesse") s.groesse = +w;
        else aktion(w);
        ton("ok");
        if (s.ansicht === "malen") zeichneZeiger();
        return true;
      }
      if (t === "Escape" || t === "Backspace" || t === "0" || t === "m" || t === "p" || t === "P") { s.fokus = "bild"; zeichneZeiger(); return true; }
      return true;
    }

    zeigeAuswahl();
    return {
      taste(t) {
        if (t === "F18" || t === "F19") { stiftTaste(t === "F18" ? 1 : 2); return true; }       /* 9.0.4 */
        if (s.galerie) return galerieTaste(t);
        if (s.unter) return s.unter.taste ? s.unter.taste(t) : true;
        if (s.ansicht === "auswahl") {
          if (!s.auswahl.kacheln.length) return t !== "Escape" && t !== "Backspace";
          if (PFEILE[t]) { s.auswahl.i = naechstes(s.auswahl.kacheln, s.auswahl.i, t); markiereAuswahl(); ton("bewegen"); return true; }
          if (t === "Enter" || t === " ") { auswahlOeffnen(); return true; }
          return false;
        }
        if (!g) return true;
        if (s.fokus === "leiste") return leisteTaste(t);
        if (PFEILE[t]) { bewege(...PFEILE[t], t); return true; }
        if (t === "Enter" || t === " ") { ok(); return true; }
        if (/^[1-8]$/.test(t)) { s.farbe = +t - 1; if (s.werkzeug === "radierer") s.werkzeug = "stift"; zeichneZeiger(); ton("bewegen"); return true; }
        if (t === "9") { s.groesse = (s.groesse + 1) % GROESSEN.length; zeichneZeiger(); ton("bewegen"); return true; }
        if (t === "0" || t === "m" || t === "p" || t === "P") { s.fokus = "leiste"; s.stift = false; zeichneZeiger(); ton("bewegen"); return true; }
        if (t === "Escape" || t === "Backspace") {
          if (s.anker) { s.anker = null; zeichneZeiger(); return true; }
          if (s.stift) { s.stift = false; zeichneZeiger(); return true; }
          verlassen();
          return true;
        }
        return true;
      },
      schliesse() {                                                    /* 9.1: Zeit um, Startseite, Pause: Das Bild ist trotzdem da */
        zu = true; clearTimeout(entwurfUhr);
        if (s.ansicht === "malen" && s.geaendert && g) { api.sende("/api/zeichnung", { bild: fertigesBild() }).then(erledigt).then(() => api.hinweis("🎨 Dein Bild ist in „Meine Bilder“ gesichert.")).catch(protokoll("/api/zeichnung")); }
      },
    };
  },
};
