"""Bezugspunkt Z setzen ohne aktive Längenkorrektur: Cyclo schaltet vorher G43 ein (wie an der TNC)."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _ctrl():
    from PyQt5.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller

    c = Controller(MockBackend("XYZ"))
    st = c.backend.state
    st.machine_on = True
    st.tool = 2
    c.tools = {2: {"L": 108.683, "R": 5.0}}
    sent = []
    c.backend.mdi = lambda lines: sent.append(list(lines))
    c._mdi_ok = lambda: True
    return c, st, sent


def test_g43_before_datum_when_tlo_off():
    c, st, sent = _ctrl()
    st.tool_length = 0.0  # G49: Korrektur aus
    assert c.set_datum({"Z": 0.0})
    assert sent[-1][0] == "G43" and sent[-1][1].startswith("G10 L20")


def test_no_g43_when_tlo_active_or_xy_only():
    c, st, sent = _ctrl()
    st.tool_length = 108.683
    c.set_datum({"Z": 0.0})
    assert sent[-1] == [sent[-1][0]] and sent[-1][0].startswith("G10 L20")
    st.tool_length = 0.0
    c.set_datum({"X": 0.0, "Y": 0.0})
    assert len(sent[-1]) == 1


def test_inactive_row_uses_tool_length():
    c, st, sent = _ctrl()
    st.tool_length = 0.0
    st.machine = [600.0, 300.0, -358.792] + [0.0] * 6
    c.set_datum({"Z": 0.0}, nr=2)
    assert abs(c.presets.rows[2].values[2] - (-358.792 - 108.683)) < 1e-6
