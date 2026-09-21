import { Minus, Plus } from "lucide-react";

interface QuantityStepperProps {
  quantity: number;
  step?: number;
  /** Lowest quantity the "−" button can reach. The card uses 0 so "−" can remove the item. */
  min?: number;
  disabled?: boolean;
  size?: "md" | "sm";
  label?: string;
  onChange: (next: number) => void;
}

export function QuantityStepper({
  quantity,
  step = 1,
  min = 1,
  disabled,
  size = "md",
  label,
  onChange,
}: QuantityStepperProps) {
  const canDecrement = quantity - step >= min;
  const btn = size === "md" ? "h-11 w-11" : "h-11 w-10";
  return (
    <div
      role="group"
      aria-label={label ? `Quantity of ${label}` : "Quantity"}
      className="inline-flex items-center rounded-pill bg-brand-700 text-white shadow-soft"
    >
      <button
        type="button"
        aria-label="Decrease quantity"
        disabled={disabled || !canDecrement}
        onClick={() => onChange(Math.max(0, +(quantity - step).toFixed(3)))}
        className={`${btn} flex items-center justify-center rounded-full transition hover:bg-brand-800 active:scale-90 disabled:opacity-40`}
      >
        <Minus className="h-4 w-4" />
      </button>
      <span aria-live="polite" className="min-w-[2rem] text-center text-sm font-extrabold tabular-nums">
        {quantity}
      </span>
      <button
        type="button"
        aria-label="Increase quantity"
        disabled={disabled}
        onClick={() => onChange(+(quantity + step).toFixed(3))}
        className={`${btn} flex items-center justify-center rounded-full transition hover:bg-brand-800 active:scale-90 disabled:opacity-40`}
      >
        <Plus className="h-4 w-4" />
      </button>
    </div>
  );
}
