import React from 'react';

const HostBookingActionButtons = ({
  booking,
  bookingActionLoadingId,
  onView,
  onStatusChange,
  onMarkPaid,
  onReopenHouseManual,
}) => {
  const isPending = booking.status === 'pending';
  const stayHasEnded = booking.check_out && new Date(booking.check_out) < new Date();
  // Once approved, a booking stays 'pending' until the guest pays (or
  // confirms pay-at-premises) — so the approve action must be gated on the
  // host's decision, not just on `status`, or a host could re-approve
  // (and re-notify the guest) indefinitely while payment is outstanding.
  const hostAlreadyDecided = isPending && booking.host_approval_status && booking.host_approval_status !== 'pending';

  return (
    <div className="flex flex-wrap gap-2">
      {onView && (
        <button
          type="button"
          onClick={() => onView(booking)}
          className="px-2.5 py-1 text-xs rounded-md bg-blue-100 text-blue-700 hover:bg-blue-200"
        >
          View
        </button>
      )}
      <button
        type="button"
        disabled={
          booking.status === 'confirmed' ||
          booking.status === 'cancelled' ||
          hostAlreadyDecided ||
          bookingActionLoadingId === booking.id
        }
        onClick={() => onStatusChange(booking.id, 'confirmed')}
        className="px-2.5 py-1 text-xs rounded-md bg-green-100 text-green-700 hover:bg-green-200 disabled:bg-gray-100 disabled:text-gray-500 disabled:cursor-not-allowed"
      >
        {bookingActionLoadingId === booking.id
          ? 'Updating...'
          : isPending && hostAlreadyDecided
          ? 'Approved'
          : isPending
          ? 'Approve Booking'
          : 'Confirm'}
      </button>
      <button
        type="button"
        disabled={
          booking.status === 'cancelled' ||
          booking.status === 'completed' ||
          bookingActionLoadingId === booking.id
        }
        onClick={() => onStatusChange(booking.id, 'cancelled')}
        className="px-2.5 py-1 text-xs rounded-md bg-red-100 text-red-700 hover:bg-red-200 disabled:bg-gray-100 disabled:text-gray-500 disabled:cursor-not-allowed"
      >
        {bookingActionLoadingId === booking.id ? 'Updating...' : isPending ? 'Decline Booking' : 'Cancel'}
      </button>
      <button
        type="button"
        disabled={
          booking.status !== 'confirmed' ||
          bookingActionLoadingId === booking.id
        }
        onClick={() => onStatusChange(booking.id, 'completed')}
        className="px-2.5 py-1 text-xs rounded-md bg-purple-100 text-purple-700 hover:bg-purple-200 disabled:bg-gray-100 disabled:text-gray-500 disabled:cursor-not-allowed"
      >
        {bookingActionLoadingId === booking.id ? 'Updating...' : 'Mark Complete'}
      </button>
      {onMarkPaid && booking.status === 'confirmed' && booking.payment_method === 'pay_at_premises' && booking.payment_status !== 'paid' && (
        <button
          type="button"
          disabled={bookingActionLoadingId === booking.id}
          onClick={() => onMarkPaid(booking.id)}
          className="px-2.5 py-1 text-xs rounded-md bg-amber-100 text-amber-800 hover:bg-amber-200 disabled:bg-gray-100 disabled:text-gray-500 disabled:cursor-not-allowed"
        >
          {bookingActionLoadingId === booking.id ? 'Updating...' : 'Mark Paid'}
        </button>
      )}
      {onReopenHouseManual && booking.status === 'confirmed' && stayHasEnded && (
        <button
          type="button"
          disabled={bookingActionLoadingId === booking.id}
          onClick={() => onReopenHouseManual(booking.id)}
          className="px-2.5 py-1 text-xs rounded-md bg-gray-100 text-gray-700 hover:bg-gray-200 disabled:bg-gray-100 disabled:text-gray-500 disabled:cursor-not-allowed"
        >
          {bookingActionLoadingId === booking.id ? 'Updating...' : 'Reopen House Manual'}
        </button>
      )}
    </div>
  );
};

export default HostBookingActionButtons;
