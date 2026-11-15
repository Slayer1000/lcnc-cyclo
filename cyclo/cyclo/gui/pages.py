"""Eigene Seiten unter *Status* (Anzeigen und Knöpfe mit HAL-Pins).

Eine Seite ist eine Python-Datei, in der INI eingetragen:

    [CYCLO_PAGES]
    PAGE = seiten/maschine.py        # relativ zur INI, mehrfach möglich
    HAL_NAME = cyclo                 # Name der HAL-Komponente (Vorgabe: cyclo)

Die Datei enthält einen Titel und eine Funktion ``build(page)``:

    TITLE = "Maschine"

    def build(page):
        g = page.group("Druckluft")
        g.led("druckluft-6bar", "Druckluft 6 bar i. O.")
        page.button("tcp-ein", "TCP ein", mdi="M428")

Jeder Pin heißt in HAL ``<HAL_NAME>.<seite>.<pin>`` (Seite = Dateiname ohne .py), z. B.
``cyclo.maschine.druckluft-6bar``; verbunden wird er wie bei pyvcp in der POSTGUI_HALFILE.
Wer mehr will, baut eigene PyQt5-Widgets (``page.widget``), liest/schreibt Pins
(``page.pin``) und reagiert zyklisch (``page.every``). Ohne LinuxCNC (``--mock``) laufen die
Seiten ohne HAL: Anzeigen lassen sich dann zum Ausprobieren anklicken.
"""

from __future__ import annotations

from ..i18n import _t

import importlib.util
import json
import os
import re
import subprocess
import traceback

from PyQt5.QtCore import QRectF, QSize, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QPainter
from PyQt5.QtWidgets import (QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QProgressBar, QPushButton,
                             QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

_TYPES = {"bit": "HAL_BIT", "float": "HAL_FLOAT", "s32": "HAL_S32", "u32": "HAL_U32"}
_DIRS = {"in": "HAL_IN", "out": "HAL_OUT", "io": "HAL_IO"}
RELINK_ENV = "CYCLO_PAGES_RELINK"


# ----------------------------------------------------------------------------- Pins
class PinRef:
    """Zugriff auf einen Seiten-Pin: ``p.value`` lesen, ``p.set(v)`` schreiben."""

    def __init__(self, mgr, name, typ, direction):
        self._mgr, self.name, self.type, self.dir = mgr, name, typ, direction

    @property
    def value(self):
        return self._mgr.get(self.name)

    def set(self, v):
        self._mgr.set(self.name, v)

    @property
    def hal_name(self):
        return f"{self._mgr.hal_name}.{self.name}"


class PinStore:
    """HAL-Komponente oder (ohne HAL) einfache Werte."""

    def __init__(self, hal_name: str, use_hal: bool):
        self.hal_name = hal_name
        self.values: dict[str, object] = {}
        self.types: dict[str, tuple[str, str]] = {}
        self.hal = None
        self.comp = None
        if use_hal:
            try:
                import hal

                self.hal = hal
                self.comp = hal.component(hal_name)
            except Exception as e:  # HAL nicht erreichbar -> ohne HAL weiter
                self.error = _t("HAL-Komponente '{0}' nicht angelegt: {1}").format(hal_name, e)
                self.hal = self.comp = None

    def new(self, name, typ, direction):
        if typ not in _TYPES or direction not in _DIRS:
            raise ValueError(_t('Pin {0}: Typ {1!r} / Richtung {2!r} unbekannt').format(name, typ, direction))
        if name in self.types:
            if self.types[name] != (typ, direction):
                raise ValueError(_t('Pin {0} schon mit anderem Typ angelegt').format(name))
            return
        self.types[name] = (typ, direction)
        self.values[name] = False if typ == "bit" else 0
        if self.comp is not None:
            self.comp.newpin(name, getattr(self.hal, _TYPES[typ]), getattr(self.hal, _DIRS[direction]))

    def get(self, name):
        if self.comp is not None:
            try:
                return self.comp[name]
            except Exception:
                return self.values.get(name)
        return self.values.get(name)

    def set(self, name, v):
        typ = self.types.get(name, ("bit", "out"))[0]
        v = bool(v) if typ == "bit" else (float(v) if typ == "float" else int(v))
        self.values[name] = v
        if self.comp is not None:
            self.comp[name] = v

    def ready(self):
        if self.comp is not None:
            self.comp.ready()


# ----------------------------------------------------------------------------- Widgets
class Led(QWidget):
    def __init__(self, size=18):
        super().__init__()
        self._on = False
        self.on_color, self.off_color = QColor("#2e9a47"), QColor("#9aa1a8")
        self.setFixedSize(QSize(size + 4, size + 4))

    def set_on(self, on):
        on = bool(on)
        if on != self._on:
            self._on = on
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.on_color if self._on else self.off_color
        p.setPen(c.darker(140))
        p.setBrush(c)
        p.drawEllipse(QRectF(2, 2, self.width() - 4, self.height() - 4))
        if self._on:  # Glanzpunkt
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 90))
            p.drawEllipse(QRectF(self.width() * 0.3, self.height() * 0.22, self.width() * 0.28, self.height() * 0.22))


class _ClickRow(QFrame):
    """Zeile, die (nur ohne HAL) per Klick umschaltet – zum Ausprobieren von Seiten."""

    def __init__(self, on_click=None):
        super().__init__()
        self._click = on_click
        if on_click:
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip(_t("Ohne LinuxCNC: Klick schaltet die Anzeige zum Ausprobieren um"))

    def mousePressEvent(self, e):
        if self._click:
            self._click()
        super().mousePressEvent(e)


# ----------------------------------------------------------------------------- Aufbau-API
class Builder:
    """Gemeinsame Bausteine für Seite, Gruppe und Reihe."""

    def __init__(self, page, layout):
        self._page, self._lay = page, layout

    # -- Container
    def group(self, title: str, columns: int = 1) -> "Builder":
        """Rahmen mit Überschrift; ``columns`` > 1 verteilt die Bausteine auf Spalten."""
        box = QGroupBox(title)
        lay = QGridLayout(box) if columns > 1 else QVBoxLayout(box)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(6)
        self._add(box)
        return _GridBuilder(self._page, lay, columns) if columns > 1 else Builder(self._page, lay)

    def row(self) -> "Builder":
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self._add(w)
        return Builder(self._page, lay)

    # -- Anzeigen
    def label(self, text: str, size: int | None = None, bold: bool = False, color: str | None = None) -> QLabel:
        lb = QLabel(text)
        lb.setWordWrap(True)
        f = lb.font()
        if size:
            f.setPointSize(size)
        f.setBold(bold)
        lb.setFont(f)
        if color:
            lb.setStyleSheet(f"color: {color}")
        self._add(lb)
        return lb

    def led(self, pin: str, text: str, on_color: str | None = None, off_color: str | None = None,
            invert: bool = False, size: int = 18) -> Led:
        """Leuchte an einem Bit-Eingang. ``invert``: leuchtet, wenn der Pin FALSE ist."""
        pg = self._page
        ref = pg.pin(pin, "bit", "in")
        led = Led(size)
        led.on_color = QColor(on_color or pg.palette_ok)
        led.off_color = QColor(off_color or pg.palette_off)
        row = _ClickRow((lambda: ref.set(not ref.value)) if not pg.mgr.has_hal else None)
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.addWidget(led)
        lb = QLabel(text)
        lb.setWordWrap(True)
        lay.addWidget(lb, 1)
        self._add(row)
        pg.bind(lambda: led.set_on(bool(ref.value) != invert))
        return led

    def number(self, pin: str, text: str, fmt: str = "{:.3f}", unit: str = "", typ: str = "float") -> QLabel:
        pg = self._page
        ref = pg.pin(pin, typ, "in")
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(QLabel(text), 1)
        val = QLabel("-")
        val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        val.setFont(QFont("DejaVu Sans Mono", val.font().pointSize() + 1))
        lay.addWidget(val)
        if unit:
            lay.addWidget(QLabel(unit))
        self._add(row)
        pg.bind(lambda: val.setText(fmt.format(ref.value or 0)))
        return val

    def bar(self, pin: str, text: str, min: float = 0, max: float = 100, unit: str = "") -> QProgressBar:
        pg = self._page
        ref = pg.pin(pin, "float", "in")
        self.label(text)
        b = QProgressBar()
        b.setRange(0, 1000)
        b.setTextVisible(True)
        self._add(b)

        def upd():
            v = float(ref.value or 0)
            b.setValue(int(1000 * (v - min) / (max - min)) if max > min else 0)
            b.setFormat(f"{v:.0f} {unit}".strip())

        pg.bind(upd)
        return b

    def state(self, text: str, states: dict, default: str = "–") -> QLabel:
        """Text je nach Bit-Pins, z. B. ``{"kins-0": "TCP aus", "kins-1": "TCP ein"}``: erster aktiver gewinnt."""
        pg = self._page
        refs = [(pg.pin(p, "bit", "in"), t) for p, t in states.items()]
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(QLabel(text), 1)
        val = QLabel(default)
        val.setObjectName("PageState")
        f = val.font()
        f.setBold(True)
        val.setFont(f)
        lay.addWidget(val)
        self._add(row)
        pg.bind(lambda: val.setText(next((t for r, t in refs if r.value), default)))
        return val

    # -- Bedienelemente
    def button(self, pin: str | None, text: str, mdi: str | None = None, confirm: str | None = None,
               needs: str | None = None) -> QPushButton:
        """Taster: Pin ist TRUE, solange gedrückt. ``mdi``: G-Code beim Klick (Maschine an, Steuerung bereit).
        ``needs``: "on" (Maschine an) oder "idle" (an und kein Programm läuft); bei ``mdi`` Vorgabe "idle"."""
        pg = self._page
        ref = pg.pin(pin, "bit", "out") if pin else None
        b = QPushButton(text)
        b.setMinimumHeight(40)
        if ref is not None:
            b.pressed.connect(lambda: ref.set(True))
            b.released.connect(lambda: ref.set(False))
        if mdi:
            b.clicked.connect(lambda: pg.run_mdi(mdi, confirm))
        elif confirm and ref is not None:
            raise ValueError(_t("confirm geht nur zusammen mit mdi"))
        pg.guard(b, needs or ("idle" if mdi else None))
        self._add(b)
        return b

    def toggle(self, pin: str, text: str, initial: bool = False, needs: str | None = None) -> QPushButton:
        """Schalter: Pin bleibt TRUE/FALSE bis zum nächsten Klick."""
        pg = self._page
        ref = pg.pin(pin, "bit", "out")
        if initial:
            ref.set(True)
        b = QPushButton(text)
        b.setCheckable(True)
        b.setMinimumHeight(40)
        b.toggled.connect(ref.set)
        pg.bind(lambda: b.isChecked() != bool(ref.value) and b.setChecked(bool(ref.value)))
        pg.guard(b, needs)
        self._add(b)
        return b

    # -- Freie Gestaltung
    def widget(self, w: QWidget, stretch: int = 0) -> QWidget:
        """Eigenes PyQt5-Widget einsetzen."""
        self._add(w, stretch)
        return w

    def stretch(self):
        self._lay.addStretch(1)

    def _add(self, w, stretch=0):
        self._lay.addWidget(w, stretch)


class _GridBuilder(Builder):
    def __init__(self, page, layout, columns):
        super().__init__(page, layout)
        self._cols, self._n = columns, 0

    def _add(self, w, stretch=0):
        self._lay.addWidget(w, self._n // self._cols, self._n % self._cols)
        self._n += 1


class Page(Builder):
    """Die Seite, wie sie ``build(page)`` erhält."""

    def __init__(self, mgr, key, title):
        self.mgr, self.key, self.title = mgr, key, title
        self.root = QWidget()
        lay = QVBoxLayout(self.root)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(8)
        super().__init__(self, lay)
        self._binds = []
        self._guards = []
        pal = mgr.ctrl.palette if mgr.ctrl is not None else None
        self.palette_ok = getattr(pal, "ok", "#2e9a47")
        self.palette_off = "#9aa1a8"

    # -- Pins und Steuerung
    def pin(self, name: str, typ: str = "bit", direction: str = "in") -> PinRef:
        """Pin ``<HAL_NAME>.<seite>.<name>`` anlegen (bzw. vorhandenen holen); Typ bit/float/s32/u32."""
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
            raise ValueError(_t('Pin-Name {0!r}: nur Buchstaben, Ziffern, - _ .').format(name))
        full = f"{self.key}.{name}"
        self.mgr.store.new(full, typ, direction)
        return PinRef(self.mgr.store, full, typ, direction)

    @property
    def state_now(self):
        """Letzter Steuerungsstatus (Positionen, Spindel, Maschine an …) oder None."""
        return self.mgr.state

    @property
    def ctrl(self):
        return self.mgr.ctrl

    def every(self, ms: int, fn):
        """``fn()`` zyklisch aufrufen (eigene Logik, z. B. Werte verrechnen)."""
        t = QTimer(self.root)
        t.timeout.connect(fn)
        t.start(max(20, int(ms)))
        return t

    def run_mdi(self, code: str, confirm: str | None = None):
        if confirm:
            from PyQt5.QtWidgets import QMessageBox

            if QMessageBox.question(self.root, self.title, confirm) != QMessageBox.Yes:
                return
        if self.mgr.ctrl is not None:
            self.mgr.ctrl.run_gcode_mdi(code)

    def bind(self, fn):
        self._binds.append(fn)

    def guard(self, w, needs):
        if needs:
            self._guards.append((w, needs))

    def refresh(self):
        for fn in self._binds:
            try:
                fn()
            except Exception:
                pass
        st = self.mgr.state
        for w, needs in self._guards:
            on = bool(st and st.machine_on)
            idle = on and getattr(st, "interp", "idle") == "idle"
            w.setEnabled(on if needs == "on" else idle if needs == "idle" else True)


# ----------------------------------------------------------------------------- Verwaltung
class PageManager:
    def __init__(self, ctrl, files: list[str], base_dir: str, hal_name: str = "cyclo", use_hal: bool = True):
        self.ctrl = ctrl
        self.hal_name = hal_name
        self.store = PinStore(hal_name, use_hal and bool(files))
        self.state = None
        self.pages: list[Page] = []
        self.errors: list[str] = []
        if getattr(self.store, "error", None):
            self.errors.append(self.store.error)
        self.host = None
        for f in files:
            path = f if os.path.isabs(f) else os.path.join(base_dir, f)
            self.pages.append(self._load(os.path.normpath(os.path.expanduser(path))))
        self.timer = QTimer()
        self.timer.timeout.connect(self.refresh)
        self.timer.start(100)

    @property
    def has_hal(self):
        return self.store.comp is not None

    def _load(self, path) -> Page:
        key = re.sub(r"[^A-Za-z0-9_-]", "-", os.path.splitext(os.path.basename(path))[0]).lower()
        try:
            spec = importlib.util.spec_from_file_location(f"cyclo_page_{key}", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            page = Page(self, getattr(mod, "PIN_PREFIX", key), getattr(mod, "TITLE", key.capitalize()))
            mod.build(page)
            page.stretch()
        except Exception:
            err = traceback.format_exc(limit=4)
            self.errors.append(_t('Seite {0}: {1}').format(path, err.strip().splitlines()[-1]))
            page = Page(self, key, key.capitalize() + " (Fehler)")
            page.label(_t('Seite konnte nicht geladen werden:\n{0}\n\n{1}').format(path, err), color="#d23b2f")
            page.stretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(page.root)
        scroll.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        page.scroll = scroll
        return page

    def ready(self) -> bool:
        """HAL-Komponente bereitmelden. Danach POSTGUI-HAL ausführen bzw. nach Neustart neu verbinden."""
        self.store.ready()
        relink = os.environ.pop(RELINK_ENV, None)
        if relink and self.has_hal:
            self._relink(json.loads(relink))
            return True
        return False

    def attach(self, tabs):
        """Seiten als Reiter in diesen Status-Arbeitsbereich hängen (gibt es nur einmal)."""
        if self.host is tabs:
            return
        for p in self.pages:
            if self.host is not None:
                i = self.host.indexOf(p.scroll)
                if i >= 0:
                    self.host.removeTab(i)
            tabs.addTab(p.scroll, p.title)
        self.host = tabs

    def on_state(self, st):
        self.state = st

    def refresh(self):
        for p in self.pages:
            if p.root.isVisible():
                p.refresh()

    # -- Neustart der Oberfläche: Verbindungen merken und wiederherstellen
    def links(self) -> dict:
        """{pin: signal} und Werte der Ausgänge, über halcmd ermittelt."""
        if not self.has_hal:
            return {}
        out = {"links": {}, "values": {}}
        try:
            txt = subprocess.run(["halcmd", "-s", "show", "pin", self.hal_name + "."], capture_output=True,
                                 text=True, timeout=5).stdout
        except Exception:
            return {}
        for ln in txt.splitlines():
            parts = ln.split()
            if len(parts) >= 7 and parts[-2] in ("<==", "==>", "<=>"):
                out["links"][parts[4]] = parts[-1]
        for name, (typ, d) in self.store.types.items():
            if d == "out":
                out["values"][name] = self.store.get(name)
        return out

    def _relink(self, data):
        hal = self.store.hal
        for pin, sig in data.get("links", {}).items():
            try:
                hal.connect(pin, sig)
            except Exception as e:
                self.errors.append(f"{pin} -> {sig}: {e}")
        for name, v in data.get("values", {}).items():
            if name in self.store.types:
                self.store.set(name, v)
