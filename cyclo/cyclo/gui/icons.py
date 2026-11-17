"""Einfache, im Code gezeichnete Symbole (eigene Gestaltung, keine Fremdgrafiken)."""

from __future__ import annotations

from functools import lru_cache

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF


def _poly(*pts):
    return QPolygonF([QPointF(x, y) for x, y in pts])


def _draw(name: str, p: QPainter, c: QColor):
    pen = QPen(c, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    if name == "home":
        p.drawPolyline(_poly((5, 15), (16, 5), (27, 15)))
        p.drawRect(QRectF(8, 14, 16, 13))
        p.drawRect(QRectF(14, 19, 4, 8))
    elif name == "files":
        path = QPainterPath()
        path.moveTo(4, 9); path.lineTo(12, 9); path.lineTo(14, 12); path.lineTo(28, 12)
        path.lineTo(28, 26); path.lineTo(4, 26); path.closeSubpath()
        p.drawPath(path)
    elif name == "tables":
        p.drawRect(QRectF(5, 6, 22, 20))
        for y in (12, 19):
            p.drawLine(QPointF(5, y), QPointF(27, y))
        p.drawLine(QPointF(13, 6), QPointF(13, 26))
    elif name == "program":
        p.drawRect(QRectF(6, 4, 16, 24))
        for y in (10, 15, 20):
            p.drawLine(QPointF(9, y), QPointF(18, y))
        p.drawPolyline(_poly((20, 26), (28, 14), (30, 16), (22, 28), (20, 28), (20, 26)))
    elif name == "manual":
        p.drawPolyline(_poly((10, 27), (8, 18), (8, 12)))
        for x, top in ((11, 6), (15, 4), (19, 5), (23, 8)):
            p.drawLine(QPointF(x, 17), QPointF(x, top))
        p.drawPolyline(_poly((23, 8), (24, 20), (20, 27), (10, 27)))
    elif name == "run":
        p.setBrush(c)
        p.drawPolygon(_poly((10, 6), (26, 16), (10, 26)))
    elif name == "machine":
        p.drawEllipse(QRectF(10, 10, 12, 12))
        for i in range(8):
            import math

            a = i * math.pi / 4
            p.drawLine(QPointF(16 + 7 * math.cos(a), 16 + 7 * math.sin(a)),
                       QPointF(16 + 11 * math.cos(a), 16 + 11 * math.sin(a)))
    elif name == "back":
        p.drawPolyline(_poly((14, 8), (6, 16), (14, 24)))
        p.drawLine(QPointF(6, 16), QPointF(26, 16))
    elif name == "status":
        p.drawArc(QRectF(5, 7, 22, 22), 0, 180 * 16)
        p.drawLine(QPointF(16, 18), QPointF(22, 11))
        p.drawLine(QPointF(5, 18), QPointF(27, 18))
    elif name == "calc":
        p.drawRect(QRectF(7, 4, 18, 24))
        p.drawRect(QRectF(10, 7, 12, 5))
        for x in (11, 16, 21):
            for y in (17, 22):
                p.drawPoint(QPointF(x, y))
    elif name == "keyboard":
        p.drawRect(QRectF(3, 9, 26, 15))
        for x in (7, 12, 17, 22, 26):
            p.drawPoint(QPointF(x, 14))
        p.drawLine(QPointF(9, 20), QPointF(23, 20))
    elif name == "settings":
        p.drawEllipse(QRectF(12, 12, 8, 8))
        p.drawEllipse(QRectF(6, 6, 20, 20))
    elif name == "bell":
        path = QPainterPath()
        path.moveTo(8, 23); path.lineTo(8, 15); path.cubicTo(8, 7, 24, 7, 24, 15)
        path.lineTo(24, 23); path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(6, 23), QPointF(26, 23))
        p.drawPoint(QPointF(16, 27))
    elif name == "help":
        p.drawEllipse(QRectF(5, 5, 22, 22))
        p.drawArc(QRectF(12, 9, 8, 8), 0, 180 * 16)
        p.drawLine(QPointF(20, 13), QPointF(16, 18))
        p.drawPoint(QPointF(16, 23))
    elif name == "bug":
        p.drawEllipse(QRectF(10, 11, 12, 16))           # Körper
        p.drawEllipse(QRectF(12.5, 6, 7, 6))            # Kopf
        p.drawLine(QPointF(16, 13), QPointF(16, 27))    # Flügelnaht
        p.drawLine(QPointF(14, 7), QPointF(11, 3))      # Fühler
        p.drawLine(QPointF(18, 7), QPointF(21, 3))
        for y, dx in ((15, 6), (19, 7), (23, 6)):       # Beine
            p.drawLine(QPointF(10.5, y), QPointF(10.5 - dx, y - 2))
            p.drawLine(QPointF(21.5, y), QPointF(21.5 + dx, y - 2))
    elif name == "max":
        p.drawRect(QRectF(7, 7, 18, 18))
    elif name == "close":
        p.drawLine(QPointF(9, 9), QPointF(23, 23))
        p.drawLine(QPointF(23, 9), QPointF(9, 23))
    elif name == "add":
        p.drawLine(QPointF(16, 6), QPointF(16, 26))
        p.drawLine(QPointF(6, 16), QPointF(26, 16))
    elif name == "spindle":
        p.drawEllipse(QRectF(6, 6, 20, 20))
        p.drawLine(QPointF(16, 6), QPointF(16, 26))
        p.drawLine(QPointF(6, 16), QPointF(26, 16))
    elif name == "coolant":
        path = QPainterPath()
        path.moveTo(16, 4); path.cubicTo(28, 18, 22, 28, 16, 28); path.cubicTo(10, 28, 4, 18, 16, 4)
        p.drawPath(path)
    elif name == "power":
        p.drawArc(QRectF(6, 7, 20, 20), 120 * 16, 300 * 16)
        p.drawLine(QPointF(16, 4), QPointF(16, 15))
    elif name == "estop":
        p.setBrush(QColor("#d23b2f"))
        p.setPen(QPen(QColor("#f3c614"), 3))
        p.drawEllipse(QRectF(4, 4, 24, 24))
    else:
        p.drawRect(QRectF(6, 6, 20, 20))


@lru_cache(maxsize=256)
def icon(name: str, color: str = "#e8eaed", size: int = 32) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 32.0, size / 32.0)
    _draw(name, p, QColor(color))
    p.end()
    return QIcon(pm)
