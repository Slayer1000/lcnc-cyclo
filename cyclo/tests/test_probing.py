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


class _Vise:
    """Schraubstock für die Simulation: Grundkörper, fester und loser Backen (Spannmittel-System),
    gedreht um rot (Grad) und an origin (Maschinenkoordinaten) gesetzt."""

    def __init__(self, origin, rot, jaw=(-60.0, 60.0, -25.0, 40.0), gap=40.0):
        from cyclo.backend.mock import MockPart

        x0, x1, y0, h = jaw
        self.o, self.a = origin, math.radians(rot)
        self.parts = [MockPart((x0 - 10, x1 + 10), (y0 - 30, gap + 60), (-80.0, 0.0)),
                      MockPart((x0, x1), (y0, 0.0), (0.0, h)),
                      MockPart((x0, x1), (gap, gap - y0), (0.0, h))]

    def sdf(self, p):
        dx, dy = p[0] - self.o[0], p[1] - self.o[1]
        c, s = math.cos(-self.a), math.sin(-self.a)
        q = (dx * c - dy * s, dx * s + dy * c, p[2] - self.o[2])
        return min(pt.sdf(q) for pt in self.parts)


def _run_vise(vise, params, pos, offset=(0, 0, 0)):
    be = MockBackend("XYZ")
    be.state.machine_on = True
    be.probe_r = 2.0
    be.probe_part = vise
    be.state.g5x_offset[:3] = list(offset)
    for i in range(3):
        be.state.machine[i] = pos[i] + offset[i]
    s = probing.ProbeSettings(feed=6000, fast=60000, search=30, retract=1, ball_r=2.0)
    runner = probing.ProbeRunner(be, probing.method("fixture", params, s, be.poll().actual), s)
    runner.IDLE_TICKS = 1
    for _ in range(400000):
        for m in be.messages():
            if m.kind == "error":
                runner.fail(m.text)
        be._last -= 0.2
        runner.step(be.poll())
        if runner.done:
            break
    assert runner.error is None, runner.error
    return runner.result, be


@pytest.mark.parametrize("rot", [0.0, 1.5, 90.0, -178.0])
def test_fixture_position(rot):
    """Lage Schraubstock: Spannfläche (2 Punkte → Drehung), Oberkante Grundkörper, Mitte über die Seiten."""
    org, jaw = (300.0, 150.0, -400.0), {"x0": -60.0, "x1": 60.0, "y0": -25.0, "h": 40.0}
    vise = _Vise(org, rot)
    a = math.radians(rot)
    u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    # Start 3 mm neben der Mitte, 15 mm vor der Spannfläche, 20 mm über dem Grundkörper
    start = [org[0] + 3 * u[0] + 15 * v[0], org[1] + 3 * u[1] + 15 * v[1], org[2] + 20]
    d = min(probing.DIRS, key=lambda k: probing.DIRS[k][0] * v[0] + probing.DIRS[k][1] * v[1])
    off = (10.0, -20.0, 5.0)
    st = [start[i] - off[i] for i in range(3)]
    res, be = _run_vise(vise, {"dir": d, "dist": 30, "center": "sides", "jaw": jaw, "safety": 5}, st, off)
    assert res.method == "fixture"
    o, r = probing.fixture_origin_machine(res.values, off, 0.0)
    assert o == [pytest.approx(org[0], abs=1e-2), pytest.approx(org[1], abs=1e-2), pytest.approx(org[2], abs=1e-3)]
    assert (r - rot + 180) % 360 - 180 == pytest.approx(0, abs=1e-3)
    assert res.values["W"] == pytest.approx(120, abs=1e-2)
    assert [be.state.actual[i] for i in range(3)] == [pytest.approx(v_, abs=1e-3) for v_ in st]
    # ohne Seiten: Mitte quer = Startposition (3 mm daneben)
    res, _ = _run_vise(vise, {"dir": d, "dist": -30, "center": "start"}, st, off)
    o, _r = probing.fixture_origin_machine(res.values, off, 0.0)
    assert math.hypot(o[0] - org[0] - 3 * u[0], o[1] - org[1] - 3 * u[1]) < 1e-2


def test_fixture_origin_rotated_wcs():
    o, r = probing.fixture_origin_machine({"X": 10.0, "Y": 0.0, "Z": -5.0, "ROT": 2.0}, (100, 200, -300), 90.0)
    assert o == [pytest.approx(100), pytest.approx(210), pytest.approx(-305)] and r == pytest.approx(92.0)


def _box(lo, hi):
    import itertools

    import numpy as np

    c = np.array(list(itertools.product(*zip(lo, hi))), float)
    f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6),
         (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return c[np.array(f)]


def test_fixture_probe_gui(tmp_path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from cyclo.fixturedb import FixtureDB, new_fixture
    from cyclo.gui.fixturews import FixtureWS
    from cyclo.gui.mainwindow import Controller
    from cyclo.gui.probews import ProbeResultWS, ProbeWS
    from cyclo.tooldb import new_tool

    be = MockBackend("XYZ")
    c = Controller(be)
    c.tooldb.path = str(tmp_path / "werkzeuge.json")
    c.clampdb = FixtureDB(str(tmp_path / "spannmittel.json"))
    be.machine_on()
    be.home(-1)
    c.tooldb.add(new_tool(99, NAME="TASTER", TYPE="probe", L=0.0, R=2.0))
    c.tooldb.assign(99, 99)
    c.apply_tooldb(save=False)
    be.state.tool = 99
    ws, res, fws = ProbeWS(c), ProbeResultWS(c), FixtureWS(c)
    rows = {ws.list.item(i).data(0x0100): i for i in range(ws.list.count())}
    ws.list.setCurrentRow(rows["fixture"])
    assert not ws.start()                                     # noch kein Spannmittel in der Tabelle
    fx = new_fixture("Test", "vise", _box((-70, -55, -80), (70, 100, 0)), 200)
    FixtureDB.add_jawset(fx, "glatt", _box((-60, -25, 0), (60, 0, 40)), _box((-60, 0, 0), (60, 25, 40)))
    fx = c.clampdb.add(fx)
    assert c.fixture_jaw_dims(fx["JAWSETS"][0]) == {"x0": -60.0, "x1": 60.0, "y0": -25.0, "h": 40.0}
    org = (300.0, 150.0, -400.0)
    be.probe_r = 2.0
    be.probe_part = _Vise(org, 0.0)
    be.state.machine[:3] = [301.0, 165.0, -380.0]
    for b in ws.rows["dir"][2].buttons():
        b.setChecked(b.property("val") == "Y-")
    for b in ws.rows["center"][2].buttons():
        b.setChecked(b.property("val") == "sides")
    ws.rows["dist"][1].setText("30")
    ws.rows["feed"][1].setText("20000")
    ws._changed()
    assert ws.rows["safety"][1].isVisible() or not ws.isVisible()
    ws.picture.grab()
    assert ws.start()
    t0 = time.time()
    while c.probe_busy() and time.time() - t0 < 60:
        c._poll()
        time.sleep(0.005)
    assert res.result and res.result.method == "fixture"
    assert not res.target_row.isVisibleTo(res)
    assert res.apply_fixture()
    s = c.clampdb.setup
    assert s["FIXTURE"] == fx["ID"] and s["JAWSET"] == "B1"
    assert s["ORIGIN"] == [pytest.approx(v, abs=1e-2) for v in org] and s["ROT"] == pytest.approx(0, abs=1e-3)
    assert FixtureDB.open(c.clampdb.path).setup["ORIGIN"] == s["ORIGIN"]
    assert fws.current == fx["ID"]
    app.processEvents()
