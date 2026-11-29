import { useState, useEffect } from "react";
import toast from "react-hot-toast";
import { useAuth } from "../contexts/AuthContext";
import { storeService, Store, StoreUpdate } from "../services/storeService";
import { getApiError } from "../services/api";

export function StoreSettingsPage() {
  const { user } = useAuth();
  const [store, setStore] = useState<Store | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);

  const [form, setForm] = useState({
    name: "",
    phone: "",
    address: "",
    latitude: "",
    longitude: "",
    open_hour: "7",
    close_hour: "0",
    notification_phone: "",
    notification_phone_2: "",
    storefront_url: "",
    upi_id: "",
    upi_name: "",
    logo_url: "",
    tagline: "",
  });

  const [isDetectingLocation, setIsDetectingLocation] = useState(false);

  const isOwnerOrManager = user?.role === "owner" || user?.role === "manager";

  useEffect(() => {
    loadStore();
  }, []);

  async function loadStore() {
    try {
      const data = await storeService.getStore();
      setStore(data);
      setForm({
        name: data.name || "",
        phone: data.phone || "",
        address: data.address || "",
        latitude: data.latitude != null ? String(data.latitude) : "",
        longitude: data.longitude != null ? String(data.longitude) : "",
        open_hour: String(data.open_hour),
        close_hour: String(data.close_hour),
        notification_phone: data.notification_phone || "",
        notification_phone_2: data.notification_phone_2 || "",
        storefront_url: data.storefront_url || "",
        upi_id: data.upi_id || "",
        upi_name: data.upi_name || "",
        logo_url: data.logo_url || "",
        tagline: data.tagline || "",
      });
    } catch (err) {
      toast.error(getApiError(err));
    } finally {
      setIsLoading(false);
    }
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!isOwnerOrManager) return;

    setIsSaving(true);
    try {
      const update: StoreUpdate = {
        name: form.name.trim() || undefined,
        phone: form.phone.trim() || null,
        address: form.address.trim() || null,
        latitude: form.latitude ? parseFloat(form.latitude) : null,
        longitude: form.longitude ? parseFloat(form.longitude) : null,
        open_hour: parseInt(form.open_hour, 10),
        close_hour: parseInt(form.close_hour, 10),
        notification_phone: form.notification_phone.trim() || null,
        notification_phone_2: form.notification_phone_2.trim() || null,
        storefront_url: form.storefront_url.trim() || null,
        upi_id: form.upi_id.trim() || null,
        upi_name: form.upi_name.trim() || null,
        logo_url: form.logo_url.trim() || null,
        tagline: form.tagline.trim() || null,
      };

      const updated = await storeService.updateStore(update);
      setStore(updated);
      toast.success("Store settings saved!");
    } catch (err) {
      toast.error(getApiError(err));
    } finally {
      setIsSaving(false);
    }
  }

  function handleDetectLocation() {
    if (!navigator.geolocation) {
      toast.error("Geolocation is not supported by your browser.");
      return;
    }

    setIsDetectingLocation(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setForm((prev) => ({
          ...prev,
          latitude: position.coords.latitude.toFixed(6),
          longitude: position.coords.longitude.toFixed(6),
        }));
        setIsDetectingLocation(false);
        toast.success("Location detected!");
      },
      () => {
        setIsDetectingLocation(false);
        toast.error("Could not detect location. Please enter coordinates manually.");
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  }

  function updateField(field: string, value: string) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="h-6 w-6 animate-spin rounded-full border-2 border-teal-700 border-t-transparent" />
      </div>
    );
  }

  const hourOptions = Array.from({ length: 24 }, (_, i) => ({
    value: String(i),
    label: i === 0 ? "12 AM" : i < 12 ? `${i} AM` : i === 12 ? "12 PM" : `${i - 12} PM`,
  }));

  return (
    <div>
      <h1 className="mb-6 text-xl font-bold text-slate-900">Store Settings</h1>

      <form onSubmit={handleSave} className="max-w-2xl space-y-6">
        {/* Basic Info */}
        <section className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">
            Store Information
          </h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Store Name *
              </label>
              <input
                type="text"
                required
                maxLength={120}
                value={form.name}
                onChange={(e) => updateField("name", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                placeholder="My Grocery Store"
                disabled={!isOwnerOrManager}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Phone
              </label>
              <input
                type="text"
                maxLength={30}
                value={form.phone}
                onChange={(e) => updateField("phone", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                placeholder="+91 98765 43210"
                disabled={!isOwnerOrManager}
              />
            </div>
          </div>

          <div className="mt-4">
            <label className="block text-xs font-medium text-slate-600 mb-1">
              Address
            </label>
            <textarea
              maxLength={255}
              value={form.address}
              onChange={(e) => updateField("address", e.target.value)}
              rows={2}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
              placeholder="123 Main Street, City"
              disabled={!isOwnerOrManager}
            />
          </div>
        </section>

        {/* Location */}
        <section className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">
            Store Location
          </h2>
          <p className="mb-3 text-xs text-slate-500">
            Used for WhatsApp delivery radius checks. Required for WhatsApp
            ordering.
          </p>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Latitude
              </label>
              <input
                type="number"
                step="any"
                min={-90}
                max={90}
                value={form.latitude}
                onChange={(e) => updateField("latitude", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                placeholder="11.334008"
                disabled={!isOwnerOrManager}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Longitude
              </label>
              <input
                type="number"
                step="any"
                min={-180}
                max={180}
                value={form.longitude}
                onChange={(e) => updateField("longitude", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                placeholder="75.892832"
                disabled={!isOwnerOrManager}
              />
            </div>
          </div>

          {isOwnerOrManager && (
            <button
              type="button"
              onClick={handleDetectLocation}
              disabled={isDetectingLocation}
              className="mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-teal-700 hover:text-teal-800 disabled:opacity-50"
            >
              {isDetectingLocation ? (
                <>
                  <div className="h-3 w-3 animate-spin rounded-full border-2 border-teal-600 border-t-transparent" />
                  Detecting...
                </>
              ) : (
                <>
                  <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                    <path strokeLinecap="round" strokeLinejoin="round" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                  </svg>
                  Auto-detect location
                </>
              )}
            </button>
          )}
        </section>

        {/* Store Hours */}
        <section className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">
            Operating Hours
          </h2>
          <p className="mb-3 text-xs text-slate-500">
            Used for WhatsApp ordering to tell customers when you're open.
          </p>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Opens At
              </label>
              <select
                value={form.open_hour}
                onChange={(e) => updateField("open_hour", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                disabled={!isOwnerOrManager}
              >
                {hourOptions.map((h) => (
                  <option key={h.value} value={h.value}>
                    {h.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Closes At
              </label>
              <select
                value={form.close_hour}
                onChange={(e) => updateField("close_hour", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                disabled={!isOwnerOrManager}
              >
                {hourOptions.map((h) => (
                  <option key={h.value} value={h.value}>
                    {h.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </section>

        {/* Notification Phone */}
        <section className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">
            Notification Phone
          </h2>
          <p className="mb-3 text-xs text-slate-500">
            WhatsApp number where you'll receive new order alerts. This is your
            personal number, not the WhatsApp Business API number.
          </p>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">
                Main number
              </label>
              <input
                type="text"
                maxLength={30}
                value={form.notification_phone}
                onChange={(e) => updateField("notification_phone", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                placeholder="+91 98765 43210"
                disabled={!isOwnerOrManager}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">
                Second number <span className="font-normal text-slate-400">(optional)</span>
              </label>
              <input
                type="text"
                maxLength={30}
                value={form.notification_phone_2}
                onChange={(e) => updateField("notification_phone_2", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                placeholder="Leave blank for one alert only"
                disabled={!isOwnerOrManager}
              />
              {/* Each number is a separate WhatsApp conversation, and Meta
                  bills per conversation - so say so rather than letting the
                  shop discover it on an invoice. */}
              <p className="mt-1 text-xs text-slate-500">
                For a second phone, e.g. whoever is on shift. Every alert is sent
                to both numbers and billed twice, so leave this empty unless you
                need the cover.
              </p>
            </div>
          </div>
        </section>

        {/* UPI Payment */}
        <section className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">
            UPI Payment (Storefront)
          </h2>
          <p className="mb-3 text-xs text-slate-500">
            Used to generate the UPI QR at web-storefront checkout. Orders are
            marked paid manually after you receive the payment in your UPI app.
          </p>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                UPI ID (VPA)
              </label>
              <input
                type="text"
                maxLength={100}
                value={form.upi_id}
                onChange={(e) => updateField("upi_id", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                placeholder="greenland@okhdfcbank"
                disabled={!isOwnerOrManager}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Payee Name
              </label>
              <input
                type="text"
                maxLength={120}
                value={form.upi_name}
                onChange={(e) => updateField("upi_name", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                placeholder="Greenland Supermarket"
                disabled={!isOwnerOrManager}
              />
            </div>
          </div>
        </section>

        {/* Storefront Branding */}
        <section className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">
            Storefront Branding
          </h2>
          <p className="mb-3 text-xs text-slate-500">
            Shown on the customer storefront — each store gets its own logo,
            name and tagline.
          </p>

          <div className="mb-4 flex items-center gap-4">
            {form.logo_url ? (
              <img
                src={form.logo_url}
                alt="Store logo"
                className="h-14 w-14 rounded-2xl object-cover ring-1 ring-slate-200"
              />
            ) : (
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-teal-700 text-lg font-bold text-white">
                {form.name.charAt(0).toUpperCase() || "S"}
              </div>
            )}
            <div className="text-sm">
              <p className="font-semibold text-slate-800">{form.name || "Store name"}</p>
              <p className="text-slate-500">{form.tagline || "Your tagline here"}</p>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Logo URL
              </label>
              <input
                type="text"
                maxLength={500}
                value={form.logo_url}
                onChange={(e) => updateField("logo_url", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                placeholder="https://yourcdn.com/greenland-logo.png"
                disabled={!isOwnerOrManager}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Tagline
              </label>
              <input
                type="text"
                maxLength={200}
                value={form.tagline}
                onChange={(e) => updateField("tagline", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                placeholder="Your trusted neighbourhood Supermarket"
                disabled={!isOwnerOrManager}
              />
            </div>
          </div>
        </section>

        {/* Storefront URL */}
        <section className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-slate-500">
            Storefront URL
          </h2>
          <p className="mb-3 text-xs text-slate-500">
            Base URL of the customer-facing shopping app (used for product links
            and the WhatsApp "Open our store" button).
          </p>

          <div>
            <input
              type="text"
              maxLength={500}
              value={form.storefront_url}
              onChange={(e) => updateField("storefront_url", e.target.value)}
              className="w-full max-w-sm rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
              placeholder="https://greenland.millx.in"
              disabled={!isOwnerOrManager}
            />
          </div>
        </section>

        {/* Save Button */}
        {isOwnerOrManager && (
          <div className="flex items-center gap-3">
            <button
              type="submit"
              disabled={isSaving}
              className="rounded-lg bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
            >
              {isSaving ? "Saving..." : "Save Settings"}
            </button>
            {store && (
              <span className="text-xs text-slate-400">
                Last updated:{" "}
                {store.is_active ? "Active" : "Inactive"}
              </span>
            )}
          </div>
        )}

        {!isOwnerOrManager && (
          <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
            Only owners and managers can edit store settings.
          </p>
        )}
      </form>
    </div>
  );
}
