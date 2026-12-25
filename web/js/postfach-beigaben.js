/* FernsehFranzi 9 (P18) - Beigaben im Postfach: Sprachnachricht, Sticker, Foto, Reaktion, Bilder aussuchen, Bild/Ton/Video groß ansehen. */
import { el, anfrageKopf } from "./gemeinsam.js";
import { waehlbar, knopf } from "./bausteine.js";
import { ton } from "./spiele/kern.js";
import { fenster, zKnopf, dauer } from "./postfach-teile.js";

/* 8.0.57: Sticker = 3D-Bilder, die es schon als Icon gibt (web/icons) */
const STICKER = ["1f44d", "1f604", "1f973", "1f622", "2b50", "1f389", "1f48c", "1f43e", "1f680", "1f3c6", "1f91d", "2600"];
const AUFNAHME_MAX_S = 60;

/** Einmal senden: solange es läuft, tut ein zweites OK nichts */
const einmal = (tun) => { let laeuft = false; return async () => { if (laeuft) return; laeuft = true; try { await tun(); } finally { laeuft = false; } }; };

export const sticker = (box, zu, name, chat, sende) => fenster(box, zu, { titel: `Sticker an ${name}` },
  el("div", { class: "pf-sticker-raster" }, ...STICKER.map((code) =>
    waehlbar(el("div", { class: "pf-sticker-wahl" }, el("img", { src: `/icons/${code}.png`, alt: "" })), einmal(() => sende("/api/telegram/sticker", { chat, code }))))));

export const reaktion = (box, zu, text, chat, zeichen, sende) => fenster(box, zu, { titel: "Wie findest du das?" }, el("p", { class: "pf-zitat", text }),
  el("div", { class: "pf-reaktionen" }, ...zeichen.map((emoji) => waehlbar(el("div", { class: "pf-sticker-wahl", text: emoji }), einmal(() => sende("/api/telegram/reaktion", { chat, emoji }))))));

export function foto(box, zu, name, chat, sende) {
  const b = el("img", { class: "pf-bild-gross", src: "/api/kind-foto?t=" + Date.now(), alt: "" }), text = el("p", { text: "Das Bild, das du mit der BLAUEN Taste gemacht hast." });
  const senden = zKnopf("gesendet", "Senden", einmal(() => sende("/api/telegram/bild", { chat }))), f = fenster(box, zu, { titel: `Foto an ${name}` }, b, text, el("div", { class: "pf-knoepfe" }, senden, knopf("Zurück", zu)));
  b.addEventListener("error", () => { b.remove(); const war = f.fokus.jetzt() === senden; senden.remove(); text.textContent = "Noch kein Foto. Drück irgendwo die BLAUE Taste, dann liegt das Bild hier bereit."; if (war) f.fokus.waehle(f.karte.querySelector("[data-f]")); });
  return f;
}

/** Sprachnachricht: OK startet, OK stoppt, dann senden, anhören oder noch einmal. fertig(antwort) nach dem Senden. */
export function sprachnachricht(box, zu, name, chat, { hinweis, fertig }) {
  let rec = null, uhr = 0, blob = null, url = "", probe = null, weg = false, ruf = 0;
  const text = el("p"), punkt = el("div", { class: "pf-aufnahme" }), knoepfe = el("div", { class: "pf-knoepfe" });
  const stopp = () => { clearInterval(uhr); if (rec?.state === "recording") rec.stop(); };
  const f = fenster(box, zu, { titel: `Sprachnachricht an ${name}`, klasse: "pf-mitte", ende: () => { weg = true; stopp(); probe?.pause(); if (url) URL.revokeObjectURL(url); } }, punkt, text, knoepfe);
  const zeig = (satz, ...ks) => { text.textContent = satz; knoepfe.replaceChildren(...ks); f.fokus.waehle(ks[0]); };
  const bereit = () => { punkt.classList.remove("an"); zeig(`Höchstens ${AUFNAHME_MAX_S} Sekunden.`, zKnopf("mikro", "Aufnahme starten", los)); };
  async function los() {
    const meiner = ++ruf;
    zeig("Einen Moment …", knopf("Abbrechen", zu));
    let strom;
    try { strom = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); } catch (_) {
      if (!weg) { hinweis("Kein Mikrofon gefunden. Das USB-Mikro muss am Fernseher stecken.", 5000); ton("fehler"); bereit(); }
      return;
    }
    const spuren = () => strom.getTracks().forEach((s) => s.stop());
    if (weg || meiner !== ruf) return spuren();
    const teile = [], start = Date.now();
    rec = new MediaRecorder(strom, MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? { mimeType: "audio/webm;codecs=opus" } : {});
    rec.ondataavailable = (e) => e.data.size && teile.push(e.data);
    rec.onstop = () => { spuren(); clearInterval(uhr); if (!weg) gehoert(new Blob(teile, { type: "audio/webm" }), Math.max(1, Math.round((Date.now() - start) / 1000))); };
    rec.start();
    punkt.classList.add("an");
    const s = () => Math.floor((Date.now() - start) / 1000);
    zeig("Ich nehme auf … 0:00", zKnopf("haken", "Fertig", stopp));
    uhr = setInterval(() => { if (s() >= AUFNAHME_MAX_S) stopp(); else text.textContent = `Ich nehme auf … ${dauer(s())}`; }, 500);
    ton("ok");
  }
  function gehoert(b, s) {
    blob = b; punkt.classList.remove("an");
    if (url) URL.revokeObjectURL(url);
    url = URL.createObjectURL(b);
    zeig(`Fertig, ${dauer(s)} lang.`, zKnopf("gesendet", "Senden", einmal(senden)),
      zKnopf("laut", "Anhören", () => { probe?.pause(); probe = new Audio(url); probe.play().catch(() => hinweis("Das ließ sich nicht abspielen.")); }), zKnopf("mikro", "Noch einmal", los));
  }
  async function senden() {
    probe?.pause();
    try {
      const a = await fetch(`/api/telegram/sprache?chat=${chat}`, { method: "POST", body: blob, headers: { ...anfrageKopf(false), "Content-Type": "application/octet-stream" } });
      const d = await a.json();
      if (!a.ok || d.ok === false) throw new Error(d.fehler || "Die Sprachnachricht ging nicht raus.");
      fertig(d);
    } catch (e) { hinweis(e.message, 5000); ton("fehler"); }
  }
  bereit();
  return f;
}

/** Bild, Ton oder Video groß. m = {art, quelle, datei?} - datei: kann ins Album */
export function gross(box, zu, m, { api }) {
  const knoten = m.art === "foto" ? el("img", { class: "pf-bild-gross", src: m.quelle, alt: "" })
    : el(m.art === "video" ? "video" : "audio", { class: "pf-bild-gross", src: m.quelle, autoplay: true, playsinline: true });
  const text = el("p", { text: m.text || "" });
  knoten.addEventListener("error", () => { knoten.remove(); text.textContent = "Das ist nicht mehr da. Fotos und Sprachnachrichten bleiben nur ein paar Tage."; });
  const nochmal = () => { knoten.currentTime = 0; knoten.play()?.catch(() => {}); };
  const album = einmal(async () => { try { await api.sende("/api/album/uebernehmen", { datei: m.datei }); api.hinweis("Im Album ✔"); ton("sieg"); } catch (e) { api.hinweis(e.message, 5000); ton("fehler"); } });
  return fenster(box, zu, { klasse: "pf-mitte", ende: () => knoten.pause?.() }, m.art === "foto" || m.art === "video" ? null : el("div", { class: "pf-aufnahme klingt" }), knoten, text,
    el("div", { class: "pf-knoepfe" }, m.art !== "foto" ? zKnopf("laut", "Noch einmal", nochmal) : m.datei ? zKnopf("bild", "Ins Album", album) : null, knopf("Zurück", zu)));
}

/** Bild für eine Nachricht aussuchen: Foto vom Fernseher, eigene Zeichnungen, Album. nimm(art, name) */
export function bildWahl(box, zu, api, nimm) {
  const raster = el("div", { class: "pf-bilder-raster", "data-rollt": "" }, el("p", { text: "Einen Moment …" })), f = fenster(box, zu, { titel: "Welches Bild?", klasse: "pf-breit" }, raster);
  const kachel = (url, text, art, name) => {
    const k = waehlbar(el("div", { class: "pf-bild-wahl" }, el("img", { src: url, alt: "", loading: "lazy" }), el("span", { text })), einmal(() => nimm(art, name)));
    k.firstChild.addEventListener("error", () => { const war = f.fokus.jetzt() === k; k.remove(); if (war) f.fokus.waehle(raster.querySelector("[data-f]")); if (!raster.querySelector("[data-f]")) leer(); });
    return k;
  };
  const leer = () => { const z = knopf("Zurück", zu); raster.replaceChildren(el("p", { text: "Hier ist noch kein Bild. Mal etwas, oder drück irgendwo die BLAUE Taste für ein Foto vom Fernseher." }), z); f.fokus.waehle(z); };
  Promise.all([api.hole("/api/zeichnungen").catch(() => ({})), api.hole("/api/album").catch(() => ({}))]).then(([z, a]) => {
    if (!raster.isConnected) return;
    raster.replaceChildren(kachel("/api/kind-foto?t=" + Date.now(), "Foto vom Fernseher", "foto", ""), ...(z.zeichnungen || []).slice(0, 40).map((b) => kachel(b.url, "Gemalt", "zeichnung", b.datei)),
      ...(a.bilder || []).filter((b) => b.datei && !/\.(mp4|webm|mov)$/i.test(b.datei)).slice(0, 40).map((b) => kachel(b.url, "Album", "album", b.datei)));
    f.fokus.waehle(raster.querySelector("[data-f]"));
  });
  return f;
}
