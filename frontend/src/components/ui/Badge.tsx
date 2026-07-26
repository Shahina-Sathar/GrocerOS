import { ReactNode } from "react";

interface BadgeProps {
  variant?: "default" | "warn" | "success" | "danger";
  children: ReactNode;
}

const badgeVariants: Record<string, string> = {
  default: "bg-slate-100 text-slate-700",
  warn: "bg-amber-50 text-amber-900",
  success: "bg-green-50 text-green-800",
  danger: "bg-red-50 text-red-800",
};

export function Badge({ variant = "default", children }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ${badgeVariants[variant]}`}
    >
      {children}
    </span>
  );
}
