"""Kalibrieraufbau, Kugel antasten, Pivot-/B-Fehler ausgleichen, Planfräsprogramm."""

import math
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

from cyclo import kincalib as K  # noqa: E402
from cyclo import probing  # noqa: E402
from cyclo.backend.mock import MockBackend, MockSphere  # noqa: E402


def run_probe(be, key, params, s):
    st = be.poll()
    runner = probing.ProbeRunner(be, probing.method(key, params, s, st.actual), s)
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
    return runner.result


@pytest.mark.parametrize("off", [(0, 0), (1.5, -2.0)])
def test_sphere_probe(off):
    be = MockBackend("XYZ")
    be.state.machine_on = True
    be.probe_r = 2.0                         # wahrer Tasterradius
    be.probe_part = MockSphere((300.0, 200.0, -400.0), 25.0)
    be.state.machine[:3] = [300 + off[0], 200 + off[1], -370.0]
    s = probing.ProbeSettings(feed=6000, fast=60000, search=30, retract=1, ball_r=1.9)
    res = run_probe(be, "sphere", {"d": 25.0, "safety": 5.0, "points": 4}, s)
    v = res.values
    assert v["X"] == pytest.approx(300, abs=2e-3) and v["Y"] == pytest.approx(200, abs=2e-3)
    assert v["RB"] == pytest.approx(2.0, abs=2e-3)
    assert v["Z"] == pytest.approx(-400 + (1.9 - 2.0), abs=2e-3)   # Z mit Nenn-Radius: Versatz r_nenn − r_wahr


def test_fit_sphere_and_errors():
    pts = [(1 + 5 * math.cos(a) * math.cos(e), 2 + 5 * math.sin(a) * math.cos(e), 3 + 5 * math.sin(e))
           for a, e in ((0, 0), (1.5, 0.2), (3, -0.4), (4.5, 0.9), (2, 1.3))]
    c, r = K.fit_sphere(pts)
    assert c == pytest.approx((1, 2, 3)) and r == pytest.approx(5)
    with pytest.raises(ValueError):
        K.fit_sphere(pts[:3])


@pytest.mark.parametrize("s_dir", [1.0, -1.0])
def test_solve_pivot(s_dir):
    """Simulierte Maschine: wahre Pivot-Länge +0,3 mm, B-Nullpunkt um 0,02° verdreht."""
    P, T, dP, dB = 103.757, 120.0, 0.3, math.radians(0.02)
    L = P + T
    s = s_dir
    C = (0.0, 0.0)                            # Kugelmitte (wahre Lage) x, z

    def measured(b_deg):
        b = math.radians(b_deg)
        ex = s * ((L + dP) * math.sin(b + dB) - L * math.sin(b))
        ez = (L + dP) * (1 - math.cos(b + dB)) - L * (1 - math.cos(b))
        return (C[0] - ex, C[1] - ez)

    m0 = measured(0)
    samples = [(b, (measured(b)[0] - m0[0], measured(b)[1] - m0[1])) for b in (-60, -30, 0, 30, 60)]
    r = K.solve_pivot(samples, L, s_dir)
    assert r["dP"] == pytest.approx(dP, abs=2e-3) and r["dB_deg"] == pytest.approx(0.02, abs=2e-4)
    with pytest.raises(ValueError):
        K.solve_pivot([(0, (0, 0))], L)


def test_fixture_and_program(tmp_path):
    fx = K.Fixture()
    assert fx.check() == []
    fx.face = (60.0, 20.0, 50.0, 40.0)                   # Kugel bei X95/Y40 steht in der Fläche
    assert any("Kugel" in m for m in fx.check())
    fx.face = (5.0, 5.0, 60.0, 70.0)
    fx.corner = (100.0, 50.0, -500.0)
    assert fx.sphere_machine() == (195.0, 90.0, -440.0)
    p = tmp_path / "k.json"
    fx.save(str(p))
    assert K.Fixture.load(str(p)).corner == (100.0, 50.0, -500.0)
    prog = K.face_program(fx, 12, 3000, 600)
    from cyclo.dialog import Translator, TranslatorConfig
    r = Translator(TranslatorConfig(tools={12: {"R": 5.0, "L": 80.0}})).translate_text(prog + "\n", "K.h")
    assert not r.errors, [e.text for e in r.errors]
    assert "Q386=-0.2" in prog and "L X+5 Y+5 R0 FMAX M99" in prog


def test_calib_page(tmp_path, monkeypatch):
    """Ablauf der Seite Kalibrieren in der Simulation: Ecke, Oberkante, Bezugspunkt, Programm, Länge, Kugel,
    Kinematik."""
    import time

    monkeypatch.setenv("HOME", str(tmp_path))
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from cyclo.backend.mock import MockPart
    from cyclo.gui.mainwindow import Controller, MainWindow
    from cyclo.tooldb import new_tool

    be = MockBackend("XYZB")
    c = Controller(be)
    w = MainWindow(c)
    c.program_dir = str(tmp_path)
    be.machine_on()
    be.home(-1)
    db = c.tooldb
    db.add(new_tool(99, NAME="TASTER", TYPE="probe", R=2.0, L=0.0))
    db.add(new_tool(12, NAME="KALIBRIERFRAESER", TYPE="endmill", R=5.0, L=80.0, CUT=3))
    db.assign(99, 99)
    db.assign(12, 12)
    c.apply_tooldb(save=False)
    be.state.tool = 99
    be.probe_r = 2.0
    ws = w.calib_ws
    fx = c.fixture
    # Klotz 120 × 80 × 40, Ecke bei Maschine X100 Y50, Oberkante Z−500; Kugel Ø25 auf Stiel
    block = MockPart((100.0, 220.0), (50.0, 130.0), (-540.0, -500.0))
    sph = (100 + fx.sphere[0], 50 + fx.sphere[1], -500 + fx.sphere[2])
    be.probe_part = MockSphere(sph, fx.sphere_d, block)

    def wait():
        t0 = time.time()
        while c.probe_busy() and time.time() - t0 < 60:
            be._last -= 0.2
            c._poll()
        c._poll()

    for k in ("feed", "fast"):
        pass
    c.probe_settings = lambda: probing.ProbeSettings(feed=20000, fast=60000, search=30, retract=1, ball_r=2.0)
    be.state.machine[:3] = [90.0, 40.0, -510.0]
    assert ws._probe("corner", {"corner": "--", "offset": 10.0, "inside": False})
    wait()
    be.state.machine[:3] = [130.0, 70.0, -490.0]
    assert ws._probe("top", {"dir": "Z-"})
    wait()
    assert fx.corner == (pytest.approx(100, abs=1e-3), pytest.approx(50, abs=1e-3), pytest.approx(-500, abs=1e-3))
    ws._fill_tools()
    path = ws.make_face_program()
    assert path and os.path.exists(path) and c.run_doc is not None and not c.run_doc.result.errors
    assert ws.face_done() and fx.face_z == pytest.approx(-500.2, abs=1e-3)
    be.probe_part = MockSphere(sph, fx.sphere_d, MockPart((100.0, 220.0), (50.0, 130.0), (-540.0, -500.2)))
    be.state.machine[:3] = [130.0, 70.0, -495.0]
    assert ws.measure_length()
    wait()
    assert ws.last.values["DL"] == pytest.approx(0.0, abs=1e-3)
    be.state.machine[:3] = [sph[0] + 1, sph[1] - 1, sph[2] + 25]
    assert ws._probe("sphere", {"d": fx.sphere_d, "safety": 5.0, "points": 4})
    wait()
    assert fx.sphere_center[0] == pytest.approx(sph[0], abs=2e-3)
    assert ws.last.values["RB"] == pytest.approx(2.0, abs=2e-3)
    # Kinematik: Mock ohne Kinematikfehler -> Kugelmitte bleibt stehen
    for b in (0.0, -30.0, 30.0):
        be.state.actual[4] = b
        be.state.machine[4] = b
        be.state.machine[:3] = [sph[0], sph[1], sph[2] + 25]
        assert ws._probe("kin", {"d": fx.sphere_d, "safety": 5.0, "points": 4})
        wait()
    r = ws.evaluate()
    assert r and abs(r["dP"]) < 1e-2 and abs(r["dB_deg"]) < 1e-2
    # automatischer Ablauf über alle Winkel
    ws.ed_angles.setText("-45, 20, 45")
    ws.ed_clear.setText("40")
    be.state.machine[:3] = [sph[0] + 3, sph[1], sph[2] + 30]
    assert ws.measure_kin_auto()
    wait()
    assert [round(x[0]) for x in ws.samples] == [0, -45, 20, 45]
    assert all(x[1] == pytest.approx(sph[0], abs=2e-3) for x in ws.samples)
    assert "Pivot" in ws.kin_lbl.text()
    assert be.state.actual[4] == pytest.approx(0.0)             # zurück auf B0
    ws.ed_angles.setText("0, 500")
    assert not ws.measure_kin_auto()                          # außerhalb des Verfahrbereichs
    assert os.path.exists(c.fixture_path)
    from cyclo.gui.simulation import fixture_faces
    assert len(fixture_faces(c.machine, fx, {"X": 0, "Y": 0})) > 20 if c.machine else True
    app.processEvents()
