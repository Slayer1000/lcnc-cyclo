"""Fehler und Prüfhilfen für das Einlesen von Nachrichten."""

from __future__ import annotations

import math


class ProtocolError(ValueError):
    """Nachricht oder Auftrag passt nicht zum Format. ``path`` zeigt auf das Feld, z. B. ``tools[2].R``."""

    def __init__(self, text: str, path: str = ""):
        self.text = text
        self.path = path
        super().__init__(f"{path}: {text}" if path else text)


def _where(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def req(d: dict, key: str, path: str = ""):
    if not isinstance(d, dict):
        raise ProtocolError("Objekt erwartet", path)
    if key not in d or d[key] is None:
        raise ProtocolError("Pflichtfeld fehlt", _where(path, key))
    return d[key]


def as_dict(v, path: str) -> dict:
    if not isinstance(v, dict):
        raise ProtocolError("Objekt erwartet", path)
    return v


def as_list(v, path: str) -> list:
    if not isinstance(v, list):
        raise ProtocolError("Liste erwartet", path)
    return v


def as_str(v, path: str, choices=None) -> str:
    if not isinstance(v, str):
        raise ProtocolError("Text erwartet", path)
    if choices is not None and v not in choices:
        raise ProtocolError(f"unbekannter Wert {v!r}, erlaubt: {', '.join(sorted(choices))}", path)
    return v


def as_bool(v, path: str) -> bool:
    if not isinstance(v, bool):
        raise ProtocolError("true/false erwartet", path)
    return v


def as_int(v, path: str, lo=None, hi=None) -> int:
    if isinstance(v, bool) or not isinstance(v, int):
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        else:
            raise ProtocolError("ganze Zahl erwartet", path)
    if lo is not None and v < lo or hi is not None and v > hi:
        raise ProtocolError(f"Wert {v} außerhalb {lo}…{hi}", path)
    return v


def as_num(v, path: str, lo=None, hi=None) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ProtocolError("Zahl erwartet", path)
    v = float(v)
    if not math.isfinite(v):
        raise ProtocolError("endliche Zahl erwartet", path)
    if lo is not None and v < lo or hi is not None and v > hi:
        raise ProtocolError(f"Wert {v:g} außerhalb {lo}…{hi}", path)
    return v


def as_vec(v, path: str, n: int) -> tuple:
    v = as_list(v, path)
    if len(v) != n:
        raise ProtocolError(f"{n} Zahlen erwartet, {len(v)} erhalten", path)
    return tuple(as_num(x, f"{path}[{i}]") for i, x in enumerate(v))


def opt(d: dict, key: str, conv, path: str, default=None, **kw):
    """Optionales Feld: fehlt oder null -> ``default``, sonst ``conv(wert, pfad, **kw)``."""
    v = d.get(key)
    if v is None:
        return default
    return conv(v, _where(path, key), **kw)


def check_keys(d: dict, allowed: set, path: str):
    """Unbekannte Felder sind ein Fehler – Tippfehler sollen auffallen, nicht still ignoriert werden.
    Ausnahme: Felder mit Präfix ``x_`` (Versuche/Erweiterungen) – sie werden ignoriert."""
    extra = [k for k in d if k not in allowed and not k.startswith("x_")]
    if extra:
        raise ProtocolError(f"unbekanntes Feld {extra[0]!r}", _where(path, extra[0]))
