"""Ablauftest der Oberfläche ohne LinuxCNC (offscreen)."""

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

QtWidgets = pytest.importorskip("PyQt5.QtWidgets")

from tnc7 import NGC_DIR  # noqa: E402
from tnc7.backend.mock import MockBackend  # noqa: E402
from tnc7.gui import theme  # noqa: E402
from tnc7.gui.mainwindow import Controller, MainWindow  # noqa: E402

EX = os.path.join(os.path.dirname(__file__), "..", "examples", "BOHREN_200.h")


def _spin(app, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def test_program_run_moves_execution_cursor(tmp_path):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    be = MockBackend(subroutine_path=[NGC_DIR])
    ctrl = Controller(be)
    app.setStyleSheet(theme.stylesheet(ctrl.palette))
    win = MainWindow(ctrl)
    win.resize(1600, 960)
    win.show()
    ctrl.toggle_power()
    be.home(-1)
    be.set_rapid_override(1.0)
    ctrl.select_run_doc(EX)
    assert ctrl.mode == "run"
    assert not ctrl.run_doc.result.errors
    ctrl.nc_start()
    _spin(app, 2.5)
    st = be.poll()
    assert st.interp in ("reading", "idle")
    assert win.run_ws.edit.exec_line > 0  # Cursor steht auf einem Klartext-Satz
    win.grab().save(str(tmp_path / "run.png"))
    if os.environ.get("TNC_SHOT"):
        win.grab().save(os.environ["TNC_SHOT"])
    ctrl.nc_stop()
    win.close()
