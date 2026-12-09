"""Messwerte vom Werkzeugvoreinstellgerät übernehmen (Zoller-XML).

Das Voreinstellgerät legt nach jeder Messung eine XML-Datei in den Ordner *Werkzeugvermessung*
(``[CYCLO] PRESETTER_DIR``, Standard ``Werkzeugvermessung`` neben der INI). Die Oberfläche schaut
regelmäßig in diesen Ordner, trägt Länge und Durchmesser in die Werkzeugdatenbank ein, erzeugt die
LinuxCNC-Werkzeugtabelle neu und verschiebt die Datei nach ``importiert/`` (bzw. ``fehler/``).
Lässt sich der Ordner nicht beschreiben (Netzlaufwerk nur lesbar), merkt sich die Oberfläche Name,
Größe und Zeit der Datei und liest sie erst nach einer Änderung wieder.

Dateiaufbau (Zoller, Auszug)::

    <Data>
      <Tool>
        <TNo>12</TNo>
        <Description>Zweischneider Alu</Description>
        ...
          <MeasureResult>
            <FieldBaseName>Z</FieldBaseName>
            <CalculatedActualRD>132.788</CalculatedActualRD>      Länge
          </MeasureResult>
          <MeasureResult>
            <FieldBaseName>X</FieldBaseName>
            <CalculatedActualDA>9.530</CalculatedActualDA>        Durchmesser
          </MeasureResult>
      </Tool>
    </Data>

``M100`` (``maschinen/Mikron/nc_files/M100``) fordert das sofortige Einlesen an – aus einem Programm,
per MDI oder über den HAL-Taster.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import time
import xml.etree.ElementTree as ET

from .i18n import tr as _t

TRIGGER = ".jetzt_einlesen"


class PresetterError(Exception):
    pass


def _num(s):
    if s is None:
        return None
    try:
        return float(str(s).strip().replace(",", "."))
    except ValueError:
        return None


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _child(el, name):
    for c in el:
        if _local(c.tag) == name:
            return c
    return None


def parse_zoller(path) -> list[dict]:
    """-> [{"T": int, "desc": str, "L": float|None, "D": float|None}]"""
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError) as e:
        raise PresetterError(_t("Datei nicht lesbar: {0}").format(e)) from e
    tools = [root] if _local(root.tag) == "Tool" else [e for e in root.iter() if _local(e.tag) == "Tool"]
    out = []
    for tool in tools:
        tno = _child(tool, "TNo")
        if tno is None or not (tno.text or "").strip():
            continue
        try:
            t = int(float(tno.text.strip()))
        except ValueError as e:
            raise PresetterError(_t("Ungültige Werkzeugnummer TNo '{0}'").format(tno.text.strip())) from e
        desc = _child(tool, "Description")
        tid = _child(tool, "ToolId")
        rec = {"T": t, "desc": (desc.text or "").strip() if desc is not None else "", "L": None, "D": None,
               "name": (tid.text or "").strip() if tid is not None else ""}
        for res in tool.iter():
            if _local(res.tag) != "MeasureResult":
                continue
            base = _child(res, "FieldBaseName")
            base = (base.text or "").strip().upper() if base is not None else ""
            # wie das bisherige M100-Skript: der letzte Messwert je Achse gilt
            v = None
            if base == "Z":
                v = _num(getattr(_child(res, "CalculatedActualRD"), "text", None))
                rec["L"] = v if v is not None else rec["L"]
            elif base == "X":
                v = _num(getattr(_child(res, "CalculatedActualDA"), "text", None))
                rec["D"] = v if v is not None else rec["D"]
        if rec["L"] is None and rec["D"] is None:
            raise PresetterError(_t("T{0}: keine Messwerte (Z/X) in der Datei").format(t))
        out.append(rec)
    if not out:
        raise PresetterError(_t("Keine Werkzeuge (<Tool> mit <TNo>) in der Datei"))
    return out


def default_name(db, r) -> str:
    """Name für ein neues Werkzeug: Ident (ToolId) des Voreinstellgeräts, sonst die Beschreibung."""
    name = re.sub(r"\s+", "_", (r.get("name") or r["desc"]).strip())[:40] or f"T{r['T']}"
    if name in db.names():
        name = f"{name}_{r['T']}"
    return name


def guess(r) -> str:
    """Werkzeugtyp aus Ident und Beschreibung raten."""
    from .tooldb import guess_type

    return guess_type({"NAME": f"{r.get('name', '')} {r['desc']}"})


def new_records(db, recs, exclude=()) -> list[dict]:
    """Messungen zu Werkzeugen, die es in der Datenbank noch nicht gibt (je Nummer einmal)."""
    out, seen = [], set()
    for r in recs:
        if r["T"] not in db.tools and r["T"] not in exclude and r["T"] not in seen:
            seen.add(r["T"])
            out.append(r)
    return out


def apply(db, recs, exclude=(), reset_corr=True, new_info=None) -> list[str]:
    """Messwerte in die Datenbank schreiben. -> Meldungen je Werkzeug.

    ``new_info``: {T: {"NAME", "TYPE", "P"} | None} für neue Werkzeuge (aus der Rückfrage);
    None = Werkzeug nicht anlegen. Fehlt ein Eintrag, werden Name und Typ geraten.
    """
    from .tooldb import ToolDBError, new_tool

    msgs = []
    new_info = new_info or {}
    for r in recs:
        t = r["T"]
        if t in exclude:
            msgs.append(_t("T{0} übersprungen (geschützt, z. B. Tastsystem)").format(t))
            continue
        d = db.tools.get(t)
        if d is None:
            if t in new_info and new_info[t] is None:
                msgs.append(_t("T{0} nicht angelegt (verworfen)").format(t))
                continue
            info = new_info.get(t) or {}
            name = (info.get("NAME") or "").strip() or default_name(db, r)
            d = new_tool(t, NAME=name, DOC=r["desc"], TYPE=info.get("TYPE") or guess(r))
            m = re.search(r"(\d+)\s*-?\s*schneid", f"{r.get('name', '')} {r['desc']}", re.I)
            if m and 0 < int(m.group(1)) < 20:
                d["CUT"] = int(m.group(1))
            db.add(d)
            p = info.get("P")
            if p:
                try:
                    if db.pockets.get(int(p)) is None:
                        db.assign(int(p), t)
                except (ToolDBError, ValueError):
                    pass
            what = _t("neu angelegt")
        else:
            what = _t("aktualisiert")
        parts = []
        if r["L"] is not None:
            d["L"] = round(r["L"], 4)
            d.pop("L_EST", None)   # gemessen
            parts.append(f"L={d['L']:.3f}")
        if r["D"] is not None and r["D"] > 0:
            d["R"] = round(r["D"] / 2, 4)
            parts.append(f"R={d['R']:.4f}")
        if reset_corr:
            for k in ("DL", "DR"):
                d.pop(k, None)
        p = db.pocket_of(t)
        msgs.append(_t("T{0} {1}: {2} {3}").format(t, d.get("NAME", ""), " ".join(parts), what)
                    + ("" if p is not None else " – " + _t("kein Platz zugeordnet")))
    return msgs


class PresetterWatch:
    """Ordner beobachten. ``check()`` regelmäßig aufrufen; liefert neue Dateien."""

    def __init__(self, folder: str, state_file: str):
        self.folder = os.path.expanduser(folder)
        self.state_file = state_file
        self.seen = {}
        try:
            with open(state_file, encoding="utf-8") as f:
                self.seen = json.load(f)
        except (OSError, ValueError):
            pass

    def ensure(self) -> bool:
        try:
            os.makedirs(self.folder, exist_ok=True)
        except OSError:
            pass
        return os.path.isdir(self.folder)

    def trigger_pending(self) -> bool:
        """M100 hat ausgelöst (ohne die Auslösung zu verbrauchen)."""
        return os.path.exists(os.path.join(self.folder, TRIGGER))

    def triggered(self) -> bool:
        p = os.path.join(self.folder, TRIGGER)
        if os.path.exists(p):
            try:
                os.remove(p)
            except OSError:
                pass
            return True
        return False

    def pending(self) -> list[str]:
        try:
            names = sorted(os.listdir(self.folder))
        except OSError:
            return []
        out = []
        for n in names:
            p = os.path.join(self.folder, n)
            if not n.lower().endswith(".xml") or not os.path.isfile(p):
                continue
            try:
                st = os.stat(p)
            except OSError:
                continue
            if time.time() - st.st_mtime < 1.0:     # wird evtl. noch geschrieben
                continue
            if self.seen.get(n) == [st.st_size, st.st_mtime]:
                continue
            out.append(p)
        return out

    def done(self, path: str, ok: bool):
        """Datei nach importiert/ bzw. fehler/ verschieben; geht das nicht, als gelesen merken."""
        sub = os.path.join(self.folder, "importiert" if ok else "fehler")
        name = os.path.basename(path)
        try:
            os.makedirs(sub, exist_ok=True)
            shutil.move(path, os.path.join(sub, time.strftime("%Y%m%d-%H%M%S_") + name))
            self.seen.pop(name, None)
        except OSError:
            try:
                st = os.stat(path)
                self.seen[name] = [st.st_size, st.st_mtime]
            except OSError:
                return
        try:
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(self.seen, f)
        except OSError:
            pass
