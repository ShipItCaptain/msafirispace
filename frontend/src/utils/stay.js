// Resolves the shared bits of "what is this booking for" (title, place,
// address, a photo, a link to the listing) from a Booking API object that
// may carry either a bnb_listing or a hotel, never both.
export const getStayDisplayInfo = (booking, fallbackImage) => {
  const stayTitle = booking?.bnb_listing?.title || booking?.hotel?.name || 'Accommodation';
  const stayCity = booking?.bnb_listing?.city || booking?.hotel?.city;
  const stayCountry = booking?.bnb_listing?.country || booking?.hotel?.country;
  const stayAddress = booking?.bnb_listing?.address || booking?.hotel?.address;
  const stayPlace = [stayCity, stayCountry].filter(Boolean).join(', ');
  const bnbImage =
    booking?.bnb_listing?.primary_image ||
    (Array.isArray(booking?.bnb_listing?.images) && booking.bnb_listing.images.length > 0
      ? typeof booking.bnb_listing.images[0] === 'string'
        ? booking.bnb_listing.images[0]
        : booking.bnb_listing.images[0]?.image
      : null);
  const hotelImage = booking?.hotel?.primary_image || null;
  const stayImage = bnbImage || hotelImage || fallbackImage;
  const stayLink = booking?.bnb_listing
    ? `/bnb/${booking.bnb_listing.id}`
    : booking?.hotel
      ? `/hotel/${booking.hotel.id}`
      : null;

  return { title: stayTitle, place: stayPlace, address: stayAddress, image: stayImage, link: stayLink };
};
