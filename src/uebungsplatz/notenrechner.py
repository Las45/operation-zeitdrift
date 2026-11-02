"""Notenrechner – genau so, wie diese Übung benotet wird.

Regeln:
    - Prozent = Punkte / Höchstpunkte · 100, auf eine Nachkommastelle gerundet.
    - Punkte müssen zwischen 0 und den Höchstpunkten liegen, Höchstpunkte > 0,
      sonst ValueError.
    - Note: ab 87,5 % → 1, ab 75 % → 2, ab 62,5 % → 3, ab 50 % → 4, darunter → 5.
      Die Grenzen gehören zur besseren Note (87,5 % ist ein Sehr gut).
    - Prozentwerte außerhalb von 0 … 100 → ValueError.
"""

GRENZEN = [(87.5, 1), (75.0, 2), (62.5, 3), (50.0, 4)]


def prozent(punkte: float, hoechstpunkte: float) -> float:
    """Erreichte Prozent, auf eine Nachkommastelle gerundet."""
    if hoechstpunkte <= 0:
        raise ValueError("Höchstpunkte müssen größer als 0 sein")
    if punkte < 0 or punkte > hoechstpunkte:
        raise ValueError("Punkte liegen außerhalb des erlaubten Bereichs")
    return round(punkte / hoechstpunkte * 100, 1)


def note(prozentwert: float) -> int:
    """Note (1 … 5) für einen Prozentwert."""
    if prozentwert < 0 or prozentwert > 100:
        raise ValueError("Prozent müssen zwischen 0 und 100 liegen")
    for grenze, n in GRENZEN:
        if prozentwert >= grenze:
            return n
    return 5


def note_fuer_punkte(punkte: float, hoechstpunkte: float) -> int:
    """Note direkt aus den Punkten."""
    return note(prozent(punkte, hoechstpunkte))
