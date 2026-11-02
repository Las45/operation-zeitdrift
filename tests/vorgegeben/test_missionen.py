"""Missionstests: fliegt jede Mission headless im Simulator.

Diese Tests zeigen nur das Symptom („Mission 3 verfehlt“), nie die Ursache.
Zu Beginn sind alle rot – jede behobene Mission macht einen grün.

Einzeln ausführen, z. B.:
    python -m unittest -v tests.vorgegeben.test_missionen.TestMissionen.test_mission_3
"""

import unittest

if __name__ == "__main__":  # Datei direkt gestartet (z. B. Run-Knopf in VS Code/PyCharm)
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import tests  # noqa: F401  (macht src/ und einsatzzentrale/ importierbar)

from sim import missionen, welt

SEEDS = (11, 22, 33)


class TestMissionen(unittest.TestCase):
    def _fliegen(self, nr: int) -> None:
        mission = missionen.laden(nr)
        for seed in SEEDS:
            with self.subTest(seed=seed):
                ergebnis = welt.einsatz(mission, seed)
                self.assertTrue(
                    ergebnis.bestanden,
                    msg=f"Mission {nr} „{mission['titel']}“ verfehlt: "
                    + "; ".join(ergebnis.gruende),
                )

    def test_mission_1(self):
        self._fliegen(1)

    def test_mission_2(self):
        self._fliegen(2)

    def test_mission_3(self):
        self._fliegen(3)

    def test_mission_4(self):
        self._fliegen(4)

    def test_mission_5(self):
        self._fliegen(5)

    def test_mission_6(self):
        self._fliegen(6)

    def test_mission_7(self):
        self._fliegen(7)

    def test_mission_8(self):
        self._fliegen(8)

    def test_mission_9(self):
        self._fliegen(9)

    def test_mission_10(self):
        self._fliegen(10)

    def test_mission_11(self):
        self._fliegen(11)


if __name__ == "__main__":
    unittest.main()
