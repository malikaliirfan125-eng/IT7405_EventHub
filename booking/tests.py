from datetime import timedelta

from django.test import SimpleTestCase
from django.utils import timezone

from .models import Booking, Event, TicketTier
from .utils import bhd_to_fils, format_bhd


class MoneyHelpersTests(SimpleTestCase):
    def test_bhd_to_fils_rounds_to_whole_fils(self):
        self.assertEqual(bhd_to_fils("12.500"), 12500)
        self.assertEqual(bhd_to_fils("0.0005"), 1)

    def test_format_bhd_uses_three_decimals(self):
        self.assertEqual(format_bhd(12500), "BHD 12.500")
        self.assertEqual(format_bhd(5), "BHD 0.005")
        self.assertEqual(format_bhd(None), "BHD 0.000")


class WorkflowTests(SimpleTestCase):
    def test_cancelled_event_and_final_booking_states_are_locked(self):
        self.assertEqual(Event.TRANSITIONS[Event.CANCELLED], [])
        self.assertEqual(Booking.TRANSITIONS[Booking.CHECKED_IN], [])
        self.assertEqual(Booking.TRANSITIONS[Booking.CANCELLED], [])

    def test_draft_event_cannot_be_checked_in_style_jump(self):
        self.assertEqual(Event.TRANSITIONS[Event.DRAFT], [Event.PUBLISHED, Event.CANCELLED])

    def test_only_confirmed_booking_can_be_checked_in(self):
        self.assertIn(Booking.CHECKED_IN, Booking.TRANSITIONS[Booking.CONFIRMED])


class ModelRuleTests(SimpleTestCase):
    def test_tier_remaining_and_sold_out(self):
        tier = TicketTier(capacity=10, sold=10)
        self.assertEqual(tier.remaining, 0)
        self.assertTrue(tier.is_sold_out)
        self.assertEqual(TicketTier(capacity=10, sold=4).remaining, 6)

    def test_booking_total_is_quantity_times_unit_price(self):
        self.assertEqual(Booking(quantity=3, unit_price_fils=8000).total_fils, 24000)

    def test_only_future_published_events_are_bookable(self):
        future = timezone.now() + timedelta(days=3)
        past = timezone.now() - timedelta(days=3)
        self.assertTrue(Event(status=Event.PUBLISHED, starts_at=future).is_bookable)
        self.assertFalse(Event(status=Event.PUBLISHED, starts_at=past).is_bookable)
        self.assertFalse(Event(status=Event.DRAFT, starts_at=future).is_bookable)

    def test_cancelled_booking_does_not_hold_seats(self):
        self.assertFalse(Booking(status=Booking.CANCELLED).holds_seats)
        self.assertTrue(Booking(status=Booking.CONFIRMED).holds_seats)
