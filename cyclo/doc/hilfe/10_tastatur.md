# Maschinentastatur TE 420

[← Inhalt](README.md)

Die originale Maschinentastatur TE 420 hängt über einen **Arduino Giga R1** am PC. Der Giga
liest die Tastenmatrix und meldet sich am USB als **Verbundgerät**:

| Teil | Tasten | geht an |
|---|---|---|
| **USB-Tastatur** | Schreibmaschinenfeld (A–Z, Satzzeichen, SPACE, RET, Backspace), Ziffernblock 0–9 und Punkt, **ENT** (Return), **NO ENT** (Umschalt+Return), **END** (Ende), **DEL** (Entf), Pfeiltasten | das ganze Betriebssystem – jede Anwendung, die Tastatureingaben annimmt |
| **Datenkanal** (`/dev/cyclo-tastatur`) | Bahn- und Programmfunktionen (L, C, CC, CR, CT, RND, CHF, APPR DEP, FK, TOOL DEF/CALL, CYCL DEF/CALL, LBL SET/CALL, STOP, PGM CALL, TOUCH PROBE, GOTO), Betriebsarttasten, Achstasten X Y Z IV V, Q P I, CE, ±, PGM MGT, MOD, HELP, ERR, CALC, Override-Potis F% und S% | nur LCNC-Cyclo |

Die Maus ist ein eigenes Gerät und wird nicht beeinflusst. Der Giga sendet nur Änderungen, und er
blockiert nie: Liest am PC niemand mit, verwirft er die Meldungen, die USB-Tastatur geht weiter.

## Wirkung der Tasten in LCNC-Cyclo

| Taste | Wirkung |
|---|---|
| L, C, CC, CR, CT, RND, CHF, APPR DEP, FK, TOOL DEF/CALL, CYCL DEF/CALL, LBL SET/CALL, STOP, PGM CALL, TOUCH PROBE, GOTO | wie die Funktionstasten im [Dialog-Editor](02_programmieren.md#dialog-editor-eingabe-mit-dialogfragen) – in Programmieren und im MDI |
| ENT · NO ENT · END · DEL · Pfeile | über die USB-Tastatur: Dialog weiter, Wert weglassen, Satz beenden, Satz löschen, Cursor |
| Pfeile · Bild↑/↓ · [ ] (Manuell) | Achsen verfahren wie in Axis, mit Umschalt/Strg im Eilgang – siehe [Pfeiltasten](04_manuell.md#pfeiltasten-wie-axis) |
| Manueller Betrieb (`HAND`) · El. Handrad (`Lenkrad`) | Manuell → Handbetrieb |
| Positionieren mit Handeingabe (`Load_Hand`) | Manuell → MDI |
| Programmlauf Einzelsatz (`Load_Einzelsatz`) | Programmlauf mit Einzelsatz |
| Programmlauf Satzfolge (`Load_Programm`) | Programmlauf |
| Programmieren (`Load_Prog`) | Programmieren |
| Programm-Test (`RUN_Prog`) | Programmieren mit Simulation |
| PGM MGT (`PGM_MGT`) | Dateien |
| X Y Z IV V | Achsbuchstabe in die Eingabe (IV/V = 4./5. Achse der Maschine, bei der Mikron VCE 1000 B) |
| Q · P · I | Zeichen in die Eingabe |
| CE | Eingabefeld leeren |
| Ist-Position übernehmen (Fadenkreuz) | nach einer Achstaste den aktuellen Wert der Achse in die Eingabe, z. B. `X` → `X+123.456` |
| ± | Vorzeichen der letzten Zahl in der Eingabe wechseln |
| HELP · MOD · CALC · ERR | Hilfe · Einstellungen · Taschenrechner · Meldungen |
| Potis F% / S% | Vorschub- und Drehzahl-Override 0…150 % (wie die Regler der Herstellerleiste) |

**Die Betriebsarttasten starten nichts.** NC-Start und NC-Stopp liegen auf der Maschinentafel bzw.
in der Herstellerleiste. Im alten `heidenhain.py` war „RUN_Prog“ auf *Programm starten* gelegt; das
ist die Betriebsarttaste *Programmlauf Satzfolge* und startet hier bewusst kein Programm.

Die Zuordnung lässt sich in der INI ändern (Tastennamen wie im Tastaturtest):

```ini
[CYCLO_KEYBOARD]
DEVICE = auto                 # auto: /dev/cyclo-tastatur bzw. /dev/serial/by-id/*Giga*; off = aus
Lenkrad = mode:manual/jog
Zentrieren_Num_Pad =          # leer = ohne Funktion
Achse_V = text:C
```

Mögliche Wirkungen: `action:<Steuerungstaste>`, `mode:<start|files|tables|program|manual|run>[/jog|mdi|single|auto|test]`,
`text:<Zeichen>`, `axis:<Nummer>`, `fn:<help|settings|calc|messages|ce|sign|actpos>`.

## Tastaturtest

**Einstell. → Matrixtastatur testen…** zeigt die Verbindung, die Potistellung und jede gedrückte Taste
mit ihrer Wirkung. Tasten, die der Firmware noch unbekannt sind, erscheinen als `R<Zeile>C<Spalte>`;
dann in `firmware/te420_giga/te420_giga.ino` in der Tabelle `KEYS` eintragen.

## Einrichten

1. **Firmware** `firmware/te420_giga/te420_giga.ino` mit der Arduino IDE auf den Giga laden (Board
   *Arduino Giga R1*, Core *Arduino Mbed OS GIGA Boards*). Oben in der Datei: `LAYOUT_DE` (deutsche
   Tastaturbelegung am PC) und `UPPERCASE_DEFAULT` (Buchstaben groß, mit SHIFT klein).
2. **udev-Regel** installieren – fester Name `/dev/cyclo-tastatur`, ModemManager lässt die Schnittstelle
   in Ruhe:

   ```sh
   sudo cp firmware/99-cyclo-tastatur.rules /etc/udev/rules.d/
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```
3. Den Benutzer der Steuerung in die Gruppe `dialout` aufnehmen (oder die Regel mit `MODE="0666"` lassen).
4. LCNC-Cyclo starten – die Tastatur wird automatisch gefunden, auch wenn sie später eingesteckt wird.
   Das alte `heidenhain.py` nicht mehr laden.

**Achtung Potis:** Die Analogeingänge des Giga vertragen nur **3,3 V**. Die beiden Potis müssen an
3,3 V und GND hängen, nicht an 5 V.

## Fehlerbehebung beim Hochladen

**„dfu-util: No DFU capable USB device available … exit status 74“** – Übersetzen hat geklappt, nur das
Hochladen nicht. Unter Linux fehlt meist das Zugriffsrecht auf den Giga im Bootloader-Modus:

1. udev-Regel installieren (enthält auch die Upload-Rechte) bzw. die Regel des Arduino-Cores:
   `sudo ~/.arduino15/packages/arduino/hardware/mbed_giga/*/post_install.sh`
2. `sudo udevadm control --reload-rules && sudo udevadm trigger`, USB-Kabel ab- und wieder anstecken.
3. Klappt es immer noch nicht: **RST-Taste am Giga zweimal schnell drücken** – die LED pulsiert grün,
   der Giga wartet im Bootloader – und sofort *Hochladen* klicken. `lsusb` zeigt dann `2341:0366`.

Ein Datenkabel verwenden (kein reines Ladekabel) und den Giga direkt am PC anstecken, nicht über einen
passiven Hub.

## Meldungen der Firmware

Eine Textzeile je Ereignis: `D name` / `U name` (Steuerungstaste gedrückt/losgelassen), `d name` / `u name`
(Tastatur-Taste, nur Info), `P f s` (Potis in %), `H` (Lebenszeichen jede Sekunde), `I kennung`
(Antwort auf `?`). Zum Ausprobieren ohne LCNC-Cyclo: `cat /dev/cyclo-tastatur`.
