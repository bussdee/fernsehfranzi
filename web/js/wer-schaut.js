/* FernsehFranzi 9 - „Wer schaut?“: das Profil wählen. Braucht ein Profil die Eltern-PIN, fragt ein kleines Feld danach.
 * GET /api/profile, POST /api/profil/wechseln {id, pin?}. Der Server entscheidet, wer ohne PIN wechseln darf; hier wird
 * nichts gemerkt und keine PIN gespeichert. Nach dem Wechsel lädt die Seite neu, damit nichts vom vorigen Profil stehen bleibt. */
import { el, franzi, hole, sende } from "./gemeinsam.js";
import { ton } from "./spiele/kern.js";
import { waehlbar, knopf, hilfe, seitenFokus } from "./bausteine.js";

const FARBEN = ["#e8b04a", "#4b9c8a", "#7a5fb0", "#c0626f", "#4d7fc0", "#8b6a52", "#5b9a4d", "#a8578f"];
const FIGUREN = ["blau", "orange", "gruen", "lila"];
const PIN_MAX = 8, PIN_MIN = 4;

export function werSchaut(box, { schliessen, hinweis, muss = false }) {
  const leute = el("div", { class: "leute" }, el("p", { class: "leise", text: "Einen Moment …" }));
  box.className = "b-wurzel b-seite wer b-rein";
  box.append(el("h1", { text: "Wer schaut?" }), leute, hilfe(["Pfeile", "wählen"], ["OK", "weiter"], ...(muss ? [] : [["STOP", "zurück"]])));
  const seite = seitenFokus(box, { ton });
  let pin = null, laeuft = false;

  async function wechseln(p, ziffern) {
    if (laeuft) return;
    laeuft = true;
    try {
      await sende("/api/profil/wechseln", ziffern ? { id: p.id, pin: ziffern } : { id: p.id });
      ton("ok");
      location.reload();
    } catch (f) {
      laeuft = false;
      if (pin) { pin.falsch(f.message); return; }
      if (p.braucht_pin || f.daten?.braucht_pin || /pin/i.test(f.message)) { pinFragen(p); return; }
      hinweis(f.message); ton("fehler");
    }
  }

  function pinFragen(p) {
    let ziffern = "";
    const stellen = el("div", { class: "stellen" }), satz = el("p", { text: `Mama oder Papa geben sie für „${p.name}“ ein.` });
    const zeige = () => stellen.replaceChildren(...Array.from({ length: Math.max(PIN_MIN, ziffern.length) }, (_, i) => el("i", { class: i < ziffern.length ? "voll" : "" })));
    const dazu = (z) => { if (ziffern.length < PIN_MAX) { ziffern += z; ton("bewegen"); zeige(); } };
    const weg = () => { ziffern = ziffern.slice(0, -1); zeige(); };
    const zu = () => { pin = null; ebene.remove(); };
    const fertig = () => { if (ziffern.length < PIN_MIN) { satz.textContent = "Die PIN hat mindestens vier Ziffern."; ton("fehler"); } else wechseln(p, ziffern); };
    const ebene = el("div", { class: "b-schleier" }, el("div", { class: "b-dialog pin b-rein", role: "dialog", "aria-label": "Eltern-PIN" }, el("h1", { text: "Eltern-PIN" }), satz, stellen,
      el("div", { class: "tasten" }, ...[1, 2, 3, 4, 5, 6, 7, 8, 9].map((z) => knopf(String(z), () => dazu(String(z)))), knopf("Löschen", weg, "wort"), knopf("0", () => dazu("0")), knopf("Fertig", fertig, "wort"))));
    box.append(ebene);
    zeige();
    const fokus = seitenFokus(ebene, { ton });
    fokus.waehle(ebene.querySelector("[data-f]"));
    pin = {
      falsch: (text) => { ziffern = ""; zeige(); satz.textContent = text; satz.className = "mahnung"; ton("fehler"); },
      taste: (t) => {
        if (/^[0-9]$/.test(t)) { dazu(t); if (ziffern.length >= PIN_MIN) fokus.waehle(ebene.querySelector(".b-knopf:last-child")); }   /* OK meint jetzt „Fertig“ */
        else if (t === "Backspace" && ziffern) weg();
        else if (t === "Escape" || t === "Backspace") zu();
        else fokus.taste(t);
      },
    };
  }

  hole("/api/profile").then(({ aktiv, profile }) => {
    leute.replaceChildren(...profile.map((p, i) => {
      const kopf = p.stufe === "klein" || p.stufe === "kind" ? franzi(i % 2 ? "jubel" : "hallo", "", { farbe: FIGUREN[i % FIGUREN.length] }) : null;
      const k = waehlbar(el("button", { class: "person", type: "button", tabindex: "-1", "data-id": p.id },
        el("div", { class: "kopfbild", style: `--farbe: ${FARBEN[i % FARBEN.length]}` }, kopf && document.documentElement.dataset.franzi !== "aus" ? kopf : el("b", { text: (p.name || "?").trim()[0].toUpperCase() })),
        el("div", { class: "name" + ((p.name || "").length > 12 ? " lang" : ""), text: p.name || "Ohne Namen" }), el("div", { class: "unter", text: p.id === aktiv && !muss ? "Schaut gerade" : p.braucht_pin ? "Mit Eltern-PIN" : "" })),
      () => (p.id === aktiv && !muss ? schliessen() : p.braucht_pin ? pinFragen(p) : wechseln(p)));
      return k;
    }));
    leute.classList.toggle("viele", profile.length > 4);
    seite.waehle(leute.querySelector(`[data-id="${aktiv}"]`) || leute.firstElementChild);
  }).catch((f) => leute.replaceChildren(el("p", { class: "leise", text: f.message })));

  return { taste(t) {
    if (pin) { pin.taste(t); return true; }
    if (t.startsWith("Arrow") || t === "Enter" || t === " ") seite.taste(t);
    else if (!muss || !["Escape", "Backspace"].includes(t)) return false;      /* STOP schließt start.js; ohne Wahl geht es nicht weiter */
    return true;
  }, schliesse() {} };
}
