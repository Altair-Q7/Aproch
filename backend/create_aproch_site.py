"""Provision the independent Aproch tenant on the local ERPNext Docker bench."""

import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

SITE = "aproch.localhost"
BENCH = "erpnext-backend-1"
DATABASE = "erpnext-db-1"
PROXY = "aproch-erpnext-frontend"
IMAGE = "frappe/erpnext:v16.50.0"
PORT = 8081
ADMIN_FILE = Path(__file__).with_name(".aproch-admin.local")

INSTALL_SITE = """
import json
import os
import sys
import frappe
from frappe.installer import _new_site

config = json.load(sys.stdin)
os.chdir("sites")
site = config["site"]
frappe.init(site, new_site=True)
_new_site(
    db_name="aproch_erp",
    site=site,
    db_type="mariadb",
    db_host="db",
    db_root_username="root",
    db_root_password=config["db_root_password"],
    admin_password=config["admin_password"],
    mariadb_user_host_login_scope="%",
    install_apps=["erpnext"],
)
frappe.destroy()
"""


def docker(*args, **kwargs):
    return subprocess.run(["docker", *args], check=True, **kwargs)


def admin_password():
    if ADMIN_FILE.exists():
        if ADMIN_FILE.stat().st_mode & 0o077:
            raise RuntimeError("Restrict the Aproch administrator file to mode 0600.")
        return ADMIN_FILE.read_text().strip()
    password = secrets.token_urlsafe(27)
    descriptor = os.open(ADMIN_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as handle:
        handle.write(password + "\n")
    return password


def create_site():
    existing = subprocess.run(
        ["docker", "exec", BENCH, "test", "-f", f"sites/{SITE}/site_config.json"],
        check=False,
    )
    if existing.returncode == 0:
        output = docker("exec", BENCH, "bench", "--site", SITE, "list-apps", capture_output=True, text=True)
        if not any(line.split()[:1] == ["erpnext"] for line in output.stdout.splitlines()):
            raise RuntimeError("An incomplete Aproch site already exists. Review the initial installer output.")
        if not ADMIN_FILE.exists():
            raise RuntimeError("The Aproch site exists. Recover its original local administrator file.")
        print(f"Using installed tenant {SITE}.", flush=True)
        return
    root = docker(
        "exec", DATABASE, "sh", "-ec",
        'test -n "${MARIADB_ROOT_PASSWORD:-${MYSQL_ROOT_PASSWORD:-}}" && '
        'printf "%s" "${MARIADB_ROOT_PASSWORD:-${MYSQL_ROOT_PASSWORD:-}}"',
        capture_output=True, text=True,
    ).stdout
    config = {"site": SITE, "admin_password": admin_password(), "db_root_password": root}
    docker("exec", "-i", BENCH, "env/bin/python", "-c", INSTALL_SITE, input=json.dumps(config), text=True)


def start_proxy(backend="backend:8000", asset_mounts=()):
    exists = subprocess.run(
        ["docker", "container", "inspect", PROXY],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    ).returncode == 0
    if exists:
        docker("start", PROXY)
        return
    docker(
        "run", "-d", "--name", PROXY, "--restart", "unless-stopped",
        "--network", "erpnext_default", "-p", f"127.0.0.1:{PORT}:8080",
        "-v", "erpnext_sites:/home/frappe/frappe-bench/sites:ro",
        *asset_mounts,
        "-e", f"BACKEND={backend}", "-e", "SOCKETIO=websocket:9000",
        "-e", f"FRAPPE_SITE_NAME_HEADER={SITE}", "-e", "CLIENT_MAX_BODY_SIZE=10m",
        "-e", "PROXY_READ_TIMEOUT=120", "--entrypoint", "/usr/local/bin/nginx-entrypoint.sh",
        IMAGE,
    )


if __name__ == "__main__":
    if sys.argv[1:] == ["--proxy-only"]:
        start_proxy()
    else:
        create_site()
        start_proxy()
