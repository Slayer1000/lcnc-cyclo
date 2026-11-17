"""Fehlerberichte: Bedienprotokoll, Bericht als ZIP, Versand, Absturzerkennung.

- ``EventLog``: Ringpuffer der letzten Bedienschritte, laufend in eine Sitzungsdatei geschrieben,
  damit er auch einen harten Absturz übersteht.
- ``Session``: Markerdatei während des Laufs; liegt sie beim nächsten Start noch da, ist die
  letzte Sitzung nicht sauber beendet worden. ``faulthandler`` schreibt bei Speicherfehlern
  den C-/Python-Stack in dieselbe Ablage.
- ``build_report``: ZIP mit Beschreibung, Screenshot, Protokoll, Zustand, Version, INI, Logs.
- ``send_report``: Discord-Webhook oder Nextcloud-Dateiablage; nicht gesendete Berichte bleiben
  in ``~/lcnc-cyclo-berichte`` liegen und gehen beim nächsten erfolgreichen Senden mit.

Ziel (eine Zeile, erste gefundene gilt): Umgebung CYCLO_BUGREPORT_URL,
~/.config/lcnc-cyclo/bugreport.conf, <repo>/cyclo/bugreport.conf.
"""

from __future__ import annotations

import collections
import datetime as _dt
import faulthandler
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile

from . import CYCLO_ROOT

REPORT_DIR = os.path.expanduser("~/lcnc-cyclo-berichte")
STATE_DIR = os.path.join(os.environ.get("XDG_STATE_HOME", os.path.expanduser("~/.local/state")), "lcnc-cyclo")
MAX_LOG = 300
MAX_TEXT_FILE = 200_000  # Bytes je Logdatei im Bericht (Ende der Datei)
DISCORD_LIMIT = 9_500_000  # Webhook-Anhänge: 10 MB


def _now():
    return _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ------------------------------------------------------------------ Protokoll
class EventLog:
    def __init__(self, path: str | None = None, maxlen: int = MAX_LOG):
        self.entries: collections.deque[str] = collections.deque(maxlen=maxlen)
        self.path = path
        self._fh = None
        self._lines = 0
        if path:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            self._fh = open(path, "w", encoding="utf-8", buffering=1)

    def add(self, kind: str, text: str):
        line = f"{_dt.datetime.now().strftime('%H:%M:%S.%f')[:-3]} {kind:<8} {text}"
        self.entries.append(line)
        if self._fh:
            try:
                self._fh.write(line + "\n")
                self._lines += 1
                if self._lines > 5 * (self.entries.maxlen or MAX_LOG):  # Datei klein halten: auf Ringpuffer kürzen
                    self._fh.seek(0)
                    self._fh.truncate()
                    self._fh.write("\n".join(self.entries) + "\n")
                    self._lines = len(self.entries)
            except OSError:
                pass

    def text(self) -> str:
        return "\n".join(self.entries)

    def close(self):
        if self._fh:
            self._fh.close()
            self._fh = None


LOG = EventLog()  # bis Session.start() nur im Speicher


def log(kind: str, text: str):
    LOG.add(kind, text)


# ------------------------------------------------------------------ Sitzung / Absturz
class Session:
    """Erkennt nicht sauber beendete Sitzungen."""

    def __init__(self, state_dir: str = STATE_DIR):
        self.dir = state_dir
        self.marker = os.path.join(state_dir, "laeuft")
        self.log_path = os.path.join(state_dir, "sitzung.log")
        self.fault_path = os.path.join(state_dir, "absturz.txt")
        self._fault_fh = None

    def start(self) -> dict | None:
        """Sitzung beginnen. Gibt Daten der abgestürzten Vorsitzung zurück (oder None)."""
        global LOG
        os.makedirs(self.dir, exist_ok=True)
        crashed = None
        if os.path.exists(self.marker):
            crashed = {"zeit": _read(self.marker).strip(), "protokoll": _read(self.log_path),
                       "absturz": _read(self.fault_path)}
        for p in (self.log_path, self.fault_path):
            if os.path.exists(p):
                shutil.copyfile(p, p + ".vorher")
        old = LOG
        LOG = EventLog(self.log_path)
        for e in old.entries:
            LOG.entries.append(e)
        with open(self.marker, "w") as f:
            f.write(_now())
        try:
            self._fault_fh = open(self.fault_path, "w")
            faulthandler.enable(self._fault_fh, all_threads=True)
        except (OSError, RuntimeError, ValueError):
            pass
        log("start", f"LCNC-Cyclo {version()}")
        return crashed

    def end(self):
        log("ende", "sauber beendet")
        try:
            os.remove(self.marker)
        except OSError:
            pass
        LOG.close()


def _read(path, limit=MAX_TEXT_FILE) -> str:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - limit))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


# ------------------------------------------------------------------ Infos
def version() -> str:
    root = os.path.dirname(CYCLO_ROOT)
    try:
        out = subprocess.run(["git", "-C", root, "log", "-1", "--format=%h %ci"], capture_output=True,
                             text=True, timeout=3)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return "unbekannt"


def system_info() -> dict:
    info = {"python": sys.version.split()[0], "plattform": platform.platform()}
    try:
        info.update({k: v.strip('"') for k, v in
                     (ln.split("=", 1) for ln in open("/etc/os-release").read().splitlines() if "=" in ln)
                     if k in ("PRETTY_NAME",)})
    except OSError:
        pass
    try:
        info["wsl"] = "microsoft" in open("/proc/version").read().lower()
    except OSError:
        pass
    return info


def state_dict(st) -> dict:
    if st is None:
        return {}
    try:
        from dataclasses import asdict

        return asdict(st)
    except TypeError:
        return {k: getattr(st, k) for k in dir(st) if not k.startswith("_")}


# ------------------------------------------------------------------ Bericht
def build_report(*, text: str = "", kind: str = "bericht", screenshot: bytes | None = None,
                 state=None, ini_path: str | None = None, program_path: str | None = None,
                 extra: dict | None = None, log_text: str | None = None, out_dir: str = REPORT_DIR,
                 reporter: str = "") -> str:
    """Bericht als ZIP schreiben, Pfad zurückgeben."""
    os.makedirs(out_dir, exist_ok=True)
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(out_dir, f"cyclo-{kind}-{stamp}-{uuid.uuid4().hex[:4]}.zip")
    meta = {"art": kind, "zeit": _now(), "version": version(), "system": system_info(),
            "melder": reporter, "beschreibung": text, "ini": ini_path or "", "programm": program_path or ""}
    if extra:
        meta.update(extra)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("bericht.json", json.dumps(meta, indent=2, ensure_ascii=False, default=str))
        z.writestr("beschreibung.txt", text or "(keine Beschreibung)")
        z.writestr("bedienprotokoll.txt", log_text if log_text is not None else LOG.text())
        z.writestr("zustand.json", json.dumps(state_dict(state), indent=2, ensure_ascii=False, default=str))
        if screenshot:
            z.writestr("bildschirm.png", screenshot)
        if ini_path and os.path.isfile(ini_path):
            z.writestr("maschine.ini", _read(ini_path))
        if program_path and os.path.isfile(program_path):
            z.writestr("programm/" + os.path.basename(program_path), _read(program_path))
        for name in ("linuxcnc_print.txt", "linuxcnc_debug.txt"):
            p = os.path.join(os.path.expanduser("~"), name)
            if os.path.isfile(p):
                z.writestr("logs/" + name, _read(p))
    return path


def pending(out_dir: str = REPORT_DIR) -> list[str]:
    try:
        return sorted(os.path.join(out_dir, f) for f in os.listdir(out_dir) if f.endswith(".zip"))
    except OSError:
        return []


# ------------------------------------------------------------------ Versand
def target_url() -> str:
    url = os.environ.get("CYCLO_BUGREPORT_URL", "").strip()
    if url:
        return url
    for p in (os.path.expanduser("~/.config/lcnc-cyclo/bugreport.conf"),
              os.path.join(CYCLO_ROOT, "bugreport.conf")):
        try:
            for ln in open(p, encoding="utf-8"):
                ln = ln.strip()
                if ln and not ln.startswith("#"):
                    return ln
        except OSError:
            continue
    return ""


def target_kind(url: str) -> str:
    if not url:
        return ""
    if "/api/webhooks/" in url and ("discord.com" in url or "discordapp.com" in url):
        return "discord"
    if "/s/" in urllib.parse.urlparse(url).path:
        return "nextcloud"
    return ""


def _multipart(fields: dict, files: list[tuple[str, str, bytes, str]]):
    boundary = "cyclo" + uuid.uuid4().hex
    buf = io.BytesIO()
    for k, v in fields.items():
        buf.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n"
                  f"Content-Type: application/json\r\n\r\n".encode())
        buf.write(v.encode() + b"\r\n")
    for field, name, data, ctype in files:
        buf.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{name}\"\r\n"
                  f"Content-Type: {ctype}\r\n\r\n".encode())
        buf.write(data + b"\r\n")
    buf.write(f"--{boundary}--\r\n".encode())
    return buf.getvalue(), f"multipart/form-data; boundary={boundary}"


def _summary(path: str) -> tuple[str, bytes | None]:
    with zipfile.ZipFile(path) as z:
        meta = json.loads(z.read("bericht.json"))
        shot = z.read("bildschirm.png") if "bildschirm.png" in z.namelist() else None
    head = {"bericht": "Fehlerbericht", "absturz": "Absturz", "fehler": "Fehler in der Oberfläche"}.get(meta["art"], meta["art"])
    sysinfo = meta.get("system", {})
    lines = [f"**{head}** von {meta.get('melder') or 'unbekannt'} – {meta['zeit']}",
             f"Version {meta['version']} | {sysinfo.get('PRETTY_NAME', '')}{' (WSL)' if sysinfo.get('wsl') else ''}"]
    if meta.get("beschreibung"):
        lines.append(">>> " + meta["beschreibung"])
    if meta.get("ausnahme"):
        lines.append("```" + meta["ausnahme"][-900:] + "```")
    return "\n".join(lines)[:1990], shot


def _send_discord(url: str, path: str, timeout: float):
    text, shot = _summary(path)
    with open(path, "rb") as f:
        data = f.read()
    files = [("files[0]", os.path.basename(path), data, "application/zip")]
    if shot:
        files.append(("files[1]", "bildschirm.png", shot, "image/png"))
    if sum(len(f[2]) for f in files) > DISCORD_LIMIT:
        files = files[:1]
    payload = json.dumps({"content": text, "username": "LCNC-Cyclo",
                          "allowed_mentions": {"parse": []}})
    body, ctype = _multipart({"payload_json": payload}, files)
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Content-Type": ctype, "User-Agent": "LCNC-Cyclo"})
    urllib.request.urlopen(req, timeout=timeout).read()


def _send_nextcloud(url: str, path: str, timeout: float):
    u = urllib.parse.urlparse(url)
    token = u.path.rstrip("/").split("/s/")[-1]
    base = u.path.split("/s/")[0]  # Nextcloud evtl. in Unterordner
    dav = f"{u.scheme}://{u.netloc}{base}/public.php/webdav/{urllib.parse.quote(os.path.basename(path))}"
    import base64

    auth = base64.b64encode(f"{token}:".encode()).decode()
    with open(path, "rb") as f:
        req = urllib.request.Request(dav, data=f.read(), method="PUT",
                                     headers={"Authorization": "Basic " + auth, "User-Agent": "LCNC-Cyclo",
                                              "X-Requested-With": "XMLHttpRequest"})
    urllib.request.urlopen(req, timeout=timeout).read()


def send_report(path: str, url: str | None = None, timeout: float = 30) -> tuple[bool, str]:
    """Einen Bericht senden. Bei Erfolg nach ``gesendet/`` verschieben."""
    url = target_url() if url is None else url
    kind = target_kind(url)
    if not kind:
        return False, "Kein Empfänger eingerichtet – Bericht liegt in " + os.path.dirname(path)
    try:
        (_send_discord if kind == "discord" else _send_nextcloud)(url, path, timeout)
    except urllib.error.HTTPError as e:
        return False, f"Senden fehlgeschlagen (HTTP {e.code})"
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        return False, f"Keine Verbindung ({getattr(e, 'reason', e)}) – Bericht bleibt gespeichert"
    done = os.path.join(os.path.dirname(path), "gesendet")
    os.makedirs(done, exist_ok=True)
    shutil.move(path, os.path.join(done, os.path.basename(path)))
    return True, "Gesendet"


def send_pending(url: str | None = None, out_dir: str = REPORT_DIR) -> tuple[int, int, str]:
    """Alle liegenden Berichte senden. -> (gesendet, offen, letzte Meldung)"""
    ok = 0
    msg = ""
    files = pending(out_dir)
    for p in files:
        good, msg = send_report(p, url)
        if not good:
            break
        ok += 1
    return ok, len(files) - ok, msg


def exception_text(etype, value, tb) -> str:
    return "".join(traceback.format_exception(etype, value, tb))
