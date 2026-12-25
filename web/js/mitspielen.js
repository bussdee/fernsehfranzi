/* FernsehFranzi 4.3 - Mitspielen am Handy (Spielraum).
 *
 * Das Handy scannt den QR-Code am Fernseher (…/mitspielen?r=<Schlüssel>) oder gibt den Raumcode ein, wählt Namen und
 * Tier und ist dabei. Danach fragt die Seite den Fernseh-Pi regelmäßig nach der eigenen Ansicht und zeigt sie an:
 *   warten · buzzer · wahl · malen · knoepfe · daumen · ergebnis · mikro (8.0.141, Lautstärke-Rakete über HTTPS)
 *   Lenkfeld (8.0.148, steuerung „neigen“): Neigen über HTTPS, sonst Finger aufs Feld
 * Nichts wird gespeichert außer dem eigenen Geheimnis im sessionStorage (zum Wiederverbinden nach WLAN-Abbruch).
 * Eigenständig (keine Module von der Startseite): dieser Server liefert nur diese Seite. */

const SYMBOLE = ["🦊", "🐼", "🐸", "🦄", "🐯", "🐙", "🐧", "🦁", "🐨", "🐵", "🐲", "🐝"];
const buehne = document.getElementById("buehne");
const ichBox = document.getElementById("ich");
const meldungBox = document.getElementById("meldung");
const params = new URLSearchParams(location.search);
let sitzung = lies() || {};
let letzte = "", zustand = null, abfrage = null, malen = null, fehlschlaege = 0, wachHalter = null;
const SPIEL_BILD = { buzzer: "🔔", quiz: "🏁", malen: "🎨", raumschiff: "🚀", ton: "🎵", rakete: "🚀", klatsch: "👏", murmel: "🔵", rennen: "🏎️" };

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
function beitretenSeite(hinweis = "") {
  stoppeAbfrage();
  ichBox.textContent = "";
  let symbol = SYMBOLE[Math.floor(Math.random() * SYMBOLE.length)];
  const schluessel = params.get("r") || sitzung.schluessel || "";
  const code = el("input", { class: "eingabe gross", maxlength: 6, placeholder: "Raumcode", autocapitalize: "characters", autocomplete: "off" });
  const name = el("input", { class: "eingabe", maxlength: 16, placeholder: "Dein Name", autocomplete: "nickname" });
  const leicht = el("input", { type: "checkbox", id: "leicht" });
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
    try {
      const d = await anfrage("/api/raum/beitreten", { schluessel: schluessel || code.value.trim().toUpperCase(), name: name.value,
                                                       symbol, leicht: leicht.checked });
      sitzung = { schluessel: schluessel || code.value.trim().toUpperCase(), geheim: d.geheim };
      merke(sitzung);
      history.replaceState(null, "", "/mitspielen");
      starteAbfrage();
    } catch (f) { zeigeMeldung(f.message, true); los.disabled = false; }
  });
  buehne.replaceChildren(form);
  setTimeout(() => name.focus(), 50);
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
  const schluessel = JSON.stringify([d.version, d.ansicht, d.titel, d.text, d.optionen, d.wort, d.knoepfe, d.aktiv, d.gegeben, d.platz]);
  if (d.ansicht === "malen" && malen && malen.wort === d.wort) { malen.rest(d.rest); return; }       /* nicht neu aufbauen, solange gemalt wird */
  if (schluessel === letzte && !sofort) { const r = buehne.querySelector(".rest"); if (r && d.rest !== undefined) r.textContent = d.ansicht === "ergebnis" ? `Gleich geht's weiter … ${d.rest} s` : `⏳ ${d.rest} s`; return; }
  letzte = schluessel;
  if (malen && d.ansicht !== "malen") { malen.stopp(); malen = null; }
  const titel = d.titel ? el("h2", {}, d.spiel_id && SPIEL_BILD[d.spiel_id] ? el("span", { class: "spiel-bild", text: SPIEL_BILD[d.spiel_id] }) : null, d.titel) : null;
  const text = d.text ? el("p", { class: "text", text: d.text }) : null;
  const rest = d.rest !== undefined ? el("div", { class: "rest", text: `⏳ ${d.rest} s` }) : null;
  const ansichten = {
    warten: () => [d.spiel_id ? null : el("div", { class: "warten-bild", text: d.ich.symbol }), titel, text,
      d.gewaehlt ? el("p", { class: "antwort-box", text: `Deine Antwort: ${d.gewaehlt}` }) : null, el("div", { class: "warten-punkte" }, el("i"), el("i"), el("i"))],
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

/* ---------------------------------------------------------------- Neige-Steuerung (8.0.148)
   Spiele mit steuerung „neigen“ (Murmel-Labyrinth, RC-Wettrennen): unten erscheint ein Lenkfeld. Über HTTPS lenkt man durch
   Neigen des Handys (iPhones fragen einmal nach Erlaubnis), sonst - oder ohne Sensor - mit dem Finger auf dem Feld.
   „Mitte setzen“ merkt sich die gerade gehaltene Lage als Ruhelage. Geschickt werden nur x/y (je -1..1), höchstens etwa
   12-mal je Sekunde und nur bei Änderung (sonst einmal je Sekunde als Lebenszeichen). */
const NEIGE_GRAD = 25, TOTZONE = 0.06, SENDE_MS = 80;
const lenkung = { an: false, knoten: null, punkt: null, info: null, sensor: false, ruhe: null, roh: [0, 0], x: 0, y: 0,
                  finger: false, gesendet: [9, 9], zuletzt: 0, unterwegs: false, uhr: 0, sensorZeit: 0 };

function lenkfeld(d) {
  const soll = d.steuerung === "neigen";
  if (soll && !lenkung.an) lenkungAn();
  else if (!soll && lenkung.an) lenkungAus();
  if (soll && lenkung.knoten && !lenkung.knoten.isConnected) buehne.append(lenkung.knoten);
}

const kappe = (v) => Math.max(-1, Math.min(1, Math.abs(v) < TOTZONE ? 0 : v));

function lageLesen(e) {                                   /* Bildschirm gedreht? Dann tauschen Vor/Zurück und Links/Rechts */
  const w = ((screen.orientation && screen.orientation.angle) ?? window.orientation ?? 0) % 360;
  const b = e.beta || 0, g = e.gamma || 0;
  if (w === 90) return [b, -g];
  if (w === 270 || w === -90) return [-b, g];
  return [g, b];
}

function beiLage(e) {
  if (e.beta === null && e.gamma === null) return;
  lenkung.sensorZeit = Date.now();
  lenkung.roh = lageLesen(e);
  if (!lenkung.ruhe) lenkung.ruhe = lenkung.roh.slice();
  if (lenkung.finger) return;
  lenkung.x = kappe((lenkung.roh[0] - lenkung.ruhe[0]) / NEIGE_GRAD);
  lenkung.y = kappe((lenkung.roh[1] - lenkung.ruhe[1]) / NEIGE_GRAD);
  punktZeigen();
}

async function sensorAn() {
  try {
    if (typeof DeviceOrientationEvent !== "undefined" && typeof DeviceOrientationEvent.requestPermission === "function") {
      if (await DeviceOrientationEvent.requestPermission() !== "granted") throw new Error("nein");
    }
    window.addEventListener("deviceorientation", beiLage);
    lenkung.sensor = true; lenkung.ruhe = null;
    infoZeigen("Neige dein Handy zum Lenken 📱");
    setTimeout(() => { if (lenkung.an && Date.now() - lenkung.sensorZeit > 1500) { infoZeigen("Kein Neige-Sensor gefunden – lenk mit dem Finger auf dem Feld 👆"); } }, 2000);
  } catch (_) {
    infoZeigen("Neigen ist nicht erlaubt – lenk mit dem Finger auf dem Feld 👆");
  }
}

function infoZeigen(text) { if (lenkung.info) lenkung.info.textContent = text; }

function punktZeigen() {
  if (lenkung.punkt) lenkung.punkt.style.transform = `translate(${lenkung.x * 42}%, ${lenkung.y * 42}%)`;
}

function fingerWert(ev) {
  const r = lenkung.feld.getBoundingClientRect();
  lenkung.x = kappe(((ev.clientX - r.left) / r.width - 0.5) * 2.4);
  lenkung.y = kappe(((ev.clientY - r.top) / r.height - 0.5) * 2.4);
  punktZeigen();
}

function lenkungAn() {
  lenkung.an = true;
  const neigenGeht = window.isSecureContext && typeof DeviceOrientationEvent !== "undefined";
  lenkung.punkt = el("i", { class: "ng-punkt" });
  lenkung.feld = el("div", { class: "ng-feld" }, el("b", { class: "ng-kreuz" }), lenkung.punkt);
  lenkung.info = el("p", { class: "klein mitte-text ng-info", text: neigenGeht ? "Tipp auf „Neigen an“ – oder lenk mit dem Finger 👆"
    : "Lenk mit dem Finger auf dem Feld 👆 (Neigen geht nur, wenn die Eltern HTTPS eingeschaltet haben)" });
  lenkung.feld.addEventListener("pointerdown", (ev) => { lenkung.finger = true; lenkung.feld.setPointerCapture(ev.pointerId); fingerWert(ev); });
  lenkung.feld.addEventListener("pointermove", (ev) => { if (lenkung.finger) fingerWert(ev); });
  const los = () => { lenkung.finger = false; if (!lenkung.sensor) { lenkung.x = 0; lenkung.y = 0; punktZeigen(); } };
  lenkung.feld.addEventListener("pointerup", los);
  lenkung.feld.addEventListener("pointercancel", los);
  lenkung.knoten = el("div", { class: "ng-box" }, lenkung.feld, lenkung.info,
    el("div", { class: "ng-knoepfe" },
      neigenGeht ? el("button", { class: "knopf", type: "button", text: "📱 Neigen an", onclick: (ev) => { ev.currentTarget.hidden = true; sensorAn(); } }) : null,
      el("button", { class: "knopf leise", type: "button", text: "🎯 Mitte setzen", onclick: () => { lenkung.ruhe = lenkung.roh.slice(); lenkung.x = 0; lenkung.y = 0; punktZeigen(); } })));
  buehne.append(lenkung.knoten);
  lenkung.uhr = setInterval(neigungSenden, SENDE_MS);
}

function lenkungAus() {
  clearInterval(lenkung.uhr);
  window.removeEventListener("deviceorientation", beiLage);
  lenkung.knoten?.remove();
  Object.assign(lenkung, { an: false, knoten: null, punkt: null, feld: null, info: null, sensor: false, ruhe: null, x: 0, y: 0, finger: false, gesendet: [9, 9] });
}

async function neigungSenden() {
  if (lenkung.unterwegs || document.visibilityState !== "visible") return;
  const jetzt = Date.now();
  const anders = Math.abs(lenkung.x - lenkung.gesendet[0]) > 0.02 || Math.abs(lenkung.y - lenkung.gesendet[1]) > 0.02;
  if (!anders && jetzt - lenkung.zuletzt < 1000) return;
  lenkung.unterwegs = true;
  const wert = [Math.round(lenkung.x * 1000) / 1000, Math.round(lenkung.y * 1000) / 1000];
  try { await anfrage("/api/raum/neigung", { x: wert[0], y: wert[1] }); lenkung.gesendet = wert; lenkung.zuletzt = jetzt; }
  catch (_) { /* nächster Versuch im nächsten Takt; die Abfrage zeigt Verbindungsprobleme an */ }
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
if (sitzung.geheim && !params.get("r")) starteAbfrage();
else if (sitzung.geheim && params.get("r") === sitzung.schluessel) starteAbfrage();
else beitretenSeite();
