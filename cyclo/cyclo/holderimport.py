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


ISO_DXF_LAYERS = ("NOCUT", "CUT")   # ISO 13399-70: Kontur nicht schneidender / schneidender Teil (Halbschnitt)


def read_dxf_ex(path, info: dict | None = None):
    """-> (Linienzüge, Eckpunkte). Eckpunkte = Anfangs-/Endpunkte und Polylinien-Ecken (ohne die
    Abtastpunkte der Bögen) – an ihnen werden die Segmentgrenzen ausgerichtet.

    Zeichnung nach ISO 13399-70 (Ebenen NOCUT/CUT): nur diese Ebenen – der Halbschnitt des Halters,
    Ursprung = Bezugsebene der Schnittstelle (Messpunkt der Werkzeuglänge). ``info["iso13399"]`` wird
    dann gesetzt."""
    polys, keys, section, ent, data = [], [], None, None, []
    play, klay = [], []   # Ebene je Linienzug / Eckpunkt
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

        n0, k0 = len(polys), len(keys)
        _flush_entity(g, f)
        lay = str((g.get(8) or [""])[0]).strip().upper()
        play.extend([lay] * (len(polys) - n0))
        klay.extend([lay] * (len(keys) - k0))

    def _flush_entity(g, f):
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
                play.append(poly_open["layer"])
                klay.extend([poly_open["layer"]] * (len(keys) - len(klay)))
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
            lay = next((str(v).strip().upper() for c, v in data if c == 8), "")
            poly_open = {"pts": [], "bulge": 0.0, "closed": bool(int(value) & 1), "layer": lay}
        if ent is not None:
            data.append((code, value))
    if ent not in (None, "POLYLINE", "VERTEX", "SEQEND"):
        flush()
    if scale != 1.0:
        polys = [[(x * scale, y * scale) for x, y in p] for p in polys]
        keys = [(x * scale, y * scale) for x, y in keys]
    klay += [""] * (len(keys) - len(klay))
    if any(lay in ISO_DXF_LAYERS for lay in play):
        polys = [p for p, lay in zip(polys, play) if lay in ISO_DXF_LAYERS]
        keys = [k for k, lay in zip(keys, klay) if lay in ISO_DXF_LAYERS]
        if info is not None:
            info["iso13399"] = True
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
    # Bezugsebene aus der Datei (ISO 13399: MCS) – Achsposition und Richtung zum Werkzeug (±1).
    # Dann sind Lage und Richtung bekannt: kein Umdrehen, kein Kegelabschneiden nötig.
    gauge: float | None = None
    down: float = 1.0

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

    def from_gauge(self):
        """Hülle ab der Bezugsebene Richtung Werkzeug (mit führenden Nullen = Luft) -> (r, Richtung)."""
        n = len(self.r)
        ig = int(round((self.gauge - self.a0) / BIN))
        if self.down > 0:
            r = self.r[max(ig, 0):]
            lead = max(-ig, 0)
        else:
            r = self.r[:max(min(ig, n), 0)][::-1]
            lead = max(ig - n, 0)
        return np.concatenate([np.zeros(lead), r]), self.down

    def oriented(self, flip: bool | None = None):
        """Hülle von der Schnittstelle (oben) zur Werkzeugseite (unten) -> (r, Achsposition der ersten
        Stufe, Richtung ±1)."""
        if self.gauge is not None and not flip:
            r, sign = self.from_gauge()
            nz = np.flatnonzero(r > 0)
            if not len(nz):
                return r[:0], self.gauge, sign
            return r[nz[0]:nz[-1] + 1], self.gauge + sign * nz[0] * BIN, sign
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
                 tol: float = 0.05, min_h: float = 0.3, skip: float = 0.0,
                 fill: float = 0.0, merge_d: float = 0.0) -> tuple[list[dict], float]:
        """-> (Segmente von oben nach unten, Abstand oben ``GAP``). ``offset``: Bezugslinie so viele mm
        über dem Halteranfang bzw. der Flanschoberkante. Segmente kürzer als ``min_h`` werden dem
        Nachbarn zugeschlagen. ``skip``: so viele mm oben weglassen (deckt eine Schnittstellen-Vorlage ab)
        – mit Bezugsebene ab dieser, sonst ab der Flanschoberkante.

        Mit Bezugsebene aus der Datei (``gauge``) ergibt sich ``GAP`` aus der Datei, ``offset`` und
        ``cut_taper`` entfallen. ``fill``: Einstiche/Nuten bis zu dieser Breite (mm) zufüllen – z. B. die
        Greifernut im Flansch; für die Kollision zählt nur die Hülle. ``merge_d``: benachbarte Segmente,
        deren Durchmesser höchstens so weit auseinander liegen, zu einem Zylinder (größter Ø) zusammenfassen."""
        known = self.gauge is not None and not flip
        if known:
            r, sign = self.from_gauge()
            p0 = self.gauge
        else:
            r, p0, sign = self.oriented(flip)
            if cut_taper and len(r):
                k = self.taper_cut(r)
                r, p0 = r[k:], p0 + sign * k * BIN
        if fill > 0 and len(r):
            r = _close(r, int(round(fill / BIN)))
        if skip > 0:
            k = min(int(round(skip / BIN)), len(r))
            r, p0 = r[k:], p0 + sign * k * BIN
            if not known:
                offset = 0.0
        if known or skip > 0:
            nz = np.flatnonzero(r > 1e-9)
            if not len(nz):
                return [], 0.0
            lead = int(nz[0])
            r, p0 = r[lead:nz[-1] + 1], p0 + sign * lead * BIN
            offset = (offset if not known else 0.0) + lead * BIN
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
        segs = _merge_close(_merge_collinear(segs, tol), max(merge_d, 0.0))
        segs = [{k: round(float(v), 3) for k, v in sg.items()} for sg in segs]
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


def _close(r: np.ndarray, k: int) -> np.ndarray:
    """Morphologisches Schließen: Täler schmaler als k Stufen füllen, Absätze bleiben."""
    if k < 2 or len(r) < 3:
        return r
    from numpy.lib.stride_tricks import sliding_window_view as win

    h = k // 2
    pad = np.pad(r, h)                       # außerhalb des Halters: Radius 0
    dil = win(pad, 2 * h + 1).max(axis=1)
    pad = np.pad(dil, h)
    out = win(pad, 2 * h + 1).min(axis=1)
    return np.maximum(out, r)


def _merge_close(segs: list[dict], dd: float) -> list[dict]:
    """Läufe von Segmenten mit fast gleichem Durchmesser (Fasen, kleine Absätze) -> ein Zylinder mit dem
    größten Durchmesser (sicher für die Kollision)."""
    if dd <= 0:
        return segs
    out, run = [], []

    def flush():
        if not run:
            return
        if len(run) == 1:
            out.append(run[0])
        else:
            ds = [v for sg in run for v in (sg["D"], sg.get("D2", sg["D"]))]
            out.append({"D": max(ds), "H": sum(sg["H"] for sg in run)})
        run.clear()

    for sg in segs:
        ds = [sg["D"], sg.get("D2", sg["D"])]
        if run:
            allds = [v for x in run for v in (x["D"], x.get("D2", x["D"]))] + ds
            if max(allds) - min(allds) > dd:
                flush()
        run.append(sg)
    flush()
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


# ============================================================================ STEP ohne CAD-Kern
def _step_entities(path):
    """STEP-Datei -> {id: (TYP, Argumente)}; einfache Instanzen, komplexe ``(A()B())`` werden übersprungen."""
    import re

    with open(path, "r", errors="replace") as fh:
        text = fh.read()
    i = text.find("DATA;")
    if i < 0:
        raise HolderImportError(_t("Keine STEP-Datei (DATA fehlt)"))
    text = text[i + 5:]
    ents = {}
    for m in re.finditer(r"#(\d+)\s*=\s*([A-Z0-9_]+)\s*\((.*?)\)\s*;(?=\s*(?:#|ENDSEC))", text, re.S):
        ents[int(m.group(1))] = (m.group(2), m.group(3))
    return ents


def _step_args(s: str):
    """Argumentliste einer STEP-Instanz -> Python (Listen, Zahlen, '#n' als int-Verweis ('ref', n), Strings)."""
    pos = 0
    n = len(s)

    def val():
        nonlocal pos
        while pos < n and s[pos] in " \r\n\t":
            pos += 1
        c = s[pos]
        if c == "(":
            pos += 1
            out = []
            while True:
                while pos < n and s[pos] in " \r\n\t,":
                    pos += 1
                if s[pos] == ")":
                    pos += 1
                    return out
                out.append(val())
        if c == "'":
            j = pos + 1
            while j < n:
                if s[j] == "'" and (j + 1 >= n or s[j + 1] != "'"):
                    break
                j += 2 if s[j] == "'" else 1
            v = s[pos + 1:j]
            pos = j + 1
            return v
        if c == "#":
            j = pos + 1
            while j < n and s[j].isdigit():
                j += 1
            v = ("ref", int(s[pos + 1:j]))
            pos = j
            return v
        j = pos
        depth = 0
        while j < n and (depth or s[j] not in ",)"):
            if s[j] == "(":
                depth += 1
            elif s[j] == ")":
                depth -= 1
            j += 1
        tok = s[pos:j].strip()
        pos = j
        if "(" in tok:   # typisierter Wert, z. B. LENGTH_MEASURE(2.)
            inner = tok[tok.index("(") + 1:tok.rindex(")")]
            try:
                return float(inner)
            except ValueError:
                return tok
        try:
            return float(tok)
        except ValueError:
            return tok

    out = []
    while pos < n:
        while pos < n and s[pos] in " \r\n\t,":
            pos += 1
        if pos >= n:
            break
        out.append(val())
    return out


def _bspline(deg, ctrl, mults, knots, n=40):
    """B-Spline (nicht rational) an n Stellen auswerten (de Boor)."""
    kv = np.repeat(np.asarray(knots, float), np.asarray(mults, int))
    P = np.asarray(ctrl, float)
    p = int(deg)
    if len(kv) != len(P) + p + 1:
        return P   # unerwartet: Kontrollpolygon (liegt außen -> sicher)
    out = []
    for u in np.linspace(kv[p], kv[len(P)], n):
        k = min(max(int(np.searchsorted(kv, u, side="right")) - 1, p), len(P) - 1)
        d = [P[j + k - p].copy() for j in range(p + 1)]
        for r in range(1, p + 1):
            for j in range(p, r - 1, -1):
                i = j + k - p
                den = kv[i + p - r + 1] - kv[i]
                a = 0.0 if den == 0 else (u - kv[i]) / den
                d[j] = (1 - a) * d[j - 1] + a * d[j]
        out.append(d[p])
    return np.asarray(out)


class StepReader:
    """Kleiner STEP-Leser (AP203/214, ohne CAD-Kern): Punkte, Platzierungen und Kanten als Linienzüge."""

    def __init__(self, path):
        self.raw = _step_entities(path)
        self.cache = {}

    def get(self, i):
        if i not in self.cache:
            t, a = self.raw.get(i, ("", ""))
            self.cache[i] = (t, _step_args(a) if t else [])
        return self.cache[i]

    @staticmethod
    def ref(v):
        return v[1] if isinstance(v, tuple) and v and v[0] == "ref" else None

    def ids(self, typ):
        return [i for i, (t, _a) in self.raw.items() if t == typ]

    def point(self, i):
        t, a = self.get(i)
        if t == "VERTEX_POINT":
            return self.point(self.ref(a[1]))
        return np.asarray(a[1], float) if t == "CARTESIAN_POINT" else None

    def direction(self, i):
        t, a = self.get(i)
        v = np.asarray(a[1], float)
        return v / (np.linalg.norm(v) or 1.0)

    def placement(self, i):
        t, a = self.get(i)
        o = self.point(self.ref(a[1]))
        z = self.direction(self.ref(a[2])) if self.ref(a[2]) else np.array((0.0, 0.0, 1.0))
        x = self.direction(self.ref(a[3])) if len(a) > 3 and self.ref(a[3]) else None
        if x is None or abs(float(x @ z)) > 0.99:
            x = np.cross(z, (1.0, 0.0, 0.0) if abs(z[0]) < 0.9 else (0.0, 1.0, 0.0))
        x = x - (x @ z) * z
        return o, z, x / np.linalg.norm(x)

    def edge(self, i):
        """EDGE_CURVE -> (Punkte von Ecke 1 nach Ecke 2, Kreis (Mitte, Normale, Radius) oder None)."""
        _, args = self.get(i)
        p1, p2, cv = self.point(self.ref(args[1])), self.point(self.ref(args[2])), self.ref(args[3])
        same = str(args[4]).strip(".").upper() != "F" if len(args) > 4 else True
        ct, ca = self.get(cv)
        while ct in ("SURFACE_CURVE", "SEAM_CURVE", "TRIMMED_CURVE"):
            cv = self.ref(ca[1])
            ct, ca = self.get(cv)
        if p1 is None or p2 is None:
            return None, None
        if ct == "CIRCLE":
            o, z, x = self.placement(self.ref(ca[1]))
            rad = float(ca[2])
            y = np.cross(z, x)
            s0, s1 = (p1, p2) if same else (p2, p1)
            a0 = math.atan2(float((s0 - o) @ y), float((s0 - o) @ x))
            a1 = math.atan2(float((s1 - o) @ y), float((s1 - o) @ x))
            sweep = (a1 - a0) % (2 * math.pi)
            if sweep < 1e-9:
                sweep = 2 * math.pi
            ang = a0 + np.linspace(0, sweep, max(3, int(sweep / (math.pi / 32)) + 1))
            pts = o + rad * (np.cos(ang)[:, None] * x + np.sin(ang)[:, None] * y)
            return (pts if same else pts[::-1]), (o, z, rad)
        if ct == "B_SPLINE_CURVE_WITH_KNOTS":
            ctrl = [self.point(self.ref(v)) for v in ca[2]]
            if all(c is not None for c in ctrl):
                pts = _bspline(ca[1], ctrl, ca[6], ca[7])
                if not same:
                    pts = pts[::-1]
                if np.linalg.norm(pts[0] - p1) > np.linalg.norm(pts[-1] - p1):
                    pts = pts[::-1]
                return pts, None
        return np.array([p1, p2]), None   # LINE, sonstige: gerade zwischen den Ecken

    def places(self):
        out = {}
        for i in self.ids("AXIS2_PLACEMENT_3D"):
            nm = self.get(i)[1][0]
            if isinstance(nm, str) and nm.strip():
                try:
                    out[nm.strip().upper()] = self.placement(i)
                except Exception:
                    pass
        return out


def read_step_native(path):
    """Kanten eines STEP-Modells als 3D-Linienzüge, ohne CAD-Kern (für Halter: rotationssymmetrisch,
    die Kanten beschreiben die Kontur). -> (Linienzüge, Kreise [(Mitte, Normale, Radius)], Platzierungen
    {Name: (Ursprung, z, x)})."""
    rd = StepReader(path)
    polys, circles = [], []
    for i in rd.ids("EDGE_CURVE"):
        pts, circ = rd.edge(i)
        if pts is None:
            continue
        polys.append(pts)
        if circ is not None:
            circles.append(circ)
    if not polys:
        raise HolderImportError(_t("Keine Kanten im STEP-Modell gefunden"))
    return polys, circles, rd.places()


def envelope_step(path, source="") -> Envelope:
    """Hülle aus den Kanten eines STEP-Modells. ISO 13399 (Platzierung MCS): Bezugsebene und Richtung aus
    der Datei; sonst Achse = häufigste Kreisachse."""
    polys, circles, places = read_step_native(path)
    warnings = []
    if "MCS" in places:
        o, z, _x = places["MCS"]
        d = -z                                   # MCS-z zeigt zur Maschine, der Halter liegt entgegen
        iso = True
    else:
        iso = False
        if not circles:
            raise HolderImportError(_t("Keine Kreise im STEP-Modell – Achse nicht bestimmbar"))
        dirs = np.array([c[1] * (1 if c[1][np.argmax(np.abs(c[1]))] > 0 else -1) for c in circles])
        key = np.round(dirs, 3)
        vals, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
        best = int(np.argmax(cnt))
        d = dirs[inv.ravel() == best].mean(axis=0)
        d /= np.linalg.norm(d)
        cs = np.array([c[0] for k, c in enumerate(circles) if inv.ravel()[k] == best])
        o = cs.mean(axis=0)
        off = (cs - o) - np.outer((cs - o) @ d, d)
        if np.abs(off).max() > 0.05:
            warnings.append(_t("Kreise liegen nicht alle auf einer Achse – Modell ist nicht rotationssymmetrisch"))
    P = np.vstack([_densify(np.asarray(p[:-1], float), np.asarray(p[1:], float), BIN / 2) for p in polys
                   if len(p) >= 2])
    a = (P - o) @ d
    perp = (P - o) - np.outer(a, d)
    rad = np.linalg.norm(perp, axis=1)
    env = envelope_from_points(a, rad, source, "MCS" if iso else _t("Kreisachse"))
    # zwischen Kantenstationen ohne Kanten (Mantelflächen ohne Nahtkante): linear überbrücken
    r = env.r
    nz = np.flatnonzero(r > 0)
    if len(nz) > 1:
        gaps = np.setdiff1d(np.arange(nz[0], nz[-1] + 1), nz)
        if len(gaps):
            r[gaps] = np.interp(gaps, nz, r[nz])
    # Kanten sind exakt: kein Einrasten der Radien (das ist für Dreiecksnetze); Segmentgrenzen an den
    # Achspositionen der Kreise (Absätze, Fasen) ausrichten
    coax = [c for c in circles if np.linalg.norm(np.cross(c[1], d)) < 1e-3
            and np.linalg.norm((c[0] - o) - ((c[0] - o) @ d) * d) < 0.05]
    env.features = np.unique(np.round([float((c[0] - o) @ d) for c in coax], 4)) if coax else None
    env.warnings = warnings
    if iso:
        env.gauge, env.down = 0.0, 1.0
        env.warnings.append(_t("Modell nach ISO 13399: Bezugsebene aus der Datei (MCS)"))
    return env


def _set_gauge(env: Envelope, gauge: float):
    """Bezugsebene setzen; das Werkzeug liegt auf der Seite mit dem meisten Material."""
    ig = (gauge - env.a0) / BIN
    n = len(env.r)
    above = float(env.r[:max(min(int(ig), n), 0)].sum())
    below = float(env.r[max(min(int(ig), n), 0):].sum())
    env.gauge, env.down = float(gauge), (1.0 if below >= above else -1.0)


def load(path: str, axis: str = "auto") -> Envelope:
    ext = os.path.splitext(path)[1].lower()
    name = os.path.basename(path)
    if ext == ".dxf":
        info = {}
        polys, keys = read_dxf_ex(path, info)
        if info.get("iso13399"):
            # ISO 13399-70: Halbschnitt, Achse = x, Ursprung = Bezugsebene (Werkzeuglänge wird dort gemessen)
            env = envelope_2d(polys, axis if axis in ("x", "y") else "x", center=0.0, source=f"dxf:{name}",
                              keys=keys)
            _set_gauge(env, 0.0)
            env.warnings.append(_t("Zeichnung nach ISO 13399: Bezugsebene aus der Datei"))
            return env
        return envelope_2d(polys, axis if axis in ("x", "y") else "auto", source=f"dxf:{name}", keys=keys)
    if ext == ".stl":
        from .sim.dexel import load_stl

        tris = load_stl(path)
        V = tris.reshape(-1, 3)
        T = np.arange(len(V)).reshape(-1, 3)
        return envelope_mesh(V, T, axis, source=f"stl:{name}")
    if ext in (".step", ".stp"):
        # erst ohne CAD-Kern aus den Kanten (schnell, exakt, braucht kein SolidCraft)
        try:
            env = envelope_step(path, source=f"step:{name}")
            if axis in ("auto", "") or env.gauge is not None:
                return env
        except HolderImportError:
            pass
        except Exception:   # unerwarteter Aufbau der Datei -> über SolidCraft versuchen
            pass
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
