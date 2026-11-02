"""Der Feuerleitrechner: wird einmal pro Radarscan aufgerufen."""

import math
from dataclasses import dataclass, replace

from feuerleitung import kennung, klassifizierung, mehrziel, suchfenster, tracking
from feuerleitung.meldung import Punkt, Radarmeldung
from feuerleitung.parameter import EINSATZREICHWEITE_M
from feuerleitung.systemzeit import Systemuhr


@dataclass
class Ereignis:
    """Etwas, das bei einem Scan passiert ist (für Anzeige und Einsatzprotokoll)."""

    art: str
    track_id: int
    fenster_mitte: Punkt | None = None
    versatz_m: float | None = None


class Feuerleitrechner:
    """Verarbeitet die Radarmeldungen und entscheidet über Abfangstarts.

    Ablauf pro Scan:
        1. Meldungen mit der Systemzeit stempeln und den Tracks zuordnen.
        2. Neue Tracks prüfen: liegt die zweite Meldung im Suchfenster? → BESTÄTIGT,
           sonst VERWORFEN (Fehlalarm, wird nicht bekämpft).
        3. Bestätigte Feinde in Einsatzreichweite – außer Vögeln – nach Priorität mit Raketen
           bekämpfen. Ziele, für die keine Rakete frei ist, gehen an die Nachbarbatterie.

    schutzobjekte: Punkte, die die Batterie außer sich selbst schützt (z. B. ein Feldlager).
    """

    def __init__(
        self, uhr: Systemuhr, raketen: int = 4, schutzobjekte: list[Punkt] | None = None
    ) -> None:
        self.uhr = uhr
        self.tracker = tracking.Tracker()
        self.startgeraet = mehrziel.Startgeraet(raketen)
        self.schutzobjekte = list(schutzobjekte or [])
        self._voegel: set[int] = set()

    def scan(self, meldungen: list[Radarmeldung]) -> list[Ereignis]:
        """Verarbeitet die Meldungen eines Radarscans."""
        jetzt = self.uhr.ticks()
        gestempelt = [replace(m, ticks=jetzt) for m in meldungen]
        ereignisse = [
            Ereignis(art, track_id)
            for art, track_id in self.tracker.zuordnen(gestempelt)
        ]
        tracks = list(self.tracker.tracks.values())

        for track in tracks:
            if track.status == tracking.NEU and len(track.spur) >= 2:
                ereignisse.append(self._bestaetigen(track))

        bereit = []
        for t in tracks:
            if (
                t.status != tracking.BESTAETIGT
                or t.rakete_gestartet
                or not kennung.ist_feind(t.letzte.kennung)
                or mehrziel.entfernung_m(t.letzte) > EINSATZREICHWEITE_M
            ):
                continue
            if klassifizierung.klassifiziere(t.letzte) == klassifizierung.VOGEL:
                if t.track_id not in self._voegel:
                    self._voegel.add(t.track_id)
                    ereignisse.append(Ereignis("VOGEL", t.track_id))
                continue
            bereit.append(t)
        ohne_rakete = mehrziel.zuweisen(
            mehrziel.priorisiere(bereit, self.schutzobjekte), self.startgeraet
        )
        for track in bereit:
            if track.rakete_gestartet:
                ereignisse.append(Ereignis("START", track.track_id))
        for track in ohne_rakete:
            track.status = tracking.UEBERGEBEN
            ereignisse.append(Ereignis("ÜBERGEBEN", track.track_id))
        return ereignisse

    def _bestaetigen(self, track: tracking.Track) -> Ereignis:
        erfassung, messung = track.spur[-2], track.spur[-1]
        mitte = suchfenster.vorhersage(erfassung, messung.ticks)
        versatz = math.hypot(messung.x_m - mitte.x_m, messung.y_m - mitte.y_m)
        if suchfenster.im_fenster(messung.position, mitte):
            track.status = tracking.BESTAETIGT
            art = "BESTÄTIGT"
            if not kennung.ist_feind(messung.kennung):
                art = "FREUND"
        else:
            track.status = tracking.VERWORFEN
            art = "VERWORFEN"
        return Ereignis(art, track.track_id, mitte, versatz)
