"""HAL-Plan: die laufende HAL als Blockschaltbild – ansehen, suchen, Signale verfolgen, Werte live.

Links stehen die Quellen (Eingänge, Befehle), rechts die Senken (Ausgänge, Antriebe). Jeder Block ist
eine HAL-Instanz (z. B. ``and_home_x``, ``joint.0``, ``lcec.0.EL2008_M1``); Drähte sind HAL-Signale.
Bit-Signale leuchten grün, sobald sie TRUE sind.
"""

from __future__ import annotations

import os
import shutil
import subprocess

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt5.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (QApplication, QCheckBox, QGraphicsItem, QGraphicsPathItem, QGraphicsScene,
                             QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QPushButton,
                             QSplitter, QTextBrowser, QToolBar, QVBoxLayout, QWidget)

from ..halplan.model import HalModel, load_comp_docs, load_man_docs, pin_doc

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


def _is_true(v: str) -> bool:
    return v.upper() in ("TRUE", "1")


def _fmt(v: str, typ: str) -> str:
    if typ == "float":
        try:
            return f"{float(v):.4g}"
        except ValueError:
            return v
    return v


def load_docs():
    """Pin-Beschreibungen: Handbuchseiten (man9/man1) und .comp-Quellen der LinuxCNC-Installation."""
    here = os.path.dirname(os.path.abspath(__file__))
    roots = [os.path.join(here, "..", "..", "..")]
    if os.environ.get("EMC2_HOME"):
        roots.insert(0, os.environ["EMC2_HOME"])
    docs = {}
    for r in roots:
        for sub in ("docs/src/man/man1", "docs/src/man/man9"):
            d = os.path.normpath(os.path.join(r, sub))
            if os.path.isdir(d):
                docs.update(load_man_docs(d))
        d = os.path.normpath(os.path.join(r, "src", "hal", "components"))
        if os.path.isdir(d):
            for k, v in load_comp_docs(d).items():
                if k in docs:   # .comp hat oft genauere Pin-Texte, Handbuch ergänzt
                    docs[k]["pins"].update({p: t for p, t in v["pins"].items() if t[2]})
                else:
                    docs[k] = v
    return docs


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

    def boundingRect(self):
        return QRectF(-8, -2, WIDTH + 16, self.h + 4)

    def anchor(self, pin):
        if pin in self.ins:
            return self.pos() + QPointF(0, HEAD + self.ins.index(pin) * ROW + ROW / 2)
        return self.pos() + QPointF(WIDTH, HEAD + self.outs.index(pin) * ROW + ROW / 2)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            self.view.reroute(self.block.name)
        return super().itemChange(change, value)

    def paint(self, p: QPainter, opt, widget=None):
        pal = QApplication.palette()
        m = self.view.model
        base, text = pal.base().color(), pal.text().color()
        border = C_HI if (self.isSelected() or self.mark) else pal.mid().color()
        p.setOpacity(0.35 if self.dim else 1.0)
        p.setPen(QPen(border, 2.2 if (self.isSelected() or self.mark) else 1))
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
                p.drawEllipse(QPointF(x, y + ROW / 2), 4, 4)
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

    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        y = e.pos().y() - HEAD
        idx = int(y // ROW) if y >= 0 else -1
        pins = self.ins if e.pos().x() < WIDTH / 2 else self.outs
        pin = pins[idx] if 0 <= idx < len(pins) else None
        self.view.select_block(self.block.name, pin)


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
        col = QColor(col)
        col.setAlphaF(0.25 if self.dim else 1.0)
        self.setPen(QPen(col, w))

    def shape(self):
        from PyQt5.QtGui import QPainterPathStroker

        st = QPainterPathStroker()
        st.setWidth(8)
        return st.createStroke(self.path())

    def hoverEnterEvent(self, e):
        s = self.view.model.signals[self.signal]
        self.setToolTip(f"{s.name}  =  {_fmt(s.value, s.type)}  ({s.type})")

    def mousePressEvent(self, e):
        self.view.select_signal(self.signal)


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
        self.setWindowTitle("HAL-Plan" + (" (Beispiel)" if demo else ""))
        self.setWindowFlag(Qt.Window)
        self.ini_path, self.demo = ini_path, demo
        self.halcmd = shutil.which("halcmd") or "halcmd"
        self.docs = load_docs()
        self.items: dict[str, BlockItem] = {}
        self.wires: list[WireItem] = []
        self.pin_block: dict[str, str] = {}
        self.focus_sigs: set[str] = set()

        tb = QToolBar()
        self.addToolBar(tb)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Suchen: Block, Pin oder Signal …")
        self.search.setMinimumWidth(260)
        self.search.returnPressed.connect(self.find)
        tb.addWidget(self.search)
        for title, fn in (("Suchen", self.find), ("Vorwärts verfolgen", lambda: self.trace(True)),
                          ("Rückwärts verfolgen", lambda: self.trace(False)), ("Markierung aus", self.clear_focus),
                          ("Alles zeigen", self.fit), ("Neu einlesen", self.reload)):
            b = QPushButton(title)
            b.clicked.connect(fn)
            tb.addWidget(b)
        self.all_blocks = QCheckBox("Auch unverdrahtete Blöcke")
        self.all_blocks.toggled.connect(self.reload)
        self.all_pins = QCheckBox("Alle Pins")
        self.all_pins.toggled.connect(self.reload)
        self.live = QCheckBox("Live")
        self.live.setChecked(not demo)
        self.live.setEnabled(not demo)
        for w in (self.all_blocks, self.all_pins, self.live):
            tb.addWidget(w)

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
        legend = QLabel("<span style='color:#2fbf55'>●</span> TRUE &nbsp; <span style='color:#8a9199'>●</span> FALSE"
                        " &nbsp; <span style='color:#3b82d6'>●</span> Zahl &nbsp; <span style='color:#b46ad8'>●</span>"
                        " Ganzzahl &nbsp; <span style='color:#ff9a1f'>●</span> verfolgt")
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
        try:
            self.model = self.load_model()
        except Exception as e:  # halcmd fehlt / HAL läuft nicht
            self.model = HalModel()
            self.info.setHtml(f"<b>HAL nicht lesbar</b><br>{e}")
        m = self.model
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
                if not self.all_pins.isChecked():
                    pins = [p for p in pins if p.signal] or pins[:4]
                ins = [p.name for p in pins if p.dir in ("IN", "IO")]
                outs = [p.name for p in pins if p.dir == "OUT"]
                it = BlockItem(self, b, ins, outs)
                it.setPos(lv * (WIDTH + GAP_X), y)
                self.scene.addItem(it)
                self.items[bname] = it
                for p in ins + outs:
                    self.pin_block[p] = bname
                y += it.h + GAP_Y
        for s in m.signals.values():
            if not s.writer or s.writer not in self.pin_block:
                continue
            for r in s.readers + s.bidir:
                if r in self.pin_block:
                    w = WireItem(self, s.name, s.writer, r)
                    self.scene.addItem(w)
                    self.wires.append(w)
        for w in self.wires:
            w.route()
        self.apply_focus()
        if not self.info.toPlainText():
            self.info.setHtml(self.overview())

    def poll(self):
        if self.demo or not self.live.isChecked() or not self.isVisible():
            return
        try:
            out = subprocess.run([self.halcmd, "-s", "show", "sig"], capture_output=True, text=True,
                                 timeout=2).stdout
        except (OSError, subprocess.TimeoutExpired):
            return
        self.model.update_values(out)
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
            self.info.setHtml("Erst ein Signal anklicken (Draht oder Pin), dann verfolgen.")
            return
        sigs = self.model.trace(s, forward=forward, depth=6)
        self.set_focus(sigs)
        rich = "".join(f"<li><a href='sig:{x}'>{x}</a></li>" for x in sorted(sigs))
        self.info.setHtml(f"<b>{'Wirkt auf' if forward else 'Kommt von'}</b> – ausgehend von <b>{s}</b>"
                          f"<ul>{rich}</ul>" + self.signal_html(s))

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
            self.info.setHtml(f"Nichts gefunden: <b>{q}</b>")

    def _link(self, url):
        t = url.toString()
        kind, _, name = t.partition(":")
        if kind == "sig" and name in self.model.signals:
            self.select_signal(name)
        elif kind == "blk" and name in self.items:
            self.select_block(name)
            self.view.centerOn(self.items[name])

    # ------------------------------------------------------------------ Info-Texte
    def overview(self):
        m = self.model
        return (f"<b>HAL-Plan</b><br>{len(self.items)} Blöcke, {len(m.signals)} Signale"
                f"{' – Beispieldaten' if self.demo else ''}.<br><br>"
                "Block oder Draht anklicken zeigt Details. Mausrad zoomt, Ziehen verschiebt, Blöcke lassen sich "
                "verschieben. <i>Vorwärts verfolgen</i> zeigt, worauf ein Signal wirkt, <i>Rückwärts</i> woher es "
                "kommt.<br><br>Zahl rechts im Blockkopf: Position im Servo-Thread.")

    def signal_html(self, name):
        m = self.model
        s = m.signals[name]
        src = m.sources.get(name)

        def pl(p):
            b = m.pins[p].block if p in m.pins else ""
            return f"<li><a href='blk:{b}'>{p}</a></li>"

        return (f"<b>Signal {s.name}</b> ({s.type})<br>Wert: <b>{_fmt(s.value, s.type)}</b>"
                + (f"<br>Definiert in: {src}" if src else "")
                + f"<br><br>Treiber:<ul>{pl(s.writer) if s.writer else '<li>– keiner –</li>'}</ul>"
                + f"Leser:<ul>{''.join(pl(r) for r in s.readers + s.bidir) or '<li>– keiner –</li>'}</ul>")

    def pin_html(self, name):
        p = self.model.pins[name]
        doc = _first_sentence(pin_doc(self.docs, p.owner, p.short), 400)
        sp = self.model.setp.get(name)
        return (f"<b>Pin {p.name}</b><br>{p.dir} {p.type}, Wert {_fmt(self.value_of(p), p.type)}"
                + (f"<br><i>{doc}</i>" if doc else "") + (f"<br>setp in {sp}" if sp else ""))

    def block_html(self, name):
        m = self.model
        b = m.blocks[name]
        d = self.docs.get(b.owner, {})
        rows = []
        for pn in sorted(b.pins, key=lambda n: (m.pins[n].signal is None, n)):
            p = m.pins[pn]
            doc = _first_sentence(pin_doc(self.docs, p.owner, p.short))
            sig = f" → <a href='sig:{p.signal}'>{p.signal}</a>" if p.signal else ""
            rows.append(f"<p style='margin:2px 0 6px 0'><small>{p.dir}</small> <b>{p.short}</b> = "
                        f"{_fmt(self.value_of(p), p.type)}{sig}"
                        + (f"<br><small style='color:gray'>{doc}</small>" if doc else "") + "</p>")
        fn = ", ".join(f"{t} #{i}" for t, i in b.funct)
        return (f"<b>{b.name}</b> – Komponente <b>{b.owner}</b>"
                + (f"<br><i>{d.get('desc', '')}</i>" if d.get("desc") else "")
                + (f"<br>Ausführung: {fn}" if fn else "") + "<hr>" + "".join(rows))


def _first_sentence(t: str, n=160) -> str:
    t = t.replace("*", "")
    cut = t.find(". ")
    t = t[:cut + 1] if 0 < cut < n else t
    return t if len(t) <= n else t[:n - 1] + "…"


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
