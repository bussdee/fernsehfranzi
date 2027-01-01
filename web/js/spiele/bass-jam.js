/* FernsehFranzi 10.0 - Jam-Keller: frei mit einer Band spielen. Kein Falsch, keine Punkte, nur Musik.
 *
 * Man sucht sich einen Stil aus, die Band spielt ihn im Kreis. Das Griffbrett zeigt zu jedem Akkord, welche Töne passen:
 * golden = Grundton, grün = passt immer. Je mehr Töne man spielt, desto mehr Musiker kommen dazu. Gehört wird nur mit dem Mikro.
 * Die Band bleibt über 260 Hz und ohne Bass-Trommel, damit das Mikro den echten Bass heraushört. */
import { el } from "../gemeinsam.js";
import { ton, menue } from "./kern.js";
import { trommel } from "./bass-klang.js";
import { T, SAITEN, BUENDE, STILE, MUSIKER, akkordToene, musikerDa, passt } from "./bass-jam-daten.js";

if (typeof document !== "undefined" && document.head && !document.querySelector('link[href="/css/jam.css"]')) document.head.append(el("link", { rel: "stylesheet", href: "/css/jam.css" }));

const WORT = { grund: ["Volltreffer!", "Genau der Grundton!", "Das sitzt!"], akkord: ["Klingt super!", "Passt genau!"], leiter: ["Schöner Ton!", "Weiter so!"], frei: ["Mutig! Klingt spannend.", "Ein schräger Ton, auch cool."] };
const hoch = (nr) => 261.63 * 2 ** (nr / 12);

export function jam(b) {
  if (!b.stil) {
    b.seite("froh", "Die Band wartet im Keller! Welche Musik spielen wir?");
    b.hilfe.textContent = "Pfeile wählen · OK · STOP zurück";
    const m = b.menue(document.querySelector(".ba-seite"), STILE.map((s) => ({ symbol: s.symbol, titel: s.name, unter: s.satz, aktion: () => b.neu(s.id) })));
    m.unter = true;
    return m;
  }
  const stil = STILE.find((s) => s.id === b.stil) || STILE[0];
  const s = { tempo: stil.tempo, n: 0, gut: 0, arten: new Set(), da: 1, takt: -1, laeuft: false, griff: null, schritt: 0, naechster: 0, uhr: 0, letzterAnschlag: 0, timer: new Set(), beginn: performance.now(), ende: false };
  /* ---- Seite */
  const reihe = el("div", { class: "jam-akkorde" }, ...stil.akk.map((a) => el("span", { text: a })));
  const buehne = el("div", { class: "jam-band" }, ...MUSIKER.map(([z, name], i) => el("span", { class: i ? "" : "da", title: name }, el("i", { text: z }), el("small", { text: i ? "?" : name }))));
  const zellen = [];
  const brett = el("div", { class: "jam-brett", style: `--n:${BUENDE}` }, ...SAITEN.map(([saite, nr]) => el("div", { class: "jam-saite", "data-saite": saite }, ...Array.from({ length: BUENDE }, (_, f) => {
    const name = T[(nr + f) % 12], z = el("span", { class: f ? "" : "leer" }, el("b", { text: name })); zellen.push([z, name]); return z;
  }))), el("div", { class: "jam-buende" }, ...Array.from({ length: BUENDE }, (_, f) => el("small", { text: f ? `${f}. Bund` : "leer" }))));
  const gross = el("b", { class: "jam-jetzt", text: stil.akk[0] }), wort = el("p", { class: "jam-wort", text: "Gleich geht es los …" }), lampen = el("div", { class: "jam-lampen" }, ...[0, 1, 2, 3].map(() => el("i")));
  const legende = el("p", { class: "jam-legende" }, el("i", { class: "grund" }), "Grundton", el("i", { class: "akkord" }), "passt immer", el("i", { class: "leiter" }), "klingt auch gut");
  b.seite("froh", stil.satz, el("div", { class: "jam" }, el("div", { class: "jam-oben" }, el("div", { class: "jam-links" }, gross, lampen), el("div", { class: "jam-mitte" }, reihe, buehne)), brett, legende, wort));
  b.punkte.textContent = `${stil.symbol} ${stil.name}`;
  b.hilfe.textContent = "Spiel los! · ← → wählen · OK drücken · STOP zurück";
  const m = menue(document.querySelector(".ba-seite"), [
    { text: "Pause", aktion: () => (s.laeuft ? halt() : los()) }, { text: "Langsamer", aktion: () => tempo(-6) }, { text: "Schneller", aktion: () => tempo(6) }, { text: "Andere Musik", aktion: () => fertig(() => b.neu()) }, { text: "Fertig", aktion: () => fertig() }]);
  m.knoepfe[0].parentElement.classList.add("jam-knoepfe");
  m.unter = true; m.zurueck = () => fertig(s.n < 4 ? b.hauptmenue : null);
  const brettZeigen = (akk) => {
    const a = akkordToene(akk), leiter = stil.leiter.split(" ");
    for (const [z, name] of zellen) { const i = T.indexOf(name), k = i === a[0] ? "grund" : a.includes(i) ? "akkord" : leiter.includes(name) ? "leiter" : ""; z.dataset.k = k; }
    gross.textContent = akk;
  };
  brettZeigen(stil.akk[0]);
  const tempo = (d) => { s.tempo = Math.max(48, Math.min(144, s.tempo + d)); wort.textContent = `${s.tempo} Schläge in der Minute`; ton("bewegen"); };
  /* ---- Band */
  let ac = null, aus = null;
  function klang(hz, wann, lang, laut, form, spitze = 2400) {
    const o = ac.createOscillator(), f = ac.createBiquadFilter(), g = ac.createGain();
    o.type = form; o.frequency.value = hz; f.type = "lowpass"; f.frequency.value = spitze;
    g.gain.setValueAtTime(0.0001, wann); g.gain.exponentialRampToValueAtTime(laut, wann + .012); g.gain.exponentialRampToValueAtTime(0.0001, wann + lang);
    o.connect(f).connect(g).connect(aus); o.start(wann); o.stop(wann + lang + .03);
  }
  const spaeter = (wann, f) => { const id = setTimeout(() => { s.timer.delete(id); if (s.laeuft) f(); }, Math.max(0, (wann - ac.currentTime) * 1000)); s.timer.add(id); };
  function schrittSpielen(nr, wann, achtel) {
    if (nr < 8) { if (nr % 2 === 0) { trommel(ac, wann, "hihat", aus, 2); spaeter(wann, () => { wort.textContent = `${nr / 2 + 1} …`; }); } return; }     /* vorzählen */
    const n = nr - 8, i = n % 8, t = Math.floor(n / 8) % stil.akk.length, akk = stil.akk[t], a = akkordToene(akk);
    trommel(ac, wann, "hihat", aus, i % 2 ? .6 : 1);
    if (stil.schlag[i] === "s") trommel(ac, wann, "snare", aus);
    if (stil.schlag[i] === "b") klang(330, wann, .05, .09, "triangle");                 /* „Bumm“ als trockenes Klopfen, nicht tief */
    if (i === 0 && n % 32 === 0) trommel(ac, wann, "becken", aus);
    if (s.da > 1 && stil.klavier[i] === "x") a.forEach((x) => klang(hoch(x), wann, achtel * 1.5, .045, "triangle"));
    if (s.da > 2 && stil.gitarre[i] === "x") a.forEach((x, k) => klang(hoch(x + (k ? 0 : 12)), wann + k * .012, achtel * .8, .022, "sawtooth", 1800));
    if (s.da > 3 && Math.floor(n / 16) % 2) { const z = stil.melodie[n % 16]; if (z !== ".") klang(hoch(T.indexOf(stil.leiter.split(" ")[+z]) + 12), wann, achtel * 1.8, .04, "square", 2600); }
    if (s.da > 4 && i % 4 === 2) { trommel(ac, wann, "snare", aus, .5); trommel(ac, wann + .018, "snare", aus, .4); }
    if (i % 2 === 0) spaeter(wann, () => { [...lampen.children].forEach((l, k) => l.classList.toggle("an", k === i / 2)); });
    if (i === 0) spaeter(wann, () => { if (s.takt !== t) { reihe.children[s.takt]?.classList.remove("an"); reihe.children[t].classList.add("an"); } if (s.takt < 0) wort.textContent = "Und los! Spiel, was du magst."; s.takt = t; brettZeigen(akk); });
  }
  function planen() {
    while (s.naechster < ac.currentTime + .16) { const achtel = 30 / s.tempo; schrittSpielen(s.schritt++, s.naechster, achtel); s.naechster += achtel; }
  }
  function los() {
    if (!ac || s.laeuft) return;
    s.laeuft = true; s.schritt = 0; s.takt = -1; s.naechster = ac.currentTime + .15; clearInterval(s.uhr); s.uhr = setInterval(planen, 40); m.knoepfe[0].textContent = "Pause";
    aus.gain.setValueAtTime(1, ac.currentTime);
  }
  function halt() {
    s.laeuft = false; clearInterval(s.uhr); s.timer.forEach(clearTimeout); s.timer.clear(); if (aus) aus.gain.setValueAtTime(0, ac.currentTime);
    m.knoepfe[0].textContent = "Weiter"; wort.textContent = "Kurze Pause."; [...lampen.children].forEach((l) => l.classList.remove("an"));
  }
  /* ---- Zuhören */
  let blitz = 0;
  function gehoert(e) {
    if (!s.laeuft || s.takt < 0 || e.hz > 210 || performance.now() - s.letzterAnschlag > 700) return;
    s.letzterAnschlag = 0; s.n++; s.arten.add(e.name);
    const k = passt(e.name, stil.akk[s.takt], stil); if (k !== "frei") s.gut++;
    for (const [z, name] of zellen) z.classList.toggle("klingt", name === e.name);
    clearTimeout(blitz); blitz = setTimeout(() => zellen.forEach(([z]) => z.classList.remove("klingt")), 420);
    const neu = musikerDa(s.n);
    if (neu > s.da) { s.da = neu; const x = buehne.children[neu - 1]; x.classList.add("da", "neu"); x.lastChild.textContent = MUSIKER[neu - 1][1]; wort.textContent = neu === 5 ? "Hör mal, das Publikum klatscht mit!" : `${MUSIKER[neu - 1][3].replace("d", "D")} ${MUSIKER[neu - 1][1]} spielt jetzt mit!`; }
    else if (s.n % 4 === 0) { const w = WORT[k]; wort.textContent = w[s.n / 4 % w.length | 0]; }
  }
  function aufhoeren() { if (s.ende) return; s.ende = true; if (ac) halt(); clearTimeout(blitz); }
  function fertig(wohin = null) {
    aufhoeren();
    if (wohin) { wohin(); return; }
    const min = Math.max(1, Math.round((performance.now() - s.beginn) / 60000));
    b.seite("jubel", s.n < 4 ? "Beim nächsten Mal hört die Band dich bestimmt!" : s.da > 4 ? "Was für ein Konzert! Das Publikum tobt!" : "Das hat richtig Spaß gemacht!",
      el("div", { class: "jam-ende" }, ...[[s.n, "Töne gespielt"], [s.arten.size, "verschiedene Töne"], [`${s.da} von 5`, "Musiker dabei"], [`${min} min`, "gejammt"]].map(([z, t]) => el("div", {}, el("b", { text: z }), el("span", { text: t })))),
      s.da < 5 && s.n >= 4 ? el("p", { class: "leise", text: `Noch ${MUSIKER[s.da][2] - s.n} Töne mehr, und ${MUSIKER[s.da][3]} ${MUSIKER[s.da][1]} wäre auch dabei gewesen.` }) : "");
    b.hilfe.textContent = "Pfeile wählen · OK · STOP zurück"; b.punkte.textContent = "";
    if (s.n >= 4) ton("sieg");
    const e = menue(document.querySelector(".ba-seite"), [{ text: "Noch einmal", aktion: () => b.neu(stil.id) }, { text: "Andere Musik", aktion: () => b.neu() }, { text: "Zum Menü", aktion: b.hauptmenue }]);
    e.unter = true; b.setze(e);
  }
  (async () => {
    await null;                                                                /* erst steht die Seite */
    const g = await b.hoeren((e) => { if (e.art === "anschlag") s.letzterAnschlag = performance.now(); else if (e.art === "ton") gehoert(e); });
    if (!g || b.jetzt() !== m) return;
    ac = g.ac; aus = ac.createGain(); aus.connect(ac.destination);
    b.aufraeumen(aufhoeren);
    los();
  })();
  m.pruefen = { s, gehoert, halt, los };
  return m;
}
