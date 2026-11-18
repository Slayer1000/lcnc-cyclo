"""Persönliche Einstellungen, Einstellungsseite mit Reitern, automatisches G43 im Handbetrieb."""

import json
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo import prefs  # noqa: E402

_APP = []


def _app():
    from PyQt5.QtWidgets import QApplication

    if not _APP:
        _APP.append(QApplication.instance() or QApplication([]))
    return _APP[0]


def test_get_set(tmp_path, monkeypatch):
    p = str(tmp_path / "e.json")
    monkeypatch.setattr(prefs, "PATH", p)
    assert prefs.get("auto_g43") is False
    prefs.set_many({"auto_g43": True, "unbekannt": 1})
    assert prefs.get("auto_g43") is True
    assert json.load(open(p)) == {"auto_g43": True}
    prefs.set_many({"auto_g43": False})  # Vorgabe wird nicht gespeichert
    assert json.load(open(p)) == {}


def _ctrl():
    _app()
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller

    c = Controller(MockBackend("XYZ"))
    st = c.backend.state
    st.machine_on, st.tool, st.tool_length = True, 2, 0.0
    c.tools = {2: {"L": 108.683}}
    sent = []
    c.backend.mdi = lambda lines: sent.append(list(lines))
    return c, st, sent


def test_auto_g43(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "PATH", str(tmp_path / "e.json"))
    c, st, sent = _ctrl()
    c.mode = "manual"
    c._auto_g43(st)
    assert sent == []  # Einstellung aus
    prefs.set_many({"auto_g43": True})
    c.mode = "run"
    c._auto_g43(st)
    assert sent == []  # nur im Handbetrieb
    c.mode = "manual"
    c._auto_g43(st)
    c._auto_g43(st)
    assert sent == [["G43"]]  # einmal je Werkzeug
    st.tool_length = 108.683
    st.tool = 3
    c.tools[3] = {"L": 0.0}
    st.tool_length = 0.0
    c._auto_g43(st)
    assert sent == [["G43"]]  # Werkzeug ohne Länge: nichts zu tun


def test_settings_dialog_tabs(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "PATH", str(tmp_path / "e.json"))
    from PyQt5.QtWidgets import QCheckBox

    _app()
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow, SettingsDialog

    w = MainWindow(Controller(MockBackend("XYZ")))
    d = SettingsDialog(w, False, 11)
    titles = [d.tabs.tabText(i) for i in range(d.tabs.count())]
    assert titles[0] == "Darstellung" and "Bedienung" in titles and "Maschine" in titles
    cb = d.pref_widgets["auto_g43"]
    assert isinstance(cb, QCheckBox) and not cb.isChecked()
    cb.setChecked(True)
    assert d.pref_values()["auto_g43"] is True and d.pref_values()["show_sysload"] is False
