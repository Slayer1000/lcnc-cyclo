#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# LCNC-Cyclo – installer for testers (Debian 13, also under WSL2)
# LCNC-Cyclo – Installation für Tester (Debian 13, auch unter WSL2)
#
# The main repo is private. Access works with an SSH key of your own, which the
# project owner unlocks on GitHub as a read-only "deploy key".
# Das Haupt-Repo ist privat. Zugang gibt es über einen eigenen SSH-Schlüssel,
# den der Projektverantwortliche bei GitHub als "Deploy Key" (nur lesen) freischaltet.
#
# Messages are in German if your system language is German, otherwise English.
# Meldungen kommen auf Deutsch, wenn die Systemsprache Deutsch ist, sonst Englisch.
# ---------------------------------------------------------------------------
set -euo pipefail

ACCESS_URL="https://github.com/Slayer1000/lcnc-cyclo-tester/issues/new?template=tester-access.yml"
DE=0
case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in de*) DE=1 ;; esac
# t "<english>" "<deutsch>"
t() { if [ $DE -eq 1 ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }

usage() {
  if [ $DE -eq 1 ]; then cat <<'EOT'
Aufruf: bash lcnc-cyclo-tester.sh [--check] [--tests]

  1. Skript starten. Beim ersten Mal zeigt es einen Schlüssel an
     (eine Zeile, beginnt mit ssh-ed25519).
  2. Diese Zeile über ein Issue im Tester-Repo schicken:
     https://github.com/Slayer1000/lcnc-cyclo-tester/issues/new?template=tester-access.yml
  3. Nach der Freischaltung Enter drücken oder das Skript erneut starten.
     Es holt alles, baut LinuxCNC mit LCNC-Cyclo und legt die Startbefehle an.

Später aktualisieren:  cyclo-update

Optionen:
  --check   nur prüfen, ob der Zugang klappt (nichts installieren)
  --tests   nach dem Bauen die Tests laufen lassen (dauert länger)
Zielordner änderbar:  CYCLO_DIR=~/cnc/lcnc-cyclo bash lcnc-cyclo-tester.sh
EOT
  else cat <<'EOT'
Usage: bash lcnc-cyclo-tester.sh [--check] [--tests]

  1. Run the script. The first time it shows a key
     (one line, starting with ssh-ed25519).
  2. Send that line by opening an issue in the tester repo:
     https://github.com/Slayer1000/lcnc-cyclo-tester/issues/new?template=tester-access.yml
  3. Once access is unlocked, press Enter or run the script again.
     It pulls everything, builds LinuxCNC with LCNC-Cyclo and sets up the start commands.

Update later:  cyclo-update

Options:
  --check   only check whether access works (installs nothing)
  --tests   run the tests after building (takes longer)
Other target folder:  CYCLO_DIR=~/cnc/lcnc-cyclo bash lcnc-cyclo-tester.sh
EOT
  fi
}

REPO_PATH="Slayer1000/lcnc-cyclo.git"
BRANCH="master"
HOST_ALIAS="github-lcnc-cyclo"
KEY="$HOME/.ssh/lcnc_cyclo_ed25519"
REPO_URL="git@$HOST_ALIAS:$REPO_PATH"
CYCLO_DIR="${CYCLO_DIR:-$HOME/lcnc-cyclo}"
ONLY_CHECK=0
TEST_OPT="--no-tests"
for a in "$@"; do
  case "$a" in
    --check) ONLY_CHECK=1 ;;
    --tests) TEST_OPT="" ;;
    -h|--help) usage; exit 0 ;;
    *) echo "$(t "Unknown option" "Unbekannte Option"): $a" >&2; exit 1 ;;
  esac
done

info() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[!] %s\033[0m\n' "$*"; }
fail() { printf '\033[1;31m[X] %s\033[0m\n' "$*" >&2; exit 1; }

# --- 0. Vorprüfungen -------------------------------------------------------
[ "$(id -u)" -ne 0 ] || fail "$(t "Please run as a normal user, not as root (sudo is used where needed)." "Bitte als normaler Benutzer starten, nicht als root (sudo wird intern benutzt).")"
command -v sudo >/dev/null || fail "$(t "sudo is missing. As root: apt install sudo && usermod -aG sudo $USER, then log in again." "sudo fehlt. Als root: apt install sudo && usermod -aG sudo $USER, danach neu anmelden.")"
. /etc/os-release
IS_WSL=0
grep -qi microsoft /proc/version 2>/dev/null && IS_WSL=1
echo "System: ${PRETTY_NAME:-$(t unknown unbekannt)}$([ $IS_WSL -eq 1 ] && echo ' (WSL)')"

# git und ssh werden schon für die Zugangsprüfung gebraucht
if ! command -v git >/dev/null || ! command -v ssh >/dev/null || ! command -v ssh-keygen >/dev/null; then
  info "$(t "Installing git and ssh" "git und ssh installieren")"
  sudo apt-get update
  sudo apt-get install -y --no-install-recommends git openssh-client ca-certificates
fi

# --- 1. Eigener Schlüssel nur für LCNC-Cyclo -------------------------------
# Getrennt von evtl. vorhandenen Schlüsseln, weil GitHub einen Deploy Key nur
# einmal vergibt und ein Schlüssel aus einem GitHub-Konto dafür nicht geht.
mkdir -p "$HOME/.ssh"; chmod 700 "$HOME/.ssh"
if [ ! -f "$KEY" ]; then
  info "$(t "Creating access key" "Zugangsschlüssel erzeugen")"
  ssh-keygen -q -t ed25519 -N "" -C "lcnc-cyclo-tester $USER@$(hostname)" -f "$KEY"
fi
# Host-Eintrag "$HOST_ALIAS" in ~/.ssh/config (neu) schreiben. Port 22 ist Standard;
# in manchen Netzen gesperrt, dann über ssh.github.com:443 (bietet GitHub dafür an).
write_host() {   # write_host <HostName> <Port>
  local cfg="$HOME/.ssh/config"
  touch "$cfg"
  # alten Block (Host-Zeile bis Leerzeile) entfernen
  awk -v h="Host $HOST_ALIAS" '$0==h{skip=1;next} skip&&/^[[:space:]]*$/{skip=0;next} !skip' "$cfg" > "$cfg.tmp"
  mv "$cfg.tmp" "$cfg"
  cat >> "$cfg" <<EOF

Host $HOST_ALIAS
    HostName $1
    Port $2
    User git
    IdentityFile $KEY
    IdentitiesOnly yes
    StrictHostKeyChecking accept-new

EOF
  chmod 600 "$cfg"
}
grep -q "^Host $HOST_ALIAS\$" "$HOME/.ssh/config" 2>/dev/null || write_host github.com 22

# --- 2. Zugang prüfen ------------------------------------------------------
repo_ok() {
  GIT_SSH_COMMAND="ssh -o BatchMode=yes -o ConnectTimeout=15" \
    git ls-remote --heads "$REPO_URL" "$BRANCH" >/dev/null 2>&1
}
net_ok() {
  # Antwortet GitHub überhaupt? (Fehlermeldung "Permission denied" = erreichbar, aber nicht freigeschaltet)
  local out
  out="$(ssh -o BatchMode=yes -o ConnectTimeout=15 -T "$HOST_ALIAS" 2>&1 || true)"
  [[ "$out" == *"Permission denied"* || "$out" == *"successfully authenticated"* || "$out" == *"Hi "* ]]
}

info "$(t "Checking access to the repo" "Zugang zum Repo prüfen")"
if ! repo_ok && ! net_ok; then
  echo "$(t "Port 22 not reachable, trying SSH over port 443." "Port 22 nicht erreichbar, versuche SSH über Port 443.")"
  write_host ssh.github.com 443
fi
if repo_ok; then
  echo "$(t "Access ok." "Zugang ok.")"
else
  if ! net_ok; then
    warn "$(t "GitHub is not reachable (check internet, firewall or proxy)." "GitHub ist nicht erreichbar (Internet, Firewall oder Proxy prüfen).")"
    ssh -o BatchMode=yes -o ConnectTimeout=15 -T "$HOST_ALIAS" 2>&1 | tail -2 || true
    exit 1
  fi
  echo
  echo "$(t "No access yet. Please open an issue in the tester repo and paste this line:" "Noch kein Zugang. Bitte im Tester-Repo ein Issue öffnen und diese Zeile einfügen:")"
  echo "  $ACCESS_URL"
  echo "$(t "(This is only the public part of the key, it is safe to post.)" "(Das ist nur der öffentliche Teil des Schlüssels, den kann man ruhig posten.)")"
  echo "-----------------------------------------------------------------"
  cat "$KEY.pub"
  echo "-----------------------------------------------------------------"
  if [ $IS_WSL -eq 1 ] && command -v clip.exe >/dev/null; then
    clip.exe < "$KEY.pub" && echo "$(t "(Already copied to the Windows clipboard, just paste it with Ctrl+V.)" "(Liegt schon in der Windows-Zwischenablage, einfach mit Strg+V einfügen.)")"
  fi
  echo
  echo "$(t "Once access is unlocked, press Enter here. Or quit with q and simply run the" "Nach der Freischaltung hier Enter drücken. Oder mit q beenden und das Skript")"
  echo "$(t "script again later, the key is kept." "später einfach noch einmal starten, der Schlüssel bleibt erhalten.")"
  while true; do
    read -rp "$(t "Enter = check again, q = quit: " "Enter = erneut prüfen, q = beenden: ")" ans
    [[ "$ans" =~ ^[qQ]$ ]] && exit 0
    if repo_ok; then echo "$(t "Access ok." "Zugang ok.")"; break; fi
    warn "$(t "Not unlocked yet." "Noch nicht freigeschaltet.")"
  done
fi
[ $ONLY_CHECK -eq 1 ] && { echo "$(t "Check only (--check), done." "Nur Prüfung (--check), fertig.")"; exit 0; }

# --- 3. Repo holen ---------------------------------------------------------
if [ -d "$CYCLO_DIR/.git" ]; then
  info "$(t "Updating existing checkout in $CYCLO_DIR" "Vorhandenen Stand in $CYCLO_DIR aktualisieren")"
  git -C "$CYCLO_DIR" remote set-url origin "$REPO_URL"
  git -C "$CYCLO_DIR" pull --ff-only origin "$BRANCH" \
    || warn "$(t "Update not possible (local changes?) – building the existing state." "Aktualisieren nicht möglich (lokale Änderungen?) – baue den vorhandenen Stand.")"
else
  [ -e "$CYCLO_DIR" ] && fail "$(t "$CYCLO_DIR already exists but is not a git checkout. Please rename it or set CYCLO_DIR." "$CYCLO_DIR existiert schon, ist aber kein Git-Checkout. Bitte umbenennen oder CYCLO_DIR setzen.")"
  info "$(t "Fetching repo into $CYCLO_DIR (current state only, a few minutes)" "Repo nach $CYCLO_DIR holen (nur aktueller Stand, ein paar Minuten)")"
  git clone --depth 1 --branch "$BRANCH" "$REPO_URL" "$CYCLO_DIR"
fi

# --- 4. Installation wie für Entwickler, aber mit Tester-Zugang -------------
INSTALL="$CYCLO_DIR/cyclo/install/install-debian13.sh"
[ -f "$INSTALL" ] || fail "$(t "Install script missing" "Installationsskript fehlt"): $INSTALL"
info "$(t "Installing dependencies and building LinuxCNC with LCNC-Cyclo" "Abhängigkeiten installieren und LinuxCNC mit LCNC-Cyclo bauen")"
CYCLO_DIR="$CYCLO_DIR" CYCLO_REPO_URL="$REPO_URL" exec bash "$INSTALL" $TEST_OPT
