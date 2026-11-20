#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# LCNC-Cyclo – SolidCraft (optional, für den Arbeitsbereich CAD-Modell)
# installieren, aktualisieren, prüfen oder entfernen.   Befehl: cyclo-solidcraft-add
#
# Erkennt das System (Debian/Ubuntu → .deb, Nobara/Fedora → .rpm) und eine
# schon vorhandene SolidCraft-Installation. Ohne Angabe:
#   * SolidCraft schon da (über dieses Skript, Paket oder Flatpak)  → Update auf dieselbe Art
#   * noch nicht da                                                  → Auswahl, Empfehlung: Paket
#
# Arten:
#   paket     .deb bzw. .rpm der SolidCraft-Seite (apt/dnf, braucht sudo) – empfohlen
#   flatpak   Flatpak aus dem SolidCraft-Repo (nur für diesen Benutzer, kein sudo)
#   appimage  AppImage nach ~/.local/lib/lcnc-cyclo (kein sudo, kein FUSE nötig)
#   quelle    selbst bauen aus dem eigenen Fork (Rust über rustup, dauert, braucht viel RAM)
#
# Danach trägt das Skript den Aufruf unter Einstellungen → CAD ein und prüft ihn
# mit examples/cad/TESTTEIL.step.
#
# Optionen:
#   --art paket|flatpak|appimage|quelle   Art festlegen (sonst erkannt bzw. gefragt)
#   --update        nur aktualisieren (Fehler, wenn nichts installiert ist)
#   --neu           neu installieren, auch wenn der Stand aktuell ist
#   --pruefen       nur anzeigen, was installiert ist, und den Aufruf testen
#   --entfernen     SolidCraft entfernen und die Einstellung leeren
#   --ja            keine Rückfragen (Empfehlung bzw. erkannte Art nehmen)
#   --repo URL      Quelle für "quelle" (Vorgabe: https://github.com/Slayer1000/solidcraft)
#   --zweig NAME    Zweig für "quelle" (Vorgabe: main)
#   --ordner DIR    Ordner für den Quellcode (Vorgabe: ~/solidcraft)
#   -h, --help      diese Hilfe
# ---------------------------------------------------------------------------
set -euo pipefail

UPSTREAM="tangency-labs/solidcraft"
DL_BASE="${CYCLO_SOLIDCRAFT_DL:-https://github.com/$UPSTREAM/releases/latest/download}"   # für Tests/Spiegel änderbar
APP_ID="io.tangencylabs.solidcraft"
FLATPAK_REPO="https://docs.solidcraft.io/flatpak/solidcraft.flatpakrepo"
FLATHUB_REPO="https://dl.flathub.org/repo/flathub.flatpakrepo"
SRC_REPO="https://github.com/Slayer1000/solidcraft"
SRC_BRANCH="main"
SRC_DIR="$HOME/solidcraft"
LIB="$HOME/.local/lib/lcnc-cyclo"
WRAPPER="$LIB/solidcraft-cli"            # Aufruf für AppImage und Eigenbau
STATE="${XDG_CONFIG_HOME:-$HOME/.config}/lcnc-cyclo/solidcraft.conf"
CYCLO_DIR="$(readlink -f "$(dirname "$(readlink -f "$0")")/../..")"
CYCLO_PY="$CYCLO_DIR/cyclo"

ART=""; MODE="auto"; FORCE=0; YES=0
while [ $# -gt 0 ]; do
  case "$1" in
    --art) ART="${2:?--art braucht paket, flatpak, appimage oder quelle}"; shift ;;
    --update) MODE="update" ;;
    --neu) FORCE=1 ;;
    --pruefen|--prüfen) MODE="pruefen" ;;
    --entfernen) MODE="entfernen" ;;
    --ja|-y) YES=1 ;;
    --repo) SRC_REPO="${2:?}"; shift ;;
    --zweig) SRC_BRANCH="${2:?}"; shift ;;
    --ordner) SRC_DIR="$(readlink -m "${2:?}")"; shift ;;
    -h|--help) sed -n 2,33p "$0"; exit 0 ;;
    *) echo "Unbekannte Option: $1 (Hilfe: --help)" >&2; exit 1 ;;
  esac
  shift
done
case "$ART" in ""|paket|flatpak|appimage|quelle) ;; *) echo "Unbekannte Art: $ART" >&2; exit 1 ;; esac

say()  { printf '\n\033[1m== %s\033[0m\n' "$*"; }
info() { printf '   %s\n' "$*"; }
warn() { printf '\033[33m   ! %s\033[0m\n' "$*" >&2; }
die()  { printf '\033[31m   ✗ %s\033[0m\n' "$*" >&2; exit 1; }
ask()  {  # ask "Frage" Vorgabe(j/n)
  [ "$YES" = 1 ] && { [ "$2" = j ]; return; }
  local a; read -r -p "   $1 [$( [ "$2" = j ] && echo J/n || echo j/N )] " a || true
  a="${a:-$2}"; [[ "$a" =~ ^[jJyY] ]]
}

# --------------------------------------------------------------------------- System
[ "$(id -u)" -eq 0 ] && die "Bitte als normaler Benutzer starten (sudo wird nur fürs Paket gefragt)."
. /etc/os-release 2>/dev/null || true
OS_ID="${ID:-unbekannt}"; OS_LIKE="${ID_LIKE:-}"; OS_NAME="${PRETTY_NAME:-$OS_ID}"
FAMILY="andere"
case " $OS_ID $OS_LIKE " in
  *" debian "*|*" ubuntu "*) FAMILY="debian" ;;
  *" fedora "*|*" nobara "*|*" rhel "*) FAMILY="fedora" ;;
esac
case "$(uname -m)" in
  x86_64|amd64) ARCH="x86_64" ;;
  aarch64|arm64) ARCH="aarch64" ;;
  *) ARCH="$(uname -m)" ;;
esac
RAM_GB=$(( $(awk '/MemTotal/ {print $2}' /proc/meminfo) / 1024 / 1024 ))

pkg_install() {  # Systempakete nachinstallieren
  case "$FAMILY" in
    debian) sudo apt-get update -qq && sudo apt-get install -y "$@" ;;
    fedora) sudo dnf install -y "$@" ;;
    *) die "Bitte selbst installieren: $*" ;;
  esac
}
need() { command -v "$1" >/dev/null 2>&1 || { info "$1 fehlt – wird installiert"; pkg_install "${2:-$1}"; }; }

# --------------------------------------------------------------------------- Zustand
STATE_ART=""
[ -f "$STATE" ] && STATE_ART="$(sed -n 's/^ART=//p' "$STATE" | head -1)"
save_state() { mkdir -p "$(dirname "$STATE")"; { echo "ART=$1"; echo "DATUM=$(date -Iseconds)"; if [ -n "${2:-}" ]; then echo "$2"; fi; } > "$STATE"; }

pkg_version() {
  case "$FAMILY" in
    debian) { dpkg-query -W -f='${Status} ${Version}' solidcraft 2>/dev/null || true; } | awk '/install ok installed/ {print $4}' ;;
    fedora) { rpm -q --qf '%{VERSION}' solidcraft 2>/dev/null || true; } | grep -v 'not installed' || true ;;
  esac
  true
}
flatpak_scope() {  # --user/--system, falls installiert
  command -v flatpak >/dev/null 2>&1 || return 1
  flatpak info --user "$APP_ID" >/dev/null 2>&1 && { echo --user; return 0; }
  flatpak info --system "$APP_ID" >/dev/null 2>&1 && { echo --system; return 0; }
  return 1
}
flatpak_version() { { flatpak info "$(flatpak_scope)" "$APP_ID" 2>/dev/null || true; } | sed -n 's/^ *Version: *//p' | head -1; }

detected() {  # was ist schon da? (eine Zeile je Art)
  local v
  v="$(pkg_version)"; [ -n "$v" ] && echo "paket $v"
  flatpak_scope >/dev/null && echo "flatpak $(flatpak_version)"
  [ -f "$LIB/SolidCraft.AppImage" ] && echo "appimage $(sed -n 's/^VERSION=//p' "$STATE" 2>/dev/null | head -1)"
  [ -x "$WRAPPER" ] && [ "$STATE_ART" = quelle ] && echo "quelle $(git -C "$SRC_DIR" rev-parse --short HEAD 2>/dev/null || true)"
  true
}

latest_tag() {  # neueste Version auf GitHub (ohne API: Weiterleitung von releases/latest)
  local u
  [ -n "${CYCLO_SOLIDCRAFT_DL:-}" ] && { echo "${CYCLO_SOLIDCRAFT_TAG:-}"; return 0; }
  u="$(curl -fsSLI -o /dev/null -w '%{url_effective}' "https://github.com/$UPSTREAM/releases/latest" 2>/dev/null)" || return 1
  case "$u" in */tag/*) echo "${u##*/}" ;; *) return 1 ;; esac
}

cli_value() {  # Wert für Einstellungen → CAD
  case "$1" in
    paket) command -v solidcraft-cli || echo /usr/bin/solidcraft-cli ;;
    flatpak) echo flatpak ;;
    appimage|quelle) echo "$WRAPPER" ;;
  esac
}

set_pref() {
  python3 - "$CYCLO_PY" "$1" <<'PY' || warn "Einstellung nicht gesetzt – bitte unter Einstellungen → CAD eintragen: $1"
import sys
sys.path.insert(0, sys.argv[1])
from cyclo import prefs
prefs.set_many({"solidcraft_cli": sys.argv[2]})
PY
}

smoke_test() {  # Aufruf über Cyclo testen (STEP → Netz → Erkennung)
  local val="$1" step="$CYCLO_PY/examples/cad/TESTTEIL.step"
  [ -f "$step" ] || { warn "Testteil fehlt ($step) – Test übersprungen"; return 0; }
  info "Test mit examples/cad/TESTTEIL.step …"
  if (cd "$CYCLO_PY" && python3 - "$step" "$val" <<'PY'
import sys
from cyclo.cad import solidcraft, features
m = solidcraft.load(sys.argv[1], cli=sys.argv[2], use_cache=False)
r = features.recognize(m)
print(f"   ✓ {m.info()} · {len(r['holes'])} Bohrungen · {len(r['pockets'])} Taschen")
sys.exit(0 if len(r["holes"]) == 7 else 1)
PY
  ); then return 0; fi
  warn "Test fehlgeschlagen – SolidCraft ist installiert, liefert aber nicht das Erwartete."
  return 1
}

download() {  # download <Asset> <Ziel>; prüft SHA256SUMS.txt der Version
  local asset="$1" dest="$2" base="$DL_BASE"
  need curl
  info "Lade $asset …"
  curl -fL --progress-bar -o "$dest.part" "$base/$asset" || die "Download fehlgeschlagen: $base/$asset"
  if curl -fsSL -o "$dest.sums" "$base/SHA256SUMS.txt" 2>/dev/null; then
    local want have
    want="$(awk -v a="$asset" '$2 == a || $2 == "*"a {print $1}' "$dest.sums")"
    have="$(sha256sum "$dest.part" | awk '{print $1}')"
    if [ -n "$want" ] && [ "$want" != "$have" ]; then rm -f "$dest.part" "$dest.sums"; die "Prüfsumme falsch – Download verworfen"; fi
    [ -n "$want" ] && info "Prüfsumme ok"
  else
    warn "Keine SHA256SUMS.txt gefunden – Prüfsumme nicht geprüft"
  fi
  rm -f "$dest.sums"; mv -f "$dest.part" "$dest"
}

# --------------------------------------------------------------------------- Arten
do_paket() {
  local ext tmp
  case "$FAMILY" in debian) ext=deb ;; fedora) ext=rpm ;; *) die "Paket gibt es nur für Debian/Ubuntu und Fedora/Nobara – bitte flatpak oder appimage wählen" ;; esac
  tmp="$(mktemp -d)"
  download "solidcraft-linux-$ARCH.$ext" "$tmp/solidcraft.$ext"
  chmod 644 "$tmp/solidcraft.$ext"; chmod 755 "$tmp"   # apt liest als _apt
  info "Installiere (sudo) …"
  case "$FAMILY" in
    debian) sudo apt-get install -y "$tmp/solidcraft.$ext" ;;
    fedora) if rpm -q solidcraft >/dev/null 2>&1; then sudo dnf upgrade -y "$tmp/solidcraft.$ext" || sudo dnf reinstall -y "$tmp/solidcraft.$ext"
            else sudo dnf install -y "$tmp/solidcraft.$ext"; fi ;;
  esac
  rm -rf "$tmp"
  save_state paket
}

do_flatpak() {
  need flatpak
  local scope origin=""
  if scope="$(flatpak_scope)"; then
    origin="$(flatpak info "$scope" --show-origin "$APP_ID" 2>/dev/null || true)"
    # aus einer .flatpak-Datei installiert (keine Quelle) oder alte Adresse: Quelle neu setzen
    if [ -n "$origin" ] && flatpak remotes "$scope" --columns=name 2>/dev/null | grep -qx "$origin"; then
      # alte Adressen (bherbruck.github.io, SolveCraft) finden keine Updates mehr
      if flatpak remotes "$scope" --columns=name,url 2>/dev/null | awk -v o="$origin" '$1 == o {print $2}' | grep -qiE 'bherbruck|solvecraft'; then
        [ "$scope" = --system ] && SUDO=sudo || SUDO=""
        $SUDO flatpak remote-modify "$scope" --url="https://docs.solidcraft.io/flatpak/repo/" "$origin"
      fi
      info "Flatpak aktualisieren ($scope, Quelle $origin) …"
      flatpak update "$scope" -y --noninteractive "$APP_ID"
      save_state flatpak
      return 0
    fi
    info "Flatpak ohne Update-Quelle installiert – wird über das SolidCraft-Repo neu installiert"
  fi
  scope="${scope:---user}"
  info "Flatpak-Quellen eintragen ($scope) …"
  [ "$scope" = --system ] && SUDO=sudo || SUDO=""
  $SUDO flatpak remote-add "$scope" --if-not-exists flathub "$FLATHUB_REPO"
  $SUDO flatpak remote-add "$scope" --if-not-exists solidcraft "$FLATPAK_REPO"
  $SUDO flatpak install "$scope" -y --noninteractive --reinstall solidcraft "$APP_ID"
  save_state flatpak
}

do_appimage() {
  mkdir -p "$LIB"
  local tag; tag="$(latest_tag || echo unbekannt)"
  download "solidcraft-linux-$ARCH.AppImage" "$LIB/SolidCraft.AppImage"
  chmod 755 "$LIB/SolidCraft.AppImage"
  # einmal entpacken: das CLI läuft dann ohne FUSE (Debian 13 hat libfuse2 nicht vorinstalliert)
  info "Entpacke …"
  rm -rf "$LIB/solidcraft-appimage" "$LIB/squashfs-root"
  (cd "$LIB" && ./SolidCraft.AppImage --appimage-extract >/dev/null) || die "AppImage lässt sich nicht entpacken"
  mv "$LIB/squashfs-root" "$LIB/solidcraft-appimage"
  cat > "$WRAPPER" <<EOF
#!/bin/sh
# solidcraft-cli aus dem SolidCraft-AppImage (angelegt von cyclo-solidcraft-add)
exec "$LIB/solidcraft-appimage/usr/bin/solidcraft-cli" "\$@"
EOF
  chmod 755 "$WRAPPER"
  save_state appimage "VERSION=$tag"
}

do_quelle() {
  case "$FAMILY" in
    debian) need git; need cc build-essential; need pkg-config; need curl ;;
    fedora) need git; need cc gcc; need c++ gcc-c++; need pkg-config pkgconf-pkg-config; need curl ;;
    *) for c in git cc pkg-config curl; do command -v "$c" >/dev/null || die "$c fehlt"; done ;;
  esac
  # Rust über rustup: das Repo legt die Version selbst fest (rust-toolchain.toml)
  [ -f "$HOME/.cargo/env" ] && . "$HOME/.cargo/env"
  if ! command -v rustup >/dev/null 2>&1; then
    if command -v cargo >/dev/null 2>&1 && ! ask "cargo ist da, aber kein rustup (SolidCraft braucht eine neue Rust-Version). rustup für diesen Benutzer installieren?" j; then
      die "Ohne rustup kein Eigenbau"
    fi
    info "Installiere rustup (nur für diesen Benutzer, ~/.cargo) …"
    curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal --no-modify-path
    . "$HOME/.cargo/env"
  fi
  if [ -d "$SRC_DIR/.git" ]; then
    info "Quellcode aktualisieren: $SRC_DIR"
    git -C "$SRC_DIR" fetch --depth 1 origin "$SRC_BRANCH"
    if [ "$FORCE" = 0 ] && [ -x "$WRAPPER" ] && [ "$(git -C "$SRC_DIR" rev-parse HEAD)" = "$(git -C "$SRC_DIR" rev-parse FETCH_HEAD)" ]; then
      info "Quellcode unverändert – nichts zu bauen (--neu baut trotzdem)"
      save_state quelle "REPO=$SRC_REPO"$'\n'"ORDNER=$SRC_DIR"
      return 0
    fi
    git -C "$SRC_DIR" checkout -q -B "$SRC_BRANCH" FETCH_HEAD
  else
    info "Quellcode holen: $SRC_REPO → $SRC_DIR"
    GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 -b "$SRC_BRANCH" "$SRC_REPO" "$SRC_DIR"
  fi
  # Speicher schonen: je Bauauftrag gut 4 GB, Linken ohne LTO bei wenig RAM
  local jobs=$(( RAM_GB / 4 )); [ "$jobs" -lt 1 ] && jobs=1; [ "$jobs" -gt "$(nproc)" ] && jobs="$(nproc)"
  local extra=()
  if [ "$RAM_GB" -lt 16 ]; then
    extra=(env CARGO_PROFILE_RELEASE_LTO=false CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16)
    warn "Nur ${RAM_GB} GB RAM: baue mit $jobs Auftrag/Aufträgen ohne LTO – das dauert (gut 30–60 min)."
  fi
  info "Baue solidcraft-cli ($jobs parallel) …"
  (cd "$SRC_DIR" && "${extra[@]}" cargo build --release -j "$jobs" -p solidcraft-cli --no-default-features) \
    || die "Bauen fehlgeschlagen (oft zu wenig RAM: Swap vergrößern oder appimage/paket nehmen)"
  mkdir -p "$LIB"
  install -m755 "$SRC_DIR/target/release/solidcraft-cli" "$WRAPPER"
  save_state quelle "REPO=$SRC_REPO"$'\n'"ORDNER=$SRC_DIR"
}

remove_art() {
  case "$1" in
    paket) case "$FAMILY" in debian) sudo apt-get remove -y solidcraft ;; fedora) sudo dnf remove -y solidcraft ;; esac ;;
    flatpak) flatpak uninstall "$(flatpak_scope)" -y --noninteractive "$APP_ID" ;;
    appimage) rm -rf "$LIB/SolidCraft.AppImage" "$LIB/solidcraft-appimage" "$WRAPPER" ;;
    quelle) rm -f "$WRAPPER"; info "Quellcode bleibt in $SRC_DIR (bei Bedarf selbst löschen)" ;;
  esac
}

# --------------------------------------------------------------------------- Ablauf
say "SolidCraft für LCNC-Cyclo"
info "System: $OS_NAME ($FAMILY, $ARCH, ${RAM_GB} GB RAM)"
mapfile -t HAVE < <(detected)
if [ "${#HAVE[@]}" -gt 0 ]; then for h in "${HAVE[@]}"; do info "vorhanden: $h"; done; else info "vorhanden: nichts"; fi
[ -n "$STATE_ART" ] && info "zuletzt über dieses Skript: $STATE_ART"
CUR="$(python3 -c "import sys; sys.path.insert(0, '$CYCLO_PY'); from cyclo import prefs; print(prefs.get('solidcraft_cli') or '')" 2>/dev/null || true)"
info "Einstellung CAD: ${CUR:-(leer)}"
LATEST="$(latest_tag || true)"; [ -n "$LATEST" ] && info "neueste SolidCraft-Version: $LATEST"

if [ "$MODE" = pruefen ]; then
  [ -n "$CUR" ] && smoke_test "$CUR"
  exit 0
fi

if [ "$MODE" = entfernen ]; then
  [ "${#HAVE[@]}" -gt 0 ] || { info "Nichts zu entfernen."; exit 0; }
  for h in "${HAVE[@]}"; do
    a="${h%% *}"
    [ -n "$ART" ] && [ "$a" != "$ART" ] && continue
    ask "$a entfernen?" j && remove_art "$a"
  done
  set_pref ""; rm -f "$STATE"
  say "Entfernt. Der Arbeitsbereich CAD-Modell ist ab dem nächsten Start von Cyclo ausgeblendet."
  exit 0
fi

# welche Art?
if [ -z "$ART" ]; then
  if [ -n "$STATE_ART" ]; then ART="$STATE_ART"
  elif [ "${#HAVE[@]}" -gt 0 ]; then ART="${HAVE[0]%% *}"
  fi
  if [ -n "$ART" ] && [ "$MODE" = auto ]; then
    info "Aktualisiere die vorhandene Installation ($ART)."
  fi
fi
if [ -z "$ART" ]; then
  [ "$MODE" = update ] && die "Nichts installiert – ohne --update starten"
  REC="paket"; [ "$FAMILY" = andere ] && REC="flatpak"
  if [ "$YES" = 1 ]; then ART="$REC"
  else
    echo
    echo "   Wie soll SolidCraft installiert werden?"
    echo "     1) paket     – .$( [ "$FAMILY" = fedora ] && echo rpm || echo deb ) der SolidCraft-Seite, Update über dieses Skript (sudo)$( [ "$REC" = paket ] && echo '   [empfohlen]')"
    echo "     2) flatpak   – Flatpak, nur für diesen Benutzer, Update auch über die Softwareverwaltung$( [ "$REC" = flatpak ] && echo '   [empfohlen]')"
    echo "     3) appimage  – eine Datei in ~/.local/lib/lcnc-cyclo, kein sudo"
    echo "     4) quelle    – selbst bauen aus $SRC_REPO (Rust, ${RAM_GB} GB RAM: $( [ "$RAM_GB" -ge 16 ] && echo 'ok' || echo 'knapp, dauert lange' ))"
    read -r -p "   Auswahl [1-4, Enter = $REC]: " c || true
    case "${c:-}" in
      1) ART=paket ;; 2) ART=flatpak ;; 3) ART=appimage ;; 4) ART=quelle ;; "") ART="$REC" ;;
      *) die "Abbruch" ;;
    esac
  fi
fi

# schon aktuell? (Paket/Flatpak/AppImage gegen die neueste Version)
if [ "$FORCE" = 0 ] && [ -n "$LATEST" ] && [ "$ART" != quelle ] && [ "$ART" != flatpak ]; then
  have=""
  for h in "${HAVE[@]}"; do [ "${h%% *}" = "$ART" ] && have="${h#* }"; done
  have="${have#v}"; have="${have%%[~-]*}"; latest="${LATEST#v}"
  if [ -n "$have" ] && [ "$have" = "$latest" ]; then
    info "$ART ist aktuell ($have) – nichts zu tun (--neu installiert trotzdem)."
    VAL="$(cli_value "$ART")"; [ "$CUR" = "$VAL" ] || set_pref "$VAL"
    smoke_test "$VAL" || true
    exit 0
  fi
fi

# andere Arten daneben? Nur eine soll Cyclo nutzen – die anderen dürfen bleiben.
for h in "${HAVE[@]}"; do
  a="${h%% *}"
  [ "$a" = "$ART" ] && continue
  info "Hinweis: $a ist ebenfalls installiert; Cyclo nutzt danach $ART."
done

say "Installiere bzw. aktualisiere: $ART"
"do_$ART"
VAL="$(cli_value "$ART")"
set_pref "$VAL"
info "Einstellungen → CAD: $VAL"
smoke_test "$VAL" || exit 1
say "Fertig. Cyclo neu starten (oder Einstellungen öffnen und speichern), dann Programmieren → CAD-Modell."
info "Später aktualisieren: cyclo-solidcraft-add   ·   prüfen: cyclo-solidcraft-add --pruefen"
