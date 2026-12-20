#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# LCNC-Cyclo – installer for testers and users (Debian 13, also under WSL2)
# LCNC-Cyclo – Installation für Tester und Anwender (Debian 13, auch unter WSL2)
#
# The repo is public: no GitHub account and no key needed. One line is enough:
# Das Repo ist öffentlich: kein GitHub-Konto und kein Schlüssel nötig. Eine Zeile reicht:
#
#   curl -fsSL https://raw.githubusercontent.com/Slayer1000/lcnc-cyclo/master/cyclo/install/lcnc-cyclo-tester.sh | bash
#
# It fetches the current state (read only, HTTPS), installs all packages, builds
# LinuxCNC with LCNC-Cyclo and creates the start commands (cyclo-mock, cyclo-MikronSIM,
# cyclo-F5-TT-AC …, cyclo-update). For developing with push access use install-debian13.sh.
# Holt den aktuellen Stand (nur lesen, HTTPS), installiert alle Pakete, baut LinuxCNC
# mit LCNC-Cyclo und legt die Startbefehle an. Zum Entwickeln mit Push: install-debian13.sh.
#
# Messages are in German if your system language is German, otherwise English.
# Meldungen kommen auf Deutsch, wenn die Systemsprache Deutsch ist, sonst Englisch.
# ---------------------------------------------------------------------------
# Alles in { … } – bei "curl … | bash" liest bash so erst das ganze Skript, bevor es losläuft.
{
set -euo pipefail

DE=0
case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in de*) DE=1 ;; esac
# t "<english>" "<deutsch>"
t() { if [ $DE -eq 1 ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }

usage() {
  if [ $DE -eq 1 ]; then cat <<'EOT'
Aufruf: bash lcnc-cyclo-tester.sh [--check] [--tests]
   oder: curl -fsSL https://raw.githubusercontent.com/Slayer1000/lcnc-cyclo/master/cyclo/install/lcnc-cyclo-tester.sh | bash

Holt LCNC-Cyclo von GitHub, baut LinuxCNC mit LCNC-Cyclo und legt die Startbefehle an.
Später aktualisieren:  cyclo-update

Optionen:
  --check   nur prüfen, ob GitHub erreichbar ist (nichts installieren)
  --tests   nach dem Bauen die Tests laufen lassen (dauert länger)
Zielordner änderbar:  CYCLO_DIR=~/cnc/lcnc-cyclo bash lcnc-cyclo-tester.sh
EOT
  else cat <<'EOT'
Usage: bash lcnc-cyclo-tester.sh [--check] [--tests]
   or: curl -fsSL https://raw.githubusercontent.com/Slayer1000/lcnc-cyclo/master/cyclo/install/lcnc-cyclo-tester.sh | bash

Fetches LCNC-Cyclo from GitHub, builds LinuxCNC with LCNC-Cyclo and sets up the start commands.
Update later:  cyclo-update

Options:
  --check   only check whether GitHub can be reached (installs nothing)
  --tests   run the tests after building (takes longer)
Other target folder:  CYCLO_DIR=~/cnc/lcnc-cyclo bash lcnc-cyclo-tester.sh
EOT
  fi
}

REPO_URL="https://github.com/Slayer1000/lcnc-cyclo.git"
BRANCH="master"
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
[ "${VERSION_CODENAME:-}" = "trixie" ] || warn "$(t "Made for Debian 13 (trixie) – other systems may need manual steps." "Gemacht für Debian 13 (trixie) – auf anderen Systemen sind evtl. Handgriffe nötig.")"

if ! command -v git >/dev/null; then
  info "$(t "Installing git" "git installieren")"
  sudo apt-get update
  sudo apt-get install -y --no-install-recommends git ca-certificates
fi

# --- 1. GitHub erreichbar? -------------------------------------------------
info "$(t "Checking connection to GitHub" "Verbindung zu GitHub prüfen")"
if git ls-remote --heads "$REPO_URL" "$BRANCH" >/dev/null 2>&1; then
  echo "$(t "Connection ok." "Verbindung ok.")"
else
  fail "$(t "GitHub is not reachable (check internet, firewall or proxy)." "GitHub ist nicht erreichbar (Internet, Firewall oder Proxy prüfen).")"
fi
[ $ONLY_CHECK -eq 1 ] && { echo "$(t "Check only (--check), done." "Nur Prüfung (--check), fertig.")"; exit 0; }

# --- 2. Repo holen ---------------------------------------------------------
if [ -d "$CYCLO_DIR/.git" ]; then
  info "$(t "Updating existing checkout in $CYCLO_DIR" "Vorhandenen Stand in $CYCLO_DIR aktualisieren")"
  # frühere Tester-Installationen liefen über SSH mit Deploy Key – auf HTTPS umstellen
  case "$(git -C "$CYCLO_DIR" remote get-url origin 2>/dev/null || true)" in
    *github-lcnc-cyclo*) git -C "$CYCLO_DIR" remote set-url origin "$REPO_URL" ;;
  esac
  git -C "$CYCLO_DIR" pull --ff-only origin "$BRANCH" \
    || warn "$(t "Update not possible (local changes?) – building the existing state." "Aktualisieren nicht möglich (lokale Änderungen?) – baue den vorhandenen Stand.")"
else
  [ -e "$CYCLO_DIR" ] && fail "$(t "$CYCLO_DIR already exists but is not a git checkout. Please rename it or set CYCLO_DIR." "$CYCLO_DIR existiert schon, ist aber kein Git-Checkout. Bitte umbenennen oder CYCLO_DIR setzen.")"
  info "$(t "Fetching repo into $CYCLO_DIR (current state only, a few minutes)" "Repo nach $CYCLO_DIR holen (nur aktueller Stand, ein paar Minuten)")"
  git clone --depth 1 --branch "$BRANCH" "$REPO_URL" "$CYCLO_DIR"
fi

# --- 3. Installation wie für Entwickler, aber nur lesend --------------------
INSTALL="$CYCLO_DIR/cyclo/install/install-debian13.sh"
[ -f "$INSTALL" ] || fail "$(t "Install script missing" "Installationsskript fehlt"): $INSTALL"
info "$(t "Installing dependencies and building LinuxCNC with LCNC-Cyclo" "Abhängigkeiten installieren und LinuxCNC mit LCNC-Cyclo bauen")"
# stdin vom Terminal, damit Rückfragen auch bei "curl … | bash" funktionieren
if [ -t 0 ] || ! [ -r /dev/tty ]; then
  CYCLO_DIR="$CYCLO_DIR" CYCLO_REPO_URL="$REPO_URL" exec bash "$INSTALL" $TEST_OPT
else
  CYCLO_DIR="$CYCLO_DIR" CYCLO_REPO_URL="$REPO_URL" exec bash "$INSTALL" $TEST_OPT < /dev/tty
fi
exit
}
