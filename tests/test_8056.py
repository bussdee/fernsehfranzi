"""8.0.56: Labyrinth-Abenteuer Stufe 1–5 - Stockwerke lösbar, Zufalls-Abenteuer immer lösbar, Tipp, Truhen/Tipp am Server."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "server"))
sys.path.insert(0, os.path.join(REPO, "tests"))

from fernsehfranzi import meintag  # noqa: E402
from test_v3_server import Uhr, neuer_hub  # noqa: E402

PRUEFUNG = r"""
import { STOCKWERKE, stockwerk, loesbar, zufallsAbenteuer, tippZiel } from './labyrinth-abenteuer.js';
function baue(n) { const k = Array.from({ length: n }, () => Array(n).fill(1)); const st = [[1, 1]]; k[1][1] = 0;
  while (st.length) { const [x, y] = st[st.length - 1]; const fr = [[2,0],[-2,0],[0,2],[0,-2]].filter(([dx,dy]) => { const nx=x+dx, ny=y+dy; return nx>0&&ny>0&&nx<n-1&&ny<n-1&&k[ny][nx]===1; });
    if (!fr.length) { st.pop(); continue; } const [dx,dy] = fr[Math.floor(Math.random()*fr.length)]; k[y+dy/2][x+dx/2]=0; k[y+dy][x+dx]=0; st.push([x+dx,y+dy]); } return k; }
function weitestes(k) { let b=[1,1],bw=0; const q=[[1,1,0]], s=new Set(["1,1"]); while(q.length){const [x,y,w]=q.shift(); if(w>bw){bw=w;b=[x,y];} for(const [dx,dy] of [[1,0],[0,1],[-1,0],[0,-1]]){const nx=x+dx,ny=y+dy; if(k[ny][nx]===0&&!s.has(nx+","+ny)){s.add(nx+","+ny);q.push([nx,ny,w+1]);}}} return b; }
const fehler = [];
STOCKWERKE.forEach((s, i) => { const w = stockwerk(i);
  if (new Set(s.karte.map((z) => z.length)).size !== 1) fehler.push('Breite ' + i);
  if (!loesbar(w)) fehler.push('nicht lösbar: ' + s.titel);
  if (!tippZiel(w.k, w.start, w.gegenstaende, w.schatz)) fehler.push('kein Tipp ' + i); });
let ok = 0, tueren = 0;
for (let i = 0; i < 300; i++) { const k = baue([11, 15, 21][i % 3]); const w = zufallsAbenteuer(k, weitestes(k));
  if (loesbar({ k, ...w })) ok++; if (k.flat().filter((f) => f >= 2).length >= 3) tueren++; }
if (ok !== 300) fehler.push('Zufall lösbar ' + ok);
if (tueren < 280) fehler.push('zu wenig Türen ' + tueren);
console.log(fehler.length ? fehler.join('; ') : 'ok');
"""


class Abenteuer(unittest.TestCase):
    def test_loesbar(self):
        r = subprocess.run(["node", "--input-type=module", "-e", PRUEFUNG], cwd=os.path.join(REPO, "web", "js", "spiele"),
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.stdout.strip(), "ok", r.stderr)


class Server(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="ff-8056-")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.hub = neuer_hub(self.ordner, Uhr(datetime(2026, 12, 1, 15, 0)))

    def sterne(self):
        return meintag.zustand_fuer(self.hub.meintag_zustand, self.hub.uhr().date())["sterne"]

    def test_truhen_hoechstens_drei(self):
        self.assertEqual([self.hub.labyrinth_truhe()["noch"] for _ in range(4)], [2, 1, 0, 0])
        self.assertEqual(self.sterne(), 0, "8.0.242: Truhen bringen keine Sterne")

    def test_tipp_kostenlos(self):
        """8.0.242: Ein Tipp kostet keinen Stern mehr (Sterne nur für Belohnungen außerhalb der Spiele)."""
        with self.assertRaisesRegex(ValueError, "nicht dabei"):
            self.hub.labyrinth_tipp()
        self.hub.einstellungen["franzi"] = {"aktiv": True}
        self.assertEqual(self.hub.labyrinth_tipp()["sterne"], 0)
        self.assertEqual(self.sterne(), 0)


if __name__ == "__main__":
    unittest.main()
