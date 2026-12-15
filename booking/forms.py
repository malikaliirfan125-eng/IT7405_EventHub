"""Django forms. All widgets get Bootstrap 5 classes via BootstrapFormMixin."""
from decimal import Decimal

from django import forms
from django.utils import timezone

from .models import Attendee, Booking, Event, TicketTier
from .utils import bhd_to_fils, format_bhd

MAX_TICKETS_PER_BOOKING = 10
DATETIME_LOCAL = "%Y-%m-%dT%H:%M"


class BootstrapFormMixin:
    """Adds Bootstrap form-control / form-select classes to every widget."""

    def _apply_bootstrap(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, (forms.Select, forms.SelectMultiple)):
                css = "form-select"
            elif isinstance(widget, forms.CheckboxInput):
                css = "form-check-input"
            else:
                css = "form-control"
            widget.attrs["class"] = (widget.attrs.get("class", "") + " " + css).strip()


# --------------------------------------------------------------------------
# Attendees
# --------------------------------------------------------------------------
class AttendeeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Attendee
        fields = ["full_name", "email", "phone"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        clash = Attendee.objects.filter(email=email)
        if self.instance.pk:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise forms.ValidationError("An attendee with this email already exists.")
        return email

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip().replace(" ", "")
        if phone:
            digits = phone.lstrip("+")
            if not digits.isdigit() or len(digits) < 8:
                raise forms.ValidationError("Enter a valid phone number (at least 8 digits).")
        return phone


# --------------------------------------------------------------------------
# Events and ticket tiers
# --------------------------------------------------------------------------
class EventForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Event
        fields = ["title", "category", "description", "venue", "city", "starts_at"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DATETIME_LOCAL),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["starts_at"].input_formats = [DATETIME_LOCAL, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"]
        self._apply_bootstrap()

    def clean_starts_at(self):
        starts_at = self.cleaned_data["starts_at"]
        # New events must be in the future (existing events may be edited after they happen).
        if not self.instance.pk and starts_at <= timezone.now():
            raise forms.ValidationError("The start date and time must be in the future.")
        return starts_at


class TierForm(BootstrapFormMixin, forms.ModelForm):
    price_bhd = forms.DecimalField(
        label="Price per ticket (BHD, 0 = free)", min_value=0, max_digits=9, decimal_places=3
    )

    class Meta:
        model = TicketTier
        fields = ["name", "capacity"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["price_bhd"].initial = Decimal(self.instance.price_fils) / 1000
        self.fields["capacity"].min_value = 1
        self._apply_bootstrap()

    def clean_capacity(self):
        capacity = self.cleaned_data["capacity"]
        if capacity < 1:
            raise forms.ValidationError("Capacity must be at least 1.")
        if self.instance.pk and capacity < self.instance.sold:
            raise forms.ValidationError(
                f"{self.instance.sold} tickets are already sold; capacity cannot be lower than that."
            )
        return capacity

    def save(self, commit=True):
        tier = super().save(commit=False)
        tier.price_fils = bhd_to_fils(self.cleaned_data["price_bhd"])
        if commit:
            tier.save()
        return tier


class EventStatusForm(BootstrapFormMixin, forms.Form):
    """Only offers the statuses that are valid next steps for the event."""

    status = forms.ChoiceField(choices=[])

    def __init__(self, *args, event=None, **kwargs):
        super().__init__(*args, **kwargs)
        labels = dict(Event.STATUS_CHOICES)
        allowed = event.allowed_next_statuses if event else []
        self.fields["status"].choices = [(s, labels[s]) for s in allowed]
        self._apply_bootstrap()


# --------------------------------------------------------------------------
# Bookings
# --------------------------------------------------------------------------
class TierChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, tier):
        return f"{tier.name} - {format_bhd(tier.price_fils)} ({tier.remaining} left)"


class BookingForm(BootstrapFormMixin, forms.Form):
    """Pick an attendee, a tier of this event and a number of tickets."""

    attendee = forms.ModelChoiceField(queryset=Attendee.objects.all())
    tier = TierChoiceField(queryset=TicketTier.objects.none())
    quantity = forms.IntegerField(min_value=1, max_value=MAX_TICKETS_PER_BOOKING, initial=1)

    def __init__(self, *args, event, **kwargs):
        super().__init__(*args, **kwargs)
        self.event = event
        open_ids = [t.pk for t in TicketTier.objects.filter(event_id=event.pk) if t.remaining > 0]
        self.fields["tier"].queryset = (
            TicketTier.objects.filter(pk__in=open_ids) if open_ids else TicketTier.objects.none()
        )
        self._apply_bootstrap()

    def clean(self):
        cleaned = super().clean()
        if not self.event.is_bookable:
            raise forms.ValidationError("This event is not open for booking.")
        tier, qty = cleaned.get("tier"), cleaned.get("quantity")
        if tier and qty and qty > tier.remaining:
            raise forms.ValidationError(
                f"Only {tier.remaining} '{tier.name}' ticket(s) left; you asked for {qty}."
            )
        return cleaned


class BookingStatusForm(BootstrapFormMixin, forms.Form):
    """Only offers the statuses that are valid next steps for the booking."""

    status = forms.ChoiceField(choices=[])

    def __init__(self, *args, booking=None, **kwargs):
        super().__init__(*args, **kwargs)
        labels = dict(Booking.STATUS_CHOICES)
        allowed = booking.allowed_next_statuses if booking else []
        self.fields["status"].choices = [(s, labels[s]) for s in allowed]
        self._apply_bootstrap()
