"""Gemeinsame Testeinstellungen: Zwischenspeicher der Berechnungen in einem Testordner."""

import os
import tempfile

os.environ["XDG_CACHE_HOME"] = tempfile.mkdtemp(prefix="cyclo-test-cache-")

import gc  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _gc_in_main_thread():
    """Nach jedem Test im Hauptthread aufräumen: Qt-Fenster aus Referenzzyklen sonst später vom
    Garbage Collector in einem Hintergrund-Thread (Simulationsdienst-Tests) gelöscht -> Absturz."""
    yield
    gc.collect()
