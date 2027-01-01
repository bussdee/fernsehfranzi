/* FernsehFranzi 9.0.2 - Detektivfall: ein Spieler für alle Fälle, gesteuert allein aus den Spieldaten (fabrikspiele.py).
 * Einleitung → Karte mit Orten → untersuchen, Rätsel lösen, verhören, Hinweise kombinieren → Anklage → Auflösung mit Punkten.
 * Der Stand wird nach jedem Schritt gesichert; STOP geht überall eine Ebene zurück. */
import { andenkenKarte } from "./spielstand.js";
import { el } from "../gemeinsam.js";
import { knopf } from "../bausteine.js";
import { ton, konfetti } from "./kern.js";
import { txt, motiv, marke, kopfzeile, karte, einpassen, zustandszeile } from "./fabrik-teile.js";
import { raetsel } from "./fabrik-raetsel.js";

const LEER = { hinweise: [], aktionen: [], orte: [], frei: [], raetsel: [], personen: [], fragen: [], kombis: [], sekunden: 0, fehler: 0, tipps: 0, minus: 0 };
const mehrzahl = (n, eins, viele) => `${n} ${n === 1 ? eins : viele}`;

/** Punkte aus dem Stand: laufend und am Ende dieselben Zeilen, damit die Abrechnung immer aufgeht */
export function abrechnung(fall, l, ende = false) {
  const w = fall.wertung, summe = (liste, wert) => liste.reduce((n, x) => n + wert(x), 0);
  const aktionen = Object.fromEntries(fall.orte.flatMap((o) => o.aktionen).map((a) => [a.id, a]));
  const raetselP = summe(l.raetsel, (id) => aktionen[id]?.raetsel?.plus || 0), kombiP = summe(l.kombis, (id) => fall.kombis.find((k) => k.id === id)?.punkte || 0);
  const zeilen = [];
  if (!ende) return w.start + l.hinweise.length * w.hinweis + raetselP + kombiP - l.minus;
  const min = Math.floor(l.sekunden / 60), echte = l.hinweise.filter((h) => !fall.hinweise[h].falsche_spur).length, hinweisP = l.hinweise.length * w.hinweis + echte * w.ende_hinweis;
  zeilen.push(["Grundpunkte", w.ende_basis], [`Hinweise (${l.hinweise.length} von ${Object.keys(fall.hinweise).length})`, hinweisP],
    [`Zeitbonus (${mehrzahl(min, "Minute", "Minuten")})`, w.zeitbonus.find((z) => min < z.unter_minuten)?.punkte || 0]);
  if (fall.orte.some((o) => o.aktionen.some((a) => a.raetsel))) zeilen.push([`Rätsel (${l.raetsel.length})`, raetselP]);
  if (fall.kombis.length) zeilen.push([`Kombinationen (${l.kombis.length})`, kombiP]);
  if (l.minus) zeilen.push(["Abzüge" + (l.tipps ? ` (${mehrzahl(l.tipps, "Tipp", "Tipps")})` : ""), -l.minus]);
  const gesamt = Math.max(0, summe(zeilen, (z) => z[1]));
  return { zeilen, gesamt, rang: w.raenge.find((r) => gesamt >= r.ab)?.name || "" };
}

export function detektiv(b, fall, stand, { zurueck }) {
  let l = { ...structuredClone(LEER), ...(stand.lauf || {}) }, seit = performance.now(), wahl = {}, merkOrt = "";
  const H = fall.hinweise, alleHinweise = Object.keys(H).length;
  const hat = (liste, x) => l[liste].includes(x), nimm = (liste, x) => { if (x && !hat(liste, x)) { l[liste].push(x); return true; } return false; };
  const uhr = () => { const j = performance.now(); l.sekunden += Math.min(1800, (j - seit) / 1000); seit = j; };
  const sichere = () => { uhr(); return b.sichere({ art: "detektiv", id: fall.id, lauf: { ...l, sekunden: Math.round(l.sekunden) } }); };
  const hinaus = () => { sichere(); zurueck(); };
  const minus = (n, tipp) => { l.minus += n; if (tipp) l.tipps++; sichere(); };
  const marken = () => { uhr(); return [marke("🔍", `${l.hinweise.length}/${alleHinweise}`, "Hinweise"), marke("⭐", String(abrechnung(fall, l)), "Punkte"), marke("⏳", `${Math.floor(l.sekunden / 60)} min`, "Zeit")]; };
  const ortFrei = (o) => l.hinweise.length >= o.ab;
  const bekannt = (v) => !v.braucht_frei || hat("frei", v.braucht_frei);
  const bereit = (k) => !hat("kombis", k.id) && k.braucht.every((h) => hat("hinweise", h));

  /** Hinweis in die Mappe: Rückgabe true, wenn er neu ist. Neues wird gemeldet (Ort offen, Kombination möglich) */
  function hinweisDazu(id) {
    const orte = fall.orte.filter((o) => !ortFrei(o)), kombis = fall.kombis.filter(bereit), anklage = l.hinweise.length >= fall.anklage.ab;
    if (!nimm("hinweise", id)) return [];
    const neu = orte.filter(ortFrei).map((o) => `Neuer Ort auf der Karte: ${o.name}`);
    for (const k of fall.kombis) if (bereit(k) && !kombis.includes(k)) neu.push(`Diese Hinweise passen zusammen: „${k.name}“. Schau unter Kombinieren!`);
    if (!anklage && l.hinweise.length >= fall.anklage.ab) neu.push(`Ihr habt genug Hinweise: „${fall.anklage.knopf}“ ist jetzt möglich.`);
    return neu;
  }
  function zeigeHinweis(id, neu, weiter) {
    const h = H[id];
    b.lesen({ marke: "Neuer Hinweis", titel: h.name, bild: h.bild, symbol: h.symbol, text: h.text, stempel: fall.wertung.hinweis ? `+${fall.wertung.hinweis}` : "Beweis", zusatz: neu.join("\n") }, weiter);
    ton("punkt");
  }

  /* ---------------------------------------------------------------- Einleitung */
  function einleitung(i = 0) {
    const e = fall.einleitung[i];
    if (!e) { sichere(); return zentrale(); }
    return b.lesen({ marke: e.schritt || `Fall ${fall.nr}`, titel: e.titel, bild: e.bild, breit: Boolean(e.bild), text: e.text }, () => einleitung(i + 1),
      { knopfText: i === fall.einleitung.length - 1 ? "Los geht’s!" : "Weiter", zurueck: i ? () => einleitung(i - 1) : zurueck });
  }

  /* ---------------------------------------------------------------- Karte */
  function tippDerGang() {
    const t = fall.tipps;
    if (!t) return null;
    let nr = 0;
    t.hinweise.forEach((h, i) => { if (hat("hinweise", h)) nr |= 1 << i; });
    t.orte.forEach((o, i) => { if (hat("orte", o)) nr |= 1 << (t.hinweise.length + i); });
    return t.liste[t.tabelle[nr]] || null;
  }
  function zentrale() {
    const tipp = tippDerGang(), viele = fall.orte.length > 6;
    const orte = fall.orte.map((o) => {
      const frei = ortFrei(o), war = hat("orte", o.id), fertig = o.aktionen.filter((a) => hat("aktionen", a.id)).length;
      const k = karte("fa-ort" + (frei ? "" : " zu"), () => ort(o), motiv(frei ? o : { symbol: "🔒" }), el("span", { class: "fa-karte-text" }, txt("b", "", o.name),
        viele || !frei ? null : txt("small", "", o.text), zustandszeile(!frei ? "" : !war ? "neu" : fertig === o.aktionen.length ? "fertig" : "", !frei ? `noch ${mehrzahl(o.ab - l.hinweise.length, "Hinweis", "Hinweise")}`
          : !war ? "Neu" : fertig === o.aktionen.length ? "alles untersucht" : `${fertig} von ${o.aktionen.length}`)));
      k.dataset.info = frei ? o.text : "Noch gesperrt. Findet erst mehr Hinweise.";
      if (o.id === merkOrt) k.dataset.start = "";
      return k;
    });
    const fehlen = fall.anklage.ab - l.hinweise.length, kNeu = fall.kombis.filter(bereit).length;
    const info = (k, text) => { k.dataset.info = text; return k; };
    const leiste = [
      info(knopf(`Beweismappe (${l.hinweise.length})`, () => { ton("ok"); mappe(); }), "Alle Hinweise, die ihr gefunden habt."),
      fall.verdaechtige.length ? info(knopf("Verhören", () => verdaechtige(), l.hinweise.length < fall.verhoer_ab ? "zu" : ""), "Mit den Verdächtigen sprechen.") : null,
      fall.kombis.length ? info(knopf("Kombinieren" + (kNeu ? ` (${kNeu} neu)` : ""), () => { ton("ok"); kombinieren(); }, kNeu ? "ruft" : ""), "Hinweise zusammensetzen, die zusammengehören.") : null,
      info(knopf(fall.anklage.knopf, () => { if (fehlen > 0) { ton("anschlag"); b.melde(`Dafür braucht ihr noch ${mehrzahl(fehlen, "Hinweis", "Hinweise")}.`); } else { ton("ok"); wahl = {}; anklage(0); } }, fehlen > 0 ? "zu" : "ruft"),
        fehlen > 0 ? `Dafür braucht ihr noch ${mehrzahl(fehlen, "Hinweis", "Hinweise")}.` : "Ihr habt genug Hinweise. Wer war es?")];
    const zeile = tipp ? el("div", { class: "fa-tipp b-papier" }, motiv(tipp), el("div", {}, txt("b", "", tipp.name), txt("span", "", tipp.text))) : el("p", { class: "fa-info" });
    b.blatt([kopfzeile(fall.titel, `Fall ${fall.nr} · Wohin geht ihr?`, ...marken()), zeile, el("div", { class: "fa-orte" + (viele ? " viele" : "") }, ...orte), el("div", { class: "fa-leiste" }, ...leiste.filter(Boolean)),
      b.tasten(["← → ↑ ↓", "wählen"], ["OK", "öffnen"])],
      { klasse: "fa-zentrale", zurueck: hinaus, beiWahl: tipp ? null : (k) => { zeile.textContent = k?.dataset.info || ""; }, liest: () => (tipp ? `${tipp.name}: ${tipp.text}` : zeile.textContent) });
  }

  /* ---------------------------------------------------------------- Ort */
  function ort(o) {
    if (!ortFrei(o)) { ton("anschlag"); b.melde(o.gesperrt || `Hier ist noch zu. Ihr braucht noch ${mehrzahl(o.ab - l.hinweise.length, "Hinweis", "Hinweise")}.`); return; }
    merkOrt = o.id; ton("ok");
    if (nimm("orte", o.id)) { sichere(); umschauen(o); } else tatort(o);
  }
  function umschauen(o) {
    const text = o.szene + (o.nebenbei ? "\n\n" + o.nebenbei : "");
    b.lesen({ marke: "Ihr seht euch um", titel: o.name, bild: o.bild, symbol: o.symbol, text }, () => tatort(o));
  }
  function tatort(o, start = "") {
    const taten = o.aktionen.filter((a) => !a.braucht_frei || hat("frei", a.braucht_frei)).map((a) => {
      const fertig = hat("aktionen", a.id), zu = a.braucht_aktion && !hat("aktionen", a.braucht_aktion);
      const k = karte("fa-tat" + (zu ? " zu" : fertig ? " fertig" : ""), () => (zu ? (ton("anschlag"), b.melde(a.gesperrt || "Das geht noch nicht.")) : tue(o, a)), motiv({ symbol: zu ? "🔒" : a.symbol }),
        el("span", { class: "fa-karte-text" }, txt("b", "", a.name), txt("small", "", zu ? a.gesperrt : a.text)), fertig ? zustandszeile("fertig", "") : a.raetsel ? el("em", { text: "Rätsel" }) : null);
      if (a.id === start) k.dataset.start = "";
      return k;
    });
    const noch = o.aktionen.some((a) => !hat("aktionen", a.id) && (!a.braucht_frei || hat("frei", a.braucht_frei)));
    const nochmal = knopf("Umgebung noch einmal ansehen", () => { ton("ok"); umschauen(o); }, "leise-knopf"), karteK = knopf("Zurück zur Karte", () => { ton("ok"); zentrale(); }, "leise-knopf");
    if (!noch && !taten.some((k) => "start" in k.dataset)) karteK.dataset.start = "";
    b.blatt([kopfzeile(o.name, o.text, ...marken()), el("div", { class: "fa-tatort" }, el("div", { class: "fa-foto b-papier" }, motiv(o)), el("div", { class: "fa-taten" }, ...taten, el("div", { class: "fa-knoepfe" }, karteK, nochmal))),
      b.tasten(["↑ ↓", "wählen"], ["OK", "untersuchen"])], { klasse: "fa-ortseite", zurueck: zentrale, liest: () => o.aktionen.map((a) => a.name).join(". ") });
  }
  function tue(o, a) {
    ton("ok");
    if (hat("aktionen", a.id)) return ergebnis(o, a, []);
    if (a.raetsel && !hat("raetsel", a.id)) return raetsel(b, a.raetsel, { minus, zurueck: () => tatort(o, a.id), geloest() { nimm("raetsel", a.id); fertig(o, a); } });
    return fertig(o, a);
  }
  function fertig(o, a) {
    nimm("aktionen", a.id);
    a.gibt_frei.forEach((u) => nimm("frei", u));
    const neu = a.hinweis ? hinweisDazu(a.hinweis) : null;
    sichere();
    ergebnis(o, a, neu);
  }
  function ergebnis(o, a, neu) {
    const zurueckZu = () => { const naechste = o.aktionen.find((x) => !hat("aktionen", x.id)); tatort(o, neu && neu.length === 0 && hat("aktionen", a.id) && !naechste ? "" : (naechste || a).id); };
    b.lesen({ marke: o.name, titel: a.name, symbol: a.symbol, text: a.ergebnis }, () => (a.hinweis && neu !== null ? zeigeHinweis(a.hinweis, neu, zurueckZu) : zurueckZu()));
  }

  /* ---------------------------------------------------------------- Verhöre */
  function verdaechtige(start = "") {
    if (l.hinweise.length < fall.verhoer_ab) { ton("anschlag"); b.melde(`Untersucht erst die Orte! Ihr braucht noch ${mehrzahl(fall.verhoer_ab - l.hinweise.length, "Hinweis", "Hinweise")}.`); return; }
    ton("ok");
    const wer = fall.verdaechtige.filter(bekannt), fehlen = fall.verdaechtige.length - wer.length;
    const karten = wer.map((v) => {
      const k = karte("fa-person", () => { ton("ok"); verhoer(v); }, motiv(v), el("span", { class: "fa-karte-text" }, txt("b", "", v.name), txt("small", "", v.rolle), zustandszeile(hat("personen", v.id) ? "fertig" : "neu", hat("personen", v.id) ? "verhört" : "Neu")));
      if (v.id === start) k.dataset.start = "";
      return k;
    });
    b.blatt([kopfzeile("Verhöre", "Mit wem sprecht ihr?", ...marken()), el("div", { class: "fa-personen" }, ...karten),
      fehlen ? el("p", { class: "fa-info", text: `${mehrzahl(fehlen, "Person kennt", "Personen kennt")} ihr noch nicht. Untersucht weiter die Orte.` }) : null, b.tasten(["← →", "wählen"], ["OK", "befragen"])],
      { klasse: "fa-verhoere", zurueck: zentrale });
  }
  function verhoer(v) {
    if (nimm("personen", v.id)) sichere();
    if (v.gespraech) gespraech(v, v.gespraech.start); else fragen(v);
  }
  function fragen(v, start = "") {
    const reihe = v.fragen.map((q) => {
      const war = hat("fragen", `${v.id}:${q.id}`);
      const k = karte("fa-tat" + (war ? " fertig" : ""), () => { ton("ok"); if (nimm("fragen", `${v.id}:${q.id}`)) sichere(); b.lesen({ marke: v.name, titel: q.frage, bild: v.bild, symbol: v.symbol, text: q.antwort, stempel: q.marke }, () => fragen(v, (v.fragen.find((x) => !hat("fragen", `${v.id}:${x.id}`)) || q).id)); },
        motiv({ symbol: "❓" }), el("span", { class: "fa-karte-text" }, txt("b", "", q.frage)), war ? txt("em", q.art === "lie" ? "luege" : "fertig", q.marke) : null);
      if (q.id === start) k.dataset.start = "";
      return k;
    });
    const fertig_ = v.fragen.every((q) => hat("fragen", `${v.id}:${q.id}`)), zur = knopf("Fertig gefragt", () => verdaechtige(v.id), "leise-knopf");
    if (fertig_) { reihe.forEach((k) => delete k.dataset.start); zur.dataset.start = ""; }
    b.blatt([kopfzeile(v.name, v.rolle, ...marken()), el("div", { class: "fa-tatort" }, el("div", { class: "fa-foto b-papier" }, motiv(v)), el("div", { class: "fa-taten" }, txt("p", "fa-hilfe", v.text), ...reihe, el("div", { class: "fa-knoepfe" }, zur))),
      b.tasten(["↑ ↓", "wählen"], ["OK", "fragen"])], { klasse: "fa-ortseite", zurueck: () => verdaechtige(v.id), liest: () => v.text });
  }
  function gespraech(v, id, weg = []) {
    const g = v.gespraech.knoten[id], neu = g.hinweis ? !hat("hinweise", g.hinweis) : false, meldungen = neu ? hinweisDazu(g.hinweis) : [];
    if (neu) { sichere(); ton("punkt"); }
    const text = txt("div", "fa-text", g.text);
    const antworten = g.wahl.map((w) => karte("fa-tat", () => { ton("ok"); if (w.weiter) gespraech(v, w.weiter, [...weg, id]); else verdaechtige(v.id); }, el("span", { class: "fa-karte-text" }, txt("b", "", w.text)), el("em", { text: w.weiter ? "→" : "Ende" })));
    b.blatt([kopfzeile(v.name, v.rolle, ...marken()), el("div", { class: "fa-tatort" }, el("div", { class: "fa-foto b-papier" }, motiv(v), txt("p", "", v.text)), el("div", { class: "fa-taten" }, el("div", { class: "fa-sprechblase b-papier" }, text), ...antworten,
        neu ? txt("p", "fa-neuigkeit", [`Neue Aussage in der Mappe: ${H[g.hinweis].name}`, ...meldungen].join("\n")) : null)),
      b.tasten(["↑ ↓", "wählen"], ["OK", "sagen"])], { klasse: "fa-ortseite", zurueck: () => verdaechtige(v.id), liest: () => g.text });
    einpassen(text, [3.3, 3, 2.7, 2.5, 2.4]);
  }

  /* ---------------------------------------------------------------- Mappe und Kombinationen */
  const hinweisKlein = (h) => el("div", { class: "fa-hinweis b-papier" }, motiv(H[h]), txt("h2", "", H[h].name), H[h].marke || H[h].kurz ? txt("p", "fa-hilfe", H[h].marke || H[h].kurz) : null, txt("p", "fa-text", H[h].text));
  function mappe() {
    if (!l.hinweise.length) return b.frage("Die Mappe ist noch leer.", "Untersucht die Orte auf der Karte und sammelt Hinweise!", [["Zur Karte", zentrale]], { zurueck: zentrale, symbol: "📋" });
    const rechts = el("div", { class: "fa-detail" });
    const liste = l.hinweise.map((h) => { const k = karte("fa-zeile", () => { ton("ok"); b.lesen({ marke: "Beweismappe", titel: H[h].name, bild: H[h].bild, symbol: H[h].symbol, text: H[h].text }, mappe); }, motiv(H[h]), txt("b", "", H[h].name)); k.dataset.h = h; return k; });
    b.blatt([kopfzeile("Beweismappe", fall.mappe_text || "Alles, was ihr herausgefunden habt.", ...marken()), el("div", { class: "fa-mappe" }, el("div", { class: "fa-liste", "data-rollt": "" }, ...liste), rechts),
      b.tasten(["↑ ↓", "ansehen"], ["OK", "groß lesen"])],
      { klasse: "fa-mappenseite", zurueck: zentrale, liest: () => rechts.querySelector(".fa-text")?.textContent,
        beiWahl: (k) => { if (!k || rechts.dataset.h === k.dataset.h) return; rechts.dataset.h = k.dataset.h; rechts.replaceChildren(hinweisKlein(k.dataset.h)); einpassen(rechts.querySelector(".fa-text"), [2.8, 2.6, 2.4]); } });
    return undefined;
  }
  function kombinieren(start = "") {
    const karten = fall.kombis.map((k) => {
      const da = k.braucht.filter((h) => hat("hinweise", h)), fertig_ = hat("kombis", k.id), geht = bereit(k);
      const teile = el("span", { class: "fa-teile" }, ...k.braucht.map((h) => (hat("hinweise", h) ? motiv(H[h]) : el("span", { class: "fa-symbol fehlt", text: "?" }))));
      const x = karte("fa-kombi" + (geht ? " ruft" : fertig_ ? " fertig" : " zu"), () => {
        if (!geht && !fertig_) { ton("anschlag"); b.melde("Da fehlt noch etwas. Sucht weiter nach Hinweisen!"); return; }
        ton(geht ? "sieg" : "ok");
        if (geht) { nimm("kombis", k.id); sichere(); }
        b.lesen({ marke: "Kombination", titel: k.name, symbol: "🧩", text: k.text + "\n\n" + k.braucht.map((h) => "• " + H[h].name).join("\n"), stempel: `+${k.punkte}` }, () => kombinieren(k.id));
      }, teile, el("span", { class: "fa-karte-text" }, txt("b", "", k.name), zustandszeile(geht ? "neu" : fertig_ ? "fertig" : "", geht ? "Jetzt kombinieren!" : fertig_ ? `+${k.punkte} Punkte` : `${da.length} von ${k.braucht.length} Hinweisen`)));
      if (k.id === start) x.dataset.start = "";
      return x;
    });
    b.blatt([kopfzeile("Kombinieren", "", ...marken()), txt("p", "fa-info", fall.kombi_text), el("div", { class: "fa-kombis" }, ...karten), b.tasten(["← → ↑ ↓", "wählen"], ["OK", "kombinieren"])],
      { klasse: "fa-kombiseite", zurueck: zentrale, liest: () => fall.kombi_text });
  }

  /* ---------------------------------------------------------------- Anklage */
  const schritte = fall.anklage.schritte;
  function anklage(nr, warnung = "") {
    const s = schritte[nr], kopf = kopfzeile(s.frage, `${fall.anklage.knopf} · Schritt ${nr + 1} von ${schritte.length}`, ...marken()), warn = warnung ? txt("p", "fa-warnung", warnung) : null;
    const vorher = () => (nr ? anklage(nr - 1) : zentrale());
    const weiter = () => { ton("ok"); if (nr < schritte.length - 1) anklage(nr + 1); else sicher(); };
    if (s.art === "wahl") {
      const optionen = s.optionen.filter((x) => x.id !== wahl[s.ohne_wahl_aus]);
      const karten = optionen.map((x) => { const k = karte("fa-option" + (x.bild || x.symbol ? "" : " ohne"), () => { wahl[s.id] = x.id; weiter(); }, x.bild || x.symbol ? motiv(x) : null, el("span", { class: "fa-karte-text" }, txt("b", "", x.name), txt("small", "", x.text))); if (x.id === wahl[s.id]) k.dataset.start = ""; return k; });
      b.blatt([kopf, warn, el("div", { class: "fa-optionen" + (optionen.length > 3 ? " viele" : "") }, ...karten), b.tasten(["← → ↑ ↓", "wählen"], ["OK", "nehmen"])], { klasse: "fa-anklage", zurueck: vorher, liest: () => [s.frage, ...optionen.map((x) => x.name)].join(". ") });
      return;
    }
    const an = new Set((wahl[s.id] || []).filter((h) => hat("hinweise", h)));
    const zahl = el("p", { class: "fa-zahl" }), los = knopf("Weiter", () => { if (an.size < s.mindestens) { ton("anschlag"); b.melde(`Wählt noch ${mehrzahl(s.mindestens - an.size, "Beweis", "Beweise")}.`); return; } wahl[s.id] = [...an]; weiter(); });
    const male = () => { zahl.textContent = s.hoechstens ? `${an.size} von ${s.hoechstens} gewählt` : `${an.size} gewählt`; los.classList.toggle("zu", an.size < s.mindestens); zeilen.forEach((k) => { k.classList.toggle("an", an.has(k.dataset.h)); k.setAttribute("aria-pressed", String(an.has(k.dataset.h))); }); };
    const zeilen = l.hinweise.map((h) => { const k = karte("fa-zeile", () => {
      if (an.has(h)) an.delete(h); else if (s.hoechstens && an.size >= s.hoechstens) { ton("anschlag"); b.melde(`Mehr als ${s.hoechstens} gehen nicht. Nehmt erst einen Beweis wieder weg.`); return; } else an.add(h);
      ton("ok"); male();
      if (s.hoechstens && an.size === s.hoechstens) f.fokus.waehle(los);
    }, motiv(H[h]), txt("b", "", H[h].name), zustandszeile("fertig", "")); k.dataset.h = h; return k; });
    const rechts = el("div", { class: "fa-detail" }), text = el("div", { class: "fa-detail-text" });
    rechts.append(text, el("div", { class: "fa-knoepfe" }, los, zahl));
    const f = b.blatt([kopf, warn, el("div", { class: "fa-mappe" }, el("div", { class: "fa-liste", "data-rollt": "" }, ...zeilen), rechts), b.tasten(["↑ ↓", "ansehen"], ["OK", "an- und abwählen"], ["→", "weiter"])],
      { klasse: "fa-mappenseite", zurueck: vorher, liest: () => rechts.querySelector(".fa-text")?.textContent,
        beiWahl: (k) => { if (!k?.dataset.h || rechts.dataset.h === k.dataset.h) return; rechts.dataset.h = k.dataset.h; text.replaceChildren(hinweisKlein(k.dataset.h)); einpassen(text.querySelector(".fa-text"), [2.8, 2.6, 2.4]); } });
    male();
  }
  function sicher() {
    const worte = schritte.map((s) => (s.art === "wahl" ? s.optionen.find((x) => x.id === wahl[s.id]).name : wahl[s.id].map((h) => H[h].name).join(" + ")));
    b.frage("Seid ihr euch sicher?", worte.join("\n"), [[fall.anklage.knopf + "!", urteil], ["Noch einmal überlegen", () => anklage(0)]], { zurueck: () => anklage(schritte.length - 1), symbol: "⚖️" });
  }
  function urteil() {
    const stimmt = (s) => (s.art === "wahl" ? wahl[s.id] === s.richtig : wahl[s.id].filter((h) => s.richtige.includes(h)).length >= s.noetig);
    const falsch = schritte.find((s) => !s.nebensache && !stimmt(s)), neben = schritte.filter((s) => s.nebensache && !stimmt(s));
    if (!falsch) { l.minus += Math.max(0, ...neben.map((s) => s.minus)); return ende(neben.length && fall.enden.teils ? "teils" : "geloest"); }
    l.minus += falsch.minus;
    if (falsch.zaehlt) l.fehler++;
    if (l.fehler >= fall.anklage.fehler_max) return ende(stimmt(schritte[0]) ? "geloest" : "verloren");
    sichere(); ton("fehler");
    const noch = fall.anklage.fehler_max - l.fehler, rest = falsch.zaehlt ? ` Ihr habt noch ${mehrzahl(noch, "Versuch", "Versuche")}.` : "", abzug = falsch.minus ? ` −${falsch.minus} Punkte.` : "";
    const nr = schritte.indexOf(falsch), text = (falsch.falsch || "Das stimmt nicht. Seht euch die Beweise noch einmal genau an.") + abzug + rest;
    if (nr === 0) wahl = {}; else delete wahl[falsch.id];
    return b.frage(nr ? "Fast!" : "Leider falsch.", text, [["Noch einmal versuchen", () => anklage(nr)], ["Weiter ermitteln", zentrale]], { zurueck: zentrale, symbol: "🔎" });
  }

  /* ---------------------------------------------------------------- Auflösung */
  async function ende(wie) {
    uhr();
    const a = abrechnung(fall, l, true), e = fall.enden[wie], ok = wie !== "verloren";
    const d = await b.sichere({ art: "detektiv", id: fall.id, ergebnis: { wie, punkte: ok ? a.gesamt : 0 } });
    if (b.zu) return;
    andenkenKarte(d.andenken);                                             /* 9.3 */
    l = structuredClone(LEER);
    const lesen = (i = 0) => (e.abschnitte[i] ? b.lesen({ marke: "Auflösung", titel: e.abschnitte[i].titel, bild: e.bild, symbol: e.symbol, text: e.abschnitte[i].text }, () => lesen(i + 1), { zurueck: () => schluss(1) }) : schluss(1));
    function schluss(start = 0) {
      const knoepfe = [knopf("So war es wirklich", () => { ton("ok"); lesen(); }), knopf("Zu den Fällen", () => { ton("ok"); zurueck(); }), knopf(ok ? "Noch einmal spielen" : "Noch einmal versuchen", () => { ton("ok"); seit = performance.now(); einleitung(); }, "leise-knopf")];
      b.blatt([el("div", { class: "fa-akte b-papier fa-schluss" }, txt("span", "fa-lasche", `Fall ${fall.nr}`),
        el("div", { class: "fa-schluss-links" }, motiv(e), txt("h1", "", e.titel), txt("p", "", e.text), ok ? el("span", { class: "fa-stempel", text: "Gelöst" }) : null),
        ok ? el("div", { class: "fa-punkte" }, ...a.zeilen.map(([was, n]) => el("div", { class: n < 0 ? "minus" : "" }, el("span", { text: was }), el("b", { text: `${n < 0 ? "−" : "+"}${Math.abs(n)}` }))),
          el("div", { class: "gesamt" }, el("span", { text: "Punkte" }), el("b", { text: String(a.gesamt) })), a.rang ? txt("p", "fa-rang", a.rang) : null, d.neu ? el("p", { class: "fa-rang", text: "Neuer Rekord!" }) : d.rekord ? el("p", { class: "fa-hilfe", text: `Dein Rekord: ${d.rekord}` }) : null,
          d.frei?.length ? txt("p", "fa-frei", `Neue Akte geöffnet: ${d.frei[0]}`) : null)
          : el("div", { class: "fa-punkte" }, el("p", { text: "Lest, wie es wirklich war, oder rollt den Fall noch einmal auf. Diesmal kennt ihr schon einige Spuren!" }))),
        el("div", { class: "fa-fuss" }, ...knoepfe), b.tasten(["← →", "wählen"], ["OK", "bestätigen"])],
        { klasse: "fa-schlussseite", zurueck, start: knoepfe[start], liest: () => `${e.titel} ${e.text}` });
    }
    schluss();
    ton(ok ? "sieg" : "verloren");
    if (ok) konfetti(b.box);
  }

  if (stand.lauf) zentrale(); else einleitung();
  return { schliesse() { if (l.orte.length || l.hinweise.length) sichere(); } };
}
