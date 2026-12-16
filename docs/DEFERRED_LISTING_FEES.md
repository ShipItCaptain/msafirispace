# Deferred: cleaning fee & service fee (2026-12-16)

Guests were seeing a "Cleaning fee" and a "Service fee" line on the BnB
booking widget, but the two behaved very differently and neither was fully
wired up for host onboarding:

- **Cleaning fee** — a real per-listing DB field (`BnBListing.cleaning_fee`),
  but no host ever had a way to set it during listing creation, only in the
  post-creation pricing editor. It *was* being added into the actual charge
  (`Booking.total_amount`).
- **Service fee** — not a real field anywhere. It was a flat 8% hardcoded in
  the frontend (`nightlyPrice * nights * 0.08`) purely for display. The
  backend never added it to `total_amount`, so guests saw one total on the
  listing page and were charged a different (lower) one at checkout.

Decision: turn both off for now rather than half-fix them, and revisit when
onboarding hosts who actually charge a cleaning fee.

## What changed

- `frontend/src/pages/BnBDetailPage.js` — removed `cleaningFee`/`serviceFee`
  calculations and their line items; the booking total is now just
  `nightly_price × nights`.
- `frontend/src/components/bnb-sections/PricingSection.js` — removed the
  "Cleaning fee" input from the host pricing editor (so hosts can't set a
  value that silently does nothing). The "Security deposit" field is
  untouched — that fee was never broken, it's shown but correctly excluded
  from the charge.
- `backend/apps/bookings/serializers.py` — booking creation no longer copies
  `BnBListing.cleaning_fee` onto the new `Booking` row, so it stays `0` and
  drops out of the `total_amount` calculation naturally.
- Existing `BnBListing.cleaning_fee` values in the DB are untouched — the
  column and model field are still there, just unused.

Security deposit (`security_deposit` / `deposit_amount`) is unaffected by
any of this — it still works as before (shown to the guest, excluded from
the charge, refundable).

## How to bring cleaning fee back

1. Restore the "Cleaning fee" input in `PricingSection.js` (removed the
   `cleaning_fee` field from `form` state, the input JSX, and the payload
   sent in `handleSave`).
2. Restore the `cleaning_fee` snapshot line in
   `backend/apps/bookings/serializers.py::create()` (pull it from
   `bnb_listing.cleaning_fee` onto `validated_data` before `total_amount` is
   computed).
3. Restore the "Cleaning fee" line item in `BnBDetailPage.js`'s price
   breakdown.
4. Decide what to do about `BnBCreatePage.js` never exposing this field
   during initial listing creation — probably add it there too so hosts
   don't have to know to go find it in the editor afterwards.

## Service fee — needs a real decision, not just a restore

Before re-adding a service fee, decide what it actually is: a flat
percentage platform commission added to the guest's total? A per-booking
take out of the host's payout instead? Whatever it is, it needs to be
computed **once, server-side**, and be the same number the guest is shown
and the number actually charged via Paystack — the old version's bug was
exactly that mismatch.
