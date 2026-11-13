"""Bezugspunkttabelle (TNC: PRESET.PR) auf den LinuxCNC-Nullpunkten G54 … G59.3.

Zeile NR 0 … 8 entspricht dem LinuxCNC-Koordinatensystem P1 … P9 (G54 … G59.3), wie
``CYCL DEF 247 Q339=n`` (Bezugspunkt n aktivieren). Werte = Lage des Werkstück-Nullpunkts in
Maschinenkoordinaten (gleiches Vorzeichen wie die TNC-Bezugspunkttabelle), ROT = Grunddrehung
um Z (``G10 L2 … R``).

LinuxCNC speichert die Werte in der Parameterdatei (``[RS274NGC] PARAMETER_FILE``,
#5221 … #5230 für G54, je System +20) – sie wird beim Beenden geschrieben und beim Start
gelesen. Die Oberfläche ändert Werte nur über G-Code (``G10 L2``/``G10 L20``, MDI), damit
Interpreter und Tabelle nie auseinanderlaufen. Die Spalte DOC (Kommentar) kennt LinuxCNC
nicht; sie steht in einer kleinen JSON-Datei im Arbeitsverzeichnis.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

AXES = "XYZABCUVW"
CODES = ["G54", "G55", "G56", "G57", "G58", "G59", "G59.1", "G59.2", "G59.3"]
ROWS = len(CODES)


def code(nr: int) -> str:
    return CODES[nr]


def fmt(v: float) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


@dataclass
class Preset:
    nr: int
    doc: str = ""
    values: list = field(default_factory=lambda: [0.0] * 9)
    rot: float = 0.0


def read_var_file(path: str) -> dict[int, tuple[list, float]] | None:
    """LinuxCNC-Parameterdatei -> {nr: (Werte XYZABCUVW, ROT)}."""
    if not path or not os.path.exists(path):
        return None
    params = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2:
                try:
                    params[int(parts[0])] = float(parts[1])
                except ValueError:
                    continue
    out = {}
    for nr in range(ROWS):
        base = 5221 + 20 * nr
        out[nr] = ([params.get(base + i, 0.0) for i in range(9)], params.get(base + 9, 0.0))
    return out


class PresetTable:
    def __init__(self, doc_path: str | None = None):
        self.rows = [Preset(i) for i in range(ROWS)]
        self.doc_path = doc_path
        self.active = 0
        if doc_path and os.path.exists(doc_path):
            try:
                with open(doc_path, encoding="utf-8") as f:
                    for k, v in json.load(f).items():
                        if 0 <= int(k) < ROWS:
                            self.rows[int(k)].doc = str(v)
            except (OSError, ValueError):
                pass

    def load_offsets(self, offs: dict[int, tuple[list, float]] | None):
        for nr, (vals, rot) in (offs or {}).items():
            if 0 <= nr < ROWS:
                self.rows[nr].values = list(vals) + [0.0] * (9 - len(vals))
                self.rows[nr].rot = rot

    def set_doc(self, nr: int, text: str):
        self.rows[nr].doc = text
        if self.doc_path:
            with open(self.doc_path, "w", encoding="utf-8") as f:
                json.dump({str(r.nr): r.doc for r in self.rows if r.doc}, f, ensure_ascii=False, indent=1)

    def update_active(self, index: int, offset: list, rot: float | None = None) -> bool:
        """Status von LinuxCNC (g5x_index 1…9, g5x_offset) übernehmen; True wenn sich etwas änderte."""
        nr = index - 1
        if not 0 <= nr < ROWS:
            return False
        row = self.rows[nr]
        changed = nr != self.active
        self.active = nr
        for i, v in enumerate(offset[:9]):
            if abs(row.values[i] - v) > 1e-7:
                row.values[i] = v
                changed = True
        if rot is not None and abs(row.rot - rot) > 1e-7:
            row.rot = rot
            changed = True
        return changed

    @staticmethod
    def g10(nr: int, values: dict[str, float], rot: float | None = None) -> str:
        """Werte einer Zeile schreiben: G10 L2 P<n> X… (nur die angegebenen Achsen)."""
        words = [f"{a}{fmt(v)}" for a, v in values.items()]
        if rot is not None:
            words.append(f"R{fmt(rot)}")
        return f"G10 L2 P{nr + 1} " + " ".join(words)

    @staticmethod
    def set_datum(values: dict[str, float], nr: int | None = None) -> str:
        """Bezugspunkt setzen: aktuelle Position wird zu den angegebenen Werten (G10 L20).

        nr None = aktiver Bezugspunkt (P0). In Z berücksichtigt LinuxCNC die Werkzeuglänge.
        """
        p = 0 if nr is None else nr + 1
        return f"G10 L20 P{p} " + " ".join(f"{a}{fmt(v)}" for a, v in values.items())
