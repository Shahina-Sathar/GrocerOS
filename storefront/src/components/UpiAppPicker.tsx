import { Smartphone } from "lucide-react";

import { UPI_APPS, UPI_INTENT_ENABLED, appLink, detectPlatform, genericLink } from "../utils/upiLinks";

/**
 * Lets the shopper choose which UPI app to pay from.
 *
 * On Android the generic `upi://` link already raises the system chooser, so
 * that stays the primary action and the per-app tiles are a shortcut. On iOS
 * there is no chooser at all — the generic link goes to whichever app claimed
 * the scheme (WhatsApp Payments, on a phone that has it) — so the tiles are the
 * only way to reach a chosen app, and lead instead.
 *
 * iOS cannot tell us which apps are installed, so every tile is shown. A tile
 * for an app the shopper does not have simply does nothing, which is why the QR
 * and "copy UPI ID" fallbacks below it stay on screen.
 *
 * Renders nothing at all while `UPI_INTENT_ENABLED` is false — see the note on
 * that flag for why it currently is, and what has to happen to change it.
 */
export function UpiAppPicker({ intent }: { intent: string }) {
  const platform = detectPlatform();
  if (!UPI_INTENT_ENABLED || platform === "desktop") return null;

  const tiles = (
    <ul className="grid w-full grid-cols-2 gap-2">
      {UPI_APPS.map((app) => (
        <li key={app.id}>
          <a
            href={appLink(intent, app, platform)}
            className={`flex min-h-[48px] items-center justify-center rounded-2xl px-3 py-2 text-sm font-bold text-ink ring-1 transition hover:-translate-y-0.5 hover:shadow-soft ${app.tile}`}
          >
            {app.name}
          </a>
        </li>
      ))}
    </ul>
  );

  if (platform === "android") {
    return (
      <div className="flex w-full flex-col items-center gap-3">
        <a href={genericLink(intent)} className="btn-primary w-full">
          <Smartphone className="h-4 w-4" aria-hidden /> Pay with UPI app
        </a>
        <p className="text-xs text-slate-500">or go straight to</p>
        {tiles}
      </div>
    );
  }

  // iOS
  return (
    <div className="flex w-full flex-col items-center gap-3">
      <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Pay using</p>
      {tiles}
      <p className="text-center text-xs text-slate-500">
        Nothing happened? That app isn't installed — use the QR or UPI ID below instead.
      </p>
    </div>
  );
}
