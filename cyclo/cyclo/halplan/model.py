"""HAL als Blockschaltbild: Daten aus der laufenden HAL (halcmd) in Blöcke, Pins und Signale zerlegen.

Quelle sind die Ausgaben von ``halcmd -s show pin|sig|funct``. Ohne LinuxCNC lässt sich ein gespeicherter
Schnappschuss (dieselben Textdateien) laden.

Blöcke: Pins werden zu Instanzen zusammengefasst (``and_home_x.in0`` → Block ``and_home_x``,
``joint.0.pos-fb`` → ``joint.0``, ``hm2_7i76e.0.encoder.00.position`` → ``hm2_7i76e.0.encoder.00``,
``lcec.0.EL2008_M1.dout-0`` → ``lcec.0.EL2008_M1``).
"""

from __future__ import annotations

import glob
import os
import re
import subprocess
from dataclasses import dataclass, field


@dataclass
class Pin:
    name: str           # voller HAL-Name
    owner: str          # Komponente (Modul), z. B. and2, motmod, hm2_eth
    type: str           # bit | float | s32 | u32 | port
    dir: str            # IN | OUT | IO
    value: str
    signal: str | None = None
    block: str = ""

    @property
    def short(self):
        return self.name[len(self.block) + 1:] if self.name.startswith(self.block + ".") else self.name


@dataclass
class Signal:
    name: str
    type: str
    value: str
    writer: str | None = None              # Pin, der das Signal treibt
    readers: list[str] = field(default_factory=list)
    bidir: list[str] = field(default_factory=list)


@dataclass
class Block:
    name: str
    owner: str
    pins: list[str] = field(default_factory=list)
    funct: list[tuple[str, int]] = field(default_factory=list)  # (Thread, Position)
    layer: int = 0
    order: float = 0.0


_TYPES = {"bit": "bit", "bool": "bit", "float": "float", "real": "float", "s32": "s32", "u32": "u32",
          "s64": "s32", "u64": "u32", "port": "port"}


def block_of(name: str) -> str:
    seg = name.split(".")
    if len(seg) == 1:
        return name
    if seg[0] == "lcec" and len(seg) > 3:
        return ".".join(seg[:3])
    key = [seg[0]]
    i = 1
    while i < len(seg) - 1:
        if seg[i].isdigit():
            key.append(seg[i])
            i += 1
        elif i + 1 < len(seg) - 1 and seg[i + 1].isdigit():
            key += [seg[i], seg[i + 1]]
            i += 2
        else:
            break
    return ".".join(key)


class HalModel:
    def __init__(self):
        self.pins: dict[str, Pin] = {}
        self.signals: dict[str, Signal] = {}
        self.blocks: dict[str, Block] = {}
        self.threads: dict[str, list[str]] = {}
        self.sources: dict[str, str] = {}   # Signal -> "datei:zeile" (aus den HAL-Dateien)
        self.setp: dict[str, str] = {}      # Pin -> "datei:zeile" (setp)

    # ------------------------------------------------------------------ Einlesen
    @classmethod
    def from_texts(cls, pin_txt: str, sig_txt: str = "", funct_txt: str = "", thread_txt: str = ""):
        m = cls()
        m._parse_pins(pin_txt)
        m._parse_sigs(sig_txt)
        m._parse_threads(thread_txt)
        m._build_blocks()
        return m

    @classmethod
    def from_halcmd(cls, halcmd="halcmd"):
        def run(*a):
            return subprocess.run([halcmd, "-s", "show", *a], capture_output=True, text=True, timeout=10).stdout

        return cls.from_texts(run("pin"), run("sig"), run("funct"), run("thread"))

    @classmethod
    def from_snapshot(cls, folder):
        def rd(n):
            p = os.path.join(folder, n + ".txt")
            return open(p).read() if os.path.exists(p) else ""

        return cls.from_texts(rd("pin"), rd("sig"), rd("funct"), rd("thread"))

    def _parse_pins(self, txt):
        for ln in txt.splitlines():
            p = ln.split()
            if len(p) < 5:
                continue
            owner, typ, d, val, name = p[:5]
            sig = p[6] if len(p) >= 7 and p[5] in ("<==", "==>", "<=>") else None
            self.pins[name] = Pin(name, owner, _TYPES.get(typ, typ), d, val, sig)

    def _parse_sigs(self, txt):
        for ln in txt.splitlines():
            p = ln.split()
            if len(p) < 3:
                continue
            typ, val, name = p[:3]
            s = Signal(name, _TYPES.get(typ, typ), val)
            rest = p[3:]
            for arrow, pin in zip(rest[0::2], rest[1::2]):
                if arrow == "<==":
                    s.writer = pin
                elif arrow == "==>":
                    s.readers.append(pin)
                else:
                    s.bidir.append(pin)
            self.signals[name] = s
        # Signale aus den Pins ergänzen (falls show sig fehlt)
        for pin in self.pins.values():
            if pin.signal and pin.signal not in self.signals:
                s = self.signals.setdefault(pin.signal, Signal(pin.signal, pin.type, pin.value))
                if pin.dir == "OUT":
                    s.writer = pin.name
                elif pin.dir == "IN":
                    s.readers.append(pin.name)
                else:
                    s.bidir.append(pin.name)

    def _parse_threads(self, txt):
        cur = None
        for ln in txt.splitlines():
            if not ln.strip():
                continue
            if not ln.startswith(" "):
                parts = ln.split()
                cur = parts[2] if len(parts) >= 3 else parts[0]
                self.threads[cur] = []
            elif cur:
                self.threads[cur].append(ln.strip())

    def _build_blocks(self):
        for pin in self.pins.values():
            pin.block = block_of(pin.name)
            b = self.blocks.setdefault(pin.block, Block(pin.block, pin.owner))
            b.pins.append(pin.name)
        for thread, functs in self.threads.items():
            for i, f in enumerate(functs, 1):
                key = block_of(f) if block_of(f) in self.blocks else f.rsplit(".", 1)[0]
                if key in self.blocks:
                    self.blocks[key].funct.append((thread, i))

    # ------------------------------------------------------------------ Abfragen
    def linked(self, block: str) -> bool:
        return any(self.pins[p].signal for p in self.blocks[block].pins)

    def visible_blocks(self, show_all=False) -> list[str]:
        names = [b for b in self.blocks if show_all or self.linked(b)]
        return [b for b in names if not b.startswith("halcmd")]

    def edges(self, blocks: set[str]):
        """(Signal, Block des Treibers, Block des Lesers) zwischen sichtbaren Blöcken."""
        out = []
        for s in self.signals.values():
            if not s.writer or s.writer not in self.pins:
                continue
            wb = self.pins[s.writer].block
            for r in s.readers + s.bidir:
                if r in self.pins and wb in blocks and self.pins[r].block in blocks:
                    out.append((s.name, wb, self.pins[r].block))
        return out

    def neighbours(self, block: str, forward=True) -> set[str]:
        res = set()
        for sname, wb, rb in self.edges(set(self.blocks)):
            if forward and wb == block:
                res.add(rb)
            if not forward and rb == block:
                res.add(wb)
        return res

    def trace(self, start_signal: str, forward=True, depth=3) -> set[str]:
        """Signale, die von ``start_signal`` aus über Blöcke erreichbar sind (grobe Wirkungskette)."""
        seen, front = {start_signal}, {start_signal}
        for _ in range(depth):
            nxt = set()
            for sname in front:
                s = self.signals.get(sname)
                if not s:
                    continue
                if forward:
                    blocks = {self.pins[r].block for r in s.readers if r in self.pins}
                    for b in blocks:
                        for p in self.blocks[b].pins:
                            pin = self.pins[p]
                            if pin.dir in ("OUT", "IO") and pin.signal and pin.signal not in seen:
                                nxt.add(pin.signal)
                else:
                    if s.writer in self.pins:
                        b = self.pins[s.writer].block
                        for p in self.blocks[b].pins:
                            pin = self.pins[p]
                            if pin.dir in ("IN", "IO") and pin.signal and pin.signal not in seen:
                                nxt.add(pin.signal)
            seen |= nxt
            front = nxt
        return seen

    # ------------------------------------------------------------------ Layout
    def layout(self, blocks: list[str]):
        """Ebenen von links (Quellen, z. B. Eingänge) nach rechts (Senken); Rückkopplungen werden gebrochen."""
        bs = set(blocks)
        succ = {b: set() for b in bs}
        pred = {b: set() for b in bs}
        for _, wb, rb in self.edges(bs):
            if wb != rb:
                succ[wb].add(rb)
                pred[rb].add(wb)
        # Rückwärtskanten über DFS entfernen (Start bei Blöcken ohne Eingänge)
        state, back = {}, set()

        def dfs(u):
            state[u] = 1
            for v in sorted(succ[u]):
                if state.get(v) == 1:
                    back.add((u, v))
                elif v not in state:
                    dfs(v)
            state[u] = 2

        import sys

        sys.setrecursionlimit(max(10000, sys.getrecursionlimit()))
        for b in sorted(bs, key=lambda b: (len(pred[b]) > 0, b)):
            if b not in state:
                dfs(b)
        layer = {b: 0 for b in bs}
        order = self._topo(bs, succ, back)
        for u in order:
            for v in succ[u]:
                if (u, v) not in back:
                    layer[v] = max(layer[v], layer[u] + 1)
        # Senken ohne Nachfolger ganz nach rechts ziehen wäre unübersichtlich – nur Lücken schließen
        for b in bs:
            self.blocks[b].layer = layer[b]
        # Reihenfolge in den Ebenen: Schwerpunkt der Nachbarn, einige Durchläufe
        by_layer: dict[int, list[str]] = {}
        for b in sorted(bs, key=lambda b: (self.blocks[b].owner, b)):
            by_layer.setdefault(layer[b], []).append(b)
        pos = {b: i for lst in by_layer.values() for i, b in enumerate(lst)}
        for _ in range(6):
            for lv in sorted(by_layer):
                lst = by_layer[lv]
                def bary(b):
                    nb = [pos[x] for x in pred[b] | succ[b]]
                    return sum(nb) / len(nb) if nb else pos[b]
                lst.sort(key=bary)
                for i, b in enumerate(lst):
                    pos[b] = i
        for b in bs:
            self.blocks[b].order = pos[b]
        return by_layer

    @staticmethod
    def _topo(bs, succ, back):
        indeg = {b: 0 for b in bs}
        for u in bs:
            for v in succ[u]:
                if (u, v) not in back:
                    indeg[v] += 1
        ready = sorted(b for b in bs if indeg[b] == 0)
        out = []
        while ready:
            u = ready.pop(0)
            out.append(u)
            for v in sorted(succ[u]):
                if (u, v) in back:
                    continue
                indeg[v] -= 1
                if indeg[v] == 0:
                    ready.append(v)
        return out + [b for b in bs if b not in out]

    # ------------------------------------------------------------------ Werte aktualisieren
    def update_values(self, sig_txt: str):
        for ln in sig_txt.splitlines():
            p = ln.split()
            if len(p) >= 3 and p[2] in self.signals:
                self.signals[p[2]].value = p[1]

    # ------------------------------------------------------------------ Herkunft in den HAL-Dateien
    def scan_sources(self, files: list[str]):
        """``net``/``setp``-Zeilen den Dateien zuordnen (inkl. ``source``)."""
        done = set()

        def scan(path):
            path = os.path.abspath(path)
            if path in done or not os.path.isfile(path):
                return
            done.add(path)
            base = os.path.dirname(path)
            with open(path, encoding="utf-8", errors="replace") as f:
                for n, ln in enumerate(f, 1):
                    t = ln.split("#")[0].split()
                    if not t:
                        continue
                    where = f"{os.path.basename(path)}:{n}"
                    if t[0] == "net" and len(t) > 1:
                        self.sources.setdefault(t[1], where)
                    elif t[0] in ("setp", "sets") and len(t) > 1:
                        self.setp.setdefault(t[1], where)
                    elif t[0] == "source" and len(t) > 1:
                        scan(os.path.join(base, t[1]))

        for f in files:
            scan(f)


# --------------------------------------------------------------------------- Beschreibungen aus .comp
_COMP = re.compile(r'^\s*component\s+([\w\-]+)\s*(?:"""(.*?)"""|"(.*?)")?\s*;', re.S | re.M)
_PIN = re.compile(r'^\s*pin\s+(in|out|io)\s+(\w+)\s+([\w\-#.\[\]]+)[^;"]*?(?:"""(.*?)"""|"(.*?)")?\s*;', re.S | re.M)


def load_comp_docs(src_dir: str) -> dict:
    """{komponente: {"desc": str, "pins": {pin-muster: (richtung, typ, text)}}} aus src/hal/components/*.comp."""
    docs = {}
    for path in glob.glob(os.path.join(src_dir, "*.comp")):
        try:
            txt = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        m = _COMP.search(txt)
        if not m:
            continue
        name = m.group(1)
        d = {"desc": _clean(m.group(2) or m.group(3) or ""), "pins": {}}
        for pm in _PIN.finditer(txt):
            pname = re.sub(r"\[.*?\]", "", pm.group(3))
            d["pins"][pname] = (pm.group(1), _TYPES.get(pm.group(2), pm.group(2)),
                                _clean(pm.group(4) or pm.group(5) or ""))
        docs[name] = d
    return docs


_ADOC_PIN = re.compile(r"^(\*\*.+?)::\s*$")
ALIAS = {"motmod": "motion", "hm2_eth": "hostmot2", "hostmot2": "hostmot2", "iocontrol": "iocontrol",
         "halui": "halui"}


def load_man_docs(man_dir: str) -> dict:
    """Pin-Texte aus den Handbuchseiten (docs/src/man/man9/*.9.adoc), auch für Komponenten in C."""
    docs = {}
    for path in glob.glob(os.path.join(man_dir, "*.9.adoc")) + glob.glob(os.path.join(man_dir, "*.1.adoc")):
        name = os.path.basename(path).split(".")[0]
        try:
            lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            continue
        desc = ""
        for i, ln in enumerate(lines):
            if ln.strip() == "== NAME" and i + 2 < len(lines):
                desc = lines[i + 2].split(" - ", 1)[-1].strip()
                break
        pins = {}
        for i, ln in enumerate(lines):
            m = _ADOC_PIN.match(ln)
            if not m:
                continue
            head = re.sub(r"[*_]", "", m.group(1)).split()
            if not head:
                continue
            segs = [x for x in head[0].split(".") if x and x != name and "<" not in x and not re.fullmatch(r"[A-Z]|\d+", x)]
            if not segs:
                continue
            text = []
            for nx in lines[i + 1:i + 8]:
                if not nx.startswith(" ") or not nx.strip():
                    break
                text.append(nx.strip())
            low = " ".join(head[1:]).lower()
            d = "in" if " in" in " " + low else "out" if "out" in low else "io"
            pins.setdefault(".".join(segs), (d, "", _clean(" ".join(text))))
        if pins:
            docs[name] = {"desc": desc, "pins": pins}
    return docs


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\\fB", "").replace("\\fR", "").replace("\\fI", "")).strip()


def pin_doc(docs: dict, owner: str, short: str) -> str:
    d = docs.get(owner) or docs.get(ALIAS.get(owner, ""))
    if not d:
        return ""
    for pat, (_, _, text) in d["pins"].items():
        rx = "^" + re.escape(pat).replace("\\#", r"\d+") + "$"
        if re.match(rx, short) or pat == short:
            return text
    for pat, (_, _, text) in d["pins"].items():
        if pat.endswith("." + short):
            return text
    return ""
