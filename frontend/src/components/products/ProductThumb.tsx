import { useState } from "react";

interface ProductThumbProps {
  src?: string | null;
  name: string;
  className?: string;
}

/** Square product photo; falls back to the name's first letter when there is no image or it fails to load. */
export function ProductThumb({ src, name, className = "h-10 w-10" }: ProductThumbProps) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div
        className={`${className} flex shrink-0 items-center justify-center rounded-md bg-slate-100 text-sm font-medium text-slate-400`}
        aria-hidden="true"
      >
        {name.trim().charAt(0).toUpperCase()}
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={name}
      loading="lazy"
      onError={() => setFailed(true)}
      className={`${className} shrink-0 rounded-md border border-slate-200 bg-white object-contain`}
    />
  );
}
