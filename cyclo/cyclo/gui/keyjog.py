"""Verfahren mit der Tastatur wie in Axis.

Betriebsart Manuell: ←/→ X−/X+, ↑/↓ Y+/Y−, Bild↑/Bild↓ Z+/Z−, [ / ] 4. Achse −/+.
Solange die Taste gedrückt ist, fährt die Achse (Tippvorschub); mit Umschalt (wie Axis) oder Strg
im Eilgang. Ist im Handbetrieb eine Schrittweite gewählt, fährt jeder Tastendruck einen Schritt.

Sicherheit: Tastenwiederholung wird ignoriert, Loslassen hält an, ebenso Fokusverlust des Fensters,
ein Dialog, Wechsel der Betriebsart oder eine laufende Steuerung. Hat ein Eingabefeld den Fokus,
bleiben die Tasten beim Feld.
"""

from __future__ import annotations

from PyQt5.QtCore import QEvent, QObject, Qt, QTimer
from PyQt5.QtWidgets import (
    QAbstractSpinBox, QApplication, QComboBox, QLineEdit, QPlainTextEdit, QTextEdit,
)

KEYS = {
    Qt.Key_Left: (0, -1), Qt.Key_Right: (0, 1),
    Qt.Key_Up: (1, 1), Qt.Key_Down: (1, -1),
    Qt.Key_PageUp: (2, 1), Qt.Key_PageDown: (2, -1),
    Qt.Key_BracketLeft: (3, -1), Qt.Key_BracketRight: (3, 1),
}
FAST_MODS = Qt.ShiftModifier | Qt.ControlModifier


def _text_focus(w) -> bool:
    while w is not None:
        if isinstance(w, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)):
            return True
        if isinstance(w, QComboBox) and w.isEditable():
            return True
        w = w.parentWidget() if hasattr(w, "parentWidget") else None
    return False


class KeyJogger(QObject):
    """Anwendungsweiter Ereignisfilter für die Pfeiltasten."""

    RELEASE_MS = 60     # so lange nach dem Loslassen auf einen Wiederholungs-Druck warten

    def __init__(self, ctrl, window, parent=None):
        super().__init__(parent or window)
        self.ctrl = ctrl
        self.window = window
        self.held: dict[int, tuple] = {}         # Qt-Taste -> (Achsindex XYZABCUVW, Richtung)
        self._token: dict[int, int] = {}         # je Taste: Zähler, um verzögertes Loslassen zu verwerfen
        self.fast = False
        self.timer = QTimer(self)               # Überwachung: Betriebsart, Fokus, Steuerung
        self.timer.timeout.connect(self.check)
        self.timer.start(100)

    # ---------------------------------------------------------------- Zustand
    def enabled(self) -> bool:
        from .. import prefs

        return bool(prefs.get("key_jog"))

    def allowed(self) -> bool:
        c = self.ctrl
        if c.mode != "manual" or not self.enabled():
            return False
        if QApplication.activeModalWidget() is not None or QApplication.activePopupWidget() is not None:
            return False
        if self.window is not None and not self.window.isActiveWindow():
            return False
        st = c.backend.poll()
        return st.machine_on and st.interp == "idle" and not c.probe_busy()

    def target(self, key):
        """(Achsindex in XYZABCUVW, Richtung, Buchstabe) oder None."""
        if key not in KEYS:
            return None
        slot, d = KEYS[key]
        axes = self.ctrl.axes
        if slot >= len(axes):
            return None
        letter = axes[slot]
        return "XYZABCUVW".index(letter), d, letter

    def speed(self, letter: str) -> float:
        c = self.ctrl
        if letter in "XYZUVW":
            return max(c.jog_speed, c.rapid_mm_min) if self.fast else c.jog_speed
        return c.jog_speed if self.fast else c.jog_speed * 0.3

    # ---------------------------------------------------------------- Ereignisse
    def eventFilter(self, obj, ev):
        t = ev.type()
        if t in (QEvent.KeyPress, QEvent.KeyRelease):
            return self._key(ev, t == QEvent.KeyPress)
        if t in (QEvent.WindowDeactivate, QEvent.ApplicationDeactivate) and self.held:
            self.stop_all()
        return False

    def _key(self, ev, press: bool) -> bool:
        key = ev.key()
        if key in (Qt.Key_Shift, Qt.Key_Control):
            fast = bool(ev.modifiers() & FAST_MODS) if press else bool(
                QApplication.keyboardModifiers() & FAST_MODS & ~(
                    Qt.ShiftModifier if key == Qt.Key_Shift else Qt.ControlModifier))
            if fast != self.fast:
                self.fast = fast
                self._restart()
            return False
        tgt = self.target(key)
        if tgt is None:
            return False
        if not press:
            if key in self.held:
                if not ev.isAutoRepeat():
                    # Nicht sofort anhalten: erkennt das System die Tastenwiederholung nicht, kommen
                    # Loslassen+Drücken im Takt der Wiederholung – das gäbe Stopp/Start (Zittern).
                    # Folgt innerhalb RELEASE_MS kein neuer Druck derselben Taste, wird angehalten.
                    self._token[key] = self._token.get(key, 0) + 1
                    tok = self._token[key]
                    QTimer.singleShot(self.RELEASE_MS, lambda k=key, t=tok: self._release(k, t))
                return True
            return False
        if key in self.held:                      # Taste läuft schon (Wiederholung): nichts neu senden
            self._token[key] = self._token.get(key, 0) + 1
            return True
        if _text_focus(QApplication.focusWidget()) or not self.allowed():
            return False
        if ev.isAutoRepeat():
            return True
        idx, d, letter = tgt
        self.fast = bool(ev.modifiers() & FAST_MODS)
        c = self.ctrl
        if c.jog_step:
            c.backend.jog_incr(idx, d, self.speed(letter), c.jog_step)
            return True
        self.held[key] = (idx, d, letter)
        c.backend.jog_cont(idx, d, self.speed(letter))
        return True

    def _release(self, key, token):
        if self._token.get(key) != token or key not in self.held:
            return
        idx = self.held.pop(key)[0]
        if not any(v[0] == idx for v in self.held.values()):
            self.ctrl.backend.jog_stop(idx)

    def _restart(self):
        """Geschwindigkeit nach Umschalt/Strg anpassen."""
        for idx, d, letter in self.held.values():
            self.ctrl.backend.jog_cont(idx, d, self.speed(letter))

    def stop_all(self):
        for idx in {v[0] for v in self.held.values()}:
            self.ctrl.backend.jog_stop(idx)
        self.held.clear()

    def check(self):
        if self.held and not self.allowed():
            self.stop_all()
