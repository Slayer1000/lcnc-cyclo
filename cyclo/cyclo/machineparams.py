"""Maschinenparameter: Werte der LinuxCNC-INI lesen, beschreiben und gezielt zurückschreiben.

Aufbau in zwei Stufen (wie Anwender- und Herstellerparameter an Werkstattsteuerungen):
  * Anwender – Handbetrieb, Overrides, Anzeige            (Schlüsselzahl [CYCLO_PARAMS] USER_CODE, Vorgabe 123)
  * Maschine – Bahn, Achsen, Werkzeugwechsel, Spindel    (Schlüsselzahl [CYCLO_PARAMS] MACHINE_CODE, Vorgabe 1234)

Geschwindigkeiten stehen in der INI in Einheiten pro Sekunde; angezeigt und eingegeben werden sie pro
Minute (``factor`` = 60). Die INI wird zeilengenau geändert (Kommentare und Reihenfolge bleiben), vorher
wird eine Sicherung ``<ini>.bak-JJJJMMTT-HHMMSS`` angelegt.
"""

from __future__ import annotations

from .i18n import _t

import datetime
import os
import re
import shutil
from dataclasses import dataclass

USER, MACHINE = _t("Anwender"), _t("Maschine")


@dataclass
class Param:
    level: str          # Anwender | Maschine
    group: str          # z. B. "Handbetrieb", "Achse X"
    label: str
    section: str
    key: str
    unit: str = ""
    factor: float = 1.0  # Anzeige = INI-Wert * factor
    kind: str = "float"  # float | text
    help: str = ""
    value: str | None = None      # Wert in der INI (Text) oder None = nicht gesetzt
    new: str | None = None        # geänderter Wert (Anzeige-Einheit) oder None

    @property
    def ini_ref(self):
        return f"[{self.section}] {self.key}"

    def shown(self) -> str:
        """Aktueller Wert in Anzeige-Einheit."""
        if self.new is not None:
            return self.new
        if self.value is None:
            return ""
        if self.kind == "float" and self.factor != 1.0:
            try:
                return _fmt(float(self.value) * self.factor)
            except ValueError:
                return self.value
        return self.value

    def to_ini(self, shown: str) -> str:
        if self.kind == "float":
            v = float(shown.replace(",", "."))
            return _fmt(v / self.factor)
        return shown.strip()

    def check(self, shown: str) -> str | None:
        """Fehlermeldung oder None."""
        if self.kind != "float":
            return None
        try:
            float(shown.replace(",", "."))
        except ValueError:
            return _t('{0}: keine Zahl').format(self.label)
        return None


def _fmt(v: float) -> str:
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"


# --------------------------------------------------------------------------- INI lesen / schreiben
_SEC = re.compile(r"^\s*\[([^\]]+)\]\s*$")
_KEY = re.compile(r"^(\s*)([A-Za-z0-9_]+)(\s*=\s*)(.*?)(\s*)$")


class IniText:
    """INI als Zeilenliste; findet den ersten Eintrag je Abschnitt/Schlüssel und ändert nur diese Zeile."""

    def __init__(self, path):
        self.path = path
        with open(path, encoding="utf-8", errors="replace") as f:
            self.lines = f.read().split("\n")

    def _locate(self, section, key):
        sec = None
        sec_line = None
        for i, ln in enumerate(self.lines):
            m = _SEC.match(ln)
            if m:
                sec = m.group(1).strip().upper()
                if sec == section.upper() and sec_line is None:
                    sec_line = i
                continue
            if sec == section.upper() and not ln.lstrip().startswith(("#", ";")):
                k = _KEY.match(ln)
                if k and k.group(2).upper() == key.upper():
                    return sec_line, i
        return sec_line, None

    def get(self, section, key):
        _, i = self._locate(section, key)
        if i is None:
            return None
        v = _KEY.match(self.lines[i]).group(4)
        return v.split("#")[0].strip() if v else v

    def has_section(self, section):
        return any((m := _SEC.match(ln)) and m.group(1).strip().upper() == section.upper() for ln in self.lines)

    def set(self, section, key, value):
        sec_line, i = self._locate(section, key)
        if i is not None:
            m = _KEY.match(self.lines[i])
            self.lines[i] = f"{m.group(1)}{m.group(2)}{m.group(3)}{value}"
            return
        if sec_line is None:  # Abschnitt fehlt: am Ende anlegen
            if self.lines and self.lines[-1].strip():
                self.lines.append("")
            self.lines += [f"[{section}]", f"{key} = {value}"]
            return
        # nach dem letzten Eintrag des Abschnitts einfügen
        j = sec_line + 1
        last = sec_line
        while j < len(self.lines) and not _SEC.match(self.lines[j]):
            if self.lines[j].strip():
                last = j
            j += 1
        self.lines.insert(last + 1, f"{key} = {value}")

    def save(self) -> str:
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = f"{self.path}.bak-{stamp}"
        shutil.copy2(self.path, backup)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(self.lines))
        os.replace(tmp, self.path)
        return backup


# --------------------------------------------------------------------------- Parameterliste
def build_params(ini: IniText) -> list[Param]:
    P = []

    def add(*a, **kw):
        P.append(Param(*a, **kw))

    # Anwender
    add(USER, _t("Handbetrieb"), _t("Tippvorschub (Vorgabe)"), "DISPLAY", "DEFAULT_LINEAR_VELOCITY", "mm/min", 60,
        help=_t("Vorschub beim Tippen der Linearachsen, wenn nichts anderes gewählt ist."))
    add(USER, _t("Handbetrieb"), _t("Tippvorschub höchstens"), "DISPLAY", "MAX_LINEAR_VELOCITY", "mm/min", 60,
        help=_t("Obergrenze für den Tippvorschub der Linearachsen."))
    add(USER, _t("Handbetrieb"), _t("Tippvorschub Drehachsen (Vorgabe)"), "DISPLAY", "DEFAULT_ANGULAR_VELOCITY", "°/min", 60)
    add(USER, _t("Handbetrieb"), _t("Tippvorschub Drehachsen höchstens"), "DISPLAY", "MAX_ANGULAR_VELOCITY", "°/min", 60)
    add(USER, _t("Handbetrieb"), _t("Schrittweiten"), "DISPLAY", "INCREMENTS", kind="text",
        help=_t("Auswahl beim schrittweisen Tippen, z. B. 1mm .1mm .01mm .001mm"))
    add(USER, _t("Overrides"), _t("Vorschub-Override höchstens"), "DISPLAY", "MAX_FEED_OVERRIDE", "×",
        help="1,0 = 100 %, 1,5 = 150 %")
    add(USER, _t("Overrides"), _t("Spindel-Override höchstens"), "DISPLAY", "MAX_SPINDLE_OVERRIDE", "×")
    add(USER, _t("Overrides"), _t("Spindel-Override mindestens"), "DISPLAY", "MIN_SPINDLE_OVERRIDE", "×")
    add(USER, _t("Anzeige"), _t("Positionsanzeige"), "DISPLAY", "POSITION_FEEDBACK", kind="text",
        help="ACTUAL = Istposition, COMMANDED = Sollposition")
    add(USER, _t("Anzeige"), _t("Programmordner"), "DISPLAY", "PROGRAM_PREFIX", kind="text")

    # Maschine – Bahn
    add(MACHINE, _t("Bahn"), _t("Bahngeschwindigkeit höchstens (Eilgang)"), "TRAJ", "MAX_LINEAR_VELOCITY", "mm/min", 60,
        help=_t("Begrenzt alle Bahnbewegungen, auch den Eilgang G0/FMAX. Darf die Achswerte nicht übersteigen."))
    add(MACHINE, _t("Bahn"), _t("Bahngeschwindigkeit Vorgabe"), "TRAJ", "DEFAULT_LINEAR_VELOCITY", "mm/min", 60)
    add(MACHINE, _t("Bahn"), _t("Bahnbeschleunigung höchstens"), "TRAJ", "MAX_LINEAR_ACCELERATION", "mm/s²",
        help=_t("Leer = aus den Achsen berechnet."))
    add(MACHINE, _t("Bahn"), _t("Drehachsen-Geschwindigkeit höchstens"), "TRAJ", "MAX_ANGULAR_VELOCITY", "°/min", 60)

    # Maschine – Achsen
    coords = (ini.get("TRAJ", "COORDINATES") or "XYZ").replace(" ", "").upper()
    for j, a in enumerate(coords):
        rot = a in "ABC"
        u = "°" if rot else "mm"
        g = _t('Achse {0}').format(a)
        add(MACHINE, g, _t("Eilgang (Achse höchstens)"), f"AXIS_{a}", "MAX_VELOCITY", f"{u}/min", 60,
            help=_t("Höchstgeschwindigkeit der Achse; der Eilgang ist zusätzlich durch die Bahn begrenzt."))
        add(MACHINE, g, _t("Beschleunigung"), f"AXIS_{a}", "MAX_ACCELERATION", f"{u}/s²")
        add(MACHINE, g, _t("Software-Endschalter minus"), f"AXIS_{a}", "MIN_LIMIT", u)
        add(MACHINE, g, _t("Software-Endschalter plus"), f"AXIS_{a}", "MAX_LIMIT", u)
        add(MACHINE, g, _t('Gelenk {0}: Geschwindigkeit').format(j), f"JOINT_{j}", "MAX_VELOCITY", f"{u}/min", 60)
        add(MACHINE, g, _t('Gelenk {0}: Beschleunigung').format(j), f"JOINT_{j}", "MAX_ACCELERATION", f"{u}/s²")
        add(MACHINE, g, _t('Gelenk {0}: Umkehrspiel').format(j), f"JOINT_{j}", "BACKLASH", u)
        add(MACHINE, g, _t('Gelenk {0}: Schleppfehler höchstens').format(j), f"JOINT_{j}", "FERROR", u)

    # Maschine – Werkzeugwechsel, Spindel
    if ini.has_section("CHANGE_POSITION"):
        for k in ("X", "Y", "Z"):
            add(MACHINE, _t("Werkzeugwechsel"), _t('Wechselposition {0}').format(k), "CHANGE_POSITION", k, "mm",
                help=_t("Maschinenkoordinate, die beim Werkzeugwechsel angefahren wird."))
    for s in ("SPINDLE_0",):
        if ini.has_section(s):
            add(MACHINE, _t("Spindel"), _t("Drehzahl höchstens"), s, "MAX_FORWARD_VELOCITY", "1/min",
                help=_t("Leer = keine Begrenzung durch LinuxCNC."))
            add(MACHINE, _t("Spindel"), _t("Drehzahl mindestens"), s, "MIN_FORWARD_VELOCITY", "1/min")

    for p in P:
        p.value = ini.get(p.section, p.key)
    return P


def apply(ini: IniText, params: list[Param]) -> list[Param]:
    """Geänderte Werte in die INI übernehmen (ohne zu speichern). Liefert die geänderten Parameter."""
    changed = []
    for p in params:
        if p.new is None or p.new == p.shown_original():
            continue
        if p.new.strip() == "" and p.value is None:
            continue
        ini.set(p.section, p.key, p.to_ini(p.new))
        changed.append(p)
    return changed


def _shown_original(self: Param) -> str:
    keep, self.new = self.new, None
    try:
        return self.shown()
    finally:
        self.new = keep


Param.shown_original = _shown_original
