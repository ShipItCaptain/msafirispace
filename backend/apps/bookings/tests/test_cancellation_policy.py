from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from apps.bookings.models import Booking
from apps.listings.models import BnBListing, compute_cancellation_refund_percentage
from apps.payments.models import Payment


def _create_user(email, username):
    User = get_user_model()
    return User.objects.create_user(
        email=email, username=username, password='testpass123',
        first_name='Test', last_name='User',
    )


def _create_bnb(host, **overrides):
    data = {
        'host': host, 'title': 'Cozy BnB', 'city': 'Nairobi', 'country': 'Kenya',
        'address': 'Nairobi West', 'price_per_night': Decimal('2500.00'), 'currency': 'KES',
        'max_guests': 3, 'minimum_nights': 1, 'maximum_nights': 7, 'is_active': True,
    }
    data.update(overrides)
    return BnBListing.objects.create(**data)


# --- pure refund math -------------------------------------------------

def test_easy_stay_refund_boundaries():
    args = ('easy_stay', 3, None, 80, None)
    assert compute_cancellation_refund_percentage(*args, hours_before_checkin=73) == 80
    assert compute_cancellation_refund_percentage(*args, hours_before_checkin=72) == 80
    assert compute_cancellation_refund_percentage(*args, hours_before_checkin=71) == 0


def test_fair_stay_three_bands():
    args = ('fair_stay', 5, 1, 90, 40)
    assert compute_cancellation_refund_percentage(*args, hours_before_checkin=5 * 24) == 90
    assert compute_cancellation_refund_percentage(*args, hours_before_checkin=3 * 24) == 40
    assert compute_cancellation_refund_percentage(*args, hours_before_checkin=23) == 0


def test_fixed_stay_refund_boundaries():
    args = ('fixed_stay', 7, None, 50, None)
    assert compute_cancellation_refund_percentage(*args, hours_before_checkin=7 * 24) == 50
    assert compute_cancellation_refund_percentage(*args, hours_before_checkin=6 * 24) == 0


# --- model validation ---------------------------------------------------

@pytest.mark.django_db
def test_fair_stay_requires_second_cutoff_smaller_than_first():
    host = _create_user('host1@example.com', 'host1')
    listing = _create_bnb(
        host, cancellation_policy=BnBListing.CancellationPolicy.FAIR_STAY,
        cancellation_cutoff_days=5, cancellation_second_cutoff_days=5,
    )
    with pytest.raises(Exception):
        listing.full_clean()


@pytest.mark.django_db
def test_fair_stay_requires_second_refund_percentage_smaller_than_first():
    host = _create_user('host1b@example.com', 'host1b')
    listing = _create_bnb(
        host, cancellation_policy=BnBListing.CancellationPolicy.FAIR_STAY,
        cancellation_cutoff_days=5, cancellation_second_cutoff_days=1,
        cancellation_refund_percentage=60, cancellation_second_refund_percentage=60,
    )
    with pytest.raises(Exception):
        listing.full_clean()


# --- snapshot at booking creation ---------------------------------------

@pytest.mark.django_db
def test_booking_snapshots_listing_cancellation_policy():
    host = _create_user('host2@example.com', 'host2')
    traveler = _create_user('guest2@example.com', 'guest2')
    listing = _create_bnb(
        host, cancellation_policy=BnBListing.CancellationPolicy.EASY_STAY,
        cancellation_cutoff_days=2, cancellation_second_cutoff_days=None,
    )
    client = APIClient()
    client.force_authenticate(user=traveler)
    check_in = date.today() + timedelta(days=10)
    check_out = check_in + timedelta(days=2)

    response = client.post('/api/v1/bookings/', {
        'bnb_listing_id': listing.id, 'check_in': check_in.isoformat(), 'check_out': check_out.isoformat(),
        'num_adults': 1, 'guest_full_name': 'Guest', 'guest_email': traveler.email,
        'payment_method': 'online',
    }, format='json')
    assert response.status_code == 201, response.data
    # The serializer must actually expose these, not just store them --
    # caught a real bug where they were snapshotted correctly but silently
    # missing from every Booking API response.
    assert response.data['cancellation_policy'] == 'easy_stay'
    assert response.data['cancellation_cutoff_days'] == 2
    assert response.data['cancellation_refund_percentage'] == 100

    booking = Booking.objects.get(pk=response.data['id'])
    assert booking.cancellation_policy == 'easy_stay'
    assert booking.cancellation_cutoff_days == 2

    # Editing the listing afterward must not retroactively change the booking.
    listing.cancellation_cutoff_days = 20
    listing.save()
    booking.refresh_from_db()
    assert booking.cancellation_cutoff_days == 2


# --- cancel_booking refund flow ------------------------------------------

def _booking_for_cancel(
    host, traveler, *, policy, cutoff, second_cutoff, check_in, refund_pct=100, second_refund_pct=None
):
    listing = _create_bnb(
        host, cancellation_policy=policy,
        cancellation_cutoff_days=cutoff, cancellation_second_cutoff_days=second_cutoff,
        cancellation_refund_percentage=refund_pct, cancellation_second_refund_percentage=second_refund_pct,
        check_in_time='15:00:00',
    )
    booking = Booking.objects.create(
        traveler=traveler, bnb_listing=listing, check_in=check_in, check_out=check_in + timedelta(days=2),
        nightly_price=Decimal('2500.00'), total_nights=2, total_amount=Decimal('5000.00'),
        status=Booking.BookingStatus.CONFIRMED, payment_method=Booking.PaymentMethod.ONLINE,
        payment_status=Booking.PaymentStatus.PAID, guest_full_name='Guest', guest_email=traveler.email,
        cancellation_policy=policy, cancellation_cutoff_days=cutoff, cancellation_second_cutoff_days=second_cutoff,
        cancellation_refund_percentage=refund_pct, cancellation_second_refund_percentage=second_refund_pct,
    )
    Payment.objects.create(
        booking=booking, traveler=traveler, gateway=Payment.Gateway.PAYSTACK, amount=Decimal('5000.00'),
        currency='KES', status=Payment.Status.SUCCESS, reference='PAY123', provider_reference='PSK123',
    )
    return booking


@pytest.mark.django_db
@patch('apps.bookings.views.paystack_client.refund_transaction')
def test_cancel_within_full_refund_window_refunds_everything(mock_refund):
    mock_refund.return_value = {'id': 999}
    host = _create_user('host3@example.com', 'host3')
    traveler = _create_user('guest3@example.com', 'guest3')
    booking = _booking_for_cancel(
        host, traveler, policy='easy_stay', cutoff=2, second_cutoff=None,
        check_in=(timezone.localdate() + timedelta(days=10)),
    )
    client = APIClient()
    client.force_authenticate(user=traveler)

    response = client.post(f'/api/v1/bookings/{booking.id}/cancel/')
    assert response.status_code == 200, response.data
    assert response.data['refund_status'] == 'success'
    assert Decimal(str(response.data['refund_amount'])) == Decimal('5000.00')
    booking.refresh_from_db()
    assert booking.status == Booking.BookingStatus.CANCELLED
    assert booking.refund_percentage == 100
    assert booking.refund_amount == Decimal('5000.00')
    assert booking.refund_status == Booking.RefundStatus.SUCCESS
    mock_refund.assert_called_once_with('PSK123', amount=Decimal('5000.00'))


@pytest.mark.django_db
@patch('apps.bookings.views.paystack_client.refund_transaction')
def test_cancel_too_late_gets_no_refund_and_skips_paystack_call(mock_refund):
    host = _create_user('host4@example.com', 'host4')
    traveler = _create_user('guest4@example.com', 'guest4')
    booking = _booking_for_cancel(
        host, traveler, policy='fixed_stay', cutoff=7, second_cutoff=None,
        check_in=(timezone.localdate() + timedelta(days=1)),
    )
    client = APIClient()
    client.force_authenticate(user=traveler)

    response = client.post(f'/api/v1/bookings/{booking.id}/cancel/')
    assert response.status_code == 200, response.data
    booking.refresh_from_db()
    assert booking.status == Booking.BookingStatus.CANCELLED
    assert booking.refund_percentage == 0
    assert booking.refund_amount == Decimal('0.00')
    assert booking.refund_status == Booking.RefundStatus.NONE
    mock_refund.assert_not_called()


@pytest.mark.django_db
def test_cancellation_preview_matches_actual_cancel_amount():
    host = _create_user('host5@example.com', 'host5')
    traveler = _create_user('guest5@example.com', 'guest5')
    booking = _booking_for_cancel(
        host, traveler, policy='fair_stay', cutoff=5, second_cutoff=1,
        refund_pct=100, second_refund_pct=50,
        check_in=(timezone.localdate() + timedelta(days=3)),
    )
    client = APIClient()
    client.force_authenticate(user=traveler)

    preview = client.get(f'/api/v1/bookings/{booking.id}/cancellation-preview/')
    assert preview.status_code == 200, preview.data
    assert preview.data['refund_percentage'] == 50
    assert Decimal(str(preview.data['refund_amount'])) == Decimal('2500.00')


# --- apply-to-all-listings shortcut --------------------------------------

@pytest.mark.django_db
def test_apply_cancellation_policy_to_all_listings():
    host = _create_user('host6@example.com', 'host6')
    other_host = _create_user('host7@example.com', 'host7')
    source = _create_bnb(
        host, title='A', cancellation_policy='easy_stay', cancellation_cutoff_days=3, cancellation_second_cutoff_days=None,
    )
    sibling = _create_bnb(
        host, title='B', cancellation_policy='fair_stay', cancellation_cutoff_days=5, cancellation_second_cutoff_days=1,
    )
    not_mine = _create_bnb(
        other_host, title='C', cancellation_policy='fair_stay', cancellation_cutoff_days=5, cancellation_second_cutoff_days=1,
    )
    client = APIClient()
    client.force_authenticate(user=host)

    response = client.post(f'/api/v1/listings/bnb/{source.id}/apply-cancellation-policy-to-all/')
    assert response.status_code == 200, response.data
    assert response.data['updated_listings'] == 1

    sibling.refresh_from_db()
    not_mine.refresh_from_db()
    assert sibling.cancellation_policy == 'easy_stay'
    assert sibling.cancellation_cutoff_days == 3
    assert not_mine.cancellation_policy == 'fair_stay'  # untouched, not this host's listing

    host.bnb_profile.refresh_from_db()
    assert host.bnb_profile.default_cancellation_policy == 'easy_stay'
