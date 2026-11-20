"""Rahmen: eine Nachricht (JSON-Kopf) plus optionaler Binärteil.

Gleiches Format für Unix-Socket (lokal) und WebSocket (Netz; dort genau ein Rahmen je
Binärnachricht). Aufbau, alle Zahlen Big-Endian:

    Bytes  Inhalt
    0–3    Kennung  b"CSIM"
    4      Protokollversion (1)
    5      Flags: Bit 0 = Binärteil zlib-komprimiert
    6–7    reserviert (0)
    8–11   Länge Kopf (UTF-8-JSON)
    12–15  Länge Binärteil (wie übertragen, also ggf. komprimiert)
    16…    Kopf, danach Binärteil
"""

from __future__ import annotations

import json
import struct
import zlib

from .errors import ProtocolError
from .messages import message_from_dict

MAGIC = b"CSIM"
VERSION = 1
FLAG_ZLIB = 0x01
HEADER = struct.Struct(">4sBBHII")
MAX_HEAD = 16 << 20       # 16 MiB JSON (großes Programm inline)
MAX_PAYLOAD = 512 << 20   # 512 MiB Binärteil (feines Höhenfeld)
COMPRESS_MIN = 4096       # kleinere Binärteile nicht komprimieren


def encode_frame(msg, payload: bytes = b"", compress: bool = True) -> bytes:
    """``msg``: Nachrichtenobjekt (mit ``to_dict``) oder Dict."""
    d = msg.to_dict() if hasattr(msg, "to_dict") else msg
    head = json.dumps(d, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    flags = 0
    if payload and compress and len(payload) >= COMPRESS_MIN:
        packed = zlib.compress(payload, 3)
        if len(packed) < len(payload):
            payload, flags = packed, FLAG_ZLIB
    if len(head) > MAX_HEAD or len(payload) > MAX_PAYLOAD:
        raise ProtocolError("Nachricht zu groß")
    return HEADER.pack(MAGIC, VERSION, flags, 0, len(head), len(payload)) + head + payload


def _parse_header(buf) -> tuple[int, int, int]:
    magic, ver, flags, _res, hl, pl = HEADER.unpack_from(buf)
    if magic != MAGIC:
        raise ProtocolError("kein cyclo-sim-Rahmen (Kennung fehlt)")
    if ver != VERSION:
        raise ProtocolError(f"Rahmenversion {ver} wird nicht unterstützt (erwartet {VERSION})")
    if hl > MAX_HEAD or pl > MAX_PAYLOAD:
        raise ProtocolError("Nachricht zu groß")
    return flags, hl, pl


def _finish(flags, head: bytes, payload: bytes, parse: bool):
    try:
        d = json.loads(head.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as ex:
        raise ProtocolError(f"Kopf ist kein gültiges JSON: {ex}")
    if flags & FLAG_ZLIB:
        try:
            payload = zlib.decompress(payload)
        except zlib.error as ex:
            raise ProtocolError(f"Binärteil beschädigt: {ex}")
    if len(payload) > MAX_PAYLOAD:
        raise ProtocolError("Binärteil zu groß")
    return (message_from_dict(d) if parse else d), payload


def decode_frame(data: bytes, parse: bool = True):
    """Genau einen vollständigen Rahmen lesen -> (Nachricht, Binärteil).
    ``parse=False`` liefert den Kopf als Dict ohne Prüfung."""
    if len(data) < HEADER.size:
        raise ProtocolError("Rahmen unvollständig")
    flags, hl, pl = _parse_header(data)
    if len(data) != HEADER.size + hl + pl:
        raise ProtocolError("Rahmenlänge passt nicht")
    head = data[HEADER.size:HEADER.size + hl]
    return _finish(flags, head, data[HEADER.size + hl:], parse)


class FrameReader:
    """Für Datenströme (Unix-Socket): Bytes in beliebigen Stücken zufüttern, fertige Rahmen abholen.

        r = FrameReader()
        for msg, payload in r.feed(sock.recv(65536)):
            ...
    """

    def __init__(self, parse: bool = True):
        self._buf = bytearray()
        self._parse = parse

    def feed(self, data: bytes):
        self._buf += data
        out = []
        while len(self._buf) >= HEADER.size:
            flags, hl, pl = _parse_header(self._buf)
            end = HEADER.size + hl + pl
            if len(self._buf) < end:
                break
            head = bytes(self._buf[HEADER.size:HEADER.size + hl])
            payload = bytes(self._buf[HEADER.size + hl:end])
            del self._buf[:end]
            out.append(_finish(flags, head, payload, self._parse))
        return out

    @property
    def pending(self) -> int:
        return len(self._buf)


async def read_frame(reader, parse: bool = True):
    """Einen Rahmen von einem ``asyncio.StreamReader`` lesen (``None`` am Ende des Stroms)."""
    import asyncio

    try:
        hdr = await reader.readexactly(HEADER.size)
    except asyncio.IncompleteReadError as ex:
        if not ex.partial:
            return None
        raise ProtocolError("Verbindung mitten im Rahmen beendet")
    flags, hl, pl = _parse_header(hdr)
    body = await reader.readexactly(hl + pl)
    return _finish(flags, body[:hl], body[hl:], parse)


async def write_frame(writer, msg, payload: bytes = b""):
    writer.write(encode_frame(msg, payload))
    await writer.drain()
