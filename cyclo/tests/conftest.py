"""Gemeinsame Testeinstellungen: Zwischenspeicher der Berechnungen in einem Testordner."""

import os
import tempfile

os.environ["XDG_CACHE_HOME"] = tempfile.mkdtemp(prefix="cyclo-test-cache-")
