"""Programm-Test: Zeitachse (Bearbeitungszeit) und Abspielen in der Simulation."""

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

from tnc7 import NGC_DIR  # noqa: E402
from tnc7.sim.timing import build_timeline, fmt_time  # noqa: E402
from tnc7.sim.tracer import Tracer  # noqa: E402

GCODE = """G21 G90 G17
T1 M6
G0 X0 Y0 Z10
G1 Z0 F600
G1 X100 F1200
G4 P2
M0
G0 X0
M1
G1 Y60 F600
M2
"""


def test_timeline_feed_rapid_dwell_toolchange_and_stops():
    tr = Tracer([NGC_DIR]).trace_text(GCODE)
    kinds = [e[1] for e in tr.events]
    assert kinds == ["toolchange", "dwell", "stop", "optstop"]
    tl = build_timeline(tr.moves, tr.events, rapid_mm_min=6000, toolchange_s=10)
    # Z10->0 mit 600 = 1 s, X100 mit 1200 = 5 s, Y60 mit 600 = 6 s; Eilgang X100 mit 6000 = 1 s
    assert tl.feed_time == pytest.approx(12.0, abs=1e-6)
    assert tl.rapid_time >= 1.0 - 1e-9  # Eilgang X100 + Anfahrt aus der unbekannten Startlage
    assert tl.other_time == pytest.approx(12.0)  # 10 s Wechsel + 2 s Verweilzeit
    assert sorted(k for k, _ in tl.stops.values()) == ["optstop", "stop"]
    assert tl.index_at(0.0) == 0 and tl.index_at(tl.total + 1) == len(tr.moves)
    assert fmt_time(75) == "01:15" and fmt_time(3725) == "1:02:05"


def _spin(app, t):
    end = time.monotonic() + t
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def test_program_test_playback(tmp_path):
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
    from tnc7.backend.mock import MockBackend
    from tnc7.gui.mainwindow import Controller, MainWindow

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    prog = tmp_path / "t.ngc"
    prog.write_text(GCODE)
    c = Controller(MockBackend(subroutine_path=[NGC_DIR]))
    w = MainWindow(c)
    w.show()
    c.open_in_editor(str(prog))
    _spin(app, 0.4)
    sim = w.prog_sim
    assert sim.timeline is not None and sim.timeline.total > 20
    n = len(sim.doc.trace.moves)
    w._program_test()
    assert sim.testing and sim.play_idx == 0 and sim.view.limit == 0
    # Einzelsatz: genau ein Satz weiter
    sim.player_step()
    assert 0 < sim.play_idx < n
    # Max-Geschwindigkeit: hält bei M0
    sim.speed.setCurrentIndex(len(sim.SPEEDS) - 1)
    sim.player_toggle()
    _spin(app, 0.5)
    assert not sim.playing and sim.play_idx < n and sim.timeline.stops.get(sim.play_idx, ("",))[0] == "stop"
    # weiter: M1 wird ohne Haken übersprungen, läuft bis zum Ende
    sim.player_toggle()
    _spin(app, 0.5)
    assert not sim.playing and sim.play_idx == n
    assert w.prog_ws.edit.exec_line >= 0
    # Springen mit dem Regler und Ende des Tests bei Programmänderung
    sim._seek(0)
    assert sim.play_idx == 0
    c.update_text(c.current_doc, GCODE + "\n")
    _spin(app, 1.0)
    assert not sim.testing and sim.view.limit is None and w.prog_ws.edit.exec_line == -1
    w.close()
