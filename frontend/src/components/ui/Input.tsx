import { InputHTMLAttributes, forwardRef } from "react";

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ label, type = "text", className = "", ...props }, ref) => {
    return (
      <label className="text-sm">
        <span className="text-slate-600">{label}</span>
        <input
          ref={ref}
          className={`mt-1 h-11 w-full rounded-md border border-slate-300 bg-white px-3 text-base outline-none transition-colors focus:border-teal-500 focus:ring-1 focus:ring-teal-500 sm:h-10 sm:text-sm ${className}`}
          type={type}
          {...props}
        />
      </label>
    );
  }
);

Input.displayName = "Input";

export function Select({
  label,
  value,
  onChange,
  children,
  className = "",
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <label className={`text-sm ${className}`}>
      <span className="text-slate-600">{label}</span>
      <select
        className="mt-1 h-11 w-full rounded-md border border-slate-300 bg-white px-3 text-base outline-none transition-colors focus:border-teal-500 focus:ring-1 focus:ring-teal-500 sm:h-10 sm:text-sm"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {children}
      </select>
    </label>
  );
}
