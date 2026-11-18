"""Maschinenparameter: INI lesen/ändern ohne Formatverlust, Dialog mit Schlüsselzahl."""

import os
import shutil
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))

import pytest  # noqa: E402

from cyclo import machineparams as mp  # noqa: E402

MIKRON = os.path.join(HERE, "..", "..", "maschinen", "Mikron", "Mikron.ini")


def _copy(tmp_path):
    p = tmp_path / "Mikron.ini"
    shutil.copy(MIKRON, p)
    return str(p)


def test_read_mikron_params(tmp_path):
    ini = mp.IniText(_copy(tmp_path))
    ps = {(p.section, p.key): p for p in mp.build_params(ini)}
    assert ps[("TRAJ", "MAX_LINEAR_VELOCITY")].shown() == "4200"       # 70 mm/s -> mm/min
    assert ps[("AXIS_X", "MAX_VELOCITY")].shown() == "7800"
    assert ps[("AXIS_X", "MAX_LIMIT")].shown() == "1025.0"                # wie in der INI
    assert ps[("JOINT_3", "BACKLASH")].value is None                    # B: nicht gesetzt
    assert ps[("CHANGE_POSITION", "Z")].shown() == "-300"
    assert {p.group for p in ps.values()} >= {"Achse X", "Achse B", "Bahn", "Werkzeugwechsel"}
    assert "Achse W" not in {p.group for p in ps.values()}  # xyzbh-kins: keine Hilfsachsen mehr


def test_write_keeps_rest_of_file(tmp_path):
    path = _copy(tmp_path)
    before = open(path).read().split("\n")
    ini = mp.IniText(path)
    ps = {(p.section, p.key): p for p in mp.build_params(ini)}
    ps[("TRAJ", "MAX_LINEAR_VELOCITY")].new = "6000"
    ps[("JOINT_3", "BACKLASH")].new = "0,01"                            # fehlt -> wird eingefügt
    changed = mp.apply(ini, [ps[("TRAJ", "MAX_LINEAR_VELOCITY")], ps[("JOINT_3", "BACKLASH")]])
    assert len(changed) == 2
    backup = ini.save()
    assert os.path.exists(backup)
    after = open(path).read().split("\n")
    diff = [ln for ln in after if ln not in before]
    assert sorted(diff) == ["BACKLASH = 0.01", "MAX_LINEAR_VELOCITY = 100"]
    again = mp.IniText(path)
    assert again.get("TRAJ", "MAX_LINEAR_VELOCITY") == "100"
    assert again.get("JOINT_3", "BACKLASH") == "0.01"
    assert again.get("AXIS_X", "MAX_VELOCITY") == "130"                 # gleicher Schlüssel anderer Abschnitt unberührt


def test_dialog_unlock_levels(tmp_path):
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
    from cyclo.gui.paramdialog import ParamDialog

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    path = _copy(tmp_path)

    class Ctrl:
        ini_path = path

        @staticmethod
        def ini_value(sec, key, default=None):
            return default

    dlg = ParamDialog(None, Ctrl)
    assert not dlg.save_btn.isEnabled()
    dlg.code.setText("123")
    dlg._unlock()
    assert dlg.unlocked == {mp.USER}
    dlg.code.setText("1234")
    dlg._unlock()
    assert mp.MACHINE in dlg.unlocked and dlg.save_btn.isEnabled()
    dlg.close()


def test_halshow_watchlists_offered(tmp_path, monkeypatch):
    from cyclo.gui import paramdialog

    (tmp_path / "m.ini").write_text("[EMC]\n")
    (tmp_path / "achsen.halshow").write_text("pin+joint.0.pos-fb\n")
    monkeypatch.setattr(paramdialog.shutil, "which", lambda exe: "/usr/bin/" + exe)
    titles = {t: c for t, c in paramdialog.tools(str(tmp_path / "m.ini"))}
    assert titles["HAL-Anzeige: achsen"] == ["halshow", str(tmp_path / "achsen.halshow")]
    assert "HAL-Anzeige (halshow)" in titles
