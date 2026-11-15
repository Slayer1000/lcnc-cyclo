"""Programmlauf: Satzvorlauf, Überspringen (/), Halt bei M1."""

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo.dialog.translator import Translator, TranslatorConfig  # noqa: E402

PGM = "0 BEGIN PGM S MM\n1 L X+10 FMAX\n/2 L X+20 FMAX\n3 L X+30 FMAX\n4 END PGM S MM\n"


def test_skip_blocks():
    on = Translator(TranslatorConfig(skip_blocks=True)).translate_text(PGM, "S.h").gcode
    off = Translator(TranslatorConfig()).translate_text(PGM, "S.h").gcode
    assert "X20" not in on and "(/ ausgeblendet)" in on
    assert "X20" in off and "_cyclo_skip" not in off


def test_block_scan():
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from cyclo import CYCLO_ROOT, NGC_DIR
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller

    be = MockBackend(axes="XYZB", tool_table=os.path.join(CYCLO_ROOT, "examples", "tool.tbl"),
                     subroutine_path=[NGC_DIR])
    c = Controller(be)
    be.estop_reset()
    be.machine_on()
    c.select_run_doc(os.path.join(CYCLO_ROOT, "examples", "BOHREN_200.h"))
    src = next(i for i, ln in enumerate(c.run_doc.text.split("\n")) if ln.startswith("11 TOOL CALL"))
    gline, pre, target = c.block_scan_plan(src)
    assert pre[0] == "G53 G0 Z0" and pre[1] == "T2 M6 G43"
    assert pre[-2].startswith("G90 G0 X") and pre[-1].startswith("G1 Z")
    import pytest

    with pytest.raises(ValueError):                       # Satz ohne G-Code (Q-Parameterzeile)
        c.block_scan_plan(6)
    c.start_block_scan(src, pre, gline)
    end = time.monotonic() + 10
    while getattr(c, "_scan", None) and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.02)
    st = be.poll()
    assert c._scan is None and st.task_mode == "auto" and st.tool == 2
    be.set_optional_stop(False)
    assert not be.poll().optional_stop


def test_render_section_and_tool_colors():
    from cyclo.sim.dexel import ToolShape, ZMap, render

    zm = ZMap.from_stock((0, 0, -10), (20, 10, 0), max_cells=2000)
    zm.cur_tool = 3
    zm.cut((5, 5, -2), (15, 5, -2), ToolShape(radius=2.0))
    assert (zm.tid == 3).any() and (zm.tid == 0).any()
    a = render(zm, 120, 80, 30, 30, 4.0, (10, 5, -5))
    b = render(zm, 120, 80, 30, 30, 4.0, (10, 5, -5), tool_colors=True, section=("Y", 5.0))
    assert a.shape == b.shape and (a != b).any()
