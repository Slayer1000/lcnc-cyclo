"""Arbeitsbereich Programm (Klartext-/G-Code-Editor) und Klartext-Tastatur."""

from __future__ import annotations

import os
import re

from PyQt5.QtCore import QRegularExpression, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QTextCursor, QTextFormat
from PyQt5.QtWidgets import (
    QButtonGroup, QGridLayout, QLabel, QListWidget, QMenu, QPlainTextEdit, QPushButton,
    QTextEdit, QToolButton, QVBoxLayout,
)

from ..klartext import CYCLES
from ..klartext.cycles import CHAPTERS, template_for
from ..klartext.format import PLANE_TEMPLATES, TEMPLATES, renumber
from .frame import Workspace


def _fmt(color, bold=False, italic=False):
    f = QTextCharFormat()
    f.setForeground(QColor(color))
    if bold:
        f.setFontWeight(QFont.Bold)
    f.setFontItalic(italic)
    return f


class KlartextHighlighter(QSyntaxHighlighter):
    def __init__(self, doc, pal):
        super().__init__(doc)
        kw = r"\b(BEGIN PGM|END PGM|BLK FORM|TOOL CALL|TOOL DEF|CALL LBL|CALL PGM|LBL|REP|L|CC|C|CR|CT|RND|CHF|" \
             r"R0|RL|RR|FMAX|FAUTO|DR[+-]|STOP|FUNCTION|TCPM|RESET|PLANE|FN \d+:|TRANS DATUM|PATTERN DEF|" \
             r"SPATIAL|PROJECTED|EULER|VECTOR|POINTS|RELATIV|AXIAL|MOVE|TURN|STAY)(?=\s|$|\d|[+-])"
        self.rules = [
            (QRegularExpression(kw), _fmt(pal.syn_keyword, bold=True)),
            (QRegularExpression(r"\bCYCL (DEF|CALL)\b[^~;]*"), _fmt(pal.syn_cycle, bold=True)),
            (QRegularExpression(r"\bQ[LRS]?\d+"), _fmt(pal.syn_param, bold=True)),
            (QRegularExpression(r"\bM\d+\b"), _fmt(pal.syn_cycle)),
            (QRegularExpression(r"^\s*\d+(?=\s)"), _fmt(pal.syn_blocknr)),
            (QRegularExpression(r";.*$"), _fmt(pal.syn_comment, italic=True)),
            (QRegularExpression(r"^\s*\d*\s*\*.*$"), _fmt(pal.syn_comment, bold=True)),
        ]

    def highlightBlock(self, text):
        for rx, fmt in self.rules:
            it = rx.globalMatch(text)
            while it.hasNext():
                m = it.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), fmt)


class GcodeHighlighter(QSyntaxHighlighter):
    def __init__(self, doc, pal):
        super().__init__(doc)
        self.rules = [
            (QRegularExpression(r"\b[GM]\d+(\.\d)?"), _fmt(pal.syn_keyword, bold=True)),
            (QRegularExpression(r"#<[^>]+>|#\d+"), _fmt(pal.syn_param, bold=True)),
            (QRegularExpression(r"(?i)\bo(<[^>]+>|\d+)\s+\w+"), _fmt(pal.syn_cycle, bold=True)),
            (QRegularExpression(r"\([^)]*\)|;.*$"), _fmt(pal.syn_comment, italic=True)),
        ]

    def highlightBlock(self, text):
        for rx, fmt in self.rules:
            it = rx.globalMatch(text)
            while it.hasNext():
                m = it.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), fmt)


class CodeEdit(QPlainTextEdit):
    def __init__(self, pal):
        super().__init__()
        self.pal = pal
        f = QFont("DejaVu Sans Mono", 12)
        self.setFont(f)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.error_lines: dict[int, str] = {}
        self.exec_line = -1
        self.cursorPositionChanged.connect(self._update_selections)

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


class ProgramWS(Workspace):
    """Programm-Arbeitsbereich. Ansicht umschaltbar: Klartext | G-Code (übersetzt).

    Für .ngc-Dateien arbeitet er als direkter LinuxCNC-G-Code-Editor.
    """

    title = "Programm"
    key = "program"
    textChanged = pyqtSignal()

    def __init__(self, ctrl, read_only=False):
        super().__init__(ctrl)
        self.read_only = read_only
        pal = ctrl.palette
        self.head_label.setText(self.title)
        self.view_group = QButtonGroup(self)
        self.btn_kt = QPushButton("Klartext")
        self.btn_g = QPushButton("G-Code")
        for i, b in enumerate((self.btn_kt, self.btn_g)):
            b.setCheckable(True)
            self.view_group.addButton(b, i)
            self.head_tools.addWidget(b)
        self.btn_kt.setChecked(True)
        self.view_group.idClicked.connect(self._switch)
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.edit = CodeEdit(pal)
        self.edit.setReadOnly(read_only)
        self.gview = CodeEdit(pal)
        self.gview.setReadOnly(True)
        self.gview.hide()
        lay.addWidget(self.edit, 1)
        lay.addWidget(self.gview, 1)
        self.msg = QListWidget()
        self.msg.setMaximumHeight(90)
        self.msg.itemClicked.connect(self._jump_to_message)
        lay.addWidget(self.msg)
        self.hl_kt = KlartextHighlighter(self.edit.document(), pal)
        self.hl_g = GcodeHighlighter(self.gview.document(), pal)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(400)
        self._timer.timeout.connect(self.textChanged)
        self.edit.textChanged.connect(self._timer.start)
        self.doc = None

    # Dokument ------------------------------------------------------------
    def set_document(self, doc):
        self.doc = doc
        self.edit.blockSignals(True)
        self.edit.setPlainText(doc.text if doc else "")
        self.edit.blockSignals(False)
        is_ngc = bool(doc and doc.kind == "ngc")
        self.btn_kt.setText("G-Code" if is_ngc else "Klartext")
        self.btn_g.setVisible(not is_ngc)
        self.hl_kt.setDocument(None if is_ngc else self.edit.document())
        if is_ngc:
            self.hl_g2 = GcodeHighlighter(self.edit.document(), self.ctrl.palette)
        self.head_label.setText(f"Programm – {os.path.basename(doc.path) if doc else ''}")
        self.show_result(doc.result if doc else None)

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
        if self.doc and self.doc.trace_errors:
            for e in self.doc.trace_errors:
                self.msg.addItem("⚠ Simulation: " + e)
        if self.doc and self.doc.findings:
            for line, text in self.doc.findings:
                self.msg.addItem(f"⚠ Zeile {line + 1}: {text}")
                self.msg.item(self.msg.count() - 1).setData(Qt.UserRole, line)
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

    def _switch(self, idx):
        self.edit.setVisible(idx == 0)
        self.gview.setVisible(idx == 1)

    def set_exec_line(self, src_line: int, gcode_line: int):
        self.edit.set_markers(exec_line=src_line)
        self.gview.set_markers(exec_line=gcode_line)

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

    def renumber(self, keep_line=None):
        line = keep_line if keep_line is not None else self.current_line()
        self.edit.setPlainText(renumber(self.edit.toPlainText()))
        blk = self.edit.document().findBlockByNumber(line)
        if blk.isValid():
            self.edit.setTextCursor(QTextCursor(blk))


class KeyboardWS(Workspace):
    """Klartext-Tastatur: Bahnfunktionen und Zyklen wie das Tastenfeld der TNC."""

    title = "Tastatur"
    key = "keyboard"

    def __init__(self, ctrl, program_ws: ProgramWS):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.program_ws = program_ws
        grid = QGridLayout(self.body)
        grid.setContentsMargins(8, 8, 8, 8)
        grid.setSpacing(6)
        keys = ["L", "CC", "C", "CR", "CT", "RND", "CHF", "LBL SET", "LBL CALL", "TOOL CALL",
                "CYCL CALL", "Q", "STOP", "M30", "TCPM", "* Gliederung"]
        for i, k in enumerate(keys):
            b = QPushButton(k)
            b.setMinimumHeight(40)
            b.clicked.connect(lambda _=False, key=k: program_ws.insert_block(TEMPLATES[key]))
            grid.addWidget(b, i // 4, i % 4)
        cyc = QToolButton()
        cyc.setText("CYCL DEF ▾")
        cyc.setMinimumHeight(40)
        cyc.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(cyc)
        groups: dict = {}
        for c in sorted(CYCLES.values(), key=lambda c: c.number):
            if c.chapter == 13:  # Drehzyklen (Fräs-Dreh-Maschinen) ausblenden
                continue
            groups.setdefault(c.chapter, []).append(c)
        for chap in sorted(groups):
            sub = menu.addMenu(CHAPTERS.get(chap, "Sonstige"))
            for c in groups[chap]:
                mark = "✓ " if c.impl else "   "
                sub.addAction(f"{mark}{c.number} {c.name}", lambda c=c: self._insert_cycle(c.number))
        cyc.setMenu(menu)
        row = len(keys) // 4
        grid.addWidget(cyc, row, 0, 1, 2)
        spec = QToolButton()
        spec.setText("SPEC FCT ▾")
        spec.setMinimumHeight(40)
        spec.setPopupMode(QToolButton.InstantPopup)
        smenu = QMenu(spec)
        plane = smenu.addMenu("Bearbeitungsebene (PLANE)")
        trans = smenu.addMenu("Koordinatenumrechnung (TRANS)")
        for name, tpl in PLANE_TEMPLATES.items():
            (trans if name.startswith("TRANS") else plane).addAction(
                name, lambda t=tpl: program_ws.insert_block(t))
        spec.setMenu(smenu)
        grid.addWidget(spec, row, 2, 1, 2)
        row += 1
        ren = QPushButton("Satznummern neu")
        ren.clicked.connect(lambda: program_ws.renumber())
        grid.addWidget(ren, row, 0, 1, 4)
        hint = QLabel("Satz wird hinter der Cursorzeile eingefügt. Satznummern werden automatisch vergeben.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray")
        grid.addWidget(hint, row + 1, 0, 1, 4)
        grid.setRowStretch(row + 2, 1)

    on_cycle_inserted = None

    def _insert_cycle(self, num):
        self.program_ws.insert_block(template_for(num))
        if self.on_cycle_inserted:
            self.on_cycle_inserted()
