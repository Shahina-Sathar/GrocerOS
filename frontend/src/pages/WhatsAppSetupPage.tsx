import { useState, useEffect } from "react";
import toast from "react-hot-toast";
import { useAuth } from "../contexts/AuthContext";
import {
  whatsappConfigService,
  WhatsAppConfig,
  WhatsAppConfigCreate,
} from "../services/whatsappConfigService";
import { getApiError } from "../services/api";

type Step =
  | "intro"
  | "credentials"
  | "delivery"
  | "test"
  | "enable"
  | "webhook"
  | "complete";

export function WhatsAppSetupPage() {
  const { user } = useAuth();
  const [step, setStep] = useState<Step>("intro");
  const [config, setConfig] = useState<WhatsAppConfig | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isTesting, setIsTesting] = useState(false);
  const [testResult, setTestResult] = useState<{
    success: boolean;
    message: string;
  } | null>(null);

  const [form, setForm] = useState({
    phone_number_id: "",
    access_token: "",
    business_account_id: "",
    verify_token: "",
    catalog_id: "",
    delivery_radius_km: "7.0",
    is_whatsapp_enabled: false,
    is_mock_mode: true,
  });

  useEffect(() => {
    loadConfig();
  }, []);

  async function loadConfig() {
    try {
      const data = await whatsappConfigService.getConfig();
      setConfig(data);
      if (data) {
        setForm({
          phone_number_id: data.phone_number_id || "",
          access_token: "",
          business_account_id: data.business_account_id || "",
          verify_token: data.verify_token || "",
          catalog_id: data.catalog_id || "",
          delivery_radius_km: String(data.delivery_radius_km),
          is_whatsapp_enabled: data.is_whatsapp_enabled,
          is_mock_mode: data.is_mock_mode,
        });
      }
    } catch (err) {
      toast.error(getApiError(err));
    } finally {
      setIsLoading(false);
    }
  }

  async function handleSaveConfig() {
    setIsSaving(true);
    try {
      const payload: Partial<WhatsAppConfigCreate> = {
        phone_number_id: form.phone_number_id,
        business_account_id: form.business_account_id,
        verify_token: form.verify_token,
        catalog_id: form.catalog_id || null,
        delivery_radius_km: parseFloat(form.delivery_radius_km),
        is_mock_mode: form.is_mock_mode,
      };

      if (form.access_token) {
        payload.access_token = form.access_token;
      }

      if (config) {
        const updated = await whatsappConfigService.updateConfig(payload);
        setConfig(updated);
        toast.success("WhatsApp configuration saved!");
      } else {
        if (!form.access_token) {
          toast.error("Access token is required to create configuration.");
          setIsSaving(false);
          return;
        }
        const created = await whatsappConfigService.createConfig(
          payload as WhatsAppConfigCreate
        );
        setConfig(created);
        toast.success("WhatsApp configuration created!");
      }
    } catch (err) {
      toast.error(getApiError(err));
    } finally {
      setIsSaving(false);
    }
  }

  async function handleTestConnection() {
    setIsTesting(true);
    setTestResult(null);
    try {
      const result = await whatsappConfigService.testConnection();
      setTestResult(result);
      if (result.success) {
        toast.success("Connection test passed!");
      } else {
        toast.error("Connection test failed.");
      }
    } catch (err) {
      const msg = getApiError(err);
      setTestResult({ success: false, message: msg });
      toast.error(msg);
    } finally {
      setIsTesting(false);
    }
  }

  async function handleDeleteConfig() {
    if (!confirm("Are you sure you want to delete your WhatsApp configuration?"))
      return;
    try {
      await whatsappConfigService.deleteConfig();
      setConfig(null);
      setStep("intro");
      toast.success("WhatsApp configuration deleted.");
    } catch (err) {
      toast.error(getApiError(err));
    }
  }

  function updateField(field: string, value: string | boolean) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  function generateVerifyToken() {
    const chars =
      "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
    let token = "";
    for (let i = 0; i < 32; i++) {
      token += chars.charAt(Math.floor(Math.random() * chars.length));
    }
    updateField("verify_token", token);
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="h-6 w-6 animate-spin rounded-full border-2 border-teal-700 border-t-transparent" />
      </div>
    );
  }

  const steps: { key: Step; label: string }[] = [
    { key: "intro", label: "Welcome" },
    { key: "credentials", label: "Credentials" },
    { key: "delivery", label: "Delivery" },
    { key: "test", label: "Test" },
    { key: "enable", label: "Enable" },
    { key: "webhook", label: "Webhook" },
    { key: "complete", label: "Done" },
  ];

  const currentStepIndex = steps.findIndex((s) => s.key === step);

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-xl font-bold text-slate-900">WhatsApp Setup</h1>
        {config && (
          <button
            onClick={handleDeleteConfig}
            className="text-xs text-red-600 hover:text-red-700"
          >
            Delete Configuration
          </button>
        )}
      </div>

      {/* Step indicator */}
      <div className="mb-8 flex items-center gap-2 overflow-x-auto">
        {steps.map((s, i) => (
          <div key={s.key} className="flex items-center gap-2">
            <button
              onClick={() => setStep(s.key)}
              className={`flex h-8 min-w-[fit-content] items-center gap-1.5 rounded-full px-3 text-xs font-medium transition-colors ${
                i === currentStepIndex
                  ? "bg-teal-700 text-white"
                  : i < currentStepIndex
                  ? "bg-teal-100 text-teal-800"
                  : "bg-slate-100 text-slate-500"
              }`}
            >
              <span className="flex h-4 w-4 items-center justify-center rounded-full text-[10px] font-bold">
                {i < currentStepIndex ? "✓" : i + 1}
              </span>
              {s.label}
            </button>
            {i < steps.length - 1 && (
              <div className="h-px w-4 bg-slate-200" />
            )}
          </div>
        ))}
      </div>

      <div className="max-w-2xl rounded-lg border border-slate-200 bg-white p-6">
        {/* ── Step: Intro ── */}
        {step === "intro" && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-slate-900">
              Welcome to WhatsApp Business Setup
            </h2>
            <div className="space-y-3 text-sm leading-relaxed text-slate-600">
              <p>
                Connect your WhatsApp Business account to let customers browse
                your catalog, place orders, and track deliveries — all through
                WhatsApp.
              </p>
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                <strong>Before you start:</strong> You need a Meta Business
                account with WhatsApp Business API access. Follow the Meta setup
                guide at{" "}
                <a
                  href="https://developers.facebook.com/docs/whatsapp/cloud-api/get-started"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="underline"
                >
                  developers.facebook.com
                </a>
                .
              </div>
              <p>You'll need:</p>
              <ul className="ml-5 list-disc space-y-1">
                <li>Phone Number ID (from your WhatsApp Business account)</li>
                <li>
                  Access Token (a system user token with whatsapp_business_messaging permissions)
                </li>
                <li>Business Account ID</li>
                <li>A verify token (you'll generate one here)</li>
              </ul>
            </div>
            <div className="flex gap-3 pt-2">
              <button
                onClick={() => setStep("credentials")}
                className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800"
              >
                Get Started
              </button>
              {config && (
                <button
                  onClick={() => setStep("complete")}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
                >
                  Skip to End
                </button>
              )}
            </div>
          </div>
        )}

        {/* ── Step: Credentials ── */}
        {step === "credentials" && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-slate-900">
              Meta Credentials
            </h2>
            <p className="text-sm text-slate-500">
              Enter your WhatsApp Business API credentials from the Meta
              Business Suite.
            </p>

            <div className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Phone Number ID *
                </label>
                <input
                  type="text"
                  maxLength={100}
                  value={form.phone_number_id}
                  onChange={(e) =>
                    updateField("phone_number_id", e.target.value)
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                  placeholder="e.g., 123456789012345"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Access Token *
                </label>
                <input
                  type="password"
                  value={form.access_token}
                  onChange={(e) =>
                    updateField("access_token", e.target.value)
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                  placeholder={
                    config
                      ? "Leave empty to keep existing token"
                      : "EAA..."
                  }
                />
                {config && (
                  <p className="mt-1 text-[11px] text-slate-400">
                    Leave empty to keep your existing token.
                  </p>
                )}
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Business Account ID *
                </label>
                <input
                  type="text"
                  maxLength={100}
                  value={form.business_account_id}
                  onChange={(e) =>
                    updateField("business_account_id", e.target.value)
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                  placeholder="e.g., 987654321098765"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Catalog ID
                </label>
                <input
                  type="text"
                  maxLength={100}
                  value={form.catalog_id}
                  onChange={(e) =>
                    updateField("catalog_id", e.target.value)
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                  placeholder="e.g., 2056406215238982"
                />
                <p className="mt-1 text-[11px] text-slate-400">
                  From Commerce Manager. Enables native WhatsApp cart.
                </p>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Verify Token *
                </label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    maxLength={100}
                    value={form.verify_token}
                    onChange={(e) =>
                      updateField("verify_token", e.target.value)
                    }
                    className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                    placeholder="Generate a random token"
                  />
                  <button
                    type="button"
                    onClick={generateVerifyToken}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50"
                  >
                    Generate
                  </button>
                </div>
                <p className="mt-1 text-[11px] text-slate-400">
                  You'll enter this token in the Meta webhook settings.
                </p>
              </div>
            </div>

            <div className="flex gap-3 pt-2">
              <button
                onClick={() => setStep("intro")}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
              >
                Back
              </button>
              <button
                onClick={() => {
                  if (
                    !form.phone_number_id ||
                    (!config && !form.access_token) ||
                    !form.business_account_id ||
                    !form.verify_token
                  ) {
                    toast.error("Please fill in all required fields.");
                    return;
                  }
                  handleSaveConfig();
                  setStep("delivery");
                }}
                disabled={isSaving}
                className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
              >
                {isSaving ? "Saving..." : "Save & Continue"}
              </button>
            </div>
          </div>
        )}

        {/* ── Step: Delivery ── */}
        {step === "delivery" && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-slate-900">
              Delivery Settings
            </h2>
            <p className="text-sm text-slate-500">
              Set your WhatsApp delivery radius. Customers outside this radius
              won't be able to place orders.
            </p>

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Delivery Radius: {form.delivery_radius_km} km
              </label>
              <input
                type="range"
                min="0.1"
                max="100"
                step="0.1"
                value={form.delivery_radius_km}
                onChange={(e) =>
                  updateField("delivery_radius_km", e.target.value)
                }
                className="w-full accent-teal-700"
              />
              <div className="flex justify-between text-[11px] text-slate-400">
                <span>0.1 km</span>
                <span>100 km</span>
              </div>
            </div>

            <div className="rounded-lg bg-teal-50 p-3 text-sm text-teal-800">
              🚚 Customers within {form.delivery_radius_km} km of your store
              location can place WhatsApp orders. Set your store location in{" "}
              <strong>Store Settings</strong>.
            </div>

            <div className="flex gap-3 pt-2">
              <button
                onClick={() => setStep("credentials")}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
              >
                Back
              </button>
              <button
                onClick={async () => {
                  await handleSaveConfig();
                  setStep("test");
                }}
                disabled={isSaving}
                className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
              >
                {isSaving ? "Saving..." : "Save & Continue"}
              </button>
            </div>
          </div>
        )}

        {/* ── Step: Test ── */}
        {step === "test" && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-slate-900">
              Test Connection
            </h2>
            <p className="text-sm text-slate-500">
              Verify that your WhatsApp credentials work correctly before going
              live.
            </p>

            <button
              onClick={handleTestConnection}
              disabled={isTesting}
              className="inline-flex items-center gap-2 rounded-lg border border-teal-300 bg-teal-50 px-4 py-2.5 text-sm font-semibold text-teal-800 hover:bg-teal-100 disabled:opacity-50"
            >
              {isTesting ? (
                <>
                  <div className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-teal-600 border-t-transparent" />
                  Testing Connection...
                </>
              ) : (
                "🔌 Test Connection"
              )}
            </button>

            {testResult && (
              <div
                className={`rounded-lg border p-3 text-sm ${
                  testResult.success
                    ? "border-green-200 bg-green-50 text-green-800"
                    : "border-red-200 bg-red-50 text-red-800"
                }`}
              >
                {testResult.success ? "✅ " : "❌ "}
                {testResult.message}
              </div>
            )}

            <div className="flex gap-3 pt-2">
              <button
                onClick={() => setStep("delivery")}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
              >
                Back
              </button>
              <button
                onClick={() => setStep("enable")}
                className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800"
              >
                Continue
              </button>
            </div>
          </div>
        )}

        {/* ── Step: Enable ── */}
        {step === "enable" && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-slate-900">
              Enable WhatsApp Orders
            </h2>

            <div className="space-y-3">
              <label className="flex items-center gap-3 rounded-lg border border-slate-200 p-3">
                <input
                  type="checkbox"
                  checked={form.is_whatsapp_enabled}
                  onChange={(e) =>
                    updateField("is_whatsapp_enabled", e.target.checked)
                  }
                  className="h-4 w-4 rounded accent-teal-700"
                />
                <div>
                  <div className="text-sm font-medium text-slate-900">
                    Enable WhatsApp Orders
                  </div>
                  <div className="text-xs text-slate-500">
                    When enabled, customers can browse and order via WhatsApp.
                  </div>
                </div>
              </label>

              <label className="flex items-center gap-3 rounded-lg border border-slate-200 p-3">
                <input
                  type="checkbox"
                  checked={form.is_mock_mode}
                  onChange={(e) =>
                    updateField("is_mock_mode", e.target.checked)
                  }
                  className="h-4 w-4 rounded accent-teal-700"
                />
                <div>
                  <div className="text-sm font-medium text-slate-900">
                    Mock Mode
                  </div>
                  <div className="text-xs text-slate-500">
                    When enabled, messages are logged instead of sent. Turn off
                    to send real WhatsApp messages.
                  </div>
                </div>
              </label>
            </div>

            <div className="flex gap-3 pt-2">
              <button
                onClick={() => setStep("test")}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
              >
                Back
              </button>
              <button
                onClick={async () => {
                  await handleSaveConfig();
                  setStep("webhook");
                }}
                disabled={isSaving}
                className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
              >
                {isSaving ? "Saving..." : "Save & Continue"}
              </button>
            </div>
          </div>
        )}

        {/* ── Step: Webhook ── */}
        {step === "webhook" && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-slate-900">
              Webhook Configuration
            </h2>
            <p className="text-sm text-slate-500">
              Configure the webhook in your Meta Business Suite to receive
              messages.
            </p>

            <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 space-y-3 text-sm">
              <div>
                <div className="text-xs font-medium text-slate-500 uppercase">
                  Callback URL
                </div>
                <div className="mt-1 font-mono text-slate-900">
                  {window.location.origin}/api/v1/whatsapp/webhook
                </div>
              </div>
              <div>
                <div className="text-xs font-medium text-slate-500 uppercase">
                  Verify Token
                </div>
                <div className="mt-1 font-mono text-sm text-slate-900">
                  {form.verify_token || "Not set yet"}
                </div>
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-3 text-xs text-slate-600">
              <strong>Instructions:</strong>
              <ol className="ml-4 mt-1 list-decimal space-y-1">
                <li>
                  Go to Meta Business Suite → WhatsApp → Configuration →
                  Webhook
                </li>
                <li>Click "Edit" and paste the Callback URL above</li>
                <li>Paste the Verify Token above</li>
                <li>Subscribe to "messages" webhook field</li>
                <li>Click "Verify and Save"</li>
              </ol>
            </div>

            <div className="flex gap-3 pt-2">
              <button
                onClick={() => setStep("enable")}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
              >
                Back
              </button>
              <button
                onClick={() => setStep("complete")}
                className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800"
              >
                Continue
              </button>
            </div>
          </div>
        )}

        {/* ── Step: Complete ── */}
        {step === "complete" && (
          <div className="space-y-4 text-center">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-green-100">
              <svg
                className="h-8 w-8 text-green-600"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M5 13l4 4L19 7"
                />
              </svg>
            </div>

            <h2 className="text-lg font-semibold text-slate-900">
              WhatsApp Setup Complete!
            </h2>

            <div className="space-y-2 text-sm text-slate-600">
              {form.is_whatsapp_enabled ? (
                <p>
                  Your WhatsApp Business integration is now{" "}
                  <span className="font-semibold text-green-700">active</span>.
                  Customers can now browse your catalog and place orders via
                  WhatsApp!
                </p>
              ) : (
                <p>
                  You've saved your configuration. Toggle "Enable WhatsApp
                  Orders" in the previous step when you're ready to go live.
                </p>
              )}

              <div className="rounded-lg bg-slate-50 p-3 text-left text-xs text-slate-500 space-y-1">
                <div>
                  Mode:{" "}
                  <strong>
                    {form.is_mock_mode ? "Mock Mode (test)" : "Live"}
                  </strong>
                </div>
                <div>
                  Delivery: Within{" "}
                  <strong>{form.delivery_radius_km} km</strong>
                </div>
              </div>
            </div>

            <div className="flex justify-center gap-3 pt-2">
              <button
                onClick={() => setStep("webhook")}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
              >
                Back
              </button>
              <button
                onClick={() => (window.location.href = "/billing")}
                className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800"
              >
                Go to Orders
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
