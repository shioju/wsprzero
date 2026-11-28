#!/usr/bin/env bash
set -euo pipefail

bundle_dir=${1:?Usage: device-install.sh BUNDLE_DIR}
app_dir=$HOME/.local/share/wsprzero
config_dir=$HOME/.config/wsprzero
unit_dir=$HOME/.config/systemd/user
key_file=$app_dir/openai.key

if [[ $(id -u) -eq 0 ]]; then
  echo 'Run WsprZero installation as the device user, not root.' >&2
  exit 1
fi
for file in wsprzero.pyz config.example.toml wsprzero.service device-uninstall.sh wsprzero-cli.sh; do
  if [[ ! -s "$bundle_dir/$file" ]]; then
    echo "Missing release file: $file" >&2
    exit 1
  fi
done
if ! command -v systemctl >/dev/null || ! command -v python3 >/dev/null; then
  echo 'WsprZero needs systemd user services and Python 3.' >&2
  exit 1
fi

if [[ ! -s "$key_file" ]]; then
  if [[ ! -r /dev/tty ]]; then
    echo 'No API key found. Run from a terminal or create the device key file first.' >&2
    exit 1
  fi
  printf 'Create an OpenAI API key at https://platform.openai.com/api-keys\n' > /dev/tty
  if ! IFS= read -r -s -p 'Paste API key (input hidden): ' api_key < /dev/tty; then
    printf '\nAPI key entry was cancelled.\n' > /dev/tty
    exit 1
  fi
  printf '\n' > /dev/tty
  if [[ -z "$api_key" ]]; then
    echo 'API key cannot be empty.' >&2
    exit 1
  fi
fi

install -d -m 700 "$app_dir" "$config_dir"
install -d -m 755 "$unit_dir"
install -d -m 755 "$HOME/.local/bin"
if [[ ! "$bundle_dir/wsprzero.pyz" -ef "$app_dir/wsprzero.pyz" ]]; then
  install -m 644 "$bundle_dir/wsprzero.pyz" "$app_dir/wsprzero.pyz"
fi
if [[ ! "$bundle_dir/config.example.toml" -ef "$app_dir/config.example.toml" ]]; then
  install -m 644 "$bundle_dir/config.example.toml" "$app_dir/config.example.toml"
fi
install -m 700 "$bundle_dir/device-uninstall.sh" "$app_dir/uninstall.sh"
install -m 755 "$bundle_dir/wsprzero-cli.sh" "$HOME/.local/bin/wsprzero"
if [[ ! -e "$config_dir/config.toml" ]]; then
  install -m 600 "$bundle_dir/config.example.toml" "$config_dir/config.toml"
fi
chmod 600 "$config_dir/config.toml"
if [[ -n ${api_key:-} ]]; then
  (umask 077; printf '%s' "$api_key" > "$key_file")
  unset api_key
fi
chmod 600 "$key_file"
install -m 644 "$bundle_dir/wsprzero.service" "$unit_dir/wsprzero.service"
systemctl --user daemon-reload
systemctl --user enable wsprzero.service
systemctl --user restart wsprzero.service
echo 'Installed and started WsprZero.'
echo 'Manage it with: wsprzero status | wsprzero uninstall'
