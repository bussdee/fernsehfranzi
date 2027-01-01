/* FernsehFranzi 10.0 - lebendiger Hintergrund der Startseite, nur in der Stufe „Hoch“ (Pi 5, PC).
 *
 * Passend zu Jahreszeit und Uhrzeit schweben Schneeflocken, Blütenblätter, Samen, Blätter oder Glühwürmchen hinter den Kacheln.
 * Zwei Tiefen ergeben etwas Räumlichkeit; beim Blättern weht alles ein Stück mit. Start.js lädt diese Datei auf dem Pi 3 gar
 * nicht erst. Liegt eine Seite darüber oder ist der Fernseher gesperrt, steht die Uhr still.
 */
const ARTEN = {
  schnee: { zahl: 80, farben: ["#ffffff", "#dceaff"], faellt: 34, weht: 16, g: [2, 6] },
  blueten: { zahl: 34, farben: ["#ffc2dc", "#ff9ec7", "#fff0f6"], faellt: 26, weht: 34, g: [6, 11], blatt: true },
  samen: { zahl: 36, farben: ["#fff6c8", "#ffffff"], faellt: -9, weht: 24, g: [2, 4.5] },
  blaetter: { zahl: 30, farben: ["#f0803c", "#e0a030", "#c8502c", "#d8c040"], faellt: 38, weht: 42, g: [8, 14], blatt: true },
  leuchten: { zahl: 34, farben: ["#ffe98a", "#d8ff9a"], faellt: 0, weht: 20, g: [3, 5.5], glimmt: true },
};
/** Was zur Zeit passt: Winter Schnee, Frühling Blüten, Sommer Samen und abends Glühwürmchen, Herbst Blätter */
export function artFuer(d) {
  const m = d.getMonth(), abend = d.getHours() >= 19 || d.getHours() < 6;
  if (m === 11 || m < 2) return "schnee";
  if (m < 5) return "blueten";
  if (m < 8) return abend ? "leuchten" : "samen";
  return "blaetter";
}
export function lebendig(ruht = () => false) {
  const c = document.createElement("canvas"), g = c.getContext("2d");
  c.id = "lebendig"; c.setAttribute("aria-hidden", "true");
  (document.querySelector("main.b-wurzel") || document.body).prepend(c);              /* hinter den Kacheln, vor der Hintergrundfarbe */
  let B = 0, H = 0, M = 1, teile = [], art = null, bilder = [], id = 0, vorher = 0, wind = 0, aus = false, leer = false;
  const r = (a, b) => a + Math.random() * (b - a);
  const neu = (i, ueberall) => {
    const nah = i % 3 === 0, gr = r(...art.g) * (nah ? 1.5 : 1);
    return { x: r(0, B), y: ueberall ? r(0, H) : art.faellt < 0 ? H + 20 : -20, g: gr, v: art.faellt * r(.7, 1.3) * (nah ? 1.5 : 1), p: r(0, 6.3), s: r(.4, 1.1), d: r(0, 6.3), b: bilder[i % bilder.length], a: nah ? .8 : .45, nah };
  };
  function malen(farbe) {                                                            /* jede Farbe einmal, danach nur kopieren */
    const b = document.createElement("canvas"), k = b.getContext("2d"); b.width = b.height = 64; k.translate(32, 32);
    if (art.blatt) { k.fillStyle = farbe; k.beginPath(); k.moveTo(-28, 0); k.quadraticCurveTo(-4, -24, 28, 0); k.quadraticCurveTo(-4, 20, -28, 0); k.fill(); k.strokeStyle = "rgba(90,30,20,.35)"; k.lineWidth = 3; k.beginPath(); k.moveTo(-26, 0); k.quadraticCurveTo(0, -4, 24, 0); k.stroke(); }
    else { const v = k.createRadialGradient(0, 0, 0, 0, 0, 30); v.addColorStop(0, farbe); v.addColorStop(art.glimmt ? .18 : .5, farbe); v.addColorStop(1, farbe + "00"); k.fillStyle = v; k.fillRect(-32, -32, 64, 64); }
    return b;
  }
  function einrichten() {
    M = Math.min(1, 1920 / innerWidth); B = innerWidth; H = innerHeight; c.width = B * M; c.height = H * M;
    art = ARTEN[artFuer(new Date())]; bilder = art.farben.map(malen); teile = Array.from({ length: art.zahl }, (_, i) => neu(i, true));
  }
  function bild(jetzt) {
    if (aus) return;
    id = requestAnimationFrame(bild);
    const dt = Math.min(.05, (jetzt - vorher) / 1000); vorher = jetzt;
    if (ruht()) { if (!leer) { leer = true; g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, c.width, c.height); } return; }
    leer = false; wind *= 1 - dt * 1.6;
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, c.width, c.height);
    teile.forEach((t, i) => {
      t.p += dt * t.s;
      t.x += (Math.sin(t.p) * art.weht + wind * (t.nah ? 1.6 : 1)) * dt; t.y += (t.v + (art.faellt ? 0 : Math.cos(t.p * .8) * 14)) * dt; t.d += dt * t.s * .9;
      if (t.y > H + 30 || t.y < -30) teile[i] = neu(i, false);
      if (t.x > B + 30) t.x = -25; else if (t.x < -30) t.x = B + 25;
      const a = art.glimmt ? t.a * (.35 + .65 * Math.max(0, Math.sin(t.p * 1.7))) : t.a, f = t.g * (art.glimmt ? 3.4 : 1) / 32 * M;
      g.globalAlpha = a;
      const co = art.blatt ? Math.cos(t.d) * f : f, si = art.blatt ? Math.sin(t.d) * f : 0;
      g.setTransform(co, si, -si * (art.blatt ? .7 : 1), co * (art.blatt ? .4 + .6 * Math.abs(Math.cos(t.p)) : 1), t.x * M, t.y * M);
      g.drawImage(t.b, -32, -32);
    });
    g.globalAlpha = 1;
  }
  const stoss = (e) => { if (e.key === "ArrowRight") wind = Math.max(-260, wind - 90); else if (e.key === "ArrowLeft") wind = Math.min(260, wind + 90); };
  addEventListener("keydown", stoss, { passive: true }); addEventListener("resize", einrichten);
  const wechsel = setInterval(() => { if (ARTEN[artFuer(new Date())] !== art) einrichten(); }, 600000);
  einrichten(); id = requestAnimationFrame((t) => { vorher = t; bild(t); });
  return () => { aus = true; cancelAnimationFrame(id); clearInterval(wechsel); removeEventListener("keydown", stoss); removeEventListener("resize", einrichten); c.width = c.height = 0; c.remove(); };
}
