"""Maschinenmodell: Lage der Bauteile je Achsstellung, Arbeitsraum- und Kollisionsprüfung.

Arbeitsraum: jede Bahnposition wird mit Bezugspunkt (G54) und Werkzeuglänge in
Gelenkkoordinaten umgerechnet und gegen die Software-Endschalter geprüft.
Kollision (DCM-ähnlich, vereinfacht): Bauteile der Werkzeugseite (Z-Schlitten,
Schwenkkopf, Werkzeug) gegen die Werkstückseite (Tisch, Sattel, Rohteil) als
achsparallele Hüllquader entlang der Bahn.
"""

from __future__ import annotations

from ..i18n import _t

import math
from dataclasses import dataclass

import numpy as np

from ..machines import Machine, Part


@dataclass
class Finding:
    line: int
    kind: str  # limit | collision
    text: str


def _box_corners(p: Part):
    d = p.dims
    if p.shape == "mesh":
        v = p.mesh(coarse=True).reshape(-1, 3)
        lo, hi = v.min(axis=0), v.max(axis=0)
        return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    if p.shape == "box":
        xs, ys, zs = (d[0], d[3]), (d[1], d[4]), (d[2], d[5])
    elif p.shape == "cyl_z":
        r = max(d[1], d[3])
        ox, oy, oz = p.origin
        xs, ys, zs = (ox - r, ox + r), (oy - r, oy + r), (oz + d[0], oz + d[2])
    elif p.shape == "cyl_y":
        ox, oy, oz = p.origin
        xs, ys, zs = (ox - d[1], ox + d[1]), (oy + d[0], oy + d[2]), (oz - d[1], oz + d[1])
    else:
        ox, oy, oz = p.origin
        xs, ys, zs = (ox + d[0], ox + d[2]), (oy - d[1], oy + d[1]), (oz - d[1], oz + d[1])
    return np.array([[x, y, z] for x in xs for y in ys for z in zs], dtype=float)


def link_transform(m: Machine, link: str, j: dict):
    """(R, t) für ein Glied bei Gelenkstellung j = {"X","Y","Z","B"}."""
    R = np.eye(3)
    t = np.zeros(3)
    if link == "y":
        t = np.array([0.0, -j.get("Y", 0.0), 0.0])
    elif link == "x":
        t = np.array([-j.get("X", 0.0), -j.get("Y", 0.0), 0.0])
    elif link == "z":
        t = np.array([0.0, 0.0, j.get("Z", 0.0)])
    elif link in ("b", "tool"):
        b = math.radians(j.get("B", 0.0)) * m.b_direction
        # Kinematik: Spitze bei +L*sin(B) -> Drehung um Y mit -B
        c, s = math.cos(-b), math.sin(-b)
        R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        piv = np.array(m.pivot)
        t = np.array([0.0, 0.0, j.get("Z", 0.0)]) + piv - R @ piv
    return R, t


def part_corners(m: Machine, p: Part, j: dict) -> np.ndarray:
    R, t = link_transform(m, p.link, j)
    return _box_corners(p) @ R.T + t


_PTS_CACHE: dict = {}


def _mesh_points(p: Part) -> np.ndarray:
    """Prüfpunkte eines Netzes: Ecken und Dreiecksmitten des groben Netzes (Glied-System)."""
    key = (p.dims, tuple(p.origin))
    if key not in _PTS_CACHE:
        tri = p.mesh(coarse=True)
        pts = np.vstack([tri.reshape(-1, 3), tri.mean(axis=1)])
        _PTS_CACHE[key] = np.unique(np.round(pts, 3), axis=0)
    return _PTS_CACHE[key]


def _hits(m: Machine, p: Part, j: dict, box, gap=0.5) -> bool:
    """Genauer Test nach Hüllquader-Treffer: Netzpunkte im Quader (andere Formen: Hüllquader)."""
    if p.shape != "mesh":
        return True
    R, t = link_transform(m, p.link, j)
    P = _mesh_points(p) @ R.T + t
    lo, hi = np.asarray(box[0]) + gap, np.asarray(box[1]) - gap
    return bool(np.any(np.all((P > lo) & (P < hi), axis=1)))


def aabb(pts):
    return pts.min(axis=0), pts.max(axis=0)


def _overlap(a, b, gap=0.0):
    return bool(np.all(a[0] < b[1] - gap) and np.all(b[0] < a[1] - gap))


def tool_part(tool_len: float, radius: float) -> Part:
    return Part(_t("Werkzeug"), "tool", "cyl_z", (-tool_len, radius, 0.0, radius), side="tool")


def default_datum(m: Machine, stock) -> tuple:
    """Werkstück mittig auf dem Tisch bzw. auf dem Spannmittel (für die Prüfung im Programmieren)."""
    tx, ty = getattr(m, "table_center", (0.0, 0.0))
    top = m.table_top + getattr(m, "fixture_height", 0.0)
    if not stock or "min" not in stock:
        return (tx, ty, top)
    mn, mx = stock["min"], stock["max"]
    return (tx - (mn[0] + mx[0]) / 2, ty - (mn[1] + mx[1]) / 2, top - mn[2])


def check_program(m: Machine, moves, tools: dict, datum=(0.0, 0.0, 0.0), stock=None, limits=None,
                  every_mm=5.0, max_findings=20) -> list[Finding]:
    """Bahn gegen Endschalter und Maschinenbauteile prüfen.

    datum: Lage des Werkstück-Nullpunkts in Maschinenkoordinaten (G54).
    stock: {"min":..,"max":..} in Werkstückkoordinaten (für Kopf-gegen-Rohteil).
    tools: {T: {"R":.., "L":..}}.
    """
    limits = limits or m.limits
    out: list[Finding] = []
    seen = set()
    work_parts = [p for p in m.parts if p.side == "work"]
    head_parts = [p for p in m.parts if p.side == "tool"]
    stock_box = None
    if stock and "min" in stock and "max" in stock:
        stock_box = (np.array(stock["min"]) + datum, np.array(stock["max"]) + datum)

    def add(line, kind, text):
        key = (kind, text.split(":")[0])
        if key in seen or len(out) >= max_findings:
            return
        seen.add(key)
        out.append(Finding(line, kind, text))

    for mv in moves:
        td = tools.get(mv.tool, {})
        tl = float(td.get("L", 0.0) or 0.0)
        tr = float(td.get("R", 0.0) or 0.0)
        pts = mv.points if mv.start_known else mv.points[-1:]
        samples = [tuple(pts[0][:6])] if not mv.start_known else []
        for a, b in zip(pts[:-1], pts[1:]):
            ln = math.dist(a[:3], b[:3])
            n = max(1, int(ln / every_mm))
            samples += [tuple(a[i] + (b[i] - a[i]) * k / n for i in range(min(len(a), 6))) for k in range(1, n + 1)]
        for q in samples:
            j = {"X": q[0] + datum[0], "Y": q[1] + datum[1], "Z": q[2] + datum[2] + tl,
                 "B": q[4] if len(q) > 4 else 0.0}
            for ax, (lo, hi) in limits.items():
                v = j.get(ax)
                if v is None:
                    continue
                if v < lo - 1e-6 or v > hi + 1e-6:
                    add(mv.line, "limit", _t('Endschalter {0}: {1:.1f} außerhalb {2:g}…{3:g}').format(ax, v, lo, hi))
            if mv.kind != "rapid" and not head_parts:
                continue
            heads = [aabb(part_corners(m, p, j)) for p in head_parts]
            tool_box = aabb(part_corners(m, tool_part(tl, tr), j)) if tl > 0 else None
            for p in work_parts:
                wb = aabb(part_corners(m, p, j))
                for hp, hb in zip(head_parts, heads):
                    if _overlap(hb, wb, gap=0.5) and _hits(m, hp, j, wb):
                        add(mv.line, "collision", _t('Kollision: {0} mit {1}').format(hp.name, p.name))
                if tool_box is not None and _overlap(tool_box, wb, gap=0.5):
                    add(mv.line, "collision", _t('Kollision: Werkzeug mit {0}').format(p.name))
            if stock_box is not None:
                # Rohteil fährt mit dem Tisch: in Maschinenkoordinaten um -X/-Y verschoben
                shift = np.array([-j["X"], -j["Y"], 0.0])
                rb = (stock_box[0] + shift, stock_box[1] + shift)
                for hp, hb in zip(head_parts, heads):
                    if _overlap(hb, rb, gap=0.5) and _hits(m, hp, j, rb):
                        add(mv.line, "collision", _t('Kollision: {0} mit Rohteil').format(hp.name))
    return out
