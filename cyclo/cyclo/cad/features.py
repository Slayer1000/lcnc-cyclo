"""Bearbeitungs-Features aus dem CAD-Modell erkennen (in Programmkoordinaten, Werkzeugachse Z).

* **Bohrung** – senkrechter Innenzylinder über den ganzen Umfang, offen nach oben.
  Tiefe bis zum tiefsten Punkt (Bohrspitze/Kegel mitgerechnet), Durchgang erkannt.
* **Tasche** – waagrechter Boden, dessen äußerer Rand nur Innenkanten hat (Wände gehen nach oben).
  Rechteck (251, auch gedreht, mit Eckenradius), Kreis (252), Nut (253), sonst freie Kontur (SL)
  mit Inseln.
* **Planfläche / Absatz** – nach oben zeigende Ebene: Höhe und Umriss für Planen (232).
* **Kontur** – Randzug einer waagrechten Fläche als Dialog-Kontur (L, CC/C) für SL-Zyklen bzw. 25.

Erkannt wird aus der Topologie des Netzes (Flächennummern je Dreieck) und den Flächendaten
(Ebene, Zylinder) aus ``model``.
"""

from __future__ import annotations

import hashlib
import math


def _c(v: float) -> float:
    """Anzeige ohne „-0.000“."""
    return round(float(v), 3) + 0.0
from dataclasses import dataclass, field

import numpy as np

from .model import CadModel, Face

TOL = 1e-3       # mm: gleiche Höhe, gleicher Durchmesser


# --------------------------------------------------------------------------- Konturen
@dataclass
class Contour:
    """Geschlossener Zug in XY: Startpunkt und Elemente ("L", Ende) bzw. ("C", Ende, Mitte, +1/-1)."""
    start: tuple
    elements: list
    z: float = 0.0
    outer: bool = True        # äußerer Rand der Fläche (sonst Insel/Loch)

    @property
    def area(self) -> float:
        pts = self.polyline()
        return 0.5 * sum(pts[i][0] * pts[i + 1][1] - pts[i + 1][0] * pts[i][1] for i in range(len(pts) - 1))

    def polyline(self, seg_deg=10.0) -> list[tuple]:
        pts = [self.start]
        for e in self.elements:
            if e[0] == "L":
                pts.append(e[1])
            else:
                _, end, c, dr = e
                p = pts[-1]
                a0 = math.atan2(p[1] - c[1], p[0] - c[0])
                a1 = math.atan2(end[1] - c[1], end[0] - c[0])
                sweep = a1 - a0
                if dr > 0 and sweep <= 1e-9:
                    sweep += 2 * math.pi
                if dr < 0 and sweep >= -1e-9:
                    sweep -= 2 * math.pi
                r = math.hypot(p[0] - c[0], p[1] - c[1])
                n = max(2, int(abs(math.degrees(sweep)) / seg_deg))
                for k in range(1, n + 1):
                    a = a0 + sweep * k / n
                    pts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
        return pts

    def reversed(self) -> "Contour":
        pts = [self.start] + [e[1] for e in self.elements]
        els = []
        for i in range(len(self.elements) - 1, -1, -1):
            e = self.elements[i]
            end = pts[i]
            els.append(("L", end) if e[0] == "L" else ("C", end, e[2], -e[3]))
        return Contour(pts[-1], els, self.z, self.outer)


def _loop_contour(m: CadModel, loop) -> Contour:
    """Randzug → Kontur: gleiche Nachbarfläche bildet ein Element; senkrechte Zylinder werden Bögen."""
    V = m.V
    n = len(loop)
    keys = []
    for e in loop:
        g = int(m.tri_face[e.opp]) if e.opp >= 0 else -1
        f = m.faces[g] if g >= 0 else None
        if f is not None and f.vertical_cyl:
            keys.append(("C", round(float(f.origin[0]), 4), round(float(f.origin[1]), 4), round(f.radius, 4)))
        else:
            keys.append(("L",))
    z = float(np.mean([V[e.a][2] for e in loop]))
    if all(k == keys[0] for k in keys) and keys[0][0] == "C":      # Vollkreis
        _, cx, cy, r = keys[0]
        ang = 0.0
        for e in loop:
            a0 = math.atan2(V[e.a][1] - cy, V[e.a][0] - cx)
            a1 = math.atan2(V[e.b][1] - cy, V[e.b][0] - cx)
            ang += (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        dr = 1 if ang > 0 else -1
        start = (cx + r, cy)
        return Contour(start, [("C", start, (cx, cy), dr)], z)
    # an einem Elementwechsel beginnen
    k0 = next((i for i in range(n) if keys[i] != keys[i - 1]), 0)
    loop = loop[k0:] + loop[:k0]
    keys = keys[k0:] + keys[:k0]
    start = (float(V[loop[0].a][0]), float(V[loop[0].a][1]))
    els = []
    i = 0
    while i < n:
        j = i
        while j + 1 < n and keys[j + 1] == keys[i]:
            j += 1
        run = loop[i:j + 1]
        if keys[i][0] == "C":
            _, cx, cy, r = keys[i]
            ang = 0.0
            for e in run:
                a0 = math.atan2(V[e.a][1] - cy, V[e.a][0] - cx)
                a1 = math.atan2(V[e.b][1] - cy, V[e.b][0] - cx)
                ang += (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
            end = (float(V[run[-1].b][0]), float(V[run[-1].b][1]))
            els.append(("C", end, (cx, cy), 1 if ang > 0 else -1))
        else:
            pts = [(float(V[run[0].a][0]), float(V[run[0].a][1]))] + [(float(V[e.b][0]), float(V[e.b][1])) for e in run]
            for q in _simplify(pts, 1e-3)[1:]:
                els.append(("L", q))
        i = j + 1
    return Contour(start, _merge_lines(start, els), z)


def _simplify(pts, tol):
    """Douglas-Peucker für die geraden Abschnitte (gerade Wände zerfallen im Netz in viele Kanten)."""
    if len(pts) < 3:
        return pts
    a, b = np.asarray(pts[0]), np.asarray(pts[-1])
    d = b - a
    ln = np.hypot(*d)
    P = np.asarray(pts)
    if ln < 1e-12:
        dist = np.hypot(*(P - a).T)
    else:
        dist = np.abs(d[0] * (P[:, 1] - a[1]) - d[1] * (P[:, 0] - a[0])) / ln
    k = int(np.argmax(dist))
    if dist[k] <= tol:
        return [pts[0], pts[-1]]
    return _simplify(pts[:k + 1], tol)[:-1] + _simplify(pts[k:], tol)


def _merge_lines(start, els):
    out = []
    for e in els:
        if e[0] == "L" and out and out[-1][0] == "L":
            p0 = _endpoint(out[:-1], start)
            a, b = np.subtract(out[-1][1], p0), np.subtract(e[1], out[-1][1])
            cross = a[0] * b[1] - a[1] * b[0]
            if abs(cross) <= 1e-6 * max(np.hypot(*a) * np.hypot(*b), 1e-12) and np.dot(a, b) > 0:
                out[-1] = ("L", e[1])
                continue
        if e[0] == "L" and math.dist(e[1], _endpoint(out, start)) < 1e-9:
            continue
        out.append(e)
    return out


def _endpoint(els, start):
    return els[-1][1] if els else start


def face_contours(m: CadModel, gid: int) -> list[Contour]:
    """Alle Randzüge einer (waagrechten) Fläche, größter zuerst (= äußerer Rand)."""
    cs = [_loop_contour(m, lp) for lp in m.loops(gid)]
    cs.sort(key=lambda c: -abs(c.area))
    for i, c in enumerate(cs):
        c.outer = i == 0
    return cs


# --------------------------------------------------------------------------- Features
@dataclass
class Feature:
    kind: str                         # hole | pocket | plane | contour
    faces: list = field(default_factory=list)
    name: str = ""

    def signature(self) -> str:
        return hashlib.sha1(self._sig().encode()).hexdigest()[:8]

    def _sig(self) -> str:
        return self.kind


@dataclass
class Hole(Feature):
    x: float = 0.0
    y: float = 0.0
    diameter: float = 0.0
    ztop: float = 0.0
    zlow: float = 0.0          # tiefster Punkt (mit Spitze)
    zcyl: float = 0.0          # Ende des zylindrischen Teils
    through: bool = False
    tip: bool = False
    from_top: bool = True

    @property
    def depth(self) -> float:
        return self.ztop - self.zlow

    def _sig(self):
        return f"hole {self.x:.3f} {self.y:.3f} {self.diameter:.3f} {self.ztop:.3f} {self.zlow:.3f}"

    def describe(self) -> str:
        what = "Durchgang" if self.through else ("Spitze" if self.tip else "flach")
        return f"Ø{self.diameter:g}  T{self.depth:.3g} ({what})  X{_c(self.x):+.3f} Y{_c(self.y):+.3f} Z{_c(self.ztop):+.3f}"


@dataclass
class Pocket(Feature):
    shape: str = "free"        # rect | circle | slot | free
    x: float = 0.0             # Mitte
    y: float = 0.0
    length: float = 0.0
    width: float = 0.0
    angle: float = 0.0
    radius: float = 0.0        # Eckenradius (rect) bzw. Kreisradius
    ztop: float = 0.0
    zfloor: float = 0.0
    outline: Contour | None = None
    islands: list = field(default_factory=list)
    floor: int = -1
    open_sides: bool = False   # Absatz/offene Tasche: Rand nicht rundum Wand

    @property
    def depth(self) -> float:
        return self.ztop - self.zfloor

    def _sig(self):
        return (f"pocket {self.shape} {self.x:.3f} {self.y:.3f} {self.length:.3f} {self.width:.3f} "
                f"{self.angle:.2f} {self.radius:.3f} {self.ztop:.3f} {self.zfloor:.3f} {len(self.islands)}")

    def describe(self) -> str:
        if self.shape == "rect":
            g = f"{self.length:g} × {self.width:g}" + (f" R{self.radius:g}" if self.radius else "")
            g += f" ∠{self.angle:g}°" if abs(self.angle) > 1e-6 else ""
        elif self.shape == "circle":
            g = f"Ø{2 * self.radius:g}"
        elif self.shape == "slot":
            g = f"{self.length:g} × {self.width:g}" + (f" ∠{self.angle:g}°" if abs(self.angle) > 1e-6 else "")
        else:
            g = "Kontur" + (f" + {len(self.islands)} Insel(n)" if self.islands else "")
        return f"{g}  T{self.depth:.3g}  X{_c(self.x):+.3f} Y{_c(self.y):+.3f} Z{_c(self.ztop):+.3f}"


@dataclass
class PlaneFace(Feature):
    z: float = 0.0
    xmin: float = 0.0
    ymin: float = 0.0
    xmax: float = 0.0
    ymax: float = 0.0
    step: bool = False          # Absatz: auf einer Seite Wand nach oben
    outline: Contour | None = None

    def _sig(self):
        return f"plane {self.z:.3f} {self.xmin:.3f} {self.ymin:.3f} {self.xmax:.3f} {self.ymax:.3f}"

    def describe(self) -> str:
        return (f"Z{_c(self.z):+.3f}  {self.xmax - self.xmin:.3g} × {self.ymax - self.ymin:.3g}"
                + ("  (Absatz)" if self.step else ""))


@dataclass
class ContourFeature(Feature):
    contours: list = field(default_factory=list)
    inside: bool = True          # Material außen (Tasche) – sonst Außenkontur (Zapfen/Insel)
    z: float = 0.0
    ztop: float = 0.0

    def _sig(self):
        c = self.contours[0] if self.contours else None
        return f"contour {self.z:.3f} {c.area if c else 0:.3f} {c.start if c else ''}"

    def describe(self) -> str:
        n = sum(len(c.elements) for c in self.contours)
        t = f"{'innen' if self.inside else 'außen'}  {n} Elemente  Z{_c(self.z):+.3f}"
        return t if self.inside else t + f"  T{_c(self.ztop - self.z):.3g}"


# --------------------------------------------------------------------------- Bohrungen
def holes(m: CadModel) -> list[Hole]:
    groups: dict[tuple, list[Face]] = {}
    for f in m.faces:
        if f.vertical_cyl and f.concave and len(f.tris):
            key = (round(float(f.origin[0]), 3), round(float(f.origin[1]), 3), round(f.radius, 4))
            groups.setdefault(key, []).append(f)
    out = []
    for (cx, cy, r), fs in groups.items():
        # gleiche Achse, aber getrennte Höhen (z. B. Stufenbohrung mit gleichem Ø) zusammenhängend trennen
        fs.sort(key=lambda f: -f.zmax)
        chains, cur = [], [fs[0]]
        for f in fs[1:]:
            if f.zmax >= min(g.zmin for g in cur) - 1e-3:
                cur.append(f)
            else:
                chains.append(cur)
                cur = [f]
        chains.append(cur)
        for ch in chains:
            h = _hole(m, ch, cx, cy, r)
            if h is not None:
                out.append(h)
    out.sort(key=lambda h: (-h.diameter, h.y, h.x))
    return out


def _coverage(m: CadModel, fs, cx, cy) -> float:
    tris = np.concatenate([f.tris for f in fs])
    P = m.V[np.unique(m.T[tris])]
    a = np.unique(np.round(np.sort(np.arctan2(P[:, 1] - cy, P[:, 0] - cx)), 9))
    if len(a) < 3:
        return 0.0
    gaps = np.degrees(np.diff(np.concatenate([a, [a[0] + 2 * math.pi]])))
    big = float(gaps.max())
    # Vollzylinder: größte Lücke nur ein Netzabschnitt (gröber vernetzt bis etwa 30°)
    if big <= max(3.0 * float(np.median(gaps)), 1e-9) + 1e-6 or big < 45.0:
        return 360.0
    return 360.0 - big


def _hole(m: CadModel, fs, cx, cy, r) -> Hole | None:
    if _coverage(m, fs, cx, cy) < 350.0:
        return None                       # Innenecke einer Tasche, keine Bohrung
    gids = {f.gid for f in fs}
    ztop = max(f.zmax for f in fs)
    zcyl = min(f.zmin for f in fs)
    nb = set()
    for f in fs:
        nb |= m.neighbors(f.gid)
    nb -= gids
    tol = max(1e-3, 1e-5 * m.size)
    top_open = False
    through, tip, zlow, from_top = False, False, zcyl, True
    for g in nb:
        f = m.faces[g]
        if abs(f.zmin - ztop) < tol or f.zmin >= ztop - tol:          # oben
            if f.kind == "plane" and f.normal[2] < -0.999:
                from_top = False                                    # Deckel: von unten gebohrt
            else:
                top_open = True
        elif f.zmax <= zcyl + tol:                                    # unten
            if f.kind == "plane" and f.normal[2] < -0.999:
                through = True
            elif f.kind == "plane" and f.normal[2] > 0.999:
                pass                                                 # flacher Grund
            elif f.kind == "cyl" and f.vertical_cyl and f.concave and f.radius < r:
                pass                                                 # kleinere Stufe darunter
            else:
                pts = m.V[np.unique(m.T[f.tris])]
                inside = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) <= r + tol
                if inside.any():
                    zlow = min(zlow, float(pts[inside, 2].min()))
                    tip = zlow < zcyl - tol
    return Hole("hole", sorted(gids), "", float(cx), float(cy), 2.0 * r, ztop, zlow, zcyl, through, tip,
                from_top and (top_open or not nb))


def same_diameter(all_holes, h: Hole, tol=5e-3) -> list[Hole]:
    return [o for o in all_holes if abs(o.diameter - h.diameter) <= tol and o.from_top]


def hole_for_face(m: CadModel, gid: int, all_holes=None) -> Hole | None:
    for h in all_holes if all_holes is not None else holes(m):
        if gid in h.faces:
            return h
    return None


# --------------------------------------------------------------------------- Taschen
def _outer_loop(m: CadModel, gid: int):
    lps = m.loops(gid)
    if not lps:
        return None, []

    def area(lp):
        P = m.V[[e.a for e in lp]]
        return 0.5 * float(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]))

    lps.sort(key=lambda lp: -abs(area(lp)))
    return lps[0], lps[1:]


def pocket_for_floor(m: CadModel, gid: int) -> Pocket | None:
    f = m.faces[gid]
    if not f.up:
        return None
    outer, inner = _outer_loop(m, gid)
    if outer is None:
        return None
    conc = [m.edge_concave(e) for e in outer]
    known = [c for c in conc if c is not None]
    if not known or sum(known) < 0.95 * len(known):
        return None
    walls = {int(m.tri_face[e.opp]) for e in outer if e.opp >= 0} - {gid}
    wf = [m.faces[g] for g in walls]
    ztop = max(w.zmax for w in wf) if wf else f.zmax
    outline = _loop_contour(m, outer)
    outline.outer = True
    islands = []
    for lp in inner:
        c = _loop_contour(m, lp)
        c.outer = False
        islands.append(c)
    p = Pocket("pocket", [gid] + sorted(walls), "", floor=gid, ztop=float(ztop), zfloor=float(f.zmax),
               outline=outline, islands=islands)
    _classify_pocket(m, p, wf, outer)
    return p


def _classify_pocket(m: CadModel, p: Pocket, walls, loop):
    P = m.V[[e.a for e in loop]][:, :2]
    planes = [w for w in walls if w.kind == "plane" and abs(w.normal[2]) < 1e-3]
    cyls = [w for w in walls if w.vertical_cyl and w.concave]
    other = [w for w in walls if w not in planes and w not in cyls]
    cx, cy = (P.min(axis=0) + P.max(axis=0)) / 2
    p.x, p.y = float(cx), float(cy)
    if other or p.islands:
        p.length, p.width = (P.max(axis=0) - P.min(axis=0)).tolist()
        return
    ckeys = {(round(float(c.origin[0]), 3), round(float(c.origin[1]), 3), round(c.radius, 4)) for c in cyls}
    if not planes and len(ckeys) == 1:
        (ox, oy, r), = ckeys
        p.shape, p.x, p.y, p.radius = "circle", ox, oy, r
        p.length = p.width = 2 * r
        return
    # Ebenen nach Richtung und Lage gruppieren (geteilte Wände derselben Ebene zählen einmal)
    dirs, walls_ = [], []
    for w in planes:
        a = math.degrees(math.atan2(w.normal[1], w.normal[0]))
        off = float(np.dot(w.normal[:2], m.V[m.T[w.tris[0]][0]][:2]))
        if not any(abs((a - d + 180) % 360 - 180) < 0.01 and abs(off - o) < 1e-3 for d, o in walls_):
            walls_.append((a, off))
        if not any(abs((a - d + 180) % 360 - 180) < 0.01 for d in dirs):
            dirs.append(a)
    if len(walls_) != len(dirs):          # zwei parallele Wände gleicher Richtung: keine Grundform
        dirs = []
    radii = {k[2] for k in ckeys}
    if len(dirs) == 4 and len(radii) <= 1 and len(ckeys) in (0, 4):
        d = sorted(dirs)
        perp = all(abs(((d[(i + 1) % 4] - d[i]) % 360) - 90) < 0.01 for i in range(4))
        if perp:
            ang = _axis_angle(d[0] + 90)
            p.shape = "rect"
            p.radius = next(iter(radii)) if radii else 0.0
            _box(p, P, ang)
            return
    if len(dirs) == 2 and len(ckeys) == 2 and len(radii) == 1:
        d = sorted(dirs)
        if abs(((d[1] - d[0]) % 360) - 180) < 0.01:
            (x1, y1, r), (x2, y2, _) = sorted(ckeys)
            ang = _axis_angle(math.degrees(math.atan2(y2 - y1, x2 - x1)))
            p.shape, p.radius = "slot", r
            _box(p, P, ang)
            if abs(p.width - 2 * r) < 1e-3:
                return
            p.shape = "free"
    p.length, p.width = (P.max(axis=0) - P.min(axis=0)).tolist()
    p.x, p.y = float(cx), float(cy)
    p.angle = 0.0


def _axis_angle(a: float) -> float:
    """Richtung einer Achse auf (-90, 90] bringen (Länge möglichst in X)."""
    a = (a + 180.0) % 180.0
    if a > 90.0:
        a -= 180.0
    if a <= -90.0:
        a += 180.0
    a = round(a, 6)
    return 0.0 if abs(a) < 1e-9 else a


def _box(p: Pocket, P, ang):
    a = math.radians(ang)
    u = np.array([math.cos(a), math.sin(a)])
    v = np.array([-math.sin(a), math.cos(a)])
    su, sv = P @ u, P @ v
    p.length = float(su.max() - su.min())
    p.width = float(sv.max() - sv.min())
    mu, mv = (su.max() + su.min()) / 2, (sv.max() + sv.min()) / 2
    c = mu * u + mv * v
    p.x, p.y, p.angle = float(c[0]), float(c[1]), ang


def pocket_for_face(m: CadModel, gid: int) -> Pocket | None:
    """Boden anklicken oder eine Wand: Wand → angrenzender Boden darunter."""
    f = m.faces[gid]
    if f.up:
        return pocket_for_floor(m, gid)
    if f.vertical:
        floors = [m.faces[g] for g in m.neighbors(gid) if m.faces[g].up and m.faces[g].zmax <= f.zmin + 1e-3]
        for fl in sorted(floors, key=lambda x: -x.zmax):
            p = pocket_for_floor(m, fl.gid)
            if p is not None:
                return p
    return None


def pockets(m: CadModel) -> list[Pocket]:
    out = [p for f in m.faces if f.up for p in [pocket_for_floor(m, f.gid)] if p is not None]
    out.sort(key=lambda p: (p.y, p.x))
    return out


# --------------------------------------------------------------------------- Planflächen
def plane_for_face(m: CadModel, gid: int) -> PlaneFace | None:
    f = m.faces[gid]
    if not f.up:
        return None
    outer, _ = _outer_loop(m, gid)
    if outer is None:
        return None
    P = m.V[[e.a for e in outer]]
    conc = [m.edge_concave(e) for e in outer]
    step = any(c for c in conc if c)
    oc = _loop_contour(m, outer)
    return PlaneFace("plane", [gid], "", float(f.zmax), float(P[:, 0].min()), float(P[:, 1].min()),
                     float(P[:, 0].max()), float(P[:, 1].max()), step, oc)


def planes(m: CadModel) -> list[PlaneFace]:
    out = []
    for f in m.faces:
        if f.up:
            if pocket_for_floor(m, f.gid) is not None:
                continue
            pf = plane_for_face(m, f.gid)
            if pf is not None:
                out.append(pf)
    out.sort(key=lambda p: -p.z)
    return out


# --------------------------------------------------------------------------- Konturen
def contour_for_face(m: CadModel, gid: int) -> ContourFeature | None:
    """Waagrechte Fläche: ihre Randzüge. Senkrechte Wand: Rand der angrenzenden waagrechten Fläche.
    Außenwand des Teils: die Außenkontur (über die ganze Höhe)."""
    f = m.faces[gid]
    if f.vertical:
        oc = outer_contour(m)
        if oc is not None and gid in oc.faces:
            return oc
    target = None
    if f.horizontal:
        target = f
    elif f.vertical:
        hs = [m.faces[g] for g in m.neighbors(gid) if m.faces[g].horizontal]
        below = [h for h in hs if h.up and h.zmax <= f.zmin + 1e-3]     # Boden (Tasche) bzw. Absatz
        above = [h for h in hs if h.up and h.zmax >= f.zmax - 1e-3]     # Oberseite eines Zapfens
        target = (sorted(below, key=lambda h: -h.zmax) or sorted(above, key=lambda h: h.zmax)
                  or hs or [None])[0]
    if target is None:
        return None
    cs = face_contours(m, target.gid)
    if not cs:
        return None
    outer, inner = _outer_loop(m, target.gid)
    conc = [m.edge_concave(e) for e in outer]
    inside = sum(1 for c in conc if c) >= sum(1 for c in conc if c is False)
    if target.normal[2] < 0:            # Unterseite: Züge von oben gesehen umdrehen
        cs = [c.reversed() for c in cs]
    walls = {int(m.tri_face[e.opp]) for e in outer if e.opp >= 0}
    ztop = max([m.faces[g].zmax for g in walls] + [target.zmax])
    if not inside:
        ztop = target.zmax
    return ContourFeature("contour", [target.gid], "", cs, inside, float(target.zmax), float(ztop))


def outer_contour(m: CadModel) -> ContourFeature | None:
    """Außenkontur des Teils: äußerer Randzug der Unterseite (von oben gesehen), Tiefe von der
    Oberkante bis zur Unterseite. Die Flächen sind die Außenwände (zum Markieren/Anklicken)."""
    if not len(m.faces):
        return None
    zb = float(m.lo[2])
    cands = [f for f in m.faces if f.horizontal and f.normal[2] < 0 and abs(f.zmin - zb) < 1e-3 and len(f.tris)]
    if not cands:
        return None
    bottom = max(cands, key=lambda f: f.area)
    cs = face_contours(m, bottom.gid)
    outer, _inner = _outer_loop(m, bottom.gid)
    if not cs or outer is None:
        return None
    walls = sorted({int(m.tri_face[e.opp]) for e in outer if e.opp >= 0})
    c = max((c.reversed() for c in cs), key=lambda c: abs(c.area))
    return ContourFeature("contour", walls or [bottom.gid], "Außenkontur", [c], False, zb, float(m.hi[2]))


def recognize(m: CadModel) -> dict:
    """Alles Erkannte für die Liste: flache große „Bohrungen“ zählen als Kreistasche, kleine
    Kreistaschen als Bohrung (anklicken lässt sich beides über die Auswahl)."""
    hs = [h for h in holes(m) if h.tip or h.through or h.diameter < POCKET_MIN_D]
    ps = [p for p in pockets(m) if not (p.shape == "circle" and 2 * p.radius < POCKET_MIN_D
                                        and any(set(h.faces) & set(p.faces) for h in hs))]
    oc = outer_contour(m)
    return {"holes": hs, "pockets": ps, "planes": planes(m), "outer": [oc] if oc is not None else []}


def feature_for_face(m: CadModel, gid: int, kind: str, all_holes=None):
    if kind == "hole":
        return hole_for_face(m, gid, all_holes)
    if kind == "pocket":
        return pocket_for_face(m, gid)
    if kind == "plane":
        return plane_for_face(m, gid)
    if kind == "contour":
        return contour_for_face(m, gid)
    return None


POCKET_MIN_D = 16.0   # flache „Bohrung“ ab diesem Ø gilt beim Anklicken als Kreistasche


def auto_kind(m: CadModel, gid: int, all_holes=None) -> str | None:
    """Was ist beim Anklicken dieser Fläche gemeint? Bohrung > Tasche > Planfläche > Kontur."""
    h = hole_for_face(m, gid, all_holes)
    if h is not None and (h.tip or h.through or h.diameter < POCKET_MIN_D or pocket_for_face(m, gid) is None):
        return "hole"
    if pocket_for_face(m, gid) is not None:
        return "pocket"
    if plane_for_face(m, gid) is not None:
        return "plane"
    if contour_for_face(m, gid) is not None:
        return "contour"
    return None
