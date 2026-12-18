ARG ERPNEXT_VERSION=v16.50.0
FROM frappe/erpnext:${ERPNEXT_VERSION}

COPY --chown=frappe:root apps/aproch_payments/ /home/frappe/frappe-bench/apps/aproch_payments/
COPY --chown=frappe:root apps/aproch_payments/aproch_payments/public/ /home/frappe/frappe-bench/assets/aproch_payments/
COPY --chown=frappe:root apps/aproch/aproch/public/site/favicon.svg /home/frappe/frappe-bench/assets/aproch_brand/
COPY --chown=frappe:root apps/aproch/aproch/public/site/fonts/*.woff2 /home/frappe/frappe-bench/assets/aproch_brand/fonts/
COPY --chown=frappe:root apps/aproch/aproch/public/site/images/aproch-logo.svg apps/aproch/aproch/public/site/images/feature-*.jpg /home/frappe/frappe-bench/assets/aproch_brand/images/
RUN set -eu; \
    purelib="$(env/bin/python -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"; \
    printf '%s\n' /home/frappe/frappe-bench/apps/aproch_payments > "$purelib/aproch_payments.pth"; \
    env/bin/python -c 'import aproch_payments.hooks'
