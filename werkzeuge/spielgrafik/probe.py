"""Übersicht der Motive als ein Bild (zum Ansehen beim Zeichnen): probe.py ziel.png [name,name…] [kante]"""
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright  # noqa: E402

from zeichner import Zeichner, lies  # noqa: E402

if __name__ == "__main__":
    hier = os.path.dirname(os.path.abspath(__file__))
    motive = lies(*sorted(glob.glob(hier + "/motive*.txt")))
    namen = sys.argv[2].split(",") if len(sys.argv) > 2 and sys.argv[2] else list(motive)
    k = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    if len(namen) == 1 and namen[0] not in motive:          # ganze Datei: „tiere“
        namen = list(lies(hier + "/motive-%s.txt" % namen[0]))
    html = ""
    for n in namen:
        z = Zeichner(motive)
        bild = z.motiv(n)
        html += "<div>%s<small>%s</small></div>" % (z.svg(bild, k).replace('id="', 'id="%s-' % n).replace("url(#", "url(#%s-" % n), n)
    with sync_playwright() as p:
        b = p.chromium.launch()
        s = b.new_page(viewport={"width": (k + 14) * 10 + 10, "height": 400})
        s.set_content("<style>body{margin:5px;background:linear-gradient(#cfe3d2,#5b6b8c);display:flex;flex-wrap:wrap;font:11px sans-serif}div{padding:7px;text-align:center}</style>" + html)
        s.screenshot(path=sys.argv[1], full_page=True)
        b.close()
