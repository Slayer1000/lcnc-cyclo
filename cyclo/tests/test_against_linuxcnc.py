"""Abgleich Übersetzer/Tracer gegen den Original-Interpreter von LinuxCNC (rs274).

Läuft nur, wenn CYCLO_RS274 auf das rs274-Programm eines LinuxCNC-Builds zeigt, z. B.
    CYCLO_RS274=../bin/rs274 python3 -m pytest tests
"""

import os
import re
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from cyclo import NGC_DIR  # noqa: E402
from cyclo.dialog import translate  # noqa: E402
from cyclo.sim.tracer import trace  # noqa: E402

RS274 = os.environ.get("CYCLO_RS274")
pytestmark = pytest.mark.skipif(not RS274, reason="CYCLO_RS274 nicht gesetzt")

PROGRAM = """0 BEGIN PGM VERGLEICH MM
1 TOOL CALL 1 Z S2000 F300
2 L Z+50 R0 FMAX M3
3 CYCL DEF 200 BOHREN ~
  Q200=+2 ;SICHERHEITS-ABST. ~
  Q201=-12 ;TIEFE ~
  Q206=+150 ;VORSCHUB TIEFENZ. ~
  Q202=+4 ;ZUSTELL-TIEFE ~
  Q210=+0 ;VERWEILZEIT OBEN ~
  Q203=+0 ;KOOR. OBERFLAECHE ~
  Q204=+20 ;2. SICHERHEITS-ABST. ~
  Q211=+0 ;VERWEILZEIT UNTEN ~
  Q395=+0 ;BEZUG TIEFE
4 L X+10 Y+10 FMAX M99
5 FN 0: Q1 = +25
6 Q2 = Q1 * 2
6 L X+Q1 Y+Q2 FMAX
7 L Z-2 F100
8 CC X+25 Y+25
9 C X+25 Y+50 DR-
10 L X+0 Y+50
11 RND R5
12 L X+0 Y+0
13 LBL 1
14 L IX+3 FMAX
15 CALL LBL 1 REP 3
16 L Z+50 FMAX M30
17 END PGM VERGLEICH MM
"""


def _endpoints_rs274_tbl(gcode, tmp_path, tbl_path):
    return _endpoints_rs274(gcode, tmp_path, open(tbl_path).read())


def _endpoints_rs274(gcode, tmp_path, tbl_text="T1 P1 D6 Z0 ;T1\n"):
    ngc = tmp_path / "p.ngc"
    ngc.write_text(gcode)
    ini = tmp_path / "t.ini"
    var = tmp_path / "t.var"
    var.write_text("")
    ini.write_text(f"[RS274NGC]\nSUBROUTINE_PATH = {NGC_DIR}\nPARAMETER_FILE = {var}\n"
                   "[TRAJ]\nCOORDINATES = XYZAC\nLINEAR_UNITS = mm\nANGULAR_UNITS = deg\n")
    tbl = tmp_path / "t.tbl"
    tbl.write_text(tbl_text)
    out = tmp_path / "out.txt"
    proc = subprocess.run([RS274, "-i", str(ini), "-t", str(tbl), "-v", str(var), "-g", str(ngc), str(out)],
                          capture_output=True, text=True, timeout=120)
    errs = [l for l in (proc.stdout + proc.stderr).splitlines() if l.strip() and l.strip() != "executing"]
    assert not errs, errs
    pts = []
    for line in out.read_text().splitlines():
        m = re.search(r"(STRAIGHT_TRAVERSE|STRAIGHT_FEED)\(([^)]*)\)", line)
        if m:
            v = [float(x) for x in m.group(2).split(",")]
            pts.append(tuple(round(x, 3) for x in v[:3]))
        m = re.search(r"ARC_FEED\(([^)]*)\)", line)
        if m:
            v = [float(x) for x in m.group(1).split(",")]
            pts.append((round(v[0], 3), round(v[1], 3), round(v[5], 3)))
        m = re.search(r"RIGID_TAP\(([^)]*)\)", line)
        if m:
            v = [float(x) for x in m.group(1).split(",")]
            last = pts[-1]
            pts.append((last[0], last[1], round(v[2], 3)))
            pts.append(last)
    return pts


def test_tracer_matches_linuxcnc(tmp_path):
    res = translate(PROGRAM)
    assert not res.errors, [str(e) for e in res.errors]
    ref = _endpoints_rs274(res.gcode, tmp_path)
    tr = trace(res.gcode, [NGC_DIR])
    assert not tr.errors, tr.errors
    mine = [tuple(round(x, 3) for x in m.points[-1][:3]) for m in tr.moves]
    assert mine == ref


def _work_points_rs274(gcode, tmp_path):
    """Endpunkte aus rs274 in Werkstückkoordinaten (G92/G52 und SET_G68_FRAME angewendet)."""
    ngc = tmp_path / "p.ngc"
    ngc.write_text(gcode)
    ini = tmp_path / "t.ini"
    var = tmp_path / "t.var"
    var.write_text("")
    ini.write_text(f"[RS274NGC]\nSUBROUTINE_PATH = {NGC_DIR}\nPARAMETER_FILE = {var}\n"
                   "[TRAJ]\nCOORDINATES = XYZB\nLINEAR_UNITS = mm\nANGULAR_UNITS = deg\n")
    tbl = tmp_path / "t.tbl"
    tbl.write_text("T1 P1 D6 Z0 ;T1\n")
    out = tmp_path / "out.txt"
    proc = subprocess.run([RS274, "-i", str(ini), "-t", str(tbl), "-v", str(var), "-g", str(ngc), str(out)],
                          capture_output=True, text=True, timeout=120)
    errs = [l for l in (proc.stdout + proc.stderr).splitlines() if l.strip() and l.strip() != "executing"]
    assert not errs, errs
    g92 = [0.0, 0.0, 0.0]
    frame = None
    pts = []

    def xf(p):
        if frame is None:
            return tuple(round(p[i] + g92[i], 3) for i in range(3))
        o, r = frame
        return tuple(round(g92[i] + o[i] + sum(r[i][k] * p[k] for k in range(3)), 3) for i in range(3))

    for line in out.read_text().splitlines():
        m = re.search(r"SET_G92_OFFSET\(([^)]*)\)", line)
        if m:
            g92 = [float(x) for x in m.group(1).split(",")[:3]]
        m = re.search(r"SET_G68_FRAME\(([^,]+),([^,]+),([^,]+), \[([^\]]*)\], (\d)\)", line)
        if m:
            o = [float(m.group(i)) for i in (1, 2, 3)]
            v = [float(x) for x in m.group(4).split(",")]
            frame = (o, [v[0:3], v[3:6], v[6:9]]) if m.group(5) == "1" else None
        if "CANCEL_G68" in line or "G68_FRAME" in line and ", 0)" in line:
            frame = None
        m = re.search(r"(STRAIGHT_TRAVERSE|STRAIGHT_FEED)\(([^)]*)\)", line)
        if m:
            pts.append(xf([float(x) for x in m.group(2).split(",")[:3]]))
        m = re.search(r"ARC_FEED\(([^)]*)\)", line)
        if m:
            v = [float(x) for x in m.group(1).split(",")]
            pts.append(xf([v[0], v[1], v[5]]))
    return pts


def test_plane_matches_linuxcnc(tmp_path):
    """PLANE SPATIAL/EULER/RELATIV/VECTOR/POINTS/PROJECTED/AXIAL + TRANS DATUM in der Ebene."""
    src = open(os.path.join(os.path.dirname(__file__), "plane_varianten.h")).read()
    res = translate(src)
    assert not res.errors, [str(e) for e in res.errors]
    # G53.2 (Orientierung) braucht die Kinematik der laufenden Steuerung: hier weglassen
    lines = [l for l in res.gcode.splitlines() if not re.match(r"(G53\.2|#<_q12[012]>|M42[89])", l)]
    gcode = "\n".join(lines) + "\n"
    ref = _work_points_rs274(gcode, tmp_path)
    tr = trace(gcode, [NGC_DIR])
    assert not tr.errors, tr.errors
    mine = [tuple(round(x, 3) for x in m.points[-1][:3]) for m in tr.moves]
    assert len(mine) == len(ref)
    for a, b in zip(mine, ref):
        assert max(abs(a[i] - b[i]) for i in range(3)) < 0.002, (a, b)
