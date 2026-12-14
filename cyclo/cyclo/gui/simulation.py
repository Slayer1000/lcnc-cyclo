"""Arbeitsbereich Simulation.

Ansichten (wie Steuerungssimulation):
  * Linien     – Werkzeugbahn (Eilgang gestrichelt), abgefahrene Bahn grün, Werkzeug live
  * Werkstück  – Abtragssimulation (Höhenfeld), optional Soll-Ist-Vergleich mit STL
  * Maschine   – Maschinenmodell mit Achsstellung (aus cyclo.machines)
"""

from __future__ import annotations

from ..i18n import N_, _t

import math

import numpy as np
import time

from PyQt5.QtCore import QObject, QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..sim.dexel import ToolShape, ZMap, load_stl, render, target_heights, zmap_for
from ..sim.timing import Timeline, build_timeline, fmt_time
from .frame import Workspace

VIEWS = {"ISO": (-35.0, 30.0), "Oben": (0.0, 90.0), "Vorne": (0.0, 0.0), "Seite": (-90.0, 0.0)}
_VIEW_NAMES = (N_("Oben"), N_("Vorne"), N_("Seite"))   # Anzeige über _t()


def display_zmap(zm: ZMap, diff=None, max_cells: int = 400_000):
    """``zm`` zum Zeichnen verkleinert (ab ``max_cells`` Zellen): je Block die tiefste Höhe, damit schmale
    Nuten und Bohrungen sichtbar bleiben. Werkzeugkarte und Soll-Ist werden mit verkleinert.
    Das Ergebnis wird je ``zm``-Stand zwischengespeichert."""
    n = zm.h.size
    if n <= max_cells:
        return zm, diff
    k = int(math.ceil(math.sqrt(n / max_cells)))
    key = (id(zm), SimView.zmap_version, k, id(diff))
    cache = getattr(display_zmap, "_cache", None)
    if cache is not None and cache[0] == key:
        return cache[1], cache[2]
    ny, nx = zm.h.shape
    py, px = (-ny) % k, (-nx) % k

    def blocks(a, fill):
        a = np.pad(a, ((0, py), (0, px)), constant_values=fill)
        return a.reshape((ny + py) // k, k, (nx + px) // k, k)

    with np.errstate(all="ignore"):
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)  # Blöcke ganz ohne Material -> NaN
            h = np.nanmin(blocks(zm.h, np.nan), axis=(1, 3)).astype(np.float32)
    small = ZMap(zm.x0, zm.y0, zm.res * k, h.shape[1], h.shape[0], zm.ztop, zm.zbot)
    small.h = h
    small.frame = getattr(zm, "frame", None)
    small.floor = getattr(zm, "floor", None)
    tid = getattr(zm, "tid", None)
    small.tid = tid[::k, ::k][:h.shape[0], :h.shape[1]].copy() if tid is not None else None
    d = diff[::k, ::k][:h.shape[0], :h.shape[1]] if diff is not None else None
    display_zmap._cache = (key, small, d)
    return small, d


class SimView(QWidget):
    RENDER_MIN_S = 0.25  # Abtragsbild beim Abspielen höchstens 4× je Sekunde neu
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
        self.fixture = None
        self.joints = {"X": 0.0, "Y": 0.0, "Z": 0.0, "A": 0.0, "B": 0.0, "C": 0.0}
        self.tool_axis = None       # Werkzeugachse im Werkstück (Tischdrehachsen), sonst aus tool_b
        self.tool_len = 0.0
        self.holder = None          # Halterkontur des aktuellen Werkzeugs (Maschinenansicht)
        self.tool_display = "arrow"  # Werkzeug in Linien/Werkstück: arrow | tool | holder
        self.tool_data = None       # Werkzeugdaten (R, L, TYPE, LCUTS …) für die Körperanzeige
        self.tool_b = 0.0
        self.show_holder = True
        self.show_paths = True
        self.show_stock_frame = False   # Rohteilrahmen über dem Werkstück
        self.color_by_tool = False      # bearbeitete Flächen je Werkzeug einfärben
        self.section = None             # ("X" | "Y", Wert): Schnittansicht
        self.limit = None  # Programm-Test: nur moves[:limit] zeichnen (None = alle)
        self.envelope = None  # (min, max) Verfahrweg der Werkzeugspitze in Programmkoordinaten
        self.show_envelope = False
        self.datum_label = ""  # z. B. "0 (G54)" – Nullpunkt des Programms
        self.envelope_info = ""
        self.tool_lengths = {}  # T -> L, damit jede Bewegung mit ihrem Werkzeug gegen Z geprüft wird
        self._img = None
        self._img_key = None
        self._render_s = 0.0
        self._render_at = 0.0
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.timeout.connect(self.update)
        self._poly_key = None
        self._polys = []
        self._drag = None
        self._fit = 1.0
        self._center = (0.0, 0.0, 0.0)
        self.set_data([], None, None)

    def set_data(self, moves, stock, bounds):
        self.moves = moves or []
        self.stock = stock
        self._bounds = bounds
        self._fit_view()

    def set_envelope(self, env, info=""):
        if env != self.envelope or info != self.envelope_info:
            self.envelope, self.envelope_info = env, info
            if self.show_envelope:
                self._fit_view()

    def _fit_view(self):
        stock, bounds = self.stock, getattr(self, "_bounds", None)
        pts = []
        if self.show_envelope and self.envelope:
            pts += list(self.envelope)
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

    def set_palette(self, pal):
        self.pal = pal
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

    @property
    def frame(self):
        """Drehung Maschine/Werkstück -> Ansicht (z. B. Drehmaschine: Spindelachse waagerecht), None = keine."""
        m = getattr(self, "machine", None)
        return m.view_matrix() if m is not None and hasattr(m, "view_matrix") else None

    def _f(self, p):
        F = self.frame
        return p if F is None else tuple(F @ np.asarray(p[:3], dtype=float))

    def _proj(self, p, center=None, fit=None):
        c = self._f(center or self._center)
        p = self._f(p)
        x, y, z = p[0] - c[0], p[1] - c[1], p[2] - c[2]
        a, e = math.radians(self.az), math.radians(self.el)
        x1 = x * math.cos(a) - y * math.sin(a)
        y1 = x * math.sin(a) + y * math.cos(a)
        s = self._scale(fit)
        return QPointF(self.width() / 2 + x1 * s + self.pan.x(),
                       self.height() / 2 - (z * math.cos(e) + y1 * math.sin(e)) * s + self.pan.y())

    def _depth(self, p, center):
        p, center = self._f(p), self._f(center)
        x, y, z = p[0] - center[0], p[1] - center[1], p[2] - center[2]
        a, e = math.radians(self.az), math.radians(self.el)
        y1 = x * math.sin(a) + y * math.cos(a)
        return y1 * math.cos(e) - z * math.sin(e)

    def _depth_many(self, P, center):
        a, e = math.radians(self.az), math.radians(self.el)
        Q = P - np.asarray(center)
        if self.frame is not None:
            Q = Q @ self.frame.T
        y1 = Q[..., 0] * math.sin(a) + Q[..., 1] * math.cos(a)
        return y1 * math.cos(e) - Q[..., 2] * math.sin(e)

    def _proj_many(self, P, center, fit):
        """Bildschirmpunkte (…, 2) für viele 3D-Punkte (vektorisiert wie _proj)."""
        a, e = math.radians(self.az), math.radians(self.el)
        Q = P - np.asarray(center)
        if self.frame is not None:
            Q = Q @ self.frame.T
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
            if self.show_stock_frame and self.stock and "min" in self.stock:
                self._stock_outline(p, self.stock, dashed=True)
        elif self.stock and "min" in self.stock and "max" in self.stock:
            self._stock_outline(p, self.stock, dashed=False)
        self._datum(p)
        outside = False
        if self.show_envelope and self.envelope:
            outside = self._paint_envelope(p)
        if self.show_paths or self.mode == "lines":
            rapid = QPen(QColor("#d28a1e"), 1, Qt.DashLine)
            feed = QPen(QColor(self.pal.accent), 1.2 if self.mode == "lines" else 0.6)
            done = QPen(QColor(self.pal.ok), 2.0 if self.mode == "lines" else 0.8)
            polys = self._projected_moves()
            n = len(self.moves) if self.limit is None else min(self.limit, len(self.moves))
            for i in range(n):
                mv = self.moves[i]
                if self.mode == "work" and mv.kind == "rapid":
                    continue
                p.setPen(done if (0 <= self.done_line and mv.line <= self.done_line)
                         else (rapid if mv.kind == "rapid" else feed))
                p.drawPolyline(polys[i])
            if self.limit is not None and getattr(self, "partial", None):
                p.setPen(rapid if self.partial_kind == "rapid" else feed)
                p.drawPolyline(QPolygonF([self._proj(q) for q in self.partial]))
        if self.tool_pos is not None:
            self._tool(p, self.tool_pos)
        p.setPen(QColor(self.pal.text_dim))
        txt = _t('Bewegungen: {0}').format(len(self.moves))
        if self.mode == "work" and self.zmap is not None:
            txt += _t('   Abtrag {0:.1f} cm³   Raster {1:.2f} mm').format(self.zmap.removed_volume() / 1000, self.zmap.res)
            if self.diff is not None:
                txt += _t("   Soll-Ist: gelb/rot = Restmaterial, blau = zu tief")
        if getattr(self, "remote_note", ""):
            txt += "   " + self.remote_note
        p.drawText(8, self.height() - 8, txt + _t("   · Ziehen: drehen · Rechts: verschieben · Rad: Zoom"))
        if self.show_envelope and self.envelope:
            p.setPen(QColor(self.pal.error if outside else self.pal.text_dim))
            p.drawText(8, 18, (_t("Außerhalb des Verfahrwegs! ") if outside else "") + self.envelope_info)
        p.end()

    def _program_bounds(self):
        pts = [q[:3] for mv in self.moves for q in mv.points]
        if not pts:
            return None
        P = np.asarray(pts, dtype=float)
        return P.min(axis=0), P.max(axis=0)

    def _paint_envelope(self, p) -> bool:
        """Verfahrweg als gestrichelter Quader (wie Axis), Programmausdehnung mit Maßen; True = außerhalb."""
        mn, mx = self.envelope
        b = self._program_bounds()
        outside = False
        for mv in self.moves:  # Z je Werkzeug: Hülle gilt für die gezeigte Werkzeuglänge
            dz = self.tool_lengths.get(mv.tool, self.tool_len) - self.tool_len
            for q in mv.points:
                if not (mn[0] - 1e-6 <= q[0] <= mx[0] + 1e-6 and mn[1] - 1e-6 <= q[1] <= mx[1] + 1e-6
                        and mn[2] - 1e-6 <= q[2] + dz <= mx[2] + 1e-6):
                    outside = True
                    break
            if outside:
                break
        col = QColor(self.pal.error)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(col, 1.2, Qt.DotLine))
        c = [(x, y, z) for x in (mn[0], mx[0]) for y in (mn[1], mx[1]) for z in (mn[2], mx[2])]
        for a, bb in [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]:
            p.drawLine(self._proj(c[a]), self._proj(c[bb]))
        if b is not None:  # Ausdehnung des Programms mit Maßen
            lo, hi = b
            p.setPen(QPen(QColor(self.pal.error if outside else self.pal.text_dim), 1))
            y0, z0 = lo[1] - max(5.0, 0.03 * self._fit), lo[2]
            x0 = lo[0] - max(5.0, 0.03 * self._fit)
            for a_, b_, lab, at in (((lo[0], y0, z0), (hi[0], y0, z0), hi[0] - lo[0], None),
                                    ((x0, lo[1], z0), (x0, hi[1], z0), hi[1] - lo[1], None),
                                    ((x0, lo[1], lo[2]), (x0, lo[1], hi[2]), hi[2] - lo[2], None)):
                pa, pb = self._proj(a_), self._proj(b_)
                p.drawLine(pa, pb)
                mid = (pa + pb) / 2
                p.drawText(int(mid.x()) + 4, int(mid.y()) - 4, f"{lab:.1f}")
        return outside

    def _projected_moves(self):
        """Bildschirm-Polylinien aller Bewegungen – nur bei geänderter Ansicht neu (vektorisiert)."""
        key = (self.width(), self.height(), self.az, self.el, self.zoom, self.pan.x(), self.pan.y(),
               self._center, self._fit, id(self.moves), len(self.moves))
        if key != self._poly_key:
            polys = []
            if self.moves:
                counts = [len(mv.points) for mv in self.moves]
                P = np.array([q[:3] for mv in self.moves for q in mv.points], dtype=float)
                S = self._proj_many(P, self._center, None)
                pos = 0
                for n in counts:
                    polys.append(QPolygonF([QPointF(x, y) for x, y in S[pos:pos + n]]))
                    pos += n
            self._polys, self._poly_key = polys, key
        return self._polys

    # Feinere Raster (Simulationsdienst, Qualität „Sehr fein“ …) zum Zeichnen verkleinern: Die Rechenzeit
    # des Software-Renderers wächst mit der Zellenzahl, das Bild wird darüber kaum besser.
    RENDER_MAX_CELLS = 400_000

    def _paint_zmap(self, p):
        w, h = max(self.width(), 1), max(self.height(), 1)
        q = 2 if self._drag else 1
        view_key = (w, h, self.az, self.el, self.zoom, self.pan.x(), self.pan.y(), q, id(self.diff),
                    self.color_by_tool, self.section)
        key = view_key + (id(self.zmap), SimView.zmap_version)
        if key != self._img_key:
            now = time.monotonic()
            # Nur der Abtrag hat sich geändert (Abspielen/Programmlauf): Bild höchstens alle
            # RENDER_MIN_S neu rechnen und die Rechenzeit auf etwa ein Drittel begrenzen –
            # Drehen/Zoomen rechnet sofort neu.
            only_zmap = self._img_key is not None and self._img_key[:len(view_key)] == view_key
            wait = max(self.RENDER_MIN_S, 2.0 * self._render_s) - (now - self._render_at)
            if only_zmap and wait > 0 and self._img is not None:
                if not self._render_timer.isActive():
                    self._render_timer.start(int(wait * 1000) + 1)
            else:
                t0 = time.perf_counter()
                zm, diff = display_zmap(self.zmap, self.diff, self.RENDER_MAX_CELLS)
                # Raster (ZMap.frame) -> Ansicht (Maschine.view_rot); Mittelpunkt in der Ansicht
                cen, rf = self._f(self._center), None
                V, Fr = self.frame, getattr(self.zmap, "frame", None)
                if V is not None or Fr is not None:
                    M = (V if V is not None else np.eye(3)) @ (Fr.T if Fr is not None else np.eye(3))
                    rf = None if np.allclose(M, np.eye(3)) else M
                img = render(zm, w // q, h // q, self.az, self.el, self._scale() / q, cen,
                             (self.pan.x() / q, self.pan.y() / q), diff, tool_colors=self.color_by_tool,
                             section=self.section, frame=rf)
                self._img_arr = np.ascontiguousarray(img)
                self._img = QImage(self._img_arr.data, w // q, h // q, 4 * (w // q), QImage.Format_RGBA8888)
                self._img_key = key
                self._render_s = time.perf_counter() - t0
                self._render_at = time.monotonic()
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

    def _datum(self, p):
        """Werkstück-Nullpunkt des Programms (X0 Y0 Z0): Achsenkreuz mit Kreissymbol und Bezeichnung."""
        L = max(8.0, self._fit * 0.07)
        o = self._proj((0.0, 0.0, 0.0))
        for d, c in (((L, 0, 0), "#d23b2f"), ((0, L, 0), "#2e9a47"), ((0, 0, L), "#1f6fc5")):
            p.setPen(QPen(QColor(c), 2.4))
            p.drawLine(o, self._proj(d))
        r = 7.0
        p.setPen(QPen(QColor(self.pal.text), 1.4))
        p.setBrush(QColor(self.pal.editor_bg))
        p.drawEllipse(o, r, r)
        p.setBrush(QColor(self.pal.text))  # zwei gefüllte Viertel wie das übliche Nullpunktsymbol
        rect = QRectF(o.x() - r, o.y() - r, 2 * r, 2 * r)
        p.drawPie(rect, 0, 90 * 16)
        p.drawPie(rect, 180 * 16, 90 * 16)
        p.setBrush(Qt.NoBrush)
        p.setPen(QColor(self.pal.text))
        p.drawText(o + QPointF(r + 4, r + 12), _t("Nullpunkt") + (f" {self.datum_label}" if self.datum_label else ""))

    def _stock_outline(self, p, st, dashed):
        """Rohteil zeichnen: Quader oder Zylinder/Rohr (BLK FORM CYLINDER)."""
        if st.get("shape") != "cylinder":
            return self._frame(p, st["min"], st["max"]) if dashed else self._box(p, st["min"], st["max"])
        rot = "XYZ".index(st.get("rot", "Z"))
        a1, a2 = [i for i in range(3) if i != rot]
        c, r, ri = st["center"], float(st["r"]), float(st.get("ri") or 0.0)
        ends = (st["min"][rot], st["max"][rot])
        n = 64

        def ring(rad, at):
            pts = []
            for k in range(n + 1):
                t = 2 * math.pi * k / n
                q = list(c)
                q[a1] = c[a1] + rad * math.cos(t)
                q[a2] = c[a2] + rad * math.sin(t)
                q[rot] = at
                pts.append(self._proj(tuple(q)))
            return QPolygonF(pts)
        pen = QPen(QColor(self.pal.text_dim), 1.0 if dashed else 1.2, Qt.DashLine if dashed else Qt.SolidLine)
        if not dashed:  # Deckfläche leicht füllen
            fill = QColor(self.pal.text_dim)
            fill.setAlpha(28)
            p.setBrush(fill)
            p.setPen(Qt.NoPen)
            p.drawPolygon(ring(r, ends[1]))
        p.setBrush(Qt.NoBrush)
        p.setPen(pen)
        rings = [ring(r, e) for e in ends] + ([ring(ri, e) for e in ends] if ri > 0 else [])
        for pg in rings:
            p.drawPolyline(pg)
        # Mantellinien: die beiden äußersten Punkte der Ellipse in Bildschirm-x und -y
        top, bot = rings[0], rings[1]
        for key in (lambda q: q.x(), lambda q: q.y()):
            for pick in (min, max):
                k = pick(range(n), key=lambda i: key(top[i]))
                p.drawLine(top[k], bot[k])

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

    def _frame(self, p, mn, mx):
        """Rohteilrahmen: nur die Kanten, gestrichelt."""
        c = [(x, y, z) for x in (mn[0], mx[0]) for y in (mn[1], mx[1]) for z in (mn[2], mx[2])]
        edges = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]
        p.setPen(QPen(QColor(self.pal.text_dim), 1.0, Qt.DashLine))
        for a, b in edges:
            p.drawLine(self._proj(c[a]), self._proj(c[b]))

    def _tool(self, p, pos):
        if self.tool_display in ("tool", "holder") and self.tool_data:
            return self._tool_body(p, pos)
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

    def _tool_body(self, p, pos):
        """Werkzeug (und Halter) als schattierter Körper an der Spitze, mit Schwenkwinkel."""
        from ..sim import toolbody

        key = (repr(sorted((self.tool_data or {}).items())), self.tool_display, repr(self.holder))
        if getattr(self, "_body_key", None) != key:
            self._body_prof = toolbody.profile(self.tool_data, self.holder, self.tool_display == "holder")
            self._body_key = key
        fl = toolbody.faces(self._body_prof, pos, self.tool_b or 0.0, axis=self.tool_axis)
        if not fl:
            return
        a, e = math.radians(self.az), math.radians(self.el)
        away = np.array((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e)))  # vom Betrachter weg
        light = np.array((-0.3, -0.5, 0.8)) / np.linalg.norm((-0.3, -0.5, 0.8))
        cols = {toolbody.CUT: QColor("#d9b43c"), toolbody.SHANK: QColor("#9aa3ad"),
                toolbody.HOLDER: QColor("#7a9a7a")}
        items = []
        for part, f, nrm in fl:
            if float(nrm @ away) >= 0:   # Rückseite
                continue
            sh = 0.55 + 0.45 * abs(float(nrm @ light))
            items.append((float(self._depth_many(f.mean(axis=0), self._center)), part, f, sh))
        items.sort(key=lambda it: -it[0])
        p.setPen(Qt.NoPen)
        for _d, part, f, sh in items:
            c = cols.get(part, QColor("#999"))
            p.setBrush(QColor(int(c.red() * sh), int(c.green() * sh), int(c.blue() * sh), 240))
            scr = self._proj_many(f, self._center, None)
            p.drawPolygon(QPolygonF([QPointF(float(x), float(y)) for x, y in scr]))

    # Maschinenansicht ---------------------------------------------------------
    _GL = None

    def _machine_gl(self):
        """Gemeinsamer OpenGL-Zeichner (None = kein OpenGL, dann QPainter)."""
        import os

        if os.environ.get("CYCLO_NO_GL"):
            return None
        if SimView._GL is None:
            from .machinegl import GLRenderer

            SimView._GL = GLRenderer()
        return SimView._GL if SimView._GL.available() else None

    def _paint_machine_gl(self, p, gl) -> bool:
        """Maschine mit Tiefenpuffer: feine CAD-Netze, weich schattiert, mit Kanten."""
        from ..machines import Part
        from ..sim.machinecheck import fixture_parts, link_transform, tool_part
        from .machinegl import prepare

        m = self.machine
        center, fit = tuple(m.view_center), m.view_size
        parts = list(m.parts) + fixture_parts(m, self.stock) + [
            tool_part(max(self.tool_len, 60.0), max(self.tool_radius, 4.0))]
        if self.show_holder and self.holder:
            parts += [Part(_t("Halter"), "tool", "cyl_z", (z1, r1, z0, r0), (0.45, 0.62, 0.45), "tool")
                      for z0, z1, r0, r1 in self.holder if max(r0, r1) > 0]
        a, e = math.radians(self.az), math.radians(self.el)
        view = np.array((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        light = np.array((-0.3, -0.5, 0.8)) / np.linalg.norm((-0.3, -0.5, 0.8))
        if self.frame is not None:   # Normalen bleiben im Maschinenraum: Blick und Licht dorthin drehen
            view, light = self.frame.T @ view, self.frame.T @ light
        pos, col, lines = [], [], []

        def add_poly(pts, c, shade):
            pts = np.asarray(pts, dtype=float)
            if len(pts) < 3:
                return
            tri = np.stack([np.repeat(pts[:1], len(pts) - 2, axis=0), pts[1:-1], pts[2:]], axis=1)
            pos.append(tri.reshape(-1, 3))
            col.append(np.tile(np.asarray(c, float) * shade, (len(tri) * 3, 1)))

        for part in parts:
            R, t = link_transform(m, part.link, self.joints)
            if part.shape == "mesh":
                tri, nrm, edg = prepare(part.mesh(coarse=False))
                w = tri @ R.T + t
                n = nrm @ R.T
                sh = 0.28 + 0.42 * np.clip(n @ light, 0, None) + 0.38 * np.clip(n @ view, 0, None)
                pos.append(w.reshape(-1, 3))
                col.append((np.asarray(part.color)[None, None, :] * sh[..., None]).reshape(-1, 3))
                if len(edg):
                    lines.append((edg @ R.T + t).reshape(-1, 3))
                continue
            for poly in _part_faces(part):
                pts = [tuple(R @ np.array(v) + t) for v in poly]
                nv = np.cross(np.subtract(pts[1], pts[0]), np.subtract(pts[2], pts[0]))
                nv = nv / (np.linalg.norm(nv) or 1.0)
                shade = 0.55 + 0.45 * abs(float(nv @ light))
                c = part.color if part.name != "Werkzeug" else (0.85, 0.2, 0.15)
                add_poly(pts, c, shade)
        if self.stock and "min" in self.stock and getattr(m, "table_axes", None):
            from ..sim.machinecheck import default_datum, stock_part
            sp = stock_part(m, self.stock, np.asarray(default_datum(m, self.stock), float))
            R, t = link_transform(m, sp.link, self.joints)
            for poly in _part_faces(sp):
                add_poly([tuple(R @ np.array(v) + t) for v in poly], (0.66, 0.71, 0.78), 0.9)
        elif self.stock and "min" in self.stock:
            from ..sim.machinecheck import default_datum
            mn, mx = self.stock["min"], self.stock["max"]
            datum = default_datum(m, self.stock)
            shf = (datum[0] - self.joints["X"], datum[1] - self.joints["Y"], datum[2])
            box = (mn[0] + shf[0], mn[1] + shf[1], mn[2] + shf[2], mx[0] + shf[0], mx[1] + shf[1], mx[2] + shf[2])
            for poly in _part_faces(Part(_t("Rohteil"), "base", "box", box)):
                add_poly(poly, (0.66, 0.71, 0.78), 0.9)
            fh = getattr(m, "fixture_height", 0.0)
            if fh > 0 and getattr(m, "fixture", None) is None:
                vb = (box[0] + 5, box[1] - 10, box[2] - fh, box[3] - 5, box[4] + 10, box[2])
                for poly in _part_faces(Part(_t("Spannmittel"), "base", "box", vb)):
                    add_poly(poly, (0.35, 0.45, 0.62), 0.9)
        for poly, c in fixture_faces(m, getattr(self, "fixture", None), self.joints):
            add_poly(poly, c, 0.95)
        if not pos:
            return False
        P = np.concatenate(pos)
        L = np.concatenate(lines) if lines else np.zeros((0, 3))
        W, H = max(self.width(), 1), max(self.height(), 1)
        allp = np.concatenate([P, L]) if len(L) else P
        d = self._depth_many(allp, center)
        d0, d1 = float(d.min()), float(d.max())
        scr = self._proj_many(allp, center, fit)
        ndc = np.empty((len(allp), 3))
        ndc[:, 0] = scr[:, 0] / W * 2.0 - 1.0
        ndc[:, 1] = 1.0 - scr[:, 1] / H * 2.0
        ndc[:, 2] = (d - d0) / max(d1 - d0, 1e-9) * 1.8 - 0.9
        img = gl.render(W, H, ndc[:len(P)], np.clip(np.concatenate(col), 0, 1),
                        ndc[len(P):] if len(L) else None, QColor(self.pal.editor_bg))
        if img is None:
            return False
        p.drawImage(0, 0, img)
        return True

    def _paint_machine(self, p):
        from ..machines import Part
        from ..sim.machinecheck import fixture_parts, link_transform, tool_part

        m = self.machine
        gl = self._machine_gl()
        if gl is not None and self._paint_machine_gl(p, gl):
            p.setPen(QColor(self.pal.text_dim))
            j = self.joints
            p.drawText(8, self.height() - 8,
                       _joint_text(m, j))
            return
        faces = []
        center, fit = tuple(m.view_center), m.view_size
        parts = list(m.parts) + fixture_parts(m, self.stock) + [
            tool_part(max(self.tool_len, 60.0), max(self.tool_radius, 4.0))]
        if self.show_holder and self.holder:
            parts += [Part(_t("Halter"), "tool", "cyl_z", (z1, r1, z0, r0), (0.45, 0.62, 0.45), "tool")
                      for z0, z1, r0, r1 in self.holder if max(r0, r1) > 0]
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
        if self.stock and "min" in self.stock and getattr(m, "table_axes", None):  # dreht mit dem Tisch
            from ..sim.machinecheck import default_datum, stock_part
            sp = stock_part(m, self.stock, np.asarray(default_datum(m, self.stock), float))
            R, t = link_transform(m, sp.link, self.joints)
            for poly in _part_faces(sp):
                pts = [tuple(R @ np.array(v) + t) for v in poly]
                faces.append((self._depth(np.mean(pts, axis=0), center), pts, (0.66, 0.71, 0.78), 0.9))
        elif self.stock and "min" in self.stock:  # Rohteil auf dem Tisch (fährt mit X/Y)
            from ..sim.machinecheck import default_datum
            mn, mx = self.stock["min"], self.stock["max"]
            datum = default_datum(m, self.stock)
            sh = (datum[0] - self.joints["X"], datum[1] - self.joints["Y"], datum[2])
            box = (mn[0] + sh[0], mn[1] + sh[1], mn[2] + sh[2], mx[0] + sh[0], mx[1] + sh[1], mx[2] + sh[2])
            for poly in _part_faces(Part(_t("Rohteil"), "base", "box", box)):
                faces.append((self._depth(np.mean(poly, axis=0), center), poly, (0.66, 0.71, 0.78), 0.9))
            fh = getattr(m, "fixture_height", 0.0)
            if fh > 0 and getattr(m, "fixture", None) is None:  # angenommenes Spannmittel (vereinfacht als Block)
                vb = (box[0] + 5, box[1] - 10, box[2] - fh, box[3] - 5, box[4] + 10, box[2])
                for poly in _part_faces(Part(_t("Spannmittel"), "base", "box", vb)):
                    faces.append((self._depth(np.mean(poly, axis=0), center), poly, (0.35, 0.45, 0.62), 0.9))
        for poly, col in fixture_faces(m, getattr(self, "fixture", None), self.joints):
            faces.append((self._depth(np.mean(poly, axis=0), center), poly, col, 0.95))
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
        p.drawText(8, self.height() - 8, _joint_text(m, j))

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


def _joint_text(m, j) -> str:
    """Achsstellungen der Maschine für die Zeile unten in der Maschinenansicht."""
    parts = [f"{a} {j.get(a, 0.0):.1f}" + ("°" if a in "ABC" else "") for a in m.axes if a in "XYZABC"]
    return f"{m.name}   " + "  ".join(parts)


def fixture_faces(m, fx, joints):
    """Kalibrieraufbau (Klotz, Stiel, Kugel) in der Maschinenansicht; fährt mit dem Tisch.
    Ohne Einmessung: mittig auf dem Tisch."""
    from ..machines import Part

    if fx is None or m is None or not getattr(fx, "show", True):
        return []
    bx, by, bz = fx.block
    c = fx.corner
    if c and None not in c:
        cx, cy, cz = c
    else:
        tx, ty = getattr(m, "table_center", (0.0, 0.0))
        cx, cy, cz = tx - bx / 2, ty - by / 2, m.table_top + bz
    sh = (cx - joints.get("X", 0.0), cy - joints.get("Y", 0.0), cz)
    out = []
    blk = Part("Klotz", "base", "box", (sh[0], sh[1], sh[2] - bz, sh[0] + bx, sh[1] + by, sh[2]))
    out += [(f, (0.80, 0.82, 0.86)) for f in _part_faces(blk)]
    x0, y0, fw, fh = fx.face
    pl = Part("Planfläche", "base", "box", (sh[0] + x0, sh[1] + y0, sh[2], sh[0] + x0 + fw, sh[1] + y0 + fh,
                                              sh[2] + 0.3))
    out += [(f, (0.55, 0.75, 0.90)) for f in _part_faces(pl)]
    sx, sy, sz = (sh[0] + fx.sphere[0], sh[1] + fx.sphere[1], sh[2] + fx.sphere[2])
    rs = fx.sphere_d / 2
    stem = Part("Stiel", "base", "cyl_z", (0.0, fx.stem_d / 2, sz - sh[2] - rs * 0.6, fx.stem_d / 2),
                origin=(sx, sy, sh[2]))
    out += [(f, (0.45, 0.45, 0.48)) for f in _part_faces(stem)]
    n = 6                                   # Kugel als Stapel aus Kegelstümpfen
    for k in range(n):
        a1, a2 = math.pi * (k / n - 0.5), math.pi * ((k + 1) / n - 0.5)
        ball = Part("Kugel", "base", "cyl_z", (rs * math.sin(a1), max(rs * math.cos(a1), 0.01),
                                              rs * math.sin(a2), max(rs * math.cos(a2), 0.01)), origin=(sx, sy, sz))
        out += [(f, (0.92, 0.92, 0.95)) for f in _part_faces(ball)]
    return out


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


def _point_at(mv, f: float):
    """Punkt bei Anteil f (0…1) der Bahnlänge einer Bewegung; -> (Punkt, Teilpolylinie)."""
    pts = mv.points
    if len(pts) < 2 or f >= 1.0:
        return pts[-1], list(pts)
    if f <= 0.0:
        return pts[0], [pts[0]]
    segs = [math.dist(a[:3], b[:3]) for a, b in zip(pts, pts[1:])]
    total = sum(segs) or 1.0
    goal, acc = f * total, 0.0
    for i, d in enumerate(segs):
        if acc + d >= goal:
            u = (goal - acc) / d if d else 0.0
            a, b = pts[i], pts[i + 1]
            q = tuple(a[k] + (b[k] - a[k]) * u for k in range(len(a)))
            return q, list(pts[: i + 1]) + [q]
        acc += d
    return pts[-1], list(pts)


class _RemoteBridge(QObject):
    """Nachrichten des Simulationsdienstes aus dem Hintergrund-Thread in den GUI-Thread."""

    message = pyqtSignal(str, object, object)  # job_id, Nachricht, Binärteil


class SimulationWS(Workspace):
    title = _t("Simulation")
    key = "simulation"
    playLine = pyqtSignal(int)  # Programm-Test: aktuelle G-Code-Zeile (-1 = beendet/zurückgesetzt)

    def __init__(self, ctrl, follow_machine=False):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.follow_machine = follow_machine
        self.mode_box = QComboBox()
        self.mode_box.addItems([_t("Linien"), _t("Werkstück"), _t("Maschine")])
        self.mode_box.currentIndexChanged.connect(self._mode_changed)
        self.head_tools.addWidget(self.mode_box)
        grp = QButtonGroup(self)
        for i, name in enumerate(VIEWS):
            b = QPushButton(_t(name))
            b.setCheckable(True)
            b.setChecked(i == 0)
            grp.addButton(b)
            b.clicked.connect(lambda _=False, n=name: self.view.set_view(n))
            self.head_tools.addWidget(b)
        from PyQt5.QtCore import QSettings

        self._settings = QSettings("LCNC-Cyclo", "lcnc-cyclo")
        self.btn_env = QPushButton(_t("Verfahrweg"))
        self.btn_env.setCheckable(True)
        self.btn_env.setToolTip(_t("Maximalen Verfahrweg der Maschine als gestrichelten Quader zeigen – "
                                "bezogen auf den aktiven Bezugspunkt und die Werkzeuglänge"))
        self.btn_env.setChecked(self._settings.value("sim/envelope", False, type=bool))
        self.btn_env.toggled.connect(self._toggle_envelope)
        self.head_tools.addWidget(self.btn_env)
        self._build_view_menu()
        self.btn_target = QPushButton(_t("Soll-Ist…"))
        self.btn_target.clicked.connect(self._load_target)
        self.head_tools.addWidget(self.btn_target)
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(0, 0, 0, 0)
        self.view = SimView(ctrl.palette)
        self.view.machine = getattr(ctrl, "machine", None)
        self.view.fixture = getattr(ctrl, "fixture", None)
        if hasattr(ctrl, "fixtureChanged"):
            ctrl.fixtureChanged.connect(self.view.update)
        self.view.show_envelope = self.btn_env.isChecked()
        if hasattr(ctrl, "prefsChanged"):
            ctrl.prefsChanged.connect(self.apply_prefs)
        self.apply_prefs()
        for k, a in self._view_actions.items():
            self._view_option(k, a.isChecked())
        lay.addWidget(self.view, 1)  # die Ansicht bekommt den ganzen Platz, die Leiste nur ihre Höhe
        self._build_player(lay)
        self.doc = None
        self.target_tris = None
        self._pending = QTimer(self)
        self._pending.setSingleShot(True)
        self._pending.timeout.connect(self._compute_zmap)
        self._remote = None
        self._remote_job = None
        self._remote_tl = None  # (doc, RemoteTimeline, Schlüssel, Befunde, Bahn)
        self._remote_warned = False
        self._bridge = _RemoteBridge(self)
        self._bridge.message.connect(self._on_remote)

    def _build_view_menu(self):
        """Schalter der Werkstückansicht (Menü „Ansicht“), Zustand bleibt gespeichert."""
        from PyQt5.QtWidgets import QMenu, QToolButton

        b = QToolButton()
        b.setText(_t("Ansicht ▾"))
        b.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(b)
        self._view_actions = {}
        for key, text, default in (("paths", _t("Werkzeugwege"), True),
                                   ("frame", _t("Rohteilrahmen"), False),
                                   ("toolcolor", _t("Werkstück nach Werkzeug einfärben"), False)):
            a = menu.addAction(text)
            a.setCheckable(True)
            a.setChecked(self._settings.value(f"sim/{key}", default, type=bool))
            a.toggled.connect(lambda on, k=key: self._view_option(k, on))
            self._view_actions[key] = a
        menu.addSeparator()
        sec = menu.addMenu(_t("Schnittansicht"))
        from PyQt5.QtWidgets import QActionGroup

        grp = QActionGroup(sec)
        for key, text in (("", _t("aus")), ("X", _t("Schnitt quer zu X")), ("Y", _t("Schnitt quer zu Y"))):
            a = sec.addAction(text)
            a.setCheckable(True)
            a.setChecked(key == "")
            grp.addAction(a)
            a.triggered.connect(lambda _=False, k=key: self._set_section(k))
        menu.addSeparator()
        menu.addAction(_t("Rohteil zurücksetzen"), lambda: self.player_reset())
        b.setMenu(menu)
        self.head_tools.addWidget(b)
        self.sec_slider = QSlider(Qt.Horizontal)
        self.sec_slider.setRange(0, 1000)
        self.sec_slider.setValue(500)
        self.sec_slider.setFixedWidth(140)
        self.sec_slider.setToolTip(_t("Lage des Schnitts"))
        self.sec_slider.valueChanged.connect(lambda _v: self._set_section(self._sec_axis))
        self.sec_slider.hide()
        self.head_tools.addWidget(self.sec_slider)
        self._sec_axis = ""

    def _view_option(self, key, on):
        self._settings.setValue(f"sim/{key}", bool(on))
        v = self.view
        if key == "paths":
            v.show_paths = bool(on)
        elif key == "frame":
            v.show_stock_frame = bool(on)
        elif key == "toolcolor":
            v.color_by_tool = bool(on)
        v.update()

    def _set_section(self, axis):
        self._sec_axis = axis
        self.sec_slider.setVisible(bool(axis))
        v = self.view
        st = v.stock or {}
        if not axis or "min" not in st:
            v.section = None
        else:
            i = 0 if axis == "X" else 1
            f = self.sec_slider.value() / 1000.0
            v.section = (axis, st["min"][i] + f * (st["max"][i] - st["min"][i]))
            if v.mode != "work":
                self.mode_box.setCurrentIndex(1)   # Schnitt gibt es nur in der Werkstückansicht
        v.update()

    def _toggle_envelope(self, on):
        self._settings.setValue("sim/envelope", bool(on))
        self.view.show_envelope = bool(on)
        self._update_envelope()
        self.view._fit_view()

    def _update_envelope(self, st=None):
        """Verfahrweg in Programmkoordinaten: Grenze − Nullpunkt (in Z zusätzlich − Werkzeuglänge)."""
        ctrl = self.ctrl
        try:
            from ..presets import code

            nr = (st or ctrl.backend.poll()).g5x_index - 1
            self.view.datum_label = f"{nr} ({code(nr)})"
        except Exception:
            self.view.datum_label = ""
        if not self.view.show_envelope:
            return
        lim = ctrl.travel_limits() if hasattr(ctrl, "travel_limits") else None
        if not lim or not all(a in lim for a in "XYZ"):
            self.view.set_envelope(None, _t("Verfahrweg unbekannt (keine Grenzen in INI/Maschinenmodell)"))
            return
        stock = self.doc.result.stock if (self.doc and self.doc.result) else None
        d = ctrl.current_datum(stock, live=self.follow_machine) if hasattr(ctrl, "current_datum") else (0.0, 0.0, 0.0)
        tl = {t: float(d.get("L", 0.0)) for t, d in getattr(ctrl, "tools", {}).items()}
        self.view.tool_lengths = tl
        L = self.view.tool_len
        if not L and self.doc and self.doc.trace and self.doc.trace.moves:  # vor dem ersten Cursor: 1. Werkzeug
            L = tl.get(next((m.tool for m in self.doc.trace.moves if m.tool), 0), 0.0)
        if self.follow_machine:
            st = st or ctrl.backend.poll()
            L = st.tool_length
        mn = (lim["X"][0] - d[0], lim["Y"][0] - d[1], lim["Z"][0] - d[2] - L)
        mx = (lim["X"][1] - d[0], lim["Y"][1] - d[1], lim["Z"][1] - d[2] - L)
        info = _t('Verfahrweg · Nullpunkt X{0:g} Y{1:g} Z{2:g} · Werkzeuglänge {3:g}').format(d[0], d[1], d[2], L)
        self.view.set_envelope((mn, mx), info)
        self.view.update()

    # ------------------------------------------------------------------ Programm-Test
    SPEEDS = [("1×", 1.0), ("2×", 2.0), ("5×", 5.0), ("10×", 10.0), ("50×", 50.0), (_t("Max"), 0.0)]

    def _build_player(self, lay):
        self.timeline: Timeline | None = None
        self.playing = False
        self.testing = False  # Programm-Test aktiv (Teilansicht) statt fertigem Ergebnis
        self.play_t = 0.0
        self.play_idx = 0
        self.play_zmap = None
        self.stop_at: int | None = None  # Bewegungsindex für "bis Satz"
        self._stop_idx: dict[int, str] = {}
        from PyQt5.QtWidgets import QSizePolicy

        self.player = QWidget()
        self.player.setObjectName("SimPlayer")
        self.player.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.player.setStyleSheet("#SimPlayer QPushButton, #SimPlayer QComboBox { padding: 1px 6px; min-height: 0; }")
        row = QHBoxLayout(self.player)
        row.setContentsMargins(4, 1, 4, 2)
        row.setSpacing(4)

        def btn(text, tip, fn, checkable=False):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setCheckable(checkable)
            b.setFixedHeight(26)
            b.clicked.connect(fn)
            row.addWidget(b)
            return b

        # kompakte Symbole, Bedeutung im Tooltip
        self.btn_reset = btn("⏮", _t("Zurücksetzen: Rohteil neu, Simulation an den Programmanfang"), self.player_reset)
        self.btn_play = btn("▶", _t("Start / Halt der Simulation"), self.player_toggle)
        self.btn_step = btn("⏭", _t("Einzelsatz: bis zum Ende des nächsten Satzes"), self.player_step)
        self.btn_to = btn("⇥", _t("Bis Cursor: bis zum Satz unter dem Cursor simulieren und dort anhalten"),
                          self.player_to_cursor)
        for b in (self.btn_reset, self.btn_play, self.btn_step, self.btn_to):
            b.setFixedWidth(34)
        self.speed = QComboBox()
        self.speed.addItems([n for n, _ in self.SPEEDS])
        self.speed.setCurrentIndex(3)
        self.speed.setToolTip(_t("Geschwindigkeit der Simulation (Max = so schnell wie möglich)"))
        self.speed.setFixedHeight(26)
        row.addWidget(self.speed)
        self.chk_m1 = QCheckBox("M1")
        self.chk_m1.setToolTip(_t("Halt bei M1 (wahlweiser Programmhalt)"))
        row.addWidget(self.chk_m1)
        self.pos_slider = QSlider(Qt.Horizontal)
        self.pos_slider.setRange(0, 1000)
        self.pos_slider.setToolTip(_t("Position im Programm – ziehen zum Springen"))
        self.pos_slider.sliderMoved.connect(self._seek)
        row.addWidget(self.pos_slider, 1)
        self.time_lbl = QLabel("–")
        row.addWidget(self.time_lbl)
        lay.addWidget(self.player)
        self.player.setVisible(not self.follow_machine)
        self._play_timer = QTimer(self)
        self._play_timer.setInterval(40)
        self._play_timer.timeout.connect(self._play_tick)
        self._last_tick = 0.0

    def _prepare_timeline(self):
        doc = self.doc
        if not doc or not doc.trace or not doc.trace.moves:
            self.timeline = None
            self.time_lbl.setText("–")
            return
        rapid = float(getattr(self.ctrl, "rapid_mm_min", 10000.0))
        self.timeline = build_timeline(doc.trace.moves, getattr(doc.trace, "events", ()), rapid)
        # Halte bei Fehlern/Kollisionen: erste Bewegung der betroffenen Dialog-Programmzeile
        bad = {src for src, _ in getattr(doc, "findings", [])}
        self._stop_idx = {}
        if bad and hasattr(doc, "gcode_line_to_source"):
            seen = set()
            for i, mv in enumerate(doc.trace.moves):
                src = doc.gcode_line_to_source(mv.line)
                if src in bad and src not in seen:
                    seen.add(src)
                    self._stop_idx[i] = next(t for s_, t in doc.findings if s_ == src)
        tl = self.timeline
        tools = ", ".join(f"T{t}: {fmt_time(v)}" for t, v in sorted(tl.per_tool.items()) if t)
        self.time_lbl.setToolTip(_t('Bearbeitungszeit {0}\nVorschub {1} · Eilgang {2} · Verweil/Wechsel {3}').format(fmt_time(tl.total), fmt_time(tl.feed_time), fmt_time(tl.rapid_time), fmt_time(tl.other_time))
                                 + (f"\n{tools}" if tools else "")
                                 + _t("\n(ohne Beschleunigung – die echte Zeit ist etwas länger)"))
        self._update_time_label()

    def _update_time_label(self):
        tl = self.timeline
        if tl is None:
            self.time_lbl.setText("–")
            return
        t = self.play_t if self.testing else tl.total
        self.time_lbl.setText(f"{fmt_time(t)} / {fmt_time(tl.total)}")
        if not self.pos_slider.isSliderDown():
            self.pos_slider.setValue(int(1000 * t / tl.total) if tl.total > 0 else 0)

    def _check_tools(self) -> bool:
        tools = getattr(self.ctrl, "tools", {})
        used = sorted({mv.tool for mv in self.doc.trace.moves if mv.tool})
        missing = [t for t in used if t not in tools or not tools[t].get("R") and not tools[t].get("L")]
        if missing:
            self.ctrl.notify("error", _t("Programm-Test: Werkzeug ") + ", ".join(f"T{t}" for t in missing)
                             + _t(" fehlt in der Werkzeugtabelle oder hat weder Länge noch Radius"))
        return not missing

    def player_reset(self):
        self.playing = False
        self._play_timer.stop()
        self.btn_play.setText("▶")
        self.stop_at = None
        if self.timeline is None:
            self._prepare_timeline()
        if self.timeline is None:
            return
        self.testing = True
        self.play_t = 0.0
        self.play_idx = 0
        st = self.doc.result.stock if (self.doc and self.doc.result) else None
        self.play_zmap = self._new_zmap(st) if st and "max" in st else None
        self._zmap_idx = 0
        if self.view.mode == "work":
            self.view.zmap = self.play_zmap
            SimView.zmap_version += 1
        self._show(0, 0.0)

    def player_end_test(self):
        """Programm-Test beenden: wieder das fertige Ergebnis zeigen."""
        self.playing = False
        self._play_timer.stop()
        self.btn_play.setText("▶")
        if self.testing:
            self.testing = False
            self.view.limit = None
            self.view.partial = None
            self.playLine.emit(-1)
            if self.view.mode == "work":
                self._compute_zmap()
        self._update_time_label()

    def player_toggle(self):
        if self.playing:
            self._pause()
            return
        if self.timeline is None:
            self._prepare_timeline()
        if self.timeline is None:
            return
        if not self.testing or self.play_idx >= len(self.doc.trace.moves):
            self.player_reset()
            self._check_tools()
        self.playing = True
        self.btn_play.setText("⏸")
        self._last_tick = time.monotonic()
        self._play_timer.start()

    def _pause(self, why: str = ""):
        self.playing = False
        self._play_timer.stop()
        self.btn_play.setText("▶")
        if why:
            self.ctrl.notify("info", why)

    def player_step(self):
        """Einzelsatz: bis zur letzten Bewegung des aktuellen Dialogsatzes."""
        if not self.testing:
            self.player_reset()
        moves = self.doc.trace.moves if self.doc and self.doc.trace else []
        i = self.play_idx
        if i >= len(moves):
            return
        line = moves[i].line
        j = i
        while j < len(moves) and moves[j].line == line:
            j += 1
        self._advance_to(j, self.timeline.starts[j] if j < len(moves) else self.timeline.total)

    def player_to_cursor(self):
        """Bis zum Satz unter dem Cursor (Programmieren) simulieren."""
        cur = getattr(self.ctrl, "prog_cursor_gline", None)
        if cur is None or not self.doc or not self.doc.trace:
            return
        moves = self.doc.trace.moves
        j = next((i for i, mv in enumerate(moves) if mv.line >= cur), len(moves))
        if not self.testing or j < self.play_idx:
            self.player_reset()
        self.stop_at = j
        if not self.playing:
            self.player_toggle()

    def _seek(self, v):
        if self.timeline is None:
            self._prepare_timeline()
        if self.timeline is None:
            return
        t = self.timeline.total * v / 1000.0
        idx = self.timeline.index_at(t)
        if not self.testing or idx < self.play_idx:
            self.player_reset()
        self._advance_to(idx, t, ignore_stops=True)

    def _play_tick(self):
        now = time.monotonic()
        dt = now - self._last_tick
        self._last_tick = now
        tl = self.timeline
        sp = self.SPEEDS[self.speed.currentIndex()][1]
        moves = self.doc.trace.moves
        if sp > 0:
            t = self.play_t + dt * sp
            idx = tl.index_at(t)
        else:  # Max: je Takt nur ein festes Zeitbudget, damit Steuerung und Bedienung Luft behalten
            idx = self._max_step_target()
            t = tl.starts[idx] if idx < len(moves) else tl.total
        if self.stop_at is not None and idx >= self.stop_at:
            idx, t = self.stop_at, (tl.starts[self.stop_at] if self.stop_at < len(moves) else tl.total)
            self._advance_to(idx, t)
            self.stop_at = None
            self._pause(_t("Programm-Test: Satz erreicht"))
            return
        self._advance_to(idx, t)
        if self.play_idx >= len(moves) and t >= tl.total:
            self._pause(_t('Programm-Test beendet – Bearbeitungszeit {0}').format(fmt_time(tl.total)))

    MAX_BUDGET_S = 0.012  # Rechenzeit je Takt (40 ms) bei "Max" – höchstens etwa 30 % eines Kerns

    def _max_step_target(self) -> int:
        moves = self.doc.trace.moves
        if self.view.mode != "work" or self.play_zmap is None:
            return min(len(moves), self.play_idx + 400)
        # Abtrag in kleinen Stücken rechnen, bis das Budget verbraucht ist (nicht über den nächsten Halt)
        t0 = time.perf_counter()
        i = self.play_idx
        halts = [k for k in list(self.timeline.stops) + list(self._stop_idx) if k > i]
        if self.stop_at is not None and self.stop_at > i:
            halts.append(self.stop_at)
        end = min([len(moves)] + halts)
        step = 4 if self._active_timeline() is None else 64  # mit Dienst: Änderungen eintragen ist billig
        while i < end and time.perf_counter() - t0 < self.MAX_BUDGET_S:
            j = min(end, i + step)
            self._zmap_run(self.play_zmap, i, j)
            i = j
        if i > self.play_idx:
            self._zmap_idx = i
            SimView.zmap_version += 1
        return i

    def _advance_to(self, idx: int, t: float, ignore_stops=False):
        moves = self.doc.trace.moves
        tl = self.timeline
        # Halte (M0/M1, Fehler) zwischen der bisherigen und der neuen Position
        if not ignore_stops:
            for k in range(self.play_idx + 1, min(idx, len(moves)) + 1):
                if k in tl.stops and k > self.play_idx:
                    kind, _line = tl.stops[k]
                    if kind == "stop" or (kind == "optstop" and self.chk_m1.isChecked()):
                        idx, t = k, tl.starts[k] if k < len(moves) else tl.total
                        self._apply(idx, t)
                        self._pause(_t("Programm-Test: Programmhalt ") + ("M0" if kind == "stop" else "M1"))
                        return
                if k in self._stop_idx and k > self.play_idx:
                    self._apply(k, tl.starts[k] if k < len(moves) else tl.total)
                    self._pause(_t('Programm-Test angehalten: {0}').format(self._stop_idx[k]))
                    return
        self._apply(idx, t)

    def _apply(self, idx: int, t: float):
        moves = self.doc.trace.moves
        idx = max(0, min(idx, len(moves)))
        done = getattr(self, "_zmap_idx", 0)
        if self.play_zmap is not None and idx > done and self.view.mode == "work":
            self._zmap_run(self.play_zmap, max(self.play_idx, done), idx)
            self._zmap_idx = idx
            SimView.zmap_version += 1
        self.play_idx = idx
        self.play_t = max(t, self.timeline.starts[idx] if idx < len(moves) else self.timeline.total)
        if idx < len(moves):
            mv = moves[idx]
            d = self.timeline.durations[idx]
            f = (self.play_t - self.timeline.starts[idx]) / d if d > 0 else 0.0
            self._show(idx, f)
        else:
            self._show(len(moves), 1.0)

    def _show(self, idx: int, f: float):
        moves = self.doc.trace.moves if self.doc and self.doc.trace else []
        self.view.limit = idx
        if idx < len(moves):
            mv = moves[idx]
            q, part = _point_at(mv, f)
            self.view.partial, self.view.partial_kind = part, mv.kind
            self.view.tool_pos = q[:3]
            kin = self._kin()
            td = getattr(self.ctrl, "tools", {}).get(mv.tool, {})
            if kin is not None:   # Tisch-/Kopfdrehachsen: Anzeige im Werkstück
                from ..sim.workframe import to_work_points

                tcp = bool(getattr(mv, "tcp", False))
                tl = float(td.get("L", 0.0) or 0.0)
                self.view.partial = to_work_points(kin[0], kin[1], part, tcp, tool_len=tl)
                p, u = kin[0].work_frame(q, kin[1], tcp, tl)
                self.view.tool_pos, self.view.tool_axis = tuple(float(v) for v in p), tuple(float(v) for v in u)
            self.view.tool_radius = float(td.get("R", 3.0) or 3.0)
            self.view.tool_len = float(td.get("L", 0.0) or 0.0)
            self.view.holder = self._holder(td)
            self.view.tool_data = td or None
            self.view.tool_b = q[4] if len(q) > 4 else 0.0
            self.playLine.emit(mv.line)
            self._machine_joints(q, mv.tool, bool(getattr(mv, "tcp", False)))
        else:
            self.view.partial = None
            if moves:
                self.view.tool_pos = moves[-1].points[-1][:3]
        if self.view.mode == "work" and self.play_zmap is not None:
            self.view.zmap = self.play_zmap
        self._update_time_label()
        self.view.update()

    def _machine_joints(self, q, tool, tcp=False):
        m = self.view.machine
        if m is None:
            return
        from ..sim.machinecheck import default_datum

        d = default_datum(m, self.doc.result.stock if self.doc.result else None)
        self.view.joints = m.joints_for(q, d, self.view.tool_len, tcp)

    def _kin(self):
        """(Maschine, Nullpunkt, {T: L}) bei Tisch- oder Kopfdrehachsen – dann rechnen Anzeige und Abtrag im
        Werkstück."""
        m = getattr(self.ctrl, "machine", None)
        if m is None or not getattr(m, "rotates", False):
            return None
        stock = self.doc.result.stock if (self.doc and self.doc.result) else None
        try:
            d = self.ctrl.current_datum(stock, live=self.follow_machine) if hasattr(self.ctrl, "current_datum") \
                else None
        except Exception:
            d = None
        if d is None:
            from ..sim.machinecheck import default_datum

            d = default_datum(m, stock)
        lens = {t: float((td or {}).get("L", 0.0) or 0.0) for t, td in (getattr(self.ctrl, "tools", {}) or {}).items()}
        return m, tuple(float(v) for v in d[:3]), lens

    def locate_finding(self, doc, line, text):
        """(Bewegungsindex, Anteil) für einen Befund: an der gemeldeten Stelle, sonst Anfang des Satzes."""
        moves = doc.trace.moves if doc and doc.trace else []
        if not moves:
            return None
        gline, pos = (getattr(doc, "finding_pos", {}) or {}).get((line, text), (None, None))
        cand = [i for i, mv in enumerate(moves) if gline is not None and mv.line == gline]
        if not cand:
            cand = [i for i, mv in enumerate(moves) if doc.gcode_line_to_source(mv.line) == line]
        if not cand:
            return None
        if pos is None:
            return cand[0], 0.0
        best = None
        for i in cand:
            mv = moves[i]
            n = 40
            for k in range(n + 1):
                q, _ = _point_at(mv, k / n)
                d = math.dist(q[:3], pos[:3])
                if best is None or d < best[0] - 1e-9:
                    best = (d, i, k / n)
        return best[1], best[2]

    def jump_to_finding(self, doc, line, text):
        """Klick auf einen Befund: Programm-Test bis dorthin, Werkzeug steht an der Stelle."""
        if self.follow_machine or doc is None or doc is not self.doc:
            return False
        if self.timeline is None:
            self._prepare_timeline()
        loc = self.locate_finding(doc, line, text)
        if self.timeline is None or loc is None:
            return False
        idx, f = loc
        if self.playing:
            self._pause()
        if not self.testing or idx < self.play_idx:
            self.player_reset()
        t = self.timeline.starts[idx] + f * self.timeline.durations[idx]
        self._apply(idx, t)
        return True

    def apply_prefs(self):
        """Einstellungen → Prüfungen: Ansicht „Maschine“ nur mit 3D-Maschinenmodell, Halter zeichnen."""
        from .. import prefs

        on = prefs.enabled("machine_3d") and getattr(self.ctrl, "machine", None) is not None
        item = self.mode_box.model().item(2)
        if item is not None:
            item.setEnabled(on)
        if not on and self.mode_box.currentIndex() == 2:
            self.mode_box.setCurrentIndex(1)
        self.view.show_holder = prefs.enabled("show_holder")
        self.view.tool_display = str(prefs.get("sim_tool_display") or "tool")
        self.view.update()

    def set_mode(self, name):
        self.mode_box.setCurrentIndex({"lines": 0, "work": 1, "machine": 2}[name])

    def _mode_changed(self, idx):
        from .. import prefs

        if idx == 2 and not prefs.enabled("machine_3d"):
            self.mode_box.setCurrentIndex(1)
            return
        self.view.mode = ("lines", "work", "machine")[idx]
        if self.view.mode == "work" and getattr(self, "testing", False) and self.play_zmap is not None:
            if getattr(self, "_zmap_idx", 0) != self.play_idx:  # im Linienmodus nicht mitgerechnet: nachholen
                st = self.doc.result.stock
                self.play_zmap = self._new_zmap(st)
                self._zmap_run(self.play_zmap, 0, self.play_idx)
                self._zmap_idx = self.play_idx
                SimView.zmap_version += 1
            self.view.zmap = self.play_zmap
        elif self.view.mode == "work" and (self.view.zmap is None or self.view.zmap is getattr(self, "play_zmap", None)):
            self._compute_zmap()
        self.view.update()

    def preview_stock(self, doc):
        """Nur das Rohteil neu zeichnen (Text im freien Editor geändert, Bahn noch alt)."""
        if doc is not self.doc or doc is None or doc.result is None:
            return
        self.view.stock = doc.result.stock
        self.view.zmap = None
        if self.view.mode == "work":
            self._pending.start(150)
        self.view.update()

    def set_program(self, doc):
        if getattr(self, "testing", False) or getattr(self, "playing", False):
            self.player_end_test()
        self.doc = doc
        self.timeline = None
        if doc is None:
            self._remote_cancel()
            self.view.set_data([], None, None)
            self.view.zmap = None
            return
        stock = doc.result.stock if doc.result else None
        trace = doc.trace
        kin = self._kin() if trace else None
        if kin is not None:   # Tischdrehachsen: Bahn im Werkstück zeigen
            from ..sim import workframe

            dm = workframe.display_moves(kin[0], kin[1], trace.moves, kin[2])
            self.view.set_data(dm, stock, workframe.bounds(dm))
        else:
            self.view.set_data(trace.moves if trace else [], stock, trace.bounds if trace else None)
        self._update_envelope()
        if not self.follow_machine:
            self._prepare_timeline()
        self.view.zmap = None
        if self.view.mode == "work":
            self._pending.start(150)

    def _tools(self):
        hs = getattr(self.ctrl, "holder_stack", None)
        out = {}
        for t, d in getattr(self.ctrl, "tools", {}).items():
            stack = hs(d) if hs else None
            out[t] = ToolShape.from_table(dict(d, HOLDER_STACK=stack) if stack else d)
        return out

    def _holder(self, td):
        hs = getattr(self.ctrl, "holder_stack", None)
        return hs(td, check=False) if hs else None

    @staticmethod
    def _checked(zm):
        from .. import prefs

        zm.checks = prefs.sim_checks()
        return zm

    def _compute_zmap(self, upto_line=None, local=False):
        doc = self.doc
        st = doc.result.stock if (doc and doc.result) else None
        if not doc or not doc.trace or not st or "max" not in st:
            return
        # Tischdrehachsen rechnet der Simulationsdienst (noch) nicht: dann lokal
        if upto_line is None and not local and self._kin() is None and self._start_remote(doc, st):
            return
        zm = self._checked(zmap_for(st, self._kin()))
        moves = doc.trace.moves
        if upto_line is not None and upto_line >= 0:
            moves = [m for m in moves if m.line <= upto_line]
        zm.run(moves, self._tools())
        self._apply_zmap(doc, zm, [(e.line, e.text, e.pos) for e in zm.events])

    def _apply_zmap(self, doc, zm, events):
        self.view.zmap = zm
        SimView.zmap_version += 1
        self.view.diff = None
        if self.target_tris is not None:
            self.view.diff = zm.h - target_heights(zm, self.target_tris)
        if events and hasattr(self.ctrl, "add_sim_findings"):
            self.ctrl.add_sim_findings(doc, events)
        self.view.update()

    # ---------------------------------------------------------------- Simulationsdienst (cyclo-simd)
    def _start_remote(self, doc, st) -> bool:
        """Abtrag im Simulationsdienst rechnen lassen. False = lokal rechnen (aus, nicht möglich).

        Der Dienst schickt die Änderungen am Werkstück abschnittsweise (``RemoteTimeline``): daraus
        entstehen das Ergebnis, der Programm-Test und die Live-Anzeige beim Fräsen."""
        from .. import prefs

        if prefs.get("sim_service") != "service" or getattr(self.ctrl, "machine_model", None) is None:
            return False
        try:
            from ..sim.remote import RemoteSim, build_job, snapshot_step

            with open(doc.gcode_path, encoding="utf-8") as f:
                gcode = f.read()
            ctrl = self.ctrl
            job = build_job(gcode, doc.gcode_path, getattr(ctrl, "tools", {}), st, ctrl.current_datum(st),
                            ctrl.machine_model, ctrl.machine, ctrl.travel_limits(), ctrl._home_params(),
                            getattr(ctrl, "rapid_mm_min", 10000.0),
                            snapshot_moves=snapshot_step(len(doc.trace.moves)),
                            subpath=getattr(ctrl, "subpath", None), checks=prefs.sim_checks(),
                            holders=getattr(ctrl, "holder_stack", None))
        except Exception as ex:  # Auftrag nicht baubar -> lokal, aber Grund zeigen
            self._remote_warn(_t("Simulationsdienst: Auftrag nicht erstellt ({0}) – rechne lokal").format(ex))
            return False
        quality = str(prefs.get("sim_service_quality") or "auto")
        key = (job.key(), quality)
        if self._remote_job is not None and self._remote_job[0] is doc and self._remote_job[4] == key:
            return True  # derselbe Auftrag läuft schon
        tl = self._remote_tl
        if tl is not None and tl[0] is doc and tl[2] == key and tl[1].complete and tl[4] is doc.trace:
            self._apply_zmap(doc, tl[1].final_zmap(), tl[3])  # schon fertig gerechnet
            return True
        addr = str(prefs.get("sim_service_address") or "")
        token = str(prefs.get("sim_service_token") or "")
        if self._remote is None or (self._remote.address, self._remote.token) != (addr, token):
            if self._remote is not None:
                self._remote.close()
            self._remote = RemoteSim(addr, token)
        self._remote_job = (doc, st, job, {"events": [], "tl": None, "datum": tuple(job.offsets.work[job.offsets.active][:3])}, key)
        bridge, jid = self._bridge, job.job_id

        def prepare(j, hello, q=quality):
            from ..sim.remote import resolve_cells

            j.settings.max_cells = resolve_cells(q, hello)

        self._remote.submit(job, lambda m, p: bridge.message.emit(jid, m, p), prepare)
        self.view.remote_note = _t("Simulationsdienst rechnet …")
        self.view.update()
        return True

    def _remote_cancel(self):
        if self._remote is not None:
            self._remote.cancel()
        self._remote_job = None
        self.view.remote_note = ""

    def _remote_warn(self, text):
        if not self._remote_warned:
            self._remote_warned = True
            self.ctrl.notify("info", text)

    def _busy_elsewhere(self) -> bool:
        """Programm-Test oder Live-Anzeige zeigt gerade einen Zwischenstand – nicht mit dem Endstand überschreiben."""
        return bool(getattr(self, "testing", False)) or time.monotonic() - getattr(self, "_live_t", -1e9) < 5.0

    def _on_remote(self, jid, msg, payload):
        if self._remote_job is None or self._remote_job[2].job_id != jid:
            return  # Antwort auf einen inzwischen ersetzten Auftrag
        doc, st, job, acc, key = self._remote_job
        if doc is not self.doc:
            return
        t = msg.TYPE
        if t == "progress":
            self.view.remote_note = _t("Simulationsdienst {0:.0f} %").format(msg.percent)
            self.view.update()
        elif t == "finding":
            from .. import prefs

            if msg.kind in prefs.sim_checks():
                pos = None
                if msg.position:   # Maschinenkoordinaten -> Programm (wie die lokale Rechnung)
                    d = acc.get("datum") or (0.0, 0.0, 0.0)
                    q = list(msg.position) + [0.0] * 6
                    pos = (q[0] - d[0], q[1] - d[1], q[2] - d[2], q[4])
                acc["events"].append((msg.line, msg.text, pos))
        elif t == "snapshot":
            from ..sim.remote import RemoteTimeline

            try:
                if acc["tl"] is None:
                    acc["tl"] = RemoteTimeline(st, job.settings.max_cells)  # max_cells nach prepare()
                    self._remote_tl = (doc, acc["tl"], key, acc["events"], doc.trace)
                acc["tl"].add(msg, payload)
            except Exception as ex:
                self._remote.cancel()
                self._remote_job = None
                self._remote_tl = None
                self.view.remote_note = ""
                self._remote_warn(_t("Simulationsdienst: Ergebnis unlesbar ({0}) – rechne lokal").format(ex))
                self._compute_zmap(local=True)
        elif t == "result":
            self._remote_job = None
            self._remote_warned = False  # nach Erfolg wieder einmal warnen dürfen
            tl = acc["tl"]
            if msg.ok and tl is not None and tl.complete:
                self.view.remote_note = _t("Simulationsdienst: {0:.1f} s").format(msg.compute_s)
                if self._busy_elsewhere():
                    if acc["events"] and hasattr(self.ctrl, "add_sim_findings"):
                        self.ctrl.add_sim_findings(doc, acc["events"])
                else:
                    self._apply_zmap(doc, tl.final_zmap(), acc["events"])
            else:  # Dienst konnte nicht rechnen (z. B. Fehler im Programm aus seiner Sicht) -> selbst rechnen
                self.view.remote_note = ""
                self._remote_tl = None
                why = "; ".join(msg.errors[:2]) if msg.errors else _t("kein Ergebnis")
                self._remote_warn(_t("Simulationsdienst: {0} – rechne lokal").format(why))
                self._compute_zmap(local=True)
        elif t == "error":
            self._remote_job = None
            self.view.remote_note = ""
            if msg.code == "cancelled":
                return
            self._remote_tl = None
            self._remote_warn(_t("{0} – rechne lokal").format(msg.text))
            self._compute_zmap(local=True)

    # Zwischenstände: aus dem Dienst, wenn vorhanden, sonst selbst rechnen
    def _active_timeline(self):
        tl = self._remote_tl  # gilt nur für genau diese Bahn (nach neuer Übersetzung: neue Bahn, neuer Auftrag)
        return tl[1] if tl is not None and tl[0] is self.doc and tl[4] is getattr(self.doc, "trace", None) else None

    def _new_zmap(self, st):
        tl = self._active_timeline()
        if tl is not None:
            zm = self._checked(tl.new_zmap())
            zm.kin = self._kin()
            return zm
        return self._checked(zmap_for(st, self._kin()))

    def _zmap_run(self, zm, start: int, stop: int):
        """``zm`` (Stand nach ``start`` Bewegungen) auf den Stand nach ``stop`` Bewegungen bringen."""
        moves = self.doc.trace.moves
        tl = self._active_timeline()
        if tl is not None:
            start = tl.advance(zm, start, stop)
        if stop > start:
            zm.run(moves, self._tools(), start, stop)

    def _load_target(self):
        path, _ = QFileDialog.getOpenFileName(self, _t("Fertigteil (STL) laden"), "", _t("STL (*.stl *.STL)"))
        if path:
            self.load_target(path)

    def load_target(self, path):
        try:
            self.target_tris = load_stl(path)
        except Exception as e:  # Datei unlesbar
            self.ctrl.notify("error", _t('STL nicht lesbar: {0}').format(e))
            return
        self.set_mode("work")
        self._compute_zmap()
        self.ctrl.notify("info", _t('Soll-Ist-Vergleich mit {0}').format(path.split('/')[-1]))

    def set_progress(self, gcode_line):
        """Programmlauf: Abtrag fortlaufend bis zur aktuellen Zeile (nur neue Bewegungen)."""
        self._live_t = time.monotonic()
        self.view.done_line = gcode_line
        if self.view.mode == "work" and self.doc is not None and self.doc.trace:
            moves = self.doc.trace.moves
            if self.view.zmap is None or getattr(self, "_run_doc", None) is not self.doc:
                st = self.doc.result.stock if self.doc.result else None
                if not st or "max" not in st:
                    return
                self.view.zmap = self._new_zmap(st)
                self._run_doc, self._idx = self.doc, 0
            # bis zur ersten Bewegung der aktuellen Zeile vorrücken (Wiederholungen laufen der Reihe nach)
            j = self._idx
            while j < len(moves) and moves[j].line != gcode_line:
                j += 1
            if j < len(moves) and j > self._idx:
                self._zmap_run(self.view.zmap, self._idx, j)
                self._idx = j
                SimView.zmap_version += 1
        self.view.update()

    def set_cursor(self, gcode_line):
        """Programmieren: Werkzeug und Maschine an der Position des Cursorsatzes zeigen."""
        self.ctrl.prog_cursor_gline = gcode_line
        if getattr(self, "testing", False):
            return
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
        td0 = getattr(self.ctrl, "tools", {}).get(last.tool, {})
        self.view.tool_data, self.view.holder = td0 or None, self._holder(td0)
        self.view.tool_b = q[4] if len(q) > 4 else 0.0
        m = self.view.machine
        if m is not None:
            from ..sim.machinecheck import default_datum

            d = default_datum(m, self.doc.result.stock if self.doc.result else None)
            td = getattr(self.ctrl, "tools", {}).get(last.tool, {})
            self.view.tool_len = float(td.get("L", 0.0))
            self.view.tool_radius = float(td.get("R", 3.0))
            self.view.joints = m.joints_for(q, d, self.view.tool_len, bool(getattr(last, "tcp", False)))
            if getattr(m, "rotates", False):
                p, u = m.work_frame(q, d, bool(getattr(last, "tcp", False)), self.view.tool_len)
                self.view.tool_pos, self.view.tool_axis = tuple(float(v) for v in p), tuple(float(v) for v in u)
        self._update_envelope()
        self.view.update()

    def on_state(self, st):
        key = (tuple(st.g5x_offset[:3]), st.tool_length)
        if self.view.show_envelope and key != getattr(self, "_env_key", None):
            self._env_key = key
            self._update_envelope(st)
        if self.follow_machine:
            pos = (st.actual[0], st.actual[1], st.actual[2])
            j = {"X": st.machine[0], "Y": st.machine[1], "Z": st.machine[2], "A": st.machine[3],
                 "B": st.machine[4], "C": st.machine[5]}
            m = self.view.machine
            if m is not None and getattr(m, "rotates", False):   # Spitze im (ungedrehten) Werkstück
                from ..sim.workframe import work_from_joints

                p, u = work_from_joints(m, j, tuple(st.g5x_offset[:3]), st.tool_length)
                pos = tuple(float(v) for v in p)
                self.view.tool_axis = tuple(float(v) for v in u)
            td = getattr(self.ctrl, "tools", {}).get(getattr(st, "tool", 0), {}) or None
            if pos != self.view.tool_pos or j != self.view.joints or td is not self.view.tool_data:
                self.view.tool_pos = pos
                self.view.joints = j
                self.view.tool_len = st.tool_length
                self.view.tool_data, self.view.holder = td, self._holder(td or {})
                self.view.tool_b = st.machine[4]
                self.view.update()
