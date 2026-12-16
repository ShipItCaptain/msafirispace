import React, { useEffect, useRef, useState } from 'react';
import { getApiErrorDetails, paymentsAPI } from '../../services/api';
import { getStayDisplayInfo } from '../../utils/stay';
import { toast } from 'react-hot-toast';

// M-Pesa isn't wired up on the server yet (no real Safaricom production
// credentials configured) -- Paystack is the only working gateway, so this
// modal no longer offers a choice. Re-add the M-Pesa option here once that's
// set up; the backend's M-Pesa client/webhook already exist and are untouched.
const GATEWAY = 'paystack';

// How often to re-check the payment intent while waiting on Paystack's
// webhook -- frequent enough to feel instant, not so frequent it hammers
// the API while a guest is off completing card auth in another tab.
const POLL_INTERVAL_MS = 4000;

const formatShortDate = (value) => {
  if (!value) return '';
  try {
    return new Date(value).toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' });
  } catch (_) {
    return value;
  }
};

const PaymentModal = ({ isOpen, onClose, booking, onPaymentSuccess }) => {
  const [phase, setPhase] = useState('idle'); // 'idle' | 'waiting' | 'success'
  const [isLoading, setIsLoading] = useState(false);
  const [isVerifying, setIsVerifying] = useState(false);
  const [error, setError] = useState('');
  const [infoMessage, setInfoMessage] = useState('');
  const [intentReference, setIntentReference] = useState('');
  const pollRef = useRef(null);
  const isDev = process.env.NODE_ENV !== 'production';

  const stopPolling = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  };

  // Fresh state every time the modal is (re)opened; stop polling once it's
  // closed, and on unmount, so a dismissed modal never keeps hitting the API.
  useEffect(() => {
    if (isOpen) {
      setPhase('idle');
      setError('');
      setInfoMessage('');
      setIntentReference('');
    } else {
      stopPolling();
    }
    return stopPolling;
  }, [isOpen]);

  const handleConfirmed = (latestIntent) => {
    stopPolling();
    setPhase('success');
    toast.success('Payment verified successfully.');
    onPaymentSuccess?.(latestIntent);
    setTimeout(onClose, 1400);
  };

  const pollOnce = async (reference) => {
    try {
      const latestIntent = await paymentsAPI.getPaymentIntent(reference);
      if (latestIntent?.status === 'completed') {
        handleConfirmed(latestIntent);
      }
    } catch (_) {
      // A single failed background poll (network blip, etc.) shouldn't
      // interrupt the guest with an error -- just try again next tick.
    }
  };

  const handleManualCheck = async () => {
    if (!intentReference) return;
    setIsVerifying(true);
    setError('');
    try {
      const latestIntent = await paymentsAPI.getPaymentIntent(intentReference);
      if (latestIntent?.status === 'completed') {
        handleConfirmed(latestIntent);
      } else {
        setInfoMessage("Not confirmed yet -- we'll keep checking automatically.");
      }
    } catch (err) {
      const { fullMessage } = getApiErrorDetails(err, 'Could not verify payment status.');
      setError(fullMessage);
    } finally {
      setIsVerifying(false);
    }
  };

  const handlePayment = async () => {
    if (!booking) return;

    setIsLoading(true);
    setError('');
    setInfoMessage('');

    try {
      const paymentData = {
        booking_id: booking.id,
        gateway: GATEWAY,
        amount: booking.total_amount,
      };

      const intent = await paymentsAPI.createPaymentIntent(paymentData);
      setIntentReference(intent.reference);
      setPhase('waiting');

      // User completes card authorization on provider page, then webhook
      // updates status -- poll in the background so the guest never has to
      // remember to come back and check manually.
      window.open(intent.paystack_authorization_url, '_blank');
      pollOnce(intent.reference);
      pollRef.current = setInterval(() => pollOnce(intent.reference), POLL_INTERVAL_MS);
    } catch (err) {
      const { fullMessage } = getApiErrorDetails(err, 'Payment failed. Please try again.');
      setError(fullMessage);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSimulateSuccess = async () => {
    if (!booking) return;

    setIsLoading(true);
    setError('');
    setInfoMessage('');

    try {
      const reference =
        intentReference ||
        (
          await paymentsAPI.createPaymentIntent({
            booking_id: booking.id,
            gateway: GATEWAY,
            amount: booking.total_amount,
          })
        ).reference;
      await paymentsAPI.simulatePaymentSuccess(reference);
      const latestIntent = await paymentsAPI.getPaymentIntent(reference);
      if (latestIntent?.status === 'completed') {
        handleConfirmed(latestIntent);
      }
    } catch (err) {
      const { fullMessage } = getApiErrorDetails(err, 'Simulation failed. Please try again.');
      setError(fullMessage);
    } finally {
      setIsLoading(false);
    }
  };

  if (!isOpen) return null;

  const { title: stayTitle, image: stayImage } = getStayDisplayInfo(booking, null);
  const nights = Number(booking?.total_nights || 0);
  const dateRange = booking
    ? `${formatShortDate(booking.check_in)} – ${formatShortDate(booking.check_out)}${
        nights ? ` · ${nights} night${nights === 1 ? '' : 's'}` : ''
      }`
    : '';
  const amountLabel = booking ? `${booking.currency} ${Number(booking.total_amount).toLocaleString()}` : '';

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
        <div className="flex items-center justify-between px-6 pt-5">
          <h2 className="text-lg font-bold text-gray-900">Complete payment</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="w-7 h-7 rounded-full bg-gray-100 text-gray-500 hover:bg-gray-200 hover:text-gray-700 flex items-center justify-center text-sm"
          >
            ✕
          </button>
        </div>

        <div className="px-6 pb-6 pt-4">
          {phase === 'idle' && booking && (
            <>
              <div className="flex items-center gap-3 pb-4 mb-4 border-b border-gray-200">
                {stayImage ? (
                  <img src={stayImage} alt="" className="w-11 h-11 rounded-lg object-cover flex-shrink-0 bg-gray-100" />
                ) : (
                  <div className="w-11 h-11 rounded-lg flex-shrink-0 bg-gradient-to-br from-gray-300 to-gray-400" />
                )}
                <div className="min-w-0">
                  <h3 className="text-sm font-bold text-gray-900 truncate">{stayTitle}</h3>
                  <p className="text-xs text-gray-500">{dateRange}</p>
                </div>
              </div>

              <div className="flex items-baseline justify-between pb-4 mb-4 border-b border-dashed border-gray-200">
                <span className="text-sm font-bold text-gray-900">Amount due</span>
                <span className="text-xl font-extrabold text-gray-900 tabular-nums">{amountLabel}</span>
              </div>

              <div className="flex items-center gap-3 rounded-lg border border-gray-200 bg-gray-50 px-3.5 py-3 mb-4">
                <span className="w-7 h-7 rounded-lg border border-gray-200 bg-white flex items-center justify-center text-sm flex-shrink-0">
                  💳
                </span>
                <span>
                  <span className="block text-sm font-bold text-gray-900">Pay by card or mobile money</span>
                  <span className="block text-xs text-gray-500">Secure checkout via Paystack</span>
                </span>
              </div>
            </>
          )}

          {error && (
            <div className="mb-4 p-3 rounded-lg border border-red-200 bg-red-50 text-red-700 text-sm">{error}</div>
          )}

          {infoMessage && (
            <div className="mb-4 p-3 rounded-lg border border-gray-200 bg-gray-50 text-gray-700 text-sm">
              {infoMessage}
            </div>
          )}

          {phase === 'idle' && (
            <>
              <button
                type="button"
                onClick={handlePayment}
                disabled={isLoading}
                className="w-full rounded-lg bg-red-600 text-white py-3 px-4 font-semibold hover:bg-red-700 disabled:opacity-60"
              >
                {isLoading ? 'Processing...' : `Pay ${amountLabel}`}
              </button>
              <button
                type="button"
                onClick={onClose}
                disabled={isLoading}
                className="block w-full text-center mt-3 text-sm font-medium text-gray-500 hover:text-gray-700 py-1"
              >
                Cancel
              </button>
              <p className="mt-4 flex items-center justify-center gap-1 text-[11px] text-gray-400">
                🔒 Payments are encrypted and processed securely by Paystack
              </p>
            </>
          )}

          {phase === 'waiting' && (
            <div className="text-center pt-1 pb-1">
              <div className="w-11 h-11 mx-auto mb-4 rounded-full border-[3px] border-gray-200 border-t-red-600 animate-spin" />
              <h3 className="text-base font-bold text-gray-900 mb-1">Waiting for confirmation</h3>
              <p className="text-sm text-gray-500">
                We opened Paystack in a new tab. Once you finish there, this updates on its own.
              </p>
              <div className="mt-3.5 rounded-lg bg-gray-50 px-3 py-2.5 text-left text-xs text-gray-400">
                ↗ Paystack checkout opened in a new tab — switch back here once you're done, no need to click
                anything.
              </div>
              <button
                type="button"
                onClick={handleManualCheck}
                disabled={isVerifying}
                className="mt-3.5 text-sm font-semibold text-red-600 hover:underline disabled:opacity-60"
              >
                {isVerifying ? 'Checking…' : "I've completed payment — check now"}
              </button>
            </div>
          )}

          {phase === 'success' && (
            <div className="text-center pt-1 pb-1">
              <div className="w-11 h-11 mx-auto mb-4 rounded-full bg-green-50 border border-green-200 text-green-600 flex items-center justify-center text-xl">
                ✓
              </div>
              <h3 className="text-base font-bold text-gray-900 mb-1">Payment confirmed</h3>
              <p className="text-sm text-gray-500">Your booking is confirmed. Closing this automatically…</p>
            </div>
          )}

          {isDev && phase !== 'success' && (
            <div className="mt-4 flex justify-end">
              <button
                type="button"
                onClick={handleSimulateSuccess}
                disabled={isLoading}
                className="px-3 py-2 text-xs rounded-lg bg-gray-100 text-gray-700 hover:bg-gray-200 disabled:opacity-50"
              >
                Simulate Success (Dev)
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default PaymentModal;
