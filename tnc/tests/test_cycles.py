"""Zyklen mit Bahnberechnung: Geometrie und Abgleich mit dem Original-Interpreter."""

import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tnc7 import NGC_DIR  # noqa: E402
from tnc7.klartext import TranslatorConfig, translate  # noqa: E402
from tnc7.sim.tracer import Tracer  # noqa: E402

HERE = os.path.dirname(__file__)
TOOLS = {1: {"R": 3}, 2: {"R": 5, "ANGLE": 3}, 3: {"R": 10}, 4: {"R": 5, "T_ANGLE": 90}, 5: {"R": 4}}
LENGTHS = {1: 40, 2: 50, 3: 60, 4: 45, 5: 55}


RADII = {k: v["R"] for k, v in TOOLS.items()}


def run(text):
    r = translate(text, "t.h", TranslatorConfig(tools=TOOLS))
    assert not r.errors, [str(e) for e in r.errors]
    t = Tracer([NGC_DIR], tool_lengths=LENGTHS, tool_radii=RADII).trace_text(r.gcode)
    assert not t.errors, t.errors
    return r, t


def cyc(num, name, params, call="L X+0 Y+0 FMAX M99", tool=2):
    body = " ~\n".join(f"  Q{q}={v:+g} ;X" for q, v in params.items())
    return (f"0 BEGIN PGM T MM\n1 TOOL CALL {tool} Z S3000 F500\n2 L Z+100 R0 FMAX M3\n"
            f"3 CYCL DEF {num} {name} ~\n{body}\n4 {call}\n5 L Z+100 FMAX M30\n6 END PGM T MM\n")


POCKET = {215: 0, 218: 60, 219: 30, 220: 5, 368: 0, 224: 0, 367: 0, 207: 800, 351: 1, 201: -10, 202: 5,
          369: 0, 206: 150, 338: 0, 200: 2, 203: 0, 204: 50, 370: 1, 366: 0, 385: 500, 439: 0}


def feed_pts(t, zmax=-0.001):
    return [p for m in t.moves if m.kind != "rapid" for p in m.points if p[2] < zmax]


def test_rect_pocket_wall_on_size():
    r, t = run(cyc(251, "RECHTECKTASCHE", POCKET, "L X+100 Y+50 FMAX M99"))
    pts = feed_pts(t)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    # Werkzeugmitte bleibt um R=5 innerhalb der Taschenwand
    assert max(xs) == pytest.approx(100 + 30 - 5, abs=1e-3)
    assert min(xs) == pytest.approx(100 - 30 + 5, abs=1e-3)
    assert max(ys) == pytest.approx(50 + 15 - 5, abs=1e-3)
    assert min(p[2] for p in pts) == pytest.approx(-10, abs=1e-6)


def test_rect_pocket_rotated_and_corner_position():
    p = {**POCKET, 224: 90, 367: 1}
    r, t = run(cyc(251, "RECHTECKTASCHE", p, "L X+0 Y+0 FMAX M99"))
    pts = feed_pts(t)
    # Q367=1: Werkzeugposition = linke untere Ecke, um 90° gedreht -> Tasche liegt bei X<0, Y>0
    assert max(q[0] for q in pts) == pytest.approx(-5, abs=1e-3)
    assert min(q[0] for q in pts) == pytest.approx(-25, abs=1e-3)
    assert min(q[1] for q in pts) == pytest.approx(5, abs=1e-3)
    assert max(q[1] for q in pts) == pytest.approx(55, abs=1e-3)


def test_circular_pocket_radius():
    p = {215: 0, 223: 40, 368: 0, 207: 800, 351: 1, 201: -6, 202: 3, 369: 0, 206: 150, 338: 0, 200: 2,
         203: 0, 204: 50, 370: 1, 366: 0, 385: 500, 439: 0}
    r, t = run(cyc(252, "KREISTASCHE", p, "L X+10 Y+10 FMAX M99"))
    rmax = max(math.hypot(q[0] - 10, q[1] - 10) for q in feed_pts(t))
    assert rmax == pytest.approx(20 - 5, abs=0.01)


def test_stud_stays_outside():
    p = {218: 40, 424: 50, 219: 30, 425: 40, 220: 0, 368: 0, 224: 0, 367: 0, 207: 800, 351: 1, 201: -8,
         202: 4, 206: 150, 200: 2, 203: 0, 204: 50, 370: 1, 437: 0, 215: 0, 369: 0, 338: 0, 385: 500}
    r, t = run(cyc(256, "RECHTECKZAPFEN", p))
    dmin = 1e9
    for q in feed_pts(t, zmax=-0.5):
        dx, dy = max(abs(q[0]) - 20, 0), max(abs(q[1]) - 15, 0)
        dmin = min(dmin, math.hypot(dx, dy))
    assert dmin == pytest.approx(5, abs=1e-3)  # Werkzeugmitte genau R vom Zapfen entfernt


def test_drill_203_reaches_depth_and_retracts():
    p = {200: 2, 201: -20, 206: 150, 202: 5, 210: 0, 203: 0, 204: 50, 212: 0, 213: 0, 205: 0, 211: 0,
         208: 0, 256: 0.2, 395: 0}
    r, t = run(cyc(203, "UNIVERSAL-BOHREN", p, tool=1))
    zs = [m.points[-1][2] for m in t.moves]
    assert min(zs) == pytest.approx(-20)
    assert zs[-2] == pytest.approx(50)  # 2. Sicherheitsabstand


def test_pattern_circle_calls_cycle_at_each_point():
    text = (cyc(200, "BOHREN", {200: 2, 201: -5, 206: 150, 202: 5, 210: 0, 203: 0, 204: 20, 211: 0, 395: 0},
                call="CYCL DEF 220 MUSTER KREIS ~\n Q216=+0 ;X ~\n Q217=+0 ;X ~\n Q244=+50 ;X ~\n Q245=+0 ;X ~\n"
                     " Q246=+360 ;X ~\n Q247=+0 ;X ~\n Q241=+5 ;X ~\n Q200=+2 ;X ~\n Q203=+0 ;X ~\n Q204=+20 ;X ~\n"
                     " Q301=+1 ;X ~\n Q365=+0 ;X", tool=1))
    r, t = run(text)
    bottoms = {(round(m.points[-1][0], 3), round(m.points[-1][1], 3)) for m in t.moves
               if abs(m.points[-1][2] + 5) < 1e-6}
    assert len(bottoms) == 5
    for x, y in bottoms:
        assert math.hypot(x, y) == pytest.approx(25, abs=1e-3)


def test_pattern_def_pos_and_row():
    text = cyc(201, "REIBEN", {200: 2, 201: -5, 206: 100, 211: 0, 208: 200, 203: 0, 204: 20},
               call="PATTERN DEF ~\n POS1 (X+10 Y+10 Z+0) ~\n ROW1 (X+30 Y+10 D+10 NUM3 ROT+0 Z+0)\n"
                    "4 CYCL CALL PAT FMAX", tool=1)
    r, t = run(text)
    bottoms = sorted({round(m.points[-1][0], 3) for m in t.moves if abs(m.points[-1][2] + 5) < 1e-6})
    assert bottoms == [10, 30, 40, 50]


@pytest.mark.skipif(not os.environ.get("TNC_RS274"), reason="TNC_RS274 nicht gesetzt")
@pytest.mark.parametrize("name", ["ZYKLEN_BOHREN", "ZYKLEN_TASCHEN", "SL_KONTUR", "BOHREN_200", "ZYKLEN_NUT_VIELECK"])  # 4ACHS_SCHWENKEN braucht B-Achse + M428-Remap der 4-Achs-Konfiguration
def test_examples_match_linuxcnc(name, tmp_path):
    from test_against_linuxcnc import _endpoints_rs274_tbl

    path = os.path.join(HERE, "..", "examples", name + ".h")
    if not os.path.exists(path):
        pytest.skip("Beispiel fehlt")
    r, t = run(open(path).read())
    ref = _endpoints_rs274_tbl(r.gcode, tmp_path, os.path.join(HERE, "tools.tbl"))
    mine = [m.points[-1][:3] for m in t.moves]
    # jeder Endpunkt des Original-Interpreters kommt in gleicher Reihenfolge im Tracer vor
    j = 0
    for k, q in enumerate(ref):
        while j < len(mine) and max(abs(a - b) for a, b in zip(mine[j], q)) > 5e-2:
            j += 1
        assert j < len(mine), f"Punkt {k} {q} nicht im Tracer gefunden"
        j += 1


def test_round_slot_on_pitch_circle():
    p = {215: 0, 219: 12, 368: 0, 375: 80, 367: 0, 216: 50, 217: 50, 376: 0, 248: 90, 378: 0, 377: 1,
         207: 600, 351: 1, 201: -5, 202: 5, 369: 0, 206: 150, 338: 0, 200: 2, 203: 0, 204: 20, 366: 0, 385: 500,
         439: 0}
    r, t = run(cyc(254, "RUNDE NUT", p))
    rs = [math.hypot(q[0] - 50, q[1] - 50) for q in feed_pts(t)]
    assert min(rs) == pytest.approx(40 - 6 + 5, abs=0.05)
    assert max(rs) == pytest.approx(40 + 6 - 5, abs=0.05)


def test_polygon_stud_outside_hexagon():
    p = {573: 0, 571: 40, 222: 60, 572: 6, 224: 0, 220: 0, 368: 0, 207: 600, 351: 1, 201: -6, 202: 3,
         206: 150, 200: 2, 203: 0, 204: 20, 370: 1, 215: 0, 369: 0, 338: 0, 385: 500}
    r, t = run(cyc(258, "VIELECKZAPFEN", p))
    # Inkreis 40 -> Werkzeugmitte nie näher als Inkreisradius + R an der Mitte
    assert min(math.hypot(q[0], q[1]) for q in feed_pts(t, zmax=-0.5)) >= 20 + 5 - 0.05
