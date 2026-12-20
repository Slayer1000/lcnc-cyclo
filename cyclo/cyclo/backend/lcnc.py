"""Anbindung an die laufende LinuxCNC-Steuerung über das Python-Modul ``linuxcnc``."""

from __future__ import annotations

import os
import subprocess

import linuxcnc  # noqa: F401  (nur verfügbar, wenn LinuxCNC installiert ist)

from .base import Backend, MachineState, Message

_INTERP = {
    linuxcnc.INTERP_IDLE: "idle",
    linuxcnc.INTERP_READING: "reading",
    linuxcnc.INTERP_PAUSED: "paused",
    linuxcnc.INTERP_WAITING: "waiting",
}
_MODE = {linuxcnc.MODE_MANUAL: "manual", linuxcnc.MODE_AUTO: "auto", linuxcnc.MODE_MDI: "mdi"}


class LinuxCncBackend(Backend):
    name = "LinuxCNC"
    supports_preview = True

    def __init__(self, ini_path: str):
        self.ini_path = os.path.abspath(ini_path)
        self.ini = linuxcnc.ini(self.ini_path)
        self.stat = linuxcnc.stat()
        self.cmd = linuxcnc.command()
        self.err = linuxcnc.error_channel()
        coords = (self.ini.find("TRAJ", "COORDINATES") or "XYZ").replace(" ", "")
        self.axes = "".join(dict.fromkeys(coords.upper()))
        self.state = MachineState(axes=self.axes, backend_name=self.name)
        self._single_block = False
        self._hal = None

    def ini_values(self, section, key):
        v = self.ini.findall(section, key) or []
        if not v and section.startswith("CYCLO"):
            v = self.ini.findall("TNC" + section[5:], key) or []
        return list(v)

    def run_postgui(self) -> list[str]:
        """[HAL] POSTGUI_HALFILE / POSTGUI_HALCMD ausführen (wie Axis, nachdem die eigenen HAL-Pins bereit sind)."""
        import subprocess

        errors = []
        cwd = os.path.dirname(self.ini_path)
        for f in self.ini.findall("HAL", "POSTGUI_HALFILE") or []:
            keep = ["-k"] if os.path.basename(f).startswith("cyclo_halplan") else []  # HAL-Plan: Fehler einzeln
            cmd = (["haltcl", "-i", self.ini_path, f] if f.lower().endswith(".tcl")
                   else ["halcmd"] + keep + ["-i", self.ini_path, "-f", f])
            code, out = _run_logged(cmd, cwd)
            if code:
                errors.append(f"{f}: {out[-400:]}")
        for c in self.ini.findall("HAL", "POSTGUI_HALCMD") or []:
            code, out = _run_logged(["halcmd"] + c.split(), cwd)
            if code:
                errors.append(f"POSTGUI_HALCMD {c}: {out[-300:]}")
        return errors

    def ini_value(self, section, key, default=None):
        v = self.ini.find(section, key)
        if v is None and section.startswith("CYCLO"):
            # INI-Dateien der Vorgängerversion: [TNC], [TNC_KEYS], [TNC_KEYBOARD]
            v = self.ini.find("TNC" + section[5:], key)
        return default if v is None else v

    # ------------------------------------------------------------- Status
    def poll(self) -> MachineState:
        s = self.stat
        st = self.state
        try:
            s.poll()
        except linuxcnc.error:
            st.connected = False
            return st
        st.connected = True
        idx = ["XYZABCUVW".index(a) for a in self.axes]
        pos = s.actual_position
        off = [s.g5x_offset[i] + s.g92_offset[i] + (s.tool_offset[i] if i < len(s.tool_offset) else 0)
               for i in range(9)]
        for i in idx:
            st.machine[i] = pos[i]
            st.actual[i] = pos[i] - off[i]
            st.commanded[i] = s.position[i] - off[i]
            st.dtg[i] = s.dtg[i]
        if s.motion_mode != linuxcnc.TRAJ_MODE_TELEOP and not all(s.homed[j] for j in range(s.joints)):
            # vor dem Referenzieren rechnet LinuxCNC keine Achspositionen: Gelenkwerte anzeigen (wie Axis)
            jp = s.joint_actual_position
            for j, a in enumerate(self.axes):
                i = "XYZABCUVW".index(a)
                st.machine[i] = st.actual[i] = st.commanded[i] = jp[j]
        # LinuxCNC meldet die Referenz je Gelenk; Gelenke folgen der Reihenfolge in COORDINATES
        homed = [False] * 9
        for j, a in enumerate(self.axes):
            homed["XYZABCUVW".index(a)] = bool(s.homed[j])
        st.homed = homed
        st.estop = bool(s.estop)
        st.machine_on = bool(s.enabled)
        st.task_mode = _MODE.get(s.task_mode, "manual")
        st.interp = _INTERP.get(s.interp_state, "idle")
        if getattr(self, "_mdi_queue", None):  # nächsten MDI-Satz, sobald der vorige fertig ist
            self._mdi_sent += 1
            if self._mdi_sent > 4 and s.interp_state == linuxcnc.INTERP_IDLE and s.queue == 0 \
                    and s.task_mode == linuxcnc.MODE_MDI:
                if s.task_state != linuxcnc.STATE_ON:
                    self._mdi_queue = []
                else:
                    self._mdi_next()
        st.paused = bool(s.paused)
        st.optional_stop = bool(getattr(s, "optional_stop", True))
        st.tool = s.tool_in_spindle
        st.tool_length = s.tool_offset[2]
        sp = s.spindle[0]
        st.spindle_speed = sp["speed"]
        st.spindle_dir = sp["direction"]
        st.spindle_override = sp["override"]
        st.feed_override = s.feedrate
        st.rapid_override = s.rapidrate
        st.feed_rate = s.current_vel * 60.0
        st.coolant = bool(s.flood or s.mist)
        st.program = s.file
        st.motion_line = s.motion_line - 1 if s.motion_line > 0 else -1
        st.call_level = getattr(s, "call_level", 0)
        st.g5x_index = s.g5x_index
        st.g5x_offset = list(s.g5x_offset)
        st.rotation_xy = float(getattr(s, "rotation_xy", 0.0))
        st.probe_tripped = bool(s.probe_tripped)
        st.probed_position = list(s.probed_position)
        st.gcodes = " ".join(f"G{g / 10:g}" for g in s.gcodes[1:] if g >= 0)
        st.mcodes = " ".join(f"M{m}" for m in s.mcodes[1:] if m >= 0)
        st.tcp = self._tcp_active()
        return st

    def hal_value(self, name: str):
        if not name:
            return None
        if self._hal is None:
            try:
                import hal

                self._hal = hal
            except ImportError:
                self._hal = False
        if not self._hal:
            return None
        try:
            return self._hal.get_value(name)
        except Exception:
            return None

    def hal_set_signal(self, name: str, value) -> bool:
        if not name:
            return False
        v = "1" if value is True else "0" if value is False else str(value)
        if self.hal_value(name) is not None and self._hal and hasattr(self._hal, "set_s"):
            try:
                self._hal.set_s(name, v)
                return True
            except Exception:
                pass
        try:
            r = subprocess.run(["halcmd", "sets", name, v], capture_output=True, text=True, timeout=5)
            return r.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def _tcp_active(self) -> bool:
        """TCP-Kinematik aktiv? Bei switchkins über HAL-Pin kinstype.is-1 (M428)."""
        if self._hal is None:
            try:
                import hal

                self._hal = hal
            except ImportError:
                self._hal = False
        if self._hal:
            try:
                return bool(self._hal.get_value(self.ini_value("CYCLO", "TCP_PIN", "kinstype.is-1")))
            except Exception:
                pass
        return False

    def messages(self):
        out = []
        while True:
            e = self.err.poll()
            if not e:
                break
            kind, text = e
            k = "error" if kind in (linuxcnc.NML_ERROR, linuxcnc.OPERATOR_ERROR) else "info"
            out.append(Message(k, text))
        return out

    # ------------------------------------------------------------- Befehle
    def _mode(self, mode):
        self.stat.poll()
        if self.stat.task_mode != mode:
            self.cmd.mode(mode)
            self.cmd.wait_complete()

    def estop_reset(self):
        self.cmd.state(linuxcnc.STATE_ESTOP_RESET)

    def estop(self):
        self.cmd.state(linuxcnc.STATE_ESTOP)

    def machine_on(self):
        self.cmd.state(linuxcnc.STATE_ON)

    def machine_off(self):
        self.cmd.state(linuxcnc.STATE_OFF)

    def home(self, joint=-1):
        self._mode(linuxcnc.MODE_MANUAL)
        self.cmd.teleop_enable(0)
        self.cmd.home(joint)

    def _jog_target(self, axis):
        """(Gelenkbetrieb?, Nummer). Achsweise (Teleop) geht erst, wenn alle Gelenke referenziert sind –
        vorher tippt LinuxCNC nur gelenkweise; das Gelenk folgt der Reihenfolge in [TRAJ] COORDINATES."""
        self._mode(linuxcnc.MODE_MANUAL)
        s = self.stat
        all_homed = all(s.homed[j] for j in range(s.joints))
        teleop = s.motion_mode == linuxcnc.TRAJ_MODE_TELEOP
        if all_homed:
            if not teleop:
                self.cmd.teleop_enable(1)
                self.cmd.wait_complete()
            return False, axis
        if teleop:
            self.cmd.teleop_enable(0)
            self.cmd.wait_complete()
        letter = "XYZABCUVW"[axis]
        return True, self.axes.index(letter) if letter in self.axes else axis

    def jog_cont(self, axis, direction, speed):
        last = (getattr(self, "_jog_last", None) or {}).get(axis)
        if last == (direction, round(speed, 3)) and axis in (getattr(self, "_jogging", None) or {}):
            return                                  # läuft schon genau so: nichts neu senden
        joint, n = self._jog_target(axis)
        self._jog_last = getattr(self, "_jog_last", None) or {}
        self._jog_last[axis] = (direction, round(speed, 3))
        # je Achse merken, wohin gestoppt werden muss (mehrere Achsen gleichzeitig: Gamepad, Tastatur)
        self._jogging = getattr(self, "_jogging", None) or {}
        self._jogging[axis] = (joint, n)
        self.cmd.jog(linuxcnc.JOG_CONTINUOUS, joint, n, direction * speed / 60.0)

    def jog_incr(self, axis, direction, speed, step):
        joint, n = self._jog_target(axis)
        self.cmd.jog(linuxcnc.JOG_INCREMENT, joint, n, direction * speed / 60.0, step)

    def _stop_target(self, axis):
        """Stopp-Ziel ohne Moduswechsel: im aktuellen Bewegungsmodus (Teleop: Achse, sonst Gelenk)."""
        s = self.stat
        if s.motion_mode == linuxcnc.TRAJ_MODE_TELEOP:
            return False, axis
        letter = "XYZABCUVW"[axis]
        return True, self.axes.index(letter) if letter in self.axes else axis

    def jog_stop(self, axis):
        (getattr(self, "_jog_last", None) or {}).pop(axis, None)
        jg = getattr(self, "_jogging", None) or {}
        joint, n = jg.pop(axis, None) or self._stop_target(axis)
        self.cmd.jog(linuxcnc.JOG_STOP, joint, n)
        cur = self._stop_target(axis)
        if cur != (joint, n):                  # Modus inzwischen gewechselt: auch dort stoppen
            self.cmd.jog(linuxcnc.JOG_STOP, *cur)

    def jog_stop_all(self):
        """Alle Achsen anhalten (Totmann/Notbremse für Gamepad und Tastatur)."""
        for letter in self.axes:
            self.jog_stop("XYZABCUVW".index(letter))
        for axis in list(getattr(self, "_jogging", None) or {}):
            self.jog_stop(axis)

    def mdi(self, lines):
        """MDI-Sätze nacheinander, ohne auf die Bewegung zu warten: der nächste Satz geht erst raus, wenn
        der Interpreter wieder bereit ist (siehe poll). So bleibt die Oberfläche bedienbar und NC-Stopp wirkt."""
        self._mdi_queue = list(lines)
        self._mode(linuxcnc.MODE_MDI)
        self._mdi_next()

    def _mdi_next(self):
        q = getattr(self, "_mdi_queue", None)
        if q:
            self.cmd.mdi(q.pop(0))
            self._mdi_sent = 0  # Takte seit dem Senden (der Status braucht einen Moment, bis er "läuft" meldet)

    def program_open(self, path):
        self._mode(linuxcnc.MODE_AUTO)
        self.cmd.reset_interpreter()
        self.cmd.program_open(path)

    def run(self, start_line=0, single_block=False):
        self._mode(linuxcnc.MODE_AUTO)
        if single_block:
            self.cmd.auto(linuxcnc.AUTO_STEP)
        else:
            self.cmd.auto(linuxcnc.AUTO_RUN, start_line)

    def step(self):
        self._mode(linuxcnc.MODE_AUTO)
        self.cmd.auto(linuxcnc.AUTO_STEP)

    def pause(self):
        self.cmd.auto(linuxcnc.AUTO_PAUSE)

    def resume(self):
        self.cmd.auto(linuxcnc.AUTO_RESUME)

    def abort(self):
        self._mdi_queue = []
        self.cmd.abort()

    def set_optional_stop(self, on):
        self.cmd.set_optional_stop(bool(on))

    def mdi_busy(self):
        return bool(getattr(self, "_mdi_queue", None))

    def set_feed_override(self, v):
        self.cmd.feedrate(v)

    def set_rapid_override(self, v):
        self.cmd.rapidrate(v)

    def set_spindle_override(self, v):
        self.cmd.spindleoverride(v)

    def coolant(self, on):
        self.cmd.flood(linuxcnc.FLOOD_ON if on else linuxcnc.FLOOD_OFF)

    def spindle(self, direction, speed=0):
        self._mode(linuxcnc.MODE_MANUAL)
        if direction == 0:
            self.cmd.spindle(linuxcnc.SPINDLE_OFF)
        else:
            self.cmd.spindle(linuxcnc.SPINDLE_FORWARD if direction > 0 else linuxcnc.SPINDLE_REVERSE, speed)

    def tool_table_path(self):
        t = self.ini.find("EMCIO", "TOOL_TABLE")
        return os.path.join(os.path.dirname(self.ini_path), t) if t else None

    def axis_limits(self):
        """Software-Endschalter aus der INI ([AXIS_X] MIN_LIMIT/MAX_LIMIT)."""
        out = {}
        for a in "XYZABCUVW":
            lo, hi = self.ini.find(f"AXIS_{a}", "MIN_LIMIT"), self.ini.find(f"AXIS_{a}", "MAX_LIMIT")
            if lo is not None and hi is not None:
                try:
                    out[a] = (float(lo), float(hi))
                except ValueError:
                    pass
        return out or None

    def coord_offsets(self):
        """Nullpunkte G54…G59.3 aus der Parameterdatei (Stand beim Start von LinuxCNC)."""
        from ..presets import read_var_file

        p = self.ini.find("RS274NGC", "PARAMETER_FILE")
        return read_var_file(os.path.join(os.path.dirname(self.ini_path), p)) if p else None

    def reload_tool_table(self):
        self.cmd.load_tool_table()


def _run_logged(cmd, cwd, timeout=60):
    """Befehl ausführen, Ausgabe über eine Datei statt einer Pipe lesen.

    Startet die HAL-Datei ein ``loadusr``-Programm, erbt es die Ausgabe. Mit einer Pipe würde
    ``subprocess.run`` warten, bis dieses Programm endet – also nie – und die Oberfläche bliebe schwarz.
    """
    import subprocess
    import tempfile

    with tempfile.TemporaryFile(mode="w+") as log:
        try:
            r = subprocess.run(cmd, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, text=True, timeout=timeout)
            code = r.returncode
        except subprocess.TimeoutExpired:
            code = -1
        log.seek(0)
        return code, log.read().strip() or (f"Zeitüberschreitung nach {timeout} s" if code == -1 else "")
