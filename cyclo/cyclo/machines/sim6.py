"""6-Achs-Simulationsmaschinen (Schritt 4 des Kinematik-Katalogs): zwei Kopfachsen + Rundtisch C.

Kopf und Tisch heißen im Katalog beide C. LinuxCNC kennt jeden Achsbuchstaben nur einmal, deshalb gilt hier:
der Rundtisch bleibt C, die Kopfachsen bekommen die freien Buchstaben A und B (die äußere Kopfachse B, die
innere A; beim Gabelkopf F6-KKT-CA-C heißt die Kopf-C-Achse B). Welche Achse welcher Buchstabe ist, steht in
der jeweiligen Maschine.

Sechs Achsen für fünf Freiheitsgrade sind redundant: ``Machine.orient`` lässt den Rundtisch stehen und stellt
mit dem Kopf an; nur wenn der Kopf die Lage allein nicht erreicht, dreht der Rundtisch so wenig wie möglich
mit. Die Kinematik ``cyclokins`` selbst ist nicht redundant – sie rechnet mit den programmierten Winkeln.

Maschinen mit ``-ZH`` (Z-Achse und Spindel waagerecht) sind kinematisch gleich wie ihre senkrechten
Geschwister; nur Aufbau und Ansicht (``view_rot``) entsprechen einem Horizontal-BAZ mit Planscheibe C.
``-H`` = Spindel liegt bei Kopfachsen 0 waagerecht (``tool_dir`` = +X): Werkzeuglängen sind dann 0, der
Bezugspunkt liegt 60 mm vor der Spindelnase (die Werkzeugkorrektur G43 wirkt ohne TCP nur in Z).
"""

from __future__ import annotations

import numpy as np

from . import (_DARK, _GREY, _HEAD, _LIGHT, _ROT_A, _ROT_B, _ROT_C, _SADDLE, SIM_TABLE_TOP, HeadAxis, Machine,
               Part, TableAxis, _sim_base)
from .sim5 import _S2, _SPINDLE, _fork_head, _rotary_table_c, _view

TOOL_OUT = 60.0   # -H: Bezugspunkt (Spitze eines 60 mm langen Werkzeugs, Länge 0 in der Tabelle) vor der Nase


def _lim(**rot) -> dict:
    lim = {"X": (-450.0, 450.0), "Y": (-300.0, 300.0), "Z": (-500.0, 0.0), "C": (-36000.0, 36000.0)}
    lim.update(rot)
    return lim


def _vertical(name: str, kind: str, limits: dict) -> Machine:
    """Kreuztisch-Fräse ohne Spindelkopf mit Rundtisch C (Nullpunkt = Rundtisch-Mitte oben)."""
    m = _sim_base(name, kind, "XYZABC", limits, spindle=False)
    _rotary_table_c(m, SIM_TABLE_TOP + 90.0)
    return m


# ------------------------------------------------------------------ Waagerechte Z-Achse (Planscheibe C)
ZH_CENTER = (0.0, -300.0, -560.0)   # Planscheibe C: Mitte der Spannfläche = Nullpunkt
# Ansicht von der Seite: Z nach rechts (Planscheibe links, Ständer rechts), Y nach oben
ZH_VIEW = ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))


def _horizontal(name: str, kind: str, limits: dict) -> Machine:
    """Horizontal-BAZ: Maschinen-Z waagerecht (zur Spindel hin +Z), Y senkrecht, Fahrständer fährt X/Y/Z.

    Vorn steht eine Planscheibe C (Drehachse ∥ Z), das Werkstück ist auf ihrer Spannfläche aufgespannt."""
    cx, cy, cz = ZH_CENTER
    m = Machine(name=name, axes="XYZABC", limits=limits, pivot=(0.0, 0.0, 0.0), rot_axis="", table_top=cz,
                kind=kind, view_center=(0.0, -150.0, -350.0), view_size=1700.0, tool_slide=True, view_rot=ZH_VIEW)
    c = ZH_CENTER
    m.table_axes = [TableAxis("C", (0.0, 0.0, 1.0), c)]
    yb = cy - 330.0
    m.parts += [
        Part("Bett", "base", "box", (-650, yb - 200, -1100, 650, yb, 800), _GREY),
        Part("Planscheiben-Gehäuse", "base", "box", (-210, yb, cz - 260, 210, cy + 210, cz - 60), _DARK, "work"),
        Part("Planscheibe C", "tc", "cyl_z", (-60, 190, 0, 190), _ROT_C, "work", c),
        Part("Spannnut", "tc", "box", (cx - 185, cy - 6, cz - 2, cx + 185, cy + 6, cz - 0.5), (0.25, 0.30, 0.45),
             "work"),
        Part("Ständer", "base", "box", (-500, yb, 850, 500, 700, 1100), _LIGHT),
        Part("Fahrständer", "z", "box", (-280, -300, 620, 280, 650, 850), _SADDLE, "tool"),
    ]
    return m


# ------------------------------------------------------------------ Köpfe
def _plate_b(m: Machine, P: float, link_parts: list, x0: float = 0.0):
    """Platten-Schwenkkopf B (um −Y) an einer Platte am Z-Schlitten, Drehpunkt (x0, 0, P) über dem Bezugspunkt."""
    carrier = "x" if m.tool_slide else "z"
    m.parts += [
        Part("Kopfträger", carrier, "box", (x0 - 120, 135, P - 70, x0 + 120, 330, P + 260), _HEAD, "tool"),
        Part("B-Gehäuse", carrier, "cyl_y", (100, 100, 135), _DARK, "tool", (x0, 0, P)),
        Part("Schwenkachse B", "hb", "cyl_y", (80, 90, 100), _ROT_B, "tool", (x0, 0, P)),
    ] + link_parts


def _head_bc45(m: Machine):
    """Platten-Schwenkkopf B (um −Y) + Nutationsachse C45 (LinuxCNC A, 45° zwischen +Y und Z).

    A 0° = Spindel senkrecht, A 180° = Spindel waagerecht nach vorn (Spitze nach −Y); B neigt nach ±X."""
    P, Q = 300.0, 150.0
    a = np.array((0.0, _S2, _S2))
    c = np.array((0.0, 0.0, Q))
    m.pivot = (0.0, 0.0, P)
    m.head_axes = [HeadAxis("B", (0.0, -1.0, 0.0), (0.0, 0.0, P)), HeadAxis("A", tuple(a), tuple(c))]
    _plate_b(m, P, [
        Part("Schwenkplatte", "hb", "box", (-85, 60, Q + 60, 85, 80, P + 80), _ROT_B, "tool"),
        _view("Nutationsgehäuse", "hb", c + 70 * a, c + 120 * a, 90, _DARK),
        _view("Nutationsachse C45 (A)", "ha", c + 30 * a, c + 70 * a, 85, _ROT_A),
        Part("Spindelträger", "ha", "box", (-75, -75, Q - 50, 75, 75, Q + 20), _ROT_A, "tool"),
        Part("Spindelgehäuse", "ha", "cyl_z", (40, 70, Q - 50, 70), _SPINDLE, "tool"),
        Part("Spindelnase", "ha", "cyl_z", (0, 50, 40, 62), _DARK, "tool"),
    ])


def _head_b45c45(m: Machine):
    """Doppel-Nutationskopf: B45 (Achse 45° zwischen +Y und Z) am Z-Schlitten, darin C45 (LinuxCNC A,
    bei B 0° 45° zwischen −Y und Z). B 0°/A 0° = Spindel senkrecht; A 180° allein = Spindel waagerecht
    nach hinten, B und A je 180° = Werkzeug zeigt nach oben."""
    P, Q = 330.0, 150.0
    b = np.array((0.0, _S2, _S2))
    a = np.array((0.0, -_S2, _S2))
    cb = np.array((0.0, 0.0, P))
    ca = np.array((0.0, 0.0, Q))
    m.pivot = (0.0, 0.0, P)
    m.head_axes = [HeadAxis("B", tuple(b), tuple(cb)), HeadAxis("A", tuple(a), tuple(ca))]
    carrier = "x" if m.tool_slide else "z"
    m.parts += [
        Part("Kopfträger", carrier, "box", (-130, 120, P + 40, 130, 330, P + 260), _HEAD, "tool"),
        _view("Nutationsgehäuse B45", carrier, cb + 70 * b, cb + 140 * b, 95, _DARK),
        _view("Nutationsachse B45", "hb", cb + 20 * b, cb + 70 * b, 90, _ROT_B),
        Part("Zwischengehäuse", "hb", "box", (-80, -80, Q + 70, 80, 80, P - 20), _ROT_B, "tool"),
        _view("Nutationsachse C45 (A)", "ha", ca + 30 * a, ca + 70 * a, 80, _ROT_A),
        Part("Spindelträger", "ha", "box", (-72, -72, Q - 50, 72, 72, Q + 20), _ROT_A, "tool"),
        Part("Spindelgehäuse", "ha", "cyl_z", (40, 68, Q - 50, 68), _SPINDLE, "tool"),
        Part("Spindelnase", "ha", "cyl_z", (0, 50, 40, 62), _DARK, "tool"),
    ]


def _head_bc90(m: Machine):
    """Kopf B (Platte, um −Y) → C 90° (LinuxCNC A, Achse ∥ Z), Winkelkopf mit waagerechter Spindel.

    Bei B 0°/A 0° liegt die Spindel waagerecht, das Werkzeug zeigt nach −X (``tool_dir`` +X); A dreht den
    Winkelkopf um seine senkrechte Achse (140 mm hinter der Werkzeugspitze), B 90° stellt das Werkzeug senkrecht.
    Bezugspunkt = Spitze eines 60 mm langen Werkzeugs (Werkzeuglängen 0)."""
    T = TOOL_OUT
    D = T + 80.0             # A-Achse (Mitte Winkelkopf) hinter der Werkzeugspitze
    P, Q = 330.0, 150.0      # B-Drehpunkt, Oberkante Winkelkopf über dem Bezugspunkt
    m.pivot = (D, 0.0, P)
    m.tool_dir = (1.0, 0.0, 0.0)
    m.head_axes = [HeadAxis("B", (0.0, -1.0, 0.0), (D, 0.0, P)), HeadAxis("A", (0.0, 0.0, 1.0), (D, 0.0, 0.0))]
    _plate_b(m, P, [
        Part("Schwenkplatte", "hb", "box", (D - 85, 60, Q + 50, D + 85, 80, P + 80), _ROT_B, "tool"),
        Part("A-Gehäuse", "hb", "cyl_z", (Q + 20, 85, Q + 50, 85), _DARK, "tool", (D, 0.0, 0.0)),
        Part("Drehachse C90 (A)", "ha", "cyl_z", (Q, 80, Q + 20, 80), _ROT_A, "tool", (D, 0.0, 0.0)),
        Part("Winkelkopf", "ha", "cyl_z", (-50, 55, Q, 55), _ROT_A, "tool", (D, 0.0, 0.0)),
        Part("Spindelgehäuse", "ha", "cyl_x", (T + 30, 42, D - 40), _SPINDLE, "tool"),
        Part("Spindelnase", "ha", "cyl_x", (T, 35, T + 30), _DARK, "tool"),
    ], x0=D)


# ------------------------------------------------------------------ Maschinen
def sim_f6_kkt_bc45_c() -> Machine:
    """F6-KKT-BC45-C: Platten-Schwenkkopf B + Nutationsachse C45 (LinuxCNC A) und Rundtisch C."""
    m = _vertical("LCNC-Cyclo F6-KKT-BC45-C – Plattenkopf B + C45 (A), Rundtisch C", "F6-KKT-BC45-C",
                  _lim(B=(-100.0, 100.0), A=(-200.0, 200.0)))
    _head_bc45(m)
    return m


def sim_f6_kkt_b45c45_c() -> Machine:
    """F6-KKT-B45C45-C: Doppel-Nutationskopf B45 → C45 (LinuxCNC A) und Rundtisch C."""
    m = _vertical("LCNC-Cyclo F6-KKT-B45C45-C – Doppel-Nutationskopf B45/C45 (A), Rundtisch C",
                  "F6-KKT-B45C45-C", _lim(B=(-200.0, 200.0), A=(-200.0, 200.0)))
    _head_b45c45(m)
    return m


def sim_f6_kkt_b45c45_c_zh() -> Machine:
    """F6-KKT-B45C45-C-ZH: Doppel-Nutationskopf an waagerechter Z-Achse (Spindel nach vorn), Planscheibe C."""
    m = _horizontal("LCNC-Cyclo F6-KKT-B45C45-C-ZH – Doppel-Nutationskopf, Z waagerecht, Planscheibe C",
                    "F6-KKT-B45C45-C-ZH",
                    {"X": (-450.0, 450.0), "Y": (-600.0, 0.0), "Z": (-800.0, 0.0), "A": (-200.0, 200.0),
                     "B": (-200.0, 200.0), "C": (-36000.0, 36000.0)})
    _head_b45c45(m)
    return m


def sim_f6_kkt_bc_c_zh() -> Machine:
    """F6-KKT-BC-C-ZH: Kopf B → C 90° (LinuxCNC A) an waagerechter Z-Achse, Spindel waagerecht, Planscheibe C."""
    m = _horizontal("LCNC-Cyclo F6-KKT-BC-C-ZH – Kopf B/C90 (A), Z waagerecht, Planscheibe C", "F6-KKT-BC-C-ZH",
                    {"X": (-500.0, 500.0), "Y": (-600.0, 0.0), "Z": (-800.0, 0.0), "A": (-200.0, 200.0),
                     "B": (-110.0, 110.0), "C": (-36000.0, 36000.0)})
    _head_bc90(m)
    return m


def sim_f6_kkt_bc_c_h() -> Machine:
    """F6-KKT-BC-C-H: Platten-Schwenkkopf B + C 90° (LinuxCNC A), Spindel waagerecht, Rundtisch C."""
    m = _vertical("LCNC-Cyclo F6-KKT-BC-C-H – Plattenkopf B + C90 (A), Spindel waagerecht, Rundtisch C",
                  "F6-KKT-BC-C-H", _lim(B=(-110.0, 110.0), A=(-200.0, 200.0), X=(-500.0, 500.0), Z=(-800.0, 0.0)))
    _head_bc90(m)
    m.view_size = 1600.0
    return m


def sim_f6_kkt_ca_c() -> Machine:
    """F6-KKT-CA-C: Gabelkopf C/A und Rundtisch C – die Kopf-C-Achse heißt in LinuxCNC B."""
    m = _vertical("LCNC-Cyclo F6-KKT-CA-C – Gabelkopf C (B) / A, Rundtisch C", "F6-KKT-CA-C",
                  _lim(B=(-360.0, 360.0), A=(-110.0, 110.0)))
    tbl = len(m.parts)
    _fork_head(m, "A", (1.0, 0.0, 0.0))
    m.head_axes[0].name = "B"
    for p in m.parts[tbl:]:
        if p.link == "hc":
            p.link = "hb"
        if p.name == "Drehachse C":
            p.name = "Kopfdrehachse C (B)"
    return m


SIM6_MACHINES = {
    "f6_kkt_bc45_c": sim_f6_kkt_bc45_c,
    "f6_kkt_b45c45_c": sim_f6_kkt_b45c45_c,
    "f6_kkt_b45c45_c_zh": sim_f6_kkt_b45c45_c_zh,
    "f6_kkt_bc_c_zh": sim_f6_kkt_bc_c_zh,
    "f6_kkt_bc_c_h": sim_f6_kkt_bc_c_h,
    "f6_kkt_ca_c": sim_f6_kkt_ca_c,
}
