/* FernsehFranzi 9 - Zeichen und Raumbilder des Tonstudios. Selbst gezeichnet, keine fremden Vorlagen. Aussehen in css/tonstudio.css. */
const strich = (d) => `<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const ZEICHEN = {
  musik: strich('<path d="M18 36V10l20-4v26"/><circle cx="13" cy="36" r="5.5" fill="currentColor"/><circle cx="33" cy="32" r="5.5" fill="currentColor"/>'),
  gitarre: strich('<path d="M42 6L25 23"/><path d="M38 4l6 6"/><path d="M27 19c-4-3-9-2-11 1-2 4-1 5-5 6-6 1-8 7-5 12 3 6 11 7 15 2 3-3 1-6 4-8 5-2 7-7 2-13z"/><circle cx="18" cy="30" r="3" fill="currentColor"/>'),
  mikro: strich('<rect x="17" y="4" width="14" height="24" rx="7"/><path d="M9 23a15 15 0 0 0 30 0M24 38v6M16 44h16"/>'),
  trommel: strich('<ellipse cx="24" cy="18" rx="17" ry="7"/><path d="M7 18v16c0 4 8 7 17 7s17-3 17-7V18M13 23v16M35 23v16M31 13L43 4M17 13L5 4"/>'),
  stern: strich('<path d="M24 5l6 12.5 13.5 1.8-9.9 9.5 2.4 13.5L24 35.8 12 42.3l2.4-13.5-9.9-9.5L18 17.5z"/>'),
  herz: strich('<path d="M24 41S6 30 6 17a9.5 9.5 0 0 1 18-4 9.5 9.5 0 0 1 18 4c0 13-18 24-18 24z"/>'),
  blitz: strich('<path d="M27 4L9 27h13l-3 17 20-25H25z"/>'),
  mond: strich('<path d="M40 28A17 17 0 1 1 21 7a13.5 13.5 0 0 0 19 21z"/>'),
  stimmen: strich('<path d="M15 6v14a9 9 0 0 0 18 0V6M24 29v13M18 42h12"/>'),
  metronom: strich('<path d="M17 5h14l8 38H9zM12 32h24M24 32L37 9"/><circle cx="31" cy="20" r="3" fill="currentColor"/>'),
  tempo: strich('<path d="M7 35a18 18 0 1 1 34 0M24 30l9-12"/><circle cx="24" cy="30" r="3" fill="currentColor"/><path d="M7 35h5M36 35h5M24 11v4"/>'),
  buch: strich('<path d="M24 12C19 8 12 7 5 7v30c7 0 14 1 19 5 5-4 12-5 19-5V7c-7 0-14 1-19 5zM24 12v30"/>'),
  buehne: strich('<path d="M5 36h38M9 43h30M13 6l-3 6 7 4 3-6zM35 6l3 6-7 4-3-6zM15 19l-4 17M33 19l4 17M24 24v12"/><circle cx="24" cy="21" r="3" fill="currentColor"/>'),
  ziel: strich('<circle cx="24" cy="24" r="19"/><circle cx="24" cy="24" r="10"/><circle cx="24" cy="24" r="2.5" fill="currentColor"/>'),
  statistik: strich('<path d="M6 42h36M12 42V28M22 42V16M32 42V22M42 42V8" stroke-width="4.5"/>'),
  spuren: strich('<path d="M4 12h6l3-6 5 12 4-9 3 3h19M4 36h8l3-7 4 14 5-12 3 5h17"/>'),
  geraeusch: strich('<path d="M5 18v12h8l11 9V9L13 18zM31 17a9 9 0 0 1 0 14M36 10a18 18 0 0 1 0 28"/>'),
  uhr: strich('<circle cx="24" cy="24" r="19"/><path d="M24 12v12l8 5"/>'),
  raster: strich('<rect x="5" y="5" width="16" height="16" rx="3" fill="currentColor"/><rect x="27" y="5" width="16" height="16" rx="3"/><rect x="5" y="27" width="16" height="16" rx="3"/><rect x="27" y="27" width="16" height="16" rx="3" fill="currentColor"/>'),
  reihe: strich('<rect x="3" y="14" width="12" height="20" rx="3"/><rect x="18" y="14" width="12" height="20" rx="3"/><rect x="33" y="14" width="12" height="20" rx="3"/>'),
  profi: strich('<path d="M11 6v36M24 6v36M37 6v36"/><g fill="var(--flaeche)"><rect x="6" y="25" width="10" height="8" rx="2"/><rect x="19" y="12" width="10" height="8" rx="2"/><rect x="32" y="29" width="10" height="8" rx="2"/></g>'),
  band: strich('<circle cx="14" cy="14" r="6"/><circle cx="34" cy="14" r="6"/><path d="M3 40c0-9 5-14 11-14s11 5 11 14M28 29c2-2 4-3 6-3 6 0 11 5 11 14"/>'),
  auftritt: strich('<path d="M24 4l3 7 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1zM8 44l4-14h24l4 14z"/>'),
  tasten: strich('<rect x="4" y="9" width="40" height="30" rx="3"/><path d="M14 39V25M24 39V25M34 39V25"/><path d="M11 9v14h6V9M21 9v14h6V9M31 9v14h6V9" fill="currentColor"/>'),
  text: strich('<path d="M10 5h20l9 9v29H10zM17 20h14M17 28h14M17 36h8"/>'),
  neu: strich('<path d="M24 8v32M8 24h32" stroke-width="5"/>'),
  korb: strich('<path d="M8 12h32M18 12V6h12v6M12 12l2 31h20l2-31M20 20v15M28 20v15"/>'),
  spielen: strich('<path d="M14 7v34l28-17z" fill="currentColor"/>'),
  stopp: strich('<rect x="11" y="11" width="26" height="26" rx="4" fill="currentColor"/>'),
  aufnahme: '<svg viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="16" fill="#e5383b"/><circle cx="24" cy="24" r="20" fill="none" stroke="currentColor" stroke-width="3"/></svg>',
  mischen: strich('<path d="M5 12h9c10 0 10 24 20 24h9M5 36h9c4 0 6-4 8-9M27 17c2-3 4-5 7-5h9M37 6l6 6-6 6M37 30l6 6-6 6"/>'),
  handy: strich('<rect x="13" y="3" width="22" height="42" rx="4"/><path d="M21 39h6"/>'),
  haken: strich('<path d="M7 25l12 12L41 11" stroke-width="5"/>'),
  schloss: strich('<rect x="9" y="21" width="30" height="22" rx="4"/><path d="M15 21v-6a9 9 0 0 1 18 0v6M24 30v5"/>'),
  laut: strich('<path d="M5 18v12h8l11 9V9L13 18zM32 17a9 9 0 0 1 0 14"/>'),
  stumm: strich('<path d="M5 18v12h8l11 9V9L13 18zM32 19l11 11M43 19L32 30"/>'),
};
export function zeichen(name) {
  const h = document.createElement("template");
  h.innerHTML = ZEICHEN[name] || ZEICHEN.musik;               /* nur die festen Zeichnungen von oben */
  return h.content.firstElementChild;
}

/* ------------------------------------------------ Raumbilder 480 × 270 */
const szene = (id, a, b, d) => `<svg viewBox="0 0 480 270" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs><linearGradient id="tn-${id}" x1="0" y1="0" x2="0" y2="1"><stop stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs><rect width="480" height="270" fill="url(#tn-${id})"/>${d}</svg>`;
const holz = (y, f, g) => `<rect y="${y}" width="480" height="${270 - y}" fill="${f}"/><path d="M0 ${y}h480" stroke="${g}" stroke-width="4"/>`;
const lampe = (x, y, f = "#ffe7a8") => `<path d="M${x} 0v${y - 14}" stroke="#2b1f33" stroke-width="3"/><path d="M${x - 24} ${y + 8}q0-26 24-26t24 26z" fill="#e0573e"/><ellipse cx="${x}" cy="${y + 9}" rx="13" ry="5" fill="${f}"/><path d="M${x - 24} ${y + 10}L${x - 90} 270H${x + 90}L${x + 24} ${y + 10}z" fill="${f}" opacity=".13"/>`;
const bass = (x, y, dreh, k, f = "#d8452f") => `<g transform="translate(${x} ${y}) rotate(${dreh}) scale(${k})"><rect x="-6" y="-150" width="12" height="118" rx="3" fill="#6b3f22"/><path d="M-9-178q9-9 18 0l3 30h-24z" fill="#3d2415"/><g fill="#e9edf5"><circle cx="-13" cy="-170" r="4"/><circle cx="-13" cy="-157" r="4"/><circle cx="13" cy="-170" r="4"/><circle cx="13" cy="-157" r="4"/></g><path d="M-14-36c-24-10-38 6-30 22 4 9 2 13-6 21-15 15-6 47 24 52 34 6 72-2 76-30 3-20-14-24-13-38 1-12 3-24-9-29-12-4-14 12-27 10-7-1-8-5-15-8z" fill="${f}"/><path d="M-10-14c-14 0-16 10-12 22 4 11-6 18 6 26 14 8 36 2 34-14-2-12-8-14-9-22-1-10-9-12-19-12z" fill="#fff4e0"/><rect x="-11" y="-6" width="22" height="7" rx="2" fill="#22202b"/><rect x="-11" y="12" width="22" height="7" rx="2" fill="#22202b"/><rect x="-10" y="32" width="20" height="8" rx="2" fill="#aeb6c6"/><g stroke="#f3f5fa" stroke-width="1.4"><path d="M-4.5-170V36M-1.5-170V36M1.5-160V36M4.5-160V36"/></g></g>`;
const box = (x, y, b, h) => `<g><rect x="${x}" y="${y}" width="${b}" height="${h}" rx="8" fill="#2a2433"/><rect x="${x + 8}" y="${y + 24}" width="${b - 16}" height="${h - 32}" rx="5" fill="#45394f"/><circle cx="${x + b / 2}" cy="${y + 24 + (h - 32) / 2}" r="${(h - 48) / 2}" fill="#2a2433"/><circle cx="${x + b / 2}" cy="${y + 24 + (h - 32) / 2}" r="${(h - 48) / 5}" fill="#6a5876"/><g fill="#ffc95a"><circle cx="${x + 18}" cy="${y + 12}" r="4"/><circle cx="${x + 32}" cy="${y + 12}" r="4"/><circle cx="${x + 46}" cy="${y + 12}" r="4"/></g></g>`;
const RAEUME = {
  ueben: () => szene("ueben", "#f4b26b", "#d9743f", `<g opacity=".5" fill="#ffe0ae"><rect x="26" y="26" width="104" height="112" rx="6"/></g><g fill="#7cc4e8"><rect x="34" y="34" width="42" height="46"/><rect x="80" y="34" width="42" height="46"/><rect x="34" y="84" width="42" height="46" fill="#8fd0a0"/><rect x="80" y="84" width="42" height="46" fill="#8fd0a0"/></g>${holz(208, "#8a4a2b", "#6e3820")}<ellipse cx="248" cy="238" rx="150" ry="17" fill="#c2432f" opacity=".85"/>${box(330, 134, 104, 92)}${bass(230, 166, -14, 1.1)}<g><path d="M96 230h50l-10-78h-30z" fill="#5a3320"/><path d="M102 214h38M121 214l16-60" stroke="#ffe0ae" stroke-width="4" stroke-linecap="round"/><circle cx="131" cy="178" r="6" fill="#ffc95a"/></g><g fill="#fff6e6"><rect x="352" y="40" width="42" height="56" rx="3" transform="rotate(-4 373 68)"/><rect x="402" y="46" width="42" height="56" rx="3" transform="rotate(5 423 74)"/></g><g stroke="#8a4a2b" stroke-width="3"><path d="M360 56l26-2M361 66l26-2M362 76l20-1M411 62l26 2M410 72l26 2M409 82l18 1"/></g>`),
  aufnehmen: () => szene("aufnehmen", "#3b2b6d", "#1d1640", `<g fill="#4a3785">${Array.from({ length: 8 }, (_, i) => Array.from({ length: 3 }, (_, j) => `<path d="M${i * 62 - 6} ${j * 62 + 8}h52v52h-52z" opacity="${(i + j) % 2 ? 0.9 : 0.45}"/>`).join("")).join("")}</g>${holz(214, "#120d2b", "#0c0820")}<g stroke-linecap="round" stroke-width="7">${Array.from({ length: 22 }, (_, i) => { const h = 10 + 52 * Math.abs(Math.sin(i * 1.7) * Math.cos(i * 0.55)); return `<path d="M${22 + i * 20.7} ${112 - h}v${h * 2}" stroke="${i > 8 && i < 14 ? "none" : i % 3 ? "#7ce0d3" : "#ff8fb1"}" opacity=".85"/>`; }).join("")}</g><g><path d="M240 178v56M204 238h72" stroke="#c9cfdd" stroke-width="8" stroke-linecap="round"/><path d="M196 104a44 44 0 0 0 88 0" fill="none" stroke="#c9cfdd" stroke-width="7"/><path d="M240 148v30" stroke="#c9cfdd" stroke-width="7"/><rect x="210" y="24" width="60" height="104" rx="30" fill="#e9edf5"/><path d="M210 88h60" stroke="#8a90a5" stroke-width="5"/><g stroke="#a7aec0" stroke-width="4"><path d="M216 44h48M212 58h56M212 72h56"/></g><rect x="222" y="98" width="36" height="13" rx="6" fill="#e5383b"/></g>`),
  bauen: () => szene("bauen", "#2f8f86", "#16574f", `${holz(222, "#0f3f3a", "#0b322e")}<g transform="translate(60 26)"><rect x="-16" y="-10" width="392" height="184" rx="16" fill="#10312f"/>${["#ff8f6b", "#ffd05c", "#7ce0d3", "#c9a2ff"].map((f, j) => Array.from({ length: 8 }, (_, i) => `<rect x="${i * 45}" y="${j * 41}" width="37" height="33" rx="8" fill="${[0b10001000, 0b00100010, 0b10101010, 0b01000110][j] >> (7 - i) & 1 ? f : "#1f4c48"}"/>`).join("")).join("")}<path d="M127-16v196" stroke="#fff6e6" stroke-width="5" stroke-linecap="round" opacity=".9"/></g><g><ellipse cx="404" cy="214" rx="44" ry="14" fill="#fff4e0"/><path d="M360 214v26c0 9 20 16 44 16s44-7 44-16v-26c0 9-20 15-44 15s-44-6-44-15z" fill="#d8452f"/><path d="M372 224v26M404 230v26M436 224v26" stroke="#ffd05c" stroke-width="4"/><path d="M412 206l46-34M396 206l-40-38" stroke="#e8b478" stroke-width="7" stroke-linecap="round"/></g>`),
  auftreten: () => szene("auftreten", "#43143f", "#1b0b26", `<path d="M0 0h480v44q-24 20-48 0t-48 0-48 0-48 0-48 0-48 0-48 0-48 0-48 0-48 0z" fill="#b3263d"/><path d="M0 0h58q-6 120-58 170zM480 0h-58q6 120 58 170z" fill="#8f1b33"/><path d="M118 40L20 230h170zM362 40L290 230h170z" fill="#ffd98a" opacity=".2"/><path d="M240 34L138 232h204z" fill="#fff0c4" opacity=".26"/>${holz(214, "#6b3a22", "#8d5231")}<g stroke="#54301d" stroke-width="3"><path d="M90 216L50 270M190 216l-14 54M290 216l14 54M390 216l40 54"/></g><ellipse cx="240" cy="236" rx="96" ry="15" fill="#ffe7a8" opacity=".4"/>${box(66, 142, 88, 84)}${box(328, 142, 88, 84)}<g><path d="M240 124v110M212 238h56" stroke="#e9edf5" stroke-width="7" stroke-linecap="round"/><path d="M240 124l16-24" stroke="#e9edf5" stroke-width="7" stroke-linecap="round"/><g transform="rotate(34 262 88)"><rect x="250" y="66" width="26" height="42" rx="13" fill="#c9cfdd"/><path d="M250 90h26" stroke="#7b8197" stroke-width="4"/></g></g><g fill="#0e0615"><path d="M0 270v-16q12-18 26 0 12-20 28 0 14-18 28 0 12-20 28 0 14-18 28 0 12-22 30 0 14-16 28 0 14-20 28 0 14-18 28 0 14-22 30 0 12-18 28 0 14-20 28 0 14-18 28 0 14-20 30 0 12-16 28 0 14-20 28 0 10-14 28 0v16z"/></g>`),
};
export function raumbild(name) {
  const h = document.createElement("template");
  h.innerHTML = RAEUME[name]();
  return h.content.firstElementChild;
}
