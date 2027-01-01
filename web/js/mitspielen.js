/* FernsehFranzi 4.3 - Mitspielen am Handy (Spielraum).
 *
 * Das Handy scannt den QR-Code am Fernseher (…/mitspielen?r=<Schlüssel>) oder gibt den Raumcode ein, wählt Namen und
 * Tier und ist dabei. Danach fragt die Seite den Fernseh-Pi regelmäßig nach der eigenen Ansicht und zeigt sie an:
 *   warten · buzzer · wahl · malen · knoepfe · daumen · ergebnis · mikro (8.0.141, Lautstärke-Rakete über HTTPS)
 *   Lenkfeld (steuerung „neigen“): Daumen-Stick oder Neigen (nur über HTTPS)
 *   Schüttelfeld (9.1.2, steuerung „schuetteln“): Handy schütteln, sonst schnell tippen
 * v10: Gelenkt wird mit dem Daumen; wer will, stellt auf Bewegung um (Neigen, Schütteln). Dann schaltet das Antippen den Sensor ein. Geht es nicht, steht da, woran es
 * liegt und was hilft. Der Fernseher schickt Rückmeldungen (Treffer, Stoß, Sieg): Das Handy vibriert, klingt und blitzt.
 * Nichts wird gespeichert außer dem eigenen Geheimnis im sessionStorage (zum Wiederverbinden nach WLAN-Abbruch).
 * Eigenständig (keine Module von der Startseite): dieser Server liefert nur diese Seite. */

const SYMBOLE = ["🦊", "🐼", "🐸", "🦄", "🐯", "🐙", "🐧", "🦁", "🐨", "🐵", "🐲", "🐝"];
const buehne = document.getElementById("buehne");
const ichBox = document.getElementById("ich");
const meldungBox = document.getElementById("meldung");
const params = new URLSearchParams(location.search);
let sitzung = lies() || {};
let letzte = "", zustand = null, abfrage = null, malen = null, fehlschlaege = 0, wachHalter = null;
const SPIEL_BILD = { buzzer: "🔔", quiz: "🏁", malen: "🎨", raumschiff: "🚀", ton: "🎵", rakete: "🚀", klatsch: "👏", murmel: "🔵", rennen: "🏎️",
                     ball: "🏓", abwehr: "👾", guckt: "👀", floss: "🛟" };

function el(tag, attr = {}, ...kinder) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attr)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "text") e.textContent = v;
    else if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kinder.flat()) if (k !== null && k !== undefined && k !== false) e.append(k);
  return e;
}

/* 8.0.131: localStorage statt sessionStorage - Handys werfen Tabs nach der Bildschirm-Sperre gern weg; der Raum lebt höchstens 2 h */
function lies() {
  try {
    const s = JSON.parse(localStorage.getItem("ff-raum") || sessionStorage.getItem("ff-raum") || "null");
    return s && (!s.zeit || Date.now() - s.zeit < 2 * 3600 * 1000) ? s : null;
  } catch (_) { return null; }
}
function merke(s) { try { localStorage.setItem("ff-raum", JSON.stringify({ ...s, zeit: Date.now() })); } catch (_) { /* privat */ } }
function vergiss() { try { localStorage.removeItem("ff-raum"); sessionStorage.removeItem("ff-raum"); } catch (_) { /* privat */ } }

/* Verbindungs-Punkt im Kopf statt wiederholter Fehlermeldungen */
function verbindung(gut) {
  document.body.dataset.verbindung = gut ? "gut" : fehlschlaege > 4 ? "weg" : "wackelt";
}

/* Bildschirm wach halten, solange man im Raum ist (geht nur, wo der Browser es erlaubt) */
async function wachHalten(an) {
  try {
    if (an && !wachHalter && navigator.wakeLock && document.visibilityState === "visible") {
      wachHalter = await navigator.wakeLock.request("screen");
      wachHalter.addEventListener("release", () => { wachHalter = null; });
    } else if (!an && wachHalter) { await wachHalter.release(); wachHalter = null; }
  } catch (_) { wachHalter = null; }
}

function zeigeMeldung(text, fehler = false) {
  meldungBox.textContent = text;
  meldungBox.className = fehler ? "fehler" : "";
  meldungBox.hidden = false;
  clearTimeout(zeigeMeldung.t);
  zeigeMeldung.t = setTimeout(() => { meldungBox.hidden = true; }, 3500);
}

async function anfrage(pfad, daten) {
  const opt = { headers: { "X-FF-Spieler": sitzung.geheim || "" }, cache: "no-store" };
  if (daten !== undefined) Object.assign(opt, { method: "POST", body: JSON.stringify(daten) }, { headers: { ...opt.headers, "Content-Type": "application/json" } });
  const a = await fetch(pfad, opt);
  let d = {};
  try { d = await a.json(); } catch (_) { /* leer */ }
  if (!a.ok) { const f = new Error(d.fehler || "Fehler " + a.status); f.status = a.status; throw f; }
  return d;
}

/* ---------------------------------------------------------------- Beitreten */
function ichVonGestern() { try { return JSON.parse(localStorage.getItem("ff-mitspiel-ich") || "{}") || {}; } catch (_) { return {}; } }

function beitretenSeite(hinweis = "") {
  stoppeAbfrage();
  ichBox.textContent = "";
  const vorher = ichVonGestern();                                  /* 9.1.2: Name und Tier vom letzten Mal */
  let symbol = SYMBOLE.includes(vorher.symbol) ? vorher.symbol : SYMBOLE[Math.floor(Math.random() * SYMBOLE.length)];
  const schluessel = params.get("r") || sitzung.schluessel || "";
  const code = el("input", { class: "eingabe gross", maxlength: 6, placeholder: "Raumcode", autocapitalize: "characters", autocomplete: "off" });
  const name = el("input", { class: "eingabe", maxlength: 16, placeholder: "Dein Name", autocomplete: "nickname" });
  name.value = String(vorher.name || "").slice(0, 16);
  const leicht = el("input", { type: "checkbox", id: "leicht" });
  leicht.checked = vorher.leicht === true;
  const tiere = el("div", { class: "tiere" }, ...SYMBOLE.map((s) => el("button", {
    type: "button", class: "tier" + (s === symbol ? " an" : ""), text: s,
    onclick: (e) => { symbol = s; tiere.querySelectorAll(".tier").forEach((t) => t.classList.toggle("an", t === e.currentTarget)); },
  })));
  const los = el("button", { class: "knopf haupt", type: "submit", text: "Mitspielen" });
  const form = el("form", { class: "beitreten" },
    el("h1", { text: "Mitspielen 🎮" }),
    hinweis ? el("p", { class: "hinweis", text: hinweis }) : null,
    schluessel ? null : el("label", {}, el("span", { text: "Code vom Fernseher" }), code),
    el("label", {}, el("span", { text: "Name" }), name),
    el("span", { class: "klein", text: "Dein Tier" }), tiere,
    el("label", { class: "zeile" }, leicht, el("span", { text: "Ich bin noch klein – mehr Zeit beim Quiz" })),
    los);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    los.disabled = true;
    const bereit = handyBereit();                                  /* direkt im Antippen - nur dann darf der Browser fragen */
    try {
      const d = await anfrage("/api/raum/beitreten", { schluessel: schluessel || code.value.trim().toUpperCase(), name: name.value,
                                                       symbol, leicht: leicht.checked });
      sitzung = { schluessel: schluessel || code.value.trim().toUpperCase(), geheim: d.geheim };
      merke(sitzung);
      try { localStorage.setItem("ff-mitspiel-ich", JSON.stringify({ name: name.value.trim(), symbol, leicht: leicht.checked })); } catch (_) { /* privat */ }
      bereit.then(sensorMelden);
      history.replaceState(null, "", "/mitspielen");
      starteAbfrage();
    } catch (f) { zeigeMeldung(f.message, true); los.disabled = false; }
  });
  buehne.replaceChildren(form);
  if (!name.value) setTimeout(() => name.focus(), 50);
}

/* ---------------------------------------------------------------- Abfragen */
function starteAbfrage() {
  stoppeAbfrage();
  const runde = async () => {
    abfrage = null;
    try {
      const d = await anfrage("/api/raum/zustand");
      if (fehlschlaege > 4) zeigeMeldung("Wieder verbunden 👍");
      fehlschlaege = 0; verbindung(true);
      zeige(d);
      wachHalten(true);
    } catch (f) {
      if (f.status === 400) { vergiss(); sitzung = {}; wachHalten(false); return beitretenSeite(f.message); }
      fehlschlaege++; verbindung(false);
      if (fehlschlaege === 5) zeigeMeldung("Keine Verbindung zum Fernseher … ich versuche es weiter.", true);
    }
    if (abfrage === null && sitzung.geheim) abfrage = setTimeout(runde, fehlschlaege ? Math.min(5000, 700 * 2 ** Math.min(fehlschlaege, 3)) : 700);
  };
  starteAbfrage.runde = runde;
  runde();
}
function stoppeAbfrage() { clearTimeout(abfrage); abfrage = null; }

/* 8.0.131: nach der Bildschirm-Sperre sofort wieder fragen (die Uhren im Hintergrund schlafen) */
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState !== "visible" || !sitzung.geheim || !starteAbfrage.runde) return;
  clearTimeout(abfrage); abfrage = null;
  fehlschlaege = 0;
  starteAbfrage.runde();
});
window.addEventListener("online", () => { if (sitzung.geheim && starteAbfrage.runde) { clearTimeout(abfrage); abfrage = null; starteAbfrage.runde(); } });

async function aktion(daten) {
  try { zeige(await anfrage("/api/raum/aktion", daten), true); if (navigator.vibrate) navigator.vibrate(30); }
  catch (f) { zeigeMeldung(f.message, true); }
}

/* ---------------------------------------------------------------- Ansichten */
function zeige(d, sofort = false) {
  zustand = d;
  mikroLeiste(d);
  lenkfeld(d);                                                     /* 8.0.148: Neige-Steuerung */
  ichBox.textContent = `${d.ich.symbol} ${d.ich.name} · ${d.ich.punkte} ⭐`;
  document.body.dataset.spiel = d.spiel_id || (d.ansicht === "ergebnis" ? "ergebnis" : "warten");
  const schluessel = JSON.stringify([d.version, d.ansicht, d.titel, d.text, d.optionen, d.wort, d.knoepfe, d.aktiv, d.gegeben, d.platz, d.spiel_id ? "" : [sensor.stand, wahl.art, d.bewegung]]);
  if (d.ansicht === "malen" && malen && malen.wort === d.wort) { malen.rest(d.rest); return; }       /* nicht neu aufbauen, solange gemalt wird */
  if (schluessel === letzte && !sofort) { const r = buehne.querySelector(".rest"); if (r && d.rest !== undefined) r.textContent = d.ansicht === "ergebnis" ? `Gleich geht's weiter … ${d.rest} s` : `⏳ ${d.rest} s`; return; }
  letzte = schluessel;
  if (malen && d.ansicht !== "malen") { malen.stopp(); malen = null; }
  const titel = d.titel ? el("h2", {}, d.spiel_id && SPIEL_BILD[d.spiel_id] ? el("span", { class: "spiel-bild", text: SPIEL_BILD[d.spiel_id] }) : null, d.titel) : null;
  const text = d.text ? el("p", { class: "text", text: d.text }) : null;
  const rest = d.rest !== undefined ? el("div", { class: "rest", text: `⏳ ${d.rest} s` }) : null;
  const ansichten = {
    warten: () => [d.spiel_id ? null : el("div", { class: "warten-bild", text: d.ich.symbol }), titel, text,
      d.gewaehlt ? el("p", { class: "antwort-box", text: `Deine Antwort: ${d.gewaehlt}` }) : null, el("div", { class: "warten-punkte" }, el("i"), el("i"), el("i")),
      d.spiel_id ? null : sensorKarte()],
    buzzer: () => [titel, text, el("div", { class: "buzzer-box" }, el("button", { class: "buzzer", type: "button", text: "BUZZ!", onclick: () => aktion({ art: "buzz" }) }))],
    wahl: () => [titel, text, rest, el("div", { class: "optionen" }, ...(d.optionen || []).map((o, i) =>
      el("button", { class: "option o" + i, type: "button", text: o, onclick: () => aktion({ art: "wahl", index: i }) })))],
    malen: () => { malen = malFlaeche(d); return [el("h2", { text: `Male: ${d.wort}` }), malen.knoten]; },
    knoepfe: () => [titel, el("div", { class: "rest", text: d.aktiv ? `⏳ ${d.rest} s` : "" }), text,
      el("div", { class: "schalter" }, ...(d.knoepfe || []).map((k) => el("button", { class: "schalter-knopf", type: "button", text: k.text,
        disabled: !d.aktiv, onclick: () => aktion({ art: "knopf", id: k.id }) }))),
      (d.handbuch || []).length ? el("div", { class: "handbuch" }, el("h3", { text: "📖 Dein Handbuch" }),
        ...d.handbuch.map((z) => el("div", { class: "regel", text: z }))) : el("p", { class: "klein", text: "Du hast kein Handbuch – frag die anderen!" })],
    mikro: () => [titel, text, rest, el("div", { class: "mk-balken" }, el("i")),
      el("p", { class: "klein mitte-text", text: handyMikro ? "Dein Handy hört zu 🎤" : "Kein Handy-Mikro an – dann hört der Fernseher zu." })],
    lenken: () => [titel, text, rest],                             /* 8.0.148: darunter hängt das Lenkfeld */
    daumen: () => [titel, text, el("button", { class: "daumen" + (d.gegeben ? " an" : ""), type: "button", text: d.gegeben ? "👍 Danke!" : "👍",
      disabled: d.gegeben, onclick: () => aktion({ art: "daumen" }) })],
    ergebnis: () => [el("div", { class: "pokal" + (d.platz === 1 ? " gold" : ""), text: ["🏆", "🥈", "🥉"][d.platz - 1] || "🎉" }),
      el("h2", { class: "mitte-text", text: d.platz === 1 ? "Gewonnen!" : `Platz ${d.platz} – super gespielt!` }), d.text ? el("p", { class: "text mitte-text", text: d.text }) : null,
      el("ol", { class: "rangliste" }, ...(d.rangliste || []).map((r, i) => el("li", { class: r.id === d.ich.id ? "ich" : "" },
        el("span", { class: "platz", text: ["🥇", "🥈", "🥉"][i] || `${i + 1}.` }), el("span", { class: "wer", text: `${r.symbol} ${r.name}` }), el("b", { text: `${r.punkte} ⭐` })))),
      el("p", { class: "rest klein mitte-text", text: d.rest !== undefined ? `Gleich geht's weiter … ${d.rest} s` : "Am Fernseher geht es gleich weiter." })],
  };
  buehne.replaceChildren(el("section", { class: "ansicht ansicht-" + d.ansicht }, ...(ansichten[d.ansicht] || ansichten.warten)()));
  if (lenkung.an && lenkung.knoten) buehne.append(lenkung.knoten);     /* 8.0.148: Lenkfeld bleibt (Sensor, Ruhelage) */
}

/* ---------------------------------------------------------------- Bewegungssensor (9.1.2)
   Ein Sensor für alle Spiele. Beim Antippen von „Mitspielen“ (oder „Bewegung einschalten“) fragt die Seite, wo der Browser das
   verlangt (iPhone, neues Chrome). Entscheidend ist nicht die Antwort, sondern ob wirklich Werte ankommen. stand:
     ok · finger (noch nicht eingeschaltet) · gesperrt (Browser verbietet es) · fehlt (keine Werte) · unsicher (kein HTTPS) */
const sensor = { stand: "finger", grund: "", lage: 0, stoss: 0, gemeldet: "", hoert: false };
const IST_IPHONE = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);

function sensorHoeren() {                                  /* erneut anmelden: iPhones liefern erst nach der Erlaubnis */
  for (const [art, fn] of [["deviceorientation", beiLage], ["devicemotion", beiBewegung]]) {
    window.removeEventListener(art, fn);
    window.addEventListener(art, fn);
  }
}
const warte = (ms) => new Promise((f) => setTimeout(f, ms));

async function sensorErlaubnis() {
  const aus = [];
  for (const n of ["accelerometer", "gyroscope"]) {
    try { aus.push((await navigator.permissions.query({ name: n })).state); } catch (_) { /* kennt der Browser nicht */ }
  }
  return aus;
}

/** Fragt (nur mit fragen = true, direkt im Antippen aufrufen) und wartet auf echte Werte. */
async function sensorAn(fragen) {
  sensorAn.laeuft = true;
  try { await sensorPruefen(fragen); } finally { sensorAn.laeuft = false; }
}
async function sensorPruefen(fragen) {
  if (!window.isSecureContext) return sensorStand("unsicher", "kein HTTPS");
  if (typeof DeviceOrientationEvent === "undefined" && typeof DeviceMotionEvent === "undefined") return sensorStand("fehlt", "Browser kennt keinen Sensor");
  const offen = !fragen ? [] : [window.DeviceMotionEvent, window.DeviceOrientationEvent].filter((K) => typeof K?.requestPermission === "function")
    .map((K) => { try { return Promise.resolve(K.requestPermission()).catch((f) => f.name || "Fehler"); } catch (f) { return Promise.resolve(f.name || "Fehler"); } });
  sensorHoeren();
  const antworten = await Promise.all(offen);
  sensorHoeren();
  const seit = Date.now();
  for (let i = 0; i < 15 && sensor.lage < seit && sensor.stoss < seit; i++) await warte(100);
  const erlaubnis = await sensorErlaubnis(), grund = `Antwort: ${antworten.join("/") || "nicht gefragt"}, Einstellung: ${erlaubnis.join("/") || "unbekannt"}`;
  if (sensor.lage >= seit || sensor.stoss >= seit) return sensorStand("ok", grund);
  if (antworten.includes("denied") || erlaubnis.includes("denied")) return sensorStand("gesperrt", grund);
  if (!fragen || antworten.some((a) => a !== "granted")) return sensorStand("finger", grund);
  return sensorStand("fehlt", grund);
}

function sensorStand(stand, grund) {
  sensor.stand = stand; sensor.grund = grund;
  sensorMelden();
  lenkTexte();
  if (zustand && !zustand.spiel_id && zustand.ansicht === "warten") zeige(zustand);
}

function browserKurz() {                                   /* nur Name und Hauptversion, keine Geräte-Kennung */
  const u = navigator.userAgent, m = u.match(/(SamsungBrowser|Firefox|FxiOS|CriOS|EdgA|OPR|Chrome)\/(\d+)/) || u.match(/(Version)\/(\d+)/);
  return `${navigator.brave ? "Brave" : m ? (m[1] === "Version" ? "Safari" : m[1]) : "?"} ${m ? m[2] : ""} ${IST_IPHONE ? "iPhone" : /Android/.test(u) ? "Android" : "anderes Gerät"}`.replace(/\s+/g, " ");
}
async function sensorMelden() {
  const text = `${sensor.stand}|${sensor.grund}`;
  if (!sitzung.geheim || sensor.gemeldet === sitzung.geheim + text) return;
  sensor.gemeldet = sitzung.geheim + text;
  try { await anfrage("/api/raum/sensor", { stand: sensor.stand, grund: `${sensor.grund}, ${browserKurz()}` }); } catch (_) { sensor.gemeldet = ""; }
}

/** Alles auf einmal im ersten Antippen: Sensor fragen, Ton freischalten, danach Vollbild (sonst dreht Android beim Neigen das Bild). */
async function handyBereit() {
  tonFrei();
  if (mitBewegung()) await sensorAn(true);
  await vollbild();
}
/* v10: Lenken geht ab Werk mit dem Daumen. Wer Neigen und Schütteln mag, stellt um; das Handy merkt es sich. Die Eltern können Bewegung sperren. */
function gemerkt(name, werte) { try { const w = localStorage.getItem(name); return werte.includes(w) ? w : werte[0]; } catch (_) { return werte[0]; } }
const wahl = { art: gemerkt("ff-lenkart", ["finger", "bewegung"]), gefuehl: gemerkt("ff-lenkgefuehl", ["normal", "ruhig", "flink"]) };
function waehle(feld, name, wert) { wahl[feld] = wert; try { localStorage.setItem(name, wert); } catch (_) { /* privat */ } }
const bewegungErlaubt = () => zustand?.bewegung !== false;
const mitBewegung = () => wahl.art === "bewegung" && bewegungErlaubt();
async function lenkartSetzen(art) {
  waehle("art", "ff-lenkart", art);
  lenkung.ruhe = null; lenkung.x = 0; lenkung.y = 0;
  if (art === "bewegung") { tonFrei(); await sensorAn(true); await vollbild(); } else sensorStand("finger", "lenkt mit dem Finger");
  if (lenkung.an) { const an = lenkung.an; lenkungAus(); lenkungAn(an); }
}
function wahlReihe(titel, paare, jetzt, tun) {
  return el("div", { class: "lw-reihe", role: "group", "aria-label": titel }, ...paare.map(([w, text]) =>
    el("button", { class: "lw-knopf" + (w === jetzt ? " an" : ""), type: "button", "aria-pressed": String(w === jetzt), text, onclick: () => { if (w !== jetzt) tun(w); } })));
}
const lenkartReihe = () => (bewegungErlaubt() ? wahlReihe("Womit lenken?", [["finger", "👆 Finger"], ["bewegung", "📱 Bewegen"]], wahl.art, lenkartSetzen) : null);
async function vollbild() {
  if (IST_IPHONE || !document.documentElement.requestFullscreen) return;
  try {
    if (!document.fullscreenElement) await document.documentElement.requestFullscreen({ navigationUI: "hide" });
    await screen.orientation.lock("portrait");
  } catch (_) { /* dann eben ohne */ }
}

function sensorHilfe() {
  if (sensor.stand === "unsicher") return ["Der Fernseher muss dafür sichere Verbindungen (HTTPS) benutzen.", "Eltern-Seite → „HTTPS im Heimnetz“ einschalten, dann den QR-Code neu scannen."];
  if (IST_IPHONE) return ["Schließe diesen Tab ganz und scanne den QR-Code noch einmal mit der Kamera.", "Tippe auf „Mitspielen“ und dann bei der Frage nach „Bewegung und Ausrichtung“ auf „Erlauben“."];
  if (sensor.stand === "gesperrt") return ["Tippe im Browser rechts oben auf ⋮ und dann auf „Einstellungen“.", "„Website-Einstellungen“ → „Bewegungssensoren“ öffnen und einschalten.",
    "Steht diese Adresse dort unter „Blockiert“? Antippen und erlauben.", "Hierher zurück und „Nochmal versuchen“ tippen."];
  return ["Tippe auf „Nochmal versuchen“ und erlaube die Bewegungssensoren, wenn der Browser fragt.", "Du hast den Link in einer anderen App geöffnet? Öffne ihn in Chrome.",
    "Kommt weiter nichts an, hat dieses Handy vielleicht keinen Sensor. Mit dem Finger geht alles auch."];
}
function sensorKarte() {
  if (!bewegungErlaubt()) return null;
  const rahmen = (art, ...rest) => el("div", { class: "sensor-karte" + art }, el("b", { text: "Womit willst du lenken?" }), lenkartReihe(), ...rest);
  if (!mitBewegung()) return rahmen("", el("p", { class: "klein", text: "Mit dem Daumen lenkst du am genauesten." }));
  if (sensor.stand === "ok") return rahmen(" gut", el("p", { class: "klein", text: "Dein Handy ist bereit: Neigen und Schütteln geht!" }));
  const knopf = el("button", { class: "knopf haupt", type: "button", text: sensor.stand === "finger" ? "📱 Bewegung einschalten" : "🔄 Nochmal versuchen",
    onclick: async (e) => { e.currentTarget.disabled = true; const k = e.currentTarget; await handyBereit(); k.disabled = false; } });
  const titel = { finger: "Neigen und Schütteln ist noch aus.", gesperrt: "Dein Browser sperrt den Bewegungssensor.", fehlt: "Vom Bewegungssensor kommt nichts an.",
                  unsicher: "Neigen geht nur über eine sichere Verbindung." }[sensor.stand];
  return rahmen("", el("p", { text: titel }), sensor.stand === "unsicher" ? null : knopf,
    sensor.stand === "finger" ? null : el("details", {}, el("summary", { text: "So klappt es" }), el("ol", {}, ...sensorHilfe().map((z) => el("li", { text: z })))),
    el("p", { class: "klein", text: "Bis dahin lenkst du mit dem Finger." }));
}

/* ---------------------------------------------------------------- Rückmeldung (9.1.2): spüren, hören, sehen
   iPhones können im Browser nicht vibrieren - dort bleiben Ton und Farbblitz. Bei „steh“ (Franzi guckt!) wird nie vibriert:
   Das eigene Brummen würde sonst als Schütteln zählen; nach jedem Brummen zählt die Bewegung kurz nicht. */
const SPUER = { start: [[60, 60, 60], [[523, 0], [784, 0.12]], "#3bd16f"], gut: [[35], [[880, 0]], "#ffd34d"], schlecht: [[200, 60, 200], [[220, 0], [165, 0.14]], "#ff5a4e"],
                stoss: [[90], [[140, 0]], "#ff9a3c"], steh: [[], [[330, 0]], "#ff5a4e"], lauf: [[30], [[660, 0]], "#3bd16f"],
                sieg: [[60, 50, 60, 50, 250], [[523, 0], [659, 0.1], [784, 0.2], [1047, 0.32]], "#ffd34d"] };
let klang = null, brummtBis = 0;
const blitz = el("div", { id: "blitz" });
document.body.append(blitz);
function tonFrei() { try { klang = klang || new AudioContext(); klang.resume?.().catch(() => {}); } catch (_) { klang = null; } }
function spuere(art) {
  const s = SPUER[art];
  if (!s) return;
  if (s[0].length && navigator.vibrate) { navigator.vibrate(s[0]); brummtBis = Date.now() + s[0].reduce((a, b) => a + b, 0) + 150; }
  if (klang?.state === "running") for (const [hz, wann] of s[1]) {
    const o = klang.createOscillator(), g = klang.createGain(), t0 = klang.currentTime + wann;
    o.type = "triangle"; o.frequency.value = hz;
    g.gain.setValueAtTime(0.0001, t0); g.gain.exponentialRampToValueAtTime(0.25, t0 + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.16);
    o.connect(g).connect(klang.destination); o.start(t0); o.stop(t0 + 0.18);
  }
  blitz.style.setProperty("--blitz", s[2]);
  blitz.classList.remove("an"); blitz.getBoundingClientRect(); blitz.classList.add("an");
  if (art === "steh" || art === "lauf") lenkung.knoten?.setAttribute("data-blick", art);
}

/* ---------------------------------------------------------------- Lenken: Daumen-Stick oder neigen, tippen oder schütteln
   „neigen“ schickt x/y (je -1..1), „schuetteln“ schickt x = Kraft (0..1). v10: Der Stick entsteht dort, wo der Daumen aufsetzt. Nah an seiner
   Mitte lenkt er ganz fein, am Rand voll; zieht man weiter, kommt er mit, damit die Gegenrichtung sofort greift. Beim Neigen sorgt ein
   gleitender Mittelwert für Ruhe. Gesendet wird nur bei Änderung, sonst alle 300 ms als Lebenszeichen - mit der Antwort kommt die letzte
   Rückmeldung des Fernsehers zurück. */
const GEFUEHL = { ruhig: { kurve: 1.9, voll: 0.75, grad: 34 }, normal: { kurve: 1.6, voll: 1, grad: 26 }, flink: { kurve: 1.15, voll: 1, grad: 18 } };
const TOTZONE = 0.07, STICK_WEG = 74, GLATT = 0.35, SENDE_MS = 60, STILL_MS = 300;
const lenkung = { an: "", knoten: null, punkt: null, info: null, ruhe: null, roh: [0, 0], glatt: null, x: 0, y: 0, kraft: 0, kraftZeit: 0,
                  finger: null, mitte: [0, 0], gesendet: [9, 9], zuletzt: 0, unterwegs: false, uhr: 0, signal: null };

function lenkfeld(d) {
  const soll = ["neigen", "schuetteln"].includes(d.steuerung) ? d.steuerung : "";
  if (lenkung.an && lenkung.an !== soll) lenkungAus();
  if (lenkung.an && lenkung.erlaubt !== bewegungErlaubt()) lenkungAus();      /* die Eltern haben gerade umgestellt */
  if (soll && !lenkung.an) lenkungAn(soll);
  if (soll && lenkung.knoten && !lenkung.knoten.isConnected) buehne.append(lenkung.knoten);
}

/** Ausschlag (Länge 1 = ganz außen) -> Lenkwert: kleine Ruhezone, dann weich ansteigend. Die Richtung bleibt genau. */
function lenkwert(dx, dy) {
  const g = GEFUEHL[wahl.gefuehl], l = Math.hypot(dx, dy), m = Math.min(1, l);
  if (m < TOTZONE) return [0, 0];
  const k = (((m - TOTZONE) / (1 - TOTZONE)) ** g.kurve) * g.voll / l;
  return [dx * k, dy * k];
}

function lageLesen(e) {                                   /* Bildschirm gedreht? Dann tauschen Vor/Zurück und Links/Rechts */
  const w = ((screen.orientation && screen.orientation.angle) ?? window.orientation ?? 0) % 360;
  const b = e.beta || 0, g = e.gamma || 0;
  if (w === 90) return [b, -g];
  if (w === 270 || w === -90) return [-b, g];
  return [g, b];
}

function wiederDa() { if (["finger", "fehlt", "gesperrt"].includes(sensor.stand) && !sensorAn.laeuft) sensorStand("ok", "Werte kommen an"); }

function beiLage(e) {
  if (e.beta === null && e.gamma === null) return;
  sensor.lage = Date.now();
  wiederDa();
  lenkung.roh = lageLesen(e);
  if (lenkung.an !== "neigen" || !mitBewegung()) return;
  lenkung.glatt = lenkung.glatt ? lenkung.glatt.map((v, n) => v + (lenkung.roh[n] - v) * GLATT) : lenkung.roh.slice();
  if (!lenkung.ruhe) lenkung.ruhe = lenkung.glatt.slice();
  if (lenkung.finger !== null) return;
  const grad = GEFUEHL[wahl.gefuehl].grad;
  [lenkung.x, lenkung.y] = lenkwert((lenkung.glatt[0] - lenkung.ruhe[0]) / grad, (lenkung.glatt[1] - lenkung.ruhe[1]) / grad);
  punktZeigen((lenkung.glatt[0] - lenkung.ruhe[0]) / grad, (lenkung.glatt[1] - lenkung.ruhe[1]) / grad);
}

let schwere = null;                                       /* langsamer Mittelwert, falls das Handy nur Werte mit Erdanziehung hat */
function beiBewegung(e) {
  let a = e.acceleration;
  if (!a || a.x === null) {
    const g = e.accelerationIncludingGravity;
    if (!g || g.x === null) return;
    schwere = schwere ? [0.9 * schwere[0] + 0.1 * g.x, 0.9 * schwere[1] + 0.1 * g.y, 0.9 * schwere[2] + 0.1 * g.z] : [g.x, g.y, g.z];
    a = { x: g.x - schwere[0], y: g.y - schwere[1], z: g.z - schwere[2] };
  }
  sensor.stoss = Date.now();
  wiederDa();
  if (lenkung.an !== "schuetteln" || !mitBewegung() || Date.now() < brummtBis) return;
  kraftDazu(Math.max(0, Math.min(1, (Math.hypot(a.x, a.y, a.z) - 1.5) / 12)));
}

/** Kraft fällt in etwa einer Viertelsekunde ab - Schütteln ist eine Folge von Stößen, kein Dauerwert. */
function kraftJetzt() { return lenkung.kraft * Math.exp(-(Date.now() - lenkung.kraftZeit) / 250); }
function kraftDazu(k) { const jetzt = kraftJetzt(); lenkung.kraft = Math.max(jetzt, k); lenkung.kraftZeit = Date.now(); }

function infoZeigen(text) { if (lenkung.info) lenkung.info.textContent = text; }
const bewegt = () => mitBewegung() && sensor.stand === "ok";
function lenkTexte() {
  if (!lenkung.an) return;
  infoZeigen(lenkung.an === "neigen" ? (bewegt() ? "Neige dein Handy zum Lenken 📱" : "Daumen auflegen und schieben 👆")
    : bewegt() ? "Schütteln = rennen. Augen auf = ganz still halten!" : "Tipp ganz schnell auf den Knopf, um zu rennen 👆");
  const an = lenkung.knoten?.querySelector(".ng-an"), mitte = lenkung.knoten?.querySelector(".ng-mitte");
  if (an) an.hidden = !mitBewegung() || sensor.stand === "ok" || sensor.stand === "unsicher";
  if (mitte) mitte.hidden = !bewegt();
}

function punktZeigen(dx, dy) {                            /* Knauf im Stick, höchstens bis zum Rand */
  if (!lenkung.punkt) return;
  const l = Math.max(1, Math.hypot(dx, dy));
  lenkung.punkt.style.transform = `translate(${(dx / l * STICK_WEG).toFixed(1)}px, ${(dy / l * STICK_WEG).toFixed(1)}px)`;
}
function stickHin(x, y) {
  lenkung.mitte = [x, y];
  lenkung.stick.style.transform = x === null ? "" : `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
}
function stickZieh(ev) {
  const r = lenkung.feld.getBoundingClientRect(), px = ev.clientX - r.left - r.width / 2, py = ev.clientY - r.top - r.height / 2;
  if (ev.type === "pointerdown") stickHin(px, py);
  let dx = px - lenkung.mitte[0], dy = py - lenkung.mitte[1];
  const weit = Math.hypot(dx, dy);
  if (weit > STICK_WEG) {
    const zu = (weit - STICK_WEG) / weit;
    stickHin(lenkung.mitte[0] + dx * zu, lenkung.mitte[1] + dy * zu);
    dx = px - lenkung.mitte[0]; dy = py - lenkung.mitte[1];
  }
  dx /= STICK_WEG; dy /= STICK_WEG;
  [lenkung.x, lenkung.y] = lenkwert(dx, dy);
  punktZeigen(dx, dy);
}
function stickLos() {
  lenkung.finger = null; lenkung.x = 0; lenkung.y = 0;
  lenkung.feld.classList.remove("greift");
  stickHin(null, null); punktZeigen(0, 0);
  neigungSenden();                                        /* Loslassen kommt sofort an */
}

function lenkungAn(art) {
  lenkung.an = art; lenkung.erlaubt = bewegungErlaubt();
  lenkung.info = el("p", { class: "klein mitte-text ng-info", "aria-live": "polite" });
  const an = el("button", { class: "knopf ng-an", type: "button", text: "📱 Bewegung einschalten", onclick: () => handyBereit() });
  const gefuehl = wahlReihe("Wie schnell lenken?", [["ruhig", "🐢 Ruhig"], ["normal", "🐕 Normal"], ["flink", "🐆 Flink"]], wahl.gefuehl,
    (w) => { waehle("gefuehl", "ff-lenkgefuehl", w); lenkungAus(); lenkungAn("neigen"); });
  if (art === "neigen") {
    lenkung.punkt = el("i", { class: "ng-punkt" });
    lenkung.stick = el("div", { class: "ng-stick" }, lenkung.punkt);
    lenkung.feld = el("div", { class: "ng-feld" }, lenkung.stick);
    lenkung.feld.addEventListener("pointerdown", (ev) => {
      if (lenkung.finger !== null) return;                                     /* der zweite Finger stört den ersten nicht */
      ev.preventDefault();
      lenkung.finger = ev.pointerId; lenkung.feld.classList.add("greift");
      try { lenkung.feld.setPointerCapture(ev.pointerId); } catch (_) { /* künstliches Ereignis */ }
      stickZieh(ev);
    });
    lenkung.feld.addEventListener("pointermove", (ev) => { if (ev.pointerId === lenkung.finger) stickZieh(ev); });
    for (const ende of ["pointerup", "pointercancel", "lostpointercapture"]) lenkung.feld.addEventListener(ende, (ev) => { if (ev.pointerId === lenkung.finger) stickLos(); });
    lenkung.knoten = el("div", { class: "ng-box" }, lenkung.feld, lenkung.info, el("div", { class: "ng-knoepfe" }, an,
      el("button", { class: "knopf leise ng-mitte", type: "button", text: "🎯 Mitte setzen", onclick: () => { lenkung.ruhe = lenkung.glatt?.slice() || null; lenkung.x = 0; lenkung.y = 0; punktZeigen(0, 0); } })),
      el("details", { class: "ng-mehr" }, el("summary", { text: "⚙️ Lenkung einstellen" }), lenkartReihe(), gefuehl));
  } else {
    lenkung.feld = el("button", { class: "sch-feld", type: "button" }, el("i", { class: "sch-kraft" }), el("span", { class: "sch-bild" }));
    lenkung.feld.addEventListener("pointerdown", (ev) => { ev.preventDefault(); if (!bewegt()) kraftDazu(Math.min(1, kraftJetzt() + 0.4)); });
    lenkung.knoten = el("div", { class: "ng-box", "data-blick": "lauf" }, lenkung.feld, lenkung.info, el("div", { class: "ng-knoepfe" }, an),
      bewegungErlaubt() ? el("details", { class: "ng-mehr" }, el("summary", { text: "⚙️ Steuerung einstellen" }), lenkartReihe()) : null);
  }
  buehne.append(lenkung.knoten);
  lenkTexte();
  lenkung.uhr = setInterval(neigungSenden, SENDE_MS);
}

function lenkungAus() {
  clearInterval(lenkung.uhr);
  lenkung.knoten?.remove();
  Object.assign(lenkung, { an: "", knoten: null, punkt: null, feld: null, stick: null, info: null, ruhe: null, glatt: null, x: 0, y: 0, kraft: 0, finger: null, gesendet: [9, 9] });
}

async function neigungSenden() {
  if (lenkung.an === "schuetteln") {
    lenkung.x = kraftJetzt(); lenkung.y = 0;
    const balken = lenkung.knoten?.querySelector(".sch-kraft");
    if (balken) balken.style.transform = `scale(${(0.35 + lenkung.x * 0.65).toFixed(2)})`;
  }
  if (!lenkung.an || lenkung.unterwegs || document.visibilityState !== "visible") return;
  const jetzt = Date.now();
  const anders = Math.abs(lenkung.x - lenkung.gesendet[0]) > 0.02 || Math.abs(lenkung.y - lenkung.gesendet[1]) > 0.02;
  if (!anders && jetzt - lenkung.zuletzt < STILL_MS) return;
  lenkung.unterwegs = true;
  const wert = [Math.round(lenkung.x * 1000) / 1000, Math.round(lenkung.y * 1000) / 1000];
  try {
    const d = await anfrage("/api/raum/neigung", { x: wert[0], y: wert[1] });
    lenkung.gesendet = wert; lenkung.zuletzt = jetzt;
    const nr = d.signal ? d.signal[0] : 0;
    if (lenkung.signal !== null && nr > lenkung.signal) spuere(d.signal[1]);
    lenkung.signal = nr;
  } catch (_) { /* nächster Versuch im nächsten Takt; die Abfrage zeigt Verbindungsprobleme an */ }
  lenkung.unterwegs = false;
}

/* ---------------------------------------------------------------- Handy-Mikro (8.0.141)
   Nur über HTTPS geben Browser das Mikrofon frei. Bei der Lautstärke-Rakete kann jeder einmal „Handy-Mikro an“ tippen
   (das Tippen ist für iPhones nötig); ist man dran, meldet das Handy „mikro_an“ und misst selbst - wie der Fernseher:
   Höhe wächst mit dem Pegel, 20 Messungen je Sekunde. Es wird nichts aufgenommen oder gesendet außer der Höhe. */
let handyMikro = null, mikroGemeldet = false, mikroMisst = false;
const mikroBox = el("div", { class: "mk-leiste", hidden: true });
document.body.append(mikroBox);

function pegel(puffer) {
  let summe = 0;
  for (const wert of puffer) summe += wert * wert;
  return Math.max(0, Math.min(1, (Math.sqrt(summe / puffer.length) - 0.02) * 4));
}
async function mikroAuf() {
  if (handyMikro) return handyMikro;
  try {
    const strom = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
    const ac = new AudioContext(), analyse = ac.createAnalyser();
    analyse.fftSize = 2048;
    ac.createMediaStreamSource(strom).connect(analyse);
    if (ac.state === "suspended") await ac.resume().catch(() => {});
    handyMikro = { strom, ac, analyse, puffer: new Float32Array(analyse.fftSize) };
  } catch (f) { zeigeMeldung("Mikrofon nicht erlaubt – dann hört der Fernseher zu.", true); handyMikro = null; }
  return handyMikro;
}
function mikroZu() {
  if (!handyMikro) return;
  handyMikro.strom.getTracks().forEach((t) => t.stop());
  handyMikro.ac.close().catch(() => {});
  handyMikro = null;
}
function mikroLeiste(d) {
  const moeglich = d.spiel_id === "rakete" && window.isSecureContext && Boolean(navigator.mediaDevices?.getUserMedia);
  if (!moeglich) { mikroZu(); mikroBox.hidden = true; return; }
  mikroBox.hidden = false;
  if (!mikroBox.firstChild || mikroBox.dataset.an !== String(Boolean(handyMikro))) {
    mikroBox.dataset.an = String(Boolean(handyMikro));
    mikroBox.replaceChildren(handyMikro ? el("span", { text: "🎤 Handy-Mikro ist an" })
      : el("button", { class: "knopf", type: "button", text: "🎤 Handy-Mikro an", onclick: async () => { await mikroAuf(); mikroLeiste(zustand); } }));
  }
  if (d.ansicht !== "mikro") { mikroGemeldet = false; return; }
  if (!handyMikro) return;
  if (!mikroGemeldet) { mikroGemeldet = true; anfrage("/api/raum/aktion", { art: "mikro_an" }).catch(() => { mikroGemeldet = false; }); }
  if (d.phase === "messen" && !mikroMisst) mikroMessen(d.messen_s || 5);
}
async function mikroMessen(sekunden) {
  mikroMisst = true;
  let hoehe = 0;
  const ende = Date.now() + sekunden * 1000, schritt = 1000 / (sekunden * 20);
  try {
    while (handyMikro && Date.now() < ende) {
      handyMikro.analyse.getFloatTimeDomainData(handyMikro.puffer);
      hoehe = Math.min(1000, hoehe + pegel(handyMikro.puffer) * schritt);
      const balken = buehne.querySelector(".mk-balken i");
      if (balken) balken.style.height = `${hoehe / 10}%`;
      await new Promise((f) => setTimeout(f, 50));
    }
    if (handyMikro) await aktion({ art: "ergebnis", hoehe: Math.round(hoehe) });
  } finally { mikroMisst = false; }
}

/* Malen: Finger zeichnet, Striche gehen gesammelt alle 250 ms zum Fernseher (Koordinaten 0 bis 1000) */
function malFlaeche(d) {
  const flaeche = el("canvas", { class: "malflaeche" });
  let farbe = d.farben?.[0] || "#111111", dicke = 8, offen = [], aktuell = null, sendet = false;
  const restBox = el("div", { class: "rest", text: `⏳ ${d.rest} s` });
  const farben = el("div", { class: "farben" }, ...(d.farben || []).map((f) => el("button", {
    type: "button", class: "farbe" + (f === farbe ? " an" : ""), style: `background:${f}`, "aria-label": "Farbe",
    onclick: (e) => { farbe = f; farben.querySelectorAll(".farbe").forEach((x) => x.classList.toggle("an", x === e.currentTarget)); },
  })), el("button", { type: "button", class: "farbe dick", text: "◯", onclick: () => { dicke = dicke === 8 ? 18 : 8; } }),
     el("button", { type: "button", class: "farbe loeschen", text: "🗑", onclick: () => { g.clearRect(0, 0, flaeche.width, flaeche.height); aktion({ art: "loeschen" }); } }));
  const knoten = el("div", { class: "malen-box" }, restBox, flaeche, farben);
  let g;
  requestAnimationFrame(() => {
    const breite = flaeche.clientWidth, dpr = devicePixelRatio || 1;
    flaeche.width = breite * dpr; flaeche.height = breite * 0.75 * dpr; flaeche.style.height = breite * 0.75 + "px";
    g = flaeche.getContext("2d"); g.scale(dpr, dpr); g.lineCap = "round"; g.lineJoin = "round";
  });
  const punkt = (e) => { const r = flaeche.getBoundingClientRect(); return [Math.round((e.clientX - r.left) / r.width * 1000), Math.round((e.clientY - r.top) / r.height * 1000)]; };
  const male = (a, b) => { const r = flaeche.getBoundingClientRect(); g.strokeStyle = farbe; g.lineWidth = dicke * r.width / 500;
    g.beginPath(); g.moveTo(a[0] / 1000 * r.width, a[1] / 1000 * r.height); g.lineTo(b[0] / 1000 * r.width, b[1] / 1000 * r.height); g.stroke(); };
  flaeche.addEventListener("pointerdown", (e) => { e.preventDefault(); flaeche.setPointerCapture(e.pointerId); const p = punkt(e); aktuell = { p: [...p, ...p], f: farbe, d: dicke, neu: true }; offen.push(aktuell); male(p, p); });
  flaeche.addEventListener("pointermove", (e) => { if (!aktuell) return; const p = punkt(e); const n = aktuell.p.length; male([aktuell.p[n - 2], aktuell.p[n - 1]], p); aktuell.p.push(...p);
    if (aktuell.p.length > 300) { const weiter = { p: aktuell.p.slice(-2), f: farbe, d: dicke }; aktuell = weiter; offen.push(weiter); } });
  const ende = () => { aktuell = null; };
  flaeche.addEventListener("pointerup", ende); flaeche.addEventListener("pointercancel", ende);
  const takt = setInterval(async () => {
    if (sendet || !offen.length) return;
    const pakete = offen.filter((s) => s !== aktuell || s.p.length > 2);
    if (!pakete.length) return;
    const raus = pakete.map((s) => ({ ...s, p: s.p.slice() }));
    pakete.forEach((s) => { if (s === aktuell) { aktuell = { p: s.p.slice(-2), f: s.f, d: s.d }; offen.push(aktuell); } });
    offen = offen.filter((s) => !pakete.includes(s));
    sendet = true;
    try { await anfrage("/api/raum/aktion", { art: "striche", striche: raus }); } catch (_) { offen.unshift(...raus); }
    sendet = false;
  }, 250);
  return { knoten, wort: d.wort, stopp: () => clearInterval(takt), rest: (s) => { restBox.textContent = `⏳ ${s} s`; } };
}

/* ---------------------------------------------------------------- Los */
if (sitzung.geheim && (!params.get("r") || params.get("r") === sitzung.schluessel)) { starteAbfrage(); if (wahl.art === "bewegung") sensorAn(false); }   /* neu geladen: ohne Frage probieren */
else beitretenSeite();
