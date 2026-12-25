/* FernsehFranzi 8.0.304 - Elternbereich: das E-Mail-Konto (Server, Ports, Benutzer, Passwort - das Passwort kommt nie zurück an den
 * Browser), testen, abrufen. Lesen, Freigeben und Kontakte stehen seit v9 in eltern-postfach.js. */
import { hole, sende, el, anfrageKopf } from "./gemeinsam.js";
import { karte, hilfe, zeile, schalter, knopf, zeige, fehlerText } from "./eltern-helfer.js";

export const SYMBOLE = ["✉️", "👵", "👴", "👩", "👨", "🧒", "👧", "👦", "🏫", "⚽", "🎸", "💛"];

export async function bildLaden(datei) {
  const a = await fetch("/api/eltern/post-bild?datei=" + encodeURIComponent(datei), { headers: anfrageKopf(false) });
  if (!a.ok) throw new Error("Bild nicht da");
  return URL.createObjectURL(await a.blob());
}

export function karteKonto(geaendert) {
  const kontoBox = el("div");
  let d = null;
  /* ---------------------------------------------------------------- Konto */
  function konto() {
    const k = { ...d.konto };
    const feld = (text, eingabe) => el("label", { class: "eh-zeile eh-band-feld" }, el("span", { text }), eingabe);
    const text = (name, attr = {}) => { const i = el("input", { type: "text", value: k[name] ?? "", ...attr }); i.addEventListener("input", () => { k[name] = i.value; }); return i; };
    const passwort = el("input", { type: "password", autocomplete: "new-password", placeholder: k.passwort_gesetzt ? "gespeichert – leer lassen zum Behalten" : "Passwort des Postfachs" });
    const speichern = (extra = {}) => sende("/api/eltern/post-konto", { konto: { imap_host: k.imap_host, imap_port: +k.imap_port, smtp_host: k.smtp_host,
      smtp_port: +k.smtp_port, benutzer: k.benutzer, absender: k.absender, passwort: passwort.value, ...extra } })
      .then((a) => { passwort.value = ""; d.konto = a.konto; return a; });
    const ergebnis = el("div", { class: "eh-hilfe" });
    kontoBox.replaceChildren(
      el("p", { class: "eh-app-stand", text: d.konto.aktiv ? `✅ An – ${d.konto.benutzer}` : d.konto.bereit ? "Eingerichtet, aber aus." : "Noch nicht eingerichtet." }),
      feld("E-Mail-Adresse (Benutzer)", text("benutzer", { type: "email", placeholder: "z. B. kind@example.org", autocomplete: "off" })),
      feld("Passwort", passwort),
      feld("Name als Absender", text("absender", { placeholder: "so heißt euer Kind in der Mail", maxlength: 40 })),
      feld("Server zum Abrufen (IMAP)", text("imap_host", { placeholder: "steht beim Webhoster am Postfach", autocomplete: "off" })),
      feld("IMAP-Port (TLS)", text("imap_port", { type: "number", min: 1, max: 65535, class: "eh-zahl" })),
      feld("Server zum Senden (SMTP)", text("smtp_host", { placeholder: "steht beim Webhoster am Postfach", autocomplete: "off" })),
      feld("SMTP-Port (465 = TLS, 587 = STARTTLS)", text("smtp_port", { type: "number", min: 1, max: 65535, class: "eh-zahl" })),
      el("div", { class: "eh-reihe eng eh-umbruch" },
        knopf("💾 Speichern", () => speichern(), "haupt", "Gespeichert ✔"),
        knopf("🔌 Verbindung testen", async () => { await speichern(); const a = await sende("/api/eltern/post-test", {}); ergebnis.textContent = a.ergebnis.join("  "); }, "", ""),
        knopf("📥 Jetzt abrufen", async () => { const a = await sende("/api/eltern/post-abrufen", {}); zeige(a.neu ? `${a.neu} neue Mail(s) ✔` : "Keine neuen Mails."); await geaendert(); }, "", "")),
      ergebnis,
      zeile("E-Mail eingeschaltet", schalter(d.konto.aktiv, (an, c) => speichern({ aktiv: an }).then(() => { zeige(an ? "E-Mail ist an ✔" : "E-Mail ist aus ✔"); konto(); })
        .catch((f) => { c.checked = !an; zeige(fehlerText(f), true); }))));
  }

  hole("/api/eltern/post").then((a) => { d = a; konto(); }, (f) => kontoBox.replaceChildren(el("p", { class: "eh-app-stand", text: fehlerText(f) })));
  return karte("E-Mail-Konto einrichten",
      hilfe("Ein eigenes Postfach beim eigenen Webhoster. Server-Namen und Ports stehen dort bei den Einstellungen des Postfachs " +
            "(meist IMAP 993 und SMTP 465). Das Passwort bleibt auf dem Fernseher und kommt nicht in die Sicherung. " +
            "Abgerufen wird alle 5 Minuten, nur lesend – am Server bleibt das Postfach, wie es ist."), kontoBox);
}
