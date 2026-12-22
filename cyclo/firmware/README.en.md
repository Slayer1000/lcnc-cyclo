# Firmware

[Deutsch](README.md) · **English**

| Folder | Content |
|---|---|
| `te420_giga/` | TE 420 matrix keyboard on an Arduino Giga R1: USB keyboard + event channel for LCNC-Cyclo, override potentiometers |
| `99-cyclo-tastatur.rules` | udev rule: `/dev/cyclo-tastatur`, ignore ModemManager |

Instructions, key assignment and keyboard test: [doc/help/en/10_tastatur.md](../doc/help/en/10_tastatur.md).

Changes compared with the old sketch (`TNC_Tastatur_an_LCNC.ino` / `Heidenhain_Tastatur_Sketch.ino`):

* the scan no longer blocks (no `delay`/waiting for release), debouncing per key, several keys at the same time
* inactive columns high-impedance instead of HIGH (no short circuit with two keys in one row)
* row RL9 (pin 40) is read – `row_pins` contained `RL8` twice
* numeric keypad: row 2 / column 4 is the `7` (was listed as a second `5` in the table)
* sending only with the port open and non-blocking (`send_nb`) – no hang if the PC does not read
* potentiometers 0…150 % (scale of the keyboard), 12 bit, filtered with hysteresis
