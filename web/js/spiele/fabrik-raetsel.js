/* FernsehFranzi 9.0.2 - die Rätsel der Detektivfälle, ganz mit Pfeilen und OK (Ziffern und Buchstaben gehen auch direkt):
 * Zahlenschloss, Geheimschrift (jeder Buchstabe lässt sich drehen), Karte mit Zielfeld und Schiebe-Rätsel.
 * raetsel(b, r, {zurueck, geloest(), minus(punkte, tipp)}) */
import { el } from "../gemeinsam.js";
import { knopf, waehlbar, stoss } from "../bausteine.js";
import { ton } from "./kern.js";
import { txt, einpassen } from "./fabrik-teile.js";

const ABC = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";

/** Nächster Zug auf dem kürzesten Weg (IDA* mit Manhattan-Abstand). Rückgabe: Feld, dessen Teil in die Lücke rutscht, oder -1 */
export function naechsterZug(start, n) {
  const leer = n * n - 1, feld = start.slice();
  const ab = (t, i) => Math.abs((t % n) - (i % n)) + Math.abs(Math.floor(t / n) - Math.floor(i / n));
  const nachbarn = (l) => [l % n ? l - 1 : -1, l % n < n - 1 ? l + 1 : -1, l - n, l + n].filter((p) => p >= 0 && p < n * n);
  let h = feld.reduce((s, t, i) => s + (t === leer ? 0 : ab(t, i)), 0), knoten = 0, erster = -1;
  const suche = (luecke, g, grenze, woher) => {
    if (g + h > grenze) return g + h;
    if (!h) return -1;
    if (++knoten > 400000) return Infinity;
    let min = Infinity;
    for (const p of nachbarn(luecke)) {
      if (p === woher) continue;
      const t = feld[p], d = ab(t, luecke) - ab(t, p);
      feld[luecke] = t; feld[p] = leer; h += d;
      const w = suche(p, g + 1, grenze, luecke);
      feld[p] = t; feld[luecke] = leer; h -= d;
      if (w === -1) { if (!g) erster = p; return -1; }
      if (w < min) min = w;
    }
    return min;
  };
  for (let grenze = h; grenze < 60 && h;) { const w = suche(feld.indexOf(leer), 0, grenze, -1); if (w === -1) break; if (w === Infinity) return nachbarn(feld.indexOf(leer))[0]; grenze = w; }
  return erster;
}
/** Pfeil schiebt das Teil neben der Lücke hinein (→ schiebt das linke Teil nach rechts), wie im Schiebe-Puzzle */
export function schiebe(feld, n, taste) {
  const l = feld.indexOf(n * n - 1), x = l % n, y = Math.floor(l / n);
  const [dx, dy] = { ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[taste];
  if (x + dx < 0 || x + dx >= n || y + dy < 0 || y + dy >= n) return null;
  const neu = feld.slice(), p = (y + dy) * n + x + dx;
  [neu[l], neu[p]] = [neu[p], neu[l]];
  return neu;
}

export function raetsel(b, r, o) {
  let fertig = false;
  const meldung = el("p", { class: "fa-meldung", role: "status" });
  const sage = (t, art = "") => { meldung.textContent = t; meldung.className = "fa-meldung " + art; };
  const gut = (wo) => { fertig = true; wo?.classList.add("gut"); sage(`Richtig! +${r.plus} Punkte`, "gut"); ton("sieg"); setTimeout(() => { if (!b.zu && meldung.isConnected) o.geloest(); }, 1300); };
  const daneben = (text) => { ton("fehler"); if (r.minus) o.minus(r.minus, false); sage(text + (r.minus ? ` −${r.minus} Punkte` : ""), "schlecht"); };
  const tippGeben = (text) => { ton("ok"); o.minus(r.tipp_minus, true); sage(text + (r.tipp_minus ? ` (−${r.tipp_minus} Punkte)` : ""), "tipp"); };
  const tippKnopf = (tun) => knopf(`Tipp${r.tipp_minus ? ` (−${r.tipp_minus})` : ""}`, () => { if (!fertig) tun(); }, "leise-knopf");
  function seite(arbeit, tasten, taste, start = null, klasse = "") {
    const text = el("div", { class: "fa-anleitung" }, r.einleitung ? txt("p", "", r.einleitung) : null);
    const teile = b.blatt([
      el("div", { class: "fa-akte b-papier fa-raetsel " + klasse }, txt("span", "fa-lasche", "Rätsel"), el("div", { class: "fa-blatt" }, txt("h1", "", r.titel), text, ...arbeit, meldung)),
      b.tasten(...tasten)], { zurueck: () => { if (!fertig) o.zurueck(); }, start, liest: () => [r.titel, r.einleitung, r.aufgabe, r.hilfe].join(". "), taste: (t, fokus) => fertig || taste?.(t, fokus) });
    einpassen(text, [2.9, 2.7, 2.5, 2.4]);
    return teile;
  }

  /* ------------------------------------------------ Zahlenschloss und Geheimschrift: eine Reihe Räder */
  function raeder(zeichen, anfang) {
    const wert = [...anfang], n = wert.length, geheim = r.art === "chiffre";
    const knoten = wert.map((w, i) => waehlbar(el("button", { class: "fa-rad", type: "button", tabindex: "-1", "data-i": String(i), "aria-label": `Stelle ${i + 1}` }, el("small", { text: "↑" }), el("b", { text: w || "?" }), el("small", { text: "↓" })), () => pruefen()));
    const setze = (i, w) => { wert[i] = w; knoten[i].querySelector("b").textContent = w; knoten[i].classList.toggle("anders", geheim && w !== anfang[i]); sage(""); };
    const pruefen = () => {
      if (fertig) return;
      const offen = wert.findIndex((w) => !w);
      if (offen >= 0) { fokus.waehle(knoten[offen]); sage("Da fehlt noch eine Ziffer."); ton("anschlag"); return; }
      if (wert.join("") === r.loesung) gut(reihe); else daneben(geheim ? "Das ergibt noch kein Wort." : "Das Schloss bleibt zu.");
    };
    const los = knopf("Prüfen", pruefen), tipp = tippKnopf(() => tippGeben(geheim ? `Das Wort beginnt mit ${r.loesung[0]} und endet mit ${r.loesung.at(-1)}.` : `Die erste Ziffer ist ${r.loesung[0]}, die letzte ist ${r.loesung.at(-1)}.`));
    const reihe = el("div", { class: "fa-raeder" + (geheim ? " geheim" : "") }, ...knoten.map((k, i) => el("div", {}, geheim ? txt("i", "", r.aufgabe[i]) : null, k)));
    const { fokus } = seite([geheim ? null : txt("div", "fa-aufgabe", r.aufgabe), txt("p", "fa-hilfe", r.hilfe), reihe, el("div", { class: "fa-knoepfe" }, los, tipp)].filter(Boolean),
      [["↑ ↓", geheim ? "Buchstaben drehen" : "Ziffer drehen"], ["← →", "Stelle"], ["OK", "prüfen"]], (t, f) => {
        const i = f.jetzt() ? knoten.indexOf(f.jetzt()) : -1;
        if (i < 0) {                                              /* auf den Knöpfen: ← vom ersten Knopf zurück zum letzten Rad */
          if ((t === "ArrowLeft" && f.jetzt() === los) || t === "ArrowUp") { f.waehle(knoten[n - 1]); ton("bewegen"); return true; }
          return false;
        }
        if (t === "ArrowUp" || t === "ArrowDown") {
          const alt = wert[i] ? zeichen.indexOf(wert[i]) : -1, vor = t === "ArrowUp" ? 1 : -1;
          setze(i, zeichen[alt < 0 ? (vor > 0 ? 0 : zeichen.length - 1) : (alt + vor + zeichen.length) % zeichen.length]);
          ton("bewegen"); return true;
        }
        if (t === "ArrowRight") { f.waehle(knoten[i + 1] || los); ton("bewegen"); return true; }
        if (t === "ArrowLeft") { if (i) { f.waehle(knoten[i - 1]); ton("bewegen"); } else { stoss(knoten[0], -1, 0); ton("anschlag"); } return true; }
        if (t.length === 1 && zeichen.includes(t.toUpperCase())) { setze(i, t.toUpperCase()); f.waehle(knoten[i + 1] || los); ton("bewegen"); return true; }
        return false;
      }, knoten[0]);
  }

  /* ------------------------------------------------ Karte: das gesuchte Feld wählen */
  function karte() {
    const felder = r.felder.flatMap((zeile, y) => zeile.map((f, x) => waehlbar(txt("button", "fa-feld" + (f ? "" : " leer"), f), (k) => {
      if (fertig) return;
      if (y === r.ziel[0] && x === r.ziel[1]) { gut(k); return; }
      stoss(k, 1, 0); daneben("Das ist es noch nicht.");
    })));
    felder.forEach((k) => { k.type = "button"; k.tabIndex = -1; });
    const gitter = el("div", { class: "fa-karte-gitter", style: `--n: ${r.felder[0].length}` }, ...felder);
    const mitte = felder[Math.floor(r.felder.length / 2) * r.felder[0].length];
    seite([el("div", { class: "fa-zweispaltig" }, gitter, el("div", {}, txt("div", "fa-aufgabe", r.aufgabe), txt("p", "fa-hilfe", r.hilfe), tippKnopf(() => tippGeben(r.tipp || r.hilfe))))],
      [["← → ↑ ↓", "Feld suchen"], ["OK", "wählen"]], null, mitte);
  }

  /* ------------------------------------------------ Schiebe-Rätsel */
  function schieben() {
    const n = r.spalten;
    let feld = r.start.slice(), sicher = 0;
    const gitter = el("div", { class: "fa-schieben", style: `--n: ${n}` }), ziel = el("div", { class: "fa-schieben klein", style: `--n: ${n}` }, ...r.symbole.map((s) => txt("i", s ? "" : "leer", s)));
    const male = () => {
      gitter.replaceChildren(...feld.map((t, i) => txt("i", t === r.leer ? "leer" : t === i ? "richtig" : "", r.symbole[t])));
      if (feld.every((t, i) => t === i)) gut(gitter);
    };
    const { fokus } = seite([el("div", { class: "fa-zweispaltig" }, gitter, el("div", {}, el("h2", { text: "So soll es aussehen:" }), ziel, el("p", { class: "fa-hilfe", text: "Die Pfeile schieben ein Teil in die Lücke." })))],
      [["← → ↑ ↓", "schieben"], ["OK", `Tipp: ein Zug (−${r.tipp_minus})`]], (t) => {
        if (/^Arrow/.test(t)) {
          const neu = schiebe(feld, n, t);
          sicher = 0;
          if (!neu) { stoss(gitter, t === "ArrowLeft" ? -1 : t === "ArrowRight" ? 1 : 0, t === "ArrowUp" ? -1 : t === "ArrowDown" ? 1 : 0); ton("anschlag"); return true; }
          feld = neu; sage(""); ton("bewegen"); male();
          return true;
        }
        if (t === "Enter" || t === " ") {
          if (Date.now() - sicher > 6000) { sicher = Date.now(); sage(`Noch einmal OK: Ein Teil rückt richtig (−${r.tipp_minus} Punkte).`, "tipp"); ton("bewegen"); return true; }
          const p = naechsterZug(feld, n), l = feld.indexOf(r.leer);
          if (p >= 0) { [feld[l], feld[p]] = [feld[p], feld[l]]; tippGeben("Ein Teil ist gerückt."); sicher = Date.now(); male(); }
          return true;
        }
        return false;
      }, null, "ohne-fokus");
    void fokus;
    male();
  }

  if (r.art === "code") raeder("0123456789", Array(r.loesung.length).fill(""));
  else if (r.art === "chiffre") raeder(ABC, r.aufgabe);
  else if (r.art === "karte") karte();
  else schieben();
}
