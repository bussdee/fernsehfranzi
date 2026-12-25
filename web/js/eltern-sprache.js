/* FernsehFranzi 8.0.286 - Elternbereich: Sprachsteuerung (an/aus, ist alles eingerichtet?, was versteht der Fernseher?). */
import { hole, el } from "./gemeinsam.js";
import { karte, hilfe, zeile, schalter, segment, einstellung, fehlerText } from "./eltern-helfer.js";

/* 8.0.303: Klang von Franzis Stimme (stimme.KLAENGE) */
const KLAENGE = [["kindlich", "🧒 Kindlich"], ["hell", "🐣 Hell"], ["cartoon", "🐭 Cartoon"], ["natuerlich", "👩 Natürlich"]];

const BEISPIELE = [
  ["„Musik“, „öffne Malen“, „ich will Bass-Abenteuer“", "öffnet die Kachel mit diesem Namen"],
  ["„hoch“, „runter“, „links“, „rechts“, „okay“", "wie die Pfeile und OK der Fernbedienung"],
  ["„zurück“, „Startseite“, „Pause“", "wie STOP, Home und Start-Knopf"],
  ["„lauter“, „leiser“", "Lautstärke"],
  ["„wie spät ist es“, „wie viel Zeit habe ich noch“", "Uhrzeit und Restzeit als Sprechblase"],
  ["„Ja“, „Nein“, „weiß nicht“", "wenn Franzi etwas fragt"],
];

function probeKnopf() {
  const k = el("button", { type: "button", class: "eh-knopf", text: "▶️ Anhören" });
  let ton = null;
  k.addEventListener("click", () => {
    ton?.pause();
    k.disabled = true; k.textContent = "⏳ Franzi übt …";            /* der Pi braucht für einen neuen Satz ein paar Sekunden */
    ton = new Audio("/api/eltern/stimme-probe?t=" + Date.now());
    const fertig = (text) => { k.disabled = false; k.textContent = text; };
    ton.addEventListener("playing", () => fertig("▶️ Anhören"));
    ton.addEventListener("error", () => fertig("⚠️ Keine Stimme – ist sie da und an?"));
    ton.play().catch(() => fertig("▶️ Anhören"));
  });
  return k;
}

export function karteSprache(d) {
  const e = { aktiv: false, franzi_stimme: true, ...(d.einstellungen.sprache || {}) };
  const stand = el("div", { class: "eh-liste" }, el("p", { class: "eh-app-stand", text: "Einen Moment …" }));
  hole("/api/eltern/sprache").then((s) => {
    const zeilen = [];
    if (s.bereit) zeilen.push(el("p", { class: "eh-app-stand", text: "✅ Spracherkennung ist eingerichtet" + (s.geladen ? " und gerade wach." : ".") }));
    else zeilen.push(el("p", { class: "eh-app-stand", text: "⚠️ Noch nicht eingerichtet – es fehlt: " + s.fehlt.join(", ") + "." }));
    zeilen.push(el("p", { class: "eh-app-stand", text: s.stimme_da ? "🗣️ Franzis Stimme ist da" + (s.stimme_schalter ? " und an." : " (ausgeschaltet).")
      : "🗣️ Franzis Stimme fehlt noch (eine deutsche Piper-Stimme, siehe unten)." }));
    if (s.unbekannt?.length) zeilen.push(el("p", { class: "eh-hilfe", text: "Diese Namen kennt die Erkennung nicht (Wörter fehlen im Modell) – sie lassen sich nicht per Sprache öffnen: " + s.unbekannt.join(", ") }));
    stand.replaceChildren(...zeilen);
  }).catch((f) => stand.replaceChildren(el("p", { text: "⚠️ " + fehlerText(f) })));
  return karte("🎤 Sprachsteuerung",
    hilfe("Euer Kind drückt die Sprechtaste und sagt, was es möchte. Sprechtaste: auf der Fernbedienung die 0, am Controller die kleine Taste links (Select/View, kurz und allein), " +
          "an der Tastatur F8. Erkannt wird nur auf dem Fernseher selbst, nichts geht ins Internet, nichts wird gespeichert – und ohne Tastendruck " +
          "hört niemand zu. Verstanden werden nur feste Sätze: Befehle, die Namen der Kacheln und Ja/Nein."),
    el("p", { class: "eh-app-stand", text: "🎤 Sprechtaste: Fernbedienung 0 · Controller kleine Taste links (Select) · Tastatur F8" }),
    zeile("Sprachsteuerung an", schalter(e.aktiv, (an) => { e.aktiv = an; d.einstellungen.sprache = e; einstellung("sprache", e, { sofort: true }); })),
    zeile("Franzi spricht im Gespräch", schalter(e.franzi_stimme !== false, (an) => { e.franzi_stimme = an; d.einstellungen.sprache = e; einstellung("sprache", e, { sofort: true }); })),
    el("div", { class: "eh-eintrag spalte" }, el("b", { text: "Franzis Klang" }),
      segment(KLAENGE, e.klang || "kindlich", (k) => { e.klang = k; d.einstellungen.sprache = e; einstellung("sprache", e, { sofort: true }); }),
      probeKnopf()),
    stand,
    el("details", { class: "eh-mehr" }, el("summary", { text: "Franzis Stimme einrichten" }),
      el("ol", {},
        el("li", { text: "Eine deutsche Piper-Stimme aussuchen: huggingface.co/rhasspy/piper-voices → de → de_DE (z. B. kerstin oder thorsten, Qualität „low“ ist für den Pi 3 am schnellsten)." }),
        el("li", { text: "Beide Dateien der Stimme (.onnx und .onnx.json) auf den Fernseher in den Datenordner legen: piper/de/ (Piper selbst liegt dort schon unter piper/piper/)." }),
        el("li", { text: "Fertig – im Gespräch mit Franzi liest sie ihre Sätze vor. Jeder Satz wird einmal erzeugt und dann gemerkt." }))),
    el("details", { class: "eh-mehr" }, el("summary", { text: "Was kann mein Kind sagen?" }),
      el("ul", { class: "eh-liste" }, ...BEISPIELE.map(([sagen, tut]) => el("li", {}, el("b", { text: sagen }), el("span", { text: " – " + tut }))))),
    el("details", { class: "eh-mehr" }, el("summary", { text: "Einrichten (einmal, am Fernseher)" }),
      el("ol", {},
        el("li", { text: "Auf dem Fernseher (per SSH) im FernsehFranzi-Ordner ausführen: bash install/sprache_einrichten.sh" }),
        el("li", { text: "Das Skript legt eine eigene Python-Umgebung mit Vosk an und lädt das kleine deutsche Sprachmodell (etwa 45 MB) in den Datenordner." }),
        el("li", { text: "Danach hier die Sprachsteuerung einschalten. Der erste Befehl dauert ein paar Sekunden länger (das Modell lädt)." }))));
}
