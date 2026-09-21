import { useState } from "react";
import { Leaf } from "lucide-react";

interface ProductImageProps {
  src?: string | null;
  alt: string;
  className?: string;
  /** "contain" keeps packshots whole; "cover" fills the frame. */
  fit?: "contain" | "cover";
  eager?: boolean;
}

export function ProductImage({ src, alt, className = "", fit = "cover", eager }: ProductImageProps) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div
        role="img"
        aria-label={alt}
        className={`flex items-center justify-center bg-gradient-to-br from-brand-50 to-brand-100 text-brand-300 ${className}`}
      >
        <Leaf className="h-1/3 w-1/3" strokeWidth={1.5} aria-hidden />
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      width={400}
      height={400}
      loading={eager ? "eager" : "lazy"}
      decoding="async"
      onError={() => setFailed(true)}
      className={`${fit === "contain" ? "object-contain" : "object-cover"} ${className}`}
    />
  );
}
