"""SQLite-Datenbank der MDE.

Alle Zeiten sind Unix-Zeit (Sekunden, UTC). Jeder Datensatz, der später zum Server soll, hat eine
UUID und ein Feld ``synced`` (0 = noch nicht übertragen); so kann die Server-Anbindung nachgerüstet
werden, ohne etwas doppelt zu schicken.

Laufzeit-Arten (``run.kind``):

``program``  Programm läuft (auch in Pause, die Pausenzeit steht in ``pause_s``)
``manual``   Maschine an, Hand-/MDI-Betrieb
``idle``     Maschine an, nichts los (Rüsten, Messen, Warten)
``off``      LinuxCNC läuft, aber Not-Aus oder Maschine aus
``gap``      LinuxCNC lief nicht (Energie zwischen zwei Sitzungen, aus den Zählerständen)
"""

from __future__ import annotations

import csv
import json
import os
import sqlite3
import time
import uuid as _uuid

SCHEMA = """
CREATE TABLE IF NOT EXISTS meter_reading (
    id INTEGER PRIMARY KEY, t REAL NOT NULL, kwh_import REAL, kwh_export REAL,
    kvarh_import REAL, p_w REAL);
CREATE INDEX IF NOT EXISTS meter_reading_t ON meter_reading(t);
CREATE TABLE IF NOT EXISTS session (
    uuid TEXT PRIMARY KEY, start REAL NOT NULL, end REAL, kwh_start REAL, kwh_end REAL,
    ini TEXT, version TEXT, synced INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS run (
    uuid TEXT PRIMARY KEY, session_uuid TEXT, kind TEXT NOT NULL, start REAL NOT NULL, end REAL,
    kwh_start REAL, kwh_end REAL, kwh_export REAL DEFAULT 0, program TEXT, program_path TEXT,
    sha1 TEXT, result TEXT, pause_s REAL DEFAULT 0, tools TEXT, tool_changes INTEGER DEFAULT 0,
    p_max_w REAL DEFAULT 0, note TEXT, synced INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS run_start ON run(start);
CREATE TABLE IF NOT EXISTS project (
    uuid TEXT PRIMARY KEY, number TEXT, order_no TEXT, customer TEXT, customer_no TEXT, supplier TEXT,
    title TEXT, contact TEXT,
    part_no TEXT, quantity INTEGER, due TEXT, status TEXT DEFAULT 'open', note TEXT,
    created REAL, synced INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS booking (
    uuid TEXT PRIMARY KEY, run_uuid TEXT NOT NULL, project_uuid TEXT NOT NULL,
    share REAL DEFAULT 1.0, work_step TEXT, comment TEXT, t REAL, synced INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS booking_run ON booking(run_uuid);
CREATE TABLE IF NOT EXISTS tariff (
    id INTEGER PRIMARY KEY, valid_from REAL NOT NULL, eur_per_kwh REAL NOT NULL,
    eur_per_hour REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS program_project (
    program_path TEXT PRIMARY KEY, project_uuid TEXT, t REAL);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""

PROJECT_FIELDS = ("number", "order_no", "customer", "customer_no", "supplier", "title", "contact", "part_no",
                  "quantity", "due", "status", "note")
# Spalten, die nach der ersten Version dazukamen: Tabelle -> {Spalte: Typ}
_ADDED = {"project": {"customer_no": "TEXT", "supplier": "TEXT"}, "booking": {"work_step": "TEXT"}}
# Arten, für die ein Maschinenstundensatz berechnet wird
MACHINE_TIME_KINDS = ("program", "manual")


def new_uuid() -> str:
    return str(_uuid.uuid4())


class Store:
    def __init__(self, path: str):
        self.path = path
        if path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.db = sqlite3.connect(path, timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")  # GUI liest, während der Dienst schreibt
        self.db.executescript(SCHEMA)
        for table, cols in _ADDED.items():
            have = {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}
            for c, typ in cols.items():
                if c not in have:
                    self.db.execute(f"ALTER TABLE {table} ADD COLUMN {c} {typ}")
        self.db.execute("INSERT OR IGNORE INTO meta VALUES ('schema', '1')")
        self.db.commit()

    def close(self):
        self.db.close()

    def clear_measurements(self) -> str:
        """Zählerstände, Sitzungen, Laufzeiten und Buchungen löschen (Projekte und Tarife bleiben).
        Vorher wird die Datenbank als ``<name>.<Datum>.bak`` kopiert; gibt den Pfad der Kopie zurück."""
        backup = ""
        if self.path != ":memory:":
            backup = f"{self.path}.{time.strftime('%Y-%m-%d_%H%M%S')}.bak"
            dst = sqlite3.connect(backup)
            self.db.backup(dst)
            dst.close()
        for t in ("booking", "run", "session", "meter_reading", "program_project"):
            self.db.execute(f"DELETE FROM {t}")
        self.db.commit()
        self.db.execute("VACUUM")
        return backup

    # -- Zählerstände
    def add_reading(self, r) -> None:
        self.db.execute("INSERT INTO meter_reading (t, kwh_import, kwh_export, kvarh_import, p_w) VALUES (?,?,?,?,?)",
                        (r.t, r.kwh_import, r.kwh_export, r.kvarh_import, r.p_w))
        self.db.commit()

    def last_reading(self):
        return self.db.execute("SELECT * FROM meter_reading ORDER BY t DESC LIMIT 1").fetchone()

    # -- Sitzungen
    def start_session(self, t, kwh, ini="", version="") -> str:
        u = new_uuid()
        self.db.execute("INSERT INTO session (uuid, start, kwh_start, ini, version) VALUES (?,?,?,?,?)",
                        (u, t, kwh, ini, version))
        self.db.commit()
        return u

    def end_session(self, u, t, kwh) -> None:
        self.db.execute("UPDATE session SET end=?, kwh_end=? WHERE uuid=?", (t, kwh, u))
        self.db.commit()

    def last_session(self):
        return self.db.execute("SELECT * FROM session ORDER BY start DESC LIMIT 1").fetchone()

    # -- Laufzeiten
    def save_run(self, run: dict) -> str:
        run = dict(run)
        run.setdefault("uuid", new_uuid())
        if isinstance(run.get("tools"), (list, tuple, set)):
            run["tools"] = json.dumps(sorted(run["tools"]))
        cols = ", ".join(run)
        marks = ", ".join("?" for _ in run)
        upd = ", ".join(f"{k}=excluded.{k}" for k in run if k != "uuid")
        self.db.execute(f"INSERT INTO run ({cols}) VALUES ({marks}) ON CONFLICT(uuid) DO UPDATE SET {upd}",
                        tuple(run.values()))
        self.db.commit()
        return run["uuid"]

    def runs(self, since=None, until=None, kinds=None, unbooked=False):
        q = "SELECT r.*, (SELECT COALESCE(SUM(b.share),0) FROM booking b WHERE b.run_uuid=r.uuid) AS booked FROM run r WHERE 1=1"
        a = []
        if since is not None:
            q += " AND r.start >= ?"
            a.append(since)
        if until is not None:
            q += " AND r.start < ?"
            a.append(until)
        if kinds:
            q += " AND r.kind IN (%s)" % ",".join("?" * len(kinds))
            a += list(kinds)
        if unbooked:
            q += " AND booked < 0.999"
        return [self._run_row(r) for r in self.db.execute(q + " ORDER BY r.start", a)]

    def _run_row(self, r) -> dict:
        d = dict(r)
        d["kwh"] = max(0.0, (d["kwh_end"] or d["kwh_start"] or 0) - (d["kwh_start"] or 0))
        d["duration_s"] = max(0.0, (d["end"] or d["start"]) - d["start"])
        d["tools"] = json.loads(d["tools"]) if d.get("tools") else []
        tar = self.tariff_at(d["start"])
        d["eur_energy"] = d["kwh"] * tar["eur_per_kwh"]
        d["eur_machine"] = (d["duration_s"] - (d["pause_s"] or 0)) / 3600.0 * tar["eur_per_hour"] \
            if d["kind"] in MACHINE_TIME_KINDS else 0.0
        d["eur"] = d["eur_energy"] + d["eur_machine"]
        return d

    # -- Tarife
    def set_tariff(self, valid_from, eur_per_kwh, eur_per_hour=0.0) -> None:
        self.db.execute("INSERT INTO tariff (valid_from, eur_per_kwh, eur_per_hour) VALUES (?,?,?)",
                        (valid_from, eur_per_kwh, eur_per_hour))
        self.db.commit()

    def tariff_at(self, t) -> dict:
        r = self.db.execute("SELECT * FROM tariff WHERE valid_from <= ? ORDER BY valid_from DESC, id DESC LIMIT 1",
                            (t,)).fetchone()
        return dict(r) if r else {"valid_from": 0, "eur_per_kwh": 0.0, "eur_per_hour": 0.0}

    def tariffs(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM tariff ORDER BY valid_from")]

    # -- Projekte
    def save_project(self, **kw) -> str:
        u = kw.pop("uuid", None)
        bad = set(kw) - set(PROJECT_FIELDS)
        if bad:
            raise ValueError(f"unbekannte Projektfelder: {', '.join(sorted(bad))}")
        if u is None:
            u = new_uuid()
            self.db.execute("INSERT INTO project (uuid, created) VALUES (?, ?)", (u, time.time()))
        if kw:
            self.db.execute("UPDATE project SET %s, synced=0 WHERE uuid=?" % ", ".join(f"{k}=?" for k in kw),
                            (*kw.values(), u))
        self.db.commit()
        return u

    def projects(self, status=None):
        q, a = "SELECT * FROM project", ()
        if status:
            q, a = q + " WHERE status=?", (status,)
        return [dict(r) for r in self.db.execute(q + " ORDER BY created DESC", a)]

    def project(self, u):
        r = self.db.execute("SELECT * FROM project WHERE uuid=?", (u,)).fetchone()
        return dict(r) if r else None

    # -- Buchungen
    def book(self, run_uuids, project_uuid, share=1.0, comment="", work_step="") -> None:
        """Laufzeiten (ganz oder anteilig) auf ein Projekt buchen. Eine vorhandene Buchung derselben
        Laufzeit auf dasselbe Projekt wird ersetzt. Mehr als 100 % insgesamt wird abgelehnt."""
        if not 0 < share <= 1:
            raise ValueError("Anteil muss zwischen 0 und 1 liegen")
        if self.project(project_uuid) is None:
            raise ValueError("Projekt unbekannt")
        now = time.time()
        for ru in run_uuids:
            other = self.db.execute("SELECT COALESCE(SUM(share),0) FROM booking WHERE run_uuid=? AND project_uuid<>?",
                                    (ru, project_uuid)).fetchone()[0]
            if other + share > 1.0001:
                raise ValueError(f"Laufzeit {ru} wäre zu mehr als 100 % gebucht")
            self.db.execute("DELETE FROM booking WHERE run_uuid=? AND project_uuid=?", (ru, project_uuid))
            self.db.execute("INSERT INTO booking (uuid, run_uuid, project_uuid, share, work_step, comment, t) "
                            "VALUES (?,?,?,?,?,?,?)", (new_uuid(), ru, project_uuid, share, work_step, comment, now))
            r = self.db.execute("SELECT program_path FROM run WHERE uuid=?", (ru,)).fetchone()
            if r and r[0]:
                self.db.execute("INSERT OR REPLACE INTO program_project VALUES (?,?,?)", (r[0], project_uuid, now))
        self.db.commit()

    def unbook(self, run_uuid, project_uuid=None) -> None:
        if project_uuid:
            self.db.execute("DELETE FROM booking WHERE run_uuid=? AND project_uuid=?", (run_uuid, project_uuid))
        else:
            self.db.execute("DELETE FROM booking WHERE run_uuid=?", (run_uuid,))
        self.db.commit()

    def suggest_project(self, program_path):
        """Projekt, auf das dieses Programm zuletzt gebucht wurde (Vorschlag beim Buchen)."""
        r = self.db.execute("SELECT project_uuid FROM program_project WHERE program_path=?", (program_path,)).fetchone()
        return r[0] if r else None

    def bookings(self, project_uuid):
        rows = self.db.execute("SELECT run_uuid, share, work_step, comment FROM booking WHERE project_uuid=?",
                               (project_uuid,))
        out = []
        for b in rows:
            r = self.db.execute("SELECT * FROM run WHERE uuid=?", (b["run_uuid"],)).fetchone()
            if r is None:
                continue
            d = self._run_row(r)
            s = b["share"]
            d.update(share=s, comment=b["comment"], work_step=b["work_step"] or "", kwh_booked=d["kwh"] * s, eur_booked=d["eur"] * s,
                     hours_booked=d["duration_s"] * s / 3600.0)
            out.append(d)
        return sorted(out, key=lambda d: d["start"])

    def project_report(self, project_uuid) -> dict:
        rows = self.bookings(project_uuid)
        return {
            "project": self.project(project_uuid),
            "runs": rows,
            "hours": sum(r["hours_booked"] for r in rows),
            "kwh": sum(r["kwh_booked"] for r in rows),
            "eur_energy": sum(r["eur_energy"] * r["share"] for r in rows),
            "eur_machine": sum(r["eur_machine"] * r["share"] for r in rows),
            "eur": sum(r["eur_booked"] for r in rows),
            "programs": sorted({r["program"] for r in rows if r["program"]}),
        }

    def export_csv(self, path, project_uuid=None, since=None, until=None) -> int:
        rows = self.bookings(project_uuid) if project_uuid else self.runs(since, until)
        cols = ["start", "end", "kind", "program", "program_path", "result", "duration_s", "pause_s", "kwh",
                "eur_energy", "eur_machine", "eur", "tools", "share", "work_step", "comment", "uuid"]
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(cols)
            for r in rows:
                vals = []
                for c in cols:
                    v = r.get(c, "")
                    if c in ("start", "end") and v:
                        v = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(v))
                    elif isinstance(v, float):
                        v = f"{v:.4f}".replace(".", ",")
                    elif isinstance(v, list):
                        v = " ".join(map(str, v))
                    vals.append(v)
                w.writerow(vals)
        return len(rows)
