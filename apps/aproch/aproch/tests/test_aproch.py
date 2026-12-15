"""End-to-end rules from the founders' brief, one test per promise.

Run with `make test`.
"""

import random
import re
import threading
from datetime import datetime, time, timedelta

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, get_datetime, getdate, now_datetime

from aproch.api import public
from aproch.bookings import holding, lifecycle
from aproch.bookings.doctype.client.client import find_or_create
from aproch.care import messages, safety
from aproch.finance.payout import collect, session_money
from aproch.nutrition.plan import milestones
from aproch.payments import checkout, refunds
from aproch.practice.availability import free_slots

TEST_PRACTITIONER = "Test Practitioner"
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def at(days, hour, minute=0):
    """A datetime `days` from today at hour:minute."""
    return datetime.combine(getdate() + timedelta(days=days), time(hour, minute))


def setUpModule():
    frappe.set_user("Administrator")
    if not frappe.db.exists("Practitioner", TEST_PRACTITIONER):
        frappe.get_doc({
            "doctype": "Practitioner", "practitioner_name": TEST_PRACTITIONER, "practitioner_type": "Psychologist",
            "fee": 800, "session_minutes": 50, "active": 1,
            "languages": [{"language": "English"}], "topics": [{"topic": "General wellbeing"}],
            "availability": [{"weekday": d, "start_time": "08:00", "end_time": "22:00"} for d in DAYS],
        }).insert(ignore_permissions=True)
    frappe.db.commit()


def tearDownModule():
    frappe.set_user("Administrator")
    for name in frappe.get_all("Session", {"practitioner": TEST_PRACTITIONER}, pluck="name"):
        for dt in ("Payment", "Session Feedback", "Follow Up"):
            frappe.db.delete(dt, {"session": name})
        frappe.db.delete("Message Log", {"reference_name": name})
        frappe.db.delete("Session", name)
    frappe.db.commit()


class AprochTestCase(IntegrationTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.client_name = find_or_create("Asha", phone=f"+91 00000 {frappe.generate_hash(length=5)}",
                                          last_name="Varghese", consent=1)

    def hold(self, start, **kw):
        return holding.hold(TEST_PRACTITIONER, start, self.client_name, **kw)

    def pay(self, session, token):
        checkout.start(session.name, token)
        return checkout.simulate(session.name, token)


class TestAvailabilityAndHolds(AprochTestCase):
    def test_slots_follow_windows_and_time_off(self):
        slots = [s for s in free_slots(getdate() + timedelta(days=2)) if s["practitioner"] == TEST_PRACTITIONER]
        self.assertEqual(slots[0]["label"], "8:00 AM")
        # 50-minute sessions plus a 10-minute gap fit 14 times between 08:00 and 22:00.
        self.assertEqual(len(slots), 14)

        doc = frappe.get_doc("Practitioner", TEST_PRACTITIONER)
        day = getdate() + timedelta(days=3)
        doc.append("time_off", {"from_date": day, "to_date": day, "reason": "Conference"})
        doc.save()
        self.assertFalse([s for s in free_slots(day) if s["practitioner"] == TEST_PRACTITIONER])
        doc.time_off = []
        doc.save()

    def test_held_slot_disappears_and_overlap_is_refused(self):
        start = at(4, 10)
        session, _ = self.hold(start)
        self.assertEqual(session.status, "Held")
        free = [s["starts_at"] for s in free_slots(start.date()) if s["practitioner"] == TEST_PRACTITIONER]
        self.assertNotIn(start.isoformat(timespec="minutes"), free)
        with self.assertRaises(holding.SlotTaken):
            self.hold(start)

    def test_unpaid_hold_expires_by_itself(self):
        start = at(4, 12)
        session, _ = self.hold(start)
        session.db_set("hold_expires_at", add_to_date(now_datetime(), minutes=-1))
        holding.release_expired()
        self.assertEqual(frappe.db.get_value("Session", session.name, "status"), "Expired")
        again, _ = self.hold(start)  # the time is free again
        self.assertEqual(again.status, "Held")

    def test_two_clients_never_get_the_same_slot(self):
        """Six people try to hold the same time at once; exactly one succeeds."""
        start = at(5, 15)
        clients = [find_or_create(f"Racer{i}", phone=f"+91 00000 9{frappe.generate_hash(length=6)}")
                   for i in range(6)]
        frappe.db.commit()
        site, results = frappe.local.site, []

        def attempt(i):
            frappe.init(site)
            frappe.connect()
            frappe.set_user("Administrator")
            try:
                holding.hold(TEST_PRACTITIONER, start, clients[i])
                frappe.db.commit()
                results.append("held")
            except holding.SlotTaken:
                frappe.db.rollback()
                results.append("taken")
            finally:
                frappe.destroy()

        threads = [threading.Thread(target=attempt, args=(i,)) for i in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        frappe.db.rollback()
        self.assertEqual(results.count("held"), 1, results)
        self.assertEqual(frappe.db.count("Session", {"practitioner": TEST_PRACTITIONER, "starts_at": start,
                                                     "status": "Held"}), 1)


class TestPaymentAndConfirmation(AprochTestCase):
    def test_paid_session_is_confirmed_with_link_and_reminders(self):
        session, token = self.hold(at(3, 16))
        result = self.pay(session, token)
        self.assertEqual(result["session_status"], "Confirmed")
        session.reload()
        self.assertRegex(session.meet_code, r"^[a-z]{3}-[a-z]{4}-[a-z]{3}$")
        self.assertEqual(session.payment_status, "Paid")
        self.assertGreater(session.commission_amount, 0)
        reminders = frappe.get_all("Message Log", {"reference_name": session.name, "status": "Scheduled"},
                                   pluck="template")
        self.assertEqual(sorted(reminders), ["Reminder 10 minutes", "Reminder 24 hours", "Reminder 30 minutes"])
        # The confirmation shows only the masked name.
        text = frappe.db.get_value("Message Log", {"reference_name": session.name,
                                                   "template": "Practitioner booking notice"}, "message")
        self.assertIn("Asha V.", text)
        self.assertNotIn("Varghese", text)

    def test_wrong_token_is_refused(self):
        session, _ = self.hold(at(3, 18))
        with self.assertRaises(frappe.ValidationError):
            checkout.start(session.name, "x" * 32)

    def test_payment_after_hold_goes_to_review(self):
        session, token = self.hold(at(3, 19))
        checkout.start(session.name, token)
        session.db_set("hold_expires_at", add_to_date(now_datetime(), minutes=-1))
        result = checkout.simulate(session.name, token)
        self.assertEqual(result["payment_state"], "Captured - Review")
        self.assertTrue(frappe.db.exists("Follow Up", {"session": session.name,
                                                       "follow_up_type": "Payment needs review"}))

    def test_refunds_follow_policy(self):
        session, token = self.hold(at(6, 10))
        self.pay(session, token)
        session.reload()
        payment = frappe.get_doc("Payment", session.payment)
        start = get_datetime(session.starts_at)
        self.assertEqual(refunds.policy_amount(session, payment, start - timedelta(hours=30))[0], 800)
        self.assertEqual(refunds.policy_amount(session, payment, start - timedelta(hours=3))[0], 400)
        self.assertEqual(refunds.policy_amount(session, payment, start + timedelta(minutes=5))[0], 0)

        refunds.cancel(session.name, "Exam clash")
        session.reload()
        self.assertEqual(session.status, "Cancelled")
        self.assertEqual(session.payment_status, "Refunded")
        self.assertEqual(session.refund_amount, 800)
        self.assertEqual(session.practitioner_share, 0)


class TestCareAndSafety(AprochTestCase):
    def completed_session(self, days=2, hour=11):
        session, token = self.hold(at(days, hour))
        self.pay(session, token)
        session.reload()
        lifecycle.complete(session)
        return frappe.get_doc("Session", session.name)

    def test_enquiry_is_acknowledged_at_once(self):
        enquiry = frappe.get_doc({"doctype": "Enquiry", "channel": "Instagram", "contact_name": "Ravi",
                                  "message": "What are the fees?"}).insert()
        enquiry.reload()
        self.assertEqual(enquiry.status, "Acknowledged")
        self.assertTrue(frappe.db.exists("Message Log", {"reference_name": enquiry.name,
                                                         "template": "Enquiry acknowledgement", "status": "Sent"}))

    def test_low_rating_triggers_call_back_and_nutrition_interest_creates_enquiry(self):
        session = self.completed_session()
        frappe.get_doc({"doctype": "Session Feedback", "session": session.name, "rating": 2,
                        "comment": "Felt rushed.", "nutrition_interest": 1}).insert()
        follow_up = frappe.get_doc("Follow Up", {"session": session.name, "follow_up_type": "Low-rating call back"})
        self.assertAlmostEqual((get_datetime(follow_up.due_at) - now_datetime()).total_seconds() / 3600, 24, delta=0.1)
        self.assertTrue(frappe.db.exists("Enquiry", {"client": session.client, "channel": "Feedback form"}))
        offer = frappe.db.get_value("Message Log", {"reference_name": session.name, "template": "Follow-up offer"},
                                    "scheduled_for")
        self.assertEqual(get_datetime(offer), get_datetime(session.ends_at) + timedelta(hours=48))

    def test_self_harm_mention_raises_alert(self):
        self.assertEqual(safety.matches("Some days I want to die, honestly."), ["want to die"])
        self.assertEqual(safety.matches("I'm killing it at work, just stressed"), [])
        enquiry = frappe.get_doc({"doctype": "Enquiry", "channel": "WhatsApp", "contact_name": "Neha",
                                  "message": "I have been thinking about self-harm again."}).insert()
        alert = frappe.get_doc("Safety Alert", {"source_name": enquiry.name})
        self.assertEqual(alert.status, "Open")
        self.assertTrue(frappe.db.get_value("Enquiry", enquiry.name, "safety_flag"))
        self.assertTrue(frappe.db.exists("Message Log", {"reference_name": alert.name, "audience": "Founders"}))


class TestMoneyAndNutrition(AprochTestCase):
    def test_commission_and_tds(self):
        # ₹1,000 session: 30% commission = 300; TDS 10% of 700 = 70; paid out 630.
        self.assertEqual(session_money(1000, 0, 30, 10),
                         {"commission_amount": 300, "tds_amount": 70, "practitioner_share": 630})
        # Half refunded: everything is worked out on the ₹500 kept.
        self.assertEqual(session_money(1000, 500, 30, 10)["practitioner_share"], 315)

    def test_payout_groups_a_week_by_practitioner(self):
        session, token = self.hold(at(1, 9))
        self.pay(session, token)
        session.reload()
        lifecycle.complete(session)
        _, _, lines = collect(getdate(session.starts_at))
        mine = next(line for line in lines if line["practitioner"] == TEST_PRACTITIONER)
        self.assertIn(session.name, mine["session_list"])
        self.assertEqual(mine["payable"], 504)  # 800 - 240 commission - 56 TDS

    def test_package_schedule_matches_the_brief(self):
        rows = milestones("2027-01-04")
        by_day = {row["day"]: row for row in rows}
        self.assertEqual(by_day[1]["due_date"], getdate("2027-01-04"))
        self.assertEqual(by_day[15]["step"], "Mid-month review")
        self.assertEqual(by_day[29]["due_date"], getdate("2027-02-01"))
        self.assertEqual([r["day"] for r in rows if r["kind"] == "Session"], [1, 15, 29])

    def test_message_outbox_sends_when_due(self):
        enquiry = frappe.get_doc({"doctype": "Enquiry", "channel": "Website", "contact_name": "Ira"}).insert()
        msg = messages.queue("Follow-up offer", "Client", "Hello", enquiry,
                             scheduled_for=add_to_date(now_datetime(), minutes=-1))
        self.assertEqual(frappe.db.get_value("Message Log", msg.name, "status"), "Sent")


class TestWebsiteApi(AprochTestCase):
    """What the public pages call, as a visitor who is not logged in."""

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.local.response.pop("http_status_code", None)

    def book_as_visitor(self, start):
        frappe.set_user("Guest")
        return public.hold("therapy", TEST_PRACTITIONER, str(start), "Asha",
                           f"+91 00000 {random.randint(10000, 99999)}", "asha@aproch-test.example.invalid",
                           consent="on", language="English")

    def test_visitor_books_pays_and_sees_reminders(self):
        booked = self.book_as_visitor(at(2, 10))
        self.assertTrue(booked["pay_url"].startswith(f"/pay?s={booked['session']}&t="))
        self.assertEqual(public.session_details(booked["session"], booked["token"])["session_status"], "Held")

        self.assertNotIn("error", public.pay(booked["session"], booked["token"]))
        paid = public.simulate_payment(booked["session"], booked["token"])
        self.assertNotIn("error", paid, paid)
        details = public.session_details(booked["session"], booked["token"])
        self.assertEqual(details["session_status"], "Confirmed")
        self.assertEqual(len(details["reminders"]), 3)
        self.assertTrue(public.join(booked["session"], booked["token"])["early"])

        # Errors come back as a message and a status code, never a stack trace. They roll the
        # transaction back, as a real request would, so the booking is committed first
        # (tearDownModule removes it).
        frappe.db.commit()
        self.assertIn("error", public.session_details(booked["session"], "x" * 32))
        self.assertEqual(frappe.local.response.get("http_status_code"), 404)
        again = self.book_as_visitor(at(2, 10))
        self.assertIn("error", again)
        self.assertEqual(frappe.local.response.get("http_status_code"), 409)

    def test_booking_form_needs_details_and_consent(self):
        frappe.set_user("Guest")
        missing = public.hold("therapy", TEST_PRACTITIONER, str(at(2, 12)), "Asha", "not a phone",
                              "asha@aproch-test.example.invalid", consent="on")
        self.assertIn("error", missing)
        no_consent = public.hold("therapy", TEST_PRACTITIONER, str(at(2, 12)), "Asha", "+91 00000 55555",
                                 "asha@aproch-test.example.invalid")
        self.assertIn("booking terms", no_consent["error"])

    def test_feedback_link_records_rating_once(self):
        session, token = self.hold(at(2, 14))
        self.pay(session, token)
        lifecycle.complete(frappe.get_doc("Session", session.name))
        link = frappe.get_all("Message Log", filters={"reference_name": session.name, "template": "Feedback request"},
                              pluck="message")[0]
        feedback_token = re.search(r"[?&]t=([\w-]+)", link).group(1)

        frappe.set_user("Guest")
        self.assertEqual(public.feedback(session.name, feedback_token, 5, "Calm and kind."), {"ok": True})
        self.assertTrue(public.feedback(session.name, feedback_token, 1)["already"])
        frappe.set_user("Administrator")
        self.assertEqual(frappe.db.get_value("Session Feedback", {"session": session.name}, "rating"), 5)

    def test_contact_form_with_self_harm_mention_alerts_founders(self):
        frappe.set_user("Guest")
        reply = public.contact("Ravi", "ravi@aproch-test.example.invalid",
                               "Exams are close and some days I want to die.")
        frappe.set_user("Administrator")
        self.assertTrue(frappe.db.exists("Safety Alert", {"source_name": reply["reference"]}))
