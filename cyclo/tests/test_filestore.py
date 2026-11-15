"""Dateiverwaltung: Favoriten, Zuletzt, Papierkorb."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo.filestore import FileStore  # noqa: E402


def test_favorites_recent_trash(tmp_path):
    work, prog = tmp_path / "work", tmp_path / "prog"
    prog.mkdir()
    a = prog / "A.h"
    a.write_text("0 BEGIN PGM A MM\n")
    fs = FileStore(str(work))
    assert fs.toggle_favorite(str(a)) and fs.is_favorite(str(a))
    for i in range(30):
        fs.touch(str(prog / f"P{i}.h"))
    fs.touch(str(a))
    assert fs.recent[0] == str(a) and len(fs.recent) == 25
    fs2 = FileStore(str(work))                          # gespeichert
    assert fs2.favorites == [str(a)] and fs2.recent[0] == str(a)
    name = fs2.delete(str(a))
    assert not a.exists() and not fs2.is_favorite(str(a))
    assert [e["origin"] for e in fs2.trash()] == [str(a)]
    a.write_text("neu")                                 # Platz belegt -> Zusatz im Namen
    dst = fs2.restore(name)
    assert dst.endswith("A (wiederhergestellt).h") and os.path.exists(dst) and not fs2.trash()
    fs2.delete(dst)
    assert fs2.empty_trash() == 1 and not fs2.trash()


def test_files_ws(tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QApplication, QMessageBox

    app = QApplication.instance() or QApplication([])
    from cyclo.gui.workspaces import FilesWS

    prog = tmp_path / "prog"
    prog.mkdir()
    (prog / "B.h").write_text("x")

    class C:
        filestore = FileStore(str(tmp_path / "w"))
        msgs = []

        def notify(self, k, t):
            self.msgs.append(t)

    c = C()
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    ws = FilesWS(c, str(prog))
    c.filestore.toggle_favorite(str(prog / "B.h"))
    ws.nav.setCurrentRow(1)
    assert ws.list.count() == 1
    ws.list.setCurrentRow(0)
    ws.delete_current()
    assert not (prog / "B.h").exists()
    ws.nav.setCurrentRow(3)
    ws.list.setCurrentRow(0)
    ws.restore_current()
    assert (prog / "B.h").exists()
    app.processEvents()
