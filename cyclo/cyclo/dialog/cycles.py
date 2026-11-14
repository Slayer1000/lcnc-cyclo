"""Zyklus-Registry.

Die Parameterlisten aller TNC7-Zyklen stammen aus ``data/zyklen_tnc7.json``. Die Datei
wird mit ``tools/extract_cycles.py`` aus dem Zyklen-Handbuch erzeugt und enthält nur Fakten:
Dialogfrage, Eingabebereich, inkremental/absolut, Kurzname und Beispielwert.

Umsetzung (``impl``):
  * "ngc":    Zyklus als LinuxCNC-Unterprogramm cyclo/ngc/cyclo_cyclNNN.ngc (liest #<_qNNN>
              zur Laufzeit).
  * "python": Bahn wird beim Übersetzen berechnet (cyclegen.py) und als eingebettetes
              O-Unterprogramm relativ zur Aufrufposition ausgegeben.
  * "def":    DEF-aktiver Zyklus, wirkt im Übersetzer (Kontur, Koordinatenumrechnung).
  * None:     Parameter/Formular vorhanden, Bahnberechnung folgt.
"""

from __future__ import annotations

import re
import json
import os
from dataclasses import dataclass, field

CHAPTERS = {
    4: "Bohren",
    5: "Gewinde",
    6: "Taschen, Zapfen, Nuten, Planen",
    7: "Koordinaten-Umrechnung",
    8: "SL-Zyklen (Kontur)",
    9: "Zylinder-Mantel",
    10: "OCM",
    11: "Punktemuster",
    12: "Sonderzyklen",
    13: "Drehen",
}

# Umsetzungsstand je Zyklusnummer
IMPLEMENTED: dict[int, str] = {}


@dataclass(frozen=True)
class CycleParam:
    q: int
    label: str
    prompt: str
    default: float = 0.0
    range: str = ""
    mode: str = ""  # inkremental | absolut | ""
    options: tuple = ()

    @property
    def unit(self) -> str:
        p = self.prompt.lower()
        if "vorschub" in p:
            return "mm/min"
        if "verweilzeit" in p:
            return "s"
        if "winkel" in p or "drehlage" in p:
            return "°"
        if "faktor" in p or "anzahl" in p or "(0/1" in p or "(0-" in p or "strategie" in p:
            return ""
        return "mm"


@dataclass
class Cycle:
    number: int
    name: str
    group: str
    params: list[CycleParam] = field(default_factory=list)
    call_active: bool = True
    iso: str = ""
    chapter: int = 0

    @property
    def impl(self) -> str | None:
        return IMPLEMENTED.get(self.number)

    def param(self, q: int) -> CycleParam | None:
        return next((p for p in self.params if p.q == q), None)

    def template(self) -> str:
        """Klartext-Vorlage für "NC-Funktion einfügen"."""
        if not self.params:
            return f"CYCL DEF {self.number} {self.name}"
        lines = [f"CYCL DEF {self.number} {self.name} ~"]
        for i, p in enumerate(self.params):
            tail = " ~" if i < len(self.params) - 1 else ""
            if p.mode == "text":
                lines.append(f'  QS{p.q}="" ;{p.label}{tail}')
            else:
                lines.append(f"  Q{p.q}={_fmt_default(p.default)} ;{p.label}{tail}")
        return "\n".join(lines)


def _fmt_default(v: float) -> str:
    s = f"{v:+.4f}".rstrip("0").rstrip(".")
    return s if s not in ("+", "-") else "+0"


def _num(text: str, default=0.0) -> float:
    try:
        return float(text.replace("+", ""))
    except (ValueError, AttributeError):
        return default


# DEF-aktive Zyklen (wirken ab Definition, kein CYCL CALL)
DEF_ACTIVE = {7, 8, 9, 10, 11, 12, 13, 14, 20, 26, 32, 247, 270, 271, 800, 801}

REGISTRY: dict[int, Cycle] = {}

# Kurznamen für Q-Parameter, die nur in Zyklen mit lückenhafter Extraktion vorkommen
_EXTRA_LABELS = {436: "ZUSTELLUNG PRO UMLAUF", 513: "ZEICHENHOEHE", 514: "ZEICHENABSTAND", 515: "SCHRIFTART",
                 516: "TEXTANORDNUNG", 517: "RADIUS", 574: "MAX. TEXTLAENGE"}
_CYCLE_LABELS = {(275, 219): "NUTBREITE", (225, 367): "TEXTLAGE", (225, 202): "MAX. ZUSTELLTIEFE"}
# Beispielwerte (Zyklus, Q) wo die Übernahme aus anderen Zyklen nicht passt
_EXTRA_EXAMPLES = {(275, 219): "+12", (275, 201): "-10", (275, 202): "+3", (275, 436): "+2", (275, 338): "+0",
                   (275, 366): "+1", (275, 368): "+0.2", (275, 215): "+0", (275, 351): "+1",
                   (225, 201): "-0.5", (225, 202): "+0.5", (225, 513): "+10", (225, 514): "+0.5", (225, 516): "+0",
                   (225, 517): "+50", (225, 367): "+0", (225, 374): "+0", (225, 574): "+0", (225, 515): "+0"}


def _load():
    path = os.path.join(os.path.dirname(__file__), "data", "zyklen_tnc7.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    # Fehlende Kurznamen/Beispielwerte (Extraktion lückenhaft, z. B. 225, 275) vom
    # gleichen Q-Parameter anderer Zyklen übernehmen
    labels, examples = {}, {}
    for c in data.values():
        for p in c["params"]:
            if p["label"]:
                labels.setdefault(p["q"], p["label"])
            if p["example"]:
                examples.setdefault(p["q"], p["example"])
    labels.update(_EXTRA_LABELS)
    for key, c in data.items():
        num = int(key)
        params = [
            CycleParam(p["q"], p["label"] or _CYCLE_LABELS.get((num, p["q"])) or labels.get(p["q"], ""), p["prompt"],
                       _num(p["example"] or _EXTRA_EXAMPLES.get((num, p["q"]), examples.get(p["q"], ""))),
                       p["range"], p["mode"], tuple(tuple(o) for o in p["options"]))
            for p in c["params"]
        ]
        REGISTRY[num] = Cycle(num, re.sub(r"\s*\(Option[^)]*\)", "", c["name"]).strip(), CHAPTERS.get(c["chapter"], "Sonstige"), params,
                              call_active=num not in DEF_ACTIVE, iso=c["iso"], chapter=c["chapter"])


_load()
# 225: Gravier-Text als String-Parameter QS500 (fehlt in der Extraktion)
if 225 in REGISTRY and not REGISTRY[225].param(500):
    REGISTRY[225].params.insert(0, CycleParam(500, "GRAVIER-TEXT", "Gravier-Text?", 0.0, "max. 255 Zeichen", "text"))


def register(c: Cycle) -> Cycle:
    REGISTRY[c.number] = c
    return c


# Zyklus 200 als LinuxCNC-Unterprogramm (Laufzeit-Q-Parameter)
IMPLEMENTED[200] = "ngc"
for _n in (14, 20, 8, 9, 10, 11, 12, 13, 26, 32, 220, 221, 247, 270, 271, 1271, 1272, 1273, 1278, 1281, 1282):
    IMPLEMENTED[_n] = "def"
for _n in (201, 202, 203, 205, 206, 207, 208, 209, 240, 262, 251, 252, 253, 256, 257, 232, 233,
           21, 22, 23, 24, 25, 254, 258, 204, 241, 263, 264, 265, 267, 272, 273, 274, 277, 275, 225):
    IMPLEMENTED[_n] = "python"


# Vorlagen für Zyklen mit eigener Satzsyntax (keine Q-Parameter)
SPECIAL_TEMPLATES = {
    8: "CYCL DEF 8.0 SPIEGELUNG\nCYCL DEF 8.1 X",
    9: "CYCL DEF 9.0 VERWEILZEIT\nCYCL DEF 9.1 V.ZEIT 1",
    10: "CYCL DEF 10.0 DREHUNG\nCYCL DEF 10.1 ROT+0",
    11: "CYCL DEF 11.0 MASSFAKTOR\nCYCL DEF 11.1 SCL 1",
    12: 'CYCL DEF 12.0 PGM CALL\nCYCL DEF 12.1 PGM "TNC:\\\\NAME.h"',
    13: "CYCL DEF 13.0 ORIENTIERUNG\nCYCL DEF 13.1 WINKEL 0",
    14: "CYCL DEF 14.0 KONTUR\nCYCL DEF 14.1 KONTURLABEL 1",
    26: "CYCL DEF 26.0 MASSFAKTOR ACHSSPEZ.\nCYCL DEF 26.1 X1 Y1 CCX+0 CCY+0",
    32: "CYCL DEF 32.0 TOLERANZ\nCYCL DEF 32.1 T0.05",
}


def template_for(num: int) -> str:
    if num in SPECIAL_TEMPLATES:
        return SPECIAL_TEMPLATES[num]
    return REGISTRY[num].template()


# --------------------------------------------------------------------------- Formular-Gruppen
GROUPS = ("Geometrie", "Standard", "Erweitert", "Sicherheit")
_SAFETY_Q = {200, 203, 204, 357}
_SAFETY_W = ("SICHER", "SI.-ABSTAND", "KOOR. OBERFLAECHE", "FAHREN AUF S.", "VORHALTE", "RUECKZUG")
_STD_W = ("VORSCHUB", "ZUSTELL", "FRAESART", "FRAESRICHTUNG", "DREHZAHL", "AUFMASS", "SCHLICHT", "UEBERLAPPUNG",
          "STRATEGIE", "EINTAUCHEN", "BEARBEITUNGSUMFANG", "BEARBEITUNGS-UMFANG", "ABNAHME", "WERKZEUG",
          "KUEHLUNG", "DREHRICHTUNG", "BEARBEITUNGSART")
_GEO_W = ("TIEFE", "DURCHM", "LAENGE", "BREITE", "RADIUS", "WINKEL", "MITTE", "STEIGUNG", "LAGE", "ANZAHL",
          "STARTPUNKT", "ENDPUNKT", "ECKE", "MATERIALSTAERKE", "ABSTAND", "DREHLAGE", "ROHTEIL", "KREIS",
          "FASE", "MASS", "BEGRENZUNG", "VERSATZ", "SEITEN", "GANG", "SCHRITT", "HOEHE", "ZAEHNE", "MODUL")
_EXT_W = ("VERWEIL", "BEZUG", "SPANBRUCH", "RZ BEI", "FAKTOR", "NACHSETZEN", "SENKVORGANG", "FREIFAHR",
          "WINKEL SPINDEL", "TOLERANZ")


def param_group(p: CycleParam) -> str:
    """Gruppe im Formular wie an der TNC7: Geometrie, Standard, Erweitert, Sicherheit."""
    lab = (p.label or p.prompt).upper()
    if p.q in _SAFETY_Q:
        return "Sicherheit"
    if "VORSCHUB" in lab:
        return "Standard"
    if any(w in lab for w in _SAFETY_W):
        return "Sicherheit"
    if any(w in lab for w in _EXT_W):
        return "Erweitert"
    if any(w in lab for w in _STD_W):
        return "Standard"
    if any(w in lab for w in _GEO_W):
        return "Geometrie"
    return "Erweitert"
