"""v9 (P11): „Was sehen meine Eltern?“ - stimmt mit dem überein, was die Eltern-Seite wirklich liefert, und bleibt vollständig."""
import json
import os
import re
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import einblick, nutzung, telegram  # noqa: E402
from test_v9_jugend import hub_fuer, oeffne_tv, sync_playwright  # noqa: E402

# Von Hand eingeordnet: Karte der Übersicht oder "" = sagt nichts über die Person (Technik, Vorlagen, Einstellungen der Eltern).
# Schlägt der Test hier fehl, zeigt die Eltern-Seite etwas Neues: Gehört es zur Person, muss es in einblick.py stehen.
ROUTEN = {"": """telegram-seite datenseite archiv musikshop-ordner band-songs bildersatz bildersatz-vorlage.zip bluetooth cec-test drucker-suche tablett fernbedienung hardware hintergrund-ordner huepfen-figuren
              huepfen-gegner huepfen-kacheln huepfen-sets huepfen-vorlagen.zip klaenge-eigen leistung medien medien-bild metadaten metadaten-filme
              programme qr radar scraper spiel-vorlagen.zip sprache stimme-probe wecker-toene wetter/orte bass-linien""",
          "nutzung": "daten statistik profile retro retro/abzeichen", "bild": "bildschirm", "filme": "videothek videothek-woche", "internet": "whitelist",
          "familie": "postfach postfach-faden vereinbarung", "mail": "post post-bild", "lernen": "lernen news lernen/urkunde bass-abenteuer schule/konto",
          "belohnung": "sterne franzi-jetzt franzi-laune musikshop retroshop andenken schatzkiste", "meintag": "kalender", "nacht": "schlaf franzi-laerm", "geraet": "sicherung",
          "kreativ": """auftritt-audio drucken druck-bild huepfen-level huepfen-level-bild huepfen-level-editor klang-archiv kreativ lied-aufnahme lieder meine-musik
                     musik-datei zeichnungen"""}
FELDER = {"": """einrichtung_offen version englisch_ton telegram_unbekannt telegram_stoerung empfaenger ton_jetzt kopfhoerer telegram_meldungen
              einstellungen regeln apps spielzimmer bundeslaender ferien_bekannt_bis archiv bildschirm erst_dann kachel_reihenfolge playlisten
              metadaten_stand update klang_arten klang_ereignisse klang_pakete design wetter schule kinderwelten radar news franzi franzi_katalog
              meintag_faecher gesperrt sperr_ausnahmen familie band_songs zeit_pruefen youtube leistung sperrzeiten_jetzt speicher klaenge
              hintergruende bildplaetze adressen shop_regale tls programme sonder_bis""",
          "nutzung": "heute woche wochenkonto", "internet": "domains fragen", "geraet": "pin_fehler_heute",
          "familie": "telegram_fragen postfach_offen postfach telegram_verlauf nachrichten_stand meldungen vereinbarung",
          "meintag": "meintag meintag_heute meintag_verlauf wecker wecker_naechster", "lernen": "lernwoche bass_tagebuch lernen_heute_min lernstand",
          "belohnung": "sticker gutscheine franzi_besitz belohnungen zeittausch", "kreativ": "album zeichnungen_gesehen musik_bitten druck_bitten"}
CHATS = [{"id": 1, "name": "Mama", "symbol": "👩", "eltern": True, "meldungen": {"zeit": False}},
         {"id": 2, "name": "Lena", "symbol": "🦊", "eltern": False, "mitlesen": True, "darf_schreiben": True},
         {"id": 3, "name": "Tim", "symbol": "🐻", "eltern": False, "mitlesen": False, "darf_schreiben": True}]


def einsortiert(tafel):
    return {n: k for k, text in tafel.items() for n in text.split()}


class Uebersicht(unittest.TestCase):
    def karten(self, h):
        return {k["id"]: k for k in einblick.uebersicht(h)["karten"]}

    def test_alles_was_die_eltern_seite_liefert_ist_eingeordnet(self):
        with open(os.path.join(REPO, "server", "fernsehfranzi", "web.py"), encoding="utf-8") as f:
            routen = set(re.findall(r'\("GET", "/api/eltern/([^"]+)"\)', f.read()))
        h = hub_fuer(self)
        if hasattr(h, "mein_plan"):
            self.assertIn("meins", self.karten(h))
            routen.discard("mein-plan")
        self.assertEqual(routen ^ set(einsortiert(ROUTEN)), set())
        felder = set(h.eltern_daten()) - {"meintag_blick"}        # nur Schalter der Eltern für Morgen- und Abend-Blick
        self.assertEqual(felder ^ set(einsortiert(FELDER)), set())
        da = set(self.karten(h)) | {"mail"}                       # E-Mail steht nur da, wenn ein Konto eingerichtet ist
        self.assertEqual((set(ROUTEN) | set(FELDER)) - {""} - da, set())

    def test_telegram_je_kontakt(self):
        h = hub_fuer(self)
        self.assertNotIn("telegram", self.karten(h))
        self.assertEqual(self.karten(h)["handy"]["stand"], "nicht")
        h.telegram._aufruf = lambda *a, **k: {}
        h.einstellungen["telegram"] = {"aktiv": True, "token": "1:probe", "chats": CHATS}
        k = self.karten(h)
        text = " ".join(k["telegram"]["punkte"])
        self.assertIn("mitlesen bei: Lena.", text)
        self.assertIn("nicht was: Tim.", text)
        self.assertIn("%d Tage" % telegram.VERLAUF_TAGE, text)
        self.assertEqual(k["telegram"]["stand"], "teils")
        handy = " ".join(k["handy"]["punkte"])
        self.assertIn("An: Mama.", handy)
        self.assertNotIn("Spielzeit aufgebraucht", handy)
        self.assertIn("Tagesbericht am Abend", handy)
        # und genau das liefert auch die Eltern-Seite
        h.telegram._merke(2, "rein", "Text von Lena")
        h.telegram._merke(3, "rein", "Text von Tim")
        eltern = json.dumps([h.briefkasten.fuer_eltern(), h.briefkasten.faeden(eltern=True), h.telegram.verlauf_fuer_eltern()], ensure_ascii=False, default=str)
        self.assertIn("Text von Lena", eltern)
        self.assertNotIn("Text von Tim", eltern)

    def test_mail_folgt_der_vereinbarung(self):
        h = hub_fuer(self)
        h.briefkasten._mail_an = lambda pid: True
        self.assertEqual(self.karten(h)["mail"]["stand"], "sehen")
        h.briefkasten.regeln_setzen("p1", "neue", "absender")
        k = self.karten(h)["mail"]
        self.assertEqual(k["stand"], "teils")
        self.assertIn("nicht Betreff und Text", k["punkte"][0])
        self.assertIn("neue Adressen", k["punkte"][1])

    def test_mikrofon_und_wochenkonto_nach_einstellung(self):
        h = hub_fuer(self, franzi="begleiterin")
        self.assertIn("misst nachts nicht", " ".join(self.karten(h)["nacht"]["punkte"]))
        self.assertNotIn("Wochenkonto mit", json.dumps(self.karten(h)["nutzung"], ensure_ascii=False))
        h.einstellungen["franzi"] = dict(h.einstellungen.get("franzi") or {}, aktiv=True, laerm=True)
        h.franzi_zustand = h.franzi_zustand or {"besitz": []}
        self.assertIn("misst nachts die Lautstärke", " ".join(self.karten(h)["nacht"]["punkte"]))
        h.wochenkonto_setzen({"aktiv": True, "woche_min": 600})
        self.assertIn("Wochenkonto", " ".join(self.karten(h)["nutzung"]["punkte"]))
        self.assertIn("%d Tage" % nutzung.TAGE, " ".join(self.karten(h)["nutzung"]["punkte"]))

    def test_meins_folgt_der_eigenen_freigabe(self):
        class Plan:
            teilen = {"listen": False, "pruefungen": False, "lernen": False}

            def fuer_eltern(self):
                return {"personen": [{"person": "p2", "teilen": dict.fromkeys(self.teilen, True)}, {"person": "p1", "teilen": self.teilen}]}
        h = hub_fuer(self)
        h.mein_plan = Plan()
        self.assertEqual(self.karten(h)["meins"]["stand"], "nicht")
        h.mein_plan.teilen = {"listen": False, "pruefungen": True, "lernen": False}
        k = self.karten(h)["meins"]
        self.assertEqual((k["stand"], k["punkte"][0]), ("teils", "Du hast freigegeben: Prüfungen."))

    def test_nur_stufe_jugend(self):
        for stufe, soll in (("klein", False), ("kind", False), ("jugend", True)):
            self.assertEqual(hub_fuer(self, stufe).mein_konto()["einblick"], soll)


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    def test_mit_pfeilen_durch_alle_karten(self):
        h = hub_fuer(self)
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        b = pw.chromium.launch()
        self.addCleanup(b.close)
        for hoehe in (720, 1080):
            s = oeffne_tv(self, b, h, hoehe)
            s.evaluate("() => { location.hash = '#spiel-konto'; }")
            s.locator(".ue-karte", has_text="Was Eltern sehen").click()
            s.wait_for_selector(".kt-einblick")
            n = s.locator(".kt-einblick .kt-karte").count()
            self.assertEqual(n, len(einblick.uebersicht(h)["karten"]))
            gesehen = set()
            for i in range(n):
                s.wait_for_selector(".kt-einblick .gewaehlt")
                gesehen.add(s.inner_text(".kt-einblick .gewaehlt h3"))
                ganz = s.evaluate("""() => { const k = document.querySelector('.kt-einblick .gewaehlt').getBoundingClientRect(),
                    f = document.querySelector('.kt-flaeche').getBoundingClientRect(); return k.top >= f.top - 1 && k.bottom <= f.bottom + 1; }""")
                self.assertTrue(ganz, (hoehe, i))
                s.keyboard.press("ArrowRight")
            self.assertEqual(len(gesehen), n)
            self.assertEqual(self.fehler, [])
            s.keyboard.press("Escape")
            s.wait_for_selector(".ue-karte.gewaehlt")


if __name__ == "__main__":
    unittest.main()
