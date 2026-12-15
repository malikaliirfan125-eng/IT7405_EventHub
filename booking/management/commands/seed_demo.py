"""
Populate the database with demo data.

    python manage.py seed_demo              # small realistic data set + admin user
    python manage.py seed_demo --bulk 3000  # also add N extra events (+ tiers, bookings)
                                            # so explain() output in Task 2 is meaningful
"""
import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from booking.models import Attendee, Booking, Event, TicketTier
from booking.services import adjust_sold

ATTENDEES = [
    ("Ahmed Al-Khalifa", "ahmed@example.com", "+97336001001"),
    ("Fatima Hasan", "fatima@example.com", "+97336002002"),
    ("Mohammed Yusuf", "mohammed@example.com", "+97336003003"),
    ("Sara Ebrahim", "sara@example.com", "+97336004004"),
    ("Khalid Nasser", "khalid@example.com", ""),
    ("Noor Jassim", "noor@example.com", "+97336006006"),
]

# (title, category, venue, city, days_from_now, status, [(tier, price_fils, capacity)])
EVENTS = [
    ("Gulf Comedy Night", "ARTS", "Bahrain National Theatre", "Manama", 14, Event.PUBLISHED,
     [("General admission", 8000, 300), ("VIP", 25000, 40)]),
    ("Bahrain Tech Summit", "TECH", "Exhibition World Bahrain", "Manama", 30, Event.PUBLISHED,
     [("Standard pass", 15000, 500), ("Workshop pass", 30000, 60)]),
    ("Sakhir Community Fun Run", "SPORT", "Bahrain International Circuit", "Sakhir", 9, Event.PUBLISHED,
     [("5 km", 0, 200), ("10 km", 5000, 100)]),
    ("Manama Food Festival", "FOOD", "Bahrain Bay", "Manama", 45, Event.DRAFT,
     [("Entry", 2000, 800)]),
    ("Contemporary Art Showcase", "ARTS", "Al Riwaq Art Space", "Manama", 20, Event.PUBLISHED,
     [("Entry", 3000, 120)]),
]

TITLES = ["Open Mic Evening", "Startup Pitch Night", "Charity Football Match", "Street Food Market",
          "Photography Expo", "Book Fair", "AI Meetup", "Family Fun Day"]
CATEGORIES = [c for c, _ in Event.CATEGORY_CHOICES]


class Command(BaseCommand):
    help = "Seed demo attendees, events, ticket tiers and bookings."

    def add_arguments(self, parser):
        parser.add_argument("--bulk", type=int, default=0, help="Extra events to generate")

    def handle(self, *args, **options):
        User = get_user_model()
        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser("admin", "admin@example.com", "admin12345")
            self.stdout.write("Created demo superuser admin / admin12345 (change this!)")

        if Event.objects.exists():
            self.stdout.write("Demo data already present - skipping base data.")
        else:
            attendees = [Attendee.objects.create(full_name=n, email=e, phone=p) for n, e, p in ATTENDEES]
            now = timezone.now()
            events = []
            for title, cat, venue, city, days, status, tiers in EVENTS:
                ev = Event.objects.create(
                    title=title, category=cat, venue=venue, city=city, status=status,
                    description=f"{title} at {venue}.", starts_at=now + timedelta(days=days))
                for name, price, cap in tiers:
                    TicketTier.objects.create(event=ev, name=name, price_fils=price, capacity=cap)
                events.append(ev)

            # a few bookings through the same seat-counting code the app uses
            for i in range(8):
                ev = events[i % 3]               # published events only
                tier = random.choice(list(ev.tiers.all()))
                qty = random.randint(1, 4)
                if adjust_sold(tier.pk, qty):
                    Booking.objects.create(attendee=attendees[i % len(attendees)], event=ev, tier=tier,
                                           quantity=qty, unit_price_fils=tier.price_fils)
            first = Booking.objects.last()
            if first:  # one cancelled booking to show the status filter
                adjust_sold(first.tier_id, -first.quantity)
                first.status = Booking.CANCELLED
                first.save()
            self.stdout.write(self.style.SUCCESS("Base demo data created."))

        bulk = options["bulk"]
        if bulk:
            now = timezone.now()
            Event.objects.bulk_create([
                Event(title=f"{random.choice(TITLES)} #{i}", category=random.choice(CATEGORIES),
                      venue="Demo Hall", city=random.choice(["Manama", "Riffa", "Muharraq"]),
                      status=random.choices([Event.PUBLISHED, Event.DRAFT, Event.CANCELLED],
                                            weights=[10, 85, 5])[0],
                      starts_at=now + timedelta(minutes=random.randint(-300000, 600000)))
                for i in range(bulk)
            ], batch_size=500)
            event_ids = list(Event.objects.values_list("pk", flat=True))
            TicketTier.objects.bulk_create([
                TicketTier(event_id=pk, name="Standard", price_fils=5000, capacity=100)
                for pk in event_ids
            ], batch_size=500)
            tiers = list(TicketTier.objects.values_list("pk", "event_id"))
            attendee_ids = list(Attendee.objects.values_list("pk", flat=True))
            Booking.objects.bulk_create([
                Booking(reference=f"EVT-B{n:07d}", attendee_id=random.choice(attendee_ids),
                        event_id=ev_id, tier_id=tier_id, quantity=random.randint(1, 4),
                        unit_price_fils=5000,
                        booked_at=now - timedelta(minutes=random.randint(1, 600000)),
                        status=random.choices([Booking.CONFIRMED, Booking.CHECKED_IN, Booking.CANCELLED],
                                              weights=[80, 10, 10])[0])
                for n, (tier_id, ev_id) in enumerate(random.choices(tiers, k=bulk * 2))
            ], batch_size=500)
            self.stdout.write(self.style.SUCCESS(f"Added {bulk} events, {bulk} tiers and {bulk * 2} bookings."))
