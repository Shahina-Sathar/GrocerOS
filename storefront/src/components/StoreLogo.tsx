import { useState } from "react";

import { BRAND } from "../content";

interface StoreLogoProps {
  /** "dark" = full-colour logo for light backgrounds; "light" = white logo for dark backgrounds. */
  tone?: "dark" | "light";
  /** Sets the height; width follows the logo's aspect ratio (never stretched or cropped). */
  className?: string;
  alt?: string;
}

/** Greenland wordmark (≈3.2:1) with a text fallback if the image can't load. */
export function StoreLogo({ tone = "dark", className = "h-10", alt = BRAND.name }: StoreLogoProps) {
  const [failed, setFailed] = useState(false);

  if (failed) {
    return (
      <span
        className={`inline-flex items-center font-display font-bold tracking-tight ${
          tone === "light" ? "text-white" : "text-brand-700"
        }`}
      >
        {BRAND.name}
      </span>
    );
  }

  if (tone === "light") {
    return (
      <img
        src={BRAND.logoLight}
        alt={alt}
        width={512}
        height={160}
        onError={() => setFailed(true)}
        className={`${className} w-auto select-none object-contain`}
      />
    );
  }

  return (
    <picture>
      <source srcSet={BRAND.logo} type="image/webp" />
      <img
        src={BRAND.logoFallback}
        alt={alt}
        width={512}
        height={160}
        onError={() => setFailed(true)}
        className={`${className} w-auto select-none object-contain`}
      />
    </picture>
  );
}
