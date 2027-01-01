"""FernsehFranzi 8.0.286 - Sprachsteuerung: kurze Befehle und Ja/Nein, ganz auf dem Gerät erkannt (Vosk, ohne Netz).

Ablauf: Das Kind drückt die Sprechtaste (Controller BACK allein, Tastatur F8, auf der Startseite auch die 🎤-Kachel). Der
Fernseher nimmt höchstens HOEREN_MAX_S Sekunden auf (16 kHz, mono, 16 bit; endet früher bei Stille) und schickt die
Aufnahme an POST /api/hoeren. Der Server erkennt NUR Sätze aus einer festen Liste (Befehle, Kachelnamen, Ja/Nein) -
das macht die Erkennung auf dem Pi 3 schnell und sicher. Er gibt dem Fernseher gleich die passende Aktion zurück.
Nichts wird gespeichert, nichts geht ins Netz; ohne Tastendruck hört niemand zu.

Die Erkennung läuft in einem eigenen Prozess (``hoeren_dienst.py``) mit eigener Python-Umgebung, damit der Server
schlank bleibt und ein Absturz dort nichts mitreißt. Er startet beim ersten Bedarf und beendet sich nach LEERLAUF_S.

Einrichten (einmal, auf dem Pi, macht Sebastian selbst): ``install/sprache_einrichten.sh`` legt an
    <daten>/sprache/venv/          Python-Umgebung mit vosk
    <daten>/sprache/modell/        deutsches Modell (vosk-model-small-de-…, entpackt; enthält am/ und conf/)
Fehlt das, ist die Sprachsteuerung einfach nicht da (Elternbereich sagt, was fehlt).
"""
import json
import logging
import os
import re
import select
import subprocess
import threading
import time
import unicodedata

log = logging.getLogger("fernsehfranzi.hoeren")

ORDNER = "sprache"
RATE = 16000
HOEREN_MAX_S = 6
PCM_MAX = RATE * 2 * HOEREN_MAX_S + 4096
LEERLAUF_S = 600                     # so lange bleibt das Modell nach dem letzten Befehl geladen (Speicher sparen)
START_S = 60                         # Modell laden (Pi 3: einige Sekunden; erster Start nach dem Booten länger)
ERKENNEN_S = 20
SAETZE_MAX = 500

# ------------------------------------------------------------------ Wortschatz
# (Sätze, Aktion). Taste = wie die Fernbedienung; besondere Aktionen versteht start.js.
BEFEHLE = (
    (("hoch", "nach oben", "oben"), {"aktion": "taste", "taste": "ArrowUp"}),
    (("runter", "nach unten", "unten"), {"aktion": "taste", "taste": "ArrowDown"}),
    (("links", "nach links"), {"aktion": "taste", "taste": "ArrowLeft"}),
    (("rechts", "nach rechts"), {"aktion": "taste", "taste": "ArrowRight"}),
    (("okay", "ok", "los", "öffnen", "auswählen", "drücken", "start", "spielen"), {"aktion": "taste", "taste": "Enter"}),
    (("fertig", "erledigt", "geschafft", "hab ich", "ich bin fertig"), {"aktion": "taste", "taste": "Enter"}),   # 8.0.295: Mein Tag abhaken
    (("zurück", "stopp", "stop", "raus", "schließen", "beenden"), {"aktion": "taste", "taste": "Escape"}),
    (("pause", "anhalten", "weiter", "weitermachen"), {"aktion": "taste", "taste": "p"}),
    (("nächstes lied", "nächster song", "nächstes"), {"aktion": "taste", "taste": "MediaTrackNext"}),        # 8.0.294: Musik
    (("lied davor", "voriges lied", "noch mal das lied", "zurückspulen"), {"aktion": "taste", "taste": "MediaTrackPrevious"}),
    (("vorspulen", "spule vor"), {"aktion": "taste", "taste": "MediaFastForward"}),
    (("startseite", "nach hause", "zur startseite", "home"), {"aktion": "startseite"}),
    (("blättern", "weiter unten", "viel weiter"), {"aktion": "taste", "taste": "PageDown"}),
    (("lauter", "mach lauter"), {"aktion": "lautstaerke", "richtung": "lauter"}),
    (("leiser", "mach leiser"), {"aktion": "lautstaerke", "richtung": "leiser"}),
    (("wie spät ist es", "uhrzeit", "wie viel uhr ist es"), {"aktion": "uhrzeit"}),
    (("wie viel zeit habe ich noch", "restzeit", "wie lange darf ich noch"), {"aktion": "restzeit"}),
    (("hilfe", "was kann ich sagen", "was kann ich alles sagen"), {"aktion": "hilfe"}),
    (("hallo", "hallo franzi", "hi franzi", "guten morgen", "guten abend"), {"aktion": "hallo"}),
)
JA = ("ja", "jawohl", "klar", "genau", "okay", "ja klar", "na klar", "jo", "jep", "ja bitte", "gerne", "ja gerne", "stimmt")
NEIN = ("nein", "nee", "nö", "ne", "nein danke", "auf keinen fall", "noch nicht", "nicht", "stimmt nicht")
WEISS_NICHT = ("weiß nicht", "ich weiß nicht", "keine ahnung", "vielleicht")
OEFFNEN = ("öffne", "starte", "spiel", "zeig", "zeig mir", "ich will")       # „öffne Musik“, „ich will Bass“

HILFE = ("Sag zum Beispiel: „Musik“, „Musik Studio“, „singen“, „öffne Malen“, „hoch“, „runter“, „okay“, „zurück“, „Startseite“, „lauter“, "
         "„spiel“ und deine Lieblingsband, „nächstes Lied“, „was läuft“, „wie wird das Wetter“, „was steht heute an“, „wie viele Diamanten habe ich“, „Timer zehn Minuten“, „wie spät ist es“ oder „wie viel Zeit habe ich noch“.")


def normal(text):
    """Kleinschreibung, nur Buchstaben/Ziffern/Leerzeichen; „Bass-Abenteuer 🎸“ -> „bass abenteuer“. Umlaute bleiben."""
    t = unicodedata.normalize("NFC", str(text or "")).lower()
    t = re.sub(r"[^0-9a-zäöüß]+", " ", t)
    return " ".join(t.split())


# 8.0.303: Ersatzwörter für Namen, die das kleine deutsche Modell nicht kennt (am Pi mit vosk_model_find_word geprüft:
# unbekannt sind klassenkiste, sticker, gcompris, lmms, kinderwelten, franzis). Echte Kachelnamen gehen immer vor.
ERSATZ = {
    "bass abenteuer": ("bass", "bass üben", "bass spielen"),            # 9.0.6
    "lernort": ("lernen", "üben"),
    "nachrichten": ("post", "neue nachrichten"),
    "videothek": ("filme", "film gucken"),
    "klassenkiste": ("klasse", "schule"),
    "mein konto": ("konto", "aufkleber", "gutschein", "diamanten"),   # 8.1: Sticker und Gutschein wohnen in „Mein Konto“
    "gcompris": ("lernspiele",),
    "lmms": ("musik studio", "studio"),
    "kinderwelten": ("kinder welten",),
    "geschichten rätsel": ("geschichten", "rätsel"),
    "3d labyrinth": ("labyrinth", "irrgarten"),
    # 9.2.1: Diese Namen kennt das Modell nicht (inselreise, tierrettung, modeatelier, zauberstift); die Ersatzwörter kennt es.
    "der zauberstift": ("zauber stift", "zaubern"),
    "franzis inselreise": ("insel reise", "insel", "schatzinsel", "segeln"),
    "franzis tierrettung": ("tier rettung", "tiere", "tierarzt"),
    "franzis modeatelier": ("mode atelier", "atelier", "mode", "schneiderei"),
    "meine schatzkiste": ("schatzkiste", "schatz kiste", "schatz", "päckchen", "zeitkapsel", "zeit kapsel", "jahrbuch"),            # 9.3
    "fit mit franzi": ("fit", "sport", "turnen", "training"),
    "shop": ("laden", "einkaufen"),
    "heute für dich": ("aufgaben", "meine aufgaben"),                    # 10.0
    "gute nacht": ("hörbuch", "hörbücher", "hörspiel"),
    "fotoalbum": ("fotos",),
    "games": ("retro", "retro spiele"),
}


def _sprechnamen(n):
    """Weitere Arten, einen Kachelnamen zu sagen: Ersatzwörter und „franzis garten“ -> „franzi garten“, „garten“."""
    aus = list(ERSATZ.get(n, ()))
    if n.startswith("franzis "):
        rest = n[len("franzis "):]
        aus += ["franzi " + rest, rest]
    return aus


def _kachel_namen(kacheln):
    """{gesprochener Name: Kachel-ID} - nur Kacheln mit sprechbarem Namen (mindestens zwei Buchstaben)."""
    aus, ersatz = {}, []
    for k in kacheln or []:
        if not isinstance(k, dict) or not k.get("id"):
            continue
        for name in (k.get("name"), k.get("sprachname"), *(k.get("sprachnamen") or ())):   # 8.1: Musikstudio und seine Teile
            n = normal(name)
            n = re.sub(r"\b\d+\b", "", n).strip() if n and not n.isdigit() else n
            n = " ".join((n or "").split())
            if n and len(n) >= 2 and n not in aus:
                aus[n] = k["id"]
                ersatz += [(e, k["id"]) for e in _sprechnamen(n)]
    for e, kid in ersatz:                                 # erst nach allen echten Namen: „Garten“ als Kachel ginge vor
        aus.setdefault(e, kid)
    return aus


def grammatik(art, kacheln=(), extra=()):
    """Alle Sätze, die bei dieser Frage-Art erkannt werden dürfen. extra (9.0.6): Fragen und Musik-Namen."""
    if art == "janein":
        return sorted(set(JA + NEIN + WEISS_NICHT))
    namen = list(_kachel_namen(kacheln))
    haupt = {" ".join(re.sub(r"\b\d+\b", "", normal(k.get("name"))).split()) for k in kacheln or [] if isinstance(k, dict)}
    # 8.1: Wird die Liste zu lang, fallen zuerst „öffne …“ mit Ersatz- und Zusatznamen weg - nie Befehle, Namen oder „öffne <Kachel>“
    folge = [s for worte, _ in BEFEHLE for s in worte] + namen
    folge += ["%s %s" % (o, n) for n in namen if n in haupt for o in OEFFNEN]
    folge += list(extra)
    folge += ["%s %s" % (o, n) for n in namen if n not in haupt for o in OEFFNEN]
    return sorted(list(dict.fromkeys(folge))[:SAETZE_MAX])


def deuten(text, art, kacheln=()):
    """Erkannter Text -> Aktion für den Fernseher. Unbekanntes: {"aktion": "nichts"}."""
    t = normal(text)
    if not t:
        return {"aktion": "nichts"}
    if art == "janein":
        if t in JA:
            return {"aktion": "antwort", "wert": "ja"}
        if t in NEIN:
            return {"aktion": "antwort", "wert": "nein"}
        if t in WEISS_NICHT:
            return {"aktion": "antwort", "wert": "weiss-nicht"}
        return {"aktion": "nichts"}
    for worte, aktion in BEFEHLE:
        if t in worte:
            return dict(aktion, hilfe=HILFE) if aktion["aktion"] == "hilfe" else dict(aktion)
    namen = _kachel_namen(kacheln)
    for o in sorted(OEFFNEN, key=len, reverse=True):
        if t.startswith(o + " "):
            t = t[len(o) + 1:]
            break
    if t in namen:
        return {"aktion": "oeffne", "app": namen[t]}
    return {"aktion": "nichts"}


# ------------------------------------------------------------------ Erkennungs-Prozess
def pfade(daten):
    o = os.path.join(daten, ORDNER)
    return os.path.join(o, "venv", "bin", "python"), os.path.join(o, "modell")


def stand(daten, befehl=None):
    """Was ist eingerichtet? (für den Elternbereich und den Fernseher)"""
    if befehl:
        return {"bereit": True, "fehlt": []}
    py, modell = pfade(daten)
    fehlt = []
    if not (os.path.isfile(py) and os.access(py, os.X_OK)):
        fehlt.append("Python-Umgebung mit Vosk (%s)" % os.path.join(ORDNER, "venv"))
    if not (os.path.isdir(os.path.join(modell, "am")) or os.path.isdir(os.path.join(modell, "conf"))):
        fehlt.append("deutsches Sprachmodell (%s)" % os.path.join(ORDNER, "modell"))
    return {"bereit": not fehlt, "fehlt": fehlt}


class Hoeren:
    """Hält den Erkennungs-Prozess: startet bei Bedarf, ein Auftrag nach dem anderen, beendet sich im Leerlauf.
    ``befehl`` (nur Tests): eigener Startbefehl statt <daten>/sprache/venv/bin/python hoeren_dienst.py <modell>."""

    def __init__(self, daten, befehl=None, uhr=time.monotonic):
        self.daten, self.befehl, self.uhr = daten, befehl, uhr
        self.proc = None
        self.lock = threading.Lock()
        self.zuletzt = 0.0
        self.unbekannt = set()
        self._wacht = None

    def stand(self):
        s = stand(self.daten, self.befehl)
        s["geladen"] = bool(self.proc and self.proc.poll() is None)
        s["unbekannt"] = sorted(self.unbekannt)[:40]
        return s

    def _startbefehl(self):
        if self.befehl:
            return list(self.befehl)
        py, modell = pfade(self.daten)
        return ["nice", "-n", "5", py, os.path.join(os.path.dirname(os.path.abspath(__file__)), "hoeren_dienst.py"), modell]

    def _zeile(self, frist):
        """Eine Antwortzeile des Prozesses lesen (mit Frist) - None bei Zeitablauf oder Ende."""
        ende = self.uhr() + frist
        while True:
            rest = ende - self.uhr()
            if rest <= 0:
                return None
            bereit, _, _ = select.select([self.proc.stdout], [], [], min(rest, 1.0))
            if bereit:
                zeile = self.proc.stdout.readline()
                if not zeile:
                    return None
                try:
                    return json.loads(zeile.decode("utf-8"))
                except ValueError:
                    continue                             # Fremdausgabe (Vosk-Protokoll) überspringen

    def _laeuft(self):
        if self.proc and self.proc.poll() is None:
            return True
        if not self.stand()["bereit"]:
            raise ValueError("Die Sprachsteuerung ist noch nicht eingerichtet.")
        log.info("Spracherkennung startet …")
        self.proc = subprocess.Popen(self._startbefehl(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL)
        antwort = self._zeile(START_S)
        if not antwort or not antwort.get("bereit"):
            self._beenden()
            raise ValueError("Die Spracherkennung startet nicht – im Elternbereich nachsehen.")
        log.info("Spracherkennung bereit.")
        self._waechter()
        return True

    def _beenden(self):
        p, self.proc = self.proc, None
        if not p:
            return
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(5)
        for leitung in (p.stdin, p.stdout):
            try:
                leitung.close()
            except OSError:
                pass

    def _waechter(self):
        """Nach LEERLAUF_S ohne Auftrag den Prozess beenden (gibt den Speicher frei)."""
        if self._wacht:
            return

        def schauen():
            while True:
                time.sleep(min(30, LEERLAUF_S))
                with self.lock:
                    if not self.proc:
                        self._wacht = None
                        return
                    if self.uhr() - self.zuletzt >= LEERLAUF_S:
                        log.info("Spracherkennung schläft (Leerlauf).")
                        self._beenden()
                        self._wacht = None
                        return

        self._wacht = threading.Thread(target=schauen, name="hoeren-leerlauf", daemon=True)
        self._wacht.start()

    def wecken(self):
        """Im Hintergrund schon laden (die Sprechtaste wurde gedrückt - während das Kind spricht, lädt das Modell)."""
        def los():
            try:
                with self.lock:
                    self.zuletzt = self.uhr()
                    self._laeuft()
            except Exception as e:                       # noqa: BLE001 - nur Vorwärmen
                log.info("Spracherkennung vorwärmen: %s", e)
        if self.stand()["bereit"] and not (self.proc and self.proc.poll() is None):
            threading.Thread(target=los, name="hoeren-wecken", daemon=True).start()

    def erkenne(self, pcm, saetze, frei=False):
        """PCM (16 kHz, mono, s16le) gegen die Sätze erkennen -> {"text", "sicher"}. frei = Diktat ohne feste Sätze (v9)."""
        if not pcm or len(pcm) > PCM_MAX:
            raise ValueError("Die Aufnahme ist leer oder zu lang.")
        saetze = [s for s in dict.fromkeys(normal(s) for s in saetze) if s][:SAETZE_MAX]
        with self.lock:
            self.zuletzt = self.uhr()
            self._laeuft()
            try:
                kopf = json.dumps(dict({"saetze": saetze, "laenge": len(pcm)}, **({"frei": True} if frei else {})), ensure_ascii=False).encode("utf-8")
                self.proc.stdin.write(kopf + b"\n" + pcm)
                self.proc.stdin.flush()
            except (BrokenPipeError, OSError):
                self._beenden()
                raise ValueError("Die Spracherkennung ist gerade ausgefallen – bitte nochmal.") from None
            antwort = self._zeile(ERKENNEN_S)
            if antwort is None:
                self._beenden()
                raise ValueError("Die Spracherkennung hat nicht geantwortet – bitte nochmal.")
            self.unbekannt.update(antwort.get("unbekannt") or [])
            self.zuletzt = self.uhr()
            return {"text": normal(antwort.get("text")), "sicher": float(antwort.get("sicher") or 0)}

    def schliessen(self):
        with self.lock:
            self._beenden()
