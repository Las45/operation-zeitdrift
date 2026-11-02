"""Feuerleitsoftware der Abwehrbatterie (stark vereinfachtes Übungsmodell).

Module:
    meldung          – Datenklassen für Radarmeldungen und Punkte
    parameter        – feste Kenngrößen der Batterie
    systemzeit       – Systemuhr und Umrechnung Ticks → Sekunden
    einheiten        – Einheitenumrechnung
    suchfenster      – Vorhersage und Suchfenster („range gate“)
    kennung          – Freund-Feind-Kennung
    tracking         – Spuren (Tracks) und Zuordnung von Meldungen
    mehrziel         – Priorisierung und Zuweisung von Abfangraketen
    feuerleitrechner – verbindet alles: ein Aufruf pro Radarscan
"""
