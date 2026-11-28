#!/usr/bin/env bash
set -euo pipefail

mode=${1:-}
if [[ -n "$mode" && "$mode" != --purge ]]; then
  echo 'Usage: device-uninstall.sh [--purge]' >&2
  exit 2
fi
if [[ $(id -u) -eq 0 ]]; then
  echo 'Run WsprZero uninstallation as the device user, not root.' >&2
  exit 1
fi

systemctl --user disable --now wsprzero.service 2>/dev/null || true
rm -f -- "$HOME/.config/systemd/user/wsprzero.service" \
  "$HOME/.local/bin/wsprzero" \
  "$HOME/.local/share/wsprzero/wsprzero.pyz" \
  "$HOME/.local/share/wsprzero/config.example.toml" \
  "$HOME/.local/share/wsprzero/wsprzero.service" \
  "$HOME/.local/share/wsprzero/device-install.sh" \
  "$HOME/.local/share/wsprzero/device-uninstall.sh" \
  "$HOME/.local/share/wsprzero/uninstall.sh"
systemctl --user daemon-reload
if [[ "$mode" == --purge ]]; then
  rm -f -- "$HOME/.config/wsprzero/config.toml" \
    "$HOME/.local/share/wsprzero/openai.key"
  rmdir "$HOME/.config/wsprzero" 2>/dev/null || true
fi
rmdir "$HOME/.local/share/wsprzero" 2>/dev/null || true
echo 'Uninstalled WsprZero.'
echo 'The API key and configuration remain unless --purge was used.'
