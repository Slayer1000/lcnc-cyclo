"""Werkzeugdatenbank mit Platztabelle.

* Werkzeuge haben beliebige Nummern (z. B. 9952) und einen Typ (Bohrer, Torusfräser …).
* Die Platztabelle ordnet Plätze 1…N (``[CYCLO] POCKETS``, Vorgabe 99) Werkzeugen zu.
* LinuxCNC sieht nur die Plätze: Aus der Datenbank wird ``[EMCIO] TOOL_TABLE`` erzeugt, mit
  **LinuxCNC-Werkzeugnummer = Platznummer**. Der Dialog-Übersetzer macht aus ``TOOL CALL 9952``
  daher ``T7 M6``, wenn 9952 auf Platz 7 steht.
* Schwesterwerkzeuge: Ist ein Werkzeug gesperrt (TL) oder seine Standzeit (CUR_TIME ≥ TIME1)
  erreicht, nimmt der Übersetzer das Schwesterwerkzeug RT (auch mehrstufig).

Gespeichert als JSON (``[CYCLO] TOOL_DB``, Vorgabe ``werkzeuge.json`` neben der INI) mit Sicherung
``werkzeuge.json.bak``. Fehlt die Datei, wird die vorhandene LinuxCNC-Werkzeugtabelle übernommen
(Werkzeug n auf Platz n).
"""

from __future__ import annotations

import json
import os
import re
import shutil

from .i18n import N_

# Werkzeugtypen: Kennung -> (Anzeigename, Simulationsform)
TYPES = {
    "endmill": (N_("Schaftfräser"), "flat"),
    "torus": (N_("Torusfräser"), "flat"),
    "ball": (N_("Kugelfräser"), "ball"),
    "face": (N_("Planfräser"), "flat"),
    "disc": (N_("Scheibenfräser"), "flat"),
    "chamfer": (N_("Fasenfräser / Senker"), "drill"),
    "drill": (N_("Bohrer"), "drill"),
    "center": (N_("Zentrierbohrer"), "drill"),
    "reamer": (N_("Reibahle"), "flat"),
    "tap": (N_("Gewindebohrer"), "flat"),
    "threadmill": (N_("Gewindefräser"), "flat"),
    "boring": (N_("Ausdrehwerkzeug"), "flat"),
    "engrave": (N_("Gravierstichel"), "drill"),
    "probe": (N_("Tastsystem"), "ball"),
    "turn": (N_("Drehmeißel außen"), "turn"),
    "turn_in": (N_("Drehmeißel innen (Bohrstange)"), "turn_in"),
    "other": (N_("Sonstiges"), "flat"),
}

# Felder: Kennung -> (Gruppe, Typ, Beschreibung)
FIELDS = {
    "T": ("tool", int, N_("Werkzeugnummer")),
    "NAME": ("tool", str, N_("Name (TOOL CALL \"NAME\")")),
    "TYPE": ("tool", str, N_("Werkzeugtyp")),
    "DOC": ("tool", str, N_("Kommentar")),
    "MFR": ("tool", str, N_("Hersteller")),
    "ORDER": ("tool", str, N_("Bestellnummer")),
    "L": ("geo", float, N_("Länge L (mm)")),
    "R": ("geo", float, N_("Radius R (mm)")),
    "R2": ("geo", float, N_("Eckenradius R2 (mm)")),
    "LCUTS": ("geo", float, N_("Schneidenlänge LCUTS (mm)")),
    "LU": ("geo", float, N_("Nutzlänge LU (mm)")),
    "T_ANGLE": ("geo", float, N_("Spitzenwinkel T-ANGLE (°)")),
    "ANGLE": ("geo", float, N_("Eintauchwinkel ANGLE (°)")),
    "PITCH": ("geo", float, N_("Steigung PITCH (mm)")),
    "CUT": ("geo", int, N_("Anzahl Schneiden CUT")),
    "HOLDER": ("geo", str, N_("Halter")),
    "L_EST": ("geo", bool, N_("L gerechnet (Halter + Auskragung, nicht gemessen)")),
    "DL": ("corr", float, N_("Aufmaß Länge DL (mm)")),
    "DR": ("corr", float, N_("Aufmaß Radius DR (mm)")),
    "DR2": ("corr", float, N_("Aufmaß Eckenradius DR2 (mm)")),
    "NMAX": ("tech", float, N_("Max. Drehzahl NMAX (1/min)")),
    "TMAT": ("tech", str, N_("Schneidstoff TMAT")),
    "TIME1": ("life", float, N_("Max. Standzeit TIME1 (min)")),
    "CUR_TIME": ("life", float, N_("Aktuelle Standzeit CUR_TIME (min)")),
    "TL": ("life", bool, N_("Gesperrt TL")),
    "RT": ("life", int, N_("Schwesterwerkzeug RT")),
}
GROUPS = {
    "tool": N_("Werkzeug"),
    "geo": N_("Geometrie"),
    "corr": N_("Korrektur"),
    "tech": N_("Technologie"),
    "life": N_("Standzeit / Schwesterwerkzeug"),
}

_TBL = re.compile(r"([TPXYZABCUVWDIJQ])\s*([-+]?\d*\.?\d+)", re.I)


def new_tool(t: int, **kw) -> dict:
    d = {"T": int(t), "NAME": "", "TYPE": "endmill", "L": 0.0, "R": 0.0}
    d.update(kw)
    return d


class ToolDBError(Exception):
    pass


class ToolDB:
    def __init__(self, path: str | None, pockets: int = 99):
        self.path = path
        self.n_pockets = int(pockets)
        self.tools: dict[int, dict] = {}
        self.pockets: dict[int, int] = {}       # Platz -> Werkzeugnummer

    # ------------------------------------------------------------ Laden / Speichern
    @classmethod
    def open(cls, path: str | None, lcnc_table: str | None = None, pockets: int = 99) -> "ToolDB":
        db = cls(path, pockets)
        if path and os.path.exists(path):
            db.load()
        elif lcnc_table and os.path.exists(lcnc_table):
            db.import_lcnc(lcnc_table)
        return db

    def load(self):
        with open(self.path, encoding="utf-8") as f:
            d = json.load(f)
        self.n_pockets = int(d.get("pockets_count", self.n_pockets))
        self.tools = {int(t["T"]): t for t in d.get("tools", [])}
        self.pockets = {int(p): int(t) for p, t in d.get("pockets", {}).items() if t}

    def save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        if os.path.exists(self.path):
            shutil.copy2(self.path, self.path + ".bak")
        data = {"version": 1, "pockets_count": self.n_pockets,
                "tools": [self.tools[t] for t in sorted(self.tools)],
                "pockets": {str(p): t for p, t in sorted(self.pockets.items())}}
        with open(self.path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        os.replace(self.path + ".tmp", self.path)

    def import_lcnc(self, path: str):
        """LinuxCNC-Werkzeugtabelle übernehmen: Werkzeug n auf Platz n (falls im Bereich)."""
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                code, _, comment = line.partition(";")
                words = {k.upper(): float(v) for k, v in _TBL.findall(code)}
                if "T" not in words:
                    continue
                t = int(words["T"])
                extra = dict(re.findall(r"\b(ANGLE|TANGLE|LCUTS|TYPE|DB)=(\S+)", comment, re.I))
                extra = {k.upper(): v for k, v in extra.items()}
                name = re.sub(r"\b(ANGLE|TANGLE|LCUTS|TYPE|DB)=\S+", "", comment, flags=re.I).strip()
                d = new_tool(t, NAME=name.split(" ")[0] if name else "", DOC=" ".join(name.split(" ")[1:]),
                             L=words.get("Z", 0.0), R=words.get("D", 0.0) / 2)
                for k, key in (("ANGLE", "ANGLE"), ("TANGLE", "T_ANGLE"), ("LCUTS", "LCUTS")):
                    if k in extra:
                        d[key] = float(extra[k])
                d["TYPE"] = extra.get("TYPE") or guess_type(d)
                self.tools[t] = d
                if 1 <= t <= self.n_pockets:
                    self.pockets[t] = t

    # ------------------------------------------------------------ Werkzeuge
    def add(self, d: dict):
        t = int(d["T"])
        if t <= 0:
            raise ToolDBError(N_("Werkzeugnummer muss größer als 0 sein"))
        self.tools[t] = d

    def remove(self, t: int):
        self.tools.pop(int(t), None)
        for p in [p for p, x in self.pockets.items() if x == t]:
            del self.pockets[p]

    def renumber(self, old: int, new: int):
        if new in self.tools:
            raise ToolDBError(N_("Die Werkzeugnummer ist schon vergeben"))
        d = self.tools.pop(old)
        d["T"] = new
        self.tools[new] = d
        for p, x in list(self.pockets.items()):
            if x == old:
                self.pockets[p] = new
        for o in self.tools.values():
            if o.get("RT") == old:
                o["RT"] = new

    def free_number(self, start: int = 1) -> int:
        t = start
        while t in self.tools:
            t += 1
        return t

    def names(self) -> dict:
        """Name -> Werkzeugnummer (für TOOL CALL "NAME")."""
        return {str(d.get("NAME")): t for t, d in self.tools.items() if d.get("NAME")}

    # ------------------------------------------------------------ Plätze
    def pocket_of(self, t: int) -> int | None:
        return next((p for p, x in self.pockets.items() if x == t), None)

    def assign(self, pocket: int, t: int | None):
        if not 1 <= pocket <= self.n_pockets:
            raise ToolDBError(N_("Platz außerhalb des Magazins"))
        if t is None:
            self.pockets.pop(pocket, None)
            return
        if t not in self.tools:
            raise ToolDBError(N_("Werkzeug nicht in der Datenbank"))
        old = self.pocket_of(t)
        if old is not None:
            del self.pockets[old]
        self.pockets[pocket] = t

    def free_pocket(self) -> int | None:
        return next((p for p in range(1, self.n_pockets + 1) if p not in self.pockets), None)

    def pocket_map(self) -> dict:
        """Werkzeugnummer -> Platz."""
        return {t: p for p, t in self.pockets.items()}

    def resolve(self, t: int) -> tuple[int, list[str]]:
        """Schwesterwerkzeug auflösen: (Werkzeug, Hinweise)."""
        notes, seen = [], set()
        while t in self.tools and t not in seen:
            seen.add(t)
            d = self.tools[t]
            worn = bool(d.get("TL")) or (d.get("TIME1") and float(d.get("CUR_TIME") or 0) >= float(d["TIME1"]))
            if not worn:
                break
            rt = d.get("RT")
            if not rt:
                notes.append(N_("Werkzeug {0} ist gesperrt bzw. verbraucht und hat kein Schwesterwerkzeug"))
                break
            notes.append(N_("Werkzeug {0} gesperrt/verbraucht – Schwesterwerkzeug {1}"))
            t = int(rt)
        return t, notes

    # ------------------------------------------------------------ für Übersetzer und Simulation
    def tool_data(self, d: dict) -> dict:
        out = {"R": float(d.get("R") or 0.0) + float(d.get("DR") or 0.0),
               "L": float(d.get("L") or 0.0) + float(d.get("DL") or 0.0),
               "NAME": d.get("NAME", ""), "TYPE": d.get("TYPE", "")}
        for k in ("ANGLE", "T_ANGLE", "LCUTS", "R2", "PITCH"):
            if d.get(k) not in (None, ""):
                out[k] = float(d[k])
        if d.get("HOLDER"):
            out["HOLDER"] = str(d["HOLDER"])
        if d.get("L_EST"):
            out["L_EST"] = True
        return out

    def by_number(self) -> dict:
        return {t: self.tool_data(d) for t, d in self.tools.items()}

    def by_pocket(self) -> dict:
        return {p: self.tool_data(self.tools[t]) for p, t in self.pockets.items() if t in self.tools}

    def write_lcnc(self, path: str):
        """LinuxCNC-Werkzeugtabelle: eine Zeile je belegtem Platz, Nummer = Platz."""
        lines = []
        for p, t in sorted(self.pockets.items()):
            d = self.tools.get(t)
            if not d:
                continue
            extra = [f"DB={t}", f"TYPE={d.get('TYPE', 'other')}"]
            for k, key in (("ANGLE", "ANGLE"), ("T_ANGLE", "TANGLE"), ("LCUTS", "LCUTS")):
                if d.get(k) not in (None, ""):
                    extra.append(f"{key}={float(d[k]):g}")
            name = str(d.get("NAME") or f"T{t}").replace(";", ",")
            data = self.tool_data(d)
            lines.append(f"T{p} P{p} D{data['R'] * 2:+.4f} Z{data['L']:+.4f} ;{name} " + " ".join(extra))
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + ("\n" if lines else ""))
        os.replace(tmp, path)


def guess_type(d: dict) -> str:
    n = str(d.get("NAME", "")).upper()
    for key, words in (("turn_in", ("BOHRSTANGE", "BORING_BAR", "DREH_INNEN", "TURN_IN")),
                       ("turn", ("DREHMEISSEL", "DREHSTAHL", "TURN")), ("probe", ("TAST", "PROBE")), ("tap", ("GEW", "TAP", "M3", "M4", "M5", "M6", "M8")),
                       ("center", ("ZENTR", "SPOT", "NC_SPOT")), ("drill", ("BOHR", "DRILL")),
                       ("ball", ("KUGEL", "BALL")), ("torus", ("TORUS",)), ("face", ("PLAN", "FACE")),
                       ("chamfer", ("FAS", "SENK", "CHAMF")), ("reamer", ("REIB", "REAM")),
                       ("engrave", ("GRAV", "ENGR")), ("disc", ("SCHEIBE", "DISC"))):
        if any(w in n for w in words):
            return key
    if d.get("T_ANGLE"):
        return "drill"
    return "endmill"
