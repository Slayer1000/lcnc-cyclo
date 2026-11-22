#!/usr/bin/env python3
"""Startprogramm für LinuxCNC mit LCNC-Cyclo (wird beim Bauen nach bin/lcnc-cyclo-start kopiert).

    lcnc-cyclo-start /pfad/maschine.ini

Ohne Abschnitt [CYCLO_START] in der INI startet es sofort ``linuxcnc maschine.ini``.
Mit dem Abschnitt kommt vorher ein Schritt, den jede Maschine selbst festlegt – z. B. wenn die
Antriebe erst selbst referenzieren müssen, bevor LinuxCNC (und damit EtherCAT) sie übernimmt:

    [CYCLO_START]
    MESSAGE = Maschine einschalten und Referenztaste drücken.|Wenn alle Achsen stehen: LinuxCNC starten.
    # optional: Befehl, der wiederholt läuft; Rückgabewert 0 = bereit
    CHECK = /pfad/pruefe_referenz.sh
    CHECK_PERIOD = 1.0
    # 1 = bei erfolgreicher Prüfung ohne Klick starten
    AUTO_START = 0
    TITLE = Maschine vorbereiten

``|`` in MESSAGE beginnt eine neue Zeile.
"""


import os
import re
import shutil
import subprocess
import sys


def _find_i18n():
    """Übersetzungen der Oberfläche nutzen, wenn das Paket gefunden wird (sonst Deutsch)."""
    here = os.path.dirname(os.path.realpath(__file__))
    for p in (os.path.join(here, "..", "cyclo"), os.path.join(here, "..")):
        if os.path.isfile(os.path.join(p, "cyclo", "i18n.py")):
            sys.path.insert(0, os.path.abspath(p))
            break
    try:
        from cyclo import i18n
        return i18n
    except ImportError:
        return None


_I18N = _find_i18n()


def _t(text):
    return _I18N.tr(text) if _I18N else text


def read_ini(path):
    """Einfacher INI-Leser (erster Wert je Schlüssel, Kommentare mit # oder ;)."""
    data, sec = {}, None
    with open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if not line or line[0] in "#;":
                continue
            m = re.match(r"\[([^\]]+)\]", line)
            if m:
                sec = m.group(1).strip().upper()
                data.setdefault(sec, {})
                continue
            if sec and "=" in line:
                k, v = line.split("=", 1)
                data[sec].setdefault(k.strip().upper(), v.strip())
    return data


def seed_runtime_files(ini_path):
    """Nullpunkt-, Werkzeug- und Spannmitteldatei aus der Vorlage anlegen, wenn sie fehlen.

    Diese Dateien schreibt LinuxCNC im Betrieb; im Repo liegen sie nur als ``<datei>.vorlage``,
    damit Updates (git pull) nie die Nullpunkte und Werkzeuge der Maschine überschreiben."""
    import shutil as _sh

    data = read_ini(ini_path)
    base = os.path.dirname(ini_path)
    names = [data.get("RS274NGC", {}).get("PARAMETER_FILE"), data.get("EMCIO", {}).get("TOOL_TABLE"),
             data.get("CYCLO", {}).get("FIXTURE_DB", "spannmittel.json")]
    for name in filter(None, names):
        path = os.path.join(base, os.path.expanduser(name))
        if not os.path.exists(path) and os.path.exists(path + ".vorlage"):
            _sh.copyfile(path + ".vorlage", path)
            print(_t('lcnc-cyclo-start: {0} aus Vorlage angelegt').format(name), file=sys.stderr)


def pre_start(ini_path, cfg) -> bool:
    """Hinweis/Prüfung vor dem Start. True = starten."""
    from PyQt5.QtCore import Qt, QTimer
    from PyQt5.QtGui import QFont
    from PyQt5.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    dlg = QDialog()
    dlg.setWindowTitle(cfg.get("TITLE", "LCNC-Cyclo – Maschine vorbereiten"))
    dlg.setMinimumWidth(560)
    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(24, 20, 24, 20)
    lay.setSpacing(14)
    head = QLabel(cfg.get("TITLE", "Maschine vorbereiten"))
    f = head.font()
    f.setPointSize(16)
    f.setBold(True)
    head.setFont(f)
    lay.addWidget(head)
    msg = QLabel(cfg.get("MESSAGE", "LinuxCNC starten?").replace("|", "\n"))
    msg.setWordWrap(True)
    msg.setFont(QFont(msg.font().family(), 12))
    lay.addWidget(msg)
    cfg_lbl = QLabel(_t('Konfiguration: {0}').format(ini_path), styleSheet="color: gray")
    cfg_lbl.setWordWrap(True)
    lay.addWidget(cfg_lbl)
    status = QLabel()
    status.setWordWrap(True)
    status.setFont(QFont(msg.font().family(), 12, QFont.Bold))
    lay.addWidget(status)
    row = QHBoxLayout()
    row.addStretch(1)
    cancel = QPushButton(_t("Abbrechen"))
    start = QPushButton(_t("LinuxCNC starten"))
    start.setDefault(True)
    for b in (cancel, start):
        b.setMinimumSize(170, 44)
        row.addWidget(b)
    lay.addLayout(row)
    cancel.clicked.connect(dlg.reject)
    start.clicked.connect(dlg.accept)

    check = cfg.get("CHECK", "").strip()
    auto = cfg.get("AUTO_START", "0").strip().lower() in ("1", "ja", "yes", "true")
    state = {"ok": not check}

    def run_check():
        try:
            cwd = os.path.dirname(ini_path)
            r = subprocess.run(check, shell=True, cwd=cwd if os.path.isdir(cwd) else None, timeout=10,
                               capture_output=True, text=True)
            ok, out = r.returncode == 0, (r.stdout or r.stderr).strip().splitlines()
        except Exception as e:  # Prüfbefehl fehlt / hängt
            ok, out = False, [str(e)]
        state["ok"] = ok
        detail = f" – {out[-1]}" if out else ""
        status.setText(("✔ bereit" if ok else _t("… noch nicht bereit")) + detail)
        status.setStyleSheet("color: #2e9a47" if ok else "color: #e8a317")
        start.setText(_t("LinuxCNC starten") if ok else _t("Trotzdem starten"))
        if ok and auto:
            dlg.accept()

    if check:
        t = QTimer(dlg)
        t.timeout.connect(run_check)
        t.start(int(float(cfg.get("CHECK_PERIOD", "1.0")) * 1000))
        QTimer.singleShot(0, run_check)
    dlg.setWindowFlags(dlg.windowFlags() | Qt.WindowStaysOnTopHint)
    return dlg.exec_() == QDialog.Accepted


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(argv) >= 2 else 2
    ini = os.path.abspath(os.path.expanduser(argv[1]))
    if not os.path.isfile(ini):
        print(_t('lcnc-cyclo-start: INI-Datei nicht gefunden: {0}').format(ini), file=sys.stderr)
        return 2
    if _I18N:
        _I18N.init(ini)
    seed_runtime_files(ini)
    cfg = read_ini(ini).get("CYCLO_START")
    if cfg and os.environ.get("CYCLO_SKIP_PRESTART") != "1":
        if not pre_start(ini, cfg):
            return 1
    lcnc = shutil.which("linuxcnc")
    if not lcnc:
        print(_t("lcnc-cyclo-start: 'linuxcnc' nicht gefunden (rip-environment geladen?)"), file=sys.stderr)
        return 2
    os.execv(lcnc, ["linuxcnc", ini] + argv[2:])


if __name__ == "__main__":
    sys.exit(main(sys.argv))
