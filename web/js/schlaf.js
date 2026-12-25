/* FernsehFranzi 8.0.12 - Schlafseite: Der Fernseher ist aus (CEC), der Pi soll möglichst wenig tun. Schwarz, keine Uhr,
 * keine Animationen; nur alle 30 Sekunden ein kurzer Blick, ob der Server „wach“ meldet (Wecker, Routine, Eltern).
 * Eine Taste führt sofort zur Startseite. Den Wecker bringt der Kiosk ohnehin mit eigenem Auftrag. */
import { nachtwacheStarten } from "./nachtwache.js";
const zurStartseite = () => { location.replace("/"); };
addEventListener("keydown", zurStartseite, { once: true });
addEventListener("pointerdown", zurStartseite, { once: true });
setInterval(async () => {
  try {
    const s = await (await fetch("/api/status", { cache: "no-store" })).json();
    if (!s.schlafen) zurStartseite();
  } catch (_) { /* Server startet gerade neu - beim nächsten Mal */ }
}, 30000);
/* 8.0.231: Zur Nachtruhe steht der Fernseher auf dieser Seite - die Lärm-Wache muss hier weiterlaufen (sie lief nur auf der
 * Startseite und hörte mit der Schlafseite auf). Sie fragt selbst alle 5 Minuten, ob gemessen werden soll. */
nachtwacheStarten();
