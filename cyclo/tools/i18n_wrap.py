#!/usr/bin/env python3
"""Hilfswerkzeug: sichtbare deutsche Texte in ``tr()`` einpacken (einmalig, Ergebnis wird von Hand geprüft).

    python3 tools/i18n_wrap.py --list datei.py   # nur anzeigen
    python3 tools/i18n_wrap.py datei.py ...       # umschreiben

f-Strings werden zu ``tr("Text {0}").format(ausdruck)``.
"""

from __future__ import annotations

import ast
import os
import re
import sys

DENY_CALLS = {
    "ini_value", "ini_values", "get", "getattr", "setattr", "hasattr", "startswith", "endswith", "split",
    "rsplit", "replace", "join", "strip", "lstrip", "rstrip", "find", "rfind", "index", "count", "match",
    "search", "sub", "compile", "findall", "fullmatch", "finditer", "open", "exists", "isfile", "isdir",
    "setObjectName", "setProperty", "setStyleSheet", "QColor", "pin", "newpin", "emit", "set_mode", "encode",
    "decode", "tr", "_t", "N_", "run", "Popen", "check_output", "getenv", "setdefault", "pop", "which", "QIcon",
    "mdi", "jog", "set", "has_section", "fromTheme", "loadrt", "halcmd", "send", "command", "translate",
    "ParseError", "__import__", "isinstance", "strftime", "add_argument", "lower", "upper", "icon", "ini",
    "findall", "section", "key", "QKeySequence", "setShortcut", "_locate", "warn_once",
}
DENY_KW = {"key", "name", "mode", "kind", "section", "icon", "group", "unit", "style", "id", "pin", "mdi",
           "needs", "also", "objectName", "prog", "dest", "metavar", "default", "fmt", "sep", "end", "file",
           "encoding", "errors", "cmd", "ini", "typ", "dir", "options"}
WORD = re.compile(r"[A-Za-zÄÖÜäöüß]{2,}")
UML = re.compile(r"[äöüÄÖÜß]")


KEYNAMES = {"Return", "End", "Del", "Delete", "Home", "Escape", "Esc", "Tab", "Space", "Backspace", "Insert",
            "PgUp", "PgDown", "Enter", "Up", "Down", "Left", "Right", "Backtab"}
KEEP = {"Geometrie", "Standard", "Erweitert", "Sicherheit"}   # Gruppen-Kennungen, Anzeige wird extra übersetzt


def human(text: str) -> bool:
    t = text.strip()
    if t in KEYNAMES or t in KEEP or re.match(r"^(Shift|Ctrl|Alt|Meta)\+", t) or re.fullmatch(r"F\d+", t):
        return False
    if re.match(r"^(o[<{\d]|[GMTSF]\d|[GM]\{|N\d|#<)", t) or re.fullmatch(r"[\w{}\-<>:]+", t) and " " not in t \
            and not re.match(r"^[A-ZÄÖÜ][a-zäöüß]{2,}", t):
        return False                       # G-Code, Kennungen
    if ("DejaVu" in t or "<svg" in t or "xmlns" in t or "\\b" in t or "(?" in t or "/dev/null" in t
            or "HH:mm" in t or "; do " in t or t.startswith("<?")):
        return False
    if re.fullmatch(r"[A-Z][a-z]+[A-Z]\w*", t):
        return False                       # Klassenname
    if re.search(r"\b[A-Z]{3,}\s+[A-Z0-9\"]{2,}", t) or re.search(r"\b[A-Z]{2,}\(", t):
        return False                       # Programmsyntax: CYCL DEF, BLK FORM, SQRT( …
    if not WORD.search(t) or not re.search(r"[a-zäöüß]", t):
        return False                       # nur Großbuchstaben: Programmsyntax (TOOL CALL, FMAX …)
    if re.search(r"[\w-]+\s*:\s*[^;{}]+;", t) and "{" in t:
        return False                       # Stylesheet
    if re.fullmatch(r"[\w./\-*?%:]+", t) and not UML.search(t) and not re.match(r"^[A-ZÄÖÜ][a-zäöüß]{2,}", t):
        return False                       # Bezeichner, Pfade, Muster
    if t.startswith(("#", "--", "./", "/", "*.", "%")) or re.match(r"^[a-z_]+\.[a-z_]", t):
        return False
    if re.fullmatch(r"[a-z0-9_\-]+", t):
        return False                       # interne Kennung
    return bool(UML.search(t) or re.search(r"[A-Za-zäöü][ ,.:!?…–(][A-Za-zÄÖÜäöü(]", t)
                or re.match(r"^[A-ZÄÖÜ][a-zäöüß]{2,}", t) or re.search(r"[a-zäöü]{3,} ", t))


def parents(tree):
    par = {}
    for n in ast.walk(tree):
        for c in ast.iter_child_nodes(n):
            par[c] = n
    return par


def call_name(call):
    f = call.func
    return f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""


def excluded(node, par):
    p = par.get(node)
    child = node
    while p is not None:
        if isinstance(p, ast.Expr) and isinstance(par.get(p), (ast.Module, ast.FunctionDef, ast.ClassDef,
                                                                ast.AsyncFunctionDef)):
            return True                                    # Docstring / einzelner Ausdruck
        if isinstance(p, ast.Dict) and child in p.keys:
            return True
        if isinstance(p, ast.Compare):
            return True
        if isinstance(p, ast.Subscript) and child is p.slice:
            return True
        if isinstance(p, ast.keyword) and p.arg in DENY_KW:
            return True
        if isinstance(p, ast.Call):
            if call_name(p) in DENY_CALLS and child is not p.func:
                return True
            return False
        if isinstance(p, (ast.FunctionDef, ast.Lambda, ast.ClassDef, ast.Module, ast.Assign, ast.Return,
                          ast.AnnAssign)):
            if isinstance(p, ast.Assign) and any(isinstance(t, ast.Subscript) for t in p.targets):
                return False
            return False
        if isinstance(p, (ast.JoinedStr, ast.FormattedValue)):
            return True                                    # Teil eines f-Strings
        child, p = p, par.get(p)
    return False


def template(js: ast.JoinedStr, src: str):
    parts, args = [], []
    for v in js.values:
        if isinstance(v, ast.Constant):
            parts.append(str(v.value).replace("{", "{{").replace("}", "}}"))
        elif isinstance(v, ast.FormattedValue):
            expr = ast.get_source_segment(src, v.value)
            if expr is None:
                return None
            spec = ""
            if v.format_spec is not None:
                if not all(isinstance(x, ast.Constant) for x in v.format_spec.values):
                    return None
                spec = ":" + "".join(str(x.value) for x in v.format_spec.values)
            conv = {-1: "", 115: "!s", 114: "!r", 97: "!a"}[v.conversion]
            parts.append("{%d%s%s}" % (len(args), conv, spec))
            args.append(expr)
    return "".join(parts), args


def plan(path):
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    par = parents(tree)
    edits = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            if not human(n.value) or excluded(n, par):
                continue
            seg = ast.get_source_segment(src, n)
            if seg is None or seg.lstrip().startswith(("b'", 'b"')):
                continue
            edits.append((n, f"_t({seg})", n.value))
        elif isinstance(n, ast.JoinedStr):
            t = template(n, src)
            if not t or not human(re.sub(r"\{\d[^}]*\}", " 1 ", t[0])) or excluded(n, par) \
                    or re.match(r"^(o[<{\d]|[GMTSF]\d|[GM]\{|N\d|#<)", t[0]) or re.fullmatch(r"[\w{}\-<>:]+", t[0]):
                continue
            tmpl, args = t
            if not args:
                edits.append((n, f"_t({tmpl!r})", tmpl))
            else:
                edits.append((n, f"_t({tmpl!r}).format({', '.join(args)})", tmpl))
    return src, edits


def offsets(src):
    lines = src.splitlines(keepends=True)
    acc, out = 0, []
    for ln in lines:
        out.append(acc)
        acc += len(ln.encode("utf-8"))
    return out


def apply(path, src, edits):
    data = src.encode("utf-8")
    off = offsets(src)
    spans = []
    for n, new, _ in edits:
        a = off[n.lineno - 1] + n.col_offset
        b = off[n.end_lineno - 1] + n.end_col_offset
        spans.append((a, b, new))
    spans.sort(reverse=True)
    last = None
    for a, b, new in spans:
        if last is not None and b > last:
            continue                       # überlappend (verschachtelt) – äußere zuerst behalten
        data = data[:a] + new.encode("utf-8") + data[b:]
        last = a
    out = data.decode("utf-8")
    if "_t(" in out and not re.search(r"^from (\.+|cyclo\.?)i18n import .*\b_t\b", out, re.M):
        rel = os.path.relpath(path, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cyclo"))
        depth = rel.count(os.sep)
        imp = "from " + "." * (depth + 1) + "i18n import _t\n"
        if rel.startswith(".."):
            imp = "from cyclo.i18n import _t\n"
        lines = out.split("\n")
        # nach __future__/Docstring und vor dem ersten Import einfügen
        tree = ast.parse(out)
        pos = 0
        for st in tree.body:
            if isinstance(st, ast.ImportFrom) and st.module == "__future__":
                pos = st.end_lineno
            elif isinstance(st, ast.Expr) and isinstance(getattr(st, "value", None), ast.Constant) and pos == 0:
                pos = st.end_lineno
            elif isinstance(st, (ast.Import, ast.ImportFrom)):
                break
        lines.insert(pos, ("\n" if pos else "") + imp.rstrip())
        out = "\n".join(lines)
    open(path, "w", encoding="utf-8").write(out)


def main():
    args = sys.argv[1:]
    listing = args and args[0] == "--list"
    if listing:
        args = args[1:]
    total = 0
    for path in args:
        src, edits = plan(path)
        total += len(edits)
        if listing:
            for n, new, text in sorted(edits, key=lambda e: e[0].lineno):
                print(f"{path}:{n.lineno}: {text[:90]!r}")
        elif edits:
            apply(path, src, edits)
        print(f"# {path}: {len(edits)}", file=sys.stderr)
    print(f"# gesamt {total}", file=sys.stderr)


if __name__ == "__main__":
    main()
