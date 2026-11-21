"""Halter aus CAD-Daten übernehmen: DXF (2D-Seitenansicht/Halbschnitt), STEP/IGES (über SolidCraft),
STL und 3MF.

Ein Halter ist drehsymmetrisch. Aus der Zeichnung bzw. dem Netz wird daher nur die **Hüllkontur**
gebraucht: je Höhe entlang der Achse der größte Radius. Daraus entstehen Zylinder- und Kegelsegmente
(``holderdb``). Mittellinien, Bemaßung oder Innenkonturen stören nicht – sie liegen innerhalb der Hülle.

Ablauf: ``load(pfad)`` liest die Datei und liefert ein ``Envelope`` (Achse, Hülle). ``Envelope.segments``
macht daraus Segmente – mit Schnittstellenseite oben (``flip``), wahlweise ohne den Kegel/Schaft oberhalb
des Flansches (``cut_taper``) und mit Versatz der Bezugslinie.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field

import numpy as np

from .i18n import _t

BIN = 0.1          # mm je Stufe entlang der Achse
DXF_STEP = 0.25    # mm: Bögen/Splines so fein abtasten


class HolderImportError(Exception):
    pass


# ============================================================================ DXF
def _dxf_pairs(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    if len(lines) < 2:
        raise HolderImportError(_t("Leere DXF-Datei"))
    it = iter(lines)
    for code in it:
        try:
            value = next(it)
        except StopIteration:
            break
        try:
            yield int(code.strip()), value.strip()
        except ValueError:
            raise HolderImportError(_t("Keine DXF-Textdatei (binäre DXF wird nicht unterstützt)"))


def _bulge_points(p0, p1, bulge):
    """Polylinien-Bogen von p0 nach p1 mit Wölbung ``bulge`` (= tan(Winkel/4), positiv = gegen den
    Uhrzeigersinn) abtasten; liefert die Punkte nach p0 bis einschließlich p1."""
    if abs(bulge) < 1e-9:
        return [p1]
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    c = math.hypot(dx, dy)
    if c < 1e-12:
        return [p1]
    theta = 4 * math.atan(bulge)
    r = c / (2 * math.sin(theta / 2))              # mit Vorzeichen
    h = r * math.cos(theta / 2)                    # Abstand Sehnenmitte -> Mittelpunkt (links positiv)
    cx, cy = (x0 + x1) / 2 - dy / c * h, (y0 + y1) / 2 + dx / c * h
    a0 = math.atan2(y0 - cy, x0 - cx)
    n = max(2, int(abs(theta * r) / DXF_STEP) + 1)
    out = [(cx + abs(r) * math.cos(a0 + theta * k / n), cy + abs(r) * math.sin(a0 + theta * k / n)) for k in range(1, n)]
    return out + [p1]


def _arc(cx, cy, r, a0, a1):
    a0, a1 = math.radians(a0), math.radians(a1)
    while a1 <= a0:
        a1 += 2 * math.pi
    n = max(2, int((a1 - a0) * r / DXF_STEP) + 1)
    return [(cx + r * math.cos(a0 + (a1 - a0) * k / n), cy + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]


def read_dxf(path) -> list[list[tuple[float, float]]]:
    """Linienzüge (in mm) aller Kanten der DXF: LINE, ARC, CIRCLE, LWPOLYLINE, POLYLINE, SPLINE."""
    return read_dxf_ex(path)[0]


def read_dxf_ex(path):
    """-> (Linienzüge, Eckpunkte). Eckpunkte = Anfangs-/Endpunkte und Polylinien-Ecken (ohne die
    Abtastpunkte der Bögen) – an ihnen werden die Segmentgrenzen ausgerichtet."""
    polys, keys, section, ent, data = [], [], None, None, []
    scale = 1.0
    header_var = None

    def flush():
        if ent is None:
            return
        g = {}
        for c, v in data:
            g.setdefault(c, []).append(v)

        def f(c, i=0, d=0.0):
            try:
                return float(g[c][i])
            except (KeyError, IndexError, ValueError):
                return d

        if ent == "LINE":
            polys.append([(f(10), f(20)), (f(11), f(21))])
            keys.extend(polys[-1])
        elif ent == "ARC":
            polys.append(_arc(f(10), f(20), f(40), f(50), f(51)))
            keys.extend([polys[-1][0], polys[-1][-1]])
        elif ent == "CIRCLE":
            polys.append(_arc(f(10), f(20), f(40), 0.0, 360.0))
        elif ent == "LWPOLYLINE":
            pts, bulges = [], []
            for c, v in data:
                if c == 10:
                    pts.append([float(v), 0.0])
                    bulges.append(0.0)
                elif c == 20 and pts:
                    pts[-1][1] = float(v)
                elif c == 42 and bulges:
                    bulges[-1] = float(v)
            closed = int(f(70)) & 1
            keys.extend(tuple(p) for p in pts)
            if pts:
                out = [tuple(pts[0])]
                seq = list(range(len(pts))) + ([0] if closed else [])
                for a, b in zip(seq[:-1], seq[1:]):
                    out += _bulge_points(out[-1], tuple(pts[b]), bulges[a])
                polys.append(out)
        elif ent == "SPLINE":
            fit = list(zip(g.get(11, []), g.get(21, [])))
            ctrl = list(zip(g.get(10, []), g.get(20, [])))
            pts = [(float(x), float(y)) for x, y in (fit or ctrl)]
            if len(pts) >= 2:
                polys.append(pts)   # Kontrollpunkte liegen außerhalb der Kurve -> Hülle eher etwas größer (sicher)

    poly_open = None
    for code, value in _dxf_pairs(path):
        if code == 0:
            if ent == "VERTEX" and poly_open is not None:
                g = dict(data)
                try:
                    p = (float(g.get(10, 0)), float(g.get(20, 0)))
                    b = float(g.get(42, 0) or 0)
                except ValueError:
                    p, b = None, 0
                if p is not None:
                    keys.append(p)
                    if poly_open["pts"]:
                        poly_open["pts"] += _bulge_points(poly_open["pts"][-1], p, poly_open["bulge"])
                    else:
                        poly_open["pts"].append(p)
                    poly_open["bulge"] = b
            elif ent not in (None, "POLYLINE", "VERTEX", "SEQEND") and section == "ENTITIES":
                flush()
            if value == "SECTION":
                section = "?"
            elif value == "ENDSEC":
                section = None
            elif value == "SEQEND" and poly_open is not None:
                if poly_open["closed"] and len(poly_open["pts"]) > 1:
                    poly_open["pts"] += _bulge_points(poly_open["pts"][-1], poly_open["pts"][0], poly_open["bulge"])
                polys.append(poly_open["pts"])
                poly_open = None
            ent, data = (value if section == "ENTITIES" else None), []
            continue
        if section == "?" and code == 2:
            section = value
            continue
        if section == "HEADER":
            if code == 9:
                header_var = value
            elif header_var == "$INSUNITS" and code == 70:
                scale = {1: 25.4, 2: 304.8, 4: 1.0, 5: 10.0, 6: 1000.0}.get(int(value), 1.0)
            continue
        if ent == "POLYLINE" and code == 70:
            poly_open = {"pts": [], "bulge": 0.0, "closed": bool(int(value) & 1)}
        if ent is not None:
            data.append((code, value))
    if ent not in (None, "POLYLINE", "VERTEX", "SEQEND"):
        flush()
    if scale != 1.0:
        polys = [[(x * scale, y * scale) for x, y in p] for p in polys]
        keys = [(x * scale, y * scale) for x, y in keys]
    polys = [p for p in polys if len(p) >= 2]
    if not polys:
        raise HolderImportError(_t("Keine Kanten in der DXF gefunden (Linien, Bögen, Polylinien)"))
    return polys, keys


# ============================================================================ Hülle
@dataclass
class Envelope:
    """Hüllkontur entlang der Achse: ``r[i]`` = größter Radius in Stufe ``a0 + i·BIN``."""

    a0: float
    r: np.ndarray
    source: str = ""
    axis: str = ""
    radii: list = field(default_factory=list)   # exakte Zylinderradien (STEP) zum Einrasten
    warnings: list = field(default_factory=list)
    features: np.ndarray | None = None          # Achspositionen von Ecken (Segmentgrenzen einrasten)

    @property
    def length(self) -> float:
        return len(self.r) * BIN

    def spindle_at_start(self) -> bool:
        """Liegt die Schnittstelle (größter Durchmesser, der Flansch) näher am Anfang?"""
        valid = np.flatnonzero(self.r > 0)
        if not len(valid):
            return True
        i = int(np.argmax(self.r))
        return (i - valid[0]) <= (valid[-1] - i)

    def oriented(self, flip: bool | None = None):
        """Hülle von der Schnittstelle (oben) zur Werkzeugseite (unten) -> (r, Achsposition der ersten
        Stufe, Richtung ±1)."""
        start = self.spindle_at_start()
        if flip:
            start = not start
        n = len(self.r)
        if start:
            r, p0, sign = self.r, self.a0, 1.0
        else:
            r, p0, sign = self.r[::-1], self.a0 + n * BIN, -1.0
        nz = np.flatnonzero(r > 0)
        if not len(nz):
            return r[:0], p0, sign
        return r[nz[0]:nz[-1] + 1], p0 + sign * nz[0] * BIN, sign

    def taper_cut(self, r: np.ndarray) -> int:
        """Stufe, ab der der Flansch beginnt: Kegel/Schaft oberhalb davon steckt in der Spindel."""
        if not len(r):
            return 0
        rmax = float(r.max())
        return int(np.argmax(r >= 0.97 * rmax))

    def segments(self, flip: bool | None = None, cut_taper: bool = True, offset: float = 0.0,
                 tol: float = 0.05, min_h: float = 0.3) -> tuple[list[dict], float]:
        """-> (Segmente von oben nach unten, Abstand oben ``GAP``). ``offset``: Bezugslinie so viele mm
        über dem Halteranfang bzw. der Flanschoberkante. Segmente kürzer als ``min_h`` werden dem
        Nachbarn zugeschlagen."""
        r, p0, sign = self.oriented(flip)
        if cut_taper and len(r):
            k = self.taper_cut(r)
            r, p0 = r[k:], p0 + sign * k * BIN
        if not len(r):
            return [], 0.0
        r = self._snap(r)
        pts = _simplify(r, tol)
        # Grenzen als Achspositionen, an Ecken der Vorlage einrasten
        pos = [p0 + sign * i * BIN for i, _ in pts]
        if self.features is not None and len(self.features):
            f = self.features
            for k in range(len(pos)):
                j = int(np.argmin(np.abs(f - pos[k])))
                if abs(f[j] - pos[k]) <= 1.5 * BIN:
                    pos[k] = float(f[j])
        z = [abs(p - pos[0]) for p in pos]
        segs = []
        for k in range(len(pts) - 1):
            h = z[k + 1] - z[k]
            if h <= 1e-6:
                continue
            r0, r1 = pts[k][1], pts[k + 1][1]
            steep = abs(r1 - r0) > 2 * h       # senkrechte Stufe (Sprung innerhalb einer Stufe)
            if (steep or h < min_h) and segs:
                segs[-1]["H"] = round(segs[-1]["H"] + h, 3)
                continue
            seg = {"D": round(2 * float(r0), 3), "H": round(float(h), 3)}  # float(): keine numpy-Typen in JSON
            if not steep and abs(r1 - r0) > tol:
                seg["D2"] = round(2 * float(r1), 3)
            segs.append(seg)
        segs = [{k: round(float(v), 3) for k, v in sg.items()} for sg in _merge_collinear(segs, tol)]
        return segs, float(max(offset, 0.0))

    def _snap(self, r):
        if not self.radii:
            return r
        out = r.copy()
        for rad in self.radii:
            # Netze (STL, tesselierte STEP) liegen innen am Kreis: Sehnenfehler bis ~1 % zulassen
            m = (out <= rad + 0.06) & (out >= rad - max(0.06, 0.01 * rad))
            out[m] = rad
        return out


def _merge_collinear(segs: list[dict], tol: float) -> list[dict]:
    """Aufeinanderfolgende Segmente mit (fast) gleicher Steigung zu einem zusammenfassen."""
    out = []
    for s in segs:
        if out:
            p = out[-1]
            pd0, pd1 = p["D"], p.get("D2", p["D"])
            sd0, sd1 = s["D"], s.get("D2", s["D"])
            if abs(pd1 - sd0) <= 2 * tol:
                k1, k2 = (pd1 - pd0) / p["H"], (sd1 - sd0) / s["H"]
                # Stufen-Abtastung verschiebt Kegelenden um bis zu eine Stufe -> etwas Spiel je Steigung
                if abs(k1 - k2) * min(p["H"], s["H"]) <= 2 * tol + 2 * BIN * max(abs(k1), abs(k2)):
                    h = round(p["H"] + s["H"], 3)
                    end = pd0 + k1 * h if p["H"] >= s["H"] else sd1 - k2 * h
                    p["H"] = h
                    if abs(end - pd0) > 2 * tol:
                        p["D2"] = round(end, 3)
                    else:
                        p.pop("D2", None)
                    continue
        out.append(dict(s))
    return out


def _simplify(r: np.ndarray, tol: float) -> list[tuple[int, float]]:
    """Douglas-Peucker auf der Hülle (Stufenindex, Radius); Endpunkt = Ende der letzten Stufe."""
    n = len(r)
    xs = np.arange(n + 1, dtype=float)
    ys = np.append(r, r[-1]).astype(float)
    keep = np.zeros(n + 1, bool)
    keep[0] = keep[-1] = True
    stack = [(0, n)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        x, y = xs[a + 1:b], ys[a + 1:b]
        t = (x - xs[a]) / (xs[b] - xs[a])
        d = np.abs(y - (ys[a] + t * (ys[b] - ys[a])))
        k = int(np.argmax(d))
        if d[k] > tol:
            m = a + 1 + k
            keep[m] = True
            stack += [(a, m), (m, b)]
    # Stufen (Sprung innerhalb einer Stufe) als waagrechte + senkrechte Kante behalten
    idx = np.flatnonzero(keep)
    out = []
    for i in idx:
        out.append((int(i), float(ys[i])))
    return out


def envelope_from_points(a: np.ndarray, rad: np.ndarray, source="", axis="") -> Envelope:
    """Punkte (Achsposition, Radius) -> Hülle (größter Radius je Stufe)."""
    if not len(a):
        raise HolderImportError(_t("Keine Geometrie gefunden"))
    a0 = float(a.min())
    idx = np.floor((a - a0) / BIN).astype(np.int64)
    r = np.zeros(int(idx.max()) + 1)
    np.maximum.at(r, idx, rad)
    return Envelope(a0, r, source, axis)


def _densify(p0: np.ndarray, p1: np.ndarray, step: float) -> np.ndarray:
    """Punkte entlang der Strecken p0[i]→p1[i] im Abstand ≤ step (alle Strecken zusammen)."""
    L = np.linalg.norm(p1 - p0, axis=1)
    n = np.maximum(1, np.ceil(L / step).astype(np.int64))
    rep = np.repeat(np.arange(len(p0)), n + 1)
    t = np.concatenate([np.linspace(0, 1, k + 1) for k in n]) if len(n) < 20000 else \
        np.concatenate([np.arange(k + 1) / k for k in n])
    return p0[rep] + (p1[rep] - p0[rep]) * t[:, None]


def envelope_2d(polys, axis: str = "auto", center: float | None = None, source="", keys=None) -> Envelope:
    """Hülle aus 2D-Linienzügen. ``axis``: Richtung der Halterachse in der Zeichnung (``x``/``y``/``auto``),
    ``center``: Lage der Achse quer dazu (``None`` = Mittellinie suchen bzw. Mitte)."""
    segs0, segs1 = [], []
    for p in polys:
        q = np.asarray(p, dtype=float)
        segs0.append(q[:-1])
        segs1.append(q[1:])
    p0, p1 = np.vstack(segs0), np.vstack(segs1)
    allp = np.vstack([p0, p1])
    lo, hi = allp.min(axis=0), allp.max(axis=0)
    if axis == "auto":
        axis = "y" if (hi[1] - lo[1]) >= (hi[0] - lo[0]) else "x"
    ai, ri = (1, 0) if axis == "y" else (0, 1)
    warnings = []
    if center is None:
        center = _find_centerline(p0, p1, ai, ri, lo, hi)
        if center is None:
            if abs(lo[ri]) < 1e-6 or abs(hi[ri]) < 1e-6:
                center = 0.0                     # Halbschnitt auf der Achse gezeichnet
            else:
                center = (lo[ri] + hi[ri]) / 2
                warnings.append(_t("Keine Mittellinie gefunden – Achse in der Mitte der Zeichnung angenommen"))
    pts = _densify(p0, p1, BIN / 2)
    env = envelope_from_points(pts[:, ai], np.abs(pts[:, ri] - center), source, axis)
    env.warnings = warnings
    if keys:
        env.features = np.unique(np.round(np.asarray(keys, dtype=float)[:, ai], 4))
    return env


def _find_centerline(p0, p1, ai, ri, lo, hi):
    """Lange Linie parallel zur Achse (≥ 80 % der Länge) = Mittellinie."""
    d = p1 - p0
    length = np.abs(d[:, ai])
    par = (np.abs(d[:, ri]) < 1e-6) & (length >= 0.8 * (hi[ai] - lo[ai]))
    if not par.any():
        return None
    cands = np.unique(np.round(p0[par, ri], 4))
    mid = (lo[ri] + hi[ri]) / 2
    return float(cands[np.argmin(np.abs(cands - mid))])


def envelope_mesh(V: np.ndarray, T: np.ndarray, axis: str = "auto", source="", radii=()) -> Envelope:
    """Hülle aus einem Dreiecksnetz. ``axis``: ``x``/``y``/``z`` oder ``auto`` (die Achse, quer zu der das
    Modell rund ist)."""
    V = np.asarray(V, dtype=float)
    lo, hi = V.min(axis=0), V.max(axis=0)
    ext = hi - lo
    if axis == "auto":
        best, ai = None, 2
        for k in range(3):
            o = [i for i in range(3) if i != k]
            sym = abs(ext[o[0]] - ext[o[1]]) / max(ext[o[0]], ext[o[1]], 1e-9)
            score = (round(sym, 2), -ext[k])
            if best is None or score < best:
                best, ai = score, k
        axis = "xyz"[ai]
    ai = "xyz".index(axis)
    o = [i for i in range(3) if i != ai]
    c = (lo + hi) / 2
    E = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    pts = _densify(V[E[:, 0]], V[E[:, 1]], BIN)
    rad = np.hypot(pts[:, o[0]] - c[o[0]], pts[:, o[1]] - c[o[1]])
    env = envelope_from_points(pts[:, ai], rad, source, axis)
    env.radii = sorted(set(round(float(r), 4) for r in radii))
    env.features = np.unique(np.round(V[:, ai], 3))
    sym = abs(ext[o[0]] - ext[o[1]]) / max(ext[o[0]], ext[o[1]], 1e-9)
    if sym > 0.05:
        env.warnings.append(_t("Modell ist quer zur Achse nicht rund – bitte Achse prüfen"))
    return env


# ============================================================================ Dateien
SUFFIXES = (".dxf", ".step", ".stp", ".iges", ".igs", ".stl", ".3mf")


def load(path: str, axis: str = "auto") -> Envelope:
    ext = os.path.splitext(path)[1].lower()
    name = os.path.basename(path)
    if ext == ".dxf":
        polys, keys = read_dxf_ex(path)
        return envelope_2d(polys, axis if axis in ("x", "y") else "auto", source=f"dxf:{name}", keys=keys)
    if ext == ".stl":
        from .sim.dexel import load_stl

        tris = load_stl(path)
        V = tris.reshape(-1, 3)
        T = np.arange(len(V)).reshape(-1, 3)
        return envelope_mesh(V, T, axis, source=f"stl:{name}")
    if ext in (".step", ".stp", ".iges", ".igs", ".3mf"):
        from .cad import solidcraft

        m = solidcraft.load(path)   # STEP/IGES über SolidCraft (Einstellungen -> CAD)
        radii = []
        for faces in (m.exact or {}).values():
            for fd in faces:
                cyl = fd.get("cylinder") if isinstance(fd, dict) else None
                if cyl and cyl.get("radius"):
                    radii.append(float(cyl["radius"]))
        return envelope_mesh(m.V0, m.T, axis, source=f"{os.path.splitext(name)[1].lstrip('.').lower()}:{name}", radii=radii)
    raise HolderImportError(_t("Unbekanntes Dateiformat: {0}").format(name))
