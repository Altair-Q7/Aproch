"""Run the payments app on a backend dedicated to the Aproch tenant."""

from pathlib import Path

from create_aproch_site import IMAGE, PROXY, SITE, docker, start_proxy

SERVER = "aproch-erpnext-backend"
APP = Path(__file__).resolve().with_name("frappe_app")
ENV_FILE = Path(__file__).with_name(".aproch-payments.local")
SITES = "/home/frappe/frappe-bench/sites"

INSTALL = """
import os
from pathlib import Path
import frappe
from frappe.installer import install_app

os.chdir("sites")
site = "aproch.localhost"
app = "aproch_payments"
path = Path(site) / "apps.txt"
apps = path.read_text().splitlines() if path.exists() else []
if app not in apps:
    path.write_text("\\n".join([*apps, app]) + "\\n")

frappe.init(site)
frappe.connect()
frappe.set_user("Administrator")
try:
    if app not in frappe.get_installed_apps():
        install_app(app)
    else:
        from aproch_payments.setup import configure
        configure()
    frappe.db.commit()
    frappe.clear_cache()
finally:
    frappe.destroy()
"""


def has_container(name):
    return bool(docker("ps", "-a", "--filter", f"name=^{name}$", "--format", "{{.Names}}",
                       capture_output=True, text=True).stdout.strip())


def deploy():
    env = ["-e", "APROCH_PAYMENT_MODE=simulator"]
    if ENV_FILE.exists():
        if ENV_FILE.stat().st_mode & 0o077:
            raise RuntimeError("Restrict the gateway settings file to mode 0600.")
        env = ["--env-file", str(ENV_FILE)]

    if has_container(SERVER):
        docker("rm", "-f", SERVER)
    docker(
        "run", "-d", "--name", SERVER, "--restart", "unless-stopped",
        "--network", "erpnext_default", "-v", f"erpnext_sites:{SITES}",
        "--mount", f"type=bind,source={APP},target=/opt/aproch-frappe,readonly",
        "-e", "PYTHONPATH=/opt/aproch-frappe", *env,
        "--entrypoint", "/usr/local/bin/start.sh", IMAGE,
    )
    docker("exec", SERVER, "env/bin/python", "-c", INSTALL)

    if has_container(PROXY):
        docker("rm", "-f", PROXY)
    assets = APP / "aproch_payments" / "public"
    brand = APP.parent.parent / "aprochhere-com" / "app" / "public"
    start_proxy(f"{SERVER}:8000", asset_mounts=(
        "--mount", f"type=bind,source={assets},target=/home/frappe/frappe-bench/assets/aproch_payments,readonly",
        "--mount", f"type=bind,source={brand},target=/home/frappe/frappe-bench/assets/aproch_brand,readonly",
    ))


if __name__ == "__main__":
    deploy()
