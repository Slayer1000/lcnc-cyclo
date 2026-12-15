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

**Fehlersuche an der Schnittstelle**

```sh
python3 tools/uss_test.py --port /dev/ttyS0 loopback            # TxD/RxD gebrückt (RS232: Pin 2-3)
python3 tools/uss_test.py --port /dev/ttyS0 ping --loop         # Dauerping, Strg+C beendet
```

`loopback` prüft nur den Port am Rechner (ohne Wandler/Umrichter): Brücke stecken, kommt der
Text zurück, sendet und empfängt die Schnittstelle. `ping --loop` sendet weiter, auch wenn keine
Antwort kommt, und zählt OK/Fehler mit – so kann man in Ruhe die LEDs am Wandler (z. B. Phoenix
PSM-EG-RS232/RS485) und die USS-Anzeige am Umrichter (P001 = 6) ansehen.

**Umstellen per Skript** (LinuxCNC vorher beenden; macht immer erst eine Sicherung nach
`~/umrichter_sicherung/`):

```sh
maschinen/Mikron/uss_umstellen.sh bus      # P006=0, P093=1, P001=0, P910=1 (RAM + EEPROM)
maschinen/Mikron/uss_umstellen.sh analog   # zurück: P910=4, P006=1, P093=0, P001=6
maschinen/Mikron/uss_umstellen.sh backup   # nur sichern
```

**Ist-Stand Mikron (15.12.2026):** Beckhoff C6920 COM X109 (`/dev/ttyS0`) → 1:1-Kabel Sub-D 9
(alle Adern, RTS wird gebraucht!) → Phoenix PSM-EG-RS232/RS485-P/2D → PROFIBUS-Kabel → Siemens-Stecker
(Abschluss ON) am Umrichter.

| Phoenix | Stellung |
|---|---|
| S1 (RS232) | DTE |
| X6 | 3–4 (RTS = 1 heißt Senden) |
| 180R BUS-END | OFF (Abschluss im Siemens-Stecker) |
| Versorgung | 24 V / 0 V |

Der Phoenix schaltet die Senderichtung über RTS. Deshalb `--rts high`: Das Programm setzt RTS nur
während des Sendens und schaltet nach der berechneten Sendezeit (14 Zeichen × 11 Bit) sofort auf
Empfang, weil der Umrichter sehr schnell antwortet. `tcdrain` war dafür zu langsam (Antwortanfang fehlte).
Ein gekreuztes 3-Draht-Nullmodemkabel geht nicht (kein RTS).
Grün/Rot am Siemens-Stecker sind beim Phoenix gegenüber dem USB-Adapter getauscht.

## Seite *Spindel* in Cyclo

Unter *Status → Spindel* (`seiten/spindel.py`) stehen Drehzahl, Frequenz, Motorstrom, Moment,
geschätzte Leistung, Zwischenkreisspannung, Balken für Leistung, Strom und Drehzahl, ein Verlauf der
letzten 60 s, Zustand und Störungen (mit Klartext und *Störung quittieren*) sowie die wichtigsten
Umrichterparameter.

Die Werte liefert die HAL-Komponente `cyclo-uss` (`cyclo/bin/cyclo_uss.py`), geladen in `cyclo_uss.hal` (HALFILE), verbunden in
`cyclo_spindel.hal` (zweite `POSTGUI_HALFILE` in `Mikron.ini`). Sie liest nur; das Steuerwort wird
ignoriert. Fehlt der Adapter, startet LinuxCNC trotzdem, die Leuchte *Verbindung* bleibt rot.

- **Drehzahl** = Ausgangsfrequenz × 60 / Polpaare (Spindel 4-polig → 2 Polpaare). P135 des Umrichters
  rechnet mit P082/P081 und passt deshalb nicht zur echten Drehzahl; er steht nur zum Vergleich da.
- **Leistung** = Moment (P133, % vom Nennmoment) × P085 × Frequenz / P081. Im U/f-Betrieb schätzt der
  Umrichter das Moment nur grob, die Leistung ist ein Richtwert.
- Ein Lesezyklus dauert bei 9600 Baud etwa 30 ms; Frequenz und Zustand kommen mit jedem Telegramm,
  Strom/Moment/Zwischenkreis reihum. Mit P092 = 7 und `--baud 19200` doppelt so schnell.
- Statt `/dev/ttyUSB0` besser den festen Namen nehmen: `ls /dev/serial/by-id/`.
- Ohne Maschine ausprobieren: `python3 cyclo/bin/cyclo_uss.py --sim --no-hal` zeigt die Werte in der Konsole.

## Spindel per USS steuern (seit 14.12.2026)

`cyclo-uss --control` sendet mit jedem Telegramm Steuerwort und Frequenzsollwert:
`spindle.0.on` → EIN/AUS1, Vorzeichen von `spindle.0.speed-out` → rechts (M3) / links (M4),
Betrag → Frequenz (1/min × Polpaare / 60, begrenzt auf P013). Die Mesa-Pins spinout, spinena und
spindir sind in `Mikron.hal` auskommentiert (`#MESA`).

Umrichter: **P006 = 0**, **P910 = 1**, **P093 = 1** (s). Damit hört der Umrichter nicht mehr auf
die Klemmen (außer AUS2/AUS3, falls über P051–P055 belegt) und schaltet mit F008 ab, wenn eine
Sekunde lang kein Telegramm kommt (Kabel ab, LinuxCNC beendet) – die Spindel trudelt dann aus.

Nach einer Störung startet die Spindel nach dem Quittieren erst wieder, wenn sie einmal aus war
(M5 bzw. Spindel aus), damit sie nicht unerwartet anläuft.

Zurück auf analog: `#MESA`-Zeilen in `Mikron.hal` aktivieren, in `cyclo_uss.hal` `--control` und
die beiden Steuer-Netze entfernen, am Umrichter P910 = 4 und P006 = 1.

## Klemmleiste X1 im Busbetrieb

| Klemmen | Funktion | Busbetrieb |
|---|---|---|
| 1–4 | Analogsollwert (Mesa spinout) | kann ab |
| 5 / 6 | Motor-PTC (P087 = 1) | **bleibt**, sonst F004 |
| 7, 8, 9 | DIN-Versorgung, EIN rechts, Umkehr (Mesa spinena/spindir) | kann ab |
| 10–12 | DIN3–5 (Festfrequenzen, unbenutzt) | frei – siehe Not-Aus |
| 13 / 14 | RS485 intern | **frei lassen** (Bus läuft über Sub-D) |
| 18–20 | Relais RL1 läuft (P061 = 1), RL2 Frequenz erreicht (P062 = 7) → at-speed EL1008_S1.din-1 | **bleibt** |

Abgeklemmte Adern isolieren und beschriftet lassen (Rückweg: `uss_umstellen.sh analog`).

**Offen (Not-Aus):** Im Fernbetrieb wirken AUS2/AUS3 über die Klemmen weiter (P051–P055).
Kontakt aus der Not-Aus-Kette auf Klemme 10 (DIN3) und P053 = 4 (AUS2) → Umrichter schaltet bei
Not-Aus hart ab, unabhängig vom Bus. Nicht nötig, wenn der Not-Aus den Umrichter schon per
Netzschütz abschaltet.
