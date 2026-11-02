"""Führt Testdateien in einem eigenen Prozess aus und liefert das Ergebnis je Datei.

Eigener Prozess, weil
    - eine andere Version von feuerleitung geladen werden soll (PYTHONPATH),
    - Schülercode hängen kann (Zeitlimit),
    - Zustände (z. B. geteilte Listen) nicht in die Prüfung durchsickern sollen.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import unittest
from dataclasses import dataclass
from pathlib import Path

SYSTEM = Path(__file__).resolve().parent.parent  # einsatzzentrale/
WURZEL = SYSTEM.parent
_MARKE = "@@TESTLAUF@@"


@dataclass
class DateiErgebnis:
    """Ergebnis einer Testdatei."""

    tests: int = 0
    fehlschlaege: int = 0
    fehler: int = 0
    zeitlimit: bool = False
    ausgabe: str = ""

    @property
    def gruen(self) -> bool:
        return (
            self.tests > 0
            and not self.fehlschlaege
            and not self.fehler
            and not self.zeitlimit
        )

    @property
    def rot(self) -> bool:
        """Mindestens ein Test ist fehlgeschlagen (ein Zeitlimit zählt nicht als rot)."""
        return (
            self.tests > 0
            and (self.fehlschlaege + self.fehler) > 0
            and not self.zeitlimit
        )


def ausfuehren(
    dateien: list[Path], pythonpath: Path | None = None, zeitlimit_s: float = 60
) -> dict[str, DateiErgebnis]:
    """Führt die Testdateien aus; pythonpath enthält das zu prüfende Paket feuerleitung."""
    if not dateien:
        return {}
    umgebung = dict(os.environ)
    umgebung["PYTHONPATH"] = str(pythonpath) if pythonpath else ""
    umgebung["PYTHONIOENCODING"] = "utf-8"
    befehl = [sys.executable, "-m", "zentrale.testlauf", *map(str, dateien)]
    try:
        lauf = subprocess.run(
            befehl,
            cwd=SYSTEM,
            env=umgebung,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=zeitlimit_s * max(1, len(dateien)) / 2 + 10,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        if len(dateien) == 1:
            return {
                str(dateien[0]): DateiErgebnis(
                    zeitlimit=True, ausgabe="Zeitlimit überschritten"
                )
            }
        ergebnis = {}
        for datei in dateien:
            ergebnis.update(ausfuehren([datei], pythonpath, zeitlimit_s))
        return ergebnis
    if _MARKE not in lauf.stdout:
        text = (lauf.stderr or lauf.stdout)[-2000:]
        return {str(d): DateiErgebnis(fehler=1, tests=1, ausgabe=text) for d in dateien}
    roh = json.loads(lauf.stdout.split(_MARKE, 1)[1])
    return {name: DateiErgebnis(**werte) for name, werte in roh.items()}


def _eine_datei(pfad: Path, nr: int) -> DateiErgebnis:
    ausgabe = io.StringIO()
    try:
        spec = importlib.util.spec_from_file_location(f"_pruefling_{nr}", pfad)
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
        suite = unittest.defaultTestLoader.loadTestsFromModule(modul)
    except Exception as fehler:  # Syntaxfehler, Importfehler, …
        return DateiErgebnis(
            tests=1, fehler=1, ausgabe=f"{type(fehler).__name__}: {fehler}"
        )
    ergebnis = unittest.TextTestRunner(stream=ausgabe, verbosity=1).run(suite)
    return DateiErgebnis(
        tests=ergebnis.testsRun,
        fehlschlaege=len(ergebnis.failures) + len(ergebnis.unexpectedSuccesses),
        fehler=len(ergebnis.errors),
        ausgabe=ausgabe.getvalue()[-3000:],
    )


def _kind(argumente: list[str]) -> None:
    # Zu prüfende Version (PYTHONPATH) zuerst, dann src/ für alles andere (z. B. uebungsplatz).
    # EINSATZ_SRC: src-Ordner des geprüften Projekts (Selbsttest, Abgaben der Schüler:innen).
    sys.path.append(os.environ.get("EINSATZ_SRC", str(WURZEL / "src")))
    ergebnisse = {}
    for nr, name in enumerate(argumente):
        ergebnisse[name] = _eine_datei(Path(name), nr).__dict__
    sys.stdout.write(_MARKE + json.dumps(ergebnisse))


if __name__ == "__main__":
    _kind(sys.argv[1:])
