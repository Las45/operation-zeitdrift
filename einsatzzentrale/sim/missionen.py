"""Laden der Missionsdateien aus dem Ordner missionen/."""

import json
from pathlib import Path

MISSIONEN_ORDNER = Path(__file__).resolve().parent.parent / "missionen"


class MissionNichtGefunden(Exception):
    """Die angeforderte Mission gibt es nicht."""


def laden(kennung: str | int) -> dict:
    """Lädt eine Mission: 1 … 11, "m3", "letzte_schicht" oder einen Pfad zu einer .json-Datei."""
    name = str(kennung)
    if name.endswith(".json"):
        with Path(name).open(encoding="utf-8") as datei:
            return json.load(datei)
    if name.isdigit():
        name = f"m{name}"
    pfad = MISSIONEN_ORDNER / f"{name}.json"
    if not pfad.exists():
        raise MissionNichtGefunden(f"Mission {kennung!r} gibt es nicht ({pfad.name}).")
    with pfad.open(encoding="utf-8") as datei:
        return json.load(datei)


def alle() -> list[dict]:
    """Alle Missionen 1 … 11 in Reihenfolge (ohne Geheimmission)."""
    return [laden(nr) for nr in range(1, 12)]
