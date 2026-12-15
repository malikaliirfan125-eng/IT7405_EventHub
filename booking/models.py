"""
Data model for EventHub Bahrain.

Every Django model below is stored by Djongo as a MongoDB collection named
<app>_<model> (for example `booking_event`). Money is stored as an integer
number of fils (1 BHD = 1000 fils) to avoid floating-point rounding errors.

Relationships (referencing pattern):
    Event 1 ──< TicketTier          (an event offers several ticket tiers)
    Attendee 1 ──< Booking >── 1 Event
    Booking >── 1 TicketTier        (which tier the seats were bought from)
"""
import uuid

from django.db import models
from django.utils import timezone

from .utils import format_bhd


class Attendee(models.Model):
    full_name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return f"{self.full_name} <{self.email}>"


class Event(models.Model):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    CANCELLED = "CANCELLED"
    STATUS_CHOICES = [
        (DRAFT, "Draft"),
        (PUBLISHED, "Published"),
        (CANCELLED, "Cancelled"),
    ]
    # Allowed workflow transitions (used by the status form and the view).
    TRANSITIONS = {
        DRAFT: [PUBLISHED, CANCELLED],
        PUBLISHED: [CANCELLED],
        CANCELLED: [],
    }
    CATEGORY_CHOICES = [
        ("SPORT", "Sport"),
        ("TECH", "Technology"),
        ("ARTS", "Arts & culture"),
        ("FOOD", "Food & drink"),
        ("OTHER", "Other"),
    ]

    title = models.CharField(max_length=150)
    category = models.CharField(max_length=10, choices=CATEGORY_CHOICES, default="OTHER")
    description = models.TextField(blank=True)
    venue = models.CharField(max_length=120)
    city = models.CharField(max_length=80, default="Manama")
    starts_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=DRAFT)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["starts_at"]

    @property
    def allowed_next_statuses(self):
        return self.TRANSITIONS.get(self.status, [])

    @property
    def is_bookable(self):
        """Seats can only be booked for published events that have not started yet."""
        return self.status == self.PUBLISHED and self.starts_at > timezone.now()

    def __str__(self):
        return self.title


class TicketTier(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="tiers")
    name = models.CharField(max_length=60)
    price_fils = models.PositiveIntegerField(default=0)
    capacity = models.PositiveIntegerField()
    sold = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["price_fils"]

    @property
    def remaining(self):
        return max(self.capacity - self.sold, 0)

    @property
    def is_sold_out(self):
        return self.remaining == 0

    @property
    def percent_sold(self):
        return int(100 * self.sold / self.capacity) if self.capacity else 0

    def __str__(self):
        return f"{self.name} ({format_bhd(self.price_fils)})"


class Booking(models.Model):
    CONFIRMED = "CONFIRMED"
    CHECKED_IN = "CHECKED_IN"
    CANCELLED = "CANCELLED"
    STATUS_CHOICES = [
        (CONFIRMED, "Confirmed"),
        (CHECKED_IN, "Checked in"),
        (CANCELLED, "Cancelled"),
    ]
    TRANSITIONS = {
        CONFIRMED: [CHECKED_IN, CANCELLED],
        CHECKED_IN: [],
        CANCELLED: [],
    }

    reference = models.CharField(max_length=14, unique=True, editable=False)
    attendee = models.ForeignKey(Attendee, on_delete=models.CASCADE, related_name="bookings")
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="bookings")
    tier = models.ForeignKey(TicketTier, on_delete=models.CASCADE, related_name="bookings")
    quantity = models.PositiveIntegerField()
    # Price per ticket copied at the time of booking, so later price edits do not change it.
    unit_price_fils = models.PositiveIntegerField()
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=CONFIRMED)
    booked_at = models.DateTimeField(default=timezone.now)
    checked_in_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-booked_at"]

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = "EVT-" + uuid.uuid4().hex[:8].upper()
        super().save(*args, **kwargs)

    @property
    def total_fils(self):
        return self.quantity * self.unit_price_fils

    @property
    def allowed_next_statuses(self):
        return self.TRANSITIONS.get(self.status, [])

    @property
    def holds_seats(self):
        """Cancelled bookings no longer occupy seats."""
        return self.status != self.CANCELLED

    def __str__(self):
        return self.reference
