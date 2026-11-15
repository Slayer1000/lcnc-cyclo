"""Bezugspunkte (Tabelle, Setzen im Handbetrieb) und G-Code-MDI-Zeile.

Eigene Gestaltung: Bezugspunkttabelle als Tabelle in der
Betriebsart Tabellen mit aktiver Zeile markiert; Bezugspunkt setzen im Handbetrieb je Achse
mit Eingabefeld (Wert der aktuellen Position) und Übernehmen.
"""

from __future__ import annotations

from ..i18n import _t

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QBrush, QColor, QFont
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ..presets import AXES, CODES, ROWS, fmt
from .frame import Workspace
from .workspaces import MONO


def preset_name(nr: int) -> str:
    return f"{nr} ({CODES[nr]})"


class PresetTableWS(Workspace):
    """Bezugspunkttabelle: Zeile 0…8 = G54…G59.3, Werte in Maschinenkoordinaten."""

    title = _t("Bezugspunkte")
    key = "presets"

    def __init__(self, ctrl):
        super().__init__(ctrl)
        self.head_label.setText(_t("Bezugspunkte – PRESET"))
        self.axes = [a for a in ctrl.axes if a in AXES]
        self.cols = ["", "NR", "DOC"] + self.axes + ["ROT", "LinuxCNC"]
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(4, 4, 4, 4)
        self.info = QLabel()
        self.info.setStyleSheet("color: gray")
        lay.addWidget(self.info)
        self.table = QTableWidget(ROWS, len(self.cols))
        self.table.setHorizontalHeaderLabels(self.cols)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 28)
        self.table.setColumnWidth(1, 44)
        self.table.cellDoubleClicked.connect(self._double)
        lay.addWidget(self.table, 1)
        self._filling = False
        self.table.itemChanged.connect(self._changed)
        ctrl.presetsChanged.connect(self.refresh)
        self.refresh()
        self.table.selectRow(ctrl.presets.active)

    def _col(self, name):
        return self.cols.index(name)

    def refresh(self):
        pt = self.ctrl.presets
        self._filling = True
        pal = self.ctrl.palette
        bold = QFont(MONO)
        bold.setBold(True)
        for r, p in enumerate(pt.rows):
            active = r == pt.active
            vals = [("▶" if active else ""), str(r), p.doc]
            vals += [fmt(p.values[AXES.index(a)]) if p.values[AXES.index(a)] else "0" for a in self.axes]
            vals += [fmt(p.rot), CODES[r]]
            for c, v in enumerate(vals):
                it = self.table.item(r, c)
                if it is None:
                    it = QTableWidgetItem()
                    self.table.setItem(r, c, it)
                if it.text() != v:
                    it.setText(v)
                name = self.cols[c]
                editable = name in self.axes or name in ("DOC", "ROT")
                it.setFlags((it.flags() | Qt.ItemIsEditable) if editable else (it.flags() & ~Qt.ItemIsEditable))
                if name not in ("DOC",):
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter if name not in ("", "LinuxCNC")
                                        else Qt.AlignCenter)
                it.setFont(bold if active else QFont(MONO))
                it.setForeground(QBrush(QColor(pal.ok if (active and c == 0) else pal.text)))
                it.setBackground(QBrush(QColor(pal.editor_line)) if active else QBrush())
        self.info.setText(_t('Aktiver Bezugspunkt: {0}  ·  Werte = Lage des Werkstück-Nullpunkts in Maschinenkoordinaten  ·  Doppelklick auf NR aktiviert').format(preset_name(pt.active)))
        self._filling = False

    def _changed(self, it):
        if self._filling:
            return
        r, name = it.row(), self.cols[it.column()]
        pt = self.ctrl.presets
        if name == "DOC":
            pt.set_doc(r, it.text().strip())
            return
        try:
            v = float(it.text().replace(",", ".").replace("+", ""))
        except ValueError:
            self.ctrl.notify("error", _t("Bezugspunkt {0}: '{1}' ist keine Zahl").format(r, it.text()))
            self.refresh()
            return
        if name == "ROT":
            ok = self.ctrl.write_preset(r, {}, rot=v)
        else:
            ok = self.ctrl.write_preset(r, {name: v})
        if not ok:
            self.refresh()

    def selected(self) -> int:
        r = self.table.currentRow()
        return r if r >= 0 else self.ctrl.presets.active

    def _double(self, r, c):
        if self.cols[c] in ("", "NR", "LinuxCNC"):
            self.ctrl.activate_preset(r)

    def activate_selected(self):
        self.ctrl.activate_preset(self.selected())

    def clear_selected(self):
        r = self.selected()
        self.ctrl.write_preset(r, {a: 0.0 for a in self.axes}, rot=0.0)


class DatumSetWS(Workspace):
    """Bezugspunkt setzen (Handbetrieb): aktuelle Werkzeugposition bekommt den eingegebenen Wert."""

    title = _t("Bezugspunkt setzen")
    key = "datumset"

    def __init__(self, ctrl):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.axes = [a for a in ctrl.axes if a in AXES]
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(12, 8, 12, 8)
        top = QHBoxLayout()
        top.addWidget(QLabel(_t("In Bezugspunkt:")))
        self.target = QComboBox()
        self.target.addItem(_t("aktiver Bezugspunkt"), None)
        for nr in range(ROWS):
            self.target.addItem(preset_name(nr), nr)
        top.addWidget(self.target)
        top.addStretch(1)
        self.active_lbl = QLabel()
        top.addWidget(self.active_lbl)
        lay.addLayout(top)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        hdr = [(_t("Achse"), 0), (_t("IST"), 1), (_t("Neuer Wert"), 2)]
        for t, c in hdr:
            lab = QLabel(t)
            lab.setStyleSheet("color: gray")
            grid.addWidget(lab, 0, c)
        self.rows = {}
        big = QFont(MONO)
        big.setPointSize(16)
        for r, ax in enumerate(self.axes, start=1):
            name = QLabel(ax)
            name.setFont(QFont("DejaVu Sans", 16, QFont.Bold))
            ist = QLabel("0.000")
            ist.setFont(big)
            ist.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            ed = QLineEdit()
            ed.setFont(big)
            ed.setPlaceholderText(f"{ax}=")
            ed.setAlignment(Qt.AlignRight)
            ed.returnPressed.connect(lambda a=ax: self.apply([a]))
            b = QPushButton(_t("{0} setzen").format(ax))
            b.clicked.connect(lambda _=False, a=ax: self.apply([a]))
            z = QPushButton("0")
            z.setToolTip(_t("{0} = 0 setzen").format(ax))
            z.setFixedWidth(40)
            z.clicked.connect(lambda _=False, a=ax: self.apply([a], zero=True))
            grid.addWidget(name, r, 0)
            grid.addWidget(ist, r, 1)
            grid.addWidget(ed, r, 2)
            grid.addWidget(b, r, 3)
            grid.addWidget(z, r, 4)
            self.rows[ax] = (ist, ed)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        lay.addLayout(grid)
        btns = QHBoxLayout()
        for text, slot in ((_t("Alle Eingaben übernehmen"), lambda: self.apply(self.axes)),
                           ("X Y Z = 0", lambda: self.apply([a for a in "XYZ" if a in self.axes], zero=True))):
            b = QPushButton(text)
            b.clicked.connect(slot)
            btns.addWidget(b)
        btns.addStretch(1)
        lay.addLayout(btns)
        hint = QLabel(_t("Die aktuelle Position des Werkzeugs (in Z die Werkzeugspitze) erhält den eingegebenen "
                      "Wert; der Bezugspunkt wird in die Tabelle geschrieben (G10 L20)."))
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray")
        lay.addWidget(hint)
        lay.addStretch(1)

    def apply(self, axes, zero=False):
        vals = {}
        for a in axes:
            ist, ed = self.rows[a]
            txt = "0" if zero else ed.text().strip().replace(",", ".")
            if not txt:
                continue
            try:
                vals[a] = float(txt)
            except ValueError:
                self.ctrl.notify("error", _t("{0}: '{1}' ist keine Zahl").format(a, txt))
                return
        if not vals:
            self.ctrl.notify("info", _t("Keinen Wert eingegeben"))
            return
        if self.ctrl.set_datum(vals, self.target.currentData()):
            for a in vals:
                self.rows[a][1].clear()

    def on_state(self, st):
        for ax, (ist, _) in self.rows.items():
            ist.setText(f"{st.actual[AXES.index(ax)]:+.3f}")
        self.active_lbl.setText(_t('Aktiv: Bezugspunkt {0}').format(preset_name(max(0, st.g5x_index - 1))))


class GcodeMdiWS(Workspace):
    """MDI-Zeile für direkten LinuxCNC-G-Code (z. B. G54, G28.1, G10 L20 P0 X0) mit Verlauf."""

    title = "G-Code-MDI"
    key = "gmdi"

    def __init__(self, ctrl):
        super().__init__(ctrl)
        self.head_label.setText(_t("MDI – G-Code direkt"))
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(6, 6, 6, 6)
        self.hist = QListWidget()
        self.hist.setFont(QFont(MONO))
        self.hist.itemDoubleClicked.connect(lambda it: self.entry.setText(it.text()))
        lay.addWidget(self.hist, 1)
        row = QHBoxLayout()
        lab = QLabel("MDI:")
        lab.setFont(QFont("DejaVu Sans", 12, QFont.Bold))
        row.addWidget(lab)
        self.entry = QLineEdit()
        f = QFont(MONO)
        f.setPointSize(14)
        self.entry.setFont(f)
        self.entry.setPlaceholderText("z. B. G54   ·   G28.1   ·   G0 X0 Y0   ·   G10 L20 P0 Z0")
        self.entry.returnPressed.connect(self.execute)
        self.entry.installEventFilter(self)
        row.addWidget(self.entry, 1)
        b = QPushButton(_t("Ausführen"))
        b.clicked.connect(self.execute)
        row.addWidget(b)
        lay.addLayout(row)
        self._hpos = -1
        hint = QLabel(_t("Enter führt die Zeile sofort aus (LinuxCNC-G-Code, auch mehrere Sätze mit ';' getrennt). "
                      "↑/↓ blättert im Verlauf, Doppelklick übernimmt."))
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray")
        lay.addWidget(hint)

    def eventFilter(self, obj, ev):
        from PyQt5.QtCore import QEvent

        if obj is self.entry and ev.type() == QEvent.KeyPress and ev.key() in (Qt.Key_Up, Qt.Key_Down):
            n = self.hist.count()
            if n:
                self._hpos = (n - 1 if self._hpos < 0 else self._hpos) + (-1 if ev.key() == Qt.Key_Up else 1)
                self._hpos = max(0, min(n - 1, self._hpos))
                self.entry.setText(self.hist.item(self._hpos).text())
            return True
        return super().eventFilter(obj, ev)

    def execute(self):
        text = self.entry.text().strip()
        if not text:
            return
        if self.ctrl.run_gcode_mdi(text):
            self.hist.addItem(text)
            self.hist.scrollToBottom()
            self.entry.clear()
            self._hpos = -1
