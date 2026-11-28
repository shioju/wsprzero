#!/usr/bin/env bash
set -euo pipefail

target=${1:-zero}
mode=${2:-}
repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
ssh_config=${WSPRZERO_SSH_CONFIG:-$HOME/.ssh/config}
if [[ -n "$mode" && "$mode" != "--purge" ]]; then
  echo "Usage: $0 [ssh-target] [--purge]" >&2
  exit 2
fi

if [[ "$mode" == --purge ]]; then
  ssh -F "$ssh_config" -o BatchMode=yes "$target" 'bash -s -- --purge' \
    < "$repo_root/scripts/device-uninstall.sh"
else
  ssh -F "$ssh_config" -o BatchMode=yes "$target" 'bash -s' \
    < "$repo_root/scripts/device-uninstall.sh"
fi
echo "Uninstalled WsprZero from $target."
