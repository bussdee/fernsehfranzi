"""9.2: Die vier großen Franzi-Spiele - Zauberstift, Modeatelier, Inselreise, Tierrettung - am Fernseher durchgespielt."""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import abenteuer, franzi, web  # noqa: E402
from test_spiele_wie_am_geraet import port_frei  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402
from testport import PORT, URL  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 40).decode()


def hub_mit_diamanten(fall):
    ordner = tempfile.mkdtemp(prefix="ff-92s-")
    fall.addCleanup(shutil.rmtree, ordner, True)
    hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 30, 15, 0)))
    hub.profile.aendern({"id": "p1", "name": "Mia", "stufe": "kind", "franzi": "begleiterin"})
    return ordner, hub


class Server(unittest.TestCase):
    def setUp(self):
        self.ordner, self.hub = hub_mit_diamanten(self)

    def test_meilenstein_zaehlt_einmal(self):
        a, vorher = self.hub.abenteuer, self.hub.diamanten.verfuegbar
        neu = a.geschafft("zauberstift", ["welt-1", "welt-4"])["neu"]
        self.assertEqual([n["diamanten"] for n in neu], [2, 4])
        self.assertEqual(neu[1]["ding"]["id"], "moebel-zauberpokal")
        self.assertIn("moebel-zauberpokal", self.hub.franzi_zustand["besitz"])
        self.assertEqual(self.hub.diamanten.verfuegbar, vorher + 6)
        self.assertEqual(a.geschafft("zauberstift", ["welt-1"])["neu"], [])
        self.assertEqual(self.hub.diamanten.verfuegbar, vorher + 6)
        with self.assertRaises(ValueError):
            a.geschafft("zauberstift", ["welt-9"])

    def test_mitbringsel_gibt_es_nicht_zu_kaufen(self):
        ids = {k[0] for k in franzi.KATALOG}
        dinge = {z[1] for s in abenteuer.MEILENSTEINE.values() for z in s.values() if z[1]}
        self.assertEqual(dinge, set(franzi.NUR_SPIEL))
        self.assertTrue(dinge <= ids)
        with self.assertRaisesRegex(ValueError, "nicht zu kaufen"):
            franzi.kaufen(self.hub.franzi(), self.hub.franzi_zustand, 999, self.hub.uhr(), "moebel-papagei")

    def test_atelier(self):
        a = self.hub.abenteuer
        a.werk_speichern({"art": "shirt", "name": "Regenbogen", "bild": PNG})
        d = a.werk_speichern({"art": "hut", "name": "", "bild": PNG})
        self.assertEqual([w["name"] for w in d["werke"]], ["Regenbogen", "Hut"])
        self.hub.franzi_stand()
        self.hub.franzi_zustand["besitz"].append("kleid-krone")
        self.hub.franzi_tun("anziehen", item="kleid-krone", an=True)
        a.tragen("shirt", "w1")
        a.tragen("hut", "w2")
        self.assertEqual(self.hub.franzi_stand()["angezogen"], ["eigen:hut:w2", "eigen:shirt:w1"], "Der eigene Hut löst die Krone ab")
        self.hub.franzi_tun("anziehen", item="kleid-krone", an=True)
        self.assertEqual(self.hub.franzi_stand()["angezogen"], ["kleid-krone", "eigen:shirt:w1"], "und umgekehrt")
        with self.assertRaises(ValueError):
            a.tragen("hut", "w1")
        a.werk_speichern({"art": "poster", "bild": PNG})
        self.assertEqual(self.hub.franzi_stand()["poster"], "/api/atelier/bild?id=w3")
        a.werk_loeschen("w1")
        self.assertEqual(self.hub.franzi_stand()["angezogen"], ["kleid-krone"])
        self.assertFalse(os.path.exists(self.hub._pfad("atelier/w1.png")))
        for schlecht in ({"art": "auto", "bild": PNG}, {"art": "hut", "bild": "data:text/html;base64,AAAA"}):
            with self.assertRaises(ValueError):
                a.werk_speichern(schlecht)
        self.assertIsNone(a.bild("../franzi"))


@unittest.skipUnless(shutil.which("node"), "Node fehlt")
class Raetsel(unittest.TestCase):
    def test_jedes_raetsel_ist_loesbar(self):
        js = """import * as w from %s; import * as t from %s;
        console.log(JSON.stringify([...w.RAETSEL, ...t.TAGE].map((r) => { const s = w.alsStriche(r.loesung), f = w.probe(r, s);
          return { name: r.name, ende: f.ende, sterne: f.sterne.size === r.sterne.length, tinte: w.verbraucht(s) <= r.tinte, ohne: w.probe(r, []).ende, stifte: s.every((x) => r.stifte.includes(x.stift)),
            nebel: !s.some((x) => x.p.some(([a, b]) => w.inNebel(r, a, b))), drei: w.wertung(r, f, s) }; })));""" % tuple(json.dumps("file://" + os.path.join(REPO, "web/js/spiele/zauberstift-" + n)) for n in ("welt.js", "tage.js"))
        aus = json.loads(subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(len(aus), 144)
        for r in aus:
            self.assertEqual((r["ende"], r["sterne"], r["tinte"], r["stifte"], r["nebel"]), ("ziel", True, True, True, True), r["name"])
            self.assertEqual(r["drei"], 3, r["name"] + ": drei Sterne sind zu schaffen")
            self.assertEqual(r["ohne"], "weg", r["name"] + ": geht auch ohne Linie")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(port_frei(PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    def setUp(self):
        ordner, self.hub = hub_mit_diamanten(self)
        server = web.baue_server(web.KioskHandler, self.hub, os.path.join(REPO, "web"), os.path.join(ordner, "z"), ("127.0.0.1", PORT))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.pw = sync_playwright().start()
        self.addCleanup(self.pw.stop)
        self.browser = self.pw.chromium.launch()
        self.addCleanup(self.browser.close)
        self.seite = self.browser.new_page(viewport={"width": 1920, "height": 1080}, bypass_csp=True)
        self.seite.set_default_timeout(15000)
        self.fehler = []
        self.seite.on("pageerror", lambda e: self.fehler.append(str(e)))
        self.seite.goto(URL + "/")
        self.seite.wait_for_selector(".kachel")

    def tearDown(self):
        self.assertEqual(self.fehler, [])

    def foto(self, name):
        if os.environ.get("FF_FOTOS"):
            self.seite.screenshot(path=os.path.join(os.environ["FF_FOTOS"], "92s-%s.png" % name))

    def oeffne(self, app, warte):
        s = self.seite
        s.wait_for_function("window.FernsehFranzi && FernsehFranzi.zeige('%s')" % app)
        s.click("[data-id=%s]" % app)
        s.wait_for_selector(warte)

    def tasten(self, *namen):
        for n in namen:
            self.seite.keyboard.press(n)

    # ------------------------------------------------------------ Zauberstift
    def test_zauberstift(self):
        s = self.seite
        self.hub.abenteuer.speichern("zauberstift", {"sterne": {"0": 3, "1": 2, "2": 1}})
        self.oeffne("spiel-zauberstift", ".zs-punkt")
        self.foto("zs-karte")
        self.assertEqual(s.locator(".zs-punkt.zu").count(), 39)
        s.locator(".zs-punkt").first.click()
        s.wait_for_selector(".zs-feld")
        s.wait_for_timeout(500)
        self.foto("zs-raetsel")
        b = s.locator(".zs-feld").bounding_box()
        p = lambda x, y: (b["x"] + x * b["width"] / 1600, b["y"] + y * b["height"] / 900)  # noqa: E731
        s.mouse.move(*p(530, 641))                                 # mit dem Stift über die Lücke
        s.mouse.down()
        s.mouse.move(*p(930, 641), steps=12)
        s.mouse.up()
        s.wait_for_timeout(150)
        self.foto("zs-linie")
        s.click(".zs-los")
        s.wait_for_timeout(1800)
        self.foto("zs-rollt")
        s.wait_for_selector(".ab-karte")
        s.wait_for_timeout(700)
        self.foto("zs-geschafft")
        self.tasten("Enter")                                       # nächstes Rätsel, mit Tasten
        s.wait_for_function("document.querySelector('.zs-kopf h1')?.textContent === 'Rauf auf den Hügel'")
        self.tasten("ArrowRight")
        x = "FernsehFranzi.zustand.overlay.pruefen().z"
        s.evaluate("() => { const z = %s; z.x = 520; z.y = 722; }" % x)
        self.tasten("Enter", "ArrowUp")
        s.evaluate("() => { const z = %s; z.x = 880; z.y = 531; }" % x)
        self.tasten("ArrowUp", "Enter")
        self.assertEqual(s.evaluate("%s.striche.length" % x), 1)
        self.tasten("Escape")
        s.wait_for_selector(".zs-los.gewaehlt")
        self.tasten("Enter")
        s.wait_for_selector(".ab-karte")
        self.tasten("Escape")
        s.wait_for_selector(".zs-punkt")
        self.tasten("Escape")
        s.wait_for_selector(".overlay", state="detached")
        self.assertGreaterEqual(self.hub.abenteuer.stand("zauberstift")["stand"]["sterne"]["1"], 2)

    def test_zauberstift_bilder(self):
        """Alle Welten einmal ansehen; Fehlversuche bringen den Tipp"""
        s = self.seite
        self.hub.abenteuer.speichern("zauberstift", {"sterne": {str(i): 1 for i in range(32)}})
        self.oeffne("spiel-zauberstift", ".zs-punkt")
        for nr in (3, 8, 14, 15, 17, 19, 22, 24, 27, 31):
            s.evaluate("(n) => FernsehFranzi.zustand.overlay.zeigeRaetsel(n)", nr)
            s.wait_for_timeout(700)
            s.evaluate("async () => { const w = await import('/js/spiele/zauberstift-welt.js'); const p = FernsehFranzi.zustand.overlay.pruefen(); p.z.striche = w.alsStriche(p.r.loesung); p.malen(); p.los(); }")
            s.wait_for_timeout(1500)
            self.foto("zs-%02d" % (nr + 1))
        s.evaluate("() => FernsehFranzi.zustand.overlay.zeigeRaetsel(0)")
        for _ in range(2):
            s.click(".zs-los")
            s.wait_for_function("!FernsehFranzi.zustand.overlay.pruefen().z.lauf")
            s.wait_for_timeout(600)
        s.click(".zs-taste:has-text('Tipp')")
        self.assertEqual(s.evaluate("FernsehFranzi.zustand.overlay.pruefen().z.tipp"), 1)
        self.foto("zs-tipp")

    # ------------------------------------------------------------ Modeatelier
    def test_atelier(self):
        s = self.seite
        self.oeffne("spiel-atelier", ".at-tuer")
        s.wait_for_timeout(400)
        self.foto("at-eingang")
        self.assertEqual(s.locator(".at-tuer.zu").count(), 1)
        self.tasten("Enter")
        s.wait_for_selector(".at-feld.gewaehlt")
        x = "FernsehFranzi.zustand.overlay.pruefen()"
        s.click(".at-werkzeug:has-text('Grundfarbe')")
        s.click(".at-farbe[aria-label=rosa], .at-farbe >> nth=11")
        s.click(".at-werkzeug:has-text('Pinsel')")
        s.click(".at-farbe >> nth=8")
        s.click(".at-werkzeug:has-text('Einmal')")
        b = s.locator(".at-feld").bounding_box()
        p = lambda q, r: (b["x"] + q * b["width"] / 512, b["y"] + r * b["height"] / 512)  # noqa: E731
        s.mouse.move(*p(20, 60))
        s.mouse.down()
        for q in range(20, 260, 12):
            s.mouse.move(*p(q, 90 + (30 if q // 40 % 2 else -30)))
        s.mouse.up()
        s.click(".at-werkzeug:has-text('Stempel')")
        s.mouse.click(*p(120, 200))
        self.foto("at-stempel")
        self.assertEqual(s.evaluate(x + ".z.stempelZahl['⭐']"), 4)
        s.wait_for_timeout(600)
        self.tasten("Enter", "ArrowRight", "ArrowDown", "Enter")          # dasselbe mit Tasten: OK = ins Bild, Pfeile führen, OK stempelt
        self.assertEqual(s.evaluate(x + ".z.stempelZahl['⭐']"), 8)
        self.tasten("Escape")
        s.wait_for_timeout(500)
        self.foto("at-malen")
        s.click(".at-fertig")
        s.wait_for_selector(".ab-karte")
        s.wait_for_timeout(500)
        self.foto("at-stoff-fertig")
        self.tasten("Enter")
        s.wait_for_selector(".at-schnitt")
        s.wait_for_timeout(600)
        self.foto("at-naehen")
        s.click(".at-los")
        s.wait_for_selector(".ab-karte")
        s.wait_for_timeout(400)
        self.foto("at-fertig")
        d = self.hub.abenteuer.atelier()
        self.assertEqual([w["art"] for w in d["werke"]], ["stoff", "shirt"])
        self.assertEqual(d["traegt"], {"shirt": "w2"})
        self.tasten("Escape")
        s.wait_for_selector(".at-tuer")
        self.tasten("Escape")
        s.wait_for_selector(".overlay", state="detached")
        s.wait_for_timeout(400)
        self.foto("at-startseite")

    def test_atelier_laden(self):
        """Kunden, Schrank, Modenschau mit fertigen Stücken"""
        s = self.seite
        self.oeffne("spiel-atelier", ".at-tuer")
        bilder = s.evaluate("""async () => { const t = await import('/js/spiele/atelier-schnitt.js');
          const c = document.createElement('canvas'); c.width = c.height = 512; const g = c.getContext('2d'); g.fillStyle = '#2b3f9a'; g.fillRect(0, 0, 512, 512); g.fillStyle = '#ffd046'; for (let i = 0; i < 9; i++) { g.beginPath(); g.arc(80 + i % 3 * 170, 80 + (i / 3 | 0) * 170, 44, 0, 7); g.fill(); }
          return [...Object.keys(t.SCHNITTE).map((k) => [k, t.SCHNITTE[k].art, t.SCHNITTE[k].name, t.schneidern(k, c).toDataURL()]), ['poster', 'poster', 'Poster', t.rahmen(c).toDataURL()]]; }""")
        self.tasten("Escape")
        s.wait_for_selector(".overlay", state="detached")
        a, wer = self.hub.abenteuer, {}
        for teil, art, name, bild in sorted(bilder, key=lambda b: ["shirt", "zipfel", "umhang", "bommel", "kappe", "poster", "krone", "kleid", "pirat", "fluegel"].index(b[0])):
            wer[a.werk_speichern({"art": art, "name": name, "bild": bild})["werk"]] = {"teil": teil, "farben": {"blau": .7, "gelb": .3}, "stempel": {"⭐": 9}}
        a.speichern("atelier", {"info": wer, "kunden": 12, "schauen": 2, "herzen": 0, "wuensche": [
            {"tier": "🐻", "name": "Bär Bruno", "teil": "shirt", "farben": ["blau"], "stempel": "⭐"}, {"tier": "🦉", "name": "Eule Ella", "teil": "zipfel", "farben": ["lila", "gelb"], "stempel": "🦋"},
            {"tier": "🐸", "name": "Frosch Quaki", "teil": "umhang", "farben": ["grün"]}]})
        for art, w in (("shirt", "w1"), ("hut", "w2"), ("umhang", "w3")):
            a.tragen(art, w)
        self.oeffne("spiel-atelier", ".at-tuer")
        s.click(".at-tuer:has-text('Kleiderschrank')")
        s.wait_for_selector(".at-stueck")
        s.wait_for_timeout(500)
        self.foto("at-schrank")
        self.tasten("Escape")
        s.click(".at-tuer:has-text('Kunden')")
        s.wait_for_selector(".at-kunde")
        s.wait_for_timeout(300)
        self.foto("at-kunden")
        s.click(".at-kunde >> nth=0")
        s.wait_for_selector(".ab-karte")
        self.tasten("Enter")
        s.click(".at-stueck")
        s.wait_for_selector(".ab-karte h2:has-text('Volltreffer')")
        s.wait_for_timeout(500)
        self.foto("at-verkauft")
        self.assertEqual(s.evaluate("FernsehFranzi.zustand.overlay.stand().kunden"), 13)
        self.tasten("Escape")
        s.click(".at-tuer:has-text('Modenschau')")
        s.wait_for_selector(".at-zettel")
        s.wait_for_timeout(300)
        self.foto("at-schau")
        s.click(".at-zettel .b-knopf")
        s.wait_for_selector(".at-richter >> nth=2")
        s.wait_for_timeout(500)
        self.foto("at-jury")
        s.wait_for_selector(".ab-karte")
        self.assertEqual(self.hub.abenteuer.stand("atelier")["geschafft"], ["schau-1"])

    # ------------------------------------------------------------ Inselreise
    def test_insel_regeln(self):
        e = self.seite.evaluate("""async () => { const W = await import('/js/spiele/insel-welt.js'); const d = W.neuerStand(), aus = {};
          let z = 1; const rnd = () => (z = (z * 9301 + 49297) % 233280) / 233280;
          for (let runde = 0; runde < 400 && (d.entdeckt.length < 12 || d.fertig < 30); runde++) { d.heute = {};        // jede Runde ein neuer Tag; immer annehmen, abholen, abliefern, ausbauen
            for (const i of W.INSELN) { if (!d.entdeckt.includes(i.id) || i.id === 'hafen') continue; if (!d.angebot[i.id] && !d.auftraege.some((a) => a.an === i.id)) d.angebot[i.id] = W.angebotFuer(d, i.id, rnd); W.annehmen(d, i.id); }
            for (const a of [...d.auftraege]) { if (!W.darf(d, W.insel(a.von).zone) || !W.darf(d, W.insel(a.an).zone)) throw new Error('unerreichbar'); W.anlegen(d, a.von); W.anlegen(d, a.an); }
            if (d.entdeckt.length === 1) W.anlegen(d, 'affe');
            for (const t of ['rumpf', 'segel', 'laterne', 'lager']) W.ausbauen(d, t);
            if (d.fertig === 0) aus.erste = d.muenzen;
            aus.runden = runde; }
          aus.inseln = d.entdeckt.length; aus.fertig = d.fertig; aus.ausbau = d.ausbau;
          aus.schatzfrei = W.SCHAETZE.every((s) => [s.flasche, s.ort].every(([x, y]) => !W.zoneBei(x, y) && x > 100 && y > 200 && x < W.B - 100 && y < W.H - 100));
          return aus; }""")
        self.assertEqual(e["inseln"], 12, "Mit Aufträgen und Ausbau ist jede Insel zu erreichen")
        self.assertLess(e["runden"], 60, "und zwar in vernünftiger Zeit")
        self.assertTrue(e["schatzfrei"], "Schätze liegen nie in gesperrtem Wasser")

    def test_insel(self):
        s = self.seite
        self.oeffne("spiel-insel", ".in-meer")
        s.wait_for_timeout(700)
        self.foto("in-start")
        x = "FernsehFranzi.zustand.overlay.pruefen()"
        vorher = s.evaluate(x + ".boot.x")
        s.keyboard.down("ArrowRight")
        s.wait_for_timeout(1500)
        self.foto("in-faehrt")
        s.keyboard.up("ArrowRight")
        self.assertGreater(s.evaluate(x + ".boot.x"), vorher + 60)
        s.evaluate("() => { const p = %s; p.boot.x = 4100; p.boot.y = 1720; p.boot.vx = p.boot.vy = 0; }" % x)
        s.wait_for_function(x + ".nah()?.id === 'affe'")
        s.wait_for_timeout(900)
        self.foto("in-insel-nah")
        self.tasten("Enter")
        s.wait_for_selector(".in-blase")
        s.wait_for_timeout(500)
        self.foto("in-affe")
        self.assertIn("affe", s.evaluate(x + ".d.entdeckt"))
        self.tasten("Enter")                                                # Auftrag annehmen
        s.wait_for_selector(".in-auftrag")
        a = s.evaluate(x + ".d.auftraege[0]")
        s.evaluate("(id) => { const p = %s, i = p.W.insel(id); p.boot.x = i.x; p.boot.y = i.y + 210; p.boot.vx = p.boot.vy = 0; }" % x, a["von"])
        s.wait_for_function("(id) => %s.nah()?.id === id" % x, arg=a["von"])
        self.tasten("Enter")
        s.wait_for_selector(".in-blase li:has-text('geladen')")
        self.tasten("Escape")
        s.evaluate("() => { const p = %s; p.boot.x = 4100; p.boot.y = 1690; p.boot.vx = p.boot.vy = 0; }" % x)
        s.wait_for_function(x + ".nah()?.id === 'affe'")
        s.wait_for_timeout(600)
        self.foto("in-beladen")
        self.tasten("Enter")
        s.wait_for_selector(".in-blase li:has-text('verdient')")
        self.assertEqual(s.evaluate(x + ".d.fertig"), 1)
        self.tasten("Escape")
        s.evaluate("() => { const p = %s; p.d.muenzen = 95; p.boot.x = 3200; p.boot.y = 2310; }" % x)
        s.wait_for_function(x + ".nah()?.id === 'hafen'")
        self.tasten("Enter")
        s.wait_for_selector(".in-insel")
        s.click(".b-knopf:has-text('Zur Werft')")
        s.wait_for_selector(".in-teil")
        self.tasten("Enter")
        self.assertEqual(s.evaluate(x + ".d.ausbau.segel"), 1)
        s.wait_for_timeout(300)
        self.foto("in-werft")
        self.tasten("Escape")
        s.evaluate("() => { const p = %s; p.boot.x = 2850; p.boot.y = 2560; }" % x)     # Flaschenpost
        s.wait_for_selector(".ab-karte")
        s.wait_for_timeout(500)
        self.foto("in-flasche")
        self.tasten("Enter")
        s.evaluate("() => { const p = %s; p.boot.x = 3150; p.boot.y = 3380; p.boot.vx = p.boot.vy = 0; }" % x)
        s.wait_for_selector(".in-rat:has-text('Schatz')")
        s.wait_for_timeout(900)
        self.foto("in-kreuz")
        self.tasten("Enter")
        s.wait_for_timeout(300)
        self.foto("in-haken")
        s.evaluate("() => { const h = %s.heben(); h.x = h.kiste; h.art = 'runter'; }" % x)
        s.wait_for_selector(".ab-karte h2:has-text('Schatz')")
        self.tasten("Enter")
        self.assertIn("schatz-1", self.hub.abenteuer.stand("insel")["geschafft"])
        s.evaluate("() => { const p = %s; p.boot.x = 5650; p.boot.y = 2830; p.boot.vx = 0; p.boot.vy = 200; }" % x)
        s.wait_for_selector(".in-rat:has-text('Klippen')")
        s.wait_for_timeout(900)
        self.assertLess(s.evaluate(x + ".boot.y"), 2950, "ohne Ausbau geht es nicht hinein")
        self.foto("in-zone")

    def test_insel_bilder(self):
        """Weit im Spiel: Karte, Eis, Nebel, Sturm, Vulkan"""
        s = self.seite
        self.hub.abenteuer.speichern("insel", {"entdeckt": ["hafen", "affe", "hase", "krabbe", "eule", "biene", "fuchs", "frosch", "drache", "gespenst"], "flaschen": [1, 2, 3], "schaetze": [1],
                                               "ausbau": {"segel": 2, "rumpf": 2, "laterne": 3, "lager": 1}, "muenzen": 57, "fertig": 9, "farbe": 5, "farben": [0, 5],
                                               "auftraege": [{"an": "hase", "von": "biene", "lohn": 14, "hat": True}, {"an": "frosch", "von": "drache", "lohn": 30, "hat": False}]})
        self.oeffne("spiel-insel", ".in-meer")
        x = "FernsehFranzi.zustand.overlay.pruefen()"
        s.wait_for_timeout(500)
        self.foto("in-mitte")
        for name, (q, w) in {"eis": (1350, 1000), "nebel": (1150, 3300), "sturm": (5250, 900), "vulkan": (5300, 3500)}.items():
            s.evaluate("([a, b]) => { const p = %s; p.boot.x = a; p.boot.y = b; p.boot.vx = p.boot.vy = 0; p.boot.sicher = 5; p.sicht.x = Math.max(0, Math.min(4800, a - 800)); p.sicht.y = Math.max(0, Math.min(3300, b - 490)); }" % x, [q, w])
            s.wait_for_timeout(450)
            self.foto("in-" + name)
        s.evaluate("() => { const p = %s; p.boot.x = 3300; p.boot.y = 3000; }" % x)
        s.wait_for_timeout(300)
        self.tasten("Enter")
        s.wait_for_selector(".in-papier")
        s.wait_for_timeout(300)
        self.foto("in-karte")

    # ------------------------------------------------------------ Tierrettung
    TR = "FernsehFranzi.zustand.overlay.pruefen()"

    def test_tierrettung_regeln(self):
        e = self.seite.evaluate("""async () => { const W = await import('/js/spiele/tierrettung-welt.js'); let z = 5; const rnd = () => (z = (z * 9301 + 49297) % 233280) / 233280; const aus = { fehler: [] };
          for (let n = 0; n < 400; n++) { const w = W.waldBauen(W.WAELDER[n % 4].id, n % 30, rnd), b = w.buesche[0], p = w.spuren[0].punkte.at(-1);
            if (!b?.tier || w.buesche.filter((x) => x.tier).length !== 1) aus.fehler.push('kein Tier ' + n); else if (Math.hypot(p.x - b.x, p.y - b.y) > 260) aus.fehler.push('Spur endet falsch ' + n); }
          const d = W.neuerStand(), melde = new Set(); let runden = 0;
          while (runden < 24) { const w = W.WAELDER.filter((x) => d.gerettet >= x.ab).sort((a, b) => Math.min(...a.tiere.map((t) => d.buch[t] || 0)) - Math.min(...b.tiere.map((t) => d.buch[t] || 0)))[0], t = W.naechstesTier(d, w.id, rnd);
            const plan = W.behandlung(d.gerettet, rnd); if (plan.length < 3 || !plan.includes('futter')) aus.fehler.push('Plan'); const r = W.regal(t, rnd); if (new Set(r).size !== 6 || !W.TIERE[t].futter.every((f) => r.includes(f))) aus.fehler.push('Regal ' + t);
            d.patient = { tier: t }; W.freilassen(d).forEach((m) => melde.add(m)); runden++; if (Object.keys(d.buch).length === 12) aus.voll ||= runden; }
          aus.melde = [...melde].sort(); return aus; }""")
        self.assertEqual(e["fehler"], [])
        self.assertEqual(e["melde"], ["buch-12", "buch-6", "tier-1", "tier-15", "tier-6"])
        self.assertLessEqual(e["voll"], 15)

    def _streich(self, punkte):
        """Mit dem Stift über die Pflegefläche (720 × 840)"""
        s, r = self.seite, self.seite.locator(".tt-feld").bounding_box()
        for i, (x, y) in enumerate(punkte):
            s.mouse.move(r["x"] + x * r["width"] / 720, r["y"] + y * r["height"] / 840, steps=3 if i else 1)
            if not i:
                s.mouse.down()
        s.mouse.up()

    def _wisch(self, x, y, b=80, h=62):
        self._streich([(x + (b if i % 2 else -b), y - h + i * 2 * h / 7) for i in range(8)])

    def test_tierrettung(self):
        s, x = self.seite, self.TR
        self.oeffne("spiel-tierrettung", ".tt-station")
        s.wait_for_timeout(500)
        self.foto("tt-station-leer")
        self.tasten("Enter")
        s.wait_for_selector(".in-meer")
        s.wait_for_timeout(500)
        s.keyboard.down("ArrowRight")
        s.wait_for_timeout(1400)
        self.foto("tt-wald")
        s.keyboard.up("ArrowRight")
        self.assertGreater(s.evaluate(x + ".ich.x"), 500)
        s.evaluate("() => { const p = %s, b = p.w.buesche[1]; p.ich.x = b.x; p.ich.y = b.y + 60; }" % x)
        s.wait_for_function(x + ".nah()")
        s.wait_for_timeout(900)
        self.tasten("Enter")
        s.wait_for_timeout(500)
        self.foto("tt-falsch")
        s.evaluate("() => { const p = %s, b = p.w.buesche[0]; p.ich.x = b.x - 60; p.ich.y = b.y + 70; }" % x)
        s.wait_for_function(x + ".nah()?.tier")
        s.wait_for_timeout(1000)
        self.foto("tt-busch")
        self.tasten("Enter")
        s.wait_for_timeout(700)
        self.foto("tt-gefunden")
        s.wait_for_selector(".ab-karte")
        s.wait_for_timeout(400)
        self.foto("tt-karte")
        self.tasten("Enter")
        s.wait_for_function(x + ".schritt === 'waschen'")
        s.wait_for_timeout(400)
        self.foto("tt-waschen")
        for i, (q, w) in enumerate(s.evaluate(x + ".stellen.slice(0, 5)")):
            self._wisch(q, w)
            if i == 2:
                self.foto("tt-waschen-halb")
        s.wait_for_function(x + ".schritt === 'futter'")
        s.wait_for_timeout(300)
        self.foto("tt-futter")
        t = s.evaluate(x + ".d.patient.tier")
        falsch = s.evaluate("async (t) => { const W = await import('/js/spiele/tierrettung-welt.js'); const b = [...document.querySelectorAll('.tt-futter')]; b.find((k) => !W.TIERE[t].futter.includes(k.textContent)).click(); W.TIERE[t].futter.forEach((f) => b.find((k) => k.textContent === f).click()); return document.querySelectorAll('.tt-schuessel i').length; }", t)
        self.assertEqual(falsch, 3, "Falsches Futter kommt nicht in die Schüssel")
        s.wait_for_function(x + ".schritt === 'streicheln'")
        s.wait_for_timeout(300)
        for _ in range(4):                                                  # Joypad: hin und her streicheln
            for k in ("ArrowLeft", "ArrowRight"):
                s.keyboard.down(k)
                s.wait_for_timeout(420)
                s.keyboard.up(k)
        self.foto("tt-streicheln")
        for _ in range(6):
            if s.evaluate(x + ".schritt") != "streicheln":
                break
            self._streich([(240 + 240 * (i % 2), 300 + i * 30) for i in range(10)])
        s.wait_for_selector(".tt-frei")
        s.wait_for_timeout(1300)
        self.foto("tt-frei")
        s.wait_for_selector(".ab-karte")
        s.wait_for_timeout(400)
        self.foto("tt-gesund")
        self.assertIn("tier-1", self.hub.abenteuer.stand("tierrettung")["geschafft"])
        self.tasten("Enter")
        s.wait_for_selector(".tt-station")
        self.assertEqual(s.evaluate(x + ".d.gerettet"), 1)

    def test_tierrettung_pflege(self):
        """Kletten und Verband, dazu Station, Tierbuch und die anderen Wälder"""
        s, x = self.seite, self.TR
        self.hub.abenteuer.speichern("tierrettung", {"gerettet": 16, "verband": 4, "buch": {"hase": 3, "frosch": 2, "schildkroete": 2, "igel": 2, "eichhoernchen": 1, "fuchs": 2, "reh": 1, "vogel": 1, "maus": 1, "eule": 1},
                                                     "patient": {"tier": "fuchs", "plan": ["kletten", "verband", "futter", "streicheln"], "fertig": 0, "saat": 12}})
        self.oeffne("spiel-tierrettung", ".tt-station")
        s.wait_for_timeout(500)
        self.foto("tt-station")
        self.tasten("Enter")
        s.wait_for_function(x + ".schritt === 'kletten'")
        s.wait_for_timeout(300)
        self.foto("tt-kletten")
        for q, w in s.evaluate(x + ".kletten.map((k) => [k.x, k.y])"):
            self._streich([(q, w), (q + (190 if q < 400 else -190), w), (q + (240 if q < 400 else -240), w)])
        s.wait_for_function(x + ".schritt === 'verband'")
        s.wait_for_timeout(300)
        self.foto("tt-verband")
        self.tasten("Enter")
        for i, (q, w) in enumerate(s.evaluate(x + ".stellen.slice(0, 2)")):
            self._wisch(q, w, 70, 40)
            if not i:
                self.foto("tt-verband-halb")
        s.wait_for_function(x + ".schritt === 'futter'")
        s.wait_for_timeout(4600)
        self.foto("tt-merken")
        self.tasten("Escape")
        s.wait_for_selector(".tt-station")
        s.click(".b-knopf:has-text('Tierbuch')")
        s.wait_for_selector(".tt-buch")
        s.wait_for_timeout(400)
        self.foto("tt-buch")
        self.tasten("Escape")
        s.evaluate(x + ".d.patient = null")
        for i, name in ((1, "herbst"), (2, "schnee"), (3, "nacht")):
            s.evaluate("() => FernsehFranzi.zustand.overlay.taste('Escape')") if i > 1 else None
            s.wait_for_selector(".tt-station")
            s.click(f".tt-wald >> nth={i}")
            s.wait_for_selector(".in-meer")
            s.evaluate("() => { const p = %s, b = p.w.buesche[0]; p.ich.x = b.x - 190; p.ich.y = b.y + 60; }" % x)
            s.wait_for_timeout(1500)
            self.foto("tr-" + name)

    def test_lesbar_in_jeder_oberflaeche(self):
        """Spiele und Shop haben eigene Papierfarben. Keine Oberfläche darf sie überschreiben (sonst steht helle Schrift auf hellem Grund)."""
        s = self.seite
        for app, warte in (("spiel-zauberstift", ".zs-punkt"), ("spiel-atelier", ".at-tuer"), ("spiel-insel", ".in-meer"), ("spiel-tierrettung", ".tt-station"), ("shop", ".b-papier")):
            if app == "shop":
                s.evaluate("""() => { const d = document.createElement('div'); d.className = 'overlay b-wurzel b-seite b-papier sh'; d.innerHTML = '<h1>Shop</h1>'; document.body.append(d); }""")
            else:
                self.oeffne(app, warte)
            for ansicht, mehr in (("studio", {}), ("konsole", {}), ("kino", {}), ("buehne", {}), ("klar", {"licht": "tag"}), ("klar", {"licht": "nacht"}), ("franzis-welt", {}), ("eigen", {"szene": "hell", "form": "eckig"})):
                farbe = s.evaluate("""([a, m]) => { document.body.dataset.ansicht = a; for (const k of ['licht', 'szene', 'form']) { delete document.body.dataset[k]; } Object.assign(document.body.dataset, m);
                    const w = [...document.querySelectorAll('.b-wurzel.ab, .b-wurzel.b-papier')].pop(), c = getComputedStyle(w); return [c.getPropertyValue('--schrift').trim(), c.getPropertyValue('--fokus').trim(), c.color]; }""", [ansicht, mehr])
                self.assertEqual(farbe, ["#2b1a14", "#ffd046", "rgb(43, 26, 20)"], "%s in %s" % (app, ansicht))
                if app == "spiel-tierrettung":                          # die Seitenspalte der Startseite verschiebt keine Köpfe
                    for seite in ("links", "rechts"):
                        self.assertEqual(s.evaluate("(x) => { document.body.dataset.spalte = x; return getComputedStyle(document.querySelector('.tt-station > .ab-kopf')).gridColumn; }", seite), "1 / -1")
                if ansicht == "buehne" and app != "shop":
                    s.wait_for_timeout(250)
                    self.foto("ob-" + app)
            if app != "shop":
                s.evaluate("() => { document.body.dataset.ansicht = 'studio'; }")
                s.goto("about:blank")
                self.hub.zurueck()
                s.goto(URL + "/")
                s.wait_for_selector(".kachel")

    # ------------------------------------------------------------ Neue Sachen in Franzis Zimmer
    def test_zimmer(self):
        """Neue Sachen stehen im Zimmer, das eigene Poster hängt an der Wand, die Zaubertafel öffnet den Zauberstift; Mitbringsel sind im Laden nicht zu kaufen."""
        from fernsehfranzi import franzi
        s = self.seite
        neu = [k[0] for k in franzi.KATALOG if os.path.exists(os.path.join(REPO, "web", "bilder", "dinge", k[0] + ".png"))]
        for d in ("moebel-poster", "moebel-tierbild", "moebel-wetterhaus", "spielzeug-spielautomat", "moebel-popcorn", "moebel-papagei", "spielzeug-zaubertafel", "moebel-schatztruhe", "moebel-tierkorb", "spielzeug-fuchs",
                  "moebel-schreibtisch", "moebel-staffelei", "moebel-kleiderstange", "moebel-leuchtturm", "moebel-globus", "moebel-briefkasten", "moebel-kristall", "moebel-modepokal", "moebel-zauberpokal", "moebel-arztkoffer",
                  "moebel-zahnputzbecher", "spielzeug-giesskanne", "moebel-keksdose", "moebel-wecker", "moebel-naehmaschine"):
            self.assertIn(d, neu)
            self.hub.franzi_schenken(d)
        ohne = mock.patch.object(franzi, "geschichte_heute", lambda z, jetzt: False)      # die Geschichte des Tages fängt sonst die Tasten ab
        ohne.start()
        self.addCleanup(ohne.stop)
        z = self.hub.franzi_zustand
        raeume = [{"moebel-poster": [22, 58, 1], "moebel-tierbild": [76, 60, 2], "spielzeug-spielautomat": [12, 16, 3], "moebel-popcorn": [30, 16, 4], "moebel-papagei": [70, 18, 5], "spielzeug-zaubertafel": [87, 14, 6],
                   "moebel-schatztruhe": [70, 3, 7], "moebel-tierkorb": [28, 3, 8], "spielzeug-fuchs": [88, 3, 9], "moebel-wetterhaus": [50, 66, 10]},
                  {"moebel-schreibtisch": [20, 17, 1], "moebel-staffelei": [40, 17, 2], "moebel-kleiderstange": [68, 17, 3], "moebel-leuchtturm": [88, 16, 4], "moebel-globus": [14, 3, 5], "moebel-briefkasten": [90, 3, 6],
                   "moebel-kristall": [30, 3, 7], "moebel-modepokal": [68, 3, 8], "moebel-zauberpokal": [78, 3, 9]},
                  {"moebel-naehmaschine": [16, 18, 1], "moebel-keksdose": [70, 18, 2], "moebel-wecker": [85, 18, 3], "moebel-arztkoffer": [14, 3, 4], "moebel-zahnputzbecher": [29, 3, 5], "spielzeug-giesskanne": [86, 3, 6]}]
        for i, r in enumerate(raeume):
            z["zimmer"][z["raum"]] = r
            s.goto(URL + "/?n=%d#spiel-franzi" % i)
            s.wait_for_selector(".fz-ding[data-ding='%s'] img" % list(r)[0])
            s.wait_for_function("[...document.querySelectorAll('.fz-ding img')].every((b) => b.complete && b.naturalWidth)")
            s.wait_for_timeout(700)
            self.foto("zimmer-%d" % i)
        aus = s.evaluate("""async () => { const D = await import('/js/spiele/franzi-daten.js'), f = await (await fetch('/api/franzi')).json(), apps = FernsehFranzi.zustand.alle.map((x) => x.id);
          return { ohne: f.katalog.filter((k) => ['moebel', 'spielzeug'].includes(k.art) && !D.DING[k.id]).map((k) => k.id), apps: [...new Set(Object.values(D.DING_APP))].filter((x) => !apps.includes(x)), fund: f.katalog.filter((k) => k.spiel && !k.hat).map((k) => k.name) }; }""")
        self.assertEqual(aus["ohne"], [])
        self.assertLessEqual(set(aus["apps"]), {"retro", "archiv-video", "spiel-wetter", "spiel-memory", "spiel-huepfen", "spiel-stimme", "spiel-handys", "spiel-detektiv"}, "nur was die Eltern erst einschalten, darf hier fehlen")
        z["zimmer"][z["raum"]] = raeume[0]
        s.goto(URL + "/?n=9#spiel-franzi")
        s.wait_for_selector(".fz-ding[data-ding='spielzeug-zaubertafel']")
        s.wait_for_timeout(800)
        for _ in range(40):                                                 # bis zu „Etwas anfassen“, dann zur Zaubertafel
            if s.locator(".gewaehlt:has-text('anfassen')").count():
                break
            self.tasten("ArrowDown")
        self.tasten("Enter")
        s.wait_for_selector(".fz-einrichten")
        for _ in range(12):
            if s.evaluate("document.querySelector('.fz-einrichten')?.dataset.ding") == "spielzeug-zaubertafel":
                break
            self.tasten("ArrowRight")
        self.tasten("Enter")
        s.wait_for_function("FernsehFranzi.zustand.overlay?.id === 'spiel-zauberstift'")
        with self.assertRaises(ValueError):
            self.hub.franzi_kaufen("moebel-buddelschiff")
        s.goto(URL + "/?n=10#spiel-franzi")                                 # im Laden: Mitbringsel stehen am Ende, mit dem Spiel, aus dem sie kommen
        s.wait_for_selector(".fz-ding")
        s.wait_for_timeout(800)
        self.tasten("ArrowRight", "ArrowRight", "ArrowUp")
        s.wait_for_selector(".gewaehlt:has-text('Mitbringsel')")
        s.wait_for_timeout(400)
        self.tasten("Enter")
        s.wait_for_selector("text=kann man nicht kaufen")
        self.foto("zimmer-laden")


if __name__ == "__main__":
    unittest.main()
