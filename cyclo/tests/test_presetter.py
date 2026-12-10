"""Werkzeugvermessung: Zoller-XML aus dem Ordner übernehmen."""

import os
import shutil
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

from cyclo import presetter  # noqa: E402
from cyclo.tooldb import ToolDB, new_tool  # noqa: E402

EXAMPLE = os.path.join(os.path.dirname(__file__), "..", "examples", "zoller_beispiel.xml")


def zoller(t, z, x, desc="Fraeser", extra=""):
    return (f"<Data><Tool><TNo>{t}</TNo><Description>{desc}</Description>{extra}"
            f"<M><MeasureResult><FieldBaseName>Z</FieldBaseName><CalculatedActualRD>{z}</CalculatedActualRD>"
            f"</MeasureResult><MeasureResult><FieldBaseName>X</FieldBaseName><CalculatedActualDA>{x}"
            f"</CalculatedActualDA></MeasureResult></M></Tool></Data>")


def old(path, s=5):
    t = time.time() - s
    os.utime(path, (t, t))


def test_parse_and_apply(tmp_path):
    recs = presetter.parse_zoller(EXAMPLE)
    assert recs == [{"T": 12, "desc": "Torusfraeser D12 R1", "L": 118.452, "D": 11.986, "name": ""}]
    db = ToolDB(str(tmp_path / "w.json"), 99)
    db.add(new_tool(12, NAME="TORUS", TYPE="torus", L=100.0, R=6.0, R2=1.0, DL=0.02, DR=-0.01))
    db.assign(5, 12)
    msgs = presetter.apply(db, recs + [{"T": 99, "desc": "Taster", "L": 1.0, "D": 4},
                                       {"T": 7, "desc": "Bohrer D8,5", "L": 90.0, "D": 8.5}], exclude={99})
    d = db.tools[12]
    assert (d["L"], d["R"], d["R2"], d["TYPE"]) == (118.452, 5.993, 1.0, "torus") and "DL" not in d and "DR" not in d
    assert 99 not in db.tools and db.tools[7]["NAME"] == "Bohrer_D8,5" and db.tools[7]["TYPE"] == "drill"
    assert "übersprungen" in msgs[1] and "kein Platz" in msgs[2]
    p = tmp_path / "x.xml"
    p.write_text(zoller(3, "50,5", "--"))
    assert presetter.parse_zoller(str(p))[0]["L"] == 50.5 and presetter.parse_zoller(str(p))[0]["D"] is None
    for bad in ("<Data/>", "<Data><Tool><TNo>3</TNo></Tool></Data>", "<Data><Tool><TNo>x</TNo></Tool></Data>", "<"):
        p.write_text(bad)
        with pytest.raises(presetter.PresetterError):
            presetter.parse_zoller(str(p))


def test_watch_moves_and_readonly(tmp_path):
    w = presetter.PresetterWatch(str(tmp_path / "Werkzeugvermessung"), str(tmp_path / "state.json"))
    assert w.ensure()
    f = os.path.join(w.folder, "t12.xml")
    shutil.copy(EXAMPLE, f)
    assert w.pending() == []            # gerade geschrieben -> noch warten
    old(f)
    assert w.pending() == [f]
    w.done(f, True)
    assert w.pending() == [] and len(os.listdir(os.path.join(w.folder, "importiert"))) == 1
    # Ordner nicht beschreibbar: Datei bleibt liegen, wird gemerkt, nach Änderung wieder gelesen
    f2 = os.path.join(w.folder, "t13.xml")
    shutil.copy(EXAMPLE, f2)
    old(f2)
    real = shutil.move
    shutil.move = lambda *a: (_ for _ in ()).throw(OSError("read-only"))
    try:
        w.done(f2, True)
    finally:
        shutil.move = real
    assert os.path.exists(f2) and w.pending() == []
    w2 = presetter.PresetterWatch(w.folder, str(tmp_path / "state.json"))
    assert w2.pending() == []
    old(f2, 2)
    assert w2.pending() == [f2]
    open(os.path.join(w.folder, presetter.TRIGGER), "w").close()
    assert w2.triggered() and not w2.triggered()


def test_controller(tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("HOME", str(tmp_path))
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller
    from cyclo.gui.tooltables import ToolDbWS

    c = Controller(MockBackend("XYZ"))
    assert c.presetter and c.presetter.folder.startswith(str(tmp_path))
    ws = ToolDbWS(c)
    c.tooldb.add(new_tool(12, NAME="TORUS", L=100.0, R=6.0))
    ws._mark()
    f = os.path.join(c.presetter.folder, "a.xml")
    shutil.copy(EXAMPLE, f)
    old(f)
    assert c.presetter_check() == 0                       # ungespeicherte Änderungen: warten
    ws.save()
    assert c.presetter_check() == 1
    assert c.tooldb.tools[12]["L"] == 118.452 and not os.path.exists(f)
    import json
    assert [d["L"] for d in json.load(open(c.tooldb.path))["tools"] if d["T"] == 12] == [118.452]
    app.processEvents()


def test_new_tools_with_info(tmp_path):
    p = tmp_path / "d.xml"
    p.write_text(zoller(800, "95.428", "3.9", desc="3 Schneider Alu CUT",
                        extra="<ToolId>Festool 4mm Domino</ToolId>"))
    recs = presetter.parse_zoller(str(p))
    assert recs[0]["name"] == "Festool 4mm Domino"
    db = ToolDB(str(tmp_path / "w.json"), 40)
    db.add(new_tool(5, NAME="Alt"))
    recs2 = recs + [{"T": 5, "desc": "x", "L": 1.0, "D": 2.0, "name": ""},
                    {"T": 9, "desc": "Bohrer 5", "L": 50.0, "D": 5.0, "name": ""}]
    assert [r["T"] for r in presetter.new_records(db, recs2 + recs)] == [800, 9]
    msgs = presetter.apply(db, recs2, new_info={800: {"NAME": "Domino4", "TYPE": "ball", "P": 3}, 9: None})
    d = db.tools[800]
    assert (d["NAME"], d["TYPE"], d["CUT"], d["L"], d["R"]) == ("Domino4", "ball", 3, 95.428, 1.95)
    assert db.pocket_of(800) == 3 and 9 not in db.tools and "verworfen" in msgs[-1]
    # ohne Rückfrage: Name aus ToolId, Typ geraten
    db2 = ToolDB(None, 40)
    presetter.apply(db2, recs)
    assert db2.tools[800]["NAME"] == "Festool_4mm_Domino" and db2.tools[800]["TYPE"] == "endmill"


def test_controller_asks_for_new_tools(tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setenv("HOME", str(tmp_path))
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller

    c = Controller(MockBackend("XYZ"))
    asked = []
    answer = [None]
    c.presetter_ask = lambda recs: (asked.append([r["T"] for r in recs]), answer[0])[1]
    f = os.path.join(c.presetter.folder, "d.xml")
    with open(f, "w") as fh:
        fh.write(zoller(800, "95.4", "3.9", desc="3 Schneider", extra="<ToolId>Domino</ToolId>"))
    old(f)
    assert c.presetter_check() == 0 and asked == [[800]] and os.path.exists(f)     # „Später“
    assert c.presetter_check() == 0 and len(asked) == 1                            # nicht wieder fragen
    answer[0] = {800: {"NAME": "Domino", "TYPE": "drill", "P": 0}}
    assert c.presetter_check(force=True) == 1 and len(asked) == 2                 # M100 fragt erneut
    assert c.tooldb.tools[800]["TYPE"] == "drill" and not os.path.exists(f)


def test_server_only_on_button(tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setenv("HOME", str(tmp_path))
    from cyclo import prefs
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller

    c = Controller(MockBackend("XYZ"))
    calls = []
    monkeypatch.setattr(c, "presetter_remote_sync", lambda force=False: calls.append(force) or True)
    st = c.backend.poll()
    c._presetter_remote_step(st)
    assert calls == []                              # Vorgabe: nicht im Hintergrund
    c.presetter_read_now()
    assert calls == [True]                          # Softkey „Messwerte einlesen“
    prefs.set_many({"presetter_auto": True}, prefs.PATH)
    try:
        c._remote_next = 0
        c._presetter_remote_step(st)
        assert calls == [True, False]
    finally:
        prefs.set_many({"presetter_auto": False}, prefs.PATH)


def test_folder_only_on_button_or_m100(tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    monkeypatch.setenv("HOME", str(tmp_path))
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller

    c = Controller(MockBackend("XYZ"))
    c.presetter_ask = None
    f = os.path.join(c.presetter.folder, "a.xml")
    shutil.copy(EXAMPLE, f)
    old(f)
    c._presetter_next = 0
    c._poll()
    assert os.path.exists(f) and 12 not in c.tooldb.tools      # nicht im Hintergrund
    open(os.path.join(c.presetter.folder, presetter.TRIGGER), "w").close()   # M100
    c._presetter_next = 0
    c._poll()
    assert not os.path.exists(f) and c.tooldb.tools[12]["L"] == 118.452
    shutil.copy(EXAMPLE, os.path.join(c.presetter.folder, "b.xml"))
    old(os.path.join(c.presetter.folder, "b.xml"))
    c.presetter_read_now()                                     # Softkey „Messwerte einlesen“
    assert not os.path.exists(os.path.join(c.presetter.folder, "b.xml"))


_APP = None


def test_pocket_tool_change(tmp_path, monkeypatch):
    global _APP
    from PyQt5.QtWidgets import QApplication, QMessageBox

    _APP = QApplication.instance() or QApplication([])
    monkeypatch.setenv("HOME", str(tmp_path))
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow
    from cyclo.tooldb import new_tool

    c = Controller(MockBackend("XYZ"))
    w = MainWindow(c)
    c.tooldb.add(new_tool(9952, NAME="Fraeser"))
    c.tooldb.assign(7, 9952)
    c.tooldb_dirty = False
    sent, notes = [], []
    monkeypatch.setattr(c.backend, "mdi", lambda lines: sent.append(list(lines)))
    monkeypatch.setattr(c, "notify", lambda k, t: notes.append((k, t)))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    w.pocket_ws.fill()
    w.pocket_ws.table.setCurrentCell(6, 0)
    c.backend.state.machine_on = False
    w._pocket_tool_change()
    assert not sent and notes[-1][0] == "error"
    c.backend.state.machine_on = True
    w._pocket_tool_change()
    assert sent[-1] == ["T7 M6 G43"]
    w.pocket_ws.table.setCurrentCell(2, 0)                 # leerer Platz
    w._pocket_tool_change()
    assert len(sent) == 1 and notes[-1][0] == "error"
