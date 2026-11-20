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
