"""Gliederung im Programm-Arbeitsbereich."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo.gui.program import outline_items  # noqa: E402

PGM = """0 BEGIN PGM A MM
1 TOOL CALL "NC_SPOT_DRILL_D8" Z S2000 ; Zentrieren
2 CYCL DEF 200 BOHREN ~
  Q200=+2 ;SICHERHEITS-ABST. ~
  Q201=-3 ;TIEFE
3 CYCL CALL
4 CYCL DEF 7.0 NULLPUNKT
5 CYCL DEF 7.1 X+145
6 LBL "W_CS"
7 LBL 0
8 * - Schruppen
9 END PGM A MM
"""


def test_outline_dialog():
    assert outline_items(PGM) == [
        (0, "0", "PGM", "A"), (1, "1", "TOOL CALL", "NC_SPOT_DRILL_D8 Zentrieren"),
        (2, "2", "CYCL DEF", "200 BOHREN"), (6, "4", "CYCL DEF", "7 NULLPUNKT"),
        (8, "6", "LBL", "W_CS"), (10, "8", "*", "Schruppen"), (11, "9", "PGM", "END")]


def test_outline_ngc():
    assert outline_items("o<s1> sub\nT3 M6\n(* Schlichten)\nG1 X1\nM30", ngc=True) == [
        (0, "1", "SUB", "s1"), (1, "2", "TOOL", "T3"), (2, "3", "*", "Schlichten"), (4, "5", "END", "M30")]


def test_outline_click_and_follow():
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller
    from cyclo.gui.program import ProgramWS

    ws = ProgramWS(Controller(MockBackend(axes="XYZ")))
    ws.edit.setPlainText(PGM)
    ws._rebuild_outline()
    app.processEvents()
    assert ws.outline.topLevelItemCount() == 7
    ws.goto_line(ws.outline.topLevelItem(3).data(0, 0x0100))      # 7 NULLPUNKT
    assert ws.current_line() == 6
    ws.goto_line(9)                                                # LBL 0 liegt im Abschnitt von W_CS
    assert ws.outline.selectedItems()[0].text(2) == "W_CS"
