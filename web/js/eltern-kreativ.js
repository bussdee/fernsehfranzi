/* FernsehFranzi 8.0.296 - Elternbereich: was das Kind selbst gemacht hat - eigene Lieder (Liederbuch) und Karaoke-Auftritte. */
import { hole, sende, el, anfrageKopf } from "./gemeinsam.js";
import { karte, hilfe, knopf, fehlerText } from "./eltern-helfer.js";

const wann = (iso) => `${iso.slice(8, 10)}.${iso.slice(5, 7)}. ${iso.slice(11, 16)}`;

export function karteKreativ() {
  const lieder = el("div", { class: "eh-liste" }), auftritte = el("div", { class: "eh-liste" });
  let spielt = null;
  async function anhoeren(a, knoten) {
    if (spielt) { spielt.pause(); spielt = null; }
    const antwort = await fetch("/api/eltern/auftritt-audio?id=" + encodeURIComponent(a.id), { headers: anfrageKopf(false) });
    if (!antwort.ok) throw new Error("Die Aufnahme lässt sich gerade nicht laden.");
    const audio = el("audio", { controls: true, src: URL.createObjectURL(await antwort.blob()) });
    knoten.replaceWith(audio);
    spielt = audio;
    audio.play().catch(() => {});
  }
  async function laden() {
    try {
      const d = await hole("/api/eltern/kreativ");
      lieder.replaceChildren(...(d.lieder.length ? d.lieder.map((l) => el("div", { class: "eh-eintrag spalte" },
        el("b", { text: `📝 ${l.titel}` }), el("small", { text: `Melodie: ${l.melodie} · ${wann(l.zeit)}` }),
        el("pre", { class: "eh-liedtext", text: l.text }),
        el("div", { class: "eh-reihe eng" }, knopf("Löschen", () => (confirm(`„${l.titel}“ aus dem Liederbuch löschen?`)
          ? sende("/api/eltern/liederbuch-loeschen", { id: l.id }).then(laden) : Promise.resolve()), "leise gefahr", "Gelöscht ✔"))))
        : [el("p", { class: "eh-app-stand", text: "Noch keine eigenen Lieder. Im Karaoke dichtet euer Kind mit → zu einem Band-Song einen eigenen Text." })]));
      auftritte.replaceChildren(...(d.auftritte.length ? d.auftritte.map((a) => {
        const platz = el("span");
        return el("div", { class: "eh-eintrag spalte" }, el("b", { text: `🎬 ${a.titel}` }),
          el("small", { text: `${wann(a.zeit)}${a.sekunden ? ` · ${Math.floor(a.sekunden / 60)}:${String(a.sekunden % 60).padStart(2, "0")} min` : ""}` }),
          el("div", { class: "eh-reihe eng" }, knopf("🎧 Anhören", () => anhoeren(a, platz), "haupt", ""), platz,
            knopf("Löschen", () => (confirm(`Auftritt „${a.titel}“ löschen?`) ? sende("/api/eltern/auftritt-loeschen", { id: a.id }).then(laden) : Promise.resolve()),
              "leise gefahr", "Gelöscht ✔")));
      }) : [el("p", { class: "eh-app-stand", text: "Noch keine Auftritte. Beim Karaoke mit Mikro kann euer Kind am Ende „💾 Behalten“ wählen." })]));
    } catch (f) { lieder.replaceChildren(el("p", { text: "⚠️ " + fehlerText(f) })); }
  }
  laden();
  return karte("📝 Liederbuch & 🎬 Auftritte",
    hilfe("Was euer Kind selbst macht: eigene Texte zu den Melodien der Band-Songs (Karaoke → bei einem Band-Song → drücken) und " +
          "aufgenommene Karaoke-Auftritte (Stimme und Band zusammen). Neue Lieder und Auftritte kommen auch per Telegram („Kreatives“). " +
          "Die Aufnahmen bleiben auf dem Fernseher und sind nicht in der Sicherung; das Liederbuch schon."),
    el("h4", { text: "📝 Eigene Lieder" }), lieder, el("h4", { text: "🎬 Auftritte" }), auftritte);
}

/* 8.1: Meine Musik - was im Musikstudio liegt (Übersicht) und die Löschen-Bitten des Kindes. Löschen dürfen nur die Eltern:
   „🗑 Löschen“ entfernt das Stück wirklich, „💾 Behalten“ lässt es; das Kind bekommt am Fernseher Bescheid. */
const ART = { auftritt: "🎬 Auftritt", lied: "📝 Eigenes Lied", takt: "🥁 Takt", song: "🎼 Großes Lied", aufnahme: "🎙 Aufnahme", projekt: "🎵 Ganzes Lied" };
/* v9: Lieder als Projekte - jede Aufnahme lässt sich als Datei herunterladen (m4a für jedes Handy oder das Original) */
async function herunterladen(art, id, projekt, format) {
  const q = new URLSearchParams({ art, id, format, ...(projekt ? { projekt } : {}) });
  const a = await fetch("/api/eltern/musik-datei?" + q, { headers: anfrageKopf(false) });
  if (!a.ok) throw new Error((await a.json().catch(() => ({}))).fehler || "Die Aufnahme lässt sich gerade nicht laden.");
  const name = /filename\*=UTF-8''([^;]+)/.exec(a.headers.get("Content-Disposition") || "")?.[1] || "Musik";
  const url = URL.createObjectURL(await a.blob()), l = el("a", { href: url, download: decodeURIComponent(name) });
  document.body.append(l);
  l.click();
  l.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}
function projektEintrag(p, m4a) {
  const toene = [...p.mischungen.map((x) => ["ton", x.id, `🎚️ ${x.name}`]), ...p.spuren.map((x) => ["ton", x.id, `🎙 ${x.name}`]),
    ...p.teile.filter((x) => ["auftritt", "aufnahme"].includes(x.art)).map((x) => [x.art, x.id, `${ART[x.art].split(" ")[0]} ${x.titel}`])];
  const rest = p.teile.filter((x) => ["takt", "song", "lied"].includes(x.art)).map((x) => `${ART[x.art]}: ${x.titel}`);
  return el("details", { class: "eh-eintrag spalte" }, el("summary", {}, el("b", { text: `🎵 ${p.titel}` }), " ", el("small", { text: `${wann(p.zeit)} · ${toene.length} ${toene.length === 1 ? "Aufnahme" : "Aufnahmen"}` })),
    p.text ? el("pre", { class: "eh-liedtext", text: p.text }) : null, rest.length ? el("p", { class: "eh-app-stand", text: rest.join(" · ") }) : null,
    ...toene.map(([art, id, name]) => el("div", { class: "eh-reihe" }, el("span", { class: "eh-ton-name", text: name }),
      m4a ? knopf("Als m4a laden", () => herunterladen(art, id, art === "ton" ? p.id : "", "m4a"), "haupt", "Geladen ✔") : null,
      knopf("Original laden", () => herunterladen(art, id, art === "ton" ? p.id : "", "original"), "leise", "Geladen ✔"))));
}
export function karteMeineMusik() {
  const bitten = el("div", { class: "eh-liste" }), uebersicht = el("p", { class: "eh-app-stand" }), lieder = el("div", { class: "eh-liste" }), geuebt = el("p", { class: "eh-app-stand" });
  async function laden() {
    try {
      const d = await hole("/api/eltern/meine-musik");
      const zahl = {};
      for (const x of d.eintraege) zahl[x.art] = (zahl[x.art] || 0) + 1;
      uebersicht.textContent = d.eintraege.length
        ? Object.entries(ART).filter(([a]) => zahl[a]).map(([a, n]) => `${n}: ${zahl[a]}`).join(" · ")
        : "Noch nichts gespeichert – im Musikstudio landet hier alles, was euer Kind singt, dichtet, baut und aufnimmt.";
      bitten.replaceChildren(...(d.bitten.length ? d.bitten.map((b) => el("div", { class: "eh-eintrag spalte" },
        el("b", { text: `${ART[b.art] || "🎵"}: „${b.titel}“` }), el("small", { text: `gefragt am ${wann(b.zeit)}` }),
        el("div", { class: "eh-reihe eng" },
          knopf("🗑 Löschen", () => sende("/api/eltern/meine-musik-bitte", { nr: b.nr, ja: true }).then(laden), "leise gefahr", "Gelöscht ✔"),
          knopf("💾 Behalten", () => sende("/api/eltern/meine-musik-bitte", { nr: b.nr, ja: false }).then(laden), "haupt", "Bleibt ✔"))))
        : [el("p", { class: "eh-app-stand", text: "Keine offenen Bitten." })]));
      geuebt.textContent = d.ueben ? `Diese Woche an ${d.ueben.tage_geuebt} von ${d.ueben.ziel} Tagen geübt, insgesamt ${d.ueben.gesamt_min} Minuten.` : "";
      lieder.replaceChildren(...(d.projekte?.length ? d.projekte.map((p) => projektEintrag(p, d.m4a)) : [el("p", { class: "eh-app-stand", text: "Noch keine Lieder." })]));
    } catch (f) { bitten.replaceChildren(el("p", { text: "⚠️ " + fehlerText(f) })); }
  }
  laden();
  return karte("🎵 Meine Musik",
    hilfe("Im Musikstudio sammelt „Meine Musik“ alles, was euer Kind gemacht hat: Auftritte, eigene Lieder, Takte, große Lieder und " +
          "Aufnahmen, geordnet in Liedern. Hier könnt ihr jede Aufnahme als Datei herunterladen. Am Fernseher kann es alles anhören, aber nicht selbst löschen – es bittet euch darum. Die Bitte kommt " +
          "auch per Telegram („Kreatives“) mit Knöpfen."),
    uebersicht, geuebt, el("h4", { text: "🕓 Löschen-Bitten" }), bitten, el("h4", { text: "🎵 Lieder" }), lieder);
}
