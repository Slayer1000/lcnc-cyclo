"""Zustandsautomat der MDE: aus Maschinenzustand und Zählerstand werden Laufzeit-Abschnitte.

Ohne HAL, LinuxCNC und Zähler testbar: ``Recorder.step(t, state, reading)`` wird etwa jede Sekunde
aufgerufen. ``state`` ist ein dict mit

``estop`` (bool), ``machine_on`` (bool), ``mode`` ("manual"/"auto"/"mdi"), ``interp``
("idle"/"reading"/"paused"/"waiting"), ``paused`` (bool), ``file`` (Pfad des geladenen Programms),
``line`` (aktuelle Zeile), ``tool`` (Werkzeug in der Spindel), ``spindle_on`` (bool),
``error`` (bool, seit dem letzten Aufruf kam eine Fehlermeldung)

``reading`` ist ein :class:`~cyclo.mde.pac.Reading` oder ``None``, wenn der Zähler gerade nicht
antwortet (dann wird mit dem letzten bekannten Zählerstand weitergerechnet).
"""

from __future__ import annotations

import hashlib
import os

FLUSH_EVERY = 60.0       # offene Laufzeit + Zählerstand so oft sichern (Sekunden)
MIN_IDLE_S = 5.0         # kürzere Leerlauf-Abschnitte zwischen zwei gleichen Arten werden überbrückt


def file_info(path):
    """(SHA-1, Anzahl Zeilen) einer Programmdatei; (None, 0), wenn sie nicht lesbar ist."""
    try:
        h = hashlib.sha1()
        n = 0
        with open(path, "rb") as f:
            for line in f:
                h.update(line)
                n += 1
        return h.hexdigest(), n
    except OSError:
        return None, 0


def classify(s: dict) -> str:
    if s.get("estop") or not s.get("machine_on"):
        return "off"
    interp = s.get("interp", "idle")
    if s.get("mode") == "auto" and interp != "idle":
        return "program"
    if (s.get("mode") == "mdi" and interp != "idle") or s.get("spindle_on"):
        return "manual"
    return "idle"


class Recorder:
    def __init__(self, store, ini="", version="", fileinfo=file_info):
        self.store, self.ini, self.version, self.fileinfo = store, ini, version, fileinfo
        self.session = None
        self.run = None
        self.kwh = None          # letzter bekannter Zählerstand Bezug
        self.kwh_export = None
        self.last_flush = 0.0
        self.last_t = None
        self._pause_from = None
        self._lines = 0
        self._last_tool = None
        self._carry = None

    # -- Sitzung
    def start(self, t, reading=None):
        prev = self.store.last_session()
        before = self.store.last_reading()
        if reading is not None:
            self.kwh, self.kwh_export = reading.kwh_import, reading.kwh_export
            self.store.add_reading(reading)
        if prev is not None and self.kwh is not None:
            p_end = prev["end"] or self._last_run_end(prev["uuid"]) or prev["start"]
            p_kwh = prev["kwh_end"]
            if p_kwh is None and before is not None:
                p_kwh = before["kwh_import"]
                p_end = max(p_end, before["t"])
            if p_kwh is not None and t > p_end:
                self.store.save_run({"kind": "gap", "start": p_end, "end": t, "kwh_start": p_kwh,
                                     "kwh_end": max(p_kwh, self.kwh), "note": "LinuxCNC aus"})
        self.session = self.store.start_session(t, self.kwh, self.ini, self.version)
        self.last_flush = t
        self.last_t = t

    def _last_run_end(self, session_uuid):
        r = self.store.db.execute("SELECT MAX(end) FROM run WHERE session_uuid=?", (session_uuid,)).fetchone()
        return r[0] if r else None

    def stop(self, t, reading=None):
        self._take(reading)
        if self.run is not None:
            if self.run["kind"] == "program" and not self.run.get("result"):
                self.run["result"] = "aborted"
            self._close(t)
        if self.session is not None:
            self.store.end_session(self.session, t, self.kwh)
            self.session = None

    # -- Zyklus
    def _take(self, reading):
        if reading is None:
            return
        self.kwh, self.kwh_export = reading.kwh_import, reading.kwh_export
        if self.run is not None:
            self.run["p_max_w"] = max(self.run.get("p_max_w") or 0.0, reading.p_w or 0.0)

    def step(self, t, state: dict, reading=None):
        if self.session is None:
            self.start(t, reading)
        self._take(reading)
        kind = classify(state)
        if self.run is not None and self.run["kind"] == "program" and state.get("error"):
            self.run["result"] = "error"

        if self.run is None or kind != self.run["kind"] or self._new_program(state):
            self._switch(t, kind, state)
        elif kind == "program":
            self._track_program(t, state)
        self.last_t = t

        if t - self.last_flush >= FLUSH_EVERY:
            self.flush(t, reading)

    def _new_program(self, s):
        return (self.run is not None and self.run["kind"] == "program"
                and s.get("file") and s.get("file") != self.run.get("program_path"))

    def _switch(self, t, kind, s):
        prev = self.run
        if prev is not None:
            if prev["kind"] == "program":
                self._end_program(t, s, kind)
            self._close(t)
        start, kwh0 = self._carry or (t, self.kwh)
        self._carry = None
        self.run = {"kind": kind, "session_uuid": self.session, "start": start, "end": t,
                    "kwh_start": kwh0 if kwh0 is not None else self.kwh, "kwh_end": self.kwh, "p_max_w": 0.0}
        if kind == "program":
            path = s.get("file") or ""
            sha, n = self.fileinfo(path) if path else (None, 0)
            self._lines = n
            self._last_tool = s.get("tool")
            self.run.update(program=os.path.basename(path), program_path=path, sha1=sha, pause_s=0.0,
                            tools=set([s["tool"]] if s.get("tool") else []), tool_changes=0, result="")
            self._pause_from = t if s.get("paused") or s.get("interp") == "paused" else None

    def _track_program(self, t, s):
        r = self.run
        r["last_line"] = max(r.get("last_line", 0), s.get("line", 0) or 0)
        paused = bool(s.get("paused") or s.get("interp") == "paused")
        if paused and self._pause_from is None:
            self._pause_from = t
        elif not paused and self._pause_from is not None:
            r["pause_s"] += t - self._pause_from
            self._pause_from = None
        tool = s.get("tool")
        if tool and tool != self._last_tool:
            r["tools"].add(tool)
            r["tool_changes"] += 1
            self._last_tool = tool

    def _end_program(self, t, s, next_kind):
        r = self.run
        if self._pause_from is not None:
            r["pause_s"] += t - self._pause_from
            self._pause_from = None
        if r.get("result") == "error":
            return
        if next_kind == "off":
            r["result"] = "aborted"
            return
        # Ende erkannt: Programmende (M2/M30) ⇒ Interpreter idle mit Zeile am Dateiende.
        # Höchste gesehene Zeile nahe am Dateiende ⇒ fertig; ohne Zeilenzahl gilt das Programm als fertig.
        last = r.get("last_line", 0)
        r["result"] = "done" if (self._lines == 0 or last >= self._lines - 2) else "aborted"

    def _row(self, t):
        r = dict(self.run)
        r.pop("last_line", None)
        r["end"] = t
        r["kwh_end"] = self.kwh
        if r.get("pause_s") is not None and self._pause_from is not None:
            r["pause_s"] = r["pause_s"] + (t - self._pause_from)
        if isinstance(r.get("tools"), set):
            r["tools"] = sorted(r["tools"])
        return r

    def _close(self, t):
        row = self._row(t)
        if row["kind"] == "idle" and t - row["start"] < MIN_IDLE_S and "uuid" not in self.run:
            # sehr kurzer Leerlauf: kein eigener Abschnitt, Zeit und Energie zählen zum nächsten
            self._carry = (row["start"], row["kwh_start"])
            self.run = None
            return
        self.store.save_run(row)
        self.run = None

    def flush(self, t, reading=None):
        if reading is not None:
            self.store.add_reading(reading)
        if self.run is not None:
            self.run["uuid"] = self.store.save_run(self._row(t))
        self.last_flush = t

    # -- Anzeige
    def session_kwh(self):
        s = self.store.db.execute("SELECT kwh_start FROM session WHERE uuid=?", (self.session,)).fetchone()
        if not s or s[0] is None or self.kwh is None:
            return 0.0
        return max(0.0, self.kwh - s[0])
