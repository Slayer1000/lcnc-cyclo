"""Registerliste SENTRON PAC3100 (Gerätehandbuch A5E02385159A-03, Anhang A.2).

* ``MEASURE``  – Messwerte (Float, 2 Register), nur lesen
* ``SETTINGS`` – Einstellungen (unsigned long, 2 Register), lesen 0x03 / schreiben 0x10
* ``IDENT``    – Geräteinformation I&M 0 (Block ab 64001, 27 Register)

Kommandos (Funktion 0x06): nur Reset Energiezähler und Min/Max (``RESETS``); Werkseinstellung und
Geräte-Reset sind bewusst nicht eingebaut.
"""

from __future__ import annotations

_PH = ("L1", "L2", "L3")

# Momentanwerte: Offset -> (Name, Einheit). Max.-Werte liegen bei Offset + 54, Min.-Werte bei + 108.
BASE = {}
for i, p in enumerate(_PH):
    BASE[1 + 2 * i] = (f"Spannung {p}-N", "V")
    BASE[13 + 2 * i] = (f"Strom {p}", "A")
    BASE[19 + 2 * i] = (f"Scheinleistung {p}", "VA")
    BASE[25 + 2 * i] = (f"Wirkleistung {p}", "W")
    BASE[31 + 2 * i] = (f"Blindleistung {p} (Q1)", "var")
for off, name in ((7, "Spannung L1-L2"), (9, "Spannung L2-L3"), (11, "Spannung L3-L1")):
    BASE[off] = (name, "V")
BASE.update({37: ("Neutralleiterstrom", "A"), 39: ("Frequenz", "Hz"), 47: ("Gesamtscheinleistung", "VA"),
             49: ("Gesamtwirkleistung", "W"), 51: ("Gesamtblindleistung (Q1)", "var"),
             53: ("Gesamtleistungsfaktor", "")})
BASE = dict(sorted(BASE.items()))
MAX_OFS, MIN_OFS = 54, 108
PERIOD = {501: ("Kum. Wirkleistung Bezug", "W"), 503: ("Kum. Blindleistung Bezug", "var"),
          505: ("Kum. Wirkleistung Lieferung", "W"), 507: ("Kum. Blindleistung Lieferung", "var"),
          509: ("Max. Wirkleistung", "W"), 511: ("Min. Wirkleistung", "W"),
          513: ("Max. Blindleistung", "var"), 515: ("Min. Blindleistung", "var")}
MEASURE = dict(BASE)
MEASURE.update({o + MAX_OFS: ("Max. " + n, u) for o, (n, u) in BASE.items()})
MEASURE.update({o + MIN_OFS: ("Min. " + n, u) for o, (n, u) in BASE.items()})
MEASURE.update({o: (n + " (Periode)", u) for o, (n, u) in PERIOD.items()})
MEASURE = dict(sorted(MEASURE.items()))
# Blöcke für schnelles Lesen (Start, Anzahl Floats) – Anfang und Ende jeweils auf Wertgrenzen
BLOCKS = [(1, 20), (47, 4), (55, 20), (101, 4), (109, 20), (155, 4), (501, 8)]

# Energiezähler (Double, 4 Register)
ENERGY = {801: ("Wirkenergie", "Wh"), 805: ("Blindenergie", "varh")}

_EMODE = {0: "Bezug", 1: "Abgabe", 2: "Saldo"}
_DOUSE = {0: "Aus", 1: "Ferngesteuert", 2: "Energieimpuls"}
_DOSRC = {0: "Bezug kWh", 1: "Lieferung kWh", 2: "Bezug kvarh", 3: "Lieferung kvarh"}

# Offset -> (Schlüssel, Name, Einheit, Auswahl oder (min, max), schreibbar)
SETTINGS = {
    50001: ("anschluss", "Anschlussart", "", {0: "3P4W", 1: "3P3W"}, True),
    50003: ("spannungswandler", "Spannungsmessung über Wandler", "", {0: "Nein", 1: "Ja"}, True),
    50005: ("u_primaer", "Primärspannung", "V", (1, 999999), True),
    50007: ("u_sekundaer", "Sekundärspannung", "V", (1, 480), True),
    50011: ("i_primaer", "Primärstrom", "A", (1, 99999), True),
    50013: ("i_sekundaer", "Sekundärstrom", "A", None, False),
    50019: ("i_invert", "Strom invertieren (Bit 0 L1, 1 L2, 2 L3)", "", (0, 7), True),
    50021: ("messperiode", "Messperiode", "min", (1, 60), True),
    50023: ("synchronisation", "Synchronisation", "", {0: "keine", 1: "über Bus"}, True),
    50025: ("energiezaehlung", "Energiezählung (LOWORD kWh, HIWORD kvarh)", "", "emode", True),
    50033: ("do0_gruppe", "DO 0.0 Schaltgruppe", "", (0, 99), True),
    50035: ("do0_art", "DO 0.0 Verwendungsart", "", _DOUSE, True),
    50037: ("do0_quelle", "DO 0.0 Quelle Zählsignal", "", _DOSRC, True),
    50039: ("do0_impulse", "DO 0.0 Impulse pro kWh/kvarh", "", (1, 999), True),
    50041: ("do0_laenge", "DO 0.0 Impulslänge", "ms", (30, 500), True),
    50043: ("do1_gruppe", "DO 0.1 Schaltgruppe", "", (0, 99), True),
    50045: ("do1_art", "DO 0.1 Verwendungsart", "", _DOUSE, True),
    50047: ("do1_quelle", "DO 0.1 Quelle Zählsignal", "", _DOSRC, True),
    50049: ("do1_impulse", "DO 0.1 Impulse pro kWh/kvarh", "", (1, 999), True),
    50051: ("do1_laenge", "DO 0.1 Impulslänge", "ms", (30, 500), True),
    50053: ("sprache", "Sprache", "", {0: "Deutsch", 1: "Englisch", 2: "Portugiesisch", 3: "Türkisch",
                                      4: "Spanisch", 5: "Italienisch", 6: "Russisch", 7: "Französisch",
                                      8: "Chinesisch", 9: "Polnisch"}, True),
    50055: ("phasen", "Phasenbezeichner", "", {0: "IEC", 1: "ANSI"}, True),
    50057: ("display_zeit", "Display-Aktualisierung", "ms", (330, 3000), True),
    50059: ("kontrast", "Kontrast", "", (0, 10), True),
    50061: ("beleuchtung", "Beleuchtung", "", {0: "Aus", 1: "Ein"}, True),
    50065: ("beleuchtung_dauer", "Beleuchtung aus nach (0 = nie)", "min", (0, 99), True),
    63007: ("bootloader", "Bootloader-Version", "", None, False),
    63009: ("passwortschutz", "Passwortschutz", "", {0: "Aus", 1: "Ein"}, False),
    63019: ("modbus_adresse", "Modbus-Adresse", "", (1, 247), True),
    63021: ("baudrate", "Baudrate", "", {0: "4800", 1: "9600", 2: "19200", 3: "38400"}, True),
    63023: ("datenformat", "Datenformat", "", {0: "8N2", 1: "8E1", 2: "8O1", 3: "8N1"}, True),
    63025: ("antwortzeit", "Antwortzeit (0 = Auto)", "ms", (0, 255), True),
}
BY_KEY = {v[0]: off for off, v in SETTINGS.items()}
# Ändert die Verbindung: nach dem Schreiben antwortet der PAC mit den neuen Werten
COMM_KEYS = {"modbus_adresse", "baudrate", "datenformat"}


def decode(off, raw):
    _k, _n, unit, choice, _w = SETTINGS[off]
    if choice == "emode":
        hi, lo = raw >> 16, raw & 0xFFFF
        return f"kWh {_EMODE.get(lo, lo)}, kvarh {_EMODE.get(hi, hi)}"
    if isinstance(choice, dict):
        return f"{choice.get(raw, '?')} ({raw})"
    if off == 63007:
        b = raw.to_bytes(4, "big")
        return f"{chr(b[0]) if 32 <= b[0] < 127 else b[0]}{b[1]}.{b[2]}.{b[3]}"
    return f"{raw} {unit}".strip()


def encode(off, text):
    """Eingabe (Zahl oder Auswahltext, bei Energiezählung z. B. "Bezug" oder "Bezug,Saldo") -> Rohwert."""
    key, name, _u, choice, writable = SETTINGS[off]
    if not writable:
        raise ValueError(f"{name} ist nicht schreibbar")
    t = str(text).strip()
    if choice == "emode":
        inv = {v.lower(): k for k, v in _EMODE.items()}
        parts = [p.strip().lower() for p in t.split(",")]
        try:
            vals = [int(p) if p.isdigit() else inv[p] for p in parts]
        except KeyError:
            raise ValueError("Energiezählung: Bezug, Abgabe oder Saldo (optional ',<kvarh>')") from None
        kwh = vals[0]
        kvarh = vals[1] if len(vals) > 1 else None
        if any(v not in _EMODE for v in vals):
            raise ValueError("Energiezählung: 0, 1 oder 2")
        return kwh, kvarh   # kvarh None = unverändert lassen
    if isinstance(choice, dict):
        inv = {v.lower(): k for k, v in choice.items()}
        if t.lower() in inv:
            return inv[t.lower()]
        if t.isdigit() and int(t) in choice:
            return int(t)
        raise ValueError(f"{name}: erlaubt sind {', '.join(choice.values())}")
    v = int(t)
    if isinstance(choice, tuple) and not choice[0] <= v <= choice[1]:
        raise ValueError(f"{name}: erlaubt {choice[0]} … {choice[1]}")
    return v

# Kommandos (Funktion 0x06): Name -> [(Offset, Wert), …]
RESETS = {
    "energie": [(60004, 0)],                       # alle Energiezähler
    "minmax": [(60002, 0), (60003, 0)],            # Maximal- und Minimalwerte
}
RESETS["alles"] = RESETS["energie"] + RESETS["minmax"]
