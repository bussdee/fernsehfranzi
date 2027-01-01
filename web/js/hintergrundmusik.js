/* FernsehFranzi 10.0 - Franzis Player läuft weiter: Es gibt am Fernseher genau einen Musik-Spieler. Er gehört nicht der
 * Musik-Seite, sondern bleibt, wenn das Kind sie schließt: auf der Startseite, beim Malen und in ruhigen Spielen.
 *
 * Pause macht er von selbst, sobald etwas anderes den Ton braucht (Gründe-Liste): eine Seite, die nicht in LEISE steht, ein
 * anderer Ton oder Film, ein offenes Mikrofon. Ist der Grund weg, geht es an derselben Stelle weiter. Spricht Franzi,
 * wird die Musik nur leiser. Hält das Kind selbst an (PAUSE), bleibt sie aus, bis es wieder PLAY drückt.
 *
 * Kosten: ein <audio>-Element, das der Browser ohne Bild abspielt; kein Zeichnen, kein Takt außer „Stelle merken“ alle 5 s.
 */
import { musikQuelle, musikSpieler } from "./musik.js";
import { effekteLeiser } from "./spiele/kern.js";

/* Seiten ohne eigene Musik und ohne Mikrofon. Alles, was hier nicht steht, hat Vorrang (neue Spiele also zuerst auch). */
export const LEISE = new Set(["archiv-musik", "sprach-wahl", "mitteilungen", "wer-schaut",
  "spiel-aufgaben", "spiel-konto", "spiel-shop", "spiel-kalender", "spiel-wetter", "spiel-news", "spiel-hilfe", "spiel-radar", "spiel-meintag", "spiel-nachrichten", "spiel-fotoalbum",
  "spiel-malen", "spiel-gestalten", "spiel-atelier", "spiel-garten", "spiel-schatzkiste", "spiel-kinderwelten", "spiel-fit",
  "spiel-franzi", "spiel-insel", "spiel-tierrettung", "spiel-zauberstift", "spiel-memory", "spiel-vier", "spiel-puzzle", "spiel-keks", "spiel-detektiv", "spiel-labyrinth"]);
const LANG_MS = 15 * 60 * 1000;              /* so lange wartet die Musik hinter etwas anderem; danach fängt sie nicht mehr von selbst an */
const LAUT = { seite: 1, daneben: .6, sprache: .18 };
const ABSPIELEN = new Set(["MediaPlayPause", "MediaPlay"]), ANHALTEN = new Set(["MediaPause", "MediaStop"]);

let einzig = null;
/** api: {hinweis, sende, hole}, marke(titel|null, läuft) zeigt es oben in der Startseite */
export function hintergrundMusik(api, marke = () => {}) {
  if (einzig) return einzig;
  const quelle = musikQuelle(api, "archiv-musik"), gruende = new Map();
  let seite = null, ort = null, weiter = 0, blende = 0, redet = 0, ruhe = 0, erlaubt = true, zuletzt = "";
  const spieler = musikSpieler(api, quelle, () => { seite?.(); melden(); });
  const audio = spieler.audio, laeuft = () => Boolean(spieler.aktuell()) && !audio.paused;

  function melden() {
    const t = spieler.aktuell();
    marke(t, laeuft() || weiter > 0);
    clearTimeout(ruhe);
    if (t && !laeuft() && !weiter && !seite) ruhe = setTimeout(aus, LANG_MS);             /* angehalten und vergessen: aufräumen */
    if (t && laeuft() && !seite && ort && t.pfad !== zuletzt) api.hinweis(`🎵 ${t.name}`);   /* neues Lied in einem Spiel: kurz zeigen, was läuft */
    if (t) zuletzt = t.pfad;
    effekteLeiser(laeuft() && !seite);
  }

  /* ---------------------------------------------------------------- Lautstärke weich ändern */
  const ziel = () => (redet ? LAUT.sprache : seite || !ort ? LAUT.seite : LAUT.daneben);
  function blenden(auf, dann) {
    clearInterval(blende);
    const von = audio.volume;
    let n = 0;
    blende = setInterval(() => {
      n++; audio.volume = Math.min(1, Math.max(0, von + (auf - von) * n / 8));
      if (n >= 8) { clearInterval(blende); dann?.(); }
    }, 40);
  }
  function richten() {
    if (!spieler.aktuell()) return;
    if (gruende.size) {
      if (laeuft() && !weiter) { weiter = Date.now(); blenden(0, () => { if (gruende.size) audio.pause(); }); }
    } else if (weiter) {
      const lange = Date.now() - weiter > LANG_MS;
      weiter = 0;
      if (lange) return aus();
      audio.play().catch(() => {});
      blenden(ziel());
    } else if (laeuft()) blenden(ziel());
    melden();
  }
  const rein = (grund, was = "") => { gruende.set(grund, was); richten(); };
  const raus = (grund) => { if (gruende.delete(grund)) richten(); };

  /* ---------------------------------------------------------------- Andere Töne und das Mikrofon bemerken */
  const spielen = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function play() {
    if (this !== audio && !this.muted && this.volume > 0 && spieler.aktuell()) {
      const redeton = this.src.includes("/api/stimme"), klang = this.src.includes("/api/klang");
      const los = () => {
        if (klang && this.duration < 4) return;                                             /* kurzer Klang einer Taste */
        if (redeton) { if (!this.__redet) { this.__redet = true; redet++; richten(); } } else rein(this);
      };
      const ende = () => { if (this.__redet) { this.__redet = false; redet--; richten(); } raus(this); };
      if (klang && !this.duration) this.addEventListener("loadedmetadata", () => { if (!this.paused) los(); }, { once: true }); else los();
      for (const e of ["pause", "ended", "error", "emptied"]) this.addEventListener(e, ende, { once: true });
    }
    return spielen.call(this);
  };
  window.addEventListener("ff-lied", (e) => (e.detail ? rein("lied") : raus("lied")));
  const geraete = navigator.mediaDevices;
  if (geraete?.getUserMedia) {
    const oeffnen = geraete.getUserMedia.bind(geraete);
    geraete.getUserMedia = async (wunsch) => {
      if (!wunsch?.audio) return oeffnen(wunsch);
      const grund = {};
      rein(grund, "mikro");
      try {
        const strom = await oeffnen(wunsch);
        for (const spur of strom.getAudioTracks()) {
          const halt = spur.stop.bind(spur);
          spur.stop = () => { halt(); raus(grund); };
          spur.addEventListener("ended", () => raus(grund));
        }
        return strom;
      } catch (f) { raus(grund); throw f; }
    };
  }

  function aus() {
    weiter = 0; clearTimeout(ruhe); clearInterval(blende);
    spieler.leeren();
    audio.volume = 1;
    melden();
  }

  einzig = {
    spieler, aus, laeuft, aktuell: spieler.aktuell,
    /** die Musik-Seite ist offen: sie zeigt den Stand selbst an */
    seite(fn) { seite = fn; clearInterval(blende); audio.volume = 1; melden(); },
    /** Musik-Seite geschlossen: läuft etwas, spielt es weiter, sonst ist Schluss */
    seiteZu() {
      seite = null;
      if (!laeuft() || !erlaubt) return aus();
      melden();
      return api.hinweis("🎵 Die Musik läuft weiter. Die Taste PAUSE hält sie an.");
    },
    /** welche Seite offen ist (null = Startseite) */
    ort(id) {
      if (ort === (id || null)) return;
      ort = id || null;
      if (ort && !LEISE.has(ort)) rein("seite", ort); else if (gruende.has("seite")) raus("seite"); else richten();
    },
    /** Einstellung der Eltern: darf die Musik nach dem Schließen weiterlaufen? */
    erlauben(an) { erlaubt = an !== false; if (!erlaubt && !seite) aus(); },
    bild(t) { return (t.quelle || quelle).cover(t.quelle ? t.pfad : t.albumPfad || t.pfad); },
    /** Musik-Tasten der Fernbedienung überall; false = nicht gebraucht */
    taste(t) {
      if (seite || !spieler.aktuell() || gruende.size) return false;
      if (ABSPIELEN.has(t)) { clearInterval(blende); audio.volume = ziel(); spieler.umschalten(); api.hinweis(audio.paused ? "🎵 Pause" : `🎵 ${spieler.aktuell().name}`); return true; }
      if (ANHALTEN.has(t)) { if (laeuft()) { spieler.umschalten(); api.hinweis("🎵 Pause"); } return true; }
      if (t === "MediaFastForward" || t === "MediaTrackNext") { spieler.weiter(1); return true; }
      if (t === "MediaRewind" || t === "MediaTrackPrevious") { spieler.weiter(-1); return true; }
      return false;
    },
  };
  return einzig;
}
