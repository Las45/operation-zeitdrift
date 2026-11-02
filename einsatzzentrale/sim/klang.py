"""Synthetische Klänge für den Simulator (keine fremden Audiodateien, keine Lizenzfragen)."""

from __future__ import annotations

import numpy as np

RATE = 44_100


def _huelle(n: int, an: float = 0.005, ab: float = 0.05) -> np.ndarray:
    h = np.ones(n)
    a, b = int(an * RATE), int(ab * RATE)
    if a:
        h[:a] = np.linspace(0, 1, a)
    if b:
        h[-b:] = np.linspace(1, 0, b)
    return h


def _ton(freq: float, dauer: float, lautstaerke: float = 0.4) -> np.ndarray:
    t = np.arange(int(dauer * RATE)) / RATE
    return np.sin(2 * np.pi * freq * t) * lautstaerke * _huelle(len(t))


def _rauschen(dauer: float, rng: np.random.Generator) -> np.ndarray:
    return rng.uniform(-1, 1, int(dauer * RATE))


def _tiefpass(signal: np.ndarray, staerke: np.ndarray | float) -> np.ndarray:
    """Einfacher Tiefpass erster Ordnung, staerke 0 … 1 (1 = sehr dumpf)."""
    aus = np.empty_like(signal)
    s = np.broadcast_to(staerke, signal.shape)
    y = 0.0
    for i, x in enumerate(signal):
        y = s[i] * y + (1 - s[i]) * x
        aus[i] = y
    return aus


def alarm() -> np.ndarray:
    teile = [_ton(f, 0.22, 0.35) for _ in range(3) for f in (660, 880)]
    return np.concatenate(teile)


def ping() -> np.ndarray:
    t = np.arange(int(0.25 * RATE)) / RATE
    return np.sin(2 * np.pi * 1320 * t) * 0.3 * np.exp(-t * 18)


def start() -> np.ndarray:
    rng = np.random.default_rng(1)
    n = int(1.0 * RATE)
    verlauf = np.linspace(0.6, 0.97, n)
    s = _tiefpass(_rauschen(1.0, rng), verlauf) * 2.5
    return s * _huelle(n, 0.02, 0.4) * 0.6


def explosion() -> np.ndarray:
    rng = np.random.default_rng(2)
    t = np.arange(int(1.4 * RATE)) / RATE
    s = _tiefpass(_rauschen(1.4, rng), 0.93) * 4
    return np.clip(s * np.exp(-t * 3.2), -1, 1) * 0.9


def tippen() -> np.ndarray:
    rng = np.random.default_rng(3)
    t = np.arange(int(0.012 * RATE)) / RATE
    return _rauschen(0.012, rng) * np.exp(-t * 400) * 0.25


def als_int16_stereo(signal: np.ndarray) -> np.ndarray:
    mono = (np.clip(signal, -1, 1) * 32767).astype(np.int16)
    return np.ascontiguousarray(np.column_stack([mono, mono]))
