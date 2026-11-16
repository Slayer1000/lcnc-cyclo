"""Tabellen → Schnittdaten: Werkstoffe, Werkstoffgruppen und allgemeine Schnittdatentabelle."""

from __future__ import annotations

import os

from PyQt5.QtCore import QSettings, Qt
from PyQt5.QtWidgets import (
    QAbstractItemView, QFileDialog, QHeaderView, QLabel, QMessageBox, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout,
)

from .. import cutdata as C
from ..i18n import N_, _t
from .frame import Workspace

MAT_COLS = [("NAME", N_("Werkstoff")), ("GROUP", N_("Gruppe")), ("ALIASES", N_("weitere Namen (Komma)")),
            ("DOC", N_("Bemerkung"))]
TAB_COLS = [("WMAT", N_("Werkstoff / Gruppe")), ("TMAT", N_("Schneidstoff")), ("TYPE", N_("Typ (mill/drill)")),
            ("VC1", N_("vc Schruppen")), ("F1", N_("fz/f Schruppen")), ("VC2", N_("vc Schlichten")),
            ("F2", N_("fz/f Schlichten")), ("DOC", N_("Bemerkung"))]
NUM = {"VC1", "F1", "VC2", "F2"}


class CutDataWS(Workspace):
    title = _t("Schnittdaten")
    key = "cutdata"

    def __init__(self, ctrl):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(4, 4, 4, 4)
        info = QLabel(_t("Im Programm legt WMAT \"Werkstoff\" den Werkstoff fest. Bei TOOL CALL werden S und F aus "
                         "den Presets des Werkzeugs (Werkzeugverwaltung) oder aus dieser Tabelle berechnet: "
                         "Werkstoff × Schneidstoff (TMAT des Werkzeugs). F ist bei Fräsern der Zahnvorschub fz, "
                         "bei Bohrwerkzeugen der Vorschub je Umdrehung."))
        info.setWordWrap(True)
        info.setStyleSheet("color: gray")
        lay.addWidget(info)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs, 1)
        self.mat = self._table(MAT_COLS)
        self.tab = self._table(TAB_COLS)
        self.grp = QTableWidget(0, 4)
        self.grp.setHorizontalHeaderLabels([_t("Gruppe"), _t("Beschreibung"), "Rm [N/mm²]", _t("Härte [HRC]")])
        self.grp.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.grp.verticalHeader().hide()
        self.grp.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.grp.setRowCount(len(C.GROUPS))
        for r, (g, (txt, rm, hrc)) in enumerate(C.GROUPS.items()):
            for c, v in enumerate((g, _t(txt), rm, hrc)):
                self.grp.setItem(r, c, QTableWidgetItem(v))
        self.tabs.addTab(self.mat, _t("Werkstoffe"))
        self.tabs.addTab(self.tab, _t("Schnittdatentabelle"))
        self.tabs.addTab(self.grp, _t("Werkstoffgruppen"))
        self.mat.itemChanged.connect(lambda it: self._edited(self.mat, MAT_COLS, self.cd.materials, it))
        self.tab.itemChanged.connect(lambda it: self._edited(self.tab, TAB_COLS, self.cd.table, it))
        self.dirty = False
        self.fill()

    @property
    def cd(self):
        return self.ctrl.cutdata

    def _table(self, cols):
        t = QTableWidget(0, len(cols))
        t.setHorizontalHeaderLabels([_t(n) for _k, n in cols])
        t.verticalHeader().hide()
        t.setAlternatingRowColors(True)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        return t

    def fill(self):
        self._loading = True
        for table, cols, rows in ((self.mat, MAT_COLS, self.cd.materials), (self.tab, TAB_COLS, self.cd.table)):
            table.setRowCount(len(rows))
            for r, row in enumerate(rows):
                for c, (k, _n) in enumerate(cols):
                    v = row.get(k)
                    it = QTableWidgetItem("" if v in (None, "") else (f"{v:g}" if isinstance(v, float) else str(v)))
                    if k in NUM:
                        it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    table.setItem(r, c, it)
        self._loading = False

    def _edited(self, table, cols, rows, it):
        if self._loading or it.row() >= len(rows):
            return
        k = cols[it.column()][0]
        txt = it.text().strip()
        if k in NUM:
            try:
                rows[it.row()][k] = float(txt.replace(",", ".")) if txt else None
            except ValueError:
                self.ctrl.notify("error", _t("{0}: keine Zahl").format(txt))
                self.fill()
                return
        elif k == "GROUP":
            g = txt.upper()
            if g and g not in C.GROUPS and g not in C.MAIN_GROUPS:
                self.ctrl.notify("error", _t("Unbekannte Werkstoffgruppe {0} (P1…P6, M1…M3, K1…K3, N1…N7, S1…S4, "
                                             "H1…H4)").format(txt))
                self.fill()
                return
            rows[it.row()][k] = g
        else:
            rows[it.row()][k] = txt
        self.dirty = True

    def _current(self):
        return (self.mat, self.cd.materials, {"NAME": _t("Neu"), "GROUP": "", "ALIASES": "", "DOC": ""}) \
            if self.tabs.currentWidget() is self.mat else \
            (self.tab, self.cd.table, {"WMAT": "", "TMAT": "HM", "TYPE": "", "DOC": ""})

    def add_row(self):
        if self.tabs.currentWidget() is self.grp:
            return
        table, rows, new = self._current()
        rows.append(new)
        self.dirty = True
        self.fill()
        table.setCurrentCell(len(rows) - 1, 0)

    def del_row(self):
        if self.tabs.currentWidget() is self.grp:
            return
        table, rows, _n = self._current()
        r = table.currentRow()
        if 0 <= r < len(rows):
            del rows[r]
            self.dirty = True
            self.fill()

    def save(self):
        try:
            self.cd.save()
        except OSError as e:
            QMessageBox.warning(self, self.title, str(e))
            return False
        self.dirty = False
        self.ctrl.notify("info", _t("Schnittdaten gespeichert: {0}").format(self.cd.path))
        return True

    def reload(self):
        if self.cd.path and os.path.exists(self.cd.path):
            self.cd.load()
        self.dirty = False
        self.fill()

    def import_tnc(self, path=None):
        if path is None:
            start = QSettings().value("cutdata/dir", os.path.expanduser("~"))
            path, _f = QFileDialog.getOpenFileName(self, _t("Tabelle importieren"), start,
                                                   _t("Tabellen (*.tab *.TAB *.cdt *.CDT);;Alle Dateien (*)"))
            if not path:
                return 0
            QSettings().setValue("cutdata/dir", os.path.dirname(path))
        try:
            _n, rows = C.read_tnc_table(path)
            cols = set().union(*[r.keys() for r in rows]) if rows else set()
            if "TMAT" in cols and "WMAT" in cols:
                n = C.import_tnc_cutdata(self.cd, path)
                what = _t("Schnittdaten-Zeilen")
            else:
                n = C.import_tnc_wmat(self.cd, path)
                what = _t("Werkstoffe")
        except (OSError, C.CutDataError) as e:
            self.ctrl.notify("error", _t("Import {0}: {1}").format(os.path.basename(path), e))
            return 0
        self.dirty = True
        self.fill()
        self.ctrl.notify("info", _t("{0} {1} übernommen – noch nicht gespeichert").format(n, what))
        return n

    def export_tnc(self, path=None):
        wm = self.tabs.currentWidget() is self.mat
        if path is None:
            start = QSettings().value("cutdata/dir", os.path.expanduser("~"))
            path, _f = QFileDialog.getSaveFileName(self, _t("Tabelle exportieren"),
                                                   os.path.join(start, "WMAT.TAB" if wm else "SCHNITTDATEN.TAB"),
                                                   _t("Tabellen (*.tab *.TAB *.cdt *.CDT)"))
            if not path:
                return
        (C.export_tnc_wmat if wm else C.export_tnc_cutdata)(self.cd, path)
        self.ctrl.notify("info", _t("Exportiert: {0}").format(path))
