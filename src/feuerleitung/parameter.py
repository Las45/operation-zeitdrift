"""Feste Kenngrößen der Batterie (abstrahiert, keine echten Systemdaten)."""

# Das Radar misst Positionen in Zellen von 25 m.
AUFLOESUNG_M = 25

# Halbe Breite des Suchfensters in Radarzellen (5 Zellen = 125 m in jede Richtung).
FENSTER_HALBE_BREITE_ZELLEN = 5

# Ziele werden erst bekämpft, wenn sie näher als diese Entfernung sind.
EINSATZREICHWEITE_M = 20_000

# Eine Meldung gehört zu einem Track, wenn sie höchstens so weit von seiner
# letzten Position entfernt ist.
ZUORDNUNGSRADIUS_M = 2_500

# Ab dieser Kursänderung zwischen zwei Meldungen gilt ein Ziel als „Kurswechsel“.
KURSWECHSEL_GRAD = 20
