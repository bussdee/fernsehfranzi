/* FernsehFranzi 9.0.2 – Eltern-Seite: Eltern-Konto der Klassenkiste (Teil der Karte „Schule“).
 *
 * Anmelden (mit zweitem Faktor), Kind wählen, Hausaufgaben bestätigen. 9.0.5: Lesen und Beantworten steht in eltern-schulpost.js.
 * Das Passwort geht einmal an den Fernseher und wird nirgends gemerkt.
 */
import { hole, sende, el } from "./gemeinsam.js";
import { schulpost } from "./eltern-schulpost.js";                  /* 9.0.5 */
import { zeige, fehlerText, knopf, kurzliste, zeile, schalter, auswahl } from "./eltern-helfer.js";

export function klassenkisteKonto() {
  const box = el("div", { class: "eh-kk" }, el("p", { class: "eh-hilfe", text: "Einen Moment, wir schauen in der Klassenkiste nach …" }));
  let k = {};
  const setze = (r) => { k = r.konto; zeichne(); };
  const laden = () => hole("/api/eltern/schule/konto").then(setze)
    .catch((e) => box.replaceChildren(el("p", { class: "eh-hilfe", text: fehlerText(e) }), knopf("Noch einmal versuchen", laden, "leise", "")));

  const feld = (name, eingabe) => el("label", { class: "eh-feld" }, el("span", { text: name }), eingabe);
  const formular = (felder, text, tun) => {
    const los = knopf(text, tun, "haupt", "");
    const f = el("form", { class: "eh-kk-form", autocomplete: "off" }, ...felder, los);
    los.type = "submit";                                               /* Klick läuft über den Knopf, Eingabetaste löst ihn aus */
    f.addEventListener("submit", (e) => e.preventDefault());
    return f;
  };

  function anmeldung() {
    const email = el("input", { type: "email", class: "eh-breit", autocomplete: "off", autocapitalize: "none", spellcheck: "false", maxlength: 254 });
    const passwort = el("input", { type: "password", class: "eh-breit", autocomplete: "off", maxlength: 1000 });
    return [
      k.abgelaufen ? el("p", { class: "eh-warnung", text: "Eure Anmeldung bei der Klassenkiste ist abgelaufen. Bitte meldet euch neu an." }) : null,
      el("p", { class: "eh-hilfe", text: "Mit eurem Eltern-Konto bestätigt ihr hier Hausaufgaben und seht, ob euch jemand geschrieben hat. " +
        "Stundenplan und Hausaufgaben kommen dann auch an den Fernseher, ohne dass euer Kind dort angemeldet sein muss." }),
      formular([feld("E-Mail", email), feld("Passwort", passwort)], "Anmelden", async () => {
        const daten = { email: email.value, passwort: passwort.value };
        passwort.value = "";
        setze(await sende("/api/eltern/schule/konto-anmelden", daten));
        if (k.verbunden) { zeige("Verbunden ✔"); laden(); }
      }),
      location.protocol === "http:" && !["localhost", "127.0.0.1"].includes(location.hostname) ? el("p", { class: "eh-warnung",
        text: "Diese Seite ist noch nicht verschlüsselt. Schaltet am besten zuerst „HTTPS benutzen“ ein, dann geht euer Passwort geschützt durchs Heimnetz." }) : null,
      el("p", { class: "eh-hilfe", text: "Das Passwort benutzt der Fernseher nur für diese Anmeldung. Er speichert es nicht." })];
  }

  function codeEingabe() {
    const code = el("input", { class: "eh-breit", autocomplete: "one-time-code", autocapitalize: "none", maxlength: 60 });
    return [
      el("p", { class: "eh-hilfe", text: "Euer Konto ist zusätzlich geschützt. Bitte gebt den Code aus eurer App ein oder einen Wiederherstellungs-Code." }),
      formular([feld("Code", code)], "Weiter", async () => {
        const wert = code.value;
        code.value = "";
        setze(await sende("/api/eltern/schule/konto-code", { code: wert }));
        zeige("Verbunden ✔");
        laden();
      }),
      knopf("Von vorn beginnen", laden, "leise", "")];
  }

  async function haken(h, an, notiz = "") {
    try {
      k.aufgaben = (await sende("/api/eltern/schule/hausaufgabe", { id: h.id, an, notiz })).aufgaben;
      zeige(an ? "Bestätigt ✔" : "Zurückgenommen ✔");
      zeichne();
    } catch (e) { zeige(fehlerText(e), true); laden(); }
  }

  function aufgabe(h) {
    const unten = el("div", { class: "eh-kk-knoepfe" });
    const mitNotiz = () => {
      const notiz = el("input", { class: "eh-breit", maxlength: 500, placeholder: "Notiz für die Lehrkraft" });
      notiz.value = h.notiz || "";
      unten.replaceChildren(notiz, knopf("Bestätigen", () => haken(h, true, notiz.value), "haupt chip", ""));
      notiz.focus();
    };
    const vonEltern = h.erledigt && h.von === "eltern";
    if (!vonEltern) unten.append(knopf("Bestätigen", () => haken(h, true), "haupt chip", ""), knopf("Mit Notiz", mitNotiz, "leise chip", ""));
    if (h.erledigt) unten.append(knopf("Zurücknehmen", () => haken(h, false), "leise chip", ""));
    const stand = !h.erledigt ? [h.ueberfaellig ? `war bis ${h.faellig_text}` : h.faellig_text && `bis ${h.faellig_text}`, h.klasse]
      : [vonEltern ? `✅ bestätigt von ${h.von_name || "euch"}` : "✔ von eurem Kind abgehakt", h.erledigt_text];
    return el("div", { class: "eh-kk-eintrag" + (h.ueberfaellig ? " spaet" : "") },
      el("b", { text: (h.fach ? h.fach + ": " : "") + h.titel }),
      el("small", { text: stand.filter(Boolean).join(" · ") }),
      h.text && !h.erledigt ? el("p", { text: h.text }) : null,
      h.notiz ? el("p", { text: `Notiz: ${h.notiz}` }) : null, unten);
  }

  function aufgaben() {
    if (!k.aufgaben) return [];
    const { offen, erledigt } = k.aufgaben;
    return [
      el("h4", { text: "Offene Hausaufgaben" }),
      ...(offen.length ? kurzliste(offen.map(aufgabe), 4) : [el("p", { class: "eh-hilfe", text: "Gerade ist nichts offen. 🎉" })]),
      ...(erledigt.length ? [el("h4", { text: "Zuletzt erledigt" }), ...kurzliste(erledigt.map(aufgabe), 3)] : [])];
  }

  function persoenlich() {
    return [
      schulpost(k),
      zeile("Persönliche Nachrichten melden", schalter(k.melden, async (an, c) => {
        try { k.melden = (await sende("/api/eltern/schule/konto-melden", { an })).konto.melden; zeige("Gespeichert ✔"); }
        catch (e) { c.checked = !an; zeige(fehlerText(e), true); }
      })),
      el("p", { class: "eh-hilfe", text: "Per Telegram, wenn unten „Telegram an die Eltern“ an ist. Dort könnt ihr auch gleich antworten: /schule im Chat. " +
        "Am Fernseher erscheinen diese Nachrichten nie." })];
  }

  function verbunden() {
    const kinder = k.kinder || [];
    const wahl = [["", "Bitte wählen"], ...kinder.map((x) => [x.id, x.name])];
    return [
      el("div", { class: "eh-kk-kopf" }, el("span", { text: `✅ Verbunden als ${k.name || "Eltern-Konto"}` }),
        knopf("Abmelden", async () => {
          const r = await sende("/api/eltern/schule/konto-abmelden", {});
          setze(r);
          zeige(r.konto.dort ? "Abgemeldet ✔" : "Hier abgemeldet. Die Klassenkiste war gerade nicht erreichbar.");
        }, "leise chip", "")),
      k.fehler ? el("p", { class: "eh-warnung", text: k.fehler }) : null,
      kinder.length ? zeile("Euer Kind", auswahl(wahl, k.kind?.id || "", async (v, s) => {
        s.disabled = true;
        try { setze(await sende("/api/eltern/schule/konto-kind", { kind: v })); } catch (e) { zeige(fehlerText(e), true); }
        laden();
      })) : k.kinder ? el("p", { class: "eh-hilfe", text: "In eurem Klassenkiste-Konto ist noch kein Kind eingetragen." }) : null,
      kinder.length && !k.kind ? el("p", { class: "eh-hilfe", text: "Wählt euer Kind, dann erscheinen hier seine Hausaufgaben." }) : null,
      ...aufgaben(), ...(k.post ? persoenlich() : [])];
  }

  function zeichne() {
    const teile = k.code_noetig ? codeEingabe() : k.verbunden ? verbunden() : k.eingerichtet ? anmeldung() : [];
    box.replaceChildren(...[el("h4", { text: "Euer Eltern-Konto" }), ...(teile.length ? teile
      : [el("p", { class: "eh-hilfe", text: "Richtet zuerst unter „Apps“ die Kachel „Klassenkiste“ ein. Danach könnt ihr euch hier anmelden." })])].filter(Boolean));
  }

  laden();
  return box;
}
