"""Symbole der Werkzeugtypen – schlichte, eigene Umrisse (Schaft oben, Schneide unten)."""

from __future__ import annotations

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

_CACHE: dict = {}
SHANK = QColor("#8d96a0")
CUT = QColor("#2f7fd8")


def _poly(p, pts, color):
    p.setBrush(color)
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))


def draw(p: QPainter, kind: str, s: float):
    """Symbol in ein Quadrat der Kantenlänge s zeichnen."""
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor("#30363c"), max(1.0, s / 40)))
    cx = s / 2
    sw = s * 0.16                       # halbe Schaftbreite
    top, mid, bot = s * 0.06, s * 0.45, s * 0.94
    if kind in ("face", "disc"):
        _poly(p, [(cx - sw, top), (cx + sw, top), (cx + sw, s * 0.52), (cx - sw, s * 0.52)], SHANK)
        if kind == "face":
            _poly(p, [(s * 0.1, s * 0.52), (s * 0.9, s * 0.52), (s * 0.9, bot), (s * 0.1, bot)], CUT)
            for x in (0.22, 0.42, 0.62, 0.82):
                p.drawLine(QPointF(s * x, bot - s * 0.12), QPointF(s * x, bot))
        else:
            p.setBrush(CUT)
            p.drawRect(QRectF(s * 0.06, s * 0.62, s * 0.88, s * 0.14))
            p.drawLine(QPointF(cx, s * 0.52), QPointF(cx, s * 0.62))
        return
    if kind == "probe":
        _poly(p, [(cx - sw, top), (cx + sw, top), (cx + sw, s * 0.4), (cx - sw, s * 0.4)], SHANK)
        p.drawLine(QPointF(cx, s * 0.4), QPointF(cx, s * 0.78))
        p.setBrush(QColor("#d9473b"))
        p.drawEllipse(QPointF(cx, s * 0.82), s * 0.1, s * 0.1)
        return
    if kind in ("turn", "turn_in"):
        # Drehmeißel: Schaft, Wendeplatte an der Spitze (innen: schlanke Bohrstange)
        bw = sw if kind == "turn" else sw * 0.6
        _poly(p, [(cx - bw, top), (cx + bw, top), (cx + bw, s * 0.7), (cx - bw, s * 0.7)], SHANK)
        _poly(p, [(cx - bw, s * 0.7), (cx + bw, s * 0.7), (cx + bw - s * 0.04, bot - s * 0.08), (cx - bw - s * 0.14, bot)],
              CUT)
        return
    if kind == "boring":
        _poly(p, [(cx - sw, top), (cx + sw, top), (cx + sw, bot), (cx - sw, bot)], SHANK)
        _poly(p, [(cx + sw, bot - s * 0.2), (cx + sw + s * 0.22, bot - s * 0.12), (cx + sw, bot - s * 0.04)], CUT)
        return
    # Schaft
    _poly(p, [(cx - sw, top), (cx + sw, top), (cx + sw, mid), (cx - sw, mid)], SHANK)
    w = sw * (0.9 if kind in ("engrave", "center") else 1.0)
    if kind in ("drill", "center", "chamfer", "engrave"):
        tip = {"drill": 0.18, "center": 0.22, "chamfer": 0.32, "engrave": 0.45}[kind]
        body_end = bot - s * tip
        if kind == "chamfer":
            _poly(p, [(cx - s * 0.3, mid), (cx + s * 0.3, mid), (cx, bot)], CUT)
        else:
            _poly(p, [(cx - w, mid), (cx + w, mid), (cx + w, body_end), (cx, bot), (cx - w, body_end)], CUT)
            if kind == "drill":
                for k in range(3):
                    y = mid + (body_end - mid) * (k + 0.3) / 3
                    p.drawLine(QPointF(cx - w, y + s * 0.06), QPointF(cx + w, y - s * 0.02))
        return
    body = [(cx - w, mid), (cx + w, mid), (cx + w, bot), (cx - w, bot)]
    if kind == "ball":
        path = QPainterPath(QPointF(cx - w, mid))
        path.lineTo(cx + w, mid)
        path.lineTo(cx + w, bot - w)
        path.arcTo(QRectF(cx - w, bot - 2 * w, 2 * w, 2 * w), 0, -180)
        path.closeSubpath()
        p.setBrush(CUT)
        p.drawPath(path)
        return
    if kind == "torus":
        r = w * 0.45
        path = QPainterPath(QPointF(cx - w, mid))
        path.lineTo(cx + w, mid)
        path.lineTo(cx + w, bot - r)
        path.quadTo(cx + w, bot, cx + w - r, bot)
        path.lineTo(cx - w + r, bot)
        path.quadTo(cx - w, bot, cx - w, bot - r)
        path.closeSubpath()
        p.setBrush(CUT)
        p.drawPath(path)
        return
    _poly(p, body, CUT)
    if kind in ("tap", "threadmill"):
        step = (bot - mid) / 6
        for k in range(1, 6):
            y = mid + k * step
            p.drawLine(QPointF(cx - w - s * 0.04, y), QPointF(cx + w + s * 0.04, y - step * 0.5))
    elif kind == "reamer":
        for x in (-0.5, 0.0, 0.5):
            p.drawLine(QPointF(cx + w * x, mid + s * 0.04), QPointF(cx + w * x, bot - s * 0.02))
    elif kind == "endmill":
        p.drawLine(QPointF(cx - w, mid + s * 0.14), QPointF(cx + w, mid + s * 0.04))
        p.drawLine(QPointF(cx - w, mid + s * 0.32), QPointF(cx + w, mid + s * 0.22))


def pixmap(kind: str, size: int = 32) -> QPixmap:
    key = (kind, size)
    if key not in _CACHE:
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        draw(p, kind or "other", float(size))
        p.end()
        _CACHE[key] = pm
    return _CACHE[key]


def icon(kind: str) -> QIcon:
    ic = QIcon()
    for s in (16, 24, 32, 48, 64):
        ic.addPixmap(pixmap(kind, s))
    return ic
