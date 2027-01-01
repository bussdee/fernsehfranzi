"""9.3: Die vier großen Franzi-Spiele wachsen: Inhalt für Wochen, jeden Tag ein Stück - und Leinwände, die den Grafikspeicher wieder freigeben."""
import json
import os
import subprocess
import unittest
from datetime import date, timedelta

import test_92_spiele as basis

REPO = basis.REPO
GESTERN = (date.today() - timedelta(days=1)).isoformat()
HEUTE = date.today().isoformat()
ZAEHLER = """() => { const alt = document.createElement.bind(document), da = window.__flaechen = [];
  document.createElement = (n, ...r) => { const e = alt(n, ...r); if (String(n).toLowerCase() === 'canvas') da.push(e); return e; };
  window.__mb = () => da.reduce((s, c) => s + (c.width * c.height > 300 * 150 ? c.width * c.height * 4 : 0), 0) / 1048576; }"""


def node(js):
    js = js.replace("REPO/", REPO + "/")
    kopf = "const W = (n) => import(%s + n);\n" % json.dumps("file://" + os.path.join(REPO, "web/js/spiele/"))
    r = subprocess.run(["node", "--input-type=module", "-e", kopf + js], capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


class Regeln(unittest.TestCase):
    def test_tagesmass(self):
        e = node("""const t = await W('tagesmass.js'), d = {}; const a = [t.rest(d, 'x', 2, '2027-01-01')]; t.zaehle(d, 'x', '2027-01-01'); t.zaehle(d, 'y', '2027-01-01'); a.push(t.rest(d, 'x', 2, '2027-01-01'));
          t.zaehle(d, 'x', '2027-01-01'); a.push(t.rest(d, 'x', 2, '2027-01-01'), t.rest(d, 'x', 2, '2027-01-02')); a.push(t.tagNummer('2027-01-02') - t.tagNummer('2027-01-01')); console.log(JSON.stringify(a));""")
        self.assertEqual(e, [2, 1, 0, 2, 1])

    def test_tierrettung_reicht_wochen(self):
        e = node("""const w = await W('tierrettung-welt.js'), fs = await import('node:fs'); let z = 5; const rnd = () => (z = (z * 9301 + 49297) % 233280) / 233280;
          const d = w.neuerStand(), melde = new Set(), schritte = new Set(); let voll = 0, tage = 0, nacht = 0;
          for (; tage < 90 && !melde.has('gold-12'); tage++) for (let i = 0; i < w.AM_TAG; i++) {
            const o = w.WAELDER.filter((x) => d.gerettet >= x.ab).sort((a, b) => Math.min(...a.tiere.map((t) => d.buch[t] || 0)) - Math.min(...b.tiere.map((t) => d.buch[t] || 0)))[0], t = w.naechstesTier(d, o.id, rnd);
            const plan = w.behandlung(d.gerettet, rnd); plan.forEach((s) => schritte.add(s)); if (new Set(plan).size !== plan.length || plan.length < 3 || plan.length > 5 || plan.at(-1) !== 'streicheln') throw new Error(plan.join());
            if (w.bleibt(d, o.id, rnd)) nacht++; d.patient = { tier: t }; w.freilassen(d).forEach((m) => melde.add(m)); if (Object.keys(d.buch).length === 30) voll ||= tage; }
          const fehlt = Object.keys(w.TIERE).filter((t) => !fs.existsSync('REPO/web/bilder/spiele/tierrettung/' + t + '.png'));
          console.log(JSON.stringify({ melde: [...melde].sort(), schritte: [...schritte].sort(), voll, tage, nacht, fehlt, tiere: w.WAELDER.flatMap((x) => x.tiere).length }));""")
        self.assertEqual((e["fehlt"], e["tiere"]), ([], 30))
        self.assertEqual(e["schritte"], ["futter", "hoeren", "kletten", "medizin", "streicheln", "verband", "waschen"])
        self.assertGreaterEqual(e["voll"], 11, "Das Tierbuch ist nicht in ein paar Tagen voll")
        self.assertGreaterEqual(e["tage"], 18)
        self.assertLess(e["tage"], 60)
        self.assertGreater(e["nacht"], 5)
        from fernsehfranzi import abenteuer
        self.assertEqual(set(e["melde"]) - set(abenteuer.MEILENSTEINE["tierrettung"]), set())

    def test_insel_ferne_meer(self):
        e = node("""const W2 = await W('insel-welt.js'), w = W2, fs = await import('node:fs'); let z = 1; const rnd = () => (z = (z * 9301 + 49297) % 233280) / 233280;
          const d = w.neuerStand(), aus = { offenAb: 0 }; let tage = 0, touren = 0;
          for (; tage < 120 && w.entdecktHier(d, 'fern') < 12; tage++) { d.heute = {};
            if (w.fernOffen(d) && d.meer === 'nah') { aus.offenAb = tage; w.meerSetzen(d, 'fern'); w.anlegen(d, 'fernhafen'); }
            for (let r = 0; r < 4; r++) { touren++;
              for (const i of w.INSELN) { if (!d.entdeckt.includes(i.id) || !i.ware) continue; if (!d.angebot[i.id] && !d.auftraege.some((a) => a.an === i.id)) d.angebot[i.id] = w.angebotFuer(d, i.id, rnd); w.annehmen(d, i.id); }
              for (const a of [...d.auftraege]) for (const o of [a.von, a.an]) { if (!w.darfZu(d, w.insel(o))) throw new Error('gesperrt ' + o); if (w.darfEntdecken(d, o)) w.anlegen(d, o); }
              for (const i of w.INSELN) if (!d.entdeckt.includes(i.id) && w.darfZu(d, i) && w.darfEntdecken(d, i.id) && r === 3) { w.anlegen(d, i.id); }
              for (const t of ['rumpf', 'segel', 'laterne', 'lager']) w.ausbauen(d, t); } }
          aus.tage = tage; aus.inseln = w.entdecktHier(d, 'fern');
          const orte = {}; for (const m of ['nah', 'fern']) { w.meerSetzen(d, m); orte[m] = w.SCHAETZE.every((s) => [s.flasche, s.ort].every(([x, y]) => !w.zoneBei(x, y) && x > 100 && y > 200 && x < w.B - 100 && y < w.H - 100 && w.INSELN.every((i) => Math.hypot(i.x - x, i.y - y) > 380)));
            for (const i of w.INSELN) for (const k of w.INSELN) if (i !== k && Math.hypot(i.x - k.x, i.y - k.y) < 900) throw new Error('zu nah ' + i.id + k.id);
            const v = w.verteilen(rnd); if (v.muenzen.length < 50 || v.delfine.length < 5) throw new Error('leer'); }
          aus.orte = orte; aus.bilder = w.INSELN.filter((i) => !fs.existsSync('REPO/web/bilder/spiele/insel/' + i.datei + '.png')).map((i) => i.id);
          const f = w.neuerStand(); w.meerSetzen(f, 'nah'); let funde = 0, leer = 0;
          for (let t = 0; t < 40; t++) { const h = '2027-01-' + String(t % 28 + 1).padStart(2, '0'); f.heute = {}; const g = w.treibgut(f, h); if (f.funde.length < 24 && g.length !== 2) leer++; if (g.some((x) => w.zoneBei(x.x, x.y))) leer += 100; for (const _ of g) w.finden(f, rnd); if (f.funde.length === 24 && !funde) funde = t + 1; if (w.treibgut(f, h).length) leer += 1000; }
          aus.funde = funde; aus.leer = leer; aus.neuAmTag = (() => { const x = w.neuerStand(); ['affe', 'hase', 'biene'].forEach((i) => w.anlegen(x, i)); return [w.darfEntdecken(x, 'krabbe'), w.darfEntdecken(x, 'affe')]; })();
          console.log(JSON.stringify(aus));""")
        self.assertEqual((e["inseln"], e["bilder"], e["orte"]), (12, [], {"nah": True, "fern": True}))
        self.assertGreaterEqual(e["tage"], 8, "Beide Meere sind nicht in ein paar Tagen fertig")
        self.assertLess(e["tage"], 60)
        self.assertEqual((e["funde"], e["leer"], e["neuAmTag"]), (12, 0, [False, True]))


@unittest.skipIf(basis.sync_playwright is None, "Playwright fehlt – make venv")
@unittest.skipUnless(basis.port_frei(basis.PORT), "Port belegt")
class AmFernseher(unittest.TestCase):
    setUp, tearDown, foto, oeffne, tasten, _streich, _wisch = (getattr(basis.AmFernseher, n) for n in ("setUp", "tearDown", "foto", "oeffne", "tasten", "_streich", "_wisch"))
    TR = basis.AmFernseher.TR

    def test_grafikspeicher_bleibt_klein(self):
        """31.12.2026 am Gerät: Nach einigen Rätseln war der Grafikspeicher voll, Bilder fehlten. Alte Leinwände müssen sofort weg sein."""
        s = self.seite
        s.evaluate(ZAEHLER)
        self.hub.abenteuer.speichern("zauberstift", {"sterne": {str(i): 1 for i in range(20)}})
        self.oeffne("spiel-zauberstift", ".zs-punkt")
        s.wait_for_timeout(300)
        stand = []
        for nr in (0, 8, 14, 17, 3, 9):
            s.evaluate("(n) => FernsehFranzi.zustand.overlay.zeigeRaetsel(n)", nr)
            s.wait_for_timeout(350)
            stand.append(s.evaluate("__mb()"))
        self.assertLess(max(stand), 16, stand)
        self.assertLess(stand[-1] - stand[1], 1.5, "bei jedem Rätsel gleich viel: %s" % stand)
        self.tasten("Escape", "Escape")
        s.wait_for_selector(".overlay", state="detached")
        self.assertLess(s.evaluate("__mb()"), 1)
        self.hub.abenteuer.speichern("tierrettung", {"gerettet": 3, "buch": {"hase": 1, "frosch": 1, "igel": 1}, "patient": {"tier": "hase", "plan": ["waschen", "kletten", "futter", "streicheln"], "fertig": 0, "saat": 12}})
        self.oeffne("spiel-tierrettung", ".tt-station")
        for _ in range(4):
            self.tasten("Enter")
            s.wait_for_selector(".tt-pflege")
            s.wait_for_timeout(250)
            stand.append(s.evaluate("__mb()"))
            self.tasten("Escape")
            s.wait_for_selector(".tt-station")
        self.assertLess(max(stand[-4:]), 16, stand)
        self.tasten("Escape")
        s.wait_for_selector(".overlay", state="detached")
        self.assertLess(s.evaluate("__mb()"), 1)

    def test_tierrettung_ueber_nacht(self):
        s, x = self.seite, self.TR
        buch = {t: 4 for t in ("hase", "frosch", "schildkroete", "igel", "eichhoernchen", "fuchs", "reh", "vogel", "maus")}
        buch.update({t: 1 for t in ("eule", "waschbaer", "robbe", "pinguin", "kueken", "ferkel", "affe")})
        self.hub.abenteuer.speichern("tierrettung", {"gerettet": 28, "buch": buch, "betten": [{"tier": "robbe", "seit": GESTERN}, {"tier": "affe", "seit": HEUTE}], "patient": None})
        self.oeffne("spiel-tierrettung", ".tt-korb")
        s.wait_for_timeout(500)
        self.foto("tt-station-neu")
        self.assertEqual(s.locator(".tt-wald.zu").count(), 3)
        self.tasten("Enter")
        s.wait_for_function(x + ".schritt === 'hoeren'")
        s.wait_for_timeout(300)
        hx, hy = s.evaluate(x + ".herz")
        r = s.locator(".tt-feld").bounding_box()
        s.mouse.move(r["x"] + (hx + 12) * r["width"] / 720, r["y"] + (hy - 9) * r["height"] / 840, steps=4)
        s.wait_for_timeout(700)
        self.foto("tt-hoeren")
        s.wait_for_function("%s.schritt !== 'hoeren'" % x)
        s.evaluate("() => { const p = %s.d.patient; p.plan = ['hoeren', 'medizin', 'futter', 'streicheln']; }" % x)
        self.tasten("Escape")
        s.wait_for_selector(".tt-station")
        self.tasten("Enter")
        s.wait_for_function(x + ".schritt === 'medizin'")
        for n in range(3):
            s.wait_for_function("() => { const t = %s.tropfen; if (t.hat !== %d) return true; if (t.faellt) return false; const m = 66; const k = document.querySelector('.tt-feld'); return Math.abs(Math.sin(t.t * (1.5 + t.hat * 0.35))) < 0.09; }" % (x, n))
            self.tasten("Enter")
            if n == 0:
                s.wait_for_timeout(120)
                self.foto("tt-medizin")
            s.wait_for_function("%s.schritt !== 'medizin' || !%s.tropfen.faellt" % (x, x))
            if s.evaluate(x + ".schritt") != "medizin":
                break
        for _ in range(12):
            if s.evaluate(x + ".schritt") != "medizin":
                break
            s.wait_for_function("() => { const t = %s.tropfen; return %s.schritt !== 'medizin' || (!t.faellt && Math.abs(Math.sin(t.t * (1.5 + t.hat * 0.35))) < 0.09); }" % (x, x))
            self.tasten("Enter")
            s.wait_for_timeout(500)
        s.wait_for_function(x + ".schritt === 'futter'")
        self.tasten("Escape")
        s.wait_for_selector(".tt-station")
        s.click(".b-knopf:has-text('Tierbuch')")
        s.wait_for_selector(".tt-bild.gold")
        s.wait_for_timeout(400)
        self.foto("tt-buch-neu")
        self.assertEqual(s.locator(".tt-bild").count(), 30)

    def test_tierrettung_drei_am_tag(self):
        s, x = self.seite, self.TR
        self.hub.abenteuer.speichern("tierrettung", {"gerettet": 6, "buch": {"hase": 3, "igel": 3}, "heute": {"tag": HEUTE, "tiere": 3}, "patient": {"tier": "fuchs", "plan": ["streicheln"], "fertig": 1, "saat": 4, "nacht": True}})
        self.oeffne("spiel-tierrettung", ".tt-station")
        self.tasten("Enter")
        s.wait_for_selector(".ab-karte h2:has-text('Gute Nacht, Fuchs')")
        s.wait_for_timeout(400)
        self.foto("tt-gute-nacht")
        self.tasten("Enter")
        s.wait_for_selector(".tt-korb.schlaeft")
        s.click(".tt-wald.wiese")
        s.wait_for_selector("text=Für heute sind alle Tiere gefunden")
        self.assertEqual(s.evaluate(x + ".art"), "station")
        self.assertEqual(s.evaluate(x + ".d.gerettet"), 6, "Erst morgen darf es nach Hause")

    def test_insel_ferne_meer_und_museum(self):
        s, x = self.seite, "FernsehFranzi.zustand.overlay.pruefen()"
        nah = ["hafen", "affe", "hase", "krabbe", "eule", "biene", "fuchs", "frosch", "drache"]
        self.hub.abenteuer.speichern("insel", {"x": 3200, "y": 2310, "entdeckt": nah, "fertig": 12, "muenzen": 300, "ausbau": {"segel": 3, "rumpf": 3, "laterne": 3, "lager": 1}, "funde": [0, 2, 5, 9, 12, 15, 20]})
        self.oeffne("spiel-insel", ".in-meer")
        s.wait_for_function(x + ".nah()?.id === 'hafen'")
        s.evaluate("() => { const p = %s, g = p.gut()[0]; p.boot.x = g.x; p.boot.y = g.y + 130; }" % x)
        s.wait_for_timeout(1500)
        self.foto("in-treibgut")
        s.evaluate("() => { const p = %s; p.boot.y -= 60; }" % x)
        s.wait_for_selector(".ab-karte:has-text('8 von 24')")
        s.wait_for_timeout(300)
        self.foto("in-fund")
        self.assertIn("museum-8", self.hub.abenteuer.stand("insel")["geschafft"])
        self.tasten("Enter")
        s.evaluate("() => { const p = %s; p.boot.x = 3200; p.boot.y = 2310; p.boot.vx = p.boot.vy = 0; }" % x)
        s.wait_for_function(x + ".nah()?.id === 'hafen'")
        self.tasten("Enter")
        s.click(".b-knopf:has-text('Museum')")
        s.wait_for_selector(".in-fund >> nth=23")
        s.wait_for_timeout(300)
        self.foto("in-museum")
        self.tasten("ArrowRight", "Escape", "Enter")
        s.click(".b-knopf:has-text('Ins Ferne Meer')")
        s.wait_for_selector(".in-blase:has-text('Krake Kuno')")
        s.wait_for_timeout(500)
        self.foto("in-fernhafen")
        self.assertIn("fern-1", self.hub.abenteuer.stand("insel")["geschafft"])
        self.tasten("Escape")
        s.evaluate("() => { const p = %s; p.boot.x = 2150; p.boot.y = 1690; p.boot.vx = p.boot.vy = 0; }" % x)
        s.wait_for_function(x + ".nah()?.id === 'panda'")
        s.wait_for_timeout(1500)
        self.foto("in-fern")
        self.tasten("Enter")
        s.wait_for_selector(".in-blase:has-text('Panda Pao')")
        self.tasten("Escape")
        s.evaluate("() => { const p = %s; p.d.heute.inseln = 3; p.boot.x = 4250; p.boot.y = 1890; }" % x)
        s.wait_for_function(x + ".nah()?.id === 'katze'")
        self.tasten("Enter")
        s.wait_for_selector(".ab-karte:has-text('Hier schlafen schon alle')")
        self.tasten("Enter")
        s.evaluate("() => { const p = %s; p.boot.x = 3300; p.boot.y = 1900; }" % x)
        s.wait_for_function(x + ".nah() === undefined")
        self.tasten("Enter")
        s.wait_for_selector(".in-karte")
        s.wait_for_timeout(300)
        self.foto("in-fernkarte")
        self.tasten("Escape")

    LOESEN = "async () => { const w = await import('/js/spiele/zauberstift-welt.js'); const p = FernsehFranzi.zustand.overlay.pruefen(); p.z.striche = w.alsStriche(p.r.loesung); p.malen(); p.los(); }"

    def test_zauberstift_raetsel_des_tages(self):
        s = self.seite
        self.hub.abenteuer.speichern("zauberstift", {"sterne": {str(i): 2 for i in range(9)}, "tage": 6, "tagAm": GESTERN, "heute": {"tag": HEUTE, "neu": 2}})
        self.oeffne("spiel-zauberstift", ".zs-tages")
        s.wait_for_timeout(300)
        self.foto("zs-karte-neu")
        s.click(".zs-tages")
        s.wait_for_selector(".zs-kopf small:has-text('Rätsel des Tages · 7')")
        s.wait_for_timeout(400)
        s.evaluate(self.LOESEN)
        s.wait_for_selector(".ab-karte:has-text('Zauberbuch')", timeout=30000)
        self.assertIn("tage-7", self.hub.abenteuer.stand("zauberstift")["geschafft"])
        s.wait_for_timeout(500)
        self.foto("zs-tages")
        self.tasten("Enter")
        s.wait_for_selector(".zs-tages.fertig")
        s.evaluate("() => FernsehFranzi.zustand.overlay.zeigeRaetsel(9)")        # das dritte neue für heute
        s.wait_for_timeout(300)
        s.evaluate(self.LOESEN)
        s.wait_for_selector(".ab-karte:has-text('Morgen gibt es neue Rätsel')", timeout=30000)
        self.tasten("Escape")
        s.wait_for_selector(".zs-tages.fertig")
        s.locator(".zs-punkt").nth(10).click()
        s.wait_for_selector(".ab-karte:has-text('leer')")
        self.tasten("Enter")
        s.locator(".zs-punkt").nth(2).click()                                       # alte Rätsel gehen immer
        s.wait_for_selector(".zs-feld")

    def test_atelier_neue_schnitte_und_feierabend(self):
        s = self.seite
        a = self.hub.abenteuer
        a.speichern("atelier", {"info": {}, "kunden": 59, "schauen": 14, "herzen": 0, "heute": {"tag": HEUTE, "kunden": 4}, "wuensche": [
            {"tier": "🐙", "name": "Krake Kuno", "teil": "kleid", "farben": ["blau"]}, {"tier": "🐻", "name": "Bär Bruno", "teil": "krone", "farben": ["rot"]}, {"tier": "🐸", "name": "Frosch Quaki", "teil": "fluegel", "farben": ["grün"]}]})
        self.oeffne("spiel-atelier", ".at-tuer")
        s.click(".at-tuer:has-text('Nähen')")
        s.wait_for_selector(".at-schnitt >> nth=9")
        self.assertEqual(s.locator(".at-schnitt.zu").count(), 0)
        for i, teil in enumerate(("krone", "pirat", "kleid", "fluegel")):
            s.click(".at-stoff >> nth=%d" % (i % 3))
            s.click(".at-schnitt[data-teil=%s]" % teil)
            s.wait_for_timeout(300)
            self.foto("at-" + teil)
        self.tasten("Escape")
        s.click(".at-tuer:has-text('Stoff malen')")
        s.click(".at-werkzeug:has-text('Stempel')")
        s.wait_for_timeout(300)
        self.foto("at-stempel-neu")
        self.assertEqual(s.locator(".at-farbe.zu").count(), 8)                                # 10.0: drei neue Stempel
        b, f = s.locator(".at-palette").bounding_box(), s.locator(".at-feld").bounding_box()
        self.assertLess(b["y"] + b["height"], 1080, "Die Stempel passen aufs Bild")
        self.assertGreater(b["y"], f["y"] + f["height"] - 1)
        self.tasten("Escape")
        s.click(".at-tuer:has-text('Kunden')")
        s.click(".at-kunde >> nth=0")
        s.click(".ab-karte .b-knopf:has-text('Neu nähen')")
        s.wait_for_selector(".at-schnitt[data-teil=kleid].an")
        s.click(".at-stoff >> nth=1")
        s.click(".at-los")
        s.wait_for_selector(".ab-karte:has-text('Schneiderpuppe')")
        s.wait_for_timeout(400)
        self.foto("at-kunde-60")
        s.click(".ab-karte .b-knopf:has-text('Feierabend')")
        s.wait_for_selector(".ab-karte h2:has-text('Feierabend')")
        s.click(".ab-karte .b-knopf:has-text('Zum Eingang')")
        s.click(".at-tuer:has-text('Modenschau')")
        s.wait_for_selector(".at-zettel")
        self.assertEqual(self.hub.abenteuer.stand("atelier")["geschafft"], ["kunden-60"])

    def test_kunden_tragen_die_sachen(self):
        """Das Stück sitzt am Kunden: jeder Kunde mit jedem Schnitt, den er bekommen kann, auch wenn der Stoff nicht vermerkt ist"""
        s = self.seite
        aus = s.evaluate("""async () => { const t = await import('/js/spiele/atelier-schnitt.js'), k = await import('/js/spiele/atelier-kunden.js');
          const stoff = (f, r) => { const c = document.createElement('canvas'); c.width = c.height = 512; const g = c.getContext('2d'); g.fillStyle = f; g.fillRect(0, 0, 512, 512); g.fillStyle = '#ffd046'; for (let i = 0; i < 9; i++) { g.beginPath(); g.arc(80 + i % 3 * 170, 80 + (i / 3 | 0) * 170, r, 0, 7); g.fill(); } return c; };
          const a = stoff('#e8443a', 44), b = stoff('#2b3f9a', 44), alle = [{ id: 'w1', bild: a }, { id: 'w2', bild: b }], leer = [];
          for (const tier of Object.keys(k.FIGUREN)) for (const id of Object.keys(t.SCHNITTE)) { if (!k.passtZu(tier, id)) continue;
            const ohne = await k.anziehen(tier, '', a, a), mit = await k.anziehen(tier, id, t.schneidern(id, a), a), x = ohne.getContext('2d').getImageData(0, 0, 640, 850).data, y = mit.getContext('2d').getImageData(0, 0, 640, 850).data;
            let n = 0; for (let i = 0; i < x.length; i += 40) if (Math.abs(x[i] - y[i]) + Math.abs(x[i + 1] - y[i + 1]) + Math.abs(x[i + 2] - y[i + 2]) > 60) n++;
            if (n < 300) leer.push([tier, id, n]); ohne.width = mit.width = 0; }
          return { leer, zahl: Object.keys(k.FIGUREN).length, gemerkt: t.stoffZu('shirt', t.schneidern('shirt', b), alle, 'w1') === a, erkannt: t.stoffZu('shirt', t.schneidern('shirt', b), alle) === b, streifen: t.stoffZu('shirt', t.schneidern('shirt', stoff('#8ed14f', 80)), alle).width }; }""")
        self.assertEqual(aus, {"leer": [], "zahl": 26, "gemerkt": True, "erkannt": True, "streifen": 512})

    def test_stift_trifft_jeden_knopf(self):
        """Die goldene Franzi hat einen Glanzstreifen, der unsichtbar breiter ist als das Bild: Er lag über dem Schnitt „Poster“, Stift und Maus kamen nicht durch."""
        s, h = self.seite, self.hub
        h.franzi_stand()
        h.franzi_zustand["besitz"] += ["kleid-gold", "kleid-blume", "kleid-umhang"]
        h.franzi_zustand["angezogen"] = ["kleid-gold", "kleid-blume"]
        s.reload()
        s.wait_for_selector(".kachel")
        self.oeffne("spiel-atelier", ".at-tuer")
        s.wait_for_timeout(500)
        zu = """() => [...document.querySelectorAll('.b-wurzel.ab [data-f]')].filter((k) => { const r = k.getBoundingClientRect(); if (!r.width || !k.closest('.b-wurzel').classList.contains('ab')) return false;
          for (let i = 1; i < 12; i++) for (let j = 1; j < 12; j++) { const e = document.elementFromPoint(r.left + r.width * i / 12, r.top + r.height * j / 12); if (e?.closest('.franzi') && !k.contains(e)) return true; } return false; }).map((k) => k.dataset.name || k.textContent)"""
        self.assertEqual(s.evaluate(zu), [])
        stift = self.seite.context.new_cdp_session(s)

        def tippe(wahl, rutscht=0):
            b = s.locator(wahl).first.bounding_box()
            x, y = b["x"] + b["width"] * .7, b["y"] + b["height"] / 2
            for art, dx in (("mouseMoved", 0), ("mousePressed", 0), ("mouseMoved", rutscht / 2), ("mouseMoved", rutscht), ("mouseReleased", rutscht)):
                stift.send("Input.dispatchMouseEvent", {"type": art, "x": x + dx, "y": y, "button": "none" if art == "mouseMoved" and not dx else "left", "buttons": 1 if art != "mouseReleased" and (dx or art == "mousePressed") else 0,
                                                        "clickCount": 1, "pointerType": "pen", "force": .5})
        tippe(".at-tuer >> nth=0")
        s.wait_for_selector(".at-feld")
        s.wait_for_timeout(600)
        self.assertEqual(s.evaluate(zu), [])
        tippe(".at-feld", 60)
        tippe(".at-fertig")
        s.wait_for_selector(".ab-karte")
        tippe(".ab-karte button")
        s.wait_for_selector(".at-schnitt")
        s.wait_for_timeout(600)
        self.assertEqual(s.evaluate(zu), [])
        for teil in ("bommel", "poster"):
            tippe(".at-schnitt[data-teil=%s]" % teil, 14)
            self.assertEqual(s.get_attribute(".at-schnitt.an", "data-teil"), teil)
        tippe(".at-los", 14)
        s.wait_for_selector(".ab-karte h2:text-is('Fertig!')")
        self.assertEqual(self.hub.abenteuer.atelier()["werke"][-1]["art"], "poster")
        self.tasten("Escape")
        s.wait_for_selector(".at-tueren")
        tippe(".at-tuer:has-text('Kleiderschrank')")
        s.wait_for_selector(".at-stueck img")
        s.wait_for_timeout(400)
        tippe(".at-stueck img", 24)                                           # auf dem Bild gerutscht: klickt trotzdem
        s.wait_for_selector(".ab-karte h2:text-is('Poster')")


if __name__ == "__main__":
    unittest.main()
