"""Gamepad (Xbox-Controller u. ä.) zum Verfahren im Handbetrieb.

Gelesen wird die Linux-Joystick-Schnittstelle ``/dev/input/js*`` (Kernelmodul ``joydev``) – ohne
Zusatzpakete und ohne besondere Rechte. Xbox-Controller (``xpad`` per USB/Funkempfänger, ``xpadneo``
per Bluetooth) melden Tasten und Achsen in derselben Reihenfolge; dafür gibt es Namen. Andere
Controller gehen auch, die Belegung lernt man dann unter Einstellungen → Gamepad.

Bedienelemente heißen ``b<n>`` (Taste n), ``a<n>+`` / ``a<n>-`` (Achse n in eine Richtung, 0…1).
Achsen, die beim Öffnen am unteren Anschlag stehen (Trigger LT/RT), zählen von dort 0…1.

Die Belegung ordnet jeder Funktion ein Bedienelement zu (``FUNCTIONS``/``DEFAULT_MAP``).
``GamepadJogger`` setzt die Werte in Tippbewegungen um – stufenlos über die Sticks,
in Schritten über Steuerkreuz und Tasten, immer nur mit gehaltener Zustimmtaste.
"""

from __future__ import annotations

import glob
import os
import struct
import time

from PyQt5.QtCore import QObject, QSocketNotifier, QTimer, pyqtSignal

from ..i18n import N_, _t

JS_EVENT_BUTTON = 0x01
JS_EVENT_AXIS = 0x02
JS_EVENT_INIT = 0x80
_EVENT = struct.Struct("IhBB")


def _ioc_read(nr: int, size: int) -> int:
    return (2 << 30) | (size << 16) | (ord("j") << 8) | nr


JSIOCGAXES = _ioc_read(0x11, 1)
JSIOCGBUTTONS = _ioc_read(0x12, 1)


def JSIOCGNAME(n: int) -> int:
    return _ioc_read(0x13, n)


# Namen nach Xbox-Belegung (xpad / xpadneo)
BUTTON_NAMES = {0: "A", 1: "B", 2: "X", 3: "Y", 4: "LB", 5: "RB", 6: "View", 7: "Menu", 8: "Xbox",
                9: "LS", 10: "RS"}
AXIS_NAMES = {
    "a0-": N_("Linker Stick ←"), "a0+": N_("Linker Stick →"), "a1-": N_("Linker Stick ↑"),
    "a1+": N_("Linker Stick ↓"), "a2+": "LT", "a3-": N_("Rechter Stick ←"), "a3+": N_("Rechter Stick →"),
    "a4-": N_("Rechter Stick ↑"), "a4+": N_("Rechter Stick ↓"), "a5+": "RT",
    "a6-": N_("Steuerkreuz ←"), "a6+": N_("Steuerkreuz →"), "a7-": N_("Steuerkreuz ↑"),
    "a7+": N_("Steuerkreuz ↓"),
}

# Funktion, Text, Art (analog: stufenlos, step: Schritt, key: Taste)
FUNCTIONS = [
    ("enable", N_("Zustimmtaste (gedrückt halten)"), "key"),
    ("enable4", N_("Zustimmtaste Schwenkachse (4. Achse)"), "key"),
    ("fast", N_("Schneller bis Eilgang (stufenlos)"), "analog"),
    ("X+", N_("X+ stufenlos"), "analog"), ("X-", N_("X− stufenlos"), "analog"),
    ("Y+", N_("Y+ stufenlos"), "analog"), ("Y-", N_("Y− stufenlos"), "analog"),
    ("Z+", N_("Z+ stufenlos"), "analog"), ("Z-", N_("Z− stufenlos"), "analog"),
    ("4+", N_("4. Achse + stufenlos"), "analog"), ("4-", N_("4. Achse − stufenlos"), "analog"),
    ("sX+", N_("X+ ein Schritt"), "step"), ("sX-", N_("X− ein Schritt"), "step"),
    ("sY+", N_("Y+ ein Schritt"), "step"), ("sY-", N_("Y− ein Schritt"), "step"),
    ("sZ+", N_("Z+ ein Schritt"), "step"), ("sZ-", N_("Z− ein Schritt"), "step"),
    ("step_down", N_("Schrittweite kleiner"), "key"), ("step_up", N_("Schrittweite größer"), "key"),
    ("stop", N_("Stopp (alle Bewegungen)"), "key"), ("manual", N_("Handbetrieb öffnen"), "key"),
]

DEFAULT_MAP = {
    "enable": "b4", "enable4": "b5", "fast": "a5+",
    "X+": "a0+", "X-": "a0-", "Y+": "a1-", "Y-": "a1+",
    "Z+": "a4-", "Z-": "a4+", "4+": "a3+", "4-": "a3-",
    "sX+": "a6+", "sX-": "a6-", "sY+": "a7-", "sY-": "a7+", "sZ+": "b3", "sZ-": "b0",
    "step_down": "b2", "step_up": "b1", "stop": "b6", "manual": "b7",
}

STEPS = [0.001, 0.01, 0.1, 1.0, 10.0]
PRESS = 0.6       # ab hier gilt ein Bedienelement als gedrückt
RELEASE = 0.4     # darunter wieder los


def control_label(cid: str) -> str:
    """Anzeigename eines Bedienelements (``b4`` -> ``LB``)."""
    if not cid:
        return "–"
    if cid.startswith("b") and cid[1:].isdigit():
        n = int(cid[1:])
        return BUTTON_NAMES.get(n, _t("Taste {0}").format(n))
    if cid in AXIS_NAMES:
        return _t(AXIS_NAMES[cid])
    return _t("Achse {0}").format(cid[1:])


def function_label(key: str, axes: str = "") -> str:
    for k, text, _kind in FUNCTIONS:
        if k == key:
            text = _t(text)
            if k in ("4+", "4-") and len(axes) > 3:
                text = axes[3] + ("+ " if k == "4+" else "− ") + _t("stufenlos")
            return text
    return key


def find_devices() -> list[str]:
    return sorted(glob.glob("/dev/input/js*"))


# ---------------------------------------------------------------------------- evdev (Zustand abfragen)
EV_KEY, EV_ABS = 0x01, 0x03
BTN_MISC, BTN_JOYSTICK, KEY_MAX, ABS_MAX = 0x100, 0x120, 0x2FF, 0x3F
_ABSINFO = struct.Struct("6i")


def _ioc_e(nr: int, size: int) -> int:
    return (2 << 30) | (size << 16) | (ord("E") << 8) | nr


def EVIOCGNAME(n):
    return _ioc_e(0x06, n)


def EVIOCGKEY(n):
    return _ioc_e(0x18, n)


def EVIOCGBIT(ev, n):
    return _ioc_e(0x20 + ev, n)


def EVIOCGABS(code):
    return _ioc_e(0x40 + code, _ABSINFO.size)


def _bits(buf: bytes) -> list[int]:
    return [i for i in range(len(buf) * 8) if buf[i // 8] >> (i % 8) & 1]


def event_node(js_path: str) -> str | None:
    """Zu /dev/input/jsN das passende /dev/input/eventM (über /sys)."""
    name = os.path.basename(js_path)
    for p in sorted(glob.glob(f"/sys/class/input/{name}/device/event*")):
        dev = "/dev/input/" + os.path.basename(p)
        if os.path.exists(dev):
            return dev
    return None


class EvdevReader:
    """Liest den *aktuellen* Zustand per ioctl (Tasten-Bitmap, Achswerte) – keine Ereignisse, die
    verloren gehen können. Reihenfolge der Tasten/Achsen wie beim js-Treiber (joydev), damit die
    Belegung (b4, a0+ …) gleich bleibt."""

    def __init__(self, fd: int, ioctl=None):
        import fcntl

        self.fd = fd
        self.ioctl = ioctl or fcntl.ioctl
        kb = bytearray(KEY_MAX // 8 + 1)
        self.ioctl(fd, EVIOCGBIT(EV_KEY, len(kb)), kb)
        keys = [k for k in _bits(kb) if k >= BTN_MISC]
        self.buttons = [k for k in keys if k >= BTN_JOYSTICK] + [k for k in keys if k < BTN_JOYSTICK]
        ab = bytearray(ABS_MAX // 8 + 1)
        self.ioctl(fd, EVIOCGBIT(EV_ABS, len(ab)), ab)
        self.axes = _bits(ab)
        self.ranges = {}
        for i, code in enumerate(self.axes):
            _v, lo, hi, *_ = self.absinfo(code)
            self.ranges[i] = (lo, hi)

    def absinfo(self, code):
        buf = bytearray(_ABSINFO.size)
        self.ioctl(self.fd, EVIOCGABS(code), buf)
        return _ABSINFO.unpack(bytes(buf))

    def read(self):
        """-> ({Tastennr: 0/1}, {Achsnr: Rohwert})"""
        kb = bytearray(KEY_MAX // 8 + 1)
        self.ioctl(self.fd, EVIOCGKEY(len(kb)), kb)
        pressed = set(_bits(kb))
        buttons = {i: 1 if code in pressed else 0 for i, code in enumerate(self.buttons)}
        axes = {i: self.absinfo(code)[0] for i, code in enumerate(self.axes)}
        return buttons, axes


class PadState:
    """Zustand eines Controllers (ohne Gerät testbar).

    Achsen werden mit Bereich (lo…hi) und Mitte normiert. Die Mitte ist die Bereichsmitte oder der
    kalibrierte Nullpunkt (``center``). Trigger (Ruhelage am unteren Anschlag) zählen 0…1.
    """

    def __init__(self):
        self.values: dict[str, float] = {}
        self.rest: dict[int, int] = {}
        self.raw: dict[int, int] = {}
        self.ranges: dict[int, tuple] = {}
        self.center: dict[int, float] = {}       # Kalibrierung: Rohwert der Ruhelage je Achse

    def clear(self):
        self.values.clear()
        self.raw.clear()
        self.rest.clear()

    def is_trigger(self, n: int) -> bool:
        lo, hi = self.ranges.get(n, (-32767, 32767))
        rest = self.rest.get(n, (lo + hi) / 2)
        if hi - lo <= 2:                           # Steuerkreuz (-1…1)
            return False
        return (lo >= 0 and hi > 1 and rest <= lo + 0.1 * (hi - lo)) or rest <= lo + 0.25 * (hi - lo) - 1

    def set_button(self, n: int, value) -> list[str]:
        cid = f"b{n}"
        v = 1.0 if value else 0.0
        if self.values.get(cid) == v:
            return []
        self.values[cid] = v
        return [cid]

    def set_axis(self, n: int, value: int, lo: int = -32767, hi: int = 32767, init: bool = False) -> list[str]:
        self.ranges[n] = (lo, hi)
        if init or n not in self.rest:
            self.rest[n] = value
        self.raw[n] = value
        plus, minus = f"a{n}+", f"a{n}-"
        if self.is_trigger(n):
            p, m = max(0.0, min(1.0, (value - lo) / float(hi - lo))), 0.0
        else:
            c = self.center.get(n, (lo + hi) / 2.0)
            c = min(max(c, lo + 1), hi - 1)
            f = (value - c) / (hi - c) if value >= c else (value - c) / (c - lo)
            f = max(-1.0, min(1.0, f))
            p, m = max(f, 0.0), max(-f, 0.0)
        out = []
        for cid, v in ((plus, p), (minus, m)):
            if abs(self.values.get(cid, -1) - v) > 1e-4:
                self.values[cid] = v
                out.append(cid)
        return out

    def event(self, etype: int, number: int, value: int) -> list[str]:
        """js-Ereignis übernehmen; gibt die geänderten Bedienelemente zurück."""
        init = bool(etype & JS_EVENT_INIT)
        etype &= ~JS_EVENT_INIT
        if etype == JS_EVENT_BUTTON:
            return self.set_button(number, value)
        if etype == JS_EVENT_AXIS:
            return self.set_axis(number, value, init=init)
        return []

    def calibrate(self) -> dict[int, float]:
        """Aktuelle Stellung aller Stick-Achsen als Nullpunkt übernehmen."""
        for n, v in self.raw.items():
            lo, hi = self.ranges.get(n, (-32767, 32767))
            if not self.is_trigger(n) and hi - lo > 2:
                self.center[n] = float(v)
        for n, v in list(self.raw.items()):        # Werte neu berechnen
            self.set_axis(n, v, *self.ranges.get(n, (-32767, 32767)))
        return dict(self.center)

    def deflection(self, n: int) -> float:
        return self.value(f"a{n}+") - self.value(f"a{n}-")

    def value(self, cid: str) -> float:
        return self.values.get(cid, 0.0) if cid else 0.0


class Gamepad(QObject):
    """Controller lesen und An-/Abstecken erkennen.

    Bevorzugt evdev (``/dev/input/eventN``): der Zustand wird alle 50 ms *abgefragt* – ein verlorenes
    Ereignis kann so nie eine Bewegung „hängen“ lassen. Ohne Leserecht auf eventN: js-Ereignisse.
    """

    changed = pyqtSignal(str, float)        # Bedienelement, Wert 0…1
    connected = pyqtSignal(bool, str)       # an/ab, Name
    polled = pyqtSignal()                   # nach jeder Abfrage (evdev) – Takt für die Überwachung

    POLL_MS = 50

    def __init__(self, device: str = "auto", parent=None, autostart: bool = True):
        super().__init__(parent)
        self.device = device or "auto"
        self.fd = None
        self.path = ""
        self.name = ""
        self.mode = ""                       # "evdev" | "js"
        self.axes_count = 0
        self.buttons_count = 0
        self.state = PadState()
        self.reader = None
        self.notifier = None
        self.last_ok = 0.0
        self.calibrations: dict = {}         # Gerätename -> {Achse: Mitte}
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self.poll)
        if autostart:
            self.timer.start(1000)
            self._tick()

    def _tick(self):
        if self.fd is None:
            self.open()

    def fresh(self, max_age: float = 0.3) -> bool:
        """Zustand aktuell? (js: ereignisgesteuert, gilt als aktuell, solange verbunden)"""
        if self.fd is None:
            return False
        return self.mode == "js" or time.monotonic() - self.last_ok <= max_age

    def candidates(self) -> list[str]:
        if self.device and self.device.lower() != "auto":
            return [self.device] if os.path.exists(self.device) else []
        return find_devices()

    def set_calibrations(self, cal: dict):
        self.calibrations = dict(cal or {})
        self._apply_calibration()

    def _apply_calibration(self):
        c = self.calibrations.get(self.name) or {}
        self.state.center = {int(k): float(v) for k, v in c.items()}
        for n, v in list(self.state.raw.items()):
            for cid in self.state.set_axis(n, v, *self.state.ranges.get(n, (-32767, 32767))):
                self.changed.emit(cid, self.state.value(cid))

    def calibrate(self) -> dict:
        """Nullpunkt der Sticks = aktuelle Stellung; gibt alle Kalibrierungen (für die Einstellungen) zurück."""
        centers = self.state.calibrate()
        self.calibrations[self.name] = {str(k): v for k, v in centers.items()}
        for cid in list(self.state.values):
            self.changed.emit(cid, self.state.value(cid))
        return dict(self.calibrations)

    def open(self) -> bool:
        import fcntl

        for path in self.candidates():
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except OSError:
                continue
            name = bytearray(128)
            try:
                fcntl.ioctl(fd, JSIOCGNAME(len(name)), name)
                self.name = bytes(name).split(b"\0", 1)[0].decode("utf-8", "replace") or path
                buf = bytearray(1)
                fcntl.ioctl(fd, JSIOCGAXES, buf)
                self.axes_count = buf[0]
                fcntl.ioctl(fd, JSIOCGBUTTONS, buf)
                self.buttons_count = buf[0]
            except OSError:
                self.name = os.path.basename(path)
            self.state = self.state if self.state is not None else PadState()
            self.state.clear()
            ev = event_node(path)
            reader = None
            if ev:
                try:
                    efd = os.open(ev, os.O_RDONLY | os.O_NONBLOCK)
                    reader = EvdevReader(efd)
                except OSError:
                    reader = None
            if reader is not None:
                os.close(fd)
                self.fd, self.path, self.reader, self.mode = reader.fd, ev, reader, "evdev"
                self.axes_count, self.buttons_count = len(reader.axes), len(reader.buttons)
                self._apply_calibration()
                self.poll(init=True)
                self.poll_timer.start(self.POLL_MS)
            else:
                self.fd, self.path, self.mode = fd, path, "js"
                self._apply_calibration()
                self.notifier = QSocketNotifier(fd, QSocketNotifier.Read, self)
                self.notifier.activated.connect(self._readable)
            self.connected.emit(True, self.name)
            return True
        return False

    def poll(self, init: bool = False):
        if self.reader is None:
            return
        try:
            buttons, axes = self.reader.read()
        except OSError:
            self.close()
            return
        self.last_ok = time.monotonic()
        changed = []
        for n, v in buttons.items():
            changed += self.state.set_button(n, v)
        for n, v in axes.items():
            changed += self.state.set_axis(n, v, *self.reader.ranges[n], init=init)
        for cid in changed:
            self.changed.emit(cid, self.state.value(cid))
        self.polled.emit()

    def close(self):
        self.poll_timer.stop()
        if self.notifier is not None:
            self.notifier.setEnabled(False)
            self.notifier.deleteLater()
            self.notifier = None
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None
            self.reader = None
            changed = [k for k, v in self.state.values.items() if v]
            self.state.values.clear()
            self.state.raw.clear()
            for cid in changed:
                self.changed.emit(cid, 0.0)
            self.connected.emit(False, self.name)

    def reconfigure(self, device: str):
        device = device or "auto"
        if device != self.device:
            self.device = device
            self.close()
            self.open()

    def _readable(self, *_):
        try:
            data = os.read(self.fd, _EVENT.size * 64)
        except BlockingIOError:
            return
        except OSError:
            self.close()
            return
        if not data:
            self.close()
            return
        self.feed(data)

    def feed(self, data: bytes):
        """js-Rohdaten verarbeiten (auch für Tests ohne Gerät)."""
        n = len(data) - len(data) % _EVENT.size
        for off in range(0, n, _EVENT.size):
            _t_ms, value, etype, number = _EVENT.unpack_from(data, off)
            for cid in self.state.event(etype, number, value):
                self.changed.emit(cid, self.state.value(cid))
        self.last_ok = time.monotonic()


class GamepadJogger:
    """Setzt den Controllerzustand in Tippbewegungen um.

    ``ctrl`` braucht: ``backend`` (jog_cont/jog_incr/jog_stop/jog_stop_all/poll/abort), ``axes``,
    ``jog_speed``, ``rapid_mm_min``, ``mode``, ``probe_busy()``, ``notify()``.

    Sicherheit:
    * Bewegung nur mit gehaltener Zustimmtaste (abschaltbar), nur Manuell, Maschine an, Steuerung frei.
    * Loslassen / Stillstand: jede zuvor gefahrene Achse bekommt Stopp – und kurz danach noch einmal.
    * Totmann-Überwachung: kommt der Takt (Abfrage des Controllers) länger als ``WATCHDOG`` s nicht,
      oder ist der Controllerzustand veraltet, wird sofort alles angehalten und gesperrt.
    * Nach einer Störung (Abziehen, Überwachung) geht es erst weiter, wenn Zustimmtaste und Sticks
      einmal losgelassen wurden.
    """

    CHANGE = 0.12     # neue Geschwindigkeit erst ab 12 % Änderung senden …
    MIN_UPDATE = 0.15  # … und frühestens alle 0,15 s (Start, Richtungswechsel, Stopp sofort)
    WATCHDOG = 0.4    # Sekunden ohne Takt -> Stopp
    RESTOP = 3        # so viele Takte nach dem Anhalten Stopp wiederholen

    def __init__(self, ctrl, state: PadState, mapping: dict | None = None, enable_required: bool = True,
                 deadzone: float = 0.2, on_manual=None, pad=None, rotary_enable: bool = True):
        self.ctrl = ctrl
        self.state = state
        self.pad = pad
        self.map = dict(DEFAULT_MAP)
        self.map.update(mapping or {})
        self.enable_required = enable_required
        self.rotary_enable = rotary_enable
        self.deadzone = deadzone
        self.on_manual = on_manual
        self.active = True
        self.suspended = False
        self.step_index = STEPS.index(0.1)
        self.sent: dict[int, float] = {}        # Achse -> gesendete Geschwindigkeit (mit Vorzeichen)
        self.pressed: set[str] = set()
        self.latched = False                    # nach Störung gesperrt bis alles losgelassen
        self.restop: dict[int, int] = {}        # Achse -> verbleibende Wiederholungen des Stopps
        self.last_tick = time.monotonic()
        self.last_cmd: dict[int, float] = {}    # Achse -> Zeit des letzten Tippbefehls

    # ---------------------------------------------------------------- Einstellungen
    def configure(self, mapping=None, enable_required=None, deadzone=None, active=None, rotary_enable=None):
        if rotary_enable is not None:
            self.rotary_enable = bool(rotary_enable)
        if mapping is not None:
            self.map = dict(DEFAULT_MAP)
            self.map.update(mapping)
        if enable_required is not None:
            self.enable_required = bool(enable_required)
        if deadzone is not None:
            self.deadzone = max(0.0, min(0.9, float(deadzone)))
        if active is not None:
            self.active = bool(active)
            if not self.active:
                self.stop_all()
        self.update()

    @property
    def step(self) -> float:
        return STEPS[self.step_index]

    # ---------------------------------------------------------------- Werte
    def _v(self, fn: str) -> float:
        return self.state.value(self.map.get(fn, ""))

    def _analog(self, fn: str) -> float:
        v = self._v(fn)
        dz = self.deadzone
        if v <= dz:
            return 0.0
        return min(1.0, (v - dz) / (1.0 - dz))

    def _held(self, fn: str) -> bool:
        return self._v(fn) >= PRESS

    def _anything_held(self, slots) -> bool:
        if self.enable_required or self.rotary_enable:
            if self._v("enable") >= RELEASE or (self.rotary_enable and self._v("enable4") >= RELEASE):
                return True
            if self.enable_required:
                return False
        return any(self._analog(s + d) for s, _i, _l in slots for d in "+-")

    def slot_enabled(self, slot: str) -> bool:
        """Darf diese Achse gerade fahren (Zustimmtasten)?

        Mit eigener Zustimmtaste für die Schwenkachse (``rotary_enable``) fährt die 4. Achse nur mit
        gehaltener Taste „enable4“ (Standard RB), X/Y/Z nur mit „enable“ (LB) – so dreht B nicht mit,
        wenn man Z am selben Stick nicht ganz gerade zieht. Beide gehalten: alle Achsen.
        """
        if slot == "4" and self.rotary_enable:
            return self._held("enable4")
        return not self.enable_required or self._held("enable")

    def allowed(self, slot: str | None = None) -> bool:
        c = self.ctrl
        if not self.active or self.suspended or self.latched or c.mode != "manual":
            return False
        if self.pad is not None and not self.pad.fresh():
            return False
        if slot is not None and not self.slot_enabled(slot):
            return False
        if slot is None and not any(self.slot_enabled(s) for s, _i, _l in self._axis_slots()):
            return False
        st = c.backend.poll()
        if not st.machine_on or st.interp != "idle":
            return False
        return not c.probe_busy()

    def _axis_slots(self):
        """(Funktionsbuchstabe, Achsindex in XYZABCUVW, Achsbuchstabe)"""
        axes = self.ctrl.axes
        out = []
        for i, slot in enumerate("XYZ4"):
            if i < len(axes):
                letter = axes[i]
                out.append((slot, "XYZABCUVW".index(letter), letter))
        return out

    def _speed(self, letter: str, deflection: float) -> float:
        c = self.ctrl
        base = c.jog_speed
        top = max(base, c.rapid_mm_min)
        if letter not in "XYZUVW":
            base, top = base * 0.3, base
        fast = self._analog("fast")
        # Endanschlag von Stick/Trigger sicher als „voll“ werten – sonst schwankt die Geschwindigkeit im
        # Eilgang mit dem Rauschen des Sticks (ständig neue Tippbefehle = Ruckeln)
        if deflection >= 0.93:
            deflection = 1.0
        fast = 1.0 if fast >= 0.9 else 0.0 if fast <= 0.08 else fast
        v = deflection * deflection * (base + fast * (top - base))
        q = max(1.0, top * 0.02)                 # in Stufen von 2 % der Höchstgeschwindigkeit
        return max(q, round(v / q) * q)

    # ---------------------------------------------------------------- Ablauf
    def tick(self):
        """Zyklisch (Takt der Controllerabfrage bzw. Timer): Überwachung und Nachführen."""
        now = time.monotonic()
        late = now - self.last_tick > self.WATCHDOG
        self.last_tick = now
        if self.sent and (late or (self.pad is not None and not self.pad.fresh())):
            self.fault(_t("Gamepad: Überwachung hat angehalten (keine aktuellen Controllerdaten)"))
        be = self.ctrl.backend
        for idx in list(self.restop):            # Stopp in den nächsten Takten wiederholen
            if idx not in self.sent:
                be.jog_stop(idx)
                self.restop[idx] -= 1
                if self.restop[idx] <= 0:
                    del self.restop[idx]
            else:
                del self.restop[idx]
        self.update()

    def fault(self, text: str | None = None):
        """Störung: alles anhalten, sperren bis alles losgelassen."""
        had = bool(self.sent)
        self.stop_all()
        try:
            self.ctrl.backend.jog_stop_all()
        except AttributeError:
            pass
        self.latched = True
        if text and had:
            self.ctrl.notify("error", text)

    def update(self):
        """Stufenlose Bewegungen nachführen (bei jedem Ereignis und zyklisch aufrufen)."""
        slots = self._axis_slots()
        be = self.ctrl.backend
        if self.latched and not self._anything_held(slots):
            self.latched = False
        if not self.sent and not any(self._analog(s + d) for s, _i, _l in slots for d in "+-"):
            return                                   # nichts ausgelenkt, nichts unterwegs
        ok = self.allowed()
        for slot, idx, letter in slots:
            d = (self._analog(slot + "+") - self._analog(slot + "-")) if ok and self.slot_enabled(slot) else 0.0
            want = (1 if d > 0 else -1) * self._speed(letter, abs(d)) if d else 0.0
            have = self.sent.get(idx, 0.0)
            if not want:
                if have:
                    be.jog_stop(idx)
                    self.sent.pop(idx, None)
                    self.restop[idx] = self.RESTOP
                continue
            now = time.monotonic()
            change = (not have or (want > 0) != (have > 0)
                      or (abs(want - have) > self.CHANGE * max(abs(have), 1e-9)
                          and now - self.last_cmd.get(idx, 0.0) >= self.MIN_UPDATE))
            if change:
                be.jog_cont(idx, 1 if want > 0 else -1, abs(want))
                self.sent[idx] = want
                self.last_cmd[idx] = now
                self.restop.pop(idx, None)

    def stop_all(self):
        be = self.ctrl.backend
        for idx in list(self.sent):
            be.jog_stop(idx)
            self.restop[idx] = self.RESTOP
        self.sent.clear()

    def changed(self, cid: str):
        """Ein Bedienelement hat sich geändert: Tastenfunktionen auslösen, Bewegungen nachführen."""
        for fn, ctl in self.map.items():
            if ctl != cid:
                continue
            v = self.state.value(cid)
            was = fn in self.pressed
            if not was and v >= PRESS:
                self.pressed.add(fn)
                self._press(fn)
            elif was and v < RELEASE:
                self.pressed.discard(fn)
        self.update()

    def _press(self, fn: str):
        c = self.ctrl
        if self.suspended:
            return
        if fn == "stop":
            self.fault()
            if c.mode == "manual" and c.backend.poll().interp != "idle":
                c.backend.abort()
        elif fn == "manual":
            if self.on_manual and self.active:
                self.on_manual()
        elif fn in ("step_down", "step_up"):
            if not self.active:
                return
            self.step_index = max(0, min(len(STEPS) - 1, self.step_index + (1 if fn == "step_up" else -1)))
            c.notify("info", _t("Gamepad: Schrittweite {0:g}").format(self.step))
        elif fn.startswith("s") and fn[1:2] in "XYZ" and self.allowed(fn[1]):
            slot, sign = fn[1], 1 if fn.endswith("+") else -1
            for s, idx, letter in self._axis_slots():
                if s == slot:
                    if idx in self.sent:     # läuft gerade stufenlos: erst anhalten
                        continue
                    speed = c.jog_speed if letter in "XYZUVW" else c.jog_speed * 0.3
                    c.backend.jog_incr(idx, sign, speed, self.step)
