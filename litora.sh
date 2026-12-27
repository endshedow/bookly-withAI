#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
command -v docker >/dev/null || { echo 'Install Docker Engine + Docker Compose plugin first.' >&2; exit 1; }
docker compose version >/dev/null
command_name=${1:-help}
if [[ "$command_name" == init ]]; then
    mode=${2:-local}
    case "$mode" in local|server|proxy) ;; *) echo 'Mode: local, server or proxy' >&2; exit 1;; esac
    [[ ! -e .env ]] || { echo '.env already exists; it was NOT overwritten.' >&2; exit 1; }
    umask 077
    temp_file=$(mktemp .env.XXXXXX)
    trap 'rm -f -- "$temp_file"' EXIT
    docker run --rm python:3.12-slim python -c '
import secrets, sys
mode=sys.argv[1]; secure=mode!="local"
values={"SECRET_KEY":secrets.token_hex(48),"DB_PASSWORD":secrets.token_hex(32),"DB_NAME":"litora","DB_USER":"litora","DEBUG":"0","ALLOWED_HOSTS":"student8.softclub.tj,localhost,127.0.0.1","CSRF_TRUSTED_ORIGINS":"https://student8.softclub.tj" if secure else "http://localhost:8765,http://127.0.0.1:8765","HTTPS":str(int(secure)),"PUBLIC_SCHEME":"https" if secure else "http","HTTP_PORT":"8765","SEED_DEMO":"0" if secure else "1","DEPLOY_MODE":mode,"TRANSLATION_PROVIDER":"google","TTS_PROXY":""}
print("\n".join(k+"="+v for k,v in values.items()))
' "$mode" > "$temp_file"
    # Hard-link refuses to overwrite a file created concurrently.
    ln "$temp_file" .env
    echo "Created .env for $mode. Next: bash litora.sh up"
    exit 0
fi
[[ -f .env ]] || { echo 'First: bash litora.sh init local|server|proxy' >&2; exit 1; }
# Read just one non-secret value; never source the dotenv file as shell code.
mode=$(sed -n 's/^DEPLOY_MODE=//p' .env | tail -n 1)
compose=(docker compose -f docker-compose.yml)
[[ "$mode" != server ]] || compose+=(-f compose.server.yml)
case "$command_name" in
    up) "${compose[@]}" up -d --build ;;
    stop) "${compose[@]}" stop ;;
    logs) shift; "${compose[@]}" logs --tail=100 -f "$@" ;;
    status) "${compose[@]}" ps ;;
    manage) shift; "${compose[@]}" exec backend python manage.py "$@" ;;
    check) "${compose[@]}" exec backend python manage.py check; "${compose[@]}" exec backend python manage.py check_audio ;;
    test) "${compose[@]}" exec backend python manage.py test shelf --noinput ;;
    *) echo 'Usage: bash litora.sh init local|server|proxy | up | stop | status | logs [service] | manage <command> | check | test' ;;
esac
