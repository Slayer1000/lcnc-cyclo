"""Matrixtastatur (TE 420 über Arduino Giga, ``firmware/te420_giga``).

Die Tastatur ist ein USB-Verbundgerät: Buchstaben, Ziffern, ENT/END/DEL und Pfeile kommen als
normale USB-Tastatur (gehen im ganzen Betriebssystem). Die Steuerungs-Funktionstasten, Betriebsarttasten
und die Override-Potis kommen als kurze Textzeilen über die serielle USB-Schnittstelle
(``/dev/cyclo-tastatur``). Diese Klasse liest sie ereignisgesteuert (QSocketNotifier, kein Polling),
erkennt Ab-/Anstecken und meldet sie als Signale.

Zuordnung Taste -> Wirkung (in der INI unter ``[CYCLO_KEYBOARD]`` änderbar)::

    action:L            Steuerungsaktion wie PC-Taste / Bildschirm-Tastatur (keys.ACTIONS)
    mode:run/single     Betriebsart[/Anwendung bzw. Variante]
    text:X              Zeichen in das Eingabefeld mit Fokus (Achstasten, Q, P, I)
    fn:help             Sonderfunktion (help, settings, calc, messages, ce, sign, actpos)
    (leer)              ohne Funktion
"""

from __future__ import annotations

from ..i18n import _t

import glob
import os
import termios
import time

from PyQt5.QtCore import QObject, QSocketNotifier, QTimer, pyqtSignal

# Tastennamen der Firmware -> Wirkung
DEFAULT_MAP = {
    # Bahnfunktionen und Programmfunktionen
    "APPR_DEP": "action:APPR DEP", "FK": "action:FK", "CHF": "action:CHF", "Linear": "action:L",
    "CR": "action:CR", "RND": "action:RND", "CT": "action:CT", "CC": "action:CC", "C": "action:C",
    "Touch_Probe": "action:TOUCH PROBE", "CYCL_DEF": "action:CYCL DEF", "CYCL_CALL": "action:CYCL CALL",
    "LBL_SET": "action:LBL SET", "LBL_CALL": "action:LBL CALL", "STOP": "action:STOP",
    "Tool_Def": "action:TOOL DEF", "Tool_Call": "action:TOOL CALL", "PGM_Call": "action:PGM CALL",
    "GOTO": "action:GOTO",
    # Betriebsarten (TE 420: Tasten links)
    "HAND": "mode:manual/jog", "Lenkrad": "mode:manual/jog", "Load_Hand": "mode:manual/mdi",
    # an der TE 420 geprüft: Load_Programm = Programmlauf Satzfolge, Load_Prog = Programmieren,
    # RUN_Prog = Programm-Test (die Namen im Sketch stammen von früher und passen nicht)
    "Load_Einzelsatz": "mode:run/single", "Load_Programm": "mode:run/auto", "Load_Prog": "mode:program",
    "RUN_Prog": "mode:program/test", "PGM_MGT": "mode:files",
    # Achs- und Zahlenblock
    "Achse_X": "text:X", "Achse_Y": "text:Y", "Achse_Z": "text:Z", "Achse_IV": "axis:3", "Achse_V": "axis:4",
    "Q_Num_Pad": "text:Q", "P_NUM_PAD": "text:P", "I_NUM_PAD": "text:I",
    "CE": "fn:ce", "+-": "fn:sign", "Zentrieren_Num_Pad": "fn:actpos",
    # Sonstige
    "HELP": "fn:help", "MOD": "fn:settings", "CALC": "fn:calc", "ERR": "fn:messages",
}

# Mit USB-Tastatur (HID) davor ist die serielle Schnittstelle nicht if00, sondern if01 o. ä.
DEVICE_GLOBS = ["/dev/cyclo-tastatur", "/dev/serial/by-id/*Arduino*Giga*", "/dev/serial/by-id/*Arduino*GIGA*"]


def find_device(configured: str | None = None) -> str | None:
    if configured and configured.lower() != "auto":
        return configured if os.path.exists(configured) else None
    for pat in DEVICE_GLOBS:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[0]
    return None


class MatrixKeyboard(QObject):
    key = pyqtSignal(str, bool)       # Name, gedrückt
    hidKey = pyqtSignal(str, bool)    # Taste, die als USB-Tastatur ging (nur Info/Test)
    pots = pyqtSignal(int, int)       # F%, S%
    connected = pyqtSignal(bool, str)
    line = pyqtSignal(str)            # jede empfangene Zeile (Tastaturtest)

    ALIVE_S = 3.5  # ohne Lebenszeichen gilt die Tastatur als getrennt

    def __init__(self, device: str | None = "auto", parent=None):
        super().__init__(parent)
        self.configured = device or "auto"
        self.fd = None
        self.path = None
        self.ident = ""
        self.notifier = None
        self.buf = b""
        self.last_rx = 0.0
        self.last_pots = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)
        self._tick()

    # ------------------------------------------------------------------ Verbindung
    @property
    def alive(self) -> bool:
        return self.fd is not None and time.monotonic() - self.last_rx < self.ALIVE_S

    def _tick(self):
        if self.fd is None:
            self.open()
        elif time.monotonic() - self.last_rx > 2 * self.ALIVE_S:
            self.close(_t("keine Antwort"))
        elif self.last_pots is None:
            self.send("S")  # Potistellung erfragen, bis sie da ist

    def open(self, path: str | None = None) -> bool:
        path = path or find_device(self.configured)
        if not path:
            return False
        try:
            fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        except OSError:
            return False
        try:
            if os.isatty(fd):
                attr = termios.tcgetattr(fd)
                attr[0] = 0                     # iflag
                attr[1] = 0                     # oflag
                attr[2] = termios.CS8 | termios.CREAD | termios.CLOCAL | termios.HUPCL
                attr[3] = 0                     # lflag: roh
                attr[4] = attr[5] = termios.B115200
                attr[6][termios.VMIN] = 0
                attr[6][termios.VTIME] = 0
                termios.tcsetattr(fd, termios.TCSANOW, attr)
                termios.tcflush(fd, termios.TCIFLUSH)
        except termios.error:
            pass
        self.fd, self.path, self.buf = fd, path, b""
        self.last_rx = time.monotonic()
        self.notifier = QSocketNotifier(fd, QSocketNotifier.Read, self)
        self.notifier.activated.connect(self._readable)
        self.send("?")
        self.connected.emit(True, path)
        return True

    def close(self, why: str = ""):
        if self.notifier is not None:
            self.notifier.setEnabled(False)
            self.notifier.deleteLater()
            self.notifier = None
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None
            self.connected.emit(False, why)
        self.last_pots = None

    def send(self, text: str):
        if self.fd is None:
            return
        try:
            os.write(self.fd, text.encode())
        except OSError:
            pass

    # ------------------------------------------------------------------ Empfang
    def _readable(self, *_):
        try:
            data = os.read(self.fd, 4096)
        except BlockingIOError:
            return
        except OSError:
            self.close("getrennt")
            return
        if not data:
            self.close("getrennt")
            return
        self.feed(data)

    def feed(self, data: bytes):
        """Bytes verarbeiten (auch für Tests ohne Gerät)."""
        self.last_rx = time.monotonic()
        self.buf += data
        while b"\n" in self.buf:
            raw, self.buf = self.buf.split(b"\n", 1)
            text = raw.decode("utf-8", "replace").strip()
            if text:
                self.handle_line(text)
        if len(self.buf) > 4096:  # Müll ohne Zeilenende
            self.buf = b""

    def handle_line(self, text: str):
        self.line.emit(text)
        kind, _, arg = text.partition(" ")
        if kind in ("D", "U"):
            self.key.emit(arg, kind == "D")
        elif kind in ("d", "u"):
            self.hidKey.emit(arg, kind == "d")
        elif kind == "P":
            try:
                f, s = (int(v) for v in arg.split())
            except ValueError:
                return
            if (f, s) != self.last_pots:
                self.last_pots = (f, s)
                self.pots.emit(f, s)
        elif kind == "I":
            self.ident = arg
            if self.last_pots is None:  # ältere Firmware verliert die Potiwerte direkt nach der Kennung
                QTimer.singleShot(50, lambda: self.send("S"))


class KeyDispatcher:
    """Wirkung einer Matrixtaste in der Oberfläche (von MainWindow aufgerufen)."""

    def __init__(self, overrides: dict[str, str] | None = None):
        self.map = dict(DEFAULT_MAP)
        for k, v in (overrides or {}).items():
            self.map[k] = v.strip()

    def target(self, name: str) -> tuple[str, str]:
        t = self.map.get(name, "")
        kind, _, arg = t.partition(":")
        return kind, arg


class KeyboardTestDialog:
    """Tastaturtest: zeigt Verbindung, Potis und jede Taste mit ihrer Wirkung (zum Prüfen der Matrix)."""

    def __new__(cls, kbd: MatrixKeyboard, dispatch: KeyDispatcher, parent=None):
        from PyQt5.QtGui import QFont
        from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QLabel, QListWidget, QVBoxLayout

        dlg = QDialog(parent)
        dlg.setWindowTitle(_t("Maschinentastatur testen"))
        dlg.resize(560, 520)
        lay = QVBoxLayout(dlg)
        state = QLabel()
        pots = QLabel(_t("Potis: –"))
        lay.addWidget(state)
        lay.addWidget(pots)
        hint = QLabel(_t("Jede Taste drücken: Steuerungstasten zeigen ihre Wirkung, Tastatur-Tasten (Buchstaben, Ziffern, "
                      "ENT …) gehen als USB-Tastatur an das Betriebssystem. Unbekannte Tasten erscheinen als "
                      "R<Zeile>C<Spalte>."))
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray")
        lay.addWidget(hint)
        lst = QListWidget()
        lst.setFont(QFont("DejaVu Sans Mono"))
        lst.setStyleSheet('font-family: "DejaVu Sans Mono", monospace;')  # gegen die Schrift aus dem Stylesheet
        lay.addWidget(lst, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)

        def upd_state(*_):
            if kbd.fd is None:
                state.setText(_t("Nicht verbunden – Gerät /dev/cyclo-tastatur fehlt (udev-Regel, Kabel, Firmware?)"))
            else:
                state.setText(_t('Verbunden: {0}   {1}').format(kbd.path, kbd.ident or ''))

        def on_key(name, down):
            if down:
                kind, arg = dispatch.target(name)
                lst.addItem(_t('Taste {0:22s} -> {1}').format(name, kind + ':' + arg if kind else _t('ohne Funktion')))
                lst.scrollToBottom()

        def on_hid(name, down):
            if down:
                lst.addItem(_t("USB   {0:22s} -> Tastatur").format(name))
                lst.scrollToBottom()

        kbd.connected.connect(upd_state)
        kbd.key.connect(on_key)
        kbd.hidKey.connect(on_hid)
        def on_pots(f, s):
            pots.setText(_t('Potis: F% {0}   S% {1}').format(f, s))

        kbd.pots.connect(on_pots)
        if kbd.last_pots:
            pots.setText(_t('Potis: F% {0}   S% {1}').format(kbd.last_pots[0], kbd.last_pots[1]))
        upd_state()
        kbd.send("?")

        def cleanup(*_):
            for sig, fn in ((kbd.connected, upd_state), (kbd.key, on_key), (kbd.hidKey, on_hid), (kbd.pots, on_pots)):
                try:
                    sig.disconnect(fn)
                except TypeError:
                    pass

        dlg.finished.connect(cleanup)
        return dlg
