# Aproch

A working demo of the booking and operations system described in
[the founders' brief](Docs/Aproch:%20Requirements%20for%20the%20Systems%20Team.pdf). It includes:

- the public Aproch website
- online booking with a simulated UPI payment
- the admin's daily screens
- reminders, feedback and safety alerts
- the Friday payout and the 30-day nutrition plan

It is a custom app on the Frappe framework, with no ERPNext.

To present it, follow [Docs/DEMO_GUIDE.md](Docs/DEMO_GUIDE.md), a ten-minute walkthrough in the order of the brief.

## Run it

You need Docker with the compose plugin, `make` and `python3`. Then:

```sh
make demo
```

The first run builds the image, which takes about ten minutes. It then creates the site, fills it with demo data and prints this:

```
Website:  http://127.0.0.1:8080/
Desk:     http://127.0.0.1:8080/desk/aproch-operations
Logins (password: admin)
  founder@aproch.demo    Founder: everything, full client names, refunds, payouts
  admin@demo.in          Admin: daily queues, masked client names, no exports
  safiyath@aproch.demo   Practitioner: own sessions and availability only
  Administrator         Frappe system owner
```

The password is `admin` for every browser login, including `Administrator`. The database password stays generated in `.env`, which is ignored by git. Everything listens on 127.0.0.1 only.

| Command | What it does |
| --- | --- |
| `make demo` | Build, start, create the site, seed it, print the logins |
| `./demo/start.sh` | Check the website and print the customer-side demo steps |
| `make reset` | Recreate the local demo site and seed it again |
| `make passwords` | Print the demo login again |
| `make test` | Run the test suite on a separate test site |
| `make restart` | Pick up Python changes in `apps/aproch` |
| `make logs` / `make shell` / `make down` | Follow logs, open a shell in the backend, stop everything |

## What is real and what is simulated

The following are real:
- the availability rules
- holds and their expiry
- the protection against double booking (a database lock, tested with parallel clients)
- payment state
- refunds by policy
- commission, TDS and payouts
- roles and field-level privacy
- the safety scan
- the scheduler that sends reminders and creates the Friday payout

The following are simulated:
- **WhatsApp and email.** Every message the system would send is written to the **Message Log** with its recipient, text and send time, and nothing leaves the machine.
- **Google Meet.** Each session gets a unique room code and private join links. The join page records who joined, and in production it would open the Meet room.
- **UPI.** The pay page shows a simulated UPI app. To use Razorpay Test Mode, add these to `.env` and run `docker compose up -d`:
  ```
  APROCH_PAYMENT_MODE=razorpay-test
  RAZORPAY_KEY_ID=rzp_test_...
  RAZORPAY_KEY_SECRET=...
  ```
  Live keys are refused.

The demo data:
- **Practitioners.** Names, titles, qualifications, fees and photos are the ones on the website. Their languages, topics and weekly hours are sample values.
- **Clients.** All clients are fictional. Their emails end in `example.invalid` and their phone numbers start `+91 00000`, so nothing can reach a real person.
- **Refund policy.** It is a sample (full refund 24 hours or more ahead, half inside 24 hours, nothing after the start) and can be changed in Aproch Settings.

## Where things are

```
apps/aproch/aproch/
  practice/      practitioners, languages, topics, weekly availability, free_slots()
  bookings/      clients, enquiries, sessions, holds, the Find a slot page, the scheduler job
  payments/      payments, the UPI simulator / Razorpay gateway, refunds
  care/          message log, reminders, feedback, follow-ups, safety alerts
  finance/       commission and TDS, the Friday payout run, the Weekly Numbers report
  nutrition/     the 30-day plan and food logs
  aproch_setup/  settings, roles, the Operations workspace, demo data
  api/           what the website calls (public.py) and Desk buttons (desk.py)
  www/           the website pages, served by Frappe
  public/site/   the website's styles, scripts, images and fonts
  tests/         one test per promise in the brief
docker/          image, first-run script, nginx template
```

The earlier prototype (`backend/`, and the website capture in `aprochhere-com/`) was replaced by this app. It is still in git history at commit `5a0593c`.
