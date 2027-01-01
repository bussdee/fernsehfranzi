"""10.0.0: Zauberstift mit Dschungel, Eisbergen und Werkstatt, Tierrettung in Savanne und Bambuswald, Regatta in der Inselreise."""
import json
import os
import shutil
import subprocess
import unittest

import test_92_spiele as basis

REPO = basis.REPO


def node(js):
    r = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, timeout=60, cwd=REPO)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


def modul(name):
    return json.dumps("file://" + os.path.join(REPO, "web/js/spiele", name))


@unittest.skipUnless(shutil.which("node"), "ohne Node")
class Regeln(unittest.TestCase):
    def test_tor_und_eis(self):
        """Ohne Schalter bleibt das Tor zu, ohne Eis reicht der Anlauf nicht"""
        d = node("""const W = await import(%s);
        const neu = W.RAETSEL.filter((r) => r.welt > 5), ohne = (r, was) => { const k = { ...r }; delete k[was]; if (was === "schalter") k.schalter = [-500, -500]; return W.probe(k, W.alsStriche(r.loesung)).ende; };
        console.log(JSON.stringify({ n: neu.length, tor: neu.filter((r) => r.tor).map((r) => ohne(r, "schalter")), eis: neu.filter((r) => r.eis).map((r) => ohne(r, "eis")) }));""" % modul("zauberstift-welt.js"))
        self.assertEqual(d["n"], 12)
        self.assertEqual(d["tor"], ["weg"] * 7)
        self.assertEqual(d["eis"], ["weg"] * 6)

    def test_werkstatt_rechnet(self):
        d = node("""const b = await import(%s), W = await import(%s);
        let f = b.neuesFeld(); const r = b.raetselAus({ feld: f, name: "x", welt: 0 });
        const loesung = [{ stift: "holz", p: [[470, 701], [1130, 701]] }], ende = W.probe(r, loesung).ende, ohne = W.probe(r, []).ende;
        f = b.setzen(f, 3, 3, "s"); const wandert = [...f].filter((c) => c === "s").length === 1 && b.zelle(f, 3, 3) === "s";
        const bleibt = b.setzen(f, 3, 3, ".") === f;
        let g = f; for (const x of [5, 6, 7, 8]) g = b.setzen(g, x, 2, "*");
        const w = b.setzen(f, 8, 2, "w"), t = b.setzen(f, 9, 2, "t"), voll = b.setzen(b.setzen(t, 12, 4, "T"), 12, 5, "T"), q = b.raetselAus({ feld: b.setzen(voll, 1, 7, "e"), name: "x", welt: 99 });
        console.log(JSON.stringify({ block: r.block, ende, ohne, wandert, bleibt, sterne: [...g].filter((c) => c === "*").length, fehlt: [f, w, t, voll].map(b.fehlt), tor: q.tor, eis: q.eis, welt: q.welt, lang: f.length,
          merk: b.merkbar([{ stift: "seil", p: Array.from({ length: 300 }, (_, i) => [i + 0.4, 5.2]) }])[0].length }));""" % (modul("zauberstift-bau.js"), modul("zauberstift-welt.js")))
        self.assertEqual(d["block"], [[0, 700, 500, 200], [1100, 700, 500, 200]])
        self.assertEqual((d["ende"], d["ohne"], d["wandert"], d["bleibt"], d["sterne"], d["lang"]), ("ziel", "weg", True, True, 3, 144))
        self.assertEqual([bool(x) for x in d["fehlt"]], [False, True, True, False])
        self.assertEqual((d["tor"], d["eis"], d["welt"]), ([[1224, 400, 52, 200]], [[100, 700, 100]], 7))
        self.assertLessEqual(d["merk"], 26)

    def test_regatta(self):
        d = node("""const R = await import(%s), W = await import(%s); const aus = { frei: [], zeit: [] };
        for (const m of ["nah", "fern"]) { const d = W.neuerStand(); W.meerSetzen(d, m); for (const k of R.STRECKEN[m]) { const [drei, zwei] = R.grenzen(k, W.INSELN), t = R.richtzeit(k, W.INSELN); aus.zeit.push(t < drei && drei < zwei && t < 60);
          aus.frei.push(k.bojen.every(([x, y]) => !W.zoneBei(x, y) && x > 150 && y > 200 && x < W.B - 150 && y < W.H - 100 && W.INSELN.every((i) => Math.hypot((i.x - x) / 262, (i.y + 8 - y) / 158) > 1.1))); } }
        const d = W.neuerStand(), k = R.ALLE[0]; W.meerSetzen(d, "nah"); aus.zu = R.offen(d, "nah", 1);
        const a = R.ankommen(d, k, 99, [1, 1, 2, 2], W.INSELN), b = R.ankommen(d, k, 5, [0, 0, 10, 20, 30, 40], W.INSELN), c = R.ankommen(d, k, 50, [9, 9], W.INSELN);
        console.log(JSON.stringify({ ...aus, a, b, c, geld: d.muenzen, auf: R.offen(d, "nah", 1), stand: d.regatta[k.id], geist: R.geistBei(d.regatta[k.id].w, 0.25), aus: R.geistBei(d.regatta[k.id].w, 9), uhr: R.uhr(65.25) }));""" % (modul("insel-regatta.js"), modul("insel-welt.js")))
        self.assertEqual((len(d["frei"]), all(d["frei"]), all(d["zeit"])), (12, True, True))
        self.assertEqual((d["zu"], d["auf"], d["geld"]), (False, True, 18))
        self.assertEqual((d["a"]["sterne"], d["b"]["sterne"], d["b"]["bestzeit"], d["c"]["bestzeit"], d["c"]["muenzen"]), (1, 3, True, False, 0))
        self.assertEqual((d["stand"]["t"], d["stand"]["w"], d["geist"], d["aus"]), (5, [0, 0, 10, 20, 30, 40], [5, 10], None))
        self.assertTrue(d["uhr"].startswith("1:05"))


class Andenken(unittest.TestCase):
    def test_kein_gegenstand_doppelt(self):
        from fernsehfranzi import franzi as f
        ids = [k[0] for k in f.KATALOG]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertNotIn("moebel-obstkorb", f.NICHT_KAUFBAR)
        for i in f.NUR_SPIEL:
            self.assertTrue(os.path.exists(os.path.join(REPO, "web/bilder/dinge", i + ".png")), i)

    def test_umzug(self):
        """Wer den Korb aus „Fit mit Franzi“ schon hatte, bekommt ihn unter seinem neuen Namen"""
        ordner, hub = basis.hub_mit_diamanten(self)
        d = hub.abenteuer._lies()
        d["geschafft"]["fit"] = ["sorten-15"]
        hub.abenteuer._schreibe(d)
        hub.abenteuer.umzug()
        hub.abenteuer.umzug()
        self.assertEqual(hub.franzi_zustand["besitz"].count("moebel-regenbogenkorb"), 1)


@unittest.skipIf(basis.sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(basis.port_frei(basis.PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    setUp, tearDown, oeffne, tasten = basis.AmFernseher.setUp, basis.AmFernseher.tearDown, basis.AmFernseher.oeffne, basis.AmFernseher.tasten

    def foto(self, name):
        if os.environ.get("FF_FOTOS"):
            self.seite.screenshot(path=os.path.join(os.environ["FF_FOTOS"], "10s-%s.png" % name))

    def text(self, t):
        self.seite.wait_for_function("(t) => document.body.innerText.includes(t)", arg=t)

    def test_neue_welten(self):
        s = self.seite
        self.hub.abenteuer.speichern("zauberstift", {"sterne": {str(i): 1 for i in range(44)}})
        self.oeffne("spiel-zauberstift", ".zs-punkt")
        self.assertEqual(s.locator(".zs-punkt").count(), 44)
        self.foto("zs-karte")
        for nr in (33, 37, 39, 43):
            s.evaluate("(n) => FernsehFranzi.zustand.overlay.zeigeRaetsel(n)", nr)
            s.evaluate("async () => { const w = await import('/js/spiele/zauberstift-welt.js'); const p = FernsehFranzi.zustand.overlay.pruefen(); p.z.striche = w.alsStriche(p.r.loesung); p.malen(); p.los(); }")
            s.wait_for_timeout(2200)
            self.foto("zs-%02d" % (nr + 1))

    def test_werkstatt(self):
        s = self.seite
        self.hub.abenteuer.speichern("zauberstift", {"sterne": {"0": 1}})
        self.oeffne("spiel-zauberstift", ".zs-bauen")
        s.click(".zs-bauen")
        s.wait_for_selector(".zw-karte.neu.gewaehlt")
        self.tasten("Enter")
        s.wait_for_selector(".zw-leiste")
        p = "FernsehFranzi.zustand.overlay.pruefen()"
        self.tasten("ArrowDown", "Enter")                                               # Stern: gleich unter dem Boden
        self.assertEqual(s.evaluate(p + ".z.teil"), "*")
        self.assertTrue(s.evaluate(p + ".z.feld"))
        self.tasten("ArrowUp", "Enter")
        self.assertEqual(s.evaluate(p + ".d.feld").count("*"), 1)
        self.tasten("Enter")
        self.assertEqual(s.evaluate(p + ".d.feld").count("*"), 0, "noch einmal OK nimmt es weg")
        self.tasten("Enter", "Escape")
        self.assertFalse(s.evaluate(p + ".z.feld"))
        k = s.locator(".zs-feld").bounding_box()                                        # Stift: Boden ziehen
        ort = lambda x, y: (k["x"] + (x + .5) * k["width"] / 16, k["y"] + (y + .5) * k["height"] / 9)
        s.click(".zw-teile .zs-taste:has-text('Boden')")
        s.mouse.move(*ort(6, 3)); s.mouse.down(); s.mouse.move(*ort(7, 3)); s.mouse.move(*ort(8, 3)); s.mouse.up()
        self.assertEqual(s.evaluate(p + ".d.feld")[3 * 16 + 6:3 * 16 + 9], "###")
        for name, x, y in (("Eis", 2, 7), ("Wirbel", 13, 2), ("Stacheln", 7, 8), ("Schlüssel", 11, 3)):
            s.click(".zw-teile .zs-taste:has-text('%s')" % name)
            s.mouse.click(*ort(x, y))
        self.foto("zw-bauen")
        s.click(".zs-los")                                                              # ein Wirbel allein geht nicht
        self.text("braucht immer einen zweiten")
        s.click(".zw-teile .zs-taste:has-text('Löschen')")
        for x, y in ((13, 2), (11, 3), (2, 7), (7, 8)):
            s.mouse.click(*ort(x, y))
        s.click(".zw-teile .zs-taste:has-text('Boden')")
        s.mouse.click(*ort(2, 7))
        s.click(".zs-los")
        s.wait_for_selector(".zs-tinte")
        s.evaluate("() => { const p = FernsehFranzi.zustand.overlay.pruefen(); p.z.striche = [{ stift: 'holz', p: [[470, 701], [1130, 701]] }]; p.malen(); p.los(); }")
        self.text("Dein Rätsel funktioniert!")
        self.foto("zw-fertig")
        self.tasten("Enter")
        s.wait_for_selector(".zw-karte:has-text('geschafft')")
        s.wait_for_timeout(1500)
        self.foto("zw-liste")
        d = self.hub.abenteuer.stand("zauberstift")
        self.assertTrue(d["stand"]["eigene"][0]["geloest"])
        self.assertIn("bau-1", d["geschafft"])
        self.tasten("Escape")
        s.wait_for_selector(".zs-bauen.gewaehlt")

    def test_regatta_fahren(self):
        s = self.seite
        self.hub.abenteuer.speichern("insel", {"entdeckt": ["hafen", "affe"], "muenzen": 5})
        self.oeffne("spiel-insel", ".in-meer")
        x = "FernsehFranzi.zustand.overlay.pruefen()"
        s.wait_for_function(x + ".nah() !== undefined && !document.querySelector('.ab-laedt')")
        s.evaluate("() => { const p = %s; p.boot.x = 3200; p.boot.y = 2330; p.boot.vx = p.boot.vy = 0; }" % x)
        s.wait_for_function(x + ".nah()?.id === 'hafen'")
        self.tasten("Enter")
        s.click("button:has-text('Regatta')")
        s.wait_for_selector(".in-strecke.gewaehlt")
        self.foto("re-liste")
        self.tasten("ArrowRight", "Enter")                                       # noch zu
        self.assertTrue(s.locator(".in-regatta").is_visible())
        self.tasten("ArrowLeft", "Enter")
        s.wait_for_selector(".in-rennen:not([hidden])")
        s.wait_for_timeout(1000)
        self.foto("re-start")
        s.wait_for_function(x + ".rennen().t > 0.3", timeout=8000)
        self.tasten("Escape")
        self.text("Die Uhr steht still")
        self.tasten("Enter")
        s.evaluate("""() => { const p = %s, r = p.rennen(); window.bot = setInterval(() => { const q = p.rennen(); if (!q) { clearInterval(window.bot); return; } p.boot.ziel = [...q.k.bojen[q.n]]; }, 30); }""" % x)
        s.wait_for_function(x + ".rennen().n === 1", timeout=12000)
        self.foto("re-faehrt")
        s.wait_for_selector(".ab-karte:has-text('Die erste Regatta gefahren')", timeout=14000)
        self.foto("re-ziel")
        s.click("button:has-text('Alle Strecken')")
        s.wait_for_selector(".in-regatta")
        d = self.hub.abenteuer.stand("insel")
        self.assertIn("regatta-1", d["geschafft"])

    def test_neue_waelder(self):
        s = self.seite
        voll = {t: 1 for t in "hase frosch schildkroete igel eichhoernchen fuchs reh vogel maus eule elefant panda".split()}
        self.hub.abenteuer.speichern("tierrettung", {"gerettet": 60, "buch": voll, "patient": None, "verband": 0, "betten": []})
        self.oeffne("spiel-tierrettung", ".tt-wald")
        self.assertEqual(s.locator(".tt-wald").count(), 10)
        s.wait_for_timeout(500)
        self.foto("tt-station")
        for id_ in ("savanne", "bambus"):
            s.click(".tt-wald." + id_)
            s.wait_for_selector("canvas")
            s.wait_for_timeout(1500)
            self.foto("tt-" + id_)
            self.tasten("Escape")
            s.wait_for_timeout(300)
            if not s.locator(".tt-wald").count():
                self.tasten("Enter")
            s.wait_for_selector(".tt-wald")
        s.click("button:has-text('Tierbuch')")
        s.wait_for_selector(".tt-seiten")
        s.wait_for_timeout(500)
        self.assertEqual(s.locator(".tt-bild").count(), 30)
        self.foto("tt-buch")


if __name__ == "__main__":
    unittest.main()
