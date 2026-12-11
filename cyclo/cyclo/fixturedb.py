"""Spannmittel-Datenbank: Schraubstöcke (Grundkörper + Backensätze) und feste Vorrichtungen.

Bezugssystem jedes Spannmittels („Spannmittel-System“):
  Ursprung = Spannfläche des festen Backens, Mitte über die Breite, Auflage (Unterkante der Backen),
  +Y = Richtung, in die der lose Backen aufgeht, +Z = oben.
Der lose Backen ist geschlossen gespeichert (Spannfläche bei Y = 0) und wird um die Öffnung verschoben.
Vorrichtungen ohne losen Backen: Ursprung frei (Auflagefläche des Werkstücks).

Aufspannung (``SETUP``): welches Spannmittel mit welchem Backensatz wo auf dem Tisch steht –
Ursprung in Maschinenkoordinaten wie ein Bezugspunkt (X, Y, Z der Werkzeugspitze), Drehung um Z.
"""

from __future__ import annotations

import copy
import json
import math
import os
from dataclasses import dataclass

import numpy as np

from .i18n import N_


KINDS = {"vise": N_("Schraubstock"), "fixed": N_("Vorrichtung / Pratzen (fest)")}


class FixtureDBError(Exception):
    pass


def _tris_out(t) -> list:
    return np.round(np.asarray(t, float), 4).reshape(-1, 9).tolist()


def _tris_in(v) -> np.ndarray:
    return np.asarray(v or [], float).reshape(-1, 3, 3)


def bbox(t: np.ndarray):
    v = np.asarray(t, float).reshape(-1, 3)
    return (v.min(axis=0), v.max(axis=0)) if len(v) else (np.zeros(3), np.zeros(3))


class FixtureDB:
    def __init__(self, path: str | None):
        self.path = path
        self.fixtures: dict[str, dict] = {}
        self.setup: dict = {}

    @classmethod
    def open(cls, path):
        db = cls(path)
        if path and os.path.exists(path):
            db.load()
        return db

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as ex:
            raise FixtureDBError(str(ex))
        self.fixtures = {f["ID"]: f for f in data.get("fixtures", []) if f.get("ID")}
        self.setup = dict(data.get("setup") or {})

    def save(self):
        if not self.path:
            return
        data = {"version": 1, "fixtures": [self.fixtures[k] for k in sorted(self.fixtures, key=_idkey)],
                "setup": self.setup}
        tmp = self.path + ".tmp"
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        if os.path.exists(self.path):
            try:
                os.replace(self.path, self.path + ".bak")
            except OSError:
                pass
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, self.path)

    # ---------------------------------------------------------------- Spannmittel
    def new_id(self, prefix="S"):
        n = 1
        while f"{prefix}{n}" in self.fixtures:
            n += 1
        return f"{prefix}{n}"

    def add(self, fx: dict) -> dict:
        fx = copy.deepcopy(fx)
        if not fx.get("ID") or fx["ID"] in self.fixtures:
            fx["ID"] = self.new_id()
        fx.setdefault("NAME", fx["ID"])
        fx.setdefault("KIND", "vise")
        fx.setdefault("JAWSETS", [])
        self.fixtures[fx["ID"]] = fx
        return fx

    def label(self, fid) -> str:
        f = self.fixtures.get(fid)
        return f"{fid}  {f.get('NAME', '')}" if f else str(fid)

    @staticmethod
    def jawset(fx: dict, jid=None) -> dict | None:
        sets = fx.get("JAWSETS") or []
        if jid:
            for j in sets:
                if j.get("ID") == jid:
                    return j
        return sets[0] if sets else None

    @staticmethod
    def add_jawset(fx: dict, name, fixed, loose, step=0.0) -> dict:
        n = 1
        ids = {j.get("ID") for j in fx.setdefault("JAWSETS", [])}
        while f"B{n}" in ids:
            n += 1
        j = {"ID": f"B{n}", "NAME": name, "FIXED": _tris_out(fixed) if fixed is not None else [],
             "LOOSE": _tris_out(loose) if loose is not None else [], "STEP": float(step)}
        fx["JAWSETS"].append(j)
        return j


def _idkey(k):
    return (len(k), k)


def new_fixture(name, kind, base, max_open=0.0) -> dict:
    return {"ID": "", "NAME": name, "KIND": kind, "BASE": _tris_out(base), "MAX_OPEN": float(max_open),
            "JAWSETS": []}


# ============================================================================ Aufspannung
@dataclass
class Placement:
    """Aufgespanntes Spannmittel: Körper im Spannmittel-System und Lage auf dem Tisch."""

    name: str
    bodies: list            # [(Name, Teil "base"|"fixed"|"loose", Dreiecke im Spannmittel-System)]
    origin: tuple           # Ursprung in Maschinenkoordinaten (Werkzeugspitze, X=Y=0-Tischlage)
    rot: float              # Drehung um Z (Grad)
    support: float          # Unterlage/Spannstufe: Werkstückunterkante über der Auflage
    max_open: float
    vise: bool

    def R(self):
        a = math.radians(self.rot)
        return np.array([[math.cos(a), -math.sin(a), 0.0], [math.sin(a), math.cos(a), 0.0], [0.0, 0.0, 1.0]])

    def opening_for(self, stock) -> float:
        """Öffnung = Ausdehnung des Rohteils in Öffnungsrichtung (Rohteilachsen wie Maschine)."""
        if not self.vise or not stock or "min" not in stock:
            return 0.0
        dx = stock["max"][0] - stock["min"][0]
        dy = stock["max"][1] - stock["min"][1]
        a = math.radians(self.rot)
        return abs(dy * math.cos(a)) + abs(dx * math.sin(a))

    def stock_datum(self, stock) -> tuple:
        """Bezugspunkt (Maschinenkoordinaten), wenn das Rohteil am festen Backen anliegt, mittig über
        die Backenbreite und auf der Unterlage."""
        o = np.asarray(self.origin, float)
        if not stock or "min" not in stock:
            return tuple(o)
        mn, mx = np.asarray(stock["min"], float), np.asarray(stock["max"], float)
        w = self.opening_for(stock) if self.vise else 0.0
        c_f = np.array([0.0, w / 2, self.support])
        c_m = o + self.R() @ c_f
        cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
        if not self.vise:
            cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
        return (float(c_m[0] - cx), float(c_m[1] - cy), float(c_m[2] - mn[2]))

    def table_tris(self, stock=None) -> list[tuple[str, np.ndarray]]:
        """Körper in Tischkoordinaten (Glied „x“: Maschinenkoordinaten bei X = Y = 0)."""
        R, o = self.R(), np.asarray(self.origin, float)
        w = min(self.opening_for(stock), self.max_open) if self.max_open > 0 else self.opening_for(stock)
        out = []
        for name, part, t in self.bodies:
            t = np.asarray(t, float)
            if part == "loose":
                t = t + np.array([0.0, w, 0.0])
            out.append((name, t @ R.T + o))
        return out

    def warnings(self, stock) -> list[str]:
        from .i18n import _t

        out = []
        if self.vise and stock and "min" in stock:
            w = self.opening_for(stock)
            if self.max_open > 0 and w > self.max_open + 1e-6:
                out.append(_t("Rohteil ({0:.1f} mm) breiter als die Öffnung des Spannmittels ({1:.1f} mm)")
                           .format(w, self.max_open))
        return out


def default_rot(fx: dict | None) -> float:
    """Drehung um Z, mit der das Spannmittel standardmäßig steht (Eintrag ROT_DEFAULT, sonst 0)."""
    try:
        return float((fx or {}).get("ROT_DEFAULT") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def default_origin(m, fx: dict, js: dict | None, rot: float = 0.0):
    """Ohne eingemessene Lage: Spannmittel mittig auf dem Tisch (auch gedreht), Grundkörper auf der Tischfläche."""
    base = _tris_in(fx.get("BASE"))
    lo, hi = bbox(base) if len(base) else (np.zeros(3), np.zeros(3))
    tx, ty = getattr(m, "table_center", (0.0, 0.0))
    cy = (lo[1] + hi[1]) / 2 if len(base) else 0.0
    cx = (lo[0] + hi[0]) / 2 if len(base) else 0.0
    a = math.radians(rot)
    rx, ry = cx * math.cos(a) - cy * math.sin(a), cx * math.sin(a) + cy * math.cos(a)
    return (tx - rx, ty - ry, m.table_top - (lo[2] if len(base) else 0.0))


def placement(db: FixtureDB, m) -> Placement | None:
    """Aktive Aufspannung aus der Datenbank (oder None)."""
    s = db.setup or {}
    fx = db.fixtures.get(s.get("FIXTURE"))
    if fx is None or m is None:
        return None
    js = FixtureDB.jawset(fx, s.get("JAWSET"))
    bodies = []
    if fx.get("BASE"):
        bodies.append((fx.get("NAME", ""), "base", _tris_in(fx["BASE"])))
    if js:
        if js.get("FIXED"):
            bodies.append((js.get("NAME", "") + " fest", "fixed", _tris_in(js["FIXED"])))
        if js.get("LOOSE"):
            bodies.append((js.get("NAME", "") + " los", "loose", _tris_in(js["LOOSE"])))
    rot = float(s["ROT"]) if s.get("ROT") is not None else default_rot(fx)
    org = s.get("ORIGIN")
    if not org or len(org) != 3:
        org = default_origin(m, fx, js, rot)
    support = s.get("SUPPORT")
    if support is None:
        support = float((js or {}).get("STEP") or 0.0)
    return Placement(fx.get("NAME", ""), bodies, tuple(float(v) for v in org), rot,
                     float(support), float(fx.get("MAX_OPEN") or 0.0),
                     fx.get("KIND", "vise") == "vise" and bool(js and js.get("LOOSE")))
