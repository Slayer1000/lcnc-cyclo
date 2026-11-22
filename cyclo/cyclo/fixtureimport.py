"""Spannmittel aus CAD-Dateien: Körper (Grundkörper, Backen) als Dreiecksnetze.

STEP liest Cyclo selbst (Kanten und Flächen der Volumenkörper, ``MANIFOLD_SOLID_BREP``); die Flächen
werden über ihre Randkurven trianguliert – genau für ebene Flächen, gekrümmte Flächen werden durch
ihren Rand angenähert (für Anzeige und Hüllquader-Kollision reicht das). STL: eine Datei = ein Körper.
"""

from __future__ import annotations

import os

import numpy as np

from .holderimport import HolderImportError, StepReader
from .i18n import _t


class FixtureImportError(HolderImportError):
    pass


def _ear_clip(pts2: np.ndarray) -> list[tuple[int, int, int]]:
    """Einfaches Polygon (ohne Löcher) in Dreiecke zerlegen (Ohrenschneiden)."""
    n = len(pts2)
    if n < 3:
        return []
    idx = list(range(n))
    area = 0.5 * float(np.sum(pts2[:, 0] * np.roll(pts2[:, 1], -1) - np.roll(pts2[:, 0], -1) * pts2[:, 1]))
    if area < 0:
        idx.reverse()

    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def inside(p, a, b, c):
        return cross(a, b, p) >= -1e-12 and cross(b, c, p) >= -1e-12 and cross(c, a, p) >= -1e-12

    out = []
    guard = 0
    while len(idx) > 3 and guard < 10 * n * n:
        guard += 1
        m = len(idx)
        for k in range(m):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % m]
            a, b, c = pts2[i0], pts2[i1], pts2[i2]
            if cross(a, b, c) <= 1e-12:
                continue
            if any(inside(pts2[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            out.append((i0, i1, i2))
            idx.pop(k)
            break
        else:   # kein Ohr gefunden (entartet): Fächer
            break
    if len(idx) >= 3:
        out += [(idx[0], idx[k], idx[k + 1]) for k in range(1, len(idx) - 1)]
    return out


def _face_triangles(loop: np.ndarray, normal=None) -> np.ndarray:
    """Randpolygon (3D) einer Fläche -> Dreiecke (N×3×3)."""
    P = np.asarray(loop, float)
    if len(P) > 1 and np.linalg.norm(P[0] - P[-1]) < 1e-9:
        P = P[:-1]
    # doppelte Nachbarpunkte weg
    keep = [0] + [k for k in range(1, len(P)) if np.linalg.norm(P[k] - P[k - 1]) > 1e-9]
    P = P[keep]
    if len(P) < 3:
        return np.zeros((0, 3, 3))
    if normal is None:
        normal = np.zeros(3)
        for k in range(len(P)):   # Newell
            a, b = P[k], P[(k + 1) % len(P)]
            normal += ((a[1] - b[1]) * (a[2] + b[2]), (a[2] - b[2]) * (a[0] + b[0]), (a[0] - b[0]) * (a[1] + b[1]))
    n = np.asarray(normal, float)
    ln = np.linalg.norm(n)
    if ln < 1e-12:
        return np.zeros((0, 3, 3))
    n = n / ln
    u = np.cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0))
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    q = np.stack([(P - P[0]) @ u, (P - P[0]) @ v], axis=1)
    tris = _ear_clip(q)
    return np.array([[P[a], P[b], P[c]] for a, b, c in tris]) if tris else np.zeros((0, 3, 3))


def read_step_solids(path) -> list[tuple[str, np.ndarray]]:
    """Volumenkörper eines STEP-Modells -> [(Name, Dreiecke N×3×3)] in Modellkoordinaten (mm)."""
    rd = StepReader(path)
    ref = rd.ref
    out = []
    solids = rd.ids("MANIFOLD_SOLID_BREP") + rd.ids("BREP_WITH_VOIDS")
    for sid in solids:
        _t_, a = rd.get(sid)
        name = _decode(a[0]) if isinstance(a[0], str) else ""
        shell = ref(a[1])
        _st, sa = rd.get(shell)
        tris = []
        for fv in (sa[1] if len(sa) > 1 else []):
            ft, fa = rd.get(ref(fv))
            if ft not in ("ADVANCED_FACE", "FACE_SURFACE"):
                continue
            surf_t, surf_a = rd.get(ref(fa[2]))
            normal = None
            if surf_t == "PLANE":
                _o, z, _x = rd.placement(ref(surf_a[1]))
                normal = z if str(fa[3]).strip(".").upper() != "F" else -z
            for bv in fa[1]:
                bt, ba = rd.get(ref(bv))
                if bt != "FACE_OUTER_BOUND" and len(fa[1]) > 1:
                    continue   # Löcher in Flächen: nur der Außenrand (Hülle)
                lt, la = rd.get(ref(ba[1]))
                if lt != "EDGE_LOOP":
                    continue
                pts = []
                for oe in la[1]:
                    ot, oa = rd.get(ref(oe))
                    e_pts, _c = rd.edge(ref(oa[3]))
                    if e_pts is None:
                        continue
                    if str(oa[4]).strip(".").upper() == "F":
                        e_pts = e_pts[::-1]
                    pts.extend(e_pts[:-1] if len(e_pts) > 1 else e_pts)
                if len(pts) >= 3:
                    t = _face_triangles(np.array(pts), normal)
                    if len(t):
                        tris.append(t)
        if tris:
            out.append((name or _t("Körper {0}").format(len(out) + 1), np.concatenate(tris)))
    if not out:
        raise FixtureImportError(_t("Keine Volumenkörper im STEP-Modell gefunden"))
    return out


def _decode(s: str) -> str:
    r"""STEP-Zeichenketten: \X\hh (ISO 8859-1) und \X2\hhhh\X0\ (UCS-2)."""
    import re

    s = re.sub(r"\\X2\\((?:[0-9A-Fa-f]{4})+)\\X0\\",
               lambda m: "".join(chr(int(m.group(1)[k:k + 4], 16)) for k in range(0, len(m.group(1)), 4)), s)
    s = re.sub(r"\\X\\([0-9A-Fa-f]{2})", lambda m: chr(int(m.group(1), 16)), s)
    return s.strip()


def load_bodies(path) -> list[tuple[str, np.ndarray]]:
    ext = os.path.splitext(path)[1].lower()
    if ext in (".step", ".stp"):
        return read_step_solids(path)
    if ext == ".stl":
        from .sim.dexel import load_stl

        return [(os.path.splitext(os.path.basename(path))[0], np.asarray(load_stl(path), float))]
    raise FixtureImportError(_t("Unbekanntes Dateiformat: {0}").format(os.path.basename(path)))


# ============================================================================ Rollen und Bezugssystem
def guess_role(name: str) -> str:
    n = name.lower()
    if "los" in n or "beweg" in n or "loose" in n or "moving" in n:
        return "loose"
    if "fest" in n or "fixed" in n:
        return "fixed"
    if "backe" in n or "jaw" in n:
        return "fixed"
    if "grund" in n or "körper" in n or "base" in n or "body" in n:
        return "base"
    return "base"


UPS = {"+Z": (0, 0, 1), "-Z": (0, 0, -1), "+Y": (0, 1, 0), "-Y": (0, -1, 0), "+X": (1, 0, 0), "-X": (-1, 0, 0)}


def frame_from_jaws(fixed: np.ndarray, loose: np.ndarray | None, up=(0.0, 0.0, 1.0), opening_dir=None):
    """Bezugssystem des Schraubstocks aus den Backen (Modellkoordinaten -> Spannmittel):

    Ursprung = Spannfläche des festen Backens, Mitte über die Breite, Unterkante der Backen (Auflage);
    +Y = Richtung, in die der lose Backen aufgeht; +Z = oben. -> (R 3×3 Zeilen = Achsen, Ursprung)."""
    z = np.asarray(up, float)
    z /= np.linalg.norm(z)
    F = fixed.reshape(-1, 3)
    if opening_dir is None:
        if loose is None or not len(loose):
            raise FixtureImportError(_t("Ohne losen Backen bitte die Öffnungsrichtung wählen"))
        d = loose.reshape(-1, 3).mean(axis=0) - F.mean(axis=0)
    else:
        d = np.asarray(opening_dir, float)
    d = d - (d @ z) * z
    # auf die nächste Modellachse quer zu oben einrasten
    best = None
    for ax in np.eye(3):
        for sg in (1.0, -1.0):
            c = sg * ax
            if abs(c @ z) > 0.5:
                continue
            sc = float(c @ d)
            if best is None or sc > best[0]:
                best = (sc, c)
    y = best[1]
    x = np.cross(y, z)
    R = np.stack([x, y, z])
    Fl = F @ R.T
    org_l = np.array([(Fl[:, 0].min() + Fl[:, 0].max()) / 2, Fl[:, 1].max(), Fl[:, 2].min()])
    origin = org_l @ R          # zurück in Modellkoordinaten
    return R, origin


def to_frame(tris: np.ndarray, R, origin) -> np.ndarray:
    return subdivide((np.asarray(tris, float) - origin) @ R.T)


def subdivide(tris: np.ndarray, rel: float = 1 / 12, max_tris: int = 20000) -> np.ndarray:
    """Lange Dreiecke teilen (längste Kante halbieren), bis alle Kanten kürzer als ``rel`` × Körpergröße
    sind – für die Darstellung (Malerverfahren) und die Punktprüfung der Kollision."""
    T = np.asarray(tris, float).reshape(-1, 3, 3)
    if not len(T):
        return T
    v = T.reshape(-1, 3)
    lim = max(float(np.linalg.norm(v.max(axis=0) - v.min(axis=0))) * rel, 1.0)
    for _ in range(12):
        e = np.stack([np.linalg.norm(T[:, 1] - T[:, 0], axis=1), np.linalg.norm(T[:, 2] - T[:, 1], axis=1),
                      np.linalg.norm(T[:, 0] - T[:, 2], axis=1)], axis=1)
        k = e.argmax(axis=1)
        big = e[np.arange(len(T)), k] > lim
        if not big.any() or len(T) + big.sum() > max_tris:
            break
        keep, S = T[~big], T[big]
        ks = k[big]
        a = S[np.arange(len(S)), ks]
        b = S[np.arange(len(S)), (ks + 1) % 3]
        c = S[np.arange(len(S)), (ks + 2) % 3]
        m = (a + b) / 2
        T = np.concatenate([keep, np.stack([a, m, c], axis=1), np.stack([m, b, c], axis=1)])
    return T


def close_loose(loose_f: np.ndarray) -> tuple[np.ndarray, float]:
    """Losen Backen (im Spannmittel-System) auf Öffnung 0 schieben -> (Dreiecke, Öffnung in der Datei)."""
    y0 = float(loose_f[..., 1].min())
    out = np.array(loose_f, float)
    out[..., 1] -= y0
    return out, y0
