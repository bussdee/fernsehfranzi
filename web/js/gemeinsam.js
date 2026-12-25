/* FernsehFranzi 3.0 - gemeinsame Helfer (Startseite und Eltern-Seite im Heimnetz). */

import { anrede, ohneFigur } from "./jugend.js";
const TOKEN = document.querySelector('meta[name="ff-token"]')?.content || "";
let elternToken = "";

export function setzeElternToken(token) { elternToken = token || ""; }
export function hatElternToken() { return Boolean(elternToken); }
export function leseElternToken() { return elternToken; }

/* 8.0.105: auch für Datei-Uploads (Sprachnachricht, Sicherung) - ohne X-FF-Token antwortet der Server am Fernseher „Token fehlt“ */
export function anfrageKopf(json) { return kopf(json); }
function kopf(json) {
  const k = {};
  if (json) k["Content-Type"] = "application/json";
  if (TOKEN && TOKEN !== "__FF_" + "TOKEN__") k["X-FF-Token"] = TOKEN;
  if (elternToken) k["X-FF-Eltern"] = elternToken;
  if (profil.id) k["X-FF-Profil"] = profil.id;
  return k;
}

/* v9: Eine Seite gehört zu dem Profil, für das sie geladen wurde, und nennt es bei jeder Änderung (X-FF-Profil). Die ID
   kommt einmal beim Laden und wird nie nachgeführt: Meldet der Server ein anderes Profil, lädt die Seite neu.
   profilErwarten: ab jetzt wartet jede Änderung, bis profilMerken die ID (oder „keine“) gebracht hat. */
const profil = { id: "", bereit: null, fertig: null, geht: false };
export function profilErwarten() { profil.bereit = new Promise((f) => { profil.fertig = f; }); }
export function profilMerken(id) {
  if (!profil.id) profil.id = id || "";
  profil.fertig?.();
  profil.bereit = null;
}
export const leseProfil = () => profil.id;
/** Nur die Eltern-Seite im Heimnetz: gilt für die Formulare, die sie gerade frisch lädt (vor den Daten holen) */
export function profilSetzen(id) { profil.id = id || ""; }
/** Die Seite wird gleich verlassen: letzte Stände noch mit keepalive senden (überlebt das Neuladen, höchstens 64 KB) */
export function profilGeht() { profil.geht = true; }
/** Schlüssel für Stände im Browser: das erste Profil behält die alten Namen, jedes weitere bekommt „p2:“ davor */
export const persoenlich = (schluessel) => (profil.id && profil.id !== "p1" ? `${profil.id}:${schluessel}` : schluessel);
const KEEPALIVE_MAX = 60000;

/** GET als JSON. Wirft bei Fehlern mit .status und .daten. */
export async function hole(pfad) {
  const antwort = await fetch(pfad, { headers: kopf(false), cache: "no-store" });
  return auswerten(antwort);
}

/** POST mit JSON-Inhalt. */
export async function sende(pfad, daten) {
  if (profil.bereit) await profil.bereit;
  const body = JSON.stringify(daten || {});
  const antwort = await fetch(pfad, { method: "POST", headers: kopf(true), body, keepalive: profil.geht && body.length < KEEPALIVE_MAX });
  return auswerten(antwort);
}

/** 8.0.144 (F4): statt .catch(() => {}) - der Fehler bleibt im Hintergrund, steht aber in der Konsole (Chromium-Protokoll). */
export const protokoll = (wo) => (e) => { console.warn(`[${wo}]`, e?.message || e); return null; };

/** 8.0.144 (F4): wichtige Rückmeldung (Wecker aus, Nacht-Wahl) - bei Netz-/Serverfehler bis zu 3 Versuche (1 s, 3 s),
 *  dann false statt einer stillen Lücke. Fehler mit 4xx (abgelehnt) werden nicht wiederholt. */
export async function sendeSicher(pfad, daten, wartezeiten = [1000, 3000]) {
  for (let versuch = 0; ; versuch++) {
    try { return await sende(pfad, daten) || true; }
    catch (e) {
      const endgueltig = e?.status >= 400 && e.status < 500;
      if (endgueltig || versuch >= wartezeiten.length) { protokoll(pfad)(e); return false; }
      await new Promise((f) => setTimeout(f, wartezeiten[versuch]));
    }
  }
}

async function auswerten(antwort) {
  let daten = {};
  try { daten = await antwort.json(); } catch (_) { /* leer */ }
  if (!antwort.ok) {
    const fehler = new Error(daten.fehler || daten.meldung || "Fehler " + antwort.status);
    fehler.status = antwort.status;
    fehler.daten = daten;
    if (daten.anderes_profil) window.dispatchEvent(new Event("ff-anderes-profil"));      /* nicht wiederholen, neu laden */
    throw fehler;
  }
  return daten;
}

export function el(tag, eigenschaften = {}, ...kinder) {
  const knoten = document.createElement(tag);
  for (const [name, wert] of Object.entries(eigenschaften)) {
    if (name === "class") knoten.className = wert;
    else if (name === "text") knoten.textContent = anrede(wert);
    else if (name.startsWith("on")) knoten.addEventListener(name.slice(2), wert);
    else if (wert !== false && wert !== null && wert !== undefined) knoten.setAttribute(name, wert === true ? "" : wert);
  }
  for (const kind of kinder) if (kind !== null && kind !== undefined) knoten.append(kind);
  return knoten;
}

export const pause = (ms) => new Promise((ok) => setTimeout(ok, ms));

/* Joypad-Tasten in Hilfezeilen: vor „OK“ steht der grüne A-Knopf, vor „STOP“ der rote B-Knopf, vor PLAY/PAUSE der
   Start-Knopf, vor ⏪ ⏩ die Schultertasten. Die Knöpfe sind leere Elemente mit CSS-Inhalt (data-t) - der Text der Zeile
   (textContent) bleibt genau der alte, Fernbedienung und Tastatur lesen weiter „OK“ und „STOP“. */
const PAD_WORT = /(PLAY\/PAUSE|PAUSE\/P\b|\bOK\b|\bSTOP\b|\bPLAY\b|\bPAUSE\b|⏪ ⏩|⏩ ⏪|◀◀ ▶▶)/;
const PAD_KNOPF = { OK: ["a"], STOP: ["b"], PLAY: ["start"], PAUSE: ["start"], "PLAY/PAUSE": ["start"], "PAUSE/P": ["start"],
  "⏪ ⏩": ["lb", "rb"], "⏩ ⏪": ["lb", "rb"], "◀◀ ▶▶": ["lb", "rb"] };
const PAD_NAME = { a: "A", b: "B", x: "X", y: "Y", start: "Start", lb: "LB", rb: "RB" };
export function padKnopf(art) {
  return el("span", { class: `pad-taste pad-${art}`, "data-t": PAD_NAME[art] || art, "aria-hidden": "true" });
}
function padSetzen(knoten) {
  const text = knoten.textContent;
  if (knoten.querySelector(".pad-taste") || !PAD_WORT.test(text)) return;
  const teile = text.split(PAD_WORT);
  knoten.replaceChildren(...teile.flatMap((teil, i) => {
    if (!teil) return [];
    if (i % 2 === 0) return [teil];
    return [...PAD_KNOPF[teil].map(padKnopf), teil];
  }));
}
/** Hilfezeile mit Joypad-Knöpfen ausstatten - auch wenn das Spiel den Text später neu setzt (textContent = ...). */
export function tastenHilfe(knoten) {
  if (!knoten || knoten.__pad) return knoten;
  knoten.__pad = true;
  padSetzen(knoten);
  if (window.MutationObserver) new MutationObserver(() => padSetzen(knoten)).observe(knoten, { childList: true, characterData: true, subtree: true });
  return knoten;
}

/** 8.0.49: Gewähltes Element sichtbar machen - nur innerhalb seiner Liste/Reihe scrollen, nie die ganze Seite
 *  (scrollIntoView schob sonst den ganzen Bildschirm samt Kopfzeile nach oben). */
export function sichtbarMachen(knoten, rand = 12) {
  let p = knoten?.parentElement;
  while (p && p !== document.body && p !== document.documentElement) {
    const st = getComputedStyle(p);
    const r = knoten.getBoundingClientRect(), q = p.getBoundingClientRect();
    if (/(auto|scroll)/.test(st.overflowY) && p.scrollHeight > p.clientHeight + 1) {
      if (r.top < q.top + rand) p.scrollTop -= q.top + rand - r.top;
      else if (r.bottom > q.bottom - rand) p.scrollTop += r.bottom - q.bottom + rand;
    }
    if (/(auto|scroll)/.test(st.overflowX) && p.scrollWidth > p.clientWidth + 1) {
      if (r.left < q.left + rand) p.scrollLeft -= q.left + rand - r.left;
      else if (r.right > q.right - rand) p.scrollLeft += r.right - q.right + rand;
    }
    p = p.parentElement;
  }
  if (window.scrollY || window.scrollX) window.scrollTo(0, 0);          /* die Seite selbst bleibt oben */
}
/** 6.9.15: Animations-Stufe aus dem Elternbereich - "aus" (still), "sparsam" (Pi 3, Vorgabe), "hoch" (Pi 4/5, darf den Pi 3 fordern) */
export function stufe() {
  const s = (typeof document !== "undefined" && document.documentElement.dataset.animation) || "sparsam";
  return s === "aus" || s === "hoch" ? s : "sparsam";
}

/* 6.0: 3D-Bilder statt Emojis (Fluent Emoji 3D von Microsoft, MIT-Lizenz, web/icons/LIZENZ-fluentui-emoji.txt).
   bild(emoji) liefert ein <img> aus web/icons/, wenn es das Bild gibt, sonst das Emoji als Text. */
const ICONS = new Set(["1f302","1f310","1f319","1f31f","1f321","1f324","1f326","1f327","1f328","1f32b","1f333","1f389","1f392","1f393","1f39f","1f3a4","1f3a8","1f3ac","1f3ae","1f3af","1f3b5","1f3b8","1f3b9","1f3bc","1f3c5","1f3c6","1f3e0","1f3eb","1f40d","1f43e","1f44d","1f44f","1f455","1f48c","1f4cc","1f4cd","1f4d6","1f4d8","1f4da","1f4dd","1f4e3","1f4e8","1f4f0","1f4f1","1f4fa","1f504","1f512","1f514","1f534","1f550","1f579","1f5bc","1f5d3","1f604","1f622","1f634","1f680","1f6ab","1f6b2","1f6e0","1f91d","1f941","1f947","1f973","1f9e0","1f9e9","23f0","23f3","25b6","2600","2601","2614","2699","26bd","26c5","26c8","2709","2728","2744","274c","2b50"]);
const ICON_CODE = (emoji) => [...String(emoji || "")].filter((z) => z !== "️").map((z) => z.codePointAt(0).toString(16)).join("-");
export function hatBild(emoji) { return ICONS.has(ICON_CODE(emoji)); }
export function bild(emoji, klasse = "icon") {
  const code = ICON_CODE(emoji);
  return ICONS.has(code) ? el("img", { class: klasse, src: `/icons/${code}.png`, alt: "", draggable: "false" })
                         : el("span", { class: klasse + " als-text", text: emoji || "" });
}
/** Text, der mit einem Emoji beginnt („🏫 Schule“) -> [Bild, " Schule"] */
const VORNE = /^(\p{Extended_Pictographic}️?)\s*(.*)$/su;
export function mitBild(text, klasse = "icon") {
  const m = VORNE.exec(String(text || ""));
  return m && hatBild(m[1]) ? [bild(m[1], klasse), document.createTextNode(" " + m[2])] : [document.createTextNode(String(text || ""))];
}

/* 6.0: Maskottchen „Franzi“ - ein kleiner Fernseher mit Gesicht. Stimmungen: froh (winkt), jubel (Arme hoch), staunen,
 * schlaf. 6.9.43: neu gezeichnet - Franzi wird aus Ebenen zusammengesetzt (Arme, Körper je Farbe, Augen,
 * Mund; 512 × 512 auf der Franzi-Schablone, web/bilder/franzi/). Bewegt wird nur über CSS (transform/opacity, Pi 3). */
const FRANZI_PFAD = "/bilder/franzi/";
const FRANZI_TEILE = {
  froh: { arme: ["rechts-unten", "links-unten"], augen: "offen", mund: "laecheln" },          /* 6.9.45: Ruhehaltung, Arme unten */
  hallo: { arme: ["links-unten"], winken: "rechts-oben", augen: "offen", mund: "laecheln" },   /* begrüßt kurz und winkt */
  jubel: { arme: ["rechts-oben", "links-oben"], augen: "bogen", mund: "lachen" },
  staunen: { arme: ["rechts-oben", "links-oben"], augen: "gross", mund: "staunen" },
  schlaf: { arme: ["rechts-unten", "links-unten"], augen: "zu", mund: "klein" },
  /* 6.9.45: weitere Gefühle aus den neuen Augen und Mündern */
  muede: { arme: ["rechts-unten", "links-unten"], augen: "muede", mund: "klein" },
  verliebt: { arme: ["rechts-oben", "links-oben"], augen: "herz", mund: "laecheln" },
  frech: { arme: ["links-unten"], winken: "rechts-oben", augen: "offen", mund: "zunge-raus" },
  schwindelig: { arme: ["rechts-unten", "links-oben"], augen: "dizzy", mund: "grimmig" },
  grummelig: { arme: ["rechts-unten", "links-unten"], augen: "muede", mund: "grimmig" },
  genervt: { arme: ["rechts-unten", "links-unten"], augen: "sauer", mund: "sauer" },
  /* 8.0.38: traurig statt erschreckt, wenn Franzi etwas braucht - müde Augen, Lächeln umgedreht (bis Sebastian einen
     eigenen Mund zeichnet: mund-traurig.png) */
  traurig: { arme: ["rechts-unten", "links-unten"], augen: "muede", mund: "laecheln", umdrehen: true },
};
const MUND_MITTE_Y = 331;
export const FRANZI_STIMMUNGEN = Object.keys(FRANZI_TEILE);      /* 8.0.43: für die Franzi-Testumgebung der Eltern */
export const FRANZI_FARBEN_LISTE = ["grau", "orange", "blau", "gruen", "lila", "gold"];      /* Mitte von mund-laecheln.png auf der 512er-Schablone (zum Umdrehen) */
/* Level 1 ist grau; Farben gibt es über Level/Sterne-Shop (eingefärbt von werkzeuge/franzi_bilder.py) */
const FRANZI_FARBEN = ["grau", "orange", "blau", "gruen", "lila", "gold"];
/* Hüte, Brillen und Schmuck sind im alten Maß (120 × 124) gezeichnet: so sitzen sie auf der 512er-Schablone
   (Kopf oben y 156, Augenlinie y 270, Körpermitte x 256) */
const FRANZI_ALT_MASS = "translate(256 156) scale(3.15) translate(-60 -20)";
const FRANZI_HUT = {
  muetze: '<path d="M30 24Q60 -6 90 24Z" fill="#e84a5f"/><rect x="26" y="19" width="68" height="8" rx="4" fill="#fff"/><circle cx="60" cy="3" r="6" fill="#fff"/>',
  zylinder: '<rect x="40" y="-6" width="40" height="26" rx="3" fill="#222"/><rect x="40" y="10" width="40" height="5" fill="#e84a5f"/><rect x="28" y="18" width="64" height="6" rx="3" fill="#222"/>',
  krone: '<path d="M34 24L36 4L48 14L60 0L72 14L84 4L86 24Z" fill="#ffd54f" stroke="#c99a1e" stroke-width="2"/><circle cx="60" cy="15" r="3" fill="#e84a5f"/>',
};
const FRANZI_BRILLE = {
  sonne: '<rect x="33" y="47" width="24" height="16" rx="6" fill="#111" stroke="#e8e8f0" stroke-width="1.4"/><rect x="63" y="47" width="24" height="16" rx="6" fill="#111" stroke="#e8e8f0" stroke-width="1.4"/>' +
         '<path d="M57 53H63" stroke="#e8e8f0" stroke-width="2.4"/><rect x="37" y="50" width="8" height="3" rx="1.5" fill="#fff" opacity=".35"/>',
  rund: '<g fill="none" stroke="#ffd54f" stroke-width="3"><circle cx="45" cy="56" r="11"/><circle cx="75" cy="56" r="11"/><path d="M56 56H64"/></g>',
  taucher: '<rect x="28" y="42" width="64" height="28" rx="12" fill="rgba(150,230,255,.35)" stroke="#ffd54f" stroke-width="4"/>' +
           '<path d="M92 56 Q108 50 106 30" fill="none" stroke="#4fd8f0" stroke-width="6" stroke-linecap="round"/>',
};
/* 6.7: Welten ziehen Franzi passend an - nur was das Kind nicht selbst gewählt hat */
FRANZI_HUT.helm = '<circle cx="60" cy="58" r="58" fill="rgba(200,230,255,.16)" stroke="#c9d3e3" stroke-width="4"/>' +
                  '<rect x="52" y="-2" width="16" height="6" rx="3" fill="#c9d3e3"/>';
const WELT_FRANZI = { rockband: { brille: "sonne" } };     /* 8.0.31: Themes statt Welten */
const FRANZI_EXTRA = {
  schleife: '<g transform="translate(97 27)"><path d="M0 0L-12 -8V8ZM0 0L12 -8V8Z" fill="#ff5fa2"/><circle r="4" fill="#ff8fc0"/></g>',
  stern: '<path d="M18 26l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z" fill="#ffd54f" stroke="#c99a1e" stroke-width="1"/>',
  /* 6.9.12: Blume im Haar */
  blume: '<g transform="translate(92 24)"><circle r="5" cx="0" cy="-7" fill="#ff8fc0"/><circle r="5" cx="7" cy="0" fill="#ff8fc0"/><circle r="5" cx="0" cy="7" fill="#ff8fc0"/><circle r="5" cx="-7" cy="0" fill="#ff8fc0"/><circle r="4" fill="#ffd54f"/></g>',
  /* 6.9: Schal aus dem Sterne-Shop */
  /* 6.9.36: Schal vorn um den Körper, das Ende hängt links NEBEN den Beinen (verdeckte vorher das rechte Bein) */
  schal: '<path d="M12 84Q60 100 108 84L108 95Q60 111 12 95Z" fill="#e84a5f"/><path d="M60 92Q60 100 60 100" stroke="#fff" stroke-width="0"/>' +
         '<rect x="14" y="88" width="13" height="24" rx="4" fill="#c93a4e"/><rect x="14" y="106" width="13" height="5" fill="#fff" opacity=".5"/>',
};
/* 6.9.59: gezeichnete Kleidung - Teil-Wahl → Bild in /bilder/franzi/ (Mütze und Krone verdecken die Antennen) */
const FRANZI_KLEID_BILD = { "hut-muetze": "kleid-muetze", "hut-krone": "kleid-krone", "hut-zylinder": "kleid-zylinder",
                            "brille-rund": "kleid-rund", "brille-taucher": "kleid-taucher", "extra-stern": "kleid-stern",
                            "extra-schleife": "kleid-schleife", "extra-blume": "kleid-blume" };
const OHNE_ANTENNE = new Set(["muetze", "krone"]);
/* 6.9: Kleidung aus dem Sterne-Shop → Teile der Zeichnung */
export const FRANZI_KLEIDUNG = { "kleid-krone": ["hut", "krone"], "kleid-zauberhut": ["hut", "zylinder"], "kleid-brille": ["brille", "sonne"],
                                 "kleid-schleife": ["extra", "schleife"], "kleid-schal": ["extra", "schal"],
                                 "kleid-muetze": ["hut", "muetze"], "kleid-rundbrille": ["brille", "rund"], "kleid-taucher": ["brille", "taucher"],
                                 "kleid-stern": ["extra", "stern"], "kleid-blume": ["extra", "blume"], "kleid-blau": ["farbe", "blau"],
                                 "kleid-gruen": ["farbe", "gruen"], "kleid-lila": ["farbe", "lila"], "kleid-gold": ["farbe", "gold"],
                                 "franzi-wachsen-1": ["groesse", "1"] };
export function kleidungZuSachen(liste) {
  const s = {};
  for (const id of liste || []) { const k = FRANZI_KLEIDUNG[id]; if (k) s[k[0]] = k[1]; }
  return s;
}
let franziSachen = {};
/* 6.9.57: Antennen als Rückmeldung - grün = richtig/geschafft, rot = falsch/geht nicht. Gilt auch für Franzis, die in der
   nächsten Sekunde neu gezeichnet werden (Kauf, Pflege). */
let blinkFarbe = "", blinkBis = 0;
const BLINK_MS = 1300;
export function franziBlinken(farbe) {
  if (farbe !== "gruen" && farbe !== "rot") return;
  blinkFarbe = farbe; blinkBis = Date.now() + BLINK_MS;
  for (const f of document.querySelectorAll(".franzi")) {
    f.classList.remove("f-blink-gruen", "f-blink-rot");
    void f.getBoundingClientRect();                       /* Animation neu starten */
    f.classList.add(`f-blink-${farbe}`);
  }
  clearTimeout(franziBlinken.uhr);
  franziBlinken.uhr = setTimeout(() => document.querySelectorAll(".f-blink-gruen, .f-blink-rot")
    .forEach((f) => f.classList.remove("f-blink-gruen", "f-blink-rot")), BLINK_MS);
}
/** 6.4: was Franzi trägt ({farbe, hut, brille, extra}) - gilt für jede Franzi, die danach gezeichnet wird */
export function setzeFranzi(sachen) { franziSachen = sachen && typeof sachen === "object" ? sachen : {}; }
/* 8.0.205: Laune der Eltern - solange sie gilt, zeigt jede Franzi (Kopf, Kachel, Schoner, Spiele …) statt fröhlicher Gesichter das Gesicht
   der Laune. Schlafen bleibt Schlafen. */
let franziLaune = null;
const LAUNE_GESICHT = { bockig: "grummelig", traurig: "traurig", gelangweilt: "traurig", muede: "muede", krank: "muede" };   /* 8.0.214: krank */
const FROHE_GESICHTER = new Set(["froh", "hallo", "jubel", "staunen", "verliebt", "frech"]);
export function setzeFranziLaune(laune) { franziLaune = LAUNE_GESICHT[laune] || null; }

/* 6.9.57: Gold-Deluxe - ein Glanzstreifen wandert über Körper und Arme (nur wo Franzi ist: Maske aus ihren Bildern) */
let glanzNr = 0;
const franziGlanz = (teile) => {
  const id = `f-glanz-${++glanzNr}`;
  return `<g class="f-glanz"><mask id="${id}" mask-type="alpha">${teile}</mask><g mask="url(#${id})">` +
    `<g class="f-glanz-lauf"><rect x="-40" y="60" width="110" height="480" transform="skewX(-18)" fill="url(#f-glanz-v)"/></g></g></g>`;
};
const FRANZI_GLANZ_VERLAUF = '<defs><linearGradient id="f-glanz-v" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="#fffbe6" stop-opacity="0"/>' +
  '<stop offset=".5" stop-color="#fffbe6" stop-opacity=".75"/><stop offset="1" stop-color="#fffbe6" stop-opacity="0"/></linearGradient></defs>';

/* 6.9.60: Franzi spielt Gitarre - die Arme kommen aus den Gitarren-Bildern. Anschlag ab/auf im Wechsel, die Greifhand
   wandert über die Bünde 1-4, die Gitarre wippt leicht. Ohne Animation: das feste Bild (beide Hände). */
const FRANZI_GITARRE = (bildTeil) => '<g class="f-gitarre">' + bildTeil("gitarre-fest", "fg-fest") +
  bildTeil("gitarre-ab", "fg-ab") + bildTeil("gitarre-auf", "fg-auf") +
  [1, 2, 3, 4].map((n) => bildTeil(`gitarre-bund-${n}`, `fg-bund fg-bund-${n}`)).join("") + "</g>";

/* 8.0.14: Franzi wächst (8.0.94: einmal, bei Level 25) - Körper v2 mit Armen und Beinen aus Einzelteilen (Schablone 512 × 815, der Kopf
   bleibt an seiner Stelle), steht in der Ausgangsposition. Posen je Gefühl kommen als eigene Bilder (BILDERLISTE). */
const FRANZI_V2 = { "oberarm-links": [69, 220, 56, 139], "unterarm-links": [46, 331, 54, 142], "hand-links": [24, 450, 91, 116],
  "oberarm-rechts": [386, 220, 55, 139], "unterarm-rechts": [410, 331, 55, 142], "hand-rechts": [396, 450, 91, 116],
  "oberschenkel-links": [160, 387, 61, 178], "unterschenkel-links": [164, 540, 56, 166], "fuss-links": [107, 689, 117, 69],
  "oberschenkel-rechts": [289, 387, 61, 178], "unterschenkel-rechts": [291, 539, 55, 166], "fuss-rechts": [286, 689, 117, 68] };
const v2Teil = (n) => { const [x, y, b, h] = FRANZI_V2[n]; return `<image href="/bilder/franzi-v2/${n}.png" x="${x}" y="${y}" width="${b}" height="${h}"/>`; };
/* 8.0.115: Ebenen und Drehpunkte nach Sebastians Schablone (rote Kreuze, Ebene „Malebene 7“): Arme unten→oben Oberarm,
   Unterarm, Hand; Beine Unterschenkel, Fuß, Oberschenkel ganz oben. Jedes Glied dreht an seinem Gelenk (CSS .f2-*). */
const v2Arm = (s) => `<g class="f2-oberarm-${s}">${v2Teil(`oberarm-${s}`)}<g class="f2-unterarm-${s}">${v2Teil(`unterarm-${s}`)}` +
  `<g class="f2-hand-${s}">${v2Teil(`hand-${s}`)}</g></g></g>`;
const v2Bein = (s) => `<g class="f2-oberschenkel-${s}"><g class="f2-unterschenkel-${s}">${v2Teil(`unterschenkel-${s}`)}` +
  `<g class="f2-fuss-${s}">${v2Teil(`fuss-${s}`)}</g></g>${v2Teil(`oberschenkel-${s}`)}</g>`;
const FRANZI_V2_ARME = v2Arm("links") + v2Arm("rechts");
const FRANZI_V2_BEINE = v2Bein("links") + v2Bein("rechts");
/* Nur wo Platz ist, steht Franzi in voller Größe (im Kopf der Startseite und in der Ecke bleibt sie klein) */
const FRANZI_GROSS_PLATZ = ["fz-figur", "mt-franzi-gross", "wecker-franzi", "nf-franzi", "franzi-sperre", "franzi-konfetti", "fs-figur"];

/* 8.0.66: Franzis Bild-Ebenen (512er-PNGs) einer Stimmung - zum Stempeln auf eine Leinwand (Malen-Sticker).
   Rückgabe: [{src, umdrehen}] in Zeichen-Reihenfolge; Antennen grün (rot bei müden Stimmungen), ohne Kleidung. */
export function franziEbenen(stimmung = "froh") {
  const t = FRANZI_TEILE[stimmung] || FRANZI_TEILE.froh;
  const farbe = FRANZI_FARBEN.includes(franziSachen.farbe) ? franziSachen.farbe : "grau";
  const licht = ["genervt", "grummelig", "muede", "traurig"].includes(stimmung) ? "rot" : "gruen";
  const p = (name) => ({ src: `${FRANZI_PFAD}${name}.png`, umdrehen: false });
  return [...t.arme.map((a) => p(`arm-${a}-${farbe}`)), ...(t.winken ? [p(`arm-${t.winken}-${farbe}`)] : []), p(`koerper-${farbe}`),
          ...(stimmung === "schlaf" ? [] : [p(`antenne-${licht}-a-${farbe}`)]), p(`augen-${t.augen}`),
          { src: `${FRANZI_PFAD}mund-${t.mund}.png`, umdrehen: Boolean(t.umdrehen) }];
}
export { MUND_MITTE_Y as FRANZI_MUND_MITTE_Y };

export function franzi(stimmung = "froh", klasse = "", eigene = null) {
  if (ohneFigur(klasse)) return stimmung === "schlaf" ? el("span", {}, bild("🌙")) : el("span", { hidden: true });      /* v9: sachliche Fassung */
  const s0 = FRANZI_TEILE[stimmung] ? stimmung : "froh";
  const s = franziLaune && FROHE_GESICHTER.has(s0) ? franziLaune : s0;
  const welt = WELT_FRANZI[document.body?.dataset.thema] || {};
  const sachen = { ...welt, ...Object.fromEntries(Object.entries(eigene || franziSachen).filter(([, v]) => v)) };
  const farbe = FRANZI_FARBEN.includes(sachen.farbe) ? sachen.farbe : "grau";
  const t = FRANZI_TEILE[s];
  /* 6.9.53: Antennen blinken - grün = alles gut, rot = Franzi braucht etwas oder will Ruhe; im Schlaf aus */
  const licht = s === "schlaf" ? "" : ["genervt", "grummelig", "muede", "traurig"].includes(s) ? "rot" : "gruen";
  const bildTeil = (name, klasse_ = "") => `<image${klasse_ ? ` class="${klasse_}"` : ""} href="${FRANZI_PFAD}${name}.png" width="512" height="512"/>`;
  const blink = Date.now() < blinkBis ? ` f-blink-${blinkFarbe}` : "";
  const gross = (sachen.groesse === "1" || sachen.groesse === "2") && FRANZI_GROSS_PLATZ.some((k) => klasse.split(" ").includes(k));
  const knoten = el("span", { class: `franzi franzi-${s}${licht ? ` f-licht-${licht}` : ""}${blink}${gross ? ` f-gross f-gross-${sachen.groesse}${t.winken && !sachen.gitarre ? " f2-winkt" : ""}` : ""} ${klasse}`.trim(), "aria-hidden": "true" });
  knoten.innerHTML = `<svg viewBox="67 93 378 ${gross ? 673 : 391}" xmlns="http://www.w3.org/2000/svg">` +   /* fester Inhalt aus diesem Modul */
    (gross ? `<g class="f2-beine">${FRANZI_V2_BEINE}</g>` : "") +
    '<g class="f-koerper">' +
    (gross ? (sachen.gitarre ? "" : `<g class="f2-arme">${FRANZI_V2_ARME}</g>`) : (sachen.gitarre ? "" : t.arme.map((a) => bildTeil(`arm-${a}-${farbe}`)).join("")) +
    (t.winken && !sachen.gitarre ? `<g class="f-winken">${bildTeil(`arm-${t.winken}-${farbe}`)}</g>` : "")) +
    bildTeil(`koerper-${farbe}`) +
    (OHNE_ANTENNE.has(sachen.hut) ? "" : '<g class="f-antenne">' + ["gruen", "rot"].map((l) => bildTeil(`antenne-${l}-a-${farbe}`, `f-ant-a f-ant-${l}`) +
      bildTeil(`antenne-${l}-b-${farbe}`, `f-ant-b f-ant-${l}`)).join("") + "</g>") +
    (farbe === "gold" ? FRANZI_GLANZ_VERLAUF + franziGlanz(bildTeil(`koerper-${farbe}`) + (gross ? "" : t.arme.map((a) => bildTeil(`arm-${a}-${farbe}`)).join(""))) : "") +
    `<g class="f-augen">${bildTeil(`augen-${t.augen}`)}</g>` +
    (t.umdrehen ? `<g transform="translate(0 ${MUND_MITTE_Y * 2}) scale(1 -1)">${bildTeil(`mund-${t.mund}`)}</g>` : bildTeil(`mund-${t.mund}`)) +
    (s === "schlaf" ? '<g class="f-zzz" fill="#fff" stroke="#1e2a4a" stroke-width="3" paint-order="stroke" font-family="sans-serif" font-weight="800">' +
      '<text x="405" y="150" font-size="44">z</text><text x="440" y="112" font-size="30">z</text></g>' : "") +
    /* 6.9.59: gezeichnete Kleidung (512er-Ebenen wie Franzi); was noch nicht gezeichnet ist, bleibt die alte Zeichnung */
    ["brille", "hut", "extra"].map((teil) => {
      const name = sachen[teil] && FRANZI_KLEID_BILD[`${teil}-${sachen[teil]}`];
      if (name) return bildTeil(name);
      const alt = ({ brille: FRANZI_BRILLE, hut: FRANZI_HUT, extra: FRANZI_EXTRA })[teil][sachen[teil]];
      return alt ? `<g transform="${FRANZI_ALT_MASS}">${alt}</g>` : "";
    }).join("") + (sachen.gitarre ? FRANZI_GITARRE(bildTeil) : "") + "</g></svg>";
  return knoten;
}

/* 6.9.62: kleine Franzi unten rechts auf Seiten ohne eigene Franzi (Musik, Filme, Wetter …) - mit Gefühl, optional
   Sprechblase oder Zeichen (🍿). tanzt = wippt im Takt (nur Stufe sparsam/hoch, per CSS). */
export function franziEcke(gesicht = "froh", { text = "", zeichen = "", tanzt = false, sachen = null } = {}) {
  return el("div", { class: "franzi-ecke" + (tanzt ? " tanzt" : ""), "aria-hidden": "true" },
    franzi(gesicht, "", sachen),
    zeichen ? el("span", { class: "fe-zeichen", text: zeichen }) : null,
    text ? el("div", { class: "fe-blase", text }) : null);
}

/* 6.8.12: Franzi bewegt sich nur alle 8 Sekunden kurz (blinzeln, im Schlaf atmen) - keine Daueranimation, der Pi 3 bleibt
   kühl. Nur sichtbare Franzis, nichts, solange die Seite verborgen ist.
   v9: Hat FRANZI_RUHE_MS niemand eine Taste gedrückt, steht sie ganz still - das Blinzeln war der größte Teil der Arbeit
   im Leerlauf. Die nächste Taste weckt sie wieder. */
const FRANZI_RUHE_MS = 30000;
if (typeof window !== "undefined" && !window.__ffFranziRegen) {
  let zuletzt = Date.now();
  window.addEventListener("keydown", () => { zuletzt = Date.now(); }, { capture: true, passive: true });
  window.__ffFranziRegen = setInterval(() => {
    const stufe = document.documentElement.dataset.animation || "sparsam";
    if (document.hidden || stufe !== "sparsam" || Date.now() - zuletzt > FRANZI_RUHE_MS) return;          /* aus = still, hoch = Dauer per CSS */
    const alle = [...document.querySelectorAll(".franzi")].filter((f) => f.getClientRects().length && f.checkVisibility?.({ visibilityProperty: true }) !== false);
    alle.forEach((f) => f.classList.add("f-regen"));
    if (alle.length) setTimeout(() => alle.forEach((f) => f.classList.remove("f-regen")), 1700);
  }, 8000);
}

/* Bereiche der Startseite. v9: acht feste Orte, sortiert nach dem, was man vorhat. Eltern können eine App in einen anderen
   Bereich legen (Feld "bereich"); geht das nicht oder steht dort ein alter Name (start, zimmer, netzwerk), gilt die Automatik.
   speicherbar = steht in der Auswahl der Eltern, katalog.py nimmt den Namen an (v9.0.2: auch Mein Tag, Familie und Ruhe). */
export const BEREICHE = [
  { id: "filme", name: "Videothek", symbol: "🎬", farbe: "#b0442f", speicherbar: true },
  { id: "musik", name: "Musik", symbol: "🎸", farbe: "#a8326b", speicherbar: true },
  { id: "spiele", name: "Spiele", symbol: "🎮", farbe: "#2f8a5e", speicherbar: true },
  { id: "lernen", name: "Lernen", symbol: "🎓", farbe: "#2f6db5", speicherbar: true },
  { id: "tag", name: "Mein Tag", symbol: "☀️", farbe: "#a8791c", speicherbar: true },
  { id: "familie", name: "Familie", symbol: "💌", farbe: "#8a4fc2", speicherbar: true },
  { id: "ruhe", name: "Ruhe", symbol: "🌙", farbe: "#3b4ba8", speicherbar: true },
  { id: "internet", name: "Internet", symbol: "🌐", farbe: "#1f7f8f", speicherbar: true },        /* 8.0.184: Browser und gespeicherte Seiten */
  { id: "retro", name: "Retro-Spiele", symbol: "🕹️", farbe: "#6b2fa8", speicherbar: true },      /* 8.1: eigene Seite, Kachel steht in Spiele */
  { id: "welt", name: "Franzis Welt", symbol: "🐾", farbe: "#1f7f8f" },                           /* Türen und Wohnung, keine App-Liste */
];
const ORT = { tag: ["spiel-meintag", "spiel-kalender", "spiel-wecker", "spiel-schule", "spiel-wetter", "spiel-aufgaben", "spiel-konto", "spiel-gestalten", "spiel-franzi"],
              familie: ["spiel-nachrichten", "spiel-fotoalbum", "spiel-hilfe", "spiel-radar", "familie"],
              ruhe: ["gute-nacht", "kinderwelten", "spiel-kinderwelten"], lernen: ["klassenkiste", "buecher", "spiel-news"],
              musik: ["archiv-musik", "spiel-musikstudio", "spiel-bassabenteuer", "spiel-karaoke", "spiel-lieder"], internet: ["spiel-browser"] };
export const NETZWERK_IDS = ["klassenkiste", "kinderwelten", "spiel-schule", "spiel-kinderwelten", "spiel-detektiv", "spiel-radar"];   /* 8.0.209: Projekte der Familienfabrik */
export function bereichVon(app) {
  if (app.typ === "konsole" || app.typ === "retro") return "retro";
  const eigen = app.bereich === "medien" ? "filme" : app.bereich;
  if (eigen && eigen !== "retro" && BEREICHE.some((b) => b.id === eigen && b.speicherbar)) return eigen;
  for (const [ort, ids] of Object.entries(ORT)) if (ids.includes(app.id)) return ort;
  if (app.typ === "hoerbuch") return "ruhe";
  if (app.typ === "youtube" || app.typ === "video" || app.id === "plex") return "filme";
  if (app.typ === "web" && /^https?:\/\//.test(app.start || "")) return "internet";              /* 8.0.184: gespeicherte Seiten */
  if (app.lernen) return "lernen";
  return "spiele";
}
