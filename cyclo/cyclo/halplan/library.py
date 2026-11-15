"""Bausteinbibliothek für den HAL-Plan: Komponenten mit Pins, Funktionen und Beschreibung.

Quelle sind die Komponentenquellen (``src/hal/components/*.comp``) und die Handbuchseiten
(``docs/src/man/man9/*.9.adoc``) von LinuxCNC. ``tools/make_hallib.py`` schreibt daraus
``library.json``, damit die Bibliothek auch ohne Quellbaum verfügbar ist.
"""

from __future__ import annotations

import glob
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
JSON = os.path.join(HERE, "library.json")
TYPES = {"bit": "bit", "bool": "bit", "float": "float", "real": "float", "s32": "s32", "u32": "u32",
         "s64": "s64", "u64": "u64", "port": "port"}

# Komponenten, die man im Plan nicht frei hinzufügen sollte (Hardware-Treiber, Bewegungssteuerung …)
NOT_ADDABLE = {"motmod", "motion", "hostmot2", "hm2_eth", "hm2_pci", "lcec", "iocontrol", "halui",
               "classicladder_rt", "trivkins", "5axiskins", "hal_parport", "threads", "sampler", "streamer"}

_STR = r'(?:"""(?P<d3>.*?)"""|"(?P<d1>(?:[^"\\]|\\.)*)")'
_COMP_RE = re.compile(r'^\s*component\s+([\w\-]+)\s*' + _STR + r'?\s*;', re.S | re.M)
_PIN_RE = re.compile(r'^\s*pin\s+(in|out|io)\s+(\w+)\s+([\w\-#.]+)\s*(?:\[\s*([^\]]*)\])?\s*(?:=\s*[^;"]+)?'
                     + _STR + r'?\s*;', re.S | re.M)
_FUNC_RE = re.compile(r'^\s*function\s+([\w\-]+)', re.M)
_OPT_RE = re.compile(r'^\s*option\s+(\w+)\s*([^;]*);', re.M)


def clean(s: str) -> str:
    s = re.sub(r"\\f[BRIP]", "", s or "")
    return re.sub(r"\s+", " ", s.replace("*", "")).strip()


def expand(pattern: str, size: int) -> list[str]:
    """``in-##`` mit 3 → in-00, in-01, in-02; ohne ``#`` unverändert."""
    m = re.search(r"#+", pattern)
    if not m:
        return [pattern]
    w = len(m.group(0))
    return [pattern[:m.start()] + str(i).zfill(w) + pattern[m.end():] for i in range(size)]


def parse_comp(path: str) -> dict | None:
    try:
        txt = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    m = _COMP_RE.search(txt)
    if not m:
        return None
    opts = {o: v.strip() for o, v in _OPT_RE.findall(txt)}
    pins = []
    for pm in _PIN_RE.finditer(txt):
        size = pm.group(4)
        n = None
        if size is not None:
            first = size.split(":")[0].strip()
            n = int(first) if first.isdigit() else 1
        pins.append({"name": pm.group(3), "dir": pm.group(1), "type": TYPES.get(pm.group(2), pm.group(2)),
                     "array": n, "personality": bool(size and ":" in size),
                     "doc": clean(pm.group("d3") or pm.group("d1") or "")})
    functs = _FUNC_RE.findall(txt)
    return {"name": m.group(1), "desc": clean(m.group("d3") or m.group("d1") or ""), "pins": pins,
            "functions": functs or ["_"], "source": "comp",
            "userspace": opts.get("userspace", "no").lower() in ("yes", "1"),
            "singleton": opts.get("singleton", "no").lower() in ("yes", "1"),
            "personality": "personality" in txt and any(p["personality"] for p in pins)
            or bool(re.search(r"^\s*(pin|param).*personality", txt, re.M))}


_ADOC_PIN = re.compile(r"^(\*\*?.+?)::\s*$")


def parse_man(path: str) -> dict | None:
    name = os.path.basename(path).split(".")[0]
    try:
        lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return None
    desc, section = "", ""
    pins, functs = [], []
    for i, ln in enumerate(lines):
        if ln.startswith("== "):
            section = ln[3:].strip().upper()
            if section == "NAME" and i + 2 < len(lines):
                desc = lines[i + 2].split(" - ", 1)[-1].strip()
            continue
        kind = ("FUNCTIONS" if "FUNCTION" in section else "PARAMETERS" if "PARAM" in section
                else "PINS" if "PIN" in section else "")
        if kind == "FUNCTIONS" and ln.startswith("*"):
            f = re.sub(r"[*_]", "", ln).split()[0].rstrip(":")
            segs = [x for x in f.split(".") if x and x != name and not re.fullmatch(r"[A-Z]|\d+", x)]
            if segs and ".".join(segs) not in functs:
                functs.append(".".join(segs))
            continue
        m = _ADOC_PIN.match(ln)
        if not m or not kind:
            continue
        head = re.sub(r"[*_]", "", m.group(1)).split()
        if not head:
            continue
        segs = [x for x in head[0].split(".") if x and x != name and "<" not in x
                and not re.fullmatch(r"[A-Z]|\d+", x)]
        if not segs:
            continue
        text = []
        for nx in lines[i + 1:i + 8]:
            if not nx.startswith(" ") or not nx.strip():
                break
            text.append(nx.strip())
        rest = [x.lower() for x in head[1:]]
        d = next((x for x in rest if x in ("in", "out", "io")), "in" if kind == "PINS" else "param")
        if kind == "PARAMETERS":
            d = "param"
        t = next((TYPES[x] for x in rest if x in TYPES), "")
        pins.append({"name": ".".join(segs), "dir": d, "type": t, "array": None, "personality": False,
                     "doc": clean(" ".join(text))})
    if not pins:
        return None
    return {"name": name, "desc": desc, "pins": pins, "functions": functs, "source": "man",
            "userspace": False, "singleton": False, "personality": False}


def build(repo_root: str) -> dict:
    lib = {}
    for sub in ("docs/src/man/man9", "docs/src/man/man1"):
        for p in sorted(glob.glob(os.path.join(repo_root, sub, "*.adoc"))):
            c = parse_man(p)
            if c:
                c["source"] = "man1" if "man1" in sub else "man"
                lib[c["name"]] = c
    for p in sorted(glob.glob(os.path.join(repo_root, "src", "hal", "components", "*.comp"))):
        c = parse_comp(p)
        if not c:
            continue
        old = lib.get(c["name"])
        if old:   # Handbuchtexte ergänzen, wo die .comp keine hat
            docs = {x["name"]: x["doc"] for x in old["pins"]}
            for pin in c["pins"]:
                pin["doc"] = pin["doc"] or docs.get(pin["name"], "")
            c["desc"] = c["desc"] or old["desc"]
        lib[c["name"]] = c
    for c in lib.values():
        c["addable"] = (c["source"] == "comp" or c["name"] in ("pid", "encoder", "siggen"))\
            and not c["userspace"] and not c["personality"] and c["name"] not in NOT_ADDABLE
    return lib


def load(repo_root: str | None = None) -> dict:
    if repo_root and os.path.isdir(os.path.join(repo_root, "src", "hal", "components")):
        return build(repo_root)
    try:
        with open(JSON, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        return {}


def instance_pins(comp: dict, inst: str) -> list[tuple[str, str, str]]:
    """(voller Pinname, Richtung, Typ) einer neuen Instanz."""
    out = []
    for p in comp["pins"]:
        if p["dir"] == "param":
            continue
        for n in expand(p["name"], p["array"] or 1) if p["array"] else [p["name"].replace("#", "0")]:
            out.append((f"{inst}.{n}", p["dir"].upper(), p["type"]))
    return out


def instance_functions(comp: dict, inst: str) -> list[str]:
    return [inst if f == "_" else f"{inst}.{f}" for f in comp.get("functions") or ["_"]]


def comp_of(lib: dict, owner: str) -> dict:
    """Bibliothekseintrag zur Komponente (HAL-Name wie motmod → Handbuchseite motion)."""
    from .model import ALIAS

    return lib.get(owner) or lib.get(ALIAS.get(owner, "")) or {}


def pin_doc(lib: dict, owner: str, short: str) -> str:
    c = comp_of(lib, owner)
    if not c:
        return ""
    for p in c["pins"]:
        rx = "^" + re.sub(r"#+", r"\\d+", re.escape(p["name"]).replace("\\#", "#")) + "$"
        if p["name"] == short or re.match(rx, short):
            return p["doc"]
    for p in c["pins"]:
        if p["name"].endswith("." + short):
            return p["doc"]
    return ""
