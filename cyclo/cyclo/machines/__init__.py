"""Maschinenbeschreibungen (Kinematikkette + Geometrie).

Eine Beschreibung dient drei Zwecken:
  * 3D-Modell für LinuxCNC/vismach (configs/sim/cyclo/*/machine_gui.py)
  * Maschinenansicht in der Simulation von LCNC-Cyclo
  * Arbeitsraum- und Kollisionsprüfung (DCM-ähnlich)

Koordinaten: Maschinenkoordinaten der Spindelnase bei Gelenkstellung 0.
Jedes Bauteil hängt an einem Glied der Kette:
    "base"  fest,  "y"/"x"  Werkstückseite (Schlitten bewegen sich gegenläufig),
    "z"  Werkzeugseite,  "b"  Schwenkkopf (dreht um die Pivot-Achse),
    "ta"/"tb"/"tc"  Drehachse im Tisch (dreht mit allen Tischachsen bis einschließlich dieser),
    "work"  Werkstück (dreht mit allen Tischachsen; ohne Tischachsen wie "x").

Tisch-Drehachsen (``Machine.table_axes``, Reihenfolge vom Tisch zum Werkstück, z. B. A dann C):
Drehung um ``vec`` (rechte Hand) um den Punkt ``center``. Das entspricht xyzac-/xyzbc-trt-kins mit
``conventional-directions = 0``: Gelenk = R(A)·R(C)·Werkstückpunkt (um den Drehpunkt).
Der Werkstück-Nullpunkt (G54) der Simulationsmaschinen liegt im Drehpunkt (``work_origin``).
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

    @property
    def pivot_length(self) -> float:
        return self.pivot[2]

    @property
    def head_b(self) -> bool:
        """Schwenkkopf B vorhanden (B ist keine Tischachse)."""
        return "B" in self.axes and self.rot_axis == "Y" and not any(t.name == "B" for t in self.table_axes)

    # ---------------------------------------------------------------- Tischkinematik
    def table_transform(self, j: dict, upto: str | None = None):
        """(R, t) der Tischdrehachsen bis einschließlich ``upto`` (None = alle) bei Gelenkstellung j.

        Ein Punkt q des Glieds liegt bei Gelenk 0 an q, gedreht an R·q + t (vor der X/Y-Verschiebung)."""
        chain = []
        for ax in self.table_axes:
            chain.append(ax)
            if upto is not None and ax.name == upto.upper():
                break
        R, t = np.eye(3), np.zeros(3)
        for ax in reversed(chain):       # innerste Achse zuerst
            Ra = rot_matrix(ax.vec, float(j.get(ax.name, 0.0) or 0.0))
            c = np.asarray(ax.center, dtype=float)
            R, t = Ra @ R, Ra @ t + c - Ra @ c
        return R, t

    def tool_axis(self, j: dict) -> np.ndarray:
        """Werkzeugachse (Spitze -> Halter) im Maschinenraum."""
        import math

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

    def tip_joints(self, q, datum, tcp: bool = False) -> np.ndarray:
        """Programmpunkt q = (x, y, z, a, b, c) -> Lage der Werkzeugspitze in Maschinenkoordinaten.

        Tischachsen mit TCP (M428, trt-kins): Programm = Werkstückkoordinaten, die Kinematik dreht sie mit.
        Ohne TCP (Identität/trivkins): Programm + Nullpunkt = Gelenke."""
        p = np.asarray(q[:3], dtype=float) + np.asarray(datum, dtype=float)
        if not (self.table_axes and tcp):
            return p
        j = {"A": q[3] if len(q) > 3 else 0.0, "B": q[4] if len(q) > 4 else 0.0, "C": q[5] if len(q) > 5 else 0.0}
        R, t = self.table_transform(j)
        return R @ p + t

    def joints_for(self, q, datum, tool_len: float = 0.0, tcp: bool = False) -> dict:
        """Gelenkstellung (X Y Z A B C, Z = Spindelnase) für Programmpunkt q."""
        m = self.tip_joints(q, datum, tcp)
        return {"X": float(m[0]), "Y": float(m[1]), "Z": float(m[2] + tool_len),
                "A": float(q[3]) if len(q) > 3 else 0.0, "B": float(q[4]) if len(q) > 4 else 0.0,
                "C": float(q[5]) if len(q) > 5 else 0.0}

    def work_frame(self, q, datum, tcp: bool = False):
        """(Spitze, Werkzeugachse) im Werkstück (ungedreht, relativ zum Nullpunkt) für Programmpunkt q."""
        j = {"A": q[3] if len(q) > 3 else 0.0, "B": q[4] if len(q) > 4 else 0.0, "C": q[5] if len(q) > 5 else 0.0}
        u = self.tool_axis(j)
        if not self.table_axes:
            return np.asarray(q[:3], dtype=float), u
        R, t = self.table_transform(j)
        m = self.tip_joints(q, datum, tcp)
        p = R.T @ (m - t) - np.asarray(datum, dtype=float)
        return p, R.T @ u

    def orient(self, normal) -> dict:
        """Drehachsstellung, mit der die Werkzeugachse auf ``normal`` steht (wie G53.1 der Kinematik).

        Schwenkkopf um Y: Werkzeugachse (Spitze -> Halter) = (-s sin B, 0, cos B).
        Tischachsen: Werkzeugachse im Werkstück = R(Tisch)ᵀ·Z.
        """
        import math

        if self.table_axes:
            return self._orient_table(normal)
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


def _sim_base(name: str, kind: str, axes: str, limits: dict, **kw) -> Machine:
    """Kreuztisch-Fräse ohne Drehachsen: Bett, Ständer, Y-Sattel, X-Tisch, Z-Schlitten mit Spindel."""
    tt = SIM_TABLE_TOP
    m = Machine(name=name, axes=axes, limits=limits, pivot=(0.0, 0.0, 0.0), rot_axis="", table_top=tt,
                kind=kind, view_center=(0.0, 100.0, -320.0), view_size=1350.0, **kw)
    m.parts += [
        Part("Bett", "base", "box", (-700, -450, tt - 420, 700, 520, tt - 250), _GREY),
        Part("Ständer", "base", "box", (-330, 520, tt - 420, 330, 860, 650), _LIGHT),
        Part("Y-Sattel", "y", "box", (-420, -260, tt - 250, 420, 260, tt - 120), _SADDLE, "work"),
        Part("X-Tisch", "x", "box", (-560, -230, tt - 120, 560, 230, tt), _TABLE, "work"),
        Part("Z-Schlitten", "z", "box", (-240, 360, 120, 240, 520, 900), _HEAD, "tool"),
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


MACHINES = {"xyzb": xyzb_fahrstaender, "mikron": mikron, "slayer1000": mikron,
            "f3": sim_f3, "f4_t_c": sim_f4_t_c, "f4_t_a": sim_f4_t_a,
            "f5_tt_ac": sim_f5_tt_ac, "f5_tt_bc": sim_f5_tt_bc}
