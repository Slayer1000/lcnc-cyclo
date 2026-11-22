"""Tabellen → Halter: Werkzeughalter anlegen, aus STEP/STL/DXF übernehmen, Schnittstellen pflegen.

Ein Halter = Schnittstelle (SK40, HSK-A63 … – der immer gleiche Teil aus einer Vorlage) + darunter
eigene Segmente ``D1 H1``, ``D2 H2`` … (Zylinder; mit „D unten“ ein Kegel). Die Vorschau zeigt den Halter
im Schnitt; mit Werkzeug (Feld *Halter* in der Werkzeugverwaltung) später auch in der Kollisionsprüfung.
"""

from __future__ import annotations

import copy
import os

from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PyQt5.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..holderdb import HolderDB, clean_segments, new_holder
from ..i18n import _t
from .frame import Workspace


def _f(v) -> str:
    if v in (None, ""):
        return ""
    return f"{float(v):.3f}".rstrip("0").rstrip(".")


def _f2(v) -> str:
    return f"{float(v):.2f}".rstrip("0").rstrip(".")


def _num(text: str):
    text = (text or "").strip().replace(",", ".")
    if not text:
        return None
    return float(text)


# ============================================================================ Vorschau
class HolderView(QWidget):
    """Halter im Längsschnitt (Rotationskörper), Bezugslinie oben, Werkzeug optional."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(220, 260)
        self.stack: list[dict] = []
        self.tool = None          # (L, R) oder None
        self.extra = None         # zusätzliche Kontur (Import: ganze Datei, grau)

    def set_data(self, stack, tool=None, extra=None):
        self.stack, self.tool, self.extra = stack or [], tool, extra
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        text = pal.windowText().color()
        w, h = self.width(), self.height()
        segs = self.stack
        zs = [0.0] + [s["z1"] for s in segs]
        rmax = max([max(s["r0"], s["r1"]) for s in segs] + [1.0])
        zmin = min(zs)
        if self.tool and self.tool[0] > 0:
            zmin = min(zmin, -self.tool[0])
            rmax = max(rmax, self.tool[1])
        if self.extra:
            zmin = min([zmin] + [z for z, _ in self.extra])
            rmax = max([rmax] + [r for _, r in self.extra])
        top_extra = max([0.0] + [z for z, _ in (self.extra or [])])
        margin = 34
        span_z = max(top_extra - zmin, 1.0)
        fm = p.fontMetrics()
        labels = []
        for s in segs:
            if s["r0"] <= 0 and s["r1"] <= 0:
                labels.append("")
                continue
            d0, d1 = 2 * s["r0"], 2 * s["r1"]
            labels.append(f"Ø{_f2(d0)}" + (f"→{_f2(d1)}" if abs(d1 - d0) > 1e-6 else "") + f" × {_f2(s['z0'] - s['z1'])}")
        reserve = max([fm.horizontalAdvance(t) for t in labels] + [40]) + 16
        sc = max(0.05, min((w - margin - 8 - reserve) / (2 * rmax), (h - 2 * margin) / span_z))
        cx = 8 + rmax * sc
        y0 = margin + top_extra * sc

        def pt(r, z):
            return QPointF(cx + r * sc, y0 - z * sc)

        if self.extra:
            poly = QPolygonF([pt(r, z) for z, r in self.extra] + [pt(-r, z) for z, r in reversed(self.extra)])
            p.setPen(QPen(QColor(150, 150, 150), 1, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawPolygon(poly)
        if self.tool and self.tool[0] > 0:
            L, R = self.tool
            p.setPen(QPen(QColor(90, 90, 90), 1))
            p.setBrush(QColor(200, 170, 60, 200))
            p.drawRect(QRectF(pt(-R, 0), pt(R, -L)))
        for s in segs:
            if s["r0"] <= 0 and s["r1"] <= 0:
                continue
            col = QColor(70, 130, 190) if s["part"] == "interface" else QColor(120, 160, 120)
            p.setPen(QPen(col.darker(150), 1))
            p.setBrush(col)
            p.drawPolygon(QPolygonF([pt(-s["r0"], s["z0"]), pt(s["r0"], s["z0"]), pt(s["r1"], s["z1"]),
                                     pt(-s["r1"], s["z1"])]))
        # Bezugslinie, Mittellinie
        p.setPen(QPen(QColor(200, 60, 60), 1, Qt.DashLine))
        p.drawLine(QPointF(4, y0), QPointF(w - 4, y0))
        p.setPen(QPen(text, 1, Qt.DashDotLine))
        p.drawLine(pt(0, top_extra + 2), pt(0, zmin - 2))
        p.setPen(text)
        p.drawText(QPointF(6, y0 - 4), _t("Bezugslinie"))
        # Maße rechts
        lasty = -1e9
        for s, label in zip(segs, labels):
            if not label:
                continue
            y = (y0 - (s["z0"] + s["z1"]) / 2 * sc) + fm.ascent() / 2
            y = max(y, lasty + fm.height())
            lasty = y
            p.drawText(QPointF(cx + rmax * sc + 10, y), label)
        if segs:
            L = -segs[-1]["z1"]
            p.drawText(QPointF(6, h - 8), _t("Länge {0} mm · Ø max {1} mm").format(_f2(L), _f2(2 * max(max(x["r0"], x["r1"]) for x in segs))))
        else:
            p.drawText(QPointF(6, h - 8), _t("Noch keine Segmente"))
        p.end()


# ============================================================================ Segmenttabelle
class SegmentTable(QTableWidget):
    edited = pyqtSignal()

    def __init__(self):
        super().__init__(0, 3)
        self.setHorizontalHeaderLabels([_t("D (mm)"), _t("H (mm)"), _t("D unten (Kegel)")])
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.verticalHeader().setDefaultSectionSize(26)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.itemChanged.connect(lambda _it: None if self._loading else self.edited.emit())
        self._loading = False

    def set_segments(self, segs):
        self._loading = True
        self.setRowCount(0)
        for s in segs:
            self._append(s)
        self._loading = False

    def _append(self, s=None):
        r = self.rowCount()
        self.insertRow(r)
        s = s or {}
        for c, k in enumerate(("D", "H", "D2")):
            self.setItem(r, c, QTableWidgetItem(_f(s.get(k))))
        self.setVerticalHeaderItem(r, QTableWidgetItem(str(r + 1)))

    def segments(self) -> list[dict]:
        out = []
        for r in range(self.rowCount()):
            vals = {}
            for c, k in enumerate(("D", "H", "D2")):
                it = self.item(r, c)
                try:
                    v = _num(it.text() if it else "")
                except ValueError:
                    raise ValueError(_t("Zeile {0}: keine Zahl").format(r + 1))
                if v is not None:
                    vals[k] = v
            if vals:
                out.append(vals)
        return clean_segments(out)

    def add_row(self):
        last = self.segments()[-1] if self.rowCount() else {}
        self._append({"D": last.get("D2", last.get("D")) if last else None})
        self.setCurrentCell(self.rowCount() - 1, 0)
        self.edited.emit()

    def del_row(self):
        r = self.currentRow()
        if r >= 0:
            self.removeRow(r)
            self.edited.emit()

    def move(self, d):
        r = self.currentRow()
        segs = [self._row(i) for i in range(self.rowCount())]
        if 0 <= r < len(segs) and 0 <= r + d < len(segs):
            segs[r], segs[r + d] = segs[r + d], segs[r]
            self._loading = True
            self.setRowCount(0)
            for s in segs:
                self._append(s)
            self._loading = False
            self.setCurrentCell(r + d, 0)
            self.edited.emit()

    def _row(self, r):
        return {k: (self.item(r, c).text() if self.item(r, c) else "") for c, k in enumerate(("D", "H", "D2"))}


# ============================================================================ Import
class ImportDialog(QDialog):
    """Halter aus STEP/STL/DXF: Hülle anzeigen, Achse/Richtung/Schnitt einstellen, Segmente übernehmen."""

    def __init__(self, parent, path, db: HolderDB):
        super().__init__(parent)
        from .. import holderimport

        self.hi, self.path, self.db = holderimport, path, db
        self.setWindowTitle(_t("Halter importieren – {0}").format(os.path.basename(path)))
        self.resize(960, 640)
        lay = QHBoxLayout(self)
        self.view = HolderView()
        self.view.setMinimumWidth(380)
        lay.addWidget(self.view, 1)
        right = QVBoxLayout()
        form = QFormLayout()
        self.name = QLineEdit(os.path.splitext(os.path.basename(path))[0])
        form.addRow(_t("Name"), self.name)
        self.axis = QComboBox()
        for k, t in (("auto", _t("automatisch")), ("x", "X"), ("y", "Y"), ("z", "Z")):
            self.axis.addItem(t, k)
        form.addRow(_t("Halterachse"), self.axis)
        self.flip = QCheckBox(_t("Umdrehen (Schnittstelle unten in der Datei)"))
        form.addRow("", self.flip)
        self.cut = QCheckBox(_t("Kegel/Schaft oberhalb des Flansches weglassen"))
        self.cut.setChecked(True)
        form.addRow("", self.cut)
        self.gap = QDoubleSpinBox()
        self.gap.setRange(0, 500)
        self.gap.setDecimals(2)
        self.gap.setSuffix(" mm")
        form.addRow(_t("Abstand Bezugslinie → Halter"), self.gap)
        self.tol = QDoubleSpinBox()
        self.tol.setRange(0.01, 2)
        self.tol.setDecimals(2)
        self.tol.setValue(0.1)
        self.tol.setSuffix(" mm")
        form.addRow(_t("Toleranz Kontur"), self.tol)
        self.fill = QDoubleSpinBox()
        self.fill.setRange(0, 50)
        self.fill.setDecimals(1)
        self.fill.setValue(10.0)
        self.fill.setSuffix(" mm")
        self.fill.setToolTip(_t("Nuten und Einstiche bis zu dieser Breite zufüllen (z. B. Greifernut) – "
                                "für die Kollision zählt nur die Hülle. 0 = genau wie in der Datei."))
        form.addRow(_t("Einstiche füllen bis"), self.fill)
        self.itf = QComboBox()
        for k, v in db.interfaces.items():
            self.itf.addItem(_t("Keine – ganze Kontur aus der Datei") if not k else f"{k} – {v.get('NAME', k)}", k)
        self.itf.setToolTip(_t("Mit Schnittstelle: Flansch/Bund kommen aus der eigenen Vorlage (Tabellen → "
                               "Halter → Schnittstellen…), aus der Datei nur der Teil darunter."))
        form.addRow(_t("Schnittstelle"), self.itf)
        right.addLayout(form)
        self.info = QLabel()
        self.info.setWordWrap(True)
        right.addWidget(self.info)
        self.table = SegmentTable()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        right.addWidget(self.table, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(_t("Übernehmen"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        right.addWidget(bb)
        lay.addLayout(right, 1)
        self.env = None
        self.segs, self.gap_value = [], 0.0
        self.axis.currentIndexChanged.connect(self._load)
        for w in (self.flip, self.cut):
            w.toggled.connect(self._update)
        for w in (self.gap, self.tol, self.fill):
            w.valueChanged.connect(self._update)
        self.itf.currentIndexChanged.connect(self._update)
        self._load()

    def _load(self):
        try:
            self.env = self.hi.load(self.path, self.axis.currentData())
            self._update()
        except Exception as ex:  # Datei nicht lesbar, SolidCraft fehlt …
            self.env = None
            self.info.setText(_t("Nicht lesbar: {0}").format(ex))
            self.view.set_data([])

    def _itf(self):
        """(Schlüssel, Länge ab Bezugslinie, Lage der Flanschoberkante ab Bezugslinie) der gewählten Vorlage."""
        k = self.itf.currentData() or ""
        it = self.db.interfaces.get(k, {})
        segs = it.get("SEGMENTS", []) or []
        gap = float(it.get("GAP", 0.0) or 0.0)
        total = gap + sum(float(x.get("H", 0)) for x in segs)
        z, ztop, dmax = gap, gap, -1.0
        for x in segs:
            if float(x.get("D", 0)) > dmax:
                dmax, ztop = float(x.get("D", 0)), z
            z += float(x.get("H", 0))
        return k, total, ztop

    def _update(self):
        if self.env is None:
            return
        known = self.env.gauge is not None and not self.flip.isChecked()
        for w in (self.cut, self.gap):
            w.setEnabled(not known)
        key, itf_len, itf_top = self._itf()
        if known:
            skip = itf_len
        else:
            skip = max(itf_len - itf_top, 0.0) if key else 0.0
        self.segs, self.gap_value = self.env.segments(
            self.flip.isChecked() or None, self.cut.isChecked(), self.gap.value(), self.tol.value(),
            skip=skip, fill=self.fill.value(), merge_d=max(0.5, 5 * self.tol.value()))
        h = new_holder("", SEGMENTS=self.segs, GAP=self.gap_value, INTERFACE=key)
        st = self.db.stack(h)
        # ganze Hülle der Datei grau dahinter, in derselben Lage zur Bezugslinie
        step_ = 1
        if known:
            r, _sg = self.env.from_gauge()
            z0 = 0.0
        else:
            r, _p0, _s = self.env.oriented(self.flip.isChecked() or None)
            k = self.env.taper_cut(r) if self.cut.isChecked() else 0
            r = r[k:]
            z0 = -itf_top if key else -self.gap.value()
        step_ = max(1, len(r) // 400)
        extra = [(z0 - i * self.hi.BIN, float(r[i])) for i in range(0, len(r), step_)]
        self.view.set_data(st, extra=extra)
        self.table.set_segments(self.segs)
        msg = [_t("{0} Segmente, Länge {1} mm, Achse {2}").format(len(self.segs), _f(-st[-1]["z1"]) if st else 0,
                                                                  self.env.axis.upper())]
        msg += list(self.env.warnings)
        self.info.setText("\n".join(msg))

    def holder(self) -> dict:
        return new_holder("", NAME=self.name.text().strip(), INTERFACE=self.itf.currentData() or "",
                          GAP=self.gap_value, SEGMENTS=copy.deepcopy(self.segs),
                          SOURCE=self.env.source if self.env else "")


# ============================================================================ Schnittstellen
class InterfaceDialog(QDialog):
    """Schnittstellen-Vorlagen (SK40, HSK-A63 …) prüfen und anpassen – gespeichert in der Datenbank."""

    def __init__(self, parent, db: HolderDB, key: str = ""):
        super().__init__(parent)
        self.db = db
        self.work = copy.deepcopy(db.interfaces)
        self.touched: set[str] = set()
        self.setWindowTitle(_t("Schnittstellen"))
        self.resize(720, 520)
        lay = QHBoxLayout(self)
        left = QVBoxLayout()
        top = QFormLayout()
        self.combo = QComboBox()
        top.addRow(_t("Schnittstelle"), self.combo)
        self.name = QLineEdit()
        top.addRow(_t("Bezeichnung"), self.name)
        self.gap = QDoubleSpinBox()
        self.gap.setRange(0, 500)
        self.gap.setDecimals(3)
        self.gap.setSuffix(" mm")
        top.addRow(_t("Abstand Bezugslinie → Flansch"), self.gap)
        left.addLayout(top)
        note = QLabel(_t("Vorgaben sind Richtwerte – einmal am eigenen Halter bzw. mit den Herstellerdaten prüfen. "
                         "Beschrieben wird nur der Teil unter der Bezugslinie (Flansch, Bund); der Kegel steckt in "
                         "der Spindel."))
        note.setWordWrap(True)
        note.setStyleSheet("color: gray")
        left.addWidget(note)
        self.table = SegmentTable()
        left.addWidget(self.table, 1)
        row = QHBoxLayout()
        for text, fn in ((_t("Zeile +"), self.table.add_row), (_t("Zeile −"), self.table.del_row),
                         (_t("Neue Schnittstelle…"), self._new), (_t("Richtwerte"), self._reset)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        left.addLayout(row)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        left.addWidget(bb)
        lay.addLayout(left, 3)
        self.view = HolderView()
        lay.addWidget(self.view, 2)
        self._cur = None
        self._fill_combo(key)
        self.combo.currentIndexChanged.connect(self._show)
        self.table.edited.connect(self._preview)
        self.gap.valueChanged.connect(self._preview)
        self._show()

    def _fill_combo(self, select=""):
        self.combo.blockSignals(True)
        self.combo.clear()
        for k, v in self.work.items():
            if k:
                self.combo.addItem(f"{k} – {v.get('NAME', k)}", k)
        self.combo.setCurrentIndex(max(0, self.combo.findData(select or "SK40")))
        self.combo.blockSignals(False)

    def _store(self):
        if self._cur is None:
            return
        try:
            segs = self.table.segments()
        except ValueError as ex:
            QMessageBox.warning(self, _t("Schnittstellen"), str(ex))
            return
        old = self.work.get(self._cur, {})
        new = {"NAME": self.name.text().strip() or self._cur, "GAP": self.gap.value(), "SEGMENTS": segs}
        if new != {"NAME": old.get("NAME"), "GAP": old.get("GAP", 0.0), "SEGMENTS": old.get("SEGMENTS", [])}:
            self.work[self._cur] = new
            self.touched.add(self._cur)

    def _show(self):
        self._store()
        k = self.combo.currentData()
        self._cur = k
        it = self.work.get(k, {})
        self.name.setText(it.get("NAME", k or ""))
        self.gap.blockSignals(True)
        self.gap.setValue(float(it.get("GAP", 0.0)))
        self.gap.blockSignals(False)
        self.table.set_segments(it.get("SEGMENTS", []))
        self._preview()

    def _preview(self):
        try:
            segs = self.table.segments()
        except ValueError:
            return
        tmp = HolderDB(None)
        tmp.interfaces = {"X": {"GAP": self.gap.value(), "SEGMENTS": segs}}
        self.view.set_data(tmp.stack(new_holder("", INTERFACE="X")))

    def _new(self):
        key, ok = QInputDialog.getText(self, _t("Neue Schnittstelle"), _t("Kurzname (z. B. SK40-Sonder):"))
        key = (key or "").strip()
        if ok and key:
            self._store()
            self.work.setdefault(key, {"NAME": key, "GAP": 0.0, "SEGMENTS": []})
            self.touched.add(key)
            self._fill_combo(key)
            self._cur = None
            self._show()

    def _reset(self):
        from ..holderdb import INTERFACES

        k = self._cur
        if k in INTERFACES:
            self.work[k] = copy.deepcopy(INTERFACES[k])
            self.touched.add(k)
            self._cur = None
            self._show()

    def _ok(self):
        self._store()
        for k in self.touched:
            v = self.work[k]
            self.db.set_interface(k, v.get("NAME", k), v.get("GAP", 0.0), v.get("SEGMENTS", []))
        self.accept()


# ============================================================================ Arbeitsbereich
class HolderWS(Workspace):
    title = _t("Halter")
    key = "holders"
    changed = pyqtSignal()

    def __init__(self, ctrl):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.dirty = False
        self._loading = False
        self.current = None
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(4, 4, 4, 4)
        split = QSplitter()
        # Liste
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit()
        self.search.setPlaceholderText(_t("Suchen: Kennung, Name, Schnittstelle …"))
        self.search.textChanged.connect(lambda _x: self.fill())
        ll.addWidget(self.search)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([_t("Kennung"), _t("Name"), _t("Schnittstelle"), _t("Länge"), "Ø max"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.currentCellChanged.connect(lambda r, *_: self.show_holder(self._row_id(r)))
        ll.addWidget(self.table, 1)
        split.addWidget(left)
        # Formular
        mid = QWidget()
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(0, 0, 0, 0)
        self.form_title = QLabel()
        self.form_title.setStyleSheet("font-weight: bold")
        ml.addWidget(self.form_title)
        form = QFormLayout()
        self.e_name = QLineEdit()
        self.e_itf = QComboBox()
        self.e_gap = QLineEdit()
        self.e_gap.setPlaceholderText("0")
        self.e_mfr = QLineEdit()
        self.e_order = QLineEdit()
        self.e_doc = QLineEdit()
        self.l_itf = QLabel()
        self.l_itf.setStyleSheet("color: gray")
        self.l_src = QLabel()
        self.l_src.setStyleSheet("color: gray")
        itf_row = QHBoxLayout()
        itf_row.addWidget(self.e_itf, 1)
        b = QPushButton(_t("Schnittstellen…"))
        b.clicked.connect(self.edit_interfaces)
        itf_row.addWidget(b)
        form.addRow(_t("Name"), self.e_name)
        form.addRow(_t("Schnittstelle"), itf_row)
        form.addRow("", self.l_itf)
        form.addRow(_t("Zusätzlicher Abstand oben (mm)"), self.e_gap)
        form.addRow(_t("Hersteller"), self.e_mfr)
        form.addRow(_t("Bestellnummer"), self.e_order)
        form.addRow(_t("Kommentar"), self.e_doc)
        form.addRow(_t("Quelle"), self.l_src)
        ml.addLayout(form)
        ml.addWidget(QLabel(_t("Segmente unter der Schnittstelle, von oben nach unten:")))
        self.seg = SegmentTable()
        ml.addWidget(self.seg, 1)
        row = QHBoxLayout()
        for text, fn in ((_t("Zeile +"), self.seg.add_row), (_t("Zeile −"), self.seg.del_row),
                         ("↑", lambda: self.seg.move(-1)), ("↓", lambda: self.seg.move(1))):
            bt = QPushButton(text)
            bt.clicked.connect(fn)
            row.addWidget(bt)
        ml.addLayout(row)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("color: #c07000")
        ml.addWidget(self.hint)
        split.addWidget(mid)
        self.view = HolderView()
        split.addWidget(self.view)
        split.setSizes([300, 480, 380])
        split.setStretchFactor(1, 1)
        lay.addWidget(split, 1)
        for w in (self.e_name, self.e_gap, self.e_mfr, self.e_order, self.e_doc):
            w.editingFinished.connect(self._edited)
        self.e_itf.currentIndexChanged.connect(lambda _i: self._edited())
        self.seg.edited.connect(self._edited)
        self._fill_interfaces()
        self.fill()

    # ------------------------------------------------------------ Daten
    @property
    def db(self) -> HolderDB:
        return self.ctrl.holderdb

    def _fill_interfaces(self, select=None):
        self._loading = True
        cur = select if select is not None else self.e_itf.currentData()
        self.e_itf.clear()
        for k, v in self.db.interfaces.items():
            self.e_itf.addItem(_t(v.get("NAME", k)) if not k else f"{k} – {v.get('NAME', k)}", k)
        self.e_itf.setCurrentIndex(max(0, self.e_itf.findData(cur or "")))
        self._loading = False

    def _row_id(self, r):
        it = self.table.item(r, 0) if r >= 0 else None
        return it.data(Qt.UserRole) if it else None

    def fill(self, select=None):
        q = self.search.text().strip().lower()
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for hid, h in sorted(self.db.holders.items(), key=lambda kv: (len(kv[0]), kv[0])):
            if q and q not in f"{hid} {h.get('NAME', '')} {h.get('INTERFACE', '')}".lower():
                continue
            r = self.table.rowCount()
            self.table.insertRow(r)
            vals = [hid, h.get("NAME", ""), h.get("INTERFACE", "") or "–", _f(self.db.length(h)),
                    _f(self.db.max_diameter(h))]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 0:
                    it.setData(Qt.UserRole, hid)
                if c >= 3:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, c, it)
        self.table.blockSignals(False)
        sel = select if select is not None else self.current
        for r in range(self.table.rowCount()):
            if self._row_id(r) == sel:
                self.table.setCurrentCell(r, 0)
                break
        else:
            if self.table.rowCount() and sel is None:
                self.table.setCurrentCell(0, 0)
            else:
                self.show_holder(None if sel not in self.db.holders else sel)

    def show_holder(self, hid):
        self.current = hid
        h = self.db.holders.get(hid) if hid else None
        self._loading = True
        for w in (self.e_name, self.e_itf, self.e_gap, self.e_mfr, self.e_order, self.e_doc, self.seg):
            w.setEnabled(h is not None)
        if h is None:
            self.form_title.setText(_t("Kein Halter gewählt"))
            for w in (self.e_name, self.e_gap, self.e_mfr, self.e_order, self.e_doc):
                w.setText("")
            self.seg.set_segments([])
            self.l_itf.setText("")
            self.l_src.setText("")
            self.view.set_data([])
            self.hint.setText("")
            self._loading = False
            return
        self.form_title.setText(f"{hid}  {h.get('NAME', '')}")
        self.e_name.setText(h.get("NAME", ""))
        self.e_itf.setCurrentIndex(max(0, self.e_itf.findData(h.get("INTERFACE", ""))))
        self.e_gap.setText(_f(h.get("GAP")) if h.get("GAP") else "")
        self.e_mfr.setText(h.get("MFR", ""))
        self.e_order.setText(h.get("ORDER", ""))
        self.e_doc.setText(h.get("DOC", ""))
        self.l_src.setText(h.get("SOURCE", "") or _t("von Hand"))
        self.seg.set_segments(h.get("SEGMENTS", []))
        self._loading = False
        self._preview(h)

    def _preview(self, h):
        itf = self.db.interfaces.get(h.get("INTERFACE", ""), {})
        parts = [f"Ø{_f(s['D'])}" + (f"→{_f(s['D2'])}" if s.get("D2") is not None else "") + f"×{_f(s['H'])}"
                 for s in itf.get("SEGMENTS", [])]
        self.l_itf.setText((_t("fest: ") + ", ".join(parts)) if parts else "")
        self.view.set_data(self.db.stack(h), tool=self._tool_for(h.get("ID")))
        self.hint.setText("\n".join(_t(m) for m in self.db.check(h)))

    def _tool_for(self, hid):
        """Erstes Werkzeug mit diesem Halter – für die Vorschau (L, R)."""
        db = getattr(self.ctrl, "tooldb", None)
        if db is None or not hid:
            return None
        for _t_, d in sorted(db.tools.items()):
            if d.get("HOLDER") == hid and float(d.get("L") or 0) > 0:
                return float(d["L"]), float(d.get("R") or 0)
        return None

    def _edited(self):
        if self._loading or self.current not in self.db.holders:
            return
        h = self.db.holders[self.current]
        try:
            segs = self.seg.segments()
            gap = _num(self.e_gap.text()) or 0.0
        except ValueError as ex:
            self.ctrl.notify("error", str(ex))
            return
        h.update(NAME=self.e_name.text().strip(), INTERFACE=self.e_itf.currentData() or "", GAP=max(gap, 0.0),
                 MFR=self.e_mfr.text().strip(), ORDER=self.e_order.text().strip(), DOC=self.e_doc.text().strip(),
                 SEGMENTS=segs)
        self._mark()
        self._preview(h)
        self.form_title.setText(f"{self.current}  {h.get('NAME', '')}")
        self._update_row(h)

    def _update_row(self, h):
        for r in range(self.table.rowCount()):
            if self._row_id(r) == h["ID"]:
                vals = [h["ID"], h.get("NAME", ""), h.get("INTERFACE", "") or "–", _f(self.db.length(h)),
                        _f(self.db.max_diameter(h))]
                for c, v in enumerate(vals):
                    self.table.item(r, c).setText(v)

    def _mark(self):
        self.dirty = True
        self.changed.emit()

    # ------------------------------------------------------------ Funktionen
    def new_holder(self, interface=None):
        itf = interface if interface is not None else (self.e_itf.currentData() or "SK40")
        h = self.db.add(new_holder("", NAME=_t("Neuer Halter"), INTERFACE=itf,
                                   SEGMENTS=[{"D": 40.0, "H": 30.0}]))
        self._mark()
        self.fill(h["ID"])
        self.e_name.setFocus()
        self.e_name.selectAll()
        return h

    def copy_holder(self):
        h = self.db.holders.get(self.current)
        if not h:
            return
        c = copy.deepcopy(h)
        c["ID"] = ""
        c["NAME"] = (h.get("NAME", "") + " " + _t("(Kopie)")).strip()
        c = self.db.add(c)
        self._mark()
        self.fill(c["ID"])

    def delete_holder(self):
        h = self.db.holders.get(self.current)
        if not h:
            return
        users = [t for t, d in (getattr(self.ctrl, "tooldb", None).tools.items() if getattr(self.ctrl, "tooldb", None)
                                 else []) if d.get("HOLDER") == h["ID"]]
        text = _t("Halter {0} „{1}“ löschen?").format(h["ID"], h.get("NAME", ""))
        if users:
            text += "\n" + _t("Benutzt von Werkzeug {0} – dort wird der Halter entfernt.").format(
                ", ".join(f"T{t}" for t in users))
        if QMessageBox.question(self, _t("Halter löschen"), text) != QMessageBox.Yes:
            return
        del self.db.holders[h["ID"]]
        for t in users:
            self.ctrl.tooldb.tools[t].pop("HOLDER", None)
        if users:
            try:
                self.ctrl.apply_tooldb(save=True)
            except OSError as ex:
                self.ctrl.notify("error", str(ex))
            self.ctrl.toolDbChanged.emit()
        self.current = None
        self._mark()
        self.fill()

    def import_file(self, path=None):
        from ..holderimport import SUFFIXES

        if not path:
            pats = " ".join("*" + s for s in SUFFIXES)
            path, _ = QFileDialog.getOpenFileName(self, _t("Halter importieren"), "",
                                                  _t("CAD-Dateien ({0});;Alle Dateien (*)").format(pats))
        if not path:
            return None
        dlg = ImportDialog(self, path, self.db)
        if dlg.exec_() != QDialog.Accepted or not dlg.segs:
            return None
        h = self.db.add(dlg.holder())
        self._mark()
        self.fill(h["ID"])
        return h

    def edit_interfaces(self):
        dlg = InterfaceDialog(self, self.db, self.e_itf.currentData() or "SK40")
        if dlg.exec_() == QDialog.Accepted and dlg.touched:
            self._fill_interfaces()
            self._mark()
            self.fill(self.current)

    def save(self):
        try:
            self.db.save()
        except OSError as ex:
            self.ctrl.notify("error", _t("Halter nicht gespeichert: {0}").format(ex))
            return False
        self.dirty = False
        if hasattr(self.ctrl, "holderDbChanged"):
            self.ctrl.holderDbChanged.emit()
        self.ctrl.notify("info", _t("Halter gespeichert"))
        return True

    def reload(self):
        try:
            if self.db.path and os.path.exists(self.db.path):
                self.db.load()
            else:
                self.db.holders.clear()
        except Exception as ex:
            self.ctrl.notify("error", str(ex))
        self.dirty = False
        self._fill_interfaces()
        self.fill()
