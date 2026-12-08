"""8.0.51: Port des Test-Servers. Am Gerät und ohne Angabe 8765; werkzeuge/tests_laufen.py gibt jedem parallelen
Arbeiter einen eigenen Port (FF_TESTPORT), damit die Browser-Tests gleichzeitig laufen können."""
import os

PORT = int(os.environ.get("FF_TESTPORT", "8765"))
URL = "http://127.0.0.1:%d" % PORT
