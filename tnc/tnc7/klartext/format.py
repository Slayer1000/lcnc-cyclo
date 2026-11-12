"""Hilfsfunktionen für den Klartext-Editor: Satznummern, Vorlagen."""

from __future__ import annotations

import re

_BLOCKNR = re.compile(r"^(\s*)(\d+)(\s+)")


def renumber(text: str) -> str:
    """Satznummern fortlaufend ab 0 vergeben (Fortsetzungszeilen mit ~ bleiben)."""
    out, n, cont = [], 0, False
    for line in text.splitlines():
        if not cont and line.strip():
            m = _BLOCKNR.match(line)
            body = line[m.end():] if m else line.lstrip()
            line = f"{n} {body}"
            n += 1
        out.append(line)
        cont = line.rstrip().endswith("~")
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def new_program(name: str, unit: str = "MM") -> str:
    return (f"0 BEGIN PGM {name} {unit}\n"
            f"1 BLK FORM 0.1 Z X+0 Y+0 Z-20\n"
            f"2 BLK FORM 0.2 X+100 Y+100 Z+0\n"
            f"3 END PGM {name} {unit}\n")


# Vorlagen der Bahnfunktionstasten (Klartext-Tastatur). "|" markiert die Cursorposition.
TEMPLATES = {
    "L": "L X+| Y+0 R0 FMAX",
    "CC": "CC X+| Y+0",
    "C": "C X+| Y+0 DR+",
    "CR": "CR X+| Y+0 R+10 DR+",
    "CT": "CT X+| Y+0",
    "RND": "RND R|",
    "CHF": "CHF |",
    "LBL SET": "LBL |",
    "LBL CALL": "CALL LBL |",
    "TOOL CALL": "TOOL CALL | Z S1000 F500",
    "CYCL CALL": "CYCL CALL",
    "Q": "Q| = ",
    "STOP": "STOP",
    "M30": "M30",
    "TCPM": "FUNCTION TCPM F TCP AXIS POS PATHCTRL AXIS",
    "* Gliederung": "* - |",
}
