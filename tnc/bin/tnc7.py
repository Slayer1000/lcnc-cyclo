#!/usr/bin/env python3
"""Starter der TNC7-Oberfläche (wird beim Bauen nach bin/tnc7 kopiert).

Sucht das Paket ``tnc7`` in <EMC2_HOME>/tnc (Run-in-Place) bzw. neben diesem Skript.
"""
import os
import sys

for base in (os.environ.get("EMC2_HOME", ""), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")):
    cand = os.path.join(base, "tnc")
    if os.path.isdir(os.path.join(cand, "tnc7")):
        sys.path.insert(0, cand)
        break
    if os.path.isdir(os.path.join(base, "tnc7")):
        sys.path.insert(0, base)
        break

from tnc7.__main__ import main  # noqa: E402

sys.exit(main())
