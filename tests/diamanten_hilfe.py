"""v9: Diamanten-Konto in Tests auf einen Stand setzen (der Stand steht nicht mehr in Mein Tag)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
from fernsehfranzi import diamanten, meintag  # noqa: E402


def setze(hub, stand, verdient=None):
    k = hub.diamanten
    k.d.update(vortrag=stand, buchungen=[], reserviert=[], verdient=stand if verdient is None else verdient)
    k.neu = False
    hub.meintag_verwaltung.spiegeln(hub.uhr())


def buche(z, jetzt, betrag=0, grund="Test"):
    """Ohne Hub: Vorgemerktes (und auf Wunsch ``betrag`` dazu) über ein echtes Konto buchen, ``z`` bekommt den Spiegel."""
    with tempfile.TemporaryDirectory(prefix="ff-konto-") as ordner:
        k = diamanten.Konto(os.path.join(ordner, diamanten.DATEI))
        k.abgleichen(jetzt, dict(z))
        for b in z.pop(meintag.BELOHNUNGEN, []):
            k.geben(jetzt, b["betrag"], b["grund"], "meintag", b["schluessel"])
        if betrag:
            k.geben(jetzt, betrag, grund, "test")
        return k.spiegeln(z)
