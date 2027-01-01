/* 9.3.2: Sucht Texte, die sich zu wenig von ihrem einfarbigen Grund abheben (unter 4,5 : 1, große Schrift unter 3 : 1). Liefert eine Liste von Sätzen. */
() => {
  const zahl = (c) => { const m = (c.match(/[\d.]+/g) || []).map(Number), k = c.startsWith("color(") ? 255 : 1; return { f: m.slice(0, 3).map((x) => x * k), a: m.length > 3 ? m[3] : 1 }; };
  const hell = (f) => { const [r, g, b] = f.map((x) => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const ueber = (oben, a, unten) => oben.map((x, i) => x * a + unten[i] * (1 - a));
  const aus = new Set(), gang = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = gang.nextNode(); n; n = gang.nextNode()) {
    const text = n.data.trim(), e = n.parentElement;
    if (!/[\wäöüß]/i.test(text) || !e || !e.getClientRects().length || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) || e.closest("option, svg, :disabled, [aria-hidden=true], .aus, .eh-aus")) continue;
    const s = getComputedStyle(e), schichten = [];
    let deck = 1, bunt = false;
    for (let k = e; k; k = k.parentElement) {
      const t = getComputedStyle(k), g = zahl(t.backgroundColor);
      if (t.backgroundImage !== "none") { bunt = true; break; }
      deck *= +t.opacity;
      if (g.a > 0) schichten.push(g);
      if (g.a === 1) break;
    }
    if (bunt || s.webkitTextFillColor === "rgba(0, 0, 0, 0)" || s.backgroundClip === "text") continue;
    let grund = [255, 255, 255];
    for (const g of schichten.reverse()) grund = ueber(g.f, g.a, grund);
    const f = zahl(s.color), vorn = ueber(f.f, f.a * deck, grund), a = hell(vorn), b = hell(grund);
    const wert = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05), px = parseFloat(s.fontSize), gross = px >= 24 || (px >= 18.6 && +s.fontWeight >= 700);
    if (wert < (gross ? 3 : 4.5) - 0.05) aus.add(`${wert.toFixed(1)}: „${text.slice(0, 40)}“ in ${e.tagName.toLowerCase()}.${[...e.classList].join(".")} < ${e.parentElement?.className || ""}`);
  }
  return [...aus];
}
