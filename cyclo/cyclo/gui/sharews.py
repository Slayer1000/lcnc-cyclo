"""Dateiverwaltung → Tauschlaufwerk: Serverordner per SSH ansehen, Programme holen und zurückschreiben."""

from __future__ import annotations

import os
import threading
import time

from PyQt5.QtCore import QObject, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QAbstractItemView, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from .. import netshare
from ..i18n import _t


class _Job(QObject):
    done = pyqtSignal(object, object)    # Ergebnis, Fehlertext

    def start(self, fn):
        def run():
            try:
                res = fn()
            except (netshare.ShareError, OSError) as e:
                self.done.emit(None, str(e))
            else:
                self.done.emit(res, None)
        threading.Thread(target=run, daemon=True).start()


def _size(n: int) -> str:
    return f"{n} B" if n < 1024 else f"{n / 1024:.1f} KB" if n < 1024 * 1024 else f"{n / 1048576:.1f} MB"


LOCAL_TEXT = {"gleich": "✓", "älter": "↓", "neuer": "↑"}


class ShareView(QWidget):
    """Liste des Serverordners; Doppelklick auf Ordner wechselt hinein, auf Datei holt und öffnet sie."""

    openRequested = pyqtSignal(str)

    def __init__(self, ctrl, share_factory, client_factory=netshare.Client, parent=None):
        super().__init__(parent)
        self.ctrl = ctrl
        self.share_factory = share_factory       # () -> netshare.Share (aktuelle Einstellungen)
        self.client_factory = client_factory
        self.rel = ""
        self.busy = False                        # Übertragung läuft
        self.machine_busy = False                # Programm/MDI läuft (aus stateChanged)
        self.entries: list[netshare.Entry] = []
        self._jobs = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.up_btn = QPushButton("⬆")
        self.up_btn.setToolTip(_t("Übergeordneter Ordner"))
        self.up_btn.setMaximumWidth(44)
        self.up_btn.clicked.connect(self.go_up)
        self.where = QLabel()
        self.where.setStyleSheet("color: gray")
        self.reload_btn = QPushButton(_t("Aktualisieren"))
        self.reload_btn.clicked.connect(self.refresh)
        row.addWidget(self.up_btn)
        row.addWidget(self.where, 1)
        row.addWidget(self.reload_btn)
        lay.addLayout(row)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([_t("Name"), _t("Größe"), _t("Geändert"), _t("Lokal")])
        self.tree.setRootIsDecorated(False)
        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.setColumnWidth(0, 320)
        self.tree.setColumnWidth(1, 90)
        self.tree.setColumnWidth(2, 150)
        self.tree.itemDoubleClicked.connect(self._double)
        lay.addWidget(self.tree, 1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color: gray")
        lay.addWidget(self.status)
        self.status.setText(_t("Lokal: ✓ gleich, ↓ Server ist neuer, ↑ lokale Kopie ist neuer"))
        if ctrl is not None and hasattr(ctrl, "stateChanged"):
            ctrl.stateChanged.connect(self._on_state)

    # ---------------------------------------------------------------- Hilfen
    def _notify(self, kind, text):
        if self.ctrl is not None:
            self.ctrl.notify(kind, text)

    def _on_state(self, st):
        self.machine_busy = getattr(st, "interp", "idle") != "idle"

    def share(self) -> netshare.Share:
        return self.share_factory()

    def client(self):
        return self.client_factory(self.share())

    def _run(self, fn, done):
        job = _Job()
        self._jobs.append(job)

        def finish(res, err):
            self._jobs.remove(job)
            done(res, err)
        job.done.connect(finish)
        job.start(fn)

    def _check(self, transfer=True) -> bool:
        s = self.share()
        if not s.ok:
            self._notify("error", _t("Tauschlaufwerk nicht eingerichtet (Einstellungen → Tauschlaufwerk "
                                     "oder Befehl cyclo-tauschlaufwerk)"))
            return False
        if self.busy:
            self._notify("info", _t("Übertragung läuft noch"))
            return False
        if transfer and self.machine_busy:
            self._notify("error", _t("Programm läuft – Übertragung erst im Stillstand"))
            return False
        return True

    # ---------------------------------------------------------------- Auflisten
    def refresh(self):
        s = self.share()
        self.where.setText(f"{s.target}:{netshare.remote_join(s.path, self.rel)}" if s.host else "–")
        self.up_btn.setEnabled(bool(self.rel))
        if not self._check(transfer=False):
            self.tree.clear()
            return
        self.busy = True
        self.tree.clear()
        QTreeWidgetItem(self.tree, [_t("… wird geladen")])
        cl = self.client()
        rel = self.rel
        self._run(lambda: cl.listdir(rel), self._listed)

    def _listed(self, entries, err):
        self.busy = False
        self.tree.clear()
        if err:
            self._notify("error", _t("Tauschlaufwerk: {0}").format(err))
            QTreeWidgetItem(self.tree, [_t("Server nicht erreichbar: {0}").format(err)])
            return
        self.entries = entries
        for e in entries:
            name = ("📁 " if e.is_dir else "") + e.name
            it = QTreeWidgetItem(self.tree, [
                name, "" if e.is_dir else _size(e.size),
                time.strftime("%d.%m.%Y %H:%M", time.localtime(e.mtime)) if e.mtime else "",
                LOCAL_TEXT.get(e.local, "")])
            it.setData(0, Qt.UserRole, e)

    def go_up(self):
        if self.rel:
            self.rel = os.path.dirname(self.rel)
            self.refresh()

    def _double(self, it, _col):
        e = it.data(0, Qt.UserRole)
        if e is None:
            return
        if e.is_dir:
            self.rel = os.path.join(self.rel, e.name) if self.rel else e.name
            self.refresh()
        else:
            self.fetch([e], open_after=True)

    def selected(self) -> list:
        return [it.data(0, Qt.UserRole) for it in self.tree.selectedItems()
                if it.data(0, Qt.UserRole) is not None and not it.data(0, Qt.UserRole).is_dir]

    # ---------------------------------------------------------------- Holen
    def fetch(self, entries=None, open_after=False, confirm=True):
        entries = self.selected() if entries is None else entries
        if not entries:
            self._notify("info", _t("Datei(en) auf dem Server wählen"))
            return
        if not self._check():
            return
        newer = [e.name for e in entries if e.local == "neuer"]
        if confirm and newer and QMessageBox.question(
                self, _t("Holen"), _t("Lokale Kopie ist neuer als auf dem Server:\n{0}\n\nTrotzdem überschreiben?")
                .format("\n".join(newer))) != QMessageBox.Yes:
            return
        self.busy = True
        cl = self.client()
        rel = self.rel
        busy = lambda: self.machine_busy       # noqa: E731

        def work():
            return [cl.get(os.path.join(rel, e.name) if rel else e.name, busy) for e in entries]

        def done(paths, err):
            self.busy = False
            if err:
                self._notify("error", _t("Holen fehlgeschlagen: {0}").format(err))
            else:
                self._notify("info", _t("Geholt: {0}").format(", ".join(os.path.basename(p) for p in paths)))
                if open_after and paths:
                    self.openRequested.emit(paths[0])
            self.refresh()
        self._run(work, done)

    # ---------------------------------------------------------------- Zurückschreiben
    def upload(self, local_path: str | None = None, confirm=True):
        if not self._check():
            return
        s = self.share()
        if not local_path:
            local_path, _ = QFileDialog.getOpenFileName(self, _t("Auf Server schreiben"),
                                                        s.local if os.path.isdir(s.local) else "",
                                                        _t("NC-Programme (*.h *.H *.ngc *.nc);;Alle (*)"))
        if not local_path or not os.path.isfile(local_path):
            return
        name = os.path.basename(local_path)
        exists = any(e.name == name and not e.is_dir for e in self.entries)
        where = netshare.remote_join(s.path, self.rel)
        if confirm and QMessageBox.question(
                self, _t("Auf Server schreiben"),
                (_t("„{0}“ auf dem Server überschreiben?\n{1}") if exists else
                 _t("„{0}“ auf den Server schreiben?\n{1}")).format(name, where)) != QMessageBox.Yes:
            return
        self.busy = True
        cl = self.client()
        rel = os.path.join(self.rel, name) if self.rel else name
        busy = lambda: self.machine_busy       # noqa: E731

        def done(_res, err):
            self.busy = False
            self._notify("error" if err else "info",
                         _t("Schreiben fehlgeschlagen: {0}").format(err) if err else
                         _t("Auf Server geschrieben: {0}").format(name))
            self.refresh()
        self._run(lambda: cl.put(local_path, rel, busy), done)
