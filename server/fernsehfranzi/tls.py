"""8.0.141: HTTPS im Heimnetz - Zertifikat für Eltern-Seite und Spielraum.

8.0.280: Das Zertifikat stellt eine eigene, eng begrenzte CA des Geräts aus (``tls/ca.pem``, nur Namen im Heimnetz). Wer
die CA einmal auf dem Handy installiert, hat „echtes“ HTTPS ohne Warnung - nötig, damit sich die Eltern-App als PWA
installieren lässt (Service Worker brauchen ein vertrautes Zertifikat).

Wird beim ersten Einschalten im Datenordner angelegt (``tls/zertifikat.pem`` + ``tls/schluessel.pem``, nur für den
Kiosk-Benutzer lesbar). Der Browser warnt beim ersten Besuch (kein öffentliches Zertifikat) - einmal bestätigen; der
Fingerabdruck am Fernseher zeigt, dass es wirklich dieses Gerät ist. Nur die Python-Standardbibliothek und ``openssl``
(auf Raspberry Pi OS immer da). Gültig ``GUELTIG_TAGE``; ``werkzeuge/pi_check.py`` warnt 30 Tage vor dem Ablauf.
"""
import datetime
import hashlib
import logging
import os
import socket
import ssl
import subprocess

log = logging.getLogger("fernsehfranzi.tls")
GUELTIG_TAGE = 825                  # so lange, wie Browser es für Geräte-Zertifikate noch hinnehmen
NEU_VOR_TAGEN = 14                  # so kurz vor dem Ablauf wird beim Einschalten neu ausgestellt


def pfade(ordner):
    basis = os.path.join(ordner, "tls")
    return os.path.join(basis, "zertifikat.pem"), os.path.join(basis, "schluessel.pem")


def _namen(ip=None):
    name = socket.gethostname()
    alt = ["DNS:%s" % name, "DNS:%s.%s" % (name, "local"), "DNS:localhost", "IP:127.0.0.1"]   # mDNS-Name wie in lan_adressen
    if ip:
        alt.append("IP:%s" % ip)
    return name, ",".join(alt)


def ca_pfade(ordner):
    """8.0.280: eigene Zertifizierungsstelle (CA) des Geräts - das Handy vertraut ihr einmal, dann ist HTTPS „echt“."""
    basis = os.path.join(ordner, "tls")
    return os.path.join(basis, "ca.pem"), os.path.join(basis, "ca-schluessel.pem")


CA_TAGE = 3650
# Die CA darf NUR Namen im Heimnetz beglaubigen (nameConstraints, „critical“): selbst mit ihrem Schlüssel ließe sich kein
# Zertifikat für fremde Seiten (Bank, Google …) bauen, dem das Handy traut.
HEIMNETZE = ("192.168/16", "10/8", "172.16/12", "127/8")   # private IPv4-Netze (RFC 1918) und localhost, kurz geschrieben


def _netz(kurz):
    """Kurzform „Netz/Länge“ -> „IP:Adresse/Maske“ (Schreibweise von openssl nameConstraints)."""
    import ipaddress
    adresse, laenge = kurz.split("/")
    n = ipaddress.ip_network("%s/%s" % (".".join((adresse.split(".") + ["0"] * 4)[:4]), laenge))
    return "IP:%s/%s" % (n.network_address, n.netmask)


CA_GRENZEN = ",".join(["permitted;DNS:local", "permitted;DNS:localhost"] + ["permitted;" + _netz(k) for k in HEIMNETZE])


def _ca_grenzen(name):
    return "permitted;DNS:%s,%s" % (name, CA_GRENZEN) if "." not in name else CA_GRENZEN


def _ca_anlegen(ordner, openssl="openssl"):
    ca, ca_s = ca_pfade(ordner)
    name, _ = _namen()
    neu_z, neu_s = ca + ".neu", ca_s + ".neu"
    subprocess.run([openssl, "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
                    "-keyout", neu_s, "-out", neu_z, "-days", str(CA_TAGE), "-subj", "/CN=FernsehFranzi Heimnetz %s" % name[:30],
                    "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
                    "-addext", "keyUsage=critical,keyCertSign,cRLSign",
                    "-addext", "nameConstraints=critical," + _ca_grenzen(name)],
                   check=True, capture_output=True, timeout=60)
    os.chmod(neu_s, 0o600)
    os.chmod(neu_z, 0o644)
    os.replace(neu_s, ca_s)
    os.replace(neu_z, ca)
    log.info("Eigene Zertifizierungsstelle fürs Heimnetz angelegt (%s Tage).", CA_TAGE)


def anlegen(ordner, ip=None, openssl="openssl"):
    """Neues Geräte-Zertifikat (EC P-256), beglaubigt von der eigenen CA (die bei Bedarf entsteht).
    Gibt (zertifikat, schlüssel) zurück."""
    zert, schl = pfade(ordner)
    ca, ca_s = ca_pfade(ordner)
    os.makedirs(os.path.dirname(zert), mode=0o700, exist_ok=True)
    os.chmod(os.path.dirname(zert), 0o700)
    name, alt = _namen(ip)
    neu_z, neu_s, antrag, ext = zert + ".neu", schl + ".neu", zert + ".csr", zert + ".ext"
    alte_maske = os.umask(0o077)
    try:
        if not (os.path.exists(ca) and os.path.exists(ca_s)) or (ablauf(ca) or _JETZT0) - _jetzt() < datetime.timedelta(days=60):
            _ca_anlegen(ordner, openssl)
        subprocess.run([openssl, "req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
                        "-keyout", neu_s, "-out", antrag, "-subj", "/CN=%s FernsehFranzi" % name[:40]],
                       check=True, capture_output=True, timeout=60)
        with open(ext, "w", encoding="ascii") as f:
            f.write("basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
                    "extendedKeyUsage=serverAuth\nsubjectAltName=%s\n" % alt)
        subprocess.run([openssl, "x509", "-req", "-in", antrag, "-CA", ca, "-CAkey", ca_s, "-CAcreateserial",
                        "-out", neu_z, "-days", str(GUELTIG_TAGE), "-sha256", "-extfile", ext],
                       check=True, capture_output=True, timeout=60)
    finally:
        os.umask(alte_maske)
        for rest in (antrag, ext):
            try:
                os.remove(rest)
            except OSError:
                pass
    os.chmod(neu_s, 0o600)
    os.chmod(neu_z, 0o644)
    os.replace(neu_s, schl)
    os.replace(neu_z, zert)
    with open(os.path.join(os.path.dirname(zert), "ip.txt"), "w", encoding="ascii") as f:
        f.write(ip or "")
    log.info("HTTPS-Zertifikat neu ausgestellt (%s Tage gültig, IP %s).", GUELTIG_TAGE, ip or "–")
    return zert, schl


_JETZT0 = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)


def _jetzt():
    return datetime.datetime.now(datetime.timezone.utc)


def _von_ca(ordner):
    """Ist das vorhandene Geräte-Zertifikat von der eigenen CA (und nicht noch selbst ausgestellt wie bis 8.0.279)?"""
    zert, _ = pfade(ordner)
    ca, _ = ca_pfade(ordner)
    if not os.path.exists(ca):
        return False
    try:
        subprocess.run(["openssl", "verify", "-CAfile", ca, zert], check=True, capture_output=True, timeout=20)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def ca_pem(ordner):
    """Die CA als PEM-Text (öffentlich, kein Geheimnis) oder None."""
    try:
        with open(ca_pfade(ordner)[0], encoding="ascii") as f:
            return f.read()
    except OSError:
        return None


def ablauf(zertifikat):
    """Ablaufzeit (UTC, datetime) oder None, wenn die Datei fehlt oder unlesbar ist."""
    try:
        aus = subprocess.run(["openssl", "x509", "-enddate", "-noout", "-in", zertifikat],
                             check=True, capture_output=True, text=True, timeout=20).stdout
        wert = aus.strip().split("=", 1)[1]
        return datetime.datetime.fromtimestamp(ssl.cert_time_to_seconds(wert), datetime.timezone.utc)
    except (OSError, subprocess.SubprocessError, IndexError, ValueError):
        return None


def fingerabdruck(zertifikat):
    """SHA-256 über das Zertifikat, wie Browser ihn zeigen (AB:CD:…); None ohne Zertifikat."""
    try:
        with open(zertifikat, encoding="ascii") as datei:
            der = ssl.PEM_cert_to_DER_cert(datei.read())
    except (OSError, ValueError):
        return None
    h = hashlib.sha256(der).hexdigest().upper()
    return ":".join(h[i:i + 2] for i in range(0, len(h), 2))


def sicherstellen(ordner, ip=None, jetzt=None):
    """Zertifikat da und nicht kurz vor dem Ablauf? Sonst neu anlegen. Gibt (zertifikat, schlüssel) zurück."""
    zert, schl = pfade(ordner)
    jetzt = jetzt or datetime.datetime.now(datetime.timezone.utc)
    ende = ablauf(zert) if os.path.exists(schl) else None
    if ende is None or ende - jetzt < datetime.timedelta(days=NEU_VOR_TAGEN):
        return anlegen(ordner, ip)
    try:                                              # 8.0.280: neue IP im Heimnetz -> neues Zertifikat (die CA bleibt)
        with open(os.path.join(os.path.dirname(zert), "ip.txt"), encoding="ascii") as f:
            alte_ip = f.read().strip()
    except OSError:
        alte_ip = None
    if (ip and alte_ip is not None and ip != alte_ip) or not _von_ca(ordner):
        return anlegen(ordner, ip)
    return zert, schl


def kontext(ordner, ip=None):
    """SSL-Kontext für die Heimnetz-Server (mindestens TLS 1.2)."""
    zert, schl = sicherstellen(ordner, ip)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(zert, schl)
    return ctx


_INFO = {}       # 8.0.142: (Pfad, Änderungszeit) -> Info - kein openssl-Aufruf bei jedem Laden der Eltern-Seite


def info(ordner):
    """Für Elternbereich/Fernseher: Fingerabdruck und Ablaufdatum (oder leer, solange es kein Zertifikat gibt)."""
    zert, _ = pfade(ordner)
    try:
        schluessel = (zert, os.stat(zert).st_mtime_ns)
    except OSError:
        return {}
    if schluessel not in _INFO:
        ende = ablauf(zert)
        _INFO.clear()
        _INFO[schluessel] = {"fingerabdruck": fingerabdruck(zert), "bis": ende.date().isoformat() if ende else None,
                             "ca_fingerabdruck": fingerabdruck(ca_pfade(ordner)[0])}             # 8.0.280
    return dict(_INFO[schluessel])
