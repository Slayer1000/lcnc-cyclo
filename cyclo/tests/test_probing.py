"""Antasten: Messmethoden gegen das Simulations-Backend (Quader 20…120 × 20…80, Oberkante Z-20,
Bohrung Ø20 bei X70 Y50, Kugelradius 2)."""

import math
import time
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

from cyclo import probing  # noqa: E402
from cyclo.backend.mock import MockBackend  # noqa: E402


def run(key, params, pos, offset=(0, 0, 0), r=2.0, ball=2.0):
    be = MockBackend("XYZ")
    be.state.machine_on = True
    be.probe_r = ball
    be.state.g5x_offset[:3] = list(offset)
    for i in range(3):
        be.state.machine[i] = pos[i] + offset[i]
    st = be.poll()
    s = probing.ProbeSettings(feed=6000, fast=60000, search=30, retract=1, ball_r=r)
    runner = probing.ProbeRunner(be, probing.method(key, params, s, st.actual), s)
    runner.IDLE_TICKS = 1
    for _ in range(200000):
        for m in be.messages():
            if m.kind == "error":
                runner.fail(m.text)
        be._last -= 0.2          # Simulation ohne Warten vorspulen
        runner.step(be.poll())
        if runner.done:
            break
    assert runner.error is None, runner.error
    return runner.result, be


def test_edge_and_offset():
    res, _ = run("edge", {"dir": "X+"}, (5, 50, -30))
    assert res.values["X"] == pytest.approx(20, abs=1e-3)
    res, _ = run("edge", {"dir": "Z-"}, (40, 50, -10), offset=(10, 5, -3))
    assert res.values["Z"] == pytest.approx(-17, abs=1e-3)       # Oberkante -20 maschinen → -17 im Bezugspunkt


def test_corner():
    res, _ = run("corner", {"corner": "--", "offset": 10}, (12, 12, -30))
    assert (res.values["X"], res.values["Y"]) == (pytest.approx(20, abs=1e-3), pytest.approx(20, abs=1e-3))
    res, _ = run("corner", {"corner": "++", "offset": 10}, (128, 88, -30))
    assert (res.values["X"], res.values["Y"]) == (pytest.approx(120, abs=1e-3), pytest.approx(80, abs=1e-3))


def test_circle_hole_and_boss():
    res, be = run("circle", {"inside": True, "points": 4}, (72, 47, -30))
    assert res.values["X"] == pytest.approx(70, abs=1e-3) and res.values["Y"] == pytest.approx(50, abs=1e-3)
    assert res.values["D"] == pytest.approx(20, abs=1e-3)
    assert be.state.actual[0] == pytest.approx(70, abs=1e-3)     # steht danach in der Mitte
    res, _ = run("circle", {"inside": True, "points": 3}, (69, 52, -30))
    assert res.values["D"] == pytest.approx(20, abs=1e-3)
    # Zapfen = ganzer Quader in X (100 breit): Steg
    res, _ = run("slot", {"inside": False, "axis": "X", "w": 100, "depth": 15, "safety": 5}, (68, 50, -10))
    assert res.values["X"] == pytest.approx(70, abs=1e-3) and res.values["W"] == pytest.approx(100, abs=1e-3)


def test_rect_boss_and_rotation():
    res, _ = run("rect", {"inside": False, "w": 100, "h": 60, "depth": 15, "safety": 5}, (73, 48, -10))
    assert (res.values["X"], res.values["Y"], res.values["W"], res.values["H"]) == (
        pytest.approx(70, abs=1e-3), pytest.approx(50, abs=1e-3), pytest.approx(100, abs=1e-3), pytest.approx(60, abs=1e-3))
    res, _ = run("rotation", {"dir": "Y+", "dist": 50}, (30, 10, -30))
    assert res.values["ROT"] == pytest.approx(0, abs=1e-3)


def test_calibration():
    # Kugel wirklich 2.0, Tabelle sagt 1.5: Kalibrierung in der Bohrung (Ring Ø20) liefert 2.0
    res, _ = run("calib", {"kind": "radius", "ring": 20}, (71, 49, -30), r=1.5)
    assert res.values["R"] == pytest.approx(2.0, abs=1e-3)
    res, _ = run("calib", {"kind": "length", "zref": -20.1}, (40, 50, -10))
    assert res.values["DL"] == pytest.approx(0.1, abs=1e-3)


def test_errors_and_math():
    be = MockBackend("XYZ")
    be.state.machine_on = True
    be.state.machine[:3] = [5, 50, -30]
    s = probing.ProbeSettings(search=5)
    runner = probing.ProbeRunner(be, probing.method("edge", {"dir": "X+"}, s, be.poll().actual), s)
    runner.IDLE_TICKS = 1
    for _ in range(10000):
        be._last -= 0.2
        runner.step(be.poll())
        if runner.done:
            break
    assert runner.error and "5" in runner.error
    cx, cy, r = probing.fit_circle([(10 + 3 * math.cos(a), -2 + 3 * math.sin(a)) for a in (0.1, 1.7, 4.0)])
    assert (cx, cy, r) == (pytest.approx(10), pytest.approx(-2), pytest.approx(3))
    with pytest.raises(probing.ProbeError):
        probing.fit_circle([(0, 0), (1, 1), (2, 2)])


def test_rotated_wcs():
    class St:
        machine = [10.0, 0.0, 0.0]
        actual = [0.0, 0.0, 5.0]
        rotation_xy = 90.0
    p = probing.to_wcs(St, [10.0, 2.0, -1.0])
    assert p == [pytest.approx(2.0), pytest.approx(0.0), pytest.approx(4.0)]


def test_controller_and_gui(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from cyclo.gui.mainwindow import Controller
    from cyclo.gui.probews import ProbeResultWS, ProbeWS
    from cyclo.tooldb import new_tool

    be = MockBackend("XYZ")
    c = Controller(be)
    c.tooldb.path = str(tmp_path / "werkzeuge.json")
    be.machine_on()
    ws, res = ProbeWS(c), ProbeResultWS(c)
    assert not c.start_probe("edge", {"dir": "X+"})          # nicht referenziert
    be.home(-1)
    assert not c.start_probe("edge", {"dir": "X+"})          # kein Tastsystem
    c.tooldb.add(new_tool(99, NAME="TASTER", TYPE="probe", L=0.0, R=2.0))
    c.tooldb.assign(99, 99)
    c.apply_tooldb(save=False)
    be.state.tool = 99
    be.state.machine[:3] = [5.0, 50.0, -30.0]
    for i, it in enumerate(range(ws.list.count())):
        ws.list.setCurrentRow(i)
        ws.picture.grab()                                     # jedes Hilfebild zeichnen
    ws.list.setCurrentRow(0)
    ws.rows["feed"][1].setText("20000")
    assert c.probe_settings().ball_r == 2.0
    assert ws.start()
    t0 = time.time()
    while c.probe_busy() and time.time() - t0 < 30:
        c._poll()
        time.sleep(0.01)
    assert res.result and res.result.values["X"] == pytest.approx(20, abs=1e-3)
    res.rows["X"][2].setText("0")
    assert res.apply()                                        # Kante wird X0
    for _ in range(5):
        c._poll()
    assert be.state.actual[0] == pytest.approx(-15, abs=1e-3)
    app.processEvents()
