"""Tauschlaufwerk (SSH/SFTP): Befehle, Auflisten, Holen/Schreiben – ohne echten Server.

ssh/sftp werden durch kleine Python-Stellvertreter ersetzt, die auf einem lokalen „Server“-Ordner
arbeiten. Ist ein sshd unter CYCLO_TEST_SSH=benutzer@host:port erreichbar, läuft zusätzlich ein Test
gegen den echten Server.
"""

import os
import shlex
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402

from cyclo import netshare as ns  # noqa: E402


class FakeServer:
    """Spielt ``ssh … find/mv`` und ``sftp -b -`` (get/put) auf einem lokalen Ordner nach."""

    def __init__(self, root):
        self.root = root
        self.cmds = []
        self.readonly = False

    def run(self, cmd, capture_output=True, text=True, timeout=None):
        self.cmds.append(cmd)
        assert cmd[0] == "ssh" and "BatchMode=yes" in cmd
        remote = shlex.split(cmd[-1])
        if remote[0] == "find":
            path = remote[1]
            if not os.path.isdir(path):
                return SimpleNamespace(returncode=1, stdout="", stderr=f"find: '{path}': No such file or directory\n")
            lines = []
            for n in os.listdir(path):
                st = os.stat(os.path.join(path, n))
                kind = "d" if os.path.isdir(os.path.join(path, n)) else "f"
                lines.append(f"{kind}\t{st.st_size}\t{st.st_mtime}\t{n}")
            return SimpleNamespace(returncode=0, stdout="\n".join(lines) + "\n", stderr="")
        if remote[0] in ("mv", "mkdir"):
            if self.readonly:
                return SimpleNamespace(returncode=1, stdout="", stderr="Permission denied\n")
            parts, cur = [], []
            for tok in remote + ["&&"]:
                if tok == "&&":
                    parts.append(cur)
                    cur = []
                else:
                    cur.append(tok)
            for a in parts:
                if a[0] == "mkdir":
                    os.makedirs(a[-1], exist_ok=True)
                else:
                    os.replace(a[-2], a[-1])
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        raise AssertionError(remote)

    def popen(self, cmd, stdin=None, stdout=None, stderr=None, text=True):
        self.cmds.append(cmd)
        assert "sftp" in cmd and "-b" in cmd
        srv = self

        class P:
            returncode = None

            def __init__(self):
                self.buf = []
                self.stdin = SimpleNamespace(write=self.buf.append, close=lambda: None)
                self.stderr = SimpleNamespace(read=lambda: self.err)
                self.err = ""
                self.started = time.time()

            def poll(self):
                if self.returncode is None and time.time() - self.started > 0.05:
                    self._do()
                return self.returncode

            def _do(self):
                import shutil
                op, src, dst = shlex.split("".join(self.buf).replace("-p ", ""))
                if not os.path.exists(src):
                    self.err, self.returncode = f'File "{src}" not found.\n', 1
                    return
                shutil.copy2(src, dst)
                self.returncode = 0

            def kill(self):
                self.returncode = -9

            def wait(self):
                return self.returncode
        return P()


@pytest.fixture
def server(tmp_path):
    root = tmp_path / "server" / "NC"
    (root / "Unter").mkdir(parents=True)
    (root / "A.h").write_text("BEGIN PGM A MM\nEND PGM A MM\n")
    (root / "mit leer.ngc").write_text("G0 X0\n")
    (root / ".versteckt").write_text("x")
    srv = FakeServer(str(root))
    share = ns.Share(host="192.168.21.105", user="steffen", path=str(root), local=str(tmp_path / "lokal"),
                     limit_kb=100)
    return srv, share, ns.Client(share, runner=srv.run, popen=srv.popen)


def test_parse_listing():
    text = "d\t4096\t1700000000.5\tUnter\nf\t28\t1700000001.0\tA.h\nf\t1\t1\t.x\nkaputt\n"
    es = ns.parse_listing(text)
    assert [(e.name, e.is_dir) for e in es] == [("Unter", True), ("A.h", False)]


def test_commands():
    s = ns.Share(host="10.0.0.5", user="u", path="/nc", port=2222, key="~/.ssh/k", limit_kb=500, local="/tmp/x")
    c = ns.Client(s)
    ssh = c.ssh_cmd("true")
    assert ssh[:3] == ["ssh", "-p", "2222"] and "BatchMode=yes" in ssh and ssh[-2:] == ["u@10.0.0.5", "true"]
    assert os.path.expanduser("~/.ssh/k") in ssh
    sftp = c.sftp_cmd()
    i = sftp.index("sftp")
    assert sftp[sftp.index("-l") + 1] == "4000" and sftp[-1] == "u@10.0.0.5" and sftp[i:].index("-b") > 0
    assert ns.remote_join("/nc", "Unter", "A.h") == "/nc/Unter/A.h" and ns.remote_join("/nc", "") == "/nc"


def test_from_settings_ini_fallback():
    vals = {"share_host": "", "share_user": "", "share_path": "", "share_port": 22, "share_key": "",
            "share_limit": 2000, "share_local": ""}
    ini = {("CYCLO", "SHARE_HOST"): "192.168.21.105", ("CYCLO", "SHARE_PATH"): "/Datenpool/NC/"}
    s = ns.from_settings(vals.get, lambda sec, k, d="": ini.get((sec, k), d), "/home/u/nc")
    assert (s.host, s.path, s.port, s.local) == ("192.168.21.105", "/Datenpool/NC", 22, "/home/u/nc/Tauschlaufwerk")
    vals["share_host"] = "10.1.1.1"
    assert ns.from_settings(vals.get, lambda *a: "", "/p").host == "10.1.1.1"
    assert not ns.from_settings(lambda k: "", lambda *a: "", "/p").host


def test_list_get_put(server):
    srv, share, c = server
    es = c.listdir("")
    assert [e.name for e in es] == ["Unter", "A.h", "mit leer.ngc"]
    p = c.get("mit leer.ngc")
    assert p == os.path.join(share.local, "mit leer.ngc") and open(p).read() == "G0 X0\n"
    assert not os.path.exists(p + ".cyclo-tmp")
    assert {e.name: e.local for e in c.listdir("")}["mit leer.ngc"] == "gleich"
    local = os.path.join(share.local, "neu.h")
    with open(local, "w") as f:
        f.write("NEU\n")
    c.put(local, "Unter/neu.h")
    assert open(os.path.join(srv.root, "Unter", "neu.h")).read() == "NEU\n"
    assert not os.path.exists(os.path.join(srv.root, "Unter", "neu.h.cyclo-tmp"))
    assert [e.name for e in c.listdir("Unter")] == ["neu.h"]


def test_errors_and_abort(server):
    srv, share, c = server
    with pytest.raises(ns.ShareError, match="not found"):
        c.get("fehlt.h")
    assert not os.path.exists(os.path.join(share.local, "fehlt.h"))
    with pytest.raises(ns.ShareError):
        c.get("A.h", busy=lambda: True)          # Programm startet: abbrechen, nichts liegenlassen
    assert not os.path.exists(os.path.join(share.local, "A.h"))
    with pytest.raises(ns.ShareError, match="No such file"):
        c.listdir("gibtsnicht")


def test_share_view(server, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from cyclo.gui.sharews import ShareView

    srv, share, _c = server
    notes = []
    ctrl = SimpleNamespace(notify=lambda k, t: notes.append((k, t)))
    v = ShareView(ctrl, lambda: share, lambda s: ns.Client(s, runner=srv.run, popen=srv.popen))
    opened = []
    v.openRequested.connect(opened.append)

    def wait():
        end = time.time() + 5
        while (v.busy or v._jobs) and time.time() < end:
            app.processEvents()
            time.sleep(0.02)
        app.processEvents()

    v.refresh()
    wait()
    assert [e.name for e in v.entries] == ["Unter", "A.h", "mit leer.ngc"]
    v._double(v.tree.topLevelItem(1), 0)         # Datei: holen und öffnen
    wait()
    wait()
    assert opened == [os.path.join(share.local, "A.h")]
    v.machine_busy = True                        # Programm läuft: keine Übertragung
    v.fetch([v.entries[2]], confirm=False)
    assert notes[-1][0] == "error" and not os.path.exists(os.path.join(share.local, "mit leer.ngc"))
    v.machine_busy = False
    v._double(v.tree.topLevelItem(0), 0)         # Ordner: hinein
    wait()
    assert v.rel == "Unter" and v.entries == []
    v.upload(opened[0], confirm=False)
    wait()
    assert os.path.exists(os.path.join(srv.root, "Unter", "A.h"))
    v.go_up()
    wait()
    assert v.rel == ""


ZOLLER = ("<Data><Tool><TNo>12</TNo><Description>Test</Description><MeasureResult><FieldBaseName>Z"
          "</FieldBaseName><CalculatedActualRD>{0}</CalculatedActualRD></MeasureResult></Tool></Data>")


def test_remote_inbox(tmp_path, server):
    srv, share, c = server
    zdir = tmp_path / "server" / "Zoller"
    zdir.mkdir()
    (zdir / "T12.xml").write_text(ZOLLER.format(132.788))
    (zdir / "notiz.txt").write_text("x")
    (zdir / "frisch.xml").write_text(ZOLLER.format(1))            # wird evtl. noch geschrieben
    old = time.time() - 60
    os.utime(zdir / "T12.xml", (old, old))
    local = tmp_path / "Werkzeugvermessung"
    inbox = ns.RemoteInbox(c, str(zdir), str(local), str(tmp_path / "state.json"))
    got = inbox.sync()
    assert got == [str(local / "T12.xml")] and "132.788" in (local / "T12.xml").read_text()
    assert not (zdir / "T12.xml").exists() and len(os.listdir(zdir / "importiert")) == 1
    assert inbox.sync() == []                                    # nichts Neues
    # nur lesbar: Datei bleibt liegen, wird gemerkt und erst nach Änderung wieder geholt
    srv.readonly = True
    (zdir / "T5.xml").write_text(ZOLLER.format(50))
    os.utime(zdir / "T5.xml", (old, old))
    assert [os.path.basename(p) for p in inbox.sync()] == ["T5.xml"]
    assert inbox.sync() == []
    (zdir / "T5.xml").write_text(ZOLLER.format(51.5))
    os.utime(zdir / "T5.xml", (old + 5, old + 5))
    assert [os.path.basename(p) for p in inbox.sync()] == ["T5.xml"]
    assert "51.5" in (local / "T5.xml").read_text()


@pytest.mark.skipif(not os.environ.get("CYCLO_TEST_SSH"), reason="kein sshd (CYCLO_TEST_SSH=benutzer@host:port)")
def test_real_sshd(tmp_path):
    target, port = os.environ["CYCLO_TEST_SSH"].rsplit(":", 1)
    user, host = target.split("@")
    root = tmp_path / "srv"
    root.mkdir()
    (root / "X.h").write_text("x\n")
    s = ns.Share(host=host, user=user, path=str(root), port=int(port), local=str(tmp_path / "l"))
    c = ns.Client(s)
    assert [e.name for e in c.listdir()] == ["X.h"]
    assert open(c.get("X.h")).read() == "x\n"
    c.put(str(tmp_path / "l" / "X.h"), "Y.h")
    assert (root / "Y.h").read_text() == "x\n"
