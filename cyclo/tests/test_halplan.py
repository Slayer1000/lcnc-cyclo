"""HAL-Plan: Modell aus halcmd-Ausgaben (Schnappschuss der Slayer-Simulation) und Fenster."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo.halplan import library as L  # noqa: E402
from cyclo.halplan.edit import POST_FILE, RT_FILE, EditError, HalEditor, read_cmds  # noqa: E402
from cyclo.halplan.model import HalModel, block_of  # noqa: E402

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


def test_library():
    lib = L.build(REPO)
    assert lib["and2"]["addable"] and lib["and2"]["pins"][0]["type"] == "bit"
    assert "Follows" in L.pin_doc(lib, "mux2", "out")
    assert "Proportional" in L.pin_doc(lib, "pid", "Pgain")
    assert "home switch" in L.pin_doc(lib, "motmod", "home-sw-in")
    assert lib["pid"]["functions"] == ["do-pid-calcs"]
    assert not lib["motion"]["addable"] and not lib["lincurve"]["addable"]
    assert L.instance_functions(lib["encoder"], "e") == ["e.update-counters", "e.capture-position"]
    assert L.expand("in-##", 3) == ["in-00", "in-01", "in-02"]
    # mitgelieferte Bibliothek (ohne Quellbaum) passt zum Quellbaum
    assert set(L.load(None)) == set(lib)


def make_ini(tmp_path, twopass=True):
    (tmp_path / "main.hal").write_text("loadrt and2 names=a1,a2\nloadrt timedelay count=2\n"
                                       "loadrt lincurve personality=6\nnet s1 a1.out a2.in0\n")
    ini = tmp_path / "m.ini"
    ini.write_text("[EMC]\nX = 1\n\n[HAL]\n" + ("TWOPASS = on\n" if twopass else "")
                   + "HALFILE = main.hal\nPOSTGUI_HALFILE = post.hal\n\n[TRAJ]\nY = 2\n")
    return str(ini)


def test_editor_stage_apply(tmp_path):
    ini = make_ini(tmp_path)
    e = HalEditor(model(), L.load(REPO), ini, str(tmp_path))
    assert e.add_block("and2", "neu") == "neu"                     # Komponente geladen: nur nach Neustart
    assert e.staged[-1].restart and not e.staged[-1].live
    assert e.add_block("timedelay", "egal") == "timedelay.2"        # count-Form wird fortgezählt
    assert e.add_block("or2", "oder") == "oder"                     # noch nicht geladen: sofort
    assert e.staged[-1].live[0] == ["loadrt", "or2", "names=oder"] and not e.staged[-1].restart
    with __import__("pytest").raises(EditError):
        e.add_block("lincurve", "lc")
    with __import__("pytest").raises(EditError):
        e.add_block("or2", "J0_pid")                                # Name vergeben
    sig = e.connect("halui.machine.is-on", "oder.in0")              # hängt an bestehendes Signal
    assert sig == ":maschine-an" and e.staged[-1].live == [["net", ":maschine-an", "oder.in0"]]
    e.connect("oder.out", "neu.in0", "frei")                        # "neu" kommt erst nach Neustart
    assert e.staged[-1].restart and not e.staged[-1].live
    with __import__("pytest").raises(EditError):
        e.connect("oder.out", "J0_pid.command")                     # bit -> float
    e.set_value("oder.in1", "1")
    e.disconnect("J0_pid.enable")
    m = e.model()
    assert m.blocks["neu"].pending and m.pins["neu.in0"].signal == "frei"
    assert m.pins["oder.in1"].value == "TRUE" and m.pins["J0_pid.enable"].signal is None
    done, errors, restart, backup = e.apply(live=False)
    assert done == 7 and not errors and backup
    assert ["loadrt", "timedelay", "count=1"] in read_cmds(str(tmp_path / RT_FILE))
    post = read_cmds(str(tmp_path / POST_FILE))
    assert ["setp", "oder.in1", "TRUE"] in post and ["unlinkp", "J0_pid.enable"] in post
    txt = open(ini).read()
    assert "HALFILE = main.hal\nHALFILE = cyclo_halplan.hal" in txt
    assert "POSTGUI_HALFILE = post.hal\nPOSTGUI_HALFILE = cyclo_halplan_postgui.hal" in txt
    # wieder öffnen: eigene Dateien werden gelesen, INI nicht doppelt ergänzt
    e2 = HalEditor(model(), L.load(REPO), ini, str(tmp_path))
    assert set(e2.own_instances()) == {"neu", "timedelay.2", "oder"}
    e2.remove_block("oder")
    e2.apply(live=False)
    assert not any("oder" in " ".join(t) for t in read_cmds(str(tmp_path / POST_FILE)))
    assert open(ini).read().count("cyclo_halplan.hal") == 1


def test_editor_without_twopass(tmp_path):
    ini = make_ini(tmp_path, twopass=False)
    e = HalEditor(model(), L.load(REPO), ini, str(tmp_path))
    with __import__("pytest").raises(EditError):
        e.add_block("and2", "neu")
    e.add_block("or2", "oder")
    e.undo()
    assert not e.staged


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
    # alle Infotexte einmal erzeugen (auch für Komponenten ohne Bibliothekseintrag)
    w.model.blocks["J0_pid"].owner = "unbekannt"
    for b in list(w.items):
        w.select_block(b)
        for p in w.model.blocks[b].pins:
            w.info.setHtml(w.pin_html(p))
    for sig in w.model.signals:
        w.select_signal(sig)
    w.rebuild()
    # Bearbeiten im Beispielmodus: nur im Speicher
    w.edit_btn.setChecked(True)
    w._edit(w.editor.add_block, "and2", "probe-1", "servo-thread")
    assert w.items["probe-1"].block.pending
    w._edit(w.editor.connect, "halui.machine.is-on", "probe-1.in0", None)
    assert any(x.dst == "probe-1.in0" for x in w.wires)
    w.editor.apply(live=False)
    w.rebuild()
    assert "probe-1" in w.items and not w.editor.staged
    w.close()
