"""Gamepad: Joystick-Ereignisse, Umsetzung in Tippbewegungen, Belegung lernen."""

import os
import struct
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

from cyclo.gui import gamepad as gp  # noqa: E402

_APP = QApplication.instance() or QApplication([])


def ev(etype, number, value):
    return struct.pack("IhBB", 0, value, etype, number)


class FakeBackend:
    def __init__(self):
        self.calls = []
        self.st = SimpleNamespace(machine_on=True, interp="idle")

    def poll(self):
        return self.st

    def jog_cont(self, axis, direction, speed):
        self.calls.append(("cont", axis, direction, round(speed, 3)))

    def jog_incr(self, axis, direction, speed, step):
        self.calls.append(("incr", axis, direction, step))

    def jog_stop(self, axis):
        self.calls.append(("stop", axis))

    def abort(self):
        self.calls.append(("abort",))

    def jog_stop_all(self):
        self.calls.append(("stop_all",))


def make(axes="XYZB", **kw):
    be = FakeBackend()
    notes = []
    ctrl = SimpleNamespace(backend=be, axes=axes, jog_speed=1000.0, rapid_mm_min=10000.0, mode="manual",
                           probe_busy=lambda: False, notify=lambda k, t: notes.append(t))
    pad = gp.Gamepad("/nonexistent", autostart=False)
    jog = gp.GamepadJogger(ctrl, pad.state, deadzone=0.1, **kw)
    pad.changed.connect(lambda cid, _v: jog.changed(cid))
    # Ruhezustand wie beim Öffnen: Trigger unten, Sticks mittig
    pad.feed(b"".join(ev(gp.JS_EVENT_AXIS | gp.JS_EVENT_INIT, n, -32767 if n in (2, 5) else 0) for n in range(8)))
    return pad, jog, be, ctrl, notes


def test_padstate_trigger_and_stick():
    pad, _jog, _be, _c, _n = make()
    s = pad.state
    assert s.value("a5+") == 0 and s.value("a2+") == 0
    pad.feed(ev(gp.JS_EVENT_AXIS, 5, 32767))
    assert s.value("a5+") == pytest.approx(1)
    pad.feed(ev(gp.JS_EVENT_AXIS, 1, -32767))
    assert s.value("a1-") == pytest.approx(1) and s.value("a1+") == 0
    assert gp.control_label("b4") == "LB" and gp.control_label("a5+") == "RT"


def test_stick_needs_enable_button():
    pad, _jog, be, _c, _n = make()
    pad.feed(ev(gp.JS_EVENT_AXIS, 0, 32767))           # X+ voll, ohne LB
    assert not be.calls
    pad.feed(ev(gp.JS_EVENT_BUTTON, 4, 1))             # LB halten
    assert be.calls[-1] == ("cont", 0, 1, 1000.0)
    pad.feed(ev(gp.JS_EVENT_AXIS, 5, 32767))           # RT voll: Eilgang – frühestens nach MIN_UPDATE
    assert be.calls[-1] == ("cont", 0, 1, 1000.0)
    _jog.last_cmd.clear()
    _jog.update()
    assert be.calls[-1] == ("cont", 0, 1, 10000.0)
    n = len(be.calls)
    pad.feed(ev(gp.JS_EVENT_AXIS, 5, 31000))           # Trigger rauscht am Anschlag: kein neuer Befehl
    pad.feed(ev(gp.JS_EVENT_AXIS, 0, 31500))
    _jog.last_cmd.clear()
    _jog.update()
    assert len(be.calls) == n
    pad.feed(ev(gp.JS_EVENT_BUTTON, 4, 0))             # LB los: sofort Stopp
    assert be.calls[-1] == ("stop", 0)


def test_stick_directions_and_rotary():
    pad, _jog, be, _c, _n = make()
    pad.feed(ev(gp.JS_EVENT_BUTTON, 4, 1))
    pad.feed(ev(gp.JS_EVENT_AXIS, 1, -32767))          # linker Stick hoch = Y+
    assert be.calls[-1] == ("cont", 1, 1, 1000.0)
    pad.feed(ev(gp.JS_EVENT_AXIS, 4, 32767))           # rechter Stick runter = Z−
    assert be.calls[-1] == ("cont", 2, -1, 1000.0)
    n = len(be.calls)
    pad.feed(ev(gp.JS_EVENT_AXIS, 3, -32767))          # rechter Stick links: B nur mit RB
    assert not [c for c in be.calls[n:] if c[1] == 4]
    pad.feed(ev(gp.JS_EVENT_BUTTON, 5, 1))             # RB dazu: B− (Drehachse langsamer)
    assert ("cont", 4, -1, 300.0) in be.calls
    pad.feed(ev(gp.JS_EVENT_AXIS, 1, 1000))            # in der Totzone
    assert ("stop", 1) in be.calls


def test_rotary_own_enable_button():
    """Nur RB: B fährt, Z am selben Stick nicht (schräg gezogen). Nur LB: Z fährt, B nicht."""
    pad, jog, be, _c, _n = make()
    pad.feed(ev(gp.JS_EVENT_BUTTON, 5, 1))             # nur RB
    pad.feed(ev(gp.JS_EVENT_AXIS, 3, 32767))           # B+
    pad.feed(ev(gp.JS_EVENT_AXIS, 4, 12000))           # schräg: etwas Z−
    assert set(jog.sent) == {4}
    pad.feed(ev(gp.JS_EVENT_BUTTON, 5, 0))             # RB los
    assert ("stop", 4) in be.calls and not jog.sent
    jog.latched = False
    pad.feed(ev(gp.JS_EVENT_BUTTON, 4, 1))             # nur LB
    pad.feed(ev(gp.JS_EVENT_AXIS, 4, 32767))           # Z−, B noch ausgelenkt
    assert set(jog.sent) == {2}
    jog.configure(rotary_enable=False)                 # Option aus: LB gibt alles frei
    assert set(jog.sent) == {2, 4}


def test_half_deflection_is_slower():
    pad, _jog, be, _c, _n = make(enable_required=False)
    pad.feed(ev(gp.JS_EVENT_AXIS, 0, 16384))
    _k, _a, _d, speed = be.calls[-1]
    assert 100 < speed < 400


def test_steps_and_stepsize():
    pad, jog, be, _c, notes = make()
    pad.feed(ev(gp.JS_EVENT_AXIS, 6, 32767))           # Steuerkreuz rechts ohne LB: nichts
    pad.feed(ev(gp.JS_EVENT_AXIS, 6, 0))
    assert not be.calls
    pad.feed(ev(gp.JS_EVENT_BUTTON, 4, 1))
    pad.feed(ev(gp.JS_EVENT_AXIS, 6, 32767))
    assert be.calls[-1] == ("incr", 0, 1, 0.1)
    pad.feed(ev(gp.JS_EVENT_AXIS, 6, 0))
    pad.feed(ev(gp.JS_EVENT_BUTTON, 1, 1))             # B: Schritt größer
    pad.feed(ev(gp.JS_EVENT_BUTTON, 1, 0))
    assert jog.step == 1.0 and "1" in notes[-1]
    pad.feed(ev(gp.JS_EVENT_BUTTON, 0, 1))             # A: Z− ein Schritt
    assert be.calls[-1] == ("incr", 2, -1, 1.0)


def test_not_outside_manual_or_when_busy():
    pad, _jog, be, ctrl, _n = make(enable_required=False)
    ctrl.mode = "run"
    pad.feed(ev(gp.JS_EVENT_AXIS, 0, 32767))
    assert not be.calls
    ctrl.mode = "manual"
    be.st.interp = "reading"
    pad.feed(ev(gp.JS_EVENT_AXIS, 0, 30000))
    assert not be.calls
    be.st.interp = "idle"
    pad.feed(ev(gp.JS_EVENT_AXIS, 0, 32767))
    assert be.calls[-1][0] == "cont"
    ctrl.mode = "program"
    _jog.update()
    assert be.calls[-1] == ("stop", 0)


def test_suspended_and_stop_button():
    pad, jog, be, ctrl, _n = make(enable_required=False)
    jog.suspended = True
    pad.feed(ev(gp.JS_EVENT_AXIS, 0, 32767))
    assert not be.calls
    jog.suspended = False
    jog.update()
    assert be.calls[-1][0] == "cont"
    pad.feed(ev(gp.JS_EVENT_BUTTON, 6, 1))             # View: Stopp
    assert ("stop", 0) in be.calls


def test_settings_page_learn():
    from cyclo.gui.gamepadws import GamepadPage

    pad, _jog, _be, _c, _n = make()
    page = GamepadPage(pad, {}, "XYZB")
    assert page.mapping() == {}
    page.learn("enable")
    pad.feed(ev(gp.JS_EVENT_BUTTON, 5, 1))             # RB als Zustimmtaste
    assert page.map["enable"] == "b5" and page.learning is None
    page.learn("sZ+")
    pad.feed(ev(gp.JS_EVENT_BUTTON, 4, 1))             # LB: war frei geworden
    assert page.mapping() == {"enable": "b5", "enable4": "", "sZ+": "b4"}
    page.learn("stop")
    pad.feed(ev(gp.JS_EVENT_BUTTON, 0, 1))             # A gehörte zu Z−: dort wird es frei
    assert page.mapping() == {"enable": "b5", "enable4": "", "sZ+": "b4", "stop": "b0", "sZ-": ""}
    page.reset()
    assert page.mapping() == {}
    page.detach()


# ---------------------------------------------------------------------------- evdev, Überwachung, Nullpunkt
class FakeEvdev:
    """Gerät für EvdevReader: Tasten BTN_A…BTN_THUMBR, Achsen X Y Z RX RY RZ HAT0X HAT0Y (wie xpad)."""

    KEYS = [0x130, 0x131, 0x133, 0x134, 0x136, 0x137, 0x13A, 0x13B, 0x13C, 0x13D, 0x13E]
    ABS = {0: (-32768, 32767), 1: (-32768, 32767), 2: (0, 1023), 3: (-32768, 32767), 4: (-32768, 32767),
           5: (0, 1023), 16: (-1, 1), 17: (-1, 1)}

    def __init__(self):
        self.pressed = set()
        self.val = {c: (0 if lo < 0 else lo) for c, (lo, _hi) in self.ABS.items()}

    def ioctl(self, fd, req, buf):
        nr, size = req & 0xFF, (req >> 16) & 0x3FFF
        if 0x20 <= nr < 0x40:                       # EVIOCGBIT
            codes = self.KEYS if nr - 0x20 == gp.EV_KEY else list(self.ABS)
            buf[:] = bytes(size)
            for c in codes:
                buf[c // 8] |= 1 << (c % 8)
        elif nr == 0x18:                            # EVIOCGKEY
            buf[:] = bytes(size)
            for c in self.pressed:
                buf[c // 8] |= 1 << (c % 8)
        elif nr >= 0x40:                            # EVIOCGABS
            code = nr - 0x40
            lo, hi = self.ABS[code]
            buf[:] = gp._ABSINFO.pack(self.val[code], lo, hi, 16, 128, 0)
        return 0


def make_evdev(**kw):
    be = FakeBackend()
    ctrl = SimpleNamespace(backend=be, axes="XYZB", jog_speed=1000.0, rapid_mm_min=10000.0, mode="manual",
                           probe_busy=lambda: False, notify=lambda k, t: None)
    dev = FakeEvdev()
    pad = gp.Gamepad("/nonexistent", autostart=False)
    pad.reader = gp.EvdevReader(0, ioctl=dev.ioctl)
    pad.fd, pad.mode, pad.name = 0, "evdev", "Fake"
    jog = gp.GamepadJogger(ctrl, pad.state, deadzone=0.1, pad=pad, **kw)
    pad.changed.connect(lambda cid, _v: jog.changed(cid))
    pad.poll(init=True)
    return pad, jog, be, dev


def test_evdev_state_polling():
    pad, jog, be, dev = make_evdev()
    assert len(pad.reader.buttons) == 11 and pad.state.value("a5+") == 0      # RT in Ruhe
    dev.pressed.add(0x136)                         # LB -> b4
    dev.val[0] = 32767                             # X+
    pad.poll()
    jog.tick()
    assert be.calls[-1] == ("cont", 0, 1, 1000.0)
    # Loslassen: es zählt der abgefragte Zustand, nicht ein Ereignis, das verloren gehen könnte
    dev.pressed.clear()
    dev.val[0] = 0
    pad.poll()
    jog.tick()
    assert ("stop", 0) in be.calls and not jog.sent
    n = len(be.calls)
    jog.tick()
    jog.tick()
    assert be.calls[n:] == [("stop", 0), ("stop", 0)]                        # Stopp wiederholt


def test_watchdog_and_stale_state():
    pad, jog, be, dev = make_evdev()
    dev.pressed.add(0x136)
    dev.val[1] = -32768                            # Y+
    pad.poll()
    jog.tick()
    assert jog.sent
    jog.last_tick -= 1.0                           # Takt bleibt aus (Oberfläche hing)
    jog.tick()
    assert not jog.sent and jog.latched and ("stop_all",) in be.calls
    pad.poll()
    jog.tick()
    assert not jog.sent                            # gesperrt, solange LB gehalten
    dev.pressed.clear()
    pad.poll()
    jog.tick()
    dev.pressed.add(0x136)
    pad.poll()
    jog.tick()
    assert jog.sent                                # nach Loslassen und neu Greifen wieder frei
    pad.last_ok -= 1.0                             # Gerät liefert nichts mehr
    jog.tick()
    assert not jog.sent and jog.latched


def test_stick_drift_and_calibration():
    pad, jog, be, dev = make_evdev(enable_required=False, rotary_enable=False)
    jog.deadzone = 0.05
    dev.val[3] = 4000                              # rechter Stick steht schief (12 %)
    pad.poll()
    jog.tick()
    assert jog.sent                                # fährt ohne Nullpunkt
    jog.stop_all()
    cal = pad.calibrate()
    assert cal["Fake"]["3"] == 4000.0
    jog.latched = False
    pad.poll()
    jog.tick()
    assert not jog.sent and abs(pad.state.deflection(3)) < 1e-6
    dev.val[3] = 32767
    pad.poll()
    jog.tick()
    assert jog.sent[4] > 0                         # B+ voll nach Kalibrierung


def test_lcnc_jog_stop_per_axis(monkeypatch):
    """Mehrere Achsen gleichzeitig: Stopp muss an die richtige Achse gehen (früher: an die zuletzt gestartete)."""
    fake = SimpleNamespace(INTERP_IDLE=1, INTERP_READING=2, INTERP_PAUSED=3, INTERP_WAITING=4, MODE_MANUAL=1,
                           MODE_AUTO=2, MODE_MDI=3, TRAJ_MODE_TELEOP=3, JOG_CONTINUOUS=1, JOG_INCREMENT=2,
                           JOG_STOP=0)
    monkeypatch.setitem(sys.modules, "linuxcnc", fake)
    import importlib

    import cyclo.backend.lcnc as lcnc
    lcnc = importlib.reload(lcnc)
    be = object.__new__(lcnc.LinuxCncBackend)
    be.axes = "XYZB"
    sent = []
    be.stat = SimpleNamespace(poll=lambda: None, task_mode=1, joints=4, homed=[1, 1, 1, 1], motion_mode=3)
    be.cmd = SimpleNamespace(jog=lambda *a: sent.append(a), mode=lambda m: None, wait_complete=lambda: None,
                             teleop_enable=lambda x: None)
    be.jog_cont(0, 1, 600)
    be.jog_cont(1, -1, 600)
    be.jog_stop(0)
    assert sent[-1] == (0, False, 0)
    be.jog_stop(1)
    assert sent[-1] == (0, False, 1)
    be.jog_stop_all()
    assert {a[2] for a in sent if a[0] == 0} >= {0, 1, 2, 4}
    sys.modules.pop("cyclo.backend.lcnc", None)


def test_keyjog():
    from PyQt5.QtCore import QEvent, Qt
    from PyQt5.QtGui import QKeyEvent

    from cyclo.gui.keyjog import KeyJogger

    be = FakeBackend()
    ctrl = SimpleNamespace(backend=be, axes="XYZB", jog_speed=1000.0, rapid_mm_min=10000.0, mode="manual",
                           probe_busy=lambda: False, jog_step=0.0)
    kj = KeyJogger(ctrl, None)
    kj.enabled = lambda: True

    def key(k, press=True, mods=Qt.NoModifier, rep=False):
        return kj.eventFilter(None, QKeyEvent(QEvent.KeyPress if press else QEvent.KeyRelease, k, mods, "", rep))

    assert key(Qt.Key_Right) and be.calls[-1] == ("cont", 0, 1, 1000.0)
    assert key(Qt.Key_Right, rep=True) and len(be.calls) == 1               # Wiederholung ignoriert
    assert key(Qt.Key_Up, mods=Qt.ShiftModifier) and be.calls[-1] == ("cont", 1, 1, 10000.0)
    import time as _time

    def settle(ms=120):
        end = _time.time() + ms / 1000
        while _time.time() < end:
            QApplication.processEvents()
            _time.sleep(0.01)

    n = len(be.calls)
    key(Qt.Key_Right, press=False)                                          # System erkennt Wiederholung nicht:
    key(Qt.Key_Right)                                                       # Loslassen+Drücken im Takt
    settle()
    assert be.calls[n:] == []                                               # kein Stopp/Start (Zittern)
    key(Qt.Key_Right, press=False)
    assert be.calls[-1] != ("stop", 0)                                      # Stopp kommt verzögert …
    settle()
    assert be.calls[-1] == ("stop", 0)                                      # … nach RELEASE_MS
    key(Qt.Key_BracketLeft)
    assert be.calls[-1] == ("cont", 4, -1, 300.0)                           # B: Drehachse
    ctrl.mode = "program"
    kj.check()
    assert ("stop", 1) in be.calls and ("stop", 4) in be.calls and not kj.held
    assert not key(Qt.Key_Left)                                             # nicht in Programmieren
    ctrl.mode = "manual"
    ctrl.jog_step = 0.1
    key(Qt.Key_PageDown)
    assert be.calls[-1] == ("incr", 2, -1, 0.1)
