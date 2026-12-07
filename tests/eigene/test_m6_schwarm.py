"""Mission 6 · Schwarm – Reproduktionstest für Fehler M6.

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
from feuerleitung.mehrziel import zuweisen
from feuerleitung.mehrziel import Startgeraet
from feuerleitung.tracking import Track
from feuerleitung.meldung import Radarmeldung

class TestM6Schwarm(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        tracs = [Track(1, Radarmeldung(5000, 1000, 400, 0)), Track(2, Radarmeldung(5000, 1000, 400, 0)), Track(3, Radarmeldung(5000, 1000, 400, 0))]
        tests_als_liste = [(tracs, Startgeraet(3), []),
                           (tracs, Startgeraet(2), tracs[2:]),
                           (tracs, Startgeraet(4), [])]
        for test_ob, startgeraet_idk, loesung in tests_als_liste:
            with self.subTest(ziele=len(test_ob), raketen=startgeraet_idk.raketen):
                self.assertCountEqual(zuweisen(test_ob, startgeraet_idk), loesung)


if __name__ == "__main__":
    unittest.main()