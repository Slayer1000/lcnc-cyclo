"""HAL-Plan bearbeiten: Änderungen landen nur in zwei eigenen Dateien neben der INI.

``cyclo_halplan.hal``          (``[HAL] HALFILE``, zuletzt): ``loadrt``/``addf`` neuer Blöcke.
                               Mit ``[HAL] TWOPASS`` fasst LinuxCNC mehrere ``loadrt`` derselben
                               Komponente zusammen – so lassen sich Instanzen ergänzen, ohne die
                               bestehenden HAL-Dateien anzufassen.
``cyclo_halplan_postgui.hal``  (``[HAL] POSTGUI_HALFILE``, zuletzt): ``net``/``setp``/``unlinkp``.
                               Läuft nach allen anderen Dateien, daher sind alle Pins vorhanden.

Jede Änderung wird zuerst vorgemerkt. Beim Übernehmen wird sie – soweit ohne Neustart möglich –
sofort mit ``halcmd`` in der laufenden HAL ausgeführt und erst danach in die Datei geschrieben.
"""

from __future__ import annotations

from ..i18n import _t

import copy
import datetime
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field

from . import library as L
from .model import Block, HalModel, Pin, Signal, block_of

RT_FILE = "cyclo_halplan.hal"
POST_FILE = "cyclo_halplan_postgui.hal"
HEADER = ("# Erzeugt vom HAL-Plan der LCNC-Cyclo-Oberfläche (Einstell. -> HAL-Plan).\n"
          "# Von Hand ändern ist möglich; der HAL-Plan liest die Datei beim Öffnen neu ein.\n")
NAME_RE = re.compile(r"^[A-Za-z][\w\-]*$")


class EditError(Exception):
    pass


@dataclass
class Change:
    desc: str
    live: list[list[str]]          # halcmd-Befehle für die laufende HAL
    restart: bool                  # wirkt (vollständig) erst nach Neustart
    rt: list[list[str]] = field(default_factory=list)    # Dateistand nach dieser Änderung
    post: list[list[str]] = field(default_factory=list)
    creates: str | None = None     # neuer Block, der beim Übernehmen live geladen wird


# --------------------------------------------------------------------------- Dateien
def read_cmds(path):
    out = []
    if path and os.path.exists(path):
        for ln in open(path, encoding="utf-8", errors="replace"):
            t = ln.split("#")[0].split()
            if t:
                out.append(t)
    return out


def write_cmds(path, cmds, title):
    if os.path.exists(path):
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(path, f"{path}.bak-{stamp}")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(HEADER + f"# {title}\n\n")
        for c in cmds:
            f.write(" ".join(c) + "\n")
    os.replace(path + ".tmp", path)


def ini_hal_files(ini_path, key="HALFILE"):
    if not ini_path or not os.path.exists(ini_path):
        return []
    base, sect, out = os.path.dirname(ini_path), None, []
    for ln in open(ini_path, encoding="utf-8", errors="replace"):
        t = ln.strip()
        if t.startswith("["):
            sect = t.strip("[]").strip().upper()
        elif sect == "HAL" and "=" in t and not t.startswith(("#", ";")):
            k, v = (x.strip() for x in t.split("=", 1))
            if k == key and v:
                out.append(os.path.join(base, v.split()[0]))
    return out


def ini_twopass(ini_path):
    if not ini_path or not os.path.exists(ini_path):
        return False
    from ..machineparams import IniText

    return bool((IniText(ini_path).get("HAL", "TWOPASS") or "").strip())


def ensure_ini(ini_path):
    """HALFILE/POSTGUI_HALFILE für die eigenen Dateien eintragen (mit Sicherung). Rückgabe: Sicherung oder None."""
    from ..machineparams import IniText

    ini = IniText(ini_path)
    changed = False
    for key, name in (("HALFILE", RT_FILE), ("POSTGUI_HALFILE", POST_FILE)):
        sec, last, anchor = None, None, None
        present = False
        for i, ln in enumerate(ini.lines):
            t = ln.strip()
            if t.startswith("["):
                sec = t.strip("[]").strip().upper()
                continue
            if sec != "HAL" or "=" not in t or t.startswith(("#", ";")):
                continue
            k, v = (x.strip() for x in t.split("=", 1))
            if k == key:
                last = i
                present |= v.split()[0] == name if v else False
            if k == "HALFILE":
                anchor = i
        if present:
            continue
        pos = last if last is not None else anchor
        if pos is None:
            ini.set("HAL", key, name)
        else:
            ini.lines.insert(pos + 1, f"{key} = {name}")
        changed = True
    return ini.save() if changed else None


# --------------------------------------------------------------------------- Editor
class HalEditor:
    def __init__(self, base: HalModel, lib: dict, ini_path=None, folder=None):
        self.base, self.lib, self.ini_path = base, lib, ini_path
        self.folder = folder          # None: nur im Speicher (Beispieldaten)
        self.rt = read_cmds(self.path(RT_FILE))
        self.post = read_cmds(self.path(POST_FILE))
        self.staged: list[Change] = []
        self.twopass = ini_twopass(ini_path) if ini_path else True
        self.loads = self._scan_loads()

    def path(self, name):
        return os.path.join(self.folder, name) if self.folder else None

    # ---------------------------------------------------------------- Stand
    @property
    def cur_rt(self):
        return self.staged[-1].rt if self.staged else self.rt

    @property
    def cur_post(self):
        return self.staged[-1].post if self.staged else self.post

    def _scan_loads(self):
        """{modul: {"form": count|names, "count": n, "names": [...], "args": bool}} aus den fremden HAL-Dateien."""
        loads = {}
        files = [f for f in ini_hal_files(self.ini_path) if os.path.basename(f) != RT_FILE]
        for f in files:
            for t in read_cmds(f):
                if t[0] == "loadrt" and len(t) > 1 and not t[1].startswith("["):
                    self._add_load(loads, t)
        return loads

    @staticmethod
    def _add_load(loads, t):
        d = loads.setdefault(t[1], {"form": None, "count": 0, "names": [], "args": False})
        for a in t[2:]:
            k, _, v = a.partition("=")
            if k in ("count", "num_chan") and v.isdigit():
                d["form"], d["count"] = "count", d["count"] + int(v)
            elif k == "names":
                d["form"] = "names"
                d["names"] += [x for x in v.split(",") if x]
            else:
                d["args"] = True
        if d["form"] is None:   # "loadrt modul" ohne Angabe = eine Instanz modul.0
            d["form"], d["count"] = "count", max(d["count"], 1)

    def own_instances(self, rt=None):
        """Instanzen aus der eigenen Datei: {name: modul}."""
        loads = copy.deepcopy(self.loads)
        out = {}
        for t in (rt if rt is not None else self.cur_rt):
            if t[0] != "loadrt" or len(t) < 3:
                continue
            m = t[1]
            before = loads.get(m, {}).get("count", 0)
            self._add_load(loads, t)
            k, _, v = t[2].partition("=")
            if k == "names":
                for n in v.split(","):
                    out[n] = m
            elif k in ("count", "num_chan"):
                for i in range(before, before + int(v)):
                    out[f"{m}.{i}"] = m
        return out

    # ---------------------------------------------------------------- Modell mit vorgemerkten/ausstehenden Änderungen
    def overlay(self, model: HalModel, rt=None, post=None):
        rt = self.cur_rt if rt is None else rt
        post = self.cur_post if post is None else post
        model.pending_links, model.pending_unlinks = set(), set()
        for inst, mod in self.own_instances(rt).items():
            if inst in model.blocks:
                continue
            comp = self.lib.get(mod, {"pins": []})
            b = Block(inst, mod, pending=True)
            for name, d, typ in L.instance_pins(comp, inst):
                model.pins[name] = Pin(name, mod, typ or "float", d, "FALSE" if typ == "bit" else "0",
                                       None, inst)
                b.pins.append(name)
            model.blocks[inst] = b
        for t in post:
            if t[0] == "net" and len(t) > 2:
                self._v_net(model, t[1], t[2:])
            elif t[0] == "unlinkp" and len(t) > 1:
                p = model.pins.get(t[1])
                if p and p.signal:
                    self._v_unlink(model, p)
                    model.pending_unlinks.add(t[1])
            elif t[0] == "setp" and len(t) > 2 and t[1] in model.pins and not model.pins[t[1]].signal:
                model.pins[t[1]].value = t[2]
        return model

    @staticmethod
    def _v_unlink(model, p):
        s = model.signals.get(p.signal)
        if s:
            if s.writer == p.name:
                s.writer = None
            for lst in (s.readers, s.bidir):
                if p.name in lst:
                    lst.remove(p.name)
        p.signal = None

    @staticmethod
    def _v_net(model, sig, pins):
        s = model.signals.get(sig)
        for pn in pins:
            p = model.pins.get(pn)
            if not p or p.signal == sig:
                continue
            if p.signal:      # wäre in der HAL ein Fehler – nicht darstellen
                continue
            if s is None:
                s = model.signals[sig] = Signal(sig, p.type, p.value, pending=True)
            p.signal = sig
            if p.dir == "OUT":
                s.writer = pn
            elif p.dir == "IN":
                s.readers.append(pn)
            else:
                s.bidir.append(pn)
            model.pending_links.add((sig, pn))

    def model(self) -> HalModel:
        """Aktuelles Arbeitsmodell (Kopie der HAL + eigene Dateien + Vorgemerktes)."""
        m = copy.deepcopy(self.base)
        return self.overlay(m)

    # ---------------------------------------------------------------- Änderungen vormerken
    def _stage(self, desc, live, restart, rt, post, creates=None):
        self.staged.append(Change(desc, live, restart, rt, post, creates))

    def _live_ok(self, m, pins):
        """Live möglich, wenn kein Pin zu einem Block gehört, der erst nach dem Neustart existiert."""
        soon = {c.creates for c in self.staged if c.creates and not c.restart}
        for p in pins:
            b = m.blocks.get(m.pins[p].block) if p in m.pins else None
            if b and b.pending and b.name not in soon:
                return False
        return True

    def connect(self, a: str, b: str, signal: str | None = None) -> str:
        m = self.model()
        pa, pb = m.pins.get(a), m.pins.get(b)
        if not pa or not pb:
            raise EditError(_t("Pin nicht gefunden."))
        if a == b:
            raise EditError(_t("Ein Pin kann nicht mit sich selbst verbunden werden."))
        if pa.type and pb.type and pa.type != pb.type:
            hint = ""
            pair = {pa.type, pb.type}
            if pair == {"bit", "float"}:
                hint = _t(" Dazwischen gehört ein Umwandlungsblock, z. B. conv_bit_float.")
            elif "float" in pair:
                hint = _t(" Dazwischen gehört ein Umwandlungsblock, z. B. conv_float_s32 / conv_s32_float.")
            raise EditError(_t('Typen passen nicht: {0} ist {1}, {2} ist {3}.{4}').format(pa.name, pa.type, pb.name, pb.type, hint))
        if pa.signal and pb.signal:
            if pa.signal == pb.signal:
                raise EditError(_t("Die Pins sind schon verbunden."))
            raise EditError(_t('Beide Pins sind schon verdrahtet ({0}, {1}). Erst einen trennen.').format(pa.signal, pb.signal))
        if pa.dir == "IN" and pb.dir == "OUT" or (pa.signal is None and pb.signal is not None):
            pa, pb = pb, pa          # pa = Quelle bzw. der schon verdrahtete Pin
        if pa.signal:
            s = m.signals[pa.signal]
            if pb.dir == "OUT" and s.writer:
                raise EditError(_t('Signal {0} hat schon einen Treiber ({1}).').format(s.name, s.writer))
            sig, new = s.name, [pb.name]
        else:
            if pa.dir == "OUT" and pb.dir == "OUT":
                raise EditError(_t("Zwei Ausgänge können nicht verbunden werden."))
            sig = signal or self.signal_name(m, pa)
            if not NAME_RE.match(sig.lstrip(":")) or sig in m.signals:
                raise EditError(_t('Signalname „{0}“ ist ungültig oder schon vergeben.').format(sig))
            new = [pa.name, pb.name]
        post = copy.deepcopy(self.cur_post) + [["net", sig] + new]
        ok = self._live_ok(m, new)
        self._stage(_t('Verbinden: {0} → {1}').format(' + '.join(new), sig), [["net", sig] + new] if ok else [], not ok,
                    copy.deepcopy(self.cur_rt), post)
        return sig

    @staticmethod
    def signal_name(m, pin):
        base = re.sub(r"[^\w\-]", "-", f"{pin.block}-{pin.short}").strip("-")
        name, i = base, 2
        while name in m.signals:
            name, i = f"{base}-{i}", i + 1
        return name

    def disconnect(self, pin: str):
        m = self.model()
        p = m.pins.get(pin)
        if not p or not p.signal:
            raise EditError(_t("Der Pin ist nicht verdrahtet."))
        post = copy.deepcopy(self.cur_post)
        own = next((t for t in post if t[0] == "net" and len(t) > 2 and t[1] == p.signal and pin in t[2:]), None)
        if own:
            own.remove(pin)
            if len(own) < 3:
                post.remove(own)
        else:
            post.append(["unlinkp", pin])
        ok = self._live_ok(m, [pin]) and ((p.signal, pin) not in m.pending_links
                                          or any(c.live and ["net", p.signal] == c.live[0][:2] for c in self.staged))
        self._stage(_t('Trennen: {0} von {1}').format(pin, p.signal), [["unlinkp", pin]] if ok else [], False,
                    copy.deepcopy(self.cur_rt), post)

    def set_value(self, pin: str, value: str):
        m = self.model()
        p = m.pins.get(pin)
        if not p:
            raise EditError(_t("Pin nicht gefunden."))
        if p.dir == "OUT":
            raise EditError(_t("Ausgänge werden vom Block selbst gesetzt."))
        if p.signal:
            raise EditError(_t('Der Pin hängt an Signal {0}; sein Wert kommt von dort.').format(p.signal))
        value = value.strip()
        if p.type == "bit":
            value = {"1": "TRUE", "0": "FALSE", "true": "TRUE", "false": "FALSE", "ein": "TRUE",
                     "aus": "FALSE"}.get(value.lower(), value.upper())
            if value not in ("TRUE", "FALSE"):
                raise EditError(_t("Bit-Pins: TRUE oder FALSE."))
        else:
            try:
                float(value)
            except ValueError:
                raise EditError(_t("Bitte eine Zahl eingeben.")) from None
        post = [t for t in copy.deepcopy(self.cur_post) if not (t[0] == "setp" and t[1] == pin)]
        post.append(["setp", pin, value])
        ok = self._live_ok(m, [pin])
        self._stage(_t('Wert: {0} = {1}').format(pin, value), [["setp", pin, value]] if ok else [], not ok,
                    copy.deepcopy(self.cur_rt), post)

    def add_block(self, module: str, name: str, thread="servo-thread") -> str:
        comp = self.lib.get(module)
        if not comp or not comp.get("addable"):
            raise EditError(_t('„{0}“ lässt sich hier nicht hinzufügen.').format(module))
        m = self.model()
        load = copy.deepcopy(self.loads)
        for t in self.cur_rt:
            if t[0] == "loadrt":
                self._add_load(load, t)
        info = load.get(module)
        loaded_live = any(p.owner == module for p in self.base.pins.values())
        if (info or loaded_live) and not self.twopass:
            raise EditError(_t('{0} ist schon geladen. Weitere Instanzen gehen nur mit [HAL] TWOPASS = on in der INI.').format(module))
        if info and info["args"]:
            raise EditError(_t('{0} wird mit eigenen Parametern geladen – neue Instanz bitte in der HAL-Datei.').format(module))
        if info and info["form"] == "count":
            name = f"{module}.{info['count']}"
            line = ["loadrt", module, "count=1"]
        else:
            if not NAME_RE.match(name or ""):
                raise EditError(_t("Name: Buchstaben, Ziffern, - und _, beginnend mit einem Buchstaben."))
            line = ["loadrt", module, f"names={name}"]
        if name in m.blocks or any(p.startswith(name + ".") for p in m.pins):
            raise EditError(_t('„{0}“ gibt es schon.').format(name))
        if thread not in (self.base.threads or {thread: 0}):
            raise EditError(_t('Thread {0} gibt es nicht.').format(thread))
        functs = L.instance_functions(comp, name)
        rt = copy.deepcopy(self.cur_rt) + [line] + [["addf", f, thread] for f in functs]
        live_ok = not info and not loaded_live
        live = ([["loadrt", module, f"names={name}"]] + [["addf", f, thread] for f in functs]) if live_ok else []
        self._stage(_t('Neuer Block: {0} ({1})').format(name, module), live, not live_ok, rt, copy.deepcopy(self.cur_post), name)
        return name

    def remove_block(self, name: str):
        own = self.own_instances()
        if name not in own:
            raise EditError(_t("Nur Blöcke, die im HAL-Plan angelegt wurden, lassen sich hier entfernen."))
        mod = own[name]
        rt = copy.deepcopy(self.cur_rt)
        for t in rt:
            if t[0] == "loadrt" and t[1] == mod and len(t) > 2:
                k, _, v = t[2].partition("=")
                if k == "names" and name in v.split(","):
                    rest = [x for x in v.split(",") if x != name]
                    t[2] = "names=" + ",".join(rest)
                    if not rest:
                        rt.remove(t)
                    break
                if k in ("count", "num_chan"):
                    last = max(n for n, mm in own.items() if mm == mod)
                    if name != last:
                        raise EditError(_t('Bei {0} lässt sich nur die letzte Instanz ({1}) entfernen.').format(mod, last))
                    if int(v) > 1:
                        t[2] = f"{k}={int(v) - 1}"
                    else:
                        rt.remove(t)
                    break
        functs = {f for f in L.instance_functions(self.lib.get(mod, {}), name)}
        rt = [t for t in rt if not (t[0] == "addf" and (t[1] in functs or t[1].startswith(name + ".")))]
        post = []
        for t in copy.deepcopy(self.cur_post):
            if t[0] == "net":
                t = t[:2] + [p for p in t[2:] if not p.startswith(name + ".")]
                if len(t) < 3:
                    continue
            elif len(t) > 1 and t[1].startswith(name + "."):
                continue
            post.append(t)
        live = []
        if name in self.base.blocks:
            live = [["unlinkp", p] for p in self.base.blocks[name].pins if self.base.pins[p].signal]
            live += [["delf", f] for f, _ in self._functs_live(name)]
        self._stage(_t('Block entfernen: {0}').format(name), live, True, rt, post)

    def _functs_live(self, name):
        out = []
        for th, fs in self.base.threads.items():
            out += [(f, th) for f in fs if f == name or f.startswith(name + ".")]
        return out

    def undo(self):
        if self.staged:
            self.staged.pop()

    def discard(self):
        self.staged.clear()

    # ---------------------------------------------------------------- Übernehmen
    def apply(self, halcmd="halcmd", live=True):
        """Vorgemerktes ausführen und speichern. Rückgabe: (übernommen, Fehler, Neustart nötig, INI-Sicherung)."""
        done, errors, restart = 0, [], False
        rt, post = self.rt, self.post
        for ch in self.staged:
            failed = False
            for argv in (ch.live if live else []):
                r = subprocess.run([halcmd] + argv, capture_output=True, text=True, timeout=10)
                if r.returncode:
                    errors.append('{0}: halcmd {1}: {2}'.format(ch.desc, ' '.join(argv), (r.stderr or r.stdout).strip()))
                    failed = True
                    break
            if failed:
                break
            rt, post = ch.rt, ch.post
            restart |= ch.restart or not live
            done += 1
        self.rt, self.post = copy.deepcopy(rt), copy.deepcopy(post)
        self.staged.clear()
        backup = None
        if self.folder and done:
            write_cmds(self.path(RT_FILE), self.rt, _t("Neue Blöcke (loadrt/addf) – als letzte [HAL] HALFILE, mit TWOPASS"))
            write_cmds(self.path(POST_FILE), self.post, _t("Verbindungen und Werte – als letzte [HAL] POSTGUI_HALFILE"))
            if self.ini_path:
                backup = ensure_ini(self.ini_path)
        return done, errors, restart, backup





__all__ = ["HalEditor", "EditError", "RT_FILE", "POST_FILE", "ensure_ini", "block_of"]
