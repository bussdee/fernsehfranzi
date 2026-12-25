"""8.0.158: animierte Teile (Bildstreifen) für „Franzi hüpft“, Kachel-Sets ordnen nach Dateinamen zu und haben alle Teile,
mehr Arten für eigene Kacheln, Level-Editor der Eltern leichter (Palette ganz sichtbar, Suche, Bilder)."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import bilder as bm  # noqa: E402
from fernsehfranzi import huepfen_level as hl  # noqa: E402
from fernsehfranzi import huepfen_sets as hs  # noqa: E402
from test_80125 import png  # noqa: E402
from test_v3_server import Uhr, neuer_hub, MITTWOCH  # noqa: E402


def lies(*teile):
    with open(os.path.join(REPO, *teile), encoding="utf-8") as f:
        return f.read()


class Bildplaetze(unittest.TestCase):
    def test_streifen_erlaubt_nur_bei_spielteilen(self):
        self.assertEqual(bm.pruefe_bildplatz("spiele/huepfen/stacheln.png", png(128, 32), 4), "png")
        with self.assertRaises(ValueError):
            bm.pruefe_bildplatz("spiele/huepfen/stacheln.png", png(128, 32), 3)       # 128 lässt sich nicht durch 3 teilen
        with self.assertRaises(ValueError):
            bm.pruefe_bildplatz("spiele/huepfen/stacheln.png", png(128, 32), 16)      # Bilder 8 × 32: zu schmal
        self.assertIn("spiele/huepfen/schluessel.png", bm.STREIFEN_PLAETZE)
        bm.pruefe_bildplatz("spiele/huepfen/schluessel.png", png(128, 64))            # breites Einzelbild (liegender Schlüssel)
        bm.pruefe_bildplatz("spiele/huepfen/stacheln.png", png(384, 64), 12)          # craftpix: 12 Bilder je 32 × 64
        for platz in ("spiele/huepfen/hintergrund.png", "spiele/huepfen/huegel.png", "spiele/murmel/stern.png"):
            self.assertNotIn(platz, bm.STREIFEN_PLAETZE)
        with self.assertRaises(ValueError):
            bm.pruefe_bildplatz("spiele/murmel/stern.png", png(128, 64), 2)
        with self.assertRaises(ValueError):
            bm.pruefe_bildplatz("spiele/huepfen/huegel.png", png(64, 32))             # Hügel bleiben quadratisch

    def test_hub_merkt_bilder_und_vergisst_beim_zuruecksetzen(self):
        ordner = tempfile.mkdtemp(prefix="ff-8158-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(MITTWOCH))
        hub.bildplatz_speichern("spiele/huepfen/stacheln.png", png(128, 32), 4)
        self.assertEqual(hub.bildplatz_bilder(), {"spiele/huepfen/stacheln.png": 4})
        eintrag = next(b for b in hub.bildplaetze() if b["platz"] == "spiele/huepfen/stacheln.png")
        self.assertEqual((eintrag["bilder"], eintrag["streifen"]), (4, True))
        nm = [b for g in hub.nachmalen_stand()["gruppen"] for b in g["bilder"] if b["platz"] == "spiele/huepfen/stacheln.png"][0]
        self.assertEqual(nm["bilder"], 4)                                         # Kinder-Archiv zeigt ein Bild, nicht den Streifen
        self.assertEqual(hub.bildplatz_bilder_aendern("spiele/huepfen/stacheln.png", 2)["bilder"], 2)
        with self.assertRaises(ValueError):
            hub.bildplatz_bilder_aendern("spiele/huepfen/stacheln.png", 3)
        with self.assertRaises(ValueError):
            hub.bildplatz_bilder_aendern("spiele/huepfen/muenze.png", 2)          # kein eigenes Bild da
        hub.bildplatz_speichern("spiele/huepfen/stacheln.png", png(32, 32))
        self.assertEqual(hub.bildplatz_bilder(), {})
        hub.bildplatz_speichern("spiele/huepfen/stacheln.png", png(128, 32), 4)
        hub.bildplatz_zuruecksetzen("spiele/huepfen/stacheln.png")
        self.assertEqual(hub.bildplatz_bilder(), {})

    def test_eigene_kachel_als_streifen_und_neue_arten(self):
        ordner = tempfile.mkdtemp(prefix="ff-8158k-")
        self.addCleanup(shutil.rmtree, ordner, True)
        hub = neuer_hub(ordner, Uhr(MITTWOCH))
        for art, zeichen in (("kiste", "K"), ("wunderblock-muenze", "?"), ("leiter", "H"), ("skateboard", "R"), ("batterie", "C"), ("erdloch", "d")):
            self.assertEqual(hl.ARTEN[art][0], zeichen)
        k = hub.huepfen_kachel_speichern("Glitzerstern", "#123456", "stern", png(1024, 64), bilder=16)   # 16 Bilder: breiter als 512 geht
        self.assertEqual(k["bilder"], 16)
        with self.assertRaises(ValueError):
            hub.huepfen_kachel_speichern("X", "#654321", "stern", png(96, 32), bilder=4)
        k = hub.huepfen_kachel_speichern("Glitzerstern", "#123456", "stern", None, kid=k["id"], bilder=8)   # nur die Zahl ändern
        self.assertEqual(k["bilder"], 8)
        karte = [" " * 20] * 9 + ["S" + chr(hl.EIGEN_START) + " " * 17 + "Z"] + ["#" * 20] * 2
        erg = hl.pruefe_karte(karte, hub.huepfen_kacheln())
        self.assertEqual(erg["eigen"][chr(hl.EIGEN_START)]["bilder"], 8)          # das Spiel erfährt die Zahl mit dem Level


class Sets(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8158s-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.wurzel = os.path.join(self.ordner, "sets")

    def anlegen(self, dateien):
        puffer = io.BytesIO()
        with zipfile.ZipFile(puffer, "w") as z:
            for n, d in dateien.items():
                z.writestr(n, d)
        p = os.path.join(self.ordner, "x.zip")
        with open(p, "wb") as f:
            f.write(puffer.getvalue())
        return hs.anlegen(self.wurzel, "Papas Welt", p)

    def test_alle_teile_sind_rollen(self):
        for n, *_ in bm.HUEPFEN_NEU:
            if n != "hintergrund":
                self.assertIn(n, hs.ROLLEN)
        self.assertEqual(hs.ROLLEN["schluessel"][1], "ding")

    def test_zuordnung_nach_dateinamen(self):
        namen = ["Mein Set/Gras.png", "Mein Set/Erde.png", "Mein Set/Block_in_der_Luft.png", "Mein Set/Tanne.png", "Mein Set/Grashalm.png",
                 "Mein Set/Stacheln.png", "Mein Set/Baum.png", "PNG/Sky_Ruins - Golden Key.png", "PNG/coin_01.png", "PNG/coin_02.png",
                 "PNG/Schlüssel.png", "PNG/tile12.png", "PNG/Tür.png"]
        s = self.anlegen({n: png(32, 32) for n in namen})
        rollen = {r: s["dateien"][d] for r, d in s["rollen"].items()}
        self.assertEqual(rollen["gras"], "Mein Set/Gras.png")
        self.assertEqual(rollen["erde"], "Mein Set/Erde.png")
        self.assertEqual(rollen["block"], "Mein Set/Block_in_der_Luft.png")
        self.assertEqual(rollen["baum2"], "Mein Set/Tanne.png")
        self.assertEqual(rollen["baum"], "Mein Set/Baum.png")
        self.assertEqual(rollen["halm"], "Mein Set/Grashalm.png")
        self.assertEqual(rollen["stacheln"], "Mein Set/Stacheln.png")
        self.assertEqual(rollen["schluessel"], "PNG/Schlüssel.png")              # genauer Name vor „… - Golden Key“
        self.assertEqual(rollen["muenze"], "PNG/coin_01.png")
        self.assertEqual(rollen["tuer"], "PNG/Tür.png")
        self.assertNotIn("PNG/tile12.png", rollen.values())

    def test_altes_set_ohne_zuordnung_bekommt_sie_beim_lesen(self):
        """„Papas Welt“ (vor 8.0.158 hochgeladen) hatte keine Rollen - das Spiel zeigte nur die Vorgaben."""
        s = self.anlegen({"Gras.png": png(), "Stacheln.png": png()})
        pfad = os.path.join(self.wurzel, s["id"], "set.json")
        with open(pfad, encoding="utf-8") as f:
            alt = json.load(f)
        alt["rollen"] = {}
        with open(pfad, "w", encoding="utf-8") as f:
            json.dump(alt, f)
        gelesen = hs.holen(self.wurzel, s["id"])
        self.assertEqual(set(gelesen["rollen"]), {"gras", "stacheln"})
        spiel = hs.fuer_spiel(gelesen)
        self.assertIn("stacheln", spiel["rollen"])

    def test_bilder_je_datei(self):
        s = self.anlegen({"Spikes.png": png(384, 64), "Gras.png": png()})
        d = s["rollen"]["stacheln"]
        s = hs.aendern(self.wurzel, s["id"], bilder={d: 12})
        self.assertEqual(hs.fuer_spiel(s)["bilder"], {"stacheln": 12})
        with self.assertRaises(ValueError):
            hs.aendern(self.wurzel, s["id"], bilder={d: 5})
        s = hs.aendern(self.wurzel, s["id"], bilder={d: None})                   # wieder automatisch
        self.assertEqual(hs.fuer_spiel(s)["bilder"], {})
        s = hs.rollen_bild(self.wurzel, s["id"], "muenze", png(192, 32), bilder=6)
        self.assertEqual(hs.fuer_spiel(s)["bilder"]["muenze"], 6)


class Oberflaeche(unittest.TestCase):
    def test_erkennung_im_browser_code(self):
        """Die Erkennung (Node): getrennte Bilder nebeneinander = Streifen; ein breites Motiv bleibt ein Bild."""
        skript = r"""
import { streifenErkennen, moeglicheAnzahlen } from "%s";
const w = 128, h = 32, a = new Uint8Array(w * h);
for (let k = 0; k < 4; k++) for (let y = 8; y < 32; y++) for (let x = 6; x < 26; x++) if (Math.abs(x - 16) < (y - 8) / 2 + k) a[y * w + k * 32 + x] = 255;
const b = new Uint8Array(128 * 64);                       // liegender Schlüssel: ein Balken quer durch
for (let y = 24; y < 40; y++) for (let x = 4; x < 124; x++) b[y * 128 + x] = 255;
const e = new Uint8Array(64 * 64); for (let i = 0; i < e.length; i++) e[i] = 255;
console.log(JSON.stringify([streifenErkennen(a, w, h), streifenErkennen(b, 128, 64), streifenErkennen(e, 64, 64), moeglicheAnzahlen(384, 64)]));
""" % os.path.join(REPO, "web", "js", "spiele", "streifen.js")
        try:
            aus = subprocess.run(["node", "--input-type=module", "-e", skript], capture_output=True, text=True, timeout=30)
        except FileNotFoundError:
            self.skipTest("node fehlt")
        self.assertEqual(aus.returncode, 0, aus.stderr)
        erkannt = json.loads(aus.stdout)
        self.assertEqual(erkannt[:3], [4, 1, 1])
        self.assertIn(12, erkannt[3])

    def test_spiel_eltern_und_archiv_nutzen_streifen(self):
        sp = lies("web", "js", "spiele", "huepfen.js")
        self.assertIn('import { streifenVonBild } from "./streifen.js"', sp)
        self.assertIn("animTakt();", sp)
        self.assertIn("const tx = (n) => P[n] || tex(n) || teil(n);", sp)                    # Set-Bild vor eigenem Bild-Platz
        self.assertIn("STREIFEN = d.streifen", sp)
        eh = lies("web", "js", "eltern-inhalte.js")
        self.assertIn('from "./spiele/streifen.js"', eh)                          # Eltern-Seite liefert nur /js/eltern*, /js/spiele/
        self.assertIn("/api/eltern/bildplatz-bilder", eh)
        self.assertIn('ding: "Gegenstände, Gegner, Ziel & Türen"', eh)
        self.assertIn("noch nichts zugeordnet", eh)
        self.assertIn("streifenVorschau", lies("web", "js", "spiele", "nachmalen.js"))
        self.assertIn('"/api/eltern/bildplatz-bilder"', lies("server", "fernsehfranzi", "web.py"))

    def test_alle_teile_haben_upload_und_archiv(self):
        """Jedes Zeichen mit Textur im Spiel hat einen Bild-Platz; das Kinder-Archiv zeigt alle Bild-Plätze von „Franzi hüpft“."""
        import re
        sp = lies("web", "js", "spiele", "huepfen.js")
        tex = re.search(r"const TEX_ZEICHEN = \{(.*?)\};", sp, re.S).group(1)
        namen = set(re.findall(r'"([a-z0-9-]+)"', tex)) | set(re.findall(r'tx\("([a-z0-9-]+)"\)', sp))
        archiv = {p for _, plaetze in bm.nachmal_gruppen() for p in plaetze}
        for n in namen:
            self.assertIn("spiele/huepfen/%s.png" % n, bm.BILDPLAETZE, n)
            self.assertIn("spiele/huepfen/%s.png" % n, archiv, n)
            self.assertTrue(os.path.isfile(os.path.join(REPO, "web", "bilder", "spiele", "huepfen", n + ".png")), n)
        self.assertIn("blitz", namen)
        self.assertIn('tx("skateboard")', sp)

    def test_editor_palette_ganz_sichtbar_suche_und_bilder(self):
        css = lies("web", "css", "eltern.css")
        self.assertIn(".le-gruppe { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);", css)
        ed = lies("web", "js", "eltern-level-editor.js")
        for teil in ('class: "le-suche"', "Zuletzt benutzt", "ERKLAERUNG", 'k: "Schlüssel: öffnet eine Tür', "🖼 Bilder", '"wheel"'):
            self.assertIn(teil, ed)
        self.assertIn('["Sammeln", "*MhkW"]', ed)


if __name__ == "__main__":
    unittest.main()
