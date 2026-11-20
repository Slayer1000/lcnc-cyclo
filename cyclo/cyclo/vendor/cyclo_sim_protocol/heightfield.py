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


# ---------------------------------------------------------------------------- Änderungen
# ``heightfield_delta``: nur das Rechteck mit geänderten Zellen. ``meta``: ``i0``, ``j0`` (erste Spalte/Zeile),
# ``ni``, ``nj`` (Breite/Höhe, 0 = nichts geändert), ``nx``, ``ny`` (ganzes Raster, zur Prüfung), ``tid``.
# Binärteil wie beim ganzen Höhenfeld, nur für das Rechteck. Die Werte sind **absolut** (Stand nach dem
# Abschnitt), nicht Differenzen: Auf einen Zwischenstand irgendwo innerhalb des Abschnitts angewandt,
# ergibt sich trotzdem genau der Stand am Abschnittsende (Material wird nur weniger).


def changed_box(prev, cur):
    """(j0, j1, i0, i1) der geänderten Zellen oder None. NaN gilt als gleich NaN."""
    import numpy as np

    diff = (prev != cur) & ~(np.isnan(prev) & np.isnan(cur))
    rows = np.flatnonzero(diff.any(axis=1))
    if rows.size == 0:
        return None
    cols = np.flatnonzero(diff[rows[0]:rows[-1] + 1].any(axis=0))
    return int(rows[0]), int(rows[-1]) + 1, int(cols[0]), int(cols[-1]) + 1


def pack_delta(prev_h, h, tid=None, prev_tid=None):
    """-> (meta, binärteil) für die Änderung ``prev_h`` -> ``h`` (gleiche Größe)."""
    import numpy as np

    ny, nx = h.shape
    box = changed_box(prev_h, h)
    if tid is not None and prev_tid is not None:
        tbox = changed_box(prev_tid.astype(np.float32), tid.astype(np.float32))
        if tbox is not None:
            box = tbox if box is None else (min(box[0], tbox[0]), max(box[1], tbox[1]),
                                            min(box[2], tbox[2]), max(box[3], tbox[3]))
    meta = {"i0": 0, "j0": 0, "ni": 0, "nj": 0, "nx": nx, "ny": ny, "tid": tid is not None}
    if box is None:
        return meta, b""
    j0, j1, i0, i1 = box
    meta.update(i0=i0, j0=j0, ni=i1 - i0, nj=j1 - j0)
    data = np.ascontiguousarray(h[j0:j1, i0:i1], dtype="<f4").tobytes()
    if tid is not None:
        data += np.ascontiguousarray(tid[j0:j1, i0:i1], dtype="<u2").tobytes()
    return meta, data


def unpack_delta(meta: dict, payload: bytes):
    """-> (meta geprüft, h-Block[nj, ni], tid-Block oder None)."""
    import numpy as np

    meta = as_dict(meta, "meta")
    check_keys(meta, {"i0", "j0", "ni", "nj", "nx", "ny", "tid"}, "meta")
    m = {k: as_int(req(meta, k, "meta"), f"meta.{k}", 0, 100_000) for k in ("i0", "j0", "ni", "nj", "nx", "ny")}
    m["tid"] = as_bool(meta.get("tid", False), "meta.tid")
    if m["i0"] + m["ni"] > m["nx"] or m["j0"] + m["nj"] > m["ny"]:
        raise ProtocolError("Rechteck liegt außerhalb des Rasters", "meta")
    n = m["ni"] * m["nj"]
    need = n * 4 + (n * 2 if m["tid"] else 0)
    if len(payload) != need:
        raise ProtocolError(f"Binärteil hat {len(payload)} Bytes, erwartet {need}", "payload")
    h = np.frombuffer(payload, dtype="<f4", count=n).reshape(m["nj"], m["ni"])
    tid = None
    if m["tid"]:
        tid = np.frombuffer(payload, dtype="<u2", count=n, offset=n * 4).reshape(m["nj"], m["ni"])
    return m, h, tid


def apply_delta(h, tid, meta: dict, payload: bytes):
    """Änderung in ``h`` (und ``tid``) eintragen – an Ort und Stelle."""
    m, hb, tb = unpack_delta(meta, payload)
    if h.shape != (m["ny"], m["nx"]):
        raise ProtocolError(f"Raster {h.shape[1]}×{h.shape[0]} passt nicht zur Änderung {m['nx']}×{m['ny']}", "meta")
    if m["ni"] and m["nj"]:
        j0, i0 = m["j0"], m["i0"]
        h[j0:j0 + m["nj"], i0:i0 + m["ni"]] = hb
        if tb is not None and tid is not None:
            tid[j0:j0 + m["nj"], i0:i0 + m["ni"]] = tb
    return m
