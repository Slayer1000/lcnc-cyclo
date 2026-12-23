"""Hauptfenster und Steuerungslogik von LCNC-Cyclo."""

from __future__ import annotations

from ..i18n import _t

import os
import json
import math
import re
import sys
import time
from dataclasses import dataclass, field

from PyQt5.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
    QInputDialog, QLabel, QMainWindow, QMessageBox, QPushButton, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from .. import NGC_DIR, CYCLO_ROOT, prefs
from ..dialog import Translator, TranslatorConfig
from ..dialog.expr import try_eval
from ..dialog.format import new_program
from ..sim.tracer import Tracer
from . import theme
from .frame import AppBar, Application, CurrentOnlyStack, FunctionBar, InfoBar, OemBar, ModeBar, fbutton
from .cycleform import CycleFormWS
from .program import KeyboardWS, ProgramWS
from .simulation import SimulationWS
from .presetws import DatumSetWS, GcodeMdiWS, PresetTableWS
from .calibws import CalibWS
from .cutdataws import CutDataWS
from .mdews import MdeWS
from .probews import ProbeResultWS, ProbeWS
from .tooltables import PocketWS, ToolDbWS
from .holderws import HolderWS
from .fixturews import FixtureWS
from .workspaces import FilesWS, PositionsWS, StartMenuWS, StatusWS

MODES = [
    ("start", _t("Start"), "home"),
    ("files", _t("Dateien"), "files"),
    ("tables", _t("Tabellen"), "tables"),
    ("program", _t("Program-\nmieren"), "program"),
    ("manual", _t("Manuell"), "manual"),
    ("run", _t("Programm-\nlauf"), "run"),
]
MODE_TITLES = {"start": _t("Start"), "files": _t("Dateien"), "tables": _t("Tabellen"), "program": _t("Programmieren"),
               "manual": _t("Manuell"), "run": _t("Programmlauf")}


@dataclass
class ProgramDoc:
    path: str
    text: str
    kind: str  # "h" (Dialog) | "ngc" (G-Code direkt)
    result: object = None  # Übersetzungsergebnis (Dialog)
    trace: object = None
    trace_errors: list = field(default_factory=list)
    gcode_path: str = ""
    modified: bool = False
    findings: list = field(default_factory=list)  # (Quellzeile, Text) aus Maschinenprüfung/Simulation
    stale: bool = False  # Text geändert, Übersetzung/Bahn noch nicht neu berechnet (freier Texteditor)

    @property
    def name(self):
        return os.path.basename(self.path) + (" *" if self.modified else "")

    def source_to_gcode_line(self, src: int) -> int:
        if self.kind == "ngc" or self.result is None:
            return src
        for i, s in enumerate(self.result.blockmap):
            if s is not None and s >= src:
                return i
        return len(self.result.blockmap) - 1

    def gcode_line_to_source(self, n: int) -> int:
        if self.kind == "ngc":
            return n
        if self.result is None:
            return -1
        src = self.result.source_line_for(n)
        return -1 if src is None else src


class Controller(QObject):
    stateChanged = pyqtSignal(object)
    modeChanged = pyqtSignal(str)
    docsChanged = pyqtSignal()
    currentDocChanged = pyqtSignal(object)
    runDocChanged = pyqtSignal(object)
    docCompiled = pyqtSignal(object)
    findingSelected = pyqtSignal(object, int, str)  # Dokument, Quellzeile, Befundtext (Klick in der Liste)
    stockPreview = pyqtSignal(object)  # Dokument: Rohteil aus dem Text, Rest noch nicht neu berechnet
    presetsChanged = pyqtSignal()
    probeFinished = pyqtSignal(object, object)  # (Result | None, Fehlertext | None)
    toolDbChanged = pyqtSignal()
    holderDbChanged = pyqtSignal()
    clampChanged = pyqtSignal()   # Aufspannung/Spannmittel geändert
    clampProbed = pyqtSignal()    # Lage des Spannmittels angetastet und eingetragen
    prefsChanged = pyqtSignal()
    fixtureChanged = pyqtSignal()  # Werkzeugdaten von außen geändert (Werkzeugvermessung)

    def __init__(self, backend, ini_path=None, dark=False):
        super().__init__()
        self.backend = backend
        self.ini_path = ini_path
        self.palette = theme.DARK if dark else theme.LIGHT
        st = backend.poll()
        self.axes = st.axes
        ini_dir = os.path.dirname(os.path.abspath(ini_path)) if ini_path else os.getcwd()

        def ini(sec, key, default=None):
            return backend.ini_value(sec, key, default)

        prefix = ini("DISPLAY", "PROGRAM_PREFIX", None)
        self.program_dir = os.path.abspath(os.path.join(ini_dir, os.path.expanduser(prefix))) if prefix else \
            os.path.join(CYCLO_ROOT, "examples")
        if not os.path.isdir(self.program_dir):
            self.program_dir = os.path.join(CYCLO_ROOT, "examples")
        # Ablagen in "Dateien": Programme, [CYCLO_FILES] ROOT = Name | Pfad (mehrfach), Beispiele
        self.file_roots = [(_t("Programme"), self.program_dir)]
        for entry in backend.ini_values("CYCLO_FILES", "ROOT"):
            name, _, path = entry.partition("|")
            if not path:
                name, path = os.path.basename(entry.rstrip("/")) or entry, entry
            path = os.path.abspath(os.path.join(ini_dir, os.path.expanduser(path.strip())))
            self.file_roots.append((name.strip(), path))
        examples = os.path.join(CYCLO_ROOT, "examples")
        if str(ini("CYCLO_FILES", "EXAMPLES", "1")).strip().lower() not in ("0", "nein", "no", "false") and \
                all(os.path.abspath(p) != os.path.abspath(examples) for _, p in self.file_roots):
            self.file_roots.append((_t("Beispiele"), examples))
        # Höchstdrehzahl für die Schnittdatenberechnung: [CYCLO] SPINDLE_MAX, sonst [SPINDLE_0] MAX_FORWARD_VELOCITY
        from .. import cutdata as _cd

        try:
            _cd.MACHINE_NMAX = float(ini("CYCLO", "SPINDLE_MAX", "") or ini("SPINDLE_0", "MAX_FORWARD_VELOCITY", "")
                                     or 0) or None
        except (TypeError, ValueError):
            _cd.MACHINE_NMAX = None
        # Rückzugspunkte G28/G30, die Cyclo während des Laufs mitbekommt (LinuxCNC schreibt die .var erst beim Beenden)
        self.home_store = os.path.join(ini_dir, "rueckzugspunkte.json")
        try:
            with open(self.home_store, encoding="utf-8") as f:
                self._home_live = json.load(f)
        except (OSError, ValueError):
            self._home_live = {}
        self._home_mdi_pending = False
        self._home_run = None
        # Zyklus 2225 BESCHRIFTEN: Zählerstand je Programm, weitergezählt erst nach fertiger Beschriftung
        self.label_store = os.path.join(ini_dir, "beschriften_zaehler.json")
        try:
            with open(self.label_store, encoding="utf-8") as f:
                self._labels = json.load(f)
        except (OSError, ValueError):
            self._labels = {}
        _orig_mdi = backend.mdi

        def _mdi_spy(lines, *a, **k):
            for ln in lines:
                m = self._HOME_SET_RX.search(str(ln).split(";")[0].split("(")[0])
                if m:
                    self._home_mdi_pending = True
                    self._home_mdi_last = int(m.group(1))
            return _orig_mdi(lines, *a, **k)

        backend.mdi = _mdi_spy
        pf = ini("RS274NGC", "PARAMETER_FILE", "") or ""
        self.param_file = (pf if os.path.isabs(pf) else os.path.join(os.path.dirname(ini_path), pf)) if pf and ini_path else ""
        sp = ini("RS274NGC", "SUBROUTINE_PATH", "") or ""
        self.subpath = [NGC_DIR] + [os.path.abspath(os.path.join(ini_dir, p)) for p in sp.split(":") if p]
        m129 = ini("CYCLO", "M129", "M429")
        remaps = " ".join(backend.ini_values("RS274NGC", "REMAP")).upper().split()
        self.cfg = TranslatorConfig(m128=ini("CYCLO", "M128", "M428"), m129=m129,
                                    rotary_axes="".join(a for a in self.axes if a in "ABC") or "B",
                                    tcp_off_at_start=m129.upper() in remaps and
                                    str(ini("CYCLO", "TCP_OFF_AT_START", "1")).strip() not in ("0", "nein", "no"))
        from .keys import ACTIONS
        self.key_overrides = {a: v for a in ACTIONS
                              if (v := ini("CYCLO_KEYS", a.replace(" ", "_"), None) or ini("CYCLO_KEYS", a, None))}
        from .matrixkbd import DEFAULT_MAP

        self.ini_value = ini
        self.matrix_device = os.environ.get("CYCLO_KEYBOARD") or ini("CYCLO_KEYBOARD", "DEVICE", "auto")
        self.matrix_map = {k: v for k in DEFAULT_MAP if (v := ini("CYCLO_KEYBOARD", k, None)) is not None}
        from ..machines import MACHINES

        model = os.environ.get("CYCLO_MACHINE") or ini("CYCLO", "MACHINE_MODEL", None if ini_path else "xyzb")
        self.machine = MACHINES[model]() if model in MACHINES else None
        self.machine_model = model if model in MACHINES else None
        # Eigene Seiten unter Status ([CYCLO_PAGES] PAGE = datei.py, mehrfach; zum Testen auch CYCLO_PAGES=a.py:b.py)
        self.ini_dir = ini_dir
        self.page_files = list(backend.ini_values("CYCLO_PAGES", "PAGE")) + \
            [p for p in os.environ.get("CYCLO_PAGES", "").split(":") if p]
        self.page_hal_name = ini("CYCLO_PAGES", "HAL_NAME", "cyclo")
        self.pages = None
        self.work_dir = os.path.expanduser(ini("CYCLO", "WORK_DIR", "~/.lcnc-cyclo"))
        from ..filestore import FileStore

        self.filestore = FileStore(self.work_dir)
        os.makedirs(os.path.join(self.work_dir, "ngc"), exist_ok=True)
        self.jog_speed = float(ini("DISPLAY", "DEFAULT_LINEAR_VELOCITY", 16.6)) * 60
        # Eilgang für die Zeitberechnung im Programm-Test (mm/min)
        self.rapid_mm_min = float(ini("TRAJ", "MAX_LINEAR_VELOCITY", 166.7)) * 60
        self.prog_cursor_gline = None
        self.manual_speed = 1000.0
        self.jog_step = 0.0
        self.single_block = False
        self.mode = "start"
        self.app_key = ""
        self.docs: list[ProgramDoc] = []
        self.tool_names = {}
        self.tools = {}          # Platz (= LinuxCNC-T) -> Daten: Simulation, Bahn, Prüfungen
        self.tools_db = {}       # Werkzeugnummer -> Daten: Übersetzer/Zyklen
        self.current_doc: ProgramDoc | None = None
        self.run_doc: ProgramDoc | None = None
        self.mdi_doc = self._load_or_create(os.path.join(self.work_dir, "$mdi.h"), "0 BEGIN PGM $MDI MM\n1 L Z+50 R0 FMAX\n2 END PGM $MDI MM\n")
        self.mdi_dialog = self.mdi_doc
        self.mdi_gcode = self._load_or_create(os.path.join(self.work_dir, "$mdi.ngc"),
                                              _t("(MDI: Satz mit NC-Start ausfuehren)\nG54\nG0 G53 Z0\nG28.1\n"))
        from ..presets import PresetTable

        self.presets = PresetTable(os.path.join(self.work_dir, "preset_doc.json"))
        try:
            self.presets.load_offsets(backend.coord_offsets())
        except Exception as e:  # Parameterdatei fehlerhaft: Tabelle bleibt leer, Status füllt die aktive Zeile
            self.notify("error", _t('Bezugspunkte nicht gelesen: {0}').format(e))
        self._open_tooldb(ini)
        self._check_sig = self.check_signature()
        self.prefsChanged.connect(self.recheck)
        self.prefsChanged.connect(self.apply_clamp)
        self.holderDbChanged.connect(lambda: self.recheck(force=True))
        self._last_line = -2
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(50)
        self.notifier = None

    # ---------------------------------------------------------------- Status
    def _poll(self):
        st = self.backend.poll()
        for m in self.backend.messages():
            if self._label_done(m.text):
                continue
            self.notify(m.kind, m.text)
            if m.kind == "error" and getattr(self, "_probe", None):
                self._probe.fail(m.text)
        if st.connected and self.presets.update_active(st.g5x_index, st.g5x_offset, st.rotation_xy):
            self.presetsChanged.emit()
        self._scan_step(st)
        self._probe_wait_step(st)
        self._probe_step(st)
        self._auto_g43(st)
        self._home_track(st)
        self._spindle_inhibit_step(st)
        if getattr(self, "presetter", None) is not None and time.monotonic() >= self._presetter_next:
            self._presetter_next = time.monotonic() + 2.0
            from .. import prefs

            # Ordner nur bei „automatisch“ durchsehen; sonst nur M100 (Auslösedatei) bzw. eine Übernahme,
            # die nach „Messwerte einlesen“ noch auf den Stillstand wartet
            if (prefs.get("presetter_auto") or self.presetter.trigger_pending()
                    or getattr(self, "_presetter_waiting", False)):
                self.presetter_check(st)
            self._presetter_remote_step(st)
        self.stateChanged.emit(st)

    def _spindle_inhibit_step(self, st):
        """Meldung, wenn die Spindel EIN soll, LinuxCNC sie aber sperrt (spindle.0.inhibit), z. B. weil
        der Taster eingewechselt ist (Tastersperre in der HAL). Sonst steht die Spindel ohne Hinweis."""
        now = time.monotonic()
        if now < getattr(self, "_inhibit_next", 0.0):
            return
        self._inhibit_next = now + 0.5
        on = bool(self.backend.hal_value("spindle.0.on"))
        blocked = on and bool(self.backend.hal_value("spindle.0.inhibit"))
        if blocked and not getattr(self, "_inhibit_shown", False):
            if st.tool and st.tool == self.probe_number():
                self.notify("error", _t("Spindel gesperrt: Taster T{0} ist eingewechselt. Erst ein anderes Werkzeug "
                                        "einwechseln (oder M61 Q0), dann M3.").format(st.tool))
            else:
                self.notify("error", _t("Spindel gesperrt (spindle.0.inhibit) – sie dreht nicht, obwohl sie "
                                        "eingeschaltet ist."))
        self._inhibit_shown = blocked

    def _auto_g43(self, st):
        """Einstellung "auto_g43": im Handbetrieb Längenkorrektur des eingewechselten Werkzeugs einschalten.
        Je Werkzeug/Länge nur ein Versuch, damit bei einem Fehler keine Schleife entsteht."""
        from .. import prefs

        if not prefs.get("auto_g43"):
            return
        if not (st.connected and st.machine_on and st.interp == "idle" and self.mode == "manual"):
            return
        if getattr(self, "_probe", None) or self.backend.mdi_busy():
            return
        need, L = self._tool_length_missing(st)
        key = (st.tool, L)
        if not need or getattr(self, "_g43_tried", None) == key:
            return
        self._g43_tried = key
        self.backend.mdi(["G43"])
        self.notify("info", _t("Werkzeuglängenkorrektur für T{0} eingeschaltet (G43, L={1:g})").format(st.tool, L))

    # ---------------------------------------------------------------- Bezugspunkte
    def _mdi_ok(self) -> bool:
        st = self.backend.poll()
        if not st.machine_on:
            self.notify("error", _t("Maschine einschalten, um Bezugspunkte zu ändern"))
            return False
        if st.interp != "idle":
            self.notify("error", _t("Steuerung arbeitet – Bezugspunkte erst nach Programmende ändern"))
            return False
        return True

    def activate_preset(self, nr: int) -> bool:
        from ..presets import code

        if not self._mdi_ok():
            return False
        self.backend.mdi([code(nr)])
        self.notify("info", _t('Bezugspunkt {0} ({1}) aktiviert').format(nr, code(nr)))
        return True

    def write_preset(self, nr: int, values: dict, rot=None) -> bool:
        """Werte einer Zeile der Bezugspunkttabelle schreiben (G10 L2)."""
        from ..presets import AXES

        if not self._mdi_ok():
            return False
        self.backend.mdi([self.presets.g10(nr, values, rot)])
        row = self.presets.rows[nr]
        for a, v in values.items():
            row.values[AXES.index(a)] = v
        if rot is not None:
            row.rot = rot
        self.presetsChanged.emit()
        return True

    def set_datum(self, values: dict, nr=None) -> bool:
        """Bezugspunkt setzen: aktuelle Position erhält die Werte (G10 L20) im aktiven oder Bezugspunkt nr."""
        from ..presets import AXES, code

        if not self._mdi_ok():
            return False
        st = self.backend.poll()
        target = st.g5x_index - 1 if nr is None else nr
        lines = [self.presets.set_datum(values, nr)]
        tl = st.tool_length
        if "Z" in values:
            # Z bezieht sich immer auf die Werkzeugspitze (wie an der TNC). LinuxCNC rechnet bei G10 L20
            # mit der aktiven Längenkorrektur – ist sie aus (G49, z. B. nach dem Einschalten), würde die
            # Spindelnase zum Nullpunkt. Deshalb vorher G43 für das eingewechselte Werkzeug.
            need, tl = self._tool_length_missing(st)
            if need:
                lines.insert(0, "G43")
                self.notify("info", _t("Werkzeuglängenkorrektur für T{0} eingeschaltet (G43, L={1:g})").format(st.tool, tl))
        self.backend.mdi(lines)
        if target != st.g5x_index - 1:  # nicht aktive Zeile: Status liefert sie nicht, selbst nachrechnen
            row = self.presets.rows[target]
            for a, v in values.items():
                i = AXES.index(a)
                row.values[i] = st.machine[i] - v - (tl if a == "Z" else 0.0)
        self.presetsChanged.emit()
        self.notify("info", _t("Bezugspunkt {} ({}) gesetzt: {}").format(
            target, code(target), " ".join(f"{a}={v:g}" for a, v in values.items())))
        return True

    def _tool_length_missing(self, st) -> tuple[bool, float]:
        """(Längenkorrektur fehlt?, Länge des eingewechselten Werkzeugs). Fehlt, wenn ein Werkzeug mit
        Länge in der Spindel ist, die aktive Korrektur aber nicht dazu passt (G49 oder anderes H)."""
        if st.tool <= 0:
            return False, st.tool_length
        d = self.tools.get(st.tool) or {}
        try:
            L = float(d.get("L") or 0.0)
        except (TypeError, ValueError):
            return False, st.tool_length
        return abs(st.tool_length - L) > 1e-4, L

    def run_gcode_mdi(self, text: str) -> bool:
        """Direkter LinuxCNC-G-Code aus der MDI-Zeile (mehrere Sätze mit ';' getrennt)."""
        st = self.backend.poll()
        if not st.machine_on:
            self.notify("error", _t("Maschine nicht eingeschaltet"))
            return False
        lines = [ln.strip() for ln in text.split(";") if ln.strip()]
        if lines:
            self.backend.mdi(lines)
        return True

    def notify(self, kind, text):
        if self.notifier:
            self.notifier(kind, text)

    def set_mode(self, mode):
        self.mode = mode
        self.modeChanged.emit(mode)

    # ---------------------------------------------------------------- Dokumente
    def _load_or_create(self, path, default):
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write(default)
        return self.load_doc(path, register=False)

    def load_doc(self, path, register=True) -> ProgramDoc:
        if register:
            try:
                self.filestore.touch(path)
            except OSError:
                pass
        for d in self.docs:
            if os.path.abspath(d.path) == os.path.abspath(path):
                return d
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        kind = "ngc" if path.lower().endswith((".ngc", ".nc")) else "h"
        doc = ProgramDoc(path, text, kind)
        self.compile(doc)
        if register:
            self.docs.append(doc)
            self.docsChanged.emit()
        return doc

    def _open_tooldb(self, ini):
        from ..tooldb import ToolDB

        base = os.path.dirname(self.ini_path) if self.ini_path else self.work_dir
        p = ini("CYCLO", "TOOL_DB", "werkzeuge.json")
        path = p if os.path.isabs(os.path.expanduser(p)) else os.path.join(base, p)
        if not self.ini_path:   # Simulation ohne LinuxCNC: Datenbank im Arbeitsordner
            path = os.path.join(self.work_dir, "werkzeuge.json")
        try:
            pockets = int(ini("CYCLO", "POCKETS", 99))
        except (TypeError, ValueError):
            pockets = 99
        fresh = not os.path.exists(os.path.expanduser(path))
        self.tooldb = ToolDB.open(os.path.expanduser(path), self.backend.tool_table_path(), pockets)
        if fresh and self.tooldb.tools:
            try:
                self.tooldb.save()
            except OSError:
                pass
        from ..cutdata import CutData

        cp = ini("CYCLO", "CUT_DATA", "schnittdaten.json") or "schnittdaten.json"
        cp = os.path.expanduser(cp)
        if not os.path.isabs(cp):
            cp = os.path.join(os.path.dirname(os.path.abspath(os.path.expanduser(path))), cp)
        try:
            self.cutdata = CutData.open(cp)
        except (OSError, ValueError) as e:
            self.notify("error", _t("Schnittdaten nicht lesbar: {0}").format(e))
            self.cutdata = CutData(cp)
        from ..kincalib import Fixture

        self.fixture_path = os.path.join(os.path.dirname(os.path.abspath(os.path.expanduser(path))),
                                         "kalibrieraufbau.json")
        try:
            self.fixture = Fixture.load(self.fixture_path)
        except (OSError, ValueError, TypeError):
            self.fixture = Fixture()
        from ..holderdb import HolderDB, HolderDBError

        hp = os.path.expanduser(ini("CYCLO", "HOLDER_DB", "halter.json") or "halter.json")
        if not os.path.isabs(hp):
            hp = os.path.join(os.path.dirname(os.path.abspath(os.path.expanduser(path))), hp)
        try:
            self.holderdb = HolderDB.open(hp)
        except HolderDBError as e:
            self.notify("error", _t("Halterdatenbank nicht lesbar: {0}").format(e))
            self.holderdb = HolderDB(hp)
        from ..fixturedb import FixtureDB, FixtureDBError

        fp = os.path.expanduser(ini("CYCLO", "FIXTURE_DB", "spannmittel.json") or "spannmittel.json")
        if not os.path.isabs(fp):
            fp = os.path.join(os.path.dirname(os.path.abspath(os.path.expanduser(path))), fp)
        try:
            self.clampdb = FixtureDB.open(fp)
        except FixtureDBError as e:
            self.notify("error", _t("Spannmittel-Datenbank nicht lesbar: {0}").format(e))
            self.clampdb = FixtureDB(fp)
        self.apply_clamp(recheck=False)
        self.apply_tooldb(save=False)
        self._open_presetter(ini, base)

    # ---------------------------------------------------------------- Werkzeugvermessung
    def _open_presetter(self, ini, base):
        from ..presetter import PresetterWatch

        self.tooldb_dirty = False
        self._presetter_next = 0.0
        self._presetter_waiting = False
        d = (ini("CYCLO", "PRESETTER_DIR", "Werkzeugvermessung") or "").strip()
        if not self.ini_path:
            d = os.path.join(self.work_dir, "Werkzeugvermessung")
        if not d or d.lower() in ("0", "aus", "off", "no"):
            self.presetter = None
            return
        d = os.path.expanduser(d)
        if not os.path.isabs(d):
            d = os.path.join(base, d)
        self.presetter = PresetterWatch(d, os.path.join(self.work_dir, "werkzeugvermessung.json"))
        self.presetter.ensure()
        ex = ini("CYCLO", "PRESETTER_EXCLUDE", "") or ""
        self.presetter_exclude = {self.probe_number()} | {int(x) for x in re.findall(r"\d+", ex)}
        self.presetter_reset = str(ini("CYCLO", "PRESETTER_RESET_CORR", "1")).strip() not in ("0", "no", "nein")

    def presetter_check(self, st=None, force=False):
        """Ordner Werkzeugvermessung prüfen und neue Messwerte übernehmen (nur wenn die Steuerung steht)."""
        from ..presetter import PresetterError, apply, new_records, parse_zoller

        w = getattr(self, "presetter", None)
        if w is None:
            if force:
                self.notify("error", _t("Werkzeugvermessung ist ausgeschaltet ([CYCLO] PRESETTER_DIR)"))
            return 0
        if w.triggered():
            force = True
            if self.presetter_remote_sync(force=True):   # erst vom Server holen, danach einlesen
                return 0
        files = w.pending()
        if not files:
            if force:
                self.notify("info", _t("Werkzeugvermessung: keine neuen Messdaten in {0}").format(w.folder))
            return 0
        st = st or self.backend.poll()
        busy = st.interp != "idle" or self.probe_busy() or getattr(self, "_scan", None)
        if busy or self.tooldb_dirty:
            if not self._presetter_waiting:
                self.notify("info", _t("Neue Messdaten vom Voreinstellgerät – werden übernommen, sobald die "
                                       "Steuerung steht und die Werkzeugverwaltung gespeichert ist"))
            self._presetter_waiting = True
            return 0
        self._presetter_waiting = False
        parsed = []
        for f in files:
            try:
                parsed.append((f, parse_zoller(f)))
            except PresetterError as e:
                self.notify("error", _t("Werkzeugvermessung {0}: {1}").format(os.path.basename(f), e))
                w.done(f, False)
        if not parsed:
            return 0
        info = None
        new = new_records(self.tooldb, [r for _f, recs in parsed for r in recs], self.presetter_exclude)
        ask = getattr(self, "presetter_ask", None)
        if new and ask is not None:
            keys = {self._presetter_key(f) for f, _r in parsed}
            postponed = getattr(self, "_presetter_postponed", set())
            if getattr(self, "_presetter_asking", False) or (not force and keys <= postponed):
                return 0
            self._presetter_asking = True
            try:
                info = ask(new)
            finally:
                self._presetter_asking = False
            if info is None:                       # „Später“: erst nach M100 oder Änderung wieder fragen
                self._presetter_postponed = postponed | keys
                self.notify("info", _t("Neue Werkzeuge vom Voreinstellgerät noch nicht übernommen – "
                                       "M100 oder „Messwerte einlesen“ fragt erneut"))
                return 0
        msgs, n = [], 0
        for f, recs in parsed:
            msgs += apply(self.tooldb, recs, self.presetter_exclude, self.presetter_reset, info)
            n += len(recs)
            w.done(f, True)
        if n:
            try:
                self.apply_tooldb(save=True)
            except OSError as e:
                self.notify("error", _t("Werkzeugdaten nicht gespeichert: {0}").format(e))
            self.toolDbChanged.emit()
            for m in msgs:
                self.notify("info", _t("Werkzeugvermessung: ") + m)
            cur = self.tooldb.pockets.get(st.tool)
            if cur is not None and any(r.startswith(f"T{cur} ") for r in msgs):
                self.notify("info", _t("Das eingewechselte Werkzeug wurde neu vermessen – Korrektur mit G43 neu aktivieren"))
        return n

    def presetter_read_now(self):
        """Softkey „Messwerte einlesen“ (wie M100): Server abfragen, falls eingerichtet, sonst Ordner."""
        if not self.presetter_remote_sync(force=True):
            self.presetter_check(force=True)

    @staticmethod
    def _presetter_key(path):
        try:
            st = os.stat(path)
            return (path, st.st_size, st.st_mtime)
        except OSError:
            return (path, 0, 0)

    # Werkzeugvermessung vom Server (Tauschlaufwerk) ------------------------------
    def presetter_remote(self):
        """``netshare.RemoteInbox`` für den Zoller-Ordner auf dem Server, oder None."""
        from .. import netshare, prefs

        w = getattr(self, "presetter", None)
        if w is None:
            return None
        share = self.share()
        folder = str(prefs.get("share_presetter") or "").strip() or \
            str(self.backend.ini_value("CYCLO", "SHARE_PRESETTER", "") or "").strip()
        if not share.host or not folder:
            return None
        return netshare.RemoteInbox(netshare.Client(share), folder, w.folder,
                                    os.path.join(self.work_dir, "werkzeugvermessung_server.json"),
                                    move=bool(prefs.get("share_presetter_move")))

    def _presetter_remote_step(self, st):
        from .. import prefs

        # nicht, während sich etwas bewegt (auch Tippen): ssh/sftp starten belastet den kleinen Rechner
        self._remote_busy = (st.interp != "idle" or self.probe_busy() or bool(getattr(self, "_scan", None))
                             or abs(getattr(st, "feed_rate", 0.0) or 0.0) > 1.0)
        if not prefs.get("presetter_auto"):
            return                                   # nur auf Knopfdruck („Messwerte einlesen“, M100)
        if time.monotonic() < getattr(self, "_remote_next", 0.0):
            return
        try:
            every = max(5, int(prefs.get("share_presetter_interval") or 30))
        except (TypeError, ValueError):
            every = 30
        self._remote_next = time.monotonic() + every
        if not self._remote_busy:
            self.presetter_remote_sync()

    def presetter_remote_sync(self, force=False) -> bool:
        """Zoller-Ordner auf dem Server im Hintergrund abholen. True, wenn eine Abfrage gestartet wurde."""
        from .sharews import _Job

        inbox = self.presetter_remote()
        if inbox is None or getattr(self, "_remote_job", None) is not None:
            return False
        if force and getattr(self, "_remote_busy", False):
            self.notify("info", _t("Werkzeugvermessung: Server erst im Stillstand abfragen"))
            return False
        job = self._remote_job = _Job()

        def done(paths, err):
            self._remote_job = None
            if err:
                if force or not getattr(self, "_remote_err", None):
                    self.notify("error", _t("Werkzeugvermessung vom Server: {0}").format(err))
                self._remote_err = err
            else:
                if getattr(self, "_remote_err", None):
                    self.notify("info", _t("Werkzeugvermessung: Server wieder erreichbar"))
                self._remote_err = None
            if paths or force:
                self.presetter_check(force=force)
        job.done.connect(done)
        job.start(lambda: inbox.sync(busy=lambda: getattr(self, "_remote_busy", False)))
        return True

    def save_fixture(self):
        try:
            self.fixture.save(self.fixture_path)
        except OSError as e:
            self.notify("error", _t("Kalibrieraufbau nicht gespeichert: {0}").format(e))
        self.fixtureChanged.emit()

    def tool_label(self, pocket: int) -> str:
        """Anzeige zum LinuxCNC-Werkzeug (= Platz): Werkzeugnummer und Name aus der Datenbank."""
        t = self.tooldb.pockets.get(pocket) if pocket else None
        if t is None:
            return f"T{pocket}"
        name = self.tooldb.tools.get(t, {}).get("NAME", "")
        return f"T{t}" + (f" {name}" if name else "") + (f" (P{pocket})" if pocket != t else "")

    def apply_tooldb(self, save=True):
        """Datenbank speichern, LinuxCNC-Tabelle erzeugen und Programme neu übersetzen."""
        db = self.tooldb
        if save:
            db.save()
            tbl = self.backend.tool_table_path()
            if tbl and type(self.backend).__name__ != "MockBackend":
                db.write_lcnc(tbl)
                self.backend.reload_tool_table()
        # ohne Datenbank (leer): Werkzeugnummer = LinuxCNC-Nummer wie bisher
        self.cfg.tool_db = db if db.tools else None
        self.cfg.tool_pockets = db.pocket_map() if db.tools else None
        self.set_tools(db.by_pocket(), db.names(), db.by_number())

    def set_tools(self, tools: dict, names: dict, by_number: dict | None = None):
        """Werkzeugdaten aus der Tabelle übernehmen und offene Programme neu berechnen."""
        self.tools, self.tool_names = tools, names
        self.tools_db = by_number if by_number is not None else tools
        for d in self._open_docs():
            self.compile(d)

    def _open_docs(self):
        return self.docs + [self.mdi_doc] + ([self.run_doc] if self.run_doc and self.run_doc not in self.docs else [])

    def check_signature(self):
        return tuple(bool(prefs.enabled(k)) for k in ("machine_3d", "check_collision", "check_limits", "check_rapid",
                                                       "check_below", "check_holder"))

    def recheck(self, force=False):
        """Prüfumfang oder Halter geändert: offene Programme neu prüfen (Befunde, Simulation)."""
        sig = self.check_signature()
        if not force and sig == getattr(self, "_check_sig", None):
            return
        self._check_sig = sig
        for d in self._open_docs():
            if getattr(d, "trace", None) is not None or getattr(d, "result", None) is not None:
                self.compile(d, force=True)

    def apply_clamp(self, recheck=True):
        """Aufspannung (Tabellen → Spannmittel) ans Maschinenmodell hängen: Simulation, Kollision, Lage
        des Rohteils im Programmieren."""
        import json as _json

        from ..fixturedb import placement

        db = getattr(self, "clampdb", None)
        m = self.machine
        pl = placement(db, m) if db is not None and m is not None and prefs.enabled("machine_3d") else None
        if m is not None:
            m.fixture = pl
        sig = ""
        if pl is not None:
            fx = db.fixtures.get(db.setup.get("FIXTURE"), {})
            sig = _json.dumps([db.setup, fx.get("MAX_OPEN"), len(fx.get("BASE") or []),
                               [(j.get("ID"), len(j.get("FIXED") or []), len(j.get("LOOSE") or []), j.get("STEP"))
                                for j in fx.get("JAWSETS", [])]], sort_keys=True, default=str)
        changed = sig != getattr(self, "_clamp_sig", "")
        self._clamp_sig = sig
        if changed and recheck:
            self.recheck(force=True)
            self.clampChanged.emit()

    def holder_stack(self, d: dict, check=True):
        """Halterkontur (z0, z1, r0, r1 ab Bezugslinie) für Werkzeugdaten mit HOLDER – oder None.
        check=True: nur, wenn die Halterprüfung eingeschaltet ist."""
        db = getattr(self, "holderdb", None)
        hid = (d or {}).get("HOLDER")
        if db is None or not hid or hid not in db.holders or (check and not prefs.enabled("check_holder")):
            return None
        st = db.stack(db.holders[hid])
        return [(s["z0"], s["z1"], s["r0"], s["r1"]) for s in st] or None

    def startup_program(self) -> str | None:
        """[DISPLAY] OPEN_FILE (wie bei Axis): Beispielteil der Simulationsmaschine beim Start öffnen.

        Relativ zur INI. Die Datei wird einmalig in den Arbeitsordner (``beispiele/``) kopiert und dort
        geöffnet, damit Änderungen nicht im Repo landen und ``git pull`` nichts überschreibt."""
        import shutil

        if not self.ini_path:
            return None
        rel = str(self.ini_value("DISPLAY", "OPEN_FILE", "") or "").strip()
        if not rel:
            return None
        src = os.path.normpath(os.path.join(self.ini_dir, os.path.expanduser(rel)))
        if not os.path.isfile(src):
            self.notify("error", _t('Startprogramm nicht gefunden: {0}').format(src))
            return None
        dst_dir = os.path.join(self.work_dir, "beispiele")
        dst = os.path.join(dst_dir, os.path.basename(src))
        try:
            if not os.path.exists(dst):
                os.makedirs(dst_dir, exist_ok=True)
                shutil.copyfile(src, dst)
        except OSError:
            return src
        return dst

    def open_in_editor(self, path):
        doc = self.load_doc(path)
        self.set_current_doc(doc)
        self.set_mode("program")

    def set_current_doc(self, doc):
        self.current_doc = doc
        self.currentDocChanged.emit(doc)

    def new_doc(self):
        name, ok = QInputDialog.getText(None, _t("Neue Datei"), _t("Programmname (Dialog .h oder G-Code .ngc):"),
                                        text="NEU.h")
        if not ok or not name.strip():
            return
        name = name.strip()
        if not name.lower().endswith((".h", ".ngc", ".nc")):
            name += ".h"
        path = os.path.join(self.program_dir, name)
        if os.path.exists(path):
            QMessageBox.warning(None, _t("Neue Datei"), _t("Datei existiert bereits."))
            return
        base = os.path.splitext(name)[0].upper()
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_program(base) if name.lower().endswith(".h") else "G17 G21 G90\nM2\n")
        self.open_in_editor(path)

    def close_doc(self, doc):
        if doc in self.docs:
            self.docs.remove(doc)
            if self.current_doc is doc:
                self.set_current_doc(self.docs[-1] if self.docs else None)
            self.docsChanged.emit()

    def save_doc(self, doc):
        if doc is None:
            return
        with open(doc.path, "w", encoding="utf-8") as f:
            f.write(doc.text)
        doc.modified = False
        self.docsChanged.emit()
        self.notify("info", _t("{0} gespeichert").format(os.path.basename(doc.path)))

    def update_text(self, doc, text, defer=False):
        """Programmtext übernehmen. defer: nur das Rohteil nachführen, Übersetzung und Bahn erst
        mit compile() (Dialog-Editor wieder ein, „Neu berechnen“, NC-Start)."""
        if doc is None or doc.text == text:
            return
        doc.text = text
        doc.modified = True
        if defer and doc.kind == "h":
            doc.stale = True
            from ..dialog.translator import preview_stock

            st = preview_stock(text)
            if st is not None and doc.result is not None:
                try:
                    doc.result.stock = st
                except Exception:
                    pass
            self.stockPreview.emit(doc)
        else:
            self.compile(doc)
        self.docsChanged.emit()

    # Werkzeugfelder ohne Einfluss auf G-Code und Bahn: Änderungen daran lösen kein Neuübersetzen aus
    _TOOL_IGNORE = {"DOC", "MFR", "ORDER", "TMAT", "PRESETS"}

    @classmethod
    def _tool_sig(cls, d) -> tuple:
        return tuple(sorted((k, repr(v)) for k, v in (d or {}).items() if k not in cls._TOOL_IGNORE))

    def _compile_key(self, doc):
        """Alles, wovon das Ergebnis abhängt. Werkzeuge nur, soweit das Programm sie benutzt –
        hatte der letzte Lauf Fehler oder keine Bahn, zählen alle (z. B. Werkzeug neu zugeordnet)."""
        used = getattr(doc, "_tools_used", None)
        db = self.tools_db or {}
        pockets = self.tools or {}
        if used is None:
            tools_db = tuple(sorted((k, self._tool_sig(v)) for k, v in db.items()))
            tools_p = tuple(sorted((k, self._tool_sig(v)) for k, v in pockets.items()))
        else:
            tools_db = tuple((k, self._tool_sig(db.get(k))) for k in sorted(used[0]))
            tools_p = tuple((k, self._tool_sig(pockets.get(k))) for k in sorted(used[1]))
        pmap = self.cfg.tool_pockets
        cfg = tuple(sorted((k, v) for k, v in vars(self.cfg).items()
                           if k != "counter" and isinstance(v, (bool, int, float, str, type(None)))))
        return (doc.kind, doc.path, doc.text, cfg, tools_db, tools_p,
                tuple(sorted((self.tool_names or {}).items(), key=lambda kv: str(kv[0]))),
                tuple(sorted(pmap.items())) if isinstance(pmap, dict) else repr(pmap),
                self._machine_sig(), self.current_datum(None) if self.machine is not None else None,
                self._called_files(doc), tuple(sorted(self._home_params().items())),
                (prefs.enabled("check_limits"), prefs.enabled("check_collision")), self._label_sig(doc))

    _HOME_SET_RX = re.compile(r"\bG\s*0*(28|30)\.1\b", re.I)

    def _home_track(self, st):
        """Rückzugspunkte mitschreiben: nach MDI G28.1/G30.1 die Maschinenposition, nach einem
        vollständig gelaufenen Programm die Werte, die es laut Bahnberechnung gesetzt hat."""
        if self._home_mdi_pending and st.interp == "idle" and not self.backend.mdi_busy():
            self._home_mdi_pending = False
            base = 5161 if self._home_mdi_kind() == 28 else 5181
            self._home_save({base + k: float(st.machine[k]) for k in range(6)})
        run = self._home_run
        if run is not None:
            if st.interp != "idle":
                run["started"] = True
            elif run["started"]:
                self._home_run = None
                if not run["aborted"] and run["values"]:
                    self._home_save(run["values"])

    def _label_done(self, text: str) -> bool:
        """Meldung „CYCLO-ZAEHLER Start Nummer Schritt“ nach einer fertigen Beschriftung (2225):
        Zähler des laufenden Programms auf die nächste Nummer setzen. -> True, wenn es diese Meldung war."""
        from ..dialog.engrave import COUNTER_TAG

        parts = (text or "").split()
        if len(parts) != 4 or parts[0] != COUNTER_TAG:
            return False
        doc = getattr(self, "run_doc", None)
        if doc is None:
            return True
        try:
            start, n, step = (int(v) for v in parts[1:])
        except ValueError:
            return True
        import socket

        self._labels[doc.path] = {"start": start, "next": n + step, "host": socket.gethostname()}
        try:  # sofort und vollständig auf die Platte: nach Absturz/Stromausfall keine doppelte Nummer
            tmp = self.label_store + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._labels, f, indent=1)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.label_store)
        except OSError as e:
            self.notify("error", _t("Zählerstand nicht gespeichert ({0}) – nächste Nummer {1} von Hand prüfen")
                        .format(e, n + step))
            return True
        self.notify("info", _t("Beschriftung {0} fertig – nächste Nummer {1}").format(n, n + step))
        return True

    def _label_counter(self, doc):
        """Zählerstand des Programms für den Übersetzer. Stammt er von einem anderen Rechner (Datei
        mitkopiert), wird er als fremd markiert – der Übersetzer sperrt dann, statt Nummern doppelt zu vergeben."""
        import socket

        st = (getattr(self, "_labels", {}) or {}).get(doc.path)
        if not st:
            return None
        st = dict(st)
        host = st.get("host")
        if host and host != socket.gethostname():
            st["foreign"] = host
        return st

    def _label_sig(self, doc):
        """Wovon Zyklus 2225 abhängt: Zählerstand und Uhrzeit (Datums-Platzhalter)."""
        if doc.kind != "h" or "2225" not in doc.text:
            return None
        return (json.dumps(self._labels.get(doc.path), sort_keys=True), time.strftime("%Y%m%d%H%M"))

    def _home_mdi_kind(self) -> int:
        return getattr(self, "_home_mdi_last", 28)

    def _home_save(self, values: dict):
        vals = dict(self._home_live.get("values", {}))
        vals.update({str(k): v for k, v in values.items()})
        self._home_live = {"time": time.time(), "values": vals}
        try:
            with open(self.home_store, "w", encoding="utf-8") as f:
                json.dump(self._home_live, f, indent=1)
        except OSError:
            pass
        self.notify("info", _t("Rückzugspunkt gespeichert – die Simulation fährt G28/G30 jetzt dorthin"))
        for d in list(getattr(self, "docs", [])):  # Bahnen mit G28/G30 neu berechnen (Zwischenspeicher prüft selbst)
            if "G28" in d.text.upper() or "G30" in d.text.upper():
                try:
                    self.compile(d)
                except Exception:
                    pass

    def _home_params(self) -> dict:
        """G28/G30-Positionen (#5161…, #5181…, Maschinenkoordinaten) wie LinuxCNC sie gerade kennt:
        aus der Parameterdatei der INI ([RS274NGC] PARAMETER_FILE), überlagert von den Werten, die
        Cyclo seit dem letzten Schreiben dieser Datei mitbekommen hat (G28.1/G30.1)."""
        vals = self._home_params_file()
        live = getattr(self, "_home_live", {}) or {}
        try:
            ftime = os.stat(self.param_file).st_mtime if getattr(self, "param_file", "") else 0.0
        except OSError:
            ftime = 0.0
        if live.get("values") and float(live.get("time", 0)) > ftime:
            vals.update({int(k): float(v) for k, v in live["values"].items()})
        return vals

    def _home_params_file(self) -> dict:
        path = getattr(self, "param_file", "") or ""
        try:
            st = os.stat(path)
        except OSError:
            return {}
        key = (path, st.st_mtime_ns, st.st_size)
        if getattr(self, "_home_cache", (None,))[0] != key:
            vals = {}
            try:
                for ln in open(path, encoding="utf-8", errors="replace"):
                    f = ln.split()
                    if len(f) >= 2 and f[0].isdigit() and (5161 <= int(f[0]) <= 5166 or 5181 <= int(f[0]) <= 5186):
                        vals[int(f[0])] = float(f[1])
            except (OSError, ValueError):
                vals = {}
            self._home_cache = (key, vals)
        return dict(self._home_cache[1])

    def _machine_sig(self):
        m = self.machine
        if m is None:
            return None
        if getattr(self, "_msig", (None,))[0] is not m:
            self._msig = (m, repr(m))
        return self._msig[1] + getattr(self, "_clamp_sig", "")

    _CALL_RX = re.compile(r'CALL\s+PGM\s+("?)([^"\s;]+)\1|\bo<([^>]+)>\s*call', re.I)

    def _called_files(self, doc):
        """Stand (Größe, Änderungszeit) von aufgerufenen Programmen – ändern sie sich, gilt das Ergebnis nicht mehr."""
        out = []
        base = os.path.dirname(doc.path or "")
        for m in self._CALL_RX.finditer(doc.text or ""):
            name = m.group(2) or (m.group(3) + ".ngc")
            for d in [base] + list(self.subpath or []):
                p = name if os.path.isabs(name) else os.path.join(d, name)
                if os.path.isfile(p):
                    st = os.stat(p)
                    out.append((p, st.st_size, st.st_mtime_ns))
                    break
        return tuple(sorted(set(out)))

    def _with_sisters(self, numbers: set) -> set:
        """Schwesterwerkzeuge (RT-Verweise, gleicher Name) mitnehmen – ihre Standzeit entscheidet mit."""
        db = self.tools_db or {}
        out, todo = set(numbers), list(numbers)
        names = {str(db.get(n, {}).get("NAME", "")) for n in numbers} - {""}
        out |= {k for k, v in db.items() if str(v.get("NAME", "")) in names}
        todo = list(out)
        while todo:
            n = todo.pop()
            rt = (db.get(n) or {}).get("RT")
            for k, v in db.items():
                if (k not in out) and (k == rt or v.get("RT") == n):
                    out.add(k)
                    todo.append(k)
        return out

    def compile(self, doc, force=False):
        """Dialog übersetzen, G-Code-Datei schreiben und Bahn für die Simulation berechnen.
        Unverändert (gleicher Text, gleiche benutzte Werkzeugdaten) wird nichts neu berechnet."""
        doc.stale = False
        try:
            key = self._compile_key(doc)
        except Exception:
            key = None
        if not force and key is not None and getattr(doc, "_compile_key", None) == key \
                and getattr(doc, "trace", None) is not None:
            return
        if not force and self._cache_restore(doc):
            return
        self.cfg.tool_names = self.tool_names
        self.cfg.tools = self.tools_db
        self.cfg.counter = self._label_counter(doc)
        if doc.kind == "h":
            doc.result = Translator(self.cfg).translate_text(doc.text, os.path.basename(doc.path))
            gcode = doc.result.gcode
        else:
            doc.result = None
            gcode = doc.text
        base = os.path.splitext(os.path.basename(doc.path))[0]
        doc.gcode_path = os.path.join(self.work_dir, "ngc", base.replace("$", "_") + ".ngc")
        with open(doc.gcode_path, "w", encoding="utf-8") as f:
            f.write(gcode)
        stock = doc.result.stock if doc.result else None
        datum = self.current_datum(stock) if self.machine is not None else None
        doc.trace = Tracer(self.subpath, tool_lengths={t: d.get("L", 0.0) for t, d in self.tools.items()},
                           tool_radii={t: d.get("R", 0.0) for t, d in self.tools.items()},
                           orient=self.machine.orient if self.machine is not None else None,
                           work_offset=datum, params=self._home_params(),
                           tcp_codes=self._tcp_codes()).trace_text(gcode, doc.gcode_path)
        doc.trace_errors = list(doc.trace.errors)
        doc.findings = []
        doc.finding_pos = {}   # (Satz, Text) -> (G-Code-Zeile, Spitze x y z b) – zum Hinspringen in der Simulation
        lim_on, col_on = prefs.enabled("check_limits"), prefs.enabled("check_collision")
        if self.machine is not None and doc.trace.moves and (lim_on or col_on):
            from ..sim.machinecheck import check_program

            tools = {t: (dict(d, HOLDER_STACK=hs) if (hs := self.holder_stack(d, check=False)) else d)
                     for t, d in self.tools.items()} if col_on else self.tools
            for f in check_program(self.machine, doc.trace.moves, tools, datum, stock,
                                   check_limits=lim_on, check_collision=col_on):
                item = (doc.gcode_line_to_source(f.line), f.text)
                doc.findings.append(item)
                doc.finding_pos[item] = (f.line, f.pos)
        # benutzte Werkzeuge merken (DB-Nummern aus TOOL CALL, LinuxCNC-Plätze aus der Bahn)
        ok = doc.trace.moves and not doc.trace_errors and not (
            doc.result and any(getattr(m, "severity", "") == "error" for m in doc.result.messages))
        if ok:
            pockets = {mv.tool for mv in doc.trace.moves if mv.tool}
            numbers = set(getattr(doc.result, "tools_called", set()) or set()) if doc.result else set()
            if self.cfg.tool_pockets and not numbers:
                inv = {}
                for num, pk in self.cfg.tool_pockets.items():
                    inv.setdefault(pk, set()).add(num)
                numbers = set().union(*(inv.get(pk, {pk}) for pk in pockets)) if pockets else set()
            numbers = self._with_sisters(numbers or pockets)
            doc._tools_used = (numbers, pockets)
        else:
            doc._tools_used = None
        try:
            doc._compile_key = self._compile_key(doc)
        except Exception:
            doc._compile_key = None
        self._cache_save(doc)
        self.docCompiled.emit(doc)

    # ---------------------------------------------------------------- Zwischenspeicher auf der Platte
    def _cache_ids(self, doc):
        from .. import compilecache as cc

        sid = cc.source_id(doc.path, doc.kind, doc.text)
        return cc, sid

    def _cache_check(self, doc) -> str:
        from .. import compilecache as cc

        return cc.digest((cc.code_version(self.subpath or ()), self._compile_key(doc)))

    def _cache_save(self, doc):
        if not getattr(doc, "_compile_key", None):
            return
        try:
            cc, sid = self._cache_ids(doc)
            cc.store(sid, {"check": self._cache_check(doc), "tools_used": doc._tools_used, "result": doc.result,
                           "trace": doc.trace, "trace_errors": doc.trace_errors, "findings": doc.findings,
                           "finding_pos": getattr(doc, "finding_pos", {}),
                           "gcode": doc.result.gcode if doc.result else None})
        except Exception:
            pass

    def _cache_restore(self, doc) -> bool:
        """Ergebnis aus dem Zwischenspeicher übernehmen, wenn die Prüfsumme passt."""
        try:
            cc, sid = self._cache_ids(doc)
            entry = cc.load(sid)
            if not entry:
                return False
            saved_used = getattr(doc, "_tools_used", None)
            doc._tools_used = entry["tools_used"]
            if self._cache_check(doc) != entry["check"]:
                doc._tools_used = saved_used
                return False
        except Exception:
            return False
        doc.result, doc.trace = entry["result"], entry["trace"]
        doc.trace_errors, doc.findings = entry["trace_errors"], entry["findings"]
        doc.finding_pos = dict(entry.get("finding_pos") or {})
        base = os.path.splitext(os.path.basename(doc.path))[0]
        doc.gcode_path = os.path.join(self.work_dir, "ngc", base.replace("$", "_") + ".ngc")
        gcode = entry["gcode"] if doc.kind == "h" else doc.text
        try:
            with open(doc.gcode_path, "w", encoding="utf-8") as f:
                f.write(gcode or "")
        except OSError:
            return False
        doc._compile_key = self._compile_key(doc)
        self.docCompiled.emit(doc)
        return True

    def _tcp_codes(self):
        """M-Nummern für TCP ein/aus aus [CYCLO] M128/M129 (Vorgabe M428/M429)."""
        import re

        out = []
        for v, d in ((self.cfg.m128, 428), (self.cfg.m129, 429)):
            mm = re.search(r"(\d+)", str(v or ""))
            out.append(int(mm.group(1)) if mm else d)
        return tuple(out)

    def current_datum(self, stock=None, live=False):
        """Nullpunkt in Maschinenkoordinaten: mit LinuxCNC (oder live=True, Manuell/Programmlauf) der
        aktive G5x-Nullpunkt, sonst die angenommene Werkstücklage auf dem Tisch (Programmier-Simulation)."""
        st = self.backend.poll()
        if live or (st.connected and self.backend.name == "LinuxCNC"):
            return tuple(st.g5x_offset[:3])
        if self.machine is not None:
            from ..sim.machinecheck import default_datum

            return default_datum(self.machine, stock)
        return tuple(st.g5x_offset[:3])

    def travel_limits(self) -> dict | None:
        """Verfahrwege: aus der INI, sonst aus dem Maschinenmodell."""
        lim = None
        try:
            lim = self.backend.axis_limits()
        except Exception:
            lim = None
        if not lim and self.machine is not None:
            lim = dict(self.machine.limits)
        return lim

    def add_sim_findings(self, doc, events):
        new = False
        fp = doc.__dict__.setdefault("finding_pos", {})
        for ev in events:
            gline, text = ev[0], ev[1]
            item = (doc.gcode_line_to_source(gline), _t("Simulation: ") + text)
            if item not in doc.findings:
                doc.findings.append(item)
                new = True
            if item not in fp or (fp[item][1] is None and len(ev) > 2 and ev[2] is not None):
                fp[item] = (gline, ev[2] if len(ev) > 2 else None)
        # Nur bei neuen Befunden melden: docCompiled setzt die Simulation neu auf (set_program), die dann
        # wieder rechnet und dieselben Befunde meldet – ohne diese Prüfung eine Endlosschleife.
        if new:
            self.docCompiled.emit(doc)

    # ---------------------------------------------------------------- Maschine
    def toggle_estop(self):
        st = self.backend.poll()
        self.backend.estop_reset() if st.estop else self.backend.estop()

    def toggle_power(self):
        st = self.backend.poll()
        self.backend.machine_off() if st.machine_on else self.backend.machine_on()

    def set_override(self, key, v):
        {"F": self.backend.set_feed_override, "FMAX": self.backend.set_rapid_override,
         "S": self.backend.set_spindle_override}[key](v)

    def select_run_doc(self, path):
        doc = self.load_doc(path)
        if doc.result is not None and doc.result.errors:
            self.notify("error", _t('{0}: {1} Fehler – bitte im Programmieren korrigieren').format(os.path.basename(path), len(doc.result.errors)))
        self.run_doc = doc
        self.backend.program_open(doc.gcode_path)
        self.runDocChanged.emit(doc)
        self.set_mode("run")

    def nc_start(self):
        st = self.backend.poll()
        if self.mode == "run":
            if self.run_doc is None:
                self.notify("error", _t("Kein Programm gewählt"))
                return
            if st.interp == "paused" or st.paused:
                self.backend.step() if self.single_block else self.backend.resume()
                return
            if st.interp != "idle":
                return
            if getattr(self, "tooldb_dirty", False):
                self.notify("error", _t("Werkzeugverwaltung hat ungespeicherte Änderungen – erst speichern"))
                return
            self.compile(self.run_doc)
            if self.run_doc.result is not None and self.run_doc.result.errors:
                self.notify("error", _t("Programm enthält Übersetzungsfehler – Start gesperrt"))
                return
            self.backend.program_open(self.run_doc.gcode_path)
            self.backend.run(0, self.single_block)
            hs = getattr(self.run_doc.trace, "home_set", None) if self.run_doc.trace else None
            self._home_run = {"values": dict(hs or {}), "started": False, "aborted": False}
        elif self.mode == "manual" and self.app_key == "mdi":
            self.run_mdi_block()

    # ---------------------------------------------------------------- Satzvorlauf
    def block_scan_plan(self, src_line: int):
        """Satzvorlauf ab einem Satz: (G-Code-Zeile, MDI-Vorlauf, Zielpunkt). ValueError mit Begründung."""
        import re as _re

        doc = self.run_doc
        if doc is None:
            raise ValueError(_t("Kein Programm gewählt"))
        if getattr(self, "tooldb_dirty", False):
            raise ValueError(_t("Werkzeugverwaltung hat ungespeicherte Änderungen – erst speichern"))
        self.compile(doc)
        if doc.result is not None and doc.result.errors:
            raise ValueError(_t("Programm enthält Übersetzungsfehler – Start gesperrt"))
        if doc.kind == "ngc":
            gline = src_line
        else:
            cand = [i for i, s in enumerate(doc.result.blockmap) if s == src_line]
            if not cand:
                raise ValueError(_t("Dieser Satz erzeugt keinen G-Code – bitte einen anderen Satz wählen"))
            gline = cand[0]
        lines = open(doc.gcode_path, encoding="utf-8").read().split("\n")
        depth, modal = 0, {}
        for ln in lines[:gline]:
            t = _re.sub(r"\([^)]*\)|;.*", "", ln).strip().upper()
            if _re.match(r"^O\S+\s+SUB\b", t):
                depth += 1
                continue
            if _re.match(r"^O\S+\s+ENDSUB\b", t):
                depth -= 1
                continue
            if depth:
                continue
            for g in _re.findall(r"G\s*(5[4-9](?:\.[1-3])?|2[01])(?![\d])", t):
                modal["units" if g in ("20", "21") else "wcs"] = "G" + g
            for m in _re.findall(r"M\s*0*(\d+)", t):
                m = int(m)
                if m in (3, 4, 5):
                    modal["spindle"] = m
                elif m in (7, 8, 9):
                    modal["coolant"] = m
            s = _re.search(r"S\s*([\d.]+)", t)
            if s:
                modal["S"] = s.group(1)
        if depth > 0:
            raise ValueError(_t("Der Satz liegt in einem Unterprogramm (LBL) – Satzvorlauf nur im Hauptprogramm"))
        moves = doc.trace.moves if doc.trace else []
        mv = next((m for m in moves if m.line >= gline), None)
        if mv is None:
            raise ValueError(_t("Nach diesem Satz folgt keine Bewegung mehr"))
        # Ausgangspunkt der ersten Bewegung; bei unbekanntem Start oder Eilgang deren Ziel
        target = mv.points[-1] if (not mv.start_known or mv.kind == "rapid") else mv.points[0]
        st = self.backend.poll()
        retract = self.backend.ini_value("CYCLO", "BLOCKSCAN_RETRACT", "G53 G0 Z0") or "G53 G0 Z0"
        pre = [retract]
        if mv.tool and mv.tool != st.tool:
            pre.append(f"T{mv.tool} M6 G43")
        elif mv.tool:
            pre.append("G43")
        pre += [modal[k] for k in ("units", "wcs") if k in modal]
        if modal.get("spindle") in (3, 4):
            pre.append(f"S{modal.get('S', '0')} M{modal['spindle']}")
        if modal.get("coolant") in (7, 8):
            pre.append(f"M{modal['coolant']}")
        rot = "".join(f" {a}{target[3 + i]:.4f}" for i, a in enumerate("ABC")
                      if a in self.axes and abs(target[3 + i]) > 1e-9)
        pre.append(f"G90 G0 X{target[0]:.4f} Y{target[1]:.4f}{rot}")
        feed = self.backend.ini_value("CYCLO", "BLOCKSCAN_FEED", "1000") or "1000"
        pre.append(f"G1 Z{target[2]:.4f} F{feed}")
        return gline, pre, target

    def start_block_scan(self, src_line: int, pre: list, gline: int):
        """Vorlauf als MDI fahren, danach das Programm ab ``gline`` starten (in _poll)."""
        if not self.backend.poll().machine_on:
            self.notify("error", _t("Maschine nicht eingeschaltet"))
            return
        self._scan = {"gline": gline, "idle": 0, "src": src_line}
        self.backend.mdi(pre)
        self.notify("info", _t("Satzvorlauf: Anfahren …"))

    def _scan_step(self, st):
        sc = getattr(self, "_scan", None)
        if not sc:
            return
        if st.estop or not st.machine_on:
            self._scan = None
            self.notify("error", _t("Satzvorlauf abgebrochen"))
            return
        if self.backend.mdi_busy() or st.interp != "idle":
            sc["idle"] = 0
            return
        sc["idle"] += 1
        if sc["idle"] < 6:   # Status braucht einen Moment, bis die letzte MDI-Bewegung als fertig gilt
            return
        self._scan = None
        self.backend.program_open(self.run_doc.gcode_path)
        self.backend.run(sc["gline"], self.single_block)
        self.notify("info", _t("Satzvorlauf: Start ab Satz {0}").format(sc["src"]))

    def abort_all(self):
        self._scan = None
        self.cancel_probe()
        self.backend.abort()

    # ---------------------------------------------------------------- Antasten
    def probe_tool(self):
        """(Werkzeug-Nr. in der Datenbank, Daten) des eingewechselten Werkzeugs, wenn es ein Tastsystem ist."""
        st = self.backend.poll()
        db = self.tooldb
        t = db.pockets.get(st.tool) if db.tools else st.tool
        d = db.tools.get(t) if t is not None else None
        if d is None or (d.get("TYPE") != "probe" and t != self.probe_number()):
            return None, None
        return t, d

    def probe_number(self) -> int:
        try:
            return int(self.backend.ini_value("CYCLO", "PROBE_TOOL", "99") or 99)
        except ValueError:
            return 99

    def probe_settings(self):
        from ..probing import ProbeSettings

        def f(key, dflt):
            try:
                return float(self.backend.ini_value("CYCLO", key, dflt) or dflt)
            except ValueError:
                return float(dflt)
        s = ProbeSettings(feed=f("PROBE_FEED", 100), fast=f("PROBE_FAST", 1000), search=f("PROBE_SEARCH", 20),
                          retract=f("PROBE_RETRACT", 2))
        _n, d = self.probe_tool()
        if d:
            s.ball_r = float(d.get("R") or 0) + float(d.get("DR") or 0)
        return s

    def start_probe(self, key: str, params: dict, settings=None) -> bool:
        from ..probing import ProbeRunner, method

        st = self.backend.poll()
        if not st.machine_on:
            self.notify("error", _t("Maschine nicht eingeschaltet"))
            return False
        if not all(st.homed["XYZABCUVW".index(a)] for a in "XYZ" if a in self.axes):
            self.notify("error", _t("Erst Referenz anfahren"))
            return False
        if st.interp != "idle" or self.probe_busy() or getattr(self, "_scan", None):
            self.notify("error", _t("Steuerung arbeitet – Antasten nicht möglich"))
            return False
        if self.probe_tool()[0] is None:
            self.notify("error", _t("Kein Tastsystem eingewechselt (Werkzeug {0}, Typ Tastsystem)").format(
                self.probe_number()))
            return False
        s = settings or self.probe_settings()
        if key == "fixture":
            fx, js = self.probe_fixture()
            if fx is None:
                self.notify("error", _t("Kein Spannmittel gewählt – unter Tabellen → Spannmittel anlegen "
                                        "bzw. „aufgespannt“ anhaken"))
                return False
            params = dict(params, jaw=self.fixture_jaw_dims(js))

        def run():
            if self._probe_pin(self.probe_hw()["input"]):
                self._probe_abort(_t("Taster meldet schon eine Berührung (ausgelöst oder Funktaster aus) – "
                                     "Antasten nicht gestartet"))
                return False
            st2 = self.backend.poll()
            self._probe = ProbeRunner(self.backend, method(key, params, s, st2.actual), s)
            self.notify("info", _t("Antasten gestartet"))
            return True

        return self._probe_power_on(run)

    # ---------------------------------------------------------------- Funktaster
    def probe_hw(self) -> dict:
        """Anschluss des Tastsystems aus der INI ([CYCLO]): Bereit-, Batterie-, Fehler-Eingang,
        Einschalten über ein HAL-Signal oder MDI-Befehle, Zeiten."""
        def iv(k, d=""):
            return str(self.backend.ini_value("CYCLO", k, d) or d).strip()

        def num(k, d):
            try:
                return float(iv(k, str(d)))
            except ValueError:
                return float(d)

        def cmds(v):
            return [c.strip() for c in v.split(";") if c.strip()]
        return {"ready": iv("PROBE_READY_PIN"), "battery": iv("PROBE_BATTERY_PIN"), "error": iv("PROBE_ERROR_PIN"),
                "signal": iv("PROBE_ON_PIN") or iv("PROBE_ON_SIGNAL"), "on": cmds(iv("PROBE_ON_MDI")), "off": cmds(iv("PROBE_OFF_MDI")),
                "timeout": num("PROBE_ON_TIMEOUT", 8), "wait": num("PROBE_ON_WAIT", 1),
                "settle": num("PROBE_ON_SETTLE", 1),
                "off_delay": num("PROBE_OFF_DELAY", 60), "input": iv("PROBE_INPUT_PIN", "motion.probe-input")}

    def _probe_pin(self, name):
        """Bit-Wert eines HAL-Pins/Signals, „!“ davor kehrt um; None = nicht lesbar."""
        if not name:
            return None
        v = self.backend.hal_value(name.lstrip("!"))
        if v is None:
            return None
        return (not bool(v)) if name.startswith("!") else bool(v)

    def probe_ready(self):
        """Funktaster bereit? True/False, None = kein Bereit-Eingang eingetragen bzw. nicht lesbar."""
        return self._probe_pin(self.probe_hw()["ready"])

    def _probe_switch(self, hw, on: bool):
        """Funktaster ein-/ausschalten: Schalter-Pin einer Status-Seite bzw. HAL-Signal setzen und/oder
        MDI-Befehle schicken."""
        if hw["signal"] and not self._probe_set_pin(hw["signal"], on):
            self.notify("error", _t("„{0}“ (INI [CYCLO] PROBE_ON_PIN) nicht setzbar – ein Ausgang einer Status-Seite "
                                    "oder ein HAL-Signal ohne anderen Schreiber eintragen").format(hw["signal"]))
        lines = hw["on"] if on else hw["off"]
        if lines:
            self.backend.mdi(lines)
        if on:
            self._probe_powered = True

    def _probe_set_pin(self, name, on) -> bool:
        """Eigenen Ausgang einer Status-Seite (z. B. cyclo.maschine.taster-ein – der Schalter dort folgt)
        oder ein HAL-Signal ohne Schreiber setzen."""
        pm = getattr(self, "pages", None)
        if pm is not None and name.startswith(pm.hal_name + "."):
            sub = name[len(pm.hal_name) + 1:]
            if pm.store.types.get(sub, ("", ""))[1] == "out":
                pm.store.set(sub, bool(on))
                return True
        return self.backend.hal_set_signal(name, on)

    def _probe_power_on(self, then) -> bool:
        """Vor dem Antasten: Funktaster prüfen, bei Bedarf einschalten und auf „bereit“ warten, dann ``then``."""
        from .. import prefs

        hw = self.probe_hw()
        auto = bool(prefs.get("probe_auto_on"))
        can_switch = bool(hw["signal"] or hw["on"])
        if self._probe_pin(hw["error"]):
            self.notify("error", _t("Funktaster meldet einen Fehler (INI [CYCLO] PROBE_ERROR_PIN) – Antasten nicht "
                                    "gestartet"))
            return False
        if self._probe_pin(hw["battery"]):
            self.notify("error", _t("Funktaster: Batterie schwach – bald wechseln"))
        ready = self._probe_pin(hw["ready"])
        if hw["ready"] and ready is None:
            self.notify("error", _t("Bereit-Eingang des Tasters „{0}“ nicht lesbar (INI [CYCLO] PROBE_READY_PIN) – "
                                    "Zustand des Funktasters unbekannt").format(hw["ready"]))
        if ready is True:
            return then() is not False
        if ready is False and not (auto and can_switch):
            self.notify("error", _t("Funktaster ist aus – bitte einschalten") if not auto else
                        _t("Funktaster ist aus und nichts zum Einschalten eingetragen (INI [CYCLO] PROBE_ON_PIN "
                           "bzw. PROBE_ON_MDI) – bitte von Hand einschalten"))
            return False
        if auto and can_switch:
            # aus (oder Zustand unbekannt): einschalten, auf „bereit“ warten, kurz beruhigen lassen und
            # warten, bis der Tastereingang frei ist – dann startet das Antasten von selbst
            self._probe_switch(hw, True)
            self._probe_last = time.monotonic()
            now = time.monotonic()
            first = now + (hw["wait"] if ready is not False else 0.0)
            self._probe_wait = {"start": first, "until": first + max(hw["timeout"], 1.0), "then": then,
                                "need_ready": ready is False, "settle": None, "hw": hw}
            self.notify("info", _t("Funktaster wird eingeschaltet – Antasten startet, sobald er bereit ist …"))
            return True
        return then() is not False

    def _probe_wait_step(self, st):
        w = getattr(self, "_probe_wait", None)
        if not w:
            self._probe_auto_on_step(st)
            self._probe_off_step(st)
            return
        if st.estop or not st.machine_on:
            self._probe_wait = None
            self._probe_abort(_t("Antasten abgebrochen: Maschine aus"))
            return
        now = time.monotonic()
        hw = w["hw"]
        busy = self.backend.mdi_busy() or st.interp != "idle"   # Einschalt-MDI läuft noch
        ready = self.probe_ready() if w["need_ready"] else True
        if not busy and now >= w["start"] and ready:
            if w["settle"] is None:                    # bereit gemeldet: Taster kurz beruhigen lassen
                w["settle"] = now + max(hw["settle"], 0.0)
            if now >= w["settle"] and not self._probe_pin(hw["input"]):
                self._probe_wait = None
                w["then"]()
                return
        if now >= w["until"]:
            self._probe_wait = None
            if not ready:
                self._probe_abort(_t("Funktaster meldet sich nicht bereit – Batterie, Sichtverbindung zum Empfänger "
                                     "und Einschalten prüfen. Antasten nicht gestartet"))
            elif busy:
                self._probe_abort(_t("Funktaster: Einschaltbefehl (PROBE_ON_MDI) wurde nicht fertig – Antasten "
                                     "nicht gestartet"))
            else:
                self._probe_abort(_t("Taster meldet nach dem Einschalten weiter eine Berührung – Taster frei? "
                                     "Antasten nicht gestartet"))

    def _probe_auto_on_step(self, st):
        """Tastsystem eingewechselt: Funktaster gleich einschalten (Option „automatisch einschalten“)."""
        from .. import prefs

        tool = st.tool
        if tool == getattr(self, "_probe_seen_tool", None) and not getattr(self, "_probe_on_pending", False):
            return
        changed = tool != getattr(self, "_probe_seen_tool", None)
        self._probe_seen_tool = tool
        if changed:
            self._probe_on_pending = False
            if self.probe_tool()[0] is None or not prefs.get("probe_auto_on"):
                return
            hw = self.probe_hw()
            if not (hw["signal"] or hw["on"]) or self._probe_pin(hw["ready"]) is True:
                return
            self._probe_on_pending = True
        if st.estop or not st.machine_on:
            self._probe_on_pending = False
            return
        if st.interp != "idle" or self.backend.mdi_busy():
            return                                     # Werkzeugwechsel läuft noch
        self._probe_on_pending = False
        if self.probe_tool()[0] is None:
            return
        self._probe_switch(self.probe_hw(), True)
        self._probe_last = time.monotonic()
        self.notify("info", _t("Tastsystem eingewechselt – Funktaster eingeschaltet"))

    def _probe_abort(self, text):
        self.notify("error", text)
        self._probe_last = time.monotonic()
        self.probeFinished.emit(None, text)

    def _probe_off_step(self, st):
        """Selbst eingeschalteten Funktaster wieder ausschalten: PROBE_OFF_DELAY Sekunden nach dem letzten
        Antasten (0 = sofort, negativ = nie) oder sobald das Tastsystem nicht mehr in der Spindel ist."""
        if not getattr(self, "_probe_powered", False) or self.probe_busy():
            return
        hw = self.probe_hw()
        gone = self.probe_tool()[0] is None
        delay = hw["off_delay"]
        due = delay >= 0 and time.monotonic() - getattr(self, "_probe_last", 0.0) >= delay
        if not (gone or due):
            return
        if hw["off"] and (st.estop or not st.machine_on or st.interp != "idle" or self.backend.mdi_busy()):
            if gone or st.estop or not st.machine_on:
                hw = dict(hw, off=[])       # MDI geht gerade nicht – nur das Signal zurücknehmen
            else:
                return
        self._probe_powered = False
        self._probe_switch(hw, False)

    def probe_fixture(self):
        """Spannmittel, dessen Lage angetastet wird: das aufgespannte, sonst das einzige in der Tabelle.
        -> (Spannmittel, Backensatz) oder (None, None)"""
        from ..fixturedb import FixtureDB

        db = getattr(self, "clampdb", None)
        if db is None or not db.fixtures:
            return None, None
        s = db.setup or {}
        fx = db.fixtures.get(s.get("FIXTURE"))
        if fx is None:
            if len(db.fixtures) != 1:
                return None, None
            fx = next(iter(db.fixtures.values()))
            return fx, FixtureDB.jawset(fx)
        return fx, FixtureDB.jawset(fx, s.get("JAWSET"))

    @staticmethod
    def fixture_jaw_dims(js):
        """Maße des festen Backens im Spannmittel-System: x0, x1 (Breite), y0 (Tiefe, < 0), h (Höhe)."""
        from ..fixturedb import _tris_in, bbox

        t = _tris_in((js or {}).get("FIXED"))
        if not len(t):
            return {}
        lo, hi = bbox(t)
        return {"x0": float(lo[0]), "x1": float(hi[0]), "y0": float(lo[1]), "h": float(hi[2])}

    def apply_fixture_probe(self, result) -> bool:
        """Angetastete Lage als Aufspannung eintragen (Tabellen → Spannmittel) und speichern."""
        from ..probing import fixture_origin_machine

        fx, js = self.probe_fixture()
        if fx is None:
            self.notify("error", _t("Kein Spannmittel in Tabellen → Spannmittel"))
            return False
        st = self.backend.poll()
        org, rot = fixture_origin_machine(result.values, st.g5x_offset[:3], st.rotation_xy)
        db = self.clampdb
        old = db.setup or {}
        setup = {"FIXTURE": fx["ID"], "JAWSET": (js or {}).get("ID"), "ROT": rot, "ORIGIN": org}
        if old.get("FIXTURE") == fx["ID"] and old.get("SUPPORT") is not None:
            setup["SUPPORT"] = old["SUPPORT"]
        db.setup.clear()
        db.setup.update({k: v for k, v in setup.items() if v is not None})
        try:
            db.save()
        except OSError as e:
            self.notify("error", _t("Spannmittel nicht gespeichert: {0}").format(e))
            return False
        self.apply_clamp()
        self.clampProbed.emit()
        self.notify("info", _t("Lage von {0} eingetragen: X{1:.3f} Y{2:.3f} Z{3:.3f}, Drehung {4:.3f}°").format(
            fx.get("NAME", fx["ID"]), org[0], org[1], org[2], rot))
        return True

    def cancel_probe(self):
        if getattr(self, "_probe_wait", None):
            self._probe_wait = None
            self._probe_abort(_t("Antasten abgebrochen"))
        if getattr(self, "_probe", None):
            self._probe.fail(_t("Antasten abgebrochen"))
            self._probe_step(self.backend.poll())

    # Tauschlaufwerk ---------------------------------------------------------
    def share(self):
        """Aktuelle Tauschlaufwerk-Einstellungen (netshare.Share)."""
        from .. import netshare, prefs

        return netshare.from_settings(prefs.get, self.backend.ini_value, self.program_dir)

    # Parkposition -----------------------------------------------------------
    def park_target(self):
        """Parkposition ({Achse: Maschinenwert}, Vorschub; 0 = Eilgang) aus den Einstellungen bzw. der
        INI [CYCLO] PARK_POSITION / PARK_FEED. ``({}, 0)``, wenn keine eingestellt ist."""
        import re

        from .. import prefs

        text = str(prefs.get("park_position") or "").strip() or \
            str(self.backend.ini_value("CYCLO", "PARK_POSITION", "") or "").strip()
        target = {}
        for a, v in re.findall(r"([XYZABCUVW])\s*=?\s*([-+]?\d*\.?\d+)", text.upper()):
            if a in self.axes:
                target[a] = float(v)
        try:
            feed = float(prefs.get("park_feed") or 0)
        except (TypeError, ValueError):
            feed = 0.0
        if feed <= 0:
            try:
                feed = float(self.backend.ini_value("CYCLO", "PARK_FEED", 0) or 0)
            except (TypeError, ValueError):
                feed = 0.0
        return target, max(0.0, feed)

    def park_lines(self, target, feed, st=None) -> list[str]:
        """MDI-Sätze zur Parkposition: Z zuerst, wenn es nach oben geht (Freifahren), sonst zuletzt."""
        st = st or self.backend.poll()
        mv = f"G53 G1 F{feed:g}" if feed > 0 else "G53 G0"

        def words(axes):
            return " ".join(f"{a}{target[a]:g}" for a in axes)

        rest = [a for a in target if a != "Z"]
        lines = []
        z_up = "Z" in target and target["Z"] >= st.machine["XYZABCUVW".index("Z")] - 1e-6
        if "Z" in target and z_up:
            lines.append(f"{mv} Z{target['Z']:g}")
        if rest:
            lines.append(f"{mv} {words(rest)}")
        if "Z" in target and not z_up:
            lines.append(f"{mv} Z{target['Z']:g}")
        return lines

    def go_park(self) -> bool:
        target, feed = self.park_target()
        if not target:
            self.notify("error", _t("Keine Parkposition eingestellt (Einstellungen → Bedienung)"))
            return False
        st = self.backend.poll()
        if not st.machine_on:
            self.notify("error", _t("Maschine nicht eingeschaltet"))
            return False
        if not all(st.homed["XYZABCUVW".index(a)] for a in self.axes):
            self.notify("error", _t("Erst Referenz anfahren"))
            return False
        if st.interp != "idle" or self.probe_busy() or getattr(self, "_scan", None) or self.backend.mdi_busy():
            self.notify("error", _t("Steuerung arbeitet – Parkposition jetzt nicht möglich"))
            return False
        self.backend.mdi(self.park_lines(target, feed, st))
        self.notify("info", _t("Parkposition wird angefahren"))
        return True

    def probe_busy(self) -> bool:
        return getattr(self, "_probe", None) is not None or getattr(self, "_probe_wait", None) is not None

    def _probe_step(self, st):
        pr = getattr(self, "_probe", None)
        if not pr:
            return
        pr.step(st)
        if not pr.done:
            return
        self._probe = None
        if pr.error:
            self.notify("error", pr.error)
            if self.backend.mdi_busy() or st.interp != "idle":
                self.backend.abort()
        else:
            self.notify("info", pr.result.text)
            pr.result.ref = {"machine": list(st.machine), "actual": list(st.actual),
                             "rotation": float(st.rotation_xy), "g5x": st.g5x_index}
        self._probe_last = time.monotonic()
        self.probeFinished.emit(pr.result, pr.error)

    def apply_probe(self, result, soll: dict, nr=None, rot_soll=None) -> bool:
        """Messergebnis übernehmen: Bezugspunkt so setzen, dass die gemessenen Stellen die Sollwerte haben
        (G10 L20), bzw. Grunddrehung (G10 L2 R).

        Gerechnet wird über die Lage beim Messen (``result.ref``): Der gemessene Punkt wird in
        Maschinenkoordinaten festgehalten und in den jetzt aktiven Bezugspunkt umgerechnet. So ergibt
        mehrmaliges Drücken dasselbe, statt den Wert jedes Mal erneut zu verschieben."""
        st = self.backend.poll()
        ref = getattr(result, "ref", None) or {}
        if rot_soll is not None and "ROT" in result.values:
            target = st.g5x_index - 1 if nr is None else nr
            base = ref.get("rotation", st.rotation_xy)
            return self.write_preset(target, {}, rot=base + result.values["ROT"] - rot_soll)
        now = self._probe_values_now(result, st)
        vals = {}
        for a, v in soll.items():
            if a in now and a in self.axes:
                vals[a] = st.actual["XYZABCUVW".index(a)] + v - now[a]
        if not vals:
            self.notify("info", _t("Keine Achse zum Übernehmen gewählt"))
            return False
        return self.set_datum(vals, nr)

    @staticmethod
    def _probe_values_now(result, st) -> dict:
        """Messwerte (X, Y, Z im Bezugspunkt beim Messen) im jetzt aktiven Bezugspunkt.

        Der Punkt wird über die Lage beim Messen in Maschinenkoordinaten umgerechnet (fehlende Achsen:
        Position des Tasters beim Messen) und mit der aktuellen Lage zurück; ohne ``ref`` unverändert."""
        ref = getattr(result, "ref", None) or {}
        vals = dict(result.values)
        if not ref:
            return vals
        m0, a0, r0 = ref["machine"], ref["actual"], math.radians(ref["rotation"])
        r1 = math.radians(st.rotation_xy)
        w = [vals.get(k, a0[i]) for i, k in enumerate("XYZ")]
        dx, dy = w[0] - a0[0], w[1] - a0[1]
        # Bezugspunkt beim Messen → Maschine (Grunddrehung beim Messen)
        mx = m0[0] + dx * math.cos(r0) - dy * math.sin(r0)
        my = m0[1] + dx * math.sin(r0) + dy * math.cos(r0)
        mz = m0[2] + (w[2] - a0[2])
        # Maschine → jetzt aktiver Bezugspunkt (wie probing.to_wcs)
        ex, ey = mx - st.machine[0], my - st.machine[1]
        nx = st.actual[0] + ex * math.cos(-r1) - ey * math.sin(-r1)
        ny = st.actual[1] + ex * math.sin(-r1) + ey * math.cos(-r1)
        nz = st.actual[2] + (mz - st.machine[2])
        for k, v in zip("XYZ", (nx, ny, nz)):
            if k in vals:
                vals[k] = v
        return vals

    def apply_probe_calibration(self, result) -> bool:
        t, d = self.probe_tool()
        if d is None:
            self.notify("error", _t("Kein Tastsystem eingewechselt"))
            return False
        if "R" in result.values or "RB" in result.values:
            d["R"] = round(result.values.get("RB", result.values.get("R")) - float(d.get("DR") or 0), 4)
            msg = _t("Tastsystem {0}: Radius R = {1:.4f} gespeichert").format(t, d["R"])
        elif "DL" in result.values:
            d["L"] = round(float(d.get("L") or 0) + result.values["DL"], 4)
            msg = _t("Tastsystem {0}: Länge L = {1:.4f} gespeichert").format(t, d["L"])
        else:
            return False
        self.apply_tooldb(save=True)
        self.backend.mdi(["G43"])
        self.notify("info", msg)
        return True

    def nc_stop(self):
        self._scan = None
        self.cancel_probe()
        st = self.backend.poll()
        if st.interp in ("reading", "waiting") and not st.paused:
            self.backend.pause()
        else:
            self.backend.abort()
            if self._home_run is not None:
                self._home_run["aborted"] = True

    def set_mdi_kind(self, kind: str):
        """MDI im Dialog ("h") oder direkt in LinuxCNC-G-Code ("ngc")."""
        self.mdi_doc = self.mdi_gcode if kind == "ngc" else self.mdi_dialog
        if self.mdi_ws is not None:
            self.mdi_ws.set_document(self.mdi_doc)

    def run_mdi_block(self):
        doc = self.mdi_doc
        if self.mdi_ws is not None:
            self.update_text(doc, self.mdi_ws.text())
            line = self.mdi_ws.current_line()
        else:
            line = 1
        if doc.kind == "ngc":
            text = doc.text.split("\n")
            if self.mdi_ws is not None:  # markierte Zeilen oder Cursorzeile
                cur = self.mdi_ws.edit.textCursor()
                a = self.mdi_ws.edit.document().findBlock(cur.selectionStart()).blockNumber()
                b = self.mdi_ws.edit.document().findBlock(cur.selectionEnd()).blockNumber()
            else:
                a = b = 0
            import re as _re

            sel = [_re.sub(r"^\s*N\d+\s*", "", ln).strip() for ln in text[a:b + 1]]
            sel = [ln for ln in sel if ln and not _re.fullmatch(r"\(.*\)|;.*|%", ln)]
            if not sel:
                self.notify("info", _t("Zeile enthält keinen G-Code"))
                return
            if not self.backend.poll().machine_on:
                self.notify("error", _t("Maschine nicht eingeschaltet"))
                return
            self.backend.mdi(sel)
            return
        if doc.result is None:
            return
        lines = [g for g, src in zip(doc.result.gcode_lines, doc.result.blockmap)
                 if src == line and not g.startswith("(")]
        errs = [m for m in doc.result.errors if m.line == line]
        if errs:
            self.notify("error", str(errs[0]))
            return
        if not lines:
            self.notify("info", _t("Satz erzeugt keinen G-Code"))
            return
        self.backend.mdi(lines)

    mdi_ws = None


class SettingsDialog(QDialog):
    def __init__(self, parent, dark, font):
        super().__init__(parent)
        self.setWindowTitle(_t("Einstellungen"))
        self.setMinimumWidth(620)
        from PyQt5.QtWidgets import QTabWidget

        outer = QVBoxLayout(self)
        self.tabs = QTabWidget()
        outer.addWidget(self.tabs)

        def page(title):
            w = QWidget()
            f = QFormLayout(w)
            self.tabs.addTab(w, title)
            return f

        lay = page(_t("Darstellung"))
        self.mode = QComboBox()
        self.mode.addItems([_t("Hell"), _t("Dunkelmodus")])
        self.mode.setCurrentIndex(1 if dark else 0)
        self.font = QSpinBox()
        self.font.setRange(8, 18)
        self.font.setValue(font)
        lay.addRow(_t("Darstellung"), self.mode)
        lay.addRow(_t("Schriftgröße"), self.font)
        from .. import i18n

        self.lang = QComboBox()
        for code, name in i18n.LANGUAGES.items():
            self.lang.addItem(name, code)
        self.lang.setCurrentIndex(max(0, self.lang.findData(i18n.current())))
        label = _t("Sprache")
        lay.addRow(label if label == "Language" else label + " / Language", self.lang)
        from PyQt5.QtWidgets import QPushButton

        from . import paramdialog

        self.pref_widgets = self._build_prefs(page)
        lay = page(_t("Maschine"))
        pb = QPushButton(_t("Maschinenparameter…"))
        pb.setMinimumHeight(38)
        pb.clicked.connect(lambda: paramdialog.ParamDialog(self, parent.ctrl).exec_())
        lay.addRow(_t("Maschine"), pb)
        real = not parent.ctrl.backend.name.startswith("Simulation")
        diag = paramdialog.tools(parent.ctrl.ini_path) if real else []
        box = QWidget()
        col = QVBoxLayout(box)
        col.setContentsMargins(0, 0, 0, 0)
        hp = QPushButton(_t("HAL-Plan (Blockschaltbild)…") if real else _t("HAL-Plan (Beispiel)…"))
        hp.setMinimumHeight(34)

        def _halplan():
            from PyQt5.QtCore import QTimer

            from . import halplan

            self.reject()   # Einstellungsdialog ist modal – erst schließen, dann das Fenster öffnen
            QTimer.singleShot(0, lambda: halplan.open_window(parent, parent.ctrl.ini_path, demo=not real))

        hp.clicked.connect(_halplan)
        col.addWidget(hp)
        for title, cmd in diag:
            b = QPushButton(title)
            b.setMinimumHeight(34)
            b.clicked.connect(lambda _=False, c=cmd: paramdialog.launch(c, parent.ctrl.ini_path))
            col.addWidget(b)
        lay.addRow(_t("Diagnose"), box)
        if getattr(parent, "matrix", None) is not None:

            b = QPushButton(_t("Matrixtastatur testen…"))
            b.clicked.connect(parent.show_keyboard_test)
            lay.addRow(_t("Maschinentastatur"), b)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        outer.addWidget(bb)

    def _build_prefs(self, page):
        """Persönliche Einstellungen aus prefs.OPTIONS – je Gruppe ein Reiter."""
        from PyQt5.QtWidgets import QCheckBox, QDoubleSpinBox, QLabel, QLineEdit

        from .. import prefs

        widgets, pages = {}, {}
        for o in prefs.options():
            if o.group not in pages:
                pages[o.group] = page(o.group)
            f = pages[o.group]
            if o.hidden:
                continue
            v = prefs.get(o.key)
            if o.choices:
                w = QComboBox()
                for val, text in o.choices:
                    w.addItem(text, val)
                w.setCurrentIndex(max(0, w.findData(v)))
                f.addRow(o.label, w)
            elif isinstance(o.default, bool):
                w = QCheckBox(o.label)
                w.setChecked(bool(v))
                f.addRow(w)
            elif isinstance(o.default, (int, float)):
                w = QDoubleSpinBox() if isinstance(o.default, float) else QSpinBox()
                w.setRange(o.minimum if o.minimum is not None else -1e6, o.maximum if o.maximum is not None else 1e6)
                w.setValue(v)
                f.addRow(o.label, w)
            else:
                w = QLineEdit(str(v))
                f.addRow(o.label, w)
            if o.help:
                h = QLabel(o.help)
                h.setWordWrap(True)
                h.setStyleSheet("color: gray; margin-left: 24px; margin-bottom: 8px;")
                f.addRow(h)
            widgets[o.key] = w
        for o in prefs.options():
            parent = widgets.get(o.requires) if o.requires else None
            if isinstance(parent, QCheckBox):
                w = widgets[o.key]
                parent.toggled.connect(w.setEnabled)
                w.setEnabled(parent.isChecked())
        chk = next((o.group for o in prefs.options() if o.key == "machine_3d"), None)
        if chk in pages:
            self._add_check_presets(pages[chk], widgets)
        addr = next((o for o in prefs.options() if o.key == "sim_service_address"), None)
        if addr is not None and addr.group in pages:
            self._add_sim_probe(pages[addr.group], widgets)
        self.gamepad_page = None
        grp = next((o.group for o in prefs.options() if o.key == "gamepad_map"), None)
        if grp in pages:
            from .gamepadws import GamepadPage

            win = self.parent()
            jog = getattr(win, "gamepad_jog", None)
            self.gamepad_page = GamepadPage(getattr(win, "gamepad", None), prefs.get("gamepad_map") or {},
                                            getattr(getattr(win, "ctrl", None), "axes", "XYZ"),
                                            jog.step if jog is not None else None)
            idx = self.tabs.indexOf(pages[grp].parentWidget())
            self.tabs.insertTab(idx + 1, self.gamepad_page, _t("Gamepad-Belegung"))
            self.finished.connect(lambda *_: self.gamepad_page.detach())
        grp = next((o.group for o in prefs.options() if o.key == "share_host"), None)
        if grp in pages:
            self._add_share_test(pages[grp])
        return widgets

    def _add_share_test(self, form):
        """Knopf „Verbindung testen“ mit den (noch nicht gespeicherten) Werten des Reiters."""
        from .. import netshare, prefs
        from .sharews import _Job

        win = self.parent()
        ctrl = getattr(win, "ctrl", None)
        btn = QPushButton(_t("Verbindung testen"))
        out = QLabel()
        out.setWordWrap(True)
        form.addRow(btn, out)
        self._share_job = None

        def test():
            vals = self.pref_values()
            share = netshare.from_settings(lambda k: vals.get(k, prefs.get(k)),
                                           ctrl.backend.ini_value if ctrl else (lambda *a: ""),
                                           getattr(ctrl, "program_dir", os.path.expanduser("~")))
            if not share.host or not share.path:
                out.setText(_t("Server und Ordner eintragen"))
                return
            btn.setEnabled(False)
            out.setText(_t("… verbinde mit {0}").format(share.target))
            job = self._share_job = _Job()

            def done(res, err):
                btn.setEnabled(True)
                out.setText(_t("Fehler: {0}").format(err) if err else
                            _t("OK: {0} Einträge in {1}").format(len(res), share.path))
            job.done.connect(done)
            job.start(lambda: netshare.Client(share).listdir(""))
        btn.clicked.connect(test)

    def _add_check_presets(self, form, widgets):
        """Einstellungen → Prüfungen: Schnellwahl des Umfangs, setzt die Häkchen darunter."""
        from PyQt5.QtWidgets import QCheckBox

        from .. import prefs

        box = QComboBox()
        for key, text in (("", _t("Eigene Auswahl")), ("all", _t("Alles – Maschine, Halter, Werkstück")),
                          ("work", _t("Ohne Maschinenmodell – Werkstück, Halter, Verfahrbereich")),
                          ("basic", _t("Grundprüfungen – Eilgang, Tisch, Verfahrbereich")),
                          ("off", _t("Keine Prüfungen"))):
            box.addItem(text, key)

        def current():
            vals = {k: widgets[k].isChecked() for k in prefs.PRESETS["all"] if isinstance(widgets.get(k), QCheckBox)}
            return next((k for k, p in prefs.PRESETS.items() if p == vals), "")

        def apply(_i):
            key = box.currentData()
            for k, v in prefs.PRESETS.get(key, {}).items():
                w = widgets.get(k)
                if isinstance(w, QCheckBox):
                    w.blockSignals(True)
                    w.setChecked(v)
                    w.blockSignals(False)
            for o in prefs.options():
                if o.requires and isinstance(widgets.get(o.requires), QCheckBox):
                    widgets[o.key].setEnabled(widgets[o.requires].isChecked())

        def sync(*_a):
            box.blockSignals(True)
            box.setCurrentIndex(max(0, box.findData(current())))
            box.blockSignals(False)

        sync()
        box.currentIndexChanged.connect(apply)
        for k in prefs.PRESETS["all"]:
            if isinstance(widgets.get(k), QCheckBox):
                widgets[k].toggled.connect(sync)
        form.insertRow(0, _t("Umfang"), box)
        self.check_preset = box

    def _add_sim_probe(self, form, widgets):
        """Einstellungen → Simulation: „Verbindung prüfen“ mit den eingetragenen (noch nicht gespeicherten) Werten."""
        from PyQt5.QtWidgets import QApplication, QLabel, QPushButton

        btn = QPushButton(_t("Verbindung prüfen"))
        out = QLabel()
        out.setWordWrap(True)
        out.setTextInteractionFlags(Qt.TextSelectableByMouse)

        def run():
            from ..sim.remote import describe_hello, probe

            a = widgets.get("sim_service_address")
            k = widgets.get("sim_service_token")
            out.setStyleSheet("color: gray")
            out.setText(_t("Prüfe …"))
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QApplication.processEvents()
            try:
                hello, err = probe(a.text().strip() if a else "", k.text().strip() if k else "")
            finally:
                QApplication.restoreOverrideCursor()
            if hello is not None:
                out.setStyleSheet("color: #2e8b3a")
                out.setText("✔ " + describe_hello(hello))
            else:
                out.setStyleSheet("color: #c03030")
                out.setText("✘ " + _t("Keine Verbindung: {0}").format(err) + "\n"
                            + _t("Die Oberfläche rechnet dann selbst – die Maschine läuft trotzdem."))

        btn.clicked.connect(run)
        form.addRow(btn, out)
        self.sim_probe = (btn, out)

    def pref_values(self) -> dict:
        from PyQt5.QtWidgets import QCheckBox, QComboBox as _CB, QLineEdit

        out = {}
        for k, w in self.pref_widgets.items():
            if isinstance(w, QCheckBox):
                out[k] = w.isChecked()
            elif isinstance(w, _CB):
                out[k] = w.currentData()
            elif isinstance(w, QLineEdit):
                out[k] = w.text()
            else:
                out[k] = w.value()
        if getattr(self, "gamepad_page", None) is not None:
            out["gamepad_map"] = self.gamepad_page.mapping()
            if self.gamepad_page.calibrations is not None:
                out["gamepad_cal"] = self.gamepad_page.calibrations
        return out


def _restart_note(lang):
    from .. import i18n

    old = i18n._table
    i18n.set_language(lang)            # Frage schon in der neuen Sprache
    text = (_t("Die Sprache wechselt beim Neustart der Oberfläche. LinuxCNC läuft weiter.\n\nJetzt neu starten?"),
            _t("Sprache"))
    i18n._table = old
    return text


class MainWindow(QMainWindow):
    def __init__(self, ctrl: Controller, font_pt=11):
        super().__init__()
        self.ctrl = ctrl
        self.font_pt = font_pt
        self.setWindowTitle(_t("LCNC-Cyclo – LCNC-Cyclo-Oberfläche für LinuxCNC"))
        ctrl.notifier = self._notify
        central = QWidget()
        central.setObjectName("Central")
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.modebar = ModeBar(MODES)
        root.addWidget(self.modebar)
        mid = QVBoxLayout()
        mid.setSpacing(0)
        root.addLayout(mid, 1)
        self.oem = OemBar(ctrl)
        root.addWidget(self.oem)

        self.info = InfoBar()
        mid.addWidget(self.info)
        self.appbar = AppBar()
        mid.addWidget(self.appbar)
        self.stack = CurrentOnlyStack()  # Mindestgröße nur von der gezeigten Betriebsart
        mid.addWidget(self.stack, 1)
        self.fbar = FunctionBar()
        mid.addWidget(self.fbar)

        self.state_listeners = [self.oem]
        self.apps: dict[str, list[Application]] = {}
        self.mode_stack: dict[str, QStackedWidget] = {}
        self._build_modes()

        self.modebar.modeSelected.connect(ctrl.set_mode)
        self.modebar.backRequested.connect(self._back)
        self.modebar.toolRequested.connect(self._tool)
        self.info.helpRequested.connect(self._help)
        self.info.bugRequested.connect(self._bug_report)
        from PyQt5.QtGui import QKeySequence
        from PyQt5.QtWidgets import QShortcut

        QShortcut(QKeySequence("F1"), self, activated=self._help)
        self._setup_matrix()
        self._setup_gamepad()
        self.ctrl.presetter_ask = self._ask_new_tools
        self._setup_pages()
        self.appbar.appSelected.connect(self._app_selected)
        ctrl.modeChanged.connect(self._on_mode)
        ctrl.stateChanged.connect(self._on_state)
        ctrl.docsChanged.connect(self._refresh_program_tabs)
        ctrl.currentDocChanged.connect(self._on_current_doc)
        ctrl.runDocChanged.connect(self._on_run_doc)
        ctrl.docCompiled.connect(self._on_compiled)
        self._history = []
        ctrl.set_mode("start")

    # ------------------------------------------------------------ Aufbau
    def _build_modes(self):
        c = self.ctrl
        # Start
        self._add_mode("start", [Application("startmenu", _t("Startmenü"), [[StartMenuWS(c, MODES)]])])
        # Dateien
        self.files_ws = FilesWS(c, c.program_dir, c.file_roots)
        self.files_ws.openRequested.connect(c.open_in_editor)
        self.share_btns = [fbutton(_t("Vom Server\nholen"), self.files_ws.share_fetch),
                           fbutton(_t("Auf Server\nschreiben"), self.files_ws.share_upload)]
        self.files_app = Application("files", _t("Dateiverwaltung"), [[self.files_ws]], functions=[
            fbutton(_t("Hinzufügen"), c.new_doc),
            fbutton(_t("Öffnen (Programmieren)"), lambda: self._files_open(c.open_in_editor)),
            fbutton(_t("Wählen (Programmlauf)"), lambda: self._files_open(c.select_run_doc)),
            fbutton(_t("Favorit ☆/★"), self.files_ws.toggle_favorite),
            fbutton(_t("Löschen"), self.files_ws.delete_current),
            fbutton(_t("Wieder-\nherstellen"), self.files_ws.restore_current),
            fbutton(_t("Papierkorb\nleeren"), self.files_ws.empty_trash),
            fbutton(_t("Ordner…"), self._choose_dir),
            None,
            *self.share_btns,
        ])
        self._add_mode("files", [self.files_app])
        self._update_share_available()
        c.prefsChanged.connect(self._update_share_available)
        # Tabellen
        self.tool_ws = ToolDbWS(c)
        self.pocket_ws = PocketWS(c)
        self.cut_ws = CutDataWS(c)
        self.tool_ws.changed.connect(self.pocket_ws.fill)
        self.pocket_ws.changed.connect(lambda: (self.tool_ws._mark(), self.tool_ws.fill()))
        self.preset_ws = PresetTableWS(c)
        self.holder_ws = HolderWS(c)
        self.fixture_ws = FixtureWS(c)
        self.mde_ws = MdeWS(c)
        self._add_mode("tables", [Application("tooltable", _t("Werkzeugverwaltung"), [[self.tool_ws]], functions=[
                                      fbutton(_t("Neues\nWerkzeug"), self.tool_ws.new_tool),
                                      fbutton(_t("Kopieren"), self.tool_ws.copy_tool),
                                      fbutton(_t("Löschen"), self.tool_ws.delete_tool),
                                      fbutton(_t("Platz\nzuweisen…"), self.tool_ws.assign_pocket),
                                      fbutton(_t("Werkzeuge\nimportieren…"), self.tool_ws.import_din4000),
                                      fbutton(_t("Messwerte\neinlesen"), c.presetter_read_now),
                                      fbutton(_t("Verwerfen"), self.tool_ws.reload),
                                      fbutton(_t("Speichern"), self.tool_ws.save),
                                  ]),
                                  Application("pockets", _t("Platztabelle"), [[self.pocket_ws]], functions=[
                                      fbutton(_t("Werkzeug\nzuweisen…"), lambda: self.pocket_ws.assign()),
                                      fbutton(_t("Platz leeren"), self.pocket_ws.clear),
                                      None,
                                      fbutton(_t("Werkzeug\neinwechseln"), self._pocket_tool_change),
                                      None,
                                      fbutton(_t("Verwerfen"), self.tool_ws.reload),
                                      fbutton(_t("Speichern"), self.tool_ws.save),
                                  ]),
                                  Application("holders", _t("Halter"), [[self.holder_ws]], functions=[
                                      fbutton(_t("Neuer\nHalter"), lambda: self.holder_ws.new_holder()),
                                      fbutton(_t("Kopieren"), self.holder_ws.copy_holder),
                                      fbutton(_t("Löschen"), self.holder_ws.delete_holder),
                                      fbutton(_t("Importieren\n(STEP/DXF)…"), lambda: self.holder_ws.import_file()),
                                      fbutton(_t("Schnitt-\nstellen…"), self.holder_ws.edit_interfaces),
                                      fbutton(_t("Verwerfen"), self.holder_ws.reload),
                                      fbutton(_t("Speichern"), self.holder_ws.save),
                                  ]),
                                  Application("fixtures", _t("Spannmittel"), [[self.fixture_ws]], functions=[
                                      fbutton(_t("Importieren\n(STEP/STL)…"), lambda: self.fixture_ws.import_file()),
                                      fbutton(_t("Backensatz\nimportieren…"), lambda: self.fixture_ws.import_jaws()),
                                      fbutton(_t("Kopieren"), self.fixture_ws.copy_fixture),
                                      fbutton(_t("Löschen"), self.fixture_ws.delete_fixture),
                                      fbutton(_t("Verwerfen"), self.fixture_ws.reload),
                                      fbutton(_t("Speichern"), self.fixture_ws.save),
                                  ]),
                                  Application("cutdata", _t("Schnittdaten"), [[self.cut_ws]], functions=[
                                      fbutton(_t("Zeile\neinfügen"), self.cut_ws.add_row),
                                      fbutton(_t("Zeile\nlöschen"), self.cut_ws.del_row),
                                      fbutton(_t("Importieren\n(.TAB/.CDT)…"), lambda: self.cut_ws.import_tnc()),
                                      fbutton(_t("Exportieren\n(.TAB)…"), lambda: self.cut_ws.export_tnc()),
                                      None,
                                      fbutton(_t("Verwerfen"), self.cut_ws.reload),
                                      fbutton(_t("Speichern"), self.cut_ws.save),
                                  ]),
                                  Application("mde", _t("MDE / Projekte"), [[self.mde_ws]], functions=[
                                      fbutton(_t("Auf Projekt\nbuchen…"), lambda: self.mde_ws.book_selected()),
                                      fbutton(_t("Buchung\nentfernen"), self.mde_ws.unbook_selected),
                                      None,
                                      fbutton(_t("Neues\nProjekt…"), lambda: self.mde_ws.new_project()),
                                      fbutton(_t("Projekt\nbearbeiten…"), lambda: self.mde_ws.edit_project()),
                                      fbutton(_t("Projekt\nexportieren…"), lambda: self.mde_ws.export_project()),
                                      None,
                                      fbutton(_t("Strompreis\nändern…"), lambda: self.mde_ws.change_tariff()),
                                      fbutton(_t("Aktualisieren"), self.mde_ws.refresh),
                                  ]),
                                  Application("presets", _t("Bezugspunkte"), [[self.preset_ws]], functions=[
                                      fbutton(_t("Bezugspunkt\naktivieren"), self.preset_ws.activate_selected),
                                      fbutton(_t("Zeile\nzurücksetzen"), self.preset_ws.clear_selected),
                                      None,
                                      fbutton(_t("Bezugspunkt\nsetzen"), self._goto_datum_set),
                                  ])])
        # Programmieren
        self.prog_ws = ProgramWS(c)
        self.prog_ws.textChanged.connect(lambda: c.update_text(
            c.current_doc, self.prog_ws.text(),
            defer=not self.prog_ws.dialog_enabled() and not prefs.get("text_live_compile")))
        self.prog_ws.recomputeRequested.connect(self._recompute_program)
        c.stockPreview.connect(lambda d: self.prog_ws.show_stale(bool(getattr(d, "stale", False)))
                               if d is c.current_doc else None)
        c.docCompiled.connect(lambda d: self.prog_ws.show_stale(False) if d is c.current_doc else None)
        self.prog_ws.edit.cursorPositionChanged.connect(self._prog_cursor)
        self.prog_sim = SimulationWS(c)
        c.stockPreview.connect(self.prog_sim.preview_stock)
        self.prog_sim.playLine.connect(self._on_play_line)
        c.findingSelected.connect(self._show_finding)
        self.kbd_ws = KeyboardWS(c, self.prog_ws)
        self.form_ws = CycleFormWS(c, self.prog_ws)
        self.prog_ws.on_cycle_inserted = self.form_ws.start_dialog
        from .cadws import CadWS

        self.cad_ws = CadWS(c, self.prog_ws)
        self.form_ws.on_cad_marker = self.cad_ws.focus_signatures
        self.cad_btn = fbutton(_t("CAD-\nModell"), self._toggle_cad)
        self.prog_app = Application("editor", _t("Programmieren"),
                                    [[self.prog_ws], [self.form_ws, self.prog_sim], [self.cad_ws], [self.kbd_ws]],
                                    hidden=("keyboard", "cad"), functions=[
            fbutton(_t("Hinzufügen"), c.new_doc),
            fbutton(_t("Öffnen…"), self._open_dialog),
            fbutton(_t("Speichern"), lambda: c.save_doc(c.current_doc)),
            fbutton(_t("Schließen"), lambda: c.close_doc(c.current_doc)),
            None,
            fbutton(_t("NC-Funktion\neinfügen"), lambda: self.prog_ws.open_insert("all")),
            fbutton(_t("Programm-\nTest"), self._program_test),
            fbutton(_t("Tastatur"), lambda: self.prog_app.set_visible(self.kbd_ws, self.kbd_ws.isHidden())),
            fbutton(_t("Formular"), lambda: self.prog_app.set_visible(self.form_ws, self.form_ws.isHidden())),
            self.cad_btn,
            fbutton(_t("Satznummern\nneu"), lambda: self.prog_ws.renumber()),
            fbutton(_t("Im Programm-\nlauf wählen"), lambda: c.current_doc and c.select_run_doc(c.current_doc.path)),
        ])
        self._add_mode("program", [self.prog_app])
        self._update_cad_available()
        c.prefsChanged.connect(self._update_cad_available)
        # Manuell
        pos_hand = PositionsWS(c)
        sim_hand = SimulationWS(c, follow_machine=True)
        sim_hand.title = _t("Simulation")
        # zeigt die Werkzeugwege des Programms aus Programmlauf: beim Verfahren sehen, wo es langgeht
        # (Spannschrauben, Pratzen …)
        self.hand_sim = sim_hand
        if getattr(c, "run_doc", None) is not None:
            sim_hand.set_program(c.run_doc)
        self.mdi_ws = ProgramWS(c)
        self.mdi_ws.set_outline_enabled(False)
        self.mdi_ws.title = "MDI"
        self.mdi_ws.set_document(c.mdi_doc)
        self.mdi_ws.textChanged.connect(lambda: c.update_text(c.mdi_doc, self.mdi_ws.text()))
        c.mdi_ws = self.mdi_ws
        self.gmdi_ws = GcodeMdiWS(c)
        self.datum_ws = DatumSetWS(c)
        self.probe_ws = ProbeWS(c)
        self.calib_ws = CalibWS(c)
        self.calib_sim = SimulationWS(c, follow_machine=True)
        self.calib_sim.set_mode("machine") if c.machine is not None else None
        self.probe_res = ProbeResultWS(c)
        mk = fbutton(_t("Dialog"), lambda: self._mdi_kind("h"), checkable=True, checked=True)
        mg = fbutton("G-Code", lambda: self._mdi_kind("ngc"), checkable=True)
        self._mdi_kind_btns = (mk, mg)
        self.jog_app = Application("jog", _t("Handbetrieb"), [[pos_hand, self.datum_ws], [StatusWS(c), sim_hand]],
                                   hidden=("datumset",), functions=self._jog_functions())
        manual_apps = [
            self.jog_app,
            Application("mdi", "MDI", [[PositionsWS(c, compact=True), StatusWS(c)], [self.mdi_ws, self.gmdi_ws]],
                        functions=[
                fbutton(_t("Satz ausführen (NC-Start)"), c.run_mdi_block),
                mk, mg,
                fbutton(_t("Speichern"), lambda: c.save_doc(c.mdi_doc)),
            ]),
            Application("probe", _t("Antasten"), [[self.probe_ws], [PositionsWS(c, compact=True), self.probe_res]],
                        functions=[
                fbutton(_t("Antasten\nstarten"), self.probe_ws.start),
                fbutton(_t("Abbrechen"), c.cancel_probe),
                None,
                fbutton(_t("Bezugspunkt\nsetzen"), self.probe_res.apply),
                fbutton(_t("Kalibrierung\nspeichern"), self.probe_res.save_calibration),
                fbutton(_t("Tastsystem\neinwechseln"), self._probe_tool_change),
                fbutton(_t("Spannmittel-\nlage setzen"), self.probe_res.apply_fixture),
            ]),
            Application("ref", _t("Referenz anfahren"), [[PositionsWS(c)]], functions=[
                fbutton(_t("Alle Achsen"), lambda: c.backend.home(-1)),
                None,
                *[fbutton(_t('Achse {0}').format(a), lambda _=False, j=i: c.backend.home(j)) for i, a in enumerate(c.axes)],
                None,
                fbutton(_t("Park-\nposition"), self._park),
            ]),
            Application("calib", "AMC", [[self.calib_ws], [PositionsWS(c, compact=True), self.calib_sim]],
                        functions=[
                fbutton(_t("Abbrechen"), c.cancel_probe),
                None,
                fbutton(_t("Tastsystem\neinwechseln"), self._probe_tool_change),
            ]),
        ]
        self._add_mode("manual", manual_apps)
        # Programmlauf
        self.run_ws = ProgramWS(c, read_only=True)
        self.run_sim = SimulationWS(c, follow_machine=True)
        sb = fbutton(_t("Einzelsatz"), lambda on: setattr(c, "single_block", on), checkable=True)
        self._single_btn = sb
        self._m1_btn = fbutton(_t("Halt bei M1"), lambda on: c.backend.set_optional_stop(on), checkable=True,
                               checked=c.backend.poll().optional_stop)
        self._add_mode("run", [Application("run", _t("Programmlauf"), [[PositionsWS(c, compact=True), self.run_ws],
                                                                   [self.run_sim, StatusWS(c)]],
                                           hidden=("status",), functions=[
            fbutton(_t("Programm wählen…"), lambda: self._open_dialog(c.select_run_doc)),
            sb,
            self._m1_btn,
            fbutton(_t("Überspringen /"), self._toggle_skip, checkable=True),
            fbutton(_t("GOTO\nSatznummer"), self._goto_block),
            fbutton(_t("Satzvorlauf"), self._block_scan),
            fbutton(_t("Öffnen im\nEditor"), self._run_to_editor),
            fbutton(_t("Interner Stopp"), c.abort_all),
        ])])
        for apps in self.apps.values():
            for a in apps:
                for ws in a.workspaces:
                    self.state_listeners.append(ws)

    def _add_mode(self, key, apps):
        st = CurrentOnlyStack()
        for a in apps:
            st.addWidget(a)
        self.stack.addWidget(st)
        self.apps[key] = apps
        self.mode_stack[key] = st

    def _jog_functions(self):
        c = self.ctrl
        widgets = []
        step = QComboBox()
        step.addItems([_t("kontinuierlich"), "1", "0.1", "0.01", "0.001"])
        step.currentIndexChanged.connect(lambda i: setattr(c, "jog_step", 0.0 if i == 0 else float(step.itemText(i))))
        lab = QLabel(_t(" Schritt:"))
        widgets += [lab, step, None]
        for i, ax in enumerate(c.axes):
            idx = "XYZABCUVW".index(ax)
            for d in (-1, 1):
                b = fbutton(f"{ax}{'+' if d > 0 else '−'}")
                b.setStyleSheet("min-width: 46px; padding: 8px 6px;")
                b.pressed.connect(lambda j=idx, d=d: self._jog(j, d, True))
                b.released.connect(lambda j=idx, d=d: self._jog(j, d, False))
                widgets.append(b)
        widgets += [None, fbutton("T…", self._tool_prompt),
                    fbutton("S…", lambda: self._mdi_prompt(_t("Drehzahl"), "S{} M3")),
                    fbutton(_t("Bezugspunkt\nsetzen"), self._toggle_datum_set),
                    fbutton(_t("Bezugspunkt-\nverwaltung"), self._goto_presets),
                    fbutton(_t("Park-\nposition"), self._park)]
        return widgets

    def _park(self):
        """Softkey Parkposition: Ziel zeigen, bestätigen lassen, anfahren."""
        c = self.ctrl
        target, feed = c.park_target()
        if not target:
            c.notify("error", _t("Keine Parkposition eingestellt (Einstellungen → Bedienung)"))
            return
        pos = " ".join(f"{a}{v:g}" for a, v in target.items())
        how = _t("Vorschub F{0:g}").format(feed) if feed > 0 else _t("Eilgang")
        text = _t("Parkposition G53 {0} anfahren ({1})?\n\nZ fährt zuerst, wenn es nach oben geht, sonst zuletzt."
                  ).format(pos, how)
        if QMessageBox.question(self, _t("Parkposition"), text) == QMessageBox.Yes:
            c.go_park()

    # Programmlauf ---------------------------------------------------------
    def _toggle_skip(self, on):
        c = self.ctrl
        c.cfg.skip_blocks = bool(on)
        for d in c.docs + ([c.run_doc] if c.run_doc and c.run_doc not in c.docs else []):
            c.compile(d)
        c.notify("info", _t("Ausgeblendete Sätze (/) werden übersprungen") if on
                 else _t("Ausgeblendete Sätze (/) werden ausgeführt"))

    def _goto_block(self):
        nr, ok = QInputDialog.getInt(self, _t("GOTO Satznummer"), _t("Satznummer:"), 0, 0, 999999)
        if not ok:
            return
        import re as _re

        for i, ln in enumerate(self.run_ws.text().split("\n")):
            m = _re.match(r"\s*(\d+)\b", ln)
            if m and int(m.group(1)) == nr:
                self.run_ws.goto_line(i)
                return
        self.ctrl.notify("error", _t("Satz {0} nicht gefunden").format(nr))

    def _block_scan(self):
        c = self.ctrl
        line = self.run_ws.current_line()
        try:
            gline, pre, target = c.block_scan_plan(line)
        except ValueError as e:
            c.notify("error", str(e))
            return
        nr = self.run_ws.text().split("\n")[line].strip().split(" ")[0]
        text = (_t("Programm ab Satz {0} starten.").format(nr) + "\n\n"
                + _t("Zuerst wird angefahren (MDI):") + "\n  " + "\n  ".join(pre) + "\n\n"
                + _t("Danach läuft das Programm ab diesem Satz. Override auf niedrige Werte stellen und die "
                     "Anfahrbewegung beobachten.") + "\n\n" + _t("Jetzt starten?"))
        if QMessageBox.question(self, _t("Satzvorlauf"), text) == QMessageBox.Yes:
            c.start_block_scan(line, pre, gline)

    def _run_to_editor(self):
        c = self.ctrl
        if c.run_doc is None:
            c.notify("error", _t("Kein Programm gewählt"))
            return
        line = self.run_ws.current_line()
        c.open_in_editor(c.run_doc.path)
        QTimer.singleShot(0, lambda: self.prog_ws.goto_line(line))

    def _toggle_datum_set(self):
        self.jog_app.set_visible(self.datum_ws, self.datum_ws.isHidden())

    def _goto_datum_set(self):
        c = self.ctrl
        c.set_mode("manual")
        self._select_app("manual", "jog")
        self.jog_app.set_visible(self.datum_ws, True)

    def _goto_presets(self):
        self.ctrl.set_mode("tables")
        self._select_app("tables", "presets")

    def _mdi_kind(self, kind):
        mk, mg = self._mdi_kind_btns
        mk.setChecked(kind == "h")
        mg.setChecked(kind == "ngc")
        self.ctrl.set_mdi_kind(kind)

    def _jog(self, axis, direction, pressed):
        c = self.ctrl
        speed = c.jog_speed if "XYZABCUVW"[axis] in "XYZUVW" else c.jog_speed * 0.3
        if c.jog_step:
            if pressed:
                c.backend.jog_incr(axis, direction, speed, c.jog_step)
        elif pressed:
            c.backend.jog_cont(axis, direction, speed)
        else:
            c.backend.jog_stop(axis)

    def _tool_prompt(self):
        """Werkzeug per Nummer oder Name einwechseln (Werkzeugdatenbank -> Platz)."""
        c = self.ctrl
        v, ok = QInputDialog.getText(self, _t("Werkzeug"), _t("Werkzeugnummer oder Name:"))
        if not ok or not v.strip():
            return
        v = v.strip()
        t = int(v) if v.isdigit() else c.tooldb.names().get(v)
        if t is None:
            c.notify("error", _t("Werkzeug „{0}“ nicht gefunden").format(v))
            return
        t, _notes = c.tooldb.resolve(t)
        p = c.tooldb.pocket_of(t)
        if p is None:
            c.notify("error", _t('Werkzeug {0} ist keinem Platz zugeordnet (Tabellen → Platztabelle)').format(t))
            return
        c.backend.mdi([f"T{p} M6 G43"])

    def _pocket_tool_change(self):
        """Platztabelle: Werkzeug des gewählten Platzes einwechseln, mit Längenkorrektur (T… M6 G43)."""
        c = self.ctrl
        p = self.pocket_ws.selected_pocket()
        t = c.tooldb.pockets.get(p) if p else None
        if t is None:
            c.notify("error", _t("Platz wählen, auf dem ein Werkzeug steht"))
            return
        st = c.backend.poll()
        if not st.machine_on:
            c.notify("error", _t("Maschine nicht eingeschaltet"))
            return
        if st.interp != "idle" or c.probe_busy():
            c.notify("error", _t("Steuerung arbeitet – Werkzeugwechsel jetzt nicht möglich"))
            return
        if getattr(c, "tooldb_dirty", False):
            c.notify("error", _t("Werkzeugdaten erst speichern – sonst kennt LinuxCNC die Änderung nicht"))
            return
        name = (c.tooldb.tools.get(t) or {}).get("NAME", "")
        if st.tool == p:
            text = _t("T{0} „{1}“ (Platz {2}) ist schon eingewechselt.\n\nNur die Längenkorrektur (G43) "
                      "einschalten?").format(t, name, p)
            lines = ["G43"]
        else:
            text = _t("T{0} „{1}“ von Platz {2} einwechseln und Längenkorrektur einschalten?\n\n"
                      "T{2} M6 G43 – die Maschine fährt dafür gegebenenfalls zum Werkzeugwechsel.").format(t, name, p)
            lines = [f"T{p} M6 G43"]
        if QMessageBox.question(self, _t("Werkzeug einwechseln"), text) != QMessageBox.Yes:
            return
        c.backend.mdi(lines)

    def _probe_tool_change(self):
        c = self.ctrl
        t = c.probe_number()
        p = c.tooldb.pocket_of(t) if c.tooldb.tools else t
        if p is None:
            c.notify("error", _t('Werkzeug {0} ist keinem Platz zugeordnet (Tabellen → Platztabelle)').format(t))
            return
        if not c.backend.poll().machine_on:
            c.notify("error", _t("Maschine nicht eingeschaltet"))
            return
        c.backend.mdi([f"T{p} M6 G43"])

    def _mdi_prompt(self, label, template):
        v, ok = QInputDialog.getText(self, label, label + ":")
        if ok and v.strip():
            self.ctrl.backend.mdi([template.format(v.strip())])

    # ------------------------------------------------------------ Ereignisse
    def _on_mode(self, mode):
        if not self._history or self._history[-1] != mode:
            self._history.append(mode)
        self.modebar.set_mode(mode)
        self.stack.setCurrentWidget(self.mode_stack[mode])
        if mode == "program":
            self._refresh_program_tabs()
        else:
            apps = self.apps[mode]
            idx = self.mode_stack[mode].currentIndex()
            self.appbar.set_apps(apps, idx)
            self._app_selected(idx)

    def _app_selected(self, idx):
        mode = self.ctrl.mode
        if mode == "program":
            if 0 <= idx < len(self.ctrl.docs):
                self.ctrl.set_current_doc(self.ctrl.docs[idx])
            app = self.prog_app
        else:
            app = self.apps[mode][idx]
            self.mode_stack[mode].setCurrentIndex(idx)
        self.ctrl.app_key = app.key
        self.appbar.fill_ws_menu(app)
        self.fbar.set_functions(app.functions)
        sub = "" if mode == "program" or len(self.apps[mode]) == 1 else f" – {app.title}"
        self.info.title.setText(MODE_TITLES[mode] + sub)

    def _select_app(self, mode, key):
        """Anwendung einer Betriebsart per Schlüssel wählen (Betriebsart muss aktiv sein)."""
        apps = self.apps[mode]
        idx = next((i for i, a in enumerate(apps) if a.key == key), 0)
        self.mode_stack[mode].setCurrentIndex(idx)
        if self.ctrl.mode == mode:
            self.appbar.set_apps(apps, idx)
            self._app_selected(idx)

    def _refresh_program_tabs(self):
        if self.ctrl.mode != "program":
            return
        docs = self.ctrl.docs
        cur = docs.index(self.ctrl.current_doc) if self.ctrl.current_doc in docs else 0

        class _T:
            def __init__(self, t):
                self.title = t

        self.appbar.set_apps([_T(d.name) for d in docs] or [_T(_t("(kein Programm)"))], cur)
        self.ctrl.app_key = "editor"
        self.appbar.fill_ws_menu(self.prog_app)
        self.fbar.set_functions(self.prog_app.functions)
        self.info.title.setText(_t("Programmieren"))

    def _update_share_available(self):
        """Softkeys Vom Server holen / Auf Server schreiben nur mit eingerichtetem Tauschlaufwerk."""
        on = bool(self.ctrl.share().host)
        for b in self.share_btns:
            b.setProperty("unavailable", not on)
        if getattr(self.ctrl, "mode", None) == "files" and hasattr(self, "fbar"):
            self.fbar.set_functions(self.files_app.functions)

    def _update_cad_available(self):
        """Arbeitsbereich CAD-Modell nur mit eingerichtetem SolidCraft (Einstellungen → CAD)."""
        from ..cad import solidcraft

        on = solidcraft.available()
        self.cad_btn.setProperty("unavailable", not on)
        self.cad_ws.available = on
        if not on and not self.cad_ws.isHidden():
            self.prog_app.set_visible(self.cad_ws, False)
        if getattr(self.ctrl, "mode", None) == "program":
            self.fbar.set_functions(self.prog_app.functions)
            self.appbar.fill_ws_menu(self.prog_app)

    def _toggle_cad(self):
        self.prog_app.set_visible(self.cad_ws, self.cad_ws.isHidden())

    def _program_test(self):
        """Programm-Test: Simulation einblenden und an den Programmanfang setzen (Start in der Simulation)."""
        self.prog_app.set_visible(self.prog_sim, True)
        self.prog_sim.player_reset()

    def _show_finding(self, doc, line, text):
        """Befund angeklickt: Simulation einblenden und an die Stelle springen."""
        if doc is None or doc.trace is None or not doc.trace.moves:
            return
        self.prog_app.set_visible(self.prog_sim, True)
        self.prog_sim.jump_to_finding(doc, line, text)

    def _on_play_line(self, gline):
        doc = self.ctrl.current_doc
        if doc is None:
            return
        self.prog_ws.edit.show_exec(doc.gcode_line_to_source(gline) if gline >= 0 else -1)
        if doc.kind != "ngc":
            self.prog_ws.gview.show_exec(gline)

    def _recompute_program(self):
        c = self.ctrl
        doc = c.current_doc
        if doc is None:
            return
        if self.prog_ws.text() != doc.text:
            c.update_text(doc, self.prog_ws.text())
        c.compile(doc)

    def _prog_cursor(self):
        doc = self.ctrl.current_doc
        if doc is not None:
            self.prog_sim.set_cursor(doc.source_to_gcode_line(self.prog_ws.current_line()))

    def _on_current_doc(self, doc):
        self.prog_ws.set_document(doc)
        self.prog_sim.set_program(doc)
        self._refresh_program_tabs()

    def _on_run_doc(self, doc):
        self.run_ws.set_document(doc)
        self.run_sim.set_program(doc)
        if getattr(self, "hand_sim", None) is not None:
            self.hand_sim.set_program(doc)

    def _on_compiled(self, doc):
        if doc is self.ctrl.current_doc:
            self.prog_ws.show_result(doc.result)
            self.prog_sim.set_program(doc)
        if doc is self.ctrl.mdi_doc:
            self.mdi_ws.show_result(doc.result)
        if doc is self.ctrl.run_doc:
            self.run_sim.set_program(doc)
            if getattr(self, "hand_sim", None) is not None:
                self.hand_sim.set_program(doc)

    def _on_state(self, st):
        for w in self.state_listeners:
            if w.isVisible():
                w.on_state(st)
        # Informationsleiste
        if st.estop:
            self.info.set_chip("machine", _t("NOT-AUS"), "error")
        elif not st.machine_on:
            self.info.set_chip("machine", _t("Maschine AUS"), "warn")
        elif not all(st.homed["XYZABCUVW".index(a)] for a in st.axes):
            self.info.set_chip("machine", _t("Referenz fehlt"), "warn")
        else:
            self.info.set_chip("machine", _t("Bereit"), "ok")
        prog = {"reading": (_t("Programm läuft"), "ok"), "paused": (_t("Unterbrochen"), "warn"),
                "waiting": (_t("Programm läuft"), "ok")}.get(st.interp)
        self.info.set_chip("prog", prog[0] if prog else "", prog[1] if prog else None)
        self.info.set_chip("T", self.ctrl.tool_label(st.tool) if st.tool else "T 0")
        self.info.set_chip("S", f"S {st.spindle_speed:.0f}")
        self.info.set_chip("F", f"F {st.feed_rate:.0f}")
        self.info.set_chip("ov", f"F% {st.feed_override * 100:.0f}  S% {st.spindle_override * 100:.0f}")
        self.info.set_chip("tcp", "TCPM" if st.tcp else "", "ok" if st.tcp else None)
        self.info.backend.setText(st.backend_name)
        # Ausführungscursor
        doc = self.ctrl.run_doc
        line = st.motion_line
        if doc is not None and line != self.ctrl._last_line and line >= 0:
            src = doc.gcode_line_to_source(line)
            if src >= 0:  # Zeilen eingebetteter Zyklen (src -1): Aufrufsatz bleibt markiert
                self.ctrl._last_line = line
                self.run_ws.set_exec_line(src, line)
                self.run_sim.set_progress(line)

    # ------------------------------------------------------------ Eigene Seiten / POSTGUI-HAL
    def _setup_pages(self):
        from .pages import PageManager

        c = self.ctrl
        c.pages = PageManager(c, c.page_files, c.ini_dir, c.page_hal_name,
                              use_hal=not c.backend.name.startswith("Simulation"))
        c.stateChanged.connect(c.pages.on_state)
        relinked = c.pages.ready()
        errors = list(c.pages.errors)
        if not relinked:  # beim Neustart der Oberfläche läuft die POSTGUI-HAL nicht noch einmal
            errors += c.backend.run_postgui()
        for e in errors:
            print(f"cyclo: {e}", file=sys.stderr)
            self._notify("error", e)
        for ws in self.findChildren(StatusWS):
            ws.attach_pages(c.pages)

    def _change_language(self, lang):
        from .. import i18n

        if not lang or lang == i18n.current():
            return
        cur = i18n.current()
        i18n.save_user_language(lang)
        text, title = _restart_note(lang)
        i18n.set_language(cur)
        os.environ["CYCLO_LANG"] = lang
        if QMessageBox.question(self, title, text) == QMessageBox.Yes:
            from . import system

            system.run(self, "gui", confirm=False)

    def _notify(self, kind, text):
        self.info.add_message(kind, text)
        if kind == "error":
            self.statusBar().showMessage("⚠ " + text, 8000)
        else:
            self.statusBar().showMessage(text, 4000)

    def _back(self):
        if len(self._history) > 1:
            self._history.pop()
            self.ctrl.set_mode(self._history.pop())

    def apply_palette(self, pal):
        """Farbschema zur Laufzeit: Anwendung, Editoren (Markierung, Syntaxfarben), Simulation, Tabellen."""
        from PyQt5.QtWidgets import QWidget

        self.ctrl.palette = pal
        theme.apply(QApplication.instance(), pal, self.font_pt)
        for w in self.findChildren(QWidget):
            if hasattr(w, "set_palette"):
                w.set_palette(pal)
        self.ctrl.presetsChanged.emit()

    def _tool(self, key):
        if key == "power":
            from . import system

            system.show(self)
            return
        if key == "settings":
            dlg = SettingsDialog(self, self.ctrl.palette is theme.DARK, self.font_pt)
            jog = getattr(self, "gamepad_jog", None)
            if jog is not None:          # beim Lernen der Belegung nichts verfahren
                jog.suspended = True
                jog.stop_all()
            try:
                ok = dlg.exec_()
            finally:
                if jog is not None:
                    jog.suspended = False
                    jog.latched = True          # erst nach Loslassen wieder fahren
            if not ok and getattr(self, "gamepad", None) is not None:
                from .. import prefs as _prefs

                self.gamepad.set_calibrations(_prefs.get("gamepad_cal") or {})
            if ok:
                from .. import prefs

                try:
                    prefs.set_many(dlg.pref_values())
                except OSError as e:
                    self._notify("error", _t("Einstellungen nicht gespeichert: {0}").format(e))
                self.ctrl.prefsChanged.emit()
                self.font_pt = dlg.font.value()
                dark = dlg.mode.currentIndex() == 1
                self.ctrl.palette = theme.DARK if dark else theme.LIGHT
                self.apply_palette(self.ctrl.palette)
                self._change_language(dlg.lang.currentData())

        elif key == "calc":
            expr, ok = QInputDialog.getText(self, _t("Taschenrechner"), _t("Formel (z. B. 25*SIN(30) + SQRT(16)):"))
            if ok and expr.strip():
                v = try_eval(expr)
                QMessageBox.information(self, _t("Taschenrechner"), f"{expr} = {v:.6g}" if v is not None else _t("Ungültig"))
        elif key == "keyboard":
            self.ctrl.set_mode("program")
            self.prog_app.set_visible(self.kbd_ws, self.kbd_ws.isHidden())
        elif key == "status":
            self.ctrl.set_mode("manual")

    def _ask_new_tools(self, recs):
        """Rückfrage für neue Werkzeuge vom Voreinstellgerät (Typ/Gruppe, Name, Platz)."""
        from . import presetterdlg

        return presetterdlg.ask(self, self.ctrl.tooldb, recs)

    # ------------------------------------------------------------ Gamepad
    def _setup_gamepad(self):
        from PyQt5.QtCore import QTimer

        from .. import prefs
        from . import gamepad

        c = self.ctrl
        dev = os.environ.get("CYCLO_GAMEPAD") or prefs.get("gamepad_device") or "auto"
        self.gamepad = gamepad.Gamepad(dev, self)
        self.gamepad_jog = gamepad.GamepadJogger(c, self.gamepad.state, on_manual=self._gamepad_manual,
                                                 pad=self.gamepad)
        self._apply_gamepad_prefs()
        self.gamepad.changed.connect(lambda cid, _v: self.gamepad_jog.changed(cid))
        self.gamepad.connected.connect(self._gamepad_connected)
        self._gamepad_timer = QTimer(self)
        self._gamepad_timer.timeout.connect(self.gamepad_jog.tick)
        self._gamepad_timer.start(50)
        from .keyjog import KeyJogger

        self.key_jog = KeyJogger(c, self)
        QApplication.instance().installEventFilter(self.key_jog)
        c.prefsChanged.connect(self._apply_gamepad_prefs)
        if self.gamepad.fd is not None:
            self._gamepad_connected(True, self.gamepad.name)

    def _apply_gamepad_prefs(self):
        from .. import prefs

        self.gamepad.set_calibrations(prefs.get("gamepad_cal") or {})
        self.gamepad_jog.configure(mapping=prefs.get("gamepad_map") or {},
                                   enable_required=prefs.get("gamepad_enable"),
                                   rotary_enable=prefs.get("gamepad_rotary_enable"),
                                   deadzone=float(prefs.get("gamepad_deadzone") or 0) / 100.0,
                                   active=prefs.get("gamepad_on"))
        if not os.environ.get("CYCLO_GAMEPAD"):
            self.gamepad.reconfigure(prefs.get("gamepad_device") or "auto")

    def _gamepad_connected(self, on, name):
        if not on:
            self.gamepad_jog.fault(_t("Gamepad getrennt – Bewegung angehalten"))
        if self.gamepad_jog.active:
            self._notify("info", _t("Gamepad verbunden: {0}").format(name) if on else _t("Gamepad getrennt"))

    def _gamepad_manual(self):
        self.ctrl.set_mode("manual")
        self._select_app("manual", "jog")

    # ------------------------------------------------------------ Matrixtastatur
    def _setup_matrix(self):
        from .matrixkbd import KeyDispatcher, MatrixKeyboard

        c = self.ctrl
        self.matrix = None
        if str(c.matrix_device).lower() in ("off", "aus", "0", "none"):
            return
        self.matrix_dispatch = KeyDispatcher(c.matrix_map)
        self.matrix = MatrixKeyboard(c.matrix_device, self)
        self.matrix.key.connect(self._matrix_key)
        self.matrix.pots.connect(self._matrix_pots)
        self.matrix.connected.connect(
            lambda on, info: self._notify("info", _t('Maschinentastatur {0}{1}').format('verbunden: ' if on else 'getrennt', info if on else '')))
        if self.matrix.fd is not None:
            self._notify("info", _t('Maschinentastatur verbunden: {0}').format(self.matrix.path))

    def _matrix_pots(self, f, s):
        self.oem.sliders["F"].setValue(int(f))
        self.oem.sliders["S"].setValue(int(s))

    def _active_program_ws(self):
        c = self.ctrl
        if c.mode == "program":
            return self.prog_ws
        if c.mode == "manual" and c.app_key == "mdi":
            return self.mdi_ws
        return None

    def _type_text(self, text):
        from PyQt5.QtCore import QEvent
        from PyQt5.QtGui import QKeyEvent

        ws = self._active_program_ws()
        if ws is not None and ws.dlg is not None:  # laufender Dialog-Eingabe: in dessen Eingabe
            w = ws.dbar.input
        else:
            w = QApplication.focusWidget()
        if w is None:
            return
        for ch in text:
            code = ord(ch.upper())
            for t in (QEvent.KeyPress, QEvent.KeyRelease):
                QApplication.sendEvent(w, QKeyEvent(t, code, Qt.NoModifier, ch))

    def _matrix_key(self, name, down):
        if not down:
            return
        kind, arg = self.matrix_dispatch.target(name)
        c = self.ctrl
        if kind == "action":
            ws = self._active_program_ws()
            if ws is None:
                self._notify("info", _t('{0}: nur in Programmieren oder MDI').format(arg))
                return
            ws.do_action(arg)
        elif kind == "mode":
            mode, _, sub = arg.partition("/")
            c.set_mode(mode)
            if mode == "manual" and sub:
                self._select_app("manual", sub)
            elif mode == "run":
                single = sub == "single"
                c.single_block = single
                self._single_btn.setChecked(single)
            elif mode == "program" and sub == "test":
                self.prog_app.set_visible(self.prog_sim, True)
                self.prog_sim.player_reset()
        elif kind == "text":
            self._type_text(arg)
        elif kind == "axis":
            i = int(arg)
            if i < len(c.axes):
                self._type_text(c.axes[i])
        elif kind == "fn":
            self._matrix_fn(arg)
        else:
            self._notify("info", _t('Taste {0}: ohne Funktion').format(name))

    def _matrix_fn(self, fn):
        import re

        from PyQt5.QtWidgets import QLineEdit

        ws = self._active_program_ws()
        w = ws.dbar.input if (ws is not None and ws.dlg is not None) else QApplication.focusWidget()
        if fn == "help":
            self._help()
        elif fn in ("settings", "calc"):
            self._tool(fn)
        elif fn == "messages":
            self.info.bell.showMenu()
        elif fn == "actpos":  # Ist-Position übernehmen: Achse in der Eingabe -> aktueller Wert dieser Achse
            if not isinstance(w, QLineEdit):
                return
            t = w.text().rstrip()
            m = re.search(r"(?:^|\s)I?([XYZABCUVW])$", t.upper())
            if not m:
                self._notify("info", _t("Ist-Position übernehmen: zuerst die Achstaste drücken (z. B. X)"))
                return
            ax = m.group(1)
            if ax not in self.ctrl.axes:
                return
            st = self.ctrl.backend.poll()
            v = st.actual["XYZABCUVW".index(ax)]  # Status ist nach XYZABCUVW geordnet
            w.setText(t + f"{v:+.3f}")
        elif fn == "ce" and isinstance(w, QLineEdit):
            w.clear()
        elif fn == "sign" and isinstance(w, QLineEdit):
            t = w.text()
            m = list(re.finditer(r"[+-]?\d*\.?\d+", t))
            if not m:
                w.setText(t + "-")
            else:
                g = m[-1]
                num = g.group(0)
                new = ("+" + num[1:]) if num.startswith("-") else ("-" + num.lstrip("+"))
                w.setText(t[:g.start()] + new + t[g.end():])

    def show_keyboard_test(self):
        from .matrixkbd import KeyboardTestDialog

        KeyboardTestDialog(self.matrix, self.matrix_dispatch, self).exec_()

    def _bug_report(self):
        from .bugreportdlg import open_report

        open_report(self, self.ctrl)

    def _help(self):
        """Hilfe zur aktuellen Betriebsart; im Programmieren mit Zyklus im Formular direkt zum Zyklus."""
        from .help import CHAPTER, show_help

        mode = self.ctrl.mode
        cyc = getattr(self.form_ws, "cycle", None) if mode == "program" else None
        if cyc is not None and getattr(self.form_ws, "block", None) is not None:
            return show_help(self, "07_zyklen.md", f"zyklus-{cyc.number}")
        if mode == "tables" and self.ctrl.app_key == "presets":
            return show_help(self, "06_tabellen.md", "bezugspunkte")
        return show_help(self, CHAPTER.get(mode, "README.md"))

    def _files_open(self, fn):
        p = self.files_ws.current_path()
        if p and os.path.isfile(p):
            fn(p)

    def _open_dialog(self, fn=None):
        p, _ = QFileDialog.getOpenFileName(self, _t("Programm öffnen"), self.ctrl.program_dir,
                                           _t("NC-Programme (*.h *.H *.ngc *.nc);;Alle (*)"))
        if p:
            (fn or self.ctrl.open_in_editor)(p)

    def _choose_dir(self):
        d = QFileDialog.getExistingDirectory(self, _t("Ordner"), self.ctrl.program_dir)
        if d:
            self.files_ws.set_root(d)
