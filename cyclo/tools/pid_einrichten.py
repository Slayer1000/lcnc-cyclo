#!/usr/bin/env python3
"""PID einer Servoachse automatisch einstellen (LCNC-Cyclo).

Gedacht für Achsen mit Drehzahl-Sollwert (±10 V an einem Servoverstärker im
Drehzahlmodus) und Lageregelung über die LinuxCNC-Komponente ``pid`` – z. B. die
B-Achse der Mikron (Harmonic Drive FHA-40 am HA-220). Das Programm arbeitet nur
mit den Pins ``pid.<name>.*``; ob Sollwert und Geber über Mesa 7i77 oder über
EtherCAT (EL4132/EL5101) laufen, spielt keine Rolle.

Ablauf (an der laufenden Maschine, LinuxCNC an, Achse referenziert):

1. Ausgangsmessung mit den Werten aus der INI.
2. Strecke vermessen: Fahrten mit 30/60/100 % Geschwindigkeit. Daraus
   Geschwindigkeits-Vorsteuerung FF1, Beschleunigungs-Vorsteuerung FF2 und
   Nullpunkt-Versatz BIAS (Ausgleichsrechnung).
3. P schrittweise erhöhen, bis die Achse schlecht gedämpft wird, dann mit
   Sicherheitsabstand (60 %) zurück.
4. I und D aus einer kleinen Auswahl testen, das Beste behalten.
5. FF1/FF2 fein nachstellen, Schlussvergleich alt/neu, auf Wunsch in die INI.

Jede Einstellung wird erst im Stillstand geprüft (schwingt die Achse? -> sofort
alte Werte zurück) und dann mit einer kurzen Prüffahrt (±Weg hin und her plus
kleiner Schritt) bewertet. Während der Einrichtung überwacht eine zusätzliche
HAL-Schaltung den Schleppfehler in Echtzeit (``abs`` + ``wcomp`` auf
``joint.N.amp-fault-in``): wird die Grenze überschritten, schaltet LinuxCNC die
Maschine ab.

Ohne Maschine ausprobieren: ``pid_einrichten.py --sim`` (eingebautes Modell).

Aufruf an der Maschine (in einem zweiten Terminal, LinuxCNC läuft):

    . ~/lcnc-cyclo/scripts/rip-environment
    python3 ~/lcnc-cyclo/cyclo/tools/pid_einrichten.py --ini <pfad>/Mikron.ini

oder mit dem Startbefehl ``cyclo-pid-einrichten --ini <pfad>/Mikron.ini``.
"""

from __future__ import annotations

import argparse
import configparser
import datetime as _dt
import math
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time

# INI-Schlüssel -> HAL-Pin der pid-Komponente
PIN_NAMEN = {
    "P": "Pgain", "I": "Igain", "D": "Dgain",
    "FF0": "FF0", "FF1": "FF1", "FF2": "FF2",
    "BIAS": "bias", "DEADBAND": "deadband", "MAX_OUTPUT": "maxoutput",
}
GEAENDERT = ("P", "I", "D", "FF1", "FF2", "BIAS")


class Abbruch(Exception):
    """Einrichtung abbrechen (Sicherheit oder Bediener)."""


# ---------------------------------------------------------------------------
# kleine Mathematik ohne numpy
# ---------------------------------------------------------------------------

def mittel(xs):
    return sum(xs) / len(xs) if xs else 0.0


def rms(xs):
    return math.sqrt(sum(x * x for x in xs) / len(xs)) if xs else 0.0


def glaetten(xs, n):
    """Gleitender Mittelwert über 2n+1 Werte (Ränder kürzer)."""
    if n <= 0 or not xs:
        return list(xs)
    summe = [0.0]
    for x in xs:
        summe.append(summe[-1] + x)
    out = []
    for i in range(len(xs)):
        a, b = max(0, i - n), min(len(xs), i + n + 1)
        out.append((summe[b] - summe[a]) / (b - a))
    return out


def ableitung(xs, dt):
    if len(xs) < 3:
        return [0.0] * len(xs)
    d = [(xs[i + 1] - xs[i - 1]) / (2 * dt) for i in range(1, len(xs) - 1)]
    return [d[0]] + d + [d[-1]]


def ausgleich(zeilen, y):
    """Kleinste Quadrate: zeilen (Liste von Vektoren) * p = y. Gibt p zurück."""
    n = len(zeilen[0])
    a = [[0.0] * n for _ in range(n)]
    b = [0.0] * n
    for z, yy in zip(zeilen, y):
        for i in range(n):
            b[i] += z[i] * yy
            for j in range(n):
                a[i][j] += z[i] * z[j]
    for i in range(n):  # Tikhonov-Hauch gegen singuläre Matrix
        a[i][i] += 1e-12 * (1 + a[i][i])
    # Gauß mit Pivot
    for k in range(n):
        p = max(range(k, n), key=lambda r: abs(a[r][k]))
        a[k], a[p] = a[p], a[k]
        b[k], b[p] = b[p], b[k]
        for r in range(k + 1, n):
            f = a[r][k] / a[k][k]
            for c in range(k, n):
                a[r][c] -= f * a[k][c]
            b[r] -= f * b[k]
    x = [0.0] * n
    for k in reversed(range(n)):
        x[k] = (b[k] - sum(a[k][c] * x[c] for c in range(k + 1, n))) / a[k][k]
    return x


# ---------------------------------------------------------------------------
# Messung und Bewertung
# ---------------------------------------------------------------------------

class Messung:
    """Aufgezeichnete Werte je Servotakt."""

    def __init__(self, dt, cmd, fb, out, err):
        self.dt, self.cmd, self.fb, self.out, self.err = dt, cmd, fb, out, err

    def __len__(self):
        return len(self.cmd)


def zaehle_wechsel(werte, tol):
    """Vorzeichenwechsel mit Hysterese ±tol (Rauschen innerhalb tol zählt nicht)."""
    n, letzte = 0, 0
    for v in werte:
        s = 1 if v > tol else (-1 if v < -tol else 0)
        if s and letzte and s != letzte:
            n += 1
        if s:
            letzte = s
    return n


def kennwerte(m: Messung, tol: float, vmax: float):
    """Bewertet eine Prüffahrt. Alle Fehler in Achseinheiten (Grad)."""
    dt = m.dt
    v = ableitung(glaetten(m.cmd, 1), dt)
    faehrt = [abs(x) > 0.02 * vmax for x in v]
    # Bewegung um 5 ms nach hinten verlängern (Rest der Bremsrampe)
    nach = int(0.005 / dt)
    bew = list(faehrt)
    for i, f in enumerate(faehrt):
        if f:
            for j in range(i, min(len(bew), i + nach + 1)):
                bew[j] = True
    err_fahrt = [e for e, b in zip(m.err, bew) if b]

    # Stillstandsabschnitte nach jeder Bewegung
    abschnitte, i = [], 0
    while i < len(bew):
        if i > 0 and bew[i - 1] and not bew[i]:
            j = i
            while j < len(bew) and not bew[j]:
                j += 1
            abschnitte.append((i, j))
            i = j
        else:
            i += 1

    einschwing, ueber, wechsel, stand, unruhe = [], [], 0, [], []
    for a, b in abschnitte:
        e = m.err[a:b]
        if not e:
            continue
        # Einschwingzeit: ab wann bleibt |e| im Band ±2 tol (Geberrauschen zählt nicht)
        k = len(e)
        while k > 0 and abs(e[k - 1]) < 2 * tol:
            k -= 1
        einschwing.append(k * dt)
        # Überschwinger: Fehler mit anderem Vorzeichen als beim Anhalten
        s0 = m.err[a - 1] if a > 0 else 0.0
        if s0 > 0:
            ueber.append(max(0.0, -min(e)))
        elif s0 < 0:
            ueber.append(max(0.0, max(e)))
        wechsel = max(wechsel, zaehle_wechsel(e, tol))
        stand.extend(e[int(0.05 / dt):])  # ab 50 ms nach dem Halt
        o = m.out[a + int(0.05 / dt):b]
        unruhe.extend(o[i + 1] - o[i] for i in range(len(o) - 1))  # Zittern des Sollwerts

    return {
        "rms_fahrt": rms(err_fahrt),
        "max_fahrt": max((abs(e) for e in err_fahrt), default=0.0),
        "einschwing": mittel(einschwing),
        "ueberschwing": max(ueber, default=0.0),
        "rms_stand": rms(stand),
        "unruhe": rms(unruhe),
        "wechsel": wechsel,
        "max_ausgang": max((abs(o) for o in m.out), default=0.0),
    }


def ruhe_schwingt(m: Messung, tol: float):
    """Stillstandsprüfung: schwingt die Achse bei neuen Werten?"""
    if len(m) == 0:
        return False, 0.0
    spitze = max(m.err) - min(m.err)
    w = zaehle_wechsel([e - mittel(m.err) for e in m.err], tol)
    dauer = len(m) * m.dt
    return (spitze > 4 * tol and w / dauer >= 6.0), spitze


GEWICHTE = {"rms_fahrt": 1.0, "max_fahrt": 1.0, "einschwing": 1.0,
            "ueberschwing": 1.0, "rms_stand": 0.5, "unruhe": 0.5}
BOEDEN = {"einschwing": 0.01, "unruhe": 0.01}  # s bzw. Ausgangseinheiten (V); sonst tol


def guete(k, ref, tol):
    """Note: 100 = Ausgangszustand, kleiner ist besser."""
    summe = 0.0
    for name, w in GEWICHTE.items():
        boden = BOEDEN.get(name, tol)
        summe += w * max(k[name], boden * 0.25) / max(ref[name], boden)
    return 100.0 * summe / sum(GEWICHTE.values())


def schlecht_gedaempft(k, tol):
    return k["wechsel"] >= 4 or k["ueberschwing"] > 3 * tol


# ---------------------------------------------------------------------------
# Bahnplanung (nur für die Simulation) und Simulationsmodell
# ---------------------------------------------------------------------------

def trapez(start, weg, v, a, dt):
    """Sollwerte einer Trapez-Fahrt, je Servotakt."""
    s = abs(weg)
    if s < 1e-12:
        return []
    richt = 1.0 if weg > 0 else -1.0
    if v * v / a > s:  # Dreieck
        v = math.sqrt(s * a)
    ta = v / a
    tc = (s - v * ta) / v
    tg = 2 * ta + tc
    punkte, t = [], dt
    while t < tg + dt:
        tt = min(t, tg)
        if tt < ta:
            p = 0.5 * a * tt * tt
        elif tt < ta + tc:
            p = 0.5 * a * ta * ta + v * (tt - ta)
        else:
            r = tg - tt
            p = s - 0.5 * a * r * r
        punkte.append(start + richt * p)
        t += dt
    return punkte


class SimAchse:
    """Modell: Drehzahlregler (2. Ordnung) + Totzeit + Versatz, Geber gerastert,
    Lageregler wie die LinuxCNC-Komponente pid."""

    def __init__(self, ini_werte, vmax, amax, dt=0.001, seed=1, k_v=4.0, f_n=35.0, zeta=0.55,
                 versatz=0.06, reibung=0.04, totzeit=2):
        self.dt, self.vmax, self.amax = dt, vmax, amax
        self.werte = dict(ini_werte)
        self.k_v = k_v                  # (°/s) je Volt
        self.wn = 2 * math.pi * f_n     # Drehzahlregelkreis des Verstärkers
        self.zeta = zeta
        self.versatz = versatz          # Volt Nullpunktfehler des Verstärkers
        self.reibung = reibung          # Volt Losbrechen
        self.totzeit = totzeit          # Servotakte
        self.aufloesung = 1.0 / 1666.667
        self.rnd = random.Random(seed)
        self.pos = 0.0
        self.vel = 0.0
        self.acc = 0.0
        self.cmd = 0.0
        self._puffer = [0.0] * (self.totzeit + 1)
        self._ei = 0.0
        self._prev_cmd = 0.0
        self._prev_fb = 0.0
        self._prev_cmdv = 0.0
        self._limit = 0
        self.ausgeloest = False

    # -- Schnittstelle wie LinuxCNCAchse
    def werte_lesen(self):
        return dict(self.werte)

    def werte_setzen(self, w):
        self.werte.update(w)

    def wache(self, grenze):
        self.wachgrenze = grenze

    def sicher_merken(self, w):
        pass

    def _schritt(self, cmd):
        w, dt = self.werte, self.dt
        fb = round(self.pos / self.aufloesung) * self.aufloesung
        e = self._prev_cmd - fb
        db = w.get("DEADBAND", 0.0)
        e = e - db if e > db else (e + db if e < -db else 0.0)
        if e * self._limit <= 0:
            self._ei += e * dt
        cmdv = (cmd - self._prev_cmd) / dt
        fbv = (fb - self._prev_fb) / dt
        cmda = (cmdv - self._prev_cmdv) / dt
        out = (w.get("BIAS", 0) + w["P"] * e + w["I"] * self._ei
               + w["D"] * (cmdv - fbv) + w.get("FF0", 0) * cmd
               + w["FF1"] * cmdv + w["FF2"] * cmda)
        mx = w.get("MAX_OUTPUT", 0) or 1e9
        self._limit = 1 if out > mx else (-1 if out < -mx else 0)
        out = max(-mx, min(mx, out))
        self._prev_cmd, self._prev_fb, self._prev_cmdv = cmd, fb, cmdv
        # Strecke
        self._puffer.append(out)
        u = self._puffer.pop(0) + self.versatz
        if abs(self.vel) < 1e-3 and abs(u) < self.reibung:
            u = 0.0
        else:
            u -= self.reibung * (1 if (self.vel or u) > 0 else -1)
        ziel = self.k_v * u
        self.acc += dt * (self.wn ** 2 * (ziel - self.vel) - 2 * self.zeta * self.wn * self.acc)
        self.vel += dt * self.acc
        self.vel = max(-1e4, min(1e4, self.vel))
        self.pos += dt * self.vel + self.rnd.gauss(0, 2e-6)
        if abs(e) > getattr(self, "wachgrenze", 1e9):
            self.ausgeloest = True
        return fb, out, e

    def fahren(self, ablauf):
        cmd_l, fb_l, out_l, err_l = [], [], [], []
        for art, wert, *rest in ablauf:
            if art == "fahr":
                v = rest[0] if rest else self.vmax
                ziele = trapez(self.cmd, wert, v, self.amax, self.dt)
            else:
                ziele = [self.cmd] * int(round(wert / self.dt))
            for c in ziele:
                self.cmd = c
                fb, out, e = self._schritt(c)
                cmd_l.append(c)
                fb_l.append(fb)
                out_l.append(out)
                err_l.append(e)
                if self.ausgeloest:
                    # wie die Live-Wache an der Maschine: anhalten, Achse beruhigt sich
                    self.ausgeloest = False
                    self.pos, self.vel, self.acc = self.cmd, 0.0, 0.0
                    self._ei = 0.0
                    self._puffer = [0.0] * (self.totzeit + 1)
                    raise Abbruch("Schleppfehler über der Überwachungsgrenze – Fahrt abgebrochen")
        return Messung(self.dt, cmd_l, fb_l, out_l, err_l)

    def aufraeumen(self):
        pass


# ---------------------------------------------------------------------------
# Anbindung an die laufende LinuxCNC-Maschine
# ---------------------------------------------------------------------------

def halcmd(*args, pruefen=True):
    r = subprocess.run(["halcmd", *args], capture_output=True, text=True)
    if pruefen and r.returncode != 0:
        raise Abbruch("halcmd %s: %s" % (" ".join(args), (r.stderr or r.stdout).strip()))
    return r.stdout


def hal_werte_setzen(pid, w, pruefen=True):
    for k, v in w.items():
        halcmd("setp", "%s.%s" % (pid, PIN_NAMEN[k]), repr(float(v)), pruefen=pruefen)


def signal_von(pin):
    """Name des Signals an einem Pin oder None."""
    for zeile in halcmd("-s", "show", "pin", pin).splitlines():
        teile = zeile.split()
        if pin in teile:
            i = teile.index(pin)
            if len(teile) > i + 2 and teile[i + 1] in ("<==", "==>", "<=>"):
                return teile[i + 2]
    return None


class LinuxCNCAchse:
    """Misst über sampler/halsampler, fährt über MDI, setzt Werte mit halcmd setp."""

    def __init__(self, pid, joint, achse, wachgrenze, dt):
        import linuxcnc  # nur an der Maschine nötig
        self.lc = linuxcnc
        self.s = linuxcnc.stat()
        self.c = linuxcnc.command()
        self.pid, self.joint, self.achse, self.dt = pid, joint, achse, dt
        self._lauf = None
        self._daten = []
        self._lock = threading.Lock()
        self._aufnahme = False
        self._live_grenze = wachgrenze
        self._live_ausgeloest = False
        self._sicher = None
        self._netze = []
        self._wache_an = False
        self._g91_vorher = False
        self._feed_vorher = 1.0
        self.vorpruefen()
        try:
            self._sampler_laden()
            self._wache_laden(wachgrenze)
        except BaseException:
            self.aufraeumen()
            raise

    # -- Vorbedingungen
    def vorpruefen(self):
        s = self.s
        s.poll()
        if s.estop or s.task_state != self.lc.STATE_ON:
            raise Abbruch("Maschine ist nicht eingeschaltet (Not-Aus lösen, Maschine EIN).")
        if not s.joint[self.joint]["homed"]:
            raise Abbruch("Achse %s ist nicht referenziert." % self.achse)
        if s.interp_state != self.lc.INTERP_IDLE:
            raise Abbruch("Es läuft noch ein Programm.")
        if "%s.Pgain" % self.pid not in halcmd("-s", "show", "pin", "%s.Pgain" % self.pid):
            raise Abbruch("PID-Pins %s.* nicht gefunden." % self.pid)
        typ = halcmd("-s", "getp", "motion.switchkins-type", pruefen=False).strip()
        try:
            typ_wert = float(typ)
        except ValueError:
            typ_wert = 0.0  # Pin fehlt: keine umschaltbare Kinematik
        if typ_wert != 0.0:
            raise Abbruch("Kinematik ist umgeschaltet (TCP, motion.switchkins-type=%s). Für die "
                          "Einrichtung muss die Achse allein fahren – bitte vorher M429 (TCP aus)." % typ)
        self._g91_vorher = 910 in s.gcodes
        self._feed_vorher = s.feedrate

    # -- Aufzeichnung
    def _sampler_laden(self):
        if "sampler" in halcmd("-s", "show", "comp", pruefen=False).split():
            raise Abbruch("Die HAL-Komponente sampler ist schon geladen (z. B. von Halscope-Aufnahmen "
                          "eines anderen Programms). Bitte LinuxCNC neu starten.")
        tiefe = int(4.0 / self.dt)
        halcmd("loadrt", "sampler", "cfg=ffff", "depth=%d" % tiefe)
        halcmd("setp", "sampler.0.enable", "0")
        halcmd("addf", "sampler.0", "servo-thread")
        for nr, pin in enumerate(("command", "feedback", "output", "error")):
            voll = "%s.%s" % (self.pid, pin)
            sig = signal_von(voll)
            if sig is None:
                sig = "pidtune-%s" % pin
                halcmd("net", sig, voll)
            halcmd("net", sig, "sampler.0.pin.%d" % nr)
            self._netze.append("sampler.0.pin.%d" % nr)
        self._lauf = subprocess.Popen(["halsampler", "-c", "0"], stdout=subprocess.PIPE,
                                      text=True, bufsize=1)
        threading.Thread(target=self._lesen, daemon=True).start()

    def _lesen(self):
        for zeile in self._lauf.stdout:
            teile = zeile.split()
            if len(teile) != 4:
                continue  # "overrun"
            try:
                werte = [float(t) for t in teile]
            except ValueError:
                continue
            with self._lock:
                if self._aufnahme:
                    self._daten.append(werte)
            g = self._live_grenze
            if g is not None and not self._live_ausgeloest and abs(werte[3]) > g:
                self._live_ausgeloest = True
                self._notbremse()

    def _notbremse(self):
        """Läuft im Lesethread: Bewegung stoppen, sichere Werte zurück."""
        try:
            self.lc.command().abort()  # eigenes Objekt: läuft im Lesethread
        except Exception:
            pass
        if self._sicher:
            hal_werte_setzen(self.pid, self._sicher, pruefen=False)

    # -- Echtzeit-Wache: |error| > Grenze -> amp-fault -> Maschine AUS
    def _wache_laden(self, grenze):
        pin = "joint.%d.amp-fault-in" % self.joint
        if signal_von(pin) is not None:
            print("  Hinweis: %s ist schon belegt – keine zusätzliche Echtzeit-Wache, "
                  "es wirkt nur FERROR aus der INI." % pin)
            return
        ok = subprocess.run(["halcmd", "loadrt", "abs", "names=pidtune-abs"],
                            capture_output=True).returncode == 0
        ok = ok and subprocess.run(["halcmd", "loadrt", "wcomp", "names=pidtune-wcomp"],
                                   capture_output=True).returncode == 0
        if not ok:
            print("  Hinweis: abs/wcomp sind in der HAL schon geladen – keine zusätzliche "
                  "Echtzeit-Wache, es wirkt nur FERROR aus der INI.")
            return
        halcmd("addf", "pidtune-abs", "servo-thread")
        halcmd("addf", "pidtune-wcomp", "servo-thread")
        sig = signal_von("%s.error" % self.pid) or "pidtune-error"
        halcmd("net", sig, "pidtune-abs.in")
        halcmd("net", "pidtune-abserr", "pidtune-abs.out", "pidtune-wcomp.in")
        halcmd("setp", "pidtune-wcomp.max", "1e9")
        self.wache(grenze)
        halcmd("net", "pidtune-fault", "pidtune-wcomp.out", pin)
        self._wache_an = True

    def wache(self, grenze):
        """Grenze der Echtzeit-Wache und der Live-Überwachung setzen."""
        self._live_grenze = grenze
        # Echtzeit-Wache doppelt so weit: zuerst bremst die Live-Wache sanft (Abbruch +
        # sichere Werte), die Echtzeit-Wache schaltet nur ab, wenn das nicht reicht.
        subprocess.run(["halcmd", "setp", "pidtune-wcomp.min", repr(2.0 * float(grenze))],
                       capture_output=True)

    # -- Werte
    def werte_lesen(self):
        w = {}
        for k, pin in PIN_NAMEN.items():
            w[k] = float(halcmd("-s", "getp", "%s.%s" % (self.pid, pin)).strip())
        return w

    def werte_setzen(self, w):
        hal_werte_setzen(self.pid, w)

    def sicher_merken(self, w):
        self._sicher = dict(w)

    # -- Fahren
    def _mdi(self, text):
        self.s.poll()
        if self.s.task_mode != self.lc.MODE_MDI:
            self.c.mode(self.lc.MODE_MDI)
            self.c.wait_complete()
        self.c.mdi(text)
        if self.c.wait_complete(60) == -1:
            raise Abbruch("Zeitüberschreitung bei MDI '%s'" % text)
        self.s.poll()
        if self.s.task_state != self.lc.STATE_ON:
            raise Abbruch("Maschine wurde ausgeschaltet (Not-Aus, Schleppfehler oder Wache).")

    def fahren(self, ablauf):
        self.c.feedrate(1.0)
        with self._lock:
            self._daten = []
            self._aufnahme = True
        halcmd("setp", "sampler.0.enable", "1")
        try:
            for art, wert, *rest in ablauf:
                if self._live_ausgeloest:
                    break
                if art == "fahr":
                    f = 60.0 * rest[0]
                    self._mdi("G91 G94 G1 %s%.5f F%.3f" % (self.achse, wert, f))
                    # warten, bis Bewegung wirklich zu Ende ist
                    while True:
                        self.s.poll()
                        if self.s.inpos and self.s.interp_state == self.lc.INTERP_IDLE:
                            break
                        time.sleep(0.01)
                else:
                    time.sleep(wert)
        finally:
            halcmd("setp", "sampler.0.enable", "0")
            time.sleep(0.3)  # FIFO leeren
            with self._lock:
                self._aufnahme = False
                d = self._daten
                self._daten = []
        if self._live_ausgeloest:
            self._live_ausgeloest = False
            raise Abbruch("Schleppfehler über der Überwachungsgrenze – Fahrt abgebrochen, "
                          "letzte sichere Werte wieder gesetzt.")
        self.s.poll()
        if self.s.task_state != self.lc.STATE_ON:
            raise Abbruch("Maschine wurde ausgeschaltet (Not-Aus, Schleppfehler oder Wache).")
        return Messung(self.dt, [x[0] for x in d], [x[1] for x in d],
                       [x[2] for x in d], [x[3] for x in d])

    def aufraeumen(self):
        try:
            self.s.poll()
            if not self._g91_vorher and self.s.task_state == self.lc.STATE_ON:
                try:
                    self._mdi("G90")
                except Exception:
                    pass
            self.c.feedrate(self._feed_vorher)
            self.c.mode(self.lc.MODE_MANUAL)
        except Exception:
            pass
        if self._lauf:
            self._lauf.terminate()
            self._lauf.wait(2)
        for p in self._netze:
            halcmd("unlinkp", p, pruefen=False)
        halcmd("delf", "sampler.0", "servo-thread", pruefen=False)
        halcmd("unloadrt", "sampler", pruefen=False)
        if self._wache_an:
            halcmd("unlinkp", "joint.%d.amp-fault-in" % self.joint, pruefen=False)
            halcmd("unlinkp", "pidtune-abs.in", pruefen=False)
            halcmd("delsig", "pidtune-fault", pruefen=False)
            halcmd("delsig", "pidtune-abserr", pruefen=False)
            halcmd("delf", "pidtune-abs", "servo-thread", pruefen=False)
            halcmd("delf", "pidtune-wcomp", "servo-thread", pruefen=False)
            halcmd("unloadrt", "abs", pruefen=False)
            halcmd("unloadrt", "wcomp", pruefen=False)
        for sig in ("pidtune-command", "pidtune-feedback", "pidtune-output", "pidtune-error"):
            halcmd("delsig", sig, pruefen=False)


# ---------------------------------------------------------------------------
# Optimierung
# ---------------------------------------------------------------------------

class Einrichter:
    def __init__(self, achse, cfg, ausgabe=print):
        self.a = achse
        self.cfg = cfg
        self.say = ausgabe
        self.tol = cfg.toleranz
        self.vmax = cfg.vmax
        self.weg = cfg.weg
        self.ref = None
        self.protokoll = []
        self.sicher = None
        self.max_fahrt_sicher = None

    # -- Prüfabläufe (Wege relativ, enden wieder am Start)
    def pruefablauf(self):
        w, v = self.weg, self.vmax * self.cfg.v_anteil
        s = min(0.05, w / 10)
        return [("warte", 0.2), ("fahr", w, v), ("warte", 0.5), ("fahr", -w, v), ("warte", 0.5),
                ("fahr", s, v), ("warte", 0.4), ("fahr", -s, v), ("warte", 0.4)]

    def messablauf(self):
        ab = [("warte", 0.2)]
        for anteil in (0.3, 0.6, 1.0):
            v = self.vmax * anteil * self.cfg.v_anteil
            ab += [("fahr", self.weg, v), ("warte", 0.3), ("fahr", -self.weg, v), ("warte", 0.3)]
        return ab

    # -- eine Einstellung testen
    def testen(self, werte, text):
        """Werte setzen, Stillstand prüfen, Prüffahrt. Gibt (note, kennwerte) oder (None, grund)."""
        self.a.werte_setzen(werte)
        try:
            ruhe = self.a.fahren([("warte", self.cfg.ruhezeit)])
            schwingt, spitze = ruhe_schwingt(ruhe, self.tol)
            if schwingt:
                self.a.werte_setzen(self.sicher)
                self._log(text, None, "schwingt im Stillstand (%.4f° Spitze-Spitze)" % spitze)
                return None, "schwingt"
            k = kennwerte(self.a.fahren(self.pruefablauf()), self.tol, self.vmax)
        except Abbruch as e:
            self.a.werte_setzen(self.sicher)
            self._log(text, None, str(e))
            if "ausgeschaltet" in str(e):
                raise
            return None, "abgebrochen"
        note = guete(k, self.ref, self.tol) if self.ref else 100.0
        gedaempft = not schlecht_gedaempft(k, self.tol)
        self._log(text, k, "" if gedaempft else "schlecht gedämpft", note)
        if gedaempft:
            self._neue_sichere(werte, k)
        else:
            self.a.werte_setzen(self.sicher)
        return (note if gedaempft else None), k

    def _neue_sichere(self, werte, k):
        """Letzte gut gedämpfte Einstellung = Rückfallwert der Live-Wache."""
        self.sicher = dict(werte)
        self.max_fahrt_sicher = k["max_fahrt"]
        self.a.sicher_merken(self.sicher)
        grenze = self.cfg.grenze or max(0.05, 3 * k["max_fahrt"] + 20 * self.tol)
        self.a.wache(grenze)
        self.wachgrenze = grenze

    def _log(self, text, k, hinweis="", note=None):
        if k:
            zeile = ("  %-34s Note %6.1f | Fahrt rms %.4f° max %.4f° | Einschwingen %4.0f ms | "
                     "Überschw. %.4f° %s" % (text, note, k["rms_fahrt"], k["max_fahrt"],
                                             1000 * k["einschwing"], k["ueberschwing"], hinweis))
        else:
            zeile = "  %-34s ---  %s" % (text, hinweis)
        self.protokoll.append(zeile)
        self.say(zeile)

    # -- Phasen
    def strecke_messen(self, w):
        m = self.a.fahren(self.messablauf())
        dt = m.dt
        fb = glaetten(m.fb, int(0.004 / dt))
        v = glaetten(ableitung(fb, dt), int(0.004 / dt))
        acc = glaetten(ableitung(v, dt), int(0.006 / dt))
        zeilen, y = [], []
        for vi, ai, ui in zip(v, acc, m.out):
            if abs(vi) > 0.1 * self.vmax * self.cfg.v_anteil and abs(ui) < 0.95 * (w["MAX_OUTPUT"] or 1e9):
                zeilen.append([vi, ai, 1.0, 1.0 if vi > 0 else -1.0])
                y.append(ui)
        if len(zeilen) < 50:
            raise Abbruch("Zu wenig Messwerte in Bewegung – Weg zu kurz?")
        ff1, ff2, bias, reib = ausgleich(zeilen, y)
        return ff1, max(0.0, ff2), bias, reib, m

    def lauf(self):
        say = self.say
        start = self.a.werte_lesen()
        self.start = dict(start)
        self.sicher = dict(start)
        say("\nAusgangswerte: " + werte_text(start))

        say("\n1) Ausgangsmessung mit den INI-Werten")
        self.a.werte_setzen(start)
        k0 = kennwerte(self.a.fahren(self.pruefablauf()), self.tol, self.vmax)
        self.ref = k0
        self.k_start = k0
        self._log("Ausgang", k0, "", 100.0)
        self._neue_sichere(start, k0)
        say("  Überwachung: Abbruch ab %.3f° Schleppfehler" % self.wachgrenze)
        self.wache_start = self.wachgrenze

        say("\n2) Strecke vermessen (30/60/100 % Geschwindigkeit)")
        ff1, ff2, bias, reib, _ = self.strecke_messen(start)
        say("  Verstärkung der Strecke: %.3f (°/s) je Ausgangseinheit -> FF1 = %.5f" %
            (1 / ff1 if ff1 else float("nan"), ff1))
        say("  Beschleunigungsanteil FF2 = %.6f, Nullpunktversatz BIAS = %.4f, Reibung ≈ %.4f" %
            (ff2, bias, reib))
        if ff1 <= 0:
            raise Abbruch("Vorzeichen der Strecke passt nicht (FF1 <= 0). OUTPUT_SCALE/ENCODER_SCALE prüfen.")
        if start["MAX_OUTPUT"] and ff1 * self.vmax > 0.9 * start["MAX_OUTPUT"]:
            say("  ACHTUNG: Bei Höchstgeschwindigkeit braucht die Achse %.2f von max. %.2f – "
                "kaum Reserve für den Regler." % (ff1 * self.vmax, start["MAX_OUTPUT"]))

        w = dict(start, FF1=ff1, FF2=ff2, BIAS=bias, I=0.0, D=0.0)
        best_note, _ = self.testen(w, "mit Vorsteuerung")
        if best_note is None and w["FF2"] > 0:
            w["FF2"] = 0.0
            best_note, _ = self.testen(w, "mit Vorsteuerung ohne FF2")
        for _ in range(8):  # immer noch unruhig -> P kleiner
            if best_note is not None:
                break
            w["P"] *= 0.7
            best_note, _ = self.testen(w, "Vorsteuerung, P = %.4g" % w["P"])
        if best_note is None:
            raise Abbruch("Keine ruhige Einstellung gefunden – bitte Verstärker prüfen.")
        best = dict(w)

        say("\n3) P erhöhen bis zur Stabilitätsgrenze")
        p0 = w["P"] if w["P"] > 0 else 1.0
        p, p_grenze, kandidaten = p0, None, [(best_note, p0)]
        while p < p0 * self.cfg.p_faktor_max:
            p *= 1.25
            note, _ = self.testen(dict(best, P=p), "P = %.4g" % p)
            if note is None:
                p_grenze = p
                break
            if note > 1.5 * min(kandidaten)[0]:
                p_grenze = p  # deutlich schlechter: Dämpfung lässt nach
                self.say("  deutlich schlechter als bisher -> Grenze erreicht")
                break
            kandidaten.append((note, p))
        p_best = min(kandidaten)[1]
        if p_grenze:
            p_neu = min(p_best, 0.6 * p_grenze)
            say("  Grenze bei P ≈ %.4g -> mit Sicherheitsabstand P = %.4g" % (p_grenze, p_neu))
        else:
            p_neu = p_best
            say("  Keine Grenze bis P = %.4g gefunden -> bester Wert P = %.4g" % (p, p_neu))
        best["P"] = p_neu
        best_note, _ = self.testen(best, "P = %.4g (gewählt)" % p_neu)
        for _ in range(8):  # zu unruhig (z. B. Startwert schon zu hoch) -> schrittweise kleiner
            if best_note is not None:
                break
            best["P"] = p_neu = p_neu * 0.7
            best_note, _ = self.testen(best, "P = %.4g (zurückgenommen)" % p_neu)
        if best_note is None:
            raise Abbruch("Keine stabile P-Einstellung gefunden.")

        say("\n4) I und D testen")
        for name, auswahl, form in (
                ("I", [4.0, 2.0, 1.0, 0.5, 0.25], lambda t: best["P"] / t),
                ("D", [0.00025, 0.0005, 0.001, 0.002, 0.004], lambda t: best["P"] * t)):
            for t in auswahl:
                wert = form(t)
                note, _ = self.testen(dict(best, **{name: wert}), "%s = %.4g" % (name, wert))
                if note is None:
                    break  # größer wird es nur unruhiger
                if note < best_note - 0.5:
                    best_note, best[name] = note, wert
            say("  -> %s = %.4g" % (name, best[name]))
            self.a.werte_setzen(best)

        say("\n5) Vorsteuerung fein nachstellen")
        for name, faktoren in (("FF1", (0.94, 0.97, 1.03, 1.06)), ("FF2", (0.5, 0.75, 1.25, 1.5))):
            if best[name] <= 0:
                continue
            basis = best[name]
            for f in faktoren:
                note, _ = self.testen(dict(best, **{name: basis * f}), "%s = %.5g" % (name, basis * f))
                if note is not None and note < best_note - 0.5:
                    best_note, best[name] = note, basis * f
            say("  -> %s = %.5g" % (name, best[name]))
            self.a.werte_setzen(best)

        say("\n6) Schlussvergleich")
        self.a.werte_setzen(start)
        self.sicher = dict(start)
        self.a.sicher_merken(start)
        self.a.wache(self.wache_start)
        k_alt = kennwerte(self.a.fahren(self.pruefablauf()), self.tol, self.vmax)
        self._log("ALT (INI)", k_alt, "", guete(k_alt, self.ref, self.tol))
        self.a.werte_setzen(best)
        self.sicher = dict(best)
        self.a.sicher_merken(best)
        k_neu = kennwerte(self.a.fahren(self.pruefablauf()), self.tol, self.vmax)
        self._log("NEU", k_neu, "", guete(k_neu, self.ref, self.tol))
        self.ergebnis = best
        self.k_alt, self.k_neu = k_alt, k_neu
        return best


def werte_text(w):
    return ", ".join("%s=%.5g" % (k, w[k]) for k in ("P", "I", "D", "FF1", "FF2", "BIAS") if k in w)


# ---------------------------------------------------------------------------
# INI
# ---------------------------------------------------------------------------

def ini_lesen(pfad):
    cp = configparser.ConfigParser(strict=False, interpolation=None, inline_comment_prefixes=("#", ";"))
    cp.optionxform = str
    with open(pfad, encoding="utf-8", errors="replace") as f:
        cp.read_string(f.read())
    return cp


def ini_schreiben(pfad, abschnitt, werte):
    """Ersetzt Schlüssel im Abschnitt, Kommentare bleiben. Sicherung daneben."""
    sicherung = "%s.vor-pid-%s" % (pfad, _dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(pfad, sicherung)
    with open(pfad, encoding="utf-8") as f:
        zeilen = f.readlines()
    drin, offen = False, dict(werte)
    ende = None
    for i, z in enumerate(zeilen):
        m = re.match(r"\s*\[([^\]]+)\]", z)
        if m:
            if drin:
                ende = i
            drin = m.group(1).strip() == abschnitt
            continue
        if drin:
            m = re.match(r"(\s*)([A-Za-z0-9_]+)(\s*=\s*)", z)
            if m and m.group(2) in offen:
                zeilen[i] = "%s%s%s%s\n" % (m.group(1), m.group(2), m.group(3), fmt(offen.pop(m.group(2))))
    if offen:
        if ende is None:
            ende = len(zeilen)
        zeilen[ende:ende] = ["%s = %s\n" % (k, fmt(v)) for k, v in offen.items()]
    with open(pfad, "w", encoding="utf-8") as f:
        f.writelines(zeilen)
    return sicherung


def fmt(v):
    return ("%.4g" % v) if isinstance(v, float) else str(v)


# ---------------------------------------------------------------------------
# Hauptprogramm
# ---------------------------------------------------------------------------

def frage(text, cfg):
    if cfg.ja:
        print(text + " j (automatisch)")
        return True
    try:
        return input(text + " [j/N] ").strip().lower() in ("j", "ja", "y", "yes")
    except EOFError:
        return False


def main(argv=None):
    ap = argparse.ArgumentParser(description="PID einer Servoachse automatisch einstellen (LCNC-Cyclo)")
    ap.add_argument("--ini", default=os.environ.get("INI_FILE_NAME"), help="Maschinen-INI (Standard: laufende)")
    ap.add_argument("--joint", type=int, default=3, help="Joint-Nummer (Mikron B = 3)")
    ap.add_argument("--achse", default="B", help="Achsbuchstabe für MDI (Standard B)")
    ap.add_argument("--pid", default="pid.b", help="Name der pid-Komponente (Standard pid.b)")
    ap.add_argument("--weg", type=float, default=10.0, help="Prüfweg in Grad hin und zurück (Standard 10)")
    ap.add_argument("--geschw", type=float, default=100.0, help="Prüfgeschwindigkeit in %% von MAX_VELOCITY")
    ap.add_argument("--toleranz", type=float, default=None,
                    help="Positionstoleranz in Grad (Standard: 3 Geberschritte, mind. 0,002°)")
    ap.add_argument("--grenze", type=float, default=None,
                    help="Wache: Abbruch/Maschine AUS ab diesem Schleppfehler in Grad (Standard: "
                         "automatisch 3 x größter Schleppfehler der letzten guten Messung)")
    ap.add_argument("--p-max", type=float, default=8.0, help="P höchstens auf das x-fache erhöhen (Standard 8)")
    ap.add_argument("--sim", action="store_true", help="ohne Maschine mit eingebautem Modell probieren")
    ap.add_argument("--ja", action="store_true", help="alle Fragen mit Ja beantworten (nur für --sim sinnvoll)")
    cfg = ap.parse_args(argv)

    abschnitt = "JOINT_%d" % cfg.joint
    ini_werte, ini = {}, None
    if cfg.ini:
        ini = ini_lesen(cfg.ini)
        if not ini.has_section(abschnitt):
            sys.exit("Abschnitt [%s] fehlt in %s" % (abschnitt, cfg.ini))
        for k in PIN_NAMEN:
            try:
                ini_werte[k] = float(ini.get(abschnitt, k, fallback="0").split()[0])
            except ValueError:
                ini_werte[k] = 0.0
        vmax = float(ini.get(abschnitt, "MAX_VELOCITY", fallback="30"))
        amax = float(ini.get(abschnitt, "MAX_ACCELERATION", fallback="250"))
        dt = float(ini.get("EMCMOT", "SERVO_PERIOD", fallback="1000000")) * 1e-9
        enc = abs(float(ini.get(abschnitt, "ENCODER_SCALE", fallback="1666.667").split()[0] or 1666.667))
        ferror = float(ini.get(abschnitt, "FERROR", fallback="1").split()[0])
    elif cfg.sim:
        ini_werte = {"P": 10, "I": 0.016, "D": 0.013, "FF0": 0, "FF1": 0, "FF2": 0, "BIAS": 0,
                     "DEADBAND": 0.0005, "MAX_OUTPUT": 7.5}
        vmax, amax, dt, enc, ferror = 30.0, 250.0, 0.001, 1666.667, 10.0
    else:
        sys.exit("Bitte --ini <Maschinen-INI> angeben (oder --sim zum Ausprobieren).")
    cfg.vmax = vmax
    cfg.v_anteil = max(0.05, min(1.0, cfg.geschw / 100.0))
    cfg.toleranz = cfg.toleranz or max(3.0 / enc, 0.002)
    cfg.ruhezeit = 0.6
    cfg.p_faktor_max = cfg.p_max

    print("PID-Einrichtung %s (Joint %d, %s)%s" % (cfg.achse, cfg.joint, cfg.pid, "  –  SIMULATION" if cfg.sim else ""))
    print("Prüfweg ±%.1f° bei %.0f %% von %.1f °/s, Toleranz %.4f°"
          % (cfg.weg, 100 * cfg.v_anteil, vmax, cfg.toleranz))
    if not cfg.sim:
        print("""
SICHERHEIT – bitte vorher prüfen:
  * Kopf frei schwenkbar: ±%.1f° um die jetzige Lage ohne Kollision (Z hochfahren!).
  * Kein Werkzeug mit Unwucht, Spindel steht, Not-Aus griffbereit.
  * Die Achse fährt in den nächsten Minuten viele Male hin und her.
  * Bei Unruhe sofort Not-Aus – die alten Werte stehen weiter in der INI.""" % cfg.weg)
        if not frage("\nAlles frei – Einrichtung starten?", cfg):
            return 1

    if cfg.sim:
        achse = SimAchse(ini_werte, vmax, amax, dt)
        achse.wache(cfg.grenze or ferror)
    else:
        try:
            achse = LinuxCNCAchse(cfg.pid, cfg.joint, cfg.achse, cfg.grenze or ferror, dt)
        except Abbruch as e:
            print("\nNICHT GESTARTET: %s" % e)
            return 2

    ein = Einrichter(achse, cfg)
    t0 = time.time()
    try:
        best = ein.lauf()
    except (Abbruch, KeyboardInterrupt) as e:
        print("\nABBRUCH: %s" % (e or "vom Bediener"))
        try:
            achse.werte_setzen(getattr(ein, "start", ini_werte) if not cfg.sim else ini_werte)
        except Exception:
            pass
        print("Alte Werte wieder gesetzt, INI unverändert.")
        return 2
    finally:
        if ein.protokoll:
            protokoll_speichern(cfg, ein)
        achse.aufraeumen() if not cfg.sim else None

    k_alt, k_neu = ein.k_alt, ein.k_neu
    print("\nErgebnis nach %.0f s:" % (time.time() - t0))
    print("  alt: " + werte_text(ein.start))
    print("  neu: " + werte_text(best))
    print("  Schleppfehler in Fahrt max: %.4f° -> %.4f°" % (k_alt["max_fahrt"], k_neu["max_fahrt"]))
    print("  Einschwingzeit:            %.0f ms -> %.0f ms" % (1000 * k_alt["einschwing"], 1000 * k_neu["einschwing"]))
    ferror_neu = round(max(0.05, 5 * k_neu["max_fahrt"]), 3)
    print("  Vorschlag FERROR = %.3f, MIN_FERROR = %.3f (bisher %.3f)" % (ferror_neu, ferror_neu / 2, ferror))

    if cfg.ini and not cfg.sim:
        if frage("\nNeue Werte in [%s] der INI eintragen? (Sicherung wird angelegt)" % abschnitt, cfg):
            neu = {k: best[k] for k in GEAENDERT}
            if frage("FERROR/MIN_FERROR auch auf den Vorschlag setzen?", cfg):
                neu["FERROR"], neu["MIN_FERROR"] = ferror_neu, ferror_neu / 2
            sich = ini_schreiben(cfg.ini, abschnitt, neu)
            print("Eingetragen. Sicherung: %s" % sich)
            print("Die neuen Werte sind schon aktiv; nach dem nächsten LinuxCNC-Start kommen sie aus der INI.")
        else:
            hal_werte_setzen(cfg.pid, {k: ein.start[k] for k in GEAENDERT})
            print("Alte Werte wieder gesetzt, INI unverändert.")
    return 0


def protokoll_speichern(cfg, ein):
    ordner = os.path.dirname(os.path.abspath(cfg.ini)) if cfg.ini else os.getcwd()
    name = os.path.join(ordner, "pid_einrichten_%s_%s.txt" % (cfg.achse, _dt.datetime.now().strftime("%Y%m%d-%H%M%S")))
    try:
        with open(name, "w", encoding="utf-8") as f:
            f.write("PID-Einrichtung %s %s\n" % (cfg.achse, _dt.datetime.now().isoformat(timespec="seconds")))
            f.write("\n".join(ein.protokoll) + "\n")
            if getattr(ein, "ergebnis", None):
                f.write("\nalt: %s\nneu: %s\n" % (werte_text(ein.start), werte_text(ein.ergebnis)))
        print("Protokoll: %s" % name)
    except OSError:
        pass


if __name__ == "__main__":
    sys.exit(main())
