"""Berechnete Programme auf der Platte: Treffer nur bei passender Prüfsumme."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

PROG = """0 BEGIN PGM D MM
1 BLK FORM 0.1 Z X+0 Y+0 Z-20
2 BLK FORM 0.2 X+100 Y+100 Z+0
3 TOOL CALL 2 Z S3000 F500
4 L X+0 Y+0 Z+2 R0 FMAX M3
5 L Z-2 F200
6 L X+50
7 END PGM D MM
"""
TOOLS = {2: {"T": 2, "NAME": "F10", "L": 50.0, "R": 5.0}, 7: {"T": 7, "NAME": "B6", "L": 80.0, "R": 3.0}}


def _ctrl(tools=TOOLS):
    from cyclo.backend.mock import MockBackend
    from cyclo.gui import mainwindow
    from cyclo.gui.mainwindow import Controller

    c = Controller(MockBackend("XYZ"))
    c.set_tools(tools, {}, tools)
    calls = []
    orig = mainwindow.Translator

    class Counting(orig):
        def translate_text(self, *a, **k):
            calls.append(1)
            return super().translate_text(*a, **k)

    mainwindow.Translator = Counting
    return c, calls, lambda: setattr(mainwindow, "Translator", orig)


def test_disk_cache(tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])  # noqa: F841 – lebt so lange wie der Test
    from cyclo import compilecache as cc

    monkeypatch.setattr(cc, "DIR", str(tmp_path / "cache"))
    p = tmp_path / "D.h"
    p.write_text(PROG)

    c, calls, undo = _ctrl()
    d1 = c.load_doc(str(p))
    undo()
    assert calls == [1] and d1.trace.moves

    c, calls, undo = _ctrl()  # neuer Start: aus dem Zwischenspeicher
    d2 = c.load_doc(str(p))
    undo()
    assert calls == [] and len(d2.trace.moves) == len(d1.trace.moves)
    assert open(d2.gcode_path).read() == d1.result.gcode

    c, calls, undo = _ctrl({**TOOLS, 7: {**TOOLS[7], "R": 2.0}})  # unbenutztes Werkzeug geändert: Treffer
    c.load_doc(str(p))
    undo()
    assert calls == []

    c, calls, undo = _ctrl({**TOOLS, 2: {**TOOLS[2], "L": 55.0}})  # benutztes Werkzeug: neu rechnen
    c.load_doc(str(p))
    undo()
    assert calls == [1]

    for root, _, files in os.walk(cc.DIR):  # beschädigte Datei: neu rechnen, kein Fehler
        for f in files:
            open(os.path.join(root, f), "wb").write(b"kaputt")
    c, calls, undo = _ctrl()
    c.load_doc(str(p))
    undo()
    assert calls == [1]


def test_prune(tmp_path):
    from cyclo import compilecache as cc

    d = str(tmp_path / "c")
    for i in range(5):
        cc.store(cc.digest(i), {"x": os.urandom(2000)}, d)
    cc.prune(d, max_bytes=5000)
    n = sum(len(f) for _, _, f in os.walk(d))
    assert 1 <= n <= 3
    assert cc.clear(d) == n
