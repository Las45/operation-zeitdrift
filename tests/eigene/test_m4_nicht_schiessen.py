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

# < TODO > Importiere, was du testen willst, z. B.:  from feuerleitung import <modul>


class TestM4NichtSchiessen(unittest.TestCase):
    def test_fehler_reproduzieren(self):
        # < TODO > Arrange: Eingabe festlegen
        # < TODO > Act:     die verdächtige Funktion aufrufen
        # < TODO > Assert:  mit dem Wert vergleichen, der richtig wäre (msg= hilft beim Lesen)
        pass


if __name__ == "__main__":
    unittest.main()
