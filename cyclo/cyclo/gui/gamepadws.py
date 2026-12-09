"""Einstellungen → Gamepad: Controller live sehen und die Belegung lernen."""

from __future__ import annotations

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from ..i18n import _t
from . import gamepad as gp

FACE = {"b0": QColor("#4caf50"), "b1": QColor("#e53935"), "b2": QColor("#1e88e5"), "b3": QColor("#fdd835")}


class PadView(QWidget):
    """Schematischer Controller (Xbox-Anordnung); gedrückte Elemente leuchten, Sticks zeigen den Ausschlag."""

    W, H = 460.0, 250.0

    def __init__(self, state: gp.PadState | None, parent=None):
        super().__init__(parent)
        self.state = state
        self.mark: set[str] = set()      # hervorgehobene Bedienelemente (gewählte Zeile der Belegung)
        self.setMinimumSize(380, 200)

    def sizeHint(self):
        from PyQt5.QtCore import QSize
        return QSize(460, 250)

    def v(self, cid):
        return self.state.value(cid) if self.state is not None else 0.0

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = min(self.width() / self.W, self.height() / self.H)
        p.translate((self.width() - self.W * s) / 2, (self.height() - self.H * s) / 2)
        p.scale(s, s)
        pal = self.palette()
        fg = pal.windowText().color()
        base = pal.base().color()
        mid = QColor(fg)
        mid.setAlpha(70)
        hi = pal.highlight().color()
        f = QFont(self.font())
        f.setPointSizeF(9)
        f.setBold(True)
        p.setFont(f)

        def outline(cids):
            return QPen(hi, 3) if self.mark & set(cids) else QPen(mid, 1.5)

        # Körper mit Griffen
        body = QPainterPath()
        body.addRoundedRect(QRectF(60, 48, 340, 145), 50, 50)
        for r in (QRectF(38, 80, 140, 160), QRectF(282, 80, 140, 160)):
            grip = QPainterPath()
            grip.addEllipse(r)
            body = body.united(grip)
        p.setPen(QPen(mid, 2))
        p.setBrush(base)
        p.drawPath(body)

        # Trigger (Füllstand) und Schultertasten
        for cid, x in (("a2+", 95), ("a5+", 305)):
            r = QRectF(x, 4, 60, 18)
            p.setPen(outline([cid]))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, 6, 6)
            val = self.v(cid)
            if val > 0.01:
                p.setPen(Qt.NoPen)
                p.setBrush(hi)
                p.drawRoundedRect(QRectF(x, 4, 60 * val, 18), 6, 6)
            p.setPen(fg)
            p.drawText(r, Qt.AlignCenter, gp.control_label(cid))
        for cid, x in (("b4", 85), ("b5", 295)):
            r = QRectF(x, 28, 80, 16)
            p.setPen(outline([cid]))
            p.setBrush(hi if self.v(cid) else Qt.NoBrush)
            p.drawRoundedRect(r, 7, 7)
            p.setPen(fg)
            p.drawText(r, Qt.AlignCenter, gp.control_label(cid))

        def stick(cx, cy, ax, ay, btn):
            cids = [f"a{ax}+", f"a{ax}-", f"a{ay}+", f"a{ay}-", btn]
            p.setPen(outline(cids))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, cy), 27, 27)
            dx = self.v(f"a{ax}+") - self.v(f"a{ax}-")
            dy = self.v(f"a{ay}+") - self.v(f"a{ay}-")
            p.setPen(QPen(mid, 1))
            p.setBrush(hi if self.v(btn) else QColor(fg.red(), fg.green(), fg.blue(), 150))
            p.drawEllipse(QPointF(cx + dx * 17, cy + dy * 17), 10, 10)

        stick(135, 100, 0, 1, "b9")
        stick(280, 158, 3, 4, "b10")

        # Steuerkreuz
        cx, cy = 182, 158
        for cid, (x, y, w, h) in (("a6-", (cx - 30, cy - 9, 21, 18)), ("a6+", (cx + 9, cy - 9, 21, 18)),
                                  ("a7-", (cx - 9, cy - 30, 18, 21)), ("a7+", (cx - 9, cy + 9, 18, 21))):
            p.setPen(outline([cid]))
            p.setBrush(hi if self.v(cid) >= gp.PRESS else Qt.NoBrush)
            p.drawRect(QRectF(x, y, w, h))
        p.setPen(QPen(mid, 1.5))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(cx - 9, cy - 9, 18, 18))

        # A B X Y
        for cid, (x, y) in (("b3", (330, 76)), ("b2", (306, 100)), ("b1", (354, 100)), ("b0", (330, 124))):
            col = QColor(FACE[cid])
            pressed = self.v(cid) >= gp.PRESS
            if not pressed:
                col.setAlpha(60)
            p.setPen(outline([cid]))
            p.setBrush(col)
            p.drawEllipse(QPointF(x, y), 12, 12)
            p.setPen(fg)
            p.drawText(QRectF(x - 12, y - 12, 24, 24), Qt.AlignCenter, gp.control_label(cid))

        # View / Menu / Xbox
        for cid, (x, y, r) in (("b6", (205, 100, 8)), ("b7", (255, 100, 8)), ("b8", (230, 74, 11))):
            p.setPen(outline([cid]))
            p.setBrush(hi if self.v(cid) else Qt.NoBrush)
            p.drawEllipse(QPointF(x, y), r, r)
        f.setPointSizeF(7)
        f.setBold(False)
        p.setFont(f)
        p.setPen(fg)
        p.drawText(QRectF(180, 110, 50, 14), Qt.AlignCenter, "View")
        p.drawText(QRectF(230, 110, 50, 14), Qt.AlignCenter, "Menu")
        p.end()


class GamepadPage(QWidget):
    """Status, Controllerbild und Belegungstabelle (mit „Lernen“)."""

    def __init__(self, pad: gp.Gamepad | None, mapping: dict, axes: str = "XYZ", step: float | None = None,
                 parent=None):
        super().__init__(parent)
        self.pad = pad
        self.axes = axes
        self.map = dict(gp.DEFAULT_MAP)
        self.map.update(mapping or {})
        self.learning: str | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(9, 9, 9, 9)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.view = PadView(pad.state if pad is not None else None)
        lay.addWidget(self.view)
        self.calibrations = None                 # nach „Nullpunkt setzen“: alle Kalibrierungen
        crow = QHBoxLayout()
        self.cal_btn = QPushButton(_t("Nullpunkt setzen"))
        self.cal_btn.setToolTip(_t("Sticks loslassen, dann drücken: die Ruhelage wird zur Mitte."))
        self.cal_btn.clicked.connect(self.calibrate)
        self.live = QLabel()
        self.live.setStyleSheet("font-family: monospace")
        crow.addWidget(self.cal_btn)
        crow.addWidget(self.live, 1)
        lay.addLayout(crow)
        self.table = QTableWidget(len(gp.FUNCTIONS), 3)
        self.table.setHorizontalHeaderLabels([_t("Funktion"), _t("Belegung"), ""])
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.learn_btns = {}
        for row, (key, _text, _kind) in enumerate(gp.FUNCTIONS):
            self.table.setItem(row, 0, QTableWidgetItem(gp.function_label(key, axes)))
            self.table.setItem(row, 1, QTableWidgetItem())
            b = QPushButton(_t("Lernen"))
            b.setCheckable(True)
            b.clicked.connect(lambda on, k=key: self.learn(k if on else None))
            self.table.setCellWidget(row, 2, b)
            self.learn_btns[key] = b
        self.table.setMinimumHeight(220)
        self.table.itemSelectionChanged.connect(self._mark)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        clear = QPushButton(_t("Belegung löschen"))
        clear.clicked.connect(self.clear_selected)
        reset = QPushButton(_t("Standardbelegung"))
        reset.clicked.connect(self.reset)
        row.addWidget(clear)
        row.addWidget(reset)
        row.addStretch(1)
        lay.addLayout(row)
        hint = QLabel(_t("Lernen: Knopf in der Zeile drücken, dann am Controller die Taste drücken bzw. den Stick "
                         "oder Trigger in die gewünschte Richtung bewegen. Ein Element gehört immer nur zu einer "
                         "Funktion. Während dieses Fenster offen ist, fährt die Maschine nicht.")
                     + (" " + _t("Aktuelle Schrittweite: {0:g}").format(step) if step else ""))
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray")
        lay.addWidget(hint)
        self._fill()
        self._update_status()
        self._live()
        if pad is not None:
            pad.changed.connect(self._changed)
            pad.connected.connect(self._update_status)

    def detach(self):
        if self.pad is not None:
            for sig, fn in ((self.pad.changed, self._changed), (self.pad.connected, self._update_status)):
                try:
                    sig.disconnect(fn)
                except TypeError:
                    pass

    # ---------------------------------------------------------------- Anzeige
    def _fill(self):
        for row, (key, _text, _kind) in enumerate(gp.FUNCTIONS):
            it = self.table.item(row, 1)
            if self.learning == key:
                it.setText(_t("… Taste drücken / bewegen"))
            else:
                it.setText(gp.control_label(self.map.get(key, "")))
            self.learn_btns[key].setChecked(self.learning == key)
        self._mark()

    def _mark(self):
        rows = {i.row() for i in self.table.selectedItems()}
        self.view.mark = {self.map.get(gp.FUNCTIONS[r][0], "") for r in rows} - {""}
        self.view.update()

    def _update_status(self, *_):
        pad = self.pad
        if pad is None or pad.fd is None:
            found = gp.find_devices()
            self.status.setText(_t("Kein Controller verbunden. Anstecken bzw. per Bluetooth koppeln – er wird "
                                   "automatisch erkannt.") if found or pad is None else
                                _t("Kein Controller gefunden (/dev/input/js* fehlt). Controller anstecken; "
                                   "bleibt es leer, Kernelmodul laden: sudo modprobe joydev"))
        else:
            self.status.setText(_t("Verbunden: {0} ({1}, {2} Achsen, {3} Tasten)").format(
                pad.name, pad.path, pad.axes_count, pad.buttons_count) + (
                "" if pad.mode == "evdev" else "\n" + _t(
                    "Nur js-Schnittstelle (kein Leserecht auf /dev/input/event*): Zustand wird nicht "
                    "zurückgelesen. Abhilfe: sudo usermod -aG input $USER, dann neu anmelden.")))
        self.view.update()

    # ---------------------------------------------------------------- Lernen
    def learn(self, key: str | None):
        self.learning = key
        self._fill()

    def assign(self, key: str, cid: str):
        for k, v in list(self.map.items()):
            if v == cid and k != key:
                self.map[k] = ""
        self.map[key] = cid
        self.learning = None
        self._fill()

    def calibrate(self):
        if self.pad is None or self.pad.fd is None:
            return
        self.calibrations = self.pad.calibrate()
        self._live()
        self.status.setText(self.status.text().split("\n")[0] + "\n" + _t("Nullpunkt gesetzt – mit OK speichern."))

    def _live(self):
        st = self.pad.state if self.pad is not None else None
        if st is None or self.pad.fd is None:
            self.live.setText("")
            return
        parts = []
        for n, name in ((0, "LX"), (1, "LY"), (3, "RX"), (4, "RY")):
            if n in st.raw:
                parts.append(f"{name} {st.deflection(n) * 100:+4.0f}%")
        self.live.setText("  ".join(parts))

    def _changed(self, cid: str, value: float):
        self.view.update()
        self._live()
        if self.learning and value >= gp.PRESS:
            self.assign(self.learning, cid)

    def clear_selected(self):
        for r in {i.row() for i in self.table.selectedItems()}:
            self.map[gp.FUNCTIONS[r][0]] = ""
        self._fill()

    def reset(self):
        self.map = dict(gp.DEFAULT_MAP)
        self.learning = None
        self._fill()

    def mapping(self) -> dict:
        """Nur die Abweichungen von der Standardbelegung (so gespeichert)."""
        return {k: v for k, v in self.map.items() if gp.DEFAULT_MAP.get(k) != v}
