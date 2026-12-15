"""Demo data that reads like a real week at Aproch.

Practitioners, titles, qualifications and fees come from the Aproch website.
Their languages, topics and weekly windows are SAMPLE values for the demo.
Every client is fictional: reserved example.invalid emails and +91 00000 phone
numbers mean nothing here can reach a real person.
"""

import random
from datetime import timedelta

import frappe
from frappe.utils import get_datetime, getdate, now_datetime

from aproch.bookings import holding, lifecycle
from aproch.finance.payout import apply_session_money, create_weekly_payout
from aproch.nutrition.plan import milestones, schedule_messages
from aproch.payments import checkout
from aproch.practice.availability import free_slots, practitioners_for, window_starts
from aproch.utils import when

SAMPLE_NOTE = ("Profile, qualification and fee are from aprochhere.com. Languages, topics and the "
               "weekly windows are sample values for this demo.")
IMG = "/assets/aproch/site/images"

# name, slug, title, qualification, experience, fee, photo, languages, topics, windows
# windows: (weekday, start, end)
PRACTITIONERS = [
    ("Safiyath T S", "safiyath-t-s", "Consultant Psychologist", "M.Sc. Applied Psychology",
     "530+ hours of therapy", 799, "psychologists/safiyath-t-s.webp",
     ["English", "Malayalam"], ["General wellbeing", "Anxiety or stress", "Studies or work", "Low mood"],
     [("Monday", "10:00", "13:00"), ("Monday", "17:00", "20:00"), ("Wednesday", "10:00", "13:00"),
      ("Friday", "15:00", "20:00"), ("Saturday", "10:00", "14:00")]),
    ("Swathija Das K V", "swathija-das-kv", "Consultant Psychologist", "M.Sc. Psychology",
     "1000+ hours of therapy", 999, "psychologists/swathija-das-kv.webp",
     ["English", "Malayalam", "Tamil"], ["Relationships", "Anxiety or stress", "Low mood"],
     [("Tuesday", "09:00", "13:00"), ("Thursday", "14:00", "20:00"), ("Saturday", "16:00", "20:00")]),
    ("Parvathi R", "parvathi-r", "Consultant Psychologist & Certified Clinical Hypnotherapist",
     "MA Psychology", "480+ hours of therapy", 799, "psychologists/parvathi-r.webp",
     ["English", "Malayalam"], ["Sleep", "Anxiety or stress", "General wellbeing"],
     [("Monday", "18:00", "21:00"), ("Tuesday", "18:00", "21:00"), ("Thursday", "18:00", "21:00"),
      ("Sunday", "10:00", "13:00")]),
    ("Gopika Muraleedhran", "gopika-muraleedhran", "Consultant Psychologist", "M.Sc. Psychology",
     "520+ hours of therapy", 799, "psychologists/gopika-muraleedhran.webp",
     ["English", "Malayalam", "Hindi"], ["Studies or work", "General wellbeing", "Relationships"],
     [("Wednesday", "14:00", "19:00"), ("Friday", "10:00", "13:00"), ("Sunday", "15:00", "19:00")]),
    ("Nidhuna Narayanan", "nidhuna-narayanan", "Consultant Psychologist", "M.Sc. Psychology",
     "560+ hours of therapy", 799, "psychologists/nidhuna-narayanan.webp",
     ["English", "Malayalam"], ["Low mood", "Relationships", "General wellbeing"],
     [("Monday", "09:00", "12:00"), ("Tuesday", "14:00", "18:00"), ("Thursday", "09:00", "12:00"),
      ("Saturday", "09:00", "12:00")]),
    ("Sagar M", "sagar-m", "Psychologist", "M.Sc. Clinical Psychology",
     "430+ hours of therapy", 799, "psychologists/sagar-m.jpg",
     ["English", "Kannada", "Hindi"], ["Anxiety or stress", "Studies or work", "Sleep"],
     [("Monday", "14:00", "18:00"), ("Wednesday", "17:00", "21:00"), ("Friday", "17:00", "21:00")]),
    ("Madhav Chaturvedi", "madhav-chaturvedi", "Consultant Psychologist", "MSc Counselling Psychology",
     "450+ hours of therapy", 749, "psychologists/madhav-chaturvedi.jpg",
     ["English", "Hindi"], ["Relationships", "General wellbeing", "Low mood"],
     [("Tuesday", "10:00", "14:00"), ("Thursday", "16:00", "20:00"), ("Saturday", "11:00", "15:00")]),
    ("Ranjeeta Shantappa R. Patil", "ranjeeta-patil", "Consultant Psychologist", "M.Sc. Clinical Psychology",
     "510+ hours of therapy", 799, "psychologists/ranjeeta-patil.jpg",
     ["English", "Kannada", "Hindi"], ["Anxiety or stress", "Low mood", "Sleep"],
     [("Monday", "11:00", "15:00"), ("Wednesday", "09:00", "13:00"), ("Friday", "09:00", "12:00")]),
    ("Theertha", "theertha", "Psychologist", "M.Sc. Clinical & Counselling Psychology",
     "490+ hours of therapy", 799, "psychologists/theertha.jpg",
     ["English", "Malayalam", "Tamil"], ["Studies or work", "Anxiety or stress", "General wellbeing"],
     [("Tuesday", "16:00", "20:00"), ("Wednesday", "16:00", "20:00"), ("Sunday", "10:00", "14:00")]),
    ("Prathyusha K V", "prathyusha-k-v", "Dietitian", "",
     "", 400, "nutritionists/prathyusha-k-v.webp",
     ["English", "Malayalam", "Telugu"], ["Food and nutrition", "Weight and energy"],
     [("Monday", "10:00", "13:00"), ("Tuesday", "17:00", "20:00"), ("Wednesday", "10:00", "13:00"),
      ("Thursday", "17:00", "20:00"), ("Saturday", "10:00", "13:00")]),
]


def ensure_practitioners():
    for (name, slug, title, qualification, experience, fee, photo, languages, topics,
         windows) in PRACTITIONERS:
        if frappe.db.exists("Practitioner", name):
            continue
        frappe.get_doc({
            "doctype": "Practitioner", "practitioner_name": name, "slug": slug,
            "practitioner_type": "Dietitian" if title == "Dietitian" else "Psychologist",
            "job_title": title, "qualification": qualification, "experience": experience,
            "fee": fee, "photo": f"{IMG}/{photo}", "active": 1,
            "session_minutes": 45 if title == "Dietitian" else 50,
            "session_mode": "Google Meet" if title == "Dietitian" else "Video or audio",
            "languages": [{"language": lang} for lang in languages],
            "topics": [{"topic": topic} for topic in topics],
            "availability": [{"weekday": d, "start_time": s, "end_time": e} for d, s, e in windows],
            "notes": SAMPLE_NOTE,
        }).insert(ignore_permissions=True)


# ---------------------------------------------------------------- fictional people
# first, last, language, source
CLIENTS = [
    ("Aditi", "Menon", "Malayalam", "Instagram"), ("Rohan", "Prakash", "English", "Website"),
    ("Sneha", "Kannan", "Tamil", "Campus referral"), ("Ishaan", "Joseph", "English", "WhatsApp"),
    ("Nandita", "Pillai", "Malayalam", "Practitioner referral"), ("Kiran", "Bala", "Kannada", "Website"),
    ("Leena", "D'Souza", "English", "Instagram"), ("Farah", "Nair", "Malayalam", "WhatsApp"),
    ("Dev", "Suresh", "Tamil", "Instagram"), ("Tara", "Thomas", "English", "Campus referral"),
    ("Kabir", "Iyer", "Hindi", "WhatsApp"), ("Megha", "Reddy", "Telugu", "Website"),
    ("Vivaan", "Bhat", "Kannada", "Website"), ("Sana", "Kurup", "Malayalam", "Instagram"),
    ("Arjun", "Varma", "English", "Campus referral"), ("Diya", "Raman", "Tamil", "WhatsApp"),
    ("Neel", "Shetty", "Kannada", "Instagram"), ("Anika", "George", "English", "Website"),
    ("Pranav", "Nambiar", "Malayalam", "WhatsApp"), ("Ritika", "Sharma", "Hindi", "Instagram"),
    ("Joel", "Mathew", "Malayalam", "Campus referral"), ("Lakshmi", "Krishnan", "Tamil", "Website"),
    ("Yash", "Gowda", "Kannada", "WhatsApp"), ("Meera", "Unni", "Malayalam", "Instagram"),
    ("Aarav", "Hegde", "English", "Website"), ("Zoya", "Khan", "Hindi", "WhatsApp"),
    ("Hari", "Chandran", "Malayalam", "Practitioner referral"), ("Ira", "Balan", "English", "Instagram"),
    ("Siddharth", "Rao", "Telugu", "Website"), ("Nila", "Sebastian", "Malayalam", "Campus referral"),
    ("Tanvi", "Kulkarni", "Hindi", "Instagram"), ("Akhil", "Das", "Malayalam", "WhatsApp"),
    ("Riya", "Paul", "English", "Website"), ("Varun", "Subramanian", "Tamil", "WhatsApp"),
    ("Gauri", "Pai", "Kannada", "Instagram"), ("Adil", "Rahman", "Malayalam", "Campus referral"),
]

ENQUIRY_TEXT = {
    "Anxiety or stress": ["My exams are in three weeks and I can't stop panicking. Can I talk to someone?",
                          "Work has been overwhelming lately and I'm not sleeping well. Looking for a session.",
                          "I get really anxious before presentations. Is this something you can help with?"],
    "Studies or work": ["I'm in my final year and feel lost about what comes next. Can I book a session?",
                        "My college timetable is packed. Do you have evening slots?"],
    "Relationships": ["Going through a breakup and finding it hard to focus. Would like to talk to someone.",
                      "Things at home have been tense. I'd prefer a woman psychologist if possible."],
    "Low mood": ["I've been feeling low for a few weeks and don't really know why.",
                 "Nothing feels interesting anymore. A friend suggested I reach out."],
    "Sleep": ["I can't fall asleep before 3 am most nights. Can therapy help with this?"],
    "General wellbeing": ["First time trying therapy. How does it work and what does it cost?",
                          "Can I do the first session in Malayalam? I'd prefer audio only."],
    "Food and nutrition": ["I'm interested in the nutrition consultation. Are early evening appointments available?",
                           "What's the difference between the consultation and the month-long plan?"],
}

FEEDBACK = {
    5: ["Felt really heard. I'll book again.", "Very calm and kind. Helped me make a plan for exam week.",
        "Exactly what I needed. Thank you.", ""],
    4: ["Good first session. A bit nervous but it got easier.", "Helpful. Would like a slightly longer session.", ""],
    3: ["It was okay. Still figuring out if this is for me."],
    2: ["The session felt rushed and I didn't feel heard."],
}

BURST = [
    ("Ananya", "Malayalam", "Anxiety or stress", "Saw your post. Is there anyone free this evening?"),
    ("Rahul", "English", "Studies or work", "How much is a session? I'm a student."),
    ("Fathima", "Malayalam", "General wellbeing", "Can I talk in Malayalam?"),
    ("Karthik", "Tamil", "Low mood", "I'd like to book a first session please."),
    ("Bhavna", "Hindi", "Relationships", "Do you have anyone who speaks Hindi?"),
    ("Mithun", "Kannada", "Sleep", "Saw the reel about sleep. Can I book?"),
    ("Shreya", "English", "Food and nutrition", "Is the nutrition plan for students too?"),
    ("Ajay", "English", "Anxiety or stress", "Need to talk to someone this week."),
    ("Nimisha", "Malayalam", "Studies or work", "Do you offer weekend slots?"),
    ("Tejas", "Kannada", "General wellbeing", "First time. What should I expect?"),
]

FOOD = [
    ("Breakfast", "Two idlis with sambar and a small cup of filter coffee", "Good start. Add a boiled egg or sprouts for protein."),
    ("Lunch", "Rice, fish curry, cabbage thoran", "Nice balance. Keep the rice to one cup."),
    ("Evening snack", "Banana chips and tea", "Try roasted chana instead of chips three days a week."),
    ("Dinner", "Chapati, dal and a bowl of salad", ""),
    ("Water and drinks", "About 6 glasses of water", "Aim for 8. Keep a bottle on your desk."),
    ("Breakfast", "Skipped, had coffee", "Skipping breakfast is making the evening snack bigger. Even a fruit helps."),
    ("Lunch", "Curd rice and pickle", "Add a vegetable side."),
    ("Dinner", "Dosa with chutney", ""),
]


def _email(first, last):
    return f"{first}.{last}".lower().replace("'", "") + "@aproch-demo.example.invalid"


def _phone(i):
    return f"+91 00000 {10000 + i * 137:05d}"


def _log(template, audience, text, doc, at, client=None, channel="WhatsApp"):
    """A message that was sent in the past, at `at`."""
    from aproch.care import messages
    msg = messages.queue(template, audience, text, doc, scheduled_for=at,
                         recipient=messages.client_recipient(client) if client else audience, channel=channel)
    if at <= now_datetime():
        msg.db_set({"sent_at": at, "creation": at}, update_modified=False)
    return msg


def _stamp(doctype, name, at):
    frappe.db.set_value(doctype, name, {"creation": at, "modified": at}, update_modified=False)


class Seeder:
    def __init__(self):
        self.rng = random.Random(20261215)
        self.now = now_datetime().replace(second=0, microsecond=0)
        self.used = set()
        self.clients = []
        self.count = {"clients": 0, "enquiries": 0, "sessions": 0, "feedback": 0}

    # ------------------------------------------------------------ people
    def make_clients(self):
        for i, (first, last, language, source) in enumerate(CLIENTS):
            name = frappe.get_doc({
                "doctype": "Client", "first_name": first, "last_name": last, "phone": _phone(i),
                "email": _email(first, last), "preferred_language": language, "source": source, "consent": 1,
            }).insert(ignore_permissions=True).name
            joined = self.now - timedelta(days=22 - i // 3)
            _stamp("Client", name, joined)
            frappe.db.set_value("Client", name, "consent_at", joined, update_modified=False)
            self.clients.append((name, first, language, source))
        self.count["clients"] = len(self.clients)

    def practitioner_for(self, language, service="Therapy"):
        options = practitioners_for(service, language=language) or practitioners_for(service)
        return self.rng.choice(options)

    def slot(self, practitioner, day):
        """A free start time inside the practitioner's real windows on `day`."""
        starts = [s for s in window_starts(practitioner, day) if (practitioner.name, s) not in self.used]
        if not starts:
            return None
        start = self.rng.choice(starts)
        self.used.add((practitioner.name, start))
        return start

    def enquiry(self, client, first, language, channel, topic, at, status="Booked", message=None,
                interest="Therapy"):
        enq = frappe.get_doc({
            "doctype": "Enquiry", "channel": channel, "client": client, "contact_name": first,
            "contact_phone": frappe.db.get_value("Client", client, "phone"), "language": language, "topic": topic,
            "interest": interest, "received_at": at,
            "message": message or self.rng.choice(ENQUIRY_TEXT.get(topic, ENQUIRY_TEXT["General wellbeing"])),
        })
        enq.flags.self_booked = True  # history: write the acknowledgement with the right time below
        enq.insert(ignore_permissions=True)
        _log("Enquiry acknowledgement", "Client",
             f"Hi {first}, thank you for reaching out to Aproch. Someone from our team will reply within 15 minutes.",
             enq, at + timedelta(seconds=4), client)
        enq.db_set({"acknowledged_at": at + timedelta(seconds=4), "status": status}, update_modified=False)
        _stamp("Enquiry", enq.name, at)
        self.count["enquiries"] += 1
        return enq

    # ------------------------------------------------------------ history
    def past_session(self, client, first, language, channel, day, outcome, service="Therapy", practitioner=None,
                     topic=None, rating=None, comment=None, nutrition_interest=0, plan=None):
        practitioner = practitioner or self.practitioner_for(language, service)
        start = self.slot(practitioner, day)
        if not start:
            return None
        topic = topic or self.rng.choice([t.topic for t in practitioner.topics])
        received = start - timedelta(days=self.rng.randint(1, 4), minutes=self.rng.randint(30, 600))
        enq = None
        if service != "Nutrition review":
            enq = self.enquiry(client, first, language, channel, topic, received,
                               interest="Nutrition consultation" if service != "Therapy" else "Therapy")
        held_at = received + timedelta(minutes=self.rng.randint(6, 14))
        paid_at = held_at + timedelta(minutes=self.rng.randint(3, 12))
        fee = 0 if service == "Nutrition review" else practitioner.fee

        session = frappe.get_doc({
            "doctype": "Session", "client": client, "practitioner": practitioner.name, "service": service,
            "topic": topic, "language": language, "starts_at": start, "status": "Confirmed",
            "booked_via": "Admin" if channel != "Website" else "Website", "enquiry": enq.name if enq else None,
            "nutrition_plan": plan, "fee": fee, "meet_code": lifecycle.meet_code(),
            "hold_expires_at": held_at + timedelta(minutes=30),
        })
        session.flags.via_hold = True
        session.insert(ignore_permissions=True)
        _stamp("Session", session.name, held_at)
        self.count["sessions"] += 1
        if enq:
            enq.db_set({"session": session.name, "closed_reason": "Booked",
                        "minutes_to_book": int((paid_at - received).total_seconds() // 60)}, update_modified=False)
            _log("Payment link", "Client", f"Your slot with {practitioner.name} on {when(start)} is held for 30 "
                 f"minutes. Pay ₹{fee:,.0f} by UPI to confirm.", session, held_at, client)

        if fee:
            payment = frappe.get_doc({
                "doctype": "Payment", "session": session.name, "client_label": session.client_label,
                "purpose": "Session fee", "amount": fee, "provider": "simulator", "status": "Captured",
                "order_id": f"simorder_{session.name.replace('-', '')}",
                "transaction_id": f"simpay_{session.name.replace('-', '')}", "captured_at": paid_at,
            }).insert(ignore_permissions=True)
            _stamp("Payment", payment.name, held_at)
            session.db_set({"payment": payment.name, "payment_status": "Paid"})
        else:
            session.db_set("payment_status", "Paid")
        _log("Booking confirmation", "Client", f"You're booked with {practitioner.name} on {when(start)}. "
             "Your private session link is on its way.", session, paid_at, client)
        _log("Practitioner booking notice", "Practitioner",
             f"New session: {session.client_label} on {when(start)} ({service}).", session, paid_at)
        for minutes, template in ((1440, "Reminder 24 hours"), (30, "Reminder 30 minutes"), (10, "Reminder 10 minutes")):
            at = start - timedelta(minutes=minutes)
            if at > paid_at:
                _log(template, "Client", f"Reminder: your session with {practitioner.name} starts "
                     f"{'tomorrow' if minutes == 1440 else f'in {minutes} minutes'} ({when(start)}).", session, at, client)

        end = get_datetime(session.ends_at)
        session.reload()
        if outcome == "completed":
            session.db_set({"status": "Completed", "client_joined_at": start + timedelta(minutes=self.rng.randint(-3, 2)),
                            "practitioner_joined_at": start - timedelta(minutes=self.rng.randint(1, 5))})
            _log("Feedback request", "Client", f"Thank you for your session with {practitioner.name}. How did it go?",
                 session, end + timedelta(minutes=10), client)
            _log("Follow-up offer", "Client", f"Hi, it's been two days since your session with {practitioner.name}. "
                 "Would you like to book a follow-up?", session, end + timedelta(hours=48), client)
            if rating:
                fb = frappe.get_doc({"doctype": "Session Feedback", "session": session.name, "rating": rating,
                                     "comment": comment if comment is not None else self.rng.choice(FEEDBACK[rating]),
                                     "nutrition_interest": nutrition_interest,
                                     "submitted_at": end + timedelta(hours=self.rng.randint(1, 20))})
                fb.insert(ignore_permissions=True)
                _stamp("Session Feedback", fb.name, fb.submitted_at)
                self.count["feedback"] += 1
        elif outcome == "no-show":
            session.db_set({"status": "No-show", "practitioner_joined_at": start - timedelta(minutes=2)})
            fu = frappe.get_doc({"doctype": "Follow Up", "follow_up_type": "Client not joined", "client": client,
                                 "session": session.name, "due_at": start + timedelta(minutes=5), "status": "Done",
                                 "details": f"{session.client_label} hadn't joined five minutes after the start.",
                                 "outcome": "Messaged on WhatsApp twice, no reply. Offered a new time next week."})
            fu.insert(ignore_permissions=True)
            fu.db_set("done_at", start + timedelta(minutes=14))
        elif outcome in ("cancel-early", "cancel-late"):
            hours = 40 if outcome == "cancel-early" else 6
            refund = fee if outcome == "cancel-early" else round(fee * 0.5, 2)
            rule = ("Full refund: cancelled 24 or more hours before" if outcome == "cancel-early"
                    else "50% refund: cancelled less than 24 hours before")
            at = start - timedelta(hours=hours)
            frappe.db.set_value("Payment", session.payment, {
                "refund_status": "Processed", "refund_amount": refund, "refund_rule": rule,
                "refund_reason": "Exam timetable changed." if outcome == "cancel-early" else "Fell ill on the day.",
                "refund_requested_by": "founder@aproch.demo", "refund_id": f"simrefund_{session.name.replace('-', '')}",
                "refunded_at": at})
            session.db_set({"status": "Cancelled", "refund_amount": refund,
                            "payment_status": "Refunded" if refund >= fee else "Partly refunded"})
            _log("Refund processed", "Client", f"We've refunded ₹{refund:,.0f} to your UPI account.", session, at, client)
        session.reload()
        apply_session_money(session)
        return session

    # ------------------------------------------------------------ today and ahead (real code paths)
    def future_session(self, client, first, language, channel, day, service="Therapy", pay=True, topic=None):
        options = [s for s in free_slots(day, service, language=language)
                   if (s["practitioner"], get_datetime(s["starts_at"])) not in self.used]
        if not options:
            options = free_slots(day, service)
        if not options:
            return None
        slot = self.rng.choice(options)
        topic = topic or self.rng.choice(
            frappe.get_all("Practitioner Topic", {"parent": slot["practitioner"]}, pluck="topic"))
        received = self.now - timedelta(minutes=self.rng.randint(6, 55))
        enq = self.enquiry(client, first, language, channel, topic, received, status="Acknowledged",
                           interest="Therapy" if service == "Therapy" else "Nutrition consultation")
        session, token = holding.hold(slot["practitioner"], slot["starts_at"], client, service=service, topic=topic,
                                      language=language, enquiry=enq.name,
                                      booked_via="Website" if channel == "Website" else "Admin")
        self.used.add((slot["practitioner"], get_datetime(slot["starts_at"])))
        self.count["sessions"] += 1
        if pay:
            checkout.start(session.name, token)
            checkout.simulate(session.name, token)
        else:
            # A live hold: keep it for the presenter, a few minutes old.
            session.db_set("hold_expires_at", self.now + timedelta(minutes=self.rng.randint(14, 26)))
        return session

    # ------------------------------------------------------------ nutrition
    def nutrition_plan(self, client, first, language, days_ago, goal):
        dietitian = frappe.get_doc("Practitioner", "Prathyusha K V")
        day1 = getdate(self.now) - timedelta(days=days_ago)
        first_session = self.past_session(client, first, language, "Instagram", day1, "completed",
                                          service="Nutrition consultation", practitioner=dietitian,
                                          topic="Food and nutrition", rating=5,
                                          comment="Practical and not preachy. Loved it.")
        if not first_session:
            return None
        first_session.db_set({"fee": 3499, "starts_package": 1})
        frappe.db.set_value("Payment", first_session.payment, {"amount": 3499, "purpose": "Nutrition package"})
        first_session.reload()
        apply_session_money(first_session)
        payment = frappe.get_doc("Payment", first_session.payment)
        plan = frappe.get_doc({
            "doctype": "Nutrition Plan", "client": client, "dietitian": dietitian.name,
            "package_payment": payment.name, "start_date": day1, "status": "Active", "goal": goal,
            "milestones": milestones(day1),
        }).insert(ignore_permissions=True)
        first_session.db_set("nutrition_plan", plan.name)
        for row in plan.milestones:
            if row.day == 1:
                row.session = first_session.name
            if getdate(row.due_date) < getdate(self.now):
                row.status = "Done"
            elif row.kind == "Session":
                review = self.future_review(plan, row, dietitian, client)
                row.session = review.name if review else None
        plan.save(ignore_permissions=True)
        schedule_messages(plan)
        for i in range(min(days_ago, 14)):
            meal, text_, note = FOOD[i % len(FOOD)]
            log = frappe.get_doc({"doctype": "Food Log", "nutrition_plan": plan.name,
                                  "log_date": getdate(self.now) - timedelta(days=i), "meal": meal,
                                  "what_was_eaten": text_, "dietitian_note": note}).insert(ignore_permissions=True)
            _stamp("Food Log", log.name, self.now - timedelta(days=i, hours=3))
        return plan

    def future_review(self, plan, row, dietitian, client):
        for offset in range(3):
            day = getdate(row.due_date) + timedelta(days=offset)
            options = free_slots(day, "Nutrition review", practitioner=dietitian.name, within_horizon=False)
            if options:
                session, token = holding.hold(dietitian.name, options[0]["starts_at"], client,
                                              service="Nutrition review", booked_via="Nutrition plan",
                                              nutrition_plan=plan.name, quiet=True)
                session.db_set({"fee": 0, "payment_status": "Paid"})
                lifecycle.confirm(session, token)
                self.count["sessions"] += 1
                return session
        return None

    # ------------------------------------------------------------ the whole story
    def run(self):
        self.make_clients()
        today = getdate(self.now)
        clients = list(self.clients)
        self.rng.shuffle(clients)
        regulars, others = clients[:14], clients[14:]

        # Three weeks of history. Regulars come back, which shows up as repeat clients.
        outcomes = ["completed"] * 30 + ["no-show"] * 3 + ["cancel-early", "cancel-late"]
        self.rng.shuffle(outcomes)
        sessions = 0
        for back in range(21, 0, -1):
            day = today - timedelta(days=back)
            for _ in range(self.rng.choice([1, 2, 2, 3])):
                if sessions >= len(outcomes):
                    break
                pool = regulars if self.rng.random() < 0.6 else others
                client, first, language, source = self.rng.choice(pool)
                outcome = outcomes[sessions]
                rating = None
                if outcome == "completed" and self.rng.random() < 0.85:
                    rating = self.rng.choice([5, 5, 5, 4, 4, 4, 3])
                done = self.past_session(client, first, language, source, day, outcome, rating=rating,
                                         nutrition_interest=1 if self.rng.random() < 0.12 else 0)
                sessions += 1 if done else 0

        # A recent low rating with its call back still open, and a client who asked about nutrition.
        for (client, first, language, source), kwargs in (
                (regulars[0], {"rating": 2, "comment": "The session felt rushed and I didn't feel heard."}),
                (regulars[1], {"rating": 5, "comment": "Really helpful. I'd also like help with eating better.",
                               "nutrition_interest": 1})):
            # As recent as possible: try a few practitioners on each day before going back a day.
            for back, _attempt in ((b, a) for b in range(1, 7) for a in range(4)):
                if self.past_session(client, first, language, source, today - timedelta(days=back), "completed",
                                     **kwargs):
                    break

        # Older "interested in nutrition" enquiries were dealt with at the time; the recent one stays open.
        for name in frappe.get_all("Enquiry", pluck="name", filters={
                "channel": "Feedback form", "received_at": ["<", self.now - timedelta(days=3)]}):
            frappe.db.set_value("Enquiry", name, {"status": "Closed", "closed_reason": "No reply"},
                                update_modified=False)

        # Two nutrition plans in progress.
        self.nutrition_plan(others[0][0], others[0][1], others[0][2], 12,
                            "More energy through the afternoon and fewer late-night snacks.")
        self.nutrition_plan(others[1][0], others[1][1], others[1][2], 5,
                            "Regular meals around a hostel mess timetable.")

        # Payouts: the week before last is approved; last week waits for the founders.
        week_before = create_weekly_payout(today - timedelta(days=7))
        if week_before.docstatus == 0 and week_before.lines:
            frappe.set_user("founder@aproch.demo")
            week_before.submit()
            frappe.set_user("Administrator")
            week_before.db_set("approved_at", get_datetime(week_before.week_end) + timedelta(days=5, hours=11))
        create_weekly_payout(today)

        # Today and the coming week, booked through the real hold and payment code.
        for offset in [0, 0, 0, 1, 1, 2, 3, 4, 5, 6]:
            client, first, language, source = self.rng.choice(regulars + others)
            self.future_session(client, first, language, source, today + timedelta(days=offset))
        for client, first, language, source in others[2:4]:
            self.future_session(client, first, language, source, today + timedelta(days=1), pay=False)

        # A handled safety alert from last week, and today's queue of new enquiries.
        client, first, language, _ = others[4]
        enq = self.enquiry(client, first, language, "WhatsApp", "Low mood", self.now - timedelta(days=6, hours=3),
                           status="Acknowledged",
                           message="Things have been really heavy lately, and some nights I think about self-harm. "
                                   "I don't know who to talk to.")
        # The Enquiry raised the alert itself when it was saved; here we record how it was handled.
        alert = frappe.get_doc("Safety Alert", {"source_name": enq.name})
        alert.db_set({"raised_at": enq.received_at, "status": "Founder contacted client",
                      "acknowledged_by": "founder@aproch.demo", "acknowledged_at": enq.received_at + timedelta(minutes=6),
                      "action_taken": "Called within 6 minutes. Client is safe and staying with family. Shared "
                                      "Tele-MANAS 14416. Booked a session with Nidhuna for the next morning."})
        enq.db_set({"status": "Booked", "closed_reason": "Booked", "minutes_to_book": 20}, update_modified=False)
        frappe.db.set_value("Follow Up", {"client": client, "follow_up_type": "Safety check-in"},
                            {"status": "Done", "outcome": "Called and booked a session.",
                             "done_at": enq.received_at + timedelta(minutes=20)})

        for minutes, (client, first, language, source) in zip([3, 7, 12, 18, 26, 41], others[5:11]):
            topic = self.rng.choice(list(ENQUIRY_TEXT))
            self.enquiry(client, first, language, source if source != "Practitioner referral" else "WhatsApp", topic,
                         self.now - timedelta(minutes=minutes), status="Acknowledged",
                         interest="Nutrition consultation" if topic == "Food and nutrition" else "Therapy")
        return self.count


def seed():
    """Fill an empty site with the demo story. Does nothing if it has already run."""
    if frappe.db.exists("Client", {"email": _email(*CLIENTS[0][:2])}):
        return {"skipped": "demo data already present"}
    frappe.flags.in_demo_seed = True
    result = Seeder().run()
    frappe.db.commit()
    return result
