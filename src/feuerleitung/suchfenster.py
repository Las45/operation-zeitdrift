"""Suchfenster („range gate“).

Hat das Radar ein Ziel erfasst, sagt die Feuerleitung voraus, wo es beim nächsten
Scan sein muss. Nur wenn die neue Messung im Suchfenster um diese Vorhersage liegt,
gilt das Ziel als bestätigt – sonst war es ein Fehlalarm.
"""

import math

from feuerleitung import einheiten, systemzeit
from feuerleitung.meldung import Punkt, Radarmeldung
from feuerleitung.parameter import AUFLOESUNG_M, FENSTER_HALBE_BREITE_ZELLEN


def bewegungsvektor(meldung: Radarmeldung) -> tuple[float, float]:
    """Geschwindigkeit des Ziels in m/s als (vx, vy); vx nach Osten, vy nach Norden."""
    v = einheiten.kmh_zu_ms(meldung.geschwindigkeit_kmh)
    winkel = math.radians(90 - meldung.kurs_grad)  # Kurs → mathematischer Winkel
    print(v)
    print(winkel)
    return v * math.cos(winkel), v * math.sin(winkel)


def vorhersage(erfassung: Radarmeldung, jetzt_ticks: int) -> Punkt:
    """Wo das erfasste Ziel zum Zeitpunkt jetzt_ticks sein muss (Mitte des Suchfensters).

    Die Erfassungszeit kommt vom Radar (erfassung.zeit_s), die Zeit „jetzt“ von der
    Systemuhr der Batterie.
    """
    dt = systemzeit.ticks_zu_sekunden(jetzt_ticks) - erfassung.zeit_s
    vx, vy = bewegungsvektor(erfassung)
    return Punkt(erfassung.x_m + vx * dt, erfassung.y_m + vy * dt)


def abweichung_zellen(messung: Punkt, mitte: Punkt) -> tuple[int, int]:
    """Abstand der Messung von der Fenstermitte in Radarzellen (x, y)."""
    dx = round((messung.x_m - mitte.x_m) / AUFLOESUNG_M)
    dy = round((messung.y_m - mitte.y_m) / AUFLOESUNG_M)
    return dx, dy


def im_fenster(messung: Punkt, mitte: Punkt) -> bool:
    """True, wenn die Messung im Suchfenster um mitte liegt (Rand gehört dazu)."""
    dx, dy = abweichung_zellen(messung, mitte)
    return (
        abs(dx) <= FENSTER_HALBE_BREITE_ZELLEN
        and abs(dy) <= FENSTER_HALBE_BREITE_ZELLEN
    )
