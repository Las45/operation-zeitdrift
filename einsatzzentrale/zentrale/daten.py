"""Konfiguration, Prüfdaten, Fortschritt und Integritätsprüfung."""

from __future__ import annotations

import base64
import hashlib
import json
import zlib
from datetime import datetime
from pathlib import Path

SYSTEM_NAME = "einsatzzentrale"  # Ordner der Einsatzzentrale im Projektordner
SYSTEM = Path(__file__).resolve().parent.parent
WURZEL = SYSTEM.parent  # Projektordner (src/, tests/, notebooks/ …)
EINSATZ_ORDNER = SYSTEM / ".einsatz"
PRUEFDATEN = EINSATZ_ORDNER / "pruefdaten.bin"
FORTSCHRITT = EINSATZ_ORDNER / "fortschritt.json"
KONFIG = SYSTEM / "einsatz_config.json"

# Nur Verschleierung, keine Verschlüsselung: Wer will, kommt an die Daten – aber
# niemand stolpert zufällig über Lösungen.
_SCHLUESSEL = b"Zeitdrift-Dhahran-1991"

# Dateien des Prüfsystems, deren Veränderung die Wertung ungültig macht.
GESCHUETZT = [
    "einsatzzentrale/einsatz.py",
    "einsatzzentrale/einsatz_lib.py",
    "einsatzzentrale/einsatz_config.json",
    "einsatzzentrale/zentrale/*.py",
    "einsatzzentrale/sim/*.py",
    "einsatzzentrale/missionen/*.json",
    "tests/__init__.py",
    "tests/vorgegeben/*.py",
]


def bug_kennung(text: str) -> str:
    """Eingabe wie 'm9A', '7a' oder 'M1' → Fehlerkennung 'M9a' bzw. 'M1' (Nummer = Mission)."""
    k = text.strip().replace(" ", "").upper()
    if not k.startswith("M"):
        k = "M" + k
    return k[:-1] + k[-1].lower() if k[-1].isalpha() and len(k) > 2 else k


def bug_ordnung(kennung: str) -> tuple[int, str]:
    """Sortierschlüssel: M1 < M2 < … < M9a < M9b < M10 < M11."""
    return int(kennung[1:].rstrip("ab")), kennung


class PruefsystemFehlt(Exception):
    """Die Prüfdaten fehlen oder sind beschädigt."""


def verschleiern(daten: object) -> bytes:
    roh = zlib.compress(json.dumps(daten, ensure_ascii=False).encode("utf-8"), 9)
    gemischt = bytes(b ^ _SCHLUESSEL[i % len(_SCHLUESSEL)] for i, b in enumerate(roh))
    return base64.b64encode(gemischt)


def entschleiern(blob: bytes) -> object:
    gemischt = base64.b64decode(blob)
    roh = bytes(b ^ _SCHLUESSEL[i % len(_SCHLUESSEL)] for i, b in enumerate(gemischt))
    return json.loads(zlib.decompress(roh).decode("utf-8"))


_cache: dict[Path, dict] = {}


def pruefdaten(wurzel: Path = WURZEL) -> dict:
    """Lädt einsatzzentrale/.einsatz/pruefdaten.bin (Originalversionen, Prüftests, Hinweise, …)."""
    pfad = wurzel / SYSTEM_NAME / ".einsatz" / "pruefdaten.bin"
    if pfad not in _cache:
        try:
            daten = entschleiern(pfad.read_bytes())
        except FileNotFoundError as fehler:
            raise PruefsystemFehlt(f"{pfad} fehlt.") from fehler
        except Exception as fehler:
            raise PruefsystemFehlt(f"{pfad} ist beschädigt.") from fehler
        inhalt = json.dumps(daten["inhalt"], sort_keys=True, ensure_ascii=False)
        if hashlib.sha256(inhalt.encode("utf-8")).hexdigest() != daten["pruefsumme"]:
            raise PruefsystemFehlt(f"{pfad} wurde verändert.")
        _cache[pfad] = daten["inhalt"]
    return _cache[pfad]


def konfig(wurzel: Path = WURZEL) -> dict:
    with (wurzel / SYSTEM_NAME / "einsatz_config.json").open(encoding="utf-8") as datei:
        return json.load(datei)


def datei_hash(pfad: Path) -> str:
    """SHA-256 über den Inhalt, unabhängig von Windows-/Unix-Zeilenenden."""
    inhalt = pfad.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(inhalt).hexdigest()


def geschuetzte_dateien(wurzel: Path) -> dict[str, str]:
    """{relativer Pfad: Hash} aller geschützten Dateien."""
    ergebnis = {}
    for muster in GESCHUETZT:
        for pfad in sorted(wurzel.glob(muster)):
            if pfad.is_file():
                ergebnis[pfad.relative_to(wurzel).as_posix()] = datei_hash(pfad)
    return ergebnis


def integritaet_pruefen(wurzel: Path = WURZEL) -> list[str]:
    """Liste der veränderten, fehlenden oder hinzugefügten geschützten Dateien."""
    soll = pruefdaten(wurzel)["hashes"]
    ist = geschuetzte_dateien(wurzel)
    abweichungen = [p for p in soll if ist.get(p) != soll[p]]
    abweichungen += [p for p in ist if p not in soll]
    return sorted(abweichungen)


# ------------------------------------------------------------------ Fortschritt

LEERER_FORTSCHRITT = {
    "spitzname": None,
    "name": None,
    "klasse": None,
    "bestenliste": True,
    "hinweise": {},
    "reparaturtrupp": [],
    "pruefzellen": {},
    "missionen_bestanden": {},
    "erster_start": None,
}


def fortschritt_laden(wurzel: Path = WURZEL) -> dict:
    pfad = wurzel / SYSTEM_NAME / ".einsatz" / "fortschritt.json"
    daten = dict(LEERER_FORTSCHRITT)
    if pfad.exists():
        try:
            daten.update(json.loads(pfad.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            pass
    if daten["erster_start"] is None:
        daten["erster_start"] = jetzt()
    return daten


def fortschritt_speichern(daten: dict, wurzel: Path = WURZEL) -> None:
    pfad = wurzel / SYSTEM_NAME / ".einsatz" / "fortschritt.json"
    pfad.parent.mkdir(exist_ok=True)
    pfad.write_text(json.dumps(daten, ensure_ascii=False, indent=2), encoding="utf-8")


def jetzt() -> str:
    return datetime.now().isoformat(timespec="seconds")
