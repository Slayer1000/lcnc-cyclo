"""Maschinenbeschreibungen (Kinematikkette + Geometrie).

Eine Beschreibung dient drei Zwecken:
  * 3D-Modell für LinuxCNC/vismach (configs/sim/cyclo/*/machine_gui.py)
  * Maschinenansicht in der Simulation von LCNC-Cyclo
  * Arbeitsraum- und Kollisionsprüfung (DCM-ähnlich)

Koordinaten: Maschinenkoordinaten der Spindelnase bei Gelenkstellung 0.
Jedes Bauteil hängt an einem Glied der Kette:
    "base"  fest,  "y"/"x"  Werkstückseite (Schlitten bewegen sich gegenläufig),
    "z"  Werkzeugseite,  "b"  Schwenkkopf (dreht um die Pivot-Achse).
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

    @property
    def pivot_length(self) -> float:
        return self.pivot[2]

    def orient(self, normal) -> dict:
        """Drehachsstellung, mit der die Werkzeugachse auf ``normal`` steht (wie G53.1 der Kinematik).

        Schwenkkopf um Y: Werkzeugachse (Spitze -> Halter) = (-s sin B, 0, cos B).
        """
        import math

        nx, ny, nz = normal
        if abs(ny) > 1e-6 * max(1.0, math.sqrt(nx * nx + ny * ny + nz * nz)):
            raise ValueError("Die Ebenennormale ist mit der B-Achse nicht erreichbar (Y-Anteil)")
        s = -1.0 if self.b_direction < 0 else 1.0
        b = s * math.degrees(math.atan2(-nx, nz))
        lo, hi = self.limits.get("B", (-360.0, 360.0))
        if not lo - 1e-9 <= b <= hi + 1e-9:
            raise ValueError(f"B{b:.3f} außerhalb des Verfahrbereichs")
        return {"B": b}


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
        mp("Z-Kopf", "z", "haas_vf_3_z_axis_head_v2", (0.90, 0.62, 0.45), "tool", (0, 0, 0)),
        mp("Grundplatte Z", "z", "grundplatte_z", (0.86, 0.70, 0.40), "tool", (0, 0, 0)),
        mp("Zwischenstück", "z", "zwischenstueck", (0.86, 0.70, 0.40), "tool", (0, 0, 0)),
        mp("Drehachse B", "z", "achse_micron", (0.30, 0.32, 0.36), "tool", (0, 0, 0)),
        mp("Flanschplatte", "b", "flanschplatte", (0.95, 0.62, 0.15), "tool", (0, 0, 0)),
        mp("Spindelkopf", "b", "spindelkopf", (0.72, 0.73, 0.76), "tool", (0, 0, 0)),
    ]
    return m


MACHINES = {"xyzb": xyzb_fahrstaender, "mikron": mikron, "slayer1000": mikron}
