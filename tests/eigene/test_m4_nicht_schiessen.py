"""Mission 4 · Nicht schießen! – Reproduktionstest für Fehler M4.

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

from feuerleitung import kennung


class TestM4NichtSchiessen(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        self.assertAlmostEqual(kennung.einstufen(None), "FEIND")
        self.assertAlmostEqual(kennung.einstufen("ZIVIL"), "ZIVIL")
        self.assertAlmostEqual(kennung.einstufen("Zivil"), "ZIVIL")
        self.assertAlmostEqual(kennung.einstufen("freund"), "FREUND")
        self.assertAlmostEqual(kennung.einstufen("Freund "), "FREUND")


if __name__ == "__main__":
    unittest.main()
