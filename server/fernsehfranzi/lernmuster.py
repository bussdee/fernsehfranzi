"""FernsehFranzi 9 - Aufgaben-Muster: erzeugen Rechenaufgaben immer neu, statt sie einzeln aufzuschreiben.

Ein Muster steht als ``{"m": "einmaleins", "reihen": [3, 4]}`` in einer Station. ``erzeuge(muster, saat)`` liefert zu derselben Saat
immer dieselbe Aufgabe - so findet die Lernkartei eine falsch gelöste Aufgabe Tage später genau wieder. Die Aufgaben haben das
gleiche Format wie feste Aufgaben (``lernpaket.pruefe_aufgabe``); tests/test_lernpakete.py rechnet sie unabhängig nach.
"""
import random

SAAT_MAX = 100000
MUSTER = {}
STELLEN = (("Einer", 1), ("Zehner", 10), ("Hunderter", 100), ("Tausender", 1000), ("Zehntausender", 10000), ("Hunderttausender", 100000))
EN_EINER = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
            "nineteen").split()
EN_ZEHNER = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
STUNDEN = ("zwölf", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf")


def fmt(n):
    return "{:,}".format(n).replace(",", ".")


def englisch(n):
    if n == 100:
        return "one hundred"
    return EN_EINER[n] if n < 20 else EN_ZEHNER[n // 10] + ("-" + EN_EINER[n % 10] if n % 10 else "")


def roemisch(n):
    aus = ""
    for w, z in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"),
                 (4, "IV"), (1, "I")):
        while n >= w:
            aus, n = aus + z, n - w
    return aus


def muster(**vorgaben):
    """Erlaubte Felder mit ihrer Vorgabe - der Prüfer lässt nur diese zu."""
    def merke(f):
        MUSTER[f.__name__.rstrip("_")] = (f, vorgaben)
        return f
    return merke


def pruefe(m, wo="Muster"):
    if not isinstance(m, dict) or m.get("m") not in MUSTER:
        raise ValueError("%s: Aufgaben-Muster unbekannt." % wo)
    vorgaben = MUSTER[m["m"]][1]
    if set(m) - set(vorgaben) - {"m", "knobel"}:
        raise ValueError("%s: Muster „%s“ kennt ein Feld nicht." % (wo, m["m"]))
    for k, v in m.items():
        if k in vorgaben and (isinstance(vorgaben[k], bool) != isinstance(v, bool) or not isinstance(v, type(vorgaben[k]))):
            raise ValueError("%s: Muster „%s“, Feld %s hat den falschen Typ." % (wo, m["m"], k))
    try:
        for saat in range(3):
            erzeuge(m, saat)
    except (ValueError, IndexError, KeyError, ZeroDivisionError, TypeError) as f:
        raise ValueError("%s: Muster „%s“ passt nicht zusammen (%s)." % (wo, m["m"], f))
    return m


def erzeuge(m, saat):
    f, vorgaben = MUSTER[m["m"]]
    # Text als Saat: gleich auf jedem Gerät und in jeder Python-Version
    z = random.Random("%s|%d" % (sorted((k, str(v)) for k, v in m.items()), saat))
    a = f(z, **dict(vorgaben, **{k: v for k, v in m.items() if k not in ("m", "knobel")}))
    if m.get("knobel"):
        a["knobel"] = True
    return a


# ---------------------------------------------------------------- Helfer
def _falsch(z, richtig, kandidaten, n=3):
    aus = []
    for k in kandidaten:
        if k != richtig and k not in aus:
            aus.append(k)
    z.shuffle(aus)
    return aus[:n]


def _nahe(r, schritt=1):
    return [x for x in (r + schritt, r - schritt, r + 2 * schritt, r - 2 * schritt, r + 10 * schritt, r - 10 * schritt) if x >= 0]


def _zahl(z, frage, r, erklaerung, form="zahl", kandidaten=None, einheit="", **mehr):
    """Ergebnis eintippen (zahl) oder aus vier wählen (wahl)."""
    if form == "wahl":
        h = (" " + einheit) if einheit else ""
        return dict(mehr, art="wahl", frage=frage, richtig=fmt(r) + h, erklaerung=erklaerung,
                    falsch=[fmt(x) + h for x in _falsch(z, r, [k for k in (kandidaten or _nahe(r)) if k >= 0])])
    a = dict(mehr, art="zahl", frage=frage, richtig=r, erklaerung=erklaerung)
    if einheit:
        a["einheit"] = einheit
    return a


# ---------------------------------------------------------------- Rechnen
@muster(bis=100, ab=0, schritt=1, op="+-", form="zahl", ohne=False)
def plusminus(z, bis, ab, schritt, op, form, ohne):
    """Plus und Minus; ``ohne``: ohne Zehnerübergang. form luecke: der zweite Summand fehlt."""
    s = schritt
    for _ in range(200):
        o = z.choice(op)
        a, b = z.randint(max(1, ab // s), bis // s - 1) * s, z.randint(1, max(1, bis // s - 1)) * s
        if o == "+" and a + b > bis or o == "-" and b > a:
            continue
        if ohne and (a % 10 + b % 10 > 9 if o == "+" else a % 10 < b % 10):
            continue
        break
    else:
        o, a, b = "+", s, s
    r = a + b if o == "+" else a - b
    zeichen = "+" if o == "+" else "−"
    if form == "luecke":
        return _zahl(z, "%s %s ? = %s" % (fmt(a), zeichen, fmt(r)), b,
                     "Rechne rückwärts: %s − %s = %s." % ((fmt(r), fmt(a), fmt(b)) if o == "+" else (fmt(a), fmt(r), fmt(b))))
    zehn = b // 10 * 10
    if b >= 11 and b % 10 and bis <= 1000:
        zwischen = a + zehn if o == "+" else a - zehn
        e = "Erst die Zehner: %d %s %d = %d. Dann die Einer: %d %s %d = %d." % (a, zeichen, zehn, zwischen, zwischen, zeichen, b % 10, r)
    elif bis > 1000:
        e = "Schreib die Zahlen genau untereinander und fang bei den Einern an. Es kommt %s heraus." % fmt(r)
    elif o == "+":
        e = "%d und noch %d dazu sind %d." % (a, b, r)
    else:
        e = "Probe: %d + %d = %d." % (r, b, a)
    return _zahl(z, "%s %s %s = ?" % (fmt(a), zeichen, fmt(b)), r, e, form, _nahe(r, max(s, 10 if bis > 200 else 1)))


@muster(auf=[100], schritt=1)
def ergaenzen(z, auf, schritt):
    n = z.choice(auf)
    a = z.randint(1, n // schritt - 1) * schritt
    e = "%s − %s = %s." % (fmt(n), fmt(a), fmt(n - a))
    if n >= 100 and a % 10 and a + 10 - a % 10 < n:
        e = "Erst bis zum nächsten Zehner: %d + %d = %d. Dann weiter bis %s." % (a, 10 - a % 10, a + 10 - a % 10, fmt(n))
    return _zahl(z, "%s + ? = %s" % (fmt(a), fmt(n)), n - a, e)


@muster(reihen=[2, 5, 10], op="·", form="zahl")
def einmaleins(z, reihen, op, form):
    a, b, o = z.choice(reihen), z.randint(1, 10), z.choice(op)
    r = a * b
    if b == 1:
        tipp = "Einmal %d bleibt %d." % (a, r)
    elif a == 10:
        tipp = "Mal 10 ist leicht: Häng an die %d eine Null an." % b
    elif b in (2, 5, 10):
        tipp = "%d · %d gehört zu den Königsaufgaben – sie helfen bei allen anderen." % (b, a)
    else:
        n = max(k for k in (2, 5, 10) if k < b)
        tipp = "Fang bei %d · %d = %d an, dann noch %d · %d dazu: %d." % (n, a, n * a, b - n, a, r)
    if o == ":":
        return _zahl(z, "%d : %d = ?" % (r, a), b, "Denk an die Malaufgabe: %d · %d = %d." % (b, a, r), form, _nahe(b))
    if form == "luecke":
        return _zahl(z, "? · %d = %d" % (a, r), b, "%d passt %d-mal in die %d." % (a, b, r))
    return _zahl(z, "%d · %d = ?" % (b, a), r, tipp, form, [r + a, r - a, r + 1, r - 1, r + 10, (b + 1) * (a + 1)])


@muster(reihen=[2, 3, 4, 5, 6, 7, 8, 9], op="·")
def malpaare(z, reihen, op):
    """Vier Aufgaben mit verschiedenen Ergebnissen zuordnen."""
    paare, werte = [], set()
    while len(paare) < 4:
        a, b = z.choice(reihen), z.randint(2, 9)
        r, text = (a * b, "%d · %d" % (b, a)) if op == "·" else (b, "%d : %d" % (a * b, a))
        if r not in werte:
            werte.add(r)
            paare.append([text, str(r)])
    return {"art": "paare", "frage": "Was gehört zusammen?", "paare": paare, "erklaerung": "Fang mit der Aufgabe an, die du sicher weißt."}


@muster(teiler=[2, 3, 4, 5, 6, 7, 8, 9], form="wahl")
def rest(z, teiler, form):
    b, q = z.choice(teiler), z.randint(2, 9)
    rst = z.randint(1, b - 1)
    a = b * q + rst
    e = "%d · %d = %d. Bis %d fehlen noch %d – das ist der Rest." % (q, b, q * b, a, rst)
    if form == "zahl":
        return _zahl(z, "%d : %d = %d Rest ?" % (a, b, q), rst, e)
    k = [(q, rst + 1), (q, rst - 1), (q + 1, rst), (q - 1, rst), (q + 1, rst - 1)]
    return {"art": "wahl", "frage": "%d : %d = ?" % (a, b), "richtig": "%d Rest %d" % (q, rst), "erklaerung": e,
            "falsch": ["%d Rest %d" % x for x in _falsch(z, (q, rst), [x for x in k if x[1] >= 0])]}


@muster(a=[11, 99], b=[2, 9], mal=[1], op="·", form="zahl")
def gross(z, a, b, mal, op, form):
    """Halbschriftlich: zweistellig mal einstellig, Zehnerzahlen (``mal``), auch geteilt."""
    x, y = z.randint(*a) * z.choice(mal), z.randint(*b) * z.choice(mal)
    r = x * y
    if z.choice(op) == ":":
        return _zahl(z, "%s : %s = ?" % (fmt(r), fmt(y)), x, "Probe: %s · %s = %s." % (fmt(x), fmt(y), fmt(r)), form, _nahe(x, 10 if x > 100 else 1))
    if 10 < x < 1000 and x % 10 and y < 10:
        teile = [s for s in (x // 100 * 100, x % 100 // 10 * 10, x % 10) if s]
        e = "Zerlege: " + " + ".join("%d · %d" % (t, y) for t in teile) + " = " + " + ".join(str(t * y) for t in teile) + " = %s." % fmt(r)
    elif x % 10 == 0 or y % 10 == 0:
        kx, ky, nullen = x, y, 0
        while kx % 10 == 0:
            kx, nullen = kx // 10, nullen + 1
        while ky % 10 == 0:
            ky, nullen = ky // 10, nullen + 1
        e = "Rechne %d · %d = %d und häng %s an." % (kx, ky, kx * ky, "eine Null" if nullen == 1 else "%d Nullen" % nullen)
    else:
        e = "Rechne in Schritten: %s · %s + %s · %s = %s." % (fmt(x), fmt(y // 10 * 10), fmt(x), y % 10, fmt(r))
    return _zahl(z, "%s · %s = ?" % (fmt(x), fmt(y)), r, e, form, [r * 10, r // 10, r + x, r - x, r + y, r - 10])


@muster(bis=100)
def doppelt(z, bis):
    n = z.randint(2, bis // 2)
    if z.random() < .5:
        return _zahl(z, "Wie viel ist das Doppelte von %s?" % fmt(n), 2 * n, "%s + %s = %s." % (fmt(n), fmt(n), fmt(2 * n)))
    return _zahl(z, "Wie viel ist die Hälfte von %s?" % fmt(2 * n), n, "%s und %s sind zusammen %s." % (fmt(n), fmt(n), fmt(2 * n)))


@muster(bis=20, rechnen=False)
def vergleich(z, bis, rechnen):
    a, b = z.randint(0, bis), z.randint(0, bis)
    if z.random() < .2:
        b = a
    elif z.random() < .4:
        b = max(0, min(bis, a + z.choice((-10, -1, 1, 10))))
    r = ">" if a > b else "<" if a < b else "="
    links = fmt(a)
    if rechnen and a > 2:
        t = z.randint(1, a - 1)
        links = "%s + %s" % (fmt(t), fmt(a - t))
    return {"art": "wahl", "frage": "Welches Zeichen passt?  %s ◯ %s" % (links, fmt(b)), "richtig": r, "falsch": [x for x in "<>=" if x != r],
            "erklaerung": ("Links sind es %s. " % fmt(a) if links != fmt(a) else "") + ("Beide sind gleich groß." if r == "=" else
                          "Die offene Seite zeigt zur größeren Zahl, das ist %s." % fmt(max(a, b)))}


@muster(bis=20, art="1")
def nachbar(z, bis, art):
    if art == "1":
        n, vor = z.randint(1, bis - 1), z.random() < .5
        r = n - 1 if vor else n + 1
        return _zahl(z, "Welche Zahl kommt direkt %s der %s?" % ("vor" if vor else "nach", fmt(n)), r,
                     "Beim Zählen: %s, %s, %s." % (fmt(n - 1), fmt(n), fmt(n + 1)))
    s = int(art)
    n = z.randint(1, bis // s - 1) * s + z.randint(1, s - 1)
    unten = n // s * s
    vor = z.random() < .5
    name = {10: "Nachbarzehner", 100: "Nachbarhunderter", 1000: "Nachbartausender"}[s]
    return _zahl(z, "Wie heißt der %s %s von %s?" % ("kleinere" if vor else "größere", name, fmt(n)), unten if vor else unten + s,
                 "%s liegt zwischen %s und %s." % (fmt(n), fmt(unten), fmt(unten + s)))


@muster(bis=100, schritte=[2, 5, 10], art="plus")
def folge(z, bis, schritte, art):
    s = z.choice(schritte)
    if art == "wechsel":
        t = z.choice([x for x in schritte if x != s])
        a, f = z.randint(1, max(2, bis - 3 * (s + t))), []
        for i in range(5):
            f.append(a)
            a += (s, t)[i % 2]
        return _zahl(z, "Wie geht es weiter?  %s, …" % ", ".join(map(fmt, f)), a, "Es geht immer abwechselnd plus %d und plus %d." % (s, t))
    if art == "mal":
        a, m = z.randint(1, 5), z.choice((2, 3))
        f = [a * m ** i for i in range(4)]
        return _zahl(z, "Wie geht es weiter?  %s, …" % ", ".join(map(fmt, f)), a * m ** 4, "Jede Zahl ist %s so groß wie die davor." % ("doppelt" if m == 2 else "dreimal"))
    ab = z.random() < .4
    start = z.randint(0, max(1, bis - 4 * s))
    f = [start + i * s for i in range(5)]
    if ab:
        f.reverse()
    return _zahl(z, "Wie geht es weiter?  %s, …" % ", ".join(map(fmt, f[:4])), f[4], "Es geht immer %s %d." % ("minus" if ab else "plus", s))


@muster(bis=1000, art="legen")
def stellen(z, bis, art):
    n = z.randint(max(11, bis // 10), bis - 1)
    ziffern = [(name, w, n // w % 10) for name, w in STELLEN if w <= n]
    if art == "ziffer":
        name, w, r = z.choice(ziffern)
        return _zahl(z, "Welche Ziffer steht in %s bei den %sn?" % (fmt(n), name), r,
                     "Von rechts gelesen: " + ", ".join("%d %s" % (d, nm) for nm, _, d in ziffern) + ".")
    if art == "wert":
        name, w, d = z.choice([x for x in ziffern if x[2]])
        k = [d * v for _, v in STELLEN[:max(4, len(ziffern))]] + [d * w + 1]
        if [x[2] for x in ziffern].count(d) > 1:                 # Ziffer steht zweimal da: eindeutig fragen
            return _zahl(z, "Wie viel %s %d %s?" % ("ist" if d == 1 else "sind", d, name), d * w, "Ein %s ist %s, also %d · %s." % (name, fmt(w), d, fmt(w)), "wahl", k)
        return _zahl(z, "Wie viel ist die %d in %s wert?" % (d, fmt(n)), d * w, "Die %d steht bei den %sn." % (d, name), "wahl", k)
    teile = [(name, d) for name, _, d in reversed(ziffern) if d]
    if z.random() < .4:
        z.shuffle(teile)
    return _zahl(z, "Welche Zahl ist das?  " + ", ".join("%d %s" % (d, nm) for nm, d in teile), n,
                 " + ".join(fmt(d * dict(STELLEN)[nm]) for nm, d in reversed(sorted(teile, key=lambda t: dict(STELLEN)[t[0]]))) + " = %s." % fmt(n))


@muster(von=10, bis=1000, auf=[10, 100])
def runden(z, von, bis, auf):
    s = z.choice(auf)
    n = z.randint(von, bis)
    n += 1 if n % s == 0 else 0
    r = (n + s // 2) // s * s
    unten, name = n // s * s, {10: "Zehner", 100: "Hunderter", 1000: "Tausender", 10000: "Zehntausender"}[s]
    ziffer = n % s // (s // 10)
    return _zahl(z, "Runde %s auf %s." % (fmt(n), name), r, "Die Ziffer dahinter ist %d: Bei 0 bis 4 wird abgerundet, bei 5 bis 9 aufgerundet." % ziffer,
                 z.choice(("zahl", "wahl")), [unten, unten + s, unten + 2 * s, unten - s, r + 10 * s])


@muster(einheiten=[["m", "cm", 100]], art="ein", bis=9)
def umrechnen(z, einheiten, art, bis):
    gr, kl, f = z.choice(einheiten)
    n = z.randint(1, bis)
    regel = "1 %s = %s %s" % (gr, fmt(f), kl)
    if art == "zurueck":
        return _zahl(z, "%s %s = ? %s" % (fmt(n * f), kl, gr), n, regel + ".", einheit=gr)
    if art == "gemischt":
        k = z.randint(1, f // 5 - 1) * 5 if f >= 20 else z.randint(1, f - 1)
        return _zahl(z, "%d %s %d %s = ? %s" % (n, gr, k, kl, kl), n * f + k, "%s, also %s %s und noch %d %s." % (regel, fmt(n * f), kl, k, kl), einheit=kl)
    return _zahl(z, "%d %s = ? %s" % (n, gr, kl), n * f, "%s, also %d · %s." % (regel, n, fmt(f)), einheit=kl)


@muster(einheiten=[["m", "cm", 100]])
def groessen(z, einheiten):
    """Größen vom Kleinsten zum Größten ordnen."""
    gr, kl, f = z.choice(einheiten)
    n = z.randint(2, 8)
    werte = {n * f: "%d %s" % (n, gr), (n * f + f // 10 if f >= 10 else n * f + 1): None, (n - 1) * f + f // 2: None, (n + 1) * f: "%d %s" % (n + 1, gr)}
    reihe = [werte[w] or "%s %s" % (fmt(w), kl) for w in sorted(werte)]
    return {"art": "ordnen", "frage": "Ordne: Fang mit dem Kleinsten an.", "reihe": reihe,
            "erklaerung": "Rechne alles in %s um: 1 %s = %s %s." % (kl, gr, fmt(f), kl)}


@muster(bis=100, n=4)
def zahlenordnen(z, bis, n):
    a = z.randint(bis // 10, bis)
    menge = {a}
    ziffern = str(a)
    if len(ziffern) > 1:                                       # Zahlendreher sind die häufigste Falle
        d = int(ziffern[:-2] + ziffern[-1] + ziffern[-2])
        if d >= bis // 10:
            menge.add(d)
    while len(menge) < n:
        menge.add(z.randint(bis // 10, bis))
    return {"art": "ordnen", "frage": "Ordne die Zahlen: Fang mit der kleinsten an.", "reihe": [fmt(x) for x in sorted(menge)],
            "erklaerung": "Vergleiche zuerst die vorderste Stelle, dann die nächste."}


@muster(bis=100, teiler=2)
def koerbe(z, bis, teiler):
    """Zahlen sortieren: gerade/ungerade oder durch ``teiler`` teilbar."""
    ja, nein = [], []
    while len(ja) < 3 or len(nein) < 3:
        n = z.randint(2, bis)
        ziel = nein if n % teiler else ja
        if len(ziel) < 3 and n not in ziel:
            ziel.append(n)
    dinge = [[fmt(n), 0] for n in ja] + [[fmt(n), 1] for n in nein]
    z.shuffle(dinge)
    if teiler == 2:
        return {"art": "sortieren", "frage": "Gerade oder ungerade?", "koerbe": ["gerade", "ungerade"], "dinge": dinge,
                "erklaerung": "Gerade Zahlen enden auf 0, 2, 4, 6 oder 8."}
    return {"art": "sortieren", "frage": "Lässt sich die Zahl ohne Rest durch %d teilen?" % teiler, "koerbe": ["ja, ohne Rest", "nein, mit Rest"],
            "dinge": dinge, "erklaerung": {5: "Zahlen aus der 5er-Reihe enden auf 0 oder 5.", 10: "Zahlen aus der 10er-Reihe enden auf 0."}.get(
                teiler, "Geh in Gedanken die %der-Reihe durch." % teiler)}


@muster(bereiche=[[0, 100, 10]])
def strahl(z, bereiche):
    von, bis, s = z.choice(bereiche)
    r = von + z.randint(1, (bis - von) // s - 1) * s
    return {"art": "strahl", "frage": "Wo ist die %s?" % fmt(r), "von": von, "bis": bis, "schritt": s, "richtig": r,
            "erklaerung": "Von Strich zu Strich sind es %s. Zähle ab %s." % (fmt(s), fmt(von))}


@muster(bis=20)
def zaehlen(z, bis):
    n, t = z.randint(3, bis), z.choice(("🍎", "⭐", "🐟", "🎈", "🌸"))
    return _zahl(z, "Wie viele sind es?", n, "Zähle in Fünfer-Reihen, dann geht es schneller. Es sind %d." % n, bild="zaehlen:%s:%d" % (t, n))


@muster(teile=[2, 4], bis=40)
def bruchteil(z, teile, bis):
    t = z.choice(teile)
    n = z.randint(1, bis // t) * t
    name = {2: "die Hälfte", 3: "ein Drittel", 4: "ein Viertel", 5: "ein Fünftel", 8: "ein Achtel", 10: "ein Zehntel"}[t]
    return _zahl(z, "Wie viel ist %s von %d?" % (name, n), n // t, "Teile durch %d: %d : %d = %d." % (t, n, t, n // t))


@muster(bis=12)
def rechteck(z, bis):
    a, b = z.randint(3, bis), z.randint(2, bis)
    if z.random() < .5:
        return _zahl(z, "Ein Rechteck ist %d cm lang und %d cm breit. Wie groß ist die Fläche?" % (a, b), a * b,
                     "Fläche = Länge mal Breite: %d · %d = %d." % (a, b, a * b), einheit="cm²")
    return _zahl(z, "Ein Rechteck ist %d cm lang und %d cm breit. Wie lang ist der Umfang?" % (a, b), 2 * (a + b),
                 "Umfang = einmal außen herum: %d + %d + %d + %d = %d." % (a, b, a, b, 2 * (a + b)), einheit="cm")


# ---------------------------------------------------------------- Zeit und Geld
def _uhrzeit(m):
    return "%d:%02d" % (m // 60 % 24, m % 60)


def gesprochen(h, m):
    """„halb acht“, „Viertel nach drei“, „zehn vor fünf“."""
    jetzt, gleich = STUNDEN[h % 12], STUNDEN[(h + 1) % 12]
    if m == 0:
        return ("ein" if h % 12 == 1 else jetzt) + " Uhr"
    if m == 30:
        return "halb " + gleich
    if m in (15, 45):
        return "Viertel nach " + jetzt if m == 15 else "Viertel vor " + gleich
    if m in (25, 35):
        return "fünf %s halb %s" % ("vor" if m == 25 else "nach", gleich)
    return "%s %s %s" % ({5: "fünf", 10: "zehn", 20: "zwanzig"}[m if m < 30 else 60 - m], "nach" if m < 30 else "vor", jetzt if m < 30 else gleich)


@muster(raster=30, art="lesen")
def uhr(z, raster, art):
    h, m = z.randint(1, 12), z.randrange(0, 60, raster)
    e = "Der kleine Zeiger zeigt die Stunde, der große die Minuten. Es ist %s, also %d:%02d Uhr." % (gesprochen(h, m), h, m)
    if art == "stellen":
        return {"art": "uhr", "frage": "Stell die Uhr auf %s." % gesprochen(h, m), "richtig": "%d:%02d" % (h, m), "erklaerung": e}
    text = lambda x: "%d:%02d Uhr" % (((x - 60) // 60) % 12 + 1, x % 60)
    r = h * 60 + m
    if art == "wort":
        k = [((x // 60 - 1) % 12 + 1, x % 60) for x in (r + 60, r - 60, r + 30, r + 15, r - 15, r + 5, r - 5) if x % 60 % raster == 0]
        return {"art": "wahl", "frage": "Wie sagt man zu %d:%02d Uhr?" % (h, m), "richtig": gesprochen(h, m), "erklaerung": e,
                "falsch": _falsch(z, gesprochen(h, m), [gesprochen(*x) for x in k])}
    k = [text(x) for x in (r + 60, r - 60, r + 30, r + raster, r - raster)] + [text((m // 5 or 12) * 60 + h % 12 * 5)]
    return {"art": "wahl", "frage": "Wie spät ist es?", "bild": "uhr:%d:%02d" % (h, m), "richtig": text(r), "falsch": _falsch(z, text(r), k), "erklaerung": e}


@muster(bis=45, art="ende")
def zeitspanne(z, bis, art):
    start, d = z.randint(7, 17) * 60 + z.randrange(0, 60, 5), z.randint(2, bis // 5) * 5
    e = "Von %s bis %s sind es %d Minuten." % (_uhrzeit(start), _uhrzeit(start + d), d)
    if start // 60 != (start + d) // 60 and (start + d) % 60 and start % 60:
        voll = 60 - start % 60
        e = "Erst bis zur vollen Stunde: %d Minuten. Dann noch %d Minuten." % (voll, d - voll)
    if art == "dauer":
        was = z.choice(("Der Film", "Die Turnstunde", "Der Ausflug", "Das Spiel"))
        return _zahl(z, "%s beginnt um %s Uhr und endet um %s Uhr. Wie lange dauert das?" % (was, _uhrzeit(start), _uhrzeit(start + d)), d, e, einheit="Minuten")
    return {"art": "wahl", "frage": "Es ist %s Uhr. Wie spät ist es %d Minuten später?" % (_uhrzeit(start), d), "richtig": _uhrzeit(start + d) + " Uhr",
            "falsch": [x + " Uhr" for x in _falsch(z, _uhrzeit(start + d), [_uhrzeit(start + d + x) for x in (60, -60, 10, -10, 5)])], "erklaerung": e}


@muster(art="cent", bis=20)
def geld(z, art, bis):
    if art == "rueck":
        preis, schein = z.randint(2, bis - 1), 0
        schein = z.choice([s for s in (5, 10, 20, 50, 100) if s > preis][:2])
        ding = z.choice(("ein Buch", "ein Spiel", "einen Ball", "eine Mütze"))
        return _zahl(z, "Mia kauft %s für %d €. Sie gibt %d €. Wie viel bekommt sie zurück?" % (ding, preis, schein), schein - preis,
                     "%d − %d = %d." % (schein, preis, schein - preis), einheit="€")
    if art == "summe":
        a, b = z.randint(1, bis // 2) * 10 + 5, z.randint(1, bis // 2) * 10
        return _zahl(z, "Ein Stift kostet %d ct, ein Radiergummi %d ct. Was kostet beides zusammen?" % (a, b), a + b, "%d + %d = %d." % (a, b, a + b), einheit="ct")
    e, c = z.randint(1, 9), z.randint(1, 19) * 5
    return _zahl(z, "%d € und %d ct = ? ct" % (e, c), e * 100 + c, "1 € sind 100 ct, also %d ct und noch %d ct." % (e * 100, c), einheit="ct")


# ---------------------------------------------------------------- Sachaufgaben und Knobeleien
@muster(stufe=2)
def sachen(z, stufe):
    w = z.choice(("Mia", "Tom", "Lena", "Ali", "Jule", "Ben"))
    if stufe == 1:
        a, b = z.randint(3, 10), z.randint(1, 8)
        if z.random() < .5:
            return _zahl(z, "%s hat %d Murmeln und bekommt %d dazu. Wie viele sind es jetzt?" % (w, a, b), a + b, "Dazu heißt plus: %d + %d = %d." % (a, b, a + b))
        a += b
        return _zahl(z, "Auf dem Baum sitzen %d Vögel. %d fliegen weg. Wie viele bleiben?" % (a, b), a - b, "Weg heißt minus: %d − %d = %d." % (a, b, a - b))
    art = z.randrange(4 if stufe == 2 else 5)
    if stufe == 2:
        n, p = z.randint(2, 9), z.choice((2, 3, 4, 5, 10))
        if art == 0:
            return _zahl(z, "%s kauft %d Hefte. Jedes kostet %d €. Wie viel kostet alles?" % (w, n, p), n * p, "%d · %d = %d." % (n, p, n * p), einheit="€")
        if art == 1:
            return _zahl(z, "%d Kinder bilden Gruppen mit je %d Kindern. Wie viele Gruppen gibt es?" % (n * p, p), n, "%d : %d = %d." % (n * p, p, n))
        a, b = z.randint(20, 60), z.randint(11, 39)
        if art == 2:
            return _zahl(z, "In der 2a sammeln die Kinder %d Kastanien, in der 2b %d. Wie viele sind es zusammen?" % (a, b), a + b, "Zusammen heißt plus: %d + %d = %d." % (a, b, a + b))
        return _zahl(z, "%s hat %d Sticker und Ben hat %d. Wie viele Sticker haben sie zusammen?" % (w if w != "Ben" else "Mia", a, b), a + b, "%d + %d = %d." % (a, b, a + b))
    if stufe == 3:
        n, p, t = z.randint(3, 9), z.randint(3, 9), z.randint(5, 30)
        if art == 0:
            return _zahl(z, "%s liest jeden Tag %d Seiten. Das Buch hat %d Seiten. Wie viele Seiten fehlen nach %d Tagen noch?" % (w, n, n * p + t, p), t,
                         "Gelesen: %d · %d = %d. Es fehlen %d − %d = %d." % (p, n, n * p, n * p + t, n * p, t))
        if art == 1:
            return _zahl(z, "Ein Kino hat %d Reihen mit je %d Plätzen. %d Plätze sind besetzt. Wie viele sind frei?" % (n, p, min(t, n * p - 1)), n * p - min(t, n * p - 1),
                         "Alle Plätze: %d · %d = %d. Davon ziehst du die besetzten ab." % (n, p, n * p))
        if art == 2:
            s = 50 if n * p < 50 else 100
            return _zahl(z, "%s kauft %d Karten zu je %d € und zahlt mit %d €. Wie viel Geld kommt zurück?" % (w, n, p, s), s - n * p,
                         "Karten: %d · %d = %d €. Zurück: %d − %d = %d €." % (n, p, n * p, s, n * p, s - n * p), einheit="€")
        if art == 3:
            a, b = z.randint(120, 480), z.randint(110, 460)
            return _zahl(z, "Am Samstag kommen %d Gäste in den Zoo, am Sonntag %d. Wie viele sind es an beiden Tagen?" % (a, b), a + b, "%d + %d = %d." % (a, b, a + b))
        return _zahl(z, "%d Äpfel werden gerecht auf %d Körbe verteilt. Wie viele Äpfel liegen in jedem Korb?" % (n * p, p), n, "%d : %d = %d." % (n * p, p, n))
    n, p = z.randint(12, 48), z.randint(3, 9)
    if art == 0:
        t = z.randint(3, 6)
        return _zahl(z, "Ein Zug fährt %d km in einer Stunde. Wie weit kommt er in %d Stunden?" % (n * 5, t), n * 5 * t, "%d · %d = %d." % (n * 5, t, n * 5 * t), einheit="km")
    if art == 1:
        x = z.randint(20, 90)
        return _zahl(z, "Eine Klasse mit %d Kindern macht einen Ausflug. Die Fahrt kostet je Kind %d €, dazu kommen %d € für die Führung. Was kostet alles?" % (n, p, x), n * p + x,
                     "%d · %d = %d, dazu %d: zusammen %d." % (n, p, n * p, x, n * p + x), einheit="€")
    if art == 2:
        return _zahl(z, "%d Eier werden in Schachteln zu je 6 gepackt. Wie viele Schachteln werden voll?" % (p * 6 + n % 6), p, "%d : 6 = %d%s." % (
            p * 6 + n % 6, p, " Rest %d" % (n % 6) if n % 6 else ""))
    if art == 3:
        a, b = z.randint(12, 60) * 50, z.randint(2, 11) * 50
        return _zahl(z, "Ein Rucksack wiegt gepackt %s g. Die Bücher darin wiegen %s g. Wie schwer ist er ohne Bücher?" % (fmt(a), fmt(b)), a - b, "%s − %s = %s." % (fmt(a), fmt(b), fmt(a - b)), einheit="g") \
            if a > b else _zahl(z, "Wie viel sind %s g und %s g zusammen?" % (fmt(a), fmt(b)), a + b, "%s + %s = %s." % (fmt(a), fmt(b), fmt(a + b)), einheit="g")
    pers, je = z.choice((2, 4)), z.randint(2, 9) * 50
    mal = z.choice((2, 3))
    return _zahl(z, "Für %d Personen braucht man %d g Mehl. Wie viel Mehl braucht man für %d Personen?" % (pers, je * pers // 2, pers * mal), je * pers // 2 * mal,
                 "%d Personen sind %d-mal so viele, also %d-mal so viel Mehl." % (pers * mal, mal, mal), einheit="g")


@muster(bis=20, reihen=3)
def mauer(z, bis, reihen):
    """Zahlenmauer: Zwei Nachbarn ergeben den Stein darüber."""
    unten = [z.randint(1, max(2, bis // 4)) for _ in range(reihen)]
    zeilen = [unten]
    while len(zeilen[-1]) > 1:
        z_ = zeilen[-1]
        zeilen.append([z_[i] + z_[i + 1] for i in range(len(z_) - 1)])
    if z.random() < .5:
        r, bild = zeilen[-1][0], [["?" if n == len(zeilen) - 1 else "" if n else str(x) for x in r_] for n, r_ in enumerate(zeilen)]
        e = "Rechne von unten nach oben: Zwei Nachbarn ergeben den Stein darüber."
    else:
        r = unten[-1]
        bild = [[str(x) for x in r_] for r_ in zeilen]
        bild[0][-1] = "?"
        e = "Rechne von oben nach unten: %d − %d = %d." % (zeilen[1][-1], unten[-2], r)
    return _zahl(z, "Welche Zahl gehört auf den Stein mit dem Fragezeichen?", r, e, bild="mauer:" + "/".join("|".join(r_) for r_ in reversed(bild)))


@muster(stufe=2)
def raetsel(z, stufe):
    x = z.randint(2, 10 if stufe < 4 else 20)
    if stufe == 1:
        a = z.randint(2, 9)
        return _zahl(z, "Ich denke mir eine Zahl. Ich zähle %d dazu und bekomme %d. Wie heißt die Zahl?" % (a, x + a), x, "Rechne rückwärts: %d − %d = %d." % (x + a, a, x))
    m, a = z.randint(2, 5 if stufe == 2 else 9), z.randint(2, 9)
    plus = z.random() < .5 or x * m <= a
    erg = x * m + a if plus else x * m - a
    return _zahl(z, "Ich denke mir eine Zahl. Ich nehme sie mal %d und %s. Es kommt %d heraus. Wie heißt die Zahl?" % (
        m, "zähle %d dazu" % a if plus else "ziehe %d ab" % a, erg), x, "Rechne rückwärts: %d %s %d = %d, dann %d : %d = %d." % (
        erg, "−" if plus else "+", a, x * m, x * m, m, x))


@muster(stufe=2)
def kombi(z, stufe):
    a, b, c = z.randint(2, 5), z.randint(2, 4), z.randint(2, 3)
    if stufe < 4:
        return _zahl(z, "Mia hat %d Hosen und %d T-Shirts. Wie viele verschiedene Outfits kann sie anziehen?" % (a, b), a * b, "Jede Hose passt zu jedem T-Shirt: %d · %d = %d." % (a, b, a * b))
    return _zahl(z, "In der Eisdiele wählst du 1 von %d Waffeln, 1 von %d Sorten und 1 von %d Soßen. Wie viele verschiedene Eis gibt es?" % (a, b, c), a * b * c,
                 "%d · %d · %d = %d." % (a, b, c, a * b * c))


@muster(bis=50, art="lesen")
def roemisch_(z, bis, art):
    n = z.randint(1, bis)
    e = "I = 1, V = 5, X = 10, L = 50, C = 100. Steht ein kleineres Zeichen davor, wird es abgezogen: IV = 4."
    if art == "lesen":
        return _zahl(z, "Welche Zahl ist %s?" % roemisch(n), n, e)
    return {"art": "wahl", "frage": "Wie schreiben die Römer die %d?" % n, "richtig": roemisch(n), "erklaerung": e,
            "falsch": _falsch(z, roemisch(n), [roemisch(x) for x in (n + 1, n + 2, n + 5, n + 10, max(1, n - 1), max(1, n - 5))])}


# ---------------------------------------------------------------- Wörter
@muster(woerter=[], n=4)
def abc(z, woerter, n):
    w = z.sample(woerter, n)
    return {"art": "ordnen", "frage": "Ordne nach dem ABC.", "reihe": sorted(w, key=lambda x: x.lower().translate(str.maketrans("äöü", "aou"))),
            "erklaerung": "Schau auf den ersten Buchstaben. Ist er gleich, zählt der zweite."}


@muster(von=1, bis=12)
def englischzahl(z, von, bis):
    n = z.randint(von, bis)
    k = [englisch(x) for x in (n + 1, n - 1, n + 10, n - 10, n + 2, n % 10 * 10 + n // 10) if von <= x <= bis] + [englisch(von), englisch(bis)]
    if z.random() < .5:
        return {"art": "wahl", "frage": "Wie heißt die %d auf Englisch?" % n, "richtig": englisch(n), "falsch": _falsch(z, englisch(n), k), "erklaerung": "%d = %s." % (n, englisch(n))}
    return _zahl(z, "Welche Zahl ist „%s“?" % englisch(n), n, "%s = %d." % (englisch(n), n))
