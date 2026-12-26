/* FernsehFranzi 9.0.11 - Videothek: die Themen-Reihen der Startseite, jeden Tag etwas anders gemischt.
 *
 * Reine Auswahl ohne Bildschirm: bekommt die Titel vom Server und gibt Reihen {id, name, rechts, titel, ziel} zurück.
 * Ein Titel steht möglichst nur in einer Reihe; ist die Sammlung klein, höchstens in zweien. Zu kleine Reihen fallen weg. */
const JE_REIHE = 14, WENIGSTENS = 4, NEU_TAGE = 30, KURZ_S = 65 * 60, FRUEHER = 2000, THEMEN_HOECHSTENS = 7;
/* Genres von TMDB (Filme und Serien haben zum Teil eigene Nummern) */
const THEMEN = [
  ["lachen", "😂 Zum Lachen", [35]], ["abenteuer", "🧭 Auf ins Abenteuer", [12, 10759, 28]], ["zauber", "✨ Zauberhaft und fantastisch", [14]],
  ["zeichentrick", "🎨 Gezeichnet und animiert", [16]], ["musik", "🎵 Mit viel Musik", [10402]], ["familie", "🍿 Für die ganze Familie", [10751]],
  ["weltall", "🚀 Weltall und Zukunft", [878, 10765]], ["spannend", "🔎 Rätsel und Spannung", [9648, 80]], ["wissen", "🌍 Echt spannend: Wissen", [99]],
  ["gefuehl", "💛 Mit viel Gefühl", [18, 10749]], ["frueher", "📼 Klassiker von früher", null],
];

/** Jeden Tag eine andere Reihenfolge, am selben Tag immer dieselbe */
export function mischen(titel, tag) {
  const wert = (t) => [...(tag + (t.pfad ?? t))].reduce((s, x) => Math.imul(s ^ x.codePointAt(0), 16777619) >>> 0, 2166136261);
  return titel.map((t) => [wert(t), t]).sort((a, b) => a[0] - b[0]).map((x) => x[1]);
}
const gemeinsam = (a, b) => (a.genres || []).filter((g) => (b.genres || []).includes(g)).length;
const naehe = (a, b) => (a.reihe && a.reihe === b.reihe ? 20 : 0) + gemeinsam(a, b) * 2 + (a.gruppe && a.gruppe === b.gruppe ? 2 : 0) + (a.typ === b.typ ? 1 : 0);

/** d: Antwort von /api/videothek, frei: Titel, die man ansehen oder ausleihen kann, oben: Pfade, die schon in den oberen Reihen stehen */
export function themenReihen(d, frei, oben) {
  const tag = d.jetzt.slice(0, 10), mal = new Map([...oben].map((p) => [p, 1])), aus = [], neuAb = new Date(new Date(tag) - NEU_TAGE * 864e5).toISOString().slice(0, 10);
  const neu = frei.filter((t) => !t.gesehen && !t.gekauft), filme = neu.filter((t) => t.typ === "film"), serien = neu.filter((t) => t.typ === "serie");
  /* Erst, was heute noch nirgends steht, dann der Rest */
  function reihe(id, name, titel, { rechts = "", ziel = "", sortiert = false, alle = JE_REIHE, wenigstens = WENIGSTENS, fest = false } = {}) {
    const da = titel.filter((t) => fest || (mal.get(t.pfad) || 0) < 2), frisch = da.filter((t) => !mal.has(t.pfad));
    if (da.length < wenigstens || (!fest && frisch.length < Math.min(wenigstens, 2))) return false;      /* nur Wiederholungen: keine eigene Reihe */
    const wahl = (sortiert ? da : [...mischen(frisch, tag + id), ...mischen(da.filter((t) => mal.has(t.pfad)), tag + id)]).slice(0, alle);
    for (const t of wahl) mal.set(t.pfad, (mal.get(t.pfad) || 0) + 1);
    aus.push({ id, name, rechts, ziel: titel.length > wahl.length || ziel === "serien" ? ziel : "", titel: wahl });
    return true;
  }
  reihe("neu", "🆕 Neu dazugekommen", neu.filter((t) => t.seit >= neuAb).sort((a, b) => b.seit.localeCompare(a.seit)), { sortiert: true, wenigstens: 1, fest: true });
  /* „Heute für dich“: abwechselnd Filme und eine Serie */
  if (neu.length >= 8) {
    const f = mischen(filme, tag), s = mischen(serien, tag), bunt = [];
    while (bunt.length < 10 && (f.length || s.length)) bunt.push(...f.splice(0, 2), ...s.splice(0, 1));
    reihe("heute", "⭐ Heute für dich", bunt.filter((t) => !mal.has(t.pfad)), { sortiert: true, rechts: "Morgen gibt es andere Vorschläge" });
  }
  /* Serien-Ordner der Eltern, danach Serien aus dem Film-Ordner */
  const ordner = new Map();
  for (const t of serien) { const g = t.pfad.startsWith("@s") && d.kategorien[t.gruppe] ? t.gruppe : ""; ordner.set(g, [...(ordner.get(g) || []), t]); }
  const kaufen = (titel) => titel.every((t) => t.serie && t.serie.folge === null && t.serie.ganz !== null);
  const nach = [...ordner].sort((a, b) => Number(!a[0]) - Number(!b[0]) || a[0].localeCompare(b[0], "de", { numeric: true })).map(([g, titel]) => () => {
    const k = d.kategorien[g];
    reihe("serien:" + g, k ? `${k.symbol || "📺"} ${k.name}` : "📺 Serien", titel, { ziel: "serien", wenigstens: 1, fest: true, rechts: kaufen(titel) ? "Einmal kaufen, für immer behalten" : "" });
  });
  /* „Weil dir … gefallen hat“: zu den zuletzt gesehenen Titeln */
  const gesehen = d.titel.filter((t) => t.gesehen && (t.genres || t.reihe)).sort((a, b) => (b.gesehen_am || "").localeCompare(a.gesehen_am || "")).slice(0, 2).map((g) => () =>
    reihe("weil:" + g.pfad, `Weil du „${g.name.length > 38 ? g.name.slice(0, 36).trim() + " …" : g.name}“ gesehen hast`,
      neu.map((t) => [naehe(g, t), t]).filter((x) => x[0] >= 4).sort((a, b) => b[0] - a[0]).map((x) => x[1]).filter((t) => !mal.has(t.pfad)), { sortiert: true, alle: 10 }));
  /* Ordner der Eltern und Themen gemischt, jeden Tag in anderer Reihenfolge */
  const gruppen = new Map();
  for (const t of filme) if (t.gruppe && d.kategorien[t.gruppe]) gruppen.set(t.gruppe, [...(gruppen.get(t.gruppe) || []), t]);
  const kategorien = mischen([...gruppen.keys()].filter((g) => !/^(weitere|sonstige|andere|verschiedenes)/i.test(d.kategorien[g].name)), tag).map((g) => () => {
    const k = d.kategorien[g];
    return reihe("ordner:" + g, `${k.symbol || "🎬"} ${k.name}`, gruppen.get(g), { ziel: "filme", wenigstens: 3 });
  });
  const themen = mischen(THEMEN.map((x) => x[0]), tag).map((id) => () => {
    const [, name, nummern] = THEMEN.find((x) => x[0] === id);
    return reihe("thema:" + id, name, neu.filter((t) => (nummern ? (t.genres || []).some((g) => nummern.includes(g)) : t.typ === "film" && +t.jahr > 1900 && +t.jahr < FRUEHER)), { ziel: "filme" });
  });
  nach.shift()?.(); gesehen.shift()?.(); nach.shift()?.();
  for (let n = 0; n < THEMEN_HOECHSTENS && (themen.length || kategorien.length);) {
    if (kategorien.length) kategorien.shift()();
    while (themen.length && !themen.shift()());
    if (++n === 2) gesehen.shift()?.();
    if (n % 2) nach.shift()?.();
  }
  while (nach.length) nach.shift()();
  reihe("kurz", "⏱ Kurz und gut", filme.filter((t) => t.dauer && t.dauer <= KURZ_S), { rechts: "Höchstens eine gute Stunde", wenigstens: 3 });
  const nochmal = frei.filter((t) => t.gesehen).sort((a, b) => (b.gesehen_am || "").localeCompare(a.gesehen_am || ""));
  if (nochmal.length >= 2) aus.push({ id: "nochmal", name: "🔁 Noch einmal ansehen", rechts: "", ziel: "", titel: nochmal.slice(0, JE_REIHE) });
  return aus;
}
