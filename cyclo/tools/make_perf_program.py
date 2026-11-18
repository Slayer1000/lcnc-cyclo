#!/usr/bin/env python3
"""Großes Testprogramm für Laufzeitmessungen: examples/PERF_GEHAEUSE.h

Aufbau (wie ein umfangreiches Werkstattprogramm):
  1. alle 3-Achs-Beispiele hintereinander (Planen, Taschen, Nuten, Konturen, Bohren, Gewinde,
     Spiegeln, Gravieren) – Unterprogramme (LBL) umnummeriert und ans Ende gestellt
  2. Bohrbild 20 × 15 = 300 Bohrungen (Zentrieren + Bohren 200) per PATTERN DEF (Raster)
  3. 3D-Schlichten mit Kugelfräser wie aus dem CAM: Zeilen über eine Freiform, je Zeile viele
     L-Sätze (Anzahl über --zeilen/--punkte, Vorgabe 120 × 150 = 18.000 Sätze)

Aufruf:  python3 tools/make_perf_program.py [--zeilen 120] [--punkte 150]
"""

from __future__ import annotations

import argparse
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(HERE, "..", "examples")
PARTS = ["ZYKLEN_TASCHEN.h", "ZYKLEN_NUT_VIELECK.h", "ZYKLEN_KONTURNUT.h", "SL_KONTUR.h", "KONTURTASCHEN.h",
         "ZYKLEN_BOHREN.h", "ZYKLEN_GEWINDE.h", "ZYKLEN_SPIEGELN.h", "GRAVIEREN.h", "BOHREN_200.h"]

BLOCK = re.compile(r"^(\d+)(\s.*)?$")
LBL_DEF = re.compile(r"^\s*LBL\s+(\d+)\b")
LBL_REF = re.compile(r"\bLBL\s+(\d+)\b")


def blocks(path):
    """Datei in Sätze zerlegen: [(text ohne Satznummer, Folgezeilen)]"""
    out = []
    for ln in open(path, encoding="utf-8").read().splitlines():
        m = BLOCK.match(ln)
        if m:
            out.append([(m.group(2) or "").strip(), []])
        elif out:
            out[-1][1].append(ln)
    return out


def part(name, lbl_offset):
    """Hauptteil und Unterprogramme eines Beispiels, LBL-Nummern verschoben (LBL 0 bleibt)."""
    main, subs, in_sub = [], [], False
    for text, cont in blocks(os.path.join(EX, name)):
        if text.startswith(("BEGIN PGM", "END PGM", "BLK FORM")):
            continue

        def shift(m):
            n = int(m.group(1))
            return f"LBL {n + lbl_offset}" if n else m.group(0)

        text = LBL_REF.sub(shift, text)
        cont = [LBL_REF.sub(shift, c) for c in cont]
        if LBL_DEF.match(text) and not text.startswith("CALL"):
            in_sub = True
        if not in_sub:
            text = re.sub(r"\s*\bM30\b", " M5", text).strip()
            if text == "M5":
                text = "L M5"
        (subs if in_sub else main).append((text, cont))
    return main, subs


def holes(nx=20, ny=15, x0=-180.0, y0=-140.0, dx=18.0, dy=20.0):
    q = []
    q.append((f"* - Bohrbild {nx} x {ny} = {nx * ny} Bohrungen", []))
    q.append(("TOOL CALL 4 Z S2500 F200", []))
    q.append(("L Z+100 R0 FMAX M3", []))
    q.append(("CYCL DEF 200 BOHREN", ["  Q200=+2 ;Sicherheitsabstand ~", "  Q201=-3 ;Tiefe ~",
                                     "  Q206=+150 ;Vorschub Tiefe ~", "  Q202=+3 ;Zustelltiefe ~",
                                     "  Q210=+0 ;Verweilzeit oben ~", "  Q203=+0 ;Koord. Oberfläche ~",
                                     "  Q204=+20 ;2. Sicherheitsabstand ~", "  Q211=+0 ;Verweilzeit unten ~",
                                     "  Q395=+0 ;Bezug Tiefe"]))
    q.append(("PATTERN DEF ~", [f"  PAT1 (X{x0:+g} Y{y0:+g} DX+{dx:g} DY+{dy:g} NUMX{nx} NUMY{ny} ROT+0 Z+0)"]))
    q.append(("CYCL CALL PAT FMAX", []))
    q.append(("L Z+100 R0 FMAX M5", []))
    return q


def surface(rows, pts, x0=-190.0, x1=190.0, y0=-140.0, y1=140.0):
    """Zeilenweises Schlichten einer welligen Freiform (Kugelfräser), Zickzack."""
    q = [(f"* - 3D-Schlichten {rows} Zeilen x {pts} Punkte (CAM-Daten)", []),
         ("TOOL CALL 6 Z S9000 F2500", []), ("L Z+100 R0 FMAX M3", []),
         (f"L X{x0:+.3f} Y{y0:+.3f} R0 FMAX", []), ("L Z+5 R0 FMAX", [])]

    def z(x, y):
        return -4.0 + 2.5 * math.sin(x / 45.0) * math.cos(y / 38.0) - 0.004 * (x * x + y * y) / 40.0

    for r in range(rows):
        y = y0 + (y1 - y0) * r / max(1, rows - 1)
        rng = range(pts) if r % 2 == 0 else range(pts - 1, -1, -1)
        first = True
        for i in rng:
            x = x0 + (x1 - x0) * i / max(1, pts - 1)
            f = " F1200" if first else ""
            q.append((f"L X{x:+.3f} Y{y:+.3f} Z{z(x, y):+.3f}{f}", []))
            first = False
    q.append(("L Z+100 R0 FMAX M5", []))
    return q


def build(rows, pts) -> str:
    main, subs = [], []
    for k, name in enumerate(PARTS):
        m, s = part(name, (k + 1) * 10)
        main.append((f"* - ===== aus {name} =====", []))
        main += m
        subs += s
    main += holes()
    main += surface(rows, pts)
    body = [("BEGIN PGM PERF_GEHAEUSE MM", []),
            ("BLK FORM 0.1 Z X-200 Y-150 Z-60", []), ("BLK FORM 0.2 X+200 Y+150 Z+0", []),
            ("* - Laufzeittest: alle Beispiele, Bohrbild, 3D-Schlichten (erzeugt von tools/make_perf_program.py)", [])]
    body += main + [("L Z+100 R0 FMAX M30", [])] + subs + [("END PGM PERF_GEHAEUSE MM", [])]
    out = []
    for n, (text, cont) in enumerate(body):
        out.append(f"{n} {text}")
        out += cont
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--zeilen", type=int, default=120)
    ap.add_argument("--punkte", type=int, default=150)
    ap.add_argument("-o", default=os.path.join(EX, "PERF_GEHAEUSE.h"))
    a = ap.parse_args()
    txt = build(a.zeilen, a.punkte)
    with open(a.o, "w", encoding="utf-8") as f:
        f.write(txt)
    print(f"{a.o}: {txt.count(chr(10))} Zeilen")
