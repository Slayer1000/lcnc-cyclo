"""Simulierte Steuerung ohne LinuxCNC - nur für die Entwicklung der Oberfläche.

Bewegt Achsen beim Tippen, führt einfache G0/G1-Sätze aus MDI und Programm aus.
Für echtes Verhalten (Zyklen, Kinematik, Bahnplanung) die 5-Achs-Simulations-
maschine unter configs/sim/cyclo/ mit LinuxCNC starten.
"""

from __future__ import annotations

from ..i18n import _t

import os
import math
import re
import time

from .base import Backend, MachineState, Message



class MockPart:
    """Quader (Maschinenkoordinaten) mit optionaler durchgehender Bohrung (cx, cy, r) für das Antasten."""

    def __init__(self, xs, ys, zs, hole=None):
        self.lo = (xs[0], ys[0], zs[0])
        self.hi = (xs[1], ys[1], zs[1])
        self.hole = hole

    def sdf(self, p):
        q = [max(self.lo[i] - p[i], p[i] - self.hi[i]) for i in range(3)]
        outside = math.sqrt(sum(max(v, 0.0) ** 2 for v in q))
        d = outside + min(max(q), 0.0)
        if self.hole:
            cx, cy, r = self.hole
            d = max(d, r - math.hypot(p[0] - cx, p[1] - cy))
        return d


class MockSphere:
    """Messkugel (Maschinenkoordinaten) für das Antasten in der Simulation, optional mit Klotz darunter."""

    def __init__(self, center, d, block=None):
        self.c, self.r, self.block = tuple(center), d / 2.0, block

    def sdf(self, p):
        d = math.dist(p, self.c) - self.r
        return min(d, self.block.sdf(p)) if self.block else d


class MockBackend(Backend):
    name = _t("Simulation (ohne LinuxCNC)")

    def __init__(self, axes="XYZAC", tool_table: str | None = None, subroutine_path=None):
        self.subpath = subroutine_path or []
        self.ini: dict = {}      # ("CYCLO", "KEY") -> Wert, für Tests
        self.hal: dict = {}      # HAL-Pin/Signal -> Wert, für Tests (z. B. Funktaster bereit)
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
        self.coords = {i: ([0.0] * 9, 0.0) for i in range(9)}  # G54…G59.3
        # Werkstück für das Antasten (Maschinenkoordinaten): Quader mit Bohrung, Kugelradius des Tasters
        self.probe_part = MockPart((20.0, 120.0), (20.0, 80.0), (-60.0, -20.0), hole=(70.0, 50.0, 10.0))
        self.probe_r = 2.0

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
            self._msgs.append(Message("error", _t("Maschine nicht eingeschaltet")))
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

    def jog_stop_all(self):
        self._jog.clear()

    def ini_value(self, section, key, default=None):
        return self.ini.get((section, key), default)

    def hal_value(self, name):
        return self.hal.get(name)

    def hal_set_signal(self, name, value):
        self.hal[name] = bool(value)
        if name == str(self.ini.get(("CYCLO", "PROBE_ON_PIN"), "") or ""):
            self._radio(bool(value))
        return True

    def _radio(self, on):
        """Simulierter Funktaster: Bereit-Eingang folgt dem Einschalten (außer bei leerer Batterie)."""
        ready = str(self.ini.get(("CYCLO", "PROBE_READY_PIN"), "") or "")
        if ready:
            on = on and not getattr(self, "probe_dead", False)
            self.hal[ready.lstrip("!")] = on != ready.startswith("!")

    def mdi(self, lines):
        if not self.state.machine_on:
            self._msgs.append(Message("error", _t("Maschine nicht eingeschaltet")))
            return
        lines = [ln for ln in lines if not self._coord_word(ln)]
        if not lines:
            return
        for key, state in (("PROBE_ON_MDI", True), ("PROBE_OFF_MDI", False)):
            cmd = str(self.ini.get(("CYCLO", key), "") or "").strip()
            if cmd and [ln.strip() for ln in lines] == [x.strip() for x in cmd.split(";") if x.strip()]:
                self._radio(state)
        self.state.task_mode = "mdi"
        if len(lines) == 1 and "G38" in lines[0].upper():
            self._probe_move(lines[0])
            return
        self._queue_trace("\n".join(lines), mdi=True)
        self.state.interp = "reading"

    def _probe_move(self, line):
        """G38.2/G38.3 (absolut, G90) gegen ``probe_part``: Kugel mit Radius probe_r, Spitze = Position."""
        st = self.state
        up = line.upper()
        words = dict(re.findall(r"([XYZF])\s*([-+]?\d*\.?\d+)", re.sub(r"G\s*38\.\d", "", up)))
        start = [st.machine[i] for i in range(3)]
        end = list(start)
        for i, a in enumerate("XYZ"):
            if a in words:
                end[i] = float(words[a]) + st.g5x_offset[i]
        r = self.probe_r
        ball = lambda p: self.probe_part.sdf((p[0], p[1], p[2] + r)) - r  # noqa: E731
        st.probe_tripped = False
        if ball(start) <= 0:
            self._msgs.append(Message("error", "Probe is already tripped when starting G38.2 or G38.3 move"))
            return
        n = max(1, int(math.dist(start, end) / 0.05))
        hit = None
        prev = 0.0
        for k in range(1, n + 1):
            t = k / n
            if ball([start[i] + (end[i] - start[i]) * t for i in range(3)]) <= 0:
                lo, hi = prev, t
                for _ in range(40):
                    mid = (lo + hi) / 2
                    if ball([start[i] + (end[i] - start[i]) * mid for i in range(3)]) <= 0:
                        hi = mid
                    else:
                        lo = mid
                hit = [start[i] + (end[i] - start[i]) * lo for i in range(3)]
                break
            prev = t
        stop = hit or end
        if hit:
            st.probe_tripped = True
            st.probed_position = hit + list(st.machine[3:9])
        elif "G38.2" in up.replace(" ", ""):
            self._msgs.append(Message("error", "G38.2 move finished without making contact"))
        pt = [st.machine[i] - st.g5x_offset[i] for i in range(6)]
        for i in range(3):
            pt[i] = stop[i] - st.g5x_offset[i]
        self._queue = [(-1, pt, "feed", float(words.get("F", 500)))]
        self.state.interp = "reading"

    _G5X = {"G54": 0, "G55": 1, "G56": 2, "G57": 3, "G58": 4, "G59": 5, "G59.1": 6, "G59.2": 7, "G59.3": 8}

    def _coord_word(self, line: str) -> bool:
        """G10 L2/L20 und G54…G59.3 nachbilden (wie der LinuxCNC-Interpreter)."""
        st = self.state
        up = re.sub(r"\(.*?\)|;.*", "", line.upper())
        words = dict(re.findall(r"([A-Z])\s*([-+]?\d*\.?\d+)", up))
        g = re.findall(r"G\s*(\d+(?:\.\d)?)", up)
        if "10" in g and words.get("L") in ("2", "20"):
            p = int(float(words.get("P", "0")))
            nr = st.g5x_index - 1 if p == 0 else p - 1
            vals, rot = self.coords[nr]
            vals = list(vals)
            for i, a in enumerate("XYZABCUVW"):
                if a in words:
                    v = float(words[a])
                    if words["L"] == "20":  # aktuelle Position soll v werden
                        v = st.machine[i] - v - (st.tool_length if i == 2 else 0.0)
                    vals[i] = v
            if "R" in words:
                rot = float(words["R"])
            self.coords[nr] = (vals, rot)
            if nr == st.g5x_index - 1:
                st.g5x_offset = list(vals)
                st.rotation_xy = rot
            return True
        for c in g:
            key = "G" + c
            if key in self._G5X:
                nr = self._G5X[key]
                st.g5x_index = nr + 1
                st.g5x_offset, st.rotation_xy = list(self.coords[nr][0]), self.coords[nr][1]
                rest = re.sub(r"G\s*" + re.escape(c) + r"(?![\d.])", "", up).strip()
                return not rest
        return False

    def coord_offsets(self):
        return {k: (list(v), r) for k, (v, r) in self.coords.items()}

    def program_open(self, path):
        self.state.program = path
        with open(path, encoding="utf-8", errors="replace") as f:
            self._lines = f.read().splitlines()

    def run(self, start_line=0, single_block=False):
        if not self.state.machine_on:
            self._msgs.append(Message("error", _t("Maschine nicht eingeschaltet")))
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

    def set_optional_stop(self, on):
        self.state.optional_stop = bool(on)

    def mdi_busy(self):
        return self.state.task_mode == "mdi" and self.state.interp != "idle"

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
