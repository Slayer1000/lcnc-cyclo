# LCNC-Cyclo ausprobieren (Tester und Anwender)

**Deutsch** · [English](TESTER.en.md)

Das Repo ist öffentlich. Zum Ausprobieren braucht man weder ein GitHub-Konto noch einen Schlüssel.

## Installation

In Debian 13 (unter WSL2 oder nativ), als normaler Benutzer, eine Zeile im Terminal:

    curl -fsSL https://raw.githubusercontent.com/Slayer1000/lcnc-cyclo/master/cyclo/install/lcnc-cyclo-tester.sh | bash

Das Skript (`cyclo/install/lcnc-cyclo-tester.sh`)

1. prüft, ob GitHub erreichbar ist,
2. holt den aktuellen Stand über HTTPS nach `~/lcnc-cyclo` (`--depth 1`, nur lesen),
3. ruft `install-debian13.sh` auf: installiert alle Pakete, baut LinuxCNC mit LCNC-Cyclo und legt die
   Befehle `cyclo-mock`, `cyclo-MikronSIM`, je Simulationsmaschine `cyclo-<name>` usw. an.

Aktualisieren: `cyclo-update`. Optional für STEP-Dateien (CAD-Modell): `cyclo-solidcraft-add`.

## Optionen

- Nur prüfen, ob GitHub erreichbar ist: `… | bash -s -- --check`
- Tests nach dem Bauen laufen lassen: `… | bash -s -- --tests`
- Anderer Zielordner: `… | CYCLO_DIR=~/cnc/lcnc-cyclo bash`
- Skript erst ansehen, dann starten: herunterladen und `bash lcnc-cyclo-tester.sh` (gleiche Optionen)

## Rückmeldungen

Fehler und Ideen bitte als Issue im Repo melden: https://github.com/Slayer1000/lcnc-cyclo/issues

## Hinweise

- Frühere Tester-Installationen liefen über SSH mit einem Deploy Key. Ein erneuter Lauf des Skripts
  stellt einen vorhandenen Checkout auf HTTPS um; die Deploy Keys bei GitHub (*Settings → Deploy keys*)
  werden nicht mehr gebraucht und können gelöscht werden.
- Zum Mitentwickeln (Push) stattdessen `cyclo/install/install-debian13.sh` bzw. `install-nobara.sh`
  benutzen, siehe [README](../README.md#installation-abhängigkeiten-build-startbefehle).
