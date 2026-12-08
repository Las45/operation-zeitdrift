"""Mission 8 · Schutzobjekt – Reproduktionstest für Fehler M8.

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
from feuerleitung.mehrziel import zeit_bis_einschlag_s
from feuerleitung.meldung import Punkt
from feuerleitung.meldung import Radarmeldung
import math

class TestM8Schutzobjekt(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        tests_list = [(Radarmeldung(0, -15000, 400, 0), 3000/(400/3.6))]
        punkt = Punkt(0, -12000)
        for radarmeldung_idk, loesung in tests_list:
            with self.subTest():
                self.assertAlmostEqual(zeit_bis_einschlag_s(radarmeldung_idk, punkt), loesung)


if __name__ == "__main__":
    unittest.main()
