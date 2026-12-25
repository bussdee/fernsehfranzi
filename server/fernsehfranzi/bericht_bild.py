"""FernsehFranzi 8.0.305 - Wochenbericht als Bild für die Eltern (Telegram, sonntags und mit /woche).

Ein PNG (1080 × 1350, gut lesbar am Handy): Fernseher-Zeit je Tag als Balken, die meistgenutzten Apps der Woche und die
Lernwoche. Gezeichnet mit PIL (auf Raspberry Pi OS vorhanden); ohne PIL liefert woche_png None und es geht der Text raus.
Die Schrift ist DejaVu Sans (Raspberry Pi OS) - Emojis kann sie nicht, deshalb stehen im Bild keine.
"""
import io
import re
from datetime import timedelta

BREITE, HOEHE = 1080, 1350
HINTERGRUND, KARTE, TEXT, LEISE, AKZENT, BALKEN = "#0f1626", "#1a2337", "#f2f4f8", "#9aa6bd", "#f5c542", "#4f8cff"
TAGE = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")


def _ohne_emoji(text):
    return re.sub(r"[^\u0000-\u24ff\u2500-\u27bf]", "", str(text or "")).replace("  ", " ").strip()


def daten(hub, jetzt):
    """Die Zahlen der letzten 7 Tage (heute eingeschlossen)."""
    from . import kern as kern_mod
    namen = {e["id"]: e["name"] for e in hub.katalog}
    namen.update({e["id"]: e["name"] for e in kern_mod.SPIELZIMMER})
    auszug = hub.nutzung.auszug(14)
    tage, apps = [], {}
    for i in range(6, -1, -1):
        tag = jetzt.date() - timedelta(days=i)
        eintrag = auszug.get(tag.isoformat(), {})
        minuten = 0
        for app, stunden in eintrag.items():
            sek = sum(w[0] for w in stunden.values())
            minuten += sek // 60
            apps[app] = apps.get(app, 0) + sek // 60
        tage.append((TAGE[tag.weekday()], tag.strftime("%d.%m."), minuten))
    oben = sorted(((m, namen.get(a, a)) for a, m in apps.items() if m), reverse=True)[:6]
    lern = hub.lernstand.woche(jetzt)
    return {"tage": tage, "apps": oben, "lern": lern, "summe": sum(t[2] for t in tage),
            "name": hub.einstellungen.get("name") or "", "von": tage[0][1], "bis": tage[-1][1]}


def woche_text(hub, jetzt):
    d = daten(hub, jetzt)
    zeilen = ["📊 Woche %s – %s%s" % (d["von"], d["bis"], " · " + d["name"] if d["name"] else ""),
              "⏳ Zusammen %d h %02d min am Fernseher" % (d["summe"] // 60, d["summe"] % 60),
              "📅 " + " · ".join("%s %d min" % (t[0], t[2]) for t in d["tage"])]
    if d["apps"]:
        zeilen.append("📺 Am meisten: " + ", ".join("%s %d min" % (n, m) for m, n in d["apps"][:5]))
    zeilen.append(hub.lernstand.wochen_text(jetzt))
    return "\n".join(zeilen)


def _schrift(groesse, fett=False):
    from PIL import ImageFont
    for name in (("DejaVuSans-Bold.ttf" if fett else "DejaVuSans.ttf"),
                 ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if fett else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(name, groesse)
        except OSError:
            continue
    return ImageFont.load_default()


def woche_png(hub, jetzt):
    """PNG-Bytes oder None (kein PIL)."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    d = daten(hub, jetzt)
    bild = Image.new("RGB", (BREITE, HOEHE), HINTERGRUND)
    z = ImageDraw.Draw(bild)
    gross, mittel, klein, fett = _schrift(54, True), _schrift(36), _schrift(30), _schrift(36, True)
    rand = 60
    z.text((rand, 50), "Eure Woche am Fernseher", font=gross, fill=TEXT)
    z.text((rand, 125), _ohne_emoji("%s – %s%s" % (d["von"], d["bis"], "  ·  " + d["name"] if d["name"] else "")), font=mittel, fill=LEISE)

    # Balken je Tag
    y0 = 200
    z.rounded_rectangle((rand - 20, y0, BREITE - rand + 20, y0 + 470), radius=28, fill=KARTE)
    z.text((rand, y0 + 25), "Zeit je Tag", font=fett, fill=TEXT)
    z.text((BREITE - rand, y0 + 25), "zusammen %d h %02d min" % (d["summe"] // 60, d["summe"] % 60), font=klein, fill=AKZENT, anchor="ra")
    hoch = max([t[2] for t in d["tage"]] + [60])
    feld_unten, feld_hoch = y0 + 400, 280
    spalte = (BREITE - 2 * rand) / 7
    for i, (tag, _, minuten) in enumerate(d["tage"]):
        x = rand + i * spalte + spalte * 0.2
        h = int(feld_hoch * minuten / hoch)
        farbe = AKZENT if i == 6 else BALKEN
        if h:
            z.rounded_rectangle((x, feld_unten - h, x + spalte * 0.6, feld_unten), radius=10, fill=farbe)
        z.text((x + spalte * 0.3, feld_unten + 12), tag, font=klein, fill=TEXT, anchor="ma")
        z.text((x + spalte * 0.3, feld_unten - h - 10), "%d" % minuten, font=klein, fill=LEISE, anchor="md")

    # Apps
    y1 = y0 + 500
    z.rounded_rectangle((rand - 20, y1, BREITE - rand + 20, y1 + 340), radius=28, fill=KARTE)
    z.text((rand, y1 + 25), "Am meisten genutzt (Minuten)", font=fett, fill=TEXT)
    if d["apps"]:
        breit = max(m for m, _ in d["apps"])
        for i, (m, name) in enumerate(d["apps"]):
            y = y1 + 85 + i * 42
            z.text((rand, y), _ohne_emoji(name)[:24], font=klein, fill=TEXT)
            laenge = int((BREITE - 2 * rand - 420 - 110) * m / breit)          # rechts bleibt Platz für die Zahl
            z.rounded_rectangle((rand + 420, y + 6, rand + 420 + max(laenge, 6), y + 30), radius=8, fill=BALKEN)
            z.text((BREITE - rand, y), "%d" % m, font=klein, fill=LEISE, anchor="ra")
    else:
        z.text((rand, y1 + 90), "Diese Woche lief nichts.", font=klein, fill=LEISE)

    # Lernen
    y2 = y1 + 370
    lern = d["lern"]
    z.rounded_rectangle((rand - 20, y2, BREITE - rand + 20, HOEHE - 40), radius=28, fill=KARTE)
    z.text((rand, y2 + 25), "Lernwoche", font=fett, fill=TEXT)
    if lern["aufgaben"]:
        z.text((rand, y2 + 80), "%d Aufgaben an %d Tagen, %d %% richtig" % (
            lern["aufgaben"], lern["tage"], round(100 * lern["richtig"] / lern["aufgaben"])), font=klein, fill=AKZENT)
        for i, t in enumerate(lern["themen"][:3]):
            z.text((rand, y2 + 130 + i * 40), _ohne_emoji("%s: %d von %d" % (t["thema"], t["richtig"], t["gesamt"]))[:48], font=klein, fill=TEXT)
    else:
        z.text((rand, y2 + 80), "Diese Woche wurde nicht geübt.", font=klein, fill=LEISE)
    puffer = io.BytesIO()
    bild.save(puffer, "PNG", optimize=True)
    return puffer.getvalue()
