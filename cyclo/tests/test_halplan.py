"""HAL-Plan: Modell aus halcmd-Ausgaben (Schnappschuss der Slayer-Simulation) und Fenster."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo.halplan.model import HalModel, block_of, load_comp_docs, load_man_docs, pin_doc  # noqa: E402

HERE = os.path.dirname(__file__)
DEMO = os.path.join(HERE, "..", "cyclo", "halplan", "demo")
REPO = os.path.join(HERE, "..", "..")


def model():
    return HalModel.from_snapshot(DEMO)


def test_block_names():
    assert block_of("and_home_x.in0") == "and_home_x"
    assert block_of("joint.0.pos-fb") == "joint.0"
    assert block_of("hm2_7i76e.0.encoder.00.position") == "hm2_7i76e.0.encoder.00"
    assert block_of("hm2_7i76e.0.7i76.0.0.input-03") == "hm2_7i76e.0.7i76.0.0"
    assert block_of("lcec.0.EL2008_M1.dout-0") == "lcec.0.EL2008_M1"
    assert block_of("halui.machine.is-on") == "halui"
    assert block_of("iocontrol.0.tool-change") == "iocontrol.0"


def test_snapshot_parsed():
    m = model()
    assert len(m.pins) > 1000 and len(m.signals) > 50
    s = m.signals["J0:vel"]
    assert s.writer == "J0_vel.out" and "J0_accel.in" in s.readers
    assert m.pins["J0_accel.in"].signal == "J0:vel"
    assert m.blocks["J0_pid"].owner == "pid"
    assert ("servo-thread", 3) in m.blocks["J0_pid"].funct


def test_layout_and_trace():
    m = model()
    vis = m.visible_blocks()
    layers = m.layout(vis)
    assert sum(len(v) for v in layers.values()) == len(vis)
    assert m.blocks["J0_accel"].layer > m.blocks["J0_vel"].layer
    assert m.trace("J0:vel", forward=True) >= {"J0:vel", "J0:acc"}
    assert "J0:vel" in m.trace("J0:acc", forward=False)


def test_update_values():
    m = model()
    m.update_values("bit   TRUE  :maschine-an ==> x <== y\n")
    assert m.signals[":maschine-an"].value == "TRUE"


def test_sources(tmp_path):
    (tmp_path / "a.hal").write_text("net sig-a x.out => y.in\nsource b.hal\n")
    (tmp_path / "b.hal").write_text("# Kommentar\nsetp y.gain 2\nnet sig-b z.out y.in2\n")
    m = HalModel()
    m.scan_sources([str(tmp_path / "a.hal")])
    assert m.sources == {"sig-a": "a.hal:1", "sig-b": "b.hal:3"}
    assert m.setp["y.gain"] == "b.hal:2"


def test_docs():
    comp = load_comp_docs(os.path.join(REPO, "src", "hal", "components"))
    assert comp["and2"]["pins"]["in0"][0] == "in"
    assert pin_doc(comp, "mux2", "out").startswith("Follows")
    man = load_man_docs(os.path.join(REPO, "docs", "src", "man", "man9"))
    assert "Proportional" in pin_doc(man, "pid", "Pgain")
    assert "home switch" in pin_doc(man, "motmod", "home-sw-in")


def test_window_demo():
    from PyQt5 import QtWidgets

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from cyclo.gui.halplan import HalPlanWindow

    w = HalPlanWindow(None, None, demo=True)
    w.show()
    app.processEvents()
    assert "J0_pid" in w.items and w.wires
    w.select_signal("J0:vel")
    w.trace(True)
    assert {"J0:vel", "J0:acc"} <= w.focus_sigs
    assert any(x.hi for x in w.wires)
    w.search.setText("j0_pid")
    w.find()
    assert w.items["J0_pid"].mark
    w.all_pins.setChecked(True)
    assert len(w.items["J0_pid"].ins) > 5
    w.close()
