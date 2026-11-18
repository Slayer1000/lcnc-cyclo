"""Systemlast aus /proc: Kernlisten, Last je Kern, RT-/GUI-Mittel, Speicher, Anzeige."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo import sysload  # noqa: E402


def _stat(p, rows):
    p.write_text("cpu  0 0 0 0 0 0 0 0 0 0\n" + "".join(
        f"cpu{n} {u} 0 {s} {i} 0 0 0 0 0 0\n" for n, (u, s, i) in enumerate(rows)))


def test_cpu_list():
    assert sysload.parse_cpu_list("1,3-5\n") == {1, 3, 4, 5}
    assert sysload.parse_cpu_list("") == set()


def test_isolated_from_cmdline(tmp_path):
    (tmp_path / "iso").write_text("\n")
    (tmp_path / "cmd").write_text("BOOT_IMAGE=/vmlinuz quiet isolcpus=domain,managed_irq,2-3 nohz_full=2-3\n")
    assert sysload.isolated_cpus(str(tmp_path / "iso"), str(tmp_path / "cmd")) == {2, 3}
    (tmp_path / "iso").write_text("3\n")
    assert sysload.isolated_cpus(str(tmp_path / "iso"), str(tmp_path / "cmd")) == {3}


def test_sampler(tmp_path):
    st, mem = tmp_path / "stat", tmp_path / "mem"
    mem.write_text("MemTotal:  8000000 kB\nMemFree: 1 kB\nMemAvailable:  6000000 kB\n")
    _stat(st, [(0, 0, 0)] * 4)
    s = sysload.Sampler(str(st), str(mem), rt_cpus={3}, gui_cpus={0, 1, 2, 3})
    # 1 s: Kern 0 50 % beschäftigt, Kern 1 0 %, Kern 2 100 %, Kern 3 (RT) 20 %
    _stat(st, [(30, 20, 50), (0, 0, 100), (100, 0, 0), (10, 10, 80)])
    ld = s.sample()
    assert ld.per_cpu == {0: 50.0, 1: 0.0, 2: 100.0, 3: 20.0}
    assert ld.rt == 20.0 and ld.gui == 50.0 and ld.gui_cpus == {0, 1, 2}
    assert round(ld.mem_pct) == 25


def test_label(tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QApplication

    globals().setdefault("_APP", QApplication.instance() or QApplication([]))
    from cyclo import prefs

    monkeypatch.setattr(prefs, "PATH", str(tmp_path / "e.json"))
    from cyclo.gui.frame import SysLoadLabel

    w = SysLoadLabel()
    assert not w.isVisibleTo(None) or w.isHidden()
    prefs.set_many({"show_sysload": True})
    w.apply_pref()
    assert not w.isHidden() and w._timer.isActive()
    w.refresh()
    assert "RT" in w.text() and "GUI" in w.text() and "RAM" in w.text()
    prefs.set_many({"show_sysload": False})
    w.apply_pref()
    assert w.isHidden() and not w._timer.isActive()
