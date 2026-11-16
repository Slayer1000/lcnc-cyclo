"""Fenster "NC-Funktion einfügen".

Aufbau (Benutzerhandbuch Programmieren und Testen, Fenster NC-Funktion einfügen):
Navigationspfad und Suche oben, links die Navigationsspalte (Suchergebnis, Favoriten,
Letzte Funktionen, Alle Funktionen), in der Mitte bis zu zwei Inhaltsspalten mit Ordnern
und NC-Funktionen, rechts Vorschaubild, Favorit und "Einfügen".

Die Tasten CYCL DEF, CYCL CALL, SPEC FCT ... öffnen das Fenster direkt im passenden Ordner.
"""

from __future__ import annotations

from ..i18n import _t

import json
from dataclasses import dataclass, field

from PyQt5.QtCore import QByteArray, QSettings, Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSizePolicy, QSplitter,
    QVBoxLayout, QWidget,
)

from ..dialog import CYCLES
from ..dialog.cycles import CHAPTERS, IMPLEMENTED, template_for
from ..dialog.format import PLANE_TEMPLATES, TEMPLATES
from .helpimages import help_svg

try:
    from .cycleform import SvgView
except ImportError:  # pragma: no cover
    SvgView = None


@dataclass
class Node:
    name: str
    children: list["Node"] = field(default_factory=list)
    template: str | None = None
    cycle: int | None = None
    key: str = ""  # eindeutiger Schlüssel für Favoriten/Letzte

    @property
    def is_folder(self) -> bool:
        return self.template is None


def _fn(name, template, cycle=None):
    return Node(name, template=template, cycle=cycle, key=f"cycle:{cycle}" if cycle else f"fn:{name}")


def catalog() -> Node:
    """Ordnerstruktur aller NC-Funktionen."""
    root = Node(_t("Alle Funktionen"))
    cyc = Node(_t("Bearbeitungszyklen"))
    groups: dict[int, list] = {}
    for c in sorted(CYCLES.values(), key=lambda c: c.number):
        if c.chapter == 13:  # Drehzyklen (Fräs-Dreh-Maschinen)
            continue
        groups.setdefault(c.chapter, []).append(c)
    for chap in sorted(groups):
        folder = Node(CHAPTERS.get(chap, "Sonstige"))
        for c in groups[chap]:
            folder.children.append(_fn(f"{c.number} {c.name}", template_for(c.number), c.number))
        cyc.children.append(folder)
    call = Node(_t("Zyklus-Aufruf"), [
        _fn("CYCL CALL", "CYCL CALL"),
        _fn("CYCL CALL PAT", "CYCL CALL PAT FMAX"),
        _fn("M99 (Aufruf am Satzende)", "L X+| Y+0 R0 FMAX M99"),
        _fn("PATTERN DEF", "PATTERN DEF ~\n  POS1 (X+| Y+0 Z+0)"),
    ])
    path = Node(_t("Bahnfunktionen"), [_fn(k, TEMPLATES[k]) for k in ("L", "CC", "C", "CR", "CT", "RND", "CHF")])
    tool = Node(_t("Werkzeug"), [_fn("TOOL CALL", TEMPLATES["TOOL CALL"]),
                                 _fn(_t("WMAT (Werkstoff für Schnittdaten)"), TEMPLATES["WMAT"])])
    lbl = Node(_t("Unterprogramme / Wiederholungen"), [_fn("LBL SET", TEMPLATES["LBL SET"]),
                                                   _fn("LBL CALL", TEMPLATES["LBL CALL"])])
    spec = Node(_t("Sonderfunktionen"), [
        Node(_t("Bearbeitungsebene (PLANE)"), [_fn(k, v) for k, v in PLANE_TEMPLATES.items() if k.startswith("PLANE")]),
        Node(_t("Koordinatenumrechnung"), [_fn(k, v) for k, v in PLANE_TEMPLATES.items() if k.startswith("TRANS")]),
        Node(_t("Rohteil"), [_fn("BLK FORM QUAD", "BLK FORM 0.1 Z X+| Y+0 Z-20\nBLK FORM 0.2 X+100 Y+100 Z+0")]),
        Node("TCPM", [_fn("FUNCTION TCPM", TEMPLATES["TCPM"]), _fn("FUNCTION RESET TCPM", "FUNCTION RESET TCPM")]),
        Node(_t("Programmhalt / Ende"), [_fn("STOP", TEMPLATES["STOP"]), _fn("M30", TEMPLATES["M30"])]),
    ])
    root.children = [path, cyc, call, tool, lbl, spec]
    return root


def _walk(node: Node, path=()):
    for ch in node.children:
        p = path + (ch.name,)
        if ch.is_folder:
            yield from _walk(ch, p)
        else:
            yield ch, p


FOLDERS = {"cycl_def": (_t("Bearbeitungszyklen"),), "cycl_call": (_t("Zyklus-Aufruf"),), "spec": (_t("Sonderfunktionen"),),
           "path": (_t("Bahnfunktionen"),), "all": ()}


class NcInsertDialog(QDialog):
    """Modales Fenster; nach exec() steht die gewählte Funktion in ``self.chosen`` (Node)."""

    def __init__(self, parent=None, start: str = "all"):
        super().__init__(parent)
        self.setWindowTitle(_t("NC-Funktion einfügen"))
        self.resize(1100, 620)
        self.root = catalog()
        self.by_key = {n.key: (n, p) for n, p in _walk(self.root)}
        self.settings = QSettings("LCNC-Cyclo", "lcnc-cyclo")
        self.favs: list[str] = self._load("favorites")
        self.recent: list[str] = self._load("recent")
        self.chosen: Node | None = None
        self.path: tuple[str, ...] = FOLDERS.get(start, ())
        self.view = "all"

        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.crumbs = QLabel()
        self.crumbs.setFont(QFont("DejaVu Sans", 11))
        self.crumbs.setTextFormat(Qt.RichText)
        self.crumbs.linkActivated.connect(self._crumb_clicked)
        top.addWidget(self.crumbs, 1)
        self.search = QLineEdit()
        self.search.setPlaceholderText(_t("Suche in NC-Funktionen, z. B. 200 oder Tasche"))
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(320)
        self.search.textChanged.connect(self._search)
        top.addWidget(self.search)
        lay.addLayout(top)

        split = QSplitter(Qt.Horizontal)
        lay.addWidget(split, 1)
        self.nav = QListWidget()
        for name in (_t("Suchergebnis"), _t("Favoriten"), _t("Letzte Funktionen"), _t("Alle Funktionen")):
            self.nav.addItem(name)
        self.nav.setMaximumWidth(210)
        self.nav.currentRowChanged.connect(self._nav_changed)
        split.addWidget(self.nav)
        self.col1 = QListWidget()
        self.col2 = QListWidget()
        for col in (self.col1, self.col2):
            col.setFont(QFont("DejaVu Sans", 11))
            col.itemDoubleClicked.connect(self._activated)
            col.itemActivated.connect(self._activated)
            col.itemClicked.connect(lambda it, c=col: self._clicked(it, c))
        self.col1.currentItemChanged.connect(lambda it, _: self._selected(it, 1))
        self.col2.currentItemChanged.connect(lambda it, _: self._selected(it, 2))
        split.addWidget(self.col1)
        split.addWidget(self.col2)
        right = QWidget()
        rl = QVBoxLayout(right)
        self.title = QLabel("")
        self.title.setFont(QFont("DejaVu Sans", 12, QFont.Bold))
        self.title.setWordWrap(True)
        rl.addWidget(self.title)
        if SvgView is not None:
            self.preview = SvgView()
            self.preview.setMinimumSize(300, 214)
            self.preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            rl.addWidget(self.preview, 1)
        else:
            self.preview = None
        self.state = QLabel("")
        self.state.setStyleSheet("color: gray")
        self.state.setWordWrap(True)
        rl.addWidget(self.state)
        btns = QHBoxLayout()
        self.fav_btn = QPushButton(_t("☆ Favorit"))
        self.fav_btn.clicked.connect(self._toggle_fav)
        btns.addWidget(self.fav_btn)
        btns.addStretch(1)
        cancel = QPushButton(_t("Abbrechen"))
        cancel.clicked.connect(self.reject)
        btns.addWidget(cancel)
        self.ok = QPushButton(_t("Einfügen"))
        self.ok.setDefault(True)
        self.ok.setMinimumHeight(36)
        self.ok.clicked.connect(self._accept)
        btns.addWidget(self.ok)
        rl.addLayout(btns)
        split.addWidget(right)
        split.setSizes([180, 280, 320, 340])
        self.current: Node | None = None
        self.nav.setCurrentRow(3)
        self._show_folder()
        self.search.setFocus()

    # ---------------------------------------------------------------- Daten
    def _load(self, key):
        try:
            return list(json.loads(self.settings.value(key, "[]")))
        except (TypeError, ValueError):
            return []

    def _save(self, key, val):
        self.settings.setValue(key, json.dumps(val))

    def _folder(self, path) -> Node:
        node = self.root
        for name in path:
            node = next((c for c in node.children if c.name == name and c.is_folder), node)
        return node

    @staticmethod
    def _item(node: Node, path=None) -> QListWidgetItem:
        if node.is_folder:
            text = f"📁  {node.name}"
        else:
            impl = node.cycle is None or node.cycle in IMPLEMENTED
            text = ("" if impl else "◌ ") + node.name
            if path:
                text += f"    — {' › '.join(path[:-1])}"
        it = QListWidgetItem(text)
        it.setData(Qt.UserRole, node)
        if not node.is_folder and node.cycle is not None and node.cycle not in IMPLEMENTED:
            it.setToolTip(_t("Zyklus ist im Katalog, die Berechnung folgt noch"))
            it.setForeground(Qt.gray)
        return it

    # ---------------------------------------------------------------- Anzeige
    def _crumbs(self):
        """Navigationspfad; jedes Element führt in die höhere Ordnerebene."""
        if self.view != "all":
            self.crumbs.setText(f"<b>{self.nav.currentItem().text() if self.nav.currentItem() else ''}</b>")
            return
        parts = [(_t("Alle Funktionen"), 0)] + [(n, i + 1) for i, n in enumerate(self.path)]
        html = []
        for name, depth in parts[:-1]:
            html.append('<a href="{0}" style="text-decoration:none">{1}</a>'.format(depth, name))
        html.append(f"<b>{parts[-1][0]}</b>")
        self.crumbs.setText("  ›  ".join(html))

    def _crumb_clicked(self, href):
        self._goto(self.path[:int(href)])

    def _goto(self, path):
        self.view = "all"
        self.nav.blockSignals(True)
        self.nav.setCurrentRow(3)
        self.nav.blockSignals(False)
        self.path = tuple(path)
        self._show_folder()

    def _show_folder(self):
        """Elternordner in Spalte 1, aktueller Ordner in Spalte 2 (wie zwei Inhaltsspalten)."""
        self._crumbs()
        self.col1.blockSignals(True)
        self.col2.blockSignals(True)
        self.col1.clear()
        self.col2.clear()
        if not self.path:
            for ch in self.root.children:
                self.col1.addItem(self._item(ch))
        else:
            parent = self._folder(self.path[:-1])
            for i, ch in enumerate(parent.children):
                self.col1.addItem(self._item(ch))
                if ch.name == self.path[-1]:
                    self.col1.setCurrentRow(i)
            for ch in self._folder(self.path).children:
                self.col2.addItem(self._item(ch))
            if self.col2.count():
                self.col2.setCurrentRow(0)
        self.col1.blockSignals(False)
        self.col2.blockSignals(False)
        cur = self.col2.currentItem() or self.col1.currentItem()
        self._selected(cur, 2 if self.col2.currentItem() else 1)

    def _show_list(self, keys_or_nodes):
        self.col1.blockSignals(True)
        self.col2.blockSignals(True)
        self.col1.clear()
        self.col2.clear()
        for n, p in keys_or_nodes:
            self.col1.addItem(self._item(n, p))
        self.col1.blockSignals(False)
        self.col2.blockSignals(False)
        if self.col1.count():
            self.col1.setCurrentRow(0)
        else:
            self._selected(None, 1)
        self._crumbs()

    def _nav_changed(self, row):
        self.view = ("search", "favs", "recent", "all")[row]
        if self.view == "all":
            self._show_folder()
        elif self.view == "favs":
            self._show_list([self.by_key[k] for k in self.favs if k in self.by_key])
        elif self.view == "recent":
            self._show_list([self.by_key[k] for k in self.recent if k in self.by_key])
        else:
            self._search(self.search.text())

    def _search(self, text):
        t = text.strip().lower()
        if not t:
            if self.view == "search":
                self.nav.setCurrentRow(3)
            return
        hits = []
        for n, p in self.by_key.values():
            name = n.name.lower()
            if t in name or (t.isdigit() and n.cycle is not None and str(n.cycle).startswith(t)):
                hits.append((n, p))
        hits.sort(key=lambda h: (not h[0].name.lower().startswith(t), h[0].cycle or 0, h[0].name))
        self.view = "search"
        self.nav.blockSignals(True)
        self.nav.setCurrentRow(0)
        self.nav.blockSignals(False)
        self._show_list(hits)

    def _selected(self, it, col):
        node = it.data(Qt.UserRole) if it is not None else None
        if node is not None and node.is_folder and self.view == "all" and col == 1 and self.path[-1:] != (node.name,):
            # Ordner in Spalte 1 gewählt -> Inhalt in Spalte 2
            self.path = self.path[:-1] + (node.name,) if self.path else (node.name,)
            self._show_folder()
            return
        self.current = node if node is not None and not node.is_folder else None
        if self.current is None:
            self.title.setText(node.name if node else "")
            self.state.setText(_t('Ordner mit {0} Einträgen – antippen/Enter öffnet ihn').format(len(node.children))
                               if node is not None else "")
            self.ok.setEnabled(False)
            self.fav_btn.setEnabled(False)
            if self.preview:
                self.preview.load(QByteArray(_empty_svg().encode()))
            return
        n = self.current
        self.title.setText(n.name)
        self.ok.setEnabled(True)
        self.fav_btn.setEnabled(True)
        self.fav_btn.setText(_t("★ Favorit") if n.key in self.favs else _t("☆ Favorit"))
        if n.cycle is not None:
            c = CYCLES[n.cycle]
            impl = IMPLEMENTED.get(n.cycle)
            self.state.setText(_t('{0} Parameter · ').format(len(c.params)) + (_t("Bahnberechnung vorhanden") if impl else
                                                                  _t("nur Katalog – Berechnung folgt")))
        else:
            self.state.setText(n.template.replace("|", "").split("\n")[0])
        if self.preview:
            svg = help_svg(n.cycle, None) if n.cycle is not None else None
            self.preview.load(QByteArray((svg or _empty_svg(n.name)).encode()))

    def _clicked(self, it, col):
        node = it.data(Qt.UserRole) if it is not None else None
        if node is not None and node.is_folder and col is self.col2 and self.view == "all":
            self.path = self.path + (node.name,)
            self._show_folder()

    def _activated(self, it):
        node = it.data(Qt.UserRole)
        if node is None:
            return
        if node.is_folder:
            if self.view != "all":
                return
            sender = self.sender()
            self.path = (self.path + (node.name,)) if sender is self.col2 else (self.path[:-1] + (node.name,))
            self._show_folder()
            self.col2.setFocus()
        else:
            self.current = node
            self._accept()

    def _toggle_fav(self):
        if self.current is None:
            return
        k = self.current.key
        if k in self.favs:
            self.favs.remove(k)
        else:
            self.favs.append(k)
        self._save("favorites", self.favs)
        self.fav_btn.setText(_t("★ Favorit") if k in self.favs else _t("☆ Favorit"))

    def _accept(self):
        if self.current is None:
            return
        k = self.current.key
        self.recent = [k] + [r for r in self.recent if r != k]
        self.recent = self.recent[:10]
        self._save("recent", self.recent)
        self.chosen = self.current
        self.accept()

    def keyPressEvent(self, ev):
        # Tippen startet die Suche direkt
        if ev.text() and ev.text().isprintable() and not self.search.hasFocus() and ev.key() not in (
                Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.search.setFocus()
            self.search.setText(self.search.text() + ev.text())
            return
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter) and self.search.hasFocus() and self.current is not None:
            self._accept()
            return
        super().keyPressEvent(ev)


def _empty_svg(text=""):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 300"><rect width="420" height="300" '
            f'fill="#ffffff"/><text x="210" y="150" font-size="16" fill="#8a9199" text-anchor="middle" '
            f'font-family="DejaVu Sans">{text}</text></svg>')
