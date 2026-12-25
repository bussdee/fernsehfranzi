"""Lernpakete: jede mitgelieferte Aufgabe hat genau eine richtige Lösung, Rechenaufgaben werden hier unabhängig nachgerechnet."""
import copy
import json
import os
import re
import sys
import unittest
from fractions import Fraction

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))

from fernsehfranzi import lernen, lernmuster, lernpaket  # noqa: E402

SAATEN = 120


def alle_pakete():
    for name in sorted(os.listdir(lernpaket.ORDNER)):
        with open(os.path.join(lernpaket.ORDNER, name), encoding="utf-8") as f:
            yield name, json.load(f)


def alle_aufgaben(saaten=0):
    """(Ort, Fach, Stufe, Aufgabe) – feste Aufgaben, Fragen zu Texten und auf Wunsch erzeugte."""
    for _, p in alle_pakete():
        for s in p["stationen"]:
            wo = p["id"] + "/" + s["id"]
            for a in s.get("aufgaben", []) + [x for t in s.get("texte", []) for x in t["fragen"]]:
                yield wo + "/" + a["id"], p["fach"], p["stufe"], a
            for nr, m in enumerate(s.get("muster", [])):
                for saat in range(saaten):
                    yield "%s/m:%d:%d" % (wo, nr, saat), p["fach"], p["stufe"], lernmuster.erzeuge(m, saat)


def zahl(t):
    return Fraction(t.replace(".", "").replace(",", "."))


def rechne(text):
    """Term aus Zahlen und + − · : ohne eval, Punkt vor Strich. None, wenn es kein reiner Term ist."""
    teile = re.findall(r"\d[\d.]*(?:,\d+)?|[+−\-·:×÷]", text)
    if re.sub(r"\s", "", text) != "".join(teile) or len(teile) < 3 or len(teile) % 2 == 0:
        return None
    try:
        werte, ops = [zahl(teile[0])], []
        for op, z in zip(teile[1::2], teile[2::2]):
            z = zahl(z)
            if op in "·×":
                werte[-1] *= z
            elif op in ":÷":
                werte[-1] /= z
            else:
                ops.append(op)
                werte.append(z)
    except (ValueError, ZeroDivisionError):
        return None
    summe = werte[0]
    for op, z in zip(ops, werte[1:]):
        summe = summe + z if op == "+" else summe - z
    return summe


class Pakete(unittest.TestCase):
    def test_alle_pakete_bestehen_den_pruefer(self):
        namen = [n for n, _ in alle_pakete()]
        self.assertGreaterEqual(len(namen), 30)
        for name, p in alle_pakete():
            with self.subTest(name):
                lernpaket.pruefe(p)
                self.assertEqual(name, p["id"] + ".json")
                self.assertTrue(p["quelle"] and p["lizenz"])
        bib = lernpaket.Bibliothek()
        self.assertEqual(len(bib.pakete()), len(namen))
        self.assertEqual(bib.fehler, [])

    def test_umfang_je_fach_und_klasse(self):
        """Schwerpunkt Klasse 3 und 4: dort gibt es in jedem Fach etwa so viele Stationen wie in Klasse 1 und 2 oder mehr."""
        n = {}
        for _, p in alle_pakete():
            n[p["fach"], p["stufe"]] = n.get((p["fach"], p["stufe"]), 0) + len(p["stationen"])
        for fach in ("mathe", "deutsch", "sachkunde", "englisch"):
            for stufe in (1, 2, 3, 4):
                self.assertGreaterEqual(n[fach, stufe], 4, (fach, stufe))
            self.assertGreaterEqual(n[fach, 3] + n[fach, 4], .9 * (n[fach, 1] + n[fach, 2]), fach)
        self.assertTrue(n["wissen", "jugend"] and n["tippen", "jugend"])

    def test_kennungen_sind_eindeutig_und_alte_schluessel_gehoeren_zu_einer_station(self):
        ids, alt = set(), {}
        for _, p in alle_pakete():
            for s in p["stationen"]:
                sid = p["id"] + "/" + s["id"]
                self.assertNotIn(sid, ids)
                ids.add(sid)
                for k in s.get("alt", []):
                    self.assertNotIn(k, alt, "%s: %s und %s" % (k, alt.get(k), sid))
                    alt[k] = sid

    def test_jede_erzeugte_aufgabe_besteht_den_pruefer(self):
        for wo, _, _, a in alle_aufgaben(SAATEN):
            lernpaket.pruefe_aufgabe(a, wo, muster=":" in wo)

    def test_jede_loesung_zaehlt_als_richtig_und_nichts_anderes(self):
        for wo, _, _, a in alle_aufgaben(3):
            a = dict(a, art=a.get("art", "wahl"))
            art, l = a["art"], lernen.loesung(a)
            if art == "finden":
                teile = [lernpaket.blank(t) for t in lernpaket.satzteile(a["satz"])]
                self.assertEqual([lernen.stimmt(a, i) for i in range(len(teile))].count(True), 1, wo)
                continue
            if art == "tippen":
                l = {"text": l, "fehler": 0}
            self.assertTrue(lernen.stimmt(a, l), wo)
            self.assertFalse(lernen.stimmt(a, None), wo)
            if art == "wahl":
                self.assertFalse(any(lernen.stimmt(a, x) for x in a["falsch"]), wo)
            if art in ("ordnen", "sortieren", "paare"):
                falsch = [[x[0], y[1]] for x, y in zip(l, l[1:] + l[:1])] if art == "paare" else l[::-1] if art == "ordnen" else [1 - min(1, x) for x in l]
                self.assertFalse(lernen.stimmt(a, falsch), wo)

    def test_loesung_steht_nicht_in_dem_was_der_bildschirm_bekommt(self):
        import random
        for wo, _, _, a in alle_aufgaben(3):
            a = dict(a, id="x", station="y", art=a.get("art", "wahl"))
            sicht = lernen.zeigen(a, random.Random(1))
            self.assertFalse({"richtig", "falsch", "reihe", "paare", "erklaerung", "sprich", "satz"} & set(sicht), wo)
            if a["art"] == "ordnen":
                self.assertNotEqual(sicht["teile"], a["reihe"], wo)


class Nachrechnen(unittest.TestCase):
    """Rechnet mit einem eigenen kleinen Rechner nach, nicht mit dem Code der Aufgaben-Muster."""

    def test_rechenaufgaben(self):
        geprueft = 0
        for wo, fach, _, a in alle_aufgaben(SAATEN):
            if fach != "mathe" or a.get("art", "wahl") not in ("zahl", "wahl", "strahl"):
                continue
            for form in (r"^(?:Rechne: |Wie viel ist |Was ist )?([\d.,\s+−\-·:×÷]+?)\s*(?:=\s*\?|=|\?)?$", ):
                m = re.match(form, a["frage"].strip())
                erg = rechne(m[1]) if m else None
                if erg is None:
                    continue
                antwort = str(a["richtig"]).split(" ")[0]
                if "Rest" in str(a["richtig"]) or not re.fullmatch(r"-?[\d.,]+", antwort):
                    continue
                self.assertEqual(erg, zahl(antwort), "%s: %s" % (wo, a["frage"]))
                for x in a.get("falsch", []):
                    if re.fullmatch(r"[\d.,]+", x):
                        self.assertNotEqual(erg, zahl(x), wo)
                geprueft += 1
        self.assertGreater(geprueft, 1500)

    def test_luecken_und_rest(self):
        luecken = reste = 0
        for wo, fach, _, a in alle_aufgaben(SAATEN):
            if fach != "mathe":
                continue
            m = re.fullmatch(r"(.+) ([+−·:]) (.+) = ([\d.]+|\?)", a["frage"].strip())
            if m and "?" in (m[1], m[3]) and a.get("art") == "zahl" and "Rest" not in a["frage"]:
                w = [str(a["richtig"]) if t == "?" else t for t in (m[1], m[3], m[4])]
                self.assertEqual(rechne("%s %s %s" % (w[0], m[2], w[1])), zahl(w[2]), wo)
                luecken += 1
            m = re.match(r"^(\d+) : (\d+)", a["frage"])
            if m and "Rest" in str(a["richtig"]):
                q, r = map(int, re.findall(r"\d+", a["richtig"]))
                self.assertEqual((q, r), divmod(int(m[1]), int(m[2])), wo)
                reste += 1
        self.assertGreater(luecken, 100)
        self.assertGreater(reste, 50)

    def test_mauern_und_vergleiche(self):
        mauern = vergleiche = 0
        for wo, fach, _, a in alle_aufgaben(SAATEN):
            if str(a.get("bild", "")).startswith("mauer:"):
                reihen = [z.split("|") for z in a["bild"][6:].split("/")]
                breite = len(reihen)
                # die gesuchte Zahl einsetzen; was dann noch fehlt, muss sich eindeutig aus dem Rest ergeben
                werte = [[a["richtig"] if x == "?" else int(x) if x.strip().isdigit() else None for x in z] for z in reihen]
                for _ in range(breite * breite):
                    for i in range(breite - 1):
                        for j in range(len(werte[i])):
                            o, l, r = werte[i][j], werte[i + 1][j], werte[i + 1][j + 1]
                            if o is None and None not in (l, r):
                                werte[i][j] = l + r
                            elif o is not None and l is None and r is not None:
                                werte[i + 1][j] = o - r
                            elif o is not None and r is None and l is not None:
                                werte[i + 1][j + 1] = o - l
                for i in range(breite - 1):
                    for j in range(len(werte[i])):
                        self.assertEqual(werte[i][j], werte[i + 1][j] + werte[i + 1][j + 1], "%s: %s" % (wo, a["bild"]))
                mauern += 1
            if fach == "mathe" and {a.get("richtig")} <= {"<", ">", "="}:
                m = re.search(r"passt\?\s+(.+?) ◯ (.+)", a["frage"])
                if m:
                    l, r = (rechne(x) if re.search(r"[+−·:]", x) else zahl(x) for x in m.groups())
                    self.assertEqual("<" if l < r else ">" if l > r else "=", a["richtig"], "%s: %s" % (wo, a))
                    vergleiche += 1
        self.assertGreater(mauern, 50)
        self.assertGreater(vergleiche, 50)

    def test_groessen_zeiten_runden_und_raetsel(self):
        """Umrechnen, Zeitspannen, Runden, Zahlenrätsel, römische Zahlen, Folgen, Teilbarkeit und Rechenpaare."""
        faktor = {"mm": 1, "cm": 10, "dm": 100, "m": 1000, "km": 1000000, "g": 1, "kg": 1000, "t": 1000000, "ml": 1, "l": 1000, "ct": 1, "€": 100, "s": 1, "min": 60, "h": 3600}
        stelle = {"Zehner": 10, "Hunderter": 100, "Tausender": 1000, "Zehntausender": 10000, "Hunderttausender": 100000}
        minuten = lambda t: int(t.split(":")[0]) * 60 + int(t.split(":")[1][:2])
        roemisch = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}

        def roem(t):
            w = [roemisch[c] for c in t]
            return sum(-x if any(y > x for y in w[i + 1:]) else x for i, x in enumerate(w))
        n = {}

        def gleich(art, ist, soll, wo, a):
            self.assertEqual(ist, soll, "%s: %s" % (wo, a))
            n[art] = n.get(art, 0) + 1
        for wo, fach, _, a in alle_aufgaben(SAATEN):
            if fach != "mathe" or "/m:" not in wo:
                continue
            f, r, art = a["frage"], a.get("richtig"), a.get("art", "wahl")
            m = re.fullmatch(r"(.+?) = \? (mm|cm|m|km|g|kg|t|ml|l|ct|s|min|h)", f)
            if m:
                teile = re.findall(r"([\d.]+) (€|[a-z]+)", m[1])
                gleich("umrechnen", sum(zahl(z) * faktor[e] for z, e in teile), r * faktor[m[2]], wo, a)
            m = re.match(r"Es ist (\d+:\d\d) Uhr\. Wie spät ist es (?:(\d+) Stunden? )?(?:und )?(?:(\d+) Minuten )?später", f)
            if m:
                gleich("später", (minuten(m[1]) + int(m[2] or 0) * 60 + int(m[3] or 0)) % 1440, minuten(r), wo, a)
            m = re.search(r"um (\d+:\d\d) Uhr und endet um (\d+:\d\d) Uhr\. Wie lange", f)
            if m and art == "zahl":
                gleich("dauer", minuten(m[2]) - minuten(m[1]), r, wo, a)
            m = re.fullmatch(r"Runde ([\d.]+) auf (\w+)\.", f)
            if m:
                k, z = stelle[m[2]], int(zahl(m[1]))
                gleich("runden", (z + k // 2) // k * k, int(zahl(str(r))), wo, a)
            m = re.search(r"Ich nehme sie mal (\d+) und (zähle|ziehe) (\d+) (?:dazu|ab)\. Es kommt (\d+)", f)
            if m:
                gleich("rätsel", r * int(m[1]) + int(m[3]) * (1 if m[2] == "zähle" else -1), int(m[4]), wo, a)
            m = re.fullmatch(r"Welche Zahl ist ([IVXLCDM]+)\?", f) or re.match(r"Wie schreiben die Römer die (\d+)", f)
            if m:
                gleich("römisch", roem(m[1]) if m[1].isalpha() else int(m[1]), r if m[1].isalpha() else roem(r), wo, a)
            m = re.search(r"weiter\?\s+([\d., ]+), …", f)
            if m:
                w = [int(zahl(x)) for x in m[1].split(", ")] + [r]
                d = [y - x for x, y in zip(w, w[1:])]
                gerade, wechsel = len(set(d)) == 1, d[0] == d[2] and d[1] == d[3 % len(d)] and len(d) >= 4
                gleich("folge", gerade or wechsel or len({Fraction(y, x) for x, y in zip(w, w[1:]) if x}) == 1, True, wo, a)
            m = re.search(r"ohne Rest durch (\d+)", f)
            if m or "Gerade oder ungerade" in f:
                for ding, korb in a["dinge"]:
                    gleich("teilbar", int(zahl(ding)) % int(m[1] if m else 2) == 0, korb == 0, wo, a)
            if art == "paare" and all(rechne(x) is not None for x, _ in a["paare"]):
                for x, y in a["paare"]:
                    gleich("paare", rechne(x), zahl(y), wo, a)
            m = re.search(r"Rechteck ist (\d+) cm lang und (\d+) cm breit", f)
            if m:
                b, h = int(m[1]), int(m[2])
                gleich("rechteck", 2 * (b + h) if "Umfang" in f else b * h, r, wo, a)
            if art == "ordnen":
                w = [zahl(re.match(r"[\d.]+", x)[0]) * faktor.get((x.split() + [""])[1], 1) for x in a["reihe"]]
                gleich("ordnen", w == sorted(w) or w == sorted(w, reverse=True), True, wo, a)
            m = re.match(r"(?:Welche Zahl ist das\?)\s+(.*)", f)
            if m:
                gleich("stellen", sum(int(z) * dict(stelle, Einer=1)[e] for z, e in re.findall(r"(\d) (\w+)", m[1])), r, wo, a)
        for art in ("umrechnen", "später", "dauer", "runden", "rätsel", "römisch", "folge", "teilbar", "paare", "rechteck", "ordnen", "stellen"):
            self.assertGreaterEqual(n.get(art, 0), 60, "%s %s" % (art, n))

    def test_muster_geben_zur_gleichen_saat_die_gleiche_aufgabe(self):
        for _, p in alle_pakete():
            for s in p["stationen"]:
                for m in s.get("muster", []):
                    self.assertEqual(lernmuster.erzeuge(m, 77), lernmuster.erzeuge(copy.deepcopy(m), 77))


class Pruefer(unittest.TestCase):
    GUT = {"id": "a", "art": "wahl", "frage": "1 + 1 = ?", "richtig": "2", "falsch": ["3", "4"]}

    def test_mehrdeutiges_wird_abgelehnt(self):
        lernpaket.pruefe_aufgabe(self.GUT)
        for schlecht in (dict(self.GUT, falsch=["2"]), dict(self.GUT, richtig="100 cm", falsch=["1 m"]), dict(self.GUT, richtig="1.000", falsch=["1000"]),
                         {"id": "a", "art": "finden", "frage": "x", "satz": "der Hund und der Ball", "richtig": "der"},
                         {"id": "a", "art": "ordnen", "frage": "x", "reihe": ["a", "b", "A"]},
                         {"id": "a", "art": "paare", "frage": "x", "paare": [["a", "1"], ["b", "1"], ["c", "2"]]},
                         {"id": "a", "art": "sortieren", "frage": "x", "koerbe": ["a", "b"], "dinge": [["1", 0], ["2", 0], ["3", 0], ["4", 0]]},
                         {"id": "a", "art": "strahl", "frage": "x", "von": 0, "bis": 100, "schritt": 10, "richtig": 45},
                         {"id": "a", "art": "uhr", "frage": "x", "richtig": "7:32"}, dict(self.GUT, art="gibtsnicht"), dict(self.GUT, extra=1),
                         dict(self.GUT, frage="<img src=x>")):
            with self.subTest(schlecht), self.assertRaises(ValueError):
                lernpaket.pruefe_aufgabe(schlecht)

    def test_kaputtes_paket_wird_gemeldet_und_nicht_geladen(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            for name, inhalt in (("kaputt.json", "{"), ("falsch.json", json.dumps({"format": 1}))):
                with open(os.path.join(tmp, name), "w") as f:
                    f.write(inhalt)
            with self.assertLogs("fernsehfranzi.lernen", "ERROR"):
                bib = lernpaket.Bibliothek(tmp)
                self.assertEqual(dict(bib.pakete()), {})
            self.assertEqual({x["datei"] for x in bib.fehler}, {"kaputt.json", "falsch.json"})

    def test_englische_toene_sind_vollstaendig(self):
        sys.path.insert(0, os.path.join(REPO, "werkzeuge"))
        import englisch_ton
        with open(os.path.join(englisch_ton.ZIEL, "liste.json"), encoding="utf-8") as f:
            liste = json.load(f)
        self.assertEqual([t for t in englisch_ton.texte() if t not in liste], [], "werkzeuge/englisch_ton.py ausführen")
        self.assertEqual([n for n in liste.values() if not os.path.exists(os.path.join(englisch_ton.ZIEL, n + ".ogg"))], [])


if __name__ == "__main__":
    unittest.main()
