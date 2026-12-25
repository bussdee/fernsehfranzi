"""FernsehFranzi - Vorgabe-Bilder der Spiel-Grafiken (finale Runde, 18.12.2026). Nur am Entwicklungsrechner (Playwright, Pillow).

Für jeden Bild-Platz, den ein Spiel bisher selbst zeichnet (Motive der Farbschrift „FF Spiel“, Canvas), wird das heutige Aussehen
in der empfohlenen Größe gerendert - mit derselben Schrift und denselben Zeichen-Funktionen wie am Fernseher (Chromium).
Ziel: web/bilder/vorgaben/spiele/<spiel>/<datei> (Liste: server/fernsehfranzi/bilder.py, SPIEL_NUR_EIGEN). Die Spiele selbst
laden diese Dateien nie - die Eltern sehen sie als „Vorgabe“ und laden sie als Vorlage zum Übermalen (ZIP).
Aufruf aus dem Projektordner:  .venv/bin/python werkzeuge/spielbilder_vorgaben.py
"""
import base64
import functools
import http.server
import io
import os
import sys
import threading

from PIL import Image
from playwright.sync_api import sync_playwright

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(WURZEL, "server"))
from fernsehfranzi import bilder  # noqa: E402

WEB = os.path.join(WURZEL, "web")
ZIEL = os.path.join(WEB, "bilder", "vorgaben")

# Emoji je Platz (ohne Ordner und Endung) - genau die Zeichen, die das Spiel heute zeigt
EMOJI = {
    "fuettern": {"karotte": "🥕", "birne": "🍐", "brokkoli": "🥦", "trauben": "🍇", "erdbeere": "🍓", "lolli": "🍭", "socke": "🧦",
                 "schuh": "👟", "stein": "🪨", "goldstern": "🌟", "herz": "💖", "funkeln": "✨", "treffer": "💥"},
    "keks": {"puster": "💨", "spritze": "💧", "sternwerfer": "⭐", "ameise": "🐜", "kaefer": "🐞", "huepfer": "🦗", "schnecke": "🐌",
             "waschbaer": "🦝", "keksdose": "🍪", "wolke": "💨"},
    "garten": {"saat": "🌰", "keimling": "🌱", "jungpflanze": "🌿", "salat": "🥬", "karotte": "🥕", "erdbeere": "🍓", "tomate": "🍅",
               "sonnenblume": "🌻", "kuerbis": "🎃", "laden": "🛒", "unkraut": "🌾", "schnecke": "🐌", "funkeln": "✨", "igel": "🦔",
               "vogelhaus": "🐦", "frosch": "🐸", "apfelbaum": "🌳", "brunnen": "⛲", "regenbogen": "🌈"},
    "vier": {"stein-du": "🟡", "stein-tv": "🔴"},
    "memory": {"motiv-hund": "🐶", "motiv-katze": "🐱", "motiv-fuchs": "🦊", "motiv-panda": "🐼", "motiv-frosch": "🐸", "motiv-loewe": "🦁",
               "motiv-affe": "🐵", "motiv-pinguin": "🐧", "motiv-einhorn": "🦄", "motiv-schildkroete": "🐢", "motiv-krake": "🐙",
               "motiv-schmetterling": "🦋", "motiv-erdbeere": "🍓", "motiv-banane": "🍌", "motiv-rakete": "🚀", "motiv-ball": "⚽"},
}

SEITE = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body { font-family: "FF Spiel"; }</style><link rel="stylesheet" href="/css/spielgrafik.css"></head><body>🍎</body></html>"""

ZEICHNEN = """async ([ordner, name, b, h, zeichen]) => {
  await document.fonts.load('64px "FF Spiel"', zeichen || "🍎");
  const c = document.createElement("canvas"); c.width = b; c.height = h;
  const g = c.getContext("2d");
  const emoji = (z) => { const gr = Math.min(b, h) * 0.8; g.font = `${gr}px "FF Spiel"`; g.textAlign = "center"; g.textBaseline = "middle";
                         g.fillStyle = "#000"; g.fillText(z, b / 2, h / 2 + gr * 0.04); };
  if (zeichen) emoji(zeichen);
  else if (ordner === "keks" && name.startsWith("wurf-")) {
    const { HELFER } = await import("/js/spiele/keks.js");
    g.fillStyle = HELFER[{ "wurf-puster": "puster", "wurf-wasser": "spritze", "wurf-stern": "stern" }[name]].farbe;
    g.beginPath(); g.arc(b / 2, h / 2, b * 0.42, 0, Math.PI * 2); g.fill();
  } else if (ordner === "keks") {                                /* boden-/weg-<karte>: Farbe der Karte */
    const { KARTEN } = await import("/js/spiele/keks.js");
    const [teil, karte] = [name.split("-")[0], name.split("-").slice(1).join("-")];
    const k = KARTEN[{ wiese: 0, kueche: 1, nacht: 2 }[karte]];
    g.fillStyle = teil === "boden" ? k.boden : k.weg; g.fillRect(0, 0, b, h);
  } else if (ordner === "fuettern" && name === "apfel") {
    const bild = new Image(); bild.src = "/bilder/dinge/deko-apfel.png"; await bild.decode();
    const r = bild.naturalWidth / bild.naturalHeight, w = r >= 1 ? b : b * r, hh = r >= 1 ? b / r : b;
    g.drawImage(bild, (b - w) / 2, (h - hh) / 2, w, hh);
  } else if (ordner === "labyrinth") {                           /* die mitgelieferte Tür (werkzeuge/spielgrafik/bilder.txt) */
    const bild = new Image(); bild.src = `/bilder/spiele/labyrinth/${name === "tuer" ? "holztuer" : "raetseltuer"}.jpg`; await bild.decode();
    g.drawImage(bild, 0, 0, b, h);
  } else throw new Error("Keine Zeichnung für " + ordner + "/" + name);
  return c.toDataURL("image/png");
}"""


class Leise(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Leise, directory=WEB))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    basis = "http://127.0.0.1:%d" % server.server_address[1]
    fertig = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        seite = browser.new_page()
        seite.goto(basis + "/bilder/")
        seite.set_content(SEITE)
        for platz in sorted(bilder.SPIEL_NUR_EIGEN):
            _, ordner, datei = platz.split("/")
            name, endung = datei.rsplit(".", 1)
            b, h = bilder.EMPFOHLEN[platz]
            daten = seite.evaluate(ZEICHNEN, [ordner, name, b, h, EMOJI.get(ordner, {}).get(name)])
            bild = Image.open(io.BytesIO(base64.b64decode(daten.split(",", 1)[1])))
            ziel = os.path.join(ZIEL, platz)
            os.makedirs(os.path.dirname(ziel), exist_ok=True)
            if endung == "jpg":
                bild.convert("RGB").save(ziel, quality=88, optimize=True)
            else:
                bild.save(ziel, optimize=True)
            fertig += 1
        browser.close()
    server.shutdown()
    print("%d Vorgaben -> %s" % (fertig, os.path.relpath(ZIEL, WURZEL)))


if __name__ == "__main__":
    main()
