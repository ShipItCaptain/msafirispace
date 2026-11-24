from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient


def _create_host():
    User = get_user_model()
    # Multi-role host: `roles` carries the host role, `user_type` is left at
    # its traveler default -- this is the real-world shape (a traveler
    # account that picked up a host role), not the legacy user_type='host'
    # path, so these tests actually guard the roles-based permission check.
    return User.objects.create_user(
        username='payout_host',
        email='payout_host@example.com',
        password='testpass123',
        roles=['guest', 'bnb_host'],
        account_verified=True,
    )


@pytest.mark.django_db
def test_payout_account_setup_creates_subaccount():
    host = _create_host()
    client = APIClient()
    client.force_authenticate(user=host)

    with patch(
        'apps.payments.paystack_client.resolve_account',
        return_value={'account_number': '0000000000', 'account_name': 'TEST ACCOUNT'},
    ), patch(
        'apps.payments.paystack_client.create_subaccount',
        return_value={'subaccount_code': 'ACCT_test123'},
    ):
        response = client.post('/api/v1/auth/host/payout-account/', {
            'bank_code': '68',
            'account_number': '0000000000',
        })

    assert response.status_code == 200
    assert response.data['configured'] is True
    host.refresh_from_db()
    assert host.paystack_subaccount_code == 'ACCT_test123'
    assert host.payout_account_name == 'TEST ACCOUNT'


@pytest.mark.django_db
def test_payout_account_rejects_non_host():
    User = get_user_model()
    traveler = User.objects.create_user(
        username='payout_traveler', email='payout_traveler@example.com', password='testpass123',
    )
    client = APIClient()
    client.force_authenticate(user=traveler)

    response = client.post('/api/v1/auth/host/payout-account/', {
        'bank_code': '68',
        'account_number': '0000000000',
    })

    assert response.status_code == 403


@pytest.mark.django_db
def test_payout_account_surfaces_paystack_failure():
    host = _create_host()
    client = APIClient()
    client.force_authenticate(user=host)

    with patch('apps.payments.paystack_client.resolve_account', return_value=None):
        response = client.post('/api/v1/auth/host/payout-account/', {
            'bank_code': '68',
            'account_number': '0000000000',
        })

    assert response.status_code == 400
    host.refresh_from_db()
    assert host.paystack_subaccount_code == ''


@pytest.mark.django_db
def test_admin_host_payouts_list_shows_configured_status():
    User = get_user_model()
    host = _create_host()
    host.paystack_subaccount_code = 'ACCT_test123'
    host.payout_account_name = 'TEST ACCOUNT'
    host.save()

    admin = User.objects.create_user(
        username='payout_admin', email='payout_admin@example.com', password='testpass123',
        admin_tier='system',
    )
    client = APIClient()
    client.force_authenticate(user=admin)

    response = client.get('/api/v1/admin/payments/host-payouts/')

    assert response.status_code == 200
    rows = {row['email']: row for row in response.data['results']}
    assert rows[host.email]['configured'] is True
