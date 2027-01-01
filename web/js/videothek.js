/* FernsehFranzi 9 - Videothek: Filme und Serien der Familie ansehen und mit Diamanten ausleihen.
 *
 * Oben groß, was gerade gewählt ist, darunter Reihen mit Titelbildern: Weiterschauen, Film-Pakete, Diese Woche, Meine Liste und seit
 * 9.0.11 viele Themen-Reihen (videothek-reihen.js), YouTube.
 * 9.0.8: Oben die Bereiche „Start“, „Filme“ (Film-Archiv nach den Kategorien der Eltern) und „Serien“. OK öffnet die Seite des Titels: Länge, Alter, Preis, ausleihen, ansehen.
 * Alle Regeln prüft der Server (videothek.py); hier steht nur, was er sagt.
 * Pi 3: Es sind immer nur die Karten im Bild vorhanden, Bilder laden erst, wenn die Karte zu sehen ist, im Leerlauf steht alles. */
import { el, franzi, tastenHilfe } from "./gemeinsam.js";
import { ton } from "./spiele/kern.js";
import { waehlbar, knopf, seitenFokus, stoss } from "./bausteine.js";
import { spieler } from "./videothek-spieler.js";
import { mischen, themenReihen } from "./videothek-reihen.js";

const APP = "archiv-video";
const BEREICHE = [["start", "Start"], ["filme", "Filme"], ["serien", "Serien"]], VORSCHAU = 12;
const IM_BILD = 11, SZENE_NACH_MS = 350, REIHEN_IM_BILD = 2, SPALTEN = 5;
const FARBEN = ["#34506e", "#5b3f63", "#3d5a4a", "#6a4636", "#4a4a72", "#6b3b48", "#2f5c62", "#5d5232"];
const TAGE = ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"];
const TASTEN = ["abcdef", "ghijkl", "mnopqr", "stuvwx", "yzäöüß", "123456", "7890"];

const farbe = (text) => FARBEN[[...String(text)].reduce((s, z) => (s * 31 + z.codePointAt(0)) >>> 0, 7) % FARBEN.length];
const cover = (pfad) => `/api/hoerbuch/cover?app=${APP}&pfad=${encodeURIComponent(pfad)}`;
const viele = (n, eins, mehr) => `${n} ${n === 1 ? eins : mehr}`;
export const minuten = (s) => (s >= 60 ? `${Math.round(s / 60)} Min.` : "");
/** „noch 1 Tag und 5 Stunden“ - die zwei größten Teile genügen */
export function restText(s) {
  const t = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
  if (t) return viele(t, "Tag", "Tage") + (h ? ` und ${viele(h, "Stunde", "Stunden")}` : "");
  if (h) return viele(h, "Stunde", "Stunden") + (h < 6 && m ? ` und ${viele(m, "Minute", "Minuten")}` : "");
  return viele(Math.max(1, m), "Minute", "Minuten");
}
const tagUhr = (iso, jetzt) => {
  const d = new Date(iso), heute = new Date(jetzt), tage = Math.round((new Date(d).setHours(0, 0, 0, 0) - new Date(heute).setHours(0, 0, 0, 0)) / 86400000);
  return `${tage === 0 ? "heute" : tage === 1 ? "morgen" : TAGE[d.getDay()]} um ${d.getHours()}${d.getMinutes() ? ":" + String(d.getMinutes()).padStart(2, "0") : ""} Uhr`;
};
const preisText = (n) => (n ? viele(n, "Diamant", "Diamanten") : "kostenlos");

function stilLaden() {
  const href = "/css/videothek.css";
  if (document.querySelector(`link[href="${href}"]`)) return Promise.resolve();
  return new Promise((ok) => {
    const l = el("link", { rel: "stylesheet", href });
    l.onload = l.onerror = ok;
    document.head.append(l);
  });
}

export function oeffneVideothek(box, api) {
  const z = { d: null, seite: "start", bereich: "start", kopf: 0, zeile: 0, spalten: {}, reihen: [], zu: false, spieler: null, dialog: null, titel: null, laedt: 0,
              suche: { text: "", art: "", wo: "", ab: 0 }, treffer: [], zurueckZu: "start", ziel: api.ziel || null };
  box.className = "overlay b-wurzel b-seite vt b-rein";
  const inhalt = el("div", { class: "vt-inhalt" }, el("p", { class: "b-warten", text: "Einen Moment …" }));
  const fuss = el("div", { class: "b-hilfe vt-hilfe" });
  const hilfe = (text) => { fuss.replaceChildren(tastenHilfe(el("span", { text }))); };
  let fokus = null;                                                 /* auf Detail- und Suchseite führt seitenFokus */
  hilfe("STOP zurück");
  stilLaden().then(() => { if (!z.zu) { box.append(inhalt, fuss); laden(); } });

  /* ------------------------------------------------ Bilder und Karten */
  const bilder = new Map();                                         /* Pfad -> fertiges Titelbild, damit nichts zweimal lädt */
  function titelbild(t, klasse = "") {
    const b = el("div", { class: "vt-bild " + klasse, style: `--grund: ${farbe(t.gruppe || t.name)}` }, el("span", { class: "vt-bild-name", text: t.aufBild || t.name }));
    if (t.bilder) {                                                 /* Film-Paket: bis zu vier Titelbilder nebeneinander */
      b.classList.add("vt-stapel");
      b.append(el("div", { class: "vt-stapel-bilder" }, ...t.bilder.slice(0, 4).map((p) => {
        const i = el("img", { alt: "", decoding: "async", draggable: "false", src: cover(p) });
        i.onerror = () => i.remove();                              /* ohne Bilder bleibt der Name stehen */
        return i;
      })));
      return b;
    }
    const adresse = t.bild || (t.ohneBild ? "" : cover(t.pfad));
    if (!adresse || bilder.get(adresse) === "") return b;
    const img = el("img", { alt: "", decoding: "async", draggable: "false" });
    img.onload = () => { bilder.set(adresse, adresse); b.classList.add("da"); };
    img.onerror = () => { bilder.set(adresse, ""); img.remove(); };
    img.src = adresse;
    b.append(img);
    return b;
  }
  const alterMarke = (a) => (a === undefined || a === null ? null : el("span", { class: "vt-alter", text: a ? `ab ${a}` : "ab 0" }));
  function karte(k) {
    const t = k.t, b = titelbild(t);
    if (k.anteil > 0.01) b.append(el("div", { class: "vt-balken" }, el("i", { style: `width:${Math.min(100, k.anteil * 100)}%` })));
    if (k.marke) b.append(el("div", { class: "vt-marke", text: k.marke }));
    return waehlbar(el("div", { class: "vt-karte" + (t.quer ? " quer" : "") }, b, el("div", { class: "vt-karte-name", text: t.name })), k.ok);
  }

  /* ------------------------------------------------ Daten */
  async function laden(still = false) {
    const nr = ++z.laedt;
    let d;
    try { d = await api.hole("/api/videothek"); } catch (f) { if (nr === z.laedt && !z.zu && !still) leer("🎬", f.message, "Bitte später noch einmal versuchen."); return; }
    if (nr !== z.laedt || z.zu) return;
    z.d = d;
    z.nach = new Map(d.titel.map((t) => [t.pfad, t]));
    if (z.ziel && !z.warDort) {                                       /* 9.2: aus dem Shop gleich zum Titel oder in den Bereich */
      z.warDort = true;
      if (z.ziel.bereich && bereiche().some(([b]) => b === z.ziel.bereich)) z.bereich = z.ziel.bereich;
      if (z.ziel.pfad) { titelOeffnen(z.ziel.pfad); return; }
    }
    if (z.seite === "start" && !z.bucht) startZeigen();
    if (d.scan && !d.titel.length) setTimeout(() => { if (!z.zu && z.seite === "start" && !z.spieler) laden(true); }, 4000);
  }
  function leer(symbol, text, leise = "") {
    fokus = null; z.reihen = [];
    inhalt.replaceChildren(el("div", { class: "b-leer" }, document.documentElement.dataset.franzi === "aus" ? el("div", { class: "vt-gross", text: symbol }) : franzi("staunen"),
      el("div", { text }), el("div", { class: "leise", text: leise })));
    hilfe("STOP zurück");
  }

  /* ------------------------------------------------ Start: Reihen */
  function reihenBauen() {
    const d = z.d, aus = [], von = (p) => z.nach.get(p);
    const marke = preisMarke;
    const k = (t, mehr = {}) => ({ t, marke: marke(t), ok: () => titelOeffnen(t.pfad), ...mehr });
    const leihen = d.leihen.filter((x) => von(x.pfad)).map((x) => {
      if (x.weg === "ganz") return k(von(x.pfad), { leihe: x, marke: "deine Serie" });
      const offen = x.teile.filter((p) => !p.zu), jetzt = offen[0] || x.teile[0];
      return k(von(x.pfad), { leihe: x, anteil: jetzt.dauer ? jetzt.s / jetzt.dauer : 0, marke: x.zustand === "offen" ? "ausgeliehen" : `noch ${kurzRest(x.rest_s)}` });
    });
    const weiter = d.weiter.filter((w) => von(w.titel)).map((w) => k(von(w.titel), { anteil: w.s / w.dauer, folge: w, marke: "" }));
    if (leihen.length + weiter.length) aus.push({ id: "weiter", name: "Weiterschauen", karten: [...leihen, ...weiter] });
    for (const a of d.aktionen || []) {
      const filme = a.titel.map(von).filter(Boolean), auf = () => paketOeffnen(a.id);
      aus.push({ id: "aktion:" + a.id, name: `${a.symbol} ${a.name}`, rechts: `${viele(filme.length, "Film", "Filme")} zusammen für ${preisText(a.preis)} · bis ${tagName(a.bis, d.jetzt)}`,
        karten: [{ t: { pfad: "aktion:" + a.id, name: "Ganzes Paket", titel: a.name, aufBild: a.name, bilder: a.titel, aktion: a, gruppe: a.name }, marke: a.preis ? `💎 ${a.preis}` : "kostenlos", ok: auf },
          ...filme.map((t) => ({ t, marke: "", aktion: a, ok: auf }))] });
    }
    if (z.bereich === "filme") return filmReihen(k);
    if (z.bereich === "serien") return serienReihen(k, leihen.filter((x) => x.t.typ === "serie"));
    const verliehen = new Set(d.leihen.map((x) => x.pfad)), woche = d.paket.map(von).filter((t) => t && !verliehen.has(t.pfad));      /* Ausgeliehenes steht schon oben */
    if (d.leihen_an && woche.length) {
      aus.push({ id: "woche", name: "Diese Woche zum Ausleihen", rechts: `Neue Filme ${tagUhr(d.wechsel, d.jetzt)}`, karten: woche.map((t) => k(t)) });
    }
    const liste = d.liste.map(von).filter(Boolean);
    if (liste.length) aus.push({ id: "liste", name: "Meine Liste", karten: liste.map((t) => k(t)) });
    /* 9.0.11: Themen-Reihen wie in einer großen Videothek */
    const frei = d.titel.filter((t) => !verliehen.has(t.pfad) && (t.gekauft || t.modus === "archiv" || t.modus === "serie" || t.einzeln !== undefined));
    const oben = new Set(aus.flatMap((r) => r.karten.map((x) => x.t.pfad)));
    const alleKarte = (b) => ({ t: { pfad: "alle:" + b, name: b === "serien" ? "Alle Serien" : "Alle Filme", aufBild: b === "serien" ? "Alle Serien ansehen" : "Alle Filme ansehen", ohneBild: true, bereich: b, anzahl: bereichTitel(b).length }, marke: "", ok: () => bereichWaehlen(b) });
    const themen = themenReihen(d, frei, oben);
    for (const r of themen) aus.push({ id: r.id, name: r.name, rechts: r.rechts, karten: [...r.titel.map((t) => k(t)), ...(r.ziel && bereiche().some(([b]) => b === r.ziel) ? [alleKarte(r.ziel)] : [])] });
    if (d.youtube.length) {
      aus.push({ id: "youtube", name: "YouTube", karten: d.youtube.map((y) => ({ t: { pfad: "yt:" + y.id, name: y.name, bild: y.bild, ohneBild: !y.bild, quer: true, youtube: y },
        marke: y.frei ? "" : "gerade zu", ok: () => (y.frei ? api.oeffneApp(y.id) : sagen(y.grund || "Das geht gerade nicht.")) })) });
    }
    /* 9.0.8: Ist die Sammlung klein, steht am Ende einfach alles; die letzte Karte führt zum Bereich */
    const gezeigt = new Set(themen.flatMap((r) => r.titel.map((t) => t.pfad)));
    for (const [b, name] of BEREICHE.slice(1)) {
      const rest = frei.filter((t) => t.typ === (b === "serien" ? "serie" : "film") && !t.gekauft && !t.gesehen && t.modus !== "archiv" && !oben.has(t.pfad) && !gezeigt.has(t.pfad));
      if (!rest.length) continue;
      aus.push({ id: "bereich:" + b, name: b === "serien" ? "Weitere Serien" : themen.length ? "🎬 Und noch mehr Filme" : "Filme zum Ausleihen", rechts: `Alle stehen oben unter „${name}“`,
        karten: [...mischen(rest, d.jetzt.slice(0, 10)).slice(0, VORSCHAU).map((t) => k(t)), alleKarte(b)] });
    }
    if (d.archiv) aus.push(...nachKategorien(d.titel.filter((t) => t.modus === "archiv" && !gezeigt.has(t.pfad)), k));
    return aus;
  }
  const preisMarke = (t) => (t.gekauft ? "deine Serie" : t.gesehen ? "✔ gesehen" : t.modus === "serie" ? serienMarke(t.serie) : t.modus !== "paket" ? ""
    : t.paket ? (t.preis ? `💎 ${t.preis}` : "ausleihen") : t.einzeln !== undefined ? (t.einzeln ? `💎 ${t.einzeln}` : "ausleihen") : "");
  const serienMarke = (x) => { const p = x.folge ?? x.ganz; return p ? `${x.folge === null ? "" : "Folge "}${x.folge_bis > x.folge ? "ab " : ""}💎 ${p}` : "ausleihen"; };
  /** Was in „Filme“ und „Serien“ steht: alles, was sich ansehen oder ausleihen lässt */
  const bereichTitel = (b) => z.d.titel.filter((t) => (b === "serien" ? t.typ === "serie" && (t.modus !== "paket" || t.paket || t.gekauft) : t.typ === "film" && (t.modus === "archiv" || t.paket || t.einzeln !== undefined)));
  const bereiche = () => BEREICHE.filter(([b]) => b === "start" || bereichTitel(b).some((t) => t.modus !== "paket" || t.einzeln !== undefined || t.gekauft));   /* nur Wochenpaket: das steht schon auf „Start“ */
  function nachKategorien(titel, k) {
    const d = z.d, gruppen = new Map();
    for (const t of titel) {
      const g = t.gruppe && d.kategorien[t.gruppe] ? t.gruppe : t.typ === "serie" ? "serie:" : "film:";
      if (!gruppen.has(g)) gruppen.set(g, []);
      gruppen.get(g).push(k(t));
    }
    const name = (g) => { const x = d.kategorien[g]; return x ? `${x.symbol ? x.symbol + " " : ""}${x.name}` : g === "serie:" ? "Serien" : gruppen.size > 1 ? "Weitere Filme" : "Filme"; };
    return [...gruppen.keys()].sort((a, b) => Number(a.endsWith(":")) - Number(b.endsWith(":")) || a.localeCompare(b, "de")).map((g) => ({ id: g, name: name(g), karten: gruppen.get(g) }));
  }
  function filmReihen(k) {
    const d = z.d, filme = bereichTitel("filme"), woche = filme.filter((t) => t.paket && !t.gesehen);
    return [...(woche.length && d.woche_frei ? [{ id: "f:woche", name: "Diese Woche günstiger", rechts: `Neue Filme ${tagUhr(d.wechsel, d.jetzt)}`, karten: woche.map((t) => k(t)) }] : []),
      ...nachKategorien(filme, k).map((r) => ({ ...r, id: "f:" + r.id }))];
  }
  function serienReihen(k, meine) {
    const alle = bereichTitel("serien"), da = new Set(meine.map((x) => x.t.pfad)), eigene = [];
    for (const x of meine) if (!eigene.some((y) => y.t.pfad === x.t.pfad)) eigene.push({ ...x, marke: x.t.gekauft ? "deine Serie" : "ausgeliehen", leihe: x.t.gekauft ? x.leihe : null });
    const mehr = alle.filter((t) => !da.has(t.pfad));
    /* 9.0.9: je Serien-Ordner der Eltern eine Reihe („TV-Serien“, „YouTube-Serien“); was im Film-Ordner liegt, steht darunter */
    const ordner = new Map(), rest = [];
    for (const t of mehr) { const n = t.pfad.startsWith("@s") && z.d.kategorien[t.gruppe] ? t.gruppe : ""; if (!n) rest.push(t); else { if (!ordner.has(n)) ordner.set(n, []); ordner.get(n).push(t); } }
    const reihen = [...ordner].sort((a, b) => a[0].localeCompare(b[0], "de", { numeric: true })).map(([g, liste]) => ({ id: "s:" + g, name: `${z.d.kategorien[g].symbol} ${z.d.kategorien[g].name}`.trim(), karten: liste.map((t) => k(t)) }));
    if (rest.length) reihen.push({ id: "s:alle", name: eigene.length || reihen.length ? "Weitere Serien" : "Alle Serien", karten: rest.map((t) => k(t)) });
    return [...(eigene.length ? [{ id: "s:meine", name: "Meine Serien", karten: eigene }] : []), ...reihen];
  }
  function bereichWaehlen(b) {
    ton("ok");
    z.bereich = b; z.zeile = 0; z.kopf = Math.max(0, bereiche().findIndex((x) => x[0] === b));
    startZeigen();
  }
  const tagName = (datum, jetzt) => { const s = tagUhr(datum + "T12:00", jetzt).split(" um ")[0]; return (new Date(datum) - new Date(jetzt)) > 6 * 864e5 ? `${+datum.slice(8)}.${+datum.slice(5, 7)}.` : s; };
  const ersparnis = (a) => (a.einzeln > a.preis && a.preis ? `Einzeln wären es ${preisText(a.einzeln)}.` : "");
  const kurzRest = (s) => (s >= 86400 ? viele(Math.floor(s / 86400), "Tag", "Tage") : s >= 3600 ? `${Math.floor(s / 3600)} Std.` : `${Math.max(1, Math.floor(s / 60))} Min.`);

  function kopfzeile() {
    const d = z.d, rechts = [];
    if (d.leihen_an && z.bereich === "start") rechts.push(el("span", { class: "vt-stand", text: d.woche_frei ? `Diese Woche noch ${viele(d.woche_frei, "Film", "Filme")}` : `Neue Ausleihe ${tagUhr(d.wechsel, d.jetzt)}` }));
    if (d.archiv_rest_min !== null && z.bereich === "start") rechts.push(el("span", { class: "vt-stand", text: d.archiv_rest_min ? `Archiv heute noch ${d.archiv_rest_min} Min.` : "Archiv: morgen wieder" }));
    if (d.diamanten !== null) rechts.push(el("span", { class: "vt-stand vt-diamant", text: `💎 ${d.diamanten}` }));
    const da = bereiche(), marke = (text, tun, klasse = "") => waehlbar(el("button", { class: "b-marke vt-such" + klasse, type: "button", tabindex: "-1" }, el("span", { text })), tun);
    z.kopfKnoepfe = [...(da.length > 1 ? da.map(([b, name]) => marke(name, () => bereichWaehlen(b), " vt-bereich" + (b === z.bereich ? " an" : ""))) : []), marke("🔍 Suchen", () => sucheOeffnen())];
    z.kopf = Math.max(0, Math.min(z.kopf, z.kopfKnoepfe.length - 1));
    return el("header", { class: "vt-kopf" }, el("h1", { text: "Videothek" }), el("nav", { class: "vt-bereiche" }, ...z.kopfKnoepfe), el("div", { class: "vt-rechts" }, ...rechts));
  }

  function startZeigen() {
    z.seite = "start"; fokus = null; box.dataset.seite = "start";
    if (!bereiche().some(([b]) => b === z.bereich)) z.bereich = "start";
    z.reihen = reihenBauen();
    const d = z.d;
    if (!z.reihen.length) {
      if (d.sperrzeit) { leer("🌙", "Gerade ist Sperrzeit.", "Die Videothek öffnet danach wieder."); return; }
      leer("🎬", d.scan ? "Die Filme werden gerade gesucht …" : d.wartet && d.titel.length ? "Das neue Wochenpaket kommt bald." : "Hier sind noch keine Filme.",
        d.scan ? "Das dauert einen Moment." : d.wartet && d.titel.length ? "Mama oder Papa suchen gerade Filme aus." : "Mama oder Papa können welche freigeben.");
      return;
    }
    z.held = el("section", { class: "vt-held" });
    z.buehne = el("div", { class: "vt-reihen" + (z.reihen.length === 1 && !z.reihen[0].karten[0].t.quer ? " einzeln" : "") });
    inhalt.replaceChildren(kopfzeile(), z.held, z.buehne);
    z.zeile = Math.max(-1, Math.min(z.zeile, z.reihen.length - 1));
    startMalen();
    hilfe("Pfeile wählen · OK öffnen · STOP zurück");
  }
  /** Nur die sichtbaren Reihen und davon nur die sichtbaren Karten */
  function startMalen() {
    const oben = Math.max(0, z.zeile);
    z.buehne.replaceChildren(...z.reihen.slice(oben, oben + REIHEN_IM_BILD).map((r, i) => {
      const s = z.spalten[r.id] = Math.min(z.spalten[r.id] || 0, r.karten.length - 1);
      const ab = Math.max(0, Math.min(s - 3, r.karten.length - IM_BILD + 1));
      const karten = r.karten.slice(ab, ab + IM_BILD).map((k, n) => {
        const knoten = k.knoten || (k.knoten = karte(k));
        knoten.classList.toggle("gewaehlt", i === 0 && z.zeile >= 0 && ab + n === s);
        knoten.onpointerdown = () => { z.zeile = oben + i; z.spalten[r.id] = ab + n; };
        return knoten;
      });
      return el("section", { class: "vt-reihe" + (i ? " naechste" : "") }, el("div", { class: "vt-reihe-kopf" }, el("h2", { text: r.name }), r.rechts ? el("span", { text: r.rechts }) : null,
        r.karten.length > 8 ? el("span", { class: "vt-nr", text: `${s + 1} von ${r.karten.length}` }) : null), el("div", { class: "vt-karten" + (ab ? " mitte" : "") }, ...karten));
    }));
    z.kopfKnoepfe.forEach((x, i) => x.classList.toggle("gewaehlt", z.zeile < 0 && i === z.kopf));
    heldMalen();
  }
  function heldMalen() {
    const r = z.reihen[Math.max(0, z.zeile)], k = r.karten[z.spalten[r.id] || 0], t = k.t, d = z.d;
    if (z.held.dataset.pfad === t.pfad + r.id) return;
    z.held.dataset.pfad = t.pfad + r.id;
    const leihe = k.leihe || d.leihen.find((x) => x.pfad === t.pfad);
    const p = t.aktion || k.aktion;
    const satz = t.bereich ? viele(t.anzahl, t.bereich === "serien" ? "Serie" : "Film", t.bereich === "serien" ? "Serien" : "Filme") : t.gekauft ? "Diese Serie gehört dir." : t.modus === "serie" ? serienSatz(t.serie) : p ? (p.grund || (t.aktion ? `${p.titel.length} Filme zusammen für ${preisText(p.preis)}` : `Gehört zum Paket „${p.name}“`)) : leihe ? leiheSatz(leihe) : k.folge ? `Weiter bei Minute ${Math.floor(k.folge.s / 60)}${t.typ === "serie" ? ` · ${k.folge.name}` : ""}`
      : t.youtube ? (t.youtube.frei ? viele(t.youtube.kategorien, "Kategorie", "Kategorien") + " von Mama und Papa" : t.youtube.grund)
      : t.modus === "paket" ? (t.paket ? `Ausleihen für ${preisText(t.preis)}` : t.einzeln !== undefined ? `Einmal ansehen für ${preisText(t.einzeln)}` : "Gerade nicht im Wochenpaket") : "Du kannst sofort losschauen";
    z.held.style.setProperty("--grund", farbe(t.gruppe || t.name));
    clearTimeout(z.szeneUhr);
    if (t.szene) z.szeneUhr = setTimeout(() => szeneZeigen(z.held, t.pfad), SZENE_NACH_MS);      /* erst, wenn die Auswahl stehen bleibt */
    z.held.replaceChildren(titelbild(t, "gross"), el("div", { class: "vt-held-text" }, el("h2", { class: "vt-titel", text: t.titel || t.name }), t.aktion || t.bereich ? null : angaben(t), el("p", { class: "vt-satz", text: satz }),
      t.aktion && ersparnis(p) ? el("p", { class: "vt-leise", text: ersparnis(p) }) : null,
      t.kurz && t.name.length < 60 ? el("p", { class: "vt-kurz", text: t.kurz + (t.kurz.length >= 180 ? " …" : "") }) : null,
      r.id === "woche" && d.premium.bis ? el("p", { class: "vt-leise", text: "Premium geht auch jetzt noch, wenn sonst Sperrzeit ist." }) : null));
  }
  /** Breites Bild aus dem Film rechts im großen Feld (von TMDB). Fehlt es, bleibt die ruhige Farbe. */
  function szeneZeigen(held, pfad) {
    if (z.zu || !held.isConnected) return;
    const img = el("img", { class: "vt-szene", alt: "", decoding: "async", draggable: "false" }), fuer = held.dataset.pfad;
    img.onload = () => { if (held.isConnected && held.dataset.pfad === fuer) held.append(img); };
    img.src = `/api/videothek/szene?pfad=${encodeURIComponent(pfad)}`;
  }
  const serienSatz = (x) => [x.folge === null ? "" : `Eine Folge: ${preisText(x.folge)}`, x.ganz === null ? "" : `Ganze Serie: ${preisText(x.ganz)}`].filter(Boolean).join(" · ");
  const angaben = (t) => el("div", { class: "vt-angaben" }, alterMarke(t.alter), ...[t.youtube ? "YouTube" : t.typ === "serie" ? "Serie" : "Film", t.jahr, t.typ === "serie" ? "" : minuten(t.dauer || 0)].filter(Boolean).map((x) => el("span", { text: String(x) })));
  const leiheSatz = (x) => (x.zustand === "offen" ? "Ausgeliehen. Die 48 Stunden beginnen, wenn du startest." : `Ausgeliehen, noch ${restText(x.rest_s)}`);

  function startTaste(t) {
    if (!z.reihen.length) return false;
    const r = z.reihen[z.zeile], vor = [z.zeile, r && z.spalten[r.id]];
    if (t === "ArrowUp") z.zeile = Math.max(-1, z.zeile - 1);
    else if (t === "ArrowDown") z.zeile = Math.min(z.reihen.length - 1, z.zeile + 1);
    else if (t === "PageUp" || t === "PageDown") { if (r) z.spalten[r.id] = Math.max(0, Math.min(r.karten.length - 1, z.spalten[r.id] + (t === "PageUp" ? -7 : 7))); }
    else if ((t === "ArrowLeft" || t === "ArrowRight") && z.zeile < 0) {
      const neu = Math.max(0, Math.min(z.kopfKnoepfe.length - 1, z.kopf + (t === "ArrowLeft" ? -1 : 1)));
      if (neu !== z.kopf) { z.kopf = neu; ton("bewegen"); startMalen(); return true; }
    }
    else if (t === "ArrowLeft" || t === "ArrowRight") { if (r) z.spalten[r.id] = Math.max(0, Math.min(r.karten.length - 1, z.spalten[r.id] + (t === "ArrowLeft" ? -1 : 1))); }
    else if (t === "Enter" || t === " " || t === "MediaPlay" || t === "MediaPlayPause") { if (z.zeile < 0) z.kopfKnoepfe[z.kopf].__ok(); else r.karten[z.spalten[r.id]].ok(); return true; }
    else if (/^[a-zäöüß]$/i.test(t)) { sucheOeffnen(t); return true; }
    else return false;
    const jetzt = z.reihen[z.zeile];
    if (vor[0] === z.zeile && vor[1] === (jetzt && z.spalten[jetzt.id])) {
      ton("anschlag");
      const g = box.querySelector(".gewaehlt");
      if (g) stoss(g, t === "ArrowLeft" ? -1 : t === "ArrowRight" ? 1 : 0, t === "ArrowUp" ? -1 : t === "ArrowDown" ? 1 : 0);
      return true;
    }
    ton("bewegen"); startMalen();
    return true;
  }

  /* ------------------------------------------------ Seite eines Titels */
  async function titelOeffnen(pfad, ordner = "", dann = null) {
    if (z.seite !== "titel") z.zurueckZu = z.seite;
    ton("ok");
    const nr = z.weg_nr = (z.weg_nr || 0) + 1;                      /* inzwischen zurückgegangen? Dann bleibt es dabei */
    let t;
    try { t = await api.hole(`/api/videothek/titel?pfad=${encodeURIComponent(pfad)}&ordner=${encodeURIComponent(ordner)}`); }
    catch (f) { if (nr !== z.weg_nr || z.zu) return; if (z.seite === "titel") zurueck(); sagen(f.message); return; }
    if (z.zu || z.spieler || nr !== z.weg_nr) return;
    if (t.sperrzeit && !z.d?.sperrzeit) z.veraltet = true;            /* 9.0.14: beim Zurückgehen nur noch, was jetzt laufen darf */
    z.seite = "titel"; z.titel = t; box.dataset.seite = "titel";
    titelZeigen(t, dann);
  }

  function titelZeigen(t, dann) {
    if (t.modus === "serie") { serieZeigen(t, dann); return; }
    const x = t.leihe, serie = t.typ === "serie", knoepfe = [], saetze = [], teile = new Map((x?.teile || []).map((p) => [p.datei, p]));
    const naechste = t.folgen.find((f) => !f.gesehen) || t.folgen[0];
    const zu = (text, grund, klasse = "") => { const k = knopf(text, () => sagen(grund), "zu " + klasse); return k; };
    if (t.fehler) saetze.push(["mahnung", t.fehler]);
    if (x) {
      saetze.push(["", leiheSatz(x) + (x.art === "premium" ? " (Premium)" : "")]);
      if (x.aktion) saetze.push(["leise", `Aus dem Paket „${x.aktion.name}“.`]);
      const teil = teile.get(x.weiter), worte = (teil?.s > 5 ? "Weiterschauen" : "Ansehen") + (serie && teil ? `: ${teil.name}` : "");
      if (x.ok) knoepfe.push(knopf(worte, () => ansehen(x.weiter), "haupt")); else { knoepfe.push(zu(worte, x.grund, "haupt")); saetze.push(["mahnung", x.grund]); }
      if (x.aktion ? x.aktion.zurueck : x.zustand === "offen") knoepfe.push(knopf(x.aktion ? "Paket zurückgeben" : "Zurückgeben", () => zurueckgeben(t)));
    } else if (t.modus === "archiv") {
      const worte = (naechste?.s > 5 ? "Weiterschauen" : "Ansehen") + (serie && naechste ? `: ${naechste.name}` : "");
      if (t.ansehen.ok && naechste) knoepfe.push(knopf(worte, () => ansehen(naechste.datei), "haupt"));
      else { knoepfe.push(zu(worte, t.ansehen.grund || t.fehler, "haupt")); if (!t.fehler) saetze.push(["mahnung", t.ansehen.grund]); }
    } else {
      for (const id of t.aktionen || []) {
        const a = (z.d?.aktionen || []).find((y) => y.id === id);
        if (a) { knoepfe.push(knopf(`${a.symbol} Paket ansehen`, () => paketOeffnen(id), t.paket ? "" : "haupt")); saetze.push(["", `Diesen Film gibt es im Paket „${a.name}“.`]); }
      }
      for (const a of knoepfe.length && !t.paket ? [] : t.angebote || []) {
        const worte = `${a.art === "premium" ? "Premium" : "Ausleihen"}${a.preis ? ` · 💎 ${a.preis}` : ""}`, wenig = t.diamanten !== null && a.preis > t.diamanten;
        const grund = a.grund || (wenig ? `Dir fehlen noch ${preisText(a.preis - t.diamanten)}.` : "") || t.fehler;
        knoepfe.push(grund ? zu(worte, grund, a.art === "standard" ? "haupt" : "") : knopf(worte, () => leihen(t, a, naechste), a.art === "standard" ? "haupt" : ""));
        if (grund && (a.art === "standard" || t.paket) && !saetze.some((s) => s[1] === grund)) saetze.push([a.art === "standard" ? "mahnung" : "leise", grund]);
      }
      if (t.angebote && !t.angebote[0].grund && !(t.aktionen || []).length) saetze.unshift(["", serie ? `Du leihst mehrere Folgen am Stück, zusammen etwa so lang wie ein Film (${t.folgen_min} Minuten).` : t.angebote[0].weg === "archiv" ? "Einmal ansehen, ohne Bildschirmzeit. Ab dem Start hast du 48 Stunden." : "Ab dem Start hast du 48 Stunden Zeit. Vorher kannst du den Film zurückgeben."]);
    }
    knoepfe.push(merkKnopf(t));
    const staffeln = serie ? t.staffeln.map((s) => knopf(s.name, () => titelOeffnen(t.pfad, s.pfad, "staffel"), "vt-staffel" + (s.pfad === t.ordner ? " an" : ""))) : [];
    const folgen = !serie ? [] : t.folgen.map((f, i) => {
      const p = teile.get(f.datei), s = p ? p.s : f.s, dauer = p?.dauer || f.dauer, dabei = p && !p.zu;
      const rechts = f.gesehen || p?.zu ? "✔ gesehen" : dabei ? "ausgeliehen" : minuten(dauer);
      return waehlbar(el("div", { class: "vt-folge" + (x && !dabei ? " blass" : "") }, el("b", { text: String(f.nr ?? i + 1) }), el("span", { text: folgenTitel(f, i) }), el("em", { text: rechts }),
        s > 30 && dauer && !p?.zu && !f.gesehen ? el("div", { class: "vt-balken" }, el("i", { style: `width:${Math.min(100, s / dauer * 100)}%` })) : null),
      () => (dabei ? (x.ok ? ansehen(f.datei) : sagen(x.grund)) : x ? sagen("Diese Folge gehört nicht zu deiner Ausleihe.")
        : t.modus === "archiv" ? (t.ansehen.ok ? ansehen(f.datei) : sagen(t.ansehen.grund))
          : t.angebote[0].grund ? sagen(t.angebote[0].grund) : leihen(t, t.angebote[0], f)));
    });
    inhalt.replaceChildren(el("div", { class: "vt-detail" + (serie ? " serie" : "") }, titelbild(t, "poster"), el("div", { class: "vt-detail-text" }, el("h1", { class: "vt-titel", text: t.name }), angaben(t),
      t.beschreibung ? el("p", { class: "vt-text", text: t.beschreibung }) : null, ...saetze.filter((s) => s[1]).map(([klasse, text]) => el("p", { class: "vt-satz " + klasse, text })),
      el("div", { class: "vt-knoepfe" }, ...knoepfe), staffeln.length > 1 ? el("div", { class: "vt-knoepfe vt-staffeln" }, ...staffeln) : null,
      folgen.length ? el("div", { class: "vt-folgen", "data-rollt": "" }, ...folgen) : null)));
    fokus = seitenFokus(inhalt, { ton });
    fokus.waehle(dann === "staffel" ? staffeln.find((s) => s.classList.contains("an")) || knoepfe[0] : knoepfe[0]);
    const jetzt = folgen[t.folgen.indexOf(naechste)];
    if (jetzt) { const rollt = jetzt.closest("[data-rollt]"); rollt.scrollTop = Math.max(0, jetzt.offsetTop - rollt.offsetTop - rollt.clientHeight / 3); }
    hilfe("Pfeile wählen · OK auswählen · STOP zurück");
  }

  /** In der Liste steht die Nummer schon davor */
  const folgenTitel = (f, i) => f.name.replace(/^Folge \d+ – /, "").replace(new RegExp(`^0*${f.nr ?? i + 1}[\\s\\-–.:]+`), "") || f.name;

  /* ------------------------------------------------ Serie mit Preisen (9.0.8): je Folge oder die ganze Serie */
  function serieZeigen(t, dann) {
    const knoepfe = [], saetze = [], p = t.preise || {};
    const kostet = (f) => f.preis ?? p.folge?.preis ?? 0;                 /* nach Länge hat jede Folge ihren eigenen Preis */
    const wenig = (a) => a.grund || (t.diamanten !== null && a.preis > t.diamanten ? `Dir fehlen noch ${preisText(a.preis - t.diamanten)}.` : "") || t.fehler;
    const meine = (f) => Boolean(t.kauf || f.leihe), naechste = t.folgen.find((f) => meine(f) && !f.gesehen) || t.folgen.find((f) => !f.gesehen) || t.folgen[0];
    const folgeOk = (f) => {
      if (!meine(f)) {
        if (!p.folge) return p.ganz ? sagen("Diese Serie gibt es nur ganz.") : sagen(f.grund);
        const grund = f.grund || wenig({ ...p.folge, preis: kostet(f) });
        return grund ? sagen(grund) : leihen(t, { weg: "folge", preis: kostet(f) }, f);
      }
      if (f.grund) return sagen(f.grund);
      if (f.leihe?.zustand !== "offen" || t.kauf) return ansehen(f.datei);
      return dialog(f.name, ["Du hast diese Folge ausgeliehen. Nach dem Start hast du 48 Stunden Zeit."], [["Ansehen", () => ansehen(f.datei), "haupt"], ["Zurückgeben", () => zurueckgeben({ ...t, name: f.name, leihe: f.leihe })]]);
    };
    if (t.fehler) saetze.push(["mahnung", t.fehler]);
    if (naechste && (meine(naechste) || p.folge)) {
      const da = meine(naechste), worte = da ? `${naechste.s > 5 ? "Weiterschauen" : "Ansehen"}: ${naechste.name}` : `${naechste.name}${kostet(naechste) ? ` · 💎 ${kostet(naechste)}` : ""}`;
      knoepfe.push(knopf(worte, () => folgeOk(naechste), "haupt" + (naechste.grund || (!da && wenig({ ...p.folge, preis: kostet(naechste) })) ? " zu" : "")));
    }
    if (p.ganz) { const g = wenig(p.ganz); knoepfe.push(knopf(`Ganze Serie${p.ganz.preis ? ` · 💎 ${p.ganz.preis}` : ""}`, () => (g ? sagen(g) : leihen(t, { weg: "ganz", preis: p.ganz.preis })), (p.folge ? "" : "haupt") + (g ? " zu" : ""))); }
    if (t.kauf?.zustand === "offen") knoepfe.push(knopf("Zurückgeben", () => zurueckgeben({ ...t, leihe: t.kauf })));
    if (t.kauf) saetze.push(["", "Diese Serie gehört dir."]);
    saetze.push([t.heute.geht ? "leise" : "mahnung", t.heute.text]);
    knoepfe.push(merkKnopf(t));
    const staffeln = t.staffeln.map((s) => knopf(s.name, () => titelOeffnen(t.pfad, s.pfad, "staffel"), "vt-staffel" + (s.pfad === t.ordner ? " an" : "")));
    const folgen = t.folgen.map((f, i) => waehlbar(el("div", { class: "vt-folge" + (meine(f) ? "" : " blass") }, el("b", { text: String(f.nr ?? i + 1) }), el("span", { text: folgenTitel(f, i) }),
      el("em", { text: f.gesehen && !f.leihe ? "✔ gesehen" : f.leihe && !t.kauf ? (f.leihe.rest_s ? `noch ${kurzRest(f.leihe.rest_s)}` : "ausgeliehen") : [minuten(f.dauer), !meine(f) && kostet(f) ? `💎 ${kostet(f)}` : ""].filter(Boolean).join(" · ") }),
      f.s > 30 && f.dauer && !f.gesehen ? el("div", { class: "vt-balken" }, el("i", { style: `width:${Math.min(100, f.s / f.dauer * 100)}%` })) : null), () => folgeOk(f)));
    inhalt.replaceChildren(el("div", { class: "vt-detail serie" }, titelbild(t, "poster"), el("div", { class: "vt-detail-text" }, el("h1", { class: "vt-titel", text: t.name }), angaben(t),
      t.beschreibung ? el("p", { class: "vt-text", text: t.beschreibung }) : null, ...saetze.map(([klasse, text]) => el("p", { class: "vt-satz " + klasse, text })),
      el("div", { class: "vt-knoepfe" }, ...knoepfe), staffeln.length > 1 ? el("div", { class: "vt-knoepfe vt-staffeln" }, ...staffeln) : null,
      folgen.length ? el("div", { class: "vt-folgen", "data-rollt": "" }, ...folgen) : null)));
    fokus = seitenFokus(inhalt, { ton });
    const ziel = dann?.folge ? folgen[t.folgen.findIndex((f) => f.datei === dann.folge)] : null;
    fokus.waehle(ziel || (dann === "staffel" && staffeln.find((s) => s.classList.contains("an"))) || knoepfe[0]);
    const jetzt = ziel || folgen[t.folgen.indexOf(naechste)];
    if (jetzt) { const rollt = jetzt.closest("[data-rollt]"); rollt.scrollTop = Math.max(0, jetzt.offsetTop - rollt.offsetTop - rollt.clientHeight / 3); }
    hilfe("Pfeile wählen · OK auswählen · STOP zurück");
  }
  function merkKnopf(t) {
    const merken = knopf(t.liste ? "✔ In meiner Liste" : "Merken", async () => {
      try { t.liste = (await api.sende("/api/hoerbuch/favorit", { app: APP, pfad: t.pfad, an: !t.liste })).favoriten.includes(t.pfad); merken.textContent = t.liste ? "✔ In meiner Liste" : "Merken"; ton("ok"); z.veraltet = true; }
      catch (f) { sagen(f.message); }
    });
    return merken;
  }

  /* ------------------------------------------------ Film-Paket für einen besonderen Tag */
  function paketOeffnen(id, waehle = "") {
    const a = (z.d.aktionen || []).find((x) => x.id === id);
    if (!a) { zurueck(); return; }
    ton("ok");
    z.seite = "paket"; z.paket = id; box.dataset.seite = "paket";
    const filme = a.titel.map((p) => z.nach.get(p)).filter(Boolean), fehlen = z.d.diamanten !== null && a.preis > z.d.diamanten ? a.preis - z.d.diamanten : 0;
    const grund = a.grund || (fehlen ? `Dir fehlen noch ${preisText(fehlen)}.` : "");
    const worte = `Alle ${filme.length} ausleihen${a.preis ? ` · 💎 ${a.preis}` : ""}`;
    const los = grund ? knopf(worte, () => sagen(grund), "haupt zu") : knopf(worte, () => paketLeihen(a, filme.length), "haupt");
    const karten = filme.map((t) => karte({ t, marke: t.gesehen ? "✔ gesehen" : "", ok: () => titelOeffnen(t.pfad) }));
    inhalt.replaceChildren(el("div", { class: "vt-paket-seite" },
      el("h1", { class: "vt-titel", text: `${a.symbol} ${a.name}` }),
      el("p", { class: "vt-satz", text: `${filme.length} Filme zusammen für ${preisText(a.preis)}. ${ersparnis(a)}`.trim() }),
      grund ? el("p", { class: "vt-satz mahnung", text: grund })
        : el("p", { class: "vt-satz leise", text: `Jeder Film hat ab seinem Start 48 Stunden Zeit. Am Tag gehen bis zu ${viele(Math.min(a.tag, filme.length), "Film", "Filme")}.` }),
      el("div", { class: "vt-knoepfe" }, los),
      el("div", { class: "vt-paket-filme" + (filme.length > 7 ? " klein" : "") }, ...karten)));
    fokus = seitenFokus(inhalt, { ton });
    fokus.waehle(karten[filme.findIndex((t) => t.pfad === waehle)] || los);
    hilfe("Pfeile wählen · OK auswählen · STOP zurück");
  }
  function paketLeihen(a, n) {
    dialog(`„${a.name}“ ausleihen?`, [a.preis ? `Alle ${n} Filme kosten zusammen ${preisText(a.preis)}.${z.d.diamanten === null ? "" : ` Danach hast du noch ${z.d.diamanten - a.preis}.`}` : "Das kostet nichts.",
      "Solange du noch keinen davon angefangen hast, kannst du das Paket zurückgeben."], [["Ausleihen", async () => {
      if (z.bucht) return;
      z.bucht = true;
      try {
        await api.sende("/api/videothek/paket-leihen", { id: a.id, preis: a.preis });
        ton("ok"); z.zeile = 0; z.spalten = {}; z.bereich = "start";
        await laden(true); z.veraltet = false;
        startZeigen();
        dialog("Viel Spaß!", [`Alle ${n} Filme stehen jetzt unter „Weiterschauen“.`], [["Gut", null, "haupt"]]);
      } catch (f) { sagen(f.message); await laden(true); } finally { z.bucht = false; z.ruheBis = Date.now() + 500; }
    }, "haupt"], ["Doch nicht"]]);
  }

  /* ------------------------------------------------ Fragen */
  function dialog(titel, saetze, knoepfe) {
    const zuerst = Date.now(), knoten = knoepfe.map(([text, tun, klasse]) => knopf(text, () => { if (Date.now() - zuerst < 350) return; schliessen(); tun?.(); }, klasse));
    const ebene = el("div", { class: "b-schleier" }, el("div", { class: "b-dialog vt-dialog b-rein", role: "dialog", "aria-label": titel }, el("h1", { text: titel }), ...saetze.filter(Boolean).map((s) => el("p", { text: s })),
      el("div", { class: "vt-knoepfe" }, ...knoten)));
    const schliessen = () => { ebene.remove(); z.dialog = null; };
    box.append(ebene);
    const f = seitenFokus(ebene, { ton });
    f.waehle(knoten[0]);
    z.dialog = (t) => { if (t === "Escape" || t === "Backspace") { schliessen(); ton("bewegen"); } else f.taste(t); };
  }
  function sagen(text) { ton("fehler"); dialog("Das geht gerade nicht", [text], [["Gut"]]); }

  function leihen(t, a, folge) {
    const premium = a.art === "premium", serie = t.typ === "serie", ganz = a.weg === "ganz", eine = a.weg === "folge";
    dialog(ganz ? `Ganze Serie „${t.name}“ holen?` : eine ? `„${folge.name}“ ausleihen?` : `„${t.name}“ ausleihen?`, [
      a.preis ? `Das kostet ${preisText(a.preis)}. Danach hast du noch ${t.diamanten - a.preis}.` : "Das kostet nichts.",
      serie && !ganz && !eine ? `Es geht los mit: ${folge.name}` : "",
      ganz ? `Dann gehören dir alle Folgen für immer.${t.regel?.grenze === "keine" ? "" : ` Am Tag gehen ${t.regel?.grenze === "minuten" ? `${t.regel.minuten} Minuten` : viele(t.folgen_tag, "Folge", "Folgen")}${t.regel?.zusammen ? `, alle Serien aus „${t.regel.zusammen}“ zusammen` : ""}.`}` : "",
      (ganz || eine) && t.regel?.zeit !== "frei" ? `Ansehen zählt zu deiner ${t.regel?.zeit === "internet" ? "Internet-Zeit" : "Zeit für Filme und Videos"}.` : "",   /* 9.0.11 */
      a.weg === "archiv" ? "Du kannst den Film einmal ansehen. Er kostet keine Bildschirmzeit." : "",
      premium ? `Premium läuft auch in der Sperrzeit${t.premium_bis ? `, heute bis ${new Date(t.premium_bis).getHours()}:${String(new Date(t.premium_bis).getMinutes()).padStart(2, "0")} Uhr` : ""}.` : "",
      ganz ? "Solange du noch keine Folge angefangen hast, kannst du sie zurückgeben." : "Ab dem Start hast du 48 Stunden. Vorher kannst du zurückgeben und bekommst alles wieder.",
    ], [[ganz ? "Holen" : "Ausleihen", async () => {
      if (z.bucht) return;
      z.bucht = true;
      try { await api.sende("/api/videothek/leihen", { pfad: t.pfad, art: a.art || "standard", weg: a.weg || "", preis: a.preis, ab: serie && !ganz ? folge.datei : "" }); ton("ok"); z.veraltet = true; await titelOeffnen(t.pfad, t.ordner, eine ? { folge: folge.datei } : null); }
      catch (f) { sagen(f.message); titelNeu(t); } finally { z.bucht = false; z.ruheBis = Date.now() + 500; }
    }, "haupt"], ["Doch nicht"]]);
  }
  function zurueckgeben(t) {
    const x = t.leihe;
    const preis = x.aktion ? x.aktion.preis : x.preis;
    dialog(x.aktion ? `Paket „${x.aktion.name}“ zurückgeben?` : `„${t.name}“ zurückgeben?`, [x.aktion ? `Alle ${x.aktion.filme} Filme gehen zurück.` : "", preis ? `Du bekommst ${preisText(preis)} zurück.` : ""], [["Zurückgeben", async () => {
      z.ruheBis = Date.now() + 800;
      try { await api.sende("/api/videothek/zurueck", { id: x.id }); ton("ok"); z.veraltet = true; } catch (f) { sagen(f.message); }
      titelNeu(t);
    }, "haupt"], ["Behalten"]]);
  }
  const titelNeu = (t) => { const d = z.dialog; api.hole(`/api/videothek/titel?pfad=${encodeURIComponent(t.pfad)}&ordner=${encodeURIComponent(t.ordner)}`).then((n) => { if (!z.zu && z.seite === "titel" && !z.spieler) { z.titel = n; titelZeigen(n); if (d) z.dialog = d; } }).catch(() => {}); };

  /* ------------------------------------------------ Ansehen */
  async function ansehen(datei, trotzdem = false) {
    if (z.startet || z.spieler) return;
    z.startet = true;
    let r;
    try { r = await api.sende("/api/videothek/start", { datei, trotzdem }); }
    catch (f) { z.veraltet = true; sagen(f.message); if (z.titel) titelNeu(z.titel); return; } finally { z.startet = false; }
    if (z.zu) return;
    if (!r.ok) { dialog("Heute ist nicht mehr viel Zeit", [r.warnung], [["Trotzdem anfangen", () => ansehen(datei, true), "haupt"], ["Lieber später"]]); return; }
    ton("ok");
    z.veraltet = true;
    const t = z.titel, folge = t.folgen.find((f) => f.datei === datei) || (t.leihe?.teile || []).find((p) => p.datei === datei);
    z.spieler = spieler(box, api, { datei, ab: r.ab, titel: t.name, folge: t.typ === "serie" ? folge?.name || "" : "" }, {
      weiter: (naechste) => { z.spieler = null; ansehen(naechste); },
      app: (id) => api.oeffneApp(id),
      zurueck: () => { z.spieler = null; if (z.seite === "titel") titelOeffnen(t.pfad, t.ordner); else laden(); },
    });
  }

  /* ------------------------------------------------ Suche */
  function sucheOeffnen(buchstabe = "") {
    if (!z.d) return;
    ton("ok");
    if (buchstabe) z.suche.text = buchstabe;
    z.seite = "suche"; box.dataset.seite = "suche";
    const s = z.suche, wahl = (feld, werte) => werte.map(([wert, name]) => { const k = knopf(name, () => { s[feld] = wert; s.ab = 0; alle.forEach((x) => x.classList.toggle("an", s[x.__feld] === x.__wert)); treffer(); }, "vt-filter" + (s[feld] === wert ? " an" : "")); k.__feld = feld; k.__wert = wert; return k; });
    const alle = [...wahl("art", [["", "Alle"], ["film", "Filme"], ["serie", "Serien"]]),
                  ...(z.d.leihen_an ? wahl("wo", [["", "Überall"], ["paket", "Diese Woche"], ...(z.d.film_archiv ? [["einzeln", "Film-Archiv"]] : []), ...(z.d.archiv ? [["archiv", "Archiv"]] : [])]) : [])];
    const taste = (text, tun, klasse = "") => knopf(text, tun, "vt-taste " + klasse);
    const dazu = (x) => { if (s.text.length < 30) s.text += x; s.ab = 0; treffer(); };
    z.weg = () => { s.text = s.text.slice(0, -1); s.ab = 0; treffer(); };
    z.dazu = dazu;
    z.feld = el("div", { class: "vt-feld" }); z.zahl = el("div", { class: "vt-leise" });
    z.raster = el("div", { class: "vt-raster" });
    const tasten = el("div", { class: "vt-tasten" }, ...TASTEN.join("").split("").map((x) => taste(x === "ß" ? x : x.toUpperCase(), () => dazu(x))), taste("Leer", () => dazu(" "), "breit"), taste("⌫", z.weg, "breit"));
    inhalt.replaceChildren(el("div", { class: "vt-suche" }, el("div", { class: "vt-suche-links" }, z.feld, tasten, el("div", { class: "vt-knoepfe" }, ...alle)), el("div", { class: "vt-suche-rechts" }, z.zahl, z.raster)));
    fokus = seitenFokus(inhalt, { ton });
    treffer();
    fokus.waehle(tasten.firstElementChild);
    hilfe("Pfeile wählen · OK auswählen · STOP zurück");
  }
  const glatt = (x) => String(x).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/ß/g, "ss");
  function treffer() {
    const s = z.suche, worte = glatt(s.text).split(/\s+/).filter(Boolean);
    z.treffer = z.d.titel.filter((t) => (!s.art || t.typ === s.art) && (!s.wo || (s.wo === "paket" ? t.paket : s.wo === "einzeln" ? t.einzeln !== undefined : t.modus === "archiv")) && worte.every((w) => glatt(t.name).includes(w)));
    z.feld.textContent = s.text || "Was suchst du?";
    z.feld.classList.toggle("leer", !s.text);
    z.zahl.textContent = z.treffer.length ? viele(z.treffer.length, "Titel", "Titel") : "Nichts gefunden. Versuch es mit weniger Buchstaben.";
    rasterMalen();
  }
  function rasterMalen(waehle = null) {
    const n = SPALTEN, ab = z.suche.ab * n;
    const karten = z.treffer.slice(ab, ab + n * 2).map((t) => karte({ t, marke: preisMarke(t), ok: () => { z.suche.pfad = t.pfad; titelOeffnen(t.pfad); } }));
    karten.forEach((k, i) => { k.__nr = ab + i; });
    z.raster.replaceChildren(...karten);
    if (waehle !== null) fokus.waehle(karten[waehle - ab] || karten.at(-1));
  }
  function sucheTaste(t) {
    const g = fokus.jetzt(), nr = g?.isConnected ? g.__nr : undefined, n = SPALTEN;
    if (nr !== undefined) {
      const ziel = { ArrowDown: nr + n, ArrowUp: nr - n, PageDown: nr + 2 * n, PageUp: nr - 2 * n }[t];
      if (ziel !== undefined) {
        const reihe = Math.floor(ziel / n), letzte = Math.floor((z.treffer.length - 1) / n);
        if (ziel < 0 || reihe > letzte) { ton("anschlag"); return true; }
        z.suche.ab = Math.max(0, Math.min(reihe, letzte - 1), 0);
        if (reihe < z.suche.ab) z.suche.ab = reihe;
        ton("bewegen"); rasterMalen(Math.min(ziel, z.treffer.length - 1));
        return true;
      }
    }
    if (t === "Backspace" && z.suche.text) { z.weg(); return true; }
    if (/^[a-zäöüß0-9]$/i.test(t) || t === "-") { z.dazu(t.toLowerCase()); return true; }
    return fokus.taste(t);
  }

  /* ------------------------------------------------ Weg zurück und Tasten */
  function zurueck() {
    ton("bewegen");
    z.weg_nr = (z.weg_nr || 0) + 1;
    if (z.seite === "titel" && z.ziel?.pfad && z.titel?.pfad === z.ziel.pfad) { api.ziel.zurueck(); return; }                                          /* 9.2: aus dem Shop gekommen */
    if (z.seite === "paket" && z.ziel?.pfad) { api.ziel.zurueck(); return; }
    const nach = z.seite === "titel" ? z.zurueckZu : "start", film = z.titel?.pfad;
    z.titel = null;
    if (nach === "paket" && (z.d.aktionen || []).some((a) => a.id === z.paket)) { paketOeffnen(z.paket, film); return; }
    if (nach === "suche") {
      const pfad = z.suche.pfad, ab = z.suche.ab;
      sucheOeffnen(); z.suche.ab = ab;
      const nr = z.treffer.findIndex((t) => t.pfad === pfad);
      if (nr >= 0) rasterMalen(nr);
      if (z.veraltet) { z.veraltet = false; laden(true); }
      return;
    }
    z.seite = "start";
    startZeigen();
    if (z.veraltet) { z.veraltet = false; laden(true); }
  }
  return {
    taste(t) {
      if (z.bucht || (Date.now() < (z.ruheBis || 0) && t === "Enter")) return true;       /* zweiter Druck auf „Ausleihen“ oder „Zurückgeben“ */
      if (z.dialog) { z.dialog(t); return true; }
      if (z.spieler) return z.spieler.taste(t);
      if ((t === "Escape" || t === "Backspace") && z.seite === "start" && z.ziel) { z.ziel.zurueck(); return true; }      /* 9.2 */
      if ((t === "Escape" || t === "Backspace") && z.seite === "start" && z.bereich !== "start") { ton("bewegen"); z.bereich = "start"; z.zeile = 0; z.kopf = 0; startZeigen(); return true; }
      if ((t === "Escape" || t === "Backspace") && z.seite !== "start" && !(z.seite === "suche" && t === "Backspace" && z.suche.text)) { zurueck(); return true; }
      if (z.seite === "start") return startTaste(t);
      if (z.seite === "suche") return sucheTaste(t);
      if (t === "MediaPlay" || t === "MediaPlayPause") { inhalt.querySelector(".b-knopf.haupt")?.__ok?.(); return true; }
      return fokus ? fokus.taste(t) : false;
    },
    schliesse() { z.zu = true; z.spieler?.schliesse(); z.spieler = null; bilder.clear(); },
  };
}
