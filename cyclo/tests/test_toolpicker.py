"""Werkzeugauswahl neben dem Programm bei TOOL CALL; Platzzuordnung wirkt sofort."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PyQt5.QtGui import QTextCursor  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402


def test_picker_and_live_pockets(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    app = QApplication.instance() or QApplication([])
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow
    from cyclo.tooldb import new_tool

    c = Controller(MockBackend("XYZ"))
    w = MainWindow(c)
    db = c.tooldb
    for t, n, ty in ((1, "BOHRER_D6", "drill"), (6874, "Test 6874", "endmill"), (12, "OHNE_PLATZ", "torus")):
        db.add(new_tool(t, NAME=n, TYPE=ty, R=3.0, L=50.0))
    db.assign(1, 1)
    w.tool_ws._mark()
    w.tool_ws.save()
    # Platz zuweisen ohne Speichern: Übersetzung kennt ihn trotzdem (Start bleibt gesperrt)
    db.assign(10, 6874)
    w.pocket_ws.changed.emit()
    w.tool_ws._live.timeout.emit()
    assert c.cfg.tool_pockets[6874] == 10 and c.tooldb_dirty

    pws, form = w.prog_ws, w.form_ws
    text = "0 BEGIN PGM T MM\n1 TOOL CALL 1 Z S3000\n2 TOOL CALL Z S100\n3 END PGM T MM"
    pws.edit.setPlainText(text)
    doc = pws.edit.document()
    pws.edit.setTextCursor(QTextCursor(doc.findBlockByNumber(1)))
    assert form.stack.currentWidget() is form.tool_page and form.picker.selected() == 1
    assert form.picker.table.rowCount() == 3
    form.picker.only_pocket.setChecked(True)
    assert form.picker.table.rowCount() == 2
    form.picker.only_pocket.setChecked(False)
    form.picker.search.setText("6874")
    assert form.picker.table.rowCount() == 1
    form.picker.table.setCurrentCell(0, 0)
    form.picker.take()
    assert doc.findBlockByNumber(1).text() == "1 TOOL CALL 6874 Z S3000"
    form.picker.search.clear()
    pws.edit.setTextCursor(QTextCursor(doc.findBlockByNumber(2)))
    for r in range(form.picker.table.rowCount()):
        if form.picker.table.item(r, 0).text() == "12":
            form.picker.table.setCurrentCell(r, 0)
    assert "keinem Platz" in form.picker.detail.text()
    form.picker.take()
    assert doc.findBlockByNumber(2).text() == "2 TOOL CALL 12 Z S100"
    pws.edit.setTextCursor(QTextCursor(doc.findBlockByNumber(0)))
    assert form.stack.currentWidget() is form.cycle_page
    app.processEvents()


def test_picker_in_dialog(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    app = QApplication.instance() or QApplication([])
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow
    from cyclo.tooldb import new_tool

    c = Controller(MockBackend("XYZ"))
    w = MainWindow(c)
    c.tooldb.add(new_tool(9952, NAME="TORUS_D52", TYPE="torus", R=26.0))
    c.apply_tooldb(save=False)
    pws, form = w.prog_ws, w.form_ws
    pws.edit.setPlainText("0 BEGIN PGM T MM\n1 END PGM T MM")
    pws.edit.setTextCursor(QTextCursor(pws.edit.document().findBlockByNumber(0)))
    pws.start_new("TOOL CALL")
    assert form.stack.currentWidget() is form.tool_page
    form.picker.show_for(9952)
    form.picker.take()
    assert pws.dlg is not None and pws.dlg["draft"].values["T"] in ("9952", 9952) and pws.dlg["i"] == 1
    app.processEvents()
