"""Einsatzbild mit matplotlib – Ersatz, wenn kein Pygame-Fenster aufgeht (z. B. Colab).

from sim.radar_plot import einsatz_bild
einsatz_bild(9, laufzeit_h=100)
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]


def einsatz_bild(
    mission,
    seed: int = 1,
    laufzeit_h: float | None = None,
    geschwindigkeit: float | None = None,
    src: str | Path = "src",
):
    """Fliegt die Mission headless und zeichnet Radarbild + Zoom auf das Suchfenster."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Rectangle

    pfad = Path(src) if Path(src).is_absolute() else WURZEL / src
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))
    from sim import missionen, welt

    m = missionen.laden(mission)
    w = welt.Welt(m, seed, laufzeit_h, geschwindigkeit)
    while not w.fertig:
        w.schritt()
    e = w.ergebnis()

    plt.style.use("dark_background")
    fig, (radar, zoom) = plt.subplots(
        1, 2, figsize=(13, 6.5), gridspec_kw={"width_ratios": [1.4, 1]}
    )
    r_km = w.radar_reichweite_m / 1000
    for anteil in (0.25, 0.5, 0.75, 1.0):
        radar.add_patch(
            Circle((0, 0), r_km * anteil, fill=False, color="#1f6b38", lw=1)
        )
    radar.add_patch(Circle((0, 0), 20, fill=False, color="#ff9628", lw=1, ls="--"))
    radar.plot(0, 0, "s", color="#5ab4ff", ms=8)
    for o in w.objekte:
        if not o.spur:
            continue
        xs = [x / 1000 for x, _ in o.spur] + [o.x / 1000]
        ys = [y / 1000 for _, y in o.spur] + [o.y / 1000]
        farbe = {"ZERSTÖRT": "#5aff8c", "EINSCHLAG": "#ff4636"}.get(
            o.zustand, "#9fbfa8"
        )
        radar.plot(xs, ys, color=farbe, lw=1.5)
        radar.annotate(
            f"{o.name}\n{o.erstpruefung or ''} · {o.zustand}",
            (xs[-1], ys[-1]),
            color=farbe,
            fontsize=8,
        )
        if o.fenster:
            fx, fy = o.fenster.mitte[0] / 1000, o.fenster.mitte[1] / 1000
            radar.add_patch(
                Rectangle((fx - 0.4, fy - 0.4), 0.8, 0.8, fill=False, color="#ff9628")
            )
    radar.set_xlim(-r_km, r_km)
    radar.set_ylim(-r_km, r_km)
    radar.set_aspect("equal")
    radar.set_xlabel("km Ost")
    radar.set_ylabel("km Nord")
    titel = "MISSION ERFÜLLT" if e.bestanden else "MISSION GESCHEITERT"
    radar.set_title(
        f"Mission {m['nr']} · {m['titel']} · {titel}",
        color="#5aff8c" if e.bestanden else "#ff4636",
    )

    letzte = [o for o in w.objekte if o.fenster]
    if letzte:
        o = max(letzte, key=lambda o: o.fenster.versatz_m)
        b = o.fenster
        farbe = "#ff4636" if b.ergebnis == "VERWORFEN" else "#5aff8c"
        mx, my = b.mitte
        punkte = {
            "1 Erfassung": b.erfassung,
            "2 Vorhersage": b.mitte,
            "3 Messung": b.messung,
        }
        zoom.add_patch(
            Rectangle((mx - 125, my - 125), 250, 250, fill=False, color=farbe, lw=2)
        )
        zoom.plot(*zip(b.erfassung, b.mitte), "--", color="#9fbfa8")
        zoom.plot(*zip(b.mitte, b.messung), "-", color=farbe)
        for text, (px, py) in punkte.items():
            zoom.plot(
                px,
                py,
                "o",
                color="#ff9628" if text.startswith("3") else "#9fbfa8",
                ms=8,
            )
            zoom.annotate(
                text,
                (px, py),
                xytext=(8, 8),
                textcoords="offset points",
                color="#cfe8d4",
            )
        xs = [p[0] for p in punkte.values()]
        ys = [p[1] for p in punkte.values()]
        rand = max(300, 0.15 * max(max(xs) - min(xs), max(ys) - min(ys)))
        halb = max(max(xs) - min(xs), max(ys) - min(ys)) / 2 + rand
        zoom.set_xlim((max(xs) + min(xs)) / 2 - halb, (max(xs) + min(xs)) / 2 + halb)
        zoom.set_ylim((max(ys) + min(ys)) / 2 - halb, (max(ys) + min(ys)) / 2 + halb)
        zoom.set_aspect("equal")
        zoom.set_title(
            f"Prüfung {o.name}: {b.ergebnis}\n"
            f"Messung {b.versatz_m:.0f} m = {b.abweichung_zellen} Zellen neben der Fenstermitte "
            f"(erlaubt: 5)",
            color=farbe,
        )
        zoom.set_xlabel("m Ost")
    else:
        zoom.text(
            0.5, 0.5, "kein Suchfenster geprüft", ha="center", transform=zoom.transAxes
        )
    fig.suptitle(
        f"Laufzeit {e.laufzeit_h:.1f} h · Uhrfehler {e.zeitfehler_s:.4f} s · "
        f"größter Fensterversatz {e.max_versatz_m:.0f} m",
        color="#9fbfa8",
    )
    fig.tight_layout()
    return fig
