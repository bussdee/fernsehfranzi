"""Bilder der Ansichten fürs README (docs/bilder/ansicht-*.png): dieselbe Startseite für verschiedene Altersstufen, mit Beispieldaten.

    .venv/bin/python werkzeuge/ansichten_github.py [ansicht …]
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "server"), os.path.join(REPO, "tests"), os.path.join(REPO, "werkzeuge")]

from bildschirmfotos_v9 import Szene, setze  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

# (Datei, Schutzstufe, Oberfläche, Thema, Franzi, Name)
ANSICHTEN = (("klar", "jugend", "klar", "cyber", "aus", "Alex"), ("studio", "kind", "studio", "rockband", "begleiterin", "Mia"),
             ("kino", "jugend", "kino", "wald", "aus", "Alex"), ("buehne", "kind", "buehne", "rockband", "begleiterin", "Mia"),
             ("franzis-welt", "klein", "franzis-welt", "huegel", "begleiterin", "Mia"))
LIEBLINGE = {"jugend": ["spiel-musikstudio", "youtube", "games", "buecher"], "kind": ["spiel-lernen", "youtube", "games", "spiel-malen"], "klein": []}
ZULETZT = {"jugend": ("spiel-lernen", "spiel-konto", "spiel-labyrinth"), "kind": ("spiel-vier", "spiel-labyrinth", "spiel-musikstudio"), "klein": ("spiel-malen",)}


def aufnehmen(browser, datei, stufe, ansicht, thema, franzi, name):
    with Szene(browser, None) as z:
        h = z.hub
        z.name(stufe, name=name, oberflaeche=ansicht, franzi=franzi)
        apps = h.eltern_daten()["apps"]
        for a in apps:                                    # Beispiel-Adresse, damit die Kachel eingerichtet aussieht
            if a["id"] == "buecher":
                a["start"] = "http://medien.beispiel:5000/"
        h.katalog_aendern(apps)
        h.einstellungen_aendern({"franzi": {"aktiv": franzi != "aus"}, "motivation": {"aktiv": franzi != "aus"}, "youtube": {"kategorien": [
            {"name": "Musik", "eintraege": [{"art": "video", "id": "ccccccccccc", "titel": "Bass für Anfänger"}]}]},
            "startseite": {"lieblinge": LIEBLINGE[stufe], "thema": thema, **({"ansicht": ansicht} if ansicht in ("studio", "kino", "buehne") else {})}})
        h.kalender_eltern_speichern({"titel": "Bandprobe", "datum": "2026-11-18", "zeit": "17:30", "symbol": "🎸"})
        h.kalender_eltern_speichern({"titel": "Kinoabend", "datum": "2026-11-21", "zeit": "19:00", "symbol": "🍿"})
        for app in ZULETZT[stufe]:
            h._zuletzt_merken(app)
        setze(h, 65)
        s = z.tv()
        s.wait_for_timeout(2600)
        ziel = os.path.join(REPO, "docs", "bilder", "ansicht-%s.png" % datei)
        s.screenshot(path=ziel)
        print("✓ %s (%d KB)" % (os.path.relpath(ziel, REPO), os.path.getsize(ziel) // 1024))


def main(nur):
    with sync_playwright() as p:
        b = p.chromium.launch()
        for a in ANSICHTEN:
            if not nur or a[0] in nur:
                aufnehmen(b, *a)
        b.close()


if __name__ == "__main__":
    main(sys.argv[1:])
