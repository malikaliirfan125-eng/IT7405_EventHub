"""
Views (the "V" in Django's Model-View-Template pattern).

Functionalities implemented (Task 1):
  F1  Event & ticket-tier management with a publish/cancel workflow
  F2  Ticket booking with live seat availability (no overselling)
  F3  Attendee management and booking status (check-in / cancellation)
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import (
    AttendeeForm,
    BookingForm,
    BookingStatusForm,
    EventForm,
    EventStatusForm,
    TierForm,
)
from .models import Attendee, Booking, Event, TicketTier
from .services import adjust_sold


# --------------------------------------------------------------------------
# Dashboard
# --------------------------------------------------------------------------
@login_required
def dashboard(request):
    now = timezone.now()
    live = list(Booking.objects.exclude(status=Booking.CANCELLED))
    published_ids = {e.pk for e in Event.objects.filter(status=Event.PUBLISHED)}
    almost_full = [
        t for t in TicketTier.objects.all()
        if t.event_id in published_ids and 0 < t.remaining <= 10
    ]
    context = {
        "event_counts": [(label, Event.objects.filter(status=code).count(), code)
                         for code, label in Event.STATUS_CHOICES],
        "attendee_count": Attendee.objects.count(),
        "tickets_sold": sum(b.quantity for b in live),
        "revenue_fils": sum(b.total_fils for b in live),
        "upcoming": list(Event.objects.filter(status=Event.PUBLISHED, starts_at__gte=now)
                         .order_by("starts_at")[:5]),
        "almost_full": almost_full,
        "recent_bookings": list(Booking.objects.all()[:5]),
    }
    return render(request, "booking/dashboard.html", context)


# --------------------------------------------------------------------------
# F1 - Events and ticket tiers
# --------------------------------------------------------------------------
@login_required
def event_list(request):
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    status = request.GET.get("status", "")
    events = Event.objects.all()
    if query:
        events = events.filter(title__icontains=query)
    if category in dict(Event.CATEGORY_CHOICES):
        events = events.filter(category=category)
    if status in dict(Event.STATUS_CHOICES):
        events = events.filter(status=status)
    events = list(events)
    tiers_by_event = {}
    for tier in TicketTier.objects.all():
        tiers_by_event.setdefault(tier.event_id, []).append(tier)
    rows = []
    for ev in events:
        tiers = tiers_by_event.get(ev.pk, [])
        capacity = sum(t.capacity for t in tiers)
        sold = sum(t.sold for t in tiers)
        rows.append({"event": ev, "capacity": capacity, "sold": sold,
                     "percent": int(100 * sold / capacity) if capacity else 0})
    return render(request, "booking/event_list.html", {
        "rows": rows, "query": query, "category": category, "status": status,
        "categories": Event.CATEGORY_CHOICES, "statuses": Event.STATUS_CHOICES})


@login_required
def event_detail(request, pk):
    event = get_object_or_404(Event, pk=pk)
    tiers = list(event.tiers.all())
    bookings = list(event.bookings.all())
    live = [b for b in bookings if b.holds_seats]
    attendees = {a.pk: a for a in Attendee.objects.all()}
    tier_names = {t.pk: t.name for t in tiers}
    context = {
        "event": event,
        "tiers": tiers,
        "rows": [(b, attendees.get(b.attendee_id), tier_names.get(b.tier_id, "?")) for b in bookings],
        "tickets_sold": sum(b.quantity for b in live),
        "revenue_fils": sum(b.total_fils for b in live),
        "status_form": EventStatusForm(event=event) if event.allowed_next_statuses else None,
        "booking_form": BookingForm(event=event) if event.is_bookable else None,
    }
    return render(request, "booking/event_detail.html", context)


@login_required
def event_create(request):
    form = EventForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        event = form.save()
        messages.success(request, f"Event '{event.title}' created as a draft. Add ticket tiers, then publish it.")
        return redirect("event_detail", pk=event.pk)
    return render(request, "booking/form.html", {
        "form": form, "title": "Create event", "cancel_url": "event_list"})


@login_required
def event_edit(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if event.status == Event.CANCELLED:
        messages.warning(request, "Cancelled events can no longer be edited.")
        return redirect("event_detail", pk=pk)
    form = EventForm(request.POST or None, instance=event)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Event updated.")
        return redirect("event_detail", pk=pk)
    return render(request, "booking/form.html", {
        "form": form, "title": f"Edit {event.title}",
        "cancel_url": "event_detail", "cancel_arg": event.pk})


@login_required
def event_delete(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if event.bookings.exists():
        messages.error(request, "This event has bookings. Cancel the event instead of deleting it.")
        return redirect("event_detail", pk=pk)
    if request.method == "POST":
        title = event.title
        event.delete()
        messages.success(request, f"Event '{title}' and its ticket tiers were deleted.")
        return redirect("event_list")
    return render(request, "booking/confirm_delete.html", {
        "object_name": event.title, "warning": "This also deletes all of its ticket tiers.",
        "cancel_url": "event_detail", "cancel_arg": event.pk})


@login_required
def event_change_status(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if request.method == "POST":
        form = EventStatusForm(request.POST, event=event)
        if form.is_valid():
            new_status = form.cleaned_data["status"]
            if new_status == Event.PUBLISHED and not event.tiers.exists():
                messages.error(request, "Add at least one ticket tier before publishing.")
                return redirect("event_detail", pk=pk)
            released = 0
            if new_status == Event.CANCELLED:
                # Cancelling an event cancels its confirmed bookings and frees their seats.
                for booking in event.bookings.filter(status=Booking.CONFIRMED):
                    adjust_sold(booking.tier_id, -booking.quantity)
                    booking.status = Booking.CANCELLED
                    booking.save()
                    released += 1
            event.status = new_status
            event.save()
            msg = f"Event is now {event.get_status_display().lower()}."
            if released:
                msg += f" {released} booking(s) were cancelled."
            messages.success(request, msg)
        else:
            messages.error(request, "That status change is not allowed.")
    return redirect("event_detail", pk=pk)


@login_required
def tier_create(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    if event.status == Event.CANCELLED:
        messages.warning(request, "Cannot add tiers to a cancelled event.")
        return redirect("event_detail", pk=event.pk)
    form = TierForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        tier = form.save(commit=False)
        tier.event = event
        tier.save()
        messages.success(request, f"Tier '{tier.name}' added.")
        return redirect("event_detail", pk=event.pk)
    return render(request, "booking/form.html", {
        "form": form, "title": f"Add ticket tier to {event.title}",
        "cancel_url": "event_detail", "cancel_arg": event.pk})


@login_required
def tier_edit(request, pk):
    tier = get_object_or_404(TicketTier, pk=pk)
    form = TierForm(request.POST or None, instance=tier)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Tier updated.")
        return redirect("event_detail", pk=tier.event_id)
    return render(request, "booking/form.html", {
        "form": form, "title": f"Edit tier '{tier.name}'",
        "cancel_url": "event_detail", "cancel_arg": tier.event_id})


@login_required
def tier_delete(request, pk):
    tier = get_object_or_404(TicketTier, pk=pk)
    event_id = tier.event_id
    if tier.bookings.exists():
        messages.error(request, "This tier has bookings and cannot be deleted.")
        return redirect("event_detail", pk=event_id)
    if request.method == "POST":
        tier.delete()
        messages.success(request, "Tier deleted.")
        return redirect("event_detail", pk=event_id)
    return render(request, "booking/confirm_delete.html", {
        "object_name": tier.name, "warning": "Tickets of this tier will no longer be offered.",
        "cancel_url": "event_detail", "cancel_arg": event_id})


# --------------------------------------------------------------------------
# F2 - Bookings
# --------------------------------------------------------------------------
@login_required
def booking_create(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    if not event.is_bookable:
        messages.warning(request, "This event is not open for booking.")
        return redirect("event_detail", pk=event.pk)
    if request.method != "POST":
        return redirect("event_detail", pk=event.pk)
    form = BookingForm(request.POST, event=event)
    if form.is_valid():
        tier = form.cleaned_data["tier"]
        qty = form.cleaned_data["quantity"]
        attendee = form.cleaned_data["attendee"]
        # Reserve the seats first (compare-and-set). If it fails nobody is charged.
        if not adjust_sold(tier.pk, qty):
            messages.error(request, "Those seats were just taken by another booking. Please try again.")
            return redirect("event_detail", pk=event.pk)
        booking = Booking.objects.create(
            attendee=attendee, event=event, tier=tier,
            quantity=qty, unit_price_fils=tier.price_fils)
        messages.success(request, f"Booked {qty} x {tier.name} for {attendee.full_name}. Reference {booking.reference}.")
        fresh = TicketTier.objects.get(pk=tier.pk)
        if fresh.is_sold_out:
            messages.warning(request, f"'{tier.name}' is now sold out.")
        return redirect("booking_detail", pk=booking.pk)
    for error in form.non_field_errors():
        messages.error(request, error)
    for field, errors in form.errors.items():
        if field != "__all__":
            messages.error(request, f"{field.capitalize()}: {' '.join(errors)}")
    return redirect("event_detail", pk=event.pk)


@login_required
def booking_list(request):
    status = request.GET.get("status", "")
    query = request.GET.get("q", "").strip().upper()
    bookings = Booking.objects.all()
    if status in dict(Booking.STATUS_CHOICES):
        bookings = bookings.filter(status=status)
    if query:
        bookings = bookings.filter(reference__icontains=query)
    events = {e.pk: e for e in Event.objects.all()}
    attendees = {a.pk: a for a in Attendee.objects.all()}
    rows = [(b, events.get(b.event_id), attendees.get(b.attendee_id)) for b in bookings[:200]]
    return render(request, "booking/booking_list.html", {
        "rows": rows, "status": status, "query": query,
        "status_choices": Booking.STATUS_CHOICES})


@login_required
def booking_detail(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    return render(request, "booking/booking_detail.html", {
        "booking": booking, "event": booking.event, "attendee": booking.attendee,
        "tier": booking.tier,
        "status_form": BookingStatusForm(booking=booking) if booking.allowed_next_statuses else None})


@login_required
def booking_change_status(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if request.method == "POST":
        form = BookingStatusForm(request.POST, booking=booking)
        if form.is_valid():
            new_status = form.cleaned_data["status"]
            if new_status == Booking.CANCELLED:
                adjust_sold(booking.tier_id, -booking.quantity)  # give the seats back
            if new_status == Booking.CHECKED_IN:
                if booking.event.status != Event.PUBLISHED:
                    messages.error(request, "Only bookings for published events can be checked in.")
                    return redirect("booking_detail", pk=pk)
                booking.checked_in_at = timezone.now()
            booking.status = new_status
            booking.save()
            messages.success(request, f"Booking {booking.reference} is now {booking.get_status_display().lower()}.")
        else:
            messages.error(request, "That status change is not allowed.")
    return redirect("booking_detail", pk=pk)


# --------------------------------------------------------------------------
# F3 - Attendees
# --------------------------------------------------------------------------
@login_required
def attendee_list(request):
    query = request.GET.get("q", "").strip()
    attendees = Attendee.objects.all()
    if query:
        attendees = attendees.filter(full_name__icontains=query)
    return render(request, "booking/attendee_list.html", {"attendees": attendees, "query": query})


@login_required
def attendee_detail(request, pk):
    attendee = get_object_or_404(Attendee, pk=pk)
    events = {e.pk: e for e in Event.objects.all()}
    rows = [(b, events.get(b.event_id)) for b in attendee.bookings.all()]
    return render(request, "booking/attendee_detail.html", {"attendee": attendee, "rows": rows})


@login_required
def attendee_create(request):
    form = AttendeeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        attendee = form.save()
        messages.success(request, f"Attendee '{attendee.full_name}' added.")
        return redirect("attendee_detail", pk=attendee.pk)
    return render(request, "booking/form.html", {
        "form": form, "title": "Add attendee", "cancel_url": "attendee_list"})


@login_required
def attendee_edit(request, pk):
    attendee = get_object_or_404(Attendee, pk=pk)
    form = AttendeeForm(request.POST or None, instance=attendee)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Attendee updated.")
        return redirect("attendee_detail", pk=pk)
    return render(request, "booking/form.html", {
        "form": form, "title": f"Edit {attendee.full_name}",
        "cancel_url": "attendee_detail", "cancel_arg": attendee.pk})


@login_required
def attendee_delete(request, pk):
    attendee = get_object_or_404(Attendee, pk=pk)
    if attendee.bookings.exclude(status=Booking.CANCELLED).exists():
        messages.error(request, "This attendee has active bookings. Cancel them first.")
        return redirect("attendee_detail", pk=pk)
    if request.method == "POST":
        name = attendee.full_name
        attendee.delete()
        messages.success(request, f"Attendee '{name}' was deleted.")
        return redirect("attendee_list")
    return render(request, "booking/confirm_delete.html", {
        "object_name": attendee.full_name,
        "warning": "Their cancelled bookings are deleted too.",
        "cancel_url": "attendee_detail", "cancel_arg": attendee.pk})
