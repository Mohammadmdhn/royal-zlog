#!/usr/bin/env bash
# Install only Royal Z-Log; no printer configuration or firmware changes.
set -Eeuo pipefail
umask 077
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
url="${ROYAL_ZLOG_URL:-http://127.0.0.1:7125}"
if [[ $EUID -eq 0 ]]; then echo "Run as the normal printer user, not root."; exit 1; fi
for c in python3 systemctl sudo install; do command -v "$c" >/dev/null || { echo "Missing dependency: $c"; exit 1; }; done
python3 -c 'import sys; assert sys.version_info >= (3,8), "Python 3.8+ required"'
# Do not install on printing/paused/unknown devices; use API roots rather than hardcoded usernames.
report="$(python3 "$here/zlog.py" doctor --url "$url")" || { echo "Moonraker discovery failed. Check service and port; optional ROYAL_ZLOG_URL override."; exit 1; }
printf '%s\n' "$report"
readarray -t paths < <(printf '%s' "$report" | python3 -c 'import json,sys; v=json.load(sys.stdin); assert v["ready_to_install"],"Printer not idle/ready"; print(v["roots"]["config"]); print(v["roots"]["gcodes"])')
[[ ${#paths[@]} -eq 2 ]] || { echo "Printer not idle or essential coordinates unavailable; no changes made."; exit 1; }
cfg="$(realpath -e "${paths[0]}")"; gcodes="$(realpath -e "${paths[1]}")"
[[ -d "$cfg" && -w "$cfg" && -d "$gcodes" ]] || { echo "Config root must be writable by current printer user; no ownership changes attempted."; exit 1; }
dest="$HOME/.local/share/royal-zlog"; out="$cfg/royal-zlog"
# Avoid systemd injection and accidental symlink writes.
for field in "$dest" "$out" "$url" "$USER"; do [[ "$field" =~ ^[a-zA-Z0-9_./:@-]+$ ]] || { echo "Unsupported service path/URL characters"; exit 1; }; done
[[ ! -L "$dest" && ! -L "$out" ]] || { echo "Refusing symlink target"; exit 1; }
unit=/etc/systemd/system/royal-zlog.service
if [[ -e "$unit" || -e "$dest/zlog.py" ]]; then echo "Already installed; use doctor. Uninstall explicitly before updating."; exit 1; fi
if [[ "${1:-}" == "--check" ]]; then echo "Preflight passed; no changes made."; exit 0; fi
[[ $# -eq 0 ]] || { echo "Usage: bash install.sh [--check]"; exit 1; }
sudo -v
started_at="$(date +%s)"
mkdir -p "$dest" "$out"
install -m 755 "$here/zlog.py" "$dest/zlog.py"
tmp="$(mktemp)"; added=0
cleanup() { rm -f "$tmp"; }
rollback() { echo "Installation failed; rolling back ONLY Z-Log service, preserving all data."; sudo systemctl disable --now royal-zlog.service || true; if [[ $added -eq 1 ]]; then sudo rm -f "$unit"; fi; sudo systemctl daemon-reload || true; rm -f "$dest/zlog.py"; cleanup; }
trap 'rollback' ERR
cat >"$tmp" <<EOF
[Unit]
Description=Royal Z-Log read-only Moonraker monitor
After=network.target
[Service]
Type=simple
User=$USER
ExecStart=/usr/bin/python3 $dest/zlog.py run --url $url --output $out
Restart=on-failure
RestartSec=10
Nice=10
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
UMask=0077
[Install]
WantedBy=multi-user.target
EOF
sudo install -m 644 "$tmp" "$unit"; added=1
sudo systemctl daemon-reload
sudo systemctl enable --now royal-zlog.service
ok=0
for i in {1..15}; do
  if systemctl is-active --quiet royal-zlog.service && python3 - "$out/health.json" "$started_at" <<'PY2'
import datetime,json,sys
try:
 d=json.load(open(sys.argv[1])); t=datetime.datetime.fromisoformat(d["at_utc"]); assert d["ok"] and t.timestamp() >= int(sys.argv[2]) and (datetime.datetime.now(datetime.timezone.utc)-t).total_seconds()<20
except (OSError,ValueError,KeyError,AssertionError): sys.exit(1)
PY2
  then ok=1; break; fi
  sleep 1
done
if [[ $ok -ne 1 ]]; then
  sudo journalctl -u royal-zlog.service -n 20 --no-pager || true
  rollback; exit 1
fi
trap - ERR; cleanup
echo "Installed & verified. Logs: $out. No Klipper/Moonraker restart. No printer commands sent."
