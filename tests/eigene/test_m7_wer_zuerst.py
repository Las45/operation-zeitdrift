"""Mission 7 · Wer zuerst? – Reproduktionstest für Fehler M7.

Dein Test soll
  - jetzt, solange der Fehler im Code steckt, ROT sein (er findet den Fehler),
  - nach deinem Fix GRÜN sein.

Solange hier nur die Vorlage steht, ist der Test grün – er prüft ja noch nichts.
Punkte gibt es erst, wenn er den Fehler wirklich findet.
"""

import unittest

if __name__ == "__main__":  # Datei direkt gestartet (z. B. Run-Knopf in VS Code/PyCharm)
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import tests  # noqa: F401  (macht src/ und einsatzzentrale/ importierbar)

from feuerleitung.mehrziel import priorisiere
from feuerleitung.tracking import Track
from feuerleitung.meldung import Radarmeldung

class TestM7WerZuerst(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        test1 = [Track(1, Radarmeldung(-5000, 0, 900, 90)), Track(2, Radarmeldung(-5000, 0, 200, 90)),Track(3, Radarmeldung(-5000, 0, 500, 90))]
        test2 = [Track(1, Radarmeldung(5000, 0, 900, 90)), Track(2, Radarmeldung(5000, 0, 200, 90)),Track(3, Radarmeldung(5000, 0, 500, 90))]
        test3 = [Track(1, Radarmeldung(-5000, 0, 900, 90)), Track(2, Radarmeldung(5000, 0, 200, 270)),Track(3, Radarmeldung(0, 5000, 500, 180))]
        test4 = [Track(1, Radarmeldung(-5000, 0, 900, 0)), Track(2, Radarmeldung(-5000, 5000, 200, 90)),Track(3, Radarmeldung(-5000, 100, 500, 90))]
        tests_list = [  (test1, [test1[0], test1[2], test1[1]]),
                        (test2, [test2[0], test2[1], test2[2]]),
                        (test3, [test3[0], test3[2], test3[1]]),
                        (test4, [test4[2], test4[1], test4[0]])
                      ]

        for test, erwartet in tests_list:
            with self.subTest(test=test, loesung = erwartet):
                self.assertEqual(priorisiere(test), erwartet)
if __name__ == "__main__":
    unittest.main()
