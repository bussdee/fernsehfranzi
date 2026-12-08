/* FernsehFranzi 3.5/4.x/8.0.18 - Messenger: Gespräche je Kontakt (wie am Handy) und Mitteilungen/Erinnerungen.
 *
 * 8.0.18 neu gebaut, weil das Kind jetzt mit Freunden schreibt:
 *  - Start: „✏️ Neue Nachricht“, darunter die Gespräche (neueste/ungelesene oben, 🔵 Anzahl neu), unten „🔔 Mitteilungen“
 *    (Erinnerungen und Nachrichten von der Eltern-Seite). Oben rechts „✉️ 12 / 60 heute“ (Tagesgrenze der Eltern).
 *  - Gespräch: Sprechblasen (links rein, rechts raus), unten die Knöpfe ↩ Antworten · ⌨️ Tippen · 🎙️ Sprechen · 📸 Foto.
 *    ↑ wählt eine Nachricht mit Foto/Ton/Video (OK öffnet sie groß), ↓ zurück zu den Knöpfen.
 *  - 🎙️ Sprechen: OK startet/stoppt die Aufnahme (USB-Mikro, höchstens 60 s), dann Senden / Nochmal.
 *  - 📸 Foto: das Bild, das mit der BLAUEN Taste vom Fernseher gemacht wurde (höchstens 30 Minuten alt).
 *  Tippen: Tastatur, Enter senden, ⌫ löschen, STOP abbrechen - Pfeile bewegen keinen Cursor (Pfeile = immer Navigation).
 */
import { el, anfrageKopf } from "../gemeinsam.js";
import { kopf, ton } from "./kern.js";

function wann(iso) {
  const d = new Date(iso), heute = new Date();
  const uhr = iso.slice(11, 16);
  if (d.toDateString() === heute.toDateString()) return uhr;
  const gestern = new Date(heute); gestern.setDate(heute.getDate() - 1);
  if (d.toDateString() === gestern.toDateString()) return `gestern ${uhr}`;
  return `${iso.slice(8, 10)}.${iso.slice(5, 7)}. ${uhr}`;
}
const MEDIEN_SYMBOL = { foto: "📷", sprache: "🎙️", musik: "🎵", video: "🎬", sticker: "😀" };
/* 8.0.57: Sticker = 3D-Bilder, die es schon als Icon gibt (web/icons) */
const STICKER = ["1f44d", "1f604", "1f973", "1f622", "2b50", "1f389", "1f48c", "1f43e", "1f680", "1f3c6", "1f91d", "2600"];
const laenge = (s_) => `${Math.floor(s_ / 60)}:${String(s_ % 60).padStart(2, "0")}`;
const medienText = (m) => (m.medium ? MEDIEN_SYMBOL[m.medium.art] + (m.medium.dauer ? ` ${laenge(m.medium.dauer)}` : "") + " " : "") + m.text;
const AUFNAHME_MAX_S = 60;
const TEXT_MAX = 300;

export default {
  symbol: "🔔",
  oeffne(box, api) {
    const { inhalt, punkte, hilfe } = kopf(box, "💬 Nachrichten", "↑ ↓ wählen · OK öffnen · STOP zurück");
    box.classList.add("messenger");
    let tg = { aktiv: false, antworten: [], gespraeche: [], gesendet: 0, grenze: 0 }, meldungen = [], spaeter = 0;
    /* Ansicht: liste | gespraech | mitteilungen | neu | antworten | tippen | aufnahme | foto | medium | sticker */
    const z = { ansicht: "liste", wahl: 0, g: null, gWahl: -1, knopf: 0, aw: 0, text: "", aufnahme: null, medium: null, sw: 0 };

    const zaehler = () => { punkte.textContent = tg.aktiv && tg.grenze ? `✉️ ${tg.gesendet} / ${tg.grenze} heute` + (tg.vip_bis ? ` · 💎 VIP bis ${tg.vip_bis}` : "") : ""; };
    const schreibbar = () => tg.gespraeche.filter((g) => g.darf_schreiben);
    /* ohne Kontakt (Eltern-Seite, Erinnerungen) - und solche, zu denen es kein Gespräch gibt (sonst gingen sie verloren) */
    const mitteilungen = () => meldungen.filter((m) => !m.chat || !tg.gespraeche.some((g) => g.id === m.chat));

    async function laden() {
      const [d, t] = await Promise.all([api.hole("/api/meldungen"),
        api.hole("/api/telegram/gespraeche").catch(() => ({ aktiv: false, antworten: [], gespraeche: [] }))]);
      meldungen = d.meldungen || []; spaeter = d.freunde_spaeter || 0; tg = t;
      const neu = meldungen.filter((m) => !m.gesehen).map((m) => m.nr);
      if (neu.length) api.sende("/api/meldungen/gesehen", { nummern: neu }).catch(() => {});
      zaehler();
    }

    /* ---------------------------------------------------------------- Liste der Gespräche */
    const listenEintraege = () => [
      ...(tg.aktiv && schreibbar().length ? [{ neu: true }] : []),
      ...tg.gespraeche.map((g) => ({ g })),
      ...(mitteilungen().length ? [{ mitteilungen: true }] : []),
      ...(spaeter ? [{ spaeter }] : [])];
    function zeigeListe() {
      hilfe.textContent = "↑ ↓ wählen · OK öffnen · STOP zurück";
      const e = listenEintraege();
      if (!e.length) { inhalt.replaceChildren(el("div", { class: "witz", text: "Noch keine Nachrichten. 📭" })); return; }
      z.wahl = Math.max(0, Math.min(z.wahl, e.length - 1));
      const SICHTBAR = 6, oben = Math.max(0, Math.min(z.wahl - 2, e.length - SICHTBAR));
      inhalt.replaceChildren(el("div", { class: "ms-liste" }, ...e.slice(oben, oben + SICHTBAR).map((x, i) => {
        const gew = oben + i === z.wahl ? " gewaehlt" : "";
        if (x.neu) return el("div", { class: "ms-zeile ms-neu" + gew }, el("span", { class: "ms-symbol", text: "✏️" }), el("b", { text: "Neue Nachricht" }));
        if (x.mitteilungen) return el("div", { class: "ms-zeile" + gew }, el("span", { class: "ms-symbol", text: "🔔" }),
          el("div", { class: "ms-mitte" }, el("b", { text: "Mitteilungen & Erinnerungen" }), el("small", { text: mitteilungen()[0]?.text || "" })),
          el("span", { class: "ms-zeit", text: `${mitteilungen().length}` }));
        if (x.spaeter) return el("div", { class: "ms-zeile ms-still" + gew }, el("span", { class: "ms-symbol", text: "🔒" }),
          el("div", { class: "ms-mitte" }, el("b", { text: `${x.spaeter} neue von Freunden` }), el("small", { text: "Lesen kannst du sie nach der Sperrzeit." })));
        const g = x.g, letzte = g.nachrichten.at(-1);
        const vorschau = letzte ? (letzte.richtung === "raus" ? "Du: " : letzte.von ? letzte.von + ": " : "") + medienText(letzte) : (g.darf_schreiben ? "Schreib etwas!" : "");
        return el("div", { class: "ms-zeile" + (g.ungelesen ? " ungelesen" : "") + gew }, el("span", { class: "ms-symbol", text: g.symbol }),
          el("div", { class: "ms-mitte" }, el("b", { text: g.name + (g.gesperrt ? " 🔒" : "") }), el("small", { text: vorschau })),
          el("span", { class: "ms-zeit" }, letzte ? wann(letzte.zeit) : "", g.ungelesen ? el("span", { class: "ms-zahl", text: String(g.ungelesen) }) : null));
      })));
    }

    /* ---------------------------------------------------------------- Gespräch */
    const gKnoepfe = () => {
      const g = z.g;
      if (!tg.aktiv || !g?.darf_schreiben) return [];
      return [["antworten", "↩ Antworten"], ...(g.eigene_texte ? [["tippen", "⌨️ Tippen"]] : []),
              ...(tg.sprache && !g.gruppe ? [["aufnahme", "🎙️ Sprechen"]] : []), ...(tg.bild ? [["sticker", "😀 Sticker"]] : []),   /* 8.0.57 */
              ...(tg.bild && !g.gruppe ? [["foto", "📸 Foto"]] : [])];
    };
    const mitMedium = () => (z.g?.nachrichten || []).slice(-12).map((m, i, a) => ({ m, i: i + (z.g.nachrichten.length - a.length) })).filter((x) => x.m.medium?.datei);
    function oeffneGespraech(g) {
      z.g = g; z.ansicht = "gespraech"; z.gWahl = -1; z.knopf = 0;
      if (g.ungelesen) { api.sende("/api/telegram/gelesen", { chat: g.id }).catch(() => {}); g.ungelesen = 0; }
      ton("ok"); zeige();
    }
    function zeigeGespraech() {
      const g = z.g, kn = gKnoepfe(), medien = mitMedium();
      hilfe.textContent = kn.length ? "← → Knöpfe · ↑ Foto/Ton öffnen · OK · STOP zurück" : "↑ ↓ blättern · STOP zurück";
      const gewaehltMedium = z.gWahl >= 0 ? medien[z.gWahl]?.i : -1;
      const blasen = g.nachrichten.slice(-12).map((m, i, a) => {
        const nr = i + (g.nachrichten.length - a.length);
        return el("div", { class: `ms-blase ${m.richtung === "raus" ? "raus" : "rein"}${nr === gewaehltMedium ? " gewaehlt" : ""}` },
          m.von ? el("small", { class: "ms-von", text: m.von }) : null,                                       /* 8.0.57: Gruppe */
          m.medium?.art === "sticker" ? el("img", { class: "ms-sticker", src: `/icons/${m.medium.code}.png`, alt: "" })
            : el("div", { class: "ms-blase-text", text: medienText(m) }),
          el("small", { text: wann(m.zeit) + (m.medium?.datei ? " · OK öffnet" : "") }));
      });
      inhalt.replaceChildren(el("div", { class: "ms-gespraech" },
        el("div", { class: "ms-gespraech-kopf" }, el("span", { class: "ms-symbol", text: g.symbol }), el("b", { text: g.name })),
        el("div", { class: "ms-verlauf" }, ...(blasen.length ? blasen : [el("div", { class: "leise", text: "Noch nichts geschrieben." })])),
        kn.length ? el("div", { class: "knopfreihe ms-knoepfe" }, ...kn.map(([, t], i) => el("span", { class: "knopf" + (z.gWahl < 0 && i === z.knopf ? " gewaehlt" : ""), text: t })))
                  : el("div", { class: "leise", text: g.gesperrt ? "Nach der Sperrzeit kannst du lesen und antworten." : "Diesem Kontakt kannst du nicht schreiben." })));
      inhalt.querySelector(".ms-blase.gewaehlt")?.scrollIntoView({ block: "nearest" });
      const v = inhalt.querySelector(".ms-verlauf"); if (z.gWahl < 0 && v) v.scrollTop = v.scrollHeight;
    }

    /* ---------------------------------------------------------------- Senden */
    async function nachSenden(a) {
      api.hinweis(a.meldung || "Gesendet ✔"); ton("sieg");
      await laden();
      if (z.g) z.g = tg.gespraeche.find((x) => x.id === z.g.id) || z.g;
      z.ansicht = z.g ? "gespraech" : "liste"; z.gWahl = -1; z.text = ""; zeige();
    }
    const fehler = (f) => { api.hinweis(f.message, 5000); ton("fehler"); };
    async function sendeText(text) {
      try { await nachSenden(await api.sende("/api/telegram/senden", { text, chat: z.g.id })); } catch (f) { fehler(f); }
    }
    async function sendeSprache(blob) {
      try {
        const a = await fetch(`/api/telegram/sprache?chat=${z.g.id}`, { method: "POST", body: blob, headers: { ...anfrageKopf(false), "Content-Type": "application/octet-stream" } });
        const d = await a.json();
        if (!a.ok || d.ok === false) throw new Error(d.fehler || "Die Sprachnachricht ging nicht raus.");
        await nachSenden(d);
      } catch (f) { fehler(f); }
    }

    /* Antworten-Auswahl (vorbereitete Texte) */
    function zeigeAntworten() {
      hilfe.textContent = "↑ ↓ wählen · OK senden · STOP zurück";
      inhalt.replaceChildren(el("div", { class: "nachrichten-liste" }, el("p", { class: "punkte", text: `An ${z.g.symbol} ${z.g.name}` }),
        ...tg.antworten.map((t, i) => el("div", { class: "nachricht schreiben" + (i === z.aw ? " gewaehlt" : "") }, el("div", { class: "nachricht-text", text: t })))));
    }
    function zeigeTippen() {
      hilfe.textContent = "Tippen · Enter senden · ⌫ löschen · STOP abbrechen";
      inhalt.replaceChildren(el("div", { class: "nachrichten-liste" }, el("p", { class: "punkte", text: `Nachricht an ${z.g.symbol} ${z.g.name}` }),
        el("div", { class: "nachricht tippen" }, el("div", { class: "nachricht-text" }, el("span", { text: z.text }), el("span", { class: "schreibmarke", text: "▏" }))),
        el("p", { class: "leise", text: `${z.text.length} / ${TEXT_MAX}` })));
    }

    /* 🎙️ Sprachnachricht aufnehmen */
    async function aufnahmeStart() {
      try {
        const strom = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
        const rec = new MediaRecorder(strom, { mimeType: MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "" });
        const teile = [];
        rec.ondataavailable = (e) => e.data.size && teile.push(e.data);
        rec.onstop = () => { strom.getTracks().forEach((t) => t.stop()); clearInterval(z.aufnahme?.uhr);
          z.aufnahme = { fertig: new Blob(teile, { type: "audio/webm" }), wahl: 0, sekunden: Math.round((Date.now() - start) / 1000) }; zeige(); };
        const start = Date.now();
        z.aufnahme = { rec, start, uhr: setInterval(() => { if ((Date.now() - start) / 1000 >= AUFNAHME_MAX_S) rec.stop(); else zeige(); }, 500) };
        rec.start(); ton("ok"); zeige();
      } catch (_) { api.hinweis("Kein Mikrofon gefunden – das USB-Mikro muss am Fernseher stecken.", 5000); ton("fehler"); z.ansicht = "gespraech"; zeige(); }
    }
    function aufnahmeStopp() { clearInterval(z.aufnahme?.uhr); if (z.aufnahme?.rec?.state === "recording") z.aufnahme.rec.stop(); }
    function zeigeAufnahme() {
      const a = z.aufnahme;
      if (a?.fertig) {
        hilfe.textContent = "← → wählen · OK · STOP abbrechen";
        if (!a.url) a.url = URL.createObjectURL(a.fertig);
        const knoepfe = ["📤 Senden", "▶ Anhören", "🎙️ Nochmal"];
        inhalt.replaceChildren(el("div", { class: "ms-aufnahme" }, el("div", { class: "ms-mikro", text: "🎙️" }),
          el("p", { text: `Fertig${a.sekunden ? ` (${laenge(a.sekunden)})` : ""} – an ${z.g.name} schicken?` }),
          el("div", { class: "knopfreihe" }, ...knoepfe.map((t, i) => el("span", { class: "knopf" + (i === a.wahl ? " gewaehlt" : ""), text: t })))));
        return;
      }
      hilfe.textContent = a?.rec ? "OK = fertig · STOP abbrechen" : "OK = Aufnahme starten · STOP zurück";
      const s = a?.rec ? Math.floor((Date.now() - a.start) / 1000) : 0;
      inhalt.replaceChildren(el("div", { class: "ms-aufnahme" }, el("div", { class: "ms-mikro" + (a?.rec ? " an" : ""), text: "🎙️" }),
        el("p", { text: a?.rec ? `Ich höre zu … ${s} s (höchstens ${AUFNAHME_MAX_S})` : `Sprachnachricht an ${z.g.name}` }),
        el("span", { class: "knopf gewaehlt", text: a?.rec ? "⏹ Fertig" : "⏺ Aufnahme starten" })));
    }

    /* 8.0.57: 😀 Sticker aussuchen (← → ↑ ↓, OK schickt) */
    function zeigeSticker() {
      hilfe.textContent = "← → ↑ ↓ wählen · OK senden · STOP zurück";
      inhalt.replaceChildren(el("div", { class: "ms-aufnahme" }, el("p", { text: `Sticker an ${z.g.symbol} ${z.g.name}` }),
        el("div", { class: "ms-sticker-raster" }, ...STICKER.map((c, i) => el("img", { class: "ms-sticker-wahl" + (i === z.sw ? " gewaehlt" : ""), src: `/icons/${c}.png`, alt: "" })))));
    }

    /* 📸 Foto vom Fernseher (BLAU) */
    function zeigeFoto() {
      hilfe.textContent = "OK senden · STOP zurück";
      const bild = el("img", { class: "ms-foto", src: "/api/kind-foto?t=" + Date.now(), alt: "" });
      const text = el("p", { text: `Dieses Bild an ${z.g.name} schicken?` });
      bild.addEventListener("error", () => { z.keinFoto = true; bild.remove(); text.textContent = "Noch kein Foto. Drück irgendwo die BLAUE Taste – dann ist das Bild hier zum Verschicken."; });
      z.keinFoto = false;
      inhalt.replaceChildren(el("div", { class: "ms-aufnahme" }, bild, text, el("span", { class: "knopf gewaehlt", text: "📤 Senden" })));
    }

    /* Foto/Ton/Video groß */
    function zeigeMedium() {
      const m = z.medium.m, quelle = "/medien/" + m.medium.datei;
      if (!z.medium.knoten) {
        z.medium.knoten = m.medium.art === "foto" ? el("img", { class: "medium-gross", src: quelle, alt: "" })
          : el(m.medium.art === "video" ? "video" : "audio", { class: "medium-gross", src: quelle, autoplay: true, playsinline: true });
        z.medium.knoten.addEventListener("error", () => api.hinweis("Diese Nachricht ist nicht mehr da (nach 7 Tagen gelöscht).", 4000));
      }
      z.medium.knoepfe = [m.medium.art === "foto"
        ? { text: "⭐ Ins Album", tun: async () => { await api.sende("/api/album/uebernehmen", { datei: m.medium.datei }); api.hinweis("Im Album ✔"); ton("sieg"); } }
        : { text: "▶ Nochmal", tun: async () => { z.medium.knoten.currentTime = 0; z.medium.knoten.play(); } },
        { text: "Zurück", tun: async () => schliesseMedium() }];
      hilfe.textContent = "← → wählen · OK · STOP zurück";
      inhalt.replaceChildren(el("div", { class: "medium-ansicht" }, el("p", { class: "punkte", text: m.text }), z.medium.knoten,
        el("div", { class: "knopfreihe" }, ...z.medium.knoepfe.map((b, i) => el("span", { class: "knopf" + (i === z.medium.wahl ? " gewaehlt" : ""), text: b.text })))));
    }
    function schliesseMedium() { z.medium?.knoten?.pause?.(); z.medium = null; z.ansicht = z.vorMedium || "gespraech"; zeige(); }

    /* Mitteilungen (ohne Kontakt) und „Neue Nachricht: an wen?“ */
    function zeigeMitteilungen() {
      hilfe.textContent = "↑ ↓ blättern · OK öffnen · STOP zurück";
      const l = mitteilungen();
      z.wahl = Math.max(0, Math.min(z.wahl, l.length - 1));
      const oben = Math.max(0, Math.min(z.wahl - 2, l.length - 6));
      inhalt.replaceChildren(el("div", { class: "nachrichten-liste" }, ...l.slice(oben, oben + 6).map((m, i) =>
        el("div", { class: "nachricht" + (oben + i === z.wahl ? " gewaehlt" : "") },
          el("div", { class: "nachricht-kopf" }, el("b", { text: (m.symbol ? m.symbol + " " : "") + (m.quelle || "Mitteilung") }), el("span", { text: wann(m.zeit) })),
          el("div", { class: "nachricht-text", text: (m.medium ? MEDIEN_SYMBOL[m.medium.art] + " " : "") + m.text })))));
    }
    function zeigeNeu() {
      hilfe.textContent = "↑ ↓ wählen · OK weiter · STOP zurück";
      inhalt.replaceChildren(el("div", { class: "ms-liste" }, el("p", { class: "punkte", text: "An wen?" }),
        ...schreibbar().map((g, i) => el("div", { class: "ms-zeile" + (i === z.wahl ? " gewaehlt" : "") }, el("span", { class: "ms-symbol", text: g.symbol }), el("b", { text: g.name })))));
    }

    function zeige() {
      zaehler();
      ({ liste: zeigeListe, gespraech: zeigeGespraech, antworten: zeigeAntworten, tippen: zeigeTippen, aufnahme: zeigeAufnahme,
         foto: zeigeFoto, medium: zeigeMedium, mitteilungen: zeigeMitteilungen, neu: zeigeNeu, sticker: zeigeSticker })[z.ansicht]();
    }

    laden().then(zeige).catch((f) => inhalt.replaceChildren(el("div", { class: "meldung-fehler", text: f.message })));
    const auffrischen = setInterval(() => {                 /* neue Nachrichten erscheinen von selbst (Liste/Gespräch) */
      if (!["liste", "gespraech"].includes(z.ansicht) || z.gWahl >= 0) return;
      laden().then(() => { if (z.g) { z.g = tg.gespraeche.find((x) => x.id === z.g.id) || z.g; if (z.g.ungelesen && z.ansicht === "gespraech") api.sende("/api/telegram/gelesen", { chat: z.g.id }).catch(() => {}); } zeige(); }).catch(() => {});
    }, 15000);

    const zurueck = (wohin) => { z.ansicht = wohin; zeige(); return true; };
    return {
      taste(t) {
        const ok = t === "Enter" || t === " ", stop = t === "Escape" || t === "Backspace";
        switch (z.ansicht) {
          case "liste": {
            const e = listenEintraege();
            if (t === "ArrowDown") { z.wahl = Math.min(e.length - 1, z.wahl + 1); ton("bewegen"); zeige(); return true; }
            if (t === "ArrowUp") { z.wahl = Math.max(0, z.wahl - 1); ton("bewegen"); zeige(); return true; }
            if (ok) {
              const x = e[z.wahl];
              if (!x) return true;
              if (x.neu) { z.wahl = 0; if (schreibbar().length === 1) oeffneGespraech(schreibbar()[0]); else zurueck("neu"); ton("ok"); }
              else if (x.g) oeffneGespraech(x.g);
              else if (x.mitteilungen) { z.wahl = 0; zurueck("mitteilungen"); ton("ok"); }
              else api.hinweis("Nach der Sperrzeit kannst du sie lesen.", 4000);
              return true;
            }
            return !stop;
          }
          case "neu":
            if (t === "ArrowDown") { z.wahl = Math.min(schreibbar().length - 1, z.wahl + 1); ton("bewegen"); zeige(); return true; }
            if (t === "ArrowUp") { z.wahl = Math.max(0, z.wahl - 1); ton("bewegen"); zeige(); return true; }
            if (ok) { oeffneGespraech(schreibbar()[z.wahl]); return true; }
            if (stop) { z.wahl = 0; return zurueck("liste"); }
            return true;
          case "mitteilungen": {
            const l = mitteilungen();
            if (t === "ArrowDown") { z.wahl = Math.min(l.length - 1, z.wahl + 1); zeige(); return true; }
            if (t === "ArrowUp") { z.wahl = Math.max(0, z.wahl - 1); zeige(); return true; }
            if (ok && l[z.wahl]?.medium?.datei) { z.vorMedium = "mitteilungen"; z.medium = { m: l[z.wahl], wahl: 0 }; return zurueck("medium"); }
            if (stop) { z.wahl = 0; return zurueck("liste"); }
            return true;
          }
          case "gespraech": {
            const kn = gKnoepfe(), medien = mitMedium();
            if (t === "ArrowUp" && medien.length) { z.gWahl = z.gWahl < 0 ? medien.length - 1 : Math.max(0, z.gWahl - 1); ton("bewegen"); zeige(); return true; }
            if (t === "ArrowDown" && z.gWahl >= 0) { z.gWahl = z.gWahl + 1 >= medien.length ? -1 : z.gWahl + 1; ton("bewegen"); zeige(); return true; }
            if ((t === "ArrowLeft" || t === "ArrowRight") && kn.length) { z.gWahl = -1; z.knopf = (z.knopf + (t === "ArrowRight" ? 1 : kn.length - 1)) % kn.length; ton("bewegen"); zeige(); return true; }
            if (ok) {
              if (z.gWahl >= 0) { z.vorMedium = "gespraech"; z.medium = { m: medien[z.gWahl].m, wahl: 0 }; return zurueck("medium"); }
              const was = kn[z.knopf]?.[0];
              if (!was) return true;
              ton("ok");
              if (was === "antworten") { z.aw = 0; return zurueck("antworten"); }
              if (was === "tippen") { z.text = ""; return zurueck("tippen"); }
              if (was === "aufnahme") { z.aufnahme = null; return zurueck("aufnahme"); }
              if (was === "sticker") { z.sw = 0; return zurueck("sticker"); }
              return zurueck("foto");
            }
            if (stop) { z.g = null; laden().then(zeige); return zurueck("liste"); }
            return true;
          }
          case "antworten":
            if (t === "ArrowDown") { z.aw = Math.min(tg.antworten.length - 1, z.aw + 1); ton("bewegen"); zeige(); return true; }
            if (t === "ArrowUp") { z.aw = Math.max(0, z.aw - 1); ton("bewegen"); zeige(); return true; }
            if (ok) { sendeText(tg.antworten[z.aw]); return true; }
            if (stop) return zurueck("gespraech");
            return true;
          case "tippen":
            if (t === "Escape") return zurueck("gespraech");
            if (t === "Enter") { if (z.text.trim() && !z.sendet) { z.sendet = true; sendeText(z.text).finally(() => { z.sendet = false; }); } return true; }
            if (t === "Backspace") { z.text = [...z.text].slice(0, -1).join(""); zeige(); return true; }
            if ([...t].length === 1 && z.text.length < TEXT_MAX) { z.text += t; zeige(); }
            return true;
          case "aufnahme": {
            const a = z.aufnahme;
            if (stop) { aufnahmeStopp(); z.aufnahme = null; return zurueck("gespraech"); }
            if (a?.fertig) {
              if (t === "ArrowLeft" || t === "ArrowRight") { a.wahl = (a.wahl + (t === "ArrowRight" ? 1 : 2)) % 3; ton("bewegen"); zeige(); return true; }
              if (ok) {
                if (a.wahl === 0 && !a.sendet) { a.sendet = true; sendeSprache(a.fertig).finally(() => { a.sendet = false; }); }
                else if (a.wahl === 1) new Audio(a.url).play().catch(() => {});
                else if (a.wahl === 2) { z.aufnahme = null; aufnahmeStart(); }
              }
              return true;
            }
            if (ok) { if (a?.rec) aufnahmeStopp(); else aufnahmeStart(); }
            return true;
          }
          case "sticker": {
            const n = STICKER.length, spalten = 6;
            if (t === "ArrowLeft" || t === "ArrowRight") { z.sw = (z.sw + (t === "ArrowRight" ? 1 : n - 1)) % n; ton("bewegen"); zeige(); return true; }
            if (t === "ArrowUp" || t === "ArrowDown") { z.sw = (z.sw + (t === "ArrowDown" ? spalten : n - spalten)) % n; ton("bewegen"); zeige(); return true; }
            if (ok && !z.sendet) { z.sendet = true; api.sende("/api/telegram/sticker", { chat: z.g.id, code: STICKER[z.sw] }).then(nachSenden, fehler).finally(() => { z.sendet = false; }); }
            if (stop) return zurueck("gespraech");
            return true;
          }
          case "foto":
            if (ok && !z.keinFoto && !z.sendet) {
              z.sendet = true;
              api.sende("/api/telegram/bild", { chat: z.g.id }).then(nachSenden, fehler).finally(() => { z.sendet = false; });
            }
            if (stop) return zurueck("gespraech");
            return true;
          case "medium": {
            const n = z.medium.knoepfe.length;
            if (t === "ArrowRight" || t === "ArrowDown") { z.medium.wahl = (z.medium.wahl + 1) % n; zeige(); ton("bewegen"); return true; }
            if (t === "ArrowLeft" || t === "ArrowUp") { z.medium.wahl = (z.medium.wahl + n - 1) % n; zeige(); ton("bewegen"); return true; }
            if (ok) { z.medium.knoepfe[z.medium.wahl].tun().catch(fehler); return true; }
            if (stop) { schliesseMedium(); return true; }
            return true;
          }
        }
        return !stop;
      },
      schliesse() { clearInterval(auffrischen); aufnahmeStopp(); z.medium?.knoten?.pause?.(); },
    };
  },
};
