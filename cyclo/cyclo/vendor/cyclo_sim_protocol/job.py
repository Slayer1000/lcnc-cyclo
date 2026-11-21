"""Auftrag (Steuerung -> Dienst): alles, was für eine Simulation nötig ist.

Der Auftrag ist in sich vollständig – der Dienst braucht keinen Zugriff auf die Steuerung.
Längen in mm, Winkel in Grad, Zeiten in Sekunden, Vorschub in mm/min.
Positionen sind 6er-Listen in der Reihenfolge X Y Z A B C (wie der Tracer von LCNC-Cyclo).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from .errors import (
    ProtocolError, as_bool, as_dict, as_int, as_list, as_num, as_str, as_vec, check_keys, opt, req,
)

# Werkzeugtypen wie in lcnc-cyclo ``tooldb.TYPES``; "" = unbekannt (Simulation rät aus Name/Spitzenwinkel)
TOOL_TYPES = {
    "", "endmill", "torus", "ball", "face", "disc", "chamfer", "drill", "center", "reamer", "tap",
    "threadmill", "boring", "engrave", "probe", "other",
}
STOCK_SHAPES = {"box", "cylinder"}
CHECKS = {"limits", "collision", "rapid", "holder", "below"}
SNAPSHOT_MODES = {"none", "toolchange", "lines", "moves"}
GPU_MODES = {"auto", "off", "on"}
ZERO6 = (0.0,) * 6


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _vec6_or_none(v):
    return None if v is None else [float(x) for x in v]


# --------------------------------------------------------------------------- Programm
@dataclass
class Program:
    """Das zu simulierende Programm als **LinuxCNC-G-Code** (Dialog wird vorher in LCNC-Cyclo übersetzt).

    Entweder ``text`` mitschicken (Normalfall) oder nur ``path`` auf der Freigabe ``share`` plus
    ``sha256`` – dann liest der Dienst die Datei selbst und prüft die Prüfsumme.
    ``files``: Unterprogramme, die nicht in ``text`` eingebettet sind (``name.ngc`` -> Inhalt).
    ``name``/``path``/``share`` dienen nur der Anzeige bzw. dem Laden, nicht dem Cache-Schlüssel.
    """

    text: str | None = None
    name: str = ""
    path: str = ""
    share: str = ""
    sha256: str = ""
    files: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.text is not None:
            self.sha256 = _sha256(self.text)

    def to_dict(self) -> dict:
        d = {"name": self.name, "sha256": self.sha256}
        if self.text is not None:
            d["text"] = self.text
        if self.path:
            d["path"], d["share"] = self.path, self.share
        if self.files:
            d["files"] = dict(self.files)
        return d

    @classmethod
    def from_dict(cls, d, path="program") -> "Program":
        d = as_dict(d, path)
        check_keys(d, {"text", "name", "path", "share", "sha256", "files"}, path)
        text = opt(d, "text", as_str, path)
        files = {}
        for k, v in as_dict(d.get("files") or {}, f"{path}.files").items():
            files[k] = as_str(v, f"{path}.files.{k}")
        p = cls(None, opt(d, "name", as_str, path, ""), opt(d, "path", as_str, path, ""),
                opt(d, "share", as_str, path, ""), opt(d, "sha256", as_str, path, ""), files)
        if text is not None:
            p.text = text
            real = _sha256(text)
            if p.sha256 and p.sha256 != real:
                raise ProtocolError("Prüfsumme passt nicht zum Text", f"{path}.sha256")
            p.sha256 = real
        elif not p.path:
            raise ProtocolError("weder text noch path angegeben", path)
        elif len(p.sha256) != 64:
            raise ProtocolError("bei path ist sha256 (64 Hex-Zeichen) Pflicht", f"{path}.sha256")
        return p

    def key_dict(self) -> dict:
        return {"sha256": self.sha256, "files": {k: _sha256(v) for k, v in sorted(self.files.items())}}


# --------------------------------------------------------------------------- Werkzeuge
@dataclass
class Holder:
    """Werkzeughalter für die Halter-Kollision. ``R``/``L``: umhüllender Zylinder (größter Radius,
    Länge ab der Bezugslinie nach unten). ``profile`` (optional): genaue Kontur als Rotationskörper,
    Liste ``[z0, z1, r0, r1]`` – ``z`` ab der Bezugslinie nach unten (≤ 0, z1 < z0), ``r0`` oben, ``r1`` unten
    (gleich = Zylinder, verschieden = Kegel)."""

    R: float
    L: float
    profile: list | None = None

    def to_dict(self):
        d = {"R": self.R, "L": self.L}
        if self.profile:
            d["profile"] = [list(x) for x in self.profile]
        return d

    @classmethod
    def from_dict(cls, d, path):
        d = as_dict(d, path)
        check_keys(d, {"R", "L", "profile"}, path)
        prof = None
        if d.get("profile") is not None:
            prof = []
            for i, row in enumerate(as_list(d["profile"], f"{path}.profile")):
                p = f"{path}.profile[{i}]"
                row = as_list(row, p)
                if len(row) != 4:
                    raise ProtocolError("4 Zahlen erwartet: z0, z1, r0, r1", p)
                z0, z1 = as_num(row[0], p, hi=0), as_num(row[1], p, hi=0)
                r0, r1 = as_num(row[2], p, 0), as_num(row[3], p, 0)
                if z1 > z0:
                    raise ProtocolError("z1 muss unter z0 liegen", p)
                prof.append((z0, z1, r0, r1))
        return cls(as_num(req(d, "R", path), f"{path}.R", 0), as_num(req(d, "L", path), f"{path}.L", 0), prof)


@dataclass
class Tool:
    """Ein Werkzeug, Feldnamen wie in der Werkzeugdatenbank von LCNC-Cyclo.

    ``pocket`` ist die Nummer, die LinuxCNC im G-Code sieht (``T7 M6``; bei LCNC-Cyclo = Platz),
    ``T`` die Werkzeugnummer aus der Datenbank (z. B. 9952) – nur für Anzeige und Meldungen.
    """

    pocket: int
    R: float
    L: float = 0.0
    T: int | None = None
    NAME: str = ""
    TYPE: str = "endmill"
    R2: float = 0.0
    LCUTS: float | None = None
    LU: float | None = None
    T_ANGLE: float | None = None
    DL: float = 0.0
    DR: float = 0.0
    holder: Holder | None = None

    _NUMS = ("R", "L", "R2", "LCUTS", "LU", "T_ANGLE", "DL", "DR")

    def to_dict(self) -> dict:
        d = {"pocket": self.pocket, "T": self.T, "NAME": self.NAME, "TYPE": self.TYPE}
        for k in self._NUMS:
            d[k] = getattr(self, k)
        d["holder"] = self.holder.to_dict() if self.holder else None
        return d

    @classmethod
    def from_dict(cls, d, path) -> "Tool":
        d = as_dict(d, path)
        check_keys(d, {"pocket", "T", "NAME", "TYPE", "holder", *cls._NUMS}, path)
        t = cls(
            pocket=as_int(req(d, "pocket", path), f"{path}.pocket", 0),
            R=as_num(req(d, "R", path), f"{path}.R", 0),
            L=opt(d, "L", as_num, path, 0.0),
            T=opt(d, "T", as_int, path, None, lo=0),
            NAME=opt(d, "NAME", as_str, path, ""),
            TYPE=opt(d, "TYPE", as_str, path, "endmill", choices=TOOL_TYPES),
            R2=opt(d, "R2", as_num, path, 0.0, lo=0),
            LCUTS=opt(d, "LCUTS", as_num, path, None, lo=0),
            LU=opt(d, "LU", as_num, path, None, lo=0),
            T_ANGLE=opt(d, "T_ANGLE", as_num, path, None, lo=0, hi=180),
            DL=opt(d, "DL", as_num, path, 0.0),
            DR=opt(d, "DR", as_num, path, 0.0),
            holder=Holder.from_dict(d["holder"], f"{path}.holder") if d.get("holder") else None,
        )
        if t.R2 > t.R:
            raise ProtocolError("Eckenradius R2 größer als Radius R", f"{path}.R2")
        return t

    def key_dict(self) -> dict:
        d = self.to_dict()
        d.pop("NAME"), d.pop("T")  # Name und Datenbanknummer ändern das Ergebnis nicht
        return d


# --------------------------------------------------------------------------- Rohteil
@dataclass
class Stock:
    """Rohteil wie ``BLK FORM`` in LCNC-Cyclo (``Translator.stock``), Werkstückkoordinaten.

    ``box``: ``min``/``max``. ``cylinder``: zusätzlich ``center``, ``r``, Innenradius ``ri`` (Rohr)
    und Achse ``rot`` (X/Y/Z); ``min``/``max`` sind dann die Hüllquader-Ecken.
    """

    min: tuple
    max: tuple
    shape: str = "box"
    axis: str = "Z"
    center: tuple | None = None
    r: float | None = None
    ri: float = 0.0
    rot: str = "Z"

    def to_dict(self) -> dict:
        d = {"shape": self.shape, "axis": self.axis, "min": list(self.min), "max": list(self.max)}
        if self.shape == "cylinder":
            d.update(center=list(self.center), r=self.r, ri=self.ri, rot=self.rot)
        return d

    @classmethod
    def from_dict(cls, d, path="stock") -> "Stock":
        d = as_dict(d, path)
        check_keys(d, {"shape", "axis", "min", "max", "center", "r", "ri", "rot"}, path)
        s = cls(
            min=as_vec(req(d, "min", path), f"{path}.min", 3),
            max=as_vec(req(d, "max", path), f"{path}.max", 3),
            shape=opt(d, "shape", as_str, path, "box", choices=STOCK_SHAPES),
            axis=opt(d, "axis", as_str, path, "Z", choices={"X", "Y", "Z"}),
        )
        for i, a in enumerate("XYZ"):
            if s.max[i] <= s.min[i]:
                raise ProtocolError(f"max.{a} muss größer als min.{a} sein", f"{path}.max")
        if s.shape == "cylinder":
            s.center = as_vec(req(d, "center", path), f"{path}.center", 3)
            s.r = as_num(req(d, "r", path), f"{path}.r", 0)
            s.ri = opt(d, "ri", as_num, path, 0.0, lo=0)
            s.rot = opt(d, "rot", as_str, path, "Z", choices={"X", "Y", "Z"})
            if s.ri >= s.r:
                raise ProtocolError("Innenradius ri muss kleiner als r sein", f"{path}.ri")
        return s

    def to_cyclo(self) -> dict:
        """Als Dict, wie es ``ZMap.from_stock_dict`` in lcnc-cyclo erwartet."""
        d = {"min": self.min, "max": self.max, "axis": self.axis}
        if self.shape == "cylinder":
            d.update(shape="cylinder", center=self.center, r=self.r, ri=self.ri, rot=self.rot)
        return d

    key_dict = to_dict


# --------------------------------------------------------------------------- Nullpunkte
@dataclass
class Offsets:
    """Nullpunkte G54…G59.3 (Index 0…8 = Zeilen der Bezugspunkttabelle) mit Grunddrehung ``rot``,
    aktiver Index und G92-Verschiebung. Jede Zeile: X Y Z A B C."""

    work: list = field(default_factory=lambda: [ZERO6] * 9)
    rot: list = field(default_factory=lambda: [0.0] * 9)
    active: int = 0
    g92: tuple = ZERO6

    def to_dict(self) -> dict:
        return {"work": [list(w) for w in self.work], "rot": list(self.rot), "active": self.active,
                "g92": list(self.g92)}

    @classmethod
    def from_dict(cls, d, path="offsets") -> "Offsets":
        d = as_dict(d, path)
        check_keys(d, {"work", "rot", "active", "g92"}, path)
        work = [as_vec(w, f"{path}.work[{i}]", 6) for i, w in enumerate(as_list(req(d, "work", path), f"{path}.work"))]
        if len(work) != 9:
            raise ProtocolError(f"9 Nullpunkte (G54…G59.3) erwartet, {len(work)} erhalten", f"{path}.work")
        rot = d.get("rot")
        rot = [0.0] * 9 if rot is None else list(as_vec(rot, f"{path}.rot", 9))
        return cls(work, rot, opt(d, "active", as_int, path, 0, lo=0, hi=8),
                   opt(d, "g92", as_vec, path, ZERO6, n=6))

    key_dict = to_dict


# --------------------------------------------------------------------------- Maschine
@dataclass
class Machine:
    """Welche Maschine simuliert wird.

    ``model`` ist der Schlüssel aus ``cyclo.machines.MACHINES`` (z. B. ``mikron``); der Dienst hat
    dieselben Maschinenmodelle. ``model_sha256`` (Prüfsumme über die Modelldateien) erkennt, ob
    Steuerung und Dienst verschiedene Stände haben. Die übrigen Felder sind die Werte der laufenden
    Konfiguration (INI/HAL) und überschreiben die Vorgaben des Modells.
    """

    model: str
    kinematics: str = ""
    axes: str = "XYZ"
    limits: dict = field(default_factory=dict)
    pivot_length: float | None = None
    b_direction: float = 1.0
    fixture_height: float | None = None
    model_sha256: str = ""

    def to_dict(self) -> dict:
        return {"model": self.model, "kinematics": self.kinematics, "axes": self.axes,
                "limits": {k: list(v) for k, v in sorted(self.limits.items())},
                "pivot_length": self.pivot_length, "b_direction": self.b_direction,
                "fixture_height": self.fixture_height, "model_sha256": self.model_sha256}

    @classmethod
    def from_dict(cls, d, path="machine") -> "Machine":
        d = as_dict(d, path)
        check_keys(d, {"model", "kinematics", "axes", "limits", "pivot_length", "b_direction",
                       "fixture_height", "model_sha256"}, path)
        axes = opt(d, "axes", as_str, path, "XYZ")
        if not axes or any(a not in "XYZABCUVW" for a in axes) or len(set(axes)) != len(axes):
            raise ProtocolError(f"ungültige Achsliste {axes!r}", f"{path}.axes")
        limits = {}
        for a, v in as_dict(d.get("limits") or {}, f"{path}.limits").items():
            if a not in axes:
                raise ProtocolError(f"Achse {a} nicht in axes", f"{path}.limits.{a}")
            lo, hi = as_vec(v, f"{path}.limits.{a}", 2)
            if hi < lo:
                raise ProtocolError("max kleiner als min", f"{path}.limits.{a}")
            limits[a] = (lo, hi)
        bdir = opt(d, "b_direction", as_num, path, 1.0)
        if bdir not in (1.0, -1.0):
            raise ProtocolError("nur 1 oder -1 erlaubt", f"{path}.b_direction")
        return cls(as_str(req(d, "model", path), f"{path}.model"), opt(d, "kinematics", as_str, path, ""),
                   axes, limits, opt(d, "pivot_length", as_num, path, None, lo=0), bdir,
                   opt(d, "fixture_height", as_num, path, None, lo=0), opt(d, "model_sha256", as_str, path, ""))

    key_dict = to_dict


# --------------------------------------------------------------------------- Startzustand
@dataclass
class Start:
    """Zustand vor dem ersten Satz: Position (Maschinenkoordinaten, X Y Z A B C), eingewechseltes
    Werkzeug (``pocket``, 0 = keins), ob TCP (M428) aktiv ist und Startwerte nummerierter Parameter
    (``params``, z. B. G28/G30-Positionen #5161…#5166, #5181…#5186 aus der Parameterdatei).
    Ohne Position nimmt der Dienst wie der Tracer den ersten Punkt als Start an."""

    position: tuple | None = None
    tool: int = 0
    tcp: bool = False
    params: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"position": _vec6_or_none(self.position), "tool": self.tool, "tcp": self.tcp,
                "params": {str(k): v for k, v in sorted(self.params.items())}}

    @classmethod
    def from_dict(cls, d, path="start") -> "Start":
        d = as_dict(d, path)
        check_keys(d, {"position", "tool", "tcp", "params"}, path)
        params = {}
        for k, v in as_dict(d.get("params") or {}, f"{path}.params").items():
            if not k.isdigit() or not 1 <= int(k) <= 5999:
                raise ProtocolError("Parameternummer 1…5999 erwartet", f"{path}.params.{k}")
            params[int(k)] = as_num(v, f"{path}.params.{k}")
        return cls(opt(d, "position", as_vec, path, None, n=6), opt(d, "tool", as_int, path, 0, lo=0),
                   opt(d, "tcp", as_bool, path, False), params)

    key_dict = to_dict


# --------------------------------------------------------------------------- Einstellungen
@dataclass
class Settings:
    """Wie genau und was gerechnet wird. Alles hier ändert das Ergebnis und zählt zum Cache-Schlüssel.

    ``resolution``: Rasterweite des Höhenfelds in mm (``None`` = automatisch über ``max_cells``).
    ``snapshots``: Zwischenstände bei jedem Werkzeugwechsel, alle ``snapshot_lines`` Zeilen, keine – oder
    ``moves``: alle ``snapshot_moves`` Bewegungen als **Änderung** zum vorigen Stand (``heightfield_delta``),
    für Programm-Test und Live-Anzeige beim Fräsen.
    ``gpu``: ``auto`` = Vulkan nutzen, wenn vorhanden; ``off`` = nur CPU; ``on`` = Fehler ohne GPU.
    """

    resolution: float | None = None
    max_cells: int = 220_000
    checks: tuple = ("limits", "collision", "rapid", "holder", "below")
    snapshots: str = "toolchange"
    snapshot_lines: int = 500
    snapshot_moves: int = 1
    rapid_mm_min: float = 10000.0
    toolchange_s: float = 10.0
    gpu: str = "auto"

    def to_dict(self) -> dict:
        return {"resolution": self.resolution, "max_cells": self.max_cells, "checks": sorted(self.checks),
                "snapshots": self.snapshots, "snapshot_lines": self.snapshot_lines,
                "snapshot_moves": self.snapshot_moves,
                "rapid_mm_min": self.rapid_mm_min, "toolchange_s": self.toolchange_s, "gpu": self.gpu}

    @classmethod
    def from_dict(cls, d, path="settings") -> "Settings":
        d = as_dict(d, path)
        check_keys(d, {"resolution", "max_cells", "checks", "snapshots", "snapshot_lines", "snapshot_moves",
                       "rapid_mm_min",
                       "toolchange_s", "gpu"}, path)
        s = cls()
        s.resolution = opt(d, "resolution", as_num, path, None, lo=0.01, hi=50)
        s.max_cells = opt(d, "max_cells", as_int, path, s.max_cells, lo=1000, hi=200_000_000)
        if d.get("checks") is not None:
            s.checks = tuple(sorted({as_str(c, f"{path}.checks[{i}]", choices=CHECKS)
                                     for i, c in enumerate(as_list(d["checks"], f"{path}.checks"))}))
        s.snapshots = opt(d, "snapshots", as_str, path, s.snapshots, choices=SNAPSHOT_MODES)
        s.snapshot_lines = opt(d, "snapshot_lines", as_int, path, s.snapshot_lines, lo=1)
        s.snapshot_moves = opt(d, "snapshot_moves", as_int, path, s.snapshot_moves, lo=1)
        s.rapid_mm_min = opt(d, "rapid_mm_min", as_num, path, s.rapid_mm_min, lo=1)
        s.toolchange_s = opt(d, "toolchange_s", as_num, path, s.toolchange_s, lo=0)
        s.gpu = opt(d, "gpu", as_str, path, s.gpu, choices=GPU_MODES)
        return s

    key_dict = to_dict


# --------------------------------------------------------------------------- Auftrag
@dataclass
class Job:
    job_id: str
    program: Program
    machine: Machine
    tools: list = field(default_factory=list)
    stock: Stock | None = None
    offsets: Offsets = field(default_factory=Offsets)
    start: Start = field(default_factory=Start)
    settings: Settings = field(default_factory=Settings)
    client: str = ""

    def tool(self, pocket: int) -> Tool | None:
        return next((t for t in self.tools if t.pocket == pocket), None)

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id, "client": self.client,
            "program": self.program.to_dict(), "machine": self.machine.to_dict(),
            "tools": [t.to_dict() for t in sorted(self.tools, key=lambda t: t.pocket)],
            "stock": self.stock.to_dict() if self.stock else None,
            "offsets": self.offsets.to_dict(), "start": self.start.to_dict(),
            "settings": self.settings.to_dict(),
        }

    @classmethod
    def from_dict(cls, d, path="") -> "Job":
        d = as_dict(d, path or "job")
        check_keys(d, {"job_id", "client", "program", "machine", "tools", "stock", "offsets", "start",
                       "settings"}, path)

        def sub(key):
            return f"{path}.{key}" if path else key

        job_id = as_str(req(d, "job_id", path), sub("job_id"))
        if not job_id or len(job_id) > 64:
            raise ProtocolError("1…64 Zeichen erwartet", sub("job_id"))
        tools = [Tool.from_dict(t, f"{sub('tools')}[{i}]")
                 for i, t in enumerate(as_list(d.get("tools") or [], sub("tools")))]
        seen = set()
        for i, t in enumerate(tools):
            if t.pocket in seen:
                raise ProtocolError(f"Nummer {t.pocket} doppelt", f"{sub('tools')}[{i}].pocket")
            seen.add(t.pocket)
        job = cls(
            job_id=job_id,
            program=Program.from_dict(req(d, "program", path), sub("program")),
            machine=Machine.from_dict(req(d, "machine", path), sub("machine")),
            tools=tools,
            stock=Stock.from_dict(d["stock"], sub("stock")) if d.get("stock") else None,
            offsets=Offsets.from_dict(d["offsets"], sub("offsets")) if d.get("offsets") else Offsets(),
            start=Start.from_dict(d["start"], sub("start")) if d.get("start") else Start(),
            settings=Settings.from_dict(d["settings"], sub("settings")) if d.get("settings") else Settings(),
            client=opt(d, "client", as_str, path, ""),
        )
        if job.start.tool and job.tool(job.start.tool) is None:
            raise ProtocolError(f"Werkzeug {job.start.tool} nicht in tools", sub("start.tool"))
        return job

    def key_dict(self) -> dict:
        """Alles, was das Ergebnis beeinflusst – ohne Auftragsnummer, Absender und Anzeigenamen."""
        return {
            "program": self.program.key_dict(), "machine": self.machine.key_dict(),
            "tools": [t.key_dict() for t in sorted(self.tools, key=lambda t: t.pocket)],
            "stock": self.stock.key_dict() if self.stock else None,
            "offsets": self.offsets.key_dict(), "start": self.start.key_dict(),
            "settings": self.settings.key_dict(),
        }

    def key(self, engine: str = "") -> str:
        from .checksum import job_key

        return job_key(self, engine)
