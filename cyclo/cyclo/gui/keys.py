"""Tastenaktionen der Steuerungstastatur und ihre Belegung auf der PC-Tastatur.

Alle Bedienwege lösen dieselben **Aktionen** aus (Namen wie die Tasten der Steuerungstastatur):
PC-Tastatur (hier), die Bildschirm-Tastatur (Arbeitsbereich Tastatur) und später die
originale Matrixtastatur (USB/HAL), die nur noch Tastencode -> Aktion abbilden muss.

Die PC-Belegung lässt sich in der INI überschreiben, z. B.::

    [CYCLO_KEYS]
    RND = Shift+N
    CHF = F
"""

from __future__ import annotations

from ..i18n import _t

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QKeySequence

# Aktion -> (Beschriftung der Steuerungstaste, Beschreibung)
ACTIONS = {
    "APPR DEP": ("APPR\nDEP", _t("Kontur anfahren/verlassen")),
    "FK": ("FK", _t("Freie Konturprogrammierung")),
    "CHF": ("CHF", _t("Fase")),
    "L": ("L", _t("Gerade")),
    "CR": ("CR", _t("Kreisbahn mit Radius")),
    "RND": ("RND", _t("Rundung")),
    "CT": ("CT", _t("Kreisbahn tangential")),
    "CC": ("CC", _t("Kreismittelpunkt / Pol")),
    "C": ("C", _t("Kreisbahn um CC")),
    "TOUCH PROBE": ("TOUCH\nPROBE", _t("Tastsystemzyklus")),
    "CYCL DEF": ("CYCL\nDEF", _t("Zyklus definieren")),
    "CYCL CALL": ("CYCL\nCALL", _t("Zyklus aufrufen")),
    "LBL SET": ("LBL\nSET", _t("Label setzen")),
    "LBL CALL": ("LBL\nCALL", _t("Label aufrufen")),
    "STOP": ("STOP", _t("Programmhalt")),
    "TOOL DEF": ("TOOL\nDEF", _t("Werkzeug vorauswählen")),
    "TOOL CALL": ("TOOL\nCALL", _t("Werkzeug aufrufen")),
    "SPEC FCT": ("SPEC\nFCT", _t("Sonderfunktionen")),
    "PGM CALL": ("PGM\nCALL", _t("Programm aufrufen")),
    "ENT": ("ENT", _t("Eingabe übernehmen")),
    "NO ENT": ("NO\nENT", _t("Parameter weglassen")),
    "END": ("END ▢", _t("Satz beenden")),
    "DEL": ("DEL", _t("Dialog abbrechen / Satz löschen")),
    "GOTO": ("GOTO", _t("Auswahlliste / Satz ändern")),
}

# Standard-Belegung PC-Tastatur (nur im Dialog-Editor, außerhalb einer Eingabe)
DEFAULT_PC = {
    "L": "L",
    "C": "C",
    "CC": "K",
    "CR": "R",
    "CT": "T",
    "RND": "N",
    "CHF": "F",
    "APPR DEP": "A",
    "FK": "Shift+F",
    "TOOL CALL": "Shift+T",
    "TOOL DEF": "Shift+D",
    "CYCL DEF": "Shift+Z",
    "CYCL CALL": "Shift+C",
    "LBL SET": "Shift+L",
    "LBL CALL": "Shift+K",
    "STOP": "Shift+S",
    "SPEC FCT": "Shift+X",
    "PGM CALL": "Shift+P",
    "TOUCH PROBE": "Shift+B",
    "ENT": "Return",
    "NO ENT": "Shift+Return",
    "END": "End",
    "DEL": "Del",
    "GOTO": "G",
}


def _norm(seq: str) -> str:
    return QKeySequence(seq).toString(QKeySequence.PortableText)


class KeyMap:
    def __init__(self, overrides: dict[str, str] | None = None):
        self.pc = dict(DEFAULT_PC)
        for k, v in (overrides or {}).items():
            if k.upper() in ACTIONS:
                self.pc[k.upper()] = v
        self._by_seq = {_norm(v): k for k, v in self.pc.items()}
        self._by_seq[_norm("Enter")] = "ENT"
        self._by_seq[_norm("Shift+Enter")] = "NO ENT"

    def action(self, ev) -> str | None:
        """QKeyEvent -> Aktion (oder None)."""
        key = ev.key()
        if key in (Qt.Key_Shift, Qt.Key_Control, Qt.Key_Alt, Qt.Key_Meta):
            return None
        mods = int(ev.modifiers()) & int(Qt.ShiftModifier | Qt.ControlModifier | Qt.AltModifier)
        if key == Qt.Key_Enter:
            key = Qt.Key_Return
        seq = QKeySequence(mods | key).toString(QKeySequence.PortableText)
        return self._by_seq.get(seq)

    def label(self, action: str) -> str:
        seq = self.pc.get(action)
        if not seq:
            return ""
        return QKeySequence(seq).toString(QKeySequence.NativeText)
