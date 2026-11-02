"""Tests der Batterie. Macht feuerleitung (src/) und den Simulator (einsatzzentrale/) importierbar.

Ein bereits gesetzter PYTHONPATH hat Vorrang (so prüft einsatz.py andere Versionen).
"""

import sys
from pathlib import Path

_WURZEL = Path(__file__).resolve().parent.parent
for _pfad in (str(_WURZEL / "src"), str(_WURZEL / "einsatzzentrale")):
    if _pfad not in sys.path:
        sys.path.append(_pfad)
