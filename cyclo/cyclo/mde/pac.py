"""Siemens SENTRON PAC3100 über Modbus RTU (RS485, Klemmen 20 Com, 21 +/B, 22 -/A).

Werkseinstellung: Adresse 126, 19200 Baud, 8N2. Messwerte sind 32-Bit-Float (2 Register, höheres Wort
zuerst), gelesen mit Funktion 03; die Offsets aus dem Handbuch werden direkt als Registeradresse benutzt.

Energiezähler laut Gerätehandbuch (A5E02385159A-03, Anhang A.2): der PAC3100 hat **einen**
Wirkenergiezähler (Offset 801) und einen Blindenergiezähler (805), je 64-Bit-Double (4 Register) in Wh
bzw. varh. Was 801 zählt, stellt man am Gerät ein (EINSTELLUNGEN > ENERGIEZÄHLER > WIRKENERGIE:
BEZUG, ABGABE oder SALDO; Werkseinstellung SALDO), lesbar über Offset 50025 (LOWORD kWh, HIWORD kvarh;
0 Bezug, 1 Abgabe, 2 Saldo). Für die Stromkosten sollte BEZUG eingestellt sein.

Der PAC antwortet mit Ausnahme 2, wenn man nur einen Teil eines Werts liest (z. B. 2 Register ab
801) – deshalb immer ganze Werte lesen.
"""

from __future__ import annotations

import struct
import time
from dataclasses import dataclass, field

from .modbus import ModbusError, ModbusRtu, crc16

# Momentanwerte: Name -> (Offset, Einheit)
INSTANT = {
    "u1": (1, "V"), "u2": (3, "V"), "u3": (5, "V"),
    "i1": (13, "A"), "i2": (15, "A"), "i3": (17, "A"),
    "freq": (39, "Hz"),
    "p_total": (49, "W"),
}
# Energiezähler (Double, 4 Register): Name -> (Offset, Einheit)
ENERGY = {
    "kwh_import": (801, "Wh"),
    "kvarh_import": (805, "varh"),
}
REG_ENERGY_MODE = 50025
ENERGY_MODES = {0: "Bezug", 1: "Abgabe", 2: "Saldo"}
# Teiler, um die Rohwerte in kWh zu bringen (PAC liefert Wh bzw. varh)
ENERGY_DIV = 1000.0


@dataclass
class Reading:
    t: float
    kwh_import: float
    kwh_export: float = 0.0
    kvarh_import: float = 0.0
    kvarh_export: float = 0.0
    p_w: float = 0.0
    extra: dict = field(default_factory=dict)


class Pac3100:
    def __init__(self, bus: ModbusRtu, instant=None, energy=None, energy_div=ENERGY_DIV, clock=time.time):
        self.bus = bus
        self.instant = dict(instant or INSTANT)
        self.energy = dict(energy or ENERGY)
        self.energy_div = energy_div
        self.clock = clock
        self._missing = set()

    def read_all(self) -> dict:
        """Alle Messwerte (Offset -> Wert) und Energiezähler, blockweise; fällt bei Fehlern auf
        Einzelwerte zurück. Für die Übersicht in Cyclo."""
        from .pacregs import BLOCKS, ENERGY, MEASURE

        vals = {}
        for start, n in BLOCKS:
            try:
                for i, v in enumerate(self.bus.read_floats(start, n)):
                    vals[start + 2 * i] = v
            except ModbusError:
                for off in range(start, start + 2 * n, 2):
                    if off in MEASURE:
                        try:
                            vals[off] = self.bus.read_float(off)
                        except ModbusError:
                            pass
        for off in ENERGY:
            try:
                vals[off] = self.bus.read_double(off)
            except ModbusError:
                pass
        return {k: v for k, v in vals.items() if k in MEASURE or k in ENERGY}

    def energy_mode(self):
        """(Zählart Wirkenergie, Zählart Blindenergie) als Text, z. B. ("Saldo", "Saldo")."""
        hi, lo = self.bus.read_registers(REG_ENERGY_MODE, 2)
        return ENERGY_MODES.get(lo, str(lo)), ENERGY_MODES.get(hi, str(hi))

    def power(self) -> float:
        return self.bus.read_float(self.instant["p_total"][0])

    def read(self, full: bool = False) -> Reading:
        e = {}
        for k, (off, _) in self.energy.items():
            if k in self._missing:
                continue
            try:
                e[k] = self.bus.read_double(off) / self.energy_div
            except ModbusError as err:
                if k == "kwh_import" or "Ausnahme" not in str(err):
                    raise
                self._missing.add(k)   # Gerät kennt diesen Zähler nicht: nicht wieder fragen
        r = Reading(t=self.clock(), p_w=self.power(), **e)
        if full:
            for k, (off, _) in self.instant.items():
                if k != "p_total":
                    try:
                        r.extra[k] = self.bus.read_float(off)
                    except ModbusError as err:
                        r.extra[k] = str(err)
        return r


class SimPort:
    """Simulierter PAC3100 mit pyserial-ähnlicher Schnittstelle (für Tests und Sim-Maschinen).

    ``power_w`` ist eine Funktion ohne Argumente oder eine Zahl; die Energie wird mit der Zeit
    aufintegriert.
    """

    def __init__(self, addr=126, power_w=850.0, start_wh=123456.0, clock=time.monotonic):
        self.addr, self.clock = addr, clock
        self.power_w = power_w
        self.wh = start_wh
        self.wh_export = 0.0
        self._t = clock()
        self._out = b""
        from .pacregs import SETTINGS
        self.settings = {off: 0 for off in SETTINGS}
        self.settings.update({50005: 400, 50007: 400, 50011: 50, 50013: 5, 50021: 15, 50025: 2 << 16,
                              50039: 1, 50041: 100, 50049: 1, 50051: 100, 50057: 330, 50059: 5, 50061: 1,
                              50065: 3, 63007: 0x56010000, 63019: addr, 63021: 2, 63023: 0})

    def _p(self):
        return self.power_w() if callable(self.power_w) else float(self.power_w)

    def _update(self):
        now = self.clock()
        self.wh += self._p() * (now - self._t) / 3600.0
        self._t = now

    def registers(self):
        self._update()
        p = self._p()
        vals = {1: 230.1, 3: 229.8, 5: 231.0, 13: p / 690 + 0.1, 15: p / 690, 17: p / 690 - 0.05,
                39: 50.0, 49: p}
        from .pacregs import MEASURE
        for off in MEASURE:
            vals.setdefault(off, 0.0)
        dbl = {801: self.wh, 805: self.wh * 0.3}
        regs, starts = {}, {}
        for off, v in vals.items():
            for i, w in enumerate(struct.unpack(">HH", struct.pack(">f", v))):
                regs[off + i] = w
                starts[off + i] = (off, 2)
        for off, v in dbl.items():
            for i, w in enumerate(struct.unpack(">4H", struct.pack(">d", v))):
                regs[off + i] = w
                starts[off + i] = (off, 4)
        for off, v in self.settings.items():
            regs[off], regs[off + 1] = (v >> 16) & 0xFFFF, v & 0xFFFF
            starts[off] = starts[off + 1] = (off, 2)
        self._starts = starts
        return regs

    def _whole(self, start, count):
        """Wie der echte PAC: nur ganze Werte lesbar (Anfang und Ende auf Wertgrenzen)."""
        end = start + count
        if self._starts.get(start, (None,))[0] != start:
            return False
        last_start, n = self._starts.get(end - 1, (None, 0))
        return last_start is not None and last_start + n == end

    def reset_input_buffer(self):
        self._out = b""

    def write(self, data):
        addr, func, start, count = struct.unpack(">BBHH", data[:6])
        if addr != self.addr:
            self._out = b""
            return len(data)
        if func == 0x06:
            value = struct.unpack(">H", data[4:6])[0]
            if start == 60004 and value == 0:
                self.wh = 0.0
            if start in (60002, 60003, 60004):
                pdu = data[:6]
            else:
                pdu = bytes([addr, 0x86, 2])
            self._out = pdu + struct.pack("<H", crc16(pdu))
            return len(data)
        regs = self.registers()
        if func == 0x10:
            n = count
            vals = struct.unpack(f">{n}H", data[7:7 + 2 * n])
            if n != 2 or start not in self.settings:
                pdu = bytes([addr, 0x90, 2])
            else:
                self.settings[start] = (vals[0] << 16) | vals[1]
                pdu = struct.pack(">BBHH", addr, 0x10, start, n)
            self._out = pdu + struct.pack("<H", crc16(pdu))
            return len(data)
        if (func not in (3, 4) or any(a not in regs for a in range(start, start + count))
                or not self._whole(start, count)):
            pdu = bytes([addr, func | 0x80, 2])
        else:
            pdu = bytes([addr, func, 2 * count]) + struct.pack(f">{count}H", *[regs[a] for a in range(start, start + count)])
        self._out = pdu + struct.pack("<H", crc16(pdu))
        return len(data)

    def read(self, n):
        out, self._out = self._out[:n], self._out[n:]
        return out

    def close(self):
        pass


__all__ = ["Pac3100", "Reading", "SimPort", "ModbusError", "INSTANT", "ENERGY"]
