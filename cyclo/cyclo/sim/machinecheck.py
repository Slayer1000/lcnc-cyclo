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
    pos: tuple | None = None   # Werkzeugspitze im Programm (x, y, z, b), wo es auftritt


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


def _is_table_link(m: Machine, link: str) -> bool:
    return link == "work" or (len(link) == 2 and link[0] == "t" and any(
        a.name == link[1].upper() for a in getattr(m, "table_axes", ())))


def _is_head_link(m: Machine, link: str) -> bool:
    if link == "tool" and getattr(m, "tool_bent", False):
        return True
    return bool(getattr(m, "head_axes", None)) and (link == "tool" or (
        len(link) == 2 and link[0] == "h" and any(a.name == link[1].upper() for a in m.head_axes)))


def _slide(m: Machine) -> bool:
    return bool(getattr(m, "tool_slide", False))


def link_transform(m: Machine, link: str, j: dict):
    """(R, t) für ein Glied bei Gelenkstellung j = {"X","Y","Z","A","B","C"}.

    Drehmaschinen (``tool_slide``): Glied „z“ = Bettschlitten (fährt Z), „x“ = Querschlitten mit Revolver bzw.
    Kopf (fährt X, Y, Z); das Werkstück (Spindel, Tischglieder) steht."""
    R = np.eye(3)
    t = np.zeros(3)
    move = np.array([0.0, 0.0, j.get("Z", 0.0)])
    if _slide(m):
        move = np.array([j.get("X", 0.0), j.get("Y", 0.0), j.get("Z", 0.0)])
    if _is_head_link(m, link):
        R, t = m.head_transform(j, None if link == "tool" else link[1])
        if link == "tool" and m.tool_bent:
            R = R @ m.tool_base()
        return R, t + move
    if _is_table_link(m, link):
        R, t = m.table_transform(j, None if link == "work" else link[1])
        return R, t + (np.zeros(3) if _slide(m) else np.array([-j.get("X", 0.0), -j.get("Y", 0.0), 0.0]))
    if _slide(m):
        if link == "z":
            t = np.array([0.0, 0.0, j.get("Z", 0.0)])
        elif link in ("x", "tool"):
            t = move
        return R, t
    if link == "y":
        t = np.array([0.0, -j.get("Y", 0.0), 0.0])
    elif link == "x":
        t = np.array([-j.get("X", 0.0), -j.get("Y", 0.0), 0.0])
    elif link == "z":
        t = np.array([0.0, 0.0, j.get("Z", 0.0)])
    elif link in ("b", "tool") and not getattr(m, "head_b", True):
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


def holder_part(stack) -> Part | None:
    """Halter als umhüllender Zylinder (Bezugslinie bis Halterunterkante, größter Radius)."""
    segs = [x for x in (stack or ()) if max(x[2], x[3]) > 0]
    if not segs:
        return None
    return Part(_t("Halter"), "tool", "cyl_z", (min(x[1] for x in segs), max(max(x[2], x[3]) for x in segs), 0.0,
                                                max(max(x[2], x[3]) for x in segs)), side="tool")


def fixture_parts(m: Machine, stock=None) -> list:
    """Körper des aufgespannten Spannmittels als Werkstück-seitige Bauteile auf dem Tisch (Glied „x“)."""
    fx = getattr(m, "fixture", None)
    if fx is None:
        return []
    from ..machines import TriPart

    cols = {"base": (0.35, 0.45, 0.62), "fixed": (0.45, 0.55, 0.72), "loose": (0.55, 0.62, 0.78)}
    out = []
    for (name, part, _t0), (_n, tris) in zip(fx.bodies, fx.table_tris(stock)):
        out.append(TriPart(name or _t("Spannmittel"), "x", tris, cols.get(part, (0.4, 0.5, 0.65))))
    return out


def stock_part(m: Machine, stock, datum) -> Part | None:
    """Rohteil als Bauteil des Werkstück-Glieds (dreht bei Tischachsen mit)."""
    if not stock or "min" not in stock or "max" not in stock:
        return None
    mn, mx = np.asarray(stock["min"], float) + datum, np.asarray(stock["max"], float) + datum
    return Part(_t("Rohteil"), "work", "box", (*mn, *mx), (0.66, 0.71, 0.78), "work")


def default_datum(m: Machine, stock) -> tuple:
    """Werkstück mittig auf dem Tisch bzw. auf dem Spannmittel (für die Prüfung im Programmieren).

    Maschinen mit Tischdrehachsen: Nullpunkt im Drehpunkt (``Machine.table_origin``)."""
    if getattr(m, "table_axes", None) or getattr(m, "work_origin", None) is not None:
        return tuple(float(v) for v in m.table_origin())
    if getattr(m, "fixture", None) is not None:
        return m.fixture.stock_datum(stock)
    tx, ty = getattr(m, "table_center", (0.0, 0.0))
    top = m.table_top + getattr(m, "fixture_height", 0.0)
    if not stock or "min" not in stock:
        return (tx, ty, top)
    mn, mx = stock["min"], stock["max"]
    return (tx - (mn[0] + mx[0]) / 2, ty - (mn[1] + mx[1]) / 2, top - mn[2])


def _trans(link: str, J: np.ndarray, slide: bool = False) -> np.ndarray:
    """Verschiebeanteil von link_transform für viele Stellungen J (N×6: X, Y, Z, A, B, C)."""
    T = np.zeros((len(J), 3))
    if slide:   # Drehmaschine: Werkzeugseite fährt, Werkstück steht
        if link == "z":
            T[:, 2] = J[:, 2]
        elif link in ("x", "tool") or (len(link) == 2 and link[0] == "h"):
            T[:] = J[:, :3]
        return T
    if link == "y":
        T[:, 1] = -J[:, 1]
    elif link == "x" or link == "work" or (len(link) == 2 and link[0] == "t"):
        T[:, 0], T[:, 1] = -J[:, 0], -J[:, 1]
    elif link in ("z", "b", "tool") or (len(link) == 2 and link[0] == "h"):
        T[:, 2] = J[:, 2]
    return T


def _part_boxes(m: Machine, p: Part, J: np.ndarray, B_keys, B_vals):
    """Hüllquader (lo, hi) eines Bauteils für alle Stellungen J – Drehanteil je Drehachsstellung nur einmal."""
    corners = _box_corners(p)
    lo = np.empty((len(J), 3))
    hi = np.empty((len(J), 3))
    for k, abc in enumerate(B_vals):
        R, t0 = link_transform(m, p.link, {"X": 0.0, "Y": 0.0, "Z": 0.0, "A": abc[0], "B": abc[1], "C": abc[2]})
        c = corners @ R.T + t0
        sel = B_keys == k
        lo[sel], hi[sel] = c.min(axis=0), c.max(axis=0)
    T = _trans(p.link, J, _slide(m))
    return lo + T, hi + T


def _overlaps(alo, ahi, blo, bhi, gap=0.0) -> np.ndarray:
    return np.all(alo < bhi - gap, axis=1) & np.all(blo < ahi - gap, axis=1)


def _samples(moves, every_mm):
    """Prüfpunkte wie bisher: Zwischenpunkte alle every_mm, Startpunkt nur ohne bekannten Anfang."""
    def six(q):
        return tuple(q[:6]) + (0.0,) * (6 - len(q[:6]))

    rows, meta = [], []
    for mi, mv in enumerate(moves):
        pts = mv.points if mv.start_known else mv.points[-1:]
        if not mv.start_known:
            rows.append(six(pts[0]))
            meta.append(mi)
        for a, b in zip(pts[:-1], pts[1:]):
            a, b = np.array(six(a)), np.array(six(b))
            ln = math.dist(a[:3], b[:3])
            # Drehachsen: etwa alle 2° ein Prüfpunkt (Tisch schwenkt das Werkstück unter dem Werkzeug)
            n = max(1, int(ln / every_mm), int(np.max(np.abs(b[3:] - a[3:])) / 2.0))
            for k in range(1, n + 1):
                rows.append(tuple(a + (b - a) * (k / n)))
                meta.append(mi)
    return np.array(rows, dtype=float).reshape(-1, 6), np.array(meta, dtype=int)


def check_program(m: Machine, moves, tools: dict, datum=(0.0, 0.0, 0.0), stock=None, limits=None,
                  every_mm=5.0, max_findings=20, check_limits=True, check_collision=True) -> list[Finding]:
    """Bahn gegen Endschalter und Maschinenbauteile prüfen.

    datum: Lage des Werkstück-Nullpunkts in Maschinenkoordinaten (G54).
    stock: {"min":..,"max":..} in Werkstückkoordinaten (für Kopf-gegen-Rohteil).
    tools: {T: {"R":.., "L":..}}.

    Gerechnet wird für alle Prüfpunkte auf einmal (numpy); nur Punkte mit Hüllquader-Treffer
    werden einzeln genau geprüft. Ergebnis wie bei der punktweisen Prüfung: je Endschalter-Achse
    der erste Verstoß und die erste Kollision, in Bahnreihenfolge.
    """
    limits = limits or m.limits
    out: list[Finding] = []
    seen = set()
    work_parts = [p for p in m.parts if p.side == "work"] + fixture_parts(m, stock)
    head_parts = [p for p in m.parts if p.side == "tool"]
    stock_box = None
    rotates = bool(getattr(m, "rotates", False))
    if rotates:   # Rohteil (dreht mit dem Tisch) als Bauteil des Werkstück-Glieds genau gegen den Kopf prüfen
        sp = stock_part(m, stock, np.asarray(datum, float))
        if sp is not None and head_parts:
            sp.side = "stock"   # nur gegen Kopfbauteile (Werkzeug/Halter dürfen ins Rohteil)
            work_parts.append(sp)
    elif stock and "min" in stock and "max" in stock:
        stock_box = (np.array(stock["min"]) + datum, np.array(stock["max"]) + datum)

    def add(line, kind, text, pos=None):
        key = (kind, text.split(":")[0])
        if key in seen or len(out) >= max_findings:
            return
        seen.add(key)
        out.append(Finding(line, kind, text, pos))

    Q, owner = _samples(moves, every_mm)
    if not len(Q):
        return out
    TL = np.zeros(len(moves))
    TR = np.zeros(len(moves))
    TH = np.zeros(len(moves), dtype=int)   # Index in hparts (0 = kein Halter)
    hparts = [None]
    for mi, mv in enumerate(moves):
        td = tools.get(mv.tool, {})
        TL[mi] = float(td.get("L", 0.0) or 0.0)
        TR[mi] = float(td.get("R", 0.0) or 0.0)
        hp = holder_part(td.get("HOLDER_STACK"))
        if hp is not None:
            if hp not in hparts:
                hparts.append(hp)
            TH[mi] = hparts.index(hp)
    tl, tr, th = TL[owner], TR[owner], TH[owner]
    if rotates:   # Kinematik: Tisch dreht das Werkstück, Kopf mit TCP verschiebt die Linearachsen
        TCP = np.array([bool(getattr(mv, "tcp", False)) for mv in moves])[owner]
        J = np.array([[jd["X"], jd["Y"], jd["Z"], q[3], q[4], q[5]]
                      for q, c, L in zip(Q, TCP, tl) for jd in (m.joints_for(q, datum, float(L), bool(c)),)])
    else:
        J = np.column_stack([Q[:, 0] + datum[0], Q[:, 1] + datum[1], Q[:, 2] + datum[2] + tl,
                             Q[:, 3], Q[:, 4], Q[:, 5]])
    axes = {"X": 0, "Y": 1, "Z": 2, "A": 3, "B": 4, "C": 5}

    events = []  # (Prüfpunkt, Rang im Punkt, Satz, Art, Text)
    for rank, (ax, (lo, hi)) in enumerate(limits.items() if check_limits else ()):
        if ax not in axes:
            continue
        v = J[:, axes[ax]]
        bad = np.nonzero((v < lo - 1e-6) | (v > hi + 1e-6))[0]
        if len(bad):
            i = int(bad[0])
            events.append((i, rank, moves[owner[i]].line, "limit",
                           _t('Endschalter {0}: {1:.1f} außerhalb {2:g}…{3:g}').format(ax, J[i, axes[ax]], lo, hi)))

    rapid = np.array([mv.kind == "rapid" for mv in moves])[owner]
    active = rapid | bool(head_parts)
    if check_collision and np.any(active):
        Bk = np.round(J[:, 3:6], 6)
        B_vals, B_keys = np.unique(Bk, axis=0, return_inverse=True)
        B_keys = B_keys.reshape(-1)
        heads = [_part_boxes(m, hp, J, B_keys, B_vals) for hp in head_parts]
        cand = np.zeros(len(J), dtype=bool)
        for p in work_parts:
            wlo, whi = _part_boxes(m, p, J, B_keys, B_vals)
            for hlo, hhi in heads:
                cand |= _overlaps(hlo, hhi, wlo, whi, 0.5)
            if p.side == "stock":
                continue
            # Werkzeug: Hüllquader je (L, R) und B
            for (L, R) in set(zip(tl.tolist(), tr.tolist())):
                if L <= 0:
                    continue
                sel = (tl == L) & (tr == R)
                tp = tool_part(L, R)
                tlo, thi = _part_boxes(m, tp, J[sel], B_keys[sel], B_vals)
                c = np.zeros(len(J), dtype=bool)
                c[sel] = _overlaps(tlo, thi, wlo[sel], whi[sel], 0.5)
                cand |= c
            for k in range(1, len(hparts)):
                sel = th == k
                hlo_, hhi_ = _part_boxes(m, hparts[k], J[sel], B_keys[sel], B_vals)
                c = np.zeros(len(J), dtype=bool)
                c[sel] = _overlaps(hlo_, hhi_, wlo[sel], whi[sel], 0.5)
                cand |= c
        if stock_box is not None and heads:
            slo = stock_box[0] - np.column_stack([J[:, 0], J[:, 1], np.zeros(len(J))])
            shi = stock_box[1] - np.column_stack([J[:, 0], J[:, 1], np.zeros(len(J))])
            for hlo, hhi in heads:
                cand |= _overlaps(hlo, hhi, slo, shi, 0.5)
        cand &= active
        # Kandidaten in Bahnreihenfolge genau prüfen (wie die punktweise Prüfung), erster Treffer zählt
        for i in np.nonzero(cand)[0]:
            hit = _exact_collision(m, J[i], float(tl[i]), float(tr[i]), work_parts, head_parts, stock_box,
                                   hparts[int(th[i])])
            if hit:
                events.append((int(i), len(limits), moves[owner[i]].line, "collision", hit))
                break

    for i, _, line, kind, text in sorted(events, key=lambda e: (e[0], e[1])):
        add(line, kind, text, tuple(float(Q[i][k]) for k in (0, 1, 2, 4)))
    return out


def _local_samples(p: Part, n: int = 6) -> np.ndarray:
    """Prüfpunkte eines Bauteils im Glied-System: Gitter auf der Oberfläche (Netz: Ecken/Mitten)."""
    if p.shape == "mesh":
        return _mesh_points(p)
    key = ("s", p.shape, tuple(p.dims), tuple(p.origin), n)
    if key in _PTS_CACHE:
        return _PTS_CACHE[key]
    d = p.dims
    g = np.linspace(0.0, 1.0, n)
    if p.shape == "box":
        lo, hi = np.array(d[:3], float), np.array(d[3:], float)
        pts = []
        for ax in range(3):
            for side in (0.0, 1.0):
                u, v = [k for k in range(3) if k != ax]
                for a in g:
                    for b in g:
                        q = np.empty(3)
                        q[ax] = lo[ax] + (hi[ax] - lo[ax]) * side
                        q[u] = lo[u] + (hi[u] - lo[u]) * a
                        q[v] = lo[v] + (hi[v] - lo[v]) * b
                        pts.append(q)
        out = np.array(pts)
    else:
        ang = np.linspace(0, 2 * np.pi, 12, endpoint=False)
        if p.shape == "cyl_z":
            a1, r1, a2, r2 = d
        else:
            a1, r1, a2 = d
            r2 = r1
        pts = [(0.0, 0.0, a1), (0.0, 0.0, a2)]
        for t in g:
            r = r1 + (r2 - r1) * t
            for a in ang:
                pts.append((r * np.cos(a), r * np.sin(a), a1 + (a2 - a1) * t))
        out = np.array(pts)
        if p.shape == "cyl_y":
            out = out[:, [0, 2, 1]]
        elif p.shape == "cyl_x":
            out = out[:, [2, 0, 1]]
        out = out + np.asarray(p.origin, float)
    _PTS_CACHE[key] = out
    return out


def _inside_local(p: Part, q: np.ndarray, gap: float = 0.5) -> np.ndarray:
    """Liegen Punkte q (Glied-System des Bauteils) im Bauteil? (Netz: Hüllquader)"""
    d = p.dims
    if p.shape in ("box", "mesh"):
        if p.shape == "mesh":
            v = p.mesh(coarse=True).reshape(-1, 3)
            lo, hi = v.min(axis=0), v.max(axis=0)
        else:
            lo, hi = np.array(d[:3], float), np.array(d[3:], float)
        return np.all((q > lo + gap) & (q < hi - gap), axis=1)
    o = np.asarray(p.origin, float)
    r = q - o
    if p.shape == "cyl_z":
        a1, r1, a2, r2 = d
        t = np.clip((r[:, 2] - a1) / ((a2 - a1) or 1.0), 0, 1)
        rad = r1 + (r2 - r1) * t
        return (np.hypot(r[:, 0], r[:, 1]) < rad - gap) & (r[:, 2] > min(a1, a2) + gap) & (r[:, 2] < max(a1, a2) - gap)
    a1, rr, a2 = d
    ax, u, v = (1, 0, 2) if p.shape == "cyl_y" else (0, 1, 2)
    return (np.hypot(r[:, u], r[:, v]) < rr - gap) & (r[:, ax] > min(a1, a2) + gap) & (r[:, ax] < max(a1, a2) - gap)


def _parts_touch(m, a: Part, b: Part, j: dict) -> bool:
    """Genauer Test zweier Bauteile über Oberflächenpunkte (beide Richtungen)."""
    Ra, ta = link_transform(m, a.link, j)
    Rb, tb = link_transform(m, b.link, j)
    pa = _local_samples(a) @ Ra.T + ta
    if np.any(_inside_local(b, (pa - tb) @ Rb)):
        return True
    pb = _local_samples(b) @ Rb.T + tb
    return bool(np.any(_inside_local(a, (pb - ta) @ Ra)))


def _exact_collision(m, Jrow, tl, tr, work_parts, head_parts, stock_box, holder=None):
    j = {"X": Jrow[0], "Y": Jrow[1], "Z": Jrow[2], "A": Jrow[3], "B": Jrow[4], "C": Jrow[5]}
    if getattr(m, "rotates", False):   # gedrehte Bauteile: Hüllquader zu grob, Punkte prüfen
        tool = tool_part(tl, tr) if tl > 0 else None
        for p in work_parts:
            for hp in head_parts:
                if _parts_touch(m, hp, p, j):
                    return _t('Kollision: {0} mit {1}').format(hp.name, _t("Rohteil") if p.side == "stock" else p.name)
            if p.side == "stock":
                continue
            if holder is not None and _parts_touch(m, holder, p, j):
                return _t('Kollision: Halter mit {0}').format(p.name)
            if tool is not None and _parts_touch(m, tool, p, j):
                return _t('Kollision: Werkzeug mit {0}').format(p.name)
        return None
    heads = [aabb(part_corners(m, p, j)) for p in head_parts]
    tool_box = aabb(part_corners(m, tool_part(tl, tr), j)) if tl > 0 else None
    holder_box = aabb(part_corners(m, holder, j)) if holder is not None else None
    for p in work_parts:
        wb = aabb(part_corners(m, p, j))
        if p.side == "stock":
            if any(_overlap(hb, wb, gap=0.5) and _hits(m, hp, j, wb) for hp, hb in zip(head_parts, heads)):
                return _t('Kollision: {0} mit Rohteil').format(
                    next(hp.name for hp, hb in zip(head_parts, heads) if _overlap(hb, wb, gap=0.5)))
            continue
        if holder_box is not None and _overlap(holder_box, wb, gap=0.5):
            return _t('Kollision: Halter mit {0}').format(p.name)
        for hp, hb in zip(head_parts, heads):
            if _overlap(hb, wb, gap=0.5) and _hits(m, hp, j, wb):
                return _t('Kollision: {0} mit {1}').format(hp.name, p.name)
        if tool_box is not None and _overlap(tool_box, wb, gap=0.5):
            return _t('Kollision: Werkzeug mit {0}').format(p.name)
    if stock_box is not None:
        shift = np.array([-j["X"], -j["Y"], 0.0])
        rb = (stock_box[0] + shift, stock_box[1] + shift)
        for hp, hb in zip(head_parts, heads):
            if _overlap(hb, rb, gap=0.5) and _hits(m, hp, j, rb):
                return _t('Kollision: {0} mit Rohteil').format(hp.name)
    return None
