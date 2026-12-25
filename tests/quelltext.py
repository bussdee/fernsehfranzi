"""Hilfe für Quelltext-Tests: die Eltern-Seite besteht seit 8.0.144 aus mehreren Modulen (Block 5)."""
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ELTERN_MODULE = ("eltern-handy.js", "eltern-inhalte.js", "eltern-helfer.js", "eltern-apps.js", "eltern-meintag.js",
                 "eltern-statistik.js", "eltern-diamanten.js", "eltern-telegram.js", "eltern-schulpost.js")


def eltern_seite():
    """Alle Module der Eltern-Seite hintereinander - so finden alte assertIn-Tests ihre Stellen weiter."""
    teile = []
    for name in ELTERN_MODULE:
        with open(os.path.join(REPO, "web", "js", name), encoding="utf-8") as f:
            teile.append(f.read())
    return "\n".join(teile)
