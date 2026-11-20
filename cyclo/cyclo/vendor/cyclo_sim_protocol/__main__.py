"""Prüfwerkzeug für Auftrags- und Nachrichtendateien.

    python3 -m cyclo_sim_protocol pruefen auftrag.json        Auftrag prüfen, Übersicht + Schlüssel
    python3 -m cyclo_sim_protocol nachrichten ablauf.jsonl    jede Zeile als Nachricht prüfen
"""

from __future__ import annotations

import argparse
import json
import sys

from . import PROTOCOL_VERSION, ProtocolError
from .job import Job
from .messages import message_from_dict


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def cmd_pruefen(a) -> int:
    try:
        job = Job.from_dict(_load(a.datei))
    except (OSError, json.JSONDecodeError) as ex:
        print(f"Datei nicht lesbar: {ex}", file=sys.stderr)
        return 2
    except ProtocolError as ex:
        print(f"FEHLER {ex}", file=sys.stderr)
        return 1
    p = job.program
    lines = p.text.count("\n") + 1 if p.text is not None else None
    print(f"Auftrag   {job.job_id}  (von {job.client or '?'})")
    print(f"Programm  {p.name or p.path or '-'}  " + (f"{lines} Zeilen" if lines else f"Datei {p.share}:{p.path}"))
    print(f"Maschine  {job.machine.model}  {job.machine.kinematics}  Achsen {job.machine.axes}")
    for t in sorted(job.tools, key=lambda t: t.pocket):
        print(f"Werkzeug  {t.pocket:>3}  T{t.T if t.T is not None else '-':<6} {t.TYPE:<10} R{t.R:g} L{t.L:g}  {t.NAME}")
    if job.stock:
        print(f"Rohteil   {job.stock.shape}  {list(job.stock.min)} … {list(job.stock.max)}")
    print(f"Nullpunkt G5x-Index {job.offsets.active}: {list(job.offsets.work[job.offsets.active])}")
    print(f"Prüfungen {', '.join(job.settings.checks)}  Zwischenstände: {job.settings.snapshots}  GPU: {job.settings.gpu}")
    print(f"Schlüssel {job.key(a.engine)}  (Protokoll {PROTOCOL_VERSION}, engine {a.engine!r})")
    return 0


def cmd_nachrichten(a) -> int:
    bad = 0
    with open(a.datei, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("//"):
                continue
            try:
                m = message_from_dict(json.loads(line))
                print(f"{n:>4} ok   {m.TYPE}")
            except (json.JSONDecodeError, ProtocolError) as ex:
                bad += 1
                print(f"{n:>4} FEHLER {ex}")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m cyclo_sim_protocol", description=__doc__.splitlines()[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("pruefen", help="Auftrag (JSON) prüfen")
    p.add_argument("datei")
    p.add_argument("--engine", default="", help="Rechenstand für den Schlüssel")
    p.set_defaults(fn=cmd_pruefen)
    p = sp.add_parser("nachrichten", help="Nachrichten (JSON Lines) prüfen")
    p.add_argument("datei")
    p.set_defaults(fn=cmd_nachrichten)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
