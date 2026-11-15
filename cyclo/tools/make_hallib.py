#!/usr/bin/env python3
"""HAL-Plan-Bibliothek (cyclo/halplan/library.json) aus den LinuxCNC-Quellen neu erzeugen."""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from cyclo.halplan import library  # noqa: E402

lib = library.build(os.path.join(ROOT, ".."))
with open(library.JSON, "w", encoding="utf-8") as f:
    json.dump(lib, f, ensure_ascii=False, indent=0, sort_keys=True)
print(f"{library.JSON}: {len(lib)} Komponenten, {sum(c['addable'] for c in lib.values())} hinzufügbar")
