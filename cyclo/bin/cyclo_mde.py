#!/usr/bin/env python3
"""MDE-Dienst (``loadusr -W cyclo-mde``) bzw. ``pac-tool`` – je nach Programmname.

    cyclo-mde --ini maschine.ini         # Hintergrunddienst, startet mit LinuxCNC
    pac-tool --port /dev/ttyUSB1 show    # PAC3100 testen
"""
import os
import sys

for base in (os.environ.get("EMC2_HOME", ""), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")):
    for cand in (os.path.join(base, "cyclo"), base):
        if os.path.isdir(os.path.join(cand, "cyclo")):
            sys.path.insert(0, cand)
            break

from cyclo.mde import service  # noqa: E402

if __name__ == "__main__":
    if os.path.basename(sys.argv[0]).startswith("pac"):
        sys.exit(service.main_tool())
    sys.exit(service.main_service())
