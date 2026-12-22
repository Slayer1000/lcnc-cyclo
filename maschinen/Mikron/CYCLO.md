# Mikron VCE 1000 unter LCNC-Cyclo

Start: `cyclo-start ~/…/maschinen/Mikron/Mikron.ini` – zeigt zuerst den Schritt *Mikron
vorbereiten* (`[CYCLO_START]`): Maschine einschalten, Referenztaste drücken, die Antriebe referenzieren
selbst; erst danach startet LinuxCNC und übernimmt EtherCAT. Wer `linuxcnc Mikron.ini` direkt startet,
bekommt den Schritt nicht.

| Datei | Zweck |
|---|---|
| `cyclo_ohne_panel.hal` | (HALFILE) Betriebsart der Antriebe, Tastsignal → `motion.probe-input`, Spindelsperre |
| `seiten/maschine.py` | Seite *Maschine* unter Status – Ersatz für das PyVCP-Panel ohne Easy Probe |
| `cyclo_postgui.hal` | (POSTGUI_HALFILE) verbindet die Pins `cyclo.maschine.*` der Seite |
| `seiten/spindel.py` | Seite *Spindel*: Umrichter per USS (Drehzahl, Strom, Leistung, Störungen, Parameter), siehe `USS.md` |
| `cyclo_uss.hal` | (HALFILE) lädt die USS-Komponente `cyclo-uss` (Port hier einstellen) |
| `cyclo_spindel.hal` | (POSTGUI_HALFILE) verbindet `cyclo-uss.*` mit den Pins `cyclo.spindel.*` der Seite |

Nullpunkte (`linuxcnc.var`, `5axis.var`) und Werkzeugtabelle (`5axis.tbl`) schreibt LinuxCNC im Betrieb.
Sie sind nicht in Git (`.gitignore`); im Repo liegen nur `*.vorlage`, aus denen `cyclo-start` fehlende
Dateien anlegt. Ein `git pull` überschreibt also nie Nullpunkte oder Werkzeuge der Maschine.

Genauso die Spannmitteltabelle `spannmittel.json` (*Tabellen → Spannmittel*): Die Vorlage enthält den
**NC-Schraubstock 165** (aus `cyclo/examples/spannmittel/NC_Schraubstock.step`), aber **nicht
aufgespannt** – die Lage auf dem Tisch ist an der Maschine noch nicht vermessen. Am einfachsten im Manuell-Betrieb
unter *Antasten → Lage Spannmittel* antasten und mit *Spannmittellage setzen* übernehmen. Oder im
Bereich *Aufspannung* „Dieses Spannmittel ist aufgespannt“ anhaken und die *Lage* (feste Spannfläche,
Mitte, Auflage) samt Drehung von Hand eintragen. Danach rechnet die Kollisionsprüfung mit dem
Schraubstock.

**Datensicherung:** Knopf *Aus* fragt vor Herunterfahren, Neustart und Beenden, ob gesichert werden
soll (`[CYCLO_BACKUP]`, Hilfe *Einrichten → Datensicherung*). Die ZIP enthält den ganzen Ordner hier samt
Nullpunkten, Werkzeugen, Tabellen und `mde.sqlite`, dazu Programme, Einstellungen, nicht versionierte Dateien im Repo und die
Systemdateien (`~/.ssh` nur mit `SSH = 1`). Nach einem Plattentausch: Installationsskript, dann `cyclo-backup restore <Name>`.

Ablagen unter *Dateien*: Programme (`~/linuxcnc/nc_files`), Server (`/mnt/datenpool/NC_Files`, siehe
`[CYCLO_FILES]`) und die mitgelieferten Beispiele.

`postgui_call_list.hal`, `custom_postgui.hal`, `Probe_postgui.hal` und `Probe_panel.xml` braucht nur noch
Axis.

## Hinweise

* **Kinematik:** seit 18.11.2026 `xyzbh-kins sparm=identityfirst` (X Y Z + B-Schwenkkopf, 4 Gelenke,
  keine Hilfsachsen C/W mehr). Vorher `5axiskins coordinates=xyzbcw` mit 6 Gelenken; die alten
  Dateien liegen als `Mikron.ini.5axiskins`, `Mikron.hal.5axiskins`, `cyclo_postgui.hal.5axiskins`
  und `macros/5axiskins/` daneben (zurück: diese über die aktuellen kopieren).
  Pivot-Länge 103,757 mm (`setp xyzbh-kins.pivot-length`), Werkzeuglänge kommt aus
  `motion.tooloffset.z`. **An der Maschine prüfen:** B schwenken mit TCP ein – die Spitze muss
  stehen bleiben. Weicht sie in die falsche Richtung aus, in `Mikron.hal`
  `setp xyzbh-kins.b-direction -1` eintragen.
* **TCP:** wie in der LinuxCNC-Dokumentation `M428` = TCP ein (switchkins Typ 1 = xyzbh-kins),
  `M429` = TCP aus (Typ 0 = Identität, Startzustand). Früher war es an dieser Maschine umgekehrt
  (Remaps geändert am 14.11.2026) – eigene Programme, die `M429` für TCP ein benutzen, auf `M428`
  umstellen. `[CYCLO]`: `M128 = M428`, `M129 = M429`, `TCP_PIN = kinstype.is-1`.
* In der alten `custom_postgui.hal` waren *Druckluft 4 bar* und *6 bar* an den Leuchten vertauscht
  beschriftet; auf der Seite gehört jede Leuchte zum gleichnamigen Signal.
* *Taster ein* ist jetzt ein Schalter (der alte PyVCP-Knopf war ein Taster). Der unbenutzte Knopf
  *Tool Probe* ist entfallen.
* Die Gelenkwerte hängen direkt an `joint.N.pos-fb` (die alten Signale `:jx` … hatten keine Quelle).
* Für die Referenz ist kein automatischer Prüfbefehl (`CHECK`) eingetragen: Solange LinuxCNC nicht
  läuft, liefert der EtherCAT-Master die Prozessdaten des CAN-Gateways (EL6751) nicht zuverlässig.
  Der Schritt vor dem Start fragt deshalb nur nach Bestätigung.
