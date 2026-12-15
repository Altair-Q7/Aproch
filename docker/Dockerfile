# Frappe framework plus the Aproch app. No ERPNext.
ARG FRAPPE_BRANCH=version-16

FROM frappe/build:${FRAPPE_BRANCH} AS builder
ARG FRAPPE_BRANCH
USER frappe
RUN bench init --frappe-branch=${FRAPPE_BRANCH} --no-procfile --no-backups \
      --skip-redis-config-generation /home/frappe/frappe-bench \
 && cd /home/frappe/frappe-bench \
 && echo "{}" > sites/common_site_config.json \
 && find apps -mindepth 1 -path "*/.git" | xargs rm -fr

WORKDIR /home/frappe/frappe-bench
COPY --chown=frappe:frappe apps/aproch apps/aproch
RUN if env/bin/python -m pip --version >/dev/null 2>&1; then \
      env/bin/python -m pip install --no-cache-dir -e apps/aproch; \
    else \
      uv pip install --python env/bin/python -e apps/aproch; \
    fi \
 && printf 'frappe\naproch\n' > sites/apps.txt \
 && bench build --app aproch

FROM frappe/base:${FRAPPE_BRANCH}
USER frappe
COPY --from=builder --chown=frappe:frappe /home/frappe/frappe-bench /home/frappe/frappe-bench
WORKDIR /home/frappe/frappe-bench
VOLUME ["/home/frappe/frappe-bench/sites", "/home/frappe/frappe-bench/sites/assets", "/home/frappe/frappe-bench/logs"]
CMD ["/home/frappe/frappe-bench/env/bin/gunicorn", "--chdir=/home/frappe/frappe-bench/sites", \
     "--bind=0.0.0.0:8000", "--threads=4", "--workers=2", "--worker-class=gthread", \
     "--worker-tmp-dir=/dev/shm", "--timeout=120", "frappe.app:application"]
