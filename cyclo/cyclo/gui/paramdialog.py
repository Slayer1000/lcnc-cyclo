"""Maschinenparameter bearbeiten (Einstellungen → Maschinenparameter) und Diagnose-Werkzeuge starten."""

from __future__ import annotations

from ..i18n import _t

import os
import shutil
import subprocess

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton,
                             QSplitter, QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                             QWidget)

from .. import machineparams as mp


LEVEL_TITLE = {mp.USER: _t("Anwenderparameter"), mp.MACHINE: _t("Maschinenparameter")}


class ParamDialog(QDialog):
    def __init__(self, parent, ctrl):
        super().__init__(parent)
        self.ctrl = ctrl
        self.setWindowTitle(_t("Maschinenparameter"))
        self.resize(1200, 760)
        self.ini_path = ctrl.ini_path
        self.ini = mp.IniText(self.ini_path) if self.ini_path and os.path.isfile(self.ini_path) else None
        self.params = mp.build_params(self.ini) if self.ini else []
        self.codes = {mp.USER: str(ctrl.ini_value("CYCLO_PARAMS", "USER_CODE", "123")),
                      mp.MACHINE: str(ctrl.ini_value("CYCLO_PARAMS", "MACHINE_CODE", "1234"))}
        self.unlocked: set[str] = set()

        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel(_t("Schlüsselzahl:")))
        self.code = QLineEdit()
        self.code.setEchoMode(QLineEdit.Password)
        self.code.setMaximumWidth(160)
        self.code.returnPressed.connect(self._unlock)
        top.addWidget(self.code)
        b = QPushButton(_t("Freigeben"))
        b.clicked.connect(self._unlock)
        top.addWidget(b)
        self.lock_label = QLabel()
        top.addWidget(self.lock_label, 1)
        lay.addLayout(top)

        split = QSplitter()
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumWidth(260)
        groups: dict[tuple, QTreeWidgetItem] = {}
        levels: dict[str, QTreeWidgetItem] = {}
        for p in self.params:
            if p.level not in levels:
                levels[p.level] = QTreeWidgetItem(self.tree, [LEVEL_TITLE[p.level]])
                levels[p.level].setExpanded(True)
            k = (p.level, p.group)
            if k not in groups:
                groups[k] = QTreeWidgetItem(levels[p.level], [p.group])
                groups[k].setData(0, Qt.UserRole, k)
        self.tree.currentItemChanged.connect(lambda cur, _: self._show_group(cur))
        split.addWidget(self.tree)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([_t("Parameter"), _t("Wert"), _t("Einheit"), "INI"])
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        h.setMinimumSectionSize(90)
        self.table.verticalHeader().setVisible(False)
        self.table.itemChanged.connect(self._edited)
        self.table.currentCellChanged.connect(lambda r, *_: self._show_help(r))
        rl.addWidget(self.table, 1)
        self.help = QLabel()
        self.help.setWordWrap(True)
        self.help.setMinimumHeight(48)
        rl.addWidget(self.help)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        lay.addWidget(split, 1)

        bottom = QHBoxLayout()
        self.info = QLabel(_t('Datei: {0}').format(self.ini_path) if self.ini else
                           _t("Keine INI-Datei (Simulation ohne LinuxCNC) – Parameter nur mit LinuxCNC änderbar."))
        self.info.setStyleSheet("color: gray")
        bottom.addWidget(self.info, 1)
        self.save_btn = QPushButton(_t("Speichern"))
        self.save_btn.setMinimumHeight(40)
        self.save_btn.clicked.connect(self._save)
        close = QPushButton(_t("Schließen"))
        close.setMinimumHeight(40)
        close.clicked.connect(self.reject)
        bottom.addWidget(self.save_btn)
        bottom.addWidget(close)
        lay.addLayout(bottom)
        self._rows: list[mp.Param] = []
        self._update_lock()
        first = self.tree.topLevelItem(0)
        if first is not None and first.childCount():
            self.tree.setCurrentItem(first.child(0))

    # -- Freigabe
    def _unlock(self):
        c = self.code.text().strip()
        hit = [lv for lv, code in self.codes.items() if c == code]
        if not hit:
            QMessageBox.warning(self, _t("Maschinenparameter"), _t("Schlüsselzahl falsch."))
            return
        self.unlocked.add(mp.USER)
        if mp.MACHINE in hit:
            self.unlocked.add(mp.MACHINE)
        self.code.clear()
        self._update_lock()
        self._show_group(self.tree.currentItem())

    def _update_lock(self):
        if not self.unlocked:
            self.lock_label.setText(_t("Nur Anzeige – zum Ändern Schlüsselzahl eingeben."))
        else:
            self.lock_label.setText(_t("Freigegeben: ") + ", ".join(LEVEL_TITLE[lv] for lv in sorted(self.unlocked)))
        self.save_btn.setEnabled(bool(self.ini) and bool(self.unlocked))

    # -- Tabelle
    def _show_group(self, item):
        key = item.data(0, Qt.UserRole) if item is not None else None
        self._rows = [p for p in self.params if (p.level, p.group) == key] if key else []
        self.table.blockSignals(True)
        self.table.setRowCount(len(self._rows))
        for r, p in enumerate(self._rows):
            name = QTableWidgetItem(p.label)
            name.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            val = QTableWidgetItem(p.shown())
            editable = p.level in self.unlocked and self.ini is not None
            val.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | (Qt.ItemIsEditable if editable else Qt.NoItemFlags))
            val.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            f = QFont("DejaVu Sans Mono")
            f.setBold(p.new is not None)
            val.setFont(f)
            if p.value is None and p.new is None:
                val.setForeground(QColor("gray"))
                val.setToolTip(_t("nicht gesetzt (LinuxCNC-Vorgabe)"))
            unit = QTableWidgetItem(p.unit)
            unit.setFlags(Qt.ItemIsEnabled)
            ref = QTableWidgetItem(p.ini_ref)
            ref.setFlags(Qt.ItemIsEnabled)
            ref.setForeground(QColor("gray"))
            for c, it in enumerate((name, val, unit, ref)):
                self.table.setItem(r, c, it)
        self.table.blockSignals(False)
        self._show_help(0)

    def _show_help(self, r):
        if 0 <= r < len(self._rows):
            p = self._rows[r]
            self.help.setText(_t("<b>{0}</b> – {1}<br><span style='color:gray'>{2}{3}</span>").format(p.label, p.help or '', p.ini_ref, '' if p.factor == 1 else _t(' (in der INI pro Sekunde, hier pro Minute)')))

    def _edited(self, item):
        if item.column() != 1:
            return
        p = self._rows[item.row()]
        text = item.text().strip()
        err = p.check(text) if text else None
        if err:
            QMessageBox.warning(self, _t("Maschinenparameter"), err)
            self.table.blockSignals(True)
            item.setText(p.shown())
            self.table.blockSignals(False)
            return
        p.new = None if text == p.shown_original() else text
        f = item.font()
        f.setBold(p.new is not None)
        item.setFont(f)

    # -- Speichern
    def _save(self):
        changed = [p for p in self.params if p.new is not None]
        if not changed:
            QMessageBox.information(self, _t("Maschinenparameter"), _t("Nichts geändert."))
            return
        lines = "\n".join(f"• {p.group}: {p.label}: {p.shown_original() or '–'} → {p.new} {p.unit}" for p in changed)
        if QMessageBox.question(self, _t("Maschinenparameter speichern"),
                                _t('Folgende Werte in {0} schreiben?\n\n{1}').format(os.path.basename(self.ini_path), lines)) \
                != QMessageBox.Yes:
            return
        mp.apply(self.ini, changed)
        backup = self.ini.save()
        for p in changed:
            p.value, p.new = p.to_ini(p.new), None
        self._show_group(self.tree.currentItem())
        msg = (_t('Gespeichert. Sicherung: {0}\n\nLinuxCNC liest diese Werte nur beim Start. Jetzt neu starten?').format(os.path.basename(backup)))
        if QMessageBox.question(self, _t("Maschinenparameter"), msg) == QMessageBox.Yes:
            from . import system

            self.accept()
            system.run(self.parent(), "lcnc_restart", confirm=False)


# --------------------------------------------------------------------------- Diagnose-Werkzeuge
def tools(ini_path):
    """(Titel, Befehl) der LinuxCNC-Werkzeuge, die es in dieser Installation gibt."""
    tcl = os.environ.get("LINUXCNC_TCL_DIR", "")
    cand = [
        (_t("HAL-Anzeige (halshow)"), ["halshow"] if shutil.which("halshow") else [os.path.join(tcl, "bin", "halshow.tcl")]),
        (_t("HAL-Oszilloskop (halscope)"), ["halscope", "--", "-ini", ini_path or ""]),
        (_t("HAL-Messgerät (halmeter)"), ["halmeter"]),
        (_t("Achsen einstellen / PID (emccalib)"), [os.path.join(tcl, "bin", "emccalib.tcl"), "--", "-ini", ini_path or ""]
         if tcl else ["emccalib"]),
        (_t("Latenztest"), ["latency-histogram", "--nobase", "--sbinterval", "1000000"]),
    ]
    # gespeicherte Watch-Listen (*.halshow) im Ordner der INI: halshow gleich damit öffnen
    if ini_path:
        base = os.path.dirname(ini_path)
        try:
            names = sorted(n for n in os.listdir(base) if n.endswith(".halshow"))
        except OSError:
            names = []
        hs = cand[0][1]
        for n in names:
            cand.insert(1, (f"HAL-Anzeige: {n[:-8]}", hs + [os.path.join(base, n)]))
    out = []
    for title, cmd in cand:
        exe = cmd[0]
        if os.path.isabs(exe) and os.path.exists(exe) or shutil.which(exe):
            out.append((title, cmd))
    return out


def launch(cmd, ini_path=None):
    cwd = os.path.dirname(ini_path) if ini_path else None
    exe = cmd[0]
    if exe.endswith(".tcl") and not os.access(exe, os.X_OK):
        cmd = ["tclsh"] + cmd
    subprocess.Popen(cmd, cwd=cwd, start_new_session=True, stdin=subprocess.DEVNULL)
