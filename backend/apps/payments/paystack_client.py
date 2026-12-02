"""
Minimal Paystack client used to initialize a hosted checkout transaction.
Mirrors the shape of mpesa_client.py.
"""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

BASE_URL = 'https://api.paystack.co'


def is_configured() -> bool:
    return bool(settings.PAYSTACK_SECRET_KEY)


def initialize_transaction(email: str, amount, currency: str, reference: str, callback_url: str, subaccount: str = ''):
    """
    Calls Paystack's Initialize Transaction API. Returns the response dict's
    'data' (with 'authorization_url', 'access_code', 'reference') on success,
    or None if unconfigured or the request failed.

    When `subaccount` is set, Paystack splits the payment automatically at
    settlement using that subaccount's stored percentage_charge -- no manual
    transfer on our side. `bearer` is left at Paystack's default ('account'),
    which is what we want: the platform absorbs Paystack's processing fee,
    the host's payout is their full quoted share.
    """
    if not is_configured():
        return None
    try:
        payload_data = {
            'email': email,
            'amount': int(amount * 100),  # Paystack expects the lowest currency subunit
            'currency': currency,
            'reference': reference,
            'callback_url': callback_url,
        }
        if subaccount:
            payload_data['subaccount'] = subaccount
        response = requests.post(
            f'{BASE_URL}/transaction/initialize',
            json=payload_data,
            headers={'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}'},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if not payload.get('status'):
            logger.warning('Paystack initialize_transaction returned status=false: %s', payload.get('message'))
            return None
        return payload.get('data')
    except requests.RequestException:
        logger.exception('Paystack initialize_transaction request failed for reference %s', reference)
        return None


def verify_transaction(reference: str):
    """
    Calls Paystack's Verify Transaction API to actively check a transaction's
    status, rather than waiting for their webhook. Used as a fallback when a
    guest is still on the payment-pending screen and the webhook hasn't
    landed yet. Returns the response dict's 'data' (with 'status', 'id',
    'reference') on success, or None if unconfigured or the request failed.
    """
    if not is_configured():
        return None
    try:
        response = requests.get(
            f'{BASE_URL}/transaction/verify/{reference}',
            headers={'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}'},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if not payload.get('status'):
            return None
        return payload.get('data')
    except requests.RequestException:
        logger.exception('Paystack verify_transaction request failed for reference %s', reference)
        return None


def list_banks(country: str = 'kenya', currency: str = 'KES'):
    """Returns Paystack's bank list (name + code) for the given country, or None on failure."""
    if not is_configured():
        return None
    try:
        response = requests.get(
            f'{BASE_URL}/bank',
            params={'country': country, 'currency': currency},
            headers={'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}'},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if not payload.get('status'):
            return None
        return payload.get('data')
    except requests.RequestException:
        logger.exception('Paystack list_banks request failed')
        return None


def resolve_account(account_number: str, bank_code: str):
    """
    Verifies a bank account exists and returns its registered name, so a
    host can't silently enter someone else's account number. Returns the
    response dict's 'data' (with 'account_number', 'account_name') on
    success, or None if the account couldn't be verified.
    """
    if not is_configured():
        return None
    try:
        response = requests.get(
            f'{BASE_URL}/bank/resolve',
            params={'account_number': account_number, 'bank_code': bank_code},
            headers={'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}'},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if not payload.get('status'):
            logger.warning('Paystack resolve_account returned status=false: %s', payload.get('message'))
            return None
        return payload.get('data')
    except requests.RequestException:
        logger.exception('Paystack resolve_account request failed for bank_code %s', bank_code)
        return None


def refund_transaction(reference: str, amount=None):
    """
    Calls Paystack's Refund API for a previously successful transaction.
    `amount` is in the transaction's major currency unit (e.g. KES, not
    cents); omit it for a full refund of the original charge. Returns the
    response dict's 'data' on success, or None if unconfigured or the
    request failed -- the caller is responsible for recording the failure
    and letting a human retry, this never raises.
    """
    if not is_configured():
        return None
    try:
        payload_data = {'transaction': reference}
        if amount is not None:
            payload_data['amount'] = int(amount * 100)
        response = requests.post(
            f'{BASE_URL}/refund',
            json=payload_data,
            headers={'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}'},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if not payload.get('status'):
            logger.warning('Paystack refund_transaction returned status=false: %s', payload.get('message'))
            return None
        return payload.get('data')
    except requests.RequestException:
        logger.exception('Paystack refund_transaction request failed for reference %s', reference)
        return None


def create_subaccount(business_name: str, bank_code: str, account_number: str, percentage_charge):
    """
    Creates a Paystack Subaccount so a host's share of future split payments
    settles directly to their bank account. `percentage_charge` is the
    percentage the main (platform) account keeps -- the subaccount gets the
    remainder every time a transaction references its subaccount_code.
    Returns the response dict's 'data' (with 'subaccount_code') on success,
    or None on failure.
    """
    if not is_configured():
        return None
    try:
        response = requests.post(
            f'{BASE_URL}/subaccount',
            json={
                'business_name': business_name,
                'settlement_bank': bank_code,
                'account_number': account_number,
                'percentage_charge': float(percentage_charge),
            },
            headers={'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}'},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if not payload.get('status'):
            logger.warning('Paystack create_subaccount returned status=false: %s', payload.get('message'))
            return None
        return payload.get('data')
    except requests.RequestException:
        logger.exception('Paystack create_subaccount request failed for %s', business_name)
        return None
