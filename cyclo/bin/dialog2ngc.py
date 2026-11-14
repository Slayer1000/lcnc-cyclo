#!/usr/bin/env python3
"""Klartext (.h) -> LinuxCNC-G-Code. Auch als LinuxCNC-[FILTER] nutzbar:

    [FILTER]
    PROGRAM_EXTENSION = .h Heidenhain Klartext
    h = dialog2ngc

Aufruf: dialog2ngc PROGRAMM.h [-o AUSGABE.ngc]   (ohne -o: Ausgabe auf stdout)
Fehler gehen nach stderr, Rückgabewert 1 bei Übersetzungsfehlern.
"""
import argparse
import os
import sys

for base in (os.environ.get("EMC2_HOME", ""), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")):
    for cand in (os.path.join(base, "cyclo"), base):
        if os.path.isdir(os.path.join(cand, "cyclo")):
            sys.path.insert(0, cand)
            break

from cyclo.dialog import TranslatorConfig, translate  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("-o", "--output")
    ap.add_argument("--m128", default=os.environ.get("CYCLO_M128", "M428"))
    ap.add_argument("--m129", default=os.environ.get("CYCLO_M129", "M429"))
    a = ap.parse_args()
    with open(a.file, encoding="utf-8", errors="replace") as f:
        res = translate(f.read(), os.path.basename(a.file), TranslatorConfig(m128=a.m128, m129=a.m129))
    for m in res.messages:
        print(f"{m.severity}: {m}", file=sys.stderr)
    if a.output:
        with open(a.output, "w", encoding="utf-8") as f:
            f.write(res.gcode)
    else:
        sys.stdout.write(res.gcode)
    return 1 if res.errors else 0


if __name__ == "__main__":
    sys.exit(main())
