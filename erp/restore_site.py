"""Restore a Frappe backup into an empty Aproch ERP site."""

import json
import os
import secrets
import sys
from pathlib import Path

import frappe
from frappe.installer import _new_site, extract_files, is_downgrade, is_partial, validate_database_sql


SITE = "aproch.localhost"
RECOVERY = Path("/recovery")


def get_backup(suffix):
    matches = sorted(RECOVERY.glob(f"*{suffix}"))
    if len(matches) != 1:
        raise SystemExit(f"Expected one backup file ending in {suffix}.")
    return matches[0]


def main():
    site_dir = Path(SITE)
    config_path = site_dir / "site_config.json"
    if config_path.exists():
        raise SystemExit("The Aproch ERP site already exists. Restore requires an empty site.")
    original = json.loads(get_backup("-site_config_backup.json").read_text())
    database = get_backup("-database.sql.gz")
    public_files = get_backup("_localhost-files.tgz")
    private_files = get_backup("-private-files.tgz")
    admin_db_password = sys.stdin.readline().strip()
    if not admin_db_password:
        raise SystemExit("The Aproch database root password is required.")

    site_dir.mkdir(exist_ok=True)
    database_name = f"aproch_erp_{secrets.token_hex(5)}"
    config = {
        "db_name": database_name,
        "db_user": database_name,
        "db_password": secrets.token_hex(24),
        "db_type": "mariadb",
        "host_name": os.environ["APROCH_ERP_ORIGIN"],
        "mute_emails": 1,
    }
    if original.get("encryption_key"):
        config["encryption_key"] = original["encryption_key"]

    with config_path.open("x") as stream:
        json.dump(config, stream, indent=2)
    config_path.chmod(0o600)

    frappe.init(site=SITE)
    try:
        if is_partial(str(database)) or is_downgrade(str(database)):
            raise SystemExit("Restore requires a full backup from a compatible Frappe version.")
        validate_database_sql(str(database))
        _new_site(
            db_name=database_name,
            site=SITE,
            source_sql=str(database),
            db_root_username="root",
            db_root_password=admin_db_password,
            db_type="mariadb",
            mariadb_user_host_login_scope="%",
            force=True,
        )
        for archive in (public_files, private_files):
            extract_files(SITE, str(archive))
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
