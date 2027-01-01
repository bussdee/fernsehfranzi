"""9.3: Meine Schatzkiste - Überraschungspost, Zeitkapsel, Jahrbuch: Server und Fernseher."""
import base64
import io
import os
import re
import unittest
import wave
from datetime import date, timedelta

import test_92_spiele as basis
from fernsehfranzi import abenteuer, rechte, schatzkiste, ueberraschungen as post

PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="


def wav(sekunden=1):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(22050)
        w.writeframes(b"\0\1" * int(22050 * sekunden))
    return "data:audio/wav;base64," + base64.b64encode(b.getvalue()).decode()


class Server(unittest.TestCase):
    def setUp(self):
        self.ordner, self.hub = basis.hub_mit_diamanten(self)
        self.s = self.hub.schatzkiste

    def tage(self, n):
        self.hub.uhr.jetzt += timedelta(days=n)

    def test_inhalte_sind_vollstaendig(self):
        self.assertEqual(len(post.WOCHEN), 52)
        self.assertEqual(len({post.inhalt(k)["zeichen"] for k in range(52)}), 52, "jeder Fund sieht anders aus")
        self.assertEqual(sorted(post.buchstabe(i) for i in range(52)), list(range(52)))
        kacheln = {a["id"] for a in self.hub.alle_apps()} if hasattr(self.hub, "alle_apps") else None
        for k in range(52):
            x = post.inhalt(k)
            self.assertTrue(x["fund"] and x["brief"] and x["aufgabe"] and x["fakt"], k)
            self.assertLessEqual(len(x["brief"]), 330, k)
            if x["art"] == "frage":
                self.assertIn(x["richtig"], range(len(x["antworten"])))
            if x["art"] == "app" and kacheln:
                self.assertIn(x["app"], kacheln)

    def test_ein_jahr_post(self):
        a = self.s.stand()
        self.assertEqual([p["art"] for p in a["post"]["pakete"]][-1], "woche")
        self.assertEqual(self.s.wartet(), len(a["post"]["pakete"]))
        vorher, funde, dinge, satz = self.hub.diamanten.verfuegbar, 0, [], ""
        for tag in range(380):
            for p in self.s.stand()["post"]["pakete"]:
                if p.get("morgen"):
                    with self.assertRaises(ValueError):
                        self.s.oeffnen(p["id"])
                    continue
                b = self.s.oeffnen(p["id"])
                dinge += [n["ding"]["id"] for n in b["neu"] if n["ding"]]
                funde += p["art"] == "woche"
                satz = " ".join(b["post"]["satz"])
            self.tage(1)
        self.assertEqual((funde, satz.replace(" ", "")), (52, post.GEHEIM.replace(" ", "")))
        self.assertEqual(dinge, ["moebel-schneekugel", "moebel-geschenkturm"])
        self.assertGreater(self.hub.diamanten.verfuegbar - vorher, 52 * 2)
        ende = self.s.stand()["post"]
        self.assertFalse([p for p in ende["pakete"] if p["art"] == "woche"])
        self.assertIsNone(ende["naechstes"])

    def test_verpasste_wochen_ein_paeckchen_am_tag(self):
        self.s.stand()
        self.tage(21)
        p = [x for x in self.s.stand()["post"]["pakete"] if x["art"] == "woche"][0]
        self.assertEqual((p["warten"], p["morgen"]), (3, False))
        p = [x for x in self.s.oeffnen(p["id"])["post"]["pakete"] if x["art"] == "woche"][0]
        self.assertEqual((p["warten"], p["morgen"]), (2, True))

    def test_brief_der_eltern(self):
        heute = self.hub.uhr().date()
        self.s.eltern_aendern({"aktion": "brief", "text": "Wir sind stolz auf dich!", "von": "Papa", "datum": (heute + timedelta(days=2)).isoformat(), "diamanten": 5})
        self.assertNotIn("brief", [p["art"] for p in self.s.stand()["post"]["pakete"]])
        self.tage(2)
        p = self.s.stand()["post"]["pakete"][0]
        vorher = self.hub.diamanten.verfuegbar
        a = self.s.oeffnen(p["id"])
        self.assertEqual((a["inhalt"]["brief"], a["inhalt"]["von"], self.hub.diamanten.verfuegbar - vorher), ("Wir sind stolz auf dich!", "Papa", 5))
        self.assertEqual(a["post"]["briefe"][0]["von"], "Papa")
        with self.assertRaises(ValueError):
            self.s.oeffnen(p["id"])
        for falsch in ({"text": ""}, {"text": "x", "datum": "2020-01-01"}, {"text": "x", "datum": heute.replace(year=2027).isoformat(), "diamanten": 21}, {"text": "x" * 5000}):
            with self.assertRaises(ValueError):
                self.s.eltern_aendern(dict({"aktion": "brief"}, **falsch))

    def test_zeitkapsel_bleibt_zu(self):
        heute = self.hub.uhr().date()
        a = self.s.kapsel_neu({"name": "Für später", "bis": (heute + timedelta(days=30)).isoformat(), "antworten": {schatzkiste.FRAGEN[0][0]: "Pfannkuchen"}, "bilder": [PNG], "ton": wav()})
        kid, k = a["id"], a["kapseln"][0]
        self.assertEqual([n["ding"]["id"] for n in a["neu"]], ["moebel-zeitkapsel"])
        self.assertEqual((k["reif"], k["tage"]), (False, 30))
        self.assertNotIn("Pfannkuchen", str(self.s.stand()))
        self.assertNotIn("Pfannkuchen", str(self.s.eltern()), "auch die Eltern sehen nur, dass es sie gibt")
        self.assertIsNone(self.s.kapsel_datei(kid, "1"))
        with self.assertRaises(ValueError):
            self.s.kapsel_aendern({"id": kid, "aktion": "oeffnen"})
        self.tage(30)
        self.assertIsNone(self.s.kapsel_datei(kid, "1"), "erst nach dem Öffnen")
        k = self.s.kapsel_aendern({"id": kid, "aktion": "oeffnen"})["kapseln"][0]
        self.assertEqual(k["antworten"], {schatzkiste.FRAGEN[0][0]: "Pfannkuchen"})
        self.assertTrue(self.s.kapsel_datei(kid, "1") and self.s.kapsel_datei(kid, "ton"))
        self.assertIsNone(self.s.kapsel_datei(kid, "2"))
        k = self.s.kapsel_aendern({"id": kid, "aktion": "heute", "frage": schatzkiste.FRAGEN[0][0], "text": "Pizza"})["kapseln"][0]
        self.assertEqual(k["heute"], {schatzkiste.FRAGEN[0][0]: "Pizza"})
        self.s.eltern_aendern({"aktion": "kapsel-weg", "id": kid})
        self.assertEqual(os.listdir(os.path.join(self.ordner, "zeitkapsel")), [])

    def test_falsche_kapseln(self):
        bis = (self.hub.uhr().date() + timedelta(days=30)).isoformat()
        for falsch in ({"bis": self.hub.uhr().date().isoformat()}, {}, {"antworten": {"quatsch": "x"}}, {"bilder": ["data:text/html;base64,PGI+"]}, {"bilder": [PNG] * 4}, {"ton": "data:audio/wav;base64,AAAA"}):
            with self.assertRaises(ValueError, msg=falsch):
                self.s.kapsel_neu(dict({"name": "x", "bis": bis}, **falsch))
        for _ in range(schatzkiste.KAPSELN_MAX):
            self.s.kapsel_neu({"bis": bis, "antworten": {schatzkiste.FRAGEN[0][0]: "a"}})
        with self.assertRaises(ValueError):
            self.s.kapsel_neu({"bis": bis, "antworten": {schatzkiste.FRAGEN[0][0]: "a"}})

    def test_jahrbuch(self):
        j = self.hub.jahrbuch
        ordner = self.hub._pfad("zeichnungen")
        os.makedirs(ordner, exist_ok=True)
        with open(os.path.join(ordner, "a.png"), "wb") as f:
            f.write(b"x")
        zeit = self.hub.uhr.jetzt.timestamp()
        os.utime(os.path.join(ordner, "a.png"), (zeit, zeit))
        self.s.oeffnen(self.s.stand()["post"]["pakete"][-1]["id"])
        b = j.buch()
        self.assertEqual((b["jahr"], b["name"], b["bilder"], len(b["funde"])), (2026, "Mia", ["a.png"], 1))
        j.sichern(2026)
        self.tage(10)
        self.assertEqual((j.buch()["jahr"], j.buch()["jahre"]), (2027, [2027, 2026]))
        self.assertEqual(j.buch(2026)["bilder"], ["a.png"])
        os.remove(os.path.join(ordner, "a.png"))
        self.assertEqual(j.buch(2026)["bilder"], [], "gelöschte Bilder fehlen einfach")

    def test_rechte_und_ziele(self):
        for weg in ("oeffnen", "kapsel", "kapsel-aendern"):
            self.assertEqual(rechte.ROUTEN[("POST", "/api/schatzkiste/" + weg)], "kreativ" if weg != "oeffnen" else rechte.ROUTEN[("POST", "/api/schatzkiste/oeffnen")])
        self.assertIn("schatzkiste", abenteuer.MEILENSTEINE)


@unittest.skipUnless(basis.sync_playwright, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    setUp, tearDown, foto, oeffne, tasten = (getattr(basis.AmFernseher, n) for n in ("setUp", "tearDown", "foto", "oeffne", "tasten"))

    def ruhig(self, name, ms=500):
        self.seite.wait_for_timeout(ms)
        self.foto(name)

    def test_post(self):
        s, k = self.seite, self.hub.schatzkiste
        heute = self.hub.uhr().date()
        k.eltern_aendern({"aktion": "brief", "text": "Liebe Mia, du hast heute so tapfer durchgehalten. Wir sind stolz auf dich!", "von": "Mama und Papa", "datum": heute.isoformat(), "diamanten": 5})
        k._schreibe(dict(k._lies(), start=(heute - timedelta(days=heute.weekday() + 7)).isoformat()))        # eine Woche verpasst: zwei Päckchen liegen da
        self.oeffne("spiel-schatzkiste", ".sk-tuer")
        self.ruhig("sk-eingang")
        self.tasten("Enter")
        s.wait_for_selector(".sk-paket")
        self.ruhig("sk-post")
        self.tasten("Enter")
        s.wait_for_selector(".sk-blatt")
        self.assertIn("tapfer", s.inner_text(".sk-brief"))
        self.ruhig("sk-elternbrief", 1200)
        self.tasten("Enter")
        s.wait_for_selector(".sk-paket")
        s.click(".sk-paket.sk-woche")
        s.wait_for_selector(".sk-buchstabe")
        self.ruhig("sk-brief", 3500)
        self.tasten("Escape")
        s.wait_for_selector(".sk-paket.morgen")
        self.assertEqual(s.locator("button.sk-fund").count(), 1)
        self.assertEqual(s.locator(".sk-satz i.da").count(), 1)
        self.assertEqual(s.locator(".sk-satz i").count(), 52)
        s.click(".sk-paket.morgen")
        s.wait_for_selector("text=Ein Päckchen am Tag")
        s.click("button.sk-fund")
        s.wait_for_selector(".sk-fakt")
        self.tasten("Escape", "Escape")
        s.wait_for_selector(".sk-tuer")
        self.tasten("Escape")
        s.wait_for_selector(".sk", state="detached")

    def test_volle_sammlung_und_raetsel(self):
        s, k = self.seite, self.hub.schatzkiste
        start = date(2026, 1, 5)
        self.hub.uhr.jetzt = self.hub.uhr.jetzt.replace(month=12, day=30)
        alle = [{"id": "woche-" + (start + timedelta(weeks=i)).isoformat(), "tag": (start + timedelta(weeks=i)).isoformat()} for i in range(51)]
        d = k._lies()
        d.update(start=start.isoformat(), auf=alle)
        k._schreibe(d)
        self.oeffne("spiel-schatzkiste", ".sk-tuer")
        self.tasten("Enter")
        s.wait_for_selector(".sk-paket")
        self.ruhig("sk-voll", 900)
        self.assertEqual(s.locator("button.sk-fund").count(), 51)
        lang = s.evaluate("""() => [...document.querySelectorAll('.sk-fund, .sk-satz span, .sk-geheim, .sk-paket')].filter((e) => { const r = e.getBoundingClientRect(); return [...e.children].some((k) => { const q = k.getBoundingClientRect(); return q.right > r.right + 1 || q.bottom > r.bottom + 1 || k.scrollWidth > k.clientWidth + 1 && k.clientWidth; }); }).map((e) => e.className + e.textContent)""")
        self.assertEqual(lang, [])
        frage = next(i for i in range(51) if post.inhalt(post.woche_nr(start + timedelta(weeks=i)) - 1)["art"] == "frage")
        tag = heute = self.hub.uhr().date()
        d["auf"] = [a for i, a in enumerate(alle) if i != frage]
        k._schreibe(d)
        self.tasten("Escape")
        self.tasten("Escape")
        s.wait_for_selector(".sk", state="detached")
        self.oeffne("spiel-schatzkiste", ".sk-tuer")
        self.tasten("Enter")
        s.wait_for_selector(".sk-paket.sk-woche")
        s.click(".sk-paket.sk-woche")
        s.wait_for_selector(".sk-blatt")
        self.ruhig("sk-raetsel", 3500)
        x = post.inhalt(post.woche_nr(start + timedelta(weeks=frage)) - 1)
        self.assertFalse(s.is_visible(".sk-fakt"), "die Lösung steht nicht schon da")
        s.locator(".sk-blatt .b-knopf").nth((x["richtig"] + 1) % len(x["antworten"])).click()
        self.assertEqual(s.locator(".sk-blatt .falsch").count(), 1)
        s.locator(".sk-blatt .b-knopf").nth(x["richtig"]).click()
        s.wait_for_selector(".sk-fakt", state="visible")
        self.ruhig("sk-geloest")
        self.assertTrue(tag == heute)

    def test_alle_briefe_passen_auf_die_seite(self):
        s, k = self.seite, self.hub.schatzkiste
        start = date(2026, 1, 5)
        d = k._lies()
        d.update(start=start.isoformat(), auf=[{"id": "woche-" + (start + timedelta(weeks=i)).isoformat(), "tag": "2026-02-02"} for i in range(52)])
        k._schreibe(d)
        self.oeffne("spiel-schatzkiste", ".sk-tuer")
        self.tasten("Enter")
        s.wait_for_selector("button.sk-fund")
        zu = []
        for i in range(52):
            s.locator("button.sk-fund").nth(i).click()
            s.wait_for_selector(".sk-blatt")
            if s.evaluate("() => { const b = document.querySelector('.sk-blatt'), t = b.querySelector('.sk-text'), r = b.getBoundingClientRect(); return t.scrollHeight > t.clientHeight + 2 || [...t.children].some((e) => e.getBoundingClientRect().bottom > r.bottom - 8 || e.getBoundingClientRect().top < r.top + 4 || e.scrollWidth > e.clientWidth + 2); }"):
                zu.append(i)
            if i in (3, 20, 40):
                self.ruhig("sk-fund-%d" % i, 200)
            self.tasten("Escape")
            s.wait_for_selector("button.sk-fund")
        self.assertEqual(zu, [], "diese Briefe laufen über")

    def test_zeitkapsel(self):
        s, k = self.seite, self.hub.schatzkiste
        zeich = self.seite.evaluate("""async () => { const c = document.createElement('canvas'); c.width = 1280; c.height = 720; const g = c.getContext('2d'); g.fillStyle = '#9ad0f0'; g.fillRect(0, 0, 1280, 720); g.fillStyle = '#e8493c'; g.beginPath(); g.arc(640, 360, 220, 0, 7); g.fill(); return c.toDataURL('image/png'); }""")
        ordner = os.path.join(self.ordner if hasattr(self, "ordner") else self.hub._pfad(""), "z")
        os.makedirs(ordner, exist_ok=True)
        for n in range(1, 4):
            with open(os.path.join(ordner, "bild-2026-12-%02d-120000.png" % n), "wb") as f:
                f.write(base64.b64decode(zeich.split(",")[1]))
        self.oeffne("spiel-schatzkiste", ".sk-tuer")
        s.click(".sk-tuer >> text=Zeitkapsel")
        s.wait_for_selector(".zk-kapsel.neu")
        self.ruhig("zk-leer")
        self.tasten("Enter")
        s.wait_for_selector(".zk-zeile")
        self.tasten("Enter")
        s.wait_for_selector(".zk-frage")
        self.ruhig("zk-fragen")
        self.tasten("Enter")
        s.wait_for_selector(".zk-feld")
        s.keyboard.type("Pfannkuchen mit Apfelmus")
        self.ruhig("zk-schreiben")
        s.locator(".pf-taste.pf-fertig").click()
        s.wait_for_selector(".zk-frage.da")
        self.assertIn("Pfannkuchen", s.inner_text(".zk-frage.da"))
        self.assertIn("gewaehlt", s.locator(".zk-frage").nth(1).get_attribute("class"))
        self.tasten("Escape")
        s.wait_for_selector(".zk-zeile")
        s.click("text=Bilder hineinlegen")
        s.wait_for_selector(".zk-foto")
        s.locator(".zk-foto").first.click()
        s.wait_for_selector(".zk-foto.da")
        self.ruhig("zk-bilder")
        self.tasten("Escape")
        s.wait_for_selector(".zk-zeile")
        s.click("text=Etwas sagen")
        s.wait_for_selector(".zk-aufnahme")
        self.ruhig("zk-ton")
        self.tasten("Escape")
        s.wait_for_selector(".zk-zeile")
        s.click("text=Wann geht sie auf?")
        s.wait_for_selector(".zk-tag")
        self.ruhig("zk-tage")
        s.click("text=In einem Monat")
        s.wait_for_selector(".zk-zeile")
        self.ruhig("zk-packen")
        self.tasten("Enter")
        s.wait_for_selector(".zk-kapsel:not(.neu)")
        self.ruhig("zk-vergraben", 1000)
        self.assertEqual(len(k.stand()["kapseln"]), 1)
        s.locator(".zk-kapsel:not(.neu)").click()
        s.wait_for_selector("text=noch geheim")
        self.tasten("Escape", "Escape")
        s.wait_for_selector(".sk", state="detached")
        self.hub.uhr.jetzt += timedelta(days=31)
        self.oeffne("spiel-schatzkiste", ".sk-tuer")
        s.wait_for_selector("text=Eine Kapsel darf auf!")
        s.click(".sk-tuer >> text=Zeitkapsel")
        s.wait_for_selector(".zk-kapsel.reif")
        self.ruhig("zk-reif")
        self.tasten("Enter")
        s.wait_for_selector(".zk-damals")
        self.ruhig("zk-offen", 3500)
        s.locator(".zk-damals").first.click()
        s.wait_for_selector(".zk-feld")
        s.keyboard.type("Pizza")
        s.locator(".pf-taste.pf-fertig").click()
        s.wait_for_selector(".zk-damals span:not(.fehlt) >> text=Pizza")
        s.locator(".zk-foto").first.click()
        s.wait_for_selector(".zk-bild img")
        self.ruhig("zk-gross")
        self.tasten("Escape")
        s.wait_for_selector(".zk-damals")

    def test_jahrbuch(self):
        s, h = self.seite, self.hub
        bild = self.seite.evaluate("""async () => { const c = document.createElement('canvas'); c.width = 1280; c.height = 720; const g = c.getContext('2d'); g.fillStyle = '#c8ecff'; g.fillRect(0, 0, 1280, 720); g.fillStyle = '#74c95a'; g.fillRect(0, 520, 1280, 200); g.fillStyle = '#ffd046'; g.beginPath(); g.arc(300, 200, 110, 0, 7); g.fill(); g.fillStyle = '#e8493c'; g.fillRect(700, 300, 260, 240); return c.toDataURL('image/png'); }""")
        ordner = os.path.join(h._pfad(""), "z")
        os.makedirs(ordner, exist_ok=True)
        zeit = h.uhr.jetzt.timestamp()
        for n in range(1, 6):
            pfad = os.path.join(ordner, "bild-2026-12-%02d-120000.png" % n)
            with open(pfad, "wb") as f:
                f.write(base64.b64decode(bild.split(",")[1]))
            os.utime(pfad, (zeit, zeit))
        h.abenteuer.geschafft("zauberstift", ["welt-1", "welt-4"])
        h.abenteuer.geschafft("insel", list(abenteuer.MEILENSTEINE["insel"])[:4])
        h.tournee.konzert({"song": "a", "treffer": 90, "anzahl": 100})
        h.schatzkiste.oeffnen(h.schatzkiste.stand()["post"]["pakete"][-1]["id"])
        self.oeffne("spiel-schatzkiste", ".sk-tuer")
        s.click(".sk-tuer >> text=Jahrbuch")
        s.wait_for_selector(".jb-seite canvas")
        self.ruhig("jb-1", 900)
        anzahl = int(re.search(r"von (\d+)", s.inner_text(".ab-marke")).group(1))
        self.assertEqual(anzahl % 2, 0)
        for i in range(2, anzahl // 2 + 1):
            s.locator(".jb-pfeil").last.click()
            s.wait_for_selector("text=Seite %d und %d" % (2 * i - 1, 2 * i))
            self.ruhig("jb-%d" % i, 900)
        self.tasten("ArrowRight", "ArrowLeft", "ArrowLeft", "ArrowLeft")
        s.wait_for_timeout(500)
        self.assertNotIn("und %d von" % anzahl, s.inner_text(".ab-marke"))
        self.tasten("Escape")
        s.wait_for_selector(".sk-tuer")

    def test_stimme_und_drucken(self):
        s, h = self.seite, self.hub
        s.close()
        b = self.pw.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required"])
        self.addCleanup(b.close)
        h.einstellungen_aendern({"drucken": {"aktiv": True, "adresse": "drucker.example"}})
        gefragt = []
        h.druckstelle.bitte = lambda *a, **k: (gefragt.append((a, k)), {"nr": 1, "schon": False})[1]
        s = self.seite = b.new_page(viewport={"width": 1920, "height": 1080}, bypass_csp=True)
        s.set_default_timeout(15000)
        s.on("pageerror", lambda e: self.fehler.append(str(e)))
        s.goto(basis.URL + "/")
        s.wait_for_selector(".kachel")
        self.oeffne("spiel-schatzkiste", ".sk-tuer")
        s.click(".sk-tuer >> text=Zeitkapsel")
        s.click(".zk-kapsel.neu")
        s.click("text=Etwas sagen")
        s.wait_for_selector(".zk-aufnahme")
        self.tasten("Enter")
        s.wait_for_selector("text=Ich höre dir zu")
        self.ruhig("zk-nimmt", 1700)
        self.tasten("Enter")
        s.wait_for_selector("text=Schön gesagt!")
        self.ruhig("zk-gesagt", 200)
        self.tasten("Enter")
        s.wait_for_selector(".zk-zeile")
        self.assertIn("Sekunden aufgenommen", s.inner_text(".zk-liste"))
        s.click("text=Wann geht sie auf?")
        s.click("text=In einem Jahr")
        s.click(".zk-zu")
        s.wait_for_selector(".zk-kapsel:not(.neu)")
        kid = h.schatzkiste.stand()["kapseln"][0]["id"]
        with wave.open(os.path.join(h._pfad("zeitkapsel"), kid + ".wav")) as w:
            self.assertEqual((w.getframerate(), w.getnchannels()), (22050, 1))
            self.assertGreater(w.getnframes(), 22050)
        self.tasten("Escape")
        s.click(".sk-tuer >> text=Jahrbuch")
        s.wait_for_selector(".jb-seite canvas")
        s.locator(".jb-seite.rechts").click()
        s.wait_for_selector(".dr-blatt canvas")
        self.ruhig("jb-druck", 300)
        self.assertEqual(s.evaluate("(() => { const c = document.querySelector('.dr-blatt canvas'); return [c.width, c.height]; })()"), [1654, 2339])
        self.tasten("Enter")
        s.wait_for_selector(".dr-box", state="detached")
        self.assertEqual(len(gefragt), 1)
        self.assertIn("jahrbuch", str(gefragt[0])[:400] + str(gefragt[0])[-400:])

    def test_elternkarten(self):
        import threading
        h, wo = self.hub, os.path.join(basis.REPO, "web")
        h.schatzkiste.kapsel_neu({"name": "Geheim", "bis": (h.uhr().date() + timedelta(days=30)).isoformat(), "antworten": {schatzkiste.FRAGEN[0][0]: "Pfannkuchen"}})
        h.pin_festlegen("482913", erster_start_am_tv=True)
        srv = basis.web.baue_server(basis.web.LanHandler, h, wo, os.path.join(h.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        e = self.browser.new_page(viewport={"width": 1100, "height": 1700})
        e.on("pageerror", lambda f: self.fehler.append(str(f)))
        e.on("dialog", lambda d: d.accept())
        e.goto("http://127.0.0.1:%d/eltern.html" % srv.server_address[1])
        e.fill("input", "482913")
        e.keyboard.press("Enter")
        e.wait_for_selector(".eh-inhalt")
        e.evaluate("location.hash = '#franzi/belohnungen/schatzkiste'")
        e.wait_for_selector("text=Ein Brief von euch")
        e.wait_for_selector("text=Gerade wartet kein Brief")
        e.fill("textarea", "Wir freuen uns auf dich!")
        e.click("text=In den Briefkasten legen")
        e.wait_for_selector("text=Kommt am")
        e.wait_for_timeout(500)
        if os.environ.get("FF_FOTOS"):
            e.screenshot(path=os.path.join(os.environ["FF_FOTOS"], "92s-sk-eltern.png"))
        self.assertEqual(h.schatzkiste.stand()["post"]["pakete"][0]["art"], "brief")
        self.assertNotIn("Pfannkuchen", e.inner_text("body"))
        e.locator(".eh-karte", has_text="Es passen sechs Kapseln").last.locator("button", has_text="Löschen").click()
        e.wait_for_selector("text=Noch keine Zeitkapsel vergraben")
        self.assertEqual(h.schatzkiste.stand()["kapseln"], [])
        e.close()
