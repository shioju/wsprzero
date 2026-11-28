#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
target=${1:-zero}
ssh_config=${WSPRZERO_SSH_CONFIG:-$HOME/.ssh/config}

python3 "$repo_root/scripts/build.py"
ssh -F "$ssh_config" -o BatchMode=yes "$target" 'install -d -m 700 "$HOME/.local/share/wsprzero"'
rsync -e "ssh -F \"$ssh_config\" -o BatchMode=yes" \
  "$repo_root/dist/wsprzero.pyz" "$target:.local/share/wsprzero/wsprzero.pyz"
rsync -e "ssh -F \"$ssh_config\" -o BatchMode=yes" \
  "$repo_root/config.example.toml" "$target:.local/share/wsprzero/config.example.toml"
echo "Deployed runtime to $target; no service was installed or started."
