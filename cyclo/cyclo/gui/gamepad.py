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
    "enable": "b4", "fast": "a5+",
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


class PadState:
    """Zustand eines Controllers aus Joystick-Ereignissen (ohne Gerät testbar)."""

    def __init__(self):
        self.values: dict[str, float] = {}
        self.rest: dict[int, int] = {}
        self.raw: dict[int, int] = {}

    def clear(self):
        self.values.clear()
        self.raw.clear()

    def event(self, etype: int, number: int, value: int) -> list[str]:
        """Ein Ereignis übernehmen; gibt die geänderten Bedienelemente zurück."""
        init = bool(etype & JS_EVENT_INIT)
        etype &= ~JS_EVENT_INIT
        if etype == JS_EVENT_BUTTON:
            cid = f"b{number}"
            self.values[cid] = 1.0 if value else 0.0
            return [cid]
        if etype != JS_EVENT_AXIS:
            return []
        if init or number not in self.rest:
            self.rest[number] = value
        self.raw[number] = value
        plus, minus = f"a{number}+", f"a{number}-"
        if self.rest[number] < -16000:                   # Trigger: Ruhelage am unteren Anschlag
            self.values[plus] = max(0.0, min(1.0, (value + 32767) / 65534))
            self.values[minus] = 0.0
        else:
            f = max(-1.0, min(1.0, value / 32767))
            self.values[plus] = max(f, 0.0)
            self.values[minus] = max(-f, 0.0)
        return [plus, minus]

    def value(self, cid: str) -> float:
        return self.values.get(cid, 0.0) if cid else 0.0


class Gamepad(QObject):
    """Liest ``/dev/input/js*`` ereignisgesteuert, erkennt An-/Abstecken."""

    changed = pyqtSignal(str, float)        # Bedienelement, Wert 0…1
    connected = pyqtSignal(bool, str)       # an/ab, Name

    def __init__(self, device: str = "auto", parent=None, autostart: bool = True):
        super().__init__(parent)
        self.device = device or "auto"
        self.fd = None
        self.path = ""
        self.name = ""
        self.axes_count = 0
        self.buttons_count = 0
        self.state = PadState()
        self.notifier = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        if autostart:
            self.timer.start(1000)
            self._tick()

    def _tick(self):
        if self.fd is None:
            self.open()

    def candidates(self) -> list[str]:
        if self.device and self.device.lower() != "auto":
            return [self.device] if os.path.exists(self.device) else []
        return find_devices()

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
            self.fd, self.path = fd, path
            self.state.clear()
            self.state.rest.clear()
            self.notifier = QSocketNotifier(fd, QSocketNotifier.Read, self)
            self.notifier.activated.connect(self._readable)
            self.connected.emit(True, self.name)
            return True
        return False

    def close(self):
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
            changed = [k for k, v in self.state.values.items() if v]
            self.state.clear()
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
        """Rohdaten verarbeiten (auch für Tests ohne Gerät)."""
        n = len(data) - len(data) % _EVENT.size
        for off in range(0, n, _EVENT.size):
            _t_ms, value, etype, number = _EVENT.unpack_from(data, off)
            for cid in self.state.event(etype, number, value):
                self.changed.emit(cid, self.state.value(cid))


class GamepadJogger:
    """Setzt den Controllerzustand in Tippbewegungen um.

    ``ctrl`` braucht: ``backend`` (jog_cont/jog_incr/jog_stop/poll/abort), ``axes``, ``jog_speed``,
    ``rapid_mm_min``, ``mode``, ``probe_busy()``, ``notify()``; ``on_manual`` öffnet den Handbetrieb.
    """

    CHANGE = 0.08   # neue Geschwindigkeit erst ab 8 % Änderung senden

    def __init__(self, ctrl, state: PadState, mapping: dict | None = None, enable_required: bool = True,
                 deadzone: float = 0.15, on_manual=None):
        self.ctrl = ctrl
        self.state = state
        self.map = dict(DEFAULT_MAP)
        self.map.update(mapping or {})
        self.enable_required = enable_required
        self.deadzone = deadzone
        self.on_manual = on_manual
        self.active = True
        self.suspended = False
        self.step_index = STEPS.index(0.1)
        self.sent: dict[int, float] = {}        # Achse -> gesendete Geschwindigkeit (mit Vorzeichen)
        self.pressed: set[str] = set()

    # ---------------------------------------------------------------- Einstellungen
    def configure(self, mapping=None, enable_required=None, deadzone=None, active=None):
        if mapping is not None:
            self.map = dict(DEFAULT_MAP)
            self.map.update(mapping)
        if enable_required is not None:
            self.enable_required = bool(enable_required)
        if deadzone is not None:
            self.deadzone = max(0.0, min(0.9, float(deadzone)))
        if active is not None:
            self.active = bool(active)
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

    def allowed(self) -> bool:
        c = self.ctrl
        if not self.active or self.suspended or c.mode != "manual":
            return False
        if self.enable_required and not self._held("enable"):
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
        return deflection * deflection * (base + fast * (top - base))

    # ---------------------------------------------------------------- Ablauf
    def update(self):
        """Stufenlose Bewegungen nachführen (bei jedem Ereignis und zyklisch aufrufen)."""
        slots = self._axis_slots()
        if not self.sent and not any(self._analog(s + d) for s, _i, _l in slots for d in "+-"):
            return                                   # nichts ausgelenkt, nichts unterwegs
        ok = self.allowed()
        be = self.ctrl.backend
        for slot, idx, letter in slots:
            d = self._analog(slot + "+") - self._analog(slot + "-") if ok else 0.0
            want = (1 if d > 0 else -1) * self._speed(letter, abs(d)) if d else 0.0
            have = self.sent.get(idx, 0.0)
            if not want:
                if have:
                    be.jog_stop(idx)
                    self.sent.pop(idx, None)
                continue
            if (not have or (want > 0) != (have > 0)
                    or abs(want - have) > self.CHANGE * max(abs(have), 1e-9)):
                be.jog_cont(idx, 1 if want > 0 else -1, abs(want))
                self.sent[idx] = want

    def stop_all(self):
        be = self.ctrl.backend
        for idx in list(self.sent):
            be.jog_stop(idx)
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
            self.stop_all()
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
        elif fn.startswith("s") and fn[1:2] in "XYZ" and self.allowed():
            slot, sign = fn[1], 1 if fn.endswith("+") else -1
            for s, idx, letter in self._axis_slots():
                if s == slot:
                    if idx in self.sent:     # läuft gerade stufenlos: erst anhalten
                        continue
                    speed = c.jog_speed if letter in "XYZUVW" else c.jog_speed * 0.3
                    c.backend.jog_incr(idx, sign, speed, self.step)
