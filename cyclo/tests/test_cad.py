"""CAD-Import (STEP über SolidCraft): Netz lesen, Geometrie erkennen, Dialog-Sätze erzeugen.

Das Testteil ``data/cad/testteil.3mf`` (+ ``.faces.json``) wurde mit ``solidcraft-cli`` aus
``data/cad/testteil.json`` gebaut (STEP-Export und wieder eingelesen, siehe README dort) – die
Tests laufen daher ohne SolidCraft. Teil: Block 160 × 80 × 30, Oberseite Z+30 im Modell.
"""

import math
import os
import shutil
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo.cad import features as F  # noqa: E402
from cyclo.cad import todialog as TD  # noqa: E402
from cyclo.cad.model import CadModel, Placement  # noqa: E402
from cyclo.dialog import TranslatorConfig, translate  # noqa: E402

HERE = os.path.dirname(__file__)
DATA = os.path.join(HERE, "data", "cad")
MESH = os.path.join(DATA, "testteil.3mf")
FACES = os.path.join(DATA, "testteil.faces.json")


def model(exact=True, pl=None):
    m = CadModel.from_files(MESH, FACES if exact else None)
    m.set_placement(pl or Placement(ref="top_min"))
    return m


@pytest.fixture(scope="module", params=[True, False], ids=["exakt", "eingepasst"])
def m(request):
    return model(request.param)


def test_placement_top_corner_at_datum(m):
    assert m.lo[0] == pytest.approx(0, abs=1e-6) and m.lo[1] == pytest.approx(0, abs=1e-6)
    assert m.hi[2] == pytest.approx(0, abs=1e-6) and m.lo[2] == pytest.approx(-30, abs=1e-6)
    m2 = model(pl=Placement(ref="top_center", rot=90.0, offset=(5, 0, 0)))
    assert (m2.hi[0] - m2.lo[0]) == pytest.approx(80, abs=1e-6)       # um 90° gedreht
    assert (m2.lo[0] + m2.hi[0]) / 2 == pytest.approx(5, abs=1e-6)
    p = Placement.from_text(Placement("+Y", 270.0, "bottom_min", (1, -2.5, 3)).to_text())
    assert (p.up, p.rot, p.ref, p.offset) == ("+Y", 270.0, "box_lll", (1.0, -2.5, 3.0))


def test_wcs_from_picked_axes():
    """Werkstück-Koordinatensystem aus angeklickten Richtungen: Teil liegt anders herum im Modell."""
    from cyclo.cad.model import axes_rotation, box_point

    R = axes_rotation("zx", (0, -1, 0), (1, 0.3, 0))          # Modell −Y wird Werkzeugachse
    assert np.allclose(R @ R.T, np.eye(3)) and np.allclose(R @ (0, -1, 0), (0, 0, 1))
    assert np.allclose(R @ (1, 0, 0), (1, 0, 0))
    R2 = axes_rotation("zy", z=(0, 0, 1), y=(1, 0, 0))            # Modell X wird Programm Y
    assert np.allclose(R2 @ (1, 0, 0), (0, 1, 0))
    R3 = axes_rotation("xy", x=(0, 1, 0), y=(-1, 0, 0))
    assert np.allclose(R3 @ (0, 0, 1), (0, 0, 1)) and np.allclose(R3 @ (0, 1, 0), (1, 0, 0))
    assert list(box_point((0, 0, 0), (10, 20, 30), "chl")) == [5, 20, 0]
    pl = Placement(orient="zx", zdir=(0, -1, 0), xdir=(1, 0, 0), zinv=True, ref="point",
                   point=(1.5, -2, 3), stock_ref="cch")
    back = Placement.from_text(pl.to_text())
    assert (back.orient, back.zdir, back.xdir, back.zinv, back.xinv, back.ref, back.point, back.stock_ref) == \
        ("zx", (0.0, -1.0, 0.0), (1.0, 0.0, 0.0), True, False, "point", (1.5, -2.0, 3.0), "cch")
    assert Placement.from_text("OBEN+Z ROT+0 BEZUG TOP_CENTER X+0 Y+0 Z+0").ref == "box_cch"   # alte Programme
    # Modell mit −Y nach oben: Bohrungen (vorher in Z) sind dann waagrecht, Höhe = 80 (Modell-Y)
    m = model(pl=Placement(orient="zx", zdir=(0, -1, 0), xdir=(1, 0, 0), ref="box_llh"))
    assert (m.hi[2] - m.lo[2]) == pytest.approx(80, abs=1e-6) and m.hi[2] == pytest.approx(0, abs=1e-6)
    # ausgewählter Punkt als Nullpunkt
    p0 = model().to_model((10, 10, 0))
    m3 = model(pl=Placement(ref="point", point=tuple(p0)))
    assert np.allclose(m3.to_program(p0), 0, atol=1e-9)


def test_holes(m):
    hs = F.recognize(m)["holes"]
    by_d = {}
    for h in hs:
        by_d.setdefault(round(h.diameter, 2), []).append(h)
    assert sorted(by_d) == [5.0, 6.8, 10.0]
    thru = by_d[6.8]
    assert len(thru) == 4 and all(h.through for h in thru)
    assert all(h.depth == pytest.approx(30, abs=1e-3) for h in thru)
    assert {(round(h.x, 3), round(h.y, 3)) for h in thru} == {(10, 10), (110, 10), (10, 60), (110, 60)}
    d10 = by_d[10.0]
    assert len(d10) == 2 and all(h.tip and not h.through for h in d10)
    assert all(h.ztop == pytest.approx(0, abs=1e-6) for h in d10)
    assert all(h.zcyl == pytest.approx(-12, abs=1e-3) for h in d10)
    assert all(h.depth > 12 for h in d10)                       # Bohrspitze mitgerechnet
    flat = by_d[5.0][0]
    assert not flat.tip and not flat.through and flat.depth == pytest.approx(8, abs=1e-3)
    # Innenecken der Taschen sind keine Bohrungen
    assert len(hs) == 7


def test_pockets(m):
    ps = {p.shape: p for p in F.recognize(m)["pockets"]}
    assert set(ps) == {"rect", "circle", "slot", "free"}
    r = ps["rect"]
    assert (r.x, r.y) == (pytest.approx(35, abs=1e-3), pytest.approx(38, abs=1e-3))
    assert (r.length, r.width, r.radius) == (pytest.approx(40, abs=1e-3), pytest.approx(25, abs=1e-3),
                                             pytest.approx(5, abs=1e-3))
    assert r.angle == 0 and r.depth == pytest.approx(8, abs=1e-3) and r.ztop == pytest.approx(0, abs=1e-6)
    c = ps["circle"]
    assert (c.x, c.y, 2 * c.radius, c.depth) == (pytest.approx(85, abs=1e-3), pytest.approx(38, abs=1e-3),
                                                 pytest.approx(30, abs=1e-3), pytest.approx(6, abs=1e-3))
    s = ps["slot"]
    assert s.width == pytest.approx(8, abs=1e-3)
    assert s.length == pytest.approx(math.hypot(52, 4) + 8, abs=1e-3)
    assert s.angle == pytest.approx(math.degrees(math.atan2(4, 52)), abs=1e-3)
    assert (s.x, s.y) == (pytest.approx(60, abs=1e-3), pytest.approx(62, abs=1e-3))
    f = ps["free"]
    assert f.depth == pytest.approx(5, abs=1e-3)
    assert abs(f.outline.area) == pytest.approx(30 * 20 + 15 * 20, abs=1e-2)
    assert all(e[0] == "L" for e in f.outline.elements) and len(f.outline.elements) == 6


def test_planes_and_step(m):
    pl = F.planes(m)
    top = next(p for p in pl if abs(p.z) < 1e-6)
    step = next(p for p in pl if abs(p.z + 5) < 1e-6)
    assert not top.step and step.step
    assert (step.ymin, step.ymax, step.xmax - step.xmin) == (pytest.approx(70, abs=1e-3), pytest.approx(80, abs=1e-3),
                                                             pytest.approx(160, abs=1e-3))


def test_contour_from_wall_has_arcs(m):
    r = next(p for p in F.pockets(m) if p.shape == "rect")
    wall = next(g for g in r.faces if m.faces[g].kind == "plane" and m.faces[g].vertical)
    cf = F.contour_for_face(m, wall)
    assert cf.inside and cf.z == pytest.approx(-8, abs=1e-3)
    els = cf.contours[0].elements
    assert sum(1 for e in els if e[0] == "C") == 4 and sum(1 for e in els if e[0] == "L") == 4
    poly = cf.contours[0].polyline(0.5)
    area = 0.5 * sum(poly[i][0] * poly[i + 1][1] - poly[i + 1][0] * poly[i][1] for i in range(len(poly) - 1))
    assert abs(area) == pytest.approx(40 * 25 - (4 - math.pi) * 25, abs=0.05)


def test_outer_contour(m):
    """Außenkontur des Teils: Umriss der Unterseite über die ganze Höhe, auch durch Anklicken einer Außenwand."""
    oc = F.recognize(m)["outer"][0]
    assert not oc.inside and oc.z == pytest.approx(-30, abs=1e-3) and oc.ztop == pytest.approx(0, abs=1e-3)
    assert oc.contours[0].area == pytest.approx(160 * 80, rel=1e-6)          # gegen den Uhrzeiger
    wall = oc.faces[0]
    assert m.faces[wall].vertical and F.auto_kind(m, wall, F.holes(m)) == "contour"
    assert F.feature_for_face(m, wall, "contour").signature() == oc.signature()
    text = program(TD.contour_snippet(oc, TD.next_label("")))
    assert "CYCL DEF 25" in text and "Q1=-30 ;" in text
    pts = run(text)
    assert min(p[2] for p in pts) == pytest.approx(-30, abs=1e-3)


def test_auto_pick(m):
    hs = F.holes(m)
    h = next(h for h in hs if abs(h.diameter - 10) < 1e-3)
    assert F.auto_kind(m, h.faces[0], hs) == "hole"
    r = next(p for p in F.pockets(m) if p.shape == "rect")
    assert F.auto_kind(m, r.floor, hs) == "pocket"
    assert len(F.same_diameter(hs, h)) == 2


TOOLS = {1: {"R": 3}, 2: {"R": 2}}


def program(snip, extra=""):
    text = ("0 BEGIN PGM T MM\n1 BLK FORM 0.1 Z X+0 Y+0 Z-30\n2 BLK FORM 0.2 X+160 Y+80 Z+0\n"
            "3 TOOL CALL 2 Z S3000 F500\n4 L Z+100 R0 FMAX M3\n5 END PGM T MM\n")
    new, _ = TD.insert_into(text, 4, snip, '; CAD-MODELL "t.step" OBEN+Z ROT+0 BEZUG TOP_MIN X+0 Y+0 Z+0 PRUEF 0')
    return new


def run(text):
    from cyclo import NGC_DIR
    from cyclo.sim.tracer import Tracer

    r = translate(text, "t.h", TranslatorConfig(tools=TOOLS))
    assert not r.errors, [str(e) for e in r.errors]
    t = Tracer([NGC_DIR], tool_lengths={1: 40, 2: 40}, tool_radii={1: 3, 2: 2}, work_offset=(0, 0, 0)).trace_text(r.gcode)
    assert not t.errors, t.errors
    return [p for mv in t.moves if mv.kind != "rapid" for p in mv.points if p[2] < -1e-3]


def test_holes_to_pattern(m):
    hs = [h for h in F.holes(m) if abs(h.diameter - 6.8) < 1e-3]
    snip = TD.holes_snippet(hs, 200)
    text = program(snip)
    assert "PATTERN DEF" in text and text.count("POS") == 4 and "CYCL CALL PAT FMAX" in text
    assert "Q201=-30 ;" in text and "Q203=+0 ;" in text
    pts = run(text)
    for x, y in ((10, 10), (110, 10), (10, 60), (110, 60)):
        assert any(abs(p[0] - x) < 1e-6 and abs(p[1] - y) < 1e-6 and abs(p[2] + 30) < 1e-6 for p in pts)
    tap = TD.holes_snippet(hs, 207)
    assert "Q239=+1.25 ;" in "\n".join(tap.main) and "M8" in tap.main[0]


def test_large_holes_as_circular_pocket(m):
    """Bohrungen ab Ø12 lassen sich als Kreistasche 252 (mit Punktemuster) übernehmen."""
    hs = [h for h in F.holes(m) if abs(h.diameter - 10) < 1e-3]
    snip = TD.holes_snippet(hs, 252)
    text = program(snip)
    assert "CYCL DEF 252" in text and "Q223=+10 ;" in text and "CYCL CALL PAT FMAX" in text
    pts = run(text)
    for h in hs:
        near = [p for p in pts if (p[0] - h.x) ** 2 + (p[1] - h.y) ** 2 <= (h.diameter / 2) ** 2 + 1e-6]
        assert near and min(p[2] for p in near) == pytest.approx(h.zcyl, abs=1e-3)
    assert all(min((p[0] - h.x) ** 2 + (p[1] - h.y) ** 2 for h in hs) <= 9 + 1e-6 for p in pts)  # R=2: in Ø10


def test_circle_pattern():
    import math as _m

    pts = [(50 + 20 * _m.cos(_m.radians(30 + k * 60)), 40 + 20 * _m.sin(_m.radians(30 + k * 60))) for k in range(6)]
    b = TD.pattern_lines(pts)
    assert len(b) == 1 and "CIRC1 (X+50 Y+40 D+40 START+30 NUM6 Z+0)" in b[0][1]
    many = TD.pattern_lines([(i * 7.0, (i % 3) * 5.0) for i in range(12)])
    assert len(many) == 2 and sum(l.count("POS") for blk in many for l in blk) == 12


@pytest.mark.parametrize("shape", ["rect", "circle", "slot", "free"])
def test_pocket_cycles_stay_inside(m, shape):
    p = next(p for p in F.recognize(m)["pockets"] if p.shape == shape)
    text = program(TD.pocket_snippet(p, TD.next_label("")))
    pts = run(text)
    floor = -p.depth + (0.1 if shape == "free" else 0.0)      # SL: Aufmaß Boden Q4 (Vorgabe 0,1)
    assert pts and min(q[2] for q in pts) == pytest.approx(floor, abs=1e-3)
    # Werkzeugmitte (R2) liegt mindestens R innerhalb der Taschenkontur
    import pyclipper

    poly = [(int(x * 1000), int(y * 1000)) for x, y in p.outline.polyline(2.0)]
    pc = pyclipper.PyclipperOffset()
    pc.AddPath(poly, pyclipper.JT_ROUND, pyclipper.ET_CLOSEDPOLYGON)
    inner = pc.Execute(-2000 + 20)          # R2, 0,02 mm Spiel für Sehnen
    for q in pts:
        assert any(pyclipper.PointInPolygon((int(q[0] * 1000), int(q[1] * 1000)), path) for path in inner), q
    if shape == "free":
        assert "M30" in text and text.index("M30") < text.index("LBL 1")


def test_plane_snippet(m):
    step = next(p for p in F.planes(m) if p.step)
    text = program(TD.plane_snippet(step, TD.stock_top("BLK FORM 0.2 X+160 Y+80 Z+0")))
    assert "Q386=-5 ;" in text and "Q227=+0 ;" in text and "Q219=+10 ;" in text
    run(text)


def test_markers_and_header(m):
    r = next(p for p in F.pockets(m) if p.shape == "rect")
    text = program(TD.pocket_snippet(r))
    mk = TD.markers(text)
    assert len(mk) == 1 and mk[0][2] == [r.signature()]
    line = next(i for i, l in enumerate(text.splitlines()) if "CYCL DEF 251" in l)
    assert TD.marker_for_block(text, line)[1] == [r.signature()]
    hdr = TD.find_model_line(text)
    assert hdr[1] == "t.step" and Placement.from_text(hdr[2]).ref == "box_llh"
    # zweites Einfügen ersetzt die Kopfzeile statt sie zu verdoppeln
    text2, _ = TD.insert_into(text, 3, TD.pocket_snippet(r), '; CAD-MODELL "u.step" OBEN+Z ROT+90')
    assert text2.count("CAD-MODELL") == 1 and '"u.step"' in text2
    # SL: Markierung gilt auch für Zyklus 22 hinter 14/20
    f = next(p for p in F.pockets(m) if p.shape == "free")
    t3 = program(TD.pocket_snippet(f, 1))
    l22 = next(i for i, l in enumerate(t3.splitlines()) if "CYCL DEF 22" in l)
    assert TD.marker_for_block(t3, l22)[1] == [f.signature()]


def test_insert_keeps_groups_together(m):
    hs = [h for h in F.recognize(m)["holes"] if abs(h.diameter - 10) < 1e-3]
    text = program(TD.holes_snippet(hs, 200))
    lines = text.splitlines()
    cyc = next(i for i, l in enumerate(lines) if "CYCL DEF 200" in l)
    r = next(p for p in F.recognize(m)["pockets"] if p.shape == "rect")
    for cur in (cyc, cyc + 3, cyc - 1):            # Cursor auf Zyklus, in Q-Zeile, auf Markierung
        new, at = TD.insert_into(text, cur, TD.pocket_snippet(r))
        nl = new.splitlines()
        call = next(i for i, l in enumerate(nl) if "CYCL CALL PAT" in l)
        assert nl.index(next(l for l in nl if "Rechtecktasche" in l)) > call
        assert "Q203=+0 ;" in new and "=-0 ;" not in new


def test_signature_changes_with_geometry():
    a = next(p for p in F.pockets(model()) if p.shape == "rect")
    b = next(p for p in F.pockets(model(pl=Placement(offset=(1, 0, 0)))) if p.shape == "rect")
    assert a.signature() == next(p for p in F.pockets(model()) if p.shape == "rect").signature()
    assert a.signature() != b.signature()


def test_thread_table():
    assert TD.thread_for(6.8) == (8, 1.25) and TD.thread_for(8.0) == (8, 1.25)
    assert TD.thread_for(7.3) is None


def test_solidcraft_settings(tmp_path, monkeypatch):
    from cyclo.cad import solidcraft

    exe = tmp_path / "solidcraft-cli"
    exe.write_text("#!/bin/sh\nexit 0\n")
    exe.chmod(0o755)
    assert solidcraft.cli_path(str(exe)) == str(exe)
    assert solidcraft.cli_path(str(tmp_path)) == str(exe)          # Ordner genügt
    assert solidcraft.cli_path(str(tmp_path / "fehlt")) is None
    assert solidcraft.cli_path("") is None
    monkeypatch.setattr(solidcraft, "configured_path", lambda: "")
    assert not solidcraft.available()


def test_load_with_fake_cli(tmp_path, monkeypatch):
    """Ablauf mit einem Ersatz für solidcraft-cli: zwei Aufrufe, Ergebnis im Zwischenspeicher."""
    from cyclo.cad import solidcraft

    log = tmp_path / "aufrufe.txt"
    fake = tmp_path / "solidcraft-cli"
    fake.write_text(f"""#!/usr/bin/env python3
import json, shutil, sys
open({str(log)!r}, "a").write(" ".join(sys.argv[1:]) + "\\n")
a = sys.argv[1:]
script = json.load(open(a[1]))
if "--results" in a:
    out = a[a.index("--json-out") + 1]
    faces = json.load(open({FACES!r}))["faces"]
    json.dump([{{"body": s["params"]["body"], "faces": faces[s["params"]["body"]]}} for s in script], open(out, "w"))
else:
    shutil.copy({MESH!r}, script[0]["params"]["path"])
""")
    fake.chmod(0o755)
    step = tmp_path / "teil.step"
    step.write_text("ISO-10303-21; (Testinhalt)")
    monkeypatch.setattr(solidcraft, "CACHE", str(tmp_path / "cache"))
    m1 = solidcraft.load(str(step), cli=str(fake))
    assert len(F.recognize(m1)["holes"]) == 7 and m1.digest
    m2 = solidcraft.load(str(step), cli=str(fake))      # aus dem Zwischenspeicher
    assert len(log.read_text().splitlines()) == 2
    assert len(m2.faces) == len(m1.faces)


def test_flatpak_call(tmp_path, monkeypatch):
    """Einstellung „flatpak“: Aufruf über flatpak run mit freigegebener STEP-Datei und Arbeitsordner."""
    from cyclo.cad import solidcraft

    assert solidcraft.flatpak_app("flatpak") == solidcraft.FLATPAK_ID
    assert solidcraft.flatpak_app("flatpak:org.x.Y") == "org.x.Y"
    assert solidcraft.flatpak_app("/usr/bin/solidcraft-cli") is None
    cmd = solidcraft._command("flatpak", ["/a", "/b:ro"])
    assert cmd == ["flatpak", "run", "--command=solidcraft-cli", "--filesystem=/a", "--filesystem=/b:ro",
                   solidcraft.FLATPAK_ID]
    log = tmp_path / "flatpak.txt"
    bindir = tmp_path / "bin"
    bindir.mkdir()
    fp = bindir / "flatpak"
    fp.write_text(f"""#!/usr/bin/env python3
import json, shutil, sys
a = sys.argv[1:]
open({str(log)!r}, "a").write(" ".join(a) + "\\n")
a = a[a.index({solidcraft.FLATPAK_ID!r}) + 1:]
script = json.load(open(a[1]))
if "--results" in a:
    faces = json.load(open({FACES!r}))["faces"]
    json.dump([{{"faces": faces[s["params"]["body"]]}} for s in script], open(a[a.index("--json-out") + 1], "w"))
else:
    shutil.copy({MESH!r}, script[0]["params"]["path"])
""")
    fp.chmod(0o755)
    monkeypatch.setenv("PATH", str(bindir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.setattr(solidcraft, "CACHE", str(tmp_path / "cache"))
    assert solidcraft.cli_path("flatpak") == "flatpak"
    step = tmp_path / "teile" / "teil.step"
    step.parent.mkdir()
    step.write_text("ISO-10303-21;")
    m = solidcraft.load(str(step), cli="flatpak")
    assert len(F.recognize(m)["holes"]) == 7
    calls = log.read_text().splitlines()
    assert len(calls) == 2 and all(f"--filesystem={step.parent}:ro" in c for c in calls)
    assert all(str(tmp_path / "cache" / "tmp") in c for c in calls)


@pytest.mark.skipif(not os.environ.get("CYCLO_SOLIDCRAFT"), reason="CYCLO_SOLIDCRAFT=<solidcraft-cli> nicht gesetzt")
def test_real_solidcraft(tmp_path, monkeypatch):
    """Mit echtem SolidCraft: Testteil bauen, als STEP schreiben und über Cyclo wieder einlesen."""
    import json
    import subprocess

    from cyclo.cad import solidcraft

    cli = os.environ["CYCLO_SOLIDCRAFT"]
    step = tmp_path / "testteil.step"
    subprocess.run([cli, "run", os.path.join(DATA, "testteil.json"), "--out", str(step), "--quiet"], check=True)
    monkeypatch.setattr(solidcraft, "CACHE", str(tmp_path / "cache"))
    m = solidcraft.load(str(step), cli=cli)
    m.set_placement(Placement(ref="top_min"))
    rec = F.recognize(m)
    assert sorted({round(h.diameter, 2) for h in rec["holes"]}) == [5.0, 6.8, 10.0]
    assert {p.shape for p in rec["pockets"]} == {"rect", "circle", "slot", "free"}
    assert json.load(open(os.path.join(solidcraft.cache_dir(m.digest), "faces.json")))["faces"]


def test_gui_cad_workspace(tmp_path, monkeypatch):
    """Arbeitsbereich CAD-Modell: nur mit SolidCraft sichtbar, Anklicken → Zyklus ins Programm."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")

    from cyclo import NGC_DIR, prefs
    from cyclo.backend.mock import MockBackend
    from cyclo.gui import theme
    from cyclo.gui.mainwindow import Controller, MainWindow

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(prefs, "PATH", str(tmp_path / "einstellungen.json"))
    ctrl = Controller(MockBackend(subroutine_path=[NGC_DIR]))
    theme.apply(app, ctrl.palette)
    win = MainWindow(ctrl)
    win.resize(1600, 960)
    win.show()
    assert win.cad_btn.property("unavailable")             # ohne SolidCraft ausgeblendet
    exe = tmp_path / "solidcraft-cli"
    exe.write_text("#!/bin/sh\nexit 1\n")
    exe.chmod(0o755)
    prefs.set_many({"solidcraft_cli": str(exe)}, str(tmp_path / "einstellungen.json"))
    ctrl.prefsChanged.emit()
    assert not win.cad_btn.property("unavailable")
    prog = tmp_path / "TEIL.h"
    prog.write_text("0 BEGIN PGM TEIL MM\n1 BLK FORM 0.1 Z X+0 Y+0 Z-30\n2 BLK FORM 0.2 X+160 Y+80 Z+0\n"
                    "3 TOOL CALL 2 Z S3000 F500\n4 END PGM TEIL MM\n")
    ctrl.open_in_editor(str(prog))
    app.processEvents()
    win._toggle_cad()
    ws = win.cad_ws
    shutil.copy(MESH, tmp_path / "teil.3mf")
    shutil.copy(FACES, tmp_path / "teil.faces.json")
    ws.load(str(tmp_path / "teil.3mf"), wait=True)
    assert ws.model is not None and len(ws.recog["holes"]) == 7
    # Fläche in der Ansicht anklicken: Boden der Rechtecktasche über die Bildschirmprojektion treffen
    ws.view.set_view("Oben")
    app.processEvents()
    r = next(p for p in ws.recog["pockets"] if p.shape == "rect")
    s = ws.view._proj((r.x + 5, r.y + 3, r.zfloor))
    assert ws.view.pick(s.x(), s.y()) == r.floor
    pt = ws.view.pick_point(s.x(), s.y())                # 3D-Punkt unter dem Cursor
    assert pt is not None and abs(pt[2] - r.zfloor) < 1e-6
    # Freies Drehen um den Punkt unter dem Cursor: der Punkt bleibt stehen, auch über Kopf
    from PyQt5.QtCore import QEvent, QPointF, Qt
    from PyQt5.QtGui import QMouseEvent
    vw = ws.view

    def mouse(kind, dx, dy):
        QtWidgets.QApplication.sendEvent(vw, QMouseEvent(kind, QPointF(int(s.x()) + dx, int(s.y()) + dy),
                                                         Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    mouse(QEvent.MouseButtonPress, 0, 0)
    for k in range(1, 30):
        mouse(QEvent.MouseMove, 4 * k, 9 * k)
    s2 = vw._proj(tuple(pt))
    assert abs(s2.x() - int(s.x())) < 1.5 and abs(s2.y() - int(s.y())) < 1.5
    assert vw._R[1][2] < 0                                # Z zeigt jetzt nach unten: frei, nicht begrenzt
    mouse(QEvent.MouseButtonRelease, 116, 261)
    assert np.allclose(vw._R @ vw._R.T, np.eye(3))
    ws.view.set_view("Oben")
    app.processEvents()
    ws._picked(r.floor, False)
    assert isinstance(ws.current, F.Pocket) and ws.cycle.currentData() == 251
    ws.pws.goto_line(3)
    ws.insert()
    text = ws.pws.text()
    assert "CYCL DEF 251" in text and "; CAD-MODELL" in text and "Q218=+40 ;" in text
    # Bohrung anklicken: alle gleichen Ø
    h = next(h for h in ws.recog["holes"] if abs(h.diameter - 6.8) < 1e-3)
    ws._picked(h.faces[0], False)
    assert isinstance(ws.current, list) and len(ws.current) == 4
    assert ws.cycle.findData(252) < 0                          # Ø6.8: keine Kreistasche angeboten
    big = F.Hole("hole", list(h.faces), "", 50.0, 40.0, 40.0, 0.0, -30.0, -30.0, True)
    ws._set_choice(big)
    assert ws.cycle.currentData() == 252 and ws.cycle.findData(200) > 0   # Ø40: Kreistasche zuerst
    ws.cycle.setCurrentIndex(ws.cycle.findData(203))
    assert ws.cycle.currentData() == 203 and ws.cycle.text().startswith("203")
    ws._set_choice(ws.recog["outer"][0])                                   # Außenkontur aus der Liste
    assert ws.cycle.currentData() == 25 and ws.view.selected == set(ws.recog["outer"][0].faces)
    ws._picked(h.faces[0], False)
    ws.insert()
    assert ws.pws.text().count("POS") == 4
    # Formular auf dem eingefügten Zyklus: Hinweis und grüne Markierung im Modell
    line = next(i for i, l in enumerate(ws.pws.text().splitlines()) if "CYCL DEF 251" in l)
    ws.pws.goto_line(line)
    app.processEvents()
    assert win.form_ws.cad_note.isVisibleTo(win.form_ws) and r.floor in ws.view.marked
    marks = ws.check_markers()
    assert len(marks) == 2 and all(ok for _l, _w, ok in marks)
    # Lage ändern → übernommene Geometrie passt nicht mehr
    ws.off[0].setValue(3.0)
    assert not any(ok for _l, _w, ok in ws.check_markers())
    ws.off[0].setValue(0.0)
    # Werkstück-Koordinatensystem: Seitenfläche als Z-Achse anklicken → Teil liegt auf der Seite
    ws.orient.setCurrentIndex(ws.orient.findData("zx"))
    assert ws.pick_btn["z"].isVisibleTo(ws) or not ws.place_box.isVisible()
    side = next(f for f in ws.model.faces if f.kind == "plane" and f.normal[1] < -0.999)
    ws.pick_btn["z"].setChecked(True)
    ws._picked(side.gid, False)
    assert not ws.pick_btn["z"].isChecked()
    assert ws.model.faces[side.gid].normal[2] == pytest.approx(1, abs=1e-6)
    assert ws.model.hi[2] - ws.model.lo[2] == pytest.approx(80, abs=1e-3)
    ws.inv["z"].setChecked(True)                              # umkehren: Fläche zeigt nach unten
    assert ws.model.faces[side.gid].normal[2] == pytest.approx(-1, abs=1e-6)
    top = next(f for f in ws.model.faces if f.kind == "plane" and f.normal[1] < -0.999)  # alte Oberseite
    ws.pick_btn["z"].setChecked(True)
    ws._picked(top.gid, False)                                # wieder richtig herum
    assert ws.model.faces[top.gid].normal[2] == pytest.approx(1, abs=1e-6) and len(ws.recog["holes"]) == 7
    assert "WKS ZX" in ws._placement().to_text()
    # Ursprung: Bohrungsmitte anklicken
    h = next(h for h in ws.recog["holes"] if abs(h.diameter - 10) < 1e-3)
    ws.origin.setCurrentIndex(ws.origin.findData("point"))     # startet Auswahl
    assert ws.pick_btn["point"].isChecked()
    ws.view.last_point = None
    ws._picked(h.faces[0], False)
    hh = next(x for x in ws.recog["holes"] if abs(x.diameter - 10) < 1e-3)
    assert (hh.x, hh.y) == (pytest.approx(0, abs=1e-6), pytest.approx(0, abs=1e-6))
    # Ursprung auf den Rohteilrahmen (Mitte oben): Modell und BLK FORM wandern zusammen
    ws.origin.setCurrentIndex(ws.origin.findData("box"))
    for c, ch in zip(ws.boxpt, "llh"):
        c.setCurrentIndex(c.findData(ch))
    assert ws.model.lo[0] == pytest.approx(0, abs=1e-6)       # Rohteil im Programm: X0…160 Y0…80 Z-30…0
    for c, ch in zip(ws.boxpt, "cch"):
        c.blockSignals(True)
        c.setCurrentIndex(c.findData(ch))
        c.blockSignals(False)
    ws.origin.setCurrentIndex(ws.origin.findData("stock"))
    app.processEvents()
    assert ws.model.lo[0] == pytest.approx(-80, abs=1e-6) and ws.model.hi[2] == pytest.approx(0, abs=1e-6)
    assert "BLK FORM 0.1 Z X-80 Y-40 Z-30" in ws.pws.text() and "BLK FORM 0.2 X+80 Y+40 Z+0" in ws.pws.text()
    assert "ROHTEILPKT CCH" in ws._placement().to_text()
    win.grab().save(str(tmp_path / "cad.png"))
    if os.environ.get("CYCLO_SHOT_CAD"):
        win.grab().save(os.environ["CYCLO_SHOT_CAD"])
    if os.environ.get("CYCLO_SHOT_WKS"):
        ws.place_btn.setChecked(True)
        app.processEvents()
        ws.grab().save(os.environ["CYCLO_SHOT_WKS"])
    win.close()


def test_gui_cad_insert_without_program_creates_file(tmp_path, monkeypatch):
    """Ohne offenes Programm legt „Ins Programm“ ein Dialogprogramm mit dem Namen der CAD-Datei an."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")

    from cyclo import NGC_DIR, prefs
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(prefs, "PATH", str(tmp_path / "einstellungen.json"))
    exe = tmp_path / "solidcraft-cli"
    exe.write_text("#!/bin/sh\nexit 1\n")
    exe.chmod(0o755)
    prefs.set_many({"solidcraft_cli": str(exe)}, str(tmp_path / "einstellungen.json"))
    ctrl = Controller(MockBackend(subroutine_path=[NGC_DIR]))
    progs = tmp_path / "progs"
    progs.mkdir()
    ctrl.program_dir = str(progs)
    win = MainWindow(ctrl)
    win.show()
    for d in list(ctrl.docs):
        ctrl.close_doc(d)
    assert ctrl.current_doc is None
    win._toggle_cad()
    ws = win.cad_ws
    shutil.copy(MESH, tmp_path / "Halter Zylinder.3mf")
    shutil.copy(FACES, tmp_path / "Halter Zylinder.faces.json")
    (progs / "Halter_Zylinder.h").write_text("0 BEGIN PGM X MM\n1 END PGM X MM\n")   # schon belegt
    ws.load(str(tmp_path / "Halter Zylinder.3mf"), wait=True)
    h = next(h for h in ws.recog["holes"] if abs(h.diameter - 6.8) < 1e-3)
    ws._picked(h.faces[0], False)
    ws.insert()
    app.processEvents()
    doc = ctrl.current_doc
    assert doc is not None and os.path.basename(doc.path) == "Halter_Zylinder_2.h"
    assert "BEGIN PGM HALTER_ZYLINDER_2 MM" in ws.pws.text() and "CYCL DEF 200" in ws.pws.text()
    assert "BLK FORM 0.1 Z X+0 Y+0 Z-30" in ws.pws.text() and "BLK FORM 0.2 X+160 Y+80 Z+0" in ws.pws.text()
    win.prog_ws._timer.timeout.emit()        # Text sofort ins Dokument (sonst nach 400 ms)
    ctrl.save_doc(doc)
    saved = open(doc.path, encoding="utf-8").read()
    assert "CYCL DEF 200" in saved and "; CAD-MODELL" in saved and "Halter Zylinder.3mf" in saved
    win.close()
