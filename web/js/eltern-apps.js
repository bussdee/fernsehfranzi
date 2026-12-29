/* FernsehFranzi 8.0.146 – Eltern-Seite: Apps (Übersicht, Detailseite, Ordner, Reihenfolge) (aus eltern-handy.js ausgelagert).
 *
 * appsSeite(ctx) bekommt von der Seite, was sie teilt; die Daten vom Server reicht die Seite nach jedem Laden mit
 * setzeDaten(d) herein. Die Seite legt das Modul am Ende von elternHandy() an und leitet mit kleinen function-
 * Weiterleitungen dorthin weiter (so dürfen sich die Teile gegenseitig aufrufen). */
import { hole, sende, el, BEREICHE, bereichVon } from "./gemeinsam.js";
import { zeige, fehlerText, speichere, einstellung, knopf, karte, hilfe, zeile, eingabe, zahl, schalter, segment, auswahl, nachBuchstaben } from "./eltern-helfer.js";
import { appAusprobieren, fernseherAnsehen, zumAnsehen, PROBE_APPS } from "./eltern-ausprobieren.js";   /* 8.0.168 */

const SYMBOL_WAHL = [["film", "🎬 Film"], ["musik", "🎵 Musik"], ["lernen", "🎓 Lernen"], ["buch", "📚 Buch"],
                     ["haus", "🏠 Haus"], ["spiel", "🕹️ Spiel"], ["stern", "⭐ Stern"], ["web", "🌐 Internet"],
                     ["malen", "🎨 Malen"], ["tier", "🐾 Tiere"], ["ball", "⚽ Sport"], ["mond", "🌙 Mond"], ["video", "▶️ Video"], ["kiste", "🧰 Kiste"]];
/* 4.6: Wovon geht die Zeit ab? Bildschirmzeit · Gaming-Zeit (Teil der Bildschirmzeit) · nur ein eigenes Limit · kein Limit.
 * Optional zusätzlich „höchstens X min“ je App. Sperrzeiten gelten für alle Apps. */
const ZEIT_WAHL = [["zaehlt", "Bildschirmzeit"], ["gaming", "Gaming-Zeit"], ["internet", "Internet-Zeit"], ["multimedia", "Multimedia-Zeit"],
                   ["limit", "Nur eigenes Limit"], ["frei", "Kein Limit"]];      /* 8.0.10: Internet und Multimedia */
const ZEIT_KURZ = { zaehlt: "Bildschirmzeit", gaming: "Gaming-Zeit", internet: "Internet-Zeit", multimedia: "Multimedia-Zeit", limit: "eigenes Limit", frei: "kein Limit" };
const ZEIT_ERKLAERT = {
  zaehlt: "Zieht von der Bildschirmzeit ab (Zeit → Spielzeit & Sperrzeiten).",
  gaming: "Zieht von der Bildschirmzeit UND von der Gaming-Zeit ab – Spiele sind ein Teil der Bildschirmzeit.",
  internet: "Zieht von der Bildschirmzeit UND von der Internet-Zeit ab (z. B. Kinder-Browser, Webseiten).",
  multimedia: "Zieht von der Bildschirmzeit UND von der Multimedia-Zeit ab (Filme, YouTube, Plex …).",
  limit: "Kostet keine Bildschirmzeit, hat aber eine eigene Höchstgrenze am Tag (unten eintragen).",
  frei: "Kostet keine Zeit – nur die Sperrzeiten gelten.",
};
const hatLimit = (app) => { const l = app.limit_min; return typeof l === "number" ? l > 0 : Boolean(l && (l.schultag || l.frei)); };
const zeitart = (app) => (["zaehlt", "gaming", "internet", "multimedia"].includes(app.zeit) ? app.zeit : hatLimit(app) ? "limit" : "frei");
const TYP_NAME = { web: "Webseite", hoerbuch: "Hörbücher", konsole: "Retro-Spiele", desktop: "Programm", youtube: "YouTube", video: "Videos" };

export function appsSeite({ apps, geheZu, laden, menueFuerApp, offenerBereich, zeichne }) {
  let d = null;                     /* Daten vom Server - setzt die Seite nach jedem Laden */

  /* ================================================================ Apps */
  /* 4.6: eingebaute Spiele speichern - je Spiel an/aus, Zeitart, Limit, Sperrzeiten, Bewegungspause */
  const SPIELZIMMER_FELDER = ["aktiv", "zeit", "limit_min", "sperr_erlaubt", "bewegung", "erst_lernen", "bereich", "lernen"];   /* 8.0.64; 8.0.184: bereich; 8.0.199: lernen */
  const spielzimmer = (opt) => einstellung("spielzimmer", Object.fromEntries((d.spielzimmer || []).map((a) =>
    [a.id, Object.fromEntries(SPIELZIMMER_FELDER.filter((f) => a[f] !== undefined).map((f) => [f, a[f]]))])), opt);
  /* Handy-Spiele und Fotoalbum haben schon einen eigenen Schalter - die Kachel nutzt genau den */
  const EIGENER_SCHALTER = {
    "spiel-handys": { lies: () => Boolean(d.einstellungen.handyspiele?.aktiv),
      setze: (an) => { d.einstellungen.handyspiele = { ...(d.einstellungen.handyspiele || {}), aktiv: an }; einstellung("handyspiele", d.einstellungen.handyspiele, { sofort: true }); } },
    "spiel-fotoalbum": { lies: () => Boolean(d.einstellungen.fotoalbum?.erlaubt),
      setze: (an) => { d.einstellungen.fotoalbum = { ...(d.einstellungen.fotoalbum || {}), erlaubt: an }; einstellung("fotoalbum", d.einstellungen.fotoalbum, { sofort: true }); } },
    /* 8.0.209: Netzwerk - die Seiten der Projekte haben ihren eigenen Schalter (Kachel zeigt sich nur, wenn er an ist) */
    "spiel-kinderwelten": { lies: () => Boolean(d.kinderwelten?.aktiv),
      setze: (an) => { d.kinderwelten = { ...(d.kinderwelten || {}), aktiv: an }; einstellung("kinderwelten", { ...d.kinderwelten }, { sofort: true }); } },
    "spiel-radar": { lies: () => Boolean(d.radar?.aktiv),
      setze: (an) => { d.radar = { ...(d.radar || {}), aktiv: an }; einstellung("radar", { aktiv: an, stadtteil: d.radar.stadtteil || "" }, { sofort: true }); } },
  };
  /* 8.0.209: Bereich „Netzwerk“ - Sebastians Projekte, je Projekt ein Hauptschalter für alle seine Kacheln */
  const NETZWERK = [
    { name: "Klassenkiste", symbol: "🎓", adresse: "klassenkiste.eu", ids: ["klassenkiste", "spiel-schule", "spiel-karaoke"],
      text: "Lernplattform der Klasse: die Seite selbst, „Schule“ (Stundenplan, Hausaufgaben, Termine) und Karaoke mit den Liedern der Klasse." },
    { name: "Kinderwelten", symbol: "📖", adresse: "app.familienfabrik.at", ids: ["kinderwelten", "spiel-kinderwelten", "spiel-detektiv"],
      text: "Die Kinder-App der Familienfabrik: als ganze App, als „Geschichten & Rätsel“ in großer Schrift zum Selberlesen und als „Detektiv & Abenteuer“ zum Spielen." },
    { name: "Familienradar", symbol: "🗺️", adresse: "radar.familienfabrik.at", ids: ["spiel-radar"],
      text: "Ausflugstipps für Familien – am Fernseher mit Filter „Bei Regen“, „Kostenlos“ und „Überrasch mich“, QR-Code zur Ortsseite." },
  ];
  function netzwerkKarte(liste, neu) {
    const projekte = NETZWERK.map((p) => {
      const drin = liste.filter((x) => p.ids.includes(x.app.id));
      const an = drin.filter((x) => appAn(x.app)).length;
      const sch = schalter(an > 0, (ein) => {
        for (const x of drin) {
          if (EIGENER_SCHALTER[x.app.id]) EIGENER_SCHALTER[x.app.id].setze(ein);
          x.app.aktiv = ein;
        }
        if (drin.some((x) => !x.eingebaut)) apps({ sofort: true });
        if (drin.some((x) => x.eingebaut)) spielzimmer({ sofort: true });
        neu?.();
      });
      sch.setAttribute("aria-label", `${p.name} einschalten`);
      return el("div", { class: "eh-netzwerk-projekt" + (an ? "" : " eh-aus") },
        el("div", { class: "eh-netzwerk-kopf" }, el("span", { class: "eh-netzwerk-symbol", text: p.symbol }),
          el("div", {}, el("b", { text: p.name }), el("small", { text: `${p.adresse} · ${an} von ${drin.length} Kacheln an` })), sch),
        el("p", { class: "eh-hilfe", text: p.text }));
    });
    return karte("🔗 Unser Netzwerk", hilfe("Eure eigenen Projekte. Jede Kachel liegt in ihrem passenden Bereich der Startseite. Der Schalter je Projekt " +
      "schaltet alle seine Kacheln ein oder aus; darunter lässt sich jede Kachel einzeln einstellen."), ...projekte);
  }
  const appAn = (app) => (EIGENER_SCHALTER[app.id] ? EIGENER_SCHALTER[app.id].lies() && app.aktiv !== false : app.aktiv !== false);

  /* ================================================================ 6.9.38: Apps - Übersicht und Detailseite */
  /* 8.0.209: Familienradar - Stadtteil (leer = alle) und wie viele Orte gerade zu sehen sind */
  function karteRadar() {
    const rd = d.radar || (d.radar = { aktiv: false, stadtteil: "" });
    const stand = el("p", { class: "eh-hilfe", text: rd.aktiv ? "Frage das Familienradar …" : "Ausgeschaltet." });
    if (rd.aktiv) hole("/api/eltern/radar").then((r) => { stand.textContent = r.fehler ? `⚠️ ${r.fehler}` : `✔ ${r.orte} Orte im Radar.`; })
      .catch((f) => { stand.textContent = `⚠️ ${fehlerText(f)}`; });
    const feld = eingabe(rd.stadtteil || "", () => {}, { placeholder: "leer = alle Stadtteile", maxlength: "60" });
    feld.addEventListener("change", () => { rd.stadtteil = feld.value.trim(); einstellung("radar", { aktiv: rd.aktiv, stadtteil: rd.stadtteil }, { feld, sofort: true }); });
    return karte("🗺️ Ausflugs-Radar (Familienradar)",
      hilfe("Kachel „Ausflugs-Radar“: Ausflugstipps von radar.familienfabrik.at – nur lesen, ohne Anmeldung. Zu jedem Ort zeigt der " +
            "Fernseher einen QR-Code; damit öffnet ihr die Ortsseite am Handy."),
      zeile("Ausflugs-Radar einschalten", schalter(rd.aktiv, (an) => { rd.aktiv = an; einstellung("radar", { aktiv: an, stadtteil: rd.stadtteil || "" }, { sofort: true }); })),
      zeile("Nur dieser Stadtteil", feld), stand);
  }
  const alleApps = () => [...d.apps.map((app) => ({ app, eingebaut: false })),
                          ...(d.spielzimmer || []).map((app) => ({ app, eingebaut: true }))];
  const startBereich = ({ app, eingebaut }) => bereichVon(eingebaut ? { ...app, typ: app.typ || "spiel" } : app);
  const nichtEingerichtet = ({ app, eingebaut }) => !eingebaut && !app.start && !["konsole", "youtube"].includes(app.typ);
  function appText({ app, eingebaut }) {
    const l = app.limit_min;
    const limit = !hatLimit(app) ? "" : typeof l === "number" ? ` · höchstens ${l} min` : ` · höchstens ${l.schultag ?? "–"}/${l.frei ?? "–"} min`;
    const erlaubt = app.sperr_erlaubt === "alle" ? " · auch in Sperrzeiten" :
      (app.sperr_erlaubt || []).length ? ` · erlaubt in: ${app.sperr_erlaubt.join(", ")}` : "";
    return (appAn(app) ? "" : "ausgeschaltet · ") + (eingebaut ? "" : `${TYP_NAME[app.typ] || app.typ} · `) +
      ZEIT_KURZ[zeitart(app)] + limit + erlaubt + (nichtEingerichtet({ app, eingebaut }) ? " · ⚠️ nicht eingerichtet" : "") +
      (app.nur_franzi ? " · nur in Franzis Zimmer" : "") +                                                        /* 8.1 */
      (programmInfo(app.id) && !programmInfo(app.id).installiert ? " · 📦 nicht installiert" : "");
  }
  /* 8.0.245: freie Programme (Tux Paint, Sonic Pi …) - Pi-3-Bewertung und Installationsbefehl */
  const programmInfo = (id) => (d.programme || []).find((p) => p.id === id);
  function programmKarte(app) {
    const p = programmInfo(app.id);
    if (!p) return null;
    return el("div", { class: "eh-karte" },
      el("p", { class: "eh-hilfe", text: p.text }),
      el("p", { class: "eh-hilfe", text: p.installiert ? "✔ Auf diesem Fernseher installiert. Läuft abgeschirmt: eigener Ordner, kein Internet, kein Weg zum Linux-Desktop. Zurück mit Home, Guide oder langem EXIT." :
        "📦 Noch nicht installiert. Einmal am Fernseher im Terminal ausführen (Eltern-Desktop oder per SSH), danach ist die Kachel startklar:" }),
      p.installiert ? null : el("code", { text: p.befehl }));
  }
  function sichtbarSchalter(e, danach) {
    const { app, eingebaut } = e, speichern = eingebaut ? spielzimmer : apps;
    const sch = schalter(appAn(app), (an) => {
      if (EIGENER_SCHALTER[app.id]) { EIGENER_SCHALTER[app.id].setze(an); if (an && app.aktiv === false) { app.aktiv = true; speichern({ sofort: true }); } }
      else { app.aktiv = an; speichern({ sofort: true }); }
      danach?.();
    });
    sch.setAttribute("aria-label", `${app.name} auf der Startseite zeigen`);
    sch.addEventListener("click", (ev) => ev.stopPropagation());
    return sch;
  }

  let appSuche = "", appFilter = "alle";
  const APP_FILTER = [["alle", "Alle"], ["aus", "Aus"], ["offen", "⚠️ Einrichten"], ["zeit", "⏱ Zeit"]];
  const passt = (e) => (!appSuche || e.app.name.toLowerCase().includes(appSuche)) &&
    (appFilter === "alle" || (appFilter === "aus" && !appAn(e.app)) || (appFilter === "offen" && nichtEingerichtet(e)) ||
     (appFilter === "zeit" && ["zaehlt", "gaming"].includes(zeitart(e.app))));

  /* 8.0.46: Apps neu - Startseite = je Bereich eine Karte mit Zahlen; ein Tipp öffnet die Liste dieses Bereichs
     (Schalter, Reihenfolge, Zeit für alle). Suche und Filter zeigen die Treffer aus allen Bereichen. */
  function seiteApps() {
    const offen = offenerBereich();                             /* 8.0.146: veränderlich - bei jedem Zeichnen frisch holen */
    const e = offen && alleApps().find((x) => x.app.id === offen);
    if (e) return appDetail(e);
    const liste = alleApps();
    const bereichOffen = offen && offen.startsWith("bereich-") ? BEREICHE.find((b) => "bereich-" + b.id === offen) : null;
    if (bereichOffen) return appBereich(bereichOffen, liste);
    const inhalt = el("div", { class: "eh-app-gruppen" });
    const zeige_ = () => {
      if (appSuche || appFilter !== "alle") {                    /* Treffer aus allen Bereichen */
        inhalt.replaceChildren(...BEREICHE.map((b) => {
          const drin = sortiert(b.id, liste.filter((x) => startBereich(x) === b.id && passt(x)));
          return drin.length ? el("section", { class: "eh-karte eh-gruppe", "data-gruppe": b.id },
            el("h3", { class: "eh-gruppe-kopf" }, el("span", { text: `${b.symbol} ${b.name}` }), el("small", { text: `${drin.length}` })),
            ...drin.map((x) => appZeile(x))) : null;
        }).filter(Boolean));
        if (!inhalt.children.length) inhalt.append(hilfe("Keine App passt zur Suche."));
        return;
      }
      inhalt.replaceChildren(el("div", { class: "eh-bereich-raster" }, ...BEREICHE.map((b) => {
        const drin = liste.filter((x) => startBereich(x) === b.id);
        if (!drin.length) return null;
        const an = drin.filter((x) => appAn(x.app)).length, offen_ = drin.filter(nichtEingerichtet).length;
        const k = el("button", { type: "button", class: "eh-bereich-karte", "data-gruppe": b.id },
          el("span", { class: "eh-bereich-symbol", text: b.symbol }),
          el("b", { text: b.name }),
          el("small", { text: `${an} an` + (drin.length - an ? ` · ${drin.length - an} aus` : "") }),
          offen_ ? el("small", { class: "eh-warn", text: `⚠️ ${offen_} einrichten` }) : null);
        k.addEventListener("click", () => geheZu("apps", "bereich-" + b.id));
        return k;
      }).filter(Boolean)));
    };
    const suche = el("input", { type: "search", placeholder: "🔍 App suchen …", class: "eh-breit eh-suche", value: appSuche });
    suche.addEventListener("input", () => { appSuche = suche.value.trim().toLowerCase(); zeige_(); });
    const filter = segment(APP_FILTER, appFilter, (w) => { appFilter = w; zeige_(); });
    zeige_();
    const offenZahl = liste.filter(nichtEingerichtet).length;
    return [el("h2", { class: "eh-reiter-titel", text: "Apps" }),
            hilfe("Hier stellt ihr für alle Apps dasselbe ein: an/aus, Zeit, Lernzeit, Bewegungspause, Bereich und Reihenfolge – je Bereich der " +
                  "Startseite eine Karte. Was eine App sonst noch braucht (Inhalte, Ordner, Listen), steht in ihrem eigenen Menüeintrag („Einstellungen ›“)."),
            el("div", { class: "eh-app-werkzeug" }, suche, filter),
            offenZahl ? el("p", { class: "eh-hinweis-warn", text: `⚠️ ${offenZahl} ${offenZahl === 1 ? "App muss" : "Apps müssen"} noch eingerichtet werden.` }) : null,
            inhalt, neueApp()].filter(Boolean);
  }
  function appBereich(b, liste) {
    const box = el("div");
    const zeige_ = () => {
      const drin = sortiert(b.id, liste.filter((x) => startBereich(x) === b.id));
      box.replaceChildren(b.id === "familie" ? netzwerkKarte(liste, zeige_) : "", el("section", { class: "eh-karte eh-gruppe", "data-gruppe": b.id },
        zeitFuerAlle(b, drin), ...drin.map((x, i) => appZeile(x, { bereich: b.id, oben: i === 0, unten: i === drin.length - 1, neu: zeige_ }))));
    };
    zeige_();
    const zurueck = el("a", { href: "#apps", class: "eh-zurueck", text: "‹ Alle Bereiche" });
    zurueck.addEventListener("click", (ev) => { ev.preventDefault(); geheZu("apps"); });
    return [el("div", { class: "eh-detail-kopf" }, zurueck, el("h2", { class: "eh-reiter-titel", text: `${b.symbol} ${b.name}` })),
            hilfe("↑ ↓ ändert die Reihenfolge auf der Startseite. Ein Tipp auf den Namen öffnet Zeit & Regeln der App, „Einstellungen ›“ ihre Inhalte."), box];
  }

  /* 6.9.52: Reihenfolge je Bereich (wie auf der Startseite) */
  const reihenfolge = () => (d.kachel_reihenfolge = d.kachel_reihenfolge || {});
  function sortiert(bereich, liste_) {
    const r = reihenfolge()[bereich] || [];
    const rang = (x) => { const i = r.indexOf(x.app.id); return i < 0 ? 1e6 : i; };
    return liste_.map((x, i) => [x, i]).sort((a, b) => rang(a[0]) - rang(b[0]) || a[1] - b[1]).map(([x]) => x);
  }
  function verschiebe(bereich, id, schritt, neu) {
    const alle_ = sortiert(bereich, alleApps().filter((x) => startBereich(x) === bereich)).map((x) => x.app.id);
    const i = alle_.indexOf(id), j = i + schritt;
    if (i < 0 || j < 0 || j >= alle_.length) return;
    [alle_[i], alle_[j]] = [alle_[j], alle_[i]];
    const r = reihenfolge();
    if (Object.keys(r).length > 10) for (const k of Object.keys(r)) if (!BEREICHE.some((b) => b.id === k)) delete r[k];   /* v9: alte Bereiche; der Server nimmt höchstens 12 */
    r[bereich] = alle_;
    einstellung("kachel_reihenfolge", reihenfolge(), { sofort: true });
    neu();
  }

  function appZeile(e, ort = null) {
    const { app } = e;
    const unter = el("small", { text: appText(e) });
    const zeile_ = el("div", { class: "eh-app-zeile" + (appAn(app) ? "" : " eh-aus"), "data-app": app.id });
    const name = el("button", { type: "button", class: "eh-app-name" }, el("b", { text: app.name }), unter);
    name.addEventListener("click", () => geheZu("apps", app.id));
    const pfeile = ort && !appSuche && appFilter === "alle" ? el("span", { class: "eh-pfeile" },
      ...[["↑", -1, ort.oben], ["↓", 1, ort.unten]].map(([t, s_, aus]) => {
        const k = el("button", { type: "button", class: "eh-knopf rund", text: t, "aria-label": t === "↑" ? "nach oben" : "nach unten" });
        k.disabled = aus;
        k.addEventListener("click", (ev) => { ev.stopPropagation(); verschiebe(ort.bereich, app.id, s_, ort.neu); });
        return k;
      })) : null;
    zeile_.append(...[pfeile, name, schnellSchalter(e, einstellungenLink(app)), sichtbarSchalter(e, () => { unter.textContent = appText(e); zeile_.classList.toggle("eh-aus", !appAn(app)); }),
                  el("span", { class: "eh-pfeil", text: "›" })].filter(Boolean));
    return zeile_;
  }

  /* 8.0.83: „Erst nach dem Lernen“ und „Bewegungspause“ direkt in der Liste (vorher nur auf der Detailseite der App).
     Gleiche Felder und Vorgaben wie auf der Detailseite; Lern-Apps sind nie „erst nach dem Lernen“. */
  function schnellSchalter(e, link = null) {
    const { app, eingebaut } = e;
    const speichern = eingebaut ? spielzimmer : apps;
    const knopf_ = (text, titel, an, setze) => {
      const k = el("button", { type: "button", class: "eh-app-chip" + (an ? " an" : ""), "aria-pressed": String(an), title: titel, "aria-label": titel, text });
      k.addEventListener("click", (ev) => {
        ev.stopPropagation();
        an = !an; k.classList.toggle("an", an); k.setAttribute("aria-pressed", String(an));
        setze(an); speichern({ sofort: true });
      });
      return k;
    };
    const teile = [];
    /* 8.0.199: Lernzeit für jede App wählbar, auch für eingebaute */
    teile.push(knopf_("🎓 Lernzeit", "Zählt als Lernzeit (Diamanten fürs Lernen, Lern-Check, nie durch Erst-dann gesperrt)", !!app.lernen,
                      (an) => { app.lernen = an; }));
    if (!app.lernen) teile.push(knopf_("📚 erst lernen", "Erst nach dem Lernen (Erst-dann)", app.erst_lernen ?? zeitart(app) === "gaming",
                                       (an) => { app.erst_lernen = an; }));
    teile.push(knopf_("🤸 Pause", "Bewegungspause", app.bewegung ?? ["zaehlt", "gaming", "internet", "multimedia"].includes(app.zeit),
                      (an) => { app.bewegung = an; }));
    if (link) teile.push(link);
    return el("span", { class: "eh-app-schalter" }, ...teile);
  }

  /* 6.9.39: Zeit für alle Apps eines Bereichs auf einmal (eine Sammel-Einstellung, kein neues Datenmodell:
     sie setzt die Felder jeder App; danach kann jede App einzeln abweichen) */
  const limitKurz = (app) => { const l = app.limit_min; return !hatLimit(app) ? "" : typeof l === "number" ? `${l}` : `${l.schultag ?? "–"}/${l.frei ?? "–"}`; };
  function zeitFuerAlle(b, drin) {
    const arten = new Set(drin.map(({ app }) => zeitart(app) + "|" + limitKurz(app)));
    const erste = drin[0].app;
    const stand = arten.size === 1 ? ZEIT_KURZ[zeitart(erste)] + (limitKurz(erste) ? ` · höchstens ${limitKurz(erste)} min` : "") : "unterschiedlich";
    let wahl = arten.size === 1 ? zeitart(erste) : "gaming";
    const lim = { schultag: "", frei: "" };
    if (arten.size === 1 && typeof erste.limit_min === "object" && erste.limit_min) Object.assign(lim, erste.limit_min);
    const limitBox = el("div");
    const feld = (art) => eingabe(lim[art] ?? "", (v) => { lim[art] = v; }, { type: "number", min: 1, max: 600, placeholder: "–", class: "eh-zahl" });
    const zeigeLimit = () => limitBox.replaceChildren(...(wahl === "frei" ? [] : [
      zeile("höchstens am Schultag", feld("schultag"), el("small", { text: "min" })),
      zeile("höchstens Wochenende/Ferien", feld("frei"), el("small", { text: "min" }))]));
    zeigeLimit();
    const box = el("details", { class: "eh-alle" },
      el("summary", {}, el("span", { text: "⏱ Zeit für alle" }), el("small", { text: stand })),
      hilfe(`Setzt alle ${drin.length} Apps in „${b.name}“ auf einmal. Einzelne Apps könnt ihr danach auf ihrer Seite anders einstellen.`),
      segment(ZEIT_WAHL, wahl, (w) => { wahl = w; zeigeLimit(); }), limitBox,
      knopf(`Für alle ${drin.length} übernehmen`, async () => {
        const zahl_ = (v) => (v === "" || v == null ? null : Math.max(1, Math.min(600, +v)));
        const neuLimit = Object.fromEntries(["schultag", "frei"].map((a) => [a, zahl_(lim[a])]).filter(([, v]) => v));
        for (const { app } of drin) {
          if (wahl === "frei") { app.zeit = "frei"; delete app.limit_min; continue; }
          app.zeit = wahl === "limit" ? "frei" : wahl;
          if (Object.keys(neuLimit).length) app.limit_min = { ...neuLimit };
          else if (wahl === "limit") app.limit_min = { schultag: 30, frei: 60 };
          else delete app.limit_min;
        }
        const eigene = drin.some((e) => !e.eingebaut), eingebaute = drin.some((e) => e.eingebaut);
        if (eigene) await sende("/api/eltern/apps", { apps: d.apps });
        if (eingebaute) await sende("/api/eltern/einstellungen", { einstellungen: { spielzimmer: Object.fromEntries((d.spielzimmer || []).map((a) =>
          [a.id, Object.fromEntries(SPIELZIMMER_FELDER.filter((f) => a[f] !== undefined).map((f) => [f, a[f]]))])) } });
        zeichne();
      }, "haupt", "Für alle übernommen ✔"));
    return box;
  }

  /* 8.0.271: Inhalte einer App stehen in IHREM Menüeintrag - hier nur der Weg dorthin */
  function einstellungenLink(app, klasse = "eh-app-link") {
    const m = menueFuerApp(app.id);
    if (!m) return null;
    const a = el("a", { href: "#" + m.id, class: klasse, title: `${m.titel} öffnen` }, el("span", { text: "Einstellungen ›" }));
    a.addEventListener("click", (ev) => { ev.preventDefault(); ev.stopPropagation(); geheZu(null, m.id); });
    return a;
  }
  /* Kopf eines Menüeintrags: die Kacheln, die dazugehören, mit Schalter und „Zeit & Regeln ›“ */
  function appLeiste(ids) {
    const drin = alleApps().filter((x) => ids.includes(x.app.id));
    if (!drin.length) return null;
    return el("div", { class: "eh-app-leiste" }, ...drin.map((e) => {
      const zeit = el("a", { href: "#apps/" + e.app.id, class: "eh-app-link", text: "Zeit & Regeln ›" });
      zeit.addEventListener("click", (ev) => { ev.preventDefault(); geheZu("apps", e.app.id); });
      const unter = el("small", { text: appText(e) });
      return el("div", { class: "eh-app-leiste-zeile" + (appAn(e.app) ? "" : " eh-aus") },
        el("div", { class: "eh-app-name" }, el("b", { text: `Kachel „${e.app.name}“` }), unter),
        zeit, sichtbarSchalter(e, () => { unter.textContent = appText(e); }));
    }));
  }
  /* Suche: App-Namen → ihr Menüeintrag (sonst ihre Zeile in der App-Liste) */
  function appTreffer(text) {
    return alleApps().filter((x) => x.app.name.toLowerCase().includes(text)).map((x) => {
      const m = menueFuerApp(x.app.id);
      return { symbol: m ? m.symbol : "🧩", titel: x.app.name, ort: m ? `App · ${m.titel}` : "App · Zeit & Regeln",
               ziel: m ? [null, m.id] : ["apps", x.app.id] };
    });
  }
  const karteNetzwerk = () => { const box = el("div"); const neu = () => box.replaceChildren(netzwerkKarte(alleApps(), neu)); neu(); return box; };

  /* 6.9.41: Archiv-Ordner (Filme, Musik) - Ordner eintragen, Inhalt laden, Einträge einzeln freigeben; Filme als Belohnung */
  /* 8.0.25: Cover, Beschreibungen und Titellisten per Knopf (MusicBrainz / TMDB mit eigenem Schlüssel) */
  function karteMetadaten(art) {
    const film = art === "video";
    const md = d.einstellungen.metadaten = d.einstellungen.metadaten || {};
    const stand = el("small", { class: "eh-hilfe" });
    let uhr = 0;
    const zeigeStand = (st) => {
      const s_ = st || d.metadaten_stand || {};
      stand.textContent = s_.laeuft ? `⏳ Hole Infos … ${s_.fertig} von ${s_.gesamt || "?"} (gefunden: ${s_.gefunden})`
        : `${film ? s_.filme ?? 0 : s_.musik ?? 0} ${film ? "Filme/Serien" : "Alben"} mit Infos` + (s_.fehler ? ` · ⚠️ ${s_.fehler}` : "");
      clearTimeout(uhr);
      if (s_.laeuft) uhr = setTimeout(() => {                    /* 9.0.3: nur, solange die Karte zu sehen ist - sonst fragte jede ersetzte Karte ewig weiter */
        if (!stand.isConnected) return;
        hole("/api/eltern/metadaten").then((n) => { d.metadaten_stand = n; zeigeStand(n); })
          .catch((e) => { stand.textContent = "⚠️ Stand nicht abrufbar: " + fehlerText(e); });              /* 8.0.144 (F4) */
      }, 2500);
    };
    zeigeStand();
    const holen = (neu) => sende("/api/eltern/metadaten", { art, neu }).then((n) => { d.metadaten_stand = n; zeigeStand(n); return n; });
    return karte(film ? "🎞️ Cover & Beschreibungen" : "💿 Cover & Titellisten",
      hilfe(film ? "Holt für jeden freigegebenen Film und jede Serie Poster, Jahr und eine kurze Beschreibung von TMDB (The Movie Database) – " +
                   "dazu die Altersfreigabe. Neue Filme kommen von selbst dazu, alles andere, wenn ihr den Knopf drückt. Dafür braucht ihr einen kostenlosen TMDB-Schlüssel."
                 : "Holt für jedes Album (Künstler-Ordner → Album-Ordner) Cover, Jahr und Titelliste von MusicBrainz – ohne Konto, nur wenn ihr " +
                   "den Knopf drückt, gespeichert auf dem Fernseher. Bei vielen Alben dauert das eine Stunde oder länger, der Fernseher läuft normal weiter. Eigene Cover im Ordner (cover.jpg) bleiben, wo nichts gefunden wird."),
      film ? el("div", { class: "eh-feld" }, el("span", { text: "TMDB-Schlüssel (API-Schlüssel v3, wird danach nicht mehr angezeigt)" }),
        eingabe(md.tmdb || "", (v, i) => { md.tmdb = v.trim(); einstellung("metadaten", md, { feld: i }); },
          { type: "password", class: "eh-breit", autocomplete: "off", placeholder: "API-Schlüssel (32 Zeichen)" })) : null,
      el("div", { class: "eh-reihe" }, knopf("🔎 Infos holen", () => holen(false), "haupt", "Läuft ✔"), knopf("Alles neu holen", () => holen(true), "leise", "Läuft ✔")),
      stand,
      film ? hilfe("Dieses Produkt nutzt die TMDB-API, ist aber nicht von TMDB unterstützt oder zertifiziert.")
           : hilfe("Daten: MusicBrainz und Cover Art Archive (frei nutzbar)."));
  }

  /* 8.0.17: Playlisten - ihr legt Listen an, euer Kind füllt sie am Fernseher (beim Lied 📋) */
  function kartePlaylisten() {
    const pl = d.einstellungen.playlisten = d.einstellungen.playlisten || d.playlisten || [];
    const speichernP = (opt) => einstellung("playlisten", pl.filter((p) => p.name.trim()), opt);
    const SYMBOLE = ["🎉", "🌙", "🚗", "💃", "🎂", "🎄", "☀️", "🏃", "🧸", "🎵"].map((x) => [x, x]);
    const box = el("div", { class: "eh-liste" });
    const zeichne = () => box.replaceChildren(...pl.map((p, n) => el("div", { class: "eh-reihe eng eh-playlist" },
      auswahl(SYMBOLE, p.symbol || "🎵", (v) => { p.symbol = v; speichernP({ sofort: true }); }),
      eingabe(p.name, (v, i) => { p.name = v; if (v.trim()) speichernP({ feld: i }); }, { type: "text", maxlength: 30, class: "eh-breit", placeholder: "Name der Liste" }),
      knopf("×", () => { pl.splice(n, 1); zeichne(); speichernP({ sofort: true }); return Promise.resolve(); }, "rund", ""))));
    zeichne();
    return karte("📋 Playlisten",
      hilfe("Am Fernseher drückt euer Kind in einem Album beim Lied auf 📋 und wählt eine Liste. Die Listen stehen oben auf der Musik-Seite " +
            "und spielen wie ein Album. Name oder Symbol ändern behält die Lieder; × löscht die Liste."),
      box,
      pl.length < 8 ? knopf("+ Liste", () => {
        let id = "liste-1"; for (let i = 1; pl.some((p) => p.id === id); i++) id = "liste-" + i;
        pl.push({ id, name: "Neue Liste", symbol: "🎵" }); zeichne(); speichernP({ sofort: true }); return Promise.resolve(); }, "leise", "") : null);
  }
  function karteArchiv(art) {
    const a = d.archiv = d.archiv || {};
    const x = a[art] = Object.assign({ ordner: "", freigaben: {} }, a[art] || {});
    const speichernA = (opt) => einstellung("archiv", d.archiv, opt);
    const film = art === "video";
    const liste = el("div", { class: "eh-liste eh-archiv-liste" });
    const stand = el("p", { class: "eh-hilfe" });
    let eintraege = [], sucht = "", nur = "alle";
    const offen = new Set(), VIELE = 12;
    /* 9.0.8: bei vielen Einträgen (jede Band ein Ordner) suchen, filtern und nach Buchstaben zugeklappt statt einer endlosen Liste */
    const suchfeld = el("input", { type: "search", class: "eh-breit", placeholder: film ? "Film oder Ordner suchen" : "Band oder Album suchen", "aria-label": film ? "Film-Archiv durchsuchen" : "Musik-Archiv durchsuchen" });
    suchfeld.addEventListener("input", () => { sucht = suchfeld.value.trim().toLowerCase(); zeichneListe(); });
    const werkzeuge = el("div", { class: "eh-archiv-werkzeuge", hidden: true }, suchfeld, segment([["alle", "Alle"], ["an", "Freigegeben"], ["aus", "Nicht frei"]], nur, (w) => { nur = w; zeichneListe(); }));
    const zeichneListe = () => {
      const n = eintraege.filter((e) => x.freigaben[e.pfad]).length, viele = eintraege.length > VIELE;      /* nur was im Ordner liegt - alte Freigaben zählen nicht mit */
      werkzeuge.hidden = !viele;
      liste.classList.toggle("dicht", viele);
      stand.textContent = !x.ordner ? "Noch kein Ordner eingetragen." : eintraege.length ? `${n} von ${eintraege.length} freigegeben.` : stand.textContent;
      const eintrag = (e) => {
        const fr = x.freigaben[e.pfad];
        const reihe = el("div", { class: "eh-eintrag spalte eh-archiv", "data-pfad": e.pfad });
        reihe.append(zeile(`${e.ordner ? "📁" : film ? "🎬" : "🎵"} ${e.name}`, schalter(Boolean(fr), (an) => {
          if (an) x.freigaben[e.pfad] = film ? { frei: false, sperre: false } : {}; else delete x.freigaben[e.pfad];
          zeichneListe(); speichernA({ sofort: true });
        })));
        if (fr && film) {
          const chip = (feld, text) => {
            const k = el("button", { type: "button", class: fr[feld] ? "an" : "", text });
            k.addEventListener("click", () => { fr[feld] = !fr[feld]; k.classList.toggle("an", fr[feld]); speichernA({ sofort: true }); });
            return k;
          };
          reihe.append(el("div", { class: "eh-tage eh-chips-breit" }, chip("frei", "🎁 zählt nicht zur Zeit"), chip("sperre", "🌙 auch in Sperrzeiten")));
        }
        return reihe;
      };
      const passt = !viele ? eintraege : eintraege.filter((e) => e.name.toLowerCase().includes(sucht) && (nur === "alle" || Boolean(x.freigaben[e.pfad]) === (nur === "an")));
      if (!viele) return liste.replaceChildren(...eintraege.map(eintrag));
      if (!passt.length) return liste.replaceChildren(el("p", { class: "eh-hilfe", text: "Nichts gefunden." }));
      if (sucht || passt.length <= VIELE) return liste.replaceChildren(el("div", { class: "eh-archiv-raster" }, ...passt.map(eintrag)));
      liste.replaceChildren(...nachBuchstaben(passt, (e) => e.name).map((g) => {
        const raster = el("div", { class: "eh-archiv-raster" }), frei = g.es.filter((e) => x.freigaben[e.pfad]).length;
        const gruppe = el("details", { class: "eh-mt-gruppe eh-archiv-gruppe" }, el("summary", {}, el("span", { text: g.von === g.bis ? g.von : `${g.von} – ${g.bis}` }), el("small", { text: `${frei} von ${g.es.length} frei` })), raster);
        gruppe.open = offen.has(g.von);
        if (gruppe.open) raster.replaceChildren(...g.es.map(eintrag));
        gruppe.addEventListener("toggle", () => { if (!gruppe.isConnected) return; if (gruppe.open) { offen.add(g.von); if (!raster.children.length) raster.replaceChildren(...g.es.map(eintrag)); } else offen.delete(g.von); });
        return gruppe;
      }));
    };
    const laden_ = () => {
      if (!x.ordner) { eintraege = []; zeichneListe(); return Promise.resolve(); }
      stand.textContent = "Inhalt wird geladen …";
      return hole("/api/eltern/archiv?art=" + art).then((r) => { eintraege = r.eintraege || []; if (!eintraege.length) stand.textContent = "Der Ordner ist leer."; zeichneListe(); })
        .catch((f) => { eintraege = []; liste.replaceChildren(); stand.textContent = "⚠️ " + f.message; });
    };
    const alle = (an) => knopf(an ? "Alle freigeben" : "Keine", () => {
      x.freigaben = an ? Object.fromEntries(eintraege.map((e) => [e.pfad, x.freigaben[e.pfad] || (film ? { frei: false, sperre: false } : {})])) : {};
      zeichneListe(); speichernA({ sofort: true }); return Promise.resolve();
    }, "leise", "");
    laden_();
    const box = karte(film ? "🎬 Film-Archiv" : "🎵 Musik-Archiv",
      hilfe((film ? "Einen Ordner mit Filmen (am besten .mp4) im FileBrowser freigeben" : "Einen Ordner mit Musik (mp3 …) im FileBrowser freigeben") +
            " (unbefristet, ohne Passwort) und den Link eintragen. Dann jeden Eintrag einzeln freigeben – am Fernseher erscheint nur, was hier an ist." +
            (film ? " Ein Film als Belohnung kann ohne Zeitlimit laufen und/oder auch in Sperrzeiten (z. B. am Wochenende morgens)." : "")),
      ordnerFeld("archiv-video", "Film-Ordner", (v) => { x.ordner = v; return laden_(); }), stand,
      el("div", { class: "eh-reihe" }, alle(true), alle(false), knopf("Neu laden", () => laden_(), "leise", "")),
      werkzeuge, liste);
    return box;
  }

  function appDetail(e) {
    const { app, eingebaut } = e;
    const speichern = eingebaut ? spielzimmer : apps;
    const geaendert = (o) => speichern(o);
    const bereich_ = BEREICHE.find((b) => b.id === startBereich(e));             /* 8.0.46: zurück in den Bereich */
    const zurueck = el("a", { href: "#apps", class: "eh-zurueck", text: `‹ ${bereich_ ? bereich_.name : "Apps"}` });
    zurueck.addEventListener("click", (ev) => { ev.preventDefault(); geheZu("apps", bereich_ ? "bereich-" + bereich_.id : undefined); });
    const kopf = el("div", { class: "eh-detail-kopf" }, zurueck,
      el("h2", { class: "eh-reiter-titel", text: app.name }),
      el("p", { class: "eh-hilfe", text: "Was für alle Apps gleich ist: an/aus, Zeit, Sperrzeiten, Lernzeit, Bewegungspause und der Bereich auf der Startseite." }),
      zeile("auf der Startseite", sichtbarSchalter(e)),
      (() => { const p = PROBE_APPS.find((x) => x[0] === app.id);                  /* 8.0.168: gleich hier ausprobieren */
        return p ? el("button", { type: "button", class: "eh-knopf", text: "▶ Hier ausprobieren", onclick: () => appAusprobieren(p) })
          : zumAnsehen(app.typ) ? el("button", { type: "button", class: "eh-knopf", text: "▶ So sieht es euer Kind", onclick: () => fernseherAnsehen(app.id, app.name) }) : null; })(),   /* 9.0.8 */
      el("p", { class: "eh-hilfe", text: `${BEREICHE.find((b) => b.id === startBereich(e))?.name || ""}${eingebaut ? " · eingebaut" : " · " + (TYP_NAME[app.typ] || app.typ)}` }),
      eingebaut ? null : programmKarte(app));
    /* Zeit */
    const limitBox = el("div");
    const limitFeld = (art) => {
      const l = app.limit_min;
      const wert = l == null ? "" : typeof l === "number" ? l : (l[art] ?? "");
      return eingabe(wert, (v, i) => {
        const neu = typeof app.limit_min === "object" && app.limit_min ? { ...app.limit_min } :
          (typeof app.limit_min === "number" ? { schultag: app.limit_min, frei: app.limit_min } : {});
        if (v === "") delete neu[art]; else neu[art] = +v;
        if (Object.keys(neu).length) app.limit_min = neu; else delete app.limit_min;
        geaendert({ feld: i });
      }, { type: "number", min: 1, max: 600, placeholder: "–", class: "eh-zahl" });
    };
    const zeigeLimit = () => limitBox.replaceChildren(...(zeitart(app) !== "frei" ? [
      zeile("höchstens am Schultag", limitFeld("schultag"), el("small", { text: "min" })),
      zeile("höchstens Wochenende/Ferien", limitFeld("frei"), el("small", { text: "min" })),
      zeitart(app) === "limit" ? null : hilfe("Leer lassen = keine eigene Grenze.")].filter(Boolean) : []));
    const erkl = hilfe(ZEIT_ERKLAERT[zeitart(app)]);
    const zeitKarte = karte("⏰ Zeit",
      el("div", { class: "eh-feld" }, el("span", { text: "Wovon geht die Zeit ab?" }),
        segment(ZEIT_WAHL, zeitart(app), (w) => {
          if (w === "frei") { app.zeit = "frei"; delete app.limit_min; }
          else if (w === "limit") { app.zeit = "frei"; if (!hatLimit(app)) app.limit_min = { schultag: 30, frei: 60 }; }
          else app.zeit = w;
          erkl.textContent = ZEIT_ERKLAERT[w]; zeigeLimit(); geaendert({ sofort: true }); })),
      erkl, limitBox, sperrWahl(app, () => geaendert({ sofort: true })),
      zeile("Bewegungspause", schalter(app.bewegung ?? ["zaehlt", "gaming", "internet", "multimedia"].includes(app.zeit), (an) => { app.bewegung = an; geaendert({ sofort: true }); })),
      /* 8.0.199: Lernzeit für jede App (vorher nur bei eigenen Internet-Apps) */
      zeile("🎓 Zählt als Lernzeit (Diamanten fürs Lernen, Lern-Check)", schalter(!!app.lernen, (an) => { app.lernen = an; geaendert({ sofort: true }); })),
      hilfe("Lernzeit zählt nur, solange Franzi wirklich bedient (ein paar Tasten pro Minute) – reines Zuschauen zählt nicht."),
      /* 8.0.64: Erst-dann je App - ohne eigene Wahl gilt es für Apps mit Gaming-Zeit; Lern-Apps sind nie gesperrt */
      app.lernen ? null : zeile("📚 Erst nach dem Lernen (Erst-dann)", schalter(app.erst_lernen ?? zeitart(app) === "gaming", (an) => { app.erst_lernen = an; geaendert({ sofort: true }); })),
      app.lernen || d.erst_dann?.aktiv ? null : hilfe("Wirkt nur, wenn Erst-dann eingeschaltet ist (Zeit & Regeln → Spielzeit & Sperrzeiten → Erst-dann)."));
    zeigeLimit();
    /* Allgemein (nur eigene Apps haben Adresse, Bereich, Löschen) */
    const allgemein = [];
    if (!eingebaut && app.typ !== "konsole") {
      if (["hoerbuch", "video"].includes(app.typ)) allgemein.push(ordnerFeld("app-" + app.id, "Ordner dieser App"));   /* 8.0.9 */
      else {
        const adresse = eingabe(app.start, (v, i) => { app.start = v.trim(); geaendert({ feld: i }); }, { type: "url", class: "eh-breit", placeholder: "https://…" });
        allgemein.push(el("div", { class: "eh-feld" }, el("span", { text: "Adresse" }), adresse));
      }
    }
    /* 8.0.184: jede App lässt sich verschieben, auch die eingebauten (v9: nur Bereiche, die der Server speichern kann; alte Namen gelten als „automatisch“) */
    allgemein.push(zeile("Bereich auf der Startseite", auswahl([["", "automatisch"],
      ...BEREICHE.filter((b) => b.speicherbar && b.id !== "retro").map((b) => [b.id, `${b.symbol} ${b.name}`])],
      app.bereich === "medien" ? "filme" : BEREICHE.some((b) => b.id === app.bereich && b.speicherbar) ? app.bereich : "",
      (v) => { if (v) app.bereich = v; else delete app.bereich; geaendert({ sofort: true }); })));
    if (app.id === "plex") {
      allgemein.push(el("div", { class: "eh-feld" }, el("span", { text: "Kinderprofil in Plex (Name genau wie in Plex, ohne PIN)" }),
        eingabe(app.plex_profil || "", (v, i) => { if (v.trim()) app.plex_profil = v.trim(); else delete app.plex_profil; geaendert({ feld: i }); },
          { type: "text", maxlength: 40, class: "eh-breit", placeholder: "z. B. Kinder" })),
        hilfe("Erscheint beim Öffnen die Profilauswahl, wählt der Fernseher dieses Profil von selbst."));
    }
    if (!eingebaut && app.typ === "web") {
      allgemein.push(el("div", { class: "eh-feld" }, el("span", { text: "Weitere erlaubte Internetseiten" }),
        eingabe((app.domains || []).join(" "), (v, i) => { app.domains = v.split(/[\s,]+/).filter(Boolean); geaendert({ feld: i }); },
          { type: "text", class: "eh-breit", placeholder: "z. B. cdn.beispiel.de" })));
    }
    if (!eingebaut && app.typ !== "konsole") {
      allgemein.push(knopf("App löschen", async () => {
        if (!confirm(`„${app.name}“ wirklich löschen?`)) return;
        d.apps = d.apps.filter((a) => a !== app);
        await sende("/api/eltern/apps", { apps: d.apps });
        geheZu("apps");
      }, "gefahr leise", "Gelöscht ✔"));
    }
    /* 8.0.271: keine Inhalte mehr auf dieser Seite - die stehen im Menüeintrag der App */
    const m = menueFuerApp(app.id);
    const hin = m ? (() => { const k = el("button", { type: "button", class: "eh-knopf haupt breit eh-zum-menue" },
      el("span", { text: `${m.symbol} Inhalte & Einstellungen: ${m.titel} ›` }));
      k.addEventListener("click", () => geheZu(null, m.id)); return k; })() : null;
    return [kopf,
            nichtEingerichtet(e) ? el("p", { class: "eh-hinweis-warn", text: "⚠️ Diese App ist noch nicht eingerichtet – unten bei „Allgemein“ die Adresse eintragen." }) : null,
            hin,
            zeitKarte,
            allgemein.length ? karte("⚙️ Allgemein", ...allgemein) : null].filter(Boolean);
  }

  /* In welchen Sperrzeiten ist die App trotzdem erlaubt? (Vorgabe: in keiner) */
  function sperrWahl(app, geaendert) {
    const box = el("div", { class: "eh-feld" }, el("span", { text: "Erlaubt in Sperrzeiten" }));
    const chips = el("div", { class: "eh-tage eh-chips-breit" });
    const zeige = () => {
      const alle = app.sperr_erlaubt === "alle";
      const liste = alle ? [] : (app.sperr_erlaubt || []);
      chips.replaceChildren(...d.regeln.sperrzeiten.map((s) => {
        const k = el("button", { type: "button", text: s.name, class: alle || liste.includes(s.name) ? "an" : "" });
        k.disabled = alle;
        k.addEventListener("click", () => {
          const neu = liste.includes(s.name) ? liste.filter((x) => x !== s.name) : liste.concat([s.name]);
          app.sperr_erlaubt = neu; zeige(); geaendert();
        });
        return k;
      }));
    };
    box.append(chips, zeile("immer erlaubt (auch in neuen Sperrzeiten)", schalter(app.sperr_erlaubt === "alle", (an) => {
      app.sperr_erlaubt = an ? "alle" : []; zeige(); geaendert(); })));
    zeige();
    return box;
  }

  /* 8.0.9: Ordner & Quellen - jede Freigabe mit klarem Namen, Speichern und Prüfen an einer Stelle */
  function ordnerListe() {
    const a = d.archiv = d.archiv || {};
    const fa = d.einstellungen.fotoalbum = Object.assign({ erlaubt: false, ordner: "", bildschirmschoner: false, auswahl: [] }, d.einstellungen.fotoalbum || {});
    const ds = d.design || {};
    const liste = [
      { id: "archiv-video", symbol: "🎬", titel: "Filme (Film-Archiv)", text: "Ordner mit Filmen (am besten .mp4).", wert: (a.video || {}).ordner || "",
        setze: (v) => { a.video = Object.assign(a.video || { freigaben: {} }, { ordner: v }); return sende("/api/eltern/einstellungen", { einstellungen: { archiv: a } }); },
        weiter: [null, "videothek"] },
      { id: "serien", symbol: "📺", titel: "Serien", text: "TV-Serien, YouTube-Serien … Eigene Ordner mit Namen tragt ihr auf der Seite „Serien“ ein.", verweis: true, weiter: [null, "serien"] },
      { id: "archiv-musik", symbol: "🎵", titel: "Musik (Musik-Archiv)", text: "Ordner mit Musik – Künstler/Alben/Lieder (mp3 …).", wert: (a.musik || {}).ordner || "",
        setze: (v) => { a.musik = Object.assign(a.musik || { freigaben: {} }, { ordner: v }); return sende("/api/eltern/einstellungen", { einstellungen: { archiv: a } }); },
        weiter: [null, "musik"] },
      ...(d.apps || []).filter((x) => ["hoerbuch", "video"].includes(x.typ)).map((x) => ({
        id: "app-" + x.id, symbol: x.typ === "video" ? "📼" : "🎧", titel: `${x.name} (${x.typ === "video" ? "Videos" : "Hörbücher"})`,
        text: x.id === "gute-nacht" ? "Hörbücher zum Einschlafen." : "Ordner dieser Kachel.", wert: x.start || "",
        setze: (v) => { x.start = v; return sende("/api/eltern/apps", { apps: d.apps }); }, weiter: x.id === "gute-nacht" ? [null, "hoerbuecher"] : ["apps", x.id] })),
      { id: "fotos", symbol: "🖼️", titel: "Fotos (Fotoalbum)", text: "Familienfotos für das Fotoalbum am Fernseher.", wert: fa.ordner || "",
        setze: (v) => { fa.ordner = v; return sende("/api/eltern/einstellungen", { einstellungen: { fotoalbum: fa } }); }, weiter: [null, "fotoalbum"] },
      { id: "wecktoene", symbol: "⏰", titel: "Wecktöne", text: "Lieder/Töne, die das Kind als Weckton wählen kann.", wert: (d.wecker || {}).toene || "",
        setze: (v) => { d.wecker.toene = v; return sende("/api/eltern/einstellungen", { einstellungen: { wecker: d.wecker } }); }, weiter: [null, "wecker"] },
      { id: "hintergruende", symbol: "🌄", titel: "Hintergründe", text: "Eigene Bilder für die Startseite (1920 × 1080).", wert: ds.hintergrund_ordner || "",
        setze: (v) => { ds.hintergrund_ordner = v; return sende("/api/eltern/einstellungen", { einstellungen: { design: { erlaubt: ds.erlaubt, ansichten: ds.ansichten,
          abend_aktiv: ds.abend_aktiv, abend_ab: ds.abend_ab, morgen_ab: ds.morgen_ab, animation: ds.animation || "sparsam",
          hintergruende: ds.hintergruende || {}, hintergrund_ordner: v } } }); }, weiter: [null, "design"] },
    ];
    return liste;
  }
  /** 8.0.13: Eingabe für mehrere Freigabelinks (eine Zeile je Quelle, höchstens 8); bei(text, anzahl, feld) */
  function quellenFelder(wert, bei) {
    const felder = el("div", { class: "eh-ordner-felder" });
    const sichern = (feld) => {
      const v = [...felder.querySelectorAll("input")].map((i) => i.value.trim()).filter(Boolean);
      bei(v.join("\n"), v.length, feld);
    };
    const zeileNeu = (w) => {
      const feld = eingabe(w, (_, i) => sichern(i), { type: "url", class: "eh-breit", placeholder: "http://…/share/…" });
      const weg = el("button", { type: "button", class: "eh-knopf leise eh-ordner-weg", title: "Quelle entfernen", "aria-label": "Quelle entfernen", text: "×" });
      const reihe = el("div", { class: "eh-reihe eng eh-ordner-zeile" }, feld, weg);
      weg.addEventListener("click", () => { const war = feld.value.trim(); reihe.remove();
        if (!felder.children.length) felder.append(zeileNeu(""));
        if (war) sichern(felder.querySelector("input")); });
      return reihe;
    };
    const werte = String(wert || "").split("\n").map((x) => x.trim()).filter(Boolean);
    (werte.length ? werte : [""]).forEach((w) => felder.append(zeileNeu(w)));
    const mehr = el("button", { type: "button", class: "eh-knopf leise eh-ordner-mehr", text: "➕ weitere Quelle" });
    mehr.addEventListener("click", () => { if (felder.children.length >= 8) return; const r = zeileNeu(""); felder.append(r); r.querySelector("input").focus(); });
    return el("div", { class: "spalte eh-quellen" }, felder, mehr);
  }
  function karteOrdner() {
    const zeilen = ordnerListe().map((o) => {
      if (o.verweis) return el("div", { class: "eh-eintrag spalte eh-ordner", "data-ordner": o.id }, el("b", { text: `${o.symbol} ${o.titel}` }), el("small", { class: "eh-hilfe", text: o.text }),
        el("div", { class: "eh-reihe eng" }, knopf("Serien-Ordner eintragen ›", () => { geheZu(...o.weiter); return Promise.resolve(); }, "", "")));
      /* 8.0.13: mehrere Quellen je Ordner - eine Zeile je Freigabelink, am Fernseher erscheint alles zusammen */
      const standText = (n) => n ? (n > 1 ? `✔ ${n} Quellen` : "✔ eingetragen") : "– kein Ordner";
      const n0 = String(o.wert || "").split("\n").filter((x) => x.trim()).length;
      const stand = el("small", { class: "eh-ordner-stand " + (n0 ? "gut" : "leer"), text: standText(n0) });
      const feld = quellenFelder(o.wert, (text, n, i) => speichere("ordner:" + o.id, () => o.setze(text).then(() => { o.wert = text;
        stand.textContent = standText(n).replace("eingetragen", "gespeichert"); stand.className = "eh-ordner-stand " + (n ? "gut" : "leer"); }), { feld: i }));
      const hin = el("button", { type: "button", class: "eh-knopf leise", text: "Einstellungen ›" });
      hin.addEventListener("click", () => geheZu(o.weiter[0], o.weiter[1]));
      return el("div", { class: "eh-eintrag spalte eh-ordner", "data-ordner": o.id },
        el("div", { class: "eh-reihe eng" }, el("b", { text: `${o.symbol} ${o.titel}` }), stand),
        el("small", { class: "eh-hilfe", text: o.text }), feld, el("div", { class: "eh-reihe eng" }, hin));
    });
    return karte("📁 Ordner & Quellen",
      hilfe("Jeden Ordner im FileBrowser freigeben (Teilen → unbefristet, ohne Passwort) und den Link hier eintragen. Mehrere Orte? " +
            "„➕ weitere Quelle“ – am Fernseher erscheint alles zusammen (bis zu 8 Quellen je Ordner). Was im Ordner angezeigt " +
            "wird (Freigaben je Eintrag, Belohnungen, Reihenfolge), stellt ihr bei der jeweiligen App ein (Knopf „Einstellungen“)."),
      hoerbuchHilfe(), ...zeilen);
  }
  /** 9.1.1: Ordner gleich hier eintragen und ändern (id wie in ordnerListe). Zugeklappt, sobald etwas eingetragen ist. danach(link) nach dem Speichern */
  function ordnerFeld(id, titel, danach = null) {
    const o = ordnerListe().find((x) => x.id === id);
    if (!o) return null;
    const anzahl = (w) => String(w || "").split("\n").filter((x) => x.trim()).length;
    const text = (n) => `📁 ${titel}: ${n > 1 ? `${n} Ordner eingetragen` : n ? "eingetragen" : "noch keiner"}`;
    const kopf = el("summary", { text: text(anzahl(o.wert)) });
    const box = el("details", { class: "eh-ordner-feld", "data-ordner": id }, kopf,
      quellenFelder(o.wert, (w, n, i) => speichere("ordner:" + id, () => o.setze(w).then(() => { o.wert = w; kopf.textContent = text(n); return danach?.(w); }), { feld: i })), hoerbuchHilfe());
    box.open = !anzahl(o.wert);
    return box;
  }
  function hoerbuchHilfe() {
    return el("details", { class: "eh-hilfe-box" }, el("summary", { text: "Wie bekomme ich den Freigabelink?" }),
      el("ol", {},
        el("li", { text: "FileBrowser auf dem Server öffnen und zu eurem Ordner gehen." }),
        el("li", { text: "Ordner markieren → „Teilen“ (Symbol mit dem Pfeil)." }),
        el("li", { text: "Zeit „unbefristet“ lassen, kein Passwort → Link erstellen und kopieren." }),
        el("li", { text: "Hier einfügen. Jeder Ordner darin wird am Fernseher ein eigener Eintrag." })),
      hilfe("Der Fernseher kann darüber nur lesen und abspielen, nichts löschen."));
  }

  function neueApp() {
    const z = { typ: "web", name: "", start: "", zeit: "frei", symbol: "lernen", lernen: true };
    const name = eingabe("", (v) => { z.name = v; }, { type: "text", maxlength: 40, placeholder: "Name, z. B. Anton", class: "eh-breit" });
    const adresse = eingabe("", (v) => { z.start = v.trim(); }, { type: "url", placeholder: "https://…", class: "eh-breit" });
    const hilfeBox = el("div");
    const lernen = zeile("Lernangebot (Diamanten fürs Lernen, Lern-Check)", schalter(true, (an) => { z.lernen = an; }));
    /* 8.0.11: installierte Linux-Programme (z. B. Audacity) mit einem Tipp einbinden */
    const programmBox = el("div", { class: "eh-liste", hidden: true });
    const programmeZeigen = () => {
      programmBox.replaceChildren(hilfe("Programme werden gesucht …"));
      hole("/api/eltern/programme").then((r) => programmBox.replaceChildren(
        hilfe("Ein installiertes Programm antippen – Name und Befehl werden übernommen. Am Fernseher startet es im Vollbild; die " +
              "EXIT der Fernbedienung bringt das Kind zur Startseite (das Programm wird dann beendet). Controller und Tastatur gehören im Programm ganz dem " +
              "Programm – FernsehFranzi legt dort keine Tasten um. Neue Programme installiert ihr wie gewohnt auf dem Pi."),
        ...(r.programme.length ? r.programme.map((p) => { const k = el("button", { type: "button", class: "eh-knopf leise eh-programm", text: `🖥️ ${p.name}` });
          k.addEventListener("click", () => { z.name = p.name; name.value = p.name; z.start = p.befehl; adresse.value = p.befehl;
            programmBox.querySelectorAll(".eh-programm").forEach((x) => x.classList.toggle("an", x === k)); }); return k; })
          : [hilfe("Keine Programme mit Fenster gefunden.")]))).catch((e) => programmBox.replaceChildren(hilfe("⚠️ " + e.message)));
    };
    const typ = segment([["web", "🌐 Webseite"], ["desktop", "🖥️ Programm"], ["hoerbuch", "🎧 Hörbuch-Ordner"], ["video", "🎬 Video-Ordner"],
                         ["youtube", "▶️ YouTube-Kachel"]], "web", (w) => {   /* 8.0.218: weitere YouTube-Kachel mit eigenen Kategorien */
      z.typ = w;
      adresse.hidden = w === "youtube";
      if (w === "youtube") { z.start = ""; z.zeit = "zaehlt"; z.symbol = "video"; z.lernen = false;
        hilfeBox.replaceChildren(hilfe("Eine weitere YouTube-Kachel, z. B. „Musik-Videos“ oder „Basteln“. Welche Kategorien sie zeigt, wählt ihr danach unter YouTube bei jeder Kategorie („Auf der Kachel“).")); }
      adresse.type = w === "desktop" ? "text" : "url";
      adresse.placeholder = w === "desktop" ? "Befehl, z. B. audacity" : w !== "web" ? "http://…:8080/share/…" : "https://…";
      hilfeBox.replaceChildren(w === "hoerbuch" || w === "video" ? hoerbuchHilfe() : "");
      programmBox.hidden = w !== "desktop";
      if (w === "desktop") { programmeZeigen(); z.zeit = "zaehlt"; z.symbol = "malen"; z.lernen = false; }
      lernen.hidden = w !== "web";
      if (w === "hoerbuch") { z.zeit = "frei"; z.symbol = "musik"; z.lernen = false; }
      if (w === "video") { z.zeit = "zaehlt"; z.symbol = "film"; z.lernen = false; }
    });
    return el("details", { class: "eh-karte eh-neu" }, el("summary", { text: "➕ Neue App anlegen" }),
      el("div", { class: "eh-feld" }, el("span", { text: "Art" }), typ), programmBox, name, adresse, hilfeBox,
      el("div", { class: "eh-feld" }, el("span", { text: "Symbol" }), auswahl(SYMBOL_WAHL, z.symbol, (v) => { z.symbol = v; })),
      lernen,
      knopf("Anlegen", async () => {
        const kennung = (z.name.trim().toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss")
          .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 30) || "app");
        let id = /^[a-z]/.test(kennung) ? kennung : "app-" + kennung;
        while (d.apps.some((a) => a.id === id)) id += "-2";
        const host = (() => { try { return z.typ === "web" ? new URL(z.start).hostname : ""; } catch (_) { return ""; } })();
        const neu = { id, name: z.name.trim(), typ: z.typ, start: z.start, zeit: z.zeit, lernen: z.typ === "web" && z.lernen, sperr_erlaubt: [],
                      eingabe: z.typ === "desktop" ? "maus" : "tasten", domains: host ? [host] : [], aktiv: true, symbol: z.symbol,
                      farbe: z.typ === "youtube" ? "#c4302b" : z.typ === "hoerbuch" ? "#5e35b1" : z.typ === "video" ? "#b23a3a" : z.typ === "desktop" ? "#00897b" : "#3949ab",
                      reihenfolge: 100 + d.apps.length };
        await sende("/api/eltern/apps", { apps: d.apps.concat([neu]) });
        await laden();
      }, "haupt breit", "Angelegt ✔"));
  }

  return {
    setzeDaten(neu) { d = neu; },
    appLeiste,
    appTreffer,
    karteArchiv,
    karteMetadaten,
    karteNetzwerk,
    kartePlaylisten,
    karteRadar,
    karteOrdner,
    ordnerListe,
    ordnerFeld,
    quellenFelder,
    seiteApps,
    sortiert,
    spielzimmer,
    verschiebe,
  };
}
