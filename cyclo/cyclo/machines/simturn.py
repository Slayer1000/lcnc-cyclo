"""Simulationsmaschinen mit Drehbetrieb (Schritt 3 des Kinematik-Katalogs).

Fräs-Dreh-Maschinen ``FD5-…``: wie die 5-Achs-Fräsen gleicher Kinematik, der Rundtisch C kann zusätzlich als
Drehspindel laufen (``Machine.turn_axis``). Gedreht wird mit Drehmeißeln (Werkzeugtyp ``turn``/``turn_in``)
in der Frässpindel; die Abtragssimulation dreht das Werkstück dann um die C-Achse.

Drehmaschinen ``D4-…`` und ``FD5-KT-BC-L``: Spindelachse = Maschinen-Z (waagerecht), X = Radius (in der Ansicht
nach oben, ``Machine.view_rot``), das Werkstück steht im Futter, Revolver bzw. Fräskopf fahren
(``Machine.tool_slide``). Das Werkzeug zeigt bei Kopfachsen 0 nach −X (``Machine.tool_dir`` = +X).
Werkzeuglängen sind bei diesen Maschinen 0 (Spitze = Bezugspunkt): die Kinematiken rechnen die Werkzeuglänge
nur entlang Z.
"""

from __future__ import annotations

from . import (_DARK, _GREY, _HEAD, _LIGHT, _ROT_B, _ROT_C, _SADDLE, HeadAxis, Machine, Part, TableAxis,
               sim_f5_kt_bc, sim_f5_tt_ac, sim_f5_tt_bc)
from .sim5 import sim_f5_kt_ac, sim_f5_kt_b45c, sim_f5_tt_b45c

# Ansicht der Drehmaschinen: Z nach rechts, X nach oben, Y nach hinten (Blick wie auf eine Schrägbettmaschine)
LATHE_VIEW = ((0.0, 0.0, 1.0), (0.0, -1.0, 0.0), (1.0, 0.0, 0.0))
_JAW = (0.72, 0.42, 0.36)


def _fd5(base, kind: str, title: str) -> Machine:
    m = base()
    m.kind = kind
    m.name = f"LCNC-Cyclo {kind} – {title}"
    m.turn_axis = "C"
    return m


def sim_fd5_kt_ac() -> Machine:
    return _fd5(sim_f5_kt_ac, "FD5-KT-AC", "Schwenkkopf A, Drehtisch C")


def sim_fd5_kt_bc() -> Machine:
    return _fd5(sim_f5_kt_bc, "FD5-KT-BC", "Schwenkkopf B, Drehtisch C")


def sim_fd5_kt_b45c() -> Machine:
    return _fd5(sim_f5_kt_b45c, "FD5-KT-B45C", "Nutationskopf, Drehtisch C")


def sim_fd5_tt_ac() -> Machine:
    return _fd5(sim_f5_tt_ac, "FD5-TT-AC", "Schwenkbrücke A, Drehtisch C")


def sim_fd5_tt_bc() -> Machine:
    return _fd5(sim_f5_tt_bc, "FD5-TT-BC", "Schwenkwiege B, Drehtisch C")


def sim_fd5_tt_b45c() -> Machine:
    return _fd5(sim_f5_tt_b45c, "FD5-TT-B45C", "Nutationstisch B45, Drehtisch C")


# ------------------------------------------------------------------ Drehmaschinen (Spindel ∥ Z)
CHUCK = -90.0   # Spannfläche des Futters (Maschinen-Z); Nullpunkt = Mitte der Planfläche des Teils bei Z 0


def _lathe(name: str, kind: str, axes: str, limits: dict) -> Machine:
    """Bett, Spindelstock mit Spindel C und Vierbackenfutter, Bettschlitten (Z)."""
    m = Machine(name=name, axes=axes, limits=limits, pivot=(0.0, 0.0, 0.0), rot_axis="", table_top=-250.0,
                kind=kind, view_center=(60.0, 0.0, -30.0), view_size=800.0, work_origin=(0.0, 0.0, 0.0),
                tool_dir=(1.0, 0.0, 0.0), tool_slide=True, turn_axis="C", view_rot=LATHE_VIEW)
    m.table_axes = [TableAxis("C", (0.0, 0.0, 1.0), (0.0, 0.0, 0.0))]
    c = CHUCK
    m.parts += [
        Part("Bett", "base", "box", (-420, -260, -480, -250, 260, 420), _GREY),
        Part("Spindelstock", "base", "box", (-250, -170, -480, 170, 170, c - 70), _LIGHT, "work"),
        Part("Spindel C", "tc", "cyl_z", (c - 70, 95, c - 30, 95), _ROT_C, "work"),
        Part("Futter", "tc", "cyl_z", (c - 30, 82, c, 82), (0.60, 0.60, 0.62), "work"),
        # Backen greifen das Teil auf 20 mm Länge (Ø 50); gedreht werden darf bis Z −60
        Part("Backe +X", "tc", "box", (26, -9, c, 44, 9, c + 20), _JAW, "work"),
        Part("Backe −X", "tc", "box", (-44, -9, c, -26, 9, c + 20), _JAW, "work"),
        Part("Backe +Y", "tc", "box", (-9, 26, c, 9, 44, c + 20), _JAW, "work"),
        Part("Backe −Y", "tc", "box", (-9, -44, c, 9, -26, c + 20), _JAW, "work"),
        Part("Bettschlitten", "z", "box", (-250, -210, 20, -200, 210, 200), _SADDLE),
        Part("Schlittenständer", "z", "box", (-200, -230, 60, 480, -170, 170), _SADDLE),
    ]
    return m


def _turret(m: Machine):
    """Scheibenrevolver über der Drehmitte (Achse ∥ Z), Werkzeuge radial nach −X; Spitze bei Gelenk 0 im Ursprung."""
    m.parts += [
        Part("Querschlitten", "x", "box", (230, -170, 70, 420, 90, 150), _SADDLE, "tool"),
        Part("Revolver", "x", "cyl_z", (10, 110, 70, 110), _HEAD, "tool", (180.0, 0.0, 0.0)),
        Part("Werkzeughalter", "x", "box", (60, -22, -10, 80, 22, 40), _DARK, "tool"),
    ]


def sim_d4_r_xyzc() -> Machine:
    """D4-R-XYZC: Drehmaschine mit Revolver (X, Y, Z) und positionierbarer Spindel C (angetriebene Werkzeuge)."""
    m = _lathe("LCNC-Cyclo D4-R-XYZC – Drehmaschine mit Revolver, Y und C", "D4-R-XYZC", "XYZC",
               {"X": (-30.0, 220.0), "Y": (-60.0, 60.0), "Z": (-160.0, 150.0), "C": (-36000.0, 36000.0)})
    _turret(m)
    return m


def sim_d4_r_xzc() -> Machine:
    """D4-R-XZC: wie D4-R-XYZC ohne Y-Achse."""
    m = _lathe("LCNC-Cyclo D4-R-XZC – Drehmaschine mit Revolver und C", "D4-R-XZC", "XZC",
               {"X": (-30.0, 220.0), "Z": (-160.0, 150.0), "C": (-36000.0, 36000.0)})
    _turret(m)
    return m


# FD5-KT-BC-L: Bezugspunkt = Werkzeugspitze eines 60 mm langen Werkzeugs (Länge 0 in der Werkzeugtabelle),
# Spindelnase 60 mm darüber, B-Achse 150 mm über der Spindelnase (in +X)
TOOL_OUT = 60.0
HEAD_L = TOOL_OUT + 150.0


def sim_fd5_kt_bc_l() -> Machine:
    """FD5-KT-BC-L: Dreh-Fräs-Zentrum – Fräskopf B (um Y) über einer liegenden Drehspindel C (∥ Z).

    B 0° = Werkzeug radial (nach −X), B −90° = Werkzeug axial auf die Planseite (nach −Z)."""
    m = _lathe("LCNC-Cyclo FD5-KT-BC-L – Fräskopf B, liegende Drehspindel C", "FD5-KT-BC-L", "XYZBC",
               {"X": (-30.0, 300.0), "Y": (-80.0, 80.0), "Z": (-160.0, 220.0), "B": (-110.0, 110.0),
                "C": (-36000.0, 36000.0)})
    P = HEAD_L
    m.pivot = (P, 0.0, 0.0)
    m.head_axes = [HeadAxis("B", (0.0, 1.0, 0.0), (P, 0.0, 0.0))]
    m.parts += [
        Part("Querschlitten", "x", "box", (P + 120, -170, -60, P + 360, 110, 60), _SADDLE, "tool"),
        Part("B-Gehäuse", "x", "cyl_y", (95, 95, 130), _DARK, "tool", (P, 0.0, 0.0)),
        Part("Schwenkachse B", "hb", "cyl_y", (70, 80, 95), _ROT_B, "tool", (P, 0.0, 0.0)),
        Part("Schwenkplatte", "hb", "box", (TOOL_OUT + 20, 55, -80, P + 70, 70, 80), _ROT_B, "tool"),
        Part("Spindelgehäuse", "hb", "cyl_x", (TOOL_OUT + 40, 70, P + 60), (0.55, 0.55, 0.58), "tool"),
        Part("Spindelnase", "hb", "cyl_x", (TOOL_OUT, 50, TOOL_OUT + 40), _DARK, "tool"),
    ]
    return m


SIMTURN_MACHINES = {
    "d4_r_xyzc": sim_d4_r_xyzc,
    "d4_r_xzc": sim_d4_r_xzc,
    "fd5_kt_ac": sim_fd5_kt_ac,
    "fd5_kt_bc": sim_fd5_kt_bc,
    "fd5_kt_b45c": sim_fd5_kt_b45c,
    "fd5_kt_bc_l": sim_fd5_kt_bc_l,
    "fd5_tt_ac": sim_fd5_tt_ac,
    "fd5_tt_bc": sim_fd5_tt_bc,
    "fd5_tt_b45c": sim_fd5_tt_b45c,
}
