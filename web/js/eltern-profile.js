/* FernsehFranzi 9 (P13) – Eltern-Seite: Wer schaut fern? Name, Schutzstufe, Oberfläche und Franzi je Person, dazu Wechsel und PIN.
 *
 * Mit nur einem Kind steht hier genau eine Karte ohne das Wort „Profil“ und ohne alles, was erst ab der zweiten Person zählt.
 * Schnittstelle: P1-PROFILE.md, Kapitel 7. Alle Regeln (Kindergerät, strengste Stufe, PIN) prüft der Server. */
import { hole, sende, el } from "./gemeinsam.js";
import { karte, hilfe, zeile, schalter, segment, auswahl, knopf, eingabe, speichere, zeige, fehlerText } from "./eltern-helfer.js";

const STUFE_TEXT = {
  klein: "Bis etwa 6 Jahre: kein Internet, keine eigenen Nachrichten, nichts löschen.",
  kind: "Etwa 7 bis 12 Jahre: alles, was ihr freigebt, mit euren Zeiten.",
  jugend: "Ab etwa 13 Jahren: wie „Kind“, dazu mehr Eigenes, z. B. Musik aufs Handy holen.",
  erwachsen: "Ohne Zeitgrenze. Der Wechsel hierher braucht immer die Eltern-PIN.",
};
const OBERFLAECHE = { konsole: "Konsole", studio: "Studio", kino: "Kino", buehne: "Bühne", eigen: "Meine eigene", klar: "Klar (schlicht)", "franzis-welt": "Franzis Welt" };
const FRANZI = { begleiterin: "Begleiterin", hintergrund: "Im Hintergrund", aus: "Aus" };
const FRANZI_TEXT = { begleiterin: "Franzi spricht, hilft und erinnert.", hintergrund: "Franzi ist da, hält sich aber zurück.",
                      aus: "Ohne Franzi. Nachrichten und Erinnerungen kommen als schlichte Karte." };

/* Auswahl mit einem Satz darunter, der zur Wahl passt */
function wahlMitText(titel, optionen, wert, texte, bei) {
  const satz = el("small", { class: "ew-satz", text: texte[wert] || "" });
  return el("div", { class: "ew-feld" }, el("span", { class: "ew-titel", text: titel }),
    segment(optionen, wert, (w) => { satz.textContent = texte[w] || ""; bei(w); }), satz);
}

export function karteProfile({ geaendert, nameSetzen, geheZu }) {
  const box = el("div", { class: "ew" }, karte("", hilfe("Lädt …")));
  let v = null, neu = null, offen = "";
  const mehrere = () => v.profile.length > 1;
  const stufen = (p) => {
    const s = v.stufen.map((x) => [x.id, x.name]);
    return p?.stufe === "erwachsen" && !s.some(([id]) => id === "erwachsen") ? [...s, ["erwachsen", "Erwachsen"]] : s;
  };
  const oberflaechen = () => v.oberflaechen.map((o) => [o, OBERFLAECHE[o] || o]);

  async function laden() {
    try { v = await hole("/api/eltern/profile"); zeichne(); }
    catch (e) { box.replaceChildren(karte("", el("p", { class: "eh-hinweis-warn", text: fehlerText(e) }), knopf("Noch einmal versuchen", laden, "leise", ""))); }
  }
  /* Ein Feld ändern. Lehnt der Server ab, steht danach wieder der alte Wert da. */
  const setze = async (pid, felder, still = false) => {
    try { await sende("/api/eltern/profil-aendern", { id: pid, ...felder }); if (!still) zeige("Gespeichert ✔"); }
    catch (e) { zeige(fehlerText(e), true); }
    await laden();
    await geaendert();
  };

  function person(p) {
    const name = p.stamm && p.name === "Kind" ? "" : p.name, aktiv = p.id === v.aktiv;
    const marken = mehrere() ? el("div", { class: "ew-marken" },
      aktiv && !v.auswahl_noetig ? el("span", { class: "ew-marke an", text: "schaut gerade" }) : null,
      p.id === v.strengstes ? el("span", { class: "ew-marke", text: "gilt nach einer Pause" }) : null,
      p.gesperrt ? el("span", { class: "ew-marke warn", text: "gesperrt: nur Kinderprofile erlaubt" }) : null) : null;
    const nameFeld = eingabe(name, (w, i) => {
      if (!w.trim() && !aktiv) return;
      speichere("profil-name:" + p.id, async () => {
        if (w.trim()) await sende("/api/eltern/profil-aendern", { id: p.id, name: w.trim() }); else await nameSetzen("");
        p.name = w.trim() || "Kind";
        await geaendert(true);
      }, { feld: i });
    }, { type: "text", maxlength: 30, class: "eh-breit", placeholder: "Name", "aria-label": "Name" });
    const dieser = p.name === "Kind" ? "euer Kind" : p.name;
    const darf = (art, liste, namen) => liste.map((x) => zeile(namen[x] || x, schalter(p.wahl[art].includes(x), (an) => {
      p.wahl[art] = an ? [...p.wahl[art], x] : p.wahl[art].filter((y) => y !== x);
      setze(p.id, { wahl: p.wahl });
    })));
    const selbst = el("details", { class: "eh-mehr", "data-auf": p.id }, el("summary", { text: `Was ${dieser} am Fernseher selbst umstellen darf` }),
      el("h4", { text: "Oberfläche" }), ...darf("oberflaechen", v.oberflaechen, OBERFLAECHE),
      el("h4", { text: "Franzi" }), ...darf("franzi", v.franzi, FRANZI));
    selbst.open = offen === p.id;
    selbst.addEventListener("toggle", () => { if (selbst.isConnected) offen = selbst.open ? p.id : offen === p.id ? "" : offen; });
    const k = karte("",
      el("div", { class: "ew-kopf" }, el("span", { class: "ew-bild", "aria-hidden": "true", text: (p.name || "?").slice(0, 1).toUpperCase() }),
        el("div", {}, el("h2", { text: p.name === "Kind" ? "Euer Kind" : p.name }), marken)),
      p.hinweis || p.defekt ? el("p", { class: "eh-hinweis-warn", text: p.hinweis || "Die Daten dieser Person lassen sich nicht laden. Bitte eine Sicherung einspielen." }) : null,
      el("label", { class: "ew-feld" }, el("span", { class: "ew-titel", text: "Name" }), nameFeld),
      wahlMitText("Schutzstufe", stufen(p), p.stufe, STUFE_TEXT, (w) => setze(p.id, { stufe: w })),
      el("label", { class: "ew-feld" }, el("span", { class: "ew-titel", text: "Oberfläche am Fernseher" }),
        auswahl(oberflaechen(), p.oberflaeche, (w) => setze(p.id, { oberflaeche: w }))),
      wahlMitText("Franzi", v.franzi.map((f) => [f, FRANZI[f] || f]), p.franzi, FRANZI_TEXT, (w) => setze(p.id, { franzi: w })),
      mehrere() && p.stufe !== "erwachsen" ? zeile("Darf ohne PIN hierher wechseln", schalter(p.ohne_pin, (an) => setze(p.id, { ohne_pin: an }))) : null,
      selbst,
      mehrere() ? el("div", { class: "eh-reihe" },
        aktiv && !v.auswahl_noetig ? knopf("Zeit und Apps einstellen ›", () => { geheZu("regeln", "zeit"); return Promise.resolve(); }, "", "")
          : p.gesperrt ? null : knopf("Zu dieser Person wechseln", async () => {
            if (!confirm(`Am Fernseher zu ${p.name} wechseln?\n\nWas dort gerade läuft, wird beendet. Danach stellt ihr hier Zeit, Apps und alles andere für ${p.name} ein.`)) return;
            await sende("/api/eltern/profil-wechseln", { id: p.id });
            zeige("Gewechselt ✔"); await laden(); await geaendert();
          }, "", ""),
        p.stamm || aktiv ? null : knopf("Entfernen", async () => {
          if (!confirm(`${p.name} entfernen?\n\nDie Daten werden nicht gelöscht, sondern auf dem Fernseher bei den Sicherungen aufgehoben.`)) return;
          await sende("/api/eltern/profil-loeschen", { id: p.id });
          zeige("Entfernt ✔"); await laden(); await geaendert();
        }, "gefahr leise", "")) : null);
    k.dataset.person = p.id;
    k.classList.add("ew-person");
    return k;
  }

  function anlegen() {
    if (!neu) return karte(mehrere() ? "Weitere Person" : "Schaut noch jemand fern?",
      mehrere() ? null : el("p", { class: "eh-hilfe", text: "Geschwister oder ihr selbst: Jede Person bekommt eigene Zeiten, Apps, Diamanten und Spielstände. Solange nur ein Kind schaut, braucht ihr das nicht." }),
      el("div", { class: "eh-reihe" }, knopf("+ Person hinzufügen", () => { neu = { name: "", stufe: v.stufen[0].id, oberflaeche: "studio", franzi: "begleiterin", ohne_pin: false }; zeichne();
        box.querySelector(".ew-neu input")?.focus(); return Promise.resolve(); }, "haupt", "")));
    const pinZeile = () => (neu.stufe === "erwachsen" ? null
      : zeile("Darf ohne PIN hierher wechseln", schalter(neu.ohne_pin, (an) => { neu.ohne_pin = an; })));
    const pinBox = el("div", {}, pinZeile());
    const k = karte("Neue Person",
      el("label", { class: "ew-feld" }, el("span", { class: "ew-titel", text: "Name" }), eingabe(neu.name, (w) => { neu.name = w; }, { type: "text", maxlength: 30, class: "eh-breit", placeholder: "z. B. Tom" })),
      wahlMitText("Schutzstufe", stufen(), neu.stufe, STUFE_TEXT, (w) => { neu.stufe = w; pinBox.replaceChildren(...[pinZeile()].filter(Boolean)); }),
      v.kindergeraet ? el("p", { class: "eh-hilfe", text: "Für Erwachsene zuerst unten „Nur Kinderprofile“ ausschalten." }) : null,
      el("label", { class: "ew-feld" }, el("span", { class: "ew-titel", text: "Oberfläche am Fernseher" }), auswahl(oberflaechen(), neu.oberflaeche, (w) => { neu.oberflaeche = w; })),
      wahlMitText("Franzi", v.franzi.map((f) => [f, FRANZI[f] || f]), neu.franzi, FRANZI_TEXT, (w) => { neu.franzi = w; }),
      pinBox,
      el("p", { class: "eh-hilfe", text: "Zum Start sind alle Apps aus und die Zeiten streng. Danach wechselt ihr zu dieser Person und gebt frei, was passt." }),
      el("div", { class: "eh-reihe" }, knopf("Anlegen", async () => {
        const { ohne_pin, ...felder } = neu;
        const { id } = await sende("/api/eltern/profil-anlegen", felder);
        neu = null;
        if (ohne_pin && felder.stufe !== "erwachsen") await sende("/api/eltern/profil-aendern", { id, ohne_pin: true });
        await laden(); await geaendert();
      }, "haupt", "Angelegt ✔"), knopf("Abbrechen", () => { neu = null; zeichne(); return Promise.resolve(); }, "leise", "")));
    k.classList.add("ew-neu", "eh-editor-offen");
    return k;
  }

  const geraet = async (felder) => {
    try { await sende("/api/eltern/profil-geraet", felder); zeige("Gespeichert ✔"); } catch (e) { zeige(fehlerText(e), true); }
    await laden(); await geaendert();
  };
  const fuerAlle = () => (!mehrere() && !neu ? null : karte("Für alle Personen",
    zeile("Nur Kinderprofile", schalter(v.kindergeraet, (an, c) => {
      if (!an && !confirm("Auch Erwachsene erlauben?\n\nDann lassen sich Personen ohne Zeitgrenze anlegen. Der Wechsel dorthin braucht immer die Eltern-PIN.")) { c.checked = true; return; }
      geraet({ kindergeraet: an });
    })),
    el("p", { class: "eh-hilfe", text: v.kindergeraet ? "An: Personen mit der Stufe „Erwachsen“ gibt es auf diesem Fernseher nicht." : "Aus: Erwachsene sind erlaubt, immer mit PIN." }),
    mehrere() ? zeile("Nach einer Pause fragen, wer schaut", auswahl(v.leerlauf_wahl.map((m) => [m, `nach ${m} Minuten`]), v.leerlauf_min, (m) => geraet({ leerlauf_min: +m }))) : null,
    mehrere() ? el("p", { class: "eh-hilfe", text: "Bis jemand gewählt hat, gilt die strengste Stufe und nichts startet." }) : null));

  function zeichne() {
    if (!v) return;
    box.replaceChildren(...[
      v.umstieg_offen ? karte("", el("p", { class: "eh-hinweis-warn", text: "Der Fernseher kann gerade nichts speichern (Speicher voll?). Änderungen gehen erst danach." })) : null,
      ...v.profile.map(person), v.profile.length < 8 ? anlegen() : null, fuerAlle()].filter(Boolean));
  }
  laden();
  return box;
}
