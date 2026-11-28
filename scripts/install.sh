#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
target=${1:-zero}
ssh_config=${WSPRZERO_SSH_CONFIG:-$HOME/.ssh/config}
key_file=${WSPRZERO_KEY_FILE:-$HOME/.local/share/wsprzero/openai.key}
key_source=
api_key=

prompt_api_key() {
  if [[ ! -t 0 ]]; then
    echo 'API key was rejected. Run interactively to enter a replacement key.' >&2
    return 1
  fi
  printf 'Create an OpenAI API key at https://platform.openai.com/api-keys\n'
  if ! IFS= read -r -s -p 'Paste API key (input hidden): ' api_key; then
    printf '\nAPI key entry was cancelled.\n' >&2
    return 1
  fi
  printf '\n'
  if [[ -z "$api_key" ]]; then
    echo 'API key cannot be empty.' >&2
    return 1
  fi
}

send_prompted_key() {
  printf '%s' "$api_key" | ssh -F "$ssh_config" -o BatchMode=yes "$target" \
    'umask 077; cat > "$HOME/.local/share/wsprzero/openai.key"'
  unset api_key
}

ssh -F "$ssh_config" -o BatchMode=yes "$target" true

if ! ssh -F "$ssh_config" -o BatchMode=yes "$target" \
  'test -s "$HOME/.local/share/wsprzero/openai.key"'; then
  if [[ -s "$key_file" ]]; then
    key_source=file
  elif [[ -t 0 ]]; then
    prompt_api_key
    key_source=prompt
  else
    echo "No device key found. Run interactively or set WSPRZERO_KEY_FILE to a nonempty key file." >&2
    exit 1
  fi
fi

"$repo_root/scripts/deploy.sh" "$target"

if [[ "$key_source" == file ]]; then
  rsync --chmod=F600 -e "ssh -F \"$ssh_config\" -o BatchMode=yes" \
    "$key_file" "$target:.local/share/wsprzero/openai.key"
elif [[ "$key_source" == prompt ]]; then
  send_prompted_key
fi

for attempt in 1 2 3; do
  if ssh -F "$ssh_config" -o BatchMode=yes "$target" \
    'bash "$HOME/.local/share/wsprzero/device-install.sh" "$HOME/.local/share/wsprzero"'; then
    echo "Installed and started WsprZero on $target."
    exit 0
  else
    status=$?
  fi
  if [[ $status -ne 3 ]]; then
    exit "$status"
  fi
  if [[ $attempt -eq 3 ]]; then
    echo 'API key rejected three times; installation stopped.' >&2
    exit 1
  fi
  prompt_api_key
  send_prompted_key
done
