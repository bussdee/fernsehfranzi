"""FernsehFranzi 9 - Länge eines Videos aus seinem Dateikopf (MP4/M4V/MOV und MKV/WebM), ohne es zu laden.

``lies(ab, anzahl)`` liefert Bytes der Datei. Gelesen werden höchstens ein paar Stücke von 64 KB. Unbekanntes ergibt None.
"""
import struct

STUECK = 65536
KISTEN_MAX = 40


def laenge(lies, name):
    """Sekunden oder None."""
    try:
        s = _mkv(lies(0, STUECK)) if str(name).lower().endswith((".mkv", ".webm")) else _mp4(lies)
    except (struct.error, IndexError, ValueError, OverflowError):
        return None
    return int(round(s)) if s and 0 < s < 24 * 3600 else None


def _mp4(lies):
    ort = 0
    for _ in range(KISTEN_MAX):
        kopf = lies(ort, 16)
        if len(kopf) < 8:
            return None
        gross, art = struct.unpack(">I4s", kopf[:8])
        vorn = 8
        if gross == 1:
            gross, vorn = struct.unpack(">Q", kopf[8:16])[0], 16
        if art == b"moov":
            innen = lies(ort + vorn, STUECK)
            stelle = innen.find(b"mvhd")
            if stelle < 4:
                return None
            d = innen[stelle + 4:stelle + 40]
            takt, dauer = struct.unpack(">IQ", d[20:32]) if d[0] == 1 else struct.unpack(">II", d[12:20])
            return dauer / takt if takt else None
        if gross < vorn:
            return None
        ort += gross
    return None


def _mkv(d):
    """Info-Bereich: TimecodeScale (2AD7B1, ns) und Duration (4489, Kommazahl)."""
    takt, i = 1_000_000, d.find(b"\x2a\xd7\xb1")
    if i >= 0:
        n = d[i + 3] & 0x7F
        takt = int.from_bytes(d[i + 4:i + 4 + n], "big")
    i = d.find(b"\x44\x89")
    if i < 0:
        return None
    n = d[i + 2] & 0x7F
    wert = struct.unpack(">f" if n == 4 else ">d", d[i + 3:i + 3 + n])[0]
    return wert * takt / 1e9
