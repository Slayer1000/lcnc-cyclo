"""Schnittstelle zwischen Oberfläche und Steuerung.

Die Oberfläche spricht nur mit dieser Schnittstelle. Zwei Umsetzungen:
  * LinuxCncBackend: echte Steuerung über das Python-Modul ``linuxcnc``
    (stat / command / error_channel) - wie Axis, Gmoccapy, QtDragon.
  * MockBackend: läuft ohne LinuxCNC, zum Entwickeln der Oberfläche.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class MachineState:
    axes: str = "XYZAC"
    actual: list = field(default_factory=lambda: [0.0] * 9)  # Werkstückkoordinaten (IST)
    commanded: list = field(default_factory=lambda: [0.0] * 9)  # SOLL
    machine: list = field(default_factory=lambda: [0.0] * 9)  # Maschinenkoordinaten (REFIST)
    dtg: list = field(default_factory=lambda: [0.0] * 9)  # Restweg
    homed: list = field(default_factory=lambda: [False] * 9)
    estop: bool = True
    machine_on: bool = False
    task_mode: str = "manual"  # manual | auto | mdi
    interp: str = "idle"  # idle | reading | paused | waiting
    paused: bool = False
    tool: int = 0
    tool_length: float = 0.0
    tool_diameter: float = 0.0
    spindle_speed: float = 0.0
    spindle_dir: int = 0
    feed_rate: float = 0.0  # aktueller Bahnvorschub mm/min
    feed_override: float = 1.0
    rapid_override: float = 1.0
    spindle_override: float = 1.0
    coolant: bool = False
    program: str = ""
    motion_line: int = -1  # 0-basiert, Zeile in der geladenen G-Code-Datei
    call_level: int = 0  # Unterprogrammtiefe (>0: Zeilennummer kann aus einer Zyklusdatei stammen)
    tcp: bool = False
    optional_stop: bool = True  # Halt bei M1
    gcodes: str = ""
    mcodes: str = ""
    g5x_index: int = 1
    g5x_offset: list = field(default_factory=lambda: [0.0] * 9)
    rotation_xy: float = 0.0  # Grunddrehung des aktiven Nullpunkts (G10 L2 R)
    probe_tripped: bool = False  # letzte G38-Bewegung hat berührt
    probed_position: list = field(default_factory=lambda: [0.0] * 9)  # Berührposition (Maschinenkoordinaten)
    connected: bool = False
    backend_name: str = ""


@dataclass
class Message:
    kind: str  # error | info | text
    text: str


class Backend:
    name = "base"
    supports_preview = False

    def poll(self) -> MachineState: ...
    def messages(self) -> list[Message]: return []

    # Maschine
    def estop_reset(self): ...
    def estop(self): ...
    def machine_on(self): ...
    def machine_off(self): ...
    def home(self, joint: int = -1): ...

    # Handbetrieb
    def jog_cont(self, axis: int, direction: int, speed: float): ...
    def jog_incr(self, axis: int, direction: int, speed: float, step: float): ...
    def jog_stop(self, axis: int): ...

    def jog_stop_all(self):
        """Alle Achsen anhalten."""
        for i in range(9):
            self.jog_stop(i)

    # MDI / Programmlauf
    def mdi(self, lines: list[str]): ...
    def program_open(self, path: str): ...
    def run(self, start_line: int = 0, single_block: bool = False): ...
    def step(self): ...
    def pause(self): ...
    def resume(self): ...
    def abort(self): ...

    # Overrides / Sonstiges
    def set_optional_stop(self, on: bool): ...
    def mdi_busy(self) -> bool: return False
    def set_feed_override(self, v: float): ...
    def set_rapid_override(self, v: float): ...
    def set_spindle_override(self, v: float): ...
    def coolant(self, on: bool): ...
    def spindle(self, direction: int, speed: float = 0): ...
    def tool_table_path(self) -> str | None: return None
    def coord_offsets(self) -> dict | None: return None
    def axis_limits(self) -> dict | None: return None  # {"X": (min, max), …} Software-Endschalter  # {0..8: (XYZABCUVW, ROT)} G54…G59.3
    def reload_tool_table(self): ...
    def ini_value(self, section: str, key: str, default=None): return default

    def ini_values(self, section: str, key: str) -> list: return []

    def hal_value(self, name: str):
        """Wert eines HAL-Pins, -Signals oder -Parameters; None = unbekannt (kein HAL, Name fehlt)."""
        return None

    def hal_set_signal(self, name: str, value) -> bool:
        """HAL-Signal ohne Schreiber setzen (wie ``halcmd sets``); False = nicht möglich."""
        return False

    def run_postgui(self) -> list: return []
