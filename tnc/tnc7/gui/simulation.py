"""Arbeitsbereich Simulation: Werkzeugbahn und Rohteil (BLK FORM) in 3D.

Stufe 1 (jetzt): Linienmodell (Eilgang gestrichelt, Vorschub durchgezogen),
abgefahrene Bahn hervorgehoben, Werkzeug an aktueller Position.
Stufe 2 (Roadmap): Abtragssimulation (Dexel) und Maschinenmodell mit
Kollisionsprüfung - siehe ARCHITEKTUR.md.
"""

from __future__ import annotations

import math

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import QButtonGroup, QPushButton, QVBoxLayout, QWidget

from .frame import Workspace

VIEWS = {"ISO": (-35.0, 30.0), "Oben": (0.0, 90.0), "Vorne": (0.0, 0.0), "Seite": (-90.0, 0.0)}


class SimView(QWidget):
    def __init__(self, pal):
        super().__init__()
        self.pal = pal
        self.setMinimumSize(300, 240)
        self.az, self.el = VIEWS["ISO"]
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self.moves = []
        self.stock = None
        self.done_line = -1  # Bewegungen bis einschließlich dieser G-Code-Zeile gelten als gefahren
        self.tool_pos = None
        self.tool_radius = 3.0
        self._drag = None
        self._fit = 1.0
        self._center = (0.0, 0.0, 0.0)
        self.setMouseTracking(False)
        self.set_data([], None, None)

    def set_data(self, moves, stock, bounds):
        self.moves = moves or []
        self.stock = stock
        pts = []
        if stock and "min" in stock and "max" in stock:
            pts += [stock["min"], stock["max"]]
        if bounds:
            pts += list(bounds)
        if not pts:
            pts = [(0, 0, 0), (100, 100, 50)]
        mn = [min(p[i] for p in pts) for i in range(3)]
        mx = [max(p[i] for p in pts) for i in range(3)]
        self._center = tuple((a + b) / 2 for a, b in zip(mn, mx))
        self._fit = max(max(b - a for a, b in zip(mn, mx)), 1.0)
        self.update()

    def set_view(self, name):
        self.az, self.el = VIEWS[name]
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self.update()

    # Projektion -------------------------------------------------------------
    def _proj(self, p):
        x, y, z = p[0] - self._center[0], p[1] - self._center[1], p[2] - self._center[2]
        a, e = math.radians(self.az), math.radians(self.el)
        x1 = x * math.cos(a) - y * math.sin(a)
        y1 = x * math.sin(a) + y * math.cos(a)
        sx = x1
        sy = z * math.cos(e) + y1 * math.sin(e)
        s = min(self.width(), self.height()) * 0.55 / self._fit * self.zoom
        return QPointF(self.width() / 2 + sx * s + self.pan.x(), self.height() / 2 - sy * s + self.pan.y())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bg = QColor(self.pal.editor_bg)
        p.fillRect(self.rect(), bg)
        self._axes(p)
        if self.stock and "min" in self.stock and "max" in self.stock:
            self._box(p, self.stock["min"], self.stock["max"])
        rapid = QPen(QColor("#d28a1e"), 1, Qt.DashLine)
        feed = QPen(QColor(self.pal.accent), 1.4)
        done = QPen(QColor(self.pal.ok), 2.0)
        for mv in self.moves:
            if mv.line <= self.done_line and self.done_line >= 0:
                p.setPen(done)
            else:
                p.setPen(rapid if mv.kind == "rapid" else feed)
            pts = [self._proj(q) for q in mv.points]
            p.drawPolyline(QPolygonF(pts))
        if self.tool_pos is not None:
            self._tool(p, self.tool_pos)
        p.setPen(QColor(self.pal.text_dim))
        p.drawText(8, self.height() - 8, f"Bewegungen: {len(self.moves)}   "
                                         f"Ziehen: drehen · Rechts/Mitte: verschieben · Rad: Zoom")
        p.end()

    def _axes(self, p):
        o = (self._center[0] - self._fit * 0.6, self._center[1] - self._fit * 0.6, self._center[2] - self._fit * 0.3)
        L = self._fit * 0.12
        for d, c, t in (((L, 0, 0), "#d23b2f", "X"), ((0, L, 0), "#2e9a47", "Y"), ((0, 0, L), "#1f6fc5", "Z")):
            a = self._proj(o)
            b = self._proj((o[0] + d[0], o[1] + d[1], o[2] + d[2]))
            p.setPen(QPen(QColor(c), 2))
            p.drawLine(a, b)
            p.drawText(b + QPointF(3, -3), t)

    def _box(self, p, mn, mx):
        c = [(x, y, z) for x in (mn[0], mx[0]) for y in (mn[1], mx[1]) for z in (mn[2], mx[2])]
        edges = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]
        top = QPolygonF([self._proj(c[i]) for i in (1, 3, 7, 5)])
        fill = QColor(self.pal.text_dim)
        fill.setAlpha(28)
        p.setBrush(fill)
        p.setPen(Qt.NoPen)
        p.drawPolygon(top)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(self.pal.text_dim), 1.2))
        for a, b in edges:
            p.drawLine(self._proj(c[a]), self._proj(c[b]))

    def _tool(self, p, pos):
        r = self.tool_radius
        tip = self._proj(pos)
        top = self._proj((pos[0], pos[1], pos[2] + r * 6))
        left = self._proj((pos[0] - r, pos[1], pos[2] + r * 6))
        right = self._proj((pos[0] + r, pos[1], pos[2] + r * 6))
        col = QColor(self.pal.warn)
        col.setAlpha(170)
        p.setBrush(col)
        p.setPen(QPen(QColor("#555"), 1))
        p.drawPolygon(QPolygonF([left, right, tip]))
        p.drawLine(top, tip)

    # Maus -------------------------------------------------------------------
    def mousePressEvent(self, e):
        self._drag = (e.pos(), e.button(), self.az, self.el, QPointF(self.pan))

    def mouseMoveEvent(self, e):
        if not self._drag:
            return
        start, btn, az, el, pan = self._drag
        d = e.pos() - start
        if btn == Qt.LeftButton:
            self.az = az + d.x() * 0.4
            self.el = max(-90.0, min(90.0, el + d.y() * 0.4))
        else:
            self.pan = pan + QPointF(d.x(), d.y())
        self.update()

    def mouseReleaseEvent(self, e):
        self._drag = None

    def wheelEvent(self, e):
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        self.zoom = max(0.1, min(50.0, self.zoom * f))
        self.update()


class SimulationWS(Workspace):
    title = "Simulation"
    key = "simulation"

    def __init__(self, ctrl, follow_machine=False):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.follow_machine = follow_machine
        grp = QButtonGroup(self)
        for i, name in enumerate(VIEWS):
            b = QPushButton(name)
            b.setCheckable(True)
            b.setChecked(i == 0)
            grp.addButton(b)
            b.clicked.connect(lambda _=False, n=name: self.view.set_view(n))
            self.head_tools.addWidget(b)
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(0, 0, 0, 0)
        self.view = SimView(ctrl.palette)
        lay.addWidget(self.view)

    def set_program(self, doc):
        if doc is None:
            self.view.set_data([], None, None)
            return
        stock = doc.result.stock if doc.result else None
        trace = doc.trace
        self.view.set_data(trace.moves if trace else [], stock, trace.bounds if trace else None)

    def set_progress(self, gcode_line):
        self.view.done_line = gcode_line
        self.view.update()

    def on_state(self, st):
        if self.follow_machine:
            pos = (st.actual[0], st.actual[1], st.actual[2])
            if pos != self.view.tool_pos:
                self.view.tool_pos = pos
                self.view.update()
