/* FernsehFranzi 9.3.2 - Silvester: Am 31.12. zählt ab 12 Uhr ein Countdown bis Mitternacht.
 *
 *   ab 12:00     Band auf der Startseite (Stunden, Minuten, Sekunden); über Bildschirmschoner und Nachtruhe eine kleine Zeile
 *   ab 23:59     die letzte Minute groß über der Startseite; läuft gerade ein Film oder Spiel, nur klein unten
 *   ab 00:00     Feuerwerk und Glückwunsch bis 00:02, über Film und Spiel nur 12 s und durchsichtig
 *
 * Eine Taste schließt die große Ansicht. Bei Nachtruhe bleibt alles stumm, ein schwarzer Bildschirm bleibt schwarz.
 */
import { el, franzi } from "./gemeinsam.js";
import { ton } from "./spiele/kern.js";

const S = 1000, MIN = 60 * S, STD = 60 * MIN;
const AB_STUNDE = 12, GROSS_MS = MIN, FEIER_MS = 2 * MIN, FEIER_KURZ_MS = 12 * S;

/** Welcher Abschnitt gilt gerade? {art: "warten" | "gross" | "feier", rest, jahr} oder null; rest in ms bis (oder seit) Mitternacht */
export function silvesterStand(jetzt) {
  if (jetzt.getMonth() === 11 && jetzt.getDate() === 31 && jetzt.getHours() >= AB_STUNDE) {
    const rest = new Date(jetzt.getFullYear() + 1, 0, 1) - jetzt;
    return { art: rest <= GROSS_MS ? "gross" : "warten", rest, jahr: jetzt.getFullYear() + 1 };
  }
  const seit = jetzt - new Date(jetzt.getFullYear(), 0, 1);
  return seit < FEIER_MS ? { art: "feier", rest: seit, jahr: jetzt.getFullYear() } : null;
}

/* ------------------------------------------------ Feuerwerk: je Rakete eine Kugel aus Funken, die fällt und verblasst */
const FARBEN = ["#ffd35c", "#ff7a6b", "#7fd8ff", "#b69bff", "#8ff0a4", "#ffffff"];
export function feuerwerk(box, knall) {
  const stufe = document.documentElement.dataset.animation || "sparsam";
  const canvas = el("canvas", { class: "sv-feuerwerk", "aria-hidden": "true" });
  box.prepend(canvas);
  if (stufe === "aus") return () => canvas.remove();
  const B = stufe === "hoch" ? 1280 : 800, H = Math.round(B * 9 / 16), takt = stufe === "hoch" ? 33 : 50, funken = stufe === "hoch" ? 70 : 36;
  canvas.width = B; canvas.height = H;
  const g = canvas.getContext("2d");
  let raketen = [], teile = [], naechste = 0, alt = performance.now(), id = 0, zu = false;
  const zeichne = (jetzt) => {
    if (zu) return;
    id = requestAnimationFrame(zeichne);
    if (jetzt - alt < takt) return;
    const dt = Math.min(0.1, (jetzt - alt) / 1000); alt = jetzt;
    g.globalCompositeOperation = "destination-out"; g.globalAlpha = 1; g.fillStyle = "rgba(0,0,0,.22)"; g.fillRect(0, 0, B, H);
    g.globalCompositeOperation = "source-over";
    if (jetzt > naechste && raketen.length < 3) {
      naechste = jetzt + 450 + Math.random() * 700;
      raketen.push({ x: B * (0.12 + Math.random() * 0.76), y: H, ziel: H * (0.12 + Math.random() * 0.3), farbe: FARBEN[Math.floor(Math.random() * FARBEN.length)] });
    }
    for (const r of raketen) {
      r.y -= H * 0.9 * dt;
      g.fillStyle = "#ffe9b0"; g.fillRect(r.x - 2, r.y, 4, 10);
      if (r.y > r.ziel) continue;
      r.fertig = true; knall?.();
      for (let i = 0; i < funken; i++) {
        const w = (i / funken) * 6.283, v = H * (0.16 + Math.random() * 0.26);
        teile.push({ x: r.x, y: r.y, vx: Math.cos(w) * v, vy: Math.sin(w) * v, leben: 1, dauer: 1 + Math.random() * 0.6, farbe: Math.random() < 0.2 ? "#ffffff" : r.farbe });
      }
    }
    raketen = raketen.filter((r) => !r.fertig);
    for (const t of teile) {
      t.leben -= dt / t.dauer; t.vx *= 0.97; t.vy = t.vy * 0.97 + H * 0.24 * dt; t.x += t.vx * dt; t.y += t.vy * dt;
      if (t.leben <= 0) continue;
      g.globalAlpha = Math.min(1, t.leben * 1.6); g.fillStyle = t.farbe;
      g.beginPath(); g.arc(t.x, t.y, 1.2 + 2.6 * t.leben, 0, 6.283); g.fill();
    }
    teile = teile.filter((t) => t.leben > 0);
  };
  id = requestAnimationFrame(zeichne);
  return () => { zu = true; cancelAnimationFrame(id); canvas.width = canvas.height = 0; canvas.remove(); };
}

/* ------------------------------------------------ Anzeige */
const zwei = (n) => String(n).padStart(2, "0");
const setze = (k, text) => { if (k.textContent !== text) k.textContent = text; };

/** lage() -> {offen: App über der Startseite, schoner, gesperrt, auszeit, schwarz, wartung}: was der Fernseher gerade zeigt */
export function silvesterStarten(lage) {
  const zahl = (name) => { const b = el("b", { text: "00" }); return [b, el("span", { class: "sv-teil" }, b, el("small", { text: name }))]; };
  const [h, hBox] = zahl("Stunden"), [m, mBox] = zahl("Minuten"), [s, sBox] = zahl("Sekunden");
  const band = el("div", { id: "silvester", role: "timer", hidden: true },
    el("span", { class: "sv-satz", text: "Noch bis zum großen Knall" }), el("span", { class: "sv-zahlen" }, hBox, mBox, sBox));
  document.querySelector("main.b-wurzel").append(band);
  let klein = null, gross = null, wegFuer = "", feuer = null, letzte = -1, uhr = 0;

  const kleinWeg = () => { klein?.remove(); klein = null; };
  const grossWeg = () => { feuer?.(); feuer = null; gross?.remove(); gross = null; removeEventListener("keydown", taste, true); };
  function taste(e) {
    if (/^F1[56]$/.test(e.code)) return;                       /* Marken des Joypads, keine Tasten */
    e.preventDefault(); e.stopImmediatePropagation();
    wegFuer = gross.dataset.art; grossWeg(); zeigen();
  }
  const zeileKlein = (text) => {
    if (!klein) { klein = el("div", { id: "silvester-klein", role: "timer" }); document.body.append(klein); }
    setze(klein, text);
  };
  const grossBauen = (st, durchsichtig) => {
    const art = durchsichtig ? "kurz" : st.art;
    if (gross?.dataset.art === art) return;
    grossWeg();
    gross = el("section", { id: "silvester-gross", "data-art": art });
    if (st.art === "gross") gross.append(el("div", { class: "sv-oben", text: "Gleich ist es so weit!" }), el("div", { class: "sv-riesig" }), el("div", { class: "sv-unten", text: "Zähl laut mit!" }));
    else {
      const gruss = [el("div", { class: "sv-oben", text: "Frohes neues Jahr!" }), el("div", { class: "sv-jahr", text: String(st.jahr) })];
      gross.append(...(durchsichtig ? [el("div", { class: "sv-karte" }, ...gruss)] : [...gruss, franzi("jubel", "sv-franzi")]));      /* über Spiel und Film auf einer eigenen Fläche */
    }
    document.body.append(gross);
    if (!durchsichtig) addEventListener("keydown", taste, true);
  };

  function zeigen() {
    const st = silvesterStand(new Date()), l = lage();
    const ruhe = !st || document.hidden || l.schwarz || l.wartung;
    const app = l.offen && !l.schoner && !l.gesperrt;
    const leise = l.gesperrt || Boolean(l.schoner);
    const sek = st ? Math.ceil(st.rest / S) : 0;
    band.hidden = ruhe || st.art === "feier" || app;
    if (!band.hidden) { setze(h, zwei(Math.floor(sek / 3600))); setze(m, zwei(Math.floor(sek / 60) % 60)); setze(s, zwei(sek % 60)); }
    const alsGross = !ruhe && !app && st.art !== "warten" && wegFuer !== st.art;
    const alsKurz = !ruhe && app && st.art === "feier" && st.rest < FEIER_KURZ_MS;
    if (alsGross || alsKurz) {
      grossBauen(st, alsKurz);
      if (st.art === "gross") {
        setze(gross.querySelector(".sv-riesig"), String(sek));
        if (sek !== letzte && sek <= 10 && !leise) ton("glocke");
      } else if (!feuer) {
        feuer = feuerwerk(gross, leise ? null : () => ton("knall"));
        if (!leise) ton("sieg");
      }
    } else if (gross) grossWeg();
    letzte = sek;
    /* klein: über Schoner und Nachtruhe den ganzen Nachmittag, über Film und Spiel nur in der letzten Minute */
    const satz = sek > 60 ? `Noch ${Math.floor(sek / 3600)}:${zwei(Math.floor(sek / 60) % 60)}:${zwei(sek % 60)} bis zum großen Knall` : `Noch ${sek} ${sek === 1 ? "Sekunde" : "Sekunden"} bis zum großen Knall`;
    if (!ruhe && !gross && !l.auszeit && st.art !== "feier" && (leise || (app && st.art === "gross"))) zeileKlein(satz);
    else kleinWeg();
    clearTimeout(uhr);
    /* außerhalb der Zeit nur einmal je Minute nachsehen */
    uhr = setTimeout(zeigen, st ? S + 5 - (Date.now() % S) : MIN + 5 - (Date.now() % MIN));
  }
  zeigen();
  document.addEventListener("visibilitychange", zeigen);
  return zeigen;
}
