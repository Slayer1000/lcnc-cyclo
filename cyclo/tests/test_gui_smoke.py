"""Ablauftest der Oberfläche ohne LinuxCNC (offscreen)."""

import json
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

QtWidgets = pytest.importorskip("PyQt5.QtWidgets")

from cyclo import NGC_DIR  # noqa: E402
from cyclo.backend.mock import MockBackend  # noqa: E402
from cyclo.gui import theme  # noqa: E402
from cyclo.gui.mainwindow import Controller, MainWindow  # noqa: E402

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
    theme.apply(app, ctrl.palette)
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
    assert win.run_ws.edit.exec_line > 0  # Cursor steht auf einem Dialogsatz
    win.grab().save(str(tmp_path / "run.png"))
    if os.environ.get("CYCLO_SHOT"):
        win.grab().save(os.environ["CYCLO_SHOT"])
    ctrl.nc_stop()
    win.close()


def test_cycle_form_completes_header_only_block(tmp_path):
    """Nur die Kopfzeile "CYCL DEF 200 BOHREN": Werte im Formular -> kompletter Satz, Bestätigen."""
    from PyQt5.QtGui import QTextCursor

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    ctrl = Controller(MockBackend(subroutine_path=[NGC_DIR]))
    win = MainWindow(ctrl)
    win.show()
    ctrl.open_in_editor(EX)
    _spin(app, 0.2)
    e, f = win.prog_ws.edit, win.form_ws
    lines = e.toPlainText().split("\n")
    e.setPlainText("\n".join(lines[:5] + ["5 CYCL DEF 200 BOHREN"] + lines[5:]))
    e.setTextCursor(QTextCursor(e.document().findBlockByNumber(5)))
    _spin(app, 0.2)
    assert f.block[:1] == (5,) and len(f.items) == 9
    f.items[201].setText(2, "-10")
    f.items[206].setText(2, "100")
    _spin(app, 0.2)
    block = e.toPlainText().split("\n")[5:15]
    assert block[0] == "5 CYCL DEF 200 BOHREN ~" and "  Q201=-10 ;Tiefe ~" in block
    assert block[-1].startswith("  Q395=")
    f.items[202].setText(2, "")
    f.confirm()
    assert "Q202" in f.status.text()  # Eingabe fehlt -> nicht übernommen
    f.items[202].setText(2, "2")
    f.confirm()
    _spin(app, 0.1)
    assert e.textCursor().blockNumber() == 15
    # neu eingefügter Zyklus wird mit Verwerfen wieder entfernt
    n = e.document().blockCount()
    e.setTextCursor(QTextCursor(e.document().findBlockByNumber(3)))
    from cyclo.dialog.cycles import template_for
    win.prog_ws.insert_block(template_for(203))
    win.prog_ws.on_cycle_inserted()
    _spin(app, 0.1)
    assert e.document().blockCount() > n
    f.discard()
    _spin(app, 0.1)
    assert e.document().blockCount() == n


def test_form_follows_arrow_keys_back_into_same_cycle(tmp_path):
    """Pfeiltasten aus dem Zyklus heraus und wieder hinein: Formular muss den Zyklus wieder zeigen."""
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QTextCursor
    from PyQt5.QtTest import QTest

    from cyclo.dialog.format import find_cycle_block

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    ctrl = Controller(MockBackend(subroutine_path=[NGC_DIR]))
    win = MainWindow(ctrl)
    win.show()
    ctrl.open_in_editor(EX)
    _spin(app, 0.1)
    e, f = win.prog_ws.edit, win.form_ws
    e.setFocus()
    e.setTextCursor(QTextCursor(e.document().findBlockByNumber(0)))
    for k in [Qt.Key_Down] * 20 + [Qt.Key_Up] * 20 + [Qt.Key_Down] * 8:
        QTest.keyClick(e, k)
        app.processEvents()
        ln = e.textCursor().blockNumber()
        inside = find_cycle_block(e.toPlainText().split("\n"), ln) is not None
        assert inside == (f.block is not None and len(f.items) > 0), ln


def test_form_edits_engrave_text(tmp_path):
    """225 GRAVIEREN: Text-Parameter QS500 im Formular ändern."""
    from PyQt5.QtGui import QTextCursor

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    ctrl = Controller(MockBackend(subroutine_path=[NGC_DIR]))
    win = MainWindow(ctrl)
    win.show()
    ctrl.open_in_editor(os.path.join(os.path.dirname(__file__), "..", "examples", "GRAVIEREN.h"))
    _spin(app, 0.2)
    e, f = win.prog_ws.edit, win.form_ws
    start = next(i for i, ln in enumerate(e.toPlainText().split("\n")) if "CYCL DEF 225" in ln)
    e.setTextCursor(QTextCursor(e.document().findBlockByNumber(start)))
    _spin(app, 0.2)
    assert f.items[500].text(2) == '"LCNC CYCLO"'
    f.items[500].setText(2, "Teil 7")
    _spin(app, 0.2)
    assert '  QS500="Teil 7" ;Text ~' in e.toPlainText().split("\n")
    assert f.items[500].text(0) == ""  # keine Fehlermarke für Text


def test_label_cycle_preview_and_counter(tmp_path):
    """2225 BESCHRIFTEN: Formular zeigt den fertigen Text mit Größe; Meldung nach der Beschriftung
    zählt weiter und erscheint nicht als Rohtext."""
    import shutil

    from PyQt5.QtGui import QTextCursor

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    ctrl = Controller(MockBackend(subroutine_path=[NGC_DIR]))
    win = MainWindow(ctrl)
    win.show()
    prog = str(tmp_path / "BESCHRIFTEN.h")
    shutil.copy(os.path.join(os.path.dirname(__file__), "..", "examples", "BESCHRIFTEN.h"), prog)
    ctrl.open_in_editor(prog)
    _spin(app, 0.2)
    e, f = win.prog_ws.edit, win.form_ws
    start = next(i for i, ln in enumerate(e.toPlainText().split("\n")) if "CYCL DEF 2225" in ln)
    e.setTextCursor(QTextCursor(e.document().findBlockByNumber(start)))
    _spin(app, 0.2)
    assert 'Vorschau: "SN 0001 ' in f.info.text() and "× 5.0 mm" in f.info.text()
    doc = next(d for d in ctrl.docs if d.path == prog)
    ctrl.run_doc = doc
    ctrl.label_store = str(tmp_path / "beschriften_zaehler.json")
    shown = []
    ctrl.notify = lambda kind, text: shown.append(text)
    assert ctrl._label_done("CYCLO-ZAEHLER 1 3 1")
    assert not ctrl._label_done("irgendeine Meldung")
    import socket

    assert ctrl._labels[prog] == {"start": 1, "next": 4, "host": socket.gethostname()}
    assert json.load(open(ctrl.label_store))[prog]["next"] == 4  # sofort gespeichert
    assert shown and "CYCLO-ZAEHLER" not in shown[0]
    ctrl.compile(doc)
    assert "(MSG,CYCLO-ZAEHLER 1 4 1)" in doc.result.gcode_lines
    # Lauf mit drei Teilen, Abbruch nach dem ersten: nur dessen Nummer ist verbraucht
    assert ctrl._label_done("CYCLO-ZAEHLER 1 4 1")
    ctrl.compile(doc)
    assert [l for l in doc.result.gcode_lines if l.startswith("(MSG,")][0] == "(MSG,CYCLO-ZAEHLER 1 5 1)"
    # Zählerdatei von einem anderen Rechner: gesperrt statt doppelter Nummern
    ctrl._labels[prog]["host"] = "andere-maschine"
    ctrl.compile(doc)
    assert doc.result.errors and "andere-maschine" in str(doc.result.errors[0])


def test_help_opens_context_page(tmp_path):
    """? / F1: Hilfe zur Betriebsart, im Formular direkt zum Zyklus."""
    from PyQt5.QtGui import QTextCursor

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    ctrl = Controller(MockBackend(subroutine_path=[NGC_DIR]))
    win = MainWindow(ctrl)
    win.show()
    ctrl.set_mode("manual")
    d = win._help()
    assert d.current == "04_manuell.md" and "Bezugspunkt setzen" in d.view.toPlainText()
    ctrl.open_in_editor(EX)
    _spin(app, 0.2)
    e = win.prog_ws.edit
    n = next(i for i, ln in enumerate(e.toPlainText().split("\n")) if "CYCL DEF 200" in ln)
    e.setTextCursor(QTextCursor(e.document().findBlockByNumber(n)))
    _spin(app, 0.2)
    d = win._help()
    assert d.current == "07_zyklen.md" and d.view.verticalScrollBar().value() > 0
    d.close()


def _help_dirs():
    from cyclo.gui.help import HELP_DIR, HELP_ROOT

    langs = sorted(d for d in os.listdir(HELP_ROOT) if os.path.isdir(os.path.join(HELP_ROOT, d)))
    return [HELP_DIR] + [os.path.join(HELP_ROOT, d) for d in langs]


def _anchors(md_text):
    """IDs, die das Hilfe-Fenster als Sprungziel kennt: feste <a id> und Überschriften (toc)."""
    import re as _re

    import markdown

    html = markdown.markdown(md_text, extensions=["tables", "fenced_code", "toc"])
    return set(_re.findall(r'<a id="([^"]+)"', md_text)) | set(_re.findall(r'<h[1-6] id="([^"]+)"', html))


def test_help_pages_and_images_exist():
    import re as _re

    from cyclo.gui.help import HELP_DIR
    from cyclo.dialog.cycles import IMPLEMENTED

    pytest.importorskip("markdown")
    de_pages = sorted(f for f in os.listdir(HELP_DIR) if f.endswith(".md"))
    for d in _help_dirs():
        pages = sorted(f for f in os.listdir(d) if f.endswith(".md"))
        assert pages == de_pages, d       # jede Sprache hat dieselben Seiten
        text = {p: open(os.path.join(d, p), encoding="utf-8").read() for p in pages}
        anchors = {p: _anchors(t) for p, t in text.items()}
        for p, t in text.items():
            for target, _, anchor in _re.findall(r"\]\(([^)#\s]*\.(?:md|png|svg))?(#([^)\s]+))?\)", t):
                if not target and not anchor:
                    continue
                path = os.path.normpath(os.path.join(d, target)) if target else os.path.join(d, p)
                assert os.path.exists(path), (d, p, target)
                if anchor and path.endswith(".md"):
                    have = anchors[os.path.basename(path)] if os.path.dirname(path) == d else _anchors(open(path, encoding="utf-8").read())
                    assert anchor in have, (d, p, target, anchor)
        for n in IMPLEMENTED:
            assert f'<a id="zyklus-{n}"></a>' in text["07_zyklen.md"], (d, n)
        # Sprungziele aus der Oberfläche (F1 / ?)
        assert "bezugspunkte" in anchors["06_tabellen.md"], d


def test_help_language(tmp_path):
    """Hilfe in der Sprache der Oberfläche, fehlende Seite deutsch, Sprung zwischen den Sprachen."""
    from PyQt5 import QtCore

    from cyclo import i18n
    from cyclo.gui import help as h

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    old = i18n.current()
    try:
        i18n.set_language("en")
        assert h.help_dir() == os.path.join(h.HELP_ROOT, "en")
        assert h.page_path("04_manuell.md").startswith(os.path.join(h.HELP_ROOT, "en"))
        assert h.page_path("gibt_es_nicht.md").startswith(h.HELP_DIR)
        d = h.HelpDialog()
        d.show_page("06_tabellen.md", "bezugspunkte")
        assert "datum table" in d.view.toPlainText()
        d._link(QtCore.QUrl("../../hilfe/README.md"))
        assert d.current_path == os.path.join(h.HELP_DIR, "README.md")
        d._link(QtCore.QUrl("../help/en/README.md"))
        assert d.current_path == os.path.join(h.HELP_ROOT, "en", "README.md")
        d._link(QtCore.QUrl("02_programmieren.md#structure"))
        assert d.current_path == os.path.join(h.HELP_ROOT, "en", "02_programmieren.md")
        d.close()
        i18n.set_language("de")
        assert h.help_dir() == h.HELP_DIR
    finally:
        i18n.set_language(old)


def test_simulation_travel_envelope(tmp_path):
    """Verfahrweg als Quader: Grenzen − Nullpunkt, Z zusätzlich − Werkzeuglänge; außerhalb erkannt."""
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    os.environ["CYCLO_MACHINE"] = "mikron"
    try:
        be = MockBackend(axes="XYZB", subroutine_path=[NGC_DIR])
        ctrl = Controller(be)
        win = MainWindow(ctrl)
        win.show()
        ctrl.open_in_editor(EX)
        _spin(app, 0.3)
        sim = win.prog_sim
        sim.btn_env.setChecked(True)
        _spin(app, 0.2)
        (mn, mx) = sim.view.envelope
        assert mn[0] == -460 and mx[1] == 524 - 231
        assert mn[2] == -580 + 579 - sim.view.tool_len
        be.machine_on()
        be.home(-1)
        ctrl.write_preset(0, {"X": 1000.0})
        ctrl.select_run_doc(EX)
        ctrl.set_mode("run")
        win.run_sim.btn_env.setChecked(True)
        _spin(app, 0.4)
        (mn, mx) = win.run_sim.view.envelope
        assert mn[0] == -1000 and mx[0] == 25
        win.run_sim.view.grab()  # zeichnet inkl. Prüfung
        from PyQt5.QtGui import QImage, QPainter

        img = QImage(400, 300, QImage.Format_ARGB32)
        p = QPainter(img)
        assert win.run_sim.view._paint_envelope(p) is True
        p.end()
    finally:
        os.environ.pop("CYCLO_MACHINE", None)


def test_matrix_keyboard_via_pty(tmp_path):
    """Maschinentastatur: Ereigniszeilen über ein Pseudo-Terminal wie vom Giga."""
    import pty

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    master, slave = pty.openpty()
    os.environ["CYCLO_KEYBOARD"] = os.ttyname(slave)
    try:
        ctrl = Controller(MockBackend(subroutine_path=[NGC_DIR]))
        win = MainWindow(ctrl)
        win.show()
        kb = win.matrix
        assert kb is not None and kb.fd is not None
        _spin(app, 0.1)
        assert os.read(master, 16) == b"?"  # Kennung angefragt

        def send(text):
            os.write(master, text.encode())
            _spin(app, 0.15)

        send("I TE420-GIGA 1\nP 80 120\n")
        assert kb.ident == "TE420-GIGA 1"
        assert win.oem.sliders["F"].value() == 80 and win.oem.sliders["S"].value() == 120
        # Betriebsarttasten
        send("D Load_Prog\nU Load_Prog\n")
        assert ctrl.mode == "program"
        send("D Load_Programm\n")
        assert ctrl.mode == "run" and not ctrl.single_block
        send("D Load_Einzelsatz\n")
        assert ctrl.mode == "run" and ctrl.single_block
        send("D Load_Hand\n")
        assert ctrl.mode == "manual" and ctrl.app_key == "mdi"
        # L im Programmieren startet den Dialog-Eingabe
        ctrl.open_in_editor(EX)
        _spin(app, 0.2)
        e = win.prog_ws.edit
        e.setFocus()
        n0 = e.document().blockCount()
        send("D Linear\n")
        assert win.prog_ws.dlg is not None and e.document().blockCount() == n0 + 1
        send("D Achse_X\n")  # Achstaste tippt X in die Dialogeingabe
        assert "X" in win.prog_ws.dbar.input.text().upper()
        send("D Zentrieren_Num_Pad\n")  # Ist-Position übernehmen
        assert win.prog_ws.dbar.input.text().upper().replace(" ", "").startswith("X+") or \
            win.prog_ws.dbar.input.text().upper().replace(" ", "").startswith("X-")
        win.prog_ws._cancel_dialog()
        # Ab- und Anstecken
        os.close(master)
        _spin(app, 0.2)
        assert kb.fd is None
    finally:
        os.environ.pop("CYCLO_KEYBOARD", None)


def test_matrix_requests_pots_after_ident():
    """Ohne Potiwerte nach der Kennung fragt die Oberfläche mit 'S' nach (ältere Firmware)."""
    import pty

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from cyclo.gui.matrixkbd import MatrixKeyboard

    master, slave = pty.openpty()
    kb = MatrixKeyboard(os.ttyname(slave))
    _spin(app, 0.05)
    assert os.read(master, 16) == b"?"
    os.write(master, b"I TE420-GIGA 1\n")
    _spin(app, 0.2)
    assert os.read(master, 16) == b"S"
    os.write(master, b"P 100 90\n")
    _spin(app, 0.1)
    assert kb.last_pots == (100, 90)
    kb.close()
    os.close(master)



def test_window_never_wider_than_needed():
    """Dialogzeile, Schnittansicht, breite Kopfzeilen und ausgeblendete Anwendungen dürfen das
    Fenster nicht verbreitern (vorher schoben sie den rechten Rand aus dem Bildschirm)."""
    from types import SimpleNamespace

    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow
    from cyclo.gui.program import DialogBar
    from cyclo.gui.simulation import SimulationWS

    c = Controller(MockBackend("XYZ"))
    w = MainWindow(c)
    w.resize(1280, 800)
    w.show()
    for mode in ("program", "manual", "run", "tables", "files"):
        c.set_mode(mode)
        app.processEvents()
        assert w.minimumSizeHint().width() <= 1280, mode
    c.set_mode("program")
    step = SimpleNamespace(prompt="Werkzeug-Nummer / Name?", choices=[], kind="text", key="T",
                           hint="Nummer oder Name aus der Werkzeugtabelle " * 4)
    for bar in w.findChildren(DialogBar):
        bar.show_step("TOOL CALL", step, "2")
    for sim in w.findChildren(SimulationWS):
        sim._set_section("X")
    app.processEvents()
    assert w.minimumSizeHint().width() <= 1280
    assert w.width() <= 1280


def test_overflow_bar():
    from PyQt5.QtWidgets import QApplication, QPushButton, QSlider

    app = QApplication.instance() or QApplication([])
    from cyclo.gui.frame import OverflowBar

    bar = OverflowBar()
    bs = [QPushButton(f"Knopf {i}") for i in range(6)]
    for b in bs:
        bar.addWidget(b)
    sl = QSlider()
    sl.hide()  # von der Anwendung ausgeblendet: bleibt aus
    bar.addWidget(sl)
    bar.resize(2000, 30)
    bar.show()
    app.processEvents()
    assert all(b.isVisible() for b in bs) and not bar.more.isVisible() and not sl.isVisible()
    bar.resize(300, 30)
    app.processEvents()
    assert bar.more.isVisible() and not all(b.isVisible() for b in bs) and bs[0].isVisible()
    bar._fill_menu()
    texts = [a.text() for a in bar.more.menu().actions()]
    assert "Knopf 5" in texts and "Knopf 0" not in texts
    clicked = []
    bs[5].clicked.connect(lambda: clicked.append(1))
    next(a for a in bar.more.menu().actions() if a.text() == "Knopf 5").trigger()
    assert clicked == [1]
    sl.show()  # Anwendung blendet wieder ein: wird berücksichtigt
    bar.resize(2000, 30)
    app.processEvents()
    app.processEvents()
    assert sl.isVisible()
    assert bar.minimumSizeHint().width() < 100


def test_free_text_edit_defers_compile(tmp_path):
    """Freier Texteditor: nur Rohteil sofort, Übersetzung erst beim Einschalten des Dialog-Editors."""
    import shutil

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    be = MockBackend(subroutine_path=[NGC_DIR])
    ctrl = Controller(be)
    theme.apply(app, ctrl.palette)
    win = MainWindow(ctrl)
    win.show()
    path = str(tmp_path / "B.h")
    shutil.copy(EX, path)
    ctrl.open_in_editor(path)
    doc = ctrl.current_doc
    _spin(app, 0.3)
    calls = []
    orig = ctrl.compile
    ctrl.compile = lambda d, force=False: (calls.append(d), orig(d, force))[1]
    win.prog_ws.btn_dialog.setChecked(False)
    text = win.prog_ws.text()
    new = text.replace("BLK FORM 0.2 X+100", "BLK FORM 0.2 X+120", 1)
    assert new != text
    win.prog_ws.edit.setPlainText(new)
    _spin(app, 0.8)
    assert calls == []                      # nicht neu übersetzt
    assert doc.stale
    assert doc.result.stock["max"][0] == pytest.approx(120)   # Rohteil sofort
    assert win.prog_ws._stale
    win.prog_ws.btn_dialog.setChecked(True)  # Dialog-Editor ein -> jetzt berechnen
    _spin(app, 0.3)
    assert calls and not doc.stale
    assert not win.prog_ws._stale
    win.close()
