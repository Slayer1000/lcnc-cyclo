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


CAD = """0 BEGIN PGM T MM
1 BLK FORM 0.1 Z X+0 Y+0 Z-20
2 BLK FORM 0.2 X+100 Y+100 Z+0
3 TOOL CALL 2 Z S3000
4 ; CAD-MARKE Bohren
5 CYCL DEF 200 BOHREN ~
  Q200=+2 ;SICHERHEITS-ABST.
6 PATTERN DEF ~
  POS1 (X+10 Y+10 Z+0)
7 CYCL CALL PAT FMAX
8 ; CAD-MARKE Planen
9 CYCL DEF 232 PLANEN ~
  Q1=+1
10 L X+0 Y+0 R0 FMAX M99
11 CYCL DEF 14.0 KONTUR
12 CYCL DEF 14.1 KONTURLABEL1
13 CYCL DEF 20 KONTUR-DATEN ~
  Q1=-5
14 CYCL DEF 22 RAEUMEN ~
  Q10=-5
15 CYCL CALL
16 L Z+100 R0 FMAX M30
17 LBL 1
18 L X+0 Y+0
19 LBL 0
20 END PGM T MM
"""


def test_move_units():
    from cyclo.gui.program import move_unit, outline_units

    us = outline_units(CAD)
    assert [u["movable"] for u in us] == [False, True, True, True, True, False, True, False]
    assert us[4]["start"] == 14 and us[4]["end"] == 21             # 14 + 20 + 22 bleiben zusammen
    new, start = move_unit(CAD, 11, -1)                             # Planen vor Bohren, mit CAD-Marke
    ls = new.split("\n")
    assert start == 4 and ls[4] == "8 ; CAD-MARKE Planen" and ls[8] == "4 ; CAD-MARKE Bohren"
    assert sorted(new.split("\n")) == sorted(CAD.split("\n"))
    assert move_unit(CAD, 3, -1) is None                            # nicht über den Programmkopf
    assert move_unit(CAD, 21, 1) is None                            # nicht über M30 hinweg
    assert move_unit(CAD, 22, 1) is None                            # LBL nicht hinter END PGM


def test_outline_move_in_editor():
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller
    from cyclo.gui.program import ProgramWS

    ws = ProgramWS(Controller(MockBackend(axes="XYZ")))
    ws.edit.setPlainText(CAD)
    ws._rebuild_outline()
    app.processEvents()
    assert ws.move_section(15, -2)                                  # Konturtasche ganz nach oben (vor Bohren)
    t = ws.text().split("\n")
    assert t[4].startswith("4 CYCL DEF 14.0") and t[3] == "3 TOOL CALL 2 Z S3000"
    assert [ln.split(" ", 1)[0] for ln in t if ln and not ln.startswith(" ")] == [str(i) for i in range(21)]
    assert ws.outline.selectedItems()[0].text(2).startswith("14")
    ws.edit.undo()                                                  # ein Rückgängig stellt alles wieder her
    assert ws.text() == CAD
    ws._rebuild_outline()
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    it = next(ws.outline.topLevelItem(i) for i in range(ws.outline.topLevelItemCount())
              if ws.outline.topLevelItem(i).text(2).startswith("232"))
    ws.outline.clearSelection()
    it.setSelected(True)
    QTest.keyClick(ws.outline, Qt.Key_Down, Qt.ControlModifier)       # Planen hinter die Konturtasche
    t = [ln for ln in ws.text().split("\n") if "CYCL DEF" in ln and ".1" not in ln]
    assert [ln.split("CYCL DEF ")[1][:3] for ln in t] == ["200", "14.", "20 ", "22 ", "232"]
