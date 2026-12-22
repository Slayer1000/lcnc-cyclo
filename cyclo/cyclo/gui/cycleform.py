"""Spalte/Arbeitsbereich Formular: Zyklusparameter dialoggeführt eingeben, mit Hilfsbild.

Aufbau des Formulars:
- Steht der Cursor auf einem CYCL-DEF-Satz, zeigt das Formular alle Parameter, gruppiert nach
  Funktion (Geometrie, Standard, Erweitert, Sicherheit); Gruppen lassen sich einklappen.
- Der aktive Parameter ist farbig, darüber Dialogfrage, Eingabebereich und Hilfsbild.
- Jede Eingabe schreibt den **kompletten** Satz neu (fehlende Parameter mit Vorgabewert).
- **Bestätigen** prüft alle Eingaben und schließt den NC-Satz ab (Cursor auf den nächsten Satz),
  **Verwerfen** stellt den Satz wie vor dem Bearbeiten wieder her (neu eingefügt: entfernt),
  **Zeile löschen** entfernt den Satz.
- Navigation: Enter/↓ nächster, ↑ voriger Parameter, Bild↓/Bild↑ derselbe Parameter im
  nächsten/vorigen Zyklus, Strg+Enter Bestätigen.
"""

from __future__ import annotations

from ..i18n import N_, _t

_MODE_NAMES = (N_("inkremental"), N_("absolut"))

import re

from PyQt5.QtCore import QByteArray, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QKeySequence, QTextCursor
from PyQt5.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QShortcut, QHeaderView, QLabel, QLineEdit, QPushButton, QSizePolicy,
    QSplitter, QStackedWidget, QStyledItemDelegate, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

try:
    from PyQt5.QtSvg import QSvgRenderer
except ImportError:  # QtSvg fehlt -> Formular ohne Bild
    QSvgRenderer = None

from PyQt5.QtCore import QRectF
from PyQt5.QtGui import QPainter


class SvgView(QWidget):
    """Zeigt ein SVG mit festem Seitenverhältnis (QSvgWidget würde verzerren)."""

    def __init__(self):
        super().__init__()
        self.renderer = QSvgRenderer()

    def load(self, data):
        self.renderer.load(data)
        self.update()

    def paintEvent(self, _):
        if not self.renderer.isValid():
            return
        sz = self.renderer.defaultSize()
        w, h = self.width(), self.height()
        s = min(w / max(sz.width(), 1), h / max(sz.height(), 1))
        tw, th = sz.width() * s, sz.height() * s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.renderer.render(p, QRectF((w - tw) / 2, (h - th) / 2, tw, th))
        p.end()

from ..dialog.cycles import GROUPS, REGISTRY, param_group
from ..dialog.format import (
    cycle_values, find_cycle_block, format_cycle_block, norm_value, parse_range,
)
from .frame import Workspace

_TOOL_RX = re.compile(r'^\s*\d*\s*/?\s*(TOOL\s+(?:CALL|DEF))\b\s*("[^"]*"|\d+(?:\.\d+)?|[A-Za-z_][\w.\-]*)?', re.I)
from .helpimages import help_svg

_CYC = re.compile(r"^\s*\d*\s*CYCL DEF\s+(\d+)", re.I)
Q_ROLE = Qt.UserRole


class _ValueDelegate(QStyledItemDelegate):
    """Werteingabe; bei Parametern mit Auswahlwerten eine Auswahlliste (wie GOTO)."""

    def __init__(self, form):
        super().__init__(form.tree)
        self.form = form

    def createEditor(self, parent, option, index):
        p = self.form.param_at(index)
        if p is not None and p.options:
            cb = QComboBox(parent)
            cb.setEditable(True)
            for a, b in p.options:
                cb.addItem(f"{a}  {b}", a)
            return cb
        ed = QLineEdit(parent)
        ed.setFont(self.form.tree.font())
        return ed

    def updateEditorGeometry(self, ed, option, index):
        # mindestens so hoch wie das Eingabefeld selbst, mittig auf der Zeile
        r = option.rect
        h = max(r.height(), ed.sizeHint().height())
        ed.setGeometry(r.x(), r.y() + (r.height() - h) // 2, r.width(), h)

    def sizeHint(self, option, index):
        sz = super().sizeHint(option, index)
        sz.setHeight(max(sz.height(), option.fontMetrics.height() + 12))
        return sz

    def setEditorData(self, ed, index):
        v = index.data(Qt.EditRole) or ""
        if isinstance(ed, QComboBox):
            plain = v.lstrip("+")
            i = next((k for k in range(ed.count()) if str(ed.itemData(k)).lstrip("+") == plain), -1)
            if i >= 0:
                ed.setCurrentIndex(i)
            else:
                ed.setEditText(v)
        else:
            ed.setText(v)
            ed.selectAll()

    def setModelData(self, ed, model, index):
        if isinstance(ed, QComboBox):
            txt = ed.currentText().strip()
            i = ed.currentIndex()
            if i >= 0 and ed.itemText(i) == txt:
                txt = str(ed.itemData(i))
            else:
                txt = txt.split()[0] if txt else ""
        else:
            txt = ed.text().strip()
        model.setData(index, txt, Qt.EditRole)


class _Tree(QTreeWidget):
    def __init__(self, form):
        super().__init__()
        self.form = form

    def keyPressEvent(self, ev):
        k, mod = ev.key(), ev.modifiers()
        if k in (Qt.Key_Return, Qt.Key_Enter) and mod & Qt.ControlModifier:
            self.form.confirm()
        elif k in (Qt.Key_Return, Qt.Key_Enter):
            it = self.currentItem()
            if it is not None and it.data(0, Q_ROLE) is not None:
                self.editItem(it, 2)
            elif it is not None:
                it.setExpanded(not it.isExpanded())
        elif k == Qt.Key_PageDown:
            self.form.same_param_other_cycle(+1)
        elif k == Qt.Key_PageUp:
            self.form.same_param_other_cycle(-1)
        else:
            super().keyPressEvent(ev)


class CycleFormWS(Workspace):
    title = _t("Formular")
    key = "form"

    def __init__(self, ctrl, program_ws):
        super().__init__(ctrl)
        self.head_label.setText(self.title)
        self.pws = program_ws
        outer = QVBoxLayout(self.body)
        outer.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack)
        self.cycle_page = QWidget()
        self.stack.addWidget(self.cycle_page)
        lay = QVBoxLayout(self.cycle_page)
        lay.setContentsMargins(6, 6, 6, 6)
        self.caption = QLabel(_t("Cursor auf einen CYCL DEF-Satz setzen oder Zyklus einfügen"))
        self.caption.setFont(QFont("DejaVu Sans", 12, QFont.Bold))
        self.caption.setWordWrap(True)
        lay.addWidget(self.caption)
        self.cad_note = QLabel("")
        self.cad_note.setWordWrap(True)
        self.cad_note.setStyleSheet("color: white; background: #2f7d32; border-radius: 4px; padding: 3px 8px;")
        self.cad_note.setToolTip(_t("Werte stammen aus dem CAD-Modell; die Flächen sind im Arbeitsbereich "
                                    "CAD-Modell grün markiert"))
        self.cad_note.hide()
        lay.addWidget(self.cad_note)
        split = QSplitter(Qt.Vertical)
        lay.addWidget(split, 1)
        top = QWidget()
        tl = QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        if QSvgRenderer is not None:
            self.image = SvgView()
            self.image.setMinimumSize(240, 170)
            self.image.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            tl.addWidget(self.image, 1)
        else:
            self.image = None
            tl.addWidget(QLabel(_t("(PyQt5.QtSvg fehlt – keine Hilfsbilder)")))
        self.prompt = QLabel("")
        self.prompt.setFont(QFont("DejaVu Sans", 13, QFont.Bold))
        self.prompt.setWordWrap(True)
        tl.addWidget(self.prompt)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color: gray")
        tl.addWidget(self.info)
        split.addWidget(top)
        self.tree = _Tree(self)
        self.tree.setColumnCount(4)
        self.tree.setHeaderLabels(["Q", _t("Parameter"), _t("Wert"), ""])
        self.tree.header().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tree.setRootIsDecorated(True)
        self.tree.setAlternatingRowColors(False)
        self.tree.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.SelectedClicked |
                                  QAbstractItemView.AnyKeyPressed)
        self.tree.setItemDelegateForColumn(2, _ValueDelegate(self))
        self.tree.currentItemChanged.connect(self._current_changed)
        self.tree.itemChanged.connect(self._item_changed)
        self.tree.itemCollapsed.connect(lambda it: self.collapsed.add(it.data(0, Qt.UserRole + 7) or it.text(0)))
        self.tree.itemExpanded.connect(lambda it: self.collapsed.discard(it.data(0, Qt.UserRole + 7) or it.text(0)))
        split.addWidget(self.tree)
        split.setSizes([400, 300])
        nav = QHBoxLayout()
        for txt, tip, fn in (("◀", _t("voriger Parameter (↑)"), lambda: self.step(-1)),
                             ("▶", _t("nächster Parameter (Enter/↓)"), lambda: self.step(+1)),
                             (_t("⇞ Zyklus"), _t("derselbe Parameter im vorigen Zyklus (Bild↑)"),
                              lambda: self.same_param_other_cycle(-1)),
                             (_t("Zyklus ⇟"), _t("derselbe Parameter im nächsten Zyklus (Bild↓)"),
                              lambda: self.same_param_other_cycle(+1))):
            b = QPushButton(txt)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            nav.addWidget(b)
        nav.addStretch(1)
        lay.addLayout(nav)
        row = QHBoxLayout()
        self.btn_ok = QPushButton(_t("Bestätigen"))
        self.btn_ok.setToolTip(_t("Eingaben prüfen und NC-Satz abschließen (Strg+Enter)"))
        self.btn_ok.setMinimumHeight(38)
        self.btn_ok.setAutoDefault(True)  # Enter auf dem fokussierten Knopf = Bestätigen
        self.btn_ok.setStyleSheet("QPushButton { background: #2f7d32; color: white; font-weight: bold; }")
        self.btn_ok.clicked.connect(self.confirm)
        self.btn_discard = QPushButton(_t("Verwerfen"))
        self.btn_discard.setMinimumHeight(38)
        self.btn_discard.setToolTip(_t("Änderungen verwerfen und NC-Satz abschließen"))
        self.btn_discard.clicked.connect(self.discard)
        self.btn_delete = QPushButton(_t("Zeile löschen"))
        self.btn_delete.setMinimumHeight(38)
        self.btn_delete.clicked.connect(self.delete_block)
        for b in (self.btn_ok, self.btn_discard, self.btn_delete):
            row.addWidget(b)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        for seq in ("Ctrl+Return", "Ctrl+Enter"):
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(self.confirm)
        # Strg+Enter auch im Editor, wenn der Cursor in einem Zyklus steht
        for seq in ("Ctrl+Return", "Ctrl+Enter"):
            sc = QShortcut(QKeySequence(seq), self.pws.edit)
            sc.setContext(Qt.WidgetShortcut)
            sc.activated.connect(self.confirm)

        self.cycle = None
        self.block = None  # (start, end, num)
        self.snapshot = None  # Satz vor dem Bearbeiten (für Verwerfen)
        self.new_block = False
        self.items: dict[int, QTreeWidgetItem] = {}
        self.collapsed: set[str] = {"Erweitert"}
        self._updating = False
        self._last_key = None
        self._step_timer = QTimer(self)
        self._step_timer.setSingleShot(True)
        self._step_timer.setInterval(0)
        self._step_timer.timeout.connect(lambda: self.step(+1, edit=True))
        # Werkzeugauswahl, solange der Cursor auf TOOL CALL / TOOL DEF steht
        from .tooltables import ToolPicker

        self.tool_page = QWidget()
        tl2 = QVBoxLayout(self.tool_page)
        tl2.setContentsMargins(6, 6, 6, 6)
        self.picker = ToolPicker(ctrl)
        self.picker.picked.connect(self.take_tool)
        tl2.addWidget(self.picker)
        self.stack.addWidget(self.tool_page)
        self._tool_line = None
        self.pws.edit.cursorPositionChanged.connect(self._cursor_moved)
        self._set_buttons(False)
        self._show_image(None, None)

    on_cad_marker = None   # Rückruf (Kennungen | None): Geometrie im CAD-Modell markieren

    def _show_cad_marker(self, mk):
        """Zyklus stammt aus dem CAD-Modell (Markierung „; CAD … #…“ davor): Hinweis zeigen."""
        if mk is None:
            self.cad_note.hide()
        else:
            self.cad_note.setText(_t("◆ Aus CAD-Modell: {0}").format(mk[0]))
            self.cad_note.show()
        if self.on_cad_marker:
            self.on_cad_marker(mk[1] if mk else None)

    # --------------------------------------------------------------- Hilfen
    def _set_buttons(self, on):
        for b in (self.btn_ok, self.btn_discard, self.btn_delete):
            b.setEnabled(on)

    def _show_image(self, num, q):
        if self.image is None:
            return
        svg = help_svg(num, q) if num is not None else None
        if svg is None:
            svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 300"><rect width="420" height="300" '
                   'fill="#ffffff"/><text x="210" y="150" font-size="14" fill="#8a9199" text-anchor="middle" '
                   'font-family="DejaVu Sans">' + _t("kein Hilfsbild") + '</text></svg>')
        self.image.load(QByteArray(svg.encode()))

    def _lines(self):
        return self.pws.edit.toPlainText().split("\n")

    def param_at(self, index):
        it = self.tree.itemFromIndex(index)
        q = it.data(0, Q_ROLE) if it is not None else None
        return self.cycle.param(q) if (self.cycle is not None and q is not None) else None

    def _param_items(self, visible_only=True):
        out = []
        for g in range(self.tree.topLevelItemCount()):
            grp = self.tree.topLevelItem(g)
            if visible_only and not grp.isExpanded():
                continue
            for i in range(grp.childCount()):
                out.append(grp.child(i))
        return out

    def _set_cursor_line(self, line):
        blk = self.pws.edit.document().findBlockByNumber(line)
        if blk.isValid():
            self.pws.edit.setTextCursor(QTextCursor(blk))

    # --------------------------------------------------------------- Satz laden
    def _tool_call_on(self, line):
        """Steht in der Zeile ein TOOL CALL/TOOL DEF? -> (Werkzeug-Text oder "", Spanne im Text) sonst None."""
        blk = self.pws.edit.document().findBlockByNumber(line)
        m = _TOOL_RX.match(blk.text()) if blk.isValid() else None
        if not m:
            return None
        v = m.group(2) or ""
        if not v or v.upper() in ("X", "Y", "Z"):    # nur Spindelachse, noch kein Werkzeug
            return "", (m.end(1), m.end(1))
        return v, m.span(2)

    def _cursor_moved(self):
        if self._updating:
            return
        line = self.pws.edit.textCursor().blockNumber()
        tc = self._tool_call_on(line)
        if tc is not None:
            if self.block is not None:
                self._clear()
            if self._tool_line != (line, tc[0]):
                from ..cutdata import program_wmat

                self._tool_line = (line, tc[0])
                self.picker.caption.setText(_t("Werkzeug wählen – Doppelklick oder „Werkzeug übernehmen“"))
                self.picker.set_wmat(program_wmat(self._lines(), line))
                self.picker.show_for(tc[0])
            self.stack.setCurrentWidget(self.tool_page)
            self.head_label.setText(_t("Werkzeuge"))
            return
        if self._tool_line is not None:
            self._tool_line = None
            self.stack.setCurrentWidget(self.cycle_page)
            self.head_label.setText(self.title)
        lines = self._lines()
        blk = find_cycle_block(lines, line)
        if blk is None:
            if self.block is not None:
                self._clear()
            return
        start, end, num = blk
        if self.block is None or (self.block[0], self.block[2]) != (start, num):
            # neuer Satz: Zustand vor dem Bearbeiten merken
            self.snapshot = lines[start:end + 1]
            if not self.new_block or self.block is not None:
                self.new_block = False
        key = (start, end, num, tuple(lines[start:end + 1]))
        if key != self._last_key:
            self._last_key = key
            self._load(lines, start, end, num)
        vals = cycle_values(lines, start, end)
        for q, (li, _) in vals.items():
            if li == line and q in self.items:
                if self.tree.currentItem() is not self.items[q]:
                    self._updating = True
                    self.tree.setCurrentItem(self.items[q], 2)
                    self._updating = False
                    self._show_param(q)
                break

    def take_tool(self, t: int):
        """Gewähltes Werkzeug in den TOOL CALL übernehmen (im laufenden Dialog als Eingabe)."""
        from ..cutdata import apply_to_tool_call

        pws = self.pws
        cut = self.picker.selected_cut()
        dlg = getattr(pws, "dlg", None)
        if dlg is not None and dlg["draft"].steps[dlg["i"]].key == "T":
            if cut and dlg["draft"].kind == "TOOL CALL":
                dlg["draft"].values["S"] = str(cut[0])
                dlg["draft"].values["F"] = str(cut[1])
            pws.dbar.input.setText(str(t))
            pws.dialog_action("ENT")
            return
        line = pws.current_line()
        tc = self._tool_call_on(line)
        if tc is None:
            return
        text = pws.edit.document().findBlockByNumber(line).text()
        a, b = tc[1]
        new = text[:a] + (" " if a == b else "") + str(t) + text[b:]
        if cut and re.search(r"TOOL\s+CALL", new, re.I):
            new = apply_to_tool_call(new, cut[0], cut[1])
        pws._replace_line(line, new)
        self._tool_line = None
        pws.edit.setTextCursor(QTextCursor(pws.edit.document().findBlockByNumber(line)))
        pws.set_status(_t("Werkzeug {0} übernommen").format(t))

    def _clear(self):
        self._last_key = None  # sonst wird derselbe Zyklus beim Zurückkehren nicht neu geladen
        self.block = None
        self.cycle = None
        self.items = {}
        self.snapshot = None
        self.new_block = False
        self.tree.clear()
        self.caption.setText(_t("Cursor auf einen CYCL DEF-Satz setzen oder Zyklus einfügen"))
        self._show_cad_marker(None)
        self.prompt.setText("")
        self.info.setText("")
        self._set_buttons(False)
        self._show_image(None, None)

    def _load(self, lines, start, end, num):
        self.block = (start, end, num)
        cyc = REGISTRY.get(num)
        self.cycle = cyc
        impl = "" if (cyc and cyc.impl) else _t("  ·  Berechnung folgt")
        self.caption.setText(_t('Zyklus {0} {1}{2}').format(num, cyc.name if cyc else '', impl))
        from ..cad.todialog import marker_for_block

        self._show_cad_marker(marker_for_block("\n".join(lines), start))
        vals = cycle_values(lines, start, end)
        cur_q = None
        it = self.tree.currentItem()
        if it is not None:
            cur_q = it.data(0, Q_ROLE)
        self._updating = True
        self.tree.clear()
        self.items = {}
        params = cyc.params if cyc else []
        groups = {g: QTreeWidgetItem([_t(g)]) for g in GROUPS}
        for g, gi in groups.items():
            gi.setData(0, Qt.UserRole + 7, g)
            f = QFont("DejaVu Sans", 11, QFont.Bold)
            gi.setFont(0, f)
            gi.setFirstColumnSpanned(True)
            gi.setFlags(Qt.ItemIsEnabled)
        for p in params:
            v = vals.get(p.q, (None, None))[1]
            missing = v is None
            if missing:
                from ..dialog.cycles import _fmt_default
                v = _fmt_default(p.default)
            it = QTreeWidgetItem(["", f"Q{p.q}  {p.label or p.prompt}", v, p.unit])
            it.setData(0, Q_ROLE, p.q)
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsEditable)
            it.setFont(2, QFont("DejaVu Sans Mono", self.tree.font().pointSize()))
            if missing:
                it.setForeground(2, QColor("#b06000"))
                it.setToolTip(2, _t("fehlt im Satz – Vorgabewert, wird beim Bestätigen eingetragen"))
            groups[param_group(p)].addChild(it)
            self.items[p.q] = it
        for g in GROUPS:
            gi = groups[g]
            if gi.childCount():
                gi.setText(0, f"{_t(g)}  ({gi.childCount()})")
                self.tree.addTopLevelItem(gi)
                gi.setFirstColumnSpanned(True)
                gi.setExpanded(g not in self.collapsed)
        self.tree.resizeColumnToContents(0)
        for q, it in self.items.items():
            self._check(q)
        self._updating = False
        self._set_buttons(True)
        if not params:
            self.prompt.setText(_t("Zyklus ohne Q-Parameter"))
            self.info.setText(_t("Eingaben stehen direkt im Satz (z. B. CYCL DEF 10.1 ROT+45)."))
            self._show_image(num, None)
        elif cur_q in self.items:
            self._updating = True
            self.tree.setCurrentItem(self.items[cur_q], 2)
            self._updating = False
            self._show_param(cur_q)
        else:
            first = params[0].q
            self._updating = True
            self.tree.setCurrentItem(self.items[first], 2)
            self._updating = False
            self._show_param(first)

    # --------------------------------------------------------------- Anzeige Parameter
    def _show_param(self, q):
        p = self.cycle.param(q) if self.cycle else None
        if p is None:
            return
        self.prompt.setText(f"Q{q}  {p.prompt}")
        parts = []
        if p.range:
            parts.append(_t('Eingabe: {0}').format(p.range))
        if p.mode:
            parts.append(_t('wirkt {0}').format(_t(p.mode)))  # inkremental/absolut
        if p.options:
            parts.append(" · ".join(f"{a} = {b}" for a, b in p.options))
        if self.cycle.number == 2225:
            prev = self._label_preview()
            if prev:
                parts.append(prev)
        self.info.setText("\n".join(parts))
        self._show_image(self.cycle.number, q)

    def _label_preview(self) -> str:
        """2225 BESCHRIFTEN: Text, wie er graviert würde, mit Breite und Höhe (vor dem Lauf)."""
        from ..dialog.cyclegen import CycleError, P
        from ..dialog.engrave import PROBE_TEXT, expand_text, text_size, uses_counter

        vals = P()
        for qq, it in self.items.items():
            txt = it.text(2).strip()
            if qq == 500:
                vals[qq] = txt[1:-1] if len(txt) >= 2 and txt[0] == txt[-1] == '"' else txt
                continue
            try:
                vals[qq] = float(txt.replace(",", "."))
            except ValueError:
                pass
        try:
            tpl = str(vals.get(500, ""))
            if int(vals.n(603, 0)) == 1:
                text = PROBE_TEXT
            else:
                n = None
                if uses_counter(tpl):
                    start = int(vals.n(600, 1))
                    doc = getattr(self.pws, "doc", None)
                    st = (getattr(self.ctrl, "_labels", {}) or {}).get(getattr(doc, "path", None)) or {}
                    n = int(st.get("next", start)) if st.get("start") == start else start
                text = expand_text(tpl, n)
            if not text:
                return ""
            length, h, full = text_size(vals, text)
        except (CycleError, ValueError, TypeError) as e:
            return _t("Vorschau: {0}").format(e)
        out = _t('Vorschau: "{0}" – {1:.1f} × {2:.1f} mm').format(text, length, h)
        if full > length + 1e-9:
            out += _t(" (passt nicht in Q574: {0:.1f} mm lang)").format(full)
        return out

    def _check(self, q) -> str:
        """'' wenn gültig, sonst Fehlertext; setzt Hinweissymbol vor dem Parameter."""
        it = self.items.get(q)
        p = self.cycle.param(q) if self.cycle else None
        if it is None or p is None:
            return ""
        txt = it.text(2).strip().upper()
        err = ""
        if p.mode == "text":
            pass
        elif not txt:
            err = _t("Eingabe fehlt")
        elif not txt.lstrip("+-").startswith(("Q", "PREDEF", "FAUTO", "FMAX", "FU", "FZ", "#")):
            try:
                v = float(txt.replace(",", "."))
                lo, hi = parse_range(p.range)
                if (lo is not None and v < lo - 1e-9) or (hi is not None and v > hi + 1e-9):
                    err = _t('außerhalb des Eingabebereichs ({0})').format(p.range.split(' alternativ')[0])
                if p.options and txt.lstrip("+") not in {str(a).lstrip("+") for a, _ in p.options} and \
                        all(re.fullmatch(r"[-+]?\d+", str(a)) for a, _ in p.options):
                    err = _t("kein zulässiger Auswahlwert")
            except ValueError:
                err = _t("keine gültige Zahl")
        it.setText(0, "⚠" if err else "")
        it.setToolTip(0, err)
        it.setForeground(0, QColor("#d23b2f"))
        if err:
            it.setForeground(2, QColor("#d23b2f"))
        elif it.toolTip(2) == "":
            it.setForeground(2, QColor(self.ctrl.palette.text) if self.ctrl else QColor("black"))
        return err

    def _current_changed(self, cur, prev):
        if cur is None or self.cycle is None:
            return
        q = cur.data(0, Q_ROLE)
        if q is None:
            return
        self._show_param(q)
        if self._updating or self.block is None:
            return
        vals = cycle_values(self._lines(), self.block[0], self.block[1])
        if q in vals:
            self._updating = True
            self._set_cursor_line(vals[q][0])
            self._updating = False

    # --------------------------------------------------------------- Schreiben
    def _values_from_form(self) -> dict:
        return {q: it.text(2).strip() for q, it in self.items.items()}

    def _write_block(self, values: dict) -> int:
        """Satz komplett neu schreiben -> neue Endzeile."""
        start, end, num = self.block
        lines = self._lines()
        new = format_cycle_block(lines[start], self.cycle, values)
        self._updating = True
        doc = self.pws.edit.document()
        b0 = doc.findBlockByNumber(start)
        b1 = doc.findBlockByNumber(end)
        cur = QTextCursor(b0)
        cur.setPosition(b1.position() + len(b1.text()), QTextCursor.KeepAnchor)
        cur.insertText("\n".join(new))
        self._updating = False
        end = start + len(new) - 1
        self.block = (start, end, num)
        lines = self._lines()
        self._last_key = (start, end, num, tuple(lines[start:end + 1]))
        return end

    def _item_changed(self, item, col):
        if self._updating or col != 2 or self.block is None:
            return
        q = item.data(0, Q_ROLE)
        if q is None:
            return
        cp = self.cycle.param(q) if self.cycle else None
        is_text = bool(cp and cp.mode == "text")
        txt = norm_value(item.text(2), is_text) if item.text(2).strip() or is_text else ""
        self._updating = True
        item.setText(2, txt)
        item.setToolTip(2, "")
        self._updating = False
        err = self._check(q)
        if err:
            self.status.setText(f"Q{q}: {err}")
            self.status.setStyleSheet("color: #d23b2f")
        else:
            self.status.setText("")
        self._write_block(self._values_from_form())
        vals = cycle_values(self._lines(), self.block[0], self.block[1])
        if q in vals:
            self._updating = True
            self._set_cursor_line(vals[q][0])
            self._updating = False
        # Dialogführung: nächster Parameter
        self._step_timer.start()

    def step(self, d, edit=False):
        items = self._param_items()
        cur = self.tree.currentItem()
        if not items:
            return
        if cur in items:
            i = items.index(cur) + d
        else:
            i = 0 if d > 0 else len(items) - 1
        if i >= len(items):
            self.btn_ok.setFocus()
            self.btn_ok.setDefault(True)
            self.status.setText(_t("Letzter Parameter – mit „Bestätigen“ (Strg+Enter) den Satz abschließen"))
            self.status.setStyleSheet("color: #2f7d32")
            return
        i = max(i, 0)
        self.tree.setCurrentItem(items[i], 2)
        self.tree.setFocus()
        if edit:
            self.tree.editItem(items[i], 2)

    # --------------------------------------------------------------- Aktionen
    def confirm(self):
        if self.block is None:
            return
        self._step_timer.stop()
        errs = [(q, self._check(q)) for q in self.items]
        errs = [(q, e) for q, e in errs if e]
        if errs:
            q, e = errs[0]
            it = self.items[q]
            it.parent().setExpanded(True)
            self.tree.setCurrentItem(it, 2)
            self.status.setText(_t('Nicht übernommen: Q{0} {1}').format(q, e) + (_t(" (+{0} weitere)").format(len(errs) - 1) if len(errs) > 1 else ""))
            self.status.setStyleSheet("color: #d23b2f; font-weight: bold")
            return
        end = self._write_block(self._values_from_form())
        num = self.block[2]
        self.snapshot = None
        self.new_block = False
        self.status.setText(_t('Zyklus {0} übernommen').format(num))
        self.status.setStyleSheet("color: #2f7d32; font-weight: bold")
        # Cursor auf den nächsten NC-Satz
        nxt = min(end + 1, self.pws.edit.document().blockCount() - 1)
        self._set_cursor_line(nxt)
        self.pws.edit.setFocus()

    def _replace_block_lines(self, new_lines):
        start, end, _ = self.block
        doc = self.pws.edit.document()
        b0 = doc.findBlockByNumber(start)
        b1 = doc.findBlockByNumber(end)
        cur = QTextCursor(b0)
        if new_lines is None:  # löschen inkl. Zeilenumbruch
            if b1.next().isValid():
                cur.setPosition(b1.next().position(), QTextCursor.KeepAnchor)
            else:
                cur.setPosition(max(b0.position() - 1, 0))
                cur.setPosition(b1.position() + len(b1.text()), QTextCursor.KeepAnchor)
            cur.removeSelectedText()
        else:
            cur.setPosition(b1.position() + len(b1.text()), QTextCursor.KeepAnchor)
            cur.insertText("\n".join(new_lines))

    def discard(self):
        if self.block is None:
            return
        self._step_timer.stop()
        start = self.block[0]
        if self.new_block or self.snapshot is None:
            self._replace_block_lines(None)
            self.pws.renumber(keep_line=max(start - 1, 0))
            msg = _t("Eingefügter Zyklus verworfen")
        else:
            self._replace_block_lines(self.snapshot)
            msg = _t("Änderungen verworfen")
            self._set_cursor_line(start + len(self.snapshot) if start + len(self.snapshot) <
                                  self.pws.edit.document().blockCount() else start)
        self._clear()
        self._last_key = None
        self.status.setText(msg)
        self.status.setStyleSheet("color: gray")
        self._cursor_moved()

    def delete_block(self):
        if self.block is None:
            return
        self._step_timer.stop()
        start = self.block[0]
        self._replace_block_lines(None)
        self.pws.renumber(keep_line=min(start, self.pws.edit.document().blockCount() - 1))
        self._clear()
        self._last_key = None
        self.status.setText(_t("NC-Satz gelöscht"))
        self.status.setStyleSheet("color: gray")
        self._cursor_moved()

    def same_param_other_cycle(self, d):
        """Derselbe Parameter im nächsten (d=+1) bzw. vorigen (d=-1) Zyklus."""
        if self.block is None:
            return
        it = self.tree.currentItem()
        q = it.data(0, Q_ROLE) if it is not None else None
        lines = self._lines()
        rng = range(self.block[1] + 1, len(lines)) if d > 0 else range(self.block[0] - 1, -1, -1)
        for i in rng:
            if _CYC.match(lines[i]):
                blk = find_cycle_block(lines, i)
                if blk is None:
                    continue
                vals = cycle_values(lines, blk[0], blk[1])
                target = vals[q][0] if q in vals else blk[0]
                self._set_cursor_line(target)
                self.status.setText("" if q in vals else _t('Q{0} kommt in Zyklus {1} nicht vor').format(q, blk[2]))
                self.tree.setFocus()
                return
        self.status.setText((_t("kein weiterer Zyklus danach") if d > 0 else _t("kein weiterer Zyklus davor")))
        self.status.setStyleSheet("color: gray")

    def start_dialog(self):
        """Nach dem Einfügen eines Zyklus: neuer Satz, erster Parameter zur Eingabe öffnen."""
        self.block = None
        self._last_key = None
        self.new_block = True
        self._cursor_moved()
        self.new_block = True
        items = self._param_items()
        if items:
            self.tree.setCurrentItem(items[0], 2)
            self.tree.setFocus()
            self.tree.editItem(items[0], 2)
