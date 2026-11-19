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
        with self.assertRaises(ValueError):
            note(100.1)
        with self.assertRaises(ValueError):
            note(-0.1)
        self.assertEqual(note(100), 1)
        self.assertEqual(note(87.5), 1)
        self.assertEqual(note(87.44444449), 2)
        self.assertEqual(note(75), 2)
        self.assertEqual(note(74.99), 3)
        self.assertEqual(note(62.5), 3)
        self.assertEqual(note(62.449), 4)
        self.assertEqual(note(50), 4)
        self.assertEqual(note(49.99), 5)
        for i in range(49):
            self.assertEqual(note(i), 5)

    def test_prozent(self):
        with self.assertRaises(ValueError):
            prozent(-5, 80)
        with self.assertRaises(ValueError):
                    prozent(90, 80)
        for x in range(80):
            self.assertEqual(prozent(x, 80), round(x/80*100, 1))

    def test_note_fuer_punkte(self):
        with self.assertRaises(ValueError):
            note_fuer_punkte(90, 80)
        with self.assertRaises(ValueError):
                    note_fuer_punkte(-10, 80)
        self.assertEqual(note_fuer_punkte(74,80), 1)
        self.assertEqual(note_fuer_punkte(80,80), 1)
        self.assertEqual(note_fuer_punkte(64,80), 2)
        self.assertEqual(note_fuer_punkte(65,80), 2)
        self.assertEqual(note_fuer_punkte(54,80), 3)
        self.assertEqual(note_fuer_punkte(53,80), 3)
        self.assertEqual(note_fuer_punkte(40,80), 4)
        for y in range(40):
            self.assertEqual(note_fuer_punkte(y, 80), 5)


if __name__ == "__main__":
    unittest.main()
