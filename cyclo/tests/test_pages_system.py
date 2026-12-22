"""Eigene Seiten unter Status, Ausschalten-Dialog, Startprogramm (ohne LinuxCNC)."""

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "bin"))

import pytest  # noqa: E402

QtWidgets = pytest.importorskip("PyQt5.QtWidgets")

from cyclo import NGC_DIR  # noqa: E402
from cyclo.backend.mock import MockBackend  # noqa: E402
from cyclo.gui import theme  # noqa: E402
from cyclo.gui.mainwindow import Controller, MainWindow  # noqa: E402

REPO = os.path.join(HERE, "..", "..")
PAGE_REAL = os.path.join(REPO, "maschinen", "Mikron", "seiten", "maschine.py")
PAGE_SIM = os.path.join(REPO, "configs", "sim", "cyclo", "cyclo_MikronSIM", "seiten", "maschine_sim.py")


def _spin(app, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def _window(tmp_path, pages):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    os.environ["CYCLO_PAGES"] = ":".join(pages)
    try:
        be = MockBackend(subroutine_path=[NGC_DIR])
        ctrl = Controller(be)
    finally:
        os.environ.pop("CYCLO_PAGES")
    theme.apply(app, ctrl.palette)
    win = MainWindow(ctrl)
    win.resize(1600, 960)
    win.show()
    return app, ctrl, win, be


def test_pages_load_and_follow_status_workspace(tmp_path):
    from cyclo.gui.workspaces import StatusWS

    app, ctrl, win, be = _window(tmp_path, [PAGE_REAL, PAGE_SIM])
    mgr = ctrl.pages
    assert not mgr.errors
    assert [p.title for p in mgr.pages] == ["Maschine", "Maschine"]
    assert "maschine.druckluft-6bar" in mgr.store.types
    assert mgr.store.types["maschine.taster-ein"] == ("bit", "out")
    assert "maschine_sim.test-aus" in mgr.store.types
    ctrl.set_mode("manual")
    _spin(app, 0.3)
    host = next(w for w in win.findChildren(StatusWS) if w.isVisible())
    titles = [host.tabs.tabText(i) for i in range(host.tabs.count())]
    assert titles[-2:] == ["Maschine", "Maschine"]
    # Leuchte folgt dem Pin, MDI-Knopf erst bei eingeschalteter Maschine
    page = mgr.pages[0]
    mgr.store.set("maschine.druckluft-6bar", True)
    page.refresh()
    from cyclo.gui.pages import Led

    assert any(led._on for led in page.root.findChildren(Led))
    btn = next(b for b in page.root.findChildren(QtWidgets.QPushButton) if b.text().startswith("TCP ein"))
    mgr.on_state(be.poll())
    page.refresh()
    assert not btn.isEnabled()
    ctrl.toggle_power()
    mgr.on_state(be.poll())
    page.refresh()
    assert btn.isEnabled()
    # Schalter setzt den Ausgang
    tgl = next(b for b in page.root.findChildren(QtWidgets.QPushButton) if b.text() == "Taster ein")
    tgl.click()
    assert mgr.store.get("maschine.taster-ein") is True
    win.close()


def test_broken_page_shows_error_tab(tmp_path):
    bad = tmp_path / "kaputt.py"
    bad.write_text("TITLE = 'Kaputt'\ndef build(page):\n    page.led('a b', 'ungültiger Pin')\n")
    app, ctrl, win, _ = _window(tmp_path, [str(bad)])
    assert ctrl.pages.errors and "kaputt.py" in ctrl.pages.errors[0]
    assert ctrl.pages.pages[0].title.endswith("(Fehler)")
    win.close()


def test_system_dialog_mock_only_gui_restart(tmp_path):
    from cyclo.gui.system import SystemDialog

    app, ctrl, win, _ = _window(tmp_path, [])
    dlg = SystemDialog(win, real=False)
    enabled = {b.objectName(): b.isEnabled() for b in dlg.findChildren(QtWidgets.QPushButton) if b.objectName()}
    assert enabled["sys_gui"] and not enabled["sys_poweroff"] and not enabled["sys_reboot"]
    win.close()


def test_start_program_reads_ini_and_prestart(tmp_path):
    import lcnc_cyclo_start as start

    ini = tmp_path / "m.ini"
    ini.write_text("[EMC]\nMACHINE = x\n[CYCLO_START]\n# Kommentar\nMESSAGE = a|b\nCHECK = true\nAUTO_START = 1\n"
                   "CHECK_PERIOD = 0.1\n")
    cfg = start.read_ini(str(ini))["CYCLO_START"]
    assert cfg["MESSAGE"] == "a|b" and cfg["CHECK"] == "true"
    assert start.pre_start(str(ini), cfg) is True  # Prüfung ok + AUTO_START -> startet ohne Klick


def test_off_button_hands_over_to_kiosk_session(tmp_path, monkeypatch):
    from cyclo.gui import system

    app, ctrl, win, be = _window(tmp_path, [])
    req = tmp_path / "req"
    monkeypatch.setenv("CYCLO_SESSION_REQUEST", str(req))
    monkeypatch.setattr(ctrl.backend, "name", "LinuxCNC")
    system.run(win, "lcnc_restart", confirm=False)
    assert req.read_text() == "restart\n"
    system.run(win, "poweroff", confirm=False)
    assert req.read_text() == "poweroff\nsystemctl poweroff\n"
    win.close()


def test_files_roots_switch_and_unreachable(tmp_path):
    from cyclo.gui.workspaces import FilesWS

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    a, b = tmp_path / "prog", tmp_path / "server"
    a.mkdir()
    b.mkdir()
    (b / "TEIL.h").write_text("0 BEGIN PGM TEIL MM\n")
    ws = FilesWS(None, str(a), [("Programme", str(a)), ("Server", str(b)), ("Weg", str(tmp_path / "fehlt"))])
    assert ws.root == str(a) and ws.root_buttons[str(a)].isChecked()
    assert ws.set_root(str(b)) and ws.root_buttons[str(b)].isChecked()
    assert not ws.set_root(str(tmp_path / "fehlt"))
    assert ws.root == str(b)


def test_start_program_seeds_runtime_files(tmp_path):
    import lcnc_cyclo_start as start

    ini = tmp_path / "m.ini"
    ini.write_text("[RS274NGC]\nPARAMETER_FILE = m.var\n[EMCIO]\nTOOL_TABLE = m.tbl\n")
    (tmp_path / "m.var.vorlage").write_text("5221 1.0\n")
    (tmp_path / "m.tbl.vorlage").write_text("T1 P1 D6\n")
    (tmp_path / "m.tbl").write_text("T9 P9 D9\n")  # vorhandene Datei bleibt unangetastet
    start.seed_runtime_files(str(ini))
    assert (tmp_path / "m.var").read_text() == "5221 1.0\n"
    assert (tmp_path / "m.tbl").read_text() == "T9 P9 D9\n"


def test_start_program_seeds_fixture_db(tmp_path):
    import lcnc_cyclo_start as start

    ini = tmp_path / "m.ini"
    ini.write_text("[CYCLO]\n")
    (tmp_path / "spannmittel.json.vorlage").write_text('{"version":1}')
    start.seed_runtime_files(str(ini))
    assert (tmp_path / "spannmittel.json").read_text() == '{"version":1}'


def test_config_fixture_templates_load():
    import os
    from cyclo.fixturedb import FixtureDB

    root = os.path.join(os.path.dirname(__file__), "..", "..")
    for rel, mounted in (("configs/sim/cyclo/cyclo_MikronSIM", True), ("maschinen/Mikron", False)):
        db = FixtureDB(os.path.join(root, rel, "spannmittel.json.vorlage"))
        db.load()
        fx = db.fixtures["S1"]
        assert fx["KIND"] == "vise" and fx["JAWSETS"] and fx["MAX_OPEN"] > 300
        assert bool(db.setup.get("FIXTURE")) == mounted


def test_spindle_inhibit_message(tmp_path):
    """M3 mit eingewechseltem Taster: Spindel gesperrt -> eine Meldung, nicht bei jedem Takt."""
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    be = MockBackend(subroutine_path=[NGC_DIR])
    ctrl = Controller(be)
    msgs = []
    ctrl.notifier = lambda kind, text: msgs.append((kind, text))
    st = be.poll()
    st.tool = ctrl.probe_number()
    be.hal.update({"spindle.0.on": True, "spindle.0.inhibit": True})
    for _ in range(3):
        ctrl._inhibit_next = 0.0
        ctrl._spindle_inhibit_step(st)
    assert len(msgs) == 1 and "T99" in msgs[0][1]
    be.hal["spindle.0.on"] = False      # M5 -> nächstes M3 meldet wieder
    ctrl._inhibit_next = 0.0
    ctrl._spindle_inhibit_step(st)
    be.hal["spindle.0.on"] = True
    st.tool = 5
    ctrl._inhibit_next = 0.0
    ctrl._spindle_inhibit_step(st)
    assert len(msgs) == 2 and "inhibit" in msgs[1][1]
    be.hal["spindle.0.inhibit"] = False
    ctrl._inhibit_next = 0.0
    ctrl._spindle_inhibit_step(st)
    assert len(msgs) == 2
    app.processEvents()
