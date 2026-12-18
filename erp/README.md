# Aproch ERPNext

The ERP Desk runs at [Aproch ERP](http://aproch-erp.localhost:8084/desk/aproch-operations). The booking website and its NGS QA connector run on the separate Aproch Frappe demo at port 8082.

This Compose project has its own Frappe and ERPNext v16.50.0 bench, MariaDB, Redis, and site volume. Its only custom ERP app is `aproch_payments`, recovered from commit `5a0593c` and packaged with Aproch’s existing assets. The restored site retains its booking, enquiry, and payment records. Its original database and backup were kept for recovery.

## Workspaces

- **Aproch Operations** gives operators the enquiry queue, bookings, pending payments, and refund records under their existing permissions.
- **Aproch Administration** gives System Managers access to native user, role, booking workflow, and system settings pages. The Desk workspaces sit on top of ERPNext's existing permission model.
- **Aproch Nutrition** is registered with no workflows or records.

## Restore and operate locally

Use a full Frappe backup with database, site configuration, public files and private files from the original Aproch site. Keep that backup in a private directory. In `erp/.env`, set `APROCH_ERP_DB_ROOT_PASSWORD` to a generated secret and keep it with the database volume.

```sh
docker compose -f erp/compose.yaml build backend
bash erp/restore.sh /path/to/private/backup
```

The restore script requires an empty target site and preserves the backup's encryption key with the restored database. Use `docker compose -f erp/compose.yaml up -d` to start an existing installation. The restored local environment suppresses outbound mail. The payment gateway is opt-in through `APROCH_ERP_PAYMENT_MODE`, and the workspace can be used without enabling checkout.
