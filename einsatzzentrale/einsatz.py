"""Einsatzzentrale der Operation Zeitdrift.

python einsatzzentrale/einsatz.py check                  Installation prüfen
python einsatzzentrale/einsatz.py status                 alles prüfen, Lagekarte mit Punkten und Note
python einsatzzentrale/einsatz.py mission N              Missionsbriefing (N = 0 … 11)
python einsatzzentrale/einsatz.py hinweis M1             nächste Hinweisstufe zu einem Bug
python einsatzzentrale/einsatz.py reparaturtrupp M1      Notfall-Fix (erst nach Hinweis Stufe 3)
python einsatzzentrale/einsatz.py bericht                Abschlussbericht + Abgabe-ZIP
python einsatzzentrale/einsatz.py spitzname NAME         Spitzname für die Bestenliste
python einsatzzentrale/einsatz.py bestenliste aus|an     an der Bestenliste teilnehmen oder nicht
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit("Operation Zeitdrift braucht Python 3.10 oder neuer.")

from zentrale import anzeige as a
from zentrale import bericht as b
from zentrale import daten, pruefung

WURZEL = daten.WURZEL
AUFRUF = "python einsatzzentrale/einsatz.py"  # für Hinweise in der Ausgabe


def _frage(text: str) -> str | None:
    """input(), das im Notebook (ohne Tastatur) None liefert statt abzustürzen."""
    try:
        return input(f"{a.GRUEN}{text}{a.AUS}").strip()
    except (EOFError, OSError):
        return None


def _bestaetigt(text: str, ja_flag: bool) -> bool:
    if ja_flag:
        return True
    antwort = _frage(f"{text} [j/n] ")
    if antwort is None:
        a.zeile(
            "Keine Eingabe möglich (Notebook?). Hänge --ja an den Befehl an, um zu bestätigen.",
            a.ORANGE,
        )
        return False
    return antwort.lower() in ("j", "ja", "y", "yes")


def _spitzname_sicherstellen(fortschritt: dict) -> None:
    if fortschritt.get("spitzname"):
        return
    a.funk("Funkspruch: Neue:r Techniker:in in der Batterie. Wie lautet dein Rufname?")
    name = _frage("Spitzname (für die Bestenliste, nicht dein echter Name): ")
    if not name:
        name = f"Techniker-{random.randint(1000, 9999)}"
        a.zeile(
            f"Vorläufiger Rufname: {name}. Ändern mit: {AUFRUF} spitzname NAME",
            a.GRAU,
        )
    fortschritt["spitzname"] = name[:20]


# ------------------------------------------------------------------ Befehle


def befehl_check(_args) -> int:
    a.kopf("SYSTEMCHECK")
    ok = True

    def melde(name: str, gut: bool, hilfe: str = "", pflicht: bool = True) -> None:
        nonlocal ok
        if not gut and pflicht:
            ok = False
        farbe = a.GRUEN if gut else (a.ROT if pflicht else a.ORANGE)
        a.zeile(f"  {'✔' if gut else '✘'} {name}", farbe)
        if not gut and hilfe:
            a.zeile(f"      → {hilfe}", a.GRAU)

    v = sys.version_info
    melde(
        f"Python {v.major}.{v.minor}.{v.micro}",
        v >= (3, 10),
        "Python 3.10 oder neuer installieren",
    )
    for modul, paket, pflicht in [
        ("pygame", "pygame-ce", True),
        ("numpy", "numpy", True),
        ("matplotlib", "matplotlib", True),
        ("ipykernel", "ipykernel", False),
        ("coverage", "coverage", True),
    ]:
        melde(
            f"Paket {paket}",
            importlib.util.find_spec(modul) is not None,
            f"python -m pip install {paket}",
            pflicht,
        )
    if importlib.util.find_spec("pygame"):
        try:
            import os

            os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
            import pygame

            pygame.display.init()
            pygame.display.quit()
            melde("Pygame-Anzeige", True)
        except Exception as fehler:  # noqa: BLE001
            melde(
                "Pygame-Anzeige",
                False,
                f"{fehler} – Simulator läuft dann nur im Notebook (matplotlib)",
                False,
            )
    melde(
        "Git",
        shutil.which("git") is not None,
        "Git installieren (für den Bonus „Sauberer Verlauf“)",
        False,
    )
    melde(
        ".NET SDK (nur Bonusmission C#)",
        shutil.which("dotnet") is not None,
        "optional",
        False,
    )
    try:
        abweichungen = daten.integritaet_pruefen()
        melde("Prüfsystem", not abweichungen, "verändert: " + ", ".join(abweichungen))
    except daten.PruefsystemFehlt as fehler:
        melde("Prüfsystem", False, str(fehler))
    a.zeile()
    a.funk(
        (
            "Batterie einsatzbereit."
            if ok
            else "Batterie NICHT einsatzbereit – siehe oben."
        ),
        a.GRUEN if ok else a.ROT,
    )
    return 0 if ok else 1


def befehl_status(_args) -> int:
    fortschritt = daten.fortschritt_laden()
    _spitzname_sicherstellen(fortschritt)
    daten.fortschritt_speichern(fortschritt)
    a.funk("Einsatzzentrale an Batterie: Lagebericht wird erstellt …")
    try:
        lage = pruefung.lage_ermitteln(
            WURZEL, fortschritt, lambda t: a.zeile(f"  {t}", a.GRAU)
        )
    except daten.PruefsystemFehlt as fehler:
        a.zeile(f"Prüfsystem fehlt oder ist beschädigt: {fehler}", a.ROT)
        return 1
    neu = []
    for m in lage.missionen:
        if m.bestanden and str(m.nr) not in fortschritt["missionen_bestanden"]:
            fortschritt["missionen_bestanden"][str(m.nr)] = daten.jetzt()
            neu.append(m)
    if lage.geheim_bestanden and "geheim" not in fortschritt["missionen_bestanden"]:
        fortschritt["missionen_bestanden"]["geheim"] = daten.jetzt()
    daten.fortschritt_speichern(fortschritt)
    a.zeile()
    a.lagekarte(lage, fortschritt, daten.konfig())
    for m in neu:
        a.funk(f"Funkspruch: Mission {m.nr} „{m.titel}“ erfüllt!", a.GRUEN + a.FETT)
        if m.nr < 11:
            a.funk(
                f"Mission {m.nr + 1} ist freigeschaltet – in der Einsatzzentrale unter MISSIONEN."
            )
        else:
            a.funk(
                "Die Geheimmission „Letzte Schicht“ ist erschienen – in der Einsatzzentrale unter MISSIONEN."
            )
    _bestenliste_zeigen(fortschritt)
    return 0


def _bestenliste_zeigen(fortschritt: dict) -> None:
    pfad = daten.SYSTEM / "bestenliste.json"
    if not pfad.exists() or not fortschritt.get("bestenliste", True):
        return
    try:
        inhalt = json.loads(pfad.read_text(encoding="utf-8"))
        liste = inhalt["rangliste"]
    except (json.JSONDecodeError, KeyError):
        return
    for eintrag in liste:
        if eintrag.get("spitzname") == fortschritt.get("spitzname"):
            stand = inhalt.get("stand", "?")
            a.zeile(
                f"  Bestenliste (Stand {stand}): Platz {eintrag['platz']} von {len(liste)}"
            )
            return


def _mission_frei(nr: int, fortschritt: dict) -> bool:
    bestanden = fortschritt.get("missionen_bestanden", {})
    return nr <= 1 or str(nr - 1) in bestanden


def befehl_mission(args) -> int:
    from sim import missionen

    fortschritt = daten.fortschritt_laden()
    kennung = args.nr.lower()
    if kennung in ("0", "m0"):
        a.kopf("MISSION 0 · GRUNDAUSBILDUNG")
        a.funk(
            "Bevor du an die echte Batterie darfst: Übungsplatz. Öffne notebooks/m0_grundausbildung.ipynb."
        )
        return 0
    if kennung in ("geheim", "letzte_schicht", "12"):
        if "11" not in fortschritt.get("missionen_bestanden", {}):
            a.zeile(
                "Zugriff verweigert. Diese Mission existiert nicht. Noch nicht.", a.GRAU
            )
            return 1
        mission = missionen.laden("letzte_schicht")
        notebook = None
    else:
        if not kennung.isdigit() or not 1 <= int(kennung) <= 11:
            a.zeile("Mission 0 … 11 oder 'geheim'.", a.ROT)
            return 1
        nr = int(kennung)
        if not _mission_frei(nr, fortschritt):
            a.zeile(
                f"Mission {nr} ist noch gesperrt. Erst Mission {nr - 1} bestehen ({AUFRUF} status).",
                a.ORANGE,
            )
            return 1
        mission = missionen.laden(nr)
        notebook = next(
            iter(sorted((WURZEL / "notebooks").glob(f"m{nr}_*.ipynb"))), None
        )
    a.kopf(f"MISSION {mission['nr']} · {mission['titel'].upper()}")
    a.funk(mission["texte"]["briefing"], tempo=0.02)
    a.zeile()
    if notebook:
        a.zeile(f"  Notebook:   {notebook.relative_to(WURZEL).as_posix()}")
    a.zeile("  Simulator:  Einsatzzentrale.bat → MISSIONEN")
    if args.simulator:
        subprocess.Popen(
            [
                sys.executable,
                "-m",
                "sim.radar_sim",
                "--mission",
                mission["id"].lstrip("m"),
            ],
            cwd=daten.SYSTEM,
            stdin=subprocess.DEVNULL,
        )
    return 0


def _bug_pruefen(bug: str, fortschritt: dict) -> tuple[str, dict] | None:
    bug = daten.bug_kennung(bug)
    pd = daten.pruefdaten()
    if bug not in pd["bugs"]:
        a.zeile(
            f"Unbekannter Fehler {bug}. Gültig: {', '.join(sorted(pd['bugs'], key=daten.bug_ordnung))}",
            a.ROT,
        )
        return None
    if not _mission_frei(pd["bugs"][bug]["mission"], fortschritt):
        a.zeile(f"{bug} gehört zu einer Mission, die noch gesperrt ist.", a.ORANGE)
        return None
    return bug, pd


def befehl_hinweis(args) -> int:
    fortschritt = daten.fortschritt_laden()
    geprueft = _bug_pruefen(args.bug, fortschritt)
    if not geprueft:
        return 1
    bug, pd = geprueft
    stufe = int(fortschritt["hinweise"].get(bug, 0))
    abzug = daten.konfig()["hinweis_abzug"]
    if stufe < 3:
        neue = stufe + 1
        kosten = abzug[neue] - abzug[stufe]
        if kosten and not _bestaetigt(
            f"Hinweis Stufe {neue} zu {bug} kostet {kosten} Punkt(e). Anfordern?",
            args.ja,
        ):
            return 1
        stufe = neue
        fortschritt["hinweise"][bug] = stufe
        daten.fortschritt_speichern(fortschritt)
    a.kopf(f"HINWEIS ZU {bug} · STUFE {stufe} VON 3")
    for i, text in enumerate(pd["hinweise"][bug][:stufe], start=1):
        a.funk(f"[{i}] {text}", tempo=0.006)
        a.zeile()
    if stufe < 3:
        a.zeile(f"Nächste Stufe: {AUFRUF} hinweis {bug}", a.GRAU)
    elif bug != "M11":
        a.zeile(
            f"Wenn gar nichts mehr geht: {AUFRUF} reparaturtrupp {bug}", a.GRAU
        )
    return 0


def befehl_reparaturtrupp(args) -> int:
    fortschritt = daten.fortschritt_laden()
    geprueft = _bug_pruefen(args.bug, fortschritt)
    if not geprueft:
        return 1
    bug, pd = geprueft
    if bug == "M11":
        a.funk(
            "Für Dhahran gibt es keinen Reparaturtrupp. Das schaffst du selbst.",
            a.ORANGE,
        )
        return 1
    if bug in fortschritt["reparaturtrupp"]:
        a.zeile(f"Der Reparaturtrupp war für {bug} schon da.", a.GRAU)
        return 0
    if int(fortschritt["hinweise"].get(bug, 0)) < 3:
        a.zeile(
            f"Der Reparaturtrupp kommt erst nach Hinweis Stufe 3 ({AUFRUF} hinweis {bug}).",
            a.ORANGE,
        )
        return 1
    if not _bestaetigt(
        f"Der Reparaturtrupp behebt {bug} für dich. Alle Punkte für {bug} entfallen. Rufen?",
        args.ja,
    ):
        return 1
    geaendert = []
    for patch in pd["reparatur"][bug]:
        pfad = WURZEL / "src" / "feuerleitung" / patch["datei"]
        text = pfad.read_text(encoding="utf-8")
        zeilenende = "\r\n" if "\r\n" in text else "\n"
        normal = text.replace("\r\n", "\n")
        if normal.count(patch["alt"]) != 1:
            a.zeile(
                f"Der Reparaturtrupp findet die Stelle in {patch['datei']} nicht – die Datei wurde "
                "zu stark verändert. Stelle sie mit git wieder her oder frag die Lehrkraft.",
                a.ROT,
            )
            return 1
        geaendert.append(
            (pfad, normal.replace(patch["alt"], patch["neu"]).replace("\n", zeilenende))
        )
    for pfad, text in geaendert:
        pfad.write_text(text, encoding="utf-8", newline="")
    fortschritt["reparaturtrupp"].append(bug)
    daten.fortschritt_speichern(fortschritt)
    a.funk(
        f"Reparaturtrupp meldet: {bug} behoben. Die nächste Mission kann freigeschaltet werden."
    )
    if (WURZEL / ".git").exists() and shutil.which("git"):
        pfade = [str(p.relative_to(WURZEL)) for p, _ in geaendert]
        subprocess.run(
            ["git", "add", *pfade],
            cwd=WURZEL,
            capture_output=True,
            stdin=subprocess.DEVNULL,
        )
        subprocess.run(
            ["git", "commit", "-m", f"Reparaturtrupp {bug}", "--", *pfade],
            cwd=WURZEL,
            capture_output=True,
            stdin=subprocess.DEVNULL,
        )
        a.zeile(f"  Commit „Reparaturtrupp {bug}“ angelegt.", a.GRAU)
    return 0


def befehl_bericht(args) -> int:
    fortschritt = daten.fortschritt_laden()
    _spitzname_sicherstellen(fortschritt)
    if args.name:
        fortschritt["name"] = args.name
    if args.klasse:
        fortschritt["klasse"] = args.klasse
    if not fortschritt.get("name"):
        fortschritt["name"] = _frage("Dein Vor- und Nachname (für die Lehrkraft): ")
    if not fortschritt.get("klasse"):
        fortschritt["klasse"] = _frage("Deine Klasse: ")
    if not fortschritt.get("name"):
        a.zeile(
            f'Name fehlt: {AUFRUF} bericht --name "Vorname Nachname" --klasse 3AHIF',
            a.ROT,
        )
        return 1
    daten.fortschritt_speichern(fortschritt)
    a.funk("Abschlussbericht wird erstellt – alle Prüfungen laufen noch einmal …")
    lage = pruefung.lage_ermitteln(
        WURZEL, fortschritt, lambda t: a.zeile(f"  {t}", a.GRAU)
    )
    a.lagekarte(lage, fortschritt, daten.konfig())
    html_datei = WURZEL / "abschlussbericht.html"
    html_datei.write_text(b.html_bericht(lage, fortschritt, WURZEL), encoding="utf-8")
    kurzname = (
        re.sub(r"[^A-Za-z0-9_-]+", "_", fortschritt["name"]).strip("_") or "abgabe"
    )
    zip_datei = b.abgabe_packen(WURZEL, WURZEL / f"abgabe_{kurzname}.zip", html_datei)
    a.zeile()
    a.funk(f"Bericht:  {html_datei.name}  (im Browser öffnen, drucken als PDF möglich)")
    a.funk(f"Abgabe:   {zip_datei.name}  → auf die Lernplattform hochladen")
    a.funk(b.kommentar(lage), a.GRUEN + a.FETT)
    return 0


def befehl_spitzname(args) -> int:
    fortschritt = daten.fortschritt_laden()
    fortschritt["spitzname"] = args.name[:20]
    daten.fortschritt_speichern(fortschritt)
    a.funk(f"Rufname gespeichert: {fortschritt['spitzname']}")
    return 0


def befehl_bestenliste(args) -> int:
    fortschritt = daten.fortschritt_laden()
    fortschritt["bestenliste"] = args.wert == "an"
    daten.fortschritt_speichern(fortschritt)
    a.funk(
        "Du erscheinst in der Bestenliste."
        if fortschritt["bestenliste"]
        else "Du erscheinst nicht in der Bestenliste."
    )
    return 0


def main(argumente: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Einsatzzentrale – Operation Zeitdrift"
    )
    teile = parser.add_subparsers(dest="befehl", required=True)
    teile.add_parser("check").set_defaults(fn=befehl_check)
    teile.add_parser("status").set_defaults(fn=befehl_status)
    p = teile.add_parser("mission")
    p.add_argument("nr")
    p.add_argument("--simulator", action="store_true", help="Simulator gleich starten")
    p.set_defaults(fn=befehl_mission)
    for name, fn in (
        ("hinweis", befehl_hinweis),
        ("reparaturtrupp", befehl_reparaturtrupp),
    ):
        p = teile.add_parser(name)
        p.add_argument("bug")
        p.add_argument("--ja", action="store_true", help="ohne Rückfrage bestätigen")
        p.set_defaults(fn=fn)
    p = teile.add_parser("bericht")
    p.add_argument("--name")
    p.add_argument("--klasse")
    p.set_defaults(fn=befehl_bericht)
    p = teile.add_parser("spitzname")
    p.add_argument("name")
    p.set_defaults(fn=befehl_spitzname)
    p = teile.add_parser("bestenliste")
    p.add_argument("wert", choices=["an", "aus"])
    p.set_defaults(fn=befehl_bestenliste)
    args = parser.parse_args(argumente)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
