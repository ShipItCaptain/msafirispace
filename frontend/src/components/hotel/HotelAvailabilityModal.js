import React, { useEffect, useMemo, useState } from 'react';
import { toast } from 'react-hot-toast';
import { XMarkIcon, ChevronLeftIcon, ChevronRightIcon } from '@heroicons/react/24/outline';
import { bookingsAPI } from '../../services/api';

const pad = (n) => String(n).padStart(2, '0');
const toDateKey = (year, month, day) => `${year}-${pad(month + 1)}-${pad(day)}`;

const eachNight = (checkIn, checkOut) => {
  const nights = [];
  const start = new Date(`${checkIn}T00:00:00`);
  const end = new Date(`${checkOut}T00:00:00`);
  for (let d = new Date(start); d < end; d.setDate(d.getDate() + 1)) {
    nights.push(`${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`);
  }
  return nights;
};

const nightsBetween = (checkIn, checkOut) => eachNight(checkIn, checkOut).length;

const paymentLabel = (booking) => {
  if (booking.payment_status === 'paid') return 'Paid';
  if (booking.payment_status === 'partially_paid') return 'Partially paid';
  if (booking.payment_status === 'pending_payment') return 'Awaiting payment';
  if (booking.payment_status === 'unpaid') return 'Unpaid';
  if (booking.payment_status === 'refunded') return 'Refunded';
  return 'Reserved';
};

const paymentStyle = (booking) => {
  if (booking.payment_status === 'paid') return 'bg-emerald-50 text-emerald-800';
  if (booking.payment_status === 'refunded') return 'bg-gray-100 text-gray-600';
  return 'bg-amber-50 text-amber-800';
};

const HotelAvailabilityModal = ({ hotelId, hotelName, onClose }) => {
  const today = useMemo(() => new Date(), []);
  const [cursor, setCursor] = useState(() => new Date(today.getFullYear(), today.getMonth(), 1));
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedDate, setSelectedDate] = useState(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const data = await bookingsAPI.getHostBookings();
        const list = data?.results || (Array.isArray(data) ? data : []);
        const hotelBookings = list.filter(
          (b) => b.hotel_id === hotelId && b.status !== 'cancelled'
        );
        if (!cancelled) setBookings(hotelBookings);
      } catch (err) {
        console.error('Failed to load hotel bookings:', err);
        toast.error('Failed to load bookings for this hotel');
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [hotelId]);

  const bookingsByDate = useMemo(() => {
    const map = {};
    bookings.forEach((booking) => {
      eachNight(booking.check_in, booking.check_out).forEach((dateKey) => {
        map[dateKey] = [...(map[dateKey] || []), booking];
      });
    });
    return map;
  }, [bookings]);

  const sortedBookings = useMemo(
    () => [...bookings].sort((a, b) => (a.check_in < b.check_in ? -1 : 1)),
    [bookings]
  );

  const year = cursor.getFullYear();
  const month = cursor.getMonth();
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const firstWeekday = new Date(year, month, 1).getDay();
  const cells = [];
  for (let i = 0; i < firstWeekday; i += 1) cells.push(null);
  for (let day = 1; day <= daysInMonth; day += 1) cells.push(day);
  const monthLabel = cursor.toLocaleDateString('en-US', { month: 'long', year: 'numeric' });

  const selectedBookings = selectedDate ? bookingsByDate[selectedDate] || [] : [];
  const prettyDate = selectedDate
    ? new Date(`${selectedDate}T00:00:00`).toLocaleDateString('en-US', {
        weekday: 'short',
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      })
    : '';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="w-full max-w-4xl rounded-2xl bg-white shadow-xl max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <div>
            <h3 className="text-xl font-bold text-gray-900">Availability</h3>
            <p className="text-sm text-gray-500">{hotelName}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 text-gray-500 hover:text-gray-600 rounded-lg hover:bg-gray-100"
            aria-label="Close"
          >
            <XMarkIcon className="w-5 h-5" />
          </button>
        </div>

        {loading ? (
          <div className="py-16 text-center text-gray-500">Loading bookings...</div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 p-6">
            {/* Bookings list */}
            <div>
              <h4 className="text-sm font-semibold text-gray-900 mb-3">
                Bookings ({sortedBookings.length})
              </h4>
              {sortedBookings.length === 0 ? (
                <div className="border border-dashed border-gray-200 bg-gray-50 px-4 py-8 text-center text-sm text-gray-500">
                  No bookings yet for this hotel.
                </div>
              ) : (
                <div className="space-y-2 max-h-[28rem] overflow-y-auto pr-1">
                  {sortedBookings.map((booking) => (
                    <div key={booking.id} className="border border-gray-200 rounded-lg p-3">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="text-sm font-medium text-gray-900">
                            {booking.guest_full_name || booking.traveler_name || 'Guest'}
                          </p>
                          <p className="mt-0.5 text-xs text-gray-500">{booking.room_name || 'Room type'}</p>
                        </div>
                        <span className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium ${paymentStyle(booking)}`}>
                          {paymentLabel(booking)}
                        </span>
                      </div>
                      <p className="mt-2 text-xs text-gray-600">
                        {booking.check_in} → {booking.check_out} ·{' '}
                        {nightsBetween(booking.check_in, booking.check_out)} night
                        {nightsBetween(booking.check_in, booking.check_out) > 1 ? 's' : ''}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Calendar */}
            <div>
              <div className="flex items-center justify-between mb-3">
                <button
                  type="button"
                  onClick={() => setCursor(new Date(year, month - 1, 1))}
                  className="p-2 rounded-lg hover:bg-gray-100"
                  aria-label="Previous month"
                >
                  <ChevronLeftIcon className="w-5 h-5" />
                </button>
                <h4 className="text-sm font-semibold text-gray-900">{monthLabel}</h4>
                <button
                  type="button"
                  onClick={() => setCursor(new Date(year, month + 1, 1))}
                  className="p-2 rounded-lg hover:bg-gray-100"
                  aria-label="Next month"
                >
                  <ChevronRightIcon className="w-5 h-5" />
                </button>
              </div>

              <div className="grid grid-cols-7 gap-1 text-center text-xs font-medium text-gray-500 mb-2">
                {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map((d) => (
                  <div key={d}>{d}</div>
                ))}
              </div>

              <div className="grid grid-cols-7 gap-1">
                {cells.map((day, idx) => {
                  if (day === null) return <div key={`empty-${idx}`} />;
                  const dateKey = toDateKey(year, month, day);
                  const dayBookings = bookingsByDate[dateKey] || [];
                  const booked = dayBookings.length > 0;
                  return (
                    <button
                      key={dateKey}
                      type="button"
                      onClick={() => setSelectedDate(dateKey)}
                      className={`aspect-square rounded-lg border text-xs p-1 flex flex-col items-center justify-center transition-colors hover:opacity-80 ${
                        booked
                          ? 'bg-rose-50 border-rose-200 text-rose-800'
                          : 'bg-emerald-50 border-emerald-200 text-emerald-800'
                      }`}
                    >
                      <span className="font-semibold">{day}</span>
                      {booked && <span className="text-[10px]">{dayBookings.length} booked</span>}
                    </button>
                  );
                })}
              </div>

              <div className="flex flex-wrap gap-3 mt-4 text-xs text-gray-600">
                <div className="flex items-center gap-1.5">
                  <span className="w-3 h-3 rounded border bg-emerald-50 border-emerald-200" />
                  No bookings
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-3 h-3 rounded border bg-rose-50 border-rose-200" />
                  Has booking(s)
                </div>
              </div>
              <p className="mt-3 text-xs text-gray-500">
                Tap a date to see who's booked, for how long, and whether they've paid.
              </p>
            </div>
          </div>
        )}

        {selectedDate && (
          <div
            className="fixed inset-0 z-10 flex items-center justify-center bg-black/40 p-4"
            onClick={() => setSelectedDate(null)}
          >
            <div
              className="w-full max-w-sm rounded-xl bg-white shadow-2xl border border-gray-100 p-4"
              onClick={(e) => e.stopPropagation()}
              role="dialog"
              aria-modal="true"
              aria-label={`Bookings on ${prettyDate}`}
            >
              <div className="flex items-start justify-between gap-2 mb-3">
                <p className="text-sm font-medium text-gray-900">{prettyDate}</p>
                <button
                  type="button"
                  onClick={() => setSelectedDate(null)}
                  className="p-0.5 text-gray-500 hover:text-gray-600"
                  aria-label="Close"
                >
                  <XMarkIcon className="w-4 h-4" />
                </button>
              </div>

              {selectedBookings.length === 0 ? (
                <p className="text-xs text-gray-500">No bookings cover this date.</p>
              ) : (
                <div className="space-y-3 max-h-72 overflow-y-auto">
                  {selectedBookings.map((booking) => (
                    <div key={booking.id} className="border-b border-gray-100 pb-2 last:border-0">
                      <p className="text-xs text-gray-600">
                        <span className="text-gray-500">Guest · </span>
                        {booking.guest_full_name || booking.traveler_name || 'Guest'}
                      </p>
                      <p className="text-xs text-gray-600">
                        <span className="text-gray-500">Room · </span>
                        {booking.room_name || 'Room type'}
                      </p>
                      <p className="text-xs text-gray-600">
                        <span className="text-gray-500">Dates · </span>
                        {booking.check_in} → {booking.check_out} (
                        {nightsBetween(booking.check_in, booking.check_out)} night
                        {nightsBetween(booking.check_in, booking.check_out) > 1 ? 's' : ''})
                      </p>
                      <p className="text-xs text-gray-600">
                        <span className="text-gray-500">Status · </span>
                        {paymentLabel(booking)}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default HotelAvailabilityModal;
