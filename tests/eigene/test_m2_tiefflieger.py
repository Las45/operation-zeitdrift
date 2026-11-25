"""Mission 2 · Tiefflieger – Reproduktionstest für Fehler M2.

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


class TestM2Tiefflieger(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        from feuerleitung import suchfenster
        mitte = suchfenster.Punkt(0,0)
        self.assertTrue(suchfenster.im_fenster(suchfenster.Punkt(-125,-125), mitte))
        self.assertTrue(suchfenster.im_fenster(suchfenster.Punkt(0,-125), mitte))
        self.assertTrue(suchfenster.im_fenster(suchfenster.Punkt(-125,0), mitte))
        self.assertTrue(suchfenster.im_fenster(suchfenster.Punkt(125,125), mitte))
        self.assertTrue(suchfenster.im_fenster(suchfenster.Punkt(0,0), mitte))

        self.assertFalse(suchfenster.im_fenster(suchfenster.Punkt(140, 140), mitte))

if __name__ == "__main__":
    unittest.main()
