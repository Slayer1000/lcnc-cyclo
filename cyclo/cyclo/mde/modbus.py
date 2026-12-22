"""Modbus-RTU-Master, nur Lesen (Funktion 03 Holding / 04 Input Registers).

Absichtlich klein gehalten: Der PAC3100 wird nur gelesen, schreiben brauchen wir nicht.
"""

from __future__ import annotations

import struct
import time


class ModbusError(Exception):
    pass


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def frame(addr: int, func: int, start: int, count: int) -> bytes:
    pdu = struct.pack(">BBHH", addr, func, start, count)
    return pdu + struct.pack("<H", crc16(pdu))


def parse_response(addr: int, func: int, count: int, data: bytes) -> list[int]:
    if len(data) < 5:
        raise ModbusError("Antwort zu kurz")
    if crc16(data[:-2]) != struct.unpack("<H", data[-2:])[0]:
        raise ModbusError("CRC-Fehler")
    if data[0] != addr:
        raise ModbusError(f"falsche Adresse {data[0]}")
    if data[1] == func | 0x80:
        raise ModbusError(f"Ausnahme {data[2]} (Register nicht vorhanden?)")
    if data[1] != func or data[2] != 2 * count:
        raise ModbusError("unerwartete Antwort")
    return list(struct.unpack(f">{count}H", data[3:3 + 2 * count]))


def open_serial(port: str, baud: int = 19200, parity: str = "N", stopbits: int = 2, timeout: float = 0.3):
    """Serielle Schnittstelle öffnen. PAC3100-Werkseinstellung: 19200 Baud, 8N2."""
    import serial  # erst hier, damit Tests und Simulation ohne pyserial laufen

    return serial.Serial(port, baudrate=baud, bytesize=8, parity=parity, stopbits=stopbits, timeout=timeout)


class ModbusRtu:
    def __init__(self, port, addr: int = 126, retries: int = 2, func: int = 3):
        self.port, self.addr, self.retries, self.func = port, addr, retries, func

    def _read_exact(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = self.port.read(n - len(buf))
            if not chunk:
                break
            buf += chunk
        return buf

    def read_registers(self, start: int, count: int) -> list[int]:
        err: Exception = ModbusError("keine Antwort")
        for _ in range(self.retries + 1):
            try:
                self.port.reset_input_buffer()
                self.port.write(frame(self.addr, self.func, start, count))
                head = self._read_exact(2)
                if len(head) < 2:
                    raise ModbusError("keine Antwort")
                rest = self._read_exact(3 if head[1] & 0x80 else 3 + 2 * count)
                return parse_response(self.addr, self.func, count, head + rest)
            except ModbusError as e:
                err = e
                time.sleep(0.05)
        raise err

    def write_registers(self, start: int, values: list[int]) -> None:
        """Funktion 0x10 (Write Multiple Registers)."""
        n = len(values)
        pdu = struct.pack(f">BBHHB{n}H", self.addr, 0x10, start, n, 2 * n, *values)
        self.port.reset_input_buffer()
        self.port.write(pdu + struct.pack("<H", crc16(pdu)))
        head = self._read_exact(2)
        if len(head) < 2:
            raise ModbusError("keine Antwort")
        if head[1] & 0x80:
            rest = self._read_exact(3)
            raise ModbusError(f"Ausnahme {rest[0] if rest else '?'} (Wert nicht erlaubt oder schreibgeschützt?)")
        rest = self._read_exact(6)
        data = head + rest
        if crc16(data[:-2]) != struct.unpack("<H", data[-2:])[0]:
            raise ModbusError("CRC-Fehler")

    def write_register(self, start: int, value: int) -> None:
        """Funktion 0x06 (Write Single Register), z. B. PAC-Kommandos ab Offset 60000."""
        pdu = struct.pack(">BBHH", self.addr, 0x06, start, value & 0xFFFF)
        self.port.reset_input_buffer()
        self.port.write(pdu + struct.pack("<H", crc16(pdu)))
        head = self._read_exact(2)
        if len(head) < 2:
            raise ModbusError("keine Antwort")
        if head[1] & 0x80:
            rest = self._read_exact(3)
            raise ModbusError(f"Ausnahme {rest[0] if rest else '?'}")
        data = head + self._read_exact(6)
        if crc16(data[:-2]) != struct.unpack("<H", data[-2:])[0]:
            raise ModbusError("CRC-Fehler")

    def read_ulong(self, start: int) -> int:
        hi, lo = self.read_registers(start, 2)
        return (hi << 16) | lo

    def write_ulong(self, start: int, value: int) -> None:
        self.write_registers(start, [(value >> 16) & 0xFFFF, value & 0xFFFF])

    def read_float(self, start: int) -> float:
        hi, lo = self.read_registers(start, 2)
        return struct.unpack(">f", struct.pack(">HH", hi, lo))[0]

    def read_floats(self, start: int, n: int) -> list[float]:
        regs = self.read_registers(start, 2 * n)
        return [struct.unpack(">f", struct.pack(">HH", regs[2 * i], regs[2 * i + 1]))[0] for i in range(n)]

    def read_double(self, start: int) -> float:
        r = self.read_registers(start, 4)
        return struct.unpack(">d", struct.pack(">4H", *r))[0]
