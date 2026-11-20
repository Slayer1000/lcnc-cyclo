"""Rohteil (BLK FORM) um ein CAD-Modell festlegen – angelehnt an die Rohteil-Modi üblicher CAM-Systeme.

Alle Maße in Programmkoordinaten (Modell bereits auf den Bezugspunkt gelegt).

Modi:
  fixed       Quader mit fester Größe: Breite/Tiefe/Höhe, Lage je Achse zum Modell
  relative    Relative Quadergröße: Modell-Begrenzungsquader plus Aufmaß
              (keins | seitlich + oben/unten | jede Seite einzeln)
  cyl_fixed   Zylinder mit fester Größe: Durchmesser, Länge, Lage entlang der Achse
  cyl_rel     Relative Zylindergröße: kleinster Zylinder um die Modellpunkte + radiales Aufmaß und
              Aufmaß an beiden Enden
  tube_fixed  Rohr mit fester Größe: zusätzlich Innendurchmesser
  tube_rel    Rohr mit relativer Größe: Innendurchmesser aus dem kleinsten Abstand der Modellpunkte
              zur Achse, Aufmaß radial innen und außen
Zylinder und Rohr: Achse Z (stehend) oder X/Y (liegend), durch die Mitte des Modells.
Aufrunden: Quader wie oben (X/Y je zur Hälfte, Z nach unten), Zylinder auf den Durchmesser
(Innendurchmesser abgerundet), Länge an der unteren/hinteren Seite.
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
    # Zylinder/Rohr
    rot: str = "Z"                              # Achse des Zylinders
    diameter: float = 100.0
    inner: float = 0.0                          # Innendurchmesser (Rohr)
    length: float = 50.0
    cyl_pos: str = "hi"                         # Lage entlang der Achse: hi (oben/hinten) | center | lo
    cyl_pos_offset: float = 0.0
    radial: float = 0.0                         # relativ: radiales Aufmaß (Rohr: innen und außen)
    end_hi: float = 0.0                         # relativ: Aufmaß am oberen/hinteren Ende
    end_lo: float = 0.0                         # relativ: Aufmaß am unteren/vorderen Ende
    # alle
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


def compute_shape(lo, hi, spec: StockSpec, verts=None) -> dict:
    """Rohteil als Beschreibung wie die Übersetzung sie liefert:
    {"min", "max", "axis", ["shape": "cylinder", "rot", "r", "ri", "center"]}."""
    if spec.mode in ("fixed", "relative"):
        mn, mx = compute(lo, hi, spec)
        return {"min": mn, "max": mx, "axis": "Z"}
    lo, hi = list(map(float, lo)), list(map(float, hi))
    ax = "XYZ".index(spec.rot if spec.rot in ("X", "Y", "Z") else "Z")
    a1, a2 = [i for i in range(3) if i != ax]
    c1, c2 = (lo[a1] + hi[a1]) / 2, (lo[a2] + hi[a2]) / 2
    tube = spec.mode.startswith("tube")
    if spec.mode.endswith("_fixed"):
        r = max(float(spec.diameter), 0.0) / 2
        ri = max(float(spec.inner), 0.0) / 2 if tube else 0.0
        length = max(float(spec.length), 0.0)
        o = float(spec.cyl_pos_offset)
        if spec.cyl_pos == "lo":
            a_lo = lo[ax] - o
            a_hi = a_lo + length
        elif spec.cyl_pos == "center":
            m = (lo[ax] + hi[ax]) / 2 + o
            a_lo, a_hi = m - length / 2, m + length / 2
        else:
            a_hi = hi[ax] + o
            a_lo = a_hi - length
    else:
        if verts is not None and len(verts):
            import numpy as np

            V = np.asarray(verts, dtype=float)
            d = np.hypot(V[:, a1] - c1, V[:, a2] - c2)
            rmax, rmin = float(d.max()), float(d.min())
        else:  # ohne Punkte: Ecken des Quaders
            rmax = math.hypot((hi[a1] - lo[a1]) / 2, (hi[a2] - lo[a2]) / 2)
            rmin = 0.0
        r = rmax + float(spec.radial)
        ri = max(rmin - float(spec.radial), 0.0) if tube else 0.0
        a_lo = lo[ax] - float(spec.end_lo)
        a_hi = hi[ax] + float(spec.end_hi)
    if spec.round_to > 0:
        r = _round_up(2 * r, spec.round_to) / 2
        if ri > 0:
            ri = math.floor(2 * ri / spec.round_to + 1e-9) * spec.round_to / 2
        length = a_hi - a_lo
        a_lo -= _round_up(length, spec.round_to) - length
    if ri >= r:
        ri = 0.0
    center = [0.0] * 3
    center[a1], center[a2], center[ax] = c1, c2, (a_lo + a_hi) / 2
    mn, mx = [0.0] * 3, [0.0] * 3
    mn[ax], mx[ax] = a_lo, a_hi
    mn[a1], mx[a1] = c1 - r, c1 + r
    mn[a2], mx[a2] = c2 - r, c2 + r
    rnd = lambda v: round(v, 4)  # noqa: E731
    return {"min": tuple(map(rnd, mn)), "max": tuple(map(rnd, mx)), "axis": "Z", "shape": "cylinder",
            "rot": "XYZ"[ax], "r": rnd(r), "ri": rnd(ri), "center": tuple(map(rnd, center))}


def blk_form_lines(st: dict) -> list[str]:
    """Dialog-Sätze (ohne Satznummer) für das Rohteil."""
    def f(v):
        v = round(float(v), 4)
        t = f"{v:+.4f}".rstrip("0").rstrip(".")
        return "+0" if t in ("+", "-", "-0") else t
    if st.get("shape") == "cylinder":
        rot = st["rot"]
        ax = "XYZ".index(rot)
        words = [f"BLK FORM CYLINDER {rot}", f"D{f(2 * st['r'])[1:]}", f"L{f(st['max'][ax] - st['min'][ax])[1:]}",
                 f"DIST{f(st['max'][ax])}"]
        if st.get("ri"):
            words.append(f"DI{f(2 * st['ri'])[1:]}")
        for i, a in enumerate("XYZ"):  # Achse nicht durch den Nullpunkt: Lage angeben
            if i != ax and abs(st["center"][i]) > 1e-6:
                words.append(f"{a}{f(st['center'][i])}")
        return [" ".join(words)]
    mn, mx = st["min"], st["max"]
    return [f"BLK FORM 0.1 Z X{f(mn[0])} Y{f(mn[1])} Z{f(mn[2])}",
            f"BLK FORM 0.2 X{f(mx[0])} Y{f(mx[1])} Z{f(mx[2])}"]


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


def covers(st: dict, lo, hi, verts=None, tol=1e-3) -> bool:
    """Liegt das Modell vollständig im Rohteil (Quader oder Zylinder/Rohr)?"""
    if st.get("shape") != "cylinder":
        return covers_model(st["min"], st["max"], lo, hi, tol)
    import numpy as np

    ax = "XYZ".index(st["rot"])
    a1, a2 = [i for i in range(3) if i != ax]
    if verts is None or not len(verts):
        lo_, hi_ = list(lo), list(hi)
        verts = [(x, y, z) for x in (lo_[0], hi_[0]) for y in (lo_[1], hi_[1]) for z in (lo_[2], hi_[2])]
    V = np.asarray(verts, dtype=float)
    c = st["center"]
    d = np.hypot(V[:, a1] - c[a1], V[:, a2] - c[a2])
    inside_ax = (V[:, ax] >= st["min"][ax] - tol) & (V[:, ax] <= st["max"][ax] + tol)
    return bool(inside_ax.all() and (d <= st["r"] + tol).all() and (d >= (st.get("ri") or 0) - tol).all())


def shifted(st: dict, d) -> dict:
    """Rohteil um d verschieben (Quader oder Zylinder)."""
    out = dict(st)
    out["min"] = tuple(float(a) + float(b) for a, b in zip(st["min"], d))
    out["max"] = tuple(float(a) + float(b) for a, b in zip(st["max"], d))
    if st.get("center") is not None:
        out["center"] = tuple(float(a) + float(b) for a, b in zip(st["center"], d))
    return out
