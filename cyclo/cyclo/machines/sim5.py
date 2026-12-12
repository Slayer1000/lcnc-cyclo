"""Simulationsmaschinen mit eigener Kinematik ``cyclokins`` (Schritt 2 des Kinematik-Katalogs).

Alle Maschinen bauen auf der Kreuztisch-Fräse ``_sim_base`` auf (Spindelnase bei Gelenk 0 im Ursprung,
Tisch 450 mm darunter). Kopfachsen: Drehpunkt ``SIM_PIVOT`` = 150 mm über der Spindelnase.
Die LinuxCNC-Konfigurationen bekommen ihre Geometrie aus ``Machine.cyclokins_params`` – Modell und
Kinematik können so nicht auseinanderlaufen.

Bauteile für die Kollisionsprüfung sind Quader und achsparallele Zylinder im Glied-System (``side`` "tool"
bzw. "work"); schräg liegende Gehäuse (45°-Nutation) sind nur Ansicht (Netz, ``side`` "machine").
"""

from __future__ import annotations

import math

import numpy as np

from . import (_DARK, _HEAD, _ROT_A, _ROT_B, _ROT_C, SIM_PIVOT, SIM_TABLE_TOP, HeadAxis, Machine, Part,
               TableAxis, TriPart, _sim_base)

_S2 = 1.0 / math.sqrt(2.0)
_SPINDLE = (0.55, 0.55, 0.58)
_GROOVE = (0.25, 0.30, 0.45)


def _cyl_tris(p0, p1, r: float, n: int = 24) -> np.ndarray:
    """Geschlossener Zylinder von p0 nach p1 mit Radius r als Dreiecke."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    a = p1 - p0
    a = a / np.linalg.norm(a)
    u = np.cross(a, (1.0, 0.0, 0.0) if abs(a[0]) < 0.9 else (0.0, 1.0, 0.0))
    u /= np.linalg.norm(u)
    v = np.cross(a, u)
    ring = [r * (math.cos(2 * math.pi * k / n) * u + math.sin(2 * math.pi * k / n) * v) for k in range(n)]
    tris = []
    for k in range(n):
        q0, q1 = ring[k], ring[(k + 1) % n]
        tris += [(p0 + q0, p0 + q1, p1 + q1), (p0 + q0, p1 + q1, p1 + q0),
                 (p0, p0 + q1, p0 + q0), (p1, p1 + q0, p1 + q1)]
    return np.array(tris, dtype=float)


def _view(name, link, p0, p1, r, color) -> TriPart:
    """Schräges Gehäuse (nur Ansicht, keine Kollisionsprüfung)."""
    return TriPart(name, link, _cyl_tris(p0, p1, r), color, side="machine")


def _spindle(link: str) -> list:
    P = SIM_PIVOT
    return [Part("Spindelgehäuse", link, "cyl_z", (40, 72, P + 60, 72), _SPINDLE, "tool"),
            Part("Spindelnase", link, "cyl_z", (0, 50, 40, 62), _DARK, "tool")]


def _rotary_table_c(m: Machine, top: float, vec=(0.0, 0.0, 1.0)):
    """Rundtisch C (Ø 260) in der Tischmitte, Oberseite bei ``top``."""
    tt = SIM_TABLE_TOP
    m.table_axes.append(TableAxis("C", vec, (0.0, 0.0, top)))
    m.parts += [
        Part("Rundtisch-Gehäuse", "x", "box", (-170, -170, tt, 170, 170, top - 30), _DARK, "work"),
        Part("Rundtisch C", "tc", "cyl_z", (top - 30 - tt, 130, top - tt, 130), _ROT_C, "work", (0.0, 0.0, tt)),
        Part("Spannnut", "tc", "box", (-125, -6, top - 2, 125, 6, top - 0.5), _GROOVE, "work"),
    ]


def _limits(**rot) -> dict:
    lim = {"X": (-300.0, 300.0), "Y": (-250.0, 250.0), "Z": (-500.0, 0.0)}
    lim.update(rot)
    return lim


# ------------------------------------------------------------------ Köpfe
def sim_f4_k_a() -> Machine:
    """F4-K-A: Schwenkkopf A (Spindel schwenkt um X, ±100°) an einer 3-Achs-Fräse.

    Werkzeugachse (Spitze -> Halter) = (0, −sin A, cos A): A+ neigt das Werkzeug nach vorn (Spitze zum Ständer
    hin). Nullpunkt: Tischmitte auf der Tischoberfläche."""
    P = SIM_PIVOT
    m = _sim_base("LCNC-Cyclo F4-K-A – Schwenkkopf A", "F4-K-A", "XYZA", _limits(A=(-100.0, 100.0)),
                  spindle=False, work_origin=(0.0, 0.0, SIM_TABLE_TOP))
    m.pivot = (0.0, 0.0, P)
    m.head_axes = [HeadAxis("A", (1.0, 0.0, 0.0), (0.0, 0.0, P))]
    m.parts += [
        Part("Kopfträger", "z", "box", (-150, 120, P - 60, 150, 360, 520), _HEAD, "tool"),
        Part("Lager A links", "z", "box", (-150, -60, P - 60, -100, 120, P + 60), _HEAD, "tool"),
        Part("Lager A rechts", "z", "box", (100, -60, P - 60, 150, 120, P + 60), _HEAD, "tool"),
        Part("Schwenkachse A", "ha", "cyl_x", (-100, 45, 100), _ROT_A, "tool", (0, 0, P)),
    ] + _spindle("ha")
    return m


def _fork_head(m: Machine, second: str, vec2, off=(0.0, 0.0)):
    """Kopf C (um Z) mit innerer Achse ``second`` (Richtung vec2) – Gabel- oder einseitiger Kopf.

    off = Versatz der inneren Achse (x, y) gegenüber der Spindelachse (einseitiger Kopf)."""
    P = SIM_PIVOT
    m.pivot = (0.0, 0.0, P)
    pt2 = (off[0], off[1], P)
    m.head_axes = [HeadAxis("C", (0.0, 0.0, 1.0), (0.0, 0.0, P)), HeadAxis(second, vec2, pt2)]
    link2 = "h" + second.lower()
    m.parts += [
        Part("Kopfträger", "z", "box", (-130, -130, P + 210, 130, 360, 420), _HEAD, "tool"),
        Part("C-Gehäuse", "z", "cyl_z", (P + 170, 115, P + 210, 115), _DARK, "tool"),
        Part("Drehachse C", "hc", "cyl_z", (P + 120, 105, P + 170, 105), _ROT_C, "tool"),
    ]
    col = _ROT_A if second == "A" else _ROT_B
    along_x = abs(vec2[0]) > 0.5
    if off == (0.0, 0.0):      # Gabel: Arme auf beiden Seiten
        for nm, s in (("links", 1.0), ("rechts", -1.0)):
            box = (s * 98, -60, P - 55, s * 128, 60, P + 120) if along_x else (-60, s * 98, P - 55, 60, s * 128, P + 120)
            box = (min(box[0], box[3]), min(box[1], box[4]), box[2], max(box[0], box[3]), max(box[1], box[4]), box[5])
            m.parts.append(Part(f"Gabel {nm}", "hc", "box", box, _ROT_C, "tool"))
        shaft = Part(f"Schwenkachse {second}", link2, "cyl_x" if along_x else "cyl_y", (-98, 45, 98), col, "tool",
                     pt2)
        m.parts.append(shaft)
    else:                      # einseitig: Arm nur auf der Seite des Versatzes, Spindel hängt daneben
        if along_x:   # Achse ∥ X, Versatz in Y
            sy = 1.0 if off[1] >= 0 else -1.0
            arm = (-60, off[1] + sy * 30, P - 55, 60, off[1] + sy * 140, P + 120)
            sh = (-60, 50, 60)
        else:         # Achse ∥ Y, Versatz in X
            sx = 1.0 if off[0] >= 0 else -1.0
            arm = (off[0] + sx * 30, -60, P - 55, off[0] + sx * 140, 60, P + 120)
            sh = (-60, 50, 60)
        arm = (min(arm[0], arm[3]), min(arm[1], arm[4]), arm[2], max(arm[0], arm[3]), max(arm[1], arm[4]), arm[5])
        m.parts += [
            Part("Schwenkarm", "hc", "box", arm, _ROT_C, "tool"),
            Part(f"Schwenkachse {second}", link2, "cyl_x" if along_x else "cyl_y", sh, col, "tool", pt2),
            Part("Spindelträger", link2, "box",
                 (min(0, off[0]) - 75, min(0, off[1]) - 75, P - 50, max(0, off[0]) + 75, max(0, off[1]) + 75, P + 50),
                 col, "tool"),
        ]
    m.parts += _spindle(link2)


def sim_f5_kk_ca_g() -> Machine:
    """F5-KK-CA-G: Gabelkopf C/A – C dreht den Kopf um Z, A schwenkt die Spindel um X (±110°)."""
    m = _sim_base("LCNC-Cyclo F5-KK-CA-G – Gabelkopf C/A", "F5-KK-CA-G", "XYZAC",
                  _limits(A=(-110.0, 110.0), C=(-360.0, 360.0)), spindle=False,
                  work_origin=(0.0, 0.0, SIM_TABLE_TOP))
    _fork_head(m, "A", (1.0, 0.0, 0.0))
    return m


def sim_f5_kk_cb_e() -> Machine:
    """F5-KK-CB-E: einseitiger Schwenkkopf C/B – die B-Achse (∥ Y) liegt 60 mm neben der Spindelachse."""
    m = _sim_base("LCNC-Cyclo F5-KK-CB-E – einseitiger Kopf C/B", "F5-KK-CB-E", "XYZBC",
                  _limits(B=(-110.0, 110.0), C=(-360.0, 360.0)), spindle=False,
                  work_origin=(0.0, 0.0, SIM_TABLE_TOP))
    _fork_head(m, "B", (0.0, -1.0, 0.0), off=(60.0, 0.0))
    return m


def sim_f5_kk_ca_e() -> Machine:
    """F5-KK-CA-E: einseitiger Schwenkkopf C/A – die A-Achse (∥ X) liegt 60 mm neben der Spindelachse."""
    m = _sim_base("LCNC-Cyclo F5-KK-CA-E – einseitiger Kopf C/A", "F5-KK-CA-E", "XYZAC",
                  _limits(A=(-110.0, 110.0), C=(-360.0, 360.0)), spindle=False,
                  work_origin=(0.0, 0.0, SIM_TABLE_TOP))
    _fork_head(m, "A", (1.0, 0.0, 0.0), off=(0.0, 60.0))
    return m


def _single_head(m: Machine, name: str, vec):
    """Schwenkkopf mit einer Achse (A ∥ X oder B ∥ Y) am Z-Schlitten."""
    P = SIM_PIVOT
    m.pivot = (0.0, 0.0, P)
    m.head_axes = [HeadAxis(name, vec, (0.0, 0.0, P))]
    link = "h" + name.lower()
    if abs(vec[0]) > 0.5:
        m.parts += [
            Part("Kopfträger", "z", "box", (-150, 120, P - 60, 150, 360, 520), _HEAD, "tool"),
            Part("Lager A links", "z", "box", (-150, -60, P - 60, -100, 120, P + 60), _HEAD, "tool"),
            Part("Lager A rechts", "z", "box", (100, -60, P - 60, 150, 120, P + 60), _HEAD, "tool"),
            Part("Schwenkachse A", link, "cyl_x", (-100, 45, 100), _ROT_A, "tool", (0, 0, P)),
        ]
    else:
        m.parts += [
            Part("Kopfträger", "z", "box", (-110, 130, P - 60, 110, 360, 520), _HEAD, "tool"),
            Part("B-Gehäuse", "z", "cyl_y", (95, 95, 130), _DARK, "tool", (0, 0, P)),
            Part("Schwenkachse B", link, "cyl_y", (70, 80, 95), _ROT_B, "tool", (0, 0, P)),
            Part("Schwenkplatte", link, "box", (-80, 55, 20, 80, 70, P + 70), _ROT_B, "tool"),
        ]
    m.parts += _spindle(link)


def sim_f5_kt_ac() -> Machine:
    """F5-KT-AC: Schwenkkopf A (um X, ±95°) und Rundtisch C. Nullpunkt in der Rundtisch-Mitte oben."""
    m = _sim_base("LCNC-Cyclo F5-KT-AC – Schwenkkopf A, Rundtisch C", "F5-KT-AC", "XYZAC",
                  _limits(A=(-95.0, 95.0), C=(-36000.0, 36000.0)), spindle=False)
    _single_head(m, "A", (1.0, 0.0, 0.0))
    _rotary_table_c(m, SIM_TABLE_TOP + 90.0)
    return m


def sim_f5_kt_ba() -> Machine:
    """F5-KT-BA: Schwenkkopf B (um −Y, ±95°) und liegender Teilapparat A (∥ X) mit Reitstock.

    Nullpunkt auf der A-Achse an der Spannfläche des Futters (X −150), das Werkstück ragt nach +X."""
    tt = SIM_TABLE_TOP
    za = tt + 160.0
    face = -150.0
    m = _sim_base("LCNC-Cyclo F5-KT-BA – Schwenkkopf B, Teilapparat A", "F5-KT-BA", "XYZAB",
                  _limits(A=(-36000.0, 36000.0), B=(-95.0, 95.0)), spindle=False)
    _single_head(m, "B", (0.0, -1.0, 0.0))
    m.table_axes = [TableAxis("A", (1.0, 0.0, 0.0), (face, 0.0, za))]
    m.parts += [
        Part("Teilapparat", "x", "box", (-420, -130, tt, face - 60, 130, za + 80), _DARK, "work"),
        Part("Planscheibe A", "ta", "cyl_x", (face - 60, 75, face - 25), _ROT_A, "work", (0, 0, za)),
        Part("Futter", "ta", "cyl_x", (face - 25, 58, face), (0.70, 0.40, 0.36), "work", (0, 0, za)),
        Part("Reitstock", "x", "box", (110, -80, tt, 240, 80, za + 50), _DARK, "work"),
        Part("Pinole", "x", "cyl_x", (72, 20, 110), (0.60, 0.60, 0.62), "work", (0, 0, za)),
    ]
    return m


def sim_f5_kt_b45c() -> Machine:
    """F5-KT-B45C: Nutationskopf (Achse 45° zwischen Y und Z) und Rundtisch C.

    B 0° = Spindel senkrecht, B 180° = Spindel waagerecht nach vorn (Spitze zeigt nach −Y).
    Die Werkzeugachse überstreicht damit 0…90° Neigung; der Rundtisch dreht das Werkstück passend."""
    P = SIM_PIVOT
    m = _sim_base("LCNC-Cyclo F5-KT-B45C – Nutationskopf, Rundtisch C", "F5-KT-B45C", "XYZBC",
                  _limits(B=(-200.0, 200.0), C=(-36000.0, 36000.0)), spindle=False)
    m.pivot = (0.0, 0.0, P)
    pt = (0.0, 0.0, P)
    m.head_axes = [HeadAxis("B", (0.0, _S2, _S2), pt)]
    a = np.array((0.0, _S2, _S2))
    c = np.array(pt)
    m.parts += [
        Part("Kopfträger", "z", "box", (-130, 100, P + 40, 130, 360, 520), _HEAD, "tool"),
        _view("Nutationsgehäuse", "z", c + 90 * a, c + 170 * a, 95, _DARK),
        _view("Nutationsachse B", "hb", c + 40 * a, c + 90 * a, 90, _ROT_B),
        Part("Spindelträger", "hb", "box", (-80, -80, P - 30, 80, 80, P + 40), _ROT_B, "tool"),
    ] + _spindle("hb")
    _rotary_table_c(m, SIM_TABLE_TOP + 90.0)
    return m


def sim_f5_tt_b45c() -> Machine:
    """F5-TT-B45C: Nutationstisch – B-Achse 45° (zwischen −Y und Z) trägt den Rundtisch C.

    B 0° = Rundtisch waagerecht, B 180° = Rundtisch senkrecht (Planfläche nach vorn, −Y). B- und C-Achse
    schneiden sich in der Rundtisch-Mitte oben (Drehpunkt = Nullpunkt)."""
    tt = SIM_TABLE_TOP
    zc = tt + 230.0
    cen = np.array((0.0, 0.0, zc))
    a = np.array((0.0, -_S2, _S2))
    m = _sim_base("LCNC-Cyclo F5-TT-B45C – Nutationstisch B45/C", "F5-TT-B45C", "XYZBC",
                  _limits(B=(-200.0, 200.0), C=(-36000.0, 36000.0)))
    m.table_axes = [TableAxis("B", tuple(a), tuple(cen)), TableAxis("C", (0.0, 0.0, 1.0), tuple(cen))]
    m.parts += [
        Part("Sockel", "x", "box", (-150, 60, tt, 150, 260, zc - 160), _DARK, "work"),
        _view("Nutationsgehäuse", "x", cen - 300 * a, cen - 210 * a, 110, _DARK),
        _view("Nutationsscheibe B", "tb", cen - 210 * a, cen - 150 * a, 105, _ROT_B),
        Part("Rundtisch-Gehäuse", "tb", "cyl_z", (-110, 115, -30, 115), _DARK, "work", tuple(cen)),
        Part("Rundtisch C", "tc", "cyl_z", (-30, 105, 0, 105), _ROT_C, "work", tuple(cen)),
        Part("Spannnut", "tc", "box", (-100, -5, zc - 2, 100, 5, zc - 0.5), _GROOVE, "work"),
    ]
    return m


SIM5_MACHINES = {
    "f4_k_a": sim_f4_k_a,
    "f5_kk_ca_g": sim_f5_kk_ca_g,
    "f5_kk_cb_e": sim_f5_kk_cb_e,
    "f5_kk_ca_e": sim_f5_kk_ca_e,
    "f5_kt_ac": sim_f5_kt_ac,
    "f5_kt_ba": sim_f5_kt_ba,
    "f5_kt_b45c": sim_f5_kt_b45c,
    "f5_tt_b45c": sim_f5_tt_b45c,
}
