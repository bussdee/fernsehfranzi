/* FernsehFranzi 8.0.168 - Ausprobieren: jede TV-App im Elternbereich starten, dieselben Module wie am Fernseher.
 *
 * Beim Öffnen setzt der Server ein Probe-Cookie (/api/eltern/probe-start). Damit beantwortet der Heimnetz-Server die
 * Anfragen der App wie der Fernseher selbst. Was das Kind betrifft (Zeitkonto, Sterne, Highscores, Franzi, Nachrichten,
 * Gerät), wird nur bestätigt, nicht ausgeführt; Werke (Lieder, Aufnahmen, Bilder, Level) werden echt gespeichert.
 * Steuerung: Tastatur wie am Fernseher (Pfeile, Enter, Esc = STOP) oder die Tipp-Knöpfe unten. */
import { hole, sende, el, protokoll } from "./gemeinsam.js";
import { zeige, fehlerText, karte, hilfe } from "./eltern-helfer.js";

/* id, Symbol, Modul (wie SPIEL_INFO in start.js - ein Test vergleicht), Name, Gruppe */
export const PROBE_APPS = [
  ["spiel-huepfen", "🦘", "huepfen", "Franzi hüpft", "spiele"], ["spiel-labyrinth", "🏰", "labyrinth", "3D-Labyrinth", "spiele"],
  ["spiel-memory", "🧠", "memory", "Memory", "spiele"], ["spiel-vier", "🟡", "vier", "Vier in einer Reihe", "spiele"],
  ["spiel-puzzle", "🧩", "puzzle", "Schiebe-Puzzle", "spiele"], ["spiel-garten", "🌻", "garten", "Franzis Garten", "spiele"],
  ["spiel-zauberstift", "🪄", "zauberstift", "Der Zauberstift", "spiele"], ["spiel-insel", "⛵", "insel", "Franzis Inselreise", "spiele"], ["spiel-tierrettung", "🦊", "tierrettung", "Franzis Tierrettung", "spiele"],
  ["spiel-atelier", "🧵", "atelier", "Franzis Modeatelier", "kreativ"],
  ["spiel-keks", "🍪", "keks", "Keks-Wache", "spiele"], ["spiel-franzi", "🐾", "franzi", "Franzi (Haustier)", "spiele"],
  ["spiel-lieder", "🎹", "liedbastler", "Takte bauen", "kreativ"], ["spiel-malen", "🎨", "malen", "Malen", "kreativ"],
  ["spiel-musikstudio", "🎵", "musikstudio", "Mein Musikstudio", "kreativ"], ["spiel-bassabenteuer", "🎸", "bass-abenteuer", "Bass-Abenteuer", "kreativ"], ["spiel-karaoke", "🎤", "karaoke", "Karaoke", "kreativ"],
  ["spiel-gestalten", "🌈", "gestalten", "Gestalten", "kreativ"], ["spiel-fotoalbum", "🖼️", "fotoalbum", "Fotoalbum", "kreativ"],
  ["spiel-lernen", "🎓", "lernen", "Lernort", "lernen"], ["spiel-schule", "🏫", "schule", "Schule", "lernen"],
  ["spiel-kinderwelten", "📖", "kinderwelten", "Kinderwelten", "lernen"], ["spiel-wetter", "🌤️", "wetter", "Wetter", "lernen"],
  ["spiel-news", "📰", "news", "Nachrichten für Kinder", "lernen"], ["spiel-browser", "🌐", "browser", "Internet", "lernen"],
  ["spiel-meintag", "📋", "meintag", "Mein Tag", "alltag"], ["spiel-aufgaben", "⭐", "aufgaben", "Aufgaben", "alltag"], ["spiel-shop", "🛍️", "shop", "Shop", "alltag"],
  ["spiel-konto", "📊", "konto", "Mein Konto", "alltag"], ["spiel-wecker", "⏰", "wecker", "Wecker", "alltag"],
  ["spiel-schatzkiste", "🎁", "schatzkiste", "Meine Schatzkiste", "alltag"], ["spiel-fit", "👟", "fit", "Fit mit Franzi", "alltag"],
  ["spiel-nachrichten", "📨", "nachrichten", "Nachrichten", "alltag"],
  ["spiel-hilfe", "🆘", "hilfe", "Hilfe-Knopf", "alltag"],                     /* „Handys verbinden“ braucht den Fernseher selbst */
];
const GRUPPEN = [["spiele", "🎮 Spiele"], ["kreativ", "🎨 Kreativ"], ["lernen", "🎓 Lernen & Entdecken"], ["alltag", "📋 Alltag"]];

/* 8.0.230: kurze Beschreibung je App (eine Zeile auf der Kachel) */
const KURZ = {
  "spiel-huepfen": "Jump'n'Run, 8 Welten", "spiel-labyrinth": "Durch Gänge laufen", "spiel-memory": "Paare finden, auch im Dunkeln",
  "spiel-vier": "Gegen den Fernseher oder zu zweit", "spiel-puzzle": "Bild zusammenschieben", "spiel-franzi": "Füttern, spielen, Zimmer, Witze",
  "spiel-zauberstift": "Linien malen, Rätsel lösen", "spiel-insel": "Seekarte, Inseln, Schätze", "spiel-tierrettung": "Tiere suchen und pflegen", "spiel-atelier": "Stoffe malen, Kleider nähen",
  "spiel-garten": "Pflanzen, gießen, ernten", "spiel-keks": "Helfer aufstellen, Krabbler verscheuchen",
  "spiel-lieder": "Lieder bauen und aufnehmen", "spiel-malen": "Malen und speichern", "spiel-musikstudio": "Bass, Singen, Takte, Meine Musik", "spiel-bassabenteuer": "Missionen, Songs, Kinderlieder",
  "spiel-karaoke": "Mitsingen", "spiel-gestalten": "Farben und Formen", "spiel-fotoalbum": "Eure Fotos",
  "spiel-lernen": "Tagesrunde und Lernpfad", "spiel-schule": "Stundenplan und Hefte", "spiel-kinderwelten": "Geschichten",
  "spiel-wetter": "Wetter heute", "spiel-news": "Eure Nachrichten-Quellen", "spiel-browser": "Freigegebene Seiten",
  "spiel-meintag": "Routinen und Termine", "spiel-aufgaben": "Aufgaben mit Sternen", "spiel-konto": "Zeit, Diamanten, Sticker, Gutschein", "spiel-shop": "Filme, Musik, Hörbücher, Spiele",
  "spiel-wecker": "Wecker und Licht", "spiel-schatzkiste": "Päckchen, Zeitkapsel, Jahrbuch", "spiel-fit": "Bewegung und Regenbogen-Teller", "spiel-nachrichten": "Nachrichten von euch", "spiel-hilfe": "Hilfe rufen",
};

export function karteAusprobieren() {
  const suche = el("input", { type: "search", class: "eh-probe-suche", placeholder: "🔍 App suchen …", "aria-label": "App suchen" });
  const gruppen = GRUPPEN.map(([g, titel]) => {
    const apps = PROBE_APPS.filter((a) => a[4] === g);
    const kacheln = apps.map((a) => el("button", { type: "button", class: "eh-probe-app", "data-id": a[0], "data-gruppe": g, title: `${a[3]} ausprobieren`,
      onclick: () => appAusprobieren(a) },
      el("span", { class: "eh-probe-symbol", text: a[1] }),
      el("span", { class: "eh-probe-text" }, el("b", { text: a[3] }), el("small", { text: KURZ[a[0]] || "" }))));
    const anzahl = el("span", { class: "eh-probe-anzahl", text: String(apps.length) });
    return { g, kacheln, anzahl, knoten: el("div", { class: "eh-probe-gruppe" },
      el("h4", { class: "eh-hs-gruppe" }, `${titel} `, anzahl), el("div", { class: "eh-probe-raster" }, ...kacheln)) };
  });
  const leer = el("p", { class: "leise", text: "Keine App gefunden.", hidden: true });
  suche.addEventListener("input", () => {
    const q = suche.value.trim().toLowerCase();
    let gesamt = 0;
    for (const gr of gruppen) {
      let n = 0;
      for (const k of gr.kacheln) { const ok = !q || k.textContent.toLowerCase().includes(q); k.hidden = !ok; n += ok; }
      gr.knoten.hidden = !n; gr.anzahl.textContent = String(n); gesamt += n;
    }
    leer.hidden = gesamt > 0;
  });
  return karte("🎮 TV-Apps hier ausprobieren",
    hilfe("Startet jede App vom Fernseher hier im Browser – genau dieselbe App, mit euren Inhalten. Steuerung mit der Tastatur wie die " +
          "Fernbedienung (Pfeile, Enter = OK, Esc = STOP) oder mit den Knöpfen unten. Was ihr hier tut, zählt nicht für euer Kind: " +
          "keine Spielzeit, keine Sterne, keine Highscores, Franzi merkt nichts, es geht keine Nachricht raus. „Nachrichten“ zeigt nur Beispiele. Was ihr erschafft, " +
          "wird gespeichert (Lieder und Aufnahmen im Musikstudio, Bilder, Level) – das seht ihr danach auch am Fernseher."),
    suche, leer, ...gruppen.map((x) => x.knoten));
}

/* 9.0.8: Der ganze Fernseher zum Ansehen - dieselbe Startseite mit allen Kacheln in einem Rahmen. ``app`` öffnet gleich eine Kachel. */
const NUR_AM_TV = new Set(["desktop", "konsole", "web"]);
export const zumAnsehen = (typ) => !NUR_AM_TV.has(typ);
export function karteFernseher() {
  return karte("📺 Den Fernseher ansehen",
    hilfe("Zeigt den Fernseher eures Kindes mit allen Kacheln, auch den neuen. Ihr könnt überall hineinschauen, auch in der Sperrzeit. Es zählt keine Zeit, es wird nichts ausgeliehen und am Fernseher ändert sich nichts."),
    el("div", { class: "eh-reihe" }, el("button", { type: "button", class: "eh-knopf haupt", text: "▶ Fernseher ansehen", onclick: () => fernseherAnsehen() })));
}
export async function fernseherAnsehen(app = "", name = "") {
  try { await sende("/api/eltern/probe-start", {}); } catch (e) { zeige(fehlerText(e), true); return; }
  const rahmen = el("iframe", { class: "eh-tv-bild", title: "Fernseher-Ansicht", src: "/fernseher-ansicht" });
  const platz = el("div", { class: "eh-tv-platz" }, rahmen);
  let offen = true;
  const zu = () => {
    if (!offen) return;
    offen = false;
    document.removeEventListener("keydown", tasten, true); removeEventListener("resize", passend);
    schicht.remove();
    sende("/api/eltern/probe-ende", {}).catch(protokoll("/api/eltern/probe-ende"));
  };
  const taste = (key) => { const w = rahmen.contentWindow; w?.document?.dispatchEvent(new w.KeyboardEvent("keydown", { key, bubbles: true, cancelable: true })); };
  const tasten = (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || e.target?.closest?.(".eh-tv-zu")) return;
    e.preventDefault(); e.stopPropagation();
    taste(e.key);
  };
  const tipp = (text, t, titel) => { const b = el("button", { type: "button", class: "eh-spieltest-knopf", text, title: titel });
    b.addEventListener("pointerdown", (e) => { e.preventDefault(); taste(t); }); return b; };
  const schicht = el("div", { class: "eh-probe eh-tv", role: "dialog", "aria-label": name ? `${name} ansehen` : "Fernseher ansehen" }, platz,
    el("div", { class: "eh-spieltest-leiste eh-probe-leiste" }, el("span", { class: "eh-probe-marke", text: "👀 Nur zum Ansehen" }),
      tipp("◀", "ArrowLeft", "links"), tipp("▲", "ArrowUp", "hoch"), tipp("▼", "ArrowDown", "runter"), tipp("▶", "ArrowRight", "rechts"),
      tipp("OK", "Enter", "OK"), tipp("STOP", "Escape", "zurück (STOP)"),
      el("button", { type: "button", class: "eh-spieltest-knopf eh-tv-zu", text: "✖ Schließen", title: "Ansicht schließen", onclick: zu })));
  const passend = () => { const m = Math.min(platz.clientWidth / 1280, platz.clientHeight / 720); rahmen.style.transform = `translate(-50%, -50%) scale(${m})`; };
  document.body.append(schicht);
  passend();
  addEventListener("resize", passend);
  document.addEventListener("keydown", tasten, true);
  if (!app) return;
  for (let i = 0; i < 100 && offen; i++) {                                     /* bis die Kacheln da sind, höchstens 20 s */
    const tv = rahmen.contentWindow?.FernsehFranzi;
    if (tv?.startMs) { if (!tv.oeffneApp(app)) zeige(`${name || "Diese Kachel"} ist am Fernseher gerade nicht zu sehen.`, true); return; }
    await new Promise((f) => setTimeout(f, 200));
  }
}

const MIT_BAUSTEINEN = new Set(["spiel-nachrichten"]);
export async function appAusprobieren([id, symbol, modul, name]) {
  try { await sende("/api/eltern/probe-start", {}); } catch (e) { zeige(fehlerText(e), true); return; }
  /* v9: Seiten aus den Bausteinen messen in rem der Bildbreite; das gilt nur, solange der Probelauf die Eltern-Seite verdeckt */
  const maass = MIT_BAUSTEINEN.has(id) ? el("link", { rel: "stylesheet", href: "/css/bausteine.css" }) : null;
  const wurzel = document.documentElement.style;
  if (maass) wurzel.fontSize = "min(calc(100vw / 192), calc((100vh - 60px) / 108))";             /* unten liegt die Leiste */
  if (maass) await new Promise((fertig) => { maass.onload = maass.onerror = fertig; document.head.append(maass); });
  let spiel = null, offen = true;
  const buehne = el("section", { class: "overlay eh-probe-buehne" },
    el("div", { class: "overlay-kopf" }, el("h2", { text: `${symbol} ${name}` })),
    el("div", { class: "overlay-inhalt laedt" }, el("p", { class: "leise", text: "Einen Moment …" })));
  const zu = () => {
    if (!offen) return;
    offen = false;
    try { spiel?.schliesse?.(); } catch (_) { /* weiter */ }
    document.removeEventListener("keydown", tasten, true);
    schicht.remove();
    maass?.remove();
    if (maass) wurzel.fontSize = "";
    sende("/api/eltern/probe-ende", {}).catch(protokoll("/api/eltern/probe-ende"));
  };
  const taste = (t) => { if (!spiel?.taste?.(t) && (t === "Escape" || t === "Backspace")) zu(); };
  const tasten = (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const feld = e.target?.closest?.("input, textarea, [contenteditable]");
    if (feld && !e.key.startsWith("Arrow") && e.key !== "Escape") return;      /* Namen tippen (z. B. Tonstudio) bleibt möglich */
    if (e.key.startsWith("Arrow") || [" ", "Enter", "Escape", "Backspace", "Tab"].includes(e.key) || /^[0-9]$/.test(e.key)) e.preventDefault();
    e.stopPropagation();
    taste(e.key);
  };
  const tipp = (text, t, titel) => { const b = el("button", { type: "button", class: "eh-spieltest-knopf", text, title: titel });
    b.addEventListener("pointerdown", (e) => { e.preventDefault(); taste(t); }); return b; };
  const schicht = el("div", { class: "eh-probe", role: "dialog", "aria-label": `${name} ausprobieren` }, buehne,
    el("div", { class: "eh-spieltest-leiste eh-probe-leiste" },
      el("span", { class: "eh-probe-marke", text: "🧪 Probelauf – zählt nicht für euer Kind" }),
      tipp("◀", "ArrowLeft", "links"), tipp("▲", "ArrowUp", "hoch"), tipp("▼", "ArrowDown", "runter"), tipp("▶", "ArrowRight", "rechts"),
      tipp("OK", "Enter", "OK"), tipp("STOP", "Escape", "zurück (STOP)"),
      el("button", { type: "button", class: "eh-spieltest-knopf", text: "✖ Schließen", title: "Ausprobieren beenden", onclick: zu })));
  document.body.append(schicht);
  document.addEventListener("keydown", tasten, true);
  try {
    const m = (await import(`./spiele/${modul}.js`)).default;
    if (!offen) return;
    buehne.replaceChildren();
    spiel = m.oeffne(buehne, { hinweis: (t) => zeige(t), sende, hole, schliessen: zu, diashow: zu });
  } catch (e) {
    console.error("Ausprobieren:", id, e);
    buehne.replaceChildren(el("p", { class: "eh-hilfe", text: `⚠️ ${name} ließ sich nicht starten: ${e.message}` }));
  }
}
