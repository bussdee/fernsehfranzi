"""8.0.301: Hör-Dienst mit der echten vosk-0.3.45-Schnittstelle (vosk_model_find_word statt find_word).

Historie: entstanden mit 8.0.301 - am Pi brach der Probelauf mit AttributeError 'find_word' ab.
Ein nachgebautes vosk-Paket ahmt die Methodennamen der Versionen nach; der echte hoeren_dienst.py läuft dagegen.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIENST = os.path.join(REPO, "server", "fernsehfranzi", "hoeren_dienst.py")

VOSK = '''
import json
WOERTER = {"ja", "nein", "kalender"}
class Model:
    def __init__(self, pfad):
        self.pfad = pfad
    %(suche)s
class KaldiRecognizer:
    def __init__(self, modell, rate, grammatik):
        self.saetze = json.loads(grammatik)
    def SetWords(self, an):
        pass
    def AcceptWaveform(self, pcm):
        self.text = pcm.split(b"\\0")[0].decode()
        if self.text == "KAPUTT":
            raise RuntimeError("kaputt")
    def FinalResult(self):
        worte = [{"word": w, "conf": 0.9} for w in self.text.split() if w in " ".join(self.saetze).split()]
        return json.dumps({"result": worte})
def SetLogLevel(stufe):
    pass
'''
SUCHE = {
    "0.3.45": "def vosk_model_find_word(self, w):\n        return 1 if w in WOERTER else -1",
    "neu": "def find_word(self, w):\n        return 1 if w in WOERTER else -1",
    "ohne": "pass",
}


def lauf(art, auftraege):
    ordner = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(ordner, "vosk"))
        with open(os.path.join(ordner, "vosk", "__init__.py"), "w", encoding="utf-8") as f:
            f.write(VOSK % {"suche": SUCHE[art]})
        rein = b""
        for saetze, text in auftraege:
            pcm = text.encode() + b"\0" * 32
            rein += json.dumps({"saetze": saetze, "laenge": len(pcm)}).encode() + b"\n" + pcm
        umg = dict(os.environ, PYTHONPATH=ordner)
        aus = subprocess.run([sys.executable, DIENST, "modell"], input=rein, capture_output=True, env=umg,
                             timeout=30)
        zeilen = [json.loads(z) for z in aus.stdout.decode().splitlines()]
        return aus.returncode, zeilen, aus.stderr.decode()
    finally:
        shutil.rmtree(ordner, ignore_errors=True)


class HoerDienst(unittest.TestCase):
    def test_vosk_0345(self):
        code, zeilen, fehler = lauf("0.3.45", [(["ja", "nein", "zauberwort"], "ja")])
        self.assertEqual(code, 0, fehler)
        self.assertEqual(zeilen[0], {"bereit": True})
        self.assertEqual(zeilen[1]["text"], "ja")
        self.assertEqual(zeilen[1]["unbekannt"], ["zauberwort"])

    def test_neuere_vosk(self):
        code, zeilen, fehler = lauf("neu", [(["kalender", "zauberwort"], "kalender")])
        self.assertEqual(code, 0, fehler)
        self.assertEqual(zeilen[1]["text"], "kalender")
        self.assertEqual(zeilen[1]["unbekannt"], ["zauberwort"])

    def test_ohne_wortsuche_alles_bekannt(self):
        code, zeilen, fehler = lauf("ohne", [(["ja", "zauberwort"], "zauberwort")])
        self.assertEqual(code, 0, fehler)
        self.assertEqual(zeilen[1]["text"], "zauberwort")
        self.assertEqual(zeilen[1]["unbekannt"], [])

    def test_kaputter_auftrag_beendet_dienst_nicht(self):
        code, zeilen, fehler = lauf("0.3.45", [(["ja"], "KAPUTT"), (["nein"], "nein")])
        self.assertEqual(code, 0, fehler)
        self.assertIn("RuntimeError", zeilen[1]["fehler"])
        self.assertEqual(zeilen[2]["text"], "nein")

    def test_einrichtung_probelauf(self):
        """Genau der Auftrag aus install/sprache_einrichten.sh (Stille, ja/nein)."""
        code, zeilen, fehler = lauf("0.3.45", [(["ja", "nein"], "")])
        self.assertEqual(code, 0, fehler)
        self.assertEqual(zeilen[1], {"text": "", "sicher": 0.0, "unbekannt": []})


if __name__ == "__main__":
    unittest.main()
