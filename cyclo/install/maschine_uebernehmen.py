#!/usr/bin/env python3
"""Eine vorhandene LinuxCNC-Maschine für LCNC-Cyclo übernehmen – als Kopie.

    cyclo-neue-maschine ~/linuxcnc/configs/meine_fraese/meine_fraese.ini [name]

Der Ordner der Maschine wird nach ``~/linuxcnc/configs/cyclo_<name>/`` kopiert und nur die Kopie
angepasst. **Am Original wird nichts geändert** – es läuft danach unverändert mit der alten Oberfläche.

Anpassungen in der Kopie (``cyclo_<name>.ini``):

* ``[DISPLAY] DISPLAY = lcnc-cyclo`` (alter Eintrag bleibt als Kommentar stehen)
* PyVCP/GladeVCP-Panels und POSTGUI-HAL-Dateien, die solche Panels verbinden, werden auskommentiert
  (die gibt es unter LCNC-Cyclo nicht; LinuxCNC würde sonst beim Start abbrechen)
* ``[FILTER]`` für Dialogprogramme (``.h`` → ``dialog2ngc``)
* ``[RS274NGC] SUBROUTINE_PATH`` bekommt den Zyklenordner von LCNC-Cyclo vorangestellt
* ``[CYCLO]`` wird angelegt (Arbeitsordner, Hinweise für TCP und Maschinenmodell)
* Pfade, die aus dem Maschinenordner hinauszeigen, werden absolut; Dateien, die LinuxCNC im Betrieb
  schreibt (Nullpunkte ``PARAMETER_FILE``, Werkzeugtabelle ``TOOL_TABLE``), werden in die Kopie
  geholt – so schreibt die Kopie nie in Dateien des Originals.

Danach gibt es den Startbefehl ``cyclo-<name>``.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys

CYCLO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NGC_DIR = os.path.join(CYCLO_DIR, "cyclo", "ngc")

# Einträge mit Pfaden (Abschnitt, Schlüssel) – relativ zum Ordner der INI
PATH_KEYS = {
    ("DISPLAY", "PROGRAM_PREFIX"), ("DISPLAY", "OPEN_FILE"),
    ("RS274NGC", "PARAMETER_FILE"), ("RS274NGC", "SUBROUTINE_PATH"), ("RS274NGC", "USER_M_PATH"),
    ("EMCIO", "TOOL_TABLE"),
    ("HAL", "HALFILE"), ("HAL", "POSTGUI_HALFILE"), ("HAL", "SHUTDOWN"),
    ("PYTHON", "PATH"), ("PYTHON", "TOPLEVEL"),
}
LIST_KEYS = {("RS274NGC", "SUBROUTINE_PATH"), ("RS274NGC", "USER_M_PATH"), ("PYTHON", "PATH")}
# Dateien, in die LinuxCNC im Betrieb schreibt
WRITE_KEYS = {("RS274NGC", "PARAMETER_FILE"), ("EMCIO", "TOOL_TABLE")}
# Panels der alten Oberflächen
PANEL_KEYS = {"PYVCP", "GLADEVCP", "PYVCP_POSITION", "PYVCP_SIZE"}

KV = re.compile(r"^(\s*)([A-Za-z0-9_]+)(\s*=\s*)(.*?)\s*$")
SEC = re.compile(r"^\s*\[([^\]]+)\]")


class Fehler(Exception):
    pass


def _inside(path: str, root: str) -> bool:
    path, root = os.path.realpath(path), os.path.realpath(root)
    return path == root or path.startswith(root + os.sep)


class Uebernahme:
    def __init__(self, src_ini: str, name: str, ziel_root: str):
        self.src_ini = os.path.abspath(os.path.expanduser(src_ini))
        if not os.path.isfile(self.src_ini):
            raise Fehler(f"INI nicht gefunden: {src_ini}")
        self.src = os.path.dirname(self.src_ini)
        self.name = name
        self.dst = os.path.join(os.path.abspath(os.path.expanduser(ziel_root)), "cyclo_" + name)
        self.dst_ini = os.path.join(self.dst, f"cyclo_{name}.ini")
        self.notes: list[str] = []      # was geändert wurde
        self.warnings: list[str] = []   # was der Benutzer prüfen muss

    # ---------------------------------------------------------------- Pfade
    def _fix_path(self, sec: str, key: str, token: str) -> str:
        """Einen Pfad so umschreiben, dass er von der Kopie aus stimmt und nie ins Original schreibt."""
        if not token or token.startswith("LIB:") or token.startswith("~"):
            return token
        p = token if os.path.isabs(token) else os.path.join(self.src, token)
        p = os.path.normpath(p)
        if _inside(p, self.src):
            rel = os.path.relpath(os.path.realpath(p), os.path.realpath(self.src))
            if os.path.isabs(token):
                self.notes.append(f"[{sec}] {key}: {token} → {rel} (zeigte ins Original)")
            return rel
        if (sec, key) in WRITE_KEYS:
            base = os.path.basename(p)
            if os.path.exists(p):
                shutil.copy2(p, os.path.join(self.dst, base))
                self.notes.append(f"[{sec}] {key}: {base} aus {os.path.dirname(p)} in die Kopie geholt")
            else:
                self.notes.append(f"[{sec}] {key}: {base} (wird in der Kopie neu angelegt)")
            return base
        if not os.path.isabs(token):
            self.notes.append(f"[{sec}] {key}: {token} → {p}")
        return p

    def _fix_value(self, sec: str, key: str, value: str) -> str:
        if (sec, key) in LIST_KEYS:
            return ":".join(self._fix_path(sec, key, t) for t in value.split(":"))
        if not value.strip():
            return value
        head, *rest = value.split(None, 1)  # HALFILE kann Argumente haben
        return " ".join([self._fix_path(sec, key, head)] + rest)

    def _hal_uses_panel(self, value: str, depth: int = 0) -> bool:
        """Verbindet die HAL-Datei (oder eine per ``source`` eingebundene) Pins von PyVCP/GladeVCP?"""
        if not value.strip() or value.startswith("LIB:") or depth > 5:
            return False
        f = value.split()[0]
        f = f if os.path.isabs(f) else os.path.join(self.src, f)
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                txt = fh.read()
        except OSError:
            return False
        if re.search(r"\b(pyvcp|gladevcp)\.", txt):
            return True
        return any(self._hal_uses_panel(m.group(1), depth + 1)
                   for m in re.finditer(r"^\s*source\s+(\S+)", txt, re.M))

    # ---------------------------------------------------------------- INI
    def _convert(self, lines: list[str]) -> list[str]:
        out: list[str] = []
        sec = ""
        seen_sections: set[str] = set()
        have = {"display": False, "filter_h": False, "filter_ext": False, "subpath": False}

        def close_section(s: str):
            if s == "DISPLAY" and not have["display"]:
                out.append("DISPLAY = lcnc-cyclo\n")
                have["display"] = True
            if s == "FILTER":
                if not have["filter_ext"]:
                    out.append("PROGRAM_EXTENSION = .h Dialogprogramm\n")
                if not have["filter_h"]:
                    out.append("h = dialog2ngc\n")
                have["filter_ext"] = have["filter_h"] = True
            if s == "RS274NGC" and not have["subpath"]:
                out.append(f"SUBROUTINE_PATH = {NGC_DIR}\n")
                self.notes.append("[RS274NGC] SUBROUTINE_PATH angelegt (Zyklen von LCNC-Cyclo)")
                have["subpath"] = True

        for raw in lines:
            line = raw if raw.endswith("\n") else raw + "\n"
            m = SEC.match(line)
            if m:
                close_section(sec)
                sec = m.group(1).strip().upper()
                seen_sections.add(sec)
                out.append(line)
                continue
            if line.lstrip().startswith(("#", ";")):
                out.append(line)
                continue
            kv = KV.match(line)
            if not kv:
                out.append(line)
                continue
            ind, key, eq, val = kv.groups()
            k = key.upper()
            if sec == "DISPLAY" and k == "DISPLAY":
                out.append(f"# vorher (Original): {line.strip()}\n")
                out.append(f"{ind}DISPLAY{eq}lcnc-cyclo\n")
                have["display"] = True
                self.notes.append(f"[DISPLAY] DISPLAY: {val} → lcnc-cyclo")
                continue
            if sec == "DISPLAY" and (k in PANEL_KEYS or k.startswith("EMBED_TAB")):
                out.append(f"# LCNC-Cyclo: Panel der alten Oberfläche – {line.strip()}\n")
                self.warnings.append(f"[DISPLAY] {key} auskommentiert (Panel gibt es unter LCNC-Cyclo nicht)")
                continue
            if sec == "HAL" and k == "POSTGUI_HALFILE" and self._hal_uses_panel(val):
                out.append(f"# LCNC-Cyclo: verbindet Panel-Pins der alten Oberfläche – {line.strip()}\n")
                self.warnings.append(
                    f"[HAL] POSTGUI_HALFILE = {val} auskommentiert (enthält pyvcp/gladevcp-Pins). "
                    "Signale, die darin sonst noch verbunden werden, in eine eigene HAL-Datei übernehmen.")
                continue
            if sec == "EMC" and k == "MACHINE":
                out.append(f"{ind}{key}{eq}{val} (LCNC-Cyclo)\n")
                continue
            if (sec, k) in PATH_KEYS:
                val = self._fix_value(sec, k, val)
            if sec == "RS274NGC" and k == "SUBROUTINE_PATH" and not have["subpath"]:
                if NGC_DIR not in val.split(":"):
                    val = NGC_DIR + (":" + val if val else "")
                    self.notes.append("[RS274NGC] SUBROUTINE_PATH: Zyklenordner von LCNC-Cyclo vorangestellt")
                have["subpath"] = True
            if sec == "FILTER" and k == "H":
                have["filter_h"] = True
            if sec == "FILTER" and k == "PROGRAM_EXTENSION" and val.split()[:1] == [".h"]:
                have["filter_ext"] = True
            out.append(f"{ind}{key}{eq}{val}\n")
        close_section(sec)

        tail: list[str] = []
        if "DISPLAY" not in seen_sections:
            tail += ["\n[DISPLAY]\n", "DISPLAY = lcnc-cyclo\n"]
        if "FILTER" not in seen_sections:
            tail += ["\n[FILTER]\n", "PROGRAM_EXTENSION = .h Dialogprogramm\n", "h = dialog2ngc\n"]
            self.notes.append("[FILTER] für Dialogprogramme angelegt")
        if "RS274NGC" not in seen_sections:
            tail += ["\n[RS274NGC]\n", f"SUBROUTINE_PATH = {NGC_DIR}\n"]
        if "CYCLO" not in seen_sections:
            tail += [
                "\n[CYCLO]\n",
                "# angelegt von cyclo-neue-maschine – Einträge siehe Hilfe, Kapitel Einrichten\n",
                f"WORK_DIR = ~/.lcnc-cyclo/{self.name}\n",
                "# Maschine mit TCP (switchkins): M-Funktionen für TCP ein/aus und Pin, der TCP meldet\n",
                "# M128 = M428\n",
                "# M129 = M429\n",
                "# TCP_PIN = kinstype.is-1\n",
                "# 3D-Modell für Simulation/Kollision (vorhanden: xyzb, mikron); ohne Eintrag keine Maschinenansicht\n",
                "# MACHINE_MODEL = xyzb\n",
                "# LANGUAGE = en\n",
            ]
            self.notes.append("[CYCLO] angelegt")
        return out + tail

    # ---------------------------------------------------------------- Ablauf
    def run(self) -> None:
        if _inside(self.dst, self.src) or _inside(self.src, self.dst):
            raise Fehler("Ziel darf nicht im Maschinenordner liegen (und umgekehrt).")
        if os.path.exists(self.dst):
            raise Fehler(f"{self.dst} gibt es schon – anderen Namen wählen oder den Ordner vorher löschen.")
        shutil.copytree(self.src, self.dst, symlinks=True)
        with open(self.src_ini, encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()
        new = self._convert(lines)
        copied_ini = os.path.join(self.dst, os.path.basename(self.src_ini))
        if os.path.abspath(copied_ini) != self.dst_ini and os.path.exists(copied_ini):
            os.remove(copied_ini)  # nur die Kopie – eine INI je Ordner, damit der Startbefehl eindeutig ist
        with open(self.dst_ini, "w", encoding="utf-8") as fh:
            fh.write(f"# LCNC-Cyclo-Kopie von {self.src_ini}\n"
                     "# Das Original bleibt unverändert. Erzeugt von cyclo-neue-maschine.\n")
            fh.writelines(new)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="LinuxCNC-Maschine als Kopie für LCNC-Cyclo übernehmen "
                                             "(das Original bleibt unverändert).")
    ap.add_argument("ini", help="INI der vorhandenen Maschine")
    ap.add_argument("name", nargs="?", help="Name für Ordner und Startbefehl (Standard: Name der INI)")
    ap.add_argument("--ziel", default="~/linuxcnc/configs", help="Ordner für die Kopie (Standard: %(default)s)")
    ap.add_argument("--keine-befehle", action="store_true", help="Startbefehle nicht neu anlegen")
    a = ap.parse_args(argv)

    name = a.name or os.path.splitext(os.path.basename(a.ini))[0]
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")
    if name.lower().startswith("cyclo_"):
        name = name[6:]
    if not name:
        print("Ungültiger Name.", file=sys.stderr)
        return 2
    try:
        u = Uebernahme(a.ini, name, a.ziel)
        u.run()
    except Fehler as e:
        print(f"Fehler: {e}", file=sys.stderr)
        return 1

    print(f"\nKopie angelegt: {u.dst}")
    print(f"INI:            {u.dst_ini}")
    print(f"Original:       {u.src}  (unverändert)\n")
    for n in u.notes:
        print("  geändert: " + n)
    for w in u.warnings:
        print("  PRÜFEN:   " + w)
    if not a.keine_befehle:
        branch = subprocess.run(["git", "-C", CYCLO_DIR, "rev-parse", "--abbrev-ref", "HEAD"],
                                capture_output=True, text=True).stdout.strip() or "master"
        subprocess.run(["bash", os.path.join(CYCLO_DIR, "cyclo", "install", "make-launchers.sh"),
                        CYCLO_DIR, branch], check=False)
        print(f"\nStarten mit:  cyclo-{name}")
    print("Weiter: Hilfe → Einrichten → Eigene Maschine einbinden")
    return 0


if __name__ == "__main__":
    sys.exit(main())
