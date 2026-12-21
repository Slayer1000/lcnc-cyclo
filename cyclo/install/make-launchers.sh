#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# LCNC-Cyclo – Startbefehle anlegen (cyclo-mock, cyclo-start, cyclo-update und
# je Simulationsmaschine cyclo-<name>). Wird von den Installationsskripten und
# von cyclo-update aufgerufen, damit neue oder umbenannte Simulationen sofort
# einen passenden Befehl bekommen.
#
# Aufruf: make-launchers.sh <CYCLO_DIR> [BRANCH]
# ---------------------------------------------------------------------------
set -euo pipefail
CYCLO_DIR="$(readlink -f "${1:?Pfad zum LCNC-Cyclo-Checkout fehlt}")"
BRANCH="${2:-master}"
BIN="$HOME/.local/bin"
mkdir -p "$BIN"

rm -f "$BIN/"cyclo-*   # alte Befehle (z. B. umbenannte Maschinen) entfernen
rm -f "$BIN/"tnc-*     # Befehle der Vorgängerversion (linuxcncTNC)

# je Simulationsmaschine ein Befehl: configs/sim/cyclo/cyclo_<name>/cyclo_*.ini -> cyclo-<name>
for ini in "$CYCLO_DIR"/configs/sim/cyclo/cyclo_*/cyclo_*.ini; do
  case "$ini" in *_axis.ini) continue ;; esac
  name="$(basename "$(dirname "$ini")")"; name="${name#cyclo_}"; name="${name%_xyzb}"
  cat > "$BIN/cyclo-$name" <<EOF
#!/usr/bin/env bash
# LinuxCNC-Simulation mit LCNC-Cyclo-Oberfläche: $(basename "$ini")
. "$CYCLO_DIR/scripts/rip-environment"
exec lcnc-cyclo-start "$ini"
EOF
done

# je übernommene eigene Maschine (cyclo-neue-maschine): ~/linuxcnc/configs/cyclo_<name>/cyclo_<name>.ini -> cyclo-<name>
for ini in "$HOME"/linuxcnc/configs/cyclo_*/cyclo_*.ini; do
  [ -f "$ini" ] || continue
  name="$(basename "$(dirname "$ini")")"; name="${name#cyclo_}"
  cat > "$BIN/cyclo-$name" <<EOF
#!/usr/bin/env bash
# Eigene Maschine mit LCNC-Cyclo-Oberfläche (Kopie, Original unverändert): $ini
. "$CYCLO_DIR/scripts/rip-environment"
exec lcnc-cyclo-start "$ini"
EOF
done

cat > "$BIN/cyclo-neue-maschine" <<EOF
#!/usr/bin/env bash
# Vorhandene LinuxCNC-Maschine als Kopie für LCNC-Cyclo übernehmen (Original bleibt unverändert)
# Aufruf: cyclo-neue-maschine ~/linuxcnc/configs/<maschine>/<maschine>.ini [name]
exec python3 "$CYCLO_DIR/cyclo/install/maschine_uebernehmen.py" "\$@"
EOF

cat > "$BIN/cyclo-start" <<EOF
#!/usr/bin/env bash
# LinuxCNC mit LCNC-Cyclo für eine eigene Maschine starten (mit optionalem Vorstart-Schritt [CYCLO_START])
# Aufruf: cyclo-start ~/linuxcnc/configs/<maschine>/<maschine>.ini
. "$CYCLO_DIR/scripts/rip-environment"
exec lcnc-cyclo-start "\$@"
EOF

cat > "$BIN/cyclo-mock" <<EOF
#!/usr/bin/env bash
# LCNC-Cyclo-Oberfläche ohne LinuxCNC (Achsen simuliert)
# Aufruf: cyclo-mock [Programm.h]
cd "$CYCLO_DIR/cyclo"
exec python3 -m cyclo --mock --open "\${1:-examples/BOHREN_200.h}"
EOF

cat > "$BIN/cyclo-solidcraft-add" <<EOF
#!/usr/bin/env bash
# SolidCraft (CAD-Modell, optional) installieren oder aktualisieren – Hilfe: cyclo-solidcraft-add --help
exec bash "$CYCLO_DIR/cyclo/install/solidcraft-add.sh" "\$@"
EOF

cat > "$BIN/cyclo-tauschlaufwerk" <<EOF
#!/usr/bin/env bash
# Tauschlaufwerk (NC-Programme per SSH/SFTP) einrichten/prüfen – Hilfe: cyclo-tauschlaufwerk --help
exec bash "$CYCLO_DIR/cyclo/install/tauschlaufwerk.sh" "\$@"
EOF

cat > "$BIN/cyclo-pid-einrichten" <<EOF
#!/usr/bin/env bash
# PID einer Servoachse automatisch einstellen (LinuxCNC muss laufen) – Hilfe: cyclo-pid-einrichten --help
# Ohne Maschine ausprobieren: cyclo-pid-einrichten --sim
. "$CYCLO_DIR/scripts/rip-environment"
exec python3 "$CYCLO_DIR/cyclo/tools/pid_einrichten.py" "\$@"
EOF

cat > "$BIN/cyclo-update" <<EOF
#!/usr/bin/env bash
# Neuesten Stand holen, neu bauen und Startbefehle auffrischen
set -e
cd "$CYCLO_DIR"
git pull --ff-only origin $BRANCH
(cd src && make -j"\$(nproc)" && sudo make setuid)
bash "$CYCLO_DIR/cyclo/install/make-launchers.sh" "$CYCLO_DIR" "$BRANCH"
EOF

chmod +x "$BIN/"cyclo-*
# Verknüpfungen in /usr/local/bin – liegt immer im PATH, sofort nutzbar ohne neues Terminal
for f in "$BIN/"cyclo-*; do
  sudo ln -sf "$f" "/usr/local/bin/$(basename "$f")"
done
sudo find /usr/local/bin -maxdepth 1 \( -name 'cyclo-*' -o -name 'tnc-*' \) -xtype l -delete   # verwaiste Verknüpfungen
