"""Arbeitsbereich Formular: dialoggeführte Eingabe von Zyklusparametern mit Hilfsbild.

Wie an der TNC: Der Cursor steht auf einem CYCL-DEF-Satz -> das Formular zeigt alle
Parameter. Der aktive Parameter zeigt Dialogfrage, Eingabebereich und Auswahlwerte, das
Hilfsbild hebt das zugehörige Maß hervor. Mit Enter geht es zum nächsten Parameter;
jede Änderung wird sofort in den NC-Satz geschrieben.
"""

from __future__ import annotations

from PyQt5.QtCore import QByteArray, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QTextCursor
from PyQt5.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QSizePolicy, QSplitter, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

try:
    from PyQt5.QtSvg import QSvgRenderer
except ImportError:  # QtSvg fehlt -> Formular ohne Bild
    QSvgRenderer = None

from PyQt5.QtCore import QRectF
from PyQt5.QtGui import QPainter


class SvgView(QWidget):
    """Zeigt ein SVG mit festem Seitenverhältnis (QSvgWidget würde verzerren)."""

    def __init__(self):
        super().__init__()
        self.renderer = QSvgRenderer()

    def load(self, data):
        self.renderer.load(data)
        self.update()

    def paintEvent(self, _):
        if not self.renderer.isValid():
            return
        sz = self.renderer.defaultSize()
        w, h = self.width(), self.height()
        s = min(w / max(sz.width(), 1), h / max(sz.height(), 1))
        tw, th = sz.width() * s, sz.height() * s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.renderer.render(p, QRectF((w - tw) / 2, (h - th) / 2, tw, th))
        p.end()

from ..klartext.cycles import REGISTRY
from ..klartext.format import cycle_values, find_cycle_block, parse_range, set_cycle_value
from .frame import Workspace
from .helpimages import help_svg


class CycleFormWS(Workspace):
    title = "Formular"
    key = "form"

    def __init__(self, ctrl, program_ws):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.pws = program_ws
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(6, 6, 6, 6)
        self.caption = QLabel("Cursor auf einen CYCL DEF-Satz setzen oder Zyklus einfügen")
        self.caption.setFont(QFont("DejaVu Sans", 12, QFont.Bold))
        self.caption.setWordWrap(True)
        lay.addWidget(self.caption)
        split = QSplitter(Qt.Vertical)
        lay.addWidget(split, 1)
        top = QWidget()
        tl = QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        if QSvgRenderer is not None:
            self.image = SvgView()
            self.image.setMinimumSize(280, 200)
            self.image.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            tl.addWidget(self.image, 1)
        else:
            self.image = None
            tl.addWidget(QLabel("(PyQt5.QtSvg fehlt – keine Hilfsbilder)"))
        self.prompt = QLabel("")
        self.prompt.setFont(QFont("DejaVu Sans", 13, QFont.Bold))
        self.prompt.setWordWrap(True)
        tl.addWidget(self.prompt)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color: gray")
        tl.addWidget(self.info)
        split.addWidget(top)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Q", "Parameter", "Wert", ""])
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.AllEditTriggers)
        self.table.currentCellChanged.connect(self._row_changed)
        self.table.itemChanged.connect(self._item_changed)
        split.addWidget(self.table)
        split.setSizes([460, 220])
        self.cycle = None
        self.block = None
        self._updating = False
        self._last_key = None
        self.pws.edit.cursorPositionChanged.connect(self._cursor_moved)
        self._show_image(None, None)

    # --------------------------------------------------------------- Anzeige
    def _show_image(self, num, q):
        if self.image is None:
            return
        svg = help_svg(num, q) if num is not None else None
        if svg is None:
            svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 300"><rect width="420" height="300" '
                   'fill="#ffffff"/><text x="210" y="150" font-size="14" fill="#8a9199" text-anchor="middle" '
                   'font-family="DejaVu Sans">kein Hilfsbild</text></svg>')
        self.image.load(QByteArray(svg.encode()))

    def _lines(self):
        return self.pws.edit.toPlainText().split("\n")

    def _cursor_moved(self):
        if self._updating:
            return
        line = self.pws.edit.textCursor().blockNumber()
        lines = self._lines()
        blk = find_cycle_block(lines, line)
        if blk is None:
            if self.block is not None:
                self.block = None
                self.cycle = None
                self.table.setRowCount(0)
                self.caption.setText("Cursor auf einen CYCL DEF-Satz setzen oder Zyklus einfügen")
                self.prompt.setText("")
                self.info.setText("")
                self._show_image(None, None)
            return
        start, end, num = blk
        key = (start, end, num, tuple(lines[start:end + 1]))
        if key != self._last_key:
            self._last_key = key
            self._load(lines, start, end, num)
        # Zeile im Satz -> Parameter auswählen
        vals = cycle_values(lines, start, end)
        for q, (li, _) in vals.items():
            if li == line:
                self._select_q(q)
                break

    def _load(self, lines, start, end, num):
        self.block = (start, end)
        cyc = REGISTRY.get(num)
        self.cycle = cyc
        impl = {"ngc": "", "python": "", "def": ""}.get(cyc.impl if cyc else None, "  ·  Berechnung folgt")
        self.caption.setText(f"Zyklus {num} {cyc.name if cyc else ''}{impl}")
        vals = cycle_values(lines, start, end)
        self._updating = True
        self.table.setRowCount(0)
        params = cyc.params if cyc else []
        for p in params:
            r = self.table.rowCount()
            self.table.insertRow(r)
            it_q = QTableWidgetItem(f"Q{p.q}")
            it_q.setFlags(it_q.flags() & ~Qt.ItemIsEditable)
            it_q.setData(Qt.UserRole, p.q)
            it_l = QTableWidgetItem(p.label or p.prompt)
            it_l.setFlags(it_l.flags() & ~Qt.ItemIsEditable)
            v = vals.get(p.q, (None, ""))[1]
            it_v = QTableWidgetItem(v)
            it_v.setFont(QFont("DejaVu Sans Mono", 11))
            if p.q not in vals:
                it_v.setBackground(QColor("#fde2bf"))
                it_v.setToolTip("Parameter fehlt im Satz")
            it_u = QTableWidgetItem(p.unit)
            it_u.setFlags(it_u.flags() & ~Qt.ItemIsEditable)
            for c, it in enumerate((it_q, it_l, it_v, it_u)):
                self.table.setItem(r, c, it)
        self.table.resizeColumnToContents(0)
        self._updating = False
        if not params:
            self.prompt.setText("Zyklus ohne Q-Parameter")
            self.info.setText("Eingaben stehen direkt im Satz (z. B. CYCL DEF 10.1 ROT+45).")
            self._show_image(num, None)
        elif self.table.currentRow() < 0:
            self.table.setCurrentCell(0, 2)

    def _select_q(self, q):
        for r in range(self.table.rowCount()):
            if self.table.item(r, 0).data(Qt.UserRole) == q:
                if self.table.currentRow() != r:
                    self.table.setCurrentCell(r, 2)
                return

    def _row_changed(self, row, col, prow, pcol):
        if row < 0 or self.cycle is None:
            return
        q = self.table.item(row, 0).data(Qt.UserRole)
        p = self.cycle.param(q)
        self.prompt.setText(f"Q{q}  {p.prompt}")
        parts = []
        if p.range:
            parts.append(f"Eingabe: {p.range}")
        if p.mode:
            parts.append(f"wirkt {p.mode}")
        if p.options:
            parts.append(" · ".join(f"{a} = {b}" for a, b in p.options))
        self.info.setText("\n".join(parts))
        self._show_image(self.cycle.number, q)
        self._check_row(row)
        # Editor-Cursor auf die Q-Zeile setzen
        if self.block is not None and not self._updating:
            vals = cycle_values(self._lines(), *self.block)
            if q in vals:
                self._updating = True
                blk = self.pws.edit.document().findBlockByNumber(vals[q][0])
                self.pws.edit.setTextCursor(QTextCursor(blk))
                self._updating = False

    def _check_row(self, row):
        q = self.table.item(row, 0).data(Qt.UserRole)
        p = self.cycle.param(q)
        it = self.table.item(row, 2)
        lo, hi = parse_range(p.range)
        txt = it.text().strip().upper()
        bad = False
        if txt and not txt.startswith(("Q", "PREDEF", "FAUTO", "FMAX", "FU", "FZ")):
            try:
                v = float(txt.replace(",", "."))
                bad = (lo is not None and v < lo - 1e-9) or (hi is not None and v > hi + 1e-9)
            except ValueError:
                bad = True
        it.setForeground(QColor("#d23b2f") if bad else QColor(self.ctrl.palette.text))
        it.setToolTip("Wert außerhalb des Eingabebereichs" if bad else "")

    def _item_changed(self, item):
        if self._updating or item.column() != 2 or self.block is None:
            return
        q = self.table.item(item.row(), 0).data(Qt.UserRole)
        lines = self._lines()
        vals = cycle_values(lines, *self.block)
        if q not in vals:
            return
        li = vals[q][0]
        new = set_cycle_value(lines[li], item.text().replace(",", "."))
        if new == lines[li]:
            return
        self._updating = True
        doc = self.pws.edit.document()
        blk = doc.findBlockByNumber(li)
        cur = QTextCursor(blk)
        cur.select(QTextCursor.LineUnderCursor)
        cur.insertText(new)
        self._updating = False
        self._last_key = None
        self._check_row(item.row())
        # Dialogführung: nächster Parameter
        QTimer.singleShot(0, lambda r=item.row(): self._next(r))

    def _next(self, row):
        if row + 1 < self.table.rowCount():
            self.table.setCurrentCell(row + 1, 2)
            self.table.editItem(self.table.item(row + 1, 2))

    def start_dialog(self):
        """Nach dem Einfügen eines Zyklus: erster Parameter zur Eingabe öffnen."""
        self._cursor_moved()
        if self.table.rowCount():
            self.table.setCurrentCell(0, 2)
            self.table.setFocus()
            self.table.editItem(self.table.item(0, 2))
