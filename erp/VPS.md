# Host Aproch on a VPS

Aproch ERPNext and the original Next.js site run as separate services. NGS ERP has its own Compose project, database and volumes. The original website submits therapy booking requests to Aproch ERP as open enquiries. The team confirms the requested slot and payment details on WhatsApp.

## Set up a private preview

Run `bash erp/bootstrap.sh` from the Aproch project to create a fresh site with the booking and payments schema. The bootstrap keeps existing sites and generates the Administrator password in `erp/.local/administrator-password` for a new site. Follow the NGS installation guide for the separate NGS site. Start both ERP services on their loopback ports to test them through SSH before adding public hostnames.

## Configure the original website

Create a dedicated Frappe Website User for this site integration. Set `aproch_website_booking_user` on the Aproch ERP site to that user. Generate the API key and secret, then set these values in the private `erp/.website.env` file.

```dotenv
APROCH_WEB_ORIGIN=https://aproch.example.com
APROCH_ERP_API_TOKEN=api_key:api_secret
```

Set `APROCH_WEB_ORIGIN` to the same public origin in `erp/.env` so the Next.js build uses it for metadata. The website Compose file points to the ERP frontend over Docker. For a website hosted elsewhere, run it with the same server-only token and set `APROCH_ERP_URL` to an HTTPS endpoint that permits the booking submission.

```sh
docker compose -f erp/compose.yaml -f erp/compose.ngs-control.yaml -f erp/compose.website.yaml up -d --build
```

Use the NGS control overlay when the private peer network is present. For a standalone Aproch deployment omit that overlay.

## Route traffic

For a VPS preview, add new DNS records under a domain you control. Give Aproch ERP and NGS ERP separate hostnames and leave `aprochhere.com` and `www.aprochhere.com` on their existing host. A separate website preview is optional.

Terminate HTTPS at the reverse proxy. Route the Aproch staff ERP hostname to `127.0.0.1:8084`, the NGS staff ERP hostname to `127.0.0.1:8083`, and the optional preview hostname to `127.0.0.1:3001`. Forward the original Host and protocol headers and support WebSocket upgrades for the ERP sites. Configure each Frappe site's `host_name` to its HTTPS address.

Create fresh staff passwords and service-account tokens for the VPS. If restoring an existing site, transfer its Frappe backup and encryption settings privately. Keep the two installs on separate Compose projects and database volumes.

With all services on the same host, keep the policy and booking integration API endpoints private to the Docker networks. The web request handler serves the same-origin browser endpoint `/api/booking-requests` and uses its own server credentials. Never put an ERP token in a `NEXT_PUBLIC_` variable.

Verify a fictional therapy request returns a reference and appears in **Aproch Operations → Open enquiries**. Confirm the same request ID yields one record. The original site treats the request as pending confirmation and does not take a payment. The ERP payments module can be used independently.
