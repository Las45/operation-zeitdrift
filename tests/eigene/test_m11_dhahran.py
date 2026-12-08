"""Mission 11 · Dhahran – Reproduktionstest für Fehler M11.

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

# < TODO > Importiere, was du testen willst, z. B.:  from feuerleitung import <modul>

from fractions import Fraction
from feuerleitung.systemzeit import ticks_zu_sekunden

class TestM11Dhahran(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        faelle = [1, 3600000, 36000000, 360000000, 1048570]
        for ticks in faelle:
            with self.subTest(ticks=ticks):
                orakel = float(Fraction(ticks, 10))
                self.assertAlmostEqual(ticks_zu_sekunden(ticks), orakel, delta=1e-9,msg=f"{ticks} Ticks müssen exakt {orakel} s sein")


if __name__ == "__main__":
    unittest.main()
