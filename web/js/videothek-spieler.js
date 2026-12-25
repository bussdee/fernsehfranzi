/* FernsehFranzi 9 - Videothek: der Player und die Seite danach.
 * Vor dem Film hat der Server „start“ erlaubt. Danach meldet die Seite alle 15 s die Stelle (videothek/stand) und beim Verlassen
 * „ende“; ob eine Ausleihe damit angesehen ist, entscheidet der Server. Nach dem Film kommt ein Schluss mit Ideen für danach,
 * nie von selbst der nächste Film. */
import { el, franzi, protokoll, tastenHilfe } from "./gemeinsam.js";
import { ton } from "./spiele/kern.js";
import { knopf, waehlbar, seitenFokus } from "./bausteine.js";

const SPRUNG_S = 10, MELDEN_MS = 15000, LEISTE_MS = 4000, WEITER_S = 10;
const APP = "archiv-video";
const uhr = (s) => { s = Math.max(0, Math.floor(s || 0)); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return (h ? `${h}:${String(m).padStart(2, "0")}` : m) + ":" + String(s % 60).padStart(2, "0"); };

export function spieler(box, api, film, nach) {
  const video = el("video", { class: "vt-video", playsinline: true, preload: "auto" });
  const strich = el("i"), zeit = el("span"), stand = el("span", { class: "vt-pause" });
  const leiste = el("div", { class: "vt-leiste" }, el("div", { class: "vt-leiste-titel", text: film.titel + (film.folge ? ` · ${film.folge}` : "") }), el("div", { class: "vt-balken" }, strich), el("div", { class: "vt-leiste-zeit" }, zeit, stand));
  const warten = el("div", { class: "vt-laedt", text: "Einen Moment …" });
  const buehne = el("div", { class: "vt-buehne" }, video, warten, leiste);
  const z = { bis: 0, gemeldet: Date.now(), zu: false, seite: null, ziel: film.ab || 0, fehler: 0, uhr: 0 };
  box.append(buehne);
  leisteZeigen();

  function quelle() { video.src = `/api/hoerbuch/datei?app=${APP}&pfad=${encodeURIComponent(film.datei)}`; }
  video.addEventListener("loadedmetadata", () => { if (z.ziel > 3) video.currentTime = Math.min(z.ziel, Math.max(0, (video.duration || z.ziel + 5) - 5)); });
  video.addEventListener("playing", () => { warten.hidden = true; z.fehler = 0; });
  video.addEventListener("waiting", () => { warten.textContent = "Einen Moment …"; warten.hidden = false; });
  video.addEventListener("seeked", () => { warten.hidden = true; });
  video.addEventListener("ended", () => verlassen(true));
  video.addEventListener("error", () => {
    if (z.zu || z.seite) return;
    const code = video.error?.code;
    if (video.currentTime > 1) z.ziel = Math.floor(video.currentTime);
    melden(false);
    if (code !== 4 && z.fehler++ < 3) { warten.textContent = "Die Verbindung ist weg. Ich versuche es noch einmal …"; warten.hidden = false; z.uhr = setTimeout(() => { if (!z.zu && !z.seite) { quelle(); los(); } }, 4000); return; }
    fehlerZeigen(code === 4 && z.ziel < 5 ? "Dieses Video lässt sich hier nicht abspielen. Bitte sag Mama oder Papa Bescheid." : "Der Film ist gerade nicht erreichbar.");
  });
  const los = () => video.play().catch((f) => { if (f.name !== "AbortError") leisteZeigen(); });
  quelle(); los();

  function leisteZeigen() { z.bis = Date.now() + LEISTE_MS; malen(); }
  function malen() {
    const d = video.duration || 0;
    strich.style.transform = `scaleX(${d ? video.currentTime / d : 0})`;
    zeit.textContent = `${uhr(video.currentTime)} von ${uhr(d)}`;
    stand.textContent = video.paused ? "angehalten · OK spielt weiter" : "";
    leiste.classList.toggle("zeigen", video.paused || Date.now() < z.bis);
  }
  /* 1 s reicht für Balken und Uhr; ist die Leiste weg, wird nur gezählt */
  const takt = setInterval(() => {
    if (z.seite) return;
    if (leiste.classList.contains("zeigen")) malen();
    if (!video.paused && Date.now() - z.gemeldet >= MELDEN_MS) melden(true);
  }, 1000);
  /* Ein laufender Film ist keine Pause am Fernseher */
  const wach = setInterval(() => { if (!video.paused && !z.seite) api.sende("/api/eingabe", { tasten: [] }).catch(protokoll("/api/eingabe")); }, 60000);

  function melden(spielt, fertig = false) {
    z.gemeldet = Date.now();
    const s = Math.floor(video.currentTime || z.ziel || 0);
    return api.sende("/api/videothek/stand", { datei: film.datei, sekunde: s, dauer: Math.floor(Number.isFinite(video.duration) ? video.duration : 0), spielt, fertig }).then((r) => {
      if (r?.stopp && !z.zu && !z.seite) { aus(); api.sende("/api/videothek/ende", { datei: film.datei }).catch(protokoll("videothek/ende")); schluss({ ideen: [], text: r.stopp }); }
    }).catch(protokoll("videothek/stand"));
  }
  function aus() { clearTimeout(z.uhr); video.pause(); video.removeAttribute("src"); video.load(); }
  function pause() {
    if (video.paused) los(); else { video.pause(); melden(false); }
    leisteZeigen();
  }
  function springen(s) {
    video.currentTime = Math.max(0, Math.min((video.duration || 1) - 1, video.currentTime + s));
    leisteZeigen();
  }

  /** fertig: bis zum Ende gelaufen. Sonst zurück zur Seite des Titels, außer der Server sagt: angesehen, Schluss. */
  async function verlassen(fertig = false) {
    if (z.seite || z.geht) return;
    z.geht = true;
    video.pause();
    let r = null;
    try { await melden(false, fertig); if (z.seite || z.zu) return; r = await api.sende("/api/videothek/ende", { datei: film.datei, fertig }); } catch (f) { protokoll("videothek/ende")(f); }
    if (z.zu) return;
    aus();
    if (r && (r.schluss || r.naechste)) { schluss(r); return; }
    raus(nach.zurueck);
  }
  function raus(dann) { z.zu = true; clearInterval(takt); clearInterval(wach); clearTimeout(z.uhr); clearInterval(z.zaehler); buehne.remove(); dann?.(); }

  function fehlerZeigen(text) {
    aus();
    api.sende("/api/videothek/ende", { datei: film.datei }).catch(protokoll("videothek/ende"));
    seite(el("h1", { text }), el("p", { class: "vt-satz", text: "Deine Ausleihe und die Stelle im Film bleiben gemerkt." }), el("div", { class: "vt-knoepfe" }, knopf("Zurück", () => raus(nach.zurueck), "haupt")));
  }
  function seite(...teile) {
    leiste.remove(); warten.remove(); video.remove();
    const s = z.seite = el("div", { class: "vt-schluss b-rein" }, document.documentElement.dataset.franzi === "aus" ? null : franzi("froh", "vt-franzi"), ...teile);
    buehne.append(s);
    z.fokus = seitenFokus(s, { ton });
    z.fokus.waehle(s.querySelector("[data-zuerst]") || s.querySelector("[data-f]"));
  }
  /** Freundliches Ende: Was jetzt? Bei Serien darf die nächste Folge kommen, solange noch keine zwei am Stück liefen. */
  function schluss(r) {
    const raum = knopf("Zur Videothek", () => raus(nach.zurueck)), n = r.naechste;
    const ideen = (r.ideen || []).map((i) => waehlbar(el("div", { class: "vt-idee" + (i.app ? "" : " still") }, el("span", { class: "vt-gross", text: i.symbol }), el("b", { text: i.name }), el("small", { text: i.text })),
      () => (i.app ? raus(() => nach.app(i.app)) : raus(() => api.hinweis(i.name === "Rausgehen" ? "Viel Spaß draußen!" : "Schlaf gut!") || nach.zurueck()))));
    if (n) {
      const weiter = knopf("Nächste Folge", () => raus(() => nach.weiter(n.datei))), gut = knopf("Genug für heute", () => raus(nach.zurueck));
      (r.von_selbst ? weiter : gut).dataset.zuerst = "";
      const countdown = el("p", { class: "vt-satz" });
      seite(el("h1", { text: "Die Folge ist zu Ende." }), el("p", { class: "vt-satz", text: `Danach käme: ${n.name}` }), countdown, el("div", { class: "vt-knoepfe" }, weiter, gut));
      if (r.von_selbst) {
        let rest = WEITER_S;
        const zaehlen = () => { countdown.textContent = `Sie beginnt in ${rest} Sekunden.`; if (rest-- <= 0) { clearInterval(z.zaehler); raus(() => nach.weiter(n.datei)); } };
        zaehlen(); z.zaehler = setInterval(zaehlen, 1000);
      }
      return;
    }
    const kopf = r.text || (r.folgen > 1 ? "Das waren zwei Folgen. Jetzt ist Pause." : `Das war „${film.titel}“.`);
    seite(el("h1", { text: r.folgen > 2 ? `Das waren ${r.folgen} Folgen. Jetzt ist Pause.` : kopf }), ideen.length ? el("p", { class: "vt-satz", text: "Was machst du jetzt?" }) : null,
      ideen.length ? el("div", { class: "vt-ideen" }, ...ideen) : null, el("div", { class: "vt-knoepfe" }, raum));
  }

  return {
    taste(t) {
      const stopp = t === "Escape" || t === "Backspace" || t === "MediaStop";
      if (z.seite) {
        if (z.zaehler && t !== "Enter") { clearInterval(z.zaehler); z.zaehler = 0; }
        if (stopp) raus(nach.zurueck); else z.fokus.taste(t);
        return true;
      }
      if (stopp) { verlassen(); return true; }
      if (["Enter", " ", "MediaPlayPause", "p", "P"].includes(t) || (t === "MediaPlay" && video.paused) || (t === "MediaPause" && !video.paused)) { pause(); return true; }
      if (t === "ArrowRight" || t === "MediaFastForward") springen(SPRUNG_S);
      else if (t === "ArrowLeft" || t === "MediaRewind") springen(-SPRUNG_S);
      else if (t === "PageDown") springen(60);
      else if (t === "PageUp") springen(-60);
      else leisteZeigen();
      return true;
    },
    /* HOME, Sperrzeit, Wecker: Die Stelle geht noch raus, den Rest erledigt der Server */
    schliesse() {
      if (z.zu) return;
      if (!z.seite) { video.pause(); melden(false).then(() => api.sende("/api/videothek/ende", { datei: film.datei })).catch(protokoll("videothek/ende")); aus(); }
      raus(null);
    },
  };
}
