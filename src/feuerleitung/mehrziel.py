"""Mehrere Ziele gleichzeitig: Priorität und Zuweisung der Abfangraketen."""

import math

from feuerleitung.meldung import Punkt, Radarmeldung
from feuerleitung.suchfenster import bewegungsvektor
from feuerleitung.tracking import Track

# Die Batterie steht im Ursprung des Radars.
BATTERIE = Punkt(0.0, 0.0)


class Startgeraet:
    """Ein Startgerät mit einer begrenzten Zahl von Abfangraketen."""

    def __init__(self, raketen: int) -> None:
        self.raketen = raketen
        self.starts: list[int] = []

    def starte(self, ziel: Track) -> None:
        """Startet eine Abfangrakete auf das Ziel."""
        if self.raketen <= 0:
            raise RuntimeError("Keine Abfangrakete mehr verfügbar")
        self.raketen -= 1
        ziel.rakete_gestartet = True
        self.starts.append(ziel.track_id)


def entfernung_m(meldung: Radarmeldung) -> float:
    """Entfernung des Ziels von der Batterie in Metern."""
    return math.hypot(meldung.x_m, meldung.y_m)


def zeit_bis_einschlag_s(meldung: Radarmeldung, ziel: Punkt = BATTERIE) -> float:
    """Sekunden, bis das Ziel den Punkt ziel erreicht (sonst die Batterie); math.inf, wenn es
    sich ihm nicht nähert."""
    vx, vy = bewegungsvektor(meldung)
    dx = meldung.x_m - ziel.x_m
    dy = meldung.y_m - ziel.y_m
    d = math.hypot(dx, dy)
    annaeherung = -(dx * vx + dy * vy) / d
    if d == 0:
        return 0.0
    if annaeherung <= 0:
        return math.inf
    return d / annaeherung


def bedrohung_s(meldung: Radarmeldung, schutzobjekte: list[Punkt] = ()) -> float:
    """Kürzeste Zeit bis zum Einschlag – in der Batterie oder in einem der Schutzobjekte."""
    return min(zeit_bis_einschlag_s(meldung, ziel) for ziel in [BATTERIE, *schutzobjekte])


def priorisiere(ziele: list[Track], schutzobjekte: list[Punkt] = ()) -> list[Track]:
    """Sortiert die Ziele: das gefährlichste (kürzeste Zeit bis zum Einschlag) zuerst."""
    return sorted(ziele, key=lambda ziel: bedrohung_s(ziel.letzte, schutzobjekte))


def zuweisen(ziele: list[Track], startgeraet: Startgeraet) -> list[Track]:
    """Startet der Reihe nach auf jedes Ziel eine Abfangrakete, solange Raketen da sind.

    Liefert die Ziele, für die keine Rakete mehr frei war.
    """
    ziele_copy = ziele.copy()
    for ziel in ziele:
        if startgeraet.raketen > 0:
            startgeraet.starte(ziel)
            ziele_copy.remove(ziel)
    return ziele_copy
