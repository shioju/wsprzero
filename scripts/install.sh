#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
target=${1:-zero}
ssh_config=${WSPRZERO_SSH_CONFIG:-$HOME/.ssh/config}
key_file=${WSPRZERO_KEY_FILE:-$HOME/.local/share/wsprzero/openai.key}

if [[ ! -s "$key_file" ]]; then
  echo "API key file missing or empty: $key_file" >&2
  exit 1
fi

"$repo_root/scripts/deploy.sh" "$target"
ssh -F "$ssh_config" -o BatchMode=yes "$target" \
  'install -d -m 700 "$HOME/.config/wsprzero" "$HOME/.config/systemd/user"; if [ ! -e "$HOME/.config/wsprzero/config.toml" ]; then cp "$HOME/.local/share/wsprzero/config.example.toml" "$HOME/.config/wsprzero/config.toml"; fi'

if ! ssh -F "$ssh_config" -o BatchMode=yes "$target" 'test -s "$HOME/.local/share/wsprzero/openai.key"'; then
  rsync --chmod=F600 -e "ssh -F \"$ssh_config\" -o BatchMode=yes" \
    "$key_file" "$target:.local/share/wsprzero/openai.key"
fi
ssh -F "$ssh_config" -o BatchMode=yes "$target" \
  'chmod 600 "$HOME/.local/share/wsprzero/openai.key"'

rsync -e "ssh -F \"$ssh_config\" -o BatchMode=yes" \
  "$repo_root/systemd/wsprzero.service" "$target:.config/systemd/user/wsprzero.service"
ssh -F "$ssh_config" -o BatchMode=yes "$target" \
  'systemctl --user daemon-reload && systemctl --user enable --now wsprzero.service'
echo "Installed and started WsprZero on $target."
