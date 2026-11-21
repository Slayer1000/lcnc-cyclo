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
import re
import socket
import threading
import uuid

import numpy as np

from ..vendor.cyclo_sim_protocol import (
    PROTOCOL_VERSION, Error, FrameReader, Hello, Job, JobMessage, Machine, Offsets, Program, ProtocolError,
    Settings, Start, Stock, Tool, decode_frame, encode_frame, heightfield,
)
from ..vendor.cyclo_sim_protocol.job import TOOL_TYPES, ZERO6, Holder
from ..i18n import _t
from .dexel import ZMap

# In der Oberfläche prüft die Bahn-Übersetzung Endschalter und Maschinenkollision schon selbst;
# der Dienst übernimmt die Abtragsprüfungen (wie bisher ``ZMap.events``).
REMOTE_CHECKS = ("rapid", "holder", "below")
CONNECT_TIMEOUT = 2.0  # s – länger warten lohnt nicht, dann rechnet die Oberfläche selbst


def default_address() -> str:
    """Gleicher Standard-Socket wie ``cyclo_simd``."""
    run = os.environ.get("XDG_RUNTIME_DIR")
    return os.path.join(run, "cyclo-simd.sock") if run else f"/tmp/cyclo-simd-{os.getuid()}.sock"


def parse_address(addr: str) -> tuple[str, str]:
    """Adresse aus den Einstellungen -> (``unix``, Pfad) oder (``ws``, URL). Leer = Standard-Socket."""
    addr = (addr or "").strip()
    if not addr:
        return "unix", default_address()
    if addr.startswith(("ws://", "wss://")):
        return "ws", addr
    if "://" in addr:
        raise ValueError(_t("Adresse {0!r}: erwartet Socket-Pfad oder ws://rechner:port").format(addr))
    if addr.startswith("unix:"):
        addr = addr[5:]
    return "unix", os.path.expanduser(addr)


class _UnixLink:
    def __init__(self, path):
        self.where = path
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.settimeout(CONNECT_TIMEOUT)
        try:
            self.s.connect(path)
        except OSError:
            self.s.close()
            raise
        self.reader = FrameReader()

    def send(self, data: bytes):
        self.s.sendall(data)

    def set_timeout(self, t):
        self.s.settimeout(t)

    def recv(self):
        data = self.s.recv(1 << 16)
        if not data:
            raise ConnectionError(_t("Dienst hat die Verbindung beendet"))
        return self.reader.feed(data)

    def abort(self):
        """Aus einem anderen Thread: Verbindung sofort trennen (blockierendes recv kehrt zurück)."""
        try:
            self.s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def close(self):
        try:
            self.s.close()
        except OSError:
            pass


class _WSLink:
    def __init__(self, url):
        try:
            from websockets.sync.client import connect
        except ImportError:
            raise OSError(_t("für Netzadressen fehlt python3-websockets (apt install python3-websockets)"))
        self.where = url
        self.ws = connect(url, open_timeout=CONNECT_TIMEOUT, max_size=None, compression=None)
        self.timeout = CONNECT_TIMEOUT

    def send(self, data: bytes):
        self.ws.send(data)

    def set_timeout(self, t):
        self.timeout = t

    def recv(self):
        from websockets.exceptions import ConnectionClosed

        try:
            data = self.ws.recv(timeout=self.timeout)
        except ConnectionClosed:
            raise ConnectionError(_t("Dienst hat die Verbindung beendet"))
        except TimeoutError:
            raise OSError(_t("keine Antwort"))
        if isinstance(data, str):
            raise ProtocolError("Textnachricht statt Binärrahmen")
        return [decode_frame(data)]

    def abort(self):
        try:
            self.ws.close()
        except Exception:
            pass

    close = abort


def _connect(address: str):
    kind, target = parse_address(address)
    return _WSLink(target) if kind == "ws" else _UnixLink(target)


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
              max_cells: int = 220_000, client: str = "lcnc-cyclo", snapshot_moves: int = 1,
              subpath=None, checks=None, holders=None) -> Job:
    """Auftrag aus dem Zustand der Oberfläche. Der Dienst schickt alle ``snapshot_moves`` Bewegungen die
    Änderung am Werkstück (``RemoteTimeline``) – für Ergebnis, Programm-Test und Live-Anzeige zugleich.

    ``tools``: Platz -> Werkzeugdaten wie ``ToolDB.by_pocket()`` (R/L mit Aufmaß schon eingerechnet).
    ``stock``: ``Translator.stock``. ``datum``: Nullpunkt X/Y/Z in Maschinenkoordinaten.
    ``machine``: ``cyclo.machines.Machine`` (Achsen, Pivot, B-Richtung, Spannmittel), ``model``: Schlüssel
    in ``MACHINES``.
    """
    checks = REMOTE_CHECKS if checks is None else tuple(sorted(set(checks) & set(REMOTE_CHECKS)))
    jtools = []
    for pocket, d in sorted(tools.items()):
        typ = str(d.get("TYPE") or "")
        holder = None
        stack = holders(d) if (holders and "holder" in checks) else None
        if stack:
            segs = [x for x in stack if max(x[2], x[3]) > 0]
            if segs:
                holder = Holder(R=max(max(x[2], x[3]) for x in segs), L=-min(x[1] for x in segs),
                                profile=[tuple(float(v) for v in x) for x in stack])
        jtools.append(Tool(pocket=int(pocket), R=max(float(d.get("R") or 0.0), 0.0), L=float(d.get("L") or 0.0),
                           NAME=str(d.get("NAME") or ""), TYPE=typ if typ in TOOL_TYPES else "other",
                           R2=min(max(_num(d, "R2") or 0.0, 0.0), max(float(d.get("R") or 0.0), 0.0)),
                           LCUTS=_num(d, "LCUTS"), T_ANGLE=_num(d, "T_ANGLE"), holder=holder))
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
              program=Program(gcode, name=os.path.basename(name or "programm.ngc"),
                              files=collect_subroutines(gcode, subpath)), machine=jm, tools=jtools,
              stock=st, offsets=Offsets(work=work),
              start=Start(params={int(k): float(v) for k, v in (params or {}).items() if 1 <= int(k) <= 5999}),
              settings=Settings(max_cells=int(max_cells), checks=checks, snapshots="moves",
                                snapshot_moves=max(1, int(snapshot_moves)), rapid_mm_min=float(rapid_mm_min)))
    return Job.from_dict(job.to_dict())  # selbst prüfen: Fehler hier statt im Dienst


_CALL = re.compile(r"o\s*<\s*([^>]+?)\s*>\s*call", re.I)
_SUB = re.compile(r"o\s*<\s*([^>]+?)\s*>\s*sub\b", re.I)


def collect_subroutines(gcode: str, subpath, limit: int = 200) -> dict:
    """Externe Unterprogramme (``o<name> call``), die das Programm aus dem Suchpfad der Steuerung lädt –
    der Dienst kennt die Ordner der Maschinenkonfiguration nicht, also kommen sie mit in den Auftrag.
    Rekursiv; im Programm selbst definierte (``o<name> sub``) bleiben weg. -> {"name.ngc": Inhalt}"""
    files, todo, seen = {}, [gcode], set()
    while todo and len(files) < limit:
        text = todo.pop()
        local = {m.lower() for m in _SUB.findall(text)}
        for name in _CALL.findall(text):
            key = name.lower()
            if key in local or key in seen:
                continue
            seen.add(key)
            for d in subpath or ():
                for fn in (name + ".ngc", key + ".ngc"):
                    p = os.path.join(d, fn)
                    if os.path.isfile(p):
                        with open(p, encoding="utf-8", errors="replace") as f:
                            body = f.read()
                        files[fn] = body
                        todo.append(body)
                        break
                else:
                    continue
                break
    return files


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


QUALITY_LEVELS = [220_000, 1_000_000, 4_000_000, 16_000_000]
MAX_SNAPSHOTS = 1500  # so viele Änderungen je Programm höchstens (Speicher, Übertragung)


def snapshot_step(n_moves: int) -> int:
    """Alle wie viele Bewegungen eine Änderung kommt: höchstens ``MAX_SNAPSHOTS`` je Programm."""
    return max(1, -(-int(n_moves) // MAX_SNAPSHOTS))


def resolve_cells(setting, hello: Hello | None) -> int:
    """Einstellung *Qualität im Dienst* -> Zellen. ``auto``: Empfehlung des Dienstes (Leistungstest)."""
    if str(setting) == "auto":
        rec = hello.recommended_cells if hello is not None else None
        return int(rec) if rec else QUALITY_LEVELS[0]
    try:
        return max(1000, int(setting))
    except (TypeError, ValueError):
        return QUALITY_LEVELS[0]


def probe(address: str = "", token: str = "", timeout: float = 4.0):
    """Verbindung prüfen: verbinden, ``hello`` tauschen, trennen. Liefert ``(hello, None)`` oder
    ``(None, Fehlertext)`` – für *Einstellungen → Simulation → Verbindung prüfen*."""
    try:
        link = _connect(address)
    except ValueError as ex:
        return None, str(ex)
    except Exception as ex:
        return None, _t("nicht erreichbar ({0}): {1}").format(address or parse_address("")[1],
                                                              getattr(ex, "strerror", None) or ex)
    try:
        link.set_timeout(timeout)
        link.send(encode_frame(Hello("client", "lcnc-cyclo", PROTOCOL_VERSION, token=token)))
        while True:
            for msg, _payload in link.recv():
                if isinstance(msg, Hello):
                    return msg, None
                if isinstance(msg, Error):
                    if msg.code == "denied":
                        return None, _t("Zugangsschlüssel falsch oder fehlt: {0}").format(msg.text)
                    if msg.code == "version":
                        return None, _t("Protokollversion passt nicht: {0}").format(msg.text)
                    return None, f"{msg.code}: {msg.text}"
                return None, _t("unerwartete Antwort: {0}").format(msg.TYPE)
    except Exception as ex:
        return None, _t("Verbindung: {0}").format(ex)
    finally:
        link.close()


def describe_hello(h: Hello) -> str:
    """Kurztext für die Anzeige: Dienst, Rechenkern, Grafikkarte, empfohlene Qualität."""
    lines = [_t("Verbunden mit {0}").format(h.name or "cyclo-simd")]
    if h.engine:
        lines.append(_t("Rechenkern: {0}").format(h.engine))
    lines.append(_t("Grafikkarte: {0}").format(h.gpu) if h.gpu else _t("Grafikkarte: keine (rechnet auf der CPU)"))
    rec = h.recommended_cells
    if rec:
        lines.append(_t("Empfohlene Qualität: {0} Zellen").format(f"{rec:,}".replace(",", ".")))
    else:
        lines.append(_t("Noch kein Leistungstest auf dem Dienst"))
    return "\n".join(lines)


class RemoteTimeline:
    """Werkstück-Stände aus dem Dienst: Rohteil + Änderungen (``heightfield_delta``) je Abschnitt.

    ``advance(zm, done, target)`` trägt in ``zm`` (Stand nach ``done`` Bewegungen) alle Änderungen bis
    höchstens ``target`` Bewegungen ein und liefert die Anzahl Bewegungen, für die ``zm`` jetzt stimmt –
    den Rest rechnet der Aufrufer selbst (wenige Bewegungen). Das Ergebnis ist bitgleich zur lokalen
    Rechnung, weil der Dienst dieselbe Simulation benutzt.
    """

    def __init__(self, stock: dict, max_cells: int):
        self.stock, self.max_cells = stock, int(max_cells)
        base = ZMap.from_stock_dict(stock, self.max_cells)
        self.shape = base.h.shape
        self.res = base.res
        self._moves: list[int] = []   # Anzahl Bewegungen nach dem Abschnitt (move + 1)
        self._deltas: list = []       # (meta, payload)
        self.complete = False
        self.bytes = 0

    def add(self, snap, payload: bytes):
        if snap.format != "heightfield_delta":
            raise ProtocolError(f"Zwischenstand im Format {snap.format!r} nicht erwartet")
        if (snap.meta.get("ny"), snap.meta.get("nx")) != self.shape:
            raise ProtocolError(_t("Raster des Dienstes passt nicht zur Oberfläche (anderer Stand von lcnc-cyclo?)"))
        count = int(snap.move) + 1
        if self._moves and count < self._moves[-1]:
            raise ProtocolError("Zwischenstände nicht in Reihenfolge")
        self._moves.append(count)
        self._deltas.append((snap.meta, payload))
        self.bytes += len(payload)
        if snap.final:
            self.complete = True

    @property
    def covered(self) -> int:
        """Bis zu so vielen Bewegungen liegen Änderungen vor."""
        return self._moves[-1] if self._moves else 0

    def new_zmap(self) -> ZMap:
        return ZMap.from_stock_dict(self.stock, self.max_cells)

    def fits(self, zm) -> bool:
        return zm is not None and zm.h.shape == self.shape and abs(zm.res - self.res) < 1e-12

    def advance(self, zm, done: int, target: int) -> int:
        import bisect

        if not self.fits(zm) or target <= done:
            return done
        k0 = bisect.bisect_right(self._moves, done)
        k1 = bisect.bisect_right(self._moves, target)
        for k in range(k0, k1):
            meta, payload = self._deltas[k]
            heightfield.apply_delta(zm.h, zm.tid, meta, payload)
        return self._moves[k1 - 1] if k1 > k0 else done

    def final_zmap(self) -> ZMap:
        zm = self.new_zmap()
        self.advance(zm, 0, self.covered)
        return zm


# ------------------------------------------------------------------ Verbindung
class RemoteSim:
    """Schickt Aufträge an den Dienst, immer nur einer gleichzeitig.

    ``submit(job, on_message)`` bricht einen noch laufenden Auftrag ab (Verbindung trennen ->
    der Dienst bricht ab) und startet den neuen in einem Hintergrund-Thread. ``on_message(msg, payload)``
    bekommt alle Antworten; zum Schluss ``result`` oder ``error``. Fehler der Verbindung kommen als
    ``Error`` mit Code ``unreachable`` bzw. ``connection`` (nur hier, nicht im Protokoll).
    ``address``: Socket-Pfad (leer = Standard) oder ``ws://rechner:port``; ``token``: Zugangsschlüssel.
    """

    def __init__(self, address: str = "", token: str = ""):
        self.address = address
        self.token = token
        self._lock = threading.Lock()
        self._link = None
        self._gen = 0
        self.server: Hello | None = None

    def submit(self, job: Job, on_message, prepare=None) -> int:
        """``prepare(job, hello)``: nach dem ``hello`` des Dienstes, vor dem Senden – z. B. die Qualität
        aus dessen Empfehlung setzen (``resolve_cells``)."""
        with self._lock:
            self._abort_locked()
            self._gen += 1
            gen = self._gen
        threading.Thread(target=self._run, args=(gen, job, on_message, prepare), daemon=True,
                         name=f"cyclo-simd {job.job_id}").start()
        return gen

    def cancel(self):
        with self._lock:
            self._gen += 1
            self._abort_locked()

    close = cancel

    def _abort_locked(self):
        if self._link is not None:
            self._link.abort()
            self._link = None

    def _current(self, gen):
        return gen == self._gen

    def _run(self, gen, job, on_message, prepare=None):
        def deliver(msg, payload=b""):
            if self._current(gen):
                on_message(msg, payload)

        def fail(code, text):
            err = Error("protocol", text, job.job_id)
            err.code = code  # nur hier: unreachable / connection
            deliver(err)

        try:
            link = _connect(self.address)
        except ValueError as ex:
            fail("unreachable", str(ex))
            return
        except Exception as ex:  # OSError, Handshake-Fehler, Zeitüberschreitung …
            fail("unreachable", _t("Simulationsdienst nicht erreichbar ({0}): {1}").format(
                self.address or parse_address("")[1], getattr(ex, "strerror", None) or ex))
            return
        with self._lock:
            if not self._current(gen):
                link.close()
                return
            self._link = link
        try:
            link.send(encode_frame(Hello("client", "lcnc-cyclo", PROTOCOL_VERSION, token=self.token)))
            got_hello = False
            while True:
                for msg, payload in link.recv():
                    if not got_hello:
                        if isinstance(msg, Error):
                            deliver(msg)
                            return
                        if not isinstance(msg, Hello):
                            raise ProtocolError(f"hello erwartet, {msg.TYPE} erhalten")
                        got_hello = True
                        self.server = msg
                        link.set_timeout(None)  # Rechnen darf dauern; Abbruch über cancel()
                        if prepare is not None:
                            prepare(job, msg)
                        link.send(encode_frame(JobMessage(job)))
                        continue
                    if getattr(msg, "job_id", job.job_id) not in (job.job_id, None):
                        continue
                    deliver(msg, payload)
                    if msg.TYPE in ("result", "error"):
                        return
        except Exception as ex:
            if self._current(gen):
                fail("connection", _t("Verbindung zum Simulationsdienst: {0}").format(ex))
        finally:
            with self._lock:
                if self._link is link:
                    self._link = None
            link.close()
