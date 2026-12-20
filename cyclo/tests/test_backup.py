"""Datensicherung (cyclo-backup): sammeln, ZIP, Prüfsummen, Server, Wiederherstellen, Knopf „Aus“."""

import json
import os
import shlex
import sqlite3
import sys
import zipfile
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

import pytest  # noqa: E402

from cyclo import backup as bk  # noqa: E402
from cyclo import netshare as ns  # noqa: E402

NO_SYS = bk.Config(system=False, pac=False)


def _machine(tmp_path):
    """Kleine Maschine: INI-Ordner, Programme, Arbeitsordner, Einstellungen, ~/.ssh, Netzlaufwerk."""
    home = tmp_path / "home"
    m = home / "lcnc-cyclo" / "maschinen" / "Mikron"
    (m / "macros").mkdir(parents=True)
    (m / "Werkzeugvermessung").mkdir()
    (m / "__pycache__").mkdir()
    (m / "__pycache__" / "x.pyc").write_bytes(b"x")
    progs = home / "linuxcnc" / "nc_files"
    progs.mkdir(parents=True)
    (progs / "TEIL.h").write_text("0 BEGIN PGM TEIL MM\n")
    net = tmp_path / "mnt" / "datenpool"
    net.mkdir(parents=True)
    (net / "gross.ngc").write_text("G0\n")
    ini = m / "Mikron.ini"
    ini.write_text(
        "[EMC]\nMACHINE = Mikron\n[DISPLAY]\nPROGRAM_PREFIX = " + str(progs) + "\n"
        "[RS274NGC]\nPARAMETER_FILE = 5axis.var\n[EMCIO]\nTOOL_TABLE = 5axis.tbl\n"
        "[CYCLO]\nWORK_DIR = ~/.lcnc-cyclo\nTOOL_DB = " + str(home / "daten" / "werkzeuge.json") + "\n"
        "[CYCLO_FILES]\nROOT = Server | " + str(net) + "\n"
        "[MDE]\nDB = mde.sqlite\n"
        "[CYCLO_BACKUP]\nEXCLUDE = *.stl\nKEEP = 2\n")
    (m / "5axis.var").write_text("5221 12.5\n")
    (m / "5axis.tbl").write_text("T1 P1 Z50 ;Fräser\n")
    (m / "Mikron.hal").write_text("loadrt trivkins\n")
    (m / "macros" / "428remap.ngc").write_text("o<428remap> sub\n")
    (m / "Werkzeugvermessung" / "T1.xml").write_text("<x/>")
    (m / "modell.stl").write_text("solid")
    (m / "mde_live.json").write_text('{"t": 1}')
    (home / "daten").mkdir()
    (home / "daten" / "werkzeuge.json").write_text('{"tools": []}')
    (home / "daten" / "halter.json").write_text("[]")
    db = sqlite3.connect(str(m / "mde.sqlite"))
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE run (a)")
    db.execute("INSERT INTO run VALUES (42)")
    db.commit()           # offen lassen: Daten stehen noch im WAL
    work = home / ".lcnc-cyclo"
    work.mkdir()
    (work / "preset_doc.json").write_text("{}")
    cfg = home / ".config" / "lcnc-cyclo"
    cfg.mkdir(parents=True)
    (cfg / "einstellungen.json").write_text('{"share_host": "1.2.3.4"}')
    ssh = home / ".ssh"
    ssh.mkdir(mode=0o700)
    (ssh / "id_ed25519").write_text("KEY")
    os.chmod(ssh / "id_ed25519", 0o600)
    mounts = [(str(tmp_path / "mnt"), "cifs"), ("/", "ext4")]
    return SimpleNamespace(home=home, m=m, ini=str(ini), progs=progs, net=net, db=db, mounts=mounts)


@pytest.fixture
def mach(tmp_path, monkeypatch):
    mc = _machine(tmp_path)
    monkeypatch.setenv("HOME", str(mc.home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(bk, "STATE_FILE", str(mc.home / ".local" / "state" / "sicherung.json"))
    monkeypatch.setattr(bk, "_mounts", lambda: mc.mounts)
    yield mc
    mc.db.close()


def test_collect_everything_needed(mach):
    ini = bk.Ini(mach.ini)
    col = bk.Collector(ini, bk.config(ini), home=str(mach.home), mounts=mach.mounts)
    col.cfg.system = False
    arcs = {i.arc: i for i in col.collect()}
    for a in ("maschine/5axis.var", "maschine/5axis.tbl", "maschine/Mikron.ini", "maschine/macros/428remap.ngc",
              "maschine/Werkzeugvermessung/T1.xml", "maschine/mde.sqlite", "maschine/mde_live.json",
              "home/daten/werkzeuge.json", "home/daten/halter.json", "programme/TEIL.h",
              "arbeitsordner/preset_doc.json", "einstellungen/einstellungen.json"):
        assert a in arcs, a
    assert not any(a.startswith("home/.ssh") for a in arcs)     # private Schlüssel nur mit SSH = 1
    assert arcs["maschine/mde.sqlite"].sqlite
    assert not any("__pycache__" in a or a.endswith(".stl") or "-wal" in a for a in arcs)
    assert not any("gross.ngc" in a for a in arcs)          # Netzlaufwerk bleibt auf dem Server
    assert any("Netzlaufwerk" in s for s in col.skipped)


def test_ssh_only_when_enabled(mach, tmp_path):
    cfg = bk.Config(system=False, pac=False, ssh=True)
    p, _ = bk.create(mach.ini, out_dir=str(tmp_path), cfg=cfg, home=str(mach.home), with_info=False)
    home2 = tmp_path / "neu"
    _, plan = bk.plan_restore(p, home=str(home2))
    bk.restore(p, plan)
    assert oct(os.stat(home2 / ".ssh" / "id_ed25519").st_mode & 0o777) == "0o600"
    assert bk.config(bk.Ini(mach.ini)).ssh is False


def test_untracked_repo_files(mach, tmp_path):
    import subprocess

    repo = mach.home / "lcnc-cyclo"
    g = ["git", "-C", str(repo), "-c", "user.email=a@b", "-c", "user.name=t"]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / ".gitignore").write_text("*.o\n")
    (repo / "README").write_text("x")
    subprocess.run(g + ["add", ".gitignore", "README"], check=True)
    subprocess.run(g + ["commit", "-qm", "x"], check=True)
    (repo / "nc_files" / "CAD_CAM").mkdir(parents=True)
    (repo / "nc_files" / "CAD_CAM" / "teil.step").write_text("ISO")
    (repo / "x.o").write_text("bin")
    ini = bk.Ini(mach.ini)
    col = bk.Collector(ini, NO_SYS, home=str(mach.home), mounts=mach.mounts)
    arcs = {i.arc for i in col.collect()}
    assert "repo/nc_files/CAD_CAM/teil.step" in arcs
    assert "repo/x.o" not in arcs and "repo/README" not in arcs
    assert not any(a.startswith("repo/maschinen/") for a in arcs)   # schon unter maschine/


def test_config_prefs_before_ini(mach):
    ini = bk.Ini(mach.ini)
    c = bk.config(ini)
    assert c.ask == bk.DEFAULT_ASK and c.keep == 2 and c.exclude == ["*.stl"]
    vals = {"backup_ask": False, "backup_path": "/srv/sich/", "backup_keep": 7}
    c = bk.config(ini, vals.get)
    assert c.ask == () and c.server_path == "/srv/sich" and c.keep == 7
    with open(mach.ini, "a") as f:
        f.write("ASK = poweroff, lcnc_restart\n")
    assert bk.config(bk.Ini(mach.ini)).ask == ("poweroff", "lcnc_restart")


def test_create_verify_restore_roundtrip(mach, tmp_path):
    out = tmp_path / "aus"
    path, man = bk.create(mach.ini, out_dir=str(out), cfg=NO_SYS, home=str(mach.home), with_info=False)
    assert os.path.basename(path).startswith("Mikron_") and path.endswith(".zip")
    assert bk.verify(path) == []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        assert "manifest.json" in names and "WIEDERHERSTELLEN.txt" in names
        dbfile = tmp_path / "x.sqlite"
        dbfile.write_bytes(z.read("maschine/mde.sqlite"))
    assert sqlite3.connect(str(dbfile)).execute("SELECT a FROM run").fetchall() == [(42,)]  # WAL-Inhalt dabei

    # neue Platte: anderer Benutzer, Maschinenordner noch leer
    home2 = tmp_path / "neu"
    man2, plan = bk.plan_restore(path, home=str(home2))
    assert any("Home" in n for n in plan.notes)
    assert bk.restore(path, plan) == len(plan.writes)
    m2 = home2 / "lcnc-cyclo" / "maschinen" / "Mikron"
    assert (m2 / "5axis.var").read_text() == "5221 12.5\n"
    assert (home2 / "daten" / "werkzeuge.json").exists()
    assert (home2 / "linuxcnc" / "nc_files" / "TEIL.h").exists()
    assert (home2 / ".config" / "lcnc-cyclo" / "einstellungen.json").exists()
    assert not (home2 / ".ssh").exists()

    # nur ein Teil, Maschinenordner an anderer Stelle
    other = tmp_path / "anders"
    _, plan = bk.plan_restore(path, home=str(home2), ini_dir=str(other), kinds={"maschine"})
    assert plan.writes and all(d.startswith(str(other)) for _, d, _, _ in plan.writes)


def test_verify_detects_damage(mach, tmp_path):
    path, _ = bk.create(mach.ini, out_dir=str(tmp_path), cfg=NO_SYS, home=str(mach.home), with_info=False)
    bad = tmp_path / "kaputt.zip"
    with zipfile.ZipFile(path) as zi, zipfile.ZipFile(bad, "w") as zo:
        for n in zi.namelist():
            data = zi.read(n)
            zo.writestr(n, b"anders" if n == "maschine/5axis.var" else data)
    assert bk.verify(str(bad)) == ["Prüfsumme falsch: maschine/5axis.var"]


def test_local_prune_keeps_newest(mach, tmp_path):
    cfg = bk.Config(system=False, pac=False, local_keep=2)
    names = []
    for i in range(4):
        p, _ = bk.create(mach.ini, out_dir=str(tmp_path), cfg=cfg, home=str(mach.home), with_info=False,
                         t=1_800_000_000 + i * 60)
        names.append(os.path.basename(p))
    (tmp_path / "Anderes_vm_2026-01-01_000000.zip").write_text("x")
    assert sorted(n for n in os.listdir(tmp_path) if n.startswith("Mikron")) == names[-2:]
    assert (tmp_path / "Anderes_vm_2026-01-01_000000.zip").exists()


def test_git_info_patch(tmp_path):
    import subprocess

    r = tmp_path / "repo"
    (r / "maschinen").mkdir(parents=True)
    g = ["git", "-C", str(r), "-c", "user.email=a@b", "-c", "user.name=t"]
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    (r / "a.txt").write_text("1\n")
    subprocess.run(g + ["add", "."], check=True)
    subprocess.run(g + ["commit", "-qm", "x"], check=True)
    (r / "a.txt").write_text("2\n")
    info, files = bk.git_info(str(r / "maschinen"))
    assert len(info["commit"]) == 40 and info["describe"].endswith("-dirty")
    assert b"+2" in files["git_lokale_aenderungen.patch"]


def test_cmd_output_latin1(tmp_path):
    script = tmp_path / "latin"
    script.write_bytes(b"#!/bin/sh\nprintf 'Gro\\337e\\n'\n")
    script.chmod(0o755)
    assert bk._cmd([str(script)]) == "Große\n"


class Server:
    """ssh (mkdir/find/mv/rm) und sftp put auf einem lokalen Ordner."""

    def __init__(self):
        from test_netshare import FakeServer

        self.fake = FakeServer("/")
        self.popen = self.fake.popen

    def run(self, cmd, capture_output=True, text=True, timeout=None):
        remote = shlex.split(cmd[-1])
        if remote[0] == "rm":
            for p in remote[2:]:
                os.unlink(p)
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        return self.fake.run(cmd, capture_output, text, timeout)


def test_upload_and_server_prune(mach, tmp_path):
    srv = Server()
    share = ns.Share(host="192.168.21.105", user="steffen", path=str(tmp_path / "srv" / "Sicherung"))
    sent = []
    for i in range(3):
        p, _ = bk.create(mach.ini, out_dir=str(tmp_path / "lokal"), cfg=NO_SYS, home=str(mach.home),
                         with_info=False, t=1_800_000_000 + i * 60)
        gone = bk.upload(p, share, keep=2, runner=srv.run, popen=srv.popen)
        sent.append(os.path.basename(p))
    assert gone == [sent[0]]
    assert sorted(os.listdir(share.path)) == sent[1:]
    assert [e.name for e in sorted(bk.list_server(share, runner=srv.run), key=lambda e: e.name)] == sent[1:]


def test_run_backup_without_server_saves_state(mach):
    st = bk.run_backup(mach.ini, {"backup_path": "", "share_host": "", "share_user": "", "share_path": "",
                                  "share_port": 22, "share_key": "", "share_local": "",
                                  "backup_ask": True, "backup_keep": 30}.get)
    assert os.path.exists(st["zip"]) and "nur lokal" in st["fehler"]
    assert bk.last_backup()["zip"] == st["zip"]


def test_cli_files_and_restore_probe(mach, tmp_path, capsys):
    assert bk.main(["--ini", mach.ini, "files"]) == 0
    assert "maschine:" in capsys.readouterr().out
    p, _ = bk.create(mach.ini, out_dir=str(tmp_path), cfg=NO_SYS, home=str(mach.home), with_info=False)
    assert bk.main(["restore", p, "--probe"]) == 0
    out = capsys.readouterr().out
    assert "maschine/5axis.var" in out and "Dateien zurückschreiben" in out


# ---------------------------------------------------------------------------- Knopf „Aus“
def test_off_button_backup_line_and_helper(mach, monkeypatch, tmp_path):
    pytest.importorskip("PyQt5.QtWidgets")
    from cyclo.gui import system

    calls = []
    monkeypatch.setattr(system, "_after_exit", lambda cmd, before=None: calls.append((cmd, before)))
    st = SimpleNamespace(interp="idle", machine_on=False)
    ctrl = SimpleNamespace(backend=SimpleNamespace(poll=lambda: st), ini_path=mach.ini,
                           ini_value=lambda s, k, d=None: d)
    win = SimpleNamespace(ctrl=ctrl)
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(app, "quit", lambda: None)

    req = tmp_path / "req"
    monkeypatch.setenv("CYCLO_SESSION_REQUEST", str(req))
    system.run(win, "poweroff", confirm=False, backup=True)
    assert req.read_text() == "poweroff\nsystemctl poweroff\nbackup\n"
    system.run(win, "lcnc_quit", confirm=False, backup=True)
    assert req.read_text() == "quit\nbackup\n"
    system.run(win, "lcnc_restart", confirm=False, backup=False)
    assert req.read_text() == "restart\n"

    monkeypatch.delenv("CYCLO_SESSION_REQUEST")
    system.run(win, "reboot", confirm=False, backup=True)
    cmd, before = calls[-1]
    assert cmd == ["systemctl", "reboot"] and before[-4:] == ["--ini", mach.ini, "create", "--gui"]
    system.run(win, "lcnc_quit", confirm=False, backup=True)
    assert calls[-1][0] is None and calls[-1][1][-1] == "--gui"


def test_ask_backup_skips_when_not_configured(mach, monkeypatch):
    pytest.importorskip("PyQt5.QtWidgets")
    from cyclo import prefs
    from cyclo.gui import system

    win = SimpleNamespace(ctrl=SimpleNamespace(ini_path=None))
    assert system.ask_backup(win, "poweroff") is False
    win.ctrl.ini_path = mach.ini
    assert system.ask_backup(win, "gui") is False
    assert system.ask_backup(win, "lcnc_restart") is False      # nicht in ASK
    monkeypatch.setattr(prefs, "get", lambda k: False if k == "backup_ask" else "")
    assert system.ask_backup(win, "poweroff") is False


def test_session_script_runs_backup():
    src = open(os.path.join(HERE, "..", "install", "cyclo-session"), encoding="utf-8").read()
    assert "grep -qx backup" in src and "create --gui" in src


def test_manifest_records_sources(mach, tmp_path):
    p, man = bk.create(mach.ini, out_dir=str(tmp_path), cfg=NO_SYS, home=str(mach.home), with_info=False)
    with zipfile.ZipFile(p) as z:
        m = json.loads(z.read("manifest.json"))
    f = next(x for x in m["files"] if x["arc"] == "maschine/5axis.var")
    assert f["src"] == str(mach.m / "5axis.var") and len(f["sha256"]) == 64 and m["ini_dir"] == str(mach.m)
