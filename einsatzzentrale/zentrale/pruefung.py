"""Die automatische Prüfung (CLAUDE.md 9.3): berechnet die komplette Lage neu.

Nichts wird „geglaubt“: Punkte entstehen nur aus Testläufen gegen den aktuellen Code.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

from zentrale import daten, testlauf, wertung

MISSIONEN = 11


@dataclass
class BugStand:
    bug: str
    mission: int
    titel: str
    repro_dateien: list[str] = field(default_factory=list)
    repro: bool = False
    repro_info: str = ""
    repro_punkte: float = 0.0
    mutanten_gesamt: int = 0
    mutanten_entlarvt: int = 0
    mutanten_offen: list[str] = field(default_factory=list)  # Beschreibungen der überlebenden
    fix: bool = False
    mission_ok: bool = False
    hinweisstufe: int = 0
    reparaturtrupp: bool = False
    punkte: float = 0.0
    max_punkte: float = 0.0
    abzug: float = 0.0


@dataclass
class MissionStand:
    nr: int
    titel: str
    bugs: list[str]
    frei: bool = False
    bestanden: bool = False
    gruende: list[str] = field(default_factory=list)


@dataclass
class Lage:
    gueltig: bool = True
    integritaet: list[str] = field(default_factory=list)
    missionen: list[MissionStand] = field(default_factory=list)
    bugs: list[BugStand] = field(default_factory=list)
    m0_getoetet: int = 0
    m0_gesamt: int = 0
    m0_korrekt_gruen: bool = False
    m0_punkte: float = 0.0
    pruefzellen: dict[str, bool] = field(default_factory=dict)
    pruefzellen_punkte: float = 0.0
    m11_mission_punkte: float = 0.0
    abdeckung_prozent: float | None = None
    abdeckung_punkte: float = 0.0
    regressionen: list[str] = field(default_factory=list)
    regression_punkte: float = 0.0
    bericht_abschnitte: dict[str, bool] = field(default_factory=dict)
    bericht_messwerte: bool = False
    bericht_punkte: float = 0.0
    bericht_lehrkraft: float | None = None
    bonus: dict[str, float] = field(default_factory=dict)
    bonus_info: dict[str, str] = field(default_factory=dict)
    geheim_frei: bool = False
    geheim_bestanden: bool = False
    abzuege: float = 0.0
    pflicht: float = 0.0
    bonus_summe: float = 0.0
    punkte: float = 0.0
    prozent_min: float = 0.0
    prozent_max: float = 0.0
    note_min: list = field(default_factory=list)
    note_max: list = field(default_factory=list)
    m11_erfuellt: bool = False
    rang: str = ""
    abzeichen: list[str] = field(default_factory=list)
    zeitpunkt: str = ""

    def als_dict(self) -> dict:
        return asdict(self)


# ------------------------------------------------------------------ Hilfsfunktionen


def _paket_schreiben(ziel: Path, dateien: dict[str, str]) -> Path:
    paket = ziel / "feuerleitung"
    paket.mkdir(parents=True, exist_ok=True)
    for name, text in dateien.items():
        (paket / name).write_text(text, encoding="utf-8")
    return ziel


def repro_dateien(wurzel: Path, bug: str) -> list[Path]:
    """tests/eigene/test_mX_*.py (Groß-/Kleinschreibung egal)."""
    ordner = wurzel / "tests" / "eigene"
    praefix = f"test_{bug.lower()}_"
    return sorted(p for p in ordner.glob("*.py") if p.name.lower().startswith(praefix))


def mission_fliegen(
    wurzel: Path, mission: str, seeds: int, zeitlimit_s: float
) -> tuple[bool, list[str]]:
    """Mission headless mit zufälligen Seeds in eigenem Prozess."""
    befehl = [
        sys.executable,
        "-m",
        "sim.pruefe",
        "--mission",
        mission,
        "--seeds",
        str(seeds),
        "--src",
        str(wurzel / "src"),
        "--json",
    ]
    umgebung = dict(os.environ, PYTHONPATH="", PYTHONIOENCODING="utf-8")
    try:
        lauf = subprocess.run(
            befehl,
            cwd=wurzel / daten.SYSTEM_NAME,
            env=umgebung,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=zeitlimit_s * 2,
            stdin=subprocess.DEVNULL,
        )
        ergebnisse = json.loads(lauf.stdout)
    except subprocess.TimeoutExpired:
        return False, ["Zeitlimit überschritten (Endlosschleife?)"]
    except (json.JSONDecodeError, ValueError):
        rest = (lauf.stderr or lauf.stdout or "").strip()[-300:]
        return False, [
            "Mission konnte nicht ausgewertet werden: "
            + (rest or f"keine Ausgabe (Exit-Code {lauf.returncode})")
        ]
    gruende = sorted({g for e in ergebnisse for g in e["gruende"]})
    return all(e["bestanden"] for e in ergebnisse), gruende


# ------------------------------------------------------------------ Einzelprüfungen


def _bericht_pruefen(wurzel: Path, pd: dict, k: dict, lage: Lage) -> None:
    pfad = wurzel / "notebooks" / "m12_untersuchungsbericht.ipynb"
    abschnitte = pd["bericht_abschnitte"]
    lage.bericht_abschnitte = {a: False for a in abschnitte}
    if not pfad.exists():
        return
    try:
        nb = json.loads(pfad.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return
    antworten = {}
    for zelle in nb.get("cells", []):
        text = "".join(zelle.get("source", []))
        treffer = re.search(r"<!--\s*ANTWORT:\s*(\w+)\s*-->", text)
        if treffer:
            inhalt = re.sub(r"<!--.*?-->", "", text, flags=re.S)
            inhalt = "\n".join(
                z for z in inhalt.splitlines() if not z.strip().startswith(">")
            )
            antworten[treffer.group(1)] = inhalt
    mindest = k["bericht"]["mindestwoerter"]
    for a in abschnitte:
        lage.bericht_abschnitte[a] = (
            len(re.findall(r"\w+", antworten.get(a, ""))) >= mindest
        )
    alles = " ".join(antworten.values())
    lage.bericht_messwerte = bool(re.search(r"\d+([.,]\d+)?\s*(m|s|h|km|%)\b", alles))
    voll = k["punkte"]["bericht_auto"]
    anteil = sum(lage.bericht_abschnitte.values()) / max(1, len(abschnitte))
    lage.bericht_punkte = round(
        (voll - 1) * anteil + (1 if lage.bericht_messwerte else 0), 2
    )


def _abdeckung(wurzel: Path, tmp: Path) -> float | None:
    if importlib.util.find_spec("coverage") is None:
        return None
    if not any((wurzel / "tests" / "eigene").glob("test_*.py")):
        return 0.0
    datei = tmp / ".coverage"
    umgebung = dict(os.environ, PYTHONPATH="", PYTHONIOENCODING="utf-8")
    quelle = str(wurzel / "src" / "feuerleitung")
    try:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "coverage",
                "run",
                "--branch",
                f"--data-file={datei}",
                f"--source={quelle}",
                "-m",
                "unittest",
                "discover",
                "-s",
                "tests/eigene",
                "-t",
                ".",
            ],
            cwd=wurzel,
            env=umgebung,
            capture_output=True,
            timeout=180,
            stdin=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "coverage",
                "json",
                f"--data-file={datei}",
                "-o",
                str(tmp / "cov.json"),
            ],
            cwd=wurzel,
            env=umgebung,
            capture_output=True,
            timeout=60,
            stdin=subprocess.DEVNULL,
        )
        return round(
            json.loads((tmp / "cov.json").read_text())["totals"]["percent_covered"], 1
        )
    except (
        subprocess.TimeoutExpired,
        FileNotFoundError,
        KeyError,
        json.JSONDecodeError,
    ):
        return 0.0


def _git(wurzel: Path, *argumente: str) -> str:
    lauf = subprocess.run(
        ["git", *argumente],
        cwd=wurzel,
        capture_output=True,
        timeout=60,
        stdin=subprocess.DEVNULL,
    )
    if lauf.returncode != 0:
        raise RuntimeError(lauf.stderr.decode("utf-8", "replace"))
    return lauf.stdout.decode("utf-8", "replace")


def _git_bonus(
    wurzel: Path, behoben: list[str], tmp: Path, zeitlimit: float
) -> tuple[float, str]:
    """Anteil der behobenen Bugs mit sauberem Commit 'Fix MX: …' (Test im Vorgänger rot)."""
    if not (wurzel / ".git").exists() or shutil.which("git") is None:
        return 0.0, "kein Git-Repository"
    if not behoben:
        return 0.0, "noch kein Bug behoben"
    try:
        log = _git(wurzel, "log", "--format=%H%x09%s")
    except RuntimeError:
        return 0.0, "git log fehlgeschlagen"
    commits: dict[str, list[str]] = {}
    for zeile in log.splitlines():
        sha, _, betreff = zeile.partition("\t")
        m = re.match(r"\s*Fix\s+(M\d+[ab]?)\b", betreff, re.I)
        if m:
            commits.setdefault(daten.bug_kennung(m.group(1)), []).append(sha)
    sauber = []
    for bug in behoben:
        for sha in commits.get(bug, []):
            try:
                geaendert = _git(
                    wurzel, "show", "--name-only", "--format=", sha
                ).split()
                tests = [
                    p
                    for p in geaendert
                    if re.match(rf"tests/eigene/test_{bug.lower()}_", p.lower())
                ]
                if not tests or not any(
                    p.startswith("src/feuerleitung/") for p in geaendert
                ):
                    continue
                ziel = tmp / f"git_{sha[:8]}"
                for name, rev in (("vorher", f"{sha}^"), ("nachher", sha)):
                    archiv = ziel / f"{name}.zip"
                    archiv.parent.mkdir(parents=True, exist_ok=True)
                    _git(
                        wurzel,
                        "archive",
                        "--format=zip",
                        "-o",
                        str(archiv),
                        rev,
                        "src/feuerleitung",
                    )
                    with zipfile.ZipFile(archiv) as z:
                        z.extractall(ziel / name)
                testdatei = ziel / Path(tests[0]).name
                testdatei.write_text(
                    _git(wurzel, "show", f"{sha}:{tests[0]}"), encoding="utf-8"
                )
                vorher = testlauf.ausfuehren(
                    [testdatei], ziel / "vorher" / "src", zeitlimit
                )
                nachher = testlauf.ausfuehren(
                    [testdatei], ziel / "nachher" / "src", zeitlimit
                )
                if vorher[str(testdatei)].rot and nachher[str(testdatei)].gruen:
                    sauber.append(bug)
                    break
            except (
                RuntimeError,
                OSError,
                zipfile.BadZipFile,
                subprocess.TimeoutExpired,
            ):
                continue
    return (
        len(sauber) / len(behoben),
        f"{len(sauber)} von {len(behoben)} Fixes mit sauberem Commit",
    )


def _csharp_bonus(wurzel: Path) -> tuple[bool, str]:
    ordner = wurzel / "csharp"
    if not ordner.exists():
        return False, "kein Ordner csharp/"
    if shutil.which("dotnet") is None:
        return False, ".NET SDK nicht installiert – Mission ausgeblendet"
    # Testmethode mit „Drift“ im Namen, die auch wirklich etwas prüft
    methode = re.compile(
        r"\[(?:Data)?TestMethod[^\]]*\][\s\S]{0,400}?void\s+\w*drift\w*\s*\(", re.IGNORECASE
    )
    quellen = [
        p.read_text(encoding="utf-8", errors="replace")
        for p in ordner.rglob("*.cs")
        if "test" in str(p).lower() and "obj" not in p.parts and "bin" not in p.parts
    ]
    if not any(methode.search(q) and "Assert." in q for q in quellen):
        return False, "keine Testmethode mit „Drift“ im Namen"

    def dotnet_test(projekt: Path) -> int | None:
        try:
            return subprocess.run(
                ["dotnet", "test", str(projekt), "--nologo"],
                cwd=wurzel,
                capture_output=True,
                timeout=600,
                stdin=subprocess.DEVNULL,
            ).returncode
        except subprocess.TimeoutExpired:
            return None

    ergebnis = dotnet_test(ordner)
    if ergebnis is None:
        return False, "dotnet test: Zeitlimit"
    if ergebnis != 0:
        return False, "dotnet test rot"
    # Reproduktion: Mit der ursprünglichen float-Uhr müssen die Tests rot werden.
    uhren = ordner / "ZweiteFront" / "Systemuhren.cs"
    if uhren.exists():
        with tempfile.TemporaryDirectory() as tmp:
            kopie = Path(tmp) / "csharp"
            shutil.copytree(ordner, kopie, ignore=shutil.ignore_patterns("bin", "obj"))
            datei = kopie / "ZweiteFront" / "Systemuhren.cs"
            text, ersetzt = re.subn(
                r"(NeueUhr\(\)\s*=>\s*)new\s+\w+\(\)",
                r"\1new UhrFloat()",
                datei.read_text(encoding="utf-8"),
            )
            if ersetzt:
                datei.write_text(text, encoding="utf-8")
                if dotnet_test(kopie) == 0:
                    return False, "Tests bleiben mit der float-Uhr grün – kein Reproduktionstest"
    return True, "dotnet test grün, Drift-Test reproduziert den Fehler"


def _mutanten_werten(b: BugStand, dateien: list[Path], korrekt: dict, mutanten: dict, fm: dict) -> None:
    """Zählt, wie viele halbe Reparaturen (Mutanten) der Reproduktionstest entlarvt."""
    liste = fm["mutanten"].get(b.bug, {})
    b.mutanten_gesamt = len(liste)
    if not all(korrekt[str(p)].gruen for p in dateien):
        b.mutanten_offen = list(m["beschreibung"] for m in liste.values())
        b.repro_info = (
            "Test ist auch gegen eine richtige Reparatur rot – prüft er mehr, als die Aufgabe "
            "verlangt? Mutanten zählen so nicht"
        )
        return
    for name, mutant in liste.items():
        if any(mutanten[b.bug, name][str(p)].rot for p in dateien):
            b.mutanten_entlarvt += 1
        else:
            b.mutanten_offen.append(mutant["beschreibung"])
    if b.mutanten_offen:
        b.repro_info = "übersieht: " + "; ".join(b.mutanten_offen)


# ------------------------------------------------------------------ Gesamtlage


def lage_ermitteln(
    wurzel: Path,
    fortschritt: dict,
    melden=lambda text: None,
    pruefdaten_wurzel: Path | None = None,
    bericht_lehrkraft: float | None = None,
    mit_bonus: bool = True,
) -> Lage:
    """Prüft alles und berechnet Punkte, Note, Rang und Abzeichen."""
    pd = daten.pruefdaten(pruefdaten_wurzel or wurzel)
    k = daten.konfig(pruefdaten_wurzel or wurzel)
    punkte = k["punkte"]
    zeitlimit = k["zeitlimit_s"]
    lage = Lage(zeitpunkt=daten.jetzt(), bericht_lehrkraft=bericht_lehrkraft)
    os.environ["EINSATZ_SRC"] = str(wurzel / "src")  # für testlauf (z. B. uebungsplatz)

    melden("Prüfe Integrität des Prüfsystems …")
    lage.integritaet = daten.integritaet_pruefen(pruefdaten_wurzel or wurzel)
    lage.gueltig = not lage.integritaet

    bugs_info = pd["bugs"]  # {bug: {"mission": k, "titel": …}}
    reihenfolge = sorted(bugs_info, key=lambda b: (bugs_info[b]["mission"], daten.bug_ordnung(b)))

    with tempfile.TemporaryDirectory() as tmp_text:
        tmp = Path(tmp_text)
        pruefordner = tmp / "pruefung"
        pruefordner.mkdir()
        pruef_dateien = {}
        for bug, quelle in pd["pruefungen"].items():
            pfad = pruefordner / f"pruef_{bug.lower()}.py"
            pfad.write_text(quelle, encoding="utf-8")
            pruef_dateien[bug] = pfad

        repro = {bug: repro_dateien(wurzel, bug) for bug in reihenfolge}
        alle_repro = [p for liste in repro.values() for p in liste]

        melden("Starte Testläufe und Missionen …")
        with ThreadPoolExecutor(max_workers=4) as pool:
            f_pruef = pool.submit(
                testlauf.ausfuehren,
                list(pruef_dateien.values()),
                wurzel / "src",
                zeitlimit,
            )
            f_repro_jetzt = pool.submit(
                testlauf.ausfuehren, alle_repro, wurzel / "src", zeitlimit
            )
            f_original = {}
            for m in sorted({bugs_info[b]["mission"] for b in reihenfolge if repro[b]}):
                ordner = _paket_schreiben(
                    tmp / f"original_m{m}", pd["originale"][f"m{m}"]
                )
                dateien = [
                    p
                    for b in reihenfolge
                    if bugs_info[b]["mission"] == m
                    for p in repro[b]
                ]
                f_original[m] = pool.submit(
                    testlauf.ausfuehren, dateien, ordner, zeitlimit
                )
            # Reproduktionstests gegen die Lösung und gegen jeden Mutanten (halbe Reparaturen)
            fm = pd["fix_mutanten"]
            f_korrekt = pool.submit(
                testlauf.ausfuehren,
                alle_repro,
                _paket_schreiben(tmp / "korrekt", fm["korrekt"]),
                zeitlimit,
            )
            f_mutanten = {}
            for bug in reihenfolge:
                if not repro[bug]:
                    continue
                for name, mutant in fm["mutanten"].get(bug, {}).items():
                    ordner = _paket_schreiben(
                        tmp / f"mutant_{bug}_{name}",
                        {**fm["korrekt"], **mutant["dateien"]},
                    )
                    f_mutanten[bug, name] = pool.submit(
                        testlauf.ausfuehren, repro[bug], ordner, zeitlimit
                    )
            f_missionen = {
                nr: pool.submit(
                    mission_fliegen, wurzel, str(nr), k["mission_seeds"], zeitlimit
                )
                for nr in range(1, MISSIONEN + 1)
            }
            f_rauch = pool.submit(
                testlauf.ausfuehren,
                [wurzel / "tests" / "vorgegeben" / "test_rauch.py"],
                wurzel / "src",
                zeitlimit,
            )
            # Mission 0: eigene Tests gegen den echten Notenrechner und gegen alle Mutanten
            m0_dateien = sorted((wurzel / "tests" / "eigene").glob("test_m0_*.py"))
            f_m0 = {}
            if m0_dateien:
                for name, quelle in [("korrekt", pd["uebungsplatz"]["korrekt"])] + list(
                    pd["uebungsplatz"]["mutanten"].items()
                ):
                    ordner = tmp / f"m0_{name}"
                    (ordner / "uebungsplatz").mkdir(parents=True)
                    (ordner / "uebungsplatz" / "__init__.py").write_text(
                        "", encoding="utf-8"
                    )
                    (ordner / "uebungsplatz" / "notenrechner.py").write_text(
                        quelle, encoding="utf-8"
                    )
                    f_m0[name] = pool.submit(
                        testlauf.ausfuehren, m0_dateien, ordner, zeitlimit
                    )
            f_abdeckung = pool.submit(_abdeckung, wurzel, tmp)

            pruef = f_pruef.result()
            repro_jetzt = f_repro_jetzt.result()
            originale = {m: f.result() for m, f in f_original.items()}
            korrekt = f_korrekt.result()
            mutanten = {schluessel: f.result() for schluessel, f in f_mutanten.items()}
            missionen_ergebnis = {nr: f.result() for nr, f in f_missionen.items()}
            rauch = f_rauch.result()
            m0 = {name: f.result() for name, f in f_m0.items()}
            lage.abdeckung_prozent = f_abdeckung.result()

        # ---- Missionen und Freischaltung
        melden("Werte Missionen aus …")
        bestanden_frueher = fortschritt.get("missionen_bestanden", {})
        frei = True
        for nr in range(1, MISSIONEN + 1):
            m = pd["missionen"][str(nr)]
            ok, gruende = missionen_ergebnis[nr]
            stand = MissionStand(
                nr,
                m["titel"],
                m["bugs"],
                frei=frei,
                bestanden=ok and frei,
                gruende=gruende,
            )
            lage.missionen.append(stand)
            frei = frei and (stand.bestanden or str(nr) in bestanden_frueher)
        lage.geheim_frei = (
            lage.missionen[-1].bestanden or str(MISSIONEN) in bestanden_frueher
        )

        # ---- Bugs
        hinweise = fortschritt.get("hinweise", {})
        reparatur = set(fortschritt.get("reparaturtrupp", []))
        for bug in reihenfolge:
            info = bugs_info[bug]
            mission = lage.missionen[info["mission"] - 1]
            b = BugStand(bug, info["mission"], info["titel"])
            b.repro_dateien = [p.name for p in repro[bug]]
            b.hinweisstufe = int(hinweise.get(bug, 0))
            b.reparaturtrupp = bug in reparatur
            b.fix = pruef[str(pruef_dateien[bug])].gruen
            if repro[bug]:
                jetzt_gruen = all(repro_jetzt[str(p)].gruen for p in repro[bug])
                original_rot = any(
                    originale[info["mission"]][str(p)].rot for p in repro[bug]
                )
                b.repro = jetzt_gruen and original_rot
                ausgefuellt = any(
                    re.search(
                        r"self\.(assert\w*|fail)\s*\(", p.read_text(encoding="utf-8")
                    )
                    for p in repro[bug]
                )
                if not ausgefuellt:
                    b.repro = False
                    b.repro_info = "Vorlage noch nicht ausgefüllt (kein assert)"
                elif not jetzt_gruen:
                    b.repro_info = "Test ist gegen deinen aktuellen Code noch rot"
                elif not original_rot:
                    b.repro_info = "Test findet den Fehler nicht (auch gegen die fehlerhafte Version grün)"
                else:
                    b.repro_info = "Fehler reproduziert ✔"
            else:
                b.repro_info = f"keine Datei tests/eigene/test_{bug.lower()}_….py"
            alle_bugs_der_mission_behoben = all(
                pruef[str(pruef_dateien[x])].gruen for x in mission.bugs
            )
            b.mission_ok = mission.bestanden and alle_bugs_der_mission_behoben
            p = punkte.get(bug, punkte["bug"])
            b.max_punkte = p["repro"] + p["fix"] + p["mission"]
            if b.repro:
                _mutanten_werten(b, repro[bug], korrekt, mutanten, pd["fix_mutanten"])
                anteil = min(punkte.get("repro_mutanten", 0), p["repro"])
                b.repro_punkte = round(
                    p["repro"] - anteil + anteil * b.mutanten_entlarvt / max(1, b.mutanten_gesamt), 2
                )
            if not b.reparaturtrupp:
                b.punkte = b.repro_punkte + (p["fix"] if b.fix else 0)
                b.punkte += p["mission"] if b.mission_ok else 0
            b.abzug = k["hinweis_abzug"][min(b.hinweisstufe, 3)]
            lage.bugs.append(b)

        # ---- Mission 0
        lage.m0_gesamt = len(pd["uebungsplatz"]["mutanten"])
        if m0:
            lage.m0_korrekt_gruen = all(e.gruen for e in m0["korrekt"].values())
            lage.m0_getoetet = sum(
                any(e.rot for e in m0[name].values())
                for name in pd["uebungsplatz"]["mutanten"]
            )
            if lage.m0_korrekt_gruen:
                lage.m0_punkte = round(
                    punkte["m0"] * lage.m0_getoetet / lage.m0_gesamt, 2
                )

        # ---- Mission 11: Prüfzellen und Mission
        zellen = pd["pruefzellen"]
        antworten = fortschritt.get("pruefzellen", {})
        lage.pruefzellen = {
            name: name in antworten and wertung.zelle_richtig(spez, antworten[name])
            for name, spez in zellen.items()
        }
        lage.pruefzellen_punkte = round(
            punkte["m11_pruefzellen"] * sum(lage.pruefzellen.values()) / len(zellen), 2
        )
        m11 = lage.missionen[MISSIONEN - 1]
        if m11.bestanden:
            lage.m11_mission_punkte = punkte["m11_mission"]

        # ---- Testqualität
        a = punkte["abdeckung"]
        if (
            lage.abdeckung_prozent is not None
            and lage.abdeckung_prozent >= a["ab_prozent"]
        ):
            anteil = min(
                1.0,
                (lage.abdeckung_prozent - a["ab_prozent"])
                / (a["voll_prozent"] - a["ab_prozent"]),
            )
            lage.abdeckung_punkte = round(a["punkte"] * anteil, 2)
        rauch_ok = all(e.gruen for e in rauch.values())
        if not rauch_ok:
            lage.regressionen.append(
                "Rauchtests (tests/vorgegeben/test_rauch.py) sind rot"
            )
        for nr_text in bestanden_frueher:
            if not str(nr_text).isdigit():  # z. B. „geheim“ aus dem Simulator
                continue
            nr = int(nr_text)
            if 1 <= nr <= MISSIONEN and not missionen_ergebnis[nr][0]:
                lage.regressionen.append(
                    f"Mission {nr} war schon bestanden und scheitert jetzt"
                )
        bestandene = sum(m.bestanden for m in lage.missionen)
        if not lage.regressionen:
            lage.regression_punkte = round(
                punkte["regression"] * bestandene / MISSIONEN, 2
            )

        # ---- Mission 12
        _bericht_pruefen(wurzel, pd, k, lage)

        # ---- Bonus
        b_konf = k["bonus"]
        if lage.geheim_frei:
            ok, _ = mission_fliegen(
                wurzel, "letzte_schicht", k["mission_seeds"], zeitlimit
            )
            lage.geheim_bestanden = ok
        lage.bonus["geheim"] = b_konf["geheim"] if lage.geheim_bestanden else 0
        if mit_bonus:
            behoben = [b.bug for b in lage.bugs if b.fix and not b.reparaturtrupp]
            anteil, info = _git_bonus(wurzel, behoben, tmp, zeitlimit)
            lage.bonus["git"] = round(b_konf["git"] * anteil, 2)
            lage.bonus_info["git"] = info
            lage.bonus_info["git_voll"] = "ja" if anteil == 1 else "nein"
            ok, info = _csharp_bonus(wurzel)
            lage.bonus["csharp"] = b_konf["csharp"] if ok else 0
            lage.bonus_info["csharp"] = info

    summen_berechnen(lage, k)
    return lage


def summen_berechnen(lage: Lage, k: dict) -> None:
    """Summen, Prozent, Note, Rang und Abzeichen aus den Einzelergebnissen."""
    punkte = k["punkte"]
    bericht_lehrkraft = lage.bericht_lehrkraft
    lage.abzuege = sum(b.abzug for b in lage.bugs)
    lage.pflicht = round(
        lage.m0_punkte
        + sum(b.punkte for b in lage.bugs)
        + lage.pruefzellen_punkte
        + lage.m11_mission_punkte
        + lage.abdeckung_punkte
        + lage.regression_punkte
        + lage.bericht_punkte,
        2,
    )
    lage.bonus_summe = min(k["bonus"]["max"], round(sum(lage.bonus.values()), 2))
    lage.punkte = round(lage.pflicht + lage.bonus_summe - lage.abzuege, 2)
    b1 = next(b for b in lage.bugs if b.bug == "M11")
    lage.m11_erfuellt = b1.repro and b1.fix and not b1.reparaturtrupp

    def prozent(lehrkraft: float) -> float:
        return round(max(0.0, min(100.0, lage.punkte + lehrkraft)), 1)

    if bericht_lehrkraft is not None:
        lage.prozent_min = lage.prozent_max = prozent(bericht_lehrkraft)
    else:
        lage.prozent_min = prozent(0)
        lage.prozent_max = prozent(punkte["bericht_lehrkraft"])
    for attr, p in (("note_min", lage.prozent_min), ("note_max", lage.prozent_max)):
        note = list(wertung.note_fuer(p, k))
        if not lage.m11_erfuellt:
            note = [5, "Nicht genügend (M11 fehlt)"]
        if not lage.gueltig:
            note = [None, "ungültig – Prüfsystem verändert"]
        setattr(lage, attr, note)
    lage.rang = wertung.rang_fuer(lage.punkte, k)
    lage.abzeichen = _abzeichen(lage)


def _abzeichen(lage: Lage) -> list[str]:
    m = {s.nr: s.bestanden for s in lage.missionen}
    liste = []
    for nr, name in [
        (1, "Erster Kontakt"),
        (2, "Grenzgänger"),
        (4, "Freund erkannt"),
        (5, "Scharfes Auge"),
        (6, "Schwarmjäger"),
        (8, "Schutzschild"),
        (10, "Nachtschicht"),
        (11, "Dhahran"),
    ]:
        if m.get(nr):
            liste.append(name)
    ohne_hilfe = any(
        s.bestanden and all(b.hinweisstufe == 0 for b in lage.bugs if b.bug in s.bugs)
        for s in lage.missionen
    )
    if ohne_hilfe:
        liste.append("Ohne Hilfe")
    if all(m.values()) and not any(b.reparaturtrupp for b in lage.bugs):
        liste.append("Durchmarsch")
    if lage.bonus_info.get("git_voll") == "ja":
        liste.append("Sauberer Verlauf")
    if lage.bonus.get("csharp"):
        liste.append("Zweite Front")
    if lage.geheim_bestanden:
        liste.append("Letzte Schicht")
    if (lage.abdeckung_prozent or 0) >= 90:
        liste.append("Volle Abdeckung")
    return liste
