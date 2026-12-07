"""Klassifizierung: Was für ein Objekt ist das?

Das Radar meldet zu jedem Ziel die Geschwindigkeit und den Radarquerschnitt – wie groß das
Ziel für das Radar „aussieht“ (in m², stark vereinfacht). Daraus schätzt die Feuerleitung,
was da fliegt. Vögel werden nicht bekämpft.
"""

from feuerleitung.meldung import Radarmeldung

RAKETE = "RAKETE"
FLUGKOERPER = "FLUGKÖRPER"
DROHNE = "DROHNE"
VOGEL = "VOGEL"

# Ab dieser Geschwindigkeit ist es eine ballistische Rakete.
RAKETE_AB_KMH = 2160
# Ab dieser Geschwindigkeit ist es ein Flugzeug oder Marschflugkörper – kein Vogel fliegt so schnell.
FLUGKOERPER_AB_KMH = 360
# Unter diesem Radarquerschnitt (m²) ist ein langsames Ziel ein Vogel.
VOGEL_BIS_M2 = 0.1


def klassifiziere(meldung: Radarmeldung) -> str:
    """Stuft ein Ziel nach Geschwindigkeit und Radarquerschnitt ein."""
    kmh = meldung.geschwindigkeit_kmh
    if kmh >= RAKETE_AB_KMH:
        return RAKETE
    elif kmh >= FLUGKOERPER_AB_KMH:
        return FLUGKOERPER
    elif meldung.radarquerschnitt_m2 < VOGEL_BIS_M2:
        return VOGEL
    else:
        return DROHNE
