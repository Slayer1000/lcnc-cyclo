# Spindelumrichter per USS (MIDI MASTER MD1100/3)

Erster Schritt: Verbindung in der Konsole testen mit `cyclo/tools/uss_test.py`.
Die Spindel läuft dabei weiter analog über die Mesa 7i76, USS liest und schreibt nur Parameter.

## Anschluss

- Galvanisch getrennter USB-RS485-Adapter (FTDI) am Steuerungsrechner, erscheint als `/dev/ttyUSB0`.
- Umrichter Steuerklemmen X1: **13 = B/P (+)**, **14 = A/N (–)**, 0 V auf GND des Adapters.
  Alternativ Sub-D auf dem Bedienfeld (Pin 3 = B/P, Pin 8 = A/N, Pin 5 = 0 V), nie beide gleichzeitig.
- Geschirmte, verdrillte Leitung, Schirm einseitig auf PE, 120 Ω Abschluss an den Leitungsenden.
- Kommt keine Antwort: A und B tauschen (Hersteller benennen die Leitungen unterschiedlich).
- Benutzer muss in der Gruppe `dialout` sein: `sudo usermod -aG dialout $USER`, dann neu anmelden.
- `pip install pyserial` bzw. `sudo apt install python3-serial`.

## Parameter am Umrichter (vorher P009 = 3)

| Par. | Test | Betrieb | Bedeutung |
|---|---|---|---|
| P091 | 1 | 1 | Slave-Adresse |
| P092 | 6 | 7 | 9600 / 19200 Baud |
| P093 | 0 | 1 | Abschaltung mit F008 ohne Telegramm (s) |
| P094 | 400 | 400 | 100 % = 400 Hz = 12000 1/min |
| P095 | 2 | 2 | Frequenz absolut in 0,01 Hz |
| P910 | 4 | 1 oder 2 | 4 = Vor-Ort-Steuerung, USS darf Parameter lesen/schreiben und quittieren |
| P001 | 6 | 0 | Anzeige zeigt USS-Status: 001 OK, 100 Bus-Abschluss, 102 Prüfsumme, 104 Parität |

## Testablauf

```sh
cd cyclo
python3 tools/uss_test.py --port /dev/ttyUSB0 --raw ping
python3 tools/uss_test.py --port /dev/ttyUSB0 read 2 13 81 83 84
python3 tools/uss_test.py --port /dev/ttyUSB0 dump --file ~/umrichter_$(date +%F).json
python3 tools/uss_test.py --port /dev/ttyUSB0 status --loop
```

1. `ping` muss eine Antwort bringen. Die Anzeige blinkt bei jedem empfangenen Byte.
2. Beim `read` den Rohwert mit der Anzeige am Gerät vergleichen (z. B. P013). Daraus ergibt sich,
   ob Werte mit Nachkommastellen skaliert übertragen werden (400,00 Hz als 40000) oder nicht.
   Erst danach schreiben.
3. `write` schreibt einen Rohwert, fragt vorher nach und liest zur Kontrolle zurück.
   Ohne `--eeprom` ist der Wert nach Netz-Aus wieder weg, gut zum Ausprobieren.
4. `load datei.json` zeigt Unterschiede zur Sicherung, `--apply` schreibt sie.
   P009, P088, P091, P092, P910 und P944 werden dabei nie geschrieben.
5. `run` dreht die Spindel nur mit `--allow-run` und nur bei P910 = 1. Erst nach den Lesetests.

Ohne Hardware: `--sim` statt `--port`.
