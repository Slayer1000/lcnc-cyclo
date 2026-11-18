"""G-Code aus CAM-Postprozessoren (z. B. Fusion 360): Zahlen mit Punkt am Ende/Anfang, Bögen in
G18/G19, G28/G30 mit gespeicherter Position."""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo.sim.tracer import Tracer, trace  # noqa: E402


def _pts(src, **kw):
    r = Tracer(**kw).trace_text(src) if kw else trace(src)
    assert not r.errors, r.errors
    return r


def test_numbers_with_dot():
    r = _pts("%\n(1001)\nN10 G90 G94 G17 G91.1\nN15 G21\nN20 G0 X10. Y.5 Z-1.\nN25 G1 X-5.5 Y-.25 Z0. F300.\n%\n")
    assert [tuple(round(v, 3) for v in m.points[-1][:3]) for m in r.moves] == [(10, 0.5, -1), (-5.5, -0.25, 0)]


def _mid(points):
    return points[len(points) // 2]


def test_arc_planes():
    # G17 G2: im Uhrzeigersinn von +Z aus gesehen
    m = _mid(_pts("G0 X0 Y0 Z0\nG17 G2 X10 Y0 I5 J0").moves[-1].points)
    assert round(m[1], 3) == 5.0
    # G18 G2 (Ebene Z-X): von X0 nach X10 über Z-5
    m = _mid(_pts("G0 X0 Y0 Z0\nG18 G2 X10 Z0 I5 K0").moves[-1].points)
    assert round(m[0], 3) == 5.0 and round(m[2], 3) == -5.0
    # G19 G2 (Ebene Y-Z): von Y0 nach Y10 über Z+5
    m = _mid(_pts("G0 X0 Y0 Z0\nG19 G2 Y10 Z0 J5 K0").moves[-1].points)
    assert round(m[1], 3) == 5.0 and round(m[2], 3) == 5.0
    # Einfahrbogen wie aus Fusion: G18 G2 mit Radius 1.6 auf Z-30
    pts = _pts("G0 X-12.05 Y-26.6 Z-28.4\nG18 G2 X-10.45 Z-30. I1.6 K0. F1720.").moves[-1].points
    for p in pts:
        assert abs(math.hypot(p[0] + 10.45, p[2] + 28.4) - 1.6) < 1e-6 and p[1] == -26.6
    # Schraubenlinie in G19: X läuft mit
    pts = _pts("G0 X0 Y0 Z0\nG19 G3 X4 Y0 Z10 J0 K5").moves[-1].points
    assert round(pts[-1][0], 6) == 4 and round(_mid(pts)[0], 1) == 2.0


def test_g28_like_fusion():
    wo = (600.0, 300.0, -400.0)  # G54 in Maschinenkoordinaten
    params = {5161: 0.0, 5162: 0.0, 5163: 0.0}
    src = ("G90 G21\nG54\nG43 H1\nG0 X10 Y20 Z5\n"
           "G28 G91 Z0.\n"      # G91 bleibt danach aktiv
           "G28 X0. Y0. Z0.\n"  # Zwischenpunkt = aktuelle Lage, dann alle Achsen zur G28-Position
           "G90\n")
    r = _pts(src, tool_lengths={1: 50.0}, work_offset=wo, params=params)
    end = r.moves[-1].points[-1]
    # Maschine X0 Y0 Z0 in Werkstückkoordinaten (Z mit Werkzeuglänge)
    assert (round(end[0], 3), round(end[1], 3), round(end[2], 3)) == (-600.0, -300.0, 350.0)
    zmove = [m for m in r.moves if m.line == 4][-1]  # G28 G91 Z0. (Zeile 4, ab 0 gezählt): nur Z fährt hoch
    assert zmove.points[-1][0] == 10 and zmove.points[-1][1] == 20 and round(zmove.points[-1][2], 3) == 350.0


def test_g28_intermediate_point_absolute():
    """G28 X0 Y0 Z0 in G90 fährt zuerst auf den Werkstück-Nullpunkt (wie LinuxCNC)."""
    r = _pts("G90\nG0 X10 Y10 Z20\nG28 X0 Y0 Z0", work_offset=(0.0, 0.0, -100.0), params={5163: 0.0})
    g28 = [m for m in r.moves if m.line == 2]
    assert g28[0].points[-1][:3] == (0.0, 0.0, 0.0) and round(g28[-1].points[-1][2], 3) == 100.0


def test_g30_and_g28_1():
    r = _pts("G90\nG0 X1 Y2 Z3\nG30 Z10", work_offset=(0.0, 0.0, 0.0), params={5183: 50.0})
    assert r.moves[-1].points[-1][:3] == (1.0, 2.0, 50.0)  # nur Z zur G30-Position
    r = _pts("G90\nG0 X7 Y8 Z9\nG28.1\nG0 X0 Y0 Z0\nG28", work_offset=(1.0, 1.0, 1.0))
    assert r.moves[-1].points[-1][:3] == (7.0, 8.0, 9.0)  # G28.1 merkt Lage, G28 fährt zurück


def test_g28_without_known_datum():
    r = _pts("G90\nG0 X1 Y2 Z3\nG28 G91 Z0.\nG90\nG0 X5")  # ohne Maschinenmodell: Lage danach unbekannt
    assert r.moves[-1].points[-1][0] == 5 and not r.moves[-1].start_known


def test_controller_tracks_g28_1(tmp_path, monkeypatch):
    """G28.1 per MDI und aus einem gelaufenen Programm: Cyclo merkt sich den Punkt, die Simulation
    fährt G28 dorthin – auch bevor LinuxCNC seine .var-Datei (erst beim Beenden) schreibt."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])  # noqa: F841
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller

    var = tmp_path / "m.var"
    var.write_text("5161\t0.000000\n5162\t0.000000\n5163\t0.000000\n")
    os.utime(var, (1, 1))  # alt: Werte von Cyclo sind neuer
    be = MockBackend("XYZ")
    c = Controller(be)
    c.param_file = str(var)
    c.home_store = str(tmp_path / "rueckzugspunkte.json")
    c._home_live = {}
    assert c._home_params()[5162] == 0.0
    be.state.machine_on = True
    be.state.machine = [100.0, -250.0, -20.0] + [0.0] * 6
    be.mdi(["G28.1"])
    c._poll()
    p = c._home_params()
    assert (p[5161], p[5162], p[5163]) == (100.0, -250.0, -20.0)
    assert os.path.exists(c.home_store)
    # Programm setzt G30-Punkt, läuft vollständig
    c._home_run = {"values": {5183: -5.0}, "started": False, "aborted": False}
    be.state.interp = "reading"
    c._home_track(be.state)
    be.state.interp = "idle"
    c._home_track(be.state)
    assert c._home_params()[5183] == -5.0
    # abgebrochener Lauf ändert nichts
    c._home_run = {"values": {5183: -99.0}, "started": True, "aborted": True}
    c._home_track(be.state)
    assert c._home_params()[5183] == -5.0
    # LinuxCNC schreibt die .var neu (beim Beenden): ihre Werte gelten wieder
    var.write_text("5161\t1.000000\n5162\t2.000000\n5163\t3.000000\n")
    assert c._home_params()[5162] == 2.0


def test_arc_p_turns():
    """P bei G2/G3: Anzahl Umläufe (Schraubenlinie mit mehreren Windungen)."""
    one = _pts("G0 X10 Y0 Z0\nG17 G3 X10 Y0 Z-6 I-10 J0 F100").moves[-1].points
    three = _pts("G0 X10 Y0 Z0\nG17 G3 X10 Y0 Z-6 I-10 J0 P3 F100").moves[-1].points
    assert len(three) > 2.5 * len(one)
    # nach einem Umlauf (ein Drittel der Punkte) liegt Z bei -2 und XY wieder am Start
    p = three[len(three) // 3]
    assert abs(p[2] + 2.0) < 0.2 and math.hypot(p[0] - 10, p[1]) < 1.5
