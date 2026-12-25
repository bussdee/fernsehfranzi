/* FernsehFranzi 9 - Abspieler für alles Selbstgemachte (früher in musikstudio.js): Tondateien über ein <audio>, Takte und große
 * Lieder über liedbastler.js. Eine Sache läuft zur Zeit. Im Leerlauf läuft nichts, die Anzeige folgt nur Ereignissen des Players. */
import { protokoll } from "../gemeinsam.js";

export function abspieler(api) {
  let jetzt = null, audio = null, takt = null, wechsel = () => {}, stand = () => {}, nr = 0;
  const gleich = (a, b) => Boolean(a && b && a.art === b.art && a.id === b.id);
  function stopp() {
    nr++;
    if (audio) { audio.pause(); audio.removeAttribute("src"); audio.load(); audio = null; }
    takt?.stopp();
    takt = null;
    const war = jetzt;
    jetzt = null;
    if (war) wechsel();
  }
  async function spiele(x, takte) {
    stopp();
    const meins = ++nr;
    jetzt = x;
    wechsel();
    if (x.url) {
      const a = audio = new Audio(x.url);
      a.addEventListener("timeupdate", () => { if (nr === meins) stand({ sekunde: a.currentTime, dauer: isFinite(a.duration) ? a.duration : x.sekunden || 0 }); });
      a.addEventListener("ended", () => { if (nr === meins) stopp(); });
      a.play().catch((e) => { protokoll("Meine Musik: abspielen")(e); if (nr === meins) { api.hinweis("Das kann ich gerade nicht abspielen."); stopp(); } });
      return;
    }
    let lb, mq;
    try { [lb, mq] = await Promise.all([import("./liedbastler.js"), import("../musik.js")]); }
    catch (e) { protokoll("Meine Musik: Takte laden")(e); api.hinweis("Das kann ich gerade nicht abspielen."); stopp(); return; }
    if (nr !== meins) return;
    const folge = x.art === "takt" ? [x, x] : (x.folge || []).map((id) => takte.find((y) => y.id === id)).filter(Boolean);      /* ein Takt läuft zweimal */
    if (!folge.length) { api.hinweis("In diesem Lied sind keine Takte mehr."); stopp(); return; }
    const laenge = (l) => (l.spuren[0]?.schritte.length || 16) * 15 / l.tempo, gesamt = folge.reduce((a, l) => a + laenge(l), 0);
    takt = lb.folgeAbspielen(folge, mq.musikQuelle(api, "lied-samples"), (schritt, tn) => {
      if (nr !== meins) return;
      if (schritt < 0) { stopp(); return; }
      if (schritt % 4 === 0) stand({ sekunde: folge.slice(0, tn).reduce((a, l) => a + laenge(l), 0) + schritt * 15 / folge[tn].tempo, dauer: gesamt });
    }, false);
  }
  return {
    stopp, laeuft: () => jetzt, ist: (x) => gleich(jetzt, x),
    umschalten(x, takte = []) { if (gleich(jetzt, x)) stopp(); else spiele(x, takte); },
    beiWechsel(f) { wechsel = f; }, beiStand(f) { stand = f; },
  };
}
