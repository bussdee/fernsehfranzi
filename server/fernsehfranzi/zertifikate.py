"""10.0: Eine Zertifikatsliste für alle Abrufe im Internet.

Python liest sonst bei jeder HTTPS-Verbindung alle Stammzertifikate neu ein. Auf dem Pi 3 sind das 0,3 s Rechenzeit, und zwei
Telegram-Bots fragen Tag und Nacht ab - zusammen rund 3 % eines Kerns nur dafür. Geprüft wird genauso streng wie vorher; einmal
am Tag wird die Liste frisch gelesen (Aktualisierungen des Systems).
"""
import ssl
import threading
import time

FRISCH_S = 86400
_sperre = threading.Lock()
_stand = {"kontext": None, "ab": 0.0}


def kontext(*args, **mehr):
    if args or mehr:
        return ssl.create_default_context(*args, **mehr)
    with _sperre:
        if _stand["kontext"] is None or time.monotonic() - _stand["ab"] > FRISCH_S:
            _stand.update(kontext=ssl.create_default_context(), ab=time.monotonic())
        return _stand["kontext"]


def einrichten():
    """Ab jetzt benutzt jede gewöhnliche HTTPS-Verbindung (urllib, http.client) die gemeinsame Liste."""
    ssl._create_default_https_context = kontext
