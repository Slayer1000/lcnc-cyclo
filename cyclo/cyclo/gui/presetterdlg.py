"""Rückfrage: neue Werkzeuge vom Voreinstellgerät anlegen (Typ, Name, Platz wählen)."""

from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHeaderView, QLabel, QLineEdit, QTableWidget,
    QTableWidgetItem, QVBoxLayout,
)

from .. import presetter
from ..i18n import N_, _t
from ..tooldb import TYPES
from .toolicons import icon

COLS = ("", "T", N_("Name"), N_("Typ"), N_("Platz"), "L", "Ø")


class NewToolsDialog(QDialog):
    """Je neuem Werkzeug eine Zeile: Anlegen ja/nein, Name, Werkzeugtyp (Gruppe), Platz."""

    def __init__(self, db, recs, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_t("Neue Werkzeuge vom Voreinstellgerät"))
        self.db = db
        self.recs = recs
        self.later = False
        lay = QVBoxLayout(self)
        head = QLabel(_t("Diese Werkzeuge wurden am Voreinstellgerät vermessen, stehen aber noch nicht in der "
                         "Werkzeugverwaltung. Werkzeugtyp (Gruppe) wählen, bei Bedarf Namen und Platz – dann "
                         "„Anlegen“. Der Typ ist aus Ident und Beschreibung geraten."))
        head.setWordWrap(True)
        lay.addWidget(head)
        self.table = QTableWidget(len(recs), len(COLS))
        self.table.setHorizontalHeaderLabels([_t(c) if c else "" for c in COLS])
        self.table.verticalHeader().hide()
        hh = self.table.horizontalHeader()
        for i in range(len(COLS)):
            hh.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        free = [p for p in range(1, db.n_pockets + 1) if db.pockets.get(p) is None]
        self.rows = []
        for row, r in enumerate(recs):
            use = QCheckBox()
            use.setChecked(True)
            use.setToolTip(_t("Aus: Werkzeug nicht anlegen, Messung verwerfen"))
            name = QLineEdit(presetter.default_name(db, r))
            name.setToolTip(r["desc"])
            typ = QComboBox()
            for key, (text, _shape) in TYPES.items():
                typ.addItem(icon(key), _t(text), key)
            typ.setCurrentIndex(max(0, typ.findData(presetter.guess(r))))
            pocket = QComboBox()
            pocket.addItem(_t("– kein Platz"), 0)
            for p in free:
                pocket.addItem(f"P{p}", p)
            if r["T"] in free:                     # Platz = Werkzeugnummer, wenn frei
                pocket.setCurrentIndex(pocket.findData(r["T"]))
            self.table.setCellWidget(row, 0, use)
            self.table.setItem(row, 1, QTableWidgetItem(f"T{r['T']}"))
            self.table.setCellWidget(row, 2, name)
            self.table.setCellWidget(row, 3, typ)
            self.table.setCellWidget(row, 4, pocket)
            for col, v in ((5, r.get("L")), (6, r.get("D"))):
                it = QTableWidgetItem("–" if v is None else f"{v:.3f}")
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(row, col, it)
            for col in (1, 5, 6):
                self.table.item(row, col).setFlags(Qt.ItemIsEnabled)
            use.toggled.connect(lambda on, w=(name, typ, pocket): [x.setEnabled(on) for x in w])
            self.rows.append((r, use, name, typ, pocket))
        lay.addWidget(self.table, 1)
        bb = QDialogButtonBox()
        self.ok_btn = bb.addButton(_t("Anlegen"), QDialogButtonBox.AcceptRole)
        later = bb.addButton(_t("Später"), QDialogButtonBox.RejectRole)
        later.setToolTip(_t("Dateien bleiben liegen; M100 oder „Messwerte einlesen“ fragt erneut"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.resize(820, 160 + 44 * min(len(recs), 8))

    def result_info(self) -> dict:
        """{T: {"NAME", "TYPE", "P"} | None}"""
        out = {}
        used = set()
        for r, use, name, typ, pocket in self.rows:
            if not use.isChecked():
                out[r["T"]] = None
                continue
            p = pocket.currentData() or 0
            if p in used:                          # zwei Werkzeuge auf denselben Platz: nur das erste
                p = 0
            used.add(p)
            out[r["T"]] = {"NAME": name.text().strip(), "TYPE": typ.currentData(), "P": p}
        return out


def ask(parent, db, recs):
    """Dialog zeigen; None = später."""
    dlg = NewToolsDialog(db, recs, parent)
    if dlg.exec_() != QDialog.Accepted:
        return None
    return dlg.result_info()
