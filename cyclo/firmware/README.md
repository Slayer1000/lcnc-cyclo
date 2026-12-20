# Firmware

**Deutsch** · [English](README.en.md)

| Ordner | Inhalt |
|---|---|
| `te420_giga/` | TE 420 Matrixtastatur an Arduino Giga R1: USB-Tastatur + Ereigniskanal für LCNC-Cyclo, Override-Potis |
| `99-cyclo-tastatur.rules` | udev-Regel: `/dev/cyclo-tastatur`, ModemManager ignorieren |

Anleitung, Tastenzuordnung und Tastaturtest: [doc/hilfe/10_tastatur.md](../doc/hilfe/10_tastatur.md).

Änderungen gegenüber dem alten Sketch (`TNC_Tastatur_an_LCNC.ino` / `Heidenhain_Tastatur_Sketch.ino`):

* Scan blockiert nicht mehr (kein `delay`/Warten auf Loslassen), Entprellung je Taste, mehrere Tasten gleichzeitig
* nicht aktive Spalten hochohmig statt HIGH (kein Kurzschluss bei zwei Tasten in einer Zeile)
* Zeile RL9 (Pin 40) wird gelesen – in `row_pins` stand `RL8` doppelt
* Ziffernblock: Zeile 2 / Spalte 4 ist die `7` (stand als zweite `5` in der Tabelle)
* Senden nur bei geöffneter Schnittstelle und nicht blockierend (`send_nb`) – kein Hängen, wenn der PC nicht liest
* Potis 0…150 % (Skala der Tastatur), 12 Bit, gefiltert mit Hysterese
