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
    # nochmal drücken ändert nichts (früher wanderte der Wert jedes Mal weiter)
    assert res.apply()
    for _ in range(5):
        c._poll()
    assert be.state.actual[0] == pytest.approx(-15, abs=1e-3)
    # anderer Sollwert: gilt für dieselbe gemessene Kante, nicht zusätzlich
    res.rows["X"][2].setText("10")
    assert res.apply()
    for _ in range(5):
        c._poll()
    assert be.state.actual[0] == pytest.approx(-5, abs=1e-3)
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


_APP = None


def _probe_ctrl(tmp_path, monkeypatch, ini, auto=True):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication

    global _APP
    _APP = QApplication.instance() or QApplication([])
    from cyclo import prefs
    from cyclo.gui.mainwindow import Controller
    from cyclo.tooldb import new_tool

    monkeypatch.setattr(prefs, "PATH", str(tmp_path / "einstellungen.json"))
    prefs.set_many({"probe_auto_on": auto}, str(tmp_path / "einstellungen.json"))
    be = MockBackend("XYZ")
    be.ini.update({("CYCLO", k): v for k, v in ini.items()})
    c = Controller(be)
    c.tooldb.path = str(tmp_path / "werkzeuge.json")
    be.machine_on()
    be.home(-1)
    c.tooldb.add(new_tool(99, NAME="TASTER", TYPE="probe", L=0.0, R=2.0))
    c.tooldb.assign(99, 99)
    c.apply_tooldb(save=False)
    be.state.tool = 99
    be.state.machine[:3] = [5.0, 50.0, -30.0]
    done = []
    c.probeFinished.connect(lambda r, e: done.append((r, e)))
    return c, be, done


def _wait(c, done, secs=30):
    t0 = time.time()
    while not done and time.time() - t0 < secs:
        c._poll()
        time.sleep(0.01)


def test_wireless_probe_switched_on(tmp_path, monkeypatch):
    """Funktaster aus: Einschaltbefehl, warten bis bereit, dann antasten; danach Ausschaltbefehl."""
    c, be, done = _probe_ctrl(tmp_path, monkeypatch, {"PROBE_READY_PIN": "probe-ready", "PROBE_ON_MDI": "M64 P2",
                                                      "PROBE_OFF_MDI": "M65 P2", "PROBE_ON_TIMEOUT": "3",
                                                      "PROBE_OFF_DELAY": "0"})
    sent = []
    orig = be.mdi
    monkeypatch.setattr(be, "mdi", lambda lines: (sent.append(list(lines)), orig(lines)))
    be.hal["probe-ready"] = False
    assert c.start_probe("edge", {"dir": "X+"})
    assert sent[0] == ["M64 P2"] and c.probe_busy()
    _wait(c, done)
    r, e = done[0]
    assert e is None and r.values["X"] == pytest.approx(20, abs=1e-3)
    for _ in range(3):
        c._poll()
    assert sent[-1] == ["M65 P2"] and be.hal["probe-ready"] is False     # gleich wieder aus (Verzögerung 0)


def test_wireless_probe_hal_signal(tmp_path, monkeypatch):
    """Einschalten über ein HAL-Signal (wie an der Mikron: Ausgang am EtherCAT-Modul), Batterie und Fehler."""
    c, be, done = _probe_ctrl(tmp_path, monkeypatch, {"PROBE_ON_PIN": "probe-on", "PROBE_READY_PIN": "probe-mess",
                                                      "PROBE_BATTERY_PIN": "probe-bat", "PROBE_ERROR_PIN": "probe-err",
                                                      "PROBE_OFF_DELAY": "60"})
    from cyclo.gui.probews import ProbeWS

    ws = ProbeWS(c)
    ws.show()
    be.hal.update({"probe-mess": False})
    c._probe_seen_tool = be.state.tool          # Tastsystem schon länger drin, Funktaster inzwischen aus
    c._poll()
    assert "aus" in ws.radio.text() and "eingeschaltet" in ws.radio.text()
    msgs = []
    monkeypatch.setattr(c, "notify", lambda k, t: msgs.append((k, t)))
    be.hal.update({"probe-mess": False, "probe-err": True})
    assert not c.start_probe("edge", {"dir": "X+"})                    # Fehler-Eingang sperrt
    assert "Fehler" in msgs[-1][1]
    be.hal.update({"probe-err": False, "probe-bat": True})
    assert c.start_probe("edge", {"dir": "X+"})
    assert be.hal["probe-on"] is True and any("Batterie" in t for _k, t in msgs)
    _wait(c, done)
    assert "bereit" in ws.radio.text()
    assert done[0][1] is None
    for _ in range(3):
        c._poll()
    assert be.hal["probe-on"] is True                                     # bleibt 60 s an
    be.state.tool = 0                                                     # Tastsystem ausgewechselt
    c._poll()
    assert be.hal["probe-on"] is False


def test_wireless_probe_page_switch(tmp_path, monkeypatch):
    """Mikron: Einschalten über den Schalter „Taster ein“ der Status-Seite (cyclo.maschine.taster-ein)."""
    from cyclo.gui.pages import PageManager

    c, be, done = _probe_ctrl(tmp_path, monkeypatch, {"PROBE_ON_PIN": "cyclo.maschine.taster-ein",
                                                      "PROBE_READY_PIN": "probe-mess", "PROBE_ON_WAIT": "0.2"})
    page = tmp_path / "maschine.py"
    page.write_text('TITLE = "Maschine"\n\ndef build(page):\n    page.group("Messtaster").row().toggle("taster-ein", '
                    '"Taster ein")\n')
    c.pages = PageManager(c, [str(page)], str(tmp_path), "cyclo", use_hal=False)
    be.hal["probe-mess"] = False
    orig = be.hal_value
    # die Seite schaltet den Ausgang; der Empfänger meldet dann „bereit“
    monkeypatch.setattr(be, "hal_value", lambda n: c.pages.store.values.get("maschine.taster-ein")
                        if n == "probe-mess" else orig(n))
    assert c.start_probe("edge", {"dir": "X+"})
    assert c.pages.store.values["maschine.taster-ein"] is True
    _wait(c, done)
    assert done[0][1] is None


def test_wireless_probe_not_answering(tmp_path, monkeypatch):
    c, be, done = _probe_ctrl(tmp_path, monkeypatch, {"PROBE_READY_PIN": "probe-ready", "PROBE_ON_MDI": "M64 P2",
                                                      "PROBE_ON_TIMEOUT": "0.3"})
    be.hal["probe-ready"] = False
    be.probe_dead = True                   # Batterie leer: schaltet nicht ein
    assert c.start_probe("edge", {"dir": "X+"})
    _wait(c, done)
    r, e = done[0]
    assert r is None and "meldet sich nicht" in e and not c.probe_busy()


def test_wireless_probe_off_without_auto(tmp_path, monkeypatch):
    c, be, done = _probe_ctrl(tmp_path, monkeypatch, {"PROBE_READY_PIN": "!probe-off", "PROBE_ON_MDI": "M64 P2"},
                              auto=False)
    be.hal["probe-off"] = True             # invertierter Bereit-Eingang: Taster aus
    assert not c.start_probe("edge", {"dir": "X+"})
    be.hal["probe-off"] = False
    assert c.start_probe("edge", {"dir": "X+"})
    _wait(c, done)
    assert done[0][1] is None


def test_wireless_probe_on_when_loaded(tmp_path, monkeypatch):
    """Tastsystem einwechseln schaltet den Funktaster gleich ein (erst nach dem Werkzeugwechsel)."""
    c, be, done = _probe_ctrl(tmp_path, monkeypatch, {"PROBE_ON_PIN": "probe-on", "PROBE_READY_PIN": "probe-mess",
                                                      "PROBE_OFF_DELAY": "60"})
    be.hal.update({"probe-mess": False, "probe-on": False})
    be.state.tool = 5
    c._poll()
    assert be.hal["probe-on"] is False
    be.state.tool = 99                           # M6 zum Tastsystem, Wechsel (MDI) läuft noch
    monkeypatch.setattr(be, "mdi_busy", lambda: True)
    c._poll()
    assert be.hal["probe-on"] is False
    monkeypatch.setattr(be, "mdi_busy", lambda: False)
    c._poll()
    assert be.hal["probe-on"] is True


def test_wireless_probe_starts_after_switch_on(tmp_path, monkeypatch):
    """Nach dem Einschalten meldet der Empfänger kurz „Berührung“ – Antasten wartet und läuft dann selbst los."""
    c, be, done = _probe_ctrl(tmp_path, monkeypatch, {"PROBE_ON_PIN": "probe-on", "PROBE_READY_PIN": "probe-mess",
                                                      "PROBE_ON_SETTLE": "0.1", "PROBE_ON_TIMEOUT": "5"})
    c._probe_seen_tool = be.state.tool
    be.hal.update({"probe-mess": False, "probe-on": False, "motion.probe-input": False})
    orig = be.hal_value
    t_on = []

    def hv(n):
        if n == "motion.probe-input" and be.hal.get("probe-on"):
            t_on.append(time.time()) if not t_on else None
            return time.time() - t_on[0] < 0.4      # 0,4 s nach dem Einschalten „ausgelöst“
        return orig(n)
    monkeypatch.setattr(be, "hal_value", hv)
    assert c.start_probe("edge", {"dir": "X+"})
    _wait(c, done)
    assert done and done[0][1] is None and done[0][0] is not None


def test_probe_already_triggered(tmp_path, monkeypatch):
    """Kabeltaster (nichts eingetragen): nur prüfen, ob der Eingang schon ausgelöst ist."""
    c, be, done = _probe_ctrl(tmp_path, monkeypatch, {})
    be.hal["motion.probe-input"] = True
    assert not c.start_probe("edge", {"dir": "X+"})
    assert done and done[0][0] is None and "schon eine Berührung" in done[0][1]
    be.hal["motion.probe-input"] = False
    done.clear()
    assert c.start_probe("edge", {"dir": "X+"})
    _wait(c, done)
    assert done[0][1] is None


def test_apply_probe_repeatable_with_rotation():
    """Messwert über die Lage beim Messen: gleiches Ergebnis nach Verschieben, Drehen, mehrfach Setzen."""
    from types import SimpleNamespace

    from cyclo.gui.mainwindow import Controller
    from cyclo.probing import Result

    def st(machine, actual, rot):
        return SimpleNamespace(machine=list(machine), actual=list(actual), rotation_xy=rot)

    # beim Messen: Bezugspunkt um 30° gedreht, Taster bei Maschine (100, 50, -20)
    r = math.radians(30)
    s0 = st((100, 50, -20, 0), (10, 5, 3, 0), 30.0)
    res = Result(values={"X": 12.0, "Y": 7.0, "Z": 1.0}, ref={"machine": s0.machine, "actual": s0.actual,
                                                             "rotation": 30.0})
    # gemessener Punkt in Maschinenkoordinaten
    mx = 100 + 2 * math.cos(r) - 2 * math.sin(r)
    my = 50 + 2 * math.sin(r) + 2 * math.cos(r)
    # unverändert: dieselben Werte
    v = Controller._probe_values_now(res, s0)
    assert (v["X"], v["Y"], v["Z"]) == (pytest.approx(12), pytest.approx(7), pytest.approx(1))
    # Bezugspunkt inzwischen neu gesetzt (verschoben, ohne Drehung), Taster woanders
    s1 = st((120, 40, -10, 0), (0, 0, 0, 0), 0.0)
    v = Controller._probe_values_now(res, s1)
    assert v["X"] == pytest.approx(mx - 120) and v["Y"] == pytest.approx(my - 40)
    assert v["Z"] == pytest.approx(-20 - 2 - (-10))


def test_park_position(tmp_path, monkeypatch):
    """Parkposition aus der INI: Z nach oben zuerst, sonst zuletzt; Einstellung überschreibt die INI."""
    from cyclo import prefs

    c, be, _done = _probe_ctrl(tmp_path, monkeypatch, {"PARK_POSITION": "X990 Y500 Z-10", "PARK_FEED": "1000"})
    sent = []
    monkeypatch.setattr(be, "mdi", lambda lines: sent.append(list(lines)))
    assert c.park_target() == ({"X": 990.0, "Y": 500.0, "Z": -10.0}, 1000.0)
    be.state.machine[:3] = [5.0, 50.0, -300.0]
    assert c.go_park()
    assert sent[-1] == ["G53 G1 F1000 Z-10", "G53 G1 F1000 X990 Y500"]
    be.state.machine[:3] = [5.0, 50.0, 0.0]
    assert c.park_lines(*c.park_target(), be.poll()) == ["G53 G1 F1000 X990 Y500", "G53 G1 F1000 Z-10"]
    prefs.set_many({"park_position": "X10 Y20", "park_feed": 0.0}, prefs.PATH)
    assert c.park_target() == ({"X": 10.0, "Y": 20.0}, 1000.0)
    be.ini[("CYCLO", "PARK_FEED")] = ""
    assert c.park_lines(*c.park_target(), be.poll()) == ["G53 G0 X10 Y20"]
    be.state.homed[1] = False
    assert not c.go_park()
    prefs.set_many({"park_position": ""}, prefs.PATH)
    be.ini.pop(("CYCLO", "PARK_POSITION"))
    assert c.park_target()[0] == {} and not c.go_park()
