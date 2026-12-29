/* FernsehFranzi 9 - Franzis Welt: Begrüßung mit den Türen und Franzis Wohnung, in der Dinge die Bereiche öffnen.
 * Beide Seiten bestehen aus anwählbaren Dingen (data-f), startseite.js führt den Fokus. Das Gewählte antwortet mit einer
 * kleinen Bewegung (Tür geht auf), sonst steht alles still. Die Bilder: bilder/start/HERKUNFT.txt. */
import { el, bild, franzi } from "./gemeinsam.js";
import { waehlbar, hilfe } from "./bausteine.js";

const svg = (text) => { const h = document.createElement("template"); h.innerHTML = text; return h.content.firstElementChild; };   /* nur feste Zeichnungen */
const NAME_LANG = 14;                                     /* längere Namen sprengen die Sprechblase */
const TINTE = 'stroke="#2b1a14" stroke-linejoin="round" stroke-linecap="round"';

function tuer(id, name, farbe, dunkel, drin, ok) {
  const s = `${TINTE} stroke-width="6"`;
  return waehlbar(el("button", { class: "tuer", type: "button", tabindex: "-1", "data-id": id }, svg(`<svg viewBox="0 0 280 465" preserveAspectRatio="none" aria-hidden="true">
    <path d="M8 462V140A132 132 0 0 1 272 140V462Z" fill="#7a4a2a" ${s}/>
    <path d="M30 462V142A110 110 0 0 1 250 142V462Z" fill="#ffe9ad" ${s}/><path d="M30 462L70 400H210L250 462Z" fill="#e2a867" ${s}/>
    <g class="blatt"><path d="M30 462V142A110 110 0 0 1 250 142V462Z" fill="${farbe}" ${s}/>
      <path d="M85 60V460M140 34V460M195 60V460" stroke="${dunkel}" stroke-width="5"/>
      <circle cx="140" cy="170" r="50" fill="#ffe9ad" ${s}/><path d="M140 120V220M90 170H190" stroke="#2b1a14" stroke-width="6"/>
      <path d="M32 262H70M32 402H70" stroke="#2b1a14" stroke-width="14" stroke-linecap="round"/><circle cx="222" cy="300" r="11" fill="#ffd046" ${s}/></g></svg>`),
  el("div", { class: "drin" }, drin), el("div", { class: "schild", text: name })), ok);
}

/* Feste mit eigenem Gruß (Monat-Tag); der eigene Geburtstag kommt aus dem Kalender */
const FESTE = { "12-06": "Schönen Nikolaustag", "12-24": "Fröhliche Weihnachten", "12-25": "Fröhliche Weihnachten", "12-26": "Fröhliche Weihnachten",
  "12-31": "Guten Rutsch", "01-01": "Frohes neues Jahr" };
const zwei = (n) => String(n).padStart(2, "0");
/** {gruss, heute}: Gruß nach Uhrzeit oder Fest, dazu der nächste Termin von heute */
export function begruessung(jetzt, tag) {
  const h = jetzt.getHours(), uhr = `${zwei(h)}:${zwei(jetzt.getMinutes())}`, kalender = tag?.kalender;
  const liste = (kalender?.bald || []).find((t) => t.datum === kalender.heute)?.ereignisse || [];
  const eigener = liste.some((x) => x.id === "kind-geburtstag");
  const gruss = eigener ? "Alles Gute zum Geburtstag" : FESTE[`${zwei(jetzt.getMonth() + 1)}-${zwei(jetzt.getDate())}`] || (h < 11 ? "Guten Morgen" : h < 17 ? "Hallo" : "Guten Abend");
  const termin = liste.filter((x) => !["fest", "ferien"].includes(x.art) && x.id !== "kind-geburtstag" && (!x.zeit || x.zeit >= uhr))
    .sort((a, b) => (a.zeit || "").localeCompare(b.zeit || ""))[0];
  return { gruss, heute: termin ? `Heute${termin.zeit ? ` um ${termin.zeit.slice(0, 5)} Uhr` : ""}: ${termin.titel}` : "" };
}
/** Drei Vorschläge, passend zu Uhrzeit und Lage: [Zeichen, Text, App] */
export function vorschlaege({ jetzt, tag, frei, zuletzt, neu, symbol }) {
  const h = jetzt.getHours(), uhr = `${zwei(h)}:${zwei(jetzt.getMinutes())}`, routinen = tag?.meintag?.aktiv ? tag.meintag.routinen || [] : [];
  const faellig = routinen.find((r) => !r.geschafft && r.zeit && r.zeit <= uhr);
  const weiter = zuletzt.find((a) => a.id !== "gute-nacht" && a.id !== "spiel-meintag");
  const post = neu && ["💌", neu === 1 ? "Eine neue Nachricht" : `${neu} neue Nachrichten`, "spiel-nachrichten"], tun = faellig && ["📌", faellig.name, "spiel-meintag"];
  const spielen = weiter && [symbol(weiter), weiter.name, weiter.id], hoeren = ["🌙", "Geschichte hören", "gute-nacht"], heute = ["📌", "Mein Tag", "spiel-meintag"];
  const bass = ["🎸", "Bass üben", "spiel-bassabenteuer"], filme = ["🎬", "Film aussuchen", "archiv-video"], garten = ["🌻", "Garten gießen", "spiel-garten"];
  const folge = h >= 18 || h < 5 ? [post, tun, hoeren, spielen, filme, heute] : h < 11 ? [post, tun, heute, spielen, garten, bass] : [post, tun, spielen, bass, garten, heute, hoeren];
  const aus = [];
  for (const v of folge) if (v && frei(v[2]) && !aus.some((x) => x[2] === v[2])) aus.push(v);
  return aus.slice(0, 3);
}

export function weltSeite({ frei, gehe, start, symbol, gesicht, mitFranzi, name, zuletzt, tag, neu, bereiche }) {
  const jetzt = new Date(), { gruss, heute } = begruessung(jetzt, tag);
  const ideen = vorschlaege({ jetzt, tag, frei, zuletzt, neu, symbol }).map(([emoji, text, ziel], i) =>
    waehlbar(el("button", { class: "idee", type: "button", tabindex: "-1", "data-id": "idee-" + i, "data-ziel": ziel }, bild(emoji), el("span", { text })), start(ziel)));
  const spielen = tuer("tuer-spielen", "Spielen", "#3f9d6c", "#2d7a52", bild("🎮"), gehe("spiele"));
  spielen.dataset.start = "";
  /* Das normale Menü: jeder Bereich, der keine eigene Tür hat - so geht jeder Weg der Wohnung auch von hier */
  const wege = bereiche.filter((b) => !["spiele", "lernen", "musik", "kreativ"].includes(b.id)).map((b) => waehlbar(el("button", { class: "weg", type: "button", tabindex: "-1", "data-id": "weg-" + b.id },
    bild(b.symbol), el("span", { text: b.name }), b.id === "familie" && neu ? el("b", { class: "weg-neu", text: String(neu) }) : null), gehe(b.id)));
  return el("section", { class: "b-papier welt b-rein", style: 'background-image: url("/bilder/themes/huegel.jpg")' },
    el("div", { class: "marken" }),
    el("div", { class: "sprech" }, el("h1", { text: `${gruss}${name && name.length <= NAME_LANG ? ", " + name : ""}! Was machen wir?` }),
      heute ? el("p", { class: "sprech-heute", text: heute }) : null, ideen.length ? el("div", { class: "ideen" }, ...ideen) : null),
    mitFranzi ? franzi(gesicht() === "schlaf" ? "schlaf" : "hallo", "welt-franzi") : null,
    el("div", { class: "tueren" }, spielen,
      tuer("tuer-lernen", "Lernen", "#3f7fc9", "#2c61a0", bild("🎓"), gehe("lernen")),
      tuer("tuer-musik", "Musik", "#c24a80", "#963460", bild("🎸"), gehe("musik")),
      bereiche.some((b) => b.id === "kreativ") ? tuer("tuer-kreativ", "Kreativ", "#8a5fc7", "#66439b", bild("🎨"), gehe("kreativ")) : null,
      tuer("tuer-wohnung", "Wohnung", "#d9793a", "#b05c26", mitFranzi ? franzi("jubel") : bild("🏠"), gehe("wohnung"))),
    wege.length ? el("div", { class: "wege" }, ...wege) : null,
    hilfe(["Pfeile", "wählen"], ["OK", "aufmachen"], ["STOP", "zurück"]));
}

/* Kennung, x, y, Breite, Höhe (rem), Bild, Name, was es öffnet, Ziel (Bereich oder App), Lage des Schilds */
const DINGE = [
  ["regal", 9.4, 52, 25, 32, "dinge/moebel-regal", "Bücherregal", "Geschichten und Hörbücher", "ruhe", "links"],
  ["kiste", 12, 84.5, 23, 17, "dinge/moebel-spielkiste", "Spielekiste", "Alle Spiele", "spiele", "links"],
  ["bett", 36, 57, 40, 30, "dinge/moebel-bett", "Bett", "Gute Nacht", "gute-nacht", ""],
  ["schreibtisch", 80, 65, 32, 25, "dinge/moebel-esstisch", "Schreibtisch", "Lernen", "lernen", ""],
  ["kalender", 117, 22, 15.5, 17.5, "start/moebel-kalender", "Kalender", "Mein Tag", "tag", "wand unten"],
  ["gitarre", 137.5, 17, 13, 33, "dinge/moebel-gitarrenwand", "Gitarre", "Musik", "musik", "wand unten"],
  ["post", 155.5, 24, 17.5, 15.5, "start/moebel-briefkasten", "Briefkasten", "Familie und Nachrichten", "familie", "wand unten rechts"],
  ["staffelei", 118, 58, 22, 35, "start/moebel-staffelei", "Staffelei", "Malen", "spiel-malen", ""],
  ["fernseher", 145.5, 55, 31, 34, "start/moebel-fernseher", "Fernseher", "Videothek", "filme", ""],
];
export function wohnungSeite({ app, frei, gehe, start, gesicht, mitFranzi, neu }) {
  const ding = (id, [x, y, b, h], knoten, name, was, ok, lage = "") => waehlbar(el("button", { class: "ding " + lage, type: "button", tabindex: "-1", "data-id": "ding-" + id,
    style: `left:${x}rem;top:${y}rem;width:${b}rem;height:${h}rem` }, knoten, el("div", { class: "schild", text: name }, el("small", { text: was }))), ok);
  const dinge = DINGE.map(([id, x, y, b, h, bildname, name, was, ziel, lage]) => {
    const istApp = ziel === "gute-nacht" || ziel.startsWith("spiel-");
    if (istApp && !app(ziel)) { if (ziel === "gute-nacht") return ding(id, [x, y, b, h], el("img", { src: `/bilder/${bildname}.png`, alt: "" }), name, "Geschichten", gehe("ruhe"), lage); return null; }
    return ding(id, [x, y, b, h], el("img", { src: `/bilder/${bildname}.png`, alt: "", draggable: "false" }),
      name, was, istApp ? start(ziel) : gehe(ziel), lage);
  });
  const figurBild = mitFranzi ? franzi(gesicht(), "wohnung-franzi") : null;                 /* 9.1: gewachsen steht sie mitten im Zimmer */
  const figur = figurBild && app("spiel-franzi") ? ding("franzi", figurBild.classList.contains("f-gross") ? [62, 56, 24, 40] : [65, 86.5, 22, 18], figurBild, "Franzi", frei("spiel-franzi") ? "Pflegen und spielen" : "Gerade nicht da", start("spiel-franzi")) : null;
  if (figur) figur.dataset.start = "";
  /* Im Briefkasten liegt Post: das sieht man, ohne hinzugehen */
  if (neu) dinge.find((d) => d?.dataset.id === "ding-post")?.append(el("b", { class: "ding-neu", text: String(neu) }));
  return el("section", { class: "b-papier wohnung b-rein", style: 'background-image: url("/bilder/start/wohnung.jpg")' },
    ...dinge.filter(Boolean), el("img", { class: "buch", src: "/bilder/dinge/spielzeug-buch.png", alt: "" }), figur || "",
    el("div", { class: "raumname", text: mitFranzi ? "Franzis Wohnung" : "Wohnung" }), el("div", { class: "marken" }),
    hilfe(["Pfeile", "wählen"], ["OK", "aufmachen"], ["STOP", "zurück"]));
}
