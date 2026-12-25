#!/usr/bin/env python3
"""FernsehFranzi-Demo bauen: ein statischer Ordner zum Ausprobieren im Browser (ohne Pi, ohne Server, ohne Konto).

    .venv/bin/python werkzeuge/demo_bauen.py [--basis /unterordner/] [--ziel ORDNER]

Ablauf:
  1. Ein echter FernsehFranzi-Server startet lokal mit Beispieldaten für „Mia“ (temporärer Ordner, keine Familiendaten).
     Nur die Demo-Kacheln sind an (DEMO_KACHELN); Telegram, Internet, YouTube, Retro, Medien, Sprache bleiben aus.
  2. Chromium (Playwright) öffnet jede Demo-Kachel und jeden Bereich des Elternbereichs und zeichnet alle Antworten
     unter /api/ auf -> demo/demo-daten.json.
  3. Die Web-Dateien werden kopiert (ohne Handbuch-PDFs); tv.html und eltern.html laden vorab demo/demo-shim.js. Die
     Demo-Schicht beantwortet /api/... aus den Aufnahmen; Speichern im Elternbereich geht nur fürs Ein-/Ausblenden von
     Kacheln (im Browser gemerkt, „Demo zurücksetzen“ löscht es).
  4. index.html ist der Rahmen: Fernseher (16:9, skaliert), Fernbedienung zum Anklicken, Elternbereich im Handy-Rahmen.

--basis: liegt die Demo in einem Unterordner (z. B. /fernsehfranzi-demo/), werden alle festen Pfade („/bilder/…“)
darauf umgeschrieben. Ohne Angabe: eigene Subdomain (Pfade bleiben „/…“).
Ziel ab Werk: .local/demo/fernsehfranzi-demo/ (nicht im Repository).
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import threading
from datetime import datetime
from urllib.parse import parse_qsl, urlsplit, urlencode

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import kern, web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

DEMO_KACHELN = ["spiel-franzi", "spiel-meintag", "spiel-kalender", "spiel-malen", "spiel-memory", "spiel-vier", "spiel-puzzle",
                "spiel-keks", "spiel-labyrinth", "spiel-huepfen", "spiel-konto", "spiel-gestalten",
                "spiel-bassabenteuer", "spiel-musikstudio"]
NAME = "Mia"
PIN = "482913"
OHNE = ("handbuch.pdf", "anleitung.pdf", "kurzanleitung.pdf", "kinder-anleitung.pdf", "anleitung.quelle", "eltern-sw.js",
        "eltern.webmanifest", "eltern-offline.html", "retro.html", "schlaf.html", "yt-rahmen.html", "mitspielen.html")
FLUECHTIG = {"t", "v", "_", "zeit"}                  # Abfrage-Teile, die nur gegen den Zwischenspeicher sind
SYMBOLE = "symbole"                                  # manche Webhoster (Apache) belegen den Ordner /icons/ selbst
PFAD_TEILE = "bilder|%s|icons" % SYMBOLE + "|css|js|fonts|klang|api|medien|album|zeichnung|demo"
DEMO = os.path.join(REPO, "werkzeuge", "demo")


def schluessel(methode, url):
    """Wie demo-shim.js: Methode + Pfad + Abfrage (sortiert, ohne Zwischenspeicher-Teile)."""
    teile = urlsplit(url)
    q = sorted((k, v) for k, v in parse_qsl(teile.query, keep_blank_values=True) if k not in FLUECHTIG)
    return "%s %s%s" % (methode, teile.path, ("?" + urlencode(q)) if q else "")


def demo_hub(ordner, jetzt):
    hub = neuer_hub(ordner, Uhr(jetzt))
    with open(os.path.join(REPO, "VERSION")) as f:
        hub.version = f.read().strip()
    apps = hub.eltern_daten()["apps"]
    for a in apps:
        a["aktiv"] = False                                    # Plex, YouTube, Retro, Programme … gibt es in der Demo nicht
    hub.katalog_aendern(apps)
    hub.einstellungen_aendern({"name": NAME, "spielzimmer": {e["id"]: {"aktiv": False} for e in kern.SPIELZIMMER
                                                             if e["id"] not in DEMO_KACHELN}})
    hub.einstellungen_aendern({"franzi": {"aktiv": True}})
    hub.einstellungen_aendern({"meintag": {"aktiv": True, "routinen": [
        {"nr": 1, "name": "Nach der Schule", "symbol": "🎒", "zeit": "13:30", "fertig": "17:00", "tage": [0, 1, 2, 3, 4, 5, 6], "wann": "immer",
         "erinnern": False, "schritte": [{"text": "Ranzen auspacken", "symbol": "🎒"}, {"text": "Hausaufgaben", "symbol": "✏️"},
                                         {"text": "Bass üben", "symbol": "🎸", "timer": 600}]},
        {"nr": 2, "name": "Abend", "symbol": "🌙", "zeit": "18:30", "fertig": "19:30", "tage": [0, 1, 2, 3, 4, 5, 6], "wann": "immer",
         "erinnern": False, "schritte": [{"text": "Schlafanzug an", "symbol": "🛏️"}, {"text": "Zähne putzen", "symbol": "🦷", "timer": 120},
                                         {"text": "Buch lesen", "symbol": "📚"}]}],
        "aufgaben": [{"nr": 1, "text": "Zimmer aufräumen", "symbol": "🧹", "tage": [0, 1, 2, 3, 4, 5, 6], "sterne": 2}]}})
    for titel, symbol, tage, zeit, art, wieder in (("Training", "⚽", 2, "16:00", "termin", "woechentlich"),
                                                    ("Oma kommt zu Besuch", "👵", 4, "15:00", "termin", "nie"),
                                                    ("Ausflug in den Zoo", "🦁", 9, "", "vorfreude", "nie")):
        datum = (jetzt.date().toordinal() + tage)
        hub.kalender_eltern_speichern({"titel": titel, "symbol": symbol, "datum": datetime.fromordinal(datum).strftime("%Y-%m-%d"),
                                       "zeit": zeit, "art": art, "wiederholen": wieder, "erinnern": False})
    hub.einstellungen.pop("zeit_pruefen", None)
    hub.pin_festlegen(PIN, erster_start_am_tv=True)
    return hub


def aufzeichnen(hub, ordner):
    """Alle /api-Antworten beim Durchklicken (Fernseher und Eltern)."""
    from playwright.sync_api import sync_playwright
    tv = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", 0))
    eltern = web.baue_server(web.LanHandler, hub, os.path.join(REPO, "web"), os.path.join(ordner, "z2"), ("127.0.0.1", 0))
    for s in (tv, eltern):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    daten, fehler = {}, []
    tv_url = "http://127.0.0.1:%d/" % tv.server_address[1]

    def merken(antwort):
        url = antwort.url
        if "/api/" not in url or "/strom" in url:
            return
        try:
            koerper = antwort.json()
        except Exception:                                    # noqa: BLE001 - Bilder, Töne: nicht aufzeichnen
            return
        daten[schluessel(antwort.request.method, url)] = {"status": antwort.status, "json": koerper}

    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
            s = b.new_page(viewport={"width": 1600, "height": 900})
            s.on("response", merken)
            s.on("pageerror", lambda e: fehler.append("TV: %s" % e))
            s.goto(tv_url)
            s.wait_for_selector(".kachel")
            s.wait_for_timeout(2500)
            for kachel in DEMO_KACHELN:
                s.goto("about:blank")                             # nur # ändern lädt nicht neu
                hub.zurueck()                                     # sonst gilt das vorige Spiel als offen (409)
                s.goto(tv_url + "#" + kachel)
                s.wait_for_timeout(2200)
                for taste in ("ArrowRight", "ArrowDown", "Enter", "ArrowRight", "Enter"):
                    s.keyboard.press(taste)
                    s.wait_for_timeout(500)
                for _ in range(4):
                    s.keyboard.press("Escape")
                    s.wait_for_timeout(250)
            # Franzis Minispiele (wohnen bei Franzi) einmal direkt
            for spiel in ("spiel-memory", "spiel-huepfen"):
                s.goto("about:blank")
                hub.zurueck()
                s.goto(tv_url + "#" + spiel)
                s.wait_for_timeout(1500)
            e = b.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            e.on("response", merken)
            e.on("pageerror", lambda x: fehler.append("Eltern: %s" % x))
            basis = "http://127.0.0.1:%d/" % eltern.server_address[1]
            e.goto(basis)
            e.fill(".eh-pin", PIN)
            e.click("text=Anmelden")
            e.wait_for_selector(".eh-leiste")
            e.wait_for_timeout(1500)
            ziele = e.evaluate("""() => [...new Set([...document.querySelectorAll('a[href^="#"]')].map((a) => a.getAttribute('href')))]""")
            e.goto(basis + "#menue")
            e.wait_for_timeout(800)
            ziele += e.evaluate("""() => [...new Set([...document.querySelectorAll('a[href^="#"]')].map((a) => a.getAttribute('href')))]""")
            for ziel in dict.fromkeys(z for z in ziele if z and z != "#"):
                e.goto(basis + ziel)
                e.wait_for_timeout(700)
                for unter in e.evaluate("""() => [...document.querySelectorAll('a[href^="#"]')].map((a) => a.getAttribute('href'))
                                          .filter((h) => h.includes('/'))"""):
                    if unter not in ziele:
                        ziele.append(unter)
                        e.goto(basis + unter)
                        e.wait_for_timeout(700)
            b.close()
    finally:
        for s in (tv, eltern):
            s.shutdown()
            s.server_close()
    return daten, fehler


def umschreiben(text, basis):
    text = re.sub(r"""(["'`(=\s])/icons/""", r"\g<1>/%s/" % SYMBOLE, text)
    if basis == "/":
        return text
    return re.sub(r"""(["'`(=\s])/(%s)/""" % PFAD_TEILE, lambda m: "%s%s%s/" % (m.group(1), basis, m.group(2)), text)


def kopieren(ziel, basis):
    quelle = os.path.join(REPO, "web")
    for wurzel, ordner, dateien in os.walk(quelle):
        rel = os.path.relpath(wurzel, quelle)
        if rel == os.path.join("bilder", "privat"):              # Familienbilder und Grafiken, die nicht weitergegeben werden dürfen
            ordner[:] = []
            continue
        rel = re.sub(r"^icons(?=/|$)", SYMBOLE, rel)
        os.makedirs(os.path.join(ziel, rel), exist_ok=True)
        for name in dateien:
            if rel == "." and name in OHNE:
                continue
            von, nach = os.path.join(wurzel, name), os.path.join(ziel, rel, name)
            if name.endswith((".html", ".js", ".css", ".json")):
                with open(von, encoding="utf-8") as f:
                    text = f.read()
                with open(nach, "w", encoding="utf-8") as f:
                    f.write(umschreiben(text, basis))
            else:
                shutil.copy2(von, nach)


def seite_mit_shim(ziel, quelle_name, ziel_name, basis):
    with open(os.path.join(ziel, quelle_name), encoding="utf-8") as f:
        html = f.read()
    shim = '<script src="%sdemo/demo-shim.js" data-basis="%s"></script>\n<link rel="stylesheet" href="%sdemo/demo-seite.css">\n' % (basis, basis, basis)
    html = html.replace("__FF_TOKEN__", "demo").replace("<title>", shim + "<title>", 1)
    with open(os.path.join(ziel, ziel_name), "w", encoding="utf-8") as f:
        f.write(html)
    if quelle_name != ziel_name:
        os.remove(os.path.join(ziel, quelle_name))


def bauen(ziel, basis):
    if not basis.startswith("/") or not basis.endswith("/"):
        raise SystemExit("--basis beginnt und endet mit / (z. B. /fernsehfranzi-demo/)")
    ordner = tempfile.mkdtemp(prefix="ff-demo-")
    try:
        hub = demo_hub(ordner, datetime.now().replace(hour=15, minute=30, second=0, microsecond=0))   # nachmittags: keine Schul-Sperre
        daten, fehler = aufzeichnen(hub, ordner)
    finally:
        shutil.rmtree(ordner, True)
    if os.path.isdir(ziel):
        shutil.rmtree(ziel)
    kopieren(ziel, basis)
    seite_mit_shim(ziel, "index.html", "tv.html", basis)
    seite_mit_shim(ziel, "eltern.html", "eltern.html", basis)
    os.makedirs(os.path.join(ziel, "demo"), exist_ok=True)
    for name in os.listdir(DEMO):
        with open(os.path.join(DEMO, name), encoding="utf-8") as f:
            text = f.read().replace("__BASIS__", basis)
        with open(os.path.join(ziel, "demo" if name != "index.html" else "", name), "w", encoding="utf-8") as f:
            f.write(text)
    with open(os.path.join(ziel, "demo", "demo-daten.json"), "w", encoding="utf-8") as f:
        json.dump({k: json.loads(umschreiben(json.dumps(v, ensure_ascii=False), basis)) for k, v in daten.items()},   # Schlüssel ohne Basis
                  f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(REPO, "VERSION")) as f:
        version = f.read().strip()
    with open(os.path.join(ziel, "demo", "version.txt"), "w") as f:
        f.write("FernsehFranzi %s · Demo gebaut %s\n" % (version, datetime.now().strftime("%d.%m.%Y %H:%M")))
    groesse = sum(os.path.getsize(os.path.join(w, n)) for w, _, ds in os.walk(ziel) for n in ds)
    return {"antworten": len(daten), "fehler": fehler, "groesse_mb": round(groesse / 1e6, 1)}


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--basis", default="/", help="Pfad der Demo auf dem Webserver (ab Werk /, z. B. /fernsehfranzi-demo/)")
    a.add_argument("--ziel", default=os.path.join(REPO, ".local", "demo", "fernsehfranzi-demo"))
    arg = a.parse_args()
    erg = bauen(arg.ziel, arg.basis)
    print("✅ Demo: %s (%s MB, %d aufgezeichnete Antworten)" % (arg.ziel, erg["groesse_mb"], erg["antworten"]))
    for f in erg["fehler"]:
        print("  ⚠️ " + f)


if __name__ == "__main__":
    main()
