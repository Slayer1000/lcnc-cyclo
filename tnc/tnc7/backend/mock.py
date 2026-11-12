"""Simulierte Steuerung ohne LinuxCNC - nur für die Entwicklung der Oberfläche.

Bewegt Achsen beim Tippen, führt einfache G0/G1-Sätze aus MDI und Programm aus.
Für echtes Verhalten (Zyklen, Kinematik, Bahnplanung) die 5-Achs-Simulations-
maschine unter configs/sim/tnc/ mit LinuxCNC starten.
"""

from __future__ import annotations

import os
import re
import time

from .base import Backend, MachineState, Message



class MockBackend(Backend):
    name = "Simulation (ohne LinuxCNC)"

    def __init__(self, axes="XYZAC", tool_table: str | None = None, subroutine_path=None):
        self.subpath = subroutine_path or []
        self.state = MachineState(axes=axes, connected=True, backend_name=self.name)
        self.state.estop = False
        self._jog = {}  # axis -> mm/s
        self._target = None
        self._speed = 0.0
        self._queue: list[tuple[int, str]] = []
        self._lines: list[str] = []
        self._last = time.monotonic()
        self._msgs: list[Message] = []
        self._single = False
        self._tool_table = tool_table
        self._modal_g = 0

    def poll(self):
        now = time.monotonic()
        dt = min(now - self._last, 0.2)
        self._last = now
        st = self.state
        for ax, v in self._jog.items():
            st.machine[ax] += v * dt * st.feed_override
        if self._target is None and self._queue and st.interp != "paused":
            self._next_line()
        if self._target is not None and not st.paused:
            done = True
            step = self._speed / 60.0 * dt * (st.rapid_override if self._modal_g == 0 else st.feed_override)
            for i, t in self._target.items():
                d = t - st.machine[i]
                if abs(d) > step:
                    st.machine[i] += step if d > 0 else -step
                    done = False
                else:
                    st.machine[i] = t
                st.dtg[i] = t - st.machine[i]
            if done:
                self._target = None
                if self._single:
                    st.interp = "paused"
        if self._target is None and not self._queue and st.interp in ("reading", "waiting"):
            st.interp = "idle"
            st.motion_line = -1
        for i in range(9):
            st.actual[i] = st.commanded[i] = st.machine[i] - st.g5x_offset[i]
        st.feed_rate = self._speed if self._target else (60 * max((abs(v) for v in self._jog.values()), default=0))
        return st

    def messages(self):
        m, self._msgs = self._msgs, []
        return m

    def _next_line(self):
        st = self.state
        line, point, kind, feed = self._queue.pop(0)
        st.motion_line = line
        self._modal_g = 0 if kind == "rapid" else 1
        self._target = {i: point[i] + st.g5x_offset[i] for i in range(min(6, len(point)))
                        if "XYZABCUVW"[i] in st.axes}
        self._speed = 3000.0 if kind == "rapid" else (feed or 500.0)

    def _queue_trace(self, text, start_line=0, mdi=False):
        from ..sim.tracer import Tracer

        res = Tracer(self.subpath).trace_text(text, self.state.program, start_pos=list(self.state.actual))
        for e in res.errors:
            self._msgs.append(Message("error", e))
        self._queue = [(-1 if mdi else mv.line, pt, mv.kind, mv.feed)
                       for mv in res.moves if mv.line >= start_line for pt in mv.points[1:]]
        if mdi:
            for w, v in re.findall(r"([ST])\s*(\d+\.?\d*)", text.upper()):
                if w == "S":
                    self.state.spindle_speed = float(v)
                else:
                    self.state.tool = int(float(v))

    # ------------------------------------------------------------------
    def estop_reset(self):
        self.state.estop = False

    def estop(self):
        self.state.estop = True
        self.state.machine_on = False
        self.abort()

    def machine_on(self):
        if not self.state.estop:
            self.state.machine_on = True

    def machine_off(self):
        self.state.machine_on = False

    def home(self, joint=-1):
        if not self.state.machine_on:
            self._msgs.append(Message("error", "Maschine nicht eingeschaltet"))
            return
        for i, _ in enumerate(self.state.axes):
            if joint in (-1, i):
                self.state.homed["XYZABCUVW".index(self.state.axes[i])] = True

    def jog_cont(self, axis, direction, speed):
        if self.state.machine_on:
            self._jog[axis] = direction * speed / 60.0

    def jog_incr(self, axis, direction, speed, step):
        if self.state.machine_on:
            self.state.machine[axis] += direction * step

    def jog_stop(self, axis):
        self._jog.pop(axis, None)

    def mdi(self, lines):
        if not self.state.machine_on:
            self._msgs.append(Message("error", "Maschine nicht eingeschaltet"))
            return
        self.state.task_mode = "mdi"
        self._queue_trace("\n".join(lines), mdi=True)
        self.state.interp = "reading"

    def program_open(self, path):
        self.state.program = path
        with open(path, encoding="utf-8", errors="replace") as f:
            self._lines = f.read().splitlines()

    def run(self, start_line=0, single_block=False):
        if not self.state.machine_on:
            self._msgs.append(Message("error", "Maschine nicht eingeschaltet"))
            return
        self.state.task_mode = "auto"
        self._single = single_block
        self._queue_trace("\n".join(self._lines), start_line)
        self.state.interp = "reading"
        self.state.paused = False

    def step(self):
        if self.state.interp == "idle":
            self.run(0, True)
        else:
            self._single = True
            self.state.interp = "reading"

    def pause(self):
        self.state.paused = True
        self.state.interp = "paused"

    def resume(self):
        self.state.paused = False
        self._single = False
        self.state.interp = "reading"

    def abort(self):
        self._queue = []
        self._target = None
        self._jog = {}
        self.state.interp = "idle"
        self.state.paused = False
        self.state.motion_line = -1

    def set_feed_override(self, v):
        self.state.feed_override = v

    def set_rapid_override(self, v):
        self.state.rapid_override = v

    def set_spindle_override(self, v):
        self.state.spindle_override = v

    def coolant(self, on):
        self.state.coolant = on

    def spindle(self, direction, speed=0):
        self.state.spindle_dir = direction
        if speed:
            self.state.spindle_speed = speed

    def tool_table_path(self):
        return self._tool_table if self._tool_table and os.path.exists(self._tool_table) else None
