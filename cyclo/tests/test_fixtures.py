"""Spannmittel: STEP-Körper, Bezugssystem aus den Backen, Aufspannung, Kollision, Oberfläche."""

import os

import numpy as np
import pytest

from cyclo import fixtureimport as fi
from cyclo.fixturedb import FixtureDB, new_fixture, placement

_APP = []


def _step_boxes(path, boxes):
    """STEP mit Quadern als Volumenkörper: boxes = [(Name, (x0,y0,z0), (x1,y1,z1))]."""
    L = []
    n = [10]

    def e(txt):
        n[0] += 1
        L.append(f"#{n[0]}={txt};")
        return n[0]

    dirs = {}

    def d(v):
        if v not in dirs:
            dirs[v] = e(f"DIRECTION('',({v[0]:.1f},{v[1]:.1f},{v[2]:.1f}))")
        return dirs[v]

    solids = []
    for name, lo, hi in boxes:
        P = {(i, j, k): (hi[0] if i else lo[0], hi[1] if j else lo[1], hi[2] if k else lo[2])
             for i in (0, 1) for j in (0, 1) for k in (0, 1)}
        V = {key: e(f"VERTEX_POINT('',#{e('CARTESIAN_POINT({0},({1:.3f},{2:.3f},{3:.3f}))'.format(chr(39)*2, *p))})")
             for key, p in P.items()}
        edges = {}

        def edge(a, b):
            if (a, b) in edges:
                return edges[(a, b)], ".T."
            if (b, a) in edges:
                return edges[(b, a)], ".F."
            pa, pb = np.array(P[a]), np.array(P[b])
            dv = tuple(np.sign(pb - pa).astype(int))
            ln = e(f"LINE('',#{e('CARTESIAN_POINT({0},({1:.3f},{2:.3f},{3:.3f}))'.format(chr(39)*2, *P[a]))},"
                   f"#{e(f'VECTOR({chr(39)*2},#{d(dv)},1.)')})")
            edges[(a, b)] = e(f"EDGE_CURVE('',#{V[a]},#{V[b]},#{ln},.T.)")
            return edges[(a, b)], ".T."

        faces = []
        # Ecken je Fläche gegen den Uhrzeigersinn von außen gesehen
        quads = [((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0), (0, 0, -1)),
                 ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1), (0, 0, 1)),
                 ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1), (0, -1, 0)),
                 ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0)),
                 ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0), (-1, 0, 0)),
                 ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1), (1, 0, 0))]
        for *cs, nrm in quads:
            oes = []
            for k in range(4):
                ec, ori = edge(cs[k], cs[(k + 1) % 4])
                oes.append(e(f"ORIENTED_EDGE('',*,*,#{ec},{ori})"))
            loop = e("EDGE_LOOP('',(" + ",".join(f"#{o}" for o in oes) + "))")
            bound = e(f"FACE_OUTER_BOUND('',#{loop},.T.)")
            o = e("CARTESIAN_POINT('',({0:.3f},{1:.3f},{2:.3f}))".format(*P[cs[0]]))
            ref = (1, 0, 0) if abs(nrm[0]) < 0.5 else (0, 1, 0)
            pl = e(f"PLANE('',#{e(f'AXIS2_PLACEMENT_3D({chr(39)*2},#{o},#{d(nrm)},#{d(ref)})')})")
            faces.append(e(f"ADVANCED_FACE('',(#{bound}),#{pl},.T.)"))
        shell = e("CLOSED_SHELL('',(" + ",".join(f"#{f}" for f in faces) + "))")
        solids.append(e(f"MANIFOLD_SOLID_BREP('{name}',#{shell})"))
    with open(path, "w") as fh:
        fh.write("ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\n" + "\n".join(L) + "\nENDSEC;\nEND-ISO-10303-21;\n")


VISE = [("Grundk\\X\\F6rper", (0, -600, 0), (165, 0, 115)), ("fester Backen", (0, -110, 115), (165, 0, 163)),
        ("loser Backen", (0, -250, 115), (165, -150, 163))]


def _area(t):
    return 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum()


def _vise_fixture(path):
    _step_boxes(path, VISE)
    b = fi.read_step_solids(path)
    roles = {n: fi.guess_role(n) for n, _ in b}
    get = lambda r: next(t for n, t in b if roles[n] == r)  # noqa: E731
    R, o = fi.frame_from_jaws(get("fixed"), get("loose"))
    loose, y0 = fi.close_loose(fi.to_frame(get("loose"), R, o))
    fx = new_fixture("NC", "vise", fi.to_frame(get("base"), R, o), 300)
    FixtureDB.add_jawset(fx, "glatt", fi.to_frame(get("fixed"), R, o), loose, 0)
    return b, R, o, y0, fx


def test_step_solids_and_frame(tmp_path):
    b, R, o, y0, fx = _vise_fixture(str(tmp_path / "v.step"))
    assert [n for n, _ in b] == ["Grundkörper", "fester Backen", "loser Backen"]
    assert _area(b[0][1]) == pytest.approx(2 * (165 * 600 + 165 * 115 + 600 * 115))
    assert [fi.guess_role(n) for n, _ in b] == ["base", "fixed", "loose"]
    # Öffnung zeigt nach -Y im Modell; Ursprung = Spannfläche fester Backen (y=-110), Mitte, Oberkante Grundkörper
    assert np.allclose(R[1], (0, -1, 0)) and np.allclose(R[2], (0, 0, 1))
    assert np.allclose(o, (82.5, -110, 115))
    assert y0 == pytest.approx(40.0)                      # Öffnung in der Datei


def test_placement_datum_and_collision(tmp_path):
    from cyclo.machines import MACHINES
    from cyclo.sim.machinecheck import check_program, default_datum, fixture_parts
    from cyclo.sim.tracer import Tracer

    *_r, fx = _vise_fixture(str(tmp_path / "v.step"))
    db = FixtureDB(None)
    fx = db.add(fx)
    db.setup = {"FIXTURE": fx["ID"], "ORIGIN": [0.0, -200.0, -535.0], "ROT": 0.0, "SUPPORT": 5.0}
    m = MACHINES["xyzb"]()
    m.fixture = placement(db, m)
    stock = {"min": (0, 0, -30), "max": (120, 80, 0)}
    assert m.fixture.opening_for(stock) == pytest.approx(80)
    d = default_datum(m, stock)
    assert d == pytest.approx((-60.0, -200.0 + 40 - 40, -535 + 5 + 30))
    parts = {p.name: p.tris.reshape(-1, 3) for p in fixture_parts(m, stock)}
    loose = next(v for k, v in parts.items() if k.endswith("los"))
    assert loose[:, 1].min() == pytest.approx(-120.0)     # loser Backen am Rohteil (Öffnung 80)
    # quer zur Öffnung gedreht: Öffnung = Rohteil in X
    db.setup["ROT"] = 90.0
    m.fixture = placement(db, m)
    assert m.fixture.opening_for(stock) == pytest.approx(120)
    db.setup["ROT"] = 0.0
    m.fixture = placement(db, m)
    t = Tracer().trace_text("G0 X60 Y40 Z20\nG1 Z-10 F100\nG1 Z-40\nM2\n")   # durch das Rohteil in den Grundkörper
    f = check_program(m, t.moves, {0: {"L": 60, "R": 5}}, d, stock)
    assert any("Werkzeug" in x.text and x.kind == "collision" for x in f)
    t = Tracer().trace_text("G0 X60 Y40 Z20\nG1 Z-10 F100\nG0 Z20\nM2\n")
    assert not [x for x in check_program(m, t.moves, {0: {"L": 60, "R": 5}}, d, stock) if x.kind == "collision"]
    # zu großes Rohteil
    assert m.fixture.warnings({"min": (0, 0, 0), "max": (100, 400, 10)})


def test_fixture_ws_and_controller(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    from PyQt5.QtWidgets import QApplication

    _APP.append(QApplication.instance() or QApplication([]))
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.fixturews import FixtureImportDialog
    from cyclo.gui.mainwindow import Controller, MainWindow

    p = str(tmp_path / "v.step")
    _step_boxes(p, VISE)
    c = Controller(MockBackend("XYZ"))
    w = MainWindow(c)
    d = FixtureImportDialog(None, p)
    assert d.result is not None and d.maxopen.value() > 0
    ws = w.fixture_ws
    fx = c.clampdb.add(d.fixture())
    ws.fill(fx["ID"])
    assert ws.current == fx["ID"]
    ws.s_on.setChecked(True)
    assert c.clampdb.setup["FIXTURE"] == fx["ID"]
    if c.machine is not None:
        assert c.machine.fixture is not None
    ws.view.grab()
    assert ws.save() and os.path.exists(c.clampdb.path)
    db2 = FixtureDB.open(c.clampdb.path)
    assert db2.setup["FIXTURE"] == fx["ID"] and len(db2.fixtures[fx["ID"]]["JAWSETS"]) == 1
    ws.s_on.setChecked(False)
    assert not c.clampdb.setup
    if c.machine is not None:
        assert c.machine.fixture is None
    _APP.append((c, w, d))


def test_example_vise_step():
    """Beispiel-Schraubstock aus dem Repo (selbst gezeichnet, Fusion 360): Rollen und Bezugssystem."""
    p = os.path.join(os.path.dirname(__file__), "..", "examples", "spannmittel", "NC_Schraubstock.step")
    b = fi.read_step_solids(p)
    assert [fi.guess_role(n) for n, _ in b] == ["base", "fixed", "loose"]
    roles = {fi.guess_role(n): t for n, t in b}
    R, o = fi.frame_from_jaws(roles["fixed"], roles["loose"])
    assert np.allclose(R[1], (0, -1, 0)) and np.allclose(o, (82.5, -110, 115))
    loose, y0 = fi.close_loose(fi.to_frame(roles["loose"], R, o))
    assert y0 == pytest.approx(-0.21, abs=0.01)
    lo, hi = loose.reshape(-1, 3).min(axis=0), loose.reshape(-1, 3).max(axis=0)
    assert np.allclose(lo, (-82.5, 0, 0)) and np.allclose(hi, (82.5, 100, 48))


def test_default_rotation_from_fixture():
    """ROT_DEFAULT: ohne eigene Drehung in der Aufspannung steht das Spannmittel so (mittig auf dem Tisch)."""
    from types import SimpleNamespace

    from cyclo.fixturedb import FixtureDB, placement

    db = FixtureDB(None)
    tri = [[0.0, -110.0, -115.0, 0.0, 490.0, -115.0, 50.0, 490.0, 0.0]]
    db.fixtures["S1"] = {"ID": "S1", "NAME": "V", "KIND": "vise", "BASE": tri, "ROT_DEFAULT": 180.0, "JAWSETS": []}
    db.setup = {"FIXTURE": "S1"}
    m = SimpleNamespace(table_center=(500.0, 250.0), table_top=0.0)
    p = placement(db, m)
    assert p.rot == 180.0
    # Mitte des Grundkörpers (25, 190) nach Drehung um 180° wieder auf der Tischmitte
    assert p.origin[0] == pytest.approx(525.0) and p.origin[1] == pytest.approx(440.0)
    db.setup = {"FIXTURE": "S1", "ROT": 0.0}
    assert placement(db, m).rot == 0.0                  # eigene Drehung gilt
