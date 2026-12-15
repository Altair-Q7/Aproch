# Presenting the Aproch demo

This takes ten minutes and follows the brief's table from top to bottom. Each step says where to click and what to point out.

## Before you start

1. Run `make reset`. The demo data is dated relative to today, so today's queue, sessions and holds look fresh. `make passwords` prints the logins.
2. Open two browser windows side by side:
   - **Staff:** http://127.0.0.1:8080/desk, signed in as `founder@aproch.demo`.
   - **Client:** a private window at http://127.0.0.1:8080/.
3. Keep `admin@aproch.demo` and `safiyath@aproch.demo` for the privacy step.

Nothing leaves the machine. Every WhatsApp message and email the system would send appears in **Message log** instead.

## 0. The admin's home (30 seconds)

Open **Operations** in the sidebar and point out:
- the six numbered cards, one per part of the brief;
- the live counts: enquiries today, sessions this week, average rating, open follow-ups;
- the queue buttons: enquiries waiting, holds awaiting payment, follow-ups, safety alerts, payouts to approve.

Everything a new junior admin needs starts here.

## 1. Bulk clients (1 minute)

1. Open **Find a slot**. On the left is the queue, oldest first, with how long each person has waited.
2. Press **Demo: simulate a post burst**. Ten enquiries arrive as if from one Instagram post. Each one is acknowledged at once, and the queue keeps them in arrival order.
3. Open **Message log** and show the acknowledgements, one per enquiry, sent within seconds.

The brief asks that a founder can step in on busy days. Founders see the same queue and can work it too.

## 2. Availability, matching and holding (2 minutes)

1. Back on **Find a slot**, click the oldest therapy enquiry. The filters take that person's language and topic, and the grid shows who is free over the next three days.
2. Click a time and confirm. The slot is held for 30 minutes, the session opens in **Held**, and the payment link has already gone out (the **Messages** button shows it).
3. Go back: that time has disappeared for everyone. Two clients can never get the same slot, because the hold takes a database lock. The test suite proves it by sending six clients at one slot at once.
4. Unpaid holds expire by themselves. The queue button **Holds awaiting payment** on Operations lists the two live holds from the demo data, each showing the minutes it has left.

Availability belongs to each practitioner. Sign in as `safiyath@aproch.demo`, open **Practitioners → Safiyath T S**, and show **Weekly availability**: several windows per day, optional start and end dates, and time off. The admin never has to chase anyone.

## 3. Payment, confirmation and links (1.5 minutes)

Do this in the **client** window, because it shows the website too:

1. Open **Our Psychologists → Book a Session** on any card. That practitioner is preselected.
2. Choose a day and time, enter a first name, a `+91 00000 …` number and an `…@example.invalid` email, and tick the terms. Press **Hold this slot**.
3. The pay page counts down the hold. Press **Pay ₹… with UPI**, then **Approve payment** in the simulated UPI app.
4. The confirmation shows the private session link and the reminders that are now scheduled.

Then, in the **staff** window, open the new session and point out:
- **Confirmed** only after the payment was verified;
- a unique Meet room code, with a separate private link each for the client and the practitioner;
- the client appears by first name and last initial only, both here and on the practitioner's side (a website booking asks for a first name alone);
- the money section: fee, Aproch commission, TDS and what the practitioner is paid.

The same can be done from the staff side with **Demo → Client pays (demo)** on a held session.

## 4. Reminders (30 seconds)

On a confirmed session, press **Messages**. The 24 hour, 30 minute and 10 minute reminders are scheduled, and the scheduler sends each one at its time.

If a client has not joined 5 minutes after the start, the admin gets a notification and a **Client not joined** follow-up. The demo data has two from earlier sessions under **Follow-ups**.

## 5. Feedback and follow-up (1 minute)

1. Open **Feedback**. A feedback request goes out after every session; the link is in the Message log.
2. Find the rating of **2**. It created a **Low-rating call back** in **Follow-ups**, due within 24 hours and still open.
3. In **Message log**, filter by *Follow-up offer*: each one goes out 48 hours after a session.
4. A client ticked "interested in nutrition support". That became an enquiry with the source **Feedback form**, near the top of the queue.

## 6. Safety and privacy (1.5 minutes)

**Safety**
1. In the client window, open **Contact** and send a message that mentions wanting to die.
2. Within seconds a red pop-up appears in the founder's window. It names the sender by first name and offers **Open the alert**.
3. The alert has the excerpt, the matched words and a place to record what the founder did. An urgent message to all founders is in the Message log, and a **Safety check-in** follow-up has been created.
4. Open the older alert from last week to show a handled one: called within 6 minutes, Tele-MANAS shared, session booked.

**Privacy**
- As `admin@aproch.demo`, open **Clients**. Shared screens show "Aditi M." only. The admin sees contact details but not the last name, and has no export, print or share. When an admin leaves, the client data stays behind.
- As the founder, the same client shows the last name.
- As `safiyath@aproch.demo`, **Sessions** lists only her own sessions, and the sidebar shows only what she needs.

## 7. Financials (1 minute)

1. Open **Payout runs**. The week before last was approved by a founder. Last week's run is waiting.
2. Open last week's run: one line per practitioner with sessions, fees, refunds, commission, TDS and net pay. Press **Submit** to approve it; its sessions are then marked as paid out. The print icon gives the payout sheet.
3. A new run is created automatically every Friday at 10:00 for Monday to Sunday.
4. Refunds follow policy. On a confirmed session, **Actions → Cancel and refund** (founders only) shows the amount before anything happens: full refund 24 hours or more ahead, half inside 24 hours, nothing after the start. The policy is a sample in **Settings**, for the founders to confirm.

## 8. Reporting (30 seconds)

**Weekly numbers** compares this week with the week before:
- enquiries by source, with a chart;
- bookings and the typical time from first message to booking (the brief's 30 minute target);
- sessions held, no-shows and average rating;
- repeat clients and nutrition interest.

## 9. Nutrition (1 minute)

1. In the client window, the **Book a Session** page offers the **Nutrition consultation (₹400)** and the **1-month package (₹3,499)**. Paying for the package books Day 1 and starts the plan.
2. In the staff window, open **Nutrition plans** and pick the one 12 days in. Show the milestones, generated from the brief's schedule: plan on day 2, check-ins, day 8 progress check, logging, day 15 review, weekly check-ins and the final review. Each one has a date and a status, and the reviews are booked as real sessions with the dietitian.
3. **Food logs** shows what the client recorded, with the dietitian's comments.

Interest comes from the feedback form (step 5) and from practitioner referrals, which is an enquiry source.

## If someone asks

**What would production need?**
- the WhatsApp Business API in place of the Message log;
- Google Meet links through Google Calendar;
- Razorpay live keys;
- a hosted server;
- the founders' confirmed refund policy;
- each practitioner entering their real hours.

**How does it handle 25 a day with bursts?** Every enquiry is acknowledged as it arrives, and the queue is ordered by arrival. Slots are held before they are promised, so the work is a single queue rather than juggling.

**Can it be audited?** Every record keeps its history. Every message sent is in the Message log, and every payment, refund and payout approval records who did it and when.
