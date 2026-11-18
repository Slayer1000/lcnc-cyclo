"""Berechnete Programme auf der Platte zwischenspeichern (~/.cache/lcnc-cyclo/berechnet).

Ein Eintrag gehört zu einem Programmtext (Dateiname = SHA-256 von Pfad, Art und Text) und enthält
die Prüfsumme aller übrigen Einflüsse (benutzte Werkzeugdaten, Einstellungen, Nullpunkt, Maschine,
Stand von Cyclo und Zyklen). Nur wenn diese Prüfsumme passt, wird das Ergebnis übernommen –
sonst wird neu gerechnet und der Eintrag ersetzt.
"""

from __future__ import annotations

import hashlib
import os
import pickle
import zlib

FORMAT = 1
DIR = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "lcnc-cyclo", "berechnet")
MAX_BYTES = 300 * 1024 * 1024
_code_version: str | None = None


def digest(obj) -> str:
    return hashlib.sha256(repr(obj).encode("utf-8", "replace")).hexdigest()


def source_id(path: str, kind: str, text: str) -> str:
    return digest((FORMAT, os.path.abspath(path or ""), kind, text))


def code_version(extra_dirs=()) -> str:
    """Stand des Codes, der das Ergebnis bestimmt (Übersetzer, Simulation, Maschinen, Zyklen)."""
    global _code_version
    if _code_version is None:
        here = os.path.dirname(os.path.abspath(__file__))
        dirs = [os.path.join(here, d) for d in ("dialog", "sim", "machines")] + list(extra_dirs)
        h = hashlib.sha256()
        for d in dirs:
            for root, _, files in os.walk(d):
                for f in sorted(files):
                    if f.endswith((".py", ".ngc")):
                        try:
                            st = os.stat(os.path.join(root, f))
                        except OSError:
                            continue
                        h.update(f"{os.path.relpath(os.path.join(root, f), here)}:{st.st_size}:{st.st_mtime_ns};".encode())
        h.update(open(os.path.join(here, "i18n.py"), "rb").read() if os.path.exists(os.path.join(here, "i18n.py")) else b"")
        _code_version = h.hexdigest()
    return _code_version


def _file(sid: str, directory: str) -> str:
    return os.path.join(directory, sid[:2], sid + ".bin")


def load(sid: str, directory: str = None) -> dict | None:
    try:
        with open(_file(sid, directory or DIR), "rb") as f:
            entry = pickle.loads(zlib.decompress(f.read()))
        if entry.get("format") != FORMAT:
            return None
        os.utime(_file(sid, directory or DIR))  # zuletzt benutzt – für das Aufräumen
        return entry
    except Exception:  # fehlt, beschädigt, alte Version: einfach neu rechnen
        return None


def store(sid: str, entry: dict, directory: str = None):
    directory = directory or DIR
    path = _file(sid, directory)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = zlib.compress(pickle.dumps({**entry, "format": FORMAT}, protocol=pickle.HIGHEST_PROTOCOL), 1)
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        prune(directory)
    except Exception:
        pass  # Zwischenspeicher ist nur eine Beschleunigung


def prune(directory: str = None, max_bytes: int = MAX_BYTES):
    """Älteste Einträge löschen, bis der Ordner unter max_bytes liegt."""
    directory = directory or DIR
    files = []
    for root, _, names in os.walk(directory):
        for n in names:
            p = os.path.join(root, n)
            try:
                st = os.stat(p)
            except OSError:
                continue
            files.append((st.st_mtime, st.st_size, p))
    total = sum(f[1] for f in files)
    for _, size, p in sorted(files):
        if total <= max_bytes:
            break
        try:
            os.remove(p)
            total -= size
        except OSError:
            pass


def clear(directory: str = None) -> int:
    n = 0
    for root, _, names in os.walk(directory or DIR):
        for name in names:
            try:
                os.remove(os.path.join(root, name))
                n += 1
            except OSError:
                pass
    return n
