"""8.0.207: Sebastian 14.12.: „Die Franzi hüpft Level von dir sind nicht spielbar.“ Die eingebauten Level stammten aus der Zeit
vor den festen Sprungmaßen (8.0.152): Plattformen 3 Blöcke hoch, Plattformen in der Sprungbahn über Lücken, Doppel-Stacheln.
Dieser Test rechnet mit der Spielphysik aus huepfen.js nach (klein, ohne Gegner, volle Sprünge, Luftsteuerung, Schwimmen,
Leiter, Ebenen), ob Ziel und jeder Stern erreichbar sind. Ändern sich SPRUNG/LAUF/SCHWERE im Spiel, hier mitziehen."""
import os
import re
import unittest
from collections import deque

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUELLE = os.path.join(REPO, "web", "js", "spiele", "huepfen.js")


def level_lesen():
    s = open(QUELLE, encoding="utf-8").read()
    teil = s[s.index("const LEVEL = ["):s.index("\nconst T = 40")]
    m = re.search(r"const SCHWERE = ([\d.]+), SPRUNG = ([\d.]+), LAUF = ([\d.]+)", s)
    werte = dict(zip(("SCHWERE", "SPRUNG", "LAUF"), map(float, m.groups())))
    level = []
    for block in teil.split("{ name: ")[1:]:
        name = re.match(r'"([^"]+)"', block).group(1)
        haupt, _, rest = block.partition("ebenen:")
        zeilen = lambda t: re.findall(r'^\s*"([^"]*)",?\s*$', t, re.M)
        eintrag = {"name": name, "karte": zeilen(haupt), "ebenen": None}
        if rest:
            himmel, _, erde = rest.partition("erde:")
            eintrag["ebenen"] = {"himmel": zeilen(himmel.partition("himmel:")[2]), "erde": zeilen(erde)}
        level.append(eintrag)
    return level, werte


T=40; HK=36; G=1.0; SPR=14.5; LAUF=4.0
FEST="#=IJxDEK?!%u"
def lauf(karte, start, vy0=0.0):
    breite=max(len(r) for r in karte)*T; H=len(karte)*T
    k=[r.ljust(breite//T) for r in karte]
    feld=lambda x,y: k[int(y//T)][int(x//T)] if 0<=y<H and 0<=x<breite else " "
    fest=lambda x,y: feld(x,y) in FEST
    sterne=set(); ausgaenge=set()
    def merk(x,y):
        for ox in (2,15,28):
            for oy in (2,18,34):
                c=feld(x+ox,y+oy)
                if c in "*M": sterne.add((int((x+ox)//T),int((y+oy)//T)))
                if c=="Z": ausgaenge.add("Ziel")
                if c=="d" and oy==34: ausgaenge.add("Erdloch")
    def tod(x,y):
        return any(feld(x+ox,y+oy) in "~^" for ox,oy in ((6,HK-2),(24,HK-2),(15,HK-16)))
    nass=lambda x,y: feld(x+15,y+20)=="A"
    leiter=lambda x,y: any(feld(x+ox,y+oy)=="H" for ox in (6,15,24) for oy in (12,HK-2,HK+2))
    def schritt(x,y,vx,vy,klettern=0):
        if klettern and leiter(x,y): vy=klettern*3.5
        elif nass(x,y): vy=min(2.5,vy+0.25); vx*=0.65
        else: vy=min(14,vy+G)
        nx=x+vx; vorn=nx+(28 if vx>0 else 2)
        if vx==0 or (not fest(vorn,y+4) and not fest(vorn,y+HK-2)): x=nx
        x=max(0,min(breite-30,x))
        ny=y+vy; oben=(ny+HK)//T*T; boden=False
        steg=lambda xx: (feld(xx,ny+HK)=="-" or (feld(xx,ny+HK)=="H" and feld(xx,ny+HK-T)!="H" and not klettern)) and y+HK<=oben+1
        if vy>0 and (fest(x+4,ny+HK) or fest(x+26,ny+HK) or steg(x+4) or steg(x+26)): y=oben-HK; vy=0; boden=True
        elif vy<0 and (fest(x+4,ny) or fest(x+26,ny)): vy=0
        else: y=ny
        return x,y,vy,boden
    gesehen=set(); q=deque()
    def neu(x,y,vy=0.0):
        s=(round(x/4)*4,round(y/4)*4,round(vy))
        if s not in gesehen: gesehen.add(s); q.append(s)
    neu(*start,vy0)
    while q:
        x0,y0,v0=q.popleft()
        merk(x0,y0)
        zone=nass(x0,y0) or leiter(x0,y0)
        plaene=[]
        for d in (-1,0,1):
            plaene.append((d,0,0))                     # laufen/fallen
            plaene.append((d,1,0))                     # springen
            if zone: plaene += [(d,2,0),(d,0,-1),(d,0,1),(d,3,0)]   # paddeln, klettern hoch/runter, von der Leiter springen
        for d,art,kl in plaene:
            x,y,vy=float(x0),float(y0),float(v0)
            if art==1: vy=-SPR
            if art==3: vy=-11
            if art==1 and (nass(x0,y0) or v0!=0): continue      # im Wasser paddelt OK nur
            if art==3 and not leiter(x0,y0): continue
            luft=art in (1,3)
            for f in range(1,120):
                if art==2 and nass(x,y) and f%6==1: vy=-5.5
                x,y,vy,b=schritt(x,y,d*LAUF if not kl else 0,vy,kl)
                merk(x,y)
                if tod(x,y): break
                if y+HK<0: ausgaenge.add("oben hinaus"); break
                if y>H+10: ausgaenge.add("unten hinaus"); break
                if not b: luft=True
                if b or ((nass(x,y) or leiter(x,y)) and f%5==0):
                    neu(x,y,0 if b else vy)
                    if b and luft: break
                    if not b: break
                if b and f>=1: break
    alle={(c,r) for r,z in enumerate(k) for c,ch in enumerate(z) if ch in "*M"}
    return sorted(alle-sterne), sorted(ausgaenge)


def start_von(karte):
    for yy, r in enumerate(karte):
        if "S" in r:
            return (r.index("S") * T + 5, yy * T + T - HK)
    return (T, T * 4)


class LevelSpielbar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.level, werte = level_lesen()
        assert werte == {"SCHWERE": G, "SPRUNG": SPR, "LAUF": LAUF}, "Sprungmaße im Spiel geändert - Test anpassen: %r" % werte

    def test_fuenf_level(self):
        self.assertEqual(len(self.level), 12)  # 8.0.228: Eiswelt, Blumenwiese, Burg · 8.1: Strand, Zuckerland, Nachtwald, Vulkan
        for l in self.level:
            self.assertTrue(all(len(r) == len(l["karte"][0]) for r in l["karte"]), l["name"])

    def test_ziel_und_alle_sterne(self):
        for l in self.level:
            with self.subTest(l["name"]):
                fehlt, aus = lauf(l["karte"], start_von(l["karte"]))
                self.assertIn("Ziel", aus)
                self.assertEqual(fehlt, [], "Sterne, die man nicht erreicht")

    def test_ebenen(self):
        l = next(x for x in self.level if x["ebenen"])
        k = l["karte"]
        hx = next(r.index("H") for r in k if "H" in r) * T + 5
        fehlt, aus = lauf(l["ebenen"]["himmel"], (hx, len(l["ebenen"]["himmel"]) * T - 38), -13)
        self.assertEqual(fehlt, [])
        self.assertIn("unten hinaus", aus)                    # zurück auf den Boden
        dx = next(r.index("d") for r in k if "d" in r) * T + 5
        fehlt, aus = lauf(l["ebenen"]["erde"], (dx, -36), 2)
        self.assertEqual(fehlt, [])
        self.assertIn("oben hinaus", aus)                     # Leiter wieder hinauf

    def test_alte_wiese_war_nicht_spielbar(self):
        """Gegenprobe: die alte Wiese (Plattform in der Sprungbahn über der 2. Lücke) erkennt der Test als kaputt."""
        alt = ["                                                                ", "                                                                ",
               "            * *                    * * *                        ", "           =====      *           =======                       ",
               "    *  *             ===                         * *          Z ", "   ======    s   f            s         f    s  =====      s  # ",
               "###################   ##########   ###################   #######", "###################   ##########   ###################   #######"]
        fehlt, aus = lauf(alt, start_von(alt))
        self.assertNotIn("Ziel", aus)


if __name__ == "__main__":
    unittest.main()
