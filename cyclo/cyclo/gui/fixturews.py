"""Tabellen → Spannmittel: Schraubstöcke (Grundkörper + Backensätze), Vorrichtungen, Aufspannung."""

from __future__ import annotations

import copy
import math
import os

import numpy as np
from PyQt5.QtCore import QPointF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton, QSlider, QSplitter,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .. import fixtureimport as fi
from ..fixturedb import KINDS, FixtureDB, _tris_in, bbox, new_fixture
from ..i18n import N_, _t
from .frame import Workspace

COLORS = {"base": (0.35, 0.45, 0.62), "fixed": (0.45, 0.55, 0.72), "loose": (0.62, 0.68, 0.82),
          "stock": (0.80, 0.70, 0.45), "ignore": (0.75, 0.75, 0.75)}
ROLES = (("base", N_("Grundkörper")), ("fixed", N_("fester Backen")), ("loose", N_("loser Backen")),
         ("ignore", N_("weglassen")))


def _f(v) -> str:
    return "" if v is None else f"{float(v):.3f}".rstrip("0").rstrip(".")


# ============================================================================ Vorschau
class MeshView(QWidget):
    """Körper schräg von oben, schattiert; Achskreuz im Ursprung (Spannmittel-System)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(260, 220)
        self.bodies: list[tuple[np.ndarray, tuple]] = []
        self.axes = True
        self.az, self.el = 35.0, 28.0
        self._drag = None
        self.note = ""

    def set_bodies(self, bodies, note=""):
        self.bodies = [(np.asarray(t, float).reshape(-1, 3, 3), c) for t, c in bodies if len(t)]
        self.note = note
        self.update()

    def mousePressEvent(self, e):
        self._drag = (e.pos(), self.az, self.el)

    def mouseMoveEvent(self, e):
        if self._drag:
            p, az, el = self._drag
            d = e.pos() - p
            self.az, self.el = az + d.x() * 0.4, max(-89.0, min(89.0, el + d.y() * 0.4))
            self.update()

    def mouseReleaseEvent(self, _e):
        self._drag = None

    def _proj(self, P):
        a, e = math.radians(self.az), math.radians(self.el)
        x = P[..., 0] * math.cos(a) - P[..., 1] * math.sin(a)
        y1 = P[..., 0] * math.sin(a) + P[..., 1] * math.cos(a)
        y = P[..., 2] * math.cos(e) + y1 * math.sin(e)
        depth = y1 * math.cos(e) - P[..., 2] * math.sin(e)
        return x, -y, depth

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        if not self.bodies:
            p.setPen(self.palette().windowText().color())
            p.drawText(self.rect(), Qt.AlignCenter, self.note or _t("Keine Körper"))
            return
        allp = np.vstack([t.reshape(-1, 3) for t, _ in self.bodies] + [np.zeros((1, 3))])
        X, Y, _d = self._proj(allp)
        sx, sy = X.max() - X.min(), Y.max() - Y.min()
        sc = 0.88 * min(w / max(sx, 1e-6), h / max(sy, 1e-6))
        ox, oy = w / 2 - sc * (X.max() + X.min()) / 2, h / 2 - sc * (Y.max() + Y.min()) / 2
        light = np.array((-0.3, -0.5, 0.8))
        light /= np.linalg.norm(light)
        a, e = math.radians(self.az), math.radians(self.el)
        away = np.array((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e)))
        items = []
        for t, col in self.bodies:
            x, y, d = self._proj(t)
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            ln = np.linalg.norm(n, axis=1)
            sh = 0.55 + 0.45 * np.abs((n @ light) / np.where(ln > 0, ln, 1))
            front = (n @ away) < 0          # Rückseiten weglassen (Normalen zeigen nach außen)
            if front.sum() < 0.2 * len(t):  # Netz mit unklarer Orientierung: alles zeichnen
                front[:] = True
            dm = d.mean(axis=1)
            for k in np.flatnonzero(front):
                items.append((dm[k], x[k], y[k], col, sh[k]))
        items.sort(key=lambda it: -it[0])
        p.setPen(Qt.NoPen)
        for _dm, x, y, col, sh in items:
            p.setBrush(QColor(int(255 * col[0] * sh), int(255 * col[1] * sh), int(255 * col[2] * sh)))
            p.drawPolygon(QPolygonF([QPointF(ox + sc * x[i], oy + sc * y[i]) for i in range(3)]))
        if self.axes:
            L = 0.25 * max(sx, sy)
            for v, c, lab in (((L, 0, 0), QColor(200, 60, 60), "X"), ((0, L, 0), QColor(50, 160, 60), "Y"),
                              ((0, 0, L), QColor(60, 90, 220), "Z")):
                x, y, _ = self._proj(np.array([[0.0, 0.0, 0.0], v]))
                p.setPen(QPen(c, 2))
                p.drawLine(QPointF(ox + sc * x[0], oy + sc * y[0]), QPointF(ox + sc * x[1], oy + sc * y[1]))
                p.drawText(QPointF(ox + sc * x[1] + 3, oy + sc * y[1] - 3), lab)
        if self.note:
            p.setPen(self.palette().windowText().color())
            p.drawText(6, h - 6, self.note)
        p.end()


# ============================================================================ Import
class FixtureImportDialog(QDialog):
    """STEP/STL einlesen, Körpern Rollen geben, Bezugssystem bestimmen."""

    def __init__(self, parent, path, jaws_only=False):
        super().__init__(parent)
        self.path, self.jaws_only = path, jaws_only
        self.setWindowTitle(_t("Spannmittel importieren – {0}").format(os.path.basename(path)))
        self.resize(1000, 640)
        lay = QHBoxLayout(self)
        self.view = MeshView()
        lay.addWidget(self.view, 3)
        right = QVBoxLayout()
        form = QFormLayout()
        self.name = QLineEdit(os.path.splitext(os.path.basename(path))[0].replace("_", " "))
        form.addRow(_t("Name"), self.name)
        self.kind = QComboBox()
        for k, v in KINDS.items():
            self.kind.addItem(_t(v), k)
        if not jaws_only:
            form.addRow(_t("Art"), self.kind)
        self.up = QComboBox()
        for k in fi.UPS:
            self.up.addItem(k, k)
        form.addRow(_t("Oben im Modell"), self.up)
        self.dir = QComboBox()
        self.dir.addItem(_t("automatisch (vom festen zum losen Backen)"), "")
        for k in ("+X", "-X", "+Y", "-Y"):
            self.dir.addItem(k, k)
        form.addRow(_t("Öffnungsrichtung"), self.dir)
        self.maxopen = QDoubleSpinBox()
        self.maxopen.setRange(0, 2000)
        self.maxopen.setDecimals(1)
        self.maxopen.setSuffix(" mm")
        if not jaws_only:
            form.addRow(_t("Größte Öffnung"), self.maxopen)
        self.step = QDoubleSpinBox()
        self.step.setRange(0, 500)
        self.step.setDecimals(2)
        self.step.setSuffix(" mm")
        self.step.setToolTip(_t("Höhe der Auflage/Stufe über der Backenunterkante (Stufenbacken); "
                                "0 = Werkstück liegt auf dem Grundkörper bzw. auf Parallelunterlagen"))
        form.addRow(_t("Spannstufe der Backen"), self.step)
        right.addLayout(form)
        right.addWidget(QLabel(_t("Körper in der Datei:")))
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([_t("Körper"), _t("Rolle")])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().hide()
        right.addWidget(self.table, 1)
        self.info = QLabel()
        self.info.setWordWrap(True)
        right.addWidget(self.info)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(_t("Übernehmen"))
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        self.ok_btn = bb.button(QDialogButtonBox.Ok)
        right.addWidget(bb)
        lay.addLayout(right, 2)
        self.bodies = []
        self.result = None
        try:
            self.bodies = fi.load_bodies(path)
        except Exception as ex:   # Datei nicht lesbar
            self.info.setText(_t("Nicht lesbar: {0}").format(ex))
        self.combos = []
        for name, _tris in self.bodies:
            r = self.table.rowCount()
            self.table.insertRow(r)
            it = QTableWidgetItem(name)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(r, 0, it)
            cb = QComboBox()
            for k, t in ROLES:
                if jaws_only and k == "base":
                    continue
                cb.addItem(_t(t), k)
            role = fi.guess_role(name)
            if jaws_only and role == "base":
                role = "fixed"
            cb.setCurrentIndex(max(0, cb.findData(role)))
            cb.currentIndexChanged.connect(self._update)
            self.table.setCellWidget(r, 1, cb)
            self.combos.append(cb)
        for w in (self.up, self.dir, self.kind):
            w.currentIndexChanged.connect(self._update)
        self._update(first=True)

    def _roles(self):
        out = {"base": [], "fixed": [], "loose": []}
        for (name, t), cb in zip(self.bodies, self.combos):
            if cb.currentData() in out:
                out[cb.currentData()].append(t)
        return {k: (np.concatenate(v) if v else None) for k, v in out.items()}

    def _update(self, *_a, first=False):
        self.result = None
        if not self.bodies:
            self.ok_btn.setEnabled(False)
            return
        r = self._roles()
        up = fi.UPS[self.up.currentData()]
        kind = self.kind.currentData() if not self.jaws_only else "vise"
        try:
            if kind == "vise" or self.jaws_only:
                if r["fixed"] is None:
                    raise fi.FixtureImportError(_t("Fester Backen fehlt (Rolle zuweisen)"))
                dsel = self.dir.currentData()
                opening = None
                if dsel:
                    opening = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0)}[dsel]
                R, o = fi.frame_from_jaws(r["fixed"], r["loose"], up, opening)
                fixed = fi.to_frame(r["fixed"], R, o)
                loose, y0 = fi.close_loose(fi.to_frame(r["loose"], R, o)) if r["loose"] is not None else (None, 0.0)
            else:   # Vorrichtung: Ursprung oben mittig auf dem Grundkörper
                z = np.asarray(up, float)
                x = np.array((1.0, 0, 0)) if abs(z[0]) < 0.9 else np.array((0, 1.0, 0))
                x = x - (x @ z) * z
                x /= np.linalg.norm(x)
                R = np.stack([x, np.cross(z, x), z])
                allv = np.concatenate([t for t in r.values() if t is not None]) @ R.T
                lo, hi = bbox(allv)
                o = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2]]) @ R
                fixed = fi.to_frame(r["fixed"], R, o) if r["fixed"] is not None else None
                loose, y0 = None, 0.0
            base = fi.to_frame(r["base"], R, o) if r["base"] is not None else None
        except fi.FixtureImportError as ex:
            self.info.setText(str(ex))
            self.view.set_bodies([])
            self.ok_btn.setEnabled(False)
            return
        if first and base is not None and loose is not None and self.maxopen.value() == 0:
            lo, hi = bbox(base)
            lt = bbox(loose)
            self.maxopen.setValue(round(max(0.0, hi[1] - (lt[1][1] - lt[0][1])), 0))
        shown_open = max(y0, 0.0)
        bodies = []
        if base is not None:
            bodies.append((base, COLORS["base"]))
        if fixed is not None:
            bodies.append((fixed, COLORS["fixed"]))
        if loose is not None:
            bodies.append((loose + np.array([0.0, shown_open, 0.0]), COLORS["loose"]))
        self.view.set_bodies(bodies)
        msg = []
        if loose is not None:
            msg.append(_t("Öffnung in der Datei: {0} mm – gespeichert wird geschlossen, die Simulation öffnet "
                          "auf Rohteilbreite.").format(_f(round(y0, 2))))
        msg.append(_t("Ursprung: Spannfläche fester Backen, Mitte, Auflage. Y = Öffnungsrichtung, Z = oben.")
                   if (kind == "vise" or self.jaws_only) else _t("Ursprung: Oberseite Mitte."))
        self.info.setText("\n".join(msg))
        self.result = {"base": base, "fixed": fixed, "loose": loose, "kind": kind}
        self.ok_btn.setEnabled(True)

    def _ok(self):
        if self.result is None:
            return
        self.accept()

    def fixture(self) -> dict:
        r = self.result
        fx = new_fixture(self.name.text().strip() or _t("Spannmittel"), r["kind"],
                         r["base"] if r["base"] is not None else np.zeros((0, 3, 3)), self.maxopen.value())
        fx["SOURCE"] = os.path.basename(self.path)
        if r["fixed"] is not None or r["loose"] is not None:
            FixtureDB.add_jawset(fx, _t("Standard"), r["fixed"], r["loose"], self.step.value())
        return fx


# ============================================================================ Arbeitsbereich
class FixtureWS(Workspace):
    title = _t("Spannmittel")
    key = "fixtures"
    changed = pyqtSignal()

    def __init__(self, ctrl):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.dirty = False
        self._loading = False
        self.current = None
        if hasattr(ctrl, "clampProbed"):
            ctrl.clampProbed.connect(self._probed)
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(4, 4, 4, 4)
        split = QSplitter()
        # Liste
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([_t("Kennung"), _t("Name"), _t("Art"), _t("Backensätze")])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.currentCellChanged.connect(lambda r, *_: self.show_fixture(self._row_id(r)))
        split.addWidget(self.table)
        # Formular
        mid = QWidget()
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(0, 0, 0, 0)
        self.form_title = QLabel()
        self.form_title.setStyleSheet("font-weight: bold")
        ml.addWidget(self.form_title)
        form = QFormLayout()
        self.e_name = QLineEdit()
        self.e_kind = QComboBox()
        for k, v in KINDS.items():
            self.e_kind.addItem(_t(v), k)
        self.e_open = QDoubleSpinBox()
        self.e_open.setRange(0, 2000)
        self.e_open.setDecimals(1)
        self.e_open.setSuffix(" mm")
        self.l_src = QLabel()
        self.l_src.setStyleSheet("color: gray")
        form.addRow(_t("Name"), self.e_name)
        form.addRow(_t("Art"), self.e_kind)
        form.addRow(_t("Größte Öffnung"), self.e_open)
        form.addRow(_t("Quelle"), self.l_src)
        ml.addLayout(form)
        ml.addWidget(QLabel(_t("Backensätze (fester + loser Backen):")))
        self.jaws = QTableWidget(0, 2)
        self.jaws.setHorizontalHeaderLabels([_t("Name"), _t("Spannstufe (mm)")])
        self.jaws.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.jaws.verticalHeader().hide()
        self.jaws.itemChanged.connect(self._jaws_edited)
        ml.addWidget(self.jaws, 1)
        row = QHBoxLayout()
        b = QPushButton(_t("Backensatz importieren…"))
        b.clicked.connect(lambda: self.import_jaws())
        row.addWidget(b)
        b = QPushButton(_t("Backensatz löschen"))
        b.clicked.connect(self.delete_jaws)
        row.addWidget(b)
        ml.addLayout(row)
        # Aufspannung
        grp = QGroupBox(_t("Aufspannung (auf dem Maschinentisch)"))
        gf = QFormLayout(grp)
        self.s_on = QCheckBox(_t("Dieses Spannmittel ist aufgespannt"))
        gf.addRow(self.s_on)
        self.s_jaw = QComboBox()
        gf.addRow(_t("Backensatz"), self.s_jaw)
        self.s_pos = []
        posrow = QHBoxLayout()
        for ax in "XYZ":
            e = QLineEdit()
            e.setPlaceholderText(_t("Tischmitte") if ax != "Z" else _t("Tisch"))
            e.setToolTip(_t("Lage des Spannmittel-Ursprungs (Spannfläche fester Backen, Mitte, Auflage) in "
                            "Maschinenkoordinaten – wie ein Bezugspunkt. Leer = mittig auf dem Tisch."))
            posrow.addWidget(QLabel(ax))
            posrow.addWidget(e, 1)
            self.s_pos.append(e)
        gf.addRow(_t("Lage"), posrow)
        self.s_rot = QDoubleSpinBox()
        self.s_rot.setRange(-360, 360)
        self.s_rot.setDecimals(3)
        self.s_rot.setSuffix(" °")
        gf.addRow(_t("Drehung um Z"), self.s_rot)
        self.s_sup = QLineEdit()
        self.s_sup.setPlaceholderText(_t("Spannstufe des Backensatzes"))
        self.s_sup.setToolTip(_t("Werkstückunterkante über der Auflage: Parallelunterlagen bzw. Spannstufe"))
        gf.addRow(_t("Unterlage"), self.s_sup)
        self.s_hint = QLabel()
        self.s_hint.setWordWrap(True)
        self.s_hint.setStyleSheet("color: #c07000")
        gf.addRow(self.s_hint)
        ml.addWidget(grp)
        split.addWidget(mid)
        # Vorschau
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.view = MeshView()
        rl.addWidget(self.view, 1)
        self.open_slider = QSlider(Qt.Horizontal)
        self.open_slider.setRange(0, 1000)
        self.open_slider.valueChanged.connect(lambda _v: self._preview())
        rl.addWidget(QLabel(_t("Öffnung (Vorschau)")))
        rl.addWidget(self.open_slider)
        split.addWidget(right)
        split.setSizes([300, 420, 420])
        lay.addWidget(split, 1)
        self.e_name.editingFinished.connect(self._edited)
        self.e_kind.currentIndexChanged.connect(lambda _i: self._edited())
        self.e_open.valueChanged.connect(lambda _v: self._edited())
        self.s_on.toggled.connect(lambda _on: self._setup_edited())
        self.s_jaw.currentIndexChanged.connect(lambda _i: self._setup_edited())
        for e in self.s_pos + [self.s_sup]:
            e.editingFinished.connect(self._setup_edited)
        self.s_rot.valueChanged.connect(lambda _v: self._setup_edited())
        self.fill()

    @property
    def db(self) -> FixtureDB:
        return self.ctrl.clampdb

    def _row_id(self, r):
        it = self.table.item(r, 0) if r >= 0 else None
        return it.data(Qt.UserRole) if it else None

    def fill(self, select=None):
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        active = (self.db.setup or {}).get("FIXTURE")
        for fid, fx in sorted(self.db.fixtures.items(), key=lambda kv: (len(kv[0]), kv[0])):
            r = self.table.rowCount()
            self.table.insertRow(r)
            vals = [fid + (" ●" if fid == active else ""), fx.get("NAME", ""),
                    _t(KINDS.get(fx.get("KIND", "vise"), "")), str(len(fx.get("JAWSETS") or []))]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 0:
                    it.setData(Qt.UserRole, fid)
                self.table.setItem(r, c, it)
        self.table.blockSignals(False)
        sel = select if select is not None else self.current
        for r in range(self.table.rowCount()):
            if self._row_id(r) == sel:
                self.table.setCurrentCell(r, 0)
                break
        else:
            if self.table.rowCount():
                self.table.setCurrentCell(0, 0)
            else:
                self.show_fixture(None)

    def show_fixture(self, fid):
        self.current = fid
        fx = self.db.fixtures.get(fid) if fid else None
        self._loading = True
        for w in (self.e_name, self.e_kind, self.e_open, self.jaws, self.s_on, self.s_jaw, self.s_rot, self.s_sup,
                  *self.s_pos):
            w.setEnabled(fx is not None)
        if fx is None:
            self.form_title.setText(_t("Kein Spannmittel gewählt"))
            self.e_name.setText("")
            self.jaws.setRowCount(0)
            self.view.set_bodies([], _t("Spannmittel importieren (STEP/STL)"))
            self._loading = False
            return
        self.form_title.setText(f"{fid}  {fx.get('NAME', '')}")
        self.e_name.setText(fx.get("NAME", ""))
        self.e_kind.setCurrentIndex(max(0, self.e_kind.findData(fx.get("KIND", "vise"))))
        self.e_open.setValue(float(fx.get("MAX_OPEN") or 0))
        self.l_src.setText(fx.get("SOURCE", "") or "–")
        self.jaws.setRowCount(0)
        self.s_jaw.clear()
        for j in fx.get("JAWSETS") or []:
            r = self.jaws.rowCount()
            self.jaws.insertRow(r)
            self.jaws.setItem(r, 0, QTableWidgetItem(j.get("NAME", "")))
            self.jaws.setItem(r, 1, QTableWidgetItem(_f(j.get("STEP", 0.0))))
            self.s_jaw.addItem(j.get("NAME", j.get("ID")), j.get("ID"))
        s = self.db.setup or {}
        on = s.get("FIXTURE") == fid
        self.s_on.setChecked(on)
        if on:
            self.s_jaw.setCurrentIndex(max(0, self.s_jaw.findData(s.get("JAWSET"))))
        org = s.get("ORIGIN") if on else None
        for k, e in enumerate(self.s_pos):
            e.setText(_f(org[k]) if org else "")
        from ..fixturedb import default_rot

        fx = self.db.fixtures.get(fid)
        self.s_rot.setValue(float(s.get("ROT") or 0.0) if on and s.get("ROT") is not None else default_rot(fx))
        self.s_sup.setText(_f(s.get("SUPPORT")) if on and s.get("SUPPORT") is not None else "")
        self.open_slider.setValue(int(min(1000, 1000 * 0.4)))
        self._loading = False
        self._preview()
        self._hint()

    def _preview(self):
        fx = self.db.fixtures.get(self.current)
        if fx is None:
            return
        js = FixtureDB.jawset(fx, self.s_jaw.currentData())
        mo = float(fx.get("MAX_OPEN") or 0) or 100.0
        w = mo * self.open_slider.value() / 1000.0
        bodies = [(_tris_in(fx.get("BASE")), COLORS["base"])]
        if js:
            bodies.append((_tris_in(js.get("FIXED")), COLORS["fixed"]))
            lt = _tris_in(js.get("LOOSE"))
            if len(lt):
                bodies.append((lt + np.array([0.0, w, 0.0]), COLORS["loose"]))
        self.view.set_bodies(bodies, _t("Öffnung {0} mm").format(_f(round(w, 1))) if js and js.get("LOOSE") else "")

    def _hint(self):
        s = self.db.setup or {}
        if s.get("FIXTURE") == self.current and not s.get("ORIGIN"):
            self.s_hint.setText(_t("Lage noch nicht eingemessen – angenommen mittig auf dem Tisch."))
        else:
            self.s_hint.setText("")

    def _mark(self):
        self.dirty = True
        self.changed.emit()

    def _edited(self):
        if self._loading or self.current not in self.db.fixtures:
            return
        fx = self.db.fixtures[self.current]
        fx.update(NAME=self.e_name.text().strip(), KIND=self.e_kind.currentData(), MAX_OPEN=self.e_open.value())
        self._mark()
        self._apply()
        self.form_title.setText(f"{self.current}  {fx.get('NAME', '')}")
        self._preview()

    def _jaws_edited(self, it):
        if self._loading or self.current not in self.db.fixtures:
            return
        fx = self.db.fixtures[self.current]
        sets = fx.get("JAWSETS") or []
        r = it.row()
        if r >= len(sets):
            return
        if it.column() == 0:
            sets[r]["NAME"] = it.text().strip()
        else:
            try:
                sets[r]["STEP"] = float(it.text().replace(",", ".") or 0)
            except ValueError:
                self.ctrl.notify("error", _t("Spannstufe: keine Zahl"))
                return
        self._mark()
        self._apply()

    def _setup_edited(self):
        if self._loading or self.current not in self.db.fixtures:
            return
        s = self.db.setup
        if self.s_on.isChecked():
            org = []
            try:
                for e in self.s_pos:
                    t = e.text().strip().replace(",", ".")
                    org.append(float(t) if t else None)
                sup = self.s_sup.text().strip().replace(",", ".")
                sup = float(sup) if sup else None
            except ValueError:
                self.ctrl.notify("error", _t("Lage: keine Zahl"))
                return
            s.clear()
            s.update(FIXTURE=self.current, JAWSET=self.s_jaw.currentData(), ROT=self.s_rot.value())
            if None not in org:
                s["ORIGIN"] = org
            if sup is not None:
                s["SUPPORT"] = sup
        elif s.get("FIXTURE") == self.current:
            s.clear()
        self._mark()
        self._apply()
        self._hint()
        self.fill(self.current)

    def _probed(self):
        """Lage wurde angetastet (Controller hat Aufspannung eingetragen und gespeichert)."""
        fid = (self.db.setup or {}).get("FIXTURE")
        self.fill(fid if fid in self.db.fixtures else self.current)

    def _apply(self):
        if hasattr(self.ctrl, "apply_clamp"):
            self.ctrl.apply_clamp()

    # ------------------------------------------------------------ Funktionen
    def import_file(self, path=None):
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, _t("Spannmittel importieren"), "",
                                                  _t("CAD-Dateien (*.step *.stp *.stl);;Alle Dateien (*)"))
        if not path:
            return None
        dlg = FixtureImportDialog(self, path)
        if dlg.exec_() != QDialog.Accepted:
            return None
        fx = self.db.add(dlg.fixture())
        self._mark()
        self.fill(fx["ID"])
        return fx

    def import_jaws(self, path=None):
        fx = self.db.fixtures.get(self.current)
        if fx is None:
            return None
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, _t("Backensatz importieren"), "",
                                                  _t("CAD-Dateien (*.step *.stp *.stl);;Alle Dateien (*)"))
        if not path:
            return None
        dlg = FixtureImportDialog(self, path, jaws_only=True)
        if dlg.exec_() != QDialog.Accepted:
            return None
        r = dlg.result
        j = FixtureDB.add_jawset(fx, dlg.name.text().strip() or _t("Backensatz"), r["fixed"], r["loose"],
                                 dlg.step.value())
        self._mark()
        self.show_fixture(self.current)
        self._apply()
        return j

    def delete_jaws(self):
        fx = self.db.fixtures.get(self.current)
        r = self.jaws.currentRow()
        if fx is None or r < 0 or r >= len(fx.get("JAWSETS") or []):
            return
        del fx["JAWSETS"][r]
        self._mark()
        self.show_fixture(self.current)
        self._apply()

    def delete_fixture(self):
        fx = self.db.fixtures.get(self.current)
        if not fx:
            return
        if QMessageBox.question(self, _t("Spannmittel löschen"),
                                _t("Spannmittel {0} „{1}“ löschen?").format(fx["ID"], fx.get("NAME", ""))) \
                != QMessageBox.Yes:
            return
        del self.db.fixtures[fx["ID"]]
        if self.db.setup.get("FIXTURE") == fx["ID"]:
            self.db.setup.clear()
        self.current = None
        self._mark()
        self.fill()
        self._apply()

    def copy_fixture(self):
        fx = self.db.fixtures.get(self.current)
        if not fx:
            return
        c = copy.deepcopy(fx)
        c["ID"] = ""
        c["NAME"] = (fx.get("NAME", "") + " " + _t("(Kopie)")).strip()
        c = self.db.add(c)
        self._mark()
        self.fill(c["ID"])

    def save(self):
        try:
            self.db.save()
        except OSError as ex:
            self.ctrl.notify("error", _t("Spannmittel nicht gespeichert: {0}").format(ex))
            return False
        self.dirty = False
        self.ctrl.notify("info", _t("Spannmittel gespeichert"))
        return True

    def reload(self):
        try:
            if self.db.path and os.path.exists(self.db.path):
                self.db.load()
            else:
                self.db.fixtures.clear()
                self.db.setup.clear()
        except Exception as ex:
            self.ctrl.notify("error", str(ex))
        self.dirty = False
        self.current = None
        self.fill()
        self._apply()
