/* FernsehFranzi 9.0.9 - Eltern-Seite „Serien“: eigene Ordner (TV-Serien, YouTube-Serien …) und je Serie Preis, Tagesgrenze und Angebot.
 * Was am Ordner eingestellt ist, gilt für alle Serien darin; eigene Angaben einer Serie gehen vor. Rechnen macht der Server (videothek.py). */
import { hole, sende, el } from "./gemeinsam.js";
import { fernseherAnsehen } from "./eltern-ausprobieren.js";
import { speichere, karte, hilfe, knopf, zeige, zeile, zahl, schalter, segment, eingabe } from "./eltern-helfer.js";

const viele = (n, eins, mehr) => `${n} ${n === 1 ? eins : mehr}`;
const spanne = (a, b, was) => (a === b ? `${a} ${was}` : `${a} bis ${b} ${was}`);

export function karteSerien({ geheZu }) {
  const box = el("div", { class: "eh-videothek eh-serien" }, karte("📺 Serien", el("p", { class: "eh-hilfe", text: "Wird geladen …" })));
  const offen = new Set(), suchen = new Map();
  let v = null, neuOffen = false, uhr = 0, vorher = null;
  const zaehle = () => [v.titel.filter((t) => t.typ === "serie").length, Object.values(v.serien).reduce((n, s) => n + s.folgen, 0)];
  /** 9.0.11: „Jetzt neu einlesen“ - am Ende steht da, was dazugekommen ist */
  const einlesen = () => { const alt = zaehle(); return sende("/api/eltern/serien-einlesen", {}).then((r) => { v = r; vorher = alt; malen(); }); };
  function ergebnis() {
    if (!vorher || v.scan) return;
    const [s, f] = zaehle().map((n, i) => n - vorher[i]);
    vorher = null;
    const weg = v.serien_ordner.find((o) => o.nicht_lesbar);
    zeige(weg ? `„${weg.name}“ ist gerade nicht erreichbar.` : s > 0 || f > 0 ? `Neu: ${[s > 0 ? viele(s, "Serie", "Serien") : "", f > 0 ? viele(f, "Folge", "Folgen") : ""].filter(Boolean).join(" und ")}` : "Alles eingelesen, nichts Neues dabei.");
  }

  const laden = () => hole("/api/eltern/videothek").then((r) => { v = r; malen(); }).catch((f) => box.replaceChildren(el("p", { class: "eh-hinweis-warn", text: "⚠️ " + f.message }), knopf("Noch einmal", laden, "leise", "")));
  const ordner = (angaben) => sende("/api/eltern/serien-ordner", angaben).then((r) => { v = r; malen(); });
  const inOrdner = (pfad, kopf) => pfad === kopf || pfad.startsWith(kopf + "/");

  function malen() {
    clearTimeout(uhr);
    const alle = v.titel.filter((t) => t.typ === "serie"), gekauft = v.leihen.filter((x) => x.weg === "ganz"), an = alle.filter((t) => v.serien[t.pfad]?.werte.an).length;
    const rest = alle.filter((t) => !t.pfad.startsWith("@s"));
    if (v.stufe === "erwachsen") { box.replaceChildren(karte("📺 Serien", el("p", { class: "eh-hinweis", text: "Im Profil „Erwachsen“ sind alle Serien frei, ohne Diamanten." })), ordnerKarte()); return; }
    box.replaceChildren(...[
      karte("📺 Serien", hilfe("Euer Kind kauft eine ganze Serie und darf sie dann immer wieder ansehen, oder es leiht eine einzelne Folge zum einmaligen Ansehen. Ob Ansehen Zeit kostet, legt ihr je Ordner oder Serie fest. Sperrzeiten gelten immer."),
        el("p", { class: "eh-hilfe", text: alle.length ? `${an} von ${viele(alle.length, "Serie", "Serien")} angeboten` : "Tragt unten euren ersten Serien-Ordner ein." }),
        an ? el("div", { class: "eh-reihe" }, el("button", { type: "button", class: "eh-knopf haupt", text: "▶ So sieht es euer Kind", onclick: () => fernseherAnsehen("archiv-video", "Videothek") })) : null,
        zeile("Alle Serien zusammen, Minuten am Tag (0 = egal)", zahl(v.einstellungen.serien_min, 0, 600, (w, i) => speichere("serien:min", () => sende("/api/eltern/videothek", { serien_min: w }).then((r) => { v = r; }), { feld: i })))),
      ordnerKarte(), ...v.serien_ordner.map(serienKarte),
      rest.length ? karte("🎬 Serien im Film-Ordner", el("p", { class: "eh-hilfe", text: "Diese Serien liegen zwischen euren Filmen." }), ...liste("film", rest)) : null,
      gekauft.length ? karte("💎 Gekaufte Serien", ...gekauft.map((x) => el("div", { class: "eh-eintrag eh-vt-gekauft" }, el("span", { text: `${x.name} · ${x.preis} 💎` }),
        knopf("Zurücknehmen", () => (confirm(`„${x.name}“ zurücknehmen? Euer Kind bekommt ${x.preis} Diamanten zurück.`) ? sende("/api/eltern/videothek-serie-zurueck", { id: x.id }).then((r) => { v = r; malen(); }) : Promise.resolve()), "leise", "")))) : null,
    ].filter(Boolean));
    ergebnis();
    if (v.scan || v.misst) uhr = setTimeout(nachsehen, 4000);
  }
  /** Solange gelesen oder gemessen wird: neue Zahlen holen, aber niemandem das Feld unter den Fingern wegziehen */
  const nachsehen = () => { if (!box.isConnected) return; if (box.contains(document.activeElement) && document.activeElement.matches("input, select")) { uhr = setTimeout(nachsehen, 4000); return; } laden(); };

  /* ------------------------------------------------ Ordner */
  function ordnerKarte() {
    const z = { name: "", link: "", tmdb: true };
    const formular = el("div", { class: "eh-eintrag spalte" }, el("b", { text: "Neuer Serien-Ordner" }),
      zeile("Name am Fernseher", eingabe("", (w) => { z.name = w; }, { type: "text", maxlength: 30, placeholder: "z. B. TV-Serien" })),
      eingabe("", (w) => { z.link = w; }, { type: "url", class: "eh-breit", placeholder: "http://…/share/…", "aria-label": "Freigabelink" }),
      zeile("Bilder und Texte von TMDB", schalter(true, (w) => { z.tmdb = w; })),
      el("p", { class: "eh-hilfe", text: "Bei YouTube-Serien besser aus." }),
      el("div", { class: "eh-reihe" }, knopf("Hinzufügen", () => { neuOffen = false; return ordner({ ...z }).catch((f) => { neuOffen = true; throw f; }); }, "haupt", "Serien-Ordner eingetragen ✔"),
        v.serien_ordner.length ? knopf("Abbrechen", () => { neuOffen = false; malen(); return Promise.resolve(); }, "leise", "") : null));
    return karte("📁 Serien-Ordner", hilfe("Gebt im FileBrowser einen Ordner frei, in dem je Serie ein Unterordner liegt (Teilen, unbefristet, ohne Passwort). Jeder Unterordner wird eine Serie, egal wie die Folgen heißen. Unterordner darin sind Staffeln. Ihr könnt mehrere Ordner eintragen, zum Beispiel TV-Serien und YouTube-Serien."),
      ...v.serien_ordner.map((o) => {
        const d = el("details", { class: "eh-mt-gruppe eh-vt-serie" }, el("summary", {}, el("span", { text: o.name }), el("small", { text: stand(o) })),
          el("div", { class: "eh-eintrag spalte" },
            zeile("Name am Fernseher", eingabe(o.name, (w, i) => speichere("serienordner:name:" + o.id, () => sende("/api/eltern/serien-ordner", { id: o.id, name: w }).then((r) => { v = r; }), { feld: i }), { type: "text", maxlength: 30 })),
            eingabe(o.link, (w, i) => speichere("serienordner:link:" + o.id, () => sende("/api/eltern/serien-ordner", { id: o.id, link: w }).then((r) => { v = r; }), { feld: i }), { type: "url", class: "eh-breit", "aria-label": "Freigabelink" }),
            zeile("Bilder und Texte von TMDB", schalter(o.tmdb, (w) => ordner({ id: o.id, tmdb: w }))),
            el("p", { class: "eh-hilfe", text: "Bei YouTube-Serien besser aus. Dann nimmt der Fernseher das Bild aus dem Ordner der Serie (cover.jpg)." }),
            ...o.sammlung.map((p) => zeile(`„${p.split("/").pop()}“ enthält mehrere Serien`, knopf("Doch eine Serie", () => ordner({ id: o.id, sammlung: o.sammlung.filter((x) => x !== p) }), "leise", ""))),
            el("div", { class: "eh-reihe" }, knopf("Ordner entfernen", () => (confirm(`„${o.name}“ entfernen? Die Dateien bleiben, wo sie sind. Preise und Grenzen dieses Ordners werden gelöscht. Für ausgeliehene und gekaufte Serien daraus bekommt euer Kind die Diamanten zurück.`)
              ? ordner({ id: o.id, loeschen: true }) : Promise.resolve()), "leise", ""))));
        merken(d, "ordner:" + o.id);
        return d;
      }),
      v.serien_ordner.length ? el("p", { class: "eh-hilfe", text: v.scan ? "Die Ordner werden gerade gelesen …" : `Neue Dateien findet der Fernseher von selbst${v.gelesen_am ? `, zuletzt gelesen ${new Date(v.gelesen_am).toLocaleString("de-DE", { weekday: "short", hour: "2-digit", minute: "2-digit" })} Uhr` : ""}. Mit dem Knopf geht es sofort.` }) : null,
      neuOffen || !v.serien_ordner.length ? formular : el("div", { class: "eh-reihe" }, Object.assign(knopf("🔄 Jetzt neu einlesen", einlesen, "leise", ""), { disabled: Boolean(v.scan) }), knopf("➕ Serien-Ordner hinzufügen", () => { neuOffen = true; malen(); return Promise.resolve(); }, "", "")),
      v.serien_ordner.some((o) => o.lose) ? el("p", { class: "eh-hinweis", text: "Einzelne Videos direkt im Serien-Ordner zeigt der Fernseher nicht. Legt sie in einen Unterordner mit dem Namen der Serie." }) : null);
  }
  const stand = (o) => (o.nicht_lesbar ? "⚠️ gerade nicht erreichbar" : !o.gelesen ? "wird gelesen …" : viele(o.serien, "Serie", "Serien") + (o.lose ? ` · ${viele(o.lose, "loses Video", "lose Videos")}` : ""));
  const merken = (d, name) => { d.open = offen.has(name); d.addEventListener("toggle", () => (d.open ? offen.add(name) : offen.delete(name))); };

  /* ------------------------------------------------ Serien eines Ordners */
  function serienKarte(o) {
    const da = v.titel.filter((t) => t.typ === "serie" && inOrdner(t.pfad, o.pfad));
    const allein = da.length === 1 && da[0].pfad === o.pfad;                                        /* der Link zeigt direkt auf eine Serie */
    const vorgabe = el("details", { class: "eh-mt-gruppe eh-vt-serie" }, el("summary", {}, el("span", { text: "⚙️ Vorgabe für alle Serien hier" }), el("small", { text: kurz(v.vorgaben[o.pfad]) })), einsteller(o.pfad, null));
    merken(vorgabe, "vorgabe:" + o.id);
    return karte("📺 " + o.name, hilfe("Die Vorgabe gilt für alle Serien in diesem Ordner. Tippt eine Serie an, wenn sie andere Preise oder Grenzen haben soll."),
      ...(da.length ? [allein ? null : vorgabe, ...liste(o.id, da)] : [el("p", { class: "eh-hinweis", text: v.scan || !o.gelesen ? "Die Serien werden gerade gelesen." : o.nicht_lesbar ? "Der Ordner ist gerade nicht erreichbar." : "In diesem Ordner liegt noch keine Serie." })]));
  }
  const kurz = (w, s = null) => [w.folge === null ? "" : w.preis_art === "laenge" ? `${w.je10} 💎 je 10 Min.` : `Folge ${w.folge} 💎`, w.ganz === null ? "" : w.ganz_art === "anteil" ? (s ? `ganz ${s.ganz} 💎` : `ganz ${w.anteil} %`) : `ganz ${w.ganz} 💎`,
    /* 9.0.14: Die Grenze der Vorgabe gilt für alle Serien zusammen und steht deshalb nur dort */
    w.grenze === "keine" || s?.zusammen ? "" : (s ? "" : "zusammen ") + (w.grenze === "minuten" ? `${w.minuten} Min. am Tag` : `${viele(w.tag, "Folge", "Folgen")} am Tag`), { multimedia: "zählt als Filme & Videos", internet: "zählt als Internet" }[w.zeit] || ""].filter(Boolean).join(" · ");

  function liste(name, serien) {
    const box2 = el("div", { class: "eh-liste" }), such = el("input", { type: "search", class: "eh-breit", placeholder: "Serie suchen", "aria-label": "Serie suchen", value: suchen.get(name) || "" });
    const zeichnen = () => {
      const w = such.value.trim().toLowerCase(), passt = serien.filter((t) => t.name.toLowerCase().includes(w));
      suchen.set(name, such.value);
      box2.replaceChildren(...(passt.length ? passt.map(eintrag) : [el("p", { class: "eh-hilfe", text: "Nichts gefunden." })]));
    };
    such.addEventListener("input", zeichnen);
    zeichnen();
    return [serien.length > 8 ? such : null, box2];
  }

  function eintrag(t) {
    const klein = el("small"), haken = schalter(v.serien[t.pfad].werte.an, (an) => aendern({ an }, { sofort: true }));
    haken.setAttribute("aria-label", `„${t.name}“ anbieten`);
    haken.addEventListener("click", (e) => e.stopPropagation());
    const d = el("details", { class: "eh-mt-gruppe eh-vt-serie" }, el("summary", {}, el("span", { text: t.name }), haken, klein));
    const kopf = () => { const s = v.serien[t.pfad]; if (!s) return;
      klein.textContent = [t.zu_alt ? "⚠️ über eurer Altersgrenze" : s.werte.an ? kurz(s.werte, s) : "nicht angeboten", eigene(s) && t.pfad.startsWith("@s") ? "eigene Werte" : ""].filter(Boolean).join(" · "); haken.checked = s.werte.an; };
    const aendern = (angaben, opt) => senden(t.pfad, angaben, opt, kopf);
    let inhalt = null;
    const fuellen = () => { if (!inhalt) d.append(inhalt = einsteller(t.pfad, t, kopf)); };
    kopf();
    merken(d, t.pfad);
    d.addEventListener("toggle", () => d.open && fuellen());
    if (d.open) fuellen();
    return d;
  }
  const eigene = (s) => Object.keys(s.eigen).some((k) => k !== "an");
  const senden = (pfad, angaben, { feld = null, sofort = false } = {}, danach = null) => speichere("serie:" + pfad + Object.keys(angaben), () =>
    sende("/api/eltern/videothek", { serien: { [pfad]: angaben } }).then((r) => { v = r; danach?.(); }), { feld, sofort });

  /** Alle Einstellungen einer Serie (t) oder der Vorgabe eines Ordners (t = null) */
  function einsteller(pfad, t, kopf = null) {
    const inhalt = el("div", { class: "eh-eintrag spalte" }), lies = () => (t ? v.serien[pfad]?.werte : v.vorgaben[pfad]), texte = [];
    const text = (rechne) => { const p = el("p", { class: "eh-hilfe" }); texte.push([p, rechne]); return p; };
    const neueTexte = () => { for (const [p, rechne] of texte) { p.textContent = rechne() || ""; p.hidden = !p.textContent; } };
    const danach = (bauen) => () => { kopf?.(); if (bauen) zeichnen(); else neueTexte(); if (!t) { const k = inhalt.parentElement?.querySelector("summary small"); if (k) k.textContent = kurz(lies()); alleKoepfe = true; } };
    const wahl = (angaben) => senden(pfad, angaben, { sofort: true }, danach(true));
    const wert = (name, min, max) => zahl(lies()[name], min, max, (w, i) => senden(pfad, { [name]: w }, { feld: i }, danach(false)));
    let alleKoepfe = false;
    if (!t) setTimeout(() => inhalt.closest("details")?.addEventListener("toggle", (e) => { if (!e.target.open && alleKoepfe) { alleKoepfe = false; malen(); } }));   /* Vorgabe geändert: beim Zuklappen stehen die Serien darunter neu da */

    function zeichnen() {
      const w = lies(), s = t ? v.serien[pfad] : null, geld = v.einstellungen.diamanten;
      if (!w) return;
      texte.length = 0;
      const laenge = () => { const x = t && v.serien[pfad]; return !x ? "" : [viele(x.folgen, "Folge", "Folgen"), x.staffeln > 1 ? `${x.staffeln} Staffeln` : "", x.gemessen ? `je ${spanne(x.min, x.max, "Minuten")} lang` : v.misst ? "Länge wird gemessen …" : ""].filter(Boolean).join(" · "); };
      inhalt.replaceChildren(...[
        t ? text(laenge) : null,
        t?.zu_alt ? el("p", { class: "eh-hinweis-warn", text: `Diese Serie liegt über eurer Altersgrenze (ab ${v.einstellungen.alter}).` }) : null,
        zeile(t ? "Euer Kind darf sie ausleihen" : "Alle Serien hier anbieten", schalter(w.an, (an) => wahl({ an }))),
        t ? null : el("p", { class: "eh-hilfe", text: "Einzelne Serien könnt ihr darunter trotzdem an- oder ausschalten. Eingeschaltet sind auch Serien dabei, die später dazukommen." }),
        t ? null : el("div", { class: "eh-reihe" }, knopf("💎 Einmal kaufen, für immer behalten", () => { wahl({ folge: null, ganz_art: "fest", ganz: 50, grenze: "keine", zeit: "multimedia" }); return Promise.resolve(); }, "leise", "")),
        t ? null : el("p", { class: "eh-hilfe", text: "Gut für YouTube-Kanäle wie Malen oder Tanzen lernen: Jede Serie kostet einmal 50 💎, danach zählt Ansehen zu Filme & Videos. Alles lässt sich unten ändern." }),
        el("h4", { text: "Einzelne Folgen" }),
        zeile("Einzelne Folgen ausleihen", schalter(w.folge !== null, (an) => wahl({ folge: an ? v.serie_vorgabe.folge : null }))),
        ...(w.folge !== null && geld ? [
          zeile("Preis", segment([["fest", "Fest je Folge"], ["laenge", "Nach Länge"]], w.preis_art, (x) => wahl({ preis_art: x }))),
          w.preis_art === "laenge" ? zeile("Je 10 Minuten 💎", wert("je10", 0, 500)) : zeile("Je Folge 💎", wert("folge", 0, 5000)),
          w.preis_art === "laenge" ? text(() => { const x = t && v.serien[pfad], j = lies().je10; return x?.gemessen ? `Das macht ${spanne(x.preis_min, x.preis_max, "💎")} je Folge.` : `Eine Folge mit 10 Minuten kostet ${j} 💎, eine mit 45 Minuten ${j ? Math.max(1, Math.floor(4.5 * j + .5)) : 0} 💎.`; }) : null] : []),
        el("h4", { text: "Ganze Serie" }),
        zeile("Ganze Serie kaufen", schalter(w.ganz !== null, (an) => wahl({ ganz: an ? v.serie_vorgabe.ganz : null }))),
        ...(w.ganz !== null && geld ? [
          zeile("Preis", segment([["fest", "Fester Preis"], ["anteil", "Nach Folgen"]], w.ganz_art, (x) => wahl({ ganz_art: x }))),
          w.ganz_art === "anteil" ? zeile("Prozent vom Preis aller Folgen", wert("anteil", 10, 100)) : zeile("Preis für alles 💎", wert("ganz", 0, 5000)),
          text(() => { const x = t && v.serien[pfad], y = lies(); return y.ganz_art === "anteil" ? (x ? `Alle ${x.folgen} Folgen einzeln wären ${x.alle} 💎, die ganze Serie kostet ${x.ganz} 💎.` : `So kostet eine kurze Serie weniger als eine lange. 100 % sind so viel wie alle Folgen einzeln.`)
            : x?.alle ? `Alle ${x.folgen} Folgen einzeln wären ${x.alle} 💎.` : ""; })] : []),
        el("h4", { text: "Am Tag" }),
        zeile("Grenze", segment([["folgen", "Folgen"], ["minuten", "Minuten"], ["keine", "Keine"]], w.grenze, (x) => wahl({ grenze: x }))),
        w.grenze === "keine" ? null : w.grenze === "minuten" ? zeile("Minuten am Tag, höchstens", wert("minuten", 5, 600)) : zeile("Folgen am Tag, höchstens", wert("tag", 1, 20)),
        text(() => { const x = t && v.serien[pfad], y = lies(); if (y.grenze === "keine") return y.zeit === "frei" ? "Euer Kind kann so viel ansehen, wie es mag. Nur Sperrzeiten gelten." : "Hier begrenzt nur die Zeit darunter.";
          if (y.grenze === "minuten") return x?.gemessen ? `Das sind etwa ${viele(Math.max(1, Math.floor((y.minuten + 3) / x.mitte)), "Folge", "Folgen")}. Eine Folge geht am Tag immer, auch wenn sie länger ist.` : "Gut bei verschieden langen Folgen. Eine Folge geht am Tag immer, auch wenn sie länger ist.";
          return x?.gemessen ? `Das sind etwa ${spanne(y.tag * x.min, y.tag * x.max, "Minuten")}.` : ""; }),
        w.grenze === "keine" ? null : text(() => (!t ? "Diese Grenze gilt für alle Serien in diesem Ordner zusammen. Nur Serien mit eigener Grenze zählen für sich."
          : v.serien[pfad]?.zusammen ? "Das ist die Grenze des Ordners: Sie gilt für alle Serien darin zusammen. Tragt ihr hier etwas ein, zählt diese Serie für sich." : pfad.startsWith("@s") && pfad.includes("/") ? "Diese Serie zählt für sich, zusätzlich zur Grenze des Ordners." : "")),
        el("h4", { text: "Zeit" }),
        zeile("Ansehen zählt als", segment([["frei", "Ohne Limit"], ["multimedia", "Filme & Videos"], ["internet", "Internet"]], w.zeit, (x) => wahl({ zeit: x }))),
        text(() => (lies().zeit === "frei" ? "Ansehen kostet keine Zeit." : `Ansehen zählt zur Bildschirmzeit und zu „${lies().zeit === "internet" ? "Internet" : "Filme & Videos"}“. Wie viel das am Tag ist, stellt ihr unter Zeit & Regeln ein. Stöbern und Kaufen kostet nichts.`)),
        t && t.pfad.startsWith("@s") && eigene(s) ? el("div", { class: "eh-reihe" }, knopf("Wieder wie die Vorgabe", () => { wahl({ wie_ordner: true }); return Promise.resolve(); }, "leise", "")) : null,
        t && t.pfad.startsWith("@s") && t.pfad.includes("/") && s.staffeln > 1 ? el("div", { class: "eh-reihe" }, knopf("Das sind mehrere Serien", () => { const o = v.serien_ordner.find((x) => inOrdner(pfad, x.pfad));
          return ordner({ id: o.id, sammlung: [...o.sammlung, pfad] }); }, "leise", "")) : null,
      ].filter(Boolean));
      neueTexte();
    }
    zeichnen();
    return inhalt;
  }

  laden();
  return box;
}
