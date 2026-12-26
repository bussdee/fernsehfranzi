/* FernsehFranzi-Demo: beantwortet /api/... im Browser aus den Aufnahmen (demo-daten.json) - es gibt keinen Server.
 * Gebaut von werkzeuge/demo_bauen.py. Läuft vor den Seiten-Skripten (kein Modul, synchron eingebunden).
 *  - GET: aufgezeichnete Antwort (genau diese Adresse, sonst derselbe Pfad mit anderer Abfrage, sonst {}).
 *  - POST am Fernseher: aufgezeichnete Antwort desselben Pfads, sonst {"ok": true} - das Spiel läuft weiter.
 *  - POST im Elternbereich: nur Anmelden und Kacheln ein-/ausblenden (gemerkt im Browser), alles andere freundlich abgelehnt.
 *  - EventSource (Status-Strom) gibt es nicht: die Seite fragt dann von selbst regelmäßig nach. */
(function () {
  "use strict";
  const BASIS = document.currentScript.dataset.basis || "/";
  const FLUECHTIG = new Set(["t", "v", "_", "zeit"]);
  const AUS = "ff-demo-aus";
  const echt = window.fetch.bind(window);
  let daten = null;
  const geladen = echt(BASIS + "demo/demo-daten.json").then((a) => a.json()).then((d) => { daten = d; }).catch(() => { daten = {}; });

  const pfadVon = (u) => (BASIS !== "/" && u.pathname.startsWith(BASIS) ? "/" + u.pathname.slice(BASIS.length) : u.pathname);
  function schluessel(methode, u, mitAbfrage = true) {
    const q = [...u.searchParams].filter(([k]) => !FLUECHTIG.has(k)).sort((a, b) => (a[0] + a[1]).localeCompare(b[0] + b[1]));
    return `${methode} ${pfadVon(u)}${mitAbfrage && q.length ? "?" + new URLSearchParams(q).toString() : ""}`;
  }
  function suche(methode, u) {
    const genau = daten[schluessel(methode, u)];
    if (genau) return genau;
    const ohne = schluessel(methode, u, false);
    const aehnlich = Object.keys(daten).find((k) => k === ohne || k.startsWith(ohne + "?"));
    return aehnlich ? daten[aehnlich] : null;
  }
  const aus = () => { try { return new Set(JSON.parse(localStorage.getItem(AUS) || "[]")); } catch (_) { return new Set(); } };
  const antwort = (json, status = 200) => new Response(JSON.stringify(json), { status, headers: { "Content-Type": "application/json" } });
  const kopie = (x) => JSON.parse(JSON.stringify(x));
  const NUR_ANSEHEN = "In der Demo ist der Elternbereich nur zum Ansehen – nur Kacheln ein- und ausblenden geht. 🙂";

  /* Mein Tag: Abhaken bleibt (im Browser gemerkt) - Reihenfolge, „geschafft“ und Diamanten wie am Gerät */
  const MT = "ff-demo-meintag";
  const mtStand = () => { try { return JSON.parse(localStorage.getItem(MT) || "{}"); } catch (_) { return {}; } };
  function meinTag(json) {
    const stand = mtStand();
    let extra = 0;
    for (const r of json.routinen || []) {
      const fertig = new Set(stand[r.nr] || []);
      r.schritte.forEach((x, i) => { x.erledigt = fertig.has(i); });
      r.schritte.forEach((x, i) => { x.gesperrt = Boolean(r.reihenfolge) && r.schritte.slice(0, i).some((y) => !y.erledigt); });
      r.erledigt = fertig.size;
      const alle = r.schritte.length && r.schritte.every((x) => x.erledigt);
      r.geschafft = alle ? new Date().toTimeString().slice(0, 5) : null;
      r.puenktlich = Boolean(alle);
      if (alle) extra += 2;
    }
    json.sterne = (json.sterne || 0) + extra;
    json.sterne_heute = (json.sterne_heute || 0) + extra;
    return json;
  }

  async function demoFetch(eingabe, opt = {}) {
    const url = typeof eingabe === "string" ? eingabe : eingabe.url;
    const u = new URL(url, location.href);
    if (u.origin !== location.origin || !pfadVon(u).startsWith("/api/")) return echt(eingabe, opt);
    await geladen;
    const methode = (opt.method || (typeof eingabe === "object" && eingabe.method) || "GET").toUpperCase();
    const pfad = pfadVon(u);
    if (methode === "POST" && pfad.startsWith("/api/eltern/")) {
      if (pfad === "/api/eltern/anmelden") return antwort({ ok: true, token: "demo" });
      if (pfad === "/api/eltern/einstellungen") {
        let e = {};
        try { e = JSON.parse(opt.body || "{}").einstellungen || {}; } catch (_) { /* leer */ }
        if (Object.keys(e).length === 1 && e.spielzimmer) {
          const versteckt = aus();
          for (const [id, w] of Object.entries(e.spielzimmer)) {
            if (w.aktiv === false) versteckt.add(id); else versteckt.delete(id);
          }
          localStorage.setItem(AUS, JSON.stringify([...versteckt]));
          return antwort({ ok: true });
        }
      }
      return antwort({ ok: false, fehler: NUR_ANSEHEN }, 403);
    }
    if (methode === "POST" && pfad === "/api/meintag/abhaken") {
      let d = {};
      try { d = JSON.parse(opt.body || "{}"); } catch (_) { /* leer */ }
      const stand = mtStand(), fertig = new Set(stand[d.nr] || []);
      if (d.an === false) fertig.delete(d.schritt); else fertig.add(d.schritt);
      stand[d.nr] = [...fertig];
      localStorage.setItem(MT, JSON.stringify(stand));
      return antwort(Object.assign(meinTag(kopie(daten["GET /api/meintag"]?.json || {})), { ok: true }));
    }
    let treffer = suche(methode, u);
    if (treffer && methode === "POST" && (treffer.status >= 400 || treffer.json?.ok === false)) treffer = null;   /* in der Demo klappt alles */
    let json = treffer ? kopie(treffer.json) : (methode === "POST" ? { ok: true, meldung: "" } : {});
    const status = treffer ? treffer.status : 200;
    const versteckt = aus();
    if (pfad === "/api/apps" && json.apps) json.apps = json.apps.filter((a) => !versteckt.has(a.id));
    if (pfad === "/api/status") { if (json.routine) json.routine.oeffnen = false; json.aktuell = null; json.aktuell_typ = null; }   /* Besucher sehen zuerst die Startseite, nicht die Routine; die Kachel leuchtet */
    if (pfad === "/api/meintag" && methode === "GET") json = meinTag(json);
    if (pfad === "/api/eltern/daten" && json.spielzimmer) json.spielzimmer.forEach((a) => { if (versteckt.has(a.id)) a.aktiv = false; });
    return antwort(json, status);
  }
  window.fetch = demoFetch;

  /* Kein Status-Strom: start.js merkt das (onerror) und fragt /api/status regelmäßig */
  window.EventSource = class {
    constructor() { setTimeout(() => this.onerror?.(new Event("error")), 50); }
    addEventListener() {}
    close() {}
  };
  /* Töne von /api (Franzis Stimme, Aufnahmen) gibt es nicht - Audio still statt Fehler */
  const AudioEcht = window.Audio;
  window.Audio = function (quelle) {
    const a = new AudioEcht();
    if (quelle && !String(quelle).includes("/api/")) a.src = quelle;
    return a;
  };
  /* Kein Service Worker (Eltern-App offline): die Demo ist eine reine Webseite */
  if (navigator.serviceWorker) navigator.serviceWorker.register = () => new Promise(() => {});
  /* Kachel im Elternbereich aus-/eingeblendet: der Fernseher (anderer Rahmen) zeigt es gleich */
  window.addEventListener("storage", (e) => { if (e.key === AUS && /tv\.html$/.test(location.pathname)) location.reload(); });
  /* Anmelden im Elternbereich: jede PIN geht */
  new MutationObserver(() => {
    const pin = document.querySelector(".eh-pin:not([data-demo])");
    if (!pin) return;
    pin.dataset.demo = "1";
    pin.value = "1234";
    pin.insertAdjacentHTML("afterend", '<p class="demo-pin">Demo: einfach auf „Anmelden“ tippen – jede PIN geht.</p>');
  }).observe(document.documentElement, { childList: true, subtree: true });
  /* 9.0.13 Schau-Kacheln: Was einen echten Pi braucht, zeigt Bild und Erklärung (schau.json). start.js fragt hier vor dem Öffnen. */
  let schauListe = {};
  echt(BASIS + "demo/schau.json").then((a) => a.json()).then((l) => { schauListe = Object.fromEntries(l.filter((x) => x.id).map((x) => [x.id, x])); }).catch(() => {});
  const neu = (art, klasse, text) => { const k = document.createElement(art); if (klasse) k.className = klasse; if (text) k.textContent = text; return k; };
  function schau(id) {
    const x = schauListe[id === "ordner-retro" ? "games" : id];
    if (!x) return false;
    document.querySelector(".demo-schau")?.remove();
    let nr = 0;
    const seite = neu("section", "demo-schau"), text = neu("div", "demo-schau-text"), bild = neu("img"), punkte = neu("p", "demo-schau-punkte");
    seite.dataset.id = id;
    text.append(neu("h2", "", `${x.symbol} ${x.titel}`), ...x.text.map((t) => neu("p", "", t)));
    const zeige = () => { bild.src = x.bilder[nr].bild; punkte.textContent = x.bilder.length > 1 ? `◀ Bild ${nr + 1} von ${x.bilder.length} ▶` : ""; };
    if (x.bilder.length) { bild.alt = `So sieht „${x.titel}“ am Fernseher aus`; seite.append(bild); zeige(); } else seite.classList.add("ohne-bild");
    const zurueck = neu("button", "", "Zurück");
    text.append(punkte, neu("p", "demo-schau-hinweis", "In der Demo nur zum Ansehen."), zurueck);
    seite.append(text);
    const zu = () => { window.removeEventListener("keydown", taste, true); seite.remove(); };
    const taste = (e) => {
      e.preventDefault(); e.stopImmediatePropagation();
      if (e.repeat) return;
      const um = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (um && x.bilder.length > 1) { nr = (nr + um + x.bilder.length) % x.bilder.length; zeige(); }
      if (["Enter", " ", "Escape", "Backspace", "Home"].includes(e.key)) zu();
    };
    /* Am Fenster, vor allen anderen Lauschern. Erst nach dem Tastendruck, der die Kachel geöffnet hat. */
    setTimeout(() => { if (seite.isConnected) window.addEventListener("keydown", taste, true); }, 0);
    zurueck.addEventListener("click", (e) => { e.stopPropagation(); zu(); });
    bild.addEventListener("click", () => { if (x.bilder.length > 1) { nr = (nr + 1) % x.bilder.length; zeige(); } });
    document.body.append(seite);
    return true;
  }
  window.FernsehFranziDemo = { schau, zuruecksetzen() { localStorage.removeItem(AUS); localStorage.removeItem(MT); } };
})();
