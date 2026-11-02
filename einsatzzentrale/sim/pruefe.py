"""Headless Missionsprüfung.

Beispiele (im Ordner einsatzzentrale/):

    python -m sim.pruefe --mission 3
    python -m sim.pruefe --mission alle --seeds 5
    python -m sim.pruefe --mission 11 --laufzeit-h 8
    python -m sim.pruefe --mission 11 --geschwindigkeit 250     (Rückblick: Flugzeug statt Scud)
    python -m sim.pruefe --mission 4 --src lehrkraft/loesungen/src --json

Exit-Code 0, wenn alle geprüften Einsätze bestanden sind, sonst 1.
"""

import argparse
import contextlib
import json
import math
import random
import sys
import traceback
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]


def _pfad_setzen(src: str) -> None:
    pfad = Path(src)
    if not pfad.is_absolute():
        pfad = WURZEL / pfad
    sys.path.insert(0, str(pfad))


def pruefen(
    mission_id: str,
    seeds: list[int],
    laufzeit_h: float | None = None,
    geschwindigkeit_ms: float | None = None,
) -> list[dict]:
    """Spielt eine Mission mit mehreren Seeds und liefert die Ergebnisse als Dicts."""
    from sim import missionen, welt

    mission = missionen.laden(mission_id)
    ergebnisse = []
    for seed in seeds:
        try:
            e = welt.einsatz(mission, seed, laufzeit_h, geschwindigkeit_ms)
            ergebnisse.append(
                {
                    "mission": mission["id"],
                    "titel": mission["titel"],
                    "seed": seed,
                    "bestanden": e.bestanden,
                    "gruende": e.gruende,
                    "laufzeit_h": round(e.laufzeit_h, 3),
                    "zeitfehler_s": e.zeitfehler_s,
                    "max_versatz_m": e.max_versatz_m,
                    "ziele": [
                        {
                            "name": o.name,
                            "zustand": o.zustand,
                            "erstpruefung": o.erstpruefung,
                            "versatz_m": o.versatz_m,
                            "beschossen": o.beschossen,
                            "erfasst_s": o.erfasst_s,
                            "erfasst_bei": o.erfasst_bei,
                            "radarquerschnitt_m2": o.radarquerschnitt_m2,
                        }
                        for o in e.objekte
                    ],
                    "protokoll": [f"t={p.t:>3}s  {p.text}" for p in e.protokoll],
                    "absturz": None,
                }
            )
        except Exception as fehler:  # Schülercode darf die Prüfung nicht abbrechen
            ergebnisse.append(
                {
                    "mission": mission["id"],
                    "titel": mission["titel"],
                    "seed": seed,
                    "bestanden": False,
                    "gruende": [f"Absturz: {type(fehler).__name__}: {fehler}"],
                    "absturz": traceback.format_exc(),
                }
            )
    return ergebnisse


def _erfassung(ziel: dict) -> str:
    """Wo und wie schnell das Ziel bei der ersten Erfassung durch das Radar war."""
    from sim.welt import kurs_text

    if not ziel.get("erfasst_bei"):
        return "nicht erfasst"
    x, y, vx, vy = ziel["erfasst_bei"]
    return (
        f"erfasst bei t={ziel['erfasst_s']} s: x={round(x / 1000, 1) + 0:+.1f} km, y={round(y / 1000, 1) + 0:+.1f} km "
        f"({math.hypot(x, y) / 1000:.1f} km entfernt), {math.hypot(vx, vy):.0f} m/s, "
        f"Kurs {kurs_text(vx, vy)}, Radarquerschnitt {ziel.get('radarquerschnitt_m2', 1.0):g} m²"
    )


def _bericht(ergebnisse: list[dict], ausfuehrlich: bool) -> str:
    zeilen = [
        f"{'Mission':<22}| {'erwartet':<10}| {'Ergebnis':<36}| ",
        "-" * 75,
    ]
    for e in ergebnisse:
        name = f"{e['mission']} {e['titel']}"[:21]
        if e["bestanden"]:
            text = f"bestanden (Seed {e['seed']})"
        else:
            text = "; ".join(e["gruende"])[:35]
        zeilen.append(
            f"{name:<22}| {'bestanden':<10}| {text:<36}| {'✔' if e['bestanden'] else '✘'}"
        )
    zeilen.append("")
    for e in ergebnisse:
        if e.get("absturz"):
            zeilen.append(f"--- Absturz bei Seed {e['seed']} ---")
            zeilen.append(e["absturz"])
            continue
        zeilen.append(
            f"Einsatzbericht {e['mission']} (Seed {e['seed']}): Laufzeit {e['laufzeit_h']:.2f} h, "
            f"Uhrfehler {e['zeitfehler_s']:.4f} s, größter Fensterversatz {e['max_versatz_m']:.0f} m"
        )
        for z in e["ziele"]:
            versatz = "–" if z["versatz_m"] is None else f"{z['versatz_m']:.0f} m"
            zeilen.append(
                f"   {z['name']:<20} {z['zustand']:<11} Prüfung: {z['erstpruefung'] or '–':<10} Versatz: {versatz}"
            )
            zeilen.append(f"   {'':<20} {_erfassung(z)}")
        if ausfuehrlich:
            zeilen.extend("   " + p for p in e["protokoll"])
    return "\n".join(zeilen)


def main(argumente: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Missionen headless prüfen.")
    parser.add_argument(
        "--mission", default="alle", help="1 … 11, letzte_schicht oder alle"
    )
    parser.add_argument("--seeds", type=int, default=3, help="Anzahl zufälliger Seeds")
    parser.add_argument(
        "--seed", type=int, action="append", help="fester Seed (mehrfach möglich)"
    )
    parser.add_argument(
        "--src", default="src", help="Ordner, der das Paket feuerleitung enthält"
    )
    parser.add_argument(
        "--laufzeit-h", type=float, help="Systemlaufzeit erzwingen (Stunden)"
    )
    parser.add_argument(
        "--geschwindigkeit",
        type=float,
        help="Geschwindigkeit der Ziele erzwingen (m/s)",
    )
    parser.add_argument(
        "--json", action="store_true", help="Ergebnis als JSON ausgeben"
    )
    parser.add_argument(
        "-v", "--ausfuehrlich", action="store_true", help="Einsatzprotokoll zeigen"
    )
    args = parser.parse_args(argumente)

    _pfad_setzen(args.src)
    seeds = args.seed or [random.randrange(1_000_000) for _ in range(args.seeds)]
    ids = [str(n) for n in range(1, 12)] if args.mission == "alle" else [args.mission]

    ergebnisse = []
    # print() im Schülercode darf das JSON nicht zerstören → während des Fluges nach stderr
    with contextlib.redirect_stdout(sys.stderr if args.json else sys.stdout):
        for mission_id in ids:
            ergebnisse.extend(
                pruefen(mission_id, seeds, args.laufzeit_h, args.geschwindigkeit)
            )

    if args.json:
        print(json.dumps(ergebnisse, ensure_ascii=False, indent=1))
    else:
        print(_bericht(ergebnisse, args.ausfuehrlich))
    return 0 if all(e["bestanden"] for e in ergebnisse) else 1


if __name__ == "__main__":
    sys.exit(main())
