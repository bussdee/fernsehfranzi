"""8.0.222: Korb-Fangen - wann gefangen wird. 8.1: Die Kachel ist weg; der Spielkern lebt als Franzis Füttern weiter
(dort mit Tasten durchgespielt in den Franzi-Tests), hier nur noch die Fang-Regel."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_80221  # noqa: E402  (gleicher Aufbau: Server + Browser; als Modul, damit dessen Tests hier nicht mitlaufen)


class KorbFangen(test_80221.Schiebepuzzle):
    test_regeln = None
    test_spielen_mit_tasten = None

    def test_logik(self):
        e = self.seite.evaluate("""async () => {
          const f = await import('/js/spiele/fangen.js');
          return { fang: [f.gefangen(3, 0.9, 3), f.gefangen(2, 0.9, 3), f.gefangen(3, 0.5, 3), f.gefangen(3, 1.0, 3)],
                   ohneKachel: f.default === undefined, kern: typeof f.korbRunde };
        }""")
        self.assertEqual(e["fang"], [True, False, False, False])
        self.assertEqual((e["ohneKachel"], e["kern"]), (True, "function"))


if __name__ == "__main__":
    unittest.main()
