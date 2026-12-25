/* FernsehFranzi 9 (P18) - eine Nachricht schreiben: An, Betreff, Text, Bilder.
 *
 * Alles Getippte liegt als Entwurf auf dem Server (nach SPEICHERN_MS Pause und beim Verlassen). Bis der Server Ja sagt, liegt eine
 * Kopie im Browser (RETTUNG) und wird beim nächsten Öffnen des Postfachs nachgeholt. */
import { el, bild, persoenlich, protokoll } from "./gemeinsam.js";
import { waehlbar, seitenFokus, hilfe } from "./bausteine.js";
import { ton } from "./spiele/kern.js";
import { sprachBereit } from "./sprache.js";
import { schreibtastatur } from "./schreibtastatur.js";
import { artName, auswahl, fenster, zKnopf } from "./postfach-teile.js";
import { bildWahl } from "./postfach-beigaben.js";

const SPEICHERN_MS = 1500;
const RETTUNG = () => persoenlich("postfach-rettung");
const ADRESSE = /^[^\s@<>,;:"]+@[^\s@<>,;:"]+\.[^\s@<>,;:".]{2,}$/;

/** Ein Entwurf, der beim letzten Mal nicht auf den Server kam */
export async function rettungHolen(api) {
  const roh = localStorage.getItem(RETTUNG());
  if (!roh) return;
  try { await api.sende("/api/postfach/entwurf", JSON.parse(roh)); localStorage.removeItem(RETTUNG()); } catch (e) {
    if (!(e?.status >= 400 && e.status < 500)) return protokoll("postfach/rettung")(e);
    try { await api.sende("/api/postfach/entwurf", { ...JSON.parse(roh), id: undefined }); localStorage.removeItem(RETTUNG()); } catch (f) { protokoll("postfach/rettung")(f); }   /* der alte Entwurf ist weg: als neuer */
  }
}

/** entwurf: {id?, an, betreff, text, faden, bilder}. fertig(ergebnis) nach dem Senden, zu() beim Verlassen, oeffne(faden) für Telegram ohne eigene Texte. */
export function schreiben(box, { api, daten, entwurf, titel = "", fertig, zu, oeffne }) {
  const e = { id: "", an: {}, betreff: "", text: "", faden: "", bilder: [], ...entwurf }, g = daten.grenzen;
  let tastatur = null, dialog = null, uhr = 0, laeuft = Promise.resolve(true), gesichert = JSON.stringify(felder()), sendet = false, mikro = false, weg = false, aktiv = null;
  sprachBereit().then((ja) => { mikro = ja; });
  function felder() { return { an: e.an, betreff: e.betreff, text: e.text, faden: e.faden }; }
  const art = () => e.an.art || "", mail = () => art() === "mail" || art() === "adresse";
  const wer = () => daten.empfaenger.find((x) => x.art === art() && x.id === e.an.id);
  const name = () => (art() === "adresse" ? e.an.name || e.an.adresse || "Neue Adresse" : wer()?.name || "");
  const max = () => (art() === "telegram" ? g.telegram : art() === "familie" ? g.familie : g.mail);
  const leer = () => !e.text.trim() && !e.betreff.trim() && !e.bilder.length && !(art() === "adresse" && e.an.adresse);

  /* ---------------------------------------------------------------- Speichern */
  const stand = el("div", { class: "pf-stand" });
  const sagStand = (text, klasse = "") => { stand.textContent = text; stand.className = "pf-stand " + klasse; };
  function speichern() {
    clearTimeout(uhr);
    laeuft = laeuft.then(async () => {
      const jetzt = JSON.stringify(felder());
      if (jetzt === gesichert && (e.id || leer())) { localStorage.removeItem(RETTUNG()); return true; }
      /* Erst die Kopie, dann der Server: Geht mitten in der Anfrage der Strom aus, ist der Text trotzdem da */
      kopie();
      try {
        const d = await api.sende("/api/postfach/entwurf", { ...felder(), ...(e.id ? { id: e.id } : {}) });
        e.id = d.entwurf.id;
        gesichert = jetzt;
        if (JSON.stringify(felder()) === jetzt) localStorage.removeItem(RETTUNG());           /* inzwischen weitergetippt: die neuere Kopie bleibt */
        sagStand("Als Entwurf gespeichert");
        return true;
      } catch (f) {
        sagStand(f.status ? f.message : "Noch nicht gespeichert, ich versuche es gleich wieder", "mahnt");
        if (!weg) uhr = setTimeout(speichern, 5000);
        return false;
      }
    });
    return laeuft;
  }
  function kopie() { try { localStorage.setItem(RETTUNG(), JSON.stringify({ ...felder(), ...(e.id ? { id: e.id } : {}) })); } catch (x) { protokoll("postfach/rettung")(x); } }
  /* Die Kopie entsteht bei jeder Änderung sofort, der Server bekommt sie erst nach einer kurzen Pause */
  const geaendert = () => { if (leer()) localStorage.removeItem(RETTUNG()); else kopie(); sagStand(""); clearTimeout(uhr); uhr = setTimeout(speichern, SPEICHERN_MS); };

  /* ---------------------------------------------------------------- Felder */
  const feld = (id, beschriftung, platz) => {
    const wert = el("div", { class: "pf-wert" }), zahl = el("span", { class: "pf-zahl" });
    const k = waehlbar(el("div", { class: `pf-feld pf-ring pf-feld-${id}` }, el("span", { class: "pf-feld-name", text: beschriftung }), wert, zahl), () => bearbeiten(id));
    return { k, wert, zahl, platz, id };
  };
  const F = { an: feld("an", "An", "Wem möchtest du schreiben?"), adresse: feld("adresse", "E-Mail-Adresse", "name@example.org"), name: feld("name", "Name", "Wie heißt die Person?"),
              betreff: feld("betreff", "Betreff", "Worum geht es?"), text: feld("text", "Nachricht", "Schreib hier deine Nachricht …") };
  F.an.k.__ok = () => anWaehlen();
  const wertVon = (id) => (id === "adresse" ? e.an.adresse || "" : id === "name" ? e.an.name || "" : e[id] || "");
  const setze = (id, text) => { if (id === "adresse" || id === "name") e.an = { ...e.an, [id]: text }; else e[id] = text; };
  function zeigeFeld(f, marke = -1) {
    if (f.id === "an") {
      const w = wer();
      f.wert.replaceChildren(...(art() ? [w?.symbol ? bild(w.symbol) : null, el("b", { text: art() === "adresse" ? "Neue Adresse" : name() || "Dieser Kontakt ist nicht mehr da" }), artName(mail() ? "mail" : art()),
        w?.art === "mail" ? el("small", { text: w.info }) : null].filter(Boolean) : [el("span", { class: "pf-platz", text: f.platz })]));
      return;
    }
    const text = wertVon(f.id);
    if (marke < 0) f.wert.replaceChildren(el("span", { class: text ? "" : "pf-platz", text: text || f.platz }));
    else {
      const m = el("i", { class: "pf-schreibmarke" });
      f.wert.replaceChildren(document.createTextNode(text.slice(0, marke)), m, document.createTextNode(text.slice(marke) + (text.endsWith("\n") && marke < text.length ? " " : "")));
      const a = m.getBoundingClientRect(), b = f.wert.getBoundingClientRect();
      if (a.bottom > b.bottom - 4) f.wert.scrollTop += a.bottom - b.bottom + 8; else if (a.top < b.top) f.wert.scrollTop -= b.top - a.top + 8;
    }
    f.zahl.textContent = f.id === "text" && (text.length > max() * 0.6 || marke >= 0) ? `${text.length} / ${max()}` : "";
    f.zahl.classList.toggle("mahnt", f.id === "text" && text.length > max());
  }

  /* ---------------------------------------------------------------- Aufbau */
  const bilder = el("div", { class: "pf-anhaenge" }), info = el("aside", { class: "pf-info" }), knoepfe = el("div", { class: "pf-knoepfe" }), tasten = el("div", { class: "pf-tastenplatz" });
  const formular = el("div", { class: "pf-formular" }, F.an.k, F.adresse.k, F.name.k, F.betreff.k, F.text.k, bilder, knoepfe);
  const fuss = el("div", { class: "pf-hilfe" }), kopf = el("h1", { text: titel || "Neue Nachricht" });
  const seite = el("div", { class: "pf-schreiben b-rein" }, el("div", { class: "pf-kopf" }, kopf, stand), el("div", { class: "pf-schreibflaeche" }, formular, info), tasten, fuss);
  box.append(seite);
  const fokus = seitenFokus(formular, { ton });
  const kSenden = zKnopf("gesendet", "Abschicken", () => abschicken(), "pf-haupt"), kBild = zKnopf("bild", "Bild", () => bildDazu()), kWeg = zKnopf("weg", "Wegwerfen", () => wegwerfen());
  knoepfe.append(kSenden, kBild, kWeg);
  function zeigen() {
    F.adresse.k.hidden = F.name.k.hidden = art() !== "adresse";
    F.betreff.k.hidden = art() === "telegram";
    kBild.hidden = art() === "familie" || e.bilder.length >= g.bilder;
    Object.values(F).forEach((f) => zeigeFeld(f));
    bilder.replaceChildren(...e.bilder.map((datei) => waehlbar(el("div", { class: "pf-anhang pf-ring" }, el("img", { src: `/api/postfach/bild?datei=${encodeURIComponent(datei)}`, alt: "Bild" }), el("span", { text: "Herausnehmen" })), () => bildWeg(datei))));
    bilder.hidden = !e.bilder.length;
    info.replaceChildren(...infoText());
    fuss.replaceChildren(hilfe(["↑ ↓", "wählen"], ["OK", "schreiben oder drücken"], ["STOP", "zurück, der Entwurf bleibt"]));
  }
  function infoText() {
    const absatz = (titel_, ...saetze) => [el("h2", { text: titel_ }), ...saetze.filter(Boolean).map((s) => el("p", { text: s }))];
    const lesen = daten.regeln.einsicht === "alles" ? "Mama und Papa können deine E-Mails lesen." : "Mama und Papa sehen, mit wem du schreibst, aber nicht was.";
    if (art() === "adresse") return absatz("Eine neue Adresse", "Mama oder Papa lesen diese E-Mail zuerst. Sagen sie Ja, geht sie raus, und die Adresse wird dein Kontakt.",
      "Verrate niemandem, den du nicht wirklich kennst, wo du wohnst oder deine Telefonnummer.");
    if (art() === "mail") return daten.regeln.freigabe === "jede" ? absatz("Mit Prüfung", "Mama oder Papa schauen kurz drüber, dann geht die E-Mail raus.", "Unter „Wartet auf Eltern“ siehst du, wie es steht.")
      : absatz("Geht gleich raus", "Diesem Kontakt darfst du ohne Prüfung schreiben.", lesen);
    if (art() === "telegram") return absatz("Geht gleich raus", daten.telegram.grenze ? `Heute hast du ${daten.telegram.gesendet} von ${daten.telegram.grenze} Nachrichten geschickt.` : "", `Höchstens ${g.telegram} Zeichen.`);
    if (art() === "familie") return absatz("Für Mama und Papa", "Die Nachricht ist sofort da, auf dem Handy und auf der Eltern-Seite.");
    return absatz("Wem schreibst du?", "Such dir oben jemanden aus.");
  }

  /* ---------------------------------------------------------------- Schreiben */
  function bearbeiten(id, ersteTaste = "") {
    const f = F[id];
    if (!f || id === "an" || f.k.hidden) return;
    tastaturZu();
    aktiv = f;
    fokus.waehle(f.k);
    seite.classList.add("schreibt");
    seite.dataset.feld = id;
    tastatur = schreibtastatur({ text: wertVon(id), art: id === "text" ? "text" : id === "adresse" ? "adresse" : "zeile", max: id === "text" ? max() : id === "betreff" ? g.betreff : id === "name" ? 30 : 254, mikro: mikro && id !== "adresse", ton,
      geaendert: (text, marke) => { setze(id, text); zeigeFeld(f, marke); geaendert(); }, fertig: tastaturFertig, voll: (m) => sagStand(`Mehr als ${m} Zeichen gehen nicht`, "mahnt") });
    tasten.replaceChildren(tastatur.knoten);
    fuss.replaceChildren(hilfe(["Pfeile", "Buchstabe wählen"], ["OK", "schreiben"], ["STOP", "fertig"]));
    zeigeFeld(f, wertVon(id).length);
    if (ersteTaste) tastatur.taste(ersteTaste); else ton("ok");
  }
  function tastaturZu() {
    if (!tastatur) return;
    tastatur = null;
    tasten.replaceChildren();
    seite.classList.remove("schreibt");
    delete seite.dataset.feld;
  }
  function tastaturFertig() {
    const f = aktiv;
    tastaturZu();
    zeigen();
    speichern();
    /* weiter zum nächsten leeren Feld, sonst zu „Abschicken“ */
    const reihe = [F.adresse, F.name, F.betreff, F.text], nach = reihe.slice(reihe.indexOf(f) + 1).find((x) => !x.k.hidden && !wertVon(x.id));
    fokus.waehle(f.id !== "text" && nach ? nach.k : f.id === "text" ? kSenden : f.k);
    ton("ok");
  }
  const dialogZu = () => { const d = dialog; dialog = null; d?.schliesse(); };

  function anWaehlen(danach = () => fokus.waehle(F.an.k)) {
    const nimm = (an) => { dialogZu(); if (an.art === "telegram" && e.faden.startsWith("mail:")) e.faden = ""; e.an = an; zeigen(); geaendert(); const f = [F.adresse, F.betreff, F.text].find((x) => !x.k.hidden && !wertVon(x.id)); fokus.waehle((f || F.text).k); };
    const liste = daten.empfaenger.map((x) => ({ text: x.name, info: x.art === "telegram" ? (x.eigene_texte ? "" : "Mit fertigen Antworten und Stickern") : x.info, symbol: x.symbol, art: x.art,
      ok: () => { if (x.art === "telegram" && !x.eigene_texte) { dialogZu(); verlassen(() => oeffne("tg:" + x.id)); } else nimm({ art: x.art, id: x.id }); } }));
    if (daten.darf.mail) liste.unshift({ text: "Neue E-Mail-Adresse", info: "Mama oder Papa schauen erst drüber", zeichen: "entwurf", ok: () => nimm({ art: "adresse", adresse: art() === "adresse" ? e.an.adresse : "", name: art() === "adresse" ? e.an.name : "" }) });
    if (!liste.length) { api.hinweis("Mama oder Papa können dir Kontakte eintragen.", 5000); return; }
    dialog = auswahl(seite, () => { dialogZu(); danach(); }, "Wem möchtest du schreiben?", liste);
  }

  /* ---------------------------------------------------------------- Bilder */
  const uebernehmen = (d) => { e.bilder = d.entwurf.bilder; zeigen(); };
  const fehler = (f) => { sagStand(f.message, "mahnt"); api.hinweis(f.message, 6000); ton("fehler"); };
  /** Ein Bild braucht einen gespeicherten Entwurf, auch wenn sonst noch nichts dasteht */
  async function mitId() {
    await speichern();
    if (!e.id) { const d = await api.sende("/api/postfach/entwurf", felder()); e.id = d.entwurf.id; gesichert = JSON.stringify(felder()); }
  }
  function bildDazu() {
    dialog = bildWahl(seite, dialogZu, api, async (was, datei) => {
      try { await mitId(); uebernehmen(await api.sende("/api/postfach/entwurf-bild", { id: e.id, art: was, name: datei })); dialogZu(); fokus.waehle(kSenden); ton("ok"); } catch (f) { fehler(f); }
    });
  }
  async function bildWeg(datei) {
    try { uebernehmen(await api.sende("/api/postfach/entwurf-bild", { id: e.id, weg: datei })); fokus.waehle(formular.querySelector(".pf-anhang") || (kBild.hidden ? kSenden : kBild)); ton("ok"); } catch (f) { fehler(f); }
  }

  /* ---------------------------------------------------------------- Abschicken, Wegwerfen, Verlassen */
  async function abschicken() {
    if (sendet) return;
    const halt = (text, f) => { sagStand(text, "mahnt"); api.hinweis(text, 5000); ton("fehler"); fokus.waehle(f.k); };
    if (!art() || (art() !== "adresse" && !wer())) return halt("An wen soll die Nachricht gehen?", F.an);
    if (art() === "adresse" && !ADRESSE.test((e.an.adresse || "").trim())) return halt(/@/.test(e.an.adresse || "") ? "Die Adresse ist noch nicht vollständig." : "In einer E-Mail-Adresse steht immer ein @.", F.adresse);
    if (!e.text.trim() && !e.bilder.length) return halt("Schreib erst etwas.", F.text);
    if (e.text.length > max()) return halt(`Das sind ${e.text.length - max()} Zeichen zu viel.`, F.text);
    sendet = true;
    kSenden.lastChild.textContent = "Einen Moment …";
    try {
      if (!(await speichern())) throw new Error("Gerade klappt es nicht. Dein Text bleibt hier.");
      const d = await api.sende("/api/postfach/senden", { id: e.id });
      weg = true;
      clearTimeout(uhr);
      localStorage.removeItem(RETTUNG());                                       /* sonst käme das Verschickte als Entwurf wieder */
      seite.remove();
      ton("sieg");
      fertig(d);
    } catch (f) { fehler(f); } finally { sendet = false; kSenden.lastChild.textContent = "Abschicken"; }
  }
  function wegwerfen() {
    if (leer() && !e.id) return verlassen(zu);
    dialog = fenster(seite, dialogZu, { titel: "Entwurf wegwerfen?" }, el("p", { text: "Der Text ist dann weg." }), el("div", { class: "pf-knoepfe" },
      zKnopf("", "Behalten", dialogZu), zKnopf("weg", "Wegwerfen", async () => {
        clearTimeout(uhr);
        await laeuft;
        try { if (e.id) await api.sende("/api/postfach/entwurf-loeschen", { id: e.id }); } catch (f) { dialogZu(); return fehler(f); }
        localStorage.removeItem(RETTUNG());
        weg = true;
        dialogZu(); seite.remove(); ton("ok"); zu();
      })));
  }
  /** Speichern und gehen; ein ganz leerer Entwurf bleibt nicht liegen */
  async function abschliessen() {
    if (weg) return;
    weg = true;
    window.removeEventListener("pagehide", abschliessen);
    if (sendet) return;
    if (leer()) { clearTimeout(uhr); await laeuft; if (e.id) await api.sende("/api/postfach/entwurf-loeschen", { id: e.id }).catch(protokoll("postfach/entwurf-loeschen")); } else await speichern();
  }
  function verlassen(wohin) { const p = abschliessen(); seite.remove(); p.finally(wohin); }
  window.addEventListener("pagehide", abschliessen);

  zeigen();
  if (!art()) { fokus.waehle(F.an.k); anWaehlen(() => (leer() ? verlassen(zu) : fokus.waehle(F.an.k))); } else {
    const offen = art() === "adresse" && !e.an.adresse ? F.adresse : !e.betreff && !e.faden && !F.betreff.k.hidden ? F.betreff : !e.text ? F.text : null;
    fokus.waehle(offen?.k || kSenden);
  }

  return {
    taste(t) {
      if (sendet) return true;
      if (dialog) return dialog.taste(t);
      if (tastatur) return tastatur.taste(t);
      if (t === "Escape" || t === "Backspace") { ton("bewegen"); verlassen(zu); return true; }
      const f = Object.values(F).find((x) => x.k === fokus.jetzt());
      if (f && f.id !== "an" && /^\p{L}$/u.test(t)) { bearbeiten(f.id, t); return true; }           /* echte Tastatur: einfach lostippen */
      fokus.taste(t);
      return true;
    },
    /** F8 / Joypad: ins Textfeld sprechen. Die 0 der Fernbedienung bleibt beim Schreiben eine Ziffer. */
    sprechTaste(t) {
      if (dialog || sendet || !mikro) return false;
      if (t === "0" && tastatur) return false;
      if (!tastatur) bearbeiten("text");
      tastatur?.diktieren();
      return true;
    },
    schliesse() { window.removeEventListener("pagehide", abschliessen); dialogZu(); abschliessen(); seite.remove(); },
  };
}
