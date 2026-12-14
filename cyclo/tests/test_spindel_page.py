"""Seite "Spindel" (maschinen/Mikron/seiten/spindel.py) mit Werten aus dem simulierten Umrichter."""

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "bin"))

import pytest  # noqa: E402

QtWidgets = pytest.importorskip("PyQt5.QtWidgets")

from cyclo import NGC_DIR  # noqa: E402
from cyclo.backend.mock import MockBackend  # noqa: E402
from cyclo.gui import theme  # noqa: E402
from cyclo.gui.mainwindow import Controller, MainWindow  # noqa: E402

import cyclo_uss  # noqa: E402

PAGE = os.path.join(HERE, "..", "..", "maschinen", "Mikron", "seiten", "spindel.py")


def _spin(app, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def feed(store, comp):
    """Werte der Komponente wie über die HAL-Netze in cyclo_spindel.hal auf die Seiten-Pins legen."""
    for name, v in comp.v.items():
        key = f"spindel.{name}"
        if key in store.types and store.types[key][1] == "in":
            store.set(key, v)


def make(tmp_path):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    os.environ["HOME"] = str(tmp_path)
    os.environ["CYCLO_PAGES"] = PAGE
    try:
        ctrl = Controller(MockBackend(subroutine_path=[NGC_DIR]))
    finally:
        os.environ.pop("CYCLO_PAGES")
    theme.apply(app, ctrl.palette)
    win = MainWindow(ctrl)
    win.resize(1600, 1000)
    win.show()
    return app, ctrl, win


def test_spindel_page_shows_drive_values(tmp_path):
    app, ctrl, win = make(tmp_path)
    mgr = ctrl.pages
    assert not mgr.errors, mgr.errors
    assert [p.title for p in mgr.pages] == ["Spindel"]
    # jeder Pin aus cyclo_spindel.hal existiert auf der Seite
    hal = open(os.path.join(os.path.dirname(PAGE), "..", "cyclo_spindel.hal"), encoding="utf-8").read()
    for word in hal.split():
        if word.startswith("cyclo.spindel."):
            assert word[len("cyclo."):] in mgr.store.types, word

    sim = cyclo_uss.SimDrive()
    sim.freq, sim.zsw = 40000, 0x0337 | (1 << 8) | (1 << 3)
    sim.params.update({132: 155, 133: 50, 134: 575})
    comp = cyclo_uss.make_component("t", use_hal=False)
    poller = cyclo_uss.Poller(comp, lambda: sim)
    for _ in range(6):
        poller.step()
    feed(mgr.store, comp)
    ctrl.set_mode("manual")
    _spin(app, 0.6)
    page = mgr.pages[0]
    texts = [w.text() for w in page.root.findChildren(QtWidgets.QLabel)]
    assert "12000" in texts
    assert any("F002 Überstrom" in t for t in texts)
    assert any("Hochlaufzeit P002" in t for t in texts)
    win.close()
