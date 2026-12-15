# Aproch Operations

The [Aproch Operations workspace](http://aproch.localhost:8081/desk/aproch-operations) runs in its own ERPNext site and database. It has queues for open enquiries, payments to verify, and confirmed demo bookings. The [website](http://127.0.0.1:4174/book/) connects through a dedicated API user that can create booking and enquiry records.

Sign in as `operations@aproch.example.invalid` using the password saved in `backend/.aproch-operator.local`. The operator can work in the Aproch queues and verify demo payments without administrator permissions. Keep the password file local. The separate `backend/.aproch-admin.local` file is for administering this demo tenant.

The presentation account is `admin@demo.in`. Its password is set with `python3 backend/set_aproch_demo_login.py`, which prompts for it and checks that the demo proxy is bound to loopback. Use this account with synthetic data in the local demo.

## Run

```bash
cd /home/altair/Altair/Projects/Aproch
python3 backend/create_aproch_site.py
python3 backend/provision_erpnext.py --isolated
python3 backend/deploy_aproch_payments.py
npm --prefix aprochhere-com/app run build
APROCH_UPI_ENABLED=1 node --env-file=backend/.env.aproch.local backend/server.js
```

1. Open [Book a session](http://127.0.0.1:4174/book/) and select a slot. Enter synthetic details and click **Hold slot**.
2. Click **Pay with UPI** and **Simulate successful UPI payment**. The website and ERPNext should show **UPI Confirmed** for the same booking.
3. In Desk, open **UPI payment record** on that booking or use the **UPI payments and refunds** queue. A System Manager or Aproch Refund Manager can choose **Refund full amount** and record a reason. The standard operator account can view the result. The client can use **Check payment status** to see the refund reference.

To populate a fresh local demo with fictional enquiries, bookings, and simulated payment and refund records, run:

```bash
docker exec aproch-erpnext-backend bench --site aproch.localhost execute aproch_payments.demo_data.seed
```

The seeder only runs on the Aproch payment simulator. Re-running it skips records that are already present.

The isolated site uses the existing local Frappe bench, database service and queues. Its own web proxy binds to loopback port 8081. Port 8080 continues to serve the original ERPNext site. The provisioning commands can be rerun to start the new proxy and apply schema updates.

## Razorpay Test Mode

Without a settings file, the payments app uses its local simulator. To use hosted checkout, copy `aproch-payments.env.example` to `backend/.aproch-payments.local` with mode 0600, set your Razorpay Test Mode key ID and secret, and rerun `python3 backend/deploy_aproch_payments.py`. Use a Test Mode account with UPI enabled and automatic capture. Configure its webhook signing secret and these events on your HTTPS staging site.

- `payment.captured`
- `refund.created`, `refund.processed`, `refund.failed`

Webhook path on the Frappe site is `/api/method/aproch_payments.api.razorpay_webhook`. The local site runs on loopback. Hosted webhook delivery requires an approved, reachable staging URL. Checkout confirmation and the receipt's status check can also verify the payment with Razorpay.

The custom Frappe records track test payments and full refunds without posting to the accounting ledger. Slot holds are stored in Frappe and released after expiry or a processed full refund. A capture received after an expired hold goes to staff review. Current availability uses sample practitioner times. The deployment rejects live Razorpay keys.
