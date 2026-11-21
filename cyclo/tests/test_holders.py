"""Halterdatenbank, Import aus DXF/STL, Oberfläche Tabellen → Halter."""

import math
import os

import numpy as np
import pytest

_APP = []
_KEEP = []

from cyclo.holderdb import INTERFACES, HolderDB, new_holder
from cyclo import holderimport


def test_db_roundtrip_and_stack(tmp_path):
    p = str(tmp_path / "halter.json")
    db = HolderDB.open(p)
    h = db.add(new_holder("", NAME="Spannzange ER32", INTERFACE="SK40",
                          SEGMENTS=[{"D": 50, "H": 40}, {"D": 40, "H": 20, "D2": 30}]))
    assert h["ID"] == "H1"
    st = db.stack(h)
    itf_h = sum(s["H"] for s in INTERFACES["SK40"]["SEGMENTS"])
    assert st[0]["part"] == "interface" and st[-1]["part"] == "holder"
    assert db.length(h) == pytest.approx(itf_h + INTERFACES["SK40"].get("GAP", 0) + 60)
    assert db.max_diameter(h) == pytest.approx(max(63.55, 50))
    assert st[-1]["r1"] == pytest.approx(15)
    db.set_interface("SK40", "SK40 eigen", 1.0, [{"D": 64, "H": 16}])
    db.save()
    db2 = HolderDB.open(p)
    assert db2.holders["H1"]["NAME"] == "Spannzange ER32"
    assert db2.interfaces["SK40"]["SEGMENTS"] == [{"D": 64.0, "H": 16.0}]
    assert db2.length(db2.holders["H1"]) == pytest.approx(1 + 16 + 60)


def _dxf(path, entities, units=4):
    lines = ["0", "SECTION", "2", "HEADER", "9", "$INSUNITS", "70", str(units), "0", "ENDSEC",
             "0", "SECTION", "2", "ENTITIES"]
    for e in entities:
        lines += e
    lines += ["0", "ENDSEC", "0", "EOF"]
    open(path, "w").write("\n".join(lines) + "\n")


def _line(a, b):
    return ["0", "LINE", "8", "0", "10", str(a[0]), "20", str(a[1]), "11", str(b[0]), "21", str(b[1])]


def test_dxf_halfprofile(tmp_path):
    # Halbschnitt: Achse = Y, oben Flansch Ø63.6×15.9, dann Ø40×40, Kegel Ø40→Ø24 auf 20
    pts = [(0, 0), (31.8, 0), (31.8, -15.9), (20, -15.9), (20, -55.9), (12, -75.9), (0, -75.9)]
    ents = [_line(pts[i], pts[i + 1]) for i in range(len(pts) - 1)] + [_line(pts[-1], pts[0])]
    p = str(tmp_path / "h.dxf")
    _dxf(p, ents)
    env = holderimport.load(p)
    segs, gap = env.segments()
    assert gap == pytest.approx(0, abs=0.2)
    assert [round(s["D"], 1) for s in segs] == [63.6, 40.0, 40.0]
    assert segs[2].get("D2") == pytest.approx(24.0, abs=0.1)
    assert sum(s["H"] for s in segs) == pytest.approx(75.9, abs=0.3)


def test_dxf_bulge_arc():
    pts = holderimport._bulge_points((0.0, 0.0), (2.0, 0.0), 1.0)  # Halbkreis
    r = [math.hypot(x - 1, y) for x, y in pts]
    assert max(r) == pytest.approx(1.0, abs=1e-6) and min(r) == pytest.approx(1.0, abs=1e-6)


def test_mesh_cylinder_stack():
    # Zwei Zylinder übereinander als Dreiecksnetz entlang Z: Ø60×10 oben, Ø30×40 darunter
    V, T = [], []

    def cyl(r, z0, z1, n=48):
        b = len(V)
        for i in range(n):
            a = 2 * math.pi * i / n
            V.append((r * math.cos(a), r * math.sin(a), z0))
            V.append((r * math.cos(a), r * math.sin(a), z1))
        for i in range(n):
            j = (i + 1) % n
            T.append((b + 2 * i, b + 2 * j, b + 2 * i + 1))
            T.append((b + 2 * j, b + 2 * j + 1, b + 2 * i + 1))

    cyl(30, 40, 50)
    cyl(15, 0, 40)
    env = holderimport.envelope_mesh(np.array(V, float), np.array(T, int), radii=[30.0, 15.0])
    segs, _gap = env.segments(cut_taper=False)
    assert [round(s["D"]) for s in segs] == [60, 30]
    assert [round(s["H"]) for s in segs] == [10, 40]


def test_holder_ws_smoke(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    from PyQt5.QtWidgets import QApplication

    _APP.append(QApplication.instance() or QApplication([]))
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow

    c = Controller(MockBackend("XYZ"))
    w = MainWindow(c)
    ws = w.holder_ws
    h = ws.new_holder("HSK-A63")
    assert h["ID"] in c.holderdb.holders and ws.dirty
    ws.seg.set_segments([{"D": 42, "H": 50}, {"D": 32, "H": 20}])
    ws._edited()
    assert c.holderdb.holders[h["ID"]]["SEGMENTS"][1] == {"D": 32.0, "H": 20.0}
    assert ws.save() and os.path.exists(c.holderdb.path)
    # Werkzeug bekommt den Halter über die Auswahl
    tw = w.tool_ws
    combo = tw.edits["HOLDER"]
    assert combo.findData(h["ID"]) > 0
    if tw.db.tools:
        t = sorted(tw.db.tools)[0]
        tw.show_tool(t)
        combo.setCurrentIndex(combo.findData(h["ID"]))
        assert tw.db.tools[t]["HOLDER"] == h["ID"]
    ws.view.grab()
    ws.copy_holder()
    assert len(c.holderdb.holders) == 2
    _KEEP.append((c, w))   # erst am Ende freigeben (Qt-Objekte nicht mitten in anderen Tests einsammeln)
