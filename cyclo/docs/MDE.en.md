# Machine data collection (MDC)

[Deutsch](MDE.md) · **English**

While LinuxCNC is running, it logs the meter readings of an energy meter (Siemens SENTRON PAC3100,
Modbus RTU over RS485) and what the machine is doing. Run times can later be booked to projects.

## Parts

| Part | Task |
|---|---|
| `pac-tool` | Test the PAC3100: `show`, `watch`, `scan 801 2 --double`; `dump [--json file]` shows all measured values, counters, settings and device info; `set <key> <value>` changes a setting (backup to `~/pac_sicherung/` first, read back afterwards), e.g. `set energiezaehlung Bezug` or `set i_invert 2` |
| `cyclo-mde` | Service, `loadusr -W cyclo-mde` in the HAL; writes to `mde.sqlite` next to the INI |
| `cyclo/mde/store.py` | Database: meter readings, sessions, run times, projects, bookings, tariffs |
| Cyclo: Tables → MDC / Projects | View run times and book them to projects (also partly, with work step and remark), create projects (project no., description, client, customer number, supplier, order number, contact person, part no., quantity, delivery date, remark), export a project as CSV, change the electricity price with a valid-from date; the tab *Power supply* shows all PAC values (voltages, currents, power per phase, power factor, frequency, max/min, measuring period, meter readings), which the service writes every 5 s to `mde_live.json` next to the database |

## Setup

1. Connect the PAC3100 to its own USB-RS485 adapter (not on the USS bus of the drive):
   terminal 21 +/B → B (D+), 22 -/A → A (D−), 20 Com → GND of the adapter. 120 Ω at the end of the bus.
2. On the PAC: Settings → Communication → Modbus RTU, address 126, 19200 baud, 8N2 (factory setting).
3. `pac-tool --port /dev/ttyUSB1 show` – voltages and meter reading must match the display on the PAC.
   The PAC3100 has only one active energy counter (offset 801, double). What it counts is set on the device under
   SETTINGS > ENERGY COUNTER > ACTIVE ENERGY (factory setting NET/"SALDO"). For the costs set
   **IMPORT** ("BEZUG"); `pac-tool show` displays the setting.
4. Fill in the section `[MDE]` in the INI and enable `HALCMD = loadusr -W cyclo-mde`
   (template in `maschinen/Mikron/Mikron.ini`).

## What is stored

* every 60 s and on every change: meter reading of active and reactive energy, power
* run time sections: `program` (with file, SHA-1, result finished/aborted/error, pause time,
  tools, tool changes, peak power), `manual` (MDI/manual, spindle on), `idle`, `off`
  (E-stop/machine off) and `gap` (energy while LinuxCNC was not running)
* costs: kWh × electricity price (tariff with valid-from date) + optionally a machine hourly rate for
  `program`/`manual` (without pauses)

"Finished" or "aborted" is estimated from the highest program line reached: whoever got close to
the end of the file counts as finished. E-stop during the program always counts as aborted.

## Still open

* Evaluation per period and PDF report per project
* Server synchronisation (UUIDs and `synced` are already prepared)

## Starting afresh (counters and measured data to 0)

1. Exit LinuxCNC (the service `cyclo-mde` must be off).
2. `pac-tool --port … reset alles` – resets the energy counters and min/max on the PAC to 0.
3. `cyclo-mde --ini Mikron.ini --reset-data` – deletes meter readings, sessions, run times and
   bookings; projects and electricity prices stay. `mde.sqlite.<date>.bak` is created beforehand.
4. Start LinuxCNC.
