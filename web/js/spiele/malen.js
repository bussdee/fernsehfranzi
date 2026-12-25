/* FernsehFranzi 8.0.66 - Malen, neu gebaut (vorher 3.0):
   Auswahl: ✏️ Frei malen · eigene Ausmalbilder der Eltern · 🖼️ Meine Bilder (Galerie).
   Malen: großer Zeiger, der beim Festhalten schneller wird; Werkzeuge Stift, Füllen, Radierer, Linie, Kreis, Rechteck und
   Sticker (Franzi-Posen und Franzis Gegenstände - nur freigeschaltete - und gesammelte Sticker); 16 Farben, 4 Größen,
   Rückgängig. Die Leiste rechts erreicht man mit 0 (Menü-Taste), dort Pfeile + OK.
   Ausmalbild: die Linien liegen auf einer eigenen Ebene obendrauf (Weiß wird durchsichtig) - Füllen hält an den Linien,
   Stift und Radierer malen nie über die Linien. Gespeichert wird beides zusammen in die Galerie.
   9.0.4: Zeichentablett und Maus - direkt aufs Bild malen, mit dem Stift je nach Druck dünner oder dicker; die zwei Tasten am
   Stift (F18/F19 von eingabe.py) tun, was das Kind unter „Mein Zeichentablett“ gewählt hat. */
import { el, franziEbenen, FRANZI_MUND_MITTE_Y } from "../gemeinsam.js";
import { kopf, ton, menue } from "./kern.js";
import { druckBreite } from "./zeichentablett.js";
import { druckAuswahl, druckFrage, druckStand } from "./druckblatt.js";      /* 9.0.4 */

const FARBEN = ["#222222", "#ff4d4d", "#ff9f1c", "#ffd23f", "#3ecf6f", "#3a86ff", "#9b5de5", "#ffffff",
                "#8a5a3b", "#ff8fc7", "#ffd9a8", "#b8f06a", "#117a65", "#7fd6ff", "#1f3a93", "#9e9e9e"];
const GROESSEN = [{ name: "fein", px: 4, st: 70 }, { name: "mittel", px: 10, st: 110 }, { name: "dick", px: 24, st: 160 },
                  { name: "riesig", px: 48, st: 240 }];
const WERKZEUGE = [{ id: "stift", sym: "✏️", name: "Stift" }, { id: "fuellen", sym: "🪣", name: "Füllen" },
                   { id: "radierer", sym: "🧽", name: "Radierer" }, { id: "linie", sym: "📏", name: "Linie" },
                   { id: "kreis", sym: "⭕", name: "Kreis" }, { id: "rechteck", sym: "⬜", name: "Rechteck" },
                   { id: "sticker", sym: "⭐", name: "Sticker" }];
const AKTIONEN = [{ id: "zurueck", sym: "↩️", name: "Rückgängig" }, { id: "wieder", sym: "↪️", name: "Doch wieder hin" }, { id: "speichern", sym: "💾", name: "Speichern" },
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
      anker: null, sticker: null, verlauf: [], wieder: [], geaendert: false, leisteI: 0, unter: null, galerie: null,
    };
    let W = 0, H = 0, farbe = null, g = null, linien = null, maske = null, zeiger = null, z = null, leiste = null, zellen = [], nameZeile = null;
    let stickerDaten = null;
    let tablett = { tasten: { 1: "rueckgaengig", 2: "radierer" }, druck: "normal" }, zug = null, vorher = "stift";
    api.hole("/api/tablett").then((d) => { tablett = d; }).catch(() => {});       /* sonst gilt die Vorgabe */

    /* ============================================================ Auswahl */
    async function zeigeAuswahl() {
      s.ansicht = "auswahl"; s.fokus = "bild"; schliesseUnter();
      hilfe.textContent = "Pfeile wählen · OK öffnen · STOP zurück";
      punkte.textContent = "";
      inhalt.replaceChildren(el("div", { class: "leise", text: "Einen Moment …" }));
      let bilder = [];
      try { bilder = (await api.hole("/api/ausmalbilder")).bilder || []; } catch (_) { /* ohne Ausmalbilder */ }
      const druck = (await druckStand(api)).aktiv;                      /* 9.0.4: nur, wenn die Eltern einen Drucker eingerichtet haben */
      if (s.ansicht !== "auswahl") return;
      const eintraege = [{ art: "frei", titel: "Frei malen", sym: "✏️" },
                         ...bilder.map((b, n) => ({ art: "bild", titel: `Ausmalbild ${n + 1}`, url: b.url })),
                         { art: "galerie", titel: "Meine Bilder", sym: "🖼️" },
                         ...(druck ? [{ art: "drucken", titel: "Ausdrucken", sym: "🖨️" }] : [])];
      const kacheln = eintraege.map((e) => el("div", { class: "ml-kachel" + (e.art === "bild" ? " ml-vorlage" : "") },
        e.url ? el("img", { src: e.url, alt: "", loading: "lazy" }) : el("span", { class: "ml-sym", text: e.sym }),
        el("b", { text: e.titel })));
      const raster = el("div", { class: "ml-auswahl" }, ...kacheln);
      inhalt.replaceChildren(el("div", { class: "ml-auswahl-rahmen" }, raster,
        bilder.length ? null : el("p", { class: "leise ml-tipp", text: "Ausmalbilder können Mama oder Papa auf der Eltern-Seite hochladen (Spiele → Malen & Ausmalbilder)." })));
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
      else starteMalen(e.art === "bild" ? e.url : null);
    }

    /* ============================================================ Malen: Aufbau */
    async function starteMalen(url) {
      s.ansicht = "malen"; s.fokus = "bild"; s.verlauf = []; s.wieder = []; zug = null; s.geaendert = false; s.anker = null; s.stift = false;
      if (s.werkzeug === "sticker" && !s.sticker) s.werkzeug = "stift";
      hilfe.textContent = "Pfeile bewegen (festhalten = schneller) · OK malen · 1–8 Farbe · 9 Größe · 0 Leiste · STOP zurück";
      if (tablett.geraet) hilfe.textContent = "Mal mit dem Stift: fester drücken = dicker · Farben und Werkzeuge rechts antippen · STOP zurück";
      const platzB = Math.floor(innerWidth * 0.72), platzH = Math.floor(innerHeight * 0.76);
      let vorlage = null;
      if (url) {
        try { vorlage = await bildLaden(url); } catch (_) { api.hinweis("Das Ausmalbild ließ sich nicht laden.", 5000); ton("fehler"); zeigeAuswahl(); return; }
        const f = Math.min(platzB / vorlage.naturalWidth, platzH / vorlage.naturalHeight);
        W = Math.round(vorlage.naturalWidth * f); H = Math.round(vorlage.naturalHeight * f);
      } else { W = platzB; H = platzH; }
      farbe = el("canvas", { class: "ml-farbe", width: W, height: H });
      linien = vorlage ? el("canvas", { class: "ml-ebene", width: W, height: H }) : null;
      zeiger = el("canvas", { class: "ml-ebene", width: W, height: H });
      g = farbe.getContext("2d", { willReadFrequently: true });
      z = zeiger.getContext("2d");
      g.fillStyle = "#fff"; g.fillRect(0, 0, W, H);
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
        gruppe("Bild", ...AKTIONEN.map((a) => zelle("aktion", a.id, el("span", { text: a.sym }), a.name))),
        nameZeile);
    }

    function zeigeLeiste() {
      if (!leiste) return;
      leiste.classList.toggle("fokus", s.fokus === "leiste");
      zellen.forEach((k, n) => {
        const art = k.dataset.art, w = k.dataset.wert;
        k.classList.toggle("aktiv", (art === "werkzeug" && w === s.werkzeug) || (art === "farbe" && +w === s.farbe) || (art === "groesse" && +w === s.groesse));
        k.classList.toggle("gewaehlt", s.fokus === "leiste" && n === s.leisteI);
      });
      const w = WERKZEUGE.find((x) => x.id === s.werkzeug);
      nameZeile.textContent = s.fokus === "leiste" ? zellen[s.leisteI].dataset.name
        : `${w.sym} ${w.name}` + (s.werkzeug === "stift" || s.werkzeug === "radierer" ? (s.stift ? " · malt" : " · OK = malen") : "")
          + (s.anker ? " · OK = fertig" : "");
      punkte.textContent = s.geaendert ? "" : (maske ? "Tipp: 🪣 Füllen und OK – die Fläche wird bunt" : "");
    }

    /* ============================================================ Malen: Zeichnen */
    function merke() {
      s.verlauf.push(g.getImageData(0, 0, W, H));
      if (s.verlauf.length > SCHRITTE_ZURUECK) s.verlauf.shift();
      s.wieder = [];
      s.geaendert = true;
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
        if (w === "stift" || w === "radierer") {
          merke(); zug = { art: w, id: e.pointerId, x: s.x, y: s.y, d: dicke(e) };
          g.fillStyle = pinselFarbe(); g.beginPath(); g.arc(s.x, s.y, zug.d / 2, 0, Math.PI * 2); g.fill();
        } else if (w === "fuellen" || w === "sticker") { s.x = Math.round(s.x); s.y = Math.round(s.y); ok(); return; }
        else { zug = { art: w, id: e.pointerId }; s.anker = { x: s.x, y: s.y }; }
        zeichneZeiger();
      });
      buehne.addEventListener("pointermove", (e) => {
        if (!frei()) return;
        wach();
        if (zug && zug.id === e.pointerId && (zug.art === "stift" || zug.art === "radierer")) {
          g.strokeStyle = pinselFarbe(); g.lineCap = "round"; g.lineJoin = "round";
          const teile = e.getCoalescedEvents?.() || [];
          for (const t of teile.length ? teile : [e]) {
            const n = ort(t);
            zug.d += (dicke(t) - zug.d) * .4;                     /* weich, damit der Strich nicht flattert */
            g.lineWidth = zug.d; g.beginPath(); g.moveTo(zug.x, zug.y); g.lineTo(n.x, n.y); g.stroke();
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

    function punkt() {
      g.fillStyle = pinselFarbe();
      g.beginPath(); g.arc(s.x, s.y, breite() / 2, 0, Math.PI * 2); g.fill();
    }

    function bewege(dx, dy, taste) {
      const jetzt = performance.now();
      s.tempo = (s.richtung === taste && jetzt - s.zeit < 260) ? Math.min(60, s.tempo * 1.2 + 1) : 7;
      s.richtung = taste; s.zeit = jetzt;
      const ax = s.x, ay = s.y;
      s.x = Math.max(0, Math.min(W - 1, Math.round(s.x + dx * s.tempo)));
      s.y = Math.max(0, Math.min(H - 1, Math.round(s.y + dy * s.tempo)));
      if (s.stift && (s.werkzeug === "stift" || s.werkzeug === "radierer")) {
        g.strokeStyle = pinselFarbe(); g.lineWidth = breite(); g.lineCap = "round"; g.lineJoin = "round";
        g.beginPath(); g.moveTo(ax, ay); g.lineTo(s.x, s.y); g.stroke();
      }
      zeichneZeiger();
    }

    function form(ctx, art, a, b) {
      ctx.strokeStyle = FARBEN[s.farbe]; ctx.lineWidth = Math.max(3, GROESSEN[s.groesse].px); ctx.lineCap = "round"; ctx.lineJoin = "round";
      ctx.beginPath();
      if (art === "linie") { ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); }
      else if (art === "rechteck") ctx.rect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y));
      else ctx.ellipse((a.x + b.x) / 2, (a.y + b.y) / 2, Math.abs(b.x - a.x) / 2 || 1, Math.abs(b.y - a.y) / 2 || 1, 0, 0, Math.PI * 2);
      ctx.stroke();
    }

    function stickerZeichnen(ctx, x, y, alpha = 1) {
      const st = s.sticker, groesse = GROESSEN[s.groesse].st;
      if (!st) return;
      ctx.save(); ctx.globalAlpha = alpha;
      if (st.text) {
        ctx.font = `${groesse}px "Noto Color Emoji", sans-serif`; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText(st.text, x, y);
      } else {
        const f = groesse / Math.max(st.bild.width, st.bild.height);
        const bw = st.bild.width * f, bh = st.bild.height * f;
        ctx.drawImage(st.bild, x - bw / 2, y - bh / 2, bw, bh);
      }
      ctx.restore();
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
      z.font = '30px "Noto Color Emoji", sans-serif'; z.textAlign = "left"; z.textBaseline = "top";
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
      if (w === "stift" || w === "radierer") { s.stift = !s.stift; if (s.stift) { merke(); punkt(); } ton("bewegen"); }
      else if (w === "fuellen") fuellen();
      else if (w === "sticker") { if (!s.sticker) { oeffneSticker(); return; } merke(); stickerZeichnen(g, s.x, s.y); ton("ok"); }
      else if (!s.anker) { s.anker = { x: s.x, y: s.y }; ton("bewegen"); }
      else { merke(); form(g, w, s.anker, s); s.anker = null; ton("ok"); }
      zeichneZeiger();
    }

    function werkzeugWaehlen(id) {
      s.werkzeug = id; s.stift = false; s.anker = null;
      if (id === "sticker") oeffneSticker();
    }

    function aktion(id) {
      if (id === "zurueck" || id === "wieder") {
        const [von, nach] = id === "zurueck" ? [s.verlauf, s.wieder] : [s.wieder, s.verlauf], b = von.pop();
        if (b) { nach.push(g.getImageData(0, 0, W, H)); g.putImageData(b, 0, 0); s.geaendert = true; ton("bewegen"); } else ton("fehler");
      }
      else if (id === "speichern") speichern();
      else if (id === "neu") { merke(); g.fillStyle = "#fff"; g.fillRect(0, 0, W, H); }
      else if (id === "auswahl") verlassen();
    }

    async function speichern(danach) {
      const aus = el("canvas", { width: W, height: H });
      const ag = aus.getContext("2d");
      ag.drawImage(farbe, 0, 0);
      if (linien) ag.drawImage(linien, 0, 0);
      try {
        await api.sende("/api/zeichnung", { bild: aus.toDataURL("image/png") });
        s.geaendert = false;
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
        { text: "🗑 Nicht speichern", aktion: () => { schliesseUnter(); s.geaendert = false; zeigeAuswahl(); } },
      ]);
      s.unter = { box: kasten, taste: (t) => { if (t === "Escape" || t === "Backspace") { schliesseUnter(); return true; } return m.taste(t) || true; } };
    }
    function schliesseUnter() { s.unter?.box.remove(); s.unter = null; if (s.ansicht === "malen" && z) zeichneZeiger(); }

    /* ============================================================ Sticker-Auswahl */
    async function oeffneSticker() {
      const kasten = el("div", { class: "overlay ml-stickerwahl" }, el("h3", { text: "⭐ Sticker aussuchen" }), el("div", { class: "leise", text: "Einen Moment …" }));
      box.append(kasten);
      const unter = { box: kasten, i: 0, kacheln: [], eintraege: [] };
      s.unter = unter;
      if (!stickerDaten) {
        try { stickerDaten = await api.hole("/api/malen/sticker"); } catch (_) { stickerDaten = { franzi: [], dinge: [], emoji: [] }; }
      }
      const franzis = await Promise.all((stickerDaten.franzi || []).map((st) => franziCanvas(st).then((c) => ({ bild: c, name: "Franzi" })).catch(() => null)));
      const dinge = await Promise.all((stickerDaten.dinge || []).map((d) => bildLaden(d.bild).then((b) => ({ bild: b, name: d.name })).catch(() => null)));
      if (s.unter !== unter) return;
      const gruppen = [["Franzi", franzis.filter(Boolean)], ["Franzis Sachen", dinge.filter(Boolean)],
                       ["Meine Sticker", (stickerDaten.emoji || []).map((e) => ({ text: e, name: "Sticker" }))]];
      const teile = [];
      for (const [titel, liste] of gruppen) {
        if (!liste.length) continue;
        teile.push(el("h4", { text: titel }), el("div", { class: "ml-st-raster" }, ...liste.map((e) => {
          const k = el("div", { class: "ml-st" }, e.text ? el("span", { text: e.text })
            : el("img", { src: e.bild.toDataURL ? e.bild.toDataURL() : e.bild.src, alt: "" }));
          const nr = unter.kacheln.length;
          k.addEventListener("click", () => { unter.i = nr; unter.taste?.("Enter"); });
          unter.kacheln.push(k); unter.eintraege.push(e);
          return k;
        })));
      }
      const tipp = stickerDaten.naechste_runden ? `Noch ${stickerDaten.naechste_runden} ${stickerDaten.naechste_runden === 1 ? "Lernrunde" : "Lernrunden"} bis zum nächsten Franzi-Sticker 🎓` : "";
      kasten.replaceChildren(el("h3", { text: "⭐ Sticker aussuchen" }),
        unter.kacheln.length ? el("div", { class: "ml-st-rahmen" }, ...teile) : el("p", { text: "Noch keine Sticker – sammle welche, dann kannst du sie hier aufkleben!" }),
        el("div", { class: "leise", text: (tipp ? tipp + " · " : "") + "Pfeile wählen · OK nehmen · STOP zurück" }));
      const zeige = () => { unter.kacheln.forEach((k, n) => k.classList.toggle("gewaehlt", n === unter.i)); unter.kacheln[unter.i]?.scrollIntoView({ block: "nearest" }); };
      zeige();
      unter.taste = (t) => {
        if (t === "Escape" || t === "Backspace") { if (!s.sticker) s.werkzeug = "stift"; schliesseUnter(); return true; }
        if (!unter.kacheln.length) return true;
        if (PFEILE[t]) { unter.i = naechstes(unter.kacheln, unter.i, t); zeige(); ton("bewegen"); return true; }
        if (t === "Enter" || t === " ") { s.sticker = unter.eintraege[unter.i]; s.werkzeug = "sticker"; ton("ok"); schliesseUnter(); return true; }
        return true;
      };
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
        else if (art === "farbe") { s.farbe = +w; if (s.werkzeug === "radierer") s.werkzeug = "stift"; }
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
      schliesse() {},
    };
  },
};
