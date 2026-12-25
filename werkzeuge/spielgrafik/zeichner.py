"""Zeichner für die Spielgrafik: macht aus kurzen Zeichenbefehlen (motive*.txt) SVG im gemeinsamen Stil.

Stil (wie Franzis Möbel): warme dunkle Kontur, Farbverlauf, Licht von links oben, Schattenkante rechts unten, Glanzlicht.
Fläche 200 × 200. Eine Zeile = ein Befehl:
  P farbe pfad          Fläche mit Kontur und Licht        F farbe pfad        Fläche ohne Kontur
  C farbe x y r         Kreis mit Kontur und Licht         c farbe x y r       Kreis ohne Kontur
  E farbe x y rx ry [w] Ellipse mit Kontur und Licht       e farbe x y rx ry [w]  ohne Kontur
  R farbe x y b h r     Rechteck (Ecken r) mit Kontur      r farbe x y b h r   ohne Kontur
  L farbe breite pfad   Linie mit Kontur                   S farbe breite pfad Linie ohne Kontur
  G pfad                Glanzlicht (Strich)                g x y rx ry [w]     Glanzfleck
  A x y abstand r       Augenpaar (Mitte x, y)             M x y breite        lächelnder Mund      W x y abstand r  Wangen
  U name x y groesse [w] anderes Motiv einsetzen (Mitte); negative Größe = gespiegelt
Für Szenen zusätzlich:
  V oben unten [y0 y1]  Himmel (Verlauf über die ganze Breite)   K farbe pfad      Fläche mit Verlauf ohne Kontur (Hügel)
  w farbe x y rx ry     weiches Leuchten
  s x y rx ry [deck]    weicher Schatten                 N farbe zahl saat x y b h r   Streu aus kleinen Tupfen
  B datei x y b h       fertiges PNG aus dem Projekt einsetzen (für Franzi)
|vor dem Befehl: dasselbe noch einmal, an der Mitte (x = 100) gespiegelt. farbe: #rrggbb, dazu /0.5 für Deckkraft.
"""
import colorsys
import random

KONTUR = "#4a1808"
DICK = 7


def _rgb(f):
    return tuple(int(f[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _hex(rgb):
    return "#" + "".join("%02x" % round(max(0, min(1, x)) * 255) for x in rgb)


def heller(f, a):
    return _hex(tuple(x + (y - x) * a for x, y in zip(_rgb(f), (1, .97, .85))))


def dunkler(f, a):
    h, l, s = colorsys.rgb_to_hls(*_rgb(f))
    r = colorsys.hls_to_rgb(h, l * (1 - a), min(1, s * 1.05))
    return _hex(tuple(x + (y - x) * a * .35 for x, y in zip(r, (.35, .1, .12))))


FILTER = ('<filter id="licht" x="-.05" y="-.05" width="1.1" height="1.1" color-interpolation-filters="sRGB">'
          '<feOffset in="SourceAlpha" dx="-8" dy="-10" result="a"/><feGaussianBlur in="a" stdDeviation="5" result="a"/>'
          '<feComposite in="SourceAlpha" in2="a" operator="out" result="s"/><feFlood flood-color="#4a0f1c" flood-opacity=".34"/>'
          '<feComposite in2="s" operator="in" result="s"/>'
          '<feOffset in="SourceAlpha" dx="5" dy="7" result="b"/><feGaussianBlur in="b" stdDeviation="2.5" result="b"/>'
          '<feComposite in="SourceAlpha" in2="b" operator="out" result="h"/><feFlood flood-color="#fff6d8" flood-opacity=".62"/>'
          '<feComposite in2="h" operator="in" result="h"/>'
          '<feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="s"/><feMergeNode in="h"/></feMerge></filter>'
          '<filter id="weich" x="-.4" y="-.4" width="1.8" height="1.8"><feGaussianBlur stdDeviation="5"/></filter>'
          '<filter id="glut" x="-1" y="-1" width="3" height="3"><feGaussianBlur stdDeviation="34"/></filter>')


def lies(*pfade):
    """{name: (zeichen, [befehle])} - Kopfzeile „= zeichen name“."""
    aus, jetzt = {}, None
    for pfad in pfade:
        with open(pfad, encoding="utf-8") as f:
            for zeile in f:
                zeile = zeile.strip()
                if not zeile or zeile.startswith("//"):
                    continue
                if zeile.startswith("= "):
                    _, zeichen, name = zeile.split()
                    if zeichen.startswith("U+"):           # Motiv ohne Emoji: Platz im privaten Bereich (U+E0…)
                        zeichen = chr(int(zeichen[2:], 16))
                    if name in aus:
                        raise ValueError("Motiv doppelt: " + name)
                    jetzt = aus.setdefault(name, (zeichen, []))[1]
                else:
                    jetzt.append(zeile)
    return aus


class Zeichner:
    def __init__(self, motive):
        self.motive, self.farben, self.mehr = motive, {}, {}

    def _f(self, farbe):
        """fill/stroke-Wert mit Verlauf; „#rrggbb/0.5“ bringt Deckkraft mit."""
        f, _, a = farbe.partition("/")
        nr = self.farben.setdefault(f, "v" + f[1:])
        return "url(#%s)" % nr, a or "1"

    def defs(self):
        g = "".join('<radialGradient id="%s" cx=".34" cy=".24" r=".95"><stop offset="0" stop-color="%s"/><stop offset=".45" stop-color="%s"/>'
                    '<stop offset="1" stop-color="%s"/></radialGradient>' % (n, heller(f, .34), f, dunkler(f, .3)) for f, n in self.farben.items())
        return "<defs>%s%s%s</defs>" % (g, "".join(self.mehr.values()), FILTER)

    def _form(self, knoten, farbe, kontur, d=DICK):
        if not kontur:
            f, _, a = farbe.partition("/")
            return knoten % ('fill="%s" opacity="%s"' % (f, a or "1"))
        v, a = self._f(farbe)
        return (knoten % ('fill="%s" opacity="%s" filter="url(#licht)"' % (v, a)) +
                knoten % ('fill="none" stroke="%s" stroke-width="%s" stroke-linejoin="round" stroke-linecap="round"' % (KONTUR, d)))

    def befehl(self, z, tiefe=0):
        if z[0] == "|":
            b = self.befehl(z[1:].strip(), tiefe)
            return b + '<g transform="translate(200 0) scale(-1 1)">%s</g>' % b
        art, rest = z[0], z[1:].strip()
        t = rest.split()
        if art == "B":                                     # fertiges Bild (nur Franzi selbst)
            import base64
            import os
            wurzel = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            with open(os.path.join(wurzel, t[0]), "rb") as f:
                return '<image href="data:image/png;base64,%s" x="%s" y="%s" width="%s" height="%s"/>' % (base64.b64encode(f.read()).decode(), *t[1:5])
        if art in "PF":
            farbe, d = rest.split(None, 1)
            return self._form('<path d="%s"%s %%s/>' % (d, ' fill-rule="evenodd"' if d.count("M") > 1 and art == "P" else ""), farbe, art == "P")
        if art in "Cc":
            return self._form('<circle cx="%s" cy="%s" r="%s" %%s/>' % tuple(t[1:4]), t[0], art == "C")
        if art in "Ee":
            dreh = ' transform="rotate(%s %s %s)"' % (t[5], t[1], t[2]) if len(t) > 5 else ""
            return self._form('<ellipse cx="%s" cy="%s" rx="%s" ry="%s"%s %%s/>' % (*t[1:5], dreh), t[0], art == "E")
        if art in "Rr":
            return self._form('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" %%s/>' % tuple(t[1:6]), t[0], art == "R")
        if art in "LS":
            farbe, b, d = rest.split(None, 2)
            f, _, a = farbe.partition("/")
            s = '<path d="%s" fill="none" stroke="%%s" stroke-width="%%s" stroke-linecap="round" stroke-linejoin="round" opacity="%s"/>' % (d, a or "1")
            b = float(b)
            if art == "S":
                return s % (f, b)
            return (s % (KONTUR, b + 2 * DICK - 1) + s % (dunkler(f, .22), b) +
                    '<g transform="translate(%s %s)">%s</g>' % (-b * .1, -b * .14, s % (f, b * .68)) +
                    '<g transform="translate(%s %s)">%s</g>' % (-b * .2, -b * .24, s % (heller(f, .45) + "", b * .2)))
        if art == "G":
            return '<path d="%s" fill="none" stroke="#fffbe8" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" opacity=".85"/>' % rest
        if art == "g":
            dreh = ' transform="rotate(%s %s %s)"' % (t[4], t[0], t[1]) if len(t) > 4 else ""
            return '<ellipse cx="%s" cy="%s" rx="%s" ry="%s"%s fill="#fffbe8" opacity=".85"/>' % (*t[:4], dreh)
        if art == "A":
            x, y, ab, r = map(float, t[:4])
            return "".join('<ellipse cx="{0}" cy="{1}" rx="{2}" ry="{3}" fill="#3a1410"/><circle cx="{4}" cy="{5}" r="{6}" fill="#fff"/><circle cx="{7}" cy="{8}" r="{9}" fill="#fff" opacity=".7"/>'
                           .format(cx, y, r * .88, r * 1.1, cx - r * .28, y - r * .38, r * .36, cx + r * .3, y + r * .42, r * .17) for cx in (x - ab, x + ab))
        if art == "M":
            x, y, b = map(float, t[:3])
            return '<path d="M%s %sQ%s %s %s %s" fill="none" stroke="%s" stroke-width="5.5" stroke-linecap="round"/>' % (x - b, y, x, y + b * 1.1, x + b, y, KONTUR)
        if art == "W":
            x, y, ab, r = map(float, t[:4])
            return "".join('<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="#ff6f6f" opacity=".5"/>' % (cx, y, r, r * .7) for cx in (x - ab, x + ab))
        if art == "V":
            y0, y1 = (t[2], t[3]) if len(t) > 3 else (0, 1080)
            n = "h%s%s%s" % (t[0][1:], t[1][1:], y1)
            self.mehr[n] = ('<linearGradient id="%s" gradientUnits="userSpaceOnUse" x1="0" y1="%s" x2="0" y2="%s"><stop offset="0" stop-color="%s"/>'
                            '<stop offset="1" stop-color="%s"/></linearGradient>' % (n, y0, y1, t[0], t[1]))
            return '<rect x="0" y="%s" width="1920" height="%s" fill="url(#%s)"/>' % (y0, float(y1) - float(y0), n)
        if art == "K":
            farbe, d = rest.split(None, 1)
            v, a = self._f(farbe)
            return '<path d="%s" fill="%s" opacity="%s"/>' % (d, v, a)
        if art == "s":
            return '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="#2a0c04" opacity="%s" filter="url(#weich)"/>' % (*t[:4], t[4] if len(t) > 4 else ".32")
        if art == "w":
            f, _, a = t[0].partition("/")
            return '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="%s" opacity="%s" filter="url(#glut)"/>' % (*t[1:5], f, a or "1")
        if art == "N":
            zufall = random.Random(int(t[2]))
            x, y, b, h, r = map(float, t[3:8])
            f, _, a = t[0].partition("/")
            return '<g fill="%s" opacity="%s">%s</g>' % (f, a or "1", "".join(
                '<ellipse cx="%.0f" cy="%.0f" rx="%.1f" ry="%.1f"/>' % (x + zufall.random() * b, y + zufall.random() * h, r * (.6 + zufall.random() * .8), r * (.4 + zufall.random() * .5))
                for _ in range(int(t[1]))))
        if art == "U":
            if tiefe > 3:
                raise ValueError("Motive setzen sich im Kreis ein: " + z)
            x, y, gr = map(float, t[1:4])
            dreh = " rotate(%s)" % t[4] if len(t) > 4 else ""
            return '<g transform="translate(%s %s)%s scale(%.4f %.4f) translate(-100 -100)">%s</g>' % (x, y, dreh, gr / 200, abs(gr) / 200, self.motiv(t[0], tiefe + 1))
        raise ValueError("Unbekannter Befehl: " + z)

    def motiv(self, name, tiefe=0):
        try:
            return "".join(self.befehl(z, tiefe) for z in self.motive[name][1])
        except (ValueError, TypeError, IndexError) as e:
            raise ValueError("Motiv %s: %s" % (name, e))

    def svg(self, inhalt, b, h=None, sicht="0 0 200 200"):
        return '<svg xmlns="http://www.w3.org/2000/svg" width="%s" height="%s" viewBox="%s" style="display:block;overflow:hidden">%s%s</svg>' % (
            b, h or b, sicht, self.defs(), inhalt)
