"""SolidCraft als optionaler CAD-Kern: Programm finden, STEP einlesen, Ergebnis zwischenspeichern.

Cyclo ruft nur das Kommandozeilenprogramm ``solidcraft-cli`` auf (eigener Prozess, keine
Bibliothek): SolidCraft wird separat installiert (eigener Fork, eigenes Repo) und der Pfad in
den Einstellungen (Reiter *CAD*) eingetragen. Ohne Eintrag blendet Cyclo die CAD-Funktionen aus.

Zwei Aufrufe je Datei:
  1. ``run export.json --in teil.step`` – Netz mit Flächennummern als 3MF (``3mf-tagged``)
  2. ``run faces.json --in teil.step --results`` – ``model.faces`` je Körper: Ebenen-Normale,
     Zylinder (Achse, Radius), Fläche

Das Ergebnis liegt danach unter ``~/.cache/lcnc-cyclo/cad/<Prüfsumme>/``; dieselbe Datei öffnet
beim nächsten Mal sofort, ohne SolidCraft erneut zu starten.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile

from ..i18n import _t

CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "lcnc-cyclo", "cad")
CACHE_VERSION = "1"
SUFFIXES = (".step", ".stp", ".igs", ".iges")
TIMEOUT_S = 600


class CadError(Exception):
    pass


def configured_path() -> str:
    from .. import prefs

    try:
        return str(prefs.get("solidcraft_cli") or "").strip()
    except KeyError:
        return ""


FLATPAK_ID = "io.tangencylabs.solidcraft"


def flatpak_app(cli: str) -> str | None:
    """Einstellung ``flatpak`` bzw. ``flatpak:<App-ID>`` → App-ID, sonst None."""
    c = (cli or "").strip()
    if c.lower() == "flatpak":
        return FLATPAK_ID
    if c.lower().startswith("flatpak:"):
        return c.split(":", 1)[1].strip() or FLATPAK_ID
    return None


def cli_path(path: str | None = None) -> str | None:
    """Ausführbares ``solidcraft-cli`` aus den Einstellungen (Datei oder Ordner), sonst None.
    ``flatpak`` (oder ``flatpak:<App-ID>``) nimmt das CLI aus dem installierten Flatpak."""
    raw = path if path is not None else configured_path()
    if flatpak_app(raw):
        return raw.strip() if shutil.which("flatpak") else None
    p = os.path.expanduser(raw)
    if not p:
        return None
    if os.path.isdir(p):
        for name in ("solidcraft-cli", "bin/solidcraft-cli", "target/release/solidcraft-cli"):
            q = os.path.join(p, name)
            if os.path.isfile(q) and os.access(q, os.X_OK):
                return q
        return None
    if os.path.isfile(p) and os.access(p, os.X_OK):
        return p
    found = shutil.which(p)
    return found


def available() -> bool:
    return cli_path() is not None


def file_hash(path: str) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cache_dir(digest: str) -> str:
    return os.path.join(CACHE, f"{digest}-{CACHE_VERSION}")


def _command(cli: str, dirs: list[str]) -> list[str]:
    """Aufruf: direkt oder über ``flatpak run``. Das Flatpak sieht sonst nur ~/Dokumente und hat
    ein eigenes /tmp – die STEP-Datei und der Arbeitsordner werden deshalb freigegeben."""
    app = flatpak_app(cli)
    if not app:
        return [cli]
    return ["flatpak", "run", "--command=solidcraft-cli", *[f"--filesystem={d}" for d in dirs], app]


def _run(cli: str, args: list[str], cwd: str, dirs: list[str] = ()):
    try:
        r = subprocess.run([*_command(cli, list(dirs)), *args], cwd=cwd, capture_output=True, text=True,
                           timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired as e:
        raise CadError(_t("SolidCraft antwortet nicht (Zeitlimit {0} s)").format(TIMEOUT_S)) from e
    except OSError as e:
        raise CadError(_t("SolidCraft nicht startbar: {0}").format(e)) from e
    if r.returncode != 0:
        msg = (r.stderr or r.stdout or "").strip().splitlines()
        raise CadError(_t("SolidCraft meldet einen Fehler: {0}").format(" / ".join(msg[-3:]) or r.returncode))
    return r


def convert(path: str, out_dir: str, cli: str | None = None) -> tuple[str, str]:
    """STEP/IGES → ``model.3mf`` (Flächennummern) + ``faces.json`` in ``out_dir``."""
    from . import threemf

    cli = cli or cli_path()
    if not cli:
        raise CadError(_t("SolidCraft ist nicht eingerichtet (Einstellungen → CAD)"))
    os.makedirs(out_dir, exist_ok=True)
    src = os.path.abspath(path)
    work = os.path.join(CACHE, "tmp")       # nicht /tmp: das Flatpak hat ein eigenes
    os.makedirs(work, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cyclo-cad-", dir=work) as tmp:
        dirs = [tmp, os.path.dirname(src) + ":ro"]
        mesh = os.path.join(tmp, "model.3mf")
        script = os.path.join(tmp, "export.json")
        with open(script, "w", encoding="utf-8") as f:
            json.dump([{"command": "file.export", "params": {"path": mesh, "format": "3mf-tagged"}}], f)
        _run(cli, ["run", script, "--in", src, "--quiet", "--allow-errors"], tmp, dirs)
        if not os.path.isfile(mesh):
            raise CadError(_t("SolidCraft hat kein Netz geschrieben"))
        names = [b.name for b in threemf.read(mesh)]
        script2 = os.path.join(tmp, "faces.json")
        with open(script2, "w", encoding="utf-8") as f:
            json.dump([{"command": "model.faces", "params": {"body": n}} for n in names], f)
        res = os.path.join(tmp, "faces.json.out")
        _run(cli, ["run", script2, "--in", src, "--results", "--json-out", res, "--allow-errors"], tmp, dirs)
        with open(res, encoding="utf-8") as f:
            results = json.load(f)
        faces = {}
        for name, r in zip(names, results if isinstance(results, list) else results.get("results", [])):
            r = r.get("result", r) if isinstance(r, dict) else r
            if isinstance(r, dict) and isinstance(r.get("faces"), list):
                faces[name] = r["faces"]
        shutil.copy(mesh, os.path.join(out_dir, "model.3mf"))
        with open(os.path.join(out_dir, "faces.json"), "w", encoding="utf-8") as f:
            json.dump({"source": os.path.basename(path), "faces": faces}, f)
    return os.path.join(out_dir, "model.3mf"), os.path.join(out_dir, "faces.json")


def load(path: str, cli: str | None = None, use_cache: bool = True):
    """STEP/IGES (über SolidCraft) oder fertiges 3MF laden → ``model.CadModel``."""
    from .model import CadModel

    if path.lower().endswith(".3mf"):
        side = os.path.splitext(path)[0] + ".faces.json"
        return CadModel.from_files(path, side if os.path.isfile(side) else None, source=path)
    if not path.lower().endswith(SUFFIXES):
        raise CadError(_t("Unbekanntes Dateiformat: {0}").format(os.path.basename(path)))
    digest = file_hash(path)
    d = cache_dir(digest)
    mesh, faces = os.path.join(d, "model.3mf"), os.path.join(d, "faces.json")
    if not (use_cache and os.path.isfile(mesh) and os.path.isfile(faces)):
        convert(path, d, cli)
    m = CadModel.from_files(mesh, faces, source=path)
    m.digest = digest
    return m
