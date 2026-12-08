"""Mission 9 · Spuren – Reproduktionstest für Fehler M9a.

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

from feuerleitung.tracking import Track
from feuerleitung.meldung import Radarmeldung

class TestM9aSpuren(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        track1 = Track(1, Radarmeldung(5000, 5000, 400, 180))
        track1.spur_neu_beginnen(Radarmeldung(5000, 0, 400, 270))
        track2 = Track(2, Radarmeldung(-5000, 5000, 400, 180))
        track2.spur_neu_beginnen(Radarmeldung(-5000, 0, 400, 90))
        self.assertIsNot(track2.spur, track1.spur)

if __name__ == "__main__":
    unittest.main()
