#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# LCNC-Cyclo – Installation unter Nobara / Fedora (dnf)
#
# Lädt das Repo Slayer1000/lcnc-cyclo, installiert alle Abhängigkeiten,
# baut LinuxCNC (master + LCNC-Cyclo-Oberfläche) als "Run-in-Place" mit uspace
# (Simulation, kein Echtzeitkernel nötig) und legt Startbefehle an.
#
# Aufruf (als normaler Benutzer, NICHT als root):
#   bash install-nobara.sh            # Installation / Aktualisierung
#   bash install-nobara.sh --no-tests # ohne Testlauf am Ende
#   bash install-nobara.sh --https    # ohne SSH (nur lesen, kein Push)
#   bash install-nobara.sh --full     # komplette Git-Historie statt shallow
#
# Liegt das Skript in einem vorhandenen LCNC-Cyclo-Checkout (cyclo/install/),
# wird genau dieser Checkout gebaut. Einzeln heruntergeladen klont es nach
# ~/lcnc-cyclo. Debian 13 / WSL: cyclo/install/install-debian13.sh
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
command -v sudo >/dev/null || fail "sudo fehlt. Als root: dnf install sudo && usermod -aG wheel $USER"

. /etc/os-release
case " ${ID:-} ${ID_LIKE:-} " in
  *" fedora "*|*" nobara "*) echo "System: ${PRETTY_NAME:-$ID}" ;;
  *) warn "Gefunden: ${PRETTY_NAME:-unbekannt}. Dieses Skript ist für Nobara/Fedora (dnf)."
     read -rp "Trotzdem fortfahren? [j/N] " ans; [[ "$ans" =~ ^[jJyY]$ ]] || exit 1 ;;
esac
command -v dnf >/dev/null || fail "dnf nicht gefunden."

# dnf5 (Fedora 41+) kennt --skip-unavailable, dnf4 nutzt --skip-broken
if dnf --version 2>/dev/null | grep -qi "dnf5"; then SKIP=(--skip-unavailable); else SKIP=(--skip-broken --setopt=strict=0); fi
dnf_install() { sudo dnf install -y "${SKIP[@]}" "$@"; }
pip_user() { python3 -m pip install --user "$@" || python3 -m pip install --user --break-system-packages "$@"; }
missing_rpms() { local m=(); for p in "$@"; do rpm -q --whatprovides "$p" >/dev/null 2>&1 || m+=("$p"); done; echo "${m[*]:-}"; }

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
info "Grundwerkzeuge installieren"
dnf_install git openssh-clients ca-certificates gcc gcc-c++ make autoconf automake libtool \
  pkgconf-pkg-config intltool gettext dejavu-sans-fonts dejavu-sans-mono-fonts mesa-demos which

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

# --- 3. Build-Abhängigkeiten von LinuxCNC (Liste nach debian/control) ----
info "Build-Abhängigkeiten von LinuxCNC installieren"
BUILD_RPMS=(
  python3-devel python3-pybind11 pybind11-devel boost-devel boost-python3-devel
  libepoxy-devel mesa-libGL-devel mesa-libGLU-devel gtk3-devel glib2-devel
  libcap-devel libmodbus-devel libgpiod-devel readline-devel ncurses-devel libtirpc-devel
  libusb1-devel systemd-devel libXmu-devel libXinerama-devel libXaw-devel fmt-devel zlib-devel
  tcl-devel tk-devel tclx bwidget tkimg
  python3-Yapps desktop-file-utils procps-ng psmisc nmap-ncat netpbm-progs kmod
  bubblewrap parallel
)
dnf_install "${BUILD_RPMS[@]}"

# Fedora 43+ hat Tcl/Tk 9 – LinuxCNC braucht 8.6: Kompatibilitätspakete, falls vorhanden
TCL_OPTS=()
if ! find /usr/lib64 /usr/lib -maxdepth 2 -path '*8.6*' -name tclConfig.sh 2>/dev/null | grep -q .; then
  if ! grep -qs "TCL_VERSION='8.6'" /usr/lib64/tclConfig.sh /usr/lib/tclConfig.sh; then
    dnf_install tcl8-devel tk8-devel || true
  fi
fi
TCLCFG="$(find /usr/lib64 /usr/lib -maxdepth 2 -path '*8.6*' -name tclConfig.sh 2>/dev/null | head -n1 || true)"
if [ -n "$TCLCFG" ]; then
  TCL_OPTS+=(--with-tclConfig="$TCLCFG")
  TKCFG="$(dirname "$TCLCFG")/tkConfig.sh"
  [ -f "$TKCFG" ] || TKCFG="$(find /usr/lib64 /usr/lib -maxdepth 2 -path '*8.6*' -name tkConfig.sh 2>/dev/null | head -n1 || true)"
  [ -n "$TKCFG" ] && TCL_OPTS+=(--with-tkConfig="$TKCFG")
  echo "Tcl/Tk 8.6: $TCLCFG"
fi

# yapps (Parser-Generator für HAL-Komponenten): Fedora-Paket, sonst Copr, sonst pip
if ! command -v yapps >/dev/null && ! command -v yapps2 >/dev/null; then
  dnf_install python3-yapps2 || true
fi
if ! command -v yapps >/dev/null && ! command -v yapps2 >/dev/null; then
  warn "yapps nicht in den Paketquellen – versuche Copr dwrobel/python-Yapps2"
  dnf_install dnf-plugins-core
  sudo dnf copr enable -y dwrobel/python-Yapps2 && dnf_install python3-Yapps2 || true
fi
if ! command -v yapps >/dev/null && ! command -v yapps2 >/dev/null; then
  warn "yapps weiter fehlend – installiere per pip (Benutzer)"
  pip_user yapps
  export PATH="$HOME/.local/bin:$PATH"
fi

# --- 4. Laufzeit-Abhängigkeiten für LinuxCNC + LCNC-Cyclo-Oberfläche ------------
info "Python-/Qt-Pakete für LCNC-Cyclo, Simulation und Tests"
RUN_RPMS=(
  python3-qt5 python3-qscintilla-qt5 python3-pyopengl python3-numpy python3-pyclipper
  python3-configobj python3-markdown python3-gobject python3-cairo python3-xlib
  python3-tkinter python3-pytest python3-pip gtksourceview4 xcb-util-cursor
)
dnf_install "${RUN_RPMS[@]}"
# was dnf nicht hat, per pip (Benutzer) nachziehen
for mod in PyQt5:PyQt5 numpy:numpy pyclipper:pyclipper markdown:markdown pytest:pytest; do
  pymod="${mod%%:*}"; pkg="${mod##*:}"
  python3 -c "import $pymod" 2>/dev/null || { warn "Python-Modul $pymod fehlt – pip install --user $pkg"; pip_user "$pkg"; }
done
MISS="$(missing_rpms "${BUILD_RPMS[@]}")"
[ -n "$MISS" ] && warn "Nicht verfügbar (meist unkritisch, configure meldet echte Lücken): $MISS"

# --- 5. LinuxCNC + LCNC-Cyclo bauen------------------------------------------
info "LinuxCNC bauen (uspace, Run-in-Place) – dauert je nach PC 5–20 Minuten"
cd src
./autogen.sh
PYV="$(python3 -c 'import sys; print(f"{sys.version_info[0]}{sys.version_info[1]}")')"
BOOST_OPT=()
ls /usr/lib64/libboost_python"$PYV".so* >/dev/null 2>&1 && BOOST_OPT=(--with-boost-python=boost_python"$PYV")
./configure --with-realtime=uspace "${BOOST_OPT[@]}" "${TCL_OPTS[@]}"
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
