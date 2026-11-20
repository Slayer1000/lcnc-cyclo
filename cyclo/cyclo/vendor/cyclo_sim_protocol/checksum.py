"""Cache-Schlüssel eines Auftrags.

Gleicher Schlüssel = gleiches Ergebnis. Er muss in jeder Sprache gleich herauskommen (der Rechenkern
kann später in Rust entstehen), deshalb ist die Schreibweise fest vorgegeben:

* JSON mit sortierten Schlüsseln, ohne Leerzeichen (``,`` und ``:``), UTF-8, ohne ``\\u``-Umschreibung
* Zahlen auf 6 Nachkommastellen gerundet; ganzzahlige Werte ohne ``.0`` (``10.0`` -> ``10``)
* ``-0`` wird ``0``
* Schlüssel = SHA-256 über ``"cyclo-sim/<Protokoll>\\n<engine>\\n" + JSON``, als Hex-Text

``engine`` ist der Rechenstand des Dienstes (z. B. ``cyclo-simd 0.1.0``): Ein neuer Rechenkern
verwirft so automatisch alte Ergebnisse.
"""

from __future__ import annotations

import hashlib
import json
import math


def _norm(v):
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return v
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        if not math.isfinite(v):
            raise ValueError("NaN/Unendlich ist im Schlüssel nicht erlaubt")
        v = round(v, 6)
        if v == 0:
            return 0
        return int(v) if v.is_integer() else v
    if isinstance(v, dict):
        return {str(k): _norm(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_norm(x) for x in v]
    raise TypeError(f"Typ {type(v).__name__} nicht erlaubt")


def canonical_json(obj) -> str:
    return json.dumps(_norm(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def job_key(job, engine: str = "") -> str:
    from . import PROTOCOL_VERSION

    head = f"cyclo-sim/{PROTOCOL_VERSION}\n{engine}\n"
    return hashlib.sha256((head + canonical_json(job.key_dict())).encode("utf-8")).hexdigest()
