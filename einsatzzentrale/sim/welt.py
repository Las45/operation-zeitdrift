"""Simulationskern: Flugobjekte, Radar, Abfangraketen – ohne Grafik.

Die Welt rechnet in ganzen Sekunden (ein Schritt = ein Radarscan) und ruft bei jedem
Scan den Feuerleitrechner aus dem Paket ``feuerleitung`` auf. Welche Version der
Feuerleitung verwendet wird, entscheidet ``sys.path`` (siehe sim.pruefe).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from sim import config

ZUSTAND_WARTET = "WARTET"
ZUSTAND_AKTIV = "AKTIV"
ZUSTAND_ZERSTOERT = "ZERSTÖRT"
ZUSTAND_EINSCHLAG = "EINSCHLAG"
ZUSTAND_ABGEFLOGEN = "ABGEFLOGEN"

# Radarquerschnitt in m², wie ihn das Radar meldet (frei erfunden, nur grob gestuft)
RADARQUERSCHNITT_M2 = {
    "vogel": 0.01,
    "drohne": 0.5,
    "marschflugkoerper": 0.5,
    "scud": 1.0,
    "taeuschkoerper": 1.0,
    "flugzeug": 20.0,
    "zivilflugzeug": 40.0,
}


class Zeitgeber:
    """Simulierter Hardware-Zeitgeber: zählt Ticks, das Register läuft nach 2**20 über."""

    def __init__(self) -> None:
        self.ticks_gesamt = 0

    def __call__(self) -> int:
        return self.ticks_gesamt % config.REGISTER_UMFANG

    def vorstellen(self, ticks: int) -> None:
        """Lässt die Zeit um ticks Zehntelsekunden weiterlaufen."""
        self.ticks_gesamt += ticks


@dataclass
class Pruefbild:
    """Was bei der Prüfung eines Ziels passiert ist – für die Anzeige im Simulator."""

    erfassung: tuple[float, float]  # gemessene Position beim vorigen Scan
    mitte: tuple[float, float]  # Vorhersage = Mitte des Suchfensters
    messung: tuple[float, float]  # gemessene Position jetzt
    ergebnis: str  # BESTÄTIGT, VERWORFEN oder FREUND
    t: int

    @property
    def versatz_m(self) -> float:
        return math.hypot(
            self.messung[0] - self.mitte[0], self.messung[1] - self.mitte[1]
        )

    @property
    def abweichung_zellen(self) -> int:
        """Größere der beiden Abweichungen in Radarzellen (so prüft die Feuerleitung)."""
        a = config.AUFLOESUNG_M
        return max(
            abs(round((self.messung[0] - self.mitte[0]) / a)),
            abs(round((self.messung[1] - self.mitte[1]) / a)),
        )


@dataclass
class Flugobjekt:
    """Ein Objekt im Luftraum, wie es wirklich fliegt (die Feuerleitung sieht nur Meldungen)."""

    name: str
    typ: str
    x: float
    y: float
    vx: float
    vy: float
    kennung: str | None
    erwartung: str  # "abfangen", "nicht_beschiessen" oder "egal"
    erscheint_s: int = 0
    manoever: list[tuple[int, float, float]] = field(default_factory=list)
    taeuschkoerper: bool = False
    radarquerschnitt_m2: float = 1.0
    als_vogel: bool = False  # von der Feuerleitung als Vogel eingestuft
    echo_winkel: float = 0.0
    zustand: str = ZUSTAND_WARTET
    erfasst_s: int | None = None
    erfasst_bei: tuple[float, float, float, float] | None = None  # x, y, vx, vy
    beschossen: bool = False
    erstpruefung: str | None = None
    versatz_m: float | None = None
    spur: list[tuple[float, float]] = field(default_factory=list)
    fenster: Pruefbild | None = None  # letzte Prüfung im Suchfenster

    @property
    def geschwindigkeit_ms(self) -> float:
        return math.hypot(self.vx, self.vy)

    @property
    def entfernung_m(self) -> float:
        return math.hypot(self.x, self.y)


def kurs_grad(vx: float, vy: float) -> float:
    """Kurs in Grad (0 = Nord, 90 = Ost), wie ihn das Radar meldet."""
    return math.degrees(math.atan2(vx, vy)) % 360


def kurs_text(vx: float, vy: float) -> str:
    """Kurs mit Himmelsrichtung, z. B. '270° (W)'."""
    grad = kurs_grad(vx, vy)
    richtung = ["N", "NO", "O", "SO", "S", "SW", "W", "NW"][round(grad / 45) % 8]
    return f"{grad:03.0f}° ({richtung})"


@dataclass
class Abfangrakete:
    """Eine gestartete Abfangrakete; trifft nach config.ABFANG_DAUER_S."""

    ziel: Flugobjekt
    start_s: int
    treffer_s: int
    erledigt: bool = False


@dataclass
class Protokolleintrag:
    t: int
    art: str
    text: str
    nr: int | None = None  # Index des Flugobjekts in Welt.objekte (für die Anzeige)


@dataclass
class Ergebnis:
    """Ergebnis eines Einsatzes."""

    mission: str
    seed: int
    laufzeit_h: float
    bestanden: bool
    gruende: list[str]
    objekte: list[Flugobjekt]
    protokoll: list[Protokolleintrag]
    max_versatz_m: float
    zeitfehler_s: float
    absturz: str | None = None


def _wert(spez, rng: random.Random):
    """Wählt aus einer Spezifikation: [a, b] (Zahlenbereich) oder eine Liste von Optionen."""
    if (
        isinstance(spez, list)
        and len(spez) == 2
        and all(isinstance(x, (int, float)) for x in spez)
    ):
        a, b = spez
        if isinstance(a, int) and isinstance(b, int):
            return rng.randint(a, b)
        return rng.uniform(a, b)
    return spez


def _vektor(spez, rng: random.Random) -> tuple[float, float]:
    """Ein Vektor [x, y] oder eine Liste von Vektoren, aus der zufällig gewählt wird."""
    if isinstance(spez[0], list):
        spez = rng.choice(spez)
    return float(spez[0]), float(spez[1])


def _drehen(v: tuple[float, float], vierteldrehungen: int) -> tuple[float, float]:
    x, y = v
    for _ in range(vierteldrehungen % 4):
        x, y = y, -x
    return x, y


def objekte_erzeugen(
    mission: dict, rng: random.Random, geschwindigkeit_ms: float | None = None
) -> list[Flugobjekt]:
    """Erzeugt die Flugobjekte einer Mission (mit Zufallsvarianten)."""
    # drehung: true = beliebige Vierteldrehung, Liste = nur diese (z. B. [0, 2] = Nord/Süd)
    erlaubt = mission.get("drehung", False)
    if isinstance(erlaubt, list):
        drehung = rng.choice(erlaubt)
    else:
        drehung = rng.randrange(4) if erlaubt else 0
    gemeinsam_anflug = _wert(mission.get("anflug_s", [60, 60]), rng)
    objekte = []
    for nr, spez in enumerate(mission["ziele"]):
        vx, vy = _drehen(_vektor(spez["v"], rng), drehung)
        if geschwindigkeit_ms is not None and spez.get("erwartung") == "abfangen":
            faktor = geschwindigkeit_ms / math.hypot(vx, vy)
        else:
            faktor = 1.0
        if "start" in spez:
            x, y = _drehen(_vektor(spez["start"], rng), drehung)
        else:
            anflug = _wert(spez.get("anflug_s", gemeinsam_anflug), rng)
            x, y = -vx * anflug, -vy * anflug
        kennung = spez.get("kennung")
        if isinstance(kennung, list):
            kennung = rng.choice(kennung)
        manoever = []
        for m in spez.get("manoever", []):
            mvx, mvy = _drehen(_vektor(m["v"], rng), drehung)
            manoever.append((m["nach_erfassung_s"], mvx * faktor, mvy * faktor))
        objekte.append(
            Flugobjekt(
                name=spez.get("name", f"Ziel {nr + 1}"),
                typ=spez["typ"],
                x=x,
                y=y,
                vx=vx * faktor,
                vy=vy * faktor,
                kennung=kennung,
                erwartung=spez.get("erwartung", "abfangen"),
                erscheint_s=spez.get("erscheint_s", 0),
                manoever=manoever,
                taeuschkoerper=spez.get("taeuschkoerper", False),
                radarquerschnitt_m2=spez.get(
                    "radarquerschnitt_m2", RADARQUERSCHNITT_M2.get(spez["typ"], 1.0)
                ),
            )
        )
    return objekte


def schutzobjekte_erzeugen(mission: dict) -> list[tuple[str, float, float]]:
    """Schutzobjekte der Mission (außer der Batterie selbst) als (Name, x, y)."""
    return [
        (s.get("name", "Schutzobjekt"), float(s["pos"][0]), float(s["pos"][1]))
        for s in mission.get("schutzobjekte", [])
    ]


class Welt:
    """Eine laufende Mission: Luftraum + Batterie mit Feuerleitrechner."""

    def __init__(
        self,
        mission: dict,
        seed: int,
        laufzeit_h: float | None = None,
        geschwindigkeit_ms: float | None = None,
    ) -> None:
        from feuerleitung.feuerleitrechner import Feuerleitrechner
        from feuerleitung.systemzeit import Systemuhr

        self.mission = mission
        self.seed = seed
        self.rng = random.Random(seed)
        self.objekte = objekte_erzeugen(mission, self.rng, geschwindigkeit_ms)
        self.raketen: list[Abfangrakete] = []
        self.protokoll: list[Protokolleintrag] = []
        self.t = 0
        self._ende_seit = 0
        self.letzte_ereignisse: list = []
        self.gemessen: list[tuple[int, float, float]] = []  # (Objekt-Nr., x_m, y_m) des Scans
        # Nur für die Anzeige im Simulator: Range Gate bei jedem Scan neu rechnen
        self.kontrollrechnung = False
        self.kontrollen: list[tuple[int, Pruefbild, str]] = []  # (Objekt-Nr., Bild, Track-Status)
        self.fenster: dict[int, tuple[float, float, str]] = {}

        self.zeitgeber = Zeitgeber()
        self.start_ticks = self._start_ticks(laufzeit_h)
        self.laufzeit_h = self.start_ticks / 36_000
        self.uhr = Systemuhr(self.zeitgeber)
        # Batterie läuft seit dem Einschalten; die Uhr wird regelmäßig gelesen.
        stunde = 36_000
        while self.zeitgeber.ticks_gesamt + stunde < self.start_ticks:
            self.zeitgeber.vorstellen(stunde)
            self.uhr.ticks()
        self.zeitgeber.vorstellen(self.start_ticks - self.zeitgeber.ticks_gesamt)
        from feuerleitung.meldung import Punkt

        self.schutzobjekte = schutzobjekte_erzeugen(mission)
        self.rechner = Feuerleitrechner(
            self.uhr, mission.get("raketen", 4), [Punkt(x, y) for _, x, y in self.schutzobjekte]
        )
        self.radar_reichweite_m = mission.get("radar_reichweite_m", 30_000)

    def _start_ticks(self, laufzeit_h: float | None) -> int:
        if laufzeit_h is not None:
            return round(laufzeit_h * 36_000)
        if "laufzeit_vor_ueberlauf_ticks" in self.mission:
            vorher = _wert(self.mission["laufzeit_vor_ueberlauf_ticks"], self.rng)
            return config.REGISTER_UMFANG - vorher
        return round(
            _wert(self.mission.get("laufzeit_h", [0.5, 2.0]), self.rng) * 36_000
        )

    # ------------------------------------------------------------------ Ablauf

    @property
    def fertig(self) -> bool:
        """True, wenn alle abzufangenden Ziele entschieden sind und keine Rakete mehr fliegt."""
        if self.t >= config.MAX_EINSATZDAUER_S:
            return True
        offen = [
            o
            for o in self.objekte
            if o.erwartung == "abfangen"
            and o.zustand in (ZUSTAND_WARTET, ZUSTAND_AKTIV)
        ]
        fliegend = [r for r in self.raketen if not r.erledigt]
        return not offen and not fliegend and self._ende_seit >= config.NACHLAUF_S

    def schritt(self) -> None:
        """Ein Radarscan und eine Sekunde Flugzeit."""
        from feuerleitung.meldung import Radarmeldung

        for o in self.objekte:
            if o.zustand == ZUSTAND_WARTET and self.t >= o.erscheint_s:
                o.zustand = ZUSTAND_AKTIV

        meldungen = []
        herkunft: dict[tuple[float, float], Flugobjekt] = {}
        self.gemessen = []
        for nr, o in enumerate(self.objekte):
            if o.zustand != ZUSTAND_AKTIV or o.entfernung_m > self.radar_reichweite_m:
                continue
            a = config.AUFLOESUNG_M
            x, y = o.x, o.y
            if o.taeuschkoerper:
                # Täuschkörper erzeugen Echos, die um die eigentliche Bahn herumspringen –
                # jedes Mal ungefähr auf die Gegenseite des vorigen Echos.
                winkel = o.echo_winkel + math.pi + self.rng.uniform(-0.6, 0.6)
                o.echo_winkel = winkel
                sprung = self.rng.uniform(400, 800)
                x += sprung * math.cos(winkel)
                y += sprung * math.sin(winkel)
            m = Radarmeldung(
                x_m=round(x / a) * a,
                y_m=round(y / a) * a,
                geschwindigkeit_kmh=o.geschwindigkeit_ms * 3.6,
                kurs_grad=math.degrees(math.atan2(o.vx, o.vy)) % 360,
                kennung=o.kennung,
                zeit_s=self.zeitgeber.ticks_gesamt / 10,  # eigene, genaue Uhr des Radars
                radarquerschnitt_m2=o.radarquerschnitt_m2,
            )
            meldungen.append(m)
            herkunft[(m.x_m, m.y_m)] = o
            self.gemessen.append((nr, m.x_m, m.y_m))
            if o.erfasst_s is None:
                o.erfasst_s = self.t
                o.erfasst_bei = (o.x, o.y, o.vx, o.vy)

        ereignisse = self.rechner.scan(meldungen)
        self.letzte_ereignisse = ereignisse
        self._ereignisse_verarbeiten(ereignisse, herkunft)
        if self.kontrollrechnung:
            self._kontrollieren(ereignisse, herkunft)

        # Eine Sekunde vergeht.
        self.zeitgeber.vorstellen(config.TICKS_PRO_SCAN)
        for o in self.objekte:
            if o.zustand != ZUSTAND_AKTIV:
                continue
            if o.erfasst_s is not None:
                for nach, mvx, mvy in o.manoever:
                    if self.t - o.erfasst_s == nach:
                        o.vx, o.vy = mvx, mvy
            o.spur.append((o.x, o.y))
            o.x += o.vx * config.SCAN_INTERVALL_S
            o.y += o.vy * config.SCAN_INTERVALL_S
        self.t += config.SCAN_INTERVALL_S

        for r in self.raketen:
            if not r.erledigt and self.t >= r.treffer_s:
                r.erledigt = True
                if r.ziel.zustand == ZUSTAND_AKTIV:
                    r.ziel.zustand = ZUSTAND_ZERSTOERT
                    self._log("TREFFER", f"{r.ziel.name} abgefangen", r.ziel)
        for o in self.objekte:
            if o.zustand != ZUSTAND_AKTIV:
                continue
            getroffen = next(
                (
                    name
                    for name, sx, sy in self.schutzobjekte
                    if math.hypot(o.x - sx, o.y - sy) <= config.SCHUTZZONE_M
                ),
                None,
            )
            if o.typ == "vogel":
                pass  # Vögel fliegen weiter
            elif o.entfernung_m <= config.SCHUTZZONE_M:
                o.zustand = ZUSTAND_EINSCHLAG
                self._log("EINSCHLAG", f"{o.name} schlägt ein", o)
            elif getroffen:
                o.zustand = ZUSTAND_EINSCHLAG
                self._log("EINSCHLAG", f"{o.name} schlägt im {getroffen} ein", o)
            elif (
                o.entfernung_m > self.radar_reichweite_m + 5_000
                and o.x * o.vx + o.y * o.vy > 0  # entfernt sich (Anflug von außen zählt nicht)
            ):
                o.zustand = ZUSTAND_ABGEFLOGEN

        offen = [
            o
            for o in self.objekte
            if o.erwartung == "abfangen"
            and o.zustand in (ZUSTAND_WARTET, ZUSTAND_AKTIV)
        ]
        if offen or any(not r.erledigt for r in self.raketen):
            self._ende_seit = 0
        else:
            self._ende_seit += 1

    def _ereignisse_verarbeiten(self, ereignisse, herkunft) -> None:
        tracks = self.rechner.tracker.tracks
        self.fenster = {}
        for e in ereignisse:
            track = tracks.get(e.track_id)
            objekt = None
            if track is not None:
                objekt = herkunft.get((track.letzte.x_m, track.letzte.y_m))
            name = objekt.name if objekt else f"Track {e.track_id}"
            if e.art in ("BESTÄTIGT", "VERWORFEN", "FREUND"):
                if e.fenster_mitte is not None:
                    self.fenster[e.track_id] = (
                        e.fenster_mitte.x_m,
                        e.fenster_mitte.y_m,
                        e.art,
                    )
                if objekt is not None and e.fenster_mitte is not None:
                    erfassung = track.spur[-2] if len(track.spur) >= 2 else track.letzte
                    objekt.fenster = Pruefbild(
                        erfassung=(erfassung.x_m, erfassung.y_m),
                        mitte=(e.fenster_mitte.x_m, e.fenster_mitte.y_m),
                        messung=(track.letzte.x_m, track.letzte.y_m),
                        ergebnis=e.art,
                        t=self.t,
                    )
                if objekt is not None and objekt.erstpruefung is None:
                    objekt.erstpruefung = e.art
                    objekt.versatz_m = e.versatz_m
                text = {
                    "BESTÄTIGT": "ZIEL BESTÄTIGT",
                    "VERWORFEN": "ZIEL VERWORFEN",
                    "FREUND": "FREUND – NICHT BEKÄMPFEN",
                }[e.art]
                self._log(e.art, f"{name}: {text} (Versatz {e.versatz_m:.0f} m)", objekt)
            elif e.art == "START":
                if objekt is None:
                    self._log("START", f"Abfangrakete auf {name} (kein Objekt dort)")
                    continue
                objekt.beschossen = True
                self.raketen.append(
                    Abfangrakete(objekt, self.t, self.t + config.ABFANG_DAUER_S)
                )
                self._log("START", f"Abfangrakete auf {name}", objekt)
            elif e.art == "ÜBERGEBEN":
                self._log("ÜBERGEBEN", f"{name} an Nachbarbatterie übergeben", objekt)
            elif e.art == "ERFASST":
                self._log("ERFASST", f"{name} erfasst (Track {e.track_id})", objekt)
            elif e.art == "KURSWECHSEL":
                self._log("KURSWECHSEL", f"{name}: Kurswechsel", objekt)
            elif e.art == "VOGEL":
                if objekt is not None:
                    objekt.als_vogel = True
                self._log("VOGEL", f"{name}: als VOGEL eingestuft – wird nicht bekämpft", objekt)

    def _kontrollieren(self, ereignisse, herkunft) -> None:
        """Rechnet für jeden Track das Range Gate neu – auch nach Bestätigen oder Verwerfen.

        Nur für die Anzeige: Die Feuerleitung entscheidet beim ersten Vergleich, daran ändert
        das nichts. Gerechnet wird mit suchfenster aus src/ und mit den Zeitstempeln der
        Meldungen (die Uhr wird nicht extra gelesen).
        """
        from feuerleitung import suchfenster

        self.kontrollen = []
        geprueft = {
            e.track_id for e in ereignisse if e.art in ("BESTÄTIGT", "VERWORFEN", "FREUND")
        }
        for track in list(self.rechner.tracker.tracks.values()):
            if track.track_id in geprueft or track.status == "NEU" or len(track.spur) < 2:
                continue
            objekt = herkunft.get((track.letzte.x_m, track.letzte.y_m))
            if objekt is None:
                continue
            erfassung, messung = track.spur[-2], track.spur[-1]
            try:
                mitte = suchfenster.vorhersage(erfassung, messung.ticks)
                im = suchfenster.im_fenster(messung.position, mitte)
            except Exception:  # Schülercode: dann eben keine Kontrollrechnung
                continue
            nr = next(i for i, o in enumerate(self.objekte) if o is objekt)
            bild = Pruefbild(
                erfassung=(erfassung.x_m, erfassung.y_m),
                mitte=(mitte.x_m, mitte.y_m),
                messung=(messung.x_m, messung.y_m),
                ergebnis="IM GATE" if im else "DANEBEN",
                t=self.t,
            )
            self.kontrollen.append((nr, bild, track.status))

    def _log(self, art: str, text: str, objekt: Flugobjekt | None = None) -> None:
        nr = next((i for i, o in enumerate(self.objekte) if o is objekt), None)
        self.protokoll.append(Protokolleintrag(self.t, art, text, nr))

    # ---------------------------------------------------------------- Auswertung

    def zeitfehler_s(self) -> float:
        """Wie weit die Systemzeit der Batterie von der wahren Laufzeit abweicht."""
        from feuerleitung import systemzeit

        return self.zeitgeber.ticks_gesamt / 10 - systemzeit.ticks_zu_sekunden(
            self.uhr.ticks()
        )

    def ergebnis(self) -> Ergebnis:
        gruende = []
        for o in self.objekte:
            if o.erwartung == "abfangen" and o.zustand != ZUSTAND_ZERSTOERT:
                if o.zustand == ZUSTAND_EINSCHLAG:
                    gruende.append(f"{o.name} ist eingeschlagen")
                else:
                    gruende.append(f"{o.name} wurde nicht abgefangen")
            if o.erwartung == "nicht_beschiessen" and o.beschossen:
                gruende.append(f"Abfangrakete auf {o.name} gestartet!")
        versaetze = [o.versatz_m for o in self.objekte if o.versatz_m is not None]
        return Ergebnis(
            mission=self.mission.get("id", "?"),
            seed=self.seed,
            laufzeit_h=self.laufzeit_h,
            bestanden=not gruende,
            gruende=gruende,
            objekte=self.objekte,
            protokoll=self.protokoll,
            max_versatz_m=max(versaetze, default=0.0),
            zeitfehler_s=self.zeitfehler_s(),
        )


def einsatz(
    mission: dict,
    seed: int,
    laufzeit_h: float | None = None,
    geschwindigkeit_ms: float | None = None,
) -> Ergebnis:
    """Spielt eine Mission headless komplett durch."""
    welt = Welt(mission, seed, laufzeit_h, geschwindigkeit_ms)
    while not welt.fertig:
        welt.schritt()
    return welt.ergebnis()
