#!/usr/bin/env bash
set -euo pipefail

default_version=latest
version=${WSPRZERO_VERSION:-$default_version}
if [[ ! "$version" =~ ^(latest|v[0-9]+\.[0-9]+\.[0-9]+([.-][A-Za-z0-9.-]+)?)$ ]]; then
  echo 'WSPRZERO_VERSION must be latest or a release tag such as v1.2.3.' >&2
  exit 2
fi
if [[ $(id -u) -eq 0 ]]; then
  echo 'Run WsprZero installation as the device user, not root.' >&2
  exit 1
fi
for tool in curl tar sha256sum mktemp bash; do
  if ! command -v "$tool" >/dev/null; then
    echo "Missing required tool: $tool" >&2
    exit 1
  fi
done

release_url=https://github.com/shioju/wsprzero/releases
if [[ "$version" == latest ]]; then
  release_url=$release_url/latest/download
else
  release_url=$release_url/download/$version
fi

work_dir=$(mktemp -d)
trap 'rm -rf -- "$work_dir"' EXIT
curl -fsSL --retry 3 -o "$work_dir/wsprzero-bundle.tar.gz" "$release_url/wsprzero-bundle.tar.gz"
curl -fsSL --retry 3 -o "$work_dir/SHA256SUMS" "$release_url/SHA256SUMS"
(cd "$work_dir" && sha256sum -c SHA256SUMS)
mkdir "$work_dir/bundle"
tar -xzf "$work_dir/wsprzero-bundle.tar.gz" -C "$work_dir/bundle"
bash "$work_dir/bundle/device-install.sh" "$work_dir/bundle"
