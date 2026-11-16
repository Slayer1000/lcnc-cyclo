"""Import von Werkzeugdaten im DIN-4000-XML-Format (Werkzeugdatenaustausch der Hersteller).

Eine Datei enthält ein oder mehrere ``<Tool>``. Jedes Werkzeug hat eine Sachmerkmal-Liste
(``NSM``, z. B. ``DIN4000-82`` = Fräser mit Schaft und nicht lösbaren Schneiden), eine Bildkennung
(``BLD``, Grundform) und Merkmale mit Kennung und Wert (``A1`` = 8, ``G1`` = 1 …). Dezimalzeichen
ist meist das Komma, ``--`` oder leer heißt „nicht angegeben“.

Übernommen werden die Merkmale, die für Programmierung und Simulation zählen:

==========  ===============================  ==================
Merkmal     Bedeutung                        Werkzeugdatenbank
==========  ===============================  ==================
A1          Schneidendurchmesser             R = A1 / 2
G1 / G7     Eckenradius / Stirnradius        R2
B2          Schneidenlänge                   LCUTS
B3          Kraglänge (ab Schaft)            LU
B5          Gesamtlänge                      nur Kommentar
F21         Schneiden am Umfang              CUT
E1          Einstellwinkel                   T_ANGLE (2·E1 bei Fasen/Stichel)
E4          Eintauchwinkel max.              ANGLE
D32         Gewindesteigung                  PITCH
D6          Drehzahl max.                    NMAX
J21, J22,   Bestellnummer, Produktname,      NAME, ORDER, DOC
J23, J3     Beschreibung, Hersteller         MFR
==========  ===============================  ==================

Die Länge L (eingespannt, ab Spindelnase) steht in keiner Herstellerdatei – sie wird gemessen.
Alle Merkmale bleiben zusätzlich unter ``DIN4000`` am Werkzeug gespeichert.
"""

from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET

from .i18n import N_
from .i18n import tr as _t

# DIN 4000-82, Bildkennung (Grundform) -> Werkzeugtyp der Datenbank
BLD_82 = {
    "1": "endmill",      # Eckfräser
    "2": "endmill",      # Eckfräser, über Mitte schneidend
    "3": "chamfer",      # Winkelfräser E1 < 90
    "4": "chamfer",      # Winkelfräser E1 > 90
    "5": "disc",         # Schlitz-, T-Nutenfräser
    "6": "other",        # Rundprofilfräser konvex
    "7": "ball",         # Gesenkfräser
    "8": "other",        # Rundprofilfräser konkav
    "9": "other",        # Frässtift
    "10": "threadmill",  # Gewindefräser
    "11": "engrave",     # Stichel
    "12": "threadmill",  # Gewindebohrfräser
    "14": "chamfer",     # Vorwärts-/Rückwärtsentgratfräser
}

# Namen der Grundformen (für Hinweise)
BLD_82_NAMES = {
    "1": "Eckfräser", "2": "Eckfräser, über Mitte schneidend", "3": "Winkelfräser", "4": "Winkelfräser",
    "5": "Schlitz-/T-Nutenfräser", "6": "Rundprofilfräser konvex", "7": "Gesenkfräser",
    "8": "Rundprofilfräser konkav", "9": "Frässtift", "10": "Gewindefräser", "11": "Stichel",
    "12": "Gewindebohrfräser", "14": "Entgratfräser",
}

# Eckausführung F72: 1 Radius, 2 Fase, 3 zwei Radien, 4 Fase mit Radius, 5 scharfkantig


class Din4000Error(Exception):
    pass


def num(v):
    """'7,7' -> 7.7; '--', '' -> None."""
    if v is None:
        return None
    s = str(v).strip().replace(",", ".")
    if not s or s.strip("-") == "":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def text(v):
    s = (v or "").strip()
    return "" if not s or s.strip("-") == "" else s


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _find(el, name):
    for c in el.iter():
        if _local(c.tag) == name:
            return c
    return None


def _children(el, name):
    return [c for c in el if _local(c.tag) == name]


def parse(path_or_bytes) -> list[dict]:
    """XML lesen -> Liste von {"manufacturer", "id", "nsm", "props": {Kennung: Wert}}.
    Die DTD wird nicht geladen (kein Netzzugriff)."""
    try:
        if isinstance(path_or_bytes, (bytes, bytearray)):
            root = ET.fromstring(path_or_bytes)
        else:
            root = ET.parse(path_or_bytes).getroot()
    except (ET.ParseError, OSError) as e:
        raise Din4000Error(_t("DIN-4000-Datei nicht lesbar: {0}").format(e)) from e
    tools = [c for c in root.iter() if _local(c.tag) == "Tool"]
    if not tools:
        raise Din4000Error(_t("Keine Werkzeugdaten (<Tool>) in der Datei"))
    out = []
    for tool in tools:
        din = _find(tool, "DIN4000-Data")
        if din is None:
            continue
        props = {}
        for pd in din.iter():
            if _local(pd.tag) not in ("Property-Data", "Category-Data"):
                continue
            n = _find(pd, "PropertyName")
            v = _find(pd, "Value")
            if n is not None and n.text:
                props[n.text.strip()] = (v.text or "").strip() if v is not None else ""
        mfr = _find(tool, "Manufacturer")
        pid = _find(tool, "PrimaryId")
        out.append({
            "manufacturer": (mfr.get("name") if mfr is not None else "") or "",
            "id": (pid.text or "").strip() if pid is not None else "",
            "nsm": props.get("NSM", ""),
            "props": props,
        })
    if not out:
        raise Din4000Error(_t("Keine DIN-4000-Daten in der Datei"))
    return out


def _type_82(p: dict, notes: list) -> str:
    bld = text(p.get("BLD"))
    typ = BLD_82.get(bld)
    if typ is None:
        notes.append(_t("Unbekannte Grundform BLD={0}").format(bld or "?"))
        return "other"
    r = (num(p.get("A1")) or 0) / 2
    f72 = text(p.get("F72"))
    rc = num(p.get("G1")) or num(p.get("G7")) or 0
    if typ == "endmill" and f72 in ("1", "3", "4") and rc > 0:
        typ = "ball" if r > 0 and abs(rc - r) < 1e-3 else "torus"
    if typ == "ball" and r > 0 and rc and abs(rc - r) > 1e-3:
        typ = "torus"
    return typ


def _type_other(p: dict, rec: dict) -> str:
    """Andere Sachmerkmal-Listen: Typ aus dem Produktnamen raten."""
    s = " ".join([text(p.get("J22")), text(p.get("J23"))]).lower()
    for typ, words in (("tap", ("gewindebohrer", "gewindeformer", " tap")), ("threadmill", ("gewindefräser",)),
                       ("reamer", ("reibahle",)), ("center", ("zentrier", "nc-anbohr", "anbohrer")),
                       ("chamfer", ("senker", "fasen", "entgrat")), ("drill", ("bohrer", "drill")),
                       ("ball", ("kugel", "radiusfräser")), ("torus", ("torus",)), ("disc", ("scheibenfräser",)),
                       ("endmill", ("schaftfräser", "fräser"))):
        if any(w in s for w in words):
            return typ
    return "other"


def _name(s: str) -> str:
    s = re.sub(r"\s+", "_", s.strip())
    return s[:40]


def to_tool(rec: dict) -> tuple[dict, list]:
    """Werkzeugdaten (ohne Nummer T) und Hinweise."""
    p = rec["props"]
    notes: list = []
    is82 = rec["nsm"].upper().replace(" ", "") in ("DIN4000-82", "DIN4000-82-1")
    typ = _type_82(p, notes) if is82 else _type_other(p, rec)
    if not is82:
        notes.append(_t("Sachmerkmal-Liste {0}: Typ aus der Bezeichnung geraten").format(rec["nsm"] or "?"))
    order = text(p.get("J21")) or rec["id"]
    mfr = rec["manufacturer"] or text(p.get("J3"))
    d = {"NAME": _name(order or "IMPORT"), "TYPE": typ, "ORDER": order, "MFR": mfr,
         "DOC": " ".join(x for x in (text(p.get("J23")) or text(p.get("J22")),) if x)}
    a1 = num(p.get("A1"))
    if a1:
        d["R"] = round(a1 / 2, 4)
    else:
        notes.append(_t("Schneidendurchmesser A1 fehlt"))
    f72 = text(p.get("F72"))
    rc = num(p.get("G1"))
    if f72 == "3" and num(p.get("G7")):
        notes.append(_t("Zwei Eckenradien (F72=3): G1={0} als R2 übernommen, Stirnradius G7={1}").format(
            rc, num(p.get("G7"))))
    if rc is None and f72 in ("3", "4"):
        rc = num(p.get("G7"))
    if rc and f72 != "2":
        d["R2"] = rc
    if f72 in ("2", "4") and num(p.get("G2")):
        notes.append(_t("Eckenfase {0} mm × {1}° nicht übernommen").format(num(p.get("G2")), num(p.get("G3")) or 45))
    for key, field in (("B2", "LCUTS"), ("B3", "LU"), ("E4", "ANGLE"), ("D32", "PITCH"), ("D6", "NMAX")):
        v = num(p.get(key))
        if v is not None:
            d[field] = v
    if "LU" not in d and num(p.get("B4")):
        d["LU"] = num(p.get("B4"))
    z = num(p.get("F21"))
    if z:
        d["CUT"] = int(z)
    e1 = num(p.get("E1"))
    if e1 and typ in ("chamfer", "engrave", "drill", "center"):
        d["T_ANGLE"] = round(2 * e1, 4) if typ in ("chamfer", "engrave") else e1
    b5 = num(p.get("B5"))
    if b5:
        d["DOC"] = (d["DOC"] + f" (Gesamtlänge {b5:g})").strip()
    d["DIN4000"] = {"NSM": rec["nsm"], **{k: v for k, v in p.items() if text(v)}}
    notes.append(_t(MEASURE_L))
    return d, notes


MEASURE_L = N_("Länge L messen (nicht in den Herstellerdaten)")

# Felder, die ein erneuter Import aktualisiert (Länge, Korrekturen, Standzeit bleiben)
UPDATE_FIELDS = ("TYPE", "ORDER", "MFR", "DOC", "R", "R2", "LCUTS", "LU", "ANGLE", "PITCH", "NMAX", "CUT",
                 "T_ANGLE", "DIN4000")


def import_files(db, paths, first: int | None = None) -> list[tuple[int, str, list]]:
    """Dateien in die Werkzeugdatenbank übernehmen. Gleiche Bestellnummer + Hersteller -> Werkzeug wird
    aktualisiert, sonst neues Werkzeug ab Nummer ``first`` (nächste freie). -> [(T, "neu"/"aktualisiert", Hinweise)]"""
    from .tooldb import new_tool

    done = []
    nxt = first or db.free_number()
    for path in paths:
        recs = parse(path)
        for rec in recs:
            d, notes = to_tool(rec)
            match = [t for t, x in db.tools.items()
                     if x.get("ORDER") and x.get("ORDER") == d["ORDER"] and (x.get("MFR") or "") == d["MFR"]]
            if match:
                t = match[0]
                for k in UPDATE_FIELDS:
                    if k in d:
                        db.tools[t][k] = d[k]
                done.append((t, "aktualisiert", [n for n in notes if n != _t(MEASURE_L)]))
                continue
            t = db.free_number(nxt)
            if d["NAME"] in db.names():
                d["NAME"] = f"{d['NAME']}_{t}"
            db.add(new_tool(t, **d))
            nxt = t + 1
            done.append((t, "neu", notes))
    return done


def describe(rec: dict) -> str:
    p = rec["props"]
    bld = text(p.get("BLD"))
    return f"{rec['manufacturer']} {text(p.get('J21')) or rec['id']} – {BLD_82_NAMES.get(bld, rec['nsm'])}"


if __name__ == "__main__":  # python -m cyclo.din4000 datei.xml
    import json
    import sys

    for f in sys.argv[1:]:
        for r in parse(f):
            tool, hints = to_tool(r)
            tool.pop("DIN4000")
            print(os.path.basename(f), json.dumps(tool, ensure_ascii=False), hints)
