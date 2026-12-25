/* FernsehFranzi 9.0.4 - „Mein Zeichentablett“ (unter Gestalten): die zwei Tasten am Stift selbst belegen, den Druck einstellen
 * und auf einem Blatt ausprobieren. Drückt das Kind eine Taste am Stift (F18/F19 von eingabe.py), leuchtet ihre Zeile auf -
 * so ist klar, welche Taste welche ist. ↑ ↓ wählen · ← → ändern · STOP zurück; Stift und Maus gehen genauso. */
import { el } from "../gemeinsam.js";
import { ton } from "./kern.js";

const DRUCK = [["leicht", "Schon leicht drücken reicht"], ["normal", "Normal"], ["fest", "Erst fest drücken wird dick"]];
const KURVE = { leicht: .5, normal: .9, fest: 1.6 };

/** Wie dick ein Strich bei diesem Druck (0–1) wird, als Faktor der gewählten Größe. */
export function druckBreite(druck, art) {
  return .2 + 1.3 * Math.pow(Math.max(0, Math.min(1, druck || 0)), KURVE[art] || KURVE.normal);
}

export function zeichentablettSeite(inhalt, api, fertig) {
  const z = { d: null, wahl: 0, an: 0, uhr: null, zug: null, meldung: "" };
  let knoten = null;
  const name = (id) => z.d.funktionen.find((f) => f.id === id)?.name || id;
  const ZEILEN = [["1", "Taste 1 am Stift"], ["2", "Taste 2 am Stift"], ["druck", "Druck"], ["weg", "🧹 Blatt leer machen"], ["vorgabe", "↩️ Alles wie am Anfang"]];
  const wert = (id) => (id === "druck" ? DRUCK.find(([d]) => d === z.d.druck)[1] : z.d.tasten[id] ? name(z.d.tasten[id]) : "");

  function bauen() {
    const blatt = el("canvas", { class: "zt-blatt", width: 720, height: 405 });
    const balken = el("span"), zahl = el("b", { text: "0 %" });
    const zeilen = ZEILEN.map(([id, text]) => el("div", { class: "gestalten-zeile fb-zeile zt-zeile", "data-id": id }, el("span", { text }), el("b", { class: "fb-taste" })));
    const geraet = el("p", { class: "leise zt-geraet" }), tipp = el("p", { class: "leise zt-tipp" });
    knoten = { blatt, balken, zahl, zeilen, geraet, tipp, g: blatt.getContext("2d") };
    inhalt.replaceChildren(el("div", { class: "zt" },
      el("div", { class: "zt-links" }, el("h3", { class: "fb-titel", text: "🖊️ Mein Zeichentablett" }), geraet, ...zeilen, tipp),
      el("div", { class: "zt-rechts" }, blatt, el("div", { class: "zt-druck" }, el("span", { text: "Druck" }), el("div", { class: "zt-balken" }, balken), zahl))));
    leeren();
    blatt.addEventListener("contextmenu", (e) => { e.preventDefault(); e.stopPropagation(); });
    blatt.addEventListener("pointerdown", (e) => { e.preventDefault(); try { blatt.setPointerCapture(e.pointerId); } catch (_) { /* nur bei echten Zeigern */ } z.zug = ort(e); malen(e); });
    blatt.addEventListener("pointermove", (e) => { const ff = window.FernsehFranzi?.zustand; if (ff) ff.letzteTaste = Date.now(); if (z.zug) malen(e); });
    for (const art of ["pointerup", "pointercancel"]) blatt.addEventListener(art, () => { z.zug = null; druck(0); });
  }
  const ort = (e) => { const b = knoten.blatt.getBoundingClientRect(); return { x: (e.clientX - b.left) * 720 / b.width, y: (e.clientY - b.top) * 405 / b.height }; };
  function druck(p) { knoten.balken.style.width = `${Math.round(p * 100)}%`; knoten.zahl.textContent = `${Math.round(p * 100)} %`; }
  function malen(e) {
    const g = knoten.g, teile = e.getCoalescedEvents?.() || [];
    g.strokeStyle = "#3a86ff"; g.lineCap = "round";
    for (const t of teile.length ? teile : [e]) {
      const n = ort(t);
      g.lineWidth = 22 * (t.pointerType === "pen" ? druckBreite(t.pressure, z.d.druck) : .8);
      g.beginPath(); g.moveTo(z.zug.x, z.zug.y); g.lineTo(n.x, n.y); g.stroke();
      z.zug = n;
    }
    druck(e.pointerType === "pen" ? e.pressure : .5);
  }
  function leeren() {
    const g = knoten.g;
    g.fillStyle = "#fff"; g.fillRect(0, 0, 720, 405);
    g.fillStyle = "#98a2b3"; g.font = "700 24px Nunito, sans-serif"; g.textAlign = "center";
    g.fillText("Mal hier etwas mit dem Stift!", 360, 44);
  }

  function zeige() {
    knoten.geraet.textContent = z.d.geraet ? "Dein Tablett ist angesteckt." : "Gerade ist kein Zeichentablett angesteckt.";
    knoten.zeilen.forEach((k, i) => {
      const id = ZEILEN[i][0];
      k.classList.toggle("gewaehlt", i === z.wahl);
      k.classList.toggle("zt-an", String(z.an) === id);
      k.classList.toggle("fb-eigen", Boolean(z.d.vorgabe[id] && z.d.vorgabe[id] !== z.d.tasten[id]));
      k.lastChild.textContent = i < 3 ? `◀ ${wert(id)} ▶` : "OK";
    });
    const id = ZEILEN[z.wahl][0], f = z.d.funktionen.find((x) => x.id === z.d.tasten[id]);
    knoten.tipp.textContent = z.meldung || (!f ? "Drück eine Taste am Stift: Ihre Zeile leuchtet auf."
      : f.ueberall ? "Geht in Malen, in Tux Paint und in anderen Malprogrammen." : f.tuxpaint ? "Geht in Malen und in Tux Paint." : "Geht nur in Malen, nicht in Tux Paint.");
  }
  function sichern(neu, meldung = "") {
    return api.sende("/api/tablett", neu).then((d) => { z.d = d; z.meldung = meldung; zeige(); ton("ok"); }).catch((f) => { api.hinweis(f.message); ton("fehler"); });
  }
  function weiter(richtung) {
    const id = ZEILEN[z.wahl][0], liste = id === "druck" ? DRUCK.map(([d]) => d) : z.d.funktionen.map((f) => f.id);
    if (z.wahl > 2) return;
    const neu = liste[(liste.indexOf(id === "druck" ? z.d.druck : z.d.tasten[id]) + richtung + liste.length) % liste.length];
    sichern(id === "druck" ? { druck: neu } : { tasten: { [id]: neu } });
  }

  api.hole("/api/tablett").then((d) => { z.d = d; bauen(); zeige(); })
    .catch((f) => inhalt.replaceChildren(el("div", { class: "meldung-fehler", text: f.message })));

  return {
    taste(t) {
      if (t === "Escape" || t === "Backspace") { fertig(); return true; }
      if (!z.d) return true;
      if (t === "F18" || t === "F19") {
        z.an = t === "F18" ? 1 : 2; z.wahl = z.an - 1; z.meldung = `Das war Taste ${z.an}: ${name(z.d.tasten[z.an])}`;
        clearTimeout(z.uhr); z.uhr = setTimeout(() => { z.an = 0; zeige(); }, 900);
        zeige(); ton("ok");
        return true;
      }
      z.meldung = "";
      if (t === "ArrowUp" || t === "ArrowDown") { z.wahl = Math.max(0, Math.min(ZEILEN.length - 1, z.wahl + (t === "ArrowUp" ? -1 : 1))); zeige(); ton("bewegen"); }
      else if (t === "ArrowLeft" || t === "ArrowRight") weiter(t === "ArrowLeft" ? -1 : 1);
      else if (t === "Enter" || t === " ") {
        if (z.wahl < 3) weiter(1);
        else if (ZEILEN[z.wahl][0] === "weg") { leeren(); ton("ok"); }
        else sichern({ tasten: z.d.vorgabe, druck: "normal" }, "Alles ist wieder wie am Anfang.");
      }
      return true;
    },
    schliesse() { clearTimeout(z.uhr); },
  };
}
