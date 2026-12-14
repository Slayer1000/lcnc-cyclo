"""Maschinenbeschreibungen (Kinematikkette + Geometrie).

Eine Beschreibung dient drei Zwecken:
  * 3D-Modell für LinuxCNC/vismach (configs/sim/cyclo/*/machine_gui.py)
  * Maschinenansicht in der Simulation von LCNC-Cyclo
  * Arbeitsraum- und Kollisionsprüfung (DCM-ähnlich)

Koordinaten: Maschinenkoordinaten der Spindelnase bei Gelenkstellung 0.
Jedes Bauteil hängt an einem Glied der Kette:
    "base"  fest,  "y"/"x"  Werkstückseite (Schlitten bewegen sich gegenläufig),
    "z"  Werkzeugseite,  "b"  Schwenkkopf (dreht um die Pivot-Achse),
    "ha"/"hb"/"hc"  Drehachse im Kopf (dreht mit allen Kopfachsen vom Z-Schlitten bis einschließlich dieser),
    "tool"  Werkzeug/Halter (am Schwenkkopf bzw. an der innersten Kopfachse),
    "ta"/"tb"/"tc"  Drehachse im Tisch (dreht mit allen Tischachsen bis einschließlich dieser),
    "work"  Werkstück (dreht mit allen Tischachsen; ohne Tischachsen wie "x").

Tisch-Drehachsen (``Machine.table_axes``, Reihenfolge vom Tisch zum Werkstück, z. B. A dann C):
Drehung um ``vec`` (rechte Hand) um den Punkt ``center``. Das entspricht xyzac-/xyzbc-trt-kins mit
``conventional-directions = 0``: Gelenk = R(A)·R(C)·Werkstückpunkt (um den Drehpunkt).
Der Werkstück-Nullpunkt (G54) der Simulationsmaschinen liegt im Drehpunkt (``work_origin``).

Kopf-Drehachsen (``Machine.head_axes``, Reihenfolge vom Z-Schlitten zur Spindel, z. B. C dann B):
Drehung um ``vec`` um ``point`` (relativ zur Spindelnase bei Gelenk 0, fährt mit Z). Die Werkzeugspitze
liegt bei Gelenk 0 auf (0, 0, -L). Mit TCP rechnet die Kinematik die Linearachsen so, dass die Spitze
auf dem Programmpunkt bleibt (5axiskins, maxkins), ohne TCP sind X Y Z die Gelenke (+L in Z).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_MESH_CACHE: dict = {}


def load_stl(path: str) -> np.ndarray:
    """Binäres (oder ASCII-)STL -> Dreiecke (N, 3, 3) float."""
    if path in _MESH_CACHE:
        return _MESH_CACHE[path]
    raw = open(path, "rb").read()
    n = int.from_bytes(raw[80:84], "little") if len(raw) >= 84 else 0
    if len(raw) == 84 + 50 * n:
        rec = np.frombuffer(raw[84:], dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")], count=n)
        tri = rec["v"].astype(float)
    else:
        vals = [list(map(float, ln.split()[1:4])) for ln in raw.decode(errors="ignore").splitlines()
                if ln.strip().startswith("vertex")]
        tri = np.array(vals, dtype=float).reshape(-1, 3, 3)
    _MESH_CACHE[path] = tri
    return tri


@dataclass
class Part:
    name: str
    link: str  # base | y | x | z | b | tool
    shape: str  # box | cyl_z | cyl_y | cyl_x
    dims: tuple  # box: (x1,y1,z1,x2,y2,z2); cyl_z: (z1, r1, z2, r2); cyl_y/x: (a1, r, a2) um Ursprung
    color: tuple = (0.7, 0.7, 0.7)
    side: str = "machine"  # workpiece-seitig ("work") oder werkzeugseitig ("tool") für Kollision
    origin: tuple = (0.0, 0.0, 0.0)  # Lage von Zylindern bzw. Verschiebung des Netzes
    # shape "mesh": dims = (STL fein, STL grob) relativ zu machines/, Koordinaten wie im CAD + origin

    def mesh(self, coarse: bool = False) -> np.ndarray:
        """Dreiecke im Glied-System (nur shape == "mesh")."""
        f = self.dims[1] if coarse and len(self.dims) > 1 else self.dims[0]
        return load_stl(os.path.join(HERE, f)) + np.asarray(self.origin, dtype=float)


class TriPart(Part):
    """Bauteil aus Dreiecken im Speicher (Spannmittel) – wie shape "mesh", ohne STL-Datei."""

    def __init__(self, name, link, tris, color=(0.35, 0.45, 0.62), side="work"):
        import hashlib

        t = np.ascontiguousarray(np.asarray(tris, dtype=float).reshape(-1, 3, 3))
        super().__init__(name, link, "mesh", ("mem", hashlib.md5(t.tobytes()).hexdigest()), color, side)
        self.tris = t

    def mesh(self, coarse: bool = False) -> np.ndarray:
        return self.tris

    def __eq__(self, other):
        return self is other

    __hash__ = object.__hash__


@dataclass
class TableAxis:
    """Drehachse im Tisch: Name (A/B/C), Achsrichtung bei Stellung 0, Punkt auf der Achse (Maschine, Gelenk 0)."""
    name: str
    vec: tuple
    center: tuple


@dataclass
class HeadAxis:
    """Drehachse im Kopf: Name, Achsrichtung bei Stellung 0, Punkt auf der Achse relativ zur Spindelnase (Gelenk 0)."""
    name: str
    vec: tuple
    point: tuple


def _chain(axes, j: dict, upto: str | None = None):
    """(R, t) einer Kette von Drehachsen (außen -> innen) bis einschließlich ``upto``."""
    chain = []
    for ax in axes:
        chain.append(ax)
        if upto is not None and ax.name == upto.upper():
            break
    R, t = np.eye(3), np.zeros(3)
    for ax in reversed(chain):       # innerste Achse zuerst
        Ra = rot_matrix(ax.vec, float(j.get(ax.name, 0.0) or 0.0))
        c = np.asarray(ax.center if isinstance(ax, TableAxis) else ax.point, dtype=float)
        R, t = Ra @ R, Ra @ t + c - Ra @ c
    return R, t


def _rot_batch(vec, degs) -> np.ndarray:
    """Wie rot_matrix für viele Winkel: (N, 3, 3)."""
    x, y, z = np.asarray(vec, dtype=float) / (np.linalg.norm(vec) or 1.0)
    a = np.radians(np.asarray(degs, dtype=float))
    c, s = np.cos(a), np.sin(a)
    C = 1.0 - c
    return np.stack([np.stack([c + x * x * C, x * y * C - z * s, x * z * C + y * s], -1),
                     np.stack([y * x * C + z * s, c + y * y * C, y * z * C - x * s], -1),
                     np.stack([z * x * C - y * s, z * y * C + x * s, c + z * z * C], -1)], -2)


def rot_matrix(vec, deg: float) -> np.ndarray:
    """Drehung um die Einheitsachse ``vec`` um ``deg`` Grad (rechte Hand)."""
    import math

    x, y, z = np.asarray(vec, dtype=float) / (np.linalg.norm(vec) or 1.0)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    C = 1.0 - c
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
                     [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


@dataclass
class Machine:
    name: str
    axes: str
    limits: dict  # Achse -> (min, max)
    pivot: tuple  # Drehpunkt des Kopfes relativ zur Spindelnase bei B=0
    rot_axis: str  # Achse, um die der Kopf schwenkt (Y)
    table_top: float  # Z der Tischoberfläche in Maschinenkoordinaten (Spindelnase, Gelenk 0)
    parts: list[Part] = field(default_factory=list)
    b_direction: float = 1.0
    fixture_height: float = 0.0  # Spannmittel (z. B. Schraubstock): Rohteil-Unterkante über dem Tisch
    table_center: tuple = (0.0, 0.0)  # Achsstellung X/Y, bei der die Tischmitte unter der Spindel steht
    view_center: tuple = (0.0, 200.0, -300.0)  # Mittelpunkt/Größe für die Maschinenansicht
    view_size: float = 2600.0
    # aufgespanntes Spannmittel (fixturedb.Placement) oder None – nicht in repr (Signatur extra)
    fixture: object = field(default=None, repr=False, compare=False)
    # Drehachsen im Tisch (Tisch -> Werkstück); leer = keine
    table_axes: list = field(default_factory=list)
    # Werkstück-Nullpunkt (G54) in Maschinenkoordinaten bei Gelenk 0; None = Tischmitte/Spannmittel
    work_origin: tuple | None = None
    # Kurzname aus dem Kinematik-Katalog (z. B. "F5-TT-AC")
    kind: str = ""
    # Drehachsen im Kopf (Z-Schlitten -> Spindel); leer = keine (Schwenkkopf B alter Art über pivot/rot_axis)
    head_axes: list = field(default_factory=list)
    # Kinematik rechnet immer mit TCP (z. B. maxkins, nicht umschaltbar)
    always_tcp: bool = False
    # Werkzeugrichtung (Spitze -> Halter) bei Kopfachsen 0, z. B. (1, 0, 0) für den Revolver einer Drehmaschine
    # oder (0, 1, 0) für eine liegende Spindel. Die Werkzeuglänge zählt entlang dieser Richtung.
    tool_dir: tuple = (0.0, 0.0, 1.0)
    # Bauart Drehmaschine: alle Linearachsen bewegen die Werkzeugseite (Revolver/Kopf), das Werkstück steht
    tool_slide: bool = False
    # Drehbetrieb: Name der Tischachse, die als Drehspindel laufen kann (Werkstück dreht), sonst ""
    turn_axis: str = ""
    # Darstellung: Drehung Maschine -> Ansicht (3×3), z. B. Drehmaschine mit Z waagerecht, None = keine
    view_rot: tuple | None = None
    # Abtragsraster: Drehung Werkstück -> Raster (Höhen entlang Raster-Z = Werkzeugseite), None = keine
    raster_rot: tuple | None = None

    @property
    def pivot_length(self) -> float:
        return self.pivot[2]

    @property
    def head_b(self) -> bool:
        """Schwenkkopf B vorhanden (B ist keine Tischachse)."""
        return ("B" in self.axes and self.rot_axis == "Y" and not self.head_axes
                and not any(t.name == "B" for t in self.table_axes))

    @property
    def rotates(self) -> bool:
        """Drehachsen, mit denen Bahn und Abtrag im Werkstück umgerechnet werden (Tisch- oder Kopfachsen)."""
        return bool(self.table_axes or self.head_axes)

    def _tcp(self, tcp: bool) -> bool:
        return bool(tcp or self.always_tcp)

    # ---------------------------------------------------------------- Tischkinematik
    def table_transform(self, j: dict, upto: str | None = None):
        """(R, t) der Tischdrehachsen bis einschließlich ``upto`` (None = alle) bei Gelenkstellung j.

        Ein Punkt q des Glieds liegt bei Gelenk 0 an q, gedreht an R·q + t (vor der X/Y-Verschiebung)."""
        return _chain(self.table_axes, j, upto)

    def head_transform(self, j: dict, upto: str | None = None):
        """(R, t) der Kopfdrehachsen bis einschließlich ``upto`` (None = alle), relativ zum Z-Schlitten."""
        return _chain(self.head_axes, j, upto)

    @property
    def tool_d(self) -> np.ndarray:
        d = np.asarray(self.tool_dir, dtype=float)
        return d / (np.linalg.norm(d) or 1.0)

    @property
    def tool_bent(self) -> bool:
        """Werkzeug zeigt bei Kopfachsen 0 nicht entlang Z (Revolver, liegende Spindel)."""
        return bool(np.linalg.norm(self.tool_d - (0.0, 0.0, 1.0)) > 1e-9)

    def tool_base(self) -> np.ndarray:
        """Drehung, die Z auf die Werkzeugrichtung ``tool_dir`` bringt (für das Werkzeug als Bauteil)."""
        d = self.tool_d
        z = np.array([0.0, 0.0, 1.0])
        ax = np.cross(z, d)
        s = float(np.linalg.norm(ax))
        if s < 1e-12:
            return np.eye(3) if d[2] > 0 else np.diag([1.0, -1.0, -1.0])
        import math

        return rot_matrix(ax / s, math.degrees(math.atan2(s, float(d @ z))))

    def head_offset(self, j: dict, tool_len: float = 0.0) -> np.ndarray:
        """Lage der Werkzeugspitze relativ zur Spindelnase bei Gelenk 0 (ohne Kopfachsen: −L · tool_dir)."""
        if not self.head_axes:
            return -tool_len * self.tool_d
        R, t = self.head_transform(j)
        return R @ (-tool_len * self.tool_d) + t

    def tool_axis(self, j: dict) -> np.ndarray:
        """Werkzeugachse (Spitze -> Halter) im Maschinenraum."""
        import math

        if self.head_axes:
            return self.head_transform(j)[0] @ self.tool_d
        if self.tool_bent:
            return self.tool_d.copy()
        if self.head_b:
            b = math.radians(float(j.get("B", 0.0) or 0.0))
            s = -1.0 if self.b_direction < 0 else 1.0
            return np.array([-s * math.sin(b), 0.0, math.cos(b)])
        return np.array([0.0, 0.0, 1.0])

    def table_origin(self) -> np.ndarray:
        """Drehpunkt der Tischkinematik (innerste Achse) – dort sitzt bei den Simulationen der G54."""
        if self.work_origin is not None:
            return np.asarray(self.work_origin, dtype=float)
        if self.table_axes:
            return np.asarray(self.table_axes[-1].center, dtype=float)
        return np.zeros(3)

    @staticmethod
    def _rot(q) -> dict:
        return {"A": float(q[3]) if len(q) > 3 else 0.0, "B": float(q[4]) if len(q) > 4 else 0.0,
                "C": float(q[5]) if len(q) > 5 else 0.0}

    def tip_joints(self, q, datum, tcp: bool = False) -> np.ndarray:
        """Programmpunkt q = (x, y, z, a, b, c) -> Lage der Werkzeugspitze in Maschinenkoordinaten.

        Tischachsen mit TCP (M428, trt-kins): Programm = Werkstückkoordinaten, die Kinematik dreht sie mit.
        Ohne TCP (Identität/trivkins): Programm + Nullpunkt = Gelenke."""
        p = np.asarray(q[:3], dtype=float) + np.asarray(datum, dtype=float)
        if not (self.table_axes and self._tcp(tcp)):
            return p
        R, t = self.table_transform(self._rot(q))
        return R @ p + t

    def joints_for(self, q, datum, tool_len: float = 0.0, tcp: bool = False) -> dict:
        """Gelenkstellung (X Y Z A B C, Z = Spindelnase) für Programmpunkt q.

        Kopfachsen mit TCP: die Linearachsen gleichen den Schwenk des Kopfes aus (Spitze bleibt am Punkt)."""
        m = self.tip_joints(q, datum, tcp)
        j = self._rot(q)
        if (self.head_axes and self._tcp(tcp)) or (self.tool_bent and not self.head_axes):
            h = self.head_offset(j, tool_len)
            x, y, z = m - h
        else:
            x, y, z = m[0], m[1], m[2] + tool_len
        return {"X": float(x), "Y": float(y), "Z": float(z), **j}

    def tip_from_joints(self, j: dict, tool_len: float = 0.0) -> np.ndarray:
        """Gelenkstellung -> Werkzeugspitze in Maschinenkoordinaten (vor der Tischdrehung)."""
        return np.array([j.get("X", 0.0), j.get("Y", 0.0), j.get("Z", 0.0)], dtype=float) + \
            self.head_offset(j, tool_len)

    def work_frame(self, q, datum, tcp: bool = False, tool_len: float = 0.0):
        """(Spitze, Werkzeugachse) im Werkstück (ungedreht, relativ zum Nullpunkt) für Programmpunkt q.

        Kopfachsen ohne TCP: die Spitze schwenkt mit dem Kopf aus (dafür wird die Werkzeuglänge gebraucht)."""
        j = self._rot(q)
        u = self.tool_axis(j)
        if not self.rotates:
            return np.asarray(q[:3], dtype=float), u
        R, t = self.table_transform(j)
        if self.head_axes and not self._tcp(tcp):
            m = self.tip_from_joints(self.joints_for(q, datum, tool_len, tcp), tool_len)
        else:
            m = self.tip_joints(q, datum, tcp)
        p = R.T @ (m - t) - np.asarray(datum, dtype=float)
        return p, R.T @ u

    def orient(self, normal, lock: dict | None = None) -> dict:
        """Drehachsstellung, mit der die Werkzeugachse auf ``normal`` steht (wie G53.1 der Kinematik).

        Schwenkkopf um Y: Werkzeugachse (Spitze -> Halter) = (-s sin B, 0, cos B).
        Tischachsen: Werkzeugachse im Werkstück = R(Tisch)ᵀ·Z.
        Mehr als zwei Drehachsen (6-Achs, redundant): siehe ``_orient_redundant``; ``lock`` = feste
        Stellung einzelner Achsen, z. B. {"C": 90.0} (der Rest stellt sich danach ein).
        """
        import math

        if lock or len(self.rotary_names()) > 2:
            return self._orient_redundant(normal, lock)
        if self.head_axes:
            return self._orient_numeric(normal)
        if self.table_axes:
            try:
                sol = self._orient_table(normal)
            except ValueError:
                sol = None
            n = np.asarray(normal, dtype=float)
            if sol is not None:
                R, _t = self.table_transform(sol)
                if np.allclose(R.T @ np.array([0.0, 0.0, 1.0]), n / (np.linalg.norm(n) or 1.0), atol=1e-9):
                    return sol
            # Tischachsen in schräger Lage (z. B. 45°-Nutation): allgemein lösen
            return self._orient_numeric(normal)
        if not self.head_b:
            n = np.asarray(normal, dtype=float)
            if abs(n[0]) > 1e-6 or abs(n[1]) > 1e-6:
                raise ValueError("Ebene mit dieser Maschine nicht erreichbar (keine Drehachse)")
            return {}

        nx, ny, nz = normal
        if abs(ny) > 1e-6 * max(1.0, math.sqrt(nx * nx + ny * ny + nz * nz)):
            raise ValueError("Die Ebenennormale ist mit der B-Achse nicht erreichbar (Y-Anteil)")
        s = -1.0 if self.b_direction < 0 else 1.0
        b = s * math.degrees(math.atan2(-nx, nz))
        lo, hi = self.limits.get("B", (-360.0, 360.0))
        if not lo - 1e-9 <= b <= hi + 1e-9:
            raise ValueError(f"B{b:.3f} außerhalb des Verfahrbereichs")
        return {"B": b}

    def _orient_table(self, normal) -> dict:
        """Tischachsen so stellen, dass R(Tisch)ᵀ·Z = normal (eine Lösung innerhalb der Endschalter)."""
        import math

        n = np.asarray(normal, dtype=float)
        n = n / (np.linalg.norm(n) or 1.0)
        names = [t.name for t in self.table_axes]
        cands = []
        if len(names) == 1:
            ax = self.table_axes[0]
            v = np.asarray(ax.vec, dtype=float)
            # Drehung um v: die Normale muss senkrecht zu v liegen (oder gleich Z sein)
            if abs(float(n @ v)) > 1e-6 and abs(n[2] - 1.0) > 1e-9:
                raise ValueError("Ebene mit der Drehachse {0} nicht erreichbar".format(ax.name))
            # R(θ)ᵀ·Z = n  ->  Z = R(θ)·n
            e1 = np.cross(v, [0.0, 0.0, 1.0])
            if np.linalg.norm(e1) < 1e-9:      # Drehachse ∥ Z: nur Z erreichbar
                if abs(n[2] - 1.0) > 1e-6:
                    raise ValueError("Ebene mit der Drehachse {0} nicht erreichbar".format(ax.name))
                cands.append({ax.name: 0.0})
            else:
                th = math.degrees(math.atan2(float(np.cross(n, [0, 0, 1]) @ v), float(n[2])))
                cands += [{ax.name: th}, {ax.name: th - 360.0}, {ax.name: th + 360.0}]
        elif len(names) == 2:
            t1, t2 = self.table_axes        # z. B. A (Schwenk) dann C (Rundtisch, ∥ Z)
            v1 = np.asarray(t1.vec, dtype=float)
            # Rundtisch ∥ Z: R2ᵀ R1ᵀ Z = n  ->  R1ᵀ Z = R2 n; Neigung aus der Z-Komponente
            tilt = math.degrees(math.acos(max(-1.0, min(1.0, float(n[2])))))
            for sgn in (1.0, -1.0):
                a1 = sgn * tilt
                w = rot_matrix(v1, a1).T @ np.array([0.0, 0.0, 1.0])     # R1ᵀ Z
                # R2 n = w: Drehwinkel um Z von n nach w
                c2 = math.degrees(math.atan2(w[1], w[0]) - math.atan2(n[1], n[0])) if \
                    math.hypot(n[0], n[1]) > 1e-9 else 0.0
                for k in (0.0, -360.0, 360.0):
                    cands.append({t1.name: a1, t2.name: (c2 + 180.0) % 360.0 - 180.0 + k})
        else:
            raise ValueError("Ebene: Tischkinematik mit {0} Achsen nicht unterstützt".format(len(names)))
        for sol in cands:
            if all(self.limits.get(k, (-1e9, 1e9))[0] - 1e-9 <= v <= self.limits.get(k, (-1e9, 1e9))[1] + 1e-9
                   for k, v in sol.items()):
                return {k: float(v) for k, v in sol.items()}
        raise ValueError("Ebene außerhalb des Verfahrbereichs der Drehachsen")


    def _work_axes(self, vals: dict) -> np.ndarray:
        """Werkzeugachse im Werkstück für viele Drehachsstellungen auf einmal: vals = {Achse: Feld} -> (N, 3)."""
        n = len(next(iter(vals.values())))

        def chain(axes):
            R = np.broadcast_to(np.eye(3), (n, 3, 3)).copy()
            for ax in axes:          # außen -> innen: R = R_außen · … · R_innen
                R = R @ _rot_batch(ax.vec, np.asarray(vals.get(ax.name, np.zeros(n)), dtype=float))
            return R

        u = chain(self.head_axes) @ self.tool_d
        if not self.head_axes and self.head_b:
            u = np.stack([self.tool_axis({"B": b}) for b in vals.get("B", np.zeros(n))])
        RT = chain(self.table_axes)
        return np.einsum("nji,nj->ni", RT, u)

    def cyclokins_params(self) -> list:
        """HAL-Parameter für die LinuxCNC-Kinematik ``cyclokins`` (gleiche Geometrie wie dieses Modell).

        [(Name, Wert)] ohne Präfix, z. B. ("head1-axis", 3); Achsbuchstabe 1 = A, 2 = B, 3 = C."""
        if len(self.head_axes) > 2 or len(self.table_axes) > 2:
            raise ValueError("cyclokins: höchstens zwei Kopf- und zwei Tischachsen")
        out = []
        for chain, axes, attr in (("head", self.head_axes, "point"), ("table", self.table_axes, "center")):
            for i in range(2):
                pre = f"{chain}{i + 1}"
                if i >= len(axes):
                    out.append((pre + "-axis", 0))
                    continue
                ax = axes[i]
                v = np.asarray(ax.vec, dtype=float)
                v = v / np.linalg.norm(v)
                pt = getattr(ax, attr)
                out.append((pre + "-axis", "ABC".index(ax.name) + 1))
                out += [(f"{pre}-v{c}", round(float(x), 12) + 0.0) for c, x in zip("xyz", v)]
                out += [(f"{pre}-p{c}", float(x)) for c, x in zip("xyz", pt)]
        if self.tool_bent:   # Werkzeugrichtung bei Kopfachsen 0 (Standard 0, 0, 1 wird nicht gesetzt)
            out += [(f"tool-d{c}", round(float(x), 12) + 0.0) for c, x in zip("xyz", self.tool_d)]
        return out

    # ---------------------------------------------------------------- Drehbetrieb / Ansicht
    def view_matrix(self) -> np.ndarray | None:
        return None if self.view_rot is None else np.asarray(self.view_rot, dtype=float)

    def raster_matrix(self) -> np.ndarray | None:
        return None if self.raster_rot is None else np.asarray(self.raster_rot, dtype=float)

    def turn_setup(self, datum) -> dict | None:
        """Drehachse (Spindel ``turn_axis``) im Werkstück: {"point": p, "dir": d} relativ zum Nullpunkt, None = keine.

        Das Werkstück (ungedreht) dreht um diese Gerade; Punkt und Richtung in Werkstückkoordinaten."""
        ax = next((a for a in self.table_axes if a.name == self.turn_axis), None) if self.turn_axis else None
        if ax is None:
            return None
        # Glieder außerhalb der Spindel stehen bei 0: Achse im Werkstück = Achse bei Gelenk 0
        R, t = self.table_transform({}, None)
        c = R.T @ (np.asarray(ax.center, dtype=float) - t) - np.asarray(datum, dtype=float)
        d = np.asarray(ax.vec, dtype=float)
        d = R.T @ (d / np.linalg.norm(d))
        return {"point": tuple(float(v) for v in c), "dir": tuple(float(v) for v in d)}

    def rotary_names(self) -> list:
        return [a.name for a in self.head_axes] + [a.name for a in self.table_axes]

    def _orient_redundant(self, normal, lock: dict | None = None) -> dict:
        """Mehr als zwei Drehachsen (z. B. Kopf B/A + Rundtisch C): Redundanz auflösen.

        Regel: der Rundtisch (innerste Tischachse) bleibt stehen (0°), der Kopf stellt die Werkzeugachse ein.
        Erreicht der Kopf die Lage allein nicht (z. B. Nutationskopf, der nur nach vorn schwenkt), dreht der
        Rundtisch in 15°-Schritten so wenig wie möglich weiter, bis der Kopf sie erreicht. Mit ``lock`` werden
        Achsen fest vorgegeben (die übrigen lösen höchstens zwei Achsen)."""
        names = self.rotary_names()
        lock = {k.upper(): float(v) for k, v in (lock or {}).items() if k.upper() in names}
        free = [a for a in names if a not in lock]
        if len(free) <= 2:
            return self._orient_numeric(normal, lock)
        tables = [a.name for a in self.table_axes if a.name not in lock]
        if not tables or len(free) - len(tables) > 2:
            raise ValueError("Ebene: Kinematik mit {0} Drehachsen nicht unterstützt".format(len(names)))
        spin = tables[-1]                     # Rundtisch: innerste Tischachse
        fixed0 = dict(lock, **{t: 0.0 for t in tables})
        lo, hi = self.limits.get(spin, (-1e9, 1e9))
        steps = [0.0] + [s * k for k in range(15, 181, 15) for s in (1.0, -1.0)]
        last = None
        for th in steps:
            if not lo - 1e-9 <= th <= hi + 1e-9:
                continue
            try:
                return self._orient_numeric(normal, dict(fixed0, **{spin: th}))
            except ValueError as e:
                last = e
        raise last or ValueError("Ebene außerhalb des Verfahrbereichs der Drehachsen")

    def _orient_numeric(self, normal, fixed: dict | None = None) -> dict:
        """Drehachsen (Kopf und Tisch, 1 oder 2) so stellen, dass die Werkzeugachse im Werkstück = normal.

        Raster über die Achsbereiche, dann Feinsuche; unter den Lösungen innerhalb der Endschalter die mit den
        kleinsten Winkeln (wie die Wahl der Lösung an der Steuerung, ohne SEQ). ``fixed`` = Achsen mit fester
        Stellung (nicht gesucht, im Ergebnis enthalten)."""
        import itertools
        import math

        n = np.asarray(normal, dtype=float)
        n = n / (np.linalg.norm(n) or 1.0)
        fixed = dict(fixed or {})
        names = [a for a in self.rotary_names() if a not in fixed]
        if not names or len(names) > 2:
            raise ValueError("Ebene: Kinematik mit {0} Drehachsen nicht unterstützt".format(len(names)))

        def res(vals) -> np.ndarray:
            j = dict(fixed, **dict(zip(names, vals)))
            R, _t = self.table_transform(j)
            return R.T @ self.tool_axis(j) - n

        def err(vals) -> float:
            d = res(vals)
            return float(d @ d)          # |u − n|² (genauer als 1 − u·n bei kleinen Winkeln)

        def newton(v, e):
            """Levenberg-Marquardt (schräge Täler, z. B. Nutationsköpfe, sind für die Koordinatensuche zäh)."""
            v = np.asarray(v, dtype=float)
            lam = 1e-3
            for _ in range(100):
                r = res(v)
                J = np.stack([(res(v + dv) - res(v - dv)) / 2e-6 for dv in np.eye(len(v)) * 1e-6], axis=1)
                A = J.T @ J
                try:
                    w = v - np.linalg.solve(A + lam * np.diag(np.diag(A)) + 1e-12 * np.eye(len(v)), J.T @ r)
                except np.linalg.LinAlgError:
                    break
                w = np.array([min(max(x, lo), hi) for x, (lo, hi) in zip(w, rng)])
                ew = err(w)
                if ew < e:
                    stepn, v, e = float(np.max(np.abs(w - v))), w, ew
                    lam = max(lam * 0.1, 1e-15)
                    if e < 1e-28 or stepn < 1e-13:
                        break
                else:
                    lam *= 10.0
                    if lam > 1e10:
                        break
            return v.tolist(), e

        rng = []
        for a in names:
            lo, hi = self.limits.get(a, (-360.0, 360.0))
            rng.append((max(lo, -180.0), min(hi, 180.0)) if hi - lo >= 360.0 else (lo, hi))
        step = 1.0 if len(names) == 1 else 2.0
        grids = np.meshgrid(*[np.arange(lo, hi + 1e-9, step) for lo, hi in rng], indexing="ij")
        G = np.stack([g.reshape(-1) for g in grids], axis=1)
        vals = {k: np.full(len(G), v) for k, v in fixed.items()}
        vals.update(zip(names, G.T))
        E = np.sum((self._work_axes(vals) - n) ** 2, axis=1)   # Raster auf einmal (numpy)
        tol = 2.0 * (1.0 - math.cos(math.radians(step * 1.6)))
        seeds = []
        for i in np.argsort(E)[:200]:           # beste Rasterpunkte, je Mulde nur einer
            if E[i] >= tol or len(seeds) >= 8:
                break
            if all(np.max(np.abs(G[i] - np.asarray(v))) > 2.5 * step for _e, v in seeds):
                seeds.append((float(E[i]), G[i].tolist()))
        sols = []
        for _e, v in seeds:
            v, e = newton(v, err(v))
            h = step if e > 1e-20 else 1e-6
            for _it in range(400):
                if h <= 1e-10 or e <= 1e-28:
                    break
                better = False
                for i in range(len(v)):
                    for d in (h, -h):
                        w = list(v)
                        w[i] = min(max(w[i] + d, rng[i][0]), rng[i][1])
                        ew = err(w)
                        if ew < e:
                            v, e, better = w, ew, True
                if not better:
                    h *= 0.5
            if e < 1e-10:
                # glatte Winkel, wenn sie genauso gut passen (an Faltstellen, z. B. Nutationskopf bei 180°,
                # konvergiert die Suche nur auf etwa 1e-3°: dort trifft der gerundete Winkel genau)
                for k in (0, 1, 2, 3, 4):
                    r = [round(x, k) + 0.0 for x in v]
                    if err(r) <= max(e, 1e-24):
                        v = r
                        break
                sols.append([x + 0.0 for x in v])
        if not sols:
            raise ValueError("Ebene außerhalb des Verfahrbereichs der Drehachsen")
        # Singularität (z. B. Werkzeug senkrecht bei Gabelkopf): Achse ohne Wirkung auf 0
        cands = []
        for v in sols:
            for i in range(len(v)):
                w = list(v)
                w[i] = 0.0
                if err(w) < 1e-10:
                    v = w
            for ks in itertools.product((0.0, -360.0, 360.0), repeat=len(v)):
                w = [x + k for x, k in zip(v, ks)]
                if all(self.limits.get(a, (-1e9, 1e9))[0] - 1e-9 <= x <= self.limits.get(a, (-1e9, 1e9))[1] + 1e-9
                       for a, x in zip(names, w)):
                    cands.append(w)
        if not cands:
            raise ValueError("Ebene außerhalb des Verfahrbereichs der Drehachsen")
        best = min(cands, key=lambda w: (round(sum(abs(x) for x in w), 4), [abs(x) for x in w]))
        return dict({a: float(v) for a, v in fixed.items()}, **{a: float(x) for a, x in zip(names, best)})


def xyzb_fahrstaender() -> Machine:
    """4-Achs-Maschine: Tisch X 1000 / Sattel Y 500, Z 700, Schwenkkopf B ±180° (Achse parallel zu Y)."""
    P = 150.0  # Pivotlänge Spindelnase -> B-Achse
    m = Machine(
        name="LCNC-Cyclo 4-Achs XYZ+B Schwenkkopf",
        axes="XYZB",
        limits={"X": (-500.0, 500.0), "Y": (-250.0, 250.0), "Z": (-700.0, 0.0), "B": (-180.0, 180.0)},
        pivot=(0.0, 0.0, P),
        rot_axis="Y",
        table_top=-650.0,
    )
    grey, light, dark = (0.66, 0.66, 0.62), (0.78, 0.78, 0.74), (0.45, 0.46, 0.48)
    m.parts += [
        # Bett und Ständer (fest)
        Part("Bett", "base", "box", (-1300, -700, -1150, 1300, 650, -900), grey),
        Part("Ständer", "base", "box", (-420, 480, -1150, 420, 900, 700), light),
        # Y-Sattel (Werkstückseite)
        Part("Y-Sattel", "y", "box", (-650, -330, -900, 650, 330, -770), (0.62, 0.58, 0.85), "work"),
        # X-Tisch mit Spannuten
        Part("X-Tisch", "x", "box", (-800, -300, -770, 800, 300, -650), (0.42, 0.78, 0.62), "work"),
        # Z-Schlitten am Ständer (Werkzeugseite)
        Part("Z-Schlitten", "z", "box", (-300, 300, 330, 300, 480, 1050), (0.92, 0.60, 0.48), "tool"),
        Part("Kopfträger", "z", "box", (-150, 170, P + 90, 150, 300, 600), (0.92, 0.60, 0.48), "tool"),
        # Schwenkkopf B (dreht um Y im Pivot)
        Part("B-Gehäuse", "b", "cyl_y", (-140, 110, 165), (0.95, 0.62, 0.15), "tool", (0, 0, P)),
        Part("Spindelgehäuse", "b", "cyl_z", (25, 85, P + 40, 85), (0.55, 0.55, 0.58), "tool"),
        Part("Spindelnase", "b", "cyl_z", (0, 55, 25, 70), dark, "tool"),
    ]
    return m


def mikron() -> Machine:
    """Mikron VCE 1000: Fahrständer-Fräse XYZ + B-Schwenkkopf (Haas-VF-Z-Kopf, Mikron-Drehachse ∥ Y).

    Verfahrwege, Pivotlänge und Kinematik aus der alten Mikron-Konfiguration (Axis-Version mit 5axiskins, C und W nur
    für die Kinematik): X 0…1025, Y 0…524, Z −580…0, B ±120°, Pivot 103,757 mm.
    Geometrie aus 4achs.step (Autodesk-Export), je Baugruppe ein STL.

    Lage des CAD-Modells: Spindelnase bei (0,0,0), Tischmitte darunter, Tisch-Oberkante z=0.
    An der Maschine gemessen (Skizze 13.11.2026): Spindel über den Tischecken bei
    X −1 / 1021 und Y +1 / 561 -> Tischmitte bei X 510, Y 281; Spindelnase–Tisch 700 mm bei Z+1.
    """
    P = 103.757  # [HAL] pivotsum.in0
    CAD_X, CAD_Y = 510.0, 281.0  # Tischmitte unter der Spindel (gemessen)
    NOSE_TABLE_Z0 = 699.0  # Spindelnase über Tisch bei Z0 (gemessen: 700 mm bei Z+1; Z−580 -> 119 mm)
    zc = -NOSE_TABLE_Z0
    m = Machine(
        name="Mikron VCE 1000 XYZ+B",
        axes="XYZB",
        limits={"X": (0.0, 1025.0), "Y": (0.0, 524.0), "Z": (-580.0, 0.0), "B": (-120.0, 120.0)},
        pivot=(0.0, 0.0, P),
        rot_axis="Y",
        table_top=zc,
        table_center=(CAD_X, CAD_Y),
        # Spannmittel 100 mm: die Spindelnase kommt nur bis 119 mm über den Tisch (Z −580), flach
        # aufgelegte Teile erreichen kurze Werkzeuge nicht. Passt zum G54 in cyclo_MikronSIM.var.
        fixture_height=100.0,
        view_center=(0.0, 250.0, -250.0),
        view_size=2300.0,
    )

    def mp(name, link, stem, color, side, origin):
        return Part(name, link, "mesh", (f"mikron/{stem}.stl", f"mikron/{stem}_grob.stl"), color, side,
                    origin)

    base = (0.0, 0.0, zc)
    ysl = (0.0, CAD_Y, zc)
    xsl = (CAD_X, CAD_Y, zc)
    m.parts += [
        mp("Maschinenkörper", "base", "maschinenkoerper", (0.62, 0.64, 0.66), "machine", base),
        mp("Y-Achse", "y", "y_achse", (0.55, 0.58, 0.80), "work", ysl),
        mp("X-Tisch", "x", "x_achse", (0.40, 0.72, 0.58), "work", xsl),
        mp("Grundplatte Z", "z", "grundplatte_z", (0.86, 0.70, 0.40), "tool", (0, 0, 0)),
        mp("Zwischenstück", "z", "zwischenstueck", (0.86, 0.70, 0.40), "tool", (0, 0, 0)),
        mp("Drehachse B", "z", "achse_micron", (0.30, 0.32, 0.36), "tool", (0, 0, 0)),
        mp("Flanschplatte", "b", "flanschplatte", (0.95, 0.62, 0.15), "tool", (0, 0, 0)),
        mp("Spindelkopf", "b", "spindelkopf", (0.72, 0.73, 0.76), "tool", (0, 0, 0)),
    ]
    return m


# ------------------------------------------------------------------ Simulationsmaschinen nach Katalog
# Einfache Modelle aus Quadern und Zylindern für die Simulationen configs/sim/cyclo/cyclo_<Kurzname>.
# Gemeinsamer Aufbau: Kreuztisch-Fräse, Ständer hinten (+Y), Spindelnase bei Gelenk 0 im Ursprung,
# Tischoberfläche 450 mm darunter. Drehachsen im Tisch sitzen in der Tischmitte.

SIM_TABLE_TOP = -450.0
_GREY, _LIGHT, _DARK = (0.66, 0.66, 0.62), (0.78, 0.78, 0.74), (0.45, 0.46, 0.48)
_SADDLE, _TABLE, _HEAD = (0.62, 0.58, 0.85), (0.42, 0.78, 0.62), (0.92, 0.60, 0.48)
_ROT_A, _ROT_B, _ROT_C = (0.86, 0.36, 0.32), (0.40, 0.72, 0.38), (0.36, 0.52, 0.88)


def _sim_base(name: str, kind: str, axes: str, limits: dict, spindle: bool = True, **kw) -> Machine:
    """Kreuztisch-Fräse ohne Drehachsen: Bett, Ständer, Y-Sattel, X-Tisch, Z-Schlitten mit Spindel.

    spindle=False: ohne Spindelkopf (für Maschinen mit Kopfdrehachsen, der Kopf kommt dazu)."""
    tt = SIM_TABLE_TOP
    m = Machine(name=name, axes=axes, limits=limits, pivot=(0.0, 0.0, 0.0), rot_axis="", table_top=tt,
                kind=kind, view_center=(0.0, 100.0, -320.0), view_size=1350.0, **kw)
    m.parts += [
        Part("Bett", "base", "box", (-700, -450, tt - 420, 700, 520, tt - 250), _GREY),
        Part("Ständer", "base", "box", (-330, 520, tt - 420, 330, 860, 650), _LIGHT),
        Part("Y-Sattel", "y", "box", (-420, -260, tt - 250, 420, 260, tt - 120), _SADDLE, "work"),
        Part("X-Tisch", "x", "box", (-560, -230, tt - 120, 560, 230, tt), _TABLE, "work"),
        Part("Z-Schlitten", "z", "box", (-240, 360, 120, 240, 520, 900), _HEAD, "tool"),
    ]
    if spindle:
        m.parts += [
            Part("Spindelkopf", "z", "box", (-150, -150, 120, 150, 360, 520), _HEAD, "tool"),
            Part("Spindelgehäuse", "z", "cyl_z", (40, 75, 120, 75), (0.55, 0.55, 0.58), "tool"),
            Part("Spindelnase", "z", "cyl_z", (0, 50, 40, 62), _DARK, "tool"),
        ]
    return m


def sim_f3() -> Machine:
    """F3: 3-Achs-Fräse (Kreuztisch), X 600 / Y 400 / Z 500.

    Nullpunkt wie in cyclo_F3.var: Tischmitte, 30 mm über dem Tisch (Oberseite eines 30 mm hohen Rohteils)."""
    return _sim_base("LCNC-Cyclo F3 – 3-Achs-Fräse", "F3", "XYZ",
                     {"X": (-300.0, 300.0), "Y": (-200.0, 200.0), "Z": (-500.0, 0.0)},
                     work_origin=(0.0, 0.0, SIM_TABLE_TOP + 30.0))


def sim_f4_t_c() -> Machine:
    """F4-T-C: 3-Achs-Fräse mit Rundtisch C (Ø 260) in der Tischmitte, Nullpunkt in der Rundtisch-Mitte oben."""
    tt = SIM_TABLE_TOP
    top = tt + 90.0
    m = _sim_base("LCNC-Cyclo F4-T-C – Rundtisch C", "F4-T-C", "XYZC",
                  {"X": (-300.0, 300.0), "Y": (-200.0, 200.0), "Z": (-500.0, 0.0), "C": (-36000.0, 36000.0)})
    m.table_axes = [TableAxis("C", (0.0, 0.0, 1.0), (0.0, 0.0, top))]
    m.parts += [
        Part("Rundtisch-Gehäuse", "x", "box", (-170, -170, tt, 170, 170, tt + 60), _DARK, "work"),
        Part("Rundtisch C", "tc", "cyl_z", (60, 130, 90, 130), _ROT_C, "work", (0.0, 0.0, tt)),
        Part("Spannnut", "tc", "box", (-125, -6, top - 2, 125, 6, top - 0.5), (0.25, 0.30, 0.45), "work"),
    ]
    return m


def sim_f4_t_a() -> Machine:
    """F4-T-A: 3-Achs-Fräse mit liegendem Teilapparat A (Achse ∥ X) und Reitstock.

    Nullpunkt auf der A-Achse an der Spannfläche des Futters (X −150): das Werkstück ragt nach +X."""
    tt = SIM_TABLE_TOP
    za = tt + 160.0
    face = -150.0
    m = _sim_base("LCNC-Cyclo F4-T-A – Teilapparat A", "F4-T-A", "XYZA",
                  {"X": (-300.0, 300.0), "Y": (-200.0, 200.0), "Z": (-500.0, 0.0), "A": (-36000.0, 36000.0)})
    m.table_axes = [TableAxis("A", (1.0, 0.0, 0.0), (face, 0.0, za))]
    m.parts += [
        Part("Teilapparat", "x", "box", (-420, -130, tt, face - 60, 130, za + 120), _DARK, "work"),
        Part("Planscheibe A", "ta", "cyl_x", (face - 60, 75, face - 25), _ROT_A, "work", (0, 0, za)),
        Part("Futter", "ta", "cyl_x", (face - 25, 58, face), (0.70, 0.40, 0.36), "work", (0, 0, za)),
        Part("Reitstock", "x", "box", (40, -80, tt, 170, 80, za + 50), _DARK, "work"),
        Part("Pinole", "x", "cyl_x", (-25, 20, 40), (0.60, 0.60, 0.62), "work", (0, 0, za)),
    ]
    return m


def sim_f5_tt_ac() -> Machine:
    """F5-TT-AC: Schwenkbrücke A (um X, −110…+30°) mit Rundtisch C – passt zu xyzac-trt-kins.

    A- und C-Achse schneiden sich in der Rundtisch-Mitte oben (Drehpunkt = Nullpunkt)."""
    tt = SIM_TABLE_TOP
    zc = tt + 230.0
    m = _sim_base("LCNC-Cyclo F5-TT-AC – Schwenkbrücke A/C", "F5-TT-AC", "XYZAC",
                  {"X": (-300.0, 300.0), "Y": (-250.0, 250.0), "Z": (-500.0, 0.0), "A": (-110.0, 30.0),
                   "C": (-36000.0, 36000.0)})
    cen = (0.0, 0.0, zc)
    m.table_axes = [TableAxis("A", (1.0, 0.0, 0.0), cen), TableAxis("C", (0.0, 0.0, 1.0), cen)]
    m.parts += [
        Part("Lagerbock links", "x", "box", (-400, -110, tt, -300, 110, zc + 60), _DARK, "work"),
        Part("Lagerbock rechts", "x", "box", (300, -110, tt, 400, 110, zc + 60), _DARK, "work"),
        Part("Schwenkachse A links", "ta", "cyl_x", (-330, 55, -300), _ROT_A, "work", cen),
        Part("Schwenkachse A rechts", "ta", "cyl_x", (300, 55, 330), _ROT_A, "work", cen),
        Part("Brücke", "ta", "box", (-300, -140, zc - 170, 300, 140, zc - 110), _ROT_A, "work"),
        Part("Wange links", "ta", "box", (-300, -90, zc - 170, -250, 90, zc + 40), _ROT_A, "work"),
        Part("Wange rechts", "ta", "box", (250, -90, zc - 170, 300, 90, zc + 40), _ROT_A, "work"),
        Part("Rundtisch-Gehäuse", "ta", "cyl_z", (-110, 120, -30, 120), _DARK, "work", cen),
        Part("Rundtisch C", "tc", "cyl_z", (-30, 110, 0, 110), _ROT_C, "work", cen),
        Part("Spannnut", "tc", "box", (-105, -5, zc - 2, 105, 5, zc - 0.5), (0.25, 0.30, 0.45), "work"),
    ]
    return m


def sim_f5_tt_bc() -> Machine:
    """F5-TT-BC: Schwenkwiege B (um Y, wandseitig, −30…+110°) mit Rundtisch C – passt zu xyzbc-trt-kins.

    Die Wiege hängt einseitig an einem Lagerbock hinten (Seite zum Ständer); B- und C-Achse schneiden sich in der
    Rundtisch-Mitte oben (Drehpunkt = Nullpunkt)."""
    tt = SIM_TABLE_TOP
    zc = tt + 230.0
    m = _sim_base("LCNC-Cyclo F5-TT-BC – Schwenkwiege B/C", "F5-TT-BC", "XYZBC",
                  {"X": (-300.0, 300.0), "Y": (-250.0, 250.0), "Z": (-500.0, 0.0), "B": (-30.0, 110.0),
                   "C": (-36000.0, 36000.0)})
    cen = (0.0, 0.0, zc)
    m.table_axes = [TableAxis("B", (0.0, 1.0, 0.0), cen), TableAxis("C", (0.0, 0.0, 1.0), cen)]
    m.parts += [
        Part("Lagerbock hinten", "x", "box", (-130, 160, tt, 130, 230, zc + 70), _DARK, "work"),
        Part("Schwenkachse B", "tb", "cyl_y", (125, 65, 175), _ROT_B, "work", cen),
        Part("Wiege", "tb", "box", (-150, -150, zc - 150, 150, 125, zc - 100), _ROT_B, "work"),
        Part("Wangenplatte", "tb", "box", (-150, 105, zc - 150, 150, 135, zc + 60), _ROT_B, "work"),
        Part("Rundtisch-Gehäuse", "tb", "cyl_z", (-100, 115, -30, 115), _DARK, "work", cen),
        Part("Rundtisch C", "tc", "cyl_z", (-30, 105, 0, 105), _ROT_C, "work", cen),
        Part("Spannnut", "tc", "box", (-100, -5, zc - 2, 100, 5, zc - 0.5), (0.25, 0.30, 0.45), "work"),
    ]
    return m


SIM_PIVOT = 150.0   # Kopfmaschinen: Schwenkachse 150 mm über der Spindelnase


def sim_f5_kk_cb_g() -> Machine:
    """F5-KK-CB-G: Gabelkopf – C dreht den Kopf um Z, B schwenkt die Spindel in der Gabel (um −Y) – 5axiskins.

    Werkzeugachse = (−sin B·cos C, −sin B·sin C, cos B), Drehpunkt 150 mm über der Spindelnase (5axiskins
    ``pivot-length``). Die Linearachsen bewegen nur Tisch und Z-Schlitten; mit TCP (M428) gleicht die
    Kinematik den Schwenk aus. Nullpunkt: Tischmitte auf der Tischoberfläche (Unterseite des Rohteils)."""
    P = SIM_PIVOT
    m = _sim_base("LCNC-Cyclo F5-KK-CB-G – Gabelkopf C/B", "F5-KK-CB-G", "XYZBC",
                  {"X": (-300.0, 300.0), "Y": (-200.0, 200.0), "Z": (-500.0, 0.0), "B": (-110.0, 110.0),
                   "C": (-360.0, 360.0)}, spindle=False, work_origin=(0.0, 0.0, SIM_TABLE_TOP))
    m.pivot = (0.0, 0.0, P)
    m.head_axes = [HeadAxis("C", (0.0, 0.0, 1.0), (0.0, 0.0, P)), HeadAxis("B", (0.0, -1.0, 0.0), (0.0, 0.0, P))]
    m.parts += [
        Part("Kopfträger", "z", "box", (-130, -130, P + 210, 130, 360, 420), _HEAD, "tool"),
        Part("C-Gehäuse", "z", "cyl_z", (P + 170, 115, P + 210, 115), _DARK, "tool"),
        Part("Drehachse C", "hc", "cyl_z", (P + 120, 105, P + 170, 105), _ROT_C, "tool"),
        Part("Gabel links", "hc", "box", (-60, 98, P - 55, 60, 128, P + 120), _ROT_C, "tool"),
        Part("Gabel rechts", "hc", "box", (-60, -128, P - 55, 60, -98, P + 120), _ROT_C, "tool"),
        Part("Schwenkachse B", "hb", "cyl_y", (-98, 45, 98), _ROT_B, "tool", (0, 0, P)),
        Part("Spindelgehäuse", "hb", "cyl_z", (40, 72, P + 60, 72), (0.55, 0.55, 0.58), "tool"),
        Part("Spindelnase", "hb", "cyl_z", (0, 50, 40, 62), _DARK, "tool"),
    ]
    return m


def sim_f5_kt_bc() -> Machine:
    """F5-KT-BC: Schwenkkopf B (um −Y) und Rundtisch C – maxkins (immer TCP, nicht umschaltbar).

    Wie die Beispielmaschine max5 von LinuxCNC: der Kopf neigt das Werkzeug mit B+ nach +X
    (Werkzeugachse (−sin B, 0, cos B)), der Rundtisch dreht das Werkstück um Maschinen-X0 Y0
    (Werkstück = Rz(+C)·Maschine). Drehpunkt 150 mm über der Spindelnase (``maxkins.pivot-length``).
    Nullpunkt in der Rundtisch-Mitte oben."""
    P = SIM_PIVOT
    tt = SIM_TABLE_TOP
    top = tt + 90.0
    m = _sim_base("LCNC-Cyclo F5-KT-BC – Schwenkkopf B, Rundtisch C", "F5-KT-BC", "XYZBC",
                  {"X": (-300.0, 300.0), "Y": (-200.0, 200.0), "Z": (-500.0, 0.0), "B": (-95.0, 95.0),
                   "C": (-36000.0, 36000.0)}, spindle=False, always_tcp=True)
    m.pivot = (0.0, 0.0, P)
    m.head_axes = [HeadAxis("B", (0.0, -1.0, 0.0), (0.0, 0.0, P))]
    m.table_axes = [TableAxis("C", (0.0, 0.0, -1.0), (0.0, 0.0, top))]
    m.parts += [
        Part("Kopfträger", "z", "box", (-110, 130, P - 60, 110, 360, 520), _HEAD, "tool"),
        Part("B-Gehäuse", "z", "cyl_y", (95, 95, 130), _DARK, "tool", (0, 0, P)),
        Part("Schwenkachse B", "hb", "cyl_y", (70, 80, 95), _ROT_B, "tool", (0, 0, P)),
        Part("Schwenkplatte", "hb", "box", (-80, 55, 20, 80, 70, P + 70), _ROT_B, "tool"),
        Part("Spindelgehäuse", "hb", "cyl_z", (40, 72, P + 60, 72), (0.55, 0.55, 0.58), "tool"),
        Part("Spindelnase", "hb", "cyl_z", (0, 50, 40, 62), _DARK, "tool"),
        Part("Rundtisch-Gehäuse", "x", "box", (-170, -170, tt, 170, 170, tt + 60), _DARK, "work"),
        Part("Rundtisch C", "tc", "cyl_z", (60, 130, 90, 130), _ROT_C, "work", (0.0, 0.0, tt)),
        Part("Spannnut", "tc", "box", (-125, -6, top - 2, 125, 6, top - 0.5), (0.25, 0.30, 0.45), "work"),
    ]
    return m


MACHINES = {"xyzb": xyzb_fahrstaender, "mikron": mikron, "slayer1000": mikron,
            "f3": sim_f3, "f4_t_c": sim_f4_t_c, "f4_t_a": sim_f4_t_a,
            "f5_tt_ac": sim_f5_tt_ac, "f5_tt_bc": sim_f5_tt_bc,
            "f5_kk_cb_g": sim_f5_kk_cb_g, "f5_kt_bc": sim_f5_kt_bc}

# Maschinen mit der Kinematik cyclokins (Kopf- und Tischachsen beliebiger Lage)
from .sim5 import SIM5_MACHINES  # noqa: E402

MACHINES.update(SIM5_MACHINES)

# Drehbetrieb: Fräs-Dreh-Maschinen und Drehmaschinen
from .simturn import SIMTURN_MACHINES  # noqa: E402

MACHINES.update(SIMTURN_MACHINES)

# 6-Achs: zwei Kopfachsen + Rundtisch C (redundant, cyclokins)
from .sim6 import SIM6_MACHINES  # noqa: E402

MACHINES.update(SIM6_MACHINES)
