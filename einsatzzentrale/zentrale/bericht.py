"""Abschlussbericht (HTML) und Abgabe-ZIP (CLAUDE.md 9.6)."""

from __future__ import annotations

import hashlib
import html
import json
import re
import zipfile
from pathlib import Path

from zentrale.anzeige import zahl

STIL = """
body{background:#0b0f0c;color:#cfe8d4;font-family:'Courier New',monospace;margin:0;padding:24px}
.blatt{max-width:900px;margin:auto;border:1px solid #2a4a33;padding:28px 32px;background:#0f1611}
.banner{color:#ff9628;text-align:center;letter-spacing:.3em;font-size:12px}
h1{font-family:'Arial Black',Arial,sans-serif;color:#5aff8c;letter-spacing:.05em;margin:.4em 0 .1em}
h2{color:#5aff8c;border-bottom:1px solid #2a4a33;padding-bottom:4px;margin-top:1.6em;font-size:16px}
table{border-collapse:collapse;width:100%;font-size:13px}
td,th{border-bottom:1px solid #1f3326;padding:5px 6px;text-align:left;vertical-align:top}
th{color:#8fbf9a;font-weight:normal}
.ok{color:#5aff8c}.nein{color:#ff5a5a}.warn{color:#ff9628}.grau{color:#6f8f78}
.gross{font-size:22px;color:#5aff8c;font-family:'Arial Black',Arial,sans-serif}
.kommentar{border-left:3px solid #5aff8c;padding:8px 14px;margin:18px 0;font-style:italic}
@media print{body{background:#fff;color:#000}.blatt{background:#fff;border-color:#888}
h1,h2,.gross,.ok{color:#064}.banner{color:#a50}}
"""


def code_hash(wurzel: Path) -> str:
    """Hash über src/feuerleitung und tests/eigene – ändert sich bei jeder Codeänderung."""
    h = hashlib.sha256()
    for ordner in ("src/feuerleitung", "tests/eigene"):
        for pfad in sorted((wurzel / ordner).rglob("*.py")):
            h.update(pfad.relative_to(wurzel).as_posix().encode())
            h.update(pfad.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def kommentar(lage) -> str:
    bestanden = sum(m.bestanden for m in lage.missionen)
    if lage.geheim_bestanden:
        return "Letzte Schicht überstanden. Die Batterie ist in besten Händen."
    if bestanden == 11:
        return "Die Scud ist abgefangen – die Uhr läuft jetzt richtig."
    if bestanden >= 10:
        return "Nur noch Dhahran. Der schwierigste Fehler wartet – und er war die ganze Zeit da."
    if bestanden >= 6:
        return "Mehr als die Hälfte der Batterie läuft wieder. Weiter so, Schritt für Schritt."
    if bestanden >= 1:
        return "Die ersten Ziele sind abgefangen. Jeder bewiesene Fix zählt."
    return "Der Einsatz hat gerade erst begonnen. Symptom → Hypothese → Test → Fix."


def _zelle(ok: bool) -> str:
    return '<span class="ok">✔</span>' if ok else '<span class="nein">✘</span>'


def _mutanten(b) -> str:
    """„ (2/3 Mutanten)“ hinter dem Häkchen des Reproduktionstests."""
    if not (b.repro and b.mutanten_gesamt):
        return ""
    titel = html.escape("übersieht: " + "; ".join(b.mutanten_offen)) if b.mutanten_offen else ""
    return f' <small title="{titel}">({b.mutanten_entlarvt}/{b.mutanten_gesamt} Mutanten)</small>'


def html_bericht(
    lage, fortschritt: dict, wurzel: Path, endgueltig: bool = False
) -> str:
    daten = lage.als_dict()
    daten["code_hash"] = code_hash(wurzel)
    daten["spitzname"] = fortschritt.get("spitzname")
    daten["name"] = fortschritt.get("name")
    daten["klasse"] = fortschritt.get("klasse")
    pruefsumme = hashlib.sha256(json.dumps(daten, sort_keys=True).encode()).hexdigest()
    e = html.escape
    bugs = {b.bug: b for b in lage.bugs}

    zeilen = []
    zeilen.append(
        f"<tr><td>M0</td><td>Grundausbildung</td><td>Übungsplatz</td>"
        f"<td colspan=3>{lage.m0_getoetet}/{lage.m0_gesamt} Mutanten entlarvt</td><td></td><td></td>"
        f"<td>{zahl(lage.m0_punkte)}</td></tr>"
    )
    for m in lage.missionen:
        for i, b in enumerate(bugs[x] for x in m.bugs):
            kopf = (
                f"<td>M{m.nr}</td><td>{e(m.titel)}</td>"
                if i == 0
                else "<td></td><td></td>"
            )
            zeilen.append(
                f"<tr>{kopf}<td>{b.bug}</td><td>{_zelle(b.repro)}{_mutanten(b)}</td><td>{_zelle(b.fix)}</td>"
                f"<td>{_zelle(b.mission_ok)}</td><td>{b.hinweisstufe or '–'}</td>"
                f"<td>{'<span class=warn>ja</span>' if b.reparaturtrupp else '–'}</td>"
                f"<td>{zahl(b.punkte)} / {zahl(b.max_punkte)}</td></tr>"
            )
    zeilen.append(
        f"<tr><td>M11</td><td>Prüfzellen</td><td colspan=6>{sum(lage.pruefzellen.values())}/"
        f"{len(lage.pruefzellen)} richtig · Mission {_zelle(lage.missionen[-1].bestanden)}</td>"
        f"<td>{zahl(lage.pruefzellen_punkte + lage.m11_mission_punkte)}</td></tr>"
    )

    if lage.prozent_min == lage.prozent_max:
        ergebnis = f"{zahl(lage.prozent_min)} % · Note {lage.note_min[0]} – {e(str(lage.note_min[1]))}"
    else:
        ergebnis = (
            f"{zahl(lage.prozent_min)} – {zahl(lage.prozent_max)} % · vorläufige Note "
            f"{lage.note_min[0]} bis {lage.note_max[0]} (je nach Bewertung des Berichts)"
        )
    art = (
        "Endgültige Bewertung" if endgueltig else "Abschlusszusammenfassung (vorläufig)"
    )
    ungueltig = (
        ""
        if lage.gueltig
        else (
            '<p class="nein">PRÜFSYSTEM VERÄNDERT – WERTUNG UNGÜLTIG: '
            + e(", ".join(lage.integritaet))
            + "</p>"
        )
    )
    lehrkraft = (
        f"{zahl(lage.bericht_lehrkraft)} / 10"
        if lage.bericht_lehrkraft is not None
        else "ausständig"
    )
    eingebettet = json.dumps(daten, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Einsatzbericht {e(str(fortschritt.get('spitzname') or ''))}</title><style>{STIL}</style></head>
<body><div class="blatt">
<div class="banner">ÜBUNG · EXERCISE · ÜBUNG</div>
<h1>OPERATION ZEITDRIFT</h1><div class="grau">{art} · {e(lage.zeitpunkt)}</div>
{ungueltig}
<h2>TECHNIKER:IN</h2>
<table><tr><th>Name</th><td>{e(str(fortschritt.get('name') or '–'))}</td>
<th>Spitzname</th><td>{e(str(fortschritt.get('spitzname') or '–'))}</td></tr>
<tr><th>Klasse</th><td>{e(str(fortschritt.get('klasse') or '–'))}</td><th>Rang</th><td>{e(lage.rang)}</td></tr>
<tr><th>Abzeichen</th><td colspan=3>{e(', '.join(lage.abzeichen) or '–')}</td></tr></table>
<h2>MISSIONEN</h2>
<table><tr><th>Nr.</th><th>Mission</th><th>Bug</th><th>Test</th><th>Fix</th><th>Mission</th>
<th>Hinweise</th><th>Reparaturtrupp</th><th>Punkte</th></tr>{''.join(zeilen)}</table>
<h2>TESTQUALITÄT</h2>
<table><tr><th>Abdeckung src/feuerleitung</th><td>{'–' if lage.abdeckung_prozent is None else zahl(lage.abdeckung_prozent) + ' %'}</td>
<td>{zahl(lage.abdeckung_punkte)} / 5</td></tr>
<tr><th>Regressionen</th><td>{e('; '.join(lage.regressionen) or 'keine')}</td><td>{zahl(lage.regression_punkte)} / 5</td></tr></table>
<h2>UNTERSUCHUNGSBERICHT</h2>
<table><tr><th>Automatisch (Abschnitte, Messwerte)</th><td>{sum(lage.bericht_abschnitte.values())}/{len(lage.bericht_abschnitte)} · {_zelle(lage.bericht_messwerte)}</td><td>{zahl(lage.bericht_punkte)} / 5</td></tr>
<tr><th>Lehrkraft (Inhalt)</th><td></td><td>{lehrkraft}</td></tr></table>
<h2>BONUS UND ABZÜGE</h2>
<table><tr><th>Letzte Schicht</th><td>{zahl(lage.bonus.get('geheim', 0))}</td></tr>
<tr><th>Git-Verlauf</th><td>{zahl(lage.bonus.get('git', 0))} · {e(lage.bonus_info.get('git', ''))}</td></tr>
<tr><th>Zweite Front (C#)</th><td>{zahl(lage.bonus.get('csharp', 0))} · {e(lage.bonus_info.get('csharp', ''))}</td></tr>
<tr><th>Abzüge (Hinweise)</th><td>−{zahl(lage.abzuege)}</td></tr></table>
<h2>ERGEBNIS</h2>
<div class="gross">{zahl(lage.punkte)} Punkte</div><div>{ergebnis}</div>
{'' if lage.m11_erfuellt else '<p class="warn">Mindestanforderung M11 (Mission 11) nicht erfüllt.</p>'}
<div class="kommentar">{e(kommentar(lage))}</div>
<div class="grau">Prüfsumme {pruefsumme}<br>Code-Stand {daten['code_hash'][:16]}</div>
<script type="application/json" id="einsatzdaten">{eingebettet}</script>
</div></body></html>"""


def bericht_lesen(html_text: str) -> dict | None:
    """Liest die eingebetteten Daten aus einem Abschlussbericht (für bewerten.py)."""
    treffer = re.search(
        r'<script type="application/json" id="einsatzdaten">(.*?)</script>',
        html_text,
        re.S,
    )
    return json.loads(treffer.group(1).replace("<\\/", "</")) if treffer else None


def abgabe_packen(wurzel: Path, ziel: Path, berichtdatei: Path) -> Path:
    """Packt alles, was die Lehrkraft zum Nachprüfen braucht."""
    ausschluss = {"__pycache__", "bin", "obj", ".ipynb_checkpoints"}
    with zipfile.ZipFile(ziel, "w", zipfile.ZIP_DEFLATED) as z:
        for ordner in ("src", "tests/eigene", "csharp", ".git"):
            basis = wurzel / ordner
            if not basis.exists():
                continue
            for pfad in basis.rglob("*"):
                if pfad.is_file() and not ausschluss & set(
                    pfad.relative_to(wurzel).parts
                ):
                    z.write(pfad, pfad.relative_to(wurzel).as_posix())
        for datei in (
            "notebooks/m12_untersuchungsbericht.ipynb",
            "einsatzzentrale/.einsatz/fortschritt.json",
        ):
            if (wurzel / datei).exists():
                z.write(wurzel / datei, datei)
        z.write(berichtdatei, berichtdatei.name)
    return ziel
