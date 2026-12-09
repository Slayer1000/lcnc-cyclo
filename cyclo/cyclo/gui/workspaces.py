"""Arbeitsbereiche: Positionen, Status, Datei öffnen, Werkzeugtabelle, Startmenü."""

from __future__ import annotations

from ..i18n import _t

import os

from PyQt5.QtCore import QDir, Qt, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QComboBox, QFileSystemModel, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QSplitter, QStackedWidget,
    QTabWidget, QTreeView, QVBoxLayout, QWidget,
)

from .frame import Workspace
from .icons import icon

MONO = QFont("DejaVu Sans Mono")


# ------------------------------------------------------------------ Positionen
class PositionsWS(Workspace):
    title = _t("Positionen")
    key = "positions"
    MODES = [("IST", "actual"), ("SOLL", "commanded"), ("REFIST", "machine"), ("RESTW", "dtg")]

    def __init__(self, ctrl, compact=False):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.mode = QComboBox()
        for name, _ in self.MODES:
            self.mode.addItem(_t(name))
        self.preset_lbl = QLabel()
        self.preset_lbl.setToolTip(_t("Aktiver Bezugspunkt (Zeile der Bezugspunkttabelle / LinuxCNC-Nullpunkt)"))
        self.head_tools.addWidget(self.preset_lbl)
        self.head_tools.addWidget(self.mode)
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(12, 8, 12, 8)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(2)
        self.rows = {}
        size = 20 if compact else 30
        for r, ax in enumerate(ctrl.axes):
            name = QLabel(ax)
            name.setFont(QFont("DejaVu Sans", size - 4, QFont.Bold))
            name.setFixedWidth(46)
            name.setAlignment(Qt.AlignCenter)
            ref = QLabel()
            ref.setFixedWidth(22)
            val = QLabel("0.000")
            f = QFont(MONO)
            f.setPointSize(size)
            val.setFont(f)
            val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            unit = QLabel("°" if ax in "ABC" else "mm")
            unit.setStyleSheet("color: gray")
            grid.addWidget(name, r, 0)
            grid.addWidget(ref, r, 1)
            grid.addWidget(val, r, 2)
            grid.addWidget(unit, r, 3)
            self.rows[ax] = (name, ref, val)
        grid.setColumnStretch(2, 1)
        lay.addLayout(grid)
        lay.addSpacing(8)
        info = QHBoxLayout()
        self.lbl_t = QLabel()
        self.lbl_s = QLabel()
        self.lbl_f = QLabel()
        for w in (self.lbl_t, self.lbl_s, self.lbl_f):
            w.setFont(QFont(MONO.family(), 13))
            info.addWidget(w)
        lay.addLayout(info)
        lay.addStretch(1)

    def on_state(self, st):
        g = f"G5{3 + st.g5x_index}" if st.g5x_index <= 6 else f"G59.{st.g5x_index - 6}"
        self.preset_lbl.setText(f"⌖ {st.g5x_index - 1} ({g})  ")
        attr = self.MODES[self.mode.currentIndex()][1]
        values = getattr(st, attr)
        for ax, (name, ref, val) in self.rows.items():
            i = "XYZABCUVW".index(ax)
            val.setText(f"{values[i]:+.3f}" if ax in "XYZUVW" else f"{values[i]:+.3f}")
            homed = st.homed[i]
            ref.setText("" if homed else "⊘")
            ref.setToolTip(_t("Referenziert") if homed else _t("Nicht referenziert"))
            ref.setStyleSheet("color: #e8a317; font-size: 16pt")
        self.lbl_t.setText(f"T {st.tool}   L {st.tool_length:.3f}")
        dirs = {1: "M3", -1: "M4", 0: "M5"}
        self.lbl_s.setText(f"S {st.spindle_speed:.0f}  {dirs.get(st.spindle_dir, '')}")
        self.lbl_f.setText(f"F {st.feed_rate:.0f} mm/min")


# ------------------------------------------------------------------ Status
class StatusWS(Workspace):
    title = _t("Status")
    key = "status"

    def __init__(self, ctrl):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(4, 4, 4, 4)
        tabs = QTabWidget()
        lay.addWidget(tabs)
        self.tabs = tabs
        self._pages = None
        self.fields = {}

        def form(names):
            w = QWidget()
            fl = QFormLayout(w)
            for key, label in names:
                v = QLabel("-")
                v.setFont(QFont(MONO.family(), 11))
                v.setTextInteractionFlags(Qt.TextSelectableByMouse)
                fl.addRow(label, v)
                self.fields[key] = v
            return w

        tabs.addTab(form([("prog", _t("Programm")), ("interp", _t("Zustand")), ("mode", _t("Betriebsart")),
                          ("datum", _t("Bezugspunkt")), ("ov", _t("Overrides")), ("tcp", _t("TCPM / Kinematik")),
                          ("backend", _t("Steuerung"))]), _t("Übersicht"))
        tabs.addTab(form([("pos_act", _t("IST")), ("pos_cmd", _t("SOLL")), ("pos_ref", _t("REFIST")), ("pos_dtg", _t("RESTW"))]), "POS")
        tabs.addTab(form([("tool", _t("Werkzeug")), ("tool_l", _t("Länge L")), ("spindle", _t("Spindel"))]), "TOOL")
        tabs.addTab(form([("gcodes", _t("Aktive G")), ("mcodes", _t("Aktive M"))]), "CYC/GM")

    def attach_pages(self, mgr):
        """Eigene Seiten (gui/pages.py) – es gibt sie nur einmal, sie wandern in den sichtbaren Status."""
        self._pages = mgr
        if self.isVisible():
            mgr.attach(self.tabs)

    def showEvent(self, e):
        super().showEvent(e)
        if self._pages is not None:
            self._pages.attach(self.tabs)

    def on_state(self, st):
        f = self.fields
        f["prog"].setText(os.path.basename(st.program) or "-")
        f["interp"].setText({"idle": _t("Bereit"), "reading": _t("läuft"), "paused": _t("unterbrochen"),
                             "waiting": _t("wartet")}.get(st.interp, st.interp))
        f["mode"].setText({"manual": _t("Manuell"), "auto": _t("Programmlauf"), "mdi": "MDI"}.get(st.task_mode, ""))
        g = f"G5{3 + st.g5x_index}" if st.g5x_index <= 6 else f"G59.{st.g5x_index - 6}"
        f["datum"].setText(f"{st.g5x_index - 1} ({g})" + (f"  ROT {st.rotation_xy:+.3f}°" if st.rotation_xy else ""))
        f["ov"].setText(f"F {st.feed_override * 100:.0f}%   FMAX {st.rapid_override * 100:.0f}%   "
                        f"S {st.spindle_override * 100:.0f}%")
        f["tcp"].setText(_t("TCP aktiv (M128)") if st.tcp else _t("aus"))
        f["backend"].setText(st.backend_name)

        def axes(vals):
            return "  ".join(f"{a}{vals['XYZABCUVW'.index(a)]:+.3f}" for a in st.axes)

        f["pos_act"].setText(axes(st.actual))
        f["pos_cmd"].setText(axes(st.commanded))
        f["pos_ref"].setText(axes(st.machine))
        f["pos_dtg"].setText(axes(st.dtg))
        f["tool"].setText(f"T{st.tool}")
        f["tool_l"].setText(f"{st.tool_length:.3f}")
        f["spindle"].setText(f"S{st.spindle_speed:.0f}  Dir {st.spindle_dir:+d}")
        f["gcodes"].setText(st.gcodes or "-")
        f["mcodes"].setText(st.mcodes or "-")


# ------------------------------------------------------------------ Dateien
class FilesWS(Workspace):
    """Dateiverwaltung mit mehreren Ablagen (Programme, Server, Beispiele …) als Knöpfe über dem Baum.

    Ablagen: [DISPLAY] PROGRAM_PREFIX ("Programme"), beliebig viele ``[CYCLO_FILES] ROOT = Name | Pfad``
    und die mitgelieferten Beispiele (``[CYCLO_FILES] EXAMPLES = 0`` blendet sie aus).
    """

    title = _t("Datei öffnen")
    key = "files"
    openRequested = pyqtSignal(str)
    selectRequested = pyqtSignal(str)

    def __init__(self, ctrl, root, roots=None):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(4, 4, 4, 4)
        self.roots = list(roots or [(_t("Programme"), root)])
        self.root_bar = QHBoxLayout()
        self.root_bar.setSpacing(6)
        self.root_buttons = {}
        for name, path in self.roots:
            b = QPushButton(name)
            b.setCheckable(True)
            b.setMinimumHeight(34)
            b.setToolTip(path)
            b.clicked.connect(lambda _=False, p=path: self.set_root(p))
            self.root_bar.addWidget(b)
            self.root_buttons[path] = b
        self.root_bar.addStretch(1)
        self.path_label = QLabel()
        self.path_label.setStyleSheet("color: gray")
        self.root_bar.addWidget(self.path_label)
        lay.addLayout(self.root_bar)
        self.model = QFileSystemModel()
        self.model.setNameFilters(["*.h", "*.H", "*.ngc", "*.nc", "*.tbl", "*.txt"])
        self.model.setNameFilterDisables(False)
        self.model.setFilter(QDir.AllDirs | QDir.Files | QDir.NoDotAndDotDot)
        self.tree = QTreeView()
        self.tree.setModel(self.model)
        self.tree.setColumnWidth(0, 320)
        self.tree.doubleClicked.connect(lambda idx: self._emit_open(idx))
        # links: Favoriten, Zuletzt, Papierkorb, Ordner; rechts: Baum oder Liste
        self.nav = QListWidget()
        self.nav.setMaximumWidth(220)
        self.nav.setStyleSheet("QListWidget::item { padding: 8px 4px; }")
        for key, text in (("tree", _t("📁 Ordner")), ("fav", _t("★ Favoriten")), ("recent", _t("🕘 Letzte Dateien")),
                          ("trash", _t("🗑 Papierkorb")), ("share", _t("⇄ Tauschlaufwerk"))):
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, key)
            self.nav.addItem(it)
        self.nav.currentItemChanged.connect(lambda it, _p=None: self.show_view(it.data(Qt.UserRole) if it else "tree"))
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self._list_open)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.tree)
        self.stack.addWidget(self.list)
        from .. import netshare
        from .sharews import ShareView

        self.share_view = ShareView(ctrl, getattr(ctrl, "share", None) or (lambda: netshare.Share()))
        self.share_view.openRequested.connect(self.openRequested.emit)
        self.stack.addWidget(self.share_view)
        split = QSplitter()
        split.addWidget(self.nav)
        split.addWidget(self.stack)
        split.setStretchFactor(1, 1)
        lay.addWidget(split, 1)
        self.view = "tree"
        self.root = None
        self.set_root(root)
        self.nav.setCurrentRow(0)

    # Ansichten ------------------------------------------------------------
    @property
    def store(self):
        return getattr(self.ctrl, "filestore", None)

    def show_view(self, key):
        self.view = key
        if key == "share":
            self.stack.setCurrentWidget(self.share_view)
            self.share_view.refresh()
            return
        if key == "tree" or self.store is None:
            self.stack.setCurrentWidget(self.tree)
            return
        self.list.clear()
        if key == "trash":
            for e in self.store.trash():
                name = e["name"].split("_", 1)[-1]
                it = QListWidgetItem(f"{name}    ← {os.path.dirname(e['origin'])}    ({e.get('deleted', '')[:16].replace('T', ' ')})")
                it.setData(Qt.UserRole, e["name"])
                self.list.addItem(it)
        else:
            for p in (self.store.favorites if key == "fav" else self.store.recent):
                it = QListWidgetItem(("★ " if self.store.is_favorite(p) else "") + os.path.basename(p)
                                     + f"    {os.path.dirname(p)}")
                it.setData(Qt.UserRole, p)
                if not os.path.exists(p):
                    it.setForeground(Qt.gray)
                self.list.addItem(it)
        self.stack.setCurrentWidget(self.list)

    def _list_open(self, it):
        p = it.data(Qt.UserRole)
        if self.view in ("fav", "recent") and os.path.isfile(p):
            self.openRequested.emit(p)

    def _selected(self):
        if self.view == "tree":
            return self.current_path()
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _notify(self, kind, text):
        if self.ctrl is not None:
            self.ctrl.notify(kind, text)

    def toggle_favorite(self):
        p = self._selected()
        if not p or self.view == "trash" or self.store is None:
            return
        on = self.store.toggle_favorite(p)
        self._notify("info", (_t("Favorit: {0}") if on else _t("Kein Favorit mehr: {0}")).format(os.path.basename(p)))
        self.show_view(self.view)

    def delete_current(self):
        p = self._selected()
        if not p or self.view == "trash" or self.store is None or not os.path.exists(p):
            return
        if QMessageBox.question(self, _t("Löschen"), _t("„{0}“ in den Papierkorb verschieben?").format(
                os.path.basename(p))) != QMessageBox.Yes:
            return
        try:
            self.store.delete(p)
        except OSError as e:
            self._notify("error", str(e))
            return
        self._notify("info", _t("{0} liegt im Papierkorb").format(os.path.basename(p)))
        self.show_view(self.view)

    def restore_current(self):
        if self.view != "trash" or self.store is None:
            self.nav.setCurrentRow(3)
            return
        it = self.list.currentItem()
        if not it:
            return
        try:
            dst = self.store.restore(it.data(Qt.UserRole))
        except (OSError, KeyError) as e:
            self._notify("error", str(e))
            return
        self._notify("info", _t("Wiederhergestellt: {0}").format(dst))
        self.show_view("trash")

    def empty_trash(self):
        if self.store is None or not self.store.trash():
            return
        if QMessageBox.question(self, _t("Papierkorb leeren"), _t(
                "{0} Einträge endgültig löschen? Das lässt sich nicht rückgängig machen.").format(
                len(self.store.trash()))) != QMessageBox.Yes:
            return
        n = self.store.empty_trash()
        self._notify("info", _t("Papierkorb geleert ({0})").format(n))
        self.show_view(self.view)

    # Tauschlaufwerk ---------------------------------------------------------
    def share_fetch(self):
        if self.view != "share":
            self.nav.setCurrentRow(4)
            self._notify("info", _t("Datei(en) auf dem Server wählen, dann „Vom Server holen“"))
            return
        self.share_view.fetch()

    def share_upload(self):
        p = self._selected() if self.view in ("tree", "fav", "recent") else None
        self.share_view.upload(p if p and os.path.isfile(p) else None)

    @staticmethod
    def _reachable(path, timeout=3):
        """Netzlaufwerke können hängen, wenn der Server aus ist – darum mit Zeitlimit prüfen."""
        import subprocess

        try:
            return subprocess.run(["test", "-d", path], timeout=timeout).returncode == 0
        except subprocess.TimeoutExpired:
            return False
        except OSError:
            return os.path.isdir(path)

    def set_root(self, path):
        if not self._reachable(path):
            if self.ctrl is not None:
                self.ctrl.notify("error", _t('Ordner nicht erreichbar: {0}').format(path))
            if self.root in self.root_buttons:
                self.root_buttons[self.root].setChecked(True)
            for p, b in self.root_buttons.items():
                b.setChecked(p == self.root)
            return False
        self.root = path
        if getattr(self, "view", "tree") != "tree":
            self.nav.setCurrentRow(0)
        self.model.setRootPath(path)
        self.tree.setRootIndex(self.model.index(path))
        self.path_label.setText(path)
        for p, b in self.root_buttons.items():
            b.setChecked(p == path)
        return True

    def current_path(self):
        idx = self.tree.currentIndex()
        return self.model.filePath(idx) if idx.isValid() else None

    def _emit_open(self, idx):
        p = self.model.filePath(idx)
        if os.path.isfile(p):
            self.openRequested.emit(p)


# ------------------------------------------------------------------ Startmenü
class StartMenuWS(Workspace):
    title = _t("Startmenü")
    key = "startmenu"

    def __init__(self, ctrl, modes):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(24, 24, 24, 24)
        head = QLabel("LCNC-Cyclo")
        head.setFont(QFont("DejaVu Sans", 22, QFont.Bold))
        lay.addWidget(head)
        sub = QLabel(_t("Werkstattorientierte Bedienung für LinuxCNC"))
        sub.setStyleSheet("color: gray")
        lay.addWidget(sub)
        note = QLabel(_t("Unabhängiges Projekt – keine Verbindung zu HEIDENHAIN. Auf der Maschine läuft "
                      "ausschließlich LinuxCNC-G-Code. Hinweise: Hilfe → Über LCNC-Cyclo"))
        note.setStyleSheet("color: gray; font-size: 9pt")
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addSpacing(18)
        grid = QGridLayout()
        grid.setSpacing(14)
        for i, (key, title, ic) in enumerate(modes):
            if key == "start":
                continue
            b = QPushButton(title)
            b.setIcon(icon(ic, "#1f6fc5", 48))
            b.setIconSize(b.iconSize() * 2)
            b.setMinimumSize(200, 90)
            b.setFont(QFont("DejaVu Sans", 13))
            b.clicked.connect(lambda _=False, k=key: ctrl.set_mode(k))
            grid.addWidget(b, (i - 1) // 3, (i - 1) % 3)
        lay.addLayout(grid)
        lay.addSpacing(18)
        self.info = QLabel()
        self.info.setStyleSheet("color: gray")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        lay.addStretch(1)

    def on_state(self, st):
        self.info.setText(_t('Steuerung: {0}    Achsen: {1}    INI: {2}').format(st.backend_name, st.axes, self.ctrl.ini_path or '-'))
