/* FernsehFranzi 8.0.290 - die Seitenspalte: ein ruhiges Cockpit neben den Kacheln (zuerst nur in „Studio“).
 * 8.0.317: Studio, Kino, Bühne und „Meine eigene“ haben sie (body[data-spalte="links"|"rechts"], gesetzt von designZeigen).
 * body[data-infos] nennt die gewünschten Karten (nur „Meine eigene“; fehlt es, sind es alle). Neu: „Mein Bass“ mit
 * Tagesziel und Serie.
 *
 * Darin: große Uhr mit Datum, „Heute & morgen“ aus dem Kalender, Mein Tag (Routinen mit Haken) und Vorfreude-Countdowns.
 * 8.1: Ist heute und morgen nichts, steht dort der nächste Termin. Neue Nachrichten und Mails stehen in „Post“.
 * v9: Jede Karte lässt sich mit den Pfeilen anwählen (← bzw. → am Rand der Kacheln), OK öffnet, was dahinter steckt. Passt
 * nicht alles in die Höhe, werden erst Zeilen und dann Karten weggelassen (KARTEN_RANG). Aussehen in bausteine.css. */
import { el, hole } from "./gemeinsam.js";
import { waehlbar, zeile } from "./bausteine.js";
import { heuteStand } from "./heute-stand.js";
import { diamantenKarte, diamantenStand } from "./diamanten.js";

const TAGE = ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"];
const MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
let takt = 0, uhrTakt = 0;

/* Karte -> Name und Apps, die OK öffnet (die erste, die es auf diesem Fernseher gibt) */
const ZIEL = { "st-plan": ["Heute für dich", "spiel-aufgaben"], "st-diamanten": ["Meine Diamanten", "diamanten"], "st-bass": ["Mein Bass", "spiel-bassabenteuer", "spiel-musikstudio"], "st-heute": ["Heute und morgen", "spiel-kalender"], "st-post": ["Post für dich", "spiel-nachrichten"],
               "st-meintag": ["Mein Tag", "spiel-meintag"], "st-vorfreude": ["Vorfreude", "spiel-kalender"], "st-retro": ["Zuletzt gespielt", "ordner-retro"] };
const KARTEN_RANG = ["st-retro", "st-vorfreude", "st-meintag", "st-bass", "st-post", "st-heute", "st-diamanten", "st-plan"];      /* wird es eng, geht die erste zuerst */
let oeffnen = () => {};
function cockpit() {
  let a = document.getElementById("studio");
  if (!a) {
    a = el("aside", { id: "studio", "aria-label": "Überblick" }, el("div", { class: "st-uhr" }, el("div", { id: "st-zeit" }), el("div", { id: "st-datum" })),
      ...["st-plan", "st-diamanten", "st-bass", "st-heute", "st-post", "st-meintag", "st-vorfreude", "st-retro"].map((id) =>
        waehlbar(el("section", { class: "b-karte", id, hidden: true }), () => oeffnen(ZIEL[id].slice(1)), { name: ZIEL[id][0], info: "OK öffnet es" })));
    document.querySelector("main").append(a);
    a.querySelector(".st-uhr").after(document.getElementById("wetter-kopf"));
  }
  return a;
}
function weg() {
  const a = document.getElementById("studio");
  if (!a) return;
  document.getElementById("uhr").before(document.getElementById("wetter-kopf"));
  a.remove();
}
/** Nur zeigen, was ganz hineinpasst. Karten merken sich in __zeilen alle Zeilen, damit später wieder mehr Platz haben kann. */
function einpassen() {
  const a = document.getElementById("studio");
  if (!a) return;
  const karten = KARTEN_RANG.map((id) => document.getElementById(id)).filter((k) => k && !k.dataset.leer);
  karten.forEach((k) => { k.hidden = false; k.replaceChildren(...(k.__zeilen || [])); });
  const passt = () => a.scrollHeight <= a.clientHeight + 1;
  /* v10: erst die Zugaben kürzen und weglassen, zuletzt „Heute für dich“ und die Diamanten mit dem Sparziel */
  const wichtig = (k) => k.id === "st-plan" || k.id === "st-diamanten";
  for (const teil of [karten.filter((k) => !wichtig(k)), karten.filter(wichtig)]) {
    for (const k of teil) while (!passt() && k.children.length > 2) k.lastElementChild.remove();
    for (const k of teil) if (!passt()) k.hidden = true;
  }
}
function fuellen(id, ...inhalt) {
  const k = document.getElementById(id);
  if (!k) return;
  k.__zeilen = inhalt.filter(Boolean);
  if (k.__zeilen.length > 1) delete k.dataset.leer; else k.dataset.leer = "1";
  k.hidden = k.__zeilen.length < 2;
}
function uhr() {
  const d = new Date();
  const zeit = document.getElementById("st-zeit"), datum = document.getElementById("st-datum");
  const setze = (k, text) => { if (k && k.textContent !== text) k.textContent = text; };
  setze(zeit, `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`);
  setze(datum, `${TAGE[d.getDay()]}, ${d.getDate()}. ${MONATE[d.getMonth()]}`);
}
/* 8.0.317: Wird diese Karte gezeigt? Eine abgewählte verschwindet sofort und wird gar nicht erst geladen (Pi 3) */
const KARTEN = { plan: ["st-plan"], diamanten: ["st-diamanten"], bass: ["st-bass"], kalender: ["st-heute"], vorfreude: ["st-vorfreude"], post: ["st-post"], retro: ["st-retro"], meintag: ["st-meintag"] };
function gewuenscht(info) {
  const infos = document.body.dataset.infos;
  const ja = infos === undefined || infos.split(" ").includes(info);
  if (!ja) for (const id of KARTEN[info]) { const k = document.getElementById(id); if (k) { k.hidden = true; k.dataset.leer = "1"; } }
  return ja;
}
const BASS_ZIEL_MIN = 5;                                    /* wie motivation.BASS_MIN */

/* v10: die nächsten Aufgaben von heute; die ganze Liste steht hinter OK */
async function planFuellen() {
  const d = await heuteStand();
  if (!d?.gesamt) return fuellen("st-plan");
  return fuellen("st-plan", el("h3", { text: "Heute für dich" }), zeile("⭐", "Geschafft", `${d.geschafft} von ${d.gesamt}`, d.geschafft ? "bald" : ""),
    ...(d.naechstes.length ? d.naechstes.slice(0, 3).map((x) => zeile(x.symbol, x.text, x.dia ? `+${x.dia} 💎` : "")) : [zeile("🎉", "Alles geschafft!")]));
}
/* 9.0.6: Stand und Sparziel kommen mit dem Status */
async function diamantenFuellen() {
  fuellen("st-diamanten", ...diamantenKarte(diamantenStand()));
}

async function auffrischen() {
  if (!document.body.dataset.spalte) return;
  cockpit();
  uhr();
  const [mitPlan, mitDia, mitBass, mitKalender, mitVorfreude, mitPost, mitRetro, mitTag] =
    ["plan", "diamanten", "bass", "kalender", "vorfreude", "post", "retro", "meintag"].map(gewuenscht);
  if (mitPlan) await planFuellen();
  if (mitDia) await diamantenFuellen();
  if (mitBass) try {                                        /* 8.0.317: Bass - heute geübt? Serie? */
    const b = await hole("/api/bass");
    const min = (b.tagebuch?.tage || []).slice(-1)[0]?.minuten || 0, serie = b.tagebuch?.serie || 0;
    if (b.an === false) fuellen("st-bass");
    else fuellen("st-bass", el("h3", { text: "Mein Bass" }), zeile("🎸", min >= BASS_ZIEL_MIN ? "Heute geübt" : "Heute", min >= BASS_ZIEL_MIN ? `${min} Min.` : `${min} von ${BASS_ZIEL_MIN} Min.`),
      serie ? zeile("⭐", "Am Stück", `${serie} ${serie === 1 ? "Tag" : "Tage"}`, "bald") : null);
  } catch (_) { /* Bass ist nur Zugabe */ }
  if (mitKalender || mitVorfreude) try {
    const k = await hole("/api/kalender");
    const morgen = (() => { const d = new Date(k.heute); d.setDate(d.getDate() + 1); return d.toISOString().slice(0, 10); })();
    const heute = (k.bald || []).filter((t) => t.datum === k.heute || t.datum === morgen)
      .flatMap((t) => t.ereignisse.map((x) => zeile(x.symbol, x.titel, (t.datum === k.heute ? "heute" : "morgen") + (x.zeit ? " · " + x.zeit : ""))));
    const TAG_KURZ = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
    const naechster = heute.length ? null : (k.bald || []).find((t) => t.datum > morgen && t.ereignisse.length);   /* 8.1 */
    const spaeter = naechster ? naechster.ereignisse.slice(0, 1).map((x) => zeile(x.symbol, x.titel,
      `${TAG_KURZ[new Date(naechster.datum + "T12:00").getDay()]} ${naechster.datum.slice(8, 10)}.${naechster.datum.slice(5, 7)}.${x.zeit ? " · " + x.zeit : ""}`)) : [];
    if (mitKalender) fuellen("st-heute", el("h3", { text: naechster ? "Als Nächstes" : "Heute und morgen" }),
      ...(heute.length ? heute.slice(0, 4) : spaeter.length ? spaeter : [el("div", { class: "leise", text: "Nichts eingetragen" })]));
    if (mitVorfreude) fuellen("st-vorfreude", el("h3", { text: "Vorfreude" }),
      ...(k.countdowns || []).slice(0, 3).map((c) => zeile(c.symbol, c.titel, c.tage === 1 ? "morgen" : `${c.tage} Tage`, c.tage <= 3 ? "bald" : "")));
  } catch (_) { /* Kalender ist nur Zugabe */ }
  if (mitPost) try {                                      /* 8.1: neue Nachrichten und Mails */
    const ART = { mail: "E-Mail", telegram: "Telegram", familie: "Familie", umfrage: "Umfrage" };            /* v9: alles aus dem Postfach */
    const neu = ((await hole("/api/postfach")).faeden || []).filter((f) => f.ungelesen > 0 && !f.gesperrt);
    fuellen("st-post", el("h3", { text: "Post für dich" }), ...neu.slice(0, 3).map((f) => zeile(f.symbol || "💌", f.name, ART[f.art], "bald")));
  } catch (_) { /* Post ist nur Zugabe */ }
  if (mitRetro) try {                                     /* 8.0.298: zuletzt gespielte Retro-Spiele */
    const r = await hole("/api/retro");
    const heute = new Date(), tag = (d) => `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}`;
    const gestern = new Date(heute); gestern.setDate(heute.getDate() - 1);
    const wann = (z) => (z.startsWith(tag(heute)) ? "heute" : z.startsWith(tag(gestern)) ? "gestern" : `${z.slice(6, 8)}.${z.slice(4, 6)}.`);
    const spiele = (r.spiele || []).filter((x) => x.zuletzt).sort((a, b) => b.zuletzt.localeCompare(a.zuletzt)).slice(0, 3);
    fuellen("st-retro", el("h3", { text: "Zuletzt gespielt" }), ...spiele.map((x) => zeile(x.favorit ? "⭐" : "🎮", x.name, wann(x.zuletzt))));
  } catch (_) { /* ohne Retro */ }
  if (mitTag) try {
    const m = await hole("/api/meintag");
    const routinen = (m.routinen || []).slice(0, 4);
    fuellen("st-meintag", el("h3", { text: "Mein Tag" }), ...(m.aktiv ? routinen : []).map((r) =>
      zeile(r.symbol || "📌", r.name, r.geschafft ? "fertig" : r.vorbei ? "verpasst" : r.zeit || "", r.geschafft ? "fertig" : "")));
  } catch (_) { /* Mein Tag ist aus */ }
  einpassen();
}

/** Beobachtet die gewählte Ansicht: mit Seitenspalte -> Cockpit zeigen und auffrischen; ohne -> entfernen. */
export function studioStart(oeffneZiel) {
  oeffnen = oeffneZiel || oeffnen;
  const pruefen = () => {
    const an = Boolean(document.body.dataset.spalte);
    clearInterval(takt); clearInterval(uhrTakt);
    if (!an) { weg(); return; }
    auffrischen();
    takt = setInterval(auffrischen, 5 * 60 * 1000);
    uhrTakt = setInterval(uhr, 5 * 1000);
  };
  window.addEventListener("ff-post", () => { if (document.body.dataset.spalte) auffrischen(); });
  window.addEventListener("ff-diamanten", () => {            /* 9.0.6: nur diese Karte - der Rest hat sich nicht geändert */
    if (document.body.dataset.spalte && document.getElementById("studio") && gewuenscht("diamanten")) Promise.all([diamantenFuellen(), gewuenscht("plan") && planFuellen()]).then(einpassen);
  });
  new MutationObserver(pruefen).observe(document.body, { attributes: true, attributeFilter: ["data-spalte", "data-infos"] });
  pruefen();
}
