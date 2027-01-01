"""9.0.2: Detektivfälle, Abenteuer und Quiz der Familienfabrik als eigene Spiele. Alle Daten hier sind für den Test erfunden."""
import copy
import http.server
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import fabrikspiele, web  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cf500f0003860180b45d43f10000000049454e44ae426082")
LANG = "Hinter dem Schuppen liegt ein nasser Handschuh, und im Gras sind Spuren zu sehen. " * 9


def _raetsel(art, **mehr):
    return dict({"art": art, "titel": "Rätsel " + art, "einleitung": "Schau genau hin.", "aufgabe": "Was stimmt?", "hilfe": "Denk nach.", "plus": 50, "minus": 10, "tipp_minus": 5}, **mehr)


def _tat(kennung, **mehr):
    return dict({"id": kennung, "symbol": "🔎", "name": "Aktion " + kennung, "text": "Was ist da?", "ergebnis": "Ergebnis zu %s." % kennung, "hinweis": None, "gibt_frei": [], "braucht_frei": None,
                 "braucht_aktion": None, "gesperrt": "", "raetsel": None}, **mehr)


def _ort(kennung, ab, *taten):
    return {"id": kennung, "name": "Ort " + kennung, "text": "Ein stiller Platz", "symbol": "🌲", "bild": None, "ab": ab, "gesperrt": "Noch zu.", "szene": LANG, "nebenbei": "Ein Vogel singt.", "aktionen": list(taten)}


def _ende(titel):
    return {"titel": titel, "text": "So ging es aus.", "bild": None, "symbol": "🏆", "abschnitte": [{"titel": "Was geschah", "text": LANG}, {"titel": "Danach", "text": "Alle lachen."}]}


def spieldaten():
    hinweise = {k: {"name": "Hinweis " + k, "kurz": "kurz", "text": "Text zu " + k, "symbol": "🧤", "bild": "img/a/eins.png" if k == "h1" else None, "marke": "", "falsche_spur": k == "h4"} for k in ("h1", "h2", "h3", "h4", "h5")}
    fall = {
        "id": "probe1", "nr": 1, "titel": "Der verschwundene Drache", "untertitel": "Ein Probefall", "stufe": 1, "stufe_name": "Leicht", "braucht": None, "kurz": "Ein Papierdrache ist weg.",
        "einleitung": [{"bild": "img/a/eins.png", "schritt": "Der Anruf", "titel": "Es klingelt", "text": LANG}, {"bild": None, "schritt": "", "titel": "Los", "text": "Auf geht es."}],
        "orte": [_ort("wiese", 0, _tat("t1", hinweis="h1", raetsel=_raetsel("code", loesung="407"), gibt_frei=["frei1"]), _tat("t2", hinweis="h2", raetsel=_raetsel("chiffre", aufgabe="BCD", loesung="ABC"), braucht_aktion="t1", gesperrt="Erst das Schloss.")),
                 _ort("steg", 2, _tat("t3", hinweis="h3", raetsel=_raetsel("karte", felder=[["🌲", "🌊", ""], ["🌲", "🌲", "⚓"], ["🌊", "🌲", "🌲"]], ziel=[1, 2], tipp="Ganz rechts.")),
                      _tat("t4", hinweis="h4", raetsel=_raetsel("schieben", symbole=["🍎", "🍌", "🍇", "🐶", "🐱", "🐰", "⭐", "🌙", ""], start=[0, 1, 2, 3, 4, 5, 8, 6, 7], leer=8, spalten=3)))],
        "hinweise": hinweise,
        "verdaechtige": [{"id": "p1", "name": "Person Eins", "rolle": "Gärtnerin", "text": "Gießt Blumen.", "symbol": "👮", "bild": "img/a/eins.png", "braucht_frei": None,
                          "fragen": [{"id": "wo", "frage": "Wo warst du?", "antwort": "Im Garten.", "marke": "Lüge?", "art": "lie"}], "gespraech": None},
                         {"id": "p2", "name": "Person Zwei", "rolle": "Bäcker", "text": "Backt Brot.", "symbol": "👻", "bild": None, "braucht_frei": "frei1", "fragen": None,
                          "gespraech": {"start": "a", "knoten": {"a": {"text": "Guten Tag!", "hinweis": None, "wahl": [{"text": "Was war los?", "weiter": "b"}, {"text": "Tschüss", "weiter": None}]},
                                                                 "b": {"text": LANG[:360], "hinweis": "h5", "wahl": [{"text": "Danke", "weiter": None}]}}}}],
        "verhoer_ab": 1, "kombis": [{"id": "k1", "name": "Nasse Spur", "braucht": ["h1", "h2"], "punkte": 40, "text": "Beides war nass."}], "kombi_text": "Was gehört zusammen?", "mappe_text": "",
        "tipps": {"hinweise": ["h1"], "orte": ["steg"], "liste": [{"name": "Hilfe", "bild": None, "text": "Fangt auf der Wiese an."}, {"name": "Hilfe", "bild": None, "text": "Weiter zum Steg."}], "tabelle": [0, 1, 1, -1]},
        "anklage": {"ab": 4, "knopf": "Fall lösen", "fehler_max": 2, "schritte": [
            {"id": "wer", "art": "wahl", "frage": "Wer war es?", "optionen": [{"id": p, "name": "Person " + n, "text": "", "symbol": "👮", "bild": None} for p, n in (("p1", "Eins"), ("p2", "Zwei"))], "ohne_wahl_aus": None,
             "richtig": "p2", "nebensache": False, "minus": 100, "zaehlt": True, "falsch": "Nein, die Person war es nicht."},
            {"id": "beweis", "art": "hinweise", "frage": "Welche zwei Beweise?", "mindestens": 2, "hoechstens": 2, "richtige": ["h1", "h5"], "noetig": 2, "nebensache": False, "minus": 0, "zaehlt": False, "falsch": "Das reicht nicht."}]},
        "wertung": {"start": 0, "ende_basis": 1000, "hinweis": 10, "ende_hinweis": 20, "zeitbonus": [{"unter_minuten": 20, "punkte": 300}], "raenge": [{"ab": 1200, "name": "Meister"}, {"ab": 0, "name": "Anfang"}]},
        "enden": {"geloest": _ende("Fall gelöst!"), "teils": None, "verloren": _ende("Nicht gelöst")}}
    zwei = copy.deepcopy(fall)
    zwei.update(id="probe2", nr=2, titel="Der zweite Fall", braucht="probe1", stufe=2)
    abenteuer = {"id": "insel", "titel": "Die Probe-Insel", "kurztitel": "Insel", "held": "Kim", "bild": "img/a/eins.png", "text": "Eine kleine Reise.", "start": "a",
                 "enden": [{"id": "gut", "symbol": "🏆", "name": "Alles gut", "punkte": 100}, {"id": "nass", "symbol": "🌊", "name": "Ganz nass", "punkte": 20}],
                 "knoten": {"a": {"text": LANG[:540], "ende": None, "wahl": [{"text": "Zum Strand", "symbol": "🏝️", "weiter": "b"}, {"text": "Ins Wasser", "symbol": "🌊", "weiter": "c"}]},
                            "b": {"text": "Da liegt der Schatz.", "ende": "gut", "wahl": []}, "c": {"text": "Platsch!", "ende": "nass", "wahl": []}}}
    quiz = {"id": "wissen", "art": "wissen", "titel": "Probe-Quiz", "reihe": "", "symbol": "💡", "adresse": None, "band": False, "punkte": [{"serie": 2, "punkte": 20}, {"serie": 0, "punkte": 10}], "zeitpunkte": 0, "runde": 3, "sekunden": 30,
            "bereiche": [{"id": "mix", "name": "🎲 Alles"}], "fragen": [{"frage": "Wie viel ist %d + 1?" % n, "antworten": [str(n + 1), "null", "viel", "wenig"], "richtig": 0, "erklaerung": "Eins mehr.", "bereich": None} for n in range(4)]}
    return {"schema": 1, "stand": "eins", "bilder": ["img/a/eins.png"], "detektiv": [fall, zwei], "abenteuer": [abenteuer],
            "quiz": [quiz, dict(quiz, id="g1", art="geschichte", titel="Zur Geschichte", adresse="die-probe", bereiche=[], sekunden=None),
                     dict(quiz, id="g2", art="geschichte", titel="Unbekannte Geschichte", adresse="gibt-es-nicht", bereiche=[], sekunden=None)]}


class FalscheFabrik:
    """Kleiner Server auf localhost statt app.familienfabrik.at"""
    def __init__(self):
        self.daten, self.status, self.anfragen, self.bild = spieldaten(), 200, [], PNG
        fabrik = self

        class Antwort(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                fabrik.anfragen.append(self.path)
                roh = fabrik.daten if isinstance(fabrik.daten, bytes) else json.dumps(fabrik.daten).encode()
                marke = '"%d"' % (hash(roh) & 0xffffff)
                if self.path != "/fernseher/spiele.json":
                    code, inhalt = 200, fabrik.bild
                elif fabrik.status != 200:
                    code, inhalt = fabrik.status, b""
                elif self.headers.get("If-None-Match") == marke:
                    code, inhalt = 304, b""
                else:
                    code, inhalt = 200, roh
                self.send_response(code)
                if code in (301, 302):
                    self.send_header("Location", "/anders.json")
                self.send_header("ETag", marke)
                self.send_header("Content-Length", str(len(inhalt)))
                self.end_headers()
                self.wfile.write(inhalt)
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Antwort)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.basis = "http://127.0.0.1:%d/" % self.server.server_address[1]

    def zu(self):
        self.server.shutdown()
        self.server.server_close()


def bereite(test, fabrik):
    """Hub mit eingeschalteten Kinderwelten, der die falsche Fabrik fragt"""
    ordner = tempfile.mkdtemp(prefix="ff-902-")
    test.addCleanup(shutil.rmtree, ordner, True)
    flicken = mock.patch.object(fabrikspiele, "BASIS", fabrik.basis)
    flicken.start()
    test.addCleanup(flicken.stop)
    hub = neuer_hub(ordner, Uhr(datetime(2026, 12, 24, 15, 0)))
    hub.einstellungen_aendern({"kinderwelten": {"aktiv": True}})
    hub.fabrikspiele._holer = None
    hub.kinderwelten.geschichten = lambda: [{"adresse": "die-probe"}]
    return hub


class AmServer(unittest.TestCase):
    def setUp(self):
        self.fabrik = FalscheFabrik()
        self.addCleanup(self.fabrik.zu)
        self.hub = bereite(self, self.fabrik)
        self.f = self.hub.fabrikspiele
        self.jetzt = 1000000.0
        self.f._zeit = lambda: self.jetzt

    def neu(self):
        f = fabrikspiele.Fabrikspiele(self.hub, zeit=lambda: self.jetzt)
        self.hub.fabrikspiele = f
        return f

    def test_laden_und_offline(self):
        self.assertEqual([k["adresse"] for k in self.hub.kinderwelten.spiele()], ["detektiv", "abenteuer", "quiz"])
        self.assertEqual(self.f.bild("img/a/eins.png"), (PNG, "image/png"))
        self.f.uebersicht("detektiv")
        self.assertEqual(self.fabrik.anfragen.count("/fernseher/spiele.json"), 1, "höchstens alle paar Stunden")
        self.jetzt += 7 * 3600
        self.f._holen()                                     # 304: nichts geändert
        self.assertEqual(self.f._info["geholt"], self.jetzt)
        self.fabrik.status = 500
        self.jetzt += 90 * 86400
        f = self.neu()
        self.assertEqual(f.spiel("detektiv", "probe1")["spiel"]["titel"], "Der verschwundene Drache")
        f._holen()
        self.assertEqual(f.bild("img/a/eins.png")[0], PNG, "auch das Bild geht ohne Internet")
        self.assertEqual([q["id"] for q in f.uebersicht("quiz")], ["wissen", "g1"], "nur Quiz zu lesbaren Geschichten")

    def test_kachel_erst_mit_spieldaten(self):
        da = lambda: "spiel-detektiv" in [k["id"] for k in self.hub.kacheln()]              # noqa: E731
        self.assertFalse(da())
        self.assertEqual(self.fabrik.anfragen, [], "die Startseite wartet nie auf das Netz")
        self.f.tick()
        for _ in range(100):
            if da():
                break
            time.sleep(0.05)
        self.assertTrue(da())
        self.assertTrue(self.hub.starte("spiel-detektiv")[0])
        self.hub.einstellungen_aendern({"kinderwelten": {"aktiv": True, "spiele": False}})
        self.assertFalse(da())

    def test_404_und_umleitung_oeffnen_die_webseite(self):
        for status in (404, 302):
            self.fabrik.status = status
            self.hub.fabrikspiele = self.neu()
            self.assertEqual([k["adresse"] for k in self.hub.kinderwelten.spiele()], ["abenteuer", "detektiv"])
            self.assertFalse(any(k.get("eigen") for k in self.hub.kinderwelten.spiele()))
        self.assertNotIn("/anders.json", self.fabrik.anfragen)

    def test_kaputte_daten_aendern_nichts(self):
        self.assertTrue(self.f.karten())
        for kaputt in (b"{kein json", b"[]", b"x" * (fabrikspiele.MAX_BYTES + 5), b"[" * 200000, b'{"schema": 2}'):
            self.fabrik.daten = kaputt
            self.jetzt += 7 * 3600
            self.f._holen()
            self.assertEqual(self.f.daten()["stand"], "eins")

    def test_schema_ist_streng(self):
        def ab(aendern):
            d = spieldaten()
            aendern(d)
            with self.assertRaises(ValueError):
                fabrikspiele.pruefe(d)
        ab(lambda d: d["bilder"].append("https://boese.example/x.png"))
        ab(lambda d: d["bilder"].append("img/../geheim.png"))
        ab(lambda d: d["bilder"].append("img/a.svg"))
        ab(lambda d: d["detektiv"][0]["orte"][0].update(bild="img/a/zwei.png"))
        ab(lambda d: d["detektiv"][0]["orte"][0]["aktionen"][0].update(hinweis="gibtsnicht"))
        ab(lambda d: d["detektiv"][0]["orte"][0].update(szene="x" * 5000))
        ab(lambda d: d["detektiv"][0]["orte"][0].update(szene={"html": 1}))
        ab(lambda d: d["detektiv"][0].update(braucht="probe2"))
        ab(lambda d: d["detektiv"][0]["orte"][1]["aktionen"][1]["raetsel"].update(start=[1, 0, 2, 3, 4, 5, 6, 7, 8]))
        ab(lambda d: d["abenteuer"][0]["knoten"]["a"]["wahl"][0].update(weiter="nirgends"))
        ab(lambda d: d["quiz"][0]["fragen"][0].update(richtig=9))
        d = spieldaten()
        d["detektiv"][0]["fremd"] = d["fremd"] = "weg"
        self.assertNotIn("fremd", json.dumps(fabrikspiele.pruefe(d)))

    def test_bilder_nur_aus_der_liste(self):
        self.f.daten()
        for name in ("img/a/anders.png", "../../etc/passwd", "https://boese.example/x.png", ""):
            with self.assertRaises(ValueError):
                self.f.bild(name)
        shutil.rmtree(os.path.join(self.f.ordner, "bilder"))
        self.fabrik.bild = b"<svg onload=1>"
        with self.assertRaises(ValueError):
            self.f.bild("img/a/eins.png")

    def test_stand_je_person(self):
        with self.assertRaises(ValueError):
            self.f.spiel("detektiv", "probe2")
        self.f.speichern({"art": "detektiv", "id": "probe1", "lauf": {"hinweise": ["h1", "h1", "x", 5], "aktionen": ["t1"], "sekunden": 9e99, "minus": -5, "fremd": "x"}})
        lauf = self.f.spiel("detektiv", "probe1")["stand"]["lauf"]
        self.assertEqual((lauf["hinweise"], lauf["aktionen"], lauf["sekunden"], lauf["minus"]), (["h1"], ["t1"], 0, 0))
        self.assertNotIn("fremd", lauf)
        self.assertTrue(self.f.uebersicht("detektiv")[0]["angefangen"])
        self.assertEqual(self.f.speichern({"art": "detektiv", "id": "probe1", "ergebnis": {"wie": "geloest", "punkte": 1500}}), {"ok": True, "neu": True, "rekord": 1500, "frei": ["Der zweite Fall"],
                         "andenken": [{"id": "fall-1", "text": "Den ersten Fall gelöst", "diamanten": 2, "ding": None}]})
        self.assertFalse(self.f.speichern({"art": "detektiv", "id": "probe1", "ergebnis": {"wie": "teils", "punkte": 700}})["neu"])
        self.assertIsNone(self.f.uebersicht("detektiv")[1]["zu"])
        self.assertTrue(self.f.speichern({"art": "abenteuer", "id": "insel", "ergebnis": {"ende": "gut"}})["neu"])
        self.assertFalse(self.f.speichern({"art": "abenteuer", "id": "insel", "ergebnis": {"ende": "gut"}})["neu"])
        self.assertEqual(self.f.uebersicht("abenteuer")[0]["enden"], [{"symbol": "🏆", "name": "Alles gut"}, None])
        for falsch in ({}, [], {"art": "detektiv", "id": "nix"}, {"art": "quiz", "id": "wissen", "ergebnis": {"punkte": -1}}, {"art": "abenteuer", "id": "insel", "ergebnis": {"ende": "x"}},
                       {"art": "detektiv", "id": "probe1", "lauf": {"hinweise": ["x" * 40000]}}):
            with self.assertRaises(ValueError):
                self.f.speichern(falsch)
        andere = os.path.join(self.hub.ordner, "andere")
        os.makedirs(andere)
        with mock.patch.object(self.hub, "_pfad", lambda name: os.path.join(andere, name)):
            self.assertFalse(self.f.uebersicht("detektiv")[0]["geloest"])

    def test_schalter_der_eltern(self):
        self.hub.einstellungen_aendern({"kinderwelten": {"aktiv": True, "spiele": False}})
        for tun in (lambda: self.f.uebersicht("quiz"), lambda: self.f.spiel("quiz", "wissen"), lambda: self.f.bild("img/a/eins.png"), lambda: self.f.speichern({"art": "quiz", "id": "wissen", "lauf": {}})):
            with self.assertRaises(ValueError):
                tun()
        self.assertEqual(self.fabrik.anfragen, [])


# ---------------------------------------------------------------- Am Fernseher, nur mit Tasten
FEHLER_IM_BILD = """() => { const s = document.querySelector('.fa-seite'); if (!s) return ['keine Seite']; const aus = [], rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
  const wer = (k) => k.tagName + '.' + k.className + ' „' + k.textContent.slice(0, 40) + '“';
  for (const k of s.querySelectorAll('*')) { const r = k.getBoundingClientRect(), st = getComputedStyle(k); if (!r.width || !r.height) continue;
    const rollt = k.closest('[data-rollt]');
    if (!rollt && !k.closest('.fa-foto') && (r.right > 1281 || r.left < -1 || r.bottom > 721 || r.top < -1)) aus.push('außerhalb: ' + wer(k));
    if (rollt && k.matches('[data-f].gewaehlt')) { const q = rollt.getBoundingClientRect(); if (r.top < q.top - 1 || r.bottom > q.bottom + 1) aus.push('Auswahl nicht sichtbar: ' + wer(k)); }
    /* Inhalt größer als sein Kasten? Gemessen am Inhalt selbst, damit auch abgeschnittene Zeilen auffallen (Fokusrahmen zählt nicht) */
    if (k.matches('.fa-karte, .b-knopf, .fa-blatt, .fa-text, .fa-anleitung, .fa-karte small, .fa-karte b, .fa-kopf h1, .fa-hinweis, .fa-taten, .fa-frage, .fa-lasche, .fa-orte, .fa-detail, .fa-tipp, .fa-quizfrage, .fa-punkte')) {
      const g = document.createRange(); g.selectNodeContents(k);
      if ([...g.getClientRects()].some((q) => q.width > 1 && (q.bottom > r.bottom + 4 || q.right > r.right + 4 || q.top < r.top - 4 && !k.matches('.fa-blatt') || q.left < r.left - 4)) && !(k.matches('.fa-karte') && k.querySelector('.fa-lasche') && [...g.getClientRects()].every((q) => q.bottom <= r.bottom + 4 && q.right <= r.right + 4))) aus.push('abgeschnitten: ' + wer(k)); }
    if ([...k.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()) && parseFloat(st.fontSize) < 2.4 * rem - .1) aus.push('Schrift zu klein: ' + wer(k)); }
  const teile = [...s.children].filter((k) => k.getClientRects().length); teile.slice(1).forEach((k, i) => { if (k.getBoundingClientRect().top < teile[i].getBoundingClientRect().bottom - 1) aus.push('überdeckt: ' + wer(teile[i]) + ' / ' + wer(k)); });
  return aus; }"""
WEG_ZU = """([sel, text]) => { const m = (k) => { const r = k.getBoundingClientRect(); return [(r.left + r.right) / 2, (r.top + r.bottom) / 2]; };
  const alle = [...document.querySelectorAll('.fa-seite [data-f]')], a = document.querySelector('.fa-seite .gewaehlt'), z = alle.find((k) => k.matches(sel) && (!text || k.textContent.includes(text)));
  if (!z) return null; if (a === z) return true; const [ax, ay] = m(a), [zx, zy] = m(z); return [zx - ax, zy - ay, alle.indexOf(a)]; }"""


class Spieler:
    """Spielt die Fabrik-Spiele nur mit Tasten: liest den Bildschirm und die Spieldaten, drückt Pfeile und OK."""
    def __init__(self, seite, hub, bild=None):
        self.s, self.hub, self.bild, self.maengel, self.gesehen = seite, hub, bild or (lambda name: None), [], set()

    def taste(self, *tasten):
        for t in tasten:
            self.s.keyboard.press(t)

    def ist(self, sel):
        return self.s.locator(sel).count() > 0

    def pruefe(self, name=None):
        self.maengel += [m for m in self.s.evaluate(FEHLER_IM_BILD) if m not in self.maengel]
        if name and name not in self.gesehen:
            self.gesehen.add(name)
            self.bild(name)

    def geh(self, sel, text="", ok=True):
        besucht = {}
        for _ in range(90):
            w = self.s.evaluate(WEG_ZU, [sel, text])
            if w is None:
                raise AssertionError("fehlt: %s %s" % (sel, text))
            if w is True:
                return self.taste("Enter") if ok else None
            waag, senk = "ArrowRight" if w[0] > 0 else "ArrowLeft", "ArrowDown" if w[1] > 0 else "ArrowUp"
            wahl = [senk, waag] if abs(w[1]) > 12 else [waag, senk]
            wahl += [t for t in ("ArrowDown", "ArrowRight", "ArrowUp", "ArrowLeft") if t not in wahl]
            t = min(wahl, key=lambda x: (besucht.get((w[2], x), 0), wahl.index(x)))
            besucht[(w[2], t)] = besucht.get((w[2], t), 0) + 1
            self.taste(t)
        raise AssertionError("nicht erreichbar: %s %s" % (sel, text))

    def lies(self, name=None):
        """Alle Leseseiten und Rückfragen mit OK durchblättern"""
        for i in range(60):
            if not self.ist(".fa-lesen:not(.fa-weg)"):
                return
            self.pruefe(name and (name if not i else "%s-%d" % (name, i)))
            self.taste("Enter")
        raise AssertionError("Lesen hört nicht auf")

    def raetsel(self, r):
        self.s.wait_for_selector(".fa-raetsel")
        self.pruefe("raetsel-" + r["art"])
        if r["art"] == "code":
            for i, z in enumerate(r["loesung"]):               # abwechselnd Zifferntaste und Pfeile
                self.taste(*([z] if i % 2 else ["ArrowUp"] * (int(z) + 1) + ["ArrowRight"]))
            self.taste("Enter")
        elif r["art"] == "chiffre":
            for g, z in zip(r["aufgabe"], r["loesung"]):
                n = (ord(z) - ord(g)) % 26
                self.taste(*(["ArrowUp"] * n if n < 14 else ["ArrowDown"] * (26 - n)), "ArrowRight")
            self.taste("Enter")
        elif r["art"] == "karte":
            y, x = r["ziel"]
            self.geh(".fa-feld:nth-child(%d)" % (y * len(r["felder"][0]) + x + 1))
        else:
            pfeile = {(-1, 0): "ArrowRight", (1, 0): "ArrowLeft", (0, -1): "ArrowDown", (0, 1): "ArrowUp"}
            zuege = self.s.evaluate("""async ([f, n]) => { const { naechsterZug } = await import('/js/spiele/fabrik-raetsel.js'); const aus = [];
              while (f.some((t, i) => t !== i)) { const l = f.indexOf(n * n - 1), p = naechsterZug(f, n); aus.push([p % n - l % n, Math.floor(p / n) - Math.floor(l / n)]); [f[l], f[p]] = [f[p], f[l]]; } return aus; }""", [r["start"], r["spalten"]])
            for z in zuege:
                self.taste(pfeile[tuple(z)])
        self.s.wait_for_selector(".fa-meldung.gut")
        self.pruefe("raetsel-%s-geloest" % r["art"])
        self.s.wait_for_selector(".fa-lesen:not(.fa-weg)")

    def stand(self, fall):
        return dict({k: [] for k in ("hinweise", "aktionen", "orte", "frei", "personen", "fragen", "kombis")}, **(self.hub.fabrikspiele._stand()["detektiv"].get(fall["id"], {}).get("lauf") or {}))

    def ruhe(self):
        self.s.wait_for_load_state("networkidle")

    def ermittle(self, fall):
        """Ab der Karte alles untersuchen, alle verhören und kombinieren"""
        gesprochen = {}
        for _ in range(60):
            self.s.wait_for_selector(".fa-zentrale")
            self.ruhe()
            self.pruefe("karte")
            l, weiter = self.stand(fall), False
            for o in fall["orte"]:
                offen = [a for a in o["aktionen"] if a["id"] not in l["aktionen"] and (not a["braucht_frei"] or a["braucht_frei"] in l["frei"])]
                if not offen or len(l["hinweise"]) < o["ab"]:
                    continue
                self.geh(".fa-ort", o["name"])
                self.lies("umschauen")
                a = next(a for a in offen if not a["braucht_aktion"] or a["braucht_aktion"] in l["aktionen"])
                self.pruefe("ort")
                self.geh(".fa-tat", a["name"])
                if a["raetsel"]:
                    self.raetsel(a["raetsel"])
                self.lies("ergebnis")
                self.pruefe()
                self.taste("Escape")
                weiter = True
                break
            if weiter:
                continue
            for v in fall["verdaechtige"]:
                if len(l["hinweise"]) < fall["verhoer_ab"] or (v["braucht_frei"] and v["braucht_frei"] not in l["frei"]) or gesprochen.get(v["id"]):
                    continue
                gesprochen[v["id"]] = weiter = True
                self.geh(".b-knopf", "Verhören")
                self.s.wait_for_selector(".fa-verhoere")
                self.pruefe("verhoere")
                self.geh(".fa-person", v["name"])
                if v["fragen"]:
                    self.pruefe("fragen")
                    for q in v["fragen"]:
                        self.geh(".fa-tat", q["frage"])
                        self.lies("antwort")
                    self.pruefe("fragen-fertig")
                else:
                    self.rede(v["gespraech"], v["name"])
                self.s.wait_for_selector(".fa-ortseite, .fa-verhoere")
                self.taste(*(["Escape"] * (2 if self.ist(".fa-ortseite") else 1)))
                break
            if weiter:
                continue
            k = next((k for k in fall["kombis"] if k["id"] not in l["kombis"] and all(h in l["hinweise"] for h in k["braucht"])), None)
            if not k:
                return
            self.geh(".b-knopf", "Kombinieren")
            self.pruefe("kombinieren")
            self.geh(".fa-kombi", k["name"])
            self.lies("kombination")
            self.pruefe("kombinieren-danach")
            self.taste("Escape")

    def rede(self, g, name):
        """Alle Zweige eines Gesprächs besuchen (immer die am wenigsten gewählte Antwort)"""
        wo, oft = g["start"], {}
        for _ in range(80):
            self.s.wait_for_selector(".fa-sprechblase")
            self.pruefe("gespraech")
            wahl = g["knoten"][wo]["wahl"]
            i = min(range(len(wahl)), key=lambda n: (oft.get((wo, n), 0), wahl[n]["weiter"] is None))
            alle = {(k, n) for k, x in g["knoten"].items() for n in range(len(x["wahl"]))}
            if oft.get((wo, i)) or len(oft) == len(alle):
                return
            oft[(wo, i)] = 1
            self.geh(".fa-tat", wahl[i]["text"])
            if wahl[i]["weiter"] is None:
                self.s.wait_for_selector(".fa-verhoere")
                if len(oft) == len(alle):
                    return
                self.geh(".fa-person", name)
                wo = g["start"]
            else:
                wo = wahl[i]["weiter"]

    def loese(self, fall, falsch=False):
        """Anklage: erst absichtlich falsch (wenn gewünscht), dann richtig bis zur Auflösung"""
        l = self.stand(fall)
        if falsch:
            s = fall["anklage"]["schritte"][0]
            self.geh(".b-knopf", fall["anklage"]["knopf"])
            self._schritte(fall, l, next(o for o in s["optionen"] if o["id"] != s["richtig"]))
            self.s.wait_for_selector(".fa-frage")
            self.pruefe("anklage-falsch")
            self.geh(".b-knopf", "Weiter ermitteln")
            self.s.wait_for_selector(".fa-zentrale")
        self.geh(".b-knopf", fall["anklage"]["knopf"])
        self._schritte(fall, l)
        self.s.wait_for_selector(".fa-schluss")
        self.s.wait_for_timeout(300)
        self.pruefe("schluss")
        self.geh(".b-knopf", "So war es wirklich")
        self.lies("aufloesung")
        self.s.wait_for_selector(".fa-schluss")

    def _schritte(self, fall, l, statt=None):
        for nr, s in enumerate(fall["anklage"]["schritte"]):
            self.pruefe("anklage-%d-%s" % (nr + 1, s["id"]))
            if s["art"] == "wahl":
                o = statt if statt and not nr else next(o for o in s["optionen"] if o["id"] == s["richtig"])
                if statt and nr and not self.s.evaluate(WEG_ZU, [".fa-option", o["name"]]):
                    o = next(x for x in s["optionen"] if self.s.evaluate(WEG_ZU, [".fa-option", x["name"]]))
                self.geh(".fa-option", o["name"])
            else:
                gut = [h for h in s["richtige"] if h in l["hinweise"]][:s["hoechstens"] or max(s["noetig"], s["mindestens"])]
                for h in gut:
                    self.geh('[data-h="%s"]' % h)
                self.pruefe("anklage-beweise")
                self.geh(".fa-detail .b-knopf")
        self.s.wait_for_selector(".fa-frage")
        self.pruefe("anklage-sicher")
        self.taste("Enter")


@unittest.skipIf(sync_playwright is None, "Playwright fehlt – make venv")
class AmFernseher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.fabrik = FalscheFabrik()
        self.addCleanup(self.fabrik.zu)
        self.hub = hub = bereite(self, self.fabrik)
        server = web.baue_server(web.KioskHandler, hub, os.path.join(REPO, "web"), os.path.join(hub.ordner, "z"), ("127.0.0.1", 0))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.s = self.browser.new_page(viewport={"width": 1280, "height": 720})
        self.addCleanup(self.s.close)
        self.fehler = []
        self.s.on("pageerror", lambda e: self.fehler.append(str(e)))
        self.s.goto("http://127.0.0.1:%d/" % server.server_address[1])
        self.spieler = Spieler(self.s, hub)

    def oeffne(self, nr):
        oeffne_reiter(self.s, nr)

    def ende(self):
        self.assertEqual(self.fehler, [])
        self.assertEqual(self.spieler.maengel, [])

    def test_ganzer_fall_nur_mit_tasten(self):
        p, fall = self.spieler, spieldaten()["detektiv"][0]
        self.oeffne(0)
        self.s.wait_for_selector(".fa-fall")
        p.pruefe()
        p.geh(".fa-fall", "Der zweite Fall")
        self.assertTrue(p.ist(".fa-fall"), "gesperrt")
        p.geh(".fa-fall", "Drache")
        self.s.wait_for_selector(".fa-lesen")
        p.lies()
        self.s.wait_for_selector(".fa-zentrale")
        p.geh(".fa-ort", "Ort steg")
        self.assertTrue(p.ist(".fa-zentrale"), "Ort noch zu")
        # falscher Code, dann Tipp: Abzug, aber es geht weiter
        p.geh(".fa-ort", "Ort wiese")
        p.lies()
        p.geh(".fa-tat", "Aktion t1")
        self.s.wait_for_selector(".fa-rad")
        p.taste("0", "0", "0", "Enter")
        self.s.wait_for_selector(".fa-meldung.schlecht")
        p.geh(".b-knopf", "Tipp")
        self.assertIn("4", self.s.inner_text(".fa-meldung.tipp"))
        p.taste("Escape", "Escape")
        p.ermittle(fall)
        p.ruhe()
        self.assertEqual(p.stand(fall)["minus"], 15)
        # mitten im Fall hinaus und weiterermitteln
        p.taste("Escape")
        self.s.wait_for_selector(".fa-fall")
        self.assertIn("Weiterermitteln", self.s.inner_text(".fa-fall"))
        p.taste("Enter")
        self.s.wait_for_selector(".fa-frage")
        p.taste("Enter")
        self.s.wait_for_selector(".fa-zentrale")
        p.geh(".b-knopf", "Beweismappe")
        p.pruefe()
        p.taste("ArrowDown", "Escape")
        p.loese(fall, falsch=True)
        # 1000 + 5*10 + 4*20 + 300 + 4*50 + 40 - 15 - 100
        self.assertEqual(self.s.inner_text(".fa-punkte .gesamt b"), "1555")
        self.assertEqual(self.hub.fabrikspiele._stand()["detektiv"]["probe1"]["rekord"], 1555)
        p.geh(".b-knopf", "Zu den Fällen")
        self.s.wait_for_selector(".fa-fall")
        self.assertFalse(p.ist(".fa-fall.zu"), "der nächste Fall ist offen")
        p.taste("Escape")
        self.s.wait_for_selector("text=1 von 2 gelöst")
        self.assertFalse(p.ist(".fa-seite"), "zurück in Geschichten & Rätsel")
        self.ende()

    def test_zweimal_falsch_ist_verloren(self):
        p, fall = self.spieler, spieldaten()["detektiv"][0]
        self.hub.fabrikspiele.speichern({"art": "detektiv", "id": "probe1", "lauf": {"hinweise": ["h1", "h2", "h3", "h5"], "orte": ["wiese"], "fehler": 1}})
        self.oeffne(0)
        self.s.wait_for_selector(".fa-fall")
        p.taste("Enter")
        self.s.wait_for_selector(".fa-frage")
        p.taste("Enter")
        self.s.wait_for_selector(".fa-zentrale")
        p.geh(".b-knopf", "Fall lösen")
        p._schritte(fall, p.stand(fall), fall["anklage"]["schritte"][0]["optionen"][0])
        self.s.wait_for_selector(".fa-schluss")
        p.pruefe()
        self.assertIn("Nicht gelöst", self.s.inner_text(".fa-schluss"))
        self.assertFalse(self.hub.fabrikspiele.uebersicht("detektiv")[0]["geloest"])
        self.ende()

    def test_kachel_auf_der_startseite(self):
        self.hub.fabrikspiele.daten()
        s = self.s
        s.reload()
        s.wait_for_function("() => window.FernsehFranzi?.startMs")
        s.evaluate("() => window.FernsehFranzi.zeige('spiel-detektiv')")
        s.click(".kachel[data-id=spiel-detektiv]")
        s.wait_for_selector(".fa-fall:has-text('Abenteuer')")
        s.wait_for_timeout(500)
        self.assertEqual(s.evaluate(FEHLER_IM_BILD), [])
        if os.environ.get("FF_BILDER"):
            s.screenshot(path=os.path.join(os.environ["FF_BILDER"], "detektiv-menue.png"))
        s.keyboard.press("ArrowRight")
        s.keyboard.press("Enter")
        s.wait_for_selector(".fa-abenteuer")
        s.wait_for_timeout(300)
        s.keyboard.press("Escape")
        s.wait_for_selector(".fa-fall.gewaehlt:has-text('Abenteuer')")
        s.keyboard.press("Escape")
        s.wait_for_function("() => !document.querySelector('.overlay')")
        self.assertEqual(self.fehler, [])

    def test_abenteuer(self):
        p = self.spieler
        self.oeffne(1)
        self.s.wait_for_selector(".fa-buch")
        p.pruefe()
        p.taste("Enter")
        self.s.wait_for_selector(".fa-weg")
        p.pruefe()
        p.geh(".fa-tat", "Zum Strand")
        p.ruhe()
        p.taste("Escape")                                   # Stand bleibt: weiterlesen
        self.s.wait_for_selector(".fa-buch")
        p.taste("Enter")
        self.s.wait_for_selector(".fa-frage")
        p.taste("Enter")
        self.s.wait_for_selector("text=Da liegt der Schatz.")
        p.taste("Enter")
        self.s.wait_for_selector(".fa-schluss")
        p.pruefe()
        self.assertIn("1 von 2 Enden", self.s.inner_text(".fa-schluss"))
        self.ende()

    def test_quiz(self):
        p = self.spieler
        self.oeffne(2)
        self.s.wait_for_selector(".fa-quiz")
        p.pruefe()
        p.taste("Enter")
        p.geh(".fa-option", "Alles")
        for _ in range(3):
            self.s.wait_for_selector(".fa-antwort[data-f]")
            n = int(re.search(r"\d+", self.s.inner_text(".fa-quizfrage")).group())
            p.pruefe()
            p.geh(".fa-antwort", str(n + 1))
            self.s.wait_for_selector(".fa-rueck.gut")
            p.pruefe()
            p.taste("Enter")
        self.s.wait_for_selector(".fa-schluss")
        p.pruefe()
        self.assertIn("50 Punkte", self.s.inner_text(".fa-schluss"))
        p.taste("Escape")
        self.s.wait_for_selector("text=Rekord 50")
        self.ende()


def oeffne_reiter(s, nr):
    """Startseite → Geschichten & Rätsel → Reiter Spiele → Eintrag nr"""
    ziel = s.url.split("#")[0] + "#spiel-kinderwelten"
    s.goto("about:blank")
    s.goto(ziel)
    s.wait_for_selector(".spiel-seite >> text=Draußen")
    for _ in range(6):
        s.wait_for_timeout(80)
        if s.evaluate("document.body.innerText.includes('Detektivfälle')"):
            break
        s.keyboard.press("ArrowRight")
    s.wait_for_selector("text=Detektivfälle")
    for _ in range(nr):
        s.keyboard.press("ArrowDown")
    s.keyboard.press("Enter")
    s.wait_for_selector(".fa-seite")


if __name__ == "__main__":
    unittest.main()
