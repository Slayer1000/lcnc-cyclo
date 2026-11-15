"""HAL-Plan: die laufende HAL als Blockschaltbild – ansehen, suchen, Signale verfolgen, Werte live.

Links stehen die Quellen (Eingänge, Befehle), rechts die Senken (Ausgänge, Antriebe). Jeder Block ist
eine HAL-Instanz (z. B. ``and_home_x``, ``joint.0``, ``lcec.0.EL2008_M1``); Drähte sind HAL-Signale.
Bit-Signale leuchten grün, sobald sie TRUE sind.
"""

from __future__ import annotations

from ..i18n import _t

import os
import shutil
import subprocess

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                             QGraphicsItem, QGraphicsPathItem, QGraphicsScene, QGraphicsView, QInputDialog, QLabel,
                             QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPushButton,
                             QSplitter, QTextBrowser, QToolBar, QVBoxLayout, QWidget)

from ..halplan import library as L
from ..halplan.edit import POST_FILE, RT_FILE, EditError, HalEditor
from ..halplan.model import HalModel

DEMO = os.path.join(os.path.dirname(os.path.dirname(__file__)), "halplan", "demo")
ROW = 17
HEAD = 24
WIDTH = 210
GAP_X = 120
GAP_Y = 18

C_TRUE = QColor("#2fbf55")
C_FALSE = QColor("#8a9199")
C_FLOAT = QColor("#3b82d6")
C_INT = QColor("#b46ad8")
C_HI = QColor("#ff9a1f")
C_NEW = QColor("#d6336c")   # vorgemerkt / wirkt erst nach Neustart


def _is_true(v: str) -> bool:
    return v.upper() in ("TRUE", "1")


def _fmt(v: str, typ: str) -> str:
    if typ == "float":
        try:
            return f"{float(v):.4g}"
        except ValueError:
            return v
    return v


def repo_root():
    here = os.path.dirname(os.path.abspath(__file__))
    for r in (os.environ.get("EMC2_HOME"), os.path.join(here, "..", "..", "..")):
        if r and os.path.isdir(os.path.join(r, "src", "hal", "components")):
            return os.path.normpath(r)
    return None


# --------------------------------------------------------------------------- Grafik-Elemente
class BlockItem(QGraphicsItem):
    def __init__(self, view, block, ins, outs):
        super().__init__()
        self.view, self.block, self.ins, self.outs = view, block, ins, outs
        self.h = HEAD + max(len(ins), len(outs), 1) * ROW + 6
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.setFlag(QGraphicsItem.ItemIsMovable)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges)
        self.setCursor(Qt.PointingHandCursor)
        self.mark = False
        self.dim = False
        self.drag = None   # (Pin, Linie) beim Verdrahten

    def boundingRect(self):
        return QRectF(-8, -2, WIDTH + 16, self.h + 4)

    def anchor(self, pin):
        if pin in self.ins:
            return self.pos() + QPointF(0, HEAD + self.ins.index(pin) * ROW + ROW / 2)
        return self.pos() + QPointF(WIDTH, HEAD + self.outs.index(pin) * ROW + ROW / 2)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            self.view.reroute(self.block.name)
            if not self.view.building:
                self.view.manual_pos[self.block.name] = self.pos()
        return super().itemChange(change, value)

    def paint(self, p: QPainter, opt, widget=None):
        pal = QApplication.palette()
        m = self.view.model
        base, text = pal.base().color(), pal.text().color()
        border = C_HI if (self.isSelected() or self.mark) else pal.mid().color()
        p.setOpacity(0.35 if self.dim else 1.0)
        pen = QPen(border, 2.2 if (self.isSelected() or self.mark) else 1)
        if self.block.pending:
            pen = QPen(C_HI if (self.isSelected() or self.mark) else C_NEW, 1.8, Qt.DashLine)
        p.setPen(pen)
        p.setBrush(base)
        p.drawRoundedRect(QRectF(0, 0, WIDTH, self.h), 5, 5)
        p.setBrush(pal.button().color())
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(1, 1, WIDTH - 2, HEAD - 3), 4, 4)
        f = QFont(p.font())
        f.setPointSizeF(8.5)
        f.setBold(True)
        p.setFont(f)
        p.setPen(text)
        fb = QFontMetrics(f)
        small = QFont(f)
        small.setBold(False)
        small.setPointSizeF(7.5)
        tag = self.block.owner + (f" #{self.block.funct[0][1]}" if self.block.funct else "")
        if self.block.pending:
            tag = self.block.owner + " · neu"
        tw = QFontMetrics(small).horizontalAdvance(tag) if self.block.owner != self.block.name else 0
        if tw > WIDTH / 2:
            tag = f"#{self.block.funct[0][1]}" if self.block.funct else ""
            tw = QFontMetrics(small).horizontalAdvance(tag)
        p.drawText(QRectF(6, 2, WIDTH - 12, HEAD - 6), Qt.AlignVCenter | Qt.AlignLeft,
                   fb.elidedText(self.block.name, Qt.ElideMiddle, int(WIDTH - 20 - tw)))
        f = small
        p.setFont(f)
        p.setPen(pal.placeholderText().color() if hasattr(pal, "placeholderText") else text)
        if tw:
            p.drawText(QRectF(6, 2, WIDTH - 10, HEAD - 6), Qt.AlignVCenter | Qt.AlignRight, tag)
        fm = QFontMetrics(f)
        for side, pins in ((0, self.ins), (1, self.outs)):
            for i, name in enumerate(pins):
                pin = m.pins[name]
                y = HEAD + i * ROW
                col = self.view.pin_color(pin)
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                x = 0 if side == 0 else WIDTH
                r = 5 if self.view.editing else 4
                p.drawEllipse(QPointF(x, y + ROW / 2), r, r)
                if name == self.view.pick_src:
                    p.setPen(QPen(C_HI, 2))
                    p.setBrush(Qt.NoBrush)
                    p.drawEllipse(QPointF(x, y + ROW / 2), 8, 8)
                    p.drawRect(QRectF(2, y + 1, WIDTH - 4, ROW - 2))
                p.setPen(text)
                label = pin.short
                val = _fmt(self.view.value_of(pin), pin.type)
                both = i < len(self.ins) and i < len(self.outs)
                lw = int(WIDTH / 2 - 10) if both else int(WIDTH / 2 + 26)
                if side == 0:
                    p.drawText(QRectF(8, y, lw + 4, ROW), Qt.AlignVCenter | Qt.AlignLeft,
                               fm.elidedText(label, Qt.ElideRight, lw))
                    p.setPen(col)
                    if not self.outs or i >= len(self.outs):
                        p.drawText(QRectF(WIDTH / 2, y, WIDTH / 2 - 8, ROW), Qt.AlignVCenter | Qt.AlignRight, val)
                else:
                    p.drawText(QRectF(WIDTH - 8 - lw - 4, y, lw + 4, ROW), Qt.AlignVCenter | Qt.AlignRight,
                               fm.elidedText(label, Qt.ElideLeft, lw))
                    p.setPen(col)
                    if not self.ins or i >= len(self.ins):
                        p.drawText(QRectF(8, y, WIDTH / 2 - 8, ROW), Qt.AlignVCenter | Qt.AlignLeft, val)

    def pin_at(self, pos):
        y = pos.y() - HEAD
        idx = int(y // ROW) if y >= 0 else -1
        pins = self.ins if pos.x() < WIDTH / 2 else self.outs
        return pins[idx] if 0 <= idx < len(pins) else None

    def mousePressEvent(self, e):
        pin = self.pin_at(e.pos())
        # Bearbeiten: jede Pin-Zeile startet das Verbinden; verschoben wird der Block am Kopf
        if self.view.editing and pin and e.button() == Qt.LeftButton:
            line = QGraphicsPathItem()
            line.setPen(QPen(C_HI, 2, Qt.DashLine))
            line.setZValue(10)
            self.scene().addItem(line)
            self.drag = (pin, line, e.scenePos())
            e.accept()
            return
        super().mousePressEvent(e)
        if e.button() == Qt.LeftButton:
            self.view.select_block(self.block.name, pin)

    def mouseMoveEvent(self, e):
        if self.drag:
            pin, line, _ = self.drag
            a, b = self.anchor(pin), e.scenePos()
            path = QPainterPath(a)
            path.cubicTo(a + QPointF(60 if pin in self.outs else -60, 0), b, b)
            line.setPath(path)
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self.drag:
            pin, line, start = self.drag
            self.drag = None
            self.scene().removeItem(line)
            target = None
            for it in self.scene().items(e.scenePos()):
                if isinstance(it, BlockItem):
                    target = it.pin_at(it.mapFromScene(e.scenePos()))
                    break
            moved = (e.scenePos() - start).manhattanLength() > 6
            if target and target != pin:
                self.view.pick_src = None
                self.view.connect_pins(pin, target)
            elif not moved:
                self.view.pick_pin(pin)     # Klick, Klick: erst Quelle, dann Ziel
            return
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        pin = self.pin_at(e.pos())
        if self.view.editing and pin:
            self.view.ask_value(pin)
            return
        super().mouseDoubleClickEvent(e)

    def contextMenuEvent(self, e):
        self.view.block_menu(self.block.name, self.pin_at(e.pos()), e.screenPos())


class WireItem(QGraphicsPathItem):
    def __init__(self, view, signal, src, dst):
        super().__init__()
        self.view, self.signal, self.src, self.dst = view, signal, src, dst
        self.setZValue(-1)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.PointingHandCursor)
        self.hi = False
        self.dim = False

    def route(self):
        a, b = self.view.anchor(self.src), self.view.anchor(self.dst)
        if a is None or b is None:
            return
        dx = max(40.0, abs(b.x() - a.x()) / 2)
        path = QPainterPath(a)
        if b.x() < a.x() + 20:   # Rückführung: Bogen nach außen
            path.cubicTo(a + QPointF(dx, 0), b - QPointF(dx, 0) + QPointF(0, 0), b)
        else:
            path.cubicTo(a + QPointF(dx, 0), b - QPointF(dx, 0), b)
        self.setPath(path)
        self.restyle()

    def restyle(self):
        s = self.view.model.signals[self.signal]
        col = self.view.sig_color(s)
        w = 1.4
        if s.type == "bit" and _is_true(s.value):
            w = 2.6
        if self.hi:
            col, w = C_HI, 3.2
        pending = (self.signal, self.dst) in self.view.model.pending_links or \
            (self.signal, self.src) in self.view.model.pending_links
        if pending and not self.hi:
            col = C_NEW
        col = QColor(col)
        col.setAlphaF(0.25 if self.dim else 1.0)
        self.setPen(QPen(col, w, Qt.DashLine if pending else Qt.SolidLine))

    def shape(self):
        from PyQt5.QtGui import QPainterPathStroker

        st = QPainterPathStroker()
        st.setWidth(8)
        return st.createStroke(self.path())

    def hoverEnterEvent(self, e):
        s = self.view.model.signals[self.signal]
        self.setToolTip(f"{s.name}  =  {_fmt(s.value, s.type)}  ({s.type})")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.view.select_signal(self.signal)

    def contextMenuEvent(self, e):
        self.view.wire_menu(self, e.screenPos())


class PlanView(QGraphicsView):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)

    def wheelEvent(self, e):
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        self.scale(f, f)


# --------------------------------------------------------------------------- Fenster
class HalPlanWindow(QMainWindow):
    def __init__(self, parent=None, ini_path=None, demo=False):
        super().__init__(parent)
        self.setWindowTitle(_t("HAL-Plan") + (_t(" (Beispiel)") if demo else ""))
        self.setWindowFlag(Qt.Window)
        self.ini_path, self.demo = ini_path, demo
        self.halcmd = shutil.which("halcmd") or "halcmd"
        self.lib = L.load(repo_root())
        self.editor = None
        self.editing = False
        self.pick_src = None
        self.building = False
        self.manual_pos = {}
        self.expanded: set[str] = set()
        self.items: dict[str, BlockItem] = {}
        self.wires: list[WireItem] = []
        self.pin_block: dict[str, str] = {}
        self.focus_sigs: set[str] = set()

        tb = QToolBar()
        self.addToolBar(tb)
        self.search = QLineEdit()
        self.search.setPlaceholderText(_t("Suchen: Block, Pin oder Signal …"))
        self.search.setMinimumWidth(260)
        self.search.returnPressed.connect(self.find)
        tb.addWidget(self.search)
        for title, fn in ((_t("Suchen"), self.find), (_t("Vorwärts verfolgen"), lambda: self.trace(True)),
                          (_t("Rückwärts verfolgen"), lambda: self.trace(False)), (_t("Markierung aus"), self.clear_focus),
                          (_t("Alles zeigen"), self.fit), (_t("Neu einlesen"), self.reload)):
            b = QPushButton(title)
            b.clicked.connect(fn)
            tb.addWidget(b)
        self.all_blocks = QCheckBox(_t("Auch unverdrahtete Blöcke"))
        self.all_blocks.toggled.connect(self.reload)
        self.all_pins = QCheckBox(_t("Alle Pins"))
        self.all_pins.toggled.connect(self.reload)
        self.live = QCheckBox(_t("Live"))
        self.live.setChecked(not demo)
        self.live.setEnabled(not demo)
        for w in (self.all_blocks, self.all_pins, self.live):
            tb.addWidget(w)

        # Bearbeiten
        eb = QToolBar(_t("Bearbeiten"))
        self.addToolBarBreak()
        self.addToolBar(eb)
        self.edit_btn = QPushButton(_t("Bearbeiten"))
        self.edit_btn.setCheckable(True)
        self.edit_btn.toggled.connect(self.set_editing)
        eb.addWidget(self.edit_btn)
        self.add_btn = QPushButton(_t("Block hinzufügen…"))
        self.add_btn.clicked.connect(self.add_block_dialog)
        self.undo_btn = QPushButton(_t("Rückgängig"))
        self.undo_btn.clicked.connect(self.undo)
        self.apply_btn = QPushButton(_t("Übernehmen"))
        self.apply_btn.clicked.connect(self.apply_changes)
        self.discard_btn = QPushButton(_t("Verwerfen"))
        self.discard_btn.clicked.connect(self.discard)
        self.edit_state = QLabel()
        for w in (self.add_btn, self.undo_btn, self.apply_btn, self.discard_btn, self.edit_state):
            eb.addWidget(w)

        self.scene = QGraphicsScene()
        self.view = PlanView(self)
        self.view.setScene(self.scene)
        self.info = QTextBrowser()
        self.info.setOpenLinks(False)
        self.info.anchorClicked.connect(self._link)
        split = QSplitter()
        split.addWidget(self.view)
        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        legend = QLabel(_t("<span style='color:#2fbf55'>●</span> TRUE &nbsp; <span style='color:#8a9199'>●</span> FALSE"
                        " &nbsp; <span style='color:#3b82d6'>●</span> Zahl &nbsp; <span style='color:#b46ad8'>●</span>"
                        " Ganzzahl &nbsp; <span style='color:#ff9a1f'>●</span> verfolgt &nbsp; "
                        "<span style='color:#d6336c'>┅</span> neu / nach Neustart"))
        sl.addWidget(legend)
        sl.addWidget(self.info)
        split.addWidget(side)
        split.setSizes([1100, 340])
        self.setCentralWidget(split)
        self.resize(1440, 860)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(300)
        self.reload()
        self.set_editing(False)
        QTimer.singleShot(0, self.fit)

    # ------------------------------------------------------------------ Daten
    def load_model(self):
        if self.demo:
            m = HalModel.from_snapshot(DEMO)
        else:
            m = HalModel.from_halcmd(self.halcmd)
        m.scan_sources(self.hal_files())
        return m

    def hal_files(self):
        if not self.ini_path or not os.path.exists(self.ini_path):
            return []
        base = os.path.dirname(self.ini_path)
        files, sect = [], None
        for ln in open(self.ini_path, encoding="utf-8", errors="replace"):
            t = ln.strip()
            if t.startswith("["):
                sect = t.strip("[]").strip()
            elif sect == "HAL" and "=" in t and not t.startswith("#"):
                k, v = (x.strip() for x in t.split("=", 1))
                if k in ("HALFILE", "POSTGUI_HALFILE", "SHUTDOWN"):
                    name = v.split()[0] if v else ""
                    p = os.path.join(base, name)
                    files.append(p)
        return files

    def reload(self):
        """HAL neu lesen (vorgemerkte Änderungen bleiben) und Bild neu aufbauen."""
        try:
            base = self.load_model()
        except Exception as e:  # halcmd fehlt / HAL läuft nicht
            base = HalModel()
            self.info.setHtml(_t('<b>HAL nicht lesbar</b><br>{0}').format(e))
        if self.editor is None:
            folder = None if self.demo or not self.ini_path else os.path.dirname(self.ini_path)
            self.editor = HalEditor(base, self.lib, None if self.demo else self.ini_path, folder)
        else:
            self.editor.base = base
        self.rebuild()

    def rebuild(self):
        m = self.model = self.editor.model()
        view_state = (self.view.transform(), self.view.mapToScene(self.view.viewport().rect().center()))
        self.building = True
        self.scene.clear()
        self.items.clear()
        self.wires.clear()
        self.pin_block.clear()
        names = m.visible_blocks(self.all_blocks.isChecked())
        by_layer = m.layout(names)
        for lv, lst in sorted(by_layer.items()):
            y = 0.0
            for bname in lst:
                b = m.blocks[bname]
                pins = [m.pins[p] for p in sorted(b.pins)]
                if not (self.all_pins.isChecked() or b.pending or bname in self.expanded):
                    pins = [p for p in pins if p.signal] or pins[:4]
                ins = [p.name for p in pins if p.dir in ("IN", "IO")]
                outs = [p.name for p in pins if p.dir == "OUT"]
                it = BlockItem(self, b, ins, outs)
                it.setPos(self.manual_pos.get(bname, QPointF(lv * (WIDTH + GAP_X), y)))
                self.scene.addItem(it)
                self.items[bname] = it
                for p in ins + outs:
                    self.pin_block[p] = bname
                y += it.h + GAP_Y
        for s in m.signals.values():
            ends = [p for p in ([s.writer] if s.writer else []) + s.bidir + s.readers if p in self.pin_block]
            src = ends[0] if ends else None
            for r in ends[1:]:
                w = WireItem(self, s.name, src, r)
                self.scene.addItem(w)
                self.wires.append(w)
        for w in self.wires:
            w.route()
        self.building = False
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-600, -400, 600, 400))
        self.apply_focus()
        if getattr(self, "_shown_once", False):
            self.view.setTransform(view_state[0])
            self.view.centerOn(view_state[1])
        self._shown_once = True
        if not self.info.toPlainText():
            self.info.setHtml(self.overview())
        self.update_edit_state()

    def poll(self):
        if self.demo or not self.live.isChecked() or not self.isVisible():
            return
        try:
            out = subprocess.run([self.halcmd, "-s", "show", "sig"], capture_output=True, text=True,
                                 timeout=2).stdout
        except (OSError, subprocess.TimeoutExpired):
            return
        self.model.update_values(out)
        self.editor.base.update_values(out)
        for w in self.wires:
            w.restyle()
        for it in self.items.values():
            it.update()

    # ------------------------------------------------------------------ Darstellung
    def anchor(self, pin):
        b = self.pin_block.get(pin)
        return self.items[b].anchor(pin) if b else None

    def reroute(self, block):
        for w in self.wires:
            if self.pin_block.get(w.src) == block or self.pin_block.get(w.dst) == block:
                w.route()

    def value_of(self, pin):
        if pin.signal and pin.signal in self.model.signals:
            return self.model.signals[pin.signal].value
        return pin.value

    def sig_color(self, s):
        if s.type == "bit":
            return C_TRUE if _is_true(s.value) else C_FALSE
        return C_FLOAT if s.type == "float" else C_INT

    def pin_color(self, pin):
        if pin.signal and pin.signal in self.focus_sigs:
            return C_HI
        if pin.type == "bit":
            return C_TRUE if _is_true(self.value_of(pin)) else C_FALSE
        return C_FLOAT if pin.type == "float" else C_INT

    def fit(self):
        r = self.scene.itemsBoundingRect().adjusted(-40, -40, 40, 40)
        self.view.fitInView(r, Qt.KeepAspectRatio)

    # ------------------------------------------------------------------ Auswahl, Suche, Verfolgen
    def set_focus(self, sigs: set[str], blocks: set[str] = frozenset()):
        self.focus_sigs = set(sigs)
        self.focus_blocks = set(blocks)
        self.apply_focus()

    def clear_focus(self):
        self.set_focus(set())

    def apply_focus(self):
        sigs = self.focus_sigs
        blocks = set(getattr(self, "focus_blocks", set()))
        for w in self.wires:
            if w.signal in sigs:
                blocks |= {self.pin_block[w.src], self.pin_block[w.dst]}
        active = bool(sigs or blocks)
        for w in self.wires:
            w.hi = w.signal in sigs
            w.dim = active and not w.hi
            w.restyle()
        for n, it in self.items.items():
            it.mark = n in blocks
            it.dim = active and not it.mark
            it.update()

    def select_signal(self, name):
        self.current_signal = name
        self.set_focus({name})
        self.info.setHtml(self.signal_html(name))

    def select_block(self, name, pin=None):
        if pin and self.model.pins[pin].signal:
            self.select_signal(self.model.pins[pin].signal)
            self.info.setHtml(self.pin_html(pin) + "<hr>" + self.signal_html(self.model.pins[pin].signal))
            return
        b = self.model.blocks[name]
        self.current_signal = None
        sigs = {self.model.pins[p].signal for p in b.pins if self.model.pins[p].signal}
        self.set_focus(sigs, {name})
        self.info.setHtml(self.block_html(name))

    def trace(self, forward=True):
        s = getattr(self, "current_signal", None)
        if not s:
            self.info.setHtml(_t("Erst ein Signal anklicken (Draht oder Pin), dann verfolgen."))
            return
        sigs = self.model.trace(s, forward=forward, depth=6)
        self.set_focus(sigs)
        rich = "".join(f"<li><a href='sig:{x}'>{x}</a></li>" for x in sorted(sigs))
        self.info.setHtml(_t('<b>{0}</b> – ausgehend von <b>{1}</b><ul>{2}</ul>').format('Wirkt auf' if forward else 'Kommt von', s, rich) + self.signal_html(s))

    def find(self):
        q = self.search.text().strip().lower()
        if not q:
            return
        m = self.model
        sig = next((s for s in m.signals if s.lower() == q), None) or \
            next((s for s in m.signals if q in s.lower()), None)
        blk = next((b for b in self.items if q in b.lower()), None)
        pin = next((p for p in self.pin_block if q in p.lower()), None)
        if blk and (not sig or q in blk.lower()[:len(q) + 2]):
            self.select_block(blk)
            self.view.centerOn(self.items[blk])
        elif sig:
            self.select_signal(sig)
            w = next((w for w in self.wires if w.signal == sig), None)
            if w:
                self.view.centerOn(w)
        elif pin:
            self.select_block(self.pin_block[pin], pin)
            self.view.centerOn(self.items[self.pin_block[pin]])
        else:
            self.info.setHtml(_t('Nichts gefunden: <b>{0}</b>').format(q))

    def _link(self, url):
        t = url.toString()
        kind, _, name = t.partition(":")
        if kind == "sig" and name in self.model.signals:
            self.select_signal(name)
        elif kind == "blk" and name in self.items:
            self.select_block(name)
            self.view.centerOn(self.items[name])

    # ------------------------------------------------------------------ Bearbeiten
    def set_editing(self, on):
        self.editing = bool(on)
        self.pick_src = None
        for it in self.items.values():
            it.update()
        for w in (self.add_btn, self.undo_btn, self.apply_btn, self.discard_btn):
            w.setVisible(self.editing)
        self.update_edit_state()
        if on:
            self.info.setHtml(
                _t('<b>Bearbeiten</b><br><b>Verbinden:</b> Pin anklicken (wird orange), dann den Ziel-Pin anklicken – oder vom einen Pin zum anderen ziehen. Blöcke verschiebt man jetzt am Kopf.<br><b>Wert setzen:</b> Doppelklick auf einen unverdrahteten Eingang.<br><b>Trennen, Entfernen, alle Pins:</b> Rechtsklick auf Draht oder Block.<br><br>Änderungen werden erst vorgemerkt (rot gestrichelt). <b>Übernehmen</b> führt sie in der laufenden HAL aus und speichert sie in <tt>{0}</tt> / <tt>{1}</tt> neben der INI. Die vorhandenen HAL-Dateien bleiben unverändert. Neue Blöcke einer schon geladenen Komponente wirken erst nach einem Neustart von LinuxCNC.').format(RT_FILE, POST_FILE))

    def update_edit_state(self):
        if not self.editor:
            return
        n = len(self.editor.staged)
        self.apply_btn.setText(_t('Übernehmen ({0})').format(n) if n else _t("Übernehmen"))
        for w in (self.apply_btn, self.discard_btn, self.undo_btn):
            w.setEnabled(bool(n))
        own = len(self.editor.rt) + len(self.editor.post)
        self.edit_state.setText(_t('  {0} vorgemerkt · {1} Einträge in den HAL-Plan-Dateien').format(n, own) if self.editing
                                else "")

    def _edit(self, fn, *a):
        try:
            r = fn(*a)
        except EditError as e:
            QMessageBox.warning(self, "HAL-Plan", str(e))
            return None
        self.rebuild()
        return r

    def pick_pin(self, pin):
        if self.pick_src and self.pick_src != pin:
            src, self.pick_src = self.pick_src, None
            self.connect_pins(src, pin)
            return
        self.pick_src = None if self.pick_src == pin else pin
        for it in self.items.values():
            it.update()
        if self.pick_src:
            self.statusBar().showMessage(_t('Quelle: {0} – jetzt den Ziel-Pin anklicken (Esc bricht ab)').format(pin))
        else:
            self.statusBar().clearMessage()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.pick_src:
            self.pick_pin(self.pick_src)
            return
        super().keyPressEvent(e)

    def connect_pins(self, a, b):
        self.statusBar().clearMessage()
        m = self.model
        pa, pb = m.pins[a], m.pins[b]
        sig = None
        if not pa.signal and not pb.signal:
            src = pa if pa.dir == "OUT" or pb.dir != "OUT" else pb
            sig, ok = QInputDialog.getText(self, _t("Neues Signal"), _t('Name für das Signal {0} ↔ {1}:').format(a, b),
                                           text=self.editor.signal_name(m, src))
            if not ok:
                return
            sig = sig.strip()
        s = self._edit(self.editor.connect, a, b, sig)
        if s:
            self.select_signal(s)

    def ask_value(self, pin):
        p = self.model.pins[pin]
        if p.dir == "OUT" or p.signal:
            QMessageBox.information(self, "HAL-Plan", _t("Werte lassen sich nur an unverdrahteten Eingängen setzen."))
            return
        if p.type == "bit":
            v, ok = QInputDialog.getItem(self, _t("Wert setzen"), pin, ["TRUE", "FALSE"],
                                         0 if _is_true(self.value_of(p)) else 1, False)
        else:
            v, ok = QInputDialog.getText(self, _t("Wert setzen"), f"{pin} ({p.type}):", text=self.value_of(p))
        if ok:
            self._edit(self.editor.set_value, pin, v)

    def block_menu(self, block, pin, pos):
        menu = QMenu(self)
        exp = block in self.expanded
        menu.addAction(_t("Nur verdrahtete Pins") if exp else _t("Alle Pins zeigen"), lambda: self._toggle_expand(block))
        if self.editing:
            p = self.model.pins.get(pin) if pin else None
            if p and p.signal:
                menu.addAction(_t("{0} trennen").format(p.short), lambda: self._edit(self.editor.disconnect, pin))
            if p and p.dir != "OUT" and not p.signal:
                menu.addAction(_t('{0}: Wert setzen…').format(p.short), lambda: self.ask_value(pin))
            if block in self.editor.own_instances():
                menu.addSeparator()
                menu.addAction(_t("Block entfernen"), lambda: self._edit(self.editor.remove_block, block))
        menu.exec_(pos)

    def _toggle_expand(self, block):
        self.expanded ^= {block}
        self.rebuild()

    def wire_menu(self, wire, pos):
        menu = QMenu(self)
        menu.addAction(_t('Signal {0} auswählen').format(wire.signal), lambda: self.select_signal(wire.signal))
        if self.editing:
            menu.addAction(_t('Trennen: {0}').format(wire.dst), lambda: self._edit(self.editor.disconnect, wire.dst))
        menu.exec_(pos)

    def undo(self):
        self.editor.undo()
        self.rebuild()

    def discard(self):
        if self.editor.staged and QMessageBox.question(
                self, "HAL-Plan", _t('{0} vorgemerkte Änderungen verwerfen?').format(len(self.editor.staged))) != QMessageBox.Yes:
            return
        self.editor.discard()
        self.rebuild()

    def apply_changes(self):
        ed = self.editor
        if not ed.staged:
            return
        lines = []
        for c in ed.staged:
            how = _t("nach Neustart") if c.restart and not c.live else (_t("sofort, Rest nach Neustart") if c.restart
                                                                     else "sofort")
            lines.append(f"• {c.desc}  ({how})")
            lines += ['      halcmd {0}'.format(' '.join(a)) for a in c.live]
        warn = ""
        if not self.demo and self._machine_on():
            warn = _t("\n⚠ Die Maschine ist eingeschaltet. Änderungen wirken sofort auf die laufende Steuerung.\n")
        where = (_t("nur in diesem Fenster (Beispieldaten)") if self.demo else
                 _t('in {0} / {1} (INI-Ordner); die INI bekommt dafür je eine Zeile [HAL]').format(RT_FILE, POST_FILE))
        msg = "\n".join(lines) + _t('\n{0}\nSpeichern: {1}.\n\nJetzt übernehmen?').format(warn, where)
        if QMessageBox.question(self, _t("HAL-Plan übernehmen"), msg) != QMessageBox.Yes:
            return
        done, errors, restart, backup = ed.apply(self.halcmd, live=not self.demo)
        self.reload()
        text = _t('{0} Änderung(en) übernommen.').format(done)
        if backup:
            text += _t('\nINI ergänzt, Sicherung: {0}').format(os.path.basename(backup))
        if restart and not self.demo:
            text += _t("\nEiniges wirkt erst nach einem Neustart von LinuxCNC (rot gestrichelt).")
        if errors:
            text += _t("\n\nNicht übernommen:\n") + "\n".join(errors)
            QMessageBox.warning(self, "HAL-Plan", text)
        else:
            QMessageBox.information(self, "HAL-Plan", text)

    def _machine_on(self):
        p = self.model.pins.get("halui.machine.is-on")
        return bool(p and _is_true(self.value_of(p)))

    def add_block_dialog(self):
        dlg = AddBlockDialog(self, self.lib, sorted(self.model.threads) or ["servo-thread"])
        if dlg.exec_() != QDialog.Accepted:
            return
        mod, name, thread = dlg.result_values()
        new = self._edit(self.editor.add_block, mod, name, thread)
        if new and new in self.items:
            c = self.view.mapToScene(self.view.viewport().rect().center())
            self.items[new].setPos(c)
            self.manual_pos[new] = c
            self.reroute(new)
            self.select_block(new)

    # ------------------------------------------------------------------ Info-Texte
    def overview(self):
        m = self.model
        return (_t('<b>HAL-Plan</b><br>{0} Blöcke, {1} Signale{2}.<br><br>Block oder Draht anklicken zeigt Details. Mausrad zoomt, Ziehen verschiebt, Blöcke lassen sich verschieben. <i>Vorwärts verfolgen</i> zeigt, worauf ein Signal wirkt, <i>Rückwärts</i> woher es kommt.<br><br>Zahl rechts im Blockkopf: Position im Servo-Thread.').format(len(self.items), len(m.signals), ' – Beispieldaten' if self.demo else ''))

    def signal_html(self, name):
        m = self.model
        s = m.signals[name]
        src = m.sources.get(name)

        def pl(p):
            b = m.pins[p].block if p in m.pins else ""
            return "<li><a href='blk:{0}'>{1}</a></li>".format(b, p)

        return (_t('<b>Signal {0}</b> ({1})<br>Wert: <b>{2}</b>').format(s.name, s.type, _fmt(s.value, s.type))
                + ('<br>Definiert in: {0}'.format(src) if src else "")
                + f"<br><br>Treiber:<ul>{pl(s.writer) if s.writer else '<li>– keiner –</li>'}</ul>"
                + _t('Leser:<ul>{0}</ul>').format(''.join(pl(r) for r in s.readers + s.bidir) or '<li>– keiner –</li>'))

    def pin_html(self, name):
        p = self.model.pins[name]
        doc = _first_sentence(L.pin_doc(self.lib, p.owner, p.short), 400)
        sp = self.model.setp.get(name)
        return (_t('<b>Pin {0}</b><br>{1} {2}, Wert {3}').format(p.name, p.dir, p.type, _fmt(self.value_of(p), p.type))
                + (f"<br><i>{doc}</i>" if doc else "") + ('<br>setp in {0}'.format(sp) if sp else ""))

    def block_html(self, name):
        m = self.model
        b = m.blocks[name]
        d = L.comp_of(self.lib, b.owner)
        rows = []
        for pn in sorted(b.pins, key=lambda n: (m.pins[n].signal is None, n)):
            p = m.pins[pn]
            doc = _first_sentence(L.pin_doc(self.lib, p.owner, p.short))
            sig = " → <a href='sig:{0}'>{1}</a>".format(p.signal, p.signal) if p.signal else ""
            rows.append("<p style='margin:2px 0 6px 0'><small>{0}</small> <b>{1}</b> = {2}{3}".format(p.dir, p.short, _fmt(self.value_of(p), p.type), sig)
                        + ("<br><small style='color:gray'>{0}</small>".format(doc) if doc else "") + "</p>")
        fn = ", ".join(f"{t} #{i}" for t, i in b.funct)
        return (_t('<b>{0}</b> – Komponente <b>{1}</b>').format(b.name, b.owner)
                + (f"<br><i>{d.get('desc', '')}</i>" if d.get("desc") else "")
                + ('<br>Ausführung: {0}'.format(fn) if fn else "") + "<hr>" + "".join(rows))


def _first_sentence(t: str, n=160) -> str:
    t = t.replace("*", "")
    cut = t.find(". ")
    t = t[:cut + 1] if 0 < cut < n else t
    return t if len(t) <= n else t[:n - 1] + "…"


class AddBlockDialog(QDialog):
    """Baustein aus der LinuxCNC-Bibliothek wählen."""

    def __init__(self, parent, lib, threads):
        super().__init__(parent)
        self.setWindowTitle(_t("Block hinzufügen"))
        self.lib = lib
        lay = QVBoxLayout(self)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(_t("Suchen, z. B. and, timer, scale, debounce, mux …"))
        self.filter.textChanged.connect(self.fill)
        lay.addWidget(self.filter)
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self.show_comp)
        self.list.itemDoubleClicked.connect(lambda _: self.accept())
        lay.addWidget(self.list, 2)
        self.desc = QTextBrowser()
        lay.addWidget(self.desc, 2)
        form = QFormLayout()
        self.name = QLineEdit()
        self.thread = QComboBox()
        self.thread.addItems(threads)
        if "servo-thread" in threads:
            self.thread.setCurrentText("servo-thread")
        form.addRow(_t("Name"), self.name)
        form.addRow(_t("Thread"), self.thread)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.resize(560, 640)
        self.fill()

    def fill(self):
        q = self.filter.text().strip().lower()
        self.list.clear()
        for n, c in sorted(self.lib.items()):
            if c.get("addable") and (not q or q in n.lower() or q in c.get("desc", "").lower()):
                it = QListWidgetItem(f"{n}  –  {_first_sentence(c.get('desc', ''), 70)}")
                it.setData(Qt.UserRole, n)
                self.list.addItem(it)
        if self.list.count():
            self.list.setCurrentRow(0)

    def show_comp(self, cur, _prev=None):
        if not cur:
            return
        c = self.lib[cur.data(Qt.UserRole)]
        rows = "".join(f"<tr><td>{p['dir']}</td><td>{p['type']}</td><td><b>{p['name']}</b></td>"
                       f"<td><small>{_first_sentence(p['doc'], 120)}</small></td></tr>"
                       for p in c["pins"] if p["dir"] != "param")
        self.desc.setHtml(_t('<b>{0}</b><br><i>{1}</i><table cellspacing=3>{2}</table>').format(c['name'], c.get('desc', ''), rows))
        base = c["name"].replace("_", "-")
        if not self.name.isModified():
            self.name.setText(f"{base}-1")

    def result_values(self):
        cur = self.list.currentItem()
        return (cur.data(Qt.UserRole) if cur else ""), self.name.text().strip(), self.thread.currentText()


def open_window(parent, ini_path, demo):
    w = getattr(parent, "_halplan", None)
    if w is None:
        w = HalPlanWindow(parent, ini_path, demo)
        if parent is not None:
            parent._halplan = w
    w.show()
    w.raise_()
    w.activateWindow()
    return w
