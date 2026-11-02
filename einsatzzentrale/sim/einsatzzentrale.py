"""Einsatzzentrale im Simulatorfenster: einsatz.py-Befehle laufen lassen und ihre Ausgabe zeigen.

Die Wertung bleibt vollständig in ``einsatz.py`` – das Fenster startet nur die Befehle
(``status``, ``check``, ``hinweis`` …) als eigenen Prozess und zeigt die Ausgabe im Terminal-Look.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

SYSTEM = Path(__file__).resolve().parent.parent  # einsatzzentrale/
WURZEL = SYSTEM.parent

GRUEN = (90, 255, 140)
ORANGE = (255, 150, 40)
ROT = (255, 70, 60)
GRAU = (110, 130, 115)

_ANSI = re.compile(r"\x1b\[([0-9;]*)m")
_ANSI_FARBEN = {"92": GRUEN, "38;5;208": ORANGE, "91": ROT, "90": GRAU}
# Zeichen, die Courier New nicht hat → Ersatz aus der Schrift
_ERSATZ = str.maketrans({"✔": "√", "✘": "x", "▶": "►", "★": "*"})

# Aktion unter der Ausgabe: (Taste als Buchstabe, Beschriftung, Funktion ohne Argumente)
Aktion = tuple[str, str, object]


def python_befehl() -> str:
    """python.exe statt pythonw.exe, damit die Kindprozesse eine (unsichtbare) Konsole haben."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and exe.with_name("python.exe").exists():
        return str(exe.with_name("python.exe"))
    return str(exe)


def einsatz(*argumente: str) -> list[str]:
    return [python_befehl(), str(SYSTEM / "einsatz.py"), *argumente]


def fortschritt() -> dict:
    try:
        return json.loads(
            (SYSTEM / ".einsatz" / "fortschritt.json").read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError):
        return {}


def hinweis_abzug() -> list[int]:
    try:
        konfig = json.loads((SYSTEM / "einsatz_config.json").read_text(encoding="utf-8"))
        return list(konfig["hinweis_abzug"])
    except (OSError, json.JSONDecodeError, KeyError):
        return [0, 0, 1, 2]


def oeffnen(pfad: Path) -> str | None:
    """Öffnet Datei oder Ordner mit dem Standardprogramm. Liefert eine Fehlermeldung oder None."""
    try:
        os.startfile(str(pfad))  # type: ignore[attr-defined]  # nur Windows
    except (OSError, AttributeError) as fehler:
        return f"Konnte {pfad.name} nicht öffnen: {fehler}"
    return None


def im_explorer_zeigen(pfad: Path) -> None:
    subprocess.Popen(["explorer", "/select,", str(pfad)])


def farbzeile(text: str) -> list[tuple[str, tuple]]:
    """Zerlegt eine Zeile mit ANSI-Farbcodes in (Text, Farbe)-Stücke.

    Zeilen ohne Farbcodes (unittest) werden nach Inhalt gefärbt: Fehler rot, Übersprungenes grau.
    """
    if not _ANSI.search(text):
        if re.search(r"\b(FAIL|ERROR|FAILED)\b|^Traceback|Error:", text):
            return [(text.translate(_ERSATZ), ROT)] if text else []
        if re.search(r"skipped|expected failure", text):
            return [(text.translate(_ERSATZ), GRAU)] if text else []
    stuecke, farbe, pos = [], GRUEN, 0
    for treffer in _ANSI.finditer(text):
        if treffer.start() > pos:
            stuecke.append((text[pos : treffer.start()], farbe))
        code = treffer.group(1)
        if code in ("0", ""):
            farbe = GRUEN
        elif code in _ANSI_FARBEN:
            farbe = _ANSI_FARBEN[code]
        pos = treffer.end()
    if pos < len(text):
        stuecke.append((text[pos:], farbe))
    return [(t.translate(_ERSATZ), f) for t, f in stuecke if t]


class Konsole:
    """Führt Befehle nacheinander in einem Hintergrund-Thread aus und sammelt die Ausgabe."""

    def __init__(
        self, titel: str, befehle: list[list[str]], danach=None, zeichen_pro_zeile: int = 110
    ) -> None:
        self.titel = titel
        self.zeilen: list[list[tuple[str, tuple]]] = []
        self.fertig = False
        self.erfolg = False
        self.aktionen: list[Aktion] = []
        self.danach = danach  # wird im Hauptthread aufgerufen, sobald alles fertig ist
        self.breite = zeichen_pro_zeile
        self._prozess: subprocess.Popen | None = None
        self._abgebrochen = False
        threading.Thread(target=self._laufen, args=(befehle,), daemon=True).start()

    def _anhaengen(self, text: str) -> None:
        stuecke = farbzeile(text.rstrip("\r\n"))
        zeile: list[tuple[str, tuple]] = []
        laenge = 0
        for teil, farbe in stuecke or [("", GRUEN)]:
            while laenge + len(teil) > self.breite:  # lange Zeilen umbrechen
                rest = self.breite - laenge
                zeile.append((teil[:rest], farbe))
                self.zeilen.append(zeile)
                zeile, laenge, teil = [], 0, "    " + teil[rest:]
            zeile.append((teil, farbe))
            laenge += len(teil)
        self.zeilen.append(zeile)

    def _laufen(self, befehle: list[list[str]]) -> None:
        umgebung = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
        umgebung.pop("NO_COLOR", None)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        erfolg = True
        for befehl in befehle:
            if self._abgebrochen:
                break
            try:
                self._prozess = subprocess.Popen(
                    befehl,
                    cwd=WURZEL,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=umgebung,
                    creationflags=flags,
                )
            except OSError as fehler:
                self._anhaengen(f"\x1b[91mStart fehlgeschlagen: {fehler}\x1b[0m")
                erfolg = False
                break
            for zeile in self._prozess.stdout:
                self._anhaengen(zeile)
            erfolg = self._prozess.wait() == 0 and erfolg
        if self._abgebrochen:
            self._anhaengen("\x1b[38;5;208mAbgebrochen.\x1b[0m")
        self.erfolg = erfolg and not self._abgebrochen
        self.fertig = True

    def abbrechen(self) -> None:
        self._abgebrochen = True
        if self._prozess and self._prozess.poll() is None:
            # ganzen Prozessbaum beenden (einsatz.py startet eigene Testläufe)
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(self._prozess.pid)],
                capture_output=True,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
