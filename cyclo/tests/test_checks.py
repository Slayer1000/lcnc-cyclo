"""Einstellbare Prüfungen und Halterkontur in der Simulation."""

import math
import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo import prefs  # noqa: E402
from cyclo.machines import xyzb_fahrstaender  # noqa: E402
from cyclo.sim.dexel import ToolShape, ZMap  # noqa: E402
from cyclo.sim.machinecheck import check_program, holder_part  # noqa: E402
from cyclo.sim.tracer import Tracer  # noqa: E402

STOCK = ((0, 0, -40), (100, 80, 0))
# SK40-Flansch Ø63.6×15.9, darunter Spannzangenfutter Ø40×40 mit Kegel auf Ø30 (20 hoch)
STACK = [(0.0, -15.9, 31.8, 31.8), (-15.9, -55.9, 20.0, 20.0), (-55.9, -75.9, 20.0, 15.0)]
_APP = []


def run(gcode, tool, checks=None):
    t = Tracer().trace_text(gcode)
    zm = ZMap.from_stock(*STOCK)
    if checks is not None:
        zm.checks = frozenset(checks)
    zm.run(t.moves, {1: tool})
    return zm


def tool(L=100.0):
    return ToolShape.from_table({"R": 5, "L": L, "HOLDER_STACK": STACK})


def test_holder_underside():
    import numpy as np

    t = tool()
    u = t.holder_underside(np.array([0.0, 15.0, 17.5, 20.0, 25.0, 31.8, 40.0]))
    assert u[0] == pytest.approx(100 - 75.9)        # Kegelende
    assert u[2] == pytest.approx(100 - 75.9 + 10)   # Kegelmitte
    assert u[4] == pytest.approx(100 - 15.9)        # Flansch
    assert np.isnan(u[6])
    assert t.holder_low == pytest.approx(24.1) and t.holder_radius == pytest.approx(31.8)


def test_holder_hits_and_clears():
    # Schlitz 10 breit, 30 tief: Halter (Unterkante 24.1 über der Spitze, Ø30 unten) setzt auf
    g = "T1\nG0 X-30 Y40 Z5\nG1 Z-30 F100\nG1 X130\nM2\n"
    zm = run(g, tool())
    assert any(e.kind == "holder" and "halter" in e.text.lower() for e in zm.events)
    # längeres Werkzeug: frei
    assert not run(g, tool(L=140)).events
    # Prüfung ausgeschaltet: kein Befund, Abtrag gleich
    zm2 = run(g, tool(), checks={"rapid", "below"})
    assert not zm2.events and float(zm2.h.min()) == pytest.approx(float(zm.h.min()))


def test_holder_into_cleared_pocket_is_fine():
    # Tasche 80×60 in 2-mm-Zustellungen bis 30 tief ausräumen: der Halter taucht in die freie Tasche
    lines = ["T1", "G0 X10 Y10 Z5"]
    for k in range(1, 16):
        z = -2 * k
        lines.append(f"G1 Z{z} F100")
        for y in range(15, 66, 8):
            lines += [f"G1 X10 Y{y}", f"G1 X90 Y{y}"]
        lines.append("G1 X10 Y10")
    zm = ZMap.from_stock((-50, -50, -40), (150, 130, 0))
    t = Tracer().trace_text("\n".join(lines + ["M2"]))
    zm.run(t.moves, {1: ToolShape.from_table({"R": 5, "L": 100, "HOLDER_STACK": [(0, -60, 12, 12)]})})
    assert not [e for e in zm.events if e.kind == "holder"]
    # ohne Ausräumen bei voller Tiefe: Treffer
    zm = ZMap.from_stock((-50, -50, -40), (150, 130, 0))
    t = Tracer().trace_text("T1\nG0 X10 Y40 Z5\nG1 Z-30 F100\nG1 X90\nM2")
    zm.run(t.moves, {1: ToolShape.from_table({"R": 5, "L": 50, "HOLDER_STACK": [(0, -40, 12, 12)]})})
    assert [e for e in zm.events if e.kind == "holder"]


def test_check_filters():
    zm = run("T1\nG0 X50 Y40 Z5\nG0 Z-3\nM2\n", ToolShape(5), checks={"below", "holder"})
    assert zm.events == []
    zm = run("T1\nG0 X50 Y40 Z5\nG1 Z-45 F100\nM2\n", ToolShape(5), checks={"rapid"})
    assert zm.events == []


def test_machinecheck_switches_and_holder_part():
    m = xyzb_fahrstaender()
    t = Tracer().trace_text("G0 X0 Y0 Z100\nG0 X600\nM2\n")
    f = check_program(m, t.moves, {0: {"L": 0, "R": 0}}, datum=(0, 0, -600), check_limits=False)
    assert not any(x.kind == "limit" for x in f)
    t = Tracer().trace_text("G0 X0 Y0 Z100\nG0 B90\nG1 Z-99 F100\nM2\n")
    f = check_program(m, t.moves, {0: {"L": 0, "R": 0}}, datum=(0, 0, -600), check_collision=False)
    assert not any(x.kind == "collision" for x in f)
    hp = holder_part(STACK)
    assert hp.dims == (pytest.approx(-75.9), 31.8, 0.0, 31.8)
    assert holder_part([]) is None


def test_prefs_requires_presets(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "PATH", str(tmp_path / "e.json"))
    assert prefs.enabled("check_collision") and prefs.sim_checks() == {"rapid", "below", "holder"}
    prefs.set_many({"machine_3d": False})
    assert not prefs.enabled("check_collision")       # hängt am 3D-Modell
    assert prefs.get("check_collision") is True       # Häkchen bleibt gespeichert
    prefs.set_many(prefs.PRESETS["basic"])
    assert prefs.sim_checks() == {"rapid", "below"}
    prefs.set_many(prefs.PRESETS["off"])
    assert prefs.sim_checks() == frozenset() and not prefs.enabled("check_limits")
    keys = {o.key for o in prefs.options()}
    assert all(set(p) <= keys for p in prefs.PRESETS.values())


def test_settings_preset_combo_and_recheck(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "PATH", str(tmp_path / "e.json"))
    monkeypatch.setenv("HOME", str(tmp_path))
    from PyQt5.QtWidgets import QApplication

    _APP.append(QApplication.instance() or QApplication([]))
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow, SettingsDialog

    c = Controller(MockBackend("XYZ"))
    w = MainWindow(c)
    d = SettingsDialog(w, False, 11)
    box = w_box = d.check_preset
    assert box.currentData() == "all"
    box.setCurrentIndex(box.findData("work"))
    assert not d.pref_widgets["machine_3d"].isChecked() and not d.pref_widgets["check_collision"].isEnabled()
    d.pref_widgets["check_rapid"].setChecked(False)
    assert w_box.currentData() == ""                  # eigene Auswahl
    prefs.set_many(d.pref_values())
    c.prefsChanged.emit()
    w.prog_sim.set_mode("machine")
    assert not w.prog_sim.mode_box.model().item(2).isEnabled() and w.prog_sim.view.mode != "machine"
    assert c._check_sig == c.check_signature()
    # Halter für Werkzeugdaten
    h = c.holderdb.add(__import__("cyclo.holderdb", fromlist=["new_holder"]).new_holder(
        "", INTERFACE="SK40", SEGMENTS=[{"D": 40, "H": 30}]))
    st = c.holder_stack({"HOLDER": h["ID"]})
    assert st and st[-1][1] == pytest.approx(-(3.2 + 15.9) - 30, abs=0.01)   # SK40: Bund + Flansch
    prefs.set_many({"check_holder": False})
    assert c.holder_stack({"HOLDER": h["ID"]}) is None and c.holder_stack({"HOLDER": h["ID"]}, check=False)
    _close(c, w, d)


def _close(c, *widgets):
    from PyQt5.QtWidgets import QApplication

    c.timer.stop()
    for x in widgets:
        x.close()
        x.deleteLater()
    QApplication.processEvents()


class _Mv:
    def __init__(self, a, b, line=1, kind="feed"):
        self.points, self.kind, self.tool, self.line, self.start_known = [a, b], kind, 1, line, True


def _tilted(tool, moves, checks=None):
    zm = ZMap.from_stock(*STOCK)
    if checks is not None:
        zm.checks = frozenset(checks)
    zm.run(moves, {1: tool})
    return [(e.kind, e.text) for e in zm.events]


def test_tilted_shank_and_holder():
    T = lambda **k: ToolShape.from_table(dict({"R": 5, "L": 80}, **k))  # noqa: E731
    flat = [_Mv((50, -20, -3, 0, 30), (50, 100, -3, 0, 30))]
    assert _tilted(T(LCUTS=20), flat) == []
    plunge = [_Mv((50, 40, 10, 0, 30), (50, 40, -30, 0, 30))]
    ev = _tilted(T(LCUTS=10), plunge)
    assert ev and ev[0][0] == "holder" and "LCUTS" in ev[0][1]
    assert _tilted(T(LCUTS=10), plunge, checks={"rapid", "below"}) == []
    # Halter Ø60 20 mm über der Spitze: bei 45° setzt er auf, senkrecht und bei 10° nicht
    st = [(0.0, -60.0, 30.0, 30.0)]
    for b, hit in ((45, True), (-45, True), (0, False), (10, False)):
        ev = _tilted(T(LCUTS=15, HOLDER_STACK=st), [_Mv((50, -20, -3, 0, b), (50, 100, -3, 0, b))])
        assert bool(ev) == hit, (b, ev)
        if hit:
            assert "halter" in ev[0][1].lower() and "LCUTS" not in ev[0][1]


def test_body_profile():
    t = ToolShape.from_table({"R": 5, "L": 100, "LCUTS": 20, "HOLDER_STACK": STACK})
    prof = t.body_profile()
    assert prof[0] == (20.0, pytest.approx(24.1), 5, 5)          # Schaft bis zur Halterunterkante
    assert prof[-1] == (pytest.approx(24.1), pytest.approx(44.1), 15.0, 20.0)
    assert ToolShape.from_table({"R": 5, "LCUTS": 10}).body_profile() == [(10.0, 40.0, 5, 5)]
    assert ToolShape(5).body_profile() == []


def test_toolbody_profile_and_faces():
    import numpy as np

    from cyclo.sim import toolbody

    pr = toolbody.profile({"R": 5, "L": 120, "LCUTS": 20, "TYPE": "ball"}, STACK)
    parts = [p for p, _ in pr]
    assert parts[0] == toolbody.CUT and toolbody.SHANK in parts and parts.count(toolbody.HOLDER) == 3
    assert pr[0][1][0] == (0.0, 0.0) and pr[0][1][-1] == (20.0, 5)
    assert pr[1][1][-1][0] == pytest.approx(120 - 75.9)         # Schaft bis zur Halterunterkante
    assert [p for p, _ in toolbody.profile({"R": 5, "L": 80}, STACK, with_holder=False)] == [
        toolbody.CUT, toolbody.SHANK]
    drill = toolbody.profile({"R": 3, "L": 50, "TYPE": "drill", "T_ANGLE": 118}, None)
    assert drill[0][1][1][0] == pytest.approx(3 / np.tan(np.radians(59)))
    # Flächen: geschwenkt liegt die Achse wie in der Abtragssimulation bei (-sin B, 0, cos B)
    fl = toolbody.faces(toolbody.profile({"R": 5, "L": 50, "LCUTS": 50}, None), (10, 20, 0), 30.0)
    top = max((f for _, f, _ in fl), key=lambda f: f.mean(axis=0)[2]).mean(axis=0)
    assert top[0] < 10 - 20 and top[2] > 40
    for _, f, n in fl:   # Normalen zeigen von der Achse weg bzw. nach oben/unten
        assert abs(np.linalg.norm(n) - 1) < 1e-9


def test_click_finding_jumps_simulation(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "PATH", str(tmp_path / "e.json"))
    monkeypatch.setenv("HOME", str(tmp_path))
    import time

    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    _APP.append(app)
    from cyclo import NGC_DIR
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow

    c = Controller(MockBackend(subroutine_path=[NGC_DIR]))
    w = MainWindow(c)
    w.show()
    t = 1
    if t not in c.tools:
        c.tools[t] = {"R": 5.0, "L": 50.0, "TYPE": "endmill"}
    src = (f"0 BEGIN PGM K MM\n1 BLK FORM 0.1 Z X+0 Y+0 Z-20\n2 BLK FORM 0.2 X+100 Y+100 Z+0\n"
           f"3 TOOL CALL {t} Z S2000\n4 L X+20 Y+50 Z+10 R0 FMAX\n5 L Z+2 FMAX\n6 L X+80 Z-3 FMAX\n"
           f"7 L Z+50 FMAX\n8 END PGM K MM\n")
    p = tmp_path / "kollision.h"
    p.write_text(src)
    w.prog_sim.set_mode("work")   # Abtrag (Befunde aus der Abtragssimulation)
    c.open_in_editor(str(p))
    end = time.monotonic() + 20
    doc = c.current_doc
    while time.monotonic() < end and not any("Eilgang" in txt for _, txt in doc.findings):
        app.processEvents()
        time.sleep(0.02)
    item = next((it for it in (w.prog_ws.msg.item(i) for i in range(w.prog_ws.msg.count()))
                 if "Eilgang" in it.text()), None)
    assert item is not None, (doc.findings, doc.result and [str(m) for m in doc.result.messages],
                              doc.trace_errors, doc.trace and len(doc.trace.moves), w.prog_sim.isHidden())
    line, text = item.data(Qt.UserRole), item.data(Qt.UserRole + 1)
    gline, pos = doc.finding_pos[(line, text)]
    assert pos is not None
    w.prog_ws._jump_to_message(item)
    sim = w.prog_sim
    assert sim.testing
    mv = doc.trace.moves[sim.play_idx]
    assert mv.line == gline and mv.kind == "rapid"
    assert sim.view.tool_pos is not None and math.dist(sim.view.tool_pos[:3], pos[:3]) < 3.0
    assert not w.prog_sim.isHidden()
    _close(c, w)
