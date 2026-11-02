"""Umrechnung zwischen Einheiten."""


def kmh_zu_ms(kmh: float) -> float:
    """Rechnet km/h in m/s um."""
    return kmh * 3600 / 1000


def ms_zu_kmh(ms: float) -> float:
    """Rechnet m/s in km/h um."""
    return ms * 3600 / 1000


def km_zu_m(km: float) -> float:
    """Rechnet Kilometer in Meter um."""
    return km * 1000


def m_zu_km(m: float) -> float:
    """Rechnet Meter in Kilometer um."""
    return m / 1000
