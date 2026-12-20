"""Ausschalten / Neustarten (Knopf *Aus* in der Steuerungsleiste).

* Oberfläche neu starten – LinuxCNC läuft weiter; der Prozess ersetzt sich selbst (gleiche PID,
  damit das ``linuxcnc``-Skript nichts merkt). Eigene Seiten werden danach wieder mit ihren
  HAL-Signalen verbunden.
* LinuxCNC neu starten / beenden – Maschine aus, Oberfläche schließen (LinuxCNC fährt herunter),
  ein kleiner Hilfsprozess wartet auf das Ende und startet bei Bedarf neu (``lcnc-cyclo-start``,
  also mit dem optionalen Vorstart-Schritt).
* Rechner neu starten / herunterfahren – wie oben, danach der Befehl aus der INI:

      [CYCLO_SYSTEM]
      REBOOT = systemctl reboot        # Vorgabe
      POWEROFF = systemctl poweroff    # Vorgabe

Vor Herunterfahren / Neustart / Beenden fragt der Dialog (wie am Zoller), ob die Maschinendaten
gesichert werden sollen (``cyclo.backup``, INI ``[CYCLO_BACKUP] ASK``). Die Sicherung läuft erst, wenn
LinuxCNC beendet ist – dann stehen die Nullpunkte in der ``.var`` und die MDE-Datenbank ist frei.
"""

from __future__ import annotations

from ..i18n import _t

import json
import os
import shlex
import shutil
import subprocess
import sys

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QDialog, QLabel, QMessageBox, QPushButton, QVBoxLayout

from .icons import icon

ACTIONS = [
    ("gui", _t("Oberfläche neu starten"), _t("LinuxCNC läuft weiter, die Maschine bleibt eingeschaltet.")),
    ("lcnc_restart", _t("LinuxCNC neu starten"), _t("Maschine aus, LinuxCNC beenden und neu starten.")),
    ("lcnc_quit", _t("LinuxCNC beenden"), _t("Maschine aus, LinuxCNC und Oberfläche beenden.")),
    ("reboot", _t("Rechner neu starten"), _t("Maschine aus, LinuxCNC beenden, dann den Rechner neu starten.")),
    ("poweroff", _t("Rechner herunterfahren"), _t("Maschine aus, LinuxCNC beenden, dann den Rechner ausschalten.")),
]


class SystemDialog(QDialog):
    def __init__(self, parent, real: bool):
        super().__init__(parent)
        self.setWindowTitle(_t("Ausschalten / Neustart"))
        self.choice = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(8)
        head = QLabel(_t("Was soll passieren?"))
        f = head.font()
        f.setPointSize(f.pointSize() + 3)
        f.setBold(True)
        head.setFont(f)
        lay.addWidget(head)
        for key, title, hint in ACTIONS:
            b = QPushButton(icon("power", "#d23b2f" if key == "poweroff" else "#1f6fc5", 28), f"  {title}")
            b.setToolTip(hint)
            b.setMinimumHeight(52)
            b.setStyleSheet("text-align: left; padding-left: 14px")
            b.setObjectName(f"sys_{key}")
            if not real and key != "gui":
                b.setEnabled(False)
                b.setToolTip(_t("Nur mit LinuxCNC (nicht in der Simulation ohne LinuxCNC)"))
            b.clicked.connect(lambda _=False, k=key: self._pick(k))
            lay.addWidget(b)
        cancel = QPushButton(_t("Abbrechen"))
        cancel.setMinimumHeight(40)
        cancel.clicked.connect(self.reject)
        lay.addSpacing(6)
        lay.addWidget(cancel)

    def _pick(self, key):
        self.choice = key
        self.accept()


def _gui_argv():
    """Aufruf dieser Oberfläche zum Neustart (gleicher Interpreter, gleiche Argumente)."""
    a0 = sys.argv[0]
    if a0.endswith("__main__.py") or a0 == "-m":
        return [sys.executable, "-m", "cyclo"] + sys.argv[1:]
    return [sys.executable, a0] + sys.argv[1:]


def _after_exit(cmd: list[str] | None, before: list[str] | None = None):
    """Hilfsprozess: wartet, bis das linuxcnc-Skript (Elternprozess) beendet ist, dann ``before``
    (z. B. die Sicherung) und danach ``cmd``."""
    ppid = os.getppid()
    script = f"while kill -0 {ppid} 2>/dev/null; do sleep 0.5; done; sleep 1; "
    if before:
        script += f"{shlex.join(before)}; "
    script += f"exec {shlex.join(cmd)}" if cmd else "exit 0"
    subprocess.Popen(["sh", "-c", script], start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def backup_cmd(ini: str) -> list[str]:
    """Aufruf der Sicherung mit Fortschrittsfenster."""
    exe = shutil.which("cyclo-backup")
    if exe:
        return [exe, "--ini", ini, "create", "--gui"]
    from .. import CYCLO_ROOT

    return [sys.executable, os.path.join(CYCLO_ROOT, "bin", "cyclo_backup.py"), "--ini", ini, "create", "--gui"]


def question_box(win, server_path: str, last: dict):
    """Frage „Maschinendaten jetzt sichern?“ (Box, Knopf Ja, Knopf Abbrechen)."""
    import time

    if last.get("t"):
        days = (time.time() - last["t"]) / 86400
        when = time.strftime("%d.%m.%Y %H:%M", time.localtime(last["t"]))
        info = _t("Letzte Sicherung: {0} (vor {1} Tagen)").format(when, int(days)) if days >= 1 else \
            _t("Letzte Sicherung: {0}").format(when)
        if last.get("fehler"):
            info += "\n" + _t("Achtung, mit Fehler: {0}").format(last["fehler"])
    else:
        info = _t("Bisher noch keine Sicherung.")
    target = server_path or _t("nur lokal (kein Server eingetragen)")
    box = QMessageBox(win)
    box.setIcon(QMessageBox.Question)
    box.setWindowTitle(_t("Sicherung"))
    box.setText(_t("Maschinendaten jetzt sichern?"))
    box.setInformativeText(_t("Nullpunkte, Werkzeuge, Tabellen, MDE, Programme und Einstellungen – nach dem Beenden "
                              "von LinuxCNC, Ziel: {0}").format(target) + "\n\n" + info)
    yes = box.addButton(_t("Ja, sichern"), QMessageBox.YesRole)
    box.addButton(_t("Nein"), QMessageBox.NoRole)
    cancel = box.addButton(_t("Abbrechen"), QMessageBox.RejectRole)
    box.setDefaultButton(yes)
    return box, yes, cancel


def ask_backup(win, key) -> bool | None:
    """Fragen, ob gesichert werden soll. True/False, None = Ausschalten abbrechen.
    Ohne INI oder wenn für diese Aktion nicht gefragt wird: False."""
    from .. import backup, prefs

    ini = win.ctrl.ini_path
    if not ini or key == "gui":
        return False
    try:
        cfg = backup.config(backup.Ini(ini), prefs.get)
    except (OSError, KeyError):
        return False
    if key not in cfg.ask:
        return False
    box, yes, cancel = question_box(win, cfg.server_path, backup.last_backup())
    box.exec_()
    if box.clickedButton() is cancel:
        return None
    return box.clickedButton() is yes


def run(win, key, confirm=True, backup=None):
    """Gewählte Aktion ausführen (win = MainWindow). ``backup``: None = nachfragen, True/False = fest."""
    ctrl = win.ctrl
    backend = ctrl.backend
    st = backend.poll()
    if st.interp in ("reading", "paused", "waiting") and key != "gui":
        QMessageBox.warning(win, _t("Ausschalten"), _t("Es läuft ein Programm. Bitte erst abbrechen (NC-Stopp, Abbruch)."))
        return
    if key == "gui" and st.interp in ("reading", "paused", "waiting"):
        QMessageBox.warning(win, _t("Oberfläche neu starten"), _t("Während ein Programm läuft, nicht möglich."))
        return
    title = next(t for k, t, _ in ACTIONS if k == key)
    msg = next(h for k, _, h in ACTIONS if k == key)
    if confirm and QMessageBox.question(win, title, _t('{0}\n\nWirklich ausführen?').format(msg)) != QMessageBox.Yes:
        return
    if backup is None:
        backup = ask_backup(win, key)
        if backup is None:
            return
    backup = bool(backup) and key != "gui" and bool(ctrl.ini_path)

    if key == "gui":
        env = os.environ
        pages = getattr(ctrl, "pages", None)
        if pages is not None and pages.has_hal:
            from .pages import RELINK_ENV

            env[RELINK_ENV] = json.dumps(pages.links())
            try:
                pages.store.comp.exit()
            except Exception:
                pass
        if ctrl.ini_path:
            env["INI_FILE_NAME"] = ctrl.ini_path
        win.hide()
        print(_t("cyclo: Oberfläche wird neu gestartet"), file=sys.stderr)
        sess = getattr(ctrl, "session", None)
        if sess is not None:
            sess.end()  # gewollter Neustart ist kein Absturz
        os.execv(sys.executable, _gui_argv())
        return

    if st.machine_on:
        backend.machine_off()
    ini = ctrl.ini_path
    session = os.environ.get("CYCLO_SESSION_REQUEST")
    if session:  # Kiosk-Sitzung (cyclo-session) übernimmt Neustart / Herunterfahren nach dem Ende
        lines = {"lcnc_restart": "restart", "lcnc_quit": "quit"}.get(key, key)
        if key in ("reboot", "poweroff"):
            default = "systemctl reboot" if key == "reboot" else "systemctl poweroff"
            lines += "\n" + (ctrl.ini_value("CYCLO_SYSTEM", key.upper(), default) or default)
        if backup:   # cyclo-session sichert nach dem Ende von LinuxCNC, vor Neustart / Herunterfahren
            lines += "\nbackup"
        with open(session, "w") as f:
            f.write(lines + "\n")
    elif key == "lcnc_restart" and ini:
        starter = shutil.which("lcnc-cyclo-start")
        _after_exit([starter, ini] if starter else ["linuxcnc", ini], backup_cmd(ini) if backup else None)
    elif key in ("reboot", "poweroff"):
        default = "systemctl reboot" if key == "reboot" else "systemctl poweroff"
        cmd = ctrl.ini_value("CYCLO_SYSTEM", key.upper(), default) or default
        _after_exit(shlex.split(cmd), backup_cmd(ini) if backup else None)
    elif backup:
        _after_exit(None, backup_cmd(ini))
    from PyQt5.QtWidgets import QApplication

    QApplication.instance().quit()


def show(win):
    real = not win.ctrl.backend.name.startswith("Simulation")
    dlg = SystemDialog(win, real)
    dlg.setWindowModality(Qt.ApplicationModal)
    if dlg.exec_() and dlg.choice:
        run(win, dlg.choice)
