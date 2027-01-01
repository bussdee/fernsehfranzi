/* FernsehFranzi 10 - „Heute für dich“ auf der Startseite: die Marke oben („2 von 6“) und die Karte der Seitenspalte teilen sich eine
 * Anfrage. Neu geholt wird höchstens alle 20 s und nur, wenn jemand fragt: beim Zurückkommen auf die Startseite oder nach neuen Diamanten. */
import { hole } from "./gemeinsam.js";

const GILT_MS = 20 * 1000;
let stand = null, geholt = -Infinity, laeuft = null;

export function heuteStand(frisch = false) {
  if (!frisch && performance.now() - geholt < GILT_MS) return Promise.resolve(stand);
  laeuft ||= hole("/api/heute").then((d) => { stand = d; geholt = performance.now(); }, () => { stand = null; geholt = performance.now(); })
    .then(() => { laeuft = null; markeZeigen(); return stand; });
  return laeuft;
}
/** Gerade etwas gemacht: beim nächsten Fragen frisch holen */
export function heuteVeraltet() { geholt = -Infinity; }
window.addEventListener("ff-diamanten", heuteVeraltet);
function markeZeigen() {
  const m = document.getElementById("heute-marke"), da = Boolean(stand?.gesamt);
  if (!m) return;
  if (m.hidden === da) m.hidden = !da;
  const text = da ? `${stand.geschafft} von ${stand.gesamt}` : "", s = m.querySelector("span");
  if (s && s.textContent !== text) s.textContent = text;
  m.classList.toggle("fertig", da && stand.geschafft === stand.gesamt);
}
