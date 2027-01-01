"""v9 (P1): Personen-Profile - Umstieg von 8.x, Rückweg, Trennung der Daten, Wechsel und Umgehungsversuche.
Alle Daten sind erfunden."""

import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime

from test_v3_server import MITTWOCH, Attrappe, Uhr, neuer_hub

from fernsehfranzi import katalog, kern, profile, rechte, sicherung, web, zeitkonto

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALT = "156c3cd"                                   # 8.0.317, der Stand vor v9
PNG = b"\x89PNG\r\n\x1a\nerfunden"
NUR_V9 = {"eingang.json", "diamanten.json", "profile.json", "profile.sicher.json", "profile", "sicherungen", "migration.log"}


def schreibe(ordner, name, inhalt):
    pfad = os.path.join(ordner, name)
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad, "wb") as f:
        f.write(inhalt if isinstance(inhalt, bytes) else json.dumps(inhalt).encode())


def lies(ordner, name):
    with open(os.path.join(ordner, name), encoding="utf-8") as f:
        return json.load(f)


def alter_ordner(ordner):
    """Datenordner, wie ihn 8.x nach Monaten hinterlässt (erfunden)."""
    schreibe(ordner, "einstellungen.json", {
        "schema": 1, "schema_zeit": 34, "name": "Testkind", "untertitel": "Mein Fernseher", "gaming_46": True,
        "zeit": {"budget_min": {"schultag": 90, "frei": 150}, "bundesland": "HE", "sperrzeiten": [
            {"name": "Nacht", "von": "20:00", "bis": "07:00", "tage": [0, 1, 2, 3, 4, 5, 6], "id": "nacht"}]},
        "whitelist": {"zusatz": ["example.org"], "browser_sperre": True}, "franzi": {"aktiv": True},
        "startseite": {"lieblinge": ["spiel-malen"], "thema": "huegel", "ansicht": "konsole"},
        "telegram": {"aktiv": False, "token": "erfunden", "kontakte": []}, "unbekanntes_feld": {"bleibt": [1, 2]}})
    schreibe(ordner, "apps.json", [dict(a, aktiv=True) for a in katalog.VORGABE])
    konto = zeitkonto.Zeitkonto()
    konto.bonus_frei(MITTWOCH, 10, "Test")
    schreibe(ordner, "zeitkonto.json", konto.zustand)
    # Snake gibt es nicht mehr: Der Start erstattet 8 Diamanten und meldet es (34 → 42)
    schreibe(ordner, "meintag.json", {"datum": "2026-11-18", "sterne": 34, "verdient": 40})
    schreibe(ordner, "franzi.json", {"besitz": ["spiel-snake", "spiel-memory"]})
    schreibe(ordner, "lernstand.json", {"themen": {}})
    schreibe(ordner, "gutscheine.json", {})
    schreibe(ordner, "kalender.json", [])
    schreibe(ordner, "zeichnungen/bild-1.png", PNG)
    schreibe(ordner, "lieder/lied-1.json", {"titel": "Testlied"})


def bild_von(ordner):
    aus = {}
    for wo, _, namen in os.walk(ordner):
        for n in namen:
            pfad = os.path.join(wo, n)
            with open(pfad, "rb") as f:
                aus[os.path.relpath(pfad, ordner)] = f.read()
    return aus


class Fall(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-profile-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.uhr = Uhr(MITTWOCH)

    def hub(self, ordner=None):
        h = neuer_hub(ordner or self.ordner, self.uhr)
        h.richtlinie_im_hintergrund = h.richtlinie_aktualisieren       # kein Faden, der den Testordner überlebt
        return h

    def familie(self, **geraet):
        """Hub mit altem Kind (p1, kind) und einem kleinen Geschwisterkind (p2, klein)."""
        alter_ordner(self.ordner)
        h = self.hub()
        h.pin_festlegen("482913", erster_start_am_tv=True)
        h.profile.anlegen({"name": "Klein", "stufe": "klein"})
        if geraet:
            h.profile.geraet(geraet)
        return h


class Umstieg(Fall):
    def test_vorhandenes_kind_wird_das_erste_profil(self):
        alter_ordner(self.ordner)
        vorher = bild_von(self.ordner)
        h = self.hub()
        v = lies(self.ordner, "profile.json")
        self.assertEqual([(p["id"], p["stufe"], p["stamm"]) for p in v["profile"]], [("p1", "kind", True)])
        self.assertTrue(v["kindergeraet"], "Kindergerät ist ab Werk an")
        self.assertEqual(h.profile.fuer_status()["name"], "Testkind")
        self.assertFalse(h.profile.fuer_status()["mehrere"])
        sicher = os.path.join(self.ordner, "sicherungen", "vor-v9")
        self.assertEqual(os.stat(sicher).st_mode & 0o777, 0o700)
        for name, inhalt in vorher.items():
            if "/" not in name and name.endswith(".json"):
                with open(os.path.join(sicher, name), "rb") as f:
                    self.assertEqual(f.read(), inhalt, "Sicherung ist der Stand vor jeder Umstellung: " + name)
        self.assertEqual(lies(self.ordner, "einstellungen.json")["unbekanntes_feld"], {"bleibt": [1, 2]})

    def test_wiederholbar(self):
        alter_ordner(self.ordner)
        self.hub()
        eins = bild_von(self.ordner)
        self.hub()
        zwei = bild_von(self.ordner)
        for d in (eins, zwei):
            d.pop("kiosk-token", None)
        self.assertEqual(eins, zwei)

    def test_neuinstallation_ohne_sicherung(self):
        self.hub()
        self.assertFalse(os.path.exists(os.path.join(self.ordner, "sicherungen", "vor-v9")))
        self.assertEqual(lies(self.ordner, "profile.json")["profile"][0]["stufe"], "kind")

    def test_abgebrochene_sicherung_beginnt_neu(self):
        alter_ordner(self.ordner)
        schreibe(self.ordner, "sicherungen/vor-v9.neu/halb.json", {})
        self.hub()
        self.assertFalse(os.path.exists(os.path.join(self.ordner, "sicherungen", "vor-v9", "halb.json")))

    def test_beschaedigtes_verzeichnis_nimmt_die_kopie(self):
        self.familie()
        schreibe(self.ordner, "profile.json", b"{kaputt")
        self.assertEqual(len(self.hub().profile.ablage.v["profile"]), 2)

    def test_verlorenes_verzeichnis_gilt_als_strengste_stufe(self):
        self.familie()
        for n in ("profile.json", "profile.sicher.json"):
            os.remove(os.path.join(self.ordner, n))
        h = self.hub()
        self.assertEqual(h.profile.recht()["stufe"], "klein")
        self.assertTrue(h.profile.kindergeraet)
        self.assertEqual(h.profile.anlegen({"name": "Neu", "stufe": "kind"})["id"], "p3", "alter Ordner p2 bleibt unberührt")

    def test_neuere_version_wird_nicht_angefasst(self):
        alter_ordner(self.ordner)
        schreibe(self.ordner, "profile.json", {"schema": 99})
        with self.assertRaises(ValueError):
            self.hub()
        self.assertEqual(lies(self.ordner, "profile.json"), {"schema": 99})


ABLAUF = r"""
import json, os, random, sys
sys.path.insert(0, os.path.join(sys.argv[1], "tests"))
from test_v3_server import *
random.seed(9)
uhr = Uhr(MITTWOCH)
h = neuer_hub(sys.argv[2], uhr)
h.programm_which = lambda name: "/usr/games/" + name                  # 9.1: ohne Programm keine Kachel
aus = {"start": h.starte("spiel-malen")}
for _ in range(60):
    uhr.weiter(5); h.tick()
h.zurueck()
h.franzi_stand(besuch=True)
h.einstellungen["untertitel"] = "Geändert"
h.einstellungen_aendern({"untertitel": "Geändert"})
h.speichere_konto(); h.familie.speichern(sofort=True)
s = h.status(); s.pop("profil", None); s.pop("eingang", None); s.pop("video_extern", None)      # video_extern: bis v8 für Firefox
for m in s["meldungen"]: m.pop("art", None)                            # v9: Nachricht oder Benachrichtigung
aus.update(status=s, konto=h.konto.zustand, tag=h.meintag(), kacheln=h.kacheln())
print("ERGEBNIS" + json.dumps(aus, sort_keys=True, default=str))
"""


class Rueckweg(Fall):
    @classmethod
    def setUpClass(cls):
        cls.alt = tempfile.mkdtemp(prefix="ff-8x-")
        cls.addClassCleanup(shutil.rmtree, cls.alt, True)
        a = subprocess.run(["git", "-C", REPO, "archive", ALT, "server", "tests/test_v3_server.py"], capture_output=True)
        if a.returncode:
            raise unittest.SkipTest("Stand 8.0.317 (%s) ist in diesem Klon nicht da" % ALT)
        subprocess.run(["tar", "-x", "-C", cls.alt], input=a.stdout, check=True)

    def ablauf(self, repo, ordner):
        p = subprocess.run([sys.executable, "-c", ABLAUF, repo, ordner], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(p.returncode, 0, p.stderr[-3000:])
        return json.loads(p.stdout.split("ERGEBNIS")[1])

    def test_mit_einem_profil_genau_wie_8x(self):
        zwei = tempfile.mkdtemp(prefix="ff-profile-")
        self.addCleanup(shutil.rmtree, zwei, True)
        alter_ordner(self.ordner)
        alter_ordner(zwei)
        vorher, nachher = self.ablauf(self.alt, self.ordner), self.ablauf(REPO, zwei)
        # v9 benennt eine Kachel um: „Tonstudio“ meint jetzt das ganze Studio (Kennung und Sprechnamen bleiben)
        def kachel(d, kid):
            return next(k for k in (d["kacheln"].values() if isinstance(d["kacheln"], dict) else d["kacheln"]) if k["id"] == kid)
        self.assertEqual(kachel(vorher, "spiel-lieder").pop("name"), "Tonstudio")
        self.assertEqual(kachel(nachher, "spiel-lieder").pop("name"), "Takte bauen")
        alte = kachel(vorher, "spiel-musikstudio").pop("sprachnamen")
        self.assertEqual(kachel(nachher, "spiel-musikstudio").pop("sprachnamen")[:len(alte)], alte)
        self.assertEqual(kachel(vorher, "spiel-lernen").pop("name"), "Lernspiele")
        self.assertEqual(kachel(nachher, "spiel-lernen").pop("name"), "Lernort")
        self.assertFalse(nachher["status"].pop("tablett")["da"])              # 9.0.4: neues Feld, 8.x kennt es nicht
        self.assertIn("stand", nachher["status"].pop("diamanten"))             # 9.0.6: ebenso
        self.assertEqual(nachher["status"].pop("timer"), [])                   # 9.3: ebenso
        self.assertTrue(nachher["tag"].pop("belohnungen"))
        self.assertIsNotNone(vorher["tag"].pop("tausch"))                      # 9.0.6: Zeit gibt es nur noch von den Eltern
        self.assertIn("Diamanten", kachel(nachher, "spiel-konto").pop("zusatz"))    # 9.1: Die Kachel sagt, wie es steht
        neue = {"spiel-zauberstift", "spiel-insel", "spiel-tierrettung", "spiel-atelier", "spiel-schatzkiste", "spiel-fit", "spiel-aufgaben"}      # 9.2, 9.3: neue Spiele, 8.x kennt sie nicht
        nachher["kacheln"] = {i: k for i, k in nachher["kacheln"].items() if k["id"] not in neue} if isinstance(nachher["kacheln"], dict) else [k for k in nachher["kacheln"] if k["id"] not in neue]
        self.assertEqual(vorher, nachher)
        alt, neu = bild_von(self.ordner), bild_von(zwei)
        for d in (alt, neu):
            for n in list(d):
                if n.split(os.sep)[0] in NUR_V9 | {"kiosk-token"}:
                    del d[n]
        self.assertEqual(sorted(alt), sorted(neu))
        merker = b'  "bereiche_902": true,\n'                                        # 9.0.2: einmaliger Schritt, 8.x übergeht den Eintrag
        self.assertIn(merker, neu["einstellungen.json"])
        neu["einstellungen.json"] = neu["einstellungen.json"].replace(merker, b"")
        merker = b'  "bereiche_91": true,\n'                                         # 9.1: ebenso
        self.assertIn(merker, neu["einstellungen.json"])
        neu["einstellungen.json"] = neu["einstellungen.json"].replace(merker, b"")
        merker = b'  "migration_diamantenkarte": true,\n'                              # 9.0.6: ebenso
        self.assertIn(merker, neu["einstellungen.json"])
        neu["einstellungen.json"] = neu["einstellungen.json"].replace(merker, b"")
        merker = b'  "migration_plankarte": true,\n'                                   # v10: ebenso
        self.assertIn(merker, neu["einstellungen.json"])
        neu["einstellungen.json"] = neu["einstellungen.json"].replace(merker, b"")
        self.assertIn(b'  "lern_dia": 0,\n', neu["familie.json"])                      # 9.0.6: Diamanten fürs Lernen, ebenso
        neu["familie.json"] = neu["familie.json"].replace(b'  "lern_dia": 0,\n', b"")
        for n in alt:
            self.assertEqual(alt[n], neu[n], n)

    def test_8x_liest_den_ordner_nach_v9_ohne_umbau(self):
        h = self.familie()
        h.profile.wechseln("p1", eltern=True)
        h.meintag_zustand["probe_v9"] = 1
        h._meintag_speichern()
        h.konto.bonus_frei(self.uhr(), 15, "Test")
        h.speichere_konto()
        konto = json.loads(json.dumps(h.konto.zustand, default=str))
        aus = self.ablauf(self.alt, self.ordner)
        self.assertEqual(konto["bonus_min"], 25)
        self.assertEqual(aus["status"]["name"], "Testkind")
        self.assertEqual(aus["start"][0], True, aus["start"])
        self.assertEqual(aus["konto"]["bonus_min"], konto["bonus_min"])
        self.assertEqual(lies(self.ordner, "meintag.json")["probe_v9"], 1)
        # und wieder vorwärts: das zweite Profil ist noch da
        self.assertEqual(len(self.hub().profile.ablage.v["profile"]), 2)

    def test_stand_von_vor_v9_wiederherstellen(self):
        alter_ordner(self.ordner)
        vorher = bild_von(self.ordner)
        h = self.hub()
        h.profile.anlegen({"name": "Klein", "stufe": "klein"})
        h.diamanten_geben(1, "Test", "test", "t1")
        self.assertEqual(profile.main(["status", self.ordner]), 0)
        self.assertEqual(profile.main(["wiederherstellen", self.ordner]), 0)
        nachher = bild_von(self.ordner)
        oben = {n: i for n, i in nachher.items() if os.sep not in n and n.endswith(".json")}
        self.assertEqual(oben, {n: i for n, i in vorher.items() if os.sep not in n})
        self.assertEqual(nachher["zeichnungen/bild-1.png"], PNG)
        self.assertTrue(any("p2" + os.sep in n for n in nachher if n.startswith("sicherungen")), "nichts gelöscht")
        self.assertEqual(profile.main(["wiederherstellen", self.ordner]), 1)
        self.ablauf(self.alt, self.ordner)


class Trennung(Fall):
    def test_jede_person_hat_ihre_eigenen_daten(self):
        h = self.familie()
        dateien = bild_von(self.ordner)
        self.assertTrue(h.profile.wechseln("p2", eltern=True).erlaubt)
        self.assertEqual(h.status()["name"], "Klein")
        self.assertFalse([a["id"] for a in h.katalog if a.get("aktiv")], "neues Profil: alle Apps aus")
        self.assertEqual(h.diamanten.stand, 0)
        h.diamanten_geben(7, "Test", "test", "t1")
        h.konto.bonus_frei(self.uhr(), 30, "Test")
        h.speichere_konto()
        h.einstellungen["untertitel"] = "vom Kleinen"
        h.einstellungen["ton"] = {"ziel": "hdmi"}
        h.einstellungen_schreiben()
        neu = bild_von(self.ordner)
        for n in ("meintag.json", "zeitkonto.json", "apps.json", "zeichnungen/bild-1.png"):
            self.assertEqual(json.loads(neu[n]) if n.endswith("n") and n.endswith("json") else neu[n],
                             json.loads(dateien[n]) if n.endswith("json") else dateien[n], n)
        haupt = lies(self.ordner, "einstellungen.json")
        self.assertEqual((haupt["name"], haupt["untertitel"], haupt["ton"]), ("Testkind", "Mein Fernseher", {"ziel": "hdmi"}))
        self.assertNotIn("ton", lies(self.ordner, "profile/p2/einstellungen.json"), "Gerät gehört nicht zur Person")
        h.profile.wechseln("p1", eltern=True)
        self.assertEqual((h.status()["name"], h.einstellungen["ton"]), ("Testkind", {"ziel": "hdmi"}))
        self.assertEqual((h.meintag_zustand.get("sterne"), h.diamanten.stand), (42, 42))
        h.profile.wechseln("p2", eltern=True)
        self.assertEqual((h.meintag_zustand["sterne"], h.diamanten.stand), (7, 7))

    def test_alle_personen_attribute_gibt_es(self):
        h = self.familie()
        self.assertEqual([a for a in profile.PERSON_ATTRIBUTE if a not in h.__dict__], [])

    def test_person_laden_setzt_nur_bekannte_attribute(self):
        """Neues in _person_laden muss in PERSON_ATTRIBUTE stehen, sonst wandert es beim Wechsel zur nächsten Person."""
        h = self.familie()
        vorher = {k: id(v) for k, v in h.__dict__.items()}
        h._person_laden()
        self.assertEqual({k for k, v in h.__dict__.items() if vorher.get(k) != id(v)} - set(profile.PERSON_ATTRIBUTE)
                         - {"profile"}, set())

    def test_ladefehler_bleibt_beim_alten_profil(self):
        h = self.familie()
        h.profile.wechseln("p1", eltern=True)
        h.profile._beiseite.clear()
        h._lade_katalog = lambda: 1 / 0
        self.assertFalse(h.profile.wechseln("p2", eltern=True).erlaubt)
        self.assertEqual((h.profile.recht()["id"], h.status()["name"]), ("p1", "Testkind"))

    def test_drei_unabhaengige_einstellungen(self):
        h = self.familie(kindergeraet=False)
        for stufe, ansicht, franzi in itertools.product(rechte.STUFEN, profile.OBERFLAECHEN, profile.FRANZI):
            with self.subTest(stufe=stufe, ansicht=ansicht, franzi=franzi):
                h.profile.aendern({"id": "p2", "stufe": stufe, "oberflaeche": ansicht, "franzi": franzi})
                k = h.profile.kurz(h.profile.ablage.finde("p2"))
                self.assertEqual((k["stufe"], k["oberflaeche"], k["franzi"]), (stufe, ansicht, franzi))
        self.assertEqual(h.profile.kurz(h.profile.ablage.finde("p1"))["name"], "Testkind")

    def test_erwachsenes_profil_laeuft(self):
        h = self.familie(kindergeraet=False)
        pid = h.profile.anlegen({"name": "Gross", "stufe": "erwachsen"})["id"]
        self.assertTrue(h.profile.wechseln(pid, eltern=True).erlaubt)
        h.tick()
        h.status()

    def test_loeschen_hebt_die_dateien_auf(self):
        h = self.familie()
        with self.assertRaises(ValueError):
            h.profile.loeschen("p1")
        h.profile.wechseln("p1", eltern=True)
        h.profile.loeschen("p2")
        self.assertFalse(os.path.exists(os.path.join(self.ordner, "profile", "p2")))
        self.assertTrue([n for n in os.listdir(os.path.join(self.ordner, "sicherungen")) if n.startswith("profil-p2-")])
        self.assertEqual(h.profile.anlegen({"name": "Neu", "stufe": "kind"})["id"], "p3", "Kennungen kommen nie wieder")


class Strengstes(Fall):
    def test_nach_neustart_gilt_das_strengste(self):
        h = self.familie()
        h.profile.wechseln("p1", eltern=True)
        self.assertEqual(self.hub().profile.recht()["id"], "p2")

    def test_nach_leerlauf(self):
        h = self.familie()
        h.profile.wechseln("p1", eltern=True)
        self.uhr.weiter(9 * 60)
        h.tick()
        self.assertEqual(h.profile.recht()["id"], "p1")
        self.uhr.weiter(2 * 60)
        h.tick()
        self.assertEqual(h.profile.recht()["id"], "p2")

    def test_film_darf_laenger_still_sein(self):
        h = self.familie()
        h.profile.wechseln("p1", eltern=True)
        h.aktuell = "archiv"
        h.profile.takt(60 * 60)
        self.assertEqual(h.profile.recht()["id"], "p1")
        h.profile.takt(3 * 60 * 60)
        self.assertEqual(h.profile.recht()["id"], "p2")

    def test_schlafender_fernseher(self):
        h = self.familie()
        h.profile.wechseln("p1", eltern=True)
        h.schlafen = True
        h.profile.takt(0)
        self.assertEqual(h.profile.recht()["id"], "p2")

    def test_kindergeraet_wieder_an_wirft_erwachsene_hinaus(self):
        h = self.familie(kindergeraet=False)
        pid = h.profile.anlegen({"name": "Gross", "stufe": "erwachsen"})["id"]
        h.profile.wechseln(pid, eltern=True)
        h.profile.geraet({"kindergeraet": True})
        self.assertEqual(h.profile.recht()["id"], "p2")
        self.assertNotIn(pid, [p["id"] for p in h.profile.fuer_tv()["profile"]])
        self.assertFalse(h.profile.wechseln(pid, eltern=True).erlaubt, "auch nicht mit PIN")

    def test_kleines_profil_startet_kein_internet(self):
        h = self.familie()
        for a in h.katalog:
            a["aktiv"] = True
        self.assertEqual(h.profile.recht()["id"], "p1")
        h.profile.aendern({"id": "p1", "stufe": "klein"})
        with open(kern.__file__, encoding="utf-8") as f:
            quelle = f.read()
        for app in ("spiel-browser", "spiel-handys", "spiel-wecker"):
            self.assertIn('"id": "%s"' % app, quelle, "Kennung gibt es noch")
            ok, grund, art = h._start_app({"id": app, "zeit": "frei"}, self.uhr(), True)
            self.assertEqual((ok, art, bool(grund)), (False, "recht", True))


class Sicherung(Fall):
    def test_ein_profil_format_wie_8x(self):
        alter_ordner(self.ordner)
        inhalt = sicherung.pruefen(self.hub().sicherung_erstellen())
        self.assertFalse([n for n in inhalt if n.startswith("profil")])

    def test_mehrere_profile_hin_und_zurueck(self):
        h = self.familie()
        schreibe(self.ordner, "profile/p2/zeichnungen/bild-2.png", PNG)
        h.profile.geraet({"kindergeraet": False})
        inhalt = sicherung.pruefen(h.sicherung_erstellen())
        self.assertIn("profile/p2/zeichnungen/bild-2.png", inhalt)
        self.assertNotIn(b"erfunden\"", inhalt["einstellungen.json"], "Token bleibt draußen")
        ziel = tempfile.mkdtemp(prefix="ff-profile-")
        self.addCleanup(shutil.rmtree, ziel, True)
        anders = neuer_hub(ziel, self.uhr)
        anders.profile.anlegen({"name": "Andere Person", "stufe": "kind"})
        schreibe(ziel, "profile/p2/lieder/fremd.json", {})
        p = lies(ziel, "profile.json")
        p["profile"][1]["angelegt"] = "2026-01-01T00:00:00"
        schreibe(ziel, "profile.json", p)
        sicherung.passt(ziel, inhalt)
        sicherung.einspielen(ziel, inhalt, "")
        neu = neuer_hub(ziel, self.uhr)
        self.assertEqual([x["name"] for x in neu.profile.fuer_eltern()["profile"]], ["Testkind", "Klein"])
        self.assertTrue(neu.profile.kindergeraet, "die Sicherung lockert das Gerät nicht")
        self.assertFalse(os.path.exists(os.path.join(ziel, "profile", "p2", "lieder")), "Personen mischen sich nicht")
        self.assertTrue([n for n in bild_von(ziel) if n.startswith("sicherungen") and n.endswith("fremd.json")])

    def test_gefaelschte_sicherung(self):
        h = self.familie()
        gut = sicherung.pruefen(h.sicherung_erstellen())
        for name in ("profile/p2/../../pin.json", "profile/p2/pin.json", "profile/px/apps.json", "profile/p9/apps.json"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                import io
                import zipfile
                puffer = io.BytesIO()
                with zipfile.ZipFile(puffer, "w") as z:
                    for n, roh in dict(gut, **{name: b"{}"}).items():
                        z.writestr(n, roh)
                sicherung.pruefen(puffer.getvalue())


class Netz(Fall):
    """Familie hinter dem Server des Fernsehers."""

    def setUp(self):
        super().setUp()
        self.h = self.familie()
        self.server = web.baue_server(web.KioskHandler, self.h, os.path.join(REPO, "web"),
                                      os.path.join(self.ordner, "zeichnungen"), ("127.0.0.1", 0))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ruf(self, pfad, daten=None, token=True, eltern=None, profil="aktiv"):
        """``profil``: für wen die Seite geladen wurde ("aktiv": sie ist auf dem neuesten Stand, None: sie sagt es nicht)."""
        kopf = {"Content-Type": "application/json"}
        if profil:
            kopf["X-FF-Profil"] = self.aktiv() if profil == "aktiv" else profil
        if token:
            kopf["X-FF-Token"] = self.h.token
        if eltern:
            kopf["X-FF-Eltern"] = eltern
        frage = urllib.request.Request("http://127.0.0.1:%d%s" % (self.server.server_address[1], pfad), headers=kopf,
                                       data=None if daten is None else json.dumps(daten).encode())
        try:
            with urllib.request.urlopen(frage, timeout=10) as a:
                return a.status, json.loads(a.read())
        except urllib.error.HTTPError as fehler:
            return fehler.code, json.loads(fehler.read())

    def aktiv(self):
        return self.h.profile.recht()["id"]

    def anmelden(self):
        return self.ruf("/api/eltern/anmelden", {"pin": "482913"})[1]["token"]

    def klein(self):
        self.h.profile.wechseln("p2", eltern=True)


class Umgehung(Netz):
    """Wie ein findiges Kind es versuchen würde."""

    def test_wechsel_braucht_die_pin(self):
        self.klein()
        code, a = self.ruf("/api/profil/wechseln", {"id": "p1"})
        self.assertEqual((code, a["braucht_pin"], self.aktiv()), (403, True, "p2"))
        for falsch in ("000000", "", None, True, 482914, ["482913"]):
            self.assertEqual(self.ruf("/api/profil/wechseln", {"id": "p1", "pin": falsch})[0], 403)
        self.assertEqual(self.aktiv(), "p2")

    def test_falsche_pins_sperren_wie_bei_der_anmeldung(self):
        self.klein()
        for _ in range(12):
            self.ruf("/api/profil/wechseln", {"id": "p1", "pin": "000000"})
        self.assertEqual(self.ruf("/api/profil/wechseln", {"id": "p1", "pin": "482913"})[0], 403)
        self.assertEqual(self.aktiv(), "p2")

    def test_richtige_pin_wechselt_und_laesst_keine_sitzung_offen(self):
        self.klein()
        code, a = self.ruf("/api/profil/wechseln", {"id": "p1", "pin": "482913"})
        self.assertEqual((code, a["profil"]["id"]), (200, "p1"))
        self.assertEqual(self.h.sitzungen, {})

    def test_auch_zum_strengsten_gilt_dessen_pin_einstellung(self):
        self.assertEqual(self.aktiv(), "p1")
        code, a = self.ruf("/api/profil/wechseln", {"id": "p2"})
        self.assertEqual((code, a["braucht_pin"], self.aktiv()), (403, True, "p1"))
        self.h.profile.aendern({"id": "p2", "ohne_pin": True})
        self.assertEqual(self.ruf("/api/profil/wechseln", {"id": "p2"})[0], 200)

    def test_erfundene_sitzung_und_fehlender_token(self):
        self.klein()
        self.assertEqual(self.ruf("/api/profil/wechseln", {"id": "p1"}, eltern="erfunden")[0], 403)
        self.assertEqual(self.ruf("/api/profil/wechseln", {"id": "p2"}, token=False)[0], 403)
        self.assertEqual(self.ruf("/api/eltern/profil-aendern", {"id": "p2", "stufe": "jugend"})[0], 401)
        self.assertEqual(self.ruf("/api/eltern/profile")[0], 401)
        self.assertEqual(self.h.profile.recht()["stufe"], "klein")

    def test_unsinnige_kennungen(self):
        for pid in ("p9", "", None, "../p1", {"id": "p1"}, 1):
            self.assertEqual(self.ruf("/api/profil/wechseln", {"id": pid, "pin": "482913"})[0], 403)

    def test_kindergeraet_verhindert_erwachsene_auch_fuer_eltern(self):
        t = self.anmelden()
        code, a = self.ruf("/api/eltern/profil-anlegen", {"name": "Gross", "stufe": "erwachsen"}, eltern=t)
        self.assertEqual((code, a["fehler"]), (400, rechte.KINDERGERAET))
        self.assertEqual(self.ruf("/api/eltern/profil-aendern", {"id": "p1", "stufe": "erwachsen"}, eltern=t)[0], 400)
        self.assertEqual(self.ruf("/api/eltern/profil-geraet", {"kindergeraet": "nein"}, eltern=t)[0], 400)
        self.assertEqual(self.ruf("/api/eltern/profil-geraet", {"kindergeraet": False}, eltern=t)[0], 200)
        self.assertEqual(self.ruf("/api/eltern/profil-anlegen", {"name": "Gross", "stufe": "erwachsen"}, eltern=t)[0], 200)

    def test_verbotene_routen_des_kleinen_profils(self):
        self.klein()
        for pfad, daten in (("/api/browser", None), ("/api/browser/oeffne", {"url": "https://example.org"}),
                            ("/api/telegram/senden", {"text": "hallo"}), ("/api/wecker", {}), ("/api/kind/loeschen", {}),
                            ("/api/post/gespraeche", None)):
            with self.subTest(pfad=pfad):
                code, a = self.ruf(pfad, daten)
                self.assertEqual(code, 403)
                self.assertTrue(a["fehler"] and a["recht"])
        self.assertEqual(self.ruf("/api/status")[0], 200)

    def test_nicht_zugeordnete_route_ist_verboten(self):
        klasse = self.server.RequestHandlerClass
        klasse.routen_tabelle()[("GET", "/api/neu-und-vergessen")] = lambda s, q: s.json({"ok": True})
        self.assertEqual(self.ruf("/api/neu-und-vergessen")[0], 403)
        self.assertEqual(self.ruf("/api/gibt-es-nicht")[0], 404)

    def test_app_eines_anderen_profils_starten(self):
        self.klein()
        self.assertNotEqual(self.ruf("/api/start", {"app": "spiel-malen"})[1].get("ok"), True)
        self.assertIsNone(self.h.aktuell)

    def test_oberflaeche_nur_aus_der_auswahl(self):
        self.assertEqual(self.ruf("/api/profil/anzeige", {"oberflaeche": "klar"})[0], 400)
        t = self.anmelden()
        self.ruf("/api/eltern/profil-aendern", {"id": "p1", "wahl": {"oberflaechen": ["klar"], "franzi": []}}, eltern=t)
        self.assertEqual(self.ruf("/api/profil/anzeige", {"oberflaeche": "klar"})[1]["profil"]["oberflaeche"], "klar")
        self.assertEqual(self.ruf("/api/profil/anzeige", {"franzi": "aus"})[0], 400)

    def test_veraltete_elternseite_trifft_nicht_die_falsche_person(self):
        t = self.anmelden()
        self.assertEqual(self.ruf("/api/eltern/daten", eltern=t)[0], 200)
        self.klein()
        code, _ = self.ruf("/api/eltern/bonus", {"art": 15}, eltern=t)
        self.assertEqual(code, 409)
        self.ruf("/api/eltern/daten", eltern=t)
        self.assertNotEqual(self.ruf("/api/eltern/bonus", {"art": 15}, eltern=t)[0], 409)

    def test_wechsel_beendet_was_laeuft(self):
        self.assertTrue(self.h.starte("spiel-malen")[0])
        self.klein()
        self.assertIsNone(self.h.aktuell)

    def test_zeichnungen_des_aktiven_profils(self):
        schreibe(self.ordner, "zeichnungen/20261118-150000.png", PNG)
        self.assertTrue(self.ruf("/api/zeichnungen")[1]["zeichnungen"])
        self.klein()
        self.assertEqual(self.ruf("/api/zeichnungen")[1]["zeichnungen"], [])


if __name__ == "__main__":
    unittest.main()
