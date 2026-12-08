/* FernsehFranzi 8.0.12 - Schlafseite: Der Fernseher ist aus (CEC), der Pi soll möglichst wenig tun. Schwarz, keine Uhr,
 * keine Animationen; nur alle 30 Sekunden ein kurzer Blick, ob der Server „wach“ meldet (Wecker, Routine, Eltern).
 * Eine Taste führt sofort zur Startseite. Den Wecker bringt der Kiosk ohnehin mit eigenem Auftrag. */
const zurStartseite = () => { location.replace("/"); };
addEventListener("keydown", zurStartseite, { once: true });
addEventListener("pointerdown", zurStartseite, { once: true });
setInterval(async () => {
  try {
    const s = await (await fetch("/api/status", { cache: "no-store" })).json();
    if (!s.schlafen) zurStartseite();
  } catch (_) { /* Server startet gerade neu - beim nächsten Mal */ }
}, 30000);
