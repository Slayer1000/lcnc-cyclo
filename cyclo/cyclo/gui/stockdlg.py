"""Dialog „Rohteil aus Modell“: fester oder relativer Quader um das CAD-Modell, mit Vorschau."""

from __future__ import annotations

import json

from PyQt5.QtCore import QSettings, Qt, pyqtSignal
from PyQt5.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGridLayout,
                             QGroupBox, QLabel, QStackedWidget, QVBoxLayout, QWidget)

from ..cad import stock as ST
from ..i18n import N_, _t

POS_TEXT = {
    0: (("lo", N_("Versatz von links (−X)")), ("center", N_("Mitte")), ("hi", N_("Versatz von rechts (+X)")),
        ("origin", N_("Versatz vom Nullpunkt"))),
    1: (("lo", N_("Versatz von vorne (−Y)")), ("center", N_("Mitte")), ("hi", N_("Versatz von hinten (+Y)")),
        ("origin", N_("Versatz vom Nullpunkt"))),
    2: (("hi", N_("Versatz von oben (+Z)")), ("center", N_("Mitte")), ("lo", N_("Versatz von unten (−Z)")),
        ("origin", N_("Oberkante vom Nullpunkt"))),
}


def _spin(val=0.0, lo=-10000.0, hi=10000.0, suffix=" mm"):
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(3)
    s.setSuffix(suffix)
    s.setValue(val)
    return s


class StockDialog(QDialog):
    """Rohteil festlegen. preview(min, max) wird bei jeder Änderung gesendet."""
    preview = pyqtSignal(object, object)

    def __init__(self, lo, hi, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_t("Rohteil aus Modell"))
        self.lo, self.hi = tuple(lo), tuple(hi)
        self._settings = QSettings("LCNC-Cyclo", "lcnc-cyclo")
        try:
            spec = ST.from_dict(json.loads(self._settings.value("cad/stock", "{}") or "{}"))
        except (ValueError, TypeError):
            spec = ST.StockSpec()
        lay = QVBoxLayout(self)
        size = [h - l for l, h in zip(self.lo, self.hi)]
        info = QLabel(_t("Modell: {0} × {1} × {2} mm").format(*(f"{v:.3f}".rstrip("0").rstrip(".") for v in size)))
        lay.addWidget(info)
        top = QFormLayout()
        self.mode = QComboBox()
        self.mode.addItem(_t("Relative Quadergröße (Modell + Aufmaß)"), "relative")
        self.mode.addItem(_t("Quader mit fester Größe"), "fixed")
        top.addRow(_t("Modus"), self.mode)
        lay.addLayout(top)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack)

        # relativ
        rel = QWidget()
        rl = QFormLayout(rel)
        self.off_mode = QComboBox()
        self.off_mode.addItem(_t("Kein Aufmaß"), "none")
        self.off_mode.addItem(_t("Seitlich und oben/unten"), "sides")
        self.off_mode.addItem(_t("Jede Seite einzeln"), "each")
        rl.addRow(_t("Aufmaß"), self.off_mode)
        self.side, self.top_, self.bottom = _spin(spec.side, 0), _spin(spec.top, 0), _spin(spec.bottom, 0)
        self.sides_box = QWidget()
        sl = QFormLayout(self.sides_box)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addRow(_t("Seitlich (X/Y)"), self.side)
        sl.addRow(_t("Oben (+Z)"), self.top_)
        sl.addRow(_t("Unten (−Z)"), self.bottom)
        rl.addRow(self.sides_box)
        self.each_box = QWidget()
        el = QGridLayout(self.each_box)
        el.setContentsMargins(0, 0, 0, 0)
        self.each = []
        for i, t in enumerate(("−X", "+X", "−Y", "+Y", "−Z", "+Z")):
            s = _spin(spec.each[i] if i < len(spec.each) else 0.0, 0)
            el.addWidget(QLabel(t), i // 2, (i % 2) * 2)
            el.addWidget(s, i // 2, (i % 2) * 2 + 1)
            self.each.append(s)
        rl.addRow(self.each_box)
        self.stack.addWidget(rel)

        # fest
        fix = QWidget()
        fl = QVBoxLayout(fix)
        fl.setContentsMargins(0, 0, 0, 0)
        g1 = QGroupBox(_t("Größe"))
        g1l = QFormLayout(g1)
        default_size = [max(v, 1.0) for v in size]
        sz = spec.size if spec.mode == "fixed" else default_size
        self.size = [_spin(sz[i], 0.001, 100000) for i in range(3)]
        for t, s in zip((_t("Breite (X)"), _t("Tiefe (Y)"), _t("Höhe (Z)")), self.size):
            g1l.addRow(t, s)
        fl.addWidget(g1)
        g2 = QGroupBox(_t("Lage zum Modell"))
        g2l = QGridLayout(g2)
        self.pos, self.pos_off = [], []
        for a in range(3):
            cb = QComboBox()
            for k, t in POS_TEXT[a]:
                cb.addItem(_t(t), k)
            i = cb.findData(spec.pos[a] if a < len(spec.pos) else "center")
            cb.setCurrentIndex(max(i, 0))
            s = _spin(spec.pos_offset[a] if a < len(spec.pos_offset) else 0.0)
            g2l.addWidget(QLabel("XYZ"[a]), a, 0)
            g2l.addWidget(cb, a, 1)
            g2l.addWidget(s, a, 2)
            self.pos.append(cb)
            self.pos_off.append(s)
        fl.addWidget(g2)
        self.stack.addWidget(fix)

        bot = QFormLayout()
        self.round_to = QComboBox()
        for v, t in ((0.0, _t("nicht runden")), (0.5, "0,5 mm"), (1.0, "1 mm"), (5.0, "5 mm"), (10.0, "10 mm")):
            self.round_to.addItem(t, v)
        self.round_to.setCurrentIndex(max(self.round_to.findData(float(spec.round_to)), 0))
        self.round_to.setToolTip(_t("Rohteilgröße auf das Inkrement aufrunden – in X/Y je zur Hälfte auf beide "
                                    "Seiten, in Z nach unten (die Oberkante bleibt)"))
        bot.addRow(_t("Aufrunden auf"), self.round_to)
        lay.addLayout(bot)
        self.result_lbl = QLabel()
        self.result_lbl.setTextFormat(Qt.PlainText)
        lay.addWidget(self.result_lbl)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(_t("BLK FORM setzen"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        self.ok_btn = bb.button(QDialogButtonBox.Ok)
        lay.addWidget(bb)

        self.mode.setCurrentIndex(max(self.mode.findData(spec.mode), 0))
        self.off_mode.setCurrentIndex(max(self.off_mode.findData(spec.offset_mode), 0))
        for w in [self.mode, self.off_mode, self.round_to, *self.pos]:
            w.currentIndexChanged.connect(lambda _i: self._update())
        for w in [self.side, self.top_, self.bottom, *self.each, *self.size, *self.pos_off]:
            w.valueChanged.connect(lambda _v: self._update())
        self._update()

    def spec(self) -> ST.StockSpec:
        return ST.StockSpec(
            mode=self.mode.currentData(), offset_mode=self.off_mode.currentData(),
            side=self.side.value(), top=self.top_.value(), bottom=self.bottom.value(),
            each=tuple(s.value() for s in self.each),
            size=tuple(s.value() for s in self.size), pos=tuple(c.currentData() for c in self.pos),
            pos_offset=tuple(s.value() for s in self.pos_off), round_to=float(self.round_to.currentData()))

    def result_box(self):
        return ST.compute(self.lo, self.hi, self.spec())

    def _update(self):
        fixed = self.mode.currentData() == "fixed"
        cur = 1 if fixed else 0
        if self.stack.currentIndex() != cur or not getattr(self, "_sized", False):
            from PyQt5.QtWidgets import QSizePolicy

            for i in range(self.stack.count()):  # nur die sichtbare Seite bestimmt die Höhe
                self.stack.widget(i).setSizePolicy(QSizePolicy.Preferred,
                                                   QSizePolicy.Preferred if i == cur else QSizePolicy.Ignored)
            self.stack.setCurrentIndex(cur)
            self._sized = True
            self.adjustSize()
        om = self.off_mode.currentData()
        self.sides_box.setVisible(om == "sides")
        self.each_box.setVisible(om == "each")
        mn, mx = self.result_box()
        fmt = lambda v: f"{v:+.3f}".rstrip("0").rstrip(".")  # noqa: E731
        txt = _t("Rohteil: X {0} … {1}   Y {2} … {3}   Z {4} … {5}").format(
            fmt(mn[0]), fmt(mx[0]), fmt(mn[1]), fmt(mx[1]), fmt(mn[2]), fmt(mx[2]))
        if not ST.covers_model(mn, mx, self.lo, self.hi):
            txt += "\n" + _t("Achtung: Das Modell ragt aus dem Rohteil heraus.")
        self.result_lbl.setText(txt)
        self.preview.emit(mn, mx)

    def accept(self):
        self._settings.setValue("cad/stock", json.dumps(ST.to_dict(self.spec())))
        super().accept()
