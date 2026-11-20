"""Arbeitsbereich „CAD-Modell“ (Programmieren): STEP über SolidCraft laden, Lage einstellen,
Geometrie anklicken und als Zyklus, PATTERN DEF oder Dialog-Kontur ins Programm übernehmen.

Nur sichtbar, wenn SolidCraft in den Einstellungen (Reiter *CAD*) eingetragen ist.
"""

from __future__ import annotations

import math
import os
import time

import numpy as np
from PyQt5.QtCore import QPointF, QThread, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFrame, QGroupBox, QHBoxLayout, QLabel,
    QPushButton, QSizePolicy, QSplitter, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from .. import prefs
from ..cad import features as F
from ..cad import todialog as TD
from ..cad.model import Placement
from ..i18n import N_, _t
from .frame import Workspace
from .simulation import SimView

FEAT_ROLE = Qt.UserRole + 1

PICK_KINDS = (("auto", N_("Automatisch")), ("hole", N_("Bohrung")), ("pocket", N_("Tasche")),
              ("plane", N_("Planfläche")), ("contour", N_("Kontur")))
UP_TEXT = (("+Z", N_("Modell +Z oben")), ("-Z", N_("Modell −Z oben")), ("+Y", N_("Modell +Y oben")),
           ("-Y", N_("Modell −Y oben")), ("+X", N_("Modell +X oben")), ("-X", N_("Modell −X oben")))
ORIENT_TEXT = (("model", N_("Modellausrichtung")), ("zx", N_("Z-Achse/-Ebene und X-Achse")),
               ("zy", N_("Z-Achse/-Ebene und Y-Achse")), ("xy", N_("X- und Y-Achse")))
ORIGIN_TEXT = (("box", N_("Punkt auf Modellrahmen")), ("stock", N_("Punkt auf Rohteilrahmen")),
               ("point", N_("Ausgewählter Punkt")), ("origin", N_("Modellursprung")))
BOX_TEXT = ((N_("links"), N_("Mitte"), N_("rechts")), (N_("vorne"), N_("Mitte"), N_("hinten")),
            (N_("unten"), N_("Mitte"), N_("oben")))
AXIS_PICK_TEXT = {"z": N_("Fläche für die Z-Achse anklicken (Ebene: Normale, Zylinder/Bohrung: Achse)"),
                  "x": N_("Fläche für die X-Achse anklicken (Ebene: Normale, Zylinder: Achse)"),
                  "y": N_("Fläche für die Y-Achse anklicken (Ebene: Normale, Zylinder: Achse)"),
                  "point": N_("Punkt am Modell anklicken (Bohrung: Mitte oben, Ecke: nächster Eckpunkt)")}
POCKET_CYCLES = {"rect": 251, "circle": 252, "slot": 253, "free": 22}


def _view_matrix(az: float, el: float) -> np.ndarray:
    """Blickmatrix wie die Simulation (Azimut/Elevation): Zeilen rechts, oben, Tiefe (vom Betrachter weg)."""
    a, e = math.radians(az), math.radians(el)
    return np.array([[math.cos(a), -math.sin(a), 0.0],
                     [math.sin(a) * math.sin(e), math.cos(a) * math.sin(e), math.cos(e)],
                     [math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e)]])


def _rodrigues(axis, ang: float) -> np.ndarray:
    k = np.asarray(axis, float)
    k = k / (np.linalg.norm(k) or 1.0)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K


class CadView(SimView):
    """3D-Ansicht des Modells (Software-Zeichnung wie die Maschinenansicht) mit Anklicken von Flächen."""
    picked = pyqtSignal(int, bool)      # Fläche (gid), Umschalt gedrückt

    def __init__(self, pal):
        super().__init__(pal)
        self.model = None
        self.selected: set[int] = set()
        self.marked: set[int] = set()     # aus dem Formular (Markierung im Programm)
        self.hover = -1
        self._mimg = None
        self._mkey = None
        self._press = None
        self._R = _view_matrix(self.az, self.el)   # Welt -> Bildschirm (Zeilen: rechts, oben, Tiefe)
        self._last = None
        self.last_point = None
        self.setMouseTracking(False)

    # ---------------------------------------------------------------- Ansicht
    def set_view(self, name):
        super().set_view(name)
        self._R = _view_matrix(self.az, self.el)

    def _scr(self, Q):
        """Bildschirmpunkte (…, 2) für Punkte relativ zur Mitte."""
        R, sc = self._R, self._scale()
        sx = self.width() / 2 + (Q @ R[0]) * sc + self.pan.x()
        sy = self.height() / 2 - (Q @ R[1]) * sc + self.pan.y()
        return sx, sy

    def _proj(self, p, center=None, fit=None):
        c = center or self._center
        q = np.array((p[0] - c[0], p[1] - c[1], p[2] - c[2]))
        R, sc = self._R, self._scale(fit)
        return QPointF(self.width() / 2 + float(q @ R[0]) * sc + self.pan.x(),
                       self.height() / 2 - float(q @ R[1]) * sc + self.pan.y())

    def _proj_many(self, P, center, fit):
        Q = np.asarray(P, float) - np.asarray(center)
        R, sc = self._R, self._scale(fit)
        sx = self.width() / 2 + (Q @ R[0]) * sc + self.pan.x()
        sy = self.height() / 2 - (Q @ R[1]) * sc + self.pan.y()
        return np.stack([sx, sy], axis=-1)

    def _depth(self, p, center):
        return float((np.asarray(p, float) - np.asarray(center)) @ self._R[2])

    def _depth_many(self, P, center):
        return (np.asarray(P, float) - np.asarray(center)) @ self._R[2]

    def _rotate(self, axis, deg, pivot):
        """Ansicht um eine Weltachse durch pivot drehen; pivot bleibt auf dem Bildschirm stehen."""
        q = np.asarray(pivot, float) - np.asarray(self._center)
        before = self._R @ q
        R = self._R @ _rodrigues(axis, math.radians(deg))
        u, _s, vt = np.linalg.svd(R)          # gegen schleichende Verzerrung nachorthonormieren
        self._R = u @ vt
        after = self._R @ q
        sc = self._scale()
        self.pan += QPointF((before[0] - after[0]) * sc, -(before[1] - after[1]) * sc)

    def pick_point(self, x: float, y: float):
        """3D-Punkt des Modells unter dem Bildschirmpunkt (vorderstes Dreieck) oder None."""
        m = self.model
        if m is None or not len(m.T):
            return None
        S, front = self._screen_tris()
        idx = np.flatnonzero(front)
        P = S[m.T[idx]]
        a, b, c = P[:, 0], P[:, 1], P[:, 2]
        v0, v1 = b - a, c - a
        v2 = np.array([x, y]) - a
        den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
        ok = np.abs(den) > 1e-12
        den = np.where(ok, den, 1.0)
        u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den
        v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
        hit = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        if not hit.any():
            return None
        hi, uu, vv = idx[hit], u[hit], v[hit]
        W = m.V[m.T[hi]]                                   # (n, 3, 3)
        pts = W[:, 0] * (1 - uu - vv)[:, None] + W[:, 1] * uu[:, None] + W[:, 2] * vv[:, None]
        return pts[int(np.argmin(self._depth_many(pts, self._center)))]

    def set_model(self, m):
        self.model = m
        self.selected = set()
        self.marked = set()
        self._mkey = None
        if m is not None:
            self.set_data([], self.stock, (tuple(m.lo), tuple(m.hi)))
        else:
            self.set_data([], self.stock, None)

    def refresh(self):
        self._mkey = None
        if self.model is not None:
            self._bounds = (tuple(self.model.lo), tuple(self.model.hi))
            self._fit_view()
        self.update()

    # ---------------------------------------------------------------- Zeichnen
    def _scale(self, fit=None):
        return min(self.width(), self.height()) * 0.8 / (fit or self._fit) * self.zoom

    def _view_dir(self):
        return -self._R[2]

    def _screen_tris(self):
        m = self.model
        S = self._proj_many(m.V, self._center, None)
        front = m.tri_n @ self._view_dir() > -1e-9
        return S, front

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(self.pal.editor_bg))
        self._axes(p)
        if self.stock and "min" in self.stock and "max" in self.stock:
            self._stock_outline(p, self.stock, dashed=True)
        if self.model is not None and len(self.model.T):
            self._paint_model(p)
        self._datum(p)
        p.setPen(QColor(self.pal.text_dim))
        txt = self.model.info() if self.model is not None else _t("Kein Modell geladen")
        p.drawText(8, self.height() - 8, txt + _t("   · Klick: Fläche wählen · Umschalt: dazu · Ziehen: drehen"))
        p.end()

    def _paint_model(self, p):
        w, h = max(self.width(), 1), max(self.height(), 1)
        key = (w, h, self._R.tobytes(), self.zoom, self.pan.x(), self.pan.y(), self._center, self._fit,
               tuple(sorted(self.selected)), tuple(sorted(self.marked)), id(self.model), self.model.placement.to_text(),
               bool(self._drag))
        if key != self._mkey:
            img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
            img.fill(Qt.transparent)
            q = QPainter(img)
            q.setRenderHint(QPainter.Antialiasing, not self._drag)
            self._draw_tris(q)
            q.end()
            self._mimg, self._mkey = img, key
        p.drawImage(0, 0, self._mimg)

    def _draw_tris(self, q):
        m = self.model
        S, front = self._screen_tris()
        T = m.T
        idx = np.flatnonzero(front)
        P2 = S[T[idx]]
        area = 0.5 * np.abs((P2[:, 1, 0] - P2[:, 0, 0]) * (P2[:, 2, 1] - P2[:, 0, 1])
                            - (P2[:, 2, 0] - P2[:, 0, 0]) * (P2[:, 1, 1] - P2[:, 0, 1]))
        keep = area > (0.6 if self._drag else 0.05)
        idx, P2 = idx[keep], P2[keep]
        depth = self._depth_many(m.tri_c[idx], self._center)
        order = np.argsort(-depth)
        light = np.array((-0.3, -0.5, 0.8)) / np.linalg.norm((-0.3, -0.5, 0.8))
        shade = 0.45 + 0.55 * np.clip(np.abs(m.tri_n[idx] @ light), 0, 1)
        base = np.array([0.72, 0.76, 0.82])
        sel = np.array([0.95, 0.55, 0.10])
        mark = np.array([0.30, 0.70, 0.35])
        fids = m.tri_face[idx]
        is_sel = np.isin(fids, list(self.selected)) if self.selected else np.zeros(len(idx), bool)
        is_mark = np.isin(fids, list(self.marked)) if self.marked else np.zeros(len(idx), bool)
        col = np.where(is_sel[:, None], sel, np.where(is_mark[:, None], mark, base)) * shade[:, None]
        col = np.clip(col * 255, 0, 255).astype(int)
        q.setPen(Qt.NoPen)
        last = None
        for k in order.tolist():
            c = tuple(col[k])
            if c != last:
                q.setBrush(QColor(*c))
                last = c
            a, b, cc = P2[k]
            q.drawPolygon(QPolygonF([QPointF(a[0], a[1]), QPointF(b[0], b[1]), QPointF(cc[0], cc[1])]))
        # Kanten zwischen Flächen (B-rep-Kanten) dünn nachziehen
        he_f = m.tri_face[np.arange(len(m.he_opp)) // 3]
        opp = m.he_opp
        edge = (opp < 0) | (m.tri_face[np.maximum(opp, 0)] != he_f)
        edge &= (m.he_a < m.he_b) | (opp < 0)
        vis = front[np.arange(len(opp)) // 3] | np.where(opp >= 0, front[np.maximum(opp, 0)], False)
        sel_e = np.flatnonzero(edge & vis)
        if len(sel_e) < 60000:
            q.setPen(QPen(QColor(40, 45, 52, 150), 0.8))
            A, B = S[m.he_a[sel_e]], S[m.he_b[sel_e]]
            for (x1, y1), (x2, y2) in zip(A.tolist(), B.tolist()):
                q.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    # ---------------------------------------------------------------- Anklicken
    def pick(self, x: float, y: float) -> int:
        """Fläche unter dem Bildschirmpunkt (vorderstes Dreieck) → gid oder -1."""
        m = self.model
        if m is None or not len(m.T):
            return -1
        S, front = self._screen_tris()
        idx = np.flatnonzero(front)
        P = S[m.T[idx]]
        a, b, c = P[:, 0], P[:, 1], P[:, 2]
        v0, v1 = b - a, c - a
        v2 = np.array([x, y]) - a
        den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
        ok = np.abs(den) > 1e-12
        den = np.where(ok, den, 1.0)
        u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den
        v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
        hit = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        if not hit.any():
            return -1
        hi = idx[hit]
        uu, vv = u[hit], v[hit]
        D = self._depth_many(m.V[m.T[hi]].reshape(-1, 3), self._center).reshape(-1, 3)
        d = D[:, 0] * (1 - uu - vv) + D[:, 1] * uu + D[:, 2] * vv
        return int(m.tri_face[hi[int(np.argmin(d))]])

    def mousePressEvent(self, e):
        self._press = (e.pos(), time.monotonic())
        super().mousePressEvent(e)
        self._last = e.pos()
        self._pivot = self._center
        if e.button() == Qt.LeftButton and prefs.get("cad_orbit_center") != "center":
            pt = self.pick_point(e.pos().x(), e.pos().y())
            if pt is not None:
                self._pivot = tuple(float(v) for v in pt)

    def mouseMoveEvent(self, e):
        if not self._drag:
            return
        if self._drag[1] != Qt.LeftButton:
            super().mouseMoveEvent(e)
            return
        d = e.pos() - self._last
        self._last = e.pos()
        if d.isNull():
            return
        if prefs.get("cad_orbit_style") == "turntable":
            self._rotate((0.0, 0.0, 1.0), d.x() * 0.4, self._pivot)
        else:
            self._rotate(self._R[1], d.x() * 0.4, self._pivot)   # um die Bildschirm-Senkrechte
        self._rotate(self._R[0], d.y() * 0.4, self._pivot)        # um die Bildschirm-Waagrechte
        self.update()

    def wheelEvent(self, e):
        """Zoom zum Cursor: der Punkt unter der Maus bleibt stehen."""
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        z = max(0.1, min(50.0, self.zoom * f))
        f = z / self.zoom
        mx, my = e.pos().x() - self.width() / 2, e.pos().y() - self.height() / 2
        self.pan = QPointF(mx - (mx - self.pan.x()) * f, my - (my - self.pan.y()) * f)
        self.zoom = z
        self.update()

    def mouseReleaseEvent(self, e):
        pr = self._press
        self._press = None
        super().mouseReleaseEvent(e)
        if pr and e.button() == Qt.LeftButton and (e.pos() - pr[0]).manhattanLength() <= 4:
            g = self.pick(e.pos().x(), e.pos().y())
            self.last_point = self.pick_point(e.pos().x(), e.pos().y())
            self.picked.emit(g, bool(e.modifiers() & Qt.ShiftModifier))


class CycleChooser(QPushButton):
    """Zyklusauswahl als Knopf mit Popup-Menü (passt sich dem Bildschirm an, statt wie eine lange
    Klappliste unten herauszuragen). Bietet die von QComboBox genutzten Methoden."""
    currentIndexChanged = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self._items: list = []          # (Text, Daten) oder None = Trennlinie
        self._cur = -1
        self.setStyleSheet("QPushButton { text-align: left; padding-left: 8px; }")
        self.clicked.connect(self.show_menu)
        self._refresh()

    def _entries(self):
        return [it for it in self._items if it is not None]

    def clear(self):
        self._items, self._cur = [], -1
        self._refresh()

    def addItem(self, text, data=None):
        self._items.append((text, data))
        if self._cur < 0:
            self._cur = 0
        self._refresh()

    def addSeparator(self):
        if self._items and self._items[-1] is not None:
            self._items.append(None)

    def count(self):
        return len(self._entries())

    def itemData(self, i):
        return self._entries()[i][1]

    def itemText(self, i):
        return self._entries()[i][0]

    def findData(self, data):
        return next((i for i, (_t_, d) in enumerate(self._entries()) if d == data), -1)

    def currentIndex(self):
        return self._cur

    def currentData(self):
        return self.itemData(self._cur) if 0 <= self._cur < self.count() else None

    def currentText(self):
        return self.itemText(self._cur) if 0 <= self._cur < self.count() else ""

    def setCurrentIndex(self, i):
        if 0 <= i < self.count() and i != self._cur:
            self._cur = i
            self._refresh()
            self.currentIndexChanged.emit(i)

    def _refresh(self):
        self.setText((self.currentText() or "–") + "  ▾")
        self.setEnabled(self.count() > 0)

    def show_menu(self):
        from PyQt5.QtWidgets import QMenu

        m = QMenu(self)
        k = 0
        for it in self._items:
            if it is None:
                m.addSeparator()
                continue
            a = m.addAction(it[0])
            a.setCheckable(True)
            a.setChecked(k == self._cur)
            a.setData(k)
            k += 1
        m.setMinimumWidth(self.width())
        a = m.exec_(self.mapToGlobal(self.rect().bottomLeft()))   # Qt schiebt das Menü in den Bildschirm
        if a is not None:
            self.setCurrentIndex(int(a.data()))


class _Loader(QThread):
    done = pyqtSignal(object, str)

    def __init__(self, path):
        super().__init__()
        self.path = path

    def run(self):
        from ..cad import solidcraft

        try:
            m = solidcraft.load(self.path)
            self.done.emit(m, "")
        except Exception as e:   # Datei/Programmfehler → Meldung in der Oberfläche
            self.done.emit(None, str(e))


class CadWS(Workspace):
    title = _t("CAD-Modell")
    key = "cad"

    def __init__(self, ctrl, program_ws):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.pws = program_ws
        self.model = None
        self.model_path = ""
        self.recog = {"holes": [], "pockets": [], "planes": [], "outer": []}
        self.current = None           # gewähltes Feature (oder Liste gleicher Bohrungen)
        self._loader = None
        self._loaded_for = None

        b = QPushButton(_t("Öffnen…"))
        b.setToolTip(_t("STEP-/IGES-Datei über SolidCraft laden"))
        b.clicked.connect(self.open_dialog)
        self.head_tools.addWidget(b)
        self.pick_kind = QComboBox()
        for k, t in PICK_KINDS:
            self.pick_kind.addItem(_t(t), k)
        self.pick_kind.setToolTip(_t("Was beim Anklicken gewählt wird"))
        self.head_tools.addWidget(self.pick_kind)
        self.same_d = QCheckBox(_t("Alle gleichen Ø"))
        self.same_d.setToolTip(_t("Beim Anklicken einer Bohrung alle Bohrungen mit gleichem Durchmesser mitwählen"))
        self.same_d.setChecked(True)
        self.same_d.toggled.connect(lambda _on: self._reselect())
        self.head_tools.addWidget(self.same_d)
        from PyQt5.QtWidgets import QButtonGroup

        from .simulation import VIEWS
        self._view_grp = QButtonGroup(self)
        for i, name in enumerate(VIEWS):  # Standardansichten wie in der Simulation
            vb = QPushButton(_t(name))
            vb.setCheckable(True)
            vb.setChecked(i == 0)
            self._view_grp.addButton(vb)
            vb.clicked.connect(lambda _=False, n=name: self._set_view(n))
            self.head_tools.addWidget(vb)

        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(0, 0, 0, 0)
        split = QSplitter(Qt.Horizontal)
        lay.addWidget(split)
        self.view = CadView(ctrl.palette)
        self.view.picked.connect(self._picked)
        split.addWidget(self.view)
        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(4, 4, 4, 4)
        split.addWidget(side)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setSizes([620, 360])
        side.setMinimumWidth(260)

        from PyQt5.QtWidgets import QToolButton

        self.place_btn = QToolButton()
        self.place_btn.setCheckable(True)
        self.place_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.place_btn.setArrowType(Qt.RightArrow)
        self.place_btn.setStyleSheet("QToolButton { border: none; text-align: left; }")
        self.place_btn.toggled.connect(self._toggle_place)
        sl.addWidget(self.place_btn)
        g = QGroupBox()
        self.place_box = g
        fl = QVBoxLayout(g)                 # schmale Seitenleiste: Beschriftung über dem Feld
        fl.setSpacing(4)
        self._prow = {}

        def addrow(key, label, w):
            row = QWidget()
            rl_ = QVBoxLayout(row)
            rl_.setContentsMargins(0, 0, 0, 0)
            rl_.setSpacing(1)
            rl_.addWidget(QLabel(label))
            rl_.addWidget(w)
            fl.addWidget(row)
            self._prow[key] = (row, row)    # ausgeblendete Zeilen nehmen keinen Platz

        self.orient = QComboBox()
        for k, t in ORIENT_TEXT:
            self.orient.addItem(_t(t), k)
        self.orient.setToolTip(_t("Werkstück-Koordinatensystem: Achsen aus der Lage im Modell oder durch "
                                  "Anklicken von Flächen festlegen"))
        addrow("orient", _t("Ausrichtung"), self.orient)
        self.up = QComboBox()
        for k, t in UP_TEXT:
            self.up.addItem(_t(t), k)
        addrow("up", _t("Werkzeugachse"), self.up)
        self._axes = {"z": None, "x": None, "y": None}   # angeklickte Richtungen in Modellkoordinaten
        self._pick_target = None
        self.pick_btn, self.pick_lbl, self.inv = {}, {}, {}
        for ax in "zxy":
            w = QWidget()
            hl = QHBoxLayout(w)
            hl.setContentsMargins(0, 0, 0, 0)
            pb = QPushButton(_t("Auswählen"))
            pb.setCheckable(True)
            pb.toggled.connect(lambda on, a=ax: self._start_pick(a, on))
            lb = QLabel("–")
            hl.addWidget(pb)
            hl.addWidget(lb, 1)
            self.pick_btn[ax], self.pick_lbl[ax] = pb, lb
            addrow(ax, _t("{0}-Achse").format(ax.upper()), w)
            cb = QCheckBox()
            cb.toggled.connect(lambda _on: self._placement_changed())
            self.inv[ax] = cb
            addrow(ax + "inv", _t("{0}-Achse umkehren").format(ax.upper()), cb)
        self.rot = QComboBox()
        for a in (0, 90, 180, 270):
            self.rot.addItem(f"{a}°", float(a))
        addrow("rot", _t("Drehung um Z"), self.rot)
        self.origin = QComboBox()
        for k, t in ORIGIN_TEXT:
            self.origin.addItem(_t(t), k)
        addrow("origin", _t("Ursprung"), self.origin)
        bw = QWidget()
        bl = QHBoxLayout(bw)
        bl.setContentsMargins(0, 0, 0, 0)
        self.boxpt = []
        for i, texts in enumerate(BOX_TEXT):
            c = QComboBox()
            for code, t in zip("lch", texts):
                c.addItem(_t(t), code)
            c.setCurrentIndex(2 if i == 2 else 0)
            c.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            c.setMinimumWidth(50)
            bl.addWidget(c)
            self.boxpt.append(c)
        addrow("boxpt", _t("Punkt"), bw)
        pw = QWidget()
        pl_ = QHBoxLayout(pw)
        pl_.setContentsMargins(0, 0, 0, 0)
        pb = QPushButton(_t("Auswählen"))
        pb.setCheckable(True)
        pb.toggled.connect(lambda on: self._start_pick("point", on))
        self._point = None
        self.pick_btn["point"] = pb
        self.pick_lbl["point"] = QLabel("–")
        pl_.addWidget(pb)
        pl_.addWidget(self.pick_lbl["point"], 1)
        addrow("point", _t("Punkt am Modell"), pw)
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        self.off = []
        for a in "XYZ":
            s = QDoubleSpinBox()
            s.setRange(-10000, 10000)
            s.setDecimals(3)
            s.setPrefix(f"{a} ")
            s.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            s.setMinimumWidth(50)
            rl.addWidget(s)
            self.off.append(s)
        addrow("off", _t("liegt bei"), row)
        for w in (self.orient, self.up, self.rot):
            w.currentIndexChanged.connect(lambda _i: self._placement_changed())
        self.origin.currentIndexChanged.connect(lambda _i: self._origin_changed())
        for c in self.boxpt:
            c.currentIndexChanged.connect(lambda _i: self._origin_changed())
        for s in self.off:
            s.valueChanged.connect(lambda _v: self._placement_changed())
        bstock = QPushButton(_t("Rohteil aus Modell…"))
        bstock.setToolTip(_t("Rohteil als relativen Quader (Modell + Aufmaß) oder Quader fester Größe "
                             "um das Modell legen, mit Vorschau"))
        bstock.clicked.connect(self.stock_from_model)
        bstock.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        bstock.setMinimumWidth(60)
        fl.addWidget(bstock)
        from PyQt5.QtWidgets import QScrollArea

        for cb in g.findChildren(QComboBox):          # Klapplisten dürfen schmal werden
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(4)

        # Lage in einem Rollbereich: bei wenig Höhe rollt er, statt die Felder zusammenzuquetschen
        self.place_scroll = QScrollArea()
        self.place_scroll.setWidget(g)
        self.place_scroll.setWidgetResizable(True)
        self.place_scroll.setFrameShape(QFrame.NoFrame)
        self.place_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sl.addWidget(self.place_scroll)
        self.place_scroll.hide()
        self._place_rows()
        self._place_summary()

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([_t("Geometrie"), ""])
        self.tree.setColumnCount(2)
        from PyQt5.QtWidgets import QHeaderView

        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.header().setStretchLastSection(False)
        self.tree.itemClicked.connect(self._tree_clicked)
        self.tree.setMinimumHeight(120)
        sl.addWidget(self.tree, 1)
        self.info = QLabel(_t("Fläche im Modell anklicken oder in der Liste wählen"))
        self.info.setWordWrap(True)
        sl.addWidget(self.info)
        r2 = QHBoxLayout()
        self.cycle = CycleChooser()
        self.cycle.setToolTip(_t("Zyklus für die gewählte Geometrie"))
        r2.addWidget(self.cycle, 1)
        self.cycle.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)   # langer Zyklusname drückt den Knopf nicht weg
        self.cycle.setMinimumWidth(80)
        self.btn_insert = QPushButton(_t("Ins Programm"))
        self.btn_insert.setMinimumHeight(36)
        self.btn_insert.setToolTip(_t("Zyklus mit den Werten aus dem Modell hinter dem Cursorsatz einfügen"))
        self.btn_insert.clicked.connect(self.insert)
        r2.addWidget(self.btn_insert)
        sl.addLayout(r2)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        sl.addWidget(self.status)
        self._set_choice(None)
        if hasattr(ctrl, "currentDocChanged"):
            ctrl.currentDocChanged.connect(lambda _d: self.sync_program())
        self.pws.textChanged.connect(self._program_edited)

    # ---------------------------------------------------------------- Laden
    def _set_view(self, name):
        self.view.set_view(name)
        self.view._mkey = None
        self.view.update()

    def open_dialog(self):
        from ..cad.solidcraft import SUFFIXES

        start = os.path.dirname(self.model_path) if self.model_path else ""
        pats = " ".join(f"*{s} *{s.upper()}" for s in SUFFIXES) + " *.3mf"
        path, _ = QFileDialog.getOpenFileName(self, _t("CAD-Modell öffnen"), start, _t("CAD ({0})").format(pats))
        if path:
            self.load(path)

    def load(self, path: str, placement: Placement | None = None, wait: bool = False):
        if self._loader is not None and self._loader.isRunning():
            return
        self.status.setText(_t("Lade {0} über SolidCraft …").format(os.path.basename(path)))
        self._pending_place = placement
        self._loader = _Loader(path)
        self._loader.done.connect(lambda m, err, p=path: self._loaded(p, m, err))
        self._loader.start()
        if wait:
            self._loader.wait()
            from PyQt5.QtWidgets import QApplication

            QApplication.processEvents()

    def _loaded(self, path, m, err):
        if m is None:
            self.status.setText(_t("Nicht geladen: {0}").format(err))
            self.ctrl.notify("error", _t("CAD-Modell nicht geladen: {0}").format(err))
            return
        self.model, self.model_path = m, path
        self._loaded_for = getattr(self.ctrl, "current_doc", None)
        pl = self._pending_place
        if pl is not None:
            self._show_placement(pl)
        m.set_placement(self._placement())
        self.view.stock = self._stock()
        self.view.set_model(m)
        self._recognize()
        self.status.setText(_t("{0} geladen").format(os.path.basename(path)))
        self.check_markers()

    def _stock(self):
        doc = getattr(self.ctrl, "current_doc", None)
        res = getattr(doc, "result", None)
        return getattr(res, "stock", None) if res else None

    # ---------------------------------------------------------------- Lage
    def _placement(self) -> Placement:
        org = self.origin.currentData()
        code = "".join(c.currentData() for c in self.boxpt)
        ref = {"origin": "origin", "point": "point"}.get(org, "box_" + code)
        if org == "stock":
            ref = "box_llh"                     # Bezug intern: Modellrahmen, Verschiebung aus dem Rohteil
        if org == "point" and self._point is None:
            ref = "box_llh"
        orient = self.orient.currentData()
        ax = {k: (tuple(float(c) for c in v) if v is not None else None) for k, v in self._axes.items()}
        return Placement(self.up.currentData(), float(self.rot.currentData()), ref,
                         tuple(s.value() for s in self.off), orient=orient,
                         zdir=ax["z"], xdir=ax["x"], ydir=ax["y"],
                         zinv=self.inv["z"].isChecked(), xinv=self.inv["x"].isChecked(),
                         yinv=self.inv["y"].isChecked(),
                         point=tuple(float(c) for c in self._point) if self._point is not None else None,
                         stock_ref=code if org == "stock" else "")

    def _show_placement(self, pl: Placement):
        ws = (self.orient, self.up, self.rot, self.origin, *self.boxpt, *self.off, *self.inv.values())
        for w in ws:
            w.blockSignals(True)
        self.orient.setCurrentIndex(max(0, self.orient.findData(pl.orient)))
        self.up.setCurrentIndex(max(0, self.up.findData(pl.up)))
        self.rot.setCurrentIndex(max(0, self.rot.findData(float(pl.rot) % 360.0)))
        self._axes = {"z": pl.zdir, "x": pl.xdir, "y": pl.ydir}
        for k in "zxy":
            self.inv[k].setChecked(bool(getattr(pl, k + "inv")))
            self.pick_lbl[k].setText(_t("gewählt") if self._axes[k] is not None else "–")
        self._point = pl.point
        self.pick_lbl["point"].setText(_t("gewählt") if pl.point is not None else "–")
        if pl.stock_ref:
            org, code = "stock", pl.stock_ref
        elif pl.ref.startswith("box_"):
            org, code = "box", pl.ref[4:]
        else:
            org, code = pl.ref, None
        self.origin.setCurrentIndex(max(0, self.origin.findData(org)))
        if code:
            for c, ch in zip(self.boxpt, code):
                c.setCurrentIndex(max(0, c.findData(ch)))
        for s, v in zip(self.off, pl.offset):
            s.setValue(v)
        for w in ws:
            w.blockSignals(False)
        self._place_rows()
        self._place_summary()

    def _fit_place(self):
        """Rollbereich so hoch wie der Inhalt (höchstens), die Geometrieliste bekommt den Rest."""
        if hasattr(self, "place_scroll"):
            self.place_box.adjustSize()
            self.place_scroll.setMaximumHeight(self.place_box.sizeHint().height() + 2)

    def _place_rows(self):
        o, org = self.orient.currentData(), self.origin.currentData()
        need = {"model": "", "zx": "zx", "zy": "zy", "xy": "xy"}[o]
        vis = {"orient": True, "up": o == "model", "rot": True, "origin": True,
               "boxpt": org in ("box", "stock"), "point": org == "point", "off": org != "stock"}
        for ax in "zxy":
            vis[ax] = vis[ax + "inv"] = ax in need
        for k, (lab, w) in self._prow.items():
            lab.setVisible(vis.get(k, True))
            w.setVisible(vis.get(k, True))
        self._fit_place()

    def _start_pick(self, target, on):
        for k, b in self.pick_btn.items():     # immer nur eine Auswahl aktiv
            if k != target and b.isChecked():
                b.blockSignals(True)
                b.setChecked(False)
                b.blockSignals(False)
        self._pick_target = target if on else None
        if on:
            self.status.setText(_t(AXIS_PICK_TEXT[target]))

    def _pick_for_place(self, gid) -> bool:
        """Klick im Modell während „Auswählen“ (Achse oder Punkt) → True, wenn verbraucht."""
        tgt, m = self._pick_target, self.model
        if tgt is None or m is None:
            return False
        self.pick_btn[tgt].blockSignals(True)
        self.pick_btn[tgt].setChecked(False)
        self.pick_btn[tgt].blockSignals(False)
        self._pick_target = None
        if gid < 0:
            self.status.setText(_t("Keine Fläche getroffen"))
            return True
        f = m.faces[gid]
        if tgt == "point":
            p = self._snap_point(f, self.view.last_point)
            if p is None:
                return True
            self._point = m.to_model(p)
            self.pick_lbl["point"].setText(_t("Fläche {0}").format(f.index))
            self.origin.blockSignals(True)
            self.origin.setCurrentIndex(self.origin.findData("point"))
            self.origin.blockSignals(False)
            for s in self.off:                      # gewählter Punkt wird Nullpunkt
                s.blockSignals(True)
                s.setValue(0.0)
                s.blockSignals(False)
        else:
            v = self._face_dir(f, tgt)
            if v is None:
                self.status.setText(_t("Fläche {0}: keine Richtung (Ebene oder Zylinder wählen)").format(f.index))
                return True
            self._axes[tgt] = tuple(float(c) for c in m.dir_to_model(v))
            self.inv[tgt].blockSignals(True)
            self.inv[tgt].setChecked(False)
            self.inv[tgt].blockSignals(False)
            self.pick_lbl[tgt].setText(_t("Fläche {0} ({1})").format(
                f.index, _t("Ebene") if f.kind == "plane" else _t("Zylinder") if f.kind == "cyl" else f.kind))
        self.view.selected = {gid}
        self._placement_changed()
        self.status.setText(_t("Werkstück-Koordinatensystem geändert"))
        return True

    def _face_dir(self, f, tgt):
        """Richtung einer Fläche in Programmkoordinaten: Ebene → Normale, Zylinder → Achse."""
        if f.kind == "plane" and f.normal is not None:
            return np.asarray(f.normal, float)
        if f.kind == "cyl" and f.axis is not None:
            a = np.asarray(f.axis, float)
            ref = {"z": 2, "x": 0, "y": 1}[tgt]
            return -a if a[ref] < -1e-9 else a      # möglichst in die bisherige Achsrichtung
        m = self.model
        if len(f.tris):
            n = (m.tri_n[f.tris] * m.tri_area[f.tris][:, None]).sum(axis=0)
            if np.linalg.norm(n) > 1e-9:
                return n / np.linalg.norm(n)
        return None

    def _snap_point(self, f, p):
        """Angeklickten Punkt einrasten: Zylinder → Achse am oberen Ende, sonst nächster Eckpunkt
        der Fläche (bis 12 Pixel), sonst der Klickpunkt selbst."""
        m = self.model
        if f.kind == "cyl" and f.axis is not None and f.origin is not None and len(f.tris):
            a, o = np.asarray(f.axis, float), np.asarray(f.origin, float)
            t = (m.V[m.T[f.tris]].reshape(-1, 3) - o) @ a
            ends = [o + a * t.min(), o + a * t.max()]
            return max(ends, key=lambda q: q[2])
        if p is None:
            return None
        if len(f.tris):
            vid = np.unique(m.T[f.tris])
            S = self.view._proj_many(m.V[vid], self.view._center, None)
            sp = self.view._proj_many(np.asarray(p)[None], self.view._center, None)[0]
            d = np.hypot(*(S - sp).T)
            k = int(np.argmin(d))
            if d[k] <= 12:
                return m.V[vid[k]]
        return np.asarray(p, float)

    def _origin_changed(self):
        if self.origin.currentData() == "point" and self._point is None:
            self.pick_btn["point"].setChecked(True)
        if self.origin.currentData() == "stock":
            self._origin_to_stock()
            return
        self._placement_changed()

    def _origin_to_stock(self):
        """Ursprung auf einen Punkt des Rohteilrahmens legen: Modell und BLK FORM gemeinsam verschieben."""
        from ..cad.model import box_point
        from ..cad.stock import shifted

        from ..dialog.translator import preview_stock

        st = preview_stock(self.pws.text()) or self._stock()   # Programmtext ist immer aktuell
        if not st or "min" not in st:
            self.status.setText(_t("Kein Rohteil (BLK FORM) im Programm – zuerst „Rohteil aus Modell…“"))
            self._placement_changed()
            return
        code = "".join(c.currentData() for c in self.boxpt)
        d = -box_point(st["min"], st["max"], code)
        if np.linalg.norm(d) > 1e-9:
            for s, v in zip(self.off, d):
                s.blockSignals(True)
                s.setValue(s.value() + float(v))
                s.blockSignals(False)
            self._placement_changed()
            self.write_stock(shifted(st, d))
            self.view.stock = shifted(st, d)
            self.view.update()
        else:
            self._placement_changed()

    def _toggle_place(self, on):
        self.place_scroll.setVisible(on)
        self._fit_place()
        self.place_btn.setArrowType(Qt.DownArrow if on else Qt.RightArrow)

    def _place_summary(self):
        o = self.orient.currentData()
        ori = self.up.currentData() if o == "model" else _t(dict(ORIENT_TEXT)[o])
        org = self.origin.currentData()
        ref = _t(dict(ORIGIN_TEXT)[org])
        if org in ("box", "stock"):
            ref += " " + "/".join(_t(BOX_TEXT[i]["lch".index(c.currentData())]) for i, c in enumerate(self.boxpt))
        x, y, z = (s.value() for s in self.off)
        txt = _t("Lage: {0} · {1} · {2} bei X{3:g} Y{4:g} Z{5:g}").format(
            ori, self.rot.currentText(), ref, x, y, z)
        self.place_btn.setText(txt)
        self.place_btn.setToolTip(txt + "\n" + _t("Klicken zum Einstellen"))

    def _placement_changed(self):
        self._place_rows()
        self._place_summary()
        if self.model is None:
            return
        self.model.set_placement(self._placement())
        self.view.refresh()
        self._recognize()

    def stock_from_model(self):
        """Dialog: Rohteil als festen oder relativen Quader um das Modell festlegen (mit Vorschau)."""
        m = self.model
        if m is None:
            return
        from .stockdlg import StockDialog

        old = self.view.stock
        dlg = StockDialog(m.lo, m.hi, self, verts=getattr(m, "V", None))

        def show(st):
            self.view.stock = dict(st)
            self.view.update()
        dlg.preview.connect(show)
        show(dlg.result())
        if dlg.exec_():
            self.write_stock(dlg.result())
        else:
            self.view.stock = old
            self.view.update()

    def write_stock(self, st):
        """BLK FORM (Quader 0.1/0.2 oder CYLINDER) setzen bzw. vorhandene Sätze ersetzen."""
        import re

        from ..cad.stock import blk_form_lines

        self._ensure_doc()
        new = ["0 " + ln for ln in blk_form_lines(st)]
        lines = self.pws.text().splitlines()
        idx = [i for i, l in enumerate(lines) if re.search(r"\bBLK\s+FORM\b", l, re.I)]
        if idx:
            at = idx[0]
            for i in reversed(idx):
                del lines[i]
        else:
            at = next((i + 1 for i, l in enumerate(lines) if re.search(r"BEGIN PGM", l, re.I)), 0)
        lines[at:at] = new
        self._set_program("\n".join(lines) + "\n", None)
        self.status.setText(_t("Rohteil aus dem Modell gesetzt"))

    # ---------------------------------------------------------------- Erkennen
    def _recognize(self):
        m = self.model
        self.recog = F.recognize(m) if m is not None else {"holes": [], "pockets": [], "planes": [], "outer": []}
        self.tree.clear()
        hs = self.recog["holes"]
        top = QTreeWidgetItem([_t("Bohrungen"), str(len(hs))])
        groups = {}
        for h in hs:
            groups.setdefault(round(h.diameter, 3), []).append(h)
        for d, lst in sorted(groups.items(), key=lambda kv: -kv[0]):
            th = TD.thread_for(d)
            gi = QTreeWidgetItem([f"Ø{d:g}" + (f"  (M{th[0]:g}?)" if th else ""), f"{len(lst)}×"])
            gi.setData(0, FEAT_ROLE, [h for h in lst if h.from_top] or lst)
            for h in lst:
                it = QTreeWidgetItem([h.describe() + ("" if h.from_top else _t("  · von unten")), ""])
                it.setData(0, FEAT_ROLE, h)
                gi.addChild(it)
            top.addChild(gi)
        self.tree.addTopLevelItem(top)
        ps = self.recog["pockets"]
        top2 = QTreeWidgetItem([_t("Taschen"), str(len(ps))])
        names = {"rect": _t("Rechteck"), "circle": _t("Kreis"), "slot": _t("Nut"), "free": _t("Kontur")}
        for p in ps:
            it = QTreeWidgetItem([f"{names[p.shape]}  {p.describe()}", ""])
            it.setData(0, FEAT_ROLE, p)
            top2.addChild(it)
        self.tree.addTopLevelItem(top2)
        pl = self.recog["planes"]
        top3 = QTreeWidgetItem([_t("Planflächen / Absätze"), str(len(pl))])
        for f in pl:
            it = QTreeWidgetItem([f.describe(), ""])
            it.setData(0, FEAT_ROLE, f)
            top3.addChild(it)
        self.tree.addTopLevelItem(top3)
        oc = self.recog.get("outer", [])
        top4 = QTreeWidgetItem([_t("Außenkontur"), str(len(oc))])
        for c in oc:
            it = QTreeWidgetItem([c.describe(), ""])
            it.setData(0, FEAT_ROLE, c)
            top4.addChild(it)
        self.tree.addTopLevelItem(top4)
        self.mark_item = QTreeWidgetItem([_t("Im Programm übernommen"), ""])
        self.tree.addTopLevelItem(self.mark_item)
        for t in (top, top2, top3, top4, self.mark_item):
            t.setExpanded(True)
        self.tree.resizeColumnToContents(1)
        self._set_choice(None)
        self.check_markers()

    def _picked(self, gid, add):
        m = self.model
        if m is None or self._pick_for_place(gid):
            return
        if gid < 0:
            self._set_choice(None)
            return
        kind = self.pick_kind.currentData()
        if kind == "auto":
            kind = F.auto_kind(m, gid, self.recog["holes"])
        feat = F.feature_for_face(m, gid, kind, self.recog["holes"]) if kind else None
        if feat is None:
            f = m.faces[gid]
            self.view.selected = {gid}
            self.view.update()
            self.info.setText(_t("Fläche {0}: {1} – keine passende Geometrie").format(f.index, f.kind))
            self._set_choice(None, keep_sel=True)
            return
        if isinstance(feat, F.Hole) and self.same_d.isChecked():
            feat = F.same_diameter(self.recog["holes"], feat) or [feat]
        if add and isinstance(self.current, list) and isinstance(feat, (F.Hole, list)):
            more = feat if isinstance(feat, list) else [feat]
            feat = self.current + [h for h in more if h not in self.current]
        elif add and isinstance(self.current, F.Hole) and isinstance(feat, F.Hole):
            feat = [self.current, feat]
        self._set_choice(feat)

    def _tree_clicked(self, it, _col=0):
        f = it.data(0, FEAT_ROLE)
        if f is not None:
            self._set_choice(f)

    def _reselect(self):
        cur = self.current
        if isinstance(cur, F.Hole) and self.same_d.isChecked():
            self._set_choice(F.same_diameter(self.recog["holes"], cur) or [cur])
        elif isinstance(cur, list) and cur and not self.same_d.isChecked():
            self._set_choice(cur[0])

    def _set_choice(self, feat, keep_sel=False):
        self.current = feat
        self.cycle.clear()
        if not keep_sel:
            gids = set()
            for f in (feat if isinstance(feat, list) else [feat] if feat is not None else []):
                gids |= set(f.faces)
            self.view.selected = gids
            self.view.update()
        if feat is None:
            self.btn_insert.setEnabled(False)
            if not keep_sel:
                self.info.setText(_t("Fläche im Modell anklicken oder in der Liste wählen"))
            return
        self.btn_insert.setEnabled(True)
        if isinstance(feat, (F.Hole, list)):
            hs = feat if isinstance(feat, list) else [feat]
            th = TD.thread_for(hs[0].diameter)
            if max(h.diameter for h in hs) > TD.HOLE_POCKET_D:   # große Bohrung: auch als Kreistasche
                self.cycle.addItem(_t("252 Kreistasche"), 252)
                self.cycle.addSeparator()
            for num, name in TD.DRILL_CYCLES.items():
                if num in TD.THREAD_CYCLES:
                    continue
                self.cycle.addItem(f"{num} {_t(name)}", num)
            if th:
                self.cycle.addSeparator()
                for num in TD.THREAD_CYCLES:
                    self.cycle.addItem(f"{num} {_t(TD.DRILL_CYCLES[num])}", num)
            ds = sorted({h.diameter for h in hs})
            self.info.setText(_t("{0} Bohrung(en) Ø{1}").format(len(hs), "/".join(f"{d:g}" for d in ds))
                              + "\n" + hs[0].describe())
        elif isinstance(feat, F.Pocket):
            num = POCKET_CYCLES[feat.shape]
            label = {251: _t("251 Rechtecktasche"), 252: _t("252 Kreistasche"), 253: _t("253 Nut"),
                     22: _t("SL-Kontur (14/20/22)")}[num]
            self.cycle.addItem(label, num)
            if num != 22:
                self.cycle.addItem(_t("SL-Kontur (14/20/22)"), 22)
            self.info.setText(_t("Tasche: {0}").format(feat.describe()))
        elif isinstance(feat, F.PlaneFace):
            self.cycle.addItem(_t("232 Planen"), 232)
            self.info.setText(_t("Planfläche: {0}").format(feat.describe()))
        elif isinstance(feat, F.ContourFeature):
            if feat.inside:
                self.cycle.addItem(_t("SL-Kontur innen (14/20/22)"), 22)
            self.cycle.addItem(_t("Konturzug 25 (außen)") if not feat.inside else _t("Nur Kontur (LBL)"),
                               25 if not feat.inside else 0)
            self.info.setText(_t("Kontur: {0}").format(feat.describe()))

    # ---------------------------------------------------------------- Einfügen
    def snippet(self, feat=None, cycle=None) -> TD.Snippet | None:
        feat = feat if feat is not None else self.current
        cycle = cycle if cycle is not None else self.cycle.currentData()
        text = self.pws.text()
        lbl = TD.next_label(text)
        if isinstance(feat, (F.Hole, list)):
            hs = feat if isinstance(feat, list) else [feat]
            return TD.holes_snippet(hs, int(cycle or 200))
        if isinstance(feat, F.Pocket):
            if cycle == 22 and feat.shape != "free":
                return TD.sl_snippet(feat.outline, feat.islands, feat.ztop, feat.zfloor, lbl, _t("Kontur-Tasche"),
                                     [feat])
            return TD.pocket_snippet(feat, lbl)
        if isinstance(feat, F.PlaneFace):
            return TD.plane_snippet(feat, TD.stock_top(text))
        if isinstance(feat, F.ContourFeature):
            if cycle == 0:
                c = feat.contours[0]
                lines = TD.contour_lines(c if c.area > 0 else c.reversed(), lbl, "RL")
                return TD.Snippet([TD.marker("Kontur", [feat]), f"; Kontur in LBL {lbl}"], lines, "LBL")
            return TD.contour_snippet(feat, lbl)
        return None

    def _ensure_doc(self):
        """Kein Programm offen: neues Dialogprogramm anlegen, benannt nach der CAD-Datei
        (TEIL.step → TEIL.h im Programmordner, bei Bedarf TEIL_2.h …), damit es gespeichert werden kann."""
        ctrl = self.ctrl
        if getattr(ctrl, "current_doc", None) is not None or not hasattr(ctrl, "open_in_editor"):
            return getattr(ctrl, "current_doc", None)
        import re

        from ..dialog.format import new_program

        stem = os.path.splitext(os.path.basename(self.model_path or ""))[0] or "CAD"
        stem = re.sub(r"[^\w\-]+", "_", stem).strip("_") or "CAD"
        folder = getattr(ctrl, "program_dir", "") or os.path.dirname(self.model_path or ".")
        path, k = os.path.join(folder, stem + ".h"), 2
        while os.path.exists(path):
            path, k = os.path.join(folder, f"{stem}_{k}.h"), k + 1
        old = self.pws.text().strip()
        name = os.path.splitext(os.path.basename(path))[0].upper()   # BEGIN PGM = Dateiname
        text = old + "\n" if "BEGIN PGM" in old.upper() else new_program(name)
        if "BEGIN PGM" not in old.upper() and self.model is not None:   # Rohteil = Begrenzungsquader des Modells
            from ..cad.stock import blk_form_lines

            l1, l2 = blk_form_lines({"min": tuple(self.model.lo), "max": tuple(self.model.hi)})
            text = f"0 BEGIN PGM {name} MM\n1 {l1}\n2 {l2}\n3 END PGM {name} MM\n"
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        ctrl.open_in_editor(path)
        if hasattr(ctrl, "notify"):
            ctrl.notify("info", _t("Neues Programm {0} angelegt").format(os.path.basename(path)))
        return getattr(ctrl, "current_doc", None)

    def insert(self):
        if self.model is None or self.current is None:
            return
        self._ensure_doc()
        snip = self.snippet()
        if snip is None:
            return
        doc = getattr(self.ctrl, "current_doc", None)
        header = TD.model_line(self.model_path, self.model.placement, self.model.digest or "",
                               getattr(doc, "path", None))
        new, line = TD.insert_into(self.pws.text(), self.pws.current_line(), snip, header)
        # Cursor auf die erste Zeile des Zyklus (Formular zeigt ihn); weiteres Einfügen kommt hinter die Gruppe
        self._set_program(new, line + 1)
        self.status.setText(_t("Eingefügt: {0}").format(snip.title))
        self.check_markers()

    def _set_program(self, text, goto_line):
        from PyQt5.QtGui import QTextCursor

        ed = self.pws.edit
        c = QTextCursor(ed.document())
        c.beginEditBlock()
        c.select(QTextCursor.Document)
        c.insertText(text)
        c.endEditBlock()
        if goto_line is not None:
            blk = ed.document().findBlockByNumber(goto_line)
            if blk.isValid():
                ed.setTextCursor(QTextCursor(blk))

    # ---------------------------------------------------------------- Programm ↔ Modell
    def sync_program(self):
        """Programm gewechselt: steht ein CAD-Modell im Kopf, dieses (mit Lage) laden."""
        text = self.pws.text()
        found = TD.find_model_line(text)
        doc = getattr(self.ctrl, "current_doc", None)
        self.view.stock = self._stock()
        if not found:
            self.check_markers()
            return
        _i, rel, rest = found
        base = os.path.dirname(os.path.abspath(getattr(doc, "path", "") or "."))
        path = rel if os.path.isabs(rel) else os.path.join(base, rel)
        pl = Placement.from_text(rest)
        if os.path.abspath(path) == os.path.abspath(self.model_path or "") and self.model is not None:
            self._show_placement(pl)
            self._placement_changed()
            return
        if not os.path.isfile(path):
            self.status.setText(_t("CAD-Modell nicht gefunden: {0}").format(rel))
            return
        if self.isVisible():
            self.load(path, pl)

    def _program_edited(self):
        if self.model is not None:
            self.check_markers()

    def check_markers(self):
        """Markierungen im Programm gegen das geladene Modell prüfen (✔ vorhanden / ⚠ geändert)."""
        import re

        text = self.pws.text()
        marks = TD.markers(text)
        item = getattr(self, "mark_item", None)
        if item is None:
            return []
        item.takeChildren()
        sigs = self._all_signatures()
        out = []
        found = TD.find_model_line(text)
        changed_file = False
        if found and self.model is not None and self.model.digest:
            m = re.search(r"PRUEF\s+([0-9a-f]+)", found[2])
            changed_file = bool(m) and not self.model.digest.startswith(m.group(1))
        for line, what, ss in marks:
            ok = all(s in sigs for s in ss) if self.model is not None else None
            out.append((line, what, ok))
            it = QTreeWidgetItem([f"{line}: {what}", "–" if ok is None else ("✔" if ok else "⚠")])
            if ok is False:
                it.setToolTip(0, _t("Diese Geometrie gibt es im Modell so nicht mehr – Zyklus prüfen"))
                it.setForeground(0, QColor(self.ctrl.palette.error) if hasattr(self.ctrl, "palette") else QColor("red"))
            item.addChild(it)
        bad = [o for o in out if o[2] is False]
        item.setText(1, f"{len(out)}" + (f" · ⚠{len(bad)}" if bad else ""))
        if (bad or changed_file) and self.model is not None:
            key = (self.model_path, len(bad), changed_file)
            if key != getattr(self, "_warned", None):
                self._warned = key
                msg = _t("CAD-Modell geändert: {0} übernommene Geometrie(n) nicht mehr gefunden – Zyklen prüfen").format(
                    len(bad)) if bad else _t("CAD-Modell-Datei wurde geändert – übernommene Werte prüfen")
                self.ctrl.notify("error", msg)   # rot in den Meldungen: Zyklen prüfen
        return out

    def _all_signatures(self) -> dict:
        if self.model is None:
            return {}
        key = (id(self.model), self.model.placement.to_text())
        if getattr(self, "_sig_key", None) == key:
            return self._sig_cache
        out = {}
        for h in self.recog["holes"]:
            out[h.signature()] = h
        for p in self.recog["pockets"]:
            out[p.signature()] = p
        for f in self.recog["planes"]:
            out[f.signature()] = f
        for c in self.recog.get("outer", []):
            out[c.signature()] = c
        m = self.model
        for f in m.faces:   # Konturen und Planflächen beliebiger Flächen
            if f.horizontal:
                for k in ("contour", "plane", "pocket"):
                    ft = F.feature_for_face(m, f.gid, k, self.recog["holes"])
                    if ft is not None:
                        out.setdefault(ft.signature(), ft)
        self._sig_key, self._sig_cache = key, out
        return out

    def focus_signatures(self, sigs):
        """Formular steht auf einem Zyklus aus dem Modell: zugehörige Flächen grün markieren."""
        if self.model is None:
            return
        allsig = self._all_signatures() if sigs else {}
        gids = set()
        for s in sigs or []:
            f = allsig.get(s)
            if f is not None:
                gids |= set(f.faces)
        if gids != self.view.marked:
            self.view.marked = gids
            self.view.update()

    def showEvent(self, e):
        super().showEvent(e)
        if self.model is None or self._loaded_for is not getattr(self.ctrl, "current_doc", None):
            self.sync_program()
