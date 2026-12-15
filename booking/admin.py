from django.contrib import admin

from .models import Attendee, Booking, Event, TicketTier


class TicketTierInline(admin.TabularInline):
    model = TicketTier
    extra = 0


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "venue", "city", "starts_at", "status")
    list_filter = ("status", "category", "city")
    search_fields = ("title", "venue")
    inlines = [TicketTierInline]


@admin.register(Attendee)
class AttendeeAdmin(admin.ModelAdmin):
    list_display = ("full_name", "email", "phone", "created_at")
    search_fields = ("full_name", "email")


@admin.register(TicketTier)
class TicketTierAdmin(admin.ModelAdmin):
    list_display = ("name", "event", "price_fils", "capacity", "sold")
    list_filter = ("event",)


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("reference", "attendee", "event", "tier", "quantity", "status", "booked_at")
    list_filter = ("status",)
    search_fields = ("reference",)
    readonly_fields = ("reference",)
