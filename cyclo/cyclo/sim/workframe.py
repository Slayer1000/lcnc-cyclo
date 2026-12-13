"""Bahn im Werkstück bei Maschinen mit Tisch- oder Kopfdrehachsen.

Die Bahn aus dem Tracer steht in Programmkoordinaten. Bei Tischdrehachsen dreht sich das Werkstück
mit dem Tisch: Ohne TCP (Identität/trivkins) sind X Y Z Gelenkkoordinaten, mit TCP (M428, trt-kins)
schon Werkstückkoordinaten. Für Linien-/Werkstückansicht und Abtrag wird die Bahn in das ungedrehte
Werkstück umgerechnet (``Machine.work_frame``); dreht der Tisch während einer Bewegung, wird in
kleinen Winkelschritten zerlegt, weil die Bahn im Werkstück dann ein Bogen ist.
"""

from __future__ import annotations

import dataclasses
import math

import numpy as np


def _six(q) -> np.ndarray:
    return np.array(tuple(q[:6]) + (0.0,) * (6 - len(q[:6])), dtype=float)


def to_work_points(m, datum, points, tcp: bool, max_deg: float = 2.0, tool_len: float = 0.0) -> list:
    """Punkte (x, y, z, a, b, c) -> gleiche Form, x y z im Werkstück (Drehwinkel bleiben stehen)."""
    out = []
    prev = None
    for q in points:
        q = _six(q)
        if prev is not None:
            n = max(1, int(math.ceil(float(np.max(np.abs(q[3:] - prev[3:]))) / max_deg)))
            for k in range(1, n):
                r = prev + (q - prev) * (k / n)
                p, _u = m.work_frame(r, datum, tcp, tool_len)
                out.append(tuple(float(v) for v in p) + tuple(float(v) for v in r[3:]))
        p, _u = m.work_frame(q, datum, tcp, tool_len)
        out.append(tuple(float(v) for v in p) + tuple(float(v) for v in q[3:]))
        prev = q
    return out


def display_moves(m, datum, moves, tool_lens: dict | None = None) -> list:
    """Kopien der Bewegungen mit Punkten im Werkstück (gleiche Anzahl, gleiche Reihenfolge)."""
    tl = tool_lens or {}
    return [dataclasses.replace(mv, points=to_work_points(m, datum, mv.points, bool(getattr(mv, "tcp", False)),
                                                          tool_len=float(tl.get(mv.tool, 0.0) or 0.0)))
            for mv in moves]


def bounds(moves):
    """((min), (max)) der Vorschubbewegungen (sonst aller) – wie ``TraceResult.bounds``."""
    pts = [p[:3] for mv in moves if mv.kind != "rapid" for p in mv.points]
    if not pts:
        pts = [p[:3] for mv in moves for p in mv.points]
    if not pts:
        return None
    a = np.array(pts, dtype=float)
    return tuple(float(v) for v in a.min(axis=0)), tuple(float(v) for v in a.max(axis=0))


def work_from_joints(m, joints: dict, datum, tool_len: float = 0.0):
    """Gelenkstellung (live) -> (Spitze, Werkzeugachse) im Werkstück, relativ zum Nullpunkt."""
    R, t = m.table_transform(joints)
    tip = m.tip_from_joints(joints, tool_len)
    return R.T @ (tip - t) - np.asarray(datum, dtype=float), R.T @ m.tool_axis(joints)
