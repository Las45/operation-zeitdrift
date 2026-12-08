"""Mission 9 · Spuren – Reproduktionstest für Fehler M9b.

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

from feuerleitung.tracking import Tracker
from feuerleitung.meldung import Radarmeldung

class TestM9bSpuren(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        tests_als_liste = [
            ((Radarmeldung(0, 0, 300, 0), Radarmeldung(10000, 0, 300, 0), Radarmeldung(20000, 0, 300, 0)),
             (Radarmeldung(10000, 0, 300, 0),),
             (Radarmeldung(10000, 0, 300, 0), Radarmeldung(30000, 0, 300, 0)),
             [2, 4]),
            ((Radarmeldung(0, 0, 300, 0),),
             (),
             (Radarmeldung(0, 0, 300, 0),),
             [2]),
        ]
        for scan1, scan2, scan3, loesung in tests_als_liste:
            with self.subTest():
                tr = Tracker()
                tr.zuordnen(list(scan1))
                tr.zuordnen(list(scan2))
                tr.zuordnen(list(scan3))
                self.assertEqual(sorted(tr.tracks), loesung)

if __name__ == "__main__":
    unittest.main()
