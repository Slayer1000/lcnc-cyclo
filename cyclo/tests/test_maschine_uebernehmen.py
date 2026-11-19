"""cyclo-neue-maschine: vorhandene Maschine als Kopie übernehmen – das Original bleibt unverändert."""

import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "install"))

import maschine_uebernehmen as mu  # noqa: E402


def _snapshot(root):
    out = {}
    for d, _, files in os.walk(root):
        for f in files:
            p = os.path.join(d, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, root)] = hashlib.md5(fh.read()).hexdigest()
    return out


def _ini(path):
    sec, vals = "", {}
    for line in open(path, encoding="utf-8"):
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            sec = s[1:-1]
        elif s and not s.startswith("#") and "=" in s:
            k, v = (x.strip() for x in s.split("=", 1))
            vals.setdefault((sec, k), []).append(v)
    return vals


def _machine(tmp):
    src = tmp / "configs" / "fraese"
    shared = tmp / "configs" / "gemeinsam"
    (src / "macros").mkdir(parents=True)
    shared.mkdir(parents=True)
    (shared / "nullpunkte.var").write_text("5221 1.0\n")
    (src / "tool.tbl").write_text("T1 P1 D6 Z50 ;Fräser\n")
    (src / "panel.hal").write_text("net x pyvcp.knopf => motion.feed-hold\n")
    (src / "postgui.hal").write_text("source panel.hal\n")
    (src / "fraese.ini").write_text(
        "[EMC]\nMACHINE = Fräse\n"
        "[DISPLAY]\nDISPLAY = axis\nPYVCP = panel.xml\n"
        "[RS274NGC]\n"
        "PARAMETER_FILE = ../gemeinsam/nullpunkte.var\n"
        "SUBROUTINE_PATH = macros:../gemeinsam\n"
        "[HAL]\nHALFILE = LIB:basic_sim.tcl -no_use_hal_manualtoolchange\nHALFILE = maschine.hal\n"
        "POSTGUI_HALFILE = postgui.hal\n"
        f"[EMCIO]\nTOOL_TABLE = {src / 'tool.tbl'}\n"
    )
    return src


def test_kopie_und_original_unveraendert(tmp_path):
    src = _machine(tmp_path)
    before = _snapshot(tmp_path / "configs")
    assert mu.main([str(src / "fraese.ini"), "testfraese", "--ziel", str(tmp_path / "ziel"),
                    "--keine-befehle"]) == 0
    assert _snapshot(tmp_path / "configs") == before  # Original (und Nachbarordner) unverändert

    dst = tmp_path / "ziel" / "cyclo_testfraese"
    assert (dst / "cyclo_testfraese.ini").exists()
    assert not (dst / "fraese.ini").exists()  # nur eine INI in der Kopie
    v = _ini(dst / "cyclo_testfraese.ini")
    assert v[("DISPLAY", "DISPLAY")] == ["lcnc-cyclo"]
    assert ("DISPLAY", "PYVCP") not in v
    assert ("HAL", "POSTGUI_HALFILE") not in v  # bindet über source ein PyVCP-Panel ein
    assert v[("HAL", "HALFILE")] == ["LIB:basic_sim.tcl -no_use_hal_manualtoolchange", "maschine.hal"]
    # schreibende Dateien liegen in der Kopie, nie im Original
    assert v[("RS274NGC", "PARAMETER_FILE")] == ["nullpunkte.var"]
    assert (dst / "nullpunkte.var").exists()
    assert v[("EMCIO", "TOOL_TABLE")] == ["tool.tbl"]
    # Zyklen vorne, Pfade nach außen absolut
    sp = v[("RS274NGC", "SUBROUTINE_PATH")][0].split(":")
    assert sp[0] == mu.NGC_DIR and sp[1] == "macros"
    assert sp[2] == str(tmp_path / "configs" / "gemeinsam")
    assert v[("FILTER", "h")] == ["dialog2ngc"]
    assert ("CYCLO", "WORK_DIR") in v


def test_ziel_existiert_bricht_ab(tmp_path):
    src = _machine(tmp_path)
    (tmp_path / "ziel" / "cyclo_fraese").mkdir(parents=True)
    assert mu.main([str(src / "fraese.ini"), "--ziel", str(tmp_path / "ziel"), "--keine-befehle"]) == 1
