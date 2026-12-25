/* FernsehFranzi 9.0.5 – Eltern-Seite: Schulpost aus der Klassenkiste lesen und beantworten (Teil der Karte „Schule“).
 *
 * Mitteilungen (Umfrage, Reaktion, Kommentar), Gespräche, Elternbriefe, Krankmeldung, Elternsprechtag. Dieselben Wege wie im
 * Telegram-Bot (schulpost.py). Geladen wird erst, was jemand antippt; gemerkt wird davon nichts.
 */
import { sende, el, anfrageKopf } from "./gemeinsam.js";
import { zeige, fehlerText, knopf, kurzliste, zeile, schalter, auswahl } from "./eltern-helfer.js";

const REAKTIONEN = ["👍", "❤️", "😂", "🎉", "🙏", "👀"];
const frage = (was, mehr = {}) => sende("/api/eltern/schule/post", { was, ...mehr });
const leer = (text) => el("p", { class: "eh-hilfe", text });
const reihe = (...k) => el("div", { class: "eh-kk-knoepfe" }, ...k.flat().filter(Boolean));

async function sichern(art, id, nr, name) {
  const a = await fetch("/api/eltern/schule/anhang", { method: "POST", headers: anfrageKopf(true), body: JSON.stringify({ art, id, nr }) });
  if (!a.ok) throw new Error((await a.json().catch(() => ({}))).fehler || "Den Anhang gibt es gerade nicht.");
  const url = URL.createObjectURL(await a.blob());
  el("a", { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}
const anhaenge = (art, id, liste) => liste.map((a, nr) => knopf("📎 " + a.name, () => sichern(art, id, nr, a.name), "leise chip", "Gesichert ✔"));

/* Aufklappbarer Eintrag; der Inhalt kommt beim ersten Öffnen */
function eintrag(symbol, titel, unter, neu, fuelle) {
  const innen = el("div", { class: "sp-innen" }), punkt = neu ? el("i", { class: "sp-neu", title: "Neu" }) : null;
  const box = el("details", { class: "sp-eintrag" }, el("summary", {}, el("span", { text: symbol }), el("span", { class: "sp-titel" }, el("b", { text: titel }), el("small", { text: unter })), punkt), innen);
  const male = async () => {
    try { innen.replaceChildren(...[await fuelle(male)].flat().filter(Boolean)); punkt?.remove(); }
    catch (e) { innen.replaceChildren(leer(fehlerText(e)), knopf("Noch einmal versuchen", male, "leise chip", "")); }
  };
  box.addEventListener("toggle", () => { if (box.open && !innen.childNodes.length) { innen.append(leer("Einen Moment …")); male(); } });
  return box;
}

function schreibfeld(platz, hinweis, grenze, senden, text = "Senden") {
  const feld = el("textarea", { rows: 3, class: "eh-breit", maxlength: grenze, placeholder: platz, "aria-label": platz });
  return el("div", { class: "sp-schreiben" }, feld, hinweis ? el("small", { text: hinweis }) : null, knopf(text, async () => {
    if (!feld.value.trim()) throw new Error("Bitte schreibt etwas.");
    await senden(feld.value);
  }, "haupt", "Gesendet ✔"));
}

export function schulpost(k) {
  const box = el("div", { class: "sp" }), inhalt = el("div", { class: "sp-inhalt" }), leiste = el("div", { class: "tg-reiter", role: "tablist", "aria-label": "Schulpost" });

  /* ------------------------------------------------------------ Mitteilungen der Klasse */
  function mitteilungInhalt(m, kommentare, neu) {
    const u = m.umfrage, setze = (tun) => async () => { await tun(); await neu(); };
    return [
      el("p", { class: "sp-text", text: m.text }),
      u ? el("div", { class: "sp-umfrage" }, el("b", { text: "📊 " + u.frage }), ...u.antworten.map((a) =>
        knopf(`${a.meine ? "✅ " : ""}${a.text} (${a.stimmen})`, setze(() => frage("abstimmen", { id: m.id, antwort: a.id })), a.meine ? "haupt chip" : "leise chip", "Abgestimmt ✔")),
      u.namen ? el("small", { text: "Die Lehrkraft sieht, wer was gewählt hat." }) : null) : null,
      reihe(anhaenge("mitteilung", m.id, m.anhaenge)),
      m.reagieren ? el("div", { class: "sp-reaktionen" }, ...REAKTIONEN.map((e) => {
        const b = knopf(e, setze(() => frage("reagieren", { id: m.id, emoji: e })), "chip" + (e === m.meine_reaktion ? " an" : ""), "");
        b.setAttribute("aria-label", "Reagieren mit " + e);
        return b;
      })) : null,
      ...kommentare.map((c) => el("div", { class: "sp-blase" }, el("small", { text: `${c.von} · ${c.zeit_text}` }), el("p", { text: c.text }))),
      m.kommentieren ? schreibfeld("Kommentar", m.nur_kind ? "Ihn sehen nur die Lehrkraft und ihr." : "Ihn sehen alle Familien der Klasse.", 2000,
        async (text) => { await frage("kommentieren", { id: m.id, text }); await neu(); }) : null];
  }
  async function mitteilungen() {
    const { mitteilungen: liste } = await frage("mitteilungen");
    return liste.length ? kurzliste(liste.map((m) => eintrag(m.angeheftet ? "📌" : "📢", m.titel || m.text.slice(0, 50) || "Mitteilung",
      [m.von, m.klasse, m.zeit_text, m.umfrage && "mit Umfrage", m.anhaenge.length && "mit Anhang"].filter(Boolean).join(" · "), m.neu,
      async (neu) => { const a = await frage("mitteilung", { id: m.id }); return mitteilungInhalt(a.mitteilung, a.kommentare, neu); })), 6) : [leer("Noch keine Mitteilungen.")];
  }

  /* ------------------------------------------------------------ Gespräche */
  const verlauf = (art, id) => async (neu) => {
    const { gespraech: g } = await frage("gespraech", { art, id });
    return [el("div", { class: "sp-verlauf" }, ...g.nachrichten.map((n) => el("div", { class: "sp-blase" + (n.ich ? " ich" : "") },
      el("small", { text: `${n.ich ? "Ihr" : n.von} · ${n.zeit_text}` }), el("p", { text: n.text }), n.anhaenge.length ? el("small", { text: "📎 " + n.anhaenge.map((a) => a.name).join(", ") }) : null))),
    g.nachrichten.length ? null : leer("Noch keine Nachrichten."),
    g.schreiben ? schreibfeld("Nachricht an " + g.name, g.mitleser ? `${g.mitleser} Leute lesen mit.` : `Gesendet wird als ${k.name || "euer Eltern-Konto"}.`, 4000,
      async (text) => { await frage("schreiben", { art, id, text }); await neu(); }) : leer("Hier könnt ihr nur mitlesen.")];
  };
  async function gespraeche() {
    const { gespraeche: liste } = await frage("gespraeche");
    const neuBox = el("div");
    const neue = knopf("✍️ Neue Nachricht", async () => {
      const { kontakte } = await frage("kontakte");
      neuBox.replaceChildren(...(kontakte.length ? kurzliste(kontakte.map((c) => eintrag(c.lehrkraft ? "👩‍🏫" : "👤", c.name, c.lehrkraft ? "Schule" : "Familie", false, verlauf("dm", c.id))), 6) : [leer("Gerade ist niemand erreichbar.")]));
    }, "leise", "");
    return [...(liste.length ? kurzliste(liste.map((g) => eintrag(g.kanal ? "📣" : g.art === "dm" ? "👤" : "👥", g.name,
      [g.zeit_text, g.vorschau].filter(Boolean).join(" · "), g.neu > 0, verlauf(g.art, g.id))), 6) : [leer("Noch keine Gespräche.")]), neue, neuBox];
  }

  /* ------------------------------------------------------------ Elternbriefe */
  function briefInhalt(b, setze) {
    const antworte = (kind, antwort) => async () => { setze((await frage("brief_antwort", { id: b.id, kind: kind.id, antwort })).brief); };
    return [el("p", { class: "sp-text", text: b.text }), b.frage ? el("b", { text: b.frage }) : null,
      ...b.kinder.map((x) => el("div", {}, b.kinder.length > 1 || x.beantwortet ? el("small", { text: x.name + (x.beantwortet ? `: ✅ ${x.antwort || "zur Kenntnis genommen"}` : "") }) : null,
        b.vorbei ? null : b.frage ? reihe(b.antworten.map((a) => knopf(a, antworte(x, a), a === x.antwort ? "haupt chip" : "leise chip", "Angekommen ✔")))
          : x.beantwortet ? null : reihe(knopf("Gelesen", antworte(x), "haupt chip", "Angekommen ✔")))),
      b.frist_text ? el("small", { text: b.vorbei ? "Die Frist ist vorbei." : `Antwort bis ${b.frist_text}` }) : null,
      b.anhang ? reihe(knopf("📎 " + b.anhang, () => sichern("brief", b.id, 0, b.anhang), "leise chip", "Gesichert ✔")) : null];
  }
  async function briefe() {
    const { briefe: liste } = await frage("briefe");
    return liste.length ? kurzliste(liste.map((b) => eintrag("📄", b.titel, [b.von, b.offen ? b.frist_text ? `Antwort bis ${b.frist_text}` : "wartet auf euch" : b.zeit_text].join(" · "), b.offen, () => {
      const innen = el("div", { class: "sp-innen" }), setze = (x) => innen.replaceChildren(...briefInhalt(x, setze).filter(Boolean));
      setze(b);
      return innen;
    })), 5) : [leer("Keine Elternbriefe.")];
  }

  /* ------------------------------------------------------------ Krankmeldung */
  async function krank(stand) {
    const { kinder, meldungen, gruende, heute } = stand || await frage("krank");
    const setze = async (a) => inhalt.replaceChildren(...await krank(a));
    const koennen = kinder.filter((x) => x.krank_geht);
    const wahl = { kind: koennen[0]?.id, grund: "krankheit", sekretariat: false };
    const von = el("input", { type: "date", value: heute, "aria-label": "Von" }), bis = el("input", { type: "date", value: heute, "aria-label": "Bis" });
    von.addEventListener("change", () => { if (bis.value < von.value) bis.value = von.value; });
    const notiz = el("input", { class: "eh-breit", maxlength: 1000, placeholder: "Notiz für die Lehrkraft (freiwillig)" });
    return [
      ...meldungen.map((m) => el("div", { class: "eh-kk-eintrag" }, el("b", { text: `🤒 ${m.kind}: ${m.zeitraum}` }), el("small", { text: `${m.grund} · ${m.bestaetigt ? "✔ von der Schule bestätigt" : "noch nicht bestätigt"}` }),
        m.laeuft ? reihe(knopf("Zurücknehmen", async () => {
          if (confirm(`Krankmeldung für ${m.kind} (${m.zeitraum}) zurücknehmen? Die Lehrkraft bekommt Bescheid.`)) { await setze(await frage("krank_zurueck", { id: m.id })); zeige("Zurückgenommen ✔"); }
        }, "leise chip", "")) : null)),
      ...(koennen.length ? [el("h4", { text: "Kind krankmelden" }),
        zeile("Kind", auswahl(koennen.map((x) => [x.id, x.name]), wahl.kind, (v) => { wahl.kind = v; })), zeile("Von", von), zeile("Bis", bis),
        zeile("Grund", auswahl(Object.entries(gruende), wahl.grund, (v) => { wahl.grund = v; })), notiz,
        koennen.some((x) => x.sekretariat) ? zeile("Kopie ans Sekretariat", schalter(false, (an) => { wahl.sekretariat = an; })) : null,
        knopf("Krankmelden", async () => {
          const name = koennen.find((x) => x.id === wahl.kind).name, tag = (x) => x.value.split("-").reverse().join(".");
          if (!confirm(`${name} krankmelden: ${tag(von)}${bis.value === von.value ? "" : " bis " + tag(bis)}?\n\nDie Lehrkraft bekommt sofort Bescheid.`)) return;
          await setze(await frage("krank_melden", { ...wahl, von: von.value, bis: bis.value, notiz: notiz.value }));
          zeige("Krankgemeldet ✔ Gute Besserung!");
        }, "haupt", "")] : [leer("In der Klasse eures Kindes ist die Krankmeldung ausgeschaltet. Bitte sagt der Lehrkraft direkt Bescheid.")])].filter(Boolean);
  }

  /* ------------------------------------------------------------ Elternsprechtag */
  async function sprechtage(stand) {
    const { sprechtage: liste } = stand || await frage("sprechtage");
    const setze = async (a) => inhalt.replaceChildren(...await sprechtage(a));
    return liste.length ? liste.map((x) => {
      let kind = 0;
      return el("div", { class: "eh-kk-eintrag" }, el("b", { text: `👩‍🏫 ${x.lehrkraft}` }), el("small", { text: [x.titel, x.tag_text, x.ort].filter(Boolean).join(" · ") }), x.hinweis ? el("p", { text: x.hinweis }) : null,
        ...(x.meiner ? [el("p", {}, el("strong", { text: `✅ Euer Termin: ${x.meiner.um} Uhr` })), reihe(knopf("Absagen", async () => {
          if (confirm("Euren Termin wirklich absagen? Die Zeit wird dann für andere frei.")) { await setze(await frage("absagen", { id: x.meiner.id })); zeige("Abgesagt ✔"); }
        }, "leise chip", ""))] : x.zeiten.length ? [
          x.kinder.length > 1 ? zeile("Um wen geht es?", auswahl(x.kinder.map((y, n) => [String(n), y.name]), "0", (v) => { kind = +v; })) : null,
          reihe(x.zeiten.map((z) => knopf(z.um, async () => {
            if (confirm(`${x.lehrkraft}, ${x.tag_text} um ${z.um} Uhr buchen?`)) { await setze(await frage("buchen", { id: z.id, kind_nr: kind })); zeige("Gebucht ✔"); }
          }, "leise chip", "")))] : [leer("Alles vergeben.")]));
    }) : [leer("Gerade ist kein Sprechtag geplant.")];
  }

  /* ------------------------------------------------------------ Reiter */
  const p = k.post || [], zahl = (art) => p.filter((x) => x.art === art).reduce((n, x) => n + (x.anzahl || 1), 0);
  const REITER = [["💬", "Gespräche", gespraeche, zahl("nachricht")], ["📢", "Mitteilungen", mitteilungen, 0], ["📄", "Elternbriefe", briefe, zahl("brief")],
                  ["🤒", "Krankmelden", krank, 0], ["👩‍🏫", "Sprechtag", sprechtage, 0]];
  let nr = 0;
  const knoepfe = REITER.map(([symbol, name, lade, neu]) => {
    const b = el("button", { type: "button", role: "tab" }, el("span", { text: symbol }), el("span", { text: name }), neu ? el("i", { class: "sp-zahl", text: String(neu) }) : null);
    b.addEventListener("click", async () => {
      const meine = ++nr;
      knoepfe.forEach((x) => { x.classList.toggle("an", x === b); x.setAttribute("aria-selected", String(x === b)); });
      inhalt.replaceChildren(leer("Einen Moment …"));
      let teile;
      try { teile = await lade(); } catch (e) { teile = [leer(fehlerText(e))]; }
      if (meine === nr) inhalt.replaceChildren(...teile.filter(Boolean));     /* inzwischen etwas anderes angetippt: dann gilt das */
    });
    return b;
  });
  leiste.append(...knoepfe);
  box.append(el("h4", { text: "Schulpost" }), leiste, inhalt,
    reihe(el("a", { class: "eh-knopf leise", href: `${k.adresse}/?kkgo=messenger`, target: "_blank", rel: "noopener noreferrer", text: "Klassenkiste öffnen" })));
  inhalt.append(leer(p.length ? "Es wartet etwas auf euch. Tippt oben auf einen Bereich." : "Nichts Ungelesenes. Tippt oben auf einen Bereich."));
  return box;
}
