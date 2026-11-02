"""Hilfsfunktionen für die Notebooks.

from einsatz_lib import einsatz, fliegen, pruefe, simulator, teste, zeige
teste("tests.eigene.test_m1_erster_kontakt")  # eigene Tests ausführen
zeige(suchfenster.vorhersage)        # Code einer Funktion samt Datei und Argumenten
einsatz("status")                    # Lagekarte der Einsatzzentrale
pruefe("m11_register", mein_wert)     # Prüfzelle: sofort ✔/✘, wird gespeichert
fliegen(3)                           # Mission headless fliegen, Einsatzbericht anzeigen
simulator(3)                         # Radar-Simulator im eigenen Fenster öffnen
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

from zentrale import daten, wertung

WURZEL = daten.WURZEL


def _umgebung(**extra: str) -> dict:
    """Umgebung für Unterprozesse – ohne die Warnungen, die ein angehängter Debugger dort ausgibt."""
    return {**os.environ, "PYDEVD_DISABLE_FILE_VALIDATION": "1", **extra}


def pruefe(name: str, wert) -> bool:
    """Prüft das Ergebnis einer Aufgabe mit eindeutiger Lösung und speichert es."""
    zellen = daten.pruefdaten()["pruefzellen"]
    if name not in zellen:
        print(f"✘ Unbekannte Prüfzelle {name!r}.")
        return False
    richtig = wertung.zelle_richtig(zellen[name], wert)
    fortschritt = daten.fortschritt_laden()
    fortschritt["pruefzellen"][name] = (
        wert if isinstance(wert, (int, float, str)) else str(wert)
    )
    daten.fortschritt_speichern(fortschritt)
    punkte = daten.konfig()["punkte"]["m11_pruefzellen"] / len(zellen)
    if richtig:
        print(
            f"✔ {zellen[name]['beschreibung']}: richtig! (+{punkte:.1f} P, zählt in der Lagekarte)"
        )
    else:
        print(
            f"✘ {zellen[name]['beschreibung']}: {wert!r} stimmt noch nicht. Versuch es nochmal."
        )
    return richtig


def _debugger_aktiv() -> bool:
    """True, wenn ein Debugger (VS Code/debugpy, PyCharm) diesen Prozess überwacht."""
    if sys.gettrace() is not None:  # ältere Debugger: sys.settrace
        return True
    monitoring = getattr(sys, "monitoring", None)  # ab Python 3.12: sys.monitoring
    return monitoring is not None and monitoring.get_tool(monitoring.DEBUGGER_ID) is not None


def fliegen(
    mission,
    laufzeit_h: float | None = None,
    geschwindigkeit: float | None = None,
    seed: int | None = None,
) -> bool:
    """Fliegt eine Mission headless mit deinem aktuellen Code und zeigt den Einsatzbericht.

    Läuft ein Debugger (VS Code „Debug Cell“, PyCharm), rechnet die Mission im selben Prozess,
    damit Haltepunkte in src/feuerleitung greifen – sonst in einem eigenen Prozess.
    """
    argumente = ["--mission", str(mission), "-v"]
    argumente += ["--seed", str(seed)] if seed is not None else ["--seeds", "1"]
    if laufzeit_h is not None:
        argumente += ["--laufzeit-h", str(laufzeit_h)]
    if geschwindigkeit is not None:
        argumente += ["--geschwindigkeit", str(geschwindigkeit)]
    if _debugger_aktiv():
        import importlib

        from sim import pruefe as headless

        # frisch gespeicherten Code laden, nicht den Stand vom ersten Import
        for name in [n for n in sys.modules if n.split(".")[0] == "feuerleitung"]:
            del sys.modules[name]
        importlib.invalidate_caches()
        return headless.main(argumente) == 0
    lauf = subprocess.run(
        [sys.executable, "-m", "sim.pruefe", *argumente],
        cwd=daten.SYSTEM,
        env=_umgebung(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        stdin=subprocess.DEVNULL,
    )
    print(lauf.stdout or lauf.stderr)
    return lauf.returncode == 0


def teste(ziel: str | None = None) -> bool:
    """Führt Tests aus – ohne Ziel alle eigenen Tests, sonst z. B. "tests.eigene.test_m1_einheiten"."""
    if ziel is None:
        befehl = ["-m", "unittest", "discover", "-s", "tests/eigene", "-t", ".", "-v"]
    else:
        befehl = ["-m", "unittest", "-v", ziel]
    lauf = subprocess.run(
        [sys.executable, *befehl],
        cwd=WURZEL,
        env=_umgebung(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        stdin=subprocess.DEVNULL,
    )
    print((lauf.stdout + lauf.stderr).rstrip())
    print(
        "ERGEBNIS: GRÜN – alle Tests bestanden"
        if lauf.returncode == 0
        else "ERGEBNIS: ROT – mindestens ein Test schlägt fehl"
    )
    return lauf.returncode == 0


def zeige(was) -> None:
    """Zeigt den Code einer Funktion (mit Datei, Zeilennummern und Argumenten) oder einer Datei.

    zeige(suchfenster.vorhersage)              # eine Funktion
    zeige("tests/eigene/test_m1_erster_kontakt.py")  # eine Datei
    """
    import inspect
    from pathlib import Path

    if isinstance(was, (str, Path)):
        pfad = Path(was) if Path(was).is_absolute() else WURZEL / was
        zeilen = pfad.read_text(encoding="utf-8").splitlines()
        kopf = [("Datei", pfad.relative_to(WURZEL).as_posix())]
        erste = 1
    else:
        pfad = Path(inspect.getsourcefile(was)).resolve()
        zeilen, erste = inspect.getsourcelines(was)
        zeilen = [z.rstrip("\n") for z in zeilen]
        try:
            ort = pfad.relative_to(WURZEL).as_posix()
        except ValueError:
            ort = str(pfad)
        signatur = re.sub(r"\b(?:[a-z_]+\.)+(?=[A-Z])", "", str(inspect.signature(was)))
        kopf = [
            ("Funktion", f"{was.__qualname__}{signatur}"),
            ("Datei", f"{ort}, ab Zeile {erste}"),
        ]
    if _im_notebook():
        _zeige_html(kopf, zeilen, erste)
        return
    for titel, text in kopf:
        print(f"{titel:9} {text}")
    print()
    for nr, zeile in enumerate(zeilen, start=erste):
        print(f"{nr:4}  {zeile}")


def _im_notebook() -> bool:
    """True, wenn der Code in einem Notebook läuft (dort kann HTML angezeigt werden)."""
    try:
        from IPython import get_ipython
    except ImportError:
        return False
    shell = get_ipython()
    return shell is not None and type(shell).__name__ == "ZMQInteractiveShell"


def _zeige_html(kopf: list[tuple[str, str]], zeilen: list[str], erste: int) -> None:
    """Code mit Farben und Zeilennummern als HTML (Radar-Look, lesbar in hell und dunkel)."""
    from html import escape

    from IPython.display import HTML, display
    from pygments import highlight
    from pygments.formatters import HtmlFormatter
    from pygments.lexers import PythonLexer

    # nowrap: Pygments schließt alle Farben am Zeilenende → eine Tabellenzeile pro Codezeile,
    # damit die Zeilennummer immer neben ihrer Zeile steht (und beim Kopieren wegbleibt).
    farbig = highlight(
        "\n".join(zeilen) + "\n",
        PythonLexer(),
        HtmlFormatter(style="monokai", noclasses=True, nowrap=True),
    ).split("\n")
    code = "".join(
        f'<tr><td style="color:#75715e; text-align:right; padding:0 10px 0 8px; '
        f'user-select:none; border:none; background:none">{nr}</td>'
        f'<td style="white-space:pre; color:#f8f8f2; text-align:left; padding:0 10px 0 0; '
        f'border:none; background:none">{zeile or " "}</td></tr>'
        for nr, zeile in enumerate(farbig[: len(zeilen)], start=erste)
    )
    code = (
        '<table style="border-collapse:collapse; border:none; margin:0; '
        "font-family:Consolas,'Courier New',monospace; font-size:13px; line-height:1.4\">"
        f"{code}</table>"
    )
    leiste = "".join(
        f'<div><span style="color:#5aff8c; opacity:.7; display:inline-block; width:5.5em">'
        f"{escape(titel)}</span>{escape(text)}</div>"
        for titel, text in kopf
    )
    display(
        HTML(
            '<div style="border:1px solid #5aff8c; border-radius:4px; overflow:hidden; '
            'max-width:100%">'
            '<div style="background:#0b1a10; color:#c8ffd8; font-family:Consolas,'
            "'Courier New',monospace; font-size:13px; padding:6px 10px; "
            'border-bottom:1px solid #5aff8c">'
            f"{leiste}</div>"
            f'<div style="background:#272822; overflow-x:auto; padding:4px 0">{code}</div>'
            "</div>"
        )
    )


def einsatz(*argumente: str) -> None:
    """Ruft die Einsatzzentrale auf, z. B. einsatz("status") oder einsatz("hinweis", "M1")."""
    lauf = subprocess.run(
        [sys.executable, str(daten.SYSTEM / "einsatz.py"), *argumente],
        cwd=WURZEL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=_umgebung(PYTHONIOENCODING="utf-8"),
        stdin=subprocess.DEVNULL,
    )
    print(lauf.stdout + lauf.stderr)


def simulator(
    mission, laufzeit_h: float | None = None, geschwindigkeit: float | None = None
) -> None:
    """Öffnet den Radar-Simulator (Pygame) in einem eigenen Fenster.

    Ohne Pygame (z. B. in Colab) gibt es stattdessen ein Einsatzbild mit matplotlib.
    """
    import importlib.util

    if (
        importlib.util.find_spec("pygame") is None
        or "google.colab" in sys.modules
        or os.environ.get("EINSATZ_KEIN_FENSTER")
    ):
        from sim.radar_plot import einsatz_bild

        import matplotlib.pyplot as plt

        bild = einsatz_bild(
            mission, laufzeit_h=laufzeit_h, geschwindigkeit=geschwindigkeit
        )
        try:
            from IPython.display import display

            display(bild)
            plt.close(bild)
        except ImportError:
            plt.show()
        return
    befehl = [sys.executable, "-m", "sim.radar_sim", "--mission", str(mission)]
    if laufzeit_h is not None:
        befehl += ["--laufzeit-h", str(laufzeit_h)]
    if geschwindigkeit is not None:
        befehl += ["--geschwindigkeit", str(geschwindigkeit)]
    subprocess.Popen(befehl, cwd=daten.SYSTEM, env=_umgebung(), stdin=subprocess.DEVNULL)
    print("Simulator gestartet – das Radar öffnet sich in einem eigenen Fenster.")
