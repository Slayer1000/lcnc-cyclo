"""Werkzeugdatenbank, Platztabelle und Übersetzung TOOL CALL -> Platz."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

from cyclo.dialog.translator import Translator, TranslatorConfig  # noqa: E402
from cyclo.tooldb import ToolDB, ToolDBError, new_tool  # noqa: E402

TBL = "T1 P1 D+6.0000 Z+50.0000 ;FRAESER_D6 Schlichten\nT2 P2 D+8.5 Z+80 ;BOHRER_8_5 TANGLE=118\n"


def make(tmp_path):
    (tmp_path / "t.tbl").write_text(TBL)
    db = ToolDB.open(str(tmp_path / "werkzeuge.json"), str(tmp_path / "t.tbl"), 99)
    return db


def test_import_and_roundtrip(tmp_path):
    db = make(tmp_path)
    assert db.tools[1]["NAME"] == "FRAESER_D6" and db.tools[1]["R"] == 3.0 and db.pockets == {1: 1, 2: 2}
    assert db.tools[2]["TYPE"] == "drill" and db.tools[2]["T_ANGLE"] == 118.0
    db.add(new_tool(9952, NAME="TORUS_D52", TYPE="torus", L=120.0, R=26.0, R2=6.0))
    db.assign(7, 9952)
    db.save()
    db2 = ToolDB.open(db.path)
    assert db2.pockets[7] == 9952 and db2.tools[9952]["R2"] == 6.0
    out = tmp_path / "out.tbl"
    db2.write_lcnc(str(out))
    txt = out.read_text()
    assert "T7 P7 D+52.0000 Z+120.0000 ;TORUS_D52 DB=9952 TYPE=torus" in txt
    db2.assign(3, 9952)                         # umsetzen: alter Platz wird frei
    assert db2.pockets.get(7) is None and db2.pocket_of(9952) == 3
    with pytest.raises(ToolDBError):
        db2.assign(100, 1)
    db2.renumber(1, 4711)
    assert db2.pocket_of(4711) == 1 and 1 not in db2.tools


def test_sister_tool(tmp_path):
    db = make(tmp_path)
    db.tools[1].update(TIME1=30, CUR_TIME=31, RT=2)
    assert db.resolve(1)[0] == 2
    db.tools[2]["TL"] = True
    t, notes = db.resolve(1)
    assert t == 2 and len(notes) == 2


def test_translate_tool_call_to_pocket(tmp_path):
    db = make(tmp_path)
    db.add(new_tool(9952, NAME="TORUS_D52", TYPE="torus", L=120.0, R=26.0))
    db.assign(7, 9952)
    db.add(new_tool(5000, NAME="OHNE_PLATZ"))
    cfg = TranslatorConfig(tool_pockets=db.pocket_map(), tool_db=db, tools=db.by_number(), tool_names=db.names())
    pgm = ('0 BEGIN PGM A MM\n1 TOOL CALL 9952 Z S1000\n2 TOOL CALL "FRAESER_D6" Z\n'
           '3 TOOL CALL 5000 Z\n4 END PGM A MM\n')
    r = Translator(cfg).translate_text(pgm, "A.h")
    g = r.gcode
    assert "T7 M6 (Werkzeug 9952 TORUS_D52)" in g and "G43 H7" in g
    assert "T1 M6" in g
    assert any("5000" in m.text and "Platz" in m.text for m in r.errors)
    db.tools[9952].update(TL=True, RT=1)        # gesperrt -> Schwesterwerkzeug 1 auf Platz 1
    r = Translator(cfg).translate_text(pgm, "A.h")
    assert "T7 M6" not in r.gcode and r.gcode.count("T1 M6") == 2


def test_tool_ws(tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from cyclo.gui.tooltables import PocketWS, ToolDbWS

    class C:
        tooldb = make(tmp_path)
        saved = 0

        def notify(self, *a):
            pass

        def apply_tooldb(self, save=True):
            C.saved += 1

    c = C()
    ws, pw = ToolDbWS(c), PocketWS(c)
    assert ws.table.rowCount() == 2 and pw.table.rowCount() == 99
    ws.table.setCurrentCell(0, 0)
    ws.edits["R2"].setText("0,5")
    ws._edited("R2")
    assert c.tooldb.tools[1]["R2"] == 0.5 and ws.dirty
    ws.types.setCurrentRow(1 + list(__import__("cyclo.tooldb", fromlist=["TYPES"]).TYPES).index("drill"))
    assert ws.table.rowCount() == 1
    ws.save()
    assert C.saved == 1 and not ws.dirty
    app.processEvents()


def test_typed_value_saved_without_leaving_field(tmp_path):
    """Softkeys nehmen keinen Fokus: eingetippte Werte müssen trotzdem gespeichert werden (auch 0)."""
    import json

    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])  # noqa: F841
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller
    from cyclo.gui.tooltables import ToolDbWS
    from cyclo.tooldb import ToolDB

    p = str(tmp_path / "werkzeuge.json")
    db = ToolDB(p)
    db.tools = {4: {"T": 4, "NAME": "HSS", "TYPE": "MILL", "L": 141.354, "R": 1.795, "T_ANGLE": 3.0},
                5: {"T": 5, "NAME": "F6", "TYPE": "MILL", "L": 80.0, "R": 3.0}}
    db.save()
    c = Controller(MockBackend("XYZ"))
    c.tooldb = ToolDB.open(p)
    w = ToolDbWS(c)
    w.fill()
    w.show_tool(4)
    w.edits["T_ANGLE"].setText("0")  # getippt, Feld nicht verlassen
    w.edits["ANGLE"].setText("5")
    w.save()
    t4 = {t["T"]: t for t in json.load(open(p))["tools"]}[4]
    assert t4["T_ANGLE"] == 0.0 and t4["ANGLE"] == 5.0
    w.edits["R"].setText("2,5")  # Wechsel auf anderes Werkzeug übernimmt ebenfalls
    w.show_tool(5)
    assert c.tooldb.tools[4]["R"] == 2.5
    w.show_tool(4)
    w.edits["L"].setText("abc")  # keine Zahl: nicht speichern, alter Wert bleibt
    w.save()
    assert {t["T"]: t for t in json.load(open(p))["tools"]}[4]["L"] == 141.354
