"""Datenklassen, die zwischen Radar und Feuerleitung ausgetauscht werden."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Punkt:
    """Ein Punkt in der Ebene. x zeigt nach Osten, y nach Norden, Ursprung = Batterie."""

    x_m: float
    y_m: float


@dataclass(frozen=True)
class Radarmeldung:
    """Eine Meldung des Radars zu einem Ziel bei einem Scan.

    Attribute:
        x_m, y_m:            gemessene Position in Metern (auf 25 m genau, siehe parameter)
        geschwindigkeit_kmh: vom Doppler-Messgerät gemessene Geschwindigkeit in km/h
        kurs_grad:           Flugrichtung, 0° = Nord, 90° = Ost (im Uhrzeigersinn)
        kennung:             Antwort des Transponders oder None, wenn keine Antwort kam
        ticks:               Zeitstempel der Systemuhr (wird vom Feuerleitrechner gesetzt)
        zeit_s:              Zeitpunkt der Messung in Sekunden seit dem Einschalten – von der
                             eigenen, genauen Uhr des Radargeräts
        radarquerschnitt_m2: wie groß das Ziel für das Radar aussieht (Vogel ≈ 0,01 m²,
                             Drohne ≈ 0,5 m², Flugzeug ≈ 20 m²)
    """

    x_m: float
    y_m: float
    geschwindigkeit_kmh: float
    kurs_grad: float
    kennung: str | None = None
    ticks: int = 0
    zeit_s: float = 0.0
    radarquerschnitt_m2: float = 1.0

    @property
    def position(self) -> Punkt:
        """Gemessene Position als Punkt."""
        return Punkt(self.x_m, self.y_m)
