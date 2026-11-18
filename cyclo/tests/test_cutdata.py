"""Schnittdaten: Werkstoffe, Presets (Fusion), Tabelle (Klartext-Format), Vorschlag S/F bei TOOL CALL."""

import json
import math
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

from cyclo import cutdata as C  # noqa: E402
from cyclo.tooldb import ToolDB, new_tool  # noqa: E402


def preset(name, vc, fz=None, n=None, vf=None, plunge=None, cat="all"):
    p = {"name": name, "material": {"category": cat}, "v_c": vc, "tool-coolant": "flood"}
    if fz is not None:
        p["f_z"] = fz
    if n is not None:
        p["n"] = n
    if vf is not None:
        p["v_f"] = vf
    if plunge is not None:
        p["v_f_plunge"] = plunge
    return p


FUSION = {"version": 37, "data": [
    {"type": "flat end mill", "BMC": "carbide", "description": "VHM Schaftfräser D12 Z3", "guid": "g-1",
     "geometry": {"DC": 12, "NOF": 3, "LCF": 36, "LB": 45, "OAL": 80, "assemblyGaugeLength": 146.5},
     "holder": {"description": "SK40 Spannzange"}, "post-process": {"number": 5},
     "start-values": {"presets": [preset("Vorgabe", 80, 0.04), preset("Stahl", 90, 0.05), preset("Alu", 300, 0.06),
                                  preset("Edelstahl", 60, 0.03)]}, "unit": "millimeters"},
    {"type": "drill", "BMC": "carbide", "description": "VHM Bohrer D8,5", "guid": "g-2",
     "geometry": {"DC": 8.5, "NOF": 2, "SIG": 140, "LCF": 40}, "post-process": {"number": 5},
     "start-values": {"presets": [preset("Vorgabe", 70, n=2621.4, plunge=393.2)]}, "unit": "millimeters"},
    {"type": "bull nose end mill", "BMC": "hss", "description": "Torus", "guid": "g-3",
     "geometry": {"DC": 0.5, "RE": 0.04, "NOF": 2}, "post-process": {"number": 0}, "unit": "inches"},
    {"type": "holder", "description": "nur Halter"},
]}


def lib(tmp_path):
    p = tmp_path / "lib.json"
    p.write_text(json.dumps(FUSION), encoding="utf-8")
    return str(p)


def test_fusion_import(tmp_path):
    db = ToolDB(str(tmp_path / "w.json"), 99)
    done = C.import_fusion(db, lib(tmp_path))
    assert [(t, w) for t, w, _n in done] == [(5, "neu"), (6, "neu"), (1, "neu")]
    m, d, tor = db.tools[5], db.tools[6], db.tools[1]
    assert (m["TYPE"], m["R"], m["CUT"], m["LCUTS"], m["LU"], m["L"], m["TMAT"]) == ("endmill", 6.0, 3, 36.0, 45.0,
                                                                                      146.5, "HM")
    assert [p["NAME"] for p in m["PRESETS"]] == ["Vorgabe", "Stahl", "Alu", "Edelstahl"]
    assert (d["TYPE"], d["T_ANGLE"]) == ("drill", 140.0) and "schon vergeben" in " ".join(done[1][2])
    assert tor["TYPE"] == "torus" and tor["R"] == pytest.approx(6.35) and tor["R2"] == pytest.approx(1.016)
    assert tor["TMAT"] == "HSS"
    # erneuter Import: gleiche GUID -> aktualisieren, Länge/Name bleiben
    m["L"], m["NAME"] = 120.0, "SF_D12"
    FUSION["data"][0]["geometry"]["NOF"] = 4
    try:
        done = C.import_fusion(db, lib(tmp_path))
    finally:
        FUSION["data"][0]["geometry"]["NOF"] = 3
    assert done[0][:2] == (5, "aktualisiert") and m["CUT"] == 4 and m["L"] == 120.0 and m["NAME"] == "SF_D12"
    with pytest.raises(C.CutDataError):
        C.import_fusion(db, {"x": 1})


def test_suggest_by_material(tmp_path):
    db = ToolDB(str(tmp_path / "w.json"), 99)
    C.import_fusion(db, lib(tmp_path))
    cd = C.CutData()
    m, d = db.tools[5], db.tools[6]
    n_alu = 300000 / (math.pi * 12)
    s, f, txt, _n = C.suggest(cd, m, "AlMg3")              # AlMg3 -> N1 -> "Alu"
    assert (s, f) == (round(n_alu), round(n_alu * 0.06 * 3)) and "Alu" in txt
    assert "Stahl" in C.suggest(cd, m, "C45")[2]           # P3 -> Hauptgruppe P -> "Stahl"
    assert "Edelstahl" in C.suggest(cd, m, "1.4301")[2]    # V2A -> M1
    assert "Vorgabe" in C.suggest(cd, m, "TiAl6V4")[2]     # nichts Passendes -> allgemeines Preset
    s, f, txt, _n = C.suggest(cd, d, "C45")                # Bohrer: f/U aus Fusion-n und F
    assert s == round(70000 / (math.pi * 8.5)) and f == pytest.approx(s * 393.2 / 2621.4, abs=1)
    m["NMAX"] = 5000
    s, f, _t, notes = C.suggest(cd, m, "Alu")
    assert s == 5000 and f == round(5000 * 0.06 * 3) and notes
    # allgemeine Tabelle, wenn das Werkzeug keine Presets hat
    t = new_tool(20, NAME="X", TYPE="endmill", R=5.0, CUT=4, TMAT="HM")
    assert C.suggest(cd, t, "AlMg3") is None
    cd.table.append({"WMAT": "N", "TMAT": "HM", "VC1": 250, "F1": 0.05, "VC2": 300, "F2": 0.03})
    cd.table.append({"WMAT": "AlMg3", "TMAT": "HM", "VC1": 400, "F1": 0.08})
    c = C.candidates(cd, t, "AlMg3")
    assert c[0]["values"]["VC"] == 400 and len(c) == 3
    s, f, _t, _n = C.suggest(cd, t, "AlMg3")
    assert s == round(400000 / (math.pi * 10)) and f == round(s * 0.08 * 4)
    tap = new_tool(21, TYPE="tap", R=4.0, PITCH=1.25, PRESETS=[{"NAME": "x", "VC": 10}])
    s, f, _t, _n = C.suggest(cd, tap, None)
    assert f == round(s * 1.25)


def test_materials_and_program():
    cd = C.CutData()
    assert cd.group_of("V2A") == "M1" and cd.group_of("ck45") == "P3" and cd.group_of("Alu") == "N1"
    assert cd.group_of("N2") == "N2" and cd.group_of("Holz") is None
    lines = ['0 BEGIN PGM A MM', '1 WMAT "AlMg3"', '2 TOOL CALL 5 Z', '3 WMAT "C45"', '4 TOOL CALL 1 Z']
    assert C.program_wmat(lines, 2) == "AlMg3" and C.program_wmat(lines) == "C45" and C.program_wmat(lines, 0) is None
    assert C.apply_to_tool_call("4 TOOL CALL 5 Z S1000 F200 DL+0.1", 3000, 500) == "4 TOOL CALL 5 Z DL+0.1 S3000 F500"
    assert C.apply_to_tool_call("4 TOOL CALL 5 Z ;Kommentar", 3000, 500) == "4 TOOL CALL 5 Z S3000 F500 ;Kommentar"


def test_tnc_tables_roundtrip(tmp_path):
    cd = C.CutData(str(tmp_path / "s.json"))
    cd.table = [{"WMAT": "AlMg3", "TMAT": "HM", "VC1": 400.0, "F1": 0.08, "VC2": 500.0, "F2": 0.05}]
    p = tmp_path / "SCHNITT.TAB"
    C.export_tnc_cutdata(cd, str(p))
    txt = p.read_text(encoding="latin-1")
    assert txt.startswith("BEGIN SCHNITT.TAB MM") and "[END]" in txt and "AlMg3" in txt
    cd2 = C.CutData()
    assert C.import_tnc_cutdata(cd2, str(p)) == 1
    assert cd2.table[0]["VC2"] == 500.0 and cd2.table[0]["F1"] == 0.08
    w = tmp_path / "WMAT.TAB"
    w.write_text("BEGIN WMAT.TAB MM\nNR   NAME          DOC\n0    Hartholz      Buche\n1    AlMg3\n[END]\n",
                 encoding="latin-1")
    assert C.import_tnc_wmat(cd2, str(w)) == 1 and cd2.material("Hartholz")["DOC"] == "Buche"
    with pytest.raises(C.CutDataError):
        (tmp_path / "x.tab").write_text("hallo")
        C.read_tnc_table(str(tmp_path / "x.tab"))
    cd.save()
    assert C.CutData.open(cd.path).table[0]["VC1"] == 400.0


def test_gui_tool_call_with_cutdata(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    from PyQt5.QtGui import QTextCursor
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow

    c = Controller(MockBackend("XYZ"))
    w = MainWindow(c)
    w.tool_ws.quiet = True
    w.tool_ws.import_paths([lib(tmp_path)])
    assert 5 in c.tooldb.tools and w.tool_ws.presets is not None
    w.tool_ws.show_tool(5)
    assert w.tool_ws.presets.rowCount() == 4
    w.tool_ws.presets.item(2, 3).setText("320")          # vc Alu ändern
    assert c.tooldb.tools[5]["PRESETS"][2]["VC"] == 320.0
    pws, form = w.prog_ws, w.form_ws
    pws.edit.setPlainText('0 BEGIN PGM T MM\n1 WMAT "AlMg3"\n2 TOOL CALL 1 Z S100 F50\n3 END PGM T MM')
    pws.edit.setTextCursor(QTextCursor(pws.edit.document().findBlockByNumber(2)))
    pk = form.picker
    assert "AlMg3" in pk.wmat_lbl.text() and "N1" in pk.wmat_lbl.text()
    pk.show_for(5)
    r = pk.selected_cut()
    assert r and "Alu" in r[2]
    pk.take()
    line = pws.edit.document().findBlockByNumber(2).text()
    n = round(320000 / (math.pi * 12))
    assert line == f"2 TOOL CALL 5 Z S{n} F{round(n * 0.06 * 3)}"
    # Schnittdaten-Tabelle bearbeiten und speichern
    ws = w.cut_ws
    ws.tabs.setCurrentWidget(ws.tab)
    ws.add_row()
    ws.tab.item(0, 0).setText("N1")
    ws.tab.item(0, 3).setText("250")
    assert c.cutdata.table[0]["WMAT"] == "N1" and c.cutdata.table[0]["VC1"] == 250.0
    ws.tabs.setCurrentWidget(ws.mat)
    ws.mat.item(0, 1).setText("X9")                       # ungültige Gruppe -> zurückgesetzt
    assert c.cutdata.materials[0]["GROUP"] == "P1"
    assert ws.save() and os.path.exists(c.cutdata.path)
    app.processEvents()


def test_machine_spindle_max(monkeypatch):
    from cyclo import cutdata

    tool = {"R": 1.0, "CUT": 2, "TYP": "MILL"}  # D2: 200 m/min -> 31831 1/min
    monkeypatch.setattr(cutdata, "MACHINE_NMAX", 12000.0)
    r = cutdata.calc(tool, vc=200, fz=0.02)
    assert r["S"] == 12000 and r["F"] == round(12000 * 0.02 * 2)
    assert any("Maschinenhöchstdrehzahl" in n for n in r["notes"])
    r = cutdata.calc({**tool, "NMAX": 8000}, vc=200, fz=0.02)  # Werkzeug enger als Maschine
    assert r["S"] == 8000 and any("NMAX" in n for n in r["notes"])
    r = cutdata.calc({**tool, "NMAX": 20000}, vc=200, fz=0.02)  # Maschine enger als Werkzeug
    assert r["S"] == 12000
    monkeypatch.setattr(cutdata, "MACHINE_NMAX", None)
    assert cutdata.calc(tool, vc=200, fz=0.02)["S"] == 31831
