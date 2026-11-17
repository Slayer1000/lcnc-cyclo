"""Fehlerbericht-Dialog (Käfer-Knopf) und Anbindung des Bedienprotokolls an die Oberfläche."""

from __future__ import annotations

import os
import threading

from PyQt5.QtCore import QBuffer, QByteArray, QEvent, QIODevice, QObject, Qt, QTimer
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QAbstractButton, QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
    QPushButton, QTabBar, QVBoxLayout, QWidget,
)

from .. import bugreport as br
from ..i18n import _t

NAME_FILE = os.path.expanduser("~/.config/lcnc-cyclo/bugreport-name")
_CTX: dict = {}  # ctrl, win – für den Ausnahme-Hook


# ------------------------------------------------------------------ Protokoll an der Oberfläche
_KEYS = {Qt.Key_Escape: "Esc", Qt.Key_Return: "Enter", Qt.Key_Enter: "Enter", Qt.Key_Delete: "Entf",
         Qt.Key_PageUp: "Bild↑", Qt.Key_PageDown: "Bild↓"}


class _Spy(QObject):
    """Klicks auf Knöpfe/Reiter und Sondertasten mitschreiben (keine eingetippten Zeichen)."""

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.MouseButtonRelease and isinstance(obj, QWidget):
            if isinstance(obj, QAbstractButton):
                label = obj.text().replace("\n", " ").strip() or obj.toolTip() or obj.objectName()
                br.log("klick", label or type(obj).__name__)
            elif isinstance(obj, QTabBar):
                i = obj.tabAt(ev.pos())
                if i >= 0:
                    br.log("reiter", obj.tabText(i))
        elif t == QEvent.KeyPress and isinstance(obj, QWidget) and obj.hasFocus():
            k = ev.key()
            name = None
            if Qt.Key_F1 <= k <= Qt.Key_F35:
                name = f"F{k - Qt.Key_F1 + 1}"
            elif k in _KEYS:
                name = _KEYS[k]
            elif ev.modifiers() & (Qt.ControlModifier | Qt.AltModifier) and 32 <= k < 128:
                name = ("Strg+" if ev.modifiers() & Qt.ControlModifier else "Alt+") + chr(k)
            if name and not ev.isAutoRepeat():
                br.log("taste", name)
        return False


def attach(app, ctrl, win):
    """Bedienprotokoll einschalten: Oberfläche, Betriebsart, MDI, Start/Stopp, Meldungen."""
    _CTX.update(ctrl=ctrl, win=win, state=None)
    spy = _Spy(app)
    app.installEventFilter(spy)
    _CTX["spy"] = spy
    ctrl.modeChanged.connect(lambda m: br.log("modus", m))
    ctrl.stateChanged.connect(lambda st: _CTX.__setitem__("state", st))

    be = ctrl.backend
    if hasattr(be, "mdi"):
        orig_mdi = be.mdi

        def mdi(lines, *a, **k):
            br.log("mdi", " ; ".join(str(x) for x in lines)[:300])
            return orig_mdi(lines, *a, **k)

        be.mdi = mdi
    for name in ("nc_start", "nc_stop"):
        fn = getattr(ctrl, name, None)
        if fn:
            def wrap(*a, _fn=fn, _n=name, **k):
                br.log("ablauf", _n)
                return _fn(*a, **k)

            setattr(ctrl, name, wrap)
    orig_notify = ctrl.notify

    def notify(kind, text):
        br.log("meldung", f"{kind}: {str(text)[:300]}")
        return orig_notify(kind, text)

    ctrl.notify = notify


def screenshot(win) -> bytes:
    pm: QPixmap = win.grab()
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    pm.save(buf, "PNG")
    return bytes(ba)


def _program_path(ctrl) -> str:
    for d in (getattr(ctrl, "run_doc", None), getattr(ctrl, "current_doc", None)):
        p = getattr(d, "path", "") if d else ""
        if p and os.path.isfile(p):
            return p
    return ""


def _target_text() -> str:
    kind = br.target_kind(br.target_url())
    if kind == "discord":
        return _t("Der Bericht wird an den Discord-Kanal des Projekts gesendet.")
    if kind == "nextcloud":
        return _t("Der Bericht wird in die Ablage des Projekts hochgeladen.")
    return _t("Kein Empfänger eingerichtet: Der Bericht wird nur gespeichert.")


# ------------------------------------------------------------------ Dialog
class BugReportDialog(QDialog):
    def __init__(self, parent, ctrl, shot: bytes | None, kind="bericht", extra=None, log_text=None, intro=""):
        super().__init__(parent)
        self.ctrl, self.shot, self.kind, self.extra, self.log_text = ctrl, shot, kind, extra or {}, log_text
        self.setWindowTitle(_t("Fehler melden"))
        self.setMinimumWidth(720)
        lay = QVBoxLayout(self)
        if intro:
            i = QLabel(intro)
            i.setWordWrap(True)
            lay.addWidget(i)

        top = QHBoxLayout()
        self.thumb = QLabel()
        if shot:
            pm = QPixmap()
            pm.loadFromData(shot, "PNG")
            self.thumb.setPixmap(pm.scaled(300, 190, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        top.addWidget(self.thumb)
        right = QVBoxLayout()
        right.addWidget(QLabel(_t("Name (für Rückfragen, z. B. Discord-Name):")))
        self.name = QLineEdit(br._read(NAME_FILE).strip())
        right.addWidget(self.name)
        self.cb_shot = QCheckBox(_t("Bildschirmfoto mitschicken"))
        self.cb_shot.setChecked(bool(shot))
        self.cb_shot.setEnabled(bool(shot))
        right.addWidget(self.cb_shot)
        self.prog = _program_path(ctrl) if ctrl else ""
        self.cb_prog = QCheckBox(_t("NC-Programm mitschicken ({0})").format(os.path.basename(self.prog))
                                 if self.prog else _t("NC-Programm mitschicken"))
        self.cb_prog.setEnabled(bool(self.prog))
        right.addWidget(self.cb_prog)
        right.addStretch(1)
        top.addLayout(right, 1)
        lay.addLayout(top)

        lay.addWidget(QLabel(_t("Was hast du gemacht, was ist passiert, was hättest du erwartet?")))
        self.text = QPlainTextEdit()
        self.text.setMinimumHeight(140)
        lay.addWidget(self.text)
        n = len(br.pending())
        info = _target_text()
        if n:
            info += " " + _t("Noch nicht gesendete Berichte: {0} (gehen mit).").format(n)
        info += "\n" + _t("Mitgeschickt werden außerdem: Bedienprotokoll, Maschinenzustand, Version, INI und LinuxCNC-Logs.")
        self.info = QLabel(info)
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color: gray;")
        lay.addWidget(self.info)
        self.status = QLabel("")
        lay.addWidget(self.status)

        bl = QHBoxLayout()
        bl.addStretch(1)
        self.b_send = QPushButton(_t("Senden"))
        self.b_save = QPushButton(_t("Nur speichern"))
        self.b_cancel = QPushButton(_t("Abbrechen"))
        for b in (self.b_send, self.b_save, self.b_cancel):
            bl.addWidget(b)
        lay.addLayout(bl)
        self.b_send.setEnabled(bool(br.target_kind(br.target_url())))
        self.b_send.setDefault(self.b_send.isEnabled())
        self.b_send.clicked.connect(lambda: self._finish(send=True))
        self.b_save.clicked.connect(lambda: self._finish(send=False))
        self.b_cancel.clicked.connect(self.reject)
        self._result = None
        self.path = ""

    def _build(self) -> str:
        name = self.name.text().strip()
        try:
            os.makedirs(os.path.dirname(NAME_FILE), exist_ok=True)
            with open(NAME_FILE, "w", encoding="utf-8") as f:
                f.write(name)
        except OSError:
            pass
        return br.build_report(
            text=self.text.toPlainText().strip(), kind=self.kind,
            screenshot=self.shot if self.cb_shot.isChecked() else None,
            state=_CTX.get("state"), ini_path=getattr(self.ctrl, "ini_path", None) if self.ctrl else None,
            program_path=self.prog if self.cb_prog.isChecked() else None,
            extra=self.extra, log_text=self.log_text, reporter=name)

    def _finish(self, send: bool):
        self.path = self._build()
        if not send:
            QMessageBox.information(self, _t("Fehler melden"),
                                    _t("Bericht gespeichert:\n{0}").format(self.path))
            return self.accept()
        for b in (self.b_send, self.b_save, self.b_cancel):
            b.setEnabled(False)
        self.status.setText(_t("Sende…"))
        threading.Thread(target=lambda: setattr(self, "_result", br.send_pending()), daemon=True).start()
        self._timer = QTimer(self, interval=200, timeout=self._check)
        self._timer.start()

    def _check(self):
        if self._result is None:
            return
        self._timer.stop()
        sent, left, msg = self._result
        if left == 0:
            QMessageBox.information(self, _t("Fehler melden"), _t("Danke, der Bericht ist angekommen."))
        else:
            QMessageBox.warning(self, _t("Fehler melden"),
                                _t("{0}\n\nDer Bericht liegt in {1} und wird beim nächsten Senden mitgeschickt.")
                                .format(msg, br.REPORT_DIR))
        self.accept()


def open_report(win, ctrl, **kw):
    shot = screenshot(win) if win is not None else None  # vor dem Dialog, damit er nicht drauf ist
    br.log("bericht", "Fehlerbericht geöffnet")
    BugReportDialog(win, ctrl, shot, **kw).exec_()


def report_exception(text: str, title: str, value):
    """Aus dem Ausnahme-Hook: Hinweis mit Knopf zum Melden."""
    br.log("ausnahme", text.strip().splitlines()[-1][:300])
    win, ctrl = _CTX.get("win"), _CTX.get("ctrl")
    box = QMessageBox(QMessageBox.Warning, title,
                      _t("{0}\n\nDie Oberfläche läuft weiter.").format(value), parent=win)
    b = box.addButton(_t("Fehler melden…"), QMessageBox.AcceptRole)
    box.addButton(QMessageBox.Close)
    box.exec_()
    if box.clickedButton() is b:
        open_report(win, ctrl, kind="fehler", extra={"ausnahme": text})


def offer_crash(win, ctrl, crashed: dict):
    """Beim Start: letzte Sitzung ist nicht sauber zu Ende gegangen."""
    extra = {"ausnahme": crashed.get("absturz", "")[-4000:], "abgestuerzt_seit": crashed.get("zeit", "")}
    dlg = BugReportDialog(
        win, ctrl, None, kind="absturz", extra=extra, log_text=crashed.get("protokoll", ""),
        intro=_t("Die letzte Sitzung (gestartet {0}) wurde nicht sauber beendet. Das Bedienprotokoll bis "
                 "dahin ist gesichert. Magst du kurz beschreiben, was zuletzt passiert ist?").format(crashed.get("zeit", "")))
    dlg.exec_()
