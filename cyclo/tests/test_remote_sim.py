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
    shapes = {t: ToolShape.from_table(d) for t, d in tools.items()}
    zm.run(tr.moves, shapes)
    return {"job": job, "stock": r.stock, "zmap": zm, "machine": m, "moves": tr.moves, "shapes": shapes}


def test_build_job(setup):
    job = setup["job"]
    assert isinstance(job, Job)
    assert job.machine.model == "mikron" and job.machine.axes == "XYZB"
    assert job.machine.model_sha256 == remote.model_sha256("mikron") and len(job.machine.model_sha256) == 64
    assert set(job.settings.checks) == set(remote.REMOTE_CHECKS)
    assert job.settings.snapshots == "moves" and job.settings.snapshot_moves == 1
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


def delta_frames(job, zmap, stock):
    """Wie der Dienst: eine Änderung vom Rohteil bis zum Stand ``zmap`` (Raster aus job.settings.max_cells)."""
    base = ZMap.from_stock_dict(stock, job.settings.max_cells)
    meta, data = heightfield.pack_delta(base.h, zmap.h, zmap.tid, base.tid)
    return encode_frame(Snapshot(job.job_id, 0, 475, 1, 665, 2, "heightfield_delta", meta, True), data)


# ------------------------------------------------------------------ Test-Dienst
class FakeService:
    """Antwortet auf jeden Auftrag mit einem vorgegebenen Höhenfeld; ``delay`` vor dem Ergebnis."""

    def __init__(self, path, zmap, delay=0.0, stock=None, quality=None):
        self.path, self.zmap, self.delay = path, zmap, delay
        self.stock, self.quality = stock, quality or {}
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
                        c.sendall(encode_frame(Hello("server", "fake", 1, "fake", quality=self.quality)))
                    elif msg.TYPE == "job":
                        j = msg.job
                        self.jobs.append(j)
                        c.sendall(encode_frame(Accepted(j.job_id, "k" * 64)))
                        c.sendall(encode_frame(Progress(j.job_id, 50, "remove", 3)))
                        time.sleep(self.delay)
                        c.sendall(delta_frames(j, self.zmap, self.stock))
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
    svc = FakeService(sock, setup["zmap"], stock=setup["stock"])
    try:
        got = _collect(remote.RemoteSim(sock), setup["job"])
        types = [m.TYPE for m, _ in got]
        assert types == ["accepted", "progress", "snapshot", "finding", "result"]
        assert svc.jobs[0].job_id == setup["job"].job_id
        tl = remote.RemoteTimeline(setup["stock"], setup["job"].settings.max_cells)
        tl.add(*got[2])
        assert tl.complete
        assert tl.final_zmap().removed_volume() == pytest.approx(setup["zmap"].removed_volume())
    finally:
        svc.close()


def test_remote_sim_unreachable(setup, tmp_path):
    got = _collect(remote.RemoteSim(str(tmp_path / "gibtsnicht.sock")), setup["job"])
    assert len(got) == 1 and got[0][0].TYPE == "error" and got[0][0].code == "unreachable"


def test_remote_sim_new_job_replaces_old(setup, tmp_path):
    sock = str(tmp_path / "s.sock")
    svc = FakeService(sock, setup["zmap"], delay=1.0, stock=setup["stock"])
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
    svc = FakeService(sock, marker, stock=setup["stock"])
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
        for _ in range(300):  # Start kann unter Last dauern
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
            tl = remote.RemoteTimeline(setup["stock"], setup["job"].settings.max_cells)
            for m, pl in got:
                if m.TYPE == "snapshot":
                    tl.add(m, pl)
            assert tl.complete
            zm = tl.final_zmap()
            assert np.array_equal(np.isnan(zm.h), np.isnan(loc.h))
            assert np.array_equal(np.nan_to_num(zm.h), np.nan_to_num(loc.h))  # bitgenau gleich
            assert np.array_equal(zm.tid, loc.tid)
            lines = sorted(m.line for m, _ in got if m.TYPE == "finding")
            assert lines == sorted(e.line for e in loc.events)
            # Zwischenstände: Änderungen bis k + lokal weiter == lokal von vorn (Programm-Test, Live-Anzeige)
            moves, tools = setup["moves"], setup["shapes"]
            for k in (1, 37, 150, 299, 400, len(moves) - 1):
                a = tl.new_zmap()
                done = tl.advance(a, 0, k)
                a.run(moves, tools, done, k)
                b = ZMap.from_stock_dict(setup["stock"])
                b.run(moves, tools, 0, k)
                assert np.array_equal(np.nan_to_num(a.h), np.nan_to_num(b.h)), k
                assert np.array_equal(a.tid, b.tid), k
            # stückweise vorwärts wie beim Abspielen
            a, done = tl.new_zmap(), 0
            for k in range(0, len(moves) + 1, 7):
                d2 = tl.advance(a, done, k)
                a.run(moves, tools, d2, k)
                done = k
            a.run(moves, tools, done, len(moves))
            assert np.array_equal(np.nan_to_num(a.h), np.nan_to_num(loc.h))
    finally:
        p.terminate()
        p.wait(5)


# ------------------------------------------------------------------ Netzbetrieb
class FakeWSService:
    """Wie FakeService, aber per WebSocket und mit Zugangsschlüssel."""

    def __init__(self, zmap, token="", delay=0.0, stock=None):
        websockets = pytest.importorskip("websockets")  # noqa: F841
        from websockets.sync.server import serve

        self.zmap, self.token, self.delay, self.stock = zmap, token, delay, stock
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
                    ws.send(delta_frames(j, self.zmap, self.stock))
                    ws.send(encode_frame(Finding(j.job_id, "rapid", 616, "Eilgang im Material")))
                    ws.send(encode_frame(Result(j.job_id, "k" * 64, True, 10.0, compute_s=0.1)))
        except ConnectionClosed:
            self.closed += 1

    def close(self):
        self.srv.shutdown()


def test_remote_sim_websocket_with_token(setup):
    svc = FakeWSService(setup["zmap"], token="geheim", stock=setup["stock"])
    try:
        got = _collect(remote.RemoteSim(svc.url, "geheim"), setup["job"])
        assert [m.TYPE for m, _ in got] == ["accepted", "snapshot", "finding", "result"]
        tl = remote.RemoteTimeline(setup["stock"], setup["job"].settings.max_cells)
        tl.add(*got[1])
        assert tl.final_zmap().removed_volume() == pytest.approx(setup["zmap"].removed_volume())
        bad = _collect(remote.RemoteSim(svc.url, "falsch"), setup["job"])
        assert bad[-1][0].TYPE == "error" and bad[-1][0].code == "denied"
    finally:
        svc.close()


def test_remote_sim_websocket_cancel_and_unreachable(setup):
    svc = FakeWSService(setup["zmap"], delay=1.5, stock=setup["stock"])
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


# ------------------------------------------------------------------ Qualität, Zeitleiste in der Oberfläche
def test_resolve_cells_and_snapshot_step():
    h = Hello("server", "s", 1, quality={"max_cells": 4_000_000})
    assert remote.resolve_cells("auto", h) == 4_000_000
    assert remote.resolve_cells("auto", Hello("server", "s", 1)) == 220_000
    assert remote.resolve_cells("auto", None) == 220_000
    assert remote.resolve_cells("1000000", h) == 1_000_000
    assert remote.snapshot_step(476) == 1 and remote.snapshot_step(30_000) == 20


def test_display_zmap_downsamples_keeping_grooves():
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")  # noqa: F841
    from cyclo.gui.simulation import display_zmap

    zm = ZMap.from_stock((0, 0, -10), (100, 100, 0), 4_000_000)
    zm.h[:, 500] = -5.0  # Nut eine Zelle breit
    small, d = display_zmap(zm, None, 400_000)
    assert small.h.size <= 400_000 and small.res > zm.res
    assert float(np.nanmin(small.h)) == -5.0  # Nut bleibt sichtbar
    same, _ = display_zmap(small, None, 400_000)
    assert same is small


def _gui(tmp_path, monkeypatch, quality="auto"):
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from cyclo import prefs
    from cyclo.backend.mock import MockBackend
    from cyclo.gui.mainwindow import Controller, MainWindow

    monkeypatch.setattr(prefs, "PATH", str(tmp_path / "einstellungen.json"))
    sock = str(tmp_path / "s.sock")
    prefs.set_many({"sim_service": "service", "sim_service_address": sock, "sim_service_quality": quality})
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CYCLO_MACHINE", "mikron")
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    be = MockBackend(axes="XYZB", subroutine_path=[NGC_DIR])
    ctrl = Controller(be)
    ctrl.set_tools(ToolDB.open(None, os.path.join(EXAMPLES, "tool.tbl")).by_pocket(), {})
    win = MainWindow(ctrl)
    win.show()

    def spin(cond, seconds=5.0):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not cond():
            app.processEvents()
            time.sleep(0.01)

    return ctrl, win, sock, spin


def test_quality_setting_reaches_service(setup, tmp_path, monkeypatch):
    from cyclo import prefs

    for quality, expect in (("auto", 1_000_000), ("4000000", 4_000_000)):
        ctrl, win, sock, spin = _gui(tmp_path, monkeypatch, quality)
        marker = ZMap.from_stock_dict(setup["stock"], expect)
        marker.h[:] = marker.ztop - 1.0
        svc = FakeService(sock, marker, stock=setup["stock"], quality={"max_cells": 1_000_000})
        try:
            sim = win.prog_sim
            ctrl.open_in_editor(os.path.join(EXAMPLES, "ZYKLEN_TASCHEN.h"))
            sim.set_mode("work")
            spin(lambda: sim.view.zmap is not None and sim.view.zmap.h.size > 300_000)
            assert svc.jobs and svc.jobs[-1].settings.max_cells == expect
            assert sim.view.zmap.h.size > 300_000  # feines Raster vom Dienst …
            sim.view.grab()  # … wird verkleinert gezeichnet (kein Fehler, kein Hänger)
        finally:
            svc.close()
            win.close()
            os.unlink(sock)
    prefs.set_many({"sim_service": "local", "sim_service_address": "", "sim_service_quality": "auto"})


def test_player_uses_service_timeline_and_keeps_test_view(setup, tmp_path, monkeypatch):
    from cyclo import prefs

    ctrl, win, sock, spin = _gui(tmp_path, monkeypatch)
    marker = ZMap.from_stock_dict(setup["stock"])
    marker.h[:] = marker.ztop - 1.0  # Stand nach Bewegung 475 (letzte): überall 1 mm tiefer
    svc = FakeService(sock, marker, stock=setup["stock"])
    try:
        sim = win.prog_sim
        ctrl.open_in_editor(os.path.join(EXAMPLES, "ZYKLEN_TASCHEN.h"))
        sim.set_mode("work")
        spin(lambda: sim._active_timeline() is not None and sim._active_timeline().complete)
        tl = sim._active_timeline()
        assert tl is not None and tl.complete
        # Programm-Test bis ans Ende: der letzte Stand kommt aus dem Dienst (Marker), nicht aus lokaler Rechnung
        sim.player_reset()
        n = len(sim.doc.trace.moves)
        sim._apply(n, sim.timeline.total)
        assert float(np.nanmax(sim.play_zmap.h)) == pytest.approx(marker.ztop - 1.0)
        # Ein spätes Ergebnis darf den Programm-Test nicht mit dem Endstand überschreiben
        sim.player_reset()
        sim._apply(10, sim.timeline.starts[10])
        before = sim.view.zmap
        sim._remote_tl = None
        sim._compute_zmap()
        spin(lambda: sim._remote_job is None, 3.0)
        assert sim.view.zmap is before
    finally:
        svc.close()
        win.close()
        prefs.set_many({"sim_service": "local", "sim_service_address": "", "sim_service_quality": "auto"})


def test_collect_subroutines(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    (a / "tasche.ngc").write_text("o<tasche> sub\no<hilfe> call\no<tasche> endsub\n")
    (b / "hilfe.ngc").write_text("o<hilfe> sub\nG0 X0\no<hilfe> endsub\n")
    g = "o<lokal> sub\nG1 X1\no<lokal> endsub\nO<TASCHE> CALL [1]\no<lokal> call\no<fehlt> call\nM2\n"
    files = remote.collect_subroutines(g, [str(a), str(b)])
    assert set(files) == {"TASCHE.ngc", "hilfe.ngc"} or set(files) == {"tasche.ngc", "hilfe.ngc"}
    assert "endsub" in files["hilfe.ngc"]


def test_failed_service_result_falls_back_to_local(setup, tmp_path, monkeypatch):
    """Rechnet der Dienst nicht (result ok = false), rechnet die Oberfläche selbst und sagt warum."""
    from cyclo import prefs

    ctrl, win, sock, spin = _gui(tmp_path, monkeypatch)

    class FailingService(FakeService):
        def _conn(self, c):
            r = FrameReader()
            try:
                while True:
                    data = c.recv(65536)
                    if not data:
                        return
                    for msg, _ in r.feed(data):
                        if msg.TYPE == "hello":
                            c.sendall(encode_frame(Hello("server", "fake", 1, "fake")))
                        elif msg.TYPE == "job":
                            c.sendall(encode_frame(Result(msg.job.job_id, "k" * 64, False,
                                                          errors=["Unterprogramm o<xyz> nicht gefunden"])))
            except OSError:
                pass

    svc = FailingService(sock, setup["zmap"], stock=setup["stock"])
    notes = []
    monkeypatch.setattr(ctrl, "notifier", lambda k, t: notes.append(t))
    try:
        sim = win.prog_sim
        ctrl.open_in_editor(os.path.join(EXAMPLES, "ZYKLEN_TASCHEN.h"))
        sim.set_mode("work")
        spin(lambda: sim.view.zmap is not None)
        assert sim.view.zmap is not None and sim.view.zmap.removed_volume() > 0  # lokal gerechnet
        assert any("o<xyz>" in n for n in notes)
    finally:
        svc.close()
        win.close()
        prefs.set_many({"sim_service": "local", "sim_service_address": "", "sim_service_quality": "auto"})


# ------------------------------------------------------------------ Verbindung prüfen
def test_probe(setup, tmp_path):
    svc = FakeWSService(setup["zmap"], token="geheim", stock=setup["stock"])
    try:
        h, err = remote.probe(svc.url, "geheim")
        assert err is None and h.name == "fake-ws"
        assert "fake-ws" in remote.describe_hello(h)
        h, err = remote.probe(svc.url, "falsch")
        assert h is None and "Zugangsschlüssel" in err
    finally:
        svc.close()
    h, err = remote.probe("ws://127.0.0.1:9")
    assert h is None and err
    p = str(tmp_path / "s.sock")
    fs = FakeService(p, setup["zmap"], quality={"max_cells": 4_000_000})
    try:
        h, err = remote.probe(p)
        assert err is None and h.recommended_cells == 4_000_000
        assert "4.000.000" in remote.describe_hello(h)
    finally:
        fs.close()


def test_build_job_checks_and_holder(setup):
    s = setup
    stack = [(0.0, -15.9, 31.8, 31.8), (-15.9, -55.9, 20.0, 15.0)]
    job = remote.build_job("T1 M6\nG0 X0 Y0 Z50\nM2\n", "x.ngc", {1: {"R": 5, "L": 80, "HOLDER": "H1"},
                                                                 2: {"R": 3, "L": 60}},
                           s["stock"], (0, 0, 0), "mikron", None, None, {}, checks={"rapid", "holder"},
                           holders=lambda d: stack if d.get("HOLDER") else None)
    assert set(job.settings.checks) == {"rapid", "holder"}
    t1, t2 = sorted(job.tools, key=lambda t: t.pocket)
    assert t1.holder.R == pytest.approx(31.8) and t1.holder.L == pytest.approx(55.9)
    assert [tuple(x) for x in t1.holder.profile] == stack and t2.holder is None
    assert Job.from_dict(job.to_dict()).tools[0].holder.profile == t1.holder.profile
    # Halterprüfung aus: kein Halter im Auftrag
    job = remote.build_job("M2\n", "x.ngc", {1: {"R": 5, "L": 80, "HOLDER": "H1"}}, s["stock"], (0, 0, 0),
                           "mikron", None, None, {}, checks={"rapid"}, holders=lambda d: stack)
    assert job.tools[0].holder is None and set(job.settings.checks) == {"rapid"}
