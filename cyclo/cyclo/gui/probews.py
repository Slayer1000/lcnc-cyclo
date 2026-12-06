"""Antasten im Handbetrieb: Messmethode wählen, Parameter, Hilfebild, Ergebnis und Bezugspunkt setzen."""

from __future__ import annotations

import math

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt5.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .. import probing
from ..i18n import N_
from ..i18n import tr as _t
from ..presets import ROWS
from .frame import Workspace
from .presetws import preset_name
from .workspaces import MONO

PART = QColor("#9aa3ad")
PART_EDGE = QColor("#5d6670")
PROBE = QColor("#1f6fd1")
ARROW = QColor("#d13a2f")
BG = QColor("#ffffff")

# Felder: Schlüssel -> (Beschriftung, Standardwert)
NUM_FIELDS = {
    "offset": (N_("Versatz auf die Fläche"), 10.0),
    "d": (N_("Durchmesser (ca.)"), 20.0),
    "w": (N_("Breite X (ca.)"), 50.0),
    "h": (N_("Breite Y (ca.)"), 50.0),
    "depth": (N_("Absenken um"), 5.0),
    "safety": (N_("Sicherheitsabstand"), 5.0),
    "dist": (N_("Abstand der Punkte"), 50.0),
    "ring": (N_("Ring-Durchmesser"), 20.0),
    "zref": (N_("Höhe der Fläche Z"), 0.0),
    "search": (N_("Antastweg max."), 20.0),
    "feed": (N_("Antastvorschub F"), 100.0),
    "retract": (N_("Rückzug"), 2.0),
}


def visible_fields(key, p):
    """Welche Eingaben eine Methode braucht (abhängig von innen/außen)."""
    inside = p.get("inside", True)
    f = {"edge": ["dir"], "corner": ["corner", "kind"] + ([] if inside else ["offset"]),
         "circle": ["kind", "points"] + ([] if inside else ["d", "depth", "safety"]),
         "slot": ["kind", "axis"] + ([] if inside else ["w", "depth", "safety"]),
         "rect": ["kind"] + ([] if inside else ["w", "h", "depth", "safety"]),
         "rotation": ["dir", "dist"],
         "fixture": ["dir", "dist", "center"] + (["safety"] if p.get("center") == "sides" else []),
         "calib": ["calib"] + (["ring"] if p.get("kind", "radius") == "radius" else ["zref"]),
         "sphere": ["points", "d", "safety"]}[key]
    return f + ["search", "feed", "retract"]


KIND_TEXT = {"corner": (N_("Außenecke"), N_("Innenecke")), "circle": (N_("Zapfen"), N_("Bohrung")),
             "slot": (N_("Steg"), N_("Nut")), "rect": (N_("Rechteckzapfen"), N_("Rechtecktasche"))}


# ---------------------------------------------------------------- Hilfebilder
def _arrow(p: QPainter, a: QPointF, b: QPointF, color=ARROW, w=1.6):
    p.setPen(QPen(color, w, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(a, b)
    ang = math.atan2(b.y() - a.y(), b.x() - a.x())
    s = 3 + 1.5 * w
    pts = [b, QPointF(b.x() - s * math.cos(ang - 0.4), b.y() - s * math.sin(ang - 0.4)),
           QPointF(b.x() - s * math.cos(ang + 0.4), b.y() - s * math.sin(ang + 0.4))]
    p.setBrush(color)
    p.setPen(Qt.NoPen)
    p.drawPolygon(QPolygonF(pts))


def _probe(p: QPainter, c: QPointF, r):
    p.setPen(QPen(PROBE.darker(130), 1.5))
    p.setBrush(PROBE)
    p.drawEllipse(c, r, r)


def _part(p: QPainter, shape):
    p.setPen(QPen(PART_EDGE, 2))
    p.setBrush(PART)
    if isinstance(shape, QPainterPath):
        p.drawPath(shape)
    else:
        p.drawRect(shape)


def draw_method(p: QPainter, key: str, prm: dict, w: float, h: float):
    """Schematische Draufsicht (Z-: Seitenansicht) der Messmethode mit Antastrichtungen."""
    p.setRenderHint(QPainter.Antialiasing)
    s = min(w, h) / 100.0
    p.save()
    p.translate((w - 100 * s) / 2, (h - 100 * s) / 2)
    p.scale(s, s)
    p.fillRect(QRectF(0, 0, 100, 100), BG)
    pr = 4.0
    inside = prm.get("inside", True)

    def P(x, y):  # Werkstückkoordinaten 0..100, Y nach oben
        return QPointF(x, 100 - y)

    if key == "edge":
        d = prm.get("dir", "X+")
        if d == "Z-":
            _part(p, QRectF(10, 60, 80, 30))
            _probe(p, P(50, 62), pr)
            p.setPen(QPen(PROBE.darker(130), 2))
            p.drawLine(P(50, 66), P(50, 95))
            _arrow(p, P(60, 62), P(60, 44))
        else:
            ax, sg = d[0], (1 if d[1] == "+" else -1)
            if ax == "X":
                _part(p, QRectF(55, 10, 40, 80) if sg > 0 else QRectF(5, 10, 40, 80))
                c = P(25 if sg > 0 else 75, 50)
                _probe(p, c, pr)
                _arrow(p, QPointF(c.x() + 6 * sg, c.y()), QPointF(c.x() + 24 * sg, c.y()))
            else:
                _part(p, QRectF(10, 5, 80, 40) if sg > 0 else QRectF(10, 55, 80, 40))
                c = P(50, 25 if sg > 0 else 75)
                _probe(p, c, pr)
                _arrow(p, QPointF(c.x(), c.y() - 6 * sg), QPointF(c.x(), c.y() - 24 * sg))
    elif key == "corner":
        k = prm.get("corner", "--")
        sx, sy = (-1 if k[0] == "-" else 1), (-1 if k[1] == "-" else 1)
        cx, cy = 50 + 20 * sx, 50 + 20 * sy
        if inside:
            path = QPainterPath()
            path.addRect(QRectF(0, 0, 100, 100))
            hole = QPainterPath()
            x0, x1 = (cx - 70, cx) if sx > 0 else (cx, cx + 70)
            y0, y1 = (cy - 70, cy) if sy > 0 else (cy, cy + 70)
            hole.addRect(QRectF(P(x0, y1), P(x1, y0)))
            _part(p, path.subtracted(hole))
            c = P(cx - 14 * sx, cy - 14 * sy)
            _probe(p, c, pr)
            _arrow(p, QPointF(c.x() + 5 * sx, c.y()), QPointF(c.x() + 12 * sx, c.y()))
            _arrow(p, QPointF(c.x(), c.y() - 5 * sy), QPointF(c.x(), c.y() - 12 * sy))
        else:
            x0, x1 = (cx - 70, cx) if sx > 0 else (cx, cx + 70)
            y0, y1 = (cy - 70, cy) if sy > 0 else (cy, cy + 70)
            _part(p, QRectF(P(x0, y1), P(x1, y0)))
            st = P(cx + 12 * sx, cy + 12 * sy)
            _probe(p, st, pr)
            p.setPen(QPen(PROBE, 1.2, Qt.DashLine))
            a = P(cx + 12 * sx, cy - 12 * sy)
            b = P(cx - 12 * sx, cy + 12 * sy)
            p.drawLine(st, a)
            p.drawLine(st, b)
            _arrow(p, a, QPointF(a.x() - 7 * sx, a.y()))
            _arrow(p, b, QPointF(b.x(), b.y() + 7 * sy))
    elif key == "sphere":
        p.setPen(QPen(PART_EDGE, 2))
        p.setBrush(PART)
        p.drawRect(QRectF(46, 70, 8, 25))                         # Stiel
        g = QPainterPath()
        g.addEllipse(P(50, 52), 22, 22)
        _part(p, g)
        _probe(p, P(50, 86), pr)
        _arrow(p, P(50, 80), P(50, 76))
        for sx in (-1, 1):
            _probe(p, P(50 + 34 * sx, 48), pr)
            _arrow(p, P(50 + 29 * sx, 48), P(50 + 24 * sx, 48))
    elif key in ("circle", "calib"):
        if key == "calib" and prm.get("kind", "radius") == "length":
            _part(p, QRectF(10, 60, 80, 30))
            _probe(p, P(50, 62), pr)
            p.setPen(QPen(PROBE.darker(130), 2))
            p.drawLine(P(50, 66), P(50, 95))
            _arrow(p, P(60, 62), P(60, 44))
            p.setPen(QPen(PART_EDGE, 1, Qt.DashLine))
            p.drawLine(P(5, 40), P(95, 40))
        else:
            n = 4 if key == "calib" else int(prm.get("points", 4))
            ins = True if key == "calib" else inside
            if ins:
                path = QPainterPath()
                path.addRect(QRectF(10, 10, 80, 80)) if key == "circle" else path.addEllipse(P(50, 50), 45, 45)
                hole = QPainterPath()
                hole.addEllipse(P(50, 50), 28, 28)
                _part(p, path.subtracted(hole))
                _probe(p, P(50, 50), pr)
                for i in range(n):
                    a = 2 * math.pi * i / n
                    _arrow(p, P(50 + 7 * math.cos(a), 50 + 7 * math.sin(a)),
                           P(50 + 22 * math.cos(a), 50 + 22 * math.sin(a)))
            else:
                path = QPainterPath()
                path.addEllipse(P(50, 50), 22, 22)
                _part(p, path)
                for i in range(n):
                    a = 2 * math.pi * i / n
                    c = P(50 + 38 * math.cos(a), 50 + 38 * math.sin(a))
                    _probe(p, c, pr)
                    _arrow(p, P(50 + 33 * math.cos(a), 50 + 33 * math.sin(a)),
                           P(50 + 26 * math.cos(a), 50 + 26 * math.sin(a)))
    elif key in ("slot", "rect"):
        axes = ["X", "Y"] if key == "rect" else [prm.get("axis", "X")]
        if inside:
            path = QPainterPath()
            path.addRect(QRectF(0, 0, 100, 100))
            hole = QPainterPath()
            if key == "rect":
                hole.addRect(QRectF(22, 28, 56, 44))
            elif axes[0] == "X":
                hole.addRect(QRectF(30, -1, 40, 102))
            else:
                hole.addRect(QRectF(-1, 30, 102, 40))
            _part(p, path.subtracted(hole))
            _probe(p, P(50, 50), pr)
            for ax in axes:
                for sg in (1, -1):
                    v = (sg, 0) if ax == "X" else (0, sg)
                    _arrow(p, P(50 + 6 * v[0], 50 + 6 * v[1]), P(50 + 16 * v[0], 50 + 16 * v[1]))
        else:
            if key == "rect":
                _part(p, QRectF(30, 34, 40, 32))
            elif axes[0] == "X":
                _part(p, QRectF(36, 5, 28, 90))
            else:
                _part(p, QRectF(5, 36, 90, 28))
            for ax in axes:
                for sg in (1, -1):
                    v = (sg, 0) if ax == "X" else (0, sg)
                    c = P(50 + 34 * v[0], 50 + 34 * v[1])
                    _probe(p, c, pr)
                    _arrow(p, P(50 + 29 * v[0], 50 + 29 * v[1]), P(50 + 22 * v[0], 50 + 22 * v[1]))
    elif key == "rotation":
        d = prm.get("dir", "Y+")
        sg = 1 if d[1] == "+" else -1
        p.save()
        p.translate(50, 50)
        p.rotate(-6)
        p.translate(-50, -50)
        if d[0] == "Y":
            _part(p, QRectF(5, 5, 90, 40) if sg > 0 else QRectF(5, 55, 90, 40))
        else:
            _part(p, QRectF(55, 5, 40, 90) if sg > 0 else QRectF(5, 5, 40, 90))
        p.restore()
        for t in (25, 75):
            c = P(t, 50 - 25 * sg) if d[0] == "Y" else P(50 - 25 * sg, t)
            _probe(p, c, pr)
            if d[0] == "Y":
                _arrow(p, QPointF(c.x(), c.y() - 6 * sg), QPointF(c.x(), c.y() - 18 * sg))
            else:
                _arrow(p, QPointF(c.x() + 6 * sg, c.y()), QPointF(c.x() + 18 * sg, c.y()))
    elif key == "fixture":
        _draw_fixture(p, prm, P, pr)
    p.restore()


FIXTURE_ROT = {"Y-": 0, "X+": 90, "Y+": 180, "X-": -90}


def _draw_fixture(p: QPainter, prm, P, pr):
    """Draufsicht Schraubstock: Antasten von der Öffnung her gegen den festen Backen (unten im Bild bei
    Richtung Y−), 2 Punkte auf der Spannfläche, Z auf dem Grundkörper, wahlweise die Backenseiten."""
    d = prm.get("dir") if prm.get("dir") in FIXTURE_ROT else "Y-"
    p.save()
    p.translate(50, 50)
    p.rotate(-FIXTURE_ROT[d])
    p.translate(-50, -50)

    def R(x0, y0, x1, y1):
        return QRectF(P(x0, y1), P(x1, y0))

    p.setPen(QPen(PART_EDGE, 0.6))
    p.setBrush(QBrush(PART.lighter(125)))
    p.drawRect(R(16, 6, 84, 96))
    _part(p, R(22, 10, 78, 30))
    _part(p, R(22, 74, 78, 94))
    sg = -1 if float(prm.get("dist") or 0) < 0 else 1
    for x in (50, 50 + 24 * sg):
        _probe(p, P(x, 46), pr)
        _arrow(p, P(x, 41), P(x, 32))
    p.setPen(QPen(ARROW, 1.2))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(P(50, 46), 8.5, 8.5)
    f = QFont()
    f.setPointSizeF(5)
    p.setFont(f)
    p.save()
    p.translate(P(62, 57))
    p.rotate(FIXTURE_ROT[d])                  # Schrift aufrecht
    p.drawText(QRectF(-7, -4, 14, 8), Qt.AlignCenter, "Z−")
    p.restore()
    if prm.get("center") == "sides":
        for x, s_ in ((12, 1), (88, -1)):
            _probe(p, P(x, 20), pr * 0.8)
            _arrow(p, P(x + 3 * s_, 20), P(x + 7 * s_, 20))
    p.restore()


class MethodPicture(QWidget):
    def __init__(self):
        super().__init__()
        self.key, self.prm = "edge", {}
        self.setMinimumSize(200, 200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set(self, key, prm):
        self.key, self.prm = key, dict(prm)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        draw_method(p, self.key, self.prm, self.width(), self.height())
        p.end()


def method_icon(key, size=40):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    draw_method(p, key, {}, size, size)
    p.end()
    return QIcon(pm)


# ---------------------------------------------------------------- Arbeitsbereiche
class ProbeWS(Workspace):
    """Messmethode wählen und Parameter eingeben."""

    title = _t("Antasten")
    key = "probe"

    def __init__(self, ctrl):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        lay = QHBoxLayout(self.body)
        lay.setContentsMargins(8, 8, 8, 8)
        self.list = QListWidget()
        self.list.setIconSize(QSize(40, 40))
        self.list.setFixedWidth(310)
        for k, name in probing.METHODS.items():
            it = QListWidgetItem(method_icon(k), _t(name))
            it.setData(Qt.UserRole, k)
            self.list.addItem(it)
        lay.addWidget(self.list)
        mid = QVBoxLayout()
        self.picture = MethodPicture()
        mid.addWidget(self.picture, 1)
        self.form = QGridLayout()
        self.form.setHorizontalSpacing(10)
        mid.addLayout(self.form)
        lay.addLayout(mid, 1)
        self.rows = {}
        r = 0

        def choice(key, label, opts):
            nonlocal r
            box = QWidget()
            hl = QHBoxLayout(box)
            hl.setContentsMargins(0, 0, 0, 0)
            grp = QButtonGroup(box)
            for val, text in opts:
                b = QPushButton(text)
                b.setCheckable(True)
                b.setProperty("val", val)
                b.setMinimumHeight(34)
                grp.addButton(b)
                hl.addWidget(b)
            grp.buttons()[0].setChecked(True)
            grp.buttonClicked.connect(lambda _b: self._changed())
            lab = QLabel(label)
            self.form.addWidget(lab, r, 0)
            self.form.addWidget(box, r, 1)
            self.rows[key] = (lab, box, grp)
            r += 1

        choice("dir", _t("Antastrichtung"), [(d, d.replace("-", "−")) for d in probing.DIRS])
        choice("corner", _t("Lage der Ecke"), [("-+", "↖ X− Y+"), ("++", "↗ X+ Y+"), ("--", "↙ X− Y−"),
                                               ("+-", "↘ X+ Y−")])
        choice("kind", _t("Art"), [(False, ""), (True, "")])
        choice("axis", _t("Messrichtung"), [("X", "X"), ("Y", "Y")])
        choice("points", _t("Punkte"), [(4, "4"), (3, "3")])
        choice("center", _t("Mitte quer"), [("start", _t("Startposition")), ("sides", _t("Backenseiten antasten"))])
        choice("calib", _t("Kalibrieren"), [("radius", _t("Radius im Ring")), ("length", _t("Länge auf Fläche"))])
        for key, (label, dflt) in NUM_FIELDS.items():
            lab = QLabel(_t(label))
            ed = QLineEdit(f"{dflt:g}")
            ed.setAlignment(Qt.AlignRight)
            ed.setFont(QFont(MONO))
            ed.editingFinished.connect(self._changed)
            unit = QLabel("mm/min" if key == "feed" else "mm")
            self.form.addWidget(lab, r, 0)
            self.form.addWidget(ed, r, 1)
            self.form.addWidget(unit, r, 2)
            self.rows[key] = (lab, ed, unit)
            r += 1
        s = ctrl.probe_settings()
        for k in ("search", "feed", "retract"):
            self.rows[k][1].setText(f"{getattr(s, k):g}")
        self.ball = QLabel()
        self.ball.setStyleSheet("color: gray")
        self.form.addWidget(self.ball, r, 0, 1, 3)
        # Funktaster: Zustand des Bereit-Eingangs (nur wenn PROBE_READY_PIN eingetragen ist)
        self.radio = QLabel()
        self.form.addWidget(self.radio, r + 1, 0, 1, 3)
        self._radio_last = None
        ctrl.stateChanged.connect(lambda _st: self._radio_state())
        self._radio_state()
        self.list.currentRowChanged.connect(lambda _r: self._changed())
        self.list.setCurrentRow(0)

    @property
    def method_key(self):
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it else "edge"

    def _choice(self, key):
        grp = self.rows[key][2]
        b = grp.checkedButton()
        return b.property("val") if b else None

    def params(self) -> dict:
        key = self.method_key
        p = {"inside": bool(self._choice("kind"))}
        if key in ("rotation", "fixture"):
            p["dir"] = self._choice("dir") if self._choice("dir") != "Z-" else "Y+"
        else:
            p["dir"] = self._choice("dir")
        p["corner"] = self._choice("corner")
        p["axis"] = self._choice("axis")
        p["points"] = self._choice("points")
        p["kind"] = self._choice("calib")
        p["center"] = self._choice("center")
        for k in NUM_FIELDS:
            try:
                p[k] = float(self.rows[k][1].text().replace(",", "."))
            except ValueError:
                p[k] = None
        return p

    def settings(self):
        s = self.ctrl.probe_settings()
        p = self.params()
        for k in ("search", "feed", "retract"):
            if p.get(k):
                setattr(s, k, p[k])
        return s

    def _changed(self):
        key = self.method_key
        p = self.params()
        vis = set(visible_fields(key, p))
        for k, widgets in self.rows.items():
            for w in widgets:
                if isinstance(w, QWidget):
                    w.setVisible(k in vis)
        if key in KIND_TEXT:
            for b, t in zip(self.rows["kind"][2].buttons(), KIND_TEXT[key]):
                b.setText(_t(t))
        # Z- gibt es nur bei Position/Kante
        zbtn = [b for b in self.rows["dir"][2].buttons() if b.property("val") == "Z-"][0]
        zbtn.setVisible(key == "edge")
        if key != "edge" and zbtn.isChecked():
            self.rows["dir"][2].buttons()[2].setChecked(True)
            p = self.params()
        self.picture.set(key, p)
        t, d = self.ctrl.probe_tool()
        if d:
            self.ball.setText(_t("Tastsystem T{0} „{1}“, Kugelradius {2:.4f}").format(
                t, d.get("NAME", ""), self.ctrl.probe_settings().ball_r))
        else:
            self.ball.setText(_t("Kein Tastsystem eingewechselt (Werkzeug {0})").format(self.ctrl.probe_number()))

    def _radio_state(self):
        from .. import prefs

        if not self.isVisible() and self._radio_last is not None:
            return
        hw = self.ctrl.probe_hw()
        ready = self.ctrl.probe_ready() if hw["ready"] else "none"
        if ready == self._radio_last:
            return
        self._radio_last = ready
        self.radio.setVisible(ready != "none")
        if ready is True:
            self.radio.setText("● " + _t("Funktaster bereit"))
            self.radio.setStyleSheet("color: #2e7d32")
        elif ready is False:
            self.radio.setText("○ " + (_t("Funktaster aus – wird beim Start eingeschaltet")
                                        if (hw["on"] or hw["signal"]) and prefs.get("probe_auto_on") else
                                        _t("Funktaster aus – bitte einschalten")))
            self.radio.setStyleSheet("color: #c0392b")
        else:
            self.radio.setText("? " + _t("Funktaster: Zustand nicht lesbar ({0})").format(hw["ready"]))
            self.radio.setStyleSheet("color: gray")

    def start(self):
        key = self.method_key
        p = self.params()
        for k in visible_fields(key, p):
            if k in NUM_FIELDS and p.get(k) is None:
                self.ctrl.notify("error", _t("{0}: keine gültige Zahl").format(_t(NUM_FIELDS[k][0])))
                return False
        return self.ctrl.start_probe(key, p, self.settings())

    def on_state(self, st):
        tool = st.tool
        if tool != getattr(self, "_tool", None):
            self._tool = tool
            self._changed()


RESULT_KEYS = [("X", N_("Mitte / Position X")), ("Y", N_("Mitte / Position Y")), ("Z", N_("Position Z")),
               ("D", N_("Durchmesser")), ("W", N_("Breite X / Nutbreite")), ("H", N_("Breite Y")),
               ("ROT", N_("Drehung (°)")), ("R", N_("Kugelradius")), ("RB", N_("Tasterradius an der Kugel")),
               ("DL", N_("Längenabweichung"))]
SETTABLE = ("X", "Y", "Z", "ROT")


class ProbeResultWS(Workspace):
    """Messergebnis, Sollwerte und Bezugspunkt setzen."""

    title = _t("Messergebnis")
    key = "proberesult"
    HINT = _t("Der Bezugspunkt wird so gesetzt, dass die gemessene Stelle den Sollwert erhält. "
              "Eine Drehung wird als Grunddrehung (ROT) eingetragen.")
    HINT_FIXTURE = _t("Lage des Spannmittels: Ursprung (Spannfläche fester Backen, Mitte, Oberkante "
                      "Grundkörper) und Drehung. „Spannmittellage setzen“ trägt sie unter Tabellen → "
                      "Spannmittel als Aufspannung ein; der Bezugspunkt bleibt unverändert.")

    def __init__(self, ctrl):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.result = None
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(12, 8, 12, 8)
        self.text = QLabel(_t("Noch nicht gemessen"))
        self.text.setWordWrap(True)
        lay.addWidget(self.text)
        grid = QGridLayout()
        for c, t in enumerate([_t("Größe"), _t("Messwert"), _t("Sollwert"), _t("übernehmen")]):
            lab = QLabel(t)
            lab.setStyleSheet("color: gray")
            grid.addWidget(lab, 0, c)
        big = QFont(MONO)
        big.setPointSize(14)
        self.rows = {}
        for r, (k, name) in enumerate(RESULT_KEYS, start=1):
            lab = QLabel(_t(name))
            val = QLabel("")
            val.setFont(big)
            val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(lab, r, 0)
            grid.addWidget(val, r, 1)
            soll = chk = None
            if k in SETTABLE:
                soll = QLineEdit("0")
                soll.setFont(big)
                soll.setAlignment(Qt.AlignRight)
                chk = QCheckBox()
                grid.addWidget(soll, r, 2)
                grid.addWidget(chk, r, 3)
            self.rows[k] = (lab, val, soll, chk)
        lay.addLayout(grid)
        self.target_row = QWidget()
        tl = QHBoxLayout(self.target_row)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(QLabel(_t("In Bezugspunkt:")))
        self.target = QComboBox()
        self.target.addItem(_t("aktiver Bezugspunkt"), None)
        for nr in range(ROWS):
            self.target.addItem(preset_name(nr), nr)
        tl.addWidget(self.target)
        tl.addStretch(1)
        lay.addWidget(self.target_row)
        self.hint = hint = QLabel(self.HINT)
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray")
        lay.addWidget(hint)
        lay.addStretch(1)
        ctrl.probeFinished.connect(self.show_result)
        self.show_result(None, None)

    def show_result(self, result, error):
        if error:
            self.text.setText("<b style='color:#c0392b'>" + error + "</b>")
            return
        self.result = result
        vals = result.values if result else {}
        fixture = bool(result and result.method == "fixture")
        if result:
            self.text.setText(result.text)
        self.target_row.setVisible(not fixture)
        self.hint.setText(self.HINT_FIXTURE if fixture else self.HINT)
        for k, (lab, val, soll, chk) in self.rows.items():
            on = k in vals
            for w in (lab, val, soll, chk):
                if w is not None:
                    w.setVisible((on or not result) and not (fixture and w in (soll, chk)))
            val.setText(f"{vals[k]:+.4f}" if on else "")
            if chk is not None:
                chk.setChecked(on)

    def apply(self):
        if not self.result:
            self.ctrl.notify("info", _t("Noch nicht gemessen"))
            return False
        if self.result.method == "fixture":
            return self.apply_fixture()
        soll, rot = {}, None
        for k, (_lab, _val, ed, chk) in self.rows.items():
            if chk is None or not chk.isChecked() or k not in self.result.values:
                continue
            try:
                v = float(ed.text().replace(",", ".") or 0)
            except ValueError:
                self.ctrl.notify("error", _t("{0}: '{1}' ist keine Zahl").format(k, ed.text()))
                return False
            if k == "ROT":
                rot = v
            else:
                soll[k] = v
        if rot is not None:
            return self.ctrl.apply_probe(self.result, {}, self.target.currentData(), rot_soll=rot)
        return self.ctrl.apply_probe(self.result, soll, self.target.currentData())

    def apply_fixture(self):
        if not self.result or self.result.method != "fixture":
            self.ctrl.notify("info", _t("Zuerst mit „Lage Spannmittel“ antasten"))
            return False
        return self.ctrl.apply_fixture_probe(self.result)

    def save_calibration(self):
        if not self.result or not ({"R", "RB", "DL"} & set(self.result.values)):
            self.ctrl.notify("info", _t("Zuerst das Tastsystem kalibrieren"))
            return False
        return self.ctrl.apply_probe_calibration(self.result)
