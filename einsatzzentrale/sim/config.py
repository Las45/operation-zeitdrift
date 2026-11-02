"""Parameter des Simulators (abstrahiert, keine echten Systemdaten).

Abgestimmt mit feuerleitung/parameter.py: Suchfenster ±5 Zellen à 25 m = ±125 m.
Die Batterie-Software rechnet bei 100 h Laufzeit mit einem Zeitfehler von ca. 0,34 s
(0,1 nach 23 Binärstellen abgeschnitten, M11). Das Radar stempelt seine Meldungen mit einer
genauen Uhr – die Differenz „jetzt − Erfassung“ ist deshalb um den vollen Zeitfehler falsch.
Damit verschiebt sich das Fenster bei 100 h um:

    Drohne      50 m/s  →  ≈  17 m   → bleibt im Fenster
    Flugzeug   250 m/s  →  ≈  86 m   → bleibt im Fenster
    Scud      1700 m/s  →  ≈ 580 m   → weit daneben

Bei 20 h liegt die Scud ≈ 115 m daneben – knapp noch im Fenster.
"""

# Zeit zwischen zwei Radarscans in Sekunden (= 10 Ticks).
SCAN_INTERVALL_S = 1
TICKS_PRO_SCAN = 10

# Der Hardware-Zeitgeber ist ein 20-Bit-Zähler (muss zu feuerleitung.systemzeit passen).
REGISTER_UMFANG = 2**20

# Flugzeit der Abfangrakete bis zum Treffer.
ABFANG_DAUER_S = 3

# Kommt ein Ziel der Batterie näher als das, schlägt es ein.
SCHUTZZONE_M = 500

# Auflösung des Radars (muss zu feuerleitung.parameter passen).
AUFLOESUNG_M = 25

# Typische Geschwindigkeiten in m/s (für Anzeige und Rückblick in Mission 11).
GESCHWINDIGKEIT_MS = {
    "drohne": 50,
    "flugzeug": 250,
    "zivilflugzeug": 250,
    "marschflugkoerper": 250,
    "scud": 1700,
    "taeuschkoerper": 250,
}

# Sicherheitsgrenze für die Dauer eines Einsatzes in Sekunden.
MAX_EINSATZDAUER_S = 600

# Nach dem letzten entschiedenen Ziel läuft die Simulation noch so lange weiter.
NACHLAUF_S = 5
