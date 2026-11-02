"""Mission 0 · Grundausbildung – Tests für den Notenrechner (Übungsplatz).

Deine Tests sollen gegen den echten Notenrechner GRÜN sein. Die Einsatzzentrale baut
heimlich Fehler in den Notenrechner ein – jeder davon muss einen deiner Tests ROT machen.
"""

import unittest

if __name__ == "__main__":  # Datei direkt gestartet (z. B. Run-Knopf in VS Code/PyCharm)
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import tests  # noqa: F401  (macht src/ und einsatzzentrale/ importierbar)

from uebungsplatz.notenrechner import note, note_fuer_punkte, prozent


class TestNotenrechner(unittest.TestCase):
    def test_noten(self):
        # < TODO >
        pass


if __name__ == "__main__":
    unittest.main()
