#!/usr/bin/env python3
"""Übersetzbare Texte (``_t("…")``) einsammeln und ``cyclo/locale/<sprache>.po`` abgleichen.

    python3 tools/i18n_extract.py            # alle Sprachen abgleichen, Statistik
    python3 tools/i18n_extract.py --missing en   # fehlende Übersetzungen anzeigen

Vorhandene Übersetzungen bleiben erhalten, nicht mehr benutzte werden als ``#~`` ans Ende gestellt.
"""

import ast
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from cyclo.i18n import LOCALE, read_po  # noqa: E402

FUNCS = {"_t", "tr", "N_"}


def collect():
    found = {}
    files = sorted(glob.glob(os.path.join(ROOT, "cyclo", "**", "*.py"), recursive=True))
    files += sorted(glob.glob(os.path.join(ROOT, "bin", "*.py")))
    for path in files:
        src = open(path, encoding="utf-8").read()
        for n in ast.walk(ast.parse(src)):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCS and n.args
                    and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
                found.setdefault(n.args[0].value, []).append(f"{os.path.relpath(path, ROOT)}:{n.lineno}")
    return found


def q(s):
    out = s.replace("\\", "\\\\").replace('"', '\\"').replace("\t", "\\t")
    if "\n" in out:
        parts = out.split("\n")
        return '""\n' + "\n".join(f'"{p}\\n"' for p in parts[:-1]) + (f'\n"{parts[-1]}"' if parts[-1] else "")
    return f'"{out}"'


def write(lang, found):
    path = os.path.join(LOCALE, f"{lang}.po")
    old = read_po(path) if os.path.exists(path) else {}
    lines = [f'# LCNC-Cyclo – Übersetzung {lang}', 'msgid ""', 'msgstr ""',
             '"Content-Type: text/plain; charset=UTF-8\\n"', f'"Language: {lang}\\n"', ""]
    for msg in sorted(found, key=lambda m: found[m][0]):
        lines.append("#: " + " ".join(found[msg][:3]))
        lines.append("msgid " + q(msg))
        lines.append("msgstr " + q(old.get(msg, "")))
        lines.append("")
    gone = [m for m in old if m not in found]
    for m in gone:
        lines.append("#~ msgid " + q(m).replace("\n", "\n#~ "))
        lines.append("#~ msgstr " + q(old[m]).replace("\n", "\n#~ "))
        lines.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    done = sum(1 for m in found if old.get(m))
    print(f"{lang}: {done}/{len(found)} übersetzt, {len(gone)} veraltet")


def main():
    found = collect()
    if len(sys.argv) > 2 and sys.argv[1] == "--missing":
        old = read_po(os.path.join(LOCALE, sys.argv[2] + ".po"))
        for m in found:
            if not old.get(m):
                print(repr(m))
        return
    langs = [os.path.basename(p)[:-3] for p in glob.glob(os.path.join(LOCALE, "*.po"))] or ["en"]
    for lang in langs:
        write(lang, found)


if __name__ == "__main__":
    main()
