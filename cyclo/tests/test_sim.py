"""Abtragssimulation, Kollisions- und Arbeitsraumprüfung."""

import os
import struct
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from cyclo.machines import xyzb_fahrstaender  # noqa: E402
from cyclo.sim.dexel import ToolShape, ZMap, load_stl, render, target_heights  # noqa: E402
from cyclo.sim.machinecheck import check_program  # noqa: E402
from cyclo.sim.tracer import Tracer  # noqa: E402

STOCK = ((0, 0, -20), (100, 80, 0))


def run(gcode, tool):
    t = Tracer().trace_text(gcode)
    zm = ZMap.from_stock(*STOCK)
    zm.run(t.moves, {1: tool})
    return zm


def test_flat_slot_depth_and_width():
    zm = run("T1\nG0 X-10 Y40 Z5\nG1 Z-5 F100\nG1 X110\nM2\n", ToolShape(5))
    j = int((40 - zm.y0) / zm.res)
    assert zm.h[j, zm.nx // 2] == pytest.approx(-5)
    col = zm.h[:, zm.nx // 2]
    cut = (col < -4).sum() * zm.res
    assert cut == pytest.approx(10, abs=2 * zm.res)
    assert zm.events == []


def test_rapid_into_material_is_reported():
    zm = run("T1\nG0 X50 Y40 Z5\nG0 Z-3\nM2\n", ToolShape(5))
    assert any(e.kind == "rapid" for e in zm.events)


def test_holder_collision_lcuts():
    zm = run("T1\nG0 X50 Y-10 Z5\nG1 Z-15 F100\nG1 Y40\nM2\n", ToolShape(5, lcuts=10))
    assert any(e.kind == "holder" for e in zm.events)


def test_ball_profile():
    zm = run("T1\nG0 X-10 Y40 Z5\nG1 Z-5 F100\nG1 X110\nM2\n", ToolShape(5, "ball"))
    j0 = int((40 - zm.y0) / zm.res)
    j3 = int((43 - zm.y0) / zm.res)
    assert zm.h[j0, zm.nx // 2] == pytest.approx(-5, abs=0.05)
    assert zm.h[j3, zm.nx // 2] > -4.5  # Kugelform: seitlich weniger tief


def test_render_returns_image():
    zm = run("T1\nG0 X-10 Y40 Z5\nG1 Z-5 F100\nG1 X110\nM2\n", ToolShape(5))
    img = render(zm, 200, 150, -35, 30, 1.0, (50, 40, -10))
    assert img.shape == (150, 200, 4) and img[..., 3].any()


def test_limits_and_head_collision():
    m = xyzb_fahrstaender()
    t = Tracer().trace_text("G0 X0 Y0 Z100\nG0 X600\nM2\n")
    f = check_program(m, t.moves, {0: {"L": 0, "R": 0}}, datum=(0, 0, -600))
    assert any(x.kind == "limit" and "X" in x.text for x in f)
    # B=90: Schwenkkopf (Radius 110 um den Pivot) taucht unter die Tischoberfläche
    t = Tracer().trace_text("G0 X0 Y0 Z100\nG0 B90\nG1 Z-99 F100\nM2\n")
    f = check_program(m, t.moves, {0: {"L": 0, "R": 0}}, datum=(0, 0, -600))
    assert any(x.kind == "collision" for x in f)


def test_soll_ist_with_stl(tmp_path):
    # Fertigteil: Quader 100x80, Oberseite auf Z-5
    tris = []
    for a, b, c in (((0, 0, -5), (100, 0, -5), (100, 80, -5)), ((0, 0, -5), (100, 80, -5), (0, 80, -5))):
        tris.append((a, b, c))
    p = tmp_path / "t.stl"
    with open(p, "wb") as f:
        f.write(b"\0" * 80 + struct.pack("<I", len(tris)))
        for tri in tris:
            f.write(struct.pack("<3f", 0, 0, 1))
            for v in tri:
                f.write(struct.pack("<3f", *v))
            f.write(b"\0\0")
    zm = run("T1\nG0 X-10 Y40 Z5\nG1 Z-5 F100\nG1 X110\nM2\n", ToolShape(5))
    tgt = target_heights(zm, load_stl(p))
    diff = zm.h - tgt
    assert np.nanmax(diff) == pytest.approx(5, abs=0.01)  # Restmaterial (nicht abgefräst)
    assert np.nanmin(diff) == pytest.approx(0, abs=0.01)  # gefräster Streifen liegt auf Maß


def test_plane_example_on_b_head():
    """4ACHS_PLANE.h: Schräge 30° mit PLANE SPATIAL, B-Kopf, Bohrungen senkrecht zur Schräge."""
    from cyclo import NGC_DIR
    from cyclo.dialog import translate
    from cyclo.sim.machinecheck import default_datum

    m = xyzb_fahrstaender()
    src = open(os.path.join(os.path.dirname(__file__), "..", "examples", "4ACHS_PLANE.h")).read()
    r = translate(src)
    assert not r.errors
    # T3 schneidet die Schräge bis ca. 11 mm tief entlang der Achse: Schneidenlänge 15 (mit 8 meldet die
    # Schaftprüfung zu Recht „Schaft im Material“)
    tools = {1: {"R": 3, "L": 40, "T_ANGLE": 118, "LCUTS": 30}, 3: {"R": 10, "L": 60, "LCUTS": 15}}
    t = Tracer([NGC_DIR], tool_lengths={k: v["L"] for k, v in tools.items()}, orient=m.orient).trace_text(r.gcode)
    assert not t.errors, t.errors
    assert any(abs(p[4] + 30) < 1e-6 for mv in t.moves for p in mv.points)  # SPB+30 -> B-30 auf diesem Kopf
    zm = ZMap.from_stock(r.stock["min"], r.stock["max"])
    zm.run(t.moves, {k: ToolShape.from_table(v) for k, v in tools.items()})
    assert not zm.events, zm.events
    # Schräge: an der rechten Kante (X120) ca. 20*tan(30) = 11,5 mm tief, links davon unberührt
    j = zm.ny // 2
    assert zm.h[j, -1] < -9.5 and abs(zm.h[j, zm.nx // 2]) < 1e-6
    assert not check_program(m, t.moves, tools, default_datum(m, r.stock), r.stock)


def test_plane_orient_rejects_y_tilt():
    m = xyzb_fahrstaender()
    t = Tracer(orient=m.orient).trace_text("G68.2 P1 I20 J0 K0\nG53.1\n")
    assert t.errors and "nicht erreichbar" in t.errors[0]


def test_mikron_model_from_cad():
    """Eigene Maschine: Verfahrwege/Pivot aus INI/HAL, Geometrie aus dem STEP (STL je Baugruppe)."""
    from cyclo.machines import MACHINES
    from cyclo.sim.machinecheck import default_datum, part_corners

    m = MACHINES["mikron"]()
    assert m.limits["X"] == (0.0, 1025.0) and m.limits["Z"] == (-580.0, 0.0) and m.pivot_length == 103.757
    names = {p.name for p in m.parts}
    assert {"Maschinenkörper", "X-Tisch", "Spindelkopf"} <= names
    for p in m.parts:
        assert p.shape == "mesh" and len(p.mesh(coarse=True)) > 50
    # Spindelnase im Ursprung, Tischmitte unter der Spindel bei table_center
    sk = next(p for p in m.parts if p.name == "Spindelkopf")
    lo = part_corners(m, sk, {"X": 0, "Y": 0, "Z": 0, "B": 0}).min(axis=0)
    assert abs(lo[2]) < 0.5
    tbl = next(p for p in m.parts if p.name == "X-Tisch")
    c = part_corners(m, tbl, {"X": m.table_center[0], "Y": m.table_center[1], "Z": 0, "B": 0})
    assert abs((c[:, 0].min() + c[:, 0].max()) / 2) < 1 and abs(c[:, 2].max() - m.table_top) < 0.5
    d = default_datum(m, {"min": (0, 0, -40), "max": (120, 80, 0)})
    assert d == (m.table_center[0] - 60, m.table_center[1] - 40, m.table_top + m.fixture_height + 40)
    assert m.orient((0.5, 0.0, 0.866))["B"] == pytest.approx(-30, abs=0.01)


def test_cylinder_stock_heightfield_and_render():
    """BLK FORM CYLINDER: stehendes Rohr als Ring, liegender Zylinder mit gewölbter Oberseite."""
    from cyclo.dialog.translator import cylinder_stock

    st = cylinder_stock("Z", ["R40", "L30", "DIST+0", "RI10"])
    zm = ZMap.from_stock_dict(st)
    j, i = zm.ny // 2, zm.nx // 2
    assert np.isnan(zm.h[j, i])                    # Bohrung
    assert np.isnan(zm.h[0, 0])                    # Ecke außerhalb des Kreises
    ring = int((25 - zm.x0) / zm.res)
    assert zm.h[j, ring] == pytest.approx(0)
    # Planfräsen über die ganze Fläche: Abtrag nur im Ring, kein Eilgang-Fehler außerhalb
    rows = "".join(f"G1 Y{y} F500\nG1 X{60 if k % 2 == 0 else -60}\n" for k, y in enumerate(range(-45, 50, 8)))
    t = Tracer().trace_text("T1\nG0 X-60 Y-50 Z5\nG0 Z-2\n" + rows + "M2\n")
    zm.run(t.moves, {1: ToolShape(5)})
    assert not [e for e in zm.events if e.kind == "rapid"]
    vol = zm.removed_volume()
    assert 0 < vol < 3.2 * (40 ** 2 - 10 ** 2) * 2
    img = render(zm, 200, 150, -35, 30, 1.5, (0, 0, -15))
    assert img.shape[:2] == (150, 200)
    lie = ZMap.from_stock_dict(cylinder_stock("X", ["D40", "L100", "DIST+50"], {"Z": -20}))
    jc = int((0 - lie.y0) / lie.res)
    assert np.nanmax(lie.h) == pytest.approx(0, abs=0.05)       # Scheitel bei Z0
    assert lie.h[jc, lie.nx // 2] == pytest.approx(0, abs=0.05)
    assert lie.h[0, lie.nx // 2] < -15                          # Flanke fällt ab
