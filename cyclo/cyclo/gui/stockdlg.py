"""Dialog „Rohteil aus Modell“: Quader, Zylinder oder Rohr (fest oder relativ) um das CAD-Modell, mit Vorschau."""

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
    """Rohteil festlegen. preview(rohteil) wird bei jeder Änderung gesendet (dict wie die Übersetzung)."""
    preview = pyqtSignal(object)

    def __init__(self, lo, hi, parent=None, verts=None):
        super().__init__(parent)
        self.setWindowTitle(_t("Rohteil aus Modell"))
        self.lo, self.hi = tuple(lo), tuple(hi)
        self.verts = verts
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
        self.mode.addItem(_t("Relative Zylindergröße"), "cyl_rel")
        self.mode.addItem(_t("Zylinder mit fester Größe"), "cyl_fixed")
        self.mode.addItem(_t("Rohr mit relativer Größe"), "tube_rel")
        self.mode.addItem(_t("Rohr mit fester Größe"), "tube_fixed")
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

        # Zylinder / Rohr
        cyl = QWidget()
        cl = QFormLayout(cyl)
        self.rot = QComboBox()
        self.rot.addItem(_t("Z – stehend"), "Z")
        self.rot.addItem(_t("X – liegend"), "X")
        self.rot.addItem(_t("Y – liegend"), "Y")
        self.rot.setCurrentIndex(max(self.rot.findData(spec.rot), 0))
        cl.addRow(_t("Achse"), self.rot)
        self.diam = _spin(spec.diameter, 0.001, 100000)
        self.inner = _spin(spec.inner, 0, 100000)
        self.length = _spin(spec.length, 0.001, 100000)
        self.cyl_pos = QComboBox()
        for k, t in (("hi", N_("bündig oben/hinten")), ("center", N_("Mitte")), ("lo", N_("bündig unten/vorne"))):
            self.cyl_pos.addItem(_t(t), k)
        self.cyl_pos.setCurrentIndex(max(self.cyl_pos.findData(spec.cyl_pos), 0))
        self.cyl_off = _spin(spec.cyl_pos_offset)
        self.radial = _spin(spec.radial, 0)
        self.end_hi = _spin(spec.end_hi, 0)
        self.end_lo = _spin(spec.end_lo, 0)
        self.cyl_rows = {}
        for key, label, w in (("diam", _t("Durchmesser"), self.diam), ("inner", _t("Innendurchmesser"), self.inner),
                              ("length", _t("Länge"), self.length), ("pos", _t("Lage entlang der Achse"), self.cyl_pos),
                              ("off", _t("Versatz"), self.cyl_off), ("radial", _t("Aufmaß radial"), self.radial),
                              ("end_hi", _t("Aufmaß oben/hinten"), self.end_hi),
                              ("end_lo", _t("Aufmaß unten/vorne"), self.end_lo)):
            lab = QLabel(label)
            cl.addRow(lab, w)
            self.cyl_rows[key] = (lab, w)
        if spec.mode not in ("cyl_fixed", "tube_fixed"):  # Vorschlag aus dem Modell
            self._suggest_cylinder()
        self.stack.addWidget(cyl)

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
        for w in [self.mode, self.off_mode, self.round_to, *self.pos, self.rot, self.cyl_pos]:
            w.currentIndexChanged.connect(lambda _i: self._update())
        self.rot.currentIndexChanged.connect(lambda _i: self._suggest_cylinder())
        for w in [self.side, self.top_, self.bottom, *self.each, *self.size, *self.pos_off,
                  self.diam, self.inner, self.length, self.cyl_off, self.radial, self.end_hi, self.end_lo]:
            w.valueChanged.connect(lambda _v: self._update())
        self._update()

    def _suggest_cylinder(self):
        """Feste Größe vorbelegen: kleinster umschließender Zylinder um das Modell."""
        st = ST.compute_shape(self.lo, self.hi, ST.StockSpec(mode="tube_rel", rot=self.rot.currentData()),
                              self.verts)
        ax = "XYZ".index(st["rot"])
        for w, v in ((self.diam, 2 * st["r"]), (self.inner, 2 * st["ri"]),
                     (self.length, st["max"][ax] - st["min"][ax])):
            w.blockSignals(True)
            w.setValue(round(v, 3))
            w.blockSignals(False)

    def spec(self) -> ST.StockSpec:
        return ST.StockSpec(
            mode=self.mode.currentData(), offset_mode=self.off_mode.currentData(),
            side=self.side.value(), top=self.top_.value(), bottom=self.bottom.value(),
            each=tuple(s.value() for s in self.each),
            size=tuple(s.value() for s in self.size), pos=tuple(c.currentData() for c in self.pos),
            pos_offset=tuple(s.value() for s in self.pos_off), round_to=float(self.round_to.currentData()),
            rot=self.rot.currentData(), diameter=self.diam.value(), inner=self.inner.value(),
            length=self.length.value(), cyl_pos=self.cyl_pos.currentData(), cyl_pos_offset=self.cyl_off.value(),
            radial=self.radial.value(), end_hi=self.end_hi.value(), end_lo=self.end_lo.value())

    def result(self) -> dict:
        return ST.compute_shape(self.lo, self.hi, self.spec(), self.verts)

    def result_box(self):
        st = self.result()
        return st["min"], st["max"]

    def _update(self):
        mode = self.mode.currentData()
        cur = {"relative": 0, "fixed": 1}.get(mode, 2)
        if cur == 2:
            fixed_c, tube = mode.endswith("_fixed"), mode.startswith("tube")
            vis = {"diam": fixed_c, "inner": fixed_c and tube, "length": fixed_c, "pos": fixed_c, "off": fixed_c,
                   "radial": not fixed_c, "end_hi": not fixed_c, "end_lo": not fixed_c}
            for k, (lab, w) in self.cyl_rows.items():
                lab.setVisible(vis[k])
                w.setVisible(vis[k])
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
        st = self.result()
        mn, mx = st["min"], st["max"]
        fmt = lambda v: f"{v:+.3f}".rstrip("0").rstrip(".")  # noqa: E731
        txt = "  ".join(ST.blk_form_lines(st)) if st.get("shape") == "cylinder" else \
            _t("Rohteil: X {0} … {1}   Y {2} … {3}   Z {4} … {5}").format(
                fmt(mn[0]), fmt(mx[0]), fmt(mn[1]), fmt(mx[1]), fmt(mn[2]), fmt(mx[2]))
        if not ST.covers(st, self.lo, self.hi, self.verts):
            txt += "\n" + _t("Achtung: Das Modell ragt aus dem Rohteil heraus.")
        self.result_lbl.setText(txt)
        self.preview.emit(st)

    def accept(self):
        self._settings.setValue("cad/stock", json.dumps(ST.to_dict(self.spec())))
        super().accept()
