#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
source_dir="$PWD/drivers/acer-wmi-opensense-0.1.0"
if [[ ${1:-} == --apply ]]; then
  [[ $# -ge 2 ]] || { echo 'Informe o ID do plano revisado.' >&2; exit 2; }
  plan=$2; shift 2
  exec /usr/bin/python3 -I maintenance/opensense_maintenance.py driver-apply install --source "$source_dir" --plan "$plan" "$@"
fi
[[ $# == 0 || ${1:-} == --plan ]] || { echo 'Uso: sudo bash drivers/install-driver.sh [--plan|--apply ID [--sync-boot]]' >&2; exit 2; }
exec /usr/bin/python3 -I maintenance/opensense_maintenance.py driver-plan install --source "$source_dir"
