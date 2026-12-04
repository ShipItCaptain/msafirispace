from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.bookings.models import Booking
from apps.listings.models import BnBListing

HOUSE_MANUAL_FIELDS = ('wifi_network_name', 'wifi_password', 'access_code', 'parking_instructions', 'special_instructions')


def _create_user(email, username):
    User = get_user_model()
    return User.objects.create_user(
        email=email, username=username, password='testpass123', first_name='Test', last_name='User',
    )


def _create_bnb_with_manual(host):
    return BnBListing.objects.create(
        host=host, title='Cozy BnB', city='Nairobi', country='Kenya', address='Nairobi West',
        price_per_night=Decimal('2500.00'), currency='KES', max_guests=3, is_active=True,
        wifi_network_name='CozyWifi', wifi_password='letmein123', access_code='4821',
        parking_instructions='Park behind the gate', special_instructions='Ring the bell twice',
    )


def _assert_manual_hidden(data):
    for field in HOUSE_MANUAL_FIELDS:
        assert field not in data, f'{field} should not be in the response'


def _assert_manual_visible(data):
    assert data['wifi_network_name'] == 'CozyWifi'
    assert data['wifi_password'] == 'letmein123'
    assert data['access_code'] == '4821'


@pytest.mark.django_db
def test_public_anonymous_view_never_sees_manual():
    host = _create_user('host1@example.com', 'host1')
    listing = _create_bnb_with_manual(host)
    client = APIClient()

    response = client.get(f'/api/v1/listings/bnb/{listing.id}/')
    assert response.status_code == 200
    _assert_manual_hidden(response.data)


@pytest.mark.django_db
def test_other_logged_in_guest_without_a_booking_does_not_see_manual():
    host = _create_user('host2@example.com', 'host2')
    stranger = _create_user('stranger@example.com', 'stranger')
    listing = _create_bnb_with_manual(host)
    client = APIClient()
    client.force_authenticate(user=stranger)

    response = client.get(f'/api/v1/listings/bnb/{listing.id}/')
    assert response.status_code == 200
    _assert_manual_hidden(response.data)


@pytest.mark.django_db
def test_host_always_sees_their_own_manual():
    host = _create_user('host3@example.com', 'host3')
    listing = _create_bnb_with_manual(host)
    client = APIClient()
    client.force_authenticate(user=host)

    response = client.get(f'/api/v1/listings/bnb/{listing.id}/')
    assert response.status_code == 200
    _assert_manual_visible(response.data)


@pytest.mark.django_db
def test_guest_with_pending_unpaid_booking_does_not_see_manual():
    host = _create_user('host4@example.com', 'host4')
    guest = _create_user('guest4@example.com', 'guest4')
    listing = _create_bnb_with_manual(host)
    Booking.objects.create(
        traveler=guest, bnb_listing=listing, check_in=date.today() + timedelta(days=5),
        check_out=date.today() + timedelta(days=7), nightly_price=Decimal('2500.00'), total_nights=2,
        total_amount=Decimal('5000.00'), status=Booking.BookingStatus.PENDING,
        payment_status=Booking.PaymentStatus.UNPAID, guest_full_name='Guest', guest_email=guest.email,
    )
    client = APIClient()
    client.force_authenticate(user=guest)

    response = client.get(f'/api/v1/listings/bnb/{listing.id}/')
    assert response.status_code == 200
    _assert_manual_hidden(response.data)


@pytest.mark.django_db
def test_guest_with_confirmed_and_paid_booking_sees_manual():
    host = _create_user('host5@example.com', 'host5')
    guest = _create_user('guest5@example.com', 'guest5')
    listing = _create_bnb_with_manual(host)
    Booking.objects.create(
        traveler=guest, bnb_listing=listing, check_in=date.today() + timedelta(days=5),
        check_out=date.today() + timedelta(days=7), nightly_price=Decimal('2500.00'), total_nights=2,
        total_amount=Decimal('5000.00'), status=Booking.BookingStatus.CONFIRMED,
        payment_status=Booking.PaymentStatus.PAID, guest_full_name='Guest', guest_email=guest.email,
    )
    client = APIClient()
    client.force_authenticate(user=guest)

    response = client.get(f'/api/v1/listings/bnb/{listing.id}/')
    assert response.status_code == 200
    _assert_manual_visible(response.data)

    # Also visible nested inside the booking detail response.
    booking = guest.bookings.get(bnb_listing=listing)
    booking_response = client.get(f'/api/v1/bookings/{booking.id}/')
    assert booking_response.status_code == 200
    _assert_manual_visible(booking_response.data['bnb_listing'])


@pytest.mark.django_db
def test_host_mark_paid_unlocks_manual_for_pay_at_premises_guest():
    host = _create_user('host6@example.com', 'host6')
    guest = _create_user('guest6@example.com', 'guest6')
    listing = _create_bnb_with_manual(host)
    booking = Booking.objects.create(
        traveler=guest, bnb_listing=listing, check_in=date.today() + timedelta(days=5),
        check_out=date.today() + timedelta(days=7), nightly_price=Decimal('2500.00'), total_nights=2,
        total_amount=Decimal('5000.00'), status=Booking.BookingStatus.CONFIRMED,
        payment_method=Booking.PaymentMethod.PAY_AT_PREMISES, payment_status=Booking.PaymentStatus.UNPAID,
        guest_full_name='Guest', guest_email=guest.email,
    )
    guest_client = APIClient()
    guest_client.force_authenticate(user=guest)

    # Confirmed but not yet marked paid -- still hidden.
    response = guest_client.get(f'/api/v1/listings/bnb/{listing.id}/')
    _assert_manual_hidden(response.data)

    host_client = APIClient()
    host_client.force_authenticate(user=host)
    mark_paid_response = host_client.post(f'/api/v1/bookings/{booking.id}/mark-paid/')
    assert mark_paid_response.status_code == 200, mark_paid_response.data

    response = guest_client.get(f'/api/v1/listings/bnb/{listing.id}/')
    _assert_manual_visible(response.data)


@pytest.mark.django_db
def test_mark_paid_rejects_online_bookings():
    host = _create_user('host7@example.com', 'host7')
    guest = _create_user('guest7@example.com', 'guest7')
    listing = _create_bnb_with_manual(host)
    booking = Booking.objects.create(
        traveler=guest, bnb_listing=listing, check_in=date.today() + timedelta(days=5),
        check_out=date.today() + timedelta(days=7), nightly_price=Decimal('2500.00'), total_nights=2,
        total_amount=Decimal('5000.00'), status=Booking.BookingStatus.CONFIRMED,
        payment_method=Booking.PaymentMethod.ONLINE, payment_status=Booking.PaymentStatus.UNPAID,
        guest_full_name='Guest', guest_email=guest.email,
    )
    client = APIClient()
    client.force_authenticate(user=host)

    response = client.post(f'/api/v1/bookings/{booking.id}/mark-paid/')
    assert response.status_code == 400


# --- encryption at rest ---------------------------------------------------

@pytest.mark.django_db
def test_wifi_password_and_access_code_are_encrypted_in_the_database():
    from django.db import connection

    host = _create_user('host8@example.com', 'host8')
    listing = _create_bnb_with_manual(host)

    # Bypass the ORM (which transparently decrypts via from_db) to see
    # exactly what's actually sitting in the database column.
    with connection.cursor() as cursor:
        cursor.execute(
            f'SELECT wifi_password, access_code FROM {BnBListing._meta.db_table} WHERE id = %s', [listing.id]
        )
        raw_wifi_password, raw_access_code = cursor.fetchone()
    assert raw_wifi_password != 'letmein123'
    assert raw_access_code != '4821'

    # But transparently decrypted the moment the app loads the row again.
    reloaded = BnBListing.objects.get(pk=listing.id)
    assert reloaded.wifi_password == 'letmein123'
    assert reloaded.access_code == '4821'


@pytest.mark.django_db
def test_updating_an_unrelated_field_does_not_corrupt_the_encrypted_value():
    host = _create_user('host9@example.com', 'host9')
    listing = _create_bnb_with_manual(host)

    reloaded = BnBListing.objects.get(pk=listing.id)
    reloaded.price_per_night = Decimal('3000.00')
    reloaded.save()

    reloaded_again = BnBListing.objects.get(pk=listing.id)
    assert reloaded_again.wifi_password == 'letmein123'
    assert reloaded_again.access_code == '4821'


# --- auto-lock after checkout / host reopen -------------------------------

@pytest.mark.django_db
def test_manual_locks_automatically_the_day_after_checkout():
    host = _create_user('host10@example.com', 'host10')
    guest = _create_user('guest10@example.com', 'guest10')
    listing = _create_bnb_with_manual(host)
    Booking.objects.create(
        traveler=guest, bnb_listing=listing, check_in=date.today() - timedelta(days=5),
        check_out=date.today() - timedelta(days=1), nightly_price=Decimal('2500.00'), total_nights=4,
        total_amount=Decimal('10000.00'), status=Booking.BookingStatus.CONFIRMED,
        payment_status=Booking.PaymentStatus.PAID, guest_full_name='Guest', guest_email=guest.email,
    )
    client = APIClient()
    client.force_authenticate(user=guest)

    response = client.get(f'/api/v1/listings/bnb/{listing.id}/')
    assert response.status_code == 200
    _assert_manual_hidden(response.data)


@pytest.mark.django_db
def test_manual_still_visible_on_checkout_day_itself():
    host = _create_user('host11@example.com', 'host11')
    guest = _create_user('guest11@example.com', 'guest11')
    listing = _create_bnb_with_manual(host)
    Booking.objects.create(
        traveler=guest, bnb_listing=listing, check_in=date.today() - timedelta(days=2),
        check_out=date.today(), nightly_price=Decimal('2500.00'), total_nights=2,
        total_amount=Decimal('5000.00'), status=Booking.BookingStatus.CONFIRMED,
        payment_status=Booking.PaymentStatus.PAID, guest_full_name='Guest', guest_email=guest.email,
    )
    client = APIClient()
    client.force_authenticate(user=guest)

    response = client.get(f'/api/v1/listings/bnb/{listing.id}/')
    _assert_manual_visible(response.data)


@pytest.mark.django_db
def test_host_can_reopen_manual_after_checkout():
    host = _create_user('host12@example.com', 'host12')
    guest = _create_user('guest12@example.com', 'guest12')
    listing = _create_bnb_with_manual(host)
    booking = Booking.objects.create(
        traveler=guest, bnb_listing=listing, check_in=date.today() - timedelta(days=5),
        check_out=date.today() - timedelta(days=1), nightly_price=Decimal('2500.00'), total_nights=4,
        total_amount=Decimal('10000.00'), status=Booking.BookingStatus.CONFIRMED,
        payment_status=Booking.PaymentStatus.PAID, guest_full_name='Guest', guest_email=guest.email,
    )
    guest_client = APIClient()
    guest_client.force_authenticate(user=guest)
    _assert_manual_hidden(guest_client.get(f'/api/v1/listings/bnb/{listing.id}/').data)

    host_client = APIClient()
    host_client.force_authenticate(user=host)
    reopen_response = host_client.post(f'/api/v1/bookings/{booking.id}/reopen-house-manual/')
    assert reopen_response.status_code == 200, reopen_response.data

    _assert_manual_visible(guest_client.get(f'/api/v1/listings/bnb/{listing.id}/').data)


@pytest.mark.django_db
def test_reopen_is_scoped_to_the_one_booking_not_every_past_guest():
    host = _create_user('host13@example.com', 'host13')
    guest_a = _create_user('guesta13@example.com', 'guesta13')
    guest_b = _create_user('guestb13@example.com', 'guestb13')
    listing = _create_bnb_with_manual(host)
    booking_a = Booking.objects.create(
        traveler=guest_a, bnb_listing=listing, check_in=date.today() - timedelta(days=5),
        check_out=date.today() - timedelta(days=1), nightly_price=Decimal('2500.00'), total_nights=4,
        total_amount=Decimal('10000.00'), status=Booking.BookingStatus.CONFIRMED,
        payment_status=Booking.PaymentStatus.PAID, guest_full_name='Guest A', guest_email=guest_a.email,
    )
    Booking.objects.create(
        traveler=guest_b, bnb_listing=listing, check_in=date.today() - timedelta(days=10),
        check_out=date.today() - timedelta(days=8), nightly_price=Decimal('2500.00'), total_nights=2,
        total_amount=Decimal('5000.00'), status=Booking.BookingStatus.CONFIRMED,
        payment_status=Booking.PaymentStatus.PAID, guest_full_name='Guest B', guest_email=guest_b.email,
    )

    host_client = APIClient()
    host_client.force_authenticate(user=host)
    host_client.post(f'/api/v1/bookings/{booking_a.id}/reopen-house-manual/')

    guest_a_client = APIClient()
    guest_a_client.force_authenticate(user=guest_a)
    _assert_manual_visible(guest_a_client.get(f'/api/v1/listings/bnb/{listing.id}/').data)

    guest_b_client = APIClient()
    guest_b_client.force_authenticate(user=guest_b)
    _assert_manual_hidden(guest_b_client.get(f'/api/v1/listings/bnb/{listing.id}/').data)


@pytest.mark.django_db
def test_reopen_house_manual_rejects_non_host():
    host = _create_user('host14@example.com', 'host14')
    stranger = _create_user('stranger14@example.com', 'stranger14')
    guest = _create_user('guest14@example.com', 'guest14')
    listing = _create_bnb_with_manual(host)
    booking = Booking.objects.create(
        traveler=guest, bnb_listing=listing, check_in=date.today() - timedelta(days=5),
        check_out=date.today() - timedelta(days=1), nightly_price=Decimal('2500.00'), total_nights=4,
        total_amount=Decimal('10000.00'), status=Booking.BookingStatus.CONFIRMED,
        payment_status=Booking.PaymentStatus.PAID, guest_full_name='Guest', guest_email=guest.email,
    )
    client = APIClient()
    client.force_authenticate(user=stranger)

    response = client.post(f'/api/v1/bookings/{booking.id}/reopen-house-manual/')
    assert response.status_code == 403
