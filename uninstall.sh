#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ ${1:-} == --apply && $# == 2 ]]; then
  exec /usr/bin/python3 -I maintenance/opensense_maintenance.py app-remove --plan "$2"
fi
[[ $# == 0 || ${1:-} == --plan ]] || { echo 'Uso: sudo bash uninstall.sh [--plan|--apply ID]' >&2; exit 2; }
exec /usr/bin/python3 -I maintenance/opensense_maintenance.py app-remove-plan
