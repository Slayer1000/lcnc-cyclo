"""Schnittstelle zwischen LCNC-Cyclo (Steuerung) und cyclo-simd (Simulationsdienst).

Nur Standardbibliothek; numpy wird nur für Höhenfelder gebraucht (``heightfield``).
Beschreibung des Formats: ``doc/PROTOKOLL.md``.
"""

from .errors import ProtocolError
from .job import Holder, Job, Machine, Offsets, Program, Settings, Start, Stock, Tool
from .messages import (
    Accepted,
    Cancel,
    Error,
    Finding,
    Hello,
    JobMessage,
    Ping,
    Pong,
    Progress,
    Result,
    Snapshot,
    message_from_dict,
)
from .checksum import canonical_json, job_key
from .framing import FrameReader, decode_frame, encode_frame

PROTOCOL_VERSION = 1

__all__ = [
    "PROTOCOL_VERSION",
    "ProtocolError",
    "Job", "Program", "Tool", "Holder", "Stock", "Offsets", "Machine", "Start", "Settings",
    "Hello", "JobMessage", "Cancel", "Accepted", "Progress", "Finding", "Snapshot", "Result",
    "Error", "Ping", "Pong", "message_from_dict",
    "canonical_json", "job_key",
    "encode_frame", "decode_frame", "FrameReader",
]
