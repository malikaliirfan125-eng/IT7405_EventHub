from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    # F1 events & tiers
    path("events/", views.event_list, name="event_list"),
    path("events/new/", views.event_create, name="event_create"),
    path("events/<int:pk>/", views.event_detail, name="event_detail"),
    path("events/<int:pk>/edit/", views.event_edit, name="event_edit"),
    path("events/<int:pk>/delete/", views.event_delete, name="event_delete"),
    path("events/<int:pk>/status/", views.event_change_status, name="event_change_status"),
    path("events/<int:event_id>/tiers/new/", views.tier_create, name="tier_create"),
    path("tiers/<int:pk>/edit/", views.tier_edit, name="tier_edit"),
    path("tiers/<int:pk>/delete/", views.tier_delete, name="tier_delete"),
    # F2 bookings
    path("events/<int:event_id>/book/", views.booking_create, name="booking_create"),
    path("bookings/", views.booking_list, name="booking_list"),
    path("bookings/<int:pk>/", views.booking_detail, name="booking_detail"),
    path("bookings/<int:pk>/status/", views.booking_change_status, name="booking_change_status"),
    # F3 attendees
    path("attendees/", views.attendee_list, name="attendee_list"),
    path("attendees/new/", views.attendee_create, name="attendee_create"),
    path("attendees/<int:pk>/", views.attendee_detail, name="attendee_detail"),
    path("attendees/<int:pk>/edit/", views.attendee_edit, name="attendee_edit"),
    path("attendees/<int:pk>/delete/", views.attendee_delete, name="attendee_delete"),
]
