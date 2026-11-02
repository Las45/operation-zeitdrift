"""Note, Rang und Prüfzellen – reine Funktionen ohne Seiteneffekte."""

from __future__ import annotations


def note_fuer(prozent: float, konfig: dict) -> tuple[int, str]:
    """Österreichische Note für einen Prozentwert (auf eine Nachkommastelle gerundet)."""
    prozent = round(prozent, 1)
    for grenze, note, text in konfig["noten"]:
        if prozent >= grenze:
            return note, text
    return 5, "Nicht genügend"


def rang_fuer(punkte: float, konfig: dict) -> str:
    rang = konfig["raenge"][0][1]
    for grenze, name in konfig["raenge"]:
        if punkte >= grenze:
            rang = name
    return rang


def _als_zahl(wert) -> float | None:
    if isinstance(wert, bool):
        return None
    if isinstance(wert, (int, float)):
        return float(wert)
    try:
        return float(str(wert).strip().replace(",", "."))
    except ValueError:
        return None


def zelle_richtig(spez: dict, wert) -> bool:
    """Vergleicht die Antwort einer Prüfzelle mit dem erwarteten Wert."""
    if spez["typ"] == "text":
        text = str(wert).strip().replace(" ", "").replace(",", ".").lower()
        for praefix in spez.get("praefixe", []):
            if text.startswith(praefix):
                text = text[len(praefix) :]
        return text == spez["wert"]
    zahl = _als_zahl(wert)
    if zahl is None:
        return False
    if spez.get("betrag"):
        zahl = abs(zahl)
    toleranz = abs(spez["wert"]) * spez.get("toleranz_rel", 0) + spez.get(
        "toleranz_abs", 0
    )
    return abs(zahl - spez["wert"]) <= toleranz
