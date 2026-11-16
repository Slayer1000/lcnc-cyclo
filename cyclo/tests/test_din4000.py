"""Import von Herstellerdaten im DIN-4000-XML-Format (synthetische Beispieldaten)."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

from cyclo import din4000  # noqa: E402
from cyclo.tooldb import ToolDB, new_tool  # noqa: E402


def xml(nsm, props, mfr="MUSTER", pid="X1"):
    pp = "".join(f"<Property-Data><PropertyName source=\"din_mk\">{k}</PropertyName><Value>{v}</Value>"
                 f"</Property-Data>" for k, v in props.items())
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE Tool-Data SYSTEM "http://example.invalid/x.dtd">\n'
            f'<Tool-Data><Tool><Main-Data><Manufacturer name="{mfr}">M</Manufacturer><PrimaryId>{pid}</PrimaryId>'
            f'</Main-Data><DIN4000-Data><Category>'
            f'<Category-Data><PropertyName source="din_mk">NSM</PropertyName><Value>{nsm}</Value></Category-Data>'
            f'<Category-Data><PropertyName source="din_mk">BLD</PropertyName><Value>{props.pop("BLD", "")}</Value>'
            f'</Category-Data></Category><Properties>{pp}</Properties></DIN4000-Data></Tool></Tool-Data>')


TORUS = {"BLD": "1", "J21": "4711.008", "J22": "Schaftfräser", "J23": "VHM Schaftfräser Muster", "A1": "8",
         "B2": "19", "B3": "27", "B5": "63", "F21": "4", "F72": "3", "G1": "1", "A5": "7,7", "D7": "0,04", "C13": "--"}


def write(tmp_path, name, nsm, props, **kw):
    p = tmp_path / name
    p.write_text(xml(nsm, dict(props), **kw), encoding="utf-8")
    return str(p)


def test_parse_and_map(tmp_path):
    rec = din4000.parse(write(tmp_path, "a.xml", "DIN4000-82", TORUS))[0]
    assert rec["props"]["A5"] == "7,7" and rec["props"]["BLD"] == "1" and rec["manufacturer"] == "MUSTER"
    d, notes = din4000.to_tool(rec)
    assert (d["TYPE"], d["R"], d["R2"], d["LCUTS"], d["LU"], d["CUT"]) == ("torus", 4.0, 1.0, 19.0, 27.0, 4)
    assert d["NAME"] == "4711.008" and d["ORDER"] == "4711.008" and "63" in d["DOC"]
    assert "C13" not in d["DIN4000"] and d["DIN4000"]["D7"] == "0,04"
    assert any("Länge L" in n for n in notes)


@pytest.mark.parametrize("props,typ,extra", [
    ({"BLD": "1", "A1": "10", "F72": "5"}, "endmill", {}),
    ({"BLD": "2", "A1": "6", "F72": "1", "G1": "3"}, "ball", {"R2": 3.0}),
    ({"BLD": "7", "A1": "6", "F72": "1", "G1": "3"}, "ball", {}),
    ({"BLD": "3", "A1": "12", "E1": "45"}, "chamfer", {"T_ANGLE": 90.0}),
    ({"BLD": "10", "A1": "9,5", "D32": "1,5", "F21": "3"}, "threadmill", {"PITCH": 1.5, "CUT": 3}),
    ({"BLD": "5", "A1": "40", "B2": "4"}, "disc", {"LCUTS": 4.0}),
    ({"BLD": "99", "A1": "5"}, "other", {}),
])
def test_types(tmp_path, props, typ, extra):
    d, _n = din4000.to_tool(din4000.parse(write(tmp_path, "t.xml", "DIN4000-82", props))[0])
    assert d["TYPE"] == typ
    for k, v in extra.items():
        assert d[k] == v


def test_other_list_and_errors(tmp_path):
    d, notes = din4000.to_tool(din4000.parse(write(tmp_path, "b.xml", "DIN4000-81",
                                                   {"J22": "Spiralbohrer", "A1": "8,5", "E1": "118"}))[0])
    assert d["TYPE"] == "drill" and d["R"] == 4.25 and d["T_ANGLE"] == 118.0 and "geraten" in notes[0]
    bad = tmp_path / "c.xml"
    bad.write_text("<x>")
    with pytest.raises(din4000.Din4000Error):
        din4000.parse(str(bad))
    bad.write_text("<a/>")
    with pytest.raises(din4000.Din4000Error):
        din4000.parse(str(bad))


def test_import_and_update(tmp_path):
    db = ToolDB(str(tmp_path / "w.json"), 99)
    db.add(new_tool(1000, NAME="4711.008"))
    f = write(tmp_path, "a.xml", "DIN4000-82", TORUS)
    done = din4000.import_files(db, [f], 1000)
    t = done[0][0]
    assert t == 1001 and done[0][1] == "neu" and db.tools[t]["NAME"] == "4711.008_1001"
    db.tools[t]["L"] = 88.5
    db.tools[t]["NAME"] = "TORUS_D8"
    f2 = write(tmp_path, "b.xml", "DIN4000-82", dict(TORUS, G1="1,5"))
    done = din4000.import_files(db, [f2])
    assert done == [(1001, "aktualisiert", [])]
    assert db.tools[t]["R2"] == 1.5 and db.tools[t]["L"] == 88.5 and db.tools[t]["NAME"] == "TORUS_D8"
    db.save()
    assert ToolDB.open(db.path).tools[t]["DIN4000"]["B5"] == "63"


def test_gui_import(tmp_path):
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from cyclo.gui.tooltables import ToolDbWS

    class C:
        tooldb = ToolDB(str(tmp_path / "w.json"), 99)

        def notify(self, *a):
            pass

    ws = ToolDbWS(C())
    ws.quiet = True
    bad = tmp_path / "bad.xml"
    bad.write_text("kaputt")
    done, errors = ws.import_paths([write(tmp_path, "a.xml", "DIN4000-82", TORUS), str(bad)], 50)
    assert [d[0] for d in done] == [50] and len(errors) == 1 and ws.dirty
    assert ws.current == 50
    app.processEvents()


def test_example_file(tmp_path):
    """Die mitgelieferte Beispieldatei (fiktiver Hersteller) importiert vollständig."""
    f = os.path.join(os.path.dirname(__file__), "..", "examples", "werkzeuge_din4000_beispiel.xml")
    db = ToolDB(str(tmp_path / "w.json"), 99)
    done = din4000.import_files(db, [f], 100)
    assert [t for t, _w, _n in done] == [100, 101, 102, 103, 104]
    assert [db.tools[t]["TYPE"] for t in range(100, 105)] == ["endmill", "torus", "ball", "chamfer", "threadmill"]
    assert db.tools[104]["PITCH"] == 1.25 and db.tools[103]["T_ANGLE"] == 90.0
