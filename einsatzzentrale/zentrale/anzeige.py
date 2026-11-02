"""Terminal-Look der Einsatzzentrale: grün auf schwarz, Funksprüche, Lagekarte."""

from __future__ import annotations

import os
import sys
import time

if os.name == "nt":
    os.system("")  # schaltet ANSI-Farben in der Windows-Konsole ein

_FARBE = not os.environ.get("NO_COLOR")
GRUEN = "\033[92m" if _FARBE else ""
ORANGE = "\033[38;5;208m" if _FARBE else ""
ROT = "\033[91m" if _FARBE else ""
GRAU = "\033[90m" if _FARBE else ""
FETT = "\033[1m" if _FARBE else ""
AUS = "\033[0m" if _FARBE else ""

BREITE = 76


def _schnell() -> bool:
    return bool(os.environ.get("EINSATZ_SCHNELL")) or not sys.stdout.isatty()


def funk(text: str, farbe: str = GRUEN, tempo: float = 0.012) -> None:
    """Gibt Text im Fernschreiber-Stil aus (im Notebook sofort)."""
    if _schnell():
        print(f"{farbe}{text}{AUS}", flush=True)
        return
    sys.stdout.write(farbe)
    for zeichen in text:
        sys.stdout.write(zeichen)
        sys.stdout.flush()
        time.sleep(tempo)
    sys.stdout.write(AUS + "\n")


def zeile(text: str = "", farbe: str = GRUEN) -> None:
    print(f"{farbe}{text}{AUS}", flush=True)


def kopf(titel: str) -> None:
    zeile("═" * BREITE)
    zeile(f"  {titel}", FETT + GRUEN)
    zeile("═" * BREITE)


def abschnitt(titel: str) -> None:
    zeile(f"── {titel} " + "─" * max(0, BREITE - len(titel) - 4))


def zahl(wert: float) -> str:
    """Zahl im österreichischen Format (Komma), ohne überflüssige Nullen."""
    text = f"{wert:.2f}".rstrip("0").rstrip(".")
    return text.replace(".", ",")


def haken(ok: bool) -> str:
    return f"{GRUEN}✔{AUS}" if ok else f"{ROT}✘{AUS}"


def lagekarte(lage, fortschritt: dict, konfig: dict) -> None:
    """Zeigt die komplette Lage: Missionen, Punkte, Note, Rang, Abzeichen."""
    kopf("EINSATZZENTRALE · OPERATION ZEITDRIFT · LAGEKARTE")
    if not lage.gueltig:
        zeile("  PRÜFSYSTEM VERÄNDERT – WERTUNG UNGÜLTIG", ROT + FETT)
        for datei in lage.integritaet:
            zeile(f"    verändert: {datei}", ROT)
        zeile("  Stelle die Dateien wieder her (z. B. git checkout -- <datei>).", ROT)
    zeile(
        f"  Techniker:in  {fortschritt.get('spitzname') or '?':<20} Rang  {lage.rang}"
    )
    if lage.abzeichen:
        zeile(f"  Abzeichen     {', '.join(lage.abzeichen)}")
    zeile()

    abschnitt("MISSIONEN")
    m0 = f"{lage.m0_getoetet}/{lage.m0_gesamt} Mutanten entlarvt"
    if not lage.m0_korrekt_gruen and lage.m0_getoetet:
        m0 += " (aber Tests gegen den echten Notenrechner rot!)"
    zeile(f"  M0 Grundausbildung    {m0:<44} {zahl(lage.m0_punkte):>4}/3")
    bugs = {b.bug: b for b in lage.bugs}
    for m in lage.missionen:
        if not m.frei:
            zeile(f"  M{m.nr} {m.titel:<19} ■ gesperrt", GRAU)
            continue
        status = (
            f"{GRUEN}✔ bestanden{AUS}" if m.bestanden else f"{ORANGE}▶ offen    {AUS}"
        )
        summe = sum(bugs[b].punkte for b in m.bugs)
        maximum = sum(bugs[b].max_punkte for b in m.bugs)
        if m.nr == 11:
            summe += lage.pruefzellen_punkte + lage.m11_mission_punkte
            maximum += (
                konfig["punkte"]["m11_pruefzellen"] + konfig["punkte"]["m11_mission"]
            )
        zeile(
            f"  M{m.nr} {m.titel:<19} {status}{'':<33} {zahl(summe):>4}/{zahl(maximum)}"
        )
        for b in (bugs[x] for x in m.bugs):
            extra = ""
            if b.hinweisstufe:
                extra += f" · Hinweis {b.hinweisstufe}"
            if b.reparaturtrupp:
                extra += f" · {ORANGE}Reparaturtrupp{AUS}"
            if b.repro and b.mutanten_gesamt:
                extra += f" · {b.mutanten_entlarvt}/{b.mutanten_gesamt} Mutanten entlarvt"
            zeile(
                f"       {b.bug:<4} Test {haken(b.repro)}  Fix {haken(b.fix)}  "
                f"Mission {haken(b.mission_ok)}{extra}"
            )
            if b.repro_dateien and (not b.repro or b.mutanten_offen):
                zeile(f"            {b.repro_info}", GRAU)
        if m.nr == 11:
            richtig = sum(lage.pruefzellen.values())
            zeile(f"       Prüfzellen {richtig}/{len(lage.pruefzellen)}")
        if m.frei and not m.bestanden and m.gruende:
            zeile(f"       Letzter Einsatz: {'; '.join(m.gruende)[:60]}", GRAU)
    if lage.geheim_frei:
        status = (
            f"{GRUEN}✔ überstanden{AUS}"
            if lage.geheim_bestanden
            else f"{ORANGE}▶ offen{AUS}"
        )
        zeile(f"  ★  Letzte Schicht      {status}")
    zeile()

    abschnitt("TESTQUALITÄT")
    abdeckung = (
        "coverage fehlt"
        if lage.abdeckung_prozent is None
        else f"{zahl(lage.abdeckung_prozent)} %"
    )
    zeile(
        f"  Abdeckung src/feuerleitung durch tests/eigene: {abdeckung:<14} {zahl(lage.abdeckung_punkte):>4}/5"
    )
    regr = "keine" if not lage.regressionen else f"{len(lage.regressionen)}!"
    zeile(f"  Regressionen: {regr:<46} {zahl(lage.regression_punkte):>4}/5")
    for r in lage.regressionen:
        zeile(f"     {r}", ROT)

    abschnitt("UNTERSUCHUNGSBERICHT (M12)")
    fertig = sum(lage.bericht_abschnitte.values())
    zeile(
        f"  {fertig}/{len(lage.bericht_abschnitte)} Abschnitte, Messwerte {haken(lage.bericht_messwerte)}"
        f"{'':<29} {zahl(lage.bericht_punkte):>4}/5"
    )
    zeile("  (+ bis zu 10 Punkte von der Lehrkraft für den Inhalt)", GRAU)

    abschnitt("BONUS")
    for name, titel in (
        ("geheim", "Letzte Schicht"),
        ("git", "Sauberer Git-Verlauf"),
        ("csharp", "Zweite Front (C#)"),
    ):
        info = lage.bonus_info.get(name, "")
        zeile(f"  {titel:<22} {info:<36} {zahl(lage.bonus.get(name, 0)):>4}")
    if lage.abzuege:
        zeile(f"  Abzüge für Hinweise: −{zahl(lage.abzuege)}", ORANGE)

    zeile("═" * BREITE)
    if lage.prozent_min == lage.prozent_max:
        prozent = f"{zahl(lage.prozent_min)} %"
        note = f"Note {lage.note_min[0]} – {lage.note_min[1]}"
    else:
        prozent = f"{zahl(lage.prozent_min)} – {zahl(lage.prozent_max)} %"
        if lage.note_min[0] == lage.note_max[0]:
            note = f"vorläufige Note {lage.note_min[0]} ({lage.note_min[1]})"
        else:
            note = f"vorläufige Note {lage.note_min[0]} bis {lage.note_max[0]}, je nach Bericht"
    zeile(f"  PUNKTE {zahl(lage.punkte)}   ·   {prozent}   ·   {note}", FETT + GRUEN)
    if not lage.m11_erfuellt:
        zeile(
            "  Für eine positive Note musst du M11 (Mission 11) mit Test beweisen und beheben.",
            GRAU,
        )
    zeile("═" * BREITE)
