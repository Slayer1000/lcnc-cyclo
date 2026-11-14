"""Bezugspunkttabelle, Bezugspunkt setzen und G-Code-MDI."""

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

from cyclo.backend.mock import MockBackend  # noqa: E402
from cyclo.dialog import TranslatorConfig, translate  # noqa: E402
from cyclo.presets import PresetTable, read_var_file  # noqa: E402


def test_var_file_and_g10_lines(tmp_path):
    var = tmp_path / "t.var"
    var.write_text("5220\t1\n5221\t460\n5222\t231\n5223\t-579\n5241\t1.5\n5250\t30\n")
    offs = read_var_file(str(var))
    assert offs[0][0][:3] == [460, 231, -579] and offs[1][0][0] == 1.5 and offs[1][1] == 30
    pt = PresetTable(str(tmp_path / "doc.json"))
    pt.load_offsets(offs)
    pt.set_doc(1, "Spannung 2")
    assert PresetTable(str(tmp_path / "doc.json")).rows[1].doc == "Spannung 2"
    assert pt.g10(2, {"X": 12.5, "Z": -100}, rot=0) == "G10 L2 P3 X12.5 Z-100 R0"
    assert pt.set_datum({"X": 0, "Z": 5}) == "G10 L20 P0 X0 Z5"
    assert pt.set_datum({"Y": 1}, 4) == "G10 L20 P5 Y1"
    assert pt.update_active(2, [1, 2, 3] + [0] * 6) and pt.active == 1 and pt.rows[1].values[:3] == [1, 2, 3]


def test_cycle_247_selects_table_row():
    for n, g in ((0, "G54"), (1, "G55"), (8, "G59.3")):
        r = translate(f"0 BEGIN PGM T MM\n1 CYCL DEF 247 BEZUGSPUNKT SETZEN ~\n  Q339=+{n} ;BEZUGSPUNKT-NUMMER\n"
                      "2 END PGM T MM\n", "t.h", TranslatorConfig())
        assert not r.errors and g in r.gcode.split()


def test_mock_g10_and_g5x():
    b = MockBackend(axes="XYZB")
    b.machine_on()
    b.state.machine[:3] = [100, 50, -200]
    b.mdi(["G10 L20 P0 X0 Y0 Z10"])
    assert b.state.g5x_offset[:3] == [100, 50, -210]
    b.poll()
    assert b.state.actual[2] == pytest.approx(10)
    b.mdi(["G10 L2 P2 X5 R10", "G55"])
    assert b.state.g5x_index == 2 and b.state.g5x_offset[0] == 5 and b.state.rotation_xy == 10


def test_gui_presets_and_gcode_mdi(tmp_path):
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
    from cyclo import NGC_DIR
    from cyclo.gui.mainwindow import Controller, MainWindow

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    be = MockBackend(axes="XYZB", subroutine_path=[NGC_DIR])
    c = Controller(be)
    w = MainWindow(c)
    w.show()

    def spin(t):
        end = time.monotonic() + t
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.01)

    # ohne Maschine EIN: nichts ändern
    assert not c.set_datum({"X": 0})
    be.machine_on()
    be.home(-1)
    be.state.machine[:3] = [300, 200, -250]
    c.set_mode("manual")
    w._goto_datum_set()
    spin(0.2)
    assert not w.datum_ws.isHidden()
    w.datum_ws.rows["X"][1].setText("0")
    w.datum_ws.rows["Z"][1].setText("10")
    w.datum_ws.apply(["X", "Z"])
    spin(0.2)
    assert c.presets.rows[0].values[0] == 300 and c.presets.rows[0].values[2] == -260
    # nicht aktive Zeile setzen
    w.datum_ws.target.setCurrentIndex(3)  # Bezugspunkt 2
    w.datum_ws.rows["Y"][1].setText("20")
    w.datum_ws.apply(["Y"])
    assert c.presets.rows[2].values[1] == 180 and be.coords[2][0][1] == 180
    # Tabelle: Wert ändern und aktivieren
    w._goto_presets()
    spin(0.2)
    t = w.preset_ws
    t.table.item(1, t.cols.index("X")).setText("12,5")
    spin(0.1)
    assert be.coords[1][0][0] == 12.5
    t.table.selectRow(1)
    t.activate_selected()
    spin(0.2)
    assert be.state.g5x_index == 2 and c.presets.active == 1
    assert t.table.item(1, 0).text() == "▶"
    # G-Code-MDI
    c.set_mode("manual")
    w._select_app("manual", "mdi")
    w._mdi_kind("ngc")
    assert c.mdi_doc.kind == "ngc" and w.mdi_ws.doc is c.mdi_doc
    w.gmdi_ws.entry.setText("G54")
    w.gmdi_ws.execute()
    spin(0.1)
    assert be.state.g5x_index == 1 and w.gmdi_ws.hist.count() == 1
    # NC-Start auf einer Zeile des G-Code-MDI-Programms
    from PyQt5.QtGui import QTextCursor

    w.mdi_ws.edit.setPlainText("G56\nG0 X1\n")
    c.update_text(c.mdi_doc, w.mdi_ws.text())
    w.mdi_ws.edit.setTextCursor(QTextCursor(w.mdi_ws.edit.document().findBlockByNumber(0)))
    c.run_mdi_block()
    assert be.state.g5x_index == 3
    w._mdi_kind("h")
    assert c.mdi_doc.kind == "h"
    w.close()
