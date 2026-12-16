from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.bookings.models import Booking, BookingItem
from apps.listings.models import BnBListing, Hotel, RoomAvailability, RoomType
from apps.notifications.models import Notification


@pytest.fixture
def user_model():
    return get_user_model()


def _create_user(user_model, username, email):
    return user_model.objects.create_user(
        username=username,
        email=email,
        password='testpass123',
        first_name='Test',
        last_name='User',
    )


def _create_hotel_with_room(host):
    hotel = Hotel.objects.create(
        host=host,
        name='Host Hotel',
        description='desc',
        short_description='short',
        star_rating=3,
        address='Wote',
        city='Wote',
        country='Kenya',
    )
    room = RoomType.objects.create(
        hotel=hotel,
        name='Standard Room',
        category='standard',
        base_price=Decimal('4500.00'),
        max_occupancy=2,
        max_adults=2,
        max_children=0,
    )
    return hotel, room


def _create_bnb(host):
    return BnBListing.objects.create(
        host=host,
        title='Host BnB',
        city='Nairobi',
        country='Kenya',
        address='Nairobi',
        price_per_night=Decimal('3000.00'),
        max_guests=2,
        minimum_nights=1,
        maximum_nights=10,
    )


@pytest.mark.django_db
def test_host_bookings_list_includes_hotel_and_bnb_bookings(user_model):
    host = _create_user(user_model, 'host_dash', 'hostdash@example.com')
    traveler = _create_user(user_model, 'trav_dash', 'travdash@example.com')
    hotel, room = _create_hotel_with_room(host)
    bnb = _create_bnb(host)

    check_in = date.today() + timedelta(days=2)
    check_out = check_in + timedelta(days=2)

    Booking.objects.create(
        traveler=traveler,
        hotel=hotel,
        room_type=room,
        check_in=check_in,
        check_out=check_out,
        num_adults=1,
        num_children=0,
        nightly_price=room.base_price,
        currency='KES',
        total_nights=2,
        total_amount=Decimal('9000.00'),
        guest_full_name='Traveler One',
        guest_email=traveler.email,
        guest_phone='+254700000000',
        status=Booking.BookingStatus.PENDING,
    )

    Booking.objects.create(
        traveler=traveler,
        bnb_listing=bnb,
        check_in=check_in,
        check_out=check_out,
        num_adults=1,
        num_children=0,
        nightly_price=bnb.price_per_night,
        currency='KES',
        total_nights=2,
        total_amount=Decimal('6000.00'),
        guest_full_name='Traveler One',
        guest_email=traveler.email,
        guest_phone='+254700000000',
        status=Booking.BookingStatus.CONFIRMED,
    )

    client = APIClient()
    client.force_authenticate(user=host)

    response = client.get('/api/v1/bookings/host/')
    assert response.status_code == 200
    payload = response.json()
    results = payload.get('results', payload)
    assert len(results) == 2
    booking_types = {item['booking_type'] for item in results}
    assert booking_types == {'hotel', 'bnb'}


@pytest.mark.django_db
def test_host_can_update_owned_booking_status(user_model):
    host = _create_user(user_model, 'host_update', 'hostupdate@example.com')
    traveler = _create_user(user_model, 'trav_update', 'travupdate@example.com')
    hotel, room = _create_hotel_with_room(host)

    booking = Booking.objects.create(
        traveler=traveler,
        hotel=hotel,
        room_type=room,
        check_in=date.today() + timedelta(days=3),
        check_out=date.today() + timedelta(days=4),
        num_adults=1,
        num_children=0,
        nightly_price=room.base_price,
        currency='KES',
        total_nights=1,
        total_amount=room.base_price,
        guest_full_name='Traveler Two',
        guest_email=traveler.email,
        guest_phone='+254711111111',
        status=Booking.BookingStatus.PENDING,
    )

    client = APIClient()
    client.force_authenticate(user=host)

    response = client.post(
        f'/api/v1/bookings/{booking.id}/host-status/',
        {'status': 'confirmed'},
        format='json',
    )
    assert response.status_code == 200
    booking.refresh_from_db()
    # Approving a pending booking confirms availability but does not finalize
    # it yet — the guest still has to pay or choose pay-at-premises.
    assert booking.status == Booking.BookingStatus.PENDING
    assert booking.host_approval_status == Booking.HostApprovalStatus.APPROVED


@pytest.mark.django_db
def test_host_can_approve_multi_room_type_booking(user_model):
    # Regression test: a multi-room-type booking has no single `room_type`
    # of its own (its rooms live in BookingItem rows instead), so re-saving
    # it in a *later* request -- like a host approving it here -- must not
    # fail Booking.clean()'s "has hotel+room_type or bnb_listing" check just
    # because `room_type` is null on this instance.
    host = _create_user(user_model, 'host_multiroom', 'hostmultiroom@example.com')
    traveler = _create_user(user_model, 'trav_multiroom', 'travmultiroom@example.com')
    hotel, room = _create_hotel_with_room(host)

    # `_has_booking_items` is a transient attribute (not a model field), so
    # it must be set between construction and save(), not passed to
    # .objects.create() -- exactly how MultiRoomBookingSerializer uses it.
    booking = Booking(
        traveler=traveler,
        hotel=hotel,
        room_type=None,
        check_in=date.today() + timedelta(days=3),
        check_out=date.today() + timedelta(days=4),
        num_adults=1,
        num_children=0,
        nightly_price=room.base_price,
        currency='KES',
        total_nights=1,
        total_amount=room.base_price,
        guest_full_name='Traveler Three',
        guest_email=traveler.email,
        guest_phone='+254722222222',
        status=Booking.BookingStatus.PENDING,
    )
    booking._has_booking_items = True
    booking.save()
    BookingItem.objects.create(
        booking=booking,
        room_type=room,
        quantity=1,
        nightly_price=room.base_price,
        subtotal=room.base_price,
    )

    client = APIClient()
    client.force_authenticate(user=host)

    response = client.post(
        f'/api/v1/bookings/{booking.id}/host-status/',
        {'status': 'confirmed'},
        format='json',
    )
    assert response.status_code == 200
    booking.refresh_from_db()
    assert booking.host_approval_status == Booking.HostApprovalStatus.APPROVED


@pytest.mark.django_db
def test_host_cannot_update_unowned_booking_status(user_model):
    owner = _create_user(user_model, 'owner_host', 'owner@example.com')
    other_host = _create_user(user_model, 'other_host', 'other@example.com')
    traveler = _create_user(user_model, 'trav_noauth', 'travnoauth@example.com')
    hotel, room = _create_hotel_with_room(owner)

    booking = Booking.objects.create(
        traveler=traveler,
        hotel=hotel,
        room_type=room,
        check_in=date.today() + timedelta(days=5),
        check_out=date.today() + timedelta(days=7),
        num_adults=1,
        num_children=0,
        nightly_price=room.base_price,
        currency='KES',
        total_nights=2,
        total_amount=Decimal('9000.00'),
        guest_full_name='Traveler Three',
        guest_email=traveler.email,
        guest_phone='+254722222222',
        status=Booking.BookingStatus.PENDING,
    )

    client = APIClient()
    client.force_authenticate(user=other_host)
    response = client.post(
        f'/api/v1/bookings/{booking.id}/host-status/',
        {'status': 'confirmed'},
        format='json',
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_hotel_booking_creates_host_notification_and_pending_payment_status(user_model):
    host = _create_user(user_model, 'host_notify', 'hostnotify@example.com')
    traveler = _create_user(user_model, 'trav_notify', 'travnotify@example.com')
    hotel, room = _create_hotel_with_room(host)

    client = APIClient()
    client.force_authenticate(user=traveler)

    check_in = date.today() + timedelta(days=4)
    check_out = check_in + timedelta(days=2)
    response = client.post(
        '/api/v1/bookings/',
        {
            'room_type_id': room.id,
            'check_in': check_in.isoformat(),
            'check_out': check_out.isoformat(),
            'num_adults': 1,
            'num_children': 0,
            'guest_full_name': 'Traveler Notify',
            'guest_email': traveler.email,
            'guest_phone': '+254733333333',
            'payment_method': 'online',
        },
        format='json',
    )

    assert response.status_code == 201, response.data
    booking = Booking.objects.get(pk=response.data['id'])
    assert booking.status == Booking.BookingStatus.PENDING
    assert booking.payment_status == Booking.PaymentStatus.PENDING

    notification = Notification.objects.get(user=host, data__booking_id=booking.id)
    assert notification.title == 'New hotel booking request'
    assert notification.data['channel_status']['in_app'] == 'sent'
    assert notification.data['channel_status']['whatsapp'] == 'pending'


@pytest.mark.django_db
def test_hotel_booking_pay_at_hotel_stays_unpaid_and_pending(user_model):
    host = _create_user(user_model, 'host_pay_hotel', 'hostpayhotel@example.com')
    traveler = _create_user(user_model, 'trav_pay_hotel', 'travpayhotel@example.com')
    hotel, room = _create_hotel_with_room(host)

    client = APIClient()
    client.force_authenticate(user=traveler)

    check_in = date.today() + timedelta(days=6)
    check_out = check_in + timedelta(days=1)
    response = client.post(
        '/api/v1/bookings/',
        {
            'room_type_id': room.id,
            'check_in': check_in.isoformat(),
            'check_out': check_out.isoformat(),
            'num_adults': 1,
            'num_children': 0,
            'guest_full_name': 'Traveler Pay At Hotel',
            'guest_email': traveler.email,
            'guest_phone': '+254744444444',
            'payment_method': 'pay_at_premises',
        },
        format='json',
    )

    assert response.status_code == 201, response.data
    booking = Booking.objects.get(pk=response.data['id'])
    assert booking.status == Booking.BookingStatus.PENDING
    assert booking.payment_status == Booking.PaymentStatus.UNPAID


@pytest.mark.django_db
def test_bnb_booking_rejects_pay_at_premises(user_model):
    # Pay-at-property isn't offered for BnB stays -- hosts prefer guests
    # pay online up front. Hotel bookings are unaffected (see the test above).
    host = _create_user(user_model, 'host_bnb_pay', 'hostbnbpay@example.com')
    traveler = _create_user(user_model, 'trav_bnb_pay', 'travbnbpay@example.com')
    bnb = _create_bnb(host)

    client = APIClient()
    client.force_authenticate(user=traveler)

    check_in = date.today() + timedelta(days=6)
    check_out = check_in + timedelta(days=1)
    response = client.post(
        '/api/v1/bookings/',
        {
            'bnb_listing_id': bnb.id,
            'check_in': check_in.isoformat(),
            'check_out': check_out.isoformat(),
            'num_adults': 1,
            'guest_full_name': 'Traveler BnB Pay',
            'guest_email': traveler.email,
            'payment_method': 'pay_at_premises',
        },
        format='json',
    )

    assert response.status_code == 400, response.data
    assert 'payment_method' in response.data


@pytest.mark.django_db
def test_bnb_booking_without_payment_method_defaults_to_online(user_model):
    # The Booking model's own field default is pay_at_premises (needed for
    # hotels); a BnB booking must not silently inherit that when the
    # frontend omits payment_method.
    host = _create_user(user_model, 'host_bnb_default', 'hostbnbdefault@example.com')
    traveler = _create_user(user_model, 'trav_bnb_default', 'travbnbdefault@example.com')
    bnb = _create_bnb(host)

    client = APIClient()
    client.force_authenticate(user=traveler)

    check_in = date.today() + timedelta(days=6)
    check_out = check_in + timedelta(days=1)
    response = client.post(
        '/api/v1/bookings/',
        {
            'bnb_listing_id': bnb.id,
            'check_in': check_in.isoformat(),
            'check_out': check_out.isoformat(),
            'num_adults': 1,
            'guest_full_name': 'Traveler BnB Default',
            'guest_email': traveler.email,
        },
        format='json',
    )

    assert response.status_code == 201, response.data
    booking = Booking.objects.get(pk=response.data['id'])
    assert booking.payment_method == Booking.PaymentMethod.ONLINE


@pytest.mark.django_db
def test_host_declining_pending_booking_frees_it_up_for_other_guests(user_model):
    host = _create_user(user_model, 'host_decline', 'hostdecline@example.com')
    traveler = _create_user(user_model, 'trav_decline', 'travdecline@example.com')
    hotel, room = _create_hotel_with_room(host)

    booking = Booking.objects.create(
        traveler=traveler,
        hotel=hotel,
        room_type=room,
        check_in=date.today() + timedelta(days=3),
        check_out=date.today() + timedelta(days=4),
        num_adults=1,
        num_children=0,
        nightly_price=room.base_price,
        currency='KES',
        total_nights=1,
        total_amount=room.base_price,
        guest_full_name='Traveler Decline',
        guest_email=traveler.email,
        guest_phone='+254711111111',
        status=Booking.BookingStatus.PENDING,
    )

    client = APIClient()
    client.force_authenticate(user=host)
    response = client.post(
        f'/api/v1/bookings/{booking.id}/host-status/',
        {'status': 'cancelled'},
        format='json',
    )
    assert response.status_code == 200
    booking.refresh_from_db()
    assert booking.status == Booking.BookingStatus.CANCELLED
    assert booking.host_approval_status == Booking.HostApprovalStatus.DECLINED

    notification = Notification.objects.get(user=traveler, data__booking_id=booking.id)
    assert 'not available' in notification.title.lower()


@pytest.mark.django_db
def test_guest_cannot_confirm_pay_at_premises_before_host_approval(user_model):
    host = _create_user(user_model, 'host_gate', 'hostgate@example.com')
    traveler = _create_user(user_model, 'trav_gate', 'travgate@example.com')
    hotel, room = _create_hotel_with_room(host)

    booking = Booking.objects.create(
        traveler=traveler,
        hotel=hotel,
        room_type=room,
        check_in=date.today() + timedelta(days=3),
        check_out=date.today() + timedelta(days=4),
        num_adults=1,
        num_children=0,
        nightly_price=room.base_price,
        currency='KES',
        total_nights=1,
        total_amount=room.base_price,
        guest_full_name='Traveler Gate',
        guest_email=traveler.email,
        guest_phone='+254711111111',
        status=Booking.BookingStatus.PENDING,
        payment_method=Booking.PaymentMethod.PAY_AT_PREMISES,
    )

    client = APIClient()
    client.force_authenticate(user=traveler)
    response = client.post(f'/api/v1/bookings/{booking.id}/confirm-pay-at-premises/')
    assert response.status_code == 400
    booking.refresh_from_db()
    assert booking.status == Booking.BookingStatus.PENDING


@pytest.mark.django_db
def test_guest_can_confirm_pay_at_premises_after_host_approval(user_model):
    host = _create_user(user_model, 'host_approve', 'hostapprove@example.com')
    traveler = _create_user(user_model, 'trav_approve', 'travapprove@example.com')
    hotel, room = _create_hotel_with_room(host)

    booking = Booking.objects.create(
        traveler=traveler,
        hotel=hotel,
        room_type=room,
        check_in=date.today() + timedelta(days=3),
        check_out=date.today() + timedelta(days=4),
        num_adults=1,
        num_children=0,
        nightly_price=room.base_price,
        currency='KES',
        total_nights=1,
        total_amount=room.base_price,
        guest_full_name='Traveler Approve',
        guest_email=traveler.email,
        guest_phone='+254711111111',
        status=Booking.BookingStatus.PENDING,
        payment_method=Booking.PaymentMethod.PAY_AT_PREMISES,
        host_approval_status=Booking.HostApprovalStatus.APPROVED,
    )

    client = APIClient()
    client.force_authenticate(user=traveler)
    response = client.post(f'/api/v1/bookings/{booking.id}/confirm-pay-at-premises/')
    assert response.status_code == 200
    booking.refresh_from_db()
    assert booking.status == Booking.BookingStatus.CONFIRMED

    notification = Notification.objects.get(user=host, data__booking_id=booking.id)
    assert 'paying at the property' in notification.title.lower()
    assert notification.data['payment_method'] == Booking.PaymentMethod.PAY_AT_PREMISES


@pytest.mark.django_db
def test_host_can_retrieve_guest_booking_detail(user_model):
    host = _create_user(user_model, 'host_retrieve', 'hostretrieve@example.com')
    traveler = _create_user(user_model, 'trav_retrieve', 'travretrieve@example.com')
    hotel, room = _create_hotel_with_room(host)

    booking = Booking.objects.create(
        traveler=traveler,
        hotel=hotel,
        room_type=room,
        check_in=date.today() + timedelta(days=5),
        check_out=date.today() + timedelta(days=6),
        num_adults=1,
        num_children=0,
        nightly_price=room.base_price,
        currency='KES',
        total_nights=1,
        total_amount=room.base_price,
        guest_full_name='Traveler Retrieve',
        guest_email=traveler.email,
        guest_phone='+254722222222',
        status=Booking.BookingStatus.PENDING,
        payment_method=Booking.PaymentMethod.ONLINE,
        host_approval_status=Booking.HostApprovalStatus.PENDING,
    )

    client = APIClient()
    client.force_authenticate(user=host)
    response = client.get(f'/api/v1/bookings/{booking.id}/')
    assert response.status_code == 200
    assert response.data['id'] == booking.id


@pytest.mark.django_db
def test_bnb_booking_creates_host_notification(user_model):
    host = _create_user(user_model, 'host_bnb_notify', 'hostbnbnotify@example.com')
    traveler = _create_user(user_model, 'trav_bnb_notify', 'travbnbnotify@example.com')
    bnb = _create_bnb(host)

    client = APIClient()
    client.force_authenticate(user=traveler)

    check_in = date.today() + timedelta(days=4)
    check_out = check_in + timedelta(days=2)
    response = client.post(
        '/api/v1/bookings/',
        {
            'bnb_listing_id': bnb.id,
            'check_in': check_in.isoformat(),
            'check_out': check_out.isoformat(),
            'num_adults': 1,
            'num_children': 0,
            'guest_full_name': 'Traveler BnB Notify',
            'guest_email': traveler.email,
            'guest_phone': '+254733333333',
            'payment_method': 'online',
        },
        format='json',
    )

    assert response.status_code == 201, response.data
    booking = Booking.objects.get(pk=response.data['id'])
    notification = Notification.objects.get(user=host, data__booking_id=booking.id)
    assert notification.title == 'New BnB booking request'


@pytest.mark.django_db
def test_hotel_booking_rejects_dates_with_no_vacancy(user_model):
    host = _create_user(user_model, 'host_full', 'hostfull@example.com')
    traveler = _create_user(user_model, 'trav_full', 'travfull@example.com')
    hotel, room = _create_hotel_with_room(host)

    check_in = date.today() + timedelta(days=8)
    check_out = check_in + timedelta(days=2)

    RoomAvailability.objects.create(
        room_type=room,
        date=check_in,
        status=RoomAvailability.AvailabilityStatus.AVAILABLE,
        available_rooms=1,
        total_rooms=1,
    )
    RoomAvailability.objects.create(
        room_type=room,
        date=check_in + timedelta(days=1),
        status=RoomAvailability.AvailabilityStatus.AVAILABLE,
        available_rooms=1,
        total_rooms=1,
    )

    Booking.objects.create(
        traveler=traveler,
        hotel=hotel,
        room_type=room,
        check_in=check_in,
        check_out=check_out,
        num_adults=1,
        num_children=0,
        nightly_price=room.base_price,
        currency='KES',
        total_nights=2,
        total_amount=Decimal('9000.00'),
        guest_full_name='Existing Traveler',
        guest_email=traveler.email,
        guest_phone='+254755555555',
        status=Booking.BookingStatus.PENDING,
        payment_method=Booking.PaymentMethod.PAY_AT_PREMISES,
        payment_status=Booking.PaymentStatus.UNPAID,
    )

    another_traveler = _create_user(user_model, 'trav_blocked', 'travblocked@example.com')
    client = APIClient()
    client.force_authenticate(user=another_traveler)
    response = client.post(
        '/api/v1/bookings/',
        {
            'room_type_id': room.id,
            'check_in': check_in.isoformat(),
            'check_out': check_out.isoformat(),
            'num_adults': 1,
            'num_children': 0,
            'guest_full_name': 'Blocked Traveler',
            'guest_email': another_traveler.email,
            'guest_phone': '+254766666666',
            'payment_method': 'online',
        },
        format='json',
    )

    assert response.status_code == 400
    assert 'check_in' in response.data


@pytest.mark.django_db
def test_guest_can_change_payment_method_on_multi_room_type_booking(user_model):
    # Regression test: BookingSerializer.validate() re-implements the same
    # "has room_type_id or bnb_listing_id" rule as Booking.clean() (see the
    # multi-room-type regression test above), and had the same gap -- a
    # multi-room-type booking's rooms live in BookingItem rows instead of a
    # single room_type, so updating it (e.g. switching Pay Now vs Pay at
    # Hotel) incorrectly failed validation as if it had no rooms at all.
    host = _create_user(user_model, 'host_mr_update', 'hostmrupdate@example.com')
    traveler = _create_user(user_model, 'trav_mr_update', 'travmrupdate@example.com')
    hotel, room = _create_hotel_with_room(host)

    booking = Booking(
        traveler=traveler,
        hotel=hotel,
        room_type=None,
        check_in=date.today() + timedelta(days=3),
        check_out=date.today() + timedelta(days=4),
        num_adults=1,
        num_children=0,
        nightly_price=room.base_price,
        currency='KES',
        total_nights=1,
        total_amount=room.base_price,
        guest_full_name='Traveler Multi',
        guest_email=traveler.email,
        guest_phone='+254733333333',
        status=Booking.BookingStatus.PENDING,
        payment_method=Booking.PaymentMethod.PAY_AT_PREMISES,
        host_approval_status=Booking.HostApprovalStatus.APPROVED,
    )
    booking._has_booking_items = True
    booking.save()
    BookingItem.objects.create(
        booking=booking,
        room_type=room,
        quantity=1,
        nightly_price=room.base_price,
        subtotal=room.base_price,
    )

    client = APIClient()
    client.force_authenticate(user=traveler)
    response = client.patch(
        f'/api/v1/bookings/{booking.id}/',
        {'payment_method': 'online'},
        format='json',
    )
    assert response.status_code == 200
    booking.refresh_from_db()
    assert booking.payment_method == Booking.PaymentMethod.ONLINE
