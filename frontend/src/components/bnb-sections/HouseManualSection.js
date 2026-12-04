import React, { useState } from 'react';
import { bnbAPI } from '../../services/api';
import { useNotifications } from '../../contexts/NotificationContext';
import { SectionCard, SaveButton, inputClasses, extractErrorMessage } from './shared';

const HouseManualSection = ({ listing, onUpdated }) => {
  const { showSuccess, showError } = useNotifications();
  const [form, setForm] = useState({
    wifi_network_name: listing.wifi_network_name || '',
    wifi_password: listing.wifi_password || '',
    access_code: listing.access_code || '',
    parking_instructions: listing.parking_instructions || '',
    special_instructions: listing.special_instructions || '',
  });
  const [saving, setSaving] = useState(false);

  const set = (field, value) => setForm((prev) => ({ ...prev, [field]: value }));

  const handleSave = async () => {
    setSaving(true);
    try {
      const updated = await bnbAPI.update(listing.id, form);
      onUpdated(updated);
      showSuccess('Saved', 'House manual updated.', 4000);
    } catch (error) {
      showError('Save Failed', extractErrorMessage(error), 6000);
    } finally {
      setSaving(false);
    }
  };

  return (
    <SectionCard
      title="House manual"
      description="Only shown to guests once their booking is confirmed and paid — never on the public listing page."
    >
      <div className="space-y-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">WiFi network name</label>
            <input
              type="text"
              value={form.wifi_network_name}
              onChange={(e) => set('wifi_network_name', e.target.value)}
              className={inputClasses}
              placeholder="e.g. Cozy_BnB_5G"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">WiFi password</label>
            <input
              type="text"
              value={form.wifi_password}
              onChange={(e) => set('wifi_password', e.target.value)}
              className={inputClasses}
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">Access / lockbox code</label>
          <input
            type="text"
            value={form.access_code}
            onChange={(e) => set('access_code', e.target.value)}
            className={inputClasses}
            placeholder="e.g. keypad code, lockbox combination"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">Parking instructions</label>
          <textarea
            rows={3}
            value={form.parking_instructions}
            onChange={(e) => set('parking_instructions', e.target.value)}
            className={inputClasses}
            placeholder="Where guests should park and any access details"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">Anything else guests should know</label>
          <textarea
            rows={4}
            value={form.special_instructions}
            onChange={(e) => set('special_instructions', e.target.value)}
            className={inputClasses}
            placeholder="Check-in steps, appliance quirks, who to call if something's wrong…"
          />
        </div>
      </div>
      <SaveButton onClick={handleSave} saving={saving} sticky />
    </SectionCard>
  );
};

export default HouseManualSection;
