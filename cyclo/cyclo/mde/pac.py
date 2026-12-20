"""Siemens SENTRON PAC3100 über Modbus RTU (RS485, Klemmen 20 Com, 21 +/B, 22 -/A).

Werkseinstellung: Adresse 126, 19200 Baud, 8N2. Messwerte sind 32-Bit-Float (2 Register, höheres Wort
zuerst), gelesen mit Funktion 03; die Offsets aus dem Handbuch werden direkt als Registeradresse benutzt.

.. warning::
   Die Offsets der Energiezähler (``ENERGY``) stammen aus der Registerliste des Handbuchs (Anhang A)
   und sind **am Gerät noch nicht bestätigt**. ``pac-tool scan 780 40`` zeigt die Register an, so dass
   man sie mit der Anzeige am PAC vergleichen kann. Abweichende Offsets lassen sich in der INI
   überschreiben (``[MDE] REG_ENERGY_IMPORT = 801`` usw.).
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
# Energiezähler: Name -> (Offset, Einheit) – siehe Warnung oben
ENERGY = {
    "kwh_import": (801, "Wh"),
    "kwh_export": (803, "Wh"),
    "kvarh_import": (805, "varh"),
    "kvarh_export": (807, "varh"),
}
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

    def power(self) -> float:
        return self.bus.read_float(self.instant["p_total"][0])

    def read(self, full: bool = False) -> Reading:
        e = {k: self.bus.read_float(off) / self.energy_div for k, (off, _) in self.energy.items()}
        r = Reading(t=self.clock(), p_w=self.power(), **e)
        if full:
            for k, (off, _) in self.instant.items():
                if k != "p_total":
                    r.extra[k] = self.bus.read_float(off)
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
                39: 50.0, 49: p, 801: self.wh, 803: self.wh_export, 805: self.wh * 0.3, 807: 0.0}
        regs = {}
        for off, v in vals.items():
            hi, lo = struct.unpack(">HH", struct.pack(">f", v))
            regs[off], regs[off + 1] = hi, lo
        return regs

    def reset_input_buffer(self):
        self._out = b""

    def write(self, data):
        addr, func, start, count = struct.unpack(">BBHH", data[:6])
        if addr != self.addr:
            self._out = b""
            return len(data)
        regs = self.registers()
        if func not in (3, 4) or any(a not in regs for a in range(start, start + count)):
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
