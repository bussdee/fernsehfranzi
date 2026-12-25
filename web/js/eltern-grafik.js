/* FernsehFranzi 9 (P13) – Eltern-Seite, erweiterter Modus: Bildersatz wählen, eigene Sätze als ZIP, Vorlagen zum Ausmalen.
 * Vorrang hat immer ein einzeln hochgeladenes Bild (server/fernsehfranzi/bildersatz.py). */
import { hole, sende, el, anfrageKopf } from "./gemeinsam.js";
import { karte, hilfe, knopf, zeige, fehlerText } from "./eltern-helfer.js";

const speichern = (blob, name) => {
  const url = URL.createObjectURL(blob), a = el("a", { href: url, download: name });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
};
export async function herunterladen(pfad, name) {
  const antwort = await fetch(pfad, { headers: anfrageKopf(false) });
  if (!antwort.ok) throw new Error("Die Datei ließ sich nicht laden.");
  speichern(await antwort.blob(), name);
}

/** Aus der Grafik eine Vorlage zum Ausmalen machen: gleiche Größe, schwarze Linien, wo sich Farbe oder Form ändert. */
export async function ausmalVorlage(url, name) {
  const bild = new Image();
  await new Promise((ok, nein) => { bild.onload = ok; bild.onerror = () => nein(new Error("Das Bild ließ sich nicht laden.")); bild.src = url; });
  const b = bild.naturalWidth, h = bild.naturalHeight;
  const c = el("canvas", { width: b, height: h }), z = c.getContext("2d", { willReadFrequently: true });
  z.drawImage(bild, 0, 0);
  const alt = z.getImageData(0, 0, b, h).data, neu = z.createImageData(b, h), dicke = Math.max(1, Math.round(Math.min(b, h) / 360));
  const anders = (i, j) => Math.abs(alt[i] - alt[j]) + Math.abs(alt[i + 1] - alt[j + 1]) + Math.abs(alt[i + 2] - alt[j + 2]) + 2 * Math.abs(alt[i + 3] - alt[j + 3]);
  let durchsichtig = false;
  for (let i = 3; i < alt.length; i += 4) if (alt[i] < 250) { durchsichtig = true; break; }
  for (let y = 0; y < h; y++) for (let x = 0; x < b; x++) {
    const i = 4 * (y * b + x), r = 4 * (y * b + Math.min(b - 1, x + dicke)), u = 4 * (Math.min(h - 1, y + dicke) * b + x);
    const linie = Math.max(anders(i, r), anders(i, u)) > 96;
    neu.data[i] = neu.data[i + 1] = neu.data[i + 2] = linie ? 20 : 255;
    neu.data[i + 3] = linie ? 255 : durchsichtig ? (alt[i + 3] > 40 ? 255 : 0) : 255;      /* außen durchsichtig bleiben */
  }
  z.putImageData(neu, 0, 0);
  speichern(await new Promise((ok) => c.toBlob(ok, "image/png")), name);
}

export function karteBildersatz({ geaendert }) {
  const box = el("div", {}, el("p", { class: "eh-hilfe", text: "Lädt …" }));
  let v = null, auf = false;
  const wahl = async (id) => { v = await sende("/api/eltern/bildersatz-waehlen", { id }); zeichne(); await geaendert(); };

  function satz(s) {
    const an = s.id === v.wahl;
    const kopf = el("button", { type: "button", class: "eg-satz" + (an ? " an" : ""), "aria-pressed": String(an) },
      el("span", { class: "eg-bilder", "aria-hidden": "true" }, ...(s.beispiele.length ? s.beispiele : ["spiele/fuettern/korb.png", "spiele/memory/hintergrund.jpg", "spiele/labyrinth/wand.jpg", "spiele/bass-ampel/ente.png"])
        .map((p) => el("img", { alt: "", loading: "lazy", src: s.id ? `/bilder/saetze/${s.id}/${p}` : `/bilder/${p}?vorgabe=1` }))),
      el("b", { text: s.name }),
      el("small", { text: s.id ? `${s.anzahl} ${s.anzahl === 1 ? "Bild" : "Bilder"}${s.eigen ? " · euer Satz" : ""}` : "alle Bilder von FernsehFranzi" }),
      el("span", { class: "eg-haken", text: an ? "✔ aktiv" : "Verwenden" }));
    kopf.addEventListener("click", () => { if (!an) wahl(s.id).then(() => zeige("Bildersatz gewechselt ✔"), (e) => zeige(fehlerText(e), true)); });
    return el("div", { class: "eg-feld" }, kopf, s.eigen ? knopf("Löschen", async () => {
      if (!confirm(`Bildersatz „${s.name}“ löschen?\n\nSeine ${s.anzahl} Bilder werden vom Fernseher gelöscht. Das lässt sich nicht rückgängig machen.`)) return;
      v = await sende("/api/eltern/bildersatz-loeschen", { id: s.id }); zeichne(); zeige("Gelöscht ✔"); await geaendert();
    }, "gefahr leise", "") : null);
  }
  function eigener() {
    const name = el("input", { type: "text", maxlength: 40, class: "eh-breit", placeholder: "z. B. Mias Bilder", "aria-label": "Name des Bildersatzes" });
    const datei = el("input", { type: "file", accept: ".zip,application/zip", class: "eh-datei", "aria-label": "ZIP-Datei" });
    const ergebnis = el("div", {});
    const k = el("details", { class: "eh-mehr" }, el("summary", { text: "Eigenen Bildersatz hinzufügen" }),
      el("ol", { class: "eg-schritte" }, el("li", { text: "Vorlage laden: ein ZIP mit allen Bildern in den richtigen Ordnern." }),
        el("li", { text: "Bilder übermalen oder ersetzen. Ordner, Namen und Maße bleiben gleich, der Rest darf fehlen." }),
        el("li", { text: "Wieder als ZIP packen, benennen, hochladen." })),
      el("div", { class: "eh-reihe" }, knopf("⬇ Vorlage (ZIP, alle Bilder)", () => herunterladen("/api/eltern/bildersatz-vorlage.zip", "bildersatz-vorlage.zip"), "leise", "")),
      el("label", { class: "eh-feld" }, el("span", { text: "Name des Bildersatzes" }), name), el("label", { class: "eh-feld" }, el("span", { text: "ZIP-Datei (höchstens 40 MB)" }), datei),
      el("div", { class: "eh-reihe" }, knopf("Hochladen", async () => {
        const f = datei.files?.[0];
        if (!name.value.trim()) throw new Error("Bitte einen Namen eintragen.");
        if (!f) throw new Error("Bitte eine ZIP-Datei auswählen.");
        if (f.size > 40 * 1024 * 1024) throw new Error("Die Datei ist zu groß (höchstens 40 MB).");
        const a = await fetch("/api/eltern/bildersatz?name=" + encodeURIComponent(name.value.trim()), { method: "POST", body: f, headers: { ...anfrageKopf(false), "Content-Type": "application/zip" } });
        const erg = await a.json().catch(() => ({}));
        if (!a.ok) throw new Error(erg.fehler || "Hochladen ging nicht.");
        v = erg; zeichne(erg);
        zeige(`${erg.anzahl} ${erg.anzahl === 1 ? "Bild" : "Bilder"} übernommen ✔`);
      }, "haupt", "")), ergebnis);
    k.open = auf;
    k.addEventListener("toggle", () => { auf = k.open; });
    return k;
  }
  function zeichne(erg = null) {
    box.replaceChildren(...[el("div", { class: "eg-saetze" }, ...v.saetze.map(satz)),
      erg?.nicht_anzahl ? el("div", { class: "eh-hinweis-warn" }, el("b", { text: `${erg.nicht_anzahl} ${erg.nicht_anzahl === 1 ? "Bild passt" : "Bilder passen"} nicht und ${erg.nicht_anzahl === 1 ? "blieb" : "blieben"} draußen:` }),
        el("ul", {}, ...erg.nicht.map((t) => el("li", { text: t })))) : null, eigener()].filter(Boolean));
  }
  hole("/api/eltern/bildersatz").then((x) => { v = x; zeichne(); }, (e) => box.replaceChildren(el("p", { class: "eh-hinweis-warn", text: fehlerText(e) })));
  return karte("Bildersatz",
    hilfe("Tauscht viele Bilder auf einmal. Fehlt in einem Satz ein Bild, zeigt der Fernseher das mitgelieferte. Bilder, die ihr weiter unten einzeln hochgeladen habt, gehen immer vor."), box);
}
