#!/usr/bin/env bash
set -euo pipefail
[[ $EUID != 0 ]] || { echo "Run as the original installation user"; exit 1; }
echo "Removing ONLY Royal Z-Log service. Log artifacts and printer configuration untouched."
sudo systemctl disable --now royal-zlog.service
sudo rm -f /etc/systemd/system/royal-zlog.service
sudo systemctl daemon-reload
rm -f "$HOME/.local/share/royal-zlog/zlog.py"
echo "Removed; saved logs remain in printer config root/royal-zlog."
