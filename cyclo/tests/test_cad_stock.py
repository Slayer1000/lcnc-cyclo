"""Rohteil um das CAD-Modell (fester/relativer Quader, Aufrunden) und Dialog."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

from cyclo.cad.stock import (StockSpec, blk_form_lines, compute, compute_shape, covers, covers_model,  # noqa: E402
                             from_dict, to_dict)

LO, HI = (-26.9, -19.7, -10.0), (49.7, 19.7, 0.0)


def test_relative_none_is_bounding_box():
    assert compute(LO, HI, StockSpec(offset_mode="none")) == (LO, HI)


def test_relative_sides_top_bottom():
    mn, mx = compute(LO, HI, StockSpec(offset_mode="sides", side=2, top=1, bottom=3))
    assert mn == pytest.approx((-28.9, -21.7, -13.0)) and mx == pytest.approx((51.7, 21.7, 1.0))


def test_relative_each_side():
    mn, mx = compute(LO, HI, StockSpec(offset_mode="each", each=(1, 2, 3, 4, 5, 6)))
    assert mn == pytest.approx((-27.9, -22.7, -15.0)) and mx == pytest.approx((51.7, 23.7, 6.0))


def test_round_up_xy_symmetric_z_down():
    mn, mx = compute(LO, HI, StockSpec(offset_mode="none", round_to=5))
    assert mx[0] - mn[0] == pytest.approx(80) and mx[1] - mn[1] == pytest.approx(40)
    assert mx[2] == pytest.approx(0) and mn[2] == pytest.approx(-10)       # Höhe 10 bleibt
    assert (mn[0] + mx[0]) / 2 == pytest.approx((LO[0] + HI[0]) / 2)


def test_fixed_positions():
    spec = StockSpec(mode="fixed", size=(100, 50, 20), pos=("lo", "center", "hi"), pos_offset=(5, 0, 1))
    mn, mx = compute(LO, HI, spec)
    assert mn[0] == pytest.approx(-31.9) and mx[0] == pytest.approx(68.1)
    assert mn[1] == pytest.approx(-25) and mx[1] == pytest.approx(25)
    assert mx[2] == pytest.approx(1) and mn[2] == pytest.approx(-19)
    assert covers_model(mn, mx, LO, HI)
    spec = StockSpec(mode="fixed", size=(100, 50, 20), pos=("origin", "origin", "origin"), pos_offset=(-30, -25, 0))
    mn, mx = compute(LO, HI, spec)
    assert mn == pytest.approx((-30, -25, -20)) and mx == pytest.approx((70, 25, 0))
    small = StockSpec(mode="fixed", size=(10, 10, 5))
    assert not covers_model(*compute(LO, HI, small), LO, HI)


def test_spec_roundtrip():
    s = StockSpec(mode="fixed", size=(1, 2, 3), pos=("lo", "hi", "origin"), round_to=1.0)
    assert from_dict(to_dict(s)) == s


def test_stock_dialog_preview_and_result(tmp_path):
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
    os.environ["XDG_CONFIG_HOME"] = str(tmp_path)
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])  # noqa: F841
    from cyclo.gui.stockdlg import StockDialog

    d = StockDialog(LO, HI)
    seen = []
    d.preview.connect(lambda st: seen.append((st["min"], st["max"])))
    d.off_mode.setCurrentIndex(d.off_mode.findData("sides"))
    d.side.setValue(2.0)
    assert seen and seen[-1][0][0] == pytest.approx(-28.9)
    d.mode.setCurrentIndex(d.mode.findData("fixed"))
    d.size[0].setValue(10)
    assert "ragt" in d.result_lbl.text()
    d.mode.setCurrentIndex(d.mode.findData("tube_fixed"))
    d.diam.setValue(200)
    d.inner.setValue(10)
    st = d.result()
    assert st["shape"] == "cylinder" and st["r"] == pytest.approx(100) and st["ri"] == pytest.approx(5)
    assert "CYLINDER" in d.result_lbl.text()


@pytest.mark.parametrize("mode,rot", [("cyl_rel", "Z"), ("cyl_fixed", "X"), ("tube_rel", "Y"), ("tube_fixed", "Z")])
def test_cylinder_modes_roundtrip(mode, rot):
    from cyclo.dialog.translator import preview_stock
    from cyclo.sim.dexel import ZMap

    spec = StockSpec(mode=mode, rot=rot, diameter=120, inner=20, length=30, radial=1, end_hi=1, end_lo=2,
                     round_to=0.0)
    st = compute_shape(LO, HI, spec)
    assert st["shape"] == "cylinder" and st["rot"] == rot
    if mode.endswith("rel"):
        assert covers(st, LO, HI)
    if mode == "tube_fixed":
        assert st["ri"] == pytest.approx(10)
    if mode.startswith("tube"):
        assert 0 <= st["ri"] < st["r"]
    lines = blk_form_lines(st)
    back = preview_stock("\n".join("0 " + ln for ln in lines))
    assert back["rot"] == rot and back["r"] == pytest.approx(st["r"], abs=1e-3)
    for a, b in zip(back["min"], st["min"]):
        assert a == pytest.approx(b, abs=1e-3)
    z = ZMap.from_stock_dict(back, max_cells=20_000)
    assert z.h.size
