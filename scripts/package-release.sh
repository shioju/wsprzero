#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
release_version=${1:-latest}
if [[ ! "$release_version" =~ ^(latest|v[0-9]+\.[0-9]+\.[0-9]+([.-][A-Za-z0-9.-]+)?)$ ]]; then
  echo 'Release version must be latest or a tag such as v1.2.3.' >&2
  exit 2
fi
python3 "$repo_root/scripts/build.py"
release_dir=$repo_root/dist/release
mkdir -p "$release_dir"
stage_dir=$(mktemp -d)
trap 'rm -rf -- "$stage_dir"' EXIT
cp "$repo_root/dist/wsprzero.pyz" "$stage_dir/wsprzero.pyz"
cp "$repo_root/config.example.toml" "$stage_dir/config.example.toml"
cp "$repo_root/systemd/wsprzero.service" "$stage_dir/wsprzero.service"
cp "$repo_root/scripts/device-install.sh" "$stage_dir/device-install.sh"
cp "$repo_root/scripts/device-uninstall.sh" "$stage_dir/device-uninstall.sh"
cp "$repo_root/scripts/wsprzero-cli.sh" "$stage_dir/wsprzero-cli.sh"
tar -czf "$release_dir/wsprzero-bundle.tar.gz" -C "$stage_dir" .
(cd "$release_dir" && sha256sum wsprzero-bundle.tar.gz > SHA256SUMS)
sed "s/^default_version=latest$/default_version=$release_version/" \
  "$repo_root/scripts/bootstrap.sh" > "$release_dir/install.sh"
echo "$release_dir"
