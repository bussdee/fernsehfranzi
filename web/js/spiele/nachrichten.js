/* FernsehFranzi 9 (P18) - Postfach am Fernseher: E-Mail, Telegram, Familie und Umfragen wie in einem E-Mail-Programm.
 *
 * Links die Fächer, in der Mitte die Unterhaltungen, rechts der Lesebereich. ↑ ↓ blättert mit Vorschau, OK öffnet (erst dann gilt eine
 * Nachricht als gelesen), STOP geht eine Ebene zurück. Daten: GET /api/postfach und /api/postfach/faden (server/.../briefkasten.py).
 * Schreiben: postfach-schreiben.js, Sticker/Sprache/Bilder: postfach-beigaben.js, Stufe „klein“: postfach-klein.js. */
import { el, bild, protokoll } from "../gemeinsam.js";
import { waehlbar, zeichen, stoss, hilfe } from "../bausteine.js";
import { ton } from "./kern.js";
import { stimmeAn } from "../sprache.js";
import { schreibtastatur } from "../schreibtastatur.js";
import { artMarke, artName, auswahl, leseStopp, mediumName, vorlesen, wann, zKnopf } from "../postfach-teile.js";
import { foto, gross, reaktion, sprachnachricht, sticker } from "../postfach-beigaben.js";
import { rettungHolen, schreiben } from "../postfach-schreiben.js";

/* Das Aussehen kommt erst mit dem Postfach (der Pi lädt es beim Start nicht mit) */
await new Promise((fertig) => {
  if (document.querySelector('link[href="/css/postfach.css"]')) return fertig();
  document.head.append(el("link", { rel: "stylesheet", href: "/css/postfach.css", onload: fertig, onerror: fertig }));
});

const AUFFRISCHEN_MS = 15000, VORSCHAU_MS = 220, ZEILEN_MAX = 80;
const FAECHER = [
  { id: "alle", name: "Alle", z: "alle" }, { id: "mail", name: "E-Mail", z: "post", art: "mail" }, { id: "telegram", name: "Telegram", z: "telegram", art: "telegram" },
  { id: "familie", name: "Familie", z: "familie", art: "familie" }, { id: "umfrage", name: "Umfragen", z: "umfrage", art: "umfrage" },
  { id: "gesendet", name: "Gesendet", z: "gesendet" }, { id: "entwuerfe", name: "Entwürfe", z: "entwurf" }, { id: "wartet", name: "Wartet auf Eltern", z: "wartet" },
  { id: "regeln", name: "Wer liest mit?", z: "auge" }];
const LEER = { alle: "Noch keine Nachrichten", mail: "Noch keine E-Mails", telegram: "Noch nichts über Telegram", familie: "Noch nichts von Mama und Papa", umfrage: "Gerade keine Umfrage",
  gesendet: "Du hast noch nichts geschickt", entwuerfe: "Keine Entwürfe", wartet: "Nichts wartet auf Mama oder Papa" };
const STAND = { wartet: "Wartet auf Eltern", sendet: "Geht gerade raus", fehler: "Noch nicht rausgegangen", abgelehnt: "Nicht gesendet", gesendet: "Gesendet" };

/** Wer liest mit? Ein Satz je Unterhaltung, passend zu dem, was der Server den Eltern wirklich gibt. */
const einsichtText = (f) => ({ lesen: "Mama und Papa können das lesen", absender: "Mama und Papa sehen nur, mit wem du schreibst", eltern: "Das ist deine Unterhaltung mit Mama oder Papa", familie: "Das ist zwischen dir und deinen Eltern" })[f.einsicht] || "";

export default {
  symbol: "📨",
  oeffne(box, api) {
    box.className = "overlay b-wurzel postfach";
    let d = null, z = { fach: "alle", zone: "liste", wahl: 0, suche: "", lesen: null, teil: "", nr: 0 }, eintraege = [], stimme = false;
    let kind = null, dialog = null, editor = null, sucher = null, timer = 0, vorschauNr = 0, vorschauUhr = 0, zu = false, letzteDaten = "";
    const faden = new Map();                                        /* id -> geladene Unterhaltung */
    stimmeAn().then((ja) => { stimme = ja; }).catch(() => {});

    const zaehler = el("div", { class: "pf-stand" }), faecher = el("nav", { class: "pf-faecher", "aria-label": "Fächer" }), listenKopf = el("div", { class: "pf-listenkopf" });
    const liste = el("div", { class: "pf-liste", "data-rollt": "" }), leser = el("article", { class: "pf-leser" }), fuss = el("div", { class: "pf-hilfe" }), tasten = el("div", { class: "pf-tastenplatz" });
    const flaeche = el("div", { class: "pf-flaeche" }, faecher, el("section", { class: "pf-mitte-spalte" }, listenKopf, liste), leser);
    const kopf = el("h1", { text: "Nachrichten" });
    const seite = el("div", { class: "pf-seite" }, el("div", { class: "pf-kopf" }, kopf, zaehler), flaeche, tasten, fuss);
    box.replaceChildren(seite);
    liste.append(el("div", { class: "b-warten", text: "Einen Moment …" }));

    const fehler = (f) => { api.hinweis(f.message, 5000); ton("fehler"); };
    const dialogZu = () => { const alt = dialog; dialog = null; alt?.schliesse(); };

    /* ---------------------------------------------------------------- Laden */
    async function laden() {
      const neu = await api.hole("/api/postfach?suche=" + encodeURIComponent(z.suche));
      if (zu || neu.suche !== z.suche.slice(0, 60)) return false;
      const roh = JSON.stringify(neu);
      if (roh === letzteDaten) return false;
      letzteDaten = roh;
      d = neu;
      return true;
    }
    async function holeFaden(id) {
      const f = await api.hole("/api/postfach/faden?id=" + encodeURIComponent(id));
      faden.set(id, f);
      return f;
    }
    /** Nach dem Senden, nach „gelesen“ und alle 15 Sekunden: neuer Stand, Auswahl und Rollweg bleiben */
    async function auffrischen() {
      if (!(await laden()) || zu) return;
      const id = z.lesen?.id;
      if (id) {
        const unten = nachrichtenFeld() && nachrichtenFeld().scrollHeight - nachrichtenFeld().scrollTop - nachrichtenFeld().clientHeight < 40;
        const neu = await holeFaden(id).catch(() => null);
        if (zu || !neu || z.lesen?.id !== id) return;
        const mehr = neu.anzahl !== z.lesen.anzahl;
        if (JSON.stringify(neu) !== JSON.stringify(z.lesen)) { z.lesen = neu; if (z.teil !== "knoepfe") z.nr = Math.min(z.nr, neu.nachrichten.length - 1); leserBauen(neu, true, unten && mehr); }
        if (neu.ungelesen) gelesen(neu);
      } else for (const k of [...faden.keys()]) faden.delete(k);
      zeigen();
    }
    const gelesen = (f) => api.sende("/api/postfach/gelesen", { id: f.id }).then(auffrischen).catch(protokoll("/api/postfach/gelesen"));

    /* ---------------------------------------------------------------- Fächer */
    const sichtbareFaecher = () => FAECHER.filter((f) => (f.id === "mail" ? d.arten.mail || d.faeden.some((x) => x.art === "mail") : f.id === "telegram" ? d.arten.telegram
      : f.id === "umfrage" ? d.faeden.some((x) => x.art === "umfrage") : f.id === "entwuerfe" ? kannSchreiben() || d.entwuerfe.length : f.id === "wartet" ? d.darf.mail || d.faeden.some((x) => x.wartet) : true));
    const kannSchreiben = () => d.empfaenger.length > 0 || d.darf.mail;
    const anzahl = (f) => (f.id === "entwuerfe" ? d.entwuerfe.length : f.id === "wartet" ? d.faeden.filter((x) => x.wartet).length
      : f.id === "alle" ? d.faeden.reduce((s, x) => s + x.ungelesen, 0) : f.art ? d.faeden.filter((x) => x.art === f.art).reduce((s, x) => s + x.ungelesen, 0) : 0);
    function faecherZeigen() {
      const da = sichtbareFaecher();
      if (!da.some((f) => f.id === z.fach)) z.fach = "alle";
      faecher.replaceChildren(kannSchreiben() ? zKnopf("entwurf", "Neue Nachricht", () => neu(), "pf-neu") : "", ...da.map((f) => {
        const n = anzahl(f), k = waehlbar(el("div", { class: `pf-fach${f.art ? " pf-art-" + f.art : ""}${f.id === z.fach ? " aktiv" : ""}`, "data-fach": f.id }, zeichen(f.z), el("span", { text: f.name }), n ? el("b", { text: String(n) }) : null), () => { z.fach = f.id; z.zone = "liste"; z.wahl = 0; ton("ok"); zeigen(); });
        return k;
      }));
      if (z.zone !== "faecher") return;
      const k = z.neu && faecher.querySelector(".pf-neu") || faecher.querySelector(`[data-fach="${z.fach}"]`);
      k.classList.add("gewaehlt");
    }

    /* ---------------------------------------------------------------- Liste */
    function eintraegeVon(fach) {
      if (fach === "entwuerfe") return d.entwuerfe.map((e) => ({ id: e.id, entwurf: e, art: { adresse: "mail" }[e.an.art] || e.an.art || "", name: anName(e), betreff: e.betreff, vorschau: e.text.trim().slice(0, 110) || (e.bilder.length ? "Bild" : "Noch leer"), zeit: e.zeit }));
      if (fach === "regeln") return regelEintraege();
      if (fach === "gesendet") return d.faeden.filter((f) => f.raus).map((f) => ({ ...f, vorschau: f.raus.text, zeit: f.raus.zeit, ungelesen: 0, stand: f.raus.stand })).sort((a, b) => b.zeit.localeCompare(a.zeit));
      if (fach === "wartet") return d.faeden.filter((f) => f.wartet).map((f) => ({ ...f, vorschau: f.raus?.text || f.vorschau, stand: "wartet" }));
      const art = FAECHER.find((f) => f.id === fach)?.art;
      return d.faeden.filter((f) => !art || f.art === art).map((f) => ({ ...f, stand: f.wartet ? "wartet" : f.raus?.stand === "abgelehnt" && f.raus.zeit === f.zeit ? "abgelehnt" : "" }));
    }
    const anName = (e) => (e.an.art === "adresse" ? e.an.name || e.an.adresse || "Neue Adresse" : d.empfaenger.find((x) => x.art === e.an.art && x.id === e.an.id)?.name || "Noch niemand");
    const regelEintraege = () => [
      d.arten.mail ? { id: "r-mail", art: "mail", name: "E-Mail", vorschau: d.regeln.einsicht === "alles" ? "Eltern können mitlesen" : "Eltern sehen nur den Namen", regel: [
        d.regeln.einsicht === "alles" ? "Mama und Papa können deine E-Mails lesen, die ankommen und die du schreibst." : "Mama und Papa sehen, mit wem du E-Mails schreibst und wann. Was darin steht, sehen sie nicht.",
        d.regeln.freigabe === "jede" ? "Jede E-Mail von dir schauen sie kurz an, bevor sie rausgeht." : "An deine Kontakte schreibst du ohne Prüfung. Nur E-Mails an neue Adressen lesen sie vorher.",
        "E-Mails von Unbekannten bekommen zuerst Mama und Papa. So kommt kein Unsinn bei dir an."] } : null,
      d.arten.telegram ? { id: "r-telegram", art: "telegram", name: "Telegram", vorschau: "Steht bei jedem Kontakt dabei", regel: ["Bei jeder Unterhaltung steht oben, ob Mama und Papa mitlesen können.", ...[...new Set(d.faeden.filter((f) => f.art === "telegram" && f.einsicht !== "eltern").map((f) => `${f.name}: ${f.einsicht === "lesen" ? "sie können mitlesen" : "sie sehen nur, dass ihr schreibt"}.`))].slice(0, 12)] } : null,
      { id: "r-familie", art: "familie", name: "Familie und Umfragen", vorschau: "Zwischen dir und deinen Eltern", regel: ["Was du Mama und Papa schreibst oder bei einer Umfrage antwortest, bekommen nur sie."] },
      { id: "r-entwurf", art: "", name: "Entwürfe", vorschau: "Sieht nur du", regel: ["Was du noch nicht abgeschickt hast, zeigt der Fernseher deinen Eltern nicht."] }].filter(Boolean);

    function zeileBauen(e, i) {
      const stand = e.stand && e.stand !== "gesendet" ? STAND[e.stand] : "";
      const k = waehlbar(el("div", { class: `pf-zeile${e.ungelesen ? " neu" : ""}`, "data-id": e.id }, e.art ? artMarke(e.art) : el("span", { class: "pf-art" }, zeichen("entwurf")),
        el("div", { class: "pf-zeile-text" },
          el("div", { class: "pf-z1" }, el("b", { text: e.name }), e.ungelesen ? el("i", { class: "pf-neu-zahl", text: e.ungelesen > 1 ? `${e.ungelesen} neu` : "neu" }) : null, el("time", { text: wann(e.zeit) })),
          e.betreff && e.art !== "umfrage" ? el("div", { class: "pf-z2", text: e.betreff }) : null,
          e.art === "umfrage" ? el("div", { class: "pf-z2", text: e.betreff }) : null,
          el("div", { class: "pf-z3" }, e.art ? artName(e.art) : null, stand ? el("span", { class: "pf-standmarke " + e.stand, text: stand }) : el("span", { text: e.gesperrt ? "Lesen geht nach der Sperrzeit" : e.vorschau })))), () => { z.zone = "liste"; z.wahl = i; oeffnen(); });
      return k;
    }
    function zeigen() {
      if (zu || kind) return;
      const vorher = eintraege[z.wahl]?.id;
      eintraege = eintraegeVon(z.fach).slice(0, ZEILEN_MAX);
      const wieder = vorher && !z.frisch ? eintraege.findIndex((e) => e.id === vorher) : -1;
      z.frisch = false;
      z.wahl = wieder >= 0 && z.wahl >= 0 ? wieder : Math.max(z.wahl < 0 ? -1 : 0, Math.min(z.wahl, eintraege.length - 1));
      faecherZeigen();
      const f = FAECHER.find((x) => x.id === z.fach);
      const suchfeld = waehlbar(el("div", { class: "pf-suchfeld" + (z.suche ? " an" : "") }, zeichen("suche"), el("span", { text: z.suche ? `„${z.suche}“` : "Suchen" })), () => suchen());
      listenKopf.replaceChildren(el("h2", { text: f.name }), z.fach === "regeln" || z.fach === "entwuerfe" || (!d.faeden.length && !z.suche) ? "" : suchfeld);
      const roll = liste.scrollTop;
      liste.replaceChildren(...(d.spaeter && ["alle", "telegram"].includes(z.fach) ? [el("p", { class: "pf-spaeter", text: `${d.spaeter === 1 ? "Eine neue Nachricht wartet" : d.spaeter + " neue Nachrichten warten"} bis nach der Sperrzeit.` })] : []),
        ...(eintraege.length ? eintraege.map(zeileBauen) : [el("div", { class: "pf-leer" }, zeichen(z.suche ? "suche" : f.z), el("b", { text: z.suche ? "Nichts gefunden" : LEER[z.fach] }), z.suche ? el("p", { text: "Probier ein anderes Wort." }) : null)]));
      liste.scrollTop = roll;
      zaehler.textContent = d.telegram.aktiv && d.telegram.grenze ? `Telegram heute: ${d.telegram.gesendet} von ${d.telegram.grenze}${d.telegram.vip_bis ? ` · VIP bis ${d.telegram.vip_bis}` : ""}` : "";
      flaeche.classList.toggle("liest", Boolean(z.lesen));
      markieren();
    }
    function markieren() {
      for (const k of [...faecher.children, ...liste.children, ...listenKopf.children]) k.classList?.remove("gewaehlt", "offen");
      if (z.lesen) { liste.querySelector(`[data-id="${CSS.escape(z.lesen.id)}"]`)?.classList.add("offen"); lesenMarkieren(); return hilfeZeigen(); }
      if (z.zone === "faecher") (z.neu && faecher.querySelector(".pf-neu") || faecher.querySelector(`[data-fach="${z.fach}"]`)).classList.add("gewaehlt");
      else if (z.wahl < 0) listenKopf.querySelector(".pf-suchfeld")?.classList.add("gewaehlt");
      else {
        const k = liste.querySelectorAll(".pf-zeile")[z.wahl];
        if (!k && !eintraege.length) { const s = listenKopf.querySelector(".pf-suchfeld"); if (s) { z.wahl = -1; s.classList.add("gewaehlt"); } else { z.zone = "faecher"; z.neu = false; return markieren(); } }
        if (k) { k.classList.add("gewaehlt"); insBild(liste, k); }
      }
      const e = z.zone === "liste" && z.wahl >= 0 ? eintraege[z.wahl] : eintraege[0];
      vorschau(e);
      hilfeZeigen();
    }
    function insBild(rollt, k) {
      const a = k.getBoundingClientRect(), b = rollt.getBoundingClientRect(), rand = b.height * 0.05;
      if (a.top < b.top + rand) rollt.scrollTop -= b.top + rand - a.top; else if (a.bottom > b.bottom - rand) rollt.scrollTop += a.bottom - b.bottom + rand;
    }
    function hilfeZeigen() {
      fuss.replaceChildren(z.lesen ? (z.teil === "knoepfe" ? hilfe(["← →", "wählen"], ["↑", "Nachrichten"], ["OK", "drücken"], ["STOP", "zurück"]) : hilfe(["↑ ↓", "lesen"], ["OK", nachrichtHilfe()], ["STOP", "zurück"]))
        : z.zone === "faecher" ? hilfe(["↑ ↓", "Fach wählen"], ["→", "zu den Nachrichten"], ["STOP", "schließen"]) : hilfe(["↑ ↓", "blättern"], ["OK", "öffnen"], ["←", "Fächer"], ["STOP", "schließen"]));
    }

    /* ---------------------------------------------------------------- Lesebereich */
    /** Nur ansehen: Die Unterhaltung kommt nach kurzer Ruhe, damit schnelles Blättern den Pi nicht aufhält */
    function vorschau(e) {
      clearTimeout(vorschauUhr);
      const nr = ++vorschauNr;
      if (!e) { leser.replaceChildren(); return; }
      if (e.regel) return regelZeigen(e);
      if (e.entwurf) return entwurfZeigen(e.entwurf);
      const da = faden.get(e.id);
      if (da) return leserBauen(da, false);
      vorschauUhr = setTimeout(() => holeFaden(e.id).then((f) => { if (nr === vorschauNr && !z.lesen && !zu) leserBauen(f, false); }).catch((f) => { if (nr === vorschauNr) leser.replaceChildren(el("p", { class: "pf-leer", text: f.message })); }), VORSCHAU_MS);
    }
    const regelZeigen = (e) => leser.replaceChildren(el("div", { class: "pf-leserkopf" }, el("h1", { text: e.name })), el("div", { class: "pf-regeln" }, ...e.regel.map((s) => el("p", { text: s }))));
    const entwurfZeigen = (e) => leser.replaceChildren(el("div", { class: "pf-leserkopf" }, el("h1", { text: e.betreff || "Ohne Betreff" }), el("div", { class: "pf-mit" }, el("span", { text: "An " + anName(e) }))),
      el("div", { class: "pf-regeln" }, el("p", { class: "pf-text", text: e.text || "Noch leer" }), ...e.bilder.map((b) => el("img", { class: "pf-bildchen", src: "/api/postfach/bild?datei=" + encodeURIComponent(b), alt: "" }))));
    const nachrichtenFeld = () => leser.querySelector(".pf-verlauf");
    const anlagen = (n) => [...(n.medium && n.medium.art !== "sticker" && n.medium.datei ? [{ art: n.medium.art, quelle: "/medien/" + n.medium.datei, datei: n.medium.art === "foto" ? n.medium.datei : "", text: n.text, name: mediumName(n.medium) }] : []),
      ...(n.bilder || []).map((b) => ({ art: "foto", quelle: "/api/post/bild?datei=" + encodeURIComponent(b), text: "", name: "Bild" }))];

    function nachrichtBauen(n, f, i) {
      const raus = n.richtung === "raus", bilder = anlagen(n), fertig = raus && (n.stand === "abgelehnt" || n.stand === "wartet" || n.stand === "fehler" || n.stand === "sendet");
      return waehlbar(el("div", { class: `pf-nachricht pf-ring ${raus ? "raus" : "rein"}${n.stand === "neu" ? " neu" : ""}` },
        el("div", { class: "pf-n-kopf" }, el("b", { text: raus ? "Du" : n.von || f.name }), el("time", { text: wann(n.zeit, true) })),
        n.betreff && f.art === "mail" && i > 0 && ohneRe(n.betreff) !== ohneRe(f.betreff) ? el("div", { class: "pf-n-betreff", text: n.betreff }) : null,
        n.medium?.art === "sticker" ? el("img", { class: "pf-sticker", src: `/icons/${n.medium.code}.png`, alt: "Sticker" }) : null,
        n.warnung ? el("p", { class: "pf-warnung", text: n.warnung }) : null,
        n.text && f.art !== "umfrage" ? el("div", { class: "pf-text", text: n.text }) : null,
        bilder.length ? el("div", { class: "pf-anlagen" }, ...bilder.map((b) => (b.art === "foto" ? mitErsatz(el("img", { class: "pf-bildchen", src: b.quelle, alt: b.name, loading: "lazy" })) : el("span", { class: "pf-klang" }, zeichen(b.art === "video" ? "filme" : "laut"), el("span", { text: b.name }))))) : null,
        n.nicht_gespeichert?.length ? el("p", { class: "pf-klein", text: `Nicht geöffnet: ${n.nicht_gespeichert.join(", ")}` }) : null,
        n.reaktion ? el("span", { class: "pf-reaktion", text: n.reaktion }) : null,
        raus ? el("div", { class: "pf-n-stand" + (fertig ? " " + n.stand : "") }, zeichen(n.stand === "gesendet" ? "haken" : n.stand === "abgelehnt" ? "weg" : "wartet"), el("span", { text: n.standtext || STAND[n.stand] || "Gesendet" })) : null,
        n.grund && n.stand === "abgelehnt" ? el("p", { class: "pf-grund", text: `Mama oder Papa schreiben: „${n.grund}“` }) : null), () => { if (z.lesen) { z.teil = "text"; z.nr = i; lesenMarkieren(); nachrichtOk(); } });
    }
    const ohneRe = (s) => String(s || "").replace(/^((re|aw|fwd?|wg):\s*)+/i, "").trim();
    const mitErsatz = (b) => { b.addEventListener("error", () => b.replaceWith(el("span", { class: "pf-klang" }, zeichen("bild"), el("span", { text: "Bild nicht mehr da" })))); return b; };

    function leserBauen(f, offen, nachUnten = !offen) {
      const roll = nachrichtenFeld()?.scrollTop || 0;
      const kopfzeile = el("div", { class: "pf-leserkopf" }, el("h1", { text: f.art === "umfrage" ? f.betreff : f.art === "mail" || f.art === "familie" ? ohneRe(f.betreff) || f.name : f.name }),
        el("div", { class: "pf-mit" }, f.symbol ? bild(f.symbol) : null, artName(f.art), el("span", { text: f.art === "mail" ? (f.name === f.adresse ? f.adresse : `${f.name} · ${f.adresse}`) : f.art === "umfrage" ? f.name : f.betreff ? `von ${f.name}` : f.gruppe ? "Gruppe" : "" })),
        el("div", { class: "pf-einsicht" }, zeichen("auge"), el("span", { text: einsichtText(f) })));
      const knoepfe = offen ? knoepfeFuer(f) : [];
      const inhalt = f.gesperrt ? [el("p", { class: "pf-leer", text: "Nach der Sperrzeit kannst du lesen und antworten." })] : f.art === "umfrage" ? [] : f.nachrichten.length ? f.nachrichten.map((n, i) => nachrichtBauen(n, f, i)) : [el("p", { class: "pf-leer", text: "Noch nichts geschrieben." })];
      if (f.art === "umfrage") inhalt.push(...f.antworten.map((a) => el("div", { class: "pf-option" + (a === f.antwort ? " meine" : "") }, zeichen(a === f.antwort ? "haken" : ""), el("span", { text: a }))).filter(() => !offen || !f.offen));
      leser.replaceChildren(kopfzeile, el("div", { class: "pf-verlauf" }, ...inhalt), offen ? el("div", { class: "pf-knoepfe" + (f.art === "umfrage" ? " pf-umfrage" : "") }, ...knoepfe) : "");
      const v = nachrichtenFeld();
      if (nachUnten) { const letzte = v.querySelector(".pf-nachricht:last-of-type"); v.scrollTop = letzte && letzte.offsetHeight > v.clientHeight ? letzte.offsetTop - v.offsetTop - 12 : v.scrollHeight; } else v.scrollTop = roll;
    }

    function knoepfeFuer(f) {
      if (f.gesperrt) return [];
      if (f.art === "umfrage") return f.offen ? f.antworten.map((a, i) => zKnopf("", a, () => umfrageAntwort(f, i))) : [];
      const letzteRaus = [...f.nachrichten].reverse().find((n) => n.richtung === "raus"), aus = [], nochmal = letzteRaus?.stand === "abgelehnt" && d.darf.mail;
      if (nochmal) aus.push(zKnopf("entwurf", "Noch einmal schreiben", () => ueberarbeiten(letzteRaus), "pf-haupt"));
      if (f.darf_antworten) {
        if (f.art !== "telegram" || f.eigene_texte) aus.push(zKnopf("entwurf", "Antworten", () => antworten(f), nochmal ? "" : "pf-haupt"));
        if (fertige(f).length) aus.push(zKnopf("haken", "Fertige Antwort", () => fertigeAntwort(f)));
        if (f.art === "telegram") {
          const bitte = (oeffner, ...a) => () => { ton("ok"); dialog = oeffner(seite, dialogZu, ...a); };
          if (!f.gruppe && d.telegram.sprache) aus.push(zKnopf("mikro", "Sprechen", bitte(sprachnachricht, f.name, f.chat, { hinweis: api.hinweis, fertig: gesendet })));
          if (d.telegram.bild) aus.push(zKnopf("belohnung", "Sticker", bitte(sticker, f.name, f.chat, sendeDirekt)));
          if (d.telegram.bild && !f.gruppe) aus.push(zKnopf("bild", "Foto", bitte(foto, f.name, f.chat, sendeDirekt)));
          const rein = [...f.nachrichten].reverse().find((n) => n.richtung === "rein" && n.mid);
          if (d.telegram.reaktionen?.length && !f.gruppe && rein) aus.push(zKnopf("welt", "Reagieren", bitte(reaktion, rein.text || mediumName(rein.medium || {}), f.chat, d.telegram.reaktionen, sendeDirekt)));
        }
      }
      if (stimme && f.nachrichten.some((n) => n.richtung === "rein" && n.text)) aus.push(zKnopf("laut", "Vorlesen", () => vorlesen([...f.nachrichten].reverse().find((n) => n.richtung === "rein" && n.text).text)));
      return aus;
    }
    const knopfListe = () => [...leser.querySelectorAll(".pf-knoepfe [data-f]")], textListe = () => [...leser.querySelectorAll(".pf-nachricht")];
    function lesenMarkieren() {
      const ks = knopfListe(), ts = textListe();
      if (z.teil === "knoepfe" && !ks.length) { z.teil = "text"; z.nr = ts.length - 1; }
      if (z.teil === "text" && !ts.length && ks.length) { z.teil = "knoepfe"; z.nr = 0; }
      const aktiv = (z.teil === "knoepfe" ? ks : ts)[z.nr = Math.max(0, Math.min(z.nr, (z.teil === "knoepfe" ? ks : ts).length - 1))];
      leser.querySelectorAll(".gewaehlt").forEach((k) => k !== aktiv && k.classList.remove("gewaehlt"));
      aktiv?.classList.add("gewaehlt");
      hilfeZeigen();
      return aktiv;
    }
    async function oeffnen(id = "") {
      const e = id ? { id } : eintraege[z.wahl];
      if (!e) return;
      if (e.regel) return;
      if (e.entwurf) { ton("ok"); return schreibe(e.entwurf, e.entwurf.faden ? "Antwort weiterschreiben" : "Entwurf"); }
      ton("ok");
      let f = faden.get(e.id);
      if (!f) try { f = await holeFaden(e.id); } catch (x) { return fehler(x); }
      if (zu) return;
      clearTimeout(vorschauUhr); vorschauNr++;
      z.lesen = f; z.teil = "knoepfe"; z.nr = 0;
      flaeche.classList.add("liest");
      leserBauen(f, true, true);
      const v = nachrichtenFeld(), letzte = textListe().at(-1);
      if (letzte && letzte.offsetHeight > v.clientHeight) { z.teil = "text"; z.nr = textListe().length - 1; }     /* lange Nachricht: oben anfangen zu lesen */
      zeigen();
      if (f.ungelesen) gelesen(f);
    }
    function lesenZu() {
      leseStopp();
      const id = z.lesen.id;
      z.lesen = null; z.zone = "liste";
      const i = eintraege.findIndex((e) => e.id === id);
      z.wahl = i >= 0 ? i : Math.max(0, z.wahl);
      flaeche.classList.remove("liest");
      ton("bewegen");
      markieren();
    }
    const nachrichtHilfe = () => { const n = z.lesen.nachrichten[z.nr]; return n && anlagen(n).length ? "Bild oder Ton öffnen" : stimme ? "vorlesen" : "zu den Knöpfen"; };
    function nachrichtOk() {
      const n = z.lesen.nachrichten[z.nr], da = n ? anlagen(n) : [];
      if (!n) return;
      const zeig = (a) => { dialogZu(); dialog = gross(seite, dialogZu, a, { api }); };
      ton("ok");
      if (da.length === 1) return zeig(da[0]);
      if (da.length) { dialog = auswahl(seite, dialogZu, "Was möchtest du öffnen?", da.map((a, i) => ({ text: `${a.name} ${i + 1}`, zeichen: a.art === "foto" ? "bild" : "laut", ok: () => zeig(a) }))); return; }
      if (stimme && n.text) return vorlesen(n.text);
      z.teil = "knoepfe"; z.nr = 0; lesenMarkieren();
    }
    function lesenTaste(t) {
      const ks = knopfListe(), ts = textListe(), v = nachrichtenFeld();
      if (t === "Escape" || t === "Backspace") return lesenZu();
      if (t === "Enter" || t === " ") { if (z.teil === "knoepfe") ks[z.nr]?.__ok?.(); else nachrichtOk(); return; }
      if (!/^Arrow|^Page/.test(t)) return;
      const hoch = t === "ArrowUp" || t === "PageUp";
      if (t === "ArrowLeft" || t === "ArrowRight") {
        const nr = z.nr + (t === "ArrowLeft" ? -1 : 1);
        if (z.teil !== "knoepfe" || !ks[nr]) { ton("anschlag"); if (z.teil === "knoepfe" && ks[z.nr]) stoss(ks[z.nr], t === "ArrowLeft" ? -1 : 1, 0); return; }
        z.nr = nr; ton("bewegen"); lesenMarkieren(); return;
      }
      if (z.teil === "knoepfe") {                                                       /* die Knöpfe können zwei Reihen haben (lange Umfragen) */
        const nah = ks.map((k, i) => ({ i, w: (k.offsetTop - ks[z.nr].offsetTop) * (hoch ? -1 : 1), q: Math.abs(k.offsetLeft - ks[z.nr].offsetLeft) })).filter((k) => k.w > 4).sort((a, b) => a.w - b.w || a.q - b.q)[0];
        if (nah) { z.nr = nah.i; ton("bewegen"); lesenMarkieren(); return; }
        if (!hoch || !ts.length) return ton("anschlag");
        z.teil = "text"; z.nr = ts.length - 1; ton("bewegen"); insBildLang(v, lesenMarkieren(), true); return;
      }
      const k = ts[z.nr];
      if (!k) return ton("anschlag");
      const a = k.getBoundingClientRect(), b = v.getBoundingClientRect(), schritt = b.height * 0.55;
      if (hoch && a.top < b.top - 4) { v.scrollTop -= Math.min(schritt, b.top - a.top + 12); return ton("bewegen"); }
      if (!hoch && a.bottom > b.bottom + 4) { v.scrollTop += Math.min(schritt, a.bottom - b.bottom + 12); return ton("bewegen"); }
      const nr = z.nr + (hoch ? -1 : 1);
      if (ts[nr]) { z.nr = nr; ton("bewegen"); insBildLang(v, lesenMarkieren(), hoch); } else if (!hoch && ks.length) { z.teil = "knoepfe"; z.nr = 0; ton("bewegen"); lesenMarkieren(); } else ton("anschlag");
    }
    /** Eine Nachricht ins Bild: von oben kommend ihr Anfang, von unten kommend ihr Ende */
    function insBildLang(v, k, vonUnten) {
      const a = k.getBoundingClientRect(), b = v.getBoundingClientRect();
      if (a.height > b.height) v.scrollTop += vonUnten ? a.bottom - b.bottom + 12 : a.top - b.top - 12;
      else if (a.top < b.top) v.scrollTop -= b.top - a.top + 12; else if (a.bottom > b.bottom) v.scrollTop += a.bottom - b.bottom + 12;
    }

    /* ---------------------------------------------------------------- Antworten und Schreiben */
    const fertige = (f) => (f.art === "familie" ? d.fertig : d.telegram.antworten || []);
    function schreibe(entwurf, titel) {
      leseStopp();
      seite.classList.add("verdeckt");
      const woher = z.lesen?.id;
      const wieder = () => { editor = null; if (zu) return; seite.classList.remove("verdeckt"); faden.clear(); auffrischen().catch(fehler).then(() => !zu && zeigen()); };
      editor = schreiben(box, { api, daten: d, entwurf, titel, zu: wieder, oeffne: (id) => { wieder(); oeffnen(id); }, fertig: (a) => { wieder(); gesendet(a, woher); } });
    }
    const neu = () => { ton("ok"); schreibe({}, "Neue Nachricht"); };
    function antworten(f) {
      const offen = d.entwuerfe.find((e) => e.faden && e.faden === f.id);                             /* angefangene Antwort weiterschreiben */
      schreibe(offen || { an: f.art === "mail" ? { art: "mail", id: f.kontakt } : f.art === "familie" ? { art: "familie", id: "0" } : { art: "telegram", id: f.chat }, faden: f.id }, `Antwort an ${f.name}`);
    }
    async function ueberarbeiten(n) {
      try { const a = await api.sende("/api/postfach/ueberarbeiten", { id: n.id }); schreibe(a.entwurf, "Noch einmal schreiben"); } catch (e) { fehler(e); }
    }
    let laeuft = false;
    const einmal = async (tun) => { if (laeuft) return; laeuft = true; try { await tun(); } catch (e) { fehler(e); } finally { laeuft = false; } };
    function gesendet(a) {
      dialogZu();
      api.hinweis(a.meldung || "Gesendet ✔", 5000);
      const id = a.faden || z.lesen?.id;
      faden.delete(id);
      laden().then(() => { z.fach = d.faeden.some((f) => f.id === id && eintraegeVon(z.fach).some((e) => e.id === id)) ? z.fach : "alle"; zeigen(); return id && oeffnen(id); }).catch(fehler);
    }
    const sendeDirekt = (pfad, daten) => api.sende(pfad, daten).then((a) => { ton("sieg"); gesendet(a); }, fehler);
    function fertigeAntwort(f) {
      ton("ok");
      dialog = auswahl(seite, dialogZu, `Antwort an ${f.name}`, fertige(f).map((text) => ({ text, ok: () => einmal(async () => {
        if (f.art === "familie") return void (await sendeDirekt("/api/postfach/antwort", { text, faden: f.id.slice(4) }));
        if (f.art === "telegram") return void (await sendeDirekt("/api/telegram/senden", { text, chat: f.chat }));
        const e = await api.sende("/api/postfach/entwurf", { an: { art: "mail", id: f.kontakt }, text, faden: f.id });
        await sendeDirekt("/api/postfach/senden", { id: e.entwurf.id });
      }) })), { hinweis: f.art === "mail" && d.regeln.freigabe === "jede" ? "Mama oder Papa schauen kurz drüber." : "" });
    }
    const umfrageAntwort = (f, wahl) => einmal(async () => {
      const a = await api.sende("/api/umfrage", { nr: f.nr, wahl });
      ton("sieg"); api.hinweis("Danke! Deine Antwort ist unterwegs.", 4000);
      faden.delete(f.id);
      z.lesen = await holeFaden(f.id); z.teil = "text"; z.nr = 0;
      leserBauen(z.lesen, true); await laden(); zeigen();
    });

    /* ---------------------------------------------------------------- Suche */
    function suchen() {
      ton("ok");
      let uhr = 0;
      const los = () => { clearTimeout(uhr); uhr = setTimeout(() => laden().then((neu_) => { if (neu_) { z.frisch = true; zeigen(); suchfeldZeigen(); } }).catch(fehler), 350); };
      const suchfeldZeigen = () => { const k = listenKopf.querySelector(".pf-suchfeld"); if (!k || !sucher) return; k.classList.add("an", "gewaehlt"); k.lastChild.replaceChildren(document.createTextNode(z.suche), el("i", { class: "pf-schreibmarke" })); };
      sucher = schreibtastatur({ text: z.suche, art: "zeile", max: 60, ton, geaendert: (text) => { z.suche = text; suchfeldZeigen(); los(); }, fertig: () => {
        sucher = null; seite.classList.remove("sucht"); tasten.replaceChildren(); z.suche = z.suche.trim();
        z.wahl = z.suche && eintraege.length ? 0 : -1; laden().catch(fehler).then(() => zeigen());
      } });
      seite.classList.add("sucht");
      tasten.replaceChildren(sucher.knoten);
      suchfeldZeigen();
      fuss.replaceChildren(hilfe(["Pfeile", "Buchstabe wählen"], ["OK", "schreiben"], ["STOP", "fertig"]));
    }

    /* ---------------------------------------------------------------- Tasten der Übersicht */
    function uebersichtTaste(t) {
      if (t === "Escape" || t === "Backspace") {
        if (z.suche) { z.suche = ""; z.wahl = 0; ton("bewegen"); laden().catch(fehler).then(() => zeigen()); return true; }
        return false;                                                                       /* schließt das Postfach */
      }
      if (t === "Enter" || t === " ") {
        if (z.zone === "faecher") { if (z.neu) neu(); else { z.zone = "liste"; ton("ok"); markieren(); } } else if (z.wahl < 0) suchen(); else oeffnen();
        return true;
      }
      if (t === "F21") { if (kannSchreiben()) neu(); return true; }
      if (!/^Arrow|^Page/.test(t)) return !/^F\d/.test(t) && t !== "0";
      const d_ = { ArrowUp: -1, ArrowDown: 1, PageUp: -5, PageDown: 5 }[t] || 0;
      if (z.zone === "faecher") {
        if (t === "ArrowRight") { z.zone = "liste"; z.neu = false; z.wahl = Math.max(0, z.wahl); ton("bewegen"); markieren(); return true; }
        const da = sichtbareFaecher(), i = z.neu ? -1 : da.findIndex((f) => f.id === z.fach), n = Math.min(da.length - 1, i + d_);
        if (!d_ || n === i || n < (kannSchreiben() ? -1 : 0)) { ton("anschlag"); return true; }
        z.neu = n < 0;
        if (n >= 0) { z.fach = da[n].id; z.wahl = 0; z.frisch = true; liste.scrollTop = 0; }
        ton("bewegen"); zeigen();
        return true;
      }
      if (t === "ArrowLeft") { z.zone = "faecher"; z.neu = false; ton("bewegen"); markieren(); return true; }
      if (t === "ArrowRight") { if (z.wahl >= 0 && eintraege[z.wahl] && !eintraege[z.wahl].regel) oeffnen(); else ton("anschlag"); return true; }
      const oben = listenKopf.querySelector(".pf-suchfeld") ? -1 : 0, n = Math.max(oben, Math.min(eintraege.length - 1, z.wahl + d_));
      if (n === z.wahl) { ton("anschlag"); return true; }
      z.wahl = n; ton("bewegen"); markieren();
      return true;
    }

    /* ---------------------------------------------------------------- Los */
    rettungHolen(api).then(laden).then(async () => {
      if (zu) return;
      if (d.stufe === "klein") {
        const { klein } = await import("../postfach-klein.js");
        if (zu) return;
        kind = klein(box, { api, daten: d, holeFaden, stimme: await stimmeAn(), schliessen: api.schliessen });
        return;
      }
      if (!d.faeden.length) { z.zone = "faecher"; z.neu = kannSchreiben(); }                   /* leeres Postfach: gleich bei „Neue Nachricht“ */
      zeigen();
      if (/^(mail|tg|fam|umf):/.test(api.start || "")) oeffnen(api.start);
    }).catch((f) => { liste.replaceChildren(el("div", { class: "pf-leer" }, el("b", { text: f.message || "Gerade geht es nicht." }), el("p", { text: "Ich versuche es gleich noch einmal." }))); });
    timer = setInterval(() => {
      if (document.hidden || dialog || editor || sucher) return;
      if (kind) return kind.auffrischen();
      const erst = !d;
      (erst ? laden().then(zeigen) : auffrischen()).catch(protokoll("/api/postfach"));
    }, AUFFRISCHEN_MS);

    return {
      taste(t) {
        if (kind) return kind.taste(t);
        if (editor) return editor.taste(t);
        if (dialog) return dialog.taste(t);
        if (sucher) return sucher.taste(t);
        if (!d) return t !== "Escape" && t !== "Backspace";
        if (z.lesen) { lesenTaste(t); return t !== "0"; }
        return uebersichtTaste(t);
      },
      ungestoert: () => Boolean(editor || sucher || dialog),
      sprechTaste: (t) => Boolean(editor?.sprechTaste(t)) || (Boolean(sucher) && t !== "0"),
      schliesse() { zu = true; clearInterval(timer); clearTimeout(vorschauUhr); leseStopp(); dialogZu(); editor?.schliesse(); kind?.schliesse?.(); },
    };
  },
};
