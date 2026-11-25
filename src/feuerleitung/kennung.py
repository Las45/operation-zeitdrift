"""Freund-Feind-Kennung.

Eigene und verbündete Luftfahrzeuge antworten auf die Abfrage mit „FREUND“, zivile
mit „ZIVIL“. Wer nicht antwortet (Kennung None), gilt als Feind.
"""

FEIND = "FEIND"
FREUND = "FREUND"
ZIVIL = "ZIVIL"


def einstufen(kennung: str | None) -> str:
    """Stuft eine Transponder-Antwort als FEIND, FREUND oder ZIVIL ein."""
    if kennung is None:
        return FEIND
    antwort = kennung.strip()
    if antwort.upper() == FREUND:
        return FREUND
    if antwort.upper() == ZIVIL:
        return ZIVIL
    return FEIND


def ist_feind(kennung: str | None) -> bool:
    """True, wenn das Ziel bekämpft werden darf."""
    return einstufen(kennung) == FEIND
