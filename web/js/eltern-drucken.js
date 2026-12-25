/* FernsehFranzi 9.0.4 - Elternbereich: Blätter zum Drucken freigeben, Drucker einrichten, Zeichentablett. */
import { hole, sende, el, anfrageKopf } from "./gemeinsam.js";
import { karte, hilfe, knopf, fehlerText, zeile, schalter, segment, eingabe, kurzliste } from "./eltern-helfer.js";

const ART = { malen: "Gemaltes Bild", ausmalbild: "Ausmalbild", foto: "Foto", urkunde: "Urkunde", tuxpaint: "Bild aus Tux Paint" };
const wann = (iso) => `${iso.slice(8, 10)}.${iso.slice(5, 7)}. ${iso.slice(11, 16)}`;

/** Offene Blätter mit Vorschau. kurz = auf der Seite „Heute“ (ohne Verlauf) */
export function karteDruckBitten({ geaendert, kurz = false }) {
  const offen = el("div", { class: "eh-liste" }), verlauf = el("div", { class: "eh-liste" });
  let uhr = null;
  async function vorschau(b, img) {
    try {
      const a = await fetch(`/api/eltern/druck-bild?nr=${b.nr}`, { headers: anfrageKopf(false) });
      if (!a.ok) throw new Error();
      const url = URL.createObjectURL(await a.blob());
      img.onload = () => URL.revokeObjectURL(url);
      img.src = url;
    } catch (_) { img.replaceWith(hilfe("Die Vorschau lädt gerade nicht.")); }
  }
  async function laden() {
    clearTimeout(uhr);
    try {
      const d = await hole("/api/eltern/drucken");
      const antworte = (b, ja) => sende("/api/eltern/druck-bitte", { nr: b.nr, ja }).then(laden).then(() => { geaendert?.(); });
      offen.replaceChildren(...(d.bitten.length ? d.bitten.map((b) => {
        const img = el("img", { class: "eh-druckblatt", alt: `Vorschau: ${b.titel}` });
        vorschau(b, img);
        return el("div", { class: "eh-eintrag spalte" }, el("b", { text: b.titel }), el("small", { text: `${ART[b.art] || "Blatt"} · ${b.name} · ${wann(b.zeit)}` }), img,
          b.stand === "fehler" ? el("p", { class: "eh-warn", text: "⚠️ " + b.grund }) : null,
          b.stand === "druckt" ? el("p", { class: "eh-app-stand", text: b.grund ? `Der Drucker wartet: ${b.grund}.` : "Der Drucker arbeitet …" })
            : el("div", { class: "eh-reihe eng" }, knopf(b.stand === "fehler" ? "Noch einmal drucken" : "Drucken", () => antworte(b, true), "haupt", "Geht an den Drucker ✔"),
              knopf("Nicht drucken", () => antworte(b, false), "leise", "Nicht gedruckt ✔")));
      }) : [el("p", { class: "eh-app-stand", text: "Gerade wartet kein Blatt." })]));
      verlauf.replaceChildren(...(d.verlauf.length ? kurzliste(d.verlauf.map((b) => el("div", { class: "eh-eintrag", text: `${b.titel} · ${wann(b.zeit)} · ${b.stand === "gedruckt" ? "gedruckt" : "nicht gedruckt"}` })), 5)
        : [el("p", { class: "eh-app-stand", text: "Noch nichts." })]));
      if (d.bitten.some((b) => b.stand === "druckt")) uhr = setTimeout(() => offen.isConnected && laden(), 4000);
    } catch (f) { offen.replaceChildren(el("p", { text: "⚠️ " + fehlerText(f) })); }
  }
  laden();
  return karte("Diese Blätter warten",
    kurz ? null : hilfe("Euer Kind sucht am Fernseher ein Bild, ein Foto oder eine Urkunde aus. Hier und per Telegram („Drucken“) seht ihr das Blatt genau so, wie es aus dem Drucker kommt. Ohne euer Ja wird nichts gedruckt."),
    offen, kurz ? null : el("h4", { text: "Zuletzt" }), kurz ? null : verlauf);
}

/** Probeseite als A4-JPEG: Rahmen, Schrift und ein paar Farben */
function probeseite() {
  const c = el("canvas", { width: 1240, height: 1754 }), g = c.getContext("2d");
  g.fillStyle = "#fff"; g.fillRect(0, 0, 1240, 1754);
  g.strokeStyle = "#2f5bd3"; g.lineWidth = 8; g.strokeRect(60, 60, 1120, 1634);
  g.fillStyle = "#222"; g.textAlign = "center"; g.font = "700 80px sans-serif"; g.fillText("FernsehFranzi", 620, 300);
  g.font = "44px sans-serif"; g.fillText("Der Drucker ist verbunden.", 620, 390);
  ["#e63946", "#ff9f1c", "#ffd23f", "#2a9d5c", "#3a86ff", "#8338ec"].forEach((f, i) => { g.fillStyle = f; g.fillRect(170 + i * 150, 520, 150, 150); });
  return c.toDataURL("image/jpeg", .9);
}

export function karteDrucker({ einst, geaendert }) {
  const e = { aktiv: false, adresse: "", name: "", farbe: true, ...(einst || {}) };
  const stand = el("p", { class: "eh-app-stand", text: e.adresse ? `Eingerichtet: ${e.name || e.adresse}` : "Noch kein Drucker eingerichtet." });
  const funde = el("div", { class: "eh-liste" });
  const speichern = () => sende("/api/eltern/einstellungen", { einstellungen: { drucken: e } });
  const an = schalter(e.aktiv, (v, c) => {
    if (v && !e.adresse) { c.checked = false; stand.textContent = "Bitte zuerst den Drucker suchen oder seine Adresse eintragen."; return; }
    e.aktiv = v;
    speichern().then(() => geaendert?.()).catch((f) => { e.aktiv = !v; c.checked = !v; stand.textContent = "⚠️ " + fehlerText(f); });
  });
  async function nimm(adresse) {
    stand.textContent = "Der Drucker wird gefragt …";
    let a;
    try { a = await sende("/api/eltern/drucker-pruefen", { adresse }); } catch (f) { stand.textContent = "⚠️ " + fehlerText(f); throw f; }
    if (!a.info.passt) { stand.textContent = `⚠️ ${a.info.modell} antwortet, versteht aber unsere Blätter nicht. Damit geht es leider nicht.`; throw new Error("Dieser Drucker passt nicht."); }
    e.adresse = a.adresse; e.name = a.info.modell; e.aktiv = true;
    await speichern();
    an.checked = true; feld.value = e.adresse;
    stand.textContent = `✔ ${e.name} ist eingerichtet und Drucken ist an.` + (a.info.grund ? ` Achtung: ${a.info.grund}.` : "");
    funde.replaceChildren();
  }
  async function suchen() {
    funde.replaceChildren(hilfe("Suche läuft, etwa 5 Sekunden …"));
    try {
      const d = await hole("/api/eltern/drucker-suche");
      funde.replaceChildren(...(d.drucker.length ? d.drucker.map((a) => el("div", { class: "eh-eintrag spalte" }, el("b", { text: a.replace(/^ipp:\/\//, "").replace(/\/.*$/, "") }),
        knopf("Diesen nehmen", () => nimm(a), "haupt", "Eingerichtet ✔")))
        : [hilfe("Kein Drucker gefunden. Ist er eingeschaltet und im selben WLAN wie der Fernseher?")]));
    } catch (f) { funde.replaceChildren(hilfe("⚠️ " + fehlerText(f))); }
  }
  const feld = eingabe(e.adresse, () => {}, { placeholder: "Name oder Adresse vom Drucker", "aria-label": "Adresse vom Drucker", class: "eh-breit" });
  return karte("Drucker",
    hilfe("Geht mit WLAN-Druckern, die ohne Treiber drucken können (AirPrint oder Mopria steht meist auf der Packung). Der Fernseher spricht direkt mit dem Drucker, nichts geht ins Internet."),
    stand, zeile("Drucken am Fernseher anbieten", an),
    knopf("Drucker suchen", suchen, "haupt", "Fertig gesucht"), funde,
    el("h4", { text: "Adresse selbst eintragen" }), feld, knopf("Prüfen und nehmen", () => nimm(feld.value), "leise", "Eingerichtet ✔"),
    zeile("Farbe", segment([[true, "Farbig"], [false, "Schwarz-Weiß"]], e.farbe, (v) => { e.farbe = v === true || v === "true"; speichern().catch((f) => { stand.textContent = "⚠️ " + fehlerText(f); }); })),
    knopf("Probeseite drucken", () => sende("/api/eltern/druck-probe", { daten: probeseite() }), "leise", "Beim Drucker ✔"));
}

/** Zeichentablett: Belegung ansehen und zurücksetzen, Bild drehen (Tablett andersherum hinlegen) */
export function karteTablett() {
  const box = el("div", { class: "eh-liste" }, hilfe("Wird geladen …"));
  const laden = () => hole("/api/eltern/tablett").then((d) => {
    const name = (id) => d.funktionen.find((f) => f.id === id)?.name || id;
    box.replaceChildren(
      el("p", { class: "eh-app-stand", text: d.geraet ? `Angesteckt: ${d.geraet.name || "Zeichentablett"}` : "Gerade ist kein Tablett angesteckt." }),
      ...["1", "2"].map((n) => el("div", { class: "eh-eintrag", text: `Taste ${n} am Stift: ${name(d.tasten[n])}` })),
      zeile("Das Tablett liegt", segment([[0, "normal"], [180, "andersherum"]], d.drehen, (v) => sende("/api/eltern/tablett", { drehen: +v }).catch((f) => box.append(hilfe("⚠️ " + fehlerText(f)))))));
  }).catch((f) => box.replaceChildren(hilfe("⚠️ " + fehlerText(f))));
  laden();
  return karte("Zeichentablett",
    hilfe("Unter Gestalten → „Mein Zeichentablett“ belegt euer Kind die Tasten am Stift selbst und stellt ein, wie stark der Druck wirkt. „Andersherum“ passt, wenn das Kabel auf der anderen Seite liegen soll."),
    box, knopf("Tasten wie ab Werk", () => sende("/api/eltern/tablett", { tasten: { 1: "rueckgaengig", 2: "radierer" } }).then(laden), "leise", "Zurückgesetzt ✔"));
}
