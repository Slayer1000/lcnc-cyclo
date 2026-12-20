"""Maschinendatenerfassung (MDE): Energiezähler auslesen, Laufzeiten und Programme protokollieren,
Laufzeiten auf Projekte buchen und Strom-/Maschinenkosten auswerten.

* :mod:`.modbus`  – kleiner Modbus-RTU-Master (nur Funktion 03/04) ohne Fremdpakete außer pyserial
* :mod:`.pac`     – Siemens SENTRON PAC3100 (Registerkarte, Messwerte lesen) + simulierter Zähler
* :mod:`.store`   – SQLite-Datenbank (Zählerstände, Sitzungen, Laufzeiten, Projekte, Buchungen, Tarife)
* :mod:`.logger`  – Zustandsautomat: aus Maschinenzustand + Zählerstand werden Laufzeit-Abschnitte
* :mod:`.service` – Hintergrunddienst ``cyclo-mde`` (``loadusr`` in der HAL) und Konsolenwerkzeug
  ``pac-tool``
"""
