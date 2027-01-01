/* 9.0.8: Sucht Texte, die nicht in ihren Knopf, ihr Feld oder ihre Karte passen. Liefert eine Liste von Sätzen. */
(wo) => {
  const aus = new Map(), wurzel = document.querySelector(wo || "body") || document.body, breite = innerWidth;
  const sichtbar = (e) => { const s = getComputedStyle(e); return s.visibility !== "hidden" && (!e.checkVisibility || e.checkVisibility()) && +s.opacity > 0.05 && e.getClientRects().length > 0; };
  const nenne = (e) => e.tagName.toLowerCase() + (e.id ? "#" + e.id : "") + [...e.classList].filter((k) => !/^(gewaehlt|an)$/.test(k)).slice(0, 3).map((k) => "." + k).join("");
  const kasten = (e) => {                                                   /* der nächste sichtbare Kasten um den Text */
    for (let k = e; k && k !== document.body; k = k.parentElement) {
      if (k instanceof SVGElement) return null;
      const s = getComputedStyle(k);
      if (s.display === "inline" || s.display === "contents") continue;
      if (/^(BUTTON|INPUT|SELECT|TEXTAREA)$/.test(k.tagName) || k.dataset.f !== undefined || (s.backgroundColor !== "rgba(0, 0, 0, 0)" && s.backgroundColor !== "transparent") || parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== "none" && parseFloat(s.borderLeftWidth) > 0) return k;
      if (/(auto|scroll)/.test(s.overflowY + s.overflowX)) return null;   /* rollt: darf länger sein */
    }
    return null;
  };
  const gang = document.createTreeWalker(wurzel, NodeFilter.SHOW_TEXT);
  for (let n = gang.nextNode(); n; n = gang.nextNode()) {
    const text = n.data.trim(), e = n.parentElement;
    if (text.length < 2 || !e || /^(SCRIPT|STYLE|OPTION|TITLE)$/.test(e.tagName) || !sichtbar(e) || e.closest("[aria-hidden=true], svg, #untertitel, #version")) continue;
    const b = document.createRange(); b.selectNodeContents(n);
    const t = b.getBoundingClientRect(); if (!t.width) continue;
    const s = getComputedStyle(e), kurz = `„${text.slice(0, 60)}“ in ${nenne(e)}`;
    for (let k = e, tief = 0; k && k !== document.body && tief < 4; k = k.parentElement, tief++) {      /* abgeschnitten */
      const c = getComputedStyle(k);
      if (/(auto|scroll)/.test(c.overflowX + c.overflowY)) break;
      if (c.overflowX === "hidden" && (c.textOverflow === "ellipsis" || k === e) && c.display !== "inline" && k.scrollWidth > k.clientWidth + 1 && t.right > k.getBoundingClientRect().right - parseFloat(c.paddingRight) + 1) { aus.set("gekürzt: " + kurz, 1); break; }
      if (/^\d+$/.test(c.webkitLineClamp) && k.scrollHeight > k.clientHeight + 4) { aus.set("gekürzt: " + kurz, 1); break; }
      const r = k.getBoundingClientRect();
      if (/(hidden|clip)/.test(c.overflowX + c.overflowY) && !k.hasAttribute("data-rollt") && (t.right > r.right + 2 || t.left < r.left - 2 || (t.bottom > r.bottom + t.height * 0.3 && k.children.length < 6))) { aus.set("abgeschnitten: " + kurz, 1); break; }
    }
    const k = kasten(e);
    if (k && k !== wurzel) {
      const r = k.getBoundingClientRect();
      if (r.width && (t.right > r.right + 1 || t.left < r.left - 1 || t.bottom > r.bottom + 3 || t.top < r.top - 3) && s.position !== "absolute") aus.set(`ragt heraus: ${kurz} aus ${nenne(k)}`, 1);
    }
    const worte = text.split(/\s+/).reduce((m, w) => Math.max(m, w.length), 0);                          /* Wort mitten zerteilt */
    const zeilen = b.getClientRects().length, hoch = parseFloat(s.fontSize);
    if (zeilen > 3 && t.width < hoch * 3 && worte > 4) aus.set("zerteilt: " + kurz, 1);
  }
  for (const f of wurzel.querySelectorAll("input, select, textarea")) {
    if (!sichtbar(f) || /^(checkbox|radio|range|color|file|hidden)$/.test(f.type)) continue;
    const c = document.createElement("canvas").getContext("2d"), s = getComputedStyle(f);
    c.font = s.font || `${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
    const platz = f.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) - (f.tagName === "SELECT" ? 14 : 0);
    const text = f.tagName === "SELECT" ? f.selectedOptions[0]?.text || "" : f.value ? (f.type === "number" ? f.value : "") : f.placeholder;
    if (f.tagName !== "TEXTAREA" && text && c.measureText(text).width > platz + 2) aus.set(`passt nicht ins Feld: „${text.slice(0, 60)}“ in ${nenne(f)} (${Math.round(platz)} px)`, 1);
  }
  if (document.documentElement.scrollWidth > breite + 1) aus.set(`Seite breiter als der Bildschirm: ${document.documentElement.scrollWidth} > ${breite}`, 1);
  return [...aus.keys()];
}
