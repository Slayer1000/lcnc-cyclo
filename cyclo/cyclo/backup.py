"""Datensicherung der Maschine: alles, was nach einem Plattentausch fehlen würde, in eine ZIP-Datei.

Gesichert wird (Pfade aus der Maschinen-INI, ``~`` = Benutzer der Steuerung):

==================  ===========================================================================
``maschine/``       der ganze INI-Ordner: INI, HAL, Seiten, Makros, Nullpunkte (``*.var``),
                    Werkzeugtabelle, Werkzeug-/Halter-/Spannmittel-/Schnittdaten (JSON),
                    Werkzeugvermessung, Rückzugspunkte, MDE-Datenbank (konsistent über die
                    SQLite-Sicherungsfunktion), ``mde_live.json``
``extern/``         Dateien aus der INI, die außerhalb des INI-Ordners liegen (TOOL_DB, MDE DB …)
``programme/``      NC-Programme: ``[DISPLAY] PROGRAM_PREFIX`` und lokale ``[CYCLO_FILES] ROOT``
                    (Netzlaufwerke nicht – die liegen schon auf dem Server)
``arbeitsordner/``  ``[CYCLO] WORK_DIR`` (Bezugspunkt-Doku, MDI, Dateiablage, Papierkorb)
``einstellungen/``  ``~/.config/lcnc-cyclo`` (persönliche Einstellungen, Sprache, Tauschlaufwerk)
``home/``           ``~/.xinitrc``, ``~/pac_sicherung``, zusätzliche ``[CYCLO_BACKUP] INCLUDE``;
                    ``~/.ssh`` nur mit ``SSH = 1`` (private Schlüssel, Vorgabe aus)
``repo/``           nicht versionierte Dateien im Repo außerhalb des INI-Ordners (z. B. eigene
                    Programme unter ``nc_files/``)
``system/``         lesbare Systemdateien der Maschineninstallation (EtherCAT, Netz, Firewall,
                    udev, Kiosk) – zur Kontrolle und zum Zurückschreiben mit ``--system``
``info/``           Git-Stand des Repos samt lokaler Änderungen (Patch), Paketliste, Kernel,
                    Netz, EtherCAT-Teilnehmer, serielle Adapter, PAC3100-Einstellungen
==================  ===========================================================================

Dazu ``manifest.json`` (Herkunft, Größe, SHA-256 jeder Datei) und ``WIEDERHERSTELLEN.txt``.

Die Sicherung läuft normalerweise nach dem Beenden von LinuxCNC (Knopf *Aus*), weil LinuxCNC die
Nullpunkte erst beim Beenden in die ``.var`` schreibt und der MDE-Dienst dann die Datenbank
freigegeben hat. Abgelegt wird lokal (``~/cyclo-sicherung``, die letzten ``LOCAL_KEEP``) und per
SSH/SFTP auf dem Server (Zugang wie beim Tauschlaufwerk, Ordner ``backup_path`` bzw.
``[CYCLO_BACKUP] SERVER_PATH``, die letzten ``KEEP`` bleiben).

    [CYCLO_BACKUP]
    ASK = poweroff reboot lcnc_quit   # bei welchen Aktionen von "Aus" gefragt wird; "nie" = aus
    SERVER_PATH = /Datenpool/LinuxCNC/Sicherung
    KEEP = 30                          # Sicherungen auf dem Server
    LOCAL_DIR = ~/cyclo-sicherung
    LOCAL_KEEP = 3
    INCLUDE = ~/linuxcnc/configs/alt   # weitere Ordner/Dateien (mehrfach)
    EXCLUDE = *.stl                    # Muster, die nicht mitkommen (mehrfach)
    SYSTEM = 1                         # Systemdateien mitsichern
    SSH = 0                            # ~/.ssh mitsichern (Vorgabe aus: private Schlüssel)
    PAC = 1                            # Einstellungen des Energiezählers auslesen
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import shlex
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile
from dataclasses import dataclass, field

from .i18n import _t

FORMAT = 1
STATE_FILE = os.path.join(os.environ.get("XDG_STATE_HOME", os.path.expanduser("~/.local/state")),
                          "lcnc-cyclo", "sicherung.json")
DEFAULT_ASK = ("poweroff", "reboot", "lcnc_quit")

# Immer ausgelassen (Zwischendateien, Caches, Sperren)
SKIP_PATTERNS = ("*.cyclo-tmp", "__pycache__", "*.pyc", "*-wal", "*-shm", "*.sqlite-journal", ".git",
                 "*.lock", "*.swp", "*~", ".Trash-*")

# Systemdateien der Maschineninstallation (install-maschine-debian13.sh, Kiosk, Netz)
SYSTEM_FILES = (
    "/etc/default/lcnc-cyclo", "/etc/default/lcnc-cyclo-netz", "/etc/ethercat.conf",
    "/etc/udev/rules.d/99-*.rules", "/etc/network/interfaces", "/etc/network/interfaces.d/*",
    "/etc/systemd/network/*", "/etc/NetworkManager/conf.d/*", "/etc/nftables.conf", "/etc/nftables.d/*",
    "/etc/sysctl.d/90-*.conf", "/etc/hosts", "/etc/hostname", "/etc/fstab", "/etc/default/grub",
    "/etc/nsswitch.conf", "/etc/sudoers.d/lcnc-cyclo-power", "/etc/systemd/system/getty@tty1.service.d/*",
    "/etc/security/limits.d/*", "/etc/X11/xorg.conf.d/*", "/etc/modprobe.d/*", "/etc/apt/sources.list",
    "/etc/apt/sources.list.d/*",
)
HOME_FILES = ("~/.xinitrc", "~/.bash_profile", "~/.profile", "~/.bashrc", "~/pac_sicherung",
              "~/.config/autostart", "~/.local/share/applications")
NETWORK_FS = ("nfs", "nfs4", "cifs", "smb3", "smbfs", "fuse.sshfs", "sshfs", "davfs", "fuse.rclone")


# ---------------------------------------------------------------------------- INI
def read_ini(path: str) -> dict:
    """INI lesen: {ABSCHNITT: {SCHLÜSSEL: [Werte…]}} (LinuxCNC erlaubt Schlüssel mehrfach)."""
    data, sec = {}, None
    with open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if not line or line[0] in "#;":
                continue
            m = re.match(r"\[([^\]]+)\]", line)
            if m:
                sec = m.group(1).strip().upper()
                data.setdefault(sec, {})
                continue
            if sec and "=" in line:
                k, v = line.split("=", 1)
                v = re.split(r"\s+#", v, maxsplit=1)[0].strip()
                data[sec].setdefault(k.strip().upper(), []).append(v)
    return data


class Ini:
    def __init__(self, path: str):
        self.path = os.path.abspath(path)
        self.dir = os.path.dirname(self.path)
        self.data = read_ini(self.path)

    def get(self, sec, key, default=None):
        v = self.data.get(sec, {}).get(key)
        return v[0] if v else default

    def all(self, sec, key) -> list[str]:
        return list(self.data.get(sec, {}).get(key, []))

    def resolve(self, p: str) -> str:
        p = os.path.expanduser(p)
        return os.path.normpath(p if os.path.isabs(p) else os.path.join(self.dir, p))


# ---------------------------------------------------------------------------- Einstellungen
@dataclass
class Config:
    ask: tuple = DEFAULT_ASK
    server_path: str = ""
    keep: int = 30
    local_dir: str = "~/cyclo-sicherung"
    local_keep: int = 3
    include: list = field(default_factory=list)
    exclude: list = field(default_factory=list)
    system: bool = True
    ssh: bool = False
    pac: bool = True


def _bool(v, default=True):
    if v is None or str(v).strip() == "":
        return default
    return str(v).strip().lower() not in ("0", "nein", "no", "false", "aus", "off")


def _int(v, default):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return default


def config(ini: Ini, get=None) -> Config:
    """Einstellungen: persönliche Einstellungen (``get(key)``) vor INI ``[CYCLO_BACKUP]``."""
    get = get or (lambda k: None)
    s = "CYCLO_BACKUP"
    ask_raw = ini.get(s, "ASK", None)
    if get("backup_ask") is False:
        ask = ()
    elif ask_raw is None:
        ask = DEFAULT_ASK
    else:
        ask = tuple(a for a in re.split(r"[\s,;]+", ask_raw.lower()) if a and a not in ("nie", "never", "0", "aus"))
    return Config(
        ask=ask,
        server_path=(str(get("backup_path") or "").strip() or ini.get(s, "SERVER_PATH", "") or "").rstrip("/"),
        keep=_int(get("backup_keep") or ini.get(s, "KEEP"), 30),
        local_dir=ini.get(s, "LOCAL_DIR", "~/cyclo-sicherung") or "~/cyclo-sicherung",
        local_keep=_int(ini.get(s, "LOCAL_KEEP"), 3),
        include=ini.all(s, "INCLUDE"),
        exclude=ini.all(s, "EXCLUDE"),
        system=_bool(ini.get(s, "SYSTEM")),
        ssh=_bool(ini.get(s, "SSH"), default=False),
        pac=_bool(ini.get(s, "PAC")),
    )


def last_backup() -> dict:
    """Letzte Sicherung ({"t", "zip", "server", "fehler"}) oder {}."""
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save_state(d: dict):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
    os.replace(tmp, STATE_FILE)


# ---------------------------------------------------------------------------- Sammeln
@dataclass
class Item:
    src: str          # absoluter Pfad auf der Maschine
    arc: str          # Name im ZIP
    kind: str         # maschine | extern | programme | arbeitsordner | einstellungen | home | system
    sqlite: bool = False


def _mounts() -> list[tuple[str, str]]:
    out = []
    try:
        with open("/proc/mounts") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 3:
                    out.append((parts[1].replace("\\040", " "), parts[2]))
    except OSError:
        pass
    return sorted(out, key=lambda m: len(m[0]), reverse=True)


def is_network_path(path: str, mounts=None) -> bool:
    path = os.path.abspath(path)
    for mp, fs in (mounts if mounts is not None else _mounts()):
        if path == mp or path.startswith(mp.rstrip("/") + "/"):
            return fs in NETWORK_FS
    return False


def _inside(path: str, root: str) -> bool:
    path, root = os.path.abspath(path), os.path.abspath(root)
    return path == root or path.startswith(root.rstrip("/") + "/")


class Collector:
    def __init__(self, ini: Ini, cfg: Config, home: str | None = None, prefs_get=None, mounts=None):
        self.ini = ini
        self.cfg = cfg
        self.home = os.path.abspath(home or os.path.expanduser("~"))
        self.get = prefs_get or (lambda k: None)
        self.mounts = _mounts() if mounts is None else mounts
        self.items: list[Item] = []
        self.skipped: list[str] = []     # nicht lesbar / Netzlaufwerk / fehlt
        self.roots: list[str] = []       # schon ganz gesicherte Ordner
        self._seen: set[str] = set()

    def _excluded(self, name: str, rel: str) -> bool:
        for pat in SKIP_PATTERNS + tuple(self.cfg.exclude):
            if fnmatch.fnmatch(name, pat) or fnmatch.fnmatch(rel, pat):
                return True
        return False

    def _expand(self, p: str) -> str:
        """``~`` auf das Home der Sicherung beziehen (in Tests ein anderes)."""
        if p == "~" or p.startswith("~/"):
            return os.path.join(self.home, p[2:])
        return os.path.expanduser(p)

    def add_file(self, src: str, arc: str, kind: str):
        src = os.path.abspath(src)
        if src in self._seen or not os.path.isfile(src):
            return
        if not os.access(src, os.R_OK):
            self.skipped.append(f"nicht lesbar: {src}")
            return
        self._seen.add(src)
        self.items.append(Item(src, arc, kind, sqlite=src.endswith((".sqlite", ".sqlite3", ".db")) and _is_sqlite(src)))

    def add_tree(self, root: str, arc: str, kind: str, whole_root=True):
        root = os.path.abspath(root)
        if not os.path.exists(root):
            return
        if is_network_path(root, self.mounts):
            self.skipped.append(f"Netzlaufwerk, nicht gesichert: {root}")
            return
        if os.path.isfile(root):
            self.add_file(root, arc, kind)
            return
        if whole_root:
            self.roots.append(root)
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            rel_dir = os.path.relpath(dirpath, root)
            keep = []
            for d in sorted(dirnames):
                full = os.path.join(dirpath, d)
                rel = os.path.normpath(os.path.join(rel_dir, d))
                if self._excluded(d, rel) or os.path.islink(full) or is_network_path(full, self.mounts):
                    continue
                keep.append(d)
            dirnames[:] = keep
            for fn in sorted(filenames):
                rel = os.path.normpath(os.path.join(rel_dir, fn))
                if self._excluded(fn, rel):
                    continue
                full = os.path.join(dirpath, fn)
                if os.path.islink(full):
                    continue
                self.add_file(full, f"{arc}/{rel}", kind)

    def covered(self, path: str) -> bool:
        return any(_inside(path, r) for r in self.roots)

    def _home_arc(self, path: str) -> str:
        path = os.path.abspath(path)
        if _inside(path, self.home):
            return "home/" + os.path.relpath(path, self.home)
        return "extern" + path

    def collect(self) -> list[Item]:
        ini = self.ini
        # 1. INI-Ordner komplett
        self.add_tree(ini.dir, "maschine", "maschine")
        # 2. Dateien aus der INI außerhalb des INI-Ordners
        tool_db = ini.resolve(ini.get("CYCLO", "TOOL_DB", "werkzeuge.json"))
        tdir = os.path.dirname(tool_db)
        refs = [tool_db, ini.resolve(ini.get("RS274NGC", "PARAMETER_FILE", "linuxcnc.var")),
                ini.resolve(ini.get("EMCIO", "TOOL_TABLE", "tool.tbl")),
                ini.resolve(ini.get("MDE", "DB", "mde.sqlite"))]
        for key, default in (("CUT_DATA", "schnittdaten.json"), ("HOLDER_DB", "halter.json"),
                             ("FIXTURE_DB", "spannmittel.json")):
            p = os.path.expanduser(ini.get("CYCLO", key, default) or default)
            refs.append(os.path.normpath(p if os.path.isabs(p) else os.path.join(tdir, p)))
        refs.append(os.path.join(tdir, "kalibrieraufbau.json"))
        pres = (ini.get("CYCLO", "PRESETTER_DIR", "Werkzeugvermessung") or "").strip()
        if pres and pres.lower() not in ("0", "aus", "off", "no"):
            refs.append(ini.resolve(pres))
        mde_db = ini.resolve(ini.get("MDE", "DB", "mde.sqlite"))
        refs.append(os.path.splitext(mde_db)[0] + "_live.json")
        for p in refs:
            if os.path.exists(p) and not self.covered(p):
                if os.path.isdir(p):
                    self.add_tree(p, self._home_arc(p), "extern")
                else:
                    self.add_file(p, self._home_arc(p), "extern")
        # 3. Arbeitsordner und Einstellungen
        work = self._expand(ini.get("CYCLO", "WORK_DIR", "~/.lcnc-cyclo") or "~/.lcnc-cyclo")
        if not self.covered(work):
            self.add_tree(work, "arbeitsordner", "arbeitsordner")
        cfgdir = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.join(self.home, ".config")), "lcnc-cyclo")
        self.add_tree(cfgdir, "einstellungen", "einstellungen")
        # 4. NC-Programme
        prog = ini.get("DISPLAY", "PROGRAM_PREFIX")
        progs = []
        if prog:
            progs.append(("programme", ini.resolve(prog)))
        for entry in ini.all("CYCLO_FILES", "ROOT"):
            name, _, path = entry.partition("|")
            if not path:
                name, path = os.path.basename(entry.rstrip("/")) or entry, entry
            progs.append(("programme/" + _safe(name.strip()), ini.resolve(path.strip())))
        share_local = str(self.get("share_local") or "").strip()
        if share_local:
            progs.append(("programme/Tauschlaufwerk", os.path.expanduser(share_local)))
        for arc, p in progs:
            if os.path.exists(p) and not self.covered(p):
                self.add_tree(p, arc, "programme")
        # 5. Home: SSH, Kiosk, PAC-Sicherungen, eigene Einträge
        if self.cfg.ssh:
            self.add_tree(os.path.join(self.home, ".ssh"), "home/.ssh", "home")
        for p in HOME_FILES:
            full = os.path.join(self.home, p[2:])
            if os.path.exists(full) and not self.covered(full):
                self.add_tree(full, self._home_arc(full), "home")
        for p in self.cfg.include:
            full = ini.resolve(self._expand(p))
            if not os.path.exists(full):
                self.skipped.append(f"fehlt (INCLUDE): {full}")
            elif not self.covered(full):
                self.add_tree(full, self._home_arc(full), "home")
        # 6. Nicht versionierte Dateien im Repo (eigene Programme, CAD-Dateien …), die sonst nirgends dabei sind
        root = repo_root(ini.dir)
        if root:
            out = _cmd_bytes(["git", "-C", root, "ls-files", "--others", "--exclude-standard", "-z"], timeout=30)
            for rel in sorted(os.fsdecode(x) for x in out.split(b"\0") if x):
                full = os.path.join(root, rel)
                name = os.path.basename(rel)
                if self.covered(full) or self._excluded(name, rel) or "/__pycache__/" in "/" + rel:
                    continue
                self.add_file(full, "repo/" + rel, "repo")
        # 7. Systemdateien
        if self.cfg.system:
            import glob

            for pat in SYSTEM_FILES:
                for p in sorted(glob.glob(pat)):
                    if os.path.isfile(p):
                        self.add_file(p, "system" + p, "system")
        return self.items


def _safe(name: str) -> str:
    return re.sub(r"[^\w.\- ]+", "_", name).strip() or "Ablage"


def _is_sqlite(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            return f.read(16) == b"SQLite format 3\x00"
    except OSError:
        return False


# ---------------------------------------------------------------------------- Info
def _cmd_bytes(args, timeout=10, cwd=None) -> bytes:
    """Befehl ausführen, Ausgabe als Bytes (manche Werkzeuge geben Latin-1 aus, z. B. ethercat)."""
    if not shutil.which(args[0]):
        return b""
    try:
        r = subprocess.run(args, capture_output=True, timeout=timeout, cwd=cwd)
        return r.stdout if r.returncode == 0 or r.stdout else (r.stderr or b"")
    except (OSError, subprocess.SubprocessError) as e:
        return f"({args[0]}: {e})\n".encode()


def _decode(b: bytes) -> str:
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("latin-1")


def _cmd(args, timeout=10, cwd=None) -> str:
    return _decode(_cmd_bytes(args, timeout, cwd))


def repo_root(path: str) -> str:
    out = _cmd(["git", "-C", path, "rev-parse", "--show-toplevel"]).strip()
    return out if out and os.path.isdir(out) else ""


def git_info(path: str) -> tuple[dict, dict[str, str]]:
    """(Kurzinfo, {Dateiname: Inhalt}) zum Git-Stand des Repos, in dem ``path`` liegt."""
    root = repo_root(path)
    if not root:
        return {}, {}
    g = lambda *a: _cmd(["git", "-C", root, *a]).strip()  # noqa: E731
    info = {"repo": root, "commit": g("rev-parse", "HEAD"), "branch": g("rev-parse", "--abbrev-ref", "HEAD"),
            "remote": g("remote", "get-url", "origin"), "describe": g("describe", "--always", "--dirty")}
    files = {
        "git_status.txt": g("status", "--porcelain=v1", "--branch") + "\n",
        "git_lokale_aenderungen.patch": _cmd_bytes(["git", "-C", root, "diff", "HEAD", "--binary"], timeout=30),
        "git_nicht_versioniert.txt": g("ls-files", "--others", "--exclude-standard") + "\n",
        "git_log.txt": g("log", "--oneline", "-n", "30") + "\n",
    }
    return info, files


def system_info(ini: Ini, cfg: Config) -> dict[str, str]:
    files = {
        "uname.txt": _cmd(["uname", "-a"]),
        "os-release.txt": open("/etc/os-release").read() if os.path.exists("/etc/os-release") else "",
        "pakete.txt": _cmd(["dpkg-query", "-W", "-f", "${Package}\t${Version}\n"], timeout=30),
        "pakete_manuell.txt": _cmd(["apt-mark", "showmanual"], timeout=30),
        "netz.txt": _cmd(["ip", "-br", "addr"]) + "\n" + _cmd(["ip", "route"]),
        "usb.txt": _cmd(["lsusb"]),
        "seriell.txt": _cmd(["ls", "-l", "/dev/serial/by-id/"]),
        "crontab.txt": _cmd(["crontab", "-l"]),
        "kernel_cmdline.txt": open("/proc/cmdline").read() if os.path.exists("/proc/cmdline") else "",
    }
    if shutil.which("ethercat"):
        files["ethercat_slaves.txt"] = _cmd(["ethercat", "slaves", "-v"], timeout=5)
        files["ethercat_master.txt"] = _cmd(["ethercat", "master"], timeout=5)
    if cfg.pac and "MDE" in ini.data and ini.get("MDE", "SIM", "0") != "1" and shutil.which("pac-tool") \
            and not lcnc_running():
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "pac.json")
            log = _cmd(["pac-tool", "--ini", ini.path, "dump", "--json", out], timeout=30)
            if os.path.exists(out):
                files["pac3100_einstellungen.json"] = open(out, encoding="utf-8").read()
            else:
                files["pac3100_fehler.txt"] = log
    return {k: v for k, v in files.items() if v}


def lcnc_running() -> bool:
    for name in ("milltask", "linuxcncsvr"):
        if _cmd(["pgrep", "-x", name]).strip():
            return True
    return False


# ---------------------------------------------------------------------------- Erstellen
RESTORE_TXT = """LCNC-Cyclo – Sicherung {name}
erstellt {when} auf {host} (Benutzer {user}), INI {ini}

Wiederherstellen nach Plattentausch
-----------------------------------
1. Debian 13 neu installieren, gleicher Benutzername ({user}) ist am einfachsten.
2. Repo klonen und das Maschinen-Installationsskript laufen lassen:
       git clone {remote} {repo}
       cd {repo} && git checkout {commit}
       cyclo/install/install-maschine-debian13.sh
   (stellt EtherCAT, Netz, Firewall, udev, Kiosk ein und baut LinuxCNC)
3. Sicherung zurückspielen (holt sie bei Bedarf vom Server, Tauschlaufwerk vorher einrichten
   mit cyclo-tauschlaufwerk oder die ZIP-Datei per USB-Stick kopieren):
       cyclo-backup restore {name}            # Programme, Tabellen, Einstellungen, MDE …
       cyclo-backup restore {name} --system   # zusätzlich Systemdateien (fragt nach sudo)
   Ohne cyclo-backup: ZIP auspacken, maschine/ -> {inidir}, home/ -> ~ usw. (siehe manifest.json).
4. Lokale Änderungen am Repo außerhalb des Maschinenordners stehen in
   info/git_lokale_aenderungen.patch (git apply).
5. Steuerung starten, Nullpunkte, Werkzeuge und MDE kontrollieren.
"""


def backup_name(ini: Ini, t: float | None = None) -> str:
    machine = _safe(ini.get("EMC", "MACHINE", "") or os.path.splitext(os.path.basename(ini.path))[0]).replace(" ", "_")
    host = _safe(socket.gethostname()).replace(" ", "_")
    return f"{machine}_{host}_{time.strftime('%Y-%m-%d_%H%M%S', time.localtime(t or time.time()))}.zip"


def name_pattern(name: str) -> re.Pattern:
    """Muster für alle Sicherungen derselben Maschine (gleicher Anfang bis zum Datum)."""
    prefix = re.sub(r"_\d{4}-\d\d-\d\d_\d{6}\.zip$", "", name)
    return re.compile(re.escape(prefix) + r"_\d{4}-\d\d-\d\d_\d{6}\.zip$")


def create(ini_path: str, out_dir: str | None = None, cfg: Config | None = None, prefs_get=None,
           progress=None, home: str | None = None, with_info=True, t: float | None = None) -> tuple[str, dict]:
    """Sicherung als ZIP schreiben. Gibt (Pfad, Manifest) zurück."""
    say = progress or (lambda msg: None)
    ini = Ini(ini_path)
    cfg = cfg or config(ini, prefs_get)
    out_dir = os.path.expanduser(out_dir or cfg.local_dir)
    os.makedirs(out_dir, exist_ok=True)
    t = t or time.time()
    name = backup_name(ini, t)
    say("Dateien sammeln …")
    col = Collector(ini, cfg, home=home, prefs_get=prefs_get)
    items = col.collect()
    git, git_files = git_info(ini.dir) if with_info else ({}, {})
    info_files = system_info(ini, cfg) if with_info else {}
    manifest = {
        "format": FORMAT, "name": name, "created": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)),
        "host": socket.gethostname(), "user": os.environ.get("USER", ""), "home": col.home,
        "ini": ini.path, "ini_dir": ini.dir, "machine": ini.get("EMC", "MACHINE", ""),
        "lcnc_running": lcnc_running(), "git": git, "skipped": col.skipped, "files": [],
    }
    path = os.path.join(out_dir, name)
    tmp = path + ".part"
    total = len(items)
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z, \
            tempfile.TemporaryDirectory() as td:
        for i, it in enumerate(items):
            if i % 50 == 0:
                say(f"Packen {i}/{total} …")
            src = it.src
            if it.sqlite:   # konsistente Kopie, auch wenn noch jemand schreibt
                src = os.path.join(td, f"db{i}.sqlite")
                try:
                    a = sqlite3.connect(f"file:{it.src}?mode=ro", uri=True, timeout=10)
                    b = sqlite3.connect(src)
                    a.backup(b)
                    b.close()
                    a.close()
                except sqlite3.Error as e:
                    manifest["skipped"].append(f"SQLite-Kopie fehlgeschlagen ({e}), Datei direkt: {it.src}")
                    src = it.src
            try:
                it.arc.encode("utf-8")      # Dateiname mit kaputter Kodierung: ZIP/Manifest gehen nicht
                st = os.stat(it.src)
                h = _sha256(src)
                z.write(src, it.arc)
            except (OSError, UnicodeError) as e:
                shown = it.src.encode("utf-8", "replace").decode("utf-8")
                manifest["skipped"].append(f"nicht gesichert ({getattr(e, 'strerror', None) or e}): {shown}")
                continue
            manifest["files"].append({"arc": it.arc, "src": it.src, "kind": it.kind, "size": os.path.getsize(src),
                                      "sha256": h, "mode": st.st_mode & 0o7777, "mtime": st.st_mtime})
        for fn, text in {**git_files, **info_files}.items():
            z.writestr(f"info/{fn}", text)
        z.writestr("WIEDERHERSTELLEN.txt", RESTORE_TXT.format(
            name=name, when=manifest["created"], host=manifest["host"], user=manifest["user"], ini=ini.path,
            inidir=ini.dir, remote=git.get("remote") or "https://github.com/Slayer1000/lcnc-cyclo.git",
            repo=git.get("repo") or "~/lcnc-cyclo", commit=git.get("commit") or "master"))
        z.writestr("manifest.json", json.dumps(manifest, indent=1, ensure_ascii=False))
    os.replace(tmp, path)
    say(f"Sicherung geschrieben: {path} ({os.path.getsize(path) / 1e6:.1f} MB, {len(manifest['files'])} Dateien)")
    prune_local(out_dir, name, cfg.local_keep)
    return path, manifest


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def prune_local(folder: str, name: str, keep: int) -> list[str]:
    if keep <= 0:
        return []
    rx = name_pattern(name)
    files = sorted(n for n in os.listdir(folder) if rx.fullmatch(n))
    gone = files[:-keep]
    for n in gone:
        os.unlink(os.path.join(folder, n))
    return gone


# ---------------------------------------------------------------------------- Server
def server_share(ini: Ini, cfg: Config, prefs_get=None):
    """Share für den Sicherungsordner (Zugang wie Tauschlaufwerk) oder None."""
    from . import netshare

    if not cfg.server_path:
        return None
    get = prefs_get or (lambda k: None)
    share = netshare.from_settings(get, lambda s, k, d=None: ini.get(s, k, d), ini.dir)
    if not share.host:
        return None
    share.path = cfg.server_path
    share.limit_kb = 0       # Maschine steht, Sicherung soll schnell fertig sein
    return share


def upload(zip_path: str, share, keep: int = 30, runner=None, popen=None, progress=None) -> list[str]:
    """ZIP in den Serverordner legen und dort alte Sicherungen derselben Maschine löschen."""
    from . import netshare

    say = progress or (lambda m: None)
    c = netshare.Client(share, runner=runner, popen=popen)
    q = shlex.quote
    r = c.run(c.ssh_cmd(f"mkdir -p {q(share.path)}"), capture_output=True, text=True, timeout=netshare.TIMEOUT + 4)
    if r.returncode != 0:
        raise netshare.ShareError((r.stderr or "").strip() or f"mkdir {r.returncode}")
    name = os.path.basename(zip_path)
    say(f"Übertragen nach {share.target}:{share.path} …")
    c.put(zip_path, name)
    gone = []
    if keep > 0:
        rx = name_pattern(name)
        names = sorted(e.name for e in c.listdir(absolute=share.path) if not e.is_dir and rx.fullmatch(e.name))
        gone = names[:-keep]
        if gone:
            cmd = "rm -f " + " ".join(q(netshare.remote_join(share.path, n)) for n in gone)
            c.run(c.ssh_cmd(cmd), capture_output=True, text=True, timeout=netshare.TIMEOUT + 4)
    return gone


def list_server(share, runner=None) -> list:
    from . import netshare

    c = netshare.Client(share, runner=runner)
    return [e for e in c.listdir(absolute=share.path) if not e.is_dir and e.name.endswith(".zip")]


def fetch(share, name: str, dst_dir: str, runner=None, popen=None) -> str:
    from . import netshare

    c = netshare.Client(share, runner=runner, popen=popen)
    return c.get_file(netshare.remote_join(share.path, name), os.path.join(dst_dir, name))


def run_backup(ini_path: str, prefs_get=None, progress=None, upload_to_server=True) -> dict:
    """Komplette Sicherung: ZIP erstellen, auf den Server legen, Zustand merken. Gibt den Zustand zurück."""
    say = progress or (lambda m: None)
    ini = Ini(ini_path)
    cfg = config(ini, prefs_get)
    state = {"t": time.time(), "zip": "", "server": "", "fehler": ""}
    path, man = create(ini_path, cfg=cfg, prefs_get=prefs_get, progress=say)
    state.update(zip=path, dateien=len(man["files"]), groesse=os.path.getsize(path),
                 uebersprungen=len(man["skipped"]))
    share = server_share(ini, cfg, prefs_get) if upload_to_server else None
    if upload_to_server and share is None:
        state["fehler"] = "kein Server eingetragen (Einstellungen → Sicherung bzw. Tauschlaufwerk) – nur lokal gesichert"
        state["kein_server"] = True
    elif share is not None:
        try:
            upload(path, share, cfg.keep, progress=say)
            state["server"] = f"{share.target}:{share.path}/{os.path.basename(path)}"
            say("Auf dem Server abgelegt.")
        except Exception as e:  # noqa: BLE001 – jede Störung melden, lokale Kopie bleibt
            state["fehler"] = f"Server: {e}"
    if state["fehler"]:
        say(state["fehler"])
    _save_state(state)
    return state


# ---------------------------------------------------------------------------- Wiederherstellen
@dataclass
class RestorePlan:
    writes: list = field(default_factory=list)     # (arc, Ziel, mode)
    system: list = field(default_factory=list)     # (arc, Ziel, mode)
    bad: list = field(default_factory=list)        # Prüfsumme falsch
    notes: list = field(default_factory=list)


def plan_restore(zip_path: str, home: str | None = None, ini_dir: str | None = None,
                 kinds: set | None = None) -> tuple[dict, RestorePlan]:
    """Was wohin geschrieben würde. Pfade unter dem alten Home werden auf das neue umgebogen,
    der Maschinenordner auf ``ini_dir`` (falls angegeben)."""
    home = os.path.abspath(home or os.path.expanduser("~"))
    plan = RestorePlan()
    with zipfile.ZipFile(zip_path) as z:
        man = json.loads(z.read("manifest.json"))
        old_home = man.get("home") or home
        old_ini_dir = man.get("ini_dir") or ""
        names = set(z.namelist())
        for f in man["files"]:
            if kinds and f["kind"] not in kinds and f["kind"] != "system":
                continue
            if f["arc"] not in names:
                plan.bad.append(f"fehlt im ZIP: {f['arc']}")
                continue
            dst = f["src"]
            if f["kind"] != "system":
                if ini_dir and old_ini_dir and _inside(dst, old_ini_dir):
                    dst = os.path.join(ini_dir, os.path.relpath(dst, old_ini_dir))
                elif _inside(dst, old_home):
                    dst = os.path.join(home, os.path.relpath(dst, old_home))
            entry = (f["arc"], os.path.normpath(dst), f.get("mode", 0o644), f.get("sha256", ""))
            (plan.system if f["kind"] == "system" else plan.writes).append(entry)
        if old_home != home:
            plan.notes.append(f"Home {old_home} → {home}")
        if ini_dir and old_ini_dir and os.path.abspath(ini_dir) != old_ini_dir:
            plan.notes.append(f"Maschinenordner {old_ini_dir} → {ini_dir}")
    return man, plan


def verify(zip_path: str) -> list[str]:
    """Prüfsummen aller Dateien kontrollieren; Liste der Fehler."""
    bad = []
    with zipfile.ZipFile(zip_path) as z:
        man = json.loads(z.read("manifest.json"))
        for f in man["files"]:
            try:
                h = hashlib.sha256(z.read(f["arc"])).hexdigest()
            except KeyError:
                bad.append(f"fehlt: {f['arc']}")
                continue
            if f.get("sha256") and h != f["sha256"]:
                bad.append(f"Prüfsumme falsch: {f['arc']}")
    return bad


def restore(zip_path: str, plan: RestorePlan, system=False, sudo=True, say=print) -> int:
    """Dateien zurückschreiben. Systemdateien nur mit ``system`` (über sudo, wenn nicht root)."""
    n = 0
    with zipfile.ZipFile(zip_path) as z:
        for arc, dst, mode, _h in plan.writes:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            tmp = dst + ".cyclo-tmp"
            with z.open(arc) as src, open(tmp, "wb") as out:
                shutil.copyfileobj(src, out)
            os.chmod(tmp, mode & 0o7777 or 0o644)
            os.replace(tmp, dst)
            n += 1
        if system and plan.system:
            root = os.geteuid() == 0
            with tempfile.TemporaryDirectory() as td:
                for arc, dst, mode, _h in plan.system:
                    tmp = os.path.join(td, "f")
                    with z.open(arc) as src, open(tmp, "wb") as out:
                        shutil.copyfileobj(src, out)
                    cmd = ["install", "-D", "-m", f"{(mode & 0o7777) or 0o644:o}", tmp, dst]
                    if not root and sudo:
                        cmd = ["sudo", *cmd]
                    r = subprocess.run(cmd)
                    if r.returncode != 0:
                        say(f"  nicht geschrieben: {dst}")
                        continue
                    n += 1
    return n


# ---------------------------------------------------------------------------- Kommandozeile
def _find_ini(arg: str | None) -> str:
    if arg:
        return os.path.abspath(os.path.expanduser(arg))
    if os.environ.get("INI_FILE_NAME"):
        return os.environ["INI_FILE_NAME"]
    try:
        for line in open("/etc/default/lcnc-cyclo", encoding="utf-8"):
            m = re.match(r'\s*CYCLO_INI\s*=\s*"?([^"\n]+)"?', line)
            if m:
                return os.path.expanduser(m.group(1).strip())
    except OSError:
        pass
    return ""


def _prefs_get():
    try:
        from . import prefs

        return prefs.get
    except Exception:  # noqa: BLE001
        return lambda k: None


class ProgressWindow:
    """Kleines Fenster: läuft … / fertig / mit Fehler (nach dem Beenden von LinuxCNC)."""

    def __init__(self):
        from PyQt5.QtCore import Qt
        from PyQt5.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

        self.w = w = QWidget()
        w.setWindowTitle(_t("Sicherung"))
        w.setWindowFlags(w.windowFlags() | Qt.WindowStaysOnTopHint)
        lay = QVBoxLayout(w)
        self.head = QLabel(_t("Sicherung der Maschinendaten läuft …"))
        f = self.head.font()
        f.setPointSize(f.pointSize() + 4)
        f.setBold(True)
        self.head.setFont(f)
        self.msg = QLabel("")
        self.msg.setWordWrap(True)
        self.msg.setMinimumWidth(560)
        self.ok = QPushButton(_t("Weiter"))
        self.ok.setMinimumHeight(44)
        self.ok.hide()
        for x in (self.head, self.msg, self.ok):
            lay.addWidget(x)
        w.resize(640, 220)

    def finish(self, st: dict) -> int:
        """Ergebnis anzeigen; gibt die Wartezeit in Sekunden zurück."""
        if st.get("fehler"):
            self.head.setText(_t("Sicherung mit Fehler"))
            self.head.setStyleSheet("color: #d23b2f")
            self.msg.setText(st["fehler"] + "\n\n" + _t("Lokal: {0}").format(st.get("zip") or "–"))
            wait = 15 if st.get("kein_server") else 120   # Störung: stehen lassen, dann trotzdem weiter
        else:
            self.head.setText(_t("Sicherung fertig"))
            self.head.setStyleSheet("color: #2e8b3d")
            self.msg.setText(f"{st.get('server') or st.get('zip')}\n" + _t("{0} Dateien, {1} MB").format(
                st.get("dateien", 0), f"{st.get('groesse', 0) / 1e6:.1f}"))
            wait = 3
        self.ok.show()
        return wait


def gui_run(ini_path: str, prefs_get) -> int:
    """Sicherung mit Fortschrittsfenster (vor dem Herunterfahren); blockiert das Ausschalten höchstens kurz."""
    import threading

    from PyQt5.QtCore import QTimer
    from PyQt5.QtWidgets import QApplication

    try:
        from . import i18n

        i18n.init(ini_path)
    except Exception:  # noqa: BLE001 – Sprache ist Nebensache
        pass
    app = QApplication.instance() or QApplication(sys.argv[:1])
    win = ProgressWindow()
    win.ok.clicked.connect(app.quit)
    win.w.show()
    box = {"text": "", "state": None}

    def work():
        try:
            box["state"] = run_backup(ini_path, prefs_get, progress=lambda m: box.__setitem__("text", m))
        except Exception as e:  # noqa: BLE001
            box["state"] = {"fehler": f"Sicherung fehlgeschlagen: {e}", "zip": ""}

    threading.Thread(target=work, daemon=True).start()
    left = {"n": None}

    def tick():
        st = box["state"]
        if st is None:
            win.msg.setText(box["text"])
            return
        if left["n"] is None:
            left["n"] = win.finish(st) * 5
        left["n"] -= 1
        win.ok.setText(_t("Weiter ({0} s)").format(left["n"] // 5 + 1))
        if left["n"] <= 0:
            app.quit()

    t = QTimer()
    t.timeout.connect(tick)
    t.start(200)
    app.exec_()
    st = box["state"] or {}
    return 1 if st.get("fehler") else 0


def main(argv=None) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="cyclo-backup", description="Datensicherung der Maschine (LCNC-Cyclo)")
    ap.add_argument("--ini", help="Maschinen-INI (Vorgabe: INI_FILE_NAME bzw. CYCLO_INI aus /etc/default/lcnc-cyclo)")
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("create", help="Sicherung erstellen und auf den Server legen (Vorgabe)")
    c.add_argument("--nur-lokal", action="store_true", help="nicht auf den Server übertragen")
    c.add_argument("--gui", action="store_true", help="Fortschrittsfenster (nach dem Beenden von LinuxCNC)")
    c.add_argument("--ziel", help="Ordner für die ZIP-Datei (statt LOCAL_DIR), nur lokal")
    sub.add_parser("list", help="Sicherungen auf dem Server und lokal anzeigen")
    sub.add_parser("files", help="nur anzeigen, was gesichert würde")
    fe = sub.add_parser("fetch", help="Sicherung vom Server holen")
    fe.add_argument("name")
    v = sub.add_parser("verify", help="Prüfsummen einer Sicherung kontrollieren")
    v.add_argument("zip")
    r = sub.add_parser("restore", help="Sicherung zurückspielen (ZIP-Datei oder Name auf dem Server)")
    r.add_argument("zip")
    r.add_argument("--system", action="store_true", help="auch Systemdateien unter /etc (sudo)")
    r.add_argument("--nur", help="nur diese Teile, z. B. maschine,programme (Teile: maschine extern programme "
                                 "arbeitsordner einstellungen home repo)")
    r.add_argument("--maschinenordner", help="INI-Ordner liegt jetzt woanders")
    r.add_argument("--probe", action="store_true", help="nur anzeigen, nichts schreiben")
    r.add_argument("--yes", action="store_true", help="ohne Rückfrage")
    r.add_argument("--ohne-vorsicherung", action="store_true",
                   help="vorher keine Sicherung des jetzigen Stands anlegen")
    a = ap.parse_args(argv)
    cmd = a.cmd or "create"
    get = _prefs_get()
    ini_path = _find_ini(a.ini)
    need_ini = cmd in ("create", "list", "files", "fetch") or (cmd == "restore" and not os.path.isfile(a.zip))
    if need_ini and not (ini_path and os.path.isfile(ini_path)):
        print("cyclo-backup: Maschinen-INI nicht gefunden (--ini angeben)", file=sys.stderr)
        return 2

    if cmd == "create":
        if a.gui:
            return gui_run(ini_path, get)
        if a.ziel:
            p, man = create(ini_path, out_dir=a.ziel, prefs_get=get, progress=print)
            return 0
        st = run_backup(ini_path, get, progress=print, upload_to_server=not a.nur_lokal)
        return 1 if st.get("fehler") and not a.nur_lokal else 0

    if cmd == "files":
        ini = Ini(ini_path)
        col = Collector(ini, config(ini, get), prefs_get=get)
        items = col.collect()
        by = {}
        for it in items:
            by.setdefault(it.kind, []).append(it)
        for k, lst in by.items():
            size = sum(os.path.getsize(i.src) for i in lst)
            print(f"== {k}: {len(lst)} Dateien, {size / 1e6:.1f} MB")
            for i in lst[:400]:
                print(f"   {i.src}")
        for s in col.skipped:
            print(f"!! {s}")
        return 0

    if cmd in ("list", "fetch") or (cmd == "restore" and not os.path.isfile(a.zip)):
        ini = Ini(ini_path)
        cfg = config(ini, get)
        share = server_share(ini, cfg, get)
        if cmd == "list":
            ld = os.path.expanduser(cfg.local_dir)
            print(f"Lokal ({ld}):")
            for n in sorted(os.listdir(ld)) if os.path.isdir(ld) else []:
                if n.endswith(".zip"):
                    print(f"   {n}  {os.path.getsize(os.path.join(ld, n)) / 1e6:8.1f} MB")
            if share is None:
                print("Server: nicht eingetragen")
                return 0
            print(f"Server ({share.target}:{share.path}):")
            for e in sorted(list_server(share), key=lambda e: e.name):
                print(f"   {e.name}  {e.size / 1e6:8.1f} MB")
            st = last_backup()
            if st:
                print(f"Letzte Sicherung: {time.strftime('%d.%m.%Y %H:%M', time.localtime(st['t']))}"
                      + (f" – {st['fehler']}" if st.get("fehler") else ""))
            return 0
        if share is None:
            print("cyclo-backup: kein Server eingetragen", file=sys.stderr)
            return 2
        name = a.name if cmd == "fetch" else os.path.basename(a.zip)
        dst = os.path.expanduser(cfg.local_dir)
        print(f"Hole {name} von {share.target}:{share.path} …")
        path = fetch(share, name, dst)
        print(path)
        if cmd == "fetch":
            return 0
        a.zip = path

    if cmd == "verify":
        bad = verify(a.zip)
        for b in bad:
            print(b)
        print("in Ordnung" if not bad else f"{len(bad)} Fehler")
        return 1 if bad else 0

    if cmd == "restore":
        if lcnc_running() and not a.probe:
            print("cyclo-backup: LinuxCNC läuft – erst beenden (es würde Nullpunkte beim Beenden überschreiben).",
                  file=sys.stderr)
            return 2
        kinds = set(a.nur.split(",")) if a.nur else None
        man, plan = plan_restore(a.zip, ini_dir=a.maschinenordner, kinds=kinds)
        bad = verify(a.zip)
        print(f"Sicherung {man['name']} vom {man['created']} ({man['host']}, {len(man['files'])} Dateien)")
        if man.get("git", {}).get("commit"):
            g = man["git"]
            print(f"Repo damals: {g.get('repo')} {g.get('branch')} {g.get('commit', '')[:10]} ({g.get('describe')})")
            now = repo_root(man.get("ini_dir") or "")
            if now:
                cur = _cmd(["git", "-C", now, "rev-parse", "HEAD"]).strip()
                if cur and cur != g["commit"]:
                    print(f"   jetzt {cur[:10]} – für denselben Stand: git -C {now} checkout {g['commit'][:10]}")
        for n in plan.notes:
            print(f"   {n}")
        if bad:
            print("Sicherung beschädigt:")
            for b in bad[:20]:
                print(f"   {b}")
            return 1
        exists = sum(1 for _, d, _, _ in plan.writes if os.path.exists(d))
        print(f"{len(plan.writes)} Dateien zurückschreiben ({exists} vorhandene werden überschrieben)"
              + (f", {len(plan.system)} Systemdateien" + ("" if a.system else " (nur mit --system)")
                 if plan.system else ""))
        if a.probe:
            for arc, d, _, _ in plan.writes + (plan.system if a.system else []):
                print(f"   {arc}  ->  {d}")
            return 0
        if not a.yes and input("Fortfahren? [j/N] ").strip().lower() not in ("j", "ja", "y", "yes"):
            print("abgebrochen")
            return 1
        if exists and not a.ohne_vorsicherung and ini_path and os.path.isfile(ini_path):
            try:
                p, _ = create(ini_path, out_dir=os.path.expanduser("~/cyclo-sicherung/vor_wiederherstellung"),
                              prefs_get=get, with_info=False)
                print(f"Jetziger Stand gesichert: {p}")
            except Exception as e:  # noqa: BLE001
                print(f"Vorsicherung fehlgeschlagen ({e}) – abbrechen mit Strg+C, sonst weiter in 5 s")
                time.sleep(5)
        n = restore(a.zip, plan, system=a.system)
        print(f"{n} Dateien zurückgeschrieben.")
        if os.path.isdir(os.path.expanduser("~/.ssh")):
            os.chmod(os.path.expanduser("~/.ssh"), 0o700)
        patch = ""
        with zipfile.ZipFile(a.zip) as z:
            if "info/git_lokale_aenderungen.patch" in z.namelist():
                data = z.read("info/git_lokale_aenderungen.patch")
                if data.strip():
                    patch = os.path.expanduser("~/cyclo-sicherung/git_lokale_aenderungen.patch")
                    os.makedirs(os.path.dirname(patch), exist_ok=True)
                    open(patch, "wb").write(data)
        if patch:
            print(f"Lokale Repo-Änderungen von damals: {patch} (bei Bedarf: git apply)")
        if plan.system and not a.system:
            print("Systemdateien nicht angefasst – zum Vergleich in der ZIP unter system/, "
                  "zurückschreiben mit --system")
        return 0
    return 0
