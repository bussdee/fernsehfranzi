#!/usr/bin/env python3
"""FernsehFranzi 9.3.2 - Startbildschirm zwischen Plymouth und der Startseite.

labwc startet dieses Programm als erstes (~/.config/labwc/autostart, install/install.sh). Es zeigt dasselbe Bild wie Plymouth,
bis Chromium davor liegt: kiosk.py legt dafür die Datei `fertig()` an. Spätestens nach MAX_S ist Schluss.
Gezeichnet wird nur, was sich ändert, sechsmal je Sekunde: Die Rechenzeit gehört Chromium. Fehlt GTK oder ein Bild, endet
es still - der Fernseher startet dann wie bisher.
"""
import json
import os
import sys
import time

BILDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "bilder", "startbild")
SCHRITT_MS = 160
MAX_S = 90
NACHLAUF_S = 3                                    # Chromium liegt schon davor, zeichnet aber noch
FOLGE = (0, 1, 2, 1, 0, 1, 2, 1, 1, 1, 1, 3, 1, 1, 1, 1)      # Winken, Pause, Blinzeln wie im Plymouth-Skript


def fertig():
    return os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "fernsehfranzi-startseite-da")


def punkt_deckkraft(schritt, i):
    return {0: 1.0, 1: 0.6}.get((schritt + 5 - i) % 5, 0.25)


def stern_deckkraft(schritt, i):
    return 1.0 if (schritt - i) % 10 in (0, 1) else 0.3


def zeigen():
    import cairo
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GLib, Gtk

    with open(os.path.join(BILDER, "masse.json"), encoding="utf-8") as f:
        m = json.load(f)
    bild = {n: cairo.ImageSurface.create_from_png(os.path.join(BILDER, n + ".png"))
            for n in ("hintergrund", "franzi-1", "franzi-2", "franzi-3", "franzi-zu", "punkt", "stern")}
    figur = [bild[n] for n in ("franzi-1", "franzi-2", "franzi-3", "franzi-zu")]
    stand = {"schritt": 0, "ende": None, "beginn": time.monotonic(), "grund": None}

    fenster = Gtk.Window(title="FernsehFranzi startet")
    fenster.set_decorated(False)
    flaeche = Gtk.DrawingArea()
    fenster.add(flaeche)

    def mass():
        b, h = flaeche.get_allocated_width(), flaeche.get_allocated_height()
        k = min(b / m["breite"], h / m["hoehe"])
        return k, (b - m["breite"] * k) / 2, (h - m["hoehe"] * k) / 2

    def zeichne(_w, g):
        k, x0, y0 = mass()
        groesse = (flaeche.get_allocated_width(), flaeche.get_allocated_height())
        if stand["grund"] is None or stand["grund"][0] != groesse:         # Hintergrund einmal in der richtigen Größe vorzeichnen
            grund = cairo.ImageSurface(cairo.FORMAT_RGB24, *groesse)
            v = cairo.Context(grund)
            v.set_source_rgb(0.04, 0.05, 0.14)
            v.paint()
            v.translate(x0, y0)
            v.scale(k, k)
            v.set_source_surface(bild["hintergrund"], 0, 0)
            v.paint()
            stand["grund"] = (groesse, grund)
        g.set_source_surface(stand["grund"][1], 0, 0)
        g.paint()
        g.translate(x0, y0)
        g.scale(k, k)
        s = stand["schritt"]
        for i, (x, y) in enumerate(m["sterne"]):
            g.set_source_surface(bild["stern"], x, y)
            g.paint_with_alpha(stern_deckkraft(s, i))
        g.set_source_surface(figur[FOLGE[s % len(FOLGE)]], *m["franzi"])
        g.paint()
        for i, (x, y) in enumerate(m["punkte"]):
            g.set_source_surface(bild["punkt"], x, y)
            g.paint_with_alpha(punkt_deckkraft(s, i))
        return True

    def weiter():
        jetzt = time.monotonic()
        if stand["ende"] is None and os.path.exists(fertig()):
            stand["ende"] = jetzt + NACHLAUF_S
        if jetzt - stand["beginn"] > MAX_S or (stand["ende"] and jetzt > stand["ende"]):
            Gtk.main_quit()
            return False
        alt = stand["schritt"]
        stand["schritt"] = s = alt + 1
        k, x0, y0 = mass()

        def neu(x, y, b, h):
            flaeche.queue_draw_area(int(x0 + x * k) - 1, int(y0 + y * k) - 1, int(b * k) + 3, int(h * k) + 3)
        if FOLGE[alt % len(FOLGE)] != FOLGE[s % len(FOLGE)]:
            neu(*m["franzi"], figur[0].get_width(), figur[0].get_height())
        neu(m["punkte"][0][0], m["punkte"][0][1], m["punkte"][-1][0] - m["punkte"][0][0] + 40, 40)
        for i, (x, y) in enumerate(m["sterne"]):
            if stern_deckkraft(alt, i) != stern_deckkraft(s, i):
                neu(x, y, 36, 36)
        return True

    flaeche.connect("draw", zeichne)
    fenster.connect("destroy", Gtk.main_quit)
    fenster.connect("realize", lambda w: w.get_window().set_cursor(Gdk.Cursor.new_for_display(w.get_display(), Gdk.CursorType.BLANK_CURSOR)))
    fenster.set_default_size(1280, 720)
    fenster.fullscreen()
    fenster.show_all()
    GLib.timeout_add(SCHRITT_MS, weiter)
    Gtk.main()


def main():
    try:
        os.unlink(fertig())                       # Rest vom letzten Mal
    except OSError:
        pass
    try:
        os.nice(5)
        zeigen()
    except Exception as fehler:   # noqa: BLE001 - ein Startbild darf den Start nie aufhalten
        print("Startbild: %s" % fehler, file=sys.stderr)


if __name__ == "__main__":
    main()
