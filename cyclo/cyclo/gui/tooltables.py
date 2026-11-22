"""Tabellen: Werkzeugverwaltung (Datenbank) und Platztabelle."""

from __future__ import annotations

import copy
import os

from PyQt5.QtCore import QSettings, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QHeaderView, QInputDialog, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QScrollArea, QSplitter, QTableWidget,
    QTableWidgetItem, QToolButton, QVBoxLayout, QWidget,
)

from ..i18n import N_, _t
from ..tooldb import FIELDS, GROUPS, TYPES, ToolDBError, guess_type, new_tool
from . import toolicons
from .frame import Workspace


def _num(text: str, typ):
    text = text.strip().replace(",", ".")
    if text == "":
        return None
    return int(float(text)) if typ is int else float(text)


def _fmt(v, typ):
    if v is None or v == "":
        return ""
    if typ is float:
        return f"{float(v):.4f}".rstrip("0").rstrip(".") if abs(float(v)) < 1e6 else str(v)
    return str(v)


class ToolDbWS(Workspace):
    """Werkzeugverwaltung: Typen links, Werkzeugliste, Formular mit Gruppen und Favoriten."""

    title = _t("Werkzeugverwaltung")
    key = "tooltable"
    changed = pyqtSignal()

    def __init__(self, ctrl):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.settings = QSettings("LCNC-Cyclo", "lcnc-cyclo")
        self.dirty = False
        self._loading = False
        if hasattr(ctrl, "toolDbChanged"):
            ctrl.toolDbChanged.connect(self._external_change)
        if hasattr(ctrl, "holderDbChanged"):
            ctrl.holderDbChanged.connect(self.holders_changed)
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(4, 4, 4, 4)
        self.info = QLabel()
        self.info.setStyleSheet("color: gray")
        lay.addWidget(self.info)
        split = QSplitter()
        # Typen
        self.types = QListWidget()
        self.types.setIconSize(QSize(28, 28))
        self.types.setMaximumWidth(230)
        it = QListWidgetItem(_t("Alle Werkzeuge"))
        it.setData(Qt.UserRole, "")
        self.types.addItem(it)
        for key, (name, _shape) in TYPES.items():
            it = QListWidgetItem(toolicons.icon(key), _t(name))
            it.setData(Qt.UserRole, key)
            self.types.addItem(it)
        self.types.currentRowChanged.connect(lambda _r: self.fill())
        split.addWidget(self.types)
        # Liste
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["T", _t("Name"), _t("Typ"), "L", "R", _t("Platz")])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setIconSize(QSize(24, 24))
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.currentCellChanged.connect(lambda r, *_: self.show_tool(self._row_tool(r)))
        self.search = QLineEdit()
        self.search.setPlaceholderText(_t("Suchen: Nummer oder Name …"))
        self.search.textChanged.connect(lambda _t_: self.fill())
        mid = QWidget()
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.addWidget(self.search)
        ml.addWidget(self.table, 1)
        split.addWidget(mid)
        # Formular
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        self.form_title = QLabel()
        self.form_title.setStyleSheet("font-weight: bold")
        top.addWidget(self.form_title, 1)
        self.only_fav = QCheckBox(_t("Nur Favoriten ★"))
        self.only_fav.setChecked(self.settings.value("tools/only_fav", False, type=bool))
        self.only_fav.toggled.connect(self._fav_filter)
        top.addWidget(self.only_fav)
        rl.addLayout(top)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.form_host = QWidget()
        self.form_lay = QVBoxLayout(self.form_host)
        self.form_lay.setContentsMargins(2, 2, 2, 2)
        scroll.setWidget(self.form_host)
        rl.addWidget(scroll, 1)
        split.addWidget(right)
        split.setSizes([200, 520, 460])
        lay.addWidget(split, 1)
        self.edits: dict[str, QWidget] = {}
        self.group_boxes: dict[str, tuple] = {}
        self._build_form()
        self.current = None
        self.fill()

    # ------------------------------------------------------------ Daten
    @property
    def db(self):
        return self.ctrl.tooldb

    def _row_tool(self, r):
        it = self.table.item(r, 0) if r >= 0 else None
        return it.data(Qt.UserRole) if it else None

    def fill(self, select=None):
        db = self.db
        flt = self.types.currentItem().data(Qt.UserRole) if self.types.currentItem() else ""
        q = self.search.text().strip().lower()
        pm = db.pocket_map()
        sel = select if select is not None else self.current
        self.table.setRowCount(0)
        for t in sorted(db.tools):
            d = db.tools[t]
            if flt and d.get("TYPE") != flt:
                continue
            if q and q not in str(t) and q not in str(d.get("NAME", "")).lower():
                continue
            r = self.table.rowCount()
            self.table.insertRow(r)
            typ = d.get("TYPE", "other")
            vals = [str(t), d.get("NAME", ""), _t(TYPES.get(typ, TYPES["other"])[0]), _fmt(d.get("L"), float),
                    _fmt(d.get("R"), float), str(pm.get(t, "–"))]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 0:
                    it.setIcon(toolicons.icon(typ))
                    it.setData(Qt.UserRole, t)
                if c in (0, 3, 4, 5):
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if d.get("TL"):
                    it.setForeground(Qt.red)
                self.table.setItem(r, c, it)
            if t == sel:
                self.table.setCurrentCell(r, 0)
        self.table.resizeColumnToContents(0)
        self.info.setText(_t("{0} Werkzeuge, {1} von {2} Plätzen belegt · Datei: {3}").format(
            len(db.tools), len(db.pockets), db.n_pockets, db.path or "–") + (_t("  · nicht gespeichert") if self.dirty else ""))
        if self.table.currentRow() < 0:
            self.show_tool(None)

    # ------------------------------------------------------------ Formular
    def _build_form(self):
        favs = set(self.settings.value("tools/fav_groups", ["tool", "geo"]) or [])
        for g, gname in GROUPS.items():
            frame = QFrame()
            frame.setFrameShape(QFrame.StyledPanel)
            fl = QVBoxLayout(frame)
            fl.setContentsMargins(6, 4, 6, 6)
            head = QHBoxLayout()
            fold = QToolButton()
            fold.setText("▾ " + _t(gname))
            fold.setStyleSheet("QToolButton { border: none; font-weight: bold; }")
            star = QToolButton()
            star.setCheckable(True)
            star.setChecked(g in favs)
            star.setText("★" if g in favs else "☆")
            star.setToolTip(_t("Gruppe als Favorit (mit „Nur Favoriten“ nur diese Gruppen zeigen)"))
            head.addWidget(fold)
            head.addStretch(1)
            head.addWidget(star)
            fl.addLayout(head)
            body = QWidget()
            form = QFormLayout(body)
            form.setContentsMargins(0, 0, 0, 0)
            for key, (grp, typ, label) in FIELDS.items():
                if grp != g:
                    continue
                if key == "TYPE":
                    w = QComboBox()
                    w.setIconSize(QSize(22, 22))
                    for k, (n, _s) in TYPES.items():
                        w.addItem(toolicons.icon(k), _t(n), k)
                    w.currentIndexChanged.connect(lambda _i, k=key: self._edited(k))
                elif key == "HOLDER":
                    w = QComboBox()
                    self._fill_holders(w)
                    w.currentIndexChanged.connect(lambda _i, k=key: self._edited(k))
                elif typ is bool:
                    w = QCheckBox()
                    w.toggled.connect(lambda _on, k=key: self._edited(k))
                else:
                    w = QLineEdit()
                    w.editingFinished.connect(lambda k=key: self._edited(k))
                self.edits[key] = w
                form.addRow(_t(label), w)
                if key == "HOLDER":
                    self._build_stickout(form)
            if g == "tech":
                self._build_presets(form)
            if g == "tool":
                self.pocket_lbl = QLabel("–")
                pb = QPushButton(_t("Platz zuweisen…"))
                pb.clicked.connect(self.assign_pocket)
                row = QHBoxLayout()
                row.addWidget(self.pocket_lbl, 1)
                row.addWidget(pb)
                form.addRow(_t("Platz"), row)
            fl.addWidget(body)
            fold.clicked.connect(lambda _=False, b=body, f=fold, n=gname: (
                b.setVisible(not b.isVisible()), f.setText(("▾ " if b.isVisible() else "▸ ") + _t(n))))
            star.toggled.connect(lambda on, s=star, gg=g: self._star(gg, s, on))
            self.form_lay.addWidget(frame)
            self.group_boxes[g] = (frame, star)
        self.form_lay.addStretch(1)
        self._fav_filter(self.only_fav.isChecked())

    PRESET_COLS = [("NAME", N_("Name")), ("WMAT", N_("Werkstoff")), ("OP", N_("Bearbeitung")), ("VC", "vc"),
                   ("FZ", "fz"), ("FN", "f/U"), ("N", "n"), ("VF", "F"), ("VF_PLUNGE", N_("F Eintauchen")),
                   ("COOLANT", N_("Kühlung"))]

    def _build_presets(self, form):
        """Schnittdaten-Presets des Werkzeugs (wie in Fusion): je Werkstoff/Bearbeitung vc, fz …"""
        from PyQt5.QtWidgets import QCompleter

        if "TMAT" in self.edits:
            names = list(getattr(getattr(self.ctrl, "cutdata", None), "tmats", []) or [])
            comp = QCompleter(names, self)
            comp.setCaseSensitivity(Qt.CaseInsensitive)
            self.edits["TMAT"].setCompleter(comp)
        lab = QLabel(_t("Schnittdaten-Presets (Werkstoff: Name, Gruppe wie N1 oder leer = alle)"))
        lab.setWordWrap(True)
        form.addRow(lab)
        self.presets = QTableWidget(0, len(self.PRESET_COLS))
        self.presets.setHorizontalHeaderLabels([_t(n) for _k, n in self.PRESET_COLS])
        self.presets.verticalHeader().hide()
        self.presets.setMinimumHeight(140)
        self.presets.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.presets.itemChanged.connect(self._preset_edited)
        form.addRow(self.presets)
        row = QHBoxLayout()
        for txt, fn in ((_t("+ Preset"), self.add_preset), (_t("− Preset"), self.del_preset)):
            b = QPushButton(txt)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        form.addRow(row)

    def _show_presets(self, d):
        if not hasattr(self, "presets"):
            return
        self._loading = True
        pr = (d or {}).get("PRESETS") or []
        self.presets.setRowCount(len(pr))
        for r, p in enumerate(pr):
            for c, (k, _n) in enumerate(self.PRESET_COLS):
                v = p.get(k)
                txt = "" if v in (None, "") else (f"{v:.4g}" if isinstance(v, float) else str(v))
                self.presets.setItem(r, c, QTableWidgetItem(txt))
        self.presets.setEnabled(d is not None)
        self._loading = False

    def _preset_edited(self, it):
        if self._loading or self.current is None:
            return
        d = self.db.tools[self.current]
        pr = d.setdefault("PRESETS", [])
        r, c = it.row(), it.column()
        if r >= len(pr):
            return
        k = self.PRESET_COLS[c][0]
        txt = it.text().strip()
        if k in ("NAME", "WMAT", "OP", "COOLANT"):
            pr[r][k] = txt
        else:
            try:
                pr[r][k] = float(txt.replace(",", ".")) if txt else None
            except ValueError:
                self.ctrl.notify("error", _t("{0}: keine Zahl").format(k))
                self._show_presets(d)
                return
        self._mark()

    def add_preset(self):
        if self.current is None:
            return
        d = self.db.tools[self.current]
        d.setdefault("PRESETS", []).append({"NAME": _t("Neu"), "WMAT": "", "OP": ""})
        self._show_presets(d)
        self._mark()

    def del_preset(self):
        if self.current is None:
            return
        r = self.presets.currentRow()
        pr = self.db.tools[self.current].get("PRESETS") or []
        if 0 <= r < len(pr):
            del pr[r]
            self._show_presets(self.db.tools[self.current])
            self._mark()

    def _star(self, g, star, on):
        star.setText("★" if on else "☆")
        favs = [k for k, (_f, s) in self.group_boxes.items() if s.isChecked()]
        self.settings.setValue("tools/fav_groups", favs)
        self._fav_filter(self.only_fav.isChecked())

    def _fav_filter(self, on):
        self.settings.setValue("tools/only_fav", bool(on))
        for g, (frame, star) in self.group_boxes.items():
            frame.setVisible(not on or star.isChecked())

    def commit_pending(self) -> bool:
        """Eingetippte, aber noch nicht übernommene Werte übernehmen. Ein Feld übernimmt seinen Wert
        sonst erst beim Verlassen – die Softkeys (z. B. Speichern) nehmen keinen Fokus an, dann ginge
        die letzte Eingabe verloren. Gibt False zurück, wenn ein Wert keine Zahl ist."""
        if self._loading or self.current is None or self.current not in self.db.tools:
            return True
        d = self.db.tools[self.current]
        pending = {}
        for key, w in self.edits.items():
            if not isinstance(w, QLineEdit) or key == "T":
                continue
            typ = FIELDS[key][1]
            if w.text().strip() != _fmt(d.get(key), typ):
                pending[key] = w.text()
        if getattr(self, "_stickout_typed", False):   # Auskraglänge getippt, Feld noch nicht verlassen
            self._stickout_edited()
        if not pending:
            return True
        for key, text in pending.items():
            typ = FIELDS[key][1]
            try:
                v = text.strip() if typ is str else _num(text, typ)
            except ValueError:
                self.ctrl.notify("error", _t("{0}: keine Zahl").format(key))
                return False
            if key == "NAME" and v and any(n == v and t != self.current for n, t in self.db.names().items()):
                self.ctrl.notify("error", _t("Der Name „{0}“ ist schon vergeben").format(v))
                return False
            if v is None or v == "":
                d.pop(key, None)
            else:
                d[key] = v
        self._mark()
        return True

    def _build_stickout(self, form):
        """Unter „Halter“: Auskraglänge = L − Halterlänge. Ohne gemessenes L: Eingabe setzt L."""
        self.stickout = QLineEdit()
        self.stickout.setPlaceholderText(_t("L − Halterlänge"))
        self.stickout.setToolTip(_t("Wie weit das Werkzeug aus dem Halter ragt (Spitze bis Halterunterkante).\n"
                                    "Eingabe setzt L = Halterlänge + Auskragung (als gerechnet markiert, "
                                    "bis L gemessen ist)."))
        self.stickout.editingFinished.connect(self._stickout_edited)
        self.stickout.textEdited.connect(lambda _t: setattr(self, "_stickout_typed", True))
        self.stickout_hint = QLabel()
        self.stickout_hint.setWordWrap(True)
        self.stickout_hint.setStyleSheet("color: #c07000")
        form.addRow(_t("Auskraglänge"), self.stickout)
        form.addRow("", self.stickout_hint)

    def _holder_len(self, d):
        db = getattr(self.ctrl, "holderdb", None)
        hid = (d or {}).get("HOLDER")
        if db is None or not hid or hid not in db.holders:
            return None
        return db.length(db.holders[hid])

    def _show_stickout(self, d):
        if not hasattr(self, "stickout"):
            return
        self._stickout_typed = False
        hl = self._holder_len(d)
        self.stickout.setEnabled(hl is not None)
        L = float((d or {}).get("L") or 0.0)
        hint = ""
        if hl is None:
            self.stickout.setText("")
        elif L > 0:
            so = L - hl
            self.stickout.setText(_fmt(round(so, 3), float))
            lc = float((d or {}).get("LCUTS") or 0.0)
            if so <= 0:
                hint = _t("Werkzeug ragt nicht aus dem Halter (L kleiner als der Halter).")
            elif lc > so + 1e-6:
                hint = _t("Auskragung kleiner als die Schneidenlänge LCUTS – Schneide steckt im Halter.")
        else:
            self.stickout.setText("")
        if d is not None and d.get("L_EST"):
            hint = (hint + "\n" if hint else "") + _t("L ist gerechnet, nicht gemessen – vor dem Fräsen messen.")
        self.stickout_hint.setText(hint)
        self.stickout_hint.setVisible(bool(hint))

    def _stickout_edited(self):
        typed, self._stickout_typed = getattr(self, "_stickout_typed", False), False
        if not typed or self._loading or self.current is None or self.current not in self.db.tools:
            return
        d = self.db.tools[self.current]
        hl = self._holder_len(d)
        text = self.stickout.text().strip()
        if hl is None or not text:
            self._show_stickout(d)
            return
        try:
            so = _num(text, float)
        except ValueError:
            self.ctrl.notify("error", _t("Auskraglänge: keine Zahl"))
            self._show_stickout(d)
            return
        L = round(hl + so, 3)
        if abs(L - float(d.get("L") or 0.0)) < 1e-9:
            return
        d["L"] = L
        d["L_EST"] = True
        self._mark()
        self.show_tool(self.current)   # erst die Felder (sonst hielte commit_pending das alte L für eine Eingabe)
        self.fill(self.current)

    def _fill_holders(self, w=None):
        w = w or self.edits.get("HOLDER")
        if w is None:
            return
        db = getattr(self.ctrl, "holderdb", None)
        w.blockSignals(True)
        w.clear()
        w.addItem(_t("– kein Halter –"), "")
        if db is not None:
            for hid in sorted(db.holders, key=lambda k: (len(k), k)):
                w.addItem(db.label(hid), hid)
        w.blockSignals(False)

    def holders_changed(self):
        self._fill_holders()
        self.show_tool(self.current)

    def show_tool(self, t):
        if t != self.current:
            self.commit_pending()
        self.current = t
        d = self.db.tools.get(t) if t is not None else None
        self._loading = True
        for key, w in self.edits.items():
            w.setEnabled(d is not None)
            typ = FIELDS[key][1]
            v = d.get(key) if d else None
            if key == "HOLDER":
                i = w.findData(v or "")
                if i < 0:   # Halter nicht (mehr) in der Datenbank
                    w.addItem(_t("{0} (fehlt)").format(v), v)
                    i = w.count() - 1
                w.setCurrentIndex(i)
            elif isinstance(w, QComboBox):
                w.setCurrentIndex(max(0, w.findData(v or "other")))
            elif isinstance(w, QCheckBox):
                w.setChecked(bool(v))
            else:
                w.setText(_fmt(v, typ))
        self._loading = False
        self._show_presets(d)
        self._show_stickout(d)
        if d is None:
            self.form_title.setText(_t("Kein Werkzeug gewählt"))
            self.pocket_lbl.setText("–")
            return
        p = self.db.pocket_of(t)
        self.form_title.setText(f"T{t}  {d.get('NAME', '')}")
        self.pocket_lbl.setText(_t("Platz {0}").format(p) if p else _t("kein Platz (nicht im Magazin)"))

    def _edited(self, key):
        if self._loading or self.current is None:
            return
        d = self.db.tools[self.current]
        w = self.edits[key]
        typ = FIELDS[key][1]
        try:
            if isinstance(w, QComboBox):
                v = w.currentData()
            elif isinstance(w, QCheckBox):
                v = w.isChecked()
            elif typ is str:
                v = w.text().strip()
            else:
                v = _num(w.text(), typ)
        except ValueError:
            self.ctrl.notify("error", _t("{0}: keine Zahl").format(key))
            self.show_tool(self.current)
            return
        if key == "T":
            if v is None or v == self.current:
                self.show_tool(self.current)
                return
            try:
                self.db.renumber(self.current, int(v))
            except ToolDBError as e:
                self.ctrl.notify("error", _t(str(e)))
                self.show_tool(self.current)
                return
            self.current = int(v)
        elif key == "NAME" and v and any(n == v and t != self.current for n, t in self.db.names().items()):
            self.ctrl.notify("error", _t("Der Name „{0}“ ist schon vergeben").format(v))
            self.show_tool(self.current)
            return
        else:
            if v is None or v == "":
                d.pop(key, None)
            else:
                d[key] = v
            if key == "L":
                d.pop("L_EST", None)   # von Hand eingetragen bzw. gemessen
        self._mark()
        if key in ("L", "HOLDER", "LCUTS", "L_EST"):
            self._show_stickout(d)
        self.fill(self.current)

    def _mark(self):
        self.dirty = True
        self.ctrl.tooldb_dirty = True
        self.changed.emit()
        # Programme sofort mit den geänderten Daten übersetzen (LinuxCNC-Tabelle erst beim Speichern)
        if not hasattr(self, "_live"):
            self._live = QTimer(self)
            self._live.setSingleShot(True)
            self._live.timeout.connect(lambda: self.ctrl.apply_tooldb(save=False))
        self._live.start(400)

    def _external_change(self):
        """Werkzeugdaten von außen geändert (Werkzeugvermessung)."""
        self._loading = True
        try:
            self.fill()
        finally:
            self._loading = False
        self.changed.emit()

    # ------------------------------------------------------------ Funktionen
    def new_tool(self):
        self.commit_pending()
        t, ok = QInputDialog.getInt(self, _t("Neues Werkzeug"), _t("Werkzeugnummer:"), self.db.free_number(), 1,
                                    99999999)
        if not ok:
            return
        if t in self.db.tools:
            self.ctrl.notify("error", _t("Die Werkzeugnummer ist schon vergeben"))
            return
        flt = self.types.currentItem().data(Qt.UserRole) if self.types.currentItem() else ""
        self.db.add(new_tool(t, TYPE=flt or "endmill"))
        self._mark()
        self.fill(t)

    def import_din4000(self):
        """Herstellerdaten (DIN-4000-XML) oder Fusion-Werkzeugbibliothek (JSON) übernehmen."""
        start = QSettings().value("tools/import_dir", os.path.expanduser("~"))
        paths, _f = QFileDialog.getOpenFileNames(
            self, _t("Werkzeugdaten importieren"), start,
            _t("Werkzeugdaten (*.xml *.XML *.json *.JSON);;DIN-4000-XML (*.xml *.XML);;"
               "Fusion-Werkzeugbibliothek (*.json *.JSON);;Alle Dateien (*)"))
        if not paths:
            return
        QSettings().setValue("tools/import_dir", os.path.dirname(paths[0]))
        first = None
        if any(not p.lower().endswith(".json") for p in paths):
            first, ok = QInputDialog.getInt(self, _t("Werkzeugdaten importieren"),
                                            _t("Neue Werkzeuge ab Nummer:"), self.db.free_number(), 1, 99999999)
            if not ok:
                return
        self.import_paths(paths, first)

    def import_paths(self, paths, first=None):
        from ..cutdata import CutDataError, import_fusion
        from ..din4000 import Din4000Error, import_files

        done, errors = [], []
        for p in paths:
            try:
                if p.lower().endswith(".json"):
                    done += import_fusion(self.db, p, None if first is None else first)
                else:
                    done += import_files(self.db, [p], first)
            except (Din4000Error, CutDataError) as e:
                errors.append(f"{os.path.basename(p)}: {e}")
        if done:
            self._mark()
            self.fill(done[0][0])
        lines = []
        for t, what, notes in done:
            d = self.db.tools[t]
            state = _t("neu") if what == "neu" else _t("aktualisiert")
            lines.append(f"T{t} {d.get('NAME', '')} ({_t(TYPES.get(d.get('TYPE'), ('?',))[0])}, "
                         f"Ø{2 * float(d.get('R') or 0):g}) – {state}")
            lines += ["    " + n for n in notes]
        lines += errors
        msg = _t("{0} Werkzeug(e) übernommen – noch nicht gespeichert.").format(len(done))
        self.ctrl.notify("error" if errors and not done else "info", msg)
        self.last_import = (done, errors)
        if not getattr(self, "quiet", False):
            QMessageBox.information(self, _t("Werkzeugdaten importieren"), msg + "\n\n" + "\n".join(lines))
        return done, errors

    def copy_tool(self):
        self.commit_pending()
        if self.current is None:
            return
        t, ok = QInputDialog.getInt(self, _t("Werkzeug kopieren"), _t("Neue Werkzeugnummer:"),
                                    self.db.free_number(self.current + 1), 1, 99999999)
        if not ok or t in self.db.tools:
            return
        d = copy.deepcopy(self.db.tools[self.current])
        d["T"] = t
        d["NAME"] = ""
        d.pop("CUR_TIME", None)
        self.db.add(d)
        self._mark()
        self.fill(t)

    def delete_tool(self):
        self.commit_pending()
        if self.current is None:
            return
        if QMessageBox.question(self, _t("Werkzeug löschen"), _t("Werkzeug {0} aus der Datenbank löschen?").format(
                self.current)) != QMessageBox.Yes:
            return
        self.db.remove(self.current)
        self.current = None
        self._mark()
        self.fill()

    def assign_pocket(self):
        self.commit_pending()
        if self.current is None:
            return
        cur = self.db.pocket_of(self.current) or self.db.free_pocket() or 1
        p, ok = QInputDialog.getInt(self, _t("Platz zuweisen"), _t("Platz für Werkzeug {0} (0 = aus dem Magazin):")
                                    .format(self.current), cur, 0, self.db.n_pockets)
        if not ok:
            return
        if p == 0:
            old = self.db.pocket_of(self.current)
            if old:
                self.db.assign(old, None)
        else:
            occ = self.db.pockets.get(p)
            if occ and occ != self.current and QMessageBox.question(
                    self, _t("Platz belegt"), _t("Auf Platz {0} steht Werkzeug {1}. Ersetzen?").format(p, occ)) \
                    != QMessageBox.Yes:
                return
            self.db.assign(p, self.current)
        self._mark()
        self.fill(self.current)
        self.show_tool(self.current)

    def save(self):
        if not self.commit_pending():
            return
        try:
            self.ctrl.apply_tooldb()
        except OSError as e:
            QMessageBox.warning(self, _t("Werkzeugverwaltung"), str(e))
            return
        self.dirty = False
        self.ctrl.tooldb_dirty = False
        self.ctrl.notify("info", _t("Werkzeugdaten gespeichert, Werkzeugtabelle für LinuxCNC erzeugt"))
        self.fill()
        self.changed.emit()

    def reload(self):
        if self.dirty and QMessageBox.question(self, _t("Verwerfen"), _t("Ungespeicherte Änderungen verwerfen?")) \
                != QMessageBox.Yes:
            return
        if self.db.path:
            try:
                self.db.load()
            except (OSError, ValueError):
                pass
        self.dirty = False
        self.ctrl.tooldb_dirty = False
        self.ctrl.apply_tooldb(save=False)
        self.fill()
        self.changed.emit()

    def import_guess_types(self):
        for d in self.db.tools.values():
            if not d.get("TYPE") or d.get("TYPE") == "other":
                d["TYPE"] = guess_type(d)
        self._mark()
        self.fill()


class PocketWS(Workspace):
    """Platztabelle: welches Werkzeug steht auf welchem Platz (LinuxCNC-Nummer = Platz)."""

    title = _t("Platztabelle")
    key = "pockets"
    changed = pyqtSignal()

    def __init__(self, ctrl):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(4, 4, 4, 4)
        self.info = QLabel(_t("Im NC-Programm steht die Werkzeugnummer (TOOL CALL 9952); LinuxCNC bekommt den "
                              "Platz (T7). Doppelklick auf einen Platz weist ein Werkzeug zu."))
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color: gray")
        lay.addWidget(self.info)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([_t("Platz"), "T", _t("Name"), _t("Typ"), "L", "R"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setIconSize(QSize(22, 22))
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.cellDoubleClicked.connect(lambda r, _c: self.assign(r + 1))
        lay.addWidget(self.table, 1)
        self.fill()

    @property
    def db(self):
        return self.ctrl.tooldb

    def fill(self):
        db = self.db
        cur = self.table.currentRow()
        self.table.setRowCount(db.n_pockets)
        for p in range(1, db.n_pockets + 1):
            t = db.pockets.get(p)
            d = db.tools.get(t, {}) if t else {}
            typ = d.get("TYPE", "")
            vals = [str(p), str(t) if t else "", d.get("NAME", ""),
                    _t(TYPES[typ][0]) if typ in TYPES else "", _fmt(d.get("L"), float), _fmt(d.get("R"), float)]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 1 and t:
                    it.setIcon(toolicons.icon(typ))
                if c in (0, 1, 4, 5):
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(p - 1, c, it)
        if cur >= 0:
            self.table.setCurrentCell(cur, 0)

    def selected_pocket(self):
        r = self.table.currentRow()
        return r + 1 if r >= 0 else None

    def assign(self, p=None):
        p = p or self.selected_pocket()
        if not p:
            return
        db = self.db
        items = [_t("(leer)")] + [f"{t}  {d.get('NAME', '')}  –  {_t(TYPES.get(d.get('TYPE'), TYPES['other'])[0])}"
                                  + (_t("   [Platz {0}]").format(db.pocket_of(t)) if db.pocket_of(t) else "")
                                  for t, d in sorted(db.tools.items())]
        cur = db.pockets.get(p)
        idx = 0
        if cur:
            idx = 1 + sorted(db.tools).index(cur)
        v, ok = QInputDialog.getItem(self, _t("Platz {0}").format(p), _t("Werkzeug:"), items, idx, False)
        if not ok:
            return
        t = None if v == items[0] else int(v.split()[0])
        try:
            db.assign(p, t)
        except ToolDBError as e:
            self.ctrl.notify("error", _t(str(e)))
            return
        self.fill()
        self.changed.emit()

    def clear(self):
        p = self.selected_pocket()
        if p and self.db.pockets.get(p):
            self.db.assign(p, None)
            self.fill()
            self.changed.emit()


class ToolPicker(QWidget):
    """Werkzeugauswahl rechts neben dem Programm (Cursor auf TOOL CALL): blättern, suchen, Nummer übernehmen."""

    picked = pyqtSignal(int)

    def __init__(self, ctrl):
        super().__init__()
        self.ctrl = ctrl
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.caption = QLabel(_t("Werkzeug wählen"))
        f = self.caption.font()
        f.setPointSize(12)
        f.setBold(True)
        self.caption.setFont(f)
        lay.addWidget(self.caption)
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(_t("Suchen: Nummer oder Name …"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _t_: self.fill())
        row.addWidget(self.search, 1)
        self.type = QComboBox()
        self.type.addItem(_t("Alle Typen"), "")
        for k, (name, _shape) in TYPES.items():
            self.type.addItem(toolicons.icon(k), _t(name), k)
        self.type.currentIndexChanged.connect(lambda _i: self.fill())
        row.addWidget(self.type)
        self.only_pocket = QCheckBox(_t("nur im Magazin"))
        self.only_pocket.toggled.connect(lambda _b: self.fill())
        row.addWidget(self.only_pocket)
        lay.addLayout(row)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["T", _t("Name"), _t("Typ"), "Ø", "L", _t("Platz")])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setIconSize(QSize(22, 22))
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.cellDoubleClicked.connect(lambda _r, _c: self.take())
        self.table.currentCellChanged.connect(lambda *_a: self._details())
        lay.addWidget(self.table, 1)
        self.detail = QLabel("")
        self.detail.setWordWrap(True)
        self.detail.setTextFormat(Qt.RichText)
        lay.addWidget(self.detail)
        # Schnittdaten für den Werkstoff des Programms (WMAT)
        self.wmat = None
        self.wmat_lbl = QLabel("")
        self.wmat_lbl.setWordWrap(True)
        lay.addWidget(self.wmat_lbl)
        crow = QHBoxLayout()
        crow.addWidget(QLabel(_t("Schnittdaten:")))
        self.cut = QComboBox()
        self.cut.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.cut.setMinimumContentsLength(20)
        self.cut.currentIndexChanged.connect(lambda _i: self._cut_info())
        crow.addWidget(self.cut, 1)
        lay.addLayout(crow)
        self.cut_info = QLabel("")
        self.cut_info.setWordWrap(True)
        self.cut_info.setStyleSheet("color: gray")
        lay.addWidget(self.cut_info)
        self.btn = QPushButton(_t("Werkzeug übernehmen"))
        self.btn.setMinimumHeight(38)
        self.btn.setStyleSheet("QPushButton { background: #2f7d32; color: white; font-weight: bold; }")
        self.btn.clicked.connect(self.take)
        lay.addWidget(self.btn)
        self._current = None
        if hasattr(ctrl, "toolDbChanged"):
            ctrl.toolDbChanged.connect(self.fill)

    @property
    def db(self):
        return self.ctrl.tooldb

    def set_wmat(self, wmat):
        self.wmat = wmat
        cd = getattr(self.ctrl, "cutdata", None)
        if not wmat:
            self.wmat_lbl.setText(_t("Kein Werkstoff im Programm (WMAT) – es gelten allgemeine Presets"))
        else:
            g = cd.group_of(wmat) if cd else None
            self.wmat_lbl.setText(_t("Werkstoff: <b>{0}</b>").format(wmat) + (f" ({g})" if g else
                                  " – " + _t("unbekannt, in Tabellen → Schnittdaten anlegen")))

    def _fill_cut(self):
        from ..cutdata import CutDataError, candidates, suggest

        self.cut.blockSignals(True)
        self.cut.clear()
        self.cut.addItem(_t("S/F nicht ändern"), None)
        t = self.selected()
        cd = getattr(self.ctrl, "cutdata", None)
        d = self.db.tools.get(t) if t is not None else None
        best = 0
        if d and cd is not None:
            for i, c in enumerate(candidates(cd, d, self.wmat)):
                try:
                    r = suggest(cd, d, self.wmat, choice=i)
                except CutDataError as e:
                    self.cut.addItem(f"{c['label']} – {e}", None)
                    continue
                if r:
                    self.cut.addItem(f"S{r[0]} F{r[1]}  ·  {r[2]}", r)
                    if not best:
                        best = self.cut.count() - 1
        self.cut.setCurrentIndex(best)
        self.cut.blockSignals(False)
        self._cut_info()

    def _cut_info(self):
        r = self.cut.currentData()
        self.cut_info.setText("; ".join(r[3]) if r and r[3] else "")

    def selected_cut(self):
        """(S, F, Text, Hinweise) der gewählten Schnittdaten oder None."""
        return self.cut.currentData()

    def show_for(self, current):
        """current: Werkzeugnummer oder Name aus dem Satz (oder None)."""
        db = self.db
        t = None
        if isinstance(current, str) and current.strip():
            s = current.strip().strip('"')
            if s.isdigit():
                t = int(s)
            else:
                t = next((n for n, d in db.tools.items() if d.get("NAME", "").upper() == s.upper()), None)
        elif isinstance(current, int):
            t = current
        self._current = t
        self.fill(select=t)

    def fill(self, select=None):
        db = self.db
        sel = select if select is not None else self.selected()
        q = self.search.text().strip().upper()
        typ = self.type.currentData()
        rows = []
        for t, d in sorted(db.tools.items()):
            p = db.pocket_of(t)
            if typ and d.get("TYPE") != typ:
                continue
            if self.only_pocket.isChecked() and p is None:
                continue
            if q and q not in str(t) and q not in d.get("NAME", "").upper() and q not in d.get("DOC", "").upper():
                continue
            rows.append((t, d, p))
        self.table.setRowCount(len(rows))
        sel_row = -1
        for r, (t, d, p) in enumerate(rows):
            typ_ = d.get("TYPE", "")
            vals = [str(t), d.get("NAME", ""), _t(TYPES[typ_][0]) if typ_ in TYPES else "",
                    _fmt(2 * float(d["R"]), float) if d.get("R") not in (None, "") else "", _fmt(d.get("L"), float),
                    str(p) if p is not None else "–"]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 0:
                    it.setIcon(toolicons.icon(typ_))
                    it.setData(Qt.UserRole, t)
                if c in (0, 3, 4, 5):
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if p is None or d.get("TL"):
                    it.setForeground(QColor("#c0392b") if d.get("TL") else QColor("#8a8f96"))
                self.table.setItem(r, c, it)
            if t == sel:
                sel_row = r
        if sel_row >= 0:
            self.table.setCurrentCell(sel_row, 0)
            self.table.scrollToItem(self.table.item(sel_row, 0), QAbstractItemView.PositionAtCenter)
        self._details()

    def selected(self):
        it = self.table.item(self.table.currentRow(), 0) if self.table.currentRow() >= 0 else None
        return it.data(Qt.UserRole) if it else None

    def _details(self):
        t = self.selected()
        d = self.db.tools.get(t) if t is not None else None
        if not d:
            self.detail.setText("")
            self.btn.setEnabled(False)
            self._fill_cut()
            return
        self.btn.setEnabled(True)
        p = self.db.pocket_of(t)
        parts = [f"<b>T{t} {d.get('NAME', '')}</b>"]
        geo = []
        for k, lab in (("R", "R"), ("R2", "R2"), ("L", "L"), ("LCUTS", "LCUTS"), ("CUT", _t("Schneiden"))):
            if d.get(k) not in (None, ""):
                geo.append(f"{lab} {_fmt(d[k], float)}")
        if geo:
            parts.append(" · ".join(geo))
        if d.get("DOC"):
            parts.append(d["DOC"])
        if p is None:
            parts.append("<span style='color:#c0392b'>" + _t("Steht auf keinem Platz – in der Platztabelle "
                                                            "zuordnen, sonst kann das Programm nicht laufen") + "</span>")
        else:
            parts.append(_t("Platz {0}").format(p))
        if d.get("TL"):
            parts.append("<span style='color:#c0392b'>" + _t("gesperrt") + "</span>")
        self.detail.setText("<br>".join(parts))
        self._fill_cut()

    def take(self):
        t = self.selected()
        if t is not None:
            self.picked.emit(t)
