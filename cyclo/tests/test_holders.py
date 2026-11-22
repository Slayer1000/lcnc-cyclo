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


def _iso_dxf(path):
    """Halbschnitt wie ISO 13399-70: Ebene NOCUT, Achse x, Ursprung = Bezugsebene; dazu Kegel (SK3) und
    Rahmen (INFTOTAL), die nicht zählen dürfen."""
    nocut = [((0, 0), (0, 22.2)), ((0, 22.2), (3.2, 22.2)), ((3.2, 22.2), (3.2, 31.8)), ((3.2, 31.8), (7.5, 31.8)),
             ((7.5, 31.8), (9.0, 28.0)), ((9.0, 28.0), (13.0, 28.0)), ((13.0, 28.0), (14.5, 31.8)),  # Greifernut
             ((14.5, 31.8), (19.1, 31.8)), ((19.1, 31.8), (19.1, 16.0)), ((19.1, 16.0), (40.0, 16.0)),
             ((40.0, 16.0), (80.0, 12.0)), ((80.0, 12.0), (80.0, 0)), ((80.0, 0), (0, 0))]
    ents = []
    for a, b in nocut:
        ents.append(["0", "LINE", "8", "NOCUT", "10", str(a[0]), "20", str(a[1]), "11", str(b[0]), "21", str(b[1])])
    ents.append(["0", "LINE", "8", "SK3", "10", "-67", "20", "-12", "11", "0", "21", "-22"])
    ents.append(["0", "LINE", "8", "INFTOTAL", "10", "-110", "20", "90", "11", "150", "21", "90"])
    _dxf(path, ents)


def test_iso13399_dxf(tmp_path):
    p = str(tmp_path / "iso.dxf")
    _iso_dxf(p)
    env = holderimport.load(p)
    assert env.gauge == 0.0 and env.down == 1.0
    segs, gap = env.segments(tol=0.1, fill=10, merge_d=0.5)
    assert gap == 0.0
    assert [round(s["D"], 1) for s in segs] == [44.4, 63.6, 32.0, 32.0]   # Greifernut zugefüllt
    assert [round(s["H"], 1) for s in segs] == [3.2, 15.9, 20.9, 40.0]
    assert segs[-1]["D2"] == pytest.approx(24.0, abs=0.1)
    # eigene SK40-Vorlage (Bund 4 + Flansch 16,1): aus der Datei nur der Teil darunter
    segs, gap = env.segments(tol=0.1, fill=10, merge_d=0.5, skip=20.1)
    assert segs[0]["D"] == pytest.approx(32.0) and sum(s["H"] for s in segs) == pytest.approx(59.9, abs=0.15)
    # ohne Füllen: Nut sichtbar
    segs, _ = env.segments(tol=0.1)
    assert min(s.get("D2", s["D"]) for s in segs[:6]) < 57


def _step_holder(path, mcs=True):
    """Kleines STEP wie ISO 13399: Flansch Ø60×5 ab der Bezugsebene, darunter Ø40×25 (Achse x)."""
    L = []
    n = [100]

    def e(txt):
        n[0] += 1
        L.append(f"#{n[0]}={txt};")
        return n[0]

    def pt(x, y, z):
        return e(f"CARTESIAN_POINT('',({x:.3f},{y:.3f},{z:.3f}))")

    def dr(x, y, z):
        return e(f"DIRECTION('',({x:.1f},{y:.1f},{z:.1f}))")

    xdir = dr(1, 0, 0)
    ydir = dr(0, 1, 0)

    def circle(x, r):
        c = e(f"CIRCLE('',#{e(f'AXIS2_PLACEMENT_3D({chr(39)}{chr(39)},#{pt(x, 0, 0)},#{xdir},#{ydir})')},{r:.3f})")
        v = e(f"VERTEX_POINT('',#{pt(x, r, 0)})")
        e(f"EDGE_CURVE('',#{v},#{v},#{c},.T.)")

    def line(a, b):
        va, vb = e(f"VERTEX_POINT('',#{pt(*a)})"), e(f"VERTEX_POINT('',#{pt(*b)})")
        ln = e(f"LINE('',#{pt(*a)},#{e(f'VECTOR({chr(39)}{chr(39)},#{xdir},1.)')})")
        e(f"EDGE_CURVE('',#{va},#{vb},#{ln},.T.)")

    for x, r in ((0, 30), (5, 30), (5, 20), (30, 20)):
        circle(x, r)
    line((0, 30, 0), (5, 30, 0))
    line((5, 20, 0), (30, 20, 0))
    line((5, 20, 0), (5, 30, 0))
    if mcs:
        line((-60, 0, 10), (0, 0, 22))   # Kegel oberhalb der Bezugsebene: zählt nicht
        e(f"AXIS2_PLACEMENT_3D('MCS',#{pt(0, 0, 0)},#{dr(-1, 0, 0)},#{ydir})")
    with open(path, "w") as fh:
        fh.write("ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\n" + "\n".join(L) + "\nENDSEC;\nEND-ISO-10303-21;\n")


def test_step_native(tmp_path):
    p = str(tmp_path / "h.stp")
    _step_holder(p)
    env = holderimport.load(p)
    assert env.gauge == 0.0 and "MCS" in env.axis
    segs, gap = env.segments()
    assert gap == 0.0
    assert [(round(s["D"], 2), round(s["H"], 2)) for s in segs] == [(60.0, 5.0), (40.0, 25.0)]
    # ohne MCS: Achse aus den Kreisen, Lage über den Flansch
    p2 = str(tmp_path / "h2.stp")
    _step_holder(p2, mcs=False)
    env = holderimport.load(p2)
    assert env.gauge is None
    segs, _ = env.segments()
    assert [round(s["D"]) for s in segs] == [60, 40]


def test_stickout_in_tool_management(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    from PyQt5.QtWidgets import QApplication

    _APP.append(QApplication.instance() or QApplication([]))
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow

    c = Controller(MockBackend("XYZ"))
    w = MainWindow(c)
    h = c.holderdb.add(new_holder("", NAME="ER32", INTERFACE="", SEGMENTS=[{"D": 63.55, "H": 19.1},
                                                                         {"D": 40, "H": 60.9}]))
    c.holderDbChanged.emit()
    tw = w.tool_ws
    t = tw.db.add_tool() if hasattr(tw.db, "add_tool") else None
    if t is None:
        t = max(tw.db.tools or {0: 0}) + 1
        tw.db.tools[t] = {"T": t, "NAME": "TEST", "R": 5.0}
    d = tw.db.tools[t]
    d.pop("L", None)
    d["LCUTS"] = 30.0
    tw.show_tool(t)
    assert not tw.stickout.isEnabled()                 # ohne Halter nichts zu rechnen
    tw.edits["HOLDER"].setCurrentIndex(tw.edits["HOLDER"].findData(h["ID"]))
    assert tw.stickout.isEnabled() and tw.stickout.text() == ""
    tw.stickout.setText("45")
    tw.stickout.textEdited.emit("45")
    tw._stickout_edited()
    d = tw.db.tools[t]
    assert d["L"] == pytest.approx(125.0) and d["L_EST"] is True
    assert "gerechnet" in tw.stickout_hint.text() and tw.edits["L_EST"].isChecked()
    # Auskragung kürzer als die Schneide
    tw.stickout.setText("20")
    tw.stickout.textEdited.emit("20")
    tw._stickout_edited()
    assert d["L"] == pytest.approx(100.0) and "LCUTS" in tw.stickout_hint.text()
    # L von Hand gemessen: nicht mehr gerechnet, Auskragung wird angezeigt
    tw.edits["L"].setText("127.5")
    tw._edited("L")
    assert "L_EST" not in d and tw.stickout.text() == "47.5" and "gerechnet" not in tw.stickout_hint.text()
    # Übersetzer warnt bei gerechneter Länge
    from cyclo.dialog.translator import TranslatorConfig, translate

    r = translate("0 BEGIN PGM X MM\n1 TOOL CALL 7 Z S1000\n2 END PGM X MM\n", "x.h",
                  TranslatorConfig(tools={7: {"R": 5, "L": 125, "L_EST": True}}))
    assert any("gerechnet" in str(m) for m in r.messages)
    _KEEP.append((c, w))
