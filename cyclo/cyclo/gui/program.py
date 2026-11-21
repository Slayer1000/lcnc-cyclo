"""Arbeitsbereich Programm (Dialog-/G-Code-Editor) und Dialog-Tastatur."""

from __future__ import annotations

from ..i18n import _t

import os
import re

from PyQt5.QtCore import QEvent, QRegularExpression, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QTextCursor, QTextFormat
from PyQt5.QtWidgets import (
    QAbstractItemView, QButtonGroup, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QListWidget, QPlainTextEdit, QPushButton, QSizePolicy, QSplitter, QTextEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget,
)

from ..dialog import guided as kd
from ..dialog.cycles import template_for
from ..dialog.format import TEMPLATES, renumber
from .frame import ShrinkLabel, Workspace
from .keys import ACTIONS, KeyMap

_BLOCKNR = re.compile(r"^\s*(\d+)\s*")
_NAV_KEYS = {Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right, Qt.Key_PageUp, Qt.Key_PageDown, Qt.Key_Home,
             Qt.Key_Tab, Qt.Key_Backtab}


def _fmt(color, bold=False, italic=False):
    f = QTextCharFormat()
    f.setForeground(QColor(color))
    if bold:
        f.setFontWeight(QFont.Bold)
    f.setFontItalic(italic)
    return f


class _Highlighter(QSyntaxHighlighter):
    def __init__(self, doc, pal):
        super().__init__(doc)
        self.rules = self._rules(pal)

    def set_palette(self, pal):
        self.rules = self._rules(pal)
        self.rehighlight()

    def highlightBlock(self, text):
        for rx, fmt in self.rules:
            it = rx.globalMatch(text)
            while it.hasNext():
                m = it.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), fmt)


class DialogHighlighter(_Highlighter):
    @staticmethod
    def _rules(pal):
        kw = r"\b(BEGIN PGM|END PGM|BLK FORM|TOOL CALL|TOOL DEF|WMAT|CALL LBL|CALL PGM|LBL|REP|L|CC|C|CR|CT|RND|CHF|" \
             r"R0|RL|RR|FMAX|FAUTO|DR[+-]|STOP|FUNCTION|TCPM|RESET|PLANE|FN \d+:|TRANS DATUM|PATTERN DEF|" \
             r"SPATIAL|PROJECTED|EULER|VECTOR|POINTS|RELATIV|AXIAL|MOVE|TURN|STAY)(?=\s|$|\d|[+-])"
        return [
            (QRegularExpression(kw), _fmt(pal.syn_keyword, bold=True)),
            (QRegularExpression(r"\bCYCL (DEF|CALL)\b[^~;]*"), _fmt(pal.syn_cycle, bold=True)),
            (QRegularExpression(r"\bQ[LRS]?\d+"), _fmt(pal.syn_param, bold=True)),
            (QRegularExpression(r"\bM\d+\b"), _fmt(pal.syn_cycle)),
            (QRegularExpression(r"^\s*\d+(?=\s)"), _fmt(pal.syn_blocknr)),
            (QRegularExpression(r";.*$"), _fmt(pal.syn_comment, italic=True)),
            (QRegularExpression(r"^\s*\d*\s*\*.*$"), _fmt(pal.syn_comment, bold=True)),
        ]


class GcodeHighlighter(_Highlighter):
    @staticmethod
    def _rules(pal):
        return [
            (QRegularExpression(r"\b[GM]\d+(\.\d)?"), _fmt(pal.syn_keyword, bold=True)),
            (QRegularExpression(r"#<[^>]+>|#\d+"), _fmt(pal.syn_param, bold=True)),
            (QRegularExpression(r"(?i)\bo(<[^>]+>|\d+)\s+\w+"), _fmt(pal.syn_cycle, bold=True)),
            (QRegularExpression(r"\([^)]*\)|;.*$"), _fmt(pal.syn_comment, italic=True)),
        ]


class CodeEdit(QPlainTextEdit):
    def __init__(self, pal):
        super().__init__()
        self.pal = pal
        f = QFont("DejaVu Sans Mono", 12)
        self.setFont(f)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.error_lines: dict[int, str] = {}
        self.exec_line = -1
        self.mark_lines: list[int] = []  # zugehörige Zeilen (G-Code-Ansicht: Sätze des Cursorsatzes)
        self.cursorPositionChanged.connect(self._update_selections)

    def set_palette(self, pal):
        self.pal = pal
        self._update_selections()

    def show_marked(self, lines: list[int]):
        """Zeilen hinterlegen (wie die Cursorzeile) und die erste sichtbar machen."""
        if lines == self.mark_lines:
            return
        self.mark_lines = list(lines)
        self._update_selections()
        if lines:
            self._scroll_to(lines[0])

    def _scroll_to(self, line: int):
        first = self.firstVisibleBlock().blockNumber()
        rows = max(1, self.viewport().height() // max(1, self.fontMetrics().height()))
        if not first <= line < first + rows - 1:
            self.verticalScrollBar().setValue(max(0, line - rows // 3))

    def show_exec(self, line: int):
        """Ausführungsmarke setzen und sichtbar machen, ohne den Eingabecursor zu bewegen."""
        if line == self.exec_line:
            return
        self.exec_line = line
        self._update_selections()
        if line >= 0:
            first = self.firstVisibleBlock().blockNumber()
            rows = max(1, self.viewport().height() // max(1, self.fontMetrics().height()))
            if not first <= line < first + rows - 1:
                self.verticalScrollBar().setValue(max(0, line - rows // 2))

    def set_markers(self, errors: dict[int, str] | None = None, exec_line: int | None = None):
        if errors is not None:
            self.error_lines = errors
        if exec_line is not None:
            self.exec_line = exec_line
            if exec_line >= 0:
                blk = self.document().findBlockByNumber(exec_line)
                if blk.isValid():
                    c = QTextCursor(blk)
                    self.setTextCursor(c)
                    self.centerCursor()
        self._update_selections()

    def _update_selections(self):
        sels = []

        def line_sel(n, color):
            s = QTextEdit.ExtraSelection()
            s.format.setBackground(QColor(color))
            s.format.setProperty(QTextFormat.FullWidthSelection, True)
            blk = self.document().findBlockByNumber(n)
            s.cursor = QTextCursor(blk)
            return s

        for n in self.mark_lines:
            sels.append(line_sel(n, self.pal.editor_line))
        cur = QTextEdit.ExtraSelection()
        cur.format.setBackground(QColor(self.pal.editor_line))
        cur.format.setProperty(QTextFormat.FullWidthSelection, True)
        cur.cursor = self.textCursor()
        cur.cursor.clearSelection()
        sels.append(cur)
        for n in self.error_lines:
            sels.append(line_sel(n, "#f6c9c4" if self.pal.name == "hell" else "#5a2a26"))
        if self.exec_line >= 0:
            sels.append(line_sel(self.exec_line, "#bfe3c7" if self.pal.name == "hell" else "#24502f"))
        self.setExtraSelections(sels)


class _DialogInput(QLineEdit):
    """Eingabefeld der Dialogzeile: ENT, NO ENT (Umschalt+Enter), END (Ende), Esc = abbrechen."""

    def __init__(self, bar):
        super().__init__()
        self.bar = bar

    def keyPressEvent(self, ev):
        k, mods = ev.key(), ev.modifiers()
        if k in (Qt.Key_Return, Qt.Key_Enter):
            self.bar.pws.dialog_action("NO ENT" if mods & Qt.ShiftModifier else "ENT")
        elif k == Qt.Key_End and not mods & Qt.ControlModifier:
            self.bar.pws.dialog_action("END")
        elif k == Qt.Key_Escape:
            self.bar.pws.dialog_action("DEL")
        elif k == Qt.Key_Up:
            self.bar.pws.dialog_step(-1)
        elif k == Qt.Key_Down:
            self.bar.pws.dialog_step(+1)
        else:
            super().keyPressEvent(ev)


class DialogBar(QFrame):
    """Dialogzeile über dem Programm: Frage, Eingabe, Auswahlknöpfe und Hinweis."""

    def __init__(self, pws):
        super().__init__()
        self.pws = pws
        self.setObjectName("DialogBar")
        self.setStyleSheet("#DialogBar { border-top: 2px solid #f39200; border-bottom: 1px solid #c8ccd1; }")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(2)
        row = QHBoxLayout()
        # Frage und Hinweis brechen um und bestimmen nie die Mindestbreite – sonst schiebt eine
        # lange Zeile das ganze Fenster über den Bildschirmrand hinaus
        self.prompt = ShrinkLabel("", 80)
        self.prompt.setFont(QFont("DejaVu Sans", 12, QFont.Bold))
        row.addWidget(self.prompt)
        self.input = _DialogInput(self)
        self.input.setFont(QFont("DejaVu Sans Mono", 12))
        self.input.setMinimumWidth(110)
        self.input.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)  # bekommt den Restplatz
        row.addWidget(self.input, 1)
        self.choices = QHBoxLayout()
        row.addLayout(self.choices)
        for txt, act in (("ENT", "ENT"), ("NO ENT", "NO ENT"), ("END ▢", "END")):
            b = QPushButton(txt)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, a=act: self.pws.dialog_action(a))
            row.addWidget(b)
        lay.addLayout(row)
        self.hint = QLabel("")
        self.hint.setStyleSheet("color: gray")
        self.hint.setWordWrap(True)
        self.hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        lay.addWidget(self.hint)
        self.hide()

    def show_step(self, title, step, value, error=""):
        self.prompt.setText(f"{title}:  {step.prompt}")
        self.input.setText(value)
        self.input.selectAll()
        while self.choices.count():
            w = self.choices.takeAt(0).widget()
            if w:
                w.setParent(None)
        opts = list(step.choices)
        if step.kind == "feed":
            opts = ["FMAX", "FAUTO"]
        for o in opts:
            b = QPushButton({"+": "DR+", "-": "DR-"}.get(o, o) if step.key == "DR" else o)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, o=o: self.pws.dialog_choose(o))
            self.choices.addWidget(b)
        if error:
            self.hint.setText("⚠ " + error)
            self.hint.setStyleSheet("color: #d23b2f; font-weight: bold")
        else:
            self.hint.setText(step.hint + _t("   ·   ENT übernehmen, Umschalt+Enter NO ENT, Ende = END, Esc = abbrechen"))
            self.hint.setStyleSheet("color: gray")
        self.show()
        self.input.setFocus()


# --------------------------------------------------------------------------- Gliederung
_OUT_DIALOG = [
    # (Muster auf den Satz ohne Nummer, Art, Text)
    (re.compile(r"^BEGIN\s+PGM\s+(\S+)", re.I), "PGM", lambda m: m.group(1)),
    (re.compile(r"^END\s+PGM\b", re.I), "PGM", lambda m: "END"),
    (re.compile(r"^\*\s*-?\s*(.*)"), "*", lambda m: m.group(1).strip() or "*"),
    (re.compile(r"^TOOL\s+CALL\s+(\"[^\"]*\"|\S+)?[^;]*(?:;\s*(.*))?", re.I), "TOOL CALL",
     lambda m: " ".join(x for x in ((m.group(1) or "").strip('"'), (m.group(2) or "").strip()) if x)),
    (re.compile(r"^CYCL\s+DEF\s+(\d+)(?:\.0)?\s+(.*?)\s*~?\s*$", re.I), "CYCL DEF",
     lambda m: f"{m.group(1)} {m.group(2)}".strip()),
    (re.compile(r"^LBL\s+(?!0\b)(\"[^\"]*\"|\S+)", re.I), "LBL", lambda m: m.group(1).strip('"')),
]
_OUT_NGC = [
    (re.compile(r"^(?:N\d+\s*)?o<?([\w\-]+)>?\s+sub\b", re.I), "SUB", lambda m: m.group(1)),
    (re.compile(r"^(?:N\d+\s*)?.*\bT(\d+)\b.*\bM0?6\b|^.*\bM0?6\b.*\bT(\d+)", re.I), "TOOL",
     lambda m: "T" + (m.group(1) or m.group(2))),
    (re.compile(r"^(?:N\d+\s*)?\(\s*\*\s*(.*?)\s*\)", re.I), "*", lambda m: m.group(1)),
    (re.compile(r"^(?:N\d+\s*)?M(?:2|30)\b", re.I), "END", lambda m: "M30"),
]


def outline_items(text: str, ngc: bool = False) -> list[tuple[int, str, str, str]]:
    """Gliederung eines Programms: (Zeile, Satznummer, Art, Text) für Werkzeugaufrufe, Zyklen, Labels, Kommentare."""
    out = []
    rules = _OUT_NGC if ngc else _OUT_DIALOG
    for i, ln in enumerate(text.split("\n")):
        m = _BLOCKNR.match(ln)
        nr = m.group(1) if m and not ngc else str(i + 1)
        body = ln[m.end():] if m and not ngc else ln.strip()
        for rx, kind, label in rules:
            mm = rx.match(body)
            if mm:
                if kind == "CYCL DEF" and re.match(r"^CYCL\s+DEF\s+\d+\.[1-9]", body, re.I):
                    break
                out.append((i, nr, kind, label(mm)))
                break
    return out


_MOVABLE = ("CYCL DEF", "TOOL CALL", "LBL", "*")
_BARRIER = re.compile(r"\b(M0?2|M30)\b", re.I)
_GLUE = re.compile(r"^(14|20)\b")          # Konturdefinition/-daten gehören zum folgenden Zyklus


def outline_units(text: str) -> list[dict]:
    """Abschnitte des Dialogprogramms für die Gliederung: je Werkzeugaufruf, Zyklus, Label oder
    Kommentar ein Abschnitt bis zum nächsten – mit den direkt davor stehenden ;-Kommentaren
    (z. B. Markierung aus dem CAD). Programmanfang/-ende und Sätze mit M2/M30 bleiben fest.
    -> [{"start", "end", "movable", "line"}] (end exklusiv, line = Zeile des Gliederungseintrags)"""
    lines = text.split("\n")

    def body(i):
        m = _BLOCKNR.match(lines[i])
        return lines[i][m.end():] if m else lines[i].strip()

    items = outline_items(text)
    entry = {ln: (kind, label) for ln, _nr, kind, label in items}
    starts = []                                   # (Zeile, beweglich, Eintragszeile, Text)
    cont = False
    for i in range(len(lines)):
        if i in entry:
            kind, label = entry[i]
            mov = kind in _MOVABLE
            st = i
            if mov:
                while st - 1 > 0 and body(st - 1).startswith(";") and (st - 1) not in entry \
                        and not (starts and starts[-1][0] == st - 1) and not lines[st - 2].rstrip().endswith("~"):
                    st -= 1
            starts.append((st, mov, i, label if kind == "CYCL DEF" else ""))
        elif not cont and _BARRIER.search(body(i)) and not body(i).startswith(";"):
            starts.append((i, False, i, ""))
        cont = lines[i].rstrip().endswith("~")
    starts.sort()
    units = []
    for k, (st, mov, ln, lab) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        units.append({"start": st, "end": end, "movable": mov, "line": ln, "glue": bool(_GLUE.match(lab))})
    if units and units[0]["start"] > 0:
        units.insert(0, {"start": 0, "end": units[0]["start"], "movable": False, "line": 0, "glue": False})
    merged = []
    for u in units:                              # 14/20 mit dem folgenden Zyklus zusammenhalten
        if merged and merged[-1].pop("_glue_next", False) and u["movable"]:
            merged[-1]["end"] = u["end"]
            merged[-1]["_glue_next"] = u["glue"]
            continue
        u = dict(u)
        u["_glue_next"] = u.pop("glue") and u["movable"]
        merged.append(u)
    for u in merged:
        u.pop("_glue_next", None)
    return merged


def move_unit(text: str, line: int, step: int):
    """Abschnitt, der die Zeile enthält, um einen Abschnitt nach oben (-1) oder unten (+1) tauschen.
    -> (neuer Text, neue Startzeile) oder None, wenn nicht möglich."""
    units = outline_units(text)
    k = next((i for i, u in enumerate(units) if u["start"] <= line < u["end"]), None)
    if k is None or not units[k]["movable"]:
        return None
    j = k + step
    if not 0 <= j < len(units) or not units[j]["movable"]:
        return None
    a, b = (units[j], units[k]) if step < 0 else (units[k], units[j])
    lines = text.split("\n")
    seg_a, seg_b = lines[a["start"]:a["end"]], lines[b["start"]:b["end"]]
    lines[a["start"]:b["end"]] = seg_b + seg_a
    new_start = a["start"] if step < 0 else a["start"] + len(seg_b)
    return "\n".join(lines), new_start


class Outline(QTreeWidget):
    """Gliederung links neben dem Programm: Klick springt zum Satz, der Satz unter dem Cursor ist markiert."""

    def __init__(self, pws):
        super().__init__()
        self.pws = pws
        self.items: list[tuple[int, QTreeWidgetItem]] = []
        self.setColumnCount(3)
        self.setHeaderHidden(True)
        self.setRootIsDecorated(False)
        self.setIndentation(0)
        self.setUniformRowHeights(True)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.header().setStretchLastSection(True)
        self.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.itemClicked.connect(self._clicked)
        self.setMinimumWidth(150)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setToolTip(_t("Klick springt zum Satz · Ziehen oder Strg+↑/↓ verschiebt den Abschnitt "
                           "(Zyklus mit Aufruf, Werkzeugaufruf, Label)"))

    def rebuild(self, text: str, ngc: bool):
        self.blockSignals(True)
        self.clear()
        self.items = []
        small = QFont(self.font())
        small.setPointSizeF(max(6.0, small.pointSizeF() * 0.75))
        bold = QFont(self.font())
        bold.setBold(True)
        for line, nr, kind, label in outline_items(text, ngc):
            it = QTreeWidgetItem([nr, kind if kind != "*" else "", label])
            it.setData(0, Qt.UserRole, line)
            it.setFont(1, small)
            it.setForeground(1, self.palette().placeholderText() if hasattr(self.palette(), "placeholderText")
                             else self.palette().mid())
            it.setTextAlignment(0, Qt.AlignRight | Qt.AlignVCenter)
            if kind in ("*", "PGM", "LBL", "SUB"):
                it.setFont(2, bold)
            it.setToolTip(2, f"{kind} {label}".strip())
            self.addTopLevelItem(it)
            self.items.append((line, it))
        self.blockSignals(False)
        self.follow(self.pws.current_line())

    def follow(self, line: int):
        """Eintrag markieren, in dessen Abschnitt die Zeile liegt."""
        cur = None
        for ln, it in self.items:
            if ln > line:
                break
            cur = it
        self.blockSignals(True)
        self.clearSelection()
        if cur is not None:
            self.setCurrentItem(cur)
            cur.setSelected(True)
            self.scrollToItem(cur)
        self.blockSignals(False)

    def _clicked(self, it, _col=0):
        self.pws.goto_line(it.data(0, Qt.UserRole))

    # Reihenfolge ändern: Kontextmenü, Strg/Alt + Pfeil, Ziehen und Ablegen
    def _line(self, it=None):
        it = it or (self.selectedItems() or [None])[0] or self.currentItem()
        return it.data(0, Qt.UserRole) if it is not None else None

    def _menu(self, pos):
        from PyQt5.QtWidgets import QMenu

        it = self.itemAt(pos)
        if it is None or not self.pws.can_move():
            return
        line = self._line(it)
        m = QMenu(self)
        up = m.addAction(_t("Nach oben verschieben") + "\tStrg+↑")
        down = m.addAction(_t("Nach unten verschieben") + "\tStrg+↓")
        up.setEnabled(move_unit(self.pws.text(), line, -1) is not None)
        down.setEnabled(move_unit(self.pws.text(), line, +1) is not None)
        a = m.exec_(self.viewport().mapToGlobal(pos))
        if a in (up, down):
            self.pws.move_section(line, -1 if a is up else 1)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Up, Qt.Key_Down) and e.modifiers() & (Qt.ControlModifier | Qt.AltModifier):
            line = self._line()
            if line is not None:
                self.pws.move_section(line, -1 if e.key() == Qt.Key_Up else 1)
            e.accept()
            return
        super().keyPressEvent(e)

    def dropEvent(self, e):
        src, it = self._line(), self.itemAt(e.pos())
        e.ignore()                                   # Qt soll die Liste nicht selbst umsortieren
        if src is None or it is None:
            return
        units = outline_units(self.pws.text())
        idx = lambda ln: next((i for i, u in enumerate(units) if u["start"] <= ln < u["end"]), None)  # noqa: E731
        a, b = idx(src), idx(self._line(it))
        if a is None or b is None or a == b:
            return
        self.pws.move_section(src, b - a)


class ProgramWS(Workspace):
    """Programm-Arbeitsbereich. Ansicht umschaltbar: Dialog | G-Code (übersetzt).

    Für .ngc-Dateien arbeitet er als direkter LinuxCNC-G-Code-Editor.
    """

    title = _t("Programm")
    key = "program"
    textChanged = pyqtSignal()
    recomputeRequested = pyqtSignal()  # Übersetzung/Bahn neu berechnen (nach freiem Texteditor)

    def __init__(self, ctrl, read_only=False):
        super().__init__(ctrl)
        self.read_only = read_only
        pal = ctrl.palette
        self.head_label.setText(self.title)
        self.view_group = QButtonGroup(self)
        self.btn_kt = QPushButton(_t("Dialog"))
        self.btn_g = QPushButton("G-Code")
        for i, b in enumerate((self.btn_kt, self.btn_g)):
            b.setCheckable(True)
            self.view_group.addButton(b, i)
            self.head_tools.addWidget(b)
        self.btn_kt.setChecked(True)
        self.view_group.idClicked.connect(self._switch)
        self.btn_dialog = QPushButton(_t("Dialog-Editor"))
        self.btn_dialog.setCheckable(True)
        self.btn_dialog.setChecked(True)
        self.btn_dialog.setToolTip(_t("Ein: Eingabe über Funktionstasten und Dialog\n"
                                   "Aus: freier Texteditor"))
        self.btn_dialog.toggled.connect(self._dialog_mode_changed)
        self.btn_dialog.setVisible(not read_only)
        self.head_tools.insertWidget(0, self.btn_dialog)
        self.btn_recalc = QPushButton(_t("Neu berechnen"))
        self.btn_recalc.setToolTip(_t("Programm wurde im freien Texteditor geändert: Übersetzung, Bahn und "
                                      "Simulation jetzt aktualisieren (geschieht sonst beim Einschalten des "
                                      "Dialog-Editors und vor NC-Start)"))
        self.btn_recalc.setStyleSheet("QPushButton{background:#f5c542;color:#000;font-weight:bold}")
        self.btn_recalc.clicked.connect(self._request_recompute)
        self.btn_recalc.hide()
        self.head_tools.insertWidget(0, self.btn_recalc)
        self._stale = False
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.dbar = DialogBar(self)
        lay.addWidget(self.dbar)
        self.keymap = KeyMap(getattr(ctrl, "key_overrides", None))
        self.dlg = None  # aktiver Dialog: {"draft", "i", "line", "new", "orig"}
        self._writing = False
        self.edit = CodeEdit(pal)
        self.edit.setReadOnly(read_only)
        self.gview = CodeEdit(pal)
        self.gview.setReadOnly(True)
        self._syncing = False
        self.gview.cursorPositionChanged.connect(self._gview_clicked)
        self.edit.cursorPositionChanged.connect(self._sync_gview)
        self.gview.hide()
        self.outline = Outline(self)
        self.split = QSplitter(Qt.Horizontal)
        self.split.setChildrenCollapsible(False)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rl.addWidget(self.edit, 1)
        rl.addWidget(self.gview, 1)
        self.split.addWidget(self.outline)
        self.split.addWidget(right)
        self.split.setStretchFactor(1, 1)
        self.split.setSizes([230, 700])
        lay.addWidget(self.split, 1)
        self.btn_outline = QPushButton(_t("Gliederung"))
        self.btn_outline.setCheckable(True)
        self.btn_outline.setChecked(True)
        self.btn_outline.setToolTip(_t("Werkzeugaufrufe, Zyklen und Labels des Programms – Klick springt zum Satz"))
        self.btn_outline.toggled.connect(self.outline.setVisible)
        self.head_tools.insertWidget(0, self.btn_outline)
        self._out_timer = QTimer(self)
        self._out_timer.setSingleShot(True)
        self._out_timer.setInterval(500)
        self._out_timer.timeout.connect(self._rebuild_outline)
        self.msg = QListWidget()
        self.msg.setMaximumHeight(90)
        self.msg.itemClicked.connect(self._jump_to_message)
        lay.addWidget(self.msg)
        self.hl_kt = DialogHighlighter(self.edit.document(), pal)
        self.hl_g = GcodeHighlighter(self.gview.document(), pal)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(400)
        self._timer.timeout.connect(self.textChanged)
        self.edit.textChanged.connect(self._timer.start)
        self.edit.installEventFilter(self)
        self.edit.cursorPositionChanged.connect(self._dialog_cursor_moved)
        self.edit.textChanged.connect(self._out_timer.start)
        self.edit.cursorPositionChanged.connect(lambda: self.outline.follow(self.current_line()))
        self.doc = None
        self._dialog_mode_changed(True)

    # Dokument ------------------------------------------------------------
    def set_document(self, doc):
        self.doc = doc
        self.edit.blockSignals(True)
        self.edit.setPlainText(doc.text if doc else "")
        self.edit.blockSignals(False)
        is_ngc = bool(doc and doc.kind == "ngc")
        self._close_dialog()
        self.btn_dialog.setVisible(not self.read_only and not is_ngc)
        self._dialog_mode_changed(self.btn_dialog.isChecked())
        self.btn_kt.setText("G-Code" if is_ngc else _t("Dialog"))
        self.btn_g.setVisible(not is_ngc)
        self.hl_kt.setDocument(None if is_ngc else self.edit.document())
        if is_ngc:
            self.hl_g2 = GcodeHighlighter(self.edit.document(), self.ctrl.palette)
        self.head_label.setText(_t('Programm – {0}').format(os.path.basename(doc.path) if doc else ''))
        self._rebuild_outline()
        self.show_result(doc.result if doc else None)

    def set_palette(self, pal):
        """Farbschema zur Laufzeit wechseln (Syntaxfarben; die Editoren haben eigenes set_palette)."""
        for hl in (self.hl_kt, self.hl_g, getattr(self, "hl_g2", None)):
            if hl is not None:
                hl.set_palette(pal)

    def text(self):
        return self.edit.toPlainText()

    def show_result(self, result):
        self.msg.clear()
        errors = {}
        if result is not None:
            for m in result.messages:
                self.msg.addItem(("⚠ " if m.severity == "error" else "ℹ ") + str(m))
                self.msg.item(self.msg.count() - 1).setData(Qt.UserRole, m.line)
                if m.severity == "error":
                    errors[m.line] = m.text
            g = result.gcode
            if self.gview.toPlainText() != g:
                self.gview.setPlainText(g)
                self.gview.mark_lines = []
                self._sync_gview()
        if self.doc and self.doc.trace_errors:
            for e in self.doc.trace_errors:
                self.msg.addItem("⚠ Simulation: " + e)
        if self.doc and self.doc.findings:
            for line, text in self.doc.findings:
                self.msg.addItem(_t('⚠ Zeile {0}: {1}').format(line + 1, text))
                self.msg.item(self.msg.count() - 1).setData(Qt.UserRole, line)
                self.msg.item(self.msg.count() - 1).setData(Qt.UserRole + 1, text)
                errors.setdefault(line, text)
        self.msg.setVisible(self.msg.count() > 0)
        self.edit.set_markers(errors=errors)

    def _jump_to_message(self, item):
        line = item.data(Qt.UserRole)
        if line is not None:
            blk = self.edit.document().findBlockByNumber(line)
            self.edit.setTextCursor(QTextCursor(blk))
            self.edit.centerCursor()
            self.edit.setFocus()
        text = item.data(Qt.UserRole + 1)
        if text and line is not None and hasattr(self.ctrl, "findingSelected"):
            # Befund (Kollision, Eilgang im Material …): Simulation springt an die Stelle
            self.ctrl.findingSelected.emit(self.doc, int(line), str(text))

    def _switch(self, idx):
        self.edit.setVisible(idx == 0)
        self.gview.setVisible(idx == 1)
        self._sync_gview()
        if idx == 1:  # erst jetzt sichtbar: zur laufenden bzw. zur Cursor-Zeile scrollen
            from PyQt5.QtCore import QTimer

            QTimer.singleShot(0, lambda: self.gview._scroll_to(
                self.gview.exec_line if self.gview.exec_line >= 0 else (self.gview.mark_lines or [0])[0]))
        elif self.edit.exec_line >= 0:
            from PyQt5.QtCore import QTimer

            QTimer.singleShot(0, lambda: self.edit._scroll_to(self.edit.exec_line))

    def _sync_gview(self):
        """G-Code-Ansicht: die G-Code-Zeilen des Dialogsatzes unter dem Cursor hinterlegen."""
        if not self.gview.isVisible() or self.doc is None or self.doc.result is None or self.doc.kind == "ngc":
            return
        src = self.current_line()
        bm = self.doc.result.blockmap
        lines = [i for i, sline in enumerate(bm) if sline == src]
        self.gview.show_marked(lines)

    def _gview_clicked(self):
        """Klick in der G-Code-Ansicht: Dialog-Cursor auf den zugehörigen Satz."""
        if self.doc is None or self.doc.result is None or self._syncing or not self.gview.hasFocus():
            return  # nur echte Klicks/Tasten, nicht beim Neuladen des Textes
        src = self.doc.result.source_line_for(self.gview.textCursor().blockNumber())
        if src is None or src == self.current_line():
            return
        self._syncing = True
        try:
            self.edit.setTextCursor(QTextCursor(self.edit.document().findBlockByNumber(src)))
        finally:
            self._syncing = False

    def set_exec_line(self, src_line: int, gcode_line: int):
        self.edit.set_markers(exec_line=src_line)
        self.gview.set_markers(exec_line=gcode_line)
        if src_line is not None and src_line >= 0:
            self.outline.follow(src_line)

    def set_outline_enabled(self, on: bool):
        """Gliederung anbieten (MDI braucht sie nicht)."""
        self.btn_outline.setVisible(on)
        self.btn_outline.setChecked(on)

    def can_move(self) -> bool:
        return not self.read_only and not (self.doc and self.doc.kind == "ngc")

    def move_section(self, line: int, steps: int) -> bool:
        """Abschnitt der Gliederung (Zyklus samt Aufruf und CAD-Markierung, Werkzeugaufruf, Label)
        um steps Abschnitte verschieben – ein Rückgängig-Schritt."""
        if not self.can_move() or not steps:
            return False
        if self.dlg:
            self._close_dialog()
        text, start = self.text(), line
        for _ in range(abs(steps)):
            r = move_unit(text, start, 1 if steps > 0 else -1)
            if r is None:
                break
            text, start = r
        if text == self.text():
            return False
        c = QTextCursor(self.edit.document())
        c.beginEditBlock()
        c.select(QTextCursor.Document)
        c.insertText(text)
        c.endEditBlock()
        self.renumber(keep_line=start, join=True)
        self._rebuild_outline()
        self.outline.follow(start)
        self.goto_line(start)
        self.outline.setFocus()
        return True

    def _rebuild_outline(self):
        self.outline.rebuild(self.text(), bool(self.doc and self.doc.kind == "ngc"))

    def goto_line(self, line: int):
        """Cursor auf eine Zeile setzen (Gliederung, Meldungen)."""
        if self.dlg:
            self._close_dialog()
        cur = QTextCursor(self.edit.document().findBlockByNumber(line))
        self.edit.setTextCursor(cur)
        self.edit.centerCursor()
        self.edit.setFocus()

    def current_line(self) -> int:
        return self.edit.textCursor().blockNumber()

    # Bearbeiten ------------------------------------------------------------
    def insert_block(self, template: str):
        if self.read_only:
            return
        c = self.edit.textCursor()
        c.movePosition(QTextCursor.EndOfBlock)
        # hinter einen mehrzeiligen Satz (~) springen
        while c.block().text().rstrip().endswith("~") and c.block().next().isValid():
            c.movePosition(QTextCursor.NextBlock)
            c.movePosition(QTextCursor.EndOfBlock)
        line_no = c.blockNumber()
        text = template.replace("|", "")
        lines = text.split("\n")
        c.insertText("\n" + "\n".join(["0 " + lines[0]] + lines[1:]))
        self.renumber(keep_line=line_no + 1)
        blk = self.edit.document().findBlockByNumber(line_no + 1)
        cur = QTextCursor(blk)
        offset = template.split("\n")[0].find("|")
        if offset >= 0:
            m = re.match(r"\s*\d+\s+", blk.text())
            cur.setPosition(blk.position() + (m.end() if m else 0) + offset)
        self.edit.setTextCursor(cur)
        self.edit.setFocus()

    on_cycle_inserted = None  # Rückruf: Formular für den neuen Zyklus öffnen

    def open_insert(self, start: str = "all"):
        """Fenster "NC-Funktion einfügen" (Tasten CYCL DEF, CYCL CALL, SPEC FCT ...)."""
        if self.read_only:
            return
        from .ncinsert import NcInsertDialog

        dlg = NcInsertDialog(self, start)
        if dlg.exec_() and dlg.chosen is not None:
            self.insert_block(dlg.chosen.template)
            if dlg.chosen.cycle is not None and self.on_cycle_inserted:
                self.on_cycle_inserted()

    def renumber(self, keep_line=None, join=False):
        """Satznummern neu; join=True hängt es an den vorigen Bearbeitungsschritt (ein Rückgängig)."""
        line = keep_line if keep_line is not None else self.current_line()
        old = self.edit.toPlainText()
        new = renumber(old)
        if new != old:
            self._writing = True
            c = QTextCursor(self.edit.document())
            if join:
                c.joinPreviousEditBlock()
            else:
                c.beginEditBlock()
            c.select(QTextCursor.Document)
            c.insertText(new)
            c.endEditBlock()
            self._writing = False
        blk = self.edit.document().findBlockByNumber(line)
        if blk.isValid():
            self.edit.setTextCursor(QTextCursor(blk))

    # Dialog-Eingabe (Funktionstasten) ----------------------------
    def dialog_enabled(self) -> bool:
        return (not self.read_only and self.btn_dialog.isChecked() and not (self.doc and self.doc.kind == "ngc"))

    def show_stale(self, stale: bool):
        """Hinweis: Text geändert, Rest noch nicht neu berechnet."""
        self._stale = bool(stale)
        self.btn_recalc.setVisible(self._stale and not self.read_only)
        if self._stale:
            self.set_status(_t("Geändert – Rohteil aktualisiert, Bahn und Simulation werden beim Einschalten "
                               "des Dialog-Editors neu berechnet (oder „Neu berechnen“)."))

    def _request_recompute(self):
        self._timer.stop()
        self.recomputeRequested.emit()

    def _dialog_mode_changed(self, on):
        on = self.dialog_enabled()
        if on and getattr(self, "_stale", False):
            self._request_recompute()  # nach freiem Bearbeiten: jetzt alles berechnen
        if on:
            self.edit.setReadOnly(True)
            self.edit.setTextInteractionFlags(Qt.TextSelectableByKeyboard | Qt.TextSelectableByMouse)
        else:
            self._close_dialog()
            self.edit.setReadOnly(self.read_only)
            if not self.read_only:
                self.edit.setTextInteractionFlags(Qt.TextEditorInteraction)

    def eventFilter(self, obj, ev):
        # beim Aufräumen (Fenster wird gelöscht) kann der Python-Teil schon weg sein – Ausnahme hier
        # bricht Qt sonst hart ab
        if obj is getattr(self, "edit", None) and ev.type() == QEvent.KeyPress and self.dialog_enabled():
            return self._editor_key(ev)
        return super().eventFilter(obj, ev)

    def _editor_key(self, ev) -> bool:
        k, mods = ev.key(), ev.modifiers()
        if k in _NAV_KEYS or (mods & Qt.ControlModifier and k in (Qt.Key_End, Qt.Key_Home)):
            return False  # Cursor bewegen
        if mods & Qt.ControlModifier:
            if k == Qt.Key_Z:
                self.edit.document().undo()
                return True
            if k == Qt.Key_Y:
                self.edit.document().redo()
                return True
            return False  # Strg+C, Strg+A, Strg+S ... normal
        act = self.keymap.action(ev)
        if act is None:
            if ev.text() and ev.text().isprintable():
                self.set_status(_t('Taste „{0}“ ist im Dialog-Editor nicht belegt – Satz über Funktionstaste beginnen (z. B. {1} = L).').format(ev.text(), self.keymap.label('L')), error=True)
            return True
        self.do_action(act)
        return True

    def set_status(self, text, error=False):
        if hasattr(self.ctrl, "notify") and error:
            pass
        self.dbar.hint.setText(text)
        self.dbar.hint.setStyleSheet("color: #d23b2f" if error else "color: gray")
        self.dbar.hint.setVisible(True)
        if self.dlg is None:
            self.dbar.prompt.setText("")
            self.dbar.input.hide()
            self.dbar.show()
            QTimer.singleShot(4000, lambda: self.dlg is None and self.dbar.hide())

    def do_action(self, act: str):
        """Aktion einer Steuerungstaste (PC-Tastatur, Bildschirm-Tastatur oder später Matrixtastatur)."""
        if self.read_only:
            return
        if not self.dialog_enabled():
            # freier Editor: Funktionstasten fügen die Vorlage ein
            if act in TEMPLATES:
                self.insert_block(TEMPLATES[act])
            elif act in ("CYCL DEF", "CYCL CALL", "SPEC FCT"):
                self.open_insert({"CYCL DEF": "cycl_def", "CYCL CALL": "cycl_call", "SPEC FCT": "spec"}[act])
            return
        if act in ("ENT", "NO ENT", "END") and self.dlg is not None:
            self.dialog_action(act)
            return
        if act == "DEL":
            if self.dlg is not None:
                self.dialog_action("DEL")
            else:
                self.delete_current_block()
            return
        if self.dlg is not None:
            self.dialog_action("END")  # neue Funktionstaste beendet den laufenden Satz
            if self.dlg is not None:
                return  # Pflichtangabe fehlt noch
        if act in kd.DIALOGS:
            self.start_new(act)
        elif act in ("CYCL DEF", "CYCL CALL", "SPEC FCT"):
            self.open_insert({"CYCL DEF": "cycl_def", "CYCL CALL": "cycl_call", "SPEC FCT": "spec"}[act])
        elif act in ("ENT", "GOTO"):
            self.start_edit(self.current_line())
        elif act == "END":
            pass
        else:
            self.set_status(_t('{0}: noch nicht verfügbar').format(act.replace(chr(10), ' ')), error=True)

    # Satzgrenzen
    def _block_range(self, line):
        """(erste, letzte Zeile) des NC-Satzes, der Zeile ``line`` enthält (mehrzeilig mit ~)."""
        doc = self.edit.document()
        first = line
        while first > 0 and doc.findBlockByNumber(first - 1).text().rstrip().endswith("~"):
            first -= 1
        last = first
        while doc.findBlockByNumber(last).text().rstrip().endswith("~") and last + 1 < doc.blockCount():
            last += 1
        return first, last

    def _replace_line(self, line, text):
        blk = self.edit.document().findBlockByNumber(line)
        c = QTextCursor(blk)
        c.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
        self._writing = True
        c.insertText(text)
        self._writing = False

    def start_new(self, kind: str):
        doc = self.edit.document()
        cur = self.current_line()
        _, last = self._block_range(cur)
        at = last + 1
        txt = doc.findBlockByNumber(last).text().upper()
        if "END PGM" in txt:
            at = self._block_range(last)[0]  # nie hinter END PGM
        if "BEGIN PGM" in doc.findBlockByNumber(0).text().upper():
            at = max(at, 1)
        draft = kd.Draft(kind)
        self._writing = True
        if at >= doc.blockCount():
            c = QTextCursor(doc)
            c.movePosition(QTextCursor.End)
            c.insertText("\n0 " + kind)
        else:
            c = QTextCursor(doc.findBlockByNumber(at))
            c.insertText("0 " + kind + "\n")
        self._writing = False
        self.renumber(keep_line=at, join=True)
        self.dlg = {"draft": draft, "i": 0, "line": at, "new": True, "orig": None}
        self._write_draft()
        self._show_step()

    def start_edit(self, line: int):
        first, last = self._block_range(line)
        text = self.edit.document().findBlockByNumber(first).text()
        if first != last or re.search(r"CYCL DEF", text, re.I):
            if re.search(r"CYCL DEF", text, re.I):
                self.set_status(_t("Zyklus: Werte im Formular eingeben, Abschluss mit „Bestätigen“"))
                return
        draft = kd.parse_line(text)
        if draft is None:
            self.set_status(_t("Dieser Satz kann nicht im Dialog geändert werden – Dialog-Editor ausschalten, "
                            "um ihn als Text zu bearbeiten."), error=True)
            return
        self.dlg = {"draft": draft, "i": 0, "line": first, "new": False, "orig": text}
        self._show_step()

    def _write_draft(self):
        d = self.dlg
        blk = self.edit.document().findBlockByNumber(d["line"])
        m = _BLOCKNR.match(blk.text())
        num = m.group(1) if m else "0"
        body = kd.format_draft(d["draft"], kd.next_free_label(self.edit.toPlainText()))
        if d["draft"].comment:
            body += " " + d["draft"].comment
        self._replace_line(d["line"], f"{num} {body}")
        self.edit.setTextCursor(QTextCursor(self.edit.document().findBlockByNumber(d["line"])))

    def _show_step(self, error=""):
        d = self.dlg
        step = d["draft"].steps[d["i"]]
        self.dbar.input.show()
        self.dbar.show_step(d["draft"].kind, step, kd.step_value_text(d["draft"], step), error)

    def dialog_step(self, delta):
        if self.dlg is None:
            return
        self.dlg["i"] = max(0, min(self.dlg["i"] + delta, len(self.dlg["draft"].steps) - 1))
        self._show_step()

    def dialog_choose(self, value):
        self.dbar.input.setText(value)
        self.dialog_action("ENT")

    def dialog_action(self, act):
        d = self.dlg
        if d is None:
            return
        draft = d["draft"]
        step = draft.steps[d["i"]]
        text = self.dbar.input.text()
        try:
            if act == "ENT":
                kd.apply(draft, step, text, editing=not d["new"])
            elif act == "NO ENT":
                kd.no_ent(draft, step)
            elif act == "END":
                if text.strip() and text.strip() != kd.step_value_text(draft, step):
                    kd.apply(draft, step, text, editing=not d["new"])
                missing = [i for i, s in enumerate(draft.steps) if s.required and s.key not in draft.values]
                if missing:
                    d["i"] = missing[0]
                    self._write_draft()
                    self._show_step(_t("Eingabe erforderlich"))
                    return
                if d["new"]:  # fehlende Angaben mit Vorgabewerten ergänzen
                    kd.fill_defaults(draft, kd.active_comp(self.edit.toPlainText().split("\n"), d["line"]))
                self._write_draft()
                self._close_dialog(_t('Satz {0} übernommen').format(draft.kind))
                return
            elif act == "DEL":
                self._cancel_dialog()
                return
        except kd.InputError as e:
            self._show_step(str(e))
            self.dbar.input.setText(text)
            return
        self._write_draft()
        d["i"] += 1
        if d["i"] >= len(draft.steps):
            self._close_dialog(_t('Satz {0} übernommen').format(draft.kind))
        else:
            self._show_step()

    def _cancel_dialog(self):
        d = self.dlg
        self.dlg = None
        if d["new"]:
            line = d["line"]
            c = QTextCursor(self.edit.document().findBlockByNumber(line))
            c.movePosition(QTextCursor.NextBlock, QTextCursor.KeepAnchor)
            self._writing = True
            c.removeSelectedText()
            self._writing = False
            self.renumber(keep_line=max(line - 1, 0), join=True)
        else:
            self._replace_line(d["line"], d["orig"])
        self._close_dialog(_t("Eingabe abgebrochen"))

    def _close_dialog(self, msg=""):
        self.dlg = None
        self.dbar.hide()
        if msg:
            self.set_status(msg)
        self.edit.setFocus()

    def _dialog_cursor_moved(self):
        if self.dlg is not None and not self._writing and self.current_line() != self.dlg["line"]:
            self._close_dialog()  # Cursor woanders hin: Satz mit den übernommenen Werten beendet

    def delete_current_block(self):
        line = self.current_line()
        first, last = self._block_range(line)
        txt = self.edit.document().findBlockByNumber(first).text().upper()
        if "BEGIN PGM" in txt or "END PGM" in txt:
            self.set_status("BEGIN PGM / END PGM kann nicht gelöscht werden", error=True)
            return
        doc = self.edit.document()
        c = QTextCursor(doc.findBlockByNumber(first))
        end_blk = doc.findBlockByNumber(last)
        if end_blk.next().isValid():
            c.setPosition(end_blk.next().position(), QTextCursor.KeepAnchor)
        else:
            c.setPosition(end_blk.position() + len(end_blk.text()), QTextCursor.KeepAnchor)
        self._writing = True
        c.removeSelectedText()
        self._writing = False
        self.renumber(keep_line=min(first, doc.blockCount() - 1), join=True)
        self.set_status(_t("Satz gelöscht (Strg+Z stellt ihn wieder her)"))


class KeyboardWS(Workspace):
    """Bildschirm-Tastatur im Aufbau des Steuerungs-Tastenfelds (Bahnfunktionen, Programm, Dialog).

    Jede Taste löst dieselbe Aktion aus wie die PC-Taste (Tooltip) bzw. später die Matrixtastatur.
    """

    title = _t("Tastatur")
    key = "keyboard"

    PATH = [["APPR DEP", "FK", None, "CHF", "L"], ["CR", "RND", "CT", "CC", "C"]]
    PROGRAM = [["TOUCH PROBE", "CYCL DEF", "CYCL CALL", "LBL SET", "LBL CALL"],
               ["STOP", "TOOL DEF", "TOOL CALL", "SPEC FCT", "PGM CALL"]]
    DIALOG = [["ENT", "NO ENT", "END", "DEL", "GOTO"]]

    def __init__(self, ctrl, program_ws: ProgramWS):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.program_ws = program_ws
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(8, 8, 8, 8)
        km = program_ws.keymap
        for title, rows in ((_t("Bahnfunktionen"), self.PATH), (_t("Programmfunktionen"), self.PROGRAM),
                            (_t("Dialog"), self.DIALOG)):
            box = QGroupBox(title)
            grid = QGridLayout(box)
            grid.setSpacing(5)
            for r, row in enumerate(rows):
                for col, act in enumerate(row):
                    if act is None:
                        sp = QWidget()
                        sp.setMinimumSize(64, 52)
                        grid.addWidget(sp, r, col)
                        continue
                    label, desc = ACTIONS[act]
                    b = QPushButton(label)
                    b.setMinimumSize(64, 52)
                    b.setFocusPolicy(Qt.NoFocus)
                    pc = km.label(act)
                    b.setToolTip(f"{desc}" + (f"\nPC-Taste: {pc}" if pc else ""))
                    b.setStyleSheet("font-weight: bold")
                    b.clicked.connect(lambda _=False, a=act: program_ws.do_action(a))
                    grid.addWidget(b, r, col)
            lay.addWidget(box)
        more = QGroupBox(_t("Weitere"))
        grid = QGridLayout(more)
        for i, k in enumerate(["Q", "M30", "TCPM", "* Gliederung"]):
            b = QPushButton(_t("* Gliederung") if k == "* Gliederung" else k)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, key=k: program_ws.insert_block(TEMPLATES[key]))
            grid.addWidget(b, 0, i)
        for i, (txt, fn) in enumerate(((_t("NC-Funktion einfügen"), lambda: program_ws.open_insert("all")),
                                       (_t("Satznummern neu"), lambda: program_ws.renumber()))):
            b = QPushButton(txt)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(fn)
            grid.addWidget(b, 1, i * 2, 1, 2)
        lay.addWidget(more)
        legend = QLabel(self._legend(km))
        legend.setWordWrap(True)
        legend.setStyleSheet("color: gray")
        lay.addWidget(legend)
        lay.addStretch(1)

    @staticmethod
    def _legend(km) -> str:
        parts = [f"{a.replace(chr(10), ' ')} = {km.label(a)}" for a in
                 ("L", "C", "CC", "CR", "CT", "RND", "CHF", "TOOL CALL", "CYCL DEF", "LBL SET", "LBL CALL", "STOP",
                  "END", "DEL")]
        return _t("PC-Tasten im Dialog-Editor: ") + " · ".join(parts) + \
            _t(". Enter auf einem Satz ändert ihn Parameter für Parameter.")

    def _insert_cycle(self, num):
        self.program_ws.insert_block(template_for(num))
        if self.program_ws.on_cycle_inserted:
            self.program_ws.on_cycle_inserted()
