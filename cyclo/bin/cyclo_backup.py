#!/usr/bin/env python3
"""Datensicherung der Maschine (``cyclo-backup``).

    cyclo-backup create                 # Sicherung erstellen, lokal + auf den Server
    cyclo-backup files                  # anzeigen, was gesichert würde
    cyclo-backup list                   # Sicherungen auf dem Server und lokal
    cyclo-backup restore <zip|name>     # zurückspielen (nach Plattentausch), --system für /etc
"""
import os
import sys

for base in (os.environ.get("EMC2_HOME", ""), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")):
    for cand in (os.path.join(base, "cyclo"), base):
        if os.path.isdir(os.path.join(cand, "cyclo")):
            sys.path.insert(0, cand)
            break

from cyclo import backup  # noqa: E402

if __name__ == "__main__":
    sys.exit(backup.main())
