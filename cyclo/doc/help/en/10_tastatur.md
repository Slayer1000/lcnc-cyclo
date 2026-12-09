# Machine keyboard TE 420

[← Contents](README.md)

The original TE 420 machine keyboard is connected to the PC via an **Arduino Giga R1**. The Giga
reads the key matrix and registers on USB as a **composite device**:

| Part | Keys | Goes to |
|---|---|---|
| **USB keyboard** | typewriter field (A–Z, punctuation, SPACE, RET, Backspace), numeric keypad 0–9 and point, **ENT** (Return), **NO ENT** (Shift+Return), **END** (End), **DEL** (Del), arrow keys | the whole operating system – every application that accepts keyboard input |
| **Data channel** (`/dev/cyclo-tastatur`) | path and program functions (L, C, CC, CR, CT, RND, CHF, APPR DEP, FK, TOOL DEF/CALL, CYCL DEF/CALL, LBL SET/CALL, STOP, PGM CALL, TOUCH PROBE, GOTO), operating mode keys, axis keys X Y Z IV V, Q P I, CE, ±, PGM MGT, MOD, HELP, ERR, CALC, override potentiometers F% and S% | LCNC-Cyclo only |

The mouse is a separate device and is not affected. The Giga only sends changes, and it never
blocks: if nobody is reading on the PC, it discards the messages and the USB keyboard keeps
working.

## Effect of the keys in LCNC-Cyclo

| Key | Effect |
|---|---|
| L, C, CC, CR, CT, RND, CHF, APPR DEP, FK, TOOL DEF/CALL, CYCL DEF/CALL, LBL SET/CALL, STOP, PGM CALL, TOUCH PROBE, GOTO | like the function keys in the [dialog editor](02_programmieren.md#dialog-editor-input-with-dialog-prompts) – in Programming and in MDI |
| ENT · NO ENT · END · DEL · arrows | via the USB keyboard: next dialog step, omit value, end block, delete block, cursor |
| arrows · Page Up/Down · [ ] (Manual) | jog the axes as in Axis, with Shift/Ctrl at rapid – see [arrow keys](04_manuell.md#arrow-keys-as-in-axis) |
| Manual operation (`HAND`) · El. handwheel (`Lenkrad`) | Manual → Manual operation |
| Positioning with manual data input (`Load_Hand`) | Manual → MDI |
| Program run, single block (`Load_Einzelsatz`) | Program run with single block |
| Program run, full sequence (`Load_Programm`) | Program run |
| Programming (`Load_Prog`) | Programming |
| Program test (`RUN_Prog`) | Programming with simulation |
| PGM MGT (`PGM_MGT`) | Files |
| X Y Z IV V | axis letter into the input (IV/V = 4th/5th axis of the machine, B on the Mikron VCE 1000) |
| Q · P · I | character into the input |
| CE | clear the input field |
| Capture actual position (cross-hairs) | after an axis key, the current value of the axis into the input, e.g. `X` → `X+123.456` |
| ± | change the sign of the last number in the input |
| HELP · MOD · CALC · ERR | help · settings · calculator · messages |
| Potentiometers F% / S% | feed rate and spindle speed override 0…150 % (like the controls of the manufacturer bar) |

**The operating mode keys do not start anything.** NC start and NC stop are on the machine panel or
in the manufacturer bar. In the old `heidenhain.py`, “RUN_Prog” was assigned to *start program*;
this is the operating mode key *Program run, full sequence* and here deliberately does not start a
program.

The assignment can be changed in the INI (key names as in the keyboard test):

```ini
[CYCLO_KEYBOARD]
DEVICE = auto                 # auto: /dev/cyclo-tastatur or /dev/serial/by-id/*Giga*; off = off
Lenkrad = mode:manual/jog
Zentrieren_Num_Pad =          # empty = no function
Achse_V = text:C
```

Possible effects: `action:<control key>`, `mode:<start|files|tables|program|manual|run>[/jog|mdi|single|auto|test]`,
`text:<character>`, `axis:<number>`, `fn:<help|settings|calc|messages|ce|sign|actpos>`.

## Keyboard test

**Settings → Test matrix keyboard…** shows the connection, the potentiometer positions and every key
pressed together with its effect. Keys still unknown to the firmware appear as
`R<row>C<column>`; then enter them in the `KEYS` table in `firmware/te420_giga/te420_giga.ino`.

## Setup

1. Upload the **firmware** `firmware/te420_giga/te420_giga.ino` to the Giga with the Arduino IDE
   (board *Arduino Giga R1*, core *Arduino Mbed OS GIGA Boards*). At the top of the file:
   `LAYOUT_DE` (German keyboard layout on the PC) and `UPPERCASE_DEFAULT` (letters upper case, lower
   case with SHIFT).
2. Install the **udev rule** – fixed name `/dev/cyclo-tastatur`, ModemManager leaves the interface
   alone:

   ```sh
   sudo cp firmware/99-cyclo-tastatur.rules /etc/udev/rules.d/
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```
3. Add the user of the control to the `dialout` group (or keep the rule with `MODE="0666"`).
4. Start LCNC-Cyclo – the keyboard is found automatically, even if it is plugged in later. Do not
   load the old `heidenhain.py` any more.

**Caution with the potentiometers:** the analogue inputs of the Giga only tolerate **3.3 V**. The
two potentiometers must be connected to 3.3 V and GND, not to 5 V.

## Troubleshooting the upload

**“dfu-util: No DFU capable USB device available … exit status 74”** – compiling worked, only the
upload did not. Under Linux the access right to the Giga in bootloader mode is usually missing:

1. Install the udev rule (it also contains the upload rights) or the rule of the Arduino core:
   `sudo ~/.arduino15/packages/arduino/hardware/mbed_giga/*/post_install.sh`
2. `sudo udevadm control --reload-rules && sudo udevadm trigger`, unplug the USB cable and plug it in
   again.
3. If it still does not work: **press the RST button on the Giga twice quickly** – the LED pulses
   green, the Giga waits in the bootloader – and click *Upload* immediately. `lsusb` then shows
   `2341:0366`.

Use a data cable (not a pure charging cable) and plug the Giga directly into the PC, not via a
passive hub.

## Firmware messages

One text line per event: `D name` / `U name` (control key pressed/released), `d name` / `u name`
(keyboard key, info only), `P f s` (potentiometers in %), `H` (heartbeat every second), `I id`
(answer to `?`). To try it out without LCNC-Cyclo: `cat /dev/cyclo-tastatur`.
