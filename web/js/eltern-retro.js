/* FernsehFranzi 8.1 - Elternbereich: Retro-Spiele (welche Konsolen und Spiele sichtbar sind, Lieblingsspiele, Rekorde-Kachel,
 * Franzi erzählt davon) und die Spielzeit je Spiel und Konsole. Die Zeitregeln gelten wie bisher für die Kachel „Games“
 * (Zeit & Regeln); hier geht es nur um den Inhalt des Retro-Bereichs.
 * Daten: GET/POST /api/eltern/retro. Eingehängt in eltern-handy.js (Menü „Spiele“ → Retro-Spiele, Seite „Statistik“). */
import { hole, sende, el } from "./gemeinsam.js";
import { karte, hilfe, zeile, zahl, schalter, segment, preisFeld, speichere, nachBuchstaben, knopf, zeige, fehlerText, kurzliste } from "./eltern-helfer.js";

const LIEBLINGE_MAX = 24;
export const dauer = (sek) => { const m = Math.round((sek || 0) / 60); return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`; };
const wann = (z) => (z ? `${z.slice(6, 8)}.${z.slice(4, 6)}. ${z.slice(9, 11)}:${z.slice(11, 13)}` : "–");

let geladen = null;                 /* ein Abruf für beide Karten (Auswahl und Statistik) */
export const retroMerker = { lies: () => geladen, setze: (x) => { geladen = x; } };   /* v9: für die Suche, siehe eltern-suche.js */
function laden(neu = false) {
  if (!geladen || neu) geladen = hole("/api/eltern/retro");
  return geladen;
}

const VIELE = 24;
const viele = (n) => `${n} ${n === 1 ? "Spiel" : "Spiele"}`;
const datum = (iso) => { const [, m, t] = String(iso).slice(0, 10).split("-"); return `${+t}.${+m}.`; };

/** 9.2: Spiele-Shop (an/aus, Preis, Wünsche, Sammlung) und Auswahl (je Spiel und Konsole: aus, im Shop, gratis), Lieblingsspiele, Rekorde, Franzi.
 *  Rechnen und Prüfen macht der Server (retroshop.py). Gibt zwei Karten-Stapel zurück: [Shop, Auswahl]. */
export function kartenRetro() {
  const shop = el("div", { class: "eh-stapel eh-retroshop" }), auswahl = el("div", { class: "eh-stapel eh-retroauswahl" }), offen = new Set();
  let r = null, v = null, sucht = "";
  const AUSWAHL = "🕹️ Welche Retro-Spiele darf euer Kind spielen?", SHOP = "🛍️ Spiele-Shop";

  const holen = async (neu = true) => { [r, v] = await Promise.all([laden(neu), hole("/api/eltern/retroshop")]); r.einstellungen = { systeme_aus: [], spiele_aus: [], lieblinge: [], rekorde: true, franzi: true, ...r.einstellungen }; malen(); };
  const tu = async (angaben) => { v = await sende("/api/eltern/retroshop", angaben); malen(); };
  const setze = (angaben, { neu = false, feld = null } = {}) => speichere("retroshop:" + Object.keys(angaben), async () => { v = await sende("/api/eltern/retroshop", { was: "einstellen", ...angaben }); if (neu) malen(); }, { feld, sofort: neu });
  const speichern = async () => {
    const e = { ...r.einstellungen };
    delete e.shop;                                                     /* der Shop wird nur hier drüber geändert */
    try { await sende("/api/eltern/retro", e); zeige("Gespeichert ✔"); } catch (f) { zeige(fehlerText(f), true); }
  };
  const an = () => Boolean(v.einstellungen.an);
  function malen() { if (!r.da) { shop.replaceChildren(); auswahl.replaceChildren(karte(AUSWAHL, hilfe("RetroPie ist auf diesem Fernseher nicht eingerichtet – der Bereich „Retro-Spiele“ bleibt deshalb ausgeblendet."))); return; } malenShop(); malenAuswahl(); }

  /* ------------------------------------------------ Shop */
  function malenShop() {
    shop.replaceChildren(...[
      karte(SHOP, hilfe("An: Euer Kind spielt, was gratis ist und was es sich mit Diamanten gekauft hat. Der direkte Weg in RetroPie ist dann zu, sonst stünden dort wieder alle Spiele. Aus: Es spielt alles, was unter „Auswahl“ an ist, und kommt auch in RetroPie."),
        zeile("Spiele-Shop einschalten", schalter(an(), (w) => setze({ an: w }, { neu: true }))),
        an() && !v.diamanten ? el("p", { class: "eh-hinweis-warn", text: "Für diese Person gibt es keine Diamanten, darum ist weiter alles frei." }) : null,
        an() && v.leer ? el("p", { class: "eh-hinweis-warn", text: "⚠️ Euer Kind hat gerade kein einziges Spiel. Stellt unten ein paar Spiele auf „Gratis“, damit es loslegen kann." }) : null,
        !an() && !v.einstellungen.gratis.length ? el("p", { class: "eh-hinweis", text: "Tipp: Nach dem Einschalten stellt ihr unten ein paar Spiele zum Start auf „Gratis“." }) : null,
        an() ? zeile("Preis für alle Spiele 💎", zahl(v.einstellungen.preis, 0, 1000, (w, i) => setze({ preis: w }, { feld: i }))) : null,
        an() ? hilfe("Einzelne Spiele oder eine ganze Konsole können etwas anderes kosten: Den Preis tragt ihr unter „Auswahl“ direkt daneben ein. Leer heißt, der gemeinsame Preis gilt.") : null),
      an() && v.gern.length ? karte("🎁 Umstieg", el("p", { class: "eh-hinweis", text: `Schon gern gespielt, aber noch nicht im Besitz: ${v.gern.slice(0, 8).join(", ")}${v.gern.length > 8 ? ` und ${v.gern.length - 8} weitere` : ""}.` }),
        knopf("🎁 Diese Spiele schenken", () => tu({ was: "gern" }), "haupt", "Geschenkt ✔")) : null,
      an() && v.wunsch.length ? karte("💝 Wunschzettel", ...v.wunsch.map((x) => zeile(x.name, knopf("🎁 Schenken", () => tu({ was: "schenken", id: x.id }), "klein", "Geschenkt ✔")))) : null,
      an() && v.gekauft.length ? karte(`💎 Sammlung: ${v.gekauft.length}`, hilfe("„Zurück“ gibt die Diamanten zurück und stellt das Spiel wieder in den Shop."),
        ...v.gekauft.map((x) => el("div", { class: "eh-eintrag spalte" }, zeile(`🎮 ${x.name}`, knopf("Zurück", () => tu({ was: "zurueck", id: x.id }), "leise klein", "Zurückgegeben ✔")),
          el("small", { text: `${datum(x.zeit)} · ${x.geschenk ? "🎁 Geschenk" : `💎 ${x.preis}`}${x.da ? "" : " · Datei nicht mehr da"}` })))) : null].filter(Boolean));
  }

  /* ------------------------------------------------ Auswahl */
  const stufeVon = (x) => { const e = r.einstellungen; return e.systeme_aus.includes(x.system) || e.spiele_aus.includes(x.id) ? "aus" : !an() ? "frei" : v.einstellungen.gratis.includes(x.id) ? "gratis" : "shop"; };
  const stufen = () => (an() ? [["aus", "Aus"], ["shop", "Im Shop"], ["gratis", "Gratis"]] : [["aus", "Aus"], ["frei", "Frei"]]);
  async function stufe(liste, w) {
    const neu = liste.filter((x) => stufeVon(x) !== w);
    if (!neu.length) return;
    /* ohne Shop bleibt, was gratis war, auch später gratis */
    const gratis = w === "frei" ? neu.filter((x) => v.einstellungen.gratis.includes(x.id)) : [], rest = neu.filter((x) => !gratis.includes(x));
    try {
      if (rest.length) v = await sende("/api/eltern/retroshop", { was: "stufe", spiele: rest.map((x) => x.id), stufe: w === "frei" ? "shop" : w });
      if (gratis.length) v = await sende("/api/eltern/retroshop", { was: "stufe", spiele: gratis.map((x) => x.id), stufe: "gratis" });
      zeige("Gespeichert ✔");
    } catch (f) { zeige(fehlerText(f), true); }
    await holen().catch((f) => zeige(fehlerText(f), true));
  }
  /* 9.3.2: eigener Preis je Spiel und je Konsole; leer = gemeinsamer Preis */
  const preisVon = (x) => { const e = v.einstellungen; return e.preise[x.system] ?? e.preis; };
  const preisSetzen = (id, w, feld) => speichere("retropreis:" + id, async () => {
    v = await sende("/api/eltern/retroshop", { was: "preis", id, preis: w });
    for (const z of listeBox.querySelectorAll(".eh-wahl[data-spiel] .eh-preis input")) z.placeholder = String(preisVon({ system: z.closest(".eh-wahl").dataset.spiel.split("/")[0] }));
  }, { feld });
  const zaehle = (liste) => { const n = (s) => liste.filter((x) => stufeVon(x) === s).length; return [["gratis", "gratis"], ["shop", "im Shop"], ["frei", "frei"], ["aus", "aus"]].map(([s, t]) => n(s) && `${n(s)} ${t}`).filter(Boolean).join(" · "); };
  const sterne = el("b"), sterneZaehlen = () => { sterne.textContent = `${r.einstellungen.lieblinge.length} von ${LIEBLINGE_MAX}`; };
  function wahl(x) {
    const lieb = r.einstellungen.lieblinge, stern = el("button", { type: "button", class: "eh-knopf leise eh-stern", title: "Lieblingsspiel", text: "⭐" });
    const zeigen = () => { stern.setAttribute("aria-pressed", String(lieb.includes(x.id))); };
    stern.addEventListener("click", () => {
      const i = lieb.indexOf(x.id);
      if (i < 0 && lieb.length >= LIEBLINGE_MAX) { zeige(`Höchstens ${LIEBLINGE_MAX} Lieblingsspiele.`, true); return; }
      if (i < 0) lieb.push(x.id); else lieb.splice(i, 1);
      zeigen(); sterneZaehlen(); speichern();
    });
    zeigen();
    const unter = [sucht ? r.systeme.find((s) => s.id === x.system)?.name : "", x.favorit ? "Favorit in EmulationStation" : "", x.s ? `${dauer(x.s)} gespielt` : ""].filter(Boolean).join(" · ");
    return el("div", { class: "eh-wahl", "data-spiel": x.id }, stern, el("span", {}, el("b", { text: x.name }), unter ? el("small", { text: unter }) : null),
      stufeVon(x) === "shop" ? preisFeld(v.einstellungen.preise[x.id], preisVon(x), x.name, (w, i) => preisSetzen(x.id, w, i)) : null, segment(stufen(), stufeVon(x), (w) => stufe([x], w)));
  }
  function klappe(id, titel, unter, bauen) {
    const innen = el("div", { class: "eh-wahl-liste" }), k = el("details", { class: "eh-mt-gruppe eh-archiv-gruppe" }, el("summary", {}, el("span", { text: titel }), el("small", { text: unter })), innen);
    k.open = offen.has(id);
    if (k.open) innen.replaceChildren(...bauen());
    k.addEventListener("toggle", () => { if (!k.isConnected) return; if (k.open) { offen.add(id); if (!innen.children.length) innen.replaceChildren(...bauen()); } else offen.delete(id); });
    return k;
  }
  function konsole(s) {
    const liste = r.spiele.filter((x) => x.system === s.id), werte = new Set(liste.map(stufeVon));
    const reihen = () => (liste.length <= VIELE ? liste.map(wahl) : nachBuchstaben(liste, (x) => x.name).map((g) => klappe(`${s.id}/${g.von}`, g.von === g.bis ? g.von : `${g.von} – ${g.bis}`, zaehle(g.es), () => g.es.map(wahl))));
    return el("div", { class: "eh-quelle", "data-konsole": s.id }, el("div", { class: "eh-quelle-kopf" }, el("div", {}, el("b", { text: "🎮 " + s.name }), el("small", { text: zaehle(liste) })),
      el("div", { class: "eh-quelle-alle" }, el("small", { text: "Alles hier:" }), segment(stufen(), werte.size === 1 ? [...werte][0] : null, (w) => stufe(liste, w)))),
    werte.has("shop") ? zeile("Preis je Spiel auf dieser Konsole", preisFeld(v.einstellungen.preise[s.id], v.einstellungen.preis, s.name, (w, i) => preisSetzen(s.id, w, i))) : null,
    klappe(s.id, "Einzeln einstellen", viele(liste.length), reihen));
  }
  const suchfeld = el("input", { type: "search", class: "eh-breit", placeholder: "Spiel suchen", "aria-label": "Spiel suchen" }), listeBox = el("div", { class: "eh-stapel" });
  suchfeld.addEventListener("input", () => { sucht = suchfeld.value.trim().toLowerCase(); listeMalen(); });
  function listeMalen() {
    if (!sucht) { listeBox.replaceChildren(...r.systeme.map(konsole)); return; }
    const t = r.spiele.filter((x) => x.name.toLowerCase().includes(sucht));
    listeBox.replaceChildren(el("div", { class: "eh-wahl-liste" }, ...(t.length ? t.slice(0, 60).map(wahl) : [hilfe("Nichts gefunden.")])));
  }
  function malenAuswahl() {
    const alt = document.activeElement === suchfeld, e = r.einstellungen;
    sterneZaehlen(); listeMalen();
    auswahl.replaceChildren(karte(AUSWAHL,
      hilfe("Je Konsole stellt ihr alles auf einmal ein. „Einzeln einstellen“ öffnet die Liste darin. Die Spielzeit regelt ihr wie bisher bei der Kachel „Games“ unter Zeit & Regeln."),
      el("div", { class: "eh-legende" }, ...(an() ? [["Aus", "nicht zu sehen"], ["Im Shop", "kostet Diamanten"], ["Gratis", "gehört eurem Kind sofort"]] : [["Aus", "nicht zu sehen"], ["Frei", "darf euer Kind spielen"]]).map(([a, b]) => el("span", {}, el("b", { text: a }), " " + b))),
      knopf("🔄 Neue Spiele suchen", async () => { const a = await sende("/api/eltern/retro/neu", {}); zeige(a.meldung + (a.bilder ? " Fehlende Bilder werden geholt." : "")); await holen(); }, "leise", ""),
      r.spiele.length > VIELE ? suchfeld : null, listeBox),
    karte("⭐ Rekorde und Lieblingsspiele", zeile("Lieblingsspiele (⭐ vor dem Namen)", sterne), hilfe("Ohne eigene Auswahl zeigt die Reihe die Favoriten aus EmulationStation, sonst die meistgespielten Spiele."),
      zeile("Kachel „Meine Rekorde“ zeigen", schalter(e.rekorde, (w) => { e.rekorde = w; speichern(); })),
      zeile("Franzi erzählt vom Spielen („Du warst heute 20 Minuten bei …“)", schalter(e.franzi, (w) => { e.franzi = w; speichern(); }))));
    if (alt) suchfeld.focus();
  }

  shop.replaceChildren(karte(SHOP, hilfe("Lädt …")));
  holen().catch((f) => shop.replaceChildren(karte(SHOP, el("p", { class: "eh-hinweis-warn", text: "⚠️ " + fehlerText(f) }))));
  return [shop, auswahl];
}

/** 9.1.2: Abzeichen (RetroAchievements) - ab Werk aus, eigenes Konto der Familie. */
export function karteRetroAbzeichen() {
  const box = el("div", {}, hilfe("Lädt …"));
  const feld = (attr) => el("input", attr);
  const link = (text, ziel) => el("a", { href: ziel, target: "_blank", rel: "noopener noreferrer", text });
  const tun = async (daten, meldung) => { try { zeichne_(await sende("/api/eltern/retro/abzeichen", daten)); zeige(meldung); } catch (f) { zeige(fehlerText(f), true); } };
  function zeichne_(s) {
    if (!s.angemeldet) {
      const name = feld({ type: "text", autocomplete: "off", autocapitalize: "none", placeholder: "Benutzername" });
      const passwort = feld({ type: "password", autocomplete: "off", placeholder: "Passwort" });
      box.replaceChildren(el("p", { class: "eh-hilfe" }, "1. Legt bei ", link("retroachievements.org", "https://retroachievements.org"), " ein kostenloses Konto an. Nehmt einen Fantasienamen, nicht den Namen eures Kindes: Die Seite zeigt öffentlich, was gespielt wurde."),
        hilfe("2. Tragt Name und Passwort hier ein. Das Passwort geht einmal an RetroAchievements und wird nicht gespeichert."),
        zeile("Benutzername", name), zeile("Passwort", passwort),
        knopf("Anmelden", async () => { const p = passwort.value; passwort.value = ""; await tun({ art: "anmelden", name: name.value, passwort: p }, "Angemeldet ✔ Ab dem nächsten Spielstart gibt es Abzeichen."); }, "", ""));
      return;
    }
    const schluessel = feld({ type: "password", autocomplete: "off", placeholder: s.schluessel ? "ist eingetragen" : "Web-API-Schlüssel" });
    box.replaceChildren(zeile("Abzeichen beim Spielen", schalter(s.aktiv, (an) => tun({ art: "an", an }, "Gespeichert ✔"))),
      hilfe(`Angemeldet als ${s.name}. ` + (s.schluessel ? `${s.anzahl} Abzeichen gesammelt.` : "")), s.fehler ? hilfe("⚠️ " + s.fehler) : "",
      zeile("Schlüssel für „Meine Abzeichen“", schluessel),
      el("p", { class: "eh-hilfe" }, "Damit der Fernseher die Sammlung zeigen kann, braucht er den Web-API-Schlüssel eures Kontos. Er steht dort in den ", link("Einstellungen", "https://retroachievements.org/settings"), " unter „Keys“."),
      knopf("Schlüssel speichern", () => tun({ art: "schluessel", schluessel: schluessel.value }, "Gespeichert ✔"), "", ""),
      knopf("Abmelden", () => tun({ art: "abmelden" }, "Abgemeldet. Name und Schlüssel sind gelöscht."), "leise", ""));
  }
  hole("/api/eltern/retro/abzeichen").then(zeichne_).catch((e) => box.replaceChildren(hilfe(fehlerText(e))));
  return karte("🏅 Retro-Spiele: Abzeichen", box,
    hilfe("Viele Spiele für NES, SNES, Game Boy, Mega Drive und N64 vergeben Abzeichen, wenn man etwas Besonderes schafft. Die Texte sind englisch. ScummVM-Spiele haben keine. An RetroAchievements gehen der Konto-Name, das laufende Spiel und die Abzeichen."));
}

/** Statistik: Minuten je Tag (14 Tage), je Konsole, je Spiel (heute, 7 Tage, 30 Tage, gesamt, Starts, längste Runde). */
export function karteRetroStatistik() {
  const box = el("div", {}, hilfe("Lädt …"));
  laden().then((r) => statistik(box, r)).catch((e) => box.replaceChildren(hilfe(fehlerText(e))));
  return karte("🕹️ Retro-Spiele: Spielzeit je Spiel", box,
    hilfe("Gezählt wird, solange ein Spiel wirklich läuft (nicht die Spieleliste) – auch wenn es aus EmulationStation gestartet wurde. Die Tage bleiben 62 Tage gespeichert."));
}

function statistik(box, r) {
  if (!r.da) { box.replaceChildren(el("p", { class: "eh-hilfe", text: "RetroPie ist auf diesem Fernseher nicht eingerichtet." })); return; }
  const st = r.statistik;
  if (!st.spiele.length) { box.replaceChildren(el("p", { class: "eh-hilfe", text: "Noch keine Retro-Spielzeit gezählt. Sobald euer Kind spielt, steht hier, was und wie lange." })); return; }
  const tage = Object.entries(st.tage), hoechst = Math.max(1, ...tage.map(([, s]) => s));
  const balken = el("div", { class: "eh-balken", style: `grid-template-columns:repeat(${tage.length},1fr)` },
    ...tage.map(([tag, s]) => el("div", { title: `${tag}: ${dauer(s)}` },
      el("b", { text: s >= 60 ? String(Math.round(s / 60)) : "" }),
      el("i", { style: `height:${Math.round(s / hoechst * 100)}%` }),
      el("small", { text: `${tag.slice(8, 10)}.` }))));
  const laeuft = st.laufend ? el("p", { class: "eh-chip", text: `🎮 Läuft gerade: ${(st.spiele.find((x) => x.id === st.laufend.id) || {}).name || st.laufend.id} (${dauer(st.laufend.s)})` }) : null;
  const systeme = el("div", { class: "eh-liste" }, ...st.systeme.map((s) => el("div", { class: "eh-eintrag" },
    el("span", { style: "flex:1", text: s.name }), el("small", { class: "eh-hilfe", text: `heute ${dauer(s.heute_s)} · 7 Tage ${dauer(s.woche_s)} · 30 Tage ${dauer(s.monat_s)}` }))));
  const spiele = st.spiele.map((x) => el("div", { class: "eh-eintrag spalte" },
    el("span", {}, el("b", { text: x.name }), el("small", { class: "eh-hilfe", text: ` · ${x.system_name}${x.da ? "" : " · nicht mehr da"}` })),
    el("small", { class: "eh-hilfe", text: `heute ${dauer(x.heute_s)} · 7 Tage ${dauer(x.woche_s)} · 30 Tage ${dauer(x.monat_s)} · gesamt ${dauer(x.gesamt_s)}` }),
    el("small", { class: "eh-hilfe", text: `${x.starts}× gestartet · längste Runde ${dauer(x.laengste_s)} · zuletzt ${wann(x.zuletzt)}` })));
  box.replaceChildren(...[laeuft, el("h4", { text: "Minuten je Tag (14 Tage)" }), balken,
    el("h4", { text: "Je Konsole" }), systeme, el("h4", { text: "Je Spiel (meiste Zeit in 30 Tagen zuerst)" }),
    el("div", { class: "eh-liste" }, ...kurzliste(spiele, 8))].filter(Boolean));
}
