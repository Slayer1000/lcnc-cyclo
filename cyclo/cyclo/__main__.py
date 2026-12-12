"""Start von LCNC-Cyclo.

Als LinuxCNC-Display (INI: [DISPLAY] DISPLAY = lcnc-cyclo):
    cyclo -ini /pfad/maschine.ini
Ohne LinuxCNC (Oberflächen-Entwicklung, simulierte Achsen):
    python3 -m cyclo --mock
"""

from __future__ import annotations

from .i18n import _t

import argparse
import os
import sys


def install_excepthook():
    """Fehler in der Oberfläche melden statt abzubrechen.

    PyQt5 beendet das Programm bei einer nicht abgefangenen Ausnahme in einem Slot – und mit der
    Oberfläche beendet sich LinuxCNC. Stattdessen: Meldung ins Terminal und ein Hinweisfenster.
    """
    import traceback

    busy = []

    def hook(etype, value, tb):
        text = "".join(traceback.format_exception(etype, value, tb))
        print(_t("cyclo: Fehler in der Oberfläche (Programm läuft weiter):\n") + text, file=sys.stderr)
        if busy:
            return
        busy.append(1)
        try:
            from PyQt5.QtWidgets import QApplication

            if QApplication.instance():
                from .gui.bugreportdlg import report_exception

                report_exception(text, _t("Fehler in der Oberfläche"), f"{etype.__name__}: {value}")
        except Exception:
            pass
        finally:
            busy.clear()

    sys.excepthook = hook


def _gc_in_main_thread(app):
    """Garbage Collector nur im Hauptthread laufen lassen.

    Sonst kann er in einem Hintergrund-Thread (Simulationsdienst, Rechnungen) zufällig Qt-Fenster aus
    Referenzzyklen löschen – das stürzt hart ab. Automatik aus, stattdessen alle 0,5 s im Hauptthread."""
    import gc

    from PyQt5.QtCore import QTimer

    gc.disable()
    t = QTimer(app)

    def collect():
        c0, c1, c2 = gc.get_count()
        t0, t1, t2 = gc.get_threshold()
        if c0 > t0:
            gen = 2 if c2 > t2 else 1 if c1 > t1 else 0
            gc.collect(gen)

    t.timeout.connect(collect)
    t.start(500)
    app._gc_timer = t


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cyclo", description=_t("LCNC-Cyclo-Oberfläche für LinuxCNC"))
    ap.add_argument("-ini", "--ini", dest="ini", help="LinuxCNC-INI-Datei (wird von linuxcnc übergeben)")
    ap.add_argument("--mock", action="store_true", help="ohne LinuxCNC mit simulierten Achsen starten")
    ap.add_argument("--dark", action="store_true", help="Dunkelmodus")
    ap.add_argument("--font", type=int, default=11, help="Schriftgröße")
    ap.add_argument("--size", default="1600x960", help="Fenstergröße BxH oder 'full'")
    ap.add_argument("--screenshot", help="(Test) Bildschirmfoto speichern und beenden")
    ap.add_argument("--open", help="Programm im Programmieren öffnen")
    ap.add_argument("--mode", default="start", help="Start-Betriebsart")
    ap.add_argument("--lang", help="Sprache (de, en)")
    args, _rest = ap.parse_known_args(argv)

    # Sprache vor allen Oberflächenmodulen festlegen (Texte in Tabellen auf Modulebene)
    from . import i18n

    if args.lang:
        os.environ["CYCLO_LANG"] = args.lang
    i18n.init(None if args.mock else args.ini or os.environ.get("INI_FILE_NAME"))

    from PyQt5.QtCore import QTimer
    from PyQt5.QtWidgets import QApplication

    from .backend import create_backend
    from .gui import theme
    from .gui.mainwindow import Controller, MainWindow

    app = QApplication(sys.argv[:1])
    install_excepthook()
    _gc_in_main_thread(app)
    from . import bugreport

    session = None
    crashed = None
    if not (args.screenshot or os.environ.get("CYCLO_SCREENSHOT") or os.environ.get("CYCLO_NO_SESSION")):
        session = bugreport.Session()
        crashed = session.start()
        app.aboutToQuit.connect(session.end)
        # LinuxCNC beendet die Oberfläche mit SIGTERM: sauber schließen statt "Absturz" zu hinterlassen
        import signal

        signal.signal(signal.SIGTERM, lambda *_: app.quit())
        signal.signal(signal.SIGINT, lambda *_: app.quit())
        tick = QTimer(app)  # Python-Signalbehandlung braucht gelegentlich die Kontrolle
        tick.timeout.connect(lambda: None)
        tick.start(500)
    app.setApplicationName("LCNC-Cyclo")
    ini = None if args.mock else args.ini or os.environ.get("INI_FILE_NAME")
    try:
        backend = create_backend(ini, force_mock=args.mock)
    except Exception as e:  # LinuxCNC nicht erreichbar -> Simulation
        print(_t('cyclo: LinuxCNC nicht verfügbar ({0}); starte Simulation').format(e), file=sys.stderr)
        backend = create_backend(None, force_mock=True)
    if backend.name.startswith("Simulation"):
        from . import NGC_DIR, CYCLO_ROOT

        backend.subpath = [NGC_DIR]
        backend._tool_table = os.path.join(CYCLO_ROOT, "examples", "tool.tbl")
    ctrl = Controller(backend, ini, dark=args.dark)
    # Oberfläche hinter die LinuxCNC-Prozesse (task, io, halui) stellen: rechnet die Simulation,
    # bekommen diese trotzdem zuerst Rechenzeit. Der Echtzeit-Servotakt ist davon ohnehin nicht betroffen.
    try:
        os.nice(int(ctrl.ini_value("CYCLO", "NICE", "5")))
    except (OSError, ValueError):
        pass
    ctrl.session = session
    theme.apply(app, ctrl.palette, args.font)
    win = MainWindow(ctrl, args.font)
    from .gui import bugreportdlg

    bugreportdlg.attach(app, ctrl, win)
    if crashed:
        QTimer.singleShot(2000, lambda: bugreportdlg.offer_crash(win, ctrl, crashed))
    if args.size == "full":
        win.showFullScreen()
    else:
        w, h = (int(x) for x in args.size.split("x"))
        win.resize(w, h)
        win.show()
    if args.open:
        ctrl.open_in_editor(args.open)
    elif not args.mock and (start_prog := ctrl.startup_program()):
        ctrl.open_in_editor(start_prog)
    if args.mode != "start":
        ctrl.set_mode(args.mode)
    if os.environ.pop("CYCLO_TEST_GUI_RESTART", None):  # Testhilfe: Oberfläche einmal neu starten
        from .gui import system

        QTimer.singleShot(4000, lambda: system.run(win, "gui", confirm=False))
    autorun = os.environ.get("CYCLO_AUTORUN")  # Testhilfe: Programm automatisch abarbeiten
    if autorun:
        def prepare():
            backend.estop_reset()
            backend.machine_on()
            backend.home(-1)
            wait_homed()

        def wait_homed():
            st = backend.poll()
            if all(st.homed["XYZABCUVW".index(a)] for a in st.axes):
                ctrl.select_run_doc(autorun)
                QTimer.singleShot(500, ctrl.nc_start)
            else:
                QTimer.singleShot(250, wait_homed)

        QTimer.singleShot(1500, prepare)
    shot = args.screenshot or os.environ.get("CYCLO_SCREENSHOT")
    if shot:
        def snap():
            win.grab().save(shot)
            if os.environ.get("CYCLO_SCREENSHOT_QUIT", "1") == "1":
                app.quit()

        QTimer.singleShot(int(float(os.environ.get("CYCLO_SHOT_DELAY", "1.5")) * 1000), snap)
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
