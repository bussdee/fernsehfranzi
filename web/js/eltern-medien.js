/* FernsehFranzi – Eltern-Seite: Filme & Musik prüfen und ausbessern.
 *
 * karteMedien(art) zeigt das Ergebnis des letzten Scans (art "video" oder "musik"): je Kategorie-Ordner die gefundenen
 * Filme/Serien bzw. Alben mit Cover, Titel, Jahr und Treffer-Sicherheit. Je Eintrag: „Treffer falsch?“ (andere Treffer
 * des Scans oder neu suchen), „Cover hochladen“ (das Handy verkleinert das Bild), „Ohne Cover“. Kategorien bekommen einen
 * eigenen Namen und ein Symbol – so heißen die Reihen am Fernseher. Filter: alle · unsicher · ohne Cover.
 * Cover-Vorschauen lädt die Seite erst, wenn sie sichtbar werden (fetch mit der Eltern-Sitzung, danach als Blob-URL). */
import { hole, sende, el, anfrageKopf } from "./gemeinsam.js";
import { zeige, fehlerText, speichere, knopf, karte, hilfe, segment, auswahl, nachBuchstaben } from "./eltern-helfer.js";

const SYMBOLE = ["", "📁", "🎬", "📺", "🏰", "👑", "🦁", "🐾", "🚀", "🦸", "🎄", "🎃", "😂", "🌙", "⭐", "🎵", "🎸", "🎤", "🧸", "💃", "🎻", "📚"]
  .map((s) => [s, s || "– kein –"]);
const COVER_PX = 400;                     /* so breit speichert der Fernseher ein eigenes Cover (Pi 3: klein halten) */

/* Bild vom Handy auf höchstens 400 px Breite verkleinern → JPEG als data-URL */
function verkleinern(datei) {
  return new Promise((ok, fehler) => {
    const url = URL.createObjectURL(datei);
    const img = new Image();
    img.onload = () => {
      const k = Math.min(1, COVER_PX / img.naturalWidth);
      const c = el("canvas", { width: Math.round(img.naturalWidth * k), height: Math.round(img.naturalHeight * k) });
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      ok(c.toDataURL("image/jpeg", 0.85));
    };
    img.onerror = () => { URL.revokeObjectURL(url); fehler(new Error("Das Bild lässt sich nicht öffnen.")); };
    img.src = url;
  });
}

/* Vorschau erst laden, wenn sie zu sehen ist */
const beobachter = "IntersectionObserver" in window ? new IntersectionObserver((alle) => alle.forEach((x) => {
  if (!x.isIntersecting) return;
  beobachter.unobserve(x.target);
  x.target.laden?.();
}), { rootMargin: "200px" }) : null;

function vorschau(art, e) {
  const box = el("div", { class: "eh-md-cover" + (e.kein_cover ? " aus" : ""), text: e.kein_cover ? "🚫" : art === "video" ? "🎞️" : "💿" });
  if (!e.cover) return box;
  box.laden = async () => {
    try {
      const a = await fetch(`/api/eltern/medien-bild?art=${art}&pfad=${encodeURIComponent(e.pfad)}&v=${Date.now() % 1e6}`, { headers: anfrageKopf(false) });
      if (!a.ok) return;
      const img = el("img", { alt: "", src: URL.createObjectURL(await a.blob()) });
      img.onload = () => URL.revokeObjectURL(img.src);
      box.replaceChildren(img);
    } catch (_) { /* bleibt das Symbol */ }
  };
  if (beobachter) beobachter.observe(box); else box.laden();
  return box;
}

export function karteMedien(art) {
  const film = art === "video";
  const kopf = el("div", { class: "eh-hilfe" });
  const liste = el("div", { class: "eh-md-liste" }), hinweis = el("div");
  let daten = { eintraege: [], kategorien: [] }, filter = "alle", offen = null, sucht = "";
  const VIELE = 12, buendelOffen = new Set();
  let warLauf = false;

  const unsicher = (e) => e.gefunden && !e.von_hand && typeof e.sicherheit === "number" && e.sicherheit < (daten.unsicher_ab || 70);
  const ohneCover = (e) => !e.cover;
  const heisst = (e) => !sucht || `${e.name || ""} ${e.titel || ""} ${e.pfad}`.toLowerCase().includes(sucht);
  const passt = (e) => heisst(e) && (filter === "alle" || (filter === "unsicher" && (unsicher(e) || !e.gefunden)) || (filter === "cover" && ohneCover(e)));

  const such = el("input", { type: "search", class: "eh-breit eh-md-suche", hidden: true, placeholder: film ? "Film oder Serie suchen" : "Band oder Album suchen", "aria-label": film ? "Gefundene Filme durchsuchen" : "Gefundene Alben durchsuchen" });
  such.addEventListener("input", () => { sucht = such.value.trim().toLowerCase(); zeichne(); });

  function laden() {
    return hole("/api/eltern/medien?art=" + art).then((d) => { daten = d; zeichne(); })
      .catch((e) => liste.replaceChildren(hilfe("⚠️ " + fehlerText(e))));
  }

  function zeichne() {
    const alle = daten.eintraege;
    if (!offen) offen = new Set(alle.length > VIELE ? [] : [""]);              /* 9.0.8: lange Listen beginnen zugeklappt */
    such.hidden = alle.length <= VIELE;
    const n = { unsicher: alle.filter((e) => unsicher(e) || !e.gefunden).length, cover: alle.filter(ohneCover).length };
    kopf.textContent = !alle.length ? "Noch nichts gefunden – oben die Einträge freigeben und „🔎 Infos holen“ drücken."
      : `${alle.length} ${film ? "Filme/Serien" : "Alben"} · ${daten.kategorien.length} Kategorien · ⚠️ ${n.unsicher} unsicher/nicht gefunden · ` +
        `${n.cover} ohne Cover` + (daten.zeit ? ` · Stand ${daten.zeit.slice(8, 10)}.${daten.zeit.slice(5, 7)}. ${daten.zeit.slice(11, 16)}` : "");
    hinweis.replaceChildren(...[daten.neu?.length ? el("p", { class: "eh-hinweis", text: `Noch nicht freigegeben: ${daten.neu.slice(0, 8).map((p) => p.split("/").pop()).join(", ")}${daten.neu.length > 8 ? ` und ${daten.neu.length - 8} weitere` : ""}. Freigeben könnt ihr oben auf dieser Seite.` }) : null,
      daten.nicht_lesbar?.length ? el("p", { class: "eh-hinweis-warn", text: `Nicht lesbar: ${daten.nicht_lesbar.slice(0, 5).map((p) => p.split("/").pop()).join(", ")}. Dort gilt noch der letzte Stand.` }) : null,
      daten.unvollstaendig ? el("p", { class: "eh-hinweis-warn", text: "Der Ordner ist sehr groß, es wurde nicht alles gelesen." }) : null].filter(Boolean));
    /* Gruppen: Einträge ganz oben, dann jede Kategorie (Unterkategorien eingerückt) */
    const gruppen = [{ pfad: "", name: film ? "Ohne Kategorie" : "Ganz oben", tiefe: 0 },
      ...daten.kategorien.slice().sort((a, b) => a.pfad.localeCompare(b.pfad, "de"))
        .map((k) => Object.assign({}, k, { tiefe: k.pfad.split("/").length - (k.pfad.startsWith("@") ? 1 : 0) }))];
    const teile = [];
    for (const g of gruppen) {
      const darin = alle.filter((e) => e.gruppe === g.pfad && passt(e));
      if (!darin.length && (filter !== "alle" || sucht || !g.pfad)) continue;
      teile.push({ g, darin });
    }
    const oben = teile.filter((t) => !t.g.pfad), rest = teile.filter((t) => t.g.pfad), ordner = (t) => t.g.pfad.replace(/^@\d+\//, "").split("/")[0];
    const gebuendelt = rest.length > VIELE && !sucht;                           /* viele Bands: nach Buchstaben */
    const knoten = [...oben, ...(gebuendelt ? [] : rest)].map((t) => gruppe(t.g, t.darin)).concat(!gebuendelt ? [] : nachBuchstaben(rest, ordner).map((b) => {
      const innen = el("div", { class: "eh-md-liste" }), fuellen = () => { if (!innen.childElementCount) innen.append(...b.es.map((t) => gruppe(t.g, t.darin))); };
      const box = el("details", { class: "eh-mt-gruppe eh-md-buendel" }, el("summary", {}, el("span", { text: b.von === b.bis ? b.von : `${b.von} – ${b.bis}` }), el("small", { text: `${b.es.length} Ordner` })), innen);
      if (buendelOffen.has(b.von)) { box.open = true; fuellen(); }
      box.addEventListener("toggle", () => { if (!box.isConnected) return; if (box.open) { buendelOffen.add(b.von); fuellen(); } else buendelOffen.delete(b.von); });
      return box;
    }));
    liste.replaceChildren(...(knoten.length ? knoten : [hilfe(sucht ? "Nichts gefunden." : filter === "alle" ? "" : "Hier passt nichts – alles in Ordnung 👍")]));
  }

  function gruppe(g, darin) {
    const titel = `${g.symbol || "📁"} ${g.anzeige || g.name}` + (g.anzeige && g.anzeige !== g.name ? ` (${g.name})` : "") + ` · ${darin.length}`;
    const box = el("details", { class: "eh-md-gruppe", style: `margin-left:${Math.max(0, g.tiefe - 1) * 12}px` }, el("summary", { text: titel }));
    box.open = offen.has(g.pfad) || Boolean(sucht) || (filter !== "alle" && darin.length <= VIELE);
    box.addEventListener("toggle", () => {
      if (sucht) return fuellen();
      if (box.open) { offen.add(g.pfad); fuellen(); } else offen.delete(g.pfad);
    });
    const fuellen = () => {
      if (box.childElementCount > 1) return;
      if (g.pfad) box.append(kategorieFelder(g));
      box.append(el("div", { class: "eh-md-raster" }, ...darin.map(eintrag)));
    };
    if (box.open) fuellen();
    return box;
  }

  function kategorieFelder(g) {
    const name = el("input", { type: "text", maxlength: 30, value: g.anzeige || "", placeholder: g.name, class: "eh-breit", "aria-label": "Name am Fernseher" });
    let symbol = g.symbol || "";
    const sichern = () => speichere("md-kat:" + g.pfad, () => sende("/api/eltern/medien-kategorie", { art, pfad: g.pfad, anzeige: name.value, symbol })
      .then((r) => { g.anzeige = r.anzeige; g.symbol = r.symbol; }), { feld: name });
    name.addEventListener("input", sichern);
    return el("div", { class: "eh-md-kat" }, el("small", { text: "Name und Symbol am Fernseher:" }),
      el("div", { class: "eh-reihe eng" }, auswahl(SYMBOLE, symbol, (v) => { symbol = v; sichern(); }), name));
  }

  function eintrag(e) {
    const sicher = e.von_hand ? ["✋ von Hand", "ok"] : !e.gefunden ? ["❓ nicht gefunden", "warn"]
      : unsicher(e) ? [`⚠️ unsicher (${e.sicherheit} %)`, "warn"] : [`✔ ${typeof e.sicherheit === "number" ? e.sicherheit + " %" : "gefunden"}`, "ok"];
    const zeile_ = el("div", { class: "eh-md-eintrag" });
    const panel = el("div", { class: "eh-md-panel", hidden: true });
    const datei = el("input", { type: "file", accept: "image/*", hidden: true });
    datei.addEventListener("change", async () => {
      const f = datei.files?.[0];
      if (!f) return;
      try {
        await sende("/api/eltern/medien-cover", { art, pfad: e.pfad, bild: await verkleinern(f) });
        zeige("Cover gespeichert ✔"); e.cover = true; e.cover_eigen = true; e.kein_cover = false; zeile_.replaceWith(eintrag(e));
      } catch (f_) { zeige(fehlerText(f_), true); }
    });
    const typ = e.typ === "serie" ? "Serie" : e.typ === "album" ? "Album" : "Film";
    zeile_.append(vorschau(art, e),
      el("div", { class: "eh-md-text" },
        el("b", { text: (e.titel || e.name) + (e.jahr ? ` (${e.jahr})` : "") }),
        el("small", { text: `${typ} · ${e.kuenstler ? e.kuenstler + " · " : ""}${film && e.fsk !== null && e.fsk !== undefined ? `FSK ${e.fsk} · ` : ""}Ordner: ${e.name}` }),
        el("span", { class: "eh-md-sicher " + sicher[1], text: sicher[0] + (e.cover_eigen ? " · 📷 eigenes Cover" : "") }),
        el("div", { class: "eh-md-knoepfe" },
          knopf("🔍 Treffer falsch?", () => { panel.hidden = !panel.hidden; if (!panel.hidden && !panel.childElementCount) panelFuellen(); return Promise.resolve(); }, "leise klein", ""),
          knopf("📷 Cover", () => { datei.click(); return Promise.resolve(); }, "leise klein", ""),
          knopf(e.kein_cover ? "🖼️ Cover zeigen" : "🚫 Ohne Cover", () => sende("/api/eltern/medien-ohne-cover", { art, pfad: e.pfad, an: !e.kein_cover })
            .then((r) => { e.kein_cover = r.kein_cover; if (r.kein_cover) e.cover = false; zeile_.replaceWith(eintrag(e)); if (!r.kein_cover) laden(); }), "leise klein", "Gespeichert ✔"))),
      datei, panel);

    function wahlKnopf(t) {
      const b = el("button", { class: "eh-film-wahl", type: "button" },
        t.poster ? el("img", { src: t.poster, alt: "", loading: "lazy", referrerpolicy: "no-referrer", onerror: (ev) => ev.target.replaceWith(el("div", { class: "eh-film-leer", text: film ? "🎞️" : "💿" })) })
          : el("div", { class: "eh-film-leer", text: film ? "🎞️" : "💿" }),
        el("b", { text: t.titel }), el("small", { text: [t.jahr || "?", film ? (t.art === "tv" ? "Serie" : "Film") : t.kuenstler].filter(Boolean).join(" · ") }));
      b.addEventListener("click", () => sende("/api/eltern/medien-waehlen", { art, pfad: e.pfad, id: t.id, typ: t.art || "" })
        .then((r) => { zeige(`Übernommen: ${r.titel}`); laden(); }).catch((f) => zeige(fehlerText(f), true)));
      return b;
    }
    function panelFuellen() {
      const ergebnis = el("div", { class: "eh-film-treffer" });
      const feld = el("input", { type: "text", value: e.suche || e.name, maxlength: 100, class: "eh-breit",
                                 placeholder: film ? "Titel (gern mit Jahr)" : "Künstler – Album" });
      const suchen = () => sende("/api/eltern/medien-suche", { art, text: feld.value }).then(({ treffer }) => {
        ergebnis.replaceChildren(...(treffer.length ? treffer.map(wahlKnopf)
          : [hilfe("Nichts gefunden – anders schreiben, z. B. ohne Untertitel" + (film ? " oder auf Englisch." : " oder nur den Album-Namen."))]));
      });
      feld.addEventListener("keydown", (ev) => { if (ev.key === "Enter") suchen().catch((f) => zeige(fehlerText(f), true)); });
      panel.append(
        e.alternativen.length ? el("small", { text: "Andere Treffer der Suche – antippen zum Übernehmen:" }) : "",
        e.alternativen.length ? el("div", { class: "eh-film-treffer" }, ...e.alternativen.map(wahlKnopf)) : "",
        el("div", { class: "eh-reihe eng" }, feld, knopf("Suchen", suchen, "haupt", "")), ergebnis);
    }
    return zeile_;
  }

  /* Läuft „Infos holen“ (Karte darüber), danach neu laden */
  const takt = setInterval(() => {
    if (!box.isConnected) { if (box.dataset.gezeigt) clearInterval(takt); return; }
    box.dataset.gezeigt = "1";
    hole("/api/eltern/metadaten").then((st) => {
      if (st.laeuft) kopf.textContent = `⏳ Suche läuft … ${st.fertig} von ${st.gesamt || "?"}`;
      if (warLauf && !st.laeuft) laden();
      warLauf = Boolean(st.laeuft);
    }).catch(() => {});
  }, 5000);

  const box = karte(film ? "🖼️ Filme prüfen & Cover" : "🖼️ Alben prüfen & Cover",
    hilfe((film ? "Ordner sind Kategorien: Jeder Film (Datei oder Film-Ordner) und jede Serie (Staffel-Ordner, nummerierte Folgen) wird einzeln gesucht. "
                : "Ordner mit Liedern sind Alben, der Ordner darüber ist der Künstler – andere Ordner sind Kategorien. ") +
          "Prüft hier die gefundenen Cover. „Treffer falsch?“ zeigt andere Treffer oder sucht neu; „📷 Cover“ nimmt ein eigenes Bild " +
          "(z. B. ein Foto der DVD-Hülle); „Ohne Cover“ zeigt am Fernseher nur ein Symbol. Name und Symbol einer Kategorie stehen " +
          "am Fernseher über ihrer Reihe."),
    el("div", { class: "eh-reihe eng eh-md-kopf" }, kopf, knopf("🔄", () => laden(), "leise rund", "")),
    segment([["alle", "Alle"], ["unsicher", "⚠️ Unsicher"], ["cover", "🖼️ Ohne Cover"]], filter, (v) => { filter = v; zeichne(); }),
    such, hinweis, liste);
  laden();
  return box;
}
