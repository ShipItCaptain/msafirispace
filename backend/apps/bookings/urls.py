from django.urls import path
from .views import (
    BookingListCreateView,
    BookingDetailView,
    cancel_booking,
    cancellation_preview,
    confirm_pay_at_premises,
    create_multi_room_booking,
    MyBookingsListView,
    HostBookingsListView,
    host_mark_paid,
    host_reopen_house_manual,
    host_update_booking_status,
)

app_name = 'bookings'

urlpatterns = [
    path('', BookingListCreateView.as_view(), name='booking-list-create'),
    path('multi-room/', create_multi_room_booking, name='booking-multi-room-create'),
    path('my-bookings/', MyBookingsListView.as_view(), name='booking-my-list'),
    path('host/', HostBookingsListView.as_view(), name='booking-host-list'),
    path('<int:pk>/', BookingDetailView.as_view(), name='booking-detail'),
    path('<int:pk>/cancel/', cancel_booking, name='booking-cancel'),
    path('<int:pk>/cancellation-preview/', cancellation_preview, name='booking-cancellation-preview'),
    path('<int:pk>/host-status/', host_update_booking_status, name='booking-host-status'),
    path('<int:pk>/mark-paid/', host_mark_paid, name='booking-mark-paid'),
    path('<int:pk>/reopen-house-manual/', host_reopen_house_manual, name='booking-reopen-house-manual'),
    path('<int:pk>/confirm-pay-at-premises/', confirm_pay_at_premises, name='booking-confirm-pay-at-premises'),
]
