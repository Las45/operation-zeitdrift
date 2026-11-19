"""Mission 1 · Erster Kontakt – Reproduktionstest für Fehler M1.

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


class TestM1ErsterKontakt(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        from feuerleitung import einheiten
        for x in range(200):
            self.assertAlmostEqual(einheiten.kmh_zu_ms(x), x/3.6)
        for y in range(200):
            self.assertAlmostEqual(einheiten.km_zu_m(y), y*1000)
        for b in range(2000):
            self.assertAlmostEqual(einheiten.m_zu_km(b), b/1000)
        for n in range(200):
            self.assertAlmostEqual(einheiten.ms_zu_kmh(n), n*3.6)

if __name__ == "__main__":
    unittest.main()
