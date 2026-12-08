"""Systemzeit der Batterie.

Der Hardware-Zeitgeber zählt Zehntelsekunden („Ticks“) seit dem Einschalten.
Er ist ein 20-Bit-Zähler: Nach 2**20 Ticks (gut 29 Stunden) beginnt er wieder bei 0.
"""

from collections.abc import Callable

TICKS_PRO_SEKUNDE = 10
REGISTER_BITS = 20
REGISTER_UMFANG = 2**REGISTER_BITS


# Wie im Feuerleitrechner: 0,1 als Festkommazahl im 24-Bit-Register.
NACHKOMMA_BITS = 23
ZEHNTEL = int(0.1 * 2**NACHKOMMA_BITS)


def ticks_zu_sekunden(ticks: int) -> float:
    """Rechnet Ticks (Zehntelsekunden) in Sekunden um."""
    return ticks * ZEHNTEL / 2**NACHKOMMA_BITS


class Systemuhr:
    """Liefert die Laufzeit der Batterie seit dem Einschalten.

    Der Zeitgeber wird als Funktion übergeben, die den aktuellen Registerstand
    (0 … 2**20 - 1) liefert. Die Uhr muss mindestens einmal pro Registerumlauf
    gelesen werden, damit sie keinen Überlauf verpasst.
    """

    def __init__(self, zeitgeber: Callable[[], int]) -> None:
        self._zeitgeber = zeitgeber
        self._letzter_stand = zeitgeber()
        self._ueberlaeufe = 0

    def ticks(self) -> int:
        """Laufzeit in Ticks."""
        stand = self._zeitgeber()
        if stand < self._letzter_stand:
            self._ueberlaeufe += 1
        self._letzter_stand = stand
        return self._ueberlaeufe * REGISTER_UMFANG + stand

    def sekunden(self) -> float:
        """Laufzeit in Sekunden."""
        return ticks_zu_sekunden(self.ticks())
