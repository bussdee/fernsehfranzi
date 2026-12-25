/* FernsehFranzi 9.0.6 - Diamanten auf der Startseite: Marke oben („💎 12“, OK zeigt „Verdienen“), eine kleine Feier, wenn neue
 * dazukommen (auch mitten im Spiel, ohne Tasten wegzunehmen), und die Karte „Meine Diamanten“ in der Seitenspalte.
 * Der Stand kommt mit dem Status (alle 2 s). Gebucht wird nur auf dem Server. */
import { el } from "./gemeinsam.js";
import { zeile } from "./bausteine.js";
import { ton } from "./spiele/kern.js";

export const FEIER_MS = 4200;
const STEINE = 7;
let stand = null, uhr = 0;                                    /* stand: letzter Status; null = noch keiner da */

export const diamantenStand = () => stand;

/** Bei jedem Status aufrufen. d = {stand, verdient, heute, grund, ziel} oder null; leise = nachts und bei Sperre: ohne Feier */
export function diamantenZeigen(d, { leise = false } = {}) {
  const alt = stand, marke = document.getElementById("dia-marke");
  if (marke && marke.hidden === Boolean(d)) marke.hidden = !d;
  stand = d || null;
  if (!d) return;
  const text = String(d.stand), zahl = marke?.querySelector("span");
  if (zahl && zahl.textContent !== text) zahl.textContent = text;
  if (!alt || JSON.stringify(alt) !== JSON.stringify(d)) window.dispatchEvent(new Event("ff-diamanten"));
  if (alt && d.verdient > alt.verdient && !leise) feier(d.verdient - alt.verdient, d);
}

/** „+2 💎 – Bass geübt“ oben in der Mitte. Liegt über allem, nimmt aber keine Taste und keinen Klick weg. */
export function feier(n, d) {
  document.getElementById("dia-feier")?.remove();
  clearTimeout(uhr);
  const z = d.ziel;
  const unten = !z ? `Du hast jetzt ${d.stand}` : z.fehlt > 0 ? `Noch ${z.fehlt} bis: ${z.symbol} ${z.name}` : `Geschafft! Genug für: ${z.symbol} ${z.name}`;
  const k = el("div", { id: "dia-feier", role: "status" },
    el("div", { class: "df-steine", "aria-hidden": "true" }, ...Array.from({ length: STEINE }, (_, i) => el("i", { text: "💎", style: `--i:${i - (STEINE - 1) / 2}` }))),
    el("b", { class: "df-zahl", text: `+${n} 💎` }),
    el("div", { class: "df-text" }, el("span", { text: d.grund || "Super gemacht!" }), el("small", { text: unten })),
    z ? el("div", { class: "dk-balken" }, el("i", { style: `width:${anteil(z)}%` })) : null);
  document.body.append(k);
  ton("sieg");                                                /* bleibt still, solange ein Mikro-Spiel zuhört */
  uhr = setTimeout(() => k.remove(), FEIER_MS);
}
const anteil = (z) => Math.min(100, Math.round((z.hat / Math.max(1, z.preis)) * 100));

/** Zeilen der Karte: Stand, Sparziel mit Balken und was als Nächstes etwas bringt (Lernen und Bass zuerst). */
export function diamantenKarte(d, naechstes = []) {
  if (!d) return [];
  const z = d.ziel;
  return [el("h3", { text: "Meine Diamanten" }),
    zeile("💎", d.heute ? `Gesammelt · heute +${d.heute}` : "Gesammelt", String(d.stand), d.heute ? "bald" : ""),
    z ? el("div", { class: "dk-ziel" }, zeile(z.symbol, z.name, z.fehlt > 0 ? `noch ${z.fehlt}` : "geschafft!", z.fehlt > 0 ? "" : "bald"),
      el("div", { class: "dk-balken" }, el("i", { style: `width:${anteil(z)}%` }))) : null,
    ...naechstes.map((x) => zeile(x.symbol, x.text, `+${x.dia}`))];
}
