# Client demo scripts

Start in the Aproch project folder. The scripts use the `APROCH_PORT` in `.env`, so the client demo can run beside the existing ERPNext service.

For the meeting, use the single kickoff command:

```bash
./demo/start.sh
```

It checks the website and prints the customer-side presentation steps. You do not need to log in for the main demo. Every staff browser account uses password `admin` if you decide to show the Desk.

The smaller steps are available separately with `./demo/00-ready.sh` and `./demo/01-double-booking.sh`.

`00-ready.sh` checks the local website and public booking API.

`01-double-booking.sh` creates a fictional client booking, approves the local simulated UPI payment, confirms that the time vanishes from public availability, then tries the same time as a second fictional client. It expects the server to reject the second booking with HTTP 409. It does not reset the site or touch real client data. The sample phone numbers use the reserved `+91 00000` prefix and the email addresses end in `example.invalid`.

## Customer-side walkthrough

1. Open the website's `/book` page in two Brave windows. These are Client A and Client B.
2. In both windows, choose Therapy, English, the same date, and the same practitioner time. Have both reach the contact details step before Client A submits.
3. In Client A, enter fictional contact details, tick consent, and select **Hold this slot**.
4. On the pay page, select **Pay with UPI**, then **Approve payment**. Show the confirmation, private session link, and reminder schedule.
5. In Client B, fill different fictional details and submit the saved time. The page should show **Sorry, that time was just taken. Please pick another slot.**
6. Select **Change time** in Client B. The availability refreshes without the occupied slot. Choose another time to show how the customer can continue.

Say: “Client A booked this time and completed payment. When Client B tries to take that same time, we explain it has just been taken and let them choose another.”

Keep the website and the customer actions on screen. The Desk login is only for an optional follow-up if the client asks what staff see.

## Optional staff view

The main staff account is `admin@demo.in` / `admin`. The Founder account is `founder@aproch.demo` / `admin`. The Practitioner account is `safiyath@aproch.demo` / `admin`. `Administrator` also uses password `admin`.

In Desk, show **Operations** for enquiries, **Message Log** for reminders, **Payout Runs** for fees and deductions, or **Nutrition Plans** for the ₹3,499 package. The seeded **Safety Alerts** page has a fictional example for the Founder account.

The website and Desk URLs are printed by `./demo/start.sh`. It uses the port in `.env`. Set `APROCH_BASE_URL` when the demo is running on another local address.
