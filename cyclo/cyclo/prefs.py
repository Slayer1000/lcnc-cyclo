"""Persönliche Einstellungen (je Benutzer) – ~/.config/lcnc-cyclo/einstellungen.json.

Neue Option: einen Eintrag in ``OPTIONS`` ergänzen. Die Einstellungsseite baut sich daraus
selbst auf (Gruppe = Reiter), abgefragt wird mit ``prefs.get("schluessel")``.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from .i18n import _t

PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "lcnc-cyclo",
                    "einstellungen.json")


@dataclass
class Option:
    key: str
    group: str          # Reiter auf der Einstellungsseite
    label: str
    default: object
    help: str = ""
    choices: list = field(default_factory=list)  # [(Wert, Text)] für Auswahllisten
    minimum: float | None = None
    maximum: float | None = None
    requires: str = ""   # nur wirksam, wenn diese (Ja/Nein-)Option an ist – sonst ausgegraut
    hidden: bool = False  # nicht als Feld zeigen (eigene Bedienung auf der Seite, z. B. Gamepad-Belegung)


def _options() -> list[Option]:
    return [
        Option("auto_g43", _t("Bedienung"), _t("Werkzeuglänge im Handbetrieb automatisch einrechnen (G43)"), False,
               _t("Ist ein Werkzeug eingewechselt, aber seine Längenkorrektur nicht aktiv (z. B. nach dem "
                  "Einschalten), schaltet Cyclo im Handbetrieb G43 ein. Die Positionsanzeige zeigt dann immer "
                  "die Werkzeugspitze, wie an einer TNC. Aus: LinuxCNC-Verhalten, die Anzeige bezieht sich bis "
                  "zum ersten TOOL CALL bzw. G43 auf die Spindelnase.")),
        Option("text_live_compile", _t("Bedienung"), _t("Bei ausgeschaltetem Dialog-Editor sofort neu berechnen"), False,
               _t("Aus (Standard): Im freien Texteditor wird während des Tippens nur das Rohteil (BLK FORM) "
                  "nachgeführt. Übersetzung, Bahn und Simulation werden erst beim Wiedereinschalten des "
                  "Dialog-Editors oder mit „Neu berechnen“ aktualisiert – das spart bei großen Programmen "
                  "viel Rechenzeit. Vor NC-Start wird immer neu berechnet.")),
        Option("probe_auto_on", _t("Bedienung"), _t("Funktaster vor dem Antasten prüfen und automatisch einschalten"),
               True,
               _t("Vor jedem Antasten fragt Cyclo den Bereit-Eingang des Funktasters ab (INI [CYCLO] "
                  "PROBE_READY_PIN). Ist der Taster aus, schaltet es ihn ein (PROBE_ON_PIN bzw. PROBE_ON_MDI) und "
                  "wartet bis PROBE_ON_TIMEOUT Sekunden; meldet er sich nicht, startet das Antasten nicht. "
                  "Aus: nur prüfen und warnen. Für kabelgebundene Taster ohne Bedeutung (nichts eingetragen).")),
        Option("park_position", _t("Bedienung"), _t("Parkposition (Maschinenkoordinaten, G53)"), "",
               _t("Position zum Ausschalten, z. B. „X990 Y500 Z-10“ – nahe den Referenzschaltern, damit die "
                  "Referenzfahrt beim nächsten Einschalten kurz bleibt. Angefahren mit dem Softkey "
                  "„Parkposition“ (Handbetrieb und Referenz anfahren). Z fährt zuerst, wenn es nach oben geht, "
                  "sonst zuletzt. Leer: Wert aus INI [CYCLO] PARK_POSITION.")),
        Option("park_feed", _t("Bedienung"), _t("Vorschub zur Parkposition (mm/min, 0 = Eilgang)"), 0.0,
               _t("0: INI [CYCLO] PARK_FEED, ist dort nichts eingetragen, im Eilgang (G0)."), minimum=0.0),
        Option("gamepad_on", _t("Gamepad"), _t("Gamepad (Xbox-Controller) zum Verfahren im Handbetrieb"), True,
               _t("Ein Controller an /dev/input/js* verfährt die Maschine in der Betriebsart Manuell: "
                  "Sticks stufenlos, Steuerkreuz und Tasten in Schritten. Controller und Belegung: Reiter „Gamepad-Belegung“.")),
        Option("gamepad_enable", _t("Gamepad"), _t("Nur mit gehaltener Zustimmtaste verfahren"), True,
               _t("Empfohlen: Bewegungen nur, solange die Zustimmtaste (Standard LB) gedrückt ist – "
                  "loslassen hält sofort an. Aus: jeder Stickausschlag fährt."), requires="gamepad_on"),
        Option("gamepad_rotary_enable", _t("Gamepad"), _t("Schwenkachse nur mit eigener Zustimmtaste (RB)"), True,
               _t("Die 4. Achse (z. B. B) fährt nur, solange ihre Zustimmtaste (Standard RB) gehalten wird; "
                  "X/Y/Z mit LB. So dreht B nicht mit, wenn man Z am rechten Stick nicht ganz gerade bewegt. "
                  "Beide gehalten: alle Achsen. Aus: LB gibt alle Achsen frei."), requires="gamepad_on"),
        Option("gamepad_deadzone", _t("Gamepad"), _t("Totzone der Sticks (%)"), 20.0,
               _t("Kleine Ausschläge um die Mitte werden nicht gefahren (Sticks stehen selten genau auf 0)."),
               minimum=0.0, maximum=50.0, requires="gamepad_on"),
        Option("gamepad_device", _t("Gamepad"), _t("Gerät"), "auto",
               _t("„auto“: erster Controller unter /dev/input/js*, sonst fester Pfad, z. B. /dev/input/js1."),
               requires="gamepad_on"),
        Option("gamepad_map", _t("Gamepad"), "", {}, hidden=True),
        Option("gamepad_cal", _t("Gamepad"), "", {}, hidden=True),
        Option("key_jog", _t("Bedienung"), _t("Verfahren mit den Pfeiltasten (wie Axis)"), True,
               _t("Betriebsart Manuell: ←/→ X, ↑/↓ Y, Bild↑/Bild↓ Z, [ / ] 4. Achse – solange gedrückt; "
                  "mit Umschalt oder Strg im Eilgang. Mit gewählter Schrittweite je Tastendruck ein Schritt. "
                  "Nicht, während ein Eingabefeld den Fokus hat.")),
        Option("share_host", _t("Tauschlaufwerk"), _t("Server (IP-Adresse)"), "",
               _t("Server mit den NC-Programmen, am besten als IP (z. B. 192.168.21.105) – dann sucht der "
                  "Rechner nicht per Broadcast nach dem Namen. Leer: Tauschlaufwerk aus (bzw. INI [CYCLO] "
                  "SHARE_HOST). Einrichten samt SSH-Schlüssel: Befehl cyclo-tauschlaufwerk.")),
        Option("share_user", _t("Tauschlaufwerk"), _t("Benutzer auf dem Server"), "", _t("SSH-Benutzer; leer: INI SHARE_USER bzw. "
               "derselbe Name wie hier.")),
        Option("share_path", _t("Tauschlaufwerk"), _t("Ordner auf dem Server"), "", _t("z. B. /Datenpool/LinuxCNC/NC_Files; "
               "leer: INI SHARE_PATH.")),
        Option("share_port", _t("Tauschlaufwerk"), _t("SSH-Port"), 22, minimum=1, maximum=65535),
        Option("share_key", _t("Tauschlaufwerk"), _t("SSH-Schlüssel"), "", _t("Leer: Standardschlüssel (~/.ssh/id_ed25519 …). "
               "Anmeldung nur per Schlüssel, nie per Passwort.")),
        Option("share_limit", _t("Tauschlaufwerk"), _t("Bandbreite begrenzen (KByte/s, 0 = frei)"), 2000,
               _t("Schont Netzwerk und Rechner während der Übertragung. NC-Programme sind klein – 2000 KByte/s "
                  "reichen völlig."), minimum=0, maximum=1000000),
        Option("share_presetter", _t("Tauschlaufwerk"), _t("Werkzeugvermessung: Ordner auf dem Server"), "",
               _t("Ordner, in den das Voreinstellgerät (Zoller) seine XML-Dateien legt, z. B. "
                  "/Datenpool/LinuxCNC/Tooltable. Neue Messungen werden geholt, in den "
                  "lokalen Ordner Werkzeugvermessung gelegt und wie gewohnt in die Werkzeugtabelle übernommen. "
                  "Abgefragt wird mit „Messwerte einlesen“ (Werkzeugverwaltung) oder M100. "
                  "Leer: INI [CYCLO] SHARE_PRESETTER bzw. aus.")),
        Option("share_presetter_interval", _t("Tauschlaufwerk"),
               _t("Werkzeugvermessung automatisch: Server alle … Sekunden fragen"),
               30, minimum=5, maximum=3600, requires="presetter_auto"),
        Option("share_presetter_move", _t("Tauschlaufwerk"),
               _t("Werkzeugvermessung: geholte Dateien auf dem Server nach importiert/ verschieben"), True,
               _t("Wie beim früheren Netzlaufwerk bleibt im Ordner nur, was noch neu ist. Aus: Dateien bleiben "
                  "liegen, Cyclo merkt sich Name, Größe und Zeit und holt sie erst nach einer Änderung wieder.")),
        Option("share_local", _t("Tauschlaufwerk"), _t("Lokaler Ordner für geholte Programme"), "",
               _t("Leer: Ordner „Tauschlaufwerk“ im Programmordner. Gefräst wird immer von dieser lokalen Kopie.")),
        Option("backup_ask", _t("Sicherung"), _t("Beim Ausschalten fragen, ob gesichert werden soll"), True,
               _t("Knopf „Aus“: Vor Herunterfahren, Neustart des Rechners und Beenden von LinuxCNC fragt Cyclo, "
                  "ob die Maschinendaten gesichert werden sollen (Nullpunkte, Werkzeuge, Tabellen, MDE, "
                  "Programme, Einstellungen). Die Sicherung läuft, nachdem LinuxCNC beendet ist, und landet als "
                  "ZIP lokal in ~/cyclo-sicherung und auf dem Server. Bei welchen Aktionen gefragt wird: INI "
                  "[CYCLO_BACKUP] ASK.")),
        Option("backup_path", _t("Sicherung"), _t("Ordner auf dem Server"), "",
               _t("z. B. /Datenpool/LinuxCNC/Sicherung – Server, Benutzer und Schlüssel wie beim Tauschlaufwerk. "
                  "Leer: INI [CYCLO_BACKUP] SERVER_PATH; ist auch dort nichts eingetragen, wird nur lokal "
                  "gesichert.")),
        Option("backup_keep", _t("Sicherung"), _t("Sicherungen auf dem Server behalten"), 30,
               _t("Ältere Sicherungen dieser Maschine werden auf dem Server gelöscht. 0 = alle behalten."),
               minimum=0, maximum=1000),
        Option("presetter_auto", _t("Bedienung"), _t("Werkzeugvermessung automatisch einlesen"), False,
               _t("Aus (Vorgabe): Messdaten vom Voreinstellgerät (Ordner Werkzeugvermessung bzw. Server) werden "
                  "nur übernommen, wenn du in der Werkzeugverwaltung „Messwerte einlesen“ drückst oder M100 "
                  "aufrufst. An: zusätzlich im Stillstand im Hintergrund.")),
        Option("show_sysload", _t("Anzeige"), _t("Systemlast unten rechts anzeigen"), False,
               _t("Zeigt unter NC-Stopp die Auslastung der isolierten Echtzeit-Kerne (RT), der Kerne für die "
                  "Oberfläche (GUI) und den belegten Arbeitsspeicher (RAM). Gelb ab 60 %, rot ab 85 %. "
                  "Die Kernnummern stehen im Tooltip.")),
        Option("sim_service", _t("Simulation"), _t("Abtragssimulation rechnen"), "local",
               _t("In der Oberfläche (Standard): wie bisher auf diesem Rechner, im Prozess der Oberfläche. "
                  "Im Simulationsdienst: Der Abtrag wird vom Dienst cyclo-simd gerechnet – auf diesem Rechner mit "
                  "niedrigster Priorität oder auf einem anderen Rechner. Die Oberfläche bleibt flüssig. Ist der "
                  "Dienst nicht erreichbar, rechnet die Oberfläche wie bisher selbst."),
               choices=[("local", _t("In der Oberfläche")), ("service", _t("Im Simulationsdienst cyclo-simd"))]),
        Option("sim_tool_display", _t("Simulation"), _t("Werkzeug in der Simulation"), "tool",
               _t("Pfeil: schnelle Markierung an der Spitze. Fräswerkzeug: Schneide und Schaft in echter Form "
                  "(Kugel, Bohrerspitze, Eckenradius, Schwenkwinkel). Halter mit Fräswerkzeug: zusätzlich der "
                  "zugeordnete Halter aus Tabellen → Halter."),
               choices=[("arrow", _t("Pfeil")), ("tool", _t("Fräswerkzeug")),
                        ("holder", _t("Halter mit Fräswerkzeug"))]),
        Option("sim_service_quality", _t("Simulation"), _t("Qualität im Dienst"), "auto",
               _t("Wie fein der Simulationsdienst den Abtrag rechnet (Zellen des Rasters). Automatisch: die "
                  "Empfehlung aus dem Leistungstest des Dienst-Rechners. Feinere Stufen zeigen kleine Absätze, "
                  "Restmaterial und Oberflächen genauer, brauchen aber mehr Rechenzeit im Dienst und mehr "
                  "Daten im Netz. Die Anzeige verkleinert sehr feine Raster beim Zeichnen, damit die Oberfläche "
                  "flüssig bleibt; Abtrag und Befunde kommen aus der feinen Rechnung. Rechnet die Oberfläche "
                  "selbst (Dienst aus oder nicht erreichbar), gilt immer „Normal“."),
               choices=[("auto", _t("Automatisch (Leistungstest des Dienstes)")),
                        ("220000", _t("Normal – wie in der Oberfläche (220 000 Zellen)")),
                        ("1000000", _t("Fein (1 Mio. Zellen)")),
                        ("4000000", _t("Sehr fein (4 Mio. Zellen)")),
                        ("16000000", _t("Höchste (16 Mio. Zellen)"))]),
        Option("sim_service_address", _t("Simulation"), _t("Adresse des Simulationsdienstes"), "",
               _t("Dienst auf diesem Rechner: Pfad zu seinem Socket, z. B. /run/cyclo-simd/cyclo-simd.sock; leer = "
                  "Standard ($XDG_RUNTIME_DIR/cyclo-simd.sock). Dienst auf einem anderen Rechner im Haus-LAN: "
                  "ws://rechner:port, z. B. ws://192.168.21.50:8765.")),
        Option("sim_service_token", _t("Simulation"), _t("Zugangsschlüssel des Simulationsdienstes"), "",
               _t("Nur für einen Dienst im Netz (ws://…): derselbe Schlüssel wie beim Dienst "
                  "(python3 -m cyclo_simd schluessel). Leer, wenn der Dienst keinen verlangt.")),
        Option("machine_3d", _t("Prüfungen"), _t("Maschine als 3D-Modell verwenden"), True,
               _t("Zeigt in der Simulation die Ansicht „Maschine“ (Tisch, Spannmittel, Kopf mit Achsstellung) und "
                  "ermöglicht die Maschinenkollision. Aus: keine Maschinenansicht, keine Maschinenkollision – "
                  "Rechenweg, Schwenkachsen und Verfahrbereich bleiben trotzdem richtig.")),
        Option("check_collision", _t("Prüfungen"),
               _t("Maschinenkollision: Kopf und Werkzeug gegen Tisch, Spannmittel und Rohteil"), True,
               _t("Prüft die ganze Bahn mit dem Maschinenmodell. Braucht ein Maschinenmodell, das zur eigenen "
                  "Maschine passt."), requires="machine_3d"),
        Option("check_limits", _t("Prüfungen"), _t("Verfahrbereich (Software-Endschalter)"), True,
               _t("Meldet, wenn eine Achse ihren Verfahrbereich verlässt (Grenzen aus der INI bzw. dem "
                  "Maschinenmodell, bezogen auf den Nullpunkt).")),
        Option("check_rapid", _t("Prüfungen"), _t("Eilgang im Material"), True,
               _t("Aus der Abtragssimulation: Eilgang (G0) schneidet Material.")),
        Option("check_below", _t("Prüfungen"), _t("Werkzeug unter Rohteilunterkante (Tisch)"), True,
               _t("Aus der Abtragssimulation: die Werkzeugspitze geht unter das Rohteil – meist in den Tisch "
                  "oder das Spannmittel.")),
        Option("check_holder", _t("Prüfungen"), _t("Schaft und Halter gegen Werkstück"), True,
               _t("Aus der Abtragssimulation: Material oberhalb der Schneidenlänge (LCUTS) bzw. an der "
                  "Halterkontur. Der Halter kommt aus Tabellen → Halter, zugeordnet im Werkzeug (Feld Halter); "
                  "Werkzeuge ohne Halter werden nur über LCUTS geprüft. Gilt auch bei geschwenkter B-Achse.")),
        Option("show_holder", _t("Prüfungen"), _t("Halter in der Maschinenansicht zeichnen"), True,
               _t("Zeichnet den zugeordneten Halter über dem Werkzeug."), requires="machine_3d"),
        Option("cad_orbit_center", _t("CAD"), _t("Umkreisen um"), "cursor",
               _t("Drehpunkt beim Drehen der CAD-Ansicht mit der Maus: der Punkt des Modells unter dem "
                  "Cursor (Standard; neben dem Modell die Modellmitte) oder immer die Modellmitte."),
               choices=[("cursor", _t("Unter dem Cursor")), ("center", _t("Modellmitte"))]),
        Option("cad_orbit_style", _t("CAD"), _t("Drehstil"), "free",
               _t("Frei (Standard): das Modell folgt der Maus in jede Richtung, auch über Kopf. "
                  "Drehteller: waagrecht ziehen dreht um die senkrechte Achse (Z), Z bleibt oben."),
               choices=[("free", _t("Frei")), ("turntable", _t("Drehteller"))]),
        Option("solidcraft_cli", _t("CAD"), _t("SolidCraft (Pfad zu solidcraft-cli)"), "",
               _t("Optional. SolidCraft separat installieren und hier das Programm solidcraft-cli (oder seinen "
                  "Ordner) eintragen, beim Flatpak einfach „flatpak“. Erst dann zeigt Programmieren den Arbeitsbereich „CAD-Modell“: STEP-Dateien "
                  "laden, Bohrungen, Taschen, Planflächen und Konturen anklicken und als Zyklus übernehmen. "
                  "Leer = aus.")),
    ]


OPTIONS: list[Option] = []
_values: dict = {}
_loaded_from: str | None = None


def options() -> list[Option]:
    if not OPTIONS:
        OPTIONS.extend(_options())
    return OPTIONS


def _load(path: str = None):
    global _values, _loaded_from
    path = path or PATH
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        _values = data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        _values = {}
    _loaded_from = path


SIM_CHECKS = {"check_rapid": "rapid", "check_below": "below", "check_holder": "holder"}

PRESETS = {
    # Umfang -> Werte der Prüf-Optionen (Einstellungen → Prüfungen, Schnellwahl)
    "all": {"machine_3d": True, "check_collision": True, "check_limits": True, "check_rapid": True,
            "check_below": True, "check_holder": True, "show_holder": True},
    "work": {"machine_3d": False, "check_collision": False, "check_limits": True, "check_rapid": True,
             "check_below": True, "check_holder": True, "show_holder": False},
    "basic": {"machine_3d": False, "check_collision": False, "check_limits": True, "check_rapid": True,
              "check_below": True, "check_holder": False, "show_holder": False},
    "off": {"machine_3d": False, "check_collision": False, "check_limits": False, "check_rapid": False,
            "check_below": False, "check_holder": False, "show_holder": False},
}


def enabled(key: str) -> bool:
    """Option an – und die Option, von der sie abhängt (``requires``), auch."""
    o = next((o for o in options() if o.key == key), None)
    if o is None or not get(key):
        return False
    return not o.requires or enabled(o.requires)


def sim_checks() -> frozenset:
    """Abtragsprüfungen, die gemeldet werden sollen (``ZMap.checks``, Auftrag an den Dienst)."""
    return frozenset(v for k, v in SIM_CHECKS.items() if enabled(k))


def get(key: str):
    if _loaded_from != PATH:
        _load()
    if key in _values:
        return _values[key]
    for o in options():
        if o.key == key:
            return o.default
    raise KeyError(key)


def set_many(values: dict, path: str = None):
    """Werte übernehmen und speichern (nur bekannte Schlüssel, Vorgaben werden nicht gespeichert)."""
    if _loaded_from != (path or PATH):
        _load(path)
    known = {o.key: o for o in options()}
    for k, v in values.items():
        if k not in known:
            continue
        if v == known[k].default:
            _values.pop(k, None)
        else:
            _values[k] = v
    path = path or PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(_values, f, indent=2, ensure_ascii=False)
