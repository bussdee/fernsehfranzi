"""Anleitung (PDF) für die Familie: vorhanden, aktuell, auf der Eltern-Seite verlinkt und ohne private Daten."""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "werkzeuge"))

import anleitung_pdf  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quelltext import eltern_seite  # noqa: E402  (Eltern-Seite in Modulen)


class Anleitung(unittest.TestCase):
    def test_pdf_passt_zur_html_fassung(self):
        pdf = os.path.join(REPO, "web", "anleitung.pdf")
        self.assertTrue(os.path.getsize(pdf) > 20000)
        with open(os.path.join(REPO, "web", "anleitung.quelle")) as f:
            self.assertEqual(f.read().strip(), anleitung_pdf.pruefsumme(), "make anleitung ausführen")

    def test_verlinkt_und_im_heimnetz_erreichbar(self):
        inhalt = eltern_seite()
        self.assertGreaterEqual(inhalt.count('"/anleitung.pdf"'), 2)
        self.assertIn('"/kinder-anleitung.pdf"', inhalt)
        with open(os.path.join(REPO, "server", "fernsehfranzi", "web.py"), encoding="utf-8") as f:
            self.assertIn('("/anleitung.pdf", "/kinder-anleitung.pdf", "/handbuch.pdf", "/kurzanleitung.pdf", "/level-anleitung.html", "/datenschutz.html", "/urkunde.html")', f.read())   # 8.0.58, v9: Urkunde
        self.assertIn('"/handbuch.pdf"', inhalt)
        self.assertIn('"/kurzanleitung.pdf"', inhalt)

    def test_handbuch_und_kurzanleitung(self):
        """4.2.1: großes Handbuch mit Inhaltsverzeichnis (Seitenzahlen aus dem zweiten Durchlauf), Kurzanleitung auf einer Seite."""
        import subprocess
        info = subprocess.run(["pdfinfo", anleitung_pdf.HANDBUCH_ZIEL], capture_output=True, text=True, check=True).stdout
        self.assertGreaterEqual(int(info.split("Pages:")[1].split()[0]), 25)
        info = subprocess.run(["pdfinfo", anleitung_pdf.KURZ_ZIEL], capture_output=True, text=True, check=True).stdout
        self.assertEqual(int(info.split("Pages:")[1].split()[0]), 2, "vorn die Tasten, hinten die Sprachbefehle")
        text = subprocess.run(["pdftotext", "-f", "3", "-l", "10", anleitung_pdf.HANDBUCH_ZIEL, "-"],
                              capture_output=True, text=True, check=True).stdout
        self.assertTrue(text.startswith("Darum geht es"), "9.1.1: vorn steht, worum es geht (Leseprobe bei Amazon)")
        self.assertIn("\fInhalt\n", text)
        self.assertNotIn(" 00\n", text, "Inhaltsverzeichnis ohne Seitenzahlen")
        with open(anleitung_pdf.KURZ_QUELLE, encoding="utf-8") as f:
            kurz = f.read()
        for verboten in ("PIN", "Entsperr", "Einstellungen"):
            self.assertNotIn(verboten, kurz, "die Kurzanleitung hängt am Fernseher - nichts zum Verstellen")

    def test_sprachbefehle_auf_dem_blatt_wirken(self):
        """9.2.1: Jeder Satz auf der zweiten Seite tut wirklich das, was dort steht."""
        import re
        sys.path.insert(0, os.path.join(REPO, "server"))
        from fernsehfranzi import hoeren, kurzzeit, musikstudio, sprachantwort, sprachmusik
        with open(anleitung_pdf.KURZ_QUELLE, encoding="utf-8") as f:
            text = f.read()
        namen = {"spiel-malen": "Malen", "spiel-franzi": "Franzi", "archiv-video": "Videothek", "archiv-musik": "Musik", "gute-nacht": "Gute Nacht", "spiel-shop": "Shop",
                 "spiel-meintag": "Mein Tag", "spiel-nachrichten": "Nachrichten", "spiel-lernen": "Lernort", "spiel-musikstudio": "Mein Musikstudio", "spiel-karaoke": "Karaoke",
                 "spiel-fotoalbum": "Fotoalbum", "spiel-zauberstift": "Der Zauberstift", "spiel-insel": "Franzis Inselreise", "spiel-tierrettung": "Franzis Tierrettung", "spiel-atelier": "Franzis Modeatelier",
                 "spiel-schatzkiste": "Meine Schatzkiste", "spiel-fit": "Fit mit Franzi", "spiel-aufgaben": "Heute für dich"}
        kacheln = [{"id": k, "name": n, "sprachnamen": musikstudio.sprachnamen(k)} for k, n in namen.items()]
        fragen = [hoeren.normal(s) for saetze, _ in sprachantwort.FRAGEN for s in saetze]
        saetze = re.findall(r'data-(app|tut)="([^"]+)">([^<]+)<', text)
        self.assertGreaterEqual(len(saetze), 40)
        unbekannt = {"inselreise", "tierrettung", "modeatelier", "zauberstift", "lernort", "musikstudio", "franzis"}     # am Gerät geprüft: diese Wörter kennt das Modell nicht
        for art, soll, satz in saetze:
            t = hoeren.normal(satz)
            self.assertFalse(unbekannt & set(t.split()), satz)
            a = {"aktion": "timer"} if kurzzeit.deuten(t) else {"aktion": "sagen"} if t in fragen else sprachmusik.Sprachmusik.befehl(t) or hoeren.deuten(t, "befehl", kacheln)
            self.assertEqual(a.get("app") if art == "app" else a["aktion"], soll, satz)

    def test_kinder_anleitung_ohne_verstellen(self):
        with open(anleitung_pdf.KINDER_QUELLE, encoding="utf-8") as f:
            text = f.read()
        for stichwort in ("Schnell speichern", "Xbox</span> + <span class=\"taste\">RB", "LB", "Spiel beenden", "GELB"):
            self.assertIn(stichwort, text)
        for verboten in ("PIN", "Einstellungen", "Entsperr", "Herunterfahren", "passkey", "Elternbereich"):
            self.assertNotIn(verboten, text, "nichts, womit man etwas verstellen kann")
        self.assertTrue(os.path.getsize(anleitung_pdf.KINDER_ZIEL) > 20000)

    def test_beschreibt_die_wichtigen_dinge(self):
        with open(anleitung_pdf.QUELLE, encoding="utf-8") as f:
            text = f.read()
        for stichwort in ("Elternbereich", "Eltern-Seite", "PIN vergessen", "Lern-Check", "Bass-Song", "Nachricht",
                          "Nachtruhe", "Sperrzeit", "Gute Nacht", "make v3-deploy", "make admin-einrichten", "Stecker"):
            self.assertIn(stichwort, text)


if __name__ == "__main__":
    unittest.main()
