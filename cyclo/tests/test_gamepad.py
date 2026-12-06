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
    pad.feed(ev(gp.JS_EVENT_AXIS, 5, 32767))           # RT voll: Eilgang
    assert be.calls[-1] == ("cont", 0, 1, 10000.0)
    pad.feed(ev(gp.JS_EVENT_BUTTON, 4, 0))             # LB los: sofort Stopp
    assert be.calls[-1] == ("stop", 0)


def test_stick_directions_and_rotary():
    pad, _jog, be, _c, _n = make()
    pad.feed(ev(gp.JS_EVENT_BUTTON, 4, 1))
    pad.feed(ev(gp.JS_EVENT_AXIS, 1, -32767))          # linker Stick hoch = Y+
    assert be.calls[-1] == ("cont", 1, 1, 1000.0)
    pad.feed(ev(gp.JS_EVENT_AXIS, 4, 32767))           # rechter Stick runter = Z−
    assert be.calls[-1] == ("cont", 2, -1, 1000.0)
    pad.feed(ev(gp.JS_EVENT_AXIS, 3, -32767))          # rechter Stick links = B− (Drehachse langsamer)
    assert be.calls[-1] == ("cont", 4, -1, 300.0)
    pad.feed(ev(gp.JS_EVENT_AXIS, 1, 1000))            # in der Totzone
    assert ("stop", 1) in be.calls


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
    assert page.mapping() == {"enable": "b5", "sZ+": "b4"}
    page.learn("stop")
    pad.feed(ev(gp.JS_EVENT_BUTTON, 0, 1))             # A gehörte zu Z−: dort wird es frei
    assert page.mapping() == {"enable": "b5", "sZ+": "b4", "stop": "b0", "sZ-": ""}
    page.reset()
    assert page.mapping() == {}
    page.detach()
