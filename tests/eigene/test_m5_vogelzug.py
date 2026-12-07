"""Mission 5 · Vogelzug – Reproduktionstest für Fehler M5.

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

from feuerleitung import klassifizierung
from feuerleitung import meldung


class TestM5Vogelzug(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        tests = [
            # (Radarmeldung, erwartet)
            (meldung.Radarmeldung(5000, 1000, 50, 0, radarquerschnitt_m2=0.1), "DROHNE"),
            (meldung.Radarmeldung(5000, 1000, 50, 0, radarquerschnitt_m2=0.01), "VOGEL"),
            (meldung.Radarmeldung(5000, 1000, 900, 0, radarquerschnitt_m2=0.05), "FLUGKÖRPER"),
        ]
        for meldung_objekt, erwartet in tests:
            with self.subTest(meldung=meldung_objekt):
                self.assertEqual(klassifizierung.klassifiziere(meldung_objekt),erwartet,)


if __name__ == "__main__":
    unittest.main()
