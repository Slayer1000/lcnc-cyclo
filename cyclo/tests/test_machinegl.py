"""Maschinenansicht OpenGL: Netzaufbereitung (ohne Grafik testbar)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402

from cyclo.gui.machinegl import prepare  # noqa: E402
from cyclo.machines import mikron  # noqa: E402


def _cube(inward=False):
    v = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float)
    f = [(0, 2, 3), (0, 3, 1), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 6, 7), (2, 7, 3), (0, 4, 6),
         (0, 6, 2), (1, 3, 7), (1, 7, 5)]
    t = v[np.array(f)]
    return t[:, ::-1] if inward else t


def test_prepare_outward_and_sharp_edges():
    for inward in (False, True):
        tri, nrm, edges = prepare(_cube(inward))
        centre = tri.mean(axis=1) - 0.5
        fn = nrm.mean(axis=1)
        assert (np.einsum("ij,ij->i", fn, centre) > 0).all()        # Normalen zeigen nach außen
        assert len(edges) == 12                                       # nur die 12 Würfelkanten


def test_mikron_model_without_stray_z_head():
    m = mikron()
    names = [p.name for p in m.parts]
    assert "Z-Kopf" not in names and "Grundplatte Z" in names
    for p in m.parts:
        if p.shape == "mesh":
            tri, nrm, _e = prepare(p.mesh())
            assert len(tri) == len(nrm) and np.isfinite(nrm).all()
