// Builds a wa.me link from a Kenyan-style number (07..., +2547..., 2547...)
// so a "Message on WhatsApp" button opens a chat with the real number,
// pre-filled with the given message (editable before the guest sends it).
export const whatsAppLink = (phone, message) => {
  const digits = (phone || '').replace(/[^\d]/g, '');
  if (!digits) return null;
  const withCountryCode = digits.startsWith('0') ? `254${digits.slice(1)}` : digits;
  return `https://wa.me/${withCountryCode}?text=${encodeURIComponent(message)}`;
};
