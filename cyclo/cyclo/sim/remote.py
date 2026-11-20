"""Abtragssimulation im Simulationsdienst cyclo-simd rechnen lassen (statt im Oberflächen-Prozess).

Der Dienst läuft als eigener Prozess – auf diesem Rechner, einem Zusatzrechner oder einem Server
(github.com/Slayer1000/cyclo-simd). Die Oberfläche schickt nur einen Auftrag und zeigt das Ergebnis:
die Steuerung wird nicht ausgebremst.

Grundregel: Die Steuerung hängt nie vom Dienst ab. Ist er nicht erreichbar oder meldet einen
Fehler, rechnet die Oberfläche wie bisher selbst (``SimulationWS._compute_zmap``).

Hier ohne Qt: ``RemoteSim`` arbeitet in einem Hintergrund-Thread und ruft ``on_message`` aus diesem
Thread auf – die Oberfläche reicht die Nachrichten per Signal in den GUI-Thread weiter.
Das Schnittstellenpaket liegt als Kopie unter ``cyclo/vendor/cyclo_sim_protocol``.
"""

from __future__ import annotations

import hashlib
import os
import socket
import threading
import uuid

import numpy as np

from ..vendor.cyclo_sim_protocol import (
    PROTOCOL_VERSION, Error, FrameReader, Hello, Job, JobMessage, Machine, Offsets, Program, ProtocolError,
    Settings, Start, Stock, Tool, encode_frame, heightfield,
)
from ..vendor.cyclo_sim_protocol.job import TOOL_TYPES, ZERO6
from ..i18n import _t
from .dexel import ZMap

# In der Oberfläche prüft die Bahn-Übersetzung Endschalter und Maschinenkollision schon selbst;
# der Dienst übernimmt die Abtragsprüfungen (wie bisher ``ZMap.events``).
REMOTE_CHECKS = ("rapid", "holder", "below")
CONNECT_TIMEOUT = 1.5  # s – länger warten lohnt nicht, dann rechnet die Oberfläche selbst


def default_address() -> str:
    """Gleicher Standard-Socket wie ``cyclo_simd``."""
    run = os.environ.get("XDG_RUNTIME_DIR")
    return os.path.join(run, "cyclo-simd.sock") if run else f"/tmp/cyclo-simd-{os.getuid()}.sock"


def parse_address(addr: str) -> str:
    """Adresse aus den Einstellungen -> Socket-Pfad. Leer = Standard. (Netz-Adressen folgen mit Schritt 4.)"""
    addr = (addr or "").strip()
    if not addr:
        return default_address()
    if addr.startswith("unix:"):
        addr = addr[5:]
    if "://" in addr:
        raise ValueError(f"Netzadresse {addr!r} wird noch nicht unterstützt (nur lokaler Socket)")
    return os.path.expanduser(addr)


# ------------------------------------------------------------------ Maschinenmodell-Prüfsumme
def _tree_hash(paths) -> str:
    """Wie ``cyclo_simd.engine._tree_hash`` – beide Seiten müssen gleich rechnen."""
    h = hashlib.sha256()
    files = []
    for root in paths:
        if os.path.isfile(root):
            files.append(root)
            continue
        for d, dirs, names in os.walk(root):
            dirs[:] = sorted(x for x in dirs if x != "__pycache__")
            files += [os.path.join(d, n) for n in sorted(names)]
    base = os.path.commonpath(files) if len(files) > 1 else os.path.dirname(files[0]) if files else ""
    for f in files:
        h.update(os.path.relpath(f, base).encode() + b"\0")
        with open(f, "rb") as fh:
            h.update(hashlib.sha256(fh.read()).digest())
    return h.hexdigest()


_MODEL_HASH: dict = {}


def model_sha256(model: str) -> str:
    if model not in _MODEL_HASH:
        mdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "machines")
        paths = [os.path.join(mdir, "__init__.py")]
        if os.path.isdir(os.path.join(mdir, model)):
            paths.append(os.path.join(mdir, model))
        _MODEL_HASH[model] = _tree_hash(paths)
    return _MODEL_HASH[model]


# ------------------------------------------------------------------ Auftrag
def _num(d, k):
    v = d.get(k)
    return None if v in (None, "") else float(v)


def build_job(gcode: str, name: str, tools: dict, stock: dict, datum, model: str, machine=None,
              limits: dict | None = None, params: dict | None = None, rapid_mm_min: float = 10000.0,
              max_cells: int = 220_000, client: str = "lcnc-cyclo") -> Job:
    """Auftrag aus dem Zustand der Oberfläche.

    ``tools``: Platz -> Werkzeugdaten wie ``ToolDB.by_pocket()`` (R/L mit Aufmaß schon eingerechnet).
    ``stock``: ``Translator.stock``. ``datum``: Nullpunkt X/Y/Z in Maschinenkoordinaten.
    ``machine``: ``cyclo.machines.Machine`` (Achsen, Pivot, B-Richtung, Spannmittel), ``model``: Schlüssel
    in ``MACHINES``.
    """
    jtools = []
    for pocket, d in sorted(tools.items()):
        typ = str(d.get("TYPE") or "")
        jtools.append(Tool(pocket=int(pocket), R=max(float(d.get("R") or 0.0), 0.0), L=float(d.get("L") or 0.0),
                           NAME=str(d.get("NAME") or ""), TYPE=typ if typ in TOOL_TYPES else "other",
                           R2=min(max(_num(d, "R2") or 0.0, 0.0), max(float(d.get("R") or 0.0), 0.0)),
                           LCUTS=_num(d, "LCUTS"), T_ANGLE=_num(d, "T_ANGLE")))
    st = Stock.from_dict({k: list(v) if isinstance(v, tuple) else v for k, v in stock.items()}) if stock else None
    work = [tuple(float(x) for x in datum[:3]) + (0.0, 0.0, 0.0)] + [ZERO6] * 8
    jm = Machine(model, axes=getattr(machine, "axes", "XYZ") if machine is not None else "XYZ",
                 model_sha256=model_sha256(model))
    if machine is not None:
        axes = jm.axes
        lim = dict(limits or machine.limits)
        jm.limits = {a: (float(v[0]), float(v[1])) for a, v in lim.items() if a in axes}
        jm.pivot_length = float(machine.pivot_length)
        jm.b_direction = -1.0 if machine.b_direction < 0 else 1.0
        jm.fixture_height = float(machine.fixture_height)
    job = Job(job_id=uuid.uuid4().hex[:16], client=client,
              program=Program(gcode, name=os.path.basename(name or "programm.ngc")), machine=jm, tools=jtools,
              stock=st, offsets=Offsets(work=work),
              start=Start(params={int(k): float(v) for k, v in (params or {}).items() if 1 <= int(k) <= 5999}),
              settings=Settings(max_cells=int(max_cells), checks=REMOTE_CHECKS, snapshots="none",
                                rapid_mm_min=float(rapid_mm_min)))
    return Job.from_dict(job.to_dict())  # selbst prüfen: Fehler hier statt im Dienst


def zmap_from_snapshot(meta: dict, payload: bytes, stock: dict, max_cells: int = 220_000) -> ZMap:
    """Höhenfeld aus dem Dienst als ``ZMap`` – wie lokal gerechnet (inkl. Ausgangszustand für den Abtrag)."""
    m, h, tid = heightfield.unpack(meta, payload)
    zm = ZMap.from_stock_dict(stock, max_cells) if stock else None
    if zm is None or (zm.ny, zm.nx) != h.shape or abs(zm.res - m["res"]) > 1e-9:
        zm = ZMap(m["x0"], m["y0"], m["res"], m["nx"], m["ny"], m["ztop"], m["zbot"])
        zm.h0 = np.full(h.shape, m["ztop"], dtype=np.float32)
    zm.h = np.array(h, dtype=np.float32)  # beschreibbare Kopie
    if tid is not None:
        zm.tid = np.array(tid, dtype=np.int32)
    return zm


# ------------------------------------------------------------------ Verbindung
class RemoteSim:
    """Schickt Aufträge an den Dienst, immer nur einer gleichzeitig.

    ``submit(job, on_message)`` bricht einen noch laufenden Auftrag ab (Verbindung schließen ->
    der Dienst bricht ab) und startet den neuen in einem Hintergrund-Thread. ``on_message(msg, payload)``
    bekommt alle Antworten; zum Schluss ``result`` oder ``error``. Fehler der Verbindung kommen als
    ``Error`` mit Code ``unreachable`` bzw. ``connection`` (nur hier, nicht im Protokoll).
    """

    def __init__(self, address: str = ""):
        self.address = address
        self._lock = threading.Lock()
        self._sock = None
        self._gen = 0
        self.server: Hello | None = None

    def submit(self, job: Job, on_message) -> int:
        with self._lock:
            self._close_locked()
            self._gen += 1
            gen = self._gen
        threading.Thread(target=self._run, args=(gen, job, on_message), daemon=True,
                         name=f"cyclo-simd {job.job_id}").start()
        return gen

    def cancel(self):
        with self._lock:
            self._gen += 1
            self._close_locked()

    close = cancel

    def _close_locked(self):
        if self._sock is not None:
            try:
                self._sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self._sock.close()
            self._sock = None

    def _current(self, gen):
        return gen == self._gen

    def _run(self, gen, job, on_message):
        def deliver(msg, payload=b""):
            if self._current(gen):
                on_message(msg, payload)

        try:
            path = parse_address(self.address)
        except ValueError as ex:
            deliver(Error("protocol", str(ex), job.job_id))
            return
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(CONNECT_TIMEOUT)
        try:
            s.connect(path)
        except OSError as ex:
            s.close()
            err = Error("protocol", _t("Simulationsdienst nicht erreichbar ({0}): {1}").format(path, ex.strerror or ex),
                        job.job_id)
            err.code = "unreachable"
            deliver(err)
            return
        with self._lock:
            if not self._current(gen):
                s.close()
                return
            self._sock = s
        try:
            s.sendall(encode_frame(Hello("client", "lcnc-cyclo", PROTOCOL_VERSION)))
            reader = FrameReader()
            got_hello = False
            s.settimeout(CONNECT_TIMEOUT)
            while True:
                data = s.recv(1 << 16)
                if not data:
                    raise ConnectionError("Dienst hat die Verbindung beendet")
                for msg, payload in reader.feed(data):
                    if not got_hello:
                        if isinstance(msg, Error):
                            deliver(msg)
                            return
                        if not isinstance(msg, Hello):
                            raise ProtocolError(f"hello erwartet, {msg.TYPE} erhalten")
                        got_hello = True
                        self.server = msg
                        s.settimeout(None)  # Rechnen darf dauern; Abbruch über cancel()
                        s.sendall(encode_frame(JobMessage(job)))
                        continue
                    if getattr(msg, "job_id", job.job_id) not in (job.job_id, None):
                        continue
                    deliver(msg, payload)
                    if msg.TYPE in ("result", "error"):
                        return
        except (OSError, ConnectionError, ProtocolError) as ex:
            if self._current(gen):
                err = Error("protocol", _t("Verbindung zum Simulationsdienst: {0}").format(ex), job.job_id)
                err.code = "connection"
                deliver(err)
        finally:
            with self._lock:
                if self._sock is s:
                    self._sock = None
            try:
                s.close()
            except OSError:
                pass
