"""Tracks: Spuren einzelner Ziele über mehrere Radarscans."""

import math

from feuerleitung.meldung import Radarmeldung
from feuerleitung.parameter import KURSWECHSEL_GRAD, ZUORDNUNGSRADIUS_M

NEU = "NEU"
BESTAETIGT = "BESTÄTIGT"
VERWORFEN = "VERWORFEN"
UEBERGEBEN = "ÜBERGEBEN"


def abstand_m(a: Radarmeldung, b: Radarmeldung) -> float:
    """Abstand zweier Meldungen in Metern."""
    return math.hypot(a.x_m - b.x_m, a.y_m - b.y_m)


def kursdifferenz_grad(a: float, b: float) -> float:
    """Kleinster Winkel zwischen zwei Kursen (0 … 180°)."""
    d = abs(a - b) % 360
    return min(d, 360 - d)


class Track:
    """Die Spur eines Ziels: alle Meldungen seit der Erfassung (bzw. seit dem letzten Kurswechsel)."""

    def __init__(self, track_id: int, meldung: Radarmeldung) -> None:
        self.track_id = track_id
        self.spur: list[Radarmeldung] = [meldung]
        self.letzte = meldung  # jüngste Meldung, für die Zuordnung beim nächsten Scan
        self.status = NEU
        self.rakete_gestartet = False

    def neue_meldung(self, meldung: Radarmeldung) -> None:
        """Hängt eine Meldung an die Spur an."""
        self.spur.append(meldung)
        self.letzte = meldung

    def spur_neu_beginnen(
        self, meldung: Radarmeldung, spur: list[Radarmeldung] | None = None
        ) -> None:
        """Beginnt nach einem Kurswechsel eine neue Spur (optional mit vorhandenen Meldungen)."""
        if spur is None:
            spur = []
        spur.append(meldung)
        self.spur = spur
        self.letzte = meldung
        if self.status != UEBERGEBEN and not self.rakete_gestartet:
            self.status = NEU


class Tracker:
    """Verwaltet alle Tracks und ordnet ihnen die Meldungen jedes Scans zu."""

    def __init__(self) -> None:
        self.tracks: dict[int, Track] = {}
        self._naechste_id = 1

    def _neue_id(self) -> int:
        nummer = self._naechste_id
        self._naechste_id += 1
        return nummer

    def zuordnen(self, meldungen: list[Radarmeldung]) -> list[tuple[str, int]]:
        """Ordnet die Meldungen eines Scans den Tracks zu.

        Jede Meldung geht an den nächstgelegenen Track (höchstens ZUORDNUNGSRADIUS_M
        entfernt). Meldungen ohne Track eröffnen einen neuen Track, Tracks ohne Meldung
        werden gelöscht. Liefert Ereignisse als (Art, Track-ID).
        """
        ereignisse: list[tuple[str, int]] = []
        paare = sorted(
            (abstand_m(track.letzte, meldung), track_id, i)
            for track_id, track in self.tracks.items()
            for i, meldung in enumerate(meldungen)
            if abstand_m(track.letzte, meldung) <= ZUORDNUNGSRADIUS_M
        )
        vergebene_tracks: set[int] = set()
        vergebene_meldungen: set[int] = set()
        for _, track_id, i in paare:
            if track_id in vergebene_tracks or i in vergebene_meldungen:
                continue
            vergebene_tracks.add(track_id)
            vergebene_meldungen.add(i)
            track = self.tracks[track_id]
            meldung = meldungen[i]
            if (
                kursdifferenz_grad(track.letzte.kurs_grad, meldung.kurs_grad)
                > KURSWECHSEL_GRAD
            ):
                track.spur_neu_beginnen(meldung)
                ereignisse.append(("KURSWECHSEL", track_id))
            else:
                track.neue_meldung(meldung)

        for track_id in list(self.tracks):
            if track_id not in vergebene_tracks:
                del self.tracks[track_id]
                ereignisse.append(("VERLOREN", track_id))

        for i, meldung in enumerate(meldungen):
            if i not in vergebene_meldungen:
                track_id = self._neue_id()
                self.tracks[track_id] = Track(track_id, meldung)
                ereignisse.append(("ERFASST", track_id))
        return ereignisse
