/* FernsehFranzi 9 (P18) - Postfach für die Stufe „klein“: große Karten, Vorlesen, fertige Antworten. Ohne Schreiben. */
import { el, bild, mitBild, protokoll } from "./gemeinsam.js";
import { waehlbar, seitenFokus, hilfe, zeichen } from "./bausteine.js";
import { ton } from "./spiele/kern.js";
import { artName, auswahl, leseStopp, vorlesen, wann, zKnopf } from "./postfach-teile.js";
import { gross } from "./postfach-beigaben.js";

export function klein(box, { api, daten, holeFaden, stimme }) {
  let d = daten, f = null, nr = 0, dialog = null, laeuft = false;
  const kopf = el("h1", { text: "Post für dich" }), inhalt = el("div", { class: "pfk-inhalt" }), fuss = el("div", { class: "pf-hilfe" });
  const seite = el("div", { class: "pf-seite pfk" }, el("div", { class: "pf-kopf" }, kopf), inhalt, fuss);
  box.replaceChildren(seite);
  const fokus = seitenFokus(inhalt, { ton });
  const dialogZu = () => { const alt = dialog; dialog = null; alt?.schliesse(); };
  const fehler = (e) => { api.hinweis(e.message, 5000); ton("fehler"); };

  function uebersicht(id = "") {
    f = null;
    const da = d.faeden.filter((x) => !x.gesperrt).slice(0, 12);
    kopf.textContent = "Post für dich";
    fuss.replaceChildren(da.length ? hilfe(["Pfeile", "wählen"], ["OK", "öffnen"], ["STOP", "zurück"]) : hilfe(["STOP", "zurück"]));
    if (!da.length) { inhalt.replaceChildren(el("div", { class: "pf-leer" }, zeichen("post"), el("b", { text: "Gerade ist keine Post da." }))); return; }
    inhalt.replaceChildren(el("div", { class: "pfk-karten", "data-rollt": "" }, ...da.map((x) => waehlbar(el("div", { class: "b-karte pfk-karte" + (x.ungelesen ? " neu" : ""), "data-id": x.id },
      el("div", { class: "pfk-bild" }, bild(x.symbol || "💌")), el("b", { text: x.name }), artName(x.art), x.ungelesen ? el("i", { class: "pf-neu-zahl", text: "neu" }) : null), () => oeffnen(x.id)))));
    fokus.waehle(inhalt.querySelector(id ? `[data-id="${CSS.escape(id)}"]` : "[data-f]") || inhalt.querySelector("[data-f]"));
  }
  async function oeffnen(id) {
    ton("ok");
    try { f = await holeFaden(id); } catch (e) { return fehler(e); }
    nr = f.nachrichten.length - 1;
    karte();
    if (f.ungelesen) api.sende("/api/postfach/gelesen", { id }).catch(protokoll("/api/postfach/gelesen"));
  }
  const laut = () => { const n = f.nachrichten[nr]; vorlesen(`${n.richtung === "raus" ? "Du hast geschrieben" : f.name + " schreibt"}: ${n.text}${f.art === "umfrage" && f.offen ? " " + f.antworten.join(" oder ") + "?" : ""}`); };
  function karte() {
    const n = f.nachrichten[nr], m = n.medium?.datei ? { art: n.medium.art, quelle: "/medien/" + n.medium.datei } : n.bilder?.[0] ? { art: "foto", quelle: "/api/post/bild?datei=" + encodeURIComponent(n.bilder[0]) } : null;
    kopf.textContent = n.richtung === "raus" ? "Von dir" : f.name;
    const knoepfe = [];
    if (f.art === "umfrage" && f.offen) knoepfe.push(...f.antworten.map((a, i) => zKnopf("", a, () => antworteUmfrage(i))));
    if (stimme && n.text) knoepfe.push(zKnopf("laut", "Vorlesen", laut));
    if (m) knoepfe.push(zKnopf(m.art === "foto" ? "bild" : "laut", m.art === "foto" ? "Bild" : "Abspielen", () => { leseStopp(); dialog = gross(seite, dialogZu, m, { api }); }));
    if (f.art === "familie" && f.darf_antworten) knoepfe.push(zKnopf("haken", "Antworten", antworten, "pf-haupt"));
    if (nr > 0) knoepfe.push(zKnopf("", "Davor", () => blaettern(-1)));
    if (nr < f.nachrichten.length - 1) knoepfe.push(zKnopf("", "Danach", () => blaettern(1)));
    inhalt.replaceChildren(el("div", { class: "b-karte pfk-gross b-rein" }, el("div", { class: "pfk-bild" }, m?.art === "foto" ? el("img", { src: m.quelle, alt: "" }) : n.medium?.art === "sticker" ? el("img", { src: `/icons/${n.medium.code}.png`, alt: "" }) : bild(f.symbol || "💌")),
      el("div", { class: "pfk-text" }, el("time", { text: wann(n.zeit, true) }), el("p", { text: n.text || "Ein Bild für dich" }), f.antwort ? el("p", { class: "pf-klein", text: `Deine Antwort: ${f.antwort}` }) : null)), el("div", { class: "pf-knoepfe" }, ...knoepfe));
    fuss.replaceChildren(hilfe(["← →", "wählen"], ["OK", "drücken"], ["STOP", "zurück"]));
    if (knoepfe.length) fokus.waehle(knoepfe[0]);
    leseStopp();
    if (stimme && n.richtung === "rein" && n.text) laut();
  }
  const blaettern = (d_) => { nr += d_; ton("bewegen"); karte(); };
  const einmal = async (tun) => { if (laeuft) return; laeuft = true; try { await tun(); } catch (e) { fehler(e); } finally { laeuft = false; } };
  const antworteUmfrage = (wahl) => einmal(async () => { const a = await api.sende("/api/umfrage", { nr: f.nr, wahl }); ton("sieg"); api.hinweis(`Danke! Deine Antwort: ${a.antwort}`, 4000); f = await holeFaden(f.id); karte(); });
  function antworten() {
    leseStopp(); ton("ok");
    dialog = auswahl(seite, dialogZu, "Was möchtest du sagen?", d.fertig.map((text) => ({ text, ok: () => einmal(async () => {
      const a = await api.sende("/api/postfach/antwort", { text, faden: f.id.slice(4) });
      dialogZu(); ton("sieg"); api.hinweis(a.meldung, 4000);
      f = await holeFaden(f.id); nr = f.nachrichten.length - 1; karte();
    }) })), { klasse: "pfk-antworten" });
    dialog.karte.querySelectorAll(".pf-wahl b").forEach((b) => b.replaceChildren(...mitBild(b.textContent, "icon")));
  }
  uebersicht();
  return {
    taste(t) {
      if (dialog) return dialog.taste(t);
      if (t === "Escape" || t === "Backspace") { if (!f) return false; leseStopp(); ton("bewegen"); const id = f.id; api.hole("/api/postfach").then((neu) => { d = neu; }).catch(protokoll("/api/postfach")).then(() => seite.isConnected && uebersicht(id)); return true; }
      if (t === "0") return false;
      fokus.taste(t);
      return true;
    },
    auffrischen() { if (f || dialog) return; api.hole("/api/postfach").then((neu) => { if (JSON.stringify(neu) !== JSON.stringify(d) && !f && seite.isConnected) { const id = fokus.jetzt()?.dataset.id; d = neu; uebersicht(id); } }).catch(protokoll("/api/postfach")); },
    schliesse() { leseStopp(); dialogZu(); },
  };
}
