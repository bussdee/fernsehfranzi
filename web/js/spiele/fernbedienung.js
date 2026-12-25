/* FernsehFranzi 8.0.312 - „Meine Fernbedienung“ (unter Gestalten): für jede Funktion selbst eine Taste wählen, wie bei
 * einem Emulator. OK auf einer Funktion → „Drück jetzt die neue Taste“ → eingabe.py meldet die nächste Taste der
 * Fernbedienung an den Server (statt sie auszuführen). Liegt dort schon eine Funktion, tauschen die beiden.
 * Pfeile, OK und EXIT bleiben immer gleich (damit bedient man diese Seite; die geheime Eltern-Folge steht nicht hier).
 * ↑ ↓ wählen · OK neue Taste · STOP zurück */
import { el } from "../gemeinsam.js";
import { ton } from "./kern.js";

const SICHTBAR = 8;
const BEREIT_MS = 1400;            /* 8.0.317: eingabe.py holt den Status jede Sekunde - vorher würde die Taste noch normal wirken */

export function fernbedienungSeite(inhalt, api, fertig) {
  const z = { liste: [], wahl: 0, oben: 0, lernt: null, rest: 0, meldung: "", art: "", uhr: null, fest: "" };
  const zeilenZahl = () => z.liste.length + 1;            /* + „Alles wie am Anfang“ */

  function zeige() {
    if (z.wahl < z.oben) z.oben = z.wahl;
    if (z.wahl >= z.oben + SICHTBAR) z.oben = z.wahl - SICHTBAR + 1;
    const zeilen = z.liste.map((f, i) => el("div", { class: "gestalten-zeile fb-zeile" + (z.wahl === i ? " gewaehlt" : "") + (f.eigen ? " fb-eigen" : ""),
                                                      "data-id": f.id },
      el("span", { text: f.name }),
      el("b", { class: "fb-taste", text: z.lernt === f.id ? "… drück die Taste" : f.taste_name })));
    zeilen.push(el("div", { class: "gestalten-zeile fb-zeile thema" + (z.wahl === z.liste.length ? " gewaehlt" : ""), "data-id": "zuruecksetzen" },
      el("span", { text: "↩️ Alles wie am Anfang" }), el("b", { text: "OK" })));
    const oben = z.lernt
      ? el("p", { class: "fb-lernen", text: Date.now() < z.bereitAb ? "Moment …" : `Drück jetzt die neue Taste auf der Fernbedienung … (noch ${z.rest}\u00a0s · OK = abbrechen)` })
      : el("p", { class: "leise", text: "Wähl eine Funktion und drück OK – dann die Taste, die du dafür haben willst. " + z.fest });
    inhalt.replaceChildren(el("div", { class: "gestalten fb-seite" },
      el("h3", { class: "fb-titel", text: "🎮 Meine Fernbedienung" }), oben,
      z.meldung ? el("p", { class: "fb-meldung " + z.art, text: z.meldung }) : null,
      ...zeilen.slice(z.oben, z.oben + SICHTBAR)));
  }

  function uebernehmen(d) {
    z.liste = d.funktionen || [];
    z.fest = d.fest || "";
  }

  function laden() {
    return api.hole("/api/fernbedienung").then((d) => { uebernehmen(d); zeige(); })
      .catch((f) => inhalt.replaceChildren(el("div", { class: "meldung-fehler", text: f.message })));
  }

  function lernenEnde(d) {
    clearInterval(z.uhr);
    z.uhr = null;
    const name = z.liste.find((f) => f.id === z.lernt)?.name || "";
    z.lernt = null;
    uebernehmen(d);
    const e = d.lernen?.ergebnis;
    if (e?.fehler) { z.meldung = e.fehler; z.art = "fehler"; ton("fehler"); }
    else if (e) {
      z.meldung = `${name} liegt jetzt auf ${e.taste_name}.` + (e.getauscht ? ` ${e.getauscht} ist dafür auf ${e.getauscht_taste} gewandert.` : "");
      z.art = "gut";
      ton("ok");
    } else {
      z.meldung = "Keine Taste angekommen. Manche Tasten gibt der Fernseher nicht weiter – probier eine andere.";
      z.art = "fehler";
      ton("fehler");
    }
    zeige();
  }

  function lernen(funktion) {
    z.meldung = "";
    api.sende("/api/fernbedienung/lernen", { funktion }).then((d) => {
      z.lernt = funktion;
      z.rest = d.lernen?.rest_s || 20;
      z.bereitAb = Date.now() + BEREIT_MS;
      zeige();
      z.uhr = setInterval(() => {
        api.hole("/api/fernbedienung").then((n) => {
          if (!z.lernt) return;
          if (n.lernen?.funktion) { z.rest = n.lernen.rest_s; zeige(); return; }
          lernenEnde(n);
        }).catch(() => {});
      }, 400);
    }).catch((f) => api.hinweis(f.message));
  }

  function abbrechen() {
    clearInterval(z.uhr);
    z.uhr = null;
    z.lernt = null;
    z.meldung = "";
    api.sende("/api/fernbedienung/abbrechen", {}).catch((f) => console.warn("[fernbedienung] abbrechen:", f.message));   /* läuft nach 20 s ohnehin ab */
    zeige();
  }

  laden();
  return {
    taste(t) {
      if (z.lernt) {                                       /* andere Tasten meldet eingabe.py direkt an den Server */
        if (t === "Enter" || t === " " || t === "Escape" || t === "Backspace") { abbrechen(); ton("bewegen"); }
        return true;
      }
      if (t === "ArrowUp") { z.wahl = Math.max(0, z.wahl - 1); zeige(); ton("bewegen"); return true; }
      if (t === "ArrowDown") { z.wahl = Math.min(zeilenZahl() - 1, z.wahl + 1); zeige(); ton("bewegen"); return true; }
      if (t === "Enter" || t === " ") {
        if (z.wahl === z.liste.length) {
          api.sende("/api/fernbedienung/zuruecksetzen", {}).then(() => {
            z.meldung = "Alles ist wieder wie am Anfang."; z.art = "gut"; ton("ok"); return laden();
          }).catch((f) => api.hinweis(f.message));
        } else if (z.liste[z.wahl]) lernen(z.liste[z.wahl].id);
        return true;
      }
      if (t === "Escape" || t === "Backspace") { fertig(); return true; }
      return true;
    },
    schliesse() { if (z.lernt) abbrechen(); clearInterval(z.uhr); },
  };
}
