"""Maschinenbeschreibungen (Kinematikkette + Geometrie).

Eine Beschreibung dient drei Zwecken:
  * 3D-Modell für LinuxCNC/vismach (configs/sim/tnc/*/machine_gui.py)
  * Maschinenansicht in der Simulation der TNC-Oberfläche
  * Arbeitsraum- und Kollisionsprüfung (DCM-ähnlich)

Koordinaten: Maschinenkoordinaten der Spindelnase bei Gelenkstellung 0.
Jedes Bauteil hängt an einem Glied der Kette:
    "base"  fest,  "y"/"x"  Werkstückseite (Schlitten bewegen sich gegenläufig),
    "z"  Werkzeugseite,  "b"  Schwenkkopf (dreht um die Pivot-Achse).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Part:
    name: str
    link: str  # base | y | x | z | b | tool
    shape: str  # box | cyl_z | cyl_y | cyl_x
    dims: tuple  # box: (x1,y1,z1,x2,y2,z2); cyl_z: (z1, r1, z2, r2); cyl_y/x: (a1, r, a2) um Ursprung
    color: tuple = (0.7, 0.7, 0.7)
    side: str = "machine"  # workpiece-seitig ("work") oder werkzeugseitig ("tool") für Kollision
    origin: tuple = (0.0, 0.0, 0.0)  # Lage von Zylindern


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
        name="linuxcncTNC 4-Achs XYZ+B Schwenkkopf",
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


MACHINES = {"xyzb": xyzb_fahrstaender}
