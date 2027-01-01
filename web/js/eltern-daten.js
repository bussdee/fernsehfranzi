/* FernsehFranzi 9 (P15) - Eltern-Seite: „Eure Daten“ (was liegt wo, was verlässt das Haus) und „Über und Lizenzen“.
 * Die Angaben kommen vom Server (datenseite.py, passend zu den Einstellungen) und aus /lizenzen.json. Hier steht nur die Darstellung. */
import { hole, el } from "./gemeinsam.js";
import { karte } from "./eltern-helfer.js";

const satz = (text, art = "") => el("p", { class: "ed-satz " + art, text });
const punkt = (name, wert) => (wert ? el("div", { class: "ed-punkt" }, el("span", { text: name }), el("span", { text: wert })) : null);
const extern = (url, text) => el("a", { href: url, target: "_blank", rel: "noopener noreferrer", text });

function spaeter(box, abruf, bauen) {
  box.append(satz("Einen Moment …", "leise"));
  abruf().then((d) => box.replaceChildren(...bauen(d).filter(Boolean)))
    .catch((f) => box.replaceChildren(satz("⚠️ Das ließ sich gerade nicht laden: " + f.message)));
  return box;
}

const dienst = (x) => el("details", { class: "ed-eintrag" + (x.an ? " an" : "") },
  el("summary", {}, el("b", { text: x.name }), el("span", { class: "ed-marke", text: x.an ? "an" : "aus" })),
  punkt("Wohin", x.wohin), punkt("Was", x.was), punkt("Wann", x.wann), punkt("Für", x.fuer),
  el("a", { class: "ed-link", href: "#" + x.seite, text: "Zur Einstellung ›" }));

export function kartenDaten() {
  const box = el("div", { class: "ed-box" });
  spaeter(box, () => hole("/api/eltern/datenseite"), (d) => {
    const an = d.dienste.filter((x) => x.an), aus = d.dienste.filter((x) => !x.an);
    return [
      karte("Was das Haus verlässt",
        satz(an.length ? `${an.length} von ${d.dienste.length} Verbindungen nach außen sind bei euch eingeschaltet oder eingerichtet.` : "Bei euch ist keine Verbindung nach außen eingeschaltet."),
        ...an.map(dienst),
        aus.length ? el("details", { class: "eh-mehr" }, el("summary", { text: `${aus.length} ausgeschaltet oder nicht eingerichtet` }), ...aus.map(dienst)) : null,
        satz("Jeder Dienst sieht dabei die Internet-Adresse eures Anschlusses. Das Betriebssystem holt außerdem selbst Uhrzeit und Updates, das steuert FernsehFranzi nicht.", "leise")),
      karte("Was gespeichert ist",
        satz(`Alles liegt auf dem Fernseher, im Ordner „${d.ordner}“.` + (d.personen > 1 ? " Jede Person hat darin ihren eigenen Bereich." : "")),
        ...d.gespeichert.map((x) => el("details", { class: "ed-eintrag" }, el("summary", {}, el("b", { text: x.titel }), x.da ? null : el("span", { class: "ed-marke", text: "noch leer" })),
          punkt("Was", x.was), punkt("Wer sieht es", x.wer))),
        satz("Die Dateien sind nicht verschlüsselt. Wer die Speicherkarte in der Hand hat, kann sie lesen.", "leise")),
      karte("Mikrofon und Kamera",
        satz("Das Mikrofon hört nur zu, solange ein Spiel, eine Aufnahme, das Üben, eine Sprachnachricht oder die Sprechtaste es braucht. Sprache wertet der Fernseher selbst aus."),
        satz("Verschickt werden nur Aufnahmen, die euer Kind selbst teilt. Eine Kamera benutzt der Fernseher nicht.")),
    ];
  });
  return [box,
    karte("Alles mitnehmen",
      satz("Die Sicherung ist eine ZIP-Datei mit Einstellungen, Zeitkonto, Nachrichten, E-Mails, Lernstand, Zeichnungen und Fotoalbum."),
      satz("Nicht dabei sind Tonaufnahmen, Musik-Projekte, hochgeladene Grafiken und Band-Songs, außerdem PIN, Mail-Passwort und der Schlüssel des Familien-Bots."),
      satz("Darin stehen aber der TMDB-Schlüssel, die Adressen eurer Ordner und, falls eingerichtet, der Schlüssel des Eltern-Bots. Bewahrt die Datei sicher auf und gebt sie nicht weiter."),
      el("div", { class: "eh-reihe" }, el("a", { class: "eh-knopf leise", href: "#mehr/geraet/sicher", text: "💾 Sicherung laden oder einspielen ›" })))];
}

const GRUPPEN = ["Bilder", "Schriften", "Klänge", "Musik", "Texte", "Sprache", "Programme", "Dienste"];
const STATUS = { belegt: "belegt", eigen: "eigenes Werk", ungeklaert: "ungeklärt" };

/* „vorschlag“ in lizenzen.json ist eine Notiz für die Entwicklung und steht deshalb nicht auf der Seite */
const lizenz = (x) => el("details", { class: "ed-eintrag " + x.status },
  el("summary", {}, el("b", { text: x.titel }), el("span", { class: "ed-marke", text: STATUS[x.status] })),
  punkt("Quelle", x.quelle), punkt("Lizenz", x.lizenz), punkt("Pflichten", x.pflichten), punkt("Beleg", x.beleg),
  el("div", { class: "ed-links" }, x.lizenztext ? el("a", { href: x.lizenztext, target: "_blank", text: "Lizenztext" }) : null,
    x.lizenz_url ? extern(x.lizenz_url, "Lizenz im Internet") : null, x.url ? extern(x.url, "Quelle im Internet") : null));

export function kartenUeber(version) {
  const box = el("div", { class: "ed-box" });
  spaeter(box, () => hole("/lizenzen.json"), (d) => {
    const mit = d.eintraege.filter((x) => x.mitgeliefert), ohne = d.eintraege.filter((x) => !x.mitgeliefert);
    const gruppen = (liste) => GRUPPEN.flatMap((g) => { const l = liste.filter((x) => x.gruppe === g); return l.length ? [el("h4", { text: g }), ...l.map(lizenz)] : []; });
    return [
      karte("Danke und Quellen", ...d.eintraege.filter((x) => x.namensnennung).map((x) => el("div", { class: "ed-eintrag fest" }, el("b", { text: x.titel }), satz(x.namensnennung),
        el("div", { class: "ed-links" }, x.lizenztext ? el("a", { href: x.lizenztext, target: "_blank", text: "Lizenztext" }) : null,
          x.lizenz_url ? extern(x.lizenz_url, "Lizenz oder Bedingungen") : null, x.url ? extern(x.url, "Zur Quelle") : null)))),
      karte("Mitgelieferte Teile", ...gruppen(mit)),
      karte("Dienste und Programme, die nicht mitgeliefert werden", ...gruppen(ohne)),
      karte("Hinweis", satz(d.hinweis), satz(`Stand der Liste: ${d.stand.split("-").reverse().join(".")}`, "leise")),
    ];
  });
  return [karte("FernsehFranzi " + (version || ""),
    satz("© 2026 Sebastian Blunk. Ihr dürft FernsehFranzi privat im eigenen Haushalt nutzen und dafür anpassen. Weitergabe, Verkauf und gewerbliche Nutzung sind ohne Zustimmung nicht erlaubt."),
    satz("Ein Projekt von familienfabrik.at. Entwickelt von BussDee."), el("div", { class: "ed-links" }, extern("https://familienfabrik.at/", "familienfabrik.at"), el("a", { href: "#mehr/danke", text: "Unterstützen & Weitersagen" })),
    satz("Fassungen bis einschließlich 8.0.0 stehen unter der MIT-Lizenz, für sie gilt diese weiter. Fremde Bestandteile haben ihre eigenen Lizenzen."),
    satz("Plex, RetroPie, Raspberry Pi, Telegram, YouTube und TMDB sind Marken ihrer Inhaber. FernsehFranzi gehört zu keinem von ihnen.", "leise")), box];
}
