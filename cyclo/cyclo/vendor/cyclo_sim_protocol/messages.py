"""Nachrichten zwischen Steuerung (Client) und Dienst (Server).

Jede Nachricht ist ein JSON-Objekt mit ``type``; große Daten (Höhenfeld, Netz) hängen als Binärteil
am selben Rahmen (siehe ``framing``). Ablauf:

    Client                          Server
    hello ───────────────────────▶
          ◀─────────────────────── hello      (Version, Fähigkeiten, GPU)
    job ─────────────────────────▶
          ◀─────────────────────── accepted   (Schlüssel, aus Cache?)
          ◀─────────────────────── progress … / finding … / snapshot …
          ◀─────────────────────── result     (Ende, auch bei Fehlern im Programm)
    cancel ──────────────────────▶            (jederzeit) -> error code "cancelled"
    ping ────────────────────────▶ ◀── pong
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .errors import (
    ProtocolError, as_bool, as_dict, as_int, as_list, as_num, as_str, as_vec, check_keys, opt, req,
)
from .job import Job

FINDING_KINDS = {
    "limit",      # Endschalter / Verfahrbereich
    "collision",  # Maschinenbauteile, Spannmittel
    "rapid",      # Eilgang im Material
    "holder",     # Schaft/Halter berührt das Werkstück
    "below",      # Werkzeug unter Rohteilunterkante (Tisch)
    "program",    # Fehler im Programm (Interpreter)
}
PHASES = {"queued", "interpret", "remove", "check", "done"}
ERROR_CODES = {"protocol", "version", "denied", "bad_job", "busy", "cancelled", "no_gpu", "internal"}

_REGISTRY: dict = {}


def _register(cls):
    _REGISTRY[cls.TYPE] = cls
    return cls


def _job_id(d, path):
    return as_str(req(d, "job_id", path), f"{path}.job_id")


@_register
@dataclass
class Hello:
    """Erste Nachricht beider Seiten. ``features`` z. B. ``heightfield``, ``vulkan``, ``cache``.
    ``token``: Zugangsschlüssel des Clients für den Netzbetrieb (nur Client -> Server, sonst leer).
    ``quality``: Empfehlung des Dienstes aus seinem Leistungstest (nur Server), z. B.
    ``{"max_cells": 4000000, "levels": […], "ziel_s": 2, "date": "…", "schaetzung": {"220000": 0.4, …}}``."""

    TYPE = "hello"
    role: str
    name: str
    protocol: int
    engine: str = ""
    features: list = field(default_factory=list)
    gpu: str = ""
    token: str = ""
    quality: dict = field(default_factory=dict)

    def to_dict(self):
        d = {"type": self.TYPE, "role": self.role, "name": self.name, "protocol": self.protocol,
             "engine": self.engine, "features": list(self.features), "gpu": self.gpu}
        if self.token:
            d["token"] = self.token
        if self.quality:
            d["quality"] = dict(self.quality)
        return d

    @property
    def recommended_cells(self) -> int | None:
        v = self.quality.get("max_cells") if isinstance(self.quality, dict) else None
        return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 1000 <= v <= 200_000_000 else None

    def __repr__(self):  # Schlüssel nie in Logs
        return (f"Hello(role={self.role!r}, name={self.name!r}, protocol={self.protocol}, engine={self.engine!r}, "
                f"token={'***' if self.token else ''!r})")

    @classmethod
    def from_dict(cls, d, path="hello"):
        check_keys(d, {"type", "role", "name", "protocol", "engine", "features", "gpu", "token", "quality"}, path)
        return cls(as_str(req(d, "role", path), f"{path}.role", choices={"client", "server"}),
                   as_str(req(d, "name", path), f"{path}.name"),
                   as_int(req(d, "protocol", path), f"{path}.protocol", 1),
                   opt(d, "engine", as_str, path, ""),
                   [as_str(x, f"{path}.features[{i}]") for i, x in enumerate(as_list(d.get("features") or [], f"{path}.features"))],
                   opt(d, "gpu", as_str, path, ""), opt(d, "token", as_str, path, ""),
                   as_dict(d.get("quality") or {}, f"{path}.quality"))


@_register
@dataclass
class JobMessage:
    TYPE = "job"
    job: Job

    def to_dict(self):
        return {"type": self.TYPE, "job": self.job.to_dict()}

    @classmethod
    def from_dict(cls, d, path="job"):
        check_keys(d, {"type", "job"}, path)
        return cls(Job.from_dict(req(d, "job", path), f"{path}.job"))


@_register
@dataclass
class Cancel:
    TYPE = "cancel"
    job_id: str

    def to_dict(self):
        return {"type": self.TYPE, "job_id": self.job_id}

    @classmethod
    def from_dict(cls, d, path="cancel"):
        check_keys(d, {"type", "job_id"}, path)
        return cls(_job_id(d, path))


@_register
@dataclass
class Accepted:
    """Auftrag angenommen. ``cached``: Ergebnis liegt schon vor und folgt sofort."""

    TYPE = "accepted"
    job_id: str
    key: str
    cached: bool = False
    queue: int = 0  # Aufträge vor diesem

    def to_dict(self):
        return {"type": self.TYPE, "job_id": self.job_id, "key": self.key, "cached": self.cached, "queue": self.queue}

    @classmethod
    def from_dict(cls, d, path="accepted"):
        check_keys(d, {"type", "job_id", "key", "cached", "queue"}, path)
        return cls(_job_id(d, path), as_str(req(d, "key", path), f"{path}.key"),
                   opt(d, "cached", as_bool, path, False), opt(d, "queue", as_int, path, 0, lo=0))


@_register
@dataclass
class Progress:
    TYPE = "progress"
    job_id: str
    percent: float
    phase: str
    line: int = 0  # G-Code-Zeile, bis zu der gerechnet ist

    def to_dict(self):
        return {"type": self.TYPE, "job_id": self.job_id, "percent": self.percent, "phase": self.phase,
                "line": self.line}

    @classmethod
    def from_dict(cls, d, path="progress"):
        check_keys(d, {"type", "job_id", "percent", "phase", "line"}, path)
        return cls(_job_id(d, path), as_num(req(d, "percent", path), f"{path}.percent", 0, 100),
                   as_str(req(d, "phase", path), f"{path}.phase", choices=PHASES),
                   opt(d, "line", as_int, path, 0, lo=0))


@_register
@dataclass
class Finding:
    """Ein Befund. ``line`` ist die Zeile im G-Code (``program.text``); die Zuordnung zum
    Dialogsatz macht die Steuerung über ihre ``blockmap``. ``position``: Maschinenkoordinaten."""

    TYPE = "finding"
    job_id: str
    kind: str
    line: int
    text: str
    position: tuple | None = None
    tool: int = 0
    parts: list = field(default_factory=list)  # beteiligte Bauteile, z. B. ["Kopf", "Tisch"]

    def to_dict(self):
        return {"type": self.TYPE, "job_id": self.job_id, "kind": self.kind, "line": self.line, "text": self.text,
                "position": list(self.position) if self.position else None, "tool": self.tool,
                "parts": list(self.parts)}

    @classmethod
    def from_dict(cls, d, path="finding"):
        check_keys(d, {"type", "job_id", "kind", "line", "text", "position", "tool", "parts"}, path)
        return cls(_job_id(d, path), as_str(req(d, "kind", path), f"{path}.kind", choices=FINDING_KINDS),
                   as_int(req(d, "line", path), f"{path}.line", 0), as_str(req(d, "text", path), f"{path}.text"),
                   opt(d, "position", as_vec, path, None, n=6), opt(d, "tool", as_int, path, 0, lo=0),
                   [as_str(x, f"{path}.parts[{i}]") for i, x in enumerate(as_list(d.get("parts") or [], f"{path}.parts"))])


@_register
@dataclass
class Snapshot:
    """Zwischenstand des Werkstücks nach Bewegung ``move`` (Zeilen ``line_from``…``line_to``).

    ``format`` beschreibt den Binärteil: ``heightfield`` (ganzes Höhenfeld, siehe ``heightfield.py``) oder
    ``heightfield_delta`` (nur das geänderte Rechteck gegenüber dem vorigen Zwischenstand bzw. dem
    Rohteil); Metadaten in ``meta``. Später: ``mesh``. ``final`` = Endzustand.
    """

    TYPE = "snapshot"
    job_id: str
    index: int
    move: int
    line_from: int
    line_to: int
    tool: int
    format: str
    meta: dict
    final: bool = False

    def to_dict(self):
        return {"type": self.TYPE, "job_id": self.job_id, "index": self.index, "move": self.move,
                "line_from": self.line_from, "line_to": self.line_to, "tool": self.tool, "format": self.format,
                "meta": dict(self.meta), "final": self.final}

    @classmethod
    def from_dict(cls, d, path="snapshot"):
        check_keys(d, {"type", "job_id", "index", "move", "line_from", "line_to", "tool", "format", "meta",
                       "final"}, path)
        s = cls(_job_id(d, path), as_int(req(d, "index", path), f"{path}.index", 0),
                as_int(req(d, "move", path), f"{path}.move", 0),
                as_int(req(d, "line_from", path), f"{path}.line_from", 0),
                as_int(req(d, "line_to", path), f"{path}.line_to", 0),
                opt(d, "tool", as_int, path, 0, lo=0),
                as_str(req(d, "format", path), f"{path}.format", choices={"heightfield", "heightfield_delta", "mesh"}),
                as_dict(req(d, "meta", path), f"{path}.meta"), opt(d, "final", as_bool, path, False))
        if s.line_to < s.line_from:
            raise ProtocolError("line_to kleiner als line_from", f"{path}.line_to")
        return s


@_register
@dataclass
class Result:
    """Ende eines Auftrags. ``ok`` = gerechnet (Befunde können trotzdem da sein);
    ``ok = false`` mit ``errors`` z. B. bei Interpreterfehler."""

    TYPE = "result"
    job_id: str
    key: str
    ok: bool
    runtime_s: float = 0.0
    tool_times: dict = field(default_factory=dict)  # Werkzeug (pocket, als Text) -> Sekunden im Eingriff
    moves: int = 0
    findings: int = 0
    snapshots: int = 0
    bounds: list | None = None  # [[minx,miny,minz],[maxx,maxy,maxz]] der Vorschubbewegungen
    errors: list = field(default_factory=list)
    compute_s: float = 0.0  # Rechenzeit im Dienst

    def to_dict(self):
        return {"type": self.TYPE, "job_id": self.job_id, "key": self.key, "ok": self.ok,
                "runtime_s": self.runtime_s, "tool_times": {str(k): v for k, v in self.tool_times.items()},
                "moves": self.moves, "findings": self.findings, "snapshots": self.snapshots,
                "bounds": self.bounds, "errors": list(self.errors), "compute_s": self.compute_s}

    @classmethod
    def from_dict(cls, d, path="result"):
        check_keys(d, {"type", "job_id", "key", "ok", "runtime_s", "tool_times", "moves", "findings",
                       "snapshots", "bounds", "errors", "compute_s"}, path)
        tt = {}
        for k, v in as_dict(d.get("tool_times") or {}, f"{path}.tool_times").items():
            if not k.isdigit():
                raise ProtocolError("Werkzeugnummer als Text erwartet", f"{path}.tool_times.{k}")
            tt[k] = as_num(v, f"{path}.tool_times.{k}", 0)
        bounds = d.get("bounds")
        if bounds is not None:
            b = as_list(bounds, f"{path}.bounds")
            if len(b) != 2:
                raise ProtocolError("[min, max] erwartet", f"{path}.bounds")
            bounds = [list(as_vec(b[0], f"{path}.bounds[0]", 3)), list(as_vec(b[1], f"{path}.bounds[1]", 3))]
        return cls(_job_id(d, path), as_str(req(d, "key", path), f"{path}.key"),
                   as_bool(req(d, "ok", path), f"{path}.ok"), opt(d, "runtime_s", as_num, path, 0.0, lo=0), tt,
                   opt(d, "moves", as_int, path, 0, lo=0), opt(d, "findings", as_int, path, 0, lo=0),
                   opt(d, "snapshots", as_int, path, 0, lo=0), bounds,
                   [as_str(x, f"{path}.errors[{i}]") for i, x in enumerate(as_list(d.get("errors") or [], f"{path}.errors"))],
                   opt(d, "compute_s", as_num, path, 0.0, lo=0))


@_register
@dataclass
class Error:
    """Fehler des Dienstes (nicht des Programms – die kommen als ``finding`` kind ``program``)."""

    TYPE = "error"
    code: str
    text: str
    job_id: str | None = None

    def to_dict(self):
        return {"type": self.TYPE, "code": self.code, "text": self.text, "job_id": self.job_id}

    @classmethod
    def from_dict(cls, d, path="error"):
        check_keys(d, {"type", "code", "text", "job_id"}, path)
        return cls(as_str(req(d, "code", path), f"{path}.code", choices=ERROR_CODES),
                   as_str(req(d, "text", path), f"{path}.text"), opt(d, "job_id", as_str, path, None))


@_register
@dataclass
class Ping:
    TYPE = "ping"
    seq: int = 0

    def to_dict(self):
        return {"type": self.TYPE, "seq": self.seq}

    @classmethod
    def from_dict(cls, d, path="ping"):
        check_keys(d, {"type", "seq"}, path)
        return cls(opt(d, "seq", as_int, path, 0, lo=0))


@_register
@dataclass
class Pong(Ping):
    TYPE = "pong"


def message_from_dict(d):
    """Nachricht anhand von ``type`` einlesen und prüfen."""
    d = as_dict(d, "message")
    typ = as_str(req(d, "type"), "type")
    cls = _REGISTRY.get(typ)
    if cls is None:
        raise ProtocolError(f"unbekannter Nachrichtentyp {typ!r}", "type")
    return cls.from_dict(d, typ)
