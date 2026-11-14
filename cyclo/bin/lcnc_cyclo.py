#!/usr/bin/env python3
"""Starter der TNC7-Oberfläche (wird beim Bauen nach bin/lcnc-cyclo kopiert).

Sucht das Paket ``cyclo`` in <EMC2_HOME>/cyclo (Run-in-Place) bzw. neben diesem Skript.
"""
import os
import sys

for base in (os.environ.get("EMC2_HOME", ""), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")):
    cand = os.path.join(base, "cyclo")
    if os.path.isdir(os.path.join(cand, "cyclo")):
        sys.path.insert(0, cand)
        break
    if os.path.isdir(os.path.join(base, "cyclo")):
        sys.path.insert(0, base)
        break

from cyclo.__main__ import main  # noqa: E402

sys.exit(main())
