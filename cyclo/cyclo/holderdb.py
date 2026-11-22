"""Halterdatenbank: Werkzeughalter als drehsymmetrischer Stapel aus Zylindern und Kegeln.

Ein Halter wird von der **Bezugslinie** (dort, wo die Werkzeuglänge L gemessen wird) nach unten
beschrieben:

* **Schnittstelle** (SK40, HSK-A63 …): der immer gleiche Teil (Flansch, Bund) – aus einer Vorlage,
  die einmal am eigenen Halter geprüft und in der Datenbank gespeichert wird.
* **Abstand oben** ``GAP``: leerer Bereich zwischen Bezugslinie und Halter (z. B. wenn L an der
  Kegelmesslinie gemessen wird und der Flansch darunter beginnt).
* **Segmente**: darunter Stück für Stück Durchmesser ``D`` und Höhe ``H`` (Zylinder) bzw. ``D`` oben und
  ``D2`` unten (Kegel); ``D = 0`` ist eine Lücke.

Importe aus STEP/STL/DXF (``holderimport``) liefern ebenfalls solche Segmente.

Gespeichert als JSON (``[CYCLO] HOLDER_DB``, Vorgabe ``halter.json`` neben der Werkzeugdatenbank) mit
Sicherung ``.bak``. Werkzeuge verweisen über das Feld ``HOLDER`` auf die Halter-Kennung.
"""

from __future__ import annotations

import copy
import json
import os
import shutil

from .i18n import N_

# Schnittstellen-Vorlagen: RICHTWERTE (Flansch/Bund als Zylinder). Bitte einmal am eigenen Halter bzw.
# mit den Herstellerdaten prüfen und unter „Schnittstellen…“ anpassen – gespeichert wird in der Datenbank.
INTERFACES = {
    "": {"NAME": N_("Keine (alles selbst beschreiben)"), "GAP": 0.0, "SEGMENTS": []},
    # SK nach DIN 69871: Flansch 3,2 mm unter der Bezugsebene (Ø44,45 beim SK40); SK40-Werte aus der
    # ISO-13399-Zeichnung eines Herstellers (Bund Ø44,67 bis zum Flansch)
    "SK30": {"NAME": "SK30 (DIN 69871)", "GAP": 3.2, "SEGMENTS": [{"D": 50.0, "H": 15.9}]},
    "SK40": {"NAME": "SK40 (DIN 69871)", "GAP": 0.0, "SEGMENTS": [{"D": 44.7, "H": 3.2}, {"D": 63.55, "H": 15.9}]},
    "SK50": {"NAME": "SK50 (DIN 69871)", "GAP": 3.2, "SEGMENTS": [{"D": 97.5, "H": 15.9}]},
    "BT40": {"NAME": "BT40 (MAS 403)", "GAP": 0.0, "SEGMENTS": [{"D": 63.0, "H": 22.0}]},
    "HSK-A50": {"NAME": "HSK-A50 (DIN 69893)", "GAP": 0.0, "SEGMENTS": [{"D": 50.0, "H": 20.0}]},
    "HSK-A63": {"NAME": "HSK-A63 (DIN 69893)", "GAP": 0.0, "SEGMENTS": [{"D": 63.0, "H": 26.0}]},
    "HSK-A100": {"NAME": "HSK-A100 (DIN 69893)", "GAP": 0.0, "SEGMENTS": [{"D": 100.0, "H": 29.0}]},
}

FIELDS = ("ID", "NAME", "INTERFACE", "GAP", "SEGMENTS", "DOC", "MFR", "ORDER", "SOURCE")


class HolderDBError(Exception):
    pass


def _num(v, default=0.0) -> float:
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return default


def clean_segments(segs) -> list[dict]:
    """Segmente prüfen und vereinheitlichen: D ≥ 0, H > 0, D2 nur bei Kegel."""
    out = []
    for s in segs or []:
        d, h = max(_num(s.get("D")), 0.0), _num(s.get("H"))
        if h <= 0:
            continue
        seg = {"D": round(d, 4), "H": round(h, 4)}
        if s.get("D2") not in (None, "") and abs(_num(s.get("D2"), d) - d) > 1e-6:
            seg["D2"] = round(max(_num(s.get("D2")), 0.0), 4)
        out.append(seg)
    return out


def new_holder(hid: str, **kw) -> dict:
    d = {"ID": hid, "NAME": "", "INTERFACE": "", "GAP": 0.0, "SEGMENTS": [], "DOC": "", "MFR": "", "ORDER": "",
         "SOURCE": ""}
    d.update(kw)
    return d


class HolderDB:
    def __init__(self, path: str | None):
        self.path = path
        self.holders: dict[str, dict] = {}
        self.interfaces: dict[str, dict] = copy.deepcopy(INTERFACES)
        self.changed_interfaces: set[str] = set()

    # ------------------------------------------------------------ Laden / Speichern
    @classmethod
    def open(cls, path: str | None) -> "HolderDB":
        db = cls(path)
        if path and os.path.exists(path):
            db.load()
        return db

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError) as ex:
            raise HolderDBError(str(ex))
        self.holders = {}
        for h in d.get("holders", []):
            h = new_holder(str(h.get("ID", "")), **{k: v for k, v in h.items() if k in FIELDS})
            h["SEGMENTS"] = clean_segments(h.get("SEGMENTS"))
            h["GAP"] = max(_num(h.get("GAP")), 0.0)
            if h["ID"]:
                self.holders[h["ID"]] = h
        for key, itf in (d.get("interfaces") or {}).items():
            base = self.interfaces.get(key, {"NAME": key})
            self.interfaces[key] = {"NAME": itf.get("NAME", base.get("NAME", key)),
                                    "GAP": max(_num(itf.get("GAP", base.get("GAP", 0.0))), 0.0),
                                    "SEGMENTS": clean_segments(itf.get("SEGMENTS", base.get("SEGMENTS")))}
            self.changed_interfaces.add(key)

    def save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        if os.path.exists(self.path):
            shutil.copy2(self.path, self.path + ".bak")
        data = {"version": 1,
                "holders": [self.holders[k] for k in sorted(self.holders, key=_sort_key)],
                "interfaces": {k: self.interfaces[k] for k in sorted(self.changed_interfaces) if k in self.interfaces}}
        with open(self.path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        os.replace(self.path + ".tmp", self.path)

    # ------------------------------------------------------------ Bearbeiten
    def new_id(self) -> str:
        n = 1
        while f"H{n}" in self.holders:
            n += 1
        return f"H{n}"

    def add(self, h: dict) -> dict:
        if not h.get("ID") or h["ID"] in self.holders:
            h["ID"] = self.new_id()
        h["SEGMENTS"] = clean_segments(h.get("SEGMENTS"))
        self.holders[h["ID"]] = h
        return h

    def set_interface(self, key: str, name: str, gap: float, segments):
        self.interfaces[key] = {"NAME": name or key, "GAP": max(_num(gap), 0.0), "SEGMENTS": clean_segments(segments)}
        self.changed_interfaces.add(key)

    def reset_interface(self, key: str):
        if key in INTERFACES:
            self.interfaces[key] = copy.deepcopy(INTERFACES[key])
        else:
            self.interfaces.pop(key, None)
        self.changed_interfaces.add(key)

    def label(self, hid: str) -> str:
        h = self.holders.get(hid)
        return f"{hid} – {h['NAME']}" if h and h.get("NAME") else (hid or "")

    # ------------------------------------------------------------ Geometrie
    def stack(self, h: dict) -> list[dict]:
        """Alle Segmente von oben nach unten: Schnittstelle, dann eigene. Je Segment ``z0`` (oben),
        ``z1`` (unten, negativ = unter der Bezugslinie), ``r0``/``r1`` (Radius oben/unten), ``part``."""
        itf = self.interfaces.get(h.get("INTERFACE") or "", {"GAP": 0.0, "SEGMENTS": []})
        z = -(max(_num(itf.get("GAP")), 0.0) + max(_num(h.get("GAP")), 0.0))
        out = []
        for part, segs in (("interface", itf.get("SEGMENTS", [])), ("holder", h.get("SEGMENTS", []))):
            for s in segs:
                hh = _num(s.get("H"))
                d0 = _num(s.get("D"))
                d1 = _num(s.get("D2"), d0) if s.get("D2") not in (None, "") else d0
                out.append({"z0": z, "z1": z - hh, "r0": d0 / 2, "r1": d1 / 2, "part": part})
                z -= hh
        return out

    def length(self, h: dict) -> float:
        st = self.stack(h)
        return -st[-1]["z1"] if st else 0.0

    def max_diameter(self, h: dict) -> float:
        return max((2 * max(s["r0"], s["r1"]) for s in self.stack(h)), default=0.0)

    def profile(self, h: dict) -> list[tuple[float, float]]:
        """Kontur (z, r) von oben nach unten – für Anzeige und Kollisionsprüfung (Rotationskörper)."""
        pts = []
        for s in self.stack(h):
            pts.append((s["z0"], s["r0"]))
            pts.append((s["z1"], s["r1"]))
        return pts

    def check(self, h: dict, tool_length: float | None = None) -> list[str]:
        """Hinweise zu einem Halter (leer = in Ordnung)."""
        msgs = []
        if not self.stack(h):
            msgs.append(N_("Halter ohne Segmente"))
        if tool_length is not None and tool_length > 0 and self.length(h) >= tool_length:
            msgs.append(N_("Halter ist länger als das Werkzeug (L) – Werkzeug steht nicht heraus"))
        return msgs


def _sort_key(hid: str):
    return (0, int(hid[1:])) if hid[:1] == "H" and hid[1:].isdigit() else (1, hid)
