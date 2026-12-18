#!/usr/bin/env bash
set -euo pipefail
umask 077

erp_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
recovery_dir="$(realpath -- "${1:?Pass a Frappe backup directory}")"
cd "$erp_dir"

docker compose up -d --wait db redis-cache redis-queue
docker compose run --rm -T --no-deps configurator

docker compose exec -T db printenv MARIADB_ROOT_PASSWORD |
  docker compose run --rm -T --no-deps \
    -v "$recovery_dir:/recovery:ro" \
    -v "$erp_dir/restore_site.py:/tmp/aproch-restore-site.py:ro" \
    --entrypoint /home/frappe/frappe-bench/env/bin/python \
    -w /home/frappe/frappe-bench/sites backend /tmp/aproch-restore-site.py

docker compose run --rm -T --no-deps backend bench --site aproch.localhost migrate
docker compose up -d
