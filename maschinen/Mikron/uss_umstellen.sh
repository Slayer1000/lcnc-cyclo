#!/usr/bin/env bash
# Spindelumrichter (MIDI MASTER) zwischen Analog- und USS-Bussteuerung umstellen.
#
#   ./uss_umstellen.sh bus       Sicherung + Umstellen auf USS (P006=0, P093=1, P001=0, P910=1)
#   ./uss_umstellen.sh analog    Sicherung + zurück auf Analog/Klemmen (P910=4, P006=1, P093=0, P001=6)
#   ./uss_umstellen.sh backup    nur Sicherung
#
# LinuxCNC/Cyclo vorher beenden (sonst ist der Port belegt).
# Sicherungen landen in ~/umrichter_sicherung/umrichter_<datum>_<zeit>.json
set -euo pipefail

PORT="${USS_PORT:-/dev/ttyS0}"
OPTS="${USS_OPTS:---rts high}"
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOL="$HERE/../../cyclo/tools/uss_test.py"
DIR="$HOME/umrichter_sicherung"
MODE="${1:-}"

uss() { python3 "$TOOL" --port "$PORT" $OPTS "$@"; }

case "$MODE" in
    bus|analog|backup) ;;
    *) echo "Aufruf: $0 bus|analog|backup"; exit 1 ;;
esac

if pgrep -f cyclo_uss.py >/dev/null; then
    echo "cyclo_uss läuft noch (LinuxCNC/Cyclo offen) – bitte erst beenden."; exit 1
fi

echo "== Verbindung prüfen ($PORT $OPTS)"
uss ping

mkdir -p "$DIR"
FILE="$DIR/umrichter_$(date +%F_%H%M%S).json"
echo "== Sicherung nach $FILE"
uss dump --file "$FILE" >/dev/null
echo "   gesichert ($(grep -c '"P' "$FILE") Parameter)"

[ "$MODE" = backup ] && exit 0

if [ "$MODE" = bus ]; then
    # P910 als letztes: erst danach gilt Steuerwort/Sollwert vom Bus
    LIST="6:0 93:1 1:0 910:1"
else
    # P910 zuerst zurück auf Vor-Ort, dann Analog-Sollwert und Telegrammausfall aus
    LIST="910:4 6:1 93:0 1:6"
fi

echo "== Schreiben (RAM + EEPROM)"
for pair in $LIST; do
    uss --yes write --eeprom "${pair%%:*}" "${pair##*:}"
done

echo "== Kontrolle"
uss read 6 93 1 910 95 91 92

if [ "$MODE" = bus ]; then
    cat <<TXT

Umgestellt auf USS. Ab jetzt meldet der Umrichter F008, sobald keine Telegramme kommen – normal.
Cyclo starten, F008 quittieren (Seite Spindel), dann MDI: M3 S1000, M5, M4 S1000, M5.
Zurück auf analog:  $0 analog
TXT
else
    echo; echo "Zurück auf Analog/Klemmen. In Mikron.hal die #MESA-Zeilen wieder aktivieren und --control entfernen."
fi
