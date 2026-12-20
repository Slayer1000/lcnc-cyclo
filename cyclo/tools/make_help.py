#!/usr/bin/env python3
"""Hilfe neu erzeugen: Bildschirmfotos der Oberfläche und Zyklenreferenz.

    python3 tools/make_help.py            # alles
    python3 tools/make_help.py --zyklen   # nur Zyklenreferenz (ohne Qt-Fenster)
    python3 tools/make_help.py --lang en  # englische Hilfe (doc/help/en)

Die Oberfläche läuft dafür offscreen mit der Simulation ohne LinuxCNC und dem
Maschinenmodell der Mikron VCE 1000. Ergebnis in ``doc/hilfe`` bzw. ``doc/help/<sprache>``
(Markdown, liest GitHub und die Hilfe in der Oberfläche). Die übrigen Seiten sind von Hand
geschrieben; die englischen haben dieselben Dateinamen und festen Anker wie die deutschen.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
HELP = os.path.join(ROOT, "doc", "hilfe")
IMG = os.path.join(HELP, "bilder")
EX = os.path.join(ROOT, "examples")
LANG = "de"


def set_lang(lang: str):
    """Sprache der Oberfläche und Zielordner festlegen – vor dem Laden der Oberflächenmodule."""
    global HELP, IMG, LANG
    from cyclo import i18n

    LANG = i18n.set_language(lang)
    if LANG != lang:
        sys.exit(f"Sprache {lang!r} nicht vorhanden (cyclo/locale/{lang}.po)")
    if LANG != "de":
        HELP = os.path.join(ROOT, "doc", "help", LANG)
        IMG = os.path.join(HELP, "bilder")


def L(de: str, en: str) -> str:
    """Beispieldaten in den Bildschirmfotos passend zur Sprache."""
    return en if LANG == "en" else de


# --------------------------------------------------------------------- Bildschirmfotos
def mde_screenshots(w, shot, spin):
    """MDE / Projekte mit Beispieldaten (Laufzeiten, Projekte, Stromversorgung)."""
    import calendar

    from cyclo.mde import service
    from cyclo.mde.store import Store

    d = tempfile.mkdtemp(prefix="cyclomde")
    db = os.path.join(d, "mde.sqlite")
    st = Store(db)
    st.set_tariff(0, 0.28, 0.0)
    t0 = calendar.timegm((2026, 12, 18, 6, 30, 0)) - 3600
    pa = st.save_project(number="P-2026-014", title=L("Halteplatte Greifer", "Gripper mounting plate"),
                         customer=L("Muster Maschinenbau GmbH", "Example Engineering Ltd."), customer_no="K-1042",
                         supplier=L("Stahlhandel Beispiel", "Example Steel Supply"), order_no="4500127731",
                         quantity=12, note=L("Eilauftrag", "Rush order"))
    pb = st.save_project(number="P-2026-015", title=L("Lagerdeckel", "Bearing cover"),
                         customer=L("Beispiel Antriebe AG", "Sample Drives Inc."), customer_no="K-0877",
                         order_no="PO-88213")
    kwh = 1203.4
    plan = [("idle", None, "", 22, 0.55), ("program", "HALTEPLATTE_OP1.h", "done", 48, 3.1),
            ("idle", None, "", 9, 0.6), ("program", "HALTEPLATTE_OP2.h", "done", 37, 2.7),
            ("manual", None, "", 6, 1.4), ("program", "LAGERDECKEL.h", "aborted", 11, 2.2),
            ("idle", None, "", 14, 0.55), ("program", "LAGERDECKEL.h", "done", 42, 2.5),
            ("program", "PLANFRAESEN.h", "done", 18, 4.0)]
    t, uu = t0, []
    for kind, prog, res, minutes, kw in plan:
        e = kwh + kw * minutes / 60
        uu.append(st.save_run({"kind": kind, "start": t, "end": t + minutes * 60, "kwh_start": kwh, "kwh_end": e,
                               "program": prog, "program_path": f"/home/cnc/nc/{prog}" if prog else None,
                               "result": res, "tools": [3, 7, 12] if prog else None,
                               "p_max_w": kw * 1800 if prog else 0}))
        t, kwh = t + minutes * 60, e
    st.book([uu[1], uu[3]], pa, work_step=L("Schruppen + Schlichten", "Roughing + finishing"))
    st.book([uu[7]], pb, work_step=L("Komplett", "Complete"))
    st.book([uu[8]], pa, share=0.5, work_step=L("Rohteile planen", "Facing blanks"))
    st.close()
    # Messwerte wie an der Mikron (Spindel 5000 1/min, Leerlauf)
    live = {1: 229.3, 3: 229.4, 5: 229.7, 7: 396.9, 9: 397.9, 11: 397.6, 13: 1.50, 15: 1.98, 17: 2.72,
            19: 343.2, 21: 454.3, 23: 624.9, 25: 182.4, 27: 203.3, 29: 465.6, 31: -105.2, 33: -104.3, 35: -168.6,
            37: 1.82, 39: 50.02, 47: 1416.5, 49: 851.2, 51: -378.1, 53: 0.601, 501: 812.0, 509: 4120.0, 511: 540.0,
            801: kwh * 1000, 805: 10550.0}
    for off in (1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27, 29, 31, 33, 35, 37, 39, 47, 49, 51, 53):
        v = live[off]
        live[off + 54] = v * (1.04 if off < 13 or off == 39 else 6.5 if off < 53 else 1.0)
        live[off + 108] = v * (0.97 if off < 13 or off == 39 else 0.2 if off < 53 else 0.3)
    live.update({39 + 54: 50.08, 39 + 108: 49.93, 53 + 54: 0.82, 53 + 108: 0.18})
    ws = w.mde_ws
    ws.db_path, ws._store, ws.live_file = db, None, service.live_path(db)
    ws.days.setValue(3650)
    w.ctrl.set_mode("tables")
    spin(0.2)
    w._select_app("tables", "mde")
    ws.only_unbooked.setChecked(False)
    ws.only_programs.setChecked(False)
    ws.refresh()
    ws.tabs.setCurrentIndex(0)
    spin(0.3)
    shot("mde_laufzeiten")
    ws.tabs.setCurrentIndex(1)
    shot("mde_projekte")
    service.write_live(ws.live_file, live, t=time.time())
    ws.tabs.setCurrentIndex(ws.power_tab)
    ws.fill_power()
    shot("mde_stromversorgung")
    ws.tabs.setCurrentIndex(0)
    shutil.rmtree(d, ignore_errors=True)


def sicherung_screenshots(w, shot, spin):
    """Datensicherung: Frage beim Ausschalten, Fortschrittsfenster, Einstellungen."""
    from cyclo.backup import ProgressWindow
    from cyclo.gui.mainwindow import SettingsDialog
    from cyclo.gui.system import question_box

    box, _, _ = question_box(w, "/Datenpool/LinuxCNC/Sicherung", {"t": time.time() - 2 * 86400 - 600})
    box.show()
    shot("sicherung_frage", box)
    box.close()
    pw = ProgressWindow()
    pw.finish({"server": "steffen@192.168.21.105:/Datenpool/LinuxCNC/Sicherung/Mikron_cyclo_2026-12-20_113609.zip",
               "dateien": 183, "groesse": 610_000})
    pw.ok.setText(L("Weiter (3 s)", "Continue (3 s)"))
    pw.w.show()
    shot("sicherung_fertig", pw.w)
    pw.w.close()
    d = SettingsDialog(w, False, 11)
    d.resize(900, 560)
    for i in range(d.tabs.count()):
        if d.tabs.tabText(i).replace("&", "") in ("Sicherung", "Backup"):
            d.tabs.setCurrentIndex(i)
    d.show()
    shot("einstellungen_sicherung", d)
    d.close()


def screenshots(only_mde=False, only_backup=False):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ["CYCLO_MACHINE"] = "mikron"
    home = tempfile.mkdtemp(prefix="cyclohelp")
    os.environ["HOME"] = home
    os.environ["CYCLO_PAGES"] = os.path.join(ROOT, "..", "maschinen", "Mikron", "seiten", "maschine.py")
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QTextCursor
    from PyQt5.QtWidgets import QApplication

    from cyclo import NGC_DIR
    from cyclo.backend.mock import MockBackend
    from cyclo.gui import theme
    from cyclo.gui.mainwindow import Controller, MainWindow

    app = QApplication.instance() or QApplication(["cyclo"])
    tbl = os.path.join(home, "tool.tbl")
    shutil.copy(os.path.join(ROOT, "..", "configs", "sim", "cyclo", "cyclo_MikronSIM", "tool.tbl.vorlage"), tbl)
    be = MockBackend(axes="XYZB", tool_table=tbl, subroutine_path=[NGC_DIR])
    c = Controller(be)
    theme.apply(app, c.palette)
    w = MainWindow(c)
    w.resize(1600, 960)
    w.show()
    os.makedirs(IMG, exist_ok=True)

    def spin(t=0.3):
        end = time.monotonic() + t
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.01)

    def shot(name, widget=None):
        spin(0.4)
        (widget or w).grab().save(os.path.join(IMG, name + ".png"))
        print("  bilder/" + name + ".png")

    def cursor_to(edit, needle):
        lines = edit.toPlainText().split("\n")
        n = next(i for i, ln in enumerate(lines) if needle in ln)
        edit.setTextCursor(QTextCursor(edit.document().findBlockByNumber(n)))
        edit.centerCursor()

    if only_backup:
        sicherung_screenshots(w, shot, spin)
        w.close()
        shutil.rmtree(home, ignore_errors=True)
        return
    if only_mde:
        mde_screenshots(w, shot, spin)
        w.close()
        shutil.rmtree(home, ignore_errors=True)
        return
    shot("start")
    # Programmieren: Dialog, Formular mit Hilfsbild, Simulation
    c.open_in_editor(os.path.join(EX, "ZYKLEN_TASCHEN.h") if os.path.exists(os.path.join(EX, "ZYKLEN_TASCHEN.h"))
                     else os.path.join(EX, "BOHREN_200.h"))
    spin(0.5)
    e = w.prog_ws.edit
    cursor_to(e, "CYCL DEF")
    spin(0.3)
    f = w.form_ws
    keys = list(f.items)
    if len(keys) > 2:
        f.tree.setCurrentItem(f.items[keys[2]])
    shot("programmieren")
    # Werkzeugauswahl neben dem Programm (Cursor auf TOOL CALL) mit Schnittdaten für WMAT
    from cyclo.tooldb import new_tool as _nt

    c.tooldb.add(_nt(9952, NAME="TORUS_D12_R1", TYPE="torus", R=6.0, R2=1.0, L=88.0, CUT=4, TMAT="HM",
                     PRESETS=[{"NAME": "Alu", "WMAT": "N", "VC": 350.0, "FZ": 0.06},
                              {"NAME": "Stahl", "WMAT": "P", "VC": 120.0, "FZ": 0.04},
                              {"NAME": "Edelstahl", "WMAT": "M", "VC": 80.0, "FZ": 0.03}]))
    c.tooldb.assign(12, 9952)
    c.apply_tooldb(save=False)
    lines = e.toPlainText().split("\n")
    k = next(i for i, ln in enumerate(lines) if "BLK FORM 0.2" in ln)
    lines.insert(k + 1, f'{k + 1} WMAT "AlMg3"')
    e.setPlainText("\n".join(lines))
    w.prog_ws.renumber(keep_line=k + 1) if hasattr(w.prog_ws, "renumber") else None
    cursor_to(e, "TOOL CALL")
    w.form_ws.picker.show_for(9952)
    spin(0.3)
    shot("werkzeugauswahl")
    # Dialog-Eingabe: neuer L-Satz
    cursor_to(e, "L ")
    e.setFocus()
    w.prog_ws.do_action("L")
    spin(0.2)
    w.prog_ws.dialog_action("ENT")
    shot("dialog_l")
    w.prog_ws._cancel_dialog()
    # Tastatur
    w.prog_app.set_visible(w.kbd_ws, True)
    shot("tastatur")
    w.prog_app.set_visible(w.kbd_ws, False)
    # G-Code-Ansicht
    w.prog_ws.btn_g.click()
    shot("gcode_ansicht")
    w.prog_ws.btn_kt.click()
    # NC-Funktion einfügen
    from cyclo.gui.ncinsert import NcInsertDialog

    dlg = NcInsertDialog(w, "cycles")
    dlg.show()
    spin(0.3)
    dlg.search.setText("tasche") if hasattr(dlg, "search") else None
    shot("nc_einfuegen", dlg)
    dlg.close()
    # Simulation Werkstück und Maschine
    c.open_in_editor(os.path.join(EX, "KONTURTASCHEN.h"))
    spin(0.5)
    w.prog_sim.set_mode("work")
    spin(2.5)
    w.prog_app.set_visible(w.form_ws, False)
    shot("simulation_werkstueck")
    w.prog_sim.set_mode("machine")
    spin(1.0)
    shot("simulation_maschine")
    w.prog_sim.set_mode("lines")
    w.prog_sim.btn_env.setChecked(True)
    spin(0.5)
    shot("simulation_verfahrweg", w.prog_sim)
    w.prog_sim.btn_env.setChecked(False)
    # Programm-Test: bis zur Hälfte abspielen
    w.prog_app.set_visible(w.form_ws, False)
    w.prog_sim.set_mode("work")
    w._program_test()
    tl = w.prog_sim.timeline
    w.prog_sim._advance_to(tl.index_at(tl.total * 0.45), tl.total * 0.45, ignore_stops=True)
    spin(1.0)
    shot("programmtest")
    w.prog_sim.player_end_test()
    w.prog_app.set_visible(w.form_ws, True)
    w.prog_app.set_visible(w.form_ws, True)
    w.prog_sim.set_mode("lines")
    # Tabellen
    c.set_mode("tables")
    from cyclo.tooldb import new_tool
    c.tooldb.add(new_tool(9952, NAME="TORUS_D52", TYPE="torus", L=120.0, R=26.0, R2=6.0, CUT=4))
    c.tooldb.assign(7, 9952)
    c.apply_tooldb(save=False)
    w._select_app("tables", "tooltable")
    w.tool_ws.fill(select=9952)
    spin(0.3)
    shot("werkzeugtabelle")
    w._select_app("tables", "cutdata")
    w.cut_ws.tabs.setCurrentWidget(w.cut_ws.mat)
    spin(0.3)
    shot("schnittdaten")
    w._select_app("tables", "pockets")
    w.pocket_ws.fill()
    spin(0.3)
    shot("platztabelle")
    be.machine_on()
    be.home(-1)
    be.state.machine[:3] = [470.0, 241.0, -420.0]
    c.write_preset(0, {"X": 460.0, "Y": 231.0, "Z": -579.0})
    c.presets.set_doc(0, L("Schraubstock Mitte", "Vise centre"))
    c.write_preset(1, {"X": 120.0, "Y": 40.0, "Z": -560.0})
    c.presets.set_doc(1, L("Spannplatte links", "Fixture plate left"))
    w._goto_presets()
    shot("bezugspunkte")
    # Manuell: Bezugspunkt setzen, MDI
    w._goto_datum_set()
    w.datum_ws.rows["Z"][1].setText("0")
    shot("bezugspunkt_setzen")
    # Antasten: Bohrung im Simulations-Werkstück (Quader mit Bohrung Ø20 bei Maschine X70 Y50)
    c.tooldb.add(new_tool(99, NAME="TASTER", TYPE="probe", L=100.0, R=2.0))
    c.tooldb.assign(99, 99)
    c.apply_tooldb(save=False)
    be.state.tool = 99
    be.state.machine[:3] = [72.0, 48.0, -30.0]
    c.set_mode("manual")
    w._select_app("manual", "probe")
    w.probe_ws.list.setCurrentRow(2)
    [b for b in w.probe_ws.rows["kind"][2].buttons() if b.property("val") is True][0].click()
    spin(0.2)
    w.probe_ws.start()
    t0 = time.time()
    while c.probe_busy() and time.time() - t0 < 60:
        spin(0.05)
    spin(0.3)
    shot("antasten")
    w._select_app("manual", "calib")
    w.calib_ws.steps.setCurrentRow(0)
    spin(0.3)
    shot("kalibrieren")
    c.set_mode("manual")
    w._select_app("manual", "mdi")
    w._mdi_kind("ngc")
    for t in ("G54", "G0 G53 Z0", "G28.1"):
        w.gmdi_ws.hist.addItem(t)
    w.gmdi_ws.entry.setText("G10 L20 P0 Z0")
    shot("mdi_gcode")
    w._mdi_kind("h")
    shot("mdi_dialog")
    # Programmlauf
    be.set_rapid_override(1.0)
    c.select_run_doc(os.path.join(EX, "BOHREN_200.h"))
    c.nc_start()
    spin(2.0)
    shot("programmlauf")
    c.nc_stop()
    c.nc_stop()
    # Eigene Seite unter Status (Seite der Mikron VCE 1000, einige Anzeigen zum Zeigen eingeschaltet)
    from cyclo.gui.workspaces import StatusWS

    c.set_mode("manual")
    spin(0.5)
    st_ws = next(x for x in w.findChildren(StatusWS) if x.isVisible())
    st_ws.tabs.setCurrentIndex(st_ws.tabs.count() - 1)
    st_ws.maximizeRequested.emit()
    for pin, v in (("druckluft-6bar", 1), ("druckluft-4bar", 1), ("zentralschmierung", 1), ("kuehlung-durchfluss", 1),
                   ("alarm-4-achse", 1), ("kins-0", 1), ("joint0", 460.0), ("joint1", 231.0), ("joint2", -120.5),
                   ("pivot-len", 103.757), ("taster-fehler", 1), ("taster-batterie", 1)):
        c.pages.store.set("maschine." + pin, v)
    shot("seite_maschine")
    st_ws.maximizeRequested.emit()
    # Ausschalten / Neustart
    from cyclo.gui.system import SystemDialog

    dlg = SystemDialog(w, real=True)
    dlg.show()
    shot("ausschalten", dlg)
    dlg.close()
    sicherung_screenshots(w, shot, spin)
    # HAL-Plan (Beispieldaten), Signal verfolgt
    from cyclo.gui.halplan import HalPlanWindow

    hp = HalPlanWindow(None, None, demo=True)
    hp.resize(1500, 900)
    hp.show()
    spin(0.3)
    hp.model.signals[":maschine-an"].value = "TRUE"
    for s in ("J0:enable", "J1:enable", "J2:enable", "J3:enable"):
        hp.model.signals[s].value = "TRUE"
    hp.select_signal(":maschine-an")
    hp.trace(True)
    hp.fit()
    shot("halplan", hp)
    hp.select_block("J0_pid")
    hp.view.resetTransform()
    hp.view.centerOn(hp.items["J0_pid"])
    shot("halplan_block", hp)
    # Bearbeiten: neuer Block, vorgemerkt
    from PyQt5.QtCore import QPointF

    hp.select_signal(":maschine-an")
    hp.edit_btn.setChecked(True)
    hp.editor.add_block("and2", "freigabe-1")
    hp.editor.add_block("timedelay", "verzoegerung-1")
    hp.editor.connect("halui.machine.is-on", "freigabe-1.in0")
    hp.editor.connect("freigabe-1.out", "verzoegerung-1.in", "freigabe")
    hp.editor.set_value("verzoegerung-1.on-delay", "0.5")
    hp.manual_pos.update({"freigabe-1": QPointF(-330, 200), "verzoegerung-1": QPointF(-60, 290)})
    hp.rebuild()
    hp.select_block("verzoegerung-1")
    hp.view.resetTransform()
    hp.view.centerOn(QPointF(80, 330))
    shot("halplan_bearbeiten", hp)
    hp.close()
    mde_screenshots(w, shot, spin)
    w.close()
    shutil.rmtree(home, ignore_errors=True)


# --------------------------------------------------------------------- Zyklen
def cycles():
    from cyclo.gui.helpimages import help_svg
    from cyclo.dialog.cycles import IMPLEMENTED, REGISTRY

    if LANG == "en":
        from zyklen_texte_en import CHAPTER_ORDER, CHAPTER_NAMES, HEAD, KINDS, TEXTS
    else:
        from zyklen_texte import CHAPTER_ORDER, TEXTS
        CHAPTER_NAMES = {}
        HEAD = None
        KINDS = None

    os.makedirs(os.path.join(IMG, "zyklen"), exist_ok=True)
    out = HEAD or ["# Zyklen", "",
           "Alle Zyklen, die LCNC-Cyclo in LinuxCNC-G-Code übersetzt. Die Beschreibungen und Bilder sind "
           "eigene Texte und Zeichnungen; Parameternamen, Fragen und Eingabebereiche sind ebenfalls eigene Formulierungen. "
           "Im Formular (Programmieren) zeigt jedes Feld dasselbe Bild mit dem gerade bearbeiteten Maß orange "
           "hervorgehoben.", "",
           "Umsetzung: **G-Code-Unterprogramm** = LinuxCNC rechnet zur Laufzeit; **berechnet** = Bahn wird beim "
           "Übersetzen erzeugt und relativ zur Aufrufposition eingebettet; **wirkt sofort** = Koordinaten"
           "umrechnung oder Daten für spätere Zyklen (DEF-aktiv).", ""]
    out = list(out)
    kinds = KINDS or {"ngc": "G-Code-Unterprogramm", "python": "berechnet", "def": "wirkt sofort"}
    W = (lambda de, en: en) if LANG == "en" else (lambda de, en: de)
    by_chapter: dict[str, list[int]] = {}
    for n in sorted(IMPLEMENTED):
        by_chapter.setdefault(TEXTS.get(n, {}).get("kapitel", REGISTRY[n].chapter), []).append(n)
    order = [c for c in CHAPTER_ORDER if c in by_chapter] + [c for c in by_chapter if c not in CHAPTER_ORDER]
    out.append(W("## Übersicht", "## Overview"))
    out.append("")
    for ch in order:
        links = ", ".join(f"[{n} {REGISTRY[n].name}](#zyklus-{n})" for n in by_chapter[ch])
        out.append(f"- **{CHAPTER_NAMES.get(ch, ch)}:** {links}")
    out.append("")
    for ch in order:
        out += [f"## {CHAPTER_NAMES.get(ch, ch)}", ""]
        for n in by_chapter[ch]:
            cyc = REGISTRY[n]
            t = TEXTS.get(n, {})
            out += [f'<a id="zyklus-{n}"></a>', "", f"### {n} {cyc.name}", ""]
            out.append(t.get("text", "").strip() or W("*(Beschreibung folgt)*", "*(description to follow)*"))
            out.append("")
            svg = help_svg(n)
            if svg:
                path = os.path.join(IMG, "zyklen", f"{n}.svg")
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(svg)
                out += [f"![{W('Zyklus', 'Cycle')} {n}](bilder/zyklen/{n}.svg)", ""]
            out.append(f"*{W('Umsetzung', 'Implementation')}:* {kinds.get(IMPLEMENTED[n], IMPLEMENTED[n])}"
                       + (f" – {t['hinweis']}" if t.get("hinweis") else ""))
            out.append("")
            if cyc.params:
                out += [W("| Parameter | Bedeutung | Eingabe |", "| Parameter | Meaning | Input |"), "|---|---|---|"]
                for p in cyc.params:
                    q = f"QS{p.q}" if p.mode == "text" else f"Q{p.q}"
                    rng = (p.range or "").replace("|", "/")
                    if p.options:
                        rng = (rng + " – " if rng else "") + ", ".join(f"{v}: {lab}" for v, lab in p.options)
                    out.append(f"| {q} | {p.label} | {rng} |")
                out.append("")
            if t.get("beispiel"):
                out += [W("Beispiel:", "Example:"), "", "```", t["beispiel"].strip("\n"), "```", ""]
    with open(os.path.join(HELP, "07_zyklen.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out))
    print(f"  {os.path.relpath(HELP, ROOT)}/07_zyklen.md ({len(IMPLEMENTED)} Zyklen)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--zyklen", action="store_true", help="nur Zyklenreferenz")
    ap.add_argument("--bilder", action="store_true", help="nur Bildschirmfotos")
    ap.add_argument("--mde", action="store_true", help="nur Bildschirmfotos MDE / Projekte")
    ap.add_argument("--sicherung", action="store_true", help="nur Bildschirmfotos Datensicherung")
    ap.add_argument("--lang", default="de", help="Sprache: de (doc/hilfe) oder en (doc/help/en)")
    a = ap.parse_args()
    sys.path.insert(0, HERE)
    set_lang(a.lang)
    if a.mde:
        screenshots(only_mde=True)
        sys.exit(0)
    if a.sicherung:
        screenshots(only_backup=True)
        sys.exit(0)
    if not a.bilder:
        cycles()
    if not a.zyklen:
        screenshots()
