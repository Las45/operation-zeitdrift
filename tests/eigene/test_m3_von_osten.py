"""Mission 3 · Von Osten – Reproduktionstest für Fehler M3.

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

from feuerleitung import suchfenster
from feuerleitung import meldung


class TestM3VonOsten(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        meldungb = meldung.Radarmeldung(4000, 0, 180, 90)
        x, y = suchfenster.bewegungsvektor(meldungb)
        self.assertAlmostEqual(x, 50)
        self.assertAlmostEqual(y, 0)

        meldungb = meldung.Radarmeldung(2000, 10, 200, 100)
        x, y = suchfenster.bewegungsvektor(meldungb)
        self.assertAlmostEqual(x, 55.55, delta=1)
        self.assertAlmostEqual(y, -9.64, delta=1)


if __name__ == "__main__":
    unittest.main()