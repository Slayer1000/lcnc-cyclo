"""Abtrag im Simulationsdienst cyclo-simd: Auftrag, Verbindung, Ergebnis, Rückfall auf lokal.

Ohne laufenden Dienst: ein kleiner Test-Dienst im Thread (gleiches Protokoll). Liegt cyclo-simd
daneben (``../../cyclo-simd`` oder ``CYCLO_SIMD``), läuft zusätzlich ein Test gegen den echten Dienst:
Er muss **genau** dasselbe Höhenfeld liefern wie die lokale Rechnung.
"""

import os
import socket
import subprocess
import sys
import threading
import time

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo import NGC_DIR  # noqa: E402
from cyclo.dialog.translator import TranslatorConfig, translate  # noqa: E402
from cyclo.machines import MACHINES  # noqa: E402
from cyclo.sim import remote  # noqa: E402
from cyclo.sim.dexel import ToolShape, ZMap  # noqa: E402
from cyclo.sim.machinecheck import default_datum  # noqa: E402
from cyclo.sim.tracer import Tracer  # noqa: E402
from cyclo.tooldb import ToolDB  # noqa: E402
from cyclo.vendor.cyclo_sim_protocol import (  # noqa: E402
    Accepted, FrameReader, Hello, Job, Progress, Result, Snapshot, encode_frame, heightfield,
)

HERE = os.path.dirname(__file__)
EXAMPLES = os.path.join(HERE, "..", "examples")
SIMD = os.environ.get("CYCLO_SIMD") or os.path.join(HERE, "..", "..", "..", "cyclo-simd")


@pytest.fixture(scope="module")
def setup():
    db = ToolDB.open(None, os.path.join(EXAMPLES, "tool.tbl"))
    with open(os.path.join(EXAMPLES, "ZYKLEN_TASCHEN.h"), encoding="utf-8") as f:
        r = translate(f.read(), "ZYKLEN_TASCHEN.h", TranslatorConfig(tools=db.by_pocket()))
    assert not [m for m in r.messages if m.severity == "error"]
    m = MACHINES["mikron"]()
    tools = db.by_pocket()
    datum = default_datum(m, r.stock)
    gcode = "\n".join(r.gcode_lines) + "\n"
    job = remote.build_job(gcode, "ZYKLEN_TASCHEN.ngc", tools, r.stock, datum, "mikron", m, None, {5161: 0.0})
    tr = Tracer([NGC_DIR], tool_lengths={t: d["L"] for t, d in tools.items()},
                tool_radii={t: d["R"] for t, d in tools.items()}, orient=m.orient, work_offset=datum,
                params={5161: 0.0}).trace_text(gcode, "ZYKLEN_TASCHEN.ngc")
    zm = ZMap.from_stock_dict(r.stock)
    zm.run(tr.moves, {t: ToolShape.from_table(d) for t, d in tools.items()})
    return {"job": job, "stock": r.stock, "zmap": zm, "machine": m}


def test_build_job(setup):
    job = setup["job"]
    assert isinstance(job, Job)
    assert job.machine.model == "mikron" and job.machine.axes == "XYZB"
    assert job.machine.model_sha256 == remote.model_sha256("mikron") and len(job.machine.model_sha256) == 64
    assert set(job.settings.checks) == set(remote.REMOTE_CHECKS)
    assert job.settings.snapshots == "none"
    assert {t.pocket for t in job.tools} == {1, 2, 3, 4, 5, 6}
    assert job.start.params == {5161: 0.0}
    assert Job.from_dict(job.to_dict()).key() == job.key()


def test_zmap_from_snapshot_equals_local(setup):
    zm = setup["zmap"]
    meta, data = heightfield.pack(zm)
    back = remote.zmap_from_snapshot(meta, data, setup["stock"])
    assert np.array_equal(np.isnan(back.h), np.isnan(zm.h))
    assert np.allclose(np.nan_to_num(back.h), np.nan_to_num(zm.h))
    assert np.array_equal(back.tid, zm.tid)
    assert back.removed_volume() == pytest.approx(zm.removed_volume())
    back.h[0, 0] = -1.0  # beschreibbar (Programm-Test rechnet darauf weiter)


def test_parse_address(monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/run/user/1000")
    assert remote.parse_address("") == ("unix", "/run/user/1000/cyclo-simd.sock")
    assert remote.parse_address("unix:/run/cyclo-simd/s.sock") == ("unix", "/run/cyclo-simd/s.sock")
    assert remote.parse_address(" ws://192.168.21.50:8765 ") == ("ws", "ws://192.168.21.50:8765")
    with pytest.raises(ValueError):
        remote.parse_address("http://192.168.21.50:8765")


# ------------------------------------------------------------------ Test-Dienst
class FakeService:
    """Antwortet auf jeden Auftrag mit einem vorgegebenen Höhenfeld; ``delay`` vor dem Ergebnis."""

    def __init__(self, path, zmap, delay=0.0):
        self.path, self.zmap, self.delay = path, zmap, delay
        self.jobs, self.disconnects = [], 0
        self.srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.srv.bind(path)
        self.srv.listen(4)
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            threading.Thread(target=self._conn, args=(c,), daemon=True).start()

    def _conn(self, c):
        r = FrameReader()
        try:
            while True:
                data = c.recv(65536)
                if not data:
                    self.disconnects += 1
                    return
                for msg, _ in r.feed(data):
                    if msg.TYPE == "hello":
                        c.sendall(encode_frame(Hello("server", "fake", 1, "fake")))
                    elif msg.TYPE == "job":
                        j = msg.job
                        self.jobs.append(j)
                        c.sendall(encode_frame(Accepted(j.job_id, "k" * 64)))
                        c.sendall(encode_frame(Progress(j.job_id, 50, "remove", 3)))
                        time.sleep(self.delay)
                        meta, data_ = heightfield.pack(self.zmap)
                        c.sendall(encode_frame(Snapshot(j.job_id, 0, 1, 1, 9, 2, "heightfield", meta, True), data_))
                        from cyclo.vendor.cyclo_sim_protocol import Finding

                        c.sendall(encode_frame(Finding(j.job_id, "rapid", 616, "Eilgang im Material")))
                        c.sendall(encode_frame(Result(j.job_id, "k" * 64, True, 10.0, compute_s=0.1)))
        except OSError:
            self.disconnects += 1

    def close(self):
        self.srv.close()


def _collect(rs, job, timeout=5.0):
    got, done = [], threading.Event()

    def on(m, p):
        got.append((m, p))
        if m.TYPE in ("result", "error"):
            done.set()

    rs.submit(job, on)
    done.wait(timeout)
    return got


def test_remote_sim_roundtrip(setup, tmp_path):
    sock = str(tmp_path / "s.sock")
    svc = FakeService(sock, setup["zmap"])
    try:
        got = _collect(remote.RemoteSim(sock), setup["job"])
        types = [m.TYPE for m, _ in got]
        assert types == ["accepted", "progress", "snapshot", "finding", "result"]
        assert svc.jobs[0].job_id == setup["job"].job_id
        snap, payload = got[2]
        zm = remote.zmap_from_snapshot(snap.meta, payload, setup["stock"])
        assert zm.removed_volume() == pytest.approx(setup["zmap"].removed_volume())
    finally:
        svc.close()


def test_remote_sim_unreachable(setup, tmp_path):
    got = _collect(remote.RemoteSim(str(tmp_path / "gibtsnicht.sock")), setup["job"])
    assert len(got) == 1 and got[0][0].TYPE == "error" and got[0][0].code == "unreachable"


def test_remote_sim_new_job_replaces_old(setup, tmp_path):
    sock = str(tmp_path / "s.sock")
    svc = FakeService(sock, setup["zmap"], delay=1.0)
    try:
        rs = remote.RemoteSim(sock)
        old = []
        rs.submit(setup["job"], lambda m, p: old.append(m))
        time.sleep(0.3)
        j2 = Job.from_dict({**setup["job"].to_dict(), "job_id": "zweiter"})
        got = _collect(rs, j2)
        assert got[-1][0].TYPE == "result" and got[-1][0].job_id == "zweiter"
        assert not any(m.TYPE in ("snapshot", "result") for m in old)  # alter Auftrag liefert nichts mehr
        assert svc.disconnects >= 1
    finally:
        svc.close()


# ------------------------------------------------------------------ Oberfläche
def test_simulation_ws_uses_service_and_falls_back(setup, tmp_path, monkeypatch):
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from cyclo import prefs
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow

    monkeypatch.setattr(prefs, "PATH", str(tmp_path / "einstellungen.json"))
    sock = str(tmp_path / "s.sock")
    prefs.set_many({"sim_service": "service", "sim_service_address": sock})
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CYCLO_MACHINE", "mikron")
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def spin(cond, seconds=5.0):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not cond():
            app.processEvents()
            time.sleep(0.01)

    be = MockBackend(axes="XYZB", subroutine_path=[NGC_DIR])
    ctrl = Controller(be)
    ctrl.set_tools(ToolDB.open(None, os.path.join(EXAMPLES, "tool.tbl")).by_pocket(), {})
    win = MainWindow(ctrl)
    win.show()
    sim = win.prog_sim

    # 1) Dienst nicht erreichbar -> lokal gerechnet, Hinweis
    notes = []
    monkeypatch.setattr(ctrl, "notifier", lambda k, t: notes.append(t))
    ctrl.open_in_editor(os.path.join(EXAMPLES, "ZYKLEN_TASCHEN.h"))
    sim.set_mode("work")
    spin(lambda: sim.view.zmap is not None)
    assert sim.view.zmap is not None and sim.view.zmap.removed_volume() > 0
    assert any("nicht erreichbar" in n for n in notes)

    # 2) Dienst läuft -> Ergebnis kommt vom Dienst
    marker = ZMap.from_stock_dict(setup["stock"])
    marker.h[:] = marker.ztop - 1.0  # eindeutig: überall 1 mm abgetragen
    svc = FakeService(sock, marker)
    try:
        sim.view.zmap = None
        sim._compute_zmap()
        spin(lambda: sim.view.zmap is not None)
        assert len(svc.jobs) == 1 and svc.jobs[0].machine.model == "mikron"
        assert float(np.nanmax(sim.view.zmap.h)) == pytest.approx(marker.ztop - 1.0)
        assert "Simulationsdienst" in sim.view.remote_note
        doc = ctrl.current_doc
        assert any("Eilgang" in text for _line, text in doc.findings)
    finally:
        svc.close()
        win.close()
        prefs.set_many({"sim_service": "local", "sim_service_address": ""})


# ------------------------------------------------------------------ echter Dienst
@pytest.mark.skipif(not os.path.isfile(os.path.join(SIMD, "cyclo_simd", "server.py")),
                    reason="cyclo-simd nicht daneben (CYCLO_SIMD setzen)")
def test_real_service_matches_local(setup, tmp_path):
    sock = str(tmp_path / "simd.sock")
    cyclo_dir = os.path.abspath(os.path.join(HERE, ".."))
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    args = [sys.executable, "-m", "cyclo_simd", "dienst", "--socket", sock, "--lcnc-cyclo", cyclo_dir,
            "--ohne-cache"]
    has_ws = True
    try:
        import websockets  # noqa: F401
        args += ["--netz", f"127.0.0.1:{port}", "--schluessel", "t3st"]
    except ImportError:
        has_ws = False
    p = subprocess.Popen(args, cwd=SIMD, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            if os.path.exists(sock):
                break
            time.sleep(0.05)
        time.sleep(0.3)
        links = [remote.RemoteSim(sock)] + ([remote.RemoteSim(f"ws://127.0.0.1:{port}", "t3st")] if has_ws else [])
        loc = setup["zmap"]
        for rs in links:
            got = _collect(rs, setup["job"], timeout=60)
            last = got[-1][0]
            assert last.TYPE == "result" and last.ok, (rs.address, last)
            snap, payload = next((m, pl) for m, pl in got if m.TYPE == "snapshot" and m.final)
            zm = remote.zmap_from_snapshot(snap.meta, payload, setup["stock"])
            assert np.array_equal(np.isnan(zm.h), np.isnan(loc.h))
            assert np.array_equal(np.nan_to_num(zm.h), np.nan_to_num(loc.h))  # bitgenau gleich
            assert np.array_equal(zm.tid, loc.tid)
            lines = sorted(m.line for m, _ in got if m.TYPE == "finding")
            assert lines == sorted(e.line for e in loc.events)
    finally:
        p.terminate()
        p.wait(5)


# ------------------------------------------------------------------ Netzbetrieb
class FakeWSService:
    """Wie FakeService, aber per WebSocket und mit Zugangsschlüssel."""

    def __init__(self, zmap, token="", delay=0.0):
        websockets = pytest.importorskip("websockets")  # noqa: F841
        from websockets.sync.server import serve

        self.zmap, self.token, self.delay = zmap, token, delay
        self.jobs, self.closed = [], 0
        self.srv = serve(self._conn, "127.0.0.1", 0, max_size=None, compression=None)
        self.url = f"ws://127.0.0.1:{self.srv.socket.getsockname()[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def _conn(self, ws):
        from websockets.exceptions import ConnectionClosed

        from cyclo.vendor.cyclo_sim_protocol import Error, Finding, decode_frame

        try:
            while True:
                msg, _ = decode_frame(ws.recv())
                if msg.TYPE == "hello":
                    if self.token and msg.token != self.token:
                        ws.send(encode_frame(Error("denied", "Zugangsschlüssel fehlt oder ist falsch")))
                        return
                    ws.send(encode_frame(Hello("server", "fake-ws", 1, "fake")))
                elif msg.TYPE == "job":
                    j = msg.job
                    self.jobs.append(j)
                    ws.send(encode_frame(Accepted(j.job_id, "k" * 64)))
                    time.sleep(self.delay)
                    meta, data = heightfield.pack(self.zmap)
                    ws.send(encode_frame(Snapshot(j.job_id, 0, 1, 1, 9, 2, "heightfield", meta, True), data))
                    ws.send(encode_frame(Finding(j.job_id, "rapid", 616, "Eilgang im Material")))
                    ws.send(encode_frame(Result(j.job_id, "k" * 64, True, 10.0, compute_s=0.1)))
        except ConnectionClosed:
            self.closed += 1

    def close(self):
        self.srv.shutdown()


def test_remote_sim_websocket_with_token(setup):
    svc = FakeWSService(setup["zmap"], token="geheim")
    try:
        got = _collect(remote.RemoteSim(svc.url, "geheim"), setup["job"])
        assert [m.TYPE for m, _ in got] == ["accepted", "snapshot", "finding", "result"]
        zm = remote.zmap_from_snapshot(got[1][0].meta, got[1][1], setup["stock"])
        assert zm.removed_volume() == pytest.approx(setup["zmap"].removed_volume())
        bad = _collect(remote.RemoteSim(svc.url, "falsch"), setup["job"])
        assert bad[-1][0].TYPE == "error" and bad[-1][0].code == "denied"
    finally:
        svc.close()


def test_remote_sim_websocket_cancel_and_unreachable(setup):
    svc = FakeWSService(setup["zmap"], delay=1.5)
    try:
        rs = remote.RemoteSim(svc.url)
        old = []
        rs.submit(setup["job"], lambda m, p: old.append(m))
        time.sleep(0.4)
        t0 = time.monotonic()
        rs.cancel()
        time.sleep(1.6)
        assert not any(m.TYPE in ("snapshot", "result") for m in old)
        assert time.monotonic() - t0 < 3
    finally:
        svc.close()
    got = _collect(remote.RemoteSim("ws://127.0.0.1:9"), setup["job"])  # niemand da
    assert got and got[-1][0].code == "unreachable"
