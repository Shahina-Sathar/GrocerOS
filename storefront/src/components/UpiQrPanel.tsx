/**
 * The UPI QR, plus the one thing that makes it usable on the phone that is
 * looking at it.
 *
 * Scanning a QR needs a camera pointed at another screen, which a shopper
 * paying from their own phone does not have. But Google Pay, PhonePe and Paytm
 * can all scan a QR *from the photo gallery* — so saving the image and picking
 * it in the app reaches the same payment, on one device, with the amount
 * already filled in. This is the transport known to work on this store's VPA, so
 * it never goes away — it only steps down.
 *
 * While the app picker is being tested above it (see UPI_INTENT_ENABLED) this
 * takes `tone="secondary"`, because two primary buttons competing on one screen
 * is worse than one. It leads again on desktop, and if that flag goes back off.
 */
import { useEffect, useRef, useState } from "react";
import QRCode from "react-qr-code";
import { Download, Share2 } from "lucide-react";
import toast from "react-hot-toast";

import { detectPlatform } from "../utils/upiLinks";

/** Rendered size of the saved PNG. Generous: small QRs scan badly from gallery. */
const PNG_SIZE = 720;
const PNG_PADDING = 48;

/**
 * Rasterise the rendered QR `<svg>` to a PNG blob.
 *
 * The white background is not decoration — a QR needs a light "quiet zone"
 * around it, and a transparent PNG saved into Photos can land on a dark
 * background and become unscannable.
 */
async function svgToPng(svg: SVGSVGElement): Promise<Blob> {
  const xml = new XMLSerializer().serializeToString(svg);
  const url = `data:image/svg+xml;base64,${btoa(unescape(encodeURIComponent(xml)))}`;

  const img = new Image();
  img.src = url;
  await img.decode();

  const canvas = document.createElement("canvas");
  canvas.width = PNG_SIZE;
  canvas.height = PNG_SIZE;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("canvas unavailable");
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, PNG_SIZE, PNG_SIZE);
  const inner = PNG_SIZE - PNG_PADDING * 2;
  ctx.drawImage(img, PNG_PADDING, PNG_PADDING, inner, inner);

  return new Promise<Blob>((resolve, reject) => {
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error("toBlob failed"))),
      "image/png"
    );
  });
}

export function UpiQrPanel({
  intent,
  orderId,
  tone = "primary",
}: {
  intent: string;
  /** The customer-facing order code, e.g. "4K7M2P". */
  orderId: string;
  /** "secondary" when something above this is already the primary action. */
  tone?: "primary" | "secondary";
}) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [png, setPng] = useState<Blob | null>(null);
  const platform = detectPlatform();
  const isMobile = platform !== "desktop";

  // Rasterise on mount, never in the click handler. `canvas.toBlob` is async,
  // and iOS Safari rejects `navigator.share` with NotAllowedError once the user
  // gesture that started the handler has been lost to an await.
  useEffect(() => {
    let cancelled = false;
    const svg = wrapRef.current?.querySelector("svg");
    if (!svg) return;
    svgToPng(svg as SVGSVGElement)
      .then((blob) => {
        if (!cancelled) setPng(blob);
      })
      .catch(() => {
        // Leaves `png` null, which falls back to the copy-UPI-ID path below.
      });
    return () => {
      cancelled = true;
    };
  }, [intent]);

  const fileName = `greenland-order-${orderId}.png`;

  const saveQr = () => {
    if (!png) return;
    const file = new File([png], fileName, { type: "image/png" });

    // The share sheet is the good path on iOS: it offers "Save Image", which
    // puts the QR straight into Photos where the UPI app can find it.
    if (navigator.canShare?.({ files: [file] })) {
      navigator
        .share({ files: [file], title: `Greenland order #${orderId}` })
        .catch(() => {
          // AbortError just means they dismissed the sheet; say nothing.
        });
      return;
    }

    const url = URL.createObjectURL(png);
    const a = document.createElement("a");
    a.href = url;
    a.download = fileName;
    a.click();
    URL.revokeObjectURL(url);
    toast.success("QR saved");
  };

  const canShare = typeof navigator !== "undefined" && !!navigator.canShare;

  return (
    <div className="flex w-full flex-col items-center gap-4">
      <div ref={wrapRef} className="rounded-2xl bg-white p-4 ring-1 ring-slate-200">
        <QRCode value={intent} size={176} />
      </div>

      {isMobile ? (
        <>
          <button
            type="button"
            onClick={saveQr}
            disabled={!png}
            className={`${tone === "secondary" ? "btn-secondary" : "btn-primary"} w-full disabled:opacity-60`}
          >
            {canShare ? (
              <Share2 className="h-4 w-4" aria-hidden />
            ) : (
              <Download className="h-4 w-4" aria-hidden />
            )}
            {png ? "Save QR to pay from your app" : "Preparing QR…"}
          </button>

          <div className="w-full rounded-2xl bg-brand-50/60 p-4 ring-1 ring-brand-100">
            <p className="text-xs font-bold uppercase tracking-wide text-brand-800">
              Paying on this phone
            </p>
            <ol className="mt-2 list-inside list-decimal space-y-1 text-sm leading-relaxed text-slate-700">
              <li>
                Tap <span className="font-semibold">Save QR</span> above
                {canShare && <> — then choose “Save Image”</>}
              </li>
              <li>Open Google Pay, PhonePe or Paytm</li>
              <li>
                Tap <span className="font-semibold">Scan</span>, then the photo / gallery icon
              </li>
              <li>Pick the saved QR — the amount is already filled in</li>
            </ol>
          </div>
        </>
      ) : (
        <p className="-mt-2 text-xs text-slate-500">Scan with any UPI app</p>
      )}
    </div>
  );
}
