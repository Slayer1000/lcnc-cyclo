"""Höhenfeld (Z-Dexel) als Binärteil eines ``snapshot``.

Entspricht ``ZMap`` in lcnc-cyclo (``sim/dexel.py``): Raster ``ny`` × ``nx`` über XY ab
(``x0``, ``y0``) mit Rasterweite ``res``; Zelle (j, i) hat ihre Mitte bei
``x0 + (i + 0.5)·res``, ``y0 + (j + 0.5)·res``. Werte = Oberkante des Materials (Werkstückkoordinaten),
``NaN`` = kein Material. ``ztop``/``zbot`` = Rohteil-Ober-/Unterkante.

Binärteil: ``h`` als float32 Little-Endian, zeilenweise (j außen); bei ``tid = true`` dahinter
je Zelle das Werkzeug (uint16 LE, ``pocket``, 0 = Rohteil), das zuletzt abgetragen hat –
für die Einfärbung je Werkzeug.
"""

from __future__ import annotations

from .errors import ProtocolError, as_bool, as_dict, as_int, as_num, check_keys, req


def _meta_check(meta: dict, path="meta") -> dict:
    meta = as_dict(meta, path)
    check_keys(meta, {"x0", "y0", "res", "nx", "ny", "ztop", "zbot", "dtype", "tid"}, path)
    out = {k: as_num(req(meta, k, path), f"{path}.{k}") for k in ("x0", "y0", "ztop", "zbot")}
    out["res"] = as_num(req(meta, "res", path), f"{path}.res", 1e-4)
    out["nx"] = as_int(req(meta, "nx", path), f"{path}.nx", 1, 100_000)
    out["ny"] = as_int(req(meta, "ny", path), f"{path}.ny", 1, 100_000)
    if meta.get("dtype", "<f4") != "<f4":
        raise ProtocolError("nur dtype '<f4' wird unterstützt", f"{path}.dtype")
    out["dtype"] = "<f4"
    out["tid"] = as_bool(meta.get("tid", False), f"{path}.tid")
    return out


def pack(zmap=None, *, h=None, tid=None, x0=0.0, y0=0.0, res=1.0, ztop=0.0, zbot=0.0):
    """-> (meta, binärteil). Entweder ein ``ZMap`` aus lcnc-cyclo oder die Werte einzeln."""
    import numpy as np

    if zmap is not None:
        h, tid = zmap.h, getattr(zmap, "tid", None)
        x0, y0, res, ztop, zbot = zmap.x0, zmap.y0, zmap.res, zmap.ztop, zmap.zbot
    h = np.ascontiguousarray(h, dtype="<f4")
    if h.ndim != 2:
        raise ValueError("Höhenfeld muss 2D sein (ny, nx)")
    ny, nx = h.shape
    meta = {"x0": float(x0), "y0": float(y0), "res": float(res), "nx": nx, "ny": ny,
            "ztop": float(ztop), "zbot": float(zbot), "dtype": "<f4", "tid": tid is not None}
    data = h.tobytes()
    if tid is not None:
        tid = np.ascontiguousarray(tid, dtype="<u2")
        if tid.shape != h.shape:
            raise ValueError("tid hat eine andere Größe als h")
        data += tid.tobytes()
    return meta, data


def unpack(meta: dict, payload: bytes):
    """-> (meta geprüft, h[ny, nx] float32, tid[ny, nx] uint16 oder None)."""
    import numpy as np

    m = _meta_check(meta)
    n = m["nx"] * m["ny"]
    need = n * 4 + (n * 2 if m["tid"] else 0)
    if len(payload) != need:
        raise ProtocolError(f"Binärteil hat {len(payload)} Bytes, erwartet {need}", "payload")
    h = np.frombuffer(payload, dtype="<f4", count=n).reshape(m["ny"], m["nx"])
    tid = None
    if m["tid"]:
        tid = np.frombuffer(payload, dtype="<u2", count=n, offset=n * 4).reshape(m["ny"], m["nx"])
    return m, h, tid
