#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# LCNC-Cyclo – Installation unter Debian 13 (Trixie), auch in WSL2
#
# Lädt das Repo Slayer1000/lcnc-cyclo, installiert alle Abhängigkeiten,
# baut LinuxCNC (master + LCNC-Cyclo-Oberfläche) als "Run-in-Place" mit uspace
# (Simulation, kein Echtzeitkernel nötig) und legt Startbefehle an.
#
# Aufruf (als normaler Benutzer, NICHT als root):
#   bash install-debian13.sh            # Installation / Aktualisierung
#   bash install-debian13.sh --no-tests # ohne Testlauf am Ende
#   bash install-debian13.sh --https    # ohne SSH (nur lesen, kein Push)
#   bash install-debian13.sh --full     # komplette Git-Historie statt shallow
#
# Liegt das Skript in einem vorhandenen LCNC-Cyclo-Checkout (cyclo/install/),
# wird genau dieser Checkout gebaut. Einzeln heruntergeladen klont es nach
# ~/lcnc-cyclo. Fedora/Nobara: cyclo/install/install-nobara.sh
#
# Git läuft standardmäßig über SSH (git@github.com). Gibt es noch keinen
# SSH-Schlüssel, wird einer erzeugt (oder unter WSL der aus Windows übernommen)
# und du trägst ihn einmal bei GitHub ein.
#
# Zielordner änderbar:  CYCLO_DIR=~/cnc/lcnc-cyclo bash install-lcnc-cyclo.sh
# ---------------------------------------------------------------------------
set -euo pipefail

REPO_SSH="git@github.com:Slayer1000/lcnc-cyclo.git"
REPO_HTTPS="https://github.com/Slayer1000/lcnc-cyclo.git"
BRANCH="master"
# Aus einem Checkout gestartet? Dann diesen verwenden.
SELF_REPO="$(git -C "$(dirname "$(readlink -f "$0")")" rev-parse --show-toplevel 2>/dev/null || true)"
if [ -z "${CYCLO_DIR:-}" ] && [ -n "$SELF_REPO" ] && [ -d "$SELF_REPO/cyclo/cyclo" ]; then
  CYCLO_DIR="$SELF_REPO"
fi
CYCLO_DIR="${CYCLO_DIR:-$HOME/lcnc-cyclo}"
RUN_TESTS=1
USE_SSH=1
CLONE_DEPTH=(--depth 1)
for a in "$@"; do
  case "$a" in
    --no-tests) RUN_TESTS=0 ;;
    --https)    USE_SSH=0 ;;
    --full)     CLONE_DEPTH=() ;;
    -h|--help) sed -n 2,26p "$0"; exit 0 ;;
    *) echo "Unbekannte Option: $a" >&2; exit 1 ;;
  esac
done

info() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[!] %s\033[0m\n' "$*"; }
fail() { printf '\033[1;31m[X] %s\033[0m\n' "$*" >&2; exit 1; }

# --- 0. Vorprüfungen -------------------------------------------------------
[ "$(id -u)" -ne 0 ] || fail "Bitte als normaler Benutzer starten (sudo wird intern benutzt)."
command -v sudo >/dev/null || fail "sudo fehlt. Als root: apt install sudo && usermod -aG sudo $USER"

. /etc/os-release
if [ "${ID:-}" != "debian" ] || [ "${VERSION_CODENAME:-}" != "trixie" ]; then
  warn "Gefunden: ${PRETTY_NAME:-unbekannt}. Getestet ist das Skript für Debian 13 (trixie)."
  if [ "${VERSION_CODENAME:-}" = "bookworm" ]; then
    cat <<'EOF'
    Upgrade auf Debian 13:
      sudo sed -i 's/bookworm/trixie/g' /etc/apt/sources.list /etc/apt/sources.list.d/* 2>/dev/null
      sudo apt update && sudo apt full-upgrade -y
    danach WSL neu starten (PowerShell: wsl --shutdown) und dieses Skript erneut ausführen.
EOF
    exit 1
  fi
  read -rp "Trotzdem fortfahren? [j/N] " ans; [[ "$ans" =~ ^[jJyY]$ ]] || exit 1
fi

IS_WSL=0
grep -qi microsoft /proc/version 2>/dev/null && IS_WSL=1
if [ $IS_WSL -eq 1 ]; then
  info "WSL erkannt"
  if [ -z "${DISPLAY:-}" ] && [ -z "${WAYLAND_DISPLAY:-}" ]; then
    warn "Kein DISPLAY/WAYLAND_DISPLAY – WSLg scheint nicht aktiv. Build läuft trotzdem,"
    warn "für die Oberfläche brauchst du Windows 11 bzw. aktuelles WSL (PowerShell: wsl --update)."
  fi
fi

sudo -v   # Passwort einmal abfragen

# --- 1. Grundpakete --------------------------------------------------------
info "Paketlisten aktualisieren und Grundwerkzeuge installieren"
export DEBIAN_FRONTEND=noninteractive
sudo apt-get update
sudo apt-get -y full-upgrade
sudo apt-get install -y --no-install-recommends \
  git openssh-client ca-certificates build-essential devscripts equivs lsb-release \
  fonts-dejavu-core mesa-utils locales

# --- 1b. Git-Identität und SSH-Zugang zu GitHub ---------------------------
info "Git einrichten"
if [ -z "$(git config --global user.name || true)" ]; then
  read -rp "Git-Name für Commits (z. B. Vorname Nachname): " gname
  [ -n "$gname" ] && git config --global user.name "$gname"
fi
if [ -z "$(git config --global user.email || true)" ]; then
  read -rp "Git-E-Mail für Commits (wie bei GitHub): " gmail
  [ -n "$gmail" ] && git config --global user.email "$gmail"
fi
git config --global pull.ff only
git config --global init.defaultBranch master

github_ssh_ok() {
  # GitHub antwortet bei Erfolg mit Exit-Code 1 und "successfully authenticated"
  local out
  out="$(ssh -T -o BatchMode=yes -o ConnectTimeout=10 git@github.com 2>&1 || true)"
  [[ "$out" == *"successfully authenticated"* ]]
}

if [ $USE_SSH -eq 1 ]; then
  info "SSH-Zugang zu GitHub"
  mkdir -p "$HOME/.ssh"; chmod 700 "$HOME/.ssh"
  # GitHub-Hostschlüssel eintragen (verhindert die yes/no-Rückfrage)
  if ! ssh-keygen -F github.com >/dev/null 2>&1; then
    ssh-keyscan -t ed25519,rsa,ecdsa github.com >> "$HOME/.ssh/known_hosts" 2>/dev/null
    echo "Erwarteter ed25519-Fingerabdruck laut GitHub: SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU"
    ssh-keygen -lf "$HOME/.ssh/known_hosts" -F github.com 2>/dev/null | grep -i ed25519 || true
  fi

  KEY=""
  for k in id_ed25519 id_ecdsa id_rsa; do
    [ -f "$HOME/.ssh/$k" ] && { KEY="$HOME/.ssh/$k"; break; }
  done

  # Unter WSL: vorhandenen Windows-Schlüssel anbieten
  if [ -z "$KEY" ] && [ $IS_WSL -eq 1 ]; then
    WINUSER="$(cmd.exe /c 'echo %USERNAME%' 2>/dev/null | tr -d '\r' || true)"
    for k in id_ed25519 id_ecdsa id_rsa; do
      WK="/mnt/c/Users/$WINUSER/.ssh/$k"
      if [ -n "$WINUSER" ] && [ -f "$WK" ]; then
        read -rp "Windows-SSH-Schlüssel $WK gefunden – übernehmen? [J/n] " ans
        if [[ ! "$ans" =~ ^[nN]$ ]]; then
          cp "$WK" "$HOME/.ssh/$k"; cp "$WK.pub" "$HOME/.ssh/$k.pub" 2>/dev/null || true
          chmod 600 "$HOME/.ssh/$k"; [ -f "$HOME/.ssh/$k.pub" ] && chmod 644 "$HOME/.ssh/$k.pub"
          KEY="$HOME/.ssh/$k"
        fi
        break
      fi
    done
  fi

  if [ -z "$KEY" ]; then
    KEY="$HOME/.ssh/id_ed25519"
    echo "Kein SSH-Schlüssel vorhanden – erzeuge $KEY"
    echo "(Passphrase optional; leer lassen = kein Passwort bei jedem Pull/Push)"
    ssh-keygen -t ed25519 -C "$(git config --global user.email || echo "$USER@$(hostname)")" -f "$KEY"
  fi

  # Schlüssel fest für github.com verwenden
  if ! grep -q "^Host github.com" "$HOME/.ssh/config" 2>/dev/null; then
    cat >> "$HOME/.ssh/config" <<SSHCFG

Host github.com
    HostName github.com
    User git
    IdentityFile $KEY
    IdentitiesOnly yes
    AddKeysToAgent yes
SSHCFG
    chmod 600 "$HOME/.ssh/config"
  fi

  # ssh-agent, damit eine Passphrase nur einmal pro Sitzung abgefragt wird
  if ! grep -q "LCNC-Cyclo ssh-agent" "$HOME/.bashrc" 2>/dev/null; then
    cat >> "$HOME/.bashrc" <<'AGENT'

# LCNC-Cyclo ssh-agent
if [ -z "$SSH_AUTH_SOCK" ]; then
  eval "$(ssh-agent -s)" >/dev/null
fi
AGENT
  fi

  if github_ssh_ok; then
    echo "SSH zu GitHub funktioniert."
  else
    echo
    echo "Diesen öffentlichen Schlüssel bei GitHub eintragen:"
    echo "  https://github.com/settings/ssh/new  (Titel z. B. 'WSL Debian 13')"
    echo "-----------------------------------------------------------------"
    cat "$KEY.pub"
    echo "-----------------------------------------------------------------"
    if [ $IS_WSL -eq 1 ] && command -v clip.exe >/dev/null; then
      clip.exe < "$KEY.pub" && echo "(Schlüssel liegt schon in der Windows-Zwischenablage – einfach Strg+V)"
    fi
    for try in 1 2 3; do
      read -rp "Eingetragen? Enter drücken zum Testen (oder 'h' für HTTPS ohne Push) " ans
      [[ "$ans" =~ ^[hH]$ ]] && { USE_SSH=0; break; }
      if github_ssh_ok; then echo "SSH zu GitHub funktioniert."; break; fi
      warn "Noch keine Verbindung (Versuch $try/3)."
      ssh -T git@github.com 2>&1 | tail -2 || true
      [ $try -eq 3 ] && { warn "Weiter mit HTTPS – SSH kannst du später mit erneutem Skriptlauf nachziehen."; USE_SSH=0; }
    done
  fi
fi

if [ $USE_SSH -eq 1 ]; then REPO_URL="$REPO_SSH"; else REPO_URL="$REPO_HTTPS"; fi

# --- 2. Repo holen / aktualisieren ----------------------------------------
if [ -d "$CYCLO_DIR/.git" ]; then
  info "Repo vorhanden – aktualisiere $CYCLO_DIR"
  OLD_URL="$(git -C "$CYCLO_DIR" remote get-url origin)"
  if [ "$OLD_URL" != "$REPO_URL" ]; then
    echo "Remote 'origin': $OLD_URL  ->  $REPO_URL"
    git -C "$CYCLO_DIR" remote set-url origin "$REPO_URL"
  fi
  # Nichts verwerfen: nur vorspulen, lokale Arbeit bleibt unangetastet
  if ! git -C "$CYCLO_DIR" diff --quiet || ! git -C "$CYCLO_DIR" diff --cached --quiet; then
    warn "Lokale, nicht committete Änderungen – kein Pull, baue den vorhandenen Stand."
  elif ! git -C "$CYCLO_DIR" pull --ff-only origin "$BRANCH"; then
    warn "Pull nicht möglich (eigene Commits?) – baue den vorhandenen Stand. Bitte selbst mergen/rebasen."
  fi
else
  info "Klone $REPO_URL nach $CYCLO_DIR (ein paar Minuten)"
  git clone "${CLONE_DEPTH[@]}" --branch "$BRANCH" "$REPO_URL" "$CYCLO_DIR"
fi
cd "$CYCLO_DIR"
echo "Stand: $(git log -1 --format='%h %cd %s' --date=short)"

# --- 3. Build-Abhängigkeiten aus debian/control ---------------------------
info "Build-Abhängigkeiten von LinuxCNC installieren (ohne Doku-Toolchain)"
debian/configure no-docs
sudo apt-get build-dep -y -P nodoc --arch-only .

# --- 4. Laufzeit-Abhängigkeiten für LinuxCNC + LCNC-Cyclo-Oberfläche ------------
info "Python-/Qt-Pakete für LCNC-Cyclo, Simulation und Tests"
sudo apt-get install -y --no-install-recommends \
  python3-pyqt5 python3-pyqt5.qtopengl python3-pyqt5.qtsvg python3-pyqt5.qsci \
  python3-opengl python3-numpy python3-pyclipper python3-configobj python3-markdown \
  python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-xlib python3-tk \
  python3-pytest tclx bwidget libgl1 libglu1-mesa \
  libxcb-xinerama0 libxkbcommon-x11-0 libxcb-cursor0

# --- 5. LinuxCNC + LCNC-Cyclo bauen------------------------------------------
info "LinuxCNC bauen (uspace, Run-in-Place) – dauert je nach PC 5–20 Minuten"
cd src
./autogen.sh
./configure --with-realtime=uspace
make -j"$(nproc)"
sudo make setuid
cd ..

# --- 6. Startbefehle -------------------------------------------------------
info "Startbefehle in ~/.local/bin anlegen"
mkdir -p "$HOME/.local/bin"

# je Simulationsmaschine ein Befehl: configs/sim/cyclo/cyclo_<name>/cyclo_*.ini -> cyclo-<name>
rm -f "$HOME/.local/bin/"cyclo-*   # alte Befehle (z. B. umbenannte Maschinen) entfernen
rm -f "$HOME/.local/bin/"tnc-*     # Befehle der Vorgängerversion (linuxcncTNC)
for ini in "$CYCLO_DIR"/configs/sim/cyclo/cyclo_*/cyclo_*.ini; do
  case "$ini" in *_axis.ini) continue ;; esac
  name="$(basename "$(dirname "$ini")")"; name="${name#cyclo_}"; name="${name%_xyzb}"
  cat > "$HOME/.local/bin/cyclo-$name" <<EOF
#!/usr/bin/env bash
# LinuxCNC-Simulation mit LCNC-Cyclo-Oberfläche: $(basename "$ini")
. "$CYCLO_DIR/scripts/rip-environment"
exec lcnc-cyclo-start "$ini"
EOF
done

cat > "$HOME/.local/bin/cyclo-start" <<EOF
#!/usr/bin/env bash
# LinuxCNC mit LCNC-Cyclo für eine eigene Maschine starten (mit optionalem Vorstart-Schritt [CYCLO_START])
# Aufruf: cyclo-start ~/linuxcnc/configs/<maschine>/<maschine>.ini
. "$CYCLO_DIR/scripts/rip-environment"
exec lcnc-cyclo-start "\$@"
EOF

cat > "$HOME/.local/bin/cyclo-mock" <<EOF
#!/usr/bin/env bash
# LCNC-Cyclo-Oberfläche ohne LinuxCNC (Achsen simuliert)
# Aufruf: cyclo-mock [Programm.h]
cd "$CYCLO_DIR/cyclo"
exec python3 -m cyclo --mock --open "\${1:-examples/BOHREN_200.h}"
EOF

cat > "$HOME/.local/bin/cyclo-update" <<EOF
#!/usr/bin/env bash
# Neuesten Stand holen und neu bauen
set -e
cd "$CYCLO_DIR"
git pull --ff-only origin $BRANCH
cd src && make -j"\$(nproc)" && sudo make setuid
EOF

chmod +x "$HOME/.local/bin/"cyclo-*
# Verknüpfungen in /usr/local/bin – liegt immer im PATH, sofort nutzbar ohne neues Terminal
for f in "$HOME/.local/bin/"cyclo-*; do
  sudo ln -sf "$f" "/usr/local/bin/$(basename "$f")"
done
sudo find /usr/local/bin -maxdepth 1 \( -name 'cyclo-*' -o -name 'tnc-*' \) -xtype l -delete   # verwaiste Verknüpfungen

# Maschinentastatur (Arduino Giga): udev-Regel -> /dev/cyclo-tastatur, Upload-Rechte, Gruppe dialout
sudo install -m 644 "$CYCLO_DIR/cyclo/firmware/99-cyclo-tastatur.rules" /etc/udev/rules.d/
sudo rm -f /etc/udev/rules.d/99-tnc-tastatur.rules
sudo udevadm control --reload-rules && sudo udevadm trigger || true
id -nG "$USER" | grep -qw dialout || { sudo usermod -aG dialout "$USER"; warn "Gruppe dialout ergänzt – einmal ab- und wieder anmelden."; }

# --- 7. Tests --------------------------------------------------------------
if [ $RUN_TESTS -eq 1 ]; then
  info "Tests (Dialog, Zyklen, Simulation, Abgleich mit rs274)"
  cd "$CYCLO_DIR/cyclo"
  if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    CYCLO_RS274="$CYCLO_DIR/bin/rs274" python3 -m pytest -q tests || warn "Einige Tests fehlgeschlagen – Ausgabe oben prüfen."
  else
    CYCLO_RS274="$CYCLO_DIR/bin/rs274" QT_QPA_PLATFORM=offscreen python3 -m pytest -q tests || warn "Einige Tests fehlgeschlagen – Ausgabe oben prüfen."
  fi
fi

# --- Fertig ---------------------------------------------------------------
cat <<EOF

$(printf '\033[1;32m')Fertig.$(printf '\033[0m')  Installiert in: $CYCLO_DIR
Git-Remote: $(git -C "$CYCLO_DIR" remote get-url origin)

  cyclo-mock [datei.h]   Oberfläche ohne LinuxCNC (schnellster Test)
  cyclo-start <ini>      eigene Maschine starten (mit Schritt vor dem Start, [CYCLO_START])
$(cd "$HOME/.local/bin" && for f in cyclo-*; do case "$f" in cyclo-mock|cyclo-update|cyclo-start) ;; *) printf '  %-20s LinuxCNC-Simulation\n' "$f";; esac; done)
  cyclo-update           neuesten Stand holen und neu bauen

Jetzt einfach starten, z. B.:  cyclo-mock
EOF
