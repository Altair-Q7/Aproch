# Presenting Aproch from the customer side

Keep the demo focused on the customer experience and the double-booking problem. It takes about five minutes. No staff login is needed for the main walkthrough.

## Get ready

1. In the Aproch project folder, run `./demo/start.sh`. It checks the website and prints the booking URL.
2. Open that `/book` URL in two Brave windows. Treat one as Client A and the other as Client B.
3. Use the demo details below. UPI and message delivery are simulated.

| Customer | First name | WhatsApp number | Email |
| --- | --- | --- | --- |
| A | Asha | `+91 00000 80101` | `asha-demo@example.invalid` |
| B | Maya | `+91 00000 80102` | `maya-demo@example.invalid` |

## Show one customer journey

1. In both windows, choose **Therapy** and **English**. Pick the same psychologist and available time at least 24 hours away so the receipt shows all three reminders. Click **Continue** in both tabs and leave them at the contact details step.
2. Enter Asha’s demo details in Client A. Tick consent and click **Hold this slot**.
3. On the payment page, click **Pay with UPI**, then **Approve payment** in the simulator.
4. Show Client A’s booking confirmation, private session link, and reminder schedule.
5. Switch to Client B. Enter Maya’s demo details and click **Hold this slot** for the already selected time.
6. Show the message **“Sorry, that time was just taken. Please pick another slot.”** Click **Change time**. The available times refresh without the occupied slot, and the customer can choose another.

Say: “Two customers selected this time. Client A completed the booking first. When Client B tries it, we explain it has just been taken and help them choose another time.”

## Other customer-side screens

- Start at the home page, open **Our Psychologists**, and show a profile before booking.
- Open **Food & Nutrition → Book a consultation** to show both booking choices, the ₹400 consultation and ₹3,499 monthly plan.
- Point to the privacy, refund, and crisis-help links in the website footer if the client asks.

## If they ask what staff see

Open the Desk URL printed by `./demo/start.sh` and sign in as `admin@demo.in` with password `admin`. Search **Sessions** for Client A’s booking. The Founder and Practitioner accounts also use password `admin`.

The separate `./demo/01-double-booking.sh` command is a scripted fallback. It demonstrates the same conflict in the terminal if the browser flow needs a backup.
