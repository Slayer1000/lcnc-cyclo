"""Simulationsmaschinen nach Kinematik-Katalog: Tischdrehachsen, Beispielteile, Konfigurationen."""

import math
import os
import re
import sys

import numpy as np
import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
from cyclo import NGC_DIR  # noqa: E402
from cyclo.dialog.translator import Translator, TranslatorConfig  # noqa: E402
from cyclo.machines import MACHINES  # noqa: E402
from cyclo.sim import workframe  # noqa: E402
from cyclo.sim.dexel import ToolShape, ZMap  # noqa: E402
from cyclo.sim.machinecheck import check_program, default_datum, link_transform  # noqa: E402
from cyclo.sim.tracer import Tracer  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
EX = os.path.join(ROOT, "cyclo", "examples", "sim")
CFG = os.path.join(ROOT, "configs", "sim", "cyclo")

# Kurzname -> (Modell, Beispielprogramm, Drehachsen)
SIMS = {
    "F3": ("f3", "F3_DECKEL.h", ""),
    "F4-T-C": ("f4_t_c", "F4-T-C_FLANSCH.h", "C"),
    "F4-T-A": ("f4_t_a", "F4-T-A_WELLE.h", "A"),
    "F5-TT-AC": ("f5_tt_ac", "F5-TT-AC_FASENBLOCK.h", "AC"),
    "F5-TT-BC": ("f5_tt_bc", "F5-TT-BC_FASENBLOCK.h", "BC"),
    "F5-KK-CB-G": ("f5_kk_cb_g", "F5-KK-CB-G_FASENBLOCK.h", "BC"),
    "F5-KT-BC": ("f5_kt_bc", "F5-KT-BC_FASENBLOCK.h", "BC"),
    # cyclokins (eigene Kinematik, Kopf- und Tischachsen über HAL-Parameter)
    "F4-K-A": ("f4_k_a", "F4-K-A_FASENBLOCK.h", "A"),
    "F5-KK-CA-G": ("f5_kk_ca_g", "F5-KK-CA-G_FASENBLOCK.h", "AC"),
    "F5-KK-CB-E": ("f5_kk_cb_e", "F5-KK-CB-E_FASENBLOCK.h", "BC"),
    "F5-KK-CA-E": ("f5_kk_ca_e", "F5-KK-CA-E_FASENBLOCK.h", "AC"),
    "F5-KT-AC": ("f5_kt_ac", "F5-KT-AC_FASENBLOCK.h", "AC"),
    "F5-KT-BA": ("f5_kt_ba", "F5-KT-BA_FASENBLOCK.h", "AB"),
    "F5-KT-B45C": ("f5_kt_b45c", "F5-KT-B45C_FASENBLOCK.h", "BC"),
    "F5-TT-B45C": ("f5_tt_b45c", "F5-TT-B45C_FASENBLOCK.h", "BC"),
}
CYCLOKINS = [v[0] for k, v in SIMS.items() if k in ("F4-K-A", "F5-KK-CA-G", "F5-KK-CB-E", "F5-KK-CA-E", "F5-KT-AC",
                                                   "F5-KT-BA", "F5-KT-B45C", "F5-TT-B45C")]


def _tools():
    out = {}
    for ln in open(os.path.join(EX, "werkzeuge.tbl"), encoding="utf-8"):
        m = re.match(r"T(\d+)\s+P\d+\s+D([-+\d.]+)\s+Z([-+\d.]+)\s*;(\S+)(.*)", ln)
        if m:
            d = {"R": float(m.group(2)) / 2, "L": float(m.group(3)), "NAME": m.group(4)}
            for k, v in re.findall(r"(\w+)=([-\d.]+)", m.group(5)):
                d[{"TANGLE": "T_ANGLE"}.get(k, k)] = float(v)
            out[int(m.group(1))] = d
    return out


def _run(kind):
    model, prog, rot = SIMS[kind]
    m = MACHINES[model]()
    tools = _tools()
    res = Translator(TranslatorConfig(rotary_axes=rot or "B", tools=tools)).translate_text(
        open(os.path.join(EX, prog), encoding="utf-8").read(), prog)
    datum = default_datum(m, res.stock)
    tr = Tracer([NGC_DIR], tool_lengths={t: d["L"] for t, d in tools.items()},
                tool_radii={t: d["R"] for t, d in tools.items()}, orient=m.orient,
                work_offset=datum).trace_text(res.gcode, "x.ngc")
    return m, tools, res, datum, tr


@pytest.mark.parametrize("kind", list(SIMS))
def test_example_runs_clean(kind):
    m, tools, res, datum, tr = _run(kind)
    assert not [x for x in res.messages if x.severity == "error"]
    assert not tr.errors and tr.moves
    assert check_program(m, tr.moves, tools, datum, res.stock) == []
    zm = ZMap.from_stock_dict(res.stock)
    zm.kin = (m, datum, {t: d["L"] for t, d in tools.items()})
    zm.run(tr.moves, {t: ToolShape.from_table(d) for t, d in tools.items()})
    assert zm.events == []
    assert zm.removed_volume() > 5000


@pytest.mark.parametrize("kind", list(SIMS))
def test_config_matches_model(kind):
    model, prog, _rot = SIMS[kind]
    d = os.path.join(CFG, f"cyclo_{kind}")
    ini = open(os.path.join(d, f"cyclo_{kind}.ini"), encoding="utf-8").read()
    assert f"MACHINE_MODEL = {model}" in ini
    op = re.search(r"^OPEN_FILE = (.+)$", ini, re.M).group(1)
    assert os.path.isfile(os.path.normpath(os.path.join(d, op))) and op.endswith(prog)
    m = MACHINES[model]()
    coords = re.search(r"^COORDINATES = (\w+)$", ini, re.M).group(1)
    assert coords.rstrip("UVW") == m.axes      # U V W nur für die Kinematik (5axiskins: W)
    var = dict(ln.split("\t") for ln in open(os.path.join(d, f"cyclo_{kind}.var.vorlage")).read().splitlines())
    g54 = tuple(float(var[str(n)]) for n in (5221, 5222, 5223))
    assert g54 == pytest.approx(tuple(default_datum(m, None)))
    for k in ("x", "y", "z"):
        mm = re.search(rf"{k}-rot-point (\S+)", ini)
        if mm:
            assert float(mm.group(1)) == pytest.approx(g54["xyz".index(k)])
    for ax, (lo, hi) in m.limits.items():
        sec = re.search(rf"\[AXIS_{ax}\]\nMIN_LIMIT = (\S+)\nMAX_LIMIT = (\S+)", ini)
        assert (float(sec.group(1)), float(sec.group(2))) == (lo, hi)


def _trt_forward(kind, J, rot):
    """xyzac-/xyzbc-trt-kins (conventional-directions = 0, Versätze 0): Gelenke -> Werkstück (wie trtfuncs.c)."""
    x, y, z = np.asarray(J[:3]) - rot
    if kind == "AC":
        a, c = math.radians(J[3]), math.radians(J[5])
        p = (math.cos(c) * x + math.sin(c) * math.cos(a) * y + math.sin(c) * math.sin(a) * z,
             -math.sin(c) * x + math.cos(c) * math.cos(a) * y + math.cos(c) * math.sin(a) * z,
             -math.sin(a) * y + math.cos(a) * z)
    else:
        b, c = math.radians(J[4]), math.radians(J[5])
        p = (math.cos(c) * math.cos(b) * x + math.sin(c) * y - math.cos(c) * math.sin(b) * z,
             -math.sin(c) * math.cos(b) * x + math.cos(c) * y + math.sin(c) * math.sin(b) * z,
             math.sin(b) * x + math.cos(b) * z)
    return np.asarray(p) + rot


@pytest.mark.parametrize("kind,model", [("AC", "f5_tt_ac"), ("BC", "f5_tt_bc")])
def test_table_kinematics_like_trt_kins(kind, model):
    m = MACHINES[model]()
    rot = m.table_origin()
    rng = np.random.default_rng(1)
    for _ in range(20):
        q = (rng.uniform(-40, 40), rng.uniform(-40, 40), rng.uniform(0, 60),
             rng.uniform(-90, 20) if kind == "AC" else 0.0, rng.uniform(-20, 90) if kind == "BC" else 0.0,
             rng.uniform(-180, 180))
        J = m.tip_joints(q, rot, tcp=True)
        world = _trt_forward(kind, (*J, *q[3:]), rot)
        assert world - rot == pytest.approx(np.asarray(q[:3]), abs=1e-9)


@pytest.mark.parametrize("model", ["f4_t_a", "f4_t_c", "f5_tt_ac", "f5_tt_bc"])
def test_workpiece_point_stays_on_table(model):
    """Ein Punkt des Werkstücks (Glied „work“) liegt bei jeder Stellung unter der Werkzeugspitze."""
    m = MACHINES[model]()
    d = default_datum(m, None)
    q = (12.0, -7.0, 15.0, -30.0 if "A" in m.axes else 0.0, 40.0 if m.axes.endswith("BC") else 0.0,
         65.0 if "C" in m.axes else 0.0)
    for tcp in (False, True):
        j = m.joints_for(q, d, 0.0, tcp)
        p, _u = m.work_frame(q, d, tcp)
        R, t = link_transform(m, "work", j)
        tip_world = R @ (np.asarray(p) + d) + t       # Werkstückpunkt in der Maschine
        assert tip_world == pytest.approx((0.0, 0.0, j["Z"]), abs=1e-9)   # Spitze: X/Y 0, Z = Gelenk


@pytest.mark.parametrize("model", ["f4_t_a", "f5_tt_ac", "f5_tt_bc"])
def test_orient_table(model):
    m = MACHINES[model]()
    normals = [(0, 0, 1), (0, -0.5, math.sqrt(3) / 2)] if model == "f4_t_a" else \
        [(0, 0, 1), (0.5, 0.5, math.sqrt(0.5)), (-1, 0, 0), (0, 1, 0)]
    for n in normals:
        n = np.asarray(n, float) / np.linalg.norm(n)
        sol = m.orient(n)
        R, _t = m.table_transform(sol)
        assert R.T @ np.array([0, 0, 1.0]) == pytest.approx(n, abs=1e-9)
        for k, v in sol.items():
            assert m.limits[k][0] - 1e-9 <= v <= m.limits[k][1] + 1e-9


def _fiveaxis_forward(J, P, L):
    """5axiskins (W = 0): Gelenke -> Weltpunkt (Spitze + L in Z wegen G43), wie fiveaxis_forward in 5axiskins.c."""
    x, y, z, b, c = J
    r = P + L
    ph, th = math.radians(180.0 - b), math.radians(c)
    return np.array([x + r * math.sin(ph) * math.cos(th), y + r * math.sin(ph) * math.sin(th),
                     z + P + L + r * math.cos(ph)])


def _max_forward(J, P, L):
    """maxkins (conventional-directions 0, U V W = 0): Gelenke -> Weltpunkt, wie max_forward in maxkins.c."""
    x, y, z, b, c = J
    con = -1.0
    zb, xb = (P + L) * math.cos(math.radians(b)), (P + L) * math.sin(math.radians(b))
    mx, my = x - con * xb, y
    r, th = math.hypot(mx, my), math.atan2(my, mx) + math.radians(c)
    return np.array([r * math.cos(th), r * math.sin(th), z - zb + P + L])


@pytest.mark.parametrize("model,fwd", [("f5_kk_cb_g", _fiveaxis_forward), ("f5_kt_bc", _max_forward)])
def test_head_kinematics_like_linuxcnc(model, fwd):
    """Gelenke aus dem Maschinenmodell (TCP) ergeben mit der LinuxCNC-Vorwärtskinematik wieder den Programmpunkt."""
    m = MACHINES[model]()
    d = np.asarray(default_datum(m, None))
    P, L = m.pivot_length, 85.0
    rng = np.random.default_rng(2)
    for _ in range(20):
        q = (rng.uniform(-40, 40), rng.uniform(-40, 40), rng.uniform(0, 60), 0.0, rng.uniform(-90, 90),
             rng.uniform(-180, 180))
        j = m.joints_for(q, d, L, tcp=True)
        world = fwd((j["X"], j["Y"], j["Z"], j["B"], j["C"]), P, L)
        assert world == pytest.approx(np.asarray(q[:3]) + d + (0.0, 0.0, L), abs=1e-9)


@pytest.mark.parametrize("model", ["f5_kk_cb_g", "f5_kt_bc"] + CYCLOKINS)
def test_head_tool_tip_and_axis(model):
    """Werkzeugspitze am Glied „tool“ = Programmpunkt im Werkstück (mit TCP), ohne TCP schwenkt sie aus."""
    m = MACHINES[model]()
    d = np.asarray(default_datum(m, None))
    L = 70.0
    q = (12.0, -7.0, 15.0, 25.0, 35.0, 120.0)
    for tcp in (False, True):
        j = m.joints_for(q, d, L, tcp)
        R, t = link_transform(m, "tool", j)
        tip = R @ np.array([0.0, 0.0, -L]) + t                  # Maschine (Tischglied bei X/Y 0)
        Rw, tw = link_transform(m, "work", j)
        p_work = Rw.T @ (tip - tw) - d                          # Werkstückpunkt unter der Spitze
        p, u = m.work_frame(q, d, tcp, L)
        assert p_work == pytest.approx(p, abs=1e-9)
        assert Rw.T @ (R @ np.array([0.0, 0.0, 1.0])) == pytest.approx(u, abs=1e-9)
        if tcp or m.always_tcp:
            assert p == pytest.approx(q[:3], abs=1e-9)
        else:
            assert np.linalg.norm(np.asarray(p) - q[:3]) > 10.0


@pytest.mark.parametrize("model", ["f5_kk_cb_g", "f5_kt_bc"] + [k for k in CYCLOKINS if k != "f4_k_a"])
def test_orient_head(model):
    m = MACHINES[model]()
    for n in [(0, 0, 1), (0.5, 0.5, math.sqrt(0.5)), (-1, 0, 0.2), (0, 1, 0.3), (0, -0.5, math.sqrt(3) / 2)]:
        n = np.asarray(n, float) / np.linalg.norm(n)
        if model == "f5_kt_ba" and n[2] < 0.25:
            continue          # Kopf B ±95° mit Teilapparat A: flach liegende Achse nur teilweise erreichbar
        sol = m.orient(n)
        j = {"A": 0.0, "B": 0.0, "C": 0.0, **sol}
        R, _t = m.table_transform(j)
        assert R.T @ m.tool_axis(j) == pytest.approx(n, abs=1e-9)
        for k, v in sol.items():
            assert m.limits[k][0] - 1e-9 <= v <= m.limits[k][1] + 1e-9
    assert all(v == 0.0 for v in m.orient((0, 0, 1)).values())


# ------------------------------------------------------------------ cyclokins (C) gegen das Modell
SRC = os.path.join(ROOT, "src")
_ORDER = ["tool-length"] + [f"{c}{n}-{k}" for c in ("head", "table") for n in (1, 2)
                            for k in ("axis", "vx", "vy", "vz", "px", "py", "pz")]


@pytest.fixture(scope="module")
def cyclokins_bin(tmp_path_factory):
    import shutil
    import subprocess

    cc = shutil.which("gcc") or shutil.which("cc")
    if not cc or not os.path.isfile(os.path.join(ROOT, "include", "kins_module.h")):
        pytest.skip("kein C-Compiler oder keine LinuxCNC-Header")
    out = str(tmp_path_factory.mktemp("ck") / "ck")
    inc = [os.path.join(ROOT, "include"), SRC] + [os.path.join(SRC, d) for d in (
        "emc/kinematics", "libnml/posemath", "emc/nml_intf", "emc/motion", "hal", "rtapi")]
    subprocess.run([cc, "-O1", "-DRTAPI", *[f"-I{i}" for i in inc], "-o", out,
                    os.path.join(HERE, "cyclokins", "cyclokins_math.c"), "-lm"], check=True)
    return out


def _ck(binary, m, L, lines):
    import subprocess

    d = dict(m.cyclokins_params())
    d["tool-length"] = L
    par = [d.get(k, 1.0 if k.endswith("vz") else 0.0) for k in _ORDER]
    inp = " ".join(map(str, par)) + "\n" + "\n".join(lines) + "\n"
    res = subprocess.run([binary], input=inp, capture_output=True, text=True, check=True).stdout
    return [np.array(list(map(float, ln.split()))) for ln in res.splitlines()]


@pytest.mark.parametrize("model", ["f5_kk_cb_g", "f5_kt_bc", "f5_tt_ac", "f5_tt_bc", "f4_t_a"] + CYCLOKINS)
def test_cyclokins_like_model(cyclokins_bin, model):
    """Die LinuxCNC-Kinematik cyclokins rechnet wie das Maschinenmodell (vorwärts, rückwärts, Frames)."""
    m = MACHINES[model]()
    rng = np.random.default_rng(3)
    L = 63.0
    lines, expect = [], []
    for _ in range(15):
        q = np.array([*rng.uniform(-50, 50, 3), *rng.uniform(-100, 100, 3)])
        j = m.joints_for(q, (0.0, 0.0, 0.0), L, tcp=True)
        J = np.array([j[k] for k in "XYZABC"])
        pose = q + (0.0, 0.0, L, 0.0, 0.0, 0.0)
        R, _t = m.table_transform(j)
        lines += ["i " + " ".join(map(str, pose)), "f " + " ".join(map(str, J)), "r " + " ".join(map(str, J))]
        expect += [J, pose, np.concatenate([R[:, 2], m.tool_axis(j)])]
    for got, want in zip(_ck(cyclokins_bin, m, L, lines), expect):
        assert got == pytest.approx(want, abs=1e-9)


@pytest.mark.parametrize("model", CYCLOKINS)
def test_cyclokins_config_has_model_geometry(model):
    kind = next(k for k, v in SIMS.items() if v[0] == model)
    ini = open(os.path.join(CFG, f"cyclo_{kind}", f"cyclo_{kind}.ini"), encoding="utf-8").read()
    assert re.search(r"^KINEMATICS = cyclokins coordinates=(\w+) sparm=identityfirst$", ini, re.M).group(1) == \
        MACHINES[model]().axes.lower()
    setp = dict(re.findall(r"^HALCMD = setp cyclokins\.(\S+) (\S+)$", ini, re.M))
    for name, val in MACHINES[model]().cyclokins_params():
        assert float(setp[name]) == pytest.approx(val, abs=1e-11)


def test_display_moves_keep_count():
    m, tools, res, datum, tr = _run("F4-T-C")
    dm = workframe.display_moves(m, datum, tr.moves)
    assert len(dm) == len(tr.moves)
    assert workframe.bounds(dm) is not None


def test_tracer_tracks_tcp():
    t = Tracer(tcp_codes=(428, 429)).trace_text("G0 X1\nM428\nG1 X2 F100\nM429\nG1 X3\nM2\n")
    assert [mv.tcp for mv in t.moves] == [False, True, False]
