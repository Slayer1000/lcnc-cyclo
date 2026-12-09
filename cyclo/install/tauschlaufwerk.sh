#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# LCNC-Cyclo – Tauschlaufwerk einrichten (NC-Programme per SSH/SFTP statt Netzlaufwerk)
#
#   cyclo-tauschlaufwerk [benutzer@]server:/ordner [--port N] [--lokal ORDNER]
#   cyclo-tauschlaufwerk            fragt Server, Benutzer und Ordner ab
#   cyclo-tauschlaufwerk --pruefen  Verbindung mit den gespeicherten Einstellungen prüfen
#   cyclo-tauschlaufwerk --netz     Netzwerk der Steuerung prüfen (nur lesen, ändert nichts)
#   cyclo-tauschlaufwerk --aus      Tauschlaufwerk abschalten (Einstellung leeren)
#   cyclo-tauschlaufwerk --zoller /Datenpool/LinuxCNC/Tooltable
#                                   Messdateien des Voreinstellgeräts von dort holen (Server wie eingerichtet)
#
# Legt bei Bedarf einen SSH-Schlüssel an (~/.ssh/id_ed25519), überträgt ihn einmalig auf den
# Server (dabei wird einmal das Passwort des Server-Benutzers abgefragt) und trägt alles unter
# Einstellungen → Tauschlaufwerk ein. Danach meldet sich Cyclo nur noch per Schlüssel an.
# ---------------------------------------------------------------------------
set -euo pipefail
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
CYCLO_PY="$(cd "$HERE/.." && pwd)"
KEY="$HOME/.ssh/id_ed25519"

info() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m ✓\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m !\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m ✗\033[0m %s\n' "$*" >&2; exit 1; }

pref() {  # pref KEY  -> Wert
  python3 -c "import sys; sys.path.insert(0, sys.argv[1]); from cyclo import prefs; print(prefs.get(sys.argv[2]) or '')" \
    "$CYCLO_PY" "$1" 2>/dev/null || true
}

set_prefs() {  # set_prefs host user path port [lokal]
  python3 - "$CYCLO_PY" "$@" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
from cyclo import prefs
host, user, path, port = sys.argv[2:6]
vals = {"share_host": host, "share_user": user, "share_path": path, "share_port": int(port or 22)}
if len(sys.argv) > 6 and sys.argv[6]:
    vals["share_local"] = sys.argv[6]
prefs.set_many(vals)
PY
}


check_net() {
  info "Netzwerk der Steuerung (nur Anzeige)"
  command -v ip >/dev/null || { warn "Befehl ip fehlt (Paket iproute2)"; return 0; }
  ip -br addr 2>/dev/null || true
  echo
  local n
  n="$( (ip route show default 2>/dev/null || true) | wc -l)"
  if [ "$n" -gt 1 ]; then warn "$n Standardrouten – es darf nur eine geben (über das Haus-LAN):"; ip route show default
  else ok "Standardroute: $(ip route show default 2>/dev/null || echo keine)"; fi
  if command -v nmcli >/dev/null; then
    echo
    info "NetworkManager – Mesa- und EtherCAT-Karte sollten unmanaged sein:"
    nmcli -t -f DEVICE,TYPE,STATE dev 2>/dev/null | sed 's/^/    /' || true
    echo "    abschalten: sudo nmcli dev set <karte> managed no"
  fi
  if systemctl is-active --quiet avahi-daemon 2>/dev/null; then
    warn "avahi-daemon läuft (mDNS-Rundrufe auf allen Karten) – aus: sudo systemctl disable --now avahi-daemon avahi-daemon.socket"
  else ok "avahi-daemon aus"; fi
  if command -v resolvectl >/dev/null && resolvectl status 2>/dev/null | grep -qE '\+LLMNR|\+mDNS'; then
    warn "systemd-resolved sendet LLMNR/mDNS – in /etc/systemd/resolved.conf: LLMNR=no und MulticastDNS=no"
  fi
  if mount 2>/dev/null | grep -qE ' type (cifs|smb3|nfs4?) '; then
    warn "Noch eingebundene Netzlaufwerke:"; mount | grep -E ' type (cifs|smb3|nfs4?) ' | sed 's/^/    /'
  else ok "kein Netzlaufwerk eingebunden"; fi
}

PORT=22; LOCAL=""; TARGET=""; MODE="setup"
while [ $# -gt 0 ]; do
  case "$1" in
    --port) PORT="${2:?}"; shift ;;
    --lokal) LOCAL="${2:?}"; shift ;;
    --pruefen) MODE="check" ;;
    --netz) MODE="net" ;;
    --aus) MODE="off" ;;
    --zoller) MODE="zoller"; ZDIR="${2:?Ordner fehlt}"; shift ;;
    -h|--help) sed -n '3,16p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) TARGET="$1" ;;
  esac
  shift
done

case "$MODE" in
  net) check_net; exit 0 ;;
  off) set_prefs "" "" "" 22; ok "Tauschlaufwerk abgeschaltet"; exit 0 ;;
esac

command -v ssh >/dev/null && command -v sftp >/dev/null || die "OpenSSH-Client fehlt (Debian: sudo apt install openssh-client)"

if [ "$MODE" = "check" ] || [ "$MODE" = "zoller" ]; then
  HOST="$(pref share_host)"; USER_="$(pref share_user)"; DIR="$(pref share_path)"; PORT="$(pref share_port)"
  [ -n "$HOST" ] || die "Kein Tauschlaufwerk eingerichtet"
else
  if [ -n "$TARGET" ]; then
    case "$TARGET" in *:*) ;; *) die "Format: [benutzer@]server:/ordner" ;; esac
    HOSTPART="${TARGET%%:*}"; DIR="${TARGET#*:}"
    case "$HOSTPART" in *@*) USER_="${HOSTPART%@*}"; HOST="${HOSTPART#*@}" ;; *) USER_="$USER"; HOST="$HOSTPART" ;; esac
  else
    read -r -p "Server (IP-Adresse) [$(pref share_host)]: " HOST; HOST="${HOST:-$(pref share_host)}"
    d="$(pref share_user)"; d="${d:-$USER}"
    read -r -p "Benutzer auf dem Server [$d]: " USER_; USER_="${USER_:-$d}"
    read -r -p "Ordner auf dem Server [$(pref share_path)]: " DIR; DIR="${DIR:-$(pref share_path)}"
  fi
  [ -n "$HOST" ] && [ -n "$DIR" ] || die "Server und Ordner nötig"
  if ! [[ "$HOST" =~ ^[0-9.]+$ || "$HOST" == *:* ]]; then
    warn "$HOST ist ein Name – besser die IP-Adresse nehmen (keine Namenssuche per Rundruf im Maschinennetz)"
  fi
fi
T="$USER_@$HOST"
SSHO=(-o BatchMode=yes -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new -p "${PORT:-22}")
if [ "$MODE" = "setup" ]; then
  if [ ! -f "$KEY" ]; then
    info "SSH-Schlüssel anlegen: $KEY"
    mkdir -p "$HOME/.ssh"; chmod 700 "$HOME/.ssh"
    ssh-keygen -q -t ed25519 -N "" -C "cyclo@$(hostname)" -f "$KEY"
  fi
  if ! ssh "${SSHO[@]}" "$T" true 2>/dev/null; then
    info "Schlüssel auf $T übertragen – einmalig das Passwort von $USER_ auf dem Server eingeben:"
    ssh-copy-id -i "$KEY.pub" -p "$PORT" -o StrictHostKeyChecking=accept-new "$T" || die "Übertragen fehlgeschlagen"
  fi
fi

info "Teste $T${DIR:+:$DIR}"
ssh "${SSHO[@]}" "$T" true || die "Anmeldung per Schlüssel geht nicht"
ok "Anmeldung per Schlüssel"
if [ -n "$DIR" ]; then
  QDIR="$(printf '%q' "$DIR")"
  ssh "${SSHO[@]}" "$T" "test -d $QDIR" || die "Ordner $DIR gibt es auf dem Server nicht"
  N="$(ssh "${SSHO[@]}" "$T" "find $QDIR -mindepth 1 -maxdepth 1 | wc -l")"
  ok "Ordner erreichbar ($N Einträge)"
  ssh "${SSHO[@]}" "$T" "command -v find >/dev/null && find $QDIR -maxdepth 0 -printf ok" | grep -q ok \
    || warn "GNU find fehlt auf dem Server – die Liste im Tauschlaufwerk braucht es"
fi

if [ "$MODE" = "zoller" ]; then
  QZ="$(printf '%q' "$ZDIR")"
  ssh "${SSHO[@]}" "$T" "test -d $QZ" || die "Ordner $ZDIR gibt es auf dem Server nicht"
  NZ="$(ssh "${SSHO[@]}" "$T" "find $QZ -maxdepth 1 -iname '*.xml' | wc -l")"
  ok "Zoller-Ordner erreichbar ($NZ XML-Dateien warten)"
  ssh "${SSHO[@]}" "$T" "test -w $QZ" || warn "Keine Schreibrechte – Dateien können nicht nach importiert/ verschoben werden"
  python3 - "$CYCLO_PY" "$ZDIR" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
from cyclo import prefs
prefs.set_many({"share_presetter": sys.argv[2]})
PY
  ok "Werkzeugvermessung holt jetzt neue Messungen von $T:$ZDIR"
  echo "Sie landen im lokalen Ordner Werkzeugvermessung und werden wie gewohnt übernommen (M100 holt sofort)."
fi

if [ "$MODE" = "setup" ]; then
  set_prefs "$HOST" "$USER_" "$DIR" "$PORT" "$LOCAL"
  ok "Eingetragen unter Einstellungen → Tauschlaufwerk"
  echo
  echo "In Cyclo: Dateiverwaltung → ⇄ Tauschlaufwerk, Softkeys 'Vom Server holen' / 'Auf Server schreiben'."
  echo "Läuft Cyclo schon, Einstellungen einmal öffnen und mit OK schließen (oder neu starten)."
  echo "Netzwerk der Steuerung prüfen: cyclo-tauschlaufwerk --netz"
fi
