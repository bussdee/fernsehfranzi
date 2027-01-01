/* FernsehFranzi 9.3 - Franzis Band-Tournee: Aus jedem gespielten Song wird ein Konzert, aus zwölf vollen Orten eine Reise vom Kinderzimmer ins Stadion.
 * Server: tournee.py (Fans, Orte, höchstens ein neuer Ort am Tag). Das Bild ist ein festes Bild (web/bilder/spiele/tournee), bewegt wird nur der Bus. */
import { el, protokoll, stufe } from "../gemeinsam.js";
import { ton } from "./kern.js";
import { andenkenKarte } from "./spielstand.js";
import { dingBild } from "./dinge.js";

const BILD = "/bilder/spiele/tournee/";
/* Lage auf der Karte in Prozent und das Zeichen des Orts (unsere eigene Bilderschrift) */
const LAGE = { zimmer: [12.5, 77.5, "🧸"], garage: [29, 77, "🚗"], schulhof: [46.5, 79, "🏡"], geburtstag: [64, 76, "🎂"], strand: [90, 61, "🏖️"], park: [70, 51, "🌳"],
  zirkus: [51, 48.5, "🎪"], burg: [31, 52, "🏰"], vulkan: [8.2, 34, "🌋"], fernsehen: [27, 23.5, "📺"], weltraum: [54, 20.5, "🚀"], stadion: [83, 23, ""] };
const ANDENKEN = { 3: "moebel-tourkoffer", 6: "moebel-bandposter", 9: "moebel-goldplatte", 12: "moebel-tourbus" };
const TIERE = ["🐻", "🐱", "🐰", "🦊", "🐼", "🐸", "🦁", "🐵", "🐧", "🦄", "🐶", "🐷", "🐭", "🦉"];
const HOCH = 720 / 620;                                          /* vom Bild ist unten ein Streifen Wiese weggeschnitten, dort steht die Tafel */
const zahl = (n) => Number(n).toLocaleString("de-DE");

/** Untertitel der Menükarte */
export async function tourKurz(api) {
  try {
    const t = await api.hole("/api/tournee"), o = t.orte[t.ort];
    return o ? { unter: `${o.name}: ${zahl(t.hier)} von ${zahl(t.noetig)} Fans`, anteil: t.hier / t.noetig } : { unter: `Geschafft! ${zahl(t.gesamt)} Fans` };
  } catch (e) { protokoll("/api/tournee")(e); return null; }
}

/** Publikum: je voller der Ort, desto mehr Köpfe. anteil 0..1 */
function publikum(anteil, plaetze = 14) {
  const n = Math.max(1, Math.round(Math.min(1, anteil) * plaetze));
  return el("div", { class: "to-publikum", "aria-hidden": "true" }, ...Array.from({ length: plaetze }, (_, i) => el("span", { class: i < n ? "da" : "", text: i < n ? TIERE[i % TIERE.length] : "" })));
}

/** Zeile auf der Ergebnisseite: so viele Fans hat dieses Konzert gebracht. Rückgabe {zeile, stand (Versprechen: neuer Stand oder null)} */
export function konzertZeile(api, m, e) {
  const zeile = el("div", { class: "to-zeile", hidden: true });
  const anzahl = Math.max(1, e.schlaege.filter((x) => x.spielen).length);
  const stand = api.sende("/api/tournee/konzert", { song: String(m.linie || m.nr || m.titel), treffer: Math.max(0, Math.min(anzahl, e.treffer)), anzahl }).then((t) => {
    if (!Array.isArray(t?.orte) || t.fans === undefined) return null;
    const vorher = t.geschafft !== null, ort = t.orte[vorher ? t.geschafft : Math.min(t.ort, t.orte.length - 1)];
    const anteil = vorher || !t.noetig ? 1 : t.hier / t.noetig;
    zeile.replaceChildren(el("b", { text: `🚌 +${zahl(t.fans)} Fans` }), publikum(anteil, 10),
      el("span", { text: vorher ? (t.ort >= t.orte.length ? "Du hast das große Stadion gerockt!" : `${ort.name} ist ausverkauft! Weiter geht es: ${t.orte[t.ort].name}`)
        : !t.noetig ? "Alle Orte gerockt!" : t.morgen ? `${ort.name} ist ausverkauft! Morgen fährt der Bus weiter.` : `${ort.name}: ${zahl(t.hier)} von ${zahl(t.noetig)}` }));
    zeile.classList.toggle("voll", vorher);
    zeile.hidden = false;
    if (vorher) ton("sieg");
    andenkenKarte(t.neu);
    return t;
  }).catch((f) => { protokoll("/api/tournee/konzert")(f); return null; });
  return { zeile, stand };
}

/** Die Landkarte. Rückgabe {knoten, taste, zeige} oder null, wenn der Server gerade nicht antwortet. */
export async function tourSeite(api, { stand = null, spielen }) {
  let t = stand;
  if (!t) try { t = await api.hole("/api/tournee"); } catch (e) { protokoll("/api/tournee")(e); return null; }
  if (!Array.isArray(t?.orte)) return null;
  const letzter = t.orte.length - 1, hier = Math.min(t.ort, letzter);
  let wahl = hier;
  const orte = t.orte.map((o, i) => {
    const [x, y, zeichen] = LAGE[o.id];
    const k = el("button", { type: "button", tabindex: "-1", class: "to-ort" + (o.da ? " da" : i === t.ort ? " jetzt" : " zu") + (o.id === "stadion" ? " stadion" : ""), "data-ort": o.id, style: `left:${x}%;top:${y * HOCH}%` },
      o.id === "stadion" ? el("img", { src: BILD + "stadion.png", alt: "" }) : el("span", { text: zeichen }), o.da ? el("i", { text: "⭐" }) : null);
    k.addEventListener("click", () => { if (wahl === i) spielen(); else { wahl = i; zeige(); } });
    return k;
  });
  const [bx, by] = LAGE[t.orte[hier].id], [vx, vy] = LAGE[t.orte[Math.max(0, hier - (stand?.geschafft !== null && stand ? 1 : 0))].id];
  const bus = el("div", { class: "to-bus", text: "🚌", style: `left:${vx}%;top:${vy * HOCH}%` });
  const name = el("b"), satz = el("span"), leute = el("div"), fuss = el("small"), balken = el("i");
  const tafel = el("div", { class: "to-tafel" }, el("div", { class: "to-text" }, name, satz, el("span", { class: "to-balken" }, balken), fuss), leute);
  const knoten = el("div", { class: "to-karte gemalt" }, el("div", { class: "to-feld", style: `background-image:url(${BILD}karte.jpg)` }, ...orte, bus,
    el("div", { class: "to-kopf", text: `🎸 ${zahl(t.konzerte)} ${t.konzerte === 1 ? "Konzert" : "Konzerte"} · ${zahl(t.gesamt)} Fans` })), tafel);

  function zeige() {
    const o = t.orte[wahl], da = Boolean(o.da), jetzt = wahl === t.ort;
    orte.forEach((k, i) => k.classList.toggle("gewaehlt", i === wahl));
    const naechstes = Object.keys(ANDENKEN).map(Number).find((n) => n === wahl + 1);
    name.textContent = `${wahl + 1}. ${o.name}`;
    satz.textContent = da ? o.satz : jetzt ? "Hier spielt die Band gerade." : "Da will die Band noch hin!";
    const anteil = da ? 1 : jetzt ? t.hier / t.noetig : 0;
    balken.style.transform = `scaleX(${anteil})`;
    balken.parentElement.hidden = !da && !jetzt;
    fuss.textContent = da ? `Ausverkauft am ${new Date(o.da.tag + "T12:00").toLocaleDateString("de-DE", { day: "numeric", month: "long" })}`
      : jetzt ? (t.hier >= t.noetig ? "Ausverkauft! Morgen fährt der Bus nach dem ersten Song weiter." : `${zahl(t.hier)} von ${zahl(t.noetig)} Fans · Jeder Song bringt neue. OK: Konzert geben`)
        : `Spiel erst ${t.orte[t.ort].name} voll.` + (naechstes ? " Dort wartet ein Andenken!" : "");
    leute.replaceChildren(naechstes ? el("div", { class: "to-andenken" + (da ? " da" : "") }, dingBild(ANDENKEN[naechstes]), el("small", { text: da ? "Deins!" : "Andenken" })) : "", da || jetzt ? publikum(anteil) : "");
    if (wahl === hier && bus.style.left !== `${bx}%`) requestAnimationFrame(() => requestAnimationFrame(() => {
      if (stufe() !== "aus") bus.classList.add("faehrt");
      bus.style.left = `${bx}%`; bus.style.top = `${by * HOCH}%`;
    }));
  }
  return { knoten, zeige, taste(k) {
    if (k === "Enter" || k === " ") { spielen(); return true; }
    const um = { ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1, ArrowUp: 1 }[k];
    if (!um) return false;
    /* Die Straße schlängelt sich: links/rechts folgt dem Bild, oben/unten springt zum nächsten Ort in dieser Richtung */
    const [x, y] = LAGE[t.orte[wahl].id], quer = k === "ArrowLeft" || k === "ArrowRight", vor = k === "ArrowRight" || k === "ArrowDown" ? 1 : -1;
    let best = -1, wert = Infinity;
    t.orte.forEach((o, i) => {
      const dx = LAGE[o.id][0] - x, dy = (LAGE[o.id][1] - y) * .56, weit = (quer ? dx : dy) * vor, neben = Math.abs(quer ? dy : dx);
      if (i === wahl || weit <= 1.5 || (quer && neben > 11)) return;
      const w = weit + neben * (quer ? 2 : 1.2);
      if (w < wert) { wert = w; best = i; }
    });
    if (best >= 0) { wahl = best; zeige(); ton("bewegen"); }
    return true;
  } };
}
