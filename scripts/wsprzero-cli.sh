#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: wsprzero COMMAND

Commands:
  status                 Show the dictation service status
  uninstall              Remove the service and runtime, keep config and key
  uninstall --purge      Also remove the config and API key
  help                   Show this help
EOF
}

command=${1:-help}
if [[ $# -gt 0 ]]; then
  shift
fi
case "$command" in
  status)
    [[ $# -eq 0 ]] || { usage >&2; exit 2; }
    exec systemctl --user status wsprzero.service
    ;;
  uninstall)
    [[ $# -eq 0 || ( $# -eq 1 && $1 == --purge ) ]] || { usage >&2; exit 2; }
    exec "$HOME/.local/share/wsprzero/uninstall.sh" "$@"
    ;;
  help|-h|--help)
    [[ $# -eq 0 ]] || { usage >&2; exit 2; }
    usage
    ;;
  *)
    usage >&2
    exit 2
    ;;
esac
