"""Sprachen: Übersetzungsdatei vollständig und die Oberfläche startet auf Englisch."""

import os
import re
import subprocess
import sys

HERE = os.path.dirname(__file__)
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from cyclo import i18n  # noqa: E402


def test_po_complete_and_consistent():
    import i18n_extract

    found = i18n_extract.collect()
    en = i18n.read_po(os.path.join(i18n.LOCALE, "en.po"))
    missing = [m for m in found if not en.get(m)]
    assert not missing, f"Ohne Übersetzung (tools/i18n_extract.py --missing en): {missing[:10]}"
    for m, t in en.items():
        ph = sorted(re.findall(r"\{[^{}]*\}", m))
        assert ph == sorted(re.findall(r"\{[^{}]*\}", t)), f"Platzhalter passen nicht: {m!r} -> {t!r}"


def test_read_po_multiline(tmp_path):
    p = tmp_path / "x.po"
    p.write_text('msgid ""\nmsgstr ""\n"Language: x\\n"\n\nmsgid ""\n"Zeile 1\\n"\n"Zeile 2"\nmsgstr "A\\nB"\n\n'
                 '#, fuzzy\nmsgid "alt"\nmsgstr "old"\n', encoding="utf-8")
    d = i18n.read_po(str(p))
    assert d == {"Zeile 1\nZeile 2": "A\nB"}


def test_language_choice(tmp_path, monkeypatch):
    ini = tmp_path / "m.ini"
    ini.write_text("[CYCLO]\nLANGUAGE = en\n")
    monkeypatch.delenv("CYCLO_LANG", raising=False)
    monkeypatch.setattr(i18n, "USER_FILE", str(tmp_path / "lang"))
    try:
        assert i18n.init(str(ini)) == "en" and i18n.tr("Speichern") == "Save"
        i18n.save_user_language("de")
        monkeypatch.delenv("CYCLO_LANG", raising=False)
        assert i18n.init(str(ini)) == "de" and i18n.tr("Speichern") == "Speichern"
        assert i18n.set_language("xx") == "de"     # unbekannt -> Deutsch
    finally:
        i18n.set_language("de")


GUI_EN = r"""
import os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["CYCLO_LANG"] = "en"
sys.path.insert(0, sys.argv[1])
from cyclo import i18n; i18n.init()
from PyQt5.QtWidgets import QApplication, QPushButton
from cyclo import NGC_DIR, CYCLO_ROOT
from cyclo.backend.mock import MockBackend
from cyclo.gui import theme
from cyclo.gui.mainwindow import Controller, MainWindow, SettingsDialog
from cyclo.dialog.translator import translate
app = QApplication([])
be = MockBackend(axes="XYZB", tool_table=os.path.join(CYCLO_ROOT, "examples", "tool.tbl"), subroutine_path=[NGC_DIR])
c = Controller(be); theme.apply(app, c.palette); w = MainWindow(c); w.show()
for m in ("start", "files", "tables", "program", "manual", "run"):
    c.set_mode(m); app.processEvents()
texts = {b.text() for b in w.findChildren(QPushButton)}
assert "Save" in texts and "Speichern" not in texts, sorted(texts)[:40]
SettingsDialog(w, False, 11)
from cyclo.gui.halplan import HalPlanWindow
HalPlanWindow(None, None, demo=True)
r = translate("0 BEGIN PGM T MM\n1 L\n2 END PGM T MM\n")
assert any("without coordinates" in str(m) for m in r.messages), r.messages
print("OK")
"""


def test_gui_starts_in_english():
    r = subprocess.run([sys.executable, "-c", GUI_EN, os.path.abspath(ROOT)], capture_output=True, text=True,
                       timeout=120)
    assert r.stdout.strip().endswith("OK"), r.stdout + r.stderr
