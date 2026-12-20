"""Hintergrunddienst ``cyclo-mde`` und Konsolenwerkzeug ``pac-tool``.

Einbinden in die Maschinen-HAL (startet und endet mit LinuxCNC)::

    loadusr -W cyclo-mde      # die INI kommt aus INI_FILE_NAME, das LinuxCNC setzt

Einstellungen in der INI::

    [MDE]
    PORT = /dev/ttyUSB1          # eigener USB-RS485-Adapter nur für den PAC
    ADDRESS = 126                # PAC3100-Werkseinstellung
    BAUD = 19200
    PARITY = N
    STOPBITS = 2
    DB = mde.sqlite              # relativ zur INI; Vorgabe mde.sqlite
    SIM = 0                      # 1 = simulierter Zähler (Sim-Maschinen, Tests)
    PRICE_KWH = 0.30             # Anfangstarif, falls noch keiner in der Datenbank steht
    RATE_HOUR = 0                # Maschinenstundensatz (EUR/h), optional
    # REG_ENERGY_IMPORT = 801    # Registeroffsets überschreiben, falls nötig (Double, 4 Register)
    # REG_POWER = 49

HAL-Pins (Komponente ``cyclo-mde``): ``power-kw``, ``session-kwh``, ``session-eur``, ``meter-kwh``,
``comm-ok``, ``comm-errors``, ``run-kind`` (0 aus, 1 Leerlauf, 2 Hand/MDI, 3 Programm).

Der Dienst läuft im Userspace mit niedriger Priorität und greift nicht aufs Netz zu; fehlt der Zähler,
protokolliert er die Laufzeiten trotzdem (ohne kWh) und versucht es alle paar Sekunden neu.
"""

from __future__ import annotations

import argparse
import configparser
import json
import os
import signal
import sys
import time

from . import pac as pacmod
from .logger import Recorder
from .modbus import ModbusRtu, open_serial
from .store import Store

LIVE_EVERY = 5.0   # alle PAC-Werte so oft für die Übersicht in Cyclo schreiben (Sekunden)
KIND_NUM = {"off": 0, "gap": 0, "idle": 1, "manual": 2, "program": 3}
POLL = 1.0
RETRY_EVERY = 5.0


def read_ini(path):
    cfg = {}
    if path and os.path.exists(path):
        cp = configparser.ConfigParser(strict=False, interpolation=None, inline_comment_prefixes=("#", ";"))
        cp.optionxform = str
        try:
            cp.read(path, encoding="utf-8")
        except configparser.Error:
            pass
        if cp.has_section("MDE"):
            cfg = {k.upper(): v.strip() for k, v in cp.items("MDE")}
    return cfg


def live_path(db):
    """Datei mit den aktuellen PAC-Werten neben der Datenbank (mde.sqlite -> mde_live.json)."""
    return os.path.splitext(db)[0] + "_live.json"


def write_live(path, values: dict, t=None):
    """Atomar schreiben, damit Cyclo nie eine halbe Datei liest."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"t": t or time.time(), "values": {str(k): v for k, v in values.items()
                                                       if v == v}}, f)   # v == v: NaN weglassen
    os.replace(tmp, path)


def read_live(path):
    """(Zeit, {Offset: Wert}) oder (None, {}), wenn der Dienst noch nichts geschrieben hat."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d.get("t"), {int(k): v for k, v in d.get("values", {}).items()}
    except (OSError, ValueError):
        return None, {}


def db_path(cfg, ini):
    p = cfg.get("DB", "mde.sqlite")
    if not os.path.isabs(p):
        p = os.path.join(os.path.dirname(os.path.abspath(ini)) if ini else os.getcwd(), p)
    return p


def make_meter(cfg, port=None, sim=None):
    """PAC3100-Objekt aus den INI-Werten (oder simuliert)."""
    sim = cfg.get("SIM", "0") == "1" if sim is None else sim
    addr = int(cfg.get("ADDRESS", 126))
    if sim:
        p = pacmod.SimPort(addr=addr)
    else:
        p = open_serial(port or cfg.get("PORT", "/dev/ttyUSB1"), int(cfg.get("BAUD", 19200)),
                        cfg.get("PARITY", "N"), int(cfg.get("STOPBITS", 2)))
    instant = dict(pacmod.INSTANT)
    energy = dict(pacmod.ENERGY)
    if "REG_POWER" in cfg:
        instant["p_total"] = (int(cfg["REG_POWER"]), "W")
    for key, name in (("REG_ENERGY_IMPORT", "kwh_import"), ("REG_REACTIVE_IMPORT", "kvarh_import")):
        if key in cfg:
            energy[name] = (int(cfg[key]), "")
    div = float(cfg.get("ENERGY_DIV", pacmod.ENERGY_DIV))
    return pacmod.Pac3100(ModbusRtu(p, addr=addr), instant, energy, div)


class LcncState:
    """Maschinenzustand aus ``linuxcnc.stat`` für den Recorder."""

    def __init__(self):
        import linuxcnc

        self.lc = linuxcnc
        self.stat = linuxcnc.stat()
        self.modes = {linuxcnc.MODE_MANUAL: "manual", linuxcnc.MODE_AUTO: "auto", linuxcnc.MODE_MDI: "mdi"}
        self.interps = {linuxcnc.INTERP_IDLE: "idle", linuxcnc.INTERP_READING: "reading",
                        linuxcnc.INTERP_PAUSED: "paused", linuxcnc.INTERP_WAITING: "waiting"}

    def get(self):
        s = self.stat
        s.poll()
        error = False
        try:
            # Den Fehlerkanal liest Cyclo selbst (Meldungen würden sonst dort fehlen),
            # deshalb nur den Task-Zustand auswerten.
            error = s.state == self.lc.RCS_ERROR
        except Exception:
            pass
        spindle_on = False
        try:
            spindle_on = bool(s.spindle[0]["enabled"])
        except Exception:
            pass
        return {
            "estop": bool(s.task_state == self.lc.STATE_ESTOP),
            "machine_on": bool(s.task_state == self.lc.STATE_ON),
            "mode": self.modes.get(s.task_mode, "manual"),
            "interp": self.interps.get(s.interp_state, "idle"),
            "paused": bool(s.paused),
            "file": s.file or "",
            "line": max(s.motion_line, s.current_line),
            "tool": s.tool_in_spindle,
            "spindle_on": spindle_on,
            "error": error,
        }


def make_hal(name="cyclo-mde"):
    import hal

    c = hal.component(name)
    for p in ("power-kw", "session-kwh", "session-eur", "meter-kwh"):
        c.newpin(p, hal.HAL_FLOAT, hal.HAL_OUT)
    c.newpin("comm-ok", hal.HAL_BIT, hal.HAL_OUT)
    c.newpin("comm-errors", hal.HAL_S32, hal.HAL_OUT)
    c.newpin("run-kind", hal.HAL_S32, hal.HAL_OUT)
    c.ready()
    return c


def _lower_priority():
    try:
        os.nice(10)
    except OSError:
        pass


def reset_data(path, ask=input) -> int:
    if not os.path.exists(path):
        print(f"keine Datenbank: {path}")
        return 1
    t, _v = read_live(live_path(path))
    if t is not None and time.time() - t < 30:
        print("Der Dienst cyclo-mde läuft noch (LinuxCNC beenden und erneut versuchen).", file=sys.stderr)
        return 1
    st = Store(path)
    n = st.db.execute("SELECT COUNT(*) FROM run").fetchone()[0]
    print(f"{path}: {n} Laufzeiten, {len(st.projects())} Projekte, {len(st.tariffs())} Strompreise")
    if ask("Laufzeiten, Zählerstände und Buchungen löschen? Projekte und Strompreise bleiben. [j/N] ") \
            .strip().lower() not in ("j", "ja", "y", "yes"):
        print("abgebrochen")
        return 1
    print(f"Sicherung: {st.clear_measurements()}")
    st.close()
    try:
        os.remove(live_path(path))
    except OSError:
        pass
    print("Messdaten gelöscht.")
    return 0


def main_service(argv=None):
    ap = argparse.ArgumentParser(prog="cyclo-mde", description="MDE-Dienst: Energiezähler + Laufzeiten protokollieren")
    ap.add_argument("-i", "--ini", default=os.environ.get("INI_FILE_NAME", ""))
    ap.add_argument("--sim", action="store_true", help="simulierter Zähler")
    ap.add_argument("--no-hal", action="store_true")
    ap.add_argument("--reset-data", action="store_true",
                    help="Messdaten löschen (Zählerstände, Sitzungen, Laufzeiten, Buchungen); Projekte und "
                         "Strompreise bleiben, vorher Sicherungskopie. Nur bei beendetem LinuxCNC.")
    a = ap.parse_args(argv)
    cfg = read_ini(a.ini)
    if a.reset_data:
        return reset_data(db_path(cfg, a.ini))
    _lower_priority()
    comp = None if a.no_hal else make_hal()  # zuerst, damit loadusr -W nicht wartet
    dbfile = db_path(cfg, a.ini)
    store = Store(dbfile)
    livefile = live_path(dbfile)
    next_live = 0.0
    if not store.tariffs() and cfg.get("PRICE_KWH"):
        store.set_tariff(0, float(cfg["PRICE_KWH"].replace(",", ".")),
                         float(cfg.get("RATE_HOUR", "0").replace(",", ".")))
    version = ""
    try:
        from .. import __version__ as version  # type: ignore
    except Exception:
        pass
    rec = Recorder(store, ini=a.ini, version=str(version))
    try:
        state = LcncState()
    except Exception as e:  # ohne LinuxCNC (Test): alles als "aus" protokollieren
        print(f"cyclo-mde: kein LinuxCNC-Status: {e}", file=sys.stderr)
        state = None

    meter, errors, next_retry = None, 0, 0.0
    running = True

    def _stop(*_):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    reading = None
    while running:
        now = time.time()
        if meter is None and now >= next_retry:
            next_retry = now + RETRY_EVERY
            try:
                meter = make_meter(cfg, sim=a.sim or None)
            except Exception as e:
                print(f"cyclo-mde: Zähler nicht erreichbar: {e}", file=sys.stderr)
                errors += 1
        reading = None
        if meter is not None:
            try:
                reading = meter.read()
            except Exception:
                errors += 1
                try:
                    meter.bus.port.close()
                except Exception:
                    pass
                meter = None
        if meter is not None and reading is not None and now >= next_live:
            next_live = now + LIVE_EVERY
            try:
                write_live(livefile, meter.read_all(), now)
            except Exception:
                pass
        try:
            st = state.get() if state else {"estop": True}
        except Exception:
            st = {"estop": True}
        rec.step(now, st, reading)
        if comp is not None:
            comp["comm-ok"] = reading is not None
            comp["comm-errors"] = errors
            if reading is not None:
                comp["power-kw"] = reading.p_w / 1000.0
                comp["meter-kwh"] = reading.kwh_import
            kwh = rec.session_kwh()
            comp["session-kwh"] = kwh
            comp["session-eur"] = kwh * store.tariff_at(now)["eur_per_kwh"]
            comp["run-kind"] = KIND_NUM.get(rec.run["kind"] if rec.run else "off", 0)
        time.sleep(max(0.05, POLL - (time.time() - now)))
    rec.stop(time.time(), reading)
    store.close()


def dump_all(bus) -> dict:
    """Alle bekannten Register lesen; Fehler je Wert statt Abbruch."""
    from . import pacregs as R

    out = {"zeit": time.strftime("%Y-%m-%d %H:%M:%S"), "messwerte": {}, "energie": {}, "einstellungen": {},
           "geraet": {}}
    for off, (name, unit) in R.MEASURE.items():
        try:
            out["messwerte"][name] = {"offset": off, "wert": round(bus.read_float(off), 4), "einheit": unit}
        except Exception as e:
            out["messwerte"][name] = {"offset": off, "fehler": str(e)}
    for off, (name, unit) in R.ENERGY.items():
        try:
            out["energie"][name] = {"offset": off, "wert": round(bus.read_double(off), 1), "einheit": unit}
        except Exception as e:
            out["energie"][name] = {"offset": off, "fehler": str(e)}
    for off, (key, name, _u, _c, writable) in R.SETTINGS.items():
        try:
            raw = bus.read_ulong(off)
            out["einstellungen"][key] = {"offset": off, "name": name, "roh": raw, "wert": R.decode(off, raw),
                                         "schreibbar": writable}
        except Exception as e:
            out["einstellungen"][key] = {"offset": off, "name": name, "fehler": str(e)}
    try:
        regs = bus.read_registers(64001, 27)
        raw = b"".join(r.to_bytes(2, "big") for r in regs)
        out["geraet"] = {
            "hersteller_id": regs[0],
            "bestellnummer": raw[2:22].decode("ascii", "replace").strip(" \x00"),
            "seriennummer": raw[22:38].decode("ascii", "replace").strip(" \x00"),
            "hardware": regs[19],
            "firmware": f"{chr(raw[40]) if 32 <= raw[40] < 127 else raw[40]}{raw[41]}.{raw[42]}.{raw[43]}",
        }
    except Exception as e:
        out["geraet"] = {"fehler": str(e)}
    return out


def _print_dump(d):
    print("== Gerät")
    for k, v in d["geraet"].items():
        print(f"  {k:16s} {v}")
    print("== Messwerte")
    for name, v in d["messwerte"].items():
        val = f"{v['wert']:12.3f} {v['einheit']}" if "wert" in v else f"-- {v['fehler']}"
        print(f"  {v['offset']:5d}  {name:36s} {val}")
    print("== Energiezähler")
    for name, v in d["energie"].items():
        val = f"{v['wert'] / 1000:12.3f} k{v['einheit']}" if "wert" in v else f"-- {v['fehler']}"
        print(f"  {v['offset']:5d}  {name:36s} {val}")
    print("== Einstellungen (Schlüssel für 'pac-tool set')")
    for key, v in d["einstellungen"].items():
        val = v.get("wert", "-- " + v.get("fehler", ""))
        ro = "  (nur lesen)" if v.get("schreibbar") is False else ""
        print(f"  {v['offset']:5d}  {key:18s} {v['name']:42s} {val}{ro}")


def reset_pac(bus, what, confirm=True, ask=input) -> int:
    from . import pacregs as R

    text = {"energie": "alle Energiezähler", "minmax": "Maximal- und Minimalwerte",
            "alles": "alle Energiezähler sowie Maximal- und Minimalwerte"}[what]
    try:
        before = bus.read_double(801) / 1000
        print(f"Wirkenergie jetzt: {before:.3f} kWh")
    except Exception:
        pass
    if confirm and ask(f"{text} am PAC auf 0 setzen? Das lässt sich nicht rückgängig machen. [j/N] ") \
            .strip().lower() not in ("j", "ja", "y", "yes"):
        print("abgebrochen")
        return 1
    for off, val in R.RESETS[what]:
        bus.write_register(off, val)
    if what in ("energie", "alles"):
        time.sleep(0.5)
        try:
            print(f"Wirkenergie danach: {bus.read_double(801) / 1000:.3f} kWh")
        except Exception as e:
            print(f"Zurücklesen fehlgeschlagen: {e}")
    print("erledigt")
    return 0


def set_setting(bus, key, value, confirm=True, backup_dir=None, ask=input) -> int:
    """Eine Einstellung schreiben: vorher alle Einstellungen sichern, danach zurücklesen."""
    from . import pacregs as R

    if key not in R.BY_KEY:
        print(f"Unbekannter Schlüssel {key!r}. Mögliche: {', '.join(R.BY_KEY)}", file=sys.stderr)
        return 2
    off = R.BY_KEY[key]
    try:
        new = R.encode(off, value)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    old = bus.read_ulong(off)
    if off == 50025:
        kwh, kvarh = new
        new = ((old >> 16) if kvarh is None else kvarh) << 16 | kwh
    print(f"{R.SETTINGS[off][1]}: {R.decode(off, old)}  ->  {R.decode(off, new)}")
    if new == old:
        print("unverändert")
        return 0
    if key in R.COMM_KEYS:
        print("Achtung: Danach antwortet der PAC nur noch mit den neuen Verbindungswerten "
              "(INI [MDE] und --address/--baud anpassen).")
    if confirm and ask("Schreiben? [j/N] ").strip().lower() not in ("j", "ja", "y", "yes"):
        print("abgebrochen")
        return 1
    bdir = backup_dir or os.path.expanduser("~/pac_sicherung")
    os.makedirs(bdir, exist_ok=True)
    path = os.path.join(bdir, time.strftime("pac_%Y-%m-%d_%H%M%S.json"))
    with open(path, "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in dump_all(bus)["einstellungen"].items()}, f, indent=1, ensure_ascii=False)
    print(f"Sicherung: {path}")
    bus.write_ulong(off, new)
    if key in R.COMM_KEYS:
        print("geschrieben")
        return 0
    back = bus.read_ulong(off)
    print(f"zurückgelesen: {R.decode(off, back)}")
    return 0 if back == new else 1


def main_tool(argv=None):
    ap = argparse.ArgumentParser(prog="pac-tool", description="SENTRON PAC3100 über Modbus RTU testen")
    ap.add_argument("--ini", default="")
    ap.add_argument("--port")
    ap.add_argument("--address", type=int)
    ap.add_argument("--baud", type=int)
    ap.add_argument("--sim", action="store_true", help="simulierter Zähler")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("show", help="alle Messwerte und Zählerstände anzeigen (Vorgabe)")
    w = sub.add_parser("watch", help="Leistung und Zählerstand fortlaufend anzeigen")
    w.add_argument("-n", type=float, default=1.0)
    sc = sub.add_parser("scan", help="Register als Float anzeigen (zum Vergleichen mit der Anzeige am PAC)")
    sc.add_argument("start", type=int)
    sc.add_argument("count", type=int, nargs="?", default=20)
    sc.add_argument("--double", action="store_true", help="als 64-Bit-Double (4 Register) lesen, z. B. Energiezähler")
    d = sub.add_parser("dump", help="alle Messwerte, Zähler, Einstellungen und Geräteinfo anzeigen")
    d.add_argument("--json", help="zusätzlich als JSON-Datei sichern")
    rs = sub.add_parser("reset", help="Zähler am PAC zurücksetzen: energie, minmax oder alles")
    rs.add_argument("what", choices=["energie", "minmax", "alles"])
    rs.add_argument("--yes", action="store_true", help="ohne Rückfrage")
    st = sub.add_parser("set", help="Einstellung ändern, z. B. set energiezaehlung Bezug (Schlüssel siehe dump)")
    st.add_argument("key")
    st.add_argument("value")
    st.add_argument("--yes", action="store_true", help="ohne Rückfrage")
    a = ap.parse_args(argv)
    cfg = read_ini(a.ini)
    if a.address:
        cfg["ADDRESS"] = str(a.address)
    if a.baud:
        cfg["BAUD"] = str(a.baud)
    m = make_meter(cfg, port=a.port, sim=a.sim or None)
    cmd = a.cmd or "show"
    if cmd == "show":
        r = m.read(full=True)
        for k, v in r.extra.items():
            print(f"{k:14s} {v:12.3f} {pacmod.INSTANT[k][1]}" if isinstance(v, float) else f"{k:14s} -- {v}")
        print(f"{'Leistung':14s} {r.p_w:12.1f} W")
        try:
            wmode, bmode = m.energy_mode()
        except Exception:
            wmode = bmode = "?"
        print(f"{'Wirkenergie':14s} {r.kwh_import:12.3f} kWh   ({wmode})")
        print(f"{'Blindenergie':14s} {r.kvarh_import:12.3f} kvarh ({bmode})")
        if wmode != "Bezug":
            print("Hinweis: Für die Stromkosten am PAC EINSTELLUNGEN > ENERGIEZÄHLER > WIRKENERGIE = BEZUG wählen.")
    elif cmd == "watch":
        try:
            while True:
                r = m.read()
                print(f"{time.strftime('%H:%M:%S')}  {r.p_w:9.1f} W  {r.kwh_import:12.3f} kWh", flush=True)
                time.sleep(a.n)
        except KeyboardInterrupt:
            pass
    elif cmd == "dump":
        data = dump_all(m.bus)
        _print_dump(data)
        if a.json:
            with open(a.json, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1, ensure_ascii=False)
            print(f"gesichert: {a.json}")
    elif cmd == "reset":
        return reset_pac(m.bus, a.what, confirm=not a.yes)
    elif cmd == "set":
        return set_setting(m.bus, a.key, a.value, confirm=not a.yes)
    elif cmd == "scan":
        step = 4 if a.double else 2
        read = m.bus.read_double if a.double else m.bus.read_float
        for off in range(a.start, a.start + step * a.count, step):
            try:
                print(f"{off:5d}  {read(off):16.4f}")
            except Exception as e:
                print(f"{off:5d}  -- {e}")
    return 0
