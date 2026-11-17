"""Programme werden nur neu übersetzt, wenn sich Text oder benutzte Werkzeugdaten ändern."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

PROG = """0 BEGIN PGM T MM
1 BLK FORM 0.1 Z X+0 Y+0 Z-20
2 BLK FORM 0.2 X+100 Y+100 Z+0
3 TOOL CALL 2 Z S3000 F500
4 L X+0 Y+0 Z+2 R0 FMAX M3
5 L Z-2 F200
6 L X+50
7 END PGM T MM
"""


def test_cache(tmp_path):
    from PyQt5.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller

    c = Controller(MockBackend("XYZ"))
    p = tmp_path / "T.h"
    p.write_text(PROG)
    tools = {2: {"T": 2, "NAME": "F10", "L": 50.0, "R": 5.0}, 7: {"T": 7, "NAME": "B6", "L": 80.0, "R": 3.0}}
    c.set_tools(tools, {}, tools)
    doc = c.load_doc(str(p))
    runs = []
    c.docCompiled.connect(lambda d: runs.append(d))
    base = len(runs)

    c.set_tools({**tools, 2: {**tools[2], "DOC": "Kommentar", "MFR": "X"}}, {}, None)  # irrelevant
    assert len(runs) == base
    c.set_tools({**tools, 7: {**tools[7], "R": 2.5}}, {}, None)  # anderes Werkzeug
    assert len(runs) == base
    c.set_tools({**tools, 2: {**tools[2], "L": 51.0}}, {}, None)  # benutztes Werkzeug
    assert len(runs) == base + 1
    c.compile(doc)  # nichts geändert
    assert len(runs) == base + 1
    c.update_text(doc, PROG.replace("X+50", "X+60"))
    assert len(runs) == base + 2
    c.cfg.skip_blocks = not getattr(c.cfg, "skip_blocks", False)
    c.compile(doc)
    assert len(runs) == base + 3
    c.compile(doc, force=True)
    assert len(runs) == base + 4
