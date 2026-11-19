"""Bereiche der Steuerungsoberfläche:

  1 Steuerungsleiste (links)           4 Arbeitsbereiche (Mitte)
  2 Informationsleiste (oben)    5 Maschinenherstellerleiste (rechts)
  3 Anwendungsleiste             6 Funktionsleiste (unten)
"""

from __future__ import annotations

from ..i18n import _t

from PyQt5.QtCore import QDateTime, QEvent, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QAbstractButton, QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QSlider,
    QSplitter, QStackedWidget, QTabBar, QToolButton, QVBoxLayout, QWidget,
)

from .icons import icon


def _tool_button(text, icon_name, color="#e8eaed", checkable=False, size=34):
    b = QToolButton()
    b.setText(text)
    b.setIcon(icon(icon_name, color))
    b.setIconSize(QSize(size, size))
    b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
    b.setCheckable(checkable)
    b.setFixedWidth(84)
    b.setMinimumHeight(64)
    b.setFocusPolicy(Qt.NoFocus)
    return b


# --------------------------------------------------------------------- 1
class ModeBar(QFrame):
    modeSelected = pyqtSignal(str)
    backRequested = pyqtSignal()
    toolRequested = pyqtSignal(str)  # status | calc | keyboard | settings

    def __init__(self, modes):
        super().__init__()
        self.setObjectName("ModeBar")
        self.setFixedWidth(92)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 6, 4, 6)
        lay.setSpacing(4)
        back = _tool_button(_t("Zurück"), "back")
        back.clicked.connect(self.backRequested)
        lay.addWidget(back)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background:#555")
        lay.addWidget(line)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = {}
        for key, title, ic in modes:
            b = _tool_button(title, ic, checkable=True)
            b.clicked.connect(lambda _=False, k=key: self.modeSelected.emit(k))
            self.group.addButton(b)
            self.buttons[key] = b
            lay.addWidget(b)
        lay.addStretch(1)
        for key, title, ic in (("status", _t("Status"), "status"), ("calc", _t("Rechner"), "calc"),
                               ("keyboard", _t("Tastatur"), "keyboard"), ("settings", _t("Einstell."), "settings"),
                               ("power", _t("Aus"), "power")):
            b = _tool_button(title, ic, size=26)
            b.setMinimumHeight(52)
            b.clicked.connect(lambda _=False, k=key: self.toolRequested.emit(k))
            lay.addWidget(b)
        self.clock = QLabel()
        self.clock.setObjectName("Clock")
        self.clock.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.clock)
        t = QTimer(self)
        t.timeout.connect(self._tick)
        t.start(1000)
        self._tick()

    def _tick(self):
        self.clock.setText(QDateTime.currentDateTime().toString("HH:mm\ndd.MM.yy"))

    def set_mode(self, key):
        if key in self.buttons:
            self.buttons[key].setChecked(True)


# --------------------------------------------------------------------- 2
class InfoBar(QFrame):
    helpRequested = pyqtSignal()
    bugRequested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setObjectName("InfoBar")
        self.setFixedHeight(48)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 4, 8, 4)
        lay.setSpacing(8)
        # Titel und Herkunftsanzeige dürfen schrumpfen (werden abgeschnitten), damit die Zeile das
        # Fenster nie über den Bildschirm hinaus verbreitert
        self.title = ShrinkLabel(_t("Start"), 140)
        self.title.setObjectName("ModeTitle")
        lay.addWidget(self.title)
        lay.addSpacing(24)
        self.chips = {}
        for key in ("machine", "prog", "T", "S", "F", "ov", "tcp"):
            c = QLabel("")
            c.setProperty("chip", True)
            self.chips[key] = c
            lay.addWidget(c)
        lay.addStretch(1)
        self.backend = ShrinkLabel("", 0)
        self.backend.setStyleSheet("color: gray;")
        self.backend.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay.addWidget(self.backend)
        self.bell = QToolButton()
        self.bell.setIcon(icon("bell", "#6b737b"))
        self.bell.setIconSize(QSize(26, 26))
        self.bell.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.bell.setPopupMode(QToolButton.InstantPopup)
        self.menu = QMenu(self)
        self.bell.setMenu(self.menu)
        lay.addWidget(self.bell)
        bb = QToolButton()
        bb.setIcon(icon("bug", "#6b737b"))
        bb.setIconSize(QSize(26, 26))
        bb.setToolTip(_t("Fehler melden"))
        bb.clicked.connect(self.bugRequested)
        lay.addWidget(bb)
        hb = QToolButton()
        hb.setIcon(icon("help", "#6b737b"))
        hb.setIconSize(QSize(26, 26))
        hb.clicked.connect(self.helpRequested)
        lay.addWidget(hb)
        self._messages = []

    def set_chip(self, key, text, state=None):
        c = self.chips[key]
        c.setText(text)
        c.setVisible(bool(text))
        if c.property("state") != state:
            c.setProperty("state", state)
            c.style().unpolish(c)
            c.style().polish(c)

    def add_message(self, kind, text):
        self._messages.insert(0, (kind, text))
        del self._messages[50:]
        self.menu.clear()
        for k, t in self._messages:
            a = self.menu.addAction(("⚠ " if k == "error" else "ℹ ") + t)
            a.setEnabled(False)
        self.menu.addSeparator()
        self.menu.addAction(_t("Alle löschen"), self.clear_messages)
        n = sum(1 for k, _ in self._messages if k == "error")
        self.bell.setText(str(n) if n else "")
        self.bell.setIcon(icon("bell", "#d23b2f" if n else "#6b737b"))

    def clear_messages(self):
        self._messages.clear()
        self.menu.clear()
        self.bell.setText("")
        self.bell.setIcon(icon("bell", "#6b737b"))


# --------------------------------------------------------------------- 4
class ShrinkLabel(QLabel):
    """Label, das bei Platz seine volle Breite bekommt, bei Platzmangel aber bis auf min_w
    schrumpft (wird dann abgeschnitten) – bestimmt nie allein die Fensterbreite."""

    def __init__(self, text="", min_w=60):
        super().__init__(text)
        self._min_w = min_w

    def minimumSizeHint(self):
        h = super().minimumSizeHint()
        return QSize(min(self._min_w, h.width()), h.height())


class CurrentOnlyStack(QStackedWidget):
    """QStackedWidget, dessen Mindestgröße nur die sichtbare Seite bestimmt (Qt nimmt sonst die
    größte aller Seiten – eine breite, gerade nicht gezeigte Anwendung machte das Fenster breiter
    als den Bildschirm)."""

    def __init__(self):
        super().__init__()
        self.currentChanged.connect(self._sync)

    def addWidget(self, w):
        i = super().addWidget(w)
        self._sync()
        return i

    def _sync(self, *_):
        cur = self.currentWidget()
        for i in range(self.count()):
            w = self.widget(i)
            if w is cur:
                w.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
            else:
                w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.updateGeometry()

    def minimumSizeHint(self):
        cur = self.currentWidget()
        return cur.minimumSizeHint() if cur is not None else super().minimumSizeHint()

    def sizeHint(self):
        cur = self.currentWidget()
        return cur.sizeHint() if cur is not None else super().sizeHint()


class OverflowBar(QWidget):
    """Werkzeugleiste in der Kopfzeile, die nie breiter als ihr Platz wird.

    Passen nicht alle Knöpfe, werden die hinteren ausgeblendet und stehen im Menü „⋯“.
    Was die Anwendung selbst aus- oder einblendet (z. B. Schnitt-Schieberegler), wird beachtet.
    Gleiche Schnittstelle wie bisher: addWidget, insertWidget, setSpacing.
    """

    def __init__(self):
        super().__init__()
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(4)
        self._items: list = []
        self._want: dict = {}
        self._busy = False
        self.more = QToolButton()
        self.more.setText("⋯")
        self.more.setToolTip(_t("Weitere Funktionen"))
        self.more.setPopupMode(QToolButton.InstantPopup)
        self.more.setMenu(QMenu(self.more))
        self.more.menu().aboutToShow.connect(self._fill_menu)
        self.more.hide()
        self._lay.addStretch(1)  # Knöpfe rechtsbündig, nicht gestreckt
        self._lay.addWidget(self.more)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._pending = False

    # Schnittstelle wie QHBoxLayout
    def setSpacing(self, n):
        self._lay.setSpacing(n)

    def addWidget(self, w, *a):
        self.insertWidget(len(self._items), w)

    def insertWidget(self, index, w, *a):
        self._items.insert(index, w)
        # nur ausdrücklich ausgeblendete Widgets bleiben aus (neue Widgets ohne Eltern gelten in Qt
        # bis zum ersten Anzeigen ebenfalls als "hidden")
        self._want[id(w)] = not (w.isHidden() and w.testAttribute(Qt.WA_WState_ExplicitShowHide))
        self._lay.insertWidget(index + 1, w)
        w.installEventFilter(self)
        self._relayout_later()

    def count(self):
        return len(self._items)

    def minimumSizeHint(self):
        return QSize(self.more.sizeHint().width(), super().minimumSizeHint().height())

    def sizeHint(self):
        sp = self._lay.spacing()
        wid = sum(w.sizeHint().width() + sp for w in self._items if self._want.get(id(w)))
        return QSize(wid, super().sizeHint().height())

    def eventFilter(self, obj, ev):
        if not self._busy and ev.type() in (QEvent.ShowToParent, QEvent.HideToParent) and id(obj) in self._want:
            self._want[id(obj)] = ev.type() == QEvent.ShowToParent
            self.updateGeometry()
            self._relayout_later()
        return False

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._relayout()

    def _relayout_later(self):
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self._relayout)

    def _relayout(self):
        self._pending = False
        sp = self._lay.spacing()
        wanted = [w for w in self._items if self._want.get(id(w))]
        widths = [w.sizeHint().width() + sp for w in wanted]
        avail = self.width()
        overflow = sum(widths) > avail
        if overflow:
            avail -= self.more.sizeHint().width() + sp
        self._busy = True
        try:
            x = 0
            self._over = []
            fits = True
            for w in self._items:
                if not self._want.get(id(w)):
                    w.setVisible(False)
                    continue
                need = w.sizeHint().width() + sp
                fits = fits and (x + need <= avail or not overflow)
                w.setVisible(fits)
                if fits:
                    x += need
                else:
                    self._over.append(w)
            self.more.setVisible(bool(self._over))
        finally:
            self._busy = False

    def _fill_menu(self):
        m = self.more.menu()
        m.clear()
        for w in getattr(self, "_over", []):
            if isinstance(w, QAbstractButton):
                text = w.text().replace("\n", " ").strip() or w.toolTip()
                sub = w.menu() if hasattr(w, "menu") else None
                if sub is not None:
                    sm = m.addMenu(text)
                    for act in sub.actions():
                        sm.addAction(act)
                    continue
                a = m.addAction(w.icon(), text)
                a.setEnabled(w.isEnabled())
                if w.isCheckable():
                    a.setCheckable(True)
                    a.setChecked(w.isChecked())
                a.triggered.connect(lambda _=False, b=w: b.click())
            elif isinstance(w, QComboBox):
                sm = m.addMenu(w.toolTip() or w.currentText())
                for i in range(w.count()):
                    a = sm.addAction(w.itemText(i))
                    a.setCheckable(True)
                    a.setChecked(i == w.currentIndex())
                    a.triggered.connect(lambda _=False, c=w, i=i: c.setCurrentIndex(i))


class Workspace(QFrame):
    """Arbeitsbereich mit Kopfzeile (Titel, Maximieren, Schließen)."""

    closeRequested = pyqtSignal()
    maximizeRequested = pyqtSignal()

    title = _t("Arbeitsbereich")
    key = "ws"

    def __init__(self, ctrl=None):
        super().__init__()
        self.ctrl = ctrl
        self.setObjectName("Workspace")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.head = QFrame()
        self.head.setObjectName("WorkspaceHead")
        self.head.setFixedHeight(36)
        hl = QHBoxLayout(self.head)
        hl.setContentsMargins(10, 2, 4, 2)
        self.head_label = ShrinkLabel(self.title, 50)
        hl.addWidget(self.head_label)
        self.head_tools = OverflowBar()  # nie breiter als der Platz – Rest im Menü „⋯“
        hl.addWidget(self.head_tools, 1)
        for name, sig in (("max", self.maximizeRequested), ("close", self.closeRequested)):
            b = QToolButton()
            b.setIcon(icon(name, "#6b737b", 20))
            b.setIconSize(QSize(16, 16))
            b.clicked.connect(sig)
            hl.addWidget(b)
        outer.addWidget(self.head)
        self.body = QWidget()
        outer.addWidget(self.body, 1)

    def on_state(self, st):
        pass


class Application(QWidget):
    """Eine Anwendung (Reiter in der Anwendungsleiste) mit ihren Arbeitsbereichen.

    ``layout_spec``: Liste von Spalten, jede Spalte eine Liste von Arbeitsbereichen.
    """

    def __init__(self, key, title, layout_spec, functions=None, hidden=()):
        super().__init__()
        self.key = key
        self.title = title
        self.functions = functions or []
        self.workspaces = []
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        self.split = QSplitter(Qt.Horizontal)
        self.split.setHandleWidth(6)
        lay.addWidget(self.split)
        self.columns = []
        for col in layout_spec:
            vs = QSplitter(Qt.Vertical)
            vs.setHandleWidth(6)
            for ws in col:
                vs.addWidget(ws)
                self.workspaces.append(ws)
                ws.closeRequested.connect(lambda w=ws: self.set_visible(w, False))
                ws.maximizeRequested.connect(lambda w=ws: self.toggle_max(w))
                if ws.key in hidden:
                    ws.hide()
            self.split.addWidget(vs)
            self.columns.append(vs)
        self._maxed = None

    def set_visible(self, ws, vis):
        ws.setVisible(vis)
        for col in self.columns:
            col.setVisible(any(not w.isHidden() for w in col.findChildren(Workspace)))

    def toggle_max(self, ws):
        if self._maxed is ws:
            for w, vis in self._saved:
                w.setVisible(vis)
            self._maxed = None
        else:
            self._saved = [(w, not w.isHidden()) for w in self.workspaces]
            for w in self.workspaces:
                w.setVisible(w is ws)
            self._maxed = ws
        for col in self.columns:
            col.setVisible(any(not w.isHidden() for w in col.findChildren(Workspace)))


# --------------------------------------------------------------------- 3
class AppBar(QFrame):
    appSelected = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setObjectName("AppBar")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 0)
        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setElideMode(Qt.ElideNone)
        self.tabs.currentChanged.connect(self.appSelected)
        lay.addWidget(self.tabs)
        lay.addStretch(1)
        self.ws_button = QToolButton()
        self.ws_button.setText(_t("Arbeitsbereiche ▾"))
        self.ws_button.setPopupMode(QToolButton.InstantPopup)
        self.ws_menu = QMenu(self)
        self.ws_button.setMenu(self.ws_menu)
        lay.addWidget(self.ws_button)

    def set_apps(self, apps, current=0):
        self.tabs.blockSignals(True)
        while self.tabs.count():
            self.tabs.removeTab(0)
        for a in apps:
            self.tabs.addTab(a.title)
        self.tabs.setCurrentIndex(current)
        self.tabs.blockSignals(False)

    def fill_ws_menu(self, app):
        self.ws_menu.clear()
        for ws in app.workspaces:
            if getattr(ws, "available", True) is False:   # z. B. CAD-Modell ohne SolidCraft
                continue
            a = self.ws_menu.addAction(ws.title)
            a.setCheckable(True)
            a.setChecked(not ws.isHidden())
            a.toggled.connect(lambda on, w=ws: app.set_visible(w, on))


# --------------------------------------------------------------------- 6
class FunctionBar(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("FunctionBar")
        self.setFixedHeight(62)
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(8, 6, 8, 6)
        self.lay.setSpacing(6)

    def set_functions(self, functions):
        while self.lay.count():
            it = self.lay.takeAt(0)
            if it.widget():
                it.widget().setParent(None)
        for f in functions:
            if f is None:
                self.lay.addSpacing(18)
                continue
            if f.property("unavailable"):   # Funktion derzeit ausgeblendet (z. B. CAD ohne SolidCraft)
                continue
            if isinstance(f, QPushButton) and f.property("full_text") is None:
                f.setProperty("full_text", f.text())
            self.lay.addWidget(f)
        self.lay.addStretch(1)
        QTimer.singleShot(0, self._fit)

    # Die Softkey-Leiste bestimmt nie die Fensterbreite: reicht der Platz nicht, werden einzeilige
    # Beschriftungen zweizeilig und die Knöpfe schmaler.
    def minimumSizeHint(self):
        return QSize(200, super().minimumSizeHint().height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._fit()

    def _buttons(self):
        return [self.lay.itemAt(i).widget() for i in range(self.lay.count())
                if isinstance(self.lay.itemAt(i).widget(), QPushButton)]

    @staticmethod
    def _wrap(text):
        if "\n" in text or " " not in text:
            return text
        mid = len(text) / 2
        i = min((k for k, ch in enumerate(text) if ch == " "), key=lambda k: abs(k - mid))
        return text[:i] + "\n" + text[i + 1:]

    def _fit(self):
        bs = self._buttons()
        if not bs:
            return
        for b in bs:
            b.setText(b.property("full_text") or b.text())
            if b.property("full_pt") is None:
                b.setProperty("full_pt", b.font().pointSizeF())
            b.setStyleSheet("")
            b.setMinimumWidth(96)  # wie bisher, solange Platz ist
            b.setMaximumWidth(16777215)
        m = self.lay.contentsMargins()
        avail = self.width() - m.left() - m.right()

        def need():
            return sum(max(b.minimumWidth(), b.sizeHint().width()) for b in bs) + self.lay.spacing() * len(bs) + 18 * 2
        if need() > avail:
            for b in bs:
                b.setMinimumWidth(0)
                b.setText(self._wrap(b.text()))
        for scale in (0.9, 0.8):
            if need() <= avail:
                break
            for b in bs:  # Schriftgröße kommt aus dem Theme-Stylesheet, daher auch hier per Stylesheet
                b.setStyleSheet(f"font-size: {b.property('full_pt') * scale:.1f}pt; padding: 6px 6px;")
        if need() > avail:
            share = max(48, (avail - self.lay.spacing() * len(bs)) // len(bs))
            for b in bs:
                b.setMaximumWidth(share)


def fbutton(text, slot=None, checkable=False, checked=False):
    b = QPushButton(text)
    b.setCheckable(checkable)
    b.setChecked(checked)
    b.setFocusPolicy(Qt.NoFocus)
    if slot:
        b.clicked.connect(slot)
    return b


class OverrideSlider(QSlider):
    """Override-Poti: Doppelklick setzt auf 100 % zurück."""

    def mouseDoubleClickEvent(self, ev):
        self.setValue(100)
        ev.accept()


class SysLoadLabel(QLabel):
    """Systemlast (RT-Kerne, GUI-Kerne, RAM) – Einstellung "show_sysload"."""

    def __init__(self):
        super().__init__()
        self.setObjectName("SysLoad")
        self.setFixedWidth(96)
        self.setTextFormat(Qt.RichText)
        self.setStyleSheet("font-size: 9pt;")
        self._sampler = None
        self._timer = QTimer(self, interval=1000, timeout=self.refresh)
        self.apply_pref()

    def apply_pref(self):
        from .. import prefs

        on = bool(prefs.get("show_sysload"))
        self.setVisible(on)
        if on and not self._timer.isActive():
            from ..sysload import Sampler

            self._sampler = Sampler()
            self._timer.start()
            QTimer.singleShot(300, self.refresh)
        elif not on:
            self._timer.stop()

    @staticmethod
    def _pct(v):
        if v is None:
            return "–"
        col = "#d23b2f" if v >= 85 else "#e0a020" if v >= 60 else ""
        txt = f"{v:3.0f} %"
        return f'<span style="color:{col}">{txt}</span>' if col else txt

    def refresh(self):
        if self._sampler is None:
            return
        ld = self._sampler.sample()
        gb = 1024 ** 3
        rows = [("RT", self._pct(ld.rt)), ("GUI", self._pct(ld.gui)), ("RAM", self._pct(ld.mem_pct))]
        self.setText("<table width='100%' cellspacing='0'>" + "".join(
            f"<tr><td>{k}</td><td align='right'>{v}</td></tr>" for k, v in rows) + "</table>")

        def cpus(c):
            return ", ".join(str(n) for n in sorted(c)) or "–"

        per = " · ".join(f"{n}: {v:.0f} %" for n, v in sorted(ld.per_cpu.items()))
        self.setToolTip(
            _t("RT = isolierte Kerne ({0}), GUI = Kerne der Oberfläche ({1})").format(cpus(ld.rt_cpus), cpus(ld.gui_cpus))
            + "\n" + _t("Je Kern: {0}").format(per)
            + "\n" + _t("Arbeitsspeicher: {0:.1f} von {1:.1f} GB").format(ld.mem_used / gb, ld.mem_total / gb)
            + ("" if ld.rt_cpus else "\n" + _t("Keine isolierten Kerne (isolcpus) gefunden.")))


# --------------------------------------------------------------------- 5
class OemBar(QFrame):
    """Maschinenherstellerleiste: NOT-AUS, Maschine EIN, Spindel, Kühlmittel,
    Override-Potis und NC-Start/NC-Stopp (an der echten Maschine Hardwaretasten)."""

    def __init__(self, ctrl):
        super().__init__()
        self.ctrl = ctrl
        self.setObjectName("OemBar")
        self.setFixedWidth(108)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)

        self.estop = _tool_button(_t("NOT-AUS"), "estop", checkable=True)
        self.estop.clicked.connect(ctrl.toggle_estop)
        self.power = _tool_button(_t("Maschine"), "power", checkable=True)
        self.power.clicked.connect(ctrl.toggle_power)
        # Spindel: der aktive Zustand (M3 / M4 / M5) leuchtet, auch wenn ihn das Programm setzt
        self.sp_cw = _tool_button("M3 ↻", "spindle", checkable=True, size=22)
        self.sp_cw.setToolTip(_t("Spindel rechts (M3)"))
        self.sp_cw.clicked.connect(lambda: ctrl.backend.spindle(1, ctrl.manual_speed))
        self.sp_ccw = _tool_button("M4 ↺", "spindle", checkable=True, size=22)
        self.sp_ccw.setToolTip(_t("Spindel links (M4)"))
        self.sp_ccw.clicked.connect(lambda: ctrl.backend.spindle(-1, ctrl.manual_speed))
        self.sp_off = _tool_button(_t("M5 Spindel 0"), "spindle", checkable=True, size=22)
        self.sp_off.setToolTip(_t("Spindel aus (M5)"))
        self.sp_off.clicked.connect(lambda: ctrl.backend.spindle(0))
        self.cool = _tool_button(_t("Kühlmittel"), "coolant", checkable=True, size=24)
        self.cool.clicked.connect(lambda on: ctrl.backend.coolant(on))
        for b in (self.estop, self.power):
            b.setFixedWidth(96)
            lay.addWidget(b)
        row = QHBoxLayout()
        row.setSpacing(4)
        for b in (self.sp_cw, self.sp_ccw):
            b.setFixedWidth(46)
            row.addWidget(b)
        lay.addLayout(row)
        for b in (self.sp_off, self.cool):
            b.setFixedWidth(96)
            lay.addWidget(b)

        pots = QHBoxLayout()
        self.sliders = {}
        for key, label, maxv in (("F", "F%", 150), ("FMAX", "FMAX", 100), ("S", "S%", 150)):
            col = QVBoxLayout()
            s = OverrideSlider(Qt.Vertical)
            s.setToolTip(_t("Doppelklick: 100 %"))
            s.setRange(0, maxv)
            s.setValue(100)
            s.setMinimumHeight(120)
            s.valueChanged.connect(lambda v, k=key: ctrl.set_override(k, v / 100.0))
            lab = QLabel(label)
            lab.setAlignment(Qt.AlignCenter)
            val = QLabel("100")
            val.setAlignment(Qt.AlignCenter)
            s.valueChanged.connect(lambda v, w=val: w.setText(str(v)))
            col.addWidget(val)
            col.addWidget(s, 1, Qt.AlignHCenter)
            col.addWidget(lab)
            pots.addLayout(col)
            self.sliders[key] = s
        lay.addLayout(pots, 1)

        self.start = _tool_button(_t("NC-Start"), "run", color="#ffffff")
        self.start.setObjectName("NcStart")
        self.start.clicked.connect(ctrl.nc_start)
        self.stop = _tool_button(_t("NC-Stopp"), "close", color="#ffffff")
        self.stop.setObjectName("NcStop")
        self.stop.clicked.connect(ctrl.nc_stop)
        for b in (self.start, self.stop):
            b.setFixedWidth(96)
            b.setMinimumHeight(72)
            lay.addWidget(b)
        self.load = SysLoadLabel()
        lay.addWidget(self.load)
        ctrl.prefsChanged.connect(self.load.apply_pref)

    def on_state(self, st):
        self.estop.setChecked(st.estop)
        self.power.setChecked(st.machine_on)
        self.power.setEnabled(not st.estop)
        self.cool.setChecked(st.coolant)
        d = st.spindle_dir
        self.sp_cw.setChecked(d > 0)
        self.sp_ccw.setChecked(d < 0)
        self.sp_off.setChecked(d == 0)
        self.start.setEnabled(st.machine_on)


def spacer():
    w = QWidget()
    w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    return w
