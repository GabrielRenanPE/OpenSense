#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
mode=${1:---app-only}
case "$mode" in
  --driver-only) shift; exec bash drivers/install-driver.sh "$@" ;;
  --doctor) exec /usr/bin/python3 -I maintenance/opensense_maintenance.py doctor ;;
  --dry-run|--plan)
    printf '%s\n' 'PLANO: compilar e testar como usuário, preparar estágio e instalar somente o aplicativo.' 'Sem DKMS, depmod, geração de imagens, hooks ou alterações de boot.'
    for tool in cmake ctest c++ python3; do command -v "$tool" || { echo "Dependência ausente: $tool" >&2; exit 1; }; done
    exit 0 ;;
  --app-only|default) shift || true ;;
  *) echo 'Uso: bash install.sh [--app-only|--dry-run|--doctor|--driver-only [--apply ID [--sync-boot]]]' >&2; exit 2 ;;
esac
if (( EUID == 0 )); then echo 'Execute como usuário normal. Somente a cópia final solicitará sudo.' >&2; exit 1; fi
for tool in cmake ctest c++ python3 sudo; do command -v "$tool" >/dev/null || { echo "Dependência ausente: $tool" >&2; exit 1; }; done
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local -DBUILD_TESTING=ON
cmake --build build --parallel 2
ctest --test-dir build --output-on-failure
stage=$(mktemp -d /tmp/opensense-stage.XXXXXX)
trap 'rm -rf -- "$stage"' EXIT
DESTDIR="$stage" cmake --install build
/usr/bin/python3 -I maintenance/opensense_maintenance.py app-plan --stage "$stage" > "$stage/plan.json"
cat "$stage/plan.json"
plan_id=$(/usr/bin/python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$stage/plan.json")
sudo /usr/bin/python3 -I maintenance/opensense_maintenance.py app-install --stage "$stage" --plan "$plan_id"
printf '%s\n' 'OpenSense 0.6.6 beta instalado. Abra pelo menu ou execute opensense. Seu driver não foi reinstalado.'
