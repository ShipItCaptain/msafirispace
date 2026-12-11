import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { toast } from 'react-hot-toast';
import { XMarkIcon, ChevronLeftIcon, ChevronRightIcon } from '@heroicons/react/24/outline';
import { listingsAPI, bookingsAPI } from '../../services/api';

const STATUS_STYLES = {
  not_open: 'bg-white border-dashed border-gray-300 text-gray-400',
  available: 'bg-emerald-50 border-emerald-200 text-emerald-800',
  full: 'bg-rose-50 border-rose-200 text-rose-800',
  maintenance: 'bg-amber-50 border-amber-200 text-amber-800',
  blocked: 'bg-gray-100 border-gray-300 text-gray-600',
  out_of_order: 'bg-slate-200 border-slate-300 text-slate-700',
};

const LEGEND = [
  { value: 'not_open', label: 'Not open for booking' },
  { value: 'available', label: 'Available' },
  { value: 'full', label: 'Fully booked' },
  { value: 'blocked', label: 'Blocked' },
  { value: 'maintenance', label: 'Maintenance' },
];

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

const addDays = (dateKey, days) => {
  const d = new Date(`${dateKey}T00:00:00`);
  d.setDate(d.getDate() + days);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

const nightsFromStart = (startDate, nightCount) => {
  const keys = [];
  for (let i = 0; i < nightCount; i += 1) keys.push(addDays(startDate, i));
  return keys;
};

const paymentLabel = (booking) => {
  if (!booking) return null;
  if (booking.payment_status === 'paid') return 'Booked and paid';
  if (booking.payment_status === 'partially_paid') return 'Reserved — partially paid';
  if (booking.payment_status === 'pending_payment') return 'Reserved — waiting for payment';
  if (booking.payment_status === 'unpaid') return 'Reserved — not paid yet';
  if (booking.payment_status === 'refunded') return 'Refunded';
  return 'Reserved';
};

const RoomAvailabilityCalendarModal = ({
  roomTypeId,
  hotelId,
  roomTypeName,
  totalRooms = 1,
  basePrice,
  currency = 'KES',
  onClose,
}) => {
  const today = useMemo(() => new Date(), []);
  const [cursor, setCursor] = useState(() => new Date(today.getFullYear(), today.getMonth(), 1));
  const [entries, setEntries] = useState({});
  const [bookingsByDate, setBookingsByDate] = useState({});
  const [loading, setLoading] = useState(true);
  const [selectedDate, setSelectedDate] = useState(null);
  const [nights, setNights] = useState(1);
  const [availableRoomsInput, setAvailableRoomsInput] = useState(totalRooms);
  const [saving, setSaving] = useState(false);

  const year = cursor.getFullYear();
  const month = cursor.getMonth();

  const loadMonth = useCallback(async () => {
    setLoading(true);
    const start = toDateKey(year, month, 1);
    const lastDay = new Date(year, month + 1, 0).getDate();
    const end = toDateKey(year, month, lastDay);
    try {
      let page = 1;
      let all = [];
      for (let i = 0; i < 5; i += 1) {
        const data = await listingsAPI.getRoomAvailability(roomTypeId, { start_date: start, end_date: end, page });
        const list = data?.results || (Array.isArray(data) ? data : []);
        all = all.concat(list);
        if (!data?.next) break;
        page += 1;
      }
      const map = {};
      all.forEach((entry) => {
        map[entry.date] = entry;
      });
      setEntries(map);

      const bookingMap = {};
      try {
        const bookingData = await bookingsAPI.getHostBookings();
        const list = bookingData?.results || (Array.isArray(bookingData) ? bookingData : []);
        list
          .filter(
            (b) =>
              b.hotel_id === hotelId &&
              b.status !== 'cancelled' &&
              (b.items || []).some((item) => item.room_type_id === roomTypeId)
          )
          .forEach((booking) => {
            eachNight(booking.check_in, booking.check_out).forEach((dateKey) => {
              if (dateKey >= start && dateKey <= end) {
                bookingMap[dateKey] = [...(bookingMap[dateKey] || []), booking];
              }
            });
          });
      } catch (_) {
        // Calendar still works without the booking overlay.
      }
      setBookingsByDate(bookingMap);
    } catch (err) {
      console.error('Failed to load room availability:', err);
      toast.error('Failed to load availability calendar');
    } finally {
      setLoading(false);
    }
  }, [roomTypeId, hotelId, year, month]);

  useEffect(() => {
    loadMonth();
    setSelectedDate(null);
  }, [loadMonth]);

  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const firstWeekday = new Date(year, month, 1).getDay();
  const cells = [];
  for (let i = 0; i < firstWeekday; i += 1) cells.push(null);
  for (let day = 1; day <= daysInMonth; day += 1) cells.push(day);

  const isPast = (day) => {
    const d = new Date(year, month, day);
    const t = new Date(today.getFullYear(), today.getMonth(), today.getDate());
    return d < t;
  };

  const bookedCount = (dateKey) => (bookingsByDate[dateKey] || []).length;

  const dayStatus = (dateKey) => {
    const entry = entries[dateKey];
    if (!entry) return 'not_open';
    if (entry.status !== 'available') return entry.status;
    const remaining = entry.available_rooms - bookedCount(dateKey);
    return remaining > 0 ? 'available' : 'full';
  };

  const remainingRooms = (dateKey) => {
    const entry = entries[dateKey];
    if (!entry) return 0;
    return Math.max(0, entry.available_rooms - bookedCount(dateKey));
  };

  const openDay = (day) => {
    const dateKey = toDateKey(year, month, day);
    setSelectedDate(dateKey);
    setNights(1);
    setAvailableRoomsInput(entries[dateKey]?.available_rooms ?? totalRooms);
  };

  const closeDayPanel = () => {
    setSelectedDate(null);
    setNights(1);
    setAvailableRoomsInput(totalRooms);
  };

  const upsertAvailability = async (dateKey, payload) => {
    const existing = entries[dateKey];
    const saved = existing
      ? await listingsAPI.updateRoomAvailability(roomTypeId, existing.id, { date: dateKey, ...payload })
      : await listingsAPI.createRoomAvailability(roomTypeId, { date: dateKey, total_rooms: totalRooms, ...payload });
    setEntries((prev) => ({ ...prev, [dateKey]: saved }));
    return saved;
  };

  const applyToNights = async (payload, { nightCount = 1 } = {}) => {
    const dates = nightsFromStart(selectedDate, nightCount);
    for (const dateKey of dates) {
      // eslint-disable-next-line no-await-in-loop
      await upsertAvailability(dateKey, payload);
    }
    return dates;
  };

  const handleOpen = async () => {
    if (!selectedDate) return;
    const nightCount = Math.max(1, Number(nights) || 1);
    const rooms = Math.max(0, Math.min(totalRooms, Number(availableRoomsInput) || 0));
    setSaving(true);
    try {
      await applyToNights(
        { status: 'available', available_rooms: rooms, min_stay: 1 },
        { nightCount }
      );
      const checkout = addDays(selectedDate, nightCount);
      toast.success(`Opened ${nightCount} night${nightCount > 1 ? 's' : ''} for booking (${selectedDate} → ${checkout})`);
      closeDayPanel();
    } catch (err) {
      toast.error(err?.response?.data?.detail || 'Could not open these dates');
    } finally {
      setSaving(false);
    }
  };

  const handleBlock = async () => {
    if (!selectedDate) return;
    const nightCount = Math.max(1, Number(nights) || 1);
    setSaving(true);
    try {
      await applyToNights(
        { status: 'blocked', available_rooms: 0, min_stay: 1 },
        { nightCount }
      );
      toast.success(`Blocked ${nightCount} night${nightCount > 1 ? 's' : ''}`);
      closeDayPanel();
    } catch (err) {
      toast.error(err?.response?.data?.detail || 'Could not block these dates');
    } finally {
      setSaving(false);
    }
  };

  const handleReopen = async () => {
    if (!selectedDate) return;
    setSaving(true);
    try {
      await upsertAvailability(selectedDate, { status: 'available', available_rooms: totalRooms, min_stay: 1 });
      toast.success('Date is available again');
      closeDayPanel();
    } catch (err) {
      toast.error('Could not reopen this date');
    } finally {
      setSaving(false);
    }
  };

  const handleClose = async () => {
    if (!selectedDate) return;
    const existing = entries[selectedDate];
    if (!existing) return;
    setSaving(true);
    try {
      await listingsAPI.deleteRoomAvailability(roomTypeId, existing.id);
      setEntries((prev) => {
        const next = { ...prev };
        delete next[selectedDate];
        return next;
      });
      toast.success('Date closed for booking');
      closeDayPanel();
    } catch (err) {
      toast.error('Could not close this date');
    } finally {
      setSaving(false);
    }
  };

  const monthLabel = cursor.toLocaleDateString('en-US', { month: 'long', year: 'numeric' });
  const selectedBookings = selectedDate ? bookingsByDate[selectedDate] || [] : [];
  const selectedEntry = selectedDate ? entries[selectedDate] : null;
  const selectedStatus = selectedDate ? dayStatus(selectedDate) : null;
  const nightCount = Math.max(1, Number(nights) || 1);
  const checkoutDate = selectedDate ? addDays(selectedDate, nightCount) : '';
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
      <div className="w-full max-w-2xl rounded-2xl bg-white shadow-xl max-h-[90vh] overflow-y-auto relative">
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <div>
            <h3 className="text-xl font-bold text-gray-900">Manage Room Availability</h3>
            <p className="text-sm text-gray-500">{roomTypeName} · {totalRooms} room{totalRooms > 1 ? 's' : ''} total</p>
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

        <div className="p-6">
          <div className="flex items-center justify-between mb-4">
            <button
              type="button"
              onClick={() => setCursor(new Date(year, month - 1, 1))}
              className="p-2 rounded-lg hover:bg-gray-100"
              aria-label="Previous month"
            >
              <ChevronLeftIcon className="w-5 h-5" />
            </button>
            <h4 className="text-lg font-semibold text-gray-900">{monthLabel}</h4>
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

          {loading ? (
            <div className="py-12 text-center text-gray-500">Loading calendar...</div>
          ) : (
            <div className="grid grid-cols-7 gap-1">
              {cells.map((day, idx) => {
                if (day === null) return <div key={`empty-${idx}`} />;
                const dateKey = toDateKey(year, month, day);
                const status = dayStatus(dateKey);
                const past = isPast(day);
                return (
                  <button
                    key={dateKey}
                    type="button"
                    disabled={past}
                    onClick={() => openDay(day)}
                    className={`aspect-square rounded-lg border text-xs p-1 flex flex-col items-center justify-center transition-colors ${
                      past
                        ? 'bg-gray-50 border-gray-100 text-gray-300 cursor-not-allowed'
                        : `${STATUS_STYLES[status]} hover:opacity-80`
                    }`}
                  >
                    <span className="font-semibold">{day}</span>
                    {!past && status === 'available' && (
                      <span className="text-[10px]">{remainingRooms(dateKey)}/{totalRooms}</span>
                    )}
                  </button>
                );
              })}
            </div>
          )}

          <div className="flex flex-wrap gap-3 mt-4 text-xs text-gray-600">
            {LEGEND.map((opt) => (
              <div key={opt.value} className="flex items-center gap-1.5">
                <span className={`w-3 h-3 rounded border ${STATUS_STYLES[opt.value]}`} />
                {opt.label}
              </div>
            ))}
          </div>
          <p className="mt-3 text-xs text-gray-500">
            Guests can only find and book this room type on dates you've opened here. Tap a date to open it, block it, or see who's booked.
          </p>
        </div>

        {/* Date action overlay */}
        {selectedDate && (
          <div
            className="absolute inset-0 z-10 flex items-center justify-center bg-black/40 p-4 rounded-2xl"
            onClick={closeDayPanel}
          >
            <div
              className="w-full max-w-xs rounded-xl bg-white shadow-2xl border border-gray-100 p-4"
              onClick={(e) => e.stopPropagation()}
              role="dialog"
              aria-modal="true"
              aria-label={`Manage ${prettyDate}`}
            >
              <div className="flex items-start justify-between gap-2 mb-3">
                <p className="text-sm font-medium text-gray-900">{prettyDate}</p>
                <button
                  type="button"
                  onClick={closeDayPanel}
                  className="p-0.5 text-gray-500 hover:text-gray-600"
                  aria-label="Close"
                >
                  <XMarkIcon className="w-4 h-4" />
                </button>
              </div>

              {selectedBookings.length > 0 ? (
                <div className="space-y-3">
                  <div className="space-y-2 text-xs text-gray-600 leading-relaxed max-h-48 overflow-y-auto">
                    {selectedBookings.map((booking) => (
                      <div key={booking.id} className="border-b border-gray-100 pb-2 last:border-0">
                        <p>
                          <span className="text-gray-500">Guest · </span>
                          {booking.guest_full_name || booking.traveler_name || 'Guest'}
                        </p>
                        <p>
                          <span className="text-gray-500">Dates · </span>
                          {booking.check_in} → {booking.check_out}
                        </p>
                        <p>
                          <span className="text-gray-500">Status · </span>
                          {paymentLabel(booking)}
                        </p>
                      </div>
                    ))}
                  </div>
                  <p className="text-[11px] text-gray-500">
                    {remainingRooms(selectedDate)} of {selectedEntry?.available_rooms ?? totalRooms} room(s) still free this night.
                  </p>
                  <button
                    type="button"
                    onClick={closeDayPanel}
                    className="w-full px-3 py-1.5 text-xs rounded-lg border border-gray-300 text-gray-700 hover:bg-gray-50"
                  >
                    Close
                  </button>
                </div>
              ) : selectedStatus === 'not_open' ? (
                <div className="space-y-3">
                  <p className="text-xs text-gray-500">
                    Not open for booking yet · {currency} {Number(basePrice || 0).toLocaleString()}/night
                  </p>
                  <div>
                    <label className="block text-xs text-gray-500 mb-1">Nights</label>
                    <input
                      type="number"
                      min="1"
                      max="60"
                      value={nights}
                      onChange={(e) => setNights(e.target.value)}
                      className="w-full px-2.5 py-1.5 border border-gray-300 rounded-lg text-xs"
                    />
                    <p className="mt-1 text-[11px] text-gray-500">
                      {nightCount} night{nightCount > 1 ? 's' : ''} · through {checkoutDate}
                    </p>
                  </div>
                  <div>
                    <label className="block text-xs text-gray-500 mb-1">Rooms available each night</label>
                    <input
                      type="number"
                      min="0"
                      max={totalRooms}
                      value={availableRoomsInput}
                      onChange={(e) => setAvailableRoomsInput(e.target.value)}
                      className="w-full px-2.5 py-1.5 border border-gray-300 rounded-lg text-xs"
                    />
                  </div>
                  <button
                    type="button"
                    onClick={handleOpen}
                    disabled={saving}
                    className="w-full px-3 py-2 text-xs rounded-lg bg-emerald-600 text-white font-medium hover:bg-emerald-700 disabled:opacity-60"
                  >
                    {saving ? 'Saving...' : `Open ${nightCount} night${nightCount > 1 ? 's' : ''}`}
                  </button>
                </div>
              ) : selectedStatus === 'available' || selectedStatus === 'full' ? (
                <div className="space-y-3">
                  <p className="text-xs text-gray-600">
                    {remainingRooms(selectedDate)} of {selectedEntry.available_rooms} room(s) open this night.
                  </p>
                  <div>
                    <label className="block text-xs text-gray-500 mb-1">Nights to update</label>
                    <input
                      type="number"
                      min="1"
                      max="60"
                      value={nights}
                      onChange={(e) => setNights(e.target.value)}
                      className="w-full px-2.5 py-1.5 border border-gray-300 rounded-lg text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-gray-500 mb-1">Rooms available each night</label>
                    <input
                      type="number"
                      min="0"
                      max={totalRooms}
                      value={availableRoomsInput}
                      onChange={(e) => setAvailableRoomsInput(e.target.value)}
                      className="w-full px-2.5 py-1.5 border border-gray-300 rounded-lg text-xs"
                    />
                  </div>
                  <button
                    type="button"
                    onClick={handleOpen}
                    disabled={saving}
                    className="w-full px-3 py-2 text-xs rounded-lg bg-emerald-600 text-white font-medium hover:bg-emerald-700 disabled:opacity-60"
                  >
                    {saving ? 'Saving...' : 'Update availability'}
                  </button>
                  <button
                    type="button"
                    onClick={handleBlock}
                    disabled={saving}
                    className="w-full px-3 py-1.5 text-xs rounded-lg border border-gray-300 text-gray-700 hover:bg-gray-50 disabled:opacity-60"
                  >
                    Block {nightCount} night{nightCount > 1 ? 's' : ''}
                  </button>
                  <button
                    type="button"
                    onClick={handleClose}
                    disabled={saving}
                    className="w-full px-3 py-1.5 text-xs rounded-lg border border-gray-300 text-gray-700 hover:bg-gray-50 disabled:opacity-60"
                  >
                    Close this date
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  <p className="text-xs text-gray-600 capitalize">
                    {(selectedEntry?.status || 'blocked').replace('_', ' ')} · guests cannot book this date
                  </p>
                  <button
                    type="button"
                    onClick={handleReopen}
                    disabled={saving}
                    className="w-full px-3 py-2 text-xs rounded-lg bg-emerald-600 text-white font-medium hover:bg-emerald-700 disabled:opacity-60"
                  >
                    {saving ? 'Updating...' : 'Reopen for booking'}
                  </button>
                  <button
                    type="button"
                    onClick={closeDayPanel}
                    className="w-full px-3 py-1.5 text-xs rounded-lg border border-gray-300 text-gray-700 hover:bg-gray-50"
                  >
                    Cancel
                  </button>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default RoomAvailabilityCalendarModal;
