#!/usr/bin/env bash
set -euo pipefail

target=${1:-zero}
mode=${2:-}
ssh_config=${WSPRZERO_SSH_CONFIG:-$HOME/.ssh/config}
if [[ -n "$mode" && "$mode" != "--purge" ]]; then
  echo "Usage: $0 [ssh-target] [--purge]" >&2
  exit 2
fi

ssh -F "$ssh_config" -o BatchMode=yes "$target" \
  'systemctl --user disable --now wsprzero.service 2>/dev/null || true; rm -f -- "$HOME/.config/systemd/user/wsprzero.service" "$HOME/.local/share/wsprzero/wsprzero.pyz" "$HOME/.local/share/wsprzero/config.example.toml"; systemctl --user daemon-reload'

if [[ "$mode" == "--purge" ]]; then
  ssh -F "$ssh_config" -o BatchMode=yes "$target" \
    'rm -f -- "$HOME/.config/wsprzero/config.toml" "$HOME/.local/share/wsprzero/openai.key"; rmdir "$HOME/.config/wsprzero" "$HOME/.local/share/wsprzero" 2>/dev/null || true'
fi
echo "Uninstalled WsprZero from $target."
