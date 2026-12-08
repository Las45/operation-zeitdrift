"""Mission 10 · Nachtschicht – Reproduktionstest für Fehler M10.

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

from feuerleitung.systemzeit import Systemuhr
from unittest import mock
class TestM10Nachtschicht(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        faelle = [
            ([100, 150, 200], [150, 200]),                            
            ([100, 100], [100]),                                      
            ([1048571, 1048575, 3, 7], [1048575, 1048579, 1048583]),  
            ([1048574, 2, 1048573, 1], [1048578, 2097149, 2097153]),
        ]
        for uhr_seq, erwartet in faelle:
            with self.subTest(uhr_seq=uhr_seq):
                uhr = Systemuhr(mock.Mock(side_effect=uhr_seq))
                self.assertEqual([uhr.ticks() for _ in erwartet], erwartet)


if __name__ == "__main__":
    unittest.main()
