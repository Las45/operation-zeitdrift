"""Radar-Simulator (Pygame) mit Einsatzzentrale: Missionen fliegen, Lagekarte, Tests, Hinweise,
Abschlussbericht – alles in einem Fenster (Doppelklick auf ``Einsatzzentrale.bat``).

Aufruf im Ordner einsatzzentrale/:

    python -m sim.radar_sim                     Einsatzzentrale
    python -m sim.radar_sim --mission 3         Mission 3 direkt
    python -m sim.radar_sim --demo              Lehrkraft-Demo (Mission 1, fehlerhafte Software)
    python -m sim.radar_sim --loesung           mit der Lösungsversion (nur Lehrkraftpaket)

Tasten: ENTER Start/Weiter · LEERTASTE Pause/Weiter · +/- Tempo · A Analyse an/aus
        V Lautstärke · R Anzeigebereich (beides und „Analyse an/aus“ in .einsatz/einstellungen.json)
        N Notebook öffnen · L Lagekarte · M Missionsmenü · ESC zurück
Mission 11: 0 / 8 / 2 / 1 = Laufzeit 0 h / 8 h / 20 h / 100 h · D / F / S = Drohne / Flugzeug / Scud

Ablauf am Radar: Der Strahl dreht sich einmal pro Scan (1 s Einsatzzeit). Überstreicht er ein
Ziel, erscheint dort ein Echo (Erfassung). Die Feuerleitung sagt voraus, wo das Ziel beim
nächsten Umlauf sein muss, und zeichnet dort das Range Gate. Beim nächsten Überstreichen wird
verglichen: Ziel im Gate → bestätigt, klassifiziert, Abfangrakete. Nicht im Gate → Fehlalarm,
der Track wird gelöscht (wie 1991 in Dhahran). Die Welt rechnet dafür zwei Scans voraus.

R ändert den Anzeigebereich (sieht über die Radarreichweite hinaus – dort fliegen die Ziele
herein, das Radar sieht sie aber erst innerhalb seiner Reichweite).

Analyse: Wird ein Ziel zum ersten Mal geprüft, hält das Radar an, zoomt auf die Stelle und
zeigt Erfassung, Vorhersage (Suchfenster) und Messung – und warum das Ziel bestätigt oder
verworfen wird.
"""

from __future__ import annotations

import argparse
import bisect
import importlib
import json
import math
import os
import random
import sys
import traceback
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame  # noqa: E402

from sim import config  # noqa: E402
from sim import einsatzzentrale as ez  # noqa: E402
from sim.welt import kurs_text  # noqa: E402
from zentrale.daten import bug_kennung  # noqa: E402

WURZEL = Path(__file__).resolve().parents[2]
BREITE, HOEHE = 1200, 780
RADAR_MITTE = (390, 400)
RADAR_RADIUS = 360
RADAR_FLAECHE = pygame.Rect(10, 30, 760, 730)
PANEL_X = 790
FENSTER_ZELLEN = 5  # muss zu feuerleitung.parameter passen

SCHWARZ = (0, 0, 0)
GRUEN = (90, 255, 140)
GRUEN_DUNKEL = (20, 90, 45)
GRUEN_MITTEL = (40, 160, 80)
ORANGE = (255, 150, 40)
ROT = (255, 70, 60)
BLAU = (90, 190, 255)
GRAU = (110, 130, 115)
WEISS = (230, 255, 235)

LAUFZEITEN = {pygame.K_0: 0.0, pygame.K_8: 8.0, pygame.K_2: 20.0, pygame.K_1: 100.0}
ZIELTYPEN = {
    pygame.K_d: ("Drohne", 50.0),
    pygame.K_f: ("Flugzeug", 250.0),
    pygame.K_s: ("Scud", None),
}

STRAHL_SCHRITT_S = 1.6  # Dauer von Schritt 1 und 2 der Strahlansicht
ANALYSE_HALTEN_S = 20.0
RANGE_GATE_M = 125  # halbe Länge des Range Gates (= 5 Zellen à 25 m)
LAUTSTAERKEN = [0.0, 0.25, 0.5, 0.75, 1.0]
ANZEIGE_FAKTOREN = [1.0, 1.25, 1.5, 2.0]  # Anzeigebereich = Radarreichweite × Faktor
KLASSIFIZIERUNG_S = 0.15  # nach der Bestätigung: Klassifizierung …
START_S = 0.3  # … und dann der Start der Abfangrakete (nur Anzeige)
EINSTELLUNGEN = WURZEL / "einsatzzentrale" / ".einsatz" / "einstellungen.json"


def _fortschritt() -> dict:
    pfad = WURZEL / "einsatzzentrale" / ".einsatz" / "fortschritt.json"
    try:
        return json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _einstellungen() -> dict:
    """Lautstärke und Analyse an/aus vom letzten Mal."""
    try:
        return json.loads(EINSTELLUNGEN.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


class Simulator:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        pygame.init()
        self.bild = pygame.display.set_mode((BREITE, HOEHE))
        pygame.display.set_caption("Operation Zeitdrift – Einsatzzentrale")
        self.uhr = pygame.time.Clock()
        mono = "couriernew,consolas,dejavusansmono,monospace"
        self.schrift = pygame.font.SysFont(mono, 16)
        self.schrift_fett = pygame.font.SysFont(mono, 16, bold=True)
        self.schrift_klein = pygame.font.SysFont(mono, 13)
        self.schrift_gross = pygame.font.SysFont(mono, 30, bold=True)
        self.schrift_titel = pygame.font.SysFont("arialblack,arial", 44, bold=True)
        self.nachleuchten = pygame.Surface((BREITE, HOEHE), pygame.SRCALPHA)
        self.klaenge = self._klaenge_laden()
        einstellungen = _einstellungen()
        self.lautstaerke = float(einstellungen.get("lautstaerke", 0.75))
        self.anzeige_faktor = float(einstellungen.get("anzeige_faktor", 1.25))

        from sim import missionen

        self.missionen = [missionen.laden(n) for n in range(1, 12)]
        self.geheim = missionen.laden("letzte_schicht")
        self.fortschritt = _fortschritt()
        self.auswahl = 0
        self.zentrale_auswahl = 0
        self.zustand = "ZENTRALE"
        self.konsole: ez.Konsole | None = None
        self.konsole_oben: int | None = None  # None = folgt dem Ende der Ausgabe
        self.konsole_max = 0
        self.eingabe: dict | None = None
        self.frage: dict | None = None
        self.meldung: list | None = None  # [Text, Restzeit in s]
        self.mission: dict | None = None
        self.welt = None
        self.laufzeit_h: float | None = args.laufzeit_h
        self.geschwindigkeit: float | None = args.geschwindigkeit
        self.zieltyp_name: str | None = None
        self.seed = args.seed if args.seed is not None else random.randrange(1_000_000)
        self.sweep = 0.0
        self.tempo = 1.0
        # Anzeige des Einsatzes: Zeit T in Einsatzsekunden (ein Strahlumlauf pro Sekunde),
        # Positionen je Scan, vorgemerkte Ereignisse je Ziel und was davon schon zu sehen ist.
        self.T = 0.0
        self.T_gezeichnet = 0.0
        self.hist: dict[int, dict[int, tuple]] = {}
        self.vormerkungen: dict[int, list] = {}
        self.allgemein: list = []
        self.anzeige: dict[int, dict] = {}
        self.nummer: dict[int, int] = {}
        self.blips: list[list] = []
        self.pause = False
        self.zeit_im_zustand = 0.0
        self.partikel: list[list] = []
        self.wackeln = 0.0
        self.blitz = 0.0
        self.funk: list[tuple[str, tuple, float]] = []
        self.protokoll_index = 0
        self.absturz: str | None = None
        self.ende_zeit = None
        self.zeitfehler = 0.0
        self.briefing_zeichen = 0.0
        self.zustaende_vorher: dict[int, str] = {}
        self.analyse_an = not args.ohne_analyse and einstellungen.get("analyse", True)
        self.analyse: dict | None = None
        self.analysiert: set[int] = set()
        self.massstab = 1.0  # Bildpunkte pro Meter

        if args.demo:
            self._mission_waehlen(self.missionen[0])
        elif args.mission:
            kennung = str(args.mission)
            if kennung in ("geheim", "letzte_schicht", "10"):
                self._mission_waehlen(self.geheim)
            else:
                self._mission_waehlen(self.missionen[int(kennung) - 1])

    # ------------------------------------------------------------------ Klang

    def _klaenge_laden(self) -> dict:
        try:
            pygame.mixer.init(44_100, -16, 2)
            from sim import klang

            return {
                name: pygame.sndarray.make_sound(klang.als_int16_stereo(fn()))
                for name, fn in [
                    ("alarm", klang.alarm),
                    ("ping", klang.ping),
                    ("start", klang.start),
                    ("explosion", klang.explosion),
                    ("tippen", klang.tippen),
                ]
            }
        except Exception:  # kein Audiogerät → stumm weiter
            return {}

    def _spiele(self, name: str) -> None:
        if name in self.klaenge and not self.args.stumm and self.lautstaerke > 0:
            self.klaenge[name].set_volume(self.lautstaerke)
            self.klaenge[name].play()

    def _lautstaerke_text(self) -> str:
        if self.args.stumm or not self.klaenge:
            return "Lautstärke aus (kein Ton)"
        balken = "#" * round(self.lautstaerke * 4) + "-" * (4 - round(self.lautstaerke * 4))
        return f"Lautstärke [{balken}] {self.lautstaerke:.0%}"

    def _lautstaerke_wechseln(self) -> None:
        stufe = min(range(len(LAUTSTAERKEN)), key=lambda i: abs(LAUTSTAERKEN[i] - self.lautstaerke))
        self.lautstaerke = LAUTSTAERKEN[(stufe + 1) % len(LAUTSTAERKEN)]
        self._einstellungen_speichern()
        self._melden(self._lautstaerke_text() + "  (V = ändern)")
        self._spiele("ping")

    def _anzeigebereich_wechseln(self) -> None:
        i = ANZEIGE_FAKTOREN.index(self.anzeige_faktor) if self.anzeige_faktor in ANZEIGE_FAKTOREN else 0
        self.anzeige_faktor = ANZEIGE_FAKTOREN[(i + 1) % len(ANZEIGE_FAKTOREN)]
        self._einstellungen_speichern()
        text = f"Anzeigebereich ×{self.anzeige_faktor:g} der Radarreichweite  (R = ändern)"
        if self.welt is not None:
            self.massstab = RADAR_RADIUS / (self.welt.radar_reichweite_m * self.anzeige_faktor)
            self.nachleuchten.fill((0, 0, 0, 0))
            text += f" – das Radar sieht nur bis {self.welt.radar_reichweite_m / 1000:g} km"
        self._melden(text)

    def _einstellungen_speichern(self) -> None:
        try:
            EINSTELLUNGEN.parent.mkdir(exist_ok=True)
            EINSTELLUNGEN.write_text(
                json.dumps(
                    {
                        "lautstaerke": self.lautstaerke,
                        "analyse": self.analyse_an,
                        "anzeige_faktor": self.anzeige_faktor,
                    }
                ),
                encoding="utf-8",
            )
        except OSError:
            pass  # Einstellungen sind Komfort – ohne Speichern geht es auch

    # ------------------------------------------------------------------ Ablauf

    def _freigeschaltet(self, nr: int) -> bool:
        if self.args.alle or self.args.loesung or self.args.demo:
            return True
        bestanden = self.fortschritt.get("missionen_bestanden", {})
        return nr <= 1 or str(nr - 1) in bestanden

    def _mission_waehlen(self, mission: dict) -> None:
        self.mission = mission
        self.zustand = "BRIEFING"
        self.zeit_im_zustand = 0.0
        self.briefing_zeichen = 0.0

    def _einsatz_starten(self) -> None:
        from sim.welt import Welt

        # Das Fenster bleibt offen, während im Code repariert wird → Feuerleitung frisch laden
        for name in [n for n in sys.modules if n.split(".")[0] == "feuerleitung"]:
            del sys.modules[name]
        importlib.invalidate_caches()
        self.absturz = None
        try:
            self.welt = Welt(
                self.mission, self.seed, self.laufzeit_h, self.geschwindigkeit
            )
        except Exception:
            self.absturz = traceback.format_exc()
            self.zustand = "ENDE"
            return
        w = self.welt
        self.massstab = RADAR_RADIUS / (w.radar_reichweite_m * self.anzeige_faktor)

        def dauer_fuer(o) -> float:
            """Sekunden bis zur Batterie – bei Zielen von außen bis kurz nach dem Radarrand."""
            v = max(o.geschwindigkeit_ms, 1)
            if o.entfernung_m > w.radar_reichweite_m:  # entschieden wird gleich nach dem Einflug
                return min(o.entfernung_m / v, (o.entfernung_m - w.radar_reichweite_m) / v + 60)
            return o.entfernung_m / v

        dauer = max(dauer_fuer(o) for o in w.objekte)
        self.tempo = min(6.0, max(1.0, dauer / 45))
        self.T = 0.0
        self.T_gezeichnet = 0.0
        self.sweep = 0.0
        self.hist = {i: {} for i in range(len(w.objekte))}
        self.vormerkungen = {i: [] for i in range(len(w.objekte))}
        self.allgemein = []
        self.anzeige = {
            i: {
                "zustand": "WARTET",
                "erstpruefung": None,
                "fenster": None,
                "gate": None,  # (Bild, Track-Status) – Vorhersage für den nächsten Umlauf
                "urteil": None,  # (Bild, Track-Status, sichtbar bis T)
            }
            for i in range(len(w.objekte))
        }
        self.nummer = {id(o): i for i, o in enumerate(w.objekte)}
        w.kontrollrechnung = True  # Range Gate bei jedem Umlauf (nur Anzeige)
        self.blips = []
        self.nachleuchten.fill((0, 0, 0, 0))
        self.partikel.clear()
        self.funk.clear()
        self.protokoll_index = 0
        self.ende_zeit = None
        self.zustaende_vorher = {}
        self.zeitfehler = 0.0
        self.analyse = None
        self.analysiert = set()
        self.pause = False
        self.zustand = "COUNTDOWN"
        self.zeit_im_zustand = 0.0
        self._spiele("alarm")
        self._welt_voraus()

    def _welt_voraus(self) -> None:
        """Die Welt rechnet zwei Scans voraus: So steht das Range Gate schon nach der Erfassung fest."""
        while (
            self.zustand in ("COUNTDOWN", "EINSATZ")
            and not self.welt.fertig
            and self.welt.t < int(self.T) + 2
        ):
            self._schritt()

    def _schritt(self) -> None:
        """Ein Scan der Welt. Gezeigt wird er erst, wenn der Strahl das jeweilige Ziel überstreicht."""
        w = self.welt
        k = w.t
        vorher = [o.zustand for o in w.objekte]
        for i, o in enumerate(w.objekte):
            self.hist[i][k] = (o.x, o.y, o.vx, o.vy)
        try:
            w.schritt()
            self.zeitfehler = w.zeitfehler_s()
        except Exception:
            self.absturz = traceback.format_exc()
            self.zustand = "ENDE"
            return
        for i, o in enumerate(w.objekte):
            self.hist[i][k + 1] = (o.x, o.y, o.vx, o.vy)
            if o.zustand != vorher[i]:
                # Erscheinen gehört zum Scan, Treffer/Einschlag zum Flug danach
                self._vormerken(i, k if o.zustand == "AKTIV" else k + 1, "zustand", o.zustand)
        for i, x, y in w.gemessen:
            self._vormerken(i, k, "echo", (x, y))
        for i, o in enumerate(w.objekte):
            if o.fenster and o.fenster.t == k:
                # Das Gate wird schon beim vorigen Umlauf (Erfassung) gezeichnet
                self._vormerken(i, k - 1, "gate", (o.fenster, None))
                self._vormerken(i, k, "urteil", (o.fenster, None))
        for i, bild, status in w.kontrollen:
            self._vormerken(i, k - 1, "gate", (bild, status))
            self._vormerken(i, k, "urteil", (bild, status))
        for e in w.protokoll[self.protokoll_index :]:
            zeit = e.t + (START_S if e.art == "START" else 0.0)
            if e.nr is None:
                self.allgemein.append((zeit, "funk", e))
                continue
            self._vormerken(e.nr, zeit, "funk", e)
            if e.art == "BESTÄTIGT":
                self._vormerken(e.nr, zeit + KLASSIFIZIERUNG_S, "klassifiziert", e)
        self.protokoll_index = len(w.protokoll)

    def _vormerken(self, nr: int, zeit: float, art: str, daten) -> None:
        bisect.insort(self.vormerkungen[nr], (zeit, art, daten), key=lambda e: e[0])

    def _peilung(self, nr: int) -> float:
        """Richtung des Ziels als Anteil eines Strahlumlaufs (0 = Nord, 0,25 = Ost …)."""
        h = self.hist[nr]
        x, y = (h.get(int(self.T)) or h[max(h)])[:2]
        return (math.atan2(x, y) % (2 * math.pi)) / (2 * math.pi)

    def _ortszeit(self, nr: int) -> float:
        """Einsatzzeit, die für dieses Ziel gerade gezeigt wird: Scan k erscheint, wenn der Strahl
        im Umlauf k das Ziel erreicht."""
        return self.T - self._peilung(nr)

    def _lage(self, o) -> tuple[float, float, float, float]:
        """Angezeigte Position und Geschwindigkeit (x, y, vx, vy) eines Ziels."""
        nr = self.nummer.get(id(o))
        if nr is None or not self.hist.get(nr):
            return o.x, o.y, o.vx, o.vy
        h = self.hist[nr]
        zeit = self._ortszeit(nr)
        k = math.floor(zeit)
        if k < min(h):
            return h[min(h)]
        if k >= max(h):
            return h[max(h)]
        a, b = h[k], h[k + 1]
        f = zeit - k
        return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, b[2], b[3]

    def _erstpruefung(self, o) -> str | None:
        nr = self.nummer.get(id(o))
        return o.erstpruefung if nr is None else self.anzeige[nr]["erstpruefung"]

    def _enthuellen(self) -> None:
        """Zeigt alles, was der Strahl inzwischen überstrichen hat."""
        for nr, liste in self.vormerkungen.items():
            zeit = self._ortszeit(nr)
            while liste and liste[0][0] <= zeit + 1e-9 and not self.analyse:
                _, art, daten = liste.pop(0)
                self._anzeigen(nr, art, daten)
        while self.allgemein and self.allgemein[0][0] <= self.T:
            self._funk(self.allgemein.pop(0)[2])

    def _anzeigen(self, nr: int, art: str, daten) -> None:
        anz = self.anzeige[nr]
        o = self.welt.objekte[nr]
        if art == "zustand":
            anz["zustand"] = daten
            if daten == "ZERSTÖRT":
                x, y, _, _ = self._lage(o)
                self._explosion(x, y, GRUEN, 60)
                self._spiele("explosion")
            elif daten == "EINSCHLAG":
                x, y, _, _ = self._lage(o)
                self._explosion(x, y, ORANGE, 160)
                self.wackeln = 1.2
                self.blitz = 0.6
                self._spiele("explosion")
        elif art == "echo":
            self.blips.append([daten[0], daten[1], self.T])
        elif art == "gate":
            anz["gate"] = daten
        elif art == "urteil":
            daten, status = daten
            anz["urteil"] = (daten, status, self.T + 0.9)
            if anz["gate"] is not None and anz["gate"][0] is daten:
                anz["gate"] = None  # das nächste Gate kommt gleich danach (falls es eins gibt)
            if status is not None:
                return  # Kontrollrechnung: ändert nichts
            anz["fenster"] = daten
            if anz["erstpruefung"] is None:
                anz["erstpruefung"] = daten.ergebnis
            if daten.ergebnis in ("BESTÄTIGT", "FREUND"):
                self._spiele("ping")
            if self.analyse_an and nr not in self.analysiert:
                self.analysiert.add(nr)
                self.analyse = {"objekt": o, "bild": daten, "zeit": 0.0, "foto": False}
        elif art == "funk":
            self._funk(daten)
        elif art == "klassifiziert":
            _, _, vx, vy = self._lage(o)
            if o.als_vogel:
                return  # die Feuerleitung hat es als Vogel eingestuft (eigener Funkspruch)
            self.funk.append(
                (
                    f"T+{daten.t:>3}s  {o.name}: klassifiziert – FEIND, {math.hypot(vx, vy):.0f} m/s",
                    ORANGE,
                    0.0,
                )
            )

    def _funk(self, eintrag) -> None:
        farbe = {
            "START": ORANGE,
            "TREFFER": GRUEN,
            "EINSCHLAG": ROT,
            "VERWORFEN": ROT,
            "BESTÄTIGT": GRUEN,
            "FREUND": BLAU,
            "ÜBERGEBEN": ORANGE,
            "VOGEL": GRAU,
        }.get(eintrag.art, GRUEN_MITTEL)
        self.funk.append((f"T+{eintrag.t:>3}s  {eintrag.text}", farbe, 0.0))
        if eintrag.art == "START":
            self._spiele("start")

    def _analyse_beenden(self) -> None:
        self.analyse = None

    def _analyse_weiter(self) -> None:
        """LEERTASTE: erst alle Schritte zeigen, beim nächsten Druck zurück zum Radar."""
        if self.analyse["zeit"] < STRAHL_SCHRITT_S * 2:
            self.analyse["zeit"] = STRAHL_SCHRITT_S * 2
        else:
            self._analyse_beenden()

    def _explosion(self, x: float, y: float, farbe: tuple, anzahl: int) -> None:
        for _ in range(anzahl):
            winkel = random.uniform(0, 2 * math.pi)
            tempo = random.uniform(20, 160) / self.massstab
            self.partikel.append(
                [
                    x,
                    y,
                    math.cos(winkel) * tempo,
                    math.sin(winkel) * tempo,
                    random.uniform(0.6, 1.6),
                    farbe,
                ]
            )

    # ------------------------------------------------------------------ Koordinaten

    def _bildschirm(self, x: float, y: float) -> tuple[float, float]:
        s = self.massstab
        return RADAR_MITTE[0] + x * s, RADAR_MITTE[1] - y * s

    # ------------------------------------------------------------------ Eingaben

    def _taste(self, taste: int) -> bool:
        if taste == pygame.K_v and self.zustand not in ("EINGABE", "FRAGE"):
            self._lautstaerke_wechseln()
            return True
        if self.zustand == "ZENTRALE":
            return self._taste_zentrale(taste)
        if self.zustand == "KONSOLE":
            self._taste_konsole(taste)
            return True
        if self.zustand == "EINGABE":
            self._taste_eingabe(taste)
            return True
        if self.zustand == "FRAGE":
            self._taste_frage(taste)
            return True
        if taste == pygame.K_ESCAPE:
            self.zustand = "ZENTRALE" if self.zustand == "MENUE" else "MENUE"
            self.fortschritt = _fortschritt()
            return True
        if self.zustand == "MENUE":
            eintraege = self._menue_eintraege()
            if taste in (pygame.K_UP, pygame.K_w):
                self.auswahl = (self.auswahl - 1) % len(eintraege)
            elif taste in (pygame.K_DOWN, pygame.K_s):
                self.auswahl = (self.auswahl + 1) % len(eintraege)
            elif taste == pygame.K_RETURN:
                self._menue_starten()
            return True
        if taste == pygame.K_m:
            self.zustand = "MENUE"
            self.fortschritt = _fortschritt()
            return True
        if taste == pygame.K_r:
            self._anzeigebereich_wechseln()
            return True
        if self.zustand == "COUNTDOWN" and taste in (
            pygame.K_RETURN,
            pygame.K_KP_ENTER,
            pygame.K_SPACE,
        ):
            self.zustand = "EINSATZ"  # Countdown überspringen
            self.zeit_im_zustand = 0.0
            return True
        if self.zustand == "BRIEFING" and taste == pygame.K_n:
            self._notebook_oeffnen()
            return True
        if self.zustand == "ENDE" and taste == pygame.K_l:
            self._lagekarte()
            return True
        if (
            self.mission
            and self.mission.get("nr") == 11
            and self.zustand in ("BRIEFING", "ENDE")
        ):
            if taste in LAUFZEITEN:
                self.laufzeit_h = LAUFZEITEN[taste]
                return True
            if taste in ZIELTYPEN:
                self.zieltyp_name, self.geschwindigkeit = ZIELTYPEN[taste]
                return True
        if self.zustand == "BRIEFING" and taste == pygame.K_RETURN:
            if self.briefing_zeichen < len(self.mission["texte"]["briefing"]):
                self.briefing_zeichen = 10_000
            else:
                self._einsatz_starten()
        elif self.zustand == "EINSATZ":
            if taste == pygame.K_a:
                self.analyse_an = not self.analyse_an
                self._einstellungen_speichern()
                if not self.analyse_an:
                    self._analyse_beenden()
            elif self.analyse and taste in (pygame.K_SPACE, pygame.K_RETURN):
                self._analyse_weiter()
            elif taste == pygame.K_SPACE:
                self.pause = not self.pause
            elif taste in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS):
                self.tempo = min(16.0, self.tempo * 1.5)
            elif taste in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.tempo = max(0.25, self.tempo / 1.5)
        elif self.zustand == "ENDE" and taste == pygame.K_RETURN:
            self.seed = random.randrange(1_000_000)
            self._mission_waehlen(self.mission)
        return True

    def _menue_eintraege(self) -> list[tuple[dict, bool]]:
        eintraege = [(m, self._freigeschaltet(m["nr"])) for m in self.missionen]
        if (
            "11" in self.fortschritt.get("missionen_bestanden", {})
            or self.args.alle
            or self.args.loesung
        ):
            eintraege.append((self.geheim, True))
        return eintraege

    def _menue_starten(self) -> None:
        mission, frei = self._menue_eintraege()[self.auswahl]
        if frei:
            self.laufzeit_h = self.args.laufzeit_h
            self.geschwindigkeit = self.args.geschwindigkeit
            self.zieltyp_name = None
            self._mission_waehlen(mission)

    def _notebook_oeffnen(self) -> None:
        if self.mission.get("geheim"):
            self._melden("Zur Geheimmission gibt es kein Notebook.")
            return
        notebook = next(
            iter(sorted((WURZEL / "notebooks").glob(f"m{self.mission['nr']}_*.ipynb"))),
            None,
        )
        if notebook is None:
            self._melden(f"Kein Notebook zu Mission {self.mission['nr']} gefunden.")
            return
        fehler = ez.oeffnen(notebook)
        self._melden(
            fehler + " – öffne es in VS Code oder PyCharm."
            if fehler
            else f"{notebook.name} wird geöffnet …"
        )

    def _melden(self, text: str) -> None:
        self.meldung = [text, 5.0]

    # ------------------------------------------------------------------ Einsatzzentrale

    def _zentrale_eintraege(self) -> list[tuple[str, str, object, bool]]:
        """(Name, Beschreibung, Funktion, verfügbar)"""
        py = ez.python_befehl()
        tests = [py, "-m", "unittest", "discover", "-t", ".", "-v", "-s"]
        return [
            ("MISSIONEN", "Missionen fliegen: Briefing, Radar, Analyse", self._zu_missionen, True),
            (
                "LAGEKARTE",
                "Alles automatisch prüfen: Punkte, Rang, vorläufige Note – schaltet Missionen frei",
                self._lagekarte,
                True,
            ),
            (
                "EIGENE TESTS",
                "Deine Tests aus tests/eigene ausführen",
                lambda: self._konsole_starten("EIGENE TESTS", [tests + ["tests/eigene"]]),
                True,
            ),
            (
                "ALLE TESTS",
                "Deine und die vorgegebenen Tests ausführen (dauert etwas länger)",
                lambda: self._konsole_starten("ALLE TESTS", [tests + ["tests"]]),
                True,
            ),
            (
                "HINWEIS",
                "Hinweis zu einem Fehler anfordern – Stufe 1 gratis, ab Stufe 2 kostet er Punkte",
                self._hinweis_fragen,
                True,
            ),
            (
                "SYSTEMCHECK",
                "Prüfen, ob Python und alle Pakete bereit sind",
                lambda: self._konsole_starten("SYSTEMCHECK", [ez.einsatz("check")]),
                True,
            ),
            (
                "ABSCHLUSSBERICHT",
                "Abschlussbericht und Abgabe-ZIP erstellen (am Ende der Kampagne)",
                self._bericht_erstellen,
                True,
            ),
            (
                "BERICHT ANSEHEN",
                "Den zuletzt erstellten Abschlussbericht im Browser öffnen",
                self._bericht_ansehen,
                (WURZEL / "abschlussbericht.html").exists(),
            ),
            ("BEENDEN", "Fenster schließen – dein Fortschritt bleibt gespeichert", None, True),
        ]

    def _zentrale_rechteck(self, i: int) -> pygame.Rect:
        return pygame.Rect(300, 212 + i * 46 - 8, 600, 38)

    def _menue_rechteck(self, i: int) -> pygame.Rect:
        return pygame.Rect(300, 200 + i * 42 - 6, 600, 34)

    def _zentrale_waehlen(self) -> bool:
        _, _, funktion, frei = self._zentrale_eintraege()[self.zentrale_auswahl]
        if funktion is None:
            return False
        if frei:
            funktion()
        return True

    def _taste_zentrale(self, taste: int) -> bool:
        anzahl = len(self._zentrale_eintraege())
        if taste == pygame.K_ESCAPE:
            return False
        if taste in (pygame.K_UP, pygame.K_w):
            self.zentrale_auswahl = (self.zentrale_auswahl - 1) % anzahl
        elif taste in (pygame.K_DOWN, pygame.K_s):
            self.zentrale_auswahl = (self.zentrale_auswahl + 1) % anzahl
        elif taste in (pygame.K_RETURN, pygame.K_KP_ENTER):
            return self._zentrale_waehlen()
        return True

    def _zur_zentrale(self) -> None:
        self.zustand = "ZENTRALE"
        self.fortschritt = _fortschritt()

    def _zu_missionen(self) -> None:
        self.fortschritt = _fortschritt()
        self.zustand = "MENUE"

    def _konsole_starten(self, titel: str, befehle: list[list[str]], danach=None) -> None:
        self.konsole = ez.Konsole(titel, befehle, danach)
        self.konsole_oben = None
        self.zustand = "KONSOLE"

    def _taste_konsole(self, taste: int) -> None:
        k = self.konsole
        if taste == pygame.K_ESCAPE:
            if k.fertig:
                self._zur_zentrale()
            else:
                k.abbrechen()
            return
        if k.fertig:
            for buchstabe, _, funktion in k.aktionen:
                if taste == pygame.key.key_code(buchstabe):
                    funktion()
                    return
        schritte = {
            pygame.K_UP: -1,
            pygame.K_DOWN: 1,
            pygame.K_PAGEUP: -25,
            pygame.K_PAGEDOWN: 25,
            pygame.K_HOME: -100_000,
            pygame.K_END: 100_000,
        }
        if taste in schritte:
            self._blaettern(schritte[taste])

    def _blaettern(self, zeilen: int) -> None:
        oben = self.konsole_max if self.konsole_oben is None else self.konsole_oben
        oben = max(0, min(self.konsole_max, oben + zeilen))
        self.konsole_oben = None if oben >= self.konsole_max else oben

    def _eingeben(self, titel: str, frage: str, weiter) -> None:
        self.eingabe = {"titel": titel, "frage": frage, "text": "", "weiter": weiter}
        self.zustand = "EINGABE"

    def _taste_eingabe(self, taste: int) -> None:
        e = self.eingabe
        if taste == pygame.K_ESCAPE:
            self._zur_zentrale()
        elif taste == pygame.K_BACKSPACE:
            e["text"] = e["text"][:-1]
        elif taste in (pygame.K_RETURN, pygame.K_KP_ENTER) and e["text"].strip():
            self._zur_zentrale()
            e["weiter"](e["text"].strip())

    def _fragen(self, text: str, ja) -> None:
        self.frage = {"text": text, "ja": ja, "zurueck": self.zustand}
        self.zustand = "FRAGE"

    def _taste_frage(self, taste: int) -> None:
        f = self.frage
        if taste in (pygame.K_j, pygame.K_y, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.zustand = f["zurueck"]
            f["ja"]()
        elif taste in (pygame.K_n, pygame.K_ESCAPE):
            self.zustand = f["zurueck"]

    def _mit_rufname(self, weiter) -> None:
        """Fragt den Rufnamen ab, falls noch keiner gespeichert ist; dann weiter(befehle_davor)."""
        if ez.fortschritt().get("spitzname"):
            weiter([])
            return
        self._eingeben(
            "RUFNAME",
            "Dein Rufname für die Bestenliste – nicht dein echter Name:",
            lambda name: weiter([ez.einsatz("spitzname", name)]),
        )

    def _lagekarte(self) -> None:
        self._mit_rufname(
            lambda davor: self._konsole_starten(
                "LAGEKARTE", davor + [ez.einsatz("status")], self._nach_lagekarte
            )
        )

    def _nach_lagekarte(self, k: ez.Konsole) -> None:
        k.aktionen.append(("m", "Missionen", self._zu_missionen))

    def _hinweis_fragen(self) -> None:
        self._eingeben(
            "HINWEIS",
            "Zu welchem Fehler? (z. B. M1 – steht im Notebook der Mission)",
            self._hinweis,
        )

    def _hinweis(self, bug: str) -> None:
        bug = bug_kennung(bug)
        stufe = int(ez.fortschritt().get("hinweise", {}).get(bug, 0))
        abzug = ez.hinweis_abzug()
        kosten = abzug[stufe + 1] - abzug[stufe] if stufe < 3 else 0

        def los() -> None:
            self._konsole_starten(
                f"HINWEIS ZU {bug}",
                [ez.einsatz("hinweis", bug, "--ja")],
                lambda k: self._nach_hinweis(k, bug),
            )

        if kosten:
            self._fragen(
                f"Hinweis Stufe {stufe + 1} zu {bug} kostet {kosten} Punkt(e). Anfordern?",
                los,
            )
        else:
            los()

    def _nach_hinweis(self, k: ez.Konsole, bug: str) -> None:
        if not k.erfolg:
            return
        f = ez.fortschritt()
        if int(f.get("hinweise", {}).get(bug, 0)) < 3:
            k.aktionen.append(("h", f"nächste Hinweisstufe zu {bug}", lambda: self._hinweis(bug)))
        elif bug != "M11" and bug not in f.get("reparaturtrupp", []):
            k.aktionen.append(("r", "Reparaturtrupp rufen", lambda: self._reparaturtrupp(bug)))

    def _reparaturtrupp(self, bug: str) -> None:
        self._fragen(
            f"Der Reparaturtrupp behebt {bug} für dich. Alle Punkte für {bug} entfallen. Rufen?",
            lambda: self._konsole_starten(
                f"REPARATURTRUPP {bug}",
                [ez.einsatz("reparaturtrupp", bug, "--ja")],
                self._nach_lagekarte,
            ),
        )

    def _bericht_erstellen(self) -> None:
        f = ez.fortschritt()

        def los(davor: list, name: str | None, klasse: str | None) -> None:
            befehl = ["bericht"]
            if name:
                befehl += ["--name", name]
            if klasse:
                befehl += ["--klasse", klasse]
            self._konsole_starten(
                "ABSCHLUSSBERICHT", davor + [ez.einsatz(*befehl)], self._nach_bericht
            )

        def mit_klasse(davor: list, name: str | None) -> None:
            if f.get("klasse"):
                los(davor, name, None)
            else:
                self._eingeben(
                    "KLASSE", "Deine Klasse (z. B. 3AHIF):", lambda k: los(davor, name, k)
                )

        def mit_name(davor: list) -> None:
            if f.get("name"):
                mit_klasse(davor, None)
            else:
                self._eingeben(
                    "NAME",
                    "Dein Vor- und Nachname (nur für die Lehrkraft, nicht in der Bestenliste):",
                    lambda n: mit_klasse(davor, n),
                )

        self._mit_rufname(mit_name)

    def _nach_bericht(self, k: ez.Konsole) -> None:
        if not k.erfolg:
            return
        self._bericht_ansehen()
        k.aktionen.append(("b", "Bericht öffnen", self._bericht_ansehen))
        abgaben = sorted(WURZEL.glob("abgabe_*.zip"), key=lambda p: p.stat().st_mtime)
        if abgaben:
            k.aktionen.append(
                ("o", "Abgabe-ZIP im Explorer zeigen", lambda: ez.im_explorer_zeigen(abgaben[-1]))
            )

    def _bericht_ansehen(self) -> None:
        fehler = ez.oeffnen(WURZEL / "abschlussbericht.html")
        if fehler:
            self._melden(fehler)

    # ------------------------------------------------------------------ Hauptschleife

    def lauf(self) -> None:
        frames = 0
        weiter = True
        while weiter:
            dt = self.uhr.tick(60) / 1000
            if self.args.auto:
                dt = 1 / 30
            for ereignis in pygame.event.get():
                if ereignis.type == pygame.QUIT:
                    weiter = False
                elif ereignis.type == pygame.KEYDOWN:
                    weiter = self._taste(ereignis.key)
                elif ereignis.type == pygame.TEXTINPUT and self.zustand == "EINGABE":
                    if len(self.eingabe["text"]) < 40:
                        self.eingabe["text"] += ereignis.text
                elif ereignis.type == pygame.MOUSEWHEEL and self.zustand == "KONSOLE":
                    self._blaettern(-3 * ereignis.y)
                elif ereignis.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                    weiter = self._maus(ereignis) and weiter
            if self.konsole and self.konsole.fertig and self.konsole.danach:
                danach, self.konsole.danach = self.konsole.danach, None
                danach(self.konsole)
            self._aktualisieren(dt)
            self._zeichnen()
            pygame.display.flip()
            frames += 1
            if self.args.auto:
                weiter = self._automatik(frames) and weiter
        if self.konsole and not self.konsole.fertig:
            self.konsole.abbrechen()
        pygame.quit()

    def _maus(self, ereignis) -> bool:
        """Maus in Einsatzzentrale und Missionsmenü: zeigen = auswählen, klicken = öffnen."""
        klick = ereignis.type == pygame.MOUSEBUTTONDOWN and ereignis.button == 1
        if self.zustand == "ZENTRALE":
            for i in range(len(self._zentrale_eintraege())):
                if self._zentrale_rechteck(i).collidepoint(ereignis.pos):
                    self.zentrale_auswahl = i
                    if klick:
                        return self._zentrale_waehlen()
        elif self.zustand == "MENUE":
            for i in range(len(self._menue_eintraege())):
                if self._menue_rechteck(i).collidepoint(ereignis.pos):
                    self.auswahl = i
                    if klick:
                        self._menue_starten()
        return True

    def _automatik(self, frames: int) -> bool:
        """Für Tests: läuft ohne Tastatur durch und speichert Screenshots."""
        if self.zustand == "ZENTRALE" and frames > 5:
            self._speichern("zentrale")
            self._zu_missionen()
        if self.zustand == "MENUE" and frames > 10:
            self._speichern("menue")
            self._mission_waehlen(self.missionen[0])
        if self.zustand == "BRIEFING" and self.zeit_im_zustand > 2:
            self._speichern("briefing")
            self.briefing_zeichen = 10_000
            self._einsatz_starten()
        if self.zustand == "EINSATZ":
            self.tempo = max(self.tempo, 4.0)
            if self.analyse and self.analyse["zeit"] > STRAHL_SCHRITT_S * 2 + 0.3:
                if not self.analyse["foto"]:
                    self.analyse["foto"] = True
                    self._speichern(f"analyse_t{self.analyse['bild'].t:03d}")
                    self._analyse_beenden()
            elif int(self.T) in self.args.foto_bei and not getattr(
                self, f"_foto_{int(self.T)}", False
            ):
                setattr(self, f"_foto_{int(self.T)}", True)
                self._speichern(f"t{int(self.T):03d}")
        if self.zustand == "ENDE" and self.zeit_im_zustand > 1.5:
            self._speichern("ende")
            return False
        return frames < 30_000

    def _speichern(self, name: str) -> None:
        if self.args.screenshot:
            ziel = Path(self.args.screenshot)
            ziel.mkdir(parents=True, exist_ok=True)
            praefix = self.mission["id"] if self.mission else "sim"
            pygame.image.save(self.bild, str(ziel / f"{praefix}_{name}.png"))

    def _aktualisieren(self, dt: float) -> None:
        self.zeit_im_zustand += dt
        if self.meldung:
            self.meldung[1] -= dt
            if self.meldung[1] <= 0:
                self.meldung = None
        if self._angehalten():
            return  # Pause: Radar, Partikel und Funk stehen still
        self.wackeln = max(0.0, self.wackeln - dt)
        self.blitz = max(0.0, self.blitz - dt)
        for p in self.partikel:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[2] *= 0.96
            p[3] *= 0.96
            p[4] -= dt
        self.partikel = [p for p in self.partikel if p[4] > 0]
        self.funk = [(t, f, alter + dt) for t, f, alter in self.funk][-12:]
        if self.zustand == "BRIEFING":
            vorher = int(self.briefing_zeichen)
            self.briefing_zeichen += dt * 45
            if (
                int(self.briefing_zeichen) > vorher
                and int(self.briefing_zeichen) % 3 == 0
            ):
                if int(self.briefing_zeichen) <= len(self.mission["texte"]["briefing"]):
                    self._spiele("tippen")
        elif self.zustand == "COUNTDOWN" and self.zeit_im_zustand >= 3:
            self.zustand = "EINSATZ"
            self.zeit_im_zustand = 0.0
        elif self.zustand == "EINSATZ":
            if self.analyse:
                self._analyse_aktualisieren(dt)
                return
            if self.pause:
                return
            self.T += dt * self.tempo
            self._welt_voraus()
            if self.zustand != "EINSATZ":
                return
            self._enthuellen()
            offen = self.allgemein or any(self.vormerkungen.values())
            if self.welt.fertig and not offen and not self.analyse:
                if self.ende_zeit is None:
                    self.ende_zeit = self.zeit_im_zustand
                elif self.zeit_im_zustand - self.ende_zeit > 1.5:
                    self.zustand = "ENDE"
                    self.zeit_im_zustand = 0.0
                    self.ergebnis = self.welt.ergebnis()

    def _angehalten(self) -> bool:
        return self.zustand == "EINSATZ" and self.pause and not self.analyse

    def _analyse_aktualisieren(self, dt: float) -> None:
        self.analyse["zeit"] += dt
        if self.analyse["zeit"] >= ANALYSE_HALTEN_S:
            self._analyse_beenden()

    # ------------------------------------------------------------------ Zeichnen

    def _text(
        self, text: str, pos, farbe=GRUEN, schrift=None, mitte: bool = False
    ) -> pygame.Rect:
        bild = (schrift or self.schrift).render(text, True, farbe)
        rechteck = bild.get_rect()
        if mitte:
            rechteck.center = (int(pos[0]), int(pos[1]))
        else:
            rechteck.topleft = (int(pos[0]), int(pos[1]))
        self.bild.blit(bild, rechteck)
        return rechteck

    def _umbrechen(self, text: str, breite: int, schrift=None) -> list[str]:
        schrift = schrift or self.schrift
        zeilen, zeile = [], ""
        for wort in text.split():
            probe = f"{zeile} {wort}".strip()
            if schrift.size(probe)[0] > breite:
                zeilen.append(zeile)
                zeile = wort
            else:
                zeile = probe
        return zeilen + [zeile] if zeile else zeilen

    def _banner(self) -> None:
        pygame.draw.rect(self.bild, (25, 18, 5), (0, 0, BREITE, 20))
        pygame.draw.rect(self.bild, (25, 18, 5), (0, HOEHE - 20, BREITE, 20))
        for y in (2, HOEHE - 18):
            self._text(
                "ÜBUNG · EXERCISE · ÜBUNG",
                (BREITE // 2, y + 8),
                ORANGE,
                self.schrift_klein,
                True,
            )

    def _zeichnen(self) -> None:
        self.bild.fill(SCHWARZ)
        zustand = self.frage["zurueck"] if self.zustand == "FRAGE" else self.zustand
        if zustand in ("ZENTRALE", "EINGABE"):
            self._zentrale()
            if zustand == "EINGABE":
                self._eingabe_zeichnen()
        elif zustand == "KONSOLE":
            self._konsole()
        elif zustand == "MENUE":
            self._menue()
        elif zustand == "BRIEFING":
            self._briefing()
        else:
            if self.welt is not None:
                self.bild.set_clip(RADAR_FLAECHE)
                if self.analyse:
                    a = self.analyse
                    self._strahl_szene(
                        RADAR_FLAECHE, a["bild"], a["objekt"], a["zeit"], gross=True
                    )
                else:
                    self._radar()
                self.bild.set_clip(None)
                self._panel()
            if self.zustand == "COUNTDOWN":
                rest = 3 - int(self.zeit_im_zustand)
                self._text(
                    str(max(rest, 1)), RADAR_MITTE, ORANGE, self.schrift_titel, True
                )
                self._text(
                    "ENTER = sofort los",
                    (RADAR_MITTE[0], RADAR_MITTE[1] + 50),
                    GRAU,
                    self.schrift_klein,
                    True,
                )
            if self.zustand == "ENDE":
                self._ende()
            if self.pause and not self.analyse:
                self._text(
                    "PAUSE", (RADAR_MITTE[0], 60), ORANGE, self.schrift_gross, True
                )
        if self.blitz > 0:
            schleier = pygame.Surface((BREITE, HOEHE), pygame.SRCALPHA)
            schleier.fill((255, 220, 160, int(200 * self.blitz)))
            self.bild.blit(schleier, (0, 0))
        if self.wackeln > 0:
            kopie = self.bild.copy()
            self.bild.fill(SCHWARZ)
            staerke = int(14 * self.wackeln)
            self.bild.blit(
                kopie,
                (random.randint(-staerke, staerke), random.randint(-staerke, staerke)),
            )
        if self.zustand == "FRAGE":
            self._dialog("BESTÄTIGEN", self.frage["text"], "J = ja   ·   N = nein")
        if self.meldung:
            self._text(
                self.meldung[0][:110],
                (BREITE // 2, HOEHE - 34),
                ORANGE,
                self.schrift,
                True,
            )
        self._banner()

    # ---------------------------------------------------------------- Einsatzzentrale

    def _zentrale(self) -> None:
        self._text(
            "OPERATION ZEITDRIFT", (BREITE // 2, 80), GRUEN, self.schrift_titel, True
        )
        self._text(
            "EINSATZZENTRALE", (BREITE // 2, 128), GRUEN_MITTEL, self.schrift, True
        )
        f = self.fortschritt
        bestanden = sum(1 for k in f.get("missionen_bestanden", {}) if k.isdigit())
        self._text(
            f"Techniker:in {f.get('spitzname') or '–'}   ·   Missionen bestanden {bestanden}/11",
            (BREITE // 2, 160),
            GRAU,
            self.schrift,
            True,
        )
        eintraege = self._zentrale_eintraege()
        for i, (name, _, _, frei) in enumerate(eintraege):
            rechteck = self._zentrale_rechteck(i)
            gewaehlt = i == self.zentrale_auswahl
            if gewaehlt:
                pygame.draw.rect(self.bild, GRUEN_DUNKEL, rechteck)
            farbe = GRAU if not frei else (ORANGE if gewaehlt else GRUEN)
            self._text(
                name,
                (rechteck.x + 30, rechteck.centery - (17 if gewaehlt else 9)),
                farbe,
                self.schrift_gross if gewaehlt else self.schrift,
            )
        beschreibung = eintraege[self.zentrale_auswahl][1]
        self._text(beschreibung, (BREITE // 2, HOEHE - 96), GRUEN_MITTEL, self.schrift, True)
        self._text(
            "Pfeiltasten oder Maus wählen · ENTER oder Klick öffnen · ESC beenden   —   "
            f"V {self._lautstaerke_text()}",
            (BREITE // 2, HOEHE - 62),
            GRAU,
            self.schrift_klein,
            True,
        )

    def _konsole(self) -> None:
        k = self.konsole
        self._text(k.titel, (40, 32), ORANGE, self.schrift_gross)
        if not k.fertig:
            zustand, farbe = "LÄUFT" + "." * (int(self.zeit_im_zustand * 3) % 4), GRUEN
        else:
            zustand, farbe = ("FERTIG", GRUEN) if k.erfolg else ("MIT FEHLERN BEENDET", ORANGE)
        self._text(zustand, (BREITE - 300, 40), farbe, self.schrift_fett)
        zeilen = list(k.zeilen)
        hoehe = 19
        sichtbar = (HOEHE - 84 - 96) // hoehe
        self.konsole_max = max(0, len(zeilen) - sichtbar)
        oben = self.konsole_max if self.konsole_oben is None else min(self.konsole_oben, self.konsole_max)
        for i, zeile in enumerate(zeilen[oben : oben + sichtbar]):
            x = 40
            for teil, teil_farbe in zeile:
                bild = self.schrift.render(teil, True, teil_farbe)
                self.bild.blit(bild, (x, 80 + i * hoehe))
                x += bild.get_width()
        if self.konsole_max:  # Bildlaufleiste
            hoehe_gesamt = sichtbar * hoehe
            balken = max(30, hoehe_gesamt * sichtbar // len(zeilen))
            y = 80 + (hoehe_gesamt - balken) * oben // self.konsole_max
            pygame.draw.rect(self.bild, GRUEN_DUNKEL, (BREITE - 22, 80, 6, hoehe_gesamt))
            pygame.draw.rect(self.bild, GRUEN_MITTEL, (BREITE - 22, y, 6, balken))
        pygame.draw.line(self.bild, GRUEN_DUNKEL, (40, HOEHE - 92), (BREITE - 40, HOEHE - 92))
        if k.fertig:
            aktionen = [f"{b.upper()} = {text}" for b, text, _ in k.aktionen]
            if aktionen:
                self._text("   ·   ".join(aktionen), (40, HOEHE - 80), GRUEN, self.schrift_fett)
            hilfe = "↑ ↓ Bild↑ Bild↓ Mausrad = blättern   ·   ESC = zurück zur Einsatzzentrale"
        else:
            hilfe = "↑ ↓ Mausrad = blättern   ·   ESC = abbrechen"
        self._text(hilfe, (40, HOEHE - 54), GRAU, self.schrift_klein)

    def _dialog(self, titel: str, text: str, unten: str, eingabe: str | None = None) -> None:
        schleier = pygame.Surface((BREITE, HOEHE), pygame.SRCALPHA)
        schleier.fill((0, 0, 0, 200))
        self.bild.blit(schleier, (0, 0))
        kasten = pygame.Rect(200, 250, 800, 260)
        pygame.draw.rect(self.bild, SCHWARZ, kasten)
        pygame.draw.rect(self.bild, GRUEN_MITTEL, kasten, 2)
        self._text(titel, (kasten.x + 30, kasten.y + 24), ORANGE, self.schrift_gross)
        for i, zeile in enumerate(self._umbrechen(text, kasten.w - 60)):
            self._text(zeile, (kasten.x + 30, kasten.y + 80 + i * 24), WEISS)
        if eingabe is not None:
            feld = pygame.Rect(kasten.x + 30, kasten.y + 150, kasten.w - 60, 40)
            pygame.draw.rect(self.bild, GRUEN_DUNKEL, feld)
            cursor = "█" if int(self.zeit_im_zustand * 2) % 2 == 0 else " "
            self._text(eingabe + cursor, (feld.x + 10, feld.y + 8), GRUEN, self.schrift_fett)
        self._text(unten, (kasten.x + 30, kasten.bottom - 40), GRAU, self.schrift_klein)

    def _eingabe_zeichnen(self) -> None:
        e = self.eingabe
        self._dialog(e["titel"], e["frage"], "ENTER = weiter   ·   ESC = abbrechen", e["text"])

    def _menue(self) -> None:
        self._text(
            "OPERATION ZEITDRIFT", (BREITE // 2, 90), GRUEN, self.schrift_titel, True
        )
        self._text(
            "FEUERLEITUNG · MISSIONSAUSWAHL",
            (BREITE // 2, 140),
            GRUEN_MITTEL,
            self.schrift,
            True,
        )
        bestanden = self.fortschritt.get("missionen_bestanden", {})
        for i, (m, frei) in enumerate(self._menue_eintraege()):
            y = 200 + i * 42
            gewaehlt = i == self.auswahl
            if gewaehlt:
                pygame.draw.rect(self.bild, GRUEN_DUNKEL, self._menue_rechteck(i))
            nr = "XX" if m.get("geheim") else f"M{m['nr']}"
            if not frei:
                farbe, zeichen = GRAU, "GESPERRT"
            elif str(m["nr"]) in bestanden or (
                m.get("geheim") and "geheim" in bestanden
            ):
                farbe, zeichen = GRUEN, "BESTANDEN"
            else:
                farbe, zeichen = (ORANGE if gewaehlt else GRUEN), "OFFEN"
            self._text(
                f"{nr:<3} {m['titel']}",
                (330, y),
                farbe,
                self.schrift_gross if gewaehlt else self.schrift,
            )
            self._text(zeichen, (760, y + 4), farbe)
        self._text(
            "Pfeiltasten/Maus wählen · ENTER starten · ESC zurück   —   Gewertet wird in der LAGEKARTE",
            (BREITE // 2, HOEHE - 50),
            GRAU,
            self.schrift_klein,
            True,
        )

    def _briefing(self) -> None:
        m = self.mission
        kopf = "DEMO · " if self.args.demo else ""
        self._text(f"{kopf}MISSION {m['nr']}", (80, 80), ORANGE, self.schrift_gross)
        self._text(m["titel"].upper(), (80, 120), GRUEN, self.schrift_titel)
        text = m["texte"]["briefing"][: int(self.briefing_zeichen)]
        zeilen = self._umbrechen(text, 900, self.schrift_gross) or [""]
        for i, zeile in enumerate(zeilen):
            self._text(zeile, (80, 220 + i * 44), GRUEN, self.schrift_gross)
        if int(self.zeit_im_zustand * 2) % 2 == 0:  # blinkender Cursor
            cursor_x = 80 + self.schrift_gross.size(zeilen[-1])[0]
            self._text(
                "█", (cursor_x, 220 + 44 * (len(zeilen) - 1)), GRUEN, self.schrift_gross
            )
        y = 520
        if m.get("nr") == 11:
            laufzeit = (
                "100 h (Standard)"
                if self.laufzeit_h is None
                else f"{self.laufzeit_h:g} h"
            )
            ziel = self.zieltyp_name or "Scud"
            self._text(f"Systemlaufzeit: {laufzeit}    Ziel: {ziel}", (80, y), ORANGE)
            self._text(
                "Laufzeit: 0 = 0 h · 8 = 8 h · 2 = 20 h · 1 = 100 h    Ziel: D Drohne · F Flugzeug · S Scud",
                (80, y + 28),
                GRAU,
                self.schrift_klein,
            )
        self._text(
            "Bei der ersten Prüfung jedes Ziels hält das Radar an und zeigt, was passiert (A = aus).",
            (80, HOEHE - 110),
            GRAU,
            self.schrift_klein,
        )
        self._text(
            "ENTER = Einsatz beginnen   ·   N = Notebook öffnen   ·   M = Menü",
            (80, HOEHE - 80),
            GRUEN_MITTEL,
        )

    # ---------------------------------------------------------------- Radar

    def _radar(self) -> None:
        w = self.welt
        cx, cy = self._bildschirm(0, 0)
        s = self.massstab
        reichweite = w.radar_reichweite_m * s  # Radarkreis in Bildpunkten
        sweep = 2 * math.pi * (self.T % 1.0)  # ein Umlauf pro Scan
        angehalten = self._angehalten()
        if not angehalten:  # in der Pause bleibt das Nachleuchten stehen
            # Nachleuchten verblasst in etwa einem halben Umlauf – unabhängig vom Tempo
            verblassen = min(255, max(1, round((self.T - self.T_gezeichnet) * 180)))
            self.T_gezeichnet = self.T
            self.nachleuchten.fill((0, 0, 0, verblassen), special_flags=pygame.BLEND_RGBA_SUB)
            # überstrichene Fläche seit dem letzten Bild als Fächer (auch bei hohem Tempo lückenlos)
            von = self.sweep if self.sweep <= sweep else self.sweep - 2 * math.pi
            von = max(von, sweep - 2 * math.pi)
            schritte = max(1, int((sweep - von) / 0.04))
            punkte = [(cx, cy)] + [
                (
                    cx + reichweite * math.sin(von + (sweep - von) * j / schritte),
                    cy - reichweite * math.cos(von + (sweep - von) * j / schritte),
                )
                for j in range(schritte + 1)
            ]
            pygame.draw.polygon(self.nachleuchten, (40, 200, 90, 70), punkte)
            self.sweep = sweep
        self.bild.blit(self.nachleuchten, (0, 0))

        # Anzeigebereich (außen) und Radarreichweite
        pygame.draw.circle(self.bild, GRUEN_DUNKEL, (int(cx), int(cy)), RADAR_RADIUS, 1)
        for i in (1, 2, 3):
            r = reichweite * i / 4
            pygame.draw.circle(self.bild, GRUEN_DUNKEL, (int(cx), int(cy)), int(r), 1)
            self._text(
                f"{w.radar_reichweite_m * i / 4 / 1000:g} km",
                (cx + 4, cy - r - 16),
                GRUEN_DUNKEL,
                self.schrift_klein,
            )
        pygame.draw.circle(self.bild, GRUEN_MITTEL, (int(cx), int(cy)), int(reichweite), 2)
        self._text(
            f"Radarreichweite {w.radar_reichweite_m / 1000:g} km",
            (cx + reichweite * 0.71 + 6, cy + reichweite * 0.71 + 4),
            GRUEN_MITTEL,
            self.schrift_klein,
        )
        pygame.draw.line(
            self.bild, GRUEN_DUNKEL, (cx - RADAR_RADIUS, cy), (cx + RADAR_RADIUS, cy)
        )
        pygame.draw.line(
            self.bild, GRUEN_DUNKEL, (cx, cy - RADAR_RADIUS), (cx, cy + RADAR_RADIUS)
        )
        einsatz = 20_000 * s
        if einsatz < RADAR_RADIUS:
            for k in range(0, 360, 6):
                a = math.radians(k)
                pygame.draw.arc(
                    self.bild,
                    (110, 70, 20),
                    (cx - einsatz, cy - einsatz, 2 * einsatz, 2 * einsatz),
                    a,
                    a + 0.05,
                )
        ende = (cx + reichweite * math.sin(sweep), cy - reichweite * math.cos(sweep))
        pygame.draw.line(self.bild, GRUEN, (cx, cy), ende, 2)
        self._text("N", (cx + 6, cy - RADAR_RADIUS + 2), GRUEN_MITTEL)
        pygame.draw.rect(self.bild, BLAU, (cx - 5, cy - 5, 10, 10), 2)
        for name, sx_m, sy_m in getattr(w, "schutzobjekte", []):
            sx, sy = self._bildschirm(sx_m, sy_m)
            pygame.draw.rect(self.bild, BLAU, (sx - 7, sy - 7, 14, 14), 2)
            pygame.draw.line(self.bild, BLAU, (sx - 7, sy - 7), (sx, sy - 13), 2)
            pygame.draw.line(self.bild, BLAU, (sx + 7, sy - 7), (sx, sy - 13), 2)
            self._text(name, (sx + 12, sy - 6), BLAU, self.schrift_klein)

        # Echos: dort, wo der Strahl das Ziel gemessen hat; sie verblassen in einem Umlauf
        self.blips = [b for b in self.blips if self.T - b[2] <= 1.0]
        for bx, by, seit in self.blips:
            hell = max(0.15, 1.0 - (self.T - seit))
            x, y = self._bildschirm(bx, by)
            pygame.draw.circle(
                self.bild, tuple(int(c * hell) for c in WEISS), (int(x), int(y)), 4
            )

        analyse_objekt = self.analyse["objekt"] if self.analyse else None
        for nr, o in enumerate(w.objekte):
            if self.anzeige[nr]["zustand"] in ("WARTET", "ABGEFLOGEN"):
                continue
            h = self.hist[nr]
            bis = math.floor(self._ortszeit(nr))
            for k in range(max(min(h), bis - 40), bis + 1, 2):
                if k in h:
                    sx, sy = self._bildschirm(*h[k][:2])
                    pygame.draw.circle(self.bild, GRUEN_DUNKEL, (int(sx), int(sy)), 1)

        # Range Gates: bei jedem Umlauf die Vorhersage (orange) und danach das Urteil.
        # Nur der erste Vergleich entscheidet; danach ist es Nachführen bzw. Kontrollrechnung.
        halb = max(6, RANGE_GATE_M * s)
        for nr, anz in self.anzeige.items():
            if self.analyse or anz["zustand"] != "AKTIV":
                continue
            if anz["urteil"] and self.T <= anz["urteil"][2]:
                bild, status, _ = anz["urteil"]
                farbe, text, grau = self._gate_urteil(bild, status)
                self._gate_zeichnen(bild, halb, farbe, text, grau, oben=True)
            if anz["gate"]:
                bild, status = anz["gate"]
                grau = status == "VERWORFEN"
                text = "Kontrollrechnung" if grau else "RANGE GATE"
                self._gate_zeichnen(bild, halb, GRAU if grau else ORANGE, text, grau)

        for nr, o in enumerate(w.objekte):
            if self.anzeige[nr]["zustand"] != "AKTIV" or o is analyse_objekt:
                continue
            x, y, _, _ = self._lage(o)
            self._symbol(o, *self._bildschirm(x, y))

        for r in w.raketen:
            nr = self.nummer[id(r.ziel)]
            if self.anzeige[nr]["zustand"] != "AKTIV":
                continue
            start = r.start_s + START_S
            anteil = (self._ortszeit(nr) - start) / (r.treffer_s - start)
            if anteil < 0:
                continue
            anteil = min(1.0, anteil)
            zx, zy, _, _ = self._lage(r.ziel)
            x, y = self._bildschirm(zx * anteil, zy * anteil)
            pygame.draw.line(self.bild, (255, 230, 150), (cx, cy), (x, y), 1)
            pygame.draw.circle(self.bild, WEISS, (int(x), int(y)), 3)
            for _ in range(5):
                pygame.draw.circle(
                    self.bild,
                    ORANGE,
                    (int(x + random.uniform(-3, 3)), int(y + random.uniform(-3, 3))),
                    1,
                )
        for p in self.partikel:
            alpha = max(0.0, min(1.0, p[4]))
            farbe = tuple(int(c * alpha) for c in p[5])
            x, y = self._bildschirm(p[0], p[1])
            pygame.draw.circle(self.bild, farbe, (int(x), int(y)), 2)

    def _gate_urteil(self, b, status: str | None) -> tuple[tuple, str, bool]:
        """Farbe, Text und „nur Kontrollrechnung?“ für das Urteil an einem Range Gate."""
        if status is None:  # erster Vergleich: hier entscheidet die Feuerleitung
            return {
                "BESTÄTIGT": (GRUEN, "IM GATE – BESTÄTIGT", False),
                "FREUND": (BLAU, "IM GATE – FREUND", False),
            }.get(b.ergebnis, (ROT, "NICHT IM GATE – FEHLALARM", False))
        if status == "VERWORFEN":
            if b.ergebnis == "IM GATE":
                return GRAU, "wäre im Gate – Track gelöscht", True
            return GRAU, f"wieder {b.versatz_m:.0f} m daneben – Track gelöscht", True
        farbe = BLAU if status == "FREUND" else GRUEN
        if b.ergebnis == "IM GATE":
            return farbe, "IM GATE – nachgeführt", False
        return ORANGE, f"{b.versatz_m:.0f} m daneben – nachgeführt", False

    def _gate_zeichnen(
        self, b, halb: float, farbe: tuple, text: str, gestrichelt: bool, oben: bool = False
    ) -> None:
        """Range Gate als Kasten; beim Urteil (oben=True) mit Linie zur Messung."""
        sx, sy = self._bildschirm(*b.mitte)
        ecken = [(sx - halb, sy - halb), (sx + halb, sy - halb), (sx + halb, sy + halb), (sx - halb, sy + halb)]
        if gestrichelt:
            for i in range(4):
                self._gestrichelt(ecken[i], ecken[(i + 1) % 4], farbe, 3)
        else:
            pygame.draw.rect(self.bild, farbe, (sx - halb, sy - halb, 2 * halb, 2 * halb), 2)
        if oben:
            pygame.draw.line(self.bild, farbe, (sx, sy), self._bildschirm(*b.messung), 1)
        breite = self.schrift_klein.size(text)[0]  # links neben dem Gate, rechts steht das Ziel
        self._text(
            text, (sx - halb - 6 - breite, sy - (16 if oben else -2)), farbe, self.schrift_klein
        )

    def _farbe(self, o) -> tuple:
        if o.typ == "zivilflugzeug" or (
            o.kennung and o.kennung.strip().upper() == "FREUND"
        ):
            return BLAU
        pruefung = self._erstpruefung(o)
        if pruefung == "VERWORFEN":
            return GRAU
        if pruefung == "BESTÄTIGT":
            return ORANGE
        if self.welt is not None and math.hypot(*self._lage(o)[:2]) > self.welt.radar_reichweite_m:
            return GRAU  # außerhalb der Radarreichweite: das Radar sieht es (noch) nicht
        return GRUEN

    def _symbol(self, o, x: float, y: float, beschriftung: bool = True) -> None:
        ox, oy, ovx, ovy = self._lage(o)
        winkel = math.atan2(ovx, ovy)
        richtung = (math.sin(winkel), -math.cos(winkel))
        farbe = self._farbe(o)
        g = 8
        if o.typ == "drohne":
            pygame.draw.polygon(
                self.bild, farbe, [(x, y - g), (x + g, y), (x, y + g), (x - g, y)], 2
            )
        elif o.typ == "scud":
            spitze = (x + richtung[0] * 14, y + richtung[1] * 14)
            heck = (x - richtung[0] * 10, y - richtung[1] * 10)
            pygame.draw.line(self.bild, farbe, heck, spitze, 4)
            for _ in range(4):
                fx = (
                    heck[0]
                    - richtung[0] * random.uniform(2, 14)
                    + random.uniform(-3, 3)
                )
                fy = (
                    heck[1]
                    - richtung[1] * random.uniform(2, 14)
                    + random.uniform(-3, 3)
                )
                pygame.draw.circle(self.bild, ORANGE, (int(fx), int(fy)), 2)
        elif o.typ == "vogel":
            pygame.draw.lines(self.bild, farbe, False, [(x - 6, y - 3), (x, y + 2), (x + 6, y - 3)], 2)
        elif o.typ == "taeuschkoerper":
            pygame.draw.line(self.bild, farbe, (x - 6, y - 6), (x + 6, y + 6), 2)
            pygame.draw.line(self.bild, farbe, (x - 6, y + 6), (x + 6, y - 6), 2)
        elif o.typ == "zivilflugzeug":
            pygame.draw.circle(self.bild, farbe, (int(x), int(y)), g, 2)
            self._text("Z", (x, y), farbe, self.schrift_klein, True)
        else:
            quer = (-richtung[1], richtung[0])
            spitze = (x + richtung[0] * g * 1.4, y + richtung[1] * g * 1.4)
            links = (
                x - richtung[0] * g + quer[0] * g * 0.8,
                y - richtung[1] * g + quer[1] * g * 0.8,
            )
            rechts = (
                x - richtung[0] * g - quer[0] * g * 0.8,
                y - richtung[1] * g - quer[1] * g * 0.8,
            )
            pygame.draw.polygon(
                self.bild,
                farbe,
                [spitze, links, rechts],
                2 if o.typ == "flugzeug" else 0,
            )
        if beschriftung:
            status = {
                "BESTÄTIGT": "BESTÄTIGT",
                "VERWORFEN": "VERWORFEN – wird ignoriert",
                "FREUND": "FREUND",
            }.get(self._erstpruefung(o) or "", "")
            if not status and self.welt and math.hypot(ox, oy) > self.welt.radar_reichweite_m:
                status = "– außerhalb der Radarreichweite"
            self._text(f"{o.name} {status}", (x + 12, y - 8), farbe, self.schrift_klein)
            # Was das Radar über das Ziel weiß: Position (Radar = Ursprung) und Bewegung
            klein = tuple(int(c * 0.75) for c in farbe)
            self._text(
                f"x {round(ox / 1000, 1) + 0:+.1f} km  y {round(oy / 1000, 1) + 0:+.1f} km",
                (x + 12, y + 5),
                klein,
                self.schrift_klein,
            )
            self._text(
                f"{math.hypot(ovx, ovy):.0f} m/s  Kurs {kurs_text(ovx, ovy)}  {o.radarquerschnitt_m2:g} m²",
                (x + 12, y + 18),
                klein,
                self.schrift_klein,
            )

    # ---------------------------------------------------------------- Analyse

    def _gestrichelt(self, a, b, farbe, laenge: int = 8) -> None:
        dx, dy = b[0] - a[0], b[1] - a[1]
        strecke = math.hypot(dx, dy)
        for i in range(0, int(strecke), laenge * 2):
            t1, t2 = i / strecke, min(1.0, (i + laenge) / strecke)
            pygame.draw.line(
                self.bild,
                farbe,
                (a[0] + dx * t1, a[1] + dy * t1),
                (a[0] + dx * t2, a[1] + dy * t2),
                2,
            )

    def _strahl_szene(
        self, rahmen: pygame.Rect, b, objekt, zeit: float, gross: bool
    ) -> None:
        """Strahlansicht der Prüfung (wie das Patriot-Schema „Acquire – Validate – Track“).

        Der Radarstrahl führt von der Batterie (unten rechts) zum Ziel. Gezeigt wird nur der
        Abschnitt um die interessante Entfernung, maßstabsgetreu; der Weg bis dorthin ist
        gekürzt. Schritt 1: ganzer Strahl wird abgesucht. Schritt 2: nur das Range Gate um die
        Vorhersage wird ausgewertet. Schritt 3: Ziel drin oder daneben.
        """
        schritt = (
            1 if zeit < STRAHL_SCHRITT_S else (2 if zeit < 2 * STRAHL_SCHRITT_S else 3)
        )
        verworfen = b.ergebnis == "VERWORFEN"
        farbe_gate = ROT if verworfen else GRUEN

        # Entfernungen entlang des Strahls (Richtung: Batterie → Messung)
        bezug = b.messung if math.hypot(*b.messung) > 0 else b.mitte
        laenge = math.hypot(*bezug) or 1.0
        ux, uy = bezug[0] / laenge, bezug[1] / laenge

        def entlang(p) -> float:
            return p[0] * ux + p[1] * uy

        def quer(p) -> float:
            return p[0] * uy - p[1] * ux

        d_erf, d_mitte, d_mess = (
            entlang(b.erfassung),
            entlang(b.mitte),
            entlang(b.messung),
        )
        werte = [d_mitte - RANGE_GATE_M, d_mitte + RANGE_GATE_M, d_mess, d_erf]
        dmin, dmax = min(werte), max(werte)
        if (
            dmax - dmin > 6000
        ):  # riesiger Versatz: Ausschnitt um das Range Gate begrenzen
            dmin, dmax = d_mitte - 3000, d_mitte + 3000
        rand = max(150.0, 0.2 * (dmax - dmin))
        dmin, dmax = dmin - rand, dmax + rand
        if dmax - dmin < 900:
            mitte = (dmin + dmax) / 2
            dmin, dmax = mitte - 450, mitte + 450

        # Bildschirmgeometrie: Batterie unten rechts, Strahl nach links oben
        if gross:
            batterie = (rahmen.right - 70, rahmen.top + 470)
            ende = (rahmen.left + 50, rahmen.top + 70)
        else:
            batterie = (rahmen.right - 30, rahmen.bottom - 62)
            ende = (rahmen.left + 18, rahmen.top + 40)
        sx, sy = ende[0] - batterie[0], ende[1] - batterie[1]
        gesamt = math.hypot(sx, sy)
        ex, ey = sx / gesamt, sy / gesamt
        nx, ny = -ey, ex
        s0, s1 = 0.24 * gesamt, gesamt
        px_pro_m = (s1 - s0) / (dmax - dmin)

        def breite(s: float) -> float:
            return gesamt * (0.012 + 0.075 * s / gesamt)

        def punkt(s: float, seitlich: float = 0.0) -> tuple[float, float]:
            return (
                batterie[0] + ex * s + nx * seitlich,
                batterie[1] + ey * s + ny * seitlich,
            )

        def s_von(d: float) -> float:
            return s0 + (min(max(d, dmin), dmax) - dmin) * px_pro_m

        def flaeche(s_a: float, s_b: float, farbe: tuple, alpha: int) -> None:
            ecken = [
                punkt(s_a, breite(s_a)),
                punkt(s_b, breite(s_b)),
                punkt(s_b, -breite(s_b)),
                punkt(s_a, -breite(s_a)),
            ]
            schicht = pygame.Surface((BREITE, HOEHE), pygame.SRCALPHA)
            pygame.draw.polygon(schicht, (*farbe, alpha), ecken)
            self.bild.blit(schicht, (0, 0))
            pygame.draw.polygon(self.bild, farbe, ecken, 1)

        schrift = self.schrift_klein
        # gekürzter Anfang des Strahls
        for seite in (1, -1):
            self._gestrichelt(
                punkt(18, seite * breite(18)),
                punkt(s0 - 14, seite * breite(s0 - 14)),
                GRUEN_DUNKEL,
                5,
            )
        bruch = s0 - 7
        for k in (-1, 1):
            pygame.draw.line(
                self.bild,
                GRUEN_MITTEL,
                punkt(bruch - 4 + 4 * k, -breite(bruch) - 6),
                punkt(bruch + 4 + 4 * k, breite(bruch) + 6),
                2,
            )
        if gross:
            self._text(
                f"gekürzt: {dmin / 1000:.1f} km",
                punkt(s0 * 0.55, breite(s0) + 18),
                GRAU,
                schrift,
            )

        # Strahl und Range Gate
        flaeche(s0, s1, GRUEN_MITTEL, 95 if schritt == 1 else 28)
        if schritt >= 2:
            flaeche(
                s_von(d_mitte - RANGE_GATE_M),
                s_von(d_mitte + RANGE_GATE_M),
                farbe_gate,
                175,
            )

        # Entfernungsskala
        roh = (dmax - dmin) / (6 if gross else 3)
        stufe = min(
            (s for s in (25, 50, 100, 250, 500, 1000, 2000)), key=lambda s: abs(s - roh)
        )
        d = math.ceil(dmin / stufe) * stufe
        while d <= dmax:
            s = s_von(d)
            a, z = punkt(s, -breite(s) - 2), punkt(s, -breite(s) - 8)
            pygame.draw.line(self.bild, GRUEN_DUNKEL, a, z, 1)
            self._text(
                f"{d:,.0f} m".replace(",", " "),
                punkt(s, -breite(s) - 20),
                GRUEN_MITTEL,
                schrift,
                True,
            )
            d += stufe

        # Batterie
        bx, by = batterie
        pygame.draw.rect(self.bild, BLAU, (bx - 18, by + 4, 36, 12), 2)
        pygame.draw.line(self.bild, BLAU, (bx, by + 4), (bx - 6, by - 10), 2)
        pygame.draw.circle(self.bild, BLAU, (int(bx - 8), int(by - 12)), 6, 2)
        if gross:
            self._text("Batterie", (bx - 30, by + 20), BLAU, schrift)

        # Ziel: im Schritt 1 an der Erfassung, danach an der Messung
        d_ziel = d_erf if schritt == 1 else d_mess
        punkt_ziel = b.erfassung if schritt == 1 else b.messung
        s_ziel = s_von(d_ziel)
        seitlich = max(
            -breite(s_ziel), min(breite(s_ziel), quer(punkt_ziel) * px_pro_m)
        )
        zx, zy = punkt(s_ziel, seitlich)
        g = 11 if gross else 7
        spitze = (zx - ex * g, zy - ey * g)  # fliegt Richtung Batterie
        links = (zx + ex * g + nx * g * 0.6, zy + ey * g + ny * g * 0.6)
        rechts = (zx + ex * g - nx * g * 0.6, zy + ey * g - ny * g * 0.6)
        pygame.draw.polygon(self.bild, ORANGE, [spitze, links, rechts])
        if d_ziel != min(max(d_ziel, dmin), dmax):
            self._text(
                "Ziel liegt noch weiter weg",
                punkt(s_ziel, breite(s_ziel) + 30),
                ORANGE,
                schrift,
                True,
            )
        name_pos = punkt(s_ziel, breite(s_ziel) + (24 if gross else 14))
        self._text(objekt.name, name_pos, ORANGE, schrift, True)

        # Abstand Range Gate ↔ Ziel
        if schritt >= 3 and verworfen:
            versatz_y = breite(max(s_ziel, s_von(d_mitte))) + (48 if gross else 28)
            a, z = punkt(s_von(d_mitte), versatz_y), punkt(s_ziel, versatz_y)
            pygame.draw.line(self.bild, ROT, a, z, 2)
            for p in (a, z):
                pygame.draw.circle(self.bild, ROT, (int(p[0]), int(p[1])), 3)
            mitte_pfeil = ((a[0] + z[0]) / 2, (a[1] + z[1]) / 2)
            self._text(
                f"{b.versatz_m:,.0f} m daneben".replace(",", " "),
                (mitte_pfeil[0], mitte_pfeil[1] + (14 if gross else 10)),
                ROT,
                self.schrift_fett if gross else schrift,
                True,
            )

        if not gross:
            self._text(
                f"{objekt.name}: {b.ergebnis}",
                (rahmen.left + 6, rahmen.bottom - 40),
                farbe_gate,
                schrift,
            )
            self._text(
                f"Ziel {b.versatz_m:.0f} m neben der Gate-Mitte (erlaubt ±125 m)",
                (rahmen.left + 6, rahmen.bottom - 22),
                farbe_gate,
                schrift,
            )
            return

        # Erklärung unten
        kasten = pygame.Rect(
            rahmen.left + 10, rahmen.bottom - 200, rahmen.width - 20, 190
        )
        schleier = pygame.Surface(kasten.size, pygame.SRCALPHA)
        schleier.fill((0, 0, 0, 220))
        self.bild.blit(schleier, kasten.topleft)
        pygame.draw.rect(
            self.bild, farbe_gate if schritt >= 3 else GRUEN_MITTEL, kasten, 1
        )
        x, y = kasten.x + 12, kasten.y + 10
        self._text(
            f"STRAHLANSICHT · PRÜFUNG {objekt.name.upper()} · T+{b.t} s",
            (x, y),
            GRUEN,
            self.schrift_fett,
        )

        def m(wert: float) -> str:
            return f"{wert:,.0f} m".replace(",", " ")

        zeilen = [
            (
                "1",
                GRUEN,
                f"Erfassen (T+{b.t - 1} s): Das Radar sucht den ganzen Strahl ab und findet das Ziel bei {m(d_erf)}.",
            ),
            (
                "2",
                farbe_gate,
                f"Bestätigen (T+{b.t} s): Das Radar schaut nur noch im Range Gate nach: {m(d_mitte - RANGE_GATE_M)} bis {m(d_mitte + RANGE_GATE_M)}.",
            ),
        ]
        if verworfen:
            zeilen.append(
                (
                    "3",
                    ROT,
                    f"Das Ziel ist bei {m(d_mess)} – {m(b.versatz_m)} daneben. Fehlalarm: Das Ziel wird ignoriert. Die Feuerleitung prüft nur dieses eine Mal – graue Gates danach sind nur eine Kontrollrechnung.",
                )
            )
        elif b.ergebnis == "FREUND":
            zeilen.append(
                (
                    "3",
                    BLAU,
                    f"Das Ziel ist bei {m(d_mess)} – im Range Gate. Es meldet sich als Freund: nicht bekämpfen.",
                )
            )
        else:
            zeilen.append(
                (
                    "3",
                    GRUEN,
                    f"Das Ziel ist bei {m(d_mess)} – im Range Gate. Bestätigt: Es wird verfolgt und bekämpft.",
                )
            )
        zeile_y = y + 30
        for nr, (num, f, text) in enumerate(zeilen, start=1):
            if nr > schritt:
                break
            self._text(num, (x, zeile_y), f, self.schrift_fett)
            for teil in self._umbrechen(text, kasten.width - 50, schrift):
                self._text(teil, (x + 22, zeile_y + 1), WEISS, schrift)
                zeile_y += 17
            zeile_y += 6
        self._text(
            "LEERTASTE = weiter · A = Analyse aus · Strahl bis zum Ausschnitt gekürzt",
            (x, kasten.bottom - 22),
            GRAU,
            schrift,
        )

    # ---------------------------------------------------------------- Seitenleiste

    def _panel(self) -> None:
        w, m = self.welt, self.mission
        x = PANEL_X
        pygame.draw.line(self.bild, GRUEN_DUNKEL, (x - 15, 30), (x - 15, HOEHE - 30))
        self._text(f"MISSION {m['nr']} · {m['titel'].upper()}", (x, 34), ORANGE)
        ticks = w.start_ticks + int(self.T * 10)  # angezeigte Zeit (die Welt rechnet voraus)
        stunden, rest = divmod(ticks // 10, 3600)
        self._text(
            f"Systemlaufzeit {stunden:>3} h {rest // 60:02d} min {rest % 60:02d} s",
            (x, 64),
        )
        self._text(
            f"Uhrfehler      {self.zeitfehler:+.4f} s",
            (x, 86),
            ORANGE if abs(self.zeitfehler) > 0.01 else GRUEN,
        )
        gezeigt = [(a["fenster"], w.objekte[nr]) for nr, a in self.anzeige.items() if a["fenster"]]
        letzte_b, letzte = max(gezeigt, key=lambda e: e[0].t, default=(None, None))
        if letzte:
            b = letzte_b
            self._text(
                f"Fensterversatz {b.versatz_m:>7.0f} m",
                (x, 108),
                ROT if b.ergebnis == "VERWORFEN" else GRUEN,
            )
        gestartet = sum(
            1
            for r in w.raketen
            if self._ortszeit(self.nummer[id(r.ziel)]) >= r.start_s + START_S
        )
        self._text(f"Abfangraketen  {w.mission.get('raketen', 4) - gestartet}", (x, 130))
        analyse = "an" if self.analyse_an else "aus"
        self._text(
            f"Tempo ×{self.tempo:.1f}   T+{int(self.T)} s   Analyse {analyse}",
            (x, 150),
            GRAU,
            self.schrift_klein,
        )
        self._text(
            f"V {self._lautstaerke_text()}   R Bereich ×{self.anzeige_faktor:g}",
            (x, 164),
            GRAU,
            self.schrift_klein,
        )

        # Letzte Prüfung als kleine Strahlansicht
        rahmen = pygame.Rect(x, 180, 390, 300)
        pygame.draw.rect(self.bild, GRUEN_DUNKEL, rahmen, 1)
        self._text(
            "LETZTE PRÜFUNG (Strahlansicht)",
            (x + 4, 184),
            GRUEN_MITTEL,
            self.schrift_klein,
        )
        if letzte:
            self.bild.set_clip(rahmen)
            self._strahl_szene(rahmen, letzte_b, letzte, 99.0, gross=False)
            self.bild.set_clip(None)

        self._text("FUNKVERKEHR", (x, 500), GRUEN_MITTEL, self.schrift_klein)
        zeilen = []
        for text, farbe, alter in self.funk:
            hell = 1.0 if alter < 4 else 0.55
            farbe = tuple(int(c * hell) for c in farbe)
            for i, teil in enumerate(self._umbrechen(text, 390, self.schrift_klein)):
                zeilen.append(("   " + teil if i else teil, farbe))
        platz = (HOEHE - 60 - 520) // 16
        for i, (teil, farbe) in enumerate(zeilen[-platz:]):
            self._text(teil, (x, 520 + i * 16), farbe, self.schrift_klein)
        self._text(
            "LEER Pause · +/- Tempo · A Analyse · M Menü · ESC",
            (x, HOEHE - 44),
            GRAU,
            self.schrift_klein,
        )

    def _ende(self) -> None:
        schleier = pygame.Surface((BREITE, HOEHE), pygame.SRCALPHA)
        schleier.fill((0, 0, 0, 190))
        self.bild.blit(schleier, (0, 0))
        if self.absturz:
            self._text(
                "ABSTURZ DER FEUERLEITUNG",
                (BREITE // 2, 120),
                ROT,
                self.schrift_titel,
                True,
            )
            for i, zeile in enumerate(self.absturz.strip().splitlines()[-14:]):
                self._text(zeile[:130], (60, 190 + i * 20), ORANGE, self.schrift_klein)
            self._text(
                "Der Fehler liegt in deinem Code (siehe letzte Zeilen). ENTER = nochmal · M = Menü",
                (BREITE // 2, HOEHE - 70),
                GRAU,
                self.schrift,
                True,
            )
            return
        e = self.ergebnis
        if e.bestanden:
            self._text(
                "MISSION ERFÜLLT", (BREITE // 2, 200), GRUEN, self.schrift_titel, True
            )
            text = self.mission["texte"]["erfolg"]
        else:
            self._text(
                "MISSION GESCHEITERT", (BREITE // 2, 200), ROT, self.schrift_titel, True
            )
            text = self.mission["texte"]["misserfolg"]
        for i, zeile in enumerate(self._umbrechen(text, 900, self.schrift_gross)):
            self._text(
                zeile, (BREITE // 2, 280 + i * 40), WEISS, self.schrift_gross, True
            )
        for i, grund in enumerate(e.gruende[:4]):
            self._text(
                f"• {grund}", (BREITE // 2, 420 + i * 26), ORANGE, self.schrift, True
            )
        self._text(
            f"Laufzeit {e.laufzeit_h:.1f} h · Uhrfehler {e.zeitfehler_s:.4f} s · größter Fensterversatz {e.max_versatz_m:.0f} m",
            (BREITE // 2, 540),
            GRUEN_MITTEL,
            self.schrift,
            True,
        )
        if self.mission.get("nr") == 11:
            self._text(
                "Laufzeit: 0 / 8 / 2 / 1 = 0 / 8 / 20 / 100 h   ·   Ziel: D / F / S",
                (BREITE // 2, 590),
                GRAU,
                self.schrift,
                True,
            )
        self._text(
            "ENTER = nochmal (neue Lage) · M = Menü · ESC = Ende",
            (BREITE // 2, 630),
            GRUEN,
            self.schrift,
            True,
        )
        self._text(
            "L = Lagekarte: Punkte holen und nächste Mission freischalten",
            (BREITE // 2, 662),
            GRUEN_MITTEL if e.bestanden else GRAU,
            self.schrift,
            True,
        )


def main(argumente: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Radar-Simulator der Operation Zeitdrift"
    )
    parser.add_argument("--mission")
    parser.add_argument("--src", default="src")
    parser.add_argument("--laufzeit-h", type=float)
    parser.add_argument("--geschwindigkeit", type=float)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--demo", action="store_true", help="Lehrkraft-Demo: Mission 1")
    parser.add_argument(
        "--loesung",
        action="store_true",
        help="Lösungsversion verwenden (Lehrkraftpaket)",
    )
    parser.add_argument(
        "--alle", action="store_true", help="alle Missionen freischalten (Lehrkraft)"
    )
    parser.add_argument(
        "--ohne-analyse",
        action="store_true",
        help="Prüfungen nicht anhalten und zeigen",
    )
    parser.add_argument("--stumm", action="store_true")
    parser.add_argument("--auto", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--screenshot", help=argparse.SUPPRESS)
    parser.add_argument(
        "--foto-bei", type=int, nargs="*", default=[], help=argparse.SUPPRESS
    )
    args = parser.parse_args(argumente)

    if sys.stderr is None:  # pythonw (Doppelklick): keine Konsole → Fehler in eine Datei
        log = WURZEL / "einsatzzentrale" / ".einsatz" / "simulator.log"
        log.parent.mkdir(exist_ok=True)
        sys.stdout = sys.stderr = open(log, "w", encoding="utf-8")

    src = WURZEL / "lehrkraft" / "loesungen" / "src" if args.loesung else Path(args.src)
    if not src.is_absolute():
        src = WURZEL / src
    if not (src / "feuerleitung").exists():
        print(f"Feuerleitung nicht gefunden: {src}")
        return 1
    sys.path.insert(0, str(src))
    Simulator(args).lauf()
    return 0


if __name__ == "__main__":
    sys.exit(main())
