"""Rauchtests: Lässt sich die Feuerleitung überhaupt laden und starten?

Diese Tests müssen immer grün sein. Wenn einer rot wird, ist beim Ändern etwas
grundsätzlich kaputtgegangen (Tippfehler, gelöschte Funktion, …).
"""

import unittest

if __name__ == "__main__":  # Datei direkt gestartet (z. B. Run-Knopf in VS Code/PyCharm)
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import tests  # noqa: F401  (macht src/ und einsatzzentrale/ importierbar)

from feuerleitung import (
    einheiten,
    feuerleitrechner,
    kennung,
    mehrziel,
    suchfenster,
    systemzeit,
    tracking,
)
from feuerleitung.meldung import Radarmeldung


class TestRauch(unittest.TestCase):
    def test_module_haben_ihre_funktionen(self):
        for modul, name in [
            (einheiten, "kmh_zu_ms"),
            (systemzeit, "ticks_zu_sekunden"),
            (systemzeit, "Systemuhr"),
            (suchfenster, "vorhersage"),
            (suchfenster, "im_fenster"),
            (kennung, "ist_feind"),
            (tracking, "Tracker"),
            (mehrziel, "zuweisen"),
            (mehrziel, "priorisiere"),
        ]:
            with self.subTest(funktion=f"{modul.__name__}.{name}"):
                self.assertTrue(hasattr(modul, name))

    def test_feuerleitrechner_verarbeitet_einen_scan(self):
        uhr = systemzeit.Systemuhr(lambda: 0)
        rechner = feuerleitrechner.Feuerleitrechner(uhr, raketen=4)
        ereignisse = rechner.scan([Radarmeldung(0, 5000, 180, 180)])
        self.assertEqual([e.art for e in ereignisse], ["ERFASST"])

    def test_leerer_scan(self):
        uhr = systemzeit.Systemuhr(lambda: 0)
        rechner = feuerleitrechner.Feuerleitrechner(uhr)
        self.assertEqual(rechner.scan([]), [])


if __name__ == "__main__":
    unittest.main()
