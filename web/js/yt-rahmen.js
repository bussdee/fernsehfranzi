/* FernsehFranzi 9 - die Abspielseite für YouTube (web/yt-rahmen.html, immer unter http://localhost:<Port>).
 *
 * Von „http://127.0.0.1“ (reine IP-Adresse) verweigert YouTube viele Videos mit Fehler 150, von „http://localhost“ nicht.
 * Zwei Wege führen hierher:
 *   #f=<Schlüssel>  eigenes Chromium-Fenster (kiosk.py, starte_youtube). Die Liste kommt vom Server und enthält nur, was die
 *                   Eltern ausgesucht haben. Der Schlüssel gilt nur für dieses Fenster und nur für /api/youtube/fenster.
 *   ?v=<id>         ein einzelnes Video im Kiosk (Songbuch).
 *
 * Schutz: Der Player bekommt weder Maus noch Fokus, eine durchsichtige Schicht (#schutz) fängt jeden Klick ab, und im eigenen
 * Fenster behält die Seite jede Taste für sich. Der Player wird nie überdeckt (Regeln von YouTube, auch wegen der Werbung):
 * Hinweise stehen in einem Streifen darunter, das Bild rückt dafür zusammen. In der Pause und am Ende ist der Player
 * ausgeblendet, damit dort keine fremden Vorschläge stehen; er spielt nie unsichtbar weiter.
 */
const $ = (id) => document.getElementById(id);
const FRAGE_MS = 2000, STAND_MS = 15000, SPRUNG_S = 10;
const ZEIT = { ...{ bereit: 25000, puffern: 12000, aufgeben: 60000, anlauf: 40000, anlaufEnde: 150000, weiter: 6000, liste: 60000 },
               ...(window.__ffYtZeit || {}) };                                  /* nur die Browser-Tests verkürzen das */
const SPIELT = 1, PAUSE = 2, ENDE = 0;
const FEHLER = {
  2: "Die Adresse von diesem Video stimmt nicht. Sag Mama oder Papa Bescheid.",
  5: "Dieses Video kann der Fernseher gerade nicht abspielen.",
  100: "Dieses Video gibt es nicht mehr.",
  101: "Dieses Video darf nur direkt bei YouTube laufen. Sag Mama oder Papa Bescheid.",
  150: "Dieses Video darf nur direkt bei YouTube laufen. Sag Mama oder Papa Bescheid.",
  153: "Der Player konnte nicht starten. Sag Mama oder Papa Bescheid.",
};
const INTERNET = "Gerade kommt nichts aus dem Internet. Vielleicht ist das WLAN weg.";

const z = { liste: [], stelle: 0, staende: {}, profil: "", klein: false, player: null, lauf: 0, zeigt: "laden", fehlerFolge: 0,
            ziel: null, untertitel: false, pauseVomServer: false, hinweisNr: 0, zuletztGut: 0, zu: false };

/* ------------------------------------------------ Server */
const schluessel = (() => {
  const neu = new URLSearchParams(location.hash.slice(1)).get("f");
  if (neu) {
    sessionStorage.setItem("f", neu);
    history.replaceState(null, "", location.pathname);        /* der Player meldet YouTube die Adresse der Seite */
  }
  return neu || (new URLSearchParams(location.search).has("v") ? "" : sessionStorage.getItem("f") || "");
})();
const eigenesFenster = Boolean(schluessel);

async function frage(pfad, daten) {
  const opt = { headers: { "X-FF-Token": schluessel }, cache: "no-store" };
  if (daten) {
    Object.assign(opt, { method: "POST", body: JSON.stringify(daten) });
    Object.assign(opt.headers, { "Content-Type": "application/json", "X-FF-Profil": z.profil });
  }
  const a = await fetch(pfad, opt);
  if (a.status === 403 || a.status === 409) { fensterZu(); throw new Error("Fenster gehört zu keinem Video mehr"); }
  if (!a.ok) throw new Error("Server: " + a.status);
  return a.json();
}

function jetzt() {
  let zeit = 0, dauer = 0, zustand = -1;
  try { zeit = z.player?.getCurrentTime?.() || 0; dauer = z.player?.getDuration?.() || 0; zustand = z.player?.getPlayerState?.() ?? -1; } catch (_) { /* noch nicht da */ }
  return { zeit, dauer, zustand };
}

function melde(art, mehr) {
  if (!eigenesFenster || !z.profil) return Promise.resolve();
  const { zeit: gemeldet, dauer: laenge, zustand } = jetzt();
  /* ein Player, der noch lädt oder gerade gescheitert ist, meldet 0 - das darf die gemerkte Stelle nicht löschen */
  const zeit = gemeldet || z.zuletztGut, dauer = z.lief ? laenge : 0;
  if (dauer) z.staende[z.liste[z.stelle]?.id] = dauer >= 300 && zeit >= 30 && zeit <= dauer - 30 ? Math.floor(zeit) : 0;   /* wie youtube_fenster.py */
  return frage("/api/youtube/fenster", { art, stelle: z.stelle, zeit, dauer, spielt: art === "stand" && zustand === SPIELT,
    qualitaet: z.player?.getPlaybackQuality?.() || "", ...mehr })
    .catch((f) => console.warn("[youtube/fenster]", f.message));
}

/* Das Fenster schließt sonst kiosk.py; das hier greift, wenn der Server das Fenster nicht mehr kennt oder nicht antwortet. */
function fensterZu() {
  if (z.zu) return;
  z.zu = true;
  playerWeg();
  karte("👋", "Bis gleich!", "");
  setTimeout(() => window.close(), 1500);
}

async function zurListe() {
  if (!eigenesFenster || z.zu) return;
  const meldung = melde("zu");
  playerWeg();
  karte("👋", "Zurück zu deinen Videos …", "");
  await meldung;
  setTimeout(fensterZu, 4000);
}

/* ------------------------------------------------ Anzeige */
/* Pi 3: YouTube wählt die Auflösung nach der Größe des Players. Er ist dort 640 × 360 groß und wird nur vergrößert gezeigt. */
function anordnen() {
  const b = z.klein ? 640 : innerWidth, h = z.klein ? 360 : innerHeight;
  const platz = innerHeight * ($("leiste").hidden ? 1 : 0.86);
  const f = Math.min(innerWidth / b, platz / h);
  Object.assign($("buehne").style, { width: b + "px", height: h + "px",
    transform: `translate(${Math.round((innerWidth - b * f) / 2)}px, ${Math.round((platz - h * f) / 2)}px) scale(${f})` });
}

function karte(symbol, text, tasten) {
  $("karte-symbol").textContent = symbol;
  $("karte-text").textContent = text;
  $("karte-tasten").textContent = eigenesFenster ? tasten : "";
  $("karte").hidden = false;
  $("buehne").classList.add("weg");
}

function playerZeigen() { $("karte").hidden = true; $("buehne").classList.remove("weg"); }

let leisteUhr = 0;
function leiste(text, ms) {
  clearTimeout(leisteUhr);
  $("leiste").textContent = text || "";
  $("leiste").hidden = !text;
  anordnen();
  if (text && ms) leisteUhr = setTimeout(() => leiste(""), ms);
}

function zeitText(s) {
  s = Math.max(0, Math.floor(s));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sek = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${sek}` : `${m}:${sek}`;
}

/* ------------------------------------------------ Player */
let apiLaden = null;
function ladeApi() {
  if (window.YT?.Player) return Promise.resolve(window.YT);
  apiLaden ||= new Promise((fertig, fehler) => {
    window.onYouTubeIframeAPIReady = () => fertig(window.YT);
    const s = document.createElement("script");
    s.src = "https://www.youtube.com/iframe_api";
    const kaputt = () => { s.remove(); apiLaden = null; fehler(new Error(INTERNET)); };
    s.onerror = kaputt;
    setTimeout(() => { if (!window.YT?.Player) kaputt(); }, ZEIT.bereit);
    document.head.append(s);
  });
  return apiLaden;
}

function playerWeg() {
  z.lauf++;
  try { z.player?.destroy(); } catch (_) { /* weg */ }
  z.player = null;
  $("buehne").replaceChildren();
}

async function spiele(stelle, vonVorn) {
  playerWeg();
  const lauf = z.lauf, v = z.liste[stelle];
  Object.assign(z, { stelle, zeigt: "laden", ziel: null, seit: Date.now(), zuletztGut: 0, lief: false });
  leiste("");
  karte("⏳", v.titel || "Das Video wird geholt …", "Zurück: STOP oder Ⓑ");
  let YT;
  try { YT = await ladeApi(); } catch (f) { if (lauf === z.lauf) gescheitert(f.message, "netz"); return; }
  if (lauf !== z.lauf) return;
  const ziel = document.createElement("div");
  $("buehne").replaceChildren(ziel);
  anordnen();
  const start = vonVorn === true ? 0 : typeof vonVorn === "number" ? Math.floor(vonVorn) : z.staende[v.id] || 0;
  const aktuell = (tun) => (ev) => { if (lauf === z.lauf) tun(ev); };
  const bereitUhr = setTimeout(aktuell(() => gescheitert(INTERNET, "netz")), ZEIT.bereit);
  z.player = new YT.Player(ziel, {
    host: "https://www.youtube-nocookie.com",
    videoId: v.id,
    playerVars: { autoplay: 1, controls: 0, disablekb: 1, fs: 0, rel: 0, iv_load_policy: 3, playsinline: 1, hl: "de", cc_lang_pref: "de",
                  cc_load_policy: z.untertitel ? 1 : 0, origin: location.origin, ...(start ? { start } : {}) },
    width: "100%", height: "100%",
    events: {
      onReady: aktuell((ev) => {
        clearTimeout(bereitUhr);
        ev.target.getIframe().setAttribute("tabindex", "-1");
        z.zeigt = "video"; z.seit = Date.now();
        playerZeigen();                                       /* erst sichtbar, dann abspielen - so wollen es die Regeln */
        if (start) leiste(`Weiter ab ${zeitText(start)}  ·  Taste 0: von vorn`, 6000);
        if (z.pauseVomServer) bewegungspause(z.pauseVomServer); else ev.target.playVideo();
        fokusZurueck();
      }),
      onStateChange: aktuell((ev) => zustand(ev.data)),
      onApiChange: aktuell(untertitelAnwenden),
      onError: aktuell((ev) => {
        clearTimeout(bereitUhr);
        console.warn("YouTube-Fehler", ev?.data, "bei", Math.round(z.zuletztGut), "s");
        gescheitert(FEHLER[ev?.data] || "Dieses Video lässt sich hier nicht abspielen.", ev?.data);
      }),
    },
  });
}

let pauseUhr = 0, folgeUhr = 0;
function zustand(s) {
  clearTimeout(pauseUhr);
  z.seit = Date.now();
  if (s === SPIELT) {
    if (z.pauseVomServer) { z.player.pauseVideo(); return; }
    Object.assign(z, { zeigt: "video", lief: true, fehlerFolge: 0 });
    playerZeigen();
    if (z.stockt) { z.stockt = false; leiste(""); }
    untertitelAnwenden();
  } else if (s === PAUSE) {
    pauseUhr = setTimeout(pauseZeigen, 350);                  /* beim Spulen meldet der Player kurz „Pause“ */
  } else if (s === ENDE) {
    melde("stand");
    weiter();
  }
}

function pauseZeigen() {
  if (z.zeigt !== "video" || z.player?.getPlayerState?.() !== PAUSE) return;
  z.zeigt = "pause";
  melde("stand");
  if (z.pauseVomServer) { bewegungspause(z.pauseVomServer); return; }
  const { zeit, dauer } = jetzt();
  karte("⏸", `${z.liste[z.stelle].titel}${dauer ? `  ·  ${zeitText(zeit)} von ${zeitText(dauer)}` : ""}`,
        "Weiter: OK oder Ⓐ  ·  Spulen: ⏪ ⏩  ·  Anderes Video: ← →  ·  Zurück: STOP oder Ⓑ");
}

function abspielen() {
  if (!z.player?.playVideo || z.pauseVomServer) return;
  z.zeigt = "video"; z.seit = Date.now();
  playerZeigen();
  z.player.playVideo();
}

function weiter() {
  if (z.stelle < z.liste.length - 1) spiele(z.stelle + 1);
  else if (eigenesFenster) zurListe();
  else { playerWeg(); z.zeigt = "fertig"; karte("🎵", "Fertig!", ""); }
}

function gescheitert(text, code) {
  const { zeit } = jetzt();
  z.nochmalAb = zeit || z.zuletztGut || undefined;
  melde("fehler", { code: String(code ?? "") });
  playerWeg();
  leiste("");
  z.zeigt = "fehler";
  z.fehlerFolge++;
  const lauf = z.lauf;
  /* Eine Playlist überspringt ein kaputtes Video von selbst - aber nicht ohne Internet und nicht endlos */
  const naechstes = code !== "netz" && z.fehlerFolge < 3 && z.liste[z.stelle + 1]?.eintrag === z.liste[z.stelle].eintrag;
  karte(code === "netz" ? "📡" : "🙈", text + (naechstes ? " Gleich kommt das nächste." : ""), "Nochmal versuchen: OK oder Ⓐ  ·  Zurück: STOP oder Ⓑ");
  clearTimeout(folgeUhr);
  folgeUhr = setTimeout(() => { if (lauf === z.lauf && z.zeigt === "fehler") { if (naechstes) spiele(z.stelle + 1); else zurListe(); } },
                        naechstes ? ZEIT.weiter : ZEIT.liste);
}

/* Untertitel sind aus; cc_load_policy allein reicht nicht, YouTube blendet sonst automatische ein */
function untertitelAnwenden() {
  try {
    if (z.untertitel) { z.player.loadModule?.("captions"); z.player.setOption?.("captions", "track", { languageCode: "de" }); }
    else { z.player.unloadModule?.("captions"); z.player.unloadModule?.("cc"); }
  } catch (_) { /* ältere Player kennen das Modul nicht */ }
}

/* Mehrere Drücke werden ein Sprung: Jeder einzelne lädt am Pi 3 sonst neu */
let sprungUhr = 0;
function springe(um) {
  const { zeit, dauer } = jetzt();
  if (!dauer || !["video", "pause"].includes(z.zeigt) || z.pauseVomServer) return;
  z.ziel = Math.max(0, Math.min(dauer - 2, (z.ziel ?? zeit) + um));
  leiste(`${um > 0 ? "⏩" : "⏪"}  ${zeitText(z.ziel)} von ${zeitText(dauer)}`, 2500);
  clearTimeout(sprungUhr);
  const lauf = z.lauf;
  sprungUhr = setTimeout(() => {
    if (lauf === z.lauf) { z.player.seekTo(z.ziel, true); if (z.zeigt === "pause") abspielen(); }
    z.ziel = null;
  }, 350);
}

/* ------------------------------------------------ Bewegungspause der Eltern: Video hält an und läuft danach weiter */
function bewegungspause(rest) {
  z.pauseVomServer = rest;
  if (rest > 0) {
    try { if (z.player?.getPlayerState?.() !== PAUSE) z.player?.pauseVideo?.(); } catch (_) { /* noch nicht bereit */ }
    if (["video", "pause"].includes(z.zeigt)) {
      z.zeigt = "pause";
      karte("🤸", `Bewegungspause! Hampelmann, Strecken, Hüpfen – noch ${zeitText(rest)}`, "Danach geht es genau hier weiter.");
    }
  }
}

async function fragen() {
  if (z.zu) return;
  try {
    const s = await frage("/api/youtube/fenster");
    if (!s.offen) { fensterZu(); return; }
    const lief = z.pauseVomServer;
    if (s.pause_rest > 0) bewegungspause(s.pause_rest);
    else if (lief) { z.pauseVomServer = false; abspielen(); }
    if (s.hinweis && s.hinweis.nr > z.hinweisNr) { z.hinweisNr = s.hinweis.nr; leiste("💬 " + s.hinweis.text, 15000); }
  } catch (_) { /* Server startet vielleicht gerade neu - gleich wieder */ }
  setTimeout(fragen, FRAGE_MS);
}

/* ------------------------------------------------ Aufpassen: nie ein schwarzes Bild ohne Erklärung */
setInterval(() => {
  fokusZurueck();
  if (z.zeigt !== "video" || !z.player?.getPlayerState) return;
  const { zeit, zustand: s } = jetzt();
  if (s === SPIELT) { if (zeit) z.zuletztGut = zeit; return; }
  if (s === PAUSE) { if (Date.now() - z.seit > 1500) pauseZeigen(); return; }
  /* vor dem ersten Bild kann Werbung laufen, die der Player nicht als „spielt“ meldet: dort mehr Geduld */
  const wartet = Date.now() - z.seit;
  if (wartet > (z.lief ? ZEIT.aufgeben : ZEIT.anlaufEnde)) gescheitert(INTERNET, "netz");
  else if (wartet > (z.lief ? ZEIT.puffern : ZEIT.anlauf) && $("leiste").hidden) { z.stockt = true; leiste("🐌 Das Internet ist gerade langsam. Einen Moment …"); }
}, 1000);
setInterval(() => { if (z.zeigt === "video" && jetzt().zustand === SPIELT) melde("stand"); }, STAND_MS);

/* ------------------------------------------------ Schutz und Tasten */
function fokusZurueck() {
  if (document.activeElement?.tagName === "IFRAME") { document.activeElement.blur(); window.focus(); }
}
window.addEventListener("blur", () => setTimeout(fokusZurueck, 0));
window.addEventListener("resize", anordnen);
for (const art of ["contextmenu", "click", "auxclick", "dblclick", "mousedown", "mouseup", "pointerdown", "touchstart", "wheel", "dragstart", "dragover",
                   "drop", "selectstart", "gesturestart"]) {
  document.addEventListener(art, (ev) => { ev.preventDefault(); ev.stopPropagation(); }, { capture: true, passive: false });
}

const TASTEN = {
  Enter: "umschalten", " ": "umschalten", MediaPlayPause: "umschalten", p: "umschalten", P: "umschalten", MediaPlay: "an", MediaPause: "aus",
  MediaFastForward: "vor", MediaRewind: "rueck", ArrowRight: "naechstes", MediaTrackNext: "naechstes", ArrowLeft: "voriges",
  MediaTrackPrevious: "voriges", 0: "anfang", u: "untertitel", U: "untertitel", Subtitle: "untertitel",
  Escape: "liste", Backspace: "liste", BrowserBack: "liste", MediaStop: "liste", GoBack: "liste",
};

function taste(was, gehalten) {
  if (was === "liste") { zurListe(); return; }
  if (z.pauseVomServer) return;
  if (was === "vor" || was === "rueck") { springe(was === "vor" ? SPRUNG_S : -SPRUNG_S); return; }
  if (gehalten) return;                                       /* gehaltene Taste: nur Spulen wiederholt sich */
  if (z.zeigt === "fehler") { if (was === "umschalten" || was === "an") { spiele(z.stelle, z.nochmalAb); return; } }
  if (was === "naechstes" || was === "voriges") {
    const neu = z.stelle + (was === "naechstes" ? 1 : -1);
    if (neu >= 0 && neu < z.liste.length) { melde("stand"); spiele(neu); }
    return;
  }
  if (!z.player?.getPlayerState || !["video", "pause"].includes(z.zeigt)) return;
  if (was === "umschalten") was = z.zeigt === "pause" ? "an" : "aus";
  if (was === "an") abspielen();
  else if (was === "aus") z.player.pauseVideo();
  else if (was === "anfang") { z.player.seekTo(0, true); leiste("⏮ Von vorn", 2500); if (z.zeigt === "pause") abspielen(); }
  else if (was === "untertitel") { z.untertitel = !z.untertitel; untertitelAnwenden(); leiste(z.untertitel ? "Untertitel an" : "Untertitel aus", 2500); }
}

document.addEventListener("keydown", (ev) => {
  const kombi = ev.ctrlKey || ev.altKey || ev.metaKey;
  const was = kombi ? null : TASTEN[ev.key];
  /* Im eigenen Fenster bleibt jede Taste hier (kein neues Fenster, keine Adresszeile, keine Entwicklerwerkzeuge). Im
     Songbuch gehören Zurück und Kombinationen weiter dem Kiosk. */
  if (eigenesFenster) { ev.preventDefault(); ev.stopImmediatePropagation(); }
  if (was && z.liste.length && !z.zu && (eigenesFenster || was !== "liste")) taste(was, ev.repeat);
}, { capture: true });

/* ------------------------------------------------ Los */
async function los() {
  if (!eigenesFenster) {
    const id = new URLSearchParams(location.search).get("v") || "";
    if (!/^[A-Za-z0-9_-]{11}$/.test(id)) { karte("🙈", "Hier gibt es kein Video.", ""); return; }
    z.liste = [{ id, titel: "", eintrag: 0 }];
    spiele(0);
    return;
  }
  for (let versuch = 0; ; versuch++) {
    try {
      const s = await frage("/api/youtube/fenster?alles=1");
      if (!s.offen) { fensterZu(); return; }
      Object.assign(z, { liste: s.liste, staende: s.staende, profil: s.profil, klein: s.klein });
      spiele(s.stelle);
      setTimeout(fragen, FRAGE_MS);
      return;
    } catch (f) {
      if (z.zu) return;
      if (versuch >= 5) { fensterZu(); return; }
      await new Promise((r) => setTimeout(r, 1000));
    }
  }
}
anordnen();
los();
