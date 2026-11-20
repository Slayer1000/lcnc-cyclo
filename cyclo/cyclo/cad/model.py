"""CAD-Modell: Netz je Körper mit B-rep-Flächen, Lage zum Programm-Nullpunkt, Flächenanalyse.

Koordinaten: Das Modell kommt in seinen eigenen Koordinaten (``bodies``). ``Placement`` legt
fest, wie es auf dem Tisch liegt – welche Modellachse zur Werkzeugachse (+Z) zeigt, Drehung um Z,
welcher Punkt des Modells am Programm-Nullpunkt liegt und eine zusätzliche Verschiebung. Alle
Auswertungen (``faces``, Features, Dialog-Sätze) rechnen danach in **Programmkoordinaten**.

Flächen: exakte Daten aus SolidCraft (``model.faces``: Ebenen-Normale, Zylinder mit Achse und
Radius) haben Vorrang; fehlen sie, werden Ebenen und Zylinder aus dem Netz eingepasst.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass

import numpy as np

from .threemf import MeshBody

UP_CHOICES = ("+Z", "-Z", "+Y", "-Y", "+X", "-X")
REF_CHOICES = ("origin", "top_min", "top_center", "bottom_min")   # ältere Namen, weiter lesbar
_LEGACY_REF = {"top_min": "box_llh", "top_center": "box_cch", "bottom_min": "box_lll"}
ORIENT_CHOICES = ("model", "zx", "zy", "xy")   # Modellausrichtung | Z+X | Z+Y | X+Y angeklickt
_BOX_RE = r"box_[lch]{3}"


def _rx(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=float)


def _ry(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=float)


def _rz(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=float)


_UP = {"+Z": np.eye(3), "-Z": _rx(180), "+Y": _rx(90), "-Y": _rx(-90), "+X": _ry(-90), "-X": _ry(90)}


@dataclass
class Placement:
    """Lage des Modells zum Programm-Nullpunkt (Werkstück-Koordinatensystem).

    Ausrichtung: ``orient == "model"`` – Modellachse ``up`` zeigt nach +Z, danach ``rot`` um Z;
    sonst aus zwei angeklickten Richtungen (in Modellkoordinaten) ``zdir``/``xdir``/``ydir``,
    jeweils mit ``zinv``/``xinv``/``yinv`` umkehrbar.
    Ursprung: ``ref`` = ``origin`` (Modell-Nullpunkt), ``box_XYZ`` (Punkt auf dem Modellrahmen,
    je Achse l/c/h = min/Mitte/max) oder ``point`` (``point`` in Modellkoordinaten);
    dieser Punkt liegt bei ``offset`` in Programmkoordinaten."""
    up: str = "+Z"
    rot: float = 0.0
    ref: str = "box_llh"
    offset: tuple = (0.0, 0.0, 0.0)
    orient: str = "model"
    zdir: tuple | None = None
    xdir: tuple | None = None
    ydir: tuple | None = None
    zinv: bool = False
    xinv: bool = False
    yinv: bool = False
    point: tuple | None = None
    stock_ref: str = ""            # nur Anzeige: Ursprung wurde auf den Rohteilrahmen gelegt (z. B. "llh")

    def __post_init__(self):
        self.ref = _LEGACY_REF.get(self.ref, self.ref)

    def rotation(self) -> np.ndarray:
        if self.orient == "model":
            return _rz(self.rot) @ _UP.get(self.up, np.eye(3))
        R = axes_rotation(self.orient, self._v(self.zdir, self.zinv), self._v(self.xdir, self.xinv),
                          self._v(self.ydir, self.yinv))
        return _rz(self.rot) @ R if R is not None else _rz(self.rot) @ _UP.get(self.up, np.eye(3))

    @staticmethod
    def _v(v, inv):
        if v is None:
            return None
        a = np.asarray(v, dtype=float)
        return -a if inv else a

    def to_text(self) -> str:
        ox, oy, oz = self.offset
        t = f"OBEN{self.up} ROT{self.rot:+g} BEZUG {self.ref.upper()} X{ox:+g} Y{oy:+g} Z{oz:+g}"
        if self.orient != "model":
            t += f" WKS {self.orient.upper()}"
            for name, v, inv in (("ZA", self.zdir, self.zinv), ("XA", self.xdir, self.xinv),
                                 ("YA", self.ydir, self.yinv)):
                if v is not None:
                    t += f" {name}({_vec_txt(v)})" + ("INV" if inv else "")
        if self.ref == "point" and self.point is not None:
            t += f" PUNKT({_vec_txt(self.point)})"
        if self.stock_ref:
            t += f" ROHTEILPKT {self.stock_ref.upper()}"
        return t

    @classmethod
    def from_text(cls, text: str) -> "Placement":
        import re

        p = cls()
        m = re.search(r"OBEN([+-][XYZ])", text, re.I)
        if m:
            p.up = m.group(1).upper()
        m = re.search(r"ROT([+-]?\d+(?:\.\d*)?)", text, re.I)
        if m:
            p.rot = float(m.group(1))
        m = re.search(r"BEZUG\s+(\w+)", text, re.I)
        if m:
            r = m.group(1).lower()
            r = _LEGACY_REF.get(r, r)
            if r in ("origin", "point") or re.fullmatch(_BOX_RE, r):
                p.ref = r
        off = []
        for a in "XYZ":
            m = re.search(rf"\b{a}([+-]\d+(?:\.\d*)?)", text, re.I)
            off.append(float(m.group(1)) if m else 0.0)
        p.offset = tuple(off)
        m = re.search(r"\bWKS\s+(ZX|ZY|XY)\b", text, re.I)
        if m:
            p.orient = m.group(1).lower()
        num = r"[+-]?\d+(?:\.\d*)?(?:e[+-]?\d+)?"
        vec = rf"\(\s*({num})\s*,\s*({num})\s*,\s*({num})\s*\)"
        for name, attr in (("ZA", "z"), ("XA", "x"), ("YA", "y")):
            m = re.search(rf"\b{name}{vec}(INV)?", text, re.I)
            if m:
                setattr(p, attr + "dir", tuple(float(m.group(i)) for i in (1, 2, 3)))
                setattr(p, attr + "inv", bool(m.group(4)))
        m = re.search(rf"\bPUNKT{vec}", text, re.I)
        if m:
            p.point = tuple(float(m.group(i)) for i in (1, 2, 3))
        m = re.search(r"\bROHTEILPKT\s+([LCH]{3})\b", text, re.I)
        if m:
            p.stock_ref = m.group(1).lower()
        return p


def _vec_txt(v) -> str:
    return ",".join(f"{float(c):.6g}" for c in v)


def _unit(v):
    if v is None:
        return None
    v = np.asarray(v, dtype=float)
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-12 else None


def _perp(z):
    """Irgendeine Richtung senkrecht zu z (für fehlende oder parallele zweite Achse)."""
    a = np.array((1.0, 0, 0)) if abs(z[0]) < 0.9 else np.array((0, 1.0, 0))
    return _unit(a - np.dot(a, z) * z)


def axes_rotation(orient: str, z=None, x=None, y=None):
    """Drehmatrix Modell → Programm aus angeklickten Richtungen (Zeilen = Programmachsen X, Y, Z)
    oder None, wenn die Hauptachse fehlt."""
    z, x, y = _unit(z), _unit(x), _unit(y)
    if orient == "xy":
        if x is None:
            return None
        if y is None or abs(np.dot(x, y)) > 0.999:
            y = _perp(x)
        y = _unit(y - np.dot(y, x) * x)
        z = np.cross(x, y)
    else:
        if z is None:
            return None
        if orient == "zy":
            if y is None or abs(np.dot(y, z)) > 0.999:
                y = _perp(z)
            y = _unit(y - np.dot(y, z) * z)
            x = np.cross(y, z)
        else:
            if x is None or abs(np.dot(x, z)) > 0.999:
                x = _perp(z)
            x = _unit(x - np.dot(x, z) * z)
        y = np.cross(z, x)
    return np.vstack([x, y, z])


def box_point(mn, mx, code: str) -> np.ndarray:
    """Punkt auf einem Quader: code je Achse l/c/h (min/Mitte/max), z. B. "llh" = links vorne oben."""
    return np.array([{"l": a, "c": (a + b) / 2, "h": b}[c] for a, b, c in zip(mn, mx, code)], dtype=float)


@dataclass
class Face:
    gid: int                      # fortlaufende Nummer über alle Körper
    body: int                     # Index des Körpers
    index: int                    # B-rep-Fläche im Körper (wie SolidCraft)
    tris: np.ndarray              # globale Dreiecksnummern
    kind: str = "other"           # plane | cyl | other
    normal: np.ndarray | None = None   # Ebene: Normale (nach außen)
    origin: np.ndarray | None = None   # Zylinder: Punkt auf der Achse
    axis: np.ndarray | None = None     # Zylinder: Achsrichtung (Einheitsvektor)
    radius: float = 0.0
    concave: bool = False         # Zylinder: Material außen (Bohrung, Innenecke)
    area: float = 0.0
    zmin: float = 0.0
    zmax: float = 0.0
    name: str = ""

    @property
    def horizontal(self) -> bool:
        return self.kind == "plane" and abs(self.normal[2]) > 0.999

    @property
    def up(self) -> bool:
        return self.kind == "plane" and self.normal[2] > 0.999

    @property
    def vertical_cyl(self) -> bool:
        return self.kind == "cyl" and abs(self.axis[2]) > 0.999

    @property
    def vertical(self) -> bool:
        if self.kind == "plane":
            return abs(self.normal[2]) < 1e-3
        return self.vertical_cyl


@dataclass
class HalfEdge:
    a: int
    b: int
    tri: int
    opp: int            # Dreieck auf der anderen Seite (-1 = offener Rand)


class CadModel:
    """Alle Körper eines Modells als ein gemeinsames Netz (globale Punkt- und Dreiecksnummern)."""

    def __init__(self, bodies: list[MeshBody], exact: dict | None = None, source: str = ""):
        self.bodies = bodies
        self.exact = exact or {}
        self.source = source
        self.digest = ""
        V, T, FB, FI, voff = [], [], [], [], 0
        self.face_base = []
        base = 0
        for bi, b in enumerate(bodies):
            V.append(b.vertices)
            T.append(b.triangles + voff)
            FB.append(np.full(len(b.triangles), bi))
            FI.append(b.face_of + base)
            self.face_base.append(base)
            base += max(b.face_count, int(b.face_of.max()) + 1 if len(b.face_of) else 0)
            voff += len(b.vertices)
        self.V0 = np.vstack(V) if V else np.zeros((0, 3))
        self.T = np.vstack(T).astype(np.int64) if T else np.zeros((0, 3), dtype=np.int64)
        self.tri_body = np.concatenate(FB) if FB else np.zeros(0, dtype=np.int64)
        self.tri_face = np.concatenate(FI).astype(np.int64) if FI else np.zeros(0, dtype=np.int64)
        self.face_count = base
        self._adjacency()
        self.placement = Placement()
        self.set_placement(self.placement)

    # ------------------------------------------------------------------ Laden
    @classmethod
    def from_files(cls, mesh_path: str, faces_path: str | None = None, source: str = "") -> "CadModel":
        from . import threemf

        bodies = threemf.read(mesh_path)
        exact = {}
        if faces_path:
            with open(faces_path, encoding="utf-8") as f:
                exact = json.load(f).get("faces", {})
        return cls(bodies, exact, source or mesh_path)

    # ------------------------------------------------------------------ Topologie
    def _adjacency(self):
        """Gegenüberliegendes Dreieck je Halbkante (verschweißtes Netz)."""
        T = self.T
        n = max(int(self.V0.shape[0]), 1)
        a = T.reshape(-1)
        b = T[:, [1, 2, 0]].reshape(-1)
        key = a * n + b
        rkey = b * n + a
        order = np.argsort(key, kind="stable")
        sk = key[order]
        pos = np.searchsorted(sk, rkey)
        pos = np.clip(pos, 0, max(len(sk) - 1, 0))
        found = sk[pos] == rkey if len(sk) else np.zeros(0, dtype=bool)
        opp = np.where(found, order[pos] // 3, -1) if len(sk) else np.zeros(0, dtype=np.int64)
        self.he_a, self.he_b = a, b
        self.he_opp = opp.astype(np.int64)        # Index = 3*Dreieck + Kante

    def boundary(self, gid: int) -> list[HalfEdge]:
        """Randkanten einer Fläche (gegenüber liegt eine andere Fläche oder nichts)."""
        tris = self.faces[gid].tris
        out = []
        for t in tris.tolist():
            for k in range(3):
                h = 3 * t + k
                o = int(self.he_opp[h])
                if o < 0 or self.tri_face[o] != gid:
                    out.append(HalfEdge(int(self.he_a[h]), int(self.he_b[h]), t, o))
        return out

    def loops(self, gid: int) -> list[list[HalfEdge]]:
        """Randkanten einer Fläche als geschlossene Züge (in Umlaufrichtung der Fläche)."""
        edges = self.boundary(gid)
        start = {}
        for e in edges:
            start.setdefault(e.a, []).append(e)
        used = set()
        loops = []
        for e0 in edges:
            if id(e0) in used:
                continue
            loop, e = [], e0
            while e is not None and id(e) not in used:
                used.add(id(e))
                loop.append(e)
                nxt = [x for x in start.get(e.b, []) if id(x) not in used]
                e = nxt[0] if nxt else None
            if len(loop) >= 3:
                loops.append(loop)
        return loops

    def neighbors(self, gid: int) -> set[int]:
        return {int(self.tri_face[e.opp]) for e in self.boundary(gid) if e.opp >= 0}

    def edge_concave(self, e: HalfEdge, eps: float = 1e-6) -> bool | None:
        """Innenkante? Liegt das Nachbardreieck vor der eigenen Fläche, knickt die Oberfläche nach innen."""
        if e.opp < 0:
            return None
        u = self.T[e.opp]
        w = [v for v in u.tolist() if v not in (e.a, e.b)]
        if not w:
            return None
        d = float(np.dot(self.tri_n[e.tri], self.V[w[0]] - self.V[e.a]))
        scale = max(self.size * 1e-7, eps)
        if abs(d) <= scale:
            return None
        return d > 0

    # ------------------------------------------------------------------ Lage
    def model_bounds(self):
        return self.V0.min(axis=0), self.V0.max(axis=0)

    def set_placement(self, pl: Placement):
        self.placement = pl
        R = pl.rotation()
        Vr = self.V0 @ R.T
        mn, mx = Vr.min(axis=0), Vr.max(axis=0)
        if pl.ref == "origin":
            ref = np.zeros(3)
        elif pl.ref == "point" and pl.point is not None:
            ref = R @ np.asarray(pl.point, dtype=float)
        elif pl.ref.startswith("box_") and len(pl.ref) == 7:
            ref = box_point(mn, mx, pl.ref[4:])
        else:
            ref = box_point(mn, mx, "llh")
        t = np.asarray(pl.offset, dtype=float) - ref
        self.R, self.t = R, t
        self.V = Vr + t
        self.lo, self.hi = self.V.min(axis=0), self.V.max(axis=0)
        self.size = float(np.linalg.norm(self.hi - self.lo)) or 1.0
        P = self.V[self.T]
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        area2 = np.linalg.norm(n, axis=1)
        self.tri_area = area2 / 2
        self.tri_n = n / np.where(area2 == 0, 1, area2)[:, None]
        self.tri_c = P.mean(axis=1)
        self._analyse()

    def to_program(self, p):
        return np.asarray(p, dtype=float) @ self.R.T + self.t

    def to_model(self, p):
        """Programmkoordinaten → Modellkoordinaten."""
        return (np.asarray(p, dtype=float) - self.t) @ self.R

    def dir_to_model(self, v):
        return np.asarray(v, dtype=float) @ self.R

    # ------------------------------------------------------------------ Flächen
    def _analyse(self):
        order = np.argsort(self.tri_face, kind="stable")
        sf = self.tri_face[order]
        cuts = np.flatnonzero(np.diff(sf)) + 1
        groups = np.split(order, cuts) if len(order) else []
        self.faces: list[Face] = []
        by_gid = {int(self.tri_face[g[0]]): g for g in groups if len(g)}
        for gid in range(self.face_count):
            tris = by_gid.get(gid, np.zeros(0, dtype=np.int64))
            bi = int(self.tri_body[tris[0]]) if len(tris) else self._body_of_gid(gid)
            f = Face(gid, bi, gid - self.face_base[bi], tris)
            if len(tris):
                pts = self.V[self.T[tris]].reshape(-1, 3)
                f.zmin, f.zmax = float(pts[:, 2].min()), float(pts[:, 2].max())
                f.area = float(self.tri_area[tris].sum())
                self._classify(f)
            self.faces.append(f)

    def _body_of_gid(self, gid):
        bi = 0
        for i, b in enumerate(self.face_base):
            if gid >= b:
                bi = i
        return bi

    def _exact(self, f: Face):
        name = self.bodies[f.body].name
        lst = self.exact.get(name)
        if not lst or f.index >= len(lst):
            return None
        d = lst[f.index]
        return d if isinstance(d, dict) and d.get("index", f.index) == f.index else None

    def _classify(self, f: Face):
        d = self._exact(f)
        tris = f.tris
        N = self.tri_n[tris]
        w = self.tri_area[tris]
        if d is not None:
            f.name = str(d.get("name") or "")
            if d.get("cylinder"):
                c = d["cylinder"]
                f.kind = "cyl"
                f.origin = self.to_program(c["origin"])
                ax = np.asarray(c["axis"], dtype=float) @ self.R.T
                f.axis = ax / (np.linalg.norm(ax) or 1.0)
                f.radius = float(c["radius"])
            elif d.get("plane_normal") is not None:
                nrm = np.asarray(d["plane_normal"], dtype=float) @ self.R.T
                nrm = nrm / (np.linalg.norm(nrm) or 1.0)
                if float(np.dot((N * w[:, None]).sum(axis=0), nrm)) < 0:   # nach außen wie das Netz
                    nrm = -nrm
                f.kind, f.normal = "plane", nrm
        if f.kind == "other":
            _fit(f, N, w, self.V, self.T[tris])
        if f.kind == "cyl":
            if f.axis[2] < 0 or (abs(f.axis[2]) < 1e-9 and (f.axis[0] < 0 or (f.axis[0] == 0 and f.axis[1] < 0))):
                f.axis = -f.axis
            r = self.tri_c[tris] - f.origin
            r = r - np.outer(r @ f.axis, f.axis)
            f.concave = float(((N * r).sum(axis=1) * w).sum()) < 0
        if f.kind == "plane" and abs(f.normal[2]) > 0.999:
            f.normal = np.array([0.0, 0.0, 1.0 if f.normal[2] > 0 else -1.0])

    def face_at(self, tri: int) -> Face:
        return self.faces[int(self.tri_face[tri])]

    def info(self) -> str:
        sz = self.hi - self.lo
        return f"{len(self.bodies)} Körper · {self.face_count} Flächen · {sz[0]:.1f} × {sz[1]:.1f} × {sz[2]:.1f} mm"


def _fit(f: Face, N, w, V, tris):
    """Ebene oder Zylinder aus dem Netz einpassen (wenn SolidCraft keine exakten Daten liefert)."""
    if len(N) == 0:
        return
    m = (N * w[:, None]).sum(axis=0)
    ln = np.linalg.norm(m)
    if ln > 0 and np.all(N @ (m / ln) > 0.9999):
        f.kind, f.normal = "plane", m / ln
        return
    M = (N * w[:, None]).T @ N
    vals, vecs = np.linalg.eigh(M)
    ax = vecs[:, 0]
    if np.max(np.abs(N @ ax)) > 0.02:
        return
    pts = V[np.unique(tris)]
    u = np.cross(ax, [1, 0, 0] if abs(ax[0]) < 0.9 else [0, 1, 0])
    u /= np.linalg.norm(u)
    v = np.cross(ax, u)
    x, y = pts @ u, pts @ v
    A = np.column_stack([x, y, np.ones_like(x)])
    sol, *_ = np.linalg.lstsq(A, x * x + y * y, rcond=None)
    cx, cy = sol[0] / 2, sol[1] / 2
    r2 = sol[2] + cx * cx + cy * cy
    if r2 <= 0:
        return
    r = math.sqrt(r2)
    res = np.abs(np.hypot(x - cx, y - cy) - r)
    if res.max() > max(0.02 * r, 0.01):
        return
    f.kind = "cyl"
    f.radius = float(r)
    f.axis = ax / np.linalg.norm(ax)
    f.origin = cx * u + cy * v + (pts @ ax).mean() * ax
