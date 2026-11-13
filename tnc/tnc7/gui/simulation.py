"""Arbeitsbereich Simulation.

Ansichten (wie TNC-Simulation):
  * Linien     – Werkzeugbahn (Eilgang gestrichelt), abgefahrene Bahn grün, Werkzeug live
  * Werkstück  – Abtragssimulation (Höhenfeld), optional Soll-Ist-Vergleich mit STL
  * Maschine   – Maschinenmodell mit Achsstellung (aus tnc7.machines)
"""

from __future__ import annotations

import math

import numpy as np
from PyQt5.QtCore import QPointF, Qt, QTimer
from PyQt5.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import QButtonGroup, QComboBox, QFileDialog, QPushButton, QVBoxLayout, QWidget

from ..sim.dexel import ToolShape, ZMap, load_stl, render, target_heights
from .frame import Workspace

VIEWS = {"ISO": (-35.0, 30.0), "Oben": (0.0, 90.0), "Vorne": (0.0, 0.0), "Seite": (-90.0, 0.0)}


class SimView(QWidget):
    zmap_version = 0

    def __init__(self, pal):
        super().__init__()
        self.pal = pal
        self.setMinimumSize(300, 240)
        self.az, self.el = VIEWS["ISO"]
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self.moves = []
        self.stock = None
        self.done_line = -1
        self.tool_pos = None
        self.tool_radius = 3.0
        self.mode = "lines"
        self.zmap: ZMap | None = None
        self.diff = None
        self.machine = None
        self.joints = {"X": 0.0, "Y": 0.0, "Z": 0.0, "B": 0.0}
        self.tool_len = 0.0
        self.show_paths = True
        self._img = None
        self._img_key = None
        self._drag = None
        self._fit = 1.0
        self._center = (0.0, 0.0, 0.0)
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
        self._img_key = None
        self.update()

    def set_view(self, name):
        self.az, self.el = VIEWS[name]
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self._img_key = None
        self.update()

    # Projektion -------------------------------------------------------------
    def _scale(self, fit=None):
        return min(self.width(), self.height()) * 0.55 / (fit or self._fit) * self.zoom

    def _proj(self, p, center=None, fit=None):
        c = center or self._center
        x, y, z = p[0] - c[0], p[1] - c[1], p[2] - c[2]
        a, e = math.radians(self.az), math.radians(self.el)
        x1 = x * math.cos(a) - y * math.sin(a)
        y1 = x * math.sin(a) + y * math.cos(a)
        s = self._scale(fit)
        return QPointF(self.width() / 2 + x1 * s + self.pan.x(),
                       self.height() / 2 - (z * math.cos(e) + y1 * math.sin(e)) * s + self.pan.y())

    def _depth(self, p, center):
        x, y, z = p[0] - center[0], p[1] - center[1], p[2] - center[2]
        a, e = math.radians(self.az), math.radians(self.el)
        y1 = x * math.sin(a) + y * math.cos(a)
        return y1 * math.cos(e) - z * math.sin(e)

    def _depth_many(self, P, center):
        a, e = math.radians(self.az), math.radians(self.el)
        Q = P - np.asarray(center)
        y1 = Q[..., 0] * math.sin(a) + Q[..., 1] * math.cos(a)
        return y1 * math.cos(e) - Q[..., 2] * math.sin(e)

    def _proj_many(self, P, center, fit):
        """Bildschirmpunkte (…, 2) für viele 3D-Punkte (vektorisiert wie _proj)."""
        a, e = math.radians(self.az), math.radians(self.el)
        Q = P - np.asarray(center)
        x1 = Q[..., 0] * math.cos(a) - Q[..., 1] * math.sin(a)
        y1 = Q[..., 0] * math.sin(a) + Q[..., 1] * math.cos(a)
        sc = self._scale(fit)
        sx = self.width() / 2 + x1 * sc + self.pan.x()
        sy = self.height() / 2 - (Q[..., 2] * math.cos(e) + y1 * math.sin(e)) * sc + self.pan.y()
        return np.stack([sx, sy], axis=-1)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(self.pal.editor_bg))
        if self.mode == "machine" and self.machine is not None:
            self._paint_machine(p)
            p.end()
            return
        self._axes(p)
        if self.mode == "work" and self.zmap is not None:
            self._paint_zmap(p)
        elif self.stock and "min" in self.stock and "max" in self.stock:
            self._box(p, self.stock["min"], self.stock["max"])
        if self.show_paths or self.mode == "lines":
            rapid = QPen(QColor("#d28a1e"), 1, Qt.DashLine)
            feed = QPen(QColor(self.pal.accent), 1.2 if self.mode == "lines" else 0.6)
            done = QPen(QColor(self.pal.ok), 2.0 if self.mode == "lines" else 0.8)
            for mv in self.moves:
                if self.mode == "work" and mv.kind == "rapid":
                    continue
                p.setPen(done if (0 <= self.done_line and mv.line <= self.done_line)
                         else (rapid if mv.kind == "rapid" else feed))
                p.drawPolyline(QPolygonF([self._proj(q) for q in mv.points]))
        if self.tool_pos is not None:
            self._tool(p, self.tool_pos)
        p.setPen(QColor(self.pal.text_dim))
        txt = f"Bewegungen: {len(self.moves)}"
        if self.mode == "work" and self.zmap is not None:
            txt += f"   Abtrag {self.zmap.removed_volume() / 1000:.1f} cm³   Raster {self.zmap.res:.2f} mm"
            if self.diff is not None:
                txt += "   Soll-Ist: gelb/rot = Restmaterial, blau = zu tief"
        p.drawText(8, self.height() - 8, txt + "   · Ziehen: drehen · Rechts: verschieben · Rad: Zoom")
        p.end()

    def _paint_zmap(self, p):
        w, h = max(self.width(), 1), max(self.height(), 1)
        q = 2 if self._drag else 1
        key = (w, h, self.az, self.el, self.zoom, self.pan.x(), self.pan.y(), q, id(self.zmap),
               SimView.zmap_version, id(self.diff))
        if key != self._img_key:
            img = render(self.zmap, w // q, h // q, self.az, self.el, self._scale() / q, self._center,
                         (self.pan.x() / q, self.pan.y() / q), self.diff)
            self._img_arr = np.ascontiguousarray(img)
            self._img = QImage(self._img_arr.data, w // q, h // q, 4 * (w // q), QImage.Format_RGBA8888)
            self._img_key = key
        p.drawImage(self.rect(), self._img)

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
        col.setAlpha(190)
        p.setBrush(col)
        p.setPen(QPen(QColor("#555"), 1))
        p.drawPolygon(QPolygonF([left, right, tip]))
        p.drawLine(top, tip)

    # Maschinenansicht ---------------------------------------------------------
    def _paint_machine(self, p):
        from ..machines import Part
        from ..sim.machinecheck import link_transform, tool_part

        m = self.machine
        faces = []
        center, fit = tuple(m.view_center), m.view_size
        parts = list(m.parts) + [tool_part(max(self.tool_len, 60.0), max(self.tool_radius, 4.0))]
        light = np.array((-0.3, -0.5, 0.8)) / np.linalg.norm((-0.3, -0.5, 0.8))
        for part in parts:
            R, t = link_transform(m, part.link, self.joints)
            if part.shape == "mesh":  # CAD-Netz: vektorisiert transformieren und schattieren
                tri = part.mesh(coarse=True) @ R.T + t
                n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
                ln = np.linalg.norm(n, axis=1)
                ln[ln == 0] = 1.0
                shade = 0.5 + 0.5 * np.abs((n / ln[:, None]) @ light)
                depth = self._depth_many(tri.mean(axis=1), center)
                scr = self._proj_many(tri, center, fit)
                col = part.color
                for k in range(len(tri)):
                    faces.append((depth[k], scr[k], col, shade[k]))
                continue
            for poly in _part_faces(part):
                pts = [tuple(R @ np.array(v) + t) for v in poly]
                n = np.cross(np.subtract(pts[1], pts[0]), np.subtract(pts[2], pts[0]))
                ln = np.linalg.norm(n) or 1.0
                shade = 0.55 + 0.45 * abs(np.dot(n / ln, (-0.3, -0.5, 0.8)))
                col = part.color if part.name != "Werkzeug" else (0.85, 0.2, 0.15)
                faces.append((self._depth(np.mean(pts, axis=0), center), pts, col, shade))
        if self.stock and "min" in self.stock:  # Rohteil auf dem Tisch (fährt mit X/Y)
            from ..sim.machinecheck import default_datum
            mn, mx = self.stock["min"], self.stock["max"]
            datum = default_datum(m, self.stock)
            sh = (datum[0] - self.joints["X"], datum[1] - self.joints["Y"], datum[2])
            box = (mn[0] + sh[0], mn[1] + sh[1], mn[2] + sh[2], mx[0] + sh[0], mx[1] + sh[1], mx[2] + sh[2])
            for poly in _part_faces(Part("Rohteil", "base", "box", box)):
                faces.append((self._depth(np.mean(poly, axis=0), center), poly, (0.66, 0.71, 0.78), 0.9))
            fh = getattr(m, "fixture_height", 0.0)
            if fh > 0:  # Spannmittel unter dem Rohteil (vereinfacht als Block)
                vb = (box[0] + 5, box[1] - 10, box[2] - fh, box[3] - 5, box[4] + 10, box[2])
                for poly in _part_faces(Part("Spannmittel", "base", "box", vb)):
                    faces.append((self._depth(np.mean(poly, axis=0), center), poly, (0.35, 0.45, 0.62), 0.9))
        faces.sort(key=lambda f: -f[0])
        p.setPen(QPen(QColor(0, 0, 0, 60), 0.6) if len(faces) < 1500 else Qt.NoPen)
        for _, pts, col, shade in faces:
            p.setBrush(QColor(int(col[0] * 255 * shade), int(col[1] * 255 * shade), int(col[2] * 255 * shade)))
            if isinstance(pts, np.ndarray) and pts.shape[-1] == 2:  # schon projiziert (Netz)
                p.drawPolygon(QPolygonF([QPointF(float(x), float(y)) for x, y in pts]))
            else:
                p.drawPolygon(QPolygonF([self._proj(v, center, fit) for v in pts]))
        p.setPen(QColor(self.pal.text_dim))
        j = self.joints
        p.drawText(8, self.height() - 8, f"{m.name}   X {j['X']:.1f}  Y {j['Y']:.1f}  Z {j['Z']:.1f}  B {j['B']:.1f}°")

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
        self.update()

    def wheelEvent(self, e):
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        self.zoom = max(0.1, min(50.0, self.zoom * f))
        self.update()


def _part_faces(part):
    """Flächen eines Bauteils (Quader oder Zylinder als 16-Eck-Prisma) im Glied-System."""
    d = part.dims
    if part.shape == "box":
        x1, y1, z1, x2, y2, z2 = d
        c = [(x, y, z) for x in (x1, x2) for y in (y1, y2) for z in (z1, z2)]
        idx = [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)]
        return [[c[i] for i in f] for f in idx]
    n = 16
    ox, oy, oz = part.origin
    ang = [2 * math.pi * k / n for k in range(n)]
    if part.shape == "cyl_z":
        a1, r1, a2, r2 = d
        b = [(ox + r1 * math.cos(a), oy + r1 * math.sin(a), oz + a1) for a in ang]
        t = [(ox + r2 * math.cos(a), oy + r2 * math.sin(a), oz + a2) for a in ang]
    elif part.shape == "cyl_y":
        a1, r, a2 = d
        b = [(ox + r * math.cos(a), oy + a1, oz + r * math.sin(a)) for a in ang]
        t = [(ox + r * math.cos(a), oy + a2, oz + r * math.sin(a)) for a in ang]
    else:
        a1, r, a2 = d
        b = [(ox + a1, oy + r * math.cos(a), oz + r * math.sin(a)) for a in ang]
        t = [(ox + a2, oy + r * math.cos(a), oz + r * math.sin(a)) for a in ang]
    faces = [b, t]
    for k in range(n):
        faces.append([b[k], b[(k + 1) % n], t[(k + 1) % n], t[k]])
    return faces


class SimulationWS(Workspace):
    title = "Simulation"
    key = "simulation"

    def __init__(self, ctrl, follow_machine=False):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.follow_machine = follow_machine
        self.mode_box = QComboBox()
        self.mode_box.addItems(["Linien", "Werkstück", "Maschine"])
        self.mode_box.currentIndexChanged.connect(self._mode_changed)
        self.head_tools.addWidget(self.mode_box)
        grp = QButtonGroup(self)
        for i, name in enumerate(VIEWS):
            b = QPushButton(name)
            b.setCheckable(True)
            b.setChecked(i == 0)
            grp.addButton(b)
            b.clicked.connect(lambda _=False, n=name: self.view.set_view(n))
            self.head_tools.addWidget(b)
        self.btn_target = QPushButton("Soll-Ist…")
        self.btn_target.clicked.connect(self._load_target)
        self.head_tools.addWidget(self.btn_target)
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(0, 0, 0, 0)
        self.view = SimView(ctrl.palette)
        self.view.machine = getattr(ctrl, "machine", None)
        lay.addWidget(self.view)
        self.doc = None
        self.target_tris = None
        self._pending = QTimer(self)
        self._pending.setSingleShot(True)
        self._pending.timeout.connect(self._compute_zmap)

    def set_mode(self, name):
        self.mode_box.setCurrentIndex({"lines": 0, "work": 1, "machine": 2}[name])

    def _mode_changed(self, idx):
        self.view.mode = ("lines", "work", "machine")[idx]
        if self.view.mode == "work" and self.view.zmap is None:
            self._compute_zmap()
        self.view.update()

    def set_program(self, doc):
        self.doc = doc
        if doc is None:
            self.view.set_data([], None, None)
            self.view.zmap = None
            return
        stock = doc.result.stock if doc.result else None
        trace = doc.trace
        self.view.set_data(trace.moves if trace else [], stock, trace.bounds if trace else None)
        self.view.zmap = None
        if self.view.mode == "work":
            self._pending.start(150)

    def _tools(self):
        return {t: ToolShape.from_table(d) for t, d in getattr(self.ctrl, "tools", {}).items()}

    def _compute_zmap(self, upto_line=None):
        doc = self.doc
        st = doc.result.stock if (doc and doc.result) else None
        if not doc or not doc.trace or not st or "max" not in st:
            return
        zm = ZMap.from_stock(st["min"], st["max"])
        moves = doc.trace.moves
        if upto_line is not None and upto_line >= 0:
            moves = [m for m in moves if m.line <= upto_line]
        zm.run(moves, self._tools())
        self.view.zmap = zm
        SimView.zmap_version += 1
        self.view.diff = None
        if self.target_tris is not None:
            self.view.diff = zm.h - target_heights(zm, self.target_tris)
        if zm.events and hasattr(self.ctrl, "add_sim_findings"):
            self.ctrl.add_sim_findings(doc, [(e.line, e.text) for e in zm.events])
        self.view.update()

    def _load_target(self):
        path, _ = QFileDialog.getOpenFileName(self, "Fertigteil (STL) laden", "", "STL (*.stl *.STL)")
        if path:
            self.load_target(path)

    def load_target(self, path):
        try:
            self.target_tris = load_stl(path)
        except Exception as e:  # Datei unlesbar
            self.ctrl.notify("error", f"STL nicht lesbar: {e}")
            return
        self.set_mode("work")
        self._compute_zmap()
        self.ctrl.notify("info", f"Soll-Ist-Vergleich mit {path.split('/')[-1]}")

    def set_progress(self, gcode_line):
        """Programmlauf: Abtrag fortlaufend bis zur aktuellen Zeile (nur neue Bewegungen)."""
        self.view.done_line = gcode_line
        if self.view.mode == "work" and self.doc is not None and self.doc.trace:
            moves = self.doc.trace.moves
            if self.view.zmap is None or getattr(self, "_run_doc", None) is not self.doc:
                st = self.doc.result.stock if self.doc.result else None
                if not st or "max" not in st:
                    return
                self.view.zmap = ZMap.from_stock(st["min"], st["max"])
                self._run_doc, self._idx = self.doc, 0
            # bis zur ersten Bewegung der aktuellen Zeile vorrücken (Wiederholungen laufen der Reihe nach)
            j = self._idx
            while j < len(moves) and moves[j].line != gcode_line:
                j += 1
            if j < len(moves) and j > self._idx:
                self.view.zmap.run(moves, self._tools(), self._idx, j)
                self._idx = j
                SimView.zmap_version += 1
        self.view.update()

    def set_cursor(self, gcode_line):
        """Programmieren: Werkzeug und Maschine an der Position des Cursorsatzes zeigen."""
        if not self.doc or not self.doc.trace:
            return
        last = None
        for mv in self.doc.trace.moves:
            if mv.line <= gcode_line:
                last = mv
        if last is None:
            return
        q = last.points[-1]
        self.view.tool_pos = q[:3]
        m = self.view.machine
        if m is not None:
            from ..sim.machinecheck import default_datum

            d = default_datum(m, self.doc.result.stock if self.doc.result else None)
            td = getattr(self.ctrl, "tools", {}).get(last.tool, {})
            self.view.tool_len = float(td.get("L", 0.0))
            self.view.tool_radius = float(td.get("R", 3.0))
            self.view.joints = {"X": q[0] + d[0], "Y": q[1] + d[1], "Z": q[2] + d[2] + self.view.tool_len,
                                "B": q[4] if len(q) > 4 else 0.0}
        self.view.update()

    def on_state(self, st):
        if self.follow_machine:
            pos = (st.actual[0], st.actual[1], st.actual[2])
            j = {"X": st.machine[0], "Y": st.machine[1], "Z": st.machine[2], "B": st.machine[4]}
            if pos != self.view.tool_pos or j != self.view.joints:
                self.view.tool_pos = pos
                self.view.joints = j
                self.view.tool_len = st.tool_length
                self.view.update()
