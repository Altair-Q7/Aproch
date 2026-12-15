"""Set the presentation login on the isolated Aproch demo."""

from getpass import getpass
import subprocess
import sys

from create_aproch_site import PROXY, SITE
from deploy_aproch_payments import SERVER

SET_LOGIN = """
import sys
import frappe
from frappe.utils.password import check_password, update_password

site, email = sys.argv[1:]
password = sys.stdin.read()
if not password:
    raise SystemExit("A demo password is required.")

frappe.init(site)
frappe.connect()
frappe.set_user("Administrator")
try:
    if frappe.db.exists("User", email):
        user = frappe.get_doc("User", email)
        user.enabled = 1
        user.user_type = "System User"
        user.default_workspace = "Aproch Operations"
        user.desk_theme = "Light"
        user.append_roles("System Manager", "Aproch Operator")
        user.save()
    else:
        user = frappe.get_doc({
            "doctype": "User", "email": email, "first_name": "Aproch Demo",
            "last_name": "Admin", "user_type": "System User", "send_welcome_email": 0,
            "default_workspace": "Aproch Operations", "desk_theme": "Light",
            "roles": [{"role": "System Manager"}, {"role": "Aproch Operator"}],
        }).insert()
    try:
        check_password(email, password)
    except frappe.AuthenticationError:
        update_password(email, password, logout_all_sessions=True)
    frappe.db.commit()
    print(f"Demo login configured for {email}.")
finally:
    frappe.destroy()
"""

if __name__ == "__main__":
    bindings = subprocess.check_output(["docker", "port", PROXY, "8080/tcp"], text=True)
    if bindings.strip() != "127.0.0.1:8081":
        raise SystemExit("The demo account requires the isolated loopback proxy.")
    if sys.stdin.isatty():
        password = getpass("Aproch local demo password: ")
    else:
        password = sys.stdin.read().rstrip("\n")
    if not password:
        raise SystemExit("Enter the password for the local demo account.")
    subprocess.run([
        "docker", "exec", "-i", "-w", "/home/frappe/frappe-bench/sites", SERVER,
        "/home/frappe/frappe-bench/env/bin/python", "-c", SET_LOGIN, SITE, "admin@demo.in",
    ], input=password, text=True, check=True)
