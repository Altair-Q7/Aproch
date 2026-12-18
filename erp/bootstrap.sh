#!/usr/bin/env bash
set -euo pipefail
umask 077

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p -m 700 .local
exec 9>.local/bootstrap.lock
flock -n 9

compose=(docker compose -f compose.yaml)
site=aproch.localhost

if [[ ! -e .env ]]; then
    project="${COMPOSE_PROJECT_NAME:-aproch-erp}"
    if docker volume inspect "${project}_db" >/dev/null 2>&1; then
        echo 'Restore the database credentials for the existing volume before bootstrapping.' >&2
        exit 1
    fi
    (set -o noclobber; printf 'APROCH_ERP_DB_ROOT_PASSWORD=%s\n' "$(openssl rand -hex 32)" > .env)
fi

"${compose[@]}" config --quiet
"${compose[@]}" build backend
"${compose[@]}" up -d --wait db redis-cache redis-queue
"${compose[@]}" run --rm -T --no-deps configurator

if ! "${compose[@]}" run --rm -T --no-deps backend test -f "sites/$site/site_config.json"; then
    if [[ ! -e .local/administrator-password ]]; then
        openssl rand -hex -out .local/administrator-password 24
    fi
    {
        "${compose[@]}" exec -T db printenv MARIADB_ROOT_PASSWORD
        sed -n '1p' .local/administrator-password
    } | "${compose[@]}" run --rm -T --no-deps backend bash -euc '
        IFS= read -r db_password
        IFS= read -r admin_password
        bench new-site "$1" --db-host db --mariadb-user-host-login-scope="%" \
            --db-root-password "$db_password" --admin-password "$admin_password" --set-default
    ' bash "$site"
fi

"${compose[@]}" run --rm -T --no-deps backend bench --site "$site" install-app erpnext aproch_payments
"${compose[@]}" run --rm -T --no-deps backend bench --site "$site" migrate
"${compose[@]}" up -d --no-build
"${compose[@]}" exec -T backend bench --site "$site" list-apps --format text
