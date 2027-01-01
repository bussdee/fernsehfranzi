/* FernsehFranzi 4.4 - Karaoke mit den Liedern der Klassenkiste.
 * 8.0.291: Dazu (zuerst) die Band-Songs mit Liedtext - die Zeitmarken rechnet der Server aus Tempo, Takt 0 und Einsätzen.
 * 8.0.294: „Mein Liederbuch“ - → auf einem Band-Song (oder eigenen Lied) öffnet den Schreibmodus: zu jeder Zeile der
 * Original-Strophe eine eigene Zeile (Bildschirmtastatur, Diktat oder echte Tastatur), dazu ein Titel. Gespeichert steht es als „📝 …“ ganz oben.
 * 8.0.295: „Meine Auftritte“ - mit Mikro nimmt der Fernseher Stimme und Musik zusammen auf (WebAudio-Mischung).
 * Am Ende: anhören, behalten (Server, die Eltern bekommen es als Sprachnachricht) oder nicht behalten.
 *
 * Der Fernseh-Pi liest die Karaoke-Lieder (Text und Musik) mit der Anmeldung, die in der Klassenkiste-Kachel schon
 * besteht - nur lesen, an der Klassenkiste ändert sich nichts. Der Text läuft groß im Takt des Liedes mit (über die
 * Länge des Liedes); mit dem USB-Mikro gibt es am Ende Sterne fürs Mitsingen.
 * Liste: ↑ ↓ wählen, OK singen. Im Lied: OK/PLAY Pause, ◀◀ ▶▶ 10 s, ↑ ↓ Text etwas schieben, ← → voriges/nächstes
 * Lied, STOP zurück zur Liste.
 * 4.6.1: Hat das Lied Zeitmarken (in der Klassenkiste je Zeile angetippt), wird die gerade gesungene Zeile markiert und
 * in die Mitte geholt - genau wie in der Klassenkiste. Die Zeilen werden dafür genauso gezählt wie dort (liedZeilen):
 * Leerzeilen trennen Strophen, „[Refrain]“ ist eine Überschrift. Ohne Marken läuft der Text wie bisher gleichmäßig. */
import { protokoll, el, anfrageKopf } from "../gemeinsam.js";
import { kopf, ton, konfetti } from "./kern.js";
import { schreibtastatur } from "../schreibtastatur.js";          /* v9: Schreiben mit Fernbedienung und Joypad */
import { sprachBereit } from "../sprache.js";
import { ctx } from "./bass-klang.js";
import { erfolg } from "./spielstand.js";
import { stimmHz } from "./stimme.js";
import { kopfhoererDa, kopfhoererBitte } from "./kopfhoerer.js";   /* 8.0.313; 8.0.314: nur mit Kopfhörern */

const SPRUNG_S = 10;
const PHP_TRIM = /^[ \t\n\r\0\x0B]+|[ \t\n\r\0\x0B]+$/g;   /* wie PHP trim() in der Klassenkiste, nicht String.trim() */
const UEBERSCHRIFT = /^\[([\s\S]+)\]$/;

/* [{art: "zeile"|"ueberschrift", text, neueStrophe, nr}] - nr zählt nur gesungene Zeilen (daran hängen die Marken) */
export function liedZeilen(text) {
  const aus = [];
  let luecke = false, nr = 0;
  for (const roh of String(text || "").split(/\r\n|\r|\n/)) {
    const z = roh.replace(PHP_TRIM, "");
    if (z === "") { luecke = aus.length > 0; continue; }
    const t = z.match(UEBERSCHRIFT);
    if (t) aus.push({ art: "ueberschrift", text: t[1], neueStrophe: luecke, nr: -1 });
    else aus.push({ art: "zeile", text: z, neueStrophe: luecke, nr: nr++ });
    luecke = false;
  }
  return aus;
}

/* Welche Zeile ist bei Sekunde t dran? Die letzte, deren Marke erreicht ist; -1 = noch vor der ersten. */
export function zeileZurZeit(marken, t) {
  let dran = -1;
  (marken || []).forEach((m, i) => { if (typeof m === "number" && m <= t) dran = i; });
  return dran;
}

export default {
  symbol: "🎤",
  oeffne(box, api) {
    box.classList.add("karaoke");
    const { inhalt, punkte, hilfe } = kopf(box, "🎤 Karaoke", "↑ ↓ wählen · OK singen · STOP zurück");
    const z = { lieder: [], wahl: 0, lied: null, audio: null, takt: null, versatz: 0, mikro: null, gesungen: 0, gehoert: 0,
                dichten: api.start === "dichten" };
    const nur = { karaoke: (l) => !l.band, band: (l) => l.band }[api.start];        /* v9: im Tonstudio steht jede Liste an ihrem eigenen Platz */

    async function lade() {
      if (api.lied) { z.lieder = [api.lied]; z.eigenes = true; singenMitFrage(0); return; }     /* v9: eigenes Lied aus „Meine Musik“ auftreten */
      inhalt.replaceChildren(el("div", { class: "witz", text: "Ich hole die Lieder …" }));
      /* 6.9.35: Karaoke gibt es nur mit einem Klassenkiste-Premium-Konto - bei Fehler oder leerer Liste darauf hinweisen */
      const PREMIUM = "Hinweis: Lieder mit Text kommen aus den Band-Songs (Elternbereich → Bass-Abenteuer) oder aus einem Klassenkiste-Premium-Konto.";
      /* 8.0.294: Band-Songs und Liederbuch sofort (auf dem Gerät), die Klassenkiste danach (übers Internet, kann dauern) */
      try {
        const band = (await api.hole("/api/karaoke?quelle=band")).lieder;
        if (z.dichten) {                                   /* 8.1: aus dem Liederbuch des Studios - nur die Melodien zum Dichten */
          z.lieder = band.filter((l) => l.band && !l.eigen);
          zeigeListe();
          return;
        }
        if (band.length && api.start !== "karaoke") {
          z.lieder = band;
          await auftritteLaden();
          zeigeListe();
          if (nur) return;
          api.hole("/api/karaoke").then(async (d) => {
            if (z.lied || z.edit || z.fertig || !d.lieder.length) return;
            z.lieder = d.lieder;
            await auftritteLaden();
            if (!z.lied && !z.edit && !z.fertig) zeigeListe();
          }).catch(protokoll("/api/karaoke"));
          return;
        }
      } catch (_) { /* dann wie bisher alles auf einmal */ }
      try {
        z.lieder = (await api.hole("/api/karaoke")).lieder.filter(nur || (() => true));
        if (!z.lieder.length) {
          inhalt.replaceChildren(el("div", { class: "witz", text: "Keine Lieder gefunden." }), el("p", { class: "hilfe", text: PREMIUM }));
          hilfe.textContent = "STOP zurück";
          return;
        }
        zeigeListe();
      } catch (f) {
        inhalt.replaceChildren(el("div", { class: "witz", text: f.message }), el("p", { class: "hilfe", text: PREMIUM }));
        hilfe.textContent = "STOP zurück";
      }
    }

    function zeigeListe() {
      if (z.eigenes) { api.schliessen(); return; }                         /* v9 */
      z.lied = null; z.edit = null;
      punkte.textContent = `${z.lieder.length} ${z.lieder.length === 1 ? "Lied" : "Lieder"}`;
      hilfe.textContent = z.dichten ? "↑ ↓ Melodie wählen · OK eigenen Text schreiben · STOP zurück"
        : z.lieder.some((l) => l.band) ? "↑ ↓ wählen · OK singen · → eigenen Text schreiben · STOP zurück" : "↑ ↓ wählen · OK singen · STOP zurück";
      if (!z.lieder.length) { inhalt.replaceChildren(el("div", { class: "witz", text: z.dichten ? "Es gibt noch keine Melodie zum Dichten." : "Es gibt noch keine Lieder mit Text." })); return; }
      const oben = Math.max(0, Math.min(z.wahl - 3, z.lieder.length - 8));
      inhalt.replaceChildren(el("div", { class: "ka-liste" }, ...z.lieder.slice(oben, oben + 8).map((l, i) => el("div", {
        class: "ka-eintrag" + (oben + i === z.wahl ? " gewaehlt" : "") },
        el("b", { text: l.titel }), el("span", { text: [l.liste, l.musik ? "🎵" : "nur Text"].filter(Boolean).join(" · ") })))));
    }

    async function mikroStarten() {
      if (z.mikro) return;
      try {
        const strom = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: false, autoGainControl: false } });
        const a = ctx(), quelle = a.createMediaStreamSource(strom), analyse = a.createAnalyser();
        analyse.fftSize = 4096;
        quelle.connect(analyse);
        z.mikro = { strom, quelle, analyse, puffer: new Float32Array(analyse.fftSize) };
      } catch (_) { z.mikro = false; }               /* ohne Mikro: einfach mitsingen, ohne Sterne */
    }

    /* ------------------------------------------------ 8.0.295: Auftritt aufnehmen */
    function aufnahmeStarten() {
      if (!z.mikro || !z.audio || !window.MediaRecorder || z.aufnahme) return;
      try {
        const a = ctx();
        if (a.state === "suspended") a.resume().catch(() => {});
        const band = a.createMediaElementSource(z.audio);              /* die Musik läuft jetzt über WebAudio … */
        band.connect(a.destination);                                   /* … weiter zu den Lautsprechern */
        const ziel = a.createMediaStreamDestination(), leiser = a.createGain();
        leiser.gain.value = 0.75;                                      /* Stimme etwas vorn */
        band.connect(leiser).connect(ziel);
        z.mikro.quelle.connect(ziel);
        const typ = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "";
        const rec = new MediaRecorder(ziel.stream, typ ? { mimeType: typ, audioBitsPerSecond: 64000 } : {});
        const teile = [];
        rec.ondataavailable = (e) => { if (e.data.size) teile.push(e.data); };
        rec.start(1000);
        z.aufnahme = { rec, teile, start: performance.now(), ziel, leiser, band, titel: z.lied.titel.replace(/^📝 /, "") };
      } catch (fehler) { console.warn("Karaoke-Aufnahme:", fehler); z.aufnahme = null; }
    }
    function aufnahmeBeenden(behalten) {
      const a = z.aufnahme;
      z.aufnahme = null;
      if (!a) return Promise.resolve(null);
      return new Promise((fertig) => {
        a.rec.onstop = () => {
          try { z.mikro?.quelle.disconnect(a.ziel); a.leiser.disconnect(); } catch (_) { /* schon getrennt */ }
          fertig(behalten && a.teile.length ? { blob: new Blob(a.teile, { type: a.rec.mimeType || "audio/webm" }), titel: a.titel,
                                                sekunden: Math.round((performance.now() - a.start) / 1000) } : null);
        };
        try { a.rec.stop(); } catch (_) { fertig(null); }
      });
    }
    function zeigeFertig() {
      const f = z.fertig;
      hilfe.textContent = "← → wählen · OK · STOP zurück";
      const knoepfe = ["🎧 Anhören", "💾 Behalten", "🗑️ Nicht behalten"];
      inhalt.replaceChildren(el("div", { class: "ka-fertig" }, el("h3", { text: `Dein Auftritt: ${f.titel}` }),
        el("p", { class: "ka-sterne", text: f.sterne ? "⭐".repeat(f.sterne) : "🎤" }),
        el("div", { class: "knopfreihe" }, ...knoepfe.map((t, i) => el("span", { class: "knopf" + (i === f.wahl ? " gewaehlt" : ""),
          text: i === 0 && f.spielt ? "⏹ Stopp" : t })))));
    }
    async function fertigOk() {
      const f = z.fertig;
      if (f.wahl === 0) {
        if (f.spielt) { f.spieler.pause(); f.spielt = false; zeigeFertig(); return; }
        f.spieler = f.spieler || new Audio(URL.createObjectURL(f.blob));
        f.spieler.currentTime = 0; f.spieler.play().catch(() => {});
        f.spielt = true; f.spieler.onended = () => { f.spielt = false; if (z.fertig === f) zeigeFertig(); };
        zeigeFertig(); return;
      }
      f.spieler?.pause();
      if (f.wahl === 1) {
        try {
          const a = await fetch(`/api/auftritt?titel=${encodeURIComponent(f.titel)}&sekunden=${f.sekunden}${api.projekt ? `&projekt=${api.projekt}` : ""}`, {
            method: "POST", body: f.blob, headers: { ...anfrageKopf(false), "Content-Type": "application/octet-stream" } });
          const d = await a.json();
          if (!a.ok) throw new Error(d.fehler || "Das Speichern ging nicht.");
          api.hinweis(api.imStudio ? "Gespeichert! Du findest es bei „Auftritte“ und in deinem Lied." : "Gespeichert! Du findest es unter 🎬 Meine Auftritte."); ton("sieg");
        } catch (fehler) { api.hinweis(fehler.message, 5000); ton("fehler"); return; }
      }
      z.fertig = null;
      await auftritteLaden();
      zeigeListe();
    }
    async function auftritteLaden() {
      if (api.imStudio) return;                                             /* v9: Auftritte haben im Studio eine eigene Seite */
      try {
        const d = await api.hole("/api/auftritte");
        z.lieder = [...z.lieder.filter((x) => !x.auftritt), ...d.auftritte.map((t) => ({ id: "auf-" + t.id, auftritt: t.id, titel: "🎬 " + t.titel,
          liste: "🎬 Meine Auftritte · " + t.zeit.slice(8, 10) + "." + t.zeit.slice(5, 7) + ".", text: "", url: "/api/auftritt-audio?id=" + t.id }))];
      } catch (_) { /* ohne */ }
    }
    function anhoeren(l) {
      stoppeLied();
      z.lied = l;
      z.audio = el("audio", { src: l.url, autoplay: true });
      z.audio.addEventListener("ended", () => { if (z.lied === l) { stoppeLied(); zeigeListe(); } });
      box.append(z.audio);
      hilfe.textContent = "OK Pause · STOP zurück";
      inhalt.replaceChildren(el("div", { class: "ka-fertig" }, el("h3", { text: l.titel }), el("p", { class: "ka-sterne", text: "🎧" }),
        el("p", { class: "leise", text: "Dein Auftritt mit der Band" })));
    }

    /* 8.0.313/8.0.314: ein Lied mit Musik startet nur mit Kopfhörern (sonst hört das Mikro die Band - es pfeift). Über die
       Lautsprecher des Fernsehers wartet die Bitte, bis der Ton umgeschaltet ist (GRÜN = Klinke, Bluetooth-Kopfhörer). */
    async function singenMitFrage(i) {
      const l = z.lieder[i];
      if (l && l.musik && !l.auftritt && !(await kopfhoererDa(api))) {
        z.kh = i;
        inhalt.replaceChildren(kopfhoererBitte("Kopfhörer an die Klinke und GRÜN drücken – oder die Bluetooth-Kopfhörer einschalten. STOP = zurück"));
        clearInterval(z.khUhr);
        z.khUhr = setInterval(() => kopfhoererDa(api).then((da) => { if (da && z.kh === i) khWeiter(); }), 1500);
        return;
      }
      singen(i);
    }
    function khWeiter() { const i = z.kh; khEnde(); singen(i); }
    function khEnde() { clearInterval(z.khUhr); z.khUhr = null; z.kh = null; }

    function singen(i) {
      stoppeLied();
      z.wahl = i;
      const l = z.lieder[i];
      if (l.auftritt) { anhoeren(l); return; }                         /* 8.0.295 */
      z.lied = l; z.versatz = 0; z.gesungen = 0; z.gehoert = 0;
      const zeilen = liedZeilen(l.text);
      const marken = Array.isArray(l.marken) && l.marken.length === zeilen.filter((x) => x.art === "zeile").length ? l.marken : null;
      const text = el("div", { class: "ka-text" + (marken ? " mit-marken" : "") }, ...zeilen.map((x) =>
        el("p", { class: (x.art === "ueberschrift" ? "ka-ueberschrift" : "") + (x.neueStrophe ? " ka-strophe" : ""),
                  "data-nr": x.nr, text: x.text })));
      const absatz = [...text.querySelectorAll("p")].filter((p) => p.dataset.nr !== "-1");
      let dranVorher = -2;
      const fenster = el("div", { class: "ka-fenster" }, text);
      const balken = el("div", { class: "hb-balken" }, el("span"));
      const sterne = el("div", { class: "ka-sterne" });
      inhalt.replaceChildren(el("div", { class: "ka-buehne" }, el("h3", { text: l.titel }), fenster, balken, sterne));
      punkte.textContent = l.liste || "";
      hilfe.textContent = z.eigenes ? "OK Pause · ◀◀ ▶▶ 10 s · ↑ ↓ Text schieben · STOP zurück" : "OK Pause · ◀◀ ▶▶ 10 s · ↑ ↓ Text schieben · ← → anderes Lied · STOP Liste";
      if (l.musik) {
        z.audio = el("audio", { src: l.url || "/api/karaoke/musik?id=" + encodeURIComponent(l.id), autoplay: true });   /* 8.0.291: Band-Song */
        z.audio.addEventListener("ended", ende);
        z.audio.addEventListener("error", () => api.hinweis("Die Musik lässt sich gerade nicht laden – der Text läuft trotzdem.", 5000));
        box.append(z.audio);
      }
      mikroStarten().then(() => { if (z.lied === l) aufnahmeStarten(); });       /* 8.0.295: mit Mikro wird aufgenommen */
      const start = performance.now();
      let zuletzt = start, eigeneZeit = 0, stimmeZuletzt = 0, sterneVorher = "";
      const schritt = (jetzt) => {
        if (!z.lied) return;
        /* 8.0.80: höchstens 30 Bilder je Sekunde (Pi 3) - vorher jedes Bild mit Layout und Tonhöhe */
        if (jetzt - zuletzt < 30) { z.takt = requestAnimationFrame(schritt); return; }
        const dt = Math.min(0.1, (jetzt - zuletzt) / 1000);
        zuletzt = jetzt;
        const a = z.audio, dauer = (a && isFinite(a.duration) && a.duration) || l.dauer || Math.max(60, l.text.length / 12);
        const laeuft = a ? !a.paused : true;
        if (laeuft && !a) eigeneZeit += dt;
        const zeit = a ? a.currentTime : eigeneZeit;
        if (marken) {
          const dran = zeileZurZeit(marken, zeit);
          if (dran !== dranVorher) {
            absatz.forEach((p, i) => { p.classList.toggle("dran", i === dran); p.classList.toggle("vorbei", i < dran); });
            dranVorher = dran;
          }
          const ziel = absatz[Math.max(0, dran)];
          const soll = ziel ? ziel.offsetTop - fenster.clientHeight / 2 + ziel.offsetHeight / 2 + z.versatz : 0;
          const schritt_ = (Math.max(0, soll) - fenster.scrollTop) * Math.min(1, dt * 6);   /* weich nachziehen */
          if (Math.abs(schritt_) >= 0.5) fenster.scrollTop += schritt_;          /* 8.0.80: ruhig, wenn angekommen */
        } else {
          const strecke = Math.max(0, text.scrollHeight - fenster.clientHeight * 0.5);
          fenster.scrollTop = Math.max(0, zeit / dauer * strecke + z.versatz);
        }
        const breite = `${Math.min(100, zeit / dauer * 100).toFixed(1)}%`;
        if (balken.firstChild.style.width !== breite) balken.firstChild.style.width = breite;
        if (laeuft && z.mikro) {
          z.gehoert += dt;
          /* 8.0.80: Mitsingen 8-mal je Sekunde prüfen reicht für die Sterne (vorher bei jedem Bild) */
          const seit = (jetzt - stimmeZuletzt) / 1000;
          if (seit >= 0.125) {
            z.mikro.analyse.getFloatTimeDomainData(z.mikro.puffer);
            if (stimmHz(z.mikro.puffer, ctx().sampleRate)) z.gesungen += Math.min(0.25, seit);
            stimmeZuletzt = jetzt;
            const text = "🎤 " + "⭐".repeat(sternZahl());
            if (text !== sterneVorher) { sterne.textContent = text; sterneVorher = text; }
          }
        }
        if (!a && eigeneZeit >= dauer) return ende();
        z.takt = requestAnimationFrame(schritt);
      };
      z.takt = requestAnimationFrame(schritt);
      ton("ok");
    }

    const sternZahl = () => (z.gehoert > 5 ? Math.max(0, Math.min(5, Math.round(z.gesungen / z.gehoert * 7))) : 0);

    function ende() {
      if (!z.lied) return;
      const n = sternZahl();
      cancelAnimationFrame(z.takt);
      if (z.mikro && n) api.sende("/api/erfolg", { art: "gehoer", wert: 1 }).catch(protokoll("/api/erfolg"));   /* auch mit Aufnahme */
      if (n >= 3) erfolg(api, "karaoke", 1);                              /* 9.3: Andenken */
      if (z.aufnahme) {                                                /* 8.0.295: Auftritt anhören oder behalten */
        aufnahmeBeenden(true).then((f) => {
          stoppeLied();
          if (!f) { zeigeListe(); return; }
          z.fertig = { ...f, wahl: 0, sterne: n };
          if (n >= 4) { konfetti(document.body); ton("sieg"); }
          zeigeFertig();
        });
        return;
      }
      if (z.mikro && n) {
        api.hinweis(`Toll gesungen: ${"⭐".repeat(n)}`, 5000);
        if (n >= 4) { konfetti(document.body); ton("sieg"); }
      }
      setTimeout(() => { if (z.lied) { stoppeLied(); zeigeListe(); } }, 2500);
    }

    /* ------------------------------------------------ 8.0.294: Mein Liederbuch - eigenen Text schreiben */
    function schreiben(l) {
      const vorlage = z.lieder.find((x) => x.id === "band-" + l.band) || l;
      const original = (vorlage.text || "").split("\n\n")[0].split("\n").filter(Boolean);
      const vorlageZeilen = original.length ? original : ["", "", "", ""];
      const eigen = l.eigen ? l.eigen.split("\n") : [];
      z.edit = { band: l.band, id: l.id.startsWith("lb-") ? l.id.slice(3) : "", melodie: vorlage.titel,
                 titel: l.eigen_titel || "", zeilen: vorlageZeilen, eingaben: vorlageZeilen.map((_, i) => (eigen[i] || "").replace(/^…$/, "")), zeile: 0 };
      sprachBereit().then((ja) => { mikroDa = ja; });
      ton("ok"); zeigeSchreiben();
    }
    let mikroDa = false;
    const wertHolen = (e) => (e.zeile === 0 ? e.titel : e.eingaben[e.zeile - 1]);
    const wertSetzen = (e, v) => { if (e.zeile === 0) e.titel = v; else e.eingaben[e.zeile - 1] = v; };
    /* v9: OK auf einer Zeile öffnet die Bildschirmtastatur. Vorher kamen ohne echte Tastatur nur die Zifferntasten an. */
    function tastaturAuf() {
      const e = z.edit;
      e.tastatur = schreibtastatur({ text: wertHolen(e), art: "zeile", max: e.zeile === 0 ? 40 : 80, mikro: mikroDa, ton,
        geaendert: (text, marke) => { wertSetzen(e, text); schreibFeld(text, marke); }, fertig: tastaturZu });
      zeigeSchreiben();
      ton("ok");
    }
    function tastaturZu() {
      const e = z.edit;
      if (!e) return;
      e.tastatur = null; e.tippt = false; e.zeile++;
      ton("bewegen"); zeigeSchreiben();
    }
    function schreibFeld(text, marke) {
      inhalt.querySelector(".ka-schreib-zeile.gewaehlt .ka-schreib-eingabe")?.replaceChildren(el("span", { text: text.slice(0, marke) }),
        el("span", { class: "schreibmarke", text: "▏" }), el("span", { text: text.slice(marke) }));
    }
    function zeigeSchreiben() {
      const e = z.edit;
      hilfe.textContent = e.tastatur ? "Pfeile Buchstabe wählen · OK schreiben · „Fertig“ oder STOP: nächste Zeile"
        : "↑ ↓ Zeile wählen · OK schreiben · ganz unten speichern · STOP abbrechen";
      punkte.textContent = "📝 Mein Liederbuch";
      const zeile = (i, oben, wert, platzhalter) => el("div", { class: "ka-schreib-zeile" + (i === e.zeile ? " gewaehlt" : "") },
        el("small", { text: oben }), el("div", { class: "ka-schreib-eingabe" }, el("span", { text: wert || "" }),
          i === e.zeile ? el("span", { class: "schreibmarke", text: "▏" }) : el("span", { class: "leise", text: wert ? "" : platzhalter })));
      if (e.tastatur) {                                                /* nur die eine Zeile, darunter die Tastatur */
        const orig = e.zeilen[e.zeile - 1];
        inhalt.replaceChildren(el("div", { class: "ka-schreiben ka-tippt" },
          el("h3", { text: `Dein Text zur Melodie „${e.melodie}“` }),
          zeile(e.zeile, e.zeile === 0 ? "Titel deines Liedes" : orig ? `Original: ${orig}` : `Zeile ${e.zeile}`, wertHolen(e), ""),
          e.tastatur.knoten));
        schreibFeld(wertHolen(e), wertHolen(e).length);
        return;
      }
      inhalt.replaceChildren(el("div", { class: "ka-schreiben" },
        el("h3", { text: `Dein Text zur Melodie „${e.melodie}“` }),
        zeile(0, "Titel deines Liedes", e.titel, "z. B. Alle meine Katzen"),
        ...e.zeilen.map((orig, i) => zeile(i + 1, orig ? `Original: ${orig}` : `Zeile ${i + 1}`, e.eingaben[i], "…")),
        el("div", { class: "ka-schreib-zeile speichern" + (e.zeile === e.zeilen.length + 1 ? " gewaehlt" : "") }, el("b", { text: "💾 Speichern und singen" }))));
      inhalt.querySelector(".ka-schreib-zeile.gewaehlt")?.scrollIntoView({ block: "nearest" });
    }
    async function speichernLied() {
      const e = z.edit;
      try {
        const d = await api.sende("/api/liederbuch", { id: e.id, band: e.band, titel: e.titel, text: e.eingaben.join("\n"), projekt: api.projekt });
        api.hinweis(`„${d.lied.titel}“ steht in deinem Liederbuch! 📝`); ton("sieg"); konfetti(document.body);
        const band = (await api.hole("/api/karaoke?quelle=band")).lieder;          /* schnell: nur die eigenen Lieder neu */
        z.dichten = false;                                                          /* 8.1: danach ganz normal singen */
        z.lieder = [...band, ...z.lieder.filter((x) => !x.band)];
        z.wahl = Math.max(0, z.lieder.findIndex((x) => x.id === "lb-" + d.lied.id));
        z.edit = null;
        singenMitFrage(z.wahl);
      } catch (f) { api.hinweis(f.message, 5000); ton("fehler"); }
    }
    function schreibTaste(t) {
      const e = z.edit, letzte = e.zeilen.length + 1;
      if (e.tastatur) return e.tastatur.taste(t);
      if (t === "Escape") { z.edit = null; zeigeListe(); ton("bewegen"); return true; }
      if (t === "ArrowUp" || t === "ArrowDown") { e.tippt = false; e.zeile = Math.max(0, Math.min(letzte, e.zeile + (t === "ArrowUp" ? -1 : 1))); ton("bewegen"); zeigeSchreiben(); return true; }
      if (t === "Enter") { if (e.zeile === letzte) speichernLied();
        else if (e.tippt) { e.tippt = false; e.zeile++; ton("bewegen"); zeigeSchreiben(); }     /* echte Tastatur: Enter = nächste Zeile */
        else tastaturAuf();
        return true;
      }
      if (e.zeile === letzte) return true;
      if (t === "Backspace") { wertSetzen(e, [...wertHolen(e)].slice(0, -1).join("")); zeigeSchreiben(); return true; }
      if ([...t].length === 1 && wertHolen(e).length < (e.zeile === 0 ? 40 : 80)) {
        if (/\p{L}/u.test(t)) e.tippt = true;                          /* Ziffern kommen auch von der Fernbedienung */
        wertSetzen(e, wertHolen(e) + t); zeigeSchreiben();
      }
      return true;
    }

    function stoppeLied() {
      cancelAnimationFrame(z.takt);
      if (z.aufnahme) aufnahmeBeenden(false);                          /* 8.0.295: abgebrochen = nicht behalten */
      if (z.audio) { z.audio.pause(); z.audio.removeAttribute("src"); z.audio.remove(); z.audio = null; }
      z.lied = null;
    }

    lade();
    return {
      taste(t) {
        if (z.edit) return schreibTaste(t);                    /* 8.0.294 */
        if (z.fertig) {                                         /* 8.0.295 */
          if (t === "ArrowLeft" || t === "ArrowRight") { z.fertig.wahl = (z.fertig.wahl + (t === "ArrowRight" ? 1 : 2)) % 3; ton("bewegen"); zeigeFertig(); return true; }
          if (t === "Enter" || t === " ") { fertigOk(); return true; }
          if (t === "Escape" || t === "Backspace") { z.fertig.spieler?.pause(); z.fertig = null; zeigeListe(); return true; }
          return true;
        }
        if (z.kh != null) {                                     /* 8.0.313: Kopfhörer-Frage */
          if (t === "Enter" || t === " ") { const i = z.kh; kopfhoererDa(api).then((da) => { if (da && z.kh === i) khWeiter(); else ton("fehler"); }); return true; }
          if (t === "Escape" || t === "Backspace") { khEnde(); zeigeListe(); return true; }
          return true;
        }
        if (z.lied) {
          const a = z.audio;
          if (t === "Escape" || t === "Backspace") { stoppeLied(); zeigeListe(); return true; }
          if (["Enter", " ", "MediaPlayPause", "MediaPlay", "MediaPause", "p", "P"].includes(t) && a) { if (a.paused) a.play().catch(() => {}); else a.pause(); return true; }
          if (t === "MediaFastForward" && a) { a.currentTime = Math.min((a.duration || 0) - 1, a.currentTime + SPRUNG_S); return true; }
          if (t === "MediaRewind" && a) { a.currentTime = Math.max(0, a.currentTime - SPRUNG_S); return true; }
          if (t === "ArrowUp") { z.versatz -= 60; return true; }
          if (t === "ArrowDown") { z.versatz += 60; return true; }
          if (z.eigenes && ["ArrowLeft", "ArrowRight", "MediaTrackNext", "MediaTrackPrevious"].includes(t)) return true;   /* v9: es gibt nur dieses Lied, die Aufnahme läuft weiter */
          if (t === "ArrowRight" || t === "MediaTrackNext") { singen((z.wahl + 1) % z.lieder.length); return true; }
          if (t === "ArrowLeft" || t === "MediaTrackPrevious") { singen((z.wahl + z.lieder.length - 1) % z.lieder.length); return true; }
          return true;
        }
        if (!z.lieder.length) return t !== "Escape" && t !== "Backspace";
        if (t === "ArrowDown") { z.wahl = (z.wahl + 1) % z.lieder.length; zeigeListe(); ton("bewegen"); return true; }
        if (t === "ArrowUp") { z.wahl = (z.wahl + z.lieder.length - 1) % z.lieder.length; zeigeListe(); ton("bewegen"); return true; }
        if (z.dichten && (t === "Enter" || t === " " || t === "ArrowRight")) { schreiben(z.lieder[z.wahl]); return true; }   /* 8.1 */
        if (t === "Enter" || t === " " || t === "MediaPlay") { singenMitFrage(z.wahl); return true; }
        if (t === "ArrowRight" && z.lieder[z.wahl]?.band) { schreiben(z.lieder[z.wahl]); return true; }   /* 8.0.294 */
        return t !== "Escape" && t !== "Backspace";
      },
      anhalten() { z.audio?.pause(); },
      fortsetzen() { z.audio?.play().catch(() => {}); },
      schliesse() {
        khEnde();
        stoppeLied();
        if (z.mikro) { z.mikro.quelle.disconnect(); z.mikro.strom.getTracks().forEach((s) => s.stop()); }
      },
    };
  },
};
