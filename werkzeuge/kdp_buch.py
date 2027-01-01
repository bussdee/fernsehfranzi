#!/usr/bin/env python3
"""8.0.231: Das Handbuch als Taschenbuch für Amazon KDP (Kindle Direct Publishing, Druck auf Bestellung).

    .venv/bin/python werkzeuge/kdp_buch.py        (oder: make kdp)

Erzeugt aus derselben Quelle wie web/handbuch.pdf (docs/anleitung/handbuch.html) zwei Dateien in dist/kdp/:

    handbuch-innen.pdf   Innenteil: 8,5 × 11 Zoll (21,59 × 27,94 cm), ohne Beschnitt. Dieses Format gibt es bei KDP mit
                         Standard-Farbdruck; A4 geht nur mit dem doppelt so teuren Premium-Farbdruck. Spiegelränder mit
                         Bundsteg, Inhalt, Vorwort und die Teile beginnen rechts (Leerseite davor, wo nötig), Seitenzahl
                         unten mittig, Titelseite und Impressum vorne, gerade Seitenzahl.
    umschlag.pdf         Umschlag am Stück (Rückseite · Buchrücken · Vorderseite) mit 3,175 mm Beschnitt rundum.
                         Die Rückenbreite folgt aus der Seitenzahl. Text auf dem Rücken nur, wenn KDP ihn erlaubt (ab
                         80 Seiten und 1,6 mm Luft auf beiden Seiten). Rückseite unten rechts: Platz für den Barcode.
    KDP-PRUEFUNG.txt     Was geprüft wurde (Maße, Ränder, Schriften, Bildauflösung, unsichtbarer Text) und was bei KDP
                         einzustellen ist.

Das Impressum (Name und Anschrift für das gedruckte Buch) steht nicht im Repository, sondern privat in config/kdp.json:
    {"impressum": ["Sebastian Muster", "Musterstraße 1", "12345 Musterstadt"], "isbn": ""}
Fehlt die Datei, bekommt der Druck einen sichtbaren Platzhalter und das Werkzeug meldet „nicht hochladen“.
dist/ ist nicht im Repository (.gitignore).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anleitung_pdf  # noqa: E402

REPO = anleitung_pdf.REPO
ZIEL = os.path.join(REPO, "dist", "kdp")
KONFIG = os.path.join(REPO, "config", "kdp.json")
# Regeln von KDP, gelesen am 25.12.2026 (kdp.amazon.com/help: GVBQ3CMEQW3W2VL6, G201857950, G201953020)
MM_PRO_SEITE = 0.0572          # Standard-Farbdruck, weißes Papier: 0,002252 Zoll je Seite
SEITEN_MIN, SEITEN_MAX = 72, 600   # Standard-Farbdruck bei 8,5 × 11 Zoll
DPI_MIN, PT_MIN = 300, 7       # Bilder und Schrift
BESCHNITT = 3.175              # 0,125 Zoll
RUECKEN_TEXT_AB = 80
RUECKEN_TEXT_MM = 5.0          # 7-Punkt-Schrift ist 1,8 mm hoch, dazu je 1,6 mm Luft
BREITE, HOEHE = 215.9, 279.4   # 8,5 × 11 Zoll
INNEN, AUSSEN, OBEN, UNTEN = 21, 17, 17, 19   # mm; KDP verlangt innen ≥ 9,6 mm (bis 150 S.), außen ≥ 6,4 mm

KDP_CSS = """
@page { size: 8.5in 11in; margin: %(o)smm %(a)smm %(u)smm %(i)smm;
        @bottom-center { content: counter(page); font-family: "DejaVu Sans", sans-serif; font-size: 9pt; color: #444; } }
@page :left  { margin-left: %(a)smm; margin-right: %(i)smm; }
@page :right { margin-left: %(i)smm; margin-right: %(a)smm; }
@page ohne { @bottom-center { content: none; } }
.reg li { margin-bottom: .75mm; } .reg li.b { margin-top: 2.4mm; }      /* 9.2.1: Stichwortverzeichnis auf zwei Seiten */
.kdp-titel, .titelei, .teil, .kdp-vakat, .kdp-leer { page: ohne; }
.titelei { height: 238mm; break-before: page; }
.nur-pdf { display: none; }   /* Link zum gedruckten Buch: nur in web/handbuch.pdf, nicht im Buch selbst */
.teil { height: 238mm; }
.kdp-titel { height: 238mm; display: flex; flex-direction: column; justify-content: center; text-align: center; break-after: page; }
.kdp-titel .k { font-family: "DejaVu Sans", sans-serif; letter-spacing: 2.5mm; font-size: 10pt; color: #5b7fd1; font-weight: 700; }
.kdp-titel h1 { font-size: 40pt; margin: 6mm 0 3mm; color: #1b2a4a; }
.kdp-titel .u { font-size: 15pt; color: #3a4560; }
.kdp-titel .a { margin-top: 30mm; font-size: 13pt; color: #1d2433; }
.kdp-impressum { margin-top: 6mm; font-size: 9.5pt; color: #4a5672; text-align: left; }
.kdp-platzhalter { color: #c0262d; font-weight: 700; }
.kdp-leer { break-before: page; height: 10mm; }
.kdp-vakat { break-before: page; height: 1mm; }
""" % {"o": OBEN, "u": UNTEN, "i": INNEN, "a": AUSSEN}


def konfig():
    try:
        with open(KONFIG) as f:
            k = json.load(f)
    except FileNotFoundError:
        return {}
    except ValueError as fehler:
        raise SystemExit("config/kdp.json ist kein gültiges JSON: %s" % fehler)
    if not isinstance(k, dict):
        raise SystemExit("config/kdp.json: erwartet ein Objekt {\"impressum\": [...]}")
    return k


def seitenzahl(pdf):
    aus = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True, check=True).stdout
    return int(re.search(r"^Pages:\s+(\d+)", aus, re.M).group(1))


def vorbereiten(seite, k):
    """Titelseite und Impressum davor, KDP-Ränder, Version."""
    anleitung_pdf.version_eintragen(seite)
    impressum = k.get("impressum") or []
    seite.evaluate("""([css, impressum, isbn]) => {
        const st = document.createElement('style'); st.textContent = css; document.head.append(st);
        const t = document.createElement('section'); t.className = 'kdp-titel';
        t.innerHTML = '<div class="k">DER SICHERE FERNSEHER FÜR KINDER</div><h1>FernsehFranzi</h1>' +
                      '<div class="u">Das Handbuch für die ganze Familie</div><div class="a">Sebastian Blunk</div>';
        document.body.prepend(t);
        const imp = document.createElement('div'); imp.className = 'kdp-impressum';
        const zeilen = impressum.length ? impressum : null;
        imp.innerHTML = '<b>Impressum</b><br>' + (zeilen ? zeilen.map(z => z.replace(/[<>&]/g, '')).join('<br>')
            : '<span class="kdp-platzhalter">[Name und Anschrift fehlen – config/kdp.json anlegen]</span>') +
            (isbn ? '<br>ISBN ' + isbn.replace(/[<>&]/g, '') : '') + '<br>Druck und Vertrieb: Amazon KDP (Druck auf Bestellung)';
        document.querySelector('.titelei').append(imp);
    }""", [KDP_CSS, impressum, str(k.get("isbn") or "")])
    seite.evaluate("document.fonts.ready")
    anleitung_pdf.bilder_begrenzen(seite)
    anleitung_pdf.register_marken(seite)


# „Darum geht es“, Inhalt, Vorwort (Marke k01) und die Teile I–III und Anhang; die übrigen Kapitel folgen einfach auf neuer Seite
RECHTS_JS = """(sel) => [document.querySelector('section.darum'), document.querySelector('section.kapitel:has(.toc)'),
    [...document.querySelectorAll('section.kapitel')].find(s => s.textContent.includes('@@k01@@')),
    ...document.querySelectorAll('section.teil')].filter(Boolean)"""


def rechts_ausrichten(seite, pdf, optionen):
    """Inhalt, Vorwort und Teile auf rechte (ungerade) Seiten: Chromium kennt break-before: right nicht, also wird vor
    jedem solchen Abschnitt, der links landen würde, eine Leerseite (Vakatseite) eingefügt."""
    ziele = seite.evaluate("""() => { const liste = (%s)(); liste.forEach((s, i) => {
        if (!s.querySelector('.marke-r')) s.prepend(Object.assign(document.createElement('span'),
            {className: 'marke marke-r', textContent: '@@r' + String(i).padStart(2, '0') + '@@'})); }); return liste.length; }""" % RECHTS_JS)
    for _ in range(3):                                       # einmal rechnen, einmal nachprüfen (ein Versuch Reserve)
        seite.pdf(path=pdf, **optionen)
        text = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True, check=True).stdout
        wo = {m: nr for nr, inhalt in enumerate(text.split("\f"), 1) for m in re.findall(r"@@(r\d\d)@@", inhalt)}
        if len(wo) != ziele:
            raise SystemExit("Marken für rechte Seiten nicht gefunden.")
        links, dazu = [], 0
        for m, nr in sorted(wo.items()):                     # jede Leerseite schiebt alles Folgende um eine Seite
            if (nr + dazu) % 2 == 0:
                links.append(m)
                dazu += 1
        if not links:
            return
        seite.evaluate("""(marken) => marken.forEach((m) => { const s = [...document.querySelectorAll('.marke-r')]
            .find(x => x.textContent === '@@' + m + '@@').closest('section');
            s.before(Object.assign(document.createElement('div'), {className: 'kdp-vakat'})); })""", links)
    raise SystemExit("Rechte Seiten ließen sich nicht ausrichten.")


def seitentexte(pdf):
    """Wörter je Seite ohne die Marken - so lässt sich vergleichen, ob ein Druck genauso umbricht wie der andere.
    Sortiert, weil pdftotext in Tabellen die Reihenfolge ändert, sobald eine Marke fehlt."""
    text = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True, check=True).stdout
    return [sorted(re.sub(r"@@[krm]\d+@@", " ", t).split()) for t in text.split("\f")]


def kleinste_schrift(seite):
    return seite.evaluate("""() => { let klein = 99; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        while (w.nextNode()) if (w.currentNode.textContent.trim())
            klein = Math.min(klein, parseFloat(getComputedStyle(w.currentNode.parentElement).fontSize) * 0.75);
        return klein; }""")


def innenteil(browser, tmp, k):
    pdf = os.path.join(tmp, "innen.pdf")
    seite = browser.new_page()
    seite.goto("file://" + anleitung_pdf.HANDBUCH_QUELLE)
    vorbereiten(seite, k)
    optionen = dict(print_background=True, prefer_css_page_size=True)
    rechts_ausrichten(seite, pdf, optionen)
    seiten = anleitung_pdf.kapitel_seiten(pdf)
    anleitung_pdf.seitenzahlen_eintragen(seite, seiten)
    if seitenzahl(pdf) % 2:                                  # gerade Seitenzahl: eine leere Seite ans Ende
        seite.evaluate("document.body.append(Object.assign(document.createElement('div'), {className: 'kdp-leer'}))")
    seite.pdf(path=pdf, **optionen)
    if anleitung_pdf.kapitel_seiten(pdf) != seiten:
        raise SystemExit("Seitenzahlen haben sich beim zweiten Druck verschoben.")
    mit_marken = seitentexte(pdf)
    seite.evaluate("document.querySelectorAll('.marke').forEach(m => m.remove())")      # KDP: kein unsichtbarer Text
    seite.pdf(path=pdf, **optionen)
    if seitentexte(pdf) != mit_marken:
        raise SystemExit("Ohne die unsichtbaren Marken bricht der Druck anders um.")
    schrift = kleinste_schrift(seite)
    seite.close()
    return pdf, seiten, schrift


def umschlag(browser, tmp, seiten_gesamt):
    ruecken = round(seiten_gesamt * MM_PRO_SEITE, 2)
    breite = 2 * BREITE + ruecken + 2 * BESCHNITT
    hoehe = HOEHE + 2 * BESCHNITT
    ruecken_text = seiten_gesamt >= RUECKEN_TEXT_AB and ruecken >= RUECKEN_TEXT_MM
    with open(anleitung_pdf.UMSCHLAG_QUELLE) as f:             # Vorderseite: dieselbe wie in web/handbuch.pdf
        vorne = f.read()
    stil = re.search(r'<style id="front-stil">(.*?)</style>', vorne, re.S).group(1)
    front = re.search(r'(<div class="front">.*</div>)\s*</div>\s*</body>', vorne, re.S).group(1)
    html = """<!doctype html><html lang="de"><head><meta charset="UTF-8"><base href="file://%(ordner)s/"><style>
@page { size: %(b).3fmm %(h).3fmm; margin: 0; }
html, body { margin: 0; }
body { width: 100vw; height: 100vh; position: relative; overflow: hidden; }
""" + stil.replace("%", "%%") + """
.feld { position: absolute; top: %(s).3fmm; height: %(H).3fmm; box-sizing: border-box; }
.hinten { left: %(s).3fmm; width: %(B).3fmm; padding: 18mm 18mm 0; color: #fff; }
.vorne { left: %(vx).3fmm; width: %(B).3fmm; }
.ruecken { left: %(rx).3fmm; width: %(r).3fmm; display: flex; align-items: center; justify-content: center; color: #fff; }
.ruecken span { writing-mode: vertical-rl; font-size: 7.05pt; line-height: 1; font-weight: 700; letter-spacing: .4mm; white-space: nowrap; }
.hinten h2 { font-size: 25pt; line-height: 1.2; margin: 0 0 5mm; }
.hinten .ein { font-size: 12pt; line-height: 1.45; margin: 0 0 6mm; color: #f1edff; }
.hinten .reihe { display: flex; gap: 8mm; align-items: flex-start; }
.hinten .punkte { flex: 1; }
.hinten .punkt { display: flex; gap: 4mm; margin: 0 0 3.6mm; }
.hinten .punkt i { font-style: normal; font-size: 22pt; line-height: 1.1; width: 10mm; flex: none; }
.hinten .punkt b { display: block; font-size: 14pt; margin-bottom: .8mm; color: #ffd98a; }
.hinten .punkt span { display: block; font-size: 10.8pt; line-height: 1.4; }
.hinten .handy { width: 52mm; flex: none; }
.hinten .handy div { background: #15182b; border-radius: 5mm; padding: 2mm; }
.hinten .handy img { width: 100%%; display: block; border-radius: 3.4mm; }
.hinten .handy p { font-size: 9pt; line-height: 1.4; margin: 2mm 0 0; text-align: center; }
.hinten .drin { position: absolute; left: 18mm; bottom: 14mm; width: 113mm; box-sizing: border-box; background: #fffaf0; color: #23284a;
                border-radius: 4mm; padding: 4mm 5mm; font-size: 9.8pt; line-height: 1.5; }
.hinten .drin b { font-size: 11pt; }
</style></head><body class="himmel">
<div class="feld hinten">
  <h2>Der bessere Smart-TV.<br>Und der sichere für euer Kind.</h2>
  <p class="ein">FernsehFranzi macht aus einem Fernseher einen Ort nur für Kinder: Filme, Musik, Hörbücher, Spiele und
  Lernaufgaben auf einer eigenen Startseite, bedient mit der normalen Fernbedienung.</p>
  <div class="reihe"><div class="punkte">
    <div class="punkt"><i>🔒</i><div><b>Sicher</b><span>Kein offenes Internet, keine Kommentare, keine endlosen Vorschläge. Auf den Bildschirm kommt nur, was ihr freigebt.</span></div></div>
    <div class="punkt"><i>➕</i><div><b>Erweiterbar</b><span>Aus Lernseiten, Programmen, eigenen Filmen und YouTube-Listen werden in Minuten neue Apps.</span></div></div>
    <div class="punkt"><i>🏠</i><div><b>Privat</b><span>Gespeichert wird bei euch zu Hause, ohne Konto bei uns. Welche Internetdienste dazukommen, entscheidet ihr.</span></div></div>
    <div class="punkt"><i>🚀</i><div><b>Selbstständig</b><span>Einen Film aussuchen, Musik anmachen, die Morgenliste abhaken: Das schaffen Kinder hier allein.</span></div></div>
    <div class="punkt"><i>🎓</i><div><b>Lernen mit Freude</b><span>Mathe, Deutsch, Sachkunde und Englisch für Klasse 1 bis 4, dazu Bass üben. Für Geschafftes gibt es Diamanten.</span></div></div>
    <div class="punkt"><i>⏰</i><div><b>Klare Zeiten</b><span>Bildschirmzeit, Pausen und Nachtruhe stellt ihr am Handy ein. Der Fernseher hält sich daran.</span></div></div>
  </div>
  <div class="handy"><div><img src="../bilder/buch/eltern-zeit.png" alt=""></div><p>Die Eltern-Seite am Handy</p></div></div>
  <div class="drin"><b>In diesem Handbuch</b><br>Bedienen, einrichten, neue Apps anlegen, Kinder schützen, installieren und Fehler beheben. Mit vielen Bildern,
  häufigen Fragen und Stichwortverzeichnis.<br><b>Ihr braucht</b><br>einen Raspberry Pi, einen Fernseher mit HDMI und zum Einrichten einen Linux-PC.</div>
</div>
<div class="feld ruecken">%(rtext)s</div>
<div class="feld vorne">%(front)s</div>
</body></html>"""
    html = html % {"b": breite, "h": hoehe, "s": BESCHNITT, "H": HOEHE, "B": BREITE, "r": ruecken, "front": front,
                   "rx": BESCHNITT + BREITE, "vx": BESCHNITT + BREITE + ruecken, "ordner": os.path.dirname(anleitung_pdf.UMSCHLAG_QUELLE),
                   "rtext": "<span>FernsehFranzi · Das Handbuch</span>" if ruecken_text else ""}
    quelle = os.path.join(tmp, "umschlag.html")
    with open(quelle, "w") as f:
        f.write(html)
    seite = browser.new_page()
    seite.goto("file://" + quelle)
    seite.evaluate("document.fonts.ready")
    if seite.evaluate("""() => { const kasten = document.querySelector('.hinten .drin').getBoundingClientRect();
            return [...document.querySelectorAll('.hinten .punkt')].some(p => p.getBoundingClientRect().bottom > kasten.top); }"""):
        raise SystemExit("Rückseite: Die Punkte laufen in den Kasten „In diesem Handbuch“ – Text kürzen.")
    pdf = os.path.join(tmp, "umschlag.pdf")
    seite.pdf(path=pdf, print_background=True, prefer_css_page_size=True)
    seite.close()
    return pdf, ruecken, breite, hoehe, ruecken_text


def bild_dpi(pdf):
    """[(kleinere Auflösung, Seite)] aller Bilder in einem PDF."""
    aus = []
    for z in subprocess.run(["pdfimages", "-list", pdf], capture_output=True, text=True, check=True).stdout.splitlines()[2:]:
        t = z.split()
        if len(t) >= 14 and t[2] == "image" and t[12].isdigit() and t[13].isdigit():
            aus.append((min(int(t[12]), int(t[13])), int(t[0])))
    return aus


def pruefen(innen, cover, ruecken, breite, hoehe, schrift):
    """Liefert (Zeilen für KDP-PRUEFUNG.txt, Fehlerliste)."""
    zeilen, fehler = [], []
    info = subprocess.run(["pdfinfo", innen], capture_output=True, text=True, check=True).stdout
    gr = re.search(r"Page size:\s+([\d.]+) x ([\d.]+) pts", info)
    b_mm, h_mm = float(gr.group(1)) * 25.4 / 72, float(gr.group(2)) * 25.4 / 72
    n = seitenzahl(innen)
    zeilen.append("Innenteil: %d Seiten, %.1f × %.1f mm (soll 215,9 × 279,4)" % (n, b_mm, h_mm))
    if abs(b_mm - BREITE) > 0.2 or abs(h_mm - HOEHE) > 0.2:
        fehler.append("Seitengröße des Innenteils weicht von 8,5 × 11 Zoll ab")
    if n % 2 or not SEITEN_MIN <= n <= SEITEN_MAX:
        fehler.append("Seitenzahl %d (gerade, bei Standard-Farbdruck %d bis %d)" % (n, SEITEN_MIN, SEITEN_MAX))
    schriften = subprocess.run(["pdffonts", innen], capture_output=True, text=True, check=True).stdout.splitlines()[2:]
    nicht = [z.split()[0] for z in schriften if len(z.split()) >= 5 and z.split()[-5] != "yes"]
    zeilen.append("Schriften: %d, alle eingebettet: %s" % (len(schriften), "ja" if not nicht else "NEIN " + ", ".join(nicht)))
    if nicht:
        fehler.append("nicht eingebettete Schriften: " + ", ".join(nicht))
    zeilen.append("Kleinste Schrift: %.1f Punkt (KDP: mindestens %d)" % (schrift, PT_MIN))
    if schrift < PT_MIN:
        fehler.append("Schrift unter %d Punkt" % PT_MIN)
    for name, pdf in (("Innenteil", innen), ("Umschlag", cover)):
        dpi = bild_dpi(pdf)
        wenig = sorted({s for d, s in dpi if d < DPI_MIN})
        zeilen.append("Bilder im %s: %d, kleinste Auflösung %s dpi (KDP: mindestens %d)" % (
            name, len(dpi), min(d for d, _ in dpi) if dpi else "-", DPI_MIN))
        if wenig:
            fehler.append("%s: Bilder unter %d dpi auf Seite %s" % (name, DPI_MIN, ", ".join(map(str, wenig))))
    text = subprocess.run(["pdftotext", innen, "-"], capture_output=True, text=True, check=True).stdout
    marken = "@@" in text
    zeilen.append("Unsichtbare Marken: %s" % ("NOCH DRIN" if marken else "keine"))
    if marken:
        fehler.append("Unsichtbare Marken im Innenteil")
    zeilen.append("Ränder: innen %d mm, außen %d mm, oben %d mm, unten %d mm (KDP-Minimum bis 150 Seiten: innen 9,6 mm, sonst 6,4 mm)"
                  % (INNEN, AUSSEN, OBEN, UNTEN))
    info = subprocess.run(["pdfinfo", cover], capture_output=True, text=True, check=True).stdout
    gr = re.search(r"Page size:\s+([\d.]+) x ([\d.]+) pts", info)
    cb, ch = float(gr.group(1)) * 25.4 / 72, float(gr.group(2)) * 25.4 / 72
    zeilen.append("Umschlag: %.1f × %.1f mm (soll %.1f × %.1f), Buchrücken %.2f mm" % (cb, ch, breite, hoehe, ruecken))
    if abs(cb - breite) > 0.4 or abs(ch - hoehe) > 0.4:
        fehler.append("Umschlaggröße weicht ab")
    return zeilen, fehler


def main():
    from playwright.sync_api import sync_playwright
    k = konfig()
    os.makedirs(ZIEL, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="ff-kdp-")
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            innen, seiten, schrift = innenteil(browser, tmp, k)
            n = seitenzahl(innen)
            cover, ruecken, breite, hoehe, ruecken_text = umschlag(browser, tmp, n)
            browser.close()
        ungerade = sorted(m for m, s in seiten.items() if s % 2 == 0 and m == "k01")
        zeilen, fehler = pruefen(innen, cover, ruecken, breite, hoehe, schrift)
        if ungerade:
            fehler.append("Vorwort beginnt auf einer linken Seite")
        shutil.copy(innen, os.path.join(ZIEL, "handbuch-innen.pdf"))
        shutil.copy(cover, os.path.join(ZIEL, "umschlag.pdf"))
    finally:
        shutil.rmtree(tmp, True)
    with open(os.path.join(REPO, "VERSION")) as f:
        version = f.read().strip()
    bericht = ["FernsehFranzi – Das Handbuch · KDP-Druckfassung für Version %s" % version, ""] + zeilen + [
        "Inhalt, Vorwort und Teile auf rechten Seiten: %s" % ("ja" if not ungerade else "NEIN"),
        "Buchrücken mit Text: %s (KDP erlaubt Text ab %d Seiten und mit 1,6 mm Luft auf beiden Seiten)" % ("ja" if ruecken_text else "nein", RUECKEN_TEXT_AB),
        "Impressum: %s" % ("aus config/kdp.json" if k.get("impressum") else "FEHLT – Platzhalter im Druck, nicht hochladen"),
        "", "Bei KDP einstellen:",
        "  Druckoptionen: Standard-Farbdruck, weißes Papier (Premium hätte einen dickeren Rücken, der Umschlag passt dann nicht)",
        "  Format: 8,5 × 11 Zoll (21,59 × 27,94 cm) · Beschnitt: Kein Beschnitt · Umschlag: matt oder glänzend",
        "  Manuskript: handbuch-innen.pdf · Buchcover: umschlag.pdf („Ein Cover hochladen, das du bereits hast“)",
        "  ISBN: kostenlose KDP-ISBN oder eigene (dann in config/kdp.json eintragen)",
        "  Danach die Vorschau im KDP-Previewer ansehen und einen Probedruck bestellen.",
    ]
    if fehler:
        bericht += ["", "FEHLER:"] + ["  " + f for f in fehler]
    with open(os.path.join(ZIEL, "KDP-PRUEFUNG.txt"), "w") as f:
        f.write("\n".join(bericht) + "\n")
    print("\n".join(bericht))
    print("\n→ %s" % os.path.relpath(ZIEL, REPO))
    if not k.get("impressum"):
        print("⚠️  Impressum fehlt (config/kdp.json) – so nicht bei KDP hochladen.")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
