/* FernsehFranzi 4.0 - Startseite selbst gestalten: Lieblinge (⭐ kommen ganz vorne in „Start“) und Design.
 * 5.0: Design statt Hintergrund - dunkle und helle Farbwelten; welche es gibt, legen die Eltern fest (Abend-Automatik).
 * 6.0: Startseite „Zuhause + Ordner“ - höchstens 6 Lieblinge stehen ganz oben auf „Zuhause“; die Ansichten von 5.0 gibt es
 *      nicht mehr (die Einstellung bleibt gespeichert, wird aber nicht mehr gebraucht).
 * 8.0.312: dritte Zeile „Meine Fernbedienung“ (eigene Tastenbelegung, fernbedienung.js).
 * 8.0.315: vierte Zeile „Meine Belohnung“ - wohin verdiente Zeit geht (Bildschirm, Internet, Filme, Spiele; ← →).
 * 8.0.317: „Meine Ansicht bauen“ (ansicht-bauen.js), solange die Eltern „Meine eigene“ erlauben.
 * ↑ ↓ wählen · OK ⭐ an/aus · ← → Farbe (oberste Zeile) · STOP fertig */
import { el, franzi } from "../gemeinsam.js";
import { kopf, ton } from "./kern.js";
import { zeichentablettSeite } from "./zeichentablett.js";
import { fernbedienungSeite } from "./fernbedienung.js";
import { ansichtBauen, EIGEN_FARBEN, EIGEN_VORGABE } from "./ansicht-bauen.js";

/* Vorgabe, falls der Server (noch) keine Liste schickt */
export const THEMEN = [["huegel", "🌄 Hügel"], ["ostsee", "🌊 Ostsee"], ["wald", "🌲 Wald"], ["rockband", "🎸 Rockband"], ["cyber", "💠 Cyber"], ["werkstatt", "🔧 Werkstatt"]];   /* 8.0.41: nur noch Themes */

/* 5.0: Design auf der Startseite zeigen (data-thema + Klasse „hell“) */
/* 8.0.31: die alten Welten-Animationen (Flammen, Blasen, Sterne) sind entfernt - Themes sind ruhige, gezeichnete Bilder.
   Franzi zieht sich passend an (gemeinsam.js WELT_FRANZI). */
/* v9: „Klar“ ist tagsüber hell und abends dunkel, oder fest (eigen.licht). abendAb kommt aus den Farben der Eltern. */
export function lichtStellen(eigen, abendAb) {
  const d = new Date(), hm = `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`, wahl = eigen?.licht || "auto";
  document.body.dataset.licht = wahl === "hell" || (wahl === "auto" && hm >= "06:30" && hm < (abendAb || "19:00")) ? "tag" : "nacht";
}
const LICHT = [["auto", "nach Tageszeit"], ["hell", "immer hell"], ["dunkel", "immer dunkel"]];
/* Oberflächen, die nur im Profil stehen (P1); wählbar, wenn die Eltern sie dem Profil erlauben */
const PROFIL_ANSICHTEN = { klar: "◻️ Klar", "franzis-welt": "🐾 Franzis Welt" };
/* 8.0.317: Ansichten mit Seitenspalte (studio.js) */
const MIT_SPALTE = ["studio", "kino", "buehne"];
export function designZeigen(thema, hell, ansicht, eigen) {
  document.body.dataset.thema = thema || "huegel";
  document.body.classList.toggle("hell", Boolean(hell));
  if (ansicht) {
    const b = document.body, e = { ...EIGEN_VORGABE, ...eigen }, selbst = ansicht === "eigen";
    b.dataset.ansicht = ansicht;
    for (const [k, wert] of Object.entries({ groesse: e.groesse, form: e.form, szene: e.szene, infos: e.infos.join(" ") })) {
      if (selbst) b.dataset[k] = wert; else delete b.dataset[k];
    }
    if (selbst) b.style.setProperty("--eigen", EIGEN_FARBEN[e.farbe] || EIGEN_FARBEN.gold); else b.style.removeProperty("--eigen");
    const spalte = selbst ? (e.spalte === "aus" ? "" : e.spalte) : MIT_SPALTE.includes(ansicht) ? "links" : "";
    if (spalte) b.dataset.spalte = spalte; else delete b.dataset.spalte;
  }
  const kopfBox = document.getElementById("franzi-kopf");                       /* Theme-Ausstattung an/aus, nur beim Wechsel */
  if (kopfBox && kopfBox.dataset.thema !== document.body.dataset.thema) { kopfBox.dataset.thema = document.body.dataset.thema; delete kopfBox.dataset.stand; kopfBox.replaceChildren(franzi("froh")); }
}
const ANSICHTEN = [{ id: "konsole", name: "🎮 Konsole" }];

export default {
  symbol: "🌈",   /* 8.0.219: 🎨 trug schon Malen */
  oeffne(box, api) {
    const HILFE = "↑ ↓ wählen · OK ⭐ an/aus · ← → Theme · STOP fertig";
    const { inhalt, hilfe } = kopf(box, "🎨 Meine Startseite", HILFE);
    const z = { apps: [], st: { lieblinge: [], thema: "huegel", ansicht: "konsole" }, wahl: 0, oben: 0,
                designs: THEMEN.map(([id, name]) => ({ id, name, hell: false })), ansichten: ANSICHTEN, abend: null };
    /* Zeilen vor den Lieblingen: Theme, Ansicht (8.0.290), Meine Ansicht bauen (8.0.317), Fernbedienung (8.0.312) */
    const oben = () => ["thema", "ansicht", ...(z.st.ansicht === "klar" ? ["licht"] : []), ...(z.ansichten.some((x) => x.id === "eigen") ? ["bauen"] : []), "fernbedienung", "tablett"];
    let fb = null;             /* offene Unterseite (Fernbedienung oder Ansicht bauen): {taste, schliesse} */
    const LIEBLINGE_MAX = 6;
    /* v9: Darf das Profil seine Oberfläche selbst wählen, steht sie dort; der Server der Startseite kennt „Klar“ und „Franzis Welt“ nicht */
    const speichern = () => api.sende("/api/startseite", { lieblinge: z.st.lieblinge, thema: z.st.thema, ansicht: PROFIL_ANSICHTEN[z.st.ansicht] ? z.serverAnsicht : z.st.ansicht, ...(z.gebaut ? { eigen: z.eigen } : {}) })
      .catch((f) => api.hinweis(f.message));
    const design = () => z.designs.find((d) => d.id === z.st.thema) || z.designs[0];
    const ansicht = () => z.ansichten.find((d) => d.id === z.st.ansicht) || z.ansichten[0];
    function zeige() {
      const TEXT = {
        thema: () => ["Theme", "◀ " + design().name + " ▶"],
        ansicht: () => ["Ansicht", z.ansichten.length > 1 ? "◀ " + ansicht().name + " ▶" : ansicht().name],
        licht: () => ["Helligkeit", `◀ ${LICHT.find(([l]) => l === (z.eigen?.licht || "auto"))[1]} ▶`],
        bauen: () => ["✨ Meine Ansicht bauen", "OK ▶"],
        fernbedienung: () => ["🎮 Meine Fernbedienung", "OK ▶"],
        tablett: () => ["🖊️ Mein Zeichentablett", "OK ▶"],
      };
      const OBEN = oben().length;
      const zeilen = oben().map((id, i) => { const [links, rechts] = TEXT[id]();
        return el("div", { class: "gestalten-zeile thema" + (z.wahl === i ? " gewaehlt" : ""), "data-id": id }, el("span", { text: links }), el("b", { text: rechts })); });
      z.apps.forEach((a, i) => {
        const fav = z.st.lieblinge.includes(a.id);
        zeilen.push(el("div", { class: "gestalten-zeile" + (z.wahl === i + OBEN ? " gewaehlt" : "") + (fav ? " fav" : "") },
          el("span", { text: a.name }), el("b", { text: fav ? "⭐" : "○" })));
      });
      const sichtbar = 8;
      if (z.wahl < z.oben) z.oben = z.wahl;
      if (z.wahl >= z.oben + sichtbar) z.oben = z.wahl - sichtbar + 1;
      /* 6.0: kleine Vorschau in der gewählten Farbe (die Startseite selbst liegt unter dieser Seite) */
      const d = design(), zeigt = sichtbare(d);
      const zeigtD = z.designs.find((x) => x.id === zeigt) || d;
      const abendText = d.hell && z.abend
        ? (z.istAbend ? `Jetzt am Abend zeigt die Startseite ${name(zeigt)} – morgen früh wieder ${d.name.replace(/^\S+\s/, "")}.`
                      : `Ab ${z.abend} Uhr wird daraus ${name(d.abends)}.`) : "";
      const vorschau = el("div", { class: "farb-vorschau" + (zeigtD.hell ? " hell" : ""), "data-thema": zeigt },
        el("div", { class: "fv-titel", text: "Startseite" }),
        el("div", { class: "fv-kacheln" }, ...["#1d7a5e", "#8a3b8a", "#a8791c", "#2a6b9e", "#b06520", "#2f5fa8"].map((f, i) =>
          el("div", { class: "fv-kachel" + (i === 0 ? " an" : ""),
                      style: `background: linear-gradient(130deg, ${zeigtD.hell ? `color-mix(in srgb, ${f} 45%, #fff)` : "var(--kachel-anfang)"}, ${f})` }))),
        abendText ? el("div", { class: "fv-text", text: abendText }) : null);
      inhalt.replaceChildren(el("div", { class: "gestalten-oben" }, el("div", { class: "gestalten" },
        el("p", { class: "leise", text: `Deine ⭐ Lieblinge stehen ganz oben auf „Zuhause“ (höchstens ${LIEBLINGE_MAX}, ${z.st.lieblinge.length} ausgesucht).` }),
        ...zeilen.slice(z.oben, z.oben + sichtbar)), vorschau));
    }
    const name = (id) => (z.designs.find((x) => x.id === id)?.name || id).replace(/^\S+\s/, "");
    /* abends wird eine helle Farbe zu ihrer dunklen Schwester */
    const sichtbare = (d) => (z.istAbend && d.hell ? d.abends : d.id);
    function profilWahl() {
      if (!z.serverAnsicht) return;
      const alle = [...z.ansichten, ...Object.entries(PROFIL_ANSICHTEN).map(([id, n]) => ({ id, name: n }))];
      z.ansichten = z.profilWahl.map((id) => alle.find((a) => a.id === id)).filter(Boolean);
      if (!z.ansichten.some((a) => a.id === z.st.ansicht)) z.ansichten.unshift(alle.find((a) => a.id === z.st.ansicht) || ANSICHTEN[0]);
    }
    api.hole("/api/profile").then((p) => { if (p.wahl?.oberflaechen?.length) { z.profilWahl = p.wahl.oberflaechen; profilWahl(); if (!fb) zeige(); } }).catch(() => { /* ohne Profile */ });
    Promise.all([api.hole("/api/apps"), api.hole("/api/startseite")]).then(([a, st]) => {
      z.apps = a.apps.filter((x) => !["spiel-gestalten"].includes(x.id) && !x.im_studio);   /* 8.1: Studio-Teile nur über das Studio */
      z.st = { lieblinge: (st.lieblinge || []).slice(0, LIEBLINGE_MAX), thema: st.design?.gewaehlt || st.thema || "huegel", ansicht: st.design?.ansicht || st.ansicht || "konsole" };
      if (st.design?.designs?.length) z.designs = st.design.designs;
      if (st.design?.ansichten?.length) z.ansichten = st.design.ansichten;
      z.abend = st.design?.abend_ab || null;
      z.istAbend = Boolean(st.design?.abend);
      if (!z.designs.some((d) => d.id === z.st.thema)) z.st.thema = z.designs[0].id;
      z.eigen = st.design?.eigen || null;
      z.serverAnsicht = z.st.ansicht;
      const jetzt = document.body.dataset.ansicht;
      if (PROFIL_ANSICHTEN[jetzt]) { z.st.ansicht = jetzt; z.ansichten = [...z.ansichten, { id: jetzt, name: PROFIL_ANSICHTEN[jetzt] }]; }
      if (z.profilWahl) profilWahl();
      if (!fb) zeige();
    }).catch((f) => inhalt.replaceChildren(el("div", { class: "meldung-fehler", text: f.message })));
    return {
      taste(t) {
        if (fb) return fb.taste(t);
        const reihe = oben(), OBEN = reihe.length, id = reihe[z.wahl], n = z.apps.length + OBEN;
        if (t === "ArrowUp") { z.wahl = Math.max(0, z.wahl - 1); zeige(); ton("bewegen"); return true; }
        if (t === "ArrowDown") { z.wahl = Math.min(n - 1, z.wahl + 1); zeige(); ton("bewegen"); return true; }
        if (id === "thema" && (t === "ArrowLeft" || t === "ArrowRight")) {
          const i = z.designs.findIndex((d) => d.id === z.st.thema);
          z.st.thema = z.designs[(i + (t === "ArrowLeft" ? -1 : 1) + z.designs.length) % z.designs.length].id;
          { const zeigt = sichtbare(design()); designZeigen(zeigt, Boolean(z.designs.find((x) => x.id === zeigt)?.hell)); }
          zeige(); speichern(); ton("ok");
          return true;
        }
        if (id === "ansicht" && (t === "ArrowLeft" || t === "ArrowRight" || t === "Enter" || t === " ")) {   /* 8.0.290: Ansicht */
          if (z.ansichten.length < 2) { ton("bewegen"); return true; }
          const i = z.ansichten.findIndex((d) => d.id === ansicht().id);
          z.st.ansicht = z.ansichten[(i + (t === "ArrowLeft" ? -1 : 1) + z.ansichten.length) % z.ansichten.length].id;
          { const zeigt = sichtbare(design()); designZeigen(zeigt, Boolean(z.designs.find((x) => x.id === zeigt)?.hell), z.st.ansicht, z.eigen); }
          if (z.profilWahl) api.sende("/api/profil/anzeige", { oberflaeche: z.st.ansicht }).catch((f) => api.hinweis(f.message));
          if (!PROFIL_ANSICHTEN[z.st.ansicht]) z.serverAnsicht = z.st.ansicht;
          zeige(); if (!z.profilWahl) speichern(); ton("ok");
          return true;
        }
        if (id === "licht" && (t === "ArrowLeft" || t === "ArrowRight" || t === "Enter" || t === " ")) {
          const i = LICHT.findIndex(([l]) => l === (z.eigen?.licht || "auto"));
          z.eigen = { ...z.eigen, licht: LICHT[(i + (t === "ArrowLeft" ? -1 : 1) + LICHT.length) % LICHT.length][0] };
          z.gebaut = true;
          lichtStellen(z.eigen, z.abend);
          zeige(); speichern(); ton("ok");
          return true;
        }
        if ((t === "Enter" || t === " ") && id === "bauen") {                        /* 8.0.317 */
          const zeigt = sichtbare(design()), hell = Boolean(z.designs.find((x) => x.id === zeigt)?.hell);
          fb = ansichtBauen(inhalt, { eigen: z.eigen, thema: zeigt,
            aendern: (e) => { z.eigen = e; z.gebaut = true; z.st.ansicht = "eigen"; designZeigen(zeigt, hell, "eigen", e); },
            speichern, fertig: () => { fb = null; zeige(); } });
          ton("ok");
          return true;
        }
        if ((t === "Enter" || t === " ") && id === "tablett") {                      /* 9.0.4 */
          hilfe.textContent = "↑ ↓ wählen · ← → ändern · mit dem Stift aufs Blatt malen · STOP zurück";
          fb = zeichentablettSeite(inhalt, api, () => { fb?.schliesse(); fb = null; hilfe.textContent = HILFE; zeige(); });
          ton("ok");
          return true;
        }
        if ((t === "Enter" || t === " ") && id === "fernbedienung") {                /* 8.0.312 */
          fb = fernbedienungSeite(inhalt, api, () => { fb?.schliesse(); fb = null; zeige(); });
          ton("ok");
          return true;
        }
        if ((t === "Enter" || t === " ") && z.wahl >= OBEN) {
          const app = z.apps[z.wahl - OBEN].id;
          if (z.st.lieblinge.includes(app)) z.st.lieblinge = z.st.lieblinge.filter((x) => x !== app);
          else if (z.st.lieblinge.length < LIEBLINGE_MAX) z.st.lieblinge = [...z.st.lieblinge, app];
          else { api.hinweis(`Höchstens ${LIEBLINGE_MAX} Lieblinge – nimm erst einen weg.`); ton("fehler"); return true; }
          zeige(); speichern(); ton("ok");
          return true;
        }
        return t !== "Escape" && t !== "Backspace";
      },
      schliesse() { fb?.schliesse(); },
    };
  },
};
