"""Tauschlaufwerk: NC-Programme per SSH/SFTP vom Server holen und zurückschreiben.

Statt ein Netzlaufwerk (SMB/NFS) dauerhaft einzubinden, verbindet sich Cyclo nur für die Dauer
einer Übertragung. Gründe:

* Ein eingebundenes Laufwerk hängt im Kernel – ist der Server weg, blockieren Dateidialoge und
  LinuxCNC. Hier gibt es nur einen kurzen ``ssh``/``sftp``-Aufruf mit Zeitlimit.
* Gefräst wird immer von der lokalen Kopie; eine Netzstörung trifft das laufende Programm nicht.
* Kein Hintergrundverkehr (Namenssuche, Broadcasts) – der Server wird per IP angesprochen.
* Übertragungen laufen nur im Stillstand, mit niedriger Priorität (nice/ionice) und begrenzter
  Bandbreite; startet ein Programm, bricht die Übertragung ab.

Benötigt nur OpenSSH (``ssh``, ``sftp``) und einen SSH-Schlüssel (``cyclo-tauschlaufwerk``).
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import time
from dataclasses import dataclass, field

from .i18n import _t

TIMEOUT = 8            # Sekunden für Verbindungsaufbau / Auflisten
NC_EXT = (".h", ".ngc", ".nc", ".tap", ".txt", ".tbl")


@dataclass
class Share:
    host: str = ""
    user: str = ""
    path: str = ""
    port: int = 22
    key: str = ""
    limit_kb: int = 2000           # KByte/s, 0 = unbegrenzt
    local: str = ""                # lokaler Ablageordner

    @property
    def ok(self) -> bool:
        return bool(self.host and self.path and self.local)

    @property
    def target(self) -> str:
        return f"{self.user}@{self.host}" if self.user else self.host

    def ssh_opts(self) -> list[str]:
        o = ["-o", "BatchMode=yes", "-o", f"ConnectTimeout={TIMEOUT}", "-o", "ServerAliveInterval=5",
             "-o", "ServerAliveCountMax=2", "-o", "StrictHostKeyChecking=accept-new"]
        if self.key:
            o += ["-i", os.path.expanduser(self.key), "-o", "IdentitiesOnly=yes"]
        return o


@dataclass
class Entry:
    name: str
    is_dir: bool
    size: int = 0
    mtime: float = 0.0
    local: str = field(default="")   # "" | "gleich" | "älter" | "neuer" (lokale Kopie im Vergleich)


class ShareError(Exception):
    pass


def from_settings(get, ini_value, program_dir: str) -> Share:
    """Share aus den Einstellungen (``get(key)``), ersatzweise INI [CYCLO] SHARE_*."""
    def val(key, ini):
        v = get(key)
        if v in ("", None, 0):
            v = ini_value("CYCLO", ini, "") or v
        return v

    try:
        port = int(val("share_port", "SHARE_PORT") or 22)
    except (TypeError, ValueError):
        port = 22
    try:
        limit = int(get("share_limit") or 0)
    except (TypeError, ValueError):
        limit = 0
    local = str(get("share_local") or "").strip() or os.path.join(program_dir, "Tauschlaufwerk")
    return Share(host=str(val("share_host", "SHARE_HOST") or "").strip(),
                 user=str(val("share_user", "SHARE_USER") or "").strip(),
                 path=str(val("share_path", "SHARE_PATH") or "").strip().rstrip("/") or "",
                 port=port, key=str(get("share_key") or "").strip(), limit_kb=limit,
                 local=os.path.expanduser(local))


def _sftp_quote(p: str) -> str:
    return '"' + p.replace("\\", "\\\\").replace('"', '\\"') + '"'


def remote_join(*parts: str) -> str:
    out = ""
    for p in parts:
        if not p:
            continue
        out = p if p.startswith("/") or not out else out.rstrip("/") + "/" + p
    return out


def parse_listing(text: str) -> list[Entry]:
    """Ausgabe von ``find -printf '%y\\t%s\\t%T@\\t%f\\n'`` lesen."""
    out = []
    for line in text.splitlines():
        parts = line.split("\t", 3)
        if len(parts) != 4:
            continue
        kind, size, mtime, name = parts
        if name in (".", "..") or name.startswith("."):
            continue
        try:
            out.append(Entry(name, kind == "d", int(size), float(mtime)))
        except ValueError:
            continue
    out.sort(key=lambda e: (not e.is_dir, e.name.lower()))
    return out


class Client:
    """Führt ssh/sftp aus. ``runner`` und ``popen`` sind für Tests austauschbar."""

    def __init__(self, share: Share, runner=None, popen=None):
        self.share = share
        self.run = runner or subprocess.run
        self.popen = popen or subprocess.Popen

    # ------------------------------------------------------------------ Befehle
    def ssh_cmd(self, remote_cmd: str) -> list[str]:
        s = self.share
        return ["ssh", "-p", str(s.port), *s.ssh_opts(), s.target, remote_cmd]

    def sftp_cmd(self) -> list[str]:
        s = self.share
        cmd = []
        if shutil.which("nice"):
            cmd += ["nice", "-n", "19"]
        if shutil.which("ionice"):
            cmd += ["ionice", "-c", "3"]
        cmd += ["sftp", "-q", "-P", str(s.port), *s.ssh_opts(), "-b", "-"]
        if s.limit_kb > 0:
            cmd[cmd.index("-b"):cmd.index("-b")] = ["-l", str(int(s.limit_kb * 8))]   # sftp: Kbit/s
        return cmd + [s.target]

    # ------------------------------------------------------------------ Auflisten
    def listdir(self, rel: str = "") -> list[Entry]:
        path = remote_join(self.share.path, rel) or "."
        cmd = self.ssh_cmd(f"find {shlex.quote(path)} -mindepth 1 -maxdepth 1 -printf '%y\\t%s\\t%T@\\t%f\\n'")
        try:
            r = self.run(cmd, capture_output=True, text=True, timeout=TIMEOUT + 4)
        except subprocess.TimeoutExpired as e:
            raise ShareError(_t("Zeitüberschreitung: {0}").format(self.share.host)) from e
        except OSError as e:
            raise ShareError(str(e)) from e
        if r.returncode != 0:
            raise ShareError((r.stderr or "").strip().splitlines()[-1] if (r.stderr or "").strip()
                             else f"ssh {r.returncode}")
        entries = parse_listing(r.stdout)
        self.compare(entries, rel)
        return entries

    def compare(self, entries: list[Entry], rel: str = ""):
        """Lokale Kopie vergleichen (Größe/Zeit)."""
        for e in entries:
            if e.is_dir:
                continue
            lp = os.path.join(self.share.local, rel, e.name)
            if not os.path.isfile(lp):
                continue
            st = os.stat(lp)
            if st.st_size == e.size and abs(st.st_mtime - e.mtime) < 2:
                e.local = "gleich"
            else:
                e.local = "neuer" if st.st_mtime > e.mtime + 1 else "älter"

    # ------------------------------------------------------------------ Übertragen
    def _transfer(self, script: str, busy=None):
        """sftp-Stapel ausführen; ``busy()`` → True bricht ab (z. B. Programmstart)."""
        try:
            p = self.popen(self.sftp_cmd(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True)
        except OSError as e:
            raise ShareError(str(e)) from e
        p.stdin.write(script)
        p.stdin.close()
        while p.poll() is None:
            if busy is not None and busy():
                p.kill()
                p.wait()
                raise ShareError(_t("abgebrochen: Programm läuft"))
            time.sleep(0.2)
        err = p.stderr.read() if p.stderr else ""
        if p.returncode != 0:
            raise ShareError(err.strip().splitlines()[-1] if err.strip() else f"sftp {p.returncode}")

    def get(self, rel: str, busy=None) -> str:
        """Datei ``rel`` (relativ zum Serverordner) holen; gibt den lokalen Pfad zurück."""
        s = self.share
        dst = os.path.join(s.local, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + ".cyclo-tmp"
        try:
            self._transfer(f"get -p {_sftp_quote(remote_join(s.path, rel))} {_sftp_quote(tmp)}\n", busy)
            os.replace(tmp, dst)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return dst

    def put(self, local_path: str, rel: str, busy=None):
        """Lokale Datei als ``rel`` auf den Server schreiben (erst temporär, dann umbenennen)."""
        s = self.share
        remote = remote_join(s.path, rel)
        tmp = remote + ".cyclo-tmp"
        self._transfer(f"put -p {_sftp_quote(local_path)} {_sftp_quote(tmp)}\n", busy)
        r = self.run(self.ssh_cmd(f"mv -f {shlex.quote(tmp)} {shlex.quote(remote)}"),
                     capture_output=True, text=True, timeout=TIMEOUT + 4)
        if r.returncode != 0:
            raise ShareError((r.stderr or "").strip() or f"mv {r.returncode}")

    def test(self) -> str:
        """Verbindung prüfen; Text für die Anzeige."""
        n = len(self.listdir(""))
        return f"{self.share.target}:{self.share.path} – {n}"
