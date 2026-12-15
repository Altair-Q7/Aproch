#!/bin/bash
# Runs inside the backend container. Creates the site once, then migrates and
# configures the demo. Safe to run again.
set -euo pipefail
SITE=aproch.localhost
cd /home/frappe/frappe-bench

if [ ! -f "sites/$SITE/site_config.json" ]; then
  bench new-site "$SITE" \
    --db-root-password "$DB_ROOT_PASSWORD" \
    --admin-password "$ADMIN_PASSWORD" \
    --mariadb-user-host-login-scope=% \
    --install-app aproch
fi
bench use "$SITE"
bench --site "$SITE" migrate
bench --site "$SITE" set-config host_name "http://127.0.0.1:${APROCH_PORT:-8080}"
bench --site "$SITE" enable-scheduler
bench --site "$SITE" execute aproch.aproch_setup.install.prepare_demo \
  --kwargs "{\"password\": \"$DEMO_PASSWORD\", \"seed\": ${SEED:-1}}"
