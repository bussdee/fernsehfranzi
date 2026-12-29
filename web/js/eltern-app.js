/* FernsehFranzi 8.0.280 – Eltern-App als PWA (Android: „App installieren“).
 *
 * - Service Worker (/eltern-sw.js): Offline-Seite, Oberfläche für schwaches WLAN. Geht nur über vertrautes HTTPS:
 *   HTTPS einschalten (Gerät → Verschlüsselt im Heimnetz) und die Zertifizierungsstelle des Fernsehers einmal auf dem
 *   Handy installieren (/fernsehfranzi-ca.crt). Ohne das bleibt „Zum Startbildschirm hinzufügen“ (öffnet im Browser).
 * - Installieren: Chrome meldet „beforeinstallprompt“ - dann zeigt die Karte „📲 Jetzt installieren“.
 * - App-Abzeichen (Zahl am Symbol): offene Fragen „Seite freigeben?“ und unbekannte Telegram-Kontakte.
 * - Teilen: Links/Text aus anderen Apps (Teilen → Franzi Eltern) gehen als Nachricht an den Fernseher oder erlauben die
 *   Seite für den Kinder-Browser.
 * - Verknüpfungen (lange auf das Symbol drücken): Heute, Zeit, Telegram, Statistik (eltern.webmanifest).
 */
import { el } from "./gemeinsam.js";
import { karte, hilfe, knopf, zeile, auswahl } from "./eltern-helfer.js";

let installieren = null;              /* gemerktes „beforeinstallprompt“-Ereignis */
const beimWechsel = new Set();

/** Beim Laden der Eltern-Seite einmal aufrufen. */
export function appStart() {
  if ("serviceWorker" in navigator && window.isSecureContext) {
    navigator.serviceWorker.register("/eltern-sw.js", { scope: "/" }).catch(() => { /* z. B. Zertifikat nicht vertraut */ });
  }
  addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); installieren = e; beimWechsel.forEach((f) => f()); });
  addEventListener("appinstalled", () => { installieren = null; beimWechsel.forEach((f) => f()); });
}

export function alsAppGeoeffnet() {
  return matchMedia("(display-mode: standalone)").matches || matchMedia("(display-mode: minimal-ui)").matches;
}

/** Zahl am App-Symbol: was auf eine Antwort der Eltern wartet. */
export function abzeichen(d) {
  if (!("setAppBadge" in navigator) || !d) return;
  const n = (d.fragen || []).filter((f) => f.stand === "offen").length + (d.telegram_unbekannt || []).length + (d.telegram_fragen || []).length
    + (d.postfach_offen?.freigaben || 0) + (d.postfach_offen?.unbekannt || 0) + (d.postfach_offen?.antworten || 0);          /* v9: Freigaben und Antworten */
  (n ? navigator.setAppBadge(n) : navigator.clearAppBadge()).catch(() => { /* nicht installiert: egal */ });
}

/** Geteilt aus einer anderen App? (share_target: ?titel=…&text=…&link=…) -> { text, link } oder null; räumt die Adresse auf. */
export function geteilt() {
  const q = new URLSearchParams(location.search);
  const text = [q.get("titel"), q.get("text")].filter(Boolean).join(" – ").trim();
  let link = (q.get("link") || "").trim();
  if (!link) link = (text.match(/https?:\/\/\S+/) || [""])[0];
  if (!text && !link) return null;
  history.replaceState(null, "", location.pathname + location.hash);
  return { text: text.slice(0, 140), link };
}

/** v9: Auswahl „An“, wenn es mehrere Profile gibt - sonst null. Vorausgewählt ist niemand, der Server fragt sonst nach. */
export function empfaengerWahl(d, waehle, jetzt = "") {
  const leute = d.empfaenger || [];
  return leute.length < 2 ? null : zeile("An", auswahl([["", "bitte wählen …"], ...leute.map((p) => [p.id, p.name])], jetzt, waehle));
}

/** Karte „Geteilt“: als Nachricht an den Fernseher schicken oder die Seite für den Kinder-Browser erlauben. */
export function karteGeteilt(teil, sende, d, fertig) {
  let an = "";
  let host = "";
  try { host = teil.link ? new URL(teil.link).hostname : ""; } catch (_) { host = ""; }
  const nachricht = (teil.text || teil.link).slice(0, 140);
  return karte("📥 Geteilt",
    hilfe(teil.link ? `Link: ${teil.link}` : `Text: ${teil.text}`),
    empfaengerWahl(d, (v) => { an = v; }),
    el("div", { class: "eh-reihe" },
      knopf("💬 Als Nachricht an den Fernseher", () => sende("/api/eltern/nachricht", { text: nachricht, von: null, empfaenger: an || null }).then(fertig), "haupt", "Gesendet ✔"),
      host ? knopf(`🌐 ${host} im Kinder-Browser erlauben`, () => sende("/api/eltern/domains-erlauben", { hosts: [host] }).then(fertig), "leise", "Erlaubt ✔") : null,
      knopf("Verwerfen", () => { fertig(); return Promise.resolve(); }, "leise", "")));
}

/** Karte „Als App aufs Handy“ (Hilfe & Anleitungen). */
export function karteApp(d, neuZeichnen, sende) {
  beimWechsel.clear();
  beimWechsel.add(neuZeichnen);
  const t = d.tls || {};
  const https = location.protocol === "https:";
  const vertraut = window.isSecureContext && "serviceWorker" in navigator && Boolean(navigator.serviceWorker.controller);
  const schritte = (titel, liste) => el("div", { class: "eh-anleitung" }, el("b", { text: titel }),
    el("ol", {}, ...liste.map((x) => typeof x === "string" ? el("li", { text: x }) : el("li", {}, ...x))));
  const sichtbar = (text) => el("p", { class: "eh-app-stand", text });          /* bleibt sichtbar (hilfe() wandert hinter ⓘ) */
  /* 9.0.5: Das Zertifikat gilt nur für diese Namen. Über einen anderen (z. B. den Namen, den der Router vergibt) warnt der
     Browser auch dann, wenn das Handy dem Zertifikat vertraut. */
  const gueltig = (d.adressen || []).filter((a) => a.startsWith("https://"));
  const falscheAdresse = https && gueltig.length && !gueltig.some((a) => new URL(a).hostname === location.hostname);
  let stand;
  if (alsAppGeoeffnet()) stand = sichtbar("✅ Ihr nutzt gerade die installierte App.");
  else if (installieren) {
    stand = knopf("📲 Jetzt als App installieren", async () => {
      const e = installieren; installieren = null;
      await e.prompt();
      await e.userChoice;
      neuZeichnen();
    }, "haupt", "");
  } else if (vertraut) stand = sichtbar("✅ Bereit zum Installieren. Falls kein Knopf erscheint: im Chrome-Menü ⋮ „App installieren“ wählen.");
  else if (falscheAdresse) {
    stand = el("p", { class: "eh-app-stand" }, `Noch nicht installierbar: Für „${location.hostname}“ gilt das Zertifikat nicht. Öffnet stattdessen `,
      ...gueltig.flatMap((a, i) => [i ? " oder " : "", el("a", { href: a + "/#mehr/app", text: a })]), ".");
  } else stand = sichtbar(https ? "Noch nicht installierbar: Das Handy vertraut dem Zertifikat des Fernsehers noch nicht (Schritt 2)."
                           : "Noch nicht installierbar: Die Eltern-Seite läuft ohne HTTPS (Schritt 1).");
  const caLink = el("a", { class: "eh-knopf leise", href: "/fernsehfranzi-ca.crt", download: "fernsehfranzi-ca.crt", text: "⬇️ Zertifikat des Fernsehers laden" });
  /* 9.0.5: Chrome hält den Download an, solange es dem Zertifikat nicht vertraut. Über Telegram kommt die Datei sicher an. */
  const tg = d.einstellungen?.telegram || {};
  const eltern = https && tg.aktiv ? (tg.chats || []).filter((c) => c.eltern) : [];
  const perTelegram = eltern.map((c) => knopf(`✈️ Per Telegram an ${c.name}`, () => sende("/api/eltern/telegram-zertifikat", { chat: c.id }), "leise", "Verschickt ✔"));
  return karte("📲 Als App aufs Handy",
    hilfe("Die Eltern-Seite lässt sich auf Android als App installieren: eigenes Symbol, ohne Adressleiste, mit Zahl am Symbol " +
          "für offene Fragen, Verknüpfungen (lange aufs Symbol drücken) und „Teilen → Franzi Eltern“ für Links aus anderen Apps. " +
          "Sie funktioniert nur im Heimnetz."),
    stand,
    el("details", { class: "eh-mehr", open: !alsAppGeoeffnet() && !installieren && !vertraut }, el("summary", { text: "So wird sie installierbar (einmal einrichten)" }),
      schritte("Android (Chrome)", [
        "Gerät → „🔒 Verschlüsselt im Heimnetz (HTTPS)“ einschalten. Die Seite lädt neu mit https://.",
        ["Zertifikat des Fernsehers aufs Handy laden: ", caLink, ...(eltern.length ? [" Bleibt der Download stehen, schickt es euch per Telegram: ", ...perTelegram] : [])],
        "Android-Einstellungen → Sicherheit (und Datenschutz) → Weitere Sicherheitseinstellungen → Verschlüsselung & Anmeldedaten → " +
          "„Zertifikat installieren“ → „CA-Zertifikat“ → die geladene Datei wählen. (Je nach Handy heißen die Punkte etwas anders; " +
          "in den Einstellungen nach „Zertifikat“ suchen.)",
        "Prüfen: In den Einstellungen nach „Vertrauenswürdige Anmeldedaten“ suchen. Unter „Nutzer“ muss „FernsehFranzi Heimnetz“ stehen. " +
          "Fehlt es dort, wurde es als WLAN- oder App-Zertifikat installiert. Dann noch einmal als „CA-Zertifikat“ installieren.",
        "Chrome ganz schließen und die Eltern-Seite neu öffnen (https://…). Jetzt kommt keine Warnung mehr.",
        "Hier erscheint „📲 Jetzt als App installieren“ – oder im Chrome-Menü ⋮ „App installieren“.",
      ]),
      hilfe("Warum ein Zertifikat? Apps aus dem Browser verlangen eine vertraute Verbindung. Der Fernseher stellt seine Zertifikate " +
            "selbst aus. Seine Zertifizierungsstelle darf NUR Adressen im Heimnetz beglaubigen (keine fremden Seiten) – das steht fest " +
            "im Zertifikat. Android zeigt danach dauerhaft den Hinweis „Netzwerk wird eventuell überwacht“; das ist bei eigenen " +
            "Zertifikaten normal."),
      t.ca_fingerabdruck ? hilfe(`Prüfen: Der Fingerabdruck der Zertifizierungsstelle beginnt mit ${t.ca_fingerabdruck.slice(0, 23)} …`) : "",
      hilfe("Ohne Zertifikat geht trotzdem: Chrome-Menü ⋮ → „Zum Startbildschirm hinzufügen“. Das Symbol öffnet die Seite dann im Browser.")));
}
