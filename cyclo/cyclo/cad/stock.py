"""Rohteil (BLK FORM) um ein CAD-Modell festlegen – angelehnt an die Rohteil-Modi üblicher CAM-Systeme.

Alle Maße in Programmkoordinaten (Modell bereits auf den Bezugspunkt gelegt).

Modi:
  fixed     Quader mit fester Größe: Breite/Tiefe/Höhe, Lage je Achse zum Modell
  relative  Relative Quadergröße: Modell-Begrenzungsquader plus Aufmaß
            (keins | seitlich + oben/unten | jede Seite einzeln)
Beide: auf ein Inkrement aufrunden (Zuwachs in X/Y je zur Hälfte auf beide Seiten, in Z nach unten,
damit die Oberkante – meist der Bezug – bleibt).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

# Lage eines festen Quaders je Achse:
#   "lo"     Rohteil-Unterseite der Achse = Modell-Unterseite − Versatz   (X: links, Y: vorne, Z: unten)
#   "center" Rohteil-Mitte = Modell-Mitte + Versatz
#   "hi"     Rohteil-Oberseite der Achse = Modell-Oberseite + Versatz     (X: rechts, Y: hinten, Z: oben)
#   "origin" X/Y: Rohteil-Minimum = Versatz; Z: Rohteil-Oberkante = Versatz (Bezugspunkt im Programm)
POSITIONS = ("lo", "center", "hi", "origin")


@dataclass
class StockSpec:
    mode: str = "relative"                      # fixed | relative
    # relative
    offset_mode: str = "sides"                  # none | sides | each
    side: float = 0.0                           # seitlich (X/Y beide Richtungen)
    top: float = 0.0
    bottom: float = 0.0
    each: tuple = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)  # −X, +X, −Y, +Y, −Z, +Z
    # fixed
    size: tuple = (100.0, 100.0, 20.0)
    pos: tuple = ("center", "center", "hi")
    pos_offset: tuple = (0.0, 0.0, 0.0)
    # beide
    round_to: float = 0.0
    extra: dict = field(default_factory=dict)


def _round_up(v: float, step: float) -> float:
    if step <= 0:
        return v
    return math.ceil(v / step - 1e-9) * step


def compute(lo, hi, spec: StockSpec):
    """-> (min, max) des Rohteils."""
    lo, hi = list(map(float, lo)), list(map(float, hi))
    if spec.mode == "fixed":
        mn, mx = [0.0] * 3, [0.0] * 3
        for a in range(3):
            size = max(float(spec.size[a]), 0.0)
            p, o = spec.pos[a], float(spec.pos_offset[a])
            if p == "lo":
                mn[a] = lo[a] - o
                mx[a] = mn[a] + size
            elif p == "hi":
                mx[a] = hi[a] + o
                mn[a] = mx[a] - size
            elif p == "origin":
                if a == 2:
                    mx[a] = o
                    mn[a] = o - size
                else:
                    mn[a] = o
                    mx[a] = o + size
            else:
                c = (lo[a] + hi[a]) / 2 + o
                mn[a], mx[a] = c - size / 2, c + size / 2
    else:
        if spec.offset_mode == "none":
            d = (0.0,) * 6
        elif spec.offset_mode == "each":
            d = tuple(float(v) for v in spec.each)
        else:
            s = float(spec.side)
            d = (s, s, s, s, float(spec.bottom), float(spec.top))
        mn = [lo[0] - d[0], lo[1] - d[2], lo[2] - d[4]]
        mx = [hi[0] + d[1], hi[1] + d[3], hi[2] + d[5]]
    if spec.round_to > 0:
        for a in range(3):
            size = mx[a] - mn[a]
            grow = _round_up(size, spec.round_to) - size
            if a == 2:
                mn[a] -= grow
            else:
                mn[a] -= grow / 2
                mx[a] += grow / 2
    return tuple(round(v, 4) for v in mn), tuple(round(v, 4) for v in mx)


def covers_model(mn, mx, lo, hi, tol=1e-6) -> bool:
    """Liegt das Modell vollständig im Rohteil?"""
    return all(mn[a] <= lo[a] + tol and mx[a] >= hi[a] - tol for a in range(3))


def to_dict(spec: StockSpec) -> dict:
    return {k: (list(v) if isinstance(v, tuple) else v) for k, v in spec.__dict__.items() if k != "extra"}


def from_dict(d: dict | None) -> StockSpec:
    s = StockSpec()
    for k, v in (d or {}).items():
        if hasattr(s, k) and k != "extra":
            setattr(s, k, tuple(v) if isinstance(v, list) else v)
    return s
