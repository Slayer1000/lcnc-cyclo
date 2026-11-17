"""Fehlerberichte: Protokoll, Absturzerkennung, ZIP, Versand (Discord/Nextcloud), Dialog."""

import base64
import json
import os
import sys
import threading
import zipfile
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, HTTPServer

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cyclo import bugreport as br  # noqa: E402


def test_log_and_crash_detection(tmp_path):
    s = br.Session(str(tmp_path / "st"))
    assert s.start() is None
    br.log("klick", "Handbetrieb")
    br.log("mdi", "G0 X10")
    assert "G0 X10" in br.LOG.text()
    # Sitzung nicht beendet -> nächster Start meldet Absturz mit Protokoll
    s2 = br.Session(str(tmp_path / "st"))
    crashed = s2.start()
    assert crashed and "Handbetrieb" in crashed["protokoll"] and "G0 X10" in crashed["protokoll"]
    s2.end()
    assert br.Session(str(tmp_path / "st")).start() is None


def test_log_ring_buffer(tmp_path):
    lg = br.EventLog(str(tmp_path / "l.log"), maxlen=5)
    for i in range(40):
        lg.add("x", str(i))
    assert len(lg.entries) == 5 and lg.entries[-1].endswith("39")
    lg.close()
    lines = open(tmp_path / "l.log").read().splitlines()
    assert len(lines) <= 30 and lines[-1].endswith("39")


def _report(tmp_path, **kw):
    ini = tmp_path / "m.ini"
    ini.write_text("[EMC]\nMACHINE = Test\n")
    prog = tmp_path / "TEIL.h"
    prog.write_text("0 BEGIN PGM TEIL MM\n")
    from cyclo.backend.base import MachineState

    return br.build_report(text="Achse bleibt stehen", screenshot=b"\x89PNG-test", state=MachineState(tool=5),
                           ini_path=str(ini), program_path=str(prog), out_dir=str(tmp_path / "out"),
                           reporter="Tester", **kw)


def test_build_report(tmp_path):
    p = _report(tmp_path)
    with zipfile.ZipFile(p) as z:
        names = set(z.namelist())
        assert {"bericht.json", "beschreibung.txt", "bedienprotokoll.txt", "zustand.json", "bildschirm.png",
                "maschine.ini", "programm/TEIL.h"} <= names
        meta = json.loads(z.read("bericht.json"))
        assert meta["melder"] == "Tester" and meta["beschreibung"] == "Achse bleibt stehen"
        assert json.loads(z.read("zustand.json"))["tool"] == 5
    assert br.pending(str(tmp_path / "out")) == [p]


def test_target_kind():
    assert br.target_kind("https://discord.com/api/webhooks/1/abc") == "discord"
    assert br.target_kind("https://cloud.example.org/s/AbCd123") == "nextcloud"
    assert br.target_kind("https://discord.com/channels/1/2") == ""
    assert br.target_kind("") == ""


class _Srv(BaseHTTPRequestHandler):
    got = []

    def _body(self):
        return self.rfile.read(int(self.headers["Content-Length"]))

    def do_POST(self):
        _Srv.got.append(("POST", self.path, dict(self.headers), self._body()))
        self.send_response(200 if "fail" not in self.path else 500)
        self.end_headers()
        self.wfile.write(b"{}")

    def do_PUT(self):
        _Srv.got.append(("PUT", self.path, dict(self.headers), self._body()))
        self.send_response(201)
        self.end_headers()

    def log_message(self, *a):
        pass


def _server():
    srv = HTTPServer(("127.0.0.1", 0), _Srv)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}"


def test_send_discord(tmp_path, monkeypatch):
    srv, base = _server()
    _Srv.got.clear()
    monkeypatch.setattr(br, "target_kind", lambda u: "discord" if u else "")
    p = _report(tmp_path)
    ok, msg = br.send_report(p, base + "/api/webhooks/1/tok")
    assert ok, msg
    method, path, headers, body = _Srv.got[0]
    assert method == "POST" and path == "/api/webhooks/1/tok"
    msg = BytesParser(policy=default).parsebytes(
        b"Content-Type: " + headers["Content-Type"].encode() + b"\r\n\r\n" + body)
    parts = {pt.get_param("name", header="content-disposition"): pt for pt in msg.iter_parts()}
    payload = json.loads(parts["payload_json"].get_content())
    assert "Tester" in payload["content"] and "Achse bleibt stehen" in payload["content"]
    assert parts["files[0]"].get_filename().endswith(".zip")
    assert parts["files[1]"].get_filename() == "bildschirm.png"
    assert not os.path.exists(p) and os.path.exists(os.path.join(os.path.dirname(p), "gesendet", os.path.basename(p)))
    srv.shutdown()


def test_send_nextcloud_and_pending(tmp_path, monkeypatch):
    srv, base = _server()
    _Srv.got.clear()
    out = tmp_path / "out"
    p1 = _report(tmp_path)
    p2 = _report(tmp_path, kind="absturz")
    sent, left, _ = br.send_pending(base + "/cloud/s/TOKEN42", out_dir=str(out))
    assert (sent, left) == (2, 0)
    method, path, headers, body = _Srv.got[0]
    assert method == "PUT" and path.startswith("/cloud/public.php/webdav/cyclo-")
    assert headers["Authorization"] == "Basic " + base64.b64encode(b"TOKEN42:").decode()
    assert body[:2] == b"PK"
    assert not os.path.exists(p1) and not os.path.exists(p2)
    srv.shutdown()


def test_send_failure_keeps_report(tmp_path):
    p = _report(tmp_path)
    ok, msg = br.send_report(p, "http://127.0.0.1:9/s/x", timeout=2)  # nichts lauscht
    assert not ok and os.path.exists(p)
    ok, msg = br.send_report(p, "")
    assert not ok and "Kein Empfänger" in msg


def test_dialog_and_bug_button(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(br, "target_url", lambda: "")
    monkeypatch.setattr(br, "REPORT_DIR", str(tmp_path / "berichte"))
    from PyQt5.QtWidgets import QApplication, QToolButton

    app = QApplication.instance() or QApplication([])
    from cyclo.backend.mock import MockBackend
    from cyclo.gui import bugreportdlg
    from cyclo.gui.mainwindow import Controller, MainWindow

    c = Controller(MockBackend("XYZ"))
    w = MainWindow(c)
    w.resize(1200, 800)
    bugreportdlg.attach(app, c, w)
    c.set_mode("manual")
    assert "modus" in br.LOG.text() and "manual" in br.LOG.text()
    btn = [b for b in w.info.findChildren(QToolButton) if b.toolTip() == "Fehler melden"]
    assert btn
    opened = []
    monkeypatch.setattr(bugreportdlg, "open_report", lambda win, ctrl, **kw: opened.append(ctrl))
    monkeypatch.setattr(bugreportdlg, "NAME_FILE", str(tmp_path / "name"))
    btn[0].click()
    assert opened == [c]
    shot = bugreportdlg.screenshot(w)
    assert shot[:4] == b"\x89PNG"
    d = bugreportdlg.BugReportDialog(w, c, shot)
    assert not d.b_send.isEnabled()  # kein Empfänger eingerichtet
    d.name.setText("Tester")
    d.text.setPlainText("Test")
    path = d._build()
    with zipfile.ZipFile(path) as z:
        assert "bildschirm.png" in z.namelist()
        assert json.loads(z.read("bericht.json"))["melder"] == "Tester"
    assert open(bugreportdlg.NAME_FILE).read() == "Tester"
