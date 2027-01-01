/* FernsehFranzi 8.1 - Retro-Bereich der Startseite: Reihen (Weiter spielen, Lieblingsspiele, Zuletzt gespielt, Konsolen),
 * die Spiele einer Konsole und „Meine Rekorde“. start.js zeichnet die Reihen mit seinen Kacheln (gleiche Navigation:
 * Pfeile, OK, Ziffern, STOP); hier entstehen nur die Kachel-Daten und die Rekorde-Seite.
 * Daten: GET /api/retro/bereich (eine Anfrage), GET /api/retro/system?id=, Cover: GET /api/retro/bild?id=&v=. */
import { el, bild, hole, mitBild } from "./gemeinsam.js";

export const RETRO_FARBE = "#6b2fa8";
const coverUrl = (s) => (s.bild ? `/api/retro/bild?id=${encodeURIComponent(s.id)}&v=${s.bild}` : "");

/** 75 -> „1 h 15 min“, 20 -> „20 min“, 0 -> „0 min“ */
export function dauer(sek) {
  const m = Math.round((sek || 0) / 60);
  if (m < 60) return `${m} min`;
  return `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`;
}
function zuletztText(z) {
  if (!z) return "";
  const d = new Date(+z.slice(0, 4), +z.slice(4, 6) - 1, +z.slice(6, 8));
  const heute = new Date(); heute.setHours(0, 0, 0, 0);
  const tage = Math.round((heute - d) / 86400000);
  return tage <= 0 ? "heute gespielt" : tage === 1 ? "gestern gespielt" : tage < 7 ? `vor ${tage} Tagen` : `${z.slice(6, 8)}.${z.slice(4, 6)}.`;
}

/** Kachel-Daten eines Spiels. games = Kachel „Games“ aus /api/apps (Freigabe, Grund, Sperre gelten für jedes Spiel). */
export function spielKachel(s, games, opt = {}) {
  const zeit = s.heute_s >= 60 ? `heute ${dauer(s.heute_s)}` : s.s >= 60 ? `${dauer(s.s)} gespielt` : opt.zuletzt ? zuletztText(s.zuletzt) : "";
  const info = [s.genre, s.jahr, s.spieler && s.spieler !== "1" ? `${s.spieler} Spieler` : ""].filter(Boolean).join(" · ");
  return { id: "retro:" + s.id, typ: "retro", name: s.name, cover: coverUrl(s), symbol: "spiel", farbe: opt.farbe || RETRO_FARBE,
           zusatz: opt.zusatz ?? zeit, spiel: { system: s.system, rom: s.rom }, weiter: Boolean(opt.weiter),
           info: opt.info || info || (s.s ? `Schon ${dauer(s.s)} gespielt` : "Noch nie gespielt – probier es aus!"),
           frei: games ? games.frei !== false : true, grund: games?.grund, sperre: games?.sperre, zaehlt: true };
}

/** Reihen der Bereichsseite: [{titel, eintraege, art}] - leere Reihen lässt start.js weg. */
export function retroReihen(r, games) {
  const reihen = [];
  const alle = games ? { ...games, id: "games", name: "Alle Spiele", zusatz: "die ganze Liste", ordnerSymbol: "🕹️", farbe: "#2b2f6b" } : null;
  const oben = [];
  if (r.weiter) {
    const w = r.weiter;
    oben.push(spielKachel(w, games, { weiter: true, farbe: "#8a2f6b",
      zusatz: w.stand ? "Da, wo du aufgehört hast" : zuletztText(w.zuletzt),
      info: w.stand ? "OK – weiter genau da, wo du aufgehört hast" : `Zuletzt gespielt: ${w.name}` }));
    oben[0].gross = true;
  }
  if (r.rekorde_an && r.rekorde) {
    const rk = r.rekorde;
    oben.push({ id: "retro-rekorde", typ: "retro-rekorde", name: "Meine Rekorde", ordnerSymbol: "🏆", farbe: "#a8791c", frei: true,
                zusatz: rk.heute_s >= 60 ? `heute ${dauer(rk.heute_s)}` : `${rk.entdeckt} von ${rk.spiele_gesamt} entdeckt`,
                info: "Deine Spielzeit, dein Lieblingsspiel und deine Rekorde" });
  }
  if (r.abzeichen) oben.push({ id: "retro-abzeichen", typ: "retro-abzeichen", name: "Meine Abzeichen", ordnerSymbol: "🏅", farbe: "#2f7d5b", frei: true,   /* 9.1.2 */
    zusatz: r.abzeichen.anzahl === 1 ? "1 Abzeichen" : `${r.abzeichen.anzahl} Abzeichen`, info: "Abzeichen, die du in Retro-Spielen gewonnen hast" });
  /* 9.2: Mit dem Spiele-Shop gibt es kein RetroPie-Menü, dafür den Weg in den Shop */
  if (r.shop) oben.push({ id: "retro-shop", regal: "spiele", typ: "spiel", name: "Spiele-Shop", ordnerSymbol: "🛍️", farbe: "#c2413a", frei: true, zusatz: r.shop.offen === 1 ? "1 neues Spiel" : `${r.shop.offen} neue Spiele`, info: "Such dir neue Spiele für deine Diamanten aus" });
  else if (alle) oben.push(alle);
  oben.push({ id: "retro-neu", typ: "retro-neu", name: "Neue Spiele suchen", ordnerSymbol: "🔄", farbe: "#3b5b8c", frei: true, zusatz: "nach dem Kopieren",   /* 9.1.2 */
    info: "OK liest alle Spiele neu ein und holt fehlende Bilder" });
  reihen.push({ titel: r.weiter ? "Weiter spielen" : "Retro-Spiele", eintraege: oben, art: "retro-oben" });
  reihen.push({ titel: r.lieblinge_auto ? "Deine Meistgespielten" : "Lieblingsspiele",
                eintraege: (r.lieblinge || []).map((s) => spielKachel(s, games)), art: "retro-cover" });
  reihen.push({ titel: "Zuletzt gespielt", eintraege: (r.zuletzt || []).map((s) => spielKachel(s, games, { zuletzt: true })), art: "retro-cover" });
  reihen.push({ titel: "Konsolen", art: "retro-systeme", eintraege: (r.systeme || []).map((s) => ({
    id: "retro-sys:" + s.id, typ: "retro-system", system: s.id, name: s.name, farbe: s.farbe, ordnerSymbol: "🎮", frei: true,
    cover: s.cover ? `/api/retro/bild?id=${encodeURIComponent(s.cover)}&v=1` : "",
    zusatz: s.anzahl === 1 ? "1 Spiel" : `${s.anzahl} Spiele`, info: `${s.voll || s.name} – OK zeigt alle Spiele` })) });
  return reihen;
}

/** Spiele einer Konsole als Raster (je spalten Kacheln eine Reihe). */
export function systemReihen(liste, games, spalten) {
  const kacheln = (liste.spiele || []).map((s) => spielKachel(s, games, { farbe: liste.system?.farbe }));
  const reihen = [];
  for (let i = 0; i < kacheln.length; i += spalten) reihen.push({ titel: "", eintraege: kacheln.slice(i, i + spalten), art: "raster retro-cover" });
  return reihen;
}

/** „Meine Rekorde“ als Seite über der Startseite. Rückgabe wie ein Spiel: {taste, schliesse}. */
export function oeffneRekorde(box, r) {
  const rk = r?.rekorde;
  box.classList.add("retro-rekorde-seite");
  const karte = (symbol, titel, wert, unter) => el("div", { class: "rr-karte" },
    el("div", { class: "rr-symbol" }, bild(symbol)), el("div", { class: "rr-titel", text: titel }),
    el("div", { class: "rr-wert" + (String(wert).length > 12 ? " lang" : ""), text: wert }), unter ? el("div", { class: "rr-unter", text: unter }) : null);
  const tagText = (t) => (t ? `${t.slice(8, 10)}.${t.slice(5, 7)}.` : "");
  let inhalt;
  if (!rk || !rk.entdeckt) {
    inhalt = el("div", { class: "rr-leer" }, bild("🎮", "icon rr-leer-bild"),
      el("p", { text: "Noch keine Rekorde." }), el("p", { class: "leise", text: "Spiel ein Retro-Spiel – ich zähle mit und zeige dir hier deine Rekorde!" }));
  } else {
    const maxWoche = Math.max(1, ...rk.woche.map((w) => w.s));
    inhalt = el("div", { class: "rr-inhalt" },
      el("div", { class: "rr-raster" },
        karte("⏳", "Heute gespielt", dauer(rk.heute_s), `Diese Woche: ${dauer(rk.woche_s)}`),
        karte("⭐", "Lieblingsspiel", rk.liebling?.name || "–", rk.liebling ? `${dauer(rk.liebling.s)} insgesamt` : ""),
        karte("🏆", "Längste Runde", rk.laengste ? dauer(rk.laengste.s) : "–", rk.laengste?.name || ""),
        karte("🥇", "Bester Tag", rk.tag ? dauer(rk.tag.s) : "–", rk.tag ? `${rk.tag.name} am ${tagText(rk.tag.tag)}` : ""),
        karte("🚀", "Am öftesten gestartet", rk.meiste_starts?.name || "–", rk.meiste_starts ? `${rk.meiste_starts.s}-mal` : ""),
        karte("🧩", "Entdeckt", `${rk.entdeckt} von ${rk.spiele_gesamt} Spielen`, `${rk.systeme_entdeckt} von ${rk.systeme_gesamt} Konsolen`)),
      rk.woche.length ? el("div", { class: "rr-woche" }, el("h3", { text: "Diese Woche" }),
        ...rk.woche.map((w) => el("div", { class: "rr-balken-zeile" },
          w.bild ? el("img", { class: "rr-cover", src: coverUrl(w), alt: "", loading: "lazy", decoding: "async" }) : el("span", { class: "rr-cover leer" }, bild("🎮")),
          el("span", { class: "rr-name", text: w.name }),
          el("span", { class: "rr-balken" }, el("i", { style: `width:${Math.max(3, Math.round(w.s / maxWoche * 100))}%` })),
          el("span", { class: "rr-zeit", text: dauer(w.s) })))) : null);
  }
  box.append(el("div", { class: "overlay-kopf" }, el("h2", {}, ...mitBild("🏆 Meine Retro-Rekorde", "icon kopf-icon"))),
    el("div", { class: "overlay-inhalt" }, inhalt), el("p", { class: "hilfe", text: "STOP: zurück zu den Retro-Spielen" }));
  return { taste: (t) => t.startsWith("Arrow") || t === "Enter" || t === " ", schliesse() {} };
}

/** 9.1.2: „Meine Abzeichen“ (RetroAchievements) als Seite über der Startseite. ↑ ↓ blättern. */
export function oeffneAbzeichen(box) {
  box.classList.add("retro-rekorde-seite", "retro-abzeichen-seite");
  const inhalt = el("div", { class: "overlay-inhalt" }, el("p", { class: "leise", text: "Einen Moment …" }));
  const leer = (a, b) => el("div", { class: "rr-leer" }, bild("🏅", "icon rr-leer-bild"), el("p", { text: a }), el("p", { class: "leise", text: b }));
  box.append(el("div", { class: "overlay-kopf" }, el("h2", {}, ...mitBild("🏅 Meine Abzeichen", "icon kopf-icon"))),
    inhalt, el("p", { class: "hilfe", text: "↑ ↓ blättern · STOP: zurück zu den Retro-Spielen" }));
  hole("/api/retro/abzeichen").then((d) => {
    if (!d.liste_da) { inhalt.replaceChildren(leer("Abzeichen sind an!", "Du siehst sie beim Spielen. Für die Sammlung hier fehlt noch ein Schlüssel – frag deine Eltern.")); return; }
    if (!d.abzeichen.length) { inhalt.replaceChildren(leer("Noch keine Abzeichen.", "Spiel ein Retro-Spiel. Viele geben dir Abzeichen, wenn du etwas Besonderes schaffst!")); return; }
    inhalt.replaceChildren(el("div", { class: "ra-spiele" }, ...d.spiele.slice(0, 6).map((s) => el("div", { class: "ra-spiel" }, el("b", { text: s.name }),
      el("span", { class: "rr-balken" }, el("i", { style: `width:${Math.max(3, Math.round(s.hat / Math.max(1, s.von) * 100))}%` })), el("span", { text: `${s.hat} von ${s.von}` })))),
      el("div", { class: "ra-raster" }, ...d.abzeichen.map((a) => el("div", { class: "ra-karte" },
        a.bild ? el("img", { src: `/api/retro/abzeichen-bild?id=${a.bild}`, alt: "", loading: "lazy", decoding: "async" }) : el("span", { class: "ra-ohne" }, bild("🏅")),
        el("div", {}, el("b", { text: a.titel }), el("p", { text: a.text }), el("small", { text: `${a.spiel} · ${a.datum.slice(8, 10)}.${a.datum.slice(5, 7)}.` }))))));
  }).catch((f) => inhalt.replaceChildren(leer("Das hat nicht geklappt.", f.message)));
  return { taste: (t) => {
    if (t === "ArrowDown" || t === "ArrowUp") inhalt.scrollBy({ top: (t === "ArrowDown" ? 1 : -1) * inhalt.clientHeight * 0.6 });
    return t.startsWith("Arrow") || t === "Enter" || t === " ";
  }, schliesse() {} };
}
